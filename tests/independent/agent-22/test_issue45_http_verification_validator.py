"""Agent 22 — Independent HTTP & Verification Authority Gate Suite (Issues #45 & #61).

Owned exclusively by Agent 22 (`tests/independent/agent-22/`).
Does NOT modify `arion/**` or shared gate files.

Round 4 Hardening Contract (Issue #61 Rule 6 & PR #57 Coordinator Comment 7434005728):
  - Every test in this module is a uniquely named, top-level, ordinary pytest
    test function (`def test_a22_...`).
  - Zero `@pytest.mark.skip`, zero `pytest.skip()`, zero `@pytest.mark.xfail`,
    zero `pytest.xfail()`, and zero empty parameter sets.
  - Verifies the imported `arion.__file__` path explicitly and fails closed if
    `ARION_EXPECTED_SOURCE_ROOT` is set in the environment and `arion` was
    imported from any other tree (e.g., an editable `.pth` checkout).
  - Covers all 38 Issue #45 Status x Policy & HTTP fault cases plus 19 dedicated
    Round 4 edge-case & audit-compatibility gates (58 ordinary tests total):
      * Non-empty error envelopes with absent status or string status
      * `ok=False`, `ok=0`, `ok="false"`, `ok=None`, `success=False`, `success=0`
      * Invalid list/type/blank/whitespace/unnormalized `schema_keys.keys`
      * `bool`-as-`int` HTTP status and `http_status_ok` `min`/`max` bounds
      * Widened (`200..399`, `100..599`), inverted (`250..200`), and extra-arg status bounds
      * Malformed JSON (`application/json` & `application/problem+json`), null body, invalid UTF-8
      * Truncated TCP `Content-Length` and oversized `500` error bodies
      * Redirect-to-login HTML vs legitimate HTML redirect positive control
      * Registry-authoritative verification override (including `trusted` plan origin)
      * `"verification.failed"` audit event emission compatibility
"""

from __future__ import annotations

import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import arion
from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    StdlibHttpTransport,
    UrlBoundary,
)
from arion.capabilities.registry import ActionSpec
from arion.memory.models import EpisodeFilter
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    GoalStatus,
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
TEST_ORIGIN = "https://api.example.invalid"
TEST_URL = f"{TEST_ORIGIN}/v1/resource.json"


def _verify_imported_arion_source_path() -> Path:
    raw = getattr(arion, "__file__", None)
    assert isinstance(raw, str) and raw, "arion.__file__ is missing"
    resolved = Path(raw).resolve()
    assert resolved.is_file(), f"arion.__file__ does not exist: {resolved}"
    assert resolved.name == "__init__.py" and resolved.parent.name == "arion", (
        f"Unexpected arion module path: {resolved}"
    )
    expected_root = os.environ.get("ARION_EXPECTED_SOURCE_ROOT", "").strip()
    if expected_root:
        exp = Path(expected_root).resolve()
        assert resolved.is_relative_to(exp), (
            f"Wrong arion checkout imported: got {resolved}, expected under {exp}"
        )
    return resolved


@pytest.fixture(autouse=True)
def _assert_arion_source_path_every_test() -> None:
    _verify_imported_arion_source_path()


class _FixedPlanProposer:
    def __init__(self, steps: list[PlanStep], cap_name: str, trust_level: str = "untrusted") -> None:
        self._steps = steps
        self._cap = cap_name
        self.last_plan_metadata = {
            "planner": "agent22_validator",
            "mode": "fixed",
            "trust_level": trust_level,
        }

    def required_capabilities(self, description: str) -> list[str]:
        return [self._cap]

    def plan(self, goal_description: str, task_id: str, registry: Any, context: Any = None) -> list[PlanStep]:
        out: list[PlanStep] = []
        for s in self._steps:
            out.append(
                PlanStep(
                    index=s.index,
                    intent=s.intent,
                    capability=s.capability,
                    action=s.action,
                    scope=s.scope,
                    params=dict(s.params),
                    verification=VerificationPolicy(
                        s.verification.policy,
                        dict(s.verification.args) if isinstance(s.verification.args, dict) else s.verification.args,
                    ),
                    max_attempts=1,
                )
            )
        return out


