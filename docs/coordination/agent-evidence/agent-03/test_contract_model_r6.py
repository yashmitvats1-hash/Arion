"""Pins for the Round 6 prior-verified-effect preservation model (Agent 3).

Ordinary assertions. No ``arion`` import: the model is pure facts -> decisions.
Run:  python -m pytest test_contract_model_r6.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import contract_model_r5 as r5  # noqa: E402
import contract_model_r6 as m  # noqa: E402

MUT, MUT_REP, READ, UNDECL = m.MUT, m.MUT_REP, m.READ, m.UNDECL
D1, D2, D3, D_READ = m.D1, m.D2, m.D3, m.D_READ


def spec(**kw) -> dict:
    base = dict(retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
                idempotent=True, side_effects_declared=True, side_effects="read_only")
    base.update(kw)
    return base


def step(**kw) -> dict:
    return m.S(**kw)


def att(**kw) -> dict:
    return m.A(**kw)


# ---------------------------------------------------------------- EXEC ----

def test_repeatable_requires_both_declarations_true():
    assert m.repeatable(spec()) is True
    assert m.repeatable(spec(retry_safe=False)) is False
    assert m.repeatable(spec(idempotent=False)) is False
    assert m.repeatable(spec(retry_safe_declared=False)) is False
    assert m.repeatable(spec(idempotent_declared=False)) is False
    assert m.repeatable(spec(retry_safe="true")) is False
    assert m.repeatable(spec(idempotent=1)) is False


def test_effect_free_requires_a_declaration():
    assert m.effect_free(spec(side_effects="none")) is True
    assert m.effect_free(spec(side_effects="read_only")) is True
    assert m.effect_free(spec(side_effects="mutating")) is False
    assert m.effect_free(spec(side_effects="irreversible")) is False
    assert m.effect_free(spec(side_effects_declared=False)) is False


def test_replay_safe_is_repeatable_and_effect_free():
    for _label, s in m.SPEC_STATES:
        assert m.replay_safe(s) == (m.repeatable(s) and m.effect_free(s))


def test_replay_safe_equals_the_r5_predicate_for_every_spec_state():
    for _label, s in m.SPEC_STATES:
        assert m.replay_safe(s) == r5.replay_safe(**s)


def test_in_step_retry_r6_allows_a_declared_repeatable_mutation():
    assert m.in_step_retry(attempts=1, max_attempts=2, spec=MUT_REP, policy="r6") is True


def test_in_step_retry_r5_forbids_a_declared_repeatable_mutation():
    assert m.in_step_retry(attempts=1, max_attempts=2, spec=MUT_REP, policy="r5") is False


def test_in_step_retry_never_applies_to_an_undeclared_or_non_repeatable_spec():
    for s in (MUT, UNDECL, spec(retry_safe=False), spec(idempotent=False)):
        assert m.in_step_retry(attempts=1, max_attempts=2, spec=s, policy="r6") is False


def test_in_step_retry_respects_the_attempt_budget():
    assert m.in_step_retry(attempts=2, max_attempts=2, spec=READ) is False
    assert m.in_step_retry(attempts=0, max_attempts=1, spec=READ) is True


def test_in_step_retry_rejects_an_unknown_policy():
    with pytest.raises(ValueError):
        m.in_step_retry(attempts=0, max_attempts=1, spec=READ, policy="r4")


def test_redispatch_after_an_unknown_outcome_is_replay_safe_only():
    assert m.redispatch_after_unknown(READ) is True
    assert m.redispatch_after_unknown(MUT_REP) is False
    assert m.redispatch_after_unknown(MUT) is False
    assert m.redispatch_after_unknown(UNDECL) is False
    assert m.redispatch_after_unknown(spec(side_effects="none")) is True


def test_journal_is_required_for_every_non_effect_free_spec():
    assert m.journal_required(READ) is False
    assert m.journal_required(MUT) is True
    assert m.journal_required(MUT_REP) is True
    assert m.journal_required(UNDECL) is True


# ----------------------------------------------------------------- ATT ----

def test_not_dispatched_is_no_effect():
    for _label, s in m.ATTEMPT_SPECS:
        assert m.classify_attempt(dispatched=False, outcome="not_dispatched", spec=s) == "no_effect"
        assert m.classify_attempt(dispatched=True, outcome="not_dispatched", spec=s) == "no_effect"


def test_interrupted_is_in_doubt_for_every_spec():
    for _label, s in m.ATTEMPT_SPECS:
        assert m.classify_attempt(dispatched=True, outcome="interrupted", spec=s) == "in_doubt"


def test_effect_free_reported_outcome_leaves_nothing_to_preserve():
    for outcome in ("verified", "failed"):
        assert m.classify_attempt(dispatched=True, outcome=outcome, spec=READ) == "no_effect"
        assert m.classify_attempt(dispatched=True, outcome=outcome,
                                  spec=spec(retry_safe=False)) == "no_effect"


def test_mutating_verified_is_a_receipt_and_failed_is_in_doubt():
    assert m.classify_attempt(dispatched=True, outcome="verified", spec=MUT) == "verified"
    assert m.classify_attempt(dispatched=True, outcome="failed", spec=MUT) == "in_doubt"


def test_reported_failure_of_a_declared_repeatable_mutation_is_settled():
    assert m.classify_attempt(dispatched=True, outcome="failed",
                              spec=MUT_REP) == "failed_reported"
    assert m.classify_attempt(dispatched=True, outcome="verified", spec=MUT_REP) == "verified"
    assert m.classify_attempt(dispatched=True, outcome="interrupted",
                              spec=MUT_REP) == "in_doubt"


def test_undeclared_side_effects_failed_is_in_doubt():
    assert m.classify_attempt(dispatched=True, outcome="failed", spec=UNDECL) == "in_doubt"
    assert m.classify_attempt(dispatched=True, outcome="verified", spec=UNDECL) == "verified"


def test_classify_rejects_an_unknown_outcome():
    with pytest.raises(ValueError):
        m.classify_attempt(dispatched=True, outcome="maybe", spec=READ)


# ------------------------------------------------------------ identity ----

def test_digest_is_key_order_insensitive():
    a = m.canonical_digest({"path": "notes.txt", "content": "line-1"}, {"path": "/s1/notes.txt"})
    b = m.canonical_digest({"content": "line-1", "path": "notes.txt"}, {"path": "/s1/notes.txt"})
    assert a == b == D1


def test_digest_binds_the_payload():
    assert m.canonical_digest({"path": "notes.txt", "content": "line-2"},
                              {"path": "/s1/notes.txt"}) == D2
    assert D1 != D2


def test_digest_binds_the_resolved_role_value():
    assert m.canonical_digest({"path": "a.txt", "content": "line-1"},
                              {"path": "/s2/a.txt"}) == D3
    assert m.canonical_digest({"path": "a.txt", "content": "line-1"},
                              {"path": "/s1/a.txt"}) != D3


def test_identity_ignores_index_text_approval_and_plan_version():
    a = m.identity("g1", "filesystem.append", "append", D1, 0)
    assert a == m.identity("g1", "filesystem.append", "append", D1, 0)
    # the tuple has exactly the five identity members
    assert len(a) == 5
    assert a != m.identity("g1", "filesystem.append", "append", D1, 1)
    assert a != m.identity("g2", "filesystem.append", "append", D1, 0)
    assert a != m.identity("g1", "filesystem.write", "append", D1, 0)
    assert a != m.identity("g1", "filesystem.append", "write", D1, 0)
    assert a != m.identity("g1", "filesystem.append", "append", D2, 0)


def test_assign_occurrences_counts_identical_steps_in_plan_order():
    steps = [step(index=0), step(index=1), step(digest=D2, index=2), step(index=3)]
    assert m.assign_occurrences(steps) == [0, 1, 0, 2]


def test_assign_occurrences_separates_goals_and_capabilities():
    steps = [step(), step(goal="g2"), step(cap="filesystem.write"),
             step(cap="filesystem.read", act="read")]
    assert m.assign_occurrences(steps) == [0, 0, 0, 0]


# ------------------------------------------------------------- decision ----

def test_verified_receipt_preserves():
    d = m.decide(step(), [att()])
    assert d["decision"] == "preserve" and d["reason"] == "verified_receipt"
    assert d["fresh_authorization"] is False


def test_second_occurrence_dispatches():
    d = m.decide(step(occ=1), [att(occ=0)])
    assert d["decision"] == "dispatch" and d["reason"] == "no_prior_effect"


def test_a_different_goal_dispatches():
    assert m.decide(step(goal="g2"), [att(goal="g1")])["decision"] == "dispatch"


def test_in_doubt_fences():
    d = m.decide(step(), [att(status="in_doubt", outcome="interrupted")])
    assert d["decision"] == "fence" and d["reason"] == "unknown_outcome"


def test_in_doubt_mutating_declared_repeatable_fences():
    """The one ruling that differs from Agent 10's C07b."""
    d = m.decide(step(spec=MUT_REP), [att(status="in_doubt", outcome="interrupted")])
    assert d["decision"] == "fence"
    assert m.replay_safe(MUT_REP) is False


