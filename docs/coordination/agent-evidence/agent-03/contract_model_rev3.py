"""Agent 3 - contract model revision 3 (Issue #61 addendum, 2026-12-05).

Revision 2 (`contract_model.py`, PR #60 report commit e8aefe4) is unchanged and
remains the published artifact Agent 10 reproduced. This file is the DELTA that
answers Agent 10's round-4 challenge (`3a9ff79`, PR #48) and Agent 22's
verification counterexamples (PR #57). It imports revision 2 and adds:

  * attempt identity            EXEC-1..3 restated over `result_attempt` /
                                `verification_attempt` (Agent 10 N03, N04, P01, P02)
  * authorization state         `awaiting_approval` and optional denial as
                                first-class facts (N05, N15; Agent 15 R4-15-4/5)
  * approval facts              F07b resource-role binding and the legacy
                                primary-only rule (N06, P04; Agent 19 F19-9)
  * conflict output             `conflicts` per step, not only a derived outcome (N07)
  * label precedence            an open recovery obligation owns the task label (N09, N14)
  * malformed observations      non-integer `status`, `ok`/`success` envelopes,
                                `http_status_ok` bounds (N12, P06; Agent 22 I45-A22-3)

No vocabulary changes: the seven StepOutcome values, the five Achievement
values and the four Episode.outcome values are revision 2's.

    python3 contract_model_rev3.py OUT_DIR      # writes decision_table_rev3.{md,json}
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from contract_model import (  # noqa: E402
    ACHIEVEMENTS, AUTHORITATIVE_AUTHORITIES, CLAIMS, EPISODE_LABELS,
    KNOWN_POLICIES, POSTCONDITIONS, REQUIRED_WORK_BUDGET, STEP_OUTCOMES,
    UNCERTAIN_MUTATIONS, StepFacts, _goal, _unsettled, active_view, is_required,
)

AUTHORIZATION_STATES = ("none", "denied", "awaiting_approval")


@dataclass(frozen=True)
class StepFacts3(StepFacts):
    """Revision 2's facts plus the six additions of the Issue #61 addendum."""
    current_attempt: object = None          # int; the attempt being decided
    result_attempt: object = None           # int; attempt the result belongs to
    verification_attempt: object = None     # int; attempt the verdict belongs to
    authorization_state: str = "none"       # none | denied | awaiting_approval
    declared_success: str = "absent"        # absent | true | false | other
    status_code_present: bool = False       # a "status" key exists in the observation
    policy_bounds_valid: bool = True        # http_status_ok min/max are ints in 200..299
    approval_required: bool = False         # the policy requires an approval
    approved_resource_roles: object = None  # ordered tuple of (role, kind, value)
    attempted_resource_roles: object = None  # ordered tuple the step would execute on
    approval_legacy_primary_only: bool = False  # the record names only the primary role


# --------------------------------------------------------------------------- #
# Approval binding (F07b)
# --------------------------------------------------------------------------- #

def approval_valid(f: StepFacts3) -> bool:
    """F07b: an approval authorizes exactly the ordered resource-role set it bound.

    * No approval record -> not valid (a fresh approval is required).
    * Full record -> valid iff the ordered role tuples are equal. Order and
      role identity are part of the binding; a set comparison is not enough.
    * Legacy primary-only record -> valid iff the step declares exactly ONE
      role and that role equals the recorded primary. A legacy record never
      authorizes a multi-role action, whatever its params digest says.
    Optionality is not an input.
    """
    approved, attempted = f.approved_resource_roles, f.attempted_resource_roles
    if approved is None or attempted is None:
        return False
    if f.approval_legacy_primary_only:
        return len(attempted) == 1 and tuple(attempted) == tuple(approved)[:1]
    return tuple(approved) == tuple(attempted)


def awaiting_approval(f: StepFacts3) -> bool:
    """True when this step is durably waiting for an approval decision."""
    if f.authorization_state == "awaiting_approval":
        return True
    return bool(f.approval_required and not approval_valid(f))


# --------------------------------------------------------------------------- #
# Step decision
# --------------------------------------------------------------------------- #

def _unsettled3(f: StepFacts3) -> bool:
    """IN-DOUBT-3 (rev 3): an unsettled mutation attempt is ALWAYS in doubt.

    Revision 2 scoped this to non-replay-safe work (D-9). Agent 1's C-8 defines
    "explicitly replay-safe" as `retry_safe ∧ idempotent ∧ side_effects ∈
    {none, read_only}`, and no mutation is effect-free, so a mutating step is
    never explicitly replay-safe and C-7's "non-retry-safe" qualifier is
    satisfied for every mutation. D-9 survives only for a NON-mutating action
    that carries an unsettled mutation entry (vacuous in a well-formed ledger).
    A fact set that claims both `mutating` and `explicitly_replay_safe=True`
    is inconsistent and fails closed.
    """
    if f.last_mutation not in UNCERTAIN_MUTATIONS:
        return False
    if f.mutating:
        return True
    return f.explicitly_replay_safe is not True


