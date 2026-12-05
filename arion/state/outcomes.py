"""Canonical outcome truth (Round 2.2 / Agent 3 D-1..D-9 contract).

Pure, side-effect-free classification of what actually became of a step and
of a task. Nothing here authorizes, executes, or learns; it only answers, from
DURABLE EVIDENCE, the questions the rest of the system used to conflate:

    what was attempted   -> StepStatus + the event ledger
    what was executed    -> attempts / mutation.attempted
    what was accomplished-> StepOutcome.SUCCEEDED (verified on this attempt)
    what was verified    -> the verification policy, its result and authority
    what may be learned  -> memory consumes StepOutcome / Achievement only

Reconciled with PR #30's `ok=False` verification authority (F04),
`ActionSpec.default_verification` / ADR-060 D4-D5 resolution rules,
Agent 3 D-1..D-9 (`V-AUTH-5` persisted cache may only take away, `OBS-1`
conflicting verified observations, `RECOVER-2` `step.recovered`), and
Agent 22 HTTP/error-shaped observation hardening.
"""

from __future__ import annotations

import json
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

_MUTATION_UNSETTLED_KINDS: frozenset[str] = frozenset({
    "mutation.attempted",
    "mutation.requires_recovery",
    "mutation.in_doubt",
})
_MUTATION_SETTLED_KINDS: frozenset[str] = frozenset({
    "mutation.succeeded",
    "mutation.failed",
    "mutation.requires_recovery",
    "mutation.in_doubt",
})
_EXECUTION_EVENT_KINDS: frozenset[str] = frozenset({
    "capability.executed",
    "observation.recorded",
    "mutation.attempted",
    "mutation.succeeded",
    "mutation.failed",
    "mutation.requires_recovery",
    "mutation.in_doubt",
    "verification.passed",
    "verification.failed",
})
_DENIAL_KINDS: frozenset[str] = frozenset({
    "permission.denied",
    "approval.denied",
    "goal.approval.denied",
})
_ERROR_STATUS_STRINGS: frozenset[str] = frozenset({
    "error", "failed", "failure", "denied", "rejected", "timeout", "timed_out",
})
_RESOURCE_PARAM_KEYS: tuple[str, ...] = ("path", "url", "dest", "source", "target", "resource")
_VALID_OUTCOME_VALUES: frozenset[str] = frozenset(o.value for o in StepOutcome)


def step_is_required(step: Any) -> bool:
    """Whether the plan author declared this step REQUIRED (R-REQ-1).

    `PlanStep.required` is the canonical field (default True). Only explicit
    `required is False` or `optional is True` makes a step optional; absent,
    null, 0, "false", [], {}, and 1 are all REQUIRED (fail closed).
    """
    if getattr(step, "optional", False) is True:
        return False
    required = getattr(step, "required", True)
    return False if required is False else True


def step_is_accomplished(step: Any) -> bool:
    """True when a step's DURABLE record establishes accomplishment."""
    persisted = getattr(step, "outcome", None)
    if isinstance(persisted, str):
        return persisted == StepOutcome.SUCCEEDED.value
    if getattr(step, "verification_absent", False):
        return False
    return getattr(step, "status", None) == StepStatus.SUCCEEDED


def upstream_error(step: PlanStep) -> bool:
    """True when a step observation is error-shaped (`ok!=True`, `error`, HTTP error, etc.).

    Enforces V-AUTH-2 / 2b / 2c and Agent 22's error-shaped dict rules:
    - `ok` present and not `True`
    - `success` present and not `True`
    - `error` present and not in `(None, False, "")`
    - integer `status` (excluding `bool`) outside `200..299`
    - error status strings
    - HTTP `http.get` observation with explicit `"body": None`
    """
    result = getattr(step, "result", None)
    if isinstance(result, dict):
        if "ok" in result and result["ok"] is not True:
            return True
        if "success" in result and result["success"] is not True:
            return True
        if "error" in result and result["error"] not in (None, False, ""):
            return True
        status = result.get("status")
        if isinstance(status, int) and not isinstance(status, bool):
            if not (200 <= status <= 299):
                return True
        elif isinstance(status, str) and status.strip().lower() in _ERROR_STATUS_STRINGS:
            return True
        if step.capability == "http.get" and "body" in result and result["body"] is None:
            return True
    return False