def test_in_doubt_effect_free_replay_safe_dispatches():
    s = step(cap="filesystem.read", act="read", digest=D_READ, spec=READ)
    a = att(cap="filesystem.read", act="read", digest=D_READ, status="in_doubt",
            outcome="interrupted")
    d = m.decide(s, [a])
    assert d["decision"] == "dispatch" and d["reason"] == "unknown_outcome_replay_safe"


def test_open_intent_fences_without_a_receipt():
    d = m.decide(step(), [], open_intents=[m.identity("g1", "filesystem.append", "append", D1, 0)])
    assert d["decision"] == "fence" and d["reason"] == "unknown_outcome"


def test_open_intent_for_another_identity_does_not_fence_this_step():
    d = m.decide(step(), [], open_intents=[m.identity("g1", "filesystem.append", "append", D2, 0)])
    assert d["decision"] == "dispatch"


def test_unacknowledged_in_doubt_fences_even_with_a_receipt():
    s = step()
    a1 = att(attempt=1)
    a2 = att(attempt=2, status="in_doubt", outcome="failed")
    d = m.decide(s, [a1, a2])
    assert d["decision"] == "fence" and d["reason"] == "unknown_outcome_with_verified_receipt"


def test_acknowledged_in_doubt_no_longer_dominates_a_receipt():
    s = step()
    a1 = att(attempt=1)
    a2 = att(attempt=2, status="in_doubt", outcome="failed", acked_by="operator:alice")
    d = m.decide(s, [a1, a2])
    assert d["decision"] == "preserve" and d["reason"] == "verified_receipt"
    assert d["acknowledged_in_doubt"] == [2]


