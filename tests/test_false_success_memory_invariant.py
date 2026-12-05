"""Permanent invariant: work that was skipped, denied, failed or left
unverified can never become validated success or reliable knowledge.

Central integration round, special priority. The question this file answers
end to end is: *can Arion incorrectly believe it completed a task, retain
that belief, and then make future decisions based on it?*

The chain that would carry such a belief is

    task outcome -> episode -> reflection -> guidance -> belief
                 -> strategy selection / plan transformation

and every link is exercised here through the real engine, the real memory
store and the real cognitive store (`arion.bootstrap.build_engine`). For each
class of non-success the test asserts BOTH halves of the invariant:

  1. no VALIDATED SUCCESS   - the goal is not COMPLETED and the episode for
     the task is not `completed` / `recovered`;
  2. no RELIABLE KNOWLEDGE  - no reflection claims the work succeeded, no
     `prefer` guidance names a resource whose work never happened, no belief
     says the approach is "achievable", and the strategy selector does not
     return `capability_verified` for that goal.

A positive control proves the invariant is not "never learn": a genuinely
successful, verified task still yields a `completed` episode, `prefer`
guidance and an "achievable" belief.

Why this is not redundant with the per-finding suites: F03 stops the GOAL from
completing on skipped work, but the memory layer derives its own outcome from
the TASK, so a task that finished with a skipped step was still recorded as a
`completed` episode ("All planned steps succeeded and passed verification",
`prefer` guidance, "achievable" belief). This file pins the memory half.
"""

from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.cognition.strategy import StrategySelector
from arion.memory.guidance import build_guidance_for_episode
from arion.memory.lifecycle import build_episode_from_task, episode_outcome_for
from arion.memory.models import ContextBudget, EpisodeFilter
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.observability.events import AuditEvent
from arion.orchestration.authz import ResourcePolicy
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)

SUCCESS_CLAIM_PHRASES = (
    "all planned steps succeeded",
    "is achievable",
    "reuse a similar plan",
    "prior success",
)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def _step(index=0, status="succeeded", capability="filesystem.read", action="read",
          path="notes.txt", verification=VerificationPolicy("non_empty"), reason=None):
    return PlanStep(
        index=index, intent=f"step {index}", capability=capability, action=action,
        scope="filesystem:read", params={"path": path}, status=StepStatus(status),
        verification=verification, skipped_reason=reason,
    )


def _task(steps, status=TaskStatus.COMPLETED, task_id="task_x"):
    return Task(
        id=task_id, goal_id="goal_x", description="read notes.txt",
        status=status, steps=steps, plan_version=1,
    )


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


def _engine(tmp_path, planner=None, policy=None, capabilities=()):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        tmp_path / "invariant.db", sandbox, planner=planner, policy=policy,
        model_config=OFFLINE,
    )
    for capability in capabilities:
        engine.registry.register(capability)
    return engine, sandbox


def _knowledge(engine, description):
    """Everything the next decision would read from memory and cognition."""
    episodes = engine.memory.search_episodes(EpisodeFilter())
    reflections = engine.memory.list_recent_reflections(limit=50)
    context = build_planning_context(MemoryRetriever(engine.memory), description, ContextBudget())
    beliefs = list(engine.cognition.snapshot().beliefs or [])
    return episodes, reflections, list(context.guidance), beliefs


