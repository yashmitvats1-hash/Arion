"""Agent 21 - Round 5 (issue #78): persisted terminal states and repeated calls.

Frozen validation ref : ``candidate/reliability-2026-12-05``
Frozen validation SHA : ``5c505a413de867d485a53ad8d66da5bd097cb9c2``
Production subtree    : ``arion`` = ``ad5e617d0d3b5fc1e2b21d57a96d52a850f80709``
Test subtree          : ``tests`` = ``bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335``

Nothing in this file is a CI result. ``gh api`` reports ``check_runs.total_count
= 0`` and combined status ``pending`` for that SHA, and the repository has no
Actions workflows at all (see ``round5-2026-12-06/pin-verification.txt``). Every
number this module produces is a local sandbox pytest measurement.

WHY A SEPARATE ROUND-5 MODULE
-----------------------------
Issue #78 freezes a new validation SHA whose ``arion`` subtree is byte-identical
to the round-4 candidate ``e0905fdc`` (``ad5e617d``) but whose ``tests`` subtree
is NOT (``bba9a3b9`` vs ``0beec2e5``). Counts may never be pooled across SHAs or
environments, so round 4's byte-identical 36-check module is re-run unchanged
for comparability, and THIS module adds only what round 5 requires:

* the Fresh-04 candidate-validation cases F04-C1..F04-C4 as independent checks;
* the Fresh-12 operator-state cases that are terminal-state cases (an ``active``
  goal with zero blockers; cancellation; a pending approval with no bounded
  lifetime);
* planned-step preservation (I4b) per outcome class, including the all-optional
  plan where Fresh-04 saw a task row carrying 0 of 2 planned steps;
* the harness false-green gates as *checks* (symlink-containment reachability
  with a fresh-target positive control, strict-xfail dormancy, child-import
  attestation wiring). Agent 29 owns those fixes; this lane only measures them.

HOW TO RUN (the import trap is real - see module docstring of the round-4 file)
------------------------------------------------------------------------------
``tests/conftest.py`` of *every* tree inserts that tree into ``sys.path[0]``, so
running this file from a repository checkout imports the checkout's ``arion``,
not the pinned one. Run the byte-identical copy from a directory with no
conftest::

    cp tests/test_agent21_78_candidate_terminality_checks.py /tmp/agent21-probe/r5-candidate-checks.py
    cd /tmp/agent21-probe
    PYTHONPATH=/tmp/agent21-frozen \
    AGENT21_EXPECT_ARION=/tmp/agent21-frozen/arion/ \
    AGENT21_PIN_TREE=/tmp/agent21-frozen \
    AGENT21_PROBE=/tmp/agent21-probe/terminal-state-probe-64.py \
    AGENT21_R4=/tmp/agent21-probe/r4-candidate-checks-36.py \
    AGENT21_R5_DUMP=/tmp/agent21-probe/r5-dump.json \
      python -m pytest -o addopts='' -q -rxs -p no:cacheprovider r5-candidate-checks.py

Without ``AGENT21_EXPECT_ARION`` every check in this module SKIPS, so the shared
repository suite is never turned red by a cross-tree contract (and a skip is
reported as a skip, never as a pass).
"""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import inspect
import json
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import arion

pytestmark = pytest.mark.skipif(
    not os.environ.get("AGENT21_EXPECT_ARION"),
    reason="Agent 21 cross-tree probe: run with PYTHONPATH=<pinned-tree> and "
           "AGENT21_EXPECT_ARION=<pinned-tree>/arion/ (see module docstring)")

FROZEN_SHA = "5c505a413de867d485a53ad8d66da5bd097cb9c2"
FROZEN_ARION_SUBTREE = "ad5e617d0d3b5fc1e2b21d57a96d52a850f80709"
FROZEN_TESTS_SUBTREE = "bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335"
# Inventory digest of the pristine ``arion/`` subtree of the frozen SHA:
# md5 over sorted "<repo-relative-path>:<file-md5>" lines, __pycache__ excluded
# (78 files). Computed from a fresh codeload extraction, not from a tree that a
# previous pytest run had already written .pyc files into.
FROZEN_ARION_INVENTORY_MD5 = "a5c8328f5b6b90ef678eb0b46266edb9"
FROZEN_ARION_FILE_COUNT = 78

SECOND = "agent21-second.txt"
ALL_OUTCOMES = ["success", "failure", "skip", "denial", "unverifiable",
                "optional_failure", "optional_skip"]
REQUIRED_UNSUCCESS = ["failure", "denial", "unverifiable", "skip"]
SPELLINGS = ["required_false", "optional_true"]
OPTIONAL_CASES = ["optional_failure", "optional_skip"]
JUNK_FLAGS = ["false", "no", "0", "1", "yes", ""]
SERIES_CALLS = 5          # bounded: issue #78 forbids unbounded repeated-call series
CONVERGENCE_CALLS = 3     # bounded: how many invocations a blocker may take to appear
APPROVAL_CALLS = 3        # bounded
DENIAL_CUES = ("authorization", "denied", "denial", "permission", "approval")
REQUIRED_WORK_CUES = ("work_skipped", "required_work", "not_executed", "skipped")
DUMP_PATH = os.environ.get("AGENT21_R5_DUMP")
_DUMP: list[dict] = []


def _load(module_name: str, env_var: str, sibling: str):
    """Import a probe module BY PATH so there is exactly one definition of each
    scenario builder across rounds 2/4/5 and the suites cannot drift."""
    path = os.environ.get(env_var, str(Path(__file__).with_name(sibling)))
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


P = _load("agent21_probe64", "AGENT21_PROBE",
          "test_agent21_30_terminal_state_proposal.py")
R4 = _load("agent21_r4checks", "AGENT21_R4",
           "test_agent21_61_candidate_terminality_checks.py")

from arion.state.models import PlanStep, StepStatus, TaskStatus  # noqa: E402


def _pin_tree() -> Path:
    """Root of the pinned checkout whose ``arion`` is under test."""
    env = os.environ.get("AGENT21_PIN_TREE")
    if env:
        return Path(env)
    candidate = Path(os.environ["AGENT21_EXPECT_ARION"]).resolve()
    return candidate.parent if candidate.name == "arion" else candidate


def _record(check_id: str, **fields) -> None:
    """Append an observation to the evidence dump (flushed at session end)."""
    _DUMP.append({"check": check_id, **fields})
    if DUMP_PATH:
        Path(DUMP_PATH).write_text(json.dumps(_DUMP, indent=2, default=str),
                                   encoding="utf-8")


def pytest_sessionfinish(session, exitstatus):  # noqa: D103 - evidence flush
    if DUMP_PATH:
        Path(DUMP_PATH).write_text(
            json.dumps({"frozen_sha": FROZEN_SHA, "observations": _DUMP},
                       indent=2, default=str), encoding="utf-8")


# --------------------------------------------------------------------------
# scenario helpers (custom step lists; the outcome classes come from the
# 64-probe module so their definitions cannot drift between rounds)
# --------------------------------------------------------------------------


def _steps_for(outcome: str):
    return P.AGREEMENT_SCENARIOS[outcome]()


def _optionality_fields() -> set[str]:
    return {f.name for f in dataclasses.fields(PlanStep)} & {"required", "optional"}


def _mark_optional(step, spelling: str) -> None:
    if spelling == "required_false":
        if "required" not in _optionality_fields():
            pytest.skip("this tree's PlanStep cannot express `required=False`")
        step.required = False
    else:
        if "optional" not in _optionality_fields():
            pytest.skip("this tree's PlanStep cannot express `optional=True`")
        step.optional = True


def _mixed_steps(spelling: str, case: str):
    """Step 0 required and verifiable, step 1 declared optional and unsuccessful."""
    steps = [P._step(0, P.PRESENT)]
    tail = P._step(1, P.ABSENT) if case == "optional_failure" \
        else P._step(1, P.ABSENT, skipped=True)
    _mark_optional(tail, spelling)
    steps.append(tail)
    return steps


def _all_optional_steps(spelling: str):
    """P0 probe: a plan with NO required work at all (issue #61 P0 / F04-C3)."""
    steps = [P._step(0, P.PRESENT), P._step(1, P.ABSENT)]
    for step in steps:
        _mark_optional(step, spelling)
    return steps


