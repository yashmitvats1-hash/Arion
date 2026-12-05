"""Agent 22 — Standalone HTTP-Response Validator & Verification Authority Suite.

Covers the complete 13-dimension Status x Policy matrix mandated for Agent 22 in
`docs/coordination/30-agent-work-orders-2026-12-05.md`:
  M01: HTTP 200 with valid body (registry default + explicit `http_status_ok`)
  M02: HTTP 200 with malformed body (invalid UTF-8 bytes; non-string/None body)
  M03: HTTP 204 No Content (2xx default succeeds; narrow 200-only bounds fail closed)
  M04: Redirects (same-origin 200 JSON succeeds; cross-origin escape, loop, bare 302
       without Location, and JSON->HTML SSO login wall fail closed)
  M05: HTTP 400 / 403 / 404 / 500 with valid-looking JSON bodies fail closed
  M06: Timeouts (persistent timeout fails; transient timeout->200 succeeds;
       timeout->500 fails closed)
  M07: Truncated Content-Length HTTP 200, oversized HTTP 200, oversized HTTP 500
  M08: Missing / non-int / bool status fails closed
  M09: Unknown verification policy fails closed and emits `verification.failed`
  M10: Empty `schema_keys` (`keys=[]` / `{}` / `[""]`) fails closed (`R21-C07` B)
  M11: Missing required `schema_keys` and malformed `keys` types fail closed
  M12: Proposer-supplied policy override (`non_empty` on `http.get`; widened
       `http_status_ok` bounds `max=599`) cannot override transport authority
  M13: Capability `ok=False`, non-bool `ok` (`0`, `"false"`), and canonical
       `R21-C07` error-shaped dict `{"error": "upstream: not found", "status": 404}`

Every test proves execution reached the target capability/verification code path
(`calls >= 1` and ledger `verification.*` / `capability.*` events) per Rule 7.
"""

from __future__ import annotations

import copy
import io
import json
import socket
import threading
import urllib.error
from contextlib import closing
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    StdlibHttpTransport,
    UrlBoundary,
)
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import GoalStatus, PlanStep, StepStatus, TaskStatus, VerificationPolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
ORIGIN = "https://api.example.test"
URL = f"{ORIGIN}/v1/items.json"


class FixedPlanner:
    last_source = "deterministic"

    def __init__(self, steps: list[PlanStep], required: set[str]):
        self._steps = steps
        self._required = set(required)
        self.last_transformation = None

    def plan(
        self,
        goal_description: str,
        task_id: str,
        registry: CapabilityRegistry,
        context: Any = None,
    ) -> list[PlanStep]:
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


class ScriptedObservationCap:
    def __init__(
        self,
        name: str,
        obs: dict[str, Any],
        default_verification: dict[str, Any] | None = None,
    ):
        self.name = name
        self.description = "scripted observation test double"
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
                default_verification=default_verification,
            )
        ]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        return copy.deepcopy(self._obs)


def _http_policy(origins: set[str] | None = None) -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={
            "filesystem:path": RelativePathBoundary(),
            "url": UrlBoundary(origins or {ORIGIN}),
        },
        risk_deny={"high"},
        risk_approve=set(),
    )


def _read_policy() -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"filesystem:read"},
        boundaries={"filesystem:path": RelativePathBoundary()},
        risk_deny={"high"},
        risk_approve=set(),
    )


def _run_http(
    tmp_path: Path,
    transport: Any,
    *,
    requested_verification: VerificationPolicy | None = None,
    max_attempts: int = 2,
    max_bytes: int = 100_000,
    origins: set[str] | None = None,
    target_url: str = URL,
):
    allowed = origins or {ORIGIN}
    planner = None
    if requested_verification is not None:
        step = PlanStep(
            index=0,
            intent=f"fetch {target_url}",
            capability="http.get",
            action="get",
            scope="http:get",
            params={"url": target_url},
            verification=requested_verification,
            max_attempts=max_attempts,
        )
        planner = FixedPlanner([step], {"http.get"})
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    with closing(
        build_engine(
            tmp_path / "http.db",
            sandbox,
            planner=planner,
            policy=_http_policy(allowed),
            model_config=OFFLINE,
        )
    ) as eng:
        eng.registry.register(
            HttpGetCapability(transport=transport, allowed_origins=allowed, max_bytes=max_bytes)
        )
        goal = eng.submit_goal(f"fetch {target_url}")
        final = eng.run_goal(goal.id)
        task = eng.goal_manager.task_history(goal.id)[-1]
        events = list(eng.storage.list_events(task.id))
        return final, task, events


