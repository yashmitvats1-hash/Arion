"""Canonical outcome truth (Round 2.2 / Agent 3 contract).

Pure, side-effect-free classification of what actually became of a step and
of a task. Nothing here authorizes, executes, or learns; it only answers, from
DURABLE EVIDENCE, the questions the rest of the system used to conflate:

    what was attempted   -> StepStatus + the event ledger
    what was executed    -> attempts / mutation.attempted
    what was accomplished-> StepOutcome.SUCCEEDED (verified on this attempt)
    what was verified    -> the verification policy, its result and authority
    what may be learned  -> memory consumes StepOutcome / Achievement only

Reconciled with PR #30's `ok=False` verification authority (F04) and
`ActionSpec.default_verification` / ADR-060 D4-D5 resolution rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from arion.state.models import (
    Achievement,
    PlanStep,
    StepOutcome,
    StepStatus,
    Task,
)

# --- verification authority ------------------------------------------------
SHAPE_VERIFICATION_POLICIES: frozenset[str] = frozenset({"non_empty", "schema_keys"})
EFFECT_VERIFICATION_POLICIES: frozenset[str] = frozenset({"write_verified", "append_verified"})
OUTCOME_VERIFICATION_POLICIES: frozenset[str] = frozenset({"http_status_ok"})
KNOWN_VERIFICATION_POLICIES: frozenset[str] = (
    SHAPE_VERIFICATION_POLICIES | EFFECT_VERIFICATION_POLICIES | OUTCOME_VERIFICATION_POLICIES
)

AUTHORITATIVE_AUTHORITIES: frozenset[str] = frozenset({"explicit", "registry"})

_MUTATION_SETTLED_KINDS: frozenset[str] = frozenset({
    "mutation.succeeded",
    "mutation.failed",
    "mutation.requires_recovery",
    "mutation.in_doubt",
})
_DENIAL_KINDS: frozenset[str] = frozenset({"permission.denied", "approval.denied"})
_ERROR_STATUS_STRINGS: frozenset[str] = frozenset({
    "error", "failed", "failure", "denied", "rejected", "timeout", "timed_out",
})


def step_is_required(step: Any) -> bool:
    """Whether the plan author declared this step REQUIRED.

    `PlanStep.required` is the canonical field (default True). Anything not
    explicitly marked optional is REQUIRED (fail closed).
    """
    if bool(getattr(step, "optional", False)):
        return False
    required = getattr(step, "required", True)
    return required if isinstance(required, bool) else True


def step_is_accomplished(step: Any) -> bool:
    """True when a step's DURABLE record establishes accomplishment."""
    persisted = getattr(step, "outcome", None)
    if isinstance(persisted, str):
        return persisted == StepOutcome.SUCCEEDED.value
    if getattr(step, "verification_absent", False):
        return False
    return getattr(step, "status", None) == StepStatus.SUCCEEDED


def upstream_error(step: PlanStep) -> bool:
    """True when a step observation is error-shaped (`ok=False`, HTTP error, etc.).

    Retains PR #30's `ok=False` verification authority (F04): a well-shaped
    response with `ok=False`, `success=False`, or an error status is never a
    successful execution regardless of shape-only policies.
    """
    result = getattr(step, "result", None)
    if isinstance(result, dict):
        if result.get("ok") is False or result.get("success") is False:
            return True
        status = result.get("status")
        if isinstance(status, int) and not isinstance(status, bool):
            if status < 200 or status >= 400:
                return True
        elif isinstance(status, str) and status.strip().lower() in _ERROR_STATUS_STRINGS:
            return True
    if step.capability == "http.get" and isinstance(result, dict):
        status = result.get("status")
        if isinstance(status, int) and not isinstance(status, bool) and not (200 <= status < 300):
            return True
    return False


def classify_verification(
    policy: str | None,
    passed: bool,
    *,
    mutating: bool,
    authority: str | None,
    trusted: Iterable[str] = (),
) -> StepOutcome:
    """The outcome implied by one verification attempt on an EXECUTED step."""
    if not isinstance(policy, str) or policy not in KNOWN_VERIFICATION_POLICIES:
        return StepOutcome.UNVERIFIABLE
    if not passed:
        return StepOutcome.FAILED
    if mutating:
        trusted_set = set(trusted) | set(EFFECT_VERIFICATION_POLICIES) | set(OUTCOME_VERIFICATION_POLICIES)
        if policy not in trusted_set:
            return StepOutcome.UNVERIFIABLE
    if authority is not None and authority not in AUTHORITATIVE_AUTHORITIES:
        return StepOutcome.UNVERIFIABLE
    return StepOutcome.SUCCEEDED


def _step_id(index: int) -> str:
    return f"step_{index}"


def _kind(event: Any) -> str:
    return getattr(event, "kind", "") or ""


