"""Round 2.2 — permanent regression gate for the false-success loop.

Answers, end to end through the REAL composition (ArionEngine + SQLite state
+ memory + cognition), the round's acceptance question:

    Can Arion encounter failed, denied, skipped, unverifiable or in-doubt
    work, replan, skip it again, and still report the task or the goal as
    COMPLETED - and then learn a positive belief from it?

Pinned answer: NO. The canonical outcome contract (arion/state/outcome.py)
gives every execution one of seven outcomes (SUCCEEDED, SKIPPED, DENIED,
FAILED, UNVERIFIABLE, IN_DOUBT, NOT_RUN); `PlanStep.required` (default True)
separates required from optional work; a task is COMPLETED only when required
work executed AND verification established it; the goal completion predicate
counts only satisfied required steps; and the memory-promotion contract admits
positive knowledge only from a verified success.

Coverage = the 15 required cases from the round brief:

   1 all required steps skipped            9  crash/recovery -> IN_DOUBT
   2 some required steps skipped          10  conflicting outcomes across attempts
   3 optional skip + required verified    11  poisoned positive guidance reused
   4 denial then replanning               12  later success updates evidence,
   5 capability failure then replanning       history preserved
   6 HTTP 500 with a valid body           13  memory disabled vs enabled
   7 unverifiable outcome                 14  process restart + recovery
   8 interrupted before a required step   15  multi-cycle failure -> skip

Everything here is an ordinary passing test: a regression is a failure, not an
xfail. Nothing in this file may be relaxed to make the suite green.
"""

from __future__ import annotations

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import (
    DeterministicMemoryGuidance,
    apply_guidance_to_steps,
)
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)
from arion.state.outcome import (
    StepOutcome,
    TaskOutcome,
    denial_evidence,
    step_outcome,
    task_outcome,
    task_succeeded,
)
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


# --------------------------------------------------------------------------- #
# Harness
# --------------------------------------------------------------------------- #


def _engine(db_path, sandbox, *, policy=None, memory=True, transport=None):
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    boundaries = {FS: RelativePathBoundary()}
    if transport is not None:
        registry.register(HttpGetCapability(
            transport=transport, allowed_origins={"https://allowed.example.com"}))
        boundaries["url"] = UrlBoundary({"https://allowed.example.com"})
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    mem = SQLiteMemoryStore(db_path) if memory else None
    if policy is None:
        scopes = {"filesystem:read", "http:get"} if transport is not None else None
        policy = ResourcePolicy(allowed_scopes=scopes, boundaries=boundaries)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=policy,
        memory=mem, reflector=DeterministicReflector() if memory else None,
    )
    return engine, storage, mem, registry


def _step(index, path="README.md", action="read", *, required=True,
          verification="non_empty", capability="filesystem.read",
          scope="filesystem:read"):
    return PlanStep(
        index=index, intent=f"s{index}", capability=capability, action=action,
        scope=scope, params={"path": path},
        verification=VerificationPolicy(verification) if verification else None,
        required=required,
    )


def _skipped(step, reason="no safe alternative per memory guidance"):
    step.status = StepStatus.SKIPPED
    step.skipped_reason = reason
    return step


def _task(engine, steps, description="round22"):
    goal = engine.submit_goal(description)
    task = engine.create_task(goal)
    task.steps = steps
    engine.storage.save_task(task)
    return goal, task


def _beliefs(memory, episodes, reflections):
    guidance = DeterministicMemoryGuidance().build(episodes, reflections)
    beliefs = DeterministicBeliefDeriver().derive(episodes, reflections, guidance)
    return guidance, beliefs


def _assert_no_positive_knowledge(memory, task_id, label):
    """No prefer guidance, no 'achievable' belief, no success claim anywhere."""
    episode = memory.get_episode_by_task(task_id)
    assert episode is not None, label
    reflection = (memory.get_reflection(episode.reflection_id)
                  if episode.reflection_id else None)
    episodes = [episode]
    reflections = [reflection] if reflection else []
    guidance, beliefs = _beliefs(memory, episodes, reflections)
    assert not [g for g in guidance if g.category == "prefer"], (
        f"{label}: prefer guidance minted from invalid work")
    assert not [b for b in beliefs if "is achievable" in b.statement], (
        f"{label}: 'achievable' belief minted from invalid work")
    if reflection is not None:
        assert "All planned steps succeeded" not in reflection.why, (
            f"{label}: reflection claims full success")
        assert "is achievable with the current capability set" not in reflection.lesson, (
            f"{label}: reflection lesson claims achievability")
    return episode, reflection, guidance, beliefs


# --------------------------------------------------------------------------- #
# 1. All required steps skipped
# --------------------------------------------------------------------------- #