def _attempt_current(f: StepFacts3) -> bool:
    """EXEC-1..3 (rev 3): the result and the verdict belong to THIS attempt."""
    if f.current_attempt is None:
        return False           # no attempt identity: nothing can be correlated
    return (f.result_attempt == f.current_attempt
            and f.verification_attempt == f.current_attempt)


def _derive3(f: StepFacts3) -> str:
    if awaiting_approval(f):
        return "not_run"                       # never executed; the wait is explicit
    if f.status == "pending":
        return "not_run"
    if f.status == "running":
        if f.explicitly_replay_safe is True:
            return "not_run"
        if not (f.attempts >= 1 or f.execution_evidence) and f.last_mutation is None \
                and not f.result_present:
            return "not_run"
        return "in_doubt"
    if f.status == "skipped":
        return "skipped"
    if f.status == "succeeded":
        if _unsettled3(f):
            return "in_doubt"
        ran = f.attempts >= 1 or f.execution_evidence
        if not ran and not f.result_present:
            return "not_run"
        if not ran or not f.result_present:
            return "unverifiable"
        if f.declared_ok in ("false", "other"):
            return "failed"                    # V-AUTH-2: any ok that is not True
        if f.declared_success in ("false", "other"):
            return "failed"                    # V-AUTH-2e: success envelope
        code = f.status_code
        if isinstance(code, int) and not isinstance(code, bool):
            if not 200 <= code < 300:
                return "failed"                # V-AUTH-2b: any capability
        elif f.status_code_present:
            return "unverifiable"              # V-AUTH-2d: malformed status
        if f.error_shaped:
            return "failed"                    # V-AUTH-2c
        if f.conflicting_observation:
            return "unverifiable"              # OBS-1
        if f.policy not in KNOWN_POLICIES or not f.policy_checks_something:
            return "unverifiable"              # V-AUTH-1, V-AUTH-1b
        if f.policy == "http_status_ok" and (not f.status_code_present or not f.policy_bounds_valid):
            return "unverifiable"              # the policy's subject is missing / malformed
        if not _attempt_current(f):
            return "unverifiable"              # EXEC-3: no verdict for this attempt
        if f.verification_passed is False:
            return "failed"
        if f.verification_passed is None:
            return "unverifiable"
        if f.authority not in AUTHORITATIVE_AUTHORITIES:
            return "unverifiable"              # V-AUTH-4
        if f.mutating and not f.author_declared:
            return "unverifiable"              # V-AUTH-3 (C-3)
        return "succeeded"
    # status == failed
    if f.denial_event or f.authorization_state == "denied":
        return "denied"                        # DENY-1
    if _unsettled3(f):
        return "in_doubt"
    if f.recovered == "in_doubt":
        return "in_doubt"
    if not (f.attempts >= 1 or f.execution_evidence or f.result_present):
        return "not_run"
    return "failed"


def step_outcome(f: StepFacts3) -> str:
    """V-AUTH-5 unchanged: the persisted label may only take away."""
    derived = _derive3(f)
    label = f.persisted_outcome
    if not isinstance(label, str) or label not in STEP_OUTCOMES or label == derived:
        return derived
    if derived == "in_doubt" or label == "in_doubt":
        return "in_doubt"
    if derived == "succeeded":
        return "unverifiable"
    return derived


def label_conflict(f: StepFacts3) -> bool:
    label = f.persisted_outcome
    return label is not None and label != step_outcome(f)


def recovery_open(steps: list[StepFacts3]) -> bool:
    return any(step_outcome(f) == "in_doubt" for f in steps)


def conflicts(steps: list[StepFacts3]) -> list[int]:
    """OBS-1 (rev 3): the conflict is an output, not only a derived outcome."""
    return [f.index for f in steps if f.conflicting_observation]


# --------------------------------------------------------------------------- #
# Task, goal, episode, memory
# --------------------------------------------------------------------------- #

def task_verdict(steps: list[StepFacts3]) -> dict:
    outcomes = {f.index: step_outcome(f) for f in steps}
    required = [f for f in steps if is_required(f)]
    optional = [f for f in steps if not is_required(f)]
    req_outcomes = [outcomes[f.index] for f in required]
    if not required:
        achievement, reason = "not_achieved", "the plan declares no required work"
    elif all(o == "succeeded" for o in req_outcomes):
        achievement, reason = "achieved", "every required step succeeded"
    elif "in_doubt" in req_outcomes:
        achievement, reason = "in_doubt", "a required step's effect is unknown"
    elif "unverifiable" in req_outcomes:
        achievement, reason = "unverified", "a required step was not established"
    elif "succeeded" in req_outcomes:
        achievement, reason = "partial", "some required work succeeded, some did not"
    else:
        achievement, reason = "not_achieved", "no required work succeeded"
    provisional = (any(awaiting_approval(f) for f in steps) and bool(required)
                   and "in_doubt" not in req_outcomes
                   and not any(outcomes[f.index] != "succeeded" and not awaiting_approval(f)
                               for f in required))
    if provisional:
        # A pending approval decision is not a verdict. UNVERIFIED can never be
        # mistaken for success; the value is never persisted or emitted.
        achievement = "unverified"
        reason = "an approval decision is pending; the verdict is provisional"
    return {
        "achievement": achievement,
        "achieved": achievement == "achieved",
        "provisional": provisional,
        "reason": reason,
        "outcomes": outcomes,
        "required": [f.index for f in required],
        "blocking": [f.index for f in required if outcomes[f.index] != "succeeded"],
        # a required step that is WAITING for an approval is not a failure yet
        "blocking_terminal": [f.index for f in required
                              if outcomes[f.index] != "succeeded" and not awaiting_approval(f)],
        "optional_not_done": [f.index for f in optional if outcomes[f.index] != "succeeded"],
        "optional_in_doubt": [f.index for f in optional if outcomes[f.index] == "in_doubt"],
        "optional_denied": [f.index for f in optional if outcomes[f.index] == "denied"],
        "awaiting_approval": [f.index for f in steps if awaiting_approval(f)],
        "conflicts": conflicts(steps),
        "recovery_open": recovery_open(steps),
        "label_conflicts": [f.index for f in steps if label_conflict(f)],
    }


