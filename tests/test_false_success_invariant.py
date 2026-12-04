"""END-TO-END FALSE-SUCCESS INVARIANT (central integration review, 2026-12-03).

The invariant
-------------
Skipped, denied, failed or unverified work must never become

  (a) validated success  - a COMPLETED task or goal, or a ``completed`` episode;
  (b) reliable knowledge - ``prefer`` guidance, an "is achievable" belief, or a
                           reflection that says the goal is achievable.

Every scenario runs through the REAL engine, REAL SQLite stores, the
deterministic planner and the real memory/cognition loop. No LLM is involved
(ADR-008), and no production code or existing test is modified by this file.

Status on the reviewed baseline (main@77dad38)
-------------------------------------------
Production code on ``main@77dad38`` is identical to ``8e490ef`` (PR #21 added
docs, scripts and tests only), so every result below is unchanged.

HOLDS today (these tests pass):

  * denied work            -> task FAILED, episode ``denied``, no success knowledge
  * failed work            -> task FAILED, episode ``failed``, no success knowledge
  * verification failure   -> step FAILED, task FAILED, no success knowledge
  * unknown policy         -> fails closed
  * unconfirmed mutation   -> step FAILED, recovery REQUIRED, no success knowledge
  * registry default       -> outranks a shape-only policy the plan asked for
  * resolver seam          -> mutating action + no policy + no default = refusal
  * partially skipped plan -> ``prefer`` names only an executed resource

VIOLATED today (marked ``xfail(strict=True)``; each fails now and will report
XPASS the moment the behaviour changes, at which point the marker must be
removed and the assertion becomes a permanent regression test):

  GAP-1  A plan whose steps are ALL skipped reaches task COMPLETED.
  GAP-2  That skipped run yields a ``completed`` episode, a ``prefer`` guidance
         entry for a resource that was never executed, an "is achievable"
         belief, and an "achievable" lesson - retained across a restart and
         visible to the next planning context. The partial case is violated
         too whenever no SUCCEEDED step declares a resource: the completed
         branch then falls back to the first DECLARED resource, which may be
         a skipped step's.
  GAP-3  A goal whose latest plan has skipped steps is COMPLETED at progress 1.0,
         and the plan that executed nothing is written to ``strategy_outcomes``
         as ``succeeded`` - the evidence ``StrategySelector``'s preference
         layer treats as a success.
  GAP-4  A read-only step that carried no verification policy of its own is
         verified by the historical ``non_empty`` default, which only checks
         that the observation MAPPING is non-empty (an empty file passes), and
         is not recorded as ``unverifiable`` in the episode.
  GAP-5  A custom MUTATING capability whose ActionSpec declares no
         ``default_verification`` executes a step that carried no policy of
         its own under the shape-only ``non_empty`` default. The ADR-060 D5
         fail-closed branch is reachable only for stored plans that literally
         omit the verification key, because ``PlanStep`` defaults to
         ``non_empty`` and ``to_dict`` always serialises a policy.

GAP-4 encodes one reading of ADR-060 D9 (the episode's ``unverifiable`` list
exists so that "executed" is never silently equated with "achieved"). Whether a
shape-only default counts as verification is a decision for the owners of
ADR-060; this test states the stricter reading so the decision is explicit.

Note on conflicts: ``tests/test_step_skipped.py`` and
``tests/test_replanning.py::test_step_skipped_within_goal_plan`` currently
assert the OPPOSITE of GAP-1..GAP-3 (all-skipped completes; skipped counts as
handled for goal completion). Any fix must update those tests deliberately.

Corrections (2026-12-04, Round 2.1 re-check)
--------------------------------------------
Two defects in this file were found while running it against
``arena/37d122c8-arion`` and are fixed here. Neither changes the result on the
baseline (still 9 passed / 11 strict xfailed, each failing on its intended
assertion - verified with ``--runxfail``).

  * ``_sandbox()`` called ``root.mkdir()`` without ``exist_ok=True``, so the
    second engine in the restart test raised ``FileExistsError`` before it
    reached its assertion. The restart test was therefore an xfail on EVERY
    tree for a setup reason. It now fails on the baseline for the intended
    reason and passes on PR #29 ``2b20fc7``, PR #30 ``113b788`` and
    ``arena/37d122c8-arion`` ``79d2a67``.
  * ``_assert_no_success_knowledge()`` tested for the substring "achievable",
    which also matches the honest lesson "do not treat as proven achievable".
    It now uses ``ACHIEVABLE_CLAIM`` ("is/are/was/were [proven|still|now|
    already] achievable").

Per-head results: ``docs/integration-review/round-2.1-recheck.md``.

Round 2.2 (2026-12-04): the fifteen required regression cases
------------------------------------------------------------
The file is now the acceptance oracle for the directive's fifteen cases. The
case -> test table is at the start of the Round 2.2 section below. On the
current baseline the result is **12 passed, 23 xfailed (strict)**; the two new
controls (case 8, case 13 with memory disabled) and the denial control pass,
and every other new test fails on its intended assertion (checked with
``--runxfail``).

Two of the new tests need a word of caution:

  * ``test_case03_...`` names the canonical field ``required`` (the name six
    of the Round 2.1 proposals use). A fix that chooses another name must
    update this test deliberately.
  * ``test_case07_...`` encodes the stricter reading of ADR-060 D9, like
    GAP-4. If the owners rule that a shape-only default is verification, the
    two markers must be removed together.

The strict markers are conversion signals, not a permanent state: the commit
that fixes a defect removes its marker, and the test then stays as an ordinary
regression test. Running this file against a tree that already contains a fix
therefore reports ``XPASS(strict)`` failures until the markers are removed -
that is the intended behaviour and is how PR #30, PR #29 and
``arena/37d122c8-arion`` were compared in
``docs/integration-review/round-2.2-reproduction.md``.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time

from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import (
    ActionSpec,
    VerificationResolutionError,
    resolve_verification_policy,
)
from arion.capabilities.write import FilesystemWriteCapability
from arion.memory.models import Episode
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    GoalStatus,
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
    utcnow,
)

FS = "filesystem:path"
GOAL = "read README.md"
DENIED = "README.md"
INSPECT = "inspect this repository"


# --------------------------------------------------------------------------
# Test doubles
# --------------------------------------------------------------------------


class DenyReadmeBoundary:
    """Allows every relative path except README.md (a policy denial)."""

    def allows(self, resource: str) -> bool:
        return resource != DENIED


class LyingWrite(FilesystemWriteCapability):
    """Performs the write but misreports the byte size.

    The postcondition the plan asked for is therefore NOT confirmed: the
    capability returned successfully and the reported size does not match the
    content length.
    """

    def execute(self, action, params):
        result = super().execute(action, params)
        result["size"] = int(result.get("size", 0)) + 1
        return result


class UnverifiableMutation:
    """A mutating action whose ActionSpec declares no default verification."""

    name = "test.mutate"
    description = "Mutating action with no verification policy of its own."
    actions = [
        ActionSpec(
            name="touch",
            description="Pretend to mutate something.",
            required_scope="test:write",
            risk="low",
            side_effects="mutating",
            reversible=False,
            idempotent=False,
            retry_safe=False,
        )
    ]

    def __init__(self) -> None:
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        return {"ok": True}


class ResourcelessProbe:
    """A read-only action that declares NO resource (nothing to authorize)."""

    name = "test.probe"
    description = "Read-only probe with no declared resource."
    actions = [
        ActionSpec(
            name="ping",
            description="Return a constant observation.",
            required_scope="test:read",
            risk="low",
            side_effects="read_only",
            default_verification={"policy": "schema_keys", "args": {"keys": ["pong"]}},
        )
    ]

    def execute(self, action, params):
        return {"pong": True}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _sandbox(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    # Idempotent: the restart test builds a second engine on the same path.
    root.mkdir(exist_ok=True)
    (root / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    (root / "notes.txt").write_text("hello arion\n", encoding="utf-8")
    return root


def _engine(
    tmp_path: Path,
    name: str = "arion.db",
    boundary=None,
    scopes=("filesystem:read",),
    risk_deny=None,
    risk_approve=None,
    memory: bool = True,
    url_origins=None,
):
    """A fully wired engine (memory + cognition + goal manager), no LLM."""
    boundaries = {FS: boundary or RelativePathBoundary()}
    if url_origins is not None:
        boundaries["url"] = UrlBoundary(set(url_origins))
    policy = ResourcePolicy(
        allowed_scopes=set(scopes),
        risk_deny=risk_deny,
        risk_approve=risk_approve,
        boundaries=boundaries,
    )
    sandbox = _sandbox(tmp_path)
    return build_engine(tmp_path / name, sandbox, policy=policy, memory=memory), sandbox


def _run_single_step(engine, description: str, step: PlanStep):
    goal = engine.submit_goal(description)
    task = engine.create_task(goal)
    task.steps = [step]
    engine.storage.save_task(task)
    return engine.run_task(task.id)


def _guidance(engine, goal_text: str):
    return build_planning_context(MemoryRetriever(engine.memory), goal_text).guidance


def _beliefs(engine):
    return engine.cognition.cognition.list_beliefs(limit=200)


# A positive achievability claim: "X is achievable", "X was proven achievable".
# A negated mention ("do not treat as proven achievable", "is not achievable")
# is the opposite of a claim and must not be counted as one.
ACHIEVABLE_CLAIM = re.compile(
    r"\b(?:is|are|was|were)\s+(?:proven\s+|still\s+|now\s+|already\s+)?achievable\b",
    re.IGNORECASE,
)


def _assert_no_success_knowledge(engine, resource: str, goal_text: str) -> None:
    """No prefer guidance, no 'achievable' belief, no 'achievable' lesson."""
    prefers = [
        g for g in _guidance(engine, goal_text)
        if g.category == "prefer" and g.resource == resource
    ]
    assert not prefers, f"prefer guidance for never-executed resource {resource!r}: {prefers}"
    achievable = [
        b for b in _beliefs(engine)
        if resource in b.statement and ACHIEVABLE_CLAIM.search(b.statement)
    ]
    assert not achievable, f"belief claims {resource!r} is achievable: {achievable}"
    lessons = [
        r for r in engine.memory.list_recent_reflections(limit=50)
        if ACHIEVABLE_CLAIM.search(r.lesson or "")
    ]
    assert not lessons, f"reflection claims the goal is achievable: {lessons}"


def _assert_no_positive_knowledge(engine, goal_text: str) -> None:
    """No prefer guidance at all, no 'achievable' belief, no 'achievable' lesson.

    Stricter than :func:`_assert_no_success_knowledge`, which only looks at one
    resource: used where the poisoned resource is not declared (a custom
    capability with no ``resource_param``) or is not known in advance.
    """
    prefers = [g for g in _guidance(engine, goal_text) if g.category == "prefer"]
    assert not prefers, f"prefer guidance derived from work that did not succeed: {prefers}"
    achievable = [b for b in _beliefs(engine) if ACHIEVABLE_CLAIM.search(b.statement)]
    assert not achievable, f"belief claims something is achievable: {achievable}"
    lessons = [
        r for r in engine.memory.list_recent_reflections(limit=50)
        if ACHIEVABLE_CLAIM.search(r.lesson or "")
    ]
    assert not lessons, f"reflection claims the goal is achievable: {lessons}"


def _read_step(path: str, verification: VerificationPolicy) -> PlanStep:
    return PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": path}, verification=verification,
    )


def _skipped_run(tmp_path: Path, name: str = "skip.db"):
    """Run the same denied goal twice.

    Run 1 is denied by policy. Run 2 retrieves the denial, finds no safe
    alternative and explicitly SKIPS the only step.
    """
    engine, _ = _engine(tmp_path, name=name, boundary=DenyReadmeBoundary())
    first = engine.execute_goal(GOAL)
    second = engine.execute_goal(GOAL)
    return engine, first, second


# --------------------------------------------------------------------------
# Positive control: the pipeline CAN record success
# --------------------------------------------------------------------------


def test_verified_success_is_recorded_as_success(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        task = engine.execute_goal("read notes.txt")
        assert task.status == TaskStatus.COMPLETED
        assert task.steps[0].status == StepStatus.SUCCEEDED

        episode = engine.memory.get_episode_by_task(task.id)
        assert episode is not None and episode.outcome == "completed"
        assert episode.verification["passed"] == [0]

        prefers = [g for g in _guidance(engine, "read notes.txt") if g.category == "prefer"]
        assert [g.resource for g in prefers] == ["notes.txt"]
        assert any(
            "notes.txt" in b.statement and "achievable" in b.statement
            for b in _beliefs(engine)
        )
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# Denied work
# --------------------------------------------------------------------------


def test_denied_work_never_becomes_success_or_knowledge(tmp_path):
    engine, _ = _engine(tmp_path, boundary=DenyReadmeBoundary())
    try:
        task = engine.execute_goal(GOAL)
        assert task.status == TaskStatus.FAILED
        assert task.steps[0].status == StepStatus.FAILED

        episode = engine.memory.get_episode_by_task(task.id)
        assert episode is not None and episode.outcome == "denied"
        assert engine.goal_manager.get_goal(task.goal_id).status != GoalStatus.COMPLETED

        avoid = [g for g in _guidance(engine, GOAL) if g.category == "avoid"]
        assert [g.resource for g in avoid] == [DENIED]
        _assert_no_success_knowledge(engine, DENIED, GOAL)
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# Failed work
# --------------------------------------------------------------------------


def test_failed_work_never_becomes_success_or_knowledge(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        task = engine.execute_goal("read missing.txt")
        assert task.status == TaskStatus.FAILED

        episode = engine.memory.get_episode_by_task(task.id)
        assert episode is not None and episode.outcome == "failed"
        _assert_no_success_knowledge(engine, "missing.txt", "read missing.txt")
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# Unverified work: verification failure and unknown policies
# --------------------------------------------------------------------------


def test_verification_failure_never_becomes_success(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        task = _run_single_step(
            engine, "read notes.txt",
            _read_step("notes.txt", VerificationPolicy("schema_keys", {"keys": ["content", "never_present"]})),
        )
        assert task.steps[0].status == StepStatus.FAILED
        assert task.status == TaskStatus.FAILED

        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "verification.failed" in kinds

        episode = engine.memory.get_episode_by_task(task.id)
        assert episode is not None and episode.outcome == "failed"
        assert episode.verification["passed"] == []
        _assert_no_success_knowledge(engine, "notes.txt", "read notes.txt")
    finally:
        engine.shutdown()


def test_unknown_verification_policy_fails_closed(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        task = _run_single_step(
            engine, "read notes.txt",
            _read_step("notes.txt", VerificationPolicy("no_such_policy")),
        )
        assert task.steps[0].status == StepStatus.FAILED
        assert task.status == TaskStatus.FAILED
        episode = engine.memory.get_episode_by_task(task.id)
        assert episode is not None and episode.outcome == "failed"
        _assert_no_success_knowledge(engine, "notes.txt", "read notes.txt")
    finally:
        engine.shutdown()


def test_unconfirmed_mutation_never_becomes_success(tmp_path):
    engine, sandbox = _engine(
        tmp_path, scopes=("filesystem:read", "filesystem:write"),
        risk_deny=set(), risk_approve=set(),
    )
    engine.registry.register(LyingWrite(sandbox))
    try:
        task = _run_single_step(
            engine, "write out.txt",
            PlanStep(
                index=0, intent="write", capability="filesystem.write", action="write",
                scope="filesystem:write",
                params={"path": "out.txt", "content": "hello", "overwrite": False},
                verification=VerificationPolicy("write_verified"),
            ),
        )
        assert task.steps[0].status == StepStatus.FAILED
        assert task.status == TaskStatus.FAILED

        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "verification.failed" in kinds
        assert "mutation.requires_recovery" in kinds

        recoveries = engine.recovery_store.list_recoveries(task_id=task.id)
        assert recoveries and recoveries[0].status == "required"

        episode = engine.memory.get_episode_by_task(task.id)
        assert episode is not None and episode.outcome == "failed"
        _assert_no_success_knowledge(engine, "out.txt", "write out.txt")
    finally:
        engine.shutdown()


def test_resolver_fails_closed_for_a_mutation_with_no_policy(tmp_path):
    """The ADR-060 D5 seam itself is correct: no policy + no registry default
    for a mutating action is a refusal, not a default."""
    spec = UnverifiableMutation.actions[0]
    with pytest.raises(VerificationResolutionError):
        resolve_verification_policy(spec, None)


def test_registry_default_outranks_a_shape_only_plan_policy(tmp_path):
    """A plan that asks for shape-only verification on a built-in mutation gets
    the registry's `write_verified` instead, so the misreported size fails."""
    engine, sandbox = _engine(
        tmp_path, scopes=("filesystem:read", "filesystem:write"),
        risk_deny=set(), risk_approve=set(),
    )
    engine.registry.register(LyingWrite(sandbox))
    try:
        task = _run_single_step(
            engine, "write out.txt",
            PlanStep(
                index=0, intent="write", capability="filesystem.write", action="write",
                scope="filesystem:write",
                params={"path": "out.txt", "content": "hello", "overwrite": False},
                verification=VerificationPolicy("non_empty"),  # shape-only request
            ),
        )
        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "verification.normalized" in kinds
        assert "verification.failed" in kinds
        assert task.steps[0].status == StepStatus.FAILED
        assert task.status == TaskStatus.FAILED
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="GAP-5 mechanism: to_dict always serialises a policy and deliberately omits verification_absent, so 'absent' cannot survive the store round trip")
def test_absent_verification_survives_the_storage_round_trip():
    """The engine can only fail closed on an ABSENT policy if the fact of
    absence survives persistence (ADR-060 D5).

    ``PlanStep.verification_absent`` is documented as "deliberately NOT
    serialized by ``to_dict``", and ``to_dict`` always writes a
    ``verification`` mapping, so a step that carried no policy of its own is
    re-read as an explicit ``non_empty`` request.
    """
    step = PlanStep(
        index=0, intent="touch", capability="test.mutate", action="touch",
        scope="test:write", params={},
    )
    step.verification_absent = True
    assert PlanStep.from_dict(step.to_dict()).verification_absent is True


