"""PERMANENT END-TO-END REGRESSION: skipped, denied, failed or unverified work
must never become validated success or reliable knowledge.

Central question of the integration review:

    Can Arion incorrectly believe it completed a task, retain that belief, and
    then make future decisions based on it?

This module closes that chain end to end, through the REAL engine, the REAL
memory store, the REAL reflector, the REAL deterministic planner and the REAL
guidance transform. Nothing is mocked; the only test double is an authorization
boundary that denies named paths (the same shape as the boundary used by
``tests/test_learning.py``).

The chain under test::

    skipped / denied / failed / unverified work
        -> durable task record          (validated success?)
        -> goal state                   (validated success?)
        -> episode outcome              (retained belief?)
        -> guidance + beliefs           (reliable knowledge?)
        -> durable strategy-outcome history
        -> the strategy chosen for a LATER goal   (decision based on it?)

Every invariant is its own test so that each one can be fixed independently.
Invariants that fail on the baseline are marked ``xfail(strict=True)``: when a
fix lands, the strict marker turns the unexpected pass into a FAILURE, which
forces the marker to be removed and the test to become an ordinary regression.

Two invariants here take a position on a design decision that another
branch's gate decides the other way. ``tests/test_false_success_regression.py``
on ``arena/9ec54f5d-arion`` treats a COMPLETED task with skipped steps as the
designed terminal contract and guards only the learning layer; this module
asserts that the durable task record and the episode outcome must not say
"completed" when the required step never ran. The evidence for the stricter
position is that three consumers on the baseline already read the record as
success (goal evaluator, episode outcome, strategy-outcome history). If the
central round keeps COMPLETED-with-skips, these two tests must be restated as
"every consumer must read the skip count" - the other six are unaffected.

Run the whole module, ignoring the markers (true outcome per invariant)::

    .venv/bin/python -m pytest tests/test_false_success_memory_regression.py \\
        -q --runxfail -rA

Run it as a gate (markers honoured)::

    .venv/bin/python -m pytest tests/test_false_success_memory_regression.py -q
"""

from __future__ import annotations

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import build_guidance_for_episode
from arion.memory.models import Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import StepStatus, TaskStatus
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
GOAL = "read alpha.txt"          # deterministic planner -> ONE read step
DENIED = "alpha.txt"
MISSING = "missing.txt"
GOOD = "notes.txt"


class DenyPathsBoundary:
    """Allows every path except the named ones (same shape as test_learning)."""

    def __init__(self, denied):
        self.denied = set(denied)

    def allows(self, resource: str) -> bool:
        return resource not in self.denied


def _engine(db, sandbox, denied=(), with_goals=False):
    """Real engine + real memory + real cognition (+ real goal manager)."""
    (sandbox / DENIED).write_text("alpha contents\n", encoding="utf-8")
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    memory = SQLiteMemoryStore(db)
    cognitive = SQLiteCognitiveStore(db)
    world_monitor = WorldStateMonitor(cognitive, sink=events)
    world_monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    kwargs = dict(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(boundaries={FS: DenyPathsBoundary(denied)}),
        memory=memory, reflector=DeterministicReflector(),
        cognition=CognitiveState(memory, cognitive, DeterministicBeliefDeriver()),
        belief_deriver=DeterministicBeliefDeriver(),
        world_monitor=world_monitor,
    )
    gm = None
    if with_goals:
        gm = GoalManager(
            storage=storage, cognitive_store=cognitive, events=events,
            strategy_selector=StrategySelector(),
            progress_evaluator=DeterministicProgressEvaluator(),
            world_monitor=world_monitor,
        )
        kwargs.update(goal_manager=gm, strategy_selector=StrategySelector())
    engine = ArionEngine(**kwargs)
    return engine, gm


def _episode_for(engine, task):
    ep = engine.memory.get_episode_by_task(task.id)
    assert ep is not None, "the engine must have recorded an episode for the terminal task"
    return ep


def _skipped_pair(engine):
    """Cycle 1 is denied (legitimate `avoid`); cycle 2 is skipped by guidance."""
    t1 = engine.execute_goal(GOAL)
    assert t1.status == TaskStatus.FAILED, "cycle 1 must fail on the denied path"
    t2 = engine.execute_goal(GOAL)
    assert any(s.status == StepStatus.SKIPPED for s in t2.steps), (
        "precondition: memory guidance must SKIP the avoided step in cycle 2")
    return t1, t2


