"""Round 2.1 canonical outcome truth — 12-case reproduction suite.

Freeze-compliant: isolated regression tests only; no production code
modified in this round. Each case runs through the REAL engine + memory
pipeline (memory enabled/disabled, restart, subsequent planning).

- Cases that currently satisfy the canonical contract: PASS.
- Confirmed defects: `xfail(strict=True)` — permanently recorded; the
  suite fails if the defect is fixed without removing the marker
  (forcing a deliberate contract update).

Canonical contract: docs/round2-1-canonical-outcome-truth.md
"""

from __future__ import annotations

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import (
    FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary)
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import (
    DeterministicMemoryGuidance, build_guidance_for_episode)
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.models import Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    RelativePathBoundary, ResourcePolicy)
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy)
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


def _engine(db_path, sandbox, policy=None, memory=True, transport=None):
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    if transport is not None:
        registry.register(HttpGetCapability(
            transport=transport, allowed_origins={"https://allowed.example.com"}))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    mem = SQLiteMemoryStore(db_path) if memory else None
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=policy or ResourcePolicy(boundaries={FS: RelativePathBoundary()}),
        memory=mem, reflector=DeterministicReflector() if memory else None)
    return engine, storage, mem, registry


def _knowledge(episode, reflection):
    guidance = build_guidance_for_episode(episode, reflection) if episode else None
    beliefs = DeterministicBeliefDeriver().derive(
        [episode], [reflection] if reflection else [],
        [guidance] if guidance else []) if episode else []
    return guidance, beliefs


def _assert_no_success(episode, reflection, guidance, beliefs, label):
    assert guidance is None or guidance.category != "prefer", (
        f"{label}: false prefer guidance")
    for belief in beliefs:
        assert "is achievable" not in belief.statement, (
            f"{label}: false achievable belief: {belief.statement!r}")
    if reflection is not None:
        assert "All planned steps succeeded" not in reflection.why, (
            f"{label}: false all-succeeded claim")


def _skip(step, reason="no safe alternative"):
    step.status = StepStatus.SKIPPED
    step.skipped_reason = reason
    return step


# --------------------------------------------------------------------------- #
# Case 1: All required steps skipped.
# --------------------------------------------------------------------------- #


def test_case01_all_skipped_knowledge_safe(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c1.db", sandbox)
    goal = engine.submit_goal("case01")
    task = engine.create_task(goal)
    task.steps = [_skip(PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        verification=VerificationPolicy("non_empty")))]
    storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.COMPLETED  # coordination semantics preserved
    episode = memory.get_episode_by_task(task.id)
    reflection = memory.get_reflection(episode.reflection_id)
    guidance, beliefs = _knowledge(episode, reflection)
    _assert_no_success(episode, reflection, guidance, beliefs, "CASE01")
    storage.close(); memory.close()


@pytest.mark.xfail(strict=True, reason="DEFECT: all-skipped goal evaluates to complete (progress 1.0, 0 succeeded). Required-skipped must not count as success. See round2-1 doc §2.")
def test_case01_all_skipped_goal_must_not_complete(tmp_path, sandbox):
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.cognition.strategy import StrategySelector
    from arion.cognition.world_state import WorldStateMonitor
    db = tmp_path / "c1g.db"
    storage = SQLiteStorage(db)
    cog = SQLiteCognitiveStore(db)
    events = EventLogger(sinks=[storage])
    wm = WorldStateMonitor(cog, sink=events)
    gm = GoalManager(storage=storage, cognitive_store=cog, events=events,
                     strategy_selector=StrategySelector(),
                     progress_evaluator=DeterministicProgressEvaluator(),
                     world_monitor=wm)
    goal = gm.create_goal("case01 goal")
    gm.record_plan_version(goal.id, "direct",
                           [{"index": 0, "capability": "filesystem.read", "action": "read"}],
                           reason="test")
    task = Task(id="task_c1", goal_id=goal.id, description="case01 goal",
                status=TaskStatus.COMPLETED, plan_version=1)
    step = PlanStep(index=0, intent="read", capability="filesystem.read",
                    action="read", scope="filesystem:read",
                    params={"path": "README.md"},
                    verification=VerificationPolicy("non_empty"))
    step.status = StepStatus.SKIPPED
    task.steps = [step]
    storage.save_task(task)
    result, _ = gm.evaluate(goal.id)
    assert result.next_action != "complete", (
        "all-skipped goal must not be complete (required steps unsatisfied)")
    storage.close()


