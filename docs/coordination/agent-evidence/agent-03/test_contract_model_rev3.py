"""Agent 3 - pins for contract model revision 3 (Issue #61 addendum).

Run:  python -m pytest test_contract_model_rev3.py -q -o addopts=""
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import contract_model as rev2  # noqa: E402
import contract_model_rev3 as m  # noqa: E402

OK = dict(status="succeeded", attempts=1, result_present=True, execution_evidence=True,
          verification_passed=True, current_attempt=1, result_attempt=1, verification_attempt=1)


def F(**kw) -> m.StepFacts3:
    return m.StepFacts3(**{**OK, **kw})


def req(outcome: str, index: int = 0) -> m.StepFacts3:
    return m._nominal(outcome, index, True)


def opt(outcome: str, index: int = 100) -> m.StepFacts3:
    return m._nominal(outcome, index, False)


# --------------------------------------------------------------------------- #
# 0. the published revision 2 is untouched
# --------------------------------------------------------------------------- #

def test_rev2_model_is_byte_identical_to_the_published_artifact() -> None:
    digest = hashlib.sha256((HERE / "contract_model.py").read_bytes()).hexdigest()
    assert digest == "55acc7295a4949cc7047df42876843d90ac9d862217217eb04a892ad7b2b853a"


def test_vocabulary_is_unchanged() -> None:
    assert m.STEP_OUTCOMES == rev2.STEP_OUTCOMES and len(m.STEP_OUTCOMES) == 7
    assert m.ACHIEVEMENTS == rev2.ACHIEVEMENTS and len(m.ACHIEVEMENTS) == 5
    assert m.EPISODE_LABELS == rev2.EPISODE_LABELS and len(m.EPISODE_LABELS) == 4
    assert m.AUTHORIZATION_STATES == ("none", "denied", "awaiting_approval")


# --------------------------------------------------------------------------- #
# 1. attempt identity (Agent 10 N03, N04, P01, P02)
# --------------------------------------------------------------------------- #

def test_current_attempt_with_current_verdict_succeeds() -> None:
    assert m.step_outcome(F()) == "succeeded"


def test_n03_stale_verdict_is_not_success() -> None:
    f = F(attempts=2, current_attempt=2, result_attempt=2, verification_attempt=1)
    assert m.step_outcome(f) == "unverifiable"


def test_n04_stale_result_is_not_success() -> None:
    f = F(attempts=2, current_attempt=2, result_attempt=1, verification_attempt=2)
    assert m.step_outcome(f) == "unverifiable"


def test_p01_p02_the_two_timelines_are_no_longer_indistinguishable() -> None:
    stale = F(attempts=2, current_attempt=2, result_attempt=2, verification_attempt=1)
    fresh = F(attempts=2, current_attempt=2, result_attempt=2, verification_attempt=2,
              verification_passed=True)
    assert m.step_outcome(stale) != m.step_outcome(fresh)


def test_legacy_row_without_attempt_identity_is_never_success() -> None:
    f = F(current_attempt=None, result_attempt=None, verification_attempt=None)
    assert m.step_outcome(f) == "unverifiable"


def test_a_failed_verdict_from_an_older_attempt_is_not_a_failure() -> None:
    f = F(attempts=2, current_attempt=2, result_attempt=2, verification_attempt=1,
          verification_passed=False)
    assert m.step_outcome(f) == "unverifiable"


# --------------------------------------------------------------------------- #
# 2. malformed observations (Agent 10 N12, P06; Agent 22 I45-A22-3)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("code", [True, False, "200", "502", 200.0, None])
def test_present_non_integer_status_is_unverifiable(code: object) -> None:
    assert m.step_outcome(F(status_code=code, status_code_present=True)) == "unverifiable"


@pytest.mark.parametrize("code", [500, 404, 302, 199])
def test_integer_status_outside_2xx_fails_for_any_capability(code: int) -> None:
    assert m.step_outcome(F(status_code=code, status_code_present=True)) == "failed"


def test_ok_that_is_not_exactly_true_is_a_declared_failure() -> None:
    assert m.step_outcome(F(declared_ok="false")) == "failed"
    assert m.step_outcome(F(declared_ok="other")) == "failed"
    assert m.step_outcome(F(declared_ok="true")) == "succeeded"


def test_success_envelope_false_is_a_declared_failure() -> None:
    assert m.step_outcome(F(declared_success="false")) == "failed"
    assert m.step_outcome(F(declared_success="other")) == "failed"


def test_error_shaped_observation_fails() -> None:
    assert m.step_outcome(F(error_shaped=True)) == "failed"


def test_schema_keys_without_usable_keys_is_unverifiable() -> None:
    assert m.step_outcome(F(policy="schema_keys", policy_checks_something=False)) == "unverifiable"


def test_http_status_ok_requires_a_present_status() -> None:
    assert m.step_outcome(F(policy="http_status_ok")) == "unverifiable"
    assert m.step_outcome(F(policy="http_status_ok", status_code=200,
                            status_code_present=True)) == "succeeded"


def test_http_status_ok_bounds_must_be_2xx_integers() -> None:
    assert m.step_outcome(F(policy="http_status_ok", status_code=204, status_code_present=True,
                            policy_bounds_valid=False)) == "unverifiable"
    # a non-2xx status is FAILED whatever the policy says (Agent 1's C-4)
    assert m.step_outcome(F(policy="http_status_ok", status_code=500, status_code_present=True,
                            policy_bounds_valid=False)) == "failed"


def test_malformed_status_yields_no_negative_claim() -> None:
    steps = [F(status_code=True, status_code_present=True)]
    assert m.memory_decisions(steps) == {"positive": [], "negative": [], "permission": []}


# --------------------------------------------------------------------------- #
# 3. authorization state (Agent 10 N05, N15; Agent 15 R4-15-4/5)
# --------------------------------------------------------------------------- #

def test_awaiting_approval_step_is_not_run_and_explicit() -> None:
    f = opt("awaiting")
    assert m.step_outcome(f) == "not_run"
    v = m.task_verdict([req("succeeded"), f])
    assert v["awaiting_approval"] == [100] and v["provisional"] is True


def test_awaiting_approval_task_is_not_terminal() -> None:
    steps = [req("succeeded"), opt("awaiting")]
    t = m.task_terminal(steps)
    assert t["status"] == "awaiting_approval" and t["event"] is None
    assert m.episode_label(steps) is None
    assert m.memory_decisions(steps) == {"positive": [], "negative": [], "permission": []}
    g = m.goal_decision(steps, postcondition="satisfied")
    assert (g["next_action"], g["state"], g["blocker"]) == ("approval_pending", "blocked", "approval_pending")


def test_n15_optional_awaiting_approval_is_not_a_completed_task() -> None:
    steps = [req("succeeded"), opt("awaiting")]
    assert m.task_terminal(steps)["status"] != "completed"


def test_optional_denial_is_explicit_and_yields_a_permission_claim() -> None:
    steps = [req("succeeded"), opt("denied")]
    v = m.task_verdict(steps)
    t = m.task_terminal(steps)
    mem = m.memory_decisions(steps)
    assert v["outcomes"][100] == "denied" and v["optional_denied"] == [100]
    assert v["achieved"] is True and t["status"] == "completed"
    assert m.episode_label(steps) == "completed"
    assert mem["permission"] == ["cap100/act|res100"]
    assert mem["positive"] == ["cap0/act|res0"]
    assert m.subject_claims(steps)["cap100/act|res100"] == "denied"


def test_optional_denial_is_distinguishable_from_a_never_dispatched_optional_step() -> None:
    denied = m.task_verdict([req("succeeded"), opt("denied")])
    skipped = m.task_verdict([req("succeeded"), opt("skipped")])
    assert denied["optional_denied"] == [100] and skipped["optional_denied"] == []
    assert denied["outcomes"] != skipped["outcomes"]


def test_required_denial_blocks_and_labels_denied() -> None:
    steps = [req("denied")]
    t = m.task_terminal(steps)
    g = m.goal_decision(steps, postcondition="satisfied")
    assert t["status"] == "failed" and m.episode_label(steps) == "denied"
    assert g["blocker"] == "authorization_denied"


def test_a_pending_approval_cannot_rescue_refused_required_work() -> None:
    steps = [req("denied"), opt("awaiting")]
    t = m.task_terminal(steps)
    assert t["status"] == "failed" and t["detail"]["expire_approvals"] == [100]
    assert m.goal_decision(steps, postcondition="satisfied")["blocker"] == "authorization_denied"


# --------------------------------------------------------------------------- #
# 4. label precedence under an open fence (Agent 10 N09, N14)
# --------------------------------------------------------------------------- #

def test_n09_required_in_doubt_owns_the_label_over_a_required_denial() -> None:
    steps = [req("denied", 0), req("in_doubt", 1)]
    t = m.task_terminal(steps)
    assert t["status"] == "failed" and t["event"] == "task.failed"
    assert m.episode_label(steps) == "failed"
    g = m.goal_decision(steps, postcondition="satisfied")
    assert g["blocker"] == "recovery_required"
    mem = m.memory_decisions(steps)
    assert mem["permission"] == ["cap0/act|res0"] and mem["negative"] == []


def test_n14_required_failure_plus_optional_in_doubt_writes_no_positive_claim() -> None:
    steps = [req("failed", 0), opt("in_doubt")]
    t = m.task_terminal(steps)
    assert t["status"] == "failed" and m.episode_label(steps) == "failed"
    assert m.goal_decision(steps, postcondition="satisfied")["blocker"] == "recovery_required"
    mem = m.memory_decisions(steps)
    assert mem["positive"] == [] and mem["negative"] == ["cap0/act|res0"]


def test_achieved_plus_optional_in_doubt_is_fenced_not_completed() -> None:
    steps = [req("succeeded"), opt("in_doubt")]
    t = m.task_terminal(steps)
    assert t["status"] == "fenced" and t["event"] is None
    assert m.episode_label(steps) is None
    assert m.memory_decisions(steps) == {"positive": [], "negative": [], "permission": []}
    assert m.goal_decision(steps, postcondition="satisfied")["blocker"] == "recovery_required"


def test_an_in_doubt_subject_yields_no_claim_of_either_polarity() -> None:
    steps = [req("succeeded"), opt("in_doubt")]
    assert m.subject_claims(steps)["cap100/act|res100"] == "none"


# --------------------------------------------------------------------------- #
# 5. conflicting observations (Agent 10 N07, C5)
# --------------------------------------------------------------------------- #

def test_required_conflict_is_unverifiable_and_reported() -> None:
    steps = [req("conflict")]
    v = m.task_verdict(steps)
    assert v["outcomes"][0] == "unverifiable" and v["conflicts"] == [0]
    assert v["achievement"] == "unverified"
    assert m.memory_decisions(steps) == {"positive": [], "negative": [], "permission": []}


def test_n07_optional_conflict_is_visible_downstream() -> None:
    steps = [req("succeeded"), opt("conflict")]
    v = m.task_verdict(steps)
    assert v["conflicts"] == [100] and v["outcomes"][100] == "unverifiable"
    assert v["achieved"] is True
    mem = m.memory_decisions(steps)
    assert mem["positive"] == ["cap0/act|res0"]
    assert m.subject_claims(steps)["cap100/act|res100"] == "none"


# --------------------------------------------------------------------------- #
# 6. approval binding (F07b; Agent 10 N06, P04; Agent 19 F19-9)
# --------------------------------------------------------------------------- #

A = (("source", "filesystem:path", "a.txt"), ("dest", "filesystem:path", "A.txt"))
B = (("source", "filesystem:path", "a.txt"), ("dest", "filesystem:path", "B.txt"))


def _approval(approved, attempted, *, legacy=False, required=True):
    return m.StepFacts3(index=0, required=required, status="pending", approval_required=True,
                        approved_resource_roles=approved, attempted_resource_roles=attempted,
                        approval_legacy_primary_only=legacy)


def test_n06_approve_a_retarget_b_is_not_authorized() -> None:
    f = _approval(A, B)
    assert m.approval_valid(f) is False and m.awaiting_approval(f) is True
    assert m.step_outcome(f) == "not_run"


def test_positive_control_approve_a_execute_a() -> None:
    f = _approval(A, A)
    assert m.approval_valid(f) is True and m.awaiting_approval(f) is False


def test_role_order_is_part_of_the_binding() -> None:
    swapped = (("dest", "filesystem:path", "A.txt"), ("source", "filesystem:path", "a.txt"))
    assert m.approval_valid(_approval(A, swapped)) is False


def test_a_dropped_role_is_not_authorized() -> None:
    assert m.approval_valid(_approval(A, A[:1])) is False


def test_legacy_primary_only_authorizes_a_single_role_step_only() -> None:
    one = (("path", "filesystem:path", "A.txt"),)
    assert m.approval_valid(_approval(one, one, legacy=True)) is True
    assert m.approval_valid(_approval(one, (("path", "filesystem:path", "B.txt"),),
                                      legacy=True)) is False
    assert m.approval_valid(_approval(A[:1], A, legacy=True)) is False


def test_optionality_is_not_an_input_to_approval_binding() -> None:
    for required in (True, False):
        assert m.approval_valid(_approval(A, B, required=required)) is False
        assert m.approval_valid(_approval(A, A, required=required)) is True


def test_no_approval_record_means_a_fresh_approval() -> None:
    f = m.StepFacts3(status="pending", approval_required=True, attempted_resource_roles=A)
    assert m.approval_valid(f) is False and m.awaiting_approval(f) is True


def test_approval_is_not_required_when_the_policy_does_not_ask() -> None:
    f = m.StepFacts3(status="pending", approval_required=False, attempted_resource_roles=A)
    assert m.awaiting_approval(f) is False


# --------------------------------------------------------------------------- #
# 7. unchanged rules that must survive
# --------------------------------------------------------------------------- #

def test_label_may_only_take_away() -> None:
    assert m.step_outcome(m.StepFacts3(status="skipped", persisted_outcome="succeeded")) == "skipped"
    assert m.step_outcome(m.StepFacts3(status="failed", attempts=2, execution_evidence=True,
                                       persisted_outcome="succeeded")) == "failed"
    assert m.step_outcome(m.StepFacts3(status="succeeded", persisted_outcome="succeeded")) == "not_run"
    assert m.step_outcome(F(persisted_outcome="failed")) == "unverifiable"
    assert m.step_outcome(F(persisted_outcome="in_doubt")) == "in_doubt"


def test_unsettled_mutation_is_always_in_doubt_for_a_mutating_step() -> None:
    # Agent 1's C-8: no mutation is effect-free, so none is explicitly replay-safe
    assert m.step_outcome(F(last_mutation="attempted", mutating=True)) == "in_doubt"
    assert m.step_outcome(F(last_mutation="attempted", mutating=True,
                            explicitly_replay_safe=True)) == "in_doubt"
    assert m.step_outcome(F(last_mutation="succeeded", mutating=True)) == "succeeded"


def test_d9_survives_only_for_a_non_mutating_replay_safe_row() -> None:
    assert m.step_outcome(F(last_mutation="attempted", explicitly_replay_safe=True)) == "succeeded"
    assert m.step_outcome(F(last_mutation="attempted")) == "in_doubt"


def test_mutating_policy_must_be_author_declared() -> None:
    assert m.step_outcome(F(mutating=True, author_declared=False)) == "unverifiable"
    assert m.step_outcome(F(mutating=True, author_declared=True)) == "succeeded"


def test_historical_default_authority_is_not_authoritative() -> None:
    assert m.step_outcome(F(authority="historical_default")) == "unverifiable"


def test_no_required_work_is_never_achieved() -> None:
    steps = [opt("succeeded")]
    assert m.task_verdict(steps)["achievement"] == "not_achieved"
    assert m.task_terminal(steps)["status"] == "failed"


def test_optional_success_does_not_lift_not_achieved() -> None:
    steps = [req("failed"), opt("succeeded")]
    assert m.task_verdict(steps)["achievement"] == "not_achieved"


def test_goal_postcondition_default_is_unknown() -> None:
    g = m.goal_decision([req("succeeded")])
    assert g["next_action"] == "verify_postcondition" and g["state"] == "active"
    assert m.goal_decision([req("succeeded")], postcondition="satisfied")["state"] == "completed"
    assert m.goal_decision([req("succeeded")], postcondition="unsatisfied")["next_action"] == "replan"


def test_a_later_run_goal_never_starts_a_task() -> None:
    for steps in ([req("failed")], [req("succeeded")], [req("denied")], [req("in_doubt")]):
        assert m.goal_decision(steps, postcondition="satisfied")["new_task_on_repeat"] is False


def test_bounded_replan_budget() -> None:
    assert m.goal_decision([req("failed")], prior_unsuccessful=0)["next_action"] == "replan"
    assert m.goal_decision([req("failed")], prior_unsuccessful=1)["next_action"] == "blocked"


def test_active_view_is_revision_2s() -> None:
    history = [{"episode_id": "e1", "subject": "s", "created_at": "2026-01-01T00:00:00+00:00", "claim": "denied"},
               {"episode_id": "e2", "subject": "s", "created_at": "2026-02-01T00:00:00+00:00", "claim": "prefer"}]
    assert m.active_view(history)["s"]["effective"] == "prefer"


# --------------------------------------------------------------------------- #
# 8. the generated tables agree with the pins
# --------------------------------------------------------------------------- #

def test_every_step_shape_row_agrees() -> None:
    rows = m.step_rows()
    assert len(rows) == 39
    assert [r["shape"] for r in rows if not r["agrees"]] == []


def test_every_approval_row_agrees() -> None:
    rows = m.approval_rows()
    assert len(rows) == 9
    assert [r["case"] for r in rows if not r["agrees"]] == []


def test_decision_grid_size_and_new_optional_cases() -> None:
    rows = m.decision_rows()
    assert len(rows) == 14 * 10
    awaiting = [r for r in rows if r["optional"].startswith("O8")]
    assert all(r["task_status"] in ("awaiting_approval", "failed") for r in awaiting)
    conflict = [r for r in rows if r["optional"].startswith("O9")]
    assert all(r["conflicts"] == [100] for r in conflict)


def test_authorization_rows_cover_the_precedence_cases() -> None:
    rows = {r["case"]: r for r in m.authorization_rows()}
    assert len(rows) == 11
    assert rows["Z04 required denied + required in doubt"]["episode"] == "failed"
    assert rows["Z05 required succeeded + optional in doubt"]["task_status"] == "fenced"
    assert rows["Z09 required denied + optional awaiting"]["task_status"] == "failed"
    assert rows["Z10 required succeeded + required awaiting"]["task_status"] == "awaiting_approval"
    assert rows["Z11 no required work + optional awaiting"]["task_status"] == "failed"
