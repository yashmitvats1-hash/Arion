"""Operational health indicators (ADR-TBD (Agent 8) D2).

A *health indicator* is a bounded, read-only measurement of one operational
property, taken from the durable state Arion already keeps.  Indicators are
the only inputs the fault detectors read, so "what is healthy" is defined once
and explicitly rather than being re-derived by every diagnostic rule.

Rules every probe obeys:

* **Read-only.**  A probe never writes, never claims, never heartbeats, never
  reclaims and never re-registers.  ``tests/test_maintenance_indicators.py``
  proves the authority tables are byte-identical across a full probe pass.
* **Bounded.**  Rows are counted or projected to identifiers; text is redacted
  and truncated (ADR-034); resources are presented, never executed (ADR-037).
* **Fail visible.**  A source that cannot be read produces ``UNKNOWN`` or a
  :class:`ProbeError` - never ``OK``.  An unconfigured subsystem produces
  ``NA`` - never ``OK``.
* **Thresholds are configuration.**  They come from
  :class:`IndicatorThresholds`, never from observed history.
"""

from __future__ import annotations

import os
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from arion.maintenance.models import (
    HealthLevel,
    Indicator,
    IndicatorSnapshot,
    ProbeError,
    bound_list,
    bound_text,
)
from arion.maintenance.policy import IndicatorThresholds
from arion.runtime.lifecycle import HealthStatus
from arion.state.locks import GOAL_RUN_RESOURCE_KIND, canonical_resource
from arion.state.models import TASK_TERMINAL_STATUSES, TaskStatus, utcnow
from arion.state.scheduler_work import SchedulerWorkStatus

PROVIDER_ERROR_CATEGORIES = frozenset({
    "provider_unavailable", "provider_auth", "provider_config",
    "provider_rate_limit", "malformed_response", "model",
})

FAILURE_EVENT_KINDS = frozenset({
    "error", "task.failed", "verification.failed", "plan.validation.failed",
    "mutation.failed", "mutation.requires_recovery",
})

#: Goal blocker keys that mean "a human or a configuration change is needed".
CONFIGURATION_BLOCKERS = frozenset({"missing_capability", "planner_contract"})

MAX_TASK_SCAN = 2000
MAX_DELIVERY_SCAN = 1000
MAX_LEARNING_SCAN = 500


@dataclass
class ProbeContext:
    """Everything a probe may read, plus the deterministic clock and bounds."""

    storage: Any
    now: str = field(default_factory=utcnow)
    thresholds: IndicatorThresholds = field(default_factory=IndicatorThresholds)
    engine: Any | None = None
    registry: Any | None = None
    policy: Any | None = None
    events: Any | None = None
    memory: Any | None = None
    cognition: Any | None = None
    world_monitor: Any | None = None
    planner: Any | None = None
    model_config: Any | None = None
    webhook_config: Any | None = None
    webhook_worker: Any | None = None
    maintenance_store: Any | None = None
    maintenance_policy: Any | None = None
    db_path: str | None = None
    integrity_checker: Callable[[], str] | None = None
    include_integrity: bool = True

    def resolved_db_path(self) -> str | None:
        if self.db_path:
            return self.db_path
        return getattr(self.storage, "db_path", None)


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #


def _iso(value: str) -> Any:
    from datetime import datetime

    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        from datetime import timezone

        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def age_seconds(observed: str | None, now: str) -> float | None:
    """Seconds from ``observed`` to ``now``; None when unparseable/absent."""
    if not observed or not isinstance(observed, str):
        return None
    try:
        return max(0.0, (_iso(now) - _iso(observed)).total_seconds())
    except (TypeError, ValueError):
        return None


def _threshold_level(
    value: float | int | None,
    warn: float,
    critical: float,
) -> HealthLevel:
    if value is None:
        return HealthLevel.NA
    if value >= critical:
        return HealthLevel.CRITICAL
    if value >= warn:
        return HealthLevel.WARN
    return HealthLevel.OK


def _count_level(value: int | None, *, warn_at: int = 1, critical_at: int | None = None) -> HealthLevel:
    if value is None:
        return HealthLevel.NA
    if critical_at is not None and value >= critical_at:
        return HealthLevel.CRITICAL
    if value >= warn_at:
        return HealthLevel.WARN
    return HealthLevel.OK


def _mk(
    ctx: ProbeContext,
    name: str,
    value: Any,
    unit: str,
    level: HealthLevel,
    source: str,
    *,
    threshold: str = "",
    detail: str = "",
) -> Indicator:
    return Indicator(
        name=name,
        value=value,
        unit=unit,
        level=level,
        source=source,
        observed_at=ctx.now,
        threshold=threshold,
        detail=bound_text(detail, 300),
    )


def _na(ctx: ProbeContext, name: str, source: str, detail: str) -> Indicator:
    return _mk(ctx, name, None, "count", HealthLevel.NA, source, detail=detail)


def _recent_events(storage: Any, limit: int) -> list[Any]:
    reader = getattr(storage, "recent_audit_events", None)
    if callable(reader):
        return reader(limit)
    events = storage.list_events()
    return events[-limit:]


def _live_lock_keys(storage: Any, now: str) -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    lister = getattr(storage, "list", None)
    if not callable(lister):
        return keys
    for lock in lister():
        if lock.expires_at > now:
            keys.add((lock.resource_kind, canonical_resource(lock.resource_kind, lock.resource)))
    return keys


# --------------------------------------------------------------------------- #
# probes
# --------------------------------------------------------------------------- #


