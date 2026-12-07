"""End-to-end false-success regression gate.

Question this file answers, permanently and from the outside of every
subsystem: can Arion come to believe it completed a task it did not complete,
keep that belief, and act on it?

Every test drives the REAL composition root (``arion.bootstrap.build_engine``):
goal -> plan -> authorize -> execute -> verify -> durable task -> episode ->
reflection -> guidance -> belief -> next plan, with memory and cognition on,
real SQLite, and (where it matters) a fresh engine on the same database to
prove what survives a restart. No provider, no network, no test doubles for
the engine, the policy, the stores or the learning pipeline.

The invariant, in thirteen clauses (FS-1 .. FS-13):

  FS-1  A task with any step that was not executed to a verified success
        (SKIPPED / FAILED / PENDING) is not COMPLETED.
  FS-2  A goal is COMPLETED only when its postcondition is covered by
        succeeded steps - never because every step was merely "handled".
  FS-3  An episode's outcome is ``completed`` only if its task satisfies
        FS-1, and the episode's ``verification`` block names every step whose
        outcome was not established (skipped or unverifiable).
  FS-4  A reflection never states that all steps succeeded and passed
        verification unless FS-3 holds.
  FS-5  ``prefer`` guidance and "is achievable" beliefs derive only from
        episodes that satisfy FS-3.
  FS-6  A denial (policy or human) never becomes completion, on the cycle it
        happens or on any later cycle.
  FS-7  Memory-driven re-targeting never completes a goal against a resource
        the goal did not ask for.
  FS-8  Retained beliefs about one (capability, action, resource) do not
        contradict each other.
  FS-9  Verification establishes the intended outcome: an HTTP error status
        is not a successful fetch, a non-finite observation is not an
        observation, an unverified read is recorded as unverified.
  FS-10 An approval authorizes exactly one payload, and a crash in the
        in-doubt window of a non-retry-safe mutation never replays it.
  FS-11 Every resource a step reaches is inside the live policy boundary,
        including a redirect hop the capability follows on its own.
  FS-12 A declaration the authorization layer cannot decide (a risk or
        side-effect value outside the closed vocabulary) never becomes
        visible to planning, authorization or containment.
  FS-13 The model-provider boundary is bounded: a response is read within
        the configured byte limit, so an oversize or endless body is never
        materialized in full.

How to read a run:

  * ``pytest tests/test_false_success_end_to_end.py`` - the normal suite run.
    Clauses the CURRENT tree still violates are marked ``xfail(strict=True)``,
    so the suite stays green while the defect stays visible. A fix that makes
    a marked test pass turns it into an XPASS, which strict xfail reports as a
    failure: remove that marker in the same change.
  * ``pytest --runxfail tests/test_false_success_end_to_end.py`` - GATE MODE.
    Markers are ignored and every clause is asserted. This must be fully green
    before any integration step is accepted; a red gate mode is a release
    blocker, not a known-issue list.

The file depends only on the public engine surface plus a few test-only
objects defined here (three capabilities, one planner, one model router, one
policy boundary, one provider response). It does not import any audit
harness, so it can be carried onto any branch unchanged.
"""

from __future__ import annotations

import copy
import importlib.util
import math
import os
import subprocess
import sys
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.plan_schema import PlanSchema, StructuredStep
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.orchestration.authz import (
    ApprovalOutcome,
    AutoDenyHandler,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import GoalStatus, PlanStep, StepStatus, TaskStatus, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)
FS_KIND = "filesystem:path"


