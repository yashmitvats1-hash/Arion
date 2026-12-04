"""R22-C08: interrupted-step recovery (round-3 concurrent crash recovery).

A process can die while a step is durably RUNNING. On restart the engine must
resolve that step by the action's *own* declared semantics:

* retry-safe + idempotent + no side effect  -> return to PENDING and let the
  normal authorization/verification pipeline dispatch it again;
* anything else (non-idempotent mutation, unknown capability, unknown action)

  -> IN_DOUBT: the task is fenced as a non-success, a recovery record is
  committed where a registry exists, and the effect is never re-executed.

Recovery itself never executes, authorizes, or completes anything.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from arion.capabilities.registry import ActionSpec
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.capabilities.registry import CapabilityRegistry
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage


class _SafeRead:
    name = "recovery.read"
    description = "retry-safe read"
    actions = [ActionSpec(
        name="read",
        description="read",
        required_scope="recovery:read",
        risk="low",
        side_effects="read_only",
        retry_safe=True,
        idempotent=True,
    )]

    def __init__(self) -> None:
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        return {"ok": True, "body": "readme", "call": self.calls}


class _UnsafeAppend:
    name = "recovery.append"
    description = "non-idempotent append"
    actions = [ActionSpec(
        name="append",
        description="append",
        required_scope="recovery:write",
        risk="low",
        side_effects="mutating",
        retry_safe=False,
        idempotent=False,
    )]

    def __init__(self) -> None:
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        return {"ok": True, "call": self.calls}


def _engine(db: Path, capability, scope: str) -> ArionEngine:
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    if capability is not None:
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


def _seed_interrupted(
    engine: ArionEngine,
    capability_name: str,
    action: str,
    scope: str,
) -> Task:
    """Persist a task whose only step was durably RUNNING when we crashed."""
    goal = engine.submit_goal("interrupted step recovery")
    task = Task(id=f"task-interrupted-{action}", goal_id=goal.id, description="recovery")
    task.steps = [PlanStep(
        index=0,
        intent="finish the interrupted work",
        capability=capability_name,
        action=action,
        scope=scope,
        verification=VerificationPolicy("non_empty"),
        max_attempts=1,
    )]
    task.steps[0].status = StepStatus.RUNNING
    task.steps[0].attempts = 1
    engine.storage.save_task(task)
    return task


def test_retry_safe_interrupted_step_is_redispatched_and_completes(tmp_path: Path) -> None:
    capability = _SafeRead()
    engine = _engine(tmp_path / "safe.db", capability, "recovery:read")
    task = _seed_interrupted(engine, capability.name, "read", "recovery:read")

    result = engine.run_task(task.id)

    assert result.status is TaskStatus.COMPLETED
    assert capability.calls == 1  # recovered to PENDING, then dispatched once
    events = [e for e in engine.storage.list_events(task.id) if e.kind == "step.recovered"]
    assert [e.detail["decision"] for e in events] == ["retry"]
    assert events[0].detail["retry_safe"] is True
    engine.shutdown()


def test_non_retry_safe_interrupted_step_is_fenced_without_replay(tmp_path: Path) -> None:
    capability = _UnsafeAppend()
    engine = _engine(tmp_path / "unsafe.db", capability, "recovery:write")
    task = _seed_interrupted(engine, capability.name, "append", "recovery:write")

    result = engine.run_task(task.id)

    assert result.status is TaskStatus.FAILED
    assert capability.calls == 0  # the ambiguous mutation is NEVER re-executed
    assert result.steps[0].status is StepStatus.FAILED
    assert "in doubt" in (result.steps[0].error or "")
    assert result.completed_at is not None
    recoveries = engine.storage.list_recoveries(task_id=task.id)
    assert len(recoveries) == 1
    events = [e for e in engine.storage.list_events(task.id) if e.kind == "step.recovered"]
    assert [e.detail["decision"] for e in events] == ["in_doubt"]
    engine.shutdown()


def test_unknown_capability_interrupted_step_fails_closed(tmp_path: Path) -> None:
    engine = _engine(tmp_path / "unknown.db", None, "recovery:read")
    task = _seed_interrupted(engine, "ghost.capability", "read", "recovery:read")

    result = engine.run_task(task.id)

    assert result.status is TaskStatus.FAILED
    assert "in_doubt" in (result.error or "")
    assert result.steps[0].status is StepStatus.FAILED
    engine.shutdown()


def test_repeated_restarts_keep_one_terminal_outcome(tmp_path: Path) -> None:
    capability = _UnsafeAppend()
    db = tmp_path / "restart.db"
    engine = _engine(db, capability, "recovery:write")
    task = _seed_interrupted(engine, capability.name, "append", "recovery:write")
    first = engine.run_task(task.id)
    second = engine.run_task(task.id)
    engine.shutdown()

    resumed = _engine(db, capability, "recovery:write")
    third = resumed.run_task(task.id)

    assert [first.status, second.status, third.status] == [TaskStatus.FAILED] * 3
    assert capability.calls == 0
    assert len(resumed.storage.list_recoveries(task_id=task.id)) == 1
    resumed.shutdown()


def test_non_retry_safe_dispatch_is_recorded_before_the_effect(tmp_path: Path) -> None:
    """The durable dispatch record is what makes at-most-once knowable."""
    capability = _UnsafeAppend()
    engine = _engine(tmp_path / "record.db", capability, "recovery:write")
    goal = engine.submit_goal("dispatch record")
    task = Task(id="task-dispatch", goal_id=goal.id, description="dispatch")
    task.steps = [PlanStep(
        index=0,
        intent="append once",
        capability=capability.name,
        action="append",
        scope="recovery:write",
        verification=VerificationPolicy("non_empty"),
        max_attempts=1,
    )]
    engine.storage.save_task(task)

    seen: list[str] = []
    original = capability.execute

    def spying(action, params):
        durable = engine.storage.load_task(task.id)
        seen.append(durable.steps[0].status.value)
        return original(action, params)

    capability.execute = spying  # type: ignore[method-assign]
    result = engine.run_task(task.id)

    assert result.status is TaskStatus.COMPLETED
    assert seen == ["running"], "the invocation must be durable BEFORE the effect"
    engine.shutdown()


def test_hard_crash_after_effect_never_duplicates_the_append(tmp_path: Path) -> None:
    """Issue #18 F10, kept as a permanent regression (subprocess hard crash)."""
    from scripts import audit_issue18_repro as repro

    root = tmp_path
    (root / "sandbox").mkdir()
    outcome = repro.crash_append_duplicate(root)

    assert outcome["child_returncode"] == 86, outcome
    assert outcome["after_crash"] == "BASEA", outcome
    assert outcome["after_restart"] == "BASEA", outcome
    assert outcome["goal_status"] != "completed", outcome
    assert outcome["task_status"] == "failed", outcome
    assert outcome["append_attempts_total"] == 1, outcome
    assert outcome["recovery_records"] == 1, outcome


@pytest.mark.parametrize("retry_safe_expected", [True, False])
def test_recovery_decision_follows_declared_action_semantics(
    tmp_path: Path, retry_safe_expected: bool
) -> None:
    if retry_safe_expected:
        capability, scope, expected = _SafeRead(), "recovery:read", "retry"
    else:
        capability, scope, expected = _UnsafeAppend(), "recovery:write", "in_doubt"
    engine = _engine(tmp_path / f"semantics-{retry_safe_expected}.db", capability, scope)
    task = _seed_interrupted(engine, capability.name, capability.actions[0].name, scope)

    engine.run_task(task.id)

    events = [e for e in engine.storage.list_events(task.id) if e.kind == "step.recovered"]
    assert [e.detail["decision"] for e in events] == [expected]
    engine.shutdown()
