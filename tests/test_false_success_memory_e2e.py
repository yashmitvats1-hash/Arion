"""End-to-end regression gate: false success and memory reliability.

Central question (central integration round, 2026-12-03):

    Can Arion incorrectly believe it completed a task, retain that belief,
    and then make future decisions based on it?

Independent investigation at baseline `8e490ef` answers **yes**, through
four paths, each re-derived from source here and re-executed by this file
(NOT copied from another agent's report):

* F01 — a rename goal with no move capability plans a READ (planner
  fallback regex, `intelligence/planner.py`); the goal completes with the
  postcondition unmet; the episode outcome is `completed` and the
  deterministic reflection records the false lesson "Goal ... is achievable"
  at confidence `high`; the derived belief and the `succeeded` strategy
  outcome row then feed FUTURE decisions (success-preference layer,
  `cognition/strategy.py`).
* F03 — a required read that fails is skipped on the next long-horizon
  cycle via memory guidance (`memory/guidance.py` strategy 3); the engine
  treats "every step handled" (skipped counts) as COMPLETED
  (`orchestration/engine.py` completion branch); the progress evaluator
  counts skipped as handled (`cognition/progress.py` rule 8) and completes
  the GOAL with zero capability executions.
* F04 — an HTTP 500 passes `schema_keys ["status","body"]` shape-only
  verification and completes as a successful fetch.
* F12 — a tool returning NaN/Infinity passes `non_empty`, completes, and
  the non-finite values persist through SQLite.

These four are the issue #18 audit findings F01/F03/F04/F12 (audit branch
PR #21, unfixed at baseline; tracked for remediation by issue #22). This
file is intentionally COMPLEMENTARY to PR #21's
`tests/test_issue18_audit_regressions.py` (per-finding probe gates): it
proves the cross-layer RETENTION chain — task -> episode -> reflection ->
guidance/belief -> strategy outcome -> future decision — through the real
bootstrap-wired engine + memory + cognition, which per-finding unit gates
do not cover.

Structure
---------
Part A (hard invariants that HOLD at baseline): denied, failed, and
unverifiable-mutation work must never become success or trusted knowledge.
Ordinary passing tests — any future regression FAILS the suite here first.

Part B (target invariants currently VIOLATED): marked `xfail(strict=True)`
per the issue #23 operating pattern — "do not treat an xfail as a product
pass". When a fix lands, the test XPASSes, strict mode reports a FAILURE,
and the marker must be converted to a hard gate in the fixing PR. An xfail
below is a defect record, never a green light.

No production capability, policy, authorization, verification, or memory
code is changed by this file. Test-only probe capabilities/planners are
registered inside the tests and never leave them (issue #18 constraint:
audit-first, no new autonomy).
"""

from __future__ import annotations

import copy
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import ActionSpec
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.memory.guidance import build_guidance_for_episode
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, TaskStatus, VerificationPolicy

FS = "filesystem:path"

# Deterministic, offline wiring (ADR-008): no provider env, no fallback,
# no model reflection. Identical discipline to the conftest suite.
OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)


def _status(value) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _build(tmp_path: Path, *, planner=None, policy=None, sandbox: Path | None = None):
    """Bootstrap-wired engine (memory + cognition ON), disposable DB + sandbox."""
    sb = sandbox if sandbox is not None else (tmp_path / "sandbox")
    sb.mkdir(parents=True, exist_ok=True)
    return build_engine(
        tmp_path / "arion-e2e.db",
        sb,
        planner=planner,
        policy=policy,
        model_config=OFFLINE_MODEL_CONFIG,
    )


class _FixedPlanner:
    """Test-only step proposer; never registered as a production capability."""

    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps: list[PlanStep], required: set[str]):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _beliefs_for(ep, ref):
    """The deterministic cognition chain: episode+reflection -> guidance -> beliefs."""
    if ep is None:
        return []
    guidance = build_guidance_for_episode(ep, ref)
    return DeterministicBeliefDeriver().derive(
        [ep], [ref] if ref is not None else [], [guidance] if guidance is not None else []
    )


