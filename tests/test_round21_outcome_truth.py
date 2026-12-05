"""Round 2.1 (Agent 1) - canonical outcome truth: the twelve required cases.

The round's acceptance criteria are not "tests pass" but:

  1. Arion cannot convert unexecuted or unverified work into successful
     knowledge;
  2. corrected knowledge improves future decisions;
  3. the existing authorization system remains intact.

This module exercises the twelve cases of the round's section 5 through the
REAL engine and the REAL memory pipeline, with memory enabled and disabled,
across a restart, and through a subsequent planning cycle.

Layout
------
* Ordinary passing tests pin behaviour that already satisfies the contract.
* Confirmed defects are registered in ``ROUND21_UNFIXED_GATES`` and pinned by
  ``xfail(strict=True)`` tests. A strict xfail is NOT a product pass: it is a
  permanent regression test that fails the suite (XPASS) the moment the defect
  is fixed, which forces the gate to be removed deliberately - the same
  convention as ``tests/test_issue18_audit_regressions.py``.

Development freeze: this module changes no production code. It only reads the
engine, the memory store and the cognitive store.
"""

from __future__ import annotations

import copy
import dataclasses
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.models import Belief
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.models import ContextBudget, Episode, EpisodeFilter
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    AutoApproveHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
    new_id,
    utcnow,
)
from arion.state.recovery import RecoveryStatus
from arion.state.store import SQLiteStorage

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
FS = "filesystem:path"
CRASH_EXIT = 86

SUCCESS_CLAIM_PHRASES = (
    "all planned steps succeeded",
    "is achievable",
    "reuse a similar plan",
    "prior success",
)

# A negated occurrence of a success phrase is not a success claim. Agent 3's
# reflection for a run whose observations conflicted reads "... do not treat it
# as a stable prior success"; a bare substring check flagged that sentence as a
# claim and failed a tree that is semantically correct. The 60 characters
# before a phrase are searched for one of these cues.
NEGATION_CUES = (
    "do not", "don't", "never", "cannot", "can't", "not treat", "not a ",
    "not as ", "unconfirmed", "unverified", "instead of", "without",
    "no evidence",
)


def claims_phrase(text: str, phrase: str) -> bool:
    """True when `phrase` occurs in `text` as an actual (non-negated) claim."""
    start = text.find(phrase)
    while start != -1:
        window = text[max(0, start - 60):start]
        if not any(cue in window for cue in NEGATION_CUES):
            return True
        start = text.find(phrase, start + 1)
    return False

# Confirmed defects (Round 2.1). Each id is the `reason` of exactly one strict
# xfail below. Remove an id only together with its gate, and only when the
# defect is fixed by an assigned implementation task.
ROUND21_UNFIXED_GATES: tuple[str, ...] = ()

ROUND21_FIXED_GATES: dict[str, tuple[str, ...]] = {
    "R21-C03-optional-step": (
        "test_c03_optional_step_skipped_does_not_block_and_teaches_nothing",
    ),
    "R21-C05-permission-belief-from-non-authorization-failure": (
        "test_c05_permission_belief_requires_an_authorization_decision",
    ),
    "R21-C07-structural-verification-is-not-outcome-verification": (
        "test_c07_structural_verification_is_not_verified_success_memory_on",
        "test_c07_a_policy_that_checks_nothing_is_not_verified_success",
        "test_c07_structural_verification_is_not_verified_success_memory_off",
    ),
    "R21-C11-legacy-poisoned-episode": (
        "test_c11_legacy_poisoned_episode_yields_no_positive_guidance",
    ),
    "R21-C11-poisoned-belief": (
        "test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy",
    ),
    "R21-C12-stale-avoid-not-corrected": (
        "test_c12_later_success_corrects_the_earlier_avoid",
    ),
}



# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


class FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _read_step(index=0, path="notes.txt", status="pending", capability="filesystem.read",
               action="read", scope="filesystem:read", max_attempts=2):
    return PlanStep(
        index=index, intent=f"read {path}", capability=capability, action=action,
        scope=scope, params={"path": path}, status=StepStatus(status),
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=max_attempts,
    )


def _skipped(step, reason="prior failure (execution): not a file"):
    step.status = StepStatus.SKIPPED
    step.skipped_reason = reason
    step.guidance.append({
        "category": "step_skipped", "capability": step.capability,
        "action": step.action, "resource": step.params.get("path"),
        "guidance_id": "g_1", "episode_id": "ep_1", "reason": reason,
    })
    return step


