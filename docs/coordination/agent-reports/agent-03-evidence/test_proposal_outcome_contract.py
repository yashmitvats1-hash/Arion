"""Agent 3 — acceptance specification for the canonical outcome / promotion port.

STATUS: PROPOSAL. This file is NOT part of the suite (`pyproject.toml`
`testpaths = ["tests"]`), it is not collected by CI, and it changes no
production code. It is the executable form of the normative contract in
`docs/coordination/agent-reports/agent-03-outcome-memory-promotion-contract.md`.

It is written against the CONTRACT API, so it is expected to FAIL on every
current tree (main `77dad38`, PR #30 `3309d2c`, PR #31 `baa315b`, and Agent 3's
reference `0dae803`). A test that already passes on the reference is marked
"(holds on ref)" in its docstring; the rest are the gaps the port must close.

Run explicitly:

    .venv/bin/python -m pytest docs/coordination/agent-reports/agent-03-evidence/\
test_proposal_outcome_contract.py -q

Rule ids (V-AUTH, S-OUT, R-REQ, DENY, IN-DOUBT, TASK, GOAL, MEM) are the ones
used in the report.

SUPERSEDED IN PART (2026-12-05, Addendum 2). The normative contract is now
`docs/coordination/agent-reports/agent-03-normative-contract-decision-table-2026-12-05.md`.
Three tests in this file were changed to match it (V-AUTH-3 now follows Agent 1's
C-3; V-AUTH-5 is reversed; EXEC-1...3 and DISPATCH-3 are new). The remaining
fixtures in this file predate EXEC: a SUCCEEDED fixture here usually carries no
attempt, no result and no `verification.passed` event, so under the normative
contract such a row is NOT_RUN or UNVERIFIABLE before any V-AUTH clause is
reached. When the port is written, every success-path fixture must be given an
execution record. The authority for EXEC, OBS, GOAL-9, MEM-5a...e and DISPATCH-3
is `docs/coordination/agent-evidence/agent-03/test_contract_model.py`.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from arion.capabilities.registry import ActionSpec
from arion.memory.models import Episode
from arion.memory.promotion import classify_guidance, episode_achievement
from arion.observability.events import EVENT_KINDS
from arion.state import outcomes as canon
from arion.state.models import (
    Achievement,
    PlanStep,
    StepOutcome,
    StepStatus,
    Task,
    VerificationPolicy,
)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def ev(kind: str, step: int | None = None, **detail):
    """A ledger event. `step.recovered` is not yet a registered kind on any
    tree except PR #31, so a namespace is used; the classifier reads
    kind / step_id / detail only."""
    return SimpleNamespace(kind=kind, task_id="t",
                           step_id=None if step is None else f"step_{step}",
                           success=True, detail=detail)


def step(*, index=0, capability="probe.tool", action="run", policy="non_empty",
         args=None, status=StepStatus.SUCCEEDED, result=None, error=None,
         required=True, outcome=None, guidance=None, verification_absent=False,
         attempts=0):
    return PlanStep(
        index=index, intent="probe", capability=capability, action=action,
        scope="probe:run", params={},
        verification=VerificationPolicy(policy, args or {}) if policy else None,
        verification_absent=verification_absent,
        status=status, attempts=attempts, result=result, error=error,
        required=required, outcome=outcome, guidance=list(guidance or []),
    )


def spec(*, side_effects="read_only", default=None, trusted=(),
         retry_safe=True, idempotent=True):
    return ActionSpec(
        name="run", description="probe", required_scope="probe:run",
        side_effects=side_effects, retry_safe=retry_safe, idempotent=idempotent,
        default_verification=default, trusted_verification=trusted,
    )


def task(*steps):
    return Task(id="t", goal_id="g", description="probe", steps=list(steps))


def normalized(authority, applied="write_verified", requested="non_empty"):
    """The provenance PR #30's `_normalize_step_verification` appends."""
    return {"kind": "verification_normalized", "requested": requested,
            "applied": applied, "authority": authority, "mutating": True}


# --------------------------------------------------------------------------- #
# V-AUTH — when a step counts as SUCCEEDED
# --------------------------------------------------------------------------- #

def test_v_auth_1_unknown_policy_is_never_success():
    """V-AUTH-1 (holds on ref). A persisted SUCCEEDED row whose policy this
    build cannot evaluate is UNVERIFIABLE, whatever its lifecycle status."""
    assert canon.step_outcome(step(policy="totally_unknown"), [], spec()) is StepOutcome.UNVERIFIABLE


