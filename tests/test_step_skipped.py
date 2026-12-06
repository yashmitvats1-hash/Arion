"""Explicit step_skipped semantics (architecture directive #2), under the
canonical outcome contract (Round 2.2).

Skipped steps are NEVER silently deleted: they remain in the plan with
status SKIPPED, carry provenance, are audited (step.skipped), survive restart
without re-execution, and the task always reaches a terminal state (never a
dangling 'planned' / RuntimeError).

A skip is also never success (T4 / T6 / T7): a skipped REQUIRED step blocks
completion and never satisfies the prerequisite of a required dependent; a
skipped OPTIONAL step does neither.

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


def test_all_steps_skipped_fails_task_with_audit(tmp_path, sandbox):
    engine, storage = _engine(tmp_path / "skip.db", sandbox)
    steps = [_skip_step(_step(0)), _skip_step(_step(1, action="list", params={"path": "."}))]
    task = _make_task(engine, steps)
    result = engine.run_task(task.id)

    # terminal state reached - never a dangling 'planned' or RuntimeError
    assert result.status == TaskStatus.FAILED
    assert all(s.status == StepStatus.SKIPPED for s in result.steps)
    # audit: step.skipped per skipped step + task.failed naming what was not
    # achieved; a skip is never completion (canonical outcome contract T6).
    kinds = [e.kind for e in storage.list_events(task.id)]
    assert kinds.count("step.skipped") == 2
    assert "task.completed" not in kinds
    failed = [e for e in storage.list_events(task.id) if e.kind == "task.failed"][0]
    assert failed.detail["reason"] == "required_step_skipped"
    assert failed.detail["unachieved"] == [0, 1]
    # nothing was executed
    assert not [e for e in storage.list_events(task.id) if e.kind == "capability.executed"]
    storage.close()


def test_partially_skipped_executes_rest(tmp_path, sandbox):
    engine, storage = _engine(tmp_path / "skip.db", sandbox)
    steps = [
        _skip_step(_step(0, params={"path": "README.md"})),          # skipped
        _step(1, action="list", params={"path": "."}),               # executes
        _step(2, params={"path": "notes.txt"}),                      # executes
    ]
    task = _make_task(engine, steps)
    result = engine.run_task(task.id)

    # The skipped step is REQUIRED and was not achieved, so the task is not
    # completed - the independent steps still ran.
    assert result.status == TaskStatus.FAILED
    assert "required_step_skipped" in (result.error or "")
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


def test_skipped_required_step_does_not_satisfy_dependencies(tmp_path, sandbox):
    """T4: a skip is never success and never releases a required dependent."""
    engine, storage = _engine(tmp_path / "skip.db", sandbox)
    steps = [
        _skip_step(_step(0, params={"path": "README.md"})),           # skipped prereq
        _step(1, params={"path": "notes.txt"}, depends_on=[0]),       # dependent
    ]
    task = _make_task(engine, steps)
    result = engine.run_task(task.id)

    assert result.status == TaskStatus.FAILED
    assert result.steps[0].status == StepStatus.SKIPPED
    # never dispatched: its prerequisite was not achieved
    assert result.steps[1].status == StepStatus.NOT_RUN
    executed = {e.step_id for e in storage.list_events(task.id)
                if e.kind == "capability.executed"}
    assert executed == set()
    storage.close()


def test_skipped_optional_step_satisfies_dependencies(tmp_path, sandbox):
    """T7: an OPTIONAL skip blocks nothing and promotes nothing."""
    engine, storage = _engine(tmp_path / "skip.db", sandbox)
    optional_prereq = _step(0, params={"path": "README.md"})
    optional_prereq.optional = True
    steps = [
        _skip_step(optional_prereq),                                  # skipped optional
        _step(1, params={"path": "notes.txt"}, depends_on=[0]),       # dependent
    ]
    task = _make_task(engine, steps)
    result = engine.run_task(task.id)

    assert result.status == TaskStatus.COMPLETED
    assert result.steps[0].status == StepStatus.SKIPPED
    assert result.steps[1].status == StepStatus.SUCCEEDED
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
    assert resumed.status == TaskStatus.FAILED  # the skip is still not success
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
    # a skip is recorded as a skip, never as a completed episode (K1/K3)
    assert ep.outcome == "failed"
    assert ep.verification["skipped"] == [0]
    assert 0 not in ep.verification["passed"]
    assert ep.verification["achieved"] is False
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
