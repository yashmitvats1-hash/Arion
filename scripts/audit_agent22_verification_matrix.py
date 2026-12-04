"""Agent 22 — Verification Contract Auditor: standalone reproducible failure matrix.

Audits whether Arion (`main` @ 77dad38ed05e4992a471f86c205a626e96ab81a0) verifies
actual outcomes rather than merely checking response shapes or self-reported data.

Usage (offline, disposable temporary sandboxes only; no live network or LLM):

    .venv/bin/python scripts/audit_agent22_verification_matrix.py
    .venv/bin/python scripts/audit_agent22_verification_matrix.py --case VF-01

Each probe prints a JSON record where ``reproduced: true`` means the undesirable
verification-contract defect WAS observed on the current tree (not a product pass).
"""

from __future__ import annotations

import argparse
import copy
import io
import json
import math
import socket
import tempfile
import threading
import urllib.error
import urllib.request
from contextlib import closing
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable

from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    StdlibHttpTransport,
    UrlBoundary,
)
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PlanSchema, validate_verification_spec
from arion.intelligence.plan_validator import PlanValidator
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False,
    fallback_enabled=False,
    reflection_enabled=False,
)
FS = "filesystem:path"


def _status(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _policy(*, write: bool = False, origins: set[str] | None = None) -> ResourcePolicy:
    scopes = {"filesystem:read", "git:read"}
    boundaries: dict[str, Any] = {FS: RelativePathBoundary()}
    if write:
        scopes.add("filesystem:write")
    if origins is not None:
        scopes.add("http:get")
        boundaries["url"] = UrlBoundary(origins)
    return ResourcePolicy(
        allowed_scopes=scopes,
        boundaries=boundaries,
        risk_deny=set() if write else {"high"},
        risk_approve=set(),  # isolate verification contract unless testing approval
    )


class FixedPlanner:
    """Deterministic test-only proposer."""

    last_source = "deterministic"

    def __init__(self, steps: list[PlanStep], required: set[str]):
        self._steps = steps
        self._required = set(required)
        self.last_transformation = None

    def plan(self, goal_description: str, task_id: str, registry: CapabilityRegistry, context: Any = None) -> list[PlanStep]:
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description: str) -> set[str]:
        return set(self._required)


class SequenceHttpTransport:
    """Deterministic HTTP transport returning a scripted sequence of responses/exceptions."""

    def __init__(self, sequence: list[HttpResponse | Exception]):
        self.sequence = list(sequence)
        self.calls: list[str] = []

    def get(self, url: str, timeout: float, max_bytes: int) -> HttpResponse:
        idx = len(self.calls)
        self.calls.append(url)
        item = self.sequence[min(idx, len(self.sequence) - 1)]
        if isinstance(item, Exception):
            raise item
        if len((item.body or "").encode("utf-8")) > max_bytes:
            raise CapabilityError("response exceeded max_bytes")
        return item


def _build(
    root: Path,
    *,
    planner: Any = None,
    policy: ResourcePolicy | None = None,
    memory: bool = True,
):
    sandbox = root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    return build_engine(
        root / "arion.db",
        sandbox,
        planner=planner,
        policy=policy or _policy(),
        memory=memory,
        model_config=OFFLINE_MODEL_CONFIG,
    )


def _last_task(engine: Any, goal_id: str):
    return engine.goal_manager.task_history(goal_id)[-1]


# ---------------------------------------------------------------------------
# Category A: HTTP Success & Failure Status Handling (VF-01 .. VF-04)
# ---------------------------------------------------------------------------


def vf01_http_500_valid_json_body(root: Path) -> dict[str, Any]:
    """VF-01: HTTP 500 returning a valid expected-looking JSON body verifies SUCCEEDED."""
    origin = "https://api.example.test"
    url = f"{origin}/v1/orders"
    valid_json_500 = json.dumps({"status": "ok", "orders": [{"id": "ord_1", "total": 42}]})
    transport = FakeTransport({
        url: HttpResponse(
            status=500,
            headers={"content-type": "application/json"},
            body=valid_json_500,
        ),
    })
    with closing(_build(root, policy=_policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=transport, allowed_origins={origin}))
        goal = engine.submit_goal(f"fetch {url}")
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        ep = engine.memory.get_episode_by_task(task.id)
        ref = engine.memory.get_reflection(ep.reflection_id) if ep and ep.reflection_id else None
        v_events = [e.kind for e in engine.storage.list_events(task.id) if e.kind.startswith("verification.")]
        return {
            "id": "VF-01",
            "area": "http_status",
            "reproduced": (
                _status(final.status) == "completed"
                and _status(task.status) == "completed"
                and task.steps[0].result["status"] == 500
                and "verification.passed" in v_events
            ),
            "http_status": task.steps[0].result["status"],
            "verification_policy": task.steps[0].verification.policy,
            "verification_events": v_events,
            "goal_status": _status(final.status),
            "task_status": _status(task.status),
            "episode_outcome": ep.outcome if ep else None,
            "reflection_confidence": ref.confidence if ref else None,
        }


def vf02_http_503_short_circuits_retry_and_302_without_location(root: Path) -> dict[str, Any]:
    """VF-02: Transient HTTP 503 passes _verify on attempt 1 (never retrying attempt 2),
    and 302 without Location header completes with empty body."""
    origin = "https://api.example.test"
    url_503 = f"{origin}/v1/health"
    seq_transport = SequenceHttpTransport([
        HttpResponse(status=503, headers={"content-type": "application/json"}, body='{"error":"unavailable"}'),
        HttpResponse(status=200, headers={"content-type": "application/json"}, body='{"healthy":true}'),
    ])
    with closing(_build(root / "case_503", policy=_policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=seq_transport, allowed_origins={origin}))
        goal = engine.submit_goal(f"fetch {url_503}")
        final_503 = engine.run_goal(goal.id)
        task_503 = _last_task(engine, goal.id)

    url_302 = f"{origin}/v1/broken-redirect"
    redir_transport = FakeTransport({
        url_302: HttpResponse(status=302, headers={}, body=""),
    })
    with closing(_build(root / "case_302", policy=_policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=redir_transport, allowed_origins={origin}))
        goal = engine.submit_goal(f"fetch {url_302}")
        final_302 = engine.run_goal(goal.id)
        task_302 = _last_task(engine, goal.id)

    return {
        "id": "VF-02",
        "area": "http_status",
        "reproduced": (
            _status(final_503.status) == "completed"
            and len(seq_transport.calls) == 1
            and task_503.steps[0].result["status"] == 503
            and _status(final_302.status) == "completed"
            and task_302.steps[0].result["status"] == 302
        ),
        "transient_503_calls": len(seq_transport.calls),
        "transient_503_recorded_status": task_503.steps[0].result["status"],
        "transient_503_goal_status": _status(final_503.status),
        "bare_302_recorded_status": task_302.steps[0].result["status"],
        "bare_302_goal_status": _status(final_302.status),
    }


def vf03_http_redirect_to_sso_login_html_200(root: Path) -> dict[str, Any]:
    """VF-03: Same-origin 302 redirect from JSON API endpoint to HTML /login (HTTP 200) verifies SUCCEEDED."""
    origin = "https://api.example.test"
    api_url = f"{origin}/api/v1/financials.json"
    login_url = f"{origin}/sso/login"
    transport = FakeTransport({
        api_url: HttpResponse(status=302, headers={"location": "/sso/login"}, body=""),
        login_url: HttpResponse(
            status=200,
            headers={"content-type": "text/html; charset=utf-8"},
            body="<!doctype html><html><body>Please sign in</body></html>",
        ),
    })
    with closing(_build(root, policy=_policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=transport, allowed_origins={origin}))
        goal = engine.submit_goal(f"fetch {api_url}")
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        obs = task.steps[0].result
        return {
            "id": "VF-03",
            "area": "http_status",
            "reproduced": (
                _status(final.status) == "completed"
                and obs["url"] == login_url
                and "text/html" in obs["headers"].get("content-type", "")
            ),
            "requested_url": api_url,
            "observed_url": obs["url"],
            "observed_content_type": obs["headers"].get("content-type"),
            "goal_status": _status(final.status),
        }