def test_v_auth_2_capability_declared_failure_fails_closed_for_any_capability():
    """V-AUTH-2. `result["ok"] is False` fails the step before any shape check,
    for EVERY capability - not only http.get."""
    s = step(result={"ok": False, "status": 500, "body": '{"error": "boom"}'})
    assert canon.step_outcome(s, [], spec()) is StepOutcome.FAILED


def test_v_auth_2_http_status_guard_for_legacy_rows():
    """V-AUTH-2 (holds on ref). A legacy row with no `ok` key and a non-2xx
    status is not a successful fetch."""
    s = step(capability="http.get", result={"status": 500, "body": "x"})
    assert canon.step_outcome(s, [], spec()) is StepOutcome.FAILED
    ok = step(capability="http.get", result={"status": 204, "body": ""})
    assert canon.step_outcome(ok, [], spec()) is StepOutcome.SUCCEEDED


def test_v_auth_3_registry_default_alone_is_not_authoritative_for_a_mutation():
    """V-AUTH-3 (Addendum 2, D-3; Agent 1's C-3). A mutating action's policy
    must be listed in `trusted_verification`. A registry default that is not
    listed is UNVERIFIABLE. (The main report's V-AUTH-3b would have accepted
    it; that reading is not adopted.)"""
    s = step(policy="non_empty", guidance=[normalized("registry", applied="non_empty")])
    sp = spec(side_effects="mutating", default={"policy": "non_empty"})
    assert canon.step_outcome(s, [], sp) is StepOutcome.UNVERIFIABLE


def test_v_auth_3_plan_proposed_policy_is_not_authoritative_for_a_mutation():
    """V-AUTH-3 (holds on ref). A policy the PLAN proposed for a mutation the
    author never declared is UNVERIFIABLE."""
    s = step(policy="non_empty", guidance=[normalized("explicit", applied="non_empty")])
    assert canon.step_outcome(s, [], spec(side_effects="mutating")) is StepOutcome.UNVERIFIABLE


def test_v_auth_3_trusted_verification_opts_a_plan_policy_in():
    """V-AUTH-3 (holds on ref). `trusted_verification` is the author's explicit
    list of plan-proposable policies."""
    s = step(policy="write_verified", result={"written": True, "size": 0},
             guidance=[normalized("explicit")])
    sp = spec(side_effects="mutating", trusted=("write_verified",))
    assert canon.step_outcome(s, [], sp) is StepOutcome.SUCCEEDED


def test_v_auth_4_historical_default_authority_is_not_authoritative():
    """V-AUTH-4. The engine's own fallback for a plan that carried no
    verification establishes nothing."""
    s = step(policy="non_empty", guidance=[normalized("historical_default", applied="non_empty")])
    assert canon.step_outcome(s, [], spec()) is StepOutcome.UNVERIFIABLE


def test_v_auth_5_label_may_only_take_away():
    """V-AUTH-5 (Addendum 2, D-1; Agent 10's C1). The persisted outcome is a
    cache: it never raises a row and never asserts a specific fact."""
    # elevation is ignored
    assert canon.step_outcome(step(status=StepStatus.SKIPPED, outcome="succeeded"),
                              [], spec()) is StepOutcome.SKIPPED
    assert canon.step_outcome(step(status=StepStatus.FAILED, attempts=2, outcome="succeeded"),
                              [ev("capability.executed", 0)], spec()) is StepOutcome.FAILED
    assert canon.step_outcome(step(policy="totally_unknown", outcome="succeeded"),
                              [], spec()) is StepOutcome.UNVERIFIABLE
    # a label that lowers a success removes the claim and adds none
    assert canon.step_outcome(step(attempts=1, result={"value": 1}, outcome="failed"),
                              [ev("verification.passed", 0)], spec()) is StepOutcome.UNVERIFIABLE
    # the in-doubt floor holds
    assert canon.step_outcome(step(attempts=1, result={"value": 1}, outcome="in_doubt"),
                              [ev("verification.passed", 0)], spec()) is StepOutcome.IN_DOUBT