def probe_runtime(ctx: ProbeContext) -> list[Indicator]:
    """In-process lifecycle and worker health (``engine.health()``)."""
    source = "engine.health"
    engine = ctx.engine
    if engine is None:
        return [
            _na(ctx, "runtime.lifecycle_state", source, "no engine wired"),
            _na(ctx, "runtime.unhealthy_components", source, "no engine wired"),
            _na(ctx, "runtime.scheduler_workers", source, "no engine wired"),
        ]
    out: list[Indicator] = []
    report = engine.health()
    state = report.state.value
    level = {
        "running": HealthLevel.OK,
        "stopping": HealthLevel.WARN,
        "stopped": HealthLevel.NA,
        "failed": HealthLevel.CRITICAL,
    }.get(state, HealthLevel.UNKNOWN)
    out.append(_mk(ctx, "runtime.lifecycle_state", state, "state", level, source,
                   detail="composition lifecycle state"))
    unhealthy = [c.name for c in report.components if c.status is HealthStatus.UNHEALTHY]
    degraded = [c.name for c in report.components if c.status is HealthStatus.DEGRADED]
    out.append(_mk(ctx, "runtime.unhealthy_components", len(unhealthy), "count",
                   HealthLevel.CRITICAL if unhealthy else HealthLevel.OK, source,
                   detail="unhealthy: " + ", ".join(bound_list(unhealthy, 10)) if unhealthy else "none"))
    out.append(_mk(ctx, "runtime.degraded_components", len(degraded), "count",
                   HealthLevel.WARN if degraded else HealthLevel.OK, source,
                   detail="degraded: " + ", ".join(bound_list(degraded, 10)) if degraded else "none"))
    try:
        snapshot = engine.scheduler.snapshot()
        workers = int(snapshot.get("workers", 0))
        out.append(_mk(ctx, "runtime.scheduler_workers", workers, "count",
                       HealthLevel.OK if not snapshot.get("shutdown") else HealthLevel.NA,
                       "scheduler.snapshot",
                       detail=f"queued={len(snapshot.get('queued', ()))} "
                              f"running={len(snapshot.get('running', ()))}"))
    except Exception as exc:
        out.append(_mk(ctx, "runtime.scheduler_workers", None, "count",
                       HealthLevel.UNKNOWN, "scheduler.snapshot",
                       detail=f"{type(exc).__name__}"))
    return out


def probe_scheduler_registry(ctx: ProbeContext) -> list[Indicator]:
    """Durable scheduler/work registry health (ADR-025..031 read projections)."""
    source = "storage.scheduler_work"
    storage = ctx.storage
    now = ctx.now
    t = ctx.thresholds
    out: list[Indicator] = []
    if not hasattr(storage, "list_work"):
        return [_na(ctx, "scheduler.running_count", source, "registry unavailable")]

    rows = storage.list_work()
    running = [r for r in rows if r.status is SchedulerWorkStatus.RUNNING]
    queued = [r for r in rows if r.status is SchedulerWorkStatus.QUEUED]
    abandoned = [r for r in rows if r.status is SchedulerWorkStatus.ABANDONED]
    completed = sum(1 for r in rows if r.status is SchedulerWorkStatus.COMPLETED)
    failed = sum(1 for r in rows if r.status is SchedulerWorkStatus.FAILED)

    out.append(_mk(ctx, "scheduler.running_count", len(running), "count",
                   HealthLevel.OK, source, detail="durable RUNNING work rows"))
    out.append(_mk(ctx, "scheduler.queued_count", len(queued), "count",
                   HealthLevel.OK, source, detail="durable QUEUED work rows"))
    out.append(_mk(ctx, "scheduler.abandoned_count", len(abandoned), "count",
                   HealthLevel.OK, source, detail="terminal ABANDONED rows (history)"))

    expired = [r for r in running
               if r.lease_expires_at is not None and r.lease_expires_at <= now]
    max_age = 0.0
    for row in expired:
        age = age_seconds(row.lease_expires_at, now)
        if age is not None and age > max_age:
            max_age = age
    expired_level = HealthLevel.OK
    if expired:
        expired_level = (
            HealthLevel.CRITICAL if max_age >= t.stale_lease_grace_seconds
            else HealthLevel.WARN
        )
    out.append(_mk(ctx, "scheduler.expired_work_leases", len(expired), "count",
                   expired_level, source,
                   threshold=f"warn>=1 critical_age>={t.stale_lease_grace_seconds}s",
                   detail="RUNNING rows whose worker lease elapsed"))
    out.append(_mk(ctx, "scheduler.expired_work_lease_max_age_seconds",
                   round(max_age, 3) if expired else 0.0, "seconds",
                   HealthLevel.OK if not expired else expired_level, source,
                   threshold=f"critical>={t.stale_lease_grace_seconds}"))

    oldest = 0.0
    for row in queued:
        age = age_seconds(row.created_at, now)
        if age is not None and age > oldest:
            oldest = age
    out.append(_mk(ctx, "scheduler.queued_oldest_age_seconds", round(oldest, 3),
                   "seconds", _threshold_level(oldest, t.queue_warn_seconds,
                                               t.queue_critical_seconds),
                   source, threshold=f"warn>={t.queue_warn_seconds}s "
                                     f"critical>={t.queue_critical_seconds}s"))

    # registrations
    active = stale = 0
    if hasattr(storage, "scheduler_status"):
        status = storage.scheduler_status(now=now)
        active = int(status.get("active_schedulers", 0))
        stale = int(status.get("stale_schedulers", 0))
        out.append(_mk(ctx, "scheduler.recent_reclaim_count",
                       int(status.get("recent_reclaim_count", 0)), "count",
                       HealthLevel.OK, "storage.scheduler_status",
                       detail="work.reclaimed events in the recent window"))
        out.append(_mk(ctx, "scheduler.recent_failure_count",
                       int(status.get("recent_failure_count", 0)), "count",
                       _count_level(int(status.get("recent_failure_count", 0)),
                                    warn_at=t.failure_burst_count),
                       "storage.scheduler_status",
                       threshold=f"warn>={t.failure_burst_count}",
                       detail="work.failed events in the recent window"))
        out.append(_mk(ctx, "scheduler.reservation_pressure",
                       int(status.get("reservation_pressure", 0)), "count",
                       HealthLevel.WARN if int(status.get("reservation_pressure", 0)) > 0
                       else HealthLevel.OK, "storage.scheduler_status",
                       detail="runnable reserved goals below their floor"))
    out.append(_mk(ctx, "scheduler.active_schedulers", active, "count",
                   HealthLevel.OK, source, detail="live registrations"))
    out.append(_mk(ctx, "scheduler.stale_schedulers", stale, "count",
                   _count_level(stale), source,
                   detail="registrations whose lease elapsed (presumed dead process)"))

    denominator = completed + failed
    ratio = None if denominator < 5 else round(failed / denominator, 4)
    out.append(_mk(ctx, "scheduler.failure_ratio", ratio, "ratio",
                   HealthLevel.NA if ratio is None else (
                       HealthLevel.WARN if ratio >= t.failure_ratio_warn
                       else HealthLevel.OK),
                   source, threshold=f"warn>={t.failure_ratio_warn}",
                   detail=f"failed={failed} completed={completed} (min sample 5)"))

    # dead-scheduler queues: QUEUED rows owned by a scheduler with no live lease
    dead_queued = 0
    if hasattr(storage, "scheduler_registration_live"):
        liveness: dict[str, bool] = {}
        for row in queued:
            if row.scheduler_id not in liveness:
                liveness[row.scheduler_id] = bool(
                    storage.scheduler_registration_live(row.scheduler_id, now=now)
                )
            if not liveness[row.scheduler_id]:
                dead_queued += 1
    out.append(_mk(ctx, "scheduler.dead_scheduler_queued", dead_queued, "count",
                   _count_level(dead_queued), source,
                   detail="QUEUED rows owned by a scheduler with no live registration"))

    # cross-table invariants (logic faults when violated)
    tasks = {t_.id: t_ for t_ in storage.list_tasks()}
    orphan = [r for r in rows if r.task_id not in tasks]
    out.append(_mk(ctx, "scheduler.orphan_work_rows", len(orphan), "count",
                   HealthLevel.CRITICAL if orphan else HealthLevel.OK, source,
                   detail="work rows referencing a task that does not exist"))
    terminal_live = [
        r for r in rows
        if r.status in (SchedulerWorkStatus.QUEUED, SchedulerWorkStatus.RUNNING)
        and r.task_id in tasks
        and tasks[r.task_id].status in TASK_TERMINAL_STATUSES
    ]
    out.append(_mk(ctx, "scheduler.terminal_task_live_work", len(terminal_live),
                   "count", HealthLevel.CRITICAL if terminal_live else HealthLevel.OK,
                   source, detail="non-terminal work rows for a terminal task"))
    return out


