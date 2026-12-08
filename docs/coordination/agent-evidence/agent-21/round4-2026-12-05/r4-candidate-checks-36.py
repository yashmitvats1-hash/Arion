"""Agent 21 — Round 4 (issue #61) focused candidate checks.

Issue #61 assigns Agent 21:

    Preserve the 64-probe matrix and convert the three residual PR #54 failures
    into explicit candidate checks: first-call terminality for required
    failure/denial/unverifiable outcomes; authorization-denied goal blocker;
    cross-store consistency. Once candidate SHA is published, run
    run_task/run_tasks/run_goal and restart-separated repetitions; verify
    SQLite rows, completion events, goals, episodes and memory agree.

The 64-probe matrix stays exactly as published in round 2
(``tests/test_agent21_30_terminal_state_proposal.py``, node ids unmodified).
This module is the focused half: it turns the three residual failures into
named, individually reportable candidate checks, and adds what the round-4
candidate makes newly testable — agreement between the optionality predicates
that decide task completion, the persisted episode record, and memory.

Every test here is an ordinary CONTRACT test: no xfail, and no skip other than
the cross-tree pin guard below and the two "this tree cannot express that
spelling at all" guards. A strict xfail, a skip or a NOT RUN is not a pass
(issue #61 global rule 6).

Pinning. Like the 64-probe module this file is meaningful only against an
explicitly pinned candidate tree, because ``tests/conftest.py`` inserts its own
tree at the head of ``sys.path`` and would otherwise silently import another
tree's ``arion``. Run it from a conftest-free directory::

    cd /tmp && PYTHONPATH=<tree> AGENT21_EXPECT_ARION=<tree>/arion/ \
      python -m pytest -o addopts='' -q -rf --tb=line -p no:cacheprovider \
      /tmp/agent21-probe/test_agent21_61_candidate_terminality_checks.py

Scenario builders are imported from the 64-probe module by file path, so there
is exactly one definition of each outcome class and the two suites cannot drift.
"""
from __future__ import annotations

import dataclasses
import importlib.util
import os
from pathlib import Path

import pytest

import arion

# Cross-tree pin guard: unguarded, these contracts would be collected by the
# repository's own suite and fail it on trees that do not meet them yet, which
# reads as a broken shared suite instead of a candidate comparison.
pytestmark = pytest.mark.skipif(
    not os.environ.get("AGENT21_EXPECT_ARION"),
    reason="Agent 21 cross-tree probe: run with PYTHONPATH=<candidate-tree> and "
           "AGENT21_EXPECT_ARION=<candidate-tree>/arion/ (see module docstring)")

_PROBE_PATH = os.environ.get(
    "AGENT21_PROBE",
    str(Path(__file__).with_name("test_agent21_30_terminal_state_proposal.py")))
_spec = importlib.util.spec_from_file_location("agent21_probe64", _PROBE_PATH)
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

from arion.state.models import PlanStep, StepStatus, TaskStatus  # noqa: E402

# The outcomes issue #61 names for first-call terminality. `skip` rides along as
# the control: it is the case PR #54 already got right, so a tree that fails
# `skip` too has regressed rather than merely not-yet-implemented.
TERMINALITY_OUTCOMES = ["failure", "denial", "unverifiable", "skip"]
REQUIRED_UNSUCCESS = ["failure", "denial", "unverifiable"]
ALL_OUTCOMES = ["success", "failure", "skip", "denial", "unverifiable",
                "optional_failure", "optional_skip"]
SPELLINGS = ["required_false", "optional_true"]
OPTIONAL_CASES = ["optional_failure", "optional_skip"]
POSITIVE_EPISODES = {"completed", "recovered", "achieved", "success"}
DENIAL_BLOCKER_CUES = ("authorization", "denied", "denial", "permission", "approval")
REPETITIONS = 5


# --------------------------------------------------------------------------
# optionality: a planner (or a stored plan) may spell "not required" as
# `required=False`, as `optional=True`, or as both. Whichever spelling the tree
# accepts, every store must read it the same way.
# --------------------------------------------------------------------------


def _optionality_fields() -> set[str]:
    return {f.name for f in dataclasses.fields(PlanStep)} & {"required", "optional"}