def test_exec_1_success_requires_an_execution_record():
    """EXEC-1...3 (Addendum 2, D-2; Agent 10's C2). `status == SUCCEEDED` is a
    lifecycle label: without an attempt, a result and a step- and
    attempt-correlated verification verdict it establishes nothing."""
    assert canon.step_outcome(step(), [], spec()) is StepOutcome.NOT_RUN
    assert canon.step_outcome(step(result={"value": 1}), [], spec()) is StepOutcome.UNVERIFIABLE
    ran = step(attempts=1, result={"value": 1})
    assert canon.step_outcome(ran, [], spec()) is StepOutcome.UNVERIFIABLE
    assert canon.step_outcome(ran, [ev("verification.passed", 0)], spec()) is StepOutcome.SUCCEEDED
    assert canon.step_outcome(ran, [ev("verification.failed", 0)], spec()) is StepOutcome.FAILED
    # a verdict for another step or another attempt is not this step's verdict
    assert canon.step_outcome(ran, [ev("verification.passed", 1)], spec()) is StepOutcome.UNVERIFIABLE


# --------------------------------------------------------------------------- #
# DENY — denial authority
# --------------------------------------------------------------------------- #

def test_deny_1_error_text_is_not_a_denial():
    """DENY-1 (holds on ref). Wording alone is never an authorization decision;
    an executed step whose error merely mentions permission stays FAILED."""
    s = step(status=StepStatus.FAILED,
             error="remote service: operation not permitted by upstream provider")
    assert canon.step_outcome(s, []) is not StepOutcome.DENIED
    assert canon.step_outcome(s, [ev("capability.executed", 0)]) is StepOutcome.FAILED


def test_deny_2_only_authorization_events_produce_denied():
    """DENY-2 (holds on ref)."""
    s = step(status=StepStatus.FAILED, error=None)
    assert canon.step_outcome(s, [ev("permission.denied", 0)]) is StepOutcome.DENIED
    assert canon.step_outcome(s, [ev("approval.denied", 0)]) is StepOutcome.DENIED
    assert canon.step_outcome(s, [ev("capability.executed", 0),
                                  ev("permission.denied", 1)]) is StepOutcome.FAILED


def test_deny_3_policy_refusal_text_is_not_a_denial():
    """DENY-3. PR #30's verification-refusal text contains the words
    "fail closed"; it is a policy refusal, never an authorization decision."""
    s = step(status=StepStatus.FAILED, error=(
        "mutating action 'run' carries no verification policy and its ActionSpec "
        "declares no default_verification; refusing to execute a mutation under "
        "shape-only verification (ADR-060 D5, fail closed)"))
    assert canon.step_outcome(s, []) is not StepOutcome.DENIED


# --------------------------------------------------------------------------- #
# S-OUT — the rest of the step vocabulary
# --------------------------------------------------------------------------- #

def test_s_out_1_refused_before_execution_is_not_run():
    """S-OUT-1. A FAILED step with no execution evidence (no `capability.executed`
    / `observation.recorded` / `mutation.*` / `verification.*` event, no attempt,
    no result) never ran: NOT_RUN, so memory can make no claim about the capability."""
    s = step(status=StepStatus.FAILED, error="refusing to execute a mutation ...")
    assert canon.step_outcome(s, []) is StepOutcome.NOT_RUN
    assert canon.step_outcome(s, [ev("capability.executed", 0, error="boom")]) is StepOutcome.FAILED


def test_s_out_2_open_recovery_obligation_is_in_doubt():
    """S-OUT-2. attempted -> failed -> requires_recovery: the effect may exist."""
    s = step(status=StepStatus.FAILED, error="mutation failed: boom; recovery required")
    events = [ev("mutation.attempted", 0), ev("mutation.failed", 0),
              ev("mutation.requires_recovery", 0)]
    assert canon.step_outcome(s, events) is StepOutcome.IN_DOUBT


def test_s_out_2_settled_failure_stays_failed():
    """S-OUT-2 (holds on ref). attempted -> failed with no recovery obligation."""
    s = step(status=StepStatus.FAILED, error="mutation failed: boom")
    events = [ev("mutation.attempted", 0), ev("mutation.failed", 0)]
    assert canon.step_outcome(s, events) is StepOutcome.FAILED


def test_s_out_2_unsettled_attempt_is_in_doubt():
    """S-OUT-2 (holds on ref)."""
    s = step(status=StepStatus.FAILED)
    assert canon.step_outcome(s, [ev("mutation.attempted", 0)]) is StepOutcome.IN_DOUBT


