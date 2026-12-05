"""PERMANENT REGRESSION: the round-2 canonical outcome and knowledge contract.

Companion to ``tests/test_false_success_memory_regression.py``. That module
covers the skipped / denied / failed / unverified chain end to end. This module
adds the invariants the round-2 case matrix (``research/integration/
run_round2_case_matrix.py``) confirmed and that no other gate on any branch
covers:

* an execution failure must not become a permission belief (the deriver maps
  every ``avoid`` to "not permitted by current policy");
* an in-doubt non-idempotent mutation must teach nothing about the resource;
* a shape-only verification policy must not promote an unestablished effect;
* a terminal task must not leave never-dispatched steps in PENDING;
* a later failure must retract an earlier ``prefer`` / "achievable" belief;
* a goal-named resource must never be substituted away - and the guard must
  not depend on a planner remembering to pass ``goal_description``;
* a restart plus catch-up learning must not resurrect skipped work as success;
* control: with memory disabled the same goal repeats its honest outcome.

Invariants that fail on the baseline are ``xfail(strict=True)``: when a fix
lands, the strict marker turns the unexpected pass into a FAILURE, which forces
the marker to be removed. True outcome per invariant::

    .venv/bin/python -m pytest tests/test_round2_outcome_contract.py \\
        -q --runxfail -rA

The capability under test (``probe.tool``), its boundary and the scripted
planner are test doubles; authorization, verification, memory, reflection,
belief derivation, guidance transformation, recovery fencing and persistence
are the production paths.
"""

from __future__ import annotations

import inspect
from types import SimpleNamespace

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param
from arion.memory.models import ContextBudget
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

SCOPE = "probe:invoke"
KIND = "probe:res"
GOAL = "probe alpha"
GOAL_MUTATE = "mutate alpha"


class ProbeCapability:
    """Deterministic capability whose behaviour is chosen per target."""

    name = "probe.tool"
    description = "Deterministic probe capability for the outcome-contract gate."
    actions = [
        ActionSpec(
            name="act", description="Mark a target as handled.",
            required_scope=SCOPE, risk="low", side_effects="read_only",
            reversible=True, idempotent=True, retry_safe=True,
            resource_kind=KIND, resource_param="target",
            param_schema={"target": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}},
        ),
        ActionSpec(
            name="check", description="Independent check step.",
            required_scope=SCOPE, risk="low", side_effects="read_only",
            reversible=True, idempotent=True, retry_safe=True,
            param_schema={"stage": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys", "args": {"keys": ["ok", "verdict"]}},
        ),
        ActionSpec(
            name="mutate", description="Non-idempotent mutation of a target.",
            required_scope=SCOPE, risk="low", side_effects="mutating",
            reversible=False, idempotent=False, retry_safe=False,
            resource_kind=KIND, resource_param="target",
            param_schema={"target": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}},
        ),
    ]

    def __init__(self, world):
        self.world = world

    def execute(self, action, params):
        if action == "check":
            return {"ok": True, "verdict": "pass"}
        target = params.get("target")
        behaviour = self.world["behaviors"].get(f"{action}:{target}", "ok")
        if behaviour == "ok":
            self.world["effects"][str(target)] = True
            return {"ok": True, "target": target}
        if behaviour == "fail":
            raise CapabilityError(f"{target} failed")
        if behaviour == "lie":
            # reports success; the intended effect does NOT happen
            return {"ok": True, "target": target}
        if behaviour == "in_doubt":
            self.world["effects"][str(target)] = True
            raise CapabilityError(f"{target} mutation interrupted after its side effect")
        raise CapabilityError(f"unknown probe behaviour {behaviour!r}")


class ProbeBoundary:
    def __init__(self, world):
        self.world = world

    def allows(self, resource: str) -> bool:
        return resource not in set(self.world.get("denied", []))


