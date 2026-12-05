"""Lifecycle integration: build structured episodes from finished tasks.

Pure helper - converts a terminal Task (plus optional audit events) into an
Episode. Used by the orchestration engine after completion/failure.

Privacy rules:
- plan_summary stores param KEY NAMES only, never values.
- failures bound error text (first 500 chars).
- authorization stores scope/resource/reason - never tokens or credentials.
- no raw prompts or model responses are ever stored.
"""

from __future__ import annotations

from typing import Any

from arion.memory.models import Episode, EPISODE_OUTCOMES
from arion.observability.events import AuditEvent
from arion.resource_identifiers import present_resource
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, new_id, utcnow
from arion.state.outcome import (
    denial_evidence,
    StepOutcome,
    TaskOutcome,
    describe_unsatisfied,
    step_outcome,
    task_outcome,
    verification_status,
)

# Denial evidence comes exclusively from step-correlated audit events
# (arion.state.outcome.denial_evidence); error wording is never consulted.


def episode_outcome_for(task: Task, events: list[AuditEvent] | None = None) -> str:
    """completed | failed | denied | recovered

    Round 2.2: the episode outcome is derived from the CANONICAL task outcome
    (arion.state.outcome), never from the coordination status alone. A task
    that reached a terminal state without verified required work is "failed"
    - it can never be recorded as "completed" - so the learning layer cannot
    be fed a success that did not happen.

    'recovered' requires a genuine mid-execution resume: a task.resumed event
    whose checkpoint had begun executing steps (mid_execution=True). A
    plan-only checkpoint (the normal start-of-run boundary) is NOT an
    interruption - resuming from it is a plain completed run, so successful
    tasks still yield 'completed' episodes (and prefer guidance).
    """
    # R3-G03: denial must be correlated to the step it refused, so the task
    # verdict and the episode label are computed from the same evidence.
    denial_steps = frozenset(
        step.index for step in task.steps
        if denial_evidence(events, step_index=step.index)
    )
    outcome = task_outcome(task, denial_steps=denial_steps)
    if outcome is TaskOutcome.DENIED:
        return "denied"
    if outcome is not TaskOutcome.SUCCEEDED:
        # Skipped/failed/unverifiable/in-doubt/not-run are all non-success.
        # A denial recorded for a step that is not the reason for failure must
        # not relabel the whole episode: the canonical task outcome decides.
        return "failed"
    resumed = [e for e in (events or []) if e.kind == "task.resumed"]
    mid_execution = any(bool(e.detail.get("mid_execution")) for e in resumed)
    if mid_execution:
        return "recovered"
    return "completed"


def _importance_for(outcome: str) -> float:
    return {"completed": 0.5, "recovered": 0.6, "denied": 0.65, "failed": 0.7}.get(outcome, 0.5)