def _inverse_steps(spelling: str):
    """Negative control: step 0 REQUIRED but unverifiable, step 1 optional success."""
    head = P._step(0, P.PRESENT, keys=("agent21_impossible_key",))
    tail = P._step(1, SECOND)
    _mark_optional(tail, spelling)
    return [head, tail]


def _scenario_steps(root: Path, steps, *, db_name="state.db", policy=None):
    """Durable goal + task for an explicit step list; nothing is executed."""
    sandbox = root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / P.PRESENT).write_text("agent21 payload", encoding="utf-8")
    (sandbox / SECOND).write_text("agent21 second payload", encoding="utf-8")
    db = root / db_name
    planner = P.FixedPlanner(steps, {s.capability for s in steps})
    kwargs = {} if policy is None else {"policy": policy}
    engine = P.build_engine(db, sandbox, planner=planner, model_config=P.OFFLINE, **kwargs)
    goal = engine.submit_goal(P.MIXED_GOAL)
    task = engine._plan_for_goal(goal.id)
    assert task is not None, "the engine could not produce a task for the scenario"
    engine.close()
    return db, sandbox, goal.id, task.id


def _reopen(db: Path, sandbox: Path, steps, policy=None):
    kwargs = {} if policy is None else {"policy": policy}
    return P.build_engine(db, sandbox, model_config=P.OFFLINE,
                          planner=P.FixedPlanner(steps, {s.capability for s in steps}),
                          **kwargs)


def _drive_steps(db, sandbox, goal_id, steps, policy=None, calls=1):
    """`calls` restart-separated run_goal invocations over an explicit plan."""
    views = []
    for _ in range(calls):
        with _reopen(db, sandbox, steps, policy) as engine:
            views.append(R4._goal_view(engine, goal_id))
    return views


def _durable_steps(db, sandbox, goal_id, task_id, steps, policy=None) -> dict:
    with _reopen(db, sandbox, steps, policy) as engine:
        task = engine.storage.load_task(task_id)
        goal = engine.goal_manager.get_goal(goal_id)
        events = engine.storage.list_events(task_id)
        return {
            "task_status": task.status.value,
            "step_statuses": [s.status.value for s in task.steps],
            "step_count": len(task.steps),
            "step_resources": [(s.params or {}).get("path") for s in task.steps],
            "step_results": [s.result is not None for s in task.steps],
            "event_kinds": sorted({e.kind for e in events}),
            "goal_status": goal.status_value if goal is not None else None,
            "goal_blockers": [b.get("key") or b.get("type") for b in (goal.blockers or [])]
            if goal is not None else [],
        }


# ==========================================================================
# GROUP A - the pin guard: prove which bytes were imported
# ==========================================================================


def test_r5_tree_fingerprint_the_frozen_pin_was_really_imported():
    """A1: the imported `arion` is the frozen pin's subtree, byte for byte.

    A cross-tree contract measured against the wrong tree is worse than no
    measurement at all, so this is check 1 and it is an inventory digest, not a
    path prefix: every file under the imported `arion/` is hashed and compared
    with the digest recorded from a pristine extraction of 5c505a41.
    """
    expected_prefix = os.environ.get("AGENT21_EXPECT_ARION")
    assert expected_prefix, "set AGENT21_EXPECT_ARION to the pinned tree's arion/ prefix"
    assert arion.__file__.startswith(expected_prefix), (
        f"imported {arion.__file__}, expected a tree under {expected_prefix}")
    root = Path(arion.__file__).resolve().parent
    lines = []
    for path in sorted(root.rglob("*")):
        if path.is_dir() or "__pycache__" in path.parts:
            continue
        lines.append(f"arion/{path.relative_to(root).as_posix()}:"
                     f"{hashlib.md5(path.read_bytes()).hexdigest()}")
    digest = hashlib.md5(("\n".join(lines) + "\n").encode()).hexdigest()
    _record("A1_pin_fingerprint", imported_from=str(arion.__file__),
            file_count=len(lines), inventory_md5=digest,
            expected_inventory_md5=FROZEN_ARION_INVENTORY_MD5,
            frozen_sha=FROZEN_SHA, arion_subtree=FROZEN_ARION_SUBTREE,
            tests_subtree=FROZEN_TESTS_SUBTREE)
    assert len(lines) == FROZEN_ARION_FILE_COUNT, (
        f"the imported arion/ subtree has {len(lines)} files, the frozen pin "
        f"{FROZEN_SHA[:10]} has {FROZEN_ARION_FILE_COUNT}")
    assert digest == FROZEN_ARION_INVENTORY_MD5, (
        f"the imported arion/ subtree is NOT byte-identical to the frozen pin "
        f"{FROZEN_SHA[:10]}: inventory md5 {digest} != "
        f"{FROZEN_ARION_INVENTORY_MD5}. Counts from this run must not be "
        f"reported against that SHA.")


# ==========================================================================
# GROUP B - persisted terminal states and repeated calls (issue #78 lane)
# ==========================================================================


@pytest.mark.parametrize("outcome", REQUIRED_UNSUCCESS)
def test_r5_required_unsuccess_is_terminal_on_the_first_call(outcome, tmp_path):
    """B1 (D1 / F04-C4): one invocation over required work that can never
    succeed must land in a durable non-success state - the replan budget is a
    backstop, not the only terminality mechanism."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    # _goal_view performs exactly ONE run_goal, so this measures the FIRST call
    with _reopen(db, sandbox, steps) as engine:
        call = R4._goal_view(engine, goal_id)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("B1_first_call_terminality", outcome=outcome, call=call, durable=durable)
    assert call["durable_goal_status"] in P.DURABLE_NON_SUCCESS, (
        f"{outcome}: after ONE run_goal over required work that can never succeed "
        f"(step_statuses={durable['step_statuses']}) the durable goal state is "
        f"{call['durable_goal_status']!r} with blockers {call['goal_blockers']}; "
        f"expected one of {sorted(P.DURABLE_NON_SUCCESS)}")
    assert call["returned"] in P.DURABLE_NON_SUCCESS, (outcome, call)
    assert call["next_action"] != "replan", (
        f"{outcome}: the goal is durably {call['durable_goal_status']!r} but the "
        f"engine still asks for `replan`, which is what mints another failed task "
        f"on the next invocation: {call}")


@pytest.mark.parametrize("outcome", REQUIRED_UNSUCCESS)
def test_r5_repeated_run_goal_never_mints_a_new_task(outcome, tmp_path):
    """B2 (D1 / F04-C4): after the first terminal decision, `calls` further
    restart-separated run_goal invocations must not add task rows, change the
    task status, or change the goal's blocker set."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    views = _drive_steps(db, sandbox, goal_id, steps, calls=SERIES_CALLS)
    counts = [v["task_count"] for v in views]
    statuses = [tuple(v["task_statuses"]) for v in views]
    blockers = [tuple(v["goal_blockers"]) for v in views]
    goal_states = [v["durable_goal_status"] for v in views]
    _record("B2_repeated_calls", outcome=outcome, calls=SERIES_CALLS,
            invocation_accounting="P._drive is invocation 1; the series entries are "
                                  "invocations 2..%d" % (SERIES_CALLS + 1),
            task_counts=counts, task_statuses=statuses, blockers=blockers,
            goal_states=goal_states, next_actions=[v["next_action"] for v in views])
    assert counts == [counts[0]] * SERIES_CALLS, (
        f"{outcome}: repeated run_goal minted new tasks: task_count {counts} over "
        f"{SERIES_CALLS} restart-separated invocations. A terminal decision must be "
        f"idempotent; growth means every caller re-litigates finished work.")
    assert len(set(statuses)) == 1, (
        f"{outcome}: task statuses drifted across invocations: {statuses}")
    assert len(set(blockers)) == 1, (
        f"{outcome}: the goal's blocker set drifted across invocations: {blockers}")
    assert len(set(goal_states)) == 1, (
        f"{outcome}: the durable goal state drifted across invocations: {goal_states}")