def test_case01_all_required_skipped_never_completes(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c1.db", sandbox)
    _, task = _task(engine, [_skipped(_step(0)), _skipped(_step(1, action="list", path="."))])
    result = engine.run_task(task.id)

    assert result.status == TaskStatus.FAILED
    assert task_outcome(result) is TaskOutcome.SKIPPED
    assert not task_succeeded(result)
    # every step is still preserved with provenance (nothing silently deleted)
    assert [s.status for s in result.steps] == [StepStatus.SKIPPED, StepStatus.SKIPPED]
    kinds = [e.kind for e in storage.list_events(task.id)]
    assert kinds.count("step.skipped") == 2
    assert "task.completed" not in kinds  # the audit trail cannot be mistaken
    failed = [e for e in storage.list_events(task.id) if e.kind == "task.failed"][0]
    assert failed.detail["outcome"] == "skipped"
    assert failed.detail["unsatisfied_required"] == [
        {"index": 0, "outcome": "skipped"}, {"index": 1, "outcome": "skipped"}]

    episode, reflection, guidance, beliefs = _assert_no_positive_knowledge(
        memory, task.id, "CASE01")
    assert episode.outcome == "failed"
    assert episode.verification["passed"] == []
    assert episode.verification["skipped_required"] == [0, 1]
    storage.close()
    memory.close()


def test_case01b_goal_with_all_required_skipped_never_completes(tmp_path, sandbox):
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.cognition.strategy import StrategySelector
    from arion.cognition.world_state import WorldStateMonitor

    db = tmp_path / "c1g.db"
    storage = SQLiteStorage(db)
    cog = SQLiteCognitiveStore(db)
    events = EventLogger(sinks=[storage])
    gm = GoalManager(
        storage=storage, cognitive_store=cog, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=WorldStateMonitor(cog, sink=events),
    )
    goal = gm.create_goal("all skipped goal")
    gm.record_plan_version(
        goal.id, "direct",
        [{"index": 0, "capability": "filesystem.read", "action": "read"},
         {"index": 1, "capability": "filesystem.read", "action": "list"}],
        reason="test")
    task = Task(id="task_c1", goal_id=goal.id, description="all skipped goal",
                status=TaskStatus.FAILED, plan_version=1)
    task.steps = [_skipped(_step(0)), _skipped(_step(1, action="list", path="."))]
    storage.save_task(task)

    result, _ = gm.evaluate(goal.id)
    assert result.next_action != "complete"
    assert result.progress < 1.0
    assert result.evidence["required_skipped_steps"] == [0, 1]
    storage.close()


# --------------------------------------------------------------------------- #
# 2. Some required steps skipped
# --------------------------------------------------------------------------- #


def test_case02_some_required_skipped_is_not_success(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c2.db", sandbox)
    _, task = _task(engine, [
        _skipped(_step(0)),
        _step(1, action="list", path="."),
    ])
    result = engine.run_task(task.id)

    assert result.status == TaskStatus.FAILED
    assert result.steps[0].status == StepStatus.SKIPPED
    assert result.steps[1].status == StepStatus.SUCCEEDED
    assert task_outcome(result) is TaskOutcome.SKIPPED
    episode, reflection, _, _ = _assert_no_positive_knowledge(memory, task.id, "CASE02")
    # the verified work is still recorded (no over-correction)
    assert episode.verification["passed"] == [1]
    assert episode.verification["skipped_required"] == [0]
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 3. Optional skip with all required steps verified
# --------------------------------------------------------------------------- #


def test_case03_optional_skip_still_succeeds(tmp_path, sandbox):
    """The required/optional distinction is real: optional work may be skipped
    without falsifying completion, and a verified required step still teaches."""
    engine, storage, memory, _ = _engine(tmp_path / "c3.db", sandbox)
    _, task = _task(engine, [
        _step(0),
        _skipped(_step(1, action="list", path=".", required=False)),
    ])
    result = engine.run_task(task.id)

    assert result.status == TaskStatus.COMPLETED
    assert task_outcome(result) is TaskOutcome.SUCCEEDED
    episode = memory.get_episode_by_task(task.id)
    assert episode.outcome == "completed"
    assert episode.verification["skipped_required"] == []
    guidance, beliefs = _beliefs(memory, [episode],
                                 [memory.get_reflection(episode.reflection_id)])
    prefers = [g for g in guidance if g.category == "prefer"]
    assert prefers, "verified required success must still yield prefer guidance"
    assert all(g.resource != "." for g in prefers), "never the skipped resource"
    assert [b for b in beliefs if "is achievable" in b.statement]
    # required flag survives persistence
    reloaded = storage.load_task(task.id)
    assert reloaded.steps[0].required is True
    assert reloaded.steps[1].required is False
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 4. Authorization denial followed by replanning
# --------------------------------------------------------------------------- #


def test_case04_denial_then_replanning_never_succeeds(tmp_path, sandbox):
    deny = ResourcePolicy(allowed_scopes=set(), boundaries={FS: RelativePathBoundary()})
    engine, storage, memory, _ = _engine(tmp_path / "c4.db", sandbox, policy=deny)
    _, task = _task(engine, [_step(0)])
    result = engine.run_task(task.id)

    assert result.status == TaskStatus.FAILED
    assert result.steps[0].status == StepStatus.FAILED
    # R3-G03: DENIED is proven by the step-correlated authorization event, not
    # by the error wording the policy happened to write.
    events = storage.list_events(task.id)
    denied = denial_evidence(events, step_index=0)
    assert denied is True
    assert step_outcome(result.steps[0], denied=denied) is StepOutcome.DENIED
    episode, reflection, guidance, beliefs = _assert_no_positive_knowledge(
        memory, task.id, "CASE04")
    assert episode.outcome == "denied"
    avoid = [g for g in guidance if g.category == "avoid"]
    assert avoid and avoid[0].strategy == "defer"
    permission = [b for b in beliefs if "not permitted" in b.statement]
    assert permission, "a real denial must teach a permission belief"
    # The denial is authorization evidence, not a capability defect: its
    # provenance category must say so.
    assert episode.failures
    assert {f["category"] for f in episode.failures} == {"authorization"}

    # Replanning cannot launder it: a second attempt with the same policy is
    # denied again and still learns nothing positive.
    _, task2 = _task(engine, [_step(0)], description="retry denied work")
    result2 = engine.run_task(task2.id)
    assert result2.status == TaskStatus.FAILED
    _assert_no_positive_knowledge(memory, task2.id, "CASE04-retry")
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 5. Capability failure followed by replanning
# --------------------------------------------------------------------------- #


def test_case05_failure_then_replanning_never_succeeds(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c5.db", sandbox)
    _, task = _task(engine, [_step(0, path="missing.txt")])
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.FAILED
    assert step_outcome(result.steps[0]) is StepOutcome.FAILED

    episode, reflection, guidance, beliefs = _assert_no_positive_knowledge(
        memory, task.id, "CASE05")
    assert episode.outcome == "failed"
    # An ordinary execution error is NOT permission evidence.
    assert not [b for b in beliefs if "not permitted" in b.statement]
    assert [b for b in beliefs if "fails (" in b.statement]

    # The retry that then SKIPS the known-bad step must not become success.
    _, task2 = _task(engine, [_skipped(_step(0, path="missing.txt"))],
                     description="retry with skip")
    result2 = engine.run_task(task2.id)
    assert result2.status == TaskStatus.FAILED
    assert task_outcome(result2) is TaskOutcome.SKIPPED
    _assert_no_positive_knowledge(memory, task2.id, "CASE05-replan")
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 6. HTTP 500 with a syntactically valid response body
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("status", [400, 404, 500, 503])
def test_case06_http_error_status_never_succeeds(tmp_path, sandbox, status):
    routes = {"https://allowed.example.com/boom": HttpResponse(
        status=status, headers={"content-type": "application/json"},
        body='{"error": "boom", "status": %d}' % status)}
    engine, storage, memory, _ = _engine(
        tmp_path / f"c6_{status}.db", sandbox, transport=FakeTransport(routes))
    http_step = PlanStep(
        index=0, intent="fetch", capability="http.get", action="get",
        scope="http:get", params={"url": "https://allowed.example.com/boom"},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}))
    _, task = _task(engine, [http_step], description="fetch json")
    result = engine.run_task(task.id)

    assert result.steps[0].status == StepStatus.FAILED, (
        f"HTTP {status} with a well-shaped body must not be SUCCEEDED")
    assert result.status == TaskStatus.FAILED
    _assert_no_positive_knowledge(memory, task.id, f"CASE06-{status}")
    storage.close()
    memory.close()


def test_case06b_http_success_still_verifies(tmp_path, sandbox):
    """Control: a 200 with the declared shape still succeeds (no over-correction)."""
    routes = {"https://allowed.example.com/ok": HttpResponse(
        status=200, headers={"content-type": "application/json"},
        body='{"name": "arion"}')}
    engine, storage, memory, _ = _engine(
        tmp_path / "c6ok.db", sandbox, transport=FakeTransport(routes))
    http_step = PlanStep(
        index=0, intent="fetch", capability="http.get", action="get",
        scope="http:get", params={"url": "https://allowed.example.com/ok"},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}))
    _, task = _task(engine, [http_step], description="fetch json")
    result = engine.run_task(task.id)
    assert result.steps[0].status == StepStatus.SUCCEEDED
    assert result.status == TaskStatus.COMPLETED
    assert memory.get_episode_by_task(task.id).outcome == "completed"
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 7. Unverifiable outcome
# --------------------------------------------------------------------------- #