def test_s_out_3_step_recovered_in_doubt_event_is_in_doubt():
    """S-OUT-3. PR #31's recovery event is the authority; the error text is
    only a mirror and may be sanitized, truncated or cleared."""
    s = step(status=StepStatus.FAILED, error=None)
    assert canon.step_outcome(s, [ev("step.recovered", 0, decision="in_doubt")]) is StepOutcome.IN_DOUBT
    s2 = step(status=StepStatus.FAILED, error=None)
    assert canon.step_outcome(s2, [ev("step.recovered", 0, decision="retry")]) \
        is not StepOutcome.IN_DOUBT


def test_s_out_3_in_doubt_text_without_an_event_is_not_authority():
    """S-OUT-3 (holds on ref)."""
    s = step(status=StepStatus.FAILED, error="in doubt: process interrupted ...; recovery required")
    assert canon.step_outcome(s, []) is not StepOutcome.IN_DOUBT
    assert canon.step_outcome(s, [ev("capability.executed", 0)]) is StepOutcome.FAILED


# --------------------------------------------------------------------------- #
# IN-DOUBT — interrupted steps
# --------------------------------------------------------------------------- #

def test_in_doubt_1_running_after_crash_undeclared_is_in_doubt():
    """IN-DOUBT-1. A step left durably RUNNING by a crash, whose action does
    not explicitly declare replay-safe semantics, is IN_DOUBT."""
    undeclared = ActionSpec(name="run", description="probe", required_scope="probe:run")
    s = step(status=StepStatus.RUNNING)
    assert canon.step_outcome(s, [], undeclared) is StepOutcome.IN_DOUBT


def test_in_doubt_2_running_after_crash_explicit_replay_safe_is_not_run():
    """IN-DOUBT-2. With an EXPLICIT declaration (retry_safe and idempotent and
    side_effects in {none, read_only}) the interrupted attempt produced no
    outcome; the step is re-dispatchable and classifies as NOT_RUN until it
    runs again. An UNDECLARED spec - the dataclass defaults must not count as
    a declaration - is IN_DOUBT (IN-DOUBT-1)."""
    declared = spec(side_effects="read_only", retry_safe=True, idempotent=True)
    assert canon.step_outcome(step(status=StepStatus.RUNNING), [], declared) is StepOutcome.NOT_RUN
    undeclared = ActionSpec(name="run", description="probe", required_scope="probe:run")
    assert canon.step_outcome(step(status=StepStatus.RUNNING), [], undeclared) is StepOutcome.IN_DOUBT


def test_in_doubt_3_unsettled_mutation_fences_non_terminal_steps():
    """IN-DOUBT-3 (holds on ref). `unsettled_mutations` is the engine's
    re-dispatch fence and must see a non-retry-safe attempted mutation."""
    class Reg:
        def action_spec(self, capability, action):
            return spec(side_effects="mutating", retry_safe=False, idempotent=False)

    t = task(step(index=0, status=StepStatus.RUNNING))
    fenced = canon.unsettled_mutations(t, [ev("mutation.attempted", 0)], Reg())
    assert [s.index for s, _ in fenced] == [0]


def test_dispatch_3_fence_does_not_depend_on_the_registry():
    """DISPATCH-3 (Addendum 2, D-7; Agent 10's C7). The capability is no longer
    registered at recovery time. Unknown is not safe: the step stays fenced."""
    class Gone:
        def action_spec(self, capability, action):
            return None

    t = task(step(index=0, status=StepStatus.RUNNING))
    fenced = canon.unsettled_mutations(t, [ev("mutation.attempted", 0)], Gone())
    assert [s.index for s, _ in fenced] == [0]


# --------------------------------------------------------------------------- #
# R-REQ — required / optional and legacy rows
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("value", [None, 0, "false", "0", [], {}])
def test_r_req_1_non_boolean_required_is_required(value):
    """R-REQ-1 (holds on ref). Anything that is not an explicit boolean is
    REQUIRED. `null` and `0` are the fail-open rows on PR #31."""
    d = {"index": 0, "capability": "c", "action": "a", "required": value}
    assert PlanStep.from_dict(d).required is True


def test_r_req_1_absent_required_is_required():
    """R-REQ-1 (holds on ref)."""
    assert PlanStep.from_dict({"index": 0, "capability": "c", "action": "a"}).required is True


def test_r_req_2_external_optional_spelling_is_honoured():
    """R-REQ-2 (holds on ref)."""
    s = step()
    s.optional = True
    assert canon.step_is_required(s) is False


def test_r_req_3_serialized_row_round_trips():
    """R-REQ-3 (holds on ref)."""
    for value in (True, False):
        s = step(required=value)
        assert PlanStep.from_dict(s.to_dict()).required is value


