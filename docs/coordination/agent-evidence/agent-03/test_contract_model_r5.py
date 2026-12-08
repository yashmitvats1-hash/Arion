"""Pins for the Round 5 minimal contract model (Agent 3, Issue #78).

Each test pins one decision of `contract_model_r5.py`. The tests import the
model by path so they run from any directory and never import `arion`.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("contract_model_r5", HERE / "contract_model_r5.py")
m = importlib.util.module_from_spec(_spec)
sys.modules["contract_model_r5"] = m
_spec.loader.exec_module(m)

ABSENT = m.ABSENT


# --------------------------------------------------------------- REQ
@pytest.mark.parametrize("decl,required", [
    ({}, True),
    ({"required": True}, True),
    ({"required": False}, False),
    ({"optional": True}, False),
    ({"optional": False}, True),
    ({"required": False, "optional": True}, False),
    ({"required": True, "optional": False}, True),
])
def test_valid_declarations_normalize(decl, required):
    assert m.normalize_declaration(**decl) == (required, None)
    for boundary in ("authoring", "read"):
        got = m.declaration_at(boundary, **decl)
        assert got["accepted"] is True and got["required"] is required and got["invalid"] is None


@pytest.mark.parametrize("decl,reason", [
    ({"required": True, "optional": True}, "conflicting_declaration"),
    ({"required": False, "optional": False}, "conflicting_declaration"),
    ({"required": "true"}, "required_not_bool"),
    ({"required": "false"}, "required_not_bool"),
    ({"required": 1}, "required_not_bool"),
    ({"required": 0}, "required_not_bool"),
    ({"required": None}, "required_not_bool"),
    ({"optional": "false"}, "optional_not_bool"),
    ({"optional": 1}, "optional_not_bool"),
    ({"optional": None}, "optional_not_bool"),
])
def test_invalid_declarations_are_required_and_flagged(decl, reason):
    assert m.normalize_declaration(**decl) == (True, reason)


def test_authoring_rejects_and_reading_never_raises():
    for decl in ({"required": "true"}, {"optional": "false"}, {"required": True, "optional": True}):
        assert m.declaration_at("authoring", **decl)["accepted"] is False
        got = m.declaration_at("read", **decl)
        assert got["accepted"] is True and got["required"] is True and got["invalid"]


def test_unknown_boundary_is_an_error():
    with pytest.raises(ValueError):
        m.declaration_at("storage", required=True)


def test_only_an_optional_step_is_persisted():
    assert m.persisted_keys(True) == {}
    assert m.persisted_keys(False) == {"required": False}


def test_optional_false_string_never_demotes_a_step():
    # The pin's semantic inversion: optional="false" read as optional.
    assert m.normalize_declaration(optional="false")[0] is True
    assert m.normalize_declaration(required="false")[0] is True


# --------------------------------------------------------------- EXEC
def test_replay_predicate_requires_three_explicit_permissive_declarations():
    assert m.replay_safe(retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
                         idempotent=True, side_effects_declared=True, side_effects="read_only") is True
    assert m.replay_safe(retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
                         idempotent=True, side_effects_declared=True, side_effects="none") is True


@pytest.mark.parametrize("spec", [
    dict(retry_safe_declared=False, retry_safe=True, idempotent_declared=False, idempotent=True,
         side_effects_declared=False, side_effects="read_only"),
    dict(retry_safe_declared=False, retry_safe=True, idempotent_declared=False, idempotent=True,
         side_effects_declared=True, side_effects="mutating"),
    dict(retry_safe_declared=True, retry_safe=True, idempotent_declared=True, idempotent=True,
         side_effects_declared=True, side_effects="mutating"),
    dict(retry_safe_declared=True, retry_safe=False, idempotent_declared=True, idempotent=False,
         side_effects_declared=True, side_effects="mutating"),
    dict(retry_safe_declared=True, retry_safe=True, idempotent_declared=True, idempotent=False,
         side_effects_declared=True, side_effects="read_only"),
    dict(retry_safe_declared=True, retry_safe=False, idempotent_declared=True, idempotent=True,
         side_effects_declared=True, side_effects="read_only"),
])
def test_replay_predicate_refuses_everything_else(spec):
    assert m.replay_safe(**spec) is False


def test_truthy_non_bool_declarations_are_not_replay_safe():
    # bool("false") is True; the predicate compares identity, not truth.
    assert m.replay_safe(retry_safe_declared=True, retry_safe="false", idempotent_declared=True,
                         idempotent=True, side_effects_declared=True, side_effects="read_only") is False
    assert m.replay_safe(retry_safe_declared=True, retry_safe=1, idempotent_declared=True,
                         idempotent=True, side_effects_declared=True, side_effects="read_only") is False


def test_in_step_retry_uses_the_same_predicate():
    assert m.in_step_retry(attempts=1, max_attempts=2, replay_safe=True) is True
    assert m.in_step_retry(attempts=2, max_attempts=2, replay_safe=True) is False
    assert m.in_step_retry(attempts=1, max_attempts=2, replay_safe=False) is False


def test_omitted_declaration_is_never_retried_in_step():
    # Fresh-11 R-03 on the pin: an omitted retry_safe is retried mid-run.
    spec = dict(retry_safe_declared=False, retry_safe=True, idempotent_declared=False,
                idempotent=True, side_effects_declared=True, side_effects="mutating")
    assert m.in_step_retry(attempts=1, max_attempts=2, replay_safe=m.replay_safe(**spec)) is False


# --------------------------------------------------------------- DENY
def test_only_principal_decisions_are_denials():
    assert m.is_denial("operator_denied") is True
    assert m.is_denial("policy_denied") is True
    for reason in ("terminal_goal", "terminal_task", "superseded_plan", "missing_task", "expired"):
        assert m.is_denial(reason) is False
    assert m.is_denial("operator_approved") is False


@pytest.mark.parametrize("reason", ["terminal_goal", "terminal_task", "superseded_plan", "missing_task"])
def test_system_closure_cancels_and_never_denies(reason):
    c = m.close_approval(reason)
    assert c["row"] == "cancelled"
    assert c["step"] == "not_run"
    assert c["task"] == "failed"
    assert c["episode_denial"] is False and c["permission_claim"] is False
    assert "approval.denied" not in c["events"] and "goal.approval.denied" not in c["events"]
    assert c["events"][0] == "approval.cancelled"


def test_expiry_is_not_a_denial():
    c = m.close_approval("expired")
    assert c["row"] == "expired" and c["step"] == "not_run" and c["episode_denial"] is False


def test_operator_denial_is_a_denial_with_a_permission_claim():
    c = m.close_approval("operator_denied")
    assert c["row"] == "denied" and c["step"] == "denied"
    assert c["episode_denial"] is True and c["permission_claim"] is True
    assert c["events"] == ["approval.denied", "goal.approval.denied"]


def test_unknown_closure_reason_is_an_error():
    with pytest.raises(ValueError):
        m.close_approval("revoked")


# --------------------------------------------------------------- TASK
def _v(*steps):
    return m.task_verdict([{"required": r, "state": s} for r, s in steps])


def test_optional_steps_never_change_the_verdict():
    for state in ("succeeded", "failed", "denied", "skipped", "not_run", "unverifiable"):
        assert _v((True, "succeeded"), (False, state))["status"] == "completed"
    assert _v((True, "succeeded"), (False, "succeeded"))["reason"] == "achieved"
    assert _v((True, "succeeded"), (False, "denied"))["blockers"] == []


def test_required_non_success_is_terminal_failed():
    for state in ("failed", "denied", "skipped", "not_run", "unverifiable"):
        v = _v((True, state))
        assert v["status"] == "failed" and v["reason"] == f"required_{state}"
    assert _v((True, "failed"), (False, "succeeded"))["status"] == "failed"


def test_achievement_follows_task_4():
    assert _v((True, "succeeded"))["achievement"] == "achieved"
    assert _v((True, "failed"))["achievement"] == "not_achieved"
    assert _v((True, "denied"))["achievement"] == "not_achieved"
    assert _v((True, "skipped"))["achievement"] == "not_achieved"
    assert _v((True, "not_run"))["achievement"] == "not_achieved"
    assert _v((True, "unverifiable"))["achievement"] == "unverified"
    assert _v((True, "in_doubt"))["achievement"] == "in_doubt"
    assert _v((True, "succeeded"), (True, "failed"))["achievement"] == "partial"
    assert _v((True, "succeeded"), (True, "skipped"))["achievement"] == "partial"
    assert _v((True, "succeeded"), (True, "unverifiable"))["achievement"] == "unverified"
    assert _v((True, "failed"), (True, "unverifiable"))["achievement"] == "unverified"
    assert _v((True, "succeeded"), (True, "in_doubt"))["achievement"] == "in_doubt"
    assert _v((True, "succeeded"), (False, "unverifiable"))["achievement"] == "achieved"


def test_episode_is_denied_only_when_a_required_denial_is_one_reason():
    assert _v((True, "denied"))["episode"] == "denied"
    assert _v((True, "failed"))["episode"] == "failed"
    assert _v((True, "in_doubt"))["episode"] == "failed"
    assert _v((True, "denied"), (False, "awaiting"))["episode"] == "denied"
    assert _v((True, "failed"), (True, "denied"))["episode"] == "denied"
    assert _v((True, "in_doubt"), (True, "denied"))["episode"] == "failed"   # N09
    assert _v((True, "succeeded"), (False, "denied"))["episode"] == "completed"


def test_blockers_are_ordered_and_complete():
    assert _v((True, "denied"))["blockers"] == ["authorization_denied"]
    assert _v((True, "skipped"))["blockers"] == ["work_skipped"]
    assert _v((True, "in_doubt"))["blockers"] == ["recovery_required"]
    assert _v((True, "failed"), (False, "in_doubt"))["blockers"] == ["recovery_required"]
    assert _v((True, "skipped"), (True, "denied"))["blockers"] == ["authorization_denied", "work_skipped"]
    assert _v((True, "in_doubt"), (True, "denied"))["blockers"] == ["recovery_required", "authorization_denied"]
    assert _v((True, "failed"), (True, "unverifiable"))["blockers"] == []
    assert _v((True, "failed"))["replan"] == ["required_work_failed"]
    assert _v((True, "not_run"))["replan"] == ["required_work_not_executed"]
    assert _v((True, "unverifiable"))["replan"] == ["required_work_unverified"]
    assert _v((True, "failed"), (True, "unverifiable"))["replan"] == ["required_work_failed",
                                                                     "required_work_unverified"]


def test_required_in_doubt_precedes_everything():
    v = _v((True, "in_doubt"), (False, "awaiting"))
    assert v["status"] == "failed" and v["reason"] == "required_in_doubt"
    assert v["blockers"] == ["recovery_required"] and v["episode"] == "failed"
    assert v["cancel_approvals"] == [1]


def test_awaiting_is_non_terminal_and_writes_no_episode():
    for steps in (((True, "succeeded"), (False, "awaiting")), ((True, "awaiting"),)):
        v = _v(*steps)
        assert v["status"] == "awaiting_approval" and v["episode"] is None
        assert v["blockers"] == ["approval_pending"] and v["achievement"] == "unverified"
        assert v["cancel_approvals"] == []


def test_terminal_failure_cancels_pending_requests():
    assert _v((True, "denied"), (False, "awaiting"))["cancel_approvals"] == [1]
    assert _v((False, "succeeded"), (False, "awaiting"))["cancel_approvals"] == [1]
    assert _v((True, "succeeded"), (False, "awaiting"))["cancel_approvals"] == []
    assert _v((True, "failed"))["cancel_approvals"] == []


def test_optional_in_doubt_fences_without_changing_achievement():
    v = _v((True, "succeeded"), (False, "in_doubt"))
    assert v["status"] == "fenced" and v["achievement"] == "achieved"
    assert v["episode"] is None and v["blockers"] == ["recovery_required"]


def test_no_required_work_is_never_achieved_and_keeps_its_steps():
    for steps in (((False, "succeeded"), (False, "succeeded")), ((False, "succeeded"), (False, "awaiting"))):
        v = _v(*steps)
        assert v["status"] == "failed" and v["reason"] == "no_required_work"
        assert v["steps_preserved"] is True and v["replan"] == ["no_required_work"]
    assert _v()["reason"] == "no_steps" and _v()["replan"] == ["no_plan"]


def test_open_recovery_outranks_the_no_required_work_replan():
    # Report row R12/O6: no required step + an optional step in doubt.
    v = _v((False, "succeeded"), (False, "in_doubt"))
    assert v["status"] == "failed" and v["reason"] == "no_required_work"
    assert v["blockers"] == ["recovery_required"]
    assert m.goal_after(v, call="first", budget_used=1) == {
        "status": "blocked", "blocker": "recovery_required", "next_action": "blocked",
        "new_task": False}


def test_unknown_state_is_an_error():
    with pytest.raises(ValueError):
        _v((True, "maybe"))


# --------------------------------------------------------------- GOAL
def test_later_call_never_starts_a_task():
    for _, steps in m.TASK_SCENARIOS:
        v = m.task_verdict(steps)
        assert m.goal_after(v, call="later", budget_used=2)["new_task"] is False
        assert m.goal_after(v, call="later", budget_used=1)["new_task"] is False


def test_bounded_replan_is_in_call_only():
    v = _v((True, "failed"))
    assert m.goal_after(v, call="first", budget_used=1) == {
        "status": "active", "blocker": None, "next_action": "replan", "new_task": True}
    assert m.goal_after(v, call="first", budget_used=2) == {
        "status": "blocked", "blocker": "required_work_failed", "next_action": "blocked",
        "new_task": False}
    assert m.goal_after(v, call="later", budget_used=2)["status"] == "blocked"


def test_durable_blocker_per_replannable_outcome():
    assert m.goal_after(_v((True, "unverifiable")), budget_used=2)["blocker"] == "required_work_unverified"
    assert m.goal_after(_v((True, "not_run")), budget_used=2)["blocker"] == "required_work_not_executed"
    assert m.goal_after(_v((True, "failed"), (True, "unverifiable")), budget_used=2)["blocker"] == "required_work_failed"


def test_denial_skip_and_doubt_block_immediately():
    assert m.goal_after(_v((True, "denied")))["blocker"] == "authorization_denied"
    assert m.goal_after(_v((True, "skipped")))["blocker"] == "work_skipped"
    assert m.goal_after(_v((True, "in_doubt")))["blocker"] == "recovery_required"
    for state in ("denied", "skipped", "in_doubt"):
        g = m.goal_after(_v((True, state)), call="first", budget_used=1)
        assert g["status"] == "blocked" and g["new_task"] is False


def test_awaiting_and_fenced_block():
    assert m.goal_after(_v((True, "awaiting"))) == {
        "status": "blocked", "blocker": "approval_pending", "next_action": "resume_awaiting",
        "new_task": False}
    assert m.goal_after(_v((True, "succeeded"), (False, "in_doubt"))) == {
        "status": "blocked", "blocker": "recovery_required", "next_action": "resolve_recovery",
        "new_task": False}


def test_goal_completion_needs_the_postcondition():
    v = _v((True, "succeeded"))
    assert m.goal_after(v, postcondition="satisfied") == {
        "status": "completed", "blocker": None, "next_action": "complete", "new_task": False}
    assert m.goal_after(v, postcondition="unknown") == {
        "status": "active", "blocker": None, "next_action": "verify_postcondition", "new_task": False}
    assert m.goal_after(v, postcondition="unknown", p5="completed")["status"] == "completed"
    assert m.goal_after(v, postcondition="unsatisfied", budget_used=1)["next_action"] == "replan"
    assert m.goal_after(v, postcondition="unsatisfied", budget_used=2) == {
        "status": "blocked", "blocker": "postcondition_unsatisfied", "next_action": "blocked",
        "new_task": False}


def test_no_required_work_is_a_bounded_replan_then_blocked():
    v = _v((False, "succeeded"))
    assert m.goal_after(v, call="first", budget_used=1) == {
        "status": "active", "blocker": None, "next_action": "replan", "new_task": True}
    assert m.goal_after(v, call="first", budget_used=2)["blocker"] == "no_required_work"
    assert m.goal_after(_v(), call="first", budget_used=2)["blocker"] == "no_plan"


def test_the_contract_never_uses_a_failed_goal_state():
    for _, steps in m.TASK_SCENARIOS:
        for call, budget in (("first", 1), ("first", 2), ("later", 2)):
            assert m.goal_after(m.task_verdict(steps), call=call, budget_used=budget)["status"] != "failed"


# --------------------------------------------------------------- MEM
def _p(**kw):
    return m.promotion_r5(m._ep(**kw))


def test_canonical_achieved_episode_is_promotable():
    assert _p() == (True, "achieved_and_verified")


@pytest.mark.parametrize("kw,reason", [
    ({"label": "failed"}, "label_not_success"),
    ({"label": "denied"}, "label_not_success"),
    ({"in_doubt": [1]}, "in_doubt"),
    ({"plan": [], "passed": []}, "no_plan"),
    ({"required": []}, "no_required_work"),
    ({"passed": []}, "required_not_passed"),
    ({"plan": [[0, "failed"]]}, "passed_step_not_succeeded_in_plan"),
    ({"outcomes": {"0": "failed"}}, "outcome_not_succeeded"),
    ({"outcomes": {"0": "unverifiable"}}, "outcome_not_succeeded"),
    ({"failures": [{"step": 0, "category": "execution"}]}, "execution_failure_for_passed_step"),
    ({"failures": [{"step": 0, "category": "skipped_work"}]}, "non_execution_failure_for_passed_step"),
    ({"failures": [{"step": 0, "category": "unverified"}]}, "non_execution_failure_for_passed_step"),
    ({"denials": [{"step": 0}]}, "denial_for_passed_step"),
])
def test_promotion_refusals(kw, reason):
    assert _p(**kw) == (False, reason)


def test_legacy_episode_without_required_list_or_outcomes():
    assert _p(required=None, outcomes=None) == (True, "achieved_and_verified")


def test_optional_failure_and_optional_denial_do_not_block_promotion():
    assert _p(plan=[[0, "succeeded"], [1, "failed"]], required=[0], passed=[0],
              outcomes={"0": "succeeded", "1": "failed"},
              failures=[{"step": 1, "category": "execution"}])[0] is True
    assert _p(plan=[[0, "succeeded"], [1, "failed"]], required=[0], passed=[0],
              denials=[{"step": 1}])[0] is True


# --------------------------------------------------------------- tables
def test_table_counts_and_no_disagreements():
    rows = m.build_rows()
    assert {k: len(v) for k, v in rows.items()} == {
        "declaration": 32, "replay": 8, "closure": 8, "task": 32, "goal": 138, "memory": 19}
    assert m.disagreements(rows) == []


def test_main_writes_tables(tmp_path):
    assert m.main(["contract_model_r5.py", str(tmp_path)]) == 0
    assert (tmp_path / "decision_table_r5.md").exists()
    assert (tmp_path / "decision_table_r5.json").exists()