def step_was_denied(events: Iterable[Any] | None, index: int) -> bool:
    """True ONLY when a step-correlated authorization decision refused this step."""
    if not events:
        return False
    wanted = _step_id(index)
    return any(
        _kind(e) in _DENIAL_KINDS and getattr(e, "step_id", None) == wanted
        for e in events
    )


def step_mutation_unsettled(events: Iterable[Any] | None, index: int) -> bool:
    """True when the ledger's LAST mutation entry for the step is an attempt."""
    if not events:
        return False
    wanted = _step_id(index)
    last = None
    for e in events:
        kind = _kind(e)
        if getattr(e, "step_id", None) != wanted:
            continue
        if kind == "mutation.attempted" or kind in _MUTATION_SETTLED_KINDS:
            last = kind
    return last == "mutation.attempted"


def step_mutation_attempted(events: Iterable[Any] | None, index: int) -> bool:
    """True when the ledger records ANY mutation attempt for this step."""
    if not events:
        return False
    wanted = _step_id(index)
    return any(
        _kind(e) == "mutation.attempted" and getattr(e, "step_id", None) == wanted
        for e in events
    )


def _trusted_policies_for(spec: Any | None) -> tuple[str, ...]:
    if spec is None:
        return ()
    policies: list[str] = list(getattr(spec, "trusted_verification", ()) or ())
    default_v = getattr(spec, "default_verification", None)
    if isinstance(default_v, dict):
        pol = default_v.get("policy")
        if isinstance(pol, str) and pol:
            policies.append(pol)
    return tuple(policies)


def step_outcome(
    step: PlanStep,
    events: Iterable[Any] | None = None,
    spec: Any | None = None,
) -> StepOutcome:
    """Canonical outcome of one step.

    Persisted `step.outcome` is authoritative when set by the engine.
    Unpersisted/legacy steps are derived from durable status, verification,
    and correlated audit events (never from error-message wording).
    """
    persisted = getattr(step, "outcome", None)
    if isinstance(persisted, str):
        try:
            return StepOutcome(persisted)
        except ValueError:
            pass
    status = step.status.value if isinstance(step.status, StepStatus) else str(step.status)
    if status in (StepStatus.PENDING.value, StepStatus.RUNNING.value):
        return StepOutcome.NOT_RUN
    if status == StepStatus.SKIPPED.value:
        return StepOutcome.SKIPPED
    mutating = False
    if spec is not None:
        try:
            from arion.capabilities.registry import is_mutating

            mutating = bool(is_mutating(spec))
        except Exception:
            mutating = False
    if status == StepStatus.SUCCEEDED.value:
        if getattr(step, "verification_absent", False):
            return StepOutcome.UNVERIFIABLE
        if step_mutation_unsettled(events, step.index):
            return StepOutcome.IN_DOUBT
        if upstream_error(step):
            return StepOutcome.FAILED
        policy = step.verification.policy if step.verification is not None else None
        trusted = _trusted_policies_for(spec)
        return classify_verification(
            policy, True, mutating=mutating, authority="explicit", trusted=trusted,
        )
    # status == failed
    if step_was_denied(events, step.index):
        return StepOutcome.DENIED
    if step_mutation_unsettled(events, step.index):
        return StepOutcome.IN_DOUBT
    err = (step.error or "").lower()
    if "recovery required" in err or "mutation lock ownership lost" in err or "in_doubt" in err:
        return StepOutcome.IN_DOUBT
    if any(m in err for m in ("verification policy", "unverifiable", "refusing to execute a mutation")):
        return StepOutcome.UNVERIFIABLE
    return StepOutcome.FAILED


def _spec_for(registry: Any | None, step: PlanStep) -> Any | None:
    if registry is None:
        return None
    try:
        return registry.action_spec(step.capability, step.action)
    except Exception:
        return None


def step_outcomes(
    steps: Iterable[PlanStep],
    events: Iterable[Any] | None = None,
    registry: Any | None = None,
) -> dict[int, StepOutcome]:
    return {
        s.index: step_outcome(s, events, _spec_for(registry, s))
        for s in steps
    }


@dataclass
class CompletionVerdict:
    """Why a task may - or may not - be reported as successful."""

    achieved: bool
    achievement: Achievement
    reason: str
    blocking: list[dict[str, Any]] = field(default_factory=list)
    outcomes: dict[int, str] = field(default_factory=dict)
    required: list[int] = field(default_factory=list)
    optional_not_done: list[int] = field(default_factory=list)

    def to_detail(self) -> dict[str, Any]:
        return {
            "achievement": self.achievement.value,
            "achieved": self.achieved,
            "reason": self.reason,
            "required_steps": self.required,
            "outcomes": {str(k): v for k, v in self.outcomes.items()},
            "blocking_steps": self.blocking[:20],
            "optional_not_done": self.optional_not_done[:20],
        }


