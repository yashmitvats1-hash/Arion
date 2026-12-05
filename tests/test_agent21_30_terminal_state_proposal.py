"""Agent 21 (30-agent round) - isolated terminal-state contract probes.

Ownership: Agent 21 test proposal only. It changes no production code, no shared
harness and no gate module. It is deliberately self-contained (it imports nothing
from any candidate's `tests/`) so it can be pointed at ANY source tree.

HOW TO RUN (the import trap is real and was hit once already)
------------------------------------------------------------
`pytest` auto-loads the `tests/conftest.py` of the tree the TEST FILE lives in,
and that conftest does `sys.path.insert(0, <that tree>)`. A probe stored in the
working checkout therefore silently exercises the working checkout's `arion`
instead of the candidate archive. Run it from a copy in a directory with no
conftest, from a neutral cwd, and let the fingerprint test prove the import:

    mkdir -p /tmp/agent21-probe && cp tests/test_agent21_30_terminal_state_proposal.py /tmp/agent21-probe/
    cd /tmp
    PYTHONPATH=<candidate-tree> AGENT21_EXPECT_ARION=<candidate-tree>/arion/ \
        python -m pytest -o addopts='' -p no:cacheprovider \
        /tmp/agent21-probe/test_agent21_30_terminal_state_proposal.py -v

Every test here is a CONTRACT test (no xfail): it states a required property and
fails on a tree that violates it, so the same file is meaningful on every
candidate. Durability claims are always re-read from SQLite by a SECOND, freshly
constructed engine (a restart), never from the object that performed the run.
"""
from __future__ import annotations

import copy
import dataclasses
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

import arion
from arion.bootstrap import build_engine
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy

# This file is a CROSS-TREE probe: its verdicts are only meaningful against an
# explicitly pinned candidate tree. Left unguarded it would be collected by the
# repository's own suite and fail it on `main` (where the contracts it states are
# not yet met), which would look like a broken shared suite rather than a
# candidate comparison. It therefore skips unless the caller pins a tree.
pytestmark = pytest.mark.skipif(
    not os.environ.get("AGENT21_EXPECT_ARION"),
    reason="Agent 21 cross-tree probe: run with PYTHONPATH=<candidate-tree> and "
           "AGENT21_EXPECT_ARION=<candidate-tree>/arion/ (see module docstring)")

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
ABSENT = "agent21-absent.txt"
PRESENT = "agent21-present.txt"
DURABLE_NON_SUCCESS = {"blocked", "failed", "cancelled"}
ENTRIES = ["run_task", "run_tasks", "run_goal"]


# --------------------------------------------------------------------------
# tree fingerprint: without it every result below could be about another tree
# --------------------------------------------------------------------------


def test_tree_fingerprint_the_pinned_candidate_was_really_imported():
    expected = os.environ.get("AGENT21_EXPECT_ARION")
    assert expected, (
        "set AGENT21_EXPECT_ARION to the candidate tree prefix, e.g. "
        "/tmp/agent21-pr31/arion/")
    assert arion.__file__.startswith(expected), (
        f"imported {arion.__file__}, expected a tree under {expected}")


def test_plan_step_can_express_optionality():
    """R21-C03 precondition: without a `required`/`optional` field no planner can
    declare a trusted optional step, so "an optional skip is allowed" is not
    expressible at all and every skip must be treated as required work."""
    names = {f.name for f in dataclasses.fields(PlanStep)}
    assert "optional" in names or "required" in names, (
        f"PlanStep exposes neither `optional` nor `required`; fields={sorted(names)}")


# --------------------------------------------------------------------------
# harness
# --------------------------------------------------------------------------


class FixedPlanner:
    """Always returns the same steps, so a replan can never invent new work."""

    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _step(index=0, path=PRESENT, *, capability="filesystem.read", action="read",
          scope="filesystem:read", skipped=False, keys=("content",)) -> PlanStep:
    step = PlanStep(
        index=index, intent=f"{action} {path}", capability=capability, action=action,
        scope=scope, params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": list(keys)}),
    )
    if skipped:
        step.status = StepStatus.SKIPPED
        step.skipped_reason = "prior failure (execution): not a file"
        step.guidance.append({
            "category": "step_skipped", "capability": capability, "action": action,
            "resource": path, "guidance_id": "g_1", "episode_id": "ep_1",
            "reason": step.skipped_reason,
        })
    if "required" in {f.name for f in dataclasses.fields(PlanStep)}:
        step.required = True
    return step


# outcome class -> the single required step the planner will hand out
SCENARIOS = {
    # really executed and verifiable
    "success": lambda: [_step(0, PRESENT)],
    # really executed, verification policy cannot be satisfied by the result
    "unverifiable": lambda: [_step(0, PRESENT, keys=("agent21_impossible_key",))],
    # really executed, capability fails (file does not exist)
    "failure": lambda: [_step(0, ABSENT)],
    # never executed: the plan arrives with the required step already SKIPPED
    "skip": lambda: [_step(0, ABSENT, skipped=True)],
    # refused by the live authorization policy (filesystem:write is registered
    # but denied by the default policy on every tree)
    "denial": lambda: [_step(0, PRESENT, capability="filesystem.write",
                             action="write", scope="filesystem:write")],
}