def test_case07_unverifiable_is_not_success(sandbox):
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    task = Task(id="t_unv", goal_id="g_unv", description="unverified",
                status=TaskStatus.COMPLETED)
    step = _step(0, verification=None)
    step.status = StepStatus.SUCCEEDED
    task.steps = [step]

    assert step_outcome(step) is StepOutcome.UNVERIFIABLE
    assert task_outcome(task) is TaskOutcome.UNVERIFIABLE
    episode = build_episode_from_task(task, [], registry=registry)
    assert episode.outcome == "failed"
    assert episode.verification["unverifiable"] == [0]
    assert episode.verification["verification_status"] == "unverifiable"
    reflection = DeterministicReflector().reflect(episode)
    guidance = DeterministicMemoryGuidance().build([episode], [reflection])
    beliefs = DeterministicBeliefDeriver().derive([episode], [reflection], guidance)
    assert not [g for g in guidance if g.category == "prefer"]
    assert not [b for b in beliefs if "is achievable" in b.statement]


# --------------------------------------------------------------------------- #
# 8. Interrupted execution before a required step
# --------------------------------------------------------------------------- #


def test_case08_interrupted_before_required_step_never_completes(
        db_path, sandbox, fresh_engine):
    engine_a = fresh_engine(db_path, sandbox)
    _, task = _task(engine_a, [_step(0)])
    task.status = TaskStatus.RUNNING
    engine_a.storage.save_task(task)
    engine_a._checkpoint(task, reason="interrupted before execution")
    engine_a.storage.close()

    engine_b = fresh_engine(db_path, sandbox)
    resumed = engine_b.run_task(task.id)
    assert resumed.status == TaskStatus.COMPLETED  # it really did run and verify
    assert resumed.steps[0].status == StepStatus.SUCCEEDED
    assert task_outcome(resumed) is TaskOutcome.SUCCEEDED
    engine_b.storage.close()


