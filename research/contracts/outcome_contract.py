"""Canonical outcome contract - reference predicates (Round 2.2 revision).

PROVENANCE. Vendored verbatim from agent 3's branch `arena/b359d664-arion`
@ `0967bcd`, `docs/research/agent3-round2-evidence/outcome_contract.py`
(CONTRACT_VERSION 2.1.0), then amended for Round 2.2. Every amendment is
marked `R2.2-A<n>` and is additive: agent 3's 28 unit tests
(`test_outcome_contract_agent3.py`, vendored beside this file) pass unchanged
against this revision, and `test_outcome_contract_r22.py` pins the amendments.

  R2.2-A1  the postcondition class comes from the step's registry metadata
            (`postcondition` / `side_effects`), never from a hardcoded
            capability list; the 2.1 list remains as the legacy fallback.
  R2.2-A2  transport status is generalized: any action whose postcondition is
            `transport` is judged by its status field against `accepted_status`
            (default 200-299). An out-of-range status is FAILED whatever the
            shape policy says; an in-range status is SUCCEEDED on the evidence
            even under a shape-only policy, but `verification_status()` then
            reports the runtime verification as INADEQUATE (A7).
  R2.2-A3  a shape-only policy on an `effect` postcondition is UNVERIFIABLE.
  R2.2-A4  an open durable recovery record - or an open mutation-intent row -
            for the step makes it IN_DOUBT, whatever the mutation events say.
  R2.2-A5  `promote()` accepts the `required` map (2.1.0 raised TypeError) and
            records the postcondition, policy class and verification status in
            every item's provenance.
  R2.2-A6  `policy_class()` names the evidence class of a policy.
  R2.2-A7  `verification_status()` separates "the durable evidence establishes
            the outcome" from "the runtime policy was authoritative for this
            postcondition". `task_achievement(require_authoritative=True)`
            (the default) treats a SUCCEEDED step whose runtime verification
            was inadequate as UNVERIFIABLE, so a record can never be ACHIEVED
            on a policy that could not have failed; `promote()` keeps such a
            step at step scope with a capped confidence and a re-verify flag.

Original 2.1.0 docstring follows.

---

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

CONTRACT_VERSION = "2.2.0"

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

# R2.2-A6: the evidence class of a verification policy.
STATUS_BOUND_POLICIES = frozenset({"http_status_ok"})
INDEPENDENT_POLICIES = frozenset()  # reserved: read-back / proof policies


def policy_class(policy: str | None) -> str:
    """shape_only | self_report | status_bound | independent | unknown."""
    if not isinstance(policy, str) or policy not in KNOWN_POLICIES:
        return "unknown"
    if policy in SHAPE_ONLY_POLICIES:
        return "shape_only"
    if policy in SELF_REPORT_POLICIES:
        return "self_report"
    if policy in STATUS_BOUND_POLICIES:
        return "status_bound"
    if policy in INDEPENDENT_POLICIES:
        return "independent"
    return "unknown"


# R2.2-A1: postcondition classes.
READ = "read"
TRANSPORT = "transport"
EFFECT = "effect"
POSTCONDITIONS = (READ, TRANSPORT, EFFECT)


def _kinds(evidence: dict, index: int) -> list[str]:
    return list((evidence.get("per_step") or {}).get(f"step_{index}", []))


def _postcondition(step: dict) -> str:
    """R2.2-A1. Registry metadata first; the 2.1 hardcoded list only as legacy
    fallback for records captured before the metadata existed."""
    declared = step.get("postcondition")
    if declared in POSTCONDITIONS:
        return declared
    side_effects = step.get("side_effects")
    if side_effects in ("mutating", "irreversible"):
        return EFFECT
    if side_effects in ("none", "read_only"):
        return READ
    return "mutation" if step.get("cap") in MUTATING_CAPABILITIES else "read"


def _transport_status(step: dict) -> tuple[str, int | None]:
    """R2.2-A2. (verdict, status) for a transport-postcondition step.
    verdict: "ok" | "out_of_range" | "missing" | "n/a"."""
    if _postcondition(step) != TRANSPORT and step.get("cap") != "http.get":
        return "n/a", None
    code = (step.get("result") or {}).get("status")
    if not isinstance(code, int):
        return "missing", None
    lo, hi = step.get("accepted_status") or [200, 299]
    return ("ok" if lo <= code <= hi else "out_of_range"), code


def _step_in_doubt(step: dict, evidence: dict, kinds: Iterable[str]) -> bool:
    """R2.2-A4. Step-specific evidence that the operation's outcome is unknown:
    an open durable recovery record, an open mutation-intent row, or a mutation
    attempt that never settled."""
    key = f"step_{step.get('i', 0)}"
    if (evidence.get("recovery_open") or {}).get(key):
        return True
    if (evidence.get("intent_open") or {}).get(key):
        return True
    kinds = list(kinds)
    attempted = kinds.count("mutation.attempted")
    settled = kinds.count("mutation.succeeded") + kinds.count("mutation.failed")
    return attempted > settled           # an attempt whose outcome was never recorded


def _in_doubt(step: dict, evidence: dict, kinds: Iterable[str]) -> bool:
    if _step_in_doubt(step, evidence, kinds):
        return True
    ledger = evidence.get("mutation_ledger") or {}
    if ledger.get("in_doubt"):
        return True
    return "doubt" in str(step.get("note") or "").lower()


def _upstream_error(step: dict) -> bool:
    """An observation whose own status evidence contradicts success."""
    verdict, _ = _transport_status(step)
    return verdict == "out_of_range"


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
        # R2.2-A4: a step left RUNNING by a crash in the side-effect window was
        # dispatched - it is IN_DOUBT, not NOT_RUN.
        if _step_in_doubt(step, evidence, kinds):
            return IN_DOUBT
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
        postcondition = _postcondition(step)
        klass = policy_class(policy)
        if postcondition == TRANSPORT or step.get("cap") == "http.get":
            # R2.2-A2: a shape-only policy never examined the status. An
            # out-of-range status already returned FAILED above; an in-range
            # one is evidence of success, but see verification_status().
            if klass == "shape_only" and _transport_status(step)[0] == "missing":
                return UNVERIFIABLE
        if postcondition in (EFFECT, "mutation"):
            # R2.2-A3: shape proves nothing about an effect; a self-report is
            # not independent evidence unless the registry declares it trusted.
            if klass == "shape_only":
                return UNVERIFIABLE
            if (klass == "self_report" and policy not in trusted_self_report
                    and not independent_evidence):
                return UNVERIFIABLE
        if (postcondition not in (EFFECT, "mutation") and klass == "self_report"
                and policy not in trusted_self_report and not independent_evidence):
            return UNVERIFIABLE
        return SUCCEEDED
    return NOT_RUN


# R2.2-A7: which policy classes can AUTHORITATIVELY verify which postcondition.
ADEQUATE_POLICIES = {
    READ: frozenset({"shape_only", "status_bound", "independent"}),
    TRANSPORT: frozenset({"status_bound", "independent"}),
    EFFECT: frozenset({"independent"}),
}


def verification_status(step: dict, *, trusted_self_report: frozenset = frozenset(),
                        independent_evidence: bool = False) -> str:
    """authoritative | inadequate | absent.

    `authoritative` means the policy that passed at runtime could have FAILED
    this step on the outcome itself - not merely on the shape of the result.
    """
    policy = step.get("policy")
    klass = policy_class(policy)
    if klass == "unknown":
        return "absent"
    postcondition = _postcondition(step)
    if postcondition == "mutation":
        postcondition = EFFECT
    if independent_evidence:
        return "authoritative"
    if klass == "self_report" and policy in trusted_self_report:
        return "authoritative"
    return "authoritative" if klass in ADEQUATE_POLICIES[postcondition] else "inadequate"


def task_achievement(steps: list[dict], evidence: dict, *,
                     required: dict[int, bool] | None = None,
                     require_authoritative: bool = True, **kw) -> str:
    """What the task accomplished. `required` maps step index -> required
    (default: every step is required, because the engine cannot say otherwise).

    R2.2-A7: with `require_authoritative` (default) a step whose evidence says
    SUCCEEDED but whose runtime verification was not authoritative for the
    postcondition counts as UNVERIFIABLE - the record may not claim ACHIEVED
    on a policy that could not have failed.
    """
    if not steps:
        return NOT_ACHIEVED
    outcomes = [(s, step_outcome(s, evidence, **kw)) for s in steps]
    if require_authoritative:
        outcomes = [
            (s, UNVERIFIABLE if (o == SUCCEEDED and verification_status(
                s,
                trusted_self_report=kw.get("trusted_self_report", frozenset()),
                independent_evidence=bool(kw.get("independent_evidence", False)),
            ) != "authoritative") else o)
            for s, o in outcomes
        ]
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
            contradicted: frozenset = frozenset(), required: dict[int, bool] | None = None,
            **kw) -> dict[str, Any]:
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
    # R2.2-A5: `required` belongs to task_achievement only (2.1.0 passed it to
    # step_outcome and raised TypeError).
    achievement = task_achievement(steps, evidence, required=required, **kw)
    denied_steps = {d.get("step") for d in (evidence.get("denials") or [])}
    knowledge: list[dict[str, Any]] = []
    nothing: list[dict[str, Any]] = []

    for step, outcome in outcomes:
        subj = _subject(step)
        label = f"{subj[0]}/{subj[1]} on {subj[2]!r}"
        prov = {"task_id": task_id, "step": step.get("i"), "policy": step.get("policy"),
                "attempts": step.get("attempts"), "result_digest": step.get("result_digest"),
                "contract_version": CONTRACT_VERSION,
                # R2.2-A5: what kind of evidence the policy is, what the
                # step's postcondition was, and the canonical outcome - all
                # three are needed to retract the item later. The SEPARATE
                # `verification_status` (authoritative | inadequate | absent)
                # is attached to achievement items below.
                "policy_class": policy_class(step.get("policy")),
                "postcondition": _postcondition(step),
                "outcome": outcome,
                "required": (required or {}).get(step.get("i"), True)}
        if outcome == SUCCEEDED:
            # R2.2-A7: evidence-established but not authoritatively verified at
            # runtime -> step scope only, capped confidence, re-verify flag.
            vstatus = verification_status(
                step,
                trusted_self_report=kw.get("trusted_self_report", frozenset()),
                independent_evidence=bool(kw.get("independent_evidence", False)))
            adequate = vstatus == "authoritative"
            confidence = calibrate("achievement", corroborations=corroborations,
                                   unstable=subj in unstable, contradicted=subj in contradicted)
            if not adequate:
                confidence = min(confidence, 0.45)
            knowledge.append({
                "kind": "achievement",
                "scope": "goal" if (achievement == ACHIEVED and adequate) else "step",
                "key": subj, "polarity": 1, "statement": f"{label} is achievable",
                "confidence": confidence,
                "provenance": {**prov, "verification_status": vstatus},
                "reverify_before_relying": not adequate,
                "decay": False})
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
