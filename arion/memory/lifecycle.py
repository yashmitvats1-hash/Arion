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

from arion.memory.models import Episode, EPISODE_OUTCOMES, NON_EXECUTION_FAILURE_CATEGORIES
from arion.observability.events import AuditEvent
from arion.resource_identifiers import present_resource
from arion.state.models import (
    PlanStep,
    StepOutcome,
    StepStatus,
    Task,
    TaskStatus,
    new_id,
    step_verification_named,
    task_achieved,
    utcnow,
)
from arion.state.outcomes import step_outcome

# Typed non-execution records in `Episode.failures`. They make avoided and
# unverified work auditable; they are NEVER evidence about a resource (see
# `arion.memory.promotion.NON_EXECUTION_FAILURE_CATEGORIES`).
SKIPPED_WORK_CATEGORY = "skipped_work"
UNVERIFIED_CATEGORY = "unverified"

_DENY_MARKERS = ("not permitted", "outside boundary", "no resource boundary", "approval denied",
                 "explicitly denied", "fail closed")


def skipped_steps_of(task: Task) -> list[int]:
    """Indices of steps that were deliberately NOT executed (memory guidance)."""
    return [s.index for s in task.steps if s.status == StepStatus.SKIPPED]


def unverifiable_steps_of(task: Task) -> list[int]:
    """Indices of steps that reported success with NO verification policy.

    The engine never produces these (it normalizes a policy for every step
    before execution and fails closed on an unknown one), but rows loaded from
    older storage or built by a caller can - and "executed" must never be
    silently equated with "achieved" (ADR-060 D9).
    """
    return [
        s.index for s in task.steps
        if s.status == StepStatus.SUCCEEDED
        and (s.verification is None or not s.verification.policy)
    ]


def episode_outcome_for(task: Task, events: list[AuditEvent] | None = None) -> str:
    """completed | failed | denied | recovered

    The outcome follows the CANONICAL step outcomes, never the task's status
    flag alone: a task is a success only when every required step SUCCEEDED
    and no step is IN_DOUBT.

    'recovered' requires a genuine mid-execution resume: a task.resumed event
    whose checkpoint had begun executing steps (mid_execution=True). A
    plan-only checkpoint (the normal start-of-run boundary) is NOT an
    interruption - resuming from it is a plain completed run, so successful
    tasks still yield 'completed' episodes (and prefer guidance).

    A COMPLETED task is a memory success only when the planned work actually
    happened and was verified. A task that finished with a SKIPPED step (the
    engine keeps the task terminal so the orchestrator always has a state)
    or with an unverifiable success did not achieve its plan, so it is
    recorded as 'failed' with a typed non-execution failure category. The
    precise reason is preserved in `failures` / `verification`.
    """
    denials = [e for e in (events or []) if e.kind in ("permission.denied", "approval.denied")]
    if denials and task.status == TaskStatus.FAILED:
        return "denied"
    resumed = [e for e in (events or []) if e.kind == "task.resumed"]
    mid_execution = any(bool(e.detail.get("mid_execution")) for e in resumed)
    # P2: a task with an open recovery requirement is never a success, even
    # if its status flag says COMPLETED.
    recovery_open = any(e.kind == "mutation.requires_recovery" for e in (events or []))
    achieved = (task_achieved(task) and task.status == TaskStatus.COMPLETED
                and not recovery_open)
    if mid_execution and achieved:
        return "recovered"
    if achieved:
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
    events = events or []
    outcome = episode_outcome_for(task, events)

    plan_summary = [
        {
            "index": s.index,
            "intent": s.intent,
            "capability": s.capability,
            "action": s.action,
            # The scope the step required (a registry-resolved identifier, not
            # a secret). A permission belief may only cite a denial made under
            # this exact scope.
            "scope": s.scope,
            "status": s.status.value,
            "params_keys": sorted(s.params.keys()),  # keys only - never values
            "optional": bool(getattr(s, "optional", False)),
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
    # ADR-060 D9 + Round 2.2: record the CANONICAL outcome of every step, not
    # merely which ones are believed to have succeeded. `unverifiable` names
    # the case the audit found most dangerous - a capability returned
    # successfully and nothing established that the intended outcome occurred -
    # so that "executed" can never again be silently equated with "achieved".
    # Every step is accounted for in exactly one list. A SUCCEEDED step that
    # names no verification policy is NOT "passed": nothing established its
    # outcome, so it is recorded as unverifiable (T2/T3).
    # One classification, from the canonical contract: the persisted outcome
    # when the engine wrote one, otherwise derived from the durable status and
    # the event ledger. The lifecycle label alone is NOT enough - a step the
    # engine could not verify and a step whose verification was contradicted
    # are both labelled FAILED.
    outcomes = {s.index: step_outcome(s, events) for s in task.steps}

    def _with(*kinds: StepOutcome) -> list[int]:
        return [s.index for s in task.steps if outcomes[s.index] in kinds]

    verification = {
        "passed": _with(StepOutcome.SUCCEEDED),
        "failed": _with(StepOutcome.FAILED),
        "skipped": _with(StepOutcome.SKIPPED),
        "denied": _with(StepOutcome.DENIED),
        "unverifiable": _with(StepOutcome.UNVERIFIABLE),
        "in_doubt": _with(StepOutcome.IN_DOUBT),
        # A step that never ran (pending/running/not_run) says nothing about
        # its resource.
        "not_run": _with(StepOutcome.NOT_RUN),
        "required": [s.index for s in task.steps if not getattr(s, "optional", False)],
        "optional": [s.index for s in task.steps if getattr(s, "optional", False)],
        "achieved": bool(task_achieved(task) and task.status == TaskStatus.COMPLETED),
        "outcomes": {str(i): o.value for i, o in outcomes.items()},
        "policies": {
            str(s.index): (s.verification.policy if s.verification else None)
            for s in task.steps
        },
    }

    # `failures` carries execution failures plus two TYPED non-execution
    # records so avoided and unverified work is auditable as what it is:
    #   skipped_work - the step was deliberately not performed
    #   unverified   - the step claims success with no verification policy
    # Neither is ever evidence about a resource: guidance and belief
    # derivation read only real execution failures (promotion.
    # execution_failure_for). Denied, not-run, unverifiable and in-doubt steps
    # remain facts about this attempt with no failure record.
    failures: list[dict[str, Any]] = []
    for s in task.steps:
        outcome_of_step = outcomes[s.index]
        if outcome_of_step is StepOutcome.FAILED and s.error:
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": s.error[:500],
                "category": _category_for(s, task, events),
            })
        elif outcome_of_step is StepOutcome.SKIPPED:
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": (s.skipped_reason or "step was skipped (not performed)")[:500],
                "category": SKIPPED_WORK_CATEGORY,
            })
        elif (outcome_of_step is StepOutcome.UNVERIFIABLE
              and s.status == StepStatus.SUCCEEDED):
            failures.append({
                "step": s.index,
                "capability": s.capability,
                "action": s.action,
                "error": ("outcome not verified: no verification policy "
                          "established the result"),
                "category": UNVERIFIED_CATEGORY,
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


def _category_for(step: PlanStep | None, task: Task, events: list[AuditEvent]) -> str:
    """Best-effort typed category from audit events (provider/schema/capability/execution)."""
    error_events = [e for e in events if e.kind == "error" and e.detail.get("category")]
    if error_events:
        return str(error_events[-1].detail["category"])
    if task.error and task.error.startswith("planning failed"):
        return "planning"
    return "execution"