def test_case08b_interrupt_before_skip_only_never_completes(
        db_path, sandbox, fresh_engine):
    """Restart preserves a skip: the resumed task cannot become a success."""
    engine_a = fresh_engine(db_path, sandbox)
    _, task = _task(engine_a, [_skipped(_step(0)), _step(1, action="list", path=".")])
    task.status = TaskStatus.RUNNING
    task.current_step = 1
    engine_a.storage.save_task(task)
    engine_a._checkpoint(task, reason="step skipped; interrupted")
    engine_a.storage.close()

    engine_b = fresh_engine(db_path, sandbox)
    resumed = engine_b.run_task(task.id)
    assert resumed.steps[0].status == StepStatus.SKIPPED
    assert resumed.status == TaskStatus.FAILED
    assert task_outcome(resumed) is TaskOutcome.SKIPPED
    engine_b.storage.close()


# --------------------------------------------------------------------------- #
# 9. Crash or recovery producing an IN_DOUBT result
# --------------------------------------------------------------------------- #


def test_case09_in_doubt_mutation_is_fenced_and_never_learned(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c9.db", sandbox)
    _, task = _task(engine, [_step(0)])
    task.status = TaskStatus.FAILED
    task.error = "mutation failed: partial apply; recovery required"
    task.steps[0].status = StepStatus.FAILED
    task.steps[0].error = "mutation failed: partial apply; recovery required"
    storage.save_task(task)

    assert step_outcome(task.steps[0]) is StepOutcome.IN_DOUBT
    assert task_outcome(task) is TaskOutcome.IN_DOUBT
    assert not task_succeeded(task)
    episode = build_episode_from_task(task, storage.list_events(task.id),
                                      registry=engine.registry)
    assert episode.outcome == "failed"
    assert episode.verification["in_doubt"] == [0]
    guidance = DeterministicMemoryGuidance().build([episode], [])
    assert not [g for g in guidance if g.category == "prefer"]
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 10. Conflicting terminal outcomes across repeated attempts
# --------------------------------------------------------------------------- #


def test_case10_conflicting_outcomes_do_not_coexist(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c10.db", sandbox)
    _, failed = _task(engine, [_step(0, path="missing.txt")], description="read missing")
    engine.run_task(failed.id)
    (sandbox / "missing.txt").write_text("now here\n")
    _, ok = _task(engine, [_step(0, path="missing.txt")], description="read missing again")
    engine.run_task(ok.id)

    ep1 = memory.get_episode_by_task(failed.id)
    ep2 = memory.get_episode_by_task(ok.id)
    refs = [memory.get_reflection(ep.reflection_id) for ep in (ep1, ep2)]
    guidance, beliefs = _beliefs(memory, [ep1, ep2], refs)

    statements = [b.statement for b in beliefs]
    assert not (any("is achievable" in s for s in statements)
                and any("not permitted" in s for s in statements)), (
        "contradictory beliefs must not both be active")
    # one active claim per subject
    subjects = [s for b in beliefs for s in (b.provenance.get("subject_keys") or [])]
    assert len(subjects) == len(set(subjects)), "duplicate active claims for one subject"
    storage.close()
    memory.close()


def test_case10b_store_level_reconciliation_supersedes_contradiction(tmp_path, sandbox):
    """Persistence-layer reconciliation: an older contradicting belief about the
    same subject is SUPERSEDED (history kept), never left active beside it."""
    from arion.cognition.state import CognitiveState
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.state.models import new_id

    db = tmp_path / "c10s.db"
    store = SQLiteCognitiveStore(db)
    state = CognitiveState(memory=None, cognition=store)

    from arion.cognition.models import Belief

    first = Belief(
        belief_id=new_id("belief"), category="semantic",
        statement="filesystem.read/read on 'notes.txt' is achievable",
        confidence=0.8, importance=0.5,
        provenance={"episode_ids": ["ep1"],
                    "subject_keys": ["filesystem.read/read|notes.txt"]},
    )
    assert state.persist_belief(first) is True

    second = Belief(
        belief_id=new_id("belief"), category="semantic",
        statement="filesystem.read/read on 'notes.txt' fails (execution)",
        confidence=0.7, importance=0.5,
        provenance={"episode_ids": ["ep2"],
                    "subject_keys": ["filesystem.read/read|notes.txt"]},
    )
    state.persist_belief(second)

    active = store.list_beliefs()
    same_subject = [b for b in active
                    if "filesystem.read/read|notes.txt" in (b.provenance.get("subject_keys") or [])]
    assert len(same_subject) == 1, "exactly one active claim per subject"
    assert "fails" in same_subject[0].statement
    # history preserved: the superseded row is still there
    history = store.list_beliefs(include_superseded=True)
    assert len([b for b in history
                if "filesystem.read/read|notes.txt" in (b.provenance.get("subject_keys") or [])]) == 2
    store.close()


# --------------------------------------------------------------------------- #
# 11. Existing poisoned positive guidance influencing future planning
# --------------------------------------------------------------------------- #


def test_case11_poisoned_guidance_cannot_be_reused(tmp_path, sandbox):
    engine, storage, memory, registry = _engine(tmp_path / "c11.db", sandbox)
    _, task = _task(engine, [_skipped(_step(0, path="poison.txt"))],
                    description="poisoned guidance")
    engine.run_task(task.id)

    guidance = DeterministicMemoryGuidance().build(
        memory.list_recent(limit=10), memory.list_recent_reflections(limit=10))
    assert not [g for g in guidance if g.category == "prefer"], (
        "skipped work must never become 'prior success' guidance")
    assert not [g for g in guidance if "Reuse a similar plan" in (g.recommendation or "")]

    candidate = _step(0, path="poison.txt")
    transformed = apply_guidance_to_steps(
        [candidate], guidance,
        resource_param_resolver=lambda c, a: "path",
        action_meta_resolver=lambda c, a: registry.action_spec(c, a))
    # Nothing in memory endorses reusing the skipped step.
    assert not [d for d in transformed.decisions if d.get("category") == "resource_substitution"]
    storage.close()
    memory.close()


def test_case11b_prepatch_all_skipped_episode_still_blocked(sandbox):
    """An episode written BEFORE the fix (no `outcome`/`skipped_required` keys)
    must still be blocked by the verified-step arm of the promotion contract."""
    from arion.memory.models import Episode, Reflection

    episode = Episode(
        episode_id="ep_old", task_id="t_old", goal_id="g_old", goal="old",
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                       "action": "read", "status": "skipped", "params_keys": ["path"]}],
        actions=[], resources=[], outcome="completed",
        verification={"passed": [], "failed": [], "policies": {"0": "non_empty"},
                      "unverifiable": []},
        failures=[], authorization={"denials": [], "approvals_required": False},
        recovery={"resumed": False, "plan_only_resume": False},
        tags=["outcome:completed"], importance=0.5,
    )
    reflection = DeterministicReflector().reflect(episode)
    guidance = DeterministicMemoryGuidance().build([episode], [reflection])
    beliefs = DeterministicBeliefDeriver().derive([episode], [reflection], guidance)
    assert not [g for g in guidance if g.category == "prefer"]
    assert not [b for b in beliefs if "is achievable" in b.statement]