def _assert_no_success_knowledge(engine, *, task_id, capability, action, resource, description):
    episodes, reflections, guidance, beliefs = _knowledge(engine, description)
    episode = next((e for e in episodes if e.task_id == task_id), None)
    assert episode is not None, "the task must have produced an episode"

    # 1. no validated success
    assert episode.outcome not in ("completed", "recovered"), (
        f"a non-success task was recorded as {episode.outcome!r}"
    )

    # 2a. no reflection claims the work succeeded
    for reflection in reflections:
        if reflection.episode_id != episode.episode_id:
            continue
        text = " ".join([reflection.why, reflection.lesson, reflection.recommendation]).lower()
        for phrase in SUCCESS_CLAIM_PHRASES:
            assert phrase not in text, f"reflection claims success: {text!r}"

    # 2b. no `prefer` for work that never happened
    wrong = [
        g for g in guidance
        if g.category == "prefer" and g.capability == capability
        and g.action == action and g.resource == resource
    ]
    assert not wrong, f"prefer guidance for work that never happened: {wrong}"

    # 2c. no belief that the approach is achievable
    wrong = [b for b in beliefs if "achievable" in b.statement.lower() and resource in b.statement]
    assert not wrong, f"belief that non-success work is achievable: {wrong}"

    # 2d. the decision itself: with no guidance to mask it, the retained
    #     beliefs must not select `capability_verified` for this goal.
    strategy = StrategySelector().select(
        description, beliefs,
        {"registered_capabilities": {"value": engine.registry.list()}},
        guidance=[],
    )
    assert strategy.name != "capability_verified", (
        f"strategy {strategy.name!r} was selected from non-success experience"
    )
    return episode


# --------------------------------------------------------------------------
# unit: the pure outcome / episode / guidance / reflection functions
# --------------------------------------------------------------------------


def test_completed_task_with_a_skipped_step_is_not_a_completed_episode():
    task = _task([_step(0, "skipped", reason="prior failure (execution): not a file")])
    assert episode_outcome_for(task) == "failed"


def test_completed_task_with_an_unverified_success_is_not_a_completed_episode():
    task = _task([_step(0, "succeeded", verification=None)])
    assert episode_outcome_for(task) == "failed"


def test_recovered_task_with_a_skipped_step_is_not_a_recovered_episode():
    task = _task([_step(0, "skipped", reason="prior failure")])
    resumed = [AuditEvent(kind="task.resumed", task_id=task.id, detail={"mid_execution": True})]
    assert episode_outcome_for(task, resumed) == "failed"


def test_fully_succeeded_task_is_still_completed():
    task = _task([_step(0, "succeeded"), _step(1, "succeeded", action="list", path=".")])
    assert episode_outcome_for(task) == "completed"
    resumed = [AuditEvent(kind="task.resumed", task_id=task.id, detail={"mid_execution": True})]
    assert episode_outcome_for(task, resumed) == "recovered"


def test_skipped_step_is_recorded_as_a_typed_failure_not_as_success():
    task = _task([
        _step(0, "succeeded", action="list", path="."),
        _step(1, "skipped", reason="prior failure (execution): not a file: 'notes.txt'"),
    ])
    episode = build_episode_from_task(task)
    assert episode.outcome == "failed"
    assert episode.verification["skipped"] == [1]
    assert episode.verification["passed"] == [0]
    skipped = [f for f in episode.failures if f["category"] == "skipped_work"]
    assert [f["step"] for f in skipped] == [1]
    assert "prior failure" in skipped[0]["error"]
    assert "outcome:failed" in episode.tags
    assert "category:skipped_work" in episode.tags


def test_unverified_success_is_recorded_as_a_typed_failure():
    task = _task([_step(0, "succeeded", verification=None)])
    episode = build_episode_from_task(task)
    assert episode.outcome == "failed"
    assert episode.verification["unverifiable"] == [0]
    assert [f["category"] for f in episode.failures] == ["unverified"]


def test_skipped_work_yields_no_guidance():
    """Nothing was learned: the resource was never tried, so the episode
    produces neither `prefer` nor a new `avoid`."""
    task = _task([_step(0, "skipped", reason="prior failure (execution): not a file")])
    episode = build_episode_from_task(task)
    assert build_guidance_for_episode(episode) is None
    assert build_guidance_for_episode(episode, DeterministicReflector().reflect(episode)) is None


def test_unverified_work_yields_no_guidance():
    task = _task([_step(0, "succeeded", verification=None)])
    episode = build_episode_from_task(task)
    assert build_guidance_for_episode(episode) is None