def probe_locks(ctx: ProbeContext) -> list[Indicator]:
    """Advisory mutation-lock and FIFO-waiter health (ADR-021..023)."""
    source = "storage.mutation_locks"
    storage = ctx.storage
    now = ctx.now
    t = ctx.thresholds
    out: list[Indicator] = []
    lister = getattr(storage, "list", None)
    if not callable(lister):
        return [_na(ctx, "locks.held_count", source, "lock store unavailable")]

    public = lister()
    expired = [lock for lock in public if lock.expires_at <= now]
    max_age = 0.0
    for lock in expired:
        age = age_seconds(lock.expires_at, now)
        if age is not None and age > max_age:
            max_age = age
    level = HealthLevel.OK
    if expired:
        level = (HealthLevel.CRITICAL if max_age >= t.stale_lease_grace_seconds
                 else HealthLevel.WARN)
    out.append(_mk(ctx, "locks.held_count", len(public), "count", HealthLevel.OK,
                   source, detail="public mutation locks (all leases)"))
    out.append(_mk(ctx, "locks.expired_count", len(expired), "count", level, source,
                   threshold=f"warn>=1 critical_age>={t.stale_lease_grace_seconds}s",
                   detail="locks past their lease; reclaimable"))
    out.append(_mk(ctx, "locks.expired_max_age_seconds",
                   round(max_age, 3) if expired else 0.0, "seconds",
                   HealthLevel.OK if not expired else level, source,
                   threshold=f"critical>={t.stale_lease_grace_seconds}"))

    internal = lister(resource_kind=GOAL_RUN_RESOURCE_KIND)
    internal_expired = [lock for lock in internal if lock.expires_at <= now]
    out.append(_mk(ctx, "locks.internal_expired_count", len(internal_expired), "count",
                   _count_level(len(internal_expired)), source,
                   detail="expired per-goal run leases (internal namespace)"))

    waiters = storage.list_waiters() if hasattr(storage, "list_waiters") else []
    queued = [w for w in waiters if w.status.value == "queued"]
    overdue = [w for w in queued if w.deadline <= now]
    oldest = 0.0
    for waiter in queued:
        age = age_seconds(waiter.enqueued_at, now)
        if age is not None and age > oldest:
            oldest = age
    out.append(_mk(ctx, "locks.waiters_queued", len(queued), "count", HealthLevel.OK,
                   source, detail="durable FIFO waiters"))
    out.append(_mk(ctx, "locks.waiters_overdue", len(overdue), "count",
                   _count_level(len(overdue)), source,
                   detail="queued waiters past their deadline; reclaimable"))
    out.append(_mk(ctx, "locks.waiter_oldest_age_seconds", round(oldest, 3), "seconds",
                   _threshold_level(oldest, t.queue_warn_seconds, t.queue_critical_seconds),
                   source, threshold=f"warn>={t.queue_warn_seconds}s "
                                     f"critical>={t.queue_critical_seconds}s"))
    return out


