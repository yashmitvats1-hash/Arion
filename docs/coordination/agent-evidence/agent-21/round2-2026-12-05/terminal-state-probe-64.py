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
from arion.memory.models import ContextBudget, EpisodeFilter
from arion.memory.retrieval import MemoryRetriever, build_planning_context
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
          scope="filesystem:read", skipped=False, keys=("content",),
          required=True) -> PlanStep:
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
        step.required = required
    elif not required:
        raise AssertionError(
            "OPTIONALITY-CONTRACT-GAP: this tree's PlanStep has no `required`/"
            "`optional` field, so a planner cannot declare an optional step and "
            "the optional-failure/optional-skip contract cannot be expressed")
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


# Round-2 additions (issue #45): optional-failure and optional-skip cases, kept
# in a SEPARATE table so the original 37-test matrix and its test ids are
# unchanged and remain comparable with the first publication.
OPTIONAL_SCENARIOS = {
    # required work verified, an OPTIONAL step fails at execution
    "optional_failure": lambda: [_step(0, PRESENT),
                                 _step(1, ABSENT, required=False)],
    # required work verified, an OPTIONAL step arrives already skipped
    "optional_skip": lambda: [_step(0, PRESENT),
                              _step(1, ABSENT, skipped=True, required=False)],
}
AGREEMENT_SCENARIOS = {**SCENARIOS, **OPTIONAL_SCENARIOS}
MIXED_GOAL = f"read {PRESENT} and {ABSENT}"


def _scenario(root: Path, outcome: str, *, db_name="state.db"):
    """Build a durable goal + task for one outcome class; nothing is executed."""
    steps = AGREEMENT_SCENARIOS[outcome]()
    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    (sandbox / PRESENT).write_text("agent21 payload", encoding="utf-8")
    db = root / db_name
    # required_capabilities must be CAPABILITY NAMES ("filesystem.read"), not
    # permission scopes ("filesystem:read"): a wrong name makes the engine block
    # the goal with `missing_capability` and masks the behaviour under test.
    planner = FixedPlanner(steps, {s.capability for s in steps})
    engine = build_engine(db, sandbox, planner=planner, model_config=OFFLINE)
    description = MIXED_GOAL if outcome in OPTIONAL_SCENARIOS else \
        f"{steps[0].action} {steps[0].params['path']}"
    goal = engine.submit_goal(description)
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
        description = goal.description if goal is not None else ""
        episodes, guidance, beliefs = _memory(engine, description)
        return {
            "goal_description": description,
            "step_required": [bool(getattr(s, "required", True)) for s in task.steps],
            "step_resources": [(s.params or {}).get("path") for s in task.steps],
            "step_errors": [bool(s.error) for s in task.steps],
            "episode_verification": [dict(e.verification or {}) for e in episodes],
            "episode_full": episodes,
            "prefer_guidance": [(g.capability, g.action, getattr(g, "resource", None))
                                for g in guidance if getattr(g, "category", None) == "prefer"],
            "achievability_beliefs": [b.statement for b in beliefs
                                      if "achievable" in (b.statement or "").lower()],
            "task_status": task.status.value,
            "step_statuses": [s.status.value for s in task.steps],
            "step_attempts": [s.attempts for s in task.steps],
            "step_results": [s.result is not None for s in task.steps],
            "event_kinds": sorted({e.kind for e in events}),
            "goal_status": goal.status_value if goal is not None else None,
            "goal_blockers": [b.get("key") or b.get("type")
                              for b in (goal.blockers or [])] if goal else [],
            "episode_outcomes": [e.outcome for e in episodes],
        }


def _memory(engine, description: str):
    """Episodes, `prefer` guidance and beliefs, read from the real stores."""
    episodes = []
    if getattr(engine, "memory", None) is not None:
        episodes = list(engine.memory.search_episodes(EpisodeFilter()))
    guidance = []
    if getattr(engine, "memory", None) is not None:
        guidance = list(build_planning_context(
            MemoryRetriever(engine.memory), description, ContextBudget()).guidance)
    beliefs = []
    cognition = getattr(engine, "cognition", None)
    if cognition is not None:
        beliefs = list(getattr(cognition.snapshot(), "beliefs", None) or [])
    return episodes, guidance, beliefs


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


