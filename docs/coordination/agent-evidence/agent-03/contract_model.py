"""Agent 3 - implementation-independent reference model of the normative
outcome / promotion contract (Issue #45, 2026-12-05).

Pure Python: no `arion` import and no I/O. It consumes FACTS about a step and
returns DECISIONS. It is the executable form of the decision table in
`docs/coordination/agent-reports/agent-03-normative-contract-decision-table-2026-12-05.md`.

Run as a script to regenerate the decision table:

    python3 docs/coordination/agent-evidence/agent-03/contract_model.py OUT_DIR

Revision 2 (2026-12-05, after Agent 10's challenge, PR #48) adds the execution
record (EXEC-1..3), the label rule (V-AUTH-5), conflicting observations
(OBS-1), the goal postcondition (GOAL-9) and the two-slot active view (MEM-5).
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

STEP_OUTCOMES = ("succeeded", "failed", "skipped", "not_run", "denied",
                 "unverifiable", "in_doubt")
ACHIEVEMENTS = ("achieved", "partial", "not_achieved", "unverified", "in_doubt")
EPISODE_LABELS = ("completed", "failed", "denied", "recovered")
KNOWN_POLICIES = ("non_empty", "schema_keys", "write_verified", "append_verified",
                  "http_status_ok")
AUTHORITATIVE_AUTHORITIES = ("explicit", "registry")
UNCERTAIN_MUTATIONS = ("attempted", "requires_recovery", "in_doubt")
EXECUTION_EVIDENCE = ("capability.executed", "observation.recorded",
                      "mutation.attempted", "mutation.succeeded", "mutation.failed",
                      "mutation.requires_recovery", "mutation.in_doubt",
                      "verification.passed", "verification.failed")
CLAIMS = ("prefer", "avoid", "denied", "none")
POSTCONDITIONS = ("satisfied", "unknown", "unsatisfied")


@dataclass(frozen=True)
class StepFacts:
    """Everything the contract is allowed to read about one step.

    Every field is a durable fact. Nothing here is a label the contract trusts:
    `status` is a lifecycle label, `persisted_outcome` is a cache, and
    `verification_passed` is the durable, step- and attempt-correlated
    verification verdict (True = `verification.passed`, False =
    `verification.failed`, None = no such event).
    """
    index: int = 0
    required: object = True              # bool; anything else is a legacy row
    status: str = "succeeded"            # lifecycle label, never an outcome
    attempts: int = 0
    result_present: bool = False
    declared_ok: str = "absent"          # absent | true | false | other
    status_code: object = None           # integer "status" in the observation
    error_shaped: bool = False           # truthy top-level "error", no ok is True
    policy: object = "non_empty"
    policy_checks_something: bool = True  # schema_keys needs a non-empty keys list
    verification_passed: object = None    # True | False | None (no evidence)
    authority: str = "explicit"           # explicit | registry | historical_default
    author_declared: bool = True          # policy in ActionSpec.trusted_verification (C-3)
    mutating: bool = False
    denial_event: bool = False            # step-correlated authorization refusal
    execution_evidence: bool = False      # correlated execution events
    last_mutation: object = None          # last mutation ledger entry for the step
    recovered: object = None              # step.recovered decision: retry | in_doubt
    explicitly_replay_safe: object = None  # True | False | None (undeclared)
    persisted_outcome: object = None      # engine-written PlanStep.outcome
    conflicting_observation: bool = False  # two verified observations disagree
    subject: str = "probe.tool/run"       # capability/action|resource


def is_required(f: StepFacts) -> bool:
    """R-REQ: only an explicit boolean False makes a step optional."""
    return f.required if isinstance(f.required, bool) else True


def _ran(f: StepFacts) -> bool:
    """EXEC-1: an execution attempt is a counter >= 1 or a correlated event."""
    return f.attempts >= 1 or f.execution_evidence


def _unsettled(f: StepFacts) -> bool:
    """IN-DOUBT-3: the ledger's last entry for the step settles nothing.

    C-7 scopes this to non-retry-safe work: an explicitly replay-safe action
    can be repeated, so its own ledger entry cannot create a recovery fence.
    """
    return (f.last_mutation in UNCERTAIN_MUTATIONS
            and f.explicitly_replay_safe is not True)


def _derive(f: StepFacts) -> str:
    """The outcome from the row's own facts (S-OUT, V-AUTH, DENY, POL, OBS)."""
    if f.status == "pending":
        return "not_run"
    if f.status == "running":
        if f.explicitly_replay_safe is True:
            return "not_run"                      # DISPATCH-2: safe to repeat
        if not _ran(f) and f.last_mutation is None and not f.result_present:
            return "not_run"                      # no dispatch record: nothing happened
        return "in_doubt"                         # IN-DOUBT-1
    if f.status == "skipped":
        return "skipped"
    if f.status == "succeeded":
        if _unsettled(f):
            return "in_doubt"                     # IN-DOUBT-3
        if not _ran(f) and not f.result_present:
            return "not_run"                      # EXEC-1: nothing ran
        if not _ran(f) or not f.result_present:
            return "unverifiable"                 # EXEC-2: no attempt record / no result
        if f.declared_ok == "false":
            return "failed"                       # V-AUTH-2
        if f.declared_ok == "other":
            return "unverifiable"
        if isinstance(f.status_code, int) and not isinstance(f.status_code, bool) \
                and not 200 <= f.status_code < 300:
            return "failed"                       # V-AUTH-2b
        if f.error_shaped:
            return "failed"                       # V-AUTH-2c
        if f.conflicting_observation:
            return "unverifiable"                 # OBS-1
        if f.policy not in KNOWN_POLICIES or not f.policy_checks_something:
            return "unverifiable"                 # V-AUTH-1, V-AUTH-1b
        if f.verification_passed is False:
            return "failed"
        if f.verification_passed is None:
            return "unverifiable"                 # EXEC-3: no verification evidence
        if f.authority not in AUTHORITATIVE_AUTHORITIES:
            return "unverifiable"                 # V-AUTH-4
        if f.mutating and not f.author_declared:
            return "unverifiable"                 # V-AUTH-3
        return "succeeded"
    # status == failed
    if f.denial_event:
        return "denied"                           # DENY-1
    if _unsettled(f):
        return "in_doubt"
    if f.recovered == "in_doubt":
        return "in_doubt"
    if not (_ran(f) or f.result_present):
        return "not_run"                          # S-OUT-4: nothing ran
    return "failed"


