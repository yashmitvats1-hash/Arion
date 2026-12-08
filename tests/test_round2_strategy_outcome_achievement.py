"""Round 2.2 - the strategy-outcome row is derived from ACHIEVEMENT.

A strategy-outcome row is the durable record the selector later learns from
(`StrategySelector._prefer_from_history` prefers a non-direct strategy that
`succeeded` for a similar goal). Before Round 2.2 the row was derived from the
goal row alone: `transition()` wrote `succeeded` for the latest plan version
whenever the goal moved to COMPLETED, whatever the plan's tasks had actually
accomplished.

The contract these tests pin:

* a terminal goal transition records `succeeded` for a plan version ONLY when
  the authoritative task implementing that version is canonically ACHIEVED
  (every required step SUCCEEDED - `arion.state.outcomes.evaluate_completion`);
* anything else - no task, no required work, a skipped / failed / denied /
  unverifiable / in-doubt required step - records `failed`, with the verdict
  in the reason;
* the repair pass applies the same gate (it may not manufacture a success);
* the goal loop never offers "complete" for a required step whose durable
  canonical outcome is anything but SUCCEEDED.

The state machine itself is unchanged: `complete_goal()` still validates the
transition and commits it. What changed is the CLAIM the row makes.

The Round 2.2 fields (`PlanStep.outcome`, `PlanStep.required`) are assigned
after construction so that every test in this file also RUNS on the
pre-Round-2.2 baseline, where it fails on its assertion (the row says
`succeeded`) rather than on an import or constructor error.
"""

from __future__ import annotations

import sqlite3

import pytest

from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.observability.events import EventLogger
from arion.state.models import (
    Goal,
    GoalStatus,
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
    new_id,
)
from arion.state.store import SQLiteStorage


def _gm(db):
    storage = SQLiteStorage(db)
    cognitive = SQLiteCognitiveStore(db)
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive,
        events=EventLogger(sinks=[storage]),
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
    )
    return gm, storage, cognitive


def _task(goal_id, plan_version, *, status=StepStatus.SUCCEEDED, outcome=None,
          required=True):
    """One step whose lifecycle status is `status` and whose durable canonical
    outcome is `outcome` (None = "no outcome row", the pre-Round-2.2 shape)."""
    step = PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        verification=VerificationPolicy("non_empty"),
        status=status, attempts=1, result={"content": "x"},
    )
    if status is StepStatus.SKIPPED:
        step.skipped_reason = "memory guidance"
    # Round 2.2 fields: assigned, never passed to the constructor, so the row
    # builds on a tree that does not have them yet.
    step.outcome = outcome
    step.required = required
    return Task(
        id=new_id("task"), goal_id=goal_id, description="t",
        status=TaskStatus.COMPLETED, steps=[step], plan_version=plan_version,
    )


def _plan_and_complete(gm, storage, make_task):
    """Plan v1 (`capability_verified`), persist its task, complete the goal."""
    gid = gm.create_goal("inspect repository").id
    gm.record_plan_version(gid, "capability_verified", [{"index": 0}],
                           reason="initial_plan")
    task = make_task(gid, 1)
    if task is not None:
        storage.save_task(task)
    gm.complete_goal(gid, reason="all_work_complete")
    rows = {r["plan_version"]: r for r in gm.strategy_outcomes(gid)}
    return gid, rows


@pytest.mark.parametrize("outcome,status", [
    ("skipped", StepStatus.SKIPPED),
    ("failed", StepStatus.FAILED),
    ("denied", StepStatus.FAILED),
    ("unverifiable", StepStatus.SUCCEEDED),   # legacy false success
    ("in_doubt", StepStatus.SUCCEEDED),       # legacy false success
    ("not_run", StepStatus.PENDING),
])
def test_completed_goal_without_achievement_records_failed(tmp_path, outcome, status):
    gm, storage, cognitive = _gm(tmp_path / "a.db")
    gid, rows = _plan_and_complete(
        gm, storage, lambda g, v: _task(g, v, status=status, outcome=outcome))
    # the state machine still completed the goal; the ROW does not claim success
    assert gm.get_goal(gid).status_value == GoalStatus.COMPLETED.value
    assert rows[1]["outcome"] == "failed"
    assert "not achieved" in rows[1]["reason"]
    assert outcome in rows[1]["reason"]
    storage.close()
    cognitive.close()