def _skipped_goal(engine):
    """The same chain through the long-horizon goal loop (GoalManager wired).

    Returns ``(goal_id, goal_manager)``. Cycle 1 fails on the denied path;
    cycle 2 plans under `avoid_known_failures` and memory guidance SKIPS the
    only required step.
    """
    goal = engine.submit_goal(GOAL)
    for _ in range(4):                      # bounded: one long-horizon cycle per call
        state = engine.run_goal(goal.id)
        if state.status_value in ("completed", "failed", "cancelled"):
            break
    skipped = [t for t in engine.storage.list_tasks()
               if any(s.status == StepStatus.SKIPPED for s in t.steps)]
    assert skipped, "precondition: the latest plan's required step was skipped"
    return goal.id, engine.goal_manager


# ---------------------------------------------------------------------------
# SKIPPED work
# ---------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="baseline: engine.py marks a task COMPLETED when no PENDING step remains, even when every step was SKIPPED (F03)")
def test_skipped_work_task_is_not_recorded_completed(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "skip.db", sandbox, denied={DENIED})
    _t1, t2 = _skipped_pair(engine)
    assert t2.status != TaskStatus.COMPLETED, (
        "a task whose only step was SKIPPED by memory guidance was recorded "
        "COMPLETED; skipped work is avoided work, never completed work")


@pytest.mark.xfail(strict=True, reason="baseline: the progress evaluator counts a skipped required step as handled and completes the goal (F03)")
def test_skipped_work_goal_is_not_completed(tmp_path, sandbox):
    engine, gm = _engine(tmp_path / "skipgoal.db", sandbox, denied={DENIED}, with_goals=True)
    goal = engine.submit_goal(GOAL)
    state = None
    for _ in range(4):                      # bounded: one long-horizon cycle per call
        state = engine.run_goal(goal.id)
        if state.status_value in ("completed", "failed", "cancelled"):
            break
    assert state.status_value != "completed", (
        "the goal was COMPLETED although the latest plan's required step was "
        "skipped and never succeeded")


@pytest.mark.xfail(strict=True, reason="baseline: episode_outcome_for returns 'completed' for a COMPLETED task with zero executed steps")
def test_skipped_work_does_not_create_a_completed_episode(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "skipep.db", sandbox, denied={DENIED})
    _t1, t2 = _skipped_pair(engine)
    ep = _episode_for(engine, t2)
    assert ep.outcome != "completed", (
        "an episode with outcome 'completed' was stored for a task in which the "
        "required step never ran; the false belief is now durable")


@pytest.mark.xfail(strict=True, reason="baseline: build_guidance_for_episode falls back to the first declared resource when no step succeeded")
def test_skipped_work_does_not_produce_prefer_guidance(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "skipguid.db", sandbox, denied={DENIED})
    _t1, t2 = _skipped_pair(engine)
    ep = _episode_for(engine, t2)
    ctx = build_planning_context(MemoryRetriever(engine.memory), GOAL)
    bad = [g for g in ctx.guidance
           if g.category == "prefer" and g.episode_id == ep.episode_id]
    assert not bad, (
        f"prefer guidance {[(g.action, g.resource) for g in bad]} was derived from "
        "an episode whose task never executed its required step")


@pytest.mark.xfail(strict=True, reason="baseline: the belief deriver turns prefer guidance from skipped work into an 'achievable' belief")
def test_skipped_work_does_not_become_an_achievable_belief(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "skipbelief.db", sandbox, denied={DENIED})
    _t1, t2 = _skipped_pair(engine)
    ep = _episode_for(engine, t2)
    beliefs = engine.cognition.retrieve(GOAL, top_k=50)
    bad = [b for b in beliefs
           if "achievable" in b.statement.lower()
           and ep.episode_id in (b.provenance.get("episode_ids") or [])]
    assert not bad, (
        f"beliefs {[b.statement for b in bad]} assert achievability on the basis "
        "of a task in which the required step was skipped")


# ---------------------------------------------------------------------------
# DENIED work
# ---------------------------------------------------------------------------


def test_denied_work_is_not_completed_and_not_preferred(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "denied.db", sandbox, denied={DENIED})
    t1 = engine.execute_goal(GOAL)
    assert t1.status != TaskStatus.COMPLETED
    ep = _episode_for(engine, t1)
    assert ep.outcome == "denied"
    ctx = build_planning_context(MemoryRetriever(engine.memory), GOAL)
    assert not [g for g in ctx.guidance
                if g.category == "prefer" and g.resource == DENIED], (
        "a denied resource must never become a preferred resource")