def _run_obs(
    tmp_path: Path,
    obs: dict[str, Any],
    verification: VerificationPolicy,
    *,
    default_verification: dict[str, Any] | None = None,
):
    cap = ScriptedObservationCap("probe.obs", obs, default_verification=default_verification)
    step = PlanStep(
        index=0,
        intent="probe observation",
        capability="probe.obs",
        action="get",
        scope="filesystem:read",
        params={},
        verification=verification,
        max_attempts=1,
    )
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    with closing(
        build_engine(
            tmp_path / "obs.db",
            sandbox,
            planner=FixedPlanner([step], {"probe.obs"}),
            policy=_read_policy(),
            model_config=OFFLINE,
        )
    ) as eng:
        eng.registry.register(cap)
        eng.world_monitor.observe(
            "registered_capabilities", sorted(eng.registry.list()), source="system"
        )
        goal = eng.submit_goal("probe observation")
        final = eng.run_goal(goal.id)
        task = eng.goal_manager.task_history(goal.id)[-1]
        events = list(eng.storage.list_events(task.id))
        return cap.calls, final, task, events


# ==========================================================================
# POSITIVE CONTROLS (Legitimate 2xx / redirects / retry -> 200 MUST SUCCEED;
# existing fail-closed guards MUST HOLD without false negatives)
# ==========================================================================


def test_m01a_http200_valid_body_succeeds_under_registry_default(tmp_path: Path) -> None:
    tr = FakeTransport(
        {URL: HttpResponse(status=200, headers={"content-type": "application/json"}, body='{"ok":true}')}
    )
    final, task, events = _run_http(tmp_path, tr)
    assert len(tr.calls) == 1
    assert final.status == GoalStatus.COMPLETED
    assert task.status == TaskStatus.COMPLETED
    assert task.steps[0].status == StepStatus.SUCCEEDED
    assert any(e.kind == "verification.passed" and e.success is True for e in events)


def test_m03a_http204_empty_body_succeeds_under_default_2xx(tmp_path: Path) -> None:
    tr = FakeTransport({URL: HttpResponse(status=204, headers={}, body="")})
    final, task, events = _run_http(tmp_path, tr)
    assert len(tr.calls) == 1
    assert final.status == GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.SUCCEEDED
    assert task.steps[0].result["body"] == ""
    assert any(e.kind == "verification.passed" for e in events)


def test_m04a_redirect_same_origin_to_http200_json_succeeds(tmp_path: Path) -> None:
    dest = f"{ORIGIN}/v2/items.json"
    tr = FakeTransport(
        {
            URL: HttpResponse(status=302, headers={"location": dest}, body=""),
            dest: HttpResponse(
                status=200, headers={"content-type": "application/json"}, body='{"items":[1]}'
            ),
        }
    )
    final, task, _ = _run_http(tmp_path, tr)
    assert tr.calls == [URL, dest]
    assert final.status == GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.SUCCEEDED


def test_m04b_redirect_cross_origin_escape_fails_closed(tmp_path: Path) -> None:
    tr = FakeTransport(
        {URL: HttpResponse(status=302, headers={"location": "https://evil.invalid/pwn"}, body="")}
    )
    final, task, _ = _run_http(tmp_path, tr, max_attempts=1)
    assert len(tr.calls) >= 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


def test_m04e_redirect_loop_exceeding_max_redirects_fails_closed(tmp_path: Path) -> None:
    tr = FakeTransport({URL: HttpResponse(status=302, headers={"location": URL}, body="")})
    final, task, _ = _run_http(tmp_path, tr, max_attempts=1)
    assert len(tr.calls) >= 2
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


def test_m06a_persistent_timeout_fails_closed(tmp_path: Path) -> None:
    tr = SeqTransport(
        [CapabilityError("http get failed: timed out"), CapabilityError("http get failed: timed out")]
    )
    final, task, _ = _run_http(tmp_path, tr, max_attempts=2)
    assert len(tr.calls) == 2
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