def _verification_args_valid(step: PlanStep) -> bool:
    """Validate structural/bounded args on `step.verification` (V-AUTH-1b + Agent 22)."""
    v = getattr(step, "verification", None)
    if v is None:
        return False
    policy = getattr(v, "policy", None)
    args = getattr(v, "args", None)
    if args is None:
        args = {}
    if not isinstance(args, dict):
        return False
    if policy == "schema_keys":
        keys = args.get("keys")
        return (
            isinstance(keys, list)
            and len(keys) > 0
            and all(isinstance(k, str) and bool(k.strip()) and k == k.strip() for k in keys)
        )
    if policy == "http_status_ok":
        low = args.get("min", 200)
        high = args.get("max", 299)
        return (
            isinstance(low, int) and not isinstance(low, bool)
            and isinstance(high, int) and not isinstance(high, bool)
            and 200 <= low <= high <= 299
        )
    return True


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
    if mutating and trusted:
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


def _event_matches_step(event: Any, index: int) -> bool:
    if getattr(event, "step_id", None) == _step_id(index):
        return True
    detail = getattr(event, "detail", None)
    return isinstance(detail, dict) and detail.get("step_index") == index


def step_was_denied(events: Iterable[Any] | None, index: int) -> bool:
    """True ONLY when a step-correlated authorization decision refused this step."""
    if not events:
        return False
    return any(
        _kind(e) in _DENIAL_KINDS and _event_matches_step(e, index)
        for e in events
    )


def step_recovered_in_doubt(events: Iterable[Any] | None, index: int) -> bool:
    """True when `step.recovered` durably recorded `decision == 'in_doubt'` (RECOVER-2)."""
    if not events:
        return False
    for e in events:
        if _kind(e) == "step.recovered" and _event_matches_step(e, index):
            detail = getattr(e, "detail", None) or {}
            if isinstance(detail, dict) and detail.get("decision") == StepOutcome.IN_DOUBT.value:
                return True
    return False


def step_mutation_unsettled(events: Iterable[Any] | None, index: int) -> bool:
    """True when the ledger's LAST mutation entry for the step is unsettled (IN-DOUBT-3)."""
    if not events:
        return False
    last = None
    for e in events:
        kind = _kind(e)
        if not _event_matches_step(e, index):
            continue
        if kind == "mutation.attempted" or kind in _MUTATION_SETTLED_KINDS:
            last = kind
    return last in _MUTATION_UNSETTLED_KINDS


def step_mutation_attempted(events: Iterable[Any] | None, index: int) -> bool:
    """True when the ledger records ANY mutation attempt for this step."""
    if not events:
        return False
    return any(
        _kind(e) == "mutation.attempted" and _event_matches_step(e, index)
        for e in events
    )


def _has_execution_event(events: Iterable[Any] | None, index: int) -> bool:
    if not events:
        return False
    return any(_kind(e) in _EXECUTION_EVENT_KINDS and _event_matches_step(e, index) for e in events)


def _latest_verification_verdict(events: Iterable[Any] | None, step: PlanStep) -> str | None:
    """Return the latest durable verification event kind for `step` (if any)."""
    if not events:
        return None
    verdict: str | None = None
    for e in events:
        kind = _kind(e)
        if kind in ("verification.passed", "verification.failed", "verification.unverifiable") and _event_matches_step(e, step.index):
            verdict = kind
    return verdict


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


def _subject_resource(step: PlanStep) -> str | None:
    params = getattr(step, "params", None)
    if not isinstance(params, dict):
        return None
    for key in _RESOURCE_PARAM_KEYS:
        val = params.get(key)
        if isinstance(val, str) and val:
            return val
    return None


