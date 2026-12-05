"""Canonical outcome contract (Round 2.1) - reference predicates.

Pure functions over NORMALIZED EVIDENCE RECORDS. No Arion imports: this is a
specification that any branch can implement, and the executable form of the
three predicates the round asks for.

  1. step_outcome()      - the seven canonical execution outcomes
  2. task_achievement()  - what was accomplished, and goal_completed()
  3. promote()           - what may become knowledge, with provenance,
                           evidence requirements and calibrated confidence
     reconcile()         - contradiction handling between old and new items

Input shape (one terminal task, as captured by round2_cases.py):

  steps    = [{"i": 0, "cap": "filesystem.read", "act": "read", "res": "secret.txt",
               "status": "skipped", "attempts": 0, "policy": "schema_keys",
               "result_digest": None, "note": "..."}]
  evidence = {"per_step": {"step_0": ["step.started", ...]},
              "mutation_ledger": {"attempted": 0, "succeeded": 0, "failed": 0, "in_doubt": 0},
              "denials": [{"kind": "approval.denied", "step": "step_0", "reason": "..."}],
              "authz": [["permission.checked", "require_approval"], ...]}

The predicates read ONLY durable evidence: step status, verification policy,
attempt counts, result digests, and the authorization / mutation event ledger.
They never read a model summary, a planner claim, an episode `outcome` label,
a reflection, or a belief.
"""
from __future__ import annotations

from typing import Any, Iterable

CONTRACT_VERSION = "2.1.0"

# --- the seven canonical step outcomes -------------------------------------
NOT_RUN = "not_run"
SKIPPED = "skipped"
DENIED = "denied"
FAILED = "failed"
UNVERIFIABLE = "unverifiable"
IN_DOUBT = "in_doubt"
SUCCEEDED = "succeeded"
STEP_OUTCOMES = (NOT_RUN, SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT, SUCCEEDED)

# --- task achievement ------------------------------------------------------
ACHIEVED = "achieved"
PARTIAL = "partial"
NOT_ACHIEVED = "not_achieved"
UNVERIFIED = "unverified"
TASK_IN_DOUBT = "in_doubt"
ACHIEVEMENTS = (ACHIEVED, PARTIAL, NOT_ACHIEVED, UNVERIFIED, TASK_IN_DOUBT)

# Policies the engine can evaluate. A policy OUTSIDE this set proves nothing.
KNOWN_POLICIES = frozenset({"non_empty", "schema_keys", "write_verified",
                            "append_verified", "exists", "http_status_ok"})
# Policies that only establish the SHAPE of a result. Adequate for a read
# ("the content was returned"), never for an effect ("the file was renamed").
SHAPE_ONLY_POLICIES = frozenset({"non_empty", "schema_keys"})
# Self-reporting policies: they compare numbers the executor itself returned.
SELF_REPORT_POLICIES = frozenset({"write_verified", "append_verified"})

MUTATING_CAPABILITIES = frozenset({"filesystem.write", "filesystem.append"})
DENIAL_EVENTS = frozenset({"permission.denied", "approval.denied"})


def _kinds(evidence: dict, index: int) -> list[str]:
    return list((evidence.get("per_step") or {}).get(f"step_{index}", []))


def _postcondition(step: dict) -> str:
    return "mutation" if step.get("cap") in MUTATING_CAPABILITIES else "read"


def _in_doubt(step: dict, evidence: dict, kinds: Iterable[str]) -> bool:
    ledger = evidence.get("mutation_ledger") or {}
    if ledger.get("in_doubt"):
        return True
    kinds = list(kinds)
    attempted = kinds.count("mutation.attempted")
    settled = kinds.count("mutation.succeeded") + kinds.count("mutation.failed")
    if attempted > settled:
        return True                      # an attempt whose outcome was never recorded
    return "doubt" in str(step.get("note") or "").lower()


def _upstream_error(step: dict) -> bool:
    if step.get("cap") != "http.get":
        return False
    code = (step.get("result") or {}).get("status")
    return isinstance(code, int) and not (200 <= code < 300)