def _no_succeeded_outcome(engine, goal_id) -> bool:
    return not any(
        r.get("outcome") == "succeeded"
        for r in engine.goal_manager.strategy_outcomes(goal_id)
    )


# ---------------------------------------------------------------------------
# Part A — hard invariants that HOLD at baseline (ordinary passing tests)
# ---------------------------------------------------------------------------


def test_denied_work_never_becomes_success_or_trusted_knowledge(tmp_path):
    """DENIED work (authorization) must stay denied everywhere downstream.

    Chain asserted end-to-end: policy DENY -> task FAILED (never COMPLETED)
    -> no task.completed event -> episode outcome `denied` -> reflection
    claims an authorization block, never achievability -> guidance category
    `avoid`, never `prefer` -> no `achievable` belief derived -> no
    `succeeded` strategy-outcome row -> the denied side effect never occurs.
    """
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read"},  # write scope deliberately NOT allowed
        boundaries={FS: RelativePathBoundary()},
    )
    step = PlanStep(
        index=0, intent="write report", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": "report.txt", "content": "DENIED-PAYLOAD"},
        verification=VerificationPolicy("non_empty"),
    )
    sandbox = tmp_path / "sandbox"
    engine = _build(tmp_path, planner=_FixedPlanner([step], {"filesystem.write"}),
                    policy=policy, sandbox=sandbox)
    try:
        goal = engine.submit_goal("write a report to report.txt")
        final = engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        kinds = [e.kind for e in engine.storage.list_events(task.id)]

        # task level: denied, never completed
        assert task.status == TaskStatus.FAILED
        assert _status(final.status) != "completed"
        assert "permission.denied" in kinds
        assert "task.completed" not in kinds

        # memory level: the episode is a denial record, not a success
        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None
        assert ep.outcome == "denied"
        ref = engine.memory.get_reflection(ep.reflection_id) if ep.reflection_id else None
        assert ref is not None
        assert "authorization" in ref.lesson.lower()
        assert "achievable" not in ref.lesson.lower()

        # cognition level: avoid guidance, no achievability belief
        guidance = build_guidance_for_episode(ep, ref)
        assert guidance is not None
        assert guidance.category == "avoid"
        beliefs = _beliefs_for(ep, ref)
        assert not any("achievable" in b.statement for b in beliefs)

        # future decisions: no succeeded outcome row may prefer this path
        assert _no_succeeded_outcome(engine, goal.id)

        # the world: the denied write never happened
        assert not (sandbox / "report.txt").exists()
    finally:
        engine.close()


def test_failed_work_never_becomes_success_or_trusted_knowledge(tmp_path, sandbox):
    """FAILED work (execution) must stay failed everywhere downstream.

    Single long-horizon cycle only: a required read of an ABSENT file fails;
    the episode must record `failed` with bounded failure evidence; the
    reflection must not claim achievability; guidance must be `avoid`; no
    `achievable` belief; no `succeeded` strategy outcome. (The memory-guided
    SKIP that F03 later derives from exactly such an episode is Part B.)
    """
    absent = "absent_part_a_notes.txt"
    assert not (sandbox / absent).exists()
    engine = _build(tmp_path, sandbox=sandbox)
    try:
        goal = engine.submit_goal(f"read {absent}")
        engine.run_goal(goal.id)  # cycle 1 only — the failing cycle
        task = engine.goal_manager.task_history(goal.id)[-1]
        kinds = [e.kind for e in engine.storage.list_events(task.id)]

        assert task.status == TaskStatus.FAILED
        assert _status(engine.goal_manager.get_goal(goal.id).status) != "completed"
        assert "task.completed" not in kinds

        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None
        assert ep.outcome == "failed"
        assert ep.failures, "failure evidence must be recorded (bounded)"
        ref = engine.memory.get_reflection(ep.reflection_id) if ep.reflection_id else None
        assert ref is not None
        assert "achievable" not in ref.lesson.lower()

        guidance = build_guidance_for_episode(ep, ref)
        assert guidance is not None
        assert guidance.category == "avoid"
        beliefs = _beliefs_for(ep, ref)
        assert not any("achievable" in b.statement for b in beliefs)
        assert _no_succeeded_outcome(engine, goal.id)
    finally:
        engine.close()