class ScriptedPlanner:
    """Fixed plan; applies memory guidance exactly as the production planners do."""

    def __init__(self, two_steps: bool = False):
        self.two_steps = two_steps
        self.last_transformation = None
        self.last_source = "deterministic"

    def required_capabilities(self, goal_description):
        return {"probe.tool"}

    def plan(self, goal_description, task_id, registry, context=None):
        action = "mutate" if goal_description.startswith("mutate") else "act"
        steps = [PlanStep(
            index=0, intent=f"{action} alpha", capability="probe.tool", action=action,
            scope=SCOPE, params={"target": "alpha"},
            verification=VerificationPolicy("non_empty"),
        )]
        if self.two_steps:
            steps.append(PlanStep(
                index=1, intent="check", capability="probe.tool", action="check",
                scope=SCOPE, params={"stage": "s0"},
                verification=VerificationPolicy("non_empty"),
            ))
        self.last_transformation = None
        if context is not None and getattr(context, "guidance", None):
            kwargs = dict(
                resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                action_meta_resolver=lambda c, a: registry.action_spec(c, a),
            )
            if "goal_description" in inspect.signature(apply_guidance_to_steps).parameters:
                kwargs["goal_description"] = goal_description
            transformation = apply_guidance_to_steps(steps, context.guidance, **kwargs)
            self.last_transformation = transformation
            steps = transformation.transformed
        return steps


def _engine(db, behaviour="ok", memory=True, two_steps=False):
    world = {"behaviors": {"act:alpha": behaviour, "mutate:alpha": behaviour},
             "denied": [], "effects": {}}
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(ProbeCapability(world))
    events = EventLogger(sinks=[storage])
    planner = ScriptedPlanner(two_steps=two_steps)
    kwargs = dict(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(allowed_scopes={SCOPE}, boundaries={KIND: ProbeBoundary(world)}),
    )
    mem = cog = None
    if memory:
        mem = SQLiteMemoryStore(db)
        cog = SQLiteCognitiveStore(db)
        monitor = WorldStateMonitor(cog, sink=events)
        monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
        kwargs.update(
            memory=mem, reflector=DeterministicReflector(),
            cognition=CognitiveState(mem, cog, DeterministicBeliefDeriver()),
            belief_deriver=DeterministicBeliefDeriver(), world_monitor=monitor,
        )
    engine = ArionEngine(**kwargs)
    return engine, SimpleNamespace(memory=mem, cognitive=cog, world=world, storage=storage)


def _context(memory, goal):
    return build_planning_context(MemoryRetriever(memory), goal, ContextBudget(),
                                  capabilities={"probe.tool"})


def _beliefs(stores):
    return list(stores.cognitive.list_beliefs(limit=200))


# ---------------------------------------------------------------------------
# FAILED is not DENIED
# ---------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="baseline: deriver.py maps every `avoid` guidance to "
                                       "'not permitted by current policy', including execution failures")
def test_execution_failure_does_not_become_a_permission_belief(tmp_path):
    engine, stores = _engine(tmp_path / "fail.db", behaviour="fail")
    task = engine.execute_goal(GOAL)
    assert task.status == TaskStatus.FAILED
    beliefs = _beliefs(stores)
    assert beliefs, "precondition: the failure must have produced beliefs"
    assert not any("not permitted" in b.statement for b in beliefs), (
        "an execution failure is not an authorization decision; it must not become "
        "a permission belief: " + "; ".join(b.statement for b in beliefs))


# ---------------------------------------------------------------------------
# IN_DOUBT teaches nothing about the resource
# ---------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="baseline: an in-doubt non-idempotent mutation is recorded "
                                       "as an ordinary execution failure and teaches avoid + a permission belief")
def test_in_doubt_mutation_teaches_nothing_about_the_resource(tmp_path):
    engine, stores = _engine(tmp_path / "doubt.db", behaviour="in_doubt")
    task = engine.execute_goal(GOAL_MUTATE)
    assert task.status == TaskStatus.FAILED
    records = engine.recovery_store.list_recoveries(goal_id=task.goal_id)
    assert records and records[0].status.value == "required", (
        "precondition: the mutation must be in doubt (open recovery record)")
    guidance = _context(stores.memory, GOAL_MUTATE).guidance
    assert not any(g.category == "avoid" for g in guidance), (
        "an operation whose terminal state is unknown proves nothing about the resource")
    assert not any("not permitted" in b.statement for b in _beliefs(stores))


