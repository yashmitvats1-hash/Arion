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

import hashlib
import json
from typing import Any

from arion.memory.models import Episode, EPISODE_OUTCOMES
from arion.observability.events import AuditEvent
from arion.state.outcomes import evaluate_completion, step_is_required, step_outcomes
from arion.resource_identifiers import present_resource
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, new_id, utcnow

# How many recent runs of one (capability, action, resource) are compared when
# deciding whether its observations conflict.
OBSERVATION_HISTORY_WINDOW = 5


def observation_digest(observation: Any) -> str:
    """Content-free fingerprint of one observation (16 hex chars).

    Lets the system detect that two attempts/runs returned DIFFERENT results
    without storing the content a second time. Same pattern as the existing
    resource fingerprints.
    """
    try:
        encoded = json.dumps(observation, sort_keys=True, separators=(",", ":"), default=str)
    except Exception:  # noqa: BLE001 - a digest must never break execution
        encoded = repr(observation)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:16]

_DENY_MARKERS = ("not permitted", "outside boundary", "no resource boundary", "approval denied",
                 "explicitly denied", "fail closed")


def episode_outcome_for(task: Task, events: list[AuditEvent] | None = None) -> str:
    """completed | failed | denied | recovered

    'recovered' requires a genuine mid-execution resume: a task.resumed event
    whose checkpoint had begun executing steps (mid_execution=True). A
    plan-only checkpoint (the normal start-of-run boundary) is NOT an
    interruption - resuming from it is a plain completed run, so successful
    tasks still yield 'completed' episodes (and prefer guidance).
    """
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
    # Round 2.2: store the authoritative verdict and the per-step canonical
    # outcomes next to the episode, so a reader can never mistake the
    # lifecycle label "completed" for evidence of achievement.
    verdict = evaluate_completion(task, events, registry)

    plan_summary = [
        {
            "index": s.index,
            "intent": s.intent,
            "capability": s.capability,
            "action": s.action,
            "status": s.status.value,
            "params_keys": sorted(s.params.keys()),  # keys only - never values
            # Round 2.2: optionality is part of what the plan declared.
            "required": step_is_required(s),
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
        "passed": [s.index for s in task.steps if s.status == StepStatus.SUCCEEDED],
        "failed": [s.index for s in task.steps if s.status == StepStatus.FAILED],
        "policies": {
            str(s.index): (s.verification.policy if s.verification else None)
            for s in task.steps
        },
        "unverifiable": [
            s.index
            for s in task.steps
            if s.status == StepStatus.SUCCEEDED
            and (s.verification is None or not s.verification.policy)
        ],
        "outcomes": {str(i): o.value for i, o in step_outcomes(task.steps, events, registry).items()},
        "achievement": verdict.achievement.value,
        "required_steps": verdict.required,
        # Per-attempt observation fingerprints (content-free), in attempt
        # order, so conflicting observations are detectable later.
        "observation_digests": _observation_digests(events),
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
    tags.add(f"achievement:{verdict.achievement.value}")
    for outcome_value in sorted({o.value for o in step_outcomes(task.steps, events, registry).values()}):
        tags.add(f"step_outcome:{outcome_value}")

    # Round 2.2: a task labelled COMPLETED whose required work was NOT
    # authoritatively established is not a success. The lifecycle label never
    # outranks the evidence.
    if outcome in ("completed", "recovered") and not verdict.achieved:
        outcome = "failed"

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
        achievement=verdict.achievement.value,
        step_outcomes=[f"{i}:{o.value}" for i, o in
                       sorted(step_outcomes(task.steps, events, registry).items())],
    )


def _observation_digests(events: list[AuditEvent]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for e in events or []:
        if e.kind != "capability.executed":
            continue
        digest = (e.detail or {}).get("observation_digest")
        step_id = str(getattr(e, "step_id", "") or "")
        if not isinstance(digest, str) or not digest or not step_id.startswith("step_"):
            continue
        out.setdefault(step_id[len("step_"):], []).append(digest)
    return out


def _resource_key(row: dict) -> tuple:
    return (row.get("capability"), row.get("action"), str(row.get("resource") or ""))


def mark_observation_instability(episode: Episode, prior_episodes: list | None) -> Episode:
    """Mark the episode when observations for a target CONFLICT (Round 2.2).

    Two ways to conflict:
      * within the run - one step returned different observations on
        different attempts;
      * across runs  - the target already produced several distinct
        observations in the recent window and this run produced yet another.

    A single change between two otherwise stable runs is NOT a conflict: the
    world may simply have changed. The marker only lowers confidence in
    positive knowledge about the target; it never authorizes or blocks.
    """
    verification = episode.verification if isinstance(episode.verification, dict) else {}
    digests = verification.get("observation_digests") or {}
    unstable: set[int] = set()
    for key, values in digests.items():
        try:
            index = int(key)
        except (TypeError, ValueError):
            continue
        if len(set(values)) > 1:
            unstable.add(index)

    prior_distinct: dict[tuple, set[str]] = {}
    for prior in (prior_episodes or [])[-OBSERVATION_HISTORY_WINDOW:]:
        if getattr(prior, "episode_id", None) == episode.episode_id:
            continue
        prior_digests = (getattr(prior, "verification", None) or {}).get("observation_digests") or {}
        for row in getattr(prior, "resources", None) or []:
            if not isinstance(row, dict):
                continue
            values = prior_digests.get(str(row.get("step"))) or []
            if values:
                prior_distinct.setdefault(_resource_key(row), set()).update(values)
    for row in episode.resources or []:
        if not isinstance(row, dict):
            continue
        values = digests.get(str(row.get("step"))) or []
        if not values:
            continue
        seen = prior_distinct.get(_resource_key(row)) or set()
        if len(seen) >= 2 and values[-1] not in seen:
            try:
                unstable.add(int(row.get("step")))
            except (TypeError, ValueError):
                continue

    if unstable:
        episode.verification["unstable_steps"] = sorted(unstable)
        episode.tags = sorted(set(episode.tags) | {"observation:unstable"})
    return episode


def _category_for(step: PlanStep | None, task: Task, events: list[AuditEvent]) -> str:
    """Best-effort typed category from audit events (provider/schema/capability/execution)."""
    error_events = [e for e in events if e.kind == "error" and e.detail.get("category")]
    if error_events:
        return str(error_events[-1].detail["category"])
    if task.error and task.error.startswith("planning failed"):
        return "planning"
    return "execution"