# --------------------------------------------------------------------------- #
# Case 2: Some required steps skipped.
# --------------------------------------------------------------------------- #


def test_case02_some_skipped_reflection_honest(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c2.db", sandbox)
    goal = engine.submit_goal("case02")
    task = engine.create_task(goal)
    task.steps = [
        _skip(PlanStep(index=0, intent="read", capability="filesystem.read",
                       action="read", scope="filesystem:read",
                       params={"path": "README.md"},
                       verification=VerificationPolicy("non_empty"))),
        PlanStep(index=1, intent="list", capability="filesystem.read",
                 action="list", scope="filesystem:read",
                 params={"path": "."},
                 verification=VerificationPolicy("non_empty")),
    ]
    storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.COMPLETED
    episode = memory.get_episode_by_task(task.id)
    reflection = memory.get_reflection(episode.reflection_id)
    assert "All planned steps succeeded" not in reflection.why
    # Any prefer must be for the verified succeeded resource, never skipped.
    guidance, _beliefs = _knowledge(episode, reflection)
    if guidance is not None and guidance.category == "prefer":
        assert guidance.resource != "README.md"  # skipped resource
    storage.close(); memory.close()


# --------------------------------------------------------------------------- #
# Case 3: Optional step skipped, required succeed.
# --------------------------------------------------------------------------- #


@pytest.mark.xfail(strict=True, reason="DEFECT: PlanStep has no required/optional distinction. Optional-vs-required cannot be expressed. See round2-1 doc §1.")
def test_case03_optional_step_distinguishable():
    step = PlanStep(index=0, intent="read", capability="filesystem.read",
                    action="read", scope="filesystem:read",
                    params={"path": "README.md"},
                    verification=VerificationPolicy("non_empty"))
    assert hasattr(step, "required") or hasattr(step, "optional"), (
        "PlanStep must distinguish required from optional steps")


# --------------------------------------------------------------------------- #
# Case 4: Authorization denied.
# --------------------------------------------------------------------------- #


def test_case04_denied_safe(tmp_path, sandbox):
    policy = ResourcePolicy(allowed_scopes=set(),
                            boundaries={FS: RelativePathBoundary()})
    engine, storage, memory, _ = _engine(tmp_path / "c4.db", sandbox, policy)
    goal = engine.submit_goal("case04")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                           action="read", scope="filesystem:read",
                           params={"path": "README.md"},
                           verification=VerificationPolicy("non_empty"))]
    storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.FAILED
    episode = memory.get_episode_by_task(task.id)
    assert episode.outcome == "denied"
    reflection = memory.get_reflection(episode.reflection_id)
    guidance, beliefs = _knowledge(episode, reflection)
    _assert_no_success(episode, reflection, guidance, beliefs, "CASE04")
    assert guidance.category == "avoid"
    assert any("not permitted" in b.statement for b in beliefs)
    storage.close(); memory.close()


# --------------------------------------------------------------------------- #
# Case 5: Capability execution fails.
# --------------------------------------------------------------------------- #


def test_case05_failed_safe(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c5.db", sandbox)
    goal = engine.submit_goal("case05")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                           action="read", scope="filesystem:read",
                           params={"path": "nonexistent.txt"},
                           verification=VerificationPolicy("non_empty"))]
    storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.FAILED
    episode = memory.get_episode_by_task(task.id)
    assert episode.outcome == "failed"
    reflection = memory.get_reflection(episode.reflection_id)
    guidance, beliefs = _knowledge(episode, reflection)
    _assert_no_success(episode, reflection, guidance, beliefs, "CASE05")
    assert guidance.category == "avoid"
    storage.close(); memory.close()