def probe_approvals(ctx: ProbeContext) -> list[Indicator]:
    """Durable approval-queue health (ADR-018/019/038)."""
    source = "storage.approval_requests"
    storage = ctx.storage
    now = ctx.now
    t = ctx.thresholds
    out: list[Indicator] = []
    if not hasattr(storage, "list_requests"):
        return [_na(ctx, "approvals.pending_count", source, "approval store unavailable")]

    pending = storage.list_requests(status="pending")
    ttl = getattr(ctx.engine, "approval_ttl_seconds", None) if ctx.engine else None
    ages = [age_seconds(r.created_at, now) for r in pending]
    ages = [a for a in ages if a is not None]
    oldest = max(ages) if ages else 0.0
    out.append(_mk(ctx, "approvals.pending_count", len(pending), "count",
                   HealthLevel.OK, source, detail="PENDING approval requests"))
    warn = float(ttl) if ttl is not None else t.approval_pending_warn_seconds
    out.append(_mk(ctx, "approvals.pending_oldest_age_seconds", round(oldest, 3),
                   "seconds", _threshold_level(oldest, warn, warn * 4), source,
                   threshold=f"warn>={warn}s",
                   detail="configured TTL" if ttl is not None
                   else "no TTL configured; default attention threshold"))
    unswept = 0
    if ttl is not None:
        unswept = sum(1 for a in ages if a > float(ttl))
    out.append(_mk(ctx, "approvals.expired_unswept_count", unswept, "count",
                   _count_level(unswept) if ttl is not None else HealthLevel.NA,
                   source, detail="PENDING rows older than the configured TTL"))
    out.append(_mk(ctx, "approvals.ttl_configured", ttl is not None, "bool",
                   HealthLevel.OK, "engine.approval_ttl_seconds",
                   detail="expiry policy is operator configuration"))

    # invariant: an AWAITING_APPROVAL task has a PENDING request for its step
    pending_steps = {(r.task_id, r.step_index) for r in pending}
    orphans = 0
    for task in storage.list_tasks(status=TaskStatus.AWAITING_APPROVAL.value):
        step = task.active_step
        index = step.index if step is not None else task.current_step
        if (task.id, index) not in pending_steps:
            orphans += 1
    out.append(_mk(ctx, "approvals.orphan_awaiting_tasks", orphans, "count",
                   HealthLevel.CRITICAL if orphans else HealthLevel.OK, source,
                   detail="AWAITING_APPROVAL tasks with no PENDING request"))
    return out


def probe_recovery(ctx: ProbeContext) -> list[Indicator]:
    """Durable mutation-recovery registry (ADR-020/043)."""
    source = "storage.mutation_recoveries"
    storage = ctx.storage
    if not hasattr(storage, "list_recoveries"):
        return [_na(ctx, "recovery.required_count", source, "recovery store unavailable")]
    required = storage.list_recoveries(status="required")
    ages = [age_seconds(r.created_at, ctx.now) for r in required]
    ages = [a for a in ages if a is not None]
    return [
        _mk(ctx, "recovery.required_count", len(required), "count",
            _count_level(len(required)), source,
            detail="unacknowledged uncertain mutations; human decision pending"),
        _mk(ctx, "recovery.required_oldest_age_seconds",
            round(max(ages), 3) if ages else 0.0, "seconds", HealthLevel.OK, source,
            detail="age of the oldest REQUIRED record"),
    ]


def probe_goals(ctx: ProbeContext) -> list[Indicator]:
    """Goal lifecycle and blocker health (ADR-016/017/047)."""
    source = "storage.goals"
    storage = ctx.storage
    out: list[Indicator] = []
    goals = storage.list_goals()
    by_status: dict[str, int] = {}
    blocker_counts: dict[str, int] = {}
    stale_lock_blockers = 0
    live_keys = _live_lock_keys(storage, ctx.now)
    for goal in goals:
        by_status[goal.status_value] = by_status.get(goal.status_value, 0) + 1
        for blocker in goal.blockers or []:
            key = blocker.get("key") or blocker.get("type") or "unknown"
            blocker_counts[key] = blocker_counts.get(key, 0) + 1
            if key == "lock_contention":
                kind = blocker.get("resource_kind")
                resource = blocker.get("resource")
                if isinstance(kind, str) and isinstance(resource, str):
                    canonical = canonical_resource(kind, resource)
                    if (kind, canonical) not in live_keys:
                        stale_lock_blockers += 1
    out.append(_mk(ctx, "goals.active_count", by_status.get("active", 0), "count",
                   HealthLevel.OK, source))
    out.append(_mk(ctx, "goals.blocked_count", by_status.get("blocked", 0), "count",
                   HealthLevel.OK, source, detail="goals waiting on a blocker"))
    out.append(_mk(ctx, "goals.paused_count", by_status.get("paused", 0), "count",
                   HealthLevel.OK, source, detail="operator-paused goals"))
    out.append(_mk(ctx, "goals.failed_count", by_status.get("failed", 0), "count",
                   HealthLevel.OK, source, detail="terminal failed goals (history)"))
    config_blocked = sum(blocker_counts.get(k, 0) for k in CONFIGURATION_BLOCKERS)
    out.append(_mk(ctx, "goals.blocked_configuration", config_blocked, "count",
                   _count_level(config_blocked), source,
                   detail="blocked on missing_capability/planner_contract"))
    out.append(_mk(ctx, "goals.blocked_approval_pending",
                   blocker_counts.get("approval_pending", 0), "count",
                   HealthLevel.OK, source, detail="expected human-in-the-loop wait"))
    out.append(_mk(ctx, "goals.blocked_recovery_required",
                   blocker_counts.get("recovery_required", 0), "count",
                   _count_level(blocker_counts.get("recovery_required", 0)), source,
                   detail="gated on an unacknowledged recovery"))
    out.append(_mk(ctx, "goals.stale_lock_blockers", stale_lock_blockers, "count",
                   _count_level(stale_lock_blockers), source,
                   detail="lock_contention blockers whose resource is no longer locked"))
    return out