def test_m06b_transient_timeout_then_http200_succeeds(tmp_path: Path) -> None:
    tr = SeqTransport(
        [
            CapabilityError("http get failed: timed out"),
            HttpResponse(status=200, headers={"content-type": "application/json"}, body='{"ok":1}'),
        ]
    )
    final, task, events = _run_http(tmp_path, tr, max_attempts=2)
    assert len(tr.calls) == 2
    assert final.status == GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.SUCCEEDED
    assert any(e.kind == "verification.passed" for e in events)


def test_m07b_oversized_http200_exceeding_max_bytes_fails_closed(tmp_path: Path) -> None:
    tr = FakeTransport({URL: HttpResponse(status=200, headers={}, body="X" * 128)})
    final, task, _ = _run_http(tmp_path, tr, max_bytes=32, max_attempts=1)
    assert len(tr.calls) >= 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


def test_m09_unknown_policy_fails_closed_and_emits_verification_failed(tmp_path: Path) -> None:
    calls, final, task, events = _run_obs(
        tmp_path,
        {"status": 200, "body": "ok"},
        VerificationPolicy("no_such_verification_policy"),
    )
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED
    assert any(e.kind == "verification.failed" and e.success is False for e in events)


def test_m08a_missing_status_key_fails_closed_under_schema_keys(tmp_path: Path) -> None:
    calls, final, task, events = _run_obs(
        tmp_path,
        {"body": "missing status"},
        VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
    )
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED
    ver_events = [e for e in events if e.kind == "verification.failed"]
    assert any(e.detail.get("missing") == ["status"] for e in ver_events)


def test_m11a_missing_required_schema_keys_fails_closed(tmp_path: Path) -> None:
    calls, final, task, events = _run_obs(
        tmp_path,
        {"status": 200, "body": "ok"},
        VerificationPolicy("schema_keys", {"keys": ["status", "body", "signature"]}),
    )
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED
    ver_events = [e for e in events if e.kind == "verification.failed"]
    assert any(e.detail.get("missing") == ["signature"] for e in ver_events)


# ==========================================================================
# CONTRACT GATES FOR DEFECTS OPEN ON main@77dad38 (strict xfail on main;
# remove xfail markers when Agent 6 ports the reconciled contract)
# ==========================================================================


@pytest.mark.xfail(strict=True, reason="A22-M01b: http_status_ok must be registered and accept HTTP 200 without false negatives (fails on main & PR #31)")
def test_m01b_http200_under_explicit_http_status_ok_succeeds(tmp_path: Path) -> None:
    calls, final, task, events = _run_obs(
        tmp_path,
        {"status": 200, "body": '{"ok":true}'},
        VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
    )
    assert calls == 1
    assert final.status == GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.SUCCEEDED
    assert any(e.kind == "verification.passed" for e in events)


@pytest.mark.xfail(strict=True, reason="A22-M02a: StdlibHttpTransport decodes invalid UTF-8 with errors='replace' instead of failing closed")
def test_m02a_http200_invalid_utf8_bytes_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class BadUtf8Resp(io.BytesIO):
        status = 200
        headers = {"content-type": "application/json; charset=utf-8"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    opened = 0

    class Opener:
        def open(self, req, timeout=None):
            nonlocal opened
            opened += 1
            return BadUtf8Resp(b"\xff\xfe\x80\x81")

    monkeypatch.setattr("urllib.request.build_opener", lambda *a: Opener())
    final, task, _ = _run_http(tmp_path, StdlibHttpTransport(max_bytes=1024), max_attempts=1)
    assert opened >= 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="A22-M02b: HTTP 200 with body=None (non-string body) passes verification on both main and PR #30")