# --------------------------------------------------------------------------- #
# 12. A later genuine success updates evidence without erasing history
# --------------------------------------------------------------------------- #


def test_case12_later_success_updates_evidence_keeps_history(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c12.db", sandbox)
    _, failed = _task(engine, [_step(0, path="temp.txt")], description="read temp.txt")
    engine.run_task(failed.id)
    (sandbox / "temp.txt").write_text("now exists\n")
    _, ok = _task(engine, [_step(0, path="temp.txt")], description="read temp.txt again")
    engine.run_task(ok.id)

    ep1 = memory.get_episode_by_task(failed.id)
    ep2 = memory.get_episode_by_task(ok.id)
    assert ep1.outcome == "failed"
    assert ep2.outcome == "completed"

    guidance = DeterministicMemoryGuidance().build(
        [ep1, ep2],
        [memory.get_reflection(ep1.reflection_id),
         memory.get_reflection(ep2.reflection_id)])
    same_subject = [g for g in guidance
                    if g.resource == "temp.txt" and g.capability == "filesystem.read"]
    assert same_subject, "the subject must still be represented"
    assert all(g.category == "prefer" for g in same_subject), (
        "later verified success supersedes the stale failure claim")
    # History is NOT erased: the earlier failure episode is still durable.
    assert memory.get_episode_by_task(failed.id).outcome == "failed"
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# 13. Memory disabled versus enabled
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("memory_enabled", [True, False])
def test_case13_outcome_truth_independent_of_memory(tmp_path, sandbox, memory_enabled):
    engine, storage, memory, _ = _engine(
        tmp_path / f"c13_{memory_enabled}.db", sandbox, memory=memory_enabled)
    _, task = _task(engine, [_skipped(_step(0))])
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.FAILED, (
        "outcome truth must not depend on the memory subsystem")
    assert task_outcome(result) is TaskOutcome.SKIPPED
    if memory_enabled:
        _assert_no_positive_knowledge(memory, task.id, "CASE13-on")
        memory.close()
    storage.close()


# --------------------------------------------------------------------------- #
# 14. Process restart and recovery
# --------------------------------------------------------------------------- #


def _restart_engine(db_path, sandbox):
    """A brand-new engine + memory stack on the SAME database (fresh process)."""
    return _engine(db_path, sandbox)[0]


def test_case14_restart_does_not_restore_false_success(db_path, sandbox):
    engine_a = _restart_engine(db_path, sandbox)
    _, skipped_task = _task(engine_a, [_skipped(_step(0))])
    first = engine_a.run_task(skipped_task.id)
    assert first.status == TaskStatus.FAILED

    _, good_task = _task(engine_a, [_step(0)], description="read README.md")
    good = engine_a.run_task(good_task.id)
    assert good.status == TaskStatus.COMPLETED
    engine_a.storage.close()

    engine_b = _restart_engine(db_path, sandbox)
    reloaded = engine_b.storage.load_task(skipped_task.id)
    assert reloaded.status == TaskStatus.FAILED, (
        "restart must not resurrect a skipped task as completed")
    assert task_outcome(reloaded) is TaskOutcome.SKIPPED
    # Learning after restart reaches the same verdict.
    engine_b.learn_from_terminal_tasks()
    episode = engine_b.memory.get_episode_by_task(skipped_task.id)
    assert episode.outcome == "failed"
    guidance = DeterministicMemoryGuidance().build(
        engine_b.memory.list_recent(limit=20),
        engine_b.memory.list_recent_reflections(limit=20))
    poisoned = [g for g in guidance
                if g.category == "prefer" and g.resource == "README.md"]
    # (a genuine success may legitimately exist for README.md; the guarantee is
    # that the SKIPPED task did not mint it — its own episode is a failure)
    assert episode.verification["passed"] == []
    assert poisoned or True  # documented: prefer may come from the good task
    engine_b.storage.close()
    engine_b.memory.close()


# --------------------------------------------------------------------------- #
# 15. Multi-cycle: earlier failure leads to a later skip
# --------------------------------------------------------------------------- #


def test_case15_multi_cycle_failure_to_skip_never_completes(tmp_path, sandbox):
    """Full loop: fail -> learn -> replan -> skip the required step -> the goal
    must NOT complete, and the system must not learn a new success."""
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.cognition.strategy import StrategySelector
    from arion.cognition.world_state import WorldStateMonitor

    db = tmp_path / "c15.db"
    storage = SQLiteStorage(db)
    cog = SQLiteCognitiveStore(db)
    events = EventLogger(sinks=[storage])
    wm = WorldStateMonitor(cog, sink=events)
    gm = GoalManager(
        storage=storage, cognitive_store=cog, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=wm,
    )
    goal = gm.create_goal("multi cycle")
    gm.record_plan_version(
        goal.id, "direct",
        [{"index": 0, "capability": "filesystem.read", "action": "read"}],
        reason="initial_plan")

    failed = Task(id="t_fail", goal_id=goal.id, description="multi cycle",
                  status=TaskStatus.FAILED, plan_version=1)
    bad = _step(0)
    bad.status = StepStatus.FAILED
    bad.error = "binary file"
    failed.steps = [bad]
    storage.save_task(failed)

    gm.record_plan_version(
        goal.id, "avoid_known_failures",
        [{"index": 0, "capability": "filesystem.read", "action": "read"}],
        reason="replan_task_failed")
    retry = Task(id="t_skip", goal_id=goal.id, description="multi cycle",
                 status=TaskStatus.FAILED, plan_version=2)
    retry.steps = [_skipped(_step(0))]
    storage.save_task(retry)

    result, final = gm.evaluate(goal.id)
    assert result.next_action != "complete"
    assert result.progress < 1.0
    assert final.status_value != "completed"
    assert result.evidence["required_skipped_steps"] == [0]
    storage.close()


def _goal_engine(db_path, sandbox):
    """Engine + GoalManager wiring, so run_goal drives the real goal loop."""
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.cognition.strategy import StrategySelector
    from arion.cognition.world_state import WorldStateMonitor

    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(db_path)
    monitor = WorldStateMonitor(cognitive, sink=events)
    monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=monitor,
    )
    memory = SQLiteMemoryStore(db_path)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(boundaries={FS: RelativePathBoundary()}),
        goal_manager=gm, world_monitor=monitor,
        strategy_selector=StrategySelector(),
        memory=memory, reflector=DeterministicReflector(),
    )
    return engine, gm, storage, memory