def probe_tasks(ctx: ProbeContext) -> list[Indicator]:
    """Task lifecycle invariants (ADR-040/041)."""
    source = "storage.tasks"
    storage = ctx.storage
    now = ctx.now
    t = ctx.thresholds
    tasks = storage.list_tasks()[:MAX_TASK_SCAN]
    non_terminal = [task for task in tasks if task.status not in TASK_TERMINAL_STATUSES]
    completed = sum(1 for task in tasks if task.status is TaskStatus.COMPLETED)
    failed = sum(1 for task in tasks if task.status is TaskStatus.FAILED)
    denominator = completed + failed
    ratio = None if denominator < 5 else round(failed / denominator, 4)

    live_work_tasks: set[str] = set()
    if hasattr(storage, "list_work"):
        for row in storage.list_work(status=SchedulerWorkStatus.RUNNING):
            if row.lease_expires_at is not None and row.lease_expires_at > now:
                live_work_tasks.add(row.task_id)
    live_goal_leases: set[str] = set()
    lister = getattr(storage, "list", None)
    if callable(lister):
        for lock in lister(resource_kind=GOAL_RUN_RESOURCE_KIND):
            if lock.expires_at > now:
                live_goal_leases.add(lock.resource)

    stuck = 0
    stuck_oldest = 0.0
    for task in tasks:
        if task.status is not TaskStatus.RUNNING:
            continue
        if task.id in live_work_tasks or task.goal_id in live_goal_leases:
            continue
        age = age_seconds(task.updated_at, now)
        if age is not None and age >= t.stuck_task_seconds:
            stuck += 1
            stuck_oldest = max(stuck_oldest, age)
    revision_zero = sum(1 for task in tasks if int(getattr(task, "revision", 1)) == 0)

    return [
        _mk(ctx, "tasks.non_terminal_count", len(non_terminal), "count",
            HealthLevel.OK, source, detail="created/planning/planned/running/awaiting"),
        _mk(ctx, "tasks.awaiting_approval_count",
            sum(1 for task in tasks if task.status is TaskStatus.AWAITING_APPROVAL),
            "count", HealthLevel.OK, source),
        _mk(ctx, "tasks.stuck_running_count", stuck, "count", _count_level(stuck), source,
            threshold=f"age>={t.stuck_task_seconds}s",
            detail="RUNNING with no live work row and no live goal-run lease"),
        _mk(ctx, "tasks.stuck_oldest_age_seconds", round(stuck_oldest, 3), "seconds",
            HealthLevel.OK if not stuck else _threshold_level(
                stuck_oldest, t.stuck_task_seconds, t.stuck_task_seconds * 4),
            source, threshold=f"warn>={t.stuck_task_seconds}s"),
        _mk(ctx, "tasks.revision_zero_count", revision_zero, "count",
            HealthLevel.CRITICAL if revision_zero else HealthLevel.OK, source,
            detail="task rows with revision 0 (ADR-040 invariant)"),
        _mk(ctx, "tasks.failure_ratio", ratio, "ratio",
            HealthLevel.NA if ratio is None else (
                HealthLevel.WARN if ratio >= t.failure_ratio_warn else HealthLevel.OK),
            source, threshold=f"warn>={t.failure_ratio_warn}",
            detail=f"failed={failed} completed={completed} (min sample 5)"),
    ]


def probe_events(ctx: ProbeContext) -> list[Indicator]:
    """Audit-sink and recent-failure health (ADR-033/034)."""
    source = "storage.audit_events"
    storage = ctx.storage
    out: list[Indicator] = []
    sink_failures = 0
    sink_names: list[str] = []
    if ctx.events is not None and hasattr(ctx.events, "last_failures"):
        failures = tuple(ctx.events.last_failures)
        sink_failures = len(failures)
        sink_names = sorted({f.sink for f in failures})
    out.append(_mk(ctx, "events.sink_failures", sink_failures, "count",
                   _count_level(sink_failures) if ctx.events is not None
                   else HealthLevel.NA, "EventLogger.last_failures",
                   detail="best-effort sinks: " + ", ".join(bound_list(sink_names, 10))
                   if sink_names else "no sink failures on the last emit"))

    events = _recent_events(storage, ctx.thresholds.recent_event_window)
    failures = [e for e in events if e.kind in FAILURE_EVENT_KINDS and not e.success]
    out.append(_mk(ctx, "events.recent_failure_count", len(failures), "count",
                   HealthLevel.OK, source,
                   detail=f"failure events in the last {len(events)} audit events"))
    provider = [
        e for e in events
        if isinstance(e.detail, dict)
        and e.detail.get("category") in PROVIDER_ERROR_CATEGORIES
        and not e.success
    ]
    categories = sorted({str(e.detail.get("category")) for e in provider})
    out.append(_mk(ctx, "events.provider_error_count", len(provider), "count",
                   _count_level(len(provider)), source,
                   detail="categories: " + ", ".join(bound_list(categories, 10))
                   if categories else "no provider errors"))
    out.append(_mk(ctx, "events.provider_error_categories", bound_list(categories, 10),
                   "list", HealthLevel.OK if not categories else HealthLevel.WARN,
                   source, detail="distinct provider error categories"))
    return out