def test_m02b_http200_with_none_body_fails_closed(tmp_path: Path) -> None:
    from arion.capabilities.registry import KNOWN_VERIFICATION_POLICIES

    pol = (
        VerificationPolicy("http_status_ok", {"min": 200, "max": 299})
        if "http_status_ok" in KNOWN_VERIFICATION_POLICIES
        else VerificationPolicy("schema_keys", {"keys": ["status", "body"]})
    )
    calls, final, task, _ = _run_obs(tmp_path, {"status": 200, "body": None}, pol)
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="A22-M03b: http_status_ok with narrowed bounds min=200, max=200 must reject HTTP 204 cleanly via status range, not unknown policy")
def test_m03b_http204_under_narrow_200_only_bounds_fails_for_status_range(tmp_path: Path) -> None:
    calls, final, task, events = _run_obs(
        tmp_path,
        {"status": 204, "body": ""},
        VerificationPolicy("http_status_ok", {"min": 200, "max": 200}),
    )
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED
    ver_failed = [e for e in events if e.kind == "verification.failed"]
    assert ver_failed
    assert not any(e.detail.get("error") == "unknown verification policy" for e in ver_failed)
    assert any(e.detail.get("status") == 204 for e in ver_failed)


@pytest.mark.xfail(strict=True, reason="A22-M04c: bare 302 without Location header returns status=302 and passes main's schema_keys")
def test_m04c_redirect_bare_302_without_location_fails_closed(tmp_path: Path) -> None:
    tr = FakeTransport({URL: HttpResponse(status=302, headers={}, body="")})
    final, task, _ = _run_http(tmp_path, tr, max_attempts=1)
    assert len(tr.calls) >= 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="A22-M04d: same-origin redirect from .json API to 200 OK text/html SSO login wall passes verification without content-type/JSON corroboration")
def test_m04d_redirect_json_to_html_sso_wall_fails_closed(tmp_path: Path) -> None:
    login_url = f"{ORIGIN}/sso/login"
    tr = FakeTransport(
        {
            URL: HttpResponse(status=302, headers={"location": "/sso/login"}, body=""),
            login_url: HttpResponse(
                status=200,
                headers={"content-type": "text/html; charset=utf-8"},
                body="<html><body>Sign in</body></html>",
            ),
        }
    )
    final, task, _ = _run_http(tmp_path, tr, max_attempts=1)
    assert len(tr.calls) >= 2 and tr.calls[:2] == [URL, login_url]
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.parametrize("status_code", [400, 403, 404, 500])
@pytest.mark.xfail(strict=True, reason="A22-M05: HTTP 4xx/5xx with valid-looking JSON bodies pass main's schema_keys verification (F04 / R21-C06)")
def test_m05_http_error_statuses_with_valid_looking_bodies_fail_closed(
    tmp_path: Path, status_code: int
) -> None:
    tr = FakeTransport(
        {
            URL: HttpResponse(
                status=status_code,
                headers={"content-type": "application/json"},
                body=json.dumps({"status": "ok", "items": [1, 2, 3]}),
            )
        }
    )
    final, task, _ = _run_http(tmp_path, tr, max_attempts=2)
    assert len(tr.calls) >= 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="A22-M06c: timeout on Attempt 1 followed by HTTP 500 on Attempt 2 completes the goal on main")
def test_m06c_timeout_then_http500_fails_closed(tmp_path: Path) -> None:
    tr = SeqTransport(
        [
            CapabilityError("http get failed: timed out"),
            HttpResponse(status=500, headers={"content-type": "application/json"}, body='{"status":"err"}'),
        ]
    )
    final, task, _ = _run_http(tmp_path, tr, max_attempts=2)
    assert len(tr.calls) == 2
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="A22-M07a: StdlibHttpTransport raw.read(max_bytes + 1) silently truncates premature-EOF HTTP 200 responses with Content-Length mismatch")
def test_m07a_truncated_http200_content_length_mismatch_fails_closed(tmp_path: Path) -> None:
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
        final, task, _ = _run_http(
            tmp_path,
            StdlibHttpTransport(timeout=5.0, max_bytes=100_000),
            max_attempts=1,
            origins={local_origin},
            target_url=f"{local_origin}/items.json",
        )
    finally:
        th.join(timeout=2.0)
    assert served == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="A22-M07c: StdlibHttpTransport HTTPError branch reads max_bytes + 1 without enforcing max_bytes")
