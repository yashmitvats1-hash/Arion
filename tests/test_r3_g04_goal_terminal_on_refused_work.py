"""R3-G04: refused or never-executed required work must not mint endless tasks.

Reproduced on `baa315b`: a goal whose required read was refused stayed
``active`` and every ``run_goal`` call created a NEW failed task (5 calls -> 5
tasks), none of which could ever succeed, because replanning cannot create
authorization the policy refused.

Fixed behaviour: the first failing task that is terminally DENIED (or whose
required work is SKIPPED, i.e. never executed) blocks the goal durably with an
explicit blocker. Later calls return that state and create no work.

Guard against over-blocking: an ordinary FAILED task keeps the old semantics -
the goal stays active so the caller may replan.
"""
from __future__ import annotations

from pathlib import Path

from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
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


class _FlakyRead:
    name = "flaky.read"
    description = "fails once, transiently"
    actions = [ActionSpec(
        name="read",
        description="read",
        required_scope="flaky:read",
        risk="low",
        side_effects="read_only",
        retry_safe=True,
        idempotent=True,
    )]

    def __init__(self) -> None:
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        raise CapabilityError("temporary backend hiccup")


def _engine(db: Path, sandbox: Path, *, scopes, capability=None):
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(capability or FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(db)
    monitor = WorldStateMonitor(cognitive, sink=events)
    monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=monitor,
    )
    memory = SQLiteMemoryStore(db)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(
            allowed_scopes=scopes, boundaries={FS: RelativePathBoundary()}),
        goal_manager=gm, world_monitor=monitor,
        strategy_selector=StrategySelector(),
        memory=memory, reflector=DeterministicReflector(),
    )
    return engine, gm, storage, memory


def _sandbox(tmp_path: Path) -> Path:
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("hello", encoding="utf-8")
    return sandbox


def test_denied_required_work_blocks_the_goal_and_stops_task_creation(tmp_path: Path):
    sandbox = _sandbox(tmp_path)
    engine, gm, storage, memory = _engine(
        tmp_path / "denied.db", sandbox, scopes=set())
    goal = engine.submit_goal("read README.md")

    first = engine.run_goal(goal.id)
    assert first.status.value == "blocked"
    history = gm.task_history(goal.id)
    assert [t.status for t in history] == [TaskStatus.FAILED]

    for _ in range(4):
        again = engine.run_goal(goal.id)
        assert again.status.value == "blocked"

    # The defect was 5 calls -> 5 tasks. Now: one task, ever.
    assert [t.status for t in gm.task_history(goal.id)] == [TaskStatus.FAILED]
    blockers = gm.get_goal(goal.id).blockers
    assert [b.get("type") for b in blockers] == ["authorization_denied"]
    assert blockers[0]["steps"] == [0]
    assert [e.kind for e in storage.list_events(history[0].id)
            if e.kind == "goal.blocked"] == ["goal.blocked"]
    storage.close()
    memory.close()


def test_blocked_goal_survives_restart_without_new_tasks(tmp_path: Path):
    sandbox = _sandbox(tmp_path)
    db = tmp_path / "restart.db"
    engine, gm, storage, memory = _engine(db, sandbox, scopes=set())
    goal = engine.submit_goal("read README.md")
    engine.run_goal(goal.id)
    storage.close()
    memory.close()

    engine2, gm2, storage2, memory2 = _engine(db, sandbox, scopes=set())
    resumed = engine2.run_goal(goal.id)

    assert resumed.status.value == "blocked"
    assert len(gm2.task_history(goal.id)) == 1
    storage2.close()
    memory2.close()


def test_transient_failure_does_not_block_the_goal(tmp_path: Path):
    """Positive control: over-blocking would erase legitimate replanning."""
    sandbox = _sandbox(tmp_path)
    engine, gm, storage, memory = _engine(
        tmp_path / "flaky.db", sandbox, scopes={"flaky:read"},
        capability=_FlakyRead())
    goal = engine.submit_goal("read README.md")

    task = Task(id="task-flaky", goal_id=goal.id, description="flaky read")
    task.steps = [PlanStep(
        index=0, intent="read", capability="flaky.read", action="read",
        scope="flaky:read", params={"path": "README.md"},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )]
    storage.save_task(task)
    result = engine.run_task(task.id)

    assert result.status is TaskStatus.FAILED
    blocked = engine._block_on_refused_required_work(goal.id, gm, result)
    assert blocked is False
    assert gm.get_goal(goal.id).status.value == "active"
    storage.close()
    memory.close()


def test_skipped_required_work_blocks_with_its_own_blocker(tmp_path: Path):
    """The SKIPPED branch: no execution evidence exists, so replanning is a
    dead end too. Exercised directly because the planner-level skip path is
    already covered by the round-2.2 suites."""
    sandbox = _sandbox(tmp_path)
    engine, gm, storage, memory = _engine(
        tmp_path / "skipped.db", sandbox, scopes={"filesystem:read"})
    goal = engine.submit_goal("read README.md")
    task = Task(id="task-skipped", goal_id=goal.id, description="skipped read")
    task.steps = [PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        verification=VerificationPolicy("non_empty"),
        status=StepStatus.SKIPPED,
        skipped_reason="memory guidance said avoid",
    )]
    storage.save_task(task)

    assert engine._block_on_refused_required_work(goal.id, gm, task) is True
    blockers = gm.get_goal(goal.id).blockers
    assert [b.get("type") for b in blockers] == ["required_work_not_executed"]
    assert blockers[0]["steps"] == [0]
    storage.close()
    memory.close()