def probe_notifications(ctx: ProbeContext) -> list[Indicator]:
    """Durable webhook delivery health (ADR-059)."""
    source = "storage.webhook_deliveries"
    storage = ctx.storage
    now = ctx.now
    t = ctx.thresholds
    config = ctx.webhook_config
    enabled = bool(getattr(config, "enabled", False)) if config is not None else False
    if not hasattr(storage, "list_webhook_deliveries"):
        return [_na(ctx, "notifications.pending_count", source, "delivery store unavailable")]
    if not enabled:
        return [
            _mk(ctx, "notifications.enabled", False, "bool", HealthLevel.NA, source,
                detail="webhook notifications are not configured"),
            _na(ctx, "notifications.pending_count", source, "disabled"),
            _na(ctx, "notifications.stale_claims", source, "disabled"),
            _na(ctx, "notifications.dead_letter_count", source, "disabled"),
            _na(ctx, "notifications.worker_running", "worker.health", "disabled"),
        ]
    rows = storage.list_webhook_deliveries(limit=MAX_DELIVERY_SCAN)
    pending = [r for r in rows if r.status.value == "pending"]
    delivering = [r for r in rows if r.status.value == "delivering"]
    stale = [r for r in delivering
             if r.lease_expires_at is not None and r.lease_expires_at <= now]
    dead = [r for r in rows if r.status.value == "dead_letter"]
    failed = [r for r in rows if r.status.value == "failed"]
    ages = [age_seconds(r.created_at, now) for r in pending]
    ages = [a for a in ages if a is not None]
    oldest = max(ages) if ages else 0.0
    worker_running = None
    if ctx.webhook_worker is not None and hasattr(ctx.webhook_worker, "health"):
        try:
            worker_running = bool(ctx.webhook_worker.health().get("running"))
        except Exception:
            worker_running = None
    return [
        _mk(ctx, "notifications.enabled", True, "bool", HealthLevel.OK, source),
        _mk(ctx, "notifications.pending_count", len(pending), "count",
            HealthLevel.OK, source, detail="due or backoff-scheduled deliveries"),
        _mk(ctx, "notifications.stale_claims", len(stale), "count",
            _count_level(len(stale)), source,
            detail="DELIVERING rows whose worker lease elapsed; reclaimable"),
        _mk(ctx, "notifications.failed_count", len(failed), "count", HealthLevel.OK,
            source, detail="terminal permanent failures"),
        _mk(ctx, "notifications.dead_letter_count", len(dead), "count",
            _count_level(len(dead), warn_at=t.dead_letter_warn_count), source,
            threshold=f"warn>={t.dead_letter_warn_count}",
            detail="retry budget exhausted; manual/policy retry still possible"),
        _mk(ctx, "notifications.pending_oldest_age_seconds", round(oldest, 3),
            "seconds", _threshold_level(oldest, t.delivery_backlog_warn_seconds,
                                        t.delivery_backlog_warn_seconds * 4),
            source, threshold=f"warn>={t.delivery_backlog_warn_seconds}s"),
        _mk(ctx, "notifications.worker_running", worker_running, "bool",
            HealthLevel.UNKNOWN if worker_running is None else (
                HealthLevel.OK if worker_running else HealthLevel.CRITICAL),
            "worker.health", detail="delivery worker thread liveness"),
    ]