def test_r_req_4_unknown_outcome_label_is_dropped_not_trusted():
    """R-REQ-4 (holds on ref)."""
    d = {"index": 0, "capability": "c", "action": "a", "outcome": "totally_success"}
    assert PlanStep.from_dict(d).outcome is None


# --------------------------------------------------------------------------- #
# TASK — the task verdict
# --------------------------------------------------------------------------- #

def test_task_1_no_required_work_cannot_be_achieved():
    """TASK-2 (holds on ref)."""
    v = canon.evaluate_completion(task(step(required=False)), [], None)
    assert v.achievement is Achievement.NOT_ACHIEVED and v.achieved is False


def test_task_2_every_required_step_succeeded():
    """TASK-1 (holds on ref)."""
    v = canon.evaluate_completion(task(step(), step(index=1)), [], None)
    assert v.achievement is Achievement.ACHIEVED and v.achieved is True


def test_task_3_skipped_required_step_is_not_achieved():
    """TASK-3 (holds on ref)."""
    v = canon.evaluate_completion(task(step(status=StepStatus.SKIPPED)), [], None)
    assert v.achievement is Achievement.NOT_ACHIEVED


def test_task_4_precedence():
    """TASK-4 (holds on ref). IN_DOUBT > UNVERIFIED > PARTIAL > NOT_ACHIEVED."""
    in_doubt = task(step(index=0, status=StepStatus.FAILED),
                    step(index=1, policy="totally_unknown"))
    assert canon.evaluate_completion(in_doubt, [ev("mutation.attempted", 0)], None).achievement \
        is Achievement.IN_DOUBT
    unverified = task(step(index=0, status=StepStatus.FAILED),
                      step(index=1, policy="totally_unknown"))
    assert canon.evaluate_completion(unverified, [], None).achievement is Achievement.UNVERIFIED
    partial = task(step(index=0), step(index=1, status=StepStatus.FAILED))
    assert canon.evaluate_completion(partial, [], None).achievement is Achievement.PARTIAL
    none_ok = task(step(index=0, status=StepStatus.FAILED))
    assert canon.evaluate_completion(none_ok, [], None).achievement is Achievement.NOT_ACHIEVED


def test_task_4_optional_success_does_not_create_partial():
    """TASK-4 (gap on the reference, translation I-12).

    An optional step that succeeded is not "some required work succeeded":
    it must not lift NOT_ACHIEVED to PARTIAL.
    """
    t = task(step(index=0, status=StepStatus.FAILED),
             step(index=1, required=False))
    v = canon.evaluate_completion(t, [], None)
    assert v.achievement is Achievement.NOT_ACHIEVED
    assert v.optional_not_done == []


def test_task_5_optional_step_never_blocks_but_is_reported():
    """TASK-5 (holds on ref)."""
    t = task(step(index=0), step(index=1, status=StepStatus.FAILED, required=False))
    v = canon.evaluate_completion(t, [], None)
    assert v.achievement is Achievement.ACHIEVED
    assert v.optional_not_done == [1]


def test_task_6_verdict_detail_is_self_describing():
    """TASK-6 (holds on ref)."""
    v = canon.evaluate_completion(task(step(status=StepStatus.SKIPPED)), [], None)
    d = v.to_detail()
    assert d["achievement"] == "not_achieved" and d["required_steps"] == [0]
    assert d["outcomes"] == {"0": "skipped"} and d["blocking_steps"][0]["outcome"] == "skipped"


# --------------------------------------------------------------------------- #
# MEM — memory promotion
# --------------------------------------------------------------------------- #

def _episode(eid, statuses, *, outcome="completed", verification=None, failures=None,
             created_at="2026-01-01T00:00:00+00:00", **extra):
    ep = Episode(
        episode_id=eid, goal="read the audit log", task_id=f"task-{eid}", outcome=outcome,
        plan_summary=[{"index": i, "intent": f"step {i}", "capability": "filesystem.read",
                       "action": "read", "status": st, "params_keys": ["path"],
                       "required": True}
                      for i, st in enumerate(statuses)],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                    "resource": "audit.log"}],
        verification=dict(verification or {}), created_at=created_at, **extra)
    if failures is not None:
        ep.failures = failures
    return ep


def test_mem_1_legacy_row_without_passed_list_is_not_positive():
    """MEM-2. A legacy 'completed' row whose verification block lists no
    verified step is not evidence of achievement."""
    ep = _episode("m1", ["succeeded"])
    assert episode_achievement(ep) is not Achievement.ACHIEVED