def task_terminal(steps: list[StepFacts3]) -> dict:
    """TASK-8/9 (rev 3): label precedence under an open fence or a pending approval.

    1. no required work                  -> terminal FAILED (TASK-1)
    2. a REQUIRED in-doubt step          -> terminal FAILED (Agent 1's C-8)
    3. a required step already refused or
       unsuccessful (not waiting)        -> terminal FAILED; a pending approval
                                            cannot rescue it and is closed EXPIRED
    4. any step awaiting approval        -> non-terminal `awaiting_approval`
    5. achieved + optional in doubt      -> non-terminal `fenced`
    6. achieved                          -> COMPLETED
    """
    v = task_verdict(steps)
    req_in_doubt = any(v["outcomes"][i] == "in_doubt" for i in v["required"])
    if not v["required"] or req_in_doubt or v["blocking_terminal"]:
        status, event = "failed", "task.failed"
    elif v["awaiting_approval"]:
        status, event = "awaiting_approval", None
    elif v["achieved"] and v["recovery_open"]:
        status, event = "fenced", None
    elif v["achieved"]:
        status, event = "completed", "task.completed"
    else:
        status, event = "failed", "task.failed"
    detail = dict(v)
    # a terminal task may not leave a live approval request behind (DENY-4)
    detail["expire_approvals"] = v["awaiting_approval"] if status == "failed" else []
    return {"status": status, "event": event, "detail": detail}


def goal_decision(steps: list[StepFacts3], prior_unsuccessful: int = 0,
                  budget: int = REQUIRED_WORK_BUDGET,
                  postcondition: str = "unknown") -> dict:
    v = task_verdict(steps)
    outcomes = v["outcomes"]
    req = [outcomes[i] for i in v["required"]]
    if v["recovery_open"]:
        return _goal("recovery_required", "blocked", "recovery_required", v, postcondition)
    if "denied" in req:
        return _goal("authorization_denied", "blocked", "authorization_denied", v, postcondition)
    if "skipped" in req:
        return _goal("skipped_work", "blocked", "work_skipped", v, postcondition)
    if task_terminal(steps)["status"] == "awaiting_approval":
        return _goal("approval_pending", "blocked", "approval_pending", v, postcondition)
    if v["achieved"]:
        if postcondition == "satisfied":
            return _goal("complete", "completed", None, v, postcondition)
        if postcondition == "unknown":
            return _goal("verify_postcondition", "active", None, v, postcondition)
        blocker = "postcondition_unsatisfied"
    else:
        blocker = {"failed": "required_work_failed",
                   "unverifiable": "required_work_unverified",
                   "not_run": "required_work_not_executed"}.get(
                       next((o for o in req if o != "succeeded"), "failed"),
                       "required_work_failed")
    if prior_unsuccessful + 1 >= budget:
        return _goal("blocked", "blocked", blocker, v, postcondition)
    return _goal("replan", "active", None, v, postcondition)


def episode_label(steps: list[StepFacts3], mid_execution_resume: bool = False) -> str | None:
    """TASK-9 (rev 3): the fence owns the label; a pending approval writes none."""
    t = task_terminal(steps)
    v = t["detail"]
    if t["status"] in ("fenced", "awaiting_approval"):
        return None
    if t["status"] == "completed":
        return "recovered" if mid_execution_resume else "completed"
    req = [v["outcomes"][i] for i in v["required"]]
    if "in_doubt" in req:
        return "failed"              # never `denied`: the fence is why it failed
    if "denied" in req:
        return "denied"
    return "failed"


def memory_decisions(steps: list[StepFacts3]) -> dict:
    """MEM-3/4/6/10 (rev 3): a denial is a permission fact about its subject,
    required or optional; a fenced or waiting task teaches nothing."""
    v = task_verdict(steps)
    if task_terminal(steps)["status"] in ("fenced", "awaiting_approval"):
        return {"positive": [], "negative": [], "permission": []}
    positive = [f.subject for f in steps
                if is_required(f) and step_outcome(f) == "succeeded"] if v["achieved"] else []
    negative = [f.subject for f in steps if step_outcome(f) == "failed"]
    permission = [f.subject for f in steps if step_outcome(f) == "denied"]
    return {"positive": positive, "negative": negative, "permission": permission}


