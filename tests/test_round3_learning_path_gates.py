"""Round 3 (Agent 3) - permanent regression gates for the learning path.

Each test below states an invariant the continuous-learning path must satisfy
and is marked ``xfail(strict=True)`` because Agent 3 reproduced a violation of
that invariant on the audited tree (see
``docs/research/agent3-round3-continuous-learning.md`` and
``docs/research/agent3-round3-evidence/bench_results.json``).

These are DESIRED-INVARIANT GATES, not product passes:

  * on the vulnerable tree they fail (``--runxfail`` shows the real failure);
  * when the owning agent repairs the defect they XPASS, and strict xfail turns
    that into a failure that says "remove the marker" - the gate can never rot
    into a silent pass.

Nothing here weakens a check, changes production behaviour, or merges anything.
Agent 3 owns no production learning code; the repairs belong to Agent 6.

Run:
    pytest tests/test_round3_learning_path_gates.py -ra
    pytest tests/test_round3_learning_path_gates.py --runxfail -ra   # show failures
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arion.cognition.deriver import DeterministicBeliefDeriver  # noqa: E402
from arion.cognition.models import Belief  # noqa: E402
from arion.cognition.state import CognitiveState  # noqa: E402
from arion.cognition.store import SQLiteCognitiveStore  # noqa: E402
from arion.cognition.strategy import StrategySelector  # noqa: E402
from arion.memory.guidance import (  # noqa: E402
    DeterministicMemoryGuidance,
    apply_guidance_to_steps,
    build_guidance_for_episode,
)
from arion.memory.models import Episode, Reflection  # noqa: E402
from arion.memory.retrieval import MemoryRetriever, build_planning_context  # noqa: E402
from arion.memory.store import SQLiteMemoryStore  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep,
    StepStatus,
    VerificationPolicy,
    new_id,
    utcnow,
)

GATE = "R3-L"


# --------------------------------------------------------------------------
# helpers (no production code is modified)
# --------------------------------------------------------------------------

def _episode(outcome: str, *, goal: str = "inspect this repository",
             created_at: str | None = None, resource: str = "README.md",
             capability: str = "filesystem.read", action: str = "read") -> Episode:
    ok = outcome == "completed"
    step_outcomes = ["0:succeeded" if ok else "0:failed"]
    achievement = "achieved" if ok else "not_achieved"
    return Episode(
        episode_id=new_id("ep"), task_id=new_id("task"), goal_id=new_id("goal"), goal=goal,
        plan_summary=[{"index": 0, "intent": "read file", "capability": capability,
                       "action": action, "status": "succeeded" if ok else "failed",
                       "params_keys": ["path"], "required": True}],
        actions=[{"capability": capability, "action": action,
                  "status": "succeeded" if ok else "failed", "attempts": 1}],
        resources=[{"step": 0, "capability": capability, "action": action,
                    "resource_kind": "filesystem:path", "resource": resource,
                    "resource_fingerprint": "fp", "resource_redacted": False,
                    "status": "succeeded" if ok else "failed"}],
        outcome=outcome,
        verification={"passed": [0] if ok else [], "failed": [] if ok else [0],
                      "policies": {"0": "non_empty"}, "unverifiable": [],
                      "outcomes": {"0": step_outcomes[0].split(":")[1]},
                      "achievement": achievement, "required_steps": [0],
                      "observation_digests": {}},
        failures=[] if ok else [{"step": 0, "capability": capability, "action": action,
                                 "error": "not a file", "category": "execution"}],
        authorization={"denials": [], "approvals_required": False},
        recovery={"resumed": False, "plan_only_resume": False},
        tags=[capability, f"outcome:{outcome}"],
        importance=0.5 if ok else 0.7,
        created_at=created_at or utcnow(), updated_at=created_at or utcnow(),
        achievement=achievement, step_outcomes=step_outcomes,
    )


def _reflection(ep: Episode, lesson: str = "lesson") -> Reflection:
    return Reflection(reflection_id=new_id("refl"), episode_id=ep.episode_id,
                      what_happened="x", what_worked="x", what_failed="x", why="x",
                      lesson=lesson, recommendation="y", confidence="medium", importance=0.5)


def _read_step(path: str = "README.md") -> PlanStep:
    return PlanStep(index=0, intent="read file", capability="filesystem.read", action="read",
                    scope="filesystem:read", params={"path": path},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))


def _fs_resolver(cap: str, act: str) -> str | None:
    return "path" if cap == "filesystem.read" and act in ("read", "list", "search") else None


def _derive(memory: SQLiteMemoryStore, state: CognitiveState, ep: Episode) -> None:
    ref = _reflection(ep)
    memory.record_reflection(ref)
    memory.link_reflection(ep.episode_id, ref.reflection_id)
    guidance = DeterministicMemoryGuidance().build([ep], [ref])
    for b in DeterministicBeliefDeriver().derive([ep], [ref], guidance):
        state.persist_belief(b)
    state.apply_corrections([ep])


def _sandbox(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "README.md").write_text("# Repo\n\nhello\n", encoding="utf-8")
    (root / "notes.txt").write_text("notes\n", encoding="utf-8")
    return root


def _engine(db: str, root: Path, planner=None):
    from arion.bootstrap import build_engine
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

    policy = ResourcePolicy(allowed_scopes={"filesystem:read"},
                            boundaries={"filesystem:path": RelativePathBoundary()})
    return build_engine(db, root, policy=policy, planner=planner)


# --------------------------------------------------------------------------
# gates
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason=f"{GATE}01 model planner substitutes a goal-named target "
                                       "(arion/intelligence/model_planner.py omits goal_description)")
def test_r3_l01_model_planner_never_substitutes_a_goal_named_target(tmp_path: Path):
    """A goal that explicitly names the avoided resource must be attempted, on EVERY planner."""
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.registry import CapabilityRegistry
    from arion.intelligence.model_planner import RealModelPlanner
    from arion.intelligence.plan_schema import PlanSchema

    db = str(tmp_path / "arion.db")
    memory = SQLiteMemoryStore(db)
    try:
        memory.record_episode(_episode("failed", goal="read README.md"))
        memory.record_episode(_episode("completed", goal="read README.md", resource="notes.txt"))
        ctx = build_planning_context(MemoryRetriever(memory), "read README.md")

        class Router:
            def plan_structured(self, goal, capabilities, context):
                return PlanSchema.from_dict({
                    "version": "1.0", "intent": "read the named file",
                    "steps": [{"intent": "read file", "capability": "filesystem.read",
                               "action": "read", "params": {"path": "README.md"},
                               "verification": {"policy": "schema_keys", "args": {"keys": ["content"]}}}],
                })

        reg = CapabilityRegistry()
        reg.register(FilesystemReadCapability(_sandbox(tmp_path)))
        steps = RealModelPlanner(Router()).plan("read README.md", "task_1", reg, context=ctx)
        assert steps[0].params["path"] == "README.md", (
            "the model-backed planner re-targeted explicitly requested work to "
            f"{steps[0].params['path']!r}; the Round 2.2 rule must hold on every planner"
        )
        assert steps[0].status == StepStatus.PENDING
    finally:
        memory.close()


@pytest.mark.xfail(strict=True, reason=f"{GATE}02 a model reflection may assert success on a "
                                       "non-achieving episode and reach the planner digest")
def test_r3_l02_model_reflection_cannot_assert_success_for_a_failed_episode(tmp_path: Path):
    from arion.memory.model_reflector import ModelReflector

    class Router:
        def generate(self, prompt, temperature=0):
            return json.dumps({
                "what_happened": "the read failed", "what_worked": "nothing",
                "what_failed": "the read failed", "why": "unknown",
                "lesson": "Goal 'inspect this repository' is achievable with the current capability set.",
                "recommendation": "reuse the plan", "confidence": "high", "importance": 0.9,
            })

    db = str(tmp_path / "arion.db")
    memory = SQLiteMemoryStore(db)
    try:
        ep = memory.record_episode(_episode("failed"))
        refl = ModelReflector(Router()).reflect(ep)
        memory.record_reflection(refl)
        memory.link_reflection(ep.episode_id, refl.reflection_id)
        ctx = build_planning_context(MemoryRetriever(memory), "inspect this repository")
        lessons = [r["lesson"] for r in ctx.digest()["reflections"]]
        assert not any("is achievable" in lesson for lesson in lessons), (
            "a success claim from a non-achieving episode is shown to the planner: "
            f"{lessons}"
        )
    finally:
        memory.close()


@pytest.mark.xfail(strict=True, reason=f"{GATE}03 catch-up learning is not wired to any startup path")
def test_r3_l03_terminal_task_without_episode_is_learned_after_restart(tmp_path: Path):
    """A crash between the durable terminal save and the episode write must not lose the experience."""
    from arion.state.models import Task, TaskStatus

    root = _sandbox(tmp_path)
    db = str(tmp_path / "arion.db")
    engine = _engine(db, root)
    try:
        step = _read_step("notes.txt")
        step.status = StepStatus.SUCCEEDED
        step.result = {"content": "notes"}
        step.outcome = "succeeded"
        task = Task(id=new_id("task"), goal_id=new_id("goal"), description="read notes.txt",
                    status=TaskStatus.COMPLETED, steps=[step], completed_at=utcnow())
        engine.storage.save_task(task)      # durable terminal row, no episode (crash window)
        assert engine.memory.get_episode_by_task(task.id) is None
    finally:
        engine.shutdown()

    restarted = _engine(db, root)           # a fresh process on the same database
    try:
        assert restarted.memory.get_episode_by_task(task.id) is not None, (
            "the terminal task was never learned: learn_from_terminal_tasks has no "
            "production caller, so the experience is lost after a crash in the "
            "save_task -> _record_memory window"
        )
    finally:
        restarted.shutdown()


@pytest.mark.xfail(strict=True, reason=f"{GATE}04 retrieval candidate pool is the newest 50 episodes")
def test_r3_l04_validated_episode_survives_history_growth(tmp_path: Path):
    db = str(tmp_path / "arion.db")
    memory = SQLiteMemoryStore(db)
    try:
        old = memory.record_episode(_episode("completed", created_at="2026-01-01T00:00:00+00:00"))
        for i in range(60):
            memory.record_episode(_episode(
                "completed", goal=f"unrelated goal {i} alpha beta",
                capability="http.get", action="get", resource=f"https://example.invalid/{i}"))
        got = [e.episode_id for e in MemoryRetriever(memory).retrieve("inspect this repository", top_k=5)]
        assert old.episode_id in got, (
            "the validated episode for this exact goal fell out of the candidate pool "
            "(newest-50 window); validated knowledge is lost as history grows"
        )
    finally:
        memory.close()


@pytest.mark.xfail(strict=True, reason=f"{GATE}05 planning reads only the newest 100 active beliefs")
def test_r3_l05_active_belief_survives_belief_growth(tmp_path: Path):
    db = str(tmp_path / "arion.db")
    cognition = SQLiteCognitiveStore(db)
    try:
        first = Belief(belief_id=new_id("belief"), category="semantic",
                       statement="filesystem.read on 'README.md' is achievable",
                       confidence=0.9, importance=0.9,
                       provenance={"episode_ids": [], "reflection_ids": [], "guidance_ids": []},
                       source="deterministic", created_at="2026-01-01T00:00:00+00:00")
        cognition.persist_belief(first)
        for i in range(120):
            cognition.persist_belief(Belief(
                belief_id=new_id("belief"), category="semantic",
                statement=f"filler/cap{i} on 'r{i}' is achievable", confidence=0.5, importance=0.5,
                provenance={"episode_ids": [], "reflection_ids": [], "guidance_ids": []},
                source="deterministic"))
        visible = [b.statement for b in cognition.list_beliefs(limit=100)]
        assert first.statement in visible, (
            "an ACTIVE validated belief is invisible to planning once 100 newer "
            "active beliefs exist"
        )
    finally:
        cognition.close()


@pytest.mark.xfail(strict=True, reason=f"{GATE}06 strategy-outcome window is ordered by goal_id, not recency")
def test_r3_l06_preference_layer_uses_the_most_recent_outcomes(tmp_path: Path):
    db = str(tmp_path / "arion.db")
    cognition = SQLiteCognitiveStore(db)
    try:
        for i in range(25):
            cognition.record_strategy_outcome(f"a{i:03d}", "inspect this repository", "direct", 1, "failed")
        for i in range(5):
            cognition.record_strategy_outcome(f"z{i:03d}", "inspect this repository",
                                              "capability_verified", 1, "succeeded")
        rows = cognition.list_strategy_outcomes(limit=50)
        selected = StrategySelector().select("inspect this repository", [], {}, [], outcome_history=rows)
        assert selected.name == "capability_verified", (
            f"selected {selected.name!r}: the 5 newest successes are outside the "
            "20-row evidence window (rows are ordered by goal_id, not by time)"
        )
    finally:
        cognition.close()


@pytest.mark.xfail(strict=True, reason=f"{GATE}07 a stale correction permanently blocks a later verified success")
def test_r3_l07_later_success_reestablishes_a_corrected_belief(tmp_path: Path):
    from arion.orchestration.engine import ArionEngine

    db = str(tmp_path / "arion.db")
    memory = SQLiteMemoryStore(db)
    cognition = SQLiteCognitiveStore(db)
    state = CognitiveState(memory, cognition, DeterministicBeliefDeriver())
    try:
        good = memory.record_episode(_episode("completed", goal="read README.md",
                                              created_at="2026-01-01T00:00:00+00:00"))
        _derive(memory, state, good)
        bad = memory.record_episode(_episode("failed", goal="read README.md",
                                             created_at="2026-01-02T00:00:00+00:00"))
        state.apply_corrections([bad])
        later = memory.record_episode(_episode("completed", goal="read README.md",
                                               created_at="2026-01-03T00:00:00+00:00"))
        _derive(memory, state, later)

        class Receiver:
            pass
        r = Receiver()
        r.memory = memory
        kept = ArionEngine._promotable_beliefs(r, cognition.list_beliefs(limit=100))
        assert any("is achievable" in b.statement and "not " not in b.statement for b in kept), (
            "the later ACHIEVED episode re-created the positive belief, but the stale "
            "'failed in the latest attempt' correction still screens it out of planning; "
            f"kept={[b.statement for b in kept]}"
        )
    finally:
        memory.close()
        cognition.close()


@pytest.mark.xfail(strict=True, reason=f"{GATE}08 an older failure outweighs a newer verified success "
                                       "(guidance level)")
def test_r3_l08_newer_success_cancels_an_older_avoid(tmp_path: Path):
    db = str(tmp_path / "arion.db")
    memory = SQLiteMemoryStore(db)
    try:
        memory.record_episode(_episode("failed", created_at="2026-01-01T00:00:00+00:00"))
        memory.record_episode(_episode("completed", created_at="2026-01-02T00:00:00+00:00"))
        ctx = build_planning_context(MemoryRetriever(memory), "inspect this repository")
        t = apply_guidance_to_steps([_read_step("README.md")], ctx.guidance,
                                    resource_param_resolver=_fs_resolver,
                                    goal_description="inspect this repository")
        assert t.transformed[0].status != StepStatus.SKIPPED, (
            "the step was SKIPPED although a NEWER episode verified the same target; "
            f"guidance={[(g.category, g.resource) for g in ctx.guidance]}"
        )
    finally:
        memory.close()


class _SingleReadPlanner:
    """Test double: one planner-chosen read of a file the goal does NOT name."""

    def __init__(self) -> None:
        self.last_transformation = None
        self.last_source = "deterministic"

    def plan(self, goal_description, task_id, registry, context=None):
        steps = [_read_step("README.md")]
        self.last_transformation = None
        if context is not None and getattr(context, "guidance", None):
            t = apply_guidance_to_steps(steps, context.guidance,
                                        resource_param_resolver=_fs_resolver,
                                        goal_description=goal_description)
            self.last_transformation = t
            steps = t.transformed
        return steps

    def required_capabilities(self, goal_description):
        return {"filesystem.read"}


@pytest.mark.xfail(strict=True, reason=f"{GATE}09 an older failure permanently disables a planner-chosen "
                                       "target (end to end)")
def test_r3_l09_end_to_end_target_recovers_after_transient_failure(tmp_path: Path):
    root = _sandbox(tmp_path)
    db = str(tmp_path / "arion.db")
    engine = _engine(db, root, planner=_SingleReadPlanner())
    try:
        first = engine.execute_goal("summarize this repository")
        assert first.status.value == "completed"
        target = root / "README.md"
        backup = target.read_text(encoding="utf-8")
        target.unlink()                                   # transient failure
        second = engine.execute_goal("summarize this repository")
        assert second.status.value == "failed"
        target.write_text(backup, encoding="utf-8")      # the world recovers
        third = engine.execute_goal("summarize this repository")
        assert third.status.value == "completed", (
            f"third run failed ({third.error!r}) although the file is back and a "
            "NEWER episode verified it: the older avoid still skips the step"
        )
        assert any(s.action == "read" and s.params.get("path") == "README.md"
                   and s.status == StepStatus.SUCCEEDED for s in third.steps), (
            "the restored file was never read again"
        )
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason=f"{GATE}10 action substitution can report success without doing "
                                       "the requested work")
def test_r3_l10_substituted_action_must_not_report_success_for_an_unmet_intent(tmp_path: Path):
    root = _sandbox(tmp_path)
    db = str(tmp_path / "arion.db")
    engine = _engine(db, root)
    try:
        engine.execute_goal("summarize this repository")
        target = root / "README.md"
        backup = target.read_text(encoding="utf-8")
        target.unlink()
        engine.execute_goal("summarize this repository")
        target.write_text(backup, encoding="utf-8")
        third = engine.execute_goal("summarize this repository")
        read_done = any(s.action == "read" and s.params.get("path") == "README.md"
                        and s.status == StepStatus.SUCCEEDED for s in third.steps)
        assert not (third.status.value == "completed" and not read_done), (
            "the task reports COMPLETED although its 'read key files' step was "
            "replaced by 'list .': "
            f"{[(s.intent, s.action, s.status.value) for s in third.steps]}"
        )
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason=f"{GATE}11 episodes do not record the guidance that shaped the plan")
def test_r3_l11_episode_records_guidance_provenance(tmp_path: Path):
    from arion.memory.lifecycle import build_episode_from_task
    from arion.state.models import Task, TaskStatus

    step = _read_step("notes.txt")
    step.status = StepStatus.SUCCEEDED
    step.result = {"content": "notes"}
    step.outcome = "succeeded"
    step.guidance = [{"category": "resource_substitution", "guidance_id": "guide_1",
                      "episode_id": "ep_old", "original_resource": "README.md",
                      "new_resource": "notes.txt"}]
    task = Task(id=new_id("task"), goal_id=new_id("goal"), description="inspect this repository",
                status=TaskStatus.COMPLETED, steps=[step], completed_at=utcnow())
    ep = build_episode_from_task(task, [], registry=None)
    assert "guide_1" in json.dumps(ep.to_dict()), (
        "the episode lost the guidance provenance of its steps, so the system cannot "
        "tell whether a memory-driven decision helped or hurt"
    )


@pytest.mark.xfail(strict=True, reason=f"{GATE}12 the fallback strategy-selection path skips the promotion screen")
def test_r3_l12_every_strategy_selection_path_screens_beliefs(tmp_path: Path):
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.registry import CapabilityRegistry
    from arion.intelligence.planner import DeterministicPlanner
    from arion.intelligence.router import DeterministicRouter
    from arion.observability.events import EventLogger
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.world_state import WorldStateMonitor
    from arion.orchestration.engine import ArionEngine
    from arion.state.store import SQLiteStorage

    root = _sandbox(tmp_path)
    db = str(tmp_path / "arion.db")
    storage = SQLiteStorage(db)
    cognition = SQLiteCognitiveStore(db)
    try:
        # a forged achievability belief with no achieving source episode
        cognition.persist_belief(Belief(
            belief_id=new_id("belief"), category="semantic",
            statement="filesystem.read/read on 'README.md' is achievable", confidence=0.99,
            importance=0.9, provenance={"episode_ids": ["ep_missing"], "reflection_ids": [],
                                        "guidance_ids": []}, source="deterministic"))
        reg = CapabilityRegistry()
        reg.register(FilesystemReadCapability(root))
        planner = DeterministicPlanner()
        engine = ArionEngine(
            storage=storage, registry=reg, planner=planner,
            router=DeterministicRouter(planner), events=EventLogger(sinks=[storage]),
            policy=ResourcePolicy(allowed_scopes={"filesystem:read"},
                                  boundaries={"filesystem:path": RelativePathBoundary()}),
            memory=None,                       # context is None -> fallback selection path
            cognition=CognitiveState(None, cognition, DeterministicBeliefDeriver()),
            belief_deriver=DeterministicBeliefDeriver(),
            strategy_selector=StrategySelector(),
            goal_manager=GoalManager(
                storage=storage, cognitive_store=cognition, events=EventLogger(sinks=[storage]),
                strategy_selector=StrategySelector(),
                progress_evaluator=DeterministicProgressEvaluator(),
                world_monitor=WorldStateMonitor(cognition, sink=EventLogger(sinks=[storage])),
            ),
        )
        # the goal shares a token with the statement, so the selector's cheap
        # token-overlap rule treats the forged belief as "about this goal"
        goal = engine.submit_goal("read 'README.md'")
        task = engine.create_task(goal)
        engine.run_task(task.id)            # planning happens here
        plans = engine.goal_manager.plan_history(goal.id)
        strategy = plans[-1]["strategy"] if plans else None
        assert strategy != "capability_verified", (
            "an unscreened forged achievability belief selected 'capability_verified' "
            "through the fallback strategy-selection path"
        )
    finally:
        storage.close()
        cognition.close()