def build_episode_from_task(
    task: Task,
    events: list[AuditEvent] | None = None,
    registry: Any | None = None,
) -> Episode:
    """Construct a structured episode from a terminal task.

    When a registry is provided, each step's DECLARED resource value (from the
    ActionSpec resource_param) is recorded in `resources` - structured safe
    metadata that lets later planning guidance be resource-aware. Arbitrary
    param values are still never stored.
    """
    events = events or []
    outcome = episode_outcome_for(task, events)
    # R3-G03: DENIED comes from step-correlated authoritative audit evidence,
    # never from error wording. With no audit trail at all the canonical
    # helpers fall back to their deprecated text path (legacy records only).
    denial_steps = frozenset(
        step.index for step in task.steps
        if denial_evidence(events, step_index=step.index)
    )

    plan_summary = [
        {
            "index": s.index,
            "intent": s.intent,
            "capability": s.capability,
            "action": s.action,
            "status": s.status.value,
            # Round 2.2: the canonical step outcome + required flag travel with
            # the episode so downstream consumers (retrieval, guidance,
            # reflection, red-team audits) can distinguish "attempted" from
            # "executed" from "accomplished" without re-deriving policy.
            "outcome": step_outcome(s, denied=_denied(s, denial_steps)).value,
            "required": bool(getattr(s, "required", True)),
            "params_keys": sorted(s.params.keys()),  # keys only - never values
        }
        for s in task.steps
    ]
    actions = [
        {"capability": s.capability, "action": s.action, "status": s.status.value, "attempts": s.attempts}
        for s in task.steps
    ]
    resources: list[dict[str, Any]] = []
    if registry is not None:
        for s in task.steps:
            spec = None
            try:
                spec = registry.action_spec(s.capability, s.action)
            except Exception:
                spec = None
            if spec is not None and spec.resource_kind and spec.resource_param:
                value = s.params.get(spec.resource_param)
                if isinstance(value, str) and value:
                    presentation = present_resource(spec.resource_kind, value)
                    resources.append({
                        "step": s.index,
                        "capability": s.capability,
                        "action": s.action,
                        "resource_kind": spec.resource_kind,
                        "resource": presentation.display,
                        "resource_fingerprint": presentation.fingerprint,
                        "resource_redacted": presentation.redacted,
                        "status": s.status.value,
                    })
    # ADR-060 D9: record WHY a step is believed to have succeeded, not merely
    # that it did. `unverifiable` names the case the audit found most
    # dangerous - a capability returned successfully and nothing established
    # that the intended outcome occurred - so that "executed" can never again
    # be silently equated with "achieved".
    verification = {
        # `passed` = executed AND verified. A skipped or denied step is never
        # in here, which is why it can never mint success knowledge.
        "passed": [s.index for s in task.steps
                   if step_outcome(s, denied=_denied(s, denial_steps)) is StepOutcome.SUCCEEDED],
        "failed": [s.index for s in task.steps
                   if step_outcome(s, denied=_denied(s, denial_steps)) is StepOutcome.FAILED],
        "policies": {
            str(s.index): (s.verification.policy if s.verification else None)
            for s in task.steps
        },
        "unverifiable": [
            s.index
            for s in task.steps
            if step_outcome(s, denied=_denied(s, denial_steps)) is StepOutcome.UNVERIFIABLE
        ],
        # Round 2.2 canonical outcome truth, recorded durably for provenance.
        "outcome": task_outcome(task, denial_steps=denial_steps).value,
        "verification_status": verification_status(task, denial_steps=denial_steps),
        "required": [s.index for s in task.steps if getattr(s, "required", True)],
        "skipped_required": [
            s.index for s in task.steps
            if getattr(s, "required", True) and step_outcome(s, denied=_denied(s, denial_steps)) is StepOutcome.SKIPPED
        ],
        "denied": [s.index for s in task.steps
                   if step_outcome(s, denied=_denied(s, denial_steps)) is StepOutcome.DENIED],
        "in_doubt": [s.index for s in task.steps
                     if step_outcome(s, denied=_denied(s, denial_steps)) is StepOutcome.IN_DOUBT],
    }

    failures: list[dict[str, Any]] = []
    for s in task.steps:
        if s.status == StepStatus.FAILED and s.error:
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": s.error[:500],
                "category": _category_for(s, task, events, denial_steps=denial_steps),
                "outcome": step_outcome(s, denied=_denied(s, denial_steps)).value,
            })
    # Round 2.2: required work that was deliberately never executed is a
    # FAILURE OF THE OUTCOME (nothing was accomplished) even though no step
    # "failed". Recording it keeps the refusal visible to provenance without
    # pretending anything ran; `category=not_executed` tells the guidance
    # layer that no execution evidence exists, so no permission belief may be
    # derived from it.
    for s in task.steps:
        if (getattr(s, "required", True)
                and step_outcome(s, denied=_denied(s, denial_steps)) is StepOutcome.SKIPPED
                and not any(f.get("step") == s.index for f in failures)):
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": (s.skipped_reason or "required step not executed")[:500],
                "category": "not_executed",
                "outcome": StepOutcome.SKIPPED.value,
            })
    if task.error and not failures:
        failures.append({"step": None, "error": task.error[:500],
                         "category": _category_for(None, task, events, denial_steps=denial_steps)})

    denials = [
        {
            "scope": e.detail.get("scope"),
            "resource_kind": e.detail.get("resource_kind"),
            "resource": e.detail.get("resource"),
            "resource_fingerprint": e.detail.get("resource_fingerprint"),
            "resource_redacted": bool(e.detail.get("resource_redacted", False)),
            "reason": str(e.detail.get("reason", ""))[:200],
        }
        for e in events
        if e.kind in ("permission.denied", "approval.denied")
    ]
    authorization = {
        "denials": denials,
        "approvals_required": any(e.kind == "approval.requested" for e in events),
    }

    resumed_events = [e for e in events if e.kind == "task.resumed"]
    mid_execution = any(bool(e.detail.get("mid_execution")) for e in resumed_events)
    recovery = {
        "resumed": mid_execution,
        "plan_only_resume": bool(resumed_events) and not mid_execution,
    }

    tags: set[str] = set()
    for s in task.steps:
        tags.add(s.capability)
    tags.add(f"outcome:{outcome}")
    for f in failures:
        if f.get("category"):
            tags.add(f"category:{f['category']}")
    if recovery["resumed"]:
        tags.add("recovery:resumed")
    if denials:
        tags.add("authorization:denied")

    return Episode(
        episode_id=new_id("ep"),
        task_id=task.id,
        goal_id=task.goal_id,
        goal=task.description[:500],
        plan_summary=plan_summary,
        actions=actions,
        resources=resources,
        outcome=outcome,
        verification=verification,
        failures=failures,
        authorization=authorization,
        recovery=recovery,
        tags=sorted(tags),
        importance=_importance_for(outcome),
        created_at=utcnow(),
        updated_at=utcnow(),
    )


def _denied(step: PlanStep, denial_steps) -> bool:
    """Authoritative denial flag for one step (no evidence => not denied)."""
    if denial_steps is None:
        return False
    return step.index in denial_steps


def _category_for(step: PlanStep | None, task: Task, events: list[AuditEvent],
                  denial_steps=None) -> str:
    """Best-effort typed category from audit events (provider/schema/capability/execution).

    Round 2.2: a denial is its own category. Recording it as ordinary
    "execution" made an authorization refusal look like a capability defect,
    which is the provenance error that let execution errors masquerade as
    permission evidence.
    """
    # R3-G03: an authorization category requires step-correlated authoritative
    # evidence. Error wording is never sufficient, even when no audit trail was
    # supplied: an unproven denial is recorded as an ordinary execution failure.
    if denial_steps:
        if step is not None and step.index in denial_steps:
            return "authorization"
        if step is None and denial_evidence(events):
            return "authorization"
    error_events = [e for e in events if e.kind == "error" and e.detail.get("category")]
    if error_events:
        return str(error_events[-1].detail["category"])
    if task.error and task.error.startswith("planning failed"):
        return "planning"
    return "execution"