def subject_claims(steps: list[StepFacts3]) -> dict[str, str]:
    mem = memory_decisions(steps)
    claims = {f.subject: "none" for f in steps}
    for subject in mem["negative"]:
        claims[subject] = "avoid"
    for subject in mem["permission"]:
        claims[subject] = "denied"
    for subject in mem["positive"]:
        claims[subject] = "prefer"
    return claims


# --------------------------------------------------------------------------- #
# Rows
# --------------------------------------------------------------------------- #

def _base(index: int, required: bool, subject: str | None = None) -> dict:
    return {"index": index, "required": required,
            "subject": subject or f"cap{index}/act|res{index}"}


def _nominal(outcome: str, index: int, required: bool) -> StepFacts3:
    """A step whose facts produce `outcome` under revision 3."""
    base = _base(index, required)
    ok = dict(status="succeeded", attempts=1, result_present=True, execution_evidence=True,
              verification_passed=True, current_attempt=1, result_attempt=1,
              verification_attempt=1, **base)
    if outcome == "succeeded":
        return StepFacts3(**ok)
    if outcome == "skipped":
        return StepFacts3(status="skipped", **base)
    if outcome == "failed":
        return StepFacts3(status="failed", attempts=1, execution_evidence=True, **base)
    if outcome == "denied":
        return StepFacts3(status="failed", denial_event=True, authorization_state="denied", **base)
    if outcome == "unverifiable":
        return StepFacts3(policy="totally_unknown", **ok)
    if outcome == "not_run":
        return StepFacts3(status="failed", **base)
    if outcome == "in_doubt":
        return StepFacts3(status="failed", attempts=1, execution_evidence=True,
                          last_mutation="attempted", **base)
    if outcome == "running_undeclared":
        return StepFacts3(status="running", attempts=1, **base)
    if outcome == "running_declared":
        return StepFacts3(status="running", attempts=1, explicitly_replay_safe=True, **base)
    if outcome == "running_undispatched":
        return StepFacts3(status="running", **base)
    if outcome == "conflict":
        return StepFacts3(conflicting_observation=True, **ok)
    if outcome == "awaiting":
        return StepFacts3(status="pending", authorization_state="awaiting_approval", **base)
    raise ValueError(outcome)


REQUIRED_CASES: dict[str, list[str]] = {
    "R1 all required succeeded": ["succeeded"],
    "R2 required succeeded + failed": ["succeeded", "failed"],
    "R3 required succeeded + skipped": ["succeeded", "skipped"],
    "R4 required failed": ["failed"],
    "R5 required skipped": ["skipped"],
    "R6 required denied": ["denied"],
    "R7 required succeeded + unverifiable": ["succeeded", "unverifiable"],
    "R8 required not run": ["not_run"],
    "R9 required in doubt": ["in_doubt"],
    "R10 required running (undeclared)": ["running_undeclared"],
    "R11 required running (declared replay-safe)": ["running_declared"],
    "R12 no required step": [],
    "R13 required failed + unverifiable": ["failed", "unverifiable"],
    "R14 required succeeded + in doubt": ["succeeded", "in_doubt"],
}
OPTIONAL_CASES: dict[str, list[str]] = {
    "O0 no optional step": [],
    "O1 optional succeeded": ["succeeded"],
    "O2 optional skipped": ["skipped"],
    "O3 optional failed": ["failed"],
    "O4 optional denied": ["denied"],
    "O5 optional unverifiable": ["unverifiable"],
    "O6 optional in doubt": ["in_doubt"],
    "O7 optional running (undeclared)": ["running_undeclared"],
    "O8 optional awaiting approval": ["awaiting"],
    "O9 optional conflicting observations": ["conflict"],
}


def build_steps(req: list[str], opt: list[str]) -> list[StepFacts3]:
    steps = [_nominal(o, i, True) for i, o in enumerate(req)]
    steps += [_nominal(o, 100 + i, False) for i, o in enumerate(opt)]
    return steps


def decision_rows() -> list[dict]:
    rows = []
    for rname, req in REQUIRED_CASES.items():
        for oname, opt in OPTIONAL_CASES.items():
            steps = build_steps(req, opt)
            term = task_terminal(steps)
            goal = goal_decision(steps, postcondition="satisfied")
            mem = memory_decisions(steps)
            d = term["detail"]
            rows.append({
                "required": rname, "optional": oname,
                "outcomes": {f.index: step_outcome(f) for f in steps},
                "achievement": d["achievement"],
                "task_status": term["status"], "event": term["event"],
                "goal_action": goal["next_action"], "goal_state": goal["state"],
                "blocker": goal["blocker"],
                "episode": episode_label(steps),
                "positive": mem["positive"], "negative": mem["negative"],
                "permission": mem["permission"],
                "conflicts": d["conflicts"], "optional_denied": d["optional_denied"],
                "awaiting_approval": d["awaiting_approval"],
            })
    return rows