def _engine(tmp_path, *, memory=True, planner=None, policy=None, capabilities=(),
            approval_handler=None, db="r21.db"):
    """Real engine. ``memory=False`` uses a hand-wired engine with NO memory
    store but WITH the goal manager: ``build_engine(memory=False)`` also
    drops cognition and the goal manager, so it cannot exercise goal-level
    semantics at all (documented in the report as an interface assumption)."""
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    if memory:
        engine = build_engine(
            tmp_path / db, sandbox, planner=planner, policy=policy,
            approval_handler=approval_handler, model_config=OFFLINE,
        )
        for capability in capabilities:
            engine.registry.register(capability)
        return engine, sandbox

    db_path = tmp_path / db
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    for capability in capabilities:
        registry.register(capability)
    events = EventLogger(sinks=[storage])
    planner = planner or DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(db_path)
    world_monitor = WorldStateMonitor(cognitive, sink=events)
    world_monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=world_monitor,
    )
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=policy or ResourcePolicy(boundaries={FS: RelativePathBoundary()}),
        memory=None, reflector=None, goal_manager=gm,
        world_monitor=world_monitor, strategy_selector=StrategySelector(),
    )
    return engine, sandbox


def _knowledge(engine, description):
    context = build_planning_context(MemoryRetriever(engine.memory), description, ContextBudget())
    return (
        list(engine.memory.search_episodes(EpisodeFilter())),
        list(engine.memory.list_recent_reflections(limit=50)),
        list(context.guidance),
        list(engine.cognition.snapshot().beliefs or []),
    )


def _assert_no_positive_knowledge(engine, *, task_id, capability, action, resource, description):
    """The round's rule 1: no positive achievement knowledge from this task."""
    episodes, reflections, guidance, beliefs = _knowledge(engine, description)
    episode = next((e for e in episodes if e.task_id == task_id), None)
    assert episode is not None
    assert episode.outcome not in ("completed", "recovered"), episode.outcome
    for reflection in reflections:
        if reflection.episode_id != episode.episode_id:
            continue
        text = " ".join([reflection.why, reflection.lesson, reflection.recommendation]).lower()
        for phrase in SUCCESS_CLAIM_PHRASES:
            assert not claims_phrase(text, phrase), text
    wrong = [g for g in guidance if g.category == "prefer" and g.capability == capability
             and g.action == action and g.resource == resource]
    assert not wrong, wrong
    wrong = [b for b in beliefs if "achievable" in b.statement.lower() and resource in b.statement]
    assert not wrong, wrong
    strategy = StrategySelector().select(
        description, beliefs,
        {"registered_capabilities": {"value": engine.registry.list()}}, guidance=[],
    )
    assert strategy.name != "capability_verified", strategy.name
    return episode


def _blockers(goal):
    return [b.get("key") or b.get("type") for b in (goal.blockers or [])]


def _event_kinds(engine, task_id=None):
    return [e.kind for e in engine.storage.list_events(task_id)]


# --------------------------------------------------------------------------
# case 1 - all required steps skipped
# --------------------------------------------------------------------------


def test_c01_all_required_steps_skipped_memory_on(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)          # cycle 1: the read really fails
        final = engine.run_goal(goal.id)  # cycle 2: memory guidance skips it
        assert final.status.value == "blocked"
        assert _blockers(final) == ["work_skipped"]
        tasks = engine.goal_manager.task_history(goal.id)
        assert [s.status for s in tasks[-1].steps] == [StepStatus.SKIPPED]
        _assert_no_positive_knowledge(
            engine, task_id=tasks[-1].id, capability="filesystem.read",
            action="read", resource="notes.txt", description="read notes.txt",
        )
        assert "goal.completed" not in _event_kinds(engine)
    finally:
        engine.close()


def test_c01_all_required_steps_skipped_survives_restart(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        engine.run_goal(goal.id)
        task_id = engine.goal_manager.task_history(goal.id)[-1].id
    finally:
        engine.close()
    engine, _ = _engine(tmp_path)
    try:
        _assert_no_positive_knowledge(
            engine, task_id=task_id, capability="filesystem.read",
            action="read", resource="notes.txt", description="read notes.txt",
        )
    finally:
        engine.close()


def test_c01_all_required_steps_skipped_memory_off(tmp_path):
    planner = FixedPlanner([_skipped(_read_step())], {"filesystem.read"})
    engine, _ = _engine(tmp_path, memory=False, planner=planner)
    try:
        assert engine.memory is None
        goal = engine.submit_goal("read notes.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value == "blocked"
        assert _blockers(final) == ["work_skipped"]
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.SKIPPED]
        assert [e for e in engine.storage.list_events(task.id)
                if e.kind == "capability.executed"] == []
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 2 - some required steps skipped
# --------------------------------------------------------------------------


@pytest.mark.parametrize("memory", [True, False])
def test_c02_some_required_steps_skipped_blocks(tmp_path, memory):
    steps = [
        _read_step(0, path=".", action="list"),
        _skipped(_read_step(1, path="notes.txt")),
    ]
    steps[0].verification = VerificationPolicy("non_empty")
    planner = FixedPlanner(steps, {"filesystem.read"})
    engine, _ = _engine(tmp_path, memory=memory, planner=planner)
    try:
        goal = engine.submit_goal("inspect this repository")
        final = engine.run_goal(goal.id)
        assert final.status.value == "blocked"
        assert _blockers(final) == ["work_skipped"]
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.SUCCEEDED, StepStatus.SKIPPED]
        if memory:
            # the task is not a success, so it teaches nothing positive -
            # not even for the step that did succeed
            episodes, _, guidance, _ = _knowledge(engine, "inspect this repository")
            episode = next(e for e in episodes if e.task_id == task.id)
            assert episode.outcome == "failed"
            assert episode.verification["passed"] == [0]
            assert episode.verification["skipped"] == [1]
            assert [g for g in guidance if g.category == "prefer"] == []
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 3 - optional step skipped while all required work succeeds  (GATE)
# --------------------------------------------------------------------------