def test_skipped_work_reflection_does_not_claim_success():
    task = _task([_step(0, "skipped", reason="prior failure (execution): not a file")])
    reflection = DeterministicReflector().reflect(build_episode_from_task(task))
    text = " ".join([reflection.why, reflection.lesson, reflection.recommendation]).lower()
    for phrase in SUCCESS_CLAIM_PHRASES:
        assert phrase not in text
    assert "skipped" in text or "unverified" in text


class _Registry:
    """Minimal registry: declares `path` as the resource param of read/list."""

    def action_spec(self, capability, action):
        return ActionSpec(
            name=action, description="", required_scope="filesystem:read",
            risk="low", side_effects="read_only", param_schema={"path": "str"},
            resource_kind="path", resource_param="path",
        )


def test_real_failure_still_yields_avoid_guidance():
    task = _task([_step(0, "failed")], status=TaskStatus.FAILED)
    task.steps[0].error = "not a file: 'notes.txt'"
    episode = build_episode_from_task(task, registry=_Registry())
    guidance = build_guidance_for_episode(episode)
    assert episode.outcome == "failed"
    assert guidance is not None and guidance.category == "avoid"
    assert guidance.resource == "notes.txt"
    assert guidance.reason.startswith("prior failure (execution)")


def test_real_success_still_yields_prefer_guidance():
    task = _task([_step(0, "succeeded")])
    episode = build_episode_from_task(task, registry=_Registry())
    guidance = build_guidance_for_episode(episode)
    assert episode.outcome == "completed"
    assert guidance is not None and guidance.category == "prefer"
    assert guidance.resource == "notes.txt"


def test_mixed_episode_avoids_only_the_step_that_really_failed():
    """A skipped step next to a real failure must not capture the `avoid`."""
    task = _task([
        _step(0, "skipped", reason="prior failure (execution): not a file: 'notes.txt'"),
        _step(1, "failed", path="other.txt"),
    ], status=TaskStatus.FAILED)
    task.steps[1].error = "not a file: 'other.txt'"
    episode = build_episode_from_task(task, registry=_Registry())
    guidance = build_guidance_for_episode(episode)
    assert guidance is not None and guidance.category == "avoid"
    assert guidance.resource == "other.txt"
    assert "other.txt" in guidance.reason


# --------------------------------------------------------------------------
# end to end: SKIPPED work (the F03 scenario)
# --------------------------------------------------------------------------


def test_skipped_work_never_becomes_success_or_knowledge(tmp_path):
    engine, sandbox = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)          # cycle 1: the read fails (file absent)
        final = engine.run_goal(goal.id)  # cycle 2: memory guidance skips it

        assert final.status.value == "blocked"
        tasks = engine.goal_manager.task_history(goal.id)
        # Canonical outcome contract: a task with a skipped REQUIRED step is
        # FAILED, never COMPLETED (PR #30 kept the task COMPLETED and blocked
        # only the goal). The goal blocker above is unchanged.
        assert [t.status.value for t in tasks] == ["failed", "failed"]
        skipped_task = tasks[-1]
        assert [s.status for s in skipped_task.steps] == [StepStatus.SKIPPED]

        episode = _assert_no_success_knowledge(
            engine, task_id=skipped_task.id, capability="filesystem.read",
            action="read", resource="notes.txt", description="read notes.txt",
        )
        assert episode.verification["skipped"] == [0]
        assert "goal.completed" not in [e.kind for e in engine.storage.list_events()]
    finally:
        engine.close()


def test_skipped_work_knowledge_does_not_survive_a_restart(tmp_path):
    """The false belief must not be retained: a fresh engine over the same
    database reads the same memory and must still see no success."""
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
        _assert_no_success_knowledge(
            engine, task_id=task_id, capability="filesystem.read",
            action="read", resource="notes.txt", description="read notes.txt",
        )
    finally:
        engine.close()


def test_catch_up_learning_does_not_mint_a_success_episode(tmp_path):
    """`learn_from_terminal_tasks` re-derives episodes from stored tasks; it
    must reach the same verdict as the live path."""
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        engine.run_goal(goal.id)
        task_id = engine.goal_manager.task_history(goal.id)[-1].id
        engine.learn_from_terminal_tasks()
        episode = next(e for e in engine.memory.search_episodes(EpisodeFilter())
                       if e.task_id == task_id)
        assert episode.outcome not in ("completed", "recovered")
    finally:
        engine.close()