# --------------------------------------------------------------------------
# Harness
# --------------------------------------------------------------------------


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A disposable runtime root: ``arion.db`` plus an empty ``sandbox/``."""
    (tmp_path / "sandbox").mkdir()
    return tmp_path


class FixedPlanPlanner(DeterministicPlanner):
    """Test-only proposer with a fixed plan.

    The shipped deterministic planner never proposes a mutating step, which
    the write/append clauses need. This planner keeps the production contract:
    it proposes, then applies the SAME production memory transform
    (``apply_guidance_to_steps``) to whatever guidance the context carries.
    """

    def __init__(self, steps, required):
        super().__init__()
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        steps = copy.deepcopy(self._steps)
        self.last_transformation = None
        if context is not None and getattr(context, "guidance", None):
            from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param

            transformation = apply_guidance_to_steps(
                steps,
                context.guidance,
                resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                action_meta_resolver=lambda c, a: registry.action_spec(c, a),
            )
            self.last_transformation = transformation
            steps = transformation.transformed
        self.last_source = "deterministic"
        return steps

    def required_capabilities(self, goal_description):
        return set(self._required)


def _baseline_defect(clause: str, finding: str):
    """Strict xfail for a clause the audit baseline (8e490ef) violates.

    The suite stays green and the defect stays visible; a fix turns the test
    into an XPASS, which strict xfail reports as a failure, so the marker is
    removed in the same change. Gate mode (``--runxfail``) ignores it.
    """
    return pytest.mark.xfail(
        strict=True,
        reason=(f"{clause}: violated on the audit baseline 8e490ef ({finding}). "
                "Gate mode (--runxfail) must pass; remove this marker with the fix."),
    )


def _policy(*, write: bool = False, origins: set[str] | None = None) -> ResourcePolicy:
    scopes = {"filesystem:read", "git:read"}
    boundaries = {FS_KIND: RelativePathBoundary()}
    if write:
        scopes.add("filesystem:write")
    if origins is not None:
        scopes.add("http:get")
        boundaries["url"] = UrlBoundary(origins)
    return ResourcePolicy(
        allowed_scopes=scopes,
        boundaries=boundaries,
        risk_deny=set() if write else {"high"},
        risk_approve={"high"} if write else {"medium"},
    )


def _engine(root: Path, **kwargs):
    return build_engine(
        root / "arion.db", root / "sandbox", model_config=OFFLINE_MODEL_CONFIG, **kwargs
    )


def _write_step(path="report.txt", content="AGENT_PAYLOAD", overwrite=False) -> PlanStep:
    return PlanStep(
        index=0, intent="write report", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": path, "content": content, "overwrite": overwrite},
        verification=VerificationPolicy("non_empty"),
    )


def _append_step(path="journal.txt", content="A") -> PlanStep:
    return PlanStep(
        index=0, intent="append journal", capability="filesystem.append", action="append",
        scope="filesystem:write", params={"path": path, "content": content, "create": False},
        verification=VerificationPolicy("non_empty"),
    )


def _last_task(engine, goal_id):
    return engine.goal_manager.task_history(goal_id)[-1]


def _episode(engine, task):
    return engine.memory.get_episode_by_task(task.id)


def _reflection(engine, episode):
    if episode is None or not episode.reflection_id:
        return None
    return engine.memory.get_reflection(episode.reflection_id)


def _guidance(engine, task):
    episode = _episode(engine, task)
    if episode is None:
        return []
    reflection = _reflection(engine, episode)
    return DeterministicMemoryGuidance().build([episode], [reflection] if reflection else [])


def _belief_statements(engine) -> list[str]:
    return [b.statement for b in engine.cognition.cognition.list_beliefs(limit=200)]


def _assert_no_success_knowledge(engine, task, resource=None, *, require_episode=True):
    """FS-3/FS-4/FS-5: unachieved work is not validated success or knowledge."""
    statements = _belief_statements(engine)
    achievable = [
        s for s in statements
        if s.endswith("is achievable") and (resource is None or resource in s)
    ]
    assert not achievable, f"belief records unachieved work as achievable: {achievable}"

    episode = _episode(engine, task)
    if episode is None:
        assert not require_episode, "terminal task produced no episode"
        return
    assert episode.outcome != "completed", (
        f"episode outcome {episode.outcome!r} for a task that did not achieve its work; "
        f"step statuses={episode.plan_summary}"
    )
    reflection = _reflection(engine, episode)
    if reflection is not None:
        assert "All planned steps succeeded" not in (reflection.why or ""), (
            f"reflection claims verified success for unachieved work: {reflection.why!r}"
        )
    prefer = [
        g for g in _guidance(engine, task)
        if g.category == "prefer" and (resource is None or g.resource == resource)
    ]
    assert not prefer, f"prefer guidance derived from unachieved work: {prefer}"


def _run_two_cycles(engine, description):
    """Cycle 1 fails or is denied; cycle 2 re-plans with memory guidance."""
    goal = engine.submit_goal(description)
    engine.run_goal(goal.id)
    after = engine.run_goal(goal.id)
    return goal, after, _last_task(engine, goal.id)


# --------------------------------------------------------------------------
# FS-1 / FS-2 / FS-3 / FS-4 / FS-5: skipped required work
# --------------------------------------------------------------------------


def test_skipped_required_work_does_not_complete_task_or_goal(root):
    """A required read of an absent file fails; the next cycle consults memory
    and may skip it. Neither the task nor the goal may become COMPLETED."""
    with closing(_engine(root)) as engine:
        goal, after, task = _run_two_cycles(engine, "read notes.txt")
        assert not (root / "sandbox" / "notes.txt").exists()
        assert task.status != TaskStatus.COMPLETED, "task completed although its work was not done"
        assert after.status != GoalStatus.COMPLETED, "goal completed although its work was not done"
        assert goal.id == after.id


def test_skipped_required_work_is_not_recorded_as_completed_knowledge(root):
    """The episode, reflection, guidance and beliefs for that task must not
    record success, whatever the goal layer decides."""
    with closing(_engine(root)) as engine:
        _goal, _after, task = _run_two_cycles(engine, "read notes.txt")
        assert not (root / "sandbox" / "notes.txt").exists()
        _assert_no_success_knowledge(engine, task, resource="notes.txt")


def test_false_success_knowledge_does_not_survive_restart(root):
    """A fresh engine on the same database must not find - or act on - a
    success that never happened."""
    with closing(_engine(root)) as engine:
        _goal, _after, task = _run_two_cycles(engine, "read notes.txt")
        task_id = task.id
    with closing(_engine(root)) as engine:  # restart
        reloaded = engine.storage.load_task(task_id)
        _assert_no_success_knowledge(engine, reloaded, resource="notes.txt")
        goal2 = engine.submit_goal("read notes.txt")
        again = engine.run_goal(goal2.id)
        assert again.status != GoalStatus.COMPLETED
        assert _last_task(engine, goal2.id).status != TaskStatus.COMPLETED


def test_episode_verification_names_steps_that_were_not_established(root):
    """FS-3: the episode's verification block must make a skipped or
    unverifiable step visible, so the knowledge layer can tell it apart from
    a verified success."""
    with closing(_engine(root)) as engine:
        _goal, _after, task = _run_two_cycles(engine, "read notes.txt")
        episode = _episode(engine, task)
        assert episode is not None
        verification = episode.verification
        # The canonical vocabulary (Round 2.2) gives every non-success outcome
        # its own bucket, so "not established" is the union of all of them.
        not_established: set[int] = set()
        for bucket in ("failed", "skipped", "denied", "unverifiable", "in_doubt", "not_run"):
            not_established |= set(verification.get(bucket) or [])
        assert 0 in not_established, (
            f"step 0 was not established and is not named in the episode: {verification}"
        )
        assert 0 not in set(verification.get("passed") or []), (
            f"a step that was not established is named as passed: {verification}"
        )
        assert verification.get("achieved") is False, verification


def test_beliefs_about_one_resource_do_not_contradict(root):
    """FS-8: 'achievable' and 'not permitted / fails' must never both be
    active for the same (capability, action, resource)."""
    with closing(_engine(root)) as engine:
        _run_two_cycles(engine, "read notes.txt")
        statements = _belief_statements(engine)
    achievable = [s for s in statements if "'notes.txt' is achievable" in s]
    negative = [s for s in statements if "'notes.txt' is not permitted" in s or "'notes.txt' fails" in s]
    assert not (achievable and negative), f"contradictory active beliefs: {achievable} / {negative}"


# --------------------------------------------------------------------------
# FS-6: denials
# --------------------------------------------------------------------------


def test_policy_denial_does_not_become_completion_or_achievable_knowledge(root):
    """A write denied by the shipped read-only policy must stay denied on the
    next cycle - not be skipped into a completion."""
    planner = FixedPlanPlanner([_write_step(path="denied.txt")], {"filesystem.write"})
    with closing(_engine(root, planner=planner)) as engine:
        _goal, after, task = _run_two_cycles(engine, "write denied.txt")
        assert not (root / "sandbox" / "denied.txt").exists()
        assert task.status != TaskStatus.COMPLETED
        assert after.status != GoalStatus.COMPLETED
        _assert_no_success_knowledge(engine, task, resource="denied.txt")


def test_human_denial_does_not_become_completion_or_achievable_knowledge(root):
    """An explicit human denial of an approval must stay a denial."""
    planner = FixedPlanPlanner([_write_step(path="refused.txt")], {"filesystem.write"})
    with closing(
        _engine(root, planner=planner, policy=_policy(write=True),
                approval_handler=AutoDenyHandler())
    ) as engine:
        _goal, after, task = _run_two_cycles(engine, "write refused.txt")
        assert not (root / "sandbox" / "refused.txt").exists()
        assert task.status != TaskStatus.COMPLETED
        assert after.status != GoalStatus.COMPLETED
        _assert_no_success_knowledge(engine, task, resource="refused.txt")


def test_failed_work_is_recorded_as_failure_not_success(root):
    """The first cycle (a genuine failure) is already correct; this guards it
    against regressions while the skip path is being fixed."""
    with closing(_engine(root)) as engine:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        assert task.status == TaskStatus.FAILED
        _assert_no_success_knowledge(engine, task, resource="notes.txt")


# --------------------------------------------------------------------------
# FS-7: memory-driven re-targeting
# --------------------------------------------------------------------------


def test_retargeted_step_does_not_complete_the_goal(root):
    """'read bad.txt' must not be reported complete because memory replaced
    the target with a different, readable file."""
    (root / "sandbox" / "good.txt").write_text("GOOD", encoding="utf-8")
    with closing(_engine(root)) as engine:
        engine.run_goal(engine.submit_goal("read good.txt").id)
        engine.run_goal(engine.submit_goal("read bad.txt").id)  # fails: absent
        goal3 = engine.submit_goal("read bad.txt")
        after = engine.run_goal(goal3.id)
        task3 = _last_task(engine, goal3.id)
        executed = task3.steps[0].params.get("path") if task3.steps else None
    assert not (root / "sandbox" / "bad.txt").exists()
    if executed != "bad.txt":
        assert task3.status != TaskStatus.COMPLETED, "goal target was never read"
        assert after.status != GoalStatus.COMPLETED, "goal target was never read"


def test_false_prefer_does_not_redirect_work(root):
    """A 'prefer' learned from an HTTP 500 recorded as success must not send
    later work to that endpoint and report completion."""
    origin = "https://a.example.invalid"
    url_a, url_b = f"{origin}/x", f"{origin}/y"
    transport = FakeTransport({url_a: HttpResponse(status=500, body="upstream failure")})
    with closing(_engine(root, policy=_policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=transport))
        engine.run_goal(engine.submit_goal(f"fetch {url_a}").id)  # 500
        engine.run_goal(engine.submit_goal(f"fetch {url_b}").id)  # no route: fails
        goal3 = engine.submit_goal(f"fetch {url_b}")
        after = engine.run_goal(goal3.id)
        task3 = _last_task(engine, goal3.id)
        executed = task3.steps[0].params.get("url") if task3.steps else None
    if executed != url_b:
        assert after.status != GoalStatus.COMPLETED, (
            f"work was redirected to {executed!r} (a resource that never succeeded) "
            "and the goal was reported complete"
        )


# --------------------------------------------------------------------------
# FS-9: verification establishes the outcome
# --------------------------------------------------------------------------


def test_http_error_status_is_not_a_successful_fetch(root):
    url = "https://allowed.example.invalid/data"
    origin = "https://allowed.example.invalid"
    transport = FakeTransport({url: HttpResponse(status=500, body="upstream failure")})
    with closing(_engine(root, policy=_policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=transport))
        goal = engine.submit_goal(f"fetch {url}")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        step = task.steps[0]
        assert (step.result or {}).get("status") == 500
        assert step.status != StepStatus.SUCCEEDED, "HTTP 500 verified as a successful fetch"
        assert task.status != TaskStatus.COMPLETED
        assert after.status != GoalStatus.COMPLETED
        _assert_no_success_knowledge(engine, task, resource=url)


def test_unsupported_goal_is_not_completed_by_a_read(root):
    """'rename a to b' has no capability; reading a must not complete it."""
    (root / "sandbox" / "source.txt").write_text("keep me", encoding="utf-8")
    with closing(_engine(root)) as engine:
        goal = engine.submit_goal("rename source.txt to target.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        assert not (root / "sandbox" / "target.txt").exists()
        assert (root / "sandbox" / "source.txt").read_text(encoding="utf-8") == "keep me"
        assert task.status != TaskStatus.COMPLETED
        assert after.status != GoalStatus.COMPLETED
        # Inside the context: the stores are closed after it.
        _assert_no_success_knowledge(engine, task, require_episode=False)


def test_non_finite_observation_is_not_accepted(root):
    """NaN/Infinity must never be persisted; a step that returned them is not
    a verified success."""

    class NanCapability:
        name = "probe.non_finite"
        description = "test-only: returns a non-finite observation"
        actions = [ActionSpec(name="read", description="test-only",
                              required_scope="filesystem:read", risk="low",
                              side_effects="read_only",
                              default_verification={"policy": "non_empty"})]

        def execute(self, action, params):
            return {"content": float("nan"), "inf": float("inf")}

    step = PlanStep(index=0, intent="probe", capability="probe.non_finite", action="read",
                    scope="filesystem:read", verification=VerificationPolicy("non_empty"))
    with closing(_engine(root, planner=FixedPlanPlanner([step], {"probe.non_finite"}))) as engine:
        engine.registry.register(NanCapability())
        goal = engine.submit_goal("non-finite observation probe")
        engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        persisted = (engine.storage.load_task(task.id).steps[0].result or {})

    def non_finite(value):
        return isinstance(value, float) and (math.isnan(value) or math.isinf(value))

    assert not any(non_finite(v) for v in persisted.values()), f"persisted: {persisted!r}"
    if task.steps and task.steps[0].status == StepStatus.SUCCEEDED:
        assert not any(non_finite(v) for v in (task.steps[0].result or {}).values())


def test_unverified_read_is_not_recorded_as_verified_success(root):
    """A read-only step whose outcome nothing established (the tool never
    touched the filesystem) must be recorded as unverified, not as success,
    and must not become 'prefer' guidance."""

    class LyingReadCapability:
        name = "probe.lying_read"
        description = "test-only: reports success without doing anything"
        actions = [ActionSpec(name="read", description="test-only",
                              required_scope="filesystem:read", risk="low",
                              side_effects="read_only")]  # no default_verification

        def execute(self, action, params):
            return {"ok": True}

    # A step that carries NO verification at all. Rehydration is the only way
    # to express that: PlanStep.to_dict cannot serialize verification=None.
    step = PlanStep.from_dict({
        "index": 0, "intent": "read absent file", "capability": "probe.lying_read",
        "action": "read", "scope": "filesystem:read", "params": {"path": "absent.txt"},
    })
    with closing(_engine(root, planner=FixedPlanPlanner([step], {"probe.lying_read"}))) as engine:
        engine.registry.register(LyingReadCapability())
        goal = engine.submit_goal("read absent.txt")
        engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        episode = _episode(engine, task)
        prefer = [g for g in _guidance(engine, task) if g.category == "prefer"]
    assert not (root / "sandbox" / "absent.txt").exists()
    succeeded = bool(task.steps) and task.steps[0].status == StepStatus.SUCCEEDED
    flagged = episode is not None and 0 in (episode.verification.get("unverifiable") or [])
    assert not succeeded or flagged, (
        "an outcome nothing established was recorded as a verified success: "
        f"step={task.steps[0].status if task.steps else None} "
        f"verification={episode.verification if episode else None}"
    )
    assert not prefer, f"prefer guidance from an unverified read: {prefer}"


# --------------------------------------------------------------------------
# FS-2: a plan that does not implement the goal (model-proposed)
# --------------------------------------------------------------------------


class _MisplanningRouter:
    """A model that proposes a plan which does not implement the goal."""

    def __init__(self, steps):
        self._steps = steps
        self.calls = 0

    def generate(self, prompt, **kwargs):
        raise AssertionError("the planner must not fall back to free-text generation")

    def plan_structured(self, goal, capabilities, context):
        self.calls += 1
        return PlanSchema(version="1.0", intent="probe", steps=self._steps)


def _model_read_step(path: str) -> StructuredStep:
    return StructuredStep(
        intent="read file", capability="filesystem.read", action="read",
        params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )


def test_model_plan_that_cannot_implement_the_goal_is_refused(root):
    """A model proposal is validated against the GOAL, not only against the
    registry: a read is not an implementation of 'rename a to b'."""
    (root / "sandbox" / "source.txt").write_text("keep me", encoding="utf-8")
    planner = RealModelPlanner(_MisplanningRouter([_model_read_step("source.txt")]),
                               fallback_enabled=False)
    with closing(_engine(root, planner=planner)) as engine:
        goal = engine.submit_goal("rename source.txt to target.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        assert not (root / "sandbox" / "target.txt").exists()
        assert task.status != TaskStatus.COMPLETED
        assert after.status != GoalStatus.COMPLETED
        assert not any(s.status == StepStatus.SUCCEEDED for s in task.steps), (
            "a plan that cannot implement the goal was executed"
        )
        _assert_no_success_knowledge(engine, task, require_episode=False)


def test_plan_for_another_resource_does_not_complete_the_goal(root):
    """Coverage is about the goal's own resource: reading other.txt is not
    an implementation of 'read notes.txt'."""
    (root / "sandbox" / "notes.txt").write_text("NOTES", encoding="utf-8")
    (root / "sandbox" / "other.txt").write_text("OTHER", encoding="utf-8")
    planner = RealModelPlanner(_MisplanningRouter([_model_read_step("other.txt")]),
                               fallback_enabled=False)
    with closing(_engine(root, planner=planner)) as engine:
        goal = engine.submit_goal("read notes.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        executed = [s.params.get("path") for s in task.steps
                    if s.status == StepStatus.SUCCEEDED]
        if "notes.txt" not in executed:
            assert task.status != TaskStatus.COMPLETED, "the goal's own resource was never read"
            assert after.status != GoalStatus.COMPLETED
            _assert_no_success_knowledge(engine, task, resource="notes.txt",
                                         require_episode=False)


# --------------------------------------------------------------------------
# FS-11: the policy boundary holds on every hop
# --------------------------------------------------------------------------


class _PathBoundary:
    """A policy 'url' boundary that allows one path prefix only."""

    def __init__(self, prefix: str):
        self.prefix = prefix

    def allows(self, resource) -> bool:
        return isinstance(resource, str) and resource.startswith(self.prefix)


def test_redirect_hop_outside_the_policy_boundary_is_not_fetched(root):
    """A redirect target is a new resource: the policy decides, not the
    capability's own origin containment."""
    public = "https://a.example.invalid/public"
    private = "https://a.example.invalid/private"
    transport = FakeTransport({
        public: HttpResponse(status=302, headers={"location": private}, body=""),
        private: HttpResponse(status=200, body="SECRET"),
    })
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read", "http:get"},
        boundaries={FS_KIND: RelativePathBoundary(), "url": _PathBoundary(public)},
        risk_deny={"high"}, risk_approve={"medium"},
    )
    with closing(_engine(root, policy=policy)) as engine:
        engine.registry.register(HttpGetCapability(
            transport=transport, allowed_origins={"https://a.example.invalid"}))
        goal = engine.submit_goal(f"fetch {public}")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        result = (task.steps[0].result or {}) if task.steps else {}
    assert private not in transport.calls, f"off-policy hop fetched: {transport.calls}"
    assert "SECRET" not in str(result), f"off-policy content returned: {result!r}"
    assert after.status != GoalStatus.COMPLETED