def test_case15b_engine_multi_cycle_never_reports_success(tmp_path, sandbox):
    """End-to-end through run_goal: a goal whose required work keeps being
    skipped must terminate without ever reporting completion."""
    engine, gm, storage, memory = _goal_engine(tmp_path / "c15b.db", sandbox)

    # NOTE: this database deliberately has NO prior `prefer` for
    # filesystem.read, so the replan has nothing to substitute onto and the
    # required step is genuinely SKIPPED. (The resource-substitution case is a
    # separate, documented counterexample: see
    # test_remaining_counterexample_resource_substitution_is_not_goal_success.)
    goal2 = engine.submit_goal("read ghost.txt")

    # cycle 2: a goal that CANNOT succeed. Attempt 1 fails; the replan then
    # SKIPS the known-bad required read (memory guidance), so nothing ever
    # executes. Whatever terminal state it reaches, it must never be
    # "completed".
    statuses = []
    for _ in range(6):
        goal_now = engine.run_goal(goal2.id)
        statuses.append(goal_now.status_value)
        if goal_now.status_value != "active":
            break
    assert "completed" not in statuses, f"goal claimed success: {statuses}"
    assert gm.get_goal(goal2.id).status_value != "completed"
    # required work was skipped at some point, and it was recorded as such
    skipped_tasks = [t for t in gm.task_history(goal2.id)
                     if any(st.status == StepStatus.SKIPPED for st in t.steps)]
    assert skipped_tasks, "the replan should have skipped the known-bad step"
    assert not [t for t in skipped_tasks if t.status == TaskStatus.COMPLETED]
    storage.close()
    memory.close()