def test_unverifiable_mutation_is_refused_before_any_side_effect(tmp_path):
    """UNVERIFIABLE mutations must be refused before they ever run (ADR-060 D5).

    A test-only mutating capability that declares NO default_verification,
    driven by a plan step whose policy is unusable, must be refused at
    normalization: `verification.refused` event, step FAILED, task never
    COMPLETED, no `capability.executed` / `mutation.*` event at all, the side
    effect must never occur, and the memory/cognition chain must retain no
    success (episode not `completed`, no `achievable` belief, no `succeeded`
    strategy outcome).

    Trigger choice is deliberate, and the investigation itself produced a
    finding. The first version of this test proposed a step that simply
    carried NO verification policy; the mutation EXECUTED and the task
    COMPLETED — the D5 guard silently did not engage. Root cause: the guard
    is keyed on the `verification_absent` provenance flag, which only
    `PlanStep.from_dict` sets, while `PlanStep.to_dict` serializes the
    dataclass default (`non_empty`) as if it were an explicit request and
    drops the flag (`tests/test_verification_authority.py::
    test_verification_absent_is_not_serialized` pins that). A missing
    verification therefore cannot survive the plan/task persistence boundary
    as "missing": at execution time it rehydrates as explicit `non_empty`,
    which D5 HONOURS for mutations. The guard only engages end-to-end for a
    policy that serializes as unusable (unknown/invalid) — the trigger below,
    matching `tests/test_verification_engine_authority.py`. Every shipped
    planner sets verification explicitly, so this is unreachable via
    production planners today; it is recorded in the integration report as a
    defense-in-depth gap (new finding, not an issue #18 finding) for the
    coordinator, NOT silently absorbed here.
    """

    class _UnverifiedMutation:
        name = "probe.unverified_mutation_e2e"
        description = "test-only mutating capability WITHOUT verification defaults"
        actions = [
            ActionSpec(
                name="write",
                description="test-only probe mutation",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                reversible=False,
                retry_safe=False,
                resource_kind=FS,
                resource_param="path",
                param_schema={
                    "path": {"type": "string", "required": True},
                    "content": {"type": "string", "required": True},
                },
                # deliberately NO default_verification -> fail closed (ADR-060 D5)
            )
        ]

        def __init__(self, root: Path):
            self.root = root

        def execute(self, action, params):
            (self.root / params["path"]).write_text(params["content"], encoding="utf-8")
            return {"written": True, "path": params["path"]}

    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        boundaries={FS: RelativePathBoundary()},
    )
    step = PlanStep(
        index=0, intent="unverified mutation", capability="probe.unverified_mutation_e2e",
        action="write", scope="filesystem:write",
        params={"path": "probe.txt", "content": "SHOULD-NOT-HAPPEN"},
        verification=VerificationPolicy("made_up_policy"),  # unusable: unknown
    )
    sandbox = tmp_path / "sandbox"
    engine = _build(
        tmp_path,
        planner=_FixedPlanner([step], {"probe.unverified_mutation_e2e"}),
        policy=policy,
        sandbox=sandbox,
    )
    try:
        engine.registry.register(_UnverifiedMutation(sandbox))
        goal = engine.submit_goal("perform an unverified mutation")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        kinds = [e.kind for e in engine.storage.list_events(task.id)]

        assert "verification.refused" in kinds
        assert task.steps[0].status.value == "failed"
        assert task.status == TaskStatus.FAILED
        assert "capability.executed" not in kinds
        assert not any(k.startswith("mutation.") for k in kinds)
        assert not (sandbox / "probe.txt").exists()  # the mutation never happened
        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is None or ep.outcome != "completed"
        assert _no_succeeded_outcome(engine, goal.id)
    finally:
        engine.close()