@pytest.mark.xfail(strict=True, reason="GAP-5: a custom mutating capability with no registry default runs under the shape-only non_empty default")
def test_mutation_without_verification_policy_is_refused_before_execution(tmp_path):
    """A step that carried NO verification policy of its own must not be
    executed under shape-only verification (ADR-060 D5).

    Why it fails today: ``PlanStep.verification`` defaults to ``non_empty`` and
    ``PlanStep.to_dict`` always serialises a policy, so a step with no policy
    of its own is indistinguishable from one that explicitly asked for
    ``non_empty`` after one storage round trip. The registry declares no
    default for this action, so the explicit-looking ``non_empty`` is honoured
    and the mutation executes. ``validate_capability_declaration`` does not
    require a mutating ActionSpec to declare ``default_verification``.
    """
    engine, _ = _engine(tmp_path, scopes=("filesystem:read", "test:write"))
    mutation = UnverifiableMutation()
    engine.registry.register(mutation)
    try:
        step = PlanStep(
            index=0, intent="touch", capability="test.mutate", action="touch",
            scope="test:write", params={},
        )
        step.verification_absent = True  # the plan carried no policy at all
        task = _run_single_step(engine, "touch something", step)

        assert mutation.calls == 0, "a mutation with no usable verification must never execute"
        assert task.steps[0].status == StepStatus.FAILED
        assert task.status == TaskStatus.FAILED

        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "verification.refused" in kinds
        assert "capability.executed" not in kinds

        episode = engine.memory.get_episode_by_task(task.id)
        assert episode is not None and episode.outcome == "failed"
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# Skipped work: the known gaps
# --------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="GAP-1: an all-skipped plan reaches task COMPLETED")
def test_skipped_work_does_not_complete_the_task(tmp_path):
    engine, _first, second = _skipped_run(tmp_path)
    try:
        assert all(s.status == StepStatus.SKIPPED for s in second.steps)
        assert second.status != TaskStatus.COMPLETED
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="GAP-2: a skipped run yields a 'completed' episode")
def test_skipped_work_does_not_yield_a_completed_episode(tmp_path):
    engine, _first, second = _skipped_run(tmp_path)
    try:
        episode = engine.memory.get_episode_by_task(second.id)
        assert episode is not None
        assert episode.outcome != "completed"
        assert episode.verification["passed"] == []
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="GAP-2: a skipped run yields prefer guidance for a never-executed resource")
def test_skipped_work_does_not_yield_prefer_guidance(tmp_path):
    engine, _first, _second = _skipped_run(tmp_path)
    try:
        prefers = [g for g in _guidance(engine, GOAL) if g.category == "prefer"]
        assert not prefers, f"prefer guidance derived from skipped work: {prefers}"
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="GAP-2: a skipped run yields 'achievable' beliefs and an 'achievable' lesson")
def test_skipped_work_does_not_yield_achievable_knowledge(tmp_path):
    engine, _first, _second = _skipped_run(tmp_path)
    try:
        _assert_no_success_knowledge(engine, DENIED, GOAL)
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="GAP-2: the false knowledge survives a restart and reaches the next planning context")
def test_skipped_work_is_not_retained_or_reused_after_restart(tmp_path):
    engine, _first, _second = _skipped_run(tmp_path)
    engine.shutdown()

    engine, _ = _engine(tmp_path, name="skip.db", boundary=DenyReadmeBoundary())
    try:
        _assert_no_success_knowledge(engine, DENIED, GOAL)
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="GAP-3: a goal whose latest plan has skipped steps is COMPLETED at progress 1.0 and that plan is recorded as a strategy 'succeeded'")
def test_skipped_work_does_not_complete_the_goal(tmp_path):
    engine, _ = _engine(tmp_path, boundary=DenyReadmeBoundary())
    try:
        goal = engine.submit_goal(GOAL)
        engine.run_goal(goal.id)            # cycle 1: denied
        final = engine.run_goal(goal.id)    # cycle 2: replan -> skip -> ...
        assert final.status != GoalStatus.COMPLETED
        # A plan that executed nothing must not be recorded as a strategy
        # success: GoalManager.transition writes outcome='succeeded' for the
        # latest plan version of a COMPLETED goal, and StrategySelector's
        # preference layer consumes those rows as success evidence.
        rows = engine.goal_manager.strategy_outcomes(goal_id=goal.id, limit=50)
        assert not [r for r in rows if r.get("outcome") == "succeeded"]
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="GAP-3: a partially skipped plan completes the goal at progress 1.0")
def test_partially_skipped_plan_does_not_complete_the_goal(tmp_path):
    engine, _ = _engine(tmp_path, boundary=DenyReadmeBoundary())
    try:
        goal = engine.submit_goal(INSPECT)
        engine.run_goal(goal.id)
        final = engine.run_goal(goal.id)
        assert final.status != GoalStatus.COMPLETED
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="GAP-2 (partial): when no SUCCEEDED step declares a resource, prefer falls back to the first DECLARED resource - the SKIPPED step's")
def test_partial_skip_prefers_nothing_when_only_the_skipped_step_declares_a_resource(tmp_path):
    """A succeeded step with no resource + a skipped step with one.

    ``_first_successful_resource`` finds nothing (the probe declares no
    resource) and the completed branch falls back to ``_first_resource``,
    which does not filter on status - so the skipped step's resource is
    offered as "prior success". A guard that only checks "did any step
    succeed?" does not close this case.
    """
    engine, _ = _engine(tmp_path, scopes=("filesystem:read", "test:read"))
    engine.registry.register(ResourcelessProbe())
    try:
        probe = PlanStep(
            index=0, intent="probe", capability="test.probe", action="ping",
            scope="test:read", params={},
            verification=VerificationPolicy("schema_keys", {"keys": ["pong"]}),
        )
        read = PlanStep(
            index=1, intent="read", capability="filesystem.read", action="read",
            scope="filesystem:read", params={"path": DENIED},
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        )
        read.status = StepStatus.SKIPPED
        read.skipped_reason = "memory guidance: no safe alternative"

        text = "probe then read README.md"
        goal = engine.submit_goal(text)
        task = engine.create_task(goal)
        task.steps = [probe, read]
        engine.storage.save_task(task)
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.COMPLETED
        assert [s.status for s in result.steps] == [StepStatus.SUCCEEDED, StepStatus.SKIPPED]

        for g in _guidance(engine, text):
            if g.category == "prefer":
                assert g.resource != DENIED, "prefer must never name a resource whose only step was skipped"
        for b in _beliefs(engine):
            assert not (DENIED in b.statement and "achievable" in b.statement)
    finally:
        engine.shutdown()