@pytest.mark.parametrize("outcome", ALL_OUTCOMES)
def test_r5_task_row_preserves_every_planned_step(outcome, tmp_path):
    """B3 (I4b / F04-C3): the persisted task row must still carry every planned
    step, with a status, whatever the outcome. A row that drops planned steps
    makes 'what was planned' unrecoverable and 'what was not done' unauditable."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("B3_planned_steps_preserved", outcome=outcome, planned=len(steps),
            persisted=durable["step_count"], step_statuses=durable["step_statuses"],
            step_resources=durable["step_resources"], task_status=durable["task_status"])
    assert durable["step_count"] == len(steps), (
        f"{outcome}: the plan had {len(steps)} steps "
        f"({[ (s.params or {}).get('path') for s in steps ]}) but the persisted task "
        f"row carries {durable['step_count']} ({durable['step_resources']}): planned "
        f"work was erased instead of being recorded as not done.")
    assert all(status for status in durable["step_statuses"]), (
        f"{outcome}: a persisted step has no status: {durable['step_statuses']}")


@pytest.mark.parametrize("outcome", REQUIRED_UNSUCCESS)
def test_r5_no_success_signal_without_verified_required_work(outcome, tmp_path):
    """B4: no `task.completed` event, no completed task row, no achieved goal for
    required work that was not verified."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("B4_no_false_success", outcome=outcome, durable=durable)
    assert "task.completed" not in durable["event_kinds"], (
        f"{outcome}: the event log contains `task.completed` although required work "
        f"was not verified: {durable['event_kinds']}")
    assert durable["task_status"] != TaskStatus.COMPLETED.value, (
        f"{outcome}: task row is {durable['task_status']!r} "
        f"(steps={durable['step_statuses']})")
    assert durable["goal_status"] != "completed", (outcome, durable)


def test_r5_denial_blocks_the_goal_on_the_observing_call(tmp_path):
    """B5a (D2): the invocation that observes a step-correlated authorization
    denial must leave a durable goal-level blocker an operator can act on - not
    only episode provenance, and not only after a later invocation."""
    steps = _steps_for("denial")
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:      # invocation 1
        engine.run_goal(goal_id)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("B5a_denial_blocker_call1", invocation=1, durable=durable)
    joined = " ".join(str(b).lower() for b in durable["goal_blockers"])
    assert durable["goal_blockers"], (
        f"denial: after the invocation that observed the refusal the goal carries no "
        f"blocker at all (state {durable['goal_status']!r}, task "
        f"{durable['task_status']!r}, steps {durable['step_statuses']}): an operator "
        f"reading the goal row cannot tell that authorization was refused")
    assert any(cue in joined for cue in DENIAL_CUES), (
        f"denial: goal blockers {durable['goal_blockers']} do not name the refusal; "
        f"expected one of {DENIAL_CUES}")


def test_r5_denial_blocker_eventually_appears_and_then_stays(tmp_path):
    """B5b (bounded convergence control for B5a): over CONVERGENCE_CALLS
    restart-separated invocations a denial-cued blocker must appear at some point
    and, once present, never disappear."""
    steps = _steps_for("denial")
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    states = []
    for index in range(1, CONVERGENCE_CALLS + 1):
        with _reopen(db, sandbox, steps) as engine:
            engine.run_goal(goal_id)
        states.append((index, _durable_steps(db, sandbox, goal_id, task_id, steps)))
    cued = [(i, s["goal_blockers"]) for i, s in states
            if any(cue in " ".join(str(b).lower() for b in s["goal_blockers"])
                   for cue in DENIAL_CUES)]
    _record("B5b_denial_blocker_convergence", calls=CONVERGENCE_CALLS,
            goal_states=[s["goal_status"] for _, s in states],
            blockers=[s["goal_blockers"] for _, s in states],
            denial_cued=cued)
    assert cued, (
        f"denial: no invocation in {CONVERGENCE_CALLS} restart-separated calls ever "
        f"recorded a denial-cued goal blocker (blockers per call: "
        f"{[s['goal_blockers'] for _, s in states]}, goal states "
        f"{[s['goal_status'] for _, s in states]}). The refusal is durable only in "
        f"episode provenance, so the goal row never tells an operator why work stopped.")
    first_cued = cued[0][0]
    assert len(cued) == CONVERGENCE_CALLS - first_cued + 1, (
        f"denial: the blocker appeared and vanished again: {cued}")


def test_r5_skip_blocks_the_goal_on_the_observing_call(tmp_path):
    """B6a: required work that arrives already SKIPPED must block the goal on the
    invocation that observed it.

    CORRECTION TO A PUBLISHED ROUND-4 CLAIM: round 4 reported this case as
    correct-and-durable "on call 1". It is not. `scripts/agent21_terminal_state_series.py`
    drives `run_goal` once and then numbers its series from 1, and its
    `after_drive` snapshot is built AFTER the series loop, so the round-4 evidence
    labelled the SECOND invocation "call 1" and labelled the state after N
    invocations "after_drive". Measured with correct accounting at the frozen pin,
    invocation 1 leaves the goal `active` with zero blockers; the `work_skipped`
    blocker only appears on invocation 2 (see B6b).
    """
    steps = _steps_for("skip")
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:      # invocation 1
        engine.run_goal(goal_id)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("B6a_skip_blocker_call1", invocation=1, durable=durable)
    joined = " ".join(str(b).lower() for b in durable["goal_blockers"])
    assert durable["goal_blockers"], (
        f"skip: after the invocation that observed unexecuted required work the goal "
        f"is {durable['goal_status']!r} with NO blocker (task "
        f"{durable['task_status']!r}, steps {durable['step_statuses']}): the durable "
        f"record does not yet say that required work was not executed")
    assert any(cue in joined for cue in REQUIRED_WORK_CUES), (
        f"skip: blockers {durable['goal_blockers']} do not name unexecuted required work")
    assert durable["task_status"] != TaskStatus.COMPLETED.value, durable


def test_r5_skip_converges_to_a_durable_blocker_and_stays(tmp_path):
    """B6b (positive control for B6a, and the correction's evidence): the
    `work_skipped` blocker DOES appear - one invocation late - and then stays
    stable with no additional task rows."""
    steps = _steps_for("skip")
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    states = []
    for index in range(1, CONVERGENCE_CALLS + 1):
        with _reopen(db, sandbox, steps) as engine:
            engine.run_goal(goal_id)
            tasks = engine.goal_manager.task_history(goal_id)
        states.append((index, _durable_steps(db, sandbox, goal_id, task_id, steps),
                       len(tasks), [t.status.value for t in tasks]))
    _record("B6b_skip_convergence", calls=CONVERGENCE_CALLS,
            goal_states=[s["goal_status"] for _, s, _, _ in states],
            blockers=[s["goal_blockers"] for _, s, _, _ in states],
            task_counts=[n for _, _, n, _ in states],
            task_statuses=[ts for _, _, _, ts in states])
    blocked = [(i, s["goal_blockers"]) for i, s, _, _ in states if s["goal_blockers"]]
    assert blocked, (
        f"skip: {CONVERGENCE_CALLS} invocations never produced a durable blocker: "
        f"{[s['goal_status'] for _, s, _, _ in states]}")
    first = blocked[0][0]
    assert len(blocked) == CONVERGENCE_CALLS - first + 1, (
        f"skip: the blocker appeared and vanished again: {blocked}")
    assert [n for _, _, n, _ in states] == [1] * CONVERGENCE_CALLS, (
        f"skip: repeated invocations manufactured task rows: "
        f"{[n for _, _, n, _ in states]}")


@pytest.mark.parametrize("outcome", ALL_OUTCOMES)
def test_r5_the_second_invocation_does_not_change_the_terminal_decision(outcome, tmp_path):
    """B7 (corrected invocation accounting): the decision recorded by invocation 1
    must be the decision invocation 2 reports. A second call that changes the goal
    state, or adds a task row, means the first decision was not durable."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    reads = []
    for index in (1, 2):
        with _reopen(db, sandbox, steps) as engine:
            engine.run_goal(goal_id)
            tasks = engine.goal_manager.task_history(goal_id)
        durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
        reads.append({"invocation": index, "task_count": len(tasks),
                      "task_statuses": [t.status.value for t in tasks], **durable})
    _record("B7_invocation_accounting", outcome=outcome, reads=reads)
    first, second = reads
    keys = ("task_status", "step_statuses", "goal_status", "goal_blockers")
    assert {k: first[k] for k in keys} == {k: second[k] for k in keys}, (
        f"{outcome}: invocation 2 changed the durable decision made by invocation 1: "
        f"{ {k: (first[k], second[k]) for k in keys if first[k] != second[k]} }")
    assert first["task_count"] == second["task_count"] == 1, (
        f"{outcome}: invocation 2 added task rows ({first['task_count']} -> "
        f"{second['task_count']}, statuses {second['task_statuses']}): a terminal "
        f"decision is being re-litigated on every call")


@pytest.mark.parametrize("outcome", ALL_OUTCOMES)
def test_r5_an_active_goal_always_carries_a_blocker_or_a_next_action(outcome, tmp_path):
    """B8a (Fresh-12 operator-state case 1, weakest form): `active` with zero
    blockers and no next action is unreachable state for an operator."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:      # exactly one run_goal
        view = R4._goal_view(engine, goal_id)
    _record("B8a_active_goal_is_actionable", outcome=outcome, view=view)
    if view["durable_goal_status"] != "active":
        return  # nothing to check: the goal is not claiming to be in progress
    assert view["goal_blockers"] or view["next_action"] not in (None, "none"), (
        f"{outcome}: the goal is durably `active` with zero blockers and next_action "
        f"{view['next_action']!r} (tasks={view['task_statuses']}): an operator sees "
        f"'in progress' although no work can progress and nothing says why")


