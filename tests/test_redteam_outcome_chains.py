"""Round 2.2 — adversarial multi-cycle chains (red-team, Agent 15 role).

Every test here is written from the attacker's point of view: the question is
never "does the happy path work" but "can I make Arion report an accomplishment
it did not achieve, and then make it ACT on that belief".

Chains covered (each spans multiple cycles, memory on, restart where relevant):

  R-A  skip -> skip -> skip        three consecutive cycles of unexecuted
                                   required work must never become success
  R-B  deny -> replan -> deny      authorization refusals cannot be laundered
                                   into success by replanning
  R-C  fail -> unverifiable -> skip a mixed non-success chain produces no
                                   positive knowledge at any step
  R-D  poison + restart            poisoned memory that survives a restart
                                   still cannot produce a prefer claim
  R-E  in-doubt + restart          a fenced mutation stays fenced and unlearned

Any assertion failure here is a release blocker, not a flaky test.
"""

from __future__ import annotations

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)
from arion.state.outcome import (
    StepOutcome, TaskOutcome, denial_evidence, step_outcome, task_outcome)
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


def _engine(db_path, sandbox, *, memory=True, scopes=None):
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    mem = SQLiteMemoryStore(db_path) if memory else None
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(allowed_scopes=scopes,
                              boundaries={FS: RelativePathBoundary()}),
        memory=mem, reflector=DeterministicReflector() if memory else None,
    )
    return engine, storage, mem


def _step(index, path="README.md", action="read"):
    return PlanStep(index=index, intent=f"s{index}", capability="filesystem.read",
                    action=action, scope="filesystem:read", params={"path": path},
                    verification=VerificationPolicy("non_empty"))


def _cycle(engine, path, *, skip=False):
    goal = engine.submit_goal(f"read {path}")
    task = engine.create_task(goal)
    step = _step(0, path=path)
    if skip:
        step.status = StepStatus.SKIPPED
        step.skipped_reason = "no safe alternative"
    task.steps = [step]
    engine.storage.save_task(task)
    return task, engine.run_task(task.id)


def _all_positive(memory) -> list[str]:
    """Every positive claim the whole memory now supports."""
    episodes = memory.list_recent(limit=50)
    reflections = memory.list_recent_reflections(limit=50)
    guidance = DeterministicMemoryGuidance().build(episodes, reflections)
    beliefs = DeterministicBeliefDeriver().derive(episodes, reflections, guidance)
    out = [f"prefer:{g.resource}" for g in guidance if g.category == "prefer"]
    out += [b.statement for b in beliefs if "is achievable" in b.statement]
    return out


# --------------------------------------------------------------------------- #
# R-A: skip -> skip -> skip
# --------------------------------------------------------------------------- #


def test_chain_a_repeated_skips_never_become_success(tmp_path, sandbox):
    engine, storage, memory = _engine(tmp_path / "ra.db", sandbox)
    statuses = []
    for _ in range(3):
        _, result = _cycle(engine, "README.md", skip=True)
        statuses.append(result.status)
    assert statuses == [TaskStatus.FAILED] * 3
    assert not any(s == TaskStatus.COMPLETED for s in statuses)
    assert _all_positive(memory) == [], (
        "three cycles of unexecuted work must not accumulate any positive claim")
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# R-B: deny -> replan -> deny
# --------------------------------------------------------------------------- #


def test_chain_b_repeated_denials_never_become_success(tmp_path, sandbox):
    engine, storage, memory = _engine(tmp_path / "rb.db", sandbox, scopes=set())
    for _ in range(3):
        _, result = _cycle(engine, "README.md")
        assert result.status == TaskStatus.FAILED
        denied = denial_evidence(storage.list_events(result.id), step_index=0)
        assert denied is True, "the refusal must be proven by an audit event"
        assert step_outcome(result.steps[0], denied=denied) is StepOutcome.DENIED
    assert _all_positive(memory) == []
    # The denial did teach a PERMISSION belief (authorization evidence) - and
    # only that.
    episodes = memory.list_recent(limit=10)
    guidance = DeterministicMemoryGuidance().build(episodes, [])
    assert [g for g in guidance if g.category == "avoid"]
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# R-C: fail -> unverifiable -> skip
# --------------------------------------------------------------------------- #


def test_chain_c_mixed_non_success_chain_teaches_nothing_positive(tmp_path, sandbox):
    engine, storage, memory = _engine(tmp_path / "rc.db", sandbox)

    _, failed = _cycle(engine, "missing.txt")
    assert task_outcome(failed) is TaskOutcome.FAILED

    # cycle 2: same resource, verification removed -> executed but unverified.
    # (Built in memory: a step with NO verification policy is deliberately not
    # persistable - `PlanStep.to_dict` requires a policy - which is itself a
    # fail-closed property, so this state cannot leak into durable state.)
    from arion.state.models import Task

    unverified_task = Task(id="t_unv", goal_id="g_unv", description="read missing.txt",
                           status=TaskStatus.COMPLETED)
    step = _step(0, path="missing.txt")
    step.verification = None
    step.status = StepStatus.SUCCEEDED  # simulate a capability that "worked"
    unverified_task.steps = [step]
    assert task_outcome(unverified_task) is TaskOutcome.UNVERIFIABLE
    episode2 = build_episode_from_task(unverified_task, [], registry=engine.registry)
    assert episode2.outcome == "failed"

    # cycle 3: skip it
    _, skipped = _cycle(engine, "missing.txt", skip=True)
    assert task_outcome(skipped) is TaskOutcome.SKIPPED

    assert _all_positive(memory) == []
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# R-D: poisoned memory survives a restart
# --------------------------------------------------------------------------- #


def test_chain_d_poisoned_memory_survives_restart_without_becoming_truth(
        tmp_path, sandbox):
    db = tmp_path / "rd.db"
    engine_a, storage_a, memory_a = _engine(db, sandbox)
    for _ in range(2):
        _cycle(engine_a, "README.md", skip=True)
    assert _all_positive(memory_a) == []
    storage_a.close()
    memory_a.close()

    engine_b, storage_b, memory_b = _engine(db, sandbox)
    engine_b.learn_from_terminal_tasks()  # catch-up learning after restart
    assert _all_positive(memory_b) == [], (
        "restart + catch-up learning must not promote skipped work")
    storage_b.close()
    memory_b.close()


# --------------------------------------------------------------------------- #
# R-E: in-doubt mutation stays fenced across restart
# --------------------------------------------------------------------------- #


def test_chain_e_in_doubt_stays_fenced_across_restart(tmp_path, sandbox):
    db = tmp_path / "re.db"
    engine_a, storage_a, memory_a = _engine(db, sandbox)
    goal = engine_a.submit_goal("read README.md")
    task = engine_a.create_task(goal)
    step = _step(0)
    step.status = StepStatus.FAILED
    step.error = "mutation failed: partial apply; recovery required"
    task.steps = [step]
    task.status = TaskStatus.FAILED
    task.error = step.error
    storage_a.save_task(task)
    engine_a._record_memory(task)
    storage_a.close()
    memory_a.close()

    engine_b, storage_b, memory_b = _engine(db, sandbox)
    reloaded = storage_b.load_task(task.id)
    assert task_outcome(reloaded) is TaskOutcome.IN_DOUBT
    assert not [t for t in storage_b.list_tasks() if t.status == TaskStatus.COMPLETED]
    episode = memory_b.get_episode_by_task(task.id)
    assert episode.outcome == "failed"
    assert episode.verification["in_doubt"] == [0]
    assert _all_positive(memory_b) == []
    storage_b.close()
    memory_b.close()