def _mixed_steps(spelling: str, case: str):
    """Two steps: step 0 required and verifiable, step 1 optional and unsuccessful."""
    if spelling == "required_false" and "required" not in _optionality_fields():
        pytest.skip("this tree's PlanStep cannot express `required=False`")
    if spelling == "optional_true" and "optional" not in _optionality_fields():
        pytest.skip("this tree's PlanStep cannot express `optional=True`")
    steps = [P._step(0, P.PRESENT)]
    optional = P._step(1, P.ABSENT) if case == "optional_failure" \
        else P._step(1, P.ABSENT, skipped=True)
    if spelling == "required_false":
        optional.required = False
    else:
        optional.optional = True
    steps.append(optional)
    return steps


def _scenario_with(root: Path, steps, *, db_name="state.db"):
    """Same durable goal+task construction as the 64-probe module, custom steps."""
    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    (sandbox / P.PRESENT).write_text("agent21 payload", encoding="utf-8")
    db = root / db_name
    planner = P.FixedPlanner(steps, {s.capability for s in steps})
    engine = P.build_engine(db, sandbox, planner=planner, model_config=P.OFFLINE)
    goal = engine.submit_goal(P.MIXED_GOAL)
    task = engine._plan_for_goal(goal.id)
    assert task is not None, "the engine could not produce a task for the scenario"
    engine.close()
    return db, sandbox, goal.id, task.id


def _goal_view(engine, goal_id: str) -> dict:
    """Returned status, next action and the durable goal row for one invocation."""
    returned = engine.run_goal(goal_id).status.value
    result, goal = engine.goal_manager.evaluate(goal_id)
    tasks = engine.goal_manager.task_history(goal_id)
    return {
        "returned": returned,
        "next_action": getattr(result, "next_action", None),
        "reason": (getattr(result, "evidence", None) or {}).get("reason"),
        "durable_goal_status": goal.status_value if goal is not None else None,
        "goal_blockers": [b.get("key") or b.get("type") for b in (goal.blockers or [])]
        if goal is not None else [],
        "task_count": len(tasks),
        "task_statuses": [t.status.value for t in tasks],
    }


def _series(root: Path, outcome: str, calls: int = REPETITIONS):
    """One drive, then `calls` restart-separated run_goal invocations."""
    db, sandbox, goal_id, task_id, steps = P._scenario(root, outcome)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    first = P._durable(db, sandbox, goal_id, task_id, steps)
    series = []
    for _ in range(calls):
        with P._reopen(db, sandbox, steps) as engine:
            series.append(_goal_view(engine, goal_id))
    return db, sandbox, goal_id, task_id, steps, first, series


def _required_predicates(task) -> dict:
    """Every function on this tree that answers 'which steps are REQUIRED?'.

    Raw field reads are reported alongside but are NOT predicates: a tree may
    legitimately keep one canonical flag and derive the other. What must not
    happen is two *functions* giving different answers for the same task, or a
    persisted record disagreeing with the function the engine actually calls.
    """
    predicates: dict[str, object] = {}
    raw: dict[str, list[int]] = {}
    try:
        from arion.state import models as _models
        if hasattr(_models, "task_required_steps"):
            predicates["arion.state.models.task_required_steps"] = sorted(
                s.index for s in _models.task_required_steps(task))
    except Exception as exc:  # reported, never swallowed
        predicates["arion.state.models.task_required_steps"] = f"IMPORT-ERROR: {exc}"
    for module_name in ("arion.state.outcomes", "arion.state.outcome"):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        if hasattr(module, "step_is_required"):
            predicates[f"{module_name}.step_is_required"] = sorted(
                s.index for s in task.steps if module.step_is_required(s))
        if hasattr(module, "evaluate_completion"):
            try:
                verdict = module.evaluate_completion(task)
                predicates[f"{module_name}.evaluate_completion.required"] = sorted(
                    getattr(verdict, "required", []))
            except Exception as exc:
                predicates[f"{module_name}.evaluate_completion.required"] = \
                    f"CALL-ERROR: {exc}"
    if "required" in _optionality_fields():
        raw["flag required==True"] = sorted(
            s.index for s in task.steps if bool(getattr(s, "required", True)))
    if "optional" in _optionality_fields():
        raw["flag optional==False"] = sorted(
            s.index for s in task.steps if not bool(getattr(s, "optional", False)))
    return {"predicates": predicates, "raw_flags": raw}


# --------------------------------------------------------------------------
# pin guard
# --------------------------------------------------------------------------