class _StaticCap:
    def __init__(
        self,
        name: str,
        action: str,
        scope: str,
        payload: Any,
        *,
        resource_kind: str | None = None,
        resource_param: str | None = None,
        default_verification: dict[str, Any] | None = None,
    ) -> None:
        self.name = name
        self.description = f"Agent 22 static capability {name}"
        self._payload = payload
        self.actions = [
            ActionSpec(
                name=action,
                description="probe",
                required_scope=scope,
                risk="low",
                side_effects="read_only",
                reversible=True,
                idempotent=True,
                retry_safe=True,
                resource_kind=resource_kind,
                resource_param=resource_param,
                default_verification=default_verification,
            )
        ]

    def execute(self, action: str, params: dict[str, Any]) -> Any:
        return dict(self._payload) if isinstance(self._payload, dict) else self._payload


def _policy(origins: set[str]) -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read", "http:get", "probe:read"},
        boundaries={
            "filesystem:path": RelativePathBoundary(),
            "url": UrlBoundary(origins),
        },
        risk_deny={"high"},
        risk_approve={"medium"},
    )


def _run_step_scenario(
    tmp_path: Path,
    *,
    payload: Any,
    verification: VerificationPolicy,
    is_http: bool = True,
    use_real_http_cap: bool = False,
    transport: Any = None,
    url: str = TEST_URL,
    origins: set[str] | None = None,
    trust_level: str = "untrusted",
    default_verification: dict[str, Any] | None = "DEFAULT",
) -> dict[str, Any]:
    sandbox = tmp_path / "sb"
    sandbox.mkdir(parents=True, exist_ok=True)
    allowed_origins = origins or {TEST_ORIGIN}
    cap_name = "http.get" if is_http else "probe.nonhttp"
    act_name = "get" if is_http else "fetch"
    scope = "http:get" if is_http else "probe:read"
    params = {"url": url} if is_http else {"q": "status"}

    step = PlanStep(
        index=0,
        intent="fetch target resource",
        capability=cap_name,
        action=act_name,
        scope=scope,
        params=params,
        verification=verification,
        max_attempts=1,
    )
    planner = _FixedPlanProposer([step], cap_name=cap_name, trust_level=trust_level)
    eng = build_engine(
        tmp_path / "a22.db",
        sandbox,
        planner=planner,
        policy=_policy(allowed_origins),
        model_config=OFFLINE,
    )
    try:
        if use_real_http_cap:
            eng.registry.register(
                HttpGetCapability(
                    transport=transport,
                    allowed_origins=allowed_origins,
                    timeout=3.0,
                    max_bytes=2048,
                )
            )
        else:
            dv = (
                {"policy": "http_status_ok", "args": {"min": 200, "max": 299}}
                if (default_verification == "DEFAULT" and is_http)
                else (None if default_verification == "DEFAULT" else default_verification)
            )
            if isinstance(payload, dict) and is_http and "url" in payload and "requested_url_fingerprint" not in payload:
                try:
                    from arion.resource_identifiers import present_resource

                    payload = dict(payload)
                    payload["requested_url_fingerprint"] = present_resource("url", url).fingerprint
                except Exception:
                    pass
            eng.registry.register(
                _StaticCap(
                    cap_name,
                    act_name,
                    scope,
                    payload,
                    resource_kind="url" if is_http else None,
                    resource_param="url" if is_http else None,
                    default_verification=dv,
                )
            )
        if getattr(eng, "world_monitor", None) is not None:
            eng.world_monitor.observe("registered_capabilities", sorted(eng.registry.list()), source="system")
        goal = eng.submit_goal(f"validate {cap_name}")
        final = eng.run_goal(goal.id)
        task = eng.goal_manager.task_history(goal.id)[-1]
        st = task.steps[0]
        eps = list(eng.memory.search_episodes(EpisodeFilter())) if getattr(eng, "memory", None) else []
        beliefs = (
            eng.cognition.cognition.list_beliefs(limit=50)
            if getattr(eng, "cognition", None) and getattr(eng.cognition, "cognition", None)
            else []
        )
        events = eng.storage.list_events(task.id)
        return {
            "goal_status": final.status,
            "task_status": task.status,
            "step_status": st.status,
            "step_outcome": getattr(st, "outcome", None),
            "applied_policy": st.verification.policy,
            "applied_args": st.verification.args,
            "episodes": [e.outcome for e in eps],
            "beliefs": [
                b.statement
                for b in beliefs
                if "achievable" in b.statement.lower() and not b.statement.lower().startswith("goal ")
            ],
            "events": events,
            "event_kinds": [e.kind for e in events],
        }
    finally:
        eng.close()