# --------------------------------------------------------------------------
# end to end: DENIED work
# --------------------------------------------------------------------------


def _write_step(path="denied.txt"):
    return PlanStep(
        index=0, intent="write", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": path, "content": "x", "overwrite": False},
        verification=VerificationPolicy("write_verified"),
    )


def test_denied_work_never_becomes_success_or_knowledge(tmp_path):
    planner = FixedPlanner([_write_step()], {"filesystem.write"})
    engine, sandbox = _engine(tmp_path, planner=planner)  # default policy: no write scope
    try:
        goal = engine.submit_goal("write denied.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert not (sandbox / "denied.txt").exists()

        episode = _assert_no_success_knowledge(
            engine, task_id=task.id, capability="filesystem.write",
            action="write", resource="denied.txt", description="write denied.txt",
        )
        assert episode.outcome == "denied"

        # the retained knowledge is a denial, and a later attempt is still denied
        _, _, guidance, beliefs = _knowledge(engine, "write denied.txt")
        assert [g.category for g in guidance if g.resource == "denied.txt"] == ["avoid"]
        assert not (sandbox / "denied.txt").exists()
    finally:
        engine.close()


# --------------------------------------------------------------------------
# end to end: FAILED work
# --------------------------------------------------------------------------


def test_failed_work_never_becomes_success_or_knowledge(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")  # file absent -> capability error
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"

        episode = _assert_no_success_knowledge(
            engine, task_id=task.id, capability="filesystem.read",
            action="read", resource="notes.txt", description="read notes.txt",
        )
        assert episode.outcome == "failed"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# end to end: UNVERIFIED work
# --------------------------------------------------------------------------


def _empty_read_capability():
    class EmptyRead:
        name = "probe.empty"
        description = "returns an empty observation"
        calls = 0
        actions = [ActionSpec(
            name="get", description="get", required_scope="filesystem:read",
            risk="low", side_effects="read_only", param_schema={},
        )]

        def execute(self, action, params):
            type(self).calls += 1
            return {}

    return EmptyRead()


def _empty_step():
    return PlanStep(
        index=0, intent="probe", capability="probe.empty", action="get",
        scope="filesystem:read", params={},
        verification=VerificationPolicy("non_empty"), max_attempts=2,
    )


def test_unverified_work_never_becomes_success_or_knowledge(tmp_path):
    capability = _empty_read_capability()
    planner = FixedPlanner([_empty_step()], {"probe.empty"})
    engine, _ = _engine(tmp_path, planner=planner, capabilities=[capability])
    try:
        goal = engine.submit_goal("probe the empty tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert [s.status for s in task.steps] == [StepStatus.FAILED]
        assert capability.calls >= 1

        episode = _assert_no_success_knowledge(
            engine, task_id=task.id, capability="probe.empty", action="get",
            resource="None", description="probe the empty tool",
        )
        assert episode.outcome == "failed"
        assert episode.verification["passed"] == []
    finally:
        engine.close()


def _mutating_capability(sandbox):
    class Mutate:
        name = "probe.mutate"
        description = "applies a side effect, then returns an empty observation"
        calls = 0
        actions = [ActionSpec(
            name="apply", description="apply", required_scope="probe:write",
            risk="low", side_effects="mutating", reversible=False,
            idempotent=False, retry_safe=False, param_schema={},
        )]

        def execute(self, action, params):
            type(self).calls += 1
            (sandbox / "side-effect.txt").write_text("applied", encoding="utf-8")
            return {}

    return Mutate()


def test_unverified_mutation_is_a_recovery_case_not_success(tmp_path):
    capability = _mutating_capability(tmp_path / "sandbox")
    step = PlanStep(
        index=0, intent="mutate", capability="probe.mutate", action="apply",
        scope="probe:write", params={},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )
    policy = ResourcePolicy(allowed_scopes={"probe:write"}, risk_deny=set(), risk_approve=set())
    engine, sandbox = _engine(tmp_path, planner=FixedPlanner([step], {"probe.mutate"}),
                              policy=policy, capabilities=[capability])
    try:
        goal = engine.submit_goal("apply the mutation")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert capability.calls == 1                      # never retried
        assert (sandbox / "side-effect.txt").exists()     # the effect did happen
        assert len(engine.recovery_store.list_recoveries()) == 1

        episode = _assert_no_success_knowledge(
            engine, task_id=task.id, capability="probe.mutate", action="apply",
            resource="None", description="apply the mutation",
        )
        assert episode.outcome == "failed"
    finally:
        engine.close()


def test_no_episode_ever_records_a_success_without_a_verification_policy(tmp_path):
    """Defensive: an engine run must never produce an episode whose
    `unverifiable` list is non-empty (a success with no verification)."""
    engine, sandbox = _engine(tmp_path)
    try:
        (sandbox / "notes.txt").write_text("present", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        for episode in engine.memory.search_episodes(EpisodeFilter()):
            assert episode.verification["unverifiable"] == []
    finally:
        engine.close()


# --------------------------------------------------------------------------
# positive control: real success still teaches
# --------------------------------------------------------------------------


def test_real_verified_success_still_becomes_prefer_and_achievable(tmp_path):
    engine, sandbox = _engine(tmp_path)
    try:
        (sandbox / "notes.txt").write_text("present", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "completed"

        episodes, reflections, guidance, beliefs = _knowledge(engine, "read notes.txt")
        episode = next(e for e in episodes if e.task_id == task.id)
        assert episode.outcome == "completed"
        assert episode.verification["passed"] == [0]
        assert episode.verification["skipped"] == []
        assert any(g.category == "prefer" and g.resource == "notes.txt" for g in guidance)
        assert any("achievable" in b.statement.lower() and "notes.txt" in b.statement
                   for b in beliefs)
        reflection = next(r for r in reflections if r.episode_id == episode.episode_id)
        assert "achievable" in reflection.lesson.lower()
    finally:
        engine.close()


# --------------------------------------------------------------------------
# the engine itself must not raise a success claim
# --------------------------------------------------------------------------


@pytest.mark.parametrize("status", [TaskStatus.FAILED, TaskStatus.AWAITING_APPROVAL])
def test_non_terminal_success_statuses_are_never_completed_episodes(status):
    task = _task([_step(0, "failed")], status=status)
    assert episode_outcome_for(task) == "failed"


def test_raising_capability_never_becomes_success_or_knowledge(tmp_path):
    """A capability that raises is FAILED work, whatever its result shape."""
    class Raising:
        name = "probe.raising"
        description = "always raises"
        actions = [ActionSpec(
            name="get", description="get", required_scope="filesystem:read",
            risk="low", side_effects="read_only", param_schema={},
        )]

        def execute(self, action, params):
            raise CapabilityError("tool unavailable")

    step = PlanStep(
        index=0, intent="probe", capability="probe.raising", action="get",
        scope="filesystem:read", params={},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )
    engine, _ = _engine(tmp_path, planner=FixedPlanner([step], {"probe.raising"}),
                        capabilities=[Raising()])
    try:
        goal = engine.submit_goal("probe the raising tool")
        final = engine.run_goal(goal.id)
        assert final.status.value != "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status.value == "failed"
        assert [s.status for s in task.steps] == [StepStatus.FAILED]

        episode = _assert_no_success_knowledge(
            engine, task_id=task.id, capability="probe.raising", action="get",
            resource="None", description="probe the raising tool",
        )
        assert episode.outcome == "failed"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# a goal must not COMPLETE by doing different work than it asked for
# --------------------------------------------------------------------------


def _guidance(category, action, resource, capability="filesystem.read"):
    from arion.memory.guidance import MemoryGuidance

    return MemoryGuidance(
        guidance_id=f"g_{category}_{action}_{resource}", category=category,
        capability=capability, action=action, resource=resource,
        reason="prior failure (execution): not a file", episode_id="ep_1",
    )


def _resolver(capability, action):
    return "path"


def test_explicitly_named_resource_is_never_resource_substituted():
    from arion.memory.guidance import apply_guidance_to_steps

    step = _step(0, "pending", path="notes.txt")
    tr = apply_guidance_to_steps(
        [step],
        [_guidance("avoid", "read", "notes.txt"),
         _guidance("prefer", "read", "docs/design.md")],
        resource_param_resolver=_resolver,
        goal_description="read notes.txt",
    )
    out = tr.transformed[0]
    assert out.status == StepStatus.SKIPPED
    assert out.params["path"] == "notes.txt"
    assert tr.decisions[0]["category"] == "step_skipped"
    assert tr.decisions[0]["substitution_refused"] is True
    assert "explicitly names this resource" in out.skipped_reason
    # the input plan is untouched
    assert step.status == StepStatus.PENDING and step.params["path"] == "notes.txt"


def test_explicitly_named_resource_is_never_action_substituted():
    from arion.memory.guidance import apply_guidance_to_steps

    step = _step(0, "pending", path="notes.txt")
    tr = apply_guidance_to_steps(
        [step],
        [_guidance("avoid", "read", "notes.txt"),
         _guidance("prefer", "list", ".")],
        resource_param_resolver=_resolver,
        goal_description="read notes.txt",
    )
    out = tr.transformed[0]
    assert out.status == StepStatus.SKIPPED
    assert out.action == "read" and out.params["path"] == "notes.txt"
    assert tr.decisions[0]["category"] == "step_skipped"


def test_substitution_still_applies_when_the_goal_does_not_name_the_resource():
    """The designed behaviour is unchanged for resources the planner chose
    itself ("inspect this repository" -> README.md)."""
    from arion.memory.guidance import apply_guidance_to_steps

    step = _step(0, "pending", path="README.md")
    tr = apply_guidance_to_steps(
        [step],
        [_guidance("avoid", "read", "README.md"),
         _guidance("prefer", "read", "docs/design.md")],
        resource_param_resolver=_resolver,
        goal_description="inspect this repository",
    )
    out = tr.transformed[0]
    assert out.status == StepStatus.PENDING
    assert out.params["path"] == "docs/design.md"
    assert tr.decisions[0]["category"] == "resource_substitution"


def test_goal_naming_a_resource_never_completes_by_doing_other_work(tmp_path):
    """End to end, with only LEGITIMATE memory: a real prior success of
    `list .` must not let "read notes.txt" complete by listing the directory.
    Before this guard the goal reported COMPLETED with notes.txt never read."""
    engine, sandbox = _engine(tmp_path)
    try:
        # a genuine, verified success of `list .` -> prefer (list, ".")
        ga = engine.submit_goal("list the repository")
        ta = engine.create_task(ga)
        ta.steps = [_step(0, "pending", action="list", path=".")]
        engine.storage.save_task(ta)
        assert engine.run_task(ta.id).status.value == "completed"

        # the goal explicitly asks for a resource that is absent
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)                 # cycle 1: the read really fails
        final = engine.run_goal(goal.id)         # cycle 2: memory avoids it
        assert final.status.value == "blocked"
        assert [b.get("key") or b.get("type") for b in final.blockers] == ["work_skipped"]
        tasks = engine.goal_manager.task_history(goal.id)
        last = tasks[-1]
        assert [(s.action, s.params.get("path"), s.status) for s in last.steps] == [
            ("read", "notes.txt", StepStatus.SKIPPED)
        ]
        assert [e for e in engine.storage.list_events(last.id)
                if e.kind == "capability.executed"] == []
        assert "goal.completed" not in [e.kind for e in engine.storage.list_events()]

        _assert_no_success_knowledge(
            engine, task_id=last.id, capability="filesystem.read",
            action="read", resource="notes.txt", description="read notes.txt",
        )
    finally:
        engine.close()