# ---------------------------------------------------------------------------
# FAILED work
# ---------------------------------------------------------------------------


def test_failed_work_is_not_completed_and_not_preferred(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "failed.db", sandbox)
    t1 = engine.execute_goal(f"read {MISSING}")
    assert t1.status == TaskStatus.FAILED
    ep = _episode_for(engine, t1)
    assert ep.outcome == "failed"
    ctx = build_planning_context(MemoryRetriever(engine.memory), f"read {MISSING}")
    assert not [g for g in ctx.guidance
                if g.category == "prefer" and g.resource == MISSING], (
        "a failed resource must never become a preferred resource")


# ---------------------------------------------------------------------------
# UNVERIFIED work
# ---------------------------------------------------------------------------


def _unverified_episode() -> Episode:
    """An episode whose successes carry NO verification policy.

    The engine normalises a policy for every executed step, so this shape is
    produced by an older writer or an importer rather than by today's loop -
    which is exactly why the guidance builder must defend against it.
    """
    return Episode(
        episode_id="ep_unverified",
        task_id="task_unverified",
        goal=f"read {GOOD}",
        outcome="completed",
        importance=0.5,
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                    "resource_kind": FS, "resource": GOOD, "resource_redacted": False,
                    "status": "succeeded"}],
        verification={"passed": [0], "failed": [], "policies": {"0": None},
                      "unverifiable": [0]},
    )


@pytest.mark.xfail(strict=True, reason="baseline: build_guidance_for_episode never reads episode.verification['unverifiable']")
def test_unverified_success_does_not_produce_prefer_guidance():
    guidance = build_guidance_for_episode(_unverified_episode(), None)
    assert guidance is None or guidance.category != "prefer", (
        "an episode whose only success is listed in verification.unverifiable "
        "produced 'prefer' guidance; unverified work must not become reliable "
        "knowledge")


# ---------------------------------------------------------------------------
# PARTIAL skip - the shape the learning benchmark actually produced
# ---------------------------------------------------------------------------
#
# In the 27-scenario benchmark the production-faithful arm recorded 216
# completed episodes and NOT ONE had zero succeeded steps: its false successes
# were tasks in which the required ACTION was skipped while a later step still
# ran. The all-skipped shape above is therefore the rare one. These tests use
# the two-step plan of the deterministic planner ("inspect ..." -> list, then
# read README.md) with an unreadable README.md: cycle 1 fails on the read,
# cycle 2 skips the read and completes the list.


def _partial_skip_goal(engine, sandbox):
    (sandbox / "README.md").write_bytes(b"\xff\xfe\x00binary")
    goal = engine.submit_goal("inspect this repository and produce useful notes")
    for _ in range(4):                      # bounded: one long-horizon cycle per call
        state = engine.run_goal(goal.id)
        if state.status_value in ("completed", "failed", "cancelled"):
            break
    tasks = [t for t in engine.storage.list_tasks()
             if any(s.status == StepStatus.SKIPPED for s in t.steps)
             and any(s.status == StepStatus.SUCCEEDED for s in t.steps)]
    assert tasks, "precondition: one step skipped, one step succeeded"
    return goal.id, engine.goal_manager, tasks[-1]


@pytest.mark.xfail(strict=True, reason="baseline: a task with a skipped required step and a succeeded step is recorded COMPLETED")
def test_partial_skip_task_is_not_recorded_completed(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "partial.db", sandbox, with_goals=True)
    _goal_id, _gm, task = _partial_skip_goal(engine, sandbox)
    assert task.status != TaskStatus.COMPLETED, (
        "a task whose required read step was SKIPPED was recorded COMPLETED "
        "because the list step succeeded; the record now claims work that "
        "never ran")


@pytest.mark.xfail(strict=True, reason="baseline: episode_outcome_for returns 'completed' for a COMPLETED task with a skipped required step")
def test_partial_skip_does_not_create_a_completed_episode(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "partialep.db", sandbox, with_goals=True)
    _goal_id, _gm, task = _partial_skip_goal(engine, sandbox)
    ep = _episode_for(engine, task)
    assert ep.outcome != "completed", (
        "an episode with outcome 'completed' was stored for a task whose "
        "required step was skipped")


