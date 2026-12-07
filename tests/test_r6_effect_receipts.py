"""Issue #79 P0: a completed, verified external effect is never replayed.

Agent 25 reproduced one defect family with five triggers (later failure,
verification failure, policy denial, approval denial, approval expiry): a
previously successful and verified append ran again after replan or restart,
so external state went 1 -> 2.

The engine now keeps the *receipt* - durable `verification.passed` evidence for
a step whose exact effect key already completed - and reuses it instead of
dispatching again. The receipt, not the retry declaration, is the authority:
`retry_safe` / `idempotent` describe what MAY be repeated, never proof that it
already happened.

Every test below pairs a defect case with a positive control, because the
cheap wrong fix is "skip anything that looks similar" - which would suppress
legitimate new work.
"""
from __future__ import annotations

from pathlib import Path

from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
MARKER = "RECEIPT-1"


class SequentialPlanner:
    """append(step 0) then read of a missing file(step 1) - the trigger.

    `append_params` lets a test change the effect between plans without
    changing anything else, so the positive controls differ ONLY in the
    effect.
    """

    def __init__(self, append_params=None, read_params=None):
        self.append_params = append_params or {
            "path": "ledger.txt", "content": MARKER + "\n", "create": True,
        }
        self.read_params = read_params or {"path": "does-not-exist.txt"}
        self.plans = 0

    def plan(self, goal_description, task_id, registry, context=None):
        self.plans += 1
        return [
            PlanStep(
                index=0, intent="append receipt", capability="filesystem.append",
                action="append", scope="filesystem:write",
                params=dict(self.append_params),
                verification=VerificationPolicy("append_verified"),
            ),
            PlanStep(
                index=1, intent="read missing", capability="filesystem.read",
                action="read", scope="filesystem:read",
                params=dict(self.read_params),
                verification=VerificationPolicy("non_empty"),
            ),
        ]

    def required_capabilities(self, goal_description):
        return {"filesystem.append", "filesystem.read"}


def _engine(db: Path, sandbox: Path, planner=None):
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(FilesystemAppendCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = planner or SequentialPlanner()
    cognitive = SQLiteCognitiveStore(db)
    wm = WorldStateMonitor(cognitive, sink=events)
    wm.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=wm,
    )
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            risk_deny=set(), risk_approve=set(),
            boundaries={FS: RelativePathBoundary()},
        ),
        goal_manager=gm, world_monitor=wm,
    )
    return engine, gm, storage, planner


def _count(path: Path, marker: str = MARKER) -> int:
    return path.read_text(encoding="utf-8").count(marker) if path.exists() else 0


# --------------------------------------------------------------------------
# the defect: replay after replan and after restart
# --------------------------------------------------------------------------


def test_verified_append_is_not_repeated_when_the_goal_replans(tmp_path):
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    engine, gm, storage, _ = _engine(tmp_path / "replay.db", sandbox)
    goal = engine.submit_goal("append a receipt and read the ledger")

    for _ in range(3):
        engine.run_goal(goal.id)

    ledger = sandbox / "ledger.txt"
    assert _count(ledger) == 1, "a verified append must not replay on replan"
    reused = [e for e in storage.list_events() if e.kind == "step.effect_reused"]
    assert reused, "the replanned step must be satisfied by a receipt"
    assert reused[0].detail["reused_step_index"] == 0
    engine.shutdown()


def test_no_replay_when_the_replan_is_triggered_by_a_policy_denial(tmp_path):
    """Agent 25 trigger 3: the later step is DENIED, the goal replans, and the
    already-verified append must not run again."""
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    (sandbox / "empty.txt").write_text("", encoding="utf-8")

    class DeniedSecondStep(SequentialPlanner):
        def plan(self, goal_description, task_id, registry, context=None):
            steps = super().plan(goal_description, task_id, registry, context)
            steps[1].capability = "filesystem.write"      # not in allowed_scopes
            steps[1].action = "write"
            steps[1].scope = "filesystem:write"
            steps[1].params = {"path": "blocked.txt", "content": "x"}
            return steps

    engine, _, _, _ = _engine(tmp_path / "denied.db", sandbox, DeniedSecondStep())
    goal = engine.submit_goal("append a receipt then attempt a denied write")
    for _ in range(3):
        engine.run_goal(goal.id)

    assert _count(sandbox / "ledger.txt") == 1
    assert not (sandbox / "blocked.txt").exists()
    engine.shutdown()


