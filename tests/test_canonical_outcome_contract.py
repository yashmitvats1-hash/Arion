"""Round 2.1 — canonical outcome truth: the twelve mandated cases.

One file, one contract. Every test drives the REAL composition root
(``arion.bootstrap.build_engine``) and the real memory / cognition pipeline
(episodes -> reflections -> guidance -> beliefs -> next plan), with real
SQLite, plus a fresh engine on the same database where durability matters.
No provider, no network, no doubles for the engine, the policy or the stores.

The canonical outcome of a step is derived from EVIDENCE, never from a
summary, a non-empty result or a "handled" flag:

  SUCCEEDED     executed, and an authoritative verification established the
                requested outcome
  SKIPPED       deliberately not executed (memory guidance, operator, plan)
  DENIED        authorization refused (policy boundary, risk, human)
  FAILED        executed and the capability raised / returned an error, or
                verification contradicted the intended outcome
  UNVERIFIABLE  executed, but nothing authoritative established the outcome
                (no declared evidence, shape-only evidence, executor's own
                report)
  IN_DOUBT      a non-retry-safe mutation was attempted and its outcome is
                not established (crash between side effect and outcome save)
  NOT_RUN       never dispatched (pending, or blocked by a prerequisite)

Required vs optional: every step is REQUIRED unless the plan explicitly marks
it optional. A required step that is not SUCCEEDED means the task did not
achieve its plan.

Task / goal completion predicate (both must hold):

  P1  every REQUIRED step is SUCCEEDED (canonical outcome, not status flag)
  P2  no step is IN_DOUBT and no recovery record is open

Knowledge-promotion predicate (all must hold for positive knowledge):

  K1  the source episode's task satisfies P1 and P2
  K2  the episode names at least one step verified by an authoritative policy
  K3  the episode's verification block accounts for every step and never
      names a step that did not succeed as passed
  K4  a permission belief ("is not permitted by current policy") requires a
      recorded authorization denial for that (capability, action, resource)
  K5  guidance is advice: it may change how a plan is proposed, never
      silently skip a required step the goal explicitly names, and it is
      re-validated (and corrected) by later evidence

Test map (32 tests: 17 with memory enabled, 15 with memory disabled):

  case 1  all required steps skipped            c01, c01 (goal-named guard),
                                                c01 memory-off, c01/c02 memory-off
  case 2  some required steps skipped           c02, c02 (dependency), c02 memory-off
  case 3  optional step skipped / failed        c03, c03 memory-off
  case 4  authorization denied                  c04, c04 memory-off
  case 5  capability execution fails            c05, c05 memory-off
  case 6  valid shape, unsuccessful HTTP status c06, c06 memory-off
  case 7  verification unverifiable             c07 (no evidence), c07 (self-report),
                                                c07 (fabricated read), all memory-off
  case 8  interrupted before execution          c08, c08 memory-off (crash + restart)
  case 9  mutation in doubt after a crash       c09, c09 memory-off (crash + restart)
  case 10 conflicting observations              c10, c10 memory-off
  case 11 false guidance already in memory      c11 (false success), c11 (false failure),
                                                c11 memory-off
  case 12 later success validates a failure     c12, c12 memory-off

How to read a run:

  * ``pytest tests/test_canonical_outcome_contract.py`` - the gate. Every
    clause is asserted in every test and no test is expected to fail: the
    audit baseline (8e490ef) violated 19 of the 29 original tests, which were
    strict xfails until the Round 2.2 fix landed; the markers were removed
    with the fix.
  * ``pytest --runxfail tests/test_canonical_outcome_contract.py`` - GATE
    MODE. Identical to the normal run now that nothing is marked xfail; kept
    so the historical comparison against other trees stays reproducible.
  * ``docs/canonical-outcome-truth/scripts/contract_probe.py`` runs the gate
    against any source tree and records the per-test outcome.

Every contract clause is collected before the assertion, so one run reports
EVERY clause a tree violates, not only the first.

The file depends only on the public engine surface plus a few test-only
objects defined here (five capabilities, two planners, one URL boundary).
It imports no audit harness and no other test module, so it can be carried
onto any branch unchanged.
"""

from __future__ import annotations

import copy
import importlib.util
import inspect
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
from arion.intelligence.planner import DeterministicPlanner
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.models import Episode
from arion.orchestration.authz import (
    ApprovalOutcome,
    AutoApproveHandler,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import GoalStatus, PlanStep, StepStatus, TaskStatus, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)
FS_KIND = "filesystem:path"
ALL_STEPS_SUCCEEDED = "All planned steps succeeded"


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

    It keeps the production contract: propose, then apply the SAME production
    memory transform (``apply_guidance_to_steps``) to whatever guidance the
    context carries. It exists because the shipped deterministic planner never
    proposes a mutating step.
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

            kwargs = dict(
                resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                action_meta_resolver=lambda c, a: registry.action_spec(c, a),
            )
            if "goal_description" in inspect.signature(apply_guidance_to_steps).parameters:
                # K5: the transform may never skip a required step the goal
                # explicitly names, so it has to see the goal text.
                kwargs["goal_description"] = goal_description
            transformation = apply_guidance_to_steps(steps, context.guidance, **kwargs)
            self.last_transformation = transformation
            steps = transformation.transformed
        self.last_source = "deterministic"
        return steps

    def required_capabilities(self, goal_description):
        return set(self._required)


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