def test_acknowledged_in_doubt_then_verified_preserves():
    d = m.decide(step(), [att(attempt=1, status="in_doubt", outcome="interrupted",
                              acked_by="operator:alice"),
                          att(attempt=2, task_id="task-2")])
    assert d["decision"] == "preserve"
    assert d["acknowledged_in_doubt"] == [1]


def test_open_intent_is_never_resolved_by_acknowledgement():
    d = m.decide(step(), [att(attempt=1)],
                 open_intents=[m.identity("g1", "filesystem.append", "append", D1, 0)])
    assert d["decision"] == "fence" and d["reason"] == "unknown_outcome_with_verified_receipt"


def test_reported_failure_of_a_repeatable_mutation_dispatches():
    d = m.decide(step(spec=MUT_REP),
                 [att(attempt=1, status="failed_reported", outcome="failed")])
    assert d["decision"] == "dispatch"
    assert d["reason"] == "prior_reported_failure_repeatable"
    assert d["fresh_authorization"] is True


def test_reported_failure_then_verified_retry_preserves():
    d = m.decide(step(spec=MUT_REP),
                 [att(attempt=1, status="failed_reported", outcome="failed"), att(attempt=2)])
    assert d["decision"] == "preserve"
    assert d["acknowledged_in_doubt"] == []