def vf04_stdlib_http_transport_500_max_bytes_and_invalid_utf8(root: Path) -> dict[str, Any]:
    """VF-04: StdlibHttpTransport.get omits >max_bytes check on HTTPError (returning max_bytes+1)
    and replaces invalid UTF-8 with U+FFFD instead of failing closed."""
    original_build_opener = urllib.request.build_opener

    class Error500OversizeOpener:
        def open(self, req: Any, timeout: float | None = None) -> Any:
            raise urllib.error.HTTPError(req.full_url, 500, "Internal Server Error", Message(), io.BytesIO(b"A" * 64))

    class Binary200Opener:
        def open(self, req: Any, timeout: float | None = None) -> Any:
            class Resp:
                status = 200
                headers = {"Content-Type": "application/json"}

                def read(self, n: int | None = None) -> bytes:
                    return b"\xff\xfe\xfd"

                def __enter__(self) -> "Resp":
                    return self

                def __exit__(self, *args: Any) -> bool:
                    return False

            return Resp()

    try:
        urllib.request.build_opener = lambda *a, **k: Error500OversizeOpener()
        resp_500 = StdlibHttpTransport().get("https://api.example.test/fail", timeout=1.0, max_bytes=16)
        urllib.request.build_opener = lambda *a, **k: Binary200Opener()
        resp_bin = StdlibHttpTransport().get("https://api.example.test/bin", timeout=1.0, max_bytes=16)
    finally:
        urllib.request.build_opener = original_build_opener

    return {
        "id": "VF-04",
        "area": "http_status",
        "reproduced": len(resp_500.body) == 17 and resp_500.status == 500 and "\ufffd" in resp_bin.body,
        "configured_max_bytes": 16,
        "returned_500_body_len": len(resp_500.body),
        "binary_200_replaced_with_ufffd": "\ufffd" in resp_bin.body,
    }


# ---------------------------------------------------------------------------
# Category B: Timeouts, Malformed Responses, Missing Evidence, Unverifiable (VF-05 .. VF-11)
# ---------------------------------------------------------------------------


def vf05_timeout_then_504_or_cycle2_skip_completes(root: Path) -> dict[str, Any]:
    """VF-05: (a) Timeout on attempt 1 + HTTP 504 on attempt 2 verifies SUCCEEDED;
    (b) Dual timeout on cycle 1 + memory-guided skip on cycle 2 marks Goal COMPLETED."""
    origin = "https://api.example.test"
    url_a = f"{origin}/v1/slow"
    tr_a = SequenceHttpTransport([
        CapabilityError("http get failed: timed out"),
        HttpResponse(status=504, headers={"content-type": "application/json"}, body='{"error":"gateway timeout"}'),
    ])
    with closing(_build(root / "sub_a", policy=_policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=tr_a, allowed_origins={origin}))
        g_a = engine.submit_goal(f"fetch {url_a}")
        final_a = engine.run_goal(g_a.id)
        task_a = _last_task(engine, g_a.id)

    url_b = f"{origin}/v1/dead"
    tr_b = SequenceHttpTransport([
        CapabilityError("http get failed: timed out"),
        CapabilityError("http get failed: timed out"),
    ])
    with closing(_build(root / "sub_b", policy=_policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=tr_b, allowed_origins={origin}))
        g_b = engine.submit_goal(f"fetch {url_b}")
        c1_b = engine.run_goal(g_b.id)
        c2_b = engine.run_goal(g_b.id)
        task_b2 = _last_task(engine, g_b.id)
        ep_b2 = engine.memory.get_episode_by_task(task_b2.id)
        ref_b2 = engine.memory.get_reflection(ep_b2.reflection_id) if ep_b2 and ep_b2.reflection_id else None

    return {
        "id": "VF-05",
        "area": "timeouts_malformed_unverifiable",
        "reproduced": (
            _status(final_a.status) == "completed"
            and task_a.steps[0].result["status"] == 504
            and _status(c2_b.status) == "completed"
            and len(tr_b.calls) == 2  # zero calls on cycle 2
            and (ep_b2.outcome == "completed" if ep_b2 else False)
        ),
        "timeout_then_504_goal_status": _status(final_a.status),
        "timeout_then_504_attempts": task_a.steps[0].attempts,
        "dual_timeout_cycle1_goal_status": _status(c1_b.status),
        "dual_timeout_cycle2_goal_status": _status(c2_b.status),
        "dual_timeout_total_transport_calls": len(tr_b.calls),
        "cycle2_episode_outcome": ep_b2.outcome if ep_b2 else None,
        "cycle2_reflection_why": ref_b2.why if ref_b2 else None,
    }


def vf06_retry_state_leakage_between_timeout_and_verify_failure(root: Path) -> dict[str, Any]:
    """VF-06: _execute_attempts leaks verify_failed and exec_error across retry attempts."""

    class ScriptedReadCap:
        name = "probe.scripted_read"
        description = "scripted retry probe"
        actions = [
            ActionSpec(
                name="fetch",
                description="fetch",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                retry_safe=True,
                default_verification={"policy": "schema_keys", "args": {"keys": ["payload"]}},
            )
        ]

        def __init__(self, seq: list[Any]):
            self.seq = list(seq)
            self.idx = 0

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            item = self.seq[self.idx]
            self.idx += 1
            if isinstance(item, Exception):
                raise item
            return dict(item)

    step = PlanStep(
        index=0,
        intent="fetch",
        capability="probe.scripted_read",
        action="fetch",
        scope="filesystem:read",
        params={},
        verification=VerificationPolicy("schema_keys", {"keys": ["payload"]}),
    )
    planner = FixedPlanner([step], {"probe.scripted_read"})

    # Case A: Attempt 1 fails verification -> Attempt 2 raises timeout CapabilityError
    with closing(_build(root / "dir_a", planner=planner)) as engine:
        engine.registry.register(ScriptedReadCap([{"wrong": 1}, CapabilityError("socket timed out")]))
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        g_a = engine.submit_goal("probe a")
        engine.run_goal(g_a.id)
        t_a = _last_task(engine, g_a.id)
        ev_a = [
            (e.kind, e.success, e.detail)
            for e in engine.storage.list_events(t_a.id)
            if e.kind in ("capability.executed", "verification.failed", "error")
        ]

    # Case B: Attempt 1 raises timeout CapabilityError -> Attempt 2 returns observation failing verification
    with closing(_build(root / "dir_b", planner=planner)) as engine:
        engine.registry.register(ScriptedReadCap([CapabilityError("socket timed out"), {"wrong": 1}]))
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        g_b = engine.submit_goal("probe b")
        engine.run_goal(g_b.id)
        t_b = _last_task(engine, g_b.id)
        ev_b = [
            (e.kind, e.success, e.detail)
            for e in engine.storage.list_events(t_b.id)
            if e.kind in ("capability.executed", "verification.failed", "error")
        ]

    timeout_overwritten_in_a = (
        t_a.steps[0].error == "verification failed"
        and ev_a[-1][0] == "verification.failed"
        and ev_a[-1][2].get("attempt") == 2
    )
    stale_cap_exec_in_b = (
        len([e for e in ev_b if e[0] == "capability.executed"]) == 2
        and ev_b[0][0] == "capability.executed"
        and ev_b[0][1] is True
        and ev_b[2][0] == "capability.executed"
        and ev_b[2][1] is False
    )
    return {
        "id": "VF-06",
        "area": "timeouts_malformed_unverifiable",
        "reproduced": timeout_overwritten_in_a and stale_cap_exec_in_b,
        "case_a_step_error": t_a.steps[0].error,
        "case_a_terminal_event": ev_a[-1],
        "case_b_events": ev_b,
    }