def step_outcome(f: StepFacts) -> str:
    """The canonical outcome of one step, label included (V-AUTH-5).

    The persisted label is a cache. It may only TAKE AWAY: it can lower a
    SUCCEEDED derivation to UNVERIFIABLE (no claim of any kind) or to IN_DOUBT
    (the floor, a recovery fence). It can never raise a non-success, never
    assert a specific failure / denial / skip fact, and never change IN_DOUBT.
    """
    derived = _derive(f)
    label = f.persisted_outcome
    if not isinstance(label, str) or label not in STEP_OUTCOMES or label == derived:
        return derived
    if derived == "in_doubt" or label == "in_doubt":
        return "in_doubt"                         # V-AUTH-5b
    if derived == "succeeded":
        return "unverifiable"                     # V-AUTH-5c
    return derived                                # V-AUTH-5d: ignored


def label_conflict(f: StepFacts) -> bool:
    """True when the persisted label is not the outcome (integrity violation)."""
    label = f.persisted_outcome
    return label is not None and label != step_outcome(f)


def recovery_open(steps: list[StepFacts]) -> bool:
    """A recovery obligation is open on any step, required or optional."""
    return any(step_outcome(f) == "in_doubt" for f in steps)


def task_verdict(steps: list[StepFacts]) -> dict:
    """TASK-1..5: the verdict over REQUIRED steps only."""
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
    return {
        "achievement": achievement,
        "achieved": achievement == "achieved",
        "reason": reason,
        "outcomes": outcomes,
        "required": [f.index for f in required],
        "blocking": [f.index for f in required if outcomes[f.index] != "succeeded"],
        "optional_not_done": [f.index for f in optional if outcomes[f.index] != "succeeded"],
        "optional_in_doubt": [f.index for f in optional if outcomes[f.index] == "in_doubt"],
        "recovery_open": recovery_open(steps),
        "label_conflicts": [f.index for f in steps if label_conflict(f)],
    }