def test_principal_acknowledgement_dispatches_an_in_doubt_attempt():
    d = m.decide(step(), [att(status="in_doubt", outcome="interrupted",
                              acked_by="operator:alice")])
    assert d["decision"] == "dispatch"
    assert d["reason"] == "unknown_outcome_acknowledged_by_principal"
    assert d["fresh_authorization"] is True


@pytest.mark.parametrize("actor", ["system:scheduler", "", None, "system:"])
def test_non_principal_acknowledgement_does_not_dispatch(actor):
    d = m.decide(step(), [att(status="in_doubt", outcome="interrupted", acked_by=actor)])
    assert d["decision"] == "fence"


def test_is_principal():
    assert m.is_principal("operator:alice") is True
    assert m.is_principal("user") is True
    assert m.is_principal("system:scheduler") is False
    assert m.is_principal("") is False
    assert m.is_principal(None) is False


def test_no_effect_attempt_dispatches():
    for outcome in ("not_dispatched",):
        a = att(status="no_effect", dispatched=False, outcome=outcome)
        assert m.decide(step(), [a])["decision"] == "dispatch"


def test_a_read_is_never_preserved():
    s = step(cap="filesystem.read", act="read", digest=D_READ, spec=READ)
    a = att(cap="filesystem.read", act="read", digest=D_READ, status="no_effect",
            outcome="verified")
    assert m.decide(s, [a])["decision"] == "dispatch"


def test_preserved_step_shape():
    p = m.preserved_step({"receipt_id": "rcpt-9", "task_id": "task-3", "plan_version": 2,
                          "index": 1, "attempt": 2})
    assert p["state"] == "succeeded"
    assert p["provenance"] == "preserved"
    assert p["receipt_id"] == "rcpt-9"
    assert p["preserved_from"] == {"task_id": "task-3", "plan_version": 2, "step_index": 1,
                                   "attempt": 2}
    assert p["acknowledged_in_doubt"] == []
    assert p["attempts_delta"] == 0
    q = m.preserved_step({"receipt_id": "rcpt-9"}, acknowledged_in_doubt=[1])
    assert q["acknowledged_in_doubt"] == [1]
    assert p["dispatched"] is False
    assert p["approval"] == "not_required"
    assert p["journal"] == "none"
    assert p["episode"] == "none"
    assert p["verification"] == "carried_from_receipt"


def test_unknown_outcome_outranks_a_receipt_in_precedence():
    s = step()
    a1 = att(attempt=1)
    a2 = att(attempt=2, status="in_doubt", outcome="interrupted")
    assert m.decide(s, [a1, a2])["decision"] == "fence"
    assert m.decide(s, [a1])["decision"] == "preserve"


# ------------------------------------------------------------- the cases ----

def test_every_case_matches_its_expected_value():
    rows = m.build_rows()["preservation"]
    bad = [(r["id"], r["result"], r["expected"]) for r in rows if not r["match"]]
    assert bad == []


def test_all_seventeen_agent10_timelines_are_present():
    ids = [c["id"] for c in m.PRES_CASES if c["a10"]]
    assert ids == ["C01", "C02", "C03", "C04", "C05", "C06", "C07", "C07b", "C08", "C09",
                   "C10", "C11", "C12", "C13", "C14", "C15", "C16"]


