"""F03: a memory-skipped step is avoided work, never completed work (issue #22).

Memory guidance can mark a step SKIPPED when a known-failing resource has no
safe alternative.  SKIPPED is terminal for the step, but the goal evaluator
used to count it as "handled", so a goal whose required read was skipped
("read notes.txt" with notes.txt absent) COMPLETED with nothing read.

These tests pin the corrected semantics:
  - goal completion requires every expected step of the latest plan to have
    SUCCEEDED in the authoritative task set;
  - skipped-only required steps durably BLOCK the goal with an explainable
    work_skipped blocker (never complete, never a replan loop);
  - the blocker is a mirror: it goes stale when the latest plan moves on or
    no skipped-only step remains, and the engine clears the stale mirror;
  - task-level SKIPPED semantics are unchanged (terminal task state).
"""

from __future__ import annotations

import pytest

from arion.bootstrap import build_engine
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.state.models import (
    Goal,
    GoalStatus,
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)
from types import SimpleNamespace


# --------------------------------------------------------------------------
# evaluator
# --------------------------------------------------------------------------


def _goal(blockers=None, status="active"):
    return Goal(id="goal_1", description="g", status=status, blockers=blockers or [])


def _step(index, status="succeeded", action="read", reason=None):
    return PlanStep(
        index=index, intent=f"s{index}", capability="filesystem.read",
        action=action, scope="filesystem:read", params={"path": "README.md"},
        status=StepStatus(status), skipped_reason=reason,
        verification=VerificationPolicy("non_empty"),
    )


def _task(status="completed", steps=None, plan_version=1, task_id="task_x"):
    return Task(
        id=task_id, goal_id="goal_1", description="t",
        status=TaskStatus(status), steps=steps or [], plan_version=plan_version,
    )


def _plan(step_count=2, version=1):
    return {
        "plan_version": version, "strategy": "direct", "reason": "initial_plan",
        "plan_summary": [{"index": i} for i in range(step_count)],
    }


def _evaluate(goal, tasks, plan, changes=None):
    return DeterministicProgressEvaluator().evaluate(goal, tasks, plan, changes)


def test_all_skipped_steps_block_the_goal():
    r = _evaluate(
        _goal(),
        [_task(steps=[_step(0, "skipped", reason="prior failure"), _step(1, "skipped")])],
        _plan(2),
    )
    assert r.next_action == "skipped_work"
    assert r.status == GoalStatus.BLOCKED.value
    assert r.progress == 0.0
    assert [b["type"] for b in r.blockers] == ["work_skipped"]
    blocker = r.blockers[0]
    assert blocker["plan_version"] == 1
    assert [s["step_index"] for s in blocker["steps"]] == [0, 1]
    assert blocker["steps"][0]["reason"] == "prior failure"
    assert r.evidence["reason"] == "work_skipped"
    assert r.evidence["latest_skipped_only_steps"] == 2


def test_partially_skipped_plan_blocks_and_reports_progress():
    r = _evaluate(
        _goal(),
        [_task(steps=[_step(0, "succeeded", action="list"), _step(1, "skipped")])],
        _plan(2),
    )
    assert r.next_action == "skipped_work"
    assert r.progress == 0.5
    assert r.evidence["latest_succeeded_steps"] == 1
    assert r.evidence["latest_skipped_only_steps"] == 1


def test_all_succeeded_still_completes():
    r = _evaluate(_goal(), [_task(steps=[_step(0), _step(1)])], _plan(2))
    assert r.next_action == "complete"
    assert r.progress == 1.0
    assert r.evidence["latest_skipped_only_steps"] == 0


def test_noncanonical_duplicate_cannot_rescue_a_skipped_canonical_step():
    """ADR-053: only the canonical exact-version task coordinates.  A
    retained duplicate that succeeded cannot turn the canonical task's skip
    into completed work."""
    tasks = [
        _task(task_id="t_a", steps=[_step(0, "skipped"), _step(1, "skipped")]),
        _task(task_id="t_b", steps=[_step(0, "succeeded"), _step(1, "succeeded")]),
    ]
    r = _evaluate(_goal(), tasks, _plan(2))
    assert r.next_action == "skipped_work"
    assert r.evidence["latest_skipped_only_steps"] == 2