def task_terminal(steps: list[StepFacts]) -> dict:
    """TASK-8/9: status, completion event and the one `task.outcome` detail."""
    v = task_verdict(steps)
    if v["achieved"] and v["recovery_open"]:
        status, event = "fenced", None
    elif v["achieved"]:
        status, event = "completed", "task.completed"
    else:
        status, event = "failed", "task.failed"
    return {"status": status, "event": event, "detail": v}


REQUIRED_WORK_BUDGET = 2  # consecutive non-success tasks per required index


def _goal(action: str, state: str, blocker: str | None, v: dict,
          postcondition: str) -> dict:
    """GOAL-6/C-11: a later `run_goal` never starts a task for this goal.

    `replan_allowed` is the in-loop decision; the external one is always False.
    """
    return {"next_action": action, "state": state, "blocker": blocker,
            "replan_allowed": action == "replan", "new_task_on_repeat": False,
            "achievement": v["achievement"], "postcondition": postcondition}


def goal_decision(steps: list[StepFacts], prior_unsuccessful: int = 0,
                  budget: int = REQUIRED_WORK_BUDGET,
                  postcondition: str = "unknown") -> dict:
    """GOAL-1..9 for one authoritative task of the latest plan version.

    `postcondition` is the goal layer's independent verdict on the goal's
    expected postcondition ("satisfied" | "unknown" | "unsatisfied"). The
    default is "unknown": a goal is never completed because a task completed.
    """
    v = task_verdict(steps)
    outcomes = v["outcomes"]
    req = [outcomes[i] for i in v["required"]]
    if v["recovery_open"]:
        return _goal("recovery_required", "blocked", "recovery_required", v, postcondition)
    if "denied" in req:
        return _goal("authorization_denied", "blocked", "authorization_denied", v, postcondition)
    if "skipped" in req:
        return _goal("skipped_work", "blocked", "work_skipped", v, postcondition)
    if v["achieved"]:
        if postcondition == "satisfied":
            return _goal("complete", "completed", None, v, postcondition)
        if postcondition == "unknown":
            return _goal("verify_postcondition", "active", None, v, postcondition)
        blocker = "postcondition_unsatisfied"        # GOAL-9
    else:
        blocker = {"failed": "required_work_failed",
                   "unverifiable": "required_work_unverified",
                   "not_run": "required_work_not_executed"}.get(
                       next((o for o in req if o != "succeeded"), "failed"),
                       "required_work_failed")
    if prior_unsuccessful + 1 >= budget:
        return _goal("blocked", "blocked", blocker, v, postcondition)
    return _goal("replan", "active", None, v, postcondition)


def episode_label(steps: list[StepFacts], mid_execution_resume: bool = False) -> str | None:
    """The legacy `Episode.outcome` label (written, never read as authority)."""
    t = task_terminal(steps)
    v = t["detail"]
    if t["status"] == "fenced":
        return None                      # no episode until the task is terminal
    if t["status"] == "completed":
        return "recovered" if mid_execution_resume else "completed"
    if any(step_outcome(f) == "denied" for f in steps if is_required(f)):
        return "denied"                  # DENY-5: denial is why the task failed
    return "failed"


def memory_decisions(steps: list[StepFacts]) -> dict:
    """MEM-3/4/6/10: what an episode built from these steps may teach."""
    v = task_verdict(steps)
    if task_terminal(steps)["status"] == "fenced":
        return {"positive": [], "negative": [], "permission": []}
    positive = [f.subject for f in steps
                if is_required(f) and step_outcome(f) == "succeeded"] if v["achieved"] else []
    negative = [f.subject for f in steps if step_outcome(f) == "failed"]
    permission = [f.subject for f in steps
                  if is_required(f) and step_outcome(f) == "denied"]
    return {"positive": positive, "negative": negative, "permission": permission}


def subject_claims(steps: list[StepFacts]) -> dict[str, str]:
    """The per-subject claim one episode makes (MEM-3/4/6).

    Precedence when one subject appears twice in a task: prefer > denied >
    avoid > none.
    """
    mem = memory_decisions(steps)
    claims = {f.subject: "none" for f in steps}
    for subject in mem["negative"]:
        claims[subject] = "avoid"
    for subject in mem["permission"]:
        claims[subject] = "denied"
    for subject in mem["positive"]:
        claims[subject] = "prefer"
    return claims


