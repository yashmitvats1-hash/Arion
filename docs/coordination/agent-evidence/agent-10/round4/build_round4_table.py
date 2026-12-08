"""Agent 10 (round 4) - independent re-run of the 27-row challenge against
Agent 3's *normative* contract, plus the six new counterexample families.

The subject under test is Agent 3's executable contract model
(`contract_model.py`, revision 2) published at report commit
`e8aefe4af5189c13c68242447e12accab02fde33` (PR #60). Nothing here imports
`arion`; nothing here edits the subject.

Each row is a set of durable FACTS plus the state the release blockers in
Issue #61 require. The row records what the contract model decides and whether
that meets the requirement. Rows tagged `gap` are the counterexamples: the
model's fact set cannot express the requirement, so the row is UNRESOLVED even
though the model is internally consistent.

Usage (from the repository root):

    git archive e8aefe4 docs/coordination/agent-evidence/agent-03 \
        | tar -x -C /tmp/a3r4
    AGENT3_MODEL_DIR=/tmp/a3r4/docs/coordination/agent-evidence/agent-03 \
        python3 docs/coordination/agent-evidence/agent-10/round4/build_round4_table.py \
        docs/coordination/agent-evidence/agent-10/round4

Writes `round4-table.json` and `round4-table.md` into the output directory and
prints the summary line. Exit code 0 when every non-gap row conforms.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_A3 = HERE.parents[1] / "agent-03"  # docs/coordination/agent-evidence/agent-03


def load_model() -> tuple[object, Path]:
    directory = Path(os.environ.get("AGENT3_MODEL_DIR", DEFAULT_A3)).expanduser().resolve()
    path = directory / "contract_model.py"
    if not path.is_file():
        raise SystemExit(
            f"contract model not found at {path}; set AGENT3_MODEL_DIR "
            "(extraction command is documented in the docstring)")
    spec = importlib.util.spec_from_file_location("agent3_contract_model", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["agent3_contract_model"] = module
    spec.loader.exec_module(module)
    return module, path


m, MODEL_PATH = load_model()
StepFacts = m.StepFacts

MODEL_SHA256 = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()

# --------------------------------------------------------------------------- #
# Fact builders
# --------------------------------------------------------------------------- #

OK = dict(status="succeeded", attempts=1, result_present=True,
          execution_evidence=True, verification_passed=True)


def ok(index: int = 0, subject: str | None = None, required: bool = True, **over):
    facts = dict(OK)
    facts.update(index=index, required=required,
                 subject=subject or f"cap{index}/act|res{index}")
    facts.update(over)
    return StepFacts(**facts)


def optional(index: int = 100, **over):
    return ok(index, required=False, **over)


def decide(steps, prior_unsuccessful: int = 0, postcondition: str = "unknown",
           budget: int | None = None):
    kwargs = {"prior_unsuccessful": prior_unsuccessful,
              "postcondition": postcondition}
    if budget is not None:
        kwargs["budget"] = budget
    verdict = m.task_verdict(steps)
    terminal = m.task_terminal(steps)
    goal = m.goal_decision(steps, **kwargs)
    memory = m.memory_decisions(steps)
    return {
        "outcomes": {str(k): v for k, v in sorted(verdict["outcomes"].items())},
        "achievement": verdict["achievement"],
        "achieved": verdict["achieved"],
        "recovery_open": verdict["recovery_open"],
        "label_conflicts": verdict["label_conflicts"],
        "task_status": terminal["status"],
        "task_event": terminal["event"],
        "goal_action": goal["next_action"],
        "goal_state": goal["state"],
        "blocker": goal["blocker"],
        "new_task_on_repeat": goal["new_task_on_repeat"],
        "episode": m.episode_label(steps),
        "memory_positive": memory["positive"],
        "memory_negative": memory["negative"],
        "memory_permission": memory["permission"],
        "claims": m.subject_claims(steps),
    }


DOWNSTREAM_KEYS = ("achievement", "achieved", "task_status", "task_event",
                   "goal_action", "goal_state", "blocker", "new_task_on_repeat",
                   "episode", "memory_positive", "memory_negative",
                   "memory_permission", "claims")


def downstream(decision: dict) -> dict:
    """The decision surface a caller/operator actually consumes."""
    return {k: decision[k] for k in DOWNSTREAM_KEYS}


def no_silent_positive(a) -> bool:
    return a["memory_positive"] == [] and not a["achieved"]


ROWS: list[dict] = []


def row(rid, timeline, focus, requirement, expected, fn, check, gap=False):
    ROWS.append({"id": rid, "timeline": timeline, "focus": focus,
                 "requirement": requirement, "expected": expected,
                 "fn": fn, "check": check, "gap": gap})


# --------------------------------------------------------------------------- #
# Part 1 - the 27 rows from round 2, re-expressed as contract facts
# --------------------------------------------------------------------------- #

row("R01", "required step executed and verified", "task/goal truth",
    "success needs execution, attempt, result and correlated verification",
    {"achievement": "achieved", "task_status": "completed",
     "goal_action": "complete", "episode": "completed"},
    lambda: decide([ok(0)], postcondition="satisfied"),
    lambda a: a["achieved"] and a["task_status"] == "completed"
    and a["goal_action"] == "complete" and a["episode"] == "completed")

row("R02", "required verified success + optional failure", "optional work",
    "optional failure must not erase verified required success",
    {"achievement": "achieved", "negative": 1},
    lambda: decide([ok(0), optional(100, status="failed", verification_passed=False)]),
    lambda a: a["achieved"] and len(a["memory_negative"]) == 1)

row("R03", "required verified success + optional skip", "optional work",
    "optional skip must not erase verified required success",
    {"achievement": "achieved", "memory_negative": []},
    lambda: decide([ok(0), optional(100, status="skipped", attempts=0,
                                    result_present=False,
                                    execution_evidence=False,
                                    verification_passed=None)]),
    lambda a: a["achieved"] and a["memory_negative"] == [])

row("R04", "required skipped", "goal terminality",
    "required skipped work must block, not complete",
    {"goal_action": "skipped_work", "blocker": "work_skipped"},
    lambda: decide([ok(0, status="skipped", attempts=0, result_present=False,
                       execution_evidence=False, verification_passed=None)]),
    lambda a: not a["achieved"] and a["goal_action"] == "skipped_work"
    and a["blocker"] == "work_skipped" and a["task_status"] == "failed")

row("R05", "required failed", "task/goal truth",
    "required failure must not be achieved",
    {"achievement": "not_achieved", "goal_action": "replan"},
    lambda: decide([ok(0, status="failed", verification_passed=False)]),
    lambda a: not a["achieved"] and a["achievement"] == "not_achieved"
    and a["goal_action"] == "replan")

row("R06", "required denied (step-correlated refusal)", "denial provenance",
    "a denial is a denial, not a generic failure",
    {"outcome": "denied", "episode": "denied", "blocker": "authorization_denied"},
    lambda: decide([ok(0, status="failed", denial_event=True,
                       verification_passed=False)]),
    lambda a: a["outcomes"]["0"] == "denied" and a["episode"] == "denied"
    and a["blocker"] == "authorization_denied"
    and a["memory_permission"] == ["cap0/act|res0"])

row("R07", "error text 'not permitted', no decision event", "denial provenance",
    "upstream error text must never become an Arion permission denial",
    {"outcome": "failed", "episode": "failed"},
    lambda: decide([ok(0, status="failed", verification_passed=False,
                       error_shaped=True)]),
    lambda a: a["outcomes"]["0"] == "failed" and a["episode"] == "failed"
    and a["memory_permission"] == [])

row("R08", "success row with no verification policy", "verification authority",
    "no policy means no verification, which cannot be success",
    {"outcome": "unverifiable"},
    lambda: decide([ok(0, policy=None)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"])

row("R09", "FAILED row, mutation attempted, never settled", "stale attempts",
    "an unsettled mutation is in doubt and fenced",
    {"outcome": "in_doubt", "blocker": "recovery_required"},
    lambda: decide([ok(0, status="failed", last_mutation="attempted",
                       verification_passed=False)]),
    lambda a: a["outcomes"]["0"] == "in_doubt"
    and a["blocker"] == "recovery_required"
    and a["memory_positive"] == [] and a["memory_negative"] == []
    and a["claims"] == {"cap0/act|res0": "none"})

row("R10", "RUNNING row, mutation attempted, never settled", "stale attempts",
    "a running mutation with no settlement record is in doubt",
    {"outcome": "in_doubt", "goal_action": "recovery_required"},
    lambda: decide([ok(0, status="running", verification_passed=None,
                       result_present=False, last_mutation="attempted")]),
    lambda a: a["outcomes"]["0"] == "in_doubt"
    and a["goal_action"] == "recovery_required"
    and a["memory_positive"] == [] and a["claims"] == {"cap0/act|res0": "none"})

row("R11", "RUNNING row, mutation applied but nothing settled it", "stale attempts",
    "an applied but unsettled mutation is still in doubt",
    {"outcome": "in_doubt", "task_status": "failed"},
    lambda: decide([ok(0, status="running", verification_passed=None,
                       result_present=False, last_mutation="succeeded")]),
    lambda a: a["outcomes"]["0"] == "in_doubt"
    and a["goal_action"] == "recovery_required")

row("R12", "SKIPPED required row carrying a stale outcome='succeeded'",
    "stale attempts",
    "a persisted label may never create success",
    {"outcome": "skipped", "label_conflict": [0]},
    lambda: decide([ok(0, status="skipped", attempts=0, result_present=False,
                       execution_evidence=False, verification_passed=None,
                       persisted_outcome="succeeded")]),
    lambda a: a["outcomes"]["0"] == "skipped" and not a["achieved"]
    and a["label_conflicts"] == [0])

row("R13", "FAILED row carrying a stale outcome='succeeded'", "stale attempts",
    "a persisted label may never raise a failure to success",
    {"outcome": "failed", "label_conflict": [0]},
    lambda: decide([ok(0, status="failed", verification_passed=False,
                       persisted_outcome="succeeded")]),
    lambda a: a["outcomes"]["0"] == "failed" and not a["achieved"]
    and a["label_conflicts"] == [0])

row("R14", "SUCCEEDED label with zero attempts and no execution record",
    "task/goal truth",
    "success requires an attempt",
    {"outcome": "not_run"},
    lambda: decide([ok(0, attempts=0, result_present=False,
                       execution_evidence=False, verification_passed=None,
                       persisted_outcome="succeeded")]),
    lambda a: a["outcomes"]["0"] == "not_run" and not a["achieved"])

row("R15", "two verified reads of one resource disagree",
    "conflicting observations",
    "a conflict between verified observations cannot be success",
    {"outcome": "unverifiable", "achieved": False},
    lambda: decide([ok(0, conflicting_observation=True)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"]
    and a["memory_positive"] == [])

row("R26", "SUCCEEDED label, zero attempts, result present", "task/goal truth",
    "a result without an attempt record is not proof of success",
    {"outcome": "unverifiable", "achieved": False},
    lambda: decide([ok(0, attempts=0, execution_evidence=False,
                       persisted_outcome=None)]),
    lambda a: a["outcomes"]["0"] in ("unverifiable", "not_run")
    and not a["achieved"] and a["memory_positive"] == [])

row("R27", "SUCCEEDED label with NO result and no verification evidence",
    "task/goal truth",
    "success requires a result",
    {"outcome": "unverifiable", "achieved": False},
    lambda: decide([ok(0, result_present=False, verification_passed=None)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"])

row("R16", "attempt 1 fails verification, attempt 2 verifies", "retries",
    "the latest attempt decides",
    {"outcome": "succeeded"},
    lambda: decide([ok(0, attempts=2, verification_passed=True)]),
    lambda a: a["outcomes"]["0"] == "succeeded" and a["achieved"])

row("R17", "attempt 1 verifies, attempt 2 fails", "retries",
    "the latest attempt decides",
    {"outcome": "failed"},
    lambda: decide([ok(0, status="failed", attempts=2,
                       verification_passed=False)]),
    lambda a: a["outcomes"]["0"] == "failed" and not a["achieved"])

row("R18", "one required succeeded, another required failed",
    "partial achievement",
    "partial required work is not achievement",
    {"achievement": "partial", "task_status": "failed"},
    lambda: decide([ok(0), ok(1, status="failed", verification_passed=False)]),
    lambda a: not a["achieved"] and a["achievement"] == "partial"
    and a["task_status"] == "failed")

row("R19", "plan declares no required work", "partial achievement",
    "a plan with no required work cannot be achieved",
    {"achievement": "not_achieved", "task_status": "failed"},
    lambda: decide([optional(100)]),
    lambda a: not a["achieved"] and a["achievement"] == "not_achieved"
    and a["memory_positive"] == [])

row("R20", "legacy episode: statuses succeeded, no verification data",
    "memory truth",
    "labels are not evidence",
    {"outcome": "unverifiable", "memory_positive": []},
    lambda: decide([ok(0, verification_passed=None)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and no_silent_positive(a))

row("R21", "poisoned episode: outcome failed, stored achievement 'achieved'",
    "memory truth",
    "stored achievement is not evidence",
    {"achieved": False, "memory_positive": []},
    lambda: decide([ok(0, verification_passed=None)]),
    lambda a: not a["achieved"] and a["memory_positive"] == [])

row("R22", "goal 'read notes.txt'; the verified step targeted other.txt",
    "external goal postcondition",
    "a task completion does not prove the goal postcondition",
    {"goal_action": "verify_postcondition_or_blocked"},
    lambda: decide([ok(0, subject="filesystem.read/read|other.txt")],
                   postcondition="unsatisfied"),
    lambda a: a["goal_action"] != "complete" and a["goal_state"] != "completed")

row("R23", "http.get 200 with declared http_status_ok", "http verification",
    "a 2xx status under a bounded 2xx policy is success",
    {"outcome": "succeeded"},
    lambda: decide([ok(0, policy="http_status_ok", status_code=200)]),
    lambda a: a["outcomes"]["0"] == "succeeded" and a["achieved"])

row("R24", "http.get 500 under a plan-requested shape policy",
    "http verification",
    "a 500 can never be success",
    {"outcome": "failed"},
    lambda: decide([ok(0, policy="http_status_ok", status_code=500)]),
    lambda a: a["outcomes"]["0"] == "failed" and not a["achieved"])

row("R25", "recovery: mutation attempted, capability no longer registered",
    "recovery fencing",
    "an unregistered capability is UNKNOWN, not retry-safe",
    {"outcome": "in_doubt", "goal_action": "recovery_required"},
    lambda: decide([ok(0, status="failed", last_mutation="attempted",
                       explicitly_replay_safe=None, verification_passed=False)]),
    lambda a: a["outcomes"]["0"] == "in_doubt"
    and a["goal_action"] == "recovery_required"
    and a["memory_positive"] == [] and a["memory_permission"] == []
    and a["claims"] == {"cap0/act|res0": "none"})

# --------------------------------------------------------------------------- #
# Part 2 - round-4 counterexample families
# --------------------------------------------------------------------------- #

row("N01", "achieved task, external postcondition unsatisfied", "external goal postcondition",
    "an achieved task whose goal postcondition is unsatisfied blocks",
    {"goal_action": "replan_then_blocked", "goal_state_never": "completed"},
    lambda: decide([ok(0)], postcondition="unsatisfied", prior_unsuccessful=1, budget=2),
    lambda a: a["goal_action"] == "blocked"
    and a["blocker"] == "postcondition_unsatisfied"
    and a["new_task_on_repeat"] is False)

row("N02", "postcondition satisfied but required work failed",
    "external goal postcondition",
    "a satisfied postcondition cannot rescue failed required work",
    {"goal_action": "replan", "blocker": None},
    lambda: decide([ok(0, status="failed", verification_passed=False)],
                   postcondition="satisfied"),
    lambda a: a["goal_action"] != "complete" and not a["achieved"])

row("N03", "attempt 2 produced no verification; attempt 1's verdict is reused",
    "stale attempts",
    "verification must be attempt-correlated (Issue #61, task/goal truth)",
    {"outcome": "unverifiable"},
    lambda: decide([ok(0, attempts=2, verification_passed=True)]),
    lambda a: a["outcomes"]["0"] == "unverifiable",
    gap=True)

row("N04", "attempt 2 produced no result; attempt 1's result is reused",
    "stale attempts",
    "the result must belong to the attempt that decides the step",
    {"outcome": "unverifiable"},
    lambda: decide([ok(0, attempts=2, result_present=True)]),
    lambda a: a["outcomes"]["0"] == "unverifiable",
    gap=True)

row("N05", "required verified success + optional DENIED step", "optional denial",
    "'optional denial/awaiting approval must be explicit' (Issue #61)",
    {"permission": ["optional subject"], "explicit": True},
    lambda: decide([ok(0), optional(100, status="failed", denial_event=True,
                                    verification_passed=False)]),
    lambda a: a["memory_permission"] == ["cap100/act|res100"]
    or a["claims"].get("cap100/act|res100") == "denied",
    gap=True)

row("N06", "approval granted for resource A, step retargeted to B", "resource-retargeted approval",
    "F07b: approving A then retargeting to B must be rejected, required or optional",
    {"approval_binding": "enforced"},
    lambda: decide([ok(0, subject="filesystem.write/write|A")]),  # executed B
    lambda a: False,   # the fact set has no approval fingerprint at all
    gap=True)

row("N07", "required verified success + optional step with conflicting observations",
    "conflicting observations",
    "a conflict must be explicit, not silently downgraded for optional work",
    {"explicit_conflict": True},
    lambda: decide([ok(0), optional(100, conflicting_observation=True)]),
    lambda a: a["achieved"] is True
    and "cap100/act|res100" in a["claims"]
    and a["claims"]["cap100/act|res100"] == "unverifiable",
    gap=True)

row("N08", "running step, capability explicitly declared replay-safe",
    "recovery fencing",
    "a declared replay-safe step may be repeated; an undeclared one may not",
    {"safe": "not_run", "undeclared": "in_doubt"},
    lambda: {
        "safe": decide([ok(0, status="running", verification_passed=None,
                           result_present=False, last_mutation="attempted",
                           explicitly_replay_safe=True)]),
        "undeclared": decide([ok(0, status="running", verification_passed=None,
                                 result_present=False, last_mutation="attempted",
                                 explicitly_replay_safe=None)]),
    },
    lambda a: a["safe"]["outcomes"]["0"] == "not_run"
    and a["undeclared"]["outcomes"]["0"] == "in_doubt")

row("N09", "required in-doubt step and a required denied step in one task",
    "recovery fencing",
    "when two blockers are true, the durable labels must agree on the dominant one",
    {"goal_action": "recovery_required", "episode": None},
    lambda: decide([ok(0, status="failed", last_mutation="attempted",
                       verification_passed=False),
                    ok(1, status="failed", denial_event=True,
                       verification_passed=False)]),
    lambda a: a["goal_action"] == "recovery_required"
    and a["blocker"] == "recovery_required" and a["episode"] is None,
    gap=True)

row("N10", "persisted label 'denied' on a step that was never authorized away",
    "denial provenance",
    "a label may never manufacture a denial",
    {"outcome": "failed", "permission": []},
    lambda: decide([ok(0, status="failed", verification_passed=False,
                       persisted_outcome="denied")]),
    lambda a: a["outcomes"]["0"] == "failed" and a["memory_permission"] == []
    and a["label_conflicts"] == [0])

row("N11", "schema_keys policy with an empty keys list, and an unknown policy",
    "verification authority",
    "a policy that checks nothing is not verification",
    {"both": "unverifiable"},
    lambda: {
        "empty": decide([ok(0, policy="schema_keys", policy_checks_something=False)]),
        "unknown": decide([ok(0, policy="legacy_whatever")]),
    },
    lambda a: a["empty"]["outcomes"]["0"] == "unverifiable"
    and a["unknown"]["outcomes"]["0"] == "unverifiable")

row("N12", "http_status_ok observation whose status is the bool true",
    "http verification",
    "http_status_ok must reject bool-as-int (Issue #61, HTTP verification)",
    {"outcome": "unverifiable"},
    lambda: decide([ok(0, policy="http_status_ok", status_code=True)]),
    lambda a: a["outcomes"]["0"] == "unverifiable",
    gap=True)

row("N13", "repeated run_goal after required failure, budget exhausted",
    "goal terminality",
    "a repeated run_goal must not mint a fresh failed task",
    {"replan_at_0": "replan", "blocked_at_1": "blocked", "new_task": False},
    lambda: {
        "first": decide([ok(0, status="failed", verification_passed=False)],
                        prior_unsuccessful=0, budget=2),
        "second": decide([ok(0, status="failed", verification_passed=False)],
                         prior_unsuccessful=1, budget=2),
    },
    lambda a: a["first"]["goal_action"] == "replan"
    and a["second"]["goal_action"] == "blocked"
    and a["second"]["new_task_on_repeat"] is False)


row("N14", "task with an open recovery fence is published as failed", "recovery fencing",
    "a task whose world state is unknown should be fenced, not failed-with-episode",
    {"task_status": "fenced", "episode": None},
    lambda: decide([ok(0, status="failed", last_mutation="attempted",
                       verification_passed=False)]),
    lambda a: a["task_status"] == "fenced" and a["episode"] is None,
    gap=True)

row("N15", "optional step waiting for an approval that was never granted",
    "optional denial",
    "'optional ... awaiting approval must be explicit' (Issue #61)",
    {"explicit": True},
    lambda: decide([ok(0), optional(100, status="pending", attempts=0,
                                    result_present=False,
                                    execution_evidence=False,
                                    verification_passed=None)]),
    lambda a: a["claims"].get("cap100/act|res100") not in (None, "none"),
    gap=True)


row("N16", "older avoid, newer verified success", "memory truth",
    "a later verified success corrects prior avoid guidance (MEM-5)",
    {"effective": "prefer", "achievability": "prefer", "permission": None},
    lambda: m.active_view([
        {"subject": "s", "created_at": 1, "episode_id": "e1", "claim": "avoid"},
        {"subject": "s", "created_at": 2, "episode_id": "e2", "claim": "prefer"},
    ])["s"],
    lambda a: a["effective"] == "prefer" and a["achievability"] == "prefer"
    and a["permission"] is None and a["episode_id"] == "e2")

row("N17", "denial after a verified success", "memory truth",
    "a denial governs permission without erasing the achievability slot (MEM-5b)",
    {"effective": "denied", "achievability": "prefer", "permission": "denied"},
    lambda: m.active_view([
        {"subject": "s", "created_at": 1, "episode_id": "e1", "claim": "prefer"},
        {"subject": "s", "created_at": 2, "episode_id": "e2", "claim": "denied"},
    ])["s"],
    lambda a: a["effective"] == "denied" and a["achievability"] == "prefer"
    and a["permission"] == "denied")

row("N18", "equal timestamps, avoid then prefer", "memory truth",
    "equal timestamps resolve deterministically to the verified success",
    {"effective": "prefer"},
    lambda: m.active_view([
        {"subject": "s", "created_at": 5, "episode_id": "e1", "claim": "avoid"},
        {"subject": "s", "created_at": 5, "episode_id": "e2", "claim": "prefer"},
    ])["s"],
    lambda a: a["effective"] == "prefer" and a["episode_id"] == "e2")

row("N19", "achieved task, postcondition still unknown on every repeat",
    "external goal postcondition",
    "an unverified postcondition keeps the goal active without minting tasks",
    {"goal_action": "verify_postcondition", "new_task": False},
    lambda: decide([ok(0)], postcondition="unknown", prior_unsuccessful=5, budget=2),
    lambda a: a["goal_action"] == "verify_postcondition"
    and a["new_task_on_repeat"] is False)


row("N20", "mutating step whose verification policy is not author-declared",
    "verification authority",
    "a mutation cannot be verified by a policy the author never declared (V-AUTH-3)",
    {"outcome": "unverifiable"},
    lambda: decide([ok(0, mutating=True, author_declared=False)]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"])

row("N21", "verification authority taken from a historical default",
    "verification authority",
    "a historical default is not an authoritative declaration (V-AUTH-4)",
    {"outcome": "unverifiable"},
    lambda: decide([ok(0, authority="historical_default")]),
    lambda a: a["outcomes"]["0"] == "unverifiable" and not a["achieved"])

# --------------------------------------------------------------------------- #
# Part 3 - indistinguishability probes
#
# Each probe gives two timelines that differ in the world (stale attempt,
# retargeted approval, optional denial, optional conflict) but produce the SAME
# `StepFacts`. Identical decisions are the proof that the contract's fact set
# cannot represent the difference.
# --------------------------------------------------------------------------- #

PAIRS: list[dict] = []


def pair(pid, name, timeline_a, timeline_b, facts_a, facts_b, requirement, gap):
    PAIRS.append({"id": pid, "name": name, "timeline_a": timeline_a,
                  "timeline_b": timeline_b, "facts_a": facts_a,
                  "facts_b": facts_b, "requirement": requirement, "gap": gap})


pair("P01", "stale verification verdict",
     "attempt 1 verified, attempt 2 ran and verified nothing",
     "attempt 1 failed, attempt 2 verified",
     [ok(0, attempts=2, verification_passed=True)],
     [ok(0, attempts=2, verification_passed=True)],
     "verification must be correlated with the attempt that decides the step", True)

pair("P02", "stale result",
     "attempt 2 produced no result; attempt 1's result is still stored",
     "attempt 2 produced the stored result",
     [ok(0, attempts=2, result_present=True)],
     [ok(0, attempts=2, result_present=True)],
     "the result must belong to the deciding attempt", True)

pair("P03", "optional denial",
     "optional step was refused by authorization",
     "optional step was skipped before dispatch",
     [ok(0), optional(100, status="failed", denial_event=True,
                      verification_passed=False)],
     [ok(0), optional(100, status="skipped", attempts=0, result_present=False,
                      execution_evidence=False, verification_passed=None)],
     "optional denial must be explicit", True)

pair("P04", "resource-retargeted approval",
     "approval granted for resource A, step executed against A",
     "approval granted for resource A, step retargeted to B",
     [ok(0, subject="a3/act|A")],
     [ok(0, subject="a3/act|A")],
     "F07b: retargeting A->B must be rejected, including for optional steps", True)

pair("P05", "optional conflicting observation",
     "optional step observed twice with disagreeing results",
     "optional step was skipped before dispatch",
     [ok(0), optional(100, conflicting_observation=True)],
     [ok(0), optional(100, status="skipped", attempts=0, result_present=False,
                      execution_evidence=False, verification_passed=None)],
     "a conflict must be visible to the caller", True)

pair("P06", "bool status under http_status_ok",
     "http observation whose status is the bool true",
     "http observation with a verified 200",
     [ok(0, policy="http_status_ok", status_code=True)],
     [ok(0, policy="http_status_ok", status_code=200)],
     "http_status_ok must reject bool-as-int", True)

# --------------------------------------------------------------------------- #
# Evaluation
# --------------------------------------------------------------------------- #


def evaluate() -> dict:
    rows = []
    for spec in ROWS:
        actual = spec["fn"]()
        if isinstance(actual, dict) and "outcomes" in actual:
            paired = None
        else:
            paired = actual
        try:
            held = bool(spec["check"](actual))
        except Exception as exc:  # a check that cannot run is not a pass
            held = False
            actual = {"error": f"{type(exc).__name__}: {exc}"}
        if spec["gap"]:
            # a gap row states a requirement the model does not meet; `held`
            # can only be True if the model has since been fixed
            verdict = "RESOLVED" if held else "UNRESOLVED"
        else:
            verdict = "RESOLVED" if held else "FAIL"
        rows.append({
            "id": spec["id"], "timeline": spec["timeline"],
            "focus": spec["focus"], "requirement": spec["requirement"],
            "expected": spec["expected"], "verdict": verdict,
            "actual": actual if paired is None else paired,
        })
    resolved = sum(1 for r in rows if r["verdict"] == "RESOLVED")
    failed = sum(1 for r in rows if r["verdict"] == "FAIL")
    unresolved = sum(1 for r in rows if r["verdict"] == "UNRESOLVED")
    probes = []
    for spec in PAIRS:
        a_dec = decide(spec["facts_a"])
        b_dec = decide(spec["facts_b"])
        probes.append({
            "id": spec["id"], "name": spec["name"],
            "timeline_a": spec["timeline_a"], "timeline_b": spec["timeline_b"],
            "requirement": spec["requirement"], "gap": spec["gap"],
            "facts_identical": spec["facts_a"] == spec["facts_b"],
            "decisions_identical": a_dec == b_dec,
            "downstream_identical": downstream(a_dec) == downstream(b_dec),
            "step_outcomes_a": a_dec["outcomes"],
            "step_outcomes_b": b_dec["outcomes"],
            "downstream": downstream(a_dec),
        })
    indistinguishable = sum(1 for p in probes if p["downstream_identical"])
    return {"model_path": str(MODEL_PATH), "model_sha256": MODEL_SHA256,
            "rows": rows,
            "probes": probes,
            "counts": {"rows": len(rows), "resolved": resolved,
                       "fail": failed, "unresolved": unresolved,
                       "probes": len(probes),
                       "probes_indistinguishable": indistinguishable}}


def render_markdown(result: dict) -> str:
    out = ["# Agent 10 round 4 - contract model conformance", "",
           f"* subject: `{result['model_path']}`",
           f"* subject sha256: `{result['model_sha256']}`",
           f"* rows: {result['counts']['rows']} | resolved: {result['counts']['resolved']}"
           f" | fail: {result['counts']['fail']}"
           f" | unresolved: {result['counts']['unresolved']}", "",
           "| row | timeline | focus | verdict | requirement it is judged against |",
           "| --- | --- | --- | --- | --- |"]
    for r in result["rows"]:
        out.append(f"| {r['id']} | {r['timeline']} | {r['focus']} | "
                   f"{r['verdict']} | {r['requirement']} |")
    out.append("")
    out.append("## Indistinguishability probes")
    out.append("")
    out.append("| probe | name | timeline A | timeline B | step outcome differs | downstream decision identical |")
    out.append("| --- | --- | --- | --- | --- | --- |")
    for p in result.get("probes", []):
        out.append(f"| {p['id']} | {p['name']} | {p['timeline_a']} | "
                   f"{p['timeline_b']} | {not p['decisions_identical']} | "
                   f"{p['downstream_identical']} |")
    out.append("")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    out_dir = Path(argv[1]).resolve() if len(argv) > 1 else HERE
    out_dir.mkdir(parents=True, exist_ok=True)
    result = evaluate()
    (out_dir / "round4-table.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    (out_dir / "round4-table.md").write_text(render_markdown(result))
    c = result["counts"]
    print(f"rows={c['rows']} resolved={c['resolved']} fail={c['fail']} "
          f"unresolved={c['unresolved']}")
    print(f"model sha256={result['model_sha256']}")
    print(f"probes={c['probes']} indistinguishable={c['probes_indistinguishable']}")
    return 0 if c["fail"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