def test_attempted_failure_takes_precedence_over_skipped_work():
    """A real failure outranks skipped work on the same plan: replan."""
    tasks = [
        _task(task_id="t_a", status="failed",
              steps=[_step(0, "failed"), _step(1, "skipped")]),
    ]
    r = _evaluate(_goal(), tasks, _plan(2))
    assert r.next_action == "replan"
    assert r.evidence["reason"] == "task_failed"


def test_task_failed_only_by_skips_is_skipped_work_not_a_replan_trigger():
    """Canonical outcome contract: a task with a skipped REQUIRED step is
    FAILED, so "failed" no longer implies "execution failed". A task whose
    only unachieved required work was skipped is avoided work: it blocks with
    work_skipped instead of replanning into the same skip (R3-G04)."""
    tasks = [
        _task(task_id="t_a", status="failed", steps=[_step(0, "skipped")]),
    ]
    r = _evaluate(_goal(), tasks, _plan(1))
    assert r.next_action == "skipped_work"
    assert r.status == GoalStatus.BLOCKED.value
    assert [b["type"] for b in r.blockers] == ["work_skipped"]
    assert r.evidence["reason"] == "work_skipped"


def test_skipped_step_outside_the_plan_summary_does_not_block():
    """The plan expects index 0; the task also carries a stray skipped step 1."""
    r = _evaluate(
        _goal(),
        [_task(steps=[_step(0, "succeeded"), _step(1, "skipped")])],
        _plan(1),
    )
    assert r.next_action == "complete"


def test_resumable_task_is_finished_before_blocking():
    tasks = [_task(status="running", steps=[_step(0, "skipped"), _step(1, "pending")])]
    r = _evaluate(_goal(), tasks, _plan(2))
    assert r.next_action == "continue"
    assert r.evidence["reason"] == "resume_pending"


def test_superseded_skipped_steps_do_not_block_the_latest_plan():
    tasks = [
        _task(task_id="old", plan_version=1, steps=[_step(0, "skipped"), _step(1, "skipped")]),
        _task(task_id="new", plan_version=2, steps=[_step(0, "succeeded"), _step(1, "succeeded")]),
    ]
    r = _evaluate(_goal(), tasks, _plan(2, version=2))
    assert r.next_action == "complete"


def test_stored_blocker_for_the_same_plan_is_kept():
    blocker = {"type": "work_skipped", "plan_version": 1, "steps": []}
    r = _evaluate(
        _goal(blockers=[blocker]),
        [_task(steps=[_step(0, "skipped"), _step(1, "skipped")])],
        _plan(2),
    )
    assert r.next_action == "resolve_blocker"
    assert r.status == GoalStatus.BLOCKED.value
    assert r.blockers == [blocker]
    assert "stale_blockers" not in r.evidence


def test_stored_blocker_is_stale_when_the_plan_version_moved_on():
    blocker = {"type": "work_skipped", "plan_version": 1, "steps": []}
    r = _evaluate(
        _goal(blockers=[blocker]),
        [_task(plan_version=2, steps=[_step(0, "succeeded"), _step(1, "succeeded")])],
        _plan(2, version=2),
    )
    assert r.evidence["stale_blockers"] == ["work_skipped"]
    assert r.blockers == []
    assert r.next_action == "complete"


def test_stored_blocker_is_stale_when_nothing_is_skipped_only_anymore():
    blocker = {"type": "work_skipped", "plan_version": 1, "steps": []}
    r = _evaluate(
        _goal(blockers=[blocker]),
        [_task(steps=[_step(0, "succeeded"), _step(1, "succeeded")])],
        _plan(2),
    )
    assert r.evidence["stale_blockers"] == ["work_skipped"]
    assert r.next_action == "complete"


def test_stale_blocker_does_not_hide_a_live_one():
    r = _evaluate(
        _goal(blockers=[
            {"type": "work_skipped", "plan_version": 1},
            {"type": "approval_pending", "task_id": "t"},
        ]),
        [_task(plan_version=2, steps=[_step(0), _step(1)])],
        _plan(2, version=2),
    )
    assert r.evidence["stale_blockers"] == ["work_skipped"]
    assert r.next_action == "resolve_blocker"
    assert [b["type"] for b in r.blockers] == ["approval_pending"]


# --------------------------------------------------------------------------
# engine
# --------------------------------------------------------------------------


OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)


