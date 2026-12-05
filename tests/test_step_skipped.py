"""Explicit step_skipped semantics (architecture directive #2).

Skipped steps are NEVER silently deleted: they remain in the plan with
status SKIPPED, carry provenance, are audited (step.skipped), satisfy
dependencies, survive restart without re-execution, and the task always
reaches a terminal state (never a dangling 'planned' / RuntimeError).

Scenarios: all-skipped, partially-skipped, dependency interactions,
restart/resume, audit ordering, memory provenance.
"""

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import MemoryGuidance
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


def _engine(db_path, sandbox, memory=True):
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    return ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(boundaries={FS: RelativePathBoundary()}),
        memory=SQLiteMemoryStore(db_path) if memory else None,
        reflector=DeterministicReflector() if memory else None,
    ), storage


def _step(index, capability="filesystem.read", action="read", params=None, depends_on=None):
    return PlanStep(
        index=index, intent=f"s{index}", capability=capability, action=action,
        scope="filesystem:read", params=params or {"path": "README.md"},
        verification=VerificationPolicy("non_empty"),
        depends_on=list(depends_on or []),
    )


def _skip_step(step, reason="no safe alternative per memory guidance"):
    """Manually apply an explicit skip (same semantics as guidance)."""
    step.status = StepStatus.SKIPPED
    step.skipped_reason = reason
    step.guidance.append({
        "category": "step_skipped", "capability": step.capability, "action": step.action,
        "resource": step.params.get("path"), "guidance_id": "g_1",
        "episode_id": "ep_1", "reflection_id": "refl_1", "reason": reason,
    })
    return step


def _make_task(engine, steps):
    goal = engine.submit_goal("skip test")
    task = engine.create_task(goal)
    task.steps = steps
    engine.storage.save_task(task)
    return task


def test_all_steps_skipped_is_a_terminal_non_success(tmp_path, sandbox):
    """Issue #61: a task whose ONLY steps were skipped reaches a terminal state
    - but that state is FAILED, never COMPLETED. Nothing ran, so nothing was
    accomplished; a COMPLETED label here is a manufactured success."""
    engine, storage = _engine(tmp_path / "skip.db", sandbox)
    steps = [_skip_step(_step(0)), _skip_step(_step(1, action="list", params={"path": "."}))]
    task = _make_task(engine, steps)
    result = engine.run_task(task.id)

    # terminal state reached - never a dangling 'planned' or RuntimeError
    assert result.status == TaskStatus.FAILED
    assert all(s.status == StepStatus.SKIPPED for s in result.steps)
    assert "required work not executed" in (result.error or "")
    # audit: step.skipped per skipped step + a task.failed carrying the reason
    kinds = [e.kind for e in storage.list_events(task.id)]
    assert kinds.count("step.skipped") == 2
    assert "task.completed" not in kinds
    failed = [e for e in storage.list_events(task.id) if e.kind == "task.failed"][0]
    assert failed.detail["outcome"] == "skipped_required"
    assert failed.detail["skipped_required_steps"] == [0, 1]
    # nothing was executed
    assert not [e for e in storage.list_events(task.id) if e.kind == "capability.executed"]
    storage.close()


def test_partially_skipped_executes_rest(tmp_path, sandbox):
    engine, storage = _engine(tmp_path / "skip.db", sandbox)
    steps = [
        _skip_step(_step(0, params={"path": "README.md"})),  # optional
        _step(1, action="list", params={"path": "."}),               # executes
        _step(2, params={"path": "notes.txt"}),                      # executes
    ]
    task = _make_task(engine, steps)
    result = engine.run_task(task.id)

    # Issue #61: a skipped REQUIRED step means the task's required work was
    # not executed, so the task is terminal FAILED (never a manufactured
    # COMPLETED). Everything below still holds: the skip is audited, the
    # remaining steps run, and the skipped step is never re-executed.
    assert result.status == TaskStatus.FAILED
    assert result.steps[0].status == StepStatus.SKIPPED
    assert result.steps[1].status == StepStatus.SUCCEEDED
    assert result.steps[2].status == StepStatus.SUCCEEDED
    # skipped step was NEVER executed; the others were
    executed = {e.step_id for e in storage.list_events(task.id) if e.kind == "capability.executed"}
    assert executed == {"step_1", "step_2"}
    assert "step_0" not in executed
    # audit ordering: skipped step audited before execution of the rest
    kinds = [e.kind for e in storage.list_events(task.id)]
    assert kinds.index("step.skipped") < kinds.index("capability.executed")
    storage.close()