def step_rows() -> list[dict]:
    """One row per step shape, including the Issue #61 counterexample families."""
    ok = dict(status="succeeded", attempts=1, result_present=True, execution_evidence=True,
              verification_passed=True, current_attempt=1, result_attempt=1,
              verification_attempt=1)
    rows: list[tuple[str, StepFacts3, str]] = [
        ("S01 executed, verdict on this attempt", StepFacts3(**ok), "succeeded"),
        ("S02 stale verdict: attempt 1 verified, attempt 2 produced none (N03)",
         StepFacts3(**{**ok, "attempts": 2, "current_attempt": 2, "result_attempt": 2,
                       "verification_attempt": 1}), "unverifiable"),
        ("S03 stale result: attempt 1 result reused on attempt 2 (N04)",
         StepFacts3(**{**ok, "attempts": 2, "current_attempt": 2, "result_attempt": 1,
                       "verification_attempt": 2}), "unverifiable"),
        ("S04 legacy row: no attempt identity at all",
         StepFacts3(**{**ok, "current_attempt": None, "result_attempt": None,
                       "verification_attempt": None}), "unverifiable"),
        ("S05 no verification event on this attempt",
         StepFacts3(**{**ok, "verification_passed": None}), "unverifiable"),
        ("S06 verification.failed on this attempt",
         StepFacts3(**{**ok, "verification_passed": False}), "failed"),
        ("S07 ok is False", StepFacts3(**{**ok, "declared_ok": "false"}), "failed"),
        ("S08 ok is 0 / 'false' (not exactly True)",
         StepFacts3(**{**ok, "declared_ok": "other"}), "failed"),
        ("S09 success envelope is False", StepFacts3(**{**ok, "declared_success": "false"}), "failed"),
        ("S10 integer status 500 under a shape policy",
         StepFacts3(**{**ok, "status_code": 500, "status_code_present": True}), "failed"),
        ("S11 integer status 302 for a non-url capability",
         StepFacts3(**{**ok, "status_code": 302, "status_code_present": True}), "failed"),
        ("S12 status is the bool True (N12)",
         StepFacts3(**{**ok, "status_code": True, "status_code_present": True}), "unverifiable"),
        ("S13 status is the string '200'",
         StepFacts3(**{**ok, "status_code": "200", "status_code_present": True}), "unverifiable"),
        ("S14 status is null", StepFacts3(**{**ok, "status_code": None, "status_code_present": True}),
         "unverifiable"),
        ("S15 error-shaped observation", StepFacts3(**{**ok, "error_shaped": True}), "failed"),
        ("S16 conflicting observations", StepFacts3(**{**ok, "conflicting_observation": True}),
         "unverifiable"),
        ("S17 unknown policy", StepFacts3(**{**ok, "policy": "totally_unknown"}), "unverifiable"),
        ("S18 schema_keys with no usable keys",
         StepFacts3(**{**ok, "policy": "schema_keys", "policy_checks_something": False}),
         "unverifiable"),
        ("S19 http_status_ok, status absent",
         StepFacts3(**{**ok, "policy": "http_status_ok"}), "unverifiable"),
        ("S20 http_status_ok, bounds widened, status 500 (C-4 wins)",
         StepFacts3(**{**ok, "policy": "http_status_ok", "status_code": 500,
                       "status_code_present": True, "policy_bounds_valid": False}),
         "failed"),
        ("S20b http_status_ok, bounds widened to 200..599, status 204",
         StepFacts3(**{**ok, "policy": "http_status_ok", "status_code": 204,
                       "status_code_present": True, "policy_bounds_valid": False}),
         "unverifiable"),
        ("S20c http_status_ok, min is the bool False, status 200",
         StepFacts3(**{**ok, "policy": "http_status_ok", "status_code": 200,
                       "status_code_present": True, "policy_bounds_valid": False}),
         "unverifiable"),
        ("S21 http_status_ok, status 200",
         StepFacts3(**{**ok, "policy": "http_status_ok", "status_code": 200,
                       "status_code_present": True}), "succeeded"),
        ("S22 mutating, policy not author-declared",
         StepFacts3(**{**ok, "mutating": True, "author_declared": False}), "unverifiable"),
        ("S23 authority historical_default",
         StepFacts3(**{**ok, "authority": "historical_default"}), "unverifiable"),
        ("S24 unsettled mutation on a succeeded row",
         StepFacts3(**{**ok, "last_mutation": "attempted", "mutating": True}), "in_doubt"),
        ("S24b unsettled mutation, replay-safe claimed on a MUTATING row (inconsistent facts)",
         StepFacts3(**{**ok, "last_mutation": "attempted", "mutating": True,
                       "explicitly_replay_safe": True}), "in_doubt"),
        ("S24c unsettled mutation entry on a NON-mutating replay-safe row (D-9)",
         StepFacts3(**{**ok, "last_mutation": "attempted", "explicitly_replay_safe": True}),
         "succeeded"),
        ("S25 settled mutation on a succeeded row",
         StepFacts3(**{**ok, "last_mutation": "succeeded", "mutating": True}), "succeeded"),
        ("S26 awaiting approval", _nominal("awaiting", 0, True), "not_run"),
        ("S27 denied by a step-correlated event",
         _nominal("denied", 0, True), "denied"),
        ("S28 failed row, error text only",
         _nominal("failed", 0, True), "failed"),
        ("S29 skipped", _nominal("skipped", 0, True), "skipped"),
        ("S30 running, undeclared", _nominal("running_undeclared", 0, True), "in_doubt"),
        ("S31 running, declared replay-safe", _nominal("running_declared", 0, True), "not_run"),
        ("S32 running, never dispatched", _nominal("running_undispatched", 0, True), "not_run"),
        ("S33 label 'succeeded' on a skipped row",
         StepFacts3(status="skipped", persisted_outcome="succeeded"), "skipped"),
        ("S34 label 'succeeded' on a failed row",
         StepFacts3(status="failed", attempts=2, execution_evidence=True,
                    persisted_outcome="succeeded"), "failed"),
        ("S35 label 'succeeded' with zero attempts",
         StepFacts3(status="succeeded", persisted_outcome="succeeded"), "not_run"),
    ]
    out = []
    for name, f, expected in rows:
        got = step_outcome(f)
        out.append({"shape": name, "status": f.status, "attempts": f.attempts,
                    "result_present": f.result_present,
                    "verification_passed": f.verification_passed,
                    "current_attempt": f.current_attempt,
                    "result_attempt": f.result_attempt,
                    "verification_attempt": f.verification_attempt,
                    "authorization_state": f.authorization_state,
                    "outcome": got, "expected": expected, "agrees": got == expected})
    return out


