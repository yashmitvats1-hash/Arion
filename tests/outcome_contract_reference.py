"""REFERENCE implementation of the canonical outcome-truth contract.

Round 2.1 deliverable, Agent 17.

FREEZE COMPLIANCE
-----------------
This module lives in ``tests/`` and is **not imported by ``arion/``**. It is a
executable specification, not a production change. No shared production code is
modified. Its purpose is to prove the proposed predicate is *computable from
evidence Arion already persists*, so the eventual engine-level correction is a
small, well-defined change rather than a redesign.

It is deliberately side-effect free: every function takes already-loaded
objects and returns a verdict. Nothing here writes to a store.

WHY A REFERENCE IMPLEMENTATION AND NOT JUST PROSE
-------------------------------------------------
A contract written only in prose cannot be falsified. This module lets the
regression matrix run the SAME scenario through two evaluators:

    production behaviour   -> what Arion currently concludes
    contract behaviour     -> what the contract says it may conclude

and assert on the difference. That gives before-and-after evidence without
touching the engine, and gives the implementing agent an exact target.

See ``docs/outcome-truth-contract.md`` for the normative text.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable

from arion.state.models import StepStatus, Task, TaskStatus

# --------------------------------------------------------------------------- #
# 1. Canonical step outcome vocabulary
# --------------------------------------------------------------------------- #


class Outcome(str, Enum):
    """What actually happened to ONE step.

    Exactly one value applies. The values are mutually exclusive and totally
    ordered by how much they license belief (see ``licenses_success``).

    SUCCEEDED is deliberately STRICTER than today's ``StepStatus.SUCCEEDED``:
    it requires authoritative post-execution verification, not merely a
    successful return or a well-shaped result.
    """

    SUCCEEDED = "succeeded"        # executed AND authoritatively verified
    SKIPPED = "skipped"            # deliberately not executed
    DENIED = "denied"              # refused by a genuine authorization decision
    FAILED = "failed"              # attempted, did not achieve the outcome
    UNVERIFIABLE = "unverifiable"  # executed, outcome NOT established
    IN_DOUBT = "in_doubt"          # non-idempotent effect unknown after interruption
    NOT_RUN = "not_run"            # never reached (upstream block / crash / cancel)


class Requirement(str, Enum):
    """Whether a step is necessary for the goal's requested outcome.

    Fail-closed default: a step is REQUIRED unless explicitly declared optional.
    Arion has no such field today; the contract requires adding one. Until it
    exists, every step must be treated as REQUIRED.
    """

    REQUIRED = "required"
    OPTIONAL = "optional"


#: The ONLY outcome that licenses positive achievement knowledge.
_SUCCESS_OUTCOMES = frozenset({Outcome.SUCCEEDED})

#: Outcomes that must never be silently repeated for a non-idempotent action.
_NO_AUTO_REPEAT = frozenset({Outcome.IN_DOUBT})

#: Outcomes that block completion of a REQUIRED step.
_BLOCKING = frozenset({
    Outcome.SKIPPED, Outcome.DENIED, Outcome.FAILED,
    Outcome.UNVERIFIABLE, Outcome.IN_DOUBT, Outcome.NOT_RUN,
})

#: Authorization event kinds that constitute a GENUINE denial. An error string
#: is never sufficient (see ``permission_denial_for``).
_DENIAL_EVENTS = frozenset({"permission.denied", "approval.denied"})


def licenses_success(outcome: Outcome) -> bool:
    """Whether this outcome may produce positive achievement knowledge."""
    return outcome in _SUCCESS_OUTCOMES


# --------------------------------------------------------------------------- #
# 2. Evidence extraction from what Arion ALREADY persists
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class StepEvidence:
    """The persisted facts needed to classify one step. No new storage."""

    index: int
    capability: str
    action: str
    resource: str | None
    status: StepStatus
    requirement: Requirement
    verification_policy: str | None
    executed: bool                      # a capability.executed event exists
    verification_passed: bool           # a verification.passed event exists
    verification_failed: bool
    denied: bool                        # a permission/approval.denied event exists
    in_doubt: bool                      # an open recovery requirement exists
    retry_safe: bool
    attempts: int
    error: str | None = None
    failure_indicator: str | None = None   # result itself reports failure


#: Verification policies that only inspect the SHAPE of a result. They cannot
#: override an explicit failure indicator carried by the result itself.
_SHAPE_ONLY_POLICIES = frozenset({"non_empty", "schema_keys"})


def result_failure_indicator(result: Any) -> str | None:
    """Detect an explicit failure signal inside an otherwise well-shaped result.

    This is the rule that closes the "HTTP 500 verifies as success" class
    without needing a new registry field: a shape-only policy may never
    outvote the observation's own report that the operation failed.

    Deliberately conservative and typed - it inspects known indicator fields,
    never free text, so a body containing the word "error" is not a failure.
    """
    if not isinstance(result, dict):
        return None
    status = result.get("status")
    if isinstance(status, int) and not isinstance(status, bool) and status >= 400:
        return f"status={status}"
    for key in ("ok", "success"):
        if key in result and result[key] is False:
            return f"{key}=false"
    if result.get("error"):
        return "error field present"
    return None


def _detail(event: Any) -> dict[str, Any]:
    return getattr(event, "detail", None) or {}


def _step_index_of(event: Any) -> Any:
    """Recover the step index from an audit event.

    The engine's ``_step_id`` formats it as ``step_<index>`` (engine.py:5599).
    Also tolerate an explicit ``step_index`` detail key, a bare int, and a
    ``<prefix>:<index>`` form so the projection does not silently drop events
    if the identifier convention changes.
    """
    d = _detail(event)
    if isinstance(d.get("step_index"), int):
        return d["step_index"]
    sid = d.get("step_id") or getattr(event, "step_id", None)
    if isinstance(sid, int):
        return sid
    if isinstance(sid, str):
        for sep in ("_", ":"):
            if sep in sid:
                tail = sid.rsplit(sep, 1)[1]
                if tail.isdigit():
                    return int(tail)
        if sid.isdigit():
            return int(sid)
    return None


def requirement_of(step: Any) -> Requirement:
    """Read the requirement flag, defaulting to REQUIRED (fail closed).

    Arion has no ``requirement`` field yet. ``getattr`` keeps this reference
    implementation forward-compatible: the day the field lands, this reads it.
    """
    raw = getattr(step, "requirement", None)
    if raw is None:
        params = getattr(step, "params", {}) or {}
        raw = params.get("__optional__")
    if raw in (Requirement.OPTIONAL, "optional", True):
        return Requirement.OPTIONAL
    return Requirement.REQUIRED


def collect_evidence(
    task: Task,
    events: Iterable[Any],
    *,
    open_recoveries: Iterable[Any] = (),
    retry_safe_by_action: dict[tuple[str, str], bool] | None = None,
) -> list[StepEvidence]:
    """Project persisted task + audit events + recovery rows onto StepEvidence."""
    events = list(events)
    executed_idx: set[int] = set()
    vpass_idx: set[int] = set()
    vfail_idx: set[int] = set()
    denied_idx: set[int] = set()

    for e in events:
        idx = _step_index_of(e)
        kind = getattr(e, "kind", "")
        if idx is None:
            continue
        if kind == "capability.executed":
            executed_idx.add(idx)
        elif kind == "verification.passed":
            vpass_idx.add(idx)
        elif kind == "verification.failed":
            vfail_idx.add(idx)
        elif kind in _DENIAL_EVENTS:
            denied_idx.add(idx)

    # A denial event sometimes carries only scope/resource, not a step index.
    # Fall back to matching the resource so a real denial is never lost.
    denied_resources = {
        str(_detail(e).get("resource"))
        for e in events
        if getattr(e, "kind", "") in _DENIAL_EVENTS and _detail(e).get("resource")
    }

    doubt_idx = {
        getattr(r, "step_index", None)
        for r in open_recoveries
        if str(getattr(getattr(r, "status", ""), "value", getattr(r, "status", ""))) == "required"
    }

    out: list[StepEvidence] = []
    for step in task.steps:
        spec_key = (step.capability, step.action)
        retry_safe = (retry_safe_by_action or {}).get(spec_key, True)
        resource = None
        params = getattr(step, "params", {}) or {}
        for key in ("path", "url", "resource"):
            if isinstance(params.get(key), str):
                resource = params[key]
                break
        out.append(StepEvidence(
            index=step.index,
            capability=step.capability,
            action=step.action,
            resource=resource,
            status=step.status,
            requirement=requirement_of(step),
            verification_policy=(step.verification.policy if step.verification else None),
            executed=step.index in executed_idx,
            verification_passed=step.index in vpass_idx,
            verification_failed=step.index in vfail_idx,
            denied=(step.index in denied_idx) or (resource is not None and resource in denied_resources),
            in_doubt=step.index in doubt_idx,
            retry_safe=retry_safe,
            attempts=getattr(step, "attempts", 0),
            error=getattr(step, "error", None),
            failure_indicator=result_failure_indicator(getattr(step, "result", None)),
        ))
    return out


# --------------------------------------------------------------------------- #
# 3. Step-outcome classification (the transition rules)
# --------------------------------------------------------------------------- #


def classify(ev: StepEvidence) -> Outcome:
    """Assign exactly one canonical outcome. Order matters and is normative.

    Precedence, highest first:

    1. IN_DOUBT      - an open recovery requirement outranks everything. An
                       ambiguous non-idempotent effect is never "succeeded",
                       never "failed" (which would invite a retry), and never
                       silently completed.
    2. DENIED        - a genuine authorization decision. Outranks FAILED so a
                       denial is never mislabelled an execution error.
    3. NOT_RUN       - no execution, no denial, and not an explicit skip.
    4. SKIPPED       - explicitly, deliberately not executed.
    5. FAILED        - verification failed, or an error was recorded.
    6. UNVERIFIABLE  - executed, but no authoritative postcondition established.
    7. SUCCEEDED     - executed AND verification passed under a real policy.

    Note SKIPPED is checked AFTER NOT_RUN's guard but is itself explicit: a
    step marked SKIPPED with no execution is SKIPPED, not NOT_RUN.
    """
    if ev.in_doubt:
        return Outcome.IN_DOUBT
    if ev.denied:
        return Outcome.DENIED
    if ev.status == StepStatus.SKIPPED:
        return Outcome.SKIPPED
    if not ev.executed:
        return Outcome.NOT_RUN
    if ev.verification_failed or ev.status == StepStatus.FAILED:
        return Outcome.FAILED
    # A shape-only policy may not outvote the result's own failure report.
    # This is what stops "HTTP 500 with a well-shaped body" becoming success.
    if ev.failure_indicator and ev.verification_policy in _SHAPE_ONLY_POLICIES:
        return Outcome.FAILED
    if not ev.verification_policy or not ev.verification_passed:
        return Outcome.UNVERIFIABLE
    return Outcome.SUCCEEDED


def may_auto_repeat(ev: StepEvidence, outcome: Outcome) -> bool:
    """Whether the engine may retry this step without human acknowledgement."""
    if outcome in _NO_AUTO_REPEAT:
        return False
    if not ev.retry_safe:
        # A non-idempotent action that already executed must not be blindly
        # repeated: its effect may have landed even though we lost the answer.
        return not ev.executed
    return True


# --------------------------------------------------------------------------- #
# 4. Goal-completion predicate
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class CompletionVerdict:
    """Authoritative answer to "may this task/goal be COMPLETED?"."""

    completed: bool
    achievement: str                     # achieved | partial | unachieved | unknown
    blockers: tuple[tuple[int, str], ...] = ()
    required_total: int = 0
    required_succeeded: int = 0
    optional_total: int = 0
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "completed": self.completed,
            "achievement": self.achievement,
            "blockers": [list(b) for b in self.blockers],
            "required_total": self.required_total,
            "required_succeeded": self.required_succeeded,
            "optional_total": self.optional_total,
            "reasons": list(self.reasons),
        }


def completion_verdict(evidence: list[StepEvidence]) -> CompletionVerdict:
    """The authoritative goal-completion predicate.

    COMPLETED iff:
      * every REQUIRED step classifies as SUCCEEDED (executed + verified), AND
      * no step anywhere is IN_DOUBT (an ambiguous non-idempotent mutation is a
        safety blocker regardless of whether the step was optional), AND
      * there is at least one required step (an empty required set is not
        evidence that anything was accomplished).

    Optional steps that are SKIPPED / NOT_RUN / FAILED / DENIED / UNVERIFIABLE
    do not block completion, and never contribute positive knowledge.

    Explicitly NOT sufficient: a model summary, a successful API response, a
    non-empty result, a well-shaped result, or a step being "handled".
    """
    outcomes = [(ev, classify(ev)) for ev in evidence]
    required = [(ev, o) for ev, o in outcomes if ev.requirement == Requirement.REQUIRED]
    optional = [(ev, o) for ev, o in outcomes if ev.requirement == Requirement.OPTIONAL]

    blockers: list[tuple[int, str]] = []
    reasons: list[str] = []

    for ev, o in required:
        if o in _BLOCKING:
            blockers.append((ev.index, o.value))
    for ev, o in optional:
        if o == Outcome.IN_DOUBT:
            blockers.append((ev.index, "in_doubt_optional"))
            reasons.append("an optional non-idempotent mutation is in doubt")

    succeeded = sum(1 for _, o in required if o == Outcome.SUCCEEDED)

    if not required:
        reasons.append("no required steps: nothing establishes the requested outcome")
        return CompletionVerdict(False, "unknown", tuple(blockers), 0, 0, len(optional), tuple(reasons))

    if blockers:
        achievement = "partial" if succeeded else "unachieved"
        if any(o == Outcome.IN_DOUBT for _, o in outcomes):
            achievement = "unknown"
        return CompletionVerdict(
            False, achievement, tuple(blockers), len(required), succeeded, len(optional), tuple(reasons)
        )

    return CompletionVerdict(
        True, "achieved", (), len(required), succeeded, len(optional), tuple(reasons)
    )


# --------------------------------------------------------------------------- #
# 5. Knowledge-promotion predicate
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PromotionVerdict:
    """Whether an experience may become positive, reusable knowledge."""

    positive_achievement: bool
    permission_belief: bool
    negative_guidance: bool
    confidence_cap: float
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "positive_achievement": self.positive_achievement,
            "permission_belief": self.permission_belief,
            "negative_guidance": self.negative_guidance,
            "confidence_cap": self.confidence_cap,
            "reasons": list(self.reasons),
        }


def promotion_verdict(
    evidence: list[StepEvidence],
    completion: CompletionVerdict | None = None,
) -> PromotionVerdict:
    """The knowledge-promotion predicate.

    Positive achievement knowledge requires ALL of:
      * the goal-completion predicate returned COMPLETED, AND
      * at least one REQUIRED step classified SUCCEEDED, AND
      * that step's verification was authoritative and passed, AND
      * no step is IN_DOUBT.

    A permission belief requires a GENUINE authorization decision event for the
    specific (capability, action, resource). A generic exception, network
    failure, timeout or malformed result must NEVER produce one.

    Confidence is CAPPED by the weakest evidence in the chain, so an unverified
    or partially-skipped goal cannot mint a high-confidence belief.
    """
    completion = completion or completion_verdict(evidence)
    outcomes = [(ev, classify(ev)) for ev in evidence]
    reasons: list[str] = []

    any_doubt = any(o == Outcome.IN_DOUBT for _, o in outcomes)
    required_success = any(
        o == Outcome.SUCCEEDED and ev.requirement == Requirement.REQUIRED
        for ev, o in outcomes
    )

    positive = bool(completion.completed and required_success and not any_doubt)
    if not positive:
        if any_doubt:
            reasons.append("in-doubt mutation: outcome unknown")
        if not completion.completed:
            reasons.append(f"goal not completed ({completion.achievement})")
        if not required_success:
            reasons.append("no required step was executed and verified")

    permission = any(o == Outcome.DENIED for _, o in outcomes)
    negative = any(
        o in (Outcome.FAILED, Outcome.DENIED, Outcome.SKIPPED,
              Outcome.UNVERIFIABLE, Outcome.NOT_RUN, Outcome.IN_DOUBT)
        for _, o in outcomes
    )

    # Confidence calibration: evidence quality bounds belief strength.
    if any_doubt:
        cap = 0.2
    elif not positive:
        cap = 0.4
    elif any(o == Outcome.UNVERIFIABLE for _, o in outcomes):
        cap = 0.5
    elif any(o == Outcome.SKIPPED and ev.requirement == Requirement.REQUIRED
             for ev, o in outcomes):
        cap = 0.5
    else:
        cap = 0.9

    return PromotionVerdict(positive, permission, negative, cap, tuple(reasons))


def permission_denial_for(
    events: Iterable[Any], capability: str, action: str, resource: str | None
) -> dict[str, Any] | None:
    """Return the GENUINE authorization decision for this target, or None.

    This is the only admissible source of a permission belief. Matching on
    error text ("not permitted", "fail closed", ...) is forbidden: a missing
    file, a timeout or a malformed payload can contain such words without any
    authorization decision having occurred.
    """
    for e in events:
        if getattr(e, "kind", "") not in _DENIAL_EVENTS:
            continue
        d = _detail(e)
        if resource is not None and d.get("resource") not in (None, resource):
            continue
        if d.get("capability") not in (None, capability):
            continue
        if d.get("action") not in (None, action):
            continue
        return {"kind": e.kind, "scope": d.get("scope"), "reason": d.get("reason"),
                "resource": d.get("resource")}
    return None


# --------------------------------------------------------------------------- #
# 6. Contradiction handling and memory correction
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class BeliefResolution:
    """How an incoming observation resolves against an active belief."""

    action: str                  # insert | supersede | adopt | retract
    confidence: float
    reasons: tuple[str, ...] = ()


def resolve_belief(
    active_confidence: float | None,
    incoming_confidence: float,
    *,
    contradicts: bool,
    incoming_licenses_success: bool,
) -> BeliefResolution:
    """Evidence-directed resolution, replacing the strictly-higher ratchet.

    Today ``persist_belief`` supersedes ONLY on strictly higher confidence, so
    a false success recorded at 0.9 can never be corrected downward. The
    contract makes the direction of correction depend on EVIDENCE, not on
    which number is bigger:

    * contradicting evidence always supersedes, even at lower confidence;
    * a claim that does not license success can never raise confidence;
    * agreement adopts the existing revision (no version churn).
    """
    if active_confidence is None:
        return BeliefResolution("insert", incoming_confidence, ("no active revision",))
    if contradicts:
        return BeliefResolution(
            "supersede", incoming_confidence,
            ("contradicting evidence supersedes regardless of confidence direction",),
        )
    if not incoming_licenses_success and incoming_confidence > active_confidence:
        return BeliefResolution(
            "adopt", active_confidence,
            ("unlicensed success claim may not raise confidence",),
        )
    if incoming_confidence > active_confidence:
        return BeliefResolution("supersede", incoming_confidence, ("stronger agreeing evidence",))
    return BeliefResolution("adopt", active_confidence, ("weaker or equal agreeing evidence",))


# --------------------------------------------------------------------------- #
# 7. Production-behaviour observer (for before/after comparison)
# --------------------------------------------------------------------------- #


def production_conclusion(task: Task, episode: Any | None, beliefs: Iterable[Any]) -> dict[str, Any]:
    """What Arion CURRENTLY concludes, read from real persisted objects."""
    statements = [getattr(b, "statement", "") for b in beliefs]
    return {
        "task_status": task.status.value if isinstance(task.status, TaskStatus) else str(task.status),
        "step_statuses": [s.status.value for s in task.steps],
        "episode_outcome": getattr(episode, "outcome", None),
        "episode_unverifiable": (getattr(episode, "verification", {}) or {}).get("unverifiable", []),
        "claims_achievable": any("is achievable" in s for s in statements),
        "claims_not_permitted": any("is not permitted by current policy" in s for s in statements),
        "belief_statements": statements,
    }