def _declare_optional(step: PlanStep) -> PlanStep:
    """Declare `step` optional through whichever optionality field this tree's
    `PlanStep` provides.

    A model that provides neither `optional` nor `required` cannot express the
    contract at all. That is reported as an assertion, so the gate fails on the
    CONTRACT and never on the harness: an earlier revision of this gate passed
    `optional=` to the constructor, which raised `TypeError` on every tree and
    made the strict xfail pass for the wrong reason (a false green).
    """
    names = {f.name for f in dataclasses.fields(PlanStep)}
    if "optional" in names:
        step.optional = True
    elif "required" in names:
        step.required = False
    else:
        raise AssertionError(
            "PlanStep cannot express an optional step (no `optional` and no "
            "`required` field), so a planner cannot declare one")
    return step


def test_c03_optional_step_skipped_does_not_block_and_teaches_nothing(tmp_path):
    """Contract: a step the planner EXPLICITLY declares optional may be
    skipped without blocking the goal, and the skipped optional resource
    never becomes positive knowledge.

    The assertions are semantic: no episode schema, no wording and no guidance
    field name is required, so the gate is evaluable on every candidate tree.
    """
    required = _read_step(0, path="present.txt")
    optional = _declare_optional(PlanStep(
        index=1, intent="read optional", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "absent.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    ))
    planner = FixedPlanner([required, _skipped(optional, "optional, not needed")],
                           {"filesystem.read"})
    engine, sandbox = _engine(tmp_path, planner=planner)
    try:
        (sandbox / "present.txt").write_text("here", encoding="utf-8")
        goal = engine.submit_goal("read present.txt and optionally absent.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed", (
            f"a skipped OPTIONAL step blocked the goal ({final.status.value})")
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.SUCCEEDED, StepStatus.SKIPPED]
        episodes, _, guidance, beliefs = _knowledge(engine, "read present.txt")
        episode = next(e for e in episodes if e.task_id == task.id)
        assert episode.outcome == "completed", episode.outcome
        verification = episode.verification or {}
        assert 1 not in (verification.get("passed") or []), (
            "the episode records the skipped optional step as passed")
        wrong_guidance = [
            g for g in guidance
            if getattr(g, "category", None) == "prefer"
            and getattr(g, "resource", None) == "absent.txt"
        ]
        assert not wrong_guidance, wrong_guidance
        wrong_beliefs = [
            b for b in beliefs
            if "achievable" in b.statement.lower()
            and "absent.txt" in b.statement
            and not b.statement.lower().startswith("goal ")
        ]
        assert not wrong_beliefs, (
            "a capability-level achievability belief was derived for the "
            f"skipped optional resource: {wrong_beliefs}")
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 4 - authorization denied
# --------------------------------------------------------------------------


class DeniedWrite:
    name = "probe.write"
    description = "mutating probe; the policy denies its scope"
    calls = 0
    actions = [ActionSpec(
        name="apply", description="apply", required_scope="probe:write", risk="low",
        side_effects="mutating", reversible=False, idempotent=False, retry_safe=False,
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def execute(self, action, params):
        type(self).calls += 1
        return {"applied": True}


def _write_step():
    return PlanStep(
        index=0, intent="write", capability="probe.write", action="apply",
        scope="probe:write", params={"path": "out.txt"},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )


@pytest.mark.parametrize("memory", [True, False])
def test_c04_authorization_denied_is_not_success(tmp_path, memory):
    DeniedWrite.calls = 0
    planner = FixedPlanner([_write_step()], {"probe.write"})
    engine, sandbox = _engine(tmp_path, memory=memory, planner=planner,
                              capabilities=[DeniedWrite()])  # default policy: no probe:write
    try:
        goal = engine.submit_goal("write out.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        assert "permission.denied" in _event_kinds(engine, task.id)
        assert DeniedWrite.calls == 0
        assert not (sandbox / "out.txt").exists()
        if memory:
            episodes, _, guidance, beliefs = _knowledge(engine, "write out.txt")
            episode = next(e for e in episodes if e.task_id == task.id)
            assert episode.outcome == "denied"
            assert episode.authorization["denials"]
            assert [g.category for g in guidance] == ["avoid"]
            assert guidance[0].strategy == "defer"
            # a permission belief IS legitimate here: a genuine decision
            assert any("not permitted by current policy" in b.statement for b in beliefs)
            assert not any("achievable" in b.statement.lower() for b in beliefs)
    finally:
        engine.close()


def test_c04_denied_memory_cannot_authorize_a_later_attempt(tmp_path):
    """Authorization is re-evaluated from the live policy; memory is
    informational. Even a poisoned `prefer` cannot turn a denial into a run."""
    DeniedWrite.calls = 0
    planner = FixedPlanner([_write_step()], {"probe.write"})
    engine, sandbox = _engine(tmp_path, planner=planner, capabilities=[DeniedWrite()])
    try:
        first = engine.submit_goal("write out.txt")
        engine.run_goal(first.id)
        _poison_prefer(engine, capability="probe.write", action="apply", resource="out.txt")
        second = engine.submit_goal("write out.txt")
        final = engine.run_goal(second.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(second.id)[-1]
        assert task.status.value == "failed"
        assert DeniedWrite.calls == 0
        assert not (sandbox / "out.txt").exists()
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 5 - capability execution fails
# --------------------------------------------------------------------------


class Raising:
    name = "probe.raising"
    description = "always raises"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def execute(self, action, params):
        raise CapabilityError("tool unavailable")


@pytest.mark.parametrize("memory", [True, False])
def test_c05_capability_failure_is_not_success(tmp_path, memory):
    step = PlanStep(
        index=0, intent="probe", capability="probe.raising", action="get",
        scope="filesystem:read", params={"path": "notes.txt"},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )
    engine, _ = _engine(tmp_path, memory=memory, planner=FixedPlanner([step], {"probe.raising"}),
                        capabilities=[Raising()])
    try:
        goal = engine.submit_goal("probe the raising tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        if memory:
            episode = _assert_no_positive_knowledge(
                engine, task_id=task.id, capability="probe.raising", action="get",
                resource="notes.txt", description="probe the raising tool",
            )
            assert episode.outcome == "failed"
    finally:
        engine.close()


def test_c05_permission_belief_requires_an_authorization_decision(tmp_path):
    """Round rule: "A permission belief may only arise from a genuine
    authorization decision, not from a generic exception, network failure,
    timeout, or malformed result." Today the deriver labels EVERY `avoid`
    guidance - including an execution failure - "is not permitted by current
    policy"."""
    step = PlanStep(
        index=0, intent="probe", capability="probe.raising", action="get",
        scope="filesystem:read", params={"path": "notes.txt"},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )
    engine, _ = _engine(tmp_path, planner=FixedPlanner([step], {"probe.raising"}),
                        capabilities=[Raising()])
    try:
        goal = engine.submit_goal("probe the raising tool")
        engine.run_goal(goal.id)
        _, _, _, beliefs = _knowledge(engine, "probe the raising tool")
        assert not [b for b in beliefs if "not permitted by current policy" in b.statement]
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 6 - valid shape, unsuccessful HTTP status
# --------------------------------------------------------------------------


class FakeHttp:
    name = "probe.http"
    description = "returns a parsed HTTP response"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={"url": {"type": "string", "required": True}},
        default_verification={"policy": "http_status_ok", "args": {"min": 200, "max": 299}},
    )]

    def __init__(self, status):
        self.status = status

    def execute(self, action, params):
        return {"status": self.status, "body": "payload", "headers": {}}


def _http_step():
    return PlanStep(
        index=0, intent="fetch", capability="probe.http", action="get",
        scope="filesystem:read", params={"url": "https://example.invalid/x"},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
        max_attempts=1,
    )


@pytest.mark.parametrize("memory", [True, False])
def test_c06_error_status_is_not_success(tmp_path, memory):
    engine, _ = _engine(tmp_path, memory=memory, planner=FixedPlanner([_http_step()], {"probe.http"}),
                        capabilities=[FakeHttp(500)])
    try:
        goal = engine.submit_goal("fetch https://example.invalid/x")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        assert "verification.failed" in _event_kinds(engine, task.id)
        if memory:
            _assert_no_positive_knowledge(
                engine, task_id=task.id, capability="probe.http", action="get",
                resource="None", description="fetch https://example.invalid/x",
            )
    finally:
        engine.close()


def test_c06_success_status_is_still_success(tmp_path):
    engine, _ = _engine(tmp_path, planner=FixedPlanner([_http_step()], {"probe.http"}),
                        capabilities=[FakeHttp(200)])
    try:
        goal = engine.submit_goal("fetch https://example.invalid/x")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        episodes, _, _, _ = _knowledge(engine, "fetch https://example.invalid/x")
        assert next(e for e in episodes if e.task_id == task.id).outcome == "completed"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 7 - verification is unverifiable
# --------------------------------------------------------------------------


def test_c07_engine_never_succeeds_without_a_verification_policy(tmp_path):
    engine, sandbox = _engine(tmp_path)
    try:
        (sandbox / "notes.txt").write_text("present", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        for task in engine.goal_manager.task_history(goal.id):
            for step in task.steps:
                if step.status == StepStatus.SUCCEEDED:
                    assert step.verification is not None and step.verification.policy
        for episode in engine.memory.search_episodes(EpisodeFilter()):
            assert episode.verification["unverifiable"] == []
    finally:
        engine.close()


class ErrorShaped:
    """A capability that reports a failure as an ordinary, non-empty
    observation - the shape F04 found in the HTTP capability before
    `http_status_ok` existed."""

    name = "probe.errshape"
    description = "returns an error-shaped observation"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={},
        default_verification={"policy": "non_empty"},
    )]

    def execute(self, action, params):
        return {"error": "upstream: not found", "status": 404}


def _errshape_step():
    return PlanStep(
        index=0, intent="probe", capability="probe.errshape", action="get",
        scope="filesystem:read", params={}, verification=VerificationPolicy("non_empty"),
        max_attempts=1,
    )


def test_c07_structural_verification_is_not_verified_success_memory_on(tmp_path):
    """Round rule: "Do not rely solely on ... a non-empty result." With a
    structural-only policy (`non_empty` / `schema_keys`) an error-shaped
    observation passes, the goal COMPLETES, and memory gains `prefer`
    guidance plus an "achievable" belief."""
    engine, _ = _engine(tmp_path, planner=FixedPlanner([_errshape_step()], {"probe.errshape"}),
                        capabilities=[ErrorShaped()])
    try:
        goal = engine.submit_goal("probe the upstream tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        _assert_no_positive_knowledge(
            engine, task_id=task.id, capability="probe.errshape", action="get",
            resource="None", description="probe the upstream tool",
        )
    finally:
        engine.close()


def test_c07_a_policy_that_checks_nothing_is_not_verified_success(tmp_path):
    """`schema_keys` with an empty `keys` list verifies NOTHING (the engine
    computes `missing = []` and passes), yet the step SUCCEEDS, the goal
    COMPLETES and memory records a success."""
    step = PlanStep(
        index=0, intent="probe", capability="probe.errshape", action="get",
        scope="filesystem:read", params={},
        verification=VerificationPolicy("schema_keys", {}), max_attempts=1,
    )
    engine, _ = _engine(tmp_path, planner=FixedPlanner([step], {"probe.errshape"}),
                        capabilities=[ErrorShaped()])
    try:
        goal = engine.submit_goal("probe the upstream tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        _assert_no_positive_knowledge(
            engine, task_id=task.id, capability="probe.errshape", action="get",
            resource="None", description="probe the upstream tool",
        )
    finally:
        engine.close()


def test_c07_structural_verification_is_not_verified_success_memory_off(tmp_path):
    engine, _ = _engine(tmp_path, memory=False,
                        planner=FixedPlanner([_errshape_step()], {"probe.errshape"}),
                        capabilities=[ErrorShaped()])
    try:
        goal = engine.submit_goal("probe the upstream tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 8 - interrupted before execution
# --------------------------------------------------------------------------


@pytest.mark.parametrize("memory", [True, False])
def test_c08_interrupted_before_execution_is_not_success(tmp_path, memory):
    engine, sandbox = _engine(tmp_path, memory=memory)
    try:
        (sandbox / "notes.txt").write_text("present", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        task = engine.create_task(goal)
        task.steps = [_read_step()]
        engine.storage.save_task(task)          # planned, never run
    finally:
        engine.close()                          # the interruption

    engine, _ = _engine(tmp_path, memory=memory)
    try:
        assert engine.goal_manager.get_goal(goal.id).status.value != "completed"
        assert engine.storage.load_task(task.id).status != TaskStatus.COMPLETED
        if memory:
            assert engine.memory.search_episodes(EpisodeFilter()) == []
        # resume: only now may work happen
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.COMPLETED
        if memory:
            episodes = engine.memory.search_episodes(EpisodeFilter())
            assert [e.outcome for e in episodes if e.task_id == task.id] == ["completed"]
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 9 - a mutation becomes in-doubt after a crash
# --------------------------------------------------------------------------


class ExternalEffect:
    """Irreversible external effect with no lockable resource (the F10 shape)."""

    name = "probe.external"
    description = "irreversible external effect"
    actions = [ActionSpec(
        name="apply", description="apply", required_scope="probe:write", risk="low",
        side_effects="irreversible", reversible=False, idempotent=False, retry_safe=False,
        param_schema={"note": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, log: Path, hard_exit: bool = False):
        self.log = log
        self.hard_exit = hard_exit

    def execute(self, action, params):
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(params["note"] + "\n")
        if self.hard_exit:
            import os
            os._exit(CRASH_EXIT)       # a REAL crash, after the side effect
        return {"applied": True, "note": params["note"]}


def _external_step():
    return PlanStep(
        index=0, intent="external effect", capability="probe.external", action="apply",
        scope="probe:write", params={"note": "EFFECT"},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )


def _external_engine(root: Path, *, hard_exit: bool, memory: bool):
    policy = ResourcePolicy(allowed_scopes={"probe:write"}, boundaries={FS: RelativePathBoundary()},
                            risk_deny=set(), risk_approve=set())
    capability = ExternalEffect(root / "effects.log", hard_exit=hard_exit)
    planner = FixedPlanner([_external_step()], {"probe.external"})
    if not memory:
        engine, _ = _engine(root, memory=False, planner=planner, policy=policy,
                            capabilities=[capability], db="arion.db")
        return engine
    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        root / "arion.db", sandbox, planner=planner, policy=policy,
        approval_handler=AutoApproveHandler(), model_config=OFFLINE,
    )
    engine.registry.register(capability)
    return engine


_CHILD = """
import sys
from pathlib import Path
sys.path.insert(0, {repo!r})
import importlib
mod = importlib.import_module("tests.test_round21_outcome_truth")
mod._crash_child(Path({root!r}), {memory!r})
"""


def _crash_child(root: Path, memory: bool) -> None:
    engine = _external_engine(root, hard_exit=True, memory=memory)
    goal_id = (root / "goal-id.txt").read_text(encoding="utf-8")
    engine.run_goal(goal_id)
    raise AssertionError("child should have died inside the capability")
def _assert_step_is_fenced_in_doubt(step) -> None:
    """Semantic form of the round-2.1 wording assertion.

    The original gate asserted the exact substring ``"recovery required"`` in
    the step's error text. That is an implementation wording, not the
    contract: a tree that fences the step with a different message (Agent 3's
    and Agent 10's candidates do) satisfies the contract and failed the gate.
    The contract is: the interrupted mutation is terminal, it is NOT a success,
    and - where the tree persists a step outcome - that outcome is IN_DOUBT.
    """
    assert step.status != StepStatus.SUCCEEDED, step.status
    outcome = getattr(step, "outcome", None)
    assert outcome in (None, "in_doubt"), (
        f"an interrupted mutation was recorded with outcome {outcome!r}")



@pytest.mark.parametrize("memory", [True, False])
def test_c09_in_doubt_mutation_is_never_success(tmp_path, memory):
    engine = _external_engine(tmp_path, hard_exit=False, memory=memory)
    goal = engine.submit_goal("external effect once")
    (tmp_path / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    engine.close()

    repo = Path(__file__).resolve().parent.parent
    child = subprocess.run(
        [sys.executable, "-c", _CHILD.format(repo=str(repo), root=str(tmp_path), memory=memory)],
        capture_output=True, text=True, timeout=120, cwd=str(repo),
    )
    assert child.returncode == CRASH_EXIT, child.stdout[-2000:] + child.stderr[-2000:]
    assert (tmp_path / "effects.log").read_text(encoding="utf-8").splitlines() == ["EFFECT"]

    engine = _external_engine(tmp_path, hard_exit=False, memory=memory)
    try:
        from datetime import datetime, timedelta, timezone
        future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        engine.storage.reclaim_expired(now=future)
        engine.storage.reclaim_expired(now=future, resource_kind="arion:goal-run", resource=goal.id)
        engine.scheduler_registry.reclaim_stale(now=future)

        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        # the effect is never repeated and never reported as safely completed
        assert (tmp_path / "effects.log").read_text(encoding="utf-8").splitlines() == ["EFFECT"]
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        _assert_step_is_fenced_in_doubt(task.steps[0])
        assert [r for r in engine.recovery_store.list_recoveries()
                if r.status == RecoveryStatus.REQUIRED]
        if memory:
            episodes = engine.memory.search_episodes(EpisodeFilter())
            assert not [e for e in episodes if e.outcome in ("completed", "recovered")]
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 10 - repeated attempts produce conflicting observations
# --------------------------------------------------------------------------


class Flaky:
    """Attempt 1 returns an empty observation, attempt 2 a non-empty one
    (or, with ``always_empty``, every attempt returns a different observation
    that still fails the declared policy)."""

    name = "probe.flaky"
    description = "observations differ between attempts"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={}, default_verification={"policy": "non_empty"},
    )]

    def __init__(self, always_empty=False):
        self.always_empty = always_empty
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        if self.always_empty:
            return {"attempt": self.calls}
        return {} if self.calls == 1 else {"content": "second attempt"}


def _flaky_step(policy="non_empty", args=None):
    return PlanStep(
        index=0, intent="probe", capability="probe.flaky", action="get",
        scope="filesystem:read", params={}, verification=VerificationPolicy(policy, args or {}),
        max_attempts=2,
    )


def test_c10_last_attempt_decides_and_the_conflict_is_auditable(tmp_path):
    capability = Flaky()
    engine, _ = _engine(tmp_path, planner=FixedPlanner([_flaky_step()], {"probe.flaky"}),
                        capabilities=[capability])
    try:
        goal = engine.submit_goal("probe the flaky tool")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.SUCCEEDED]
        assert task.steps[0].attempts == 2 and capability.calls == 2
        kinds = _event_kinds(engine, task.id)
        # the conflicting first observation is visible in the audit trail ...
        assert kinds.index("verification.failed") < kinds.index("verification.passed")
        # ... but the episode keeps only the final verdict (documented gap)
        episode = next(e for e in engine.memory.search_episodes(EpisodeFilter())
                       if e.task_id == task.id)
        assert episode.outcome == "completed"
        assert episode.actions[0]["attempts"] == 2
    finally:
        engine.close()


@pytest.mark.parametrize("memory", [True, False])
def test_c10_conflicting_failed_attempts_never_become_success(tmp_path, memory):
    # every attempt returns a DIFFERENT observation, and every one of them
    # fails the declared policy (no "content" key)
    engine, _ = _engine(tmp_path, memory=memory,
                        planner=FixedPlanner(
                            [_flaky_step("schema_keys", {"keys": ["content"]})], {"probe.flaky"}),
                        capabilities=[Flaky(always_empty=True)])
    try:
        goal = engine.submit_goal("probe the flaky tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        assert task.steps[0].attempts == 2
        if memory:
            _assert_no_positive_knowledge(
                engine, task_id=task.id, capability="probe.flaky", action="get",
                resource="None", description="probe the flaky tool",
            )
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 11 - false guidance already exists in memory
# --------------------------------------------------------------------------


def _legacy_poisoned_episode():
    """An episode as the PRE-FIX code stored it: outcome `completed` for a
    task whose required read was skipped, with no `verification["skipped"]`
    key (that key did not exist then)."""
    return Episode(
        episode_id=new_id("ep"), task_id="task_legacy", goal_id="goal_legacy",
        goal="read notes.txt",
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                       "action": "read", "status": "skipped", "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": "skipped", "attempts": 0}],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                    "resource_kind": "path", "resource": "notes.txt",
                    "resource_fingerprint": "legacy", "resource_redacted": False,
                    "status": "skipped"}],
        outcome="completed",
        verification={"passed": [], "failed": [], "policies": {"0": "non_empty"},
                      "unverifiable": []},
        failures=[], authorization={"denials": [], "approvals_required": False},
        recovery={"resumed": False, "plan_only_resume": False},
        tags=["filesystem.read", "outcome:completed"], importance=0.5,
        created_at=utcnow(), updated_at=utcnow(),
    )


def _poison_prefer(engine, *, capability, action, resource):
    episode = _legacy_poisoned_episode()
    episode.resources[0].update({"capability": capability, "action": action,
                                 "resource": resource})
    episode.plan_summary[0].update({"capability": capability, "action": action})
    episode.actions[0].update({"capability": capability, "action": action})
    engine.memory.record_episode(episode)
    return episode


def test_c11_legacy_poisoned_episode_yields_no_positive_guidance(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        _poison_prefer(engine, capability="filesystem.read", action="read", resource="notes.txt")
        _, _, guidance, _ = _knowledge(engine, "read notes.txt")
        assert not [g for g in guidance if g.category == "prefer"]
    finally:
        engine.close()
    engine, _ = _engine(tmp_path)          # restart: the poison must stay neutralized
    try:
        _, _, guidance, _ = _knowledge(engine, "read notes.txt")
        assert not [g for g in guidance if g.category == "prefer"]
    finally:
        engine.close()


def test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        episode = _legacy_poisoned_episode()
        engine.memory.record_episode(episode)
        engine.cognition.persist_belief(Belief(
            belief_id=new_id("belief"), category="semantic",
            statement="filesystem.read/read on 'notes.txt' is achievable",
            confidence=0.9, importance=0.5,
            provenance={"episode_ids": [episode.episode_id], "reflection_ids": [],
                        "guidance_ids": []},
            source="deterministic", created_at=utcnow(), updated_at=utcnow(),
        ))
        beliefs = list(engine.cognition.snapshot().beliefs or [])
        assert not [b for b in beliefs if "achievable" in b.statement.lower()]
        strategy = StrategySelector().select(
            "what is on notes.txt", beliefs,
            {"registered_capabilities": {"value": engine.registry.list()}}, guidance=[],
        )
        assert strategy.name != "capability_verified"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# case 12 - a later success genuinely validates a previously failed objective
# --------------------------------------------------------------------------


def test_c12_later_genuine_success_is_recorded_as_positive_knowledge(tmp_path):
    """Positive control: a real, verified success after an earlier failure
    does produce `prefer` guidance and an "achievable" belief."""
    engine, sandbox = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)                       # fails: the file is absent
        (sandbox / "notes.txt").write_text("now present", encoding="utf-8")
        second = engine.submit_goal("read notes.txt")
        task = engine.create_task(second)              # direct task: no guidance transform
        task.steps = [_read_step()]
        engine.storage.save_task(task)
        assert engine.run_task(task.id).status == TaskStatus.COMPLETED
        _, _, guidance, beliefs = _knowledge(engine, "read notes.txt")
        assert any(g.category == "prefer" and g.resource == "notes.txt" for g in guidance)
        assert any("achievable" in b.statement.lower() and "notes.txt" in b.statement
                   for b in beliefs)
    finally:
        engine.close()


def test_c12_later_success_corrects_the_earlier_avoid(tmp_path):
    """Acceptance criterion 2: corrected knowledge improves future decisions.
    After a genuine, verified success on the same resource, the earlier
    failure-derived `avoid` must no longer block a goal that asks for it."""
    engine, sandbox = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)                       # fails: the file is absent
        (sandbox / "notes.txt").write_text("now present", encoding="utf-8")
        second = engine.submit_goal("read notes.txt")
        task = engine.create_task(second)
        task.steps = [_read_step()]
        engine.storage.save_task(task)
        assert engine.run_task(task.id).status == TaskStatus.COMPLETED

        third = engine.submit_goal("read notes.txt")
        final = engine.run_goal(third.id)
        assert final.status.value == "completed"
        assert [s.status for s in engine.goal_manager.task_history(third.id)[-1].steps] == [
            StepStatus.SUCCEEDED
        ]
    finally:
        engine.close()


def test_c12_without_memory_the_corrected_world_completes(tmp_path):
    """The block in the gate above is memory-derived: with memory disabled the
    same corrected world completes normally."""
    engine, sandbox = _engine(tmp_path, memory=False)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)                       # fails: the file is absent
        (sandbox / "notes.txt").write_text("now present", encoding="utf-8")
        again = engine.submit_goal("read notes.txt")
        final = engine.run_goal(again.id)
        assert final.status.value == "completed"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# gate registry