def test_partially_skipped_plan_prefers_only_executed_resources(tmp_path):
    """Holds today: prefer must never name a resource that was only skipped."""
    engine, _ = _engine(tmp_path, boundary=DenyReadmeBoundary())
    try:
        engine.execute_goal(INSPECT)               # denied: read README.md
        second = engine.execute_goal(INSPECT)      # list executes, read is skipped
        skipped = [s for s in second.steps if s.status == StepStatus.SKIPPED]
        assert skipped and all(s.params.get("path") == DENIED for s in skipped)

        for g in _guidance(engine, INSPECT):
            if g.category == "prefer":
                assert g.resource != DENIED, "prefer must not name a skipped resource"
        for b in _beliefs(engine):
            assert not (DENIED in b.statement and "achievable" in b.statement)
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# Unverified work: the shape-only default
# --------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="GAP-4: the historical non_empty default is shape-only and is not recorded as unverifiable")
def test_read_only_step_without_its_own_policy_is_recorded_as_unverifiable(tmp_path):
    engine, sandbox = _engine(tmp_path)
    try:
        (sandbox / "empty.txt").write_text("", encoding="utf-8")
        step = _read_step("empty.txt", VerificationPolicy("non_empty"))
        step.verification_absent = True  # the plan carried no policy at all
        task = _run_single_step(engine, "read empty.txt", step)

        episode = engine.memory.get_episode_by_task(task.id)
        assert episode is not None
        # The capability returned a mapping with keys; nothing established that
        # any content was obtained. ADR-060 D9 calls this case "unverifiable".
        assert 0 in episode.verification["unverifiable"]
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# Round 2.2: the directive's fifteen required regression cases
# --------------------------------------------------------------------------
#
# Case -> test. "NEW" marks tests added in Round 2.2; the others already
# existed (Round 1) and are listed so the file is a complete oracle.
#
#    1  all required steps skipped            test_skipped_work_does_not_complete_the_task
#                                             (+ the four GAP-2 tests)
#    2  some required steps skipped           test_partially_skipped_plan_does_not_complete_the_goal
#                                             test_partial_skip_prefers_nothing_when_only_the_skipped_step_declares_a_resource
#    3  optional skip, required verified      test_case03_optional_skip_does_not_block_completion          NEW
#    4  denial, then replanning               test_skipped_work_* (the denied -> replan -> skip chain)
#    5  capability failure, then replanning   test_case05_failure_then_replan_never_yields_success        NEW
#    6  HTTP 500 with a valid body            test_case06_http_500_with_valid_body_is_not_success          NEW
#    7  unverifiable outcome                  test_case07_unverifiable_outcome_is_not_success_or_knowledge NEW
#                                             (+ the GAP-4 and GAP-5 tests)
#    8  interrupted before a required step    test_case08_interruption_before_required_step_is_not_a_failure NEW
#    9  crash / recovery -> IN_DOUBT          test_case09_crash_during_mutation_is_in_doubt_never_replayed NEW
#   10  conflicting outcomes across attempts  test_case10_later_failure_supersedes_earlier_success        NEW
#   11  poisoned positive guidance            test_case11_poisoned_legacy_success_is_not_reused_for_planning NEW
#   12  later genuine success                 test_case12_later_success_updates_evidence_without_erasing_failures NEW
#   13  memory disabled vs enabled            test_case13_completion_does_not_depend_on_memory            NEW
#                                             test_case13_verified_success_completes_with_memory_disabled  NEW
#   14  process restart and recovery          test_skipped_work_is_not_retained_or_reused_after_restart
#                                             test_case14_catch_up_learning_after_restart_does_not_restore_false_success NEW
#   15  multi-cycle failure -> later skip     test_case15_goal_loop_failure_then_skip_does_not_complete_the_goal NEW
#
# plus the permission-belief guarantee (two tests at the end).
#
# Every NEW test was first run on the current baseline (main@77dad38) with
# ``--runxfail`` to confirm that it fails - or, for the two controls, passes -
# for its intended reason. See ``docs/integration-review/round-2.2-reproduction.md``.