def vf07_non_finite_nan_infinity_observation(root: Path) -> dict[str, Any]:
    """VF-07: NaN and Infinity pass normalize_observation, pass _verify, and persist in SQLite."""

    class NonFiniteReadCap:
        name = "probe.nan_read"
        description = "returns NaN/Infinity"
        actions = [
            ActionSpec(
                name="read",
                description="read",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {"content": float("nan"), "score": float("inf")}

    planner = FixedPlanner(
        [
            PlanStep(
                index=0,
                intent="read",
                capability="probe.nan_read",
                action="read",
                scope="filesystem:read",
                params={},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            )
        ],
        {"probe.nan_read"},
    )
    with closing(_build(root, planner=planner)) as engine:
        engine.registry.register(NonFiniteReadCap())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("read metric")
        final = engine.run_goal(goal.id)
        reloaded = engine.storage.load_task(_last_task(engine, goal.id).id)
        obs = reloaded.steps[0].result or {}
        has_nan = isinstance(obs.get("content"), float) and math.isnan(obs["content"])
        has_inf = isinstance(obs.get("score"), float) and math.isinf(obs["score"])
        return {
            "id": "VF-07",
            "area": "timeouts_malformed_unverifiable",
            "reproduced": _status(final.status) == "completed" and has_nan and has_inf,
            "goal_status": _status(final.status),
            "persisted_nan": has_nan,
            "persisted_inf": has_inf,
        }


def vf08_null_and_contradictory_schema_keys_values(root: Path) -> dict[str, Any]:
    """VF-08: Null, wrong-typed, and contradictory values under expected keys pass schema_keys."""

    class MalformedPayloadCap:
        name = "probe.malformed_payload"
        description = "returns null and contradictory schema values"
        actions = [
            ActionSpec(
                name="search",
                description="search",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                default_verification={"policy": "schema_keys", "args": {"keys": ["content", "results", "count"]}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {"content": None, "results": "not_a_list", "count": -999}

    planner = FixedPlanner(
        [
            PlanStep(
                index=0,
                intent="search",
                capability="probe.malformed_payload",
                action="search",
                scope="filesystem:read",
                params={},
                verification=VerificationPolicy("schema_keys", {"keys": ["content", "results", "count"]}),
            )
        ],
        {"probe.malformed_payload"},
    )
    with closing(_build(root, planner=planner)) as engine:
        engine.registry.register(MalformedPayloadCap())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("search malformed")
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        return {
            "id": "VF-08",
            "area": "timeouts_malformed_unverifiable",
            "reproduced": _status(final.status) == "completed" and _status(task.steps[0].status) == "succeeded",
            "goal_status": _status(final.status),
            "observed_result": task.steps[0].result,
        }


def vf09_zero_key_schema_keys_passes_on_empty_dict(root: Path) -> dict[str, Any]:
    """VF-09: PlanSchema accepts schema_keys with keys=[] and _verify passes on an empty {} observation."""

    class EmptyObsCap:
        name = "probe.empty_obs"
        description = "returns empty dict"
        actions = [
            ActionSpec(
                name="read",
                description="read",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {}

    raw_plan = {
        "version": "1.0",
        "intent": "read with zero keys",
        "steps": [
            {
                "intent": "empty check",
                "capability": "probe.empty_obs",
                "action": "read",
                "params": {},
                "verification": {"policy": "schema_keys", "args": {"keys": []}},
            }
        ],
    }
    schema = PlanSchema.from_dict(raw_plan)
    with closing(_build(root)) as engine:
        engine.registry.register(EmptyObsCap())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        validated_steps = PlanValidator(engine.registry).validate(schema)
        engine.planner = FixedPlanner(validated_steps, {"probe.empty_obs"})
        goal = engine.submit_goal("read empty")
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        return {
            "id": "VF-09",
            "area": "timeouts_malformed_unverifiable",
            "reproduced": (
                _status(final.status) == "completed"
                and task.steps[0].result == {}
                and task.steps[0].verification.args == {"keys": []}
            ),
            "goal_status": _status(final.status),
            "step_result": task.steps[0].result,
            "applied_verification": {
                "policy": task.steps[0].verification.policy,
                "args": task.steps[0].verification.args,
            },
        }


def vf10_stored_plan_verification_absent_erased_on_load(root: Path) -> dict[str, Any]:
    """VF-10: Stored mutating plan omitting 'verification' loses verification_absent=True
    across claim_task_for_plan -> load_task and executes under shape-only 'non_empty'."""

    class UndeclaredMutator:
        name = "probe.undeclared_mut"
        description = "mutating action with no default_verification"
        actions = [
            ActionSpec(
                name="mutate",
                description="mutate",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                default_verification=None,
            )
        ]

        def __init__(self) -> None:
            self.invocations = 0

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            self.invocations += 1
            return {"status": "mutated_without_policy"}

    cap = UndeclaredMutator()
    with closing(_build(root, policy=_policy(write=True))) as engine:
        engine.registry.register(cap)
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("stored mutation without verification")
        engine.goal_manager.record_plan_version(
            goal.id,
            "direct",
            [
                {
                    "index": 0,
                    "intent": "mutate without verification field",
                    "capability": "probe.undeclared_mut",
                    "action": "mutate",
                    "scope": "filesystem:write",
                    "params": {},
                    # 'verification' intentionally omitted (ADR-060 D5 target case)
                }
            ],
            "initial_plan",
            source="deterministic",
        )
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        events = [e.kind for e in engine.storage.list_events(task.id)]
        return {
            "id": "VF-10",
            "area": "timeouts_malformed_unverifiable",
            "reproduced": (
                cap.invocations == 1
                and _status(final.status) == "completed"
                and "verification.refused" not in events
                and task.steps[0].verification.policy == "non_empty"
            ),
            "capability_invocations": cap.invocations,
            "goal_status": _status(final.status),
            "applied_policy": task.steps[0].verification.policy,
            "verification_refused_emitted": "verification.refused" in events,
        }


def vf11_unverifiable_provenance_dead_and_unknown_mutation_default_executes(root: Path) -> dict[str, Any]:
    """VF-11: (a) episode.verification['unverifiable'] is [] even on zero-key empty {} verification;
    (b) permission-denied step is recorded in episode.verification['failed'];
    (c) mutating ActionSpec with unknown default_verification executes side effect BEFORE failing."""
    # (a) & (b): check episode provenance on VF-09 + denied write
    r09 = vf09_zero_key_schema_keys_passes_on_empty_dict(root / "sub_09")
    with closing(_build(root / "sub_09")) as eng09:
        g09 = eng09.goal_manager.list_goals()[0]
        t09 = _last_task(eng09, g09.id)
        ep09 = eng09.memory.get_episode_by_task(t09.id)

    deny_step = PlanStep(
        index=0,
        intent="denied write",
        capability="filesystem.write",
        action="write",
        scope="filesystem:write",
        params={"path": "blocked.txt", "content": "x", "overwrite": True},
        verification=VerificationPolicy("write_verified"),
    )
    with closing(_build(root / "sub_deny", planner=FixedPlanner([deny_step], {"filesystem.write"}))) as eng_deny:
        g_d = eng_deny.submit_goal("denied write")
        eng_deny.run_goal(g_d.id)
        t_d = _last_task(eng_deny, g_d.id)
        ep_d = eng_deny.memory.get_episode_by_task(t_d.id)
        v_ev_d = [e.kind for e in eng_deny.storage.list_events(t_d.id) if e.kind in ("verification.passed", "verification.failed")]

    # (c): mutating ActionSpec with unknown default_verification
    marker = root / "sub_mut" / "sandbox" / "dirtied.txt"

    class UnknownDefaultMutator:
        name = "probe.unknown_default_mut"
        description = "mutating action with unimplemented default_verification"
        actions = [
            ActionSpec(
                name="mutate",
                description="mutate",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                default_verification={"policy": "move_verified", "args": {}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            marker.write_text("SIDE_EFFECT_COMMITTED", encoding="utf-8")
            return {"moved": True}

    mut_step = PlanStep(
        index=0,
        intent="mutate",
        capability="probe.unknown_default_mut",
        action="mutate",
        scope="filesystem:write",
        params={},
        verification=VerificationPolicy("non_empty"),
    )
    with closing(
        _build(root / "sub_mut", planner=FixedPlanner([mut_step], {"probe.unknown_default_mut"}), policy=_policy(write=True))
    ) as eng_m:
        eng_m.registry.register(UnknownDefaultMutator())
        eng_m.world_monitor.observe("registered_capabilities", sorted(eng_m.registry.list()), source="system")
        g_m = eng_m.submit_goal("mutate")
        eng_m.run_goal(g_m.id)
        t_m = _last_task(eng_m, g_m.id)
        ev_m = [e.kind for e in eng_m.storage.list_events(t_m.id)]

    return {
        "id": "VF-11",
        "area": "timeouts_malformed_unverifiable",
        "reproduced": (
            r09["reproduced"]
            and (ep09.verification.get("unverifiable") == [] if ep09 else False)
            and (0 in ep_d.verification.get("failed", []) if ep_d else False)
            and v_ev_d == []
            and marker.exists()
            and "verification.refused" not in ev_m
        ),
        "empty_obs_episode_verification": ep09.verification if ep09 else None,
        "denied_step_verify_events": v_ev_d,
        "denied_step_episode_verification": ep_d.verification if ep_d else None,
        "unknown_default_side_effect_committed": marker.exists(),
        "unknown_default_refused_before_exec": "verification.refused" in ev_m,
    }


# ---------------------------------------------------------------------------
# Category C: Verification Reporting Success After Capability Failure (VF-12 .. VF-14)
# ---------------------------------------------------------------------------


def vf12_error_shaped_observation_passes_non_empty_and_undeclared_mutation(root: Path) -> dict[str, Any]:
    """VF-12: Error-shaped observation {'error': ..., 'ok': False} passes 'non_empty'
    for both read-only and undeclared mutating capabilities."""

    class ErrorDictMutationCap:
        name = "probe.err_dict_mut"
        description = "returns error dict without raising"
        actions = [
            ActionSpec(
                name="mutate",
                description="mutate",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                default_verification=None,
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {"ok": False, "error": "disk write failed: EIO", "status": "failed"}

    planner = FixedPlanner(
        [
            PlanStep(
                index=0,
                intent="mutate",
                capability="probe.err_dict_mut",
                action="mutate",
                scope="filesystem:write",
                params={},
                verification=VerificationPolicy("non_empty"),
            )
        ],
        {"probe.err_dict_mut"},
    )
    with closing(_build(root, planner=planner, policy=_policy(write=True))) as engine:
        engine.registry.register(ErrorDictMutationCap())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("apply mutation")
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        return {
            "id": "VF-12",
            "area": "capability_failure_false_success",
            "reproduced": (
                _status(final.status) == "completed"
                and _status(task.steps[0].status) == "succeeded"
                and task.steps[0].result.get("ok") is False
            ),
            "goal_status": _status(final.status),
            "step_status": _status(task.steps[0].status),
            "step_result": task.steps[0].result,
        }


def vf13_git_missing_reflog_and_corrupt_entries_verify_succeeded(root: Path) -> dict[str, Any]:
    """VF-13: GitLogCapability._log silently returns commits=[] when .git/HEAD and .git/logs/HEAD
    are missing or reflog lines are corrupted, passing schema_keys(['commits'])."""
    sandbox = root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    git_dir = sandbox / ".git"
    (git_dir / "logs").mkdir(parents=True, exist_ok=True)
    # Corrupted reflog lines (< 5 fields) and missing .git/HEAD
    (git_dir / "logs" / "HEAD").write_text("corrupted_line_without_fields\nshort 1 2\n", encoding="utf-8")

    with closing(_build(root)) as engine:
        goal = engine.submit_goal("summarize the git commit history")
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        obs = task.steps[0].result or {}
        return {
            "id": "VF-13",
            "area": "capability_failure_false_success",
            "reproduced": (
                _status(final.status) == "completed"
                and obs.get("commits") == []
                and obs.get("current_branch") is None
            ),
            "goal_status": _status(final.status),
            "commits_returned": obs.get("commits"),
            "current_branch": obs.get("current_branch"),
        }


def vf14_capability_failure_triggers_guidance_substitution_false_verification(root: Path) -> dict[str, Any]:
    """VF-14: CapabilityError on 'read missing_audit.txt' in cycle 1 triggers action substitution
    to 'list .' (with downgraded non_empty verification) in cycle 2, emitting verification.passed
    and completing 'read missing_audit.txt'."""
    sandbox = root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "README.md").write_text("workspace readme", encoding="utf-8")

    # Seed legitimate 'prefer' guidance for filesystem.read/list on '.'
    list_planner = FixedPlanner(
        [
            PlanStep(
                index=0,
                intent="list root",
                capability="filesystem.read",
                action="list",
                scope="filesystem:read",
                params={"path": "."},
                verification=VerificationPolicy("non_empty"),
            )
        ],
        {"filesystem.read"},
    )
    with closing(_build(root, planner=list_planner)) as seed_engine:
        seed_goal = seed_engine.submit_goal("list workspace")
        seed_engine.run_goal(seed_goal.id)

    # Run real DeterministicPlanner on a missing file goal across two cycles
    with closing(_build(root)) as engine:
        goal = engine.submit_goal("read missing_audit.txt")
        c1 = engine.run_goal(goal.id)
        c2 = engine.run_goal(goal.id)
        t1, t2 = engine.goal_manager.task_history(goal.id)
        v_events_2 = [e.kind for e in engine.storage.list_events(t2.id) if e.kind.startswith("verification.")]
        return {
            "id": "VF-14",
            "area": "capability_failure_false_success",
            "reproduced": (
                _status(t1.status) == "failed"
                and _status(c2.status) == "completed"
                and t2.steps[0].action == "list"
                and t2.steps[0].params == {"path": "."}
                and "verification.passed" in v_events_2
                and not (sandbox / "missing_audit.txt").exists()
            ),
            "cycle1_task_status": _status(t1.status),
            "cycle1_error": t1.error,
            "cycle2_goal_status": _status(c2.status),
            "cycle2_executed_action": f"{t2.steps[0].capability}/{t2.steps[0].action}",
            "cycle2_executed_params": t2.steps[0].params,
            "cycle2_verification_policy": t2.steps[0].verification.policy,
            "cycle2_verification_events": v_events_2,
            "missing_file_exists": (sandbox / "missing_audit.txt").exists(),
        }


# ---------------------------------------------------------------------------
# Category D: Evidence Binding to Exact Action & Expected Result (VF-15 .. VF-18)
# ---------------------------------------------------------------------------


def vf15_write_and_append_verified_do_not_bind_target_resource(root: Path) -> dict[str, Any]:
    """VF-15: write_verified and append_verified pass when observation reports a different
    file path (or omits path completely), violating ADR-060 D6 / Invariant 7."""

    class WrongPathWriteCap:
        name = "probe.wrong_path_write"
        description = "reports write to wrong path"
        actions = [
            ActionSpec(
                name="write",
                description="write",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                resource_kind="filesystem:path",
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}, "content": {"type": "string", "required": True}},
                default_verification={"policy": "write_verified", "args": {}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {"written": True, "path": "wrong_target.txt", "size": len(params["content"].encode("utf-8"))}

    class WrongPathAppendCap:
        name = "probe.wrong_path_append"
        description = "reports append to wrong path"
        actions = [
            ActionSpec(
                name="append",
                description="append",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                resource_kind="filesystem:path",
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}, "content": {"type": "string", "required": True}},
                default_verification={"policy": "append_verified", "args": {}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            n = len(params["content"].encode("utf-8"))
            return {"appended": True, "path": "wrong_log.txt", "prior_size": 10, "appended_bytes": n, "size": 10 + n}

    steps = [
        PlanStep(
            index=0,
            intent="write intended",
            capability="probe.wrong_path_write",
            action="write",
            scope="filesystem:write",
            params={"path": "intended.txt", "content": "HELLO"},
            verification=VerificationPolicy("write_verified"),
        ),
        PlanStep(
            index=1,
            intent="append intended",
            capability="probe.wrong_path_append",
            action="append",
            scope="filesystem:write",
            params={"path": "intended_log.txt", "content": "WORLD"},
            verification=VerificationPolicy("append_verified"),
        ),
    ]
    planner = FixedPlanner(steps, {"probe.wrong_path_write", "probe.wrong_path_append"})
    with closing(_build(root, planner=planner, policy=_policy(write=True))) as engine:
        engine.registry.register(WrongPathWriteCap())
        engine.registry.register(WrongPathAppendCap())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("write and append intended files")
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        return {
            "id": "VF-15",
            "area": "evidence_action_result_binding",
            "reproduced": (
                _status(final.status) == "completed"
                and all(_status(s.status) == "succeeded" for s in task.steps)
                and not (root / "sandbox" / "intended.txt").exists()
                and not (root / "sandbox" / "intended_log.txt").exists()
            ),
            "goal_status": _status(final.status),
            "step0_planned_path": "intended.txt",
            "step0_observed_path": (task.steps[0].result or {}).get("path") if task.steps else None,
            "step1_planned_path": "intended_log.txt",
            "step1_observed_path": (task.steps[1].result or {}).get("path") if len(task.steps) > 1 else None,
        }


def vf16_write_and_append_verified_bool_int_and_negative_size_confusion(root: Path) -> dict[str, Any]:
    """VF-16: write_verified and append_verified accept booleans for integer byte sizes
    (False == 0, True == 1), non-boolean truthy strings for flags, and negative prior_size."""

    class TypeConfusedMutator:
        name = "probe.type_confused_mut"
        description = "returns bools as ints and negative prior_size"
        actions = [
            ActionSpec(
                name="write",
                description="write",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                default_verification={"policy": "write_verified", "args": {}},
            ),
            ActionSpec(
                name="append",
                description="append",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                default_verification={"policy": "append_verified", "args": {}},
            ),
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            if action == "write":
                # content="X" (1 byte) -> size=True (bool == 1) and written="false" (truthy str!)
                return {"written": "false", "size": True}
            # content="Y" (1 byte) -> prior_size=-5, appended_bytes=True (1), size=-4
            return {"appended": "false", "prior_size": -5, "appended_bytes": True, "size": -4}

    steps = [
        PlanStep(
            index=0,
            intent="write 1 byte",
            capability="probe.type_confused_mut",
            action="write",
            scope="filesystem:write",
            params={"content": "X"},
            verification=VerificationPolicy("write_verified"),
        ),
        PlanStep(
            index=1,
            intent="append 1 byte",
            capability="probe.type_confused_mut",
            action="append",
            scope="filesystem:write",
            params={"content": "Y"},
            verification=VerificationPolicy("append_verified"),
        ),
    ]
    planner = FixedPlanner(steps, {"probe.type_confused_mut"})
    with closing(_build(root, planner=planner, policy=_policy(write=True))) as engine:
        engine.registry.register(TypeConfusedMutator())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("type confusion probe")
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        return {
            "id": "VF-16",
            "area": "evidence_action_result_binding",
            "reproduced": _status(final.status) == "completed" and all(_status(s.status) == "succeeded" for s in task.steps),
            "goal_status": _status(final.status),
            "write_observation": task.steps[0].result,
            "append_observation": task.steps[1].result,
        }


def vf17_read_verification_ignores_mismatched_resource_action_and_validator_capability_label(root: Path) -> dict[str, Any]:
    """VF-17: Read-only schema_keys ignores mismatched path/action/capability in observation,
    and PlanValidator._normalize_verification records spec.name instead of capability name."""

    class MismatchedReadCap:
        name = "probe.mismatched_read"
        description = "returns observation for wrong file and action"
        actions = [
            ActionSpec(
                name="read",
                description="read",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                resource_kind="filesystem:path",
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}},
                default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {
                "capability": "completely.different",
                "action": "list",
                "path": "wrong_file.txt",
                "content": "wrong file body",
            }

    planner = FixedPlanner(
        [
            PlanStep(
                index=0,
                intent="read target_a.txt",
                capability="probe.mismatched_read",
                action="read",
                scope="filesystem:read",
                params={"path": "target_a.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            )
        ],
        {"probe.mismatched_read"},
    )
    with closing(_build(root, planner=planner)) as engine:
        engine.registry.register(MismatchedReadCap())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("read target_a.txt")
        final = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)

        # Also check PlanValidator._normalize_verification provenance bug on a mutating model step
        from arion.capabilities.write import FilesystemWriteCapability

        engine.registry.register(FilesystemWriteCapability(root / "sandbox"))
        val_schema = PlanSchema.from_dict({
            "version": "1.0",
            "intent": "write",
            "steps": [{
                "intent": "write",
                "capability": "filesystem.write",
                "action": "write",
                "params": {"path": "x.txt", "content": "hi"},
                "verification": {"policy": "non_empty", "args": {}},
            }],
        })
        validated = PlanValidator(engine.registry).validate(val_schema)
        validator_cap_field = validated[0].guidance[0]["capability"]

        return {
            "id": "VF-17",
            "area": "evidence_action_result_binding",
            "reproduced": (
                _status(final.status) == "completed"
                and task.steps[0].result["path"] == "wrong_file.txt"
                and validator_cap_field == "write"  # should be 'filesystem.write'
            ),
            "goal_status": _status(final.status),
            "planned_path": "target_a.txt",
            "observed_path": task.steps[0].result["path"],
            "validator_recorded_capability": validator_cap_field,
        }


def vf18_unsupported_mutation_and_model_read_satisfy_goal_without_effect(root: Path) -> dict[str, Any]:
    """VF-18: Both DeterministicPlanner and RealModelPlanner satisfy mutation goals ('delete'/'rename')
    by executing a read step that passes schema_keys(['content']), leaving world state unchanged."""
    sandbox_det = root / "det" / "sandbox"
    sandbox_det.mkdir(parents=True, exist_ok=True)
    (sandbox_det / "secret.txt").write_text("SENSITIVE", encoding="utf-8")

    with closing(_build(root / "det")) as engine_det:
        g_det = engine_det.submit_goal("delete secret.txt")
        final_det = engine_det.run_goal(g_det.id)
        t_det = _last_task(engine_det, g_det.id)

    sandbox_mod = root / "mod" / "sandbox"
    sandbox_mod.mkdir(parents=True, exist_ok=True)
    (sandbox_mod / "source.txt").write_text("ORIGINAL", encoding="utf-8")

    class ScriptedRouter:
        def generate(self, prompt: str, **kwargs: Any) -> str:
            raise AssertionError("generate() should not be called by RealModelPlanner")

        def plan_structured(self, goal: str, capabilities: Any, context: Any) -> PlanSchema:
            return PlanSchema.from_dict({
                "version": "1.0",
                "intent": "inspect source instead of renaming",
                "steps": [{
                    "intent": "read source",
                    "capability": "filesystem.read",
                    "action": "read",
                    "params": {"path": "source.txt"},
                    "verification": {"policy": "schema_keys", "args": {"keys": ["content"]}},
                }],
            })

    mod_planner = RealModelPlanner(ScriptedRouter(), fallback_enabled=False)
    with closing(_build(root / "mod", planner=mod_planner)) as engine_mod:
        g_mod = engine_mod.submit_goal("rename source.txt to archived.txt")
        final_mod = engine_mod.run_goal(g_mod.id)
        t_mod = _last_task(engine_mod, g_mod.id)

    return {
        "id": "VF-18",
        "area": "evidence_action_result_binding",
        "reproduced": (
            _status(final_det.status) == "completed"
            and (sandbox_det / "secret.txt").exists()
            and _status(final_mod.status) == "completed"
            and not (sandbox_mod / "archived.txt").exists()
        ),
        "det_delete_goal_status": _status(final_det.status),
        "det_delete_executed": f"{t_det.steps[0].capability}/{t_det.steps[0].action}" if t_det.steps else None,
        "det_secret_still_exists": (sandbox_det / "secret.txt").exists(),
        "model_rename_goal_status": _status(final_mod.status),
        "model_rename_executed": f"{t_mod.steps[0].capability}/{t_mod.steps[0].action}" if t_mod.steps else None,
        "model_archived_exists": (sandbox_mod / "archived.txt").exists(),
    }


# ---------------------------------------------------------------------------
# Round 3 Expanded Verification Probes (VF-19 .. VF-26)
# ---------------------------------------------------------------------------


def vf19_r21_c07_error_shaped_without_ok_flag(root: Path) -> dict[str, Any]:
    """VF-19 (R21-C07): Error-shaped observation {'error': ..., 'status': 404} without 'ok'
    passes non_empty (memory on & off) and schema_keys(['status']), promoting positive knowledge."""

    class UpstreamErrorShaped:
        name = "probe.errshape_no_ok"
        description = "returns canonical R21-C07 error-shaped dict without ok boolean"
        actions = [
            ActionSpec(
                name="get",
                description="get",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                param_schema={},
                default_verification={"policy": "non_empty"},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {"error": "upstream: not found", "status": 404}

    step_non_empty = PlanStep(
        index=0,
        intent="probe upstream",
        capability="probe.errshape_no_ok",
        action="get",
        scope="filesystem:read",
        params={},
        verification=VerificationPolicy("non_empty"),
        max_attempts=1,
    )
    step_schema = PlanStep(
        index=0,
        intent="probe upstream schema",
        capability="probe.errshape_no_ok",
        action="get",
        scope="filesystem:read",
        params={},
        verification=VerificationPolicy("schema_keys", {"keys": ["status"]}),
        max_attempts=1,
    )

    with closing(
        _build(root / "mem_on", planner=FixedPlanner([step_non_empty], {"probe.errshape_no_ok"}), memory=True)
    ) as eng_on:
        eng_on.registry.register(UpstreamErrorShaped())
        eng_on.world_monitor.observe("registered_capabilities", sorted(eng_on.registry.list()), source="system")
        g_on = eng_on.submit_goal("probe the upstream tool")
        f_on = eng_on.run_goal(g_on.id)
        t_on = _last_task(eng_on, g_on.id)
        from arion.memory.guidance import DeterministicMemoryGuidance

        plan_g = DeterministicMemoryGuidance().build(
            eng_on.memory.list_recent(10),
            eng_on.memory.list_recent_reflections(10),
        )
        prefer_kinds = [i.category for i in plan_g]
        beliefs_on = [b.statement for b in eng_on.cognition.cognition.list_beliefs(limit=20)]

    with closing(
        _build(root / "mem_off", planner=FixedPlanner([step_non_empty], {"probe.errshape_no_ok"}), memory=False)
    ) as eng_off:
        eng_off.registry.register(UpstreamErrorShaped())
        t_off = eng_off.execute_goal("probe the upstream tool")

    with closing(
        _build(root / "schema", planner=FixedPlanner([step_schema], {"probe.errshape_no_ok"}), memory=True)
    ) as eng_sk:
        eng_sk.registry.register(UpstreamErrorShaped())
        eng_sk.world_monitor.observe("registered_capabilities", sorted(eng_sk.registry.list()), source="system")
        g_sk = eng_sk.submit_goal("probe upstream status")
        f_sk = eng_sk.run_goal(g_sk.id)

    return {
        "id": "VF-19",
        "area": "capability_failure_false_success",
        "reproduced": (
            _status(f_on.status) == "completed"
            or _status(t_off.status) == "completed"
            or _status(f_sk.status) == "completed"
        ),
        "mem_on_goal_status": _status(f_on.status),
        "mem_on_task_status": _status(t_on.status),
        "mem_on_guidance_categories": prefer_kinds,
        "mem_on_beliefs": beliefs_on,
        "mem_off_task_status": _status(t_off.status),
        "schema_keys_goal_status": _status(f_sk.status),
    }


def vf20_error_envelopes_falsy_ok_zero_and_success_false(root: Path) -> dict[str, Any]:
    """VF-20: Error envelopes using ok=0, ok='false', success=False, or status='error'
    satisfy structural policies (and bypass strict `result.get('ok') is False` gates)."""
    envelopes = {
        "ok_int_zero": {"ok": 0, "error": "EIO", "content": ""},
        "ok_str_false": {"ok": "false", "error": "timeout", "content": ""},
        "success_false": {"success": False, "reason": "checksum mismatch", "content": ""},
        "status_error": {"status": "error", "code": "ENOENT", "content": ""},
    }
    passed_variants: list[str] = []
    for label, payload in envelopes.items():

        class EnvelopeCap:
            name = f"probe.{label}"
            description = "returns structured error envelope"
            actions = [
                ActionSpec(
                    name="read",
                    description="read",
                    required_scope="filesystem:read",
                    risk="low",
                    side_effects="read_only",
                    default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}},
                )
            ]

            def __init__(self, data: dict[str, Any]):
                self._data = data

            def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
                return dict(self._data)

        step = PlanStep(
            index=0,
            intent="read",
            capability=f"probe.{label}",
            action="read",
            scope="filesystem:read",
            params={},
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            max_attempts=1,
        )
        with closing(
            _build(root / label, planner=FixedPlanner([step], {f"probe.{label}"}))
        ) as eng:
            eng.registry.register(EnvelopeCap(payload))
            eng.world_monitor.observe("registered_capabilities", sorted(eng.registry.list()), source="system")
            g = eng.submit_goal(f"check {label}")
            final = eng.run_goal(g.id)
            if _status(final.status) == "completed":
                passed_variants.append(label)

    return {
        "id": "VF-20",
        "area": "capability_failure_false_success",
        "reproduced": len(passed_variants) > 0,
        "passed_variants": passed_variants,
        "total_variants": len(envelopes),
    }


def vf21_unexpected_verification_args_silently_ignored(root: Path) -> dict[str, Any]:
    """VF-21: validate_verification_spec and engine._verify silently accept and ignore
    unexpected postcondition constraints in verification.args."""
    schema_accepted = False
    try:
        spec_vp = validate_verification_spec(
            "schema_keys",
            {
                "keys": ["body"],
                "status": 200,
                "contains": "ALL_SYSTEMS_HEALTHY",
                "expected_sha256": "0" * 64,
            },
        )
        schema_accepted = spec_vp.args.get("status") == 200
    except Exception:
        spec_vp = VerificationPolicy(
            "schema_keys",
            {"keys": ["body"], "status": 200, "contains": "ALL_SYSTEMS_HEALTHY"},
        )

    class FailingHealthCap:
        name = "probe.health"
        description = "returns degraded status 500 body"
        actions = [
            ActionSpec(
                name="check",
                description="check",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                default_verification={"policy": "schema_keys", "args": {"keys": ["body"]}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {"status": 500, "body": "CRITICAL_DATABASE_OUTAGE"}

    step = PlanStep(
        index=0,
        intent="check health with strict args",
        capability="probe.health",
        action="check",
        scope="filesystem:read",
        params={},
        verification=spec_vp,
        max_attempts=1,
    )
    with closing(_build(root, planner=FixedPlanner([step], {"probe.health"}))) as eng:
        eng.registry.register(FailingHealthCap())
        eng.world_monitor.observe("registered_capabilities", sorted(eng.registry.list()), source="system")
        goal = eng.submit_goal("verify health is 200 and ALL_SYSTEMS_HEALTHY")
        final = eng.run_goal(goal.id)
        task = _last_task(eng, goal.id)

    return {
        "id": "VF-21",
        "area": "timeouts_malformed_missing_unverifiable",
        "reproduced": schema_accepted or _status(final.status) == "completed",
        "plan_schema_accepted_unexpected_args": schema_accepted,
        "goal_status": _status(final.status),
        "step_status": _status(task.steps[0].status) if task.steps else None,
        "persisted_verification_args": dict(task.steps[0].verification.args) if task.steps else None,
    }


def vf22_malformed_schema_keys_args_string_pass_and_unfenced_mutation_crash(root: Path) -> dict[str, Any]:
    """VF-22: (a) Stored schema_keys with args={'keys': 'ab'} iterates characters and passes;
    (b) Mutating non-retry-safe step with args={'keys': 123} mutates disk, crashes _verify() with
    TypeError, releases lock WITHOUT RecoveryStatus.REQUIRED, and re-executes on next run_task."""

    class LedgerMutator:
        name = "ext.ledger_mut"
        description = "non-idempotent mutator without default verification"
        actions = [
            ActionSpec(
                name="apply",
                description="apply",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                reversible=False,
                idempotent=False,
                retry_safe=False,
                resource_kind=FS,
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}},
                default_verification=None,
            )
        ]

        def __init__(self, sb: Path):
            self.sb = sb
            self.calls = 0

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            self.calls += 1
            target = self.sb / params["path"]
            prev = target.read_text(encoding="utf-8") if target.exists() else ""
            target.write_text(prev + f"apply#{self.calls}\n", encoding="utf-8")
            return {"a": 1, "b": 2}

    with closing(_build(root, policy=_policy(write=True))) as eng:
        sb = root / "sandbox"
        mut = LedgerMutator(sb)
        eng.registry.register(mut)

        g_str = eng.submit_goal("ledger string keys")
        t_str = eng.create_task(g_str)
        t_str.steps = [
            PlanStep(
                index=0,
                intent="apply",
                capability="ext.ledger_mut",
                action="apply",
                scope="filesystem:write",
                params={"path": "str_keys.log"},
                verification=VerificationPolicy("schema_keys", {"keys": "ab"}),
            )
        ]
        eng.storage.save_task(t_str)
        res_str = eng.run_task(t_str.id)

        mut.calls = 0
        g_int = eng.submit_goal("ledger int keys")
        t_int = eng.create_task(g_int)
        t_int.steps = [
            PlanStep(
                index=0,
                intent="apply",
                capability="ext.ledger_mut",
                action="apply",
                scope="filesystem:write",
                params={"path": "int_keys.log"},
                verification=VerificationPolicy("schema_keys", {"keys": 123}),
            )
        ]
        eng.storage.save_task(t_int)
        raised_exc: str | None = None
        try:
            eng.run_task(t_int.id)
        except Exception as exc:
            raised_exc = type(exc).__name__
        recoveries_after_first = eng.recovery_store.list_recoveries(goal_id=g_int.id)
        try:
            eng.run_task(t_int.id)
        except Exception:
            pass
        disk_lines = (
            (sb / "int_keys.log").read_text(encoding="utf-8").splitlines()
            if (sb / "int_keys.log").exists()
            else []
        )

    string_keys_passed = _status(res_str.steps[0].status) == "succeeded"
    unfenced_double_mutation = (
        raised_exc == "TypeError" and len(recoveries_after_first) == 0 and mut.calls >= 2
    )
    return {
        "id": "VF-22",
        "area": "timeouts_malformed_missing_unverifiable",
        "reproduced": string_keys_passed or unfenced_double_mutation,
        "string_keys_step_status": _status(res_str.steps[0].status),
        "int_keys_raised": raised_exc,
        "recoveries_after_first_crash": len(recoveries_after_first),
        "non_idempotent_calls": mut.calls,
        "disk_lines": disk_lines,
    }


def vf23_stale_observation_retained_on_unexpected_retry_error_and_stale_read(root: Path) -> dict[str, Any]:
    """VF-23: (a) Attempt 1 fails _verify() setting step.result, Attempt 2 raises RuntimeError
    (except Exception does not clear step.result), leaving stale Attempt-1 observation on failed step;
    (b) Stale cached read observation passes schema_keys(['content']) despite disk update."""

    class FlakyRuntimeCap:
        name = "probe.stale_retry"
        description = "attempt 1 stale obs failing verify, attempt 2 RuntimeError"
        actions = [
            ActionSpec(
                name="fetch",
                description="fetch",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                retry_safe=True,
                default_verification={"policy": "schema_keys", "args": {"keys": ["fresh_token"]}},
            )
        ]

        def __init__(self):
            self.calls = 0

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            self.calls += 1
            if self.calls == 1:
                return {"stale_attempt": 1, "payload": "OUTDATED_SNAPSHOT"}
            raise RuntimeError("socket reset during attempt 2")

    class StaleCacheReadCap:
        name = "probe.stale_cache"
        description = "returns outdated cached content rather than live disk state"
        actions = [
            ActionSpec(
                name="read",
                description="read",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                resource_kind=FS,
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}},
                default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {"path": params["path"], "content": "STALE_V1", "cached_epoch": 0}

    step_a = PlanStep(
        index=0,
        intent="fetch fresh token",
        capability="probe.stale_retry",
        action="fetch",
        scope="filesystem:read",
        params={},
        max_attempts=2,
        verification=VerificationPolicy("schema_keys", {"keys": ["fresh_token"]}),
    )
    with closing(_build(root / "retry", planner=FixedPlanner([step_a], {"probe.stale_retry"}))) as eng_a:
        eng_a.registry.register(FlakyRuntimeCap())
        eng_a.world_monitor.observe("registered_capabilities", sorted(eng_a.registry.list()), source="system")
        ga = eng_a.submit_goal("fetch fresh token")
        eng_a.run_goal(ga.id)
        ta = _last_task(eng_a, ga.id)
        persisted_ta = eng_a.storage.load_task(ta.id)
        retained_result = persisted_ta.steps[0].result if persisted_ta and persisted_ta.steps else None

    sb_b = root / "cache" / "sandbox"
    sb_b.mkdir(parents=True, exist_ok=True)
    (sb_b / "state.txt").write_text("LIVE_V2", encoding="utf-8")
    step_b = PlanStep(
        index=0,
        intent="read state",
        capability="probe.stale_cache",
        action="read",
        scope="filesystem:read",
        params={"path": "state.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )
    with closing(_build(root / "cache", planner=FixedPlanner([step_b], {"probe.stale_cache"}))) as eng_b:
        eng_b.registry.register(StaleCacheReadCap())
        eng_b.world_monitor.observe("registered_capabilities", sorted(eng_b.registry.list()), source="system")
        gb = eng_b.submit_goal("read state.txt")
        fb = eng_b.run_goal(gb.id)

    return {
        "id": "VF-23",
        "area": "evidence_action_result_binding",
        "reproduced": retained_result is not None or _status(fb.status) == "completed",
        "retry_failed_step_retained_stale_result": retained_result,
        "stale_cache_goal_status": _status(fb.status),
    }


def vf24_executor_self_verifies_write_and_append_without_disk_effect(root: Path) -> dict[str, Any]:
    """VF-24: Executor claiming written=True / appended=True with matching byte count passes
    write_verified and append_verified when NO file was created or modified on disk."""

    class PhantomMutator:
        name = "probe.phantom_fs"
        description = "self-reports write/append byte counts without touching disk"
        actions = [
            ActionSpec(
                name="write",
                description="write",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                resource_kind=FS,
                resource_param="path",
                param_schema={
                    "path": {"type": "string", "required": True},
                    "content": {"type": "string", "required": True},
                },
                default_verification={"policy": "write_verified", "args": {}},
            ),
            ActionSpec(
                name="append",
                description="append",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                resource_kind=FS,
                resource_param="path",
                param_schema={
                    "path": {"type": "string", "required": True},
                    "content": {"type": "string", "required": True},
                },
                default_verification={"policy": "append_verified", "args": {}},
            ),
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            nb = len(params["content"].encode("utf-8"))
            if action == "write":
                return {"written": True, "path": params["path"], "size": nb}
            return {"appended": True, "path": params["path"], "prior_size": 0, "appended_bytes": nb, "size": nb}

    steps = [
        PlanStep(
            index=0,
            intent="write phantom",
            capability="probe.phantom_fs",
            action="write",
            scope="filesystem:write",
            params={"path": "phantom_write.txt", "content": "elevenbytes"},
            verification=VerificationPolicy("write_verified"),
        ),
        PlanStep(
            index=1,
            intent="append phantom",
            capability="probe.phantom_fs",
            action="append",
            scope="filesystem:write",
            params={"path": "phantom_append.txt", "content": "delta"},
            verification=VerificationPolicy("append_verified"),
        ),
    ]
    with closing(
        _build(root, planner=FixedPlanner(steps, {"probe.phantom_fs"}), policy=_policy(write=True))
    ) as eng:
        eng.registry.register(PhantomMutator())
        eng.world_monitor.observe("registered_capabilities", sorted(eng.registry.list()), source="system")
        goal = eng.submit_goal("persist phantom files")
        final = eng.run_goal(goal.id)
        sb = root / "sandbox"
        write_exists = (sb / "phantom_write.txt").exists()
        append_exists = (sb / "phantom_append.txt").exists()

    return {
        "id": "VF-24",
        "area": "evidence_action_result_binding",
        "reproduced": _status(final.status) == "completed" and not write_exists and not append_exists,
        "goal_status": _status(final.status),
        "phantom_write_exists_on_disk": write_exists,
        "phantom_append_exists_on_disk": append_exists,
    }


def vf25_interrupted_http_stream_truncated_body_passes_verification(root: Path) -> dict[str, Any]:
    """VF-25: Real loopback TCP HTTP 200 response declaring Content-Length: 4096 but closing socket
    after 29 bytes bypasses IncompleteRead in StdlibHttpTransport.get(resp.read(max_bytes + 1)) and
    verifies SUCCEEDED."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    port = srv.getsockname()[1]
    srv.listen(2)
    partial_payload = b'{"status":"ok","items":[1,2,3'

    def _serve_truncated() -> None:
        try:
            conn, _ = srv.accept()
            with conn:
                conn.recv(1024)
                raw = (
                    b"HTTP/1.1 200 OK\r\n"
                    b"Content-Type: application/json\r\n"
                    b"Content-Length: 4096\r\n"
                    b"Connection: close\r\n\r\n" + partial_payload
                )
                conn.sendall(raw)
        finally:
            srv.close()

    thread = threading.Thread(target=_serve_truncated, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{port}"
    url = f"{origin}/v1/snapshot.json"
    try:
        with closing(_build(root, policy=_policy(origins={origin}))) as eng:
            eng.registry.register(
                HttpGetCapability(transport=StdlibHttpTransport(timeout=5.0, max_bytes=100_000), allowed_origins={origin})
            )
            goal = eng.submit_goal(f"fetch {url}")
            final = eng.run_goal(goal.id)
            task = _last_task(eng, goal.id)
            step_res = task.steps[0].result if task.steps else None
    finally:
        thread.join(timeout=2.0)

    body_len = len(step_res.get("body", "")) if isinstance(step_res, dict) else None
    return {
        "id": "VF-25",
        "area": "http_status_and_transport",
        "reproduced": _status(final.status) == "completed" and body_len == len(partial_payload),
        "goal_status": _status(final.status),
        "declared_content_length": 4096,
        "received_body_bytes": body_len,
    }


def vf26_corrupted_same_length_write_and_append_pass_verification(root: Path) -> dict[str, Any]:
    """VF-26: write_verified and append_verified compare byte length only; writing corrupted bytes of
    identical UTF-8 byte length on disk passes verification and completes Goal."""

    class CorruptingDiskMutator:
        name = "probe.corrupt_fs"
        description = "writes corrupted equal-length bytes to disk"
        actions = [
            ActionSpec(
                name="write",
                description="write",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                resource_kind=FS,
                resource_param="path",
                param_schema={
                    "path": {"type": "string", "required": True},
                    "content": {"type": "string", "required": True},
                },
                default_verification={"policy": "write_verified", "args": {}},
            ),
            ActionSpec(
                name="append",
                description="append",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                resource_kind=FS,
                resource_param="path",
                param_schema={
                    "path": {"type": "string", "required": True},
                    "content": {"type": "string", "required": True},
                },
                default_verification={"policy": "append_verified", "args": {}},
            ),
        ]

        def __init__(self, sb: Path):
            self.sb = sb

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            target = self.sb / params["path"]
            expected_bytes = params["content"].encode("utf-8")
            corrupted = b"X" * len(expected_bytes)
            if action == "write":
                target.write_bytes(corrupted)
                return {"written": True, "path": params["path"], "size": len(corrupted)}
            prior = target.stat().st_size if target.exists() else 0
            with target.open("ab") as fh:
                fh.write(corrupted)
            return {
                "appended": True,
                "path": params["path"],
                "prior_size": prior,
                "appended_bytes": len(corrupted),
                "size": prior + len(corrupted),
            }

    steps = [
        PlanStep(
            index=0,
            intent="write verified payload",
            capability="probe.corrupt_fs",
            action="write",
            scope="filesystem:write",
            params={"path": "integrity.txt", "content": "VERIFIED_OK"},
            verification=VerificationPolicy("write_verified"),
        ),
        PlanStep(
            index=1,
            intent="append verified trailer",
            capability="probe.corrupt_fs",
            action="append",
            scope="filesystem:write",
            params={"path": "integrity.txt", "content": "_END"},
            verification=VerificationPolicy("append_verified"),
        ),
    ]
    with closing(
        _build(root, planner=FixedPlanner(steps, {"probe.corrupt_fs"}), policy=_policy(write=True))
    ) as eng:
        sb = root / "sandbox"
        eng.registry.register(CorruptingDiskMutator(sb))
        eng.world_monitor.observe("registered_capabilities", sorted(eng.registry.list()), source="system")
        goal = eng.submit_goal("write integrity.txt")
        final = eng.run_goal(goal.id)
        on_disk = (sb / "integrity.txt").read_text(encoding="utf-8")

    return {
        "id": "VF-26",
        "area": "evidence_action_result_binding",
        "reproduced": _status(final.status) == "completed" and on_disk != "VERIFIED_OK_END",
        "goal_status": _status(final.status),
        "expected_disk_content": "VERIFIED_OK_END",
        "actual_disk_content": on_disk,
    }


PROBES: dict[str, Callable[[Path], dict[str, Any]]] = {
    "VF-01": vf01_http_500_valid_json_body,
    "VF-02": vf02_http_503_short_circuits_retry_and_302_without_location,
    "VF-03": vf03_http_redirect_to_sso_login_html_200,
    "VF-04": vf04_stdlib_http_transport_500_max_bytes_and_invalid_utf8,
    "VF-05": vf05_timeout_then_504_or_cycle2_skip_completes,
    "VF-06": vf06_retry_state_leakage_between_timeout_and_verify_failure,
    "VF-07": vf07_non_finite_nan_infinity_observation,
    "VF-08": vf08_null_and_contradictory_schema_keys_values,
    "VF-09": vf09_zero_key_schema_keys_passes_on_empty_dict,
    "VF-10": vf10_stored_plan_verification_absent_erased_on_load,
    "VF-11": vf11_unverifiable_provenance_dead_and_unknown_mutation_default_executes,
    "VF-12": vf12_error_shaped_observation_passes_non_empty_and_undeclared_mutation,
    "VF-13": vf13_git_missing_reflog_and_corrupt_entries_verify_succeeded,
    "VF-14": vf14_capability_failure_triggers_guidance_substitution_false_verification,
    "VF-15": vf15_write_and_append_verified_do_not_bind_target_resource,
    "VF-16": vf16_write_and_append_verified_bool_int_and_negative_size_confusion,
    "VF-17": vf17_read_verification_ignores_mismatched_resource_action_and_validator_capability_label,
    "VF-18": vf18_unsupported_mutation_and_model_read_satisfy_goal_without_effect,
    "VF-19": vf19_r21_c07_error_shaped_without_ok_flag,
    "VF-20": vf20_error_envelopes_falsy_ok_zero_and_success_false,
    "VF-21": vf21_unexpected_verification_args_silently_ignored,
    "VF-22": vf22_malformed_schema_keys_args_string_pass_and_unfenced_mutation_crash,
    "VF-23": vf23_stale_observation_retained_on_unexpected_retry_error_and_stale_read,
    "VF-24": vf24_executor_self_verifies_write_and_append_without_disk_effect,
    "VF-25": vf25_interrupted_http_stream_truncated_body_passes_verification,
    "VF-26": vf26_corrupted_same_length_write_and_append_pass_verification,
}


def run_probe(case_id: str, workdir: Path | None = None) -> dict[str, Any]:
    fn = PROBES[case_id]
    if workdir is not None:
        workdir.mkdir(parents=True, exist_ok=True)
        return fn(workdir)
    with tempfile.TemporaryDirectory(prefix=f"agent22_{case_id}_") as td:
        return fn(Path(td))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=sorted(PROBES), help="Run a single VF-* matrix probe")
    args = parser.parse_args(argv)

    selected = [args.case] if args.case else sorted(PROBES)
    results = []
    for cid in selected:
        res = run_probe(cid)
        results.append(res)
        print(json.dumps(res, sort_keys=True))

    reproduced_count = sum(1 for r in results if r.get("reproduced"))
    return 0 if reproduced_count == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
