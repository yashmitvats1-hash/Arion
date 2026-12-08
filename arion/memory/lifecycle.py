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

_DENY_MARKERS = ("not permitted", "outside boundary", "no resource boundary", "approval denied",
                 "explicitly denied", "fail closed")


def episode_outcome_for(task: Task, events: list[AuditEvent] | None = None) -> str:
    """completed | failed | denied | recovered | in_doubt

    'recovered' requires a genuine mid-execution resume: a task.resumed event
    whose checkpoint had begun executing steps (mid_execution=True). A
    plan-only checkpoint (the normal start-of-run boundary) is NOT an
    interruption - resuming from it is a plain completed run, so successful
    tasks still yield 'completed' episodes (and prefer guidance).
    """
    # An attempt whose outcome is unknown is neither a success nor a failure:
    # the episode says so instead of borrowing a label it cannot support.
    if any(s.status == StepStatus.IN_DOUBT for s in task.steps):
        return "in_doubt"
    denials = [e for e in (events or []) if e.kind in ("permission.denied", "approval.denied")]
    if denials and task.status == TaskStatus.FAILED:
        return "denied"
    resumed = [e for e in (events or []) if e.kind == "task.resumed"]
    mid_execution = any(bool(e.detail.get("mid_execution")) for e in resumed)
    if mid_execution and task.status == TaskStatus.COMPLETED:
        return "recovered"
    if task.status == TaskStatus.COMPLETED:
        return "completed"
    return "failed"


def _importance_for(outcome: str) -> float:
    return {"completed": 0.5, "recovered": 0.6, "denied": 0.65, "failed": 0.7,
            "in_doubt": 0.85}.get(outcome, 0.5)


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

    plan_summary = [
        {
            "index": s.index,
            "intent": s.intent,
            "capability": s.capability,
            "action": s.action,
            "status": s.status.value,
            "required": getattr(s, "required", True) is not False,
            "params_keys": sorted(s.params.keys()),  # keys only - never values
        }
        for s in task.steps
    ]
    actions = [
        {"index": s.index, "capability": s.capability, "action": s.action,
         "status": s.status.value, "attempts": s.attempts}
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
    denied_steps = {
        index for index in (_step_index_from_event(e) for e in events)
        if index is not None
    }
    def _unverifiable(s: PlanStep) -> bool:
        return s.status == StepStatus.SUCCEEDED and (
            s.verification is None or not s.verification.policy
            or getattr(s, "conflicted", False) is True
        )

    verification = {
        # `passed` lists only steps whose success is not contradicted; a
        # SUCCEEDED step with no declared evidence or with conflicting
        # observations is filed under `unverifiable` alone.
        "passed": [
            s.index for s in task.steps
            if s.status == StepStatus.SUCCEEDED and not _unverifiable(s)
        ],
        "failed": [s.index for s in task.steps if s.status == StepStatus.FAILED],
        # Round 2.2: every outcome a step can reach is classified, so an
        # episode never leaves work in an unnamed bucket.
        "skipped": [s.index for s in task.steps if s.status == StepStatus.SKIPPED],
        "in_doubt": [s.index for s in task.steps if s.status == StepStatus.IN_DOUBT],
        "not_run": [
            s.index for s in task.steps
            if s.status in (StepStatus.NOT_RUN, StepStatus.PENDING, StepStatus.RUNNING)
        ],
        "denied": sorted(i for i in denied_steps if i in {s.index for s in task.steps}),
        "required": {
            str(s.index): getattr(s, "required", True) is not False for s in task.steps
        },
        "policies": {
            str(s.index): (s.verification.policy if s.verification else None)
            for s in task.steps
        },
        "unverifiable": [s.index for s in task.steps if _unverifiable(s)],
        "conflicted": [
            s.index for s in task.steps if getattr(s, "conflicted", False) is True
        ],
        # Steps whose mutation was confirmed by an INDEPENDENT read-back
        # observer (not the executor's own report).
        "readback": {
            str(s.index): True
            for s in task.steps
            if any(
                isinstance(g, dict) and g.get("kind") == "verification_readback"
                and g.get("ok") is True
                for g in (s.guidance or [])
            )
        },
    }

    failures: list[dict[str, Any]] = []
    for s in task.steps:
        if s.status == StepStatus.FAILED and s.error:
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": s.error[:500],
                "category": _category_for(s, task, events),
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
        created_at=utcnow(),
        updated_at=utcnow(),
    )


def _step_index_from_event(event: AuditEvent) -> int | None:
    step_id = getattr(event, "step_id", None)
    if isinstance(step_id, str) and step_id.startswith("step_"):
        try:
            return int(step_id[5:])
        except ValueError:
            return None
    return None


def _category_for(step: PlanStep | None, task: Task, events: list[AuditEvent]) -> str:
    """Best-effort typed category from audit events (provider/schema/capability/execution)."""
    if any(s.status == StepStatus.IN_DOUBT for s in task.steps):
        return "in_doubt"
    error_events = [e for e in events if e.kind == "error" and e.detail.get("category")]
    if error_events:
        return str(error_events[-1].detail["category"])
    if task.error and task.error.startswith("planning failed"):
        return "planning"
    if task.error and task.error.startswith("required work did not succeed"):
        # Nothing failed in execution - required work was simply never done.
        return "unexecuted_required_work"
    return "execution"
