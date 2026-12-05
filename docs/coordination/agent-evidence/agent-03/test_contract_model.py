"""Agent 3 - pins for the implementation-independent contract model (Issue #45).

These tests exercise `contract_model.py` only. They do not import `arion`, so
they neither pass nor fail on any implementation; they pin the DECISIONS the
port must reproduce. Run:

    .venv/bin/python -m pytest docs/coordination/agent-evidence/agent-03/test_contract_model.py \
        -p no:cacheprovider -o addopts="" -q
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("contract_model", HERE / "contract_model.py")
m = importlib.util.module_from_spec(_spec)
sys.modules["contract_model"] = m
_spec.loader.exec_module(m)
StepFacts = m.StepFacts


def F(**kw) -> StepFacts:
    return StepFacts(**kw)


# R-REQ --------------------------------------------------------------------- #
@pytest.mark.parametrize("value", [None, 0, "false", "0", [], {}, 1])
def test_only_an_explicit_false_is_optional(value):
    assert m.is_required(F(required=value)) is True
assert m.is_required(F(required=False)) is False


# V-AUTH -------------------------------------------------------------------- #
OK = dict(status="succeeded", attempts=1, result_present=True,
          execution_evidence=True, verification_passed=True)


def test_success_needs_authoritative_verification():
    assert m.step_outcome(F(**OK)) == "succeeded"
    assert m.step_outcome(F(policy="totally_unknown", **OK)) == "unverifiable"
    assert m.step_outcome(F(authority="historical_default", **OK)) == "unverifiable"
    assert m.step_outcome(F(**{**OK, "verification_passed": None})) == "unverifiable"
    assert m.step_outcome(F(mutating=True, author_declared=False, **OK)) == "unverifiable"
    assert m.step_outcome(F(mutating=True, author_declared=True, **OK)) == "succeeded"
    assert m.step_outcome(F(mutating=False, author_declared=False, **OK)) == "succeeded"
    assert m.step_outcome(F(policy="schema_keys", policy_checks_something=False,
                            **OK)) == "unverifiable"


def test_success_needs_an_execution_record():
    """EXEC-1..3: status SUCCEEDED alone is not evidence (Agent 10 C2)."""
    assert m.step_outcome(F(status="succeeded")) == "not_run"
    assert m.step_outcome(F(status="succeeded", result_present=True)) == "unverifiable"
    assert m.step_outcome(F(status="succeeded", attempts=1, execution_evidence=True,
                            verification_passed=True)) == "unverifiable"
    assert m.step_outcome(F(status="succeeded", attempts=1, result_present=True,
                            verification_passed=True)) == "succeeded"
    assert m.step_outcome(F(status="succeeded", attempts=1, result_present=True,
                            execution_evidence=True, verification_passed=False)) == "failed"


@pytest.mark.parametrize("capability", ["http.get", "probe.tool"])
def test_declared_failure_and_error_shaped_observations_fail_closed(capability):
    assert m.step_outcome(F(declared_ok="false", **OK)) == "failed"
    assert m.step_outcome(F(declared_ok="other", **OK)) == "unverifiable"
    assert m.step_outcome(F(status_code=404, **OK)) == "failed"
    assert m.step_outcome(F(status_code=500, **OK)) == "failed"
    assert m.step_outcome(F(error_shaped=True, **OK)) == "failed"
    assert m.step_outcome(F(status_code=204, **OK)) == "succeeded"
    assert m.step_outcome(F(declared_ok="true", status_code=404, **OK)) == "failed"


def test_persisted_label_may_only_take_away():
    """V-AUTH-5: a label never elevates and never asserts a specific fact."""
    # elevation is ignored
    assert m.step_outcome(F(status="skipped", persisted_outcome="succeeded")) == "skipped"
    assert m.step_outcome(F(status="failed", attempts=2, execution_evidence=True,
                            persisted_outcome="succeeded")) == "failed"
    assert m.step_outcome(F(status="succeeded", persisted_outcome="succeeded")) == "not_run"
    # re-description is ignored
    assert m.step_outcome(F(status="failed", attempts=1, execution_evidence=True,
                            persisted_outcome="denied")) == "failed"
    # a label may lower a success, but only to "no claim" ...
    assert m.step_outcome(F(persisted_outcome="failed", **OK)) == "unverifiable"
    assert m.step_outcome(F(persisted_outcome="denied", **OK)) == "unverifiable"
    # ... or to the floor
    assert m.step_outcome(F(persisted_outcome="in_doubt", **OK)) == "in_doubt"
    assert m.step_outcome(F(status="running", attempts=1,
                            persisted_outcome="failed")) == "in_doubt"
    # an unknown label is not authority either
    assert m.step_outcome(F(persisted_outcome="bogus", **OK)) == "succeeded"
    assert m.label_conflict(F(persisted_outcome="bogus", **OK)) is True
    assert m.label_conflict(F(persisted_outcome="in_doubt", **OK)) is False
    assert m.label_conflict(F(**OK)) is False
    assert m.task_verdict([F(persisted_outcome="succeeded")])["label_conflicts"] == [0]


# DENY ---------------------------------------------------------------------- #
def test_denial_comes_only_from_an_event():
    assert m.step_outcome(F(status="failed", denial_event=True)) == "denied"
    # the model has no text input at all: wording cannot become a denial
    assert m.step_outcome(F(status="failed", attempts=1, execution_evidence=True)) == "failed"


# OBS ----------------------------------------------------------------------- #
def test_conflicting_observations_are_not_established():
    assert m.step_outcome(F(conflicting_observation=True, **OK)) == "unverifiable"
    steps = [F(conflicting_observation=True, **OK)]
    assert m.task_verdict(steps)["achievement"] == "unverified"
    assert m.memory_decisions(steps) == {"positive": [], "negative": [], "permission": []}
    assert m.subject_claims(steps) == {"probe.tool/run": "none"}


# S-OUT / IN-DOUBT ---------------------------------------------------------- #
def test_interrupted_and_unsettled_work_is_in_doubt():
    assert m.step_outcome(F(status="running", attempts=1)) == "in_doubt"
    assert m.step_outcome(F(status="running", attempts=1,
                            explicitly_replay_safe=True)) == "not_run"
    assert m.step_outcome(F(status="running")) == "not_run"          # never dispatched
    assert m.step_outcome(F(status="running", attempts=1,
                            last_mutation="succeeded")) == "in_doubt"  # row behind ledger
    assert m.step_outcome(F(status="failed", attempts=1, execution_evidence=True,
                            last_mutation="attempted")) == "in_doubt"
    assert m.step_outcome(F(status="failed", attempts=1, execution_evidence=True,
                            last_mutation="requires_recovery")) == "in_doubt"
    assert m.step_outcome(F(last_mutation="attempted", **OK)) == "in_doubt"
    # C-7: an explicitly replay-safe action cannot fence itself
    assert m.step_outcome(F(last_mutation="attempted", explicitly_replay_safe=True,
                            **OK)) == "succeeded"
    assert m.step_outcome(F(status="failed", attempts=1, execution_evidence=True,
                            last_mutation="attempted",
                            explicitly_replay_safe=True)) == "failed"
    assert m.step_outcome(F(status="failed", attempts=1, execution_evidence=True,
                            last_mutation="failed")) == "failed"
    assert m.step_outcome(F(status="failed", recovered="in_doubt")) == "in_doubt"


def test_nothing_ran_is_not_run():
    assert m.step_outcome(F(status="failed")) == "not_run"
    assert m.step_outcome(F(status="failed", attempts=1)) == "failed"
    assert m.step_outcome(F(status="pending")) == "not_run"
    assert m.step_outcome(F(status="skipped")) == "skipped"


# TASK ---------------------------------------------------------------------- #
def test_verdict_is_over_required_steps_only():
    steps = m.build_steps(["succeeded"], ["failed"])
    v = m.task_verdict(steps)
    assert v["achievement"] == "achieved" and v["optional_not_done"] == [100]
    assert m.task_terminal(steps)["status"] == "completed"
    assert m.task_verdict(m.build_steps([], ["succeeded"]))["achievement"] == "not_achieved"
    assert m.task_verdict(m.build_steps(["failed"], ["succeeded"]))["achievement"] == "not_achieved"
    assert m.task_verdict(m.build_steps(["succeeded", "failed"], []))["achievement"] == "partial"
    assert m.task_verdict(m.build_steps(["succeeded", "unverifiable"], []))["achievement"] == "unverified"
    assert m.task_verdict(m.build_steps(["failed", "unverifiable"], []))["achievement"] == "unverified"
    assert m.task_verdict(m.build_steps(["succeeded", "in_doubt"], []))["achievement"] == "in_doubt"


def test_optional_in_doubt_fences_the_task_and_blocks_the_goal():
    steps = m.build_steps(["succeeded"], ["in_doubt"])
    t = m.task_terminal(steps)
    assert t["detail"]["achievement"] == "achieved" and t["status"] == "fenced"
    assert t["event"] is None and m.episode_label(steps) is None
    assert m.memory_decisions(steps) == {"positive": [], "negative": [], "permission": []}
    g = m.goal_decision(steps)
    assert g["state"] == "blocked" and g["blocker"] == "recovery_required"


def test_required_in_doubt_fails_the_task_and_blocks_the_goal():
    steps = m.build_steps(["in_doubt"], [])
    t = m.task_terminal(steps)
    assert t["detail"]["achievement"] == "in_doubt" and t["status"] == "failed"
    assert m.episode_label(steps) == "failed"
    g = m.goal_decision(steps)
    assert g["state"] == "blocked" and g["blocker"] == "recovery_required"
    assert g["new_task_on_repeat"] is False


# GOAL ---------------------------------------------------------------------- #
def test_goal_terminal_states():
    assert m.goal_decision(m.build_steps(["succeeded"], []),
                           postcondition="satisfied")["next_action"] == "complete"
    skipped = m.goal_decision(m.build_steps(["skipped"], []))
    assert (skipped["state"], skipped["blocker"]) == ("blocked", "work_skipped")
    denied = m.goal_decision(m.build_steps(["denied"], []))
    assert (denied["state"], denied["blocker"]) == ("blocked", "authorization_denied")
    for outcome, blocker in (("failed", "required_work_failed"),
                            ("unverifiable", "required_work_unverified"),
                            ("not_run", "required_work_not_executed")):
        first = m.goal_decision(m.build_steps([outcome], []), prior_unsuccessful=0)
        assert first["next_action"] == "replan" and first["replan_allowed"] is True
        assert first["new_task_on_repeat"] is False          # C-11
        last = m.goal_decision(m.build_steps([outcome], []),
                               prior_unsuccessful=m.REQUIRED_WORK_BUDGET - 1)
        assert (last["state"], last["blocker"], last["replan_allowed"]) == (
            "blocked", blocker, False)
        assert m.goal_decision(m.build_steps([outcome], []),
                               prior_unsuccessful=7)["state"] == "blocked"


def test_goal_postcondition_gates_completion():
    """GOAL-9: a completed task is not a completed goal (Agent 10 C4)."""
    steps = m.build_steps(["succeeded"], [])
    unknown = m.goal_decision(steps)                      # the default is "unknown"
    assert unknown["next_action"] == "verify_postcondition"
    assert unknown["state"] == "active" and unknown["new_task_on_repeat"] is False
    unsatisfied = m.goal_decision(steps, postcondition="unsatisfied")
    assert (unsatisfied["next_action"], unsatisfied["state"]) == ("replan", "active")
    assert unsatisfied["replan_allowed"] is True
    blocked = m.goal_decision(steps, prior_unsuccessful=1, postcondition="unsatisfied")
    assert (blocked["state"], blocked["blocker"]) == ("blocked", "postcondition_unsatisfied")
    # the task itself is still completed and still produces an episode
    assert m.task_terminal(steps)["status"] == "completed"
    assert m.episode_label(steps) == "completed"


# MEM ----------------------------------------------------------------------- #
def test_memory_claims_need_execution_evidence():
    achieved = m.memory_decisions(m.build_steps(["succeeded"], ["failed"]))
    assert achieved["positive"] == ["cap0/act|res0"] and achieved["negative"] == ["cap100/act|res100"]
    assert achieved["permission"] == []
    partial = m.memory_decisions(m.build_steps(["succeeded", "failed"], []))
    assert partial["positive"] == [] and partial["negative"] == ["cap1/act|res1"]
    for outcome in ("skipped", "not_run", "unverifiable", "in_doubt"):
        assert m.memory_decisions(m.build_steps([outcome], [])) == {
            "positive": [], "negative": [], "permission": []}
    denied = m.memory_decisions(m.build_steps(["denied"], []))
    assert denied["permission"] == ["cap0/act|res0"] and denied["negative"] == []
    assert m.episode_label(m.build_steps(["denied"], [])) == "denied"
    assert m.subject_claims(m.build_steps(["succeeded", "failed"], [])) == {
        "cap0/act|res0": "none", "cap1/act|res1": "avoid"}


def _h(*rows):
    return [{"episode_id": eid, "subject": "s", "created_at": at, "claim": claim}
            for eid, at, claim in rows]


def test_later_success_supersedes_without_erasing():
    h = _h(("e1", "2026-01-01", "avoid"), ("e2", "2026-02-01", "prefer"))
    assert m.active_view(h)["s"]["effective"] == "prefer"
    assert len(h) == 2                                   # history is untouched
    assert m.active_view(list(reversed(h)))["s"]["effective"] == "prefer"
    tie = _h(("a", "2026-01-01", "avoid"), ("b", "2026-01-01", "prefer"))
    assert m.active_view(tie)["s"]["episode_id"] == "b"


def test_active_view_keeps_two_slots():
    denial = m.active_view(_h(("e1", "2026-01-01", "prefer"),
                              ("e2", "2026-02-01", "denied")))["s"]
    assert denial["effective"] == "denied" and denial["achievability"] == "prefer"
    cleared = m.active_view(_h(("e1", "2026-01-01", "denied"),
                               ("e2", "2026-02-01", "prefer")))["s"]
    assert cleared["effective"] == "prefer" and cleared["permission"] is None
    inconclusive = m.active_view(_h(("e1", "2026-01-01", "prefer"),
                                    ("e2", "2026-02-01", "none")))["s"]
    assert inconclusive["effective"] is None and inconclusive["achievability"] == "none"
    # a denial alone never becomes an achievability claim
    alone = m.active_view(_h(("e1", "2026-01-01", "denied")))["s"]
    assert alone["effective"] == "denied" and alone["achievability"] is None


def test_a_retrieval_window_is_not_sufficient_for_correction():
    """Why MEM-5 needs a durable per-subject latest index."""
    full = _h(("e0", "2026-01-01", "prefer"),
              *[("f%d" % i, "2026-02-0%d" % i, "avoid") for i in range(1, 6)],
              ("ok", "2026-03-01", "prefer"))
    assert m.active_view(full)["s"]["effective"] == "prefer"
    window = full[-5:-1]                                 # the newest row was evicted
    assert m.active_view(window)["s"]["effective"] == "avoid"   # wrong answer, by design


# Table --------------------------------------------------------------------- #
def test_decision_table_is_total_and_consistent():
    rows = m.decision_rows()
    assert len(rows) == len(m.REQUIRED_CASES) * len(m.OPTIONAL_CASES) == 112
    for r in rows:
        assert r["achievement"] in m.ACHIEVEMENTS
        assert all(o in m.STEP_OUTCOMES for o in r["outcomes"].values())
        assert (r["task_status"] == "completed") == (
            r["achievement"] == "achieved" and not any(
                o == "in_doubt" for o in r["outcomes"].values()))
        assert (r["goal_action"] == "complete") == (r["task_status"] == "completed")
        assert (r["episode"] is None) == (r["task_status"] == "fenced")
        if r["positive"]:
            assert r["achievement"] == "achieved"
        if r["goal_state"] == "blocked":
            assert r["blocker"] and r["task_status"] != "completed"
        if r["task_status"] == "completed":
            assert r["event"] == "task.completed" and r["episode"] in ("completed", "recovered")


def test_generated_tables_are_stable():
    assert len(m.step_rows()) == 11
    assert len(m.bounded_rows()) == 12
    assert len(m.postcondition_rows()) == 6
    assert len(m.correction_rows()) == 9
    assert {r["shape"]: r["outcome"] for r in m.step_rows()} == {
        "succeeded": "succeeded", "failed": "failed", "skipped": "skipped",
        "not_run": "not_run", "denied": "denied", "unverifiable": "unverifiable",
        "in_doubt": "in_doubt", "running_undeclared": "in_doubt",
        "running_declared": "not_run", "running_undispatched": "not_run",
        "conflict": "unverifiable"}