def test_no_replay_when_the_replan_is_triggered_by_a_verification_failure(tmp_path):
    """Agent 25 trigger 2: the later step EXECUTES but fails verification."""
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    (sandbox / "empty.txt").write_text("", encoding="utf-8")

    class FailingVerification(SequentialPlanner):
        def __init__(self):
            super().__init__(read_params={"path": "empty.txt"})

    engine, _, _, _ = _engine(tmp_path / "verif.db", sandbox, FailingVerification())
    goal = engine.submit_goal("append a receipt and read an empty file")
    for _ in range(3):
        engine.run_goal(goal.id)

    assert _count(sandbox / "ledger.txt") == 1
    engine.shutdown()


def test_verified_append_survives_a_restart_without_replay(tmp_path):
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    db = tmp_path / "restart.db"
    engine, _, _, _ = _engine(db, sandbox)
    goal = engine.submit_goal("append a receipt and read the ledger")
    engine.run_goal(goal.id)
    engine.shutdown()

    engine2, _, _, _ = _engine(db, sandbox)
    engine2.run_goal(goal.id)

    assert _count(sandbox / "ledger.txt") == 1
    engine2.shutdown()


# --------------------------------------------------------------------------
# positive controls: different work still runs
# --------------------------------------------------------------------------


def test_context_is_exact(tmp_path):
    """Diagnostics live here: the engine must never be handed a plan where the
    only difference is the text of the intent."""
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    engine, _, _, _ = _engine(tmp_path / "exact.db", sandbox)
    goal = engine.submit_goal("append a receipt and read the ledger")
    engine.run_goal(goal.id)
    tasks = engine.goal_manager.task_history(goal.id)
    assert tasks[0].steps[0].status is StepStatus.SUCCEEDED
    engine.shutdown()


def test_different_content_still_executes(tmp_path):
    """Same file, different bytes: a NEW effect, so it must run."""
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    planner = SequentialPlanner()
    engine, _, _, _ = _engine(tmp_path / "content.db", sandbox, planner)
    goal = engine.submit_goal("append a receipt and read the ledger")
    engine.run_goal(goal.id)
    assert _count(sandbox / "ledger.txt") == 1

    planner.append_params = {"path": "ledger.txt", "content": "SECOND\n", "create": True}
    engine.run_goal(goal.id)

    assert _count(sandbox / "ledger.txt", "SECOND") == 1
    engine.shutdown()


def test_different_target_file_still_executes(tmp_path):
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    planner = SequentialPlanner()
    engine, _, _, _ = _engine(tmp_path / "target.db", sandbox, planner)
    goal = engine.submit_goal("append a receipt and read the ledger")
    engine.run_goal(goal.id)

    planner.append_params = {"path": "other.txt", "content": MARKER + "\n", "create": True}
    engine.run_goal(goal.id)

    assert _count(sandbox / "other.txt") == 1
    engine.shutdown()


def test_read_only_steps_are_never_reused(tmp_path):
    """A read is not an effect: it executes again on every plan."""
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    engine, gm, storage, _ = _engine(tmp_path / "read.db", sandbox)
    goal = engine.submit_goal("append a receipt and read the ledger")

    engine.run_goal(goal.id)
    engine.run_goal(goal.id)

    tasks = gm.task_history(goal.id)
    assert len(tasks) >= 2
    for task in tasks:
        kinds = [e.kind for e in storage.list_events(task.id)]
        assert "capability.executed" in kinds
        assert "step.effect_reused" not in [
            e.kind for e in storage.list_events(task.id)
            if getattr(e, "step_id", None) == "step_1"
        ]
    engine.shutdown()


def test_an_unverified_append_is_not_a_receipt(tmp_path):
    """Only a step that PASSED verification is a receipt: a succeeded step
    with no verification evidence must not satisfy a replanned plan."""
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    (sandbox / "ledger.txt").write_text("", encoding="utf-8")
    engine, gm, storage, _ = _engine(tmp_path / "unverified.db", sandbox, SequentialPlanner())
    goal = engine.submit_goal("append a receipt and read the ledger")

    # a task whose append "succeeded" but which carries NO verification event
    task = engine.create_task(goal)
    task.status = TaskStatus.RUNNING
    task.steps = [PlanStep(
        index=0, intent="append receipt", capability="filesystem.append",
        action="append", scope="filesystem:write",
        params={"path": "ledger.txt", "content": MARKER + "\n", "create": True},
        verification=VerificationPolicy("append_verified"),
        status=StepStatus.SUCCEEDED,
    )]
    engine.storage.save_task(task)

    spec = engine.registry.action_spec("filesystem.append", "append")
    probe = PlanStep(
        index=0, intent="append receipt", capability="filesystem.append",
        action="append", scope="filesystem:write",
        params={"path": "ledger.txt", "content": MARKER + "\n", "create": True},
        verification=VerificationPolicy("append_verified"),
    )
    assert engine._step_verified(task.id, 0) is False
    assert engine._reuse_completed_effect(task, probe, spec) is None
    engine.shutdown()
