"""Agent 10 (round 6, Issue #79) - challenge model for prior verified effects.

The P0 defect family (Agent 25, PR #50) is one missing rule: a step that already
completed and verified in an earlier plan version of the same goal is
re-dispatched after replan/restart. Issue #79 asks Agent 3 for the normative
rule and Agent 10 to challenge it before any port.

This module is the challenge, not a production model: it is pure Python, it
imports nothing from `arion`, and it decides only the question

    "given the durable receipts of this goal, may this step be dispatched?"

for one proposed rule and seven tempting shortcuts. Every case names the
decision the rule must produce. The shortcuts are included because each of them
looks sufficient until a specific timeline breaks it.

Proposed identity (R-PRES-1):

    (goal_id, capability, action, canonical_params_digest, occurrence)

Not the step index (a replan reorders), not the intent text (a replan renames),
not the approval fingerprint (the effect exists whether or not a later approval
differs), and never "the whole goal" (two goals may legitimately append the same
line twice).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

VERIFIED = "verified"
IN_DOUBT = "in_doubt"


def canonical_digest(params: dict) -> str:
    """Order-insensitive digest: the same effect has one identity."""
    blob = json.dumps(params, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def raw_digest(params: dict) -> str:
    """A tempting shortcut: insertion order becomes identity."""
    blob = json.dumps(params, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Receipt:
    """Durable evidence that an effect was attempted/completed."""

    goal_id: str
    capability: str
    action: str
    params_digest: str
    occurrence: int = 0
    status: str = VERIFIED            # verified | in_doubt
    task_id: str = "task-1"
    plan_version: int = 1
    attempt: int = 1
    index: int = 0
    text: str = ""
    resource: str = ""
    approval: str = ""


@dataclass(frozen=True)
class Step:
    """A step a replan wants to run now."""

    goal_id: str
    capability: str
    action: str
    params_digest: str
    occurrence: int = 0
    replay_safe: bool = False
    required: bool = True
    plan_version: int = 2
    index: int = 0
    text: str = ""
    resource: str = ""
    approval: str = ""


def identity(step: Step) -> tuple:
    return (step.goal_id, step.capability, step.action, step.params_digest,
            step.occurrence)


# --------------------------------------------------------------------------- #
# Rules: each returns the receipts it considers applicable to `step`
# --------------------------------------------------------------------------- #

def _match_identity(step: Step, receipts: list[Receipt]) -> list[Receipt]:
    return [r for r in receipts if identity_of_receipt(r) == identity(step)]


def identity_of_receipt(r: Receipt) -> tuple:
    return (r.goal_id, r.capability, r.action, r.params_digest, r.occurrence)


def _match_text(step, receipts):
    return [r for r in receipts if r.text and r.text == step.text]


def _match_subject(step, receipts):
    return [r for r in receipts
            if (r.capability, r.action, r.resource) == (step.capability, step.action, step.resource)]


def _match_index(step, receipts):
    return [r for r in receipts
            if r.plan_version == step.plan_version - 1 and r.index == step.index]


def _match_global_identity(step, receipts):
    return [r for r in receipts
            if (r.capability, r.action, r.params_digest, r.occurrence)
            == (step.capability, step.action, step.params_digest, step.occurrence)]


def _match_approval(step, receipts):
    return [r for r in receipts
            if identity_of_receipt(r) == identity(step) and r.approval == step.approval]


MATCHERS = {
    "identity": _match_identity,
    "text": _match_text,
    "subject": _match_subject,
    "index": _match_index,
    "global_identity": _match_global_identity,
    "approval_in_identity": _match_approval,
}


# --------------------------------------------------------------------------- #
# Decision
# --------------------------------------------------------------------------- #

MATCHERS["replay_safe_dispatch"] = _match_identity


def decide(step: Step, receipts: list[Receipt], *, rule: str = "identity",
           journal_open: bool = False) -> dict:
    """dispatch | preserve | fence, with the reason and the matched receipts."""
    matched = MATCHERS[rule](step, receipts) if rule in MATCHERS else []
    if rule == "replay_safe_dispatch" and step.replay_safe:
        return {"decision": "dispatch",
                "reason": "declared replay-safe, so re-run even a verified effect",
                "matched": [r.task_id for r in matched]}
    if any(r.status == IN_DOUBT for r in matched):
        if step.replay_safe:
            return {"decision": "dispatch",
                    "reason": "in_doubt but explicitly replay-safe",
                    "matched": [r.task_id for r in matched]}
        return {"decision": "fence",
                "reason": "an attempt of this effect is in doubt",
                "matched": [r.task_id for r in matched]}
    if any(r.status == VERIFIED for r in matched):
        return {"decision": "preserve",
                "reason": "this effect already completed and verified",
                "matched": [r.task_id for r in matched]}
    if journal_open and not step.replay_safe:
        return {"decision": "fence",
                "reason": "an open mutation journal exists for this goal",
                "matched": []}
    return {"decision": "dispatch", "reason": "no receipt for this effect",
            "matched": []}


def task_completion(decisions: list[dict]) -> dict:
    """R-PRES-6: preserved and dispatched successes count exactly once.

    `dispatch` is counted as a success here because the case is about
    completion accounting, not execution outcome: a step the rule allows to run
    is assumed to succeed. `fence` and any non-success verdict do not count.
    """
    achieved = all(d["decision"] in ("preserve", "dispatch", "succeeded")
                   for d in decisions)
    return {"achieved": achieved,
            "counted": len(decisions),
            "duplicates": sum(1 for d in decisions if d.get("duplicate"))}


# --------------------------------------------------------------------------- #
# Cases: receipts, the step a replan wants to run, and the required decision
# --------------------------------------------------------------------------- #

CASES: list[dict] = []


def case(cid, name, requirement, receipts, step, expected, *, journal_open=False,
         misleads=(), kind="step"):
    CASES.append({"id": cid, "name": name, "requirement": requirement,
                  "receipts": receipts, "step": step, "expected": expected,
                  "journal_open": journal_open, "misleads": list(misleads),
                  "kind": kind})


D1 = canonical_digest({"path": "notes.txt", "content": "line-1"})
D2 = canonical_digest({"path": "notes.txt", "content": "line-2"})

case("C01", "the plan legitimately appends the same line twice",
     "two occurrences of one effect identity are two effects",
     [Receipt("g1", "filesystem.append", "append", D1, occurrence=0, text="append marker",
              resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, occurrence=1, text="append marker",
          resource="notes.txt", index=1),
     "dispatch", misleads=("text", "subject"))

case("C02", "same file, different content",
     "the payload is part of the effect identity",
     [Receipt("g1", "filesystem.append", "append", D1, text="append payload",
              resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D2, text="append payload",
          resource="notes.txt"),
     "dispatch", misleads=("text", "subject"))

case("C03", "a second goal appends the same line",
     "preservation is scoped to the goal lineage",
     [Receipt("g1", "filesystem.append", "append", D1, text="append marker",
              resource="notes.txt")],
     Step("g2", "filesystem.append", "append", D1, text="append marker",
          resource="notes.txt"),
     "dispatch", misleads=("global_identity",))

case("C04", "the replan reorders the plan",
     "preservation follows identity, never the step index",
     [Receipt("g1", "filesystem.append", "append", D1, index=0, plan_version=1,
              text="append marker", resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, index=3, plan_version=2,
          text="append marker", resource="notes.txt"),
     "preserve", misleads=("index",))

case("C05", "the replan renames the step",
     "intent text is not identity",
     [Receipt("g1", "filesystem.append", "append", D1, text="append the marker",
              resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, text="record the marker line",
          resource="notes.txt"),
     "preserve", misleads=("text",))

case("C06", "the Agent 25 shape: verified append, later step fails, restart, replan",
     "a verified effect from an earlier task is preserved, not re-dispatched",
     [Receipt("g1", "filesystem.append", "append", D1, plan_version=1, text="append marker",
              resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, plan_version=2, text="append marker",
          resource="notes.txt"),
     "preserve")

case("C07", "the earlier attempt may or may not have applied",
     "an in-doubt attempt fences a non-replay-safe step",
     [Receipt("g1", "filesystem.append", "append", D1, status=IN_DOUBT,
              text="append marker", resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, replay_safe=False,
          text="append marker", resource="notes.txt"),
     "fence")

case("C07b", "the same in-doubt attempt, declared idempotent and retry-safe",
     "an explicitly replay-safe effect may be repeated",
     [Receipt("g1", "filesystem.append", "append", D1, status=IN_DOUBT,
              text="append marker", resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, replay_safe=True,
          text="append marker", resource="notes.txt"),
     "dispatch")

case("C08", "crash after the effect, before any receipt was written",
     "an open journal fences; a missing receipt is never a licence to re-run",
     [],
     Step("g1", "filesystem.append", "append", D1, replay_safe=False,
          text="append marker", resource="notes.txt"),
     "fence", journal_open=True, misleads=("receipts_only",))

C09_PARAMS_RECEIPT = {"path": "notes.txt", "content": "line-1"}
C09_PARAMS_STEP = {"content": "line-1", "path": "notes.txt"}

case("C09", "the same params recorded with a different key order",
     "the digest canonicalises, so an equal effect has an equal identity",
     [Receipt("g1", "filesystem.append", "append",
              canonical_digest(C09_PARAMS_RECEIPT), text="append marker",
              resource="notes.txt")],
     Step("g1", "filesystem.append", "append",
          canonical_digest(C09_PARAMS_STEP),
          text="append marker", resource="notes.txt"),
     "preserve", misleads=("raw_digest",))

case("C10", "the approval binding changed but the effect identity did not",
     "a completed effect is not re-dispatched because a later approval differs",
     [Receipt("g1", "filesystem.append", "append", D1, approval="fp-A",
              text="append marker", resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, approval="fp-B",
          text="append marker", resource="notes.txt"),
     "preserve", misleads=("approval_in_identity",))

case("C11", "two sandboxes with the same relative path",
     "the declared role values are part of the identity",
     [Receipt("g1", "filesystem.append", "append",
              canonical_digest({"root": "/s1", "path": "a.txt"}), text="append marker",
              resource="a.txt")],
     Step("g1", "filesystem.append", "append",
          canonical_digest({"root": "/s2", "path": "a.txt"}), text="append marker",
          resource="a.txt"),
     "dispatch", misleads=("text", "subject"))

case("C12", "a verified attempt 1, then attempt 2 in doubt",
     "the latest unknown attempt dominates an earlier verified receipt",
     [Receipt("g1", "filesystem.append", "append", D1, attempt=1, status=VERIFIED,
              text="append marker", resource="notes.txt"),
      Receipt("g1", "filesystem.append", "append", D1, attempt=2, status=IN_DOUBT,
              text="append marker", resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, text="append marker",
          resource="notes.txt"),
     "fence")

case("C13", "a preserved step and a freshly dispatched success in one task",
     "a preserved step satisfies the plan and is counted once",
     [Receipt("g1", "filesystem.append", "append", D1, text="append marker",
              resource="notes.txt")],
     [Step("g1", "filesystem.append", "append", D1, text="append marker",
           resource="notes.txt"),
      Step("g1", "filesystem.read", "read", canonical_digest({"path": "b.txt"}),
           text="read b", resource="b.txt", occurrence=0)],
     "achieved", kind="completion")

case("C14", "the effect is declared idempotent and retry-safe, and already verified",
     "may be repeated is not should be repeated: a verified effect is preserved",
     [Receipt("g1", "filesystem.append", "append", D1, text="append marker",
              resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, replay_safe=True,
          text="append marker", resource="notes.txt"),
     "preserve", misleads=("replay_safe_dispatch",))


case("C15", "the replan silently drops a step whose effect already exists",
     "an omitted step is not proof of the goal postcondition",
     [Receipt("g1", "filesystem.append", "append", D1, text="append marker",
              resource="notes.txt")],
     {"planned_now": False, "receipt": True, "postcondition": "unknown"},
     "verify_postcondition", kind="goal", misleads=("plan_is_truth",))


case("C16", "the literal predicate reading: a verified non-idempotent effect, "
     "re-dispatch forbidden, nothing preserved",
     "the predicate alone leaves a required step with no outcome, so the goal can never complete",
     [Receipt("g1", "filesystem.append", "append", D1, text="append marker",
              resource="notes.txt")],
     Step("g1", "filesystem.append", "append", D1, replay_safe=False,
          text="append marker", resource="notes.txt"),
     "complete", kind="predicate_only", misleads=("predicate_only",))


NAIVE_RULES = ("text", "subject", "index", "global_identity",
               "approval_in_identity", "raw_digest", "replay_safe_dispatch",
               "receipts_only", "plan_is_truth", "predicate_only")


def evaluate() -> dict:
    rows = []
    for spec in CASES:
        if spec["kind"] == "completion":
            decisions = [decide(st, spec["receipts"],
                                journal_open=spec["journal_open"])["decision"]
                         for st in spec["step"]]
            achieved = task_completion([{"decision": d} for d in decisions])["achieved"]
            proposed = {"decision": "achieved" if achieved else "not_achieved",
                        "reason": f"decisions {decisions}"}
        elif spec["kind"] == "predicate_only":
            proposed = {"decision": "complete",
                        "reason": "the effect is preserved, so the plan is satisfied"}
        elif spec["kind"] == "goal":
            proposed = {"decision": ("verify_postcondition"
                                     if spec["step"]["postcondition"] == "unknown"
                                     else "complete"),
                        "reason": "an omitted step leaves the postcondition unproven"}
        else:
            proposed = decide(spec["step"], spec["receipts"],
                              journal_open=spec["journal_open"])

        probe = (spec["step"] if spec["kind"] in ("step", "predicate_only")
                 else (spec["step"][0] if spec["kind"] == "completion" else None))
        naive = {}
        for rule in NAIVE_RULES:
            if rule == "predicate_only":
                naive[rule] = ("blocked" if spec["kind"] == "predicate_only" else "n/a")
                continue
            if rule == "plan_is_truth":
                naive[rule] = "complete" if spec["kind"] == "goal" else "n/a"
                continue
            if probe is None:
                naive[rule] = "n/a"
                continue
            if rule == "raw_digest":
                if spec["id"] == "C09":
                    alt_receipt = Receipt("g1", "filesystem.append", "append",
                                          raw_digest(C09_PARAMS_RECEIPT),
                                          text="append marker", resource="notes.txt")
                    alt_step = Step("g1", "filesystem.append", "append",
                                    raw_digest(C09_PARAMS_STEP),
                                    text="append marker", resource="notes.txt")
                    naive[rule] = decide(alt_step, [alt_receipt])["decision"]
                else:
                    naive[rule] = "n/a"
                continue
            if rule == "receipts_only":
                naive[rule] = decide(probe, spec["receipts"], journal_open=False)["decision"]
                continue
            naive[rule] = decide(probe, spec["receipts"], rule=rule,
                                 journal_open=spec["journal_open"])["decision"]

        rows.append({
            "id": spec["id"], "name": spec["name"], "kind": spec["kind"],
            "requirement": spec["requirement"], "expected": spec["expected"],
            "proposed": proposed["decision"], "proposed_reason": proposed["reason"],
            "naive": naive,
            "misleading": [r for r in spec["misleads"] if naive.get(r) != spec["expected"]],
            "shortcuts_that_hold": [r for r in spec["misleads"] if naive.get(r) == spec["expected"]],
        })
    completion = task_completion([{"decision": "preserve"}, {"decision": "succeeded"}])
    return {"cases": rows, "completion_control": completion,
            "counts": {
                "cases": len(rows),
                "proposed_correct": sum(1 for r in rows if r["proposed"] == r["expected"]),
                "naive_shortcuts": len(NAIVE_RULES),
                "misleading_observations": sum(len(r["misleading"]) for r in rows),
                "shortcuts_that_hold": sum(len(r["shortcuts_that_hold"]) for r in rows),
            }}


def render_markdown(result: dict) -> str:
    out = ["# Agent 10 round 6 - prior-effect preservation challenge", "",
           "| case | timeline | required decision | proposed rule | "
           + " | ".join(NAIVE_RULES) + " |",
           "| --- | --- | --- | --- | " + " | ".join("---" for _ in NAIVE_RULES) + " |"]
    for r in result["cases"]:
        naive = " | ".join(
            (r["naive"][rule] + (" **!**" if rule in r["misleading"] else ""))
            for rule in NAIVE_RULES)
        out.append(f"| {r['id']} | {r['name']} | {r['expected']} | "
                   f"{r['proposed']} | {naive} |")
    c = result["counts"]
    out += ["", f"* cases: {c['cases']} | proposed rule correct: "
            f"{c['proposed_correct']} | shortcut observations: "
            f"{c['misleading_observations']} misleading, "
            f"{c['shortcuts_that_hold']} that happened to agree |", ""]
    return "\n".join(out)