def _describe(step: PlanStep, outcome: StepOutcome) -> str:
    detail = {
        StepOutcome.SKIPPED: step.skipped_reason or "memory guidance",
        StepOutcome.DENIED: "authorization denied",
        StepOutcome.FAILED: step.error or "execution/verification failure",
        StepOutcome.UNVERIFIABLE: step.error or "no authoritative verification",
        StepOutcome.IN_DOUBT: step.error or "mutation outcome unknown",
        StepOutcome.NOT_RUN: step.error or "never executed",
        StepOutcome.SUCCEEDED: "succeeded",
    }[outcome]
    return (
        f"required step {step.index} ({step.capability}/{step.action}) "
        f"is {outcome.value}: {detail}"[:300]
    )


def evaluate_completion(
    task: Task,
    events: Iterable[Any] | None = None,
    registry: Any | None = None,
) -> CompletionVerdict:
    """The authoritative task-completion predicate."""
    outcomes = step_outcomes(task.steps, events, registry)
    required_steps = [s for s in task.steps if step_is_required(s)]
    optional_steps = [s for s in task.steps if not step_is_required(s)]
    required_outcomes = [outcomes[s.index] for s in required_steps]
    blocking = [
        {
            "index": s.index,
            "capability": s.capability,
            "action": s.action,
            "outcome": outcomes[s.index].value,
            "detail": (s.error or s.skipped_reason or "")[:200],
        }
        for s in required_steps
        if outcomes[s.index] is not StepOutcome.SUCCEEDED
    ]
    optional_not_done = [
        s.index for s in optional_steps if outcomes[s.index] is not StepOutcome.SUCCEEDED
    ]
    if not required_steps:
        achievement = Achievement.NOT_ACHIEVED
        reason = "the plan declares no required work; nothing can be reported as achieved"
    elif all(o is StepOutcome.SUCCEEDED for o in required_outcomes):
        achievement = Achievement.ACHIEVED
        reason = "every required step executed and passed authoritative verification"
    elif any(o is StepOutcome.IN_DOUBT for o in required_outcomes):
        achievement = Achievement.IN_DOUBT
        reason = "; ".join(
            _describe(s, outcomes[s.index]) for s in required_steps
            if outcomes[s.index] is StepOutcome.IN_DOUBT
        )
    elif any(o is StepOutcome.UNVERIFIABLE for o in required_outcomes):
        achievement = Achievement.UNVERIFIED
        reason = "; ".join(
            _describe(s, outcomes[s.index]) for s in required_steps
            if outcomes[s.index] is StepOutcome.UNVERIFIABLE
        )
    elif any(o is StepOutcome.SUCCEEDED for o in outcomes.values()):
        achievement = Achievement.PARTIAL
        reason = "; ".join(
            _describe(s, outcomes[s.index]) for s in required_steps
            if outcomes[s.index] is not StepOutcome.SUCCEEDED
        )
    else:
        achievement = Achievement.NOT_ACHIEVED
        reason = "; ".join(
            _describe(s, outcomes[s.index]) for s in required_steps
            if outcomes[s.index] is not StepOutcome.SUCCEEDED
        )
    return CompletionVerdict(
        achieved=achievement is Achievement.ACHIEVED,
        achievement=achievement,
        reason=reason[:500],
        blocking=blocking,
        outcomes={i: o.value for i, o in outcomes.items()},
        required=[s.index for s in required_steps],
        optional_not_done=optional_not_done,
    )


def unsettled_mutations(
    task: Task,
    events: Iterable[Any] | None,
    registry: Any | None,
) -> list[tuple[PlanStep, Any]]:
    """Non-terminal steps whose non-retry-safe mutation was already attempted."""
    if not events:
        return []
    from arion.capabilities.registry import is_mutating

    out: list[tuple[PlanStep, Any]] = []
    for step in task.steps:
        if step.status not in (StepStatus.PENDING, StepStatus.RUNNING):
            continue
        spec = _spec_for(registry, step)
        if spec is None or not is_mutating(spec) or bool(getattr(spec, "retry_safe", False)):
            continue
        if step_mutation_attempted(events, step.index):
            out.append((step, spec))
    return out


__all__ = [
    "Achievement",
    "AUTHORITATIVE_AUTHORITIES",
    "CompletionVerdict",
    "EFFECT_VERIFICATION_POLICIES",
    "KNOWN_VERIFICATION_POLICIES",
    "OUTCOME_VERIFICATION_POLICIES",
    "SHAPE_VERIFICATION_POLICIES",
    "StepOutcome",
    "classify_verification",
    "upstream_error",
    "evaluate_completion",
    "step_is_accomplished",
    "step_is_required",
    "step_mutation_attempted",
    "step_mutation_unsettled",
    "step_outcome",
    "step_outcomes",
    "step_was_denied",
    "unsettled_mutations",
]