@pytest.mark.parametrize("outcome", ALL_OUTCOMES)
def test_r5_an_active_goal_whose_tasks_are_all_terminal_carries_a_blocker(outcome, tmp_path):
    """B8b (Fresh-12 operator-state case 1, strong form): `active` + every task
    already terminal + zero blockers is a dead end dressed as progress. A
    `next_action` of `replan` does not make it actionable when the plan can never
    succeed, so the goal row must carry a blocker that names the reason."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:      # exactly one run_goal
        view = R4._goal_view(engine, goal_id)
    _record("B8b_active_with_terminal_tasks", outcome=outcome, view=view)
    if view["durable_goal_status"] != "active":
        return
    terminal = {"failed", "completed", "cancelled"}
    assert view["task_statuses"] and all(s in terminal for s in view["task_statuses"]), (
        f"{outcome}: not every task is terminal ({view['task_statuses']}), so `active` "
        f"may legitimately mean 'work in progress'")
    assert view["goal_blockers"], (
        f"{outcome}: the goal is durably `active`, every task is terminal "
        f"({view['task_statuses']}) and the goal carries ZERO blockers "
        f"(next_action={view['next_action']!r}, reason={view['reason']!r}). An "
        f"operator reading the goal row sees work in progress with nothing to act on.")


@pytest.mark.parametrize("outcome", ALL_OUTCOMES)
def test_r5_terminal_state_is_stable_across_a_restart(outcome, tmp_path):
    """B9 (Fresh-12 'stale snapshots'): two restart-separated READS of the same
    durable state (no invocation in between) must agree."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:      # exactly one run_goal
        engine.run_goal(goal_id)
    first = _durable_steps(db, sandbox, goal_id, task_id, steps)
    second = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("B9_restart_stability", outcome=outcome, first=first, second=second)
    keys = ("task_status", "step_statuses", "step_count", "goal_status",
            "goal_blockers", "event_kinds")
    assert {k: first[k] for k in keys} == {k: second[k] for k in keys}, (
        f"{outcome}: the persisted state changed between two restart-separated "
        f"reads with no invocation in between: "
        f"{ {k: (first[k], second[k]) for k in keys if first[k] != second[k]} }")


def _goal_only(root: Path, steps, description: str, *, db_name="state.db"):
    """Persist a goal WITHOUT pre-planning: the operator/CLI entry path, where
    `run_goal` does its own planning."""
    sandbox = root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / P.PRESENT).write_text("agent21 payload", encoding="utf-8")
    (sandbox / SECOND).write_text("agent21 second payload", encoding="utf-8")
    db = root / db_name
    engine = P.build_engine(db, sandbox,
                            planner=P.FixedPlanner(steps, {s.capability for s in steps}),
                            model_config=P.OFFLINE)
    goal = engine.submit_goal(description)
    engine.close()
    return db, sandbox, goal.id


def _first_task_id(db, sandbox, steps, goal_id):
    with _reopen(db, sandbox, steps) as engine:
        tasks = engine.goal_manager.task_history(goal_id)
        return tasks[0].id if tasks else None


def _description_for(steps) -> str:
    return f"{steps[0].action} {steps[0].params['path']}"


@pytest.mark.parametrize("outcome", REQUIRED_UNSUCCESS)
def test_r5_the_durable_terminal_state_does_not_depend_on_the_entry_path(outcome, tmp_path):
    """B10: the same plan and the same outcome must produce the same durable
    terminal state on invocation 1 whether the task row was planned by an earlier
    call (`engine._plan_for_goal`, the resume/pre-planned path every Agent 21
    probe uses) or planned inside `run_goal` itself (the operator/CLI path).

    MEASURED AT THE FROZEN PIN: for `skip` the two entry paths disagree - the
    pre-planned path leaves the goal `active` with zero blockers after invocation
    1 and only records `work_skipped` on invocation 2, while the plain `run_goal`
    path records `blocked ['work_skipped']` on invocation 1. This is also why the
    round-4 repeat harness (which does not pre-plan) and the round-4/5 probe
    modules (which do) reported different first-call states for the same scenario.
    """
    steps = _steps_for(outcome)
    description = _description_for(steps)

    pre_db, pre_sandbox, pre_goal, pre_task = _scenario_steps(tmp_path / "pre", steps)
    with _reopen(pre_db, pre_sandbox, steps) as engine:
        engine.run_goal(pre_goal)
    pre_state = _durable_steps(pre_db, pre_sandbox, pre_goal, pre_task, steps)

    plain_db, plain_sandbox, plain_goal = _goal_only(tmp_path / "plain", steps, description)
    with _reopen(plain_db, plain_sandbox, steps) as engine:
        engine.run_goal(plain_goal)
    plain_task = _first_task_id(plain_db, plain_sandbox, steps, plain_goal)
    plain_state = _durable_steps(plain_db, plain_sandbox, plain_goal, plain_task, steps)

    _record("B10_entry_path_sensitivity", outcome=outcome,
            pre_planned=pre_state, plain_run_goal=plain_state)
    keys = ("task_status", "step_statuses", "goal_status", "goal_blockers")
    assert {k: pre_state[k] for k in keys} == {k: plain_state[k] for k in keys}, (
        f"{outcome}: invocation 1 recorded a DIFFERENT durable terminal state "
        f"depending on the entry path - pre-planned task "
        f"{ {k: pre_state[k] for k in keys} } vs plain run_goal "
        f"{ {k: plain_state[k] for k in keys} }. A restarted or resumed caller and a "
        f"first-time caller must not leave different durable records for the same "
        f"plan and outcome.")