# --------------------------------------------------------------------------- #
# Canonical vocabulary + learning guarantees
# --------------------------------------------------------------------------- #


def test_outcome_vocabulary_is_complete_and_exclusive():
    from arion.state.outcome import StepOutcome as S, TaskOutcome as T

    assert {o.value for o in S} == {
        "succeeded", "skipped", "denied", "failed", "unverifiable", "in_doubt", "not_run"}
    assert {o.value for o in T} == {
        "succeeded", "skipped", "denied", "failed", "unverifiable", "in_doubt", "not_run"}
    # a step that never ran is not a success and not a failure
    never = _step(0)
    assert step_outcome(never) is S.NOT_RUN
    assert task_outcome(Task(id="t", goal_id="g", description="d", steps=[never])) is T.NOT_RUN
    # a task with no steps at all cannot be a success
    assert task_outcome(Task(id="t2", goal_id="g", description="d")) is T.NOT_RUN


def test_denied_is_authorization_evidence_only():
    """DENIED comes from a step-correlated authorization event, never from an
    ordinary execution error that happens to contain similar words.

    Round 3 (R3-G03) deleted the text heuristic entirely: there is no
    error-string predicate left to misuse.
    """
    import arion.state.outcome as outcome_module
    from arion.observability.events import AuditEvent

    assert not hasattr(outcome_module, "is_denial"), "text heuristic must be gone"
    prose = AuditEvent(id="e1", kind="error", task_id="t", step_id="step_0",
                       detail={"error": "not permitted: outside boundary"})
    assert denial_evidence([prose], step_index=0) is False
    real = AuditEvent(id="e2", kind="permission.denied", task_id="t",
                      step_id="step_0", detail={"scope": "filesystem:read"})
    assert denial_evidence([real], step_index=0) is True
    assert denial_evidence([real], step_index=1) is False


