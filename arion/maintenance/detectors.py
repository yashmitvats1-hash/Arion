"""Fault detection: deterministic rules over health indicators (ADR-TBD (Agent 8) D3).

A detector is a pure, deterministic function of (indicator snapshot, read-only
state).  There is no model in the detection path (ADR-008), no learned
threshold, and no sampling: the same state always produces the same signals.

Every signal is a :class:`FaultSignal` carrying a stable ``signature`` (what
kind of condition this is) and a ``subject`` (which durable row it is about),
so repeated observations deduplicate into one durable incident.

Detectors never repair, never authorize and never mutate.  A detector that
raises is itself reported as a self-fault (``maintenance.detector_failed``)
which the supervisor is structurally forbidden to repair automatically.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from arion.maintenance.indicators import (
    CONFIGURATION_BLOCKERS,
    ProbeContext,
    age_seconds,
)
from arion.maintenance.models import (
    FaultSignal,
    HealthLevel,
    IndicatorSnapshot,
    Severity,
    SignalKind,
    bound_list,
    bound_text,
)
from arion.resource_identifiers import present_resource
from arion.state.locks import GOAL_RUN_RESOURCE_KIND, canonical_resource
from arion.state.models import TASK_TERMINAL_STATUSES, TaskStatus
from arion.state.scheduler_work import SchedulerWorkStatus

#: Per-detector cap on emitted subjects (bounded work per pass).
MAX_SUBJECTS_PER_DETECTOR = 25


@dataclass
class DetectionContext:
    """Read-only inputs a detector may consult."""

    probe: ProbeContext
    snapshot: IndicatorSnapshot

    @property
    def now(self) -> str:
        return self.probe.now

    @property
    def storage(self) -> Any:
        return self.probe.storage

    @property
    def thresholds(self) -> Any:
        return self.probe.thresholds

    def value(self, name: str, default: Any = None) -> Any:
        return self.snapshot.value(name, default)

    def level(self, name: str) -> HealthLevel:
        return self.snapshot.level(name)

    def int_value(self, name: str) -> int:
        value = self.snapshot.value(name)
        return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


@dataclass(frozen=True)
class Detector:
    """One named detection rule."""

    detector_id: str
    signature: str
    title: str
    indicators: tuple[str, ...]
    evaluate: Callable[[DetectionContext], list[FaultSignal]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "detector_id": self.detector_id,
            "signature": self.signature,
            "title": self.title,
            "indicators": list(self.indicators),
        }


def _signal(
    ctx: DetectionContext,
    detector: Detector,
    *,
    kind: SignalKind,
    severity: Severity,
    summary: str,
    subject_kind: str = "",
    subject_id: str = "",
    detail: dict[str, Any] | None = None,
) -> FaultSignal:
    return FaultSignal(
        detector_id=detector.detector_id,
        signature=detector.signature,
        kind=kind,
        severity=severity,
        summary=bound_text(summary, 500),
        subject_kind=subject_kind,
        subject_id=bound_text(subject_id, 200),
        indicators=detector.indicators,
        detail=detail or {},
        observed_at=ctx.now,
    )


def _resource_metadata(kind: str | None, resource: str | None) -> dict[str, Any]:
    presentation = present_resource(kind, resource)
    return {
        "resource_kind": kind,
        "resource": presentation.display,
        "resource_fingerprint": presentation.fingerprint,
        "resource_redacted": presentation.redacted,
    }


# --------------------------------------------------------------------------- #
# runtime
# --------------------------------------------------------------------------- #


def _detect_runtime_unhealthy(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    out: list[FaultSignal] = []
    state = ctx.value("runtime.lifecycle_state")
    unhealthy = ctx.int_value("runtime.unhealthy_components")
    if state == "failed":
        out.append(_signal(ctx, d, kind=SignalKind.FAULT, severity=Severity.CRITICAL,
                           summary="runtime lifecycle is FAILED",
                           subject_kind="runtime", subject_id="lifecycle",
                           detail={"lifecycle_state": state}))
    if unhealthy > 0:
        out.append(_signal(ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
                           summary=f"{unhealthy} owned runtime component(s) unhealthy",
                           subject_kind="runtime", subject_id="components",
                           detail={"unhealthy_components": unhealthy}))
    return out


def _detect_runtime_degraded(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    degraded = ctx.int_value("runtime.degraded_components")
    if degraded <= 0:
        return []
    return [_signal(ctx, d, kind=SignalKind.ATTENTION, severity=Severity.LOW,
                    summary=f"{degraded} owned runtime component(s) degraded",
                    subject_kind="runtime", subject_id="components",
                    detail={"degraded_components": degraded})]


# --------------------------------------------------------------------------- #
# scheduler registry
# --------------------------------------------------------------------------- #


def _detect_expired_work_lease(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    if not hasattr(storage, "list_work"):
        return []
    grace = ctx.thresholds.stale_lease_grace_seconds
    out: list[FaultSignal] = []
    rows = [r for r in storage.list_work(status=SchedulerWorkStatus.RUNNING)
            if r.lease_expires_at is not None and r.lease_expires_at <= ctx.now]
    for row in rows[:MAX_SUBJECTS_PER_DETECTOR]:
        age = age_seconds(row.lease_expires_at, ctx.now) or 0.0
        severity = Severity.HIGH if age >= grace else Severity.MEDIUM
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=severity,
            summary=f"scheduler work {row.work_id} holds an expired worker lease",
            subject_kind="work", subject_id=row.work_id,
            detail={
                "work_id": row.work_id, "task_id": row.task_id,
                "goal_id": row.goal_id, "step_index": row.step_index,
                "scheduler_id": row.scheduler_id, "worker_id": row.worker_id,
                "lease_expires_at": row.lease_expires_at,
                "expired_for_seconds": round(age, 3),
            }))
    return out


def _detect_dead_scheduler_queue(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    if not (hasattr(storage, "list_work") and hasattr(storage, "scheduler_registration_live")):
        return []
    grouped: dict[str, list[Any]] = {}
    for row in storage.list_work(status=SchedulerWorkStatus.QUEUED):
        grouped.setdefault(row.scheduler_id, []).append(row)
    out: list[FaultSignal] = []
    for scheduler_id in sorted(grouped)[:MAX_SUBJECTS_PER_DETECTOR]:
        if storage.scheduler_registration_live(scheduler_id, now=ctx.now):
            continue
        rows = grouped[scheduler_id]
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
            summary=f"{len(rows)} queued work row(s) belong to scheduler "
                    f"{scheduler_id} with no live registration",
            subject_kind="scheduler", subject_id=scheduler_id,
            detail={
                "scheduler_id": scheduler_id,
                "queued_count": len(rows),
                "work_ids": bound_list([r.work_id for r in rows], 20),
            }))
    return out


def _detect_queue_starvation(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    age = ctx.value("scheduler.queued_oldest_age_seconds")
    if not isinstance(age, (int, float)) or age < ctx.thresholds.queue_warn_seconds:
        return []
    severity = (Severity.HIGH if age >= ctx.thresholds.queue_critical_seconds
                else Severity.MEDIUM)
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=severity,
        summary=f"oldest queued work has waited {age:.0f}s without being claimed",
        subject_kind="scheduler_queue", subject_id="global",
        detail={"queued_count": ctx.int_value("scheduler.queued_count"),
                "oldest_age_seconds": round(float(age), 3),
                "active_schedulers": ctx.int_value("scheduler.active_schedulers")})]


def _detect_failure_burst(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    recent = ctx.int_value("scheduler.recent_failure_count")
    ratio = ctx.value("scheduler.failure_ratio")
    out: list[FaultSignal] = []
    if recent >= ctx.thresholds.failure_burst_count:
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
            summary=f"{recent} scheduler work failures in the recent telemetry window",
            subject_kind="scheduler", subject_id="global",
            detail={"recent_failure_count": recent}))
    if isinstance(ratio, (int, float)) and ratio >= ctx.thresholds.failure_ratio_warn:
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
            summary=f"scheduler terminal failure ratio {ratio:.2f} exceeds the threshold",
            subject_kind="scheduler", subject_id="global",
            detail={"failure_ratio": ratio}))
    return out


def _detect_orphan_work(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    if not hasattr(storage, "list_work"):
        return []
    task_ids = {t.id for t in storage.list_tasks()}
    out: list[FaultSignal] = []
    for row in storage.list_work()[:MAX_SUBJECTS_PER_DETECTOR * 4]:
        if row.task_id in task_ids:
            continue
        if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
            break
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
            summary=f"scheduler work {row.work_id} references missing task {row.task_id}",
            subject_kind="work", subject_id=row.work_id,
            detail={"work_id": row.work_id, "task_id": row.task_id,
                    "status": row.status.value}))
    return out


def _detect_terminal_task_live_work(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    if not hasattr(storage, "list_work"):
        return []
    tasks = {t.id: t for t in storage.list_tasks()}
    out: list[FaultSignal] = []
    for row in storage.list_work():
        if row.status not in (SchedulerWorkStatus.QUEUED, SchedulerWorkStatus.RUNNING):
            continue
        task = tasks.get(row.task_id)
        if task is None or task.status not in TASK_TERMINAL_STATUSES:
            continue
        if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
            break
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
            summary=f"non-terminal work {row.work_id} ({row.status.value}) for "
                    f"terminal task {row.task_id} ({task.status.value})",
            subject_kind="work", subject_id=row.work_id,
            detail={"work_id": row.work_id, "task_id": row.task_id,
                    "work_status": row.status.value, "task_status": task.status.value}))
    return out


def _detect_stale_registration(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    stale = ctx.int_value("scheduler.stale_schedulers")
    if stale <= 0 or ctx.int_value("scheduler.dead_scheduler_queued") > 0:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.INFORMATIONAL, severity=Severity.INFO,
        summary=f"{stale} scheduler registration(s) have an elapsed lease and no queued work",
        subject_kind="scheduler_registry", subject_id="global",
        detail={"stale_schedulers": stale})]


# --------------------------------------------------------------------------- #
# locks
# --------------------------------------------------------------------------- #


def _detect_expired_locks(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    lister = getattr(storage, "list", None)
    if not callable(lister):
        return []
    grace = ctx.thresholds.stale_lease_grace_seconds
    out: list[FaultSignal] = []
    for lock in lister()[:MAX_SUBJECTS_PER_DETECTOR * 4]:
        if lock.expires_at > ctx.now:
            continue
        if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
            break
        age = age_seconds(lock.expires_at, ctx.now) or 0.0
        detail = {
            "lock_id": lock.lock_id, "owner_id": lock.owner_id,
            "capability": lock.capability, "action": lock.action,
            "acquired_at": lock.acquired_at, "expires_at": lock.expires_at,
            "expired_for_seconds": round(age, 3),
        }
        detail.update(_resource_metadata(lock.resource_kind, lock.resource))
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT,
            severity=Severity.HIGH if age >= grace else Severity.MEDIUM,
            summary=f"mutation lock {lock.lock_id} is past its lease "
                    f"({age:.0f}s) and wedges its resource",
            subject_kind="lock", subject_id=lock.lock_id, detail=detail))
    return out


def _detect_overdue_waiters(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    if not hasattr(storage, "list_waiters"):
        return []
    out: list[FaultSignal] = []
    for waiter in storage.list_waiters(status="queued")[:MAX_SUBJECTS_PER_DETECTOR * 4]:
        if waiter.deadline > ctx.now:
            continue
        if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
            break
        age = age_seconds(waiter.deadline, ctx.now) or 0.0
        detail = {
            "waiter_id": waiter.waiter_id, "task_id": waiter.task_id,
            "goal_id": waiter.goal_id, "step_index": waiter.step_index,
            "seq": waiter.seq, "deadline": waiter.deadline,
            "overdue_for_seconds": round(age, 3),
        }
        detail.update(_resource_metadata(waiter.resource_kind, waiter.resource))
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
            summary=f"lock waiter {waiter.waiter_id} is past its deadline "
                    f"({age:.0f}s) and still queued",
            subject_kind="waiter", subject_id=waiter.waiter_id, detail=detail))
    return out


def _detect_expired_goal_run_lease(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    lister = getattr(storage, "list", None)
    if not callable(lister):
        return []
    out: list[FaultSignal] = []
    for lock in lister(resource_kind=GOAL_RUN_RESOURCE_KIND)[:MAX_SUBJECTS_PER_DETECTOR]:
        if lock.expires_at > ctx.now:
            continue
        age = age_seconds(lock.expires_at, ctx.now) or 0.0
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
            summary=f"per-goal run lease for goal {lock.resource} is past its lease",
            subject_kind="goal_run_lease", subject_id=lock.lock_id,
            detail={"lock_id": lock.lock_id, "goal_id": lock.resource,
                    "owner_id": lock.owner_id, "expires_at": lock.expires_at,
                    "expired_for_seconds": round(age, 3)}))
    return out


# --------------------------------------------------------------------------- #
# approvals / recovery / goals / tasks
# --------------------------------------------------------------------------- #


def _detect_stale_approvals(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    engine = ctx.probe.engine
    if not hasattr(storage, "list_requests"):
        return []
    ttl = getattr(engine, "approval_ttl_seconds", None) if engine is not None else None
    if ttl is None:
        return []
    out: list[FaultSignal] = []
    for request in storage.list_requests(status="pending")[:MAX_SUBJECTS_PER_DETECTOR * 4]:
        age = age_seconds(request.created_at, ctx.now)
        if age is None or age <= float(ttl):
            continue
        if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
            break
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.LOW,
            summary=f"approval {request.approval_id} has been pending "
                    f"{age:.0f}s, beyond the configured TTL",
            subject_kind="approval", subject_id=request.approval_id,
            detail={"approval_id": request.approval_id, "task_id": request.task_id,
                    "step_index": request.step_index, "created_at": request.created_at,
                    "age_seconds": round(age, 3), "ttl_seconds": float(ttl)}))
    return out


def _detect_approval_policy_missing(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    engine = ctx.probe.engine
    if not hasattr(storage, "list_requests"):
        return []
    ttl = getattr(engine, "approval_ttl_seconds", None) if engine is not None else None
    if ttl is not None:
        return []
    age = ctx.value("approvals.pending_oldest_age_seconds")
    if not isinstance(age, (int, float)) or age < ctx.thresholds.approval_pending_warn_seconds:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=Severity.LOW,
        summary=f"an approval has been pending {age:.0f}s and no expiry TTL is configured",
        subject_kind="approval_policy", subject_id="global",
        detail={"pending_count": ctx.int_value("approvals.pending_count"),
                "oldest_age_seconds": round(float(age), 3)})]


def _detect_orphan_awaiting(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    if not hasattr(storage, "list_requests"):
        return []
    pending_steps = {(r.task_id, r.step_index)
                     for r in storage.list_requests(status="pending")}
    out: list[FaultSignal] = []
    for task in storage.list_tasks(status=TaskStatus.AWAITING_APPROVAL.value):
        step = task.active_step
        index = step.index if step is not None else task.current_step
        if (task.id, index) in pending_steps:
            continue
        if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
            break
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
            summary=f"task {task.id} is AWAITING_APPROVAL with no PENDING request "
                    f"for step {index}",
            subject_kind="task", subject_id=task.id,
            detail={"task_id": task.id, "goal_id": task.goal_id,
                    "step_index": index, "revision": task.revision}))
    return out


def _detect_unacknowledged_recovery(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    if not hasattr(storage, "list_recoveries"):
        return []
    out: list[FaultSignal] = []
    for record in storage.list_recoveries(status="required")[:MAX_SUBJECTS_PER_DETECTOR]:
        age = age_seconds(record.created_at, ctx.now) or 0.0
        detail = {
            "recovery_id": record.recovery_id, "task_id": record.task_id,
            "goal_id": record.goal_id, "step_index": record.step_index,
            "capability": record.capability, "action": record.action,
            "reason": bound_text(record.reason, 200),
            "age_seconds": round(age, 3),
        }
        detail.update(_resource_metadata(None, record.resource))
        out.append(_signal(
            ctx, d, kind=SignalKind.ATTENTION, severity=Severity.MEDIUM,
            summary=f"mutation recovery {record.recovery_id} awaits an explicit "
                    f"human acknowledgement",
            subject_kind="recovery", subject_id=record.recovery_id, detail=detail))
    return out


def _detect_blocked_goals(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    out: list[FaultSignal] = []
    for goal in ctx.storage.list_goals():
        for blocker in goal.blockers or []:
            key = blocker.get("key") or blocker.get("type") or ""
            if key not in CONFIGURATION_BLOCKERS:
                continue
            if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
                return out
            if key == "missing_capability":
                out.append(_signal(
                    ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
                    summary=f"goal {goal.id} is blocked on capabilities that are "
                            f"not registered",
                    subject_kind="goal", subject_id=goal.id,
                    detail={"goal_id": goal.id,
                            "capabilities": bound_list(blocker.get("capabilities", []), 20),
                            "blocker": bound_text(blocker.get("detail", ""), 200)}))
            else:
                out.append(_signal(
                    ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
                    summary=f"goal {goal.id} is blocked because the planner cannot "
                            f"declare its required capabilities",
                    subject_kind="goal", subject_id=goal.id,
                    detail={"goal_id": goal.id,
                            "blocker": bound_text(blocker.get("detail", ""), 200)}))
    return out


def _detect_stale_lock_blocker(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    lister = getattr(storage, "list", None)
    if not callable(lister):
        return []
    live_keys: set[tuple[str, str]] = set()
    for lock in lister():
        if lock.expires_at > ctx.now:
            live_keys.add((lock.resource_kind,
                           canonical_resource(lock.resource_kind, lock.resource)))
    out: list[FaultSignal] = []
    for goal in storage.list_goals():
        for blocker in goal.blockers or []:
            key = blocker.get("key") or blocker.get("type") or ""
            if key != "lock_contention":
                continue
            kind = blocker.get("resource_kind")
            resource = blocker.get("resource")
            if not isinstance(kind, str) or not isinstance(resource, str):
                continue
            if (kind, canonical_resource(kind, resource)) in live_keys:
                continue  # still contended: the blocker is accurate, not stale
            if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
                return out
            detail = {"goal_id": goal.id}
            detail.update(_resource_metadata(kind, resource))
            out.append(_signal(
                ctx, d, kind=SignalKind.ATTENTION, severity=Severity.LOW,
                summary=f"goal {goal.id} carries a lock_contention blocker for a "
                        f"resource that is no longer locked; the next owned run clears it",
                subject_kind="goal", subject_id=goal.id, detail=detail))
    return out


def _detect_stuck_tasks(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    now = ctx.now
    threshold = ctx.thresholds.stuck_task_seconds
    live_work_tasks = {
        row.task_id for row in storage.list_work(status=SchedulerWorkStatus.RUNNING)
        if row.lease_expires_at is not None and row.lease_expires_at > now
    } if hasattr(storage, "list_work") else set()
    live_goal_leases = {
        lock.resource for lock in storage.list(resource_kind=GOAL_RUN_RESOURCE_KIND)
        if lock.expires_at > now
    } if callable(getattr(storage, "list", None)) else set()
    out: list[FaultSignal] = []
    for task in storage.list_tasks(status=TaskStatus.RUNNING.value):
        if task.id in live_work_tasks or task.goal_id in live_goal_leases:
            continue
        age = age_seconds(task.updated_at, now)
        if age is None or age < threshold:
            continue
        if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
            break
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
            summary=f"task {task.id} is RUNNING with no live worker or goal lease "
                    f"for {age:.0f}s",
            subject_kind="task", subject_id=task.id,
            detail={"task_id": task.id, "goal_id": task.goal_id,
                    "updated_at": task.updated_at, "age_seconds": round(age, 3),
                    "revision": task.revision}))
    return out


def _detect_revision_zero(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    out: list[FaultSignal] = []
    for task in ctx.storage.list_tasks():
        if int(getattr(task, "revision", 1)) != 0:
            continue
        if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
            break
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
            summary=f"task {task.id} has revision 0; the ADR-040 CAS token is missing",
            subject_kind="task", subject_id=task.id,
            detail={"task_id": task.id, "status": task.status.value,
                    "revision": task.revision}))
    return out


# --------------------------------------------------------------------------- #
# events / model provider
# --------------------------------------------------------------------------- #


def _detect_sink_failure(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    count = ctx.int_value("events.sink_failures")
    if count <= 0:
        return []
    events = ctx.probe.events
    sinks = sorted({f.sink for f in tuple(getattr(events, "last_failures", ()))})
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=Severity.LOW,
        summary=f"{count} best-effort audit sink delivery failure(s) on the last emit",
        subject_kind="event_sink", subject_id=",".join(bound_list(sinks, 5)) or "unknown",
        detail={"sink_failures": count, "sinks": bound_list(sinks, 10)})]


def _detect_provider_error(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    count = ctx.int_value("events.provider_error_count")
    if count <= 0:
        return []
    categories = ctx.value("events.provider_error_categories") or []
    severity = Severity.MEDIUM
    if "provider_auth" in categories or "provider_config" in categories:
        severity = Severity.HIGH
    model = ctx.probe.model_config
    provider = getattr(model, "provider", None) if model is not None else None
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=severity,
        summary=f"{count} recent model-provider error(s): {', '.join(map(str, categories))}",
        subject_kind="model_provider", subject_id=str(provider or "configured"),
        detail={"provider_error_count": count,
                "categories": bound_list(categories, 10),
                "provider": provider})]


# --------------------------------------------------------------------------- #
# notifications
# --------------------------------------------------------------------------- #


def _detect_stale_delivery_claim(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    if not hasattr(storage, "list_webhook_deliveries"):
        return []
    out: list[FaultSignal] = []
    for row in storage.list_webhook_deliveries(status=None, limit=500):
        if row.status.value != "delivering":
            continue
        if row.lease_expires_at is None or row.lease_expires_at > ctx.now:
            continue
        if len(out) >= MAX_SUBJECTS_PER_DETECTOR:
            break
        age = age_seconds(row.lease_expires_at, ctx.now) or 0.0
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
            summary=f"webhook delivery {row.delivery_id} is claimed under an "
                    f"expired lease ({age:.0f}s)",
            subject_kind="delivery", subject_id=row.delivery_id,
            detail={"delivery_id": row.delivery_id,
                    "subscription_id": row.subscription_id,
                    "lease_expires_at": row.lease_expires_at,
                    "expired_for_seconds": round(age, 3)}))
    return out


def _detect_dead_letters(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    storage = ctx.storage
    if not hasattr(storage, "list_webhook_deliveries"):
        return []
    threshold = ctx.thresholds.dead_letter_warn_count
    rows = [r for r in storage.list_webhook_deliveries(status=None, limit=500)
            if r.status.value == "dead_letter"]
    if not rows:
        return []
    severity = Severity.MEDIUM if len(rows) >= threshold else Severity.LOW
    out: list[FaultSignal] = []
    for row in rows[:MAX_SUBJECTS_PER_DETECTOR]:
        eligible = row.retry_eligible_until is not None and row.retry_eligible_until >= ctx.now
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=severity,
            summary=f"webhook delivery {row.delivery_id} exhausted its retry budget",
            subject_kind="delivery", subject_id=row.delivery_id,
            detail={"delivery_id": row.delivery_id,
                    "subscription_id": row.subscription_id,
                    "attempts": row.attempts,
                    "retry_eligible": eligible,
                    "retry_eligible_until": row.retry_eligible_until,
                    "last_error": bound_text(row.last_error or "", 200),
                    "dead_letter_total": len(rows)}))
    return out


def _detect_delivery_backlog(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    age = ctx.value("notifications.pending_oldest_age_seconds")
    if not isinstance(age, (int, float)) or age < ctx.thresholds.delivery_backlog_warn_seconds:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
        summary=f"oldest pending webhook delivery has waited {age:.0f}s",
        subject_kind="notifications", subject_id="backlog",
        detail={"pending_count": ctx.int_value("notifications.pending_count"),
                "oldest_age_seconds": round(float(age), 3)})]


def _detect_worker_down(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    running = ctx.value("notifications.worker_running")
    if running is not False:
        return []
    worker = ctx.probe.webhook_worker
    worker_id = str(getattr(worker, "worker_id", "unknown"))
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
        summary="the webhook delivery worker is enabled but its thread is not running",
        subject_kind="notifications_worker", subject_id=worker_id,
        detail={"worker_id": worker_id})]


# --------------------------------------------------------------------------- #
# storage
# --------------------------------------------------------------------------- #


def _detect_storage_integrity(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    result = ctx.value("storage.integrity")
    if result is None or str(result).strip().lower() == "ok":
        return []
    level = ctx.level("storage.integrity")
    if level is HealthLevel.UNKNOWN:
        return [_signal(
            ctx, d, kind=SignalKind.ATTENTION, severity=Severity.MEDIUM,
            summary="the storage integrity check could not be completed",
            subject_kind="storage", subject_id="integrity",
            detail={"integrity": bound_text(result, 200)})]
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=Severity.CRITICAL,
        summary="SQLite integrity check did not report ok",
        subject_kind="storage", subject_id="integrity",
        detail={"integrity": bound_text(result, 200)})]


def _detect_wal_bloat(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    wal = ctx.value("storage.wal_bytes")
    if not isinstance(wal, (int, float)) or wal < ctx.thresholds.wal_warn_bytes:
        return []
    severity = (Severity.MEDIUM if wal >= ctx.thresholds.wal_critical_bytes
                else Severity.LOW)
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=severity,
        summary=f"the SQLite write-ahead log has grown to {int(wal)} bytes",
        subject_kind="storage", subject_id="wal",
        detail={"wal_bytes": int(wal),
                "warn_bytes": int(ctx.thresholds.wal_warn_bytes),
                "critical_bytes": int(ctx.thresholds.wal_critical_bytes)})]


def _detect_db_growth(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    size = ctx.value("storage.db_bytes")
    if not isinstance(size, (int, float)) or size < ctx.thresholds.db_warn_bytes:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.ATTENTION, severity=Severity.LOW,
        summary=f"the state database has grown to {int(size)} bytes",
        subject_kind="storage", subject_id="db",
        detail={"db_bytes": int(size)})]


# --------------------------------------------------------------------------- #
# memory / cognition / configuration
# --------------------------------------------------------------------------- #


def _detect_learning_backlog(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    backlog = ctx.value("memory.learning_backlog")
    if not isinstance(backlog, int) or backlog < ctx.thresholds.learning_backlog_warn_count:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=Severity.LOW,
        summary=f"{backlog} terminal task(s) have no recorded episode",
        subject_kind="memory", subject_id="learning_backlog",
        detail={"backlog": backlog})]


def _detect_stale_facts(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    stale = ctx.value("cognition.stale_facts")
    if not isinstance(stale, int) or stale < ctx.thresholds.stale_facts_warn_count:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.ATTENTION, severity=Severity.LOW,
        summary=f"{stale} environment fact(s) have not been re-observed",
        subject_kind="cognition", subject_id="stale_facts",
        detail={"stale_facts": stale})]


def _detect_scheduler_infeasible(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    feasible = ctx.value("config.scheduler_feasible")
    if feasible is not False:
        return []
    indicator = ctx.snapshot.get("config.scheduler_feasible")
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
        summary="the durable scheduler reservation configuration is infeasible",
        subject_kind="scheduler_config", subject_id="reservations",
        detail={"detail": indicator.detail if indicator else ""})]


def _detect_planner_contract(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    ok = ctx.value("config.planner_contract_ok")
    if ok is not False:
        return []
    planner = ctx.probe.planner or getattr(ctx.probe.engine, "planner", None)
    indicator = ctx.snapshot.get("config.planner_contract_ok")
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
        summary="the planner does not satisfy the required_capabilities contract",
        subject_kind="planner", subject_id=type(planner).__name__ if planner else "unknown",
        detail={"detail": indicator.detail if indicator else ""})]


def _detect_policy_denied_scopes(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    scopes = ctx.value("config.policy_denied_scopes")
    if not isinstance(scopes, list) or not scopes:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.INFORMATIONAL, severity=Severity.INFO,
        summary=f"{len(scopes)} registered scope(s) are denied by the current policy "
                f"(fail-closed by design)",
        subject_kind="policy", subject_id="denied_scopes",
        detail={"scopes": bound_list(scopes, 20)})]


# --------------------------------------------------------------------------- #
# maintenance self-observation
# --------------------------------------------------------------------------- #


def _detect_probe_failures(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    out: list[FaultSignal] = []
    for error in ctx.snapshot.probe_errors:
        out.append(_signal(
            ctx, d, kind=SignalKind.FAULT, severity=Severity.MEDIUM,
            summary=f"health probe {error.probe} failed: {error.error_type}",
            subject_kind="maintenance_probe", subject_id=error.probe,
            detail={"probe": error.probe, "error_type": error.error_type,
                    "detail": bound_text(error.detail, 200)}))
    return out


def _detect_inflight_repairs(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    count = ctx.int_value("maintenance.inflight_repairs")
    if count <= 0:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.FAULT, severity=Severity.HIGH,
        summary=f"{count} repair(s) have an unknown outcome and need reconciliation",
        subject_kind="maintenance", subject_id="inflight_repairs",
        detail={"inflight_repairs": count})]


def _detect_breaker_open(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    count = ctx.int_value("maintenance.breakers_open")
    if count <= 0:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.ATTENTION, severity=Severity.MEDIUM,
        summary=f"{count} maintenance circuit breaker(s) are open",
        subject_kind="maintenance", subject_id="breakers",
        detail={"breakers_open": count})]


def _detect_pending_authorizations(ctx: DetectionContext, d: Detector) -> list[FaultSignal]:
    count = ctx.int_value("maintenance.pending_authorizations")
    if count <= 0:
        return []
    return [_signal(
        ctx, d, kind=SignalKind.ATTENTION, severity=Severity.LOW,
        summary=f"{count} human repair authorization(s) await a decision",
        subject_kind="maintenance", subject_id="authorizations",
        detail={"pending_authorizations": count})]


# --------------------------------------------------------------------------- #
# catalog
# --------------------------------------------------------------------------- #


_DETECTOR_BY_ID: dict[str, Detector] = {}


def _build_catalog() -> tuple[Detector, ...]:
    specs: list[tuple[str, str, str, tuple[str, ...],
                       Callable[[DetectionContext, Detector], list[FaultSignal]]]] = [
        ("D-RUNTIME-001", "runtime.component_unhealthy",
         "runtime lifecycle or owned component unhealthy",
         ("runtime.lifecycle_state", "runtime.unhealthy_components"),
         _detect_runtime_unhealthy),
        ("D-RUNTIME-002", "runtime.component_degraded",
         "owned runtime component degraded",
         ("runtime.degraded_components",), _detect_runtime_degraded),
        ("D-SCHED-001", "scheduler.expired_work_lease",
         "RUNNING scheduler work with an expired worker lease",
         ("scheduler.expired_work_leases",), _detect_expired_work_lease),
        ("D-SCHED-002", "scheduler.dead_scheduler_queue",
         "queued work owned by a scheduler with no live registration",
         ("scheduler.dead_scheduler_queued",), _detect_dead_scheduler_queue),
        ("D-SCHED-003", "scheduler.queue_starvation",
         "queued work is not being claimed",
         ("scheduler.queued_oldest_age_seconds", "scheduler.queued_count"),
         _detect_queue_starvation),
        ("D-SCHED-004", "scheduler.failure_burst",
         "scheduler failure burst or elevated failure ratio",
         ("scheduler.recent_failure_count", "scheduler.failure_ratio"),
         _detect_failure_burst),
        ("D-SCHED-005", "scheduler.orphan_work_row",
         "scheduler work references a task that does not exist",
         ("scheduler.orphan_work_rows",), _detect_orphan_work),
        ("D-SCHED-006", "scheduler.terminal_task_live_work",
         "non-terminal work for a terminal task",
         ("scheduler.terminal_task_live_work",), _detect_terminal_task_live_work),
        ("D-SCHED-007", "scheduler.stale_registration",
         "elapsed scheduler registration with no queued work",
         ("scheduler.stale_schedulers",), _detect_stale_registration),
        ("D-LOCK-001", "lock.expired_lease",
         "mutation lock past its lease", ("locks.expired_count",),
         _detect_expired_locks),
        ("D-LOCK-002", "lock.waiter_overdue",
         "queued lock waiter past its deadline", ("locks.waiters_overdue",),
         _detect_overdue_waiters),
        ("D-LOCK-003", "goal_run.expired_lease",
         "per-goal run lease past its lease", ("locks.internal_expired_count",),
         _detect_expired_goal_run_lease),
        ("D-APPR-001", "approval.stale_pending",
         "pending approval older than the configured TTL",
         ("approvals.expired_unswept_count",), _detect_stale_approvals),
        ("D-APPR-002", "approval.orphan_awaiting_task",
         "awaiting-approval task with no pending request",
         ("approvals.orphan_awaiting_tasks",), _detect_orphan_awaiting),
        ("D-APPR-003", "approval.expiry_policy_missing",
         "long-pending approval with no expiry policy configured",
         ("approvals.pending_oldest_age_seconds", "approvals.ttl_configured"),
         _detect_approval_policy_missing),
        ("D-REC-001", "recovery.unacknowledged",
         "mutation recovery awaiting human acknowledgement",
         ("recovery.required_count",), _detect_unacknowledged_recovery),
        ("D-GOAL-001", "goal.blocked_missing_capability",
         "goal blocked on unregistered capabilities",
         ("goals.blocked_configuration",), _detect_blocked_goals),
        ("D-GOAL-002", "goal.planner_contract_blocked",
         "goal blocked because the planner cannot declare requirements",
         ("goals.blocked_configuration",), _detect_blocked_goals),
        ("D-GOAL-003", "goal.stale_lock_blocker",
         "lock-contention blocker for a resource that is now free",
         ("goals.stale_lock_blockers",), _detect_stale_lock_blocker),
        ("D-TASK-001", "task.stuck_running",
         "running task with no live worker or goal lease",
         ("tasks.stuck_running_count",), _detect_stuck_tasks),
        ("D-TASK-002", "task.revision_zero",
         "task row missing its revision CAS token",
         ("tasks.revision_zero_count",), _detect_revision_zero),
        ("D-EVT-001", "events.sink_failure",
         "best-effort audit sink delivery failure",
         ("events.sink_failures",), _detect_sink_failure),
        ("D-EVT-002", "model.provider_error",
         "recent model-provider errors", ("events.provider_error_count",),
         _detect_provider_error),
        ("D-NOTIF-001", "notifications.stale_delivery_claim",
         "webhook delivery claimed under an expired lease",
         ("notifications.stale_claims",), _detect_stale_delivery_claim),
        ("D-NOTIF-002", "notifications.dead_letter",
         "webhook delivery exhausted its retry budget",
         ("notifications.dead_letter_count",), _detect_dead_letters),
        ("D-NOTIF-003", "notifications.delivery_backlog",
         "pending webhook deliveries are not draining",
         ("notifications.pending_oldest_age_seconds",), _detect_delivery_backlog),
        ("D-NOTIF-004", "notifications.worker_down",
         "webhook delivery worker is not running",
         ("notifications.worker_running",), _detect_worker_down),
        ("D-STOR-001", "storage.integrity_failed",
         "SQLite integrity check did not report ok",
         ("storage.integrity",), _detect_storage_integrity),
        ("D-STOR-002", "storage.wal_bloat",
         "SQLite write-ahead log growth", ("storage.wal_bytes",),
         _detect_wal_bloat),
        ("D-STOR-003", "storage.db_growth",
         "state database growth", ("storage.db_bytes",), _detect_db_growth),
        ("D-MEM-001", "memory.learning_backlog",
         "terminal tasks without a recorded episode",
         ("memory.learning_backlog",), _detect_learning_backlog),
        ("D-COG-001", "cognition.stale_facts",
         "environment facts not re-observed", ("cognition.stale_facts",),
         _detect_stale_facts),
        ("D-CFG-001", "config.scheduler_infeasible",
         "scheduler reservation configuration is infeasible",
         ("config.scheduler_feasible",), _detect_scheduler_infeasible),
        ("D-CFG-002", "config.planner_contract_violated",
         "planner does not satisfy the required-capabilities contract",
         ("config.planner_contract_ok",), _detect_planner_contract),
        ("D-CFG-003", "config.policy_denied_scopes",
         "registered scopes denied by policy (fail-closed by design)",
         ("config.policy_denied_scopes",), _detect_policy_denied_scopes),
        ("D-MAINT-001", "maintenance.probe_failed",
         "a health probe failed to read its source",
         (), _detect_probe_failures),
        ("D-MAINT-002", "maintenance.inflight_repair",
         "repair with an unknown outcome", ("maintenance.inflight_repairs",),
         _detect_inflight_repairs),
        ("D-MAINT-003", "maintenance.breaker_open",
         "maintenance circuit breaker open", ("maintenance.breakers_open",),
         _detect_breaker_open),
        ("D-MAINT-004", "maintenance.pending_authorization",
         "human repair authorization pending",
         ("maintenance.pending_authorizations",), _detect_pending_authorizations),
    ]
    for detector_id, signature, title, indicators, fn in specs:
        _DETECTOR_BY_ID[detector_id] = Detector(
            detector_id=detector_id, signature=signature, title=title,
            indicators=indicators,
            evaluate=(lambda ctx, _id=detector_id, _fn=fn: _fn(ctx, _DETECTOR_BY_ID[_id])),
        )
    return tuple(_DETECTOR_BY_ID[d[0]] for d in specs)


DEFAULT_DETECTORS: tuple[Detector, ...] = _build_catalog()

#: Signatures the subsystem may never attempt to repair (self-reference guard).
SELF_REFERENCE_SIGNATURES = frozenset({
    "maintenance.probe_failed", "maintenance.detector_failed",
    "maintenance.inflight_repair", "maintenance.breaker_open",
    "maintenance.pending_authorization",
})


def run_detectors(
    probe: ProbeContext,
    snapshot: IndicatorSnapshot,
    *,
    detectors: tuple[Detector, ...] | None = None,
) -> list[FaultSignal]:
    """Run every detector once; a raising detector becomes a self-fault signal."""
    selected = DEFAULT_DETECTORS if detectors is None else detectors
    ctx = DetectionContext(probe=probe, snapshot=snapshot)
    signals: list[FaultSignal] = []
    for detector in selected:
        try:
            signals.extend(detector.evaluate(ctx))
        except Exception as exc:
            signals.append(FaultSignal(
                detector_id=detector.detector_id,
                signature="maintenance.detector_failed",
                kind=SignalKind.FAULT,
                severity=Severity.MEDIUM,
                summary=bound_text(
                    f"detector {detector.detector_id} failed: {type(exc).__name__}", 500),
                subject_kind="maintenance_detector",
                subject_id=detector.detector_id,
                indicators=detector.indicators,
                detail={"error_type": type(exc).__name__,
                        "detail": bound_text(exc, 200)},
                observed_at=probe.now,
            ))
    return signals