# ---------------------------------------------------------------------------
# Part B — target invariants currently VIOLATED at baseline `8e490ef`
# (issue #18 findings F01/F03/F04/F12; strict-xfail defect records)
# ---------------------------------------------------------------------------


@pytest.mark.xfail(
    reason=(
        "Issue #18 F03 (unfixed at baseline 8e490ef): a memory-guided skip of a "
        "required failed step completes the goal with ZERO capability executions, "
        "records a 'completed' episode + high-confidence 'achievable' reflection, "
        "and writes a 'succeeded' strategy-outcome row — skipped work becomes "
        "validated success AND trusted knowledge. strict gate: convert to a hard "
        "test in the fixing PR (issue #23 operating pattern); an xfail is a "
        "defect record, never a product pass."
    ),
    strict=True,
)
def test_memory_guided_skip_cannot_complete_goal_with_zero_executions(tmp_path, sandbox):
    """F03 end-to-end: failed read -> guidance skip -> 'completed' goal."""
    absent = "absent_e2e_notes.txt"
    assert not (sandbox / absent).exists()
    engine = _build(tmp_path, sandbox=sandbox)
    try:
        goal = engine.submit_goal(f"read {absent}")
        engine.run_goal(goal.id)  # cycle 1: the required read fails
        final = engine.run_goal(goal.id)  # cycle 2: memory guidance consults
        tasks = engine.goal_manager.task_history(goal.id)
        last = tasks[-1]
        executions = sum(
            e.kind == "capability.executed"
            for e in engine.storage.list_events(last.id)
        )
        goal_completed = _status(final.status) == "completed"
        ep = engine.memory.get_episode_by_task(last.id)
        ref = engine.memory.get_reflection(ep.reflection_id) if ep and ep.reflection_id else None

        # TARGET INVARIANT: a goal whose only work was skipped because it
        # previously FAILED, with the postcondition still unmet and zero
        # executions, must not be recorded as completed success anywhere in
        # the retention chain (goal -> episode -> reflection -> strategy).
        assert not (
            goal_completed and executions == 0 and not (sandbox / absent).exists()
        ), f"goal completed with zero executions (goal={_status(final.status)}, exec={executions})"
        assert ep is None or not (
            ep.outcome == "completed" and executions == 0
        ), "skip-only episode recorded as 'completed' success"
        assert ref is None or not (
            ref.confidence == "high" and "achievable" in ref.lesson.lower() and executions == 0
        ), "high-confidence false lesson retained in memory"
        assert _no_succeeded_outcome(engine, goal.id), (
            "'succeeded' strategy outcome written from a zero-execution skip"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    reason=(
        "Issue #18 F01 (unfixed at baseline 8e490ef): a rename goal with no move "
        "capability plans a READ; the goal/task COMPLETE with the postcondition "
        "unmet; the episode is 'completed', the reflection is high-confidence "
        "'achievable', and the belief + 'succeeded' strategy outcome feed future "
        "decisions — false success learned as reliable knowledge. strict gate: "
        "convert in the fixing PR (issue #23 pattern)."
    ),
    strict=True,
)
def test_read_cannot_satisfy_rename_postcondition(tmp_path, sandbox):
    """F01 end-to-end: read 'completes' a rename goal; memory learns it."""
    (sandbox / "source_e2e.txt").write_text("keep me", encoding="utf-8")
    engine = _build(tmp_path, sandbox=sandbox)
    try:
        goal = engine.submit_goal("rename source_e2e.txt to target_e2e.txt")
        final = engine.run_goal(goal.id)
        goal_completed = _status(final.status) == "completed"
        target_exists = (sandbox / "target_e2e.txt").exists()
        task = engine.goal_manager.task_history(goal.id)[-1]
        ep = engine.memory.get_episode_by_task(task.id)
        ref = engine.memory.get_reflection(ep.reflection_id) if ep and ep.reflection_id else None
        beliefs = _beliefs_for(ep, ref)

        # TARGET INVARIANT: an unmet postcondition must never be recorded as
        # validated success, and the retention chain must not preserve the
        # false success as trusted knowledge.
        assert not (goal_completed and not target_exists), (
            "rename goal completed with postcondition unmet"
        )
        assert ep is None or not (
            ep.outcome == "completed" and not target_exists
        ), "false-success episode retained"
        assert ref is None or not (
            ref.confidence == "high" and not target_exists
        ), "high-confidence false lesson retained"
        assert not any(
            "achievable" in b.statement and "rename" in b.statement.lower()
            for b in beliefs
        ), "'achievable' belief derived about a rename that never happened"
        assert _no_succeeded_outcome(engine, goal.id), (
            "'succeeded' strategy outcome for an unmet rename postcondition"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    reason=(
        "Issue #18 F04 (unfixed at baseline 8e490ef): HTTP 500 passes shape-only "
        "schema_keys verification and the goal completes as a successful fetch — "
        "unverified/failed work becomes validated success. strict gate: convert "
        "in the fixing PR (issue #23 pattern)."
    ),
    strict=True,
)
def test_http_500_cannot_verify_as_successful_fetch(tmp_path):
    """F04 end-to-end: a 500 must never complete as a successful fetch."""
    url = "https://e2e-500.example.invalid/data"
    transport = FakeTransport({url: HttpResponse(status=500, body="upstream failure")})
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={FS: RelativePathBoundary(), "url": UrlBoundary({url})},
    )
    engine = _build(tmp_path, policy=policy)
    try:
        engine.registry.register(HttpGetCapability(transport=transport))
        goal = engine.submit_goal(f"fetch {url}")
        final = engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        result = (task.steps[0].result or {}) if task.steps else {}
        http_status = result.get("status")
        completed = _status(final.status) == "completed"
        ep = engine.memory.get_episode_by_task(task.id)

        # TARGET INVARIANT: a non-2xx outcome must never be recorded as a
        # validated successful fetch, in the goal state or in memory.
        assert not (completed and http_status == 500), "HTTP 500 completed as success"
        assert ep is None or not (
            ep.outcome == "completed" and http_status == 500
        ), "false-success fetch episode retained"
    finally:
        engine.close()


