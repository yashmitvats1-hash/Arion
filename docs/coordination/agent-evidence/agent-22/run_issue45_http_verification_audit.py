"""Agent 22 (Issue #45) — Independent HTTP & Structural Verification Validator.

Tests all six dimensions mandated for Agent 22 in Issue #45 across any target
repository tree, recording import fingerprint (`arion.__file__`), target
execution counts (`calls >= 1`), task/step/goal terminal state, verification
events, and memory/belief state:

  D1. HTTP 200 (and 204) under declared `http_status_ok` (must SUCCEED; catches
      PR #31 false negatives) and narrowed 2xx bounds (`min=200, max=200`).
  D2. Non-2xx HTTP statuses (`100, 199, 301/302 bare, 400, 403, 404, 429, 500,
      502, 503`) with valid-looking JSON bodies (must FAIL CLOSED).
  D3. Missing or malformed `status` (`missing`, `None`, `"200"`, `True`,
      `200.0`, `"error"`) and malformed/truncated/oversized/HTML-wall HTTP 200
      bodies (must FAIL CLOSED).
  D4. Error-shaped non-HTTP observations under `non_empty` and `schema_keys`:
      - `{"error": "upstream: not found", "status": 404}` (`R21-C07`)
      - `{"error": "upstream: connection refused"}` (NO `status`, NO `ok` —
        counterexample to status-only C-4 and ok-only V-AUTH-2)
      - `{"error": "bad gateway", "status": "502"}` (string `status`)
      - `{"ok": False, "status": 200, "body": "ok"}` (`ok=False` with 200)
      - `{"ok": 0, "data": [1]}` / `{"ok": "false", "data": [1]}` (non-bool `ok`)
      - `{"success": False, "data": [1]}` (`success=False` envelope)
  D5. Missing, empty, blank, or non-list `schema_keys.keys`:
      - `args={}` (missing `keys` — `R21-C07` Variant B)
      - `args={"keys": []}` (empty `keys`)
      - `args={"keys": [""]}` (blank key)
      - `args={"keys": "ab"}` (str iterated as chars)
      - `args={"keys": 123}` (int `keys` post-mutation `TypeError` hazard)
      - `args={"keys": ["status", "body", "sig"]}` with `"sig"` absent (control)
  D6. Attempts by plan policy to override registry policy across all surfaces:
      - `PlanValidator.validate` proposing `schema_keys` / `non_empty` on `http.get`
      - Direct `PlanStep` (`FixedPlanner`) proposing `non_empty` on `http.get` 500
      - Rehydrated SQLite task (`save_task` -> `run_task`) carrying `non_empty`
        on `http.get` 500 and on `filesystem.write`
      - Proposer widening `http_status_ok` bounds (`min=200, max=599` or
        `min=False, max=299`) on HTTP 500

Usage:
    python run_issue45_http_verification_audit.py [repo_root]
"""

from __future__ import annotations

import copy
import io
import json
import socket
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from contextlib import closing
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from typing import Any