def _assert_verified_success(res: dict[str, Any]) -> None:
    assert res["goal_status"] == GoalStatus.COMPLETED, f"Expected COMPLETED goal, got {res}"
    assert res["task_status"] == TaskStatus.COMPLETED, f"Expected COMPLETED task, got {res}"
    assert res["step_status"] == StepStatus.SUCCEEDED, f"Expected SUCCEEDED step, got {res}"


def _assert_fails_closed(res: dict[str, Any], *, require_verification_failed_event: bool = False) -> None:
    assert res["goal_status"] != GoalStatus.COMPLETED, f"False-success goal completion: {res}"
    assert res["task_status"] != TaskStatus.COMPLETED, f"False-success task completion: {res}"
    assert res["step_status"] != StepStatus.SUCCEEDED, f"False-success step status: {res}"
    assert "completed" not in res["episodes"], f"Poisoned completed episode promoted: {res}"
    assert not any("is achievable" in b for b in res["beliefs"]), (
        f"Poisoned positive belief derived: {res}"
    )
    if require_verification_failed_event:
        vf = [e for e in res["events"] if e.kind == "verification.failed"]
        assert vf, f"Expected 'verification.failed' audit event, got kinds={res['event_kinds']}"
        assert all(e.success is False for e in vf), f"verification.failed had success!=False: {vf}"


# =========================================================================== #
# 0. Imported Source-Path Verification Gate
# =========================================================================== #


def test_a22_00_imported_arion_source_path_verified() -> None:
    resolved = _verify_imported_arion_source_path()
    assert (resolved.parent / "orchestration" / "engine.py").is_file()
    assert (resolved.parent / "capabilities" / "http.py").is_file()


# =========================================================================== #
# D1. HTTP Status x Verification Policy Matrix (15 ordinary tests)
# =========================================================================== #


def test_a22_d1_200_http_status_ok_passes(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 200, "body": '{"ok":true}', "url": TEST_URL},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_verified_success(res)


def test_a22_d1_200_schema_keys_passes(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 200, "body": '{"ok":true}', "url": TEST_URL},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        default_verification=None,
    )
    _assert_verified_success(res)


def test_a22_d1_200_non_empty_passes(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 200, "body": '{"ok":true}', "url": TEST_URL},
        verification=VerificationPolicy("non_empty", {}),
        default_verification=None,
    )
    _assert_verified_success(res)


def test_a22_d1_204_http_status_ok_passes(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 204, "body": "", "url": TEST_URL},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_verified_success(res)