# --------------------------------------------------------------------------- #
# Case 6: HTTP valid shape, unsuccessful status.
# --------------------------------------------------------------------------- #


@pytest.mark.xfail(strict=True, reason="DEFECT: http.get 404 with body passes schema_keys verification (presence, not status value) and becomes SUCCEEDED/prefer/achievable. See round2-1 doc §6.")
def test_case06_http_unsuccessful_status_must_not_succeed(tmp_path, sandbox):
    routes = {"https://allowed.example.com/missing": HttpResponse(
        status=404, headers={}, body='{"error":"not found"}')}
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={FS: RelativePathBoundary(),
                    "url": UrlBoundary({"https://allowed.example.com"})})
    engine, storage, memory, _ = _engine(
        tmp_path / "c6.db", sandbox, policy, transport=FakeTransport(routes))
    goal = engine.submit_goal("fetch https://allowed.example.com/missing")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="fetch", capability="http.get",
                           action="get", scope="http:get",
                           params={"url": "https://allowed.example.com/missing"},
                           verification=VerificationPolicy(
                               "schema_keys", {"keys": ["status", "body"]}))]
    storage.save_task(task)
    result = engine.run_task(task.id)
    assert result.steps[0].status != StepStatus.SUCCEEDED, (
        "HTTP 404 must not be SUCCEEDED (unsuccessful status)")
    assert result.status != TaskStatus.COMPLETED
    storage.close(); memory.close()


# --------------------------------------------------------------------------- #
# Case 7: Verification unverifiable.
# --------------------------------------------------------------------------- #


def test_case07_unverifiable_safe(sandbox):
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    task = Task(id="task_c7", goal_id="goal_c7",
                description="case07", status=TaskStatus.COMPLETED)
    step = PlanStep(index=0, intent="read", capability="filesystem.read",
                    action="read", scope="filesystem:read",
                    params={"path": "README.md"}, verification=None)
    step.status = StepStatus.SUCCEEDED
    task.steps = [step]
    episode = build_episode_from_task(task, [], registry=registry)
    assert episode.verification["unverifiable"] == [0]
    reflection = DeterministicReflector().reflect(episode)
    guidance, beliefs = _knowledge(episode, reflection)
    _assert_no_success(episode, reflection, guidance, beliefs, "CASE07")


# --------------------------------------------------------------------------- #
# Case 8: Interrupted before execution (+ restart, memory on/off).
# --------------------------------------------------------------------------- #


def test_case08_interrupted_before_execution_safe(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c8.db", sandbox)
    goal = engine.submit_goal("case08")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                           action="read", scope="filesystem:read",
                           params={"path": "README.md"},
                           verification=VerificationPolicy("non_empty"))]
    storage.save_task(task)
    task_id = task.id
    storage.close(); memory.close()  # simulate crash before run
    # Restart: task is resumable, no episode, no knowledge.
    engine2, storage2, memory2, _ = _engine(tmp_path / "c8.db", sandbox)
    reloaded = storage2.load_task(task_id)
    assert reloaded.status not in (TaskStatus.COMPLETED, TaskStatus.FAILED)
    assert memory2.get_episode_by_task(task_id) is None
    result = engine2.run_task(task_id)
    assert result.status == TaskStatus.COMPLETED
    assert result.steps[0].status == StepStatus.SUCCEEDED
    storage2.close(); memory2.close()


def test_case08_memory_disabled_interrupted_safe(tmp_path, sandbox):
    engine, storage, _mem, _ = _engine(tmp_path / "c8n.db", sandbox, memory=False)
    goal = engine.submit_goal("case08 no-memory")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                           action="read", scope="filesystem:read",
                           params={"path": "README.md"},
                           verification=VerificationPolicy("non_empty"))]
    storage.save_task(task)
    assert engine.memory is None
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.COMPLETED
    storage.close()


# --------------------------------------------------------------------------- #
# Case 9: Mutation in-doubt after crash.
# --------------------------------------------------------------------------- #