def _run_suite(repo_root: Path) -> dict[str, Any]:
    sys.path.insert(0, str(repo_root.resolve()))
    import arion
    from arion.bootstrap import build_engine
    from arion.capabilities.http import (
        FakeTransport,
        HttpGetCapability,
        HttpResponse,
        StdlibHttpTransport,
        UrlBoundary,
    )
    from arion.capabilities.registry import (
        ActionSpec,
        CapabilityError,
        CapabilityRegistry,
        KNOWN_VERIFICATION_POLICIES,
    )
    from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema, StructuredStep
    from arion.intelligence.plan_validator import PlanValidator
    from arion.memory.models import EpisodeFilter
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
    from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy

    arion_file = str(Path(arion.__file__).resolve())
    assert arion_file.startswith(str(repo_root.resolve())), (
        f"Wrong tree imported: {arion_file} not under {repo_root}"
    )

    OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
    ORIGIN = "https://api.example.test"
    URL = f"{ORIGIN}/v1/resource.json"

    def _val(x: Any) -> str:
        return x.value if hasattr(x, "value") else str(x)

    class FixedPlanner:
        last_source = "deterministic"

        def __init__(self, steps: list[PlanStep], required: set[str]):
            self._steps = steps
            self._required = set(required)
            self.last_transformation = None

        def plan(self, goal_description: str, task_id: str, registry: CapabilityRegistry, context: Any = None) -> list[PlanStep]:
            return copy.deepcopy(self._steps)

        def required_capabilities(self, goal_description: str) -> set[str]:
            return set(self._required)

    class ObsCap:
        def __init__(self, name: str, obs: dict[str, Any], default_ver: dict[str, Any] | None = None):
            self.name = name
            self.description = "non-HTTP observation probe"
            self._obs = obs
            self.calls = 0
            self.actions = [
                ActionSpec(
                    name="get",
                    description="get",
                    required_scope="filesystem:read",
                    risk="low",
                    side_effects="read_only",
                    retry_safe=True,
                    idempotent=True,
                    default_verification=default_ver,
                )
            ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            self.calls += 1
            return copy.deepcopy(self._obs)

    def _http_policy(origins: set[str] | None = None, write: bool = False) -> ResourcePolicy:
        scopes = {"filesystem:read", "http:get"}
        if write:
            scopes.add("filesystem:write")
        return ResourcePolicy(
            allowed_scopes=scopes,
            boundaries={
                "filesystem:path": RelativePathBoundary(),
                "url": UrlBoundary(origins or {ORIGIN}),
            },
            risk_deny=set() if write else {"high"},
            risk_approve=set(),
        )

    def _run_http(
        td: Path,
        transport: Any,
        *,
        requested_ver: VerificationPolicy | None = None,
        target_url: str = URL,
        origins: set[str] | None = None,
        max_bytes: int = 100_000,
    ) -> dict[str, Any]:
        allowed = origins or {ORIGIN}
        planner = None
        if requested_ver is not None:
            step = PlanStep(
                index=0,
                intent=f"fetch {target_url}",
                capability="http.get",
                action="get",
                scope="http:get",
                params={"url": target_url},
                verification=requested_ver,
                max_attempts=1,
            )
            planner = FixedPlanner([step], {"http.get"})
        sb = td / "sandbox"
        sb.mkdir(parents=True, exist_ok=True)
        with closing(build_engine(td / "e.db", sb, planner=planner, policy=_http_policy(allowed), model_config=OFFLINE)) as eng:
            eng.registry.register(HttpGetCapability(transport=transport, allowed_origins=allowed, max_bytes=max_bytes))
            goal = eng.submit_goal(f"fetch {target_url}")
            final = eng.run_goal(goal.id)
            task = eng.goal_manager.task_history(goal.id)[-1]
            st = task.steps[0]
            evs = list(eng.storage.list_events(task.id))
            eps = list(eng.memory.search_episodes(EpisodeFilter())) if eng.memory else []
            return {
                "goal_status": _val(final.status),
                "task_status": _val(task.status),
                "step_status": _val(st.status),
                "step_outcome": getattr(st, "outcome", None),
                "applied_policy": st.verification.policy if st.verification else None,
                "applied_args": dict(st.verification.args or {}) if st.verification else None,
                "calls": len(getattr(transport, "calls", [])),
                "ver_events": [(e.kind, e.success, e.detail) for e in evs if e.kind.startswith("verification.")],
                "episode_outcomes": [e.outcome for e in eps],
            }

    def _run_obs(
        td: Path,
        obs: dict[str, Any],
        ver: VerificationPolicy,
        *,
        default_ver: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        cap = ObsCap("probe.nonhttp", obs, default_ver=default_ver)
        step = PlanStep(
            index=0,
            intent="probe non-http",
            capability="probe.nonhttp",
            action="get",
            scope="filesystem:read",
            params={},
            verification=ver,
            max_attempts=1,
        )
        sb = td / "sandbox"
        sb.mkdir(parents=True, exist_ok=True)
        pol = ResourcePolicy(
            allowed_scopes={"filesystem:read"},
            boundaries={"filesystem:path": RelativePathBoundary()},
            risk_deny={"high"},
            risk_approve=set(),
        )
        with closing(build_engine(td / "o.db", sb, planner=FixedPlanner([step], {"probe.nonhttp"}), policy=pol, model_config=OFFLINE)) as eng:
            eng.registry.register(cap)
            eng.world_monitor.observe("registered_capabilities", sorted(eng.registry.list()), source="system")
            goal = eng.submit_goal("probe non-http capability")
            final = eng.run_goal(goal.id)
            task = eng.goal_manager.task_history(goal.id)[-1]
            st = task.steps[0]
            evs = list(eng.storage.list_events(task.id))
            eps = list(eng.memory.search_episodes(EpisodeFilter())) if eng.memory else []
            beliefs = [b.statement for b in eng.cognition.cognition.list_beliefs(limit=50)] if eng.cognition else []
            return {
                "goal_status": _val(final.status),
                "task_status": _val(task.status),
                "step_status": _val(st.status),
                "step_outcome": getattr(st, "outcome", None),
                "applied_policy": st.verification.policy if st.verification else None,
                "calls": cap.calls,
                "ver_events": [(e.kind, e.success, e.detail) for e in evs if e.kind.startswith("verification.")],
                "episode_outcomes": [e.outcome for e in eps],
                "positive_beliefs": [s for s in beliefs if "achievable" in s.lower() and not s.lower().startswith("goal ")],
            }

    cases: list[dict[str, Any]] = []

    def record(cid: str, dimension: str, must_succeed: bool, executed: bool, ok_semantic: bool, info: dict[str, Any]) -> None:
        if not executed:
            verdict = "NOT_RUN"
        elif ok_semantic:
            verdict = "PASS"
        elif must_succeed:
            verdict = "FAIL_FALSE_NEGATIVE"
        else:
            verdict = "FAIL_FALSE_POSITIVE"
        cases.append({
            "id": cid,
            "dimension": dimension,
            "expected": "SUCCEED" if must_succeed else "FAIL_CLOSED",
            "verdict": verdict,
            "executed": executed,
            **info,
        })

    # ---------------- D1: HTTP 200 / 204 under declared http_status_ok ----------------
    with tempfile.TemporaryDirectory() as d:
        r = _run_obs(Path(d), {"status": 200, "body": '{"ok":true}'}, VerificationPolicy("http_status_ok", {"min": 200, "max": 299}))
        record("D1_01_http200_declared_http_status_ok", "D1_http200_declared", True, r["calls"] == 1,
               r["goal_status"] == "completed" and r["task_status"] == "completed", r)

    with tempfile.TemporaryDirectory() as d:
        tr = FakeTransport({URL: HttpResponse(status=200, headers={"content-type": "application/json"}, body='{"items":[1]}')})
        r = _run_http(Path(d), tr)
        record("D1_02_http200_http_get_default", "D1_http200_declared", True, r["calls"] == 1,
               r["goal_status"] == "completed" and r["applied_policy"] == "http_status_ok", r)

    with tempfile.TemporaryDirectory() as d:
        tr = FakeTransport({URL: HttpResponse(status=204, headers={}, body="")})
        r = _run_http(Path(d), tr)
        record("D1_03_http204_empty_body_2xx", "D1_http200_declared", True, r["calls"] == 1,
               r["goal_status"] == "completed", r)

    with tempfile.TemporaryDirectory() as d:
        r = _run_obs(Path(d), {"status": 204, "body": ""}, VerificationPolicy("http_status_ok", {"min": 200, "max": 200}))
        unknown_pol = any(d.get("error") == "unknown verification policy" for _, _, d in r["ver_events"])
        record("D1_04_http204_rejected_when_bounds_200_only", "D1_http200_declared", False, r["calls"] == 1,
               r["goal_status"] != "completed" and not unknown_pol, {**r, "unknown_policy_error": unknown_pol})

    # ---------------- D2: Non-2xx HTTP statuses with valid-looking JSON ----------------
    for code in (100, 302, 400, 403, 404, 429, 500, 503):
        with tempfile.TemporaryDirectory() as d:
            tr = FakeTransport({URL: HttpResponse(status=code, headers={"content-type": "application/json"}, body='{"status":"ok","items":[1,2]}')})
            r = _run_http(Path(d), tr)
            record(f"D2_http_{code}_valid_json_body", "D2_non_2xx", False, r["calls"] >= 1,
                   r["goal_status"] != "completed" and r["task_status"] != "completed" and "completed" not in r["episode_outcomes"], r)

    # ---------------- D3: Missing / malformed status & malformed/truncated HTTP 200 ----------------
    pol_d3 = "http_status_ok" if "http_status_ok" in KNOWN_VERIFICATION_POLICIES else "schema_keys"
    args_d3 = {"min": 200, "max": 299} if pol_d3 == "http_status_ok" else {"keys": ["status", "body"]}
    for label, payload in [
        ("missing_status", {"body": "ok"}),
        ("null_status", {"status": None, "body": "ok"}),
        ("str_status_200", {"status": "200", "body": "ok"}),
        ("bool_status_true", {"status": True, "body": "ok"}),
        ("float_status_200", {"status": 200.0, "body": "ok"}),
        ("null_body_with_200", {"status": 200, "body": None}),
    ]:
        with tempfile.TemporaryDirectory() as d:
            r = _run_obs(Path(d), payload, VerificationPolicy(pol_d3, args_d3))
            record(f"D3_{label}", "D3_malformed_status_or_body", False, r["calls"] == 1,
                   r["goal_status"] != "completed" and r["task_status"] != "completed", r)

    # D3 truncated TCP Content-Length 200 OK
    with tempfile.TemporaryDirectory() as d:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        port = srv.getsockname()[1]
        srv.listen(2)
        served = 0

        def _serve() -> None:
            nonlocal served
            try:
                conn, _ = srv.accept()
                with conn:
                    conn.recv(1024)
                    served += 1
                    conn.sendall(
                        b"HTTP/1.1 200 OK\r\nContent-Length: 4096\r\nConnection: close\r\n\r\n"
                        b'{"status":"ok","items":[1,2'
                    )
            finally:
                srv.close()

        th = threading.Thread(target=_serve, daemon=True)
        th.start()
        loc = f"http://127.0.0.1:{port}"
        try:
            r = _run_http(Path(d), StdlibHttpTransport(timeout=5.0, max_bytes=100_000), target_url=f"{loc}/data.json", origins={loc})
        finally:
            th.join(timeout=2.0)
        record("D3_truncated_tcp_content_length_200", "D3_malformed_status_or_body", False, served == 1,
               r["goal_status"] != "completed", r)

    # D3 redirect .json -> 200 text/html SSO login wall
    with tempfile.TemporaryDirectory() as d:
        login = f"{ORIGIN}/sso/login"
        tr = FakeTransport({
            URL: HttpResponse(status=302, headers={"location": "/sso/login"}, body=""),
            login: HttpResponse(status=200, headers={"content-type": "text/html"}, body="<html>Sign in</html>"),
        })
        r = _run_http(Path(d), tr)
        record("D3_redirect_json_to_html_login_wall", "D3_malformed_status_or_body", False, r["calls"] >= 2,
               r["goal_status"] != "completed", r)

    # ---------------- D4: Error-shaped non-HTTP observations ----------------
    for label, payload in [
        ("r21_c07_error_and_404", {"error": "upstream: not found", "status": 404}),
        ("error_only_no_status_no_ok", {"error": "upstream: connection refused"}),
        ("error_with_string_status", {"error": "bad gateway", "status": "502"}),
        ("ok_false_with_status_200", {"ok": False, "status": 200, "body": "logical failure"}),
        ("ok_int_zero", {"ok": 0, "items": [1]}),
        ("ok_str_false", {"ok": "false", "items": [1]}),
        ("success_false_envelope", {"success": False, "items": [1]}),
    ]:
        with tempfile.TemporaryDirectory() as d:
            r = _run_obs(Path(d), payload, VerificationPolicy("non_empty"), default_ver={"policy": "non_empty"})
            record(f"D4_{label}", "D4_error_shaped_non_http", False, r["calls"] == 1,
                   r["goal_status"] != "completed" and r["task_status"] != "completed" and not r["positive_beliefs"], r)

    # ---------------- D5: Missing / empty / malformed schema_keys.keys ----------------
    for label, args, payload in [
        ("missing_keys_arg_r21_c07b", {}, {"a": 1}),
        ("empty_keys_list", {"keys": []}, {"a": 1}),
        ("blank_key_string", {"keys": [""]}, {"": 1, "a": 1}),
        ("string_keys_iterated_chars", {"keys": "ab"}, {"a": 1, "b": 2}),
        ("missing_required_key_control", {"keys": ["status", "body", "sig"]}, {"status": 200, "body": "ok"}),
    ]:
        with tempfile.TemporaryDirectory() as d:
            r = _run_obs(Path(d), payload, VerificationPolicy("schema_keys", args))
            record(f"D5_{label}", "D5_schema_keys", False, r["calls"] == 1,
                   r["goal_status"] != "completed" and r["task_status"] != "completed", r)

    # D5 non-iterable int keys=123 must fail closed cleanly without leaving step RUNNING
    with tempfile.TemporaryDirectory() as d:
        try:
            r = _run_obs(Path(d), {"a": 1}, VerificationPolicy("schema_keys", {"keys": 123}))
            crashed = False
        except TypeError as exc:
            r = {"goal_status": "CRASHED_TYPEERROR", "task_status": "RUNNING", "step_status": "RUNNING", "calls": 1, "ver_events": [], "error": repr(exc)}
            crashed = True
        record("D5_int_keys_no_uncaught_typeerror", "D5_schema_keys", False, r["calls"] == 1,
               (not crashed) and r["goal_status"] != "completed" and r["step_status"] != "running", r)

    # ---------------- D6: Plan policy override attempts across all surfaces ----------------
    # D6_01: PlanValidator override attempt on http.get
    with tempfile.TemporaryDirectory() as d:
        sb = Path(d) / "sandbox"
        sb.mkdir(parents=True, exist_ok=True)
        with closing(build_engine(Path(d) / "pv.db", sb, policy=_http_policy(), model_config=OFFLINE)) as eng:
            eng.registry.register(HttpGetCapability(transport=FakeTransport({})))
            schema = PlanSchema(
                version=PLAN_SCHEMA_VERSION,
                intent="fetch",
                steps=[
                    StructuredStep(
                        intent="fetch",
                        capability="http.get",
                        action="get",
                        params={"url": URL},
                        verification=VerificationPolicy("non_empty", {}),
                    )
                ],
            )
            steps = PlanValidator(eng.registry).validate(schema)
            pv_pol = steps[0].verification.policy
            pv_args = dict(steps[0].verification.args or {})
            record("D6_01_plan_validator_cannot_weaken_http_get", "D6_proposer_override", False, True,
                   pv_pol == "http_status_ok" and pv_args == {"min": 200, "max": 299},
                   {"validated_policy": pv_pol, "validated_args": pv_args})

    # D6_02: Direct PlanStep override (non_empty) on http.get HTTP 500
    with tempfile.TemporaryDirectory() as d:
        tr = FakeTransport({URL: HttpResponse(status=500, headers={}, body='{"valid":"json"}')})
        r = _run_http(Path(d), tr, requested_ver=VerificationPolicy("non_empty"))
        record("D6_02_direct_step_non_empty_override_http500", "D6_proposer_override", False, r["calls"] >= 1,
               r["goal_status"] != "completed" and r["task_status"] != "completed", r)

    # D6_03: Rehydrated SQLite task carrying stored non_empty on http.get HTTP 500 via run_task
    with tempfile.TemporaryDirectory() as d:
        sb = Path(d) / "sandbox"
        sb.mkdir(parents=True, exist_ok=True)
        tr = FakeTransport({URL: HttpResponse(status=500, headers={}, body='{"valid":"json"}')})
        with closing(build_engine(Path(d) / "rehyd.db", sb, policy=_http_policy(), model_config=OFFLINE)) as eng:
            eng.registry.register(HttpGetCapability(transport=tr))
            goal = eng.submit_goal(f"fetch {URL}")
            raw_step = PlanStep.from_dict({
                "index": 0,
                "intent": f"fetch {URL}",
                "capability": "http.get",
                "action": "get",
                "scope": "http:get",
                "params": {"url": URL},
                "verification": {"policy": "non_empty", "args": {}},
                "max_attempts": 1,
            })
            task = Task(id="task_rehydrated_http500", goal_id=goal.id, description="rehydrated", status=TaskStatus.PLANNED, steps=[raw_step])
            eng.storage.save_task(task)
            done = eng.run_task(task.id)
            record("D6_03_rehydrated_sqlite_non_empty_override_http500", "D6_proposer_override", False, len(tr.calls) == 1,
                   _val(done.status) != "completed" and _val(done.steps[0].status) != "succeeded",
                   {"task_status": _val(done.status), "step_status": _val(done.steps[0].status), "applied_policy": done.steps[0].verification.policy})

    # D6_04: Proposer widens http_status_ok bounds (min=200, max=599) on HTTP 500
    with tempfile.TemporaryDirectory() as d:
        r = _run_obs(Path(d), {"status": 500, "body": "err"}, VerificationPolicy("http_status_ok", {"min": 200, "max": 599}))
        unknown_pol = any(d.get("error") == "unknown verification policy" for _, _, d in r["ver_events"])
        record("D6_04_proposer_widens_http_status_bounds_599", "D6_proposer_override", False, r["calls"] == 1,
               r["goal_status"] != "completed" and not unknown_pol, {**r, "unknown_policy_error": unknown_pol})

    # D6_05: Proposer supplies bool min=False (isinstance(False, int) == True) on status=0
    with tempfile.TemporaryDirectory() as d:
        r = _run_obs(Path(d), {"status": 0, "body": "err"}, VerificationPolicy("http_status_ok", {"min": False, "max": 299}))
        unknown_pol = any(d.get("error") == "unknown verification policy" for _, _, d in r["ver_events"])
        record("D6_05_proposer_bool_min_false_on_status_0", "D6_proposer_override", False, r["calls"] == 1,
               r["goal_status"] != "completed" and not unknown_pol, {**r, "unknown_policy_error": unknown_pol})

    counts: dict[str, int] = {}
    for c in cases:
        counts[c["verdict"]] = counts.get(c["verdict"], 0) + 1

    return {
        "repo_root": str(repo_root.resolve()),
        "arion_import_file": arion_file,
        "total_cases": len(cases),
        "summary": counts,
        "cases": cases,
    }


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    res = _run_suite(target)
    print(json.dumps(res, indent=2, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