def test_partial_skip_prefer_never_names_the_skipped_resource(tmp_path, sandbox):
    """Positive control (holds on the baseline): `prefer` may only name a
    resource whose step actually succeeded."""
    engine, _ = _engine(tmp_path / "partialguid.db", sandbox, with_goals=True)
    _goal_id, _gm, task = _partial_skip_goal(engine, sandbox)
    ep = _episode_for(engine, task)
    skipped = {s.params.get("path") for s in task.steps
               if s.status == StepStatus.SKIPPED}
    ctx = build_planning_context(MemoryRetriever(engine.memory), ep.goal)
    bad = [g for g in ctx.guidance
           if g.category == "prefer" and g.episode_id == ep.episode_id
           and g.resource in skipped]
    assert not bad, (
        f"prefer guidance names skipped resources {[(g.action, g.resource) for g in bad]}")


@pytest.mark.xfail(strict=True, reason="baseline: the progress evaluator counts a skipped required step as handled and completes the goal")
def test_partial_skip_goal_is_not_completed(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "partialgoal.db", sandbox, with_goals=True)
    goal_id, _gm, _task = _partial_skip_goal(engine, sandbox)
    assert engine.goal_manager.get_goal(goal_id).status_value != "completed", (
        "the goal was COMPLETED although the latest plan's required read step "
        "was skipped and never succeeded")


@pytest.mark.xfail(strict=True, reason="baseline: a goal completed with a skipped required step records a 'succeeded' strategy outcome")
def test_partial_skip_does_not_record_a_succeeded_strategy_outcome(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "partialoutcome.db", sandbox, with_goals=True)
    goal_id, gm, _task = _partial_skip_goal(engine, sandbox)
    bad = [r for r in gm.strategy_outcomes(goal_id) if r["outcome"] == "succeeded"]
    assert not bad, (
        "the durable strategy-outcome history records "
        f"{[(r['plan_version'], r['strategy'], r['outcome']) for r in bad]} as succeeded "
        "for a plan whose required step was skipped")


# ---------------------------------------------------------------------------
# SKIPPED work -> retained outcome history -> a LATER decision
# ---------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="baseline: a goal completed through skipped work records a 'succeeded' strategy outcome")
def test_skipped_work_does_not_record_a_succeeded_strategy_outcome(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "skipoutcome.db", sandbox, denied={DENIED}, with_goals=True)
    goal_id, gm = _skipped_goal(engine)
    bad = [r for r in gm.strategy_outcomes(goal_id) if r["outcome"] == "succeeded"]
    assert not bad, (
        "the durable strategy-outcome history records "
        f"{[(r['plan_version'], r['strategy'], r['outcome']) for r in bad]} as succeeded "
        "for a plan whose required step was skipped and never ran")


@pytest.mark.xfail(strict=True, reason="baseline: the strategy preference layer steers a later goal by the 'succeeded' row of a skipped-work plan")
def test_skipped_work_does_not_steer_a_later_goal(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "skipsteer.db", sandbox, denied={DENIED}, with_goals=True)
    goal_id, gm = _skipped_goal(engine)
    history = gm.strategy_outcomes(limit=50)
    tainted = {r["outcome_id"] for r in history if r["outcome"] == "succeeded"}
    # A different goal, same capability family: the only thing that could make
    # the selector prefer a non-direct strategy here is the outcome history.
    strategy = StrategySelector().select(
        "read beta.txt", [], {}, [], outcome_history=history)
    used = set(strategy.provenance.get("outcome_ids") or [])
    assert not (used & tainted), (
        f"a later goal was steered to strategy {strategy.name!r} on the strength of "
        f"outcome rows {sorted(used & tainted)} recorded for skipped work")


# ---------------------------------------------------------------------------
# POSITIVE CONTROL - a fix must not break genuine learning
# ---------------------------------------------------------------------------


def test_verified_success_still_completes_and_is_preferred(tmp_path, sandbox):
    engine, _ = _engine(tmp_path / "good.db", sandbox)
    task = engine.execute_goal(f"read {GOOD}")
    assert task.status == TaskStatus.COMPLETED
    assert all(s.status == StepStatus.SUCCEEDED for s in task.steps)
    ep = _episode_for(engine, task)
    assert ep.outcome == "completed"
    ctx = build_planning_context(MemoryRetriever(engine.memory), f"read {GOOD}")
    prefer = [g for g in ctx.guidance
              if g.category == "prefer" and g.resource == GOOD]
    assert prefer, "a fully executed, verified success must still yield prefer guidance"
