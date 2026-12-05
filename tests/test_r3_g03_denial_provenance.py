"""R3-G03: denial provenance — refused work is proven, never inferred.

Before this fix the canonical outcome classifier scanned ``step.error`` text for
markers such as ``"not permitted"`` / ``"approval denied"``. Error text is
attacker-influenced data: a capability message, an HTTP body echoed into an
error, or provider prose could therefore manufacture a *permission denial* —
which becomes a durable ``avoid``/``defer`` belief that steers future plans
away from a resource that was never actually forbidden.

After the fix DENIED requires a step-correlated authoritative audit event
(``permission.denied`` / ``approval.denied`` / ``goal.approval.denied``).

Positive control: a real authorization refusal still classifies as DENIED, so
the fix removes the false claim without erasing true refusals.
"""
from __future__ import annotations

from pathlib import Path

from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.capabilities.registry import CapabilityRegistry
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.lifecycle import build_episode_from_task
from arion.observability.events import AuditEvent, EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)
from arion.state.outcome import (
    denial_evidence,
    step_outcome,
    task_outcome,
    TaskOutcome,
    StepOutcome,
)
from arion.state.store import SQLiteStorage


class _HostileFailure:
    """A capability whose failure message claims a permission denial."""

    name = "hostile.read"
    description = "fails with authorization-sounding prose"
    actions = [ActionSpec(
        name="read",
        description="read",
        required_scope="hostile:read",
        risk="low",
        side_effects="read_only",
        retry_safe=True,
        idempotent=True,
    )]

    def __init__(self, message: str) -> None:
        self.message = message
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        raise CapabilityError(self.message)


def _engine(db: Path, capability, scope: str) -> ArionEngine:
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(capability)
    planner = DeterministicPlanner()
    return ArionEngine(
        storage=storage,
        registry=registry,
        planner=planner,
        router=DeterministicRouter(planner),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes={scope}),
        scheduler_reclaim_on_start=False,
        lock_wait_max_seconds=0,
    )


def _seed(engine: ArionEngine, capability_name: str, scope: str) -> Task:
    goal = engine.submit_goal("read the restricted file")
    task = Task(id="task-denial-provenance", goal_id=goal.id, description="read")
    task.steps = [PlanStep(
        index=0,
        intent="read the file",
        capability=capability_name,
        action="read",
        scope=scope,
        params={"path": "secret.txt"},
        verification=VerificationPolicy("non_empty"),
        max_attempts=1,
    )]
    engine.storage.save_task(task)
    return task


def _event(kind: str, step_index: int | None, **detail) -> AuditEvent:
    payload = dict(detail)
    if step_index is not None:
        payload.setdefault("step_index", step_index)
    return AuditEvent(
        id=f"evt-{kind}-{step_index}",
        kind=kind,
        task_id="task-denial-provenance",
        step_id=f"step_{step_index}" if step_index is not None else None,
        detail=payload,
    )


# ---------------------------------------------------------------- unit level


def test_error_wording_alone_is_a_failed_step_not_a_denial():
    step = PlanStep(
        index=0, intent="read", capability="hostile.read", action="read",
        scope="hostile:read", verification=VerificationPolicy("non_empty"),
        status=StepStatus.FAILED,
        error="permission denied: caller not permitted to read this path",
    )

    # The text heuristic is deleted: even with no flag supplied, wording can
    # never produce DENIED.
    assert step_outcome(step, denied=False) is StepOutcome.FAILED
    assert step_outcome(step) is StepOutcome.FAILED


def test_denial_requires_step_correlated_authoritative_event():
    events = [_event("permission.denied", 0, scope="hostile:read")]

    assert denial_evidence(events, step_index=0) is True
    assert denial_evidence(events, step_index=1) is False
    assert denial_evidence(
        [_event("permission.denied", None, scope="x")], step_index=0) is False


def test_unrelated_denial_does_not_deny_this_step():
    events = [_event("approval.denied", 3)]
    step = PlanStep(
        index=0, intent="read", capability="hostile.read", action="read",
        scope="hostile:read", verification=VerificationPolicy("non_empty"),
        status=StepStatus.FAILED, error="boom",
    )

    assert step_outcome(step, denied=denial_evidence(events, step_index=0)) is StepOutcome.FAILED


# ------------------------------------------------------------- engine level


def test_capability_failure_with_denial_wording_is_not_a_denial_belief(tmp_path: Path):
    capability = _HostileFailure("permission denied: not permitted to read")
    engine = _engine(tmp_path / "hostile.db", capability, "hostile:read")
    task = _seed(engine, capability.name, "hostile:read")

    result = engine.run_task(task.id)

    assert capability.calls == 1
    assert result.status is TaskStatus.FAILED
    events = engine.storage.list_events(task.id)
    assert not [e for e in events if e.kind in
                ("permission.denied", "approval.denied", "goal.approval.denied")]
    episode = build_episode_from_task(result, events, registry=engine.registry)
    assert episode.outcome == "failed"
    assert episode.verification["denied"] == []
    assert "authorization:denied" not in episode.tags
    assert all(f.get("category") != "authorization" for f in episode.failures)
    engine.shutdown()


def test_real_authorization_refusal_is_still_a_denial(tmp_path: Path):
    capability = _HostileFailure("should never execute")
    engine = _engine(tmp_path / "denied.db", capability, "hostile:other")
    task = _seed(engine, capability.name, "hostile:read")

    result = engine.run_task(task.id)

    assert capability.calls == 0
    assert result.status is TaskStatus.FAILED
    events = engine.storage.list_events(task.id)
    assert [e.kind for e in events if e.kind == "permission.denied"] == ["permission.denied"]
    assert denial_evidence(events, step_index=0) is True
    assert task_outcome(result, denial_steps=frozenset({0})) is TaskOutcome.DENIED
    episode = build_episode_from_task(result, events, registry=engine.registry)
    assert episode.outcome == "denied"
    assert episode.verification["denied"] == [0]
    assert "authorization:denied" in episode.tags
    engine.shutdown()