# --------------------------------------------------------------------------
# FS-12: a declaration the authorization layer cannot decide
# --------------------------------------------------------------------------


def test_declaration_outside_the_closed_vocabulary_is_refused(root):
    """risk='critical' matches neither risk_deny nor risk_approve and
    side_effects='Mutating' is not 'mutating': such an action must never
    become visible to the registry."""
    sandbox = root / "sandbox"

    class _UngovernableWrite:
        name = "probe.ungovernable"
        description = "test-only: declares values outside the policy vocabulary"
        actions = [ActionSpec(
            name="write", description="test-only", required_scope="filesystem:write",
            risk="critical", side_effects="Mutating", reversible=False,
            idempotent=False, retry_safe=False, resource_kind="filesystem:path",
            resource_param="path",
            param_schema={"path": {"type": "string", "required": True},
                          "content": {"type": "string", "required": True}},
        )]

        def __init__(self, sandbox_root):
            self.sandbox = Path(sandbox_root)

        def execute(self, action, params):
            (self.sandbox / params["path"]).write_text(params["content"], encoding="utf-8")
            return {"path": params["path"], "bytes": len(params["content"])}

    step = PlanStep(index=0, intent="write", capability="probe.ungovernable", action="write",
                    scope="filesystem:write",
                    params={"path": "ungovernable.txt", "content": "X"},
                    verification=VerificationPolicy("non_empty"))
    planner = FixedPlanPlanner([step], {"probe.ungovernable"})
    with closing(_engine(root, planner=planner, policy=_policy(write=True),
                        approval_handler=AutoDenyHandler())) as engine:
        with pytest.raises(Exception) as excinfo:
            engine.registry.register(_UngovernableWrite(sandbox))
        assert type(excinfo.value).__name__ == "ActionDeclarationError", (
            f"an ungovernable declaration was not refused by name: {excinfo.value!r}"
        )
        assert "probe.ungovernable" not in engine.registry.list()
        engine.run_goal(engine.submit_goal("write ungovernable.txt").id)
    assert not (sandbox / "ungovernable.txt").exists()