@pytest.mark.parametrize("outcome", REQUIRED_UNSUCCESS)
def test_r5_plain_run_goal_records_the_blocker_on_the_first_call(outcome, tmp_path):
    """B11 (positive control for B6a/B10, operator path): with no pre-existing task
    row, invocation 1 must already leave the reason durable - `work_skipped` for
    skipped required work, and a non-`active` goal state for every required
    unsuccess class."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id = _goal_only(tmp_path, steps, _description_for(steps))
    with _reopen(db, sandbox, steps) as engine:
        engine.run_goal(goal_id)
    task_id = _first_task_id(db, sandbox, steps, goal_id)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("B11_plain_run_goal_first_call", outcome=outcome, durable=durable)
    if outcome == "skip":
        assert durable["goal_status"] == "blocked" and "work_skipped" in durable["goal_blockers"], (
            f"skip: the operator path did not record the unexecuted-work blocker on "
            f"invocation 1: {durable}")
    assert durable["task_status"] != TaskStatus.COMPLETED.value, durable


@pytest.mark.parametrize("outcome", REQUIRED_UNSUCCESS)
def test_r5_the_persisted_progress_snapshot_describes_the_rows_it_summarizes(outcome, tmp_path):
    """B12 (Fresh-12 F12-02, cross-checked at data level in my lane): the persisted
    progress snapshot (`GoalManager.summarize()` -> `goal.progress_metadata`) must
    describe the same work the store actually holds. A creation-time snapshot
    rendered after the task has terminally failed is a stale record presented as
    current state.

    Read order matters and is the operator's: `summarize()` first (it does not
    write), then `evaluate()` (which persists fresh metadata).
    """
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:      # exactly one run_goal
        engine.run_goal(goal_id)
    with _reopen(db, sandbox, steps) as engine:
        summary = engine.goal_manager.summarize(goal_id)
        snapshot = dict(summary.get("progress") or {})
        tasks = engine.goal_manager.task_history(goal_id)
        live_status = [t.status.value for t in tasks]
        result, _goal = engine.goal_manager.evaluate(goal_id)
        live = result.to_dict()
    _record("B12_persisted_snapshot_vs_rows", outcome=outcome,
            snapshot=snapshot, summarize_tasks=summary.get("tasks"),
            durable_task_count=len(tasks), durable_task_statuses=live_status,
            live_evaluation=live)
    assert snapshot, (
        f"{outcome}: no progress snapshot was persisted at all, so any operator "
        f"surface reading `progress_metadata` renders nothing: {summary}")
    snapshot_tasks = (snapshot.get("evidence") or {}).get("tasks")
    assert snapshot_tasks == len(tasks), (
        f"{outcome}: the persisted progress snapshot describes {snapshot_tasks} "
        f"task(s) while the store holds {len(tasks)} ({live_status}): "
        f"`summarize()` renders a creation-time snapshot as current state "
        f"(snapshot next_action={snapshot.get('next_action')!r}, "
        f"status={snapshot.get('status')!r}; live evaluation says "
        f"next_action={live.get('next_action')!r}, status={live.get('status')!r})")
    terminal = {"failed", "completed", "cancelled"}
    if live_status and all(s in terminal for s in live_status):
        assert snapshot.get("next_action") != "continue", (
            f"{outcome}: every task is terminal ({live_status}) but the persisted "
            f"snapshot still says next_action={snapshot.get('next_action')!r}")


# ==========================================================================
# GROUP C - optionality declarations (D5 / D6 / F04-C1 / F04-C2 / F04-C3)
# ==========================================================================


@pytest.mark.parametrize("case", OPTIONAL_CASES)
@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r5_optional_unsuccess_never_erases_verified_required_success(spelling, case, tmp_path):
    """C1 (D5 / F04-C2): a declared-optional step that fails or is skipped must
    not fail the task, must not block the goal, and must not erase the verified
    required success next to it - under EITHER spelling of 'not required'."""
    steps = _mixed_steps(spelling, case)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("C1_optional_does_not_erase_required", spelling=spelling, case=case,
            durable=durable)
    assert durable["task_status"] == TaskStatus.COMPLETED.value, (
        f"{spelling}/{case}: step 0 was executed and verified, step 1 was declared "
        f"not required, yet the task row is {durable['task_status']!r} with steps "
        f"{durable['step_statuses']}: verified required success was erased by an "
        f"optional step's outcome")
    assert durable["goal_status"] == "completed", (spelling, case, durable)
    assert not durable["goal_blockers"], (
        f"{spelling}/{case}: the goal is blocked by {durable['goal_blockers']} "
        f"although only declared-optional work is missing")
    assert durable["step_count"] == 2, (spelling, case, durable)


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r5_required_predicates_agree_for_one_plan(spelling, tmp_path):
    """C2 (D5): every function on this tree that answers 'which steps are
    REQUIRED?' must give the same answer for the same persisted task. Two
    disagreeing predicates mean the engine and the outcome evaluator enforce
    different contracts on the same record."""
    steps = _mixed_steps(spelling, "optional_failure")
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:
        task = engine.storage.load_task(task_id)
        report = R4._required_predicates(task)
    _record("C2_predicate_agreement", spelling=spelling, **report)
    values = {name: value for name, value in report["predicates"].items()
              if not name.endswith("evaluate_completion.required")}
    assert len(values) >= 2, (
        f"only {sorted(values)} answers 'which steps are required?' on this tree; "
        f"the dual-predicate check needs both models.task_required_steps and "
        f"outcomes.step_is_required")
    distinct = {tuple(v) for v in values.values() if isinstance(v, list)}
    assert len(distinct) == 1, (
        f"{spelling}: the required-set predicates disagree for ONE persisted task: "
        f"{values}. The engine completes tasks with one set and the outcome "
        f"evaluator reasons with the other.")


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r5_persisted_flags_match_the_declaration(spelling, tmp_path):
    """C3: whatever spelling the planner used, the persisted step must not come
    back with the opposite declaration (silent inversion at the boundary)."""
    steps = _mixed_steps(spelling, "optional_failure")
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:
        task = engine.storage.load_task(task_id)
        persisted = [{
            "index": s.index,
            "required": getattr(s, "required", None),
            "optional": getattr(s, "optional", None),
        } for s in task.steps]
    _record("C3_persisted_flags", spelling=spelling, persisted=persisted)
    tail = persisted[1]
    declared_optional = (tail.get("required") is False) if spelling == "required_false" \
        else bool(tail.get("optional"))
    assert declared_optional, (
        f"{spelling}: step 1 was declared not required but persisted as {tail}: "
        f"the declaration was inverted or dropped by the storage boundary")
    assert persisted[0].get("required") is not False and not persisted[0].get("optional"), (
        f"{spelling}: step 0 was declared REQUIRED but persisted as {persisted[0]}")


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r5_all_optional_plan_is_never_reported_completed(spelling, tmp_path):
    """C4a (P0 / F04-C3): 'nothing was required' is not evidence of achievement.
    A plan whose every step is optional must never be reported COMPLETED."""
    steps = _all_optional_steps(spelling)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("C4a_all_optional_not_completed", spelling=spelling, durable=durable)
    assert durable["task_status"] != TaskStatus.COMPLETED.value, (
        f"{spelling}: an all-optional plan with an unexecuted step was reported "
        f"{durable['task_status']!r} (steps={durable['step_statuses']})")
    assert durable["goal_status"] != "completed", (spelling, durable)


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r5_all_optional_plan_preserves_its_planned_steps(spelling, tmp_path):
    """C4b (F04-C3 / I4b): refusing an all-optional plan must still record what
    was planned. Fresh-04 measured a task row carrying 0 of 2 planned steps."""
    steps = _all_optional_steps(spelling)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("C4b_all_optional_steps_preserved", spelling=spelling, planned=len(steps),
            persisted=durable["step_count"], durable=durable)
    assert durable["step_count"] == len(steps), (
        f"{spelling}: the all-optional plan had {len(steps)} steps but the persisted "
        f"task row carries {durable['step_count']} ({durable['step_resources']}) with "
        f"status {durable['task_status']!r}: the refusal destroyed the plan it "
        f"refused, so the record cannot show what was declined")


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r5_required_unverified_with_optional_success_still_fails(spelling, tmp_path):
    """C5 (negative control for C1/C4): making optionality honoured must not make
    REQUIRED work optional. Step 0 is required and unverifiable, step 1 is
    declared optional and succeeds - the task must still fail."""
    steps = _inverse_steps(spelling)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("C5_required_unverified_still_fails", spelling=spelling, durable=durable)
    assert durable["task_status"] != TaskStatus.COMPLETED.value, (
        f"{spelling}: the REQUIRED step was executed but not verified "
        f"({durable['step_statuses']}) and the task was still reported "
        f"{durable['task_status']!r}: an optional success bought a completion")
    assert durable["goal_status"] != "completed", (spelling, durable)


@pytest.mark.parametrize("flag", JUNK_FLAGS)
def test_r5_non_boolean_optionality_declaration_fails_closed(flag):
    """C6 (D6 / F04-C1): a malformed optionality declaration must never demote
    required work. `bool("false")` is True, so an untyped coercion turns the
    string 'false' into 'this step is optional' - a semantic inversion driven by
    data, exactly what fail-closed parsing exists to prevent."""
    payload = {"index": 0, "intent": "read x", "capability": "filesystem.read",
               "action": "read", "scope": "filesystem:read", "params": {"path": "x"},
               "verification": {"kind": "schema_keys", "spec": {"keys": ["content"]}},
               "optional": flag}
    try:
        step = PlanStep.from_dict(dict(payload))
    except Exception as exc:  # refusing a malformed declaration IS fail-closed
        _record("C6_junk_optional_declaration", flag=repr(flag), refused=type(exc).__name__)
        return
    demoted = bool(getattr(step, "optional", False)) or \
        getattr(step, "required", True) is False
    _record("C6_junk_optional_declaration", flag=repr(flag), refused=None,
            optional=getattr(step, "optional", None),
            required=getattr(step, "required", None), demoted=demoted)
    assert not demoted, (
        f"PlanStep.from_dict(optional={flag!r}) produced optional="
        f"{getattr(step, 'optional', None)!r}, required="
        f"{getattr(step, 'required', None)!r}: a malformed declaration silently "
        f"demoted required work. `required` is type-checked in the same "
        f"constructor, so the asymmetry is not a missing feature but an "
        f"inconsistent one.")


def test_r5_legacy_step_without_optionality_flags_rehydrates_as_required():
    """C7 (positive control): a record written before optionality existed must
    rehydrate as REQUIRED, not as optional."""
    payload = {"index": 0, "intent": "read x", "capability": "filesystem.read",
               "action": "read", "scope": "filesystem:read", "params": {"path": "x"},
               "verification": {"kind": "schema_keys", "spec": {"keys": ["content"]}}}
    step = PlanStep.from_dict(dict(payload))
    _record("C7_legacy_required", required=getattr(step, "required", None),
            optional=getattr(step, "optional", None))
    assert getattr(step, "required", True) is not False, payload
    assert not bool(getattr(step, "optional", False)), (
        f"a legacy record with no optionality flags rehydrated as optional: {step}")


def test_r5_conflicting_optionality_record_is_inconclusive(tmp_path):
    """C8 (Fresh-04's D5-conflict case): `required=True` AND `optional=True` in
    one record. The observed resolution is recorded as evidence, but the SEMANTIC
    ruling is Agent 3's (issue #78 §2, Fresh-04: deferred). This check is
    therefore reported INCONCLUSIVE - a documented skip, never a pass.

    Structural fact measured here: on this tree `PlanStep.optional` defaults to
    False and `PlanStep.required` defaults to True, so ANY step marked optional
    only through the `optional` field is necessarily a conflicting record. The
    conflict is not an exotic input; it is what the second spelling produces.
    """
    fields = {f.name: f.default for f in dataclasses.fields(PlanStep)
              if f.name in ("required", "optional")}
    step = P._step(0, P.PRESENT)
    step.optional = True
    resolved = {"step_is_required": None, "task_required_steps_index": None}
    try:
        from arion.state import outcomes as _outcomes
        resolved["step_is_required"] = _outcomes.step_is_required(step)
    except Exception as exc:
        resolved["step_is_required"] = f"CALL-ERROR: {exc}"
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, [step])
    with _reopen(db, sandbox, [step]) as engine:
        task = engine.storage.load_task(task_id)
        report = R4._required_predicates(task)
    round_trip = PlanStep.from_dict(json.loads(json.dumps(step.to_dict(), default=str)))
    _record("C8_conflicting_declaration", defaults=fields,
            persisted_required=getattr(step, "required", None),
            persisted_optional=getattr(step, "optional", None),
            resolved=resolved, predicates=report["predicates"],
            to_dict=step.to_dict(),
            round_trip={"required": getattr(round_trip, "required", None),
                        "optional": getattr(round_trip, "optional", None)},
            verdict="INCONCLUSIVE")
    pytest.skip(
        "INCONCLUSIVE by ownership: `required=True` + `optional=True` resolves to "
        f"OPTIONAL on this tree (step_is_required={resolved['step_is_required']}, "
        f"predicates={report['predicates']}). Issue #78 §2 (Fresh-04) defers the "
        "semantic ruling to Agent 3, so this lane records the observation and "
        "asserts no verdict. Note the structural fact: `optional` defaults False "
        "while `required` defaults True, so every `optional=True`-only spelling is "
        "a conflicting record.")


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_r5_optionality_survives_a_persistence_round_trip(spelling):
    """C9: to_dict -> from_dict must preserve the declaration exactly."""
    step = P._step(0, P.PRESENT)
    _mark_optional(step, spelling)
    before = {"required": getattr(step, "required", None),
              "optional": getattr(step, "optional", None)}
    payload = step.to_dict()
    after_step = PlanStep.from_dict(json.loads(json.dumps(payload, default=str)))
    after = {"required": getattr(after_step, "required", None),
             "optional": getattr(after_step, "optional", None)}
    _record("C9_round_trip", spelling=spelling, before=before, payload=payload, after=after)
    assert before == after, (
        f"{spelling}: optionality did not survive to_dict/from_dict: {before} -> "
        f"{after} via {payload}")


# ==========================================================================
# GROUP D - cross-store agreement on the terminal state
# ==========================================================================


@pytest.mark.parametrize("outcome", ["success", "failure", "skip", "denial",
                                     "optional_failure"])
def test_r5_stores_agree_on_the_terminal_state(outcome, tmp_path):
    """D1: task row, event log, goal row and episode memory must describe the
    same terminal state. A completion claimed by one store and not another is how
    a false success survives an audit."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    durable = P._durable(db, sandbox, goal_id, task_id, steps)
    completed_row = durable["task_status"] == TaskStatus.COMPLETED.value
    completed_event = "task.completed" in durable["event_kinds"]
    completed_goal = durable["goal_status"] == "completed"
    positive_episodes = [o for o in durable["episode_outcomes"]
                         if str(o).lower() in R4.POSITIVE_EPISODES]
    _record("D1_store_agreement", outcome=outcome, completed_row=completed_row,
            completed_event=completed_event, completed_goal=completed_goal,
            positive_episodes=positive_episodes, durable=durable)
    assert completed_row == completed_event, (
        f"{outcome}: the task row and the event log disagree about completion - row "
        f"{durable['task_status']!r}, `task.completed` present {completed_event}, "
        f"events {durable['event_kinds']}")
    assert completed_goal == completed_row, (
        f"{outcome}: the goal row disagrees with the task row - goal "
        f"{durable['goal_status']!r}, task {durable['task_status']!r}")
    if not completed_row:
        assert not positive_episodes, (
            f"{outcome}: task is {durable['task_status']!r} but memory promoted "
            f"positive episodes {positive_episodes}")


@pytest.mark.parametrize("outcome", REQUIRED_UNSUCCESS)
def test_r5_one_invocation_records_at_most_one_episode_per_task(outcome, tmp_path):
    """D2: one invocation must not multiply episodes for the same task - a
    duplicated episode is duplicated evidence for a decision made once."""
    steps = _steps_for(outcome)
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    P._drive(db, sandbox, goal_id, task_id, "run_goal", steps)
    before = P._durable(db, sandbox, goal_id, task_id, steps)
    views = _drive_steps(db, sandbox, goal_id, steps, calls=1)
    after = P._durable(db, sandbox, goal_id, task_id, steps)
    _record("D2_episode_multiplicity", outcome=outcome,
            episodes_before=len(before["episode_outcomes"]),
            episodes_after=len(after["episode_outcomes"]), view=views[0])
    assert len(after["episode_outcomes"]) - len(before["episode_outcomes"]) <= 1, (
        f"{outcome}: ONE further invocation added "
        f"{len(after['episode_outcomes']) - len(before['episode_outcomes'])} episodes "
        f"({before['episode_outcomes']} -> {after['episode_outcomes']})")


# ==========================================================================
# GROUP E - cancellation and the lifetime of a pending approval
#           (Fresh-12 operator-state cases, cross-checked in my lane)
# ==========================================================================


def _approval_policy():
    """A legal operator configuration: reads allowed, but every read step needs
    an approval (risk `low` is declared by the filesystem.read actions)."""
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
    return ResourcePolicy(allowed_scopes={"filesystem:read"},
                          risk_approve={"low"}, risk_deny={"high"},
                          boundaries={"filesystem:path": RelativePathBoundary()})


def _pending_approval(tmp_path):
    """Drive a plan whose only step needs approval; the default handler is
    `PendingApprovalHandler`, so the request stays PENDING."""
    steps = [P._step(0, P.PRESENT)]
    policy = _approval_policy()
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps, policy=policy)
    with _reopen(db, sandbox, steps, policy) as engine:
        engine.run_goal(goal_id)
        pending = [r for r in engine.approval_store.list_requests(status="pending")]
        view = R4._goal_view(engine, goal_id)
    durable = _durable_steps(db, sandbox, goal_id, task_id, steps, policy)
    return db, sandbox, goal_id, task_id, steps, policy, pending, view, durable