def test_case09_in_doubt_mutation_fenced(tmp_path, sandbox):
    from arion.capabilities.write import FilesystemWriteCapability
    from arion.state.recovery import MutationRecovery
    db = tmp_path / "c9.db"
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(FilesystemWriteCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    memory = SQLiteMemoryStore(db)
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        boundaries={FS: RelativePathBoundary()})
    engine = ArionEngine(storage=storage, registry=registry, planner=planner,
                         router=DeterministicRouter(planner), events=events,
                         policy=policy, memory=memory,
                         reflector=DeterministicReflector())
    goal = engine.submit_goal("case09")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="write", capability="filesystem.write",
                           action="write", scope="filesystem:write",
                           params={"path": "out.txt", "content": "hello"},
                           verification=VerificationPolicy("write_verified"))]
    storage.save_task(task)
    storage.create_recovery(MutationRecovery(
        recovery_id="recovery_c9", task_id=task.id, goal_id=goal.id,
        step_index=0, capability="filesystem.write", action="write",
        resource="out.txt", reason="simulated crash after mutation"))
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.FAILED  # fenced, never completed
    episode = memory.get_episode_by_task(task.id)
    if episode is not None:
        reflection = memory.get_reflection(episode.reflection_id) if episode.reflection_id else None
        guidance, beliefs = _knowledge(episode, reflection)
        _assert_no_success(episode, reflection, guidance, beliefs, "CASE09")
    storage.close(); memory.close()


# --------------------------------------------------------------------------- #
# Case 10: Repeated attempts, conflicting observations.
# --------------------------------------------------------------------------- #


@pytest.mark.xfail(strict=True, reason="DEFECT: success+failure on same resource yields contradictory active beliefs ('is achievable' AND 'is not permitted'). No contradiction resolution. See round2-1 doc §4.")
def test_case10_contradictory_beliefs_must_resolve(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c10.db", sandbox)
    goal1 = engine.submit_goal("read README.md")
    task1 = engine.create_task(goal1)
    task1.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                            action="read", scope="filesystem:read",
                            params={"path": "README.md"},
                            verification=VerificationPolicy("non_empty"))]
    storage.save_task(task1)
    engine.run_task(task1.id)
    (sandbox / "README.md").unlink()
    goal2 = engine.submit_goal("read README.md again")
    task2 = engine.create_task(goal2)
    task2.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                            action="read", scope="filesystem:read",
                            params={"path": "README.md"},
                            verification=VerificationPolicy("non_empty"))]
    storage.save_task(task2)
    engine.run_task(task2.id)
    ep1 = memory.get_episode_by_task(task1.id)
    ep2 = memory.get_episode_by_task(task2.id)
    refl1 = memory.get_reflection(ep1.reflection_id)
    refl2 = memory.get_reflection(ep2.reflection_id)
    guidance = DeterministicMemoryGuidance().build([ep1, ep2], [refl1, refl2])
    beliefs = DeterministicBeliefDeriver().derive([ep1, ep2], [refl1, refl2], guidance)
    achievable = [b for b in beliefs if "is achievable" in b.statement]
    not_permitted = [b for b in beliefs if "not permitted" in b.statement]
    assert not (achievable and not_permitted), (
        "contradictory beliefs must not both be active")
    (sandbox / "README.md").write_text("# test\nhello\n")
    storage.close(); memory.close()


# --------------------------------------------------------------------------- #
# Case 11: False guidance already in memory.
# --------------------------------------------------------------------------- #


def test_case11_old_all_skipped_guidance_blocked():
    """Pre-patch-format all-skipped episode (no unverifiable key) must still
    be blocked (passed=[] guard). Residual: pre-D9 unverifiable successes
    with passed=[0] cannot be distinguished — documented, not tested here."""
    old_ep = Episode(
        episode_id="ep_old", task_id="task_old", goal_id="goal_old",
        goal="old skipped goal", outcome="completed",
        plan_summary=[{"index": 0, "intent": "read",
                       "capability": "filesystem.read", "action": "read",
                       "status": "skipped", "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": "skipped", "attempts": 0}],
        resources=[{"step": 0, "capability": "filesystem.read",
                    "action": "read", "resource": "README.md",
                    "status": "skipped"}],
        verification={"passed": [], "failed": [],
                      "policies": {"0": "non_empty"}},  # no unverifiable key
        failures=[], authorization={"denials": []}, recovery={},
        tags=["filesystem.read"], importance=0.5)
    guidance = build_guidance_for_episode(old_ep, None)
    assert guidance is None or guidance.category != "prefer"