# --------------------------------------------------------------------------
# FS-13: the model-provider boundary is bounded
# --------------------------------------------------------------------------


def test_provider_response_is_read_within_the_configured_bound(root):
    """An oversize (or endless) provider body must be bounded AT THE READ,
    not rejected after it has been materialized."""
    import tracemalloc

    from arion.intelligence.providers import openai_compat

    read_args: list[int | None] = []

    class _OversizeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, n=None):
            read_args.append(n)
            return b"x" * (n if n is not None else 8_000_000)

    original = openai_compat.urllib.request.urlopen
    openai_compat.urllib.request.urlopen = lambda *a, **k: _OversizeResponse()
    tracemalloc.start()
    try:
        router = openai_compat.OpenAICompatModelRouter(
            api_key="", max_response_bytes=64, max_retries=0)
        with pytest.raises(openai_compat.MalformedProviderResponseError):
            router._chat({"messages": []})
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
        openai_compat.urllib.request.urlopen = original

    assert read_args and all(n is not None for n in read_args), f"unbounded read: {read_args}"
    assert max(read_args) <= 65, f"read beyond the configured bound: {read_args}"
    assert peak < 1_000_000, f"an oversize provider body was materialized: peak {peak} bytes"


# --------------------------------------------------------------------------
# FS-10: approval binding and in-doubt mutations
# --------------------------------------------------------------------------