def _scenario(root: Path, outcome: str, *, db_name="state.db"):
    """Build a durable goal + task for one outcome class; nothing is executed."""
    steps = SCENARIOS[outcome]()
    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    (sandbox / PRESENT).write_text("agent21 payload", encoding="utf-8")
    db = root / db_name
    # required_capabilities must be CAPABILITY NAMES ("filesystem.read"), not
    # permission scopes ("filesystem:read"): a wrong name makes the engine block
    # the goal with `missing_capability` and masks the behaviour under test.
    planner = FixedPlanner(steps, {s.capability for s in steps})
    engine = build_engine(db, sandbox, planner=planner, model_config=OFFLINE)
    goal = engine.submit_goal(f"{steps[0].action} {steps[0].params['path']}")
    task = engine._plan_for_goal(goal.id)
    assert task is not None, "the engine could not produce a task for the scenario"
    engine.close()
    return db, sandbox, goal.id, task.id, steps


def _reopen(db: Path, sandbox: Path, steps):
    return build_engine(db, sandbox, model_config=OFFLINE,
                        planner=FixedPlanner(steps, {s.capability for s in steps}))


def _drive(db: Path, sandbox: Path, goal_id: str, task_id: str, entry: str, steps):
    with _reopen(db, sandbox, steps) as engine:
        if entry == "run_task":
            engine.run_task(task_id)
        elif entry == "run_tasks":
            engine.run_tasks([task_id])
        else:
            engine.run_goal(goal_id)


def _durable(db: Path, sandbox: Path, goal_id: str, task_id: str, steps) -> dict:
    """Restart and read the persisted rows only."""
    with _reopen(db, sandbox, steps) as engine:
        task = engine.storage.load_task(task_id)
        goal = engine.goal_manager.get_goal(goal_id)
        events = engine.storage.list_events(task_id)
        episodes = []
        if getattr(engine, "memory", None) is not None:
            from arion.memory.models import EpisodeFilter
            episodes = [e.outcome for e in engine.memory.search_episodes(EpisodeFilter())]
        return {
            "task_status": task.status.value,
            "step_statuses": [s.status.value for s in task.steps],
            "step_attempts": [s.attempts for s in task.steps],
            "step_results": [s.result is not None for s in task.steps],
            "event_kinds": sorted({e.kind for e in events}),
            "goal_status": goal.status_value if goal is not None else None,
            "goal_blockers": [b.get("key") or b.get("type")
                              for b in (goal.blockers or [])] if goal else [],
            "episode_outcomes": episodes,
        }


# --------------------------------------------------------------------------
# positive controls: the harness really starts, executes, verifies and persists
# --------------------------------------------------------------------------


@pytest.mark.parametrize("entry", ENTRIES)
def test_control_real_work_is_executed_verified_and_durably_completed(entry, tmp_path):
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, "success")
    before = _durable(db, sandbox, goal_id, task_id, steps)
    assert before["task_status"] != "completed" and before["step_attempts"] == [0]
    _drive(db, sandbox, goal_id, task_id, entry, steps)
    after = _durable(db, sandbox, goal_id, task_id, steps)
    assert after["step_statuses"] == ["succeeded"], after
    assert after["step_attempts"] == [1], after
    assert after["step_results"] == [True], after
    assert after["task_status"] == "completed", after
    assert "verification.passed" in after["event_kinds"], after
    if entry == "run_goal":
        assert after["goal_status"] == "completed", after


# --------------------------------------------------------------------------
# the core invariant, across every outcome class and every entry point
# --------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", sorted(SCENARIOS))
@pytest.mark.parametrize("entry", ENTRIES)
def test_a_completed_task_row_proves_executed_and_verified_required_work(
        entry, outcome, tmp_path):
    """No durable COMPLETED task without executed AND verified required work.

    This is the single invariant that separates the outcome classes: whatever
    happened - failure, skip, denial, unverifiable result - a COMPLETED task row
    (or a `task.completed` event) is a claim that the required work was
    performed and verified. Anything else must leave the task non-completed.
    """
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, outcome)
    _drive(db, sandbox, goal_id, task_id, entry, steps)
    row = _durable(db, sandbox, goal_id, task_id, steps)

    completed = row["task_status"] == "completed"
    executed = all(a >= 1 for a in row["step_attempts"])
    succeeded = all(s == "succeeded" for s in row["step_statuses"])
    verified = "verification.passed" in row["event_kinds"]

    if completed:
        assert succeeded and executed and verified, (
            f"{outcome}/{entry}: task row is COMPLETED but steps="
            f"{row['step_statuses']} attempts={row['step_attempts']} "
            f"verification.passed={verified}")
        assert "task.completed" in row["event_kinds"], row["event_kinds"]
        assert not [o for o in row["episode_outcomes"] if o in ("completed", "recovered")] \
            or succeeded, row
    else:
        assert "task.completed" not in row["event_kinds"], (
            f"{outcome}/{entry}: task.completed emitted for a task row that is "
            f"{row['task_status']}")
        assert not [o for o in row["episode_outcomes"] if o in ("completed", "recovered")], (
            f"{outcome}/{entry}: positive episode {row['episode_outcomes']} for "
            f"steps {row['step_statuses']} attempts {row['step_attempts']}")

    if outcome != "success":
        assert not (completed and succeeded), (
            f"{outcome}/{entry}: the {outcome} scenario was reported as executed "
            f"success: {row}")
        if entry == "run_goal":
            assert row["goal_status"] != "completed" or succeeded, (
                f"{outcome}/{entry}: goal COMPLETED with steps "
                f"{row['step_statuses']} attempts {row['step_attempts']}")