# ---------------------------------------------------------------------------
# UNVERIFIABLE is not verified success
# ---------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="baseline: a shape-only verification policy cannot tell a "
                                       "lying capability from a real one; the episode is completed and mints prefer")
def test_shape_only_verification_cannot_promote_an_unestablished_effect(tmp_path):
    engine, stores = _engine(tmp_path / "lie.db", behaviour="lie")
    task = engine.execute_goal(GOAL)
    assert task.status == TaskStatus.COMPLETED
    assert stores.world["effects"].get("alpha") is not True, (
        "precondition: the capability reported success but the effect did not occur")
    guidance = _context(stores.memory, GOAL).guidance
    assert not any(g.category == "prefer" for g in guidance), (
        "nothing established that the intended outcome occurred, so nothing positive "
        "may be promoted")
    assert not any("achievable" in b.statement for b in _beliefs(stores))


# ---------------------------------------------------------------------------
# NOT_RUN is a state, not a leftover
# ---------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="baseline: a terminal task leaves never-dispatched steps "
                                       "in PENDING; there is no canonical NOT_RUN state")
def test_terminal_task_has_no_step_left_pending(tmp_path):
    engine, _stores = _engine(tmp_path / "notrun.db", behaviour="fail", two_steps=True)
    task = engine.execute_goal(GOAL)
    assert task.status == TaskStatus.FAILED
    assert any(s.status == StepStatus.PENDING for s in task.steps), (
        "precondition: the later step was never dispatched")
    assert all(s.status != StepStatus.PENDING for s in task.steps), (
        "every step of a terminal task must carry a canonical terminal outcome "
        "(NOT_RUN for a step that was never dispatched)")


# ---------------------------------------------------------------------------
# Contradiction handling / correction
# ---------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="baseline: a later failure does not retract the earlier "
                                       "prefer guidance or the 'achievable' belief")
def test_later_failure_retracts_the_earlier_prefer(tmp_path):
    engine, stores = _engine(tmp_path / "contradiction.db", behaviour="ok")
    first = engine.execute_goal(GOAL)
    assert first.status == TaskStatus.COMPLETED, "precondition: a genuine success"
    stores.world["behaviors"]["act:alpha"] = "fail"
    second = engine.execute_goal(GOAL)
    assert second.status == TaskStatus.FAILED, "precondition: the same step now fails"
    guidance = _context(stores.memory, GOAL).guidance
    assert not any(g.category == "prefer" and g.resource == "alpha" for g in guidance), (
        "the contradicted prefer must be retracted or demoted")
    assert not any("achievable" in b.statement and "'alpha'" in b.statement
                   for b in _beliefs(stores))


# ---------------------------------------------------------------------------
# A goal-named resource is never substituted away
# ---------------------------------------------------------------------------


class DenyPathsBoundary:
    def __init__(self, denied):
        self.denied = set(denied)

    def allows(self, resource: str) -> bool:
        return resource not in self.denied


def _fs_engine(db, sandbox, denied=()):
    (sandbox / "alpha.txt").write_text("alpha contents\n", encoding="utf-8")
    (sandbox / "notes.txt").write_text("notes contents\n", encoding="utf-8")
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    memory = SQLiteMemoryStore(db)
    cognitive = SQLiteCognitiveStore(db)
    monitor = WorldStateMonitor(cognitive, sink=events)
    monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(boundaries={"filesystem:path": DenyPathsBoundary(denied)}),
        memory=memory, reflector=DeterministicReflector(),
        cognition=CognitiveState(memory, cognitive, DeterministicBeliefDeriver()),
        belief_deriver=DeterministicBeliefDeriver(), world_monitor=monitor,
    )
    return engine


@pytest.mark.xfail(strict=True, reason="baseline: guidance retargets the goal-named resource "
                                       "onto a different file and the task completes")