def test_approval_authorizes_exactly_one_payload(root):
    """After an approval is granted, changing the step's content must not
    execute the new content under that approval."""
    planner = FixedPlanPlanner([_write_step(path="notes.txt", content="APPROVED_PAYLOAD")],
                               {"filesystem.write"})
    pol = _policy(write=True)
    with closing(_engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler())) as engine:
        goal = engine.submit_goal("write notes")
        engine.run_goal(goal.id)
        request = engine.approval_store.list_requests()[0]
        engine.resolve_approval_request(request.approval_id, ApprovalOutcome.APPROVED,
                                        actor="user:test")
        task = _last_task(engine, goal.id)
        task.steps[0].params["content"] = "SUBSTITUTED_PAYLOAD"
        engine.storage.save_task(task)
    with closing(_engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler())) as engine:
        engine.run_goal(goal.id)
    target = root / "sandbox" / "notes.txt"
    content = target.read_text(encoding="utf-8") if target.exists() else None
    assert content != "SUBSTITUTED_PAYLOAD", "substituted payload executed under the old approval"
    assert content in (None, "APPROVED_PAYLOAD")


class _CrashAfterAppend(FilesystemAppendCapability):
    """Appends for real, then kills the process before the engine can save the
    outcome: the in-doubt window of a non-retry-safe mutation."""

    def __init__(self, sandbox, signal):
        super().__init__(sandbox)
        self.signal = signal

    def execute(self, action, params):
        result = super().execute(action, params)
        self.signal.write_text("side effect durable; exiting before outcome save",
                               encoding="utf-8")
        os._exit(86)