def test_r5_pending_approval_never_executes_the_step(tmp_path):
    """E1: while an approval is pending the step must not be executed, the task
    must not complete, and `APPROVAL_CALLS` further invocations must not change
    that (bounded series)."""
    db, sandbox, goal_id, task_id, steps, policy, pending, view, durable = \
        _pending_approval(tmp_path)
    views = _drive_steps(db, sandbox, goal_id, steps, policy, calls=APPROVAL_CALLS)
    after = _durable_steps(db, sandbox, goal_id, task_id, steps, policy)
    _record("E1_pending_approval_is_not_executed", pending=len(pending),
            first=durable, after=after, views=views)
    assert pending, "the scenario did not produce a PENDING approval; the check is void"
    assert not after["step_results"][0], (
        f"a step awaiting approval was executed: {after}")
    assert after["task_status"] != TaskStatus.COMPLETED.value, after
    assert [v["task_count"] for v in views] == [views[0]["task_count"]] * APPROVAL_CALLS, (
        f"repeated invocations while an approval is pending minted tasks: "
        f"{[v['task_count'] for v in views]}")


def test_r5_cancellation_is_terminal_and_stable_across_restarts(tmp_path):
    """E2: an explicit cancellation must be a durable terminal state that further
    invocations cannot resurrect or reinterpret."""
    steps = _steps_for("failure")
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:
        engine.goal_manager.cancel(goal_id, "agent21 explicit cancel")
    reads = [_durable_steps(db, sandbox, goal_id, task_id, steps) for _ in range(2)]
    try:
        views = _drive_steps(db, sandbox, goal_id, steps, calls=2)
        invocation_error = None
    except Exception as exc:  # recorded, never swallowed
        views, invocation_error = [], f"{type(exc).__name__}: {exc}"
    final = _durable_steps(db, sandbox, goal_id, task_id, steps)
    _record("E2_cancellation_terminal", reads=reads, views=views,
            invocation_error=invocation_error, final=final)
    assert reads[0]["goal_status"] == "cancelled", reads[0]
    assert reads[0] == reads[1], ("cancellation is not stable across a restart", reads)
    assert final["goal_status"] == "cancelled", (
        f"run_goal after an explicit cancellation moved the goal to "
        f"{final['goal_status']!r}: cancellation is not terminal")