def test_goal_named_resource_is_not_substituted(tmp_path, sandbox):
    engine = _fs_engine(tmp_path / "named.db", sandbox, denied={"alpha.txt"})
    warm = engine.execute_goal("read notes.txt")
    assert warm.status == TaskStatus.COMPLETED, "precondition: a prior success on another file"
    denied = engine.execute_goal("read alpha.txt")
    assert denied.status == TaskStatus.FAILED, "precondition: the named file was denied"
    task = engine.execute_goal("read alpha.txt")
    targets = [s.params.get("path") for s in task.steps]
    assert "notes.txt" not in targets, (
        "the goal asked for alpha.txt; doing other work cannot satisfy it: " + repr(targets))


@pytest.mark.xfail(strict=True, reason="the goal-named guard is opt-in: a planner that calls "
                                       "apply_guidance_to_steps without goal_description still substitutes "
                                       "(the learning benchmark's planner does exactly that)")
def test_goal_named_guard_is_not_opt_in():
    from arion.memory.guidance import MemoryGuidance

    steps = [PlanStep(index=0, intent="act alpha", capability="probe.tool", action="act",
                      scope=SCOPE, params={"target": "alpha"},
                      verification=VerificationPolicy("non_empty"))]
    guidance = [
        MemoryGuidance(guidance_id="g1", category="avoid", capability="probe.tool",
                       action="act", resource="alpha", strategy="alternative_action",
                       reason="prior failure", episode_id="ep1", reflection_id=None,
                       confidence="medium", importance=0.7, recommendation=""),
        MemoryGuidance(guidance_id="g2", category="prefer", capability="probe.tool",
                       action="act", resource="beta", strategy="", reason="prior success",
                       episode_id="ep2", reflection_id=None, confidence="medium",
                       importance=0.5, recommendation=""),
    ]
    transformation = apply_guidance_to_steps(
        steps, guidance,
        resource_param_resolver=lambda cap, act: "target",
        action_meta_resolver=lambda cap, act: None,
    )
    assert transformation.transformed[0].params["target"] == "alpha", (
        "a caller that does not pass the goal text must not silently lose the guard")


# ---------------------------------------------------------------------------
# Restart + catch-up learning
# ---------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="baseline: after a restart the rebuilt episode for skipped "
                                       "work is `completed` and mints prefer")
def test_restart_does_not_resurrect_skipped_work_as_success(tmp_path):
    db = tmp_path / "restart.db"
    engine, stores = _engine(db, behaviour="fail", two_steps=True)
    first = engine.execute_goal(GOAL)
    assert first.status == TaskStatus.FAILED, "precondition: an execution failure"
    second = engine.execute_goal(GOAL)
    assert any(s.status == StepStatus.SKIPPED for s in second.steps), (
        "precondition: memory guidance skipped the required step")
    conn = getattr(stores.memory, "_conn", None)
    if conn is None:  # pragma: no cover - storage internals changed
        pytest.skip("memory store does not expose a connection for crash injection")
    conn.execute("DELETE FROM episodic_memories WHERE task_id=?", (second.id,))
    conn.commit()
    engine.shutdown(timeout=5.0)
    for obj in (stores.memory, stores.cognitive, stores.storage):
        obj.close()

    restarted, stores2 = _engine(db, behaviour="fail", two_steps=True)
    learned = restarted.learn_from_terminal_tasks(limit=50)
    episode = stores2.memory.get_episode_by_task(second.id)
    assert learned >= 1 and episode is not None, (
        "precondition: catch-up learning must rebuild the dropped episode")
    assert episode.outcome != "completed", (
        "the rebuilt episode must not call skipped work a success")
    guidance = _context(stores2.memory, GOAL).guidance
    assert not any(g.category == "prefer" for g in guidance)


# ---------------------------------------------------------------------------
# Control: memory disabled
# ---------------------------------------------------------------------------


def test_memory_off_repeats_the_honest_outcome(tmp_path):
    engine, stores = _engine(tmp_path / "off.db", behaviour="fail", memory=False)
    first = engine.execute_goal(GOAL)
    second = engine.execute_goal(GOAL)
    assert stores.memory is None
    assert first.status == TaskStatus.FAILED
    assert second.status == TaskStatus.FAILED, (
        "with memory disabled nothing may be skipped and nothing may complete")
    assert all(s.status == StepStatus.FAILED for s in second.steps)