def test_agent10_agreement_is_sixteen_of_seventeen_with_c07b_ruled():
    rows = [r for r in m.build_rows()["preservation"] if r["a10"]]
    disagree = [r["id"] for r in rows if not r["agrees_with_a10"]]
    assert disagree == ["C07b"]
    assert m.a10_disagreements(m.build_rows()) == [
        "C07b: model fence vs Agent 10 required dispatch"]


def test_attempt_table_has_exactly_one_settled_reported_failure_class():
    rows = m.build_rows()["attempt"]
    settled = [r for r in rows if r["status"] == "failed_reported"]
    assert {(r["spec"], r["outcome"]) for r in settled} == {
        ("declared mutating, declared repeatable", "failed")}
    assert all(r["receipt"] is False for r in rows if r["status"] != "verified")


def test_agent10_required_decisions_are_the_published_ones():
    want = {"C01": "dispatch", "C02": "dispatch", "C03": "dispatch", "C04": "preserve",
            "C05": "preserve", "C06": "preserve", "C07": "fence", "C07b": "dispatch",
            "C08": "fence", "C09": "preserve", "C10": "preserve", "C11": "dispatch",
            "C12": "fence", "C13": "achieved", "C14": "preserve",
            "C15": "verify_postcondition", "C16": "complete"}
    got = {c["id"]: c["required_decision"] for c in m.PRES_CASES if c["a10"]}
    assert got == want


# ------------------------------------------------------------ completion ----

def test_preserved_step_is_a_verified_step_for_the_verdict():
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "preserved"}])
    assert v["status"] == "completed" and v["achievement"] == "achieved"
    assert v["preserved"] == [0]


def test_preserved_and_fresh_success_count_once_each():
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "preserved"},
                           {"required": True, "state": "succeeded", "provenance": "executed"}])
    assert v["status"] == "completed"
    assert v["preserved"] == [0]


def test_open_obligation_fences_the_task_and_blocks_the_goal():
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "executed"}],
                          open_obligations=1)
    assert v["status"] == "fenced" and v["reason"] == "open_recovery_obligation"
    assert v["episode"] is None and v["blockers"] == ["recovery_required"]
    g = m.goal_after_r6(v, postcondition="satisfied", open_obligations=1)
    assert g["status"] == "blocked" and g["blocker"] == "recovery_required"
    assert g["next_action"] == "resolve_recovery" and g["new_task"] is False


def test_open_obligation_outranks_a_completed_task_and_a_satisfied_postcondition():
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "executed"}])
    g = m.goal_after_r6(v, postcondition="satisfied", open_obligations=2)
    assert g["status"] == "blocked" and g["blocker"] == "recovery_required"


def test_omitted_receipt_without_a_postcondition_verdict_is_active():
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "executed"}])
    g = m.goal_after_r6(v, postcondition="unknown", omitted_receipts=1)
    assert g["status"] == "active" and g["next_action"] == "verify_postcondition"
    assert g["omitted_receipts"] == 1


def test_omitted_receipt_with_a_satisfied_postcondition_completes():
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "executed"}])
    g = m.goal_after_r6(v, postcondition="satisfied", omitted_receipts=1)
    assert g["status"] == "completed"


def test_r5_task_rows_are_unchanged_through_the_r6_verdict():
    rows = m.build_rows()["r5_invariance"]
    assert len(rows) == len(r5.TASK_SCENARIOS) == 32
    assert all(r["unchanged"] for r in rows)


def test_preserved_step_with_a_fresh_required_failure_fails_the_task():
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "preserved"},
                           {"required": True, "state": "failed", "provenance": "executed"}])
    assert v["status"] == "failed" and v["reason"] == "required_failed"
    assert v["achievement"] == "partial" and v["preserved"] == [0]


def test_preserved_step_with_a_denial_is_terminal_for_the_task():
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "preserved"},
                           {"required": True, "state": "denied", "provenance": "executed"}])
    assert v["status"] == "failed" and v["reason"] == "required_denied"
    assert v["episode"] == "denied" and v["preserved"] == [0]