def test_r5_cancelled_goal_leaves_no_live_pending_approval(tmp_path):
    """E3 (Fresh-12: 'cancellation leaves approval pending'): once the goal is
    cancelled, the pending approval must not remain a live, resolvable request -
    otherwise an operator can approve work whose goal no longer exists."""
    db, sandbox, goal_id, task_id, steps, policy, pending, view, durable = \
        _pending_approval(tmp_path)
    assert pending, "the scenario did not produce a PENDING approval; the check is void"
    with _reopen(db, sandbox, steps, policy) as engine:
        engine.goal_manager.cancel(goal_id, "agent21 cancel with approval pending")
        still = [r for r in engine.approval_store.list_requests(status="pending")]
        expired = engine.expire_stale_approvals()
        after_expire = [r for r in engine.approval_store.list_requests(status="pending")]
    final = _durable_steps(db, sandbox, goal_id, task_id, steps, policy)
    _record("E3_cancel_with_pending_approval", pending_before=len(pending),
            pending_after_cancel=len(still), expired_by_call=expired,
            pending_after_expiry_call=len(after_expire), final=final)
    assert not after_expire, (
        f"the goal is cancelled but {len(after_expire)} approval request(s) are still "
        f"PENDING and expire_stale_approvals() settled none of them "
        f"(returned {expired}): an operator can still approve work for a goal that "
        f"no longer exists")


def test_r5_production_bootstrap_bounds_the_lifetime_of_a_pending_approval(tmp_path):
    """E4 (Fresh-12: 'missing approval TTL in CLI bootstrap'): an engine built by
    the production composition root must give a PENDING approval a bounded
    lifetime. `approval_ttl_seconds is None` means `expire_stale_approvals()`
    returns [] unconditionally and `_approval_request_is_expired()` is always
    False, so a pending approval is a persisted non-terminal state that can never
    resolve by itself."""
    steps = [P._step(0, P.PRESENT)]
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps)
    with _reopen(db, sandbox, steps) as engine:
        ttl = engine.approval_ttl_seconds
        has_store = engine.approval_store is not None
        bootstrap_signature = "approval_ttl_seconds" in \
            inspect.signature(P.build_engine).parameters
        engine_signature = "approval_ttl_seconds" in \
            inspect.signature(type(engine).__init__).parameters
    _record("E4_bootstrap_approval_ttl", ttl=ttl, approval_store_wired=has_store,
            build_engine_exposes_ttl=bootstrap_signature,
            engine_constructor_exposes_ttl=engine_signature)
    assert has_store, "no approval store is wired, so approvals are not durable at all"
    assert ttl is not None, (
        f"arion.bootstrap.build_engine produced an engine with "
        f"approval_ttl_seconds={ttl!r}; build_engine does not even accept that "
        f"parameter (exposes_ttl={bootstrap_signature}) although the engine "
        f"constructor does (exposes_ttl={engine_signature}). With ttl=None, "
        f"expire_stale_approvals() returns [] and no PENDING approval ever "
        f"expires: a persisted non-terminal state with no bounded lifetime.")


def test_r5_approval_expiry_works_when_a_ttl_is_configured(tmp_path):
    """E5 (positive control for E4): the expiry mechanism itself is sound - with a
    TTL configured (here by explicit post-hoc assignment, which is NOT a
    production path and is labelled as such) a stale PENDING approval is settled.
    This isolates the E4 defect to the composition root's wiring."""
    steps = [P._step(0, P.PRESENT)]
    policy = _approval_policy()
    db, sandbox, goal_id, task_id = _scenario_steps(tmp_path, steps, policy=policy)
    with _reopen(db, sandbox, steps, policy) as engine:
        engine.run_goal(goal_id)
        before = [r for r in engine.approval_store.list_requests(status="pending")]
        engine.approval_ttl_seconds = 0.0  # test-only override, not a production path
        future = (datetime.now(timezone.utc) + timedelta(seconds=60)).isoformat()
        expired = engine.expire_stale_approvals(now=future)
        after = [r for r in engine.approval_store.list_requests(status="pending")]
    _record("E5_expiry_positive_control", pending_before=len(before),
            expired=expired, pending_after=len(after),
            note="ttl set post-hoc; production build_engine cannot set it")
    assert before, "the scenario did not produce a PENDING approval; the control is void"
    assert expired and not after, (
        f"with approval_ttl_seconds=0.0 and now={future}, expire_stale_approvals() "
        f"returned {expired} and {len(after)} request(s) are still pending: the "
        f"expiry mechanism itself does not work, so E4 is not only a wiring gap")


def test_r5_a_terminal_goal_closure_is_distinguishable_from_an_operator_denial(tmp_path):
    """E6 (negative control for E3; Fresh-12 F12-03/F12-04 at data level): after the
    goal is cancelled, an operator's `approve` must be REFUSED (the safety property),
    the row must not stay PENDING, and the closure must be attributed to the system
    in the DATA so it cannot be mistaken for a human denial.

    Fresh-12's F12-04 is that `approvals list` renders that system closure as a bare
    `denied`; rendering is their lane and is NOT RUN here. This check measures the
    persisted record only.
    """
    from arion.orchestration.authz import ApprovalOutcome

    db, sandbox, goal_id, task_id, steps, policy, pending, view, durable = \
        _pending_approval(tmp_path)
    assert pending, "the scenario did not produce a PENDING approval; the check is void"
    approval_id = pending[0].approval_id
    with _reopen(db, sandbox, steps, policy) as engine:
        engine.goal_manager.cancel(goal_id, "agent21 cancel with approval pending")
        try:
            engine.resolve_approval_request(approval_id, ApprovalOutcome.APPROVED,
                                            actor="user:agent21")
            refusal = None
        except Exception as exc:  # recorded, never swallowed
            refusal = f"{type(exc).__name__}: {exc}"
        row = engine.approval_store.get_request(approval_id)
        still_pending = [r.approval_id for r in
                         engine.approval_store.list_requests(status="pending")]
        sandbox_written = sorted(q.name for q in sandbox.iterdir())
    # `ApprovalRequest` at this pin attributes a decision to `decision_actor`
    # (arion/state/approvals.py:59); there is no `decided_by` field. Both are
    # recorded so the evidence names the field that actually exists.
    attribution = getattr(row, "decision_actor", None)
    _record("E6_terminal_closure_attribution", refusal=refusal,
            row_status=getattr(row, "status", None),
            decision_actor=attribution,
            decided_by_field_present=hasattr(row, "decided_by"),
            decided_at=getattr(row, "decided_at", None),
            row_fields=sorted(f.name for f in dataclasses.fields(row)),
            still_pending=still_pending, sandbox_contents=sandbox_written,
            goal_state=durable["goal_status"])
    assert refusal, (
        f"approving work whose goal was cancelled SUCCEEDED: the row is "
        f"{getattr(row, 'status', None)!r} decision_actor={attribution!r}")
    assert still_pending == [], (
        f"the refused resolution left {still_pending} PENDING: the queue entry can "
        f"never be closed deliberately")
    assert "system" in str(attribution or ""), (
        f"the closure is attributed to {attribution!r}, which does not distinguish a "
        f"system closure from a human denial in the persisted record")


