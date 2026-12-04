"""Permanent end-to-end regression: false-success and memory reliability.

Central question: Can Arion incorrectly believe it completed a task,
retain that belief, and then make future decisions based on it?

This suite proves — end to end through engine → memory → reflection →
guidance → beliefs → planning context — that SKIPPED, DENIED, FAILED,
or UNVERIFIED work cannot become validated success or reliable knowledge:

  1. SKIPPED: a task whose steps were deliberately skipped may reach a
     terminal task state (existing audited semantics), but its episode
     must NOT yield `prefer` guidance, a "is achievable" belief, or a
     reflection claiming "All planned steps succeeded".
  2. DENIED: a denied task yields `avoid` guidance and a "not permitted"
     belief — never `prefer`/`achievable`.
  3. FAILED: a failed task yields `avoid` guidance and an honest failure
     belief — never `prefer`/`achievable`.
  4. UNVERIFIED: a succeeded step with no verification policy
     (`verification.unverifiable` non-empty) must NOT yield `prefer`
     guidance or an "is achievable" belief. Executed ≠ achieved
     (ADR-060 D9).

Each test runs the REAL engine (no mocks for the outcome path) and then
checks the knowledge layer (episode → reflection → guidance → beliefs).
A future change that reintroduces false-success fails here.

See docs/central-integration-validation-report.md §6.
"""

from __future__ import annotations

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import build_guidance_for_episode
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    RelativePathBoundary, ResourcePolicy)
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy)
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


def _engine(db_path, sandbox, policy=None):
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    memory = SQLiteMemoryStore(db_path)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=policy or ResourcePolicy(boundaries={FS: RelativePathBoundary()}),
        memory=memory, reflector=DeterministicReflector(),
    )
    return engine, storage, memory, registry


def _knowledge_chain(episode, reflection):
    """Episode → guidance → beliefs (the future-decision path)."""
    guidance = build_guidance_for_episode(episode, reflection)
    beliefs = DeterministicBeliefDeriver().derive(
        [episode], [reflection] if reflection else [],
        [guidance] if guidance else [])
    return guidance, beliefs


def _assert_no_success_knowledge(episode, reflection, guidance, beliefs, label):
    """No prefer guidance, no 'achievable' belief, no success reflection."""
    assert guidance is None or guidance.category != "prefer", (
        f"{label}: skipped/denied/failed/unverified work yielded prefer guidance")
    for belief in beliefs:
        assert "is achievable" not in belief.statement, (
            f"{label}: false-success belief retained: {belief.statement!r}")
    if reflection is not None:
        assert "All planned steps succeeded" not in reflection.why, (
            f"{label}: reflection falsely claims all steps succeeded")
        assert "is achievable" not in reflection.lesson, (
            f"{label}: reflection falsely claims goal is achievable")


# --------------------------------------------------------------------------- #
# 1. SKIPPED — terminal task is allowed; success knowledge is not.
# --------------------------------------------------------------------------- #


def test_skipped_work_cannot_become_success_knowledge(tmp_path, sandbox):
    engine, storage, memory, _registry = _engine(tmp_path / "skip.db", sandbox)
    goal = engine.submit_goal("skipped knowledge test")
    task = engine.create_task(goal)
    step = PlanStep(index=0, intent="read", capability="filesystem.read",
                    action="read", scope="filesystem:read",
                    params={"path": "README.md"},
                    verification=VerificationPolicy("non_empty"))
    step.status = StepStatus.SKIPPED
    step.skipped_reason = "no safe alternative per memory guidance"
    task.steps = [step]
    storage.save_task(task)
    result = engine.run_task(task.id)
    # Round 2.2: the task reaches a terminal state, but it is FAILED - required
    # work never executed. (Before the fix this asserted COMPLETED, which was
    # the first link of the false-success chain.)
    assert result.status == TaskStatus.FAILED
    assert all(s.status == StepStatus.SKIPPED for s in result.steps)
    # But the knowledge layer must NOT learn success from it.
    episode = memory.get_episode_by_task(task.id)
    assert episode is not None
    assert episode.verification["passed"] == []  # nothing succeeded
    reflection = memory.get_reflection(episode.reflection_id) if episode.reflection_id else None
    guidance, beliefs = _knowledge_chain(episode, reflection)
    _assert_no_success_knowledge(episode, reflection, guidance, beliefs, "SKIPPED")
    storage.close()
    memory.close()