# ------------------------------------------------------------------ MEM ----

def test_r5_memory_rows_are_unchanged():
    rows = [r for r in m.build_rows()["memory"] if r["r5_unchanged"] is not None]
    assert len(rows) == len(r5.MEM_CASES) == 19
    assert all(r["r5_unchanged"] for r in rows)


def test_preserved_receipt_with_a_verified_origin_promotes():
    ep = m._ep6(preserved={"0": {"receipt_id": "rcpt-1", "origin_episode": "ep-0",
                                 "origin_label": "completed", "origin_in_doubt": False}})
    assert m.promotion_r6(ep) == (True, "achieved_and_verified")


@pytest.mark.parametrize("rec", [
    {"receipt_id": "rcpt-1", "origin_episode": None, "origin_label": "completed",
     "origin_in_doubt": False},
    {"receipt_id": "rcpt-1", "origin_episode": "ep-0", "origin_label": "failed",
     "origin_in_doubt": False},
    {"receipt_id": "rcpt-1", "origin_episode": "ep-0", "origin_label": "completed",
     "origin_in_doubt": True},
    {"receipt_id": None, "origin_episode": "ep-0", "origin_label": "completed",
     "origin_in_doubt": False},
])
def test_unverified_preserved_receipt_refuses_promotion(rec):
    ep = m._ep6(preserved={"0": rec})
    assert m.promotion_r6(ep) == (False, "preserved_receipt_unverified")


def test_preserved_index_that_is_not_passed_refuses_promotion():
    ep = m._ep6(passed=[], preserved={"0": {"receipt_id": "rcpt-1", "origin_episode": "ep-0",
                                            "origin_label": "completed",
                                            "origin_in_doubt": False}})
    assert m.promotion_r6(ep)[0] is False


def test_empty_event_ids_refuse_promotion():
    assert m.promotion_r6(m._ep6(event_ids=[])) == (False, "verification_event_ids_missing")


def test_legacy_row_without_event_ids_promotes():
    assert m.promotion_r6(m._ep6(legacy=True, event_ids=None)) == (
        True, "achieved_and_verified")


def test_new_row_without_event_ids_refuses_promotion():
    assert m.promotion_r6(m._ep6(event_ids=None)) == (False, "verification_event_ids_missing")


def test_r5_refusal_tokens_still_win_over_the_r6_checks():
    assert m.promotion_r6(m._ep6(label="failed")) == (False, "label_not_success")
    assert m.promotion_r6(m._ep6(in_doubt=[1])) == (False, "in_doubt")


# ---------------------------------------------------------------- TRUTH ----

def test_truth_table_shape():
    rows = m.build_rows()
    assert len(rows["truth"]) == len(r5.DECLARATIONS) * len(m.STEP_OUTCOMES) == 144
    assert len(m.STEP_OUTCOMES) == 9


def test_invalid_declaration_is_refused_at_authoring():
    rows = [r for r in m.build_rows()["truth"] if r["invalid"]]
    assert rows
    assert all(r["accepted"] is False and r["task_status"] == "n/a" for r in rows)


def test_invalid_declaration_reads_as_required_and_records_the_reason():
    rows = m.build_rows()["read"]
    assert rows
    assert all(r["required"] is True and r["invalid"] for r in rows)


def test_valid_declarations_are_accepted_at_authoring():
    rows = [r for r in m.build_rows()["truth"] if not r["invalid"]]
    assert all(r["accepted"] is True for r in rows)