# --------------------------------------------------------------------------
# issue #45 additions: optional-failure / optional-skip, and cross-store
# agreement between the task row, the completion event, the goal row, the
# episode outcome and memory promotion
# --------------------------------------------------------------------------


# A belief that merely QUOTES the goal description contains every resource name
# in the plan, and a negated statement ("... do not treat as proven achievable")
# is not a positive claim. Both produced a false positive in the first revision
# of these probes; the filter below is Agent 21's own implementation of the same
# idea the shared gates use, so a probe never fails a tree for its own wording.
NEGATION_CUES = ("do not", "don't", "never", "cannot", "can't", "not treat",
                 "not as ", "not a ", "unconfirmed", "unverified", "without",
                 "no evidence", "instead of")


def _positive_achievability(beliefs, resource: str) -> list:
    """Capability/resource-level achievability beliefs that really claim it."""
    hits = []
    for statement in beliefs:
        text = (statement or "")
        if not resource or resource not in text:
            continue
        if text.lower().startswith("goal "):        # goal-level, quotes the plan
            continue
        position = text.lower().find("achievable")
        if position == -1:
            continue
        window = text[max(0, position - 60):position].lower()
        if any(cue in window for cue in NEGATION_CUES):
            continue
        hits.append(text)
    return hits


def _required_verified(row: dict) -> bool:
    """Every REQUIRED step executed, produced a result and was verified."""
    indices = [i for i, req in enumerate(row["step_required"]) if req]
    if not indices:
        return False
    return (all(row["step_statuses"][i] == "succeeded" for i in indices)
            and all(row["step_attempts"][i] >= 1 for i in indices)
            and all(row["step_results"][i] for i in indices)
            and "verification.passed" in row["event_kinds"])


def _unperformed_resources(row: dict) -> set:
    return {row["step_resources"][i] for i in range(len(row["step_statuses"]))
            if row["step_statuses"][i] != "succeeded" or row["step_attempts"][i] < 1}


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("outcome", sorted(OPTIONAL_SCENARIOS))
def test_optional_unsuccess_does_not_erase_verified_required_success(
        outcome, entry, tmp_path):
    """Optional work that fails or is skipped must be represented and scoped to
    the optional step, and must not erase verified required success."""
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, outcome)
    _drive(db, sandbox, goal_id, task_id, entry, steps)
    row = _durable(db, sandbox, goal_id, task_id, steps)

    assert row["step_required"] == [True, False], (outcome, row)
    assert row["step_statuses"][0] == "succeeded", (outcome, row)
    assert row["step_attempts"][0] >= 1 and row["step_results"][0] is True, row
    assert "verification.passed" in row["event_kinds"], row

    if outcome == "optional_failure":
        assert row["step_statuses"][1] == "failed", (outcome, row)
        assert row["step_attempts"][1] >= 1, (outcome, row)
        assert row["step_errors"][1], "an optional failure left no step-level error"
    else:
        assert row["step_statuses"][1] == "skipped", (outcome, row)
        assert row["step_attempts"][1] == 0, (outcome, row)

    # verified required success survives ...
    assert row["task_status"] == "completed", (outcome, entry, row)
    assert "task.completed" in row["event_kinds"], (outcome, entry, row)
    assert row["episode_outcomes"], (outcome, entry, row)
    # ... and the optional step is never claimed as passed or promoted
    for verification in row["episode_verification"]:
        assert 1 not in (verification.get("passed") or []), (outcome, verification)
    assert not [g for g in row["prefer_guidance"] if g[2] == ABSENT], row
    assert not _positive_achievability(row["achievability_beliefs"], ABSENT), row

    if entry == "run_goal":
        assert row["goal_status"] == "completed", (outcome, row)