def active_view(history: list[dict]) -> dict:
    """MEM-5: one EFFECTIVE claim per subject, newest evidence wins.

    `history` rows are `{"subject", "created_at", "episode_id", "claim"}` with
    claim in CLAIMS. Two slots are kept per subject:

      * achievability - `prefer` / `avoid` / `none` (inconclusive);
      * permission    - `denied`, cleared by a later `prefer`.

    A denial never speaks to achievability and an achievability claim never
    speaks to permission, so one slot cannot silently overwrite the other. The
    effective claim is `denied` when the permission slot is set, otherwise the
    achievability claim. Nothing is erased: the history is the caller's.
    """
    best_ach: dict[str, dict] = {}
    best_perm: dict[str, dict] = {}
    for row in sorted(history, key=lambda r: (r["created_at"], r["claim"] == "prefer")):
        subject, claim = row["subject"], row["claim"]
        if claim == "denied":
            best_perm[subject] = row
            continue
        best_ach[subject] = row
        if claim == "prefer":
            best_perm.pop(subject, None)     # MEM-5c: verified success clears a denial
    out: dict[str, dict] = {}
    for subject in {**best_ach, **best_perm}:
        ach, perm = best_ach.get(subject), best_perm.get(subject)
        achievability = ach["claim"] if ach else None
        permission = "denied" if perm else None
        effective = permission or (achievability if achievability in ("prefer", "avoid") else None)
        deciding = perm if permission else ach
        out[subject] = {"effective": effective, "achievability": achievability,
                        "permission": permission,
                        "episode_id": deciding["episode_id"] if deciding else None,
                        "created_at": deciding["created_at"] if deciding else None}
    return out


# --------------------------------------------------------------------------- #
# Decision table
# --------------------------------------------------------------------------- #

def _nominal(outcome: str, index: int, required: bool) -> StepFacts:
    """A step whose facts produce `outcome` under the model."""
    base = dict(index=index, required=required, subject=f"cap{index}/act|res{index}")
    ok = dict(status="succeeded", attempts=1, result_present=True,
              execution_evidence=True, verification_passed=True, **base)
    if outcome == "succeeded":
        return StepFacts(**ok)
    if outcome == "skipped":
        return StepFacts(status="skipped", **base)
    if outcome == "failed":
        return StepFacts(status="failed", attempts=1, execution_evidence=True, **base)
    if outcome == "denied":
        return StepFacts(status="failed", denial_event=True, **base)
    if outcome == "unverifiable":
        return StepFacts(policy="totally_unknown", **ok)
    if outcome == "not_run":
        return StepFacts(status="failed", **base)
    if outcome == "in_doubt":
        return StepFacts(status="failed", attempts=1, execution_evidence=True,
                         last_mutation="attempted", **base)
    if outcome == "running_undeclared":
        return StepFacts(status="running", attempts=1, **base)
    if outcome == "running_declared":
        return StepFacts(status="running", attempts=1, explicitly_replay_safe=True, **base)
    if outcome == "running_undispatched":
        return StepFacts(status="running", **base)
    if outcome == "conflict":
        return StepFacts(conflicting_observation=True, **ok)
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
}


def build_steps(req: list[str], opt: list[str]) -> list[StepFacts]:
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
            rows.append({
                "required": rname, "optional": oname,
                "outcomes": {f.index: step_outcome(f) for f in steps},
                "achievement": term["detail"]["achievement"],
                "task_status": term["status"], "event": term["event"],
                "goal_action": goal["next_action"], "goal_state": goal["state"],
                "blocker": goal["blocker"],
                "episode": episode_label(steps),
                "positive": mem["positive"], "negative": mem["negative"],
                "permission": mem["permission"],
            })
    return rows


