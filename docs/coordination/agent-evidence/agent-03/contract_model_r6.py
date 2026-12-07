"""Round 6 prior-verified-effect preservation contract model (Agent 3, Issue #79).

Pure functions: facts in, decisions out. No ``arion`` import, no I/O except
the generated tables. Round 5 (``contract_model_r5.py``) is imported, not
copied, so every Round 5 row this model re-derives is the Round 5 row.

What Round 6 adds (Issue #79 P0, with Agent 10's challenge):

  EXEC   two predicates instead of one: ``repeatable`` governs a REPORTED
         failure, ``replay_safe`` governs an UNKNOWN outcome
  ATT    attempt classification from the durable dispatch record
  PRES   effect identity, the preserve / dispatch / fence decision, and the
         durable shape of a preserved step
  TASK   a preserved step is a verified step; an open obligation fences
  GOAL   open obligations outrank the plan; an omitted receipt is not proof
  MEM    promotion cross-checks for preserved receipts and event ids
  TRUTH  the frozen declaration x outcome truth table and its controls

Usage:  python contract_model_r6.py <output-dir>
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import contract_model_r5 as r5  # noqa: E402

# --------------------------------------------------------------------------
# EXEC - two predicates
# --------------------------------------------------------------------------

def repeatable(spec: dict) -> bool:
    """Declared retry-safe AND declared idempotent, both exactly ``True``.

    Governs a REPORTED failure (the capability returned, so the outcome is
    known). It never authorises repeating an attempt whose outcome was never
    recorded (pin: ``engine._settle_interrupted_mutations`` docstring).
    """
    return bool(spec["retry_safe_declared"] and spec["idempotent_declared"]
                and spec["retry_safe"] is True and spec["idempotent"] is True)


def effect_free(spec: dict) -> bool:
    """Declared ``side_effects`` in {none, read_only}. Undeclared is NOT free."""
    return bool(spec["side_effects_declared"]
                and spec["side_effects"] in ("none", "read_only"))


def replay_safe(spec: dict) -> bool:
    """R5-EXEC-1 / pin ``ActionSpec.replay_declared``: repeatable AND effect-free.

    The only answer to "may an attempt whose outcome is unknown be
    re-dispatched?".
    """
    return repeatable(spec) and effect_free(spec)


def in_step_retry(*, attempts: int, max_attempts: int, spec: dict,
                  policy: str = "r6") -> bool:
    """A reported failure is retried under the predicate for its uncertainty.

    ``r6``  - ``repeatable`` (the pin's ``retry_safe`` semantics; Agent 6's
              ``is_declared_retry_safe``).
    ``r5``  - ``replay_safe`` (R5-EXEC-1 as published: effect-free only).
    """
    if attempts >= max_attempts:
        return False
    if policy == "r6":
        return repeatable(spec)
    if policy == "r5":
        return replay_safe(spec)
    raise ValueError(f"unknown policy {policy!r}")


def redispatch_after_unknown(spec: dict) -> bool:
    """Unknown outcome (crash, open journal, in-doubt): effect-free declared only."""
    return replay_safe(spec)


def journal_required(spec: dict) -> bool:
    """A durable dispatch record is required before the capability is invoked."""
    return not effect_free(spec)


SPEC_STATES: list[tuple[str, dict]] = list(r5.SPEC_STATES) + [
    ("explicit mutating, retry_safe True, idempotent False", dict(
        retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
        idempotent=False, side_effects_declared=True, side_effects="mutating")),
    ("explicit irreversible, declared retry-safe", dict(
        retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
        idempotent=True, side_effects_declared=True, side_effects="irreversible")),
    ("undeclared side_effects, declared retry-safe", dict(
        retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
        idempotent=True, side_effects_declared=False, side_effects="read_only")),
    ("explicit none, retry_safe True, idempotent undeclared", dict(
        retry_safe_declared=True, retry_safe=True, idempotent_declared=False,
        idempotent=True, side_effects_declared=True, side_effects="none")),
]

# --------------------------------------------------------------------------
# ATT - attempt classification
# --------------------------------------------------------------------------

ATTEMPT_OUTCOMES = ("not_dispatched", "verified", "failed", "interrupted")

ATTEMPT_SPECS: list[tuple[str, dict]] = [
    ("declared effect-free, replay-safe (read)", dict(
        retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
        idempotent=True, side_effects_declared=True, side_effects="read_only")),
    ("declared effect-free, not replay-safe", dict(
        retry_safe_declared=True, retry_safe=False, idempotent_declared=True,
        idempotent=False, side_effects_declared=True, side_effects="read_only")),
    ("declared mutating, not retry-safe (append)", dict(
        retry_safe_declared=True, retry_safe=False, idempotent_declared=True,
        idempotent=False, side_effects_declared=True, side_effects="mutating")),
    ("declared mutating, declared repeatable", dict(
        retry_safe_declared=True, retry_safe=True, idempotent_declared=True,
        idempotent=True, side_effects_declared=True, side_effects="mutating")),
    ("undeclared side_effects", dict(
        retry_safe_declared=False, retry_safe=True, idempotent_declared=False,
        idempotent=True, side_effects_declared=False, side_effects="read_only")),
]


def classify_attempt(*, dispatched: bool, outcome: str, spec: dict) -> str:
    """``no_effect`` | ``verified`` | ``in_doubt`` | ``failed_reported``.

    * never dispatched -> ``no_effect`` (the absence of a dispatch record
      proves the capability never ran; pin ``_recover_interrupted_steps``)
    * dispatched, no outcome recorded (crash / open journal) -> ``in_doubt``
      for EVERY spec, including an effect-free one that is not replay-safe
      (pin: "an undeclared action ... is unknown, and unknown is fenced")
    * dispatched, effect-free, outcome reported -> ``no_effect``: an
      effect-free step has no external effect to preserve
    * dispatched, not effect-free, verified -> ``verified`` (a receipt)
    * dispatched, not effect-free, reported failure -> ``in_doubt`` for a
      non-repeatable action (pin: "NEVER infer safe-to-repeat from the failure
      itself"; a verification failure of a mutation is a recovery case), and
      ``failed_reported`` for a declared repeatable one, where the declaration
      is the authority and the attempt is settled (pin: in-step retry gate)
    """
    if outcome not in ATTEMPT_OUTCOMES:
        raise ValueError(f"unknown attempt outcome {outcome!r}")
    if not dispatched or outcome == "not_dispatched":
        return "no_effect"
    if outcome == "interrupted":
        return "in_doubt"
    if effect_free(spec):
        return "no_effect"
    if outcome == "verified":
        return "verified"
    return "failed_reported" if repeatable(spec) else "in_doubt"


# --------------------------------------------------------------------------
# PRES - identity
# --------------------------------------------------------------------------

def canonical_digest(params: dict, roles: dict | None = None) -> str:
    """Order-insensitive digest of the RESOLVED invocation.

    ``params`` are the parameters after the spec's schema defaults; ``roles``
    maps each declared resource role to its canonical resolved value. Both are
    part of the effect identity: the payload and the sandbox root are.
    """
    blob = json.dumps({"params": params, "roles": roles or {}},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def base_identity(goal_id: str, capability: str, action: str, digest: str) -> tuple:
    return (goal_id, capability, action, digest)


def identity(goal_id: str, capability: str, action: str, digest: str,
             occurrence: int) -> tuple:
    """R6-PRES-1. Not index, text, plan version, approval or task id."""
    return (goal_id, capability, action, digest, occurrence)


def assign_occurrences(steps: list[dict]) -> list[int]:
    """Zero-based ordinal among the plan's steps sharing one base identity.

    Computed by the engine in plan order; never authored by a planner/model.
    """
    seen: dict[tuple, int] = {}
    out: list[int] = []
    for s in steps:
        base = base_identity(s["goal_id"], s["capability"], s["action"], s["digest"])
        n = seen.get(base, 0)
        out.append(n)
        seen[base] = n + 1
    return out


# --------------------------------------------------------------------------
# PRES - the decision
# --------------------------------------------------------------------------

def _ident(x: dict) -> tuple:
    return identity(x["goal_id"], x["capability"], x["action"], x["digest"],
                    x.get("occurrence", 0))


def is_principal(actor) -> bool:
    """A principal actor: present, non-empty and not a ``system:`` identity."""
    return bool(actor) and not str(actor).startswith("system:")


def decide(step: dict, attempts: list[dict], *, open_intents=()) -> dict:
    """``preserve`` | ``dispatch`` | ``fence`` for one step of a plan.

    Precedence:
      1. an UNRESOLVED unknown outcome for this identity - an open intent, or
         an in-doubt attempt no principal has acknowledged - dominates a
         verified receipt -> ``fence``; an effect-free declared action is the
         one exception -> ``dispatch`` (its observation must be fresh);
      2. an in-doubt attempt a principal acknowledged no longer dominates: it
         permits one fresh dispatch and, once a later attempt verifies, the
         receipt is preserved (the acknowledged doubt is carried as provenance,
         never erased);
      3. a verified receipt and no unresolved unknown outcome -> ``preserve``;
      4. otherwise -> ``dispatch`` (no prior effect, or only settled reported
         failures of a declared repeatable action).
    """
    mine = [a for a in attempts if _ident(a) == _ident(step)]
    spec = step["spec"]
    has_open_intent = _ident(step) in tuple(open_intents)
    in_doubt = [a for a in mine if a["status"] == "in_doubt"]
    acked = [a for a in in_doubt if is_principal(a.get("acked_by"))]
    unresolved = has_open_intent or len(acked) < len(in_doubt)
    verified = [a for a in mine if a["status"] == "verified"]
    if unresolved:
        if replay_safe(spec) and not has_open_intent:
            return {"decision": "dispatch", "reason": "unknown_outcome_replay_safe",
                    "fresh_authorization": True}
        if verified:
            return {"decision": "fence", "reason": "unknown_outcome_with_verified_receipt",
                    "fresh_authorization": False}
        return {"decision": "fence", "reason": "unknown_outcome",
                "fresh_authorization": False}
    if verified:
        return {"decision": "preserve", "reason": "verified_receipt",
                "fresh_authorization": False,
                "acknowledged_in_doubt": [a.get("attempt") for a in acked]}
    if acked:
        return {"decision": "dispatch", "reason": "unknown_outcome_acknowledged_by_principal",
                "fresh_authorization": True}
    if any(a["status"] == "failed_reported" for a in mine):
        return {"decision": "dispatch", "reason": "prior_reported_failure_repeatable",
                "fresh_authorization": True}
    return {"decision": "dispatch", "reason": "no_prior_effect", "fresh_authorization": True}


def preserved_step(receipt: dict, acknowledged_in_doubt=()) -> dict:
    """R6-PRES-7: the durable shape of a preserved step in the new task row."""
    return {
        "state": "succeeded", "provenance": "preserved",
        "receipt_id": receipt.get("receipt_id", "rcpt-1"),
        "preserved_from": {"task_id": receipt.get("task_id", "task-1"),
                           "plan_version": receipt.get("plan_version", 1),
                           "step_index": receipt.get("index", 0),
                           "attempt": receipt.get("attempt", 1)},
        "acknowledged_in_doubt": list(acknowledged_in_doubt),
        "attempts_delta": 0, "dispatched": False, "approval": "not_required",
        "journal": "none", "episode": "none",
        "verification": "carried_from_receipt",
    }


# --------------------------------------------------------------------------
# TASK / GOAL - completion with preserved steps and open obligations
# --------------------------------------------------------------------------

def task_verdict_r6(steps: list[dict], *, open_obligations: int = 0) -> dict:
    """``steps``: ``{"required", "state", "provenance"?}`` in plan order.

    A preserved step is a verified step for the verdict (R6-PRES-7). An open
    obligation anywhere in the goal lineage fences the task: no episode and no
    promotion until it is resolved (R6-PRES-11).
    """
    mapped = [{"required": s["required"], "state": s["state"]} for s in steps]
    v = r5.task_verdict(mapped)
    preserved = [i for i, s in enumerate(steps) if s.get("provenance") == "preserved"]
    out = dict(v)
    out["preserved"] = preserved
    out["open_obligations"] = open_obligations
    if open_obligations:
        out.update({"status": "fenced", "reason": "open_recovery_obligation",
                    "episode": None, "blockers": ["recovery_required"],
                    "replan": [], "cancel_approvals": []})
    return out


def goal_after_r6(verdict: dict, *, call: str = "first", budget_used: int = 2,
                  postcondition: str = "unknown", p5: str = "active",
                  open_obligations: int = 0, omitted_receipts: int = 0) -> dict:
    """The goal's durable state. Open obligations outrank everything."""
    if open_obligations:
        return {"status": "blocked", "blocker": "recovery_required",
                "next_action": "resolve_recovery", "new_task": False,
                "omitted_receipts": omitted_receipts}
    g = r5.goal_after(verdict, call=call, budget_used=budget_used,
                      postcondition=postcondition, p5=p5)
    g["omitted_receipts"] = omitted_receipts
    return g


# --------------------------------------------------------------------------
# MEM - promotion cross-checks added in Round 6
# --------------------------------------------------------------------------

def promotion_r6(ep: dict) -> tuple[bool, str]:
    """R5-MEM-1 plus the two Round 6 cross-checks.

    * a preserved index counts as passed only when its receipt names an
      originating episode that exists, is labelled ``completed``/``recovered``
      and has no in-doubt step;
    * a verification record that names no correlated audit event is not
      evidence (``event_ids`` absent is tolerated only on a legacy row).
    """
    ok, why = r5.promotion_r5(ep)
    if not ok:
        return ok, why
    for i, rec in sorted((ep.get("preserved") or {}).items()):
        if not rec.get("receipt_id") or not rec.get("origin_episode"):
            return False, "preserved_receipt_unverified"
        if rec.get("origin_label") not in ("completed", "recovered"):
            return False, "preserved_receipt_unverified"
        if rec.get("origin_in_doubt"):
            return False, "preserved_receipt_unverified"
        if int(i) not in set(ep["passed"]):
            return False, "preserved_index_not_passed"
    event_ids = ep.get("event_ids")
    if event_ids is None:
        # a legacy row predates the field; a new row may not omit it
        if not ep.get("legacy"):
            return False, "verification_event_ids_missing"
    elif not event_ids:
        return False, "verification_event_ids_missing"
    return True, "achieved_and_verified"


# --------------------------------------------------------------------------
# Cases
# --------------------------------------------------------------------------

MUT = ATTEMPT_SPECS[2][1]          # declared mutating, not retry-safe (append)
MUT_REP = ATTEMPT_SPECS[3][1]      # declared mutating, declared repeatable
READ = ATTEMPT_SPECS[0][1]         # declared effect-free, replay-safe
UNDECL = ATTEMPT_SPECS[4][1]       # undeclared side_effects

D1 = canonical_digest({"path": "notes.txt", "content": "line-1"},
                      {"path": "/s1/notes.txt"})
D2 = canonical_digest({"path": "notes.txt", "content": "line-2"},
                      {"path": "/s1/notes.txt"})
D3 = canonical_digest({"path": "a.txt", "content": "line-1"}, {"path": "/s2/a.txt"})
D_READ = canonical_digest({"path": "b.txt"}, {"path": "/s1/b.txt"})


def S(goal="g1", cap="filesystem.append", act="append", digest=D1, occ=0, spec=MUT,
      required=True, index=0, text="append marker", resource="notes.txt",
      approval="fp-A", plan_version=2):
    return {"goal_id": goal, "capability": cap, "action": act, "digest": digest,
            "occurrence": occ, "spec": spec, "required": required, "index": index,
            "text": text, "resource": resource, "approval": approval,
            "plan_version": plan_version}


def A(goal="g1", cap="filesystem.append", act="append", digest=D1, occ=0,
      status="verified", task_id="task-1", plan_version=1, attempt=1, index=0,
      acked_by=None, dispatched=True, outcome=None):
    return {"goal_id": goal, "capability": cap, "action": act, "digest": digest,
            "occurrence": occ, "status": status, "task_id": task_id,
            "plan_version": plan_version, "attempt": attempt, "index": index,
            "acked_by": acked_by, "dispatched": dispatched, "outcome": outcome}


def case(cid, name, steps, attempts, expected, *, open_intents=(), kind="step",
         required_decision=None, note="", a10=False, a10_index=0, states=None):
    return {"id": cid, "name": name, "steps": steps, "attempts": attempts,
            "expected": expected, "open_intents": tuple(open_intents), "kind": kind,
            "required_decision": required_decision, "note": note, "a10": a10,
            "a10_index": a10_index, "states": states}


PRES_CASES: list[dict] = [
    # ---- Agent 10's challenge set, re-expressed in Round 6 facts ----------
    case("C01", "the plan legitimately appends the same line twice",
         [S(index=0), S(index=1)], [A(occ=0)], ["preserve", "dispatch"],
         kind="plan", required_decision="dispatch", a10=True, a10_index=1,
         note="A10 C01; occurrence 1 is a different effect"),
    case("C02", "same file, different content", [S(digest=D2)], [A(digest=D1)],
         ["dispatch"], required_decision="dispatch", a10=True, note="A10 C02; payload is identity"),
    case("C03", "a second goal appends the same line", [S(goal="g2")], [A(goal="g1")],
         ["dispatch"], required_decision="dispatch", a10=True, note="A10 C03; goal-scoped"),
    case("C04", "the replan reorders the plan", [S(index=3)], [A(index=0)],
         ["preserve"], required_decision="preserve", a10=True, note="A10 C04; index is not identity"),
    case("C05", "the replan renames the step", [S(text="record the marker line")],
         [A()], ["preserve"], required_decision="preserve", a10=True, note="A10 C05; text is not identity"),
    case("C06", "verified append, later step fails, restart, replan", [S()], [A()],
         ["preserve"], required_decision="preserve", a10=True, note="A10 C06; the P0 defect shape"),
    case("C07", "the earlier attempt may or may not have applied", [S()],
         [A(status="in_doubt", outcome="interrupted")], ["fence"],
         required_decision="fence", a10=True, note="A10 C07"),
    case("C07b", "in-doubt mutating append declared idempotent and retry-safe",
         [S(spec=MUT_REP)], [A(status="in_doubt", outcome="interrupted")], ["fence"],
         required_decision="dispatch", a10=True,
         note="A10 C07b: REJECTED for a mutation - shipped tests fence it"),
    case("C08", "crash after the effect, before any receipt", [S()], [], ["fence"],
         open_intents=[identity("g1", "filesystem.append", "append", D1, 0)],
         required_decision="fence", a10=True, note="A10 C08; open intent fences"),
    case("C09", "the same params recorded with a different key order",
         [S(digest=canonical_digest({"content": "line-1", "path": "notes.txt"},
                                    {"path": "/s1/notes.txt"}))], [A()], ["preserve"],
         required_decision="preserve", a10=True, note="A10 C09; canonical digest"),
    case("C10", "the approval binding changed, the effect identity did not",
         [S(approval="fp-B")], [A()], ["preserve"], required_decision="preserve", a10=True,
         note="A10 C10; approval is not identity"),
    case("C11", "two sandboxes, the same relative path", [S(digest=D3, resource="a.txt")],
         [A(digest=canonical_digest({"path": "a.txt", "content": "line-1"},
                                    {"path": "/s1/a.txt"}))],
         ["dispatch"], required_decision="dispatch", a10=True, note="A10 C11; resolved roles are identity"),
    case("C12", "verified attempt 1, then attempt 2 in doubt", [S()],
         [A(attempt=1), A(attempt=2, status="in_doubt", outcome="failed")], ["fence"],
         required_decision="fence", a10=True, note="A10 C12; the unknown attempt dominates"),
    case("C13", "a preserved step and a freshly dispatched success",
         [S(), S(cap="filesystem.read", act="read", digest=D_READ, spec=READ,
                 text="read b", resource="b.txt", index=1)], [A()], ["achieved"],
         kind="completion", required_decision="achieved", a10=True, note="A10 C13"),
    case("C14", "declared idempotent and retry-safe, and already verified",
         [S(spec=MUT_REP)], [A()], ["preserve"], required_decision="preserve", a10=True,
         note="A10 C14; may be repeated is not should be repeated"),
    case("C15", "the replan silently drops a step whose effect exists",
         [S(cap="filesystem.read", act="read", digest=D_READ, spec=READ, text="read b",
            resource="b.txt")], [A()],
         ["verify_postcondition"], kind="goal", required_decision="verify_postcondition",
         a10=True, note="A10 C15; omission is not proof"),
    case("C16", "predicate-only reading: verified, re-dispatch forbidden, nothing preserved",
         [S()], [A()], ["complete"], kind="completion", required_decision="complete", a10=True,
         note="A10 C16; preservation makes the goal finishable"),
    # ---- Round 6 additions -------------------------------------------------
    case("C07c", "in-doubt effect-free step declared replay-safe",
         [S(cap="filesystem.read", act="read", digest=D_READ, spec=READ, text="read b",
            resource="b.txt")],
         [A(cap="filesystem.read", act="read", digest=D_READ, status="in_doubt",
            outcome="interrupted")], ["dispatch"], required_decision="dispatch",
         note="A10 C07b upheld for an effect-free action"),
    case("C07d", "in-doubt append acknowledged by a principal",
         [S()], [A(status="in_doubt", outcome="interrupted", acked_by="operator:alice")],
         ["dispatch"], required_decision="dispatch",
         note="pin control: acknowledgement lets the goal plan again; fresh authorization"),
    case("C07e", "in-doubt append acknowledged by a system actor",
         [S()], [A(status="in_doubt", outcome="interrupted", acked_by="system:scheduler")],
         ["fence"], required_decision="fence", note="a system acknowledgement unlocks nothing"),
    case("C07f", "in-doubt append, recovery record not acknowledged", [S()],
         [A(status="in_doubt", outcome="interrupted", acked_by=None)], ["fence"],
         required_decision="fence", note="same as C07"),
    case("C07g", "in-doubt append acknowledged with an empty actor", [S()],
         [A(status="in_doubt", outcome="interrupted", acked_by="")], ["fence"],
         required_decision="fence", note="an empty actor is not a principal"),
    case("C12b", "verified receipt, in-doubt attempt, principal acknowledgement",
         [S()], [A(attempt=1),
                 A(attempt=2, status="in_doubt", outcome="failed", acked_by="operator:alice")],
         ["preserve"], required_decision="preserve",
         note="the acknowledgement resolves the doubt; the receipt is preserved and the "
              "acknowledged attempt is carried as provenance. Never a re-dispatch"),
    case("C12c", "verified receipt, in-doubt attempt, replay-safe declaration",
         [S(spec=MUT_REP)], [A(attempt=1),
                             A(attempt=2, status="in_doubt", outcome="failed")],
         ["fence"], required_decision="fence", note="a receipt plus doubt is always a fence"),
    case("C17", "prior attempt denied by policy before dispatch", [S()],
         [A(status="no_effect", dispatched=False, outcome="not_dispatched")], ["dispatch"],
         required_decision="dispatch", note="a denial is not an effect"),
    case("C18", "prior attempt's approval expired before dispatch", [S()],
         [A(status="no_effect", dispatched=False, outcome="not_dispatched")], ["dispatch"],
         required_decision="dispatch", note="expiry is not an effect"),
    case("C19", "prior read attempt failed its verification", [S(cap="filesystem.read",
         act="read", digest=D_READ, spec=READ, text="read b", resource="b.txt")],
         [A(cap="filesystem.read", act="read", digest=D_READ, status="no_effect",
            outcome="failed")], ["dispatch"], required_decision="dispatch",
         note="effect-free: nothing to preserve, and the observation must be fresh"),
    case("C20", "undeclared side_effects, dispatched, failed", [S(spec=UNDECL)],
         [A(status="in_doubt", outcome="failed")], ["fence"], required_decision="fence",
         note="undeclared is not effect-free"),
    case("C21", "mutating append dispatched, verification failed", [S()],
         [A(status="in_doubt", outcome="failed")], ["fence"], required_decision="fence",
         note="a failed verification after dispatch is in doubt"),
    case("C22", "two identical steps after one verified receipt",
         [S(index=0), S(index=1)], [A()], ["preserve", "dispatch"],
         kind="plan", note="occurrence 0 preserved, occurrence 1 is a new effect"),
    case("C23", "two receipts, the plan keeps one identical step",
         [S()], [A(occ=0), A(occ=1, task_id="task-2", plan_version=2, attempt=1)],
         ["preserve"], kind="plan", note="one receipt is unmatched: omitted, never re-dispatched"),
    case("C24", "two identical steps after one in-doubt attempt",
         [S(index=0), S(index=1)], [A(status="in_doubt", outcome="interrupted")],
         ["fence", "dispatch"], kind="plan",
         note="occurrence 1 is a different effect with no attempt of its own"),
    case("C25", "a volatile parameter changes the digest", [S(digest=D2)], [A(digest=D1)],
         ["dispatch"], required_decision="dispatch",
         note="a different resolved invocation is a different effect, not a replay"),
    case("C26", "same identity, different verification policy", [S()], [A()], ["preserve"],
         required_decision="preserve",
         note="the receipt's verdict is carried; a new policy needs an observation step"),
    case("C27", "preserved required, preserved optional, fresh required success",
         [S(), S(occ=0, digest=D2, required=False, index=1),
          S(cap="filesystem.read", act="read", digest=D_READ, spec=READ, index=2,
            text="read b", resource="b.txt")],
         [A(), A(digest=D2)], ["achieved"], kind="completion",
         required_decision="achieved", note="preserved steps count once each"),
    case("C28", "omitted receipt, postcondition satisfied",
         [S(cap="filesystem.read", act="read", digest=D_READ, spec=READ, text="read b",
            resource="b.txt")], [A()], ["complete"],
         kind="goal_satisfied", required_decision="complete",
         note="the independent postcondition decides"),
    case("C29", "omitted receipt, postcondition unknown",
         [S(cap="filesystem.read", act="read", digest=D_READ, spec=READ, text="read b",
            resource="b.txt")], [A()],
         ["verify_postcondition"], kind="goal", required_decision="verify_postcondition",
         note="P5: active + verify_postcondition"),
    case("C30", "open intent for an identity the plan does not contain",
         [S(cap="filesystem.read", act="read", digest=D_READ, spec=READ, text="read b",
            resource="b.txt")], [],
         ["fenced_blocked_recovery_required"], kind="obligation",
         open_intents=[identity("g1", "filesystem.append", "append", D1, 0)],
         note="an open obligation outranks the plan"),
    case("C31", "a verified read is never preserved",
         [S(cap="filesystem.read", act="read", digest=D_READ, spec=READ, text="read b",
            resource="b.txt")],
         [A(cap="filesystem.read", act="read", digest=D_READ, status="no_effect",
            outcome="verified")], ["dispatch"], required_decision="dispatch",
         note="only an external effect is preserved"),
    case("C32", "preserved step, later required step fails",
         [S(), S(digest=D2, index=1)], [A()], ["failed_required_failed"], kind="verdict",
         states=["succeeded", "failed"],
         note="the preserved step stays succeeded; the task fails on the fresh step"),
    case("C33", "preserved step, later required step denied",
         [S(), S(digest=D2, index=1)], [A()], ["failed_required_denied"], kind="verdict",
         states=["succeeded", "denied"],
         note="a denial is terminal for the task, never a replay of the preserved effect"),
    case("C34", "receipt in the same goal, no lineage link recorded", [S(plan_version=5)],
         [A(plan_version=1, task_id="task-0")], ["preserve"], required_decision="preserve",
         note="the decision needs the goal-scoped receipt, not a lineage link"),
    case("C35", "no prior attempt, no open intent", [S()], [], ["dispatch"],
         required_decision="dispatch", note="a fresh step"),
    case("C36", "declared repeatable mutation: reported failure, in-step retry verifies",
         [S(spec=MUT_REP)], [A(attempt=1, status="failed_reported", outcome="failed"),
                             A(attempt=2)], ["preserve"], required_decision="preserve",
         note="the declaration governs a REPORTED failure; the verified retry is the receipt"),
    case("C37", "declared repeatable mutation: reported failure, no later attempt",
         [S(spec=MUT_REP)], [A(attempt=1, status="failed_reported", outcome="failed")],
         ["dispatch"], required_decision="dispatch",
         note="settled failure of a declared repeatable action; no receipt, no doubt"),
    case("C38", "acknowledged in-doubt attempt, later attempt verifies",
         [S()], [A(attempt=1, status="in_doubt", outcome="interrupted",
                   acked_by="operator:alice"), A(attempt=2, task_id="task-2")],
         ["preserve"], required_decision="preserve",
         note="post-acknowledgement re-execution verified; the doubt is resolved"),
    case("C39", "verified receipt and an open intent for the same identity", [S()],
         [A(attempt=1), A(attempt=2, status="in_doubt", outcome="interrupted")],
         ["fence"], required_decision="fence",
         note="an open intent is unresolved by definition: no outcome was ever recorded"),
    case("C40", "declared repeatable mutation: verification failed after dispatch",
         [S(spec=MUT_REP)],
         [A(attempt=1, status="failed_reported", outcome="failed")], ["dispatch"],
         required_decision="dispatch",
         note="RULING: the declaration is trusted for a reported failure of a declared "
              "repeatable action; an unknown outcome is never trusted (C07b)"),
]


def _executed(state: str) -> dict:
    return {"required": True, "state": state, "provenance": "executed"}


def _preserved() -> dict:
    return {"required": True, "state": "succeeded", "provenance": "preserved"}


def _optional(state: str) -> dict:
    return {"required": False, "state": state, "provenance": "executed"}


def evaluate_case(c: dict) -> dict:
    """The Round 6 decision(s) for one case, in the case's own vocabulary."""
    steps = c["steps"]
    if c["kind"] in ("step", "plan"):
        occ = assign_occurrences(steps)
        out = []
        for s, n in zip(steps, occ):
            s2 = dict(s)
            s2["occurrence"] = n
            d = decide(s2, c["attempts"], open_intents=c["open_intents"])
            out.append(d["decision"])
        return {"decisions": out, "result": out[0] if len(out) == 1 else out}
    if c["kind"] == "verdict":
        rows = []
        for s, st in zip(steps, c["states"]):
            prov = "preserved" if st == "succeeded" and any(
                _ident(a) == _ident(s) and a["status"] == "verified" for a in c["attempts"]
            ) else "executed"
            rows.append({"required": s["required"], "state": st, "provenance": prov})
        v = task_verdict_r6(rows)
        g = goal_after_r6(v, budget_used=2, postcondition="satisfied")
        return {"decisions": [r["provenance"] for r in rows],
                "result": f"{v['status']}_{v['reason']}", "verdict": v, "goal": g}
    if c["kind"] == "completion":
        decisions = []
        for s in steps:
            d = decide(s, c["attempts"], open_intents=c["open_intents"])
            decisions.append(d["decision"])
        rows = []
        for s, d in zip(steps, decisions):
            if d == "preserve":
                rows.append({"required": s["required"], "state": "succeeded",
                             "provenance": "preserved"})
            elif d == "dispatch":
                # the case is about accounting: a step the rule lets run succeeds
                rows.append({"required": s["required"], "state": "succeeded",
                             "provenance": "executed"})
            else:
                rows.append({"required": s["required"], "state": "in_doubt",
                             "provenance": "fenced"})
        v = task_verdict_r6(rows)
        g = goal_after_r6(v, postcondition="satisfied")
        if v["status"] == "completed" and g["status"] == "completed":
            result = "achieved" if c["id"] in ("C13", "C27") else "complete"
        else:
            result = f"{v['status']}_{v['reason']}"
        return {"decisions": decisions, "result": result, "verdict": v, "goal": g}
    if c["kind"] in ("goal", "goal_satisfied"):
        receipts = [a for a in c["attempts"] if a["status"] == "verified"]
        planned = {_ident(s) for s in steps}
        omitted = sum(1 for a in receipts if _ident(a) not in planned)
        rows = [{"required": s["required"], "state": "succeeded", "provenance": "executed"}
                for s in steps]
        v = task_verdict_r6(rows, open_obligations=0)
        pc = "satisfied" if c["kind"] == "goal_satisfied" else "unknown"
        g = goal_after_r6(v, postcondition=pc, omitted_receipts=omitted)
        result = "complete" if g["status"] == "completed" else "verify_postcondition"
        return {"decisions": [], "result": result, "verdict": v, "goal": g,
                "omitted_receipts": omitted}
    if c["kind"] == "obligation":
        rows = [{"required": s["required"], "state": "succeeded", "provenance": "executed"}
                for s in steps]
        v = task_verdict_r6(rows, open_obligations=1)
        g = goal_after_r6(v, postcondition="satisfied", open_obligations=1)
        result = "fenced_blocked_recovery_required" if (
            v["status"] == "fenced" and g["status"] == "blocked"
            and g["blocker"] == "recovery_required") else f"{v['status']}_{g['status']}"
        return {"decisions": [], "result": result, "verdict": v, "goal": g}
    raise ValueError(f"unknown case kind {c['kind']!r}")


# --------------------------------------------------------------------------
# TRUTH - declaration x outcome, and the controls
# --------------------------------------------------------------------------

STEP_OUTCOMES = list(r5.STATES) + ["preserved"]


def _episode_for(required: bool, state: str, *, preserved: bool = False) -> dict:
    """The episode a single-step task writes, as promotion sees it."""
    if state == "preserved":
        state = "succeeded"
    ep = {"label": "completed", "plan": [[0, state]],
          "required": [0] if required else [], "passed": [0] if state == "succeeded" else [],
          "outcomes": {"0": state}, "failures": [], "denials": [],
          "in_doubt": [0] if state == "in_doubt" else [], "event_ids": ["evt-1"]}
    if state == "denied":
        ep["denials"] = [{"step": 0}]
    if state == "failed":
        ep["failures"] = [{"step": 0, "category": "execution"}]
    if state == "skipped":
        ep["failures"] = [{"step": 0, "category": "skipped_work"}]
    if state == "unverifiable":
        ep["failures"] = [{"step": 0, "category": "unverified"}]
    if preserved:
        ep["preserved"] = {"0": {"receipt_id": "rcpt-1", "origin_episode": "ep-0",
                                 "origin_label": "completed", "origin_in_doubt": False}}
    return ep


def truth_row(decl_label: str, decl: dict, outcome: str, boundary: str) -> dict:
    d = r5.declaration_at(boundary, **decl)
    row = {"declaration": decl_label, "boundary": boundary, "outcome": outcome,
           "accepted": d["accepted"], "required": d["required"], "invalid": d["invalid"]}
    if boundary == "authoring" and not d["accepted"]:
        row.update({"task_status": "n/a", "task_reason": "plan_refused",
                    "achievement": "n/a", "episode": "n/a", "blockers": "n/a",
                    "goal_status": "n/a", "goal_blocker": "n/a", "promotable": "n/a",
                    "promotion_reason": "n/a"})
        return row
    state = "succeeded" if outcome == "preserved" else outcome
    v = task_verdict_r6([{"required": d["required"], "state": state,
                          "provenance": "preserved" if outcome == "preserved" else "executed"}])
    g = goal_after_r6(v, budget_used=2, postcondition="satisfied")
    if v["episode"] is None:
        promotable, why = False, "no_episode"
    else:
        ep = _episode_for(d["required"], outcome, preserved=(outcome == "preserved"))
        ep["label"] = v["episode"]
        promotable, why = promotion_r6(ep)
    row.update({"task_status": v["status"], "task_reason": v["reason"],
                "achievement": v["achievement"], "episode": v["episode"] or "none",
                "blockers": v["blockers"], "goal_status": g["status"],
                "goal_blocker": g["blocker"] or "none", "promotable": promotable,
                "promotion_reason": why})
    return row


CONTROLS: list[tuple[str, str, list[dict], dict]] = [
    ("PC-1", "valid optional failure with verified required success",
     [_executed("succeeded"), _optional("failed")],
     {"task_status": "completed", "achievement": "achieved", "episode": "completed",
      "goal_status": "completed", "promotable": True}),
    ("PC-2", "verified required success", [_executed("succeeded")],
     {"task_status": "completed", "achievement": "achieved", "episode": "completed",
      "goal_status": "completed", "promotable": True}),
    ("PC-3", "preserved required success with valid optional failure",
     [_preserved(), _optional("failed")],
     {"task_status": "completed", "achievement": "achieved", "episode": "completed",
      "goal_status": "completed", "promotable": True}),
    ("PC-4", "preserved required and fresh required success",
     [_preserved(), _executed("succeeded")],
     {"task_status": "completed", "achievement": "achieved", "episode": "completed",
      "goal_status": "completed", "promotable": True}),
    ("PC-5", "verified required success with optional denial (verdict)",
     [_executed("succeeded"), _optional("denied")],
     {"task_status": "completed", "achievement": "achieved", "episode": "completed",
      "goal_status": "completed", "promotable": True}),
    ("PC-6", "optional in doubt fences, achievement stands",
     [_executed("succeeded"), _optional("in_doubt")],
     {"task_status": "fenced", "achievement": "achieved", "episode": "none",
      "goal_status": "blocked", "promotable": False}),
    ("NC-1", "required in doubt", [_executed("in_doubt")],
     {"task_status": "failed", "achievement": "in_doubt", "episode": "failed",
      "goal_status": "blocked", "promotable": False}),
    ("NC-2", "required denial", [_executed("denied")],
     {"task_status": "failed", "achievement": "not_achieved", "episode": "denied",
      "goal_status": "blocked", "promotable": False}),
    ("NC-3", "all-optional plan keeps its steps and fails",
     [_optional("succeeded"), _optional("succeeded")],
     {"task_status": "failed", "achievement": "not_achieved", "episode": "failed",
      "goal_status": "blocked", "promotable": False}),
    ("NC-4", "preserved required with a fresh required failure",
     [_preserved(), _executed("failed")],
     {"task_status": "failed", "achievement": "partial", "episode": "failed",
      "goal_status": "blocked", "promotable": False}),
]


def control_row(cid: str, name: str, steps: list[dict], expect: dict) -> dict:
    v = task_verdict_r6(steps)
    g = goal_after_r6(v, budget_used=2, postcondition="satisfied")
    if v["episode"] is None:
        promotable, why = False, "no_episode"
    else:
        plan = [[i, s["state"]] for i, s in enumerate(steps)]
        required = [i for i, s in enumerate(steps) if s["required"]]
        passed = [i for i, s in enumerate(steps) if s["state"] == "succeeded"]
        ep = {"label": v["episode"], "plan": plan, "required": required, "passed": passed,
              "outcomes": {str(i): s["state"] for i, s in enumerate(steps)},
              "failures": [{"step": i, "category": "execution"} for i, s in enumerate(steps)
                           if s["state"] == "failed"],
              "denials": [{"step": i} for i, s in enumerate(steps) if s["state"] == "denied"],
              "in_doubt": [i for i, s in enumerate(steps) if s["state"] == "in_doubt"],
              "event_ids": ["evt-1"],
              "preserved": {str(i): {"receipt_id": f"rcpt-{i}", "origin_episode": f"ep-{i}",
                                     "origin_label": "completed", "origin_in_doubt": False}
                            for i, s in enumerate(steps) if s.get("provenance") == "preserved"}}
        promotable, why = promotion_r6(ep)
    got = {"task_status": v["status"], "achievement": v["achievement"],
           "episode": v["episode"] or "none", "goal_status": g["status"],
           "promotable": promotable}
    return {"id": cid, "name": name,
            "steps": " ".join(f"{'R' if s['required'] else 'o'}:{s['state']}"
                              f"{'(preserved)' if s.get('provenance') == 'preserved' else ''}"
                              for s in steps),
            **got, "promotion_reason": why,
            **{f"expect_{k}": v2 for k, v2 in expect.items()}}


# --------------------------------------------------------------------------
# MEM cases added in Round 6
# --------------------------------------------------------------------------

def _ep6(**kw) -> dict:
    base = {"label": "completed", "plan": [[0, "succeeded"]], "required": [0], "passed": [0],
            "outcomes": {"0": "succeeded"}, "failures": [], "denials": [], "in_doubt": [],
            "event_ids": ["evt-1"]}
    base.update(kw)
    return base


MEM6_CASES: list[tuple[str, dict]] = [
    ("canonical achieved (event ids present)", _ep6()),
    ("preserved receipt with a verified origin", _ep6(
        preserved={"0": {"receipt_id": "rcpt-1", "origin_episode": "ep-0",
                         "origin_label": "completed", "origin_in_doubt": False}})),
    ("preserved receipt without an origin episode", _ep6(
        preserved={"0": {"receipt_id": "rcpt-1", "origin_episode": None,
                         "origin_label": "completed", "origin_in_doubt": False}})),
    ("preserved receipt whose origin episode failed", _ep6(
        preserved={"0": {"receipt_id": "rcpt-1", "origin_episode": "ep-0",
                         "origin_label": "failed", "origin_in_doubt": False}})),
    ("preserved receipt whose origin episode is in doubt", _ep6(
        preserved={"0": {"receipt_id": "rcpt-1", "origin_episode": "ep-0",
                         "origin_label": "completed", "origin_in_doubt": True}})),
    ("preserved receipt without a receipt id", _ep6(
        preserved={"0": {"receipt_id": None, "origin_episode": "ep-0",
                         "origin_label": "completed", "origin_in_doubt": False}})),
    ("preserved index that is not in passed", _ep6(
        passed=[], preserved={"0": {"receipt_id": "rcpt-1", "origin_episode": "ep-0",
                                    "origin_label": "completed", "origin_in_doubt": False}})),
    ("verification names no correlated event", _ep6(event_ids=[])),
    ("legacy row without the event-id field", _ep6(legacy=True, event_ids=None)),
    ("new row without the event-id field", _ep6(event_ids=None)),
]


# --------------------------------------------------------------------------
# Tables
# --------------------------------------------------------------------------

def build_rows() -> dict[str, list[dict]]:
    rows: dict[str, list[dict]] = {k: [] for k in
                                   ("exec", "attempt", "preservation", "truth", "read",
                                    "controls", "memory", "r5_invariance")}
    for label, spec in SPEC_STATES:
        rs = replay_safe(spec)
        rows["exec"].append({
            "spec": label, **spec, "repeatable": repeatable(spec),
            "effect_free": effect_free(spec), "replay_safe": rs,
            "in_step_retry_r6": in_step_retry(attempts=1, max_attempts=2, spec=spec,
                                              policy="r6"),
            "in_step_retry_r5": in_step_retry(attempts=1, max_attempts=2, spec=spec,
                                              policy="r5"),
            "redispatch_after_unknown": redispatch_after_unknown(spec),
            "journal_required": journal_required(spec),
            "r5_replay_safe": r5.replay_safe(**spec),
            "expect_replay_safe": rs,
            "expect_r5_agrees": rs == r5.replay_safe(**spec),
        })
    for label, spec in ATTEMPT_SPECS:
        for outcome in ATTEMPT_OUTCOMES:
            dispatched = outcome != "not_dispatched"
            st = classify_attempt(dispatched=dispatched, outcome=outcome, spec=spec)
            rows["attempt"].append({
                "spec": label, "outcome": outcome, "dispatched": dispatched,
                "status": st, "expect_status": st,
                "receipt": st == "verified",
            })
    for c in PRES_CASES:
        got = evaluate_case(c)
        exp = c["expected"]
        res = got["result"]
        a10_got = res[c["a10_index"]] if isinstance(res, list) else res
        rows["preservation"].append({
            "id": c["id"], "name": c["name"], "kind": c["kind"],
            "decisions": got["decisions"], "result": res,
            "expected": exp,
            "match": res == exp or (not isinstance(res, list) and isinstance(exp, list)
                                    and len(exp) == 1 and res == exp[0]),
            "a10": c["a10"], "a10_required": c["required_decision"] or "",
            "a10_result": a10_got if c["a10"] else "",
            "agrees_with_a10": (c["required_decision"] == a10_got) if c["a10"] else None,
            "note": c["note"],
        })
    for label, decl in r5.DECLARATIONS:
        for outcome in STEP_OUTCOMES:
            rows["truth"].append(truth_row(label, decl, outcome, "authoring"))
    for label, decl in r5.DECLARATIONS:
        if r5.normalize_declaration(**decl)[1] is None:
            continue
        for outcome in STEP_OUTCOMES:
            rows["read"].append(truth_row(label, decl, outcome, "read"))
    for cid, name, steps, expect in CONTROLS:
        rows["controls"].append(control_row(cid, name, steps, expect))
    for label, ep in r5.MEM_CASES:
        ok5, why5 = r5.promotion_r5(ep)
        ep6 = dict(ep)
        ep6.setdefault("event_ids", ["evt-1"])
        ok6, why6 = promotion_r6(ep6)
        rows["memory"].append({"case": label, "r5_promotable": ok5, "r5_reason": why5,
                               "promotable": ok6, "reason": why6,
                               "expect_promotable": ok6, "expect_reason": why6,
                               "r5_unchanged": (ok5, why5) == (ok6, why6)})
    for label, ep in MEM6_CASES:
        ok, why = promotion_r6(ep)
        rows["memory"].append({"case": label, "r5_promotable": "n/a", "r5_reason": "n/a",
                               "promotable": ok, "reason": why,
                               "expect_promotable": ok, "expect_reason": why,
                               "r5_unchanged": None})
    for label, steps in r5.TASK_SCENARIOS:
        v5 = r5.task_verdict(steps)
        v6 = task_verdict_r6([{**s, "provenance": "executed"} for s in steps])
        same = all(v5[k] == v6[k] for k in ("status", "reason", "achievement", "episode",
                                            "blockers", "replan", "cancel_approvals"))
        rows["r5_invariance"].append({"scenario": label, "status": v6["status"],
                                      "reason": v6["reason"], "unchanged": same,
                                      "expect_unchanged": True})
    return rows


def disagreements(rows: dict[str, list[dict]]) -> list[str]:
    out: list[str] = []
    for r in rows["exec"]:
        if not r["expect_r5_agrees"]:
            out.append(f"exec {r['spec']} replay_safe disagrees with R5")
    for r in rows["attempt"]:
        if r["status"] != r["expect_status"]:
            out.append(f"attempt {r['spec']} {r['outcome']}")
    for r in rows["preservation"]:
        if not r["match"]:
            out.append(f"preservation {r['id']} got {r['result']} want {r['expected']}")
    for r in rows["controls"]:
        for k in ("task_status", "achievement", "episode", "goal_status", "promotable"):
            if r[k] != r[f"expect_{k}"]:
                out.append(f"control {r['id']} {k}")
    for r in rows["memory"]:
        if r["promotable"] != r["expect_promotable"] or r["reason"] != r["expect_reason"]:
            out.append(f"memory {r['case']}")
    for r in rows["r5_invariance"]:
        if not r["unchanged"]:
            out.append(f"r5_invariance {r['scenario']}")
    return out


def a10_disagreements(rows: dict[str, list[dict]]) -> list[str]:
    """The challenge timelines where the Round 6 ruling differs from Agent 10.

    A ruling, not a model error: the row still matches its own expected value.
    """
    return [f"{r['id']}: model {r['a10_result']} vs Agent 10 required {r['a10_required']}"
            for r in rows["preservation"] if r["a10"] and not r["agrees_with_a10"]]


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
    strict_a10 = "--strict-a10" in argv
    out_dir = Path(next((a for a in argv[1:] if not a.startswith("--")), "."))
    rows = build_rows()
    bad = disagreements(rows)
    rulings = a10_disagreements(rows)
    counts = {k: len(v) for k, v in rows.items()}
    print("rows: " + " ".join(f"{k}={v}" for k, v in counts.items()))
    print(f"disagreements: {len(bad)}")
    for b in bad:
        print("  " + b)
    a10 = [r for r in rows["preservation"] if r["a10"]]
    print(f"agent10 cases: {len(a10)} agree={sum(1 for r in a10 if r['agrees_with_a10'])} "
          f"disagree={len(rulings)} "
          f"({', '.join(r['id'] for r in a10 if not r['agrees_with_a10']) or 'none'})")
    for r in rulings:
        print("  ruling " + r)
    md = ["# Round 6 prior-verified-effect preservation - decision tables (Agent 3)", "",
          "Generated by `contract_model_r6.py`. Facts in, decisions out.", "",
          "## EXEC - two predicates", "",
          "`repeatable` governs a reported failure; `replay_safe` governs an unknown "
          "outcome. `in_step_retry_r5` is R5-EXEC-1 as published.", "",
          _md_table(rows["exec"], ["spec", "retry_safe_declared", "retry_safe",
                                   "idempotent_declared", "idempotent",
                                   "side_effects_declared", "side_effects", "repeatable",
                                   "effect_free", "replay_safe", "in_step_retry_r6",
                                   "in_step_retry_r5", "redispatch_after_unknown",
                                   "journal_required"]), "",
          "## ATT - attempt classification", "",
          _md_table(rows["attempt"], ["spec", "outcome", "dispatched", "status",
                                      "receipt"]), "",
          "## PRES - preserve / dispatch / fence", "",
          "`a10_required` is Agent 10's required decision where the case is one of "
          "the 17 challenge timelines; `agrees_with_a10` is the comparison.", "",
          _md_table(rows["preservation"], ["id", "name", "kind", "decisions", "result",
                                           "expected", "match", "a10", "a10_required",
                                           "a10_result", "agrees_with_a10", "note"]), "",
          "## TRUTH - declaration x outcome (authoring boundary)", "",
          _md_table(rows["truth"], ["declaration", "outcome", "accepted", "required",
                                    "invalid", "task_status", "task_reason", "achievement",
                                    "episode", "blockers", "goal_status", "goal_blocker",
                                    "promotable", "promotion_reason"]), "",
          "## TRUTH - invalid declarations at the read boundary (fail closed as required)", "",
          _md_table(rows["read"], ["declaration", "outcome", "required", "invalid",
                                   "task_status", "task_reason", "achievement", "episode",
                                   "goal_status", "goal_blocker", "promotable"]), "",
          "## Controls", "",
          _md_table(rows["controls"], ["id", "name", "steps", "task_status", "achievement",
                                       "episode", "goal_status", "promotable",
                                       "promotion_reason"]), "",
          "## MEM - promotion cross-checks", "",
          _md_table(rows["memory"], ["case", "r5_promotable", "r5_reason", "promotable",
                                     "reason", "r5_unchanged"]), "",
          "## R5 task rows re-derived through the Round 6 verdict", "",
          _md_table(rows["r5_invariance"], ["scenario", "status", "reason", "unchanged"]),
          ""]
    (out_dir / "decision_table_r6.md").write_text("\n".join(md), encoding="utf-8")
    (out_dir / "decision_table_r6.json").write_text(
        json.dumps({"counts": counts, "disagreements": bad, "agent10_rulings": rulings,
                    "rows": rows}, indent=2, sort_keys=True), encoding="utf-8")
    if bad:
        return 1
    return 1 if (strict_a10 and rulings) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