def test_mem_2_legacy_row_with_contradictory_failed_list_is_not_positive():
    """MEM-2. Fail closed on any negative signal, including one that
    contradicts the plan statuses."""
    ep = _episode("m2", ["succeeded"], verification={"passed": [0], "failed": [0]})
    assert episode_achievement(ep) is not Achievement.ACHIEVED


def test_mem_3_stored_label_cannot_override_recorded_outcomes():
    """MEM-1. Promotion re-derives from the episode's own recorded plan and
    per-step outcomes; a stored 'achieved' never outranks them."""
    ep = _episode("m3", ["succeeded"], verification={"passed": [0]},
                  achievement="achieved", step_outcomes=["0:unverifiable"])
    assert episode_achievement(ep) is not Achievement.ACHIEVED


def test_mem_4_canonical_achieved_episode_is_positive():
    """MEM-1 (holds on ref)."""
    ep = _episode("m4", ["succeeded"], verification={"passed": [0]},
                  achievement="achieved", step_outcomes=["0:succeeded"])
    assert episode_achievement(ep) is Achievement.ACHIEVED


def test_mem_5_no_execution_evidence_yields_no_negative_observation():
    """MEM-3. A failure whose only record is `not_executed` (skipped, refused
    before execution, interrupted) is not an observation about the capability."""
    ep = _episode("m5", ["failed"], outcome="failed",
                  failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                             "error": "refusing to execute a mutation ...",
                             "category": "not_executed"}])
    d = classify_guidance(ep)
    assert d.allow_positive is False
    assert d.allow_negative_observation is False
    assert d.allow_permission_belief is False


def test_mem_6_execution_failure_stays_a_negative_observation():
    """MEM-3 (holds on ref)."""
    ep = _episode("m6", ["failed"], outcome="failed",
                  failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                             "error": "boom", "category": "execution"}])
    d = classify_guidance(ep)
    assert d.allow_negative_observation is True
    assert d.allow_permission_belief is False


def test_mem_7_permission_claim_requires_a_denial_decision():
    """MEM-4 (holds on ref)."""
    ep = _episode("m7", ["failed"], outcome="failed",
                  failures=[{"step": 0, "error": "operation not permitted by upstream",
                             "category": "execution"}])
    assert classify_guidance(ep).allow_permission_belief is False
    ep.authorization = {"denials": [{"scope": "filesystem:read", "reason": "outside boundary"}]}
    assert classify_guidance(ep).allow_permission_belief is True


def test_mem_8_later_verified_success_supersedes_an_earlier_avoid():
    """MEM-5. Newest evidence wins per subject; the superseded entry leaves
    the ACTIVE view only - both episodes stay in history."""
    from arion.memory.guidance import DeterministicMemoryGuidance

    old = _episode("m8-old", ["failed"], outcome="failed", verification={"failed": [0]},
                   created_at="2026-01-01T00:00:00+00:00",
                   failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                              "error": "boom", "category": "execution"}])
    new = _episode("m8-new", ["succeeded"], verification={"passed": [0]},
                   created_at="2026-02-01T00:00:00+00:00")
    active = [g for g in DeterministicMemoryGuidance().build([old, new], [])
              if g.resource == "audit.log"]
    assert [g.category for g in active] == ["prefer"]


def test_mem_8_newer_failure_supersedes_an_older_success():
    """MEM-5 (positive control)."""
    from arion.memory.guidance import DeterministicMemoryGuidance

    old = _episode("m9-old", ["succeeded"], verification={"passed": [0]},
                   created_at="2026-01-01T00:00:00+00:00")
    new = _episode("m9-new", ["failed"], outcome="failed", verification={"failed": [0]},
                   created_at="2026-02-01T00:00:00+00:00",
                   failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                              "error": "boom", "category": "execution"}])
    active = [g for g in DeterministicMemoryGuidance().build([old, new], [])
              if g.resource == "audit.log"]
    assert [g.category for g in active] == ["avoid"]


# --------------------------------------------------------------------------- #
# EVT — audit vocabulary
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("kind", ["task.outcome", "step.recovered"])
def test_evt_1_contract_event_kinds_are_registered(kind):
    """EVT-1. Both kinds must exist in the closed EVENT_KINDS tuple before the
    engine emits them (`task.outcome` only on Agent 3's tree, `step.recovered`
    only on PR #31)."""
    assert kind in EVENT_KINDS
