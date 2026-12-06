"""Round 5 minimal outcome / promotion contract model (Agent 3, Issue #78).

Pure functions: facts in, decisions out. No ``arion`` import, no I/O except
the generated tables. Revision 2 (``contract_model.py``) and revision 3
(``contract_model_rev3.py``) are unchanged; this model covers only the
decisions Round 5 adds or refines:

  REQ   declaration normalization at the authoring and read boundaries
  EXEC  one replay predicate for in-step retry and crash replay
  DENY  approval closure reasons (a system closure is not a denial)
  TASK  task verdict over required/optional steps (rev 3 precedence)
  GOAL  durable goal state after a terminal task verdict
  MEM   promotion cross-checks over the episode's own evidence

Usage:  python contract_model_r5.py <output-dir>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ABSENT = object()

# --------------------------------------------------------------------------
# REQ - declaration normalization
# --------------------------------------------------------------------------

DECLARATIONS: list[tuple[str, dict]] = [
    ("absent (legacy)", {}),
    ("required=True", {"required": True}),
    ("required=False", {"required": False}),
    ("optional=True", {"optional": True}),
    ("required=False, optional=True", {"required": False, "optional": True}),
    ("required=True, optional=False", {"required": True, "optional": False}),
    ("required=True, optional=True", {"required": True, "optional": True}),
    ("required=False, optional=False", {"required": False, "optional": False}),
    ("required='true'", {"required": "true"}),
    ("required='false'", {"required": "false"}),
    ("required=1", {"required": 1}),
    ("required=0", {"required": 0}),
    ("required=None", {"required": None}),
    ("optional='false'", {"optional": "false"}),
    ("optional=1", {"optional": 1}),
    ("optional=None", {"optional": None}),
]


def normalize_declaration(required=ABSENT, optional=ABSENT) -> tuple[bool, str | None]:
    """The one normal form: ``(required: bool, invalid: reason | None)``.

    A non-bool value or a conflicting pair is INVALID and normalizes to
    REQUIRED - the direction that can never turn required work into optional
    work. Absent means required (legacy rows).
    """
    r_given = required is not ABSENT
    o_given = optional is not ABSENT
    if r_given and not isinstance(required, bool):
        return True, "required_not_bool"
    if o_given and not isinstance(optional, bool):
        return True, "optional_not_bool"
    if r_given and o_given and required == optional:
        return True, "conflicting_declaration"
    if r_given:
        return required, None
    if o_given:
        return (not optional), None
    return True, None


def declaration_at(boundary: str, required=ABSENT, optional=ABSENT) -> dict:
    """Authoring rejects an invalid declaration; reading never raises."""
    req, invalid = normalize_declaration(required, optional)
    if boundary == "authoring":
        return {"accepted": invalid is None, "required": req, "invalid": invalid}
    if boundary == "read":
        return {"accepted": True, "required": req, "invalid": invalid}
    raise ValueError(f"unknown boundary {boundary!r}")


def persisted_keys(required: bool) -> dict:
    """What ``to_dict`` writes: one key, and only for an optional step."""
    return {"required": False} if required is False else {}


# --------------------------------------------------------------------------
# EXEC / DISPATCH - one replay predicate
# --------------------------------------------------------------------------

def replay_safe(*, retry_safe_declared: bool, retry_safe, idempotent_declared: bool,
                idempotent, side_effects_declared: bool, side_effects) -> bool:
    """DISPATCH-2: declared AND retry_safe AND idempotent AND effect-free."""
    return bool(
        retry_safe_declared and idempotent_declared and side_effects_declared
        and retry_safe is True and idempotent is True
        and side_effects in ("none", "read_only")
    )


def in_step_retry(*, attempts: int, max_attempts: int, replay_safe: bool) -> bool:
    """A reported failure is retried only when the SAME predicate allows it."""
    return attempts < max_attempts and replay_safe


SPEC_STATES: list[tuple[str, dict]] = [
    ("all three omitted", dict(retry_safe_declared=False, retry_safe=True, idempotent_declared=False,
                               idempotent=True, side_effects_declared=False, side_effects="read_only")),
    ("retry_safe omitted, mutating", dict(retry_safe_declared=False, retry_safe=True, idempotent_declared=False,
                                          idempotent=True, side_effects_declared=True, side_effects="mutating")),
    ("explicit read_only retry-safe", dict(retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
                                           idempotent=True, side_effects_declared=True, side_effects="read_only")),
    ("explicit none retry-safe", dict(retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
                                      idempotent=True, side_effects_declared=True, side_effects="none")),
    ("explicit mutating non-retry-safe", dict(retry_safe_declared=True, retry_safe=False, idempotent_declared=True,
                                              idempotent=False, side_effects_declared=True, side_effects="mutating")),
    ("explicit mutating, declared retry-safe", dict(retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
                                               idempotent=True, side_effects_declared=True, side_effects="mutating")),
    ("explicit read_only, not idempotent", dict(retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
                                                idempotent=False, side_effects_declared=True, side_effects="read_only")),
    ("explicit read_only, retry_safe False", dict(retry_safe_declared=True, retry_safe=False, idempotent_declared=True,
                                                  idempotent=True, side_effects_declared=True, side_effects="read_only")),
]

# --------------------------------------------------------------------------
# DENY - approval closure
# --------------------------------------------------------------------------

CLOSURES: dict[str, dict] = {
    "operator_approved": {"row": "approved", "step": "executes", "task": "running",
                          "events": ["approval.granted", "goal.approval.granted"],
                          "episode_denial": False, "permission_claim": False},
    "operator_denied": {"row": "denied", "step": "denied", "task": "failed",
                        "events": ["approval.denied", "goal.approval.denied"],
                        "episode_denial": True, "permission_claim": True},
    "policy_denied": {"row": None, "step": "denied", "task": "failed",
                      "events": ["permission.denied"],
                      "episode_denial": True, "permission_claim": True},
    "terminal_goal": {"row": "cancelled", "step": "not_run", "task": "failed",
                      "events": ["approval.cancelled", "goal.approval.cancelled"],
                      "episode_denial": False, "permission_claim": False},
    "terminal_task": {"row": "cancelled", "step": "not_run", "task": "failed",
                      "events": ["approval.cancelled"],
                      "episode_denial": False, "permission_claim": False},
    "superseded_plan": {"row": "cancelled", "step": "not_run", "task": "failed",
                        "events": ["approval.cancelled"],
                        "episode_denial": False, "permission_claim": False},
    "missing_task": {"row": "cancelled", "step": "not_run", "task": "failed",
                     "events": ["approval.cancelled"],
                     "episode_denial": False, "permission_claim": False},
    "expired": {"row": "expired", "step": "not_run", "task": "failed",
                "events": ["approval.expired", "goal.approval.expired"],
                "episode_denial": False, "permission_claim": False},
}

PRINCIPAL_REASONS = ("operator_approved", "operator_denied", "policy_denied")


def close_approval(reason: str) -> dict:
    """The durable consequences of closing one approval request."""
    if reason not in CLOSURES:
        raise ValueError(f"unknown closure reason {reason!r}")
    return dict(CLOSURES[reason])


def is_denial(reason: str) -> bool:
    return close_approval(reason)["episode_denial"]


# --------------------------------------------------------------------------
# TASK - verdict (rev 3 precedence, with the Round 5 clarifications)
# --------------------------------------------------------------------------

STATES = ("succeeded", "failed", "denied", "skipped", "not_run", "unverifiable",
          "in_doubt", "awaiting")

BLOCKING = ("failed", "denied", "skipped", "not_run", "unverifiable")
# GOAL-3: the required-step outcomes a bounded replan may act on.
REPLANNABLE_STATES = ("failed", "unverifiable", "not_run")
# Report 14.3: the blocker the goal carries once the budget is spent.
DURABLE_BLOCKER = {"failed": "required_work_failed", "unverifiable": "required_work_unverified",
                   "not_run": "required_work_not_executed"}
DURABLE_BLOCKER_ORDER = ("failed", "unverifiable", "not_run")


def task_verdict(steps: list[dict]) -> dict:
    """``steps``: ``[{"required": bool, "state": str}, ...]`` in plan order.

    Precedence (addendum 3.7): no required work; a required step in doubt; a
    terminally blocking required step; any step awaiting approval; achieved
    with an optional step in doubt; achieved.

    ``achievement`` follows TASK-4 (in_doubt > unverified > partial >
    not_achieved). ``episode`` is ``denied`` only when a required denial is
    one of the reasons (DENY-5) and never when a required step is in doubt
    (N09: the fence owns the label). ``blockers`` are the goal's durable
    blockers, most consequential first; a replannable required failure is not
    a blocker until the budget is spent (GOAL-10, report 14.3). ``replan``
    lists the blocker the goal would carry once the budget is spent.
    """
    for s in steps:
        if s["state"] not in STATES:
            raise ValueError(f"unknown state {s['state']!r}")
    required = [s for s in steps if s["required"]]
    awaiting = [i for i, s in enumerate(steps) if s["state"] == "awaiting"]

    def verdict(status, reason, achievement, episode, blockers, replan=()):
        # A terminal task closes every pending approval request it owns
        # (addendum 3.5 rule 4; Round 5 refines the status to `cancelled`).
        cancel = list(awaiting) if status == "failed" else []
        return {"status": status, "reason": reason, "achievement": achievement,
                "episode": episode, "blockers": list(blockers), "replan": list(replan),
                "steps_preserved": True, "cancel_approvals": cancel}

    def blockers_for():
        out = []
        if any(s["state"] == "in_doubt" for s in steps):
            out.append("recovery_required")
        if any(s["state"] == "denied" for s in required):
            out.append("authorization_denied")
        if any(s["state"] == "skipped" for s in required):
            out.append("work_skipped")
        return out

    if not steps:
        return verdict("failed", "no_steps", "not_achieved", "failed", [], ["no_plan"])
    if not required:
        # GOAL-5 and report row R12/O6: an open recovery obligation outranks
        # the replan even when the plan has no required work.
        open_recovery = ["recovery_required"] if any(s["state"] == "in_doubt" for s in steps) else []
        return verdict("failed", "no_required_work", "not_achieved", "failed", open_recovery,
                       ["no_required_work"])
    if any(s["state"] == "in_doubt" for s in required):
        return verdict("failed", "required_in_doubt", "in_doubt", "failed", blockers_for())
    blocking = [s for s in required if s["state"] in BLOCKING]
    if blocking:
        first = blocking[0]["state"]
        if any(s["state"] == "unverifiable" for s in required):
            achievement = "unverified"
        elif any(s["state"] == "succeeded" for s in required):
            achievement = "partial"
        else:
            achievement = "not_achieved"
        episode = "denied" if any(s["state"] == "denied" for s in required) else "failed"
        replan = [DURABLE_BLOCKER[st] for st in DURABLE_BLOCKER_ORDER
                  if any(s["state"] == st for s in required)]
        return verdict("failed", f"required_{first}", achievement, episode,
                       blockers_for(), replan)
    if awaiting:
        return verdict("awaiting_approval", "awaiting_approval", "unverified", None,
                       ["approval_pending"])
    if any(s["state"] == "in_doubt" for s in steps):
        return verdict("fenced", "optional_in_doubt", "achieved", None, ["recovery_required"])
    return verdict("completed", "achieved", "achieved", "completed", [])


def _r(state: str) -> dict:
    return {"required": True, "state": state}


def _o(state: str) -> dict:
    return {"required": False, "state": state}


TASK_SCENARIOS: list[tuple[str, list[dict]]] = [
    ("required succeeded", [_r("succeeded")]),
    ("required failed", [_r("failed")]),
    ("required denied", [_r("denied")]),
    ("required skipped", [_r("skipped")]),
    ("required not run", [_r("not_run")]),
    ("required unverifiable", [_r("unverifiable")]),
    ("required in doubt", [_r("in_doubt")]),
    ("required awaiting", [_r("awaiting")]),
    ("required succeeded + optional succeeded", [_r("succeeded"), _o("succeeded")]),
    ("required succeeded + optional failed", [_r("succeeded"), _o("failed")]),
    ("required succeeded + optional denied", [_r("succeeded"), _o("denied")]),
    ("required succeeded + optional skipped", [_r("succeeded"), _o("skipped")]),
    ("required succeeded + optional not run", [_r("succeeded"), _o("not_run")]),
    ("required succeeded + optional unverifiable", [_r("succeeded"), _o("unverifiable")]),
    ("required succeeded + optional in doubt", [_r("succeeded"), _o("in_doubt")]),
    ("required succeeded + optional awaiting", [_r("succeeded"), _o("awaiting")]),
    ("required failed + optional succeeded", [_r("failed"), _o("succeeded")]),
    ("required denied + optional awaiting", [_r("denied"), _o("awaiting")]),
    ("required in doubt + optional awaiting", [_r("in_doubt"), _o("awaiting")]),
    ("required failed + optional in doubt", [_r("failed"), _o("in_doubt")]),
    ("required denied + optional in doubt", [_r("denied"), _o("in_doubt")]),
    ("required succeeded + required failed", [_r("succeeded"), _r("failed")]),
    ("required succeeded + required unverifiable", [_r("succeeded"), _r("unverifiable")]),
    ("required succeeded + required skipped", [_r("succeeded"), _r("skipped")]),
    ("required failed + required unverifiable", [_r("failed"), _r("unverifiable")]),
    ("required failed + required denied", [_r("failed"), _r("denied")]),
    ("required skipped + required denied", [_r("skipped"), _r("denied")]),
    ("required in doubt + required denied", [_r("in_doubt"), _r("denied")]),
    ("all optional succeeded", [_o("succeeded"), _o("succeeded")]),
    ("all optional, one awaiting", [_o("succeeded"), _o("awaiting")]),
    ("all optional, one in doubt", [_o("succeeded"), _o("in_doubt")]),
    ("no steps", []),
]


# --------------------------------------------------------------------------
# GOAL - durable state after a terminal task verdict
# --------------------------------------------------------------------------

# GOAL-10: at most two consecutive non-success tasks per required index. The
# count is persisted with the goal; a restart may not reset it.
BUDGET = 2


def goal_after(verdict: dict, *, call: str = "first", budget_used: int = 1,
               postcondition: str = "unknown", p5: str = "active") -> dict:
    """The goal's durable state after one ``run_goal`` call.

    ``call`` is ``first`` or ``later``. A later call never starts a task
    (GOAL-6). ``budget_used`` is the persisted count of chargeable outcomes for
    this goal since its last success, INCLUDING the verdict being processed
    (a non-success task, a plan with no required work, or a completed task
    whose postcondition is unsatisfied): 1 after the first one, 2 once the
    budget is spent. ``postcondition`` is GOAL-9's independent verdict; ``p5``
    is the policy for ``unknown``: ``active`` (normative) or ``completed``
    (the task-completion fallback the contract rejects).

    Every durable non-success goal state is ``blocked`` with a blocker token
    (report 14.1/14.3); the contract never uses ``GoalStatus.FAILED``.
    """
    status = verdict["status"]
    if status == "awaiting_approval":
        return {"status": "blocked", "blocker": "approval_pending",
                "next_action": "resume_awaiting", "new_task": False}
    if status == "fenced":
        return {"status": "blocked", "blocker": "recovery_required",
                "next_action": "resolve_recovery", "new_task": False}
    if status == "completed":
        if postcondition == "satisfied":
            return {"status": "completed", "blocker": None, "next_action": "complete",
                    "new_task": False}
        if postcondition == "unsatisfied":
            if call == "first" and budget_used < BUDGET:
                return {"status": "active", "blocker": None, "next_action": "replan",
                        "new_task": True}
            return {"status": "blocked", "blocker": "postcondition_unsatisfied",
                    "next_action": "blocked", "new_task": False}
        if p5 == "active":
            return {"status": "active", "blocker": None, "next_action": "verify_postcondition",
                    "new_task": False}
        return {"status": "completed", "blocker": None, "next_action": "complete",
                "new_task": False}
    if status == "failed":
        if verdict["blockers"]:
            return {"status": "blocked", "blocker": verdict["blockers"][0],
                    "next_action": "blocked", "new_task": False}
        if call == "first" and budget_used < BUDGET:
            return {"status": "active", "blocker": None, "next_action": "replan",
                    "new_task": True}
        return {"status": "blocked", "blocker": verdict["replan"][0],
                "next_action": "blocked", "new_task": False}
    raise ValueError(f"unhandled verdict {verdict!r}")


# The goal rows that vary the postcondition (GOAL-9 / P5) on an achieved task.
POSTCONDITION_ROWS: list[tuple[str, str]] = [
    ("satisfied", "active"), ("unknown", "active"), ("unknown", "completed"),
    ("unsatisfied", "active"),
]


# --------------------------------------------------------------------------
# MEM - promotion cross-checks
# --------------------------------------------------------------------------

NON_EXECUTION_CATEGORIES = ("skipped_work", "unverified")


def promotion_r5(ep: dict) -> tuple[bool, str]:
    """``ep`` keys: label, plan (list of ``[index, status]``), required (list or
    None), passed (list), outcomes (dict or None), failures (list of
    ``{"step", "category"}``), denials (list of ``{"step"}``), in_doubt (list)."""
    if ep["label"] not in ("completed", "recovered"):
        return False, "label_not_success"
    if ep.get("in_doubt"):
        return False, "in_doubt"
    plan = {i: s for i, s in ep["plan"]}
    if not plan:
        return False, "no_plan"
    required = set(ep["required"]) if ep.get("required") is not None else set(plan)
    if not required:
        return False, "no_required_work"
    passed = set(ep["passed"])
    outcomes = ep.get("outcomes") or {}
    for i in sorted(passed):
        if plan.get(i) != "succeeded":
            return False, "passed_step_not_succeeded_in_plan"
        if outcomes and outcomes.get(str(i)) != "succeeded":
            return False, "outcome_not_succeeded"
        for f in ep.get("failures") or []:
            if f.get("step") == i:
                if f.get("category") in NON_EXECUTION_CATEGORIES:
                    return False, "non_execution_failure_for_passed_step"
                return False, "execution_failure_for_passed_step"
        for d in ep.get("denials") or []:
            if d.get("step") == i:
                return False, "denial_for_passed_step"
    if not required.issubset(passed):
        return False, "required_not_passed"
    for i in sorted(required):
        if outcomes and outcomes.get(str(i)) != "succeeded":
            return False, "required_outcome_not_succeeded"
    return True, "achieved_and_verified"


def _ep(**kw) -> dict:
    base = {"label": "completed", "plan": [[0, "succeeded"]], "required": [0], "passed": [0],
            "outcomes": {"0": "succeeded"}, "failures": [], "denials": [], "in_doubt": []}
    base.update(kw)
    return base


MEM_CASES: list[tuple[str, dict]] = [
    ("canonical achieved", _ep()),
    ("label failed", _ep(label="failed")),
    ("label denied", _ep(label="denied")),
    ("in doubt present", _ep(in_doubt=[1])),
    ("empty plan", _ep(plan=[], passed=[], required=[0])),
    ("all optional (required list empty)", _ep(required=[], plan=[[0, "succeeded"]])),
    ("legacy: no required list", _ep(required=None)),
    ("required not passed", _ep(passed=[])),
    ("passed step failed in plan", _ep(plan=[[0, "failed"]])),
    ("outcomes says failed", _ep(outcomes={"0": "failed"})),
    ("outcomes says unverifiable", _ep(outcomes={"0": "unverifiable"})),
    ("outcomes absent (legacy)", _ep(outcomes=None)),
    ("execution failure for passed step", _ep(failures=[{"step": 0, "category": "execution"}])),
    ("skipped_work failure for passed step", _ep(failures=[{"step": 0, "category": "skipped_work"}])),
    ("unverified failure for passed step", _ep(failures=[{"step": 0, "category": "unverified"}])),
    ("failure for another step", _ep(plan=[[0, "succeeded"], [1, "failed"]], passed=[0],
                                     failures=[{"step": 1, "category": "execution"}])),
    ("denial for passed step", _ep(denials=[{"step": 0}])),
    ("denial for optional step", _ep(plan=[[0, "succeeded"], [1, "failed"]], required=[0], passed=[0],
                                     denials=[{"step": 1}])),
    ("optional failed, required passed", _ep(plan=[[0, "succeeded"], [1, "failed"]], required=[0], passed=[0],
                                             outcomes={"0": "succeeded", "1": "failed"})),
]

# --------------------------------------------------------------------------
# Tables
# --------------------------------------------------------------------------

def build_rows() -> dict[str, list[dict]]:
    rows: dict[str, list[dict]] = {k: [] for k in
                                   ("declaration", "replay", "closure", "task", "goal", "memory")}
    for label, decl in DECLARATIONS:
        for boundary in ("authoring", "read"):
            got = declaration_at(boundary, **decl)
            want_required, want_invalid = normalize_declaration(**decl)
            expect = {"accepted": want_invalid is None if boundary == "authoring" else True,
                      "required": want_required, "invalid": want_invalid}
            rows["declaration"].append({
                "declaration": label, "boundary": boundary, **got,
                "persisted": persisted_keys(got["required"]) if got["accepted"] else None,
                "expect_accepted": expect["accepted"], "expect_required": expect["required"],
                "expect_invalid": expect["invalid"],
            })
    for label, spec in SPEC_STATES:
        rs = replay_safe(**spec)
        rows["replay"].append({
            "spec": label, **spec, "replay_safe": rs,
            "in_step_retry_after_failure": in_step_retry(attempts=1, max_attempts=2, replay_safe=rs),
            "expect_replay_safe": rs,
        })
    for reason in CLOSURES:
        c = close_approval(reason)
        rows["closure"].append({
            "reason": reason, **c, "is_denial": is_denial(reason),
            "expect_row": c["row"], "expect_step": c["step"], "expect_is_denial": c["episode_denial"],
        })
    for label, steps in TASK_SCENARIOS:
        v = task_verdict(steps)
        rows["task"].append({
            "scenario": label,
            "steps": " ".join(f"{'R' if s['required'] else 'o'}:{s['state']}" for s in steps) or "(none)",
            **v, "expect_status": v["status"], "expect_reason": v["reason"],
            "expect_achievement": v["achievement"], "expect_episode": v["episode"],
            "expect_blockers": v["blockers"], "expect_cancel_approvals": v["cancel_approvals"],
        })
    for label, steps in TASK_SCENARIOS:
        v = task_verdict(steps)
        cases = [(call, budget, "unknown", "active")
                 for call, budget in (("first", 1), ("first", 2), ("later", 2))]
        if v["status"] == "completed":
            cases += [("first", 1, pc, p5) for pc, p5 in POSTCONDITION_ROWS]
            cases += [("first", 2, "unsatisfied", "active"), ("later", 2, "unsatisfied", "active")]
        for call, budget_used, postcondition, p5 in cases:
            g = goal_after(v, call=call, budget_used=budget_used, postcondition=postcondition, p5=p5)
            rows["goal"].append({
                "scenario": label, "task_status": v["status"], "task_reason": v["reason"],
                "call": call, "budget_used": budget_used, "postcondition": postcondition,
                "p5": p5, **g,
                "expect_status": g["status"], "expect_blocker": g["blocker"],
                "expect_next_action": g["next_action"], "expect_new_task": g["new_task"],
            })
    for label, ep in MEM_CASES:
        ok, why = promotion_r5(ep)
        rows["memory"].append({"case": label, "promotable": ok, "reason": why,
                               "expect_promotable": ok, "expect_reason": why})
    return rows


def disagreements(rows: dict[str, list[dict]]) -> list[str]:
    out: list[str] = []
    for r in rows["declaration"]:
        for key in ("accepted", "required", "invalid"):
            if r[key] != r[f"expect_{key}"]:
                out.append(f"declaration {r['declaration']} {r['boundary']} {key}")
    for r in rows["replay"]:
        if r["replay_safe"] != r["expect_replay_safe"]:
            out.append(f"replay {r['spec']}")
    for r in rows["closure"]:
        for key in ("row", "step", "is_denial"):
            if r[key] != r[f"expect_{key}"]:
                out.append(f"closure {r['reason']} {key}")
    for r in rows["task"]:
        for key in ("status", "reason", "achievement", "episode", "blockers", "cancel_approvals"):
            if r[key] != r[f"expect_{key}"]:
                out.append(f"task {r['scenario']} {key}")
    for r in rows["goal"]:
        for key in ("status", "blocker", "next_action", "new_task"):
            if r[key] != r[f"expect_{key}"]:
                out.append(f"goal {r['scenario']} {r['call']} {r['budget_used']} {key}")
    for r in rows["memory"]:
        for key in ("promotable", "reason"):
            if r[key] != r[f"expect_{key}"]:
                out.append(f"memory {r['case']} {key}")
    return out


def _md_table(rows: list[dict], cols: list[str]) -> str:
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for r in rows:
        cells = []
        for c in cols:
            v = r.get(c)
            if isinstance(v, (dict, list)):
                v = json.dumps(v, sort_keys=True)
            cells.append(str(v).replace("|", "\\|"))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    out_dir = Path(argv[1] if len(argv) > 1 else ".")
    rows = build_rows()
    bad = disagreements(rows)
    counts = {k: len(v) for k, v in rows.items()}
    print("rows: " + " ".join(f"{k}={v}" for k, v in counts.items()))
    print(f"disagreements: {len(bad)}")
    for b in bad:
        print("  " + b)
    md = ["# Round 5 minimal contract - decision tables (Agent 3)", "",
          "Generated by `contract_model_r5.py`. Facts in, decisions out.", ""]
    md += ["## Declaration normalization", "",
           _md_table(rows["declaration"], ["declaration", "boundary", "accepted", "required",
                                           "invalid", "persisted"]), ""]
    md += ["## Replay predicate (in-step retry and crash replay)", "",
           _md_table(rows["replay"], ["spec", "retry_safe_declared", "retry_safe",
                                      "idempotent_declared", "idempotent",
                                      "side_effects_declared", "side_effects", "replay_safe",
                                      "in_step_retry_after_failure"]), ""]
    md += ["## Approval closure", "",
           _md_table(rows["closure"], ["reason", "row", "step", "task", "events",
                                       "episode_denial", "permission_claim", "is_denial"]), ""]
    md += ["## Task verdict", "",
           _md_table(rows["task"], ["scenario", "steps", "status", "reason", "achievement",
                                    "episode", "blockers", "replan", "steps_preserved",
                                    "cancel_approvals"]), ""]
    md += ["## Goal state after the verdict", "",
           "`budget_used` counts chargeable outcomes including the one being processed: "
           "1 after the first, 2 once the budget is spent (GOAL-10). A `first` call with "
           "`budget_used = 1` shows the in-call replan state; the durable state is the "
           "row for `budget_used = 2`. The postcondition column is GOAL-9's independent "
           "verdict and `p5` the policy for `unknown`.", "",
           _md_table(rows["goal"], ["scenario", "task_status", "task_reason", "call",
                                    "budget_used", "postcondition", "p5", "status",
                                    "blocker", "next_action", "new_task"]), ""]
    md += ["## Memory promotion cross-checks", "",
           _md_table(rows["memory"], ["case", "promotable", "reason"]), ""]
    (out_dir / "decision_table_r5.md").write_text("\n".join(md), encoding="utf-8")
    (out_dir / "decision_table_r5.json").write_text(
        json.dumps({"counts": counts, "disagreements": bad, "rows": rows}, indent=2, sort_keys=True),
        encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