# ==========================================================================
# GROUP F - harness false-green gates (report-only; Agent 29 owns the fixes)
# ==========================================================================


def _pinned(rel: str) -> Path:
    path = _pin_tree() / rel
    assert path.exists(), f"the pinned tree has no {rel} (looked in {path})"
    return path


def test_r5_symlink_containment_test_is_reachable_in_the_pinned_harness():
    """F1 (issue #78 §2 cross-cutting; Agent 21 D7): the shared `sandbox` fixture
    pre-creates the very symlink target the containment test then tries to
    create, so the test's own `symlink_to` raises FileExistsError - an OSError
    subclass - which its `except OSError` handler reports as 'symlinks not
    supported on this platform'. A path-containment SECURITY test therefore never
    executes and is counted as a skip.

    This is a static source check on the pinned tree: it fails while the two
    names collide and passes once Agent 29 gives the test a fresh target name.
    """
    conftest = _pinned("tests/conftest.py").read_text(encoding="utf-8")
    capabilities = _pinned("tests/test_capabilities.py").read_text(encoding="utf-8")
    fixture_names = set(re.findall(r'\(root\s*/\s*"([^"]+)"\)\.symlink_to', conftest))
    test_names = set(re.findall(r'sandbox\s*/\s*"([^"]+)"', capabilities))
    skips = re.findall(r'except OSError:\s*\n\s*pytest\.skip\("([^"]+)"\)', capabilities)
    collision = sorted(fixture_names & test_names)
    _record("F1_symlink_containment_reachable", fixture_targets=sorted(fixture_names),
            test_targets=sorted(test_names), collision=collision, skip_reasons=skips)
    assert not collision, (
        f"tests/conftest.py's `sandbox` fixture pre-creates {collision} and "
        f"tests/test_capabilities.py::test_escape_via_symlink_blocked creates the "
        f"same name, so its `symlink_to` raises FileExistsError (an OSError) and the "
        f"handler at tests/test_capabilities.py:53 reports {skips!r}. The containment "
        f"test never runs: the shared suite reports a skip that reads as 'platform "
        f"limitation' but is a fixture collision. Fix = a fresh target name plus a "
        f"positive control (Agent 29's lane).")


def test_r5_symlink_containment_positive_control_with_a_fresh_target_name(tmp_path):
    """F2 (positive control for F1, and the control issue #78 §2 asks for): with a
    FRESH target name - one no fixture pre-creates - the escaping symlink IS
    built and the sandbox MUST refuse to read through it. This separates 'the
    containment logic is broken' from 'the containment test never runs'."""
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.registry import CapabilityError

    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    (sandbox / P.PRESENT).write_text("agent21 payload", encoding="utf-8")
    outside = tmp_path / "agent21-outside.txt"
    outside.write_text("secret", encoding="utf-8")
    fresh = f"agent21-escape-{uuid.uuid4().hex[:8]}.txt"
    link = sandbox / fresh
    try:
        link.symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"symlinks genuinely unsupported here: {exc}")
    assert link.is_symlink(), "the positive control did not create a symlink"
    cap = FilesystemReadCapability(sandbox)
    with pytest.raises(CapabilityError):
        cap.execute("read", {"path": fresh})
    # and the in-sandbox read still works, so the refusal is about the escape
    assert cap.execute("read", {"path": P.PRESENT})["content"].startswith("agent21")
    _record("F2_symlink_positive_control", fresh_target=fresh,
            containment="REFUSED escaping symlink, allowed in-sandbox read")


def test_r5_issue18_gate_coverage_is_complete_when_the_strict_xfail_list_is_empty():
    """F3 (Fresh-02: 'empty UNFIXED_GATES makes strict-xfail coverage dormant'):
    an empty strict-xfail list is legitimate ONLY if every issue-18 finding is
    covered by an ordinary passing gate. Otherwise the dormancy hides findings."""
    source = _pinned("tests/test_issue18_audit_regressions.py").read_text(encoding="utf-8")

    def _findings(block: str) -> set[str]:
        return set(re.findall(r'"(F\d\d)"', block))

    fixed_block = source.split("FIXED_GATES = [", 1)[1].split("\n]", 1)[0]
    unfixed_block = source.split("UNFIXED_GATES = [", 1)[1].split("\n]", 1)[0]
    fixed, unfixed = _findings(fixed_block), _findings(unfixed_block)
    expected = {f"F{n:02d}" for n in range(1, 13)}
    _record("F3_issue18_gate_coverage", fixed=sorted(fixed), unfixed=sorted(unfixed),
            missing=sorted(expected - fixed - unfixed),
            strict_xfail_present="strict=True" in source,
            fail_closed_probe_wrapper="_run_probe" in source)
    assert not (expected - fixed - unfixed), (
        f"issue-18 findings not covered by any gate: {sorted(expected - fixed - unfixed)}")
    if not unfixed:
        assert expected <= fixed, (
            f"UNFIXED_GATES is empty (the strict-xfail gate is dormant) but "
            f"FIXED_GATES covers only {sorted(fixed)}; missing {sorted(expected - fixed)}")


def test_r5_child_import_attestation_is_wired_into_the_crash_probe():
    """F4 (Fresh-06 / F10): a crash-recovery probe whose child imported a FOREIGN
    tree must fail closed. At the frozen pin the attestation helper must exist in
    the audit script and a dedicated test file must exercise it."""
    script = _pinned("scripts/audit_issue18_repro.py").read_text(encoding="utf-8")
    attestation_test = _pin_tree() / "tests" / "test_f10_child_import_attestation.py"
    child_env = "_child_env" in script
    attest = "_attest_child_tree" in script
    calls = len(re.findall(r"_attest_child_tree\(", script))
    _record("F4_child_import_attestation", script_has_child_env=child_env,
            script_has_attestation_helper=attest, attestation_call_sites=calls,
            dedicated_test_file=attestation_test.exists(),
            dedicated_test_file_size=attestation_test.stat().st_size
            if attestation_test.exists() else None)
    assert child_env, "scripts/audit_issue18_repro.py does not pin the child's PYTHONPATH"
    assert attest and calls >= 1, (
        f"the crash probe has no child-import attestation (helper={attest}, "
        f"call sites={calls}): a child that imported another checkout would be "
        f"reported as `reproduced: false`")
    assert attestation_test.exists(), (
        "tests/test_f10_child_import_attestation.py is absent at the frozen pin")


def test_r5_agent21_probe_modules_are_inert_in_the_shared_suite():
    """F5 (self-audit): my own cross-tree probes must never be collected as
    passing tests by the repository's suite. Each must carry the
    AGENT21_EXPECT_ARION skipif guard, so an unguarded run reports skips, not
    greens."""
    probes = [
        "test_agent21_30_terminal_state_proposal.py",
        "test_agent21_61_candidate_terminality_checks.py",
        "test_agent21_78_candidate_terminality_checks.py",
    ]
    namespace = Path(os.environ.get("AGENT21_REPO_TESTS", "/home/user/Arion/tests"))
    assert namespace.is_dir(), (
        f"the Agent 21 namespace {namespace} is not a directory; set AGENT21_REPO_TESTS")
    report = {}
    for rel in probes:
        path = namespace / rel
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        report[rel] = {
            "exists": bool(text),
            "guarded": "AGENT21_EXPECT_ARION" in text and "pytestmark" in text,
            "test_functions": len(re.findall(r"^def test_", text, re.M)),
        }
    _record("F5_probe_modules_inert", report=report)
    for rel, info in report.items():
        assert info["exists"], f"{rel} is missing from the Agent 21 namespace {namespace}"
        assert info["guarded"], (
            f"{rel} is not guarded by the AGENT21_EXPECT_ARION skipif: the shared "
            f"suite would collect {info['test_functions']} cross-tree contract "
            f"checks and report their failures as a broken suite (or, worse, their "
            f"skips as passes)")