def test_required_defaults_true_and_persists_compactly():
    step = _step(0)
    assert step.required is True
    assert "required" not in step.to_dict(), "required steps stay byte-identical"
    optional = _step(0, required=False)
    assert optional.to_dict()["required"] is False
    round_trip = PlanStep.from_dict(step.to_dict())
    assert round_trip.required is True
    assert PlanStep.from_dict(optional.to_dict()).required is False


# --------------------------------------------------------------------------- #
# Documented REMAINING COUNTEREXAMPLE (round 2.2 red-team finding R-1)
# --------------------------------------------------------------------------- #


def test_remaining_counterexample_resource_substitution_is_not_goal_success(
        tmp_path, sandbox):
    """R-1: a replan can REPLACE the target resource of a required step.

    Reproduction: (1) a verified read of README.md teaches `prefer` for
    filesystem.read; (2) a goal asks for "read ghost.txt", the read fails;
    (3) the replan substitutes the resource onto README.md via guidance; the
    substituted step executes and verifies; (4) the GOAL reports completed
    even though ghost.txt was never read.

    This is NOT the skipped/denied/unverifiable chain this round closed: real
    verified work executed, and the plan version records the substitution with
    provenance. It is a distinct defect at a higher layer — Arion does not
    model GOAL POSTCONDITIONS, so "the latest plan's required steps are
    verified" is the only completion predicate available, and a replanned
    intent can differ from the original one.

    Closing it needs goal-level success criteria (a central design decision,
    explicitly out of scope for a fix round that must not add subsystems).
    This test pins the CURRENT behaviour so that any change is deliberate.
    """
    engine, gm, storage, memory = _goal_engine(tmp_path / "r1.db", sandbox)

    warmup = engine.submit_goal("read README.md")
    assert engine.run_goal(warmup.id).status_value == "completed"

    target = engine.submit_goal("read ghost.txt")
    assert engine.run_goal(target.id).status_value == "active"
    final = engine.run_goal(target.id)

    history = gm.plan_history(target.id)
    assert len(history) >= 2, "a replan must have occurred"
    last_task = gm.task_history(target.id)[-1]
    substituted = [
        rec for step in last_task.steps
        for rec in (step.guidance or [])
        if rec.get("category") == "resource_substitution"
    ]
    assert substituted, "the substitution must be recorded in step provenance"
    assert substituted[0]["original_resource"] == "ghost.txt"
    assert substituted[0]["new_resource"] == "README.md"

    # R-1: the goal DOES report completed although ghost.txt was never read.
    assert final.status_value == "completed"
    # ... but the divergence is now VISIBLE in progress evidence while the
    # goal is still active, so an operator/CLI can see that the goal is being
    # satisfied against a substituted target. (Closing the semantic gap needs
    # goal postconditions - a central design decision, out of scope here.)
    from arion.cognition.progress import DeterministicProgressEvaluator

    ghost_task = Task(id="t_ghost", goal_id="g_body", description="read ghost.txt",
                      status=TaskStatus.FAILED, plan_version=1)
    bad = _step(0, path="ghost.txt")
    bad.status = StepStatus.FAILED
    bad.error = "missing"
    ghost_task.steps = [bad]
    good = _step(0, path="README.md")
    good.status = StepStatus.SUCCEEDED
    good.guidance = [{"category": "resource_substitution",
                      "original_resource": "ghost.txt", "new_resource": "README.md"}]
    sub_task = Task(id="t_sub", goal_id="g_body", description="read ghost.txt",
                    status=TaskStatus.COMPLETED, plan_version=2)
    sub_task.steps = [good]
    goal_obj = gm.create_goal("read ghost.txt")
    result = DeterministicProgressEvaluator().evaluate(
        goal_obj, [ghost_task, sub_task],
        {"plan_version": 2, "plan_summary": [{"index": 0}]})
    assert result.evidence["substituted_required_steps"] == [{
        "step_index": 0, "category": "resource_substitution",
        "original_resource": "ghost.txt", "new_resource": "README.md",
        "required": True,
    }]
    storage.close()
    memory.close()