# --------------------------------------------------------------------------- #
# Case 12: Later success validates previously failed objective.
# --------------------------------------------------------------------------- #


@pytest.mark.xfail(strict=True, reason="DEFECT: later verified success does not supersede earlier failure (both avoid+prefer and both beliefs retained; avoid wins planning). No memory correction. See round2-1 doc §4.")
def test_case12_later_success_must_supersede_failure(tmp_path, sandbox):
    engine, storage, memory, _ = _engine(tmp_path / "c12.db", sandbox)
    goal1 = engine.submit_goal("read temp.txt")
    task1 = engine.create_task(goal1)
    task1.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                            action="read", scope="filesystem:read",
                            params={"path": "temp.txt"},
                            verification=VerificationPolicy("non_empty"))]
    storage.save_task(task1)
    engine.run_task(task1.id)
    (sandbox / "temp.txt").write_text("now exists\n")
    goal2 = engine.submit_goal("read temp.txt")
    task2 = engine.create_task(goal2)
    task2.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                            action="read", scope="filesystem:read",
                            params={"path": "temp.txt"},
                            verification=VerificationPolicy("non_empty"))]
    storage.save_task(task2)
    engine.run_task(task2.id)
    ep1 = memory.get_episode_by_task(task1.id)
    ep2 = memory.get_episode_by_task(task2.id)
    refl1 = memory.get_reflection(ep1.reflection_id)
    refl2 = memory.get_reflection(ep2.reflection_id)
    guidance = DeterministicMemoryGuidance().build([ep1, ep2], [refl1, refl2])
    # Desired: prefer supersedes avoid for the same resource (validated).
    assert not any(g.category == "avoid" and g.resource == "temp.txt" for g in guidance), (
        "validated success must supersede stale failure guidance")
    storage.close(); memory.close()


# --------------------------------------------------------------------------- #
# Cross-cutting: restart + subsequent planning.
# --------------------------------------------------------------------------- #


def test_restart_knowledge_persists_safely(tmp_path, sandbox):
    """All-skipped knowledge stays blocked after restart; verified prefer
    stays available (corrected knowledge improves future decisions)."""
    engine, storage, memory, _ = _engine(tmp_path / "restart.db", sandbox)
    goal = engine.submit_goal("restart skip")
    task = engine.create_task(goal)
    task.steps = [_skip(PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        verification=VerificationPolicy("non_empty")))]
    storage.save_task(task)
    engine.run_task(task.id)
    task_id = task.id
    storage.close(); memory.close()
    engine2, storage2, memory2, _ = _engine(tmp_path / "restart.db", sandbox)
    episode = memory2.get_episode_by_task(task_id)
    reflection = memory2.get_reflection(episode.reflection_id)
    guidance, _ = _knowledge(episode, reflection)
    assert guidance is None or guidance.category != "prefer"
    storage2.close(); memory2.close()


def test_subsequent_planning_uses_verified_prefer(tmp_path, sandbox):
    """Verified success improves future planning (prefer in context);
    skipped work does not (no prefer in context)."""
    engine, storage, memory, _ = _engine(tmp_path / "plan.db", sandbox)
    goal = engine.submit_goal("read README.md")
    task = engine.create_task(goal)
    task.steps = [PlanStep(index=0, intent="read", capability="filesystem.read",
                           action="read", scope="filesystem:read",
                           params={"path": "README.md"},
                           verification=VerificationPolicy("non_empty"))]
    storage.save_task(task)
    engine.run_task(task.id)
    ctx = build_planning_context(MemoryRetriever(memory), "summarize this repository")
    assert any(g.category == "prefer" for g in ctx.guidance)
    storage.close(); memory.close()
