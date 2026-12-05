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

from arion.capabilities.registry import KNOWN_VERIFICATION_POLICIES
from arion.memory.models import Episode, EPISODE_OUTCOMES, NON_EXECUTION_FAILURE_CATEGORIES
from arion.memory.promotion import episode_achievement
from arion.observability.events import AuditEvent
from arion.resource_identifiers import present_resource
from arion.state.models import (
    Achievement,
    PlanStep,
    StepOutcome,
    StepStatus,
    Task,
    TaskStatus,
    classify_step_outcome,
    is_task_completed,
    new_id,
    utcnow,
)
from arion.state.outcomes import evaluate_completion, step_outcome as canonical_step_outcome


def skipped_steps_of(task: Task) -> list[int]:
    """Indices of steps that were deliberately NOT executed."""
    return [s.index for s in task.steps if s.status == StepStatus.SKIPPED]


def unverifiable_steps_of(task: Task) -> list[int]:
    """Indices of steps that reported success or non-terminal status without verification."""
    return [
        s.index for s in task.steps
        if (
            s.status == StepStatus.SUCCEEDED
            and (
                getattr(s, "verification_absent", False)
                or s.verification is None
                or not s.verification.policy
                or getattr(s, "outcome", None) == StepOutcome.UNVERIFIABLE.value
            )
        )
        or s.status in (StepStatus.PENDING, StepStatus.RUNNING)
    ]


def is_episode_verified_success(episode: Episode) -> bool:
    """Re-validate an episode (including legacy stored rows) before allowing
    it to promote positive guidance, achievability beliefs, or verified strategies.
    """
    if episode.outcome == "completed":
        return episode_achievement(episode) is Achievement.ACHIEVED
    if episode.outcome != "recovered":
        return False
    v = episode.verification or {}
    optional_indices = {
        s.get("index")
        for s in (episode.plan_summary or [])
        if isinstance(s, dict) and not bool(s.get("required", True))
    }
    failed_indices = [idx for idx in (v.get("failed") or []) if idx not in optional_indices]
    if failed_indices or v.get("unverifiable") or v.get("non_terminal") or v.get("skipped_required"):
        return False
    passed = list(v.get("passed") or [])
    if not passed:
        return False
    policies = v.get("policies")
    if isinstance(policies, dict):
        for idx in passed:
            pol = policies.get(str(idx))
            if pol is None:
                pol = policies.get(idx)
            if not isinstance(pol, str) or pol not in KNOWN_VERIFICATION_POLICIES:
                return False
    if episode.plan_summary:
        has_succeeded = False
        for s in episode.plan_summary:
            st = s.get("status")
            req = bool(s.get("required", True))
            if st == "succeeded":
                if req:
                    has_succeeded = True
            elif st in ("skipped", "failed"):
                if req:
                    return False
            else:
                return False
        if not has_succeeded:
            return False
    return True


def episode_outcome_for(task: Task, events: list[AuditEvent] | None = None) -> str:
    """completed | failed | denied | recovered

    A task yields 'completed' or 'recovered' ONLY when the authoritative
    completion predicate holds (all required steps executed and verified,
    at least one step succeeded, no unverifiable steps). Skipped-only or
    unverified tasks map to 'failed' so they can never mint positive
    knowledge or achievability beliefs.
    """
    denials = [e for e in (events or []) if e.kind in ("permission.denied", "approval.denied")]
    if denials and task.status == TaskStatus.FAILED:
        return "denied"
    completed_ok, _ = is_task_completed(task)
    if not completed_ok:
        return "failed"
    resumed = [e for e in (events or []) if e.kind == "task.resumed"]
    mid_execution = any(bool(e.detail.get("mid_execution")) for e in resumed)
    if mid_execution and task.status == TaskStatus.COMPLETED:
        return "recovered"
    if task.status == TaskStatus.COMPLETED:
        return "completed"
    return "failed"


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
    raw_events = events
    events = events or []
    outcome = episode_outcome_for(task, raw_events)
    verdict = evaluate_completion(task, raw_events, registry)

    plan_summary = [
        {
            "index": s.index,
            "intent": s.intent,
            "capability": s.capability,
            "action": s.action,
            "status": s.status.value,
            "outcome": verdict.outcomes.get(
                s.index,
                canonical_step_outcome(
                    s, raw_events, registry.action_spec(s.capability, s.action) if registry is not None else None
                ).value,
            ),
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
    step_outcomes = {
        str(s.index): verdict.outcomes.get(s.index, classify_step_outcome(s, terminal_task=True).value)
        for s in task.steps
    }
    unverifiable = unverifiable_steps_of(task)
    non_terminal = [
        s.index for s in task.steps
        if s.status in (StepStatus.PENDING, StepStatus.RUNNING)
    ]
    skipped_required = [
        s.index for s in task.steps
        if s.status == StepStatus.SKIPPED and getattr(s, "required", True)
    ]
    verification = {
        "passed": [
            s.index for s in task.steps
            if classify_step_outcome(s, terminal_task=True) == StepOutcome.SUCCEEDED
        ],
        "failed": [s.index for s in task.steps if s.status == StepStatus.FAILED],
        "skipped": skipped_steps_of(task),
        "skipped_required": skipped_required,
        "non_terminal": non_terminal,
        "policies": {
            str(s.index): (s.verification.policy if s.verification else None)
            for s in task.steps
        },
        "step_outcomes": step_outcomes,
        "unverifiable": unverifiable,
    }

    failures: list[dict[str, Any]] = []
    recovered_in_doubt_steps = {
        e.step_id for e in events
        if e.kind == "step.recovered" and (e.detail or {}).get("decision") == "in_doubt"
    }
    for s in task.steps:
        if s.status == StepStatus.FAILED and s.error:
            step_out = canonical_step_outcome(
                s, events, registry.action_spec(s.capability, s.action) if registry is not None else None
            )
            if step_out == StepOutcome.IN_DOUBT and (
                f"step_{s.index}" in recovered_in_doubt_steps
                or (s.error or "").lower().startswith("in doubt: step interrupted")
            ):
                cat = "interrupted"
            else:
                cat = (
                    "in_doubt" if step_out == StepOutcome.IN_DOUBT
                    else ("verification" if step_out == StepOutcome.UNVERIFIABLE else _category_for(s, task, events))
                )
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": s.error[:500],
                "category": cat,
            })
        elif s.status == StepStatus.SKIPPED and getattr(s, "required", True):
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": (s.skipped_reason or "required step skipped")[:500],
                "category": "skipped_work",
            })
        elif s.status in (StepStatus.PENDING, StepStatus.RUNNING):
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": f"step interrupted in non-terminal status {s.status.value}",
                "category": "interrupted",
            })
        elif s.index in unverifiable:
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": "step reported success without a verification policy; outcome unconfirmed",
                "category": "unverified",
            })
    if task.error and not failures:
        failures.append({"step": None, "error": task.error[:500], "category": _category_for(None, task, events)})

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
        achievement=verdict.achievement.value,
        created_at=utcnow(),
        updated_at=utcnow(),
    )


def _category_for(step: PlanStep | None, task: Task, events: list[AuditEvent]) -> str:
    """Best-effort typed category from audit events (provider/schema/capability/execution)."""
    error_events = [e for e in events if e.kind == "error" and e.detail.get("category")]
    if error_events:
        return str(error_events[-1].detail["category"])
    if task.error and task.error.startswith("planning failed"):
        return "planning"
    return "execution"
