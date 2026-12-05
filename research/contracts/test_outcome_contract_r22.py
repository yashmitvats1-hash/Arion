"""Unit tests for the Round-2.2 amendments to the shared outcome contract.

    .venv/bin/python -m pytest research/contracts/test_outcome_contract_r22.py

Agent 3's original 28 tests (`test_outcome_contract_agent3.py`) pin the 2.1.0
behaviour and still pass against this revision; these pin the amendments
A1-A7 described at the top of `outcome_contract.py`.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import outcome_contract as oc  # noqa: E402


def step(i=0, *, cap="filesystem.read", act="read", res="notes.txt", status="succeeded",
         policy="schema_keys", attempts=1, digest="d1", note="", result=None,
         side_effects=None, postcondition=None, accepted_status=None):
    s = {"i": i, "cap": cap, "act": act, "res": res, "status": status, "attempts": attempts,
         "policy": policy, "result_digest": digest, "note": note, "result": result or {}}
    if side_effects is not None:
        s["side_effects"] = side_effects
    if postcondition is not None:
        s["postcondition"] = postcondition
    if accepted_status is not None:
        s["accepted_status"] = accepted_status
    return s


def ev(kinds=(), *, denials=(), ledger=None, recovery_open=None, intent_open=None):
    return {"per_step": {"step_0": list(kinds)},
            "mutation_ledger": ledger or {"attempted": 0, "succeeded": 0, "failed": 0, "in_doubt": 0},
            "denials": list(denials), "authz": [],
            "recovery_open": recovery_open or {}, "intent_open": intent_open or {}}


# ---------------------------------------------------------------- A1 ---------
def test_postcondition_comes_from_registry_metadata_not_a_capability_list():
    # a NEW mutating capability the 2.1 hardcoded list does not know
    s = step(cap="probe.tool", act="mutate", res="alpha", policy="schema_keys",
             side_effects="mutating")
    assert oc._postcondition(s) == oc.EFFECT
    assert oc.step_outcome(s, ev()) == oc.UNVERIFIABLE
    # a read-only capability that the hardcoded list would have called a read
    s2 = step(cap="probe.tool", act="act", res="alpha", policy="schema_keys",
              side_effects="read_only")
    assert oc.step_outcome(s2, ev()) == oc.SUCCEEDED
    # legacy record without metadata keeps the 2.1 behaviour
    assert oc._postcondition(step(cap="filesystem.append", act="append")) == "mutation"


# ---------------------------------------------------------------- A2 ---------
def test_transport_status_is_generalized_to_any_transport_action():
    s = step(cap="probe.fetch", act="fetch", res="https://x/y", policy="schema_keys",
             postcondition="transport", result={"status": 503, "body": "{}"})
    assert oc.step_outcome(s, ev()) == oc.FAILED
    ok = step(cap="probe.fetch", act="fetch", res="https://x/y", policy="schema_keys",
              postcondition="transport", result={"status": 204, "body": ""})
    assert oc.step_outcome(ok, ev()) == oc.SUCCEEDED
    assert oc.verification_status(ok) == "inadequate"
    missing = step(cap="probe.fetch", act="fetch", res="https://x/y", policy="schema_keys",
                   postcondition="transport", result={"body": "{}"})
    assert oc.step_outcome(missing, ev()) == oc.UNVERIFIABLE


def test_accepted_status_range_is_declared_per_action():
    s = step(cap="probe.fetch", act="fetch", res="https://x/y", policy="http_status_ok",
             postcondition="transport", accepted_status=[200, 299], result={"status": 302})
    assert oc.step_outcome(s, ev()) == oc.FAILED


def test_status_bound_policy_is_authoritative_for_transport():
    s = step(cap="http.get", act="get", res="https://x/y", policy="http_status_ok",
             postcondition="transport", result={"status": 200, "body": "ok"})
    assert oc.step_outcome(s, ev()) == oc.SUCCEEDED
    assert oc.verification_status(s) == "authoritative"


# ---------------------------------------------------------------- A3 ---------
def test_shape_only_policy_never_verifies_an_effect():
    s = step(cap="probe.tool", act="mutate", res="alpha", policy="non_empty",
             side_effects="irreversible")
    assert oc.step_outcome(s, ev()) == oc.UNVERIFIABLE


def test_self_report_is_not_independent_evidence_unless_trusted():
    s = step(cap="filesystem.write", act="write", res="a.txt", policy="write_verified",
             side_effects="mutating")
    assert oc.step_outcome(s, ev()) == oc.UNVERIFIABLE
    assert oc.step_outcome(s, ev(), trusted_self_report=frozenset({"write_verified"})) == oc.SUCCEEDED
    assert oc.step_outcome(s, ev(), independent_evidence=True) == oc.SUCCEEDED


# ---------------------------------------------------------------- A4 ---------
def test_open_recovery_record_makes_a_step_in_doubt_whatever_the_events_say():
    s = step(cap="filesystem.append", act="append", res="journal.txt", status="failed",
             policy="append_verified", side_effects="mutating",
             note="mutation failed; recovery required", digest=None)
    # the engine emitted mutation.attempted AND mutation.failed, so the 2.1
    # event-count rule calls this FAILED; the durable recovery record wins.
    kinds = ["mutation.attempted", "mutation.failed", "mutation.requires_recovery"]
    assert oc.step_outcome(s, ev(kinds)) == oc.FAILED
    assert oc.step_outcome(s, ev(kinds, recovery_open={"step_0": True})) == oc.IN_DOUBT
    assert oc.task_achievement([s], ev(kinds, recovery_open={"step_0": True})) == oc.TASK_IN_DOUBT


def test_a_step_left_running_by_a_crash_is_in_doubt_not_not_run():
    s = step(cap="filesystem.append", act="append", res="journal.txt", status="running",
             policy="append_verified", side_effects="mutating", attempts=1, digest=None)
    # 2.1.0 called every non-terminal step NOT_RUN; a dispatched mutation whose
    # attempt never settled is IN_DOUBT.
    assert oc.step_outcome(s, ev(["mutation.attempted"])) == oc.IN_DOUBT
    # an open intent row alone is enough, even if no attempt event survived
    assert oc.step_outcome(s, ev([], intent_open={"step_0": True})) == oc.IN_DOUBT
    # a running step with no mutation evidence at all was never started
    assert oc.step_outcome(s, ev()) == oc.NOT_RUN


# ---------------------------------------------------------------- A5 ---------
def test_promote_accepts_the_required_map():
    steps = [step(0, res="secret.txt", status="skipped", attempts=0, digest=None),
             step(1, res="notes.txt")]
    v = oc.promote("t", steps, ev(), required={0: False, 1: True})
    assert v["achievement"] == oc.ACHIEVED
    assert v["goal_completed"] is True
    assert [k["scope"] for k in v["positive"]] == ["goal"]
    assert v["positive"][0]["provenance"]["required"] is True


def test_promote_records_postcondition_policy_class_and_verification_status():
    v = oc.promote("t", [step()], ev(["verification.passed"]))
    prov = v["positive"][0]["provenance"]
    assert prov["postcondition"] == oc.READ
    assert prov["policy_class"] == "shape_only"
    assert prov["outcome"] == oc.SUCCEEDED


# ---------------------------------------------------------------- A6/A7 ------
def test_policy_class_names_the_evidence_class():
    assert oc.policy_class("non_empty") == "shape_only"
    assert oc.policy_class("schema_keys") == "shape_only"
    assert oc.policy_class("write_verified") == "self_report"
    assert oc.policy_class("http_status_ok") == "status_bound"
    assert oc.policy_class("trust_me") == "unknown"
    assert oc.policy_class(None) == "unknown"


def test_verification_status_separates_evidence_from_authoritative_verification():
    read = step(policy="schema_keys")
    assert oc.verification_status(read) == "authoritative"
    http_shape = step(cap="http.get", act="get", res="https://x", policy="schema_keys",
                      postcondition="transport", result={"status": 200})
    assert oc.verification_status(http_shape) == "inadequate"
    write = step(cap="filesystem.write", act="write", policy="write_verified",
                 side_effects="mutating")
    assert oc.verification_status(write) == "inadequate"
    assert oc.verification_status(write, trusted_self_report=frozenset({"write_verified"})) == "authoritative"
    assert oc.verification_status(step(policy=None)) == "absent"


def test_achievement_requires_authoritative_verification_by_default():
    s = step(cap="http.get", act="get", res="https://x/y", policy="schema_keys",
             postcondition="transport", result={"status": 200, "body": "ok"})
    # the evidence establishes the fetch; the runtime policy did not check it
    assert oc.step_outcome(s, ev()) == oc.SUCCEEDED
    assert oc.task_achievement([s], ev()) == oc.UNVERIFIED
    assert oc.goal_completed([s], ev()) is False
    # an authoritative policy makes the same evidence ACHIEVED
    s["policy"] = "http_status_ok"
    assert oc.task_achievement([s], ev()) == oc.ACHIEVED
    # a caller that only wants the evidence-based view can ask for it
    s["policy"] = "schema_keys"
    assert oc.task_achievement([s], ev(), require_authoritative=False) == oc.ACHIEVED


def test_inadequate_verification_caps_promoted_knowledge_at_step_scope():
    s = step(cap="http.get", act="get", res="https://x/y", policy="schema_keys",
             postcondition="transport", result={"status": 200, "body": "ok"})
    v = oc.promote("t", [s], ev(["verification.passed"]))
    assert v["achievement"] == oc.UNVERIFIED
    assert v["goal_level_positive"] == []
    item = v["positive"][0]
    assert item["scope"] == "step"
    assert item["confidence"] <= 0.45
    assert item["reverify_before_relying"] is True
    assert item["provenance"]["verification_status"] == "inadequate"


def test_authoritative_success_still_promotes_at_goal_scope():
    v = oc.promote("t", [step()], ev(["verification.passed"]))
    assert v["goal_level_positive"] and v["goal_level_positive"][0]["confidence"] == 0.65
    assert v["positive"][0]["reverify_before_relying"] is False