def test_skipped_step_satisfies_dependencies(tmp_path, sandbox):
    """A skipped prerequisite is terminal: dependents still run."""
    engine, storage = _engine(tmp_path / "skip.db", sandbox)
    steps = [
        _skip_step(_step(0, params={"path": "README.md"})),           # skipped prereq
        _step(1, params={"path": "notes.txt"}, depends_on=[0]),       # dependent
    ]
    task = _make_task(engine, steps)
    result = engine.run_task(task.id)

    # Issue #61: the task is FAILED because required work (step 0) was
    # skipped; the dependency invariant below is what this test guards.
    assert result.status == TaskStatus.FAILED
    assert result.steps[0].status == StepStatus.SKIPPED
    assert result.steps[1].status == StepStatus.SUCCEEDED  # ran despite skipped dep
    storage.close()


def test_restart_resume_skipped_not_reexecuted(db_path, sandbox, fresh_engine):
    """Checkpoint after a skip: a fresh process resumes and does NOT re-execute
    the skipped step (status persisted in the checkpoint)."""
    engine_a = fresh_engine(db_path, sandbox)
    steps = [
        _skip_step(_step(0, params={"path": "README.md"})),
        _step(1, action="list", params={"path": "."}),
    ]
    task = _make_task(engine_a, steps)
    task_id = task.id
    # Persist a genuine mid-execution boundary instead of moving a terminal
    # task backwards: step 0 is already SKIPPED and step 1 remains pending.
    task.status = TaskStatus.RUNNING
    task.current_step = 1
    engine_a.storage.save_task(task)
    engine_a._checkpoint(task, reason="step skipped; process interrupted")
    engine_a.storage.close()

    engine_b = fresh_engine(db_path, sandbox)
    resumed = engine_b.run_task(task_id)
    # Issue #61: a skipped REQUIRED step means the task's required work was
    # not executed, so the task is terminal FAILED (never a manufactured
    # COMPLETED). Everything below still holds: the skip is audited, the
    # remaining steps run, and the skipped step is never re-executed.
    assert resumed.status == TaskStatus.FAILED
    assert resumed.steps[0].status == StepStatus.SKIPPED  # preserved, not re-executed
    # THE INVARIANT: the skipped step is NEVER executed (in either process)
    kinds_b = [e.kind for e in engine_b.storage.list_events(task_id)]
    executed_b = {e.step_id for e in engine_b.storage.list_events(task_id) if e.kind == "capability.executed"}
    assert "step_0" not in executed_b
    assert "step_1" in executed_b
    assert kinds_b.count("task.resumed") == 1
    engine_b.storage.close()


def test_skipped_steps_persist_in_memory_provenance(tmp_path, sandbox):
    """Episode records the skipped step with its provenance (status + guidance)."""
    engine, storage = _engine(tmp_path / "skip.db", sandbox)
    steps = [_skip_step(_step(0, params={"path": "README.md"})), _step(1, action="list", params={"path": "."})]
    task = _make_task(engine, steps)
    engine.run_task(task.id)

    episodes = engine.memory.list_recent(limit=5)
    assert episodes
    ep = episodes[0]
    # The TASK reaches a terminal COMPLETED state (never a dangling 'planned'
    # state), but the EPISODE is not a success: a task that skipped planned
    # work did not achieve its plan. Corrected semantics - see
    # tests/test_false_success_memory_invariant.py (before this fix the
    # episode was 'completed' and produced `prefer` guidance + an
    # "achievable" belief for a resource that was never read).
    assert ep.outcome == "failed"
    assert ep.verification["skipped"] == [0]
    assert ep.verification["passed"] == [1]
    assert [f["category"] for f in ep.failures if f["step"] == 0] == ["skipped_work"]
    step0 = next(s for s in ep.plan_summary if s["index"] == 0)
    assert step0["status"] == "skipped"
    # the episode's guidance provenance is recorded in the task's steps
    saved = engine.storage.load_task(task.id)
    assert saved.steps[0].guidance and saved.steps[0].guidance[0]["episode_id"] == "ep_1"
    storage.close()


def test_skipped_step_survives_plan_serialization(tmp_path, sandbox):
    engine, storage = _engine(tmp_path / "skip.db", sandbox)
    steps = [_skip_step(_step(0, params={"path": "README.md"})), _step(1, action="list", params={"path": "."})]
    task = _make_task(engine, steps)
    engine.run_task(task.id)
    # round-trip: task persisted as JSON with SKIPPED status + skipped_reason
    saved = engine.storage.load_task(task.id)
    assert saved.steps[0].status == StepStatus.SKIPPED
    assert saved.steps[0].skipped_reason is not None
    assert saved.steps[0].guidance
    storage.close()