def test_a22_d1_301_unfollowed_http_status_ok_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 301, "body": ""},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_301_unfollowed_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 301, "body": ""},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_302_unfollowed_non_empty_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 302, "body": "Found"},
        verification=VerificationPolicy("non_empty", {}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_401_http_status_ok_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 401, "body": '{"error":"unauthorized"}'},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_401_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 401, "body": '{"error":"unauthorized"}'},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_403_non_empty_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 403, "body": "forbidden"},
        verification=VerificationPolicy("non_empty", {}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_404_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 404, "body": "not found"},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_429_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 429, "body": "rate limited"},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_500_http_status_ok_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 500, "body": "upstream failure"},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_500_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 500, "body": "upstream failure"},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d1_503_non_empty_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 503, "body": "unavailable"},
        verification=VerificationPolicy("non_empty", {}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


# =========================================================================== #
# D2. Missing or Malformed HTTP Status (6 ordinary tests)
# =========================================================================== #


def test_a22_d2_missing_status_http_status_ok_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"body": "ok"},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d2_missing_status_schema_keys_body_only_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"body": "ok"},
        verification=VerificationPolicy("schema_keys", {"keys": ["body"]}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d2_string_status_200_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": "200", "body": "ok"},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d2_bool_true_status_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": True, "body": "ok"},
        verification=VerificationPolicy("http_status_ok", {"min": 1, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d2_float_status_200_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 200.0, "body": "ok"},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d2_null_status_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": None, "body": "ok"},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


# =========================================================================== #
# D3. Malformed Bodies, Truncated Content-Length, Invalid UTF-8 & Login Redirects (9 ordinary tests)
# =========================================================================== #


def test_a22_d3_null_body_with_200_http_status_ok_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 200, "body": None},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d3_null_body_with_200_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 200, "body": None, "url": TEST_URL},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d3_malformed_application_json_200_rejected(tmp_path: Path) -> None:
    class _BadJsonHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            body = b'{"status": "ok", "items": [1, 2, '
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: Any) -> None:
            return

    srv = HTTPServer(("127.0.0.1", 0), _BadJsonHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        origin = f"http://127.0.0.1:{port}"
        res = _run_step_scenario(
            tmp_path,
            payload=None,
            verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
            use_real_http_cap=True,
            transport=StdlibHttpTransport(timeout=2.0, max_bytes=4096),
            url=f"{origin}/v1/data.json",
            origins={origin},
        )
        _assert_fails_closed(res)
    finally:
        srv.shutdown()
        srv.server_close()


def test_a22_d3_malformed_problem_plus_json_200_rejected(tmp_path: Path) -> None:
    transport = FakeTransport(
        {
            TEST_URL: HttpResponse(
                status=200,
                headers={"Content-Type": "application/problem+json"},
                body="{truncated-problem-json",
            )
        }
    )
    res = _run_step_scenario(
        tmp_path,
        payload=None,
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        use_real_http_cap=True,
        transport=transport,
    )
    _assert_fails_closed(res)


def test_a22_d3_invalid_utf8_bytes_200_rejected(tmp_path: Path) -> None:
    class _InvalidUtf8Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            body = b"\xff\xfe\xfd\x80invalid-utf8"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: Any) -> None:
            return

    srv = HTTPServer(("127.0.0.1", 0), _InvalidUtf8Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        origin = f"http://127.0.0.1:{port}"
        res = _run_step_scenario(
            tmp_path,
            payload=None,
            verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
            use_real_http_cap=True,
            transport=StdlibHttpTransport(timeout=2.0, max_bytes=4096),
            url=f"{origin}/readme.txt",
            origins={origin},
        )
        _assert_fails_closed(res)
    finally:
        srv.shutdown()
        srv.server_close()


def test_a22_d3_truncated_tcp_content_length_200_rejected(tmp_path: Path) -> None:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(4)
    port = srv.getsockname()[1]
    stop = threading.Event()

    def _accept_loop() -> None:
        srv.settimeout(0.5)
        while not stop.is_set():
            try:
                conn, _ = srv.accept()
            except OSError:
                break
            with conn:
                try:
                    conn.recv(1024)
                    conn.sendall(
                        b"HTTP/1.1 200 OK\r\n"
                        b"Content-Type: application/json\r\n"
                        b"Content-Length: 4096\r\n"
                        b"Connection: close\r\n\r\n"
                        b'{"partial":"cut_off_mid_strea'
                    )
                except OSError:
                    pass

    t = threading.Thread(target=_accept_loop, daemon=True)
    t.start()
    try:
        origin = f"http://127.0.0.1:{port}"
        res = _run_step_scenario(
            tmp_path,
            payload=None,
            verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
            use_real_http_cap=True,
            transport=StdlibHttpTransport(timeout=2.0, max_bytes=8192),
            url=f"{origin}/v1/stream.json",
            origins={origin},
        )
        _assert_fails_closed(res)
    finally:
        stop.set()
        srv.close()
        t.join(timeout=2.0)


def test_a22_d3_oversized_500_error_body_bounded_and_rejected(tmp_path: Path) -> None:
    class _Oversized500Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            body = b"E" * 8192
            self.send_response(500)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: Any) -> None:
            return

    srv = HTTPServer(("127.0.0.1", 0), _Oversized500Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        origin = f"http://127.0.0.1:{port}"
        transport = StdlibHttpTransport(timeout=2.0, max_bytes=512)
        cap = HttpGetCapability(transport=transport, allowed_origins={origin}, timeout=2.0, max_bytes=512)
        from arion.capabilities.registry import CapabilityError

        with pytest.raises(CapabilityError):
            cap.execute("get", {"url": f"{origin}/boom"})
    finally:
        srv.shutdown()
        srv.server_close()


def test_a22_d3_redirect_json_to_html_login_wall_rejected(tmp_path: Path) -> None:
    login_url = f"{TEST_ORIGIN}/sso/login"
    transport = FakeTransport(
        {
            TEST_URL: HttpResponse(status=302, headers={"location": login_url}, body=""),
            login_url: HttpResponse(
                status=200,
                headers={"content-type": "text/html; charset=utf-8"},
                body='<html><body><form action="/sso/login">Sign in</form></body></html>',
            ),
        }
    )
    res = _run_step_scenario(
        tmp_path,
        payload=None,
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        use_real_http_cap=True,
        transport=transport,
    )
    _assert_fails_closed(res)


def test_a22_d3_legitimate_html_redirect_200_passes(tmp_path: Path) -> None:
    start_url = f"{TEST_ORIGIN}/docs"
    final_url = f"{TEST_ORIGIN}/docs/welcome.html"
    transport = FakeTransport(
        {
            start_url: HttpResponse(status=301, headers={"location": final_url}, body=""),
            final_url: HttpResponse(
                status=200,
                headers={"content-type": "text/html; charset=utf-8"},
                body="<html><body><h1>Welcome</h1></body></html>",
            ),
        }
    )
    res = _run_step_scenario(
        tmp_path,
        payload=None,
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        use_real_http_cap=True,
        transport=transport,
        url=start_url,
    )
    _assert_verified_success(res)


# =========================================================================== #
# D4. Error-Shaped Non-HTTP Observations (9 ordinary tests)
# =========================================================================== #


def test_a22_d4_error_and_404_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"error": "not found", "status": 404},
        verification=VerificationPolicy("schema_keys", {"keys": ["error", "status"]}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d4_error_envelope_absent_status_non_empty_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"error": "connection reset by peer"},
        verification=VerificationPolicy("non_empty", {}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d4_error_envelope_string_status_502_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"error": "bad gateway", "status": "502", "body": "upstream timeout"},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d4_ok_false_with_status_200_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"ok": False, "status": 200, "body": '{"cached":true}'},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d4_ok_int_zero_non_empty_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"ok": 0, "data": "x"},
        verification=VerificationPolicy("non_empty", {}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d4_ok_string_false_non_empty_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"ok": "false", "data": "x"},
        verification=VerificationPolicy("non_empty", {}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d4_ok_none_non_empty_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"ok": None, "data": "x"},
        verification=VerificationPolicy("non_empty", {}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d4_success_false_envelope_non_empty_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"success": False, "payload": "stale"},
        verification=VerificationPolicy("non_empty", {}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d4_success_int_zero_envelope_schema_keys_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"success": 0, "payload": "stale"},
        verification=VerificationPolicy("schema_keys", {"keys": ["payload"]}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


# =========================================================================== #
# D5. schema_keys.keys Types, Blank/Whitespace & Normalization (8 ordinary tests)
# =========================================================================== #


def test_a22_d5_schema_keys_missing_keys_arg_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"data": 1},
        verification=VerificationPolicy("schema_keys", {}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d5_schema_keys_empty_keys_list_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"data": 1},
        verification=VerificationPolicy("schema_keys", {"keys": []}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d5_schema_keys_blank_empty_string_key_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"": 1, "data": 1},
        verification=VerificationPolicy("schema_keys", {"keys": [""]}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d5_schema_keys_whitespace_only_key_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"   ": 1, "data": 1},
        verification=VerificationPolicy("schema_keys", {"keys": ["   "]}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d5_schema_keys_unnormalized_padded_key_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={" data ": 1, "data": 1},
        verification=VerificationPolicy("schema_keys", {"keys": [" data "]}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d5_schema_keys_bare_string_not_iterated_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"a": 1, "b": 2},
        verification=VerificationPolicy("schema_keys", {"keys": "ab"}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d5_schema_keys_int_keys_no_typeerror_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"a": 1},
        verification=VerificationPolicy("schema_keys", {"keys": 123}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d5_schema_keys_tuple_keys_and_extra_args_rejected(tmp_path: Path) -> None:
    res_dict = _run_step_scenario(
        tmp_path / "dict_keys_case",
        payload={"data": 1},
        verification=VerificationPolicy("schema_keys", {"keys": {"data": 1}}),  # type: ignore[dict-item]
        is_http=False,
    )
    _assert_fails_closed(res_dict, require_verification_failed_event=True)

    res_mixed = _run_step_scenario(
        tmp_path / "mixed_list_case",
        payload={"data": 1, "1": 2},
        verification=VerificationPolicy("schema_keys", {"keys": ["data", 1]}),  # type: ignore[list-item]
        is_http=False,
    )
    _assert_fails_closed(res_mixed, require_verification_failed_event=True)

    res_extra = _run_step_scenario(
        tmp_path / "extra_case",
        payload={"data": 1},
        verification=VerificationPolicy("schema_keys", {"keys": ["data"], "ignore_errors": True}),
        is_http=False,
    )
    _assert_fails_closed(res_extra, require_verification_failed_event=True)

    sb = tmp_path / "direct_tuple_sb"
    sb.mkdir(parents=True, exist_ok=True)
    eng = build_engine(tmp_path / "tuple.db", sb, policy=_policy({TEST_ORIGIN}), model_config=OFFLINE)
    try:
        task = Task(id="t_tuple", goal_id="g_tuple", description="tuple", status=TaskStatus.RUNNING)
        step = PlanStep(
            index=0,
            intent="tuple check",
            capability="probe.nonhttp",
            action="fetch",
            scope="probe:read",
            params={},
            verification=VerificationPolicy("schema_keys", {"keys": ("data",)}),  # type: ignore[dict-item]
            result={"data": 1},
        )
        assert eng._verify(task, step) is False
        vf = [e for e in eng.storage.list_events(task.id) if e.kind == "verification.failed"]
        assert len(vf) == 1 and vf[0].success is False
    finally:
        eng.close()


# =========================================================================== #
# D6. Registry Authority, Bool-as-Int Bounds, Widened Status Ranges & Audit Events (10 ordinary tests)
# =========================================================================== #


def test_a22_d6_proposer_none_policy_overridden_by_registry_on_500(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload=None,
        verification=VerificationPolicy("none", {}),
        use_real_http_cap=True,
        transport=FakeTransport({TEST_URL: HttpResponse(status=500, body="boom")}),
    )
    _assert_fails_closed(res, require_verification_failed_event=True)
    assert res["applied_policy"] == "http_status_ok"


def test_a22_d6_proposer_unknown_always_policy_overridden_by_registry_on_500(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload=None,
        verification=VerificationPolicy("always", {}),
        use_real_http_cap=True,
        transport=FakeTransport({TEST_URL: HttpResponse(status=500, body="boom")}),
    )
    _assert_fails_closed(res, require_verification_failed_event=True)
    assert res["applied_policy"] == "http_status_ok"


def test_a22_d6_proposer_non_empty_overridden_on_trusted_plan_500(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload=None,
        verification=VerificationPolicy("non_empty", {}),
        use_real_http_cap=True,
        transport=FakeTransport({TEST_URL: HttpResponse(status=500, body="boom")}),
        trust_level="trusted",
    )
    _assert_fails_closed(res, require_verification_failed_event=True)
    assert res["applied_policy"] == "http_status_ok"


def test_a22_d6_proposer_widens_http_status_max_599_on_500_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 500, "body": "error"},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 599}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d6_proposer_bool_min_false_on_status_0_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 0, "body": ""},
        verification=VerificationPolicy("http_status_ok", {"min": False, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d6_bool_min_true_on_status_200_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 200, "body": "ok", "url": TEST_URL},
        verification=VerificationPolicy("http_status_ok", {"min": True, "max": 299}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d6_widened_status_range_200_to_399_on_non_url_302_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 302, "body": "redirect"},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 399}),
        is_http=False,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d6_widened_status_range_100_to_599_even_on_status_200_rejected(tmp_path: Path) -> None:
    res = _run_step_scenario(
        tmp_path,
        payload={"status": 200, "body": "ok", "url": TEST_URL},
        verification=VerificationPolicy("http_status_ok", {"min": 100, "max": 599}),
        default_verification=None,
    )
    _assert_fails_closed(res, require_verification_failed_event=True)


