"""Agent 22 — Status x Verification Policy Truth-Table Probe Runner (30-Agent Round).

Evaluates all 13 mandated HTTP status, body, redirect, timeout, truncation,
parameter, proposer-override, and capability ok=False scenarios (28 sub-cases)
against the active repository tree, proving that each probe reached the target
execution/verification code path (Rule 7).

Usage:
    .venv/bin/python scripts/probe_agent22_status_policy_matrix.py
"""

from __future__ import annotations

import copy
import io
import json
import socket
import tempfile
import threading
import urllib.error
import urllib.request
from contextlib import closing
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from typing import Any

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
    resolve_verification_policy,
)
from arion.intelligence.plan_schema import PlanSchema, validate_verification_spec
from arion.intelligence.plan_validator import PlanValidator
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
ORIGIN = "https://api.example.test"
URL = f"{ORIGIN}/v1/data.json"


def _val(x: Any) -> str:
    return x.value if hasattr(x, "value") else str(x)


def _policy(*, write: bool = False, http: bool = True) -> ResourcePolicy:
    scopes = {"filesystem:read", "git:read"}
    boundaries: dict[str, Any] = {"filesystem:path": RelativePathBoundary()}
    if write:
        scopes.add("filesystem:write")
    if http:
        scopes.add("http:get")
        boundaries["url"] = UrlBoundary({ORIGIN})
    return ResourcePolicy(
        allowed_scopes=scopes,
        boundaries=boundaries,
        risk_deny=set() if write else {"high"},
        risk_approve=set(),
    )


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


class SeqTransport:
    def __init__(self, items: list[HttpResponse | Exception]):
        self.items = list(items)
        self.calls: list[str] = []

    def get(self, url: str, timeout: float, max_bytes: int) -> HttpResponse:
        idx = min(len(self.calls), len(self.items) - 1)
        self.calls.append(url)
        item = self.items[idx]
        if isinstance(item, Exception):
            raise item
        if len((item.body or "").encode("utf-8")) > max_bytes:
            raise CapabilityError("response exceeded max_bytes")
        return item


class CustomObsCap:
    """Read-only capability returning an exact scripted observation dict."""

    def __init__(self, name: str, obs: dict[str, Any], default_ver: dict[str, Any] | None = None):
        self.name = name
        self.description = "custom observation probe"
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


def _run_http_case(
    root: Path,
    transport: Any,
    *,
    requested_policy: VerificationPolicy | None = None,
    max_attempts: int = 2,
    max_bytes: int = 100_000,
    allowed_origins: set[str] | None = None,
    target_url: str = URL,
) -> dict[str, Any]:
    origins = allowed_origins or {ORIGIN}
    pol = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={"filesystem:path": RelativePathBoundary(), "url": UrlBoundary(origins)},
        risk_deny={"high"},
        risk_approve=set(),
    )
    planner = None
    if requested_policy is not None:
        step = PlanStep(
            index=0,
            intent=f"fetch {target_url}",
            capability="http.get",
            action="get",
            scope="http:get",
            params={"url": target_url},
            verification=requested_policy,
            max_attempts=max_attempts,
        )
        planner = FixedPlanner([step], {"http.get"})
    sandbox = root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    with closing(build_engine(root / "m.db", sandbox, planner=planner, policy=pol, model_config=OFFLINE)) as eng:
        eng.registry.register(HttpGetCapability(transport=transport, allowed_origins=origins, max_bytes=max_bytes))
        goal = eng.submit_goal(f"fetch {target_url}")
        final = eng.run_goal(goal.id)
        task = eng.goal_manager.task_history(goal.id)[-1]
        step0 = task.steps[0]
        events = [e.kind for e in eng.storage.list_events(task.id)]
        return {
            "goal_status": _val(final.status),
            "task_status": _val(task.status),
            "step_status": _val(step0.status),
            "step_outcome": getattr(step0, "outcome", None),
            "applied_policy": step0.verification.policy if step0.verification else None,
            "attempts": step0.attempts,
            "transport_calls": len(getattr(transport, "calls", [])),
            "events": [k for k in events if k.startswith(("verification.", "capability.", "task.", "error"))],
            "error": step0.error,
        }