def _engine(tmp_path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    return build_engine(
        tmp_path / "f03.db", sandbox, model_config=OFFLINE,
    ), sandbox


def _blockers(goal):
    return [b.get("key") or b.get("type") for b in (goal.blockers or [])]


def test_memory_skip_blocks_the_goal_instead_of_completing_it(tmp_path):
    """The issue-#22 repro: notes.txt is absent; cycle 1 fails, cycle 2's
    memory guidance skips the read.  The goal must NOT complete."""
    engine, sandbox = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)  # cycle 1: the read fails
        final = engine.run_goal(goal.id)  # cycle 2: memory guidance skips it

        assert final.status.value == "blocked"
        assert _blockers(final) == ["work_skipped"]
        blocker = final.blockers[0]
        assert blocker["steps"][0]["action"] == "read"
        assert blocker["steps"][0]["capability"] == "filesystem.read"
        assert "prior failure" in blocker["steps"][0]["reason"]

        tasks = engine.goal_manager.task_history(goal.id)
        # Canonical outcome contract: a task with a skipped REQUIRED step is
        # FAILED, never COMPLETED (PR #30 kept the task COMPLETED and blocked
        # only the goal). The goal blocker below is unchanged.
        assert [t.status.value for t in tasks] == ["failed", "failed"]
        skipped = tasks[-1].steps[0]
        assert skipped.status == StepStatus.SKIPPED
        assert skipped.guidance and skipped.guidance[0]["category"] == "step_skipped"
        executed = [e for e in engine.storage.list_events(tasks[-1].id)
                    if e.kind == "capability.executed"]
        assert executed == []
        assert not (sandbox / "notes.txt").exists()
        kinds = [e.kind for e in engine.storage.list_events()]
        assert "goal.work_skipped" in kinds
        assert "goal.completed" not in kinds
    finally:
        engine.close()


def test_blocked_goal_does_not_loop_or_replan(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        engine.run_goal(goal.id)
        versions = len(engine.goal_manager.plan_history(goal.id))
        for _ in range(3):
            again = engine.run_goal(goal.id)
            assert again.status.value == "blocked"
        assert len(engine.goal_manager.plan_history(goal.id)) == versions
    finally:
        engine.close()


def test_clearing_the_blocker_without_new_information_blocks_again(tmp_path):
    """An operator unblock is not a licence to report completion: the memory
    guidance still avoids the resource, so the goal blocks again on the same
    plan version (no silent completion, no replan churn)."""
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        blocked = engine.run_goal(goal.id)
        versions = len(engine.goal_manager.plan_history(goal.id))
        engine.goal_manager.clear_blocker(goal.id, "work_skipped", reason="operator")
        again = engine.run_goal(goal.id)
        assert again.status.value == "blocked"
        assert _blockers(again) == ["work_skipped"]
        assert len(engine.goal_manager.plan_history(goal.id)) == versions
    finally:
        engine.close()


def test_creating_the_file_and_replanning_lets_the_goal_complete(tmp_path):
    """The blocker is a mirror: once a newer plan version performs the work,
    the stale blocker is cleared and the goal completes."""
    engine, sandbox = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        engine.run_goal(goal.id)
        assert engine.goal_manager.get_goal(goal.id).status.value == "blocked"

        # the operator fixes the world and forces a fresh plan version
        (sandbox / "notes.txt").write_text("now present", encoding="utf-8")
        engine.goal_manager.clear_blocker(goal.id, "work_skipped", reason="operator")
        engine.goal_manager.record_plan_version(
            goal.id, "direct",
            [{"index": 0, "intent": "read", "capability": "filesystem.read",
              "action": "read", "scope": "filesystem:read",
              "params": {"path": "notes.txt"}, "status": "pending"}],
            reason="replan_operator",
        )
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        assert final.blockers == []
        tasks = engine.goal_manager.task_history(goal.id)
        assert tasks[-1].steps[0].status == StepStatus.SUCCEEDED
    finally:
        engine.close()


def test_shared_goal_loop_blocks_on_skipped_work(tmp_path):
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)  # cycle 1: failure recorded
        results = engine.run_goals([goal.id])
        assert results[goal.id].status.value == "blocked"
        assert _blockers(results[goal.id]) == ["work_skipped"]
    finally:
        engine.close()


def test_task_with_skipped_steps_still_reaches_a_terminal_state(tmp_path):
    """Task-level SKIPPED semantics are unchanged."""
    engine, _ = _engine(tmp_path)
    try:
        task = engine.execute_goal("read notes.txt")
        assert task.status.value in ("failed", "completed")
    finally:
        engine.close()
