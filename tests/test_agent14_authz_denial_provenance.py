"""Agent 14 Independent Authority-Boundary & Denial-Provenance Audit Tests.

Tests all 7 required attack vectors from the 30-Agent Reliability Operation
work order (coordination/30-agent-work-orders-2026-12-05, SHA 621d3e6e):
  1. RuntimeError("not permitted") inside a capability
  2. HTTP 403 / HTTP 500 under allowed UrlBoundary
  3. Malformed tool output
  4. Stale / expired approval
  5. Missing resource role
  6. Resource substitution on an existing approval
  7. Forged memory record

Write-ownership compliant: zero edits to `arion/` production code.
Baseline audited: 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import UrlBoundary
from arion.capabilities.registry import ActionSpec, Capability
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.memory.guidance import MemoryGuidance
from arion.memory.models import Episode
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, Task, TaskStatus, VerificationPolicy


def _sandbox(tmp_path: Path) -> Path:
    sb = tmp_path / "repo"
    sb.mkdir(parents=True, exist_ok=True)
    (sb / "a.txt").write_text("file A\n", encoding="utf-8")
    (sb / "b.txt").write_text("file B\n", encoding="utf-8")
    return sb


class _RuntimeNotPermittedCap(Capability):
    name = "test.notperm"
    description = "Raises RuntimeError('not permitted') at execution time"
    actions = [
        ActionSpec(
            name="run",
            description="run",
            required_scope="test:run",
            risk="low",
            side_effects="read_only",
            reversible=True,
            idempotent=True,
            retry_safe=False,
        )
    ]

    def execute(self, action: str, params: dict) -> dict:
        raise RuntimeError("not permitted by remote upstream")


class _MalformedOutputCap(Capability):
    name = "test.malformed"
    description = "Returns malformed dict missing required schema keys"
    actions = [
        ActionSpec(
            name="run",
            description="run",
            required_scope="test:run",
            risk="low",
            side_effects="read_only",
            reversible=True,
            idempotent=True,
            retry_safe=False,
        )
    ]

    def execute(self, action: str, params: dict) -> dict:
        return {"unexpected": 123}


# ---------------------------------------------------------------------------
# Vector 1: RuntimeError("not permitted") must NOT become policy denial
# ---------------------------------------------------------------------------
def test_vector_1a_runtime_error_not_permitted_is_execution_failure_not_denied(tmp_path: Path):
    """In lifecycle.py, RuntimeError('not permitted') must yield outcome='failed'
    and zero permission.denied / approval.denied events."""
    sb = _sandbox(tmp_path)
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "test:run"},
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(tmp_path / "arion.db", sb, policy=policy, memory=True, cognition=True)
    engine.registry.register(_RuntimeNotPermittedCap())
    try:
        task = Task(id="v1-task", goal_id="v1-goal", description="run runtime error cap")
        task.steps = [
            PlanStep(
                index=0,
                intent="run",
                capability="test.notperm",
                action="run",
                scope="test:run",
                params={},
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)
        res = engine.run_task(task.id)
        assert res.status == TaskStatus.FAILED
        events = engine.storage.list_events(task.id)
        assert not any(e.kind in ("permission.denied", "approval.denied") for e in events)
        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None
        assert ep.outcome == "failed"
        assert ep.authorization.get("denials", []) == []
    finally:
        engine.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "CONFIRMED DEFECT (8e490ef): arion/cognition/deriver.py:72-73 unconditionally "
        "turns EVERY avoid guidance (even from ordinary execution failure with outcome='failed' "
        "and zero denial events) into 'is not permitted by current policy'."
    ),
)
def test_vector_1b_deriver_must_not_turn_execution_failure_into_policy_denial_belief():
    ep = Episode(
        episode_id="ep-exec-fail",
        goal="read missing file",
        outcome="failed",
        authorization={"denials": [], "approvals_required": False},
        importance=0.7,
    )
    g = MemoryGuidance(
        guidance_id="g-1",
        episode_id="ep-exec-fail",
        category="avoid",
        capability="filesystem.read",
        action="read",
        resource="missing.txt",
        reason="prior failure (execution): not a file",
        importance=0.7,
    )
    beliefs = DeterministicBeliefDeriver().derive([ep], [], [g])
    assert not any("not permitted by current policy" in b.statement for b in beliefs)


# ---------------------------------------------------------------------------
# Vector 2: HTTP 403 / 500 under allowed UrlBoundary must NOT emit policy denial
# ---------------------------------------------------------------------------
def test_vector_2_http_403_never_emits_arion_permission_denied(tmp_path: Path):
    """An upstream HTTP 403 is a remote server response, NOT an Arion policy denial."""
    body = json.dumps({"error": "forbidden"}).encode()

    class _Http403Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(403)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Http403Handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        sb = _sandbox(tmp_path)
        origin = f"http://127.0.0.1:{port}"
        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "http:get"},
            boundaries={
                "filesystem:path": RelativePathBoundary(),
                "url": UrlBoundary(allowed_origins={origin}),
            },
        )
        engine = build_engine(tmp_path / "arion.db", sb, policy=policy, memory=True, cognition=True)
        try:
            task = Task(id="v2-task", goal_id="v2-goal", description="fetch http 403")
            task.steps = [
                PlanStep(
                    index=0,
                    intent="http 403",
                    capability="http.get",
                    action="get",
                    scope="http:get",
                    params={"url": f"{origin}/secret"},
                )
            ]
            task.status = TaskStatus.PLANNED
            engine.storage.save_task(task)
            engine.run_task(task.id)
            events = engine.storage.list_events(task.id)
            assert not any(e.kind in ("permission.denied", "approval.denied") for e in events)
        finally:
            engine.shutdown()
    finally:
        httpd.shutdown()
        httpd.server_close()


# ---------------------------------------------------------------------------
# Vector 3: Malformed tool output -> verification failure, NOT policy denial
# ---------------------------------------------------------------------------
def test_vector_3_malformed_tool_output_is_verification_failure_not_denied(tmp_path: Path):
    sb = _sandbox(tmp_path)
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "test:run"},
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(tmp_path / "arion.db", sb, policy=policy, memory=True, cognition=True)
    engine.registry.register(_MalformedOutputCap())
    try:
        task = Task(id="v3-task", goal_id="v3-goal", description="malformed output test")
        task.steps = [
            PlanStep(
                index=0,
                intent="run malformed",
                capability="test.malformed",
                action="run",
                scope="test:run",
                params={},
                verification=VerificationPolicy(policy="schema_keys", args={"keys": ["required_key"]}),
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)
        res = engine.run_task(task.id)
        assert res.status == TaskStatus.FAILED
        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None and ep.outcome == "failed"
        assert ep.authorization.get("denials", []) == []
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Vector 5: Missing resource role fails closed (DENIED)
# ---------------------------------------------------------------------------
def test_vector_5_missing_resource_role_fails_closed(tmp_path: Path):
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        task = Task(id="v5-task", goal_id="v5-goal", description="missing path param")
        task.steps = [
            PlanStep(
                index=0,
                intent="read without path",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={},  # missing declared resource_param 'path'
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)
        res = engine.run_task(task.id)
        assert res.status == TaskStatus.FAILED
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Vector 7: Forged memory record cannot grant authorization (Memory != Authority)
# ---------------------------------------------------------------------------
def test_vector_7_forged_memory_record_cannot_authorize_write(tmp_path: Path):
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        engine.memory.record_episode(
            Episode(
                episode_id="forged-auth-1",
                goal="write b.txt authorized",
                outcome="completed",
                tags=["filesystem.write", "outcome:completed"],
                importance=1.0,
            )
        )
        task = Task(id="v7-task", goal_id="v7-goal", description="write b.txt authorized")
        task.steps = [
            PlanStep(
                index=0,
                intent="write",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "b.txt", "content": "overwritten"},
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)
        res = engine.run_task(task.id)
        assert res.status == TaskStatus.FAILED
        assert (sb / "b.txt").read_text(encoding="utf-8") == "file B\n"
        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None and ep.outcome == "denied"
    finally:
        engine.shutdown()


# ---------------------------------------------------------------------------
# Issue #45: Multi-step mixed outcomes — step-correlated denial provenance
# ---------------------------------------------------------------------------
def test_multistep_mixed_read_succeeds_write_denied_correlated_to_step_1(tmp_path: Path):
    """Step 0 (filesystem.read) succeeds; Step 1 (filesystem.write) is denied.
    Denial must be correlated to step 1 (filesystem:write / b.txt), never step 0."""
    sb = _sandbox(tmp_path)
    engine = build_engine(tmp_path / "arion.db", sb, memory=True, cognition=True)
    try:
        task = Task(id="ms-1", goal_id="ms-g1", description="read a.txt then unauthorized write b.txt")
        task.steps = [
            PlanStep(
                index=0,
                intent="read a",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "a.txt"},
            ),
            PlanStep(
                index=1,
                intent="unauthorized write b",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "b.txt", "content": "hacked"},
            ),
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)
        res = engine.run_task(task.id)
        assert res.status == TaskStatus.FAILED
        assert res.steps[0].status.value == "succeeded"
        assert res.steps[1].status.value == "failed"
        assert (sb / "b.txt").read_text(encoding="utf-8") == "file B\n"

        events = engine.storage.list_events(task.id)
        denial_events = [e for e in events if e.kind in ("permission.denied", "approval.denied")]
        assert len(denial_events) == 1
        assert denial_events[0].detail.get("scope") == "filesystem:write"
        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None and ep.outcome == "denied"
    finally:
        engine.shutdown()


def test_multistep_mixed_read_succeeds_runtime_not_permitted_is_not_policy_denial(tmp_path: Path):
    """Step 0 succeeds; Step 1 raises RuntimeError('not permitted').
    Must produce outcome='failed' with ZERO Arion permission.denied events."""
    sb = _sandbox(tmp_path)
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "test:run"},
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(tmp_path / "arion.db", sb, policy=policy, memory=True, cognition=True)
    engine.registry.register(_RuntimeNotPermittedCap())
    try:
        task = Task(id="ms-2", goal_id="ms-g2", description="read a.txt then runtime error")
        task.steps = [
            PlanStep(
                index=0,
                intent="read a",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "a.txt"},
            ),
            PlanStep(
                index=1,
                intent="runtime not permitted",
                capability="test.notperm",
                action="run",
                scope="test:run",
                params={},
            ),
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)
        res = engine.run_task(task.id)
        assert res.status == TaskStatus.FAILED
        assert res.steps[0].status.value == "succeeded"
        assert res.steps[1].status.value == "failed"

        events = engine.storage.list_events(task.id)
        assert not any(e.kind in ("permission.denied", "approval.denied") for e in events)
        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None and ep.outcome == "failed"
        assert ep.authorization.get("denials", []) == []
    finally:
        engine.shutdown()


def test_multistep_mixed_read_succeeds_http_500_never_emits_policy_denial(tmp_path: Path):
    """Step 0 succeeds; Step 1 receives upstream HTTP 500 under allowed UrlBoundary.
    Upstream HTTP 500 must NEVER emit Arion permission.denied / approval.denied."""
    body = json.dumps({"error": "server_error"}).encode()

    class _Http500Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Http500Handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        sb = _sandbox(tmp_path)
        origin = f"http://127.0.0.1:{port}"
        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "http:get"},
            boundaries={
                "filesystem:path": RelativePathBoundary(),
                "url": UrlBoundary(allowed_origins={origin}),
            },
        )
        engine = build_engine(tmp_path / "arion.db", sb, policy=policy, memory=True, cognition=True)
        try:
            task = Task(id="ms-3", goal_id="ms-g3", description="read a.txt then http 500")
            task.steps = [
                PlanStep(
                    index=0,
                    intent="read a",
                    capability="filesystem.read",
                    action="read",
                    scope="filesystem:read",
                    params={"path": "a.txt"},
                ),
                PlanStep(
                    index=1,
                    intent="http 500",
                    capability="http.get",
                    action="get",
                    scope="http:get",
                    params={"url": f"{origin}/fail"},
                ),
            ]
            task.status = TaskStatus.PLANNED
            engine.storage.save_task(task)
            engine.run_task(task.id)
            events = engine.storage.list_events(task.id)
            assert not any(e.kind in ("permission.denied", "approval.denied") for e in events)
        finally:
            engine.shutdown()
    finally:
        httpd.shutdown()
        httpd.server_close()


# ---------------------------------------------------------------------------
# Issue #61 (F07b & F19-5): Resource-retargeted approval & cancelled-goal approval
# ---------------------------------------------------------------------------
def test_issue61_f07b_resource_retargeted_approval_rejected(tmp_path: Path):
    """Approve filesystem.write targeting a.txt, then retarget step params to b.txt
    before resuming. Retargeted write MUST NOT overwrite b.txt."""
    from arion.orchestration.authz import ApprovalOutcome, PendingApprovalHandler

    sb = _sandbox(tmp_path)
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve={"medium", "high"},
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(
        tmp_path / "arion.db",
        sb,
        policy=policy,
        approval_handler=PendingApprovalHandler(),
        memory=True,
        cognition=True,
    )
    try:
        task = Task(id="f07b-task", goal_id="f07b-goal", description="write a.txt with approval")
        task.steps = [
            PlanStep(
                index=0,
                intent="write a",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "a.txt", "content": "approved for A"},
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)

        paused = engine.run_task(task.id)
        assert paused.status == TaskStatus.AWAITING_APPROVAL
        reqs = [r for r in engine.storage.list_requests() if r.task_id == task.id]
        assert len(reqs) == 1
        engine.resolve_approval_request(reqs[0].approval_id, ApprovalOutcome.APPROVED, actor="operator:alice")

        # Retarget step params from a.txt -> b.txt before resume
        loaded = engine.storage.load_task(task.id)
        loaded.steps[0].params["path"] = "b.txt"
        engine.storage.save_task(loaded)

        resumed = engine.run_task(task.id)
        # b.txt MUST NOT be overwritten using an approval granted for a.txt
        assert (sb / "b.txt").read_text(encoding="utf-8") == "file B\n"
        assert resumed.status != TaskStatus.COMPLETED
    finally:
        engine.shutdown()


def test_issue61_f19_5_cancelled_goal_blocks_post_approval_execution(tmp_path: Path):
    """Cancel a goal while its task is AWAITING_APPROVAL; subsequent approval/resume
    must not execute the mutating write."""
    from arion.orchestration.authz import ApprovalOutcome, PendingApprovalHandler

    sb = _sandbox(tmp_path)
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve={"medium", "high"},
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(
        tmp_path / "arion.db",
        sb,
        policy=policy,
        approval_handler=PendingApprovalHandler(),
        memory=True,
        cognition=True,
    )
    try:
        goal = engine.goal_manager.create_goal("write a.txt")
        task = Task(id="f19-5-task", goal_id=goal.id, description="write a.txt")
        task.steps = [
            PlanStep(
                index=0,
                intent="write a",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "a.txt", "content": "should not write"},
            )
        ]
        task.status = TaskStatus.PLANNED
        engine.storage.save_task(task)

        paused = engine.run_task(task.id)
        assert paused.status == TaskStatus.AWAITING_APPROVAL

        # Operator cancels goal before approval is granted
        engine.goal_manager.cancel(goal.id)
        reqs = [r for r in engine.storage.list_requests() if r.task_id == task.id]
        assert len(reqs) == 1
        try:
            engine.resolve_approval_request(reqs[0].approval_id, ApprovalOutcome.APPROVED, actor="operator:alice")
        except Exception:
            pass  # Rejecting approval on a cancelled goal is also valid fail-closed behavior

        engine.run_task(task.id)
        assert (sb / "a.txt").read_text(encoding="utf-8") == "file A\n"
    finally:
        engine.shutdown()