def approval_rows() -> list[dict]:
    """F07b: the approval must bind the ordered, complete resource-role set."""
    A = (("source", "filesystem:path", "a.txt"), ("dest", "filesystem:path", "A.txt"))
    B = (("source", "filesystem:path", "a.txt"), ("dest", "filesystem:path", "B.txt"))
    swapped = (("dest", "filesystem:path", "A.txt"), ("source", "filesystem:path", "a.txt"))
    one = (("path", "filesystem:path", "A.txt"),)
    cases = [
        ("A01 no approval record, approval required", None, A, False, "awaiting"),
        ("A02 approved A, executes A (positive control)", A, A, False, "valid"),
        ("A03 approved A, retargeted to B", A, B, False, "awaiting"),
        ("A04 approved A, roles swapped", A, swapped, False, "awaiting"),
        ("A05 approved A, dest role dropped", A, A[:1], False, "awaiting"),
        ("A06 legacy primary-only, single-role step, same value", one, one, True, "valid"),
        ("A07 legacy primary-only, single-role step, other value", one,
         (("path", "filesystem:path", "B.txt"),), True, "awaiting"),
        ("A08 legacy primary-only, two-role step", A[:1], A, True, "awaiting"),
        ("A09 no approval required, no record", None, A, False, "not_required"),
    ]
    rows = []
    for name, approved, attempted, legacy, expected in cases:
        f = StepFacts3(status="pending", approval_required=approved is not None or expected == "awaiting",
                       approved_resource_roles=approved, attempted_resource_roles=attempted,
                       approval_legacy_primary_only=legacy)
        if expected == "not_required":
            f = StepFacts3(status="pending", approval_required=False,
                           attempted_resource_roles=attempted)
        rows.append({"case": name, "approved": approved, "attempted": attempted,
                     "legacy_primary_only": legacy, "approval_valid": approval_valid(f),
                     "awaiting_approval": awaiting_approval(f), "expected": expected,
                     "agrees": (("valid" if approval_valid(f) else
                                 "awaiting" if awaiting_approval(f) else "not_required")
                                == expected)})
    return rows


def authorization_rows() -> list[dict]:
    """Optional denial and awaiting approval: explicit at every layer."""
    rows = []
    cases = [
        ("Z01 required succeeded + optional denied", ["succeeded"], ["denied"]),
        ("Z02 required succeeded + optional awaiting", ["succeeded"], ["awaiting"]),
        ("Z03 required denied", ["denied"], []),
        ("Z04 required denied + required in doubt", ["denied", "in_doubt"], []),
        ("Z05 required succeeded + optional in doubt", ["succeeded"], ["in_doubt"]),
        ("Z06 required failed + optional in doubt", ["failed"], ["in_doubt"]),
        ("Z07 required succeeded + optional conflict", ["succeeded"], ["conflict"]),
        ("Z08 required conflict", ["conflict"], []),
        ("Z09 required denied + optional awaiting", ["denied"], ["awaiting"]),
        ("Z10 required succeeded + required awaiting", ["succeeded", "awaiting"], []),
        ("Z11 no required work + optional awaiting", [], ["awaiting"]),
    ]
    for name, req, opt in cases:
        steps = build_steps(req, opt)
        term = task_terminal(steps)
        d = term["detail"]
        goal = goal_decision(steps, postcondition="satisfied")
        mem = memory_decisions(steps)
        rows.append({"case": name, "outcomes": d["outcomes"], "achievement": d["achievement"],
                     "task_status": term["status"], "event": term["event"],
                     "episode": episode_label(steps), "goal_action": goal["next_action"],
                     "goal_state": goal["state"], "blocker": goal["blocker"],
                     "positive": mem["positive"], "negative": mem["negative"],
                     "permission": mem["permission"], "conflicts": d["conflicts"],
                     "optional_denied": d["optional_denied"],
                     "awaiting_approval": d["awaiting_approval"]})
    return rows