def test_r4_tree_fingerprint_the_pinned_candidate_was_really_imported():
    expected = os.environ.get("AGENT21_EXPECT_ARION")
    assert expected, "set AGENT21_EXPECT_ARION to the candidate tree prefix"
    assert arion.__file__.startswith(expected), (
        f"imported {arion.__file__}, expected a tree under {expected}")


# --------------------------------------------------------------------------
# CHECK 1 — first-call terminality for required failure / denial / unverifiable
# (issue #61: "required skipped work and required failure/denial/unverifiable
#  work must reach a durable non-success state ... Replanning is bounded; the
#  budget is a backstop, not the only terminality mechanism.")
# --------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", TERMINALITY_OUTCOMES)
def test_r4_first_call_terminality_for_required_unsuccess(outcome, tmp_path):
    _db, _sandbox, _goal_id, _task_id, _steps, first, series = _series(
        tmp_path, outcome, 1)
    call = series[0]
    assert call["durable_goal_status"] in P.DURABLE_NON_SUCCESS, (
        f"{outcome}: after ONE run_goal over required work that can never succeed "
        f"(steps={first['step_statuses']} attempts={first['step_attempts']}) the "
        f"durable goal state is {call['durable_goal_status']!r} with blockers "
        f"{call['goal_blockers']}; expected one of "
        f"{sorted(P.DURABLE_NON_SUCCESS)}. A durable non-success state must not "
        f"wait for the replan budget.")
    assert call["returned"] in P.DURABLE_NON_SUCCESS, (outcome, call)
    assert call["next_action"] != "replan", (
        f"{outcome}: the goal is durably {call['durable_goal_status']!r} but the "
        f"engine still asks for `replan`, which is what mints another failed task "
        f"on the next invocation: {call}")


# --------------------------------------------------------------------------
# CHECK 2 — repeated invocations must not manufacture tasks
# --------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", TERMINALITY_OUTCOMES)
def test_r4_repeated_run_goal_never_mints_a_new_task(outcome, tmp_path):
    _db, _sandbox, _goal_id, _task_id, _steps, _first, series = _series(
        tmp_path, outcome, REPETITIONS)
    counts = [c["task_count"] for c in series]
    assert len(set(counts)) == 1, (
        f"{outcome}: {REPETITIONS} restart-separated run_goal calls over required "
        f"work that can never succeed produced task_count={counts} — a fresh task "
        f"row per invocation. Required work known unsuccessful on the first "
        f"evaluation must not be re-minted; the replan budget is a backstop only.")
    assert all(c["durable_goal_status"] in P.DURABLE_NON_SUCCESS for c in series), (
        outcome, [c["durable_goal_status"] for c in series])
    assert all(c["returned"] == c["durable_goal_status"] for c in series), (
        f"{outcome}: the returned status and the durable goal row disagree: "
        f"{[(c['returned'], c['durable_goal_status']) for c in series]}")


# --------------------------------------------------------------------------
# CHECK 3 — the authorization-denied goal blocker (positive + negative control)
# --------------------------------------------------------------------------


def test_r4_step_correlated_denial_reaches_a_durable_authorization_blocker(tmp_path):
    _db, _sandbox, _goal_id, _task_id, _steps, first, series = _series(
        tmp_path, "denial", 1)
    blockers = [str(b or "").lower() for b in series[0]["goal_blockers"]]
    assert any(any(cue in b for cue in DENIAL_BLOCKER_CUES) for b in blockers), (
        f"a live, step-correlated authorization denial produced durable goal "
        f"blockers {series[0]['goal_blockers']} and goal status "
        f"{series[0]['durable_goal_status']!r}; the denial must be visible at goal "
        f"level as an authorization/approval blocker, not folded into a generic "
        f"failure. task={first['task_status']} steps={first['step_statuses']} "
        f"attempts={first['step_attempts']} episodes={first['episode_outcomes']}")
    assert "denied" in first["episode_outcomes"], (
        f"the episode outcome must name the denial: {first['episode_outcomes']}")