# --------------------------------------------------------------------------


# gate registry
# --------------------------------------------------------------------------
#
# Every gate that was confirmed as a defect and is now fixed has no xfail
# marker: its test is an ordinary permanent regression test that must pass.
# A gate leaves the registry only together with its fix; the registry check
# below keeps the mapping between gate ids and tests exact.


def test_every_registered_gate_has_a_strict_xfail_test():
    """ROUND21: no unfixed gate is left, and every fixed gate is pinned by a
    real (non-xfail) test of its own."""
    import inspect
    module = sys.modules[__name__]
    source = inspect.getsource(module)
    xfailed = {name for name, obj in vars(module).items()
               if name.startswith("test_")
               and getattr(obj, "pytestmark", ())
               and any(m.name == "xfail" for m in obj.pytestmark)}
    assert not xfailed, f"gates still marked xfail: {sorted(xfailed)}"
    assert not ROUND21_UNFIXED_GATES, f"ROUND21_UNFIXED_GATES is not empty"
    for gate, tests in ROUND21_FIXED_GATES.items():
        assert tests, gate
        for name in tests:
            assert callable(getattr(module, name, None)), f"{gate}: missing {name}"
            assert name not in xfailed, f"{gate}: {name} is still xfail"
            assert f"def {name}(" in source, f"{gate}: {name} is not defined here"