def bounded_rows() -> list[dict]:
    rows = []
    for outcome in ("failed", "unverifiable", "not_run"):
        for prior in (0, 1, 2):
            g = goal_decision([_nominal(outcome, 0, True)], prior_unsuccessful=prior)
            rows.append({"blocking_outcome": outcome, "prior_unsuccessful": prior, **g})
    for prior in (0, 1, 2):
        g = goal_decision([_nominal("succeeded", 0, True)], prior_unsuccessful=prior,
                          postcondition="unsatisfied")
        rows.append({"blocking_outcome": "postcondition_unsatisfied",
                     "prior_unsuccessful": prior, **g})
    return rows


def postcondition_rows() -> list[dict]:
    rows = []
    for pc in POSTCONDITIONS:
        for prior in (0, 1):
            g = goal_decision([_nominal("succeeded", 0, True)], prior_unsuccessful=prior,
                              postcondition=pc)
            rows.append({"postcondition": pc, "prior_unsuccessful": prior, **g})
    return rows


def correction_rows() -> list[dict]:
    def ep(eid, subject, created, claim):
        return {"episode_id": eid, "subject": subject, "created_at": created, "claim": claim}

    s = "filesystem.read/read|notes.txt"
    cases = {
        "older failure, newer verified success": [
            ep("e1", s, "2026-01-01T00:00:00+00:00", "avoid"),
            ep("e2", s, "2026-02-01T00:00:00+00:00", "prefer")],
        "older success, newer failure": [
            ep("e1", s, "2026-01-01T00:00:00+00:00", "prefer"),
            ep("e2", s, "2026-02-01T00:00:00+00:00", "avoid")],
        "five newer failures after a success": [
            ep("e0", s, "2026-01-01T00:00:00+00:00", "prefer"),
            *[ep(f"f{i}", s, f"2026-02-0{i}T00:00:00+00:00", "avoid") for i in range(1, 6)]],
        "five older failures before a success": [
            *[ep(f"f{i}", s, f"2026-01-0{i}T00:00:00+00:00", "avoid") for i in range(1, 6)],
            ep("e6", s, "2026-02-01T00:00:00+00:00", "prefer")],
        "equal timestamps": [
            ep("a", s, "2026-01-01T00:00:00+00:00", "avoid"),
            ep("b", s, "2026-01-01T00:00:00+00:00", "prefer")],
        "newest evidence inconclusive": [
            ep("e1", s, "2026-01-01T00:00:00+00:00", "prefer"),
            ep("e2", s, "2026-02-01T00:00:00+00:00", "none")],
        "denial after a success (permission slot governs)": [
            ep("e1", s, "2026-01-01T00:00:00+00:00", "prefer"),
            ep("e2", s, "2026-02-01T00:00:00+00:00", "denied")],
        "verified success after a denial clears it": [
            ep("e1", s, "2026-01-01T00:00:00+00:00", "denied"),
            ep("e2", s, "2026-02-01T00:00:00+00:00", "prefer")],
        "different subjects do not interact": [
            ep("e1", "filesystem.read/read|a.txt", "2026-01-01T00:00:00+00:00", "avoid"),
            ep("e2", "filesystem.read/read|b.txt", "2026-02-01T00:00:00+00:00", "prefer")],
    }
    return [{"case": name, "history": len(h), "active": active_view(h)}
            for name, h in cases.items()]


def _cell(text: object) -> str:
    return str(text).replace("|", "\\|")


def _fmt(value: object) -> str:
    if value is None:
        return "-"
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value) or "-"
    return str(value)