def step_rows() -> list[dict]:
    """One row per nominal step shape: the facts and the outcome they produce."""
    rows = []
    for outcome in ("succeeded", "failed", "skipped", "not_run", "denied",
                    "unverifiable", "in_doubt", "running_undeclared",
                    "running_declared", "running_undispatched", "conflict"):
        f = _nominal(outcome, 0, True)
        rows.append({"shape": outcome, "status": f.status, "attempts": f.attempts,
                     "result_present": f.result_present,
                     "execution_evidence": f.execution_evidence,
                     "verification_passed": f.verification_passed,
                     "last_mutation": f.last_mutation,
                     "explicitly_replay_safe": f.explicitly_replay_safe,
                     "conflicting_observation": f.conflicting_observation,
                     "outcome": step_outcome(f)})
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
        return {"episode_id": eid, "subject": subject, "created_at": created,
                "claim": claim}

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
    """Markdown table cells cannot contain a bare pipe (the subject key has one)."""
    return str(text).replace("|", "\\|")


def render_markdown() -> str:
    out = ["# Decision table (generated by contract_model.py)", "",
           "## 1. Task / goal / achievement / memory", "",
           "Goal columns assume the goal postcondition is `satisfied`; see section 4.",
           "",
           "| required | optional | step outcomes | achievement | task status | completion event | goal next_action | goal state | blocker | episode label | memory + / - / permission |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in decision_rows():
        outcomes = ", ".join(f"{i}:{o}" for i, o in sorted(r["outcomes"].items())) or "-"
        mem = (f"+{len(r['positive'])} / -{len(r['negative'])} / "
               f"p{len(r['permission'])}")
        out.append(f"| {r['required']} | {r['optional']} | {outcomes} | "
                   f"{r['achievement']} | {r['task_status']} | {r['event'] or '-'} | "
                   f"{r['goal_action']} | {r['goal_state']} | {r['blocker'] or '-'} | "
                   f"{r['episode'] or '-'} | {mem} |")
    out += ["", "## 2. Step shapes", "",
            "| shape | status | attempts | result | execution evidence | verification | last mutation | replay-safe | conflict | outcome |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in step_rows():
        out.append(f"| {r['shape']} | {r['status']} | {r['attempts']} | "
                   f"{r['result_present']} | {r['execution_evidence']} | "
                   f"{r['verification_passed']} | {r['last_mutation'] or '-'} | "
                   f"{r['explicitly_replay_safe']} | {r['conflicting_observation']} | "
                   f"{r['outcome']} |")
    out += ["", "## 3. Bounded policy for unsuccessful required work", "",
            "| blocking outcome | prior unsuccessful tasks | next_action | goal state | blocker | replan allowed | new task on a later run_goal |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in bounded_rows():
        out.append(f"| {r['blocking_outcome']} | {r['prior_unsuccessful']} | "
                   f"{r['next_action']} | {r['state']} | {r['blocker'] or '-'} | "
                   f"{r['replan_allowed']} | {r['new_task_on_repeat']} |")
    out += ["", "## 4. Goal postcondition (task achieved)", "",
            "| postcondition | prior unsuccessful tasks | next_action | goal state | blocker | replan allowed | new task on a later run_goal |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in postcondition_rows():
        out.append(f"| {r['postcondition']} | {r['prior_unsuccessful']} | "
                   f"{r['next_action']} | {r['state']} | {r['blocker'] or '-'} | "
                   f"{r['replan_allowed']} | {r['new_task_on_repeat']} |")
    out += ["", "## 5. Later-success correction (active view per subject)", "",
            "| case | episodes | active claims |", "| --- | --- | --- |"]
    for r in correction_rows():
        claims = "; ".join(
            f"{s} -> {v['effective'] or 'no claim'} "
            f"(achievability={v['achievability']}, permission={v['permission']}, "
            f"{v['episode_id']})"
            for s, v in sorted(r["active"].items()))
        out.append(f"| {r['case']} | {r['history']} | {_cell(claims)} |")
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    out_dir = Path(argv[1]) if len(argv) > 1 else Path(".")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "decision_table.md").write_text(render_markdown(), encoding="utf-8")
    payload = {"decision_rows": decision_rows(), "step_rows": step_rows(),
               "bounded_rows": bounded_rows(), "postcondition_rows": postcondition_rows(),
               "correction_rows": correction_rows(),
               "required_work_budget": REQUIRED_WORK_BUDGET}
    (out_dir / "decision_table.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"rows: decision={len(payload['decision_rows'])} "
          f"step={len(payload['step_rows'])} "
          f"bounded={len(payload['bounded_rows'])} "
          f"postcondition={len(payload['postcondition_rows'])} "
          f"correction={len(payload['correction_rows'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