def _normalized_observation_signature(result: Any) -> str | None:
    if not isinstance(result, dict) or not result:
        return None
    ignored = frozenset({"ts", "timestamp", "duration_ms", "url_fingerprint"})
    cleaned = {k: v for k, v in result.items() if k not in ignored}
    try:
        return json.dumps(cleaned, sort_keys=True, separators=(",", ":"), default=str)
    except (TypeError, ValueError):
        return repr(sorted((str(k), repr(v)) for k, v in cleaned.items()))


def step_conflicting_observations(
    steps: Iterable[PlanStep],
    registry: Any | None = None,
) -> set[int]:
    """Identify step indices whose verified observations conflict on the same subject (OBS-1..4).

    When two SUCCEEDED, non-error-shaped read-only steps within the same
    uninterrupted epoch observe the same `(capability, action, resource)` subject
    with materially disagreeing payloads, the subject is not established and
    every step taking part in that conflict is returned (per-subject only:
    unrelated subjects are never affected). Sequential mutations and reads
    separated by a mutation on the same resource do not conflict.
    """
    ordered = sorted(steps, key=lambda s: getattr(s, "index", 0))
    by_subject: dict[tuple[str, str, str], list[tuple[int, str]]] = {}
    conflicting: set[int] = set()
    for step in ordered:
        status = step.status.value if isinstance(step.status, StepStatus) else str(step.status)
        if status != StepStatus.SUCCEEDED.value:
            continue
        spec = _spec_for(registry, step)
        se = getattr(spec, "side_effects", None) if spec is not None else None
        is_mutating = (
            se in ("mutating", "irreversible")
            or getattr(step, "action", "") in ("write", "append", "delete", "rm", "mkdir")
        )
        res = _subject_resource(step)
        if is_mutating:
            if res:
                for key in [k for k in by_subject if k[2] == res]:
                    entries = by_subject.pop(key)
                    if len({sig for _, sig in entries}) > 1:
                        conflicting.update(idx for idx, _ in entries)
            continue
        if upstream_error(step):
            continue
        if not res:
            continue
        sig = _normalized_observation_signature(getattr(step, "result", None))
        if sig is None:
            continue
        by_subject.setdefault((step.capability, step.action, res), []).append((step.index, sig))

    for entries in by_subject.values():
        if len(entries) < 2:
            continue
        distinct_sigs = {sig for _, sig in entries}
        if len(distinct_sigs) > 1:
            conflicting.update(idx for idx, _ in entries)
    return conflicting