@pytest.mark.xfail(
    reason=(
        "Issue #18 F12 (unfixed at baseline 8e490ef): a tool returning NaN/"
        "Infinity passes non_empty verification, the goal completes, and the "
        "non-finite values persist through SQLite — broken observation becomes "
        "validated success and durable knowledge. strict gate: convert in the "
        "fixing PR (issue #23 pattern)."
    ),
    strict=True,
)
def test_non_finite_observation_cannot_complete_or_persist(tmp_path):
    """F12 end-to-end: non-finite tool output must not complete or persist."""
    capability_name = "probe.nan_e2e"

    class _NanProbe:
        name = capability_name
        description = "test-only hostile read tool returning non-finite values"
        actions = [
            ActionSpec(
                name="read",
                description="test-only probe read",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                default_verification={"policy": "non_empty"},
            )
        ]

        def execute(self, action, params):
            return {"content": float("nan"), "inf": float("inf")}

    step = PlanStep(
        index=0, intent="nan read", capability=capability_name, action="read",
        scope="filesystem:read", params={},
        verification=VerificationPolicy("non_empty"),
    )
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read"}, boundaries={FS: RelativePathBoundary()}
    )
    engine = _build(tmp_path, planner=_FixedPlanner([step], {capability_name}), policy=policy)
    try:
        engine.registry.register(_NanProbe())
        goal = engine.submit_goal("read the non-finite probe output")
        final = engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        loaded = engine.storage.load_task(task.id)
        result = (loaded.steps[0].result or {}) if loaded and loaded.steps else {}
        persisted_non_finite = any(
            isinstance(v, float) and (math.isnan(v) or math.isinf(v))
            for v in result.values()
        )
        completed = _status(final.status) == "completed"

        # TARGET INVARIANT: an observation that violates the finite-JSON
        # contract must not complete as success nor persist as knowledge.
        assert not completed, "non-finite observation completed as success"
        assert not persisted_non_finite, "non-finite value persisted through SQLite"
    finally:
        engine.close()
