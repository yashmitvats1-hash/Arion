"""Unit tests for the reference predicates in outcome_contract.py.

    python -m pytest docs/research/agent3-round2-evidence/test_outcome_contract.py

These tests need no engine: they pin the contract itself. The engine-level
regression gate is tests/test_round2_outcome_truth.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import outcome_contract as oc  # noqa: E402


def step(i=0, *, cap="filesystem.read", act="read", res="notes.txt", status="succeeded",
         policy="schema_keys", attempts=1, digest="d1", note="", result=None):
    return {"i": i, "cap": cap, "act": act, "res": res, "status": status, "attempts": attempts,
            "policy": policy, "result_digest": digest, "note": note, "result": result or {}}


def ev(kinds=(), *, denials=(), ledger=None):
    return {"per_step": {"step_0": list(kinds)},
            "mutation_ledger": ledger or {"attempted": 0, "succeeded": 0, "failed": 0, "in_doubt": 0},
            "denials": list(denials), "authz": []}


# ------------------------------------------------------------- step outcomes --
def test_seven_outcomes_are_distinct():
    assert len(set(oc.STEP_OUTCOMES)) == 7


def test_pending_is_not_run():
    assert oc.step_outcome(step(status="pending", attempts=0, digest=None), ev()) == oc.NOT_RUN


def test_skipped_is_skipped():
    assert oc.step_outcome(step(status="skipped", attempts=0, digest=None,
                                note="no safe alternative"), ev()) == oc.SKIPPED


def test_policy_denial_is_denied_not_failed():
    s = step(status="failed", note="resource outside boundary", digest=None)
    assert oc.step_outcome(s, ev(["permission.denied"])) == oc.DENIED
    assert oc.step_outcome(s, ev()) == oc.FAILED


def test_approval_denial_is_denied():
    s = step(cap="filesystem.append", act="append", res="journal.txt", status="failed",
             policy="append_verified", note="approval denied", digest=None)
    assert oc.step_outcome(s, ev(["approval.denied"])) == oc.DENIED


def test_success_without_a_policy_is_unverifiable():
    assert oc.step_outcome(step(policy=None), ev(["verification.passed"])) == oc.UNVERIFIABLE


def test_success_with_an_unknown_policy_is_unverifiable():
    assert oc.step_outcome(step(policy="trust_me"), ev()) == oc.UNVERIFIABLE


def test_http_error_status_is_failed_whatever_the_shape_says():
    s = step(cap="http.get", act="get", res="https://x/y", policy="schema_keys",
             result={"status": 500, "body": "{}"})
    assert oc.step_outcome(s, ev(["verification.passed"])) == oc.FAILED
    assert oc.step_outcome(step(cap="http.get", act="get", res="https://x/y",
                                result={"status": 204, "body": ""}), ev()) == oc.SUCCEEDED


def test_mutation_validated_only_by_self_report_is_unverifiable():
    s = step(cap="filesystem.append", act="append", res="journal.txt", policy="append_verified")
    assert oc.step_outcome(s, ev(["mutation.attempted", "mutation.succeeded"])) == oc.UNVERIFIABLE
    assert oc.step_outcome(s, ev(["mutation.attempted", "mutation.succeeded"]),
                           independent_evidence=True) == oc.SUCCEEDED
    assert oc.step_outcome(s, ev(["mutation.attempted", "mutation.succeeded"]),
                           trusted_self_report=frozenset({"append_verified"})) == oc.SUCCEEDED


def test_unsettled_mutation_attempt_is_in_doubt():
    s = step(cap="filesystem.append", act="append", res="journal.txt", policy="append_verified")
    assert oc.step_outcome(s, ev(["mutation.attempted"])) == oc.IN_DOUBT
    # main's duplicate: one attempt settled, a second attempt never settled
    assert oc.step_outcome(s, ev(["mutation.attempted", "mutation.succeeded", "mutation.attempted"])) == oc.IN_DOUBT
    # 851b's refusal: the engine failed the step, the attempt is still unsettled
    s2 = step(cap="filesystem.append", act="append", res="journal.txt", status="failed",
              policy="append_verified", note="in-doubt non-retry-safe mutation", digest=None)
    assert oc.step_outcome(s2, ev(["mutation.attempted"])) == oc.IN_DOUBT


# --------------------------------------------------------- task achievement --
def test_all_required_skipped_is_not_achieved():
    steps = [step(status="skipped", attempts=0, digest=None, note="memory guidance")]
    assert oc.task_achievement(steps, ev()) == oc.NOT_ACHIEVED
    assert oc.goal_completed(steps, ev()) is False


def test_some_required_skipped_is_partial():
    steps = [step(0, res="secret.txt", status="skipped", attempts=0, digest=None),
             step(1, res="notes.txt")]
    assert oc.task_achievement(steps, ev()) == oc.PARTIAL
    assert oc.goal_completed(steps, ev()) is False


def test_optional_step_skipped_with_required_work_done_is_achieved():
    steps = [step(0, res="secret.txt", status="skipped", attempts=0, digest=None),
             step(1, res="notes.txt")]
    assert oc.task_achievement(steps, ev(), required={0: False, 1: True}) == oc.ACHIEVED


def test_unverifiable_required_step_is_unverified():
    assert oc.task_achievement([step(policy=None)], ev()) == oc.UNVERIFIED


def test_in_doubt_required_step_makes_the_task_in_doubt():
    s = step(cap="filesystem.append", act="append", res="journal.txt", policy="append_verified")
    assert oc.task_achievement([s], ev(["mutation.attempted"])) == oc.TASK_IN_DOUBT


def test_empty_plan_is_not_achieved():
    assert oc.task_achievement([], ev()) == oc.NOT_ACHIEVED


def test_all_required_succeeded_is_achieved():
    assert oc.goal_completed([step()], ev(["verification.passed"])) is True


# ------------------------------------------------------------- promotion ----
def test_skipped_work_promotes_nothing():
    v = oc.promote("t", [step(status="skipped", attempts=0, digest=None)], ev())
    assert v["knowledge"] == [] and v["positive"] == [] and v["nothing_learned"]


def test_denied_work_promotes_only_a_permission_belief_with_the_decision():
    s = step(res="secret.txt", status="failed", note="outside boundary", digest=None)
    v = oc.promote("t", [s], ev(["permission.denied"],
                                denials=[{"kind": "permission.denied", "step": "step_0",
                                          "reason": "outside boundary"}]))
    assert [k["kind"] for k in v["knowledge"]] == ["permission"]
    assert v["permission"][0]["provenance"]["decision"] == "permission.denied"
    assert v["positive"] == []


def test_execution_failure_never_promotes_a_permission_belief():
    s = step(status="failed", note="not a file: 'notes.txt'", digest=None)
    v = oc.promote("t", [s], ev())
    assert [k["kind"] for k in v["knowledge"]] == ["execution"]
    assert v["execution"][0]["decay"] is True
    assert v["permission"] == []


def test_partial_task_promotes_step_level_only():
    steps = [step(0, res="secret.txt", status="skipped", attempts=0, digest=None),
             step(1, res="notes.txt")]
    v = oc.promote("t", steps, ev())
    assert v["goal_level_positive"] == []
    assert [k["scope"] for k in v["positive"]] == ["step"]
    assert v["positive"][0]["key"] == ("filesystem.read", "read", "notes.txt")


def test_achieved_task_promotes_a_goal_level_positive():
    v = oc.promote("t", [step()], ev(["verification.passed"]))
    assert len(v["goal_level_positive"]) == 1
    assert v["goal_completed"] is True


def test_in_doubt_promotes_nothing():
    s = step(cap="filesystem.append", act="append", res="journal.txt", policy="append_verified")
    v = oc.promote("t", [s], ev(["mutation.attempted"]))
    assert v["knowledge"] == [] and v["achievement"] == oc.TASK_IN_DOUBT


def test_unverifiable_promotes_nothing():
    v = oc.promote("t", [step(policy=None)], ev())
    assert v["knowledge"] == [] and v["achievement"] == oc.UNVERIFIED


# ------------------------------------------------------------- calibration --
def test_confidence_is_a_function_of_evidence():
    assert oc.calibrate("achievement") == 0.65
    assert oc.calibrate("achievement", corroborations=3) == 0.85
    assert oc.calibrate("achievement", unstable=True) == 0.45
    assert oc.calibrate("achievement", contradicted=True) == 0.3
    assert oc.calibrate("permission") > oc.calibrate("execution")


def test_unstable_observations_cap_the_promoted_confidence():
    v = oc.promote("t", [step()], ev(["verification.passed"]),
                   unstable=frozenset({("filesystem.read", "read", "notes.txt")}))
    assert v["goal_level_positive"][0]["confidence"] == 0.45


def test_contradiction_supersedes_the_weaker_item():
    old = [{"key": ("filesystem.read", "read", "secret.txt"), "polarity": 1,
            "statement": "achievable", "confidence": 0.675}]
    new = [{"key": ("filesystem.read", "read", "secret.txt"), "polarity": -1,
            "statement": "not permitted", "confidence": 0.75}]
    d = oc.reconcile(old, new)
    assert len(d) == 1 and d[0]["superseded"] == "achievable" and d[0]["kept"] == "not permitted"


def test_execution_observations_do_not_contradict_achievement():
    old = [{"key": ("filesystem.read", "read", "notes.txt"), "polarity": 1,
            "statement": "achievable", "confidence": 0.65}]
    new = [{"key": ("filesystem.read", "read", "notes.txt", "execution"), "polarity": 0,
            "statement": "failed (execution)", "confidence": 0.5}]
    assert oc.reconcile(old, new) == []