def step_outcome(
    step: PlanStep,
    events: Iterable[Any] | None = None,
    spec: Any | None = None,
    *,
    obs_conflict: bool = False,
) -> StepOutcome:
    """Canonical outcome of one step (Agent 3 D-1 / V-AUTH-5).

    Re-derives the outcome from durable facts (`status`, `attempts`, `result`,
    `verification`, `events`, `spec`, `obs_conflict`) first; the persisted
    `PlanStep.outcome` cache may only *take away* (e.g. preserve `in_doubt` or
    demote an otherwise-`succeeded` derivation to `unverifiable`), never raise
    a non-success to `succeeded`.
    """
    status = step.status.value if isinstance(step.status, StepStatus) else str(step.status)
    attempts = getattr(step, "attempts", 0) or 0
    result = getattr(step, "result", None)
    mutating = False
    retry_safe = False
    if spec is not None:
        try:
            from arion.capabilities.registry import is_mutating

            mutating = bool(is_mutating(spec))
            retry_safe = getattr(spec, "retry_safe", None) is True
        except Exception:
            mutating = False
            retry_safe = False

    if status == StepStatus.PENDING.value:
        derived = StepOutcome.NOT_RUN
    elif status == StepStatus.RUNNING.value:
        if retry_safe:
            derived = StepOutcome.NOT_RUN
        elif attempts == 0 and result is None and not _has_execution_event(events, step.index):
            derived = StepOutcome.NOT_RUN
        else:
            derived = StepOutcome.IN_DOUBT
    elif status == StepStatus.SKIPPED.value:
        derived = StepOutcome.SKIPPED
    elif status == StepStatus.SUCCEEDED.value:
        if step_recovered_in_doubt(events, step.index) or (
            not retry_safe and step_mutation_unsettled(events, step.index)
        ):
            derived = StepOutcome.IN_DOUBT
        elif upstream_error(step):
            derived = StepOutcome.FAILED
        elif events is not None and attempts == 0 and result is None and not _has_execution_event(events, step.index):
            derived = StepOutcome.NOT_RUN
        elif (events is not None or attempts > 0) and result is None:
            derived = StepOutcome.UNVERIFIABLE
        elif obs_conflict:
            derived = StepOutcome.UNVERIFIABLE
        elif getattr(step, "verification_absent", False) or not _verification_args_valid(step):
            derived = StepOutcome.UNVERIFIABLE
        else:
            verdict = _latest_verification_verdict(events, step)
            if verdict == "verification.failed":
                derived = StepOutcome.FAILED
            elif verdict == "verification.unverifiable":
                derived = StepOutcome.UNVERIFIABLE
            else:
                policy = step.verification.policy if step.verification is not None else None
                trusted = _trusted_policies_for(spec)
                derived = classify_verification(
                    policy, True, mutating=mutating, authority="explicit", trusted=trusted,
                )
    else:
        # status == failed (or unknown terminal)
        if step_was_denied(events, step.index):
            derived = StepOutcome.DENIED
        elif step_recovered_in_doubt(events, step.index) or (
            not retry_safe and step_mutation_unsettled(events, step.index)
        ):
            derived = StepOutcome.IN_DOUBT
        else:
            err = (step.error or "").lower()
            verdict = _latest_verification_verdict(events, step)
            pol = step.verification.policy if getattr(step, "verification", None) is not None else None
            if "recovery required" in err or "mutation lock ownership lost" in err or "in_doubt" in err:
                derived = StepOutcome.IN_DOUBT
            elif (
                verdict == "verification.unverifiable"
                or getattr(step, "verification_absent", False)
                or (pol is not None and pol not in KNOWN_VERIFICATION_POLICIES)
                or (step.verification is not None and not _verification_args_valid(step))
                or any(m in err for m in ("verification policy", "unverifiable", "refusing to execute a mutation"))
            ):
                derived = StepOutcome.UNVERIFIABLE
            else:
                derived = StepOutcome.FAILED

    # V-AUTH-5: persisted `step.outcome` may only take away, never raise.
    persisted = getattr(step, "outcome", None)
    if isinstance(persisted, str) and persisted in _VALID_OUTCOME_VALUES:
        if persisted == StepOutcome.IN_DOUBT.value:
            return StepOutcome.IN_DOUBT
        if derived is StepOutcome.SUCCEEDED and persisted != StepOutcome.SUCCEEDED.value:
            return StepOutcome.UNVERIFIABLE
    return derived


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
    step_list = list(steps)
    conflicts = step_conflicting_observations(step_list, registry=registry)
    return {
        s.index: step_outcome(
            s, events, _spec_for(registry, s), obs_conflict=(s.index in conflicts)
        )
        for s in step_list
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
    optional_in_doubt: list[int] = field(default_factory=list)

    def to_detail(self) -> dict[str, Any]:
        return {
            "achievement": self.achievement.value,
            "achieved": self.achieved,
            "reason": self.reason,
            "required_steps": self.required,
            "outcomes": {str(k): v for k, v in self.outcomes.items()},
            "blocking_steps": self.blocking[:20],
            "optional_not_done": self.optional_not_done[:20],
            "optional_in_doubt": self.optional_in_doubt[:20],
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
    optional_in_doubt = [
        s.index for s in optional_steps if outcomes[s.index] is StepOutcome.IN_DOUBT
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
    elif any(o is StepOutcome.SUCCEEDED for o in required_outcomes):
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
        optional_in_doubt=optional_in_doubt,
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
    "evaluate_completion",
    "step_conflicting_observations",
    "step_is_accomplished",
    "step_is_required",
    "step_mutation_attempted",
    "step_mutation_unsettled",
    "step_outcome",
    "step_outcomes",
    "step_recovered_in_doubt",
    "step_was_denied",
    "unsettled_mutations",
    "upstream_error",
]