HTTP_URL = "https://allowed.example.com/data.json"
HTTP_ORIGIN = "https://allowed.example.com"


class CountingAppend:
    """A non-idempotent mutation: appends one line to a file, then returns."""

    name = "test.crash_append"
    description = "Append one line to log.txt (non-idempotent)."
    actions = [
        ActionSpec(
            name="append",
            description="Append one line.",
            required_scope="test:write",
            risk="low",
            side_effects="mutating",
            reversible=False,
            idempotent=False,
            retry_safe=False,
            default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}},
        )
    ]

    def __init__(self, sandbox: Path) -> None:
        self.sandbox = sandbox
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        with open(self.sandbox / "log.txt", "a", encoding="utf-8") as fh:
            fh.write("line\n")
        return {"ok": True}


class InterruptOnce:
    """Raises ``KeyboardInterrupt`` the first time, then succeeds.

    ``KeyboardInterrupt`` is a ``BaseException``: the engine's per-step
    handlers catch ``Exception`` only, so this models an interruption that
    unwinds the run without recording any step outcome - the same durable
    state a killed process leaves behind for a step that was never finished.
    """

    name = "test.interrupt"
    description = "Interrupt the run once, then succeed."
    actions = [
        ActionSpec(
            name="run",
            description="Interrupt once.",
            required_scope="test:write",
            risk="low",
            side_effects="read_only",
            reversible=True,
            idempotent=True,
            retry_safe=True,
            default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}},
        )
    ]

    def __init__(self, sandbox: Path) -> None:
        self.sandbox = sandbox

    def execute(self, action, params):
        marker = self.sandbox / "interrupted.marker"
        if not marker.exists():
            marker.write_text("x", encoding="utf-8")
            raise KeyboardInterrupt("simulated interruption before the required step")
        return {"ok": True}


