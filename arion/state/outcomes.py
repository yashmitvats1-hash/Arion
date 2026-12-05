"""Canonical outcome truth.

Pure, side-effect-free classification of what actually became of a step and
of a task. Nothing here authorizes, executes, or learns; it only answers, from
DURABLE EVIDENCE, the questions the rest of the system used to conflate:

    what was attempted   -> StepStatus + the event ledger
    what was executed    -> attempts / mutation.attempted
    what was accomplished-> StepOutcome.SUCCEEDED (verified on this attempt)
    what was verified    -> the verification policy, its result and authority
    what may be learned  -> memory consumes StepOutcome / Achievement only

The rules, in one place:

* A step is SUCCEEDED only when it executed and an AUTHORITATIVE verification
  passed on the current attempt's result.
* A non-empty response, a successful model call, a "handled" step, the absence
  of an exception, or a completion summary are never evidence of success.
* A task is ACHIEVED only when every REQUIRED step is SUCCEEDED. An
  explicitly optional step may be anything; it is reported as not done.
* A plan that declares no required work cannot be ACHIEVED (fail closed).
* A mutation whose ledger entry is unsettled is IN_DOUBT and is never
  automatically repeated - whatever its spec says about retry safety.

`StepStatus` (the persisted lifecycle label) is deliberately left unchanged;
this module adds the evidence-derived axis next to it.

Ported from the reference contract (Agent 3, ``f10fda7``) with two changes
that the canonical gate set requires and that are recorded in the Agent 6
report:

* ``unsettled_mutations`` fences EVERY mutation with a recorded attempt, not
  only non-retry-safe ones (R3-G06 / R22-C08: only an explicit
  retry-safe + idempotent + effect-free declaration permits replay, and no
  mutation is effect-free).
* ``step_outcome`` also maps the lifecycle labels UNVERIFIABLE, IN_DOUBT,
  NOT_RUN and DENIED, which this tree persists and the reference tree does
  not.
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
#
# Shape-only policies prove that an observation was PARSED, not that the
# requested outcome happened. An effect (a mutation) therefore needs an
# effect policy the capability's own ActionSpec declares TRUSTED, or evidence
# the engine obtained independently; an HTTP fetch needs its status checked.
SHAPE_VERIFICATION_POLICIES: frozenset[str] = frozenset({"non_empty", "schema_keys"})
EFFECT_VERIFICATION_POLICIES: frozenset[str] = frozenset({"write_verified", "append_verified"})
OUTCOME_VERIFICATION_POLICIES: frozenset[str] = frozenset({"http_status_ok"})
KNOWN_VERIFICATION_POLICIES: frozenset[str] = (
    SHAPE_VERIFICATION_POLICIES | EFFECT_VERIFICATION_POLICIES | OUTCOME_VERIFICATION_POLICIES
)

# `resolve_verification_policy` authority values that mean "someone actually
# asked for this policy". "historical_default" is the engine's own fallback
# for a plan that carried no verification at all: it establishes nothing.
AUTHORITATIVE_AUTHORITIES: frozenset[str] = frozenset({"explicit", "registry"})

# Ledger events that settle a mutation attempt.
_MUTATION_SETTLED_KINDS: frozenset[str] = frozenset({
    "mutation.succeeded",
    "mutation.failed",
    "mutation.requires_recovery",
    "mutation.in_doubt",
})
_DENIAL_KINDS: frozenset[str] = frozenset({"permission.denied", "approval.denied"})


def step_is_required(step: Any) -> bool:
    """Whether the plan author declared this step REQUIRED.

    `PlanStep.required` is the canonical field (default True). An external
    planner may instead express optionality as `optional=True`; that is
    honoured at the boundary and canonicalized by the engine. Anything that is
    not an explicit declaration is REQUIRED (fail closed).
    """
    if bool(getattr(step, "optional", False)):
        return False
    required = getattr(step, "required", True)
    return required if isinstance(required, bool) else True


def step_is_accomplished(step: Any) -> bool:
    """True when a step's DURABLE record establishes accomplishment.

    The persisted canonical outcome (`PlanStep.outcome`, written by the engine
    at every terminal site) is authoritative when present: a step the engine
    classified UNVERIFIABLE / IN_DOUBT / FAILED never counts as accomplished,
    whatever its lifecycle status says. A row written before this contract
    carries only a status, and for those the lifecycle label is the best
    evidence available. Used by the goal loop and the strategy-outcome row,
    which must not treat "handled" as "done".
    """
    persisted = getattr(step, "outcome", None)
    if isinstance(persisted, str):
        return persisted == StepOutcome.SUCCEEDED.value
    return getattr(step, "status", None) == StepStatus.SUCCEEDED


def upstream_error(step: PlanStep) -> bool:
    """True when an HTTP fetch returned an unsuccessful status.

    A well-shaped response with a 4xx/5xx status is not a successful fetch,
    whatever shape policy passed (R21-C07).
    """
    if step.capability != "http.get":
        return False
    status = (step.result or {}).get("status")
    return isinstance(status, int) and not isinstance(status, bool) and not (200 <= status < 300)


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
        # Nothing in this build can evaluate the policy: the capability
        # returned and nothing established the outcome.
        return StepOutcome.UNVERIFIABLE
    if not passed:
        return StepOutcome.FAILED
    if mutating and policy not in tuple(trusted):
        # A mutation is verified only by a policy its capability has EXPLICITLY
        # declared trusted (or by evidence the engine obtained independently,
        # which the caller passes as an additional trusted policy): a
        # shape-only policy proves the response was parsed, and a self-report
        # the author has not vouched for is the executor grading its own work.
        return StepOutcome.UNVERIFIABLE
    if authority is not None and authority not in AUTHORITATIVE_AUTHORITIES:
        return StepOutcome.UNVERIFIABLE
    return StepOutcome.SUCCEEDED


def _step_id(index: int) -> str:
    return f"step_{index}"


def _kind(event: Any) -> str:
    return getattr(event, "kind", "") or ""


def _detail(event: Any) -> dict:
    detail = getattr(event, "detail", None)
    return detail if isinstance(detail, dict) else {}


def step_was_denied(events: Iterable[Any] | None, index: int) -> bool:
    """True when a genuine authorization decision refused this step."""
    if not events:
        return False
    wanted = _step_id(index)
    return any(
        _kind(e) in _DENIAL_KINDS and getattr(e, "step_id", None) == wanted
        for e in events
    )


def step_mutation_unsettled(events: Iterable[Any] | None, index: int) -> bool:
    """True when the ledger's LAST mutation entry for the step is an attempt.

    `mutation.attempted` is written durably BEFORE the capability is invoked;
    `mutation.succeeded` / `mutation.failed` / `mutation.requires_recovery`
    settle it. An attempt with no settlement means the process ended inside
    the mutation window: the side effect may or may not exist.
    """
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


def _status_value(step: Any) -> str:
    status = getattr(step, "status", None)
    return status.value if isinstance(status, StepStatus) else str(status)


def step_outcome(
    step: PlanStep,
    events: Iterable[Any] | None = None,
    spec: Any | None = None,
) -> StepOutcome:
    """Canonical outcome of one step.

    The engine persists `step.outcome` when the step becomes terminal; rows
    written before this contract (and steps built by callers) are derived here
    from the durable status, verification policy and event ledger.
    """
    persisted = getattr(step, "outcome", None)
    if isinstance(persisted, str):
        try:
            return StepOutcome(persisted)
        except ValueError:
            pass
    status = _status_value(step)
    if status in (StepStatus.PENDING.value, StepStatus.RUNNING.value):
        return StepOutcome.NOT_RUN
    if status == StepStatus.SKIPPED.value:
        return StepOutcome.SKIPPED
    if status == StepStatus.NOT_RUN.value:
        return StepOutcome.NOT_RUN
    if status == StepStatus.UNVERIFIABLE.value:
        return StepOutcome.UNVERIFIABLE
    if status == StepStatus.IN_DOUBT.value:
        return StepOutcome.IN_DOUBT
    if status == StepStatus.DENIED.value:
        # The legacy lifecycle label for a refusal; the canonical outcome is
        # the same fact.
        return StepOutcome.DENIED
    mutating = False
    if spec is not None:
        try:
            from arion.capabilities.registry import is_mutating

            mutating = bool(is_mutating(spec))
        except Exception:
            mutating = False
    if status == StepStatus.SUCCEEDED.value:
        if step_mutation_unsettled(events, step.index):
            return StepOutcome.IN_DOUBT
        if upstream_error(step):
            return StepOutcome.FAILED
        policy = step.verification.policy if step.verification is not None else None
        trusted = tuple(getattr(spec, "trusted_verification", ()) or ()) if spec is not None else ()
        return classify_verification(
            policy, True, mutating=mutating, authority="explicit", trusted=trusted)
    # status == failed (or the legacy DENIED label)
    if step_was_denied(events, step.index):
        return StepOutcome.DENIED
    if step_mutation_unsettled(events, step.index):
        return StepOutcome.IN_DOUBT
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
    """The authoritative task-completion predicate.

    COMPLETED is allowed only when every required step is SUCCEEDED. A task
    with no required step cannot be achieved (fail closed): "nothing was
    required" is not evidence that anything was accomplished.
    """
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
        reason = "; ".join(_describe(s, outcomes[s.index]) for s in required_steps
                           if outcomes[s.index] is StepOutcome.IN_DOUBT)
    elif any(o is StepOutcome.UNVERIFIABLE for o in required_outcomes):
        achievement = Achievement.UNVERIFIED
        reason = "; ".join(_describe(s, outcomes[s.index]) for s in required_steps
                           if outcomes[s.index] is StepOutcome.UNVERIFIABLE)
    elif any(o is StepOutcome.SUCCEEDED for o in outcomes.values()):
        achievement = Achievement.PARTIAL
        reason = "; ".join(_describe(s, outcomes[s.index]) for s in required_steps
                           if outcomes[s.index] is not StepOutcome.SUCCEEDED)
    else:
        achievement = Achievement.NOT_ACHIEVED
        reason = "; ".join(_describe(s, outcomes[s.index]) for s in required_steps
                           if outcomes[s.index] is not StepOutcome.SUCCEEDED)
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
    """Non-terminal steps whose mutation was already attempted.

    These are the steps a resume must NEVER dispatch again: the durable task
    row is behind the ledger, so the side effect may already exist. The rule
    is deliberately stricter than "the last ledger entry is an attempt" -
    a crash between the settling event and the task save leaves a settled
    ledger beside a stale row, and replaying the mutation there would apply a
    non-idempotent effect twice. NO mutation is exempt: a spec's `retry_safe`
    flag governs a REPORTED failure (the capability returned, so the outcome
    is known); it never authorizes repeating an attempt whose outcome was
    never recorded (R3-G06 / R22-C08).
    """
    if not events:
        return []
    from arion.capabilities.registry import is_mutating

    out: list[tuple[PlanStep, Any]] = []
    for step in task.steps:
        if step.status not in (StepStatus.PENDING, StepStatus.RUNNING):
            continue
        spec = _spec_for(registry, step)
        if spec is None or not is_mutating(spec):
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