def test_optional_never_changes_the_verdict_of_a_verified_required_step():
    base = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "executed"}])
    for state in ("succeeded", "failed", "denied", "skipped", "not_run", "unverifiable"):
        v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "executed"},
                               {"required": False, "state": state, "provenance": "executed"}])
        assert (v["status"], v["reason"], v["achievement"], v["episode"]) == (
            base["status"], base["reason"], base["achievement"], base["episode"]), state
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "executed"},
                           {"required": False, "state": "awaiting", "provenance": "executed"}])
    assert v["status"] == "awaiting_approval"
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "executed"},
                           {"required": False, "state": "in_doubt", "provenance": "executed"}])
    assert v["status"] == "fenced" and v["achievement"] == "achieved"


def test_preserved_optional_step_never_changes_the_verdict():
    v = m.task_verdict_r6([{"required": True, "state": "succeeded", "provenance": "executed"},
                           {"required": False, "state": "succeeded", "provenance": "preserved"}])
    assert v["status"] == "completed" and v["achievement"] == "achieved"


def test_controls_match_their_expectations():
    rows = m.build_rows()["controls"]
    assert len(rows) == 10
    bad = [(r["id"], k) for r in rows for k in
           ("task_status", "achievement", "episode", "goal_status", "promotable")
           if r[k] != r[f"expect_{k}"]]
    assert bad == []


def test_positive_control_valid_optional_failure():
    r = next(r for r in m.build_rows()["controls"] if r["id"] == "PC-1")
    assert r["task_status"] == "completed" and r["episode"] == "completed"
    assert r["goal_status"] == "completed" and r["promotable"] is True


def test_positive_control_verified_required_success():
    r = next(r for r in m.build_rows()["controls"] if r["id"] == "PC-2")
    assert r["task_status"] == "completed" and r["achievement"] == "achieved"


def test_positive_controls_with_preserved_steps():
    for cid in ("PC-3", "PC-4"):
        r = next(r for r in m.build_rows()["controls"] if r["id"] == cid)
        assert r["task_status"] == "completed" and r["promotable"] is True


def test_negative_controls():
    by_id = {r["id"]: r for r in m.build_rows()["controls"]}
    assert by_id["NC-1"]["task_status"] == "failed" and by_id["NC-1"]["achievement"] == "in_doubt"
    assert by_id["NC-2"]["episode"] == "denied"
    assert by_id["NC-3"]["task_status"] == "failed"
    assert by_id["NC-4"]["achievement"] == "partial"


def test_truth_rows_agree_with_the_r5_verdict_for_every_accepted_declaration():
    for r in m.build_rows()["truth"]:
        if not r["accepted"]:
            continue
        state = "succeeded" if r["outcome"] == "preserved" else r["outcome"]
        v = r5.task_verdict([{"required": r["required"], "state": state}])
        assert (r["task_status"], r["task_reason"], r["achievement"]) == (
            v["status"], v["reason"], v["achievement"]), (r["declaration"], r["outcome"])


# ------------------------------------------------------------- the model ----

def test_tables_are_generated_without_internal_disagreements():
    rows = m.build_rows()
    assert m.disagreements(rows) == []


def test_table_counts():
    counts = {k: len(v) for k, v in m.build_rows().items()}
    assert counts == {"exec": 12, "attempt": 20, "preservation": 48, "truth": 144,
                      "read": 90, "controls": 10, "memory": 29, "r5_invariance": 32}


def test_the_new_ruling_cases_are_present():
    ids = {c["id"] for c in m.PRES_CASES}
    assert {"C36", "C37", "C38", "C39", "C40"} <= ids
    by_id = {r["id"]: r for r in m.build_rows()["preservation"]}
    assert by_id["C36"]["result"] == "preserve"
    assert by_id["C37"]["result"] == "dispatch"
    assert by_id["C38"]["result"] == "preserve"
    assert by_id["C39"]["result"] == "fence"
    assert by_id["C40"]["result"] == "dispatch"
    assert by_id["C12b"]["result"] == "preserve"


def test_the_model_imports_nothing_from_arion():
    src = (HERE / "contract_model_r6.py").read_text(encoding="utf-8")
    assert "import arion" not in src and "from arion" not in src