def test_partially_skipped_does_not_claim_full_success(tmp_path, sandbox):
    """A task with 1 skipped + 1 succeeded step must not claim ALL succeeded."""
    engine, storage, memory, _registry = _engine(tmp_path / "partial.db", sandbox)
    goal = engine.submit_goal("partial skip test")
    task = engine.create_task(goal)
    skipped = PlanStep(index=0, intent="read", capability="filesystem.read",
                       action="read", scope="filesystem:read",
                       params={"path": "README.md"},
                       verification=VerificationPolicy("non_empty"))
    skipped.status = StepStatus.SKIPPED
    skipped.skipped_reason = "test skip"
    succeeded = PlanStep(index=1, intent="list", capability="filesystem.read",
                         action="list", scope="filesystem:read",
                         params={"path": "."},
                         verification=VerificationPolicy("non_empty"))
    task.steps = [skipped, succeeded]
    storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.FAILED  # required step 0 never executed
    episode = memory.get_episode_by_task(task.id)
    assert episode is not None
    reflection = memory.get_reflection(episode.reflection_id) if episode.reflection_id else None
    assert reflection is not None
    # The reflection must acknowledge the skip, not claim all succeeded.
    assert "All planned steps succeeded" not in reflection.why
    assert episode.verification["skipped_required"] == [0]
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 2. DENIED — avoid, never prefer.
# --------------------------------------------------------------------------- #


def test_denied_work_cannot_become_success_knowledge(tmp_path, sandbox):
    # Empty allowed_scopes denies filesystem:read (fail closed).
    policy = ResourcePolicy(allowed_scopes=set(),
                            boundaries={FS: RelativePathBoundary()})
    engine, storage, memory, _registry = _engine(tmp_path / "deny.db", sandbox, policy)
    goal = engine.submit_goal("denied knowledge test")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                           action="read", scope="filesystem:read",
                           params={"path": "README.md"},
                           verification=VerificationPolicy("non_empty"))]
    storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.FAILED
    episode = memory.get_episode_by_task(task.id)
    assert episode is not None
    assert episode.outcome == "denied"
    reflection = memory.get_reflection(episode.reflection_id) if episode.reflection_id else None
    guidance, beliefs = _knowledge_chain(episode, reflection)
    _assert_no_success_knowledge(episode, reflection, guidance, beliefs, "DENIED")
    assert guidance is not None and guidance.category == "avoid"
    assert any("not permitted" in b.statement for b in beliefs)
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 3. FAILED — avoid, never prefer.
# --------------------------------------------------------------------------- #


def test_failed_work_cannot_become_success_knowledge(tmp_path, sandbox):
    engine, storage, memory, _registry = _engine(tmp_path / "fail.db", sandbox)
    goal = engine.submit_goal("failed knowledge test")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                           action="read", scope="filesystem:read",
                           params={"path": "nonexistent.txt"},
                           verification=VerificationPolicy("non_empty"))]
    storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.FAILED
    episode = memory.get_episode_by_task(task.id)
    assert episode is not None
    assert episode.outcome == "failed"
    reflection = memory.get_reflection(episode.reflection_id) if episode.reflection_id else None
    guidance, beliefs = _knowledge_chain(episode, reflection)
    _assert_no_success_knowledge(episode, reflection, guidance, beliefs, "FAILED")
    assert guidance is not None and guidance.category == "avoid"
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 4. UNVERIFIED — executed ≠ achieved (ADR-060 D9).
# --------------------------------------------------------------------------- #


def test_unverified_success_cannot_become_success_knowledge(sandbox):
    """A succeeded step with NO verification policy is recorded as
    `unverifiable` and must not yield prefer/achievable knowledge."""
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    task = Task(id="task_unverifiable", goal_id="goal_unverifiable",
                description="unverified knowledge test", status=TaskStatus.COMPLETED)
    step = PlanStep(index=0, intent="read", capability="filesystem.read",
                    action="read", scope="filesystem:read",
                    params={"path": "README.md"}, verification=None)
    step.status = StepStatus.SUCCEEDED
    task.steps = [step]
    episode = build_episode_from_task(task, [], registry=registry)
    # Round 2.2: "executed but unverified" is recorded as a FAILED episode,
    # not a completed one - the outcome itself must be honest, not just the
    # downstream knowledge layer.
    assert episode.outcome == "failed"
    assert episode.verification["outcome"] == "unverifiable"
    assert episode.verification["unverifiable"] == [0]  # flagged, not hidden
    reflection = DeterministicReflector().reflect(episode)
    guidance, beliefs = _knowledge_chain(episode, reflection)
    _assert_no_success_knowledge(episode, reflection, guidance, beliefs, "UNVERIFIED")


def test_verified_success_still_yields_prefer_guidance(tmp_path, sandbox):
    """Control: a genuinely verified success DOES yield prefer guidance.
    Guards against over-correction (fix must not disable learning)."""
    engine, storage, memory, _registry = _engine(tmp_path / "ok.db", sandbox)
    goal = engine.submit_goal("read README.md")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                           action="read", scope="filesystem:read",
                           params={"path": "README.md"},
                           verification=VerificationPolicy("non_empty"))]
    storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.COMPLETED
    assert result.steps[0].status == StepStatus.SUCCEEDED
    episode = memory.get_episode_by_task(task.id)
    assert episode is not None
    assert episode.outcome == "completed"
    assert episode.verification["unverifiable"] == []
    reflection = memory.get_reflection(episode.reflection_id) if episode.reflection_id else None
    guidance, beliefs = _knowledge_chain(episode, reflection)
    assert guidance is not None and guidance.category == "prefer"
    assert any("is achievable" in b.statement for b in beliefs)
    storage.close()
    memory.close()