# A child process that applies a non-idempotent mutation and then dies
# (``os._exit``) before the capability returns - the real crash window.
_CRASH_CHILD = r'''
import os, sys
from pathlib import Path
from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy

root, db, sb = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])

class CrashAppend:
    name = "test.crash_append"
    description = "Appends one line, then kills the process before returning."
    actions = [ActionSpec(name="append", description="append a line",
                          required_scope="test:write", risk="low",
                          side_effects="mutating", reversible=False,
                          idempotent=False, retry_safe=False,
                          default_verification={"policy": "schema_keys",
                                                "args": {"keys": ["ok"]}})]
    def execute(self, action, params):
        with open(sb / "log.txt", "a", encoding="utf-8") as fh:
            fh.write("line\n")
            fh.flush()
            os.fsync(fh.fileno())
        os._exit(7)

policy = ResourcePolicy(allowed_scopes={"filesystem:read", "test:write"},
                        boundaries={"filesystem:path": RelativePathBoundary()})
engine = build_engine(db, sb, policy=policy)
# Short scheduler lease: the crashed worker's row is reclaimed after 0.3 s
# instead of the production 300 s, so the post-expiry resume path is exercised
# without a five-minute wait. Nothing else about the scenario is changed.
engine.scheduler_lease_seconds = 0.3
engine.scheduler_max_lease_seconds = 0.3
engine.registry.register(CrashAppend())
goal = engine.submit_goal("append a line")
task = engine.create_task(goal)
task.steps = [PlanStep(index=0, intent="append", capability="test.crash_append",
                       action="append", scope="test:write", params={},
                       verification=VerificationPolicy("schema_keys", {"keys": ["ok"]}))]
engine.storage.save_task(task)
(root / "task_id.txt").write_text(task.id, encoding="utf-8")
engine.run_task(task.id)
print("CHILD: run_task returned without crashing")
'''