def step_outcome(step: dict, evidence: dict, *,
                 trusted_self_report: frozenset[str] = frozenset(),
                 independent_evidence: bool = False) -> str:
    """The canonical outcome of ONE step.

    SUCCEEDED requires an authoritative verification policy that passed on the
    current attempt. For a mutation it additionally requires evidence that does
    not come from the executor's own report - either `independent_evidence` or
    a self-reporting policy the registry has explicitly declared trusted.
    """
    status = step.get("status")
    kinds = _kinds(evidence, step.get("i", 0))
    if status in (None, "pending", "planned", "running"):
        return NOT_RUN
    if status == "skipped":
        return SKIPPED
    if status == "failed":
        if any(k in DENIAL_EVENTS for k in kinds):
            return DENIED
        if _in_doubt(step, evidence, kinds):
            return IN_DOUBT
        return FAILED
    if status == "succeeded":
        if _in_doubt(step, evidence, kinds):
            return IN_DOUBT
        if _upstream_error(step):
            # A well-shaped response with an unsuccessful status is not a
            # successful fetch, whatever the shape policy says.
            return FAILED
        policy = step.get("policy")
        if not policy or policy not in KNOWN_POLICIES:
            return UNVERIFIABLE
        if (_postcondition(step) == "mutation" and policy in SELF_REPORT_POLICIES
                and policy not in trusted_self_report and not independent_evidence):
            return UNVERIFIABLE
        return SUCCEEDED
    return NOT_RUN


def task_achievement(steps: list[dict], evidence: dict, *,
                     required: dict[int, bool] | None = None, **kw) -> str:
    """What the task accomplished. `required` maps step index -> required
    (default: every step is required, because the engine cannot say otherwise)."""
    if not steps:
        return NOT_ACHIEVED
    outcomes = [(s, step_outcome(s, evidence, **kw)) for s in steps]
    req = [o for s, o in outcomes if (required or {}).get(s.get("i"), True)]
    if not req:
        return NOT_ACHIEVED
    if any(o == IN_DOUBT for o in req):
        return TASK_IN_DOUBT
    if all(o == SUCCEEDED for o in req):
        return ACHIEVED
    if any(o == UNVERIFIABLE for o in req):
        return UNVERIFIED
    if any(o == SUCCEEDED for _, o in outcomes):
        return PARTIAL
    return NOT_ACHIEVED


def goal_completed(steps: list[dict], evidence: dict, **kw) -> bool:
    """The authoritative COMPLETED predicate: achieved, nothing less."""
    return task_achievement(steps, evidence, **kw) == ACHIEVED


# --- knowledge promotion ---------------------------------------------------
def calibrate(kind: str, *, verified: bool = True, corroborations: int = 1,
              unstable: bool = False, contradicted: bool = False) -> float:
    """Confidence as a function of EVIDENCE, not of how the summary was phrased."""
    base = {"permission": 0.75, "achievement": 0.65, "execution": 0.5}[kind]
    if not verified:
        base -= 0.2
    base += 0.1 * max(0, min(corroborations - 1, 2))
    if unstable:
        base = min(base, 0.45)
    if contradicted:
        base = min(base, 0.3)
    return round(max(0.0, min(0.95, base)), 3)


def _subject(step: dict) -> tuple:
    return (step.get("cap"), step.get("act"), step.get("res"))