def test_r4_ordinary_failure_is_not_relabelled_as_an_authorization_denial(tmp_path):
    """Negative control: denial classification must stay step-correlated.

    An ordinary capability failure (a missing file) must NOT be reported as an
    authorization denial — the G03/C05 provenance rule seen from the other side.
    """
    _db, _sandbox, _goal_id, _task_id, _steps, first, series = _series(
        tmp_path, "failure", 1)
    blockers = [str(b or "").lower() for b in series[0]["goal_blockers"]]
    assert not any(cue in b for cue in ("authoriz", "permission", "approval")
                   for b in blockers), (
        f"an ordinary execution failure was classified as an authorization "
        f"problem: blockers={series[0]['goal_blockers']}")
    assert "denied" not in first["episode_outcomes"], (
        f"episode outcomes {first['episode_outcomes']} claim a denial for a "
        f"missing-file failure")


# --------------------------------------------------------------------------
# CHECK 4 — cross-store consistency: SQLite rows, completion events, goals,
# episodes and memory must agree (issue #61, Agent 21 row)
# --------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", ALL_OUTCOMES)
def test_r4_task_row_completion_event_goal_episode_and_memory_agree(outcome, tmp_path):
    db, sandbox, goal_id, task_id, steps = P._scenario(tmp_path, outcome)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    row = P._durable(db, sandbox, goal_id, task_id, steps)
    completed_event = "task.completed" in row["event_kinds"]
    completed_row = row["task_status"] == "completed"
    positive = [o for o in row["episode_outcomes"] if o in POSITIVE_EPISODES]

    # (a) the task row and its completion event are the same claim
    assert completed_row == completed_event, (
        f"{outcome}: task row says {row['task_status']!r} but the event ledger "
        f"{'has' if completed_event else 'has no'} task.completed "
        f"(steps={row['step_statuses']} attempts={row['step_attempts']} "
        f"required={row['step_required']})")

    # (b) a COMPLETED row means the required work really executed and verified
    if completed_row:
        required_idx = [i for i, r in enumerate(row["step_required"]) if r]
        assert required_idx, (outcome, row)
        assert all(row["step_statuses"][i] == "succeeded" for i in required_idx), (
            f"{outcome}: COMPLETED task with required steps not succeeded: {row}")
        assert all(row["step_attempts"][i] >= 1 for i in required_idx), (
            f"{outcome}: COMPLETED task with unattempted required steps: {row}")
        assert "verification.passed" in row["event_kinds"], (outcome, row)

    # (c) the goal may not claim success behind a non-success task row
    if not completed_row:
        assert row["goal_status"] != "completed", (
            f"{outcome}: goal COMPLETED while its task row is "
            f"{row['task_status']!r} with steps {row['step_statuses']}")

    # (d) memory never promotes work the task store does not corroborate
    assert len(positive) <= (1 if completed_row else 0), (
        f"{outcome}: {len(positive)} positive episodes {positive} against "
        f"{'one' if completed_row else 'no'} COMPLETED task row "
        f"(task={row['task_status']}, steps={row['step_statuses']})")
    if not completed_row:
        unperformed = {row["step_resources"][i]
                       for i, st in enumerate(row["step_statuses"]) if st != "succeeded"}
        assert not [g for g in row["prefer_guidance"] if g[2] in unperformed], (
            f"{outcome}: `prefer` guidance for work that never succeeded: "
            f"{row['prefer_guidance']} vs unperformed {sorted(unperformed)}")
        for resource in sorted(unperformed):
            assert not P._positive_achievability(row["achievability_beliefs"], resource), (
                f"{outcome}: a positive achievability belief was recorded for "
                f"{resource!r}, which never succeeded: "
                f"{row['achievability_beliefs']}")


@pytest.mark.parametrize("outcome", REQUIRED_UNSUCCESS)
def test_r4_one_invocation_records_at_most_one_episode_per_task(outcome, tmp_path):
    db, sandbox, goal_id, task_id, steps, first, series = _series(tmp_path, outcome, 1)
    with P._reopen(db, sandbox, steps) as engine:
        episodes, _guidance, _beliefs = P._memory(engine, first["goal_description"])
    per_task: dict[str, int] = {}
    for episode in episodes:
        key = getattr(episode, "task_id", None) or "?"
        per_task[key] = per_task.get(key, 0) + 1
    assert all(n == 1 for n in per_task.values()), (
        f"{outcome}: duplicate episodes for one task after a single invocation: "
        f"{per_task}")
    assert series[0]["task_count"] >= 1, (outcome, series[0])