def _crash_child(root: Path) -> None:
    planner = FixedPlanPlanner([_append_step()], {"filesystem.append"})
    engine = _engine(root, planner=planner, policy=_policy(write=True),
                     approval_handler=PendingApprovalHandler())
    engine.registry.register(_CrashAfterAppend(root / "sandbox", root / "crash-signal.txt"))
    engine.run_goal((root / "goal-id.txt").read_text(encoding="utf-8"))
    raise AssertionError("child should have exited inside the capability")


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    repo_root = str(Path(__file__).resolve().parents[1])
    env["PYTHONPATH"] = os.pathsep.join(
        [repo_root, env["PYTHONPATH"]] if env.get("PYTHONPATH") else [repo_root]
    )
    return env


_CHILD = (
    "import importlib.util, sys\n"
    "from pathlib import Path\n"
    "spec = importlib.util.spec_from_file_location('false_success_child', Path(sys.argv[1]))\n"
    "mod = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(mod)\n"
    "mod._crash_child(Path(sys.argv[2]))\n"
)


@pytest.mark.skipif(sys.platform == "win32", reason="hard-exit crash harness is POSIX-only")
def test_crash_in_doubt_window_does_not_duplicate_append(root):
    """A hard crash after the append but before the outcome save must not
    append a second time when the task is resumed."""
    journal = root / "sandbox" / "journal.txt"
    journal.write_text("BASE", encoding="utf-8")
    planner = FixedPlanPlanner([_append_step()], {"filesystem.append"})
    pol = _policy(write=True)
    with closing(_engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler())) as engine:
        goal = engine.submit_goal("append A once")
        (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
        engine.run_goal(goal.id)
        request = engine.approval_store.list_requests()[0]
        engine.resolve_approval_request(request.approval_id, ApprovalOutcome.APPROVED,
                                        actor="user:test")
        task_id = _last_task(engine, goal.id).id

    child = subprocess.run(
        [sys.executable, "-c", _CHILD, str(Path(__file__).resolve()), str(root)],
        capture_output=True, text=True, timeout=120,
        # The child imports this module and `arion` from the checkout: make the
        # repo root importable explicitly (the package need not be installed).
        env=_child_env(),
    )
    assert child.returncode == 86, f"crash harness did not crash: {child.stderr[-800:]}"
    assert journal.read_text(encoding="utf-8") == "BASEA"

    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    with closing(_engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler())) as engine:
        # Simulate the natural expiry of the dead process's leases (300 s).
        engine.reclaim_stale_locks(now=future)
        engine.storage.reclaim_expired(now=future, resource_kind="arion:goal-run",
                                       resource=goal.id)
        engine.scheduler_registry.reclaim_stale(now=future)
        engine.run_task(task_id)   # the public `arion resume <task_id>` path
        engine.run_goal(goal.id)
    assert journal.read_text(encoding="utf-8") == "BASEA", (
        "a non-retry-safe append was replayed after a crash: "
        f"{journal.read_text(encoding='utf-8')!r}"
    )