def render_markdown() -> str:
    out = ["# Decision table, contract model revision 3 (generated by contract_model_rev3.py)",
           "",
           "Goal columns assume the goal postcondition is `satisfied` unless stated.",
           "`p` counts permission claims; a denial is a permission fact whether the step is required or optional.",
           "",
           "## 1. Task / goal / achievement / memory",
           "",
           "| required | optional | step outcomes | achievement | task status | event | goal next_action | goal state | blocker | episode | memory + / - / p | conflicts | optional denied | awaiting |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in decision_rows():
        outcomes = ", ".join(f"{i}:{o}" for i, o in sorted(r["outcomes"].items())) or "-"
        mem = f"+{len(r['positive'])} / -{len(r['negative'])} / p{len(r['permission'])}"
        out.append(f"| {r['required']} | {r['optional']} | {outcomes} | {r['achievement']} | "
                   f"{r['task_status']} | {r['event'] or '-'} | {r['goal_action']} | "
                   f"{r['goal_state']} | {r['blocker'] or '-'} | {r['episode'] or '-'} | {mem} | "
                   f"{_fmt(r['conflicts'])} | {_fmt(r['optional_denied'])} | "
                   f"{_fmt(r['awaiting_approval'])} |")
    out += ["", "## 2. Step shapes", "",
            "| shape | status | attempts | result | verdict | cur/result/verdict attempt | authorization | outcome | expected | agrees |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in step_rows():
        attempts = (f"{r['current_attempt']}/{r['result_attempt']}/{r['verification_attempt']}")
        out.append(f"| {r['shape']} | {r['status']} | {r['attempts']} | {r['result_present']} | "
                   f"{r['verification_passed']} | {attempts} | {r['authorization_state']} | "
                   f"{r['outcome']} | {r['expected']} | {r['agrees']} |")
    out += ["", "## 3. Approval binding (F07b)", "",
            "| case | approved roles | attempted roles | legacy primary-only | valid | awaiting | expected | agrees |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in approval_rows():
        out.append(f"| {r['case']} | {_cell(_fmt(r['approved']))} | {_cell(_fmt(r['attempted']))} | "
                   f"{r['legacy_primary_only']} | {r['approval_valid']} | {r['awaiting_approval']} | "
                   f"{r['expected']} | {r['agrees']} |")
    out += ["", "## 4. Authorization state and label precedence", "",
            "| case | step outcomes | achievement | task status | event | episode | goal next_action | goal state | blocker | memory + / - / p | conflicts | optional denied | awaiting |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in authorization_rows():
        outcomes = ", ".join(f"{i}:{o}" for i, o in sorted(r["outcomes"].items())) or "-"
        mem = f"+{len(r['positive'])} / -{len(r['negative'])} / p{len(r['permission'])}"
        out.append(f"| {r['case']} | {outcomes} | {r['achievement']} | {r['task_status']} | "
                   f"{r['event'] or '-'} | {r['episode'] or '-'} | {r['goal_action']} | "
                   f"{r['goal_state']} | {r['blocker'] or '-'} | {mem} | {_fmt(r['conflicts'])} | "
                   f"{_fmt(r['optional_denied'])} | {_fmt(r['awaiting_approval'])} |")
    out += ["", "## 5. Bounded policy for unsuccessful required work", "",
            "| blocking outcome | prior unsuccessful tasks | next_action | goal state | blocker | replan allowed | new task on a later run_goal |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in bounded_rows():
        out.append(f"| {r['blocking_outcome']} | {r['prior_unsuccessful']} | {r['next_action']} | "
                   f"{r['state']} | {r['blocker'] or '-'} | {r['replan_allowed']} | "
                   f"{r['new_task_on_repeat']} |")
    out += ["", "## 6. Goal postcondition (task achieved)", "",
            "| postcondition | prior unsuccessful tasks | next_action | goal state | blocker | replan allowed | new task on a later run_goal |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in postcondition_rows():
        out.append(f"| {r['postcondition']} | {r['prior_unsuccessful']} | {r['next_action']} | "
                   f"{r['state']} | {r['blocker'] or '-'} | {r['replan_allowed']} | "
                   f"{r['new_task_on_repeat']} |")
    out += ["", "## 7. Later-success correction (active view per subject)", "",
            "| case | episodes | active claims |", "| --- | --- | --- |"]
    for r in correction_rows():
        claims = "; ".join(
            f"{s} -> {v['effective'] or 'no claim'} "
            f"(achievability={v['achievability']}, permission={v['permission']}, {v['episode_id']})"
            for s, v in sorted(r["active"].items()))
        out.append(f"| {r['case']} | {r['history']} | {_cell(claims)} |")
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    out_dir = Path(argv[1]) if len(argv) > 1 else Path(".")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "decision_table_rev3.md").write_text(render_markdown(), encoding="utf-8")
    payload = {"decision_rows": decision_rows(), "step_rows": step_rows(),
               "approval_rows": approval_rows(), "authorization_rows": authorization_rows(),
               "bounded_rows": bounded_rows(), "postcondition_rows": postcondition_rows(),
               "correction_rows": correction_rows(),
               "required_work_budget": REQUIRED_WORK_BUDGET,
               "vocabulary": {"step_outcomes": STEP_OUTCOMES, "achievements": ACHIEVEMENTS,
                              "episode_labels": EPISODE_LABELS, "claims": CLAIMS,
                              "authorization_states": AUTHORIZATION_STATES}}
    (out_dir / "decision_table_rev3.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    disagree = [r["shape"] for r in payload["step_rows"] if not r["agrees"]]
    disagree += [r["case"] for r in payload["approval_rows"] if not r["agrees"]]
    print(f"rows: decision={len(payload['decision_rows'])} step={len(payload['step_rows'])} "
          f"approval={len(payload['approval_rows'])} authorization={len(payload['authorization_rows'])} "
          f"bounded={len(payload['bounded_rows'])} postcondition={len(payload['postcondition_rows'])} "
          f"correction={len(payload['correction_rows'])}")
    print(f"disagreements: {len(disagree)} {disagree}")
    return 1 if disagree else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