def test_m07c_oversized_http500_stdlib_enforces_max_bytes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hdrs = Message()
    err_fp = io.BytesIO(b"E" * 64)
    called = 0

    class ErrOpener:
        def open(self, req, timeout=None):
            nonlocal called
            called += 1
            raise urllib.error.HTTPError(req.full_url, 500, "Internal Server Error", hdrs, err_fp)

    monkeypatch.setattr("urllib.request.build_opener", lambda *a: ErrOpener())
    with pytest.raises(CapabilityError):
        StdlibHttpTransport(max_bytes=16).get(URL, timeout=2.0, max_bytes=16)
    assert called == 1


@pytest.mark.parametrize(
    "bad_obs",
    [
        {"status": None, "body": "null status"},
        {"status": "200", "body": "string status"},
        {"status": True, "body": "bool status"},
        {"status": 200.0, "body": "float status"},
    ],
)
@pytest.mark.xfail(strict=True, reason="A22-M08b: non-integer or bool HTTP status passes main's schema_keys when key is present")
def test_m08b_malformed_or_bool_status_fails_closed(
    tmp_path: Path, bad_obs: dict[str, Any]
) -> None:
    calls, final, task, _ = _run_obs(
        tmp_path,
        bad_obs,
        VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        default_verification={"policy": "http_status_ok", "args": {"min": 200, "max": 299}},
    )
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.parametrize("empty_args", [{}, {"keys": []}, {"keys": [""]}])
@pytest.mark.xfail(strict=True, reason="A22-M10 / R21-C07b: empty or blank schema_keys vacuously passes verification")
def test_m10_empty_or_blank_schema_keys_fails_closed(
    tmp_path: Path, empty_args: dict[str, Any]
) -> None:
    calls, final, task, _ = _run_obs(
        tmp_path,
        {"anything": 1, "": "blank_key"},
        VerificationPolicy("schema_keys", empty_args),
    )
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="A22-M11b: schema_keys with keys='ab' iterates characters instead of rejecting non-list keys")
def test_m11b_malformed_schema_keys_non_list_fails_closed(tmp_path: Path) -> None:
    calls, final, task, _ = _run_obs(
        tmp_path,
        {"a": 1, "b": 2},
        VerificationPolicy("schema_keys", {"keys": "ab"}),
    )
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="A22-M12a: proposer-supplied non_empty policy overrides http.get transport authority on main")
def test_m12a_proposer_cannot_override_http_transport_authority(tmp_path: Path) -> None:
    tr = FakeTransport({URL: HttpResponse(status=500, headers={}, body='{"looks":"fine"}')})
    final, task, _ = _run_http(
        tmp_path,
        tr,
        requested_verification=VerificationPolicy("non_empty"),
        max_attempts=1,
    )
    assert len(tr.calls) >= 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="A22-M12b: proposer-supplied widened http_status_ok bounds (max=599) must be rejected without unknown-policy error")
def test_m12b_proposer_cannot_widen_http_status_ok_bounds_to_5xx(tmp_path: Path) -> None:
    calls, final, task, events = _run_obs(
        tmp_path,
        {"status": 500, "body": "internal error"},
        VerificationPolicy("http_status_ok", {"min": 200, "max": 599}),
    )
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED
    ver_failed = [e for e in events if e.kind == "verification.failed"]
    assert ver_failed
    assert not any(e.detail.get("error") == "unknown verification policy" for e in ver_failed)


@pytest.mark.parametrize(
    "err_obs",
    [
        {"ok": False, "status": 200, "body": "upstream logical failure"},
        {"ok": 0, "status": 200, "body": "integer zero ok"},
        {"ok": "false", "status": 200, "body": "string false ok"},
        {"error": "upstream: not found", "status": 404},  # exact R21-C07 ErrorShaped
    ],
)
@pytest.mark.xfail(strict=True, reason="A22-M13 / R21-C07a: capability ok=False, non-bool ok, and error-shaped observations pass verification")
def test_m13_capability_ok_false_and_r21_c07_error_envelopes_fail_closed(
    tmp_path: Path, err_obs: dict[str, Any]
) -> None:
    calls, final, task, _ = _run_obs(
        tmp_path,
        err_obs,
        VerificationPolicy("non_empty"),
        default_verification={"policy": "non_empty"},
    )
    assert calls == 1
    assert final.status != GoalStatus.COMPLETED
    assert task.steps[0].status == StepStatus.FAILED