def _default_integrity_check(db_path: str) -> str:
    """Read-only ``PRAGMA quick_check`` on a separate connection."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2)
    try:
        rows = conn.execute("PRAGMA quick_check").fetchall()
        return "ok" if rows and rows[0][0] == "ok" else "; ".join(
            str(r[0]) for r in rows[:5]
        )
    finally:
        conn.close()


def probe_storage(ctx: ProbeContext) -> list[Indicator]:
    """SQLite file health: size, WAL growth and integrity."""
    source = "sqlite"
    t = ctx.thresholds
    db_path = ctx.resolved_db_path()
    out: list[Indicator] = []
    if not db_path:
        return [_na(ctx, "storage.db_bytes", source, "database path unavailable")]
    try:
        db_bytes = os.path.getsize(db_path)
    except OSError:
        db_bytes = None
    try:
        wal_bytes = os.path.getsize(db_path + "-wal")
    except OSError:
        wal_bytes = 0
    out.append(_mk(ctx, "storage.db_bytes", db_bytes, "bytes",
                   HealthLevel.NA if db_bytes is None else _threshold_level(
                       db_bytes, t.db_warn_bytes, t.db_warn_bytes * 4),
                   source, threshold=f"warn>={int(t.db_warn_bytes)}"))
    out.append(_mk(ctx, "storage.wal_bytes", wal_bytes, "bytes",
                   _threshold_level(wal_bytes, t.wal_warn_bytes, t.wal_critical_bytes),
                   source, threshold=f"warn>={int(t.wal_warn_bytes)} "
                                     f"critical>={int(t.wal_critical_bytes)}"))
    if not ctx.include_integrity:
        out.append(_na(ctx, "storage.integrity", source, "integrity probe disabled"))
        return out
    checker = ctx.integrity_checker or (lambda: _default_integrity_check(db_path))
    try:
        result = str(checker())
        level = HealthLevel.OK if result.strip().lower() == "ok" else HealthLevel.CRITICAL
        detail = "quick_check ok" if level is HealthLevel.OK else bound_text(result, 200)
    except sqlite3.DatabaseError as exc:
        result = "error"
        level = HealthLevel.CRITICAL
        detail = f"{type(exc).__name__}: {bound_text(exc, 200)}"
    except Exception as exc:
        result = "unavailable"
        level = HealthLevel.UNKNOWN
        detail = f"{type(exc).__name__}"
    out.append(_mk(ctx, "storage.integrity", result, "state", level, source,
                   detail=detail))
    return out


def probe_memory_cognition(ctx: ProbeContext) -> list[Indicator]:
    """Learning catch-up backlog and world-state staleness (ADR-013/015)."""
    out: list[Indicator] = []
    storage = ctx.storage
    if ctx.memory is None or not hasattr(ctx.memory, "get_episode_by_task"):
        out.append(_na(ctx, "memory.learning_backlog", "memory.store",
                       "memory is not configured"))
    else:
        backlog = 0
        terminal = [task for task in storage.list_tasks()
                    if task.status in TASK_TERMINAL_STATUSES][:MAX_LEARNING_SCAN]
        for task in terminal:
            try:
                episode = ctx.memory.get_episode_by_task(task.id)
            except Exception:
                episode = None
            if episode is None:
                backlog += 1
        out.append(_mk(ctx, "memory.learning_backlog", backlog, "count",
                       _count_level(backlog,
                                    warn_at=ctx.thresholds.learning_backlog_warn_count),
                       "memory.store",
                       threshold=f"warn>={ctx.thresholds.learning_backlog_warn_count}",
                       detail=f"terminal tasks without an episode (scanned {len(terminal)})"))
    if ctx.world_monitor is None or not hasattr(ctx.world_monitor, "stale_facts"):
        out.append(_na(ctx, "cognition.stale_facts", "world_monitor",
                       "world monitor is not configured"))
    else:
        try:
            stale = len(ctx.world_monitor.stale_facts())
        except Exception:
            stale = None
        out.append(_mk(ctx, "cognition.stale_facts", stale, "count",
                       HealthLevel.UNKNOWN if stale is None else _count_level(
                           stale, warn_at=ctx.thresholds.stale_facts_warn_count),
                       "world_monitor.stale_facts",
                       threshold=f"warn>={ctx.thresholds.stale_facts_warn_count}",
                       detail="environment facts not re-observed within the staleness window"))
    return out


def probe_configuration(ctx: ProbeContext) -> list[Indicator]:
    """Configuration coherence (never an authorization decision)."""
    out: list[Indicator] = []
    planner = ctx.planner
    if planner is None and ctx.engine is not None:
        planner = getattr(ctx.engine, "planner", None)
    registry = ctx.registry
    if registry is None and ctx.engine is not None:
        registry = getattr(ctx.engine, "registry", None)
    policy = ctx.policy
    if policy is None and ctx.engine is not None:
        policy = getattr(ctx.engine, "policy", None)

    if planner is None or registry is None:
        out.append(_na(ctx, "config.planner_contract_ok", "planner",
                       "planner or registry unavailable"))
        out.append(_na(ctx, "config.missing_capabilities", "storage.goals",
                       "planner or registry unavailable"))
    else:
        # Mirrors the engine's own fail-closed contract check (ADR-018): the
        # planner must expose required_capabilities(goal_description) and return
        # a collection without raising. The probe string is only a liveness
        # check of the contract, never a planning request.
        required_fn = getattr(planner, "required_capabilities", None)
        contract_ok = False
        contract_detail = "planner does not implement required_capabilities"
        if callable(required_fn):
            try:
                declared = required_fn("")
                contract_ok = isinstance(declared, (set, list, tuple))
                contract_detail = ("contract satisfied" if contract_ok
                                   else f"returned {type(declared).__name__}")
            except Exception as exc:
                contract_detail = f"raised {type(exc).__name__}"
        out.append(_mk(ctx, "config.planner_contract_ok", contract_ok, "bool",
                       HealthLevel.OK if contract_ok else HealthLevel.CRITICAL,
                       "planner.required_capabilities", detail=contract_detail))
        # Real evidence of a missing capability comes from the durable blockers
        # the engine already wrote - never from guessing what a goal might need.
        missing: set[str] = set()
        contract_blocked = 0
        for goal in ctx.storage.list_goals():
            for blocker in goal.blockers or []:
                key = blocker.get("key") or blocker.get("type")
                if key == "missing_capability":
                    for capability in blocker.get("capabilities", []) or []:
                        if isinstance(capability, str):
                            missing.add(capability)
                elif key == "planner_contract":
                    contract_blocked += 1
        out.append(_mk(ctx, "config.missing_capabilities", bound_list(sorted(missing), 20),
                       "list", HealthLevel.WARN if missing else HealthLevel.OK,
                       "storage.goals", detail="capabilities named by missing_capability blockers"))
        out.append(_mk(ctx, "config.planner_contract_blocked", contract_blocked, "count",
                       _count_level(contract_blocked), "storage.goals",
                       detail="goals blocked because the planner cannot declare requirements"))

    if registry is not None and policy is not None and hasattr(policy, "allowed_scopes"):
        declared = {
            action["required_scope"]
            for capability in registry.capabilities_summary()
            for action in capability["actions"]
        }
        denied = sorted(declared - set(policy.allowed_scopes))
        out.append(_mk(ctx, "config.policy_denied_scopes", bound_list(denied, 20), "list",
                       HealthLevel.OK, "policy.allowed_scopes",
                       detail="fail-closed by design; informational only (never a fault)"))
    else:
        out.append(_na(ctx, "config.policy_denied_scopes", "policy", "unavailable"))

    storage = ctx.storage
    if hasattr(storage, "reservation_check"):
        try:
            check = storage.reservation_check()
            feasible = bool(check.get("feasible", True))
            out.append(_mk(ctx, "config.scheduler_feasible", feasible, "bool",
                           HealthLevel.OK if feasible else HealthLevel.CRITICAL,
                           "storage.reservation_check",
                           detail=str(check.get("reason", ""))[:200]))
        except Exception as exc:
            out.append(_mk(ctx, "config.scheduler_feasible", None, "bool",
                           HealthLevel.UNKNOWN, "storage.reservation_check",
                           detail=f"{type(exc).__name__}"))
    else:
        out.append(_na(ctx, "config.scheduler_feasible", "storage", "unavailable"))

    model = ctx.model_config
    enabled = bool(getattr(model, "enabled", False)) if model is not None else False
    out.append(_mk(ctx, "config.model_provider_enabled", enabled, "bool", HealthLevel.OK,
                   "model_config",
                   detail=(f"provider={getattr(model, 'provider', None)!r}" if enabled
                           else "deterministic spine (no provider)")))
    out.append(_mk(ctx, "config.maintenance_enabled",
                   bool(getattr(ctx.maintenance_policy, "enabled", False)), "bool",
                   HealthLevel.OK, "maintenance_policy",
                   detail="maintenance master switch (operator configuration)"))
    return out


def probe_maintenance(ctx: ProbeContext) -> list[Indicator]:
    """The maintenance subsystem's own health (self-observation only)."""
    source = "maintenance_store"
    store = ctx.maintenance_store
    if store is None:
        return [_na(ctx, "maintenance.open_incidents", source, "store unavailable")]
    summary = store.summary()
    return [
        _mk(ctx, "maintenance.open_incidents", summary["incidents_open"], "count",
            HealthLevel.WARN if summary["incidents_open"] else HealthLevel.OK, source),
        _mk(ctx, "maintenance.escalated_incidents", summary["incidents_escalated"],
            "count", HealthLevel.WARN if summary["incidents_escalated"] else HealthLevel.OK,
            source, detail="awaiting a human decision"),
        _mk(ctx, "maintenance.pending_authorizations",
            summary["authorizations_pending"], "count",
            HealthLevel.WARN if summary["authorizations_pending"] else HealthLevel.OK,
            source, detail="human repair authorizations awaiting a decision"),
        _mk(ctx, "maintenance.inflight_repairs", summary["repairs_inflight"], "count",
            HealthLevel.CRITICAL if summary["repairs_inflight"] else HealthLevel.OK,
            source, detail="repairs with an unknown outcome (crash reconciliation)"),
        _mk(ctx, "maintenance.breakers_open", summary["breakers_open"], "count",
            HealthLevel.WARN if summary["breakers_open"] else HealthLevel.OK, source,
            detail="open circuit breakers block further attempts"),
        _mk(ctx, "maintenance.repairs_failed", summary["repairs_failed"], "count",
            HealthLevel.OK, source, detail="historical failed repair attempts"),
    ]