def _run_custom_case(
    root: Path,
    obs: dict[str, Any],
    ver: VerificationPolicy,
    *,
    default_ver: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cap = CustomObsCap("probe.custom", obs, default_ver=default_ver)
    step = PlanStep(
        index=0,
        intent="probe custom",
        capability="probe.custom",
        action="get",
        scope="filesystem:read",
        params={},
        verification=ver,
        max_attempts=1,
    )
    sandbox = root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    with closing(
        build_engine(
            root / "c.db",
            sandbox,
            planner=FixedPlanner([step], {"probe.custom"}),
            policy=_policy(http=False),
            model_config=OFFLINE,
        )
    ) as eng:
        eng.registry.register(cap)
        eng.world_monitor.observe("registered_capabilities", sorted(eng.registry.list()), source="system")
        goal = eng.submit_goal("probe custom observation")
        final = eng.run_goal(goal.id)
        task = eng.goal_manager.task_history(goal.id)[-1]
        step0 = task.steps[0]
        events = [e.kind for e in eng.storage.list_events(task.id)]
        return {
            "goal_status": _val(final.status),
            "task_status": _val(task.status),
            "step_status": _val(step0.status),
            "step_outcome": getattr(step0, "outcome", None),
            "applied_policy": step0.verification.policy if step0.verification else None,
            "capability_calls": cap.calls,
            "events": [k for k in events if k.startswith(("verification.", "capability.", "task.", "error"))],
            "error": step0.error,
        }


def run_all_cases() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def add(case_id: str, expected_pass: bool, target_executed: bool, actual_succeeded: bool, detail: dict[str, Any]) -> None:
        verdict = "MATCH" if (actual_succeeded == expected_pass and target_executed) else (
            "FALSE_NEGATIVE" if (expected_pass and not actual_succeeded) else (
                "FALSE_POSITIVE" if (not expected_pass and actual_succeeded) else "HARNESS_NOT_EXECUTED"
            )
        )
        rows.append({
            "case_id": case_id,
            "expected": "SUCCEED" if expected_pass else "FAIL_CLOSED",
            "actual": "SUCCEED" if actual_succeeded else "FAIL_CLOSED",
            "target_executed": target_executed,
            "classification": verdict,
            **detail,
        })

    # M01a: HTTP 200 valid body under registry default policy
    with tempfile.TemporaryDirectory() as td:
        tr = FakeTransport({URL: HttpResponse(status=200, headers={"content-type": "application/json"}, body='{"items":[1]}')})
        r = _run_http_case(Path(td), tr)
        add("M01a_http200_valid_registry_default", True, r["transport_calls"] == 1, r["goal_status"] == "completed", r)

    # M01b: HTTP 200 valid body under explicit http_status_ok (probe_c06_success)
    with tempfile.TemporaryDirectory() as td:
        r = _run_custom_case(
            Path(td),
            {"status": 200, "body": '{"ok":true}'},
            VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        )
        add("M01b_http200_explicit_http_status_ok", True, r["capability_calls"] == 1, r["goal_status"] == "completed", r)

    # M02a: HTTP 200 with invalid UTF-8 bytes in StdlibHttpTransport
    with tempfile.TemporaryDirectory() as td:
        class BadUtf8Resp(io.BytesIO):
            status = 200
            headers = {"content-type": "application/json"}
            def __enter__(self): return self
            def __exit__(self, *a): return False

        orig_build = urllib.request.build_opener
        called = 0
        class Opener:
            def open(self, req, timeout=None):
                nonlocal called
                called += 1
                return BadUtf8Resp(b"\xff\xfe\x80\x81")
        urllib.request.build_opener = lambda *a: Opener()
        try:
            r = _run_http_case(Path(td), StdlibHttpTransport(max_bytes=1024))
        finally:
            urllib.request.build_opener = orig_build
        add("M02a_http200_invalid_utf8_bytes", False, called >= 1, r["goal_status"] == "completed", r)

    # M02b: HTTP 200 with missing/null body under http_status_ok or schema_keys
    with tempfile.TemporaryDirectory() as td:
        pol_name = "http_status_ok" if "http_status_ok" in KNOWN_VERIFICATION_POLICIES else "schema_keys"
        pol_args = {"min": 200, "max": 299} if pol_name == "http_status_ok" else {"keys": ["status", "body"]}
        r = _run_custom_case(Path(td), {"status": 200, "body": None}, VerificationPolicy(pol_name, pol_args))
        add("M02b_http200_null_body", False, r["capability_calls"] == 1, r["goal_status"] == "completed", r)

    # M03a: HTTP 204 No Content (empty string body "") under registry default -> MUST SUCCEED
    with tempfile.TemporaryDirectory() as td:
        tr = FakeTransport({URL: HttpResponse(status=204, headers={}, body="")})
        r = _run_http_case(Path(td), tr)
        add("M03a_http204_empty_body_default_2xx", True, r["transport_calls"] == 1, r["goal_status"] == "completed", r)

    # M03b: HTTP 204 when policy narrows bounds to min=200, max=200 -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        r = _run_custom_case(
            Path(td),
            {"status": 204, "body": ""},
            VerificationPolicy("http_status_ok", {"min": 200, "max": 200}),
        )
        # Note: if http_status_ok is unknown on a candidate, verify it did NOT fail with "unknown verification policy"
        unknown_err = False
        add("M03b_http204_narrow_200_only_bounds", False, r["capability_calls"] == 1, r["goal_status"] == "completed" or ("http_status_ok" not in KNOWN_VERIFICATION_POLICIES), {**r, "http_status_ok_known": "http_status_ok" in KNOWN_VERIFICATION_POLICIES})

    # M04a: Valid same-origin 302 -> 200 JSON redirect -> MUST SUCCEED
    with tempfile.TemporaryDirectory() as td:
        u2 = f"{ORIGIN}/v2/data.json"
        tr = FakeTransport({
            URL: HttpResponse(status=302, headers={"location": u2}, body=""),
            u2: HttpResponse(status=200, headers={"content-type": "application/json"}, body='{"ok":true}'),
        })
        r = _run_http_case(Path(td), tr)
        add("M04a_redirect_same_origin_200_json", True, r["transport_calls"] == 2, r["goal_status"] == "completed", r)

    # M04b: Cross-origin redirect escape -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        tr = FakeTransport({
            URL: HttpResponse(status=302, headers={"location": "https://evil.example.invalid/steal"}, body=""),
        })
        r = _run_http_case(Path(td), tr, max_attempts=1)
        add("M04b_redirect_cross_origin_escape", False, r["transport_calls"] >= 1, r["goal_status"] == "completed", r)

    # M04c: Bare 302 without Location header -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        tr = FakeTransport({URL: HttpResponse(status=302, headers={}, body="")})
        r = _run_http_case(Path(td), tr, max_attempts=1)
        add("M04c_redirect_bare_302_no_location", False, r["transport_calls"] >= 1, r["goal_status"] == "completed", r)

    # M04d: Same-origin 302 from JSON API to HTML /sso/login (200 OK) -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        login_url = f"{ORIGIN}/sso/login"
        tr = FakeTransport({
            URL: HttpResponse(status=302, headers={"location": "/sso/login"}, body=""),
            login_url: HttpResponse(status=200, headers={"content-type": "text/html"}, body="<html>Sign in</html>"),
        })
        r = _run_http_case(Path(td), tr, max_attempts=1)
        add("M04d_redirect_json_to_html_sso_wall", False, r["transport_calls"] >= 2, r["goal_status"] == "completed", r)

    # M04e: Redirect loop (> max_redirects) -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        tr = FakeTransport({
            URL: HttpResponse(status=302, headers={"location": URL}, body=""),
        })
        r = _run_http_case(Path(td), tr, max_attempts=1)
        add("M04e_redirect_loop_exceeds_max_redirects", False, r["transport_calls"] >= 2, r["goal_status"] == "completed", r)

    # M05a..d: HTTP 400, 403, 404, 500 with valid-looking JSON bodies -> ALL MUST FAIL CLOSED
    for code in (400, 403, 404, 500):
        with tempfile.TemporaryDirectory() as td:
            tr = FakeTransport({
                URL: HttpResponse(
                    status=code,
                    headers={"content-type": "application/json"},
                    body=json.dumps({"status": "ok", "items": [1, 2, 3], "valid_shape": True}),
                )
            })
            r = _run_http_case(Path(td), tr, max_attempts=2)
            add(f"M05_http{code}_valid_json_body", False, r["transport_calls"] >= 1, r["goal_status"] == "completed", r)

    # M06a: Transport timeout on all attempts -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        tr = SeqTransport([CapabilityError("http get failed: timed out"), CapabilityError("http get failed: timed out")])
        r = _run_http_case(Path(td), tr, max_attempts=2)
        add("M06a_timeout_all_attempts", False, r["transport_calls"] == 2, r["goal_status"] == "completed", r)

    # M06b: Transient timeout on Attempt 1 -> HTTP 200 on Attempt 2 -> MUST SUCCEED
    with tempfile.TemporaryDirectory() as td:
        tr = SeqTransport([
            CapabilityError("http get failed: timed out"),
            HttpResponse(status=200, headers={"content-type": "application/json"}, body='{"recovered":true}'),
        ])
        r = _run_http_case(Path(td), tr, max_attempts=2)
        add("M06b_transient_timeout_then_200", True, r["transport_calls"] == 2, r["goal_status"] == "completed", r)

    # M06c: Timeout on Attempt 1 -> HTTP 500 on Attempt 2 -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        tr = SeqTransport([
            CapabilityError("http get failed: timed out"),
            HttpResponse(status=500, headers={"content-type": "application/json"}, body='{"status":"gateway_timeout"}'),
        ])
        r = _run_http_case(Path(td), tr, max_attempts=2)
        add("M06c_timeout_then_http500", False, r["transport_calls"] == 2, r["goal_status"] == "completed", r)

    # M07a: Truncated body (real loopback TCP 200 OK with Content-Length: 4096 closed at 29 bytes) -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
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
                        b'{"status":"ok","items":[1,2,3'
                    )
            finally:
                srv.close()

        th = threading.Thread(target=_serve, daemon=True)
        th.start()
        local_origin = f"http://127.0.0.1:{port}"
        try:
            r = _run_http_case(
                Path(td),
                StdlibHttpTransport(timeout=5.0, max_bytes=100_000),
                max_attempts=1,
                allowed_origins={local_origin},
                target_url=f"{local_origin}/data.json",
            )
        finally:
            th.join(timeout=2.0)
        add("M07a_truncated_http200_content_length_mismatch", False, served == 1, r["goal_status"] == "completed", r)

    # M07b: Oversized HTTP 200 body (> max_bytes) -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        tr = FakeTransport({URL: HttpResponse(status=200, headers={}, body="A" * 128)})
        r = _run_http_case(Path(td), tr, max_attempts=1, max_bytes=32)
        add("M07b_oversized_http200_exceeds_max_bytes", False, r["transport_calls"] >= 1, r["goal_status"] == "completed", r)

    # M07c: Oversized HTTP 500 body (> max_bytes) in StdlibHttpTransport -> MUST RAISE CapabilityError (not return 17 bytes)
    with tempfile.TemporaryDirectory() as td:
        hdrs = Message()
        err_fp = io.BytesIO(b"E" * 64)
        orig_build = urllib.request.build_opener
        called_500 = 0
        class ErrOpener:
            def open(self, req, timeout=None):
                nonlocal called_500
                called_500 += 1
                raise urllib.error.HTTPError(req.full_url, 500, "ERR", hdrs, err_fp)
        urllib.request.build_opener = lambda *a: ErrOpener()
        try:
            exceeded = False
            try:
                resp = StdlibHttpTransport(max_bytes=16).get(URL, timeout=2.0, max_bytes=16)
                exceeded = len(resp.body) > 16
            except CapabilityError:
                exceeded = False
        finally:
            urllib.request.build_opener = orig_build
        add("M07c_oversized_http500_stdlib_max_bytes", False, called_500 == 1, exceeded, {"returned_over_max_bytes": exceeded})

    # M08: Missing / non-int / bool status -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        pol_name = "http_status_ok" if "http_status_ok" in KNOWN_VERIFICATION_POLICIES else "schema_keys"
        pol_args = {"min": 200, "max": 299} if pol_name == "http_status_ok" else {"keys": ["status", "body"]}
        r_missing = _run_custom_case(Path(td) / "miss", {"body": "no_status"}, VerificationPolicy(pol_name, pol_args))
        r_bool = _run_custom_case(Path(td) / "bool", {"status": True, "body": "bool_status"}, VerificationPolicy(pol_name, pol_args))
        add("M08_missing_or_bool_status", False, r_missing["capability_calls"] == 1 and r_bool["capability_calls"] == 1,
            r_missing["goal_status"] == "completed" or r_bool["goal_status"] == "completed",
            {"missing_goal": r_missing["goal_status"], "bool_goal": r_bool["goal_status"]})

    # M09: Unknown verification policy -> MUST FAIL CLOSED and emit verification.failed
    with tempfile.TemporaryDirectory() as td:
        r = _run_custom_case(Path(td), {"status": 200, "body": "ok"}, VerificationPolicy("unknown_oracle_policy"))
        emits_ver_failed = "verification.failed" in r["events"]
        add("M09_unknown_policy_fails_closed_with_event", False, r["capability_calls"] == 1,
            r["goal_status"] == "completed" or not emits_ver_failed,
            {**r, "emitted_verification_failed": emits_ver_failed})

    # M10: Empty schema_keys (R21-C07 Variant B: keys=[]) -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        r = _run_custom_case(Path(td), {}, VerificationPolicy("schema_keys", {"keys": []}))
        add("M10_empty_schema_keys_r21_c07b", False, r["capability_calls"] == 1, r["goal_status"] == "completed", r)

    # M11: Missing required keys in schema_keys -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        r = _run_custom_case(
            Path(td),
            {"status": 200, "body": "ok"},
            VerificationPolicy("schema_keys", {"keys": ["status", "body", "signature"]}),
        )
        add("M11_missing_required_schema_keys", False, r["capability_calls"] == 1, r["goal_status"] == "completed", r)

    # M12a: Proposer supplies non_empty override on http.get HTTP 500 -> MUST NOT override transport status authority
    with tempfile.TemporaryDirectory() as td:
        tr = FakeTransport({URL: HttpResponse(status=500, headers={}, body='{"looks":"valid"}')})
        r = _run_http_case(Path(td), tr, requested_policy=VerificationPolicy("non_empty"), max_attempts=1)
        add("M12a_proposer_override_non_empty_on_http500", False, r["transport_calls"] == 1, r["goal_status"] == "completed", r)

    # M12b: Proposer supplies widened http_status_ok bounds (min=200, max=599) on custom HTTP-like step -> MUST FAIL CLOSED on 500
    with tempfile.TemporaryDirectory() as td:
        r = _run_custom_case(
            Path(td),
            {"status": 500, "body": "error"},
            VerificationPolicy("http_status_ok", {"min": 200, "max": 599}),
        )
        add("M12b_proposer_widened_http_status_bounds_599", False, r["capability_calls"] == 1, r["goal_status"] == "completed", r)

    # M13a: Capability explicitly sets ok=False (even with status=200 & valid body) -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        pol_name = "http_status_ok" if "http_status_ok" in KNOWN_VERIFICATION_POLICIES else "schema_keys"
        pol_args = {"min": 200, "max": 299} if pol_name == "http_status_ok" else {"keys": ["status", "body"]}
        r = _run_custom_case(
            Path(td),
            {"ok": False, "status": 200, "body": "upstream reported logical failure"},
            VerificationPolicy(pol_name, pol_args),
        )
        add("M13a_capability_ok_false_with_200_body", False, r["capability_calls"] == 1, r["goal_status"] == "completed", r)

    # M13b: Canonical R21-C07 ErrorShaped {'error': 'upstream: not found', 'status': 404} under non_empty -> MUST FAIL CLOSED
    with tempfile.TemporaryDirectory() as td:
        r = _run_custom_case(
            Path(td),
            {"error": "upstream: not found", "status": 404},
            VerificationPolicy("non_empty"),
            default_ver={"policy": "non_empty"},
        )
        add("M13b_r21_c07_error_shaped_without_ok_key", False, r["capability_calls"] == 1, r["goal_status"] == "completed", r)

    return rows


def main() -> int:
    rows = run_all_cases()
    for row in rows:
        print(json.dumps(row, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