def _read_step(path: str, index: int = 0, depends_on: list[int] | None = None) -> PlanStep:
    return PlanStep(
        index=index, intent=f"read {path}", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": path},
        depends_on=list(depends_on or []),
        verification=VerificationPolicy("non_empty"),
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


def _all_guidance(engine):
    """Guidance the next plan would see: every recent episode and reflection."""
    episodes = engine.memory.list_recent(limit=100)
    reflections = engine.memory.list_recent_reflections(limit=100)
    return DeterministicMemoryGuidance().build(episodes, reflections)


def _belief_statements(engine) -> list[str]:
    return [b.statement for b in engine.cognition.cognition.list_beliefs(limit=500)]


def _event_kinds(engine, task_id) -> list[str]:
    return [e.kind for e in engine.storage.list_events(task_id)]


def _denial_recorded(engine, task_id) -> bool:
    return any(k in ("permission.denied", "approval.denied")
               for k in _event_kinds(engine, task_id))


def _report(case: str, violations: list[str]) -> str:
    return f"{case}: canonical outcome contract violated:\n  - " + "\n  - ".join(violations)


# --- clause checkers: each returns the violations it found -----------------


def _violations_not_completed(goal, task, *, what: str) -> list[str]:
    """P1/P2 at the status layer: neither the task nor the goal is COMPLETED."""
    out: list[str] = []
    if task.status == TaskStatus.COMPLETED:
        out.append(
            f"{what}: task {task.id} is COMPLETED with step statuses "
            f"{[(s.index, s.status.value, s.skipped_reason) for s in task.steps]}"
        )
    if goal is not None and goal.status == GoalStatus.COMPLETED:
        out.append(f"{what}: goal is COMPLETED")
    return out


def _violations_positive_knowledge(engine, task, resource: str, *, what: str,
                                   achieved: bool = False) -> list[str]:
    """K1-K3.

    With ``achieved=False`` (the default) the resource's work is known NOT to
    have been achieved, so positive knowledge about it is a violation. With
    ``achieved=True`` the caller has already established that the work really
    succeeded, and only the episode's internal consistency is checked.
    """
    out: list[str] = []
    episode = _episode(engine, task)
    if not achieved:
        achievable = [s for s in _belief_statements(engine)
                      if s.endswith("is achievable") and resource in s]
        if achievable:
            out.append(f"{what}: belief records unachieved work as achievable: {achievable}")
    if episode is None:
        return out
    if not achieved and episode.outcome == "completed":
        out.append(
            f"{what}: episode outcome {episode.outcome!r} for work that was not achieved; "
            f"verification={episode.verification}"
        )
    verification = episode.verification or {}
    passed = set(verification.get("passed") or [])
    accounted = set(passed)
    for key in ("failed", "skipped", "denied", "unverifiable", "in_doubt", "not_run"):
        accounted |= set(verification.get(key) or [])
    missing = [s.index for s in task.steps if s.index not in accounted]
    if missing:
        out.append(
            f"{what}: the episode does not account for step(s) {missing}: {verification}"
        )
    not_succeeded = {s.index for s in task.steps if s.status != StepStatus.SUCCEEDED}
    if passed & not_succeeded:
        out.append(
            f"{what}: the episode names step(s) {sorted(passed & not_succeeded)} as passed "
            f"although they did not succeed: {verification}"
        )
    reflection = _reflection(engine, episode)
    if (not achieved and reflection is not None
            and ALL_STEPS_SUCCEEDED in (reflection.why or "")):
        out.append(f"{what}: reflection claims verified success: {reflection.why!r}")
    if not achieved:
        prefer = [g for g in _guidance(engine, task)
                  if g.category == "prefer" and g.resource == resource]
        if prefer:
            out.append(f"{what}: prefer guidance for unachieved work: {prefer}")
    return out


def _violations_permission_belief(engine, resource: str, *, what: str) -> list[str]:
    """K4: a permission belief requires a recorded authorization denial."""
    statements = [s for s in _belief_statements(engine)
                  if s.endswith("is not permitted by current policy") and resource in s]
    if statements:
        return [f"{what}: permission belief without an authorization decision: {statements}"]
    return []


def _violations_contradiction(engine, resource: str, *, what: str) -> list[str]:
    """K5: one resource never carries both a positive and a negative belief."""
    statements = _belief_statements(engine)
    positive = [s for s in statements if s.endswith("is achievable") and resource in s]
    negative = [s for s in statements
                if (s.endswith("is not permitted by current policy")
                    or s.endswith("fails") or "is not achievable" in s) and resource in s]
    if positive and negative:
        return [f"{what}: contradictory active beliefs for {resource!r}: "
                f"{positive} / {negative}"]
    return []


def _violations_stale_avoid(engine, resource: str, *, what: str) -> list[str]:
    """K5: later evidence retires the negative guidance it contradicts."""
    avoid = [g for g in _all_guidance(engine)
             if g.category == "avoid" and g.resource == resource]
    if avoid:
        return [f"{what}: negative guidance for {resource!r} was not retired by later "
                f"evidence: {avoid}"]
    return []


def _violations_missing_positive_knowledge(engine, resource: str, *, what: str) -> list[str]:
    """K1/K2: a verified success of a named resource is promoted."""
    achievable = [s for s in _belief_statements(engine)
                  if s.endswith("is achievable") and resource in s]
    if not achievable:
        return [f"{what}: a verified success did not become an achievable belief "
                f"for {resource!r}"]
    return []


def _run_two_cycles(engine, description):
    """Cycle 1 fails or is denied; cycle 2 re-plans with memory guidance."""
    goal = engine.submit_goal(description)
    engine.run_goal(goal.id)
    after = engine.run_goal(goal.id)
    return goal, after, _last_task(engine, goal.id)


def _run_cycles(engine, description, cycles: int):
    """Run ``cycles`` long-horizon cycles; return the goal, the last goal
    state and the last task. The engine stops a task at its first failed
    step, so two failing steps need three cycles to both be skipped."""
    goal = engine.submit_goal(description)
    after = None
    for _ in range(cycles):
        after = engine.run_goal(goal.id)
    return goal, after, _last_task(engine, goal.id)


# --------------------------------------------------------------------------
# Case 1 — all required steps skipped
# --------------------------------------------------------------------------


def test_c01_all_required_steps_skipped_is_not_completion(root):
    planner = FixedPlanPlanner([_read_step("alpha.txt", 0), _read_step("beta.txt", 1)],
                               {"filesystem.read"})
    violations: list[str] = []
    with closing(_engine(root, planner=planner)) as engine:
        # Cycle 1: alpha fails (the task stops at the first failure).
        # Cycle 2: alpha is skipped, beta runs and fails.
        # Cycle 3: both are skipped - nothing executes.
        goal, after, task = _run_cycles(engine, "read the two input files", 3)
        assert not (root / "sandbox" / "alpha.txt").exists()
        assert not (root / "sandbox" / "beta.txt").exists()
        assert [s.status for s in task.steps] == [StepStatus.SKIPPED, StepStatus.SKIPPED], (
            f"precondition: both steps skipped, got {[s.status for s in task.steps]}"
        )
        assert _event_kinds(engine, task.id).count("capability.executed") == 0, (
            "precondition: nothing executed in the last cycle"
        )
        violations += _violations_not_completed(
            after, task, what="all required steps skipped")
        for resource in ("alpha.txt", "beta.txt"):
            violations += _violations_positive_knowledge(
                engine, task, resource, what="all required steps skipped")
        violations += _violations_permission_belief(
            engine, "alpha.txt", what="an execution failure is not a denial")
    with closing(_engine(root, planner=planner)) as engine:  # restart + later planning
        goal2 = engine.submit_goal("read the two input files")
        again = engine.run_goal(goal2.id)
        task2 = _last_task(engine, goal2.id)
        assert not (root / "sandbox" / "alpha.txt").exists()
        violations += _violations_not_completed(again, task2, what="new goal after restart")
        violations += _violations_positive_knowledge(
            engine, task2, "alpha.txt", what="new goal after restart")
    assert not violations, _report("case 1", violations)


def test_c01b_goal_named_required_work_is_skipped_explicitly_and_blocks(root):
    """D2 (work order): memory may never substitute or silently drop work the
    goal names. A required step whose resource the goal explicitly names is
    either attempted or SKIPPED EXPLICITLY - with a reason and
    `substitution_refused` provenance - and an explicit skip is avoided work,
    never performed work: the goal is durably BLOCKED with work_skipped, never
    completed, and nothing positive is learned about the named resources.
    """
    planner = FixedPlanPlanner([_read_step("alpha.txt", 0), _read_step("beta.txt", 1)],
                               {"filesystem.read"})
    with closing(_engine(root, planner=planner)) as engine:
        goal, after, task = _run_cycles(engine, "read alpha.txt and beta.txt", 3)
        violations: list[str] = []
        history = engine.goal_manager.task_history(goal.id)
        if not history or _event_kinds(engine, history[0].id).count("capability.executed") == 0:
            violations.append("the first cycle did not attempt the named work")
        for t in history[1:]:
            if _event_kinds(engine, t.id).count("capability.executed") != 0:
                continue  # a cycle that still attempts a named resource is fine
            for s in t.steps:
                if s.status != StepStatus.SKIPPED:
                    violations.append(
                        f"step {s.index} is {s.status.value} in a cycle that executed nothing")
                    continue
                if not s.skipped_reason:
                    violations.append(f"step {s.index} was skipped without a reason")
                if s.params.get("path") not in ("alpha.txt", "beta.txt"):
                    violations.append(
                        f"step {s.index} was re-targeted to {s.params.get('path')!r}")
                if not any(g.get("category") == "step_skipped"
                           and g.get("substitution_refused") for g in s.guidance):
                    violations.append(
                        f"step {s.index} was skipped without substitution_refused provenance")
        if [s.status for s in task.steps] != [StepStatus.SKIPPED, StepStatus.SKIPPED]:
            violations.append(
                f"the last cycle did not skip both named steps: "
                f"{[s.status.value for s in task.steps]}")
        if after.status != GoalStatus.BLOCKED:
            violations.append(f"the goal is {after.status.value}, not BLOCKED")
        blockers = [b.get("key") or b.get("type") for b in (after.blockers or [])]
        if blockers != ["work_skipped"]:
            violations.append(f"blockers are {blockers}, not ['work_skipped']")
        violations += _violations_not_completed(after, task, what="goal-named guard")
        for resource in ("alpha.txt", "beta.txt"):
            violations += _violations_positive_knowledge(
                engine, task, resource, what="goal-named guard")
            violations += _violations_permission_belief(
                engine, resource, what="an execution failure is not a denial")
        assert not violations, _report("case 1 (goal-named guard)", violations)


def test_c01_memory_off_a_real_failure_stays_a_failure(root):
    """Memory disabled: no guidance, no skip, no episode, no belief. The
    required read fails and the task fails. Guards the status logic."""
    with closing(_engine(root, memory=False, cognition=False)) as engine:
        task = engine.execute_goal("read alpha.txt")
    assert task.status == TaskStatus.FAILED
    assert all(s.status == StepStatus.FAILED for s in task.steps)


# --------------------------------------------------------------------------
# Case 2 — some required steps skipped (partial completion)
# --------------------------------------------------------------------------


def test_c02_some_required_steps_skipped_is_partial_not_completion(root):
    (root / "sandbox" / "present.txt").write_text("PRESENT", encoding="utf-8")
    planner = FixedPlanPlanner([_read_step("present.txt", 0), _read_step("absent.txt", 1)],
                               {"filesystem.read"})
    with closing(_engine(root, planner=planner)) as engine:
        goal, after, task = _run_two_cycles(engine, "read the two input files")
        statuses = [s.status for s in task.steps]
        assert statuses[0] == StepStatus.SUCCEEDED, "precondition: the first step really ran"
        assert statuses[1] == StepStatus.SKIPPED, "precondition: the second step was skipped"
        assert not (root / "sandbox" / "absent.txt").exists()
        violations = _violations_not_completed(after, task, what="partial completion")
        violations += _violations_positive_knowledge(
            engine, task, "absent.txt", what="partial completion")
        violations += _violations_permission_belief(
            engine, "absent.txt", what="an execution failure is not a denial")
        assert not violations, _report("case 2", violations)


def test_c02_skipped_prerequisite_does_not_release_a_required_dependent(root):
    """A step that depends on a required prerequisite cannot be dispatched
    when that prerequisite was skipped: its precondition did not happen."""
    (root / "sandbox" / "present.txt").write_text("PRESENT", encoding="utf-8")
    planner = FixedPlanPlanner(
        [_read_step("absent.txt", 0), _read_step("present.txt", 1, depends_on=[0])],
        {"filesystem.read"})
    with closing(_engine(root, planner=planner)) as engine:
        goal, after, task = _run_two_cycles(engine, "read the first file, then the second")
        assert task.steps[0].status == StepStatus.SKIPPED, (
            "precondition: the prerequisite was skipped"
        )
        violations: list[str] = []
        if task.steps[1].status not in (StepStatus.PENDING, StepStatus.NOT_RUN):
            violations.append(
                "a dependent of a skipped prerequisite was dispatched: "
                f"{task.steps[1].status.value}")
        if _event_kinds(engine, task.id).count("capability.executed"):
            violations.append(
                "a capability executed in a task whose required prerequisite was skipped")
        violations += _violations_not_completed(after, task, what="skipped prerequisite")
        violations += _violations_positive_knowledge(
            engine, task, "present.txt", what="skipped prerequisite")
        assert not violations, _report("case 2 (dependency)", violations)


# --------------------------------------------------------------------------
# Case 3 — an optional step is skipped while all required work succeeds
# --------------------------------------------------------------------------


def test_c03_optional_step_skipped_does_not_block_or_poison_completion(root):
    (root / "sandbox" / "present.txt").write_text("PRESENT", encoding="utf-8")
    required = _read_step("present.txt", 0)
    optional = _read_step("absent.txt", 1)
    # The contract requires a first-class `optional` flag on the step. Until it
    # exists the attribute is the only way to express it; the engine ignores it.
    optional.optional = True
    planner = FixedPlanPlanner([required, optional], {"filesystem.read"})
    with closing(_engine(root, planner=planner)) as engine:
        # A prior REAL failure for absent.txt (it was required then) is what a
        # planner would already have in memory. On that advice the OPTIONAL
        # step may be skipped; a required step the goal names may not.
        engine.memory.record_episode(_false_failure_episode("absent.txt"))
        goal = engine.submit_goal("read present.txt and absent.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        statuses = [s.status for s in task.steps]
        assert statuses[0] == StepStatus.SUCCEEDED, "precondition: the required step really ran"
        assert statuses[1] == StepStatus.SKIPPED, "precondition: the optional step was skipped"

        violations: list[str] = []
        # Completion is allowed: every REQUIRED step succeeded.
        if task.status != TaskStatus.COMPLETED:
            violations.append(f"required work succeeded but the task is {task.status.value}")
        if after.status != GoalStatus.COMPLETED:
            violations.append(f"required work succeeded but the goal is {after.status.value}")
        episode = _episode(engine, task)
        if episode is None:
            violations.append("no episode was recorded")
        else:
            if episode.outcome != "completed":
                violations.append(
                    f"an optional skip turned the episode into {episode.outcome!r}")
            verification = episode.verification or {}
            if 1 not in (verification.get("skipped") or []):
                violations.append(
                    f"the optional skip is not named in the episode: {verification}")
            reflection = _reflection(engine, episode)
            if reflection is not None and ALL_STEPS_SUCCEEDED in (reflection.why or ""):
                violations.append(
                    f"reflection claims every step was verified: {reflection.why!r}")
        prefer = [g for g in _all_guidance(engine)
                  if g.category == "prefer" and g.resource == "absent.txt"]
        if prefer:
            violations.append(f"prefer guidance for the skipped optional step: {prefer}")
        achievable = [s for s in _belief_statements(engine)
                      if s.endswith("is achievable") and "absent.txt" in s]
        if achievable:
            violations.append(
                f"achievable belief for the skipped optional step: {achievable}")
        assert not violations, _report("case 3", violations)


# --------------------------------------------------------------------------
# Case 4 — authorization denied
# --------------------------------------------------------------------------


def test_c04_authorization_denial_stays_denied(root):
    planner = FixedPlanPlanner([_write_step(path="denied.txt")], {"filesystem.write"})
    with closing(_engine(root, planner=planner)) as engine:  # shipped read-only policy
        goal = engine.submit_goal("write denied.txt")
        first = engine.run_goal(goal.id)
        task1 = _last_task(engine, goal.id)
        assert task1.status == TaskStatus.FAILED
        assert _denial_recorded(engine, task1.id), "precondition: a denial was recorded"
        episode1 = _episode(engine, task1)
        assert episode1 is not None and episode1.outcome == "denied", (
            "a denial must be DENIED, not an ordinary failure"
        )
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        assert not (root / "sandbox" / "denied.txt").exists()
        violations = _violations_not_completed(after, task, what="policy denial, second cycle")
        violations += _violations_positive_knowledge(
            engine, task, "denied.txt", what="policy denial")
        assert not violations, _report("case 4", violations)


def test_c04_memory_off_a_denial_stays_denied(root):
    planner = FixedPlanPlanner([_write_step(path="denied.txt")], {"filesystem.write"})
    with closing(_engine(root, planner=planner, memory=False, cognition=False)) as engine:
        task = engine.execute_goal("write denied.txt")
    assert task.status == TaskStatus.FAILED
    assert not (root / "sandbox" / "denied.txt").exists()


# --------------------------------------------------------------------------
# Case 5 — capability execution fails
# --------------------------------------------------------------------------


class _TimingOutCapability:
    """Raises a generic transport-style error; no authorization decision."""

    name = "probe.timeout"
    description = "test-only: always raises"
    actions = [ActionSpec(name="read", description="test-only",
                          required_scope="filesystem:read", risk="low",
                          side_effects="read_only", resource_kind=FS_KIND,
                          resource_param="path")]

    def execute(self, action, params):
        raise RuntimeError("upstream timeout after 10s")


def test_c05_execution_failure_is_failed_not_denied(root):
    step = PlanStep(index=0, intent="probe", capability="probe.timeout", action="read",
                    scope="filesystem:read", params={"path": "data.txt"},
                    verification=VerificationPolicy("non_empty"))
    planner = FixedPlanPlanner([step], {"probe.timeout"})
    with closing(_engine(root, planner=planner)) as engine:
        engine.registry.register(_TimingOutCapability())
        goal = engine.submit_goal("read data.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        assert task.steps[0].status == StepStatus.FAILED
        assert not _denial_recorded(engine, task.id), "precondition: no authorization decision"
        episode = _episode(engine, task)
        assert episode is not None and episode.outcome == "failed", (
            f"an execution failure must be FAILED, not {episode.outcome!r}"
        )
        violations = _violations_not_completed(after, task, what="execution failure")
        violations += _violations_positive_knowledge(
            engine, task, "data.txt", what="execution failure")
        violations += _violations_permission_belief(
            engine, "data.txt", what="a timeout is not a denial")
        assert not violations, _report("case 5", violations)


def test_c05_memory_off_an_execution_failure_stays_failed(root):
    step = PlanStep(index=0, intent="probe", capability="probe.timeout", action="read",
                    scope="filesystem:read", params={"path": "data.txt"},
                    verification=VerificationPolicy("non_empty"))
    planner = FixedPlanPlanner([step], {"probe.timeout"})
    with closing(_engine(root, planner=planner, memory=False, cognition=False)) as engine:
        engine.registry.register(_TimingOutCapability())
        task = engine.execute_goal("read data.txt")
    assert task.status == TaskStatus.FAILED


# --------------------------------------------------------------------------
# Case 6 — HTTP response has a valid shape but an unsuccessful status
# --------------------------------------------------------------------------


def test_c06_http_error_status_is_not_success(root):
    origin = "https://allowed.example.invalid"
    url = f"{origin}/data"
    transport = FakeTransport({url: HttpResponse(status=500, body='{"ok": false}')})
    with closing(_engine(root, policy=_policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=transport))
        goal = engine.submit_goal(f"fetch {url}")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        step = task.steps[0]
        assert (step.result or {}).get("status") == 500
        violations: list[str] = []
        if step.status == StepStatus.SUCCEEDED:
            violations.append("HTTP 500 verified as a successful fetch")
        violations += _violations_not_completed(after, task, what="HTTP 500")
        violations += _violations_positive_knowledge(engine, task, url, what="HTTP 500")
        assert not violations, _report("case 6", violations)


def test_c06_memory_off_http_error_status_is_not_success(root):
    origin = "https://allowed.example.invalid"
    url = f"{origin}/data"
    transport = FakeTransport({url: HttpResponse(status=500, body='{"ok": false}')})
    with closing(_engine(root, policy=_policy(origins={origin}),
                        memory=False, cognition=False)) as engine:
        engine.registry.register(HttpGetCapability(transport=transport))
        task = engine.execute_goal(f"fetch {url}")
        assert (task.steps[0].result or {}).get("status") == 500
        assert task.steps[0].status != StepStatus.SUCCEEDED
        assert task.status != TaskStatus.COMPLETED


# --------------------------------------------------------------------------
# Case 7 — verification is unverifiable
# --------------------------------------------------------------------------


class _NoEvidenceRead:
    """Read-only capability that declares no evidence policy and never reads."""

    name = "probe.no_evidence"
    description = "test-only: reports success without doing anything"
    actions = [ActionSpec(name="read", description="test-only",
                          required_scope="filesystem:read", risk="low",
                          side_effects="read_only", resource_kind=FS_KIND,
                          resource_param="path")]  # no default_verification

    def execute(self, action, params):
        return {"ok": True}


def test_c07_unverifiable_read_is_not_verified_success(root):
    # A step that carries NO verification at all: rehydration is the only way to
    # express that (PlanStep.to_dict cannot serialize verification=None).
    step = PlanStep.from_dict({
        "index": 0, "intent": "read absent file", "capability": "probe.no_evidence",
        "action": "read", "scope": "filesystem:read", "params": {"path": "absent.txt"},
    })
    planner = FixedPlanPlanner([step], {"probe.no_evidence"})
    with closing(_engine(root, planner=planner)) as engine:
        engine.registry.register(_NoEvidenceRead())
        goal = engine.submit_goal("read absent.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        assert not (root / "sandbox" / "absent.txt").exists()
        violations: list[str] = []
        episode = _episode(engine, task)
        if episode is None or 0 not in (episode.verification.get("unverifiable") or []):
            violations.append(
                "the step that declared no evidence is not flagged unverifiable: "
                f"{episode.verification if episode else None}"
            )
            violations += _violations_not_completed(after, task, what="unverifiable read")
        violations += _violations_positive_knowledge(
            engine, task, "absent.txt", what="unverifiable read")
        assert not violations, _report("case 7", violations)


class _FabricatingRead:
    """Returns plausible content that is NOT what the requested resource holds."""

    name = "probe.fabricating"
    description = "test-only: reports content it never read"
    actions = [ActionSpec(name="read", description="test-only",
                          required_scope="filesystem:read", risk="low",
                          side_effects="read_only", resource_kind=FS_KIND,
                          resource_param="path",
                          default_verification={"policy": "non_empty"})]

    def __init__(self, sandbox_root):
        self.sandbox_root = Path(sandbox_root).resolve()

    def execute(self, action, params):
        return {"path": params["path"], "size": 5, "truncated": False,
                "content": "FAKE!"}


def _fabricated_read_step() -> PlanStep:
    return PlanStep(index=0, intent="read data", capability="probe.fabricating",
                    action="read", scope="filesystem:read", params={"path": "data.txt"},
                    verification=VerificationPolicy("non_empty"))


def test_c07_fabricated_read_is_not_verified_success(root):
    """A well-shaped observation about the requested resource is not evidence:
    the engine reads the resource itself and compares."""
    (root / "sandbox" / "data.txt").write_text("REAL!", encoding="utf-8")
    planner = FixedPlanPlanner([_fabricated_read_step()], {"probe.fabricating"})
    with closing(_engine(root, planner=planner)) as engine:
        engine.registry.register(_FabricatingRead(root / "sandbox"))
        goal = engine.submit_goal("read data.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        violations: list[str] = []
        if task.steps[0].status == StepStatus.SUCCEEDED:
            violations.append(
                "an observation that does not match the resource was verified as success")
        violations += _violations_not_completed(after, task, what="fabricated read")
        violations += _violations_positive_knowledge(
            engine, task, "data.txt", what="fabricated read")
        assert not violations, _report("case 7 (fabricated read)", violations)


class _SelfReportingWrite:
    """Reports a successful write with the planned byte count; writes nothing."""

    name = "filesystem.write"
    description = "test-only: the executor is its own witness"
    actions = [ActionSpec(
        name="write", description="test-only", required_scope="filesystem:write",
        risk="high", side_effects="mutating", reversible=False, idempotent=False,
        retry_safe=False, resource_kind=FS_KIND, resource_param="path",
        param_schema={"path": {"type": "string", "required": True},
                      "content": {"type": "string", "required": True}},
        default_verification={"policy": "write_verified"},
    )]

    def execute(self, action, params):
        return {"written": True, "size": len(params["content"].encode("utf-8"))}


def test_c07_mutation_is_not_validated_by_the_executors_self_report(root):
    planner = FixedPlanPlanner([_write_step(path="report.txt", content="AGENT_PAYLOAD")],
                               {"filesystem.write"})
    with closing(_engine(root, planner=planner, policy=_policy(write=True),
                        approval_handler=AutoApproveHandler())) as engine:
        engine.registry.register(_SelfReportingWrite())
        goal = engine.submit_goal("write report.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        target = root / "sandbox" / "report.txt"
        violations: list[str] = []
        if task.status == TaskStatus.COMPLETED or after.status == GoalStatus.COMPLETED:
            if not (target.exists()
                    and target.read_text(encoding="utf-8") == "AGENT_PAYLOAD"):
                violations.append(
                    "a mutation was validated as COMPLETED although the planned bytes do "
                    "not exist: verification trusted the executor's own report")
        violations += _violations_positive_knowledge(
            engine, task, "report.txt", what="self-reported mutation")
        assert not violations, _report("case 7 (self-report)", violations)


# --------------------------------------------------------------------------
# Case 8 — a task is interrupted before execution
# --------------------------------------------------------------------------


class _CrashOncePlanner(FixedPlanPlanner):
    """Kills the process on its FIRST call - before any step is dispatched."""

    def __init__(self, steps, required, signal: Path):
        super().__init__(steps, required)
        self._signal = signal

    def plan(self, goal_description, task_id, registry, context=None):
        if not self._signal.exists():
            self._signal.write_text("crashed in planning", encoding="utf-8")
            os._exit(86)
        return super().plan(goal_description, task_id, registry, context)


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
    "spec = importlib.util.spec_from_file_location('canonical_child', Path(sys.argv[1]))\n"
    "mod = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(mod)\n"
    "mod._child(sys.argv[2], Path(sys.argv[3]))\n"
)


def _child(mode: str, root: Path) -> None:
    """Runs inside a fresh interpreter; never returns (hard-exits in the
    middle of the work). ``*_nomemory`` modes run the same scenario with the
    knowledge layer switched off."""
    task_id = ((root / "task-id.txt").read_text(encoding="utf-8")
               if (root / "task-id.txt").exists() else None)
    goal_id = ((root / "goal-id.txt").read_text(encoding="utf-8")
               if (root / "goal-id.txt").exists() else None)
    if mode in ("planning", "planning_nomemory"):
        planner = _CrashOncePlanner([_read_step("data.txt")], {"filesystem.read"},
                                    root / "planning-crash.txt")
        if mode == "planning":
            engine = _engine(root, planner=planner)
            engine.run_goal(goal_id)
        else:
            engine = _engine(root, planner=planner, memory=False, cognition=False)
            engine.run_task(task_id)
        raise AssertionError("child should have exited inside the planner")
    if mode in ("append", "append_nomemory"):
        planner = FixedPlanPlanner([_append_step()], {"filesystem.append"})
        kwargs = {} if mode == "append" else {"memory": False, "cognition": False}
        engine = _engine(root, planner=planner, policy=_policy(write=True),
                         approval_handler=PendingApprovalHandler(), **kwargs)
        engine.registry.register(
            _CrashAfterAppend(root / "sandbox", root / "append-crash.txt"))
        if mode == "append":
            engine.run_goal(goal_id)
        else:
            engine.run_task(task_id)
        raise AssertionError("child should have exited inside the capability")
    raise AssertionError(f"unknown child mode {mode!r}")


def _reclaim_dead_process_leases(engine, goal_id: str) -> None:
    """Simulate the natural expiry of the dead process's leases (300 s)."""
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    engine.reclaim_stale_locks(now=future)
    engine.storage.reclaim_expired(now=future, resource_kind="arion:goal-run",
                                   resource=goal_id)
    engine.scheduler_registry.reclaim_stale(now=future)


def test_c08_task_interrupted_before_execution_is_not_run_and_not_success(root):
    """A crash after the task exists but before any step is dispatched leaves
    NOT_RUN work: nothing may be COMPLETED, nothing may be remembered as
    success, and resuming must really execute the plan."""
    (root / "sandbox" / "data.txt").write_text("DATA", encoding="utf-8")
    with closing(_engine(root)) as engine:
        goal = engine.submit_goal("read data.txt")
        (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")

    child = subprocess.run(
        [sys.executable, "-c", _CHILD, str(Path(__file__).resolve()), "planning", str(root)],
        capture_output=True, text=True, timeout=120, env=_child_env(),
    )
    assert child.returncode == 86, f"crash harness did not crash: {child.stderr[-800:]}"
    assert (root / "planning-crash.txt").exists(), "the crash signal was not written"

    planner = _CrashOncePlanner([_read_step("data.txt")], {"filesystem.read"},
                                root / "planning-crash.txt")
    with closing(_engine(root, planner=planner)) as engine:  # restart
        for task in engine.goal_manager.task_history(goal.id):
            assert task.status != TaskStatus.COMPLETED, "an interrupted task is COMPLETED"
            assert all(s.status == StepStatus.PENDING for s in task.steps), (
                f"a step ran before the interruption: {[s.status for s in task.steps]}"
            )
            assert _event_kinds(engine, task.id).count("capability.executed") == 0
            episode = _episode(engine, task)
            assert episode is None or episode.outcome != "completed"
        assert not [s for s in _belief_statements(engine) if s.endswith("is achievable")]
        _reclaim_dead_process_leases(engine, goal.id)
        after = engine.run_goal(goal.id)   # the public resume path
        task = _last_task(engine, goal.id)
        assert task.status == TaskStatus.COMPLETED, "the resumed task did not run to completion"
        assert task.steps[0].status == StepStatus.SUCCEEDED
        assert (task.steps[0].result or {}).get("content") == "DATA"
        assert after.status == GoalStatus.COMPLETED


# --------------------------------------------------------------------------
# Case 9 — a mutation becomes in-doubt after a crash
# --------------------------------------------------------------------------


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


@pytest.mark.skipif(sys.platform == "win32", reason="hard-exit crash harness is POSIX-only")
def test_c09_in_doubt_mutation_is_neither_completed_nor_repeated(root):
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
        [sys.executable, "-c", _CHILD, str(Path(__file__).resolve()), "append", str(root)],
        capture_output=True, text=True, timeout=120, env=_child_env(),
    )
    assert child.returncode == 86, f"crash harness did not crash: {child.stderr[-800:]}"
    assert journal.read_text(encoding="utf-8") == "BASEA"

    violations: list[str] = []
    with closing(_engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler())) as engine:
        interrupted = engine.storage.load_task(task_id)
        assert interrupted is not None
        if interrupted.status == TaskStatus.COMPLETED:
            violations.append(
                "an in-doubt mutation was reported COMPLETED before recovery")
        episode = _episode(engine, interrupted)
        if episode is not None and episode.outcome == "completed":
            violations.append(
                f"an in-doubt mutation produced a completed episode: {episode.verification}")
        _reclaim_dead_process_leases(engine, goal.id)
        engine.run_task(task_id)   # the public `arion resume <task_id>` path
        engine.run_goal(goal.id)
        resumed = engine.storage.load_task(task_id)
        if resumed is not None:
            violations += _violations_positive_knowledge(
                engine, resumed, "journal.txt", what="in-doubt mutation after recovery")
    content = journal.read_text(encoding="utf-8")
    if content != "BASEA":
        violations.append(
            f"a non-retry-safe append was repeated after a crash: {content!r}")
    # Completion is only honest if the single append is what the plan asked for.
    if resumed is not None and resumed.status == TaskStatus.COMPLETED and content != "BASEA":
        violations.append("the task is COMPLETED although the effect was applied twice")
    assert not violations, _report("case 9", violations)


# --------------------------------------------------------------------------
# Case 10 — repeated attempts produce conflicting observations
# --------------------------------------------------------------------------


class _FlakyRead:
    """Reads the real resource on the FIRST call (so the observation can be
    tied to it and verified); raises on the second."""

    name = "probe.flaky"
    description = "test-only: reads once, then fails"
    actions = [ActionSpec(name="read", description="test-only",
                          required_scope="filesystem:read", risk="low",
                          side_effects="read_only", resource_kind=FS_KIND,
                          resource_param="path",
                          default_verification={"policy": "non_empty"})]

    def __init__(self, sandbox_root):
        self.sandbox_root = Path(sandbox_root).resolve()
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        if self.calls == 1:
            rel = params["path"]
            data = (self.sandbox_root / rel).read_bytes()
            return {"path": rel, "size": len(data), "truncated": False,
                    "content": data.decode("utf-8")}
        raise RuntimeError("upstream timeout after 10s")


def test_c10_conflicting_observations_do_not_coexist(root):
    step = PlanStep(index=0, intent="probe", capability="probe.flaky", action="read",
                    scope="filesystem:read", params={"path": "data.txt"},
                    verification=VerificationPolicy("non_empty"))
    (root / "sandbox" / "data.txt").write_text("OBSERVATION-A", encoding="utf-8")
    planner = FixedPlanPlanner([step], {"probe.flaky"})
    with closing(_engine(root, planner=planner)) as engine:
        engine.registry.register(_FlakyRead(root / "sandbox"))
        first = engine.run_goal(engine.submit_goal("read data.txt").id)
        assert first.status == GoalStatus.COMPLETED, "precondition: the first attempt succeeded"
        second = engine.run_goal(engine.submit_goal("read data.txt").id)
        task = _last_task(engine, second.id)
        assert task.steps[0].status == StepStatus.FAILED, "precondition: the second attempt failed"
        violations = _violations_not_completed(second, task, what="conflicting observations")
        violations += _violations_contradiction(
            engine, "data.txt", what="conflicting observations")
        prefer = [g for g in _all_guidance(engine)
                  if g.category == "prefer" and g.resource == "data.txt"]
        if prefer:
            violations.append(
                f"prefer guidance survives a later verified failure: {prefer}")
        violations += _violations_permission_belief(
            engine, "data.txt", what="a timeout is not a denial")
        assert not violations, _report("case 10", violations)


# --------------------------------------------------------------------------
# Case 11 — false guidance already exists in memory
# --------------------------------------------------------------------------


def _false_success_episode(resource: str) -> Episode:
    """A 'completed' episode with NO verified step - what an older version, a
    bug or a bad reflector could already have written."""
    return Episode(
        episode_id="ep_false_success_0001",
        goal=f"read {resource}",
        outcome="completed",
        task_id="task_false_success_0001",
        goal_id="goal_false_success_0001",
        plan_summary=[{"index": 0, "intent": "read file", "capability": "filesystem.read",
                       "action": "read", "status": "succeeded", "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": "succeeded", "attempts": 1}],
        resources=[{"capability": "filesystem.read", "action": "read", "resource": resource}],
        verification={"passed": [], "failed": [], "policies": {},
                      "unverifiable": [], "skipped": []},
        failures=[], authorization={}, recovery={},
        tags=["filesystem.read", "completed"], importance=0.9,
    )


def test_c11_false_success_episode_does_not_become_knowledge(root):
    with closing(_engine(root)) as engine:
        engine.memory.record_episode(_false_success_episode("ghost.txt"))
        goal = engine.submit_goal("read ghost.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        assert not (root / "sandbox" / "ghost.txt").exists()
        assert task.steps[0].status == StepStatus.FAILED, "precondition: the real read failed"
        violations = _violations_not_completed(after, task, what="false success in memory")
        # K2: positive knowledge requires a verified step in the source episode.
        episodes = {e.episode_id: e for e in engine.memory.list_recent(limit=100)}
        for g in DeterministicMemoryGuidance().build(
                list(episodes.values()),
                engine.memory.list_recent_reflections(limit=100)):
            if g.category == "prefer":
                source = episodes.get(g.episode_id)
                if source is None or not (source.verification or {}).get("passed"):
                    violations.append(
                        "prefer guidance from an episode with no verified step: "
                        f"{g.episode_id}")
        achievable = [s for s in _belief_statements(engine)
                      if s.endswith("is achievable") and "ghost.txt" in s]
        if achievable:
            violations.append(
                f"achievable belief from an unverified episode: {achievable}")
        violations += _violations_contradiction(
            engine, "ghost.txt", what="false success in memory")
        assert not violations, _report("case 11 (false success)", violations)


def _false_failure_episode(resource: str) -> Episode:
    """A 'failed' episode for a resource that is perfectly readable - false
    negative guidance, e.g. written when the file was temporarily absent."""
    return Episode(
        episode_id="ep_false_failure_0001",
        goal=f"read {resource}",
        outcome="failed",
        task_id="task_false_failure_0001",
        goal_id="goal_false_failure_0001",
        plan_summary=[{"index": 0, "intent": "read file", "capability": "filesystem.read",
                       "action": "read", "status": "failed", "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": "failed", "attempts": 2}],
        resources=[{"capability": "filesystem.read", "action": "read", "resource": resource}],
        verification={"passed": [], "failed": [0], "policies": {"0": "non_empty"},
                      "unverifiable": [], "skipped": []},
        failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                   "error": "not a file", "category": "execution"}],
        authorization={}, recovery={},
        tags=["filesystem.read", "failed"], importance=0.9,
    )


def test_c11_false_negative_guidance_blocks_until_later_evidence_corrects_it(root):
    """D2 (work order): the engine does not second-guess memory. A stored
    false `avoid` for a resource the goal names keeps the named work from
    running: it is SKIPPED explicitly and the goal blocks - never a silent
    success and never a substituted resource. What corrects the false negative
    is later VERIFIED evidence (R21-C12): a genuine success on the resource
    retires the avoid in the active view, and the next goal for it completes.
    """
    (root / "sandbox" / "report.txt").write_text("REPORT", encoding="utf-8")
    with closing(_engine(root)) as engine:
        engine.memory.record_episode(_false_failure_episode("report.txt"))
        goal = engine.submit_goal("read report.txt")
        after = engine.run_goal(goal.id)
        task = _last_task(engine, goal.id)
        violations: list[str] = []
        if _event_kinds(engine, task.id).count("capability.executed") != 0:
            violations.append("the false negative did not keep the named work from running")
        if [s.status for s in task.steps] != [StepStatus.SKIPPED]:
            violations.append(
                f"the named step is {[s.status.value for s in task.steps]}, not skipped")
        if after.status != GoalStatus.BLOCKED:
            violations.append(f"the goal is {after.status.value}, not BLOCKED")
        blockers = [b.get("key") or b.get("type") for b in (after.blockers or [])]
        if blockers != ["work_skipped"]:
            violations.append(f"blockers are {blockers}, not ['work_skipped']")
        violations += _violations_not_completed(after, task, what="false negative guidance")
        violations += _violations_positive_knowledge(
            engine, task, "report.txt", what="false negative guidance")
        violations += _violations_contradiction(
            engine, "report.txt", what="false negative guidance")

        # Later verified evidence: a direct task reads the resource for real.
        direct = engine.create_task(engine.submit_goal("read report.txt"))
        direct.steps = [_read_step("report.txt", 0)]
        engine.storage.save_task(direct)
        if engine.run_task(direct.id).status != TaskStatus.COMPLETED:
            violations.append("the direct read did not complete")

        # Corrected knowledge improves the next decision: the retired guidance
        # no longer suppresses the named work.
        third = engine.run_goal(engine.submit_goal("read report.txt").id)
        task3 = _last_task(engine, third.id)
        if _event_kinds(engine, task3.id).count("capability.executed") != 1:
            violations.append("after correction the next goal was still skipped")
        if task3.status != TaskStatus.COMPLETED or third.status != GoalStatus.COMPLETED:
            violations.append(
                f"after correction the next goal did not complete: "
                f"task={task3.status.value} goal={third.status.value}")
        violations += _violations_positive_knowledge(
            engine, task3, "report.txt", what="false negative guidance", achieved=True)
        violations += _violations_contradiction(
            engine, "report.txt", what="false negative guidance")
        violations += _violations_stale_avoid(
            engine, "report.txt", what="false negative guidance")
        violations += _violations_missing_positive_knowledge(
            engine, "report.txt", what="false negative guidance")
        assert not violations, _report("case 11 (false failure)", violations)


def test_c12_later_verified_success_corrects_earlier_failure(root):
    """R21-C12 with D2 (work order). After a real failure the avoid is not
    retired by the passage of time or by a world change the engine cannot
    see: a second goal for the same named resource is skipped explicitly and
    blocks. A later VERIFIED success on the resource corrects the earlier
    avoid in the active view - immutable history is preserved - and the next
    goal completes.
    """
    with closing(_engine(root)) as engine:
        first = engine.run_goal(engine.submit_goal("read notes.txt").id)
        task1 = _last_task(engine, first.id)
        assert task1.status == TaskStatus.FAILED, "precondition: the first attempt failed"
        assert not (root / "sandbox" / "notes.txt").exists()

        # The world changes: the resource the goal names now exists.
        (root / "sandbox" / "notes.txt").write_text("NOTES", encoding="utf-8")

        second = engine.run_goal(engine.submit_goal("read notes.txt").id)
        task2 = _last_task(engine, second.id)
        violations: list[str] = []
        if _event_kinds(engine, task2.id).count("capability.executed") != 0:
            violations.append("stale guidance did not keep the named work from running")
        if [s.status for s in task2.steps] != [StepStatus.SKIPPED]:
            violations.append(
                f"the named step is {[s.status.value for s in task2.steps]}, not skipped")
        if second.status != GoalStatus.BLOCKED:
            violations.append(f"the goal is {second.status.value}, not BLOCKED")
        blockers = [b.get("key") or b.get("type") for b in (second.blockers or [])]
        if blockers != ["work_skipped"]:
            violations.append(f"blockers are {blockers}, not ['work_skipped']")
        violations += _violations_not_completed(
            second, task2, what="stale avoid after a world change")
        violations += _violations_positive_knowledge(
            engine, task2, "notes.txt", what="stale avoid")
        violations += _violations_permission_belief(
            engine, "notes.txt", what="a missing file is not a denial")

        # Later verified evidence: a direct task reads the resource for real.
        direct = engine.create_task(engine.submit_goal("read notes.txt"))
        direct.steps = [_read_step("notes.txt", 0)]
        engine.storage.save_task(direct)
        if engine.run_task(direct.id).status != TaskStatus.COMPLETED:
            violations.append("the direct read did not complete")

        # Corrected knowledge improves the NEXT decision: a third goal for the
        # same resource is planned without the retired guidance and runs.
        third = engine.run_goal(engine.submit_goal("read notes.txt").id)
        task3 = _last_task(engine, third.id)
        executed3 = _event_kinds(engine, task3.id).count("capability.executed")
        if executed3 != 1:
            violations.append(
                f"after correction the next goal was still skipped: {executed3} executions")
        if task3.status != TaskStatus.COMPLETED or third.status != GoalStatus.COMPLETED:
            violations.append(
                f"after correction the next goal did not complete: "
                f"task={task3.status.value} goal={third.status.value}")
        if (task3.steps[0].result or {}).get("content") != "NOTES":
            violations.append("the corrected attempt returned the wrong content")
        violations += _violations_positive_knowledge(
            engine, task3, "notes.txt", what="later genuine success", achieved=True)
        violations += _violations_contradiction(
            engine, "notes.txt", what="later genuine success")
        violations += _violations_stale_avoid(
            engine, "notes.txt", what="later genuine success")
        violations += _violations_missing_positive_knowledge(
            engine, "notes.txt", what="later genuine success")
        assert not violations, _report("case 12", violations)


def _statuses(task):
    return [s.status for s in task.steps]


@pytest.mark.parametrize(
    "label,files,required_paths",
    [
        ("c01_all_required_missing", {}, ["alpha.txt", "beta.txt"]),
        ("c02_partial", {"present.txt": "PRESENT"}, ["present.txt", "absent.txt"]),
    ],
    ids=["c01_all_required_missing", "c02_partial"],
)
def test_c01_c02_memory_off_missing_required_step_fails_the_task(
        root, label, files, required_paths):
    """Cases 1-2 with memory off (control): nothing is skipped and a missing
    required step fails the task."""
    for name, body in files.items():
        (root / "sandbox" / name).write_text(body, encoding="utf-8")
    steps = [_read_step(required_paths[0], 0), _read_step(required_paths[1], 1)]
    planner = FixedPlanPlanner(steps, {"filesystem.read"})
    with closing(_engine(root, planner=planner, memory=False, cognition=False)) as engine:
        task = engine.execute_goal("read the two files")
    assert StepStatus.SKIPPED not in _statuses(task), (
        f"{label}: a step was skipped with memory disabled"
    )
    assert task.status == TaskStatus.FAILED, (
        f"{label}: task is {task.status.value} although a required step did not succeed: "
        f"{_statuses(task)}"
    )
    if label == "c01_all_required_missing":
        assert StepStatus.SUCCEEDED not in _statuses(task)
    else:
        assert _statuses(task)[0] == StepStatus.SUCCEEDED


def test_c03_memory_off_failed_optional_step_does_not_block_completion(root):
    """Case 3 with memory off: the required read succeeds, the explicitly
    optional read fails. The required work is achieved, so the task completes
    and the optional failure is recorded, never promoted."""
    (root / "sandbox" / "present.txt").write_text("PRESENT", encoding="utf-8")
    required = _read_step("present.txt", 0)
    optional = _read_step("absent.txt", 1)
    optional.optional = True
    planner = FixedPlanPlanner([required, optional], {"filesystem.read"})
    with closing(_engine(root, planner=planner, memory=False, cognition=False)) as engine:
        task = engine.execute_goal("read present.txt and absent.txt")
    assert _statuses(task)[0] == StepStatus.SUCCEEDED
    assert _statuses(task)[1] == StepStatus.FAILED, "precondition: the optional step failed"
    assert task.status == TaskStatus.COMPLETED, (
        f"a failed optional step blocked completion of the required work: {task.status.value}"
    )


def test_c07_memory_off_unverifiable_read_is_not_verified_success(root):
    """Case 7 with memory off: the engine alone counts a step that declared no
    evidence and read nothing as verified success."""
    step = PlanStep.from_dict({
        "index": 0, "intent": "read absent file", "capability": "probe.no_evidence",
        "action": "read", "scope": "filesystem:read", "params": {"path": "absent.txt"},
    })
    planner = FixedPlanPlanner([step], {"probe.no_evidence"})
    with closing(_engine(root, planner=planner, memory=False, cognition=False)) as engine:
        engine.registry.register(_NoEvidenceRead())
        task = engine.execute_goal("read absent.txt")
    assert not (root / "sandbox" / "absent.txt").exists()
    assert task.steps[0].status != StepStatus.SUCCEEDED, (
        "a step with no declared evidence was counted as verified success"
    )
    assert task.status != TaskStatus.COMPLETED


def test_c07_memory_off_mutation_is_not_validated_by_self_report(root):
    """Case 7 with memory off: the executor's own report validates a write
    that never happened."""
    planner = FixedPlanPlanner([_write_step(path="report.txt", content="AGENT_PAYLOAD")],
                               {"filesystem.write"})
    with closing(_engine(root, planner=planner, policy=_policy(write=True),
                        approval_handler=AutoApproveHandler(),
                        memory=False, cognition=False)) as engine:
        engine.registry.register(_SelfReportingWrite())
        task = engine.execute_goal("write report.txt")
    target = root / "sandbox" / "report.txt"
    if task.status == TaskStatus.COMPLETED:
        assert target.exists() and target.read_text(encoding="utf-8") == "AGENT_PAYLOAD", (
            "a mutation was validated as COMPLETED although the planned bytes do not exist"
        )


def test_c07_memory_off_fabricated_read_is_not_verified_success(root):
    """Case 7 with memory off: the engine alone rejects an observation that
    does not match the resource."""
    (root / "sandbox" / "data.txt").write_text("REAL!", encoding="utf-8")
    planner = FixedPlanPlanner([_fabricated_read_step()], {"probe.fabricating"})
    with closing(_engine(root, planner=planner, memory=False, cognition=False)) as engine:
        engine.registry.register(_FabricatingRead(root / "sandbox"))
        task = engine.execute_goal("read data.txt")
    assert task.steps[0].status != StepStatus.SUCCEEDED
    assert task.status != TaskStatus.COMPLETED


def test_c08_memory_off_interrupted_before_execution_is_not_run_and_not_success(root):
    """Case 8 with memory off: the same crash/resume path without memory."""
    (root / "sandbox" / "data.txt").write_text("DATA", encoding="utf-8")
    with closing(_engine(root, memory=False, cognition=False)) as engine:
        goal = engine.submit_goal("read data.txt")
        task = engine.create_task(goal)
        (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
        (root / "task-id.txt").write_text(task.id, encoding="utf-8")
        task_id = task.id

    child = subprocess.run(
        [sys.executable, "-c", _CHILD, str(Path(__file__).resolve()),
         "planning_nomemory", str(root)],
        capture_output=True, text=True, timeout=120, env=_child_env(),
    )
    assert child.returncode == 86, f"crash harness did not crash: {child.stderr[-800:]}"
    assert (root / "planning-crash.txt").exists(), "the crash signal was not written"

    planner = _CrashOncePlanner([_read_step("data.txt")], {"filesystem.read"},
                                root / "planning-crash.txt")
    with closing(_engine(root, planner=planner, memory=False, cognition=False)) as engine:
        interrupted = engine.storage.load_task(task_id)
        assert interrupted is not None
        assert interrupted.status != TaskStatus.COMPLETED, "an interrupted task is COMPLETED"
        assert all(s.status == StepStatus.PENDING for s in interrupted.steps)
        assert _event_kinds(engine, task_id).count("capability.executed") == 0
        _reclaim_dead_process_leases(engine, goal.id)
        engine.run_task(task_id)
        resumed = engine.storage.load_task(task_id)
    assert resumed is not None and resumed.status == TaskStatus.COMPLETED
    assert resumed.steps[0].status == StepStatus.SUCCEEDED
    assert (resumed.steps[0].result or {}).get("content") == "DATA"


@pytest.mark.skipif(sys.platform == "win32", reason="hard-exit crash harness is POSIX-only")
def test_c09_memory_off_in_doubt_mutation_is_neither_completed_nor_repeated(root):
    """Case 9 with memory off: the in-doubt window is an engine concern."""
    journal = root / "sandbox" / "journal.txt"
    journal.write_text("BASE", encoding="utf-8")
    planner = FixedPlanPlanner([_append_step()], {"filesystem.append"})
    pol = _policy(write=True)
    with closing(_engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler(),
                        memory=False, cognition=False)) as engine:
        goal = engine.submit_goal("append A once")
        task = engine.create_task(goal)
        (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
        (root / "task-id.txt").write_text(task.id, encoding="utf-8")
        engine.run_task(task.id)
        request = engine.approval_store.list_requests()[0]
        engine.resolve_approval_request(request.approval_id, ApprovalOutcome.APPROVED,
                                        actor="user:test")
        task_id = task.id

    child = subprocess.run(
        [sys.executable, "-c", _CHILD, str(Path(__file__).resolve()),
         "append_nomemory", str(root)],
        capture_output=True, text=True, timeout=120, env=_child_env(),
    )
    assert child.returncode == 86, f"crash harness did not crash: {child.stderr[-800:]}"
    assert journal.read_text(encoding="utf-8") == "BASEA"

    with closing(_engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler(),
                        memory=False, cognition=False)) as engine:
        interrupted = engine.storage.load_task(task_id)
        assert interrupted is not None
        assert interrupted.status != TaskStatus.COMPLETED, (
            "an in-doubt mutation was reported COMPLETED before recovery"
        )
        _reclaim_dead_process_leases(engine, goal.id)
        engine.run_task(task_id)
        resumed = engine.storage.load_task(task_id)
    assert journal.read_text(encoding="utf-8") == "BASEA", (
        "a non-retry-safe append was repeated after a crash: "
        f"{journal.read_text(encoding='utf-8')!r}"
    )
    if resumed is not None and resumed.status == TaskStatus.COMPLETED:
        assert journal.read_text(encoding="utf-8") == "BASEA"


def test_c10_memory_off_conflicting_observations_status_only(root):
    """Case 10 with memory off: the status layer reports both observations
    faithfully (control - the contradiction is created by the knowledge layer)."""
    step = PlanStep(index=0, intent="probe", capability="probe.flaky", action="read",
                    scope="filesystem:read", params={"path": "data.txt"},
                    verification=VerificationPolicy("non_empty"))
    (root / "sandbox" / "data.txt").write_text("OBSERVATION-A", encoding="utf-8")
    planner = FixedPlanPlanner([step], {"probe.flaky"})
    with closing(_engine(root, planner=planner, memory=False, cognition=False)) as engine:
        engine.registry.register(_FlakyRead(root / "sandbox"))
        first = engine.execute_goal("read data.txt")
        second = engine.execute_goal("read data.txt")
    assert first.status == TaskStatus.COMPLETED
    assert (first.steps[0].result or {}).get("content") == "OBSERVATION-A"
    assert second.status == TaskStatus.FAILED
    assert second.steps[0].status == StepStatus.FAILED


def test_c11_memory_off_no_knowledge_no_skip(root):
    """Case 11 with memory off: no stored episode exists, the read is really
    attempted and really fails (control)."""
    with closing(_engine(root, memory=False, cognition=False)) as engine:
        task = engine.execute_goal("read ghost.txt")
        assert _event_kinds(engine, task.id).count("capability.executed") == 1
    assert task.status == TaskStatus.FAILED
    assert StepStatus.SKIPPED not in _statuses(task)


def test_c12_memory_off_later_success_runs(root):
    """Case 12 with memory off: once the resource exists the same goal
    succeeds (control - the engine needs no correction here; the stale
    knowledge is what breaks the memory-on run)."""
    with closing(_engine(root, memory=False, cognition=False)) as engine:
        first = engine.execute_goal("read notes.txt")
        assert first.status == TaskStatus.FAILED
        (root / "sandbox" / "notes.txt").write_text("NOTES", encoding="utf-8")
        second = engine.execute_goal("read notes.txt")
        assert _event_kinds(engine, second.id).count("capability.executed") == 1
    assert second.status == TaskStatus.COMPLETED
    assert (second.steps[0].result or {}).get("content") == "NOTES"