#: The probe set, in a fixed deterministic order.
DEFAULT_PROBES: tuple[tuple[str, Callable[[ProbeContext], list[Indicator]]], ...] = (
    ("runtime", probe_runtime),
    ("scheduler", probe_scheduler_registry),
    ("locks", probe_locks),
    ("approvals", probe_approvals),
    ("recovery", probe_recovery),
    ("goals", probe_goals),
    ("tasks", probe_tasks),
    ("events", probe_events),
    ("notifications", probe_notifications),
    ("storage", probe_storage),
    ("memory_cognition", probe_memory_cognition),
    ("configuration", probe_configuration),
    ("maintenance", probe_maintenance),
)


def collect_indicators(
    ctx: ProbeContext,
    *,
    probes: tuple[tuple[str, Callable[[ProbeContext], list[Indicator]]], ...] | None = None,
    time_budget_seconds: float = 10.0,
) -> IndicatorSnapshot:
    """Run every probe once and return one immutable snapshot.

    A probe that raises becomes a :class:`ProbeError` (and a ``maintenance.
    probe_failed`` condition for the detectors) - it never aborts the pass and
    never degrades to ``OK``.  A pass that exceeds the wall-clock budget stops
    and records the overrun rather than running unbounded.
    """
    selected = DEFAULT_PROBES if probes is None else probes
    indicators: list[Indicator] = []
    errors: list[ProbeError] = []
    started = time.monotonic()
    for name, probe in selected:
        if time.monotonic() - started > float(time_budget_seconds):
            errors.append(ProbeError(
                probe=name, error_type="ProbeBudgetExceeded",
                detail=f"probe pass exceeded {time_budget_seconds}s; remaining probes skipped",
            ))
            break
        try:
            produced = probe(ctx)
        except Exception as exc:
            errors.append(ProbeError(
                probe=name, error_type=type(exc).__name__,
                detail=bound_text(exc, 300),
            ))
            continue
        for indicator in produced:
            indicators.append(indicator)
    return IndicatorSnapshot(
        captured_at=ctx.now,
        indicators=tuple(indicators),
        probe_errors=tuple(errors),
    )