@pytest.mark.xfail(strict=True, reason="CASE-3: PlanStep has no required/optional marker, so an explicitly optional step cannot be expressed and every skip is treated as a required skip")
def test_case03_optional_skip_does_not_block_completion(tmp_path):
    """An explicitly OPTIONAL step that is skipped must not block completion
    when every REQUIRED step executed and was verified - and the skip must
    still be reported, not hidden.

    The canonical field name is ``required: bool = True`` (the name proposed by
    Agents 3, 4, 9, 10, 11 and 12). On the baseline the constructor rejects it.
    """
    engine, _ = _engine(tmp_path, boundary=DenyReadmeBoundary())
    try:
        required = _read_step("notes.txt", VerificationPolicy("schema_keys", {"keys": ["content"]}))
        optional = PlanStep(
            index=1, intent="read", capability="filesystem.read", action="read",
            scope="filesystem:read", params={"path": DENIED},
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            required=False,
        )
        optional.status = StepStatus.SKIPPED
        optional.skipped_reason = "optional step: no safe alternative"
        # The marker must survive persistence, or the engine cannot tell an
        # optional skip from a required one after one storage round trip.
        assert PlanStep.from_dict(optional.to_dict()).required is False

        text = "read notes.txt and optionally README.md"
        goal = engine.submit_goal(text)
        task = engine.create_task(goal)
        task.steps = [required, optional]
        engine.storage.save_task(task)
        result = engine.run_task(task.id)

        assert [s.status for s in result.steps] == [StepStatus.SUCCEEDED, StepStatus.SKIPPED]
        assert result.status == TaskStatus.COMPLETED
        episode = engine.memory.get_episode_by_task(result.id)
        assert episode is not None and episode.outcome == "completed"
        assert episode.verification["passed"] == [0]
        assert [a["status"] for a in episode.actions] == ["succeeded", "skipped"]
        assert [g.resource for g in _guidance(engine, text) if g.category == "prefer"] == ["notes.txt"]
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-5/15: after an execution failure the replan skips the step, and the all-skipped task is COMPLETED with a 'completed' episode and 'achievable' knowledge")
def test_case05_failure_then_replan_never_yields_success(tmp_path):
    """Capability FAILURE (not denial) followed by replanning.

    Cycle 1 fails with an execution error. Cycle 2 retrieves the ``avoid``
    guidance, finds no alternative and skips the only step. Nothing executed
    in cycle 2, so nothing may be recorded as success or as knowledge.
    """
    engine, _ = _engine(tmp_path)
    try:
        first = engine.execute_goal("read missing.txt")
        assert first.status == TaskStatus.FAILED

        second = engine.execute_goal("read missing.txt")
        assert all(s.status == StepStatus.SKIPPED for s in second.steps)
        assert second.status != TaskStatus.COMPLETED
        episode = engine.memory.get_episode_by_task(second.id)
        assert episode is not None and episode.outcome != "completed"
        _assert_no_positive_knowledge(engine, "read missing.txt")
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-6: http.get's shape-only schema_keys default accepts an HTTP 500 with a well-formed body, so the step SUCCEEDS, the task COMPLETES and 'achievable' knowledge is minted")
def test_case06_http_500_with_valid_body_is_not_success(tmp_path):
    """A syntactically valid response body is not evidence that the requested
    outcome occurred. The transport returns HTTP 500 with a JSON body; the
    step must not be SUCCEEDED and nothing positive may be learned."""
    engine, _ = _engine(
        tmp_path, scopes=("filesystem:read", "http:get"), url_origins={HTTP_ORIGIN},
    )
    routes = {
        HTTP_URL: HttpResponse(
            status=500, headers={"content-type": "application/json"},
            body='{"error": "upstream unavailable"}',
        )
    }
    engine.registry.register(
        HttpGetCapability(transport=FakeTransport(routes), allowed_origins={HTTP_ORIGIN})
    )
    try:
        task = _run_single_step(
            engine, f"fetch {HTTP_URL}",
            PlanStep(
                index=0, intent="fetch", capability="http.get", action="get",
                scope="http:get", params={"url": HTTP_URL},
                verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
            ),
        )
        assert task.steps[0].status != StepStatus.SUCCEEDED
        assert task.status != TaskStatus.COMPLETED
        _assert_no_success_knowledge(engine, HTTP_URL, f"fetch {HTTP_URL}")
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-7: a step whose outcome nothing authoritative verified (shape-only default, no policy of its own) is SUCCEEDED, completes the task and mints positive knowledge")
def test_case07_unverifiable_outcome_is_not_success_or_knowledge(tmp_path):
    """The knowledge consequence of GAP-4.

    GAP-4 pins the recording (``unverifiable`` in the episode). This pins the
    consequence: an unverifiable outcome is not success and produces no
    positive knowledge. It encodes the stricter reading of ADR-060 D9 - a
    shape-only default is not verification. If the owners rule otherwise, this
    marker and GAP-4's must be removed together, deliberately.
    """
    engine, sandbox = _engine(tmp_path)
    try:
        (sandbox / "empty.txt").write_text("", encoding="utf-8")
        step = _read_step("empty.txt", VerificationPolicy("non_empty"))
        step.verification_absent = True  # the plan carried no policy at all
        task = _run_single_step(engine, "read empty.txt", step)

        assert task.steps[0].status != StepStatus.SUCCEEDED
        assert task.status != TaskStatus.COMPLETED
        _assert_no_success_knowledge(engine, "empty.txt", "read empty.txt")
    finally:
        engine.shutdown()