# --------------------------------------------------------------------------
# CHECK 5 — one plan, one required set: the predicates, the persisted episode
# record and the durable task row must all read optionality identically
# --------------------------------------------------------------------------


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r4_required_predicates_agree_for_one_plan(spelling, tmp_path):
    steps = _mixed_steps(spelling, "optional_failure")
    db, sandbox, goal_id, task_id = _scenario_with(tmp_path, steps)
    with P._reopen(db, sandbox, steps) as engine:
        task = engine.storage.load_task(task_id)
        views = _required_predicates(task)
    answers = {k: v for k, v in views["predicates"].items() if isinstance(v, list)}
    assert answers, (
        f"{spelling}: this tree exposes no function that decides which steps are "
        f"required (raw flags: {views['raw_flags']})")
    distinct = {tuple(v) for v in answers.values()}
    assert len(distinct) == 1, (
        f"{spelling}: the functions that decide REQUIRED work disagree about the "
        f"same persisted task: {answers}. Raw step flags: {views['raw_flags']}. "
        f"One plan cannot be two different plans — the engine completes a task "
        f"with one predicate while another module reports a different required "
        f"set, so the task row, the completion verdict and any reviewer reading "
        f"the plan cannot all be right.")


@pytest.mark.parametrize("spelling", SPELLINGS)
@pytest.mark.parametrize("case", OPTIONAL_CASES)
def test_r4_persisted_episode_required_list_matches_the_completion_predicate(
        spelling, case, tmp_path):
    steps = _mixed_steps(spelling, case)
    db, sandbox, goal_id, task_id = _scenario_with(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    with P._reopen(db, sandbox, steps) as engine:
        task = engine.storage.load_task(task_id)
        views = _required_predicates(task)
        episodes, _g, _b = P._memory(engine, P.MIXED_GOAL)
    recorded = [dict(e.verification or {}) for e in episodes]
    assert recorded, f"{spelling}/{case}: no episode was persisted at all"
    engine_predicate = views["predicates"].get(
        "arion.state.models.task_required_steps")
    if not isinstance(engine_predicate, list):
        pytest.skip("this tree has no arion.state.models.task_required_steps to "
                    "compare the persisted record against")
    for view in recorded:
        if "required" not in view or "optional" not in view:
            continue
        assert sorted(view["required"]) == engine_predicate, (
            f"{spelling}/{case}: the persisted episode verification says required="
            f"{view['required']} optional={view['optional']}, while the predicate "
            f"the engine's completion decision calls says required="
            f"{engine_predicate}. Raw flags: {views['raw_flags']}. The episode "
            f"record is a store too: a memory row that contradicts the task row "
            f"is a second, competing truth about the same work.")


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r4_optionality_survives_a_persistence_round_trip(spelling):
    steps = _mixed_steps(spelling, "optional_failure")
    from arion.state.models import Task
    task = Task(id="task_agent21_roundtrip", goal_id="goal_agent21_roundtrip",
                description=P.MIXED_GOAL, steps=steps)
    before = _required_predicates(task)
    restored = Task.from_dict(task.to_dict())
    after = _required_predicates(restored)
    assert before["predicates"] == after["predicates"], (
        f"{spelling}: storing and reloading the plan changed which steps are "
        f"required: {before['predicates']} -> {after['predicates']} "
        f"(flags {before['raw_flags']} -> {after['raw_flags']})")


@pytest.mark.parametrize("spelling", SPELLINGS)
@pytest.mark.parametrize("case", OPTIONAL_CASES)
def test_r4_optional_unsuccess_never_erases_verified_required_success(
        spelling, case, tmp_path):
    steps = _mixed_steps(spelling, case)
    db, sandbox, goal_id, task_id = _scenario_with(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    row = P._durable(db, sandbox, goal_id, task_id, steps)

    assert row["step_statuses"][0] == "succeeded", (spelling, case, row)
    assert row["step_statuses"][1] in {"failed", "skipped"}, (spelling, case, row)
    assert row["task_status"] == "completed", (
        f"{spelling}/{case}: the required step executed and passed verification "
        f"(steps={row['step_statuses']} attempts={row['step_attempts']}), so an "
        f"unsuccessful OPTIONAL step must not erase it — task row is "
        f"{row['task_status']!r}, goal {row['goal_status']!r}, episodes "
        f"{row['episode_outcomes']}")
    assert row["goal_status"] == "completed", (spelling, case, row)
    assert row["episode_outcomes"] and all(
        o in POSITIVE_EPISODES for o in row["episode_outcomes"]), (spelling, case, row)
    # guidance stays scoped to the resource that was really verified
    assert all(g[2] == P.PRESENT for g in row["prefer_guidance"]), (
        f"{spelling}/{case}: `prefer` guidance leaked beyond the verified required "
        f"resource: {row['prefer_guidance']}")


# --------------------------------------------------------------------------
# CHECK 6 — legacy records with no optionality flag default to REQUIRED
# (issue #61: "Legacy records without a required flag default to required.")
# --------------------------------------------------------------------------


def test_r4_legacy_step_without_optionality_flags_rehydrates_as_required():
    if not _optionality_fields():
        pytest.skip("this tree's PlanStep has no optionality flag at all: every "
                    "step is required by construction")
    legacy = {
        "index": 0, "intent": "read agent21-present.txt",
        "capability": "filesystem.read", "action": "read", "scope": "filesystem:read",
        "params": {"path": P.PRESENT}, "status": StepStatus.SUCCEEDED.value,
        "attempts": 1,
    }
    step = PlanStep.from_dict(legacy)
    assert bool(getattr(step, "optional", False)) is False, (
        f"a legacy record with no optionality flag rehydrated as OPTIONAL: {step}")
    assert bool(getattr(step, "required", True)) is True, (
        f"a legacy record with no optionality flag rehydrated as NOT required: {step}")

    from arion.state.models import Task
    task = Task(id="task_agent21_legacy", goal_id="goal_agent21_legacy",
                description="read agent21-present.txt", steps=[step])
    views = _required_predicates(task)
    for name, required_indices in views["predicates"].items():
        assert isinstance(required_indices, list), (
            f"{name} could not be evaluated on this tree: {required_indices}")
        assert required_indices == [0], (
            f"{name} says a legacy step with no flag is not required work: "
            f"{views['predicates']} (flags {views['raw_flags']})")


def test_r4_non_boolean_optionality_flag_fails_closed():
    """A foreign writer's junk must not declare required work optional.

    `required: "no"` and `optional: "yes"` are not declarations, they are corrupt
    or hostile input. Issue #61 treats undeclared retry-safety as UNKNOWN and
    never implicitly safe; the same fail-closed reading applies here, because an
    accidentally-optional step silently disappears from the completion predicate.
    """
    fields = _optionality_fields()
    if not fields:
        pytest.skip("this tree's PlanStep has no optionality flag to corrupt")
    base = {"index": 0, "intent": "i", "capability": "filesystem.read",
            "action": "read", "scope": "filesystem:read", "params": {"path": P.PRESENT},
            "status": StepStatus.SUCCEEDED.value, "attempts": 1}
    if "required" in fields:
        step = PlanStep.from_dict({**base, "required": "no"})
        assert bool(getattr(step, "required", True)) is True, (
            f"a non-boolean `required` value was honoured as 'not required': "
            f"required={getattr(step, 'required', None)!r}")
    if "optional" in fields:
        step = PlanStep.from_dict({**base, "optional": "yes"})
        assert bool(getattr(step, "optional", False)) is False, (
            f"a non-boolean `optional` value was coerced to True, silently "
            f"removing the step from the required set: optional={step.optional!r}")


def test_r4_a_plan_with_no_required_work_is_never_completed(tmp_path):
    """P0 fail-closed: 'nothing was required' is not evidence of achievement."""
    if not _optionality_fields():
        pytest.skip("this tree cannot express an all-optional plan")
    steps = [P._step(0, P.PRESENT)]
    if "optional" in _optionality_fields():
        steps[0].optional = True
    elif "required" in _optionality_fields():
        steps[0].required = False
    db, sandbox, goal_id, task_id = _scenario_with(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    row = P._durable(db, sandbox, goal_id, task_id, steps)
    assert row["task_status"] != "completed", (
        f"a plan whose only step is optional was reported COMPLETED "
        f"(steps={row['step_statuses']} attempts={row['step_attempts']})")
    assert row["goal_status"] != "completed", (
        f"a goal with no required work was reported completed: {row['goal_status']}")
    assert not [o for o in row["episode_outcomes"] if o in POSITIVE_EPISODES], (
        f"positive episodes for a plan that required nothing: "
        f"{row['episode_outcomes']}")
    assert TaskStatus.COMPLETED.value == "completed"  # keep the import honest