@pytest.mark.parametrize("outcome", sorted(AGREEMENT_SCENARIOS))
def test_persisted_state_agrees_across_task_event_goal_and_memory(outcome, tmp_path):
    """Task row, `task.completed` event, goal row, episode outcome and memory
    promotion must not contradict one another (issue #45, "Task truth")."""
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, outcome)
    _drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    row = _durable(db, sandbox, goal_id, task_id, steps)

    row_completed = row["task_status"] == "completed"
    event_completed = "task.completed" in row["event_kinds"]
    goal_completed = row["goal_status"] == "completed"
    verified = _required_verified(row)
    positive = [o for o in row["episode_outcomes"] if o in ("completed", "recovered")]

    assert row_completed == event_completed, (
        f"{outcome}: task row {row['task_status']} vs events {row['event_kinds']}")
    if row_completed:
        assert verified, (outcome, row)
        assert row["episode_outcomes"], (outcome, row)
    if goal_completed:
        assert row_completed and verified, (outcome, row)
    if positive:
        assert verified, (outcome, row)
        assert row_completed, (
            f"{outcome}: memory records a positive episode {positive} while the "
            f"durable task row is {row['task_status']} (steps="
            f"{row['step_statuses']} attempts={row['step_attempts']})")
        assert event_completed, (
            f"{outcome}: positive episode {positive} but no task.completed event "
            f"(task row {row['task_status']})")
    if not row_completed:
        assert not positive, (
            f"{outcome}: task row is {row['task_status']} yet memory recorded "
            f"{positive} - persisted status and episode outcome contradict")
    if not verified:
        assert not (row_completed or event_completed or goal_completed or positive), (
            f"{outcome}: required work unverified (steps={row['step_statuses']} "
            f"attempts={row['step_attempts']}) yet row={row['task_status']} "
            f"event={event_completed} goal={row['goal_status']} episodes={positive}")


@pytest.mark.parametrize("outcome", sorted(AGREEMENT_SCENARIOS))
def test_no_positive_memory_promotion_for_unperformed_work(outcome, tmp_path):
    """Nothing that did not execute and verify may become positive knowledge."""
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, outcome)
    _drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    row = _durable(db, sandbox, goal_id, task_id, steps)

    unperformed = {r for r in _unperformed_resources(row) if r}
    assert not [g for g in row["prefer_guidance"] if g[2] in unperformed], (
        f"{outcome}: `prefer` guidance promoted unperformed resources "
        f"{sorted(unperformed)}: {row['prefer_guidance']}")
    promoted = {r: _positive_achievability(row["achievability_beliefs"], r)
                for r in unperformed}
    assert not any(promoted.values()), (
        f"{outcome}: positive achievability belief for unperformed resources: "
        f"{{k: v for k, v in promoted.items() if v}}")
    if not _required_verified(row):
        assert not [o for o in row["episode_outcomes"]
                    if o in ("completed", "recovered")], (outcome, row)


@pytest.mark.parametrize("outcome", sorted(AGREEMENT_SCENARIOS))
def test_positive_episodes_never_outnumber_completed_task_rows(outcome, tmp_path):
    """Repeated `run_goal` must not accumulate positive memory for a goal whose
    durable task rows never reached COMPLETED.

    A positive episode per replan, with every task row `failed`, is manufactured
    progress: the memory store ends up claiming more verified success than the
    authoritative task rows contain.
    """
    db, sandbox, goal_id, task_id, steps = _scenario(tmp_path, outcome)
    _drive(db, sandbox, goal_id, task_id, "run_goal", steps)

    for _ in range(3):                        # bounded, restart-separated
        with _reopen(db, sandbox, steps) as engine:
            engine.run_goal(goal_id)

    with _reopen(db, sandbox, steps) as engine:
        tasks = engine.goal_manager.task_history(goal_id)
        goal = engine.goal_manager.get_goal(goal_id)
        episodes, guidance, beliefs = _memory(engine, goal.description)

    completed_rows = [t for t in tasks if t.status == TaskStatus.COMPLETED]
    positive = [e for e in episodes if e.outcome in ("completed", "recovered")]
    assert len(positive) <= len(completed_rows), (
        f"{outcome}: {len(positive)} positive episode(s) {['%s' % e.outcome for e in positive]} "
        f"against {len(completed_rows)} COMPLETED task row(s) "
        f"{[t.status.value for t in tasks]} - memory claims verified success the "
        f"authoritative rows do not contain")
    if positive:
        assert all(any(s.status == StepStatus.SUCCEEDED and s.attempts >= 1
                       for s in t.steps) for t in completed_rows), (
            f"{outcome}: positive episodes without an executed, succeeded step")