def promote(task_id: str, steps: list[dict], evidence: dict, *,
            corroborations: int = 1, unstable: frozenset = frozenset(),
            contradicted: frozenset = frozenset(), **kw) -> dict[str, Any]:
    """Everything that may become knowledge from one terminal task.

    Rules:
      * positive achievement knowledge only for a step that is SUCCEEDED, and a
        goal-level claim only when the whole task is ACHIEVED;
      * permission beliefs only from a genuine authorization decision event;
      * a real execution failure is a dated, decaying observation - never a
        statement about permission;
      * skipped / not-run / unverifiable / in-doubt work teaches nothing about
        the resource.
    """
    outcomes = [(s, step_outcome(s, evidence, **kw)) for s in steps]
    achievement = task_achievement(steps, evidence, **kw)
    denied_steps = {d.get("step") for d in (evidence.get("denials") or [])}
    knowledge: list[dict[str, Any]] = []
    nothing: list[dict[str, Any]] = []

    for step, outcome in outcomes:
        subj = _subject(step)
        label = f"{subj[0]}/{subj[1]} on {subj[2]!r}"
        prov = {"task_id": task_id, "step": step.get("i"), "policy": step.get("policy"),
                "attempts": step.get("attempts"), "result_digest": step.get("result_digest"),
                "contract_version": CONTRACT_VERSION}
        if outcome == SUCCEEDED:
            knowledge.append({
                "kind": "achievement", "scope": "goal" if achievement == ACHIEVED else "step",
                "key": subj, "polarity": 1, "statement": f"{label} is achievable",
                "confidence": calibrate("achievement", corroborations=corroborations,
                                        unstable=subj in unstable, contradicted=subj in contradicted),
                "provenance": prov, "decay": False})
        elif outcome == DENIED and f"step_{step.get('i')}" in denied_steps:
            decision = next(d for d in evidence["denials"] if d.get("step") == f"step_{step.get('i')}")
            knowledge.append({
                "kind": "permission", "scope": "resource", "key": subj, "polarity": -1,
                "statement": f"{label} is not permitted by current policy",
                "confidence": calibrate("permission", corroborations=corroborations,
                                        contradicted=subj in contradicted),
                "provenance": {**prov, "decision": decision.get("kind"),
                               "reason": decision.get("reason")},
                "decay": False})
        elif outcome == FAILED:
            if _upstream_error(step):
                category = "upstream"
            elif "verification" in str(step.get("note") or ""):
                category = "verification"
            else:
                category = "execution"
            knowledge.append({
                "kind": "execution", "scope": "resource", "key": subj + ("execution",),
                "polarity": 0, "statement": f"{label} failed ({category})",
                "confidence": calibrate("execution", corroborations=corroborations,
                                        unstable=subj in unstable),
                "provenance": {**prov, "category": category, "error": step.get("note")},
                "decay": True})
        else:
            nothing.append({"step": step.get("i"), "outcome": outcome, "resource": subj[2],
                            "reason": f"{outcome} work proves nothing about the resource"})

    return {
        "contract_version": CONTRACT_VERSION,
        "achievement": achievement,
        "goal_completed": achievement == ACHIEVED,
        "step_outcomes": [{"i": s.get("i"), "outcome": o, "required": True} for s, o in outcomes],
        "knowledge": knowledge,
        "positive": [k for k in knowledge if k["kind"] == "achievement"],
        "goal_level_positive": [k for k in knowledge
                                if k["kind"] == "achievement" and k["scope"] == "goal"],
        "permission": [k for k in knowledge if k["kind"] == "permission"],
        "execution": [k for k in knowledge if k["kind"] == "execution"],
        "nothing_learned": nothing,
    }


def reconcile(existing: list[dict], new: list[dict]) -> list[dict]:
    """Contradiction handling. Two items contradict when they share a subject
    and carry opposite polarity (achievable vs not permitted). The weaker item
    is superseded - it is never left active beside its contradiction."""
    decisions: list[dict] = []
    for n in new:
        if n.get("polarity") == 0:
            continue
        for old in existing:
            if old.get("key") == n.get("key") and old.get("polarity") == -n.get("polarity"):
                loser, winner = (old, n) if old["confidence"] <= n["confidence"] else (n, old)
                decisions.append({"key": n["key"], "superseded": loser["statement"],
                                  "kept": winner["statement"], "reason": "contradiction",
                                  "loser_confidence": loser["confidence"],
                                  "winner_confidence": winner["confidence"]})
    return decisions
