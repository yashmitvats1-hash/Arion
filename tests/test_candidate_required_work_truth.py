"""Canonical candidate: required work must execute before a task is COMPLETED.

Reproduced on the candidate base (PR #30 rebased onto main, tree 22121b0):
a goal whose only required read was refused by policy produced one failed
task, then - on the next `run_goal` - memory guidance transformed the plan,
the REQUIRED step was SKIPPED, and the engine reported the task COMPLETED
(`step.skipped` -> `task.completed`) on a policy that grants nothing.

That is a false success: nothing executed, an attempt was never made, no
result exists and no verification ran. Issue #61 makes task/goal/memory
agreement a release blocker.

The fix is in the engine's completion contract:
* `_required_work_blocker` / `_fail_task_on_skipped_required` terminalise a
  task whose required steps were skipped (both completion sites);
* `_block_on_refused_required_work` blocks the goal durably when a failing
  task's required work was DENIED (step-correlated `permission.denied` /
  `approval.denied` event) or SKIPPED, so repeated `run_goal` calls stop
  minting fresh failed tasks.
"""
from __future__ import annotations

from pathlib import Path

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


class _HostileFailure:
    name = "probe.read"
    description = "fails with authorization-sounding prose"
    actions = [ActionSpec(
        name="read", description="read", required_scope="probe:read",
        risk="low", side_effects="read_only", retry_safe=True, idempotent=True,
    )]

    def execute(self, action, params):
        raise CapabilityError("permission denied: caller not permitted")


def _sandbox(tmp_path: Path) -> Path:
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("hello", encoding="utf-8")
    return sandbox


def _goal_engine(db: Path, sandbox: Path, *, scopes, capability=None):
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(capability or FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(db)
    monitor = WorldStateMonitor(cognitive, sink=events)
    monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    goal_manager = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=monitor,
    )
    memory = SQLiteMemoryStore(db)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(allowed_scopes=scopes,
                              boundaries={FS: RelativePathBoundary()}),
        goal_manager=goal_manager, world_monitor=monitor,
        strategy_selector=StrategySelector(),
        memory=memory, reflector=DeterministicReflector(),
    )
    return engine, goal_manager, storage, memory


def _plain_engine(db: Path, sandbox: Path, *, scopes, capability=None):
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(capability or FilesystemReadCapability(sandbox))
    planner = DeterministicPlanner()
    memory = SQLiteMemoryStore(db)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes=scopes,
                              boundaries={FS: RelativePathBoundary()}),
        memory=memory, reflector=DeterministicReflector(),
        scheduler_reclaim_on_start=False, lock_wait_max_seconds=0,
    )
    return engine, storage, memory


def test_skipped_required_step_never_completes_the_task(tmp_path: Path):
    """Direct contract test at both completion sites."""
    sandbox = _sandbox(tmp_path)
    engine, storage, memory = _plain_engine(
        tmp_path / "skip.db", sandbox, scopes={"filesystem:read"})
    goal = engine.submit_goal("read README.md")
    task = Task(id="task-skip", goal_id=goal.id, description="read")
    task.steps = [PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        verification=VerificationPolicy("non_empty"),
        status=StepStatus.SKIPPED, skipped_reason="memory guidance avoid",
    )]
    storage.save_task(task)

    assert engine._required_work_blocker(task) is not None
    assert engine._fail_task_on_skipped_required(task, phase="test") is True

    durable = storage.load_task(task.id)
    assert durable.status is TaskStatus.FAILED
    assert "required work not executed" in (durable.error or "")
    failed = [e for e in storage.list_events(task.id) if e.kind == "task.failed"]
    assert failed and failed[-1].detail["outcome"] == "skipped_required"
    assert failed[-1].detail["skipped_required_steps"] == [0]
    engine.shutdown()
    memory.close()


def test_verified_required_success_still_completes(tmp_path: Path):
    """Positive control: the guard must not block genuine success."""
    sandbox = _sandbox(tmp_path)
    engine, storage, memory = _plain_engine(
        tmp_path / "ok.db", sandbox, scopes={"filesystem:read"})
    goal = engine.submit_goal("read README.md")
    task = Task(id="task-ok", goal_id=goal.id, description="read")
    task.steps = [PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )]
    storage.save_task(task)

    result = engine.run_task(task.id)

    assert result.status is TaskStatus.COMPLETED
    assert engine._required_work_blocker(result) is None
    engine.shutdown()
    memory.close()


def test_refused_goal_terminates_within_one_retry(tmp_path: Path):
    """The reproduced defect: a refused goal minted one task per call, forever.

    One refusal is not necessarily final (a fresh approval may arrive), so the
    first cycle may replan; the SECOND consecutive authorization refusal blocks
    the goal durably and later calls create nothing.
    """
    sandbox = _sandbox(tmp_path)
    engine, goal_manager, storage, memory = _goal_engine(
        tmp_path / "refused.db", sandbox, scopes=set())
    goal = engine.submit_goal("read README.md")

    created = []
    for _ in range(5):
        goal_after = engine.run_goal(goal.id)
        created.append(len(goal_manager.task_history(goal.id)))

    assert goal_after.status.value == "blocked"
    blockers = [b.get("type") for b in goal_after.blockers]
    assert len(blockers) == 1
    # the refusal is reported as such; if the replanned step was instead
    # skipped by memory guidance, the truthful blocker is work_skipped.
    assert blockers[0] in {"authorization_denied", "work_skipped"}
    assert created[-1] == 2 and created[-1] == created[-2], (
        "refused work must not create a fresh task on every call")
    history = goal_manager.task_history(goal.id)
    assert all(t.status is TaskStatus.FAILED for t in history)
    engine.shutdown()
    memory.close()


def test_capability_wording_does_not_create_a_denial_blocker(tmp_path: Path):
    """Positive control for R3-G03: prose is not evidence of a refusal."""
    sandbox = _sandbox(tmp_path)
    engine, goal_manager, storage, memory = _goal_engine(
        tmp_path / "wording.db", sandbox, scopes={"probe:read"},
        capability=_HostileFailure())
    goal = engine.submit_goal("read the restricted file")

    result = engine.run_goal(goal.id)

    blockers = [b.get("type") for b in (result.blockers or [])]
    assert "authorization_denied" not in blockers
    engine.shutdown()
    memory.close()


def test_blocked_refusal_survives_restart(tmp_path: Path):
    sandbox = _sandbox(tmp_path)
    db = tmp_path / "restart.db"
    engine, goal_manager, storage, memory = _goal_engine(db, sandbox, scopes=set())
    goal = engine.submit_goal("read README.md")
    engine.run_goal(goal.id)
    engine.shutdown()
    memory.close()

    engine2, goal_manager2, storage2, memory2 = _goal_engine(db, sandbox, scopes=set())
    resumed = engine2.run_goal(goal.id)

    assert resumed.status.value == "blocked"
    assert len(goal_manager2.task_history(goal.id)) == 2
    # durable: further calls after the restart create nothing new
    engine2.run_goal(goal.id)
    assert len(goal_manager2.task_history(goal.id)) == 2
    engine2.shutdown()
    memory2.close()