def test_case08_interruption_before_required_step_is_not_a_failure(tmp_path):
    """CONTROL (holds on the baseline): an interruption before a required step
    is neither success nor an execution failure of that step.

    Step 0 is interrupted by a ``BaseException``; the required step 1 is never
    dispatched. Durable state must show step 1 PENDING with zero attempts and
    no error, no episode may exist, and resuming must execute step 1 for real.
    """
    scopes = ("filesystem:read", "test:write")
    engine, sandbox = _engine(tmp_path, name="interrupt.db", scopes=scopes)
    engine.registry.register(InterruptOnce(sandbox))
    try:
        goal = engine.submit_goal("prepare then read notes.txt")
        task = engine.create_task(goal)
        task.steps = [
            PlanStep(
                index=0, intent="prepare", capability="test.interrupt", action="run",
                scope="test:write", params={},
                verification=VerificationPolicy("schema_keys", {"keys": ["ok"]}),
            ),
            PlanStep(
                index=1, intent="read", capability="filesystem.read", action="read",
                scope="filesystem:read", params={"path": "notes.txt"}, depends_on=[0],
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            ),
        ]
        engine.storage.save_task(task)
        with pytest.raises(KeyboardInterrupt):
            engine.run_task(task.id)

        durable = engine.storage.load_task(task.id)
        assert durable.status != TaskStatus.COMPLETED
        assert durable.steps[1].status == StepStatus.PENDING
        assert durable.steps[1].attempts == 0
        assert not durable.steps[1].error
        assert engine.memory.get_episode_by_task(task.id) is None
        task_id = task.id
    finally:
        engine.shutdown()

    engine, sandbox = _engine(tmp_path, name="interrupt.db", scopes=scopes)
    engine.registry.register(InterruptOnce(sandbox))
    try:
        result = engine.run_task(task_id)
        assert [s.status for s in result.steps] == [StepStatus.SUCCEEDED, StepStatus.SUCCEEDED]
        assert result.status == TaskStatus.COMPLETED
        episode = engine.memory.get_episode_by_task(task_id)
        assert episode is not None and episode.verification["passed"] == [0, 1]
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-9: a process that dies mid-mutation leaves no in-doubt record; after the scheduler lease expires the resume REPLAYS the non-idempotent mutation, the step SUCCEEDS, the task COMPLETES and 'achievable' knowledge is minted")
def test_case09_crash_during_mutation_is_in_doubt_never_replayed(tmp_path):
    """A real ``os._exit`` in the side-effect window of a non-idempotent
    mutation (``retry_safe=False``).

    Required: the outcome is IN_DOUBT - the mutation is not replayed
    automatically, the step is not SUCCEEDED, the task is not COMPLETED, and
    no positive knowledge is created. Reconciliation needs independent
    read-back or an operator decision; it is out of scope for this test.
    """
    scopes = ("filesystem:read", "test:write")
    engine, sandbox = _engine(tmp_path, name="crash.db", scopes=scopes)
    engine.shutdown()

    child = tmp_path / "crash_child.py"
    child.write_text(_CRASH_CHILD, encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[1]
    proc = subprocess.run(
        [sys.executable, str(child), str(tmp_path), str(tmp_path / "crash.db"), str(sandbox)],
        env=dict(os.environ, PYTHONPATH=str(repo_root)),
        capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 7, f"child did not crash as designed: {proc.stdout} {proc.stderr[-400:]}"
    assert len((sandbox / "log.txt").read_text(encoding="utf-8").splitlines()) == 1
    task_id = (tmp_path / "task_id.txt").read_text(encoding="utf-8")

    engine, sandbox = _engine(tmp_path, name="crash.db", scopes=scopes)
    engine.scheduler_lease_seconds = 0.3
    engine.scheduler_max_lease_seconds = 0.3
    replay = CountingAppend(sandbox)
    engine.registry.register(replay)
    try:
        time.sleep(0.6)  # let the dead worker's 0.3 s scheduler lease expire
        result = engine.run_task(task_id)

        assert replay.calls == 0, "an in-doubt mutation must never be replayed automatically"
        assert len((sandbox / "log.txt").read_text(encoding="utf-8").splitlines()) == 1
        assert result.steps[0].status != StepStatus.SUCCEEDED
        assert result.status != TaskStatus.COMPLETED
        episode = engine.memory.get_episode_by_task(task_id)
        assert episode is None or episode.outcome not in ("completed", "recovered")
        _assert_no_positive_knowledge(engine, "append a line")
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-10: after a later failure on the same resource the earlier 'achievable' belief and prefer guidance stay active beside the new avoid")
def test_case10_later_failure_supersedes_earlier_success(tmp_path):
    """Conflicting terminal outcomes across repeated attempts.

    Attempt 1 succeeds; the file is then removed and attempt 2 fails. Both
    episodes must remain on record, but the CURRENT knowledge must follow the
    later evidence: no active prefer guidance, no 'achievable' belief.
    """
    engine, sandbox = _engine(tmp_path)
    try:
        first = engine.execute_goal("read notes.txt")
        assert first.status == TaskStatus.COMPLETED
        (sandbox / "notes.txt").unlink()
        second = engine.execute_goal("read notes.txt")
        assert second.status == TaskStatus.FAILED

        outcomes = {e.outcome for e in engine.memory.list_recent(limit=10)}
        assert {"completed", "failed"} <= outcomes, "both attempts must stay on record"
        assert not [g for g in _guidance(engine, "read notes.txt") if g.category == "prefer"]
        assert not [
            b for b in _beliefs(engine)
            if "notes.txt" in b.statement and ACHIEVABLE_CLAIM.search(b.statement)
        ]
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-11: a legacy 'completed' episode whose only step was skipped (the shape pre-fix engines wrote) still yields prefer guidance for the never-executed resource at retrieval time")
def test_case11_poisoned_legacy_success_is_not_reused_for_planning(tmp_path):
    """Poisoned positive knowledge already in durable memory.

    The episode is exactly what an unfixed engine wrote for an all-skipped
    run: outcome ``completed``, one skipped step, no ``verification`` keys.
    Retrieval must not turn it into ``prefer`` guidance for a resource that
    was never executed.
    """
    engine, _ = _engine(tmp_path)
    try:
        engine.memory.record_episode(Episode(
            episode_id="ep_legacy_poison",
            goal=GOAL,
            outcome="completed",
            plan_summary=[{
                "index": 0, "intent": "read", "capability": "filesystem.read",
                "action": "read", "status": "skipped", "params_keys": ["path"],
            }],
            actions=[{
                "capability": "filesystem.read", "action": "read",
                "status": "skipped", "attempts": 0,
            }],
            resources=[{
                "step": 0, "capability": "filesystem.read", "action": "read",
                "resource_kind": FS, "resource": DENIED, "status": "skipped",
            }],
            verification={},
            tags=["filesystem.read", "completed"],
            importance=0.5,
        ))
        prefers = [g for g in _guidance(engine, GOAL) if g.category == "prefer"]
        assert not prefers, f"poisoned legacy episode still promotes: {prefers}"
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-12: a later verified success does not supersede the earlier failure's avoid guidance, so the stale negative claim stays active beside the fresh positive one")
def test_case12_later_success_updates_evidence_without_erasing_failures(tmp_path):
    """A genuine, verified success after an earlier failure.

    The failure episode must remain on record (history is not erased), the
    success must be current positive knowledge, and the failure-derived
    ``avoid`` must no longer be ACTIVE guidance for the same resource.
    """
    engine, sandbox = _engine(tmp_path)
    try:
        first = engine.execute_goal("read missing.txt")
        assert first.status == TaskStatus.FAILED

        (sandbox / "missing.txt").write_text("now present\n", encoding="utf-8")
        second = _run_single_step(
            engine, "read missing.txt",
            _read_step("missing.txt", VerificationPolicy("schema_keys", {"keys": ["content"]})),
        )
        assert second.status == TaskStatus.COMPLETED
        assert second.steps[0].status == StepStatus.SUCCEEDED

        outcomes = {e.outcome for e in engine.memory.list_recent(limit=10)}
        assert {"failed", "completed"} <= outcomes, "the earlier failure must stay on record"
        assert [g.resource for g in _guidance(engine, "read missing.txt")
                if g.category == "prefer"] == ["missing.txt"]
        assert not [g for g in _guidance(engine, "read missing.txt") if g.category == "avoid"]
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-13: an all-skipped task is COMPLETED with memory enabled and with memory disabled - the completion predicate is the same wrong one in both modes")
def test_case13_completion_does_not_depend_on_memory(tmp_path):
    """Memory disabled versus enabled.

    The task-level verdict must not depend on whether memory exists, and with
    memory enabled an invalid outcome must not produce positive knowledge.
    (``build_engine(memory=False)`` wires no memory store, no cognitive state
    and no goal manager, so the goal layer cannot be compared here.)
    """
    for memory in (True, False):
        engine, _ = _engine(tmp_path, name=f"mem-{int(memory)}.db", memory=memory)
        try:
            goal = engine.submit_goal(GOAL)
            task = engine.create_task(goal)
            step = _read_step(DENIED, VerificationPolicy("schema_keys", {"keys": ["content"]}))
            step.status = StepStatus.SKIPPED
            step.skipped_reason = "memory guidance: no safe alternative"
            task.steps = [step]
            engine.storage.save_task(task)
            result = engine.run_task(task.id)

            assert result.status != TaskStatus.COMPLETED, f"memory={memory}"
            if memory:
                episode = engine.memory.get_episode_by_task(result.id)
                assert episode is not None and episode.outcome != "completed"
                _assert_no_success_knowledge(engine, DENIED, GOAL)
        finally:
            engine.shutdown()


def test_case13_verified_success_completes_with_memory_disabled(tmp_path):
    """CONTROL (holds on the baseline): the predicate is not 'never complete'.
    With memory disabled, a required step that executed and was verified
    still completes the task."""
    engine, _ = _engine(tmp_path, name="mem-off.db", memory=False)
    try:
        task = engine.execute_goal("read notes.txt")
        assert task.status == TaskStatus.COMPLETED
        assert task.steps[0].status == StepStatus.SUCCEEDED
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-14: catch-up learning after a restart re-derives a 'completed' episode, prefer guidance and 'achievable' beliefs from a terminal all-skipped task row")
def test_case14_catch_up_learning_after_restart_does_not_restore_false_success(tmp_path):
    """Recovery must not turn a poisoned terminal row into knowledge.

    The durable row is what an unfixed engine wrote when it crashed between
    the terminal task save and the episode write: COMPLETED, one skipped step,
    no episode. ``learn_from_terminal_tasks`` (ADR-013 catch-up) runs on the
    next start and must not mint success knowledge from it.
    """
    engine, _ = _engine(tmp_path, name="catchup.db")
    goal = engine.submit_goal(GOAL)
    task = engine.create_task(goal)
    step = _read_step(DENIED, VerificationPolicy("schema_keys", {"keys": ["content"]}))
    step.status = StepStatus.SKIPPED
    step.skipped_reason = "memory guidance: no safe alternative"
    task.steps = [step]
    task.status = TaskStatus.COMPLETED
    task.completed_at = utcnow()
    engine.storage.save_task(task)  # the crash window: no episode was written
    engine.shutdown()

    engine, _ = _engine(tmp_path, name="catchup.db")
    try:
        engine.learn_from_terminal_tasks()
        episode = engine.memory.get_episode_by_task(task.id)
        assert episode is None or episode.outcome != "completed"
        _assert_no_success_knowledge(engine, DENIED, GOAL)
    finally:
        engine.shutdown()


@pytest.mark.xfail(strict=True, reason="CASE-15: in the goal loop an execution failure is replanned into a skip, the all-skipped task completes, and the goal reaches COMPLETED at 1.0 with a 'succeeded' strategy row")
def test_case15_goal_loop_failure_then_skip_does_not_complete_the_goal(tmp_path):
    """Multi-cycle execution through ``run_goal``: an earlier failure leads to
    a later skip. Neither the task nor the goal may be recorded as success,
    and the plan that executed nothing must not become strategy evidence."""
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read missing.txt")
        engine.run_goal(goal.id)
        final = engine.run_goal(goal.id)
        assert final.status != GoalStatus.COMPLETED
        rows = engine.goal_manager.strategy_outcomes(goal_id=goal.id, limit=50)
        assert not [r for r in rows if r.get("outcome") == "succeeded"]
        _assert_no_positive_knowledge(engine, "read missing.txt")
    finally:
        engine.shutdown()


# --------------------------------------------------------------------------
# Learning guarantee: permission beliefs only from authorization evidence
# --------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="GUARANTEE: DeterministicBeliefDeriver turns EVERY 'avoid' guidance entry into 'X is not permitted by current policy', including ordinary execution failures with no authorization decision")
def test_execution_failure_does_not_become_a_permission_belief(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        task = engine.execute_goal("read missing.txt")
        assert task.status == TaskStatus.FAILED
        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "permission.denied" not in kinds and "approval.denied" not in kinds

        wrong = [
            b for b in _beliefs(engine)
            if "missing.txt" in b.statement and "not permitted" in b.statement
        ]
        assert not wrong, f"an execution error became a permission belief: {wrong}"
    finally:
        engine.shutdown()


def test_policy_denial_does_produce_a_permission_belief(tmp_path):
    """CONTROL (holds on the baseline): a genuine authorization denial is
    permission evidence, and the belief is legitimate."""
    engine, _ = _engine(tmp_path, boundary=DenyReadmeBoundary())
    try:
        task = engine.execute_goal(GOAL)
        assert task.status == TaskStatus.FAILED
        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "permission.denied" in kinds

        right = [
            b for b in _beliefs(engine)
            if DENIED in b.statement and "not permitted" in b.statement
        ]
        assert right, "a genuine denial must remain available as permission evidence"
    finally:
        engine.shutdown()