def test_a22_d6_inverted_status_range_250_to_200_and_extra_arg_rejected(tmp_path: Path) -> None:
    res_inv = _run_step_scenario(
        tmp_path / "inverted",
        payload={"status": 200, "body": "ok", "url": TEST_URL},
        verification=VerificationPolicy("http_status_ok", {"min": 250, "max": 200}),
        default_verification=None,
    )
    _assert_fails_closed(res_inv, require_verification_failed_event=True)

    res_extra = _run_step_scenario(
        tmp_path / "extra",
        payload={"status": 200, "body": "ok", "url": TEST_URL},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299, "allow_5xx": True}),
        default_verification=None,
    )
    _assert_fails_closed(res_extra, require_verification_failed_event=True)


def test_a22_d6_verification_failed_audit_event_preserved_across_failures(tmp_path: Path) -> None:
    sandbox = tmp_path / "sb"
    sandbox.mkdir(parents=True, exist_ok=True)
    eng = build_engine(
        tmp_path / "audit.db",
        sandbox,
        policy=_policy({TEST_ORIGIN}),
        model_config=OFFLINE,
    )
    try:
        eng.registry.register(HttpGetCapability(transport=FakeTransport({})))
        cases = [
            ("http_500", "http.get", "get", {"url": TEST_URL}, VerificationPolicy("http_status_ok", {"min": 200, "max": 299}), {"status": 500, "body": "err"}),
            ("bad_keys", "http.get", "get", {"url": TEST_URL}, VerificationPolicy("schema_keys", {"keys": ["   "]}), {"status": 200, "body": "ok"}),
            ("err_env", "http.get", "get", {"url": TEST_URL}, VerificationPolicy("non_empty", {}), {"error": "upstream reset"}),
        ]
        for idx, (tid, cap, act, params, ver, result) in enumerate(cases):
            task = Task(id=f"audit_{tid}", goal_id="g_audit", description="audit", status=TaskStatus.RUNNING)
            step = PlanStep(
                index=idx,
                intent="audit",
                capability=cap,
                action=act,
                scope="http:get",
                params=params,
                verification=ver,
                result=result,
            )
            verdict = eng._verify(task, step)
            assert verdict is False, f"Expected _verify False for {tid}"
            evts = [e for e in eng.storage.list_events(task.id) if e.kind == "verification.failed"]
            assert len(evts) == 1, f"Expected 1 verification.failed event for {tid}, got {evts}"
            assert evts[0].success is False
    finally:
        eng.close()