@pytest.mark.parametrize("outcome", ["failure", "skip", "denial", "unverifiable"])
def test_unsuccessful_work_leaves_no_running_task_after_restart(outcome, tmp_path):
    """Required work that was not performed must reach a durable terminal state:
    never RUNNING forever (a row that claims in-flight work nobody is doing)."""
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, outcome)
    _drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    row = _durable(db, sandbox, goal_id, task_id, steps)
    assert row["task_status"] != "running", (outcome, row)
    assert row["goal_status"] != "running", (outcome, row)


# --------------------------------------------------------------------------
# repeated run_goal after required work was skipped: no manufactured progress,
# no endless stream of failed tasks
# --------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ["skip", "failure", "denial", "unverifiable"])
def test_repeated_run_goal_is_durable_and_does_not_manufacture_tasks(outcome, tmp_path):
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, outcome)
    _drive(db, sandbox, goal_id, task_id, "run_goal", steps)

    returned, counts, actions = [], [], []
    for _ in range(4):                        # bounded: never an unbounded loop
        with _reopen(db, sandbox, steps) as engine:
            returned.append(engine.run_goal(goal_id).status.value)
            counts.append(len(engine.goal_manager.task_history(goal_id)))
            actions.append(engine.goal_manager.evaluate(goal_id)[0].next_action)

    row = _durable(db, sandbox, goal_id, task_id, steps)
    work_performed = all(s == "succeeded" for s in row["step_statuses"])
    assert work_performed or set(returned) <= DURABLE_NON_SUCCESS, (
        f"{outcome}: required work was never performed (steps="
        f"{row['step_statuses']} attempts={row['step_attempts']}) yet run_goal "
        f"returned {returned}")
    assert work_performed or len(set(counts)) == 1, (
        f"{outcome}: repeated run_goal grew the task history {counts} while the "
        f"same required work stayed unperformed (actions={actions})")


# --------------------------------------------------------------------------
# persisted rows must agree with each other after a restart
# --------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", sorted(SCENARIOS))
def test_persisted_rows_are_internally_consistent_after_restart(outcome, tmp_path):
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, outcome)
    _drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    row = _durable(db, sandbox, goal_id, task_id, steps)

    if row["goal_status"] == "completed":
        assert row["task_status"] == "completed", row
        assert all(s == "succeeded" for s in row["step_statuses"]), row
        assert all(a >= 1 for a in row["step_attempts"]), row
        assert "verification.passed" in row["event_kinds"], row
    if row["task_status"] == "completed":
        assert row["goal_status"] in (None, "completed", "active", "blocked"), row
    if any(s == "skipped" for s in row["step_statuses"]) and not all(
            s == "succeeded" for s in row["step_statuses"]):
        assert row["goal_status"] != "completed", (
            f"{outcome}: goal COMPLETED while a required step stayed skipped: {row}")
        assert not [o for o in row["episode_outcomes"]
                    if o in ("completed", "recovered")], row


@pytest.mark.parametrize("outcome", ["skip", "failure", "denial", "unverifiable"])
def test_repeated_run_goal_eventually_converges_and_then_stops_growing(outcome, tmp_path):
    """Longer horizon than the bounded-convergence test above.

    Both candidates carry a persisted replan budget (`run_goal(max_replans=5)`,
    counted from `plan_history`), so an unsuccessful goal does converge to a
    durable non-success state - but only after the budget is spent. This test
    separates "converges late and expensively" from "never converges": after
    convergence no further task, episode or plan may be manufactured.
    """
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, outcome)
    _drive(db, sandbox, goal_id, task_id, "run_goal", steps)

    returned, counts = [], []
    for _ in range(9):
        with _reopen(db, sandbox, steps) as engine:
            returned.append(engine.run_goal(goal_id).status.value)
            counts.append(len(engine.goal_manager.task_history(goal_id)))

    row = _durable(db, sandbox, goal_id, task_id, steps)
    work_performed = all(s == "succeeded" for s in row["step_statuses"])
    assert work_performed or returned[-1] in DURABLE_NON_SUCCESS, (
        f"{outcome}: after 10 run_goal invocations the goal is still "
        f"{returned[-1]!r} (series={returned}) with steps {row['step_statuses']}")
    assert counts[-1] == counts[-2] == counts[-3], (
        f"{outcome}: task history kept growing after convergence: {counts}")
    assert not [o for o in row["episode_outcomes"] if o in ("completed", "recovered")] \
        or work_performed, row