def test_completed_goal_with_no_task_at_all_records_failed(tmp_path):
    """No execution evidence is not success evidence (fail closed)."""
    gm, storage, cognitive = _gm(tmp_path / "b.db")
    _gid, rows = _plan_and_complete(gm, storage, lambda g, v: None)
    assert rows[1]["outcome"] == "failed"
    assert "no authoritative task" in rows[1]["reason"]
    storage.close()
    cognitive.close()


def test_completed_goal_with_no_required_work_records_failed(tmp_path):
    """A task that declares nothing required cannot be reported as achieved."""
    gm, storage, cognitive = _gm(tmp_path / "c.db")
    _gid, rows = _plan_and_complete(
        gm, storage, lambda g, v: _task(g, v, outcome="succeeded", required=False))
    assert rows[1]["outcome"] == "failed"
    assert "no required work" in rows[1]["reason"]
    storage.close()
    cognitive.close()


def test_completed_goal_with_achieved_work_records_succeeded(tmp_path):
    gm, storage, cognitive = _gm(tmp_path / "d.db")
    _gid, rows = _plan_and_complete(
        gm, storage, lambda g, v: _task(g, v, outcome="succeeded"))
    assert rows[1]["outcome"] == "succeeded"
    assert rows[1]["reason"] == "all_work_complete"
    storage.close()
    cognitive.close()


def test_failed_goal_still_records_failed(tmp_path):
    gm, storage, cognitive = _gm(tmp_path / "e.db")
    gid = gm.create_goal("inspect repository").id
    gm.record_plan_version(gid, "direct", [{"index": 0}], reason="initial_plan")
    gm.fail_goal(gid, reason="max_replans_exceeded")
    rows = {r["plan_version"]: r for r in gm.strategy_outcomes(gid)}
    assert rows[1]["outcome"] == "failed"
    assert rows[1]["reason"] == "max_replans_exceeded"
    storage.close()
    cognitive.close()


def test_repair_cannot_manufacture_a_success(tmp_path):
    """The repair pass applies the same gate as the live transition."""
    db = str(tmp_path / "f.db")
    gm, storage, cognitive = _gm(db)
    gid = gm.create_goal("inspect repository").id
    gm.record_plan_version(gid, "capability_verified", [{"index": 0}],
                           reason="initial_plan")
    storage.save_task(_task(gid, 1, outcome="unverifiable"))
    gm.complete_goal(gid, reason="all_work_complete")
    # crash window: the authoritative state is intact, the row is gone
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM strategy_outcomes")
    conn.execute("DELETE FROM audit_events")
    conn.commit()
    conn.close()
    assert gm.repair_strategy_outcomes() == 1
    rows = {r["plan_version"]: r for r in gm.strategy_outcomes(gid)}
    assert rows[1]["outcome"] == "failed"
    assert gm.repair_strategy_outcomes() == 0          # idempotent
    storage.close()
    cognitive.close()


def test_unachieved_completion_never_feeds_the_success_preference(tmp_path):
    """The selector's success preference reads `succeeded` rows only, and a
    row is `succeeded` only with achieved work - so an unachieved completion
    can never make a strategy preferred."""
    gm, storage, cognitive = _gm(tmp_path / "g.db")
    _gid, _rows = _plan_and_complete(
        gm, storage,
        lambda g, v: _task(g, v, status=StepStatus.SKIPPED, outcome="skipped"))
    history = gm.strategy_outcomes(limit=50)
    assert [r["outcome"] for r in history] == ["failed"]
    strategy = StrategySelector().select(
        "inspect repository and summarize", [], {}, [],
        outcome_history=history)
    assert strategy.name == "direct"
    storage.close()
    cognitive.close()


def test_goal_loop_never_completes_on_a_non_succeeded_required_outcome():
    """A legacy row with status SUCCEEDED but a canonical outcome of
    UNVERIFIABLE is not accomplishment, so Rule 8 does not complete."""
    goal = Goal(id="goal_1", description="g", status=GoalStatus.ACTIVE.value)
    task = _task("goal_1", 1, outcome="unverifiable")
    plan = {"plan_version": 1, "strategy": "direct", "reason": "initial_plan",
            "plan_summary": [{"index": 0}]}
    result = DeterministicProgressEvaluator().evaluate(goal, [task], plan)
    assert result.next_action != "complete"
    assert result.evidence["latest_required_unmet_steps"] == 1
    assert result.evidence["required_unmet"][0]["outcome"] == "unverifiable"
