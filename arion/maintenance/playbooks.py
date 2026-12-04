"""The closed repair-playbook catalog (ADR-TBD (Agent 8) D5).

A *playbook* is the only thing the maintenance subsystem can execute.  The
catalog is closed, validated at import time (the ADR-062 discipline applied to
repairs), and every entry declares:

* the fault signatures it addresses;
* its authorization tier (auto / policy / human / forbidden);
* its reversibility class and, when compensatable, its compensation;
* a read-only **dry run** that projects exactly what would change;
* an **apply** that goes through the EXISTING durable, conditional store or
  engine API - never a new write path, never raw SQL against authority tables;
* a **verify** that re-reads durable state instead of trusting the apply result.

Hard invariants enforced by :func:`validate_catalog`:

* a FORBIDDEN playbook has no ``apply`` at all, so it cannot be executed even
  by mistake; naming it is how a proposal is *refused* rather than ignored;
* an AUTO playbook must be idempotent and must change state only in the
  fail-closed direction (reclaim what is provably dead);
* no playbook may execute a capability, resume a task, or run a goal.

Maintenance never re-executes work.  Resuming a task or re-running a goal is
an operator/engine decision, and anything it triggers re-enters the ordinary
authorization path.
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from arion.maintenance.models import (
    BlastRadius,
    MaintenanceError,
    RepairRefused,
    RepairTier,
    Reversibility,
    bound_text,
)
from arion.maintenance.policy import MaintenancePolicy
from arion.resource_identifiers import present_resource
from arion.state.locks import GOAL_RUN_RESOURCE_KIND
from arion.state.models import TASK_TERMINAL_STATUSES
from arion.state.scheduler_work import SchedulerStateError, SchedulerWorkStatus


# --------------------------------------------------------------------------- #
# context and results
# --------------------------------------------------------------------------- #


@dataclass
class RepairContext:
    """Everything one playbook invocation may touch.

    ``shadow`` marks a rehearsal on a disposable copy of the database: the same
    code path runs, but against a copy, so there is no "rehearsal
    implementation" that could drift from the real one.
    """

    storage: Any
    now: str
    policy: MaintenancePolicy
    params: dict[str, Any] = field(default_factory=dict)
    engine: Any | None = None
    memory: Any | None = None
    cognition: Any | None = None
    webhook_worker: Any | None = None
    webhook_config: Any | None = None
    db_path: str | None = None
    authorized_by: str | None = None
    shadow: bool = False

    def param(self, name: str) -> Any:
        if name not in self.params:
            raise MaintenanceError(f"missing required repair parameter: {name}")
        return self.params[name]


@dataclass(frozen=True)
class DryRunResult:
    """Read-only projection of one repair's effect."""

    would_change: bool
    reason: str
    planned: tuple[dict[str, Any], ...] = ()
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "would_change": self.would_change,
            "reason": bound_text(self.reason, 300),
            "planned": [dict(p) for p in self.planned],
            "detail": dict(self.detail),
        }


@dataclass(frozen=True)
class ApplyResult:
    """What one repair actually changed (identifiers only)."""

    changed: tuple[dict[str, Any], ...]
    reason: str = ""
    undo: dict[str, Any] = field(default_factory=dict)
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "changed": [dict(c) for c in self.changed],
            "reason": bound_text(self.reason, 300),
            "detail": dict(self.detail),
        }


@dataclass(frozen=True)
class VerificationResult:
    """Fresh-read verification of a repair's postcondition."""

    verified: bool
    reason: str
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "verified": self.verified,
            "reason": bound_text(self.reason, 300),
            "detail": dict(self.detail),
        }


@dataclass(frozen=True)
class CompensationResult:
    """Outcome of a compensating transition after a failed repair."""

    compensated: bool
    reason: str
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "compensated": self.compensated,
            "reason": bound_text(self.reason, 300),
            "detail": dict(self.detail),
        }


@dataclass(frozen=True)
class Playbook:
    """One declared, bounded repair."""

    playbook_id: str
    title: str
    addresses: frozenset[str]
    tier: RepairTier
    reversibility: Reversibility
    blast_radius: BlastRadius
    idempotent: bool
    guidance: str
    preconditions: tuple[str, ...] = ()
    dry_run: Callable[[RepairContext], DryRunResult] | None = None
    apply: Callable[[RepairContext], ApplyResult] | None = None
    verify: Callable[[RepairContext], VerificationResult] | None = None
    compensate: Callable[[RepairContext], CompensationResult] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "playbook_id": self.playbook_id,
            "title": self.title,
            "addresses": sorted(self.addresses),
            "tier": self.tier.value,
            "reversibility": self.reversibility.value,
            "blast_radius": self.blast_radius.value,
            "idempotent": self.idempotent,
            "guidance": self.guidance,
            "preconditions": list(self.preconditions),
            "has_apply": self.apply is not None,
            "has_compensation": self.compensate is not None,
        }

    def invoke_apply(self, ctx: RepairContext) -> ApplyResult:
        if self.apply is None:
            raise RepairRefused(
                f"playbook {self.playbook_id} ({self.tier.value}) has no executable "
                "form; it is guidance or a named refusal"
            )
        return self.apply(ctx)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def _presented(kind: str | None, resource: str | None) -> dict[str, Any]:
    presentation = present_resource(kind, resource)
    return {
        "resource_kind": kind,
        "resource": presentation.display,
        "resource_fingerprint": presentation.fingerprint,
    }


def _find_public_lock(ctx: RepairContext, lock_id: str) -> Any | None:
    for lock in ctx.storage.list():
        if lock.lock_id == lock_id:
            return lock
    return None


def _find_internal_lock(ctx: RepairContext, lock_id: str) -> Any | None:
    for lock in ctx.storage.list(resource_kind=GOAL_RUN_RESOURCE_KIND):
        if lock.lock_id == lock_id:
            return lock
    return None


# --------------------------------------------------------------------------- #
# AUTO tier: reclaim what is provably dead (idempotent, fail-closed)
# --------------------------------------------------------------------------- #


def _lock_dry_run(ctx: RepairContext) -> DryRunResult:
    lock = _find_public_lock(ctx, str(ctx.param("lock_id")))
    if lock is None:
        return DryRunResult(False, "lock no longer exists (idempotent no-op)")
    if lock.expires_at > ctx.now:
        return DryRunResult(False, f"lease still valid until {lock.expires_at}")
    return DryRunResult(
        True, "expired mutation lock would be reclaimed",
        planned=({
            "lock_id": lock.lock_id, "owner_id": lock.owner_id,
            "expires_at": lock.expires_at,
            **_presented(lock.resource_kind, lock.resource),
        },),
    )


def _lock_apply(ctx: RepairContext) -> ApplyResult:
    lock = _find_public_lock(ctx, str(ctx.param("lock_id")))
    if lock is None:
        return ApplyResult((), "lock already gone (idempotent no-op)")
    if lock.expires_at > ctx.now:
        return ApplyResult((), f"lease was renewed before apply (expires {lock.expires_at})")
    reclaimed = ctx.storage.reclaim_expired(
        now=ctx.now, resource_kind=lock.resource_kind, resource=lock.resource)
    changed = tuple({"lock_id": lock_id} for lock_id in reclaimed)
    return ApplyResult(changed, "expired lock reclaimed", detail={
        "reclaimed": list(reclaimed)})


def _lock_verify(ctx: RepairContext) -> VerificationResult:
    lock = _find_public_lock(ctx, str(ctx.param("lock_id")))
    if lock is None:
        return VerificationResult(True, "lock row is gone")
    if lock.expires_at > ctx.now:
        return VerificationResult(True, "a live lock now holds the resource")
    return VerificationResult(False, "lock is still present and expired")


def _waiter_dry_run(ctx: RepairContext) -> DryRunResult:
    waiter = ctx.storage.get_waiter(str(ctx.param("waiter_id")))
    if waiter is None:
        return DryRunResult(False, "waiter no longer exists")
    if waiter.status.value != "queued":
        return DryRunResult(False, f"waiter is already {waiter.status.value}")
    if waiter.deadline > ctx.now:
        return DryRunResult(False, f"waiter deadline {waiter.deadline} has not passed")
    return DryRunResult(
        True, "overdue waiter would be marked timed_out",
        planned=({
            "waiter_id": waiter.waiter_id, "task_id": waiter.task_id,
            "deadline": waiter.deadline,
            **_presented(waiter.resource_kind, waiter.resource),
        },),
    )


def _waiter_apply(ctx: RepairContext) -> ApplyResult:
    waiter_id = str(ctx.param("waiter_id"))
    changed = ctx.storage.dequeue_waiter(waiter_id, status="timed_out")
    if not changed:
        return ApplyResult((), "waiter was no longer queued (idempotent no-op)")
    return ApplyResult(({"waiter_id": waiter_id, "status": "timed_out"},),
                       "overdue waiter marked timed_out")


def _waiter_verify(ctx: RepairContext) -> VerificationResult:
    waiter = ctx.storage.get_waiter(str(ctx.param("waiter_id")))
    if waiter is None:
        return VerificationResult(True, "waiter row is gone")
    if waiter.status.value != "queued":
        return VerificationResult(True, f"waiter is {waiter.status.value}")
    return VerificationResult(False, "waiter is still queued")


def _work_dry_run(ctx: RepairContext) -> DryRunResult:
    row = ctx.storage.get_work(str(ctx.param("work_id")))
    if row is None:
        return DryRunResult(False, "work row no longer exists")
    if row.status is not SchedulerWorkStatus.RUNNING:
        return DryRunResult(False, f"work row is {row.status.value}, not RUNNING")
    if row.lease_expires_at is None or row.lease_expires_at > ctx.now:
        return DryRunResult(False, "worker lease is still valid")
    return DryRunResult(
        True, "expired RUNNING lease would be reclaimed to ABANDONED",
        planned=({
            "work_id": row.work_id, "task_id": row.task_id,
            "scheduler_id": row.scheduler_id, "worker_id": row.worker_id,
            "lease_expires_at": row.lease_expires_at,
        },),
    )


def _work_apply(ctx: RepairContext) -> ApplyResult:
    work_id = str(ctx.param("work_id"))
    try:
        row = ctx.storage.reclaim_work(work_id, now=ctx.now)
    except SchedulerStateError as exc:
        return ApplyResult((), f"reclaim refused by the store: {bound_text(exc, 200)}")
    return ApplyResult(({"work_id": row.work_id, "status": row.status.value},),
                       "expired worker lease reclaimed to ABANDONED")


def _work_verify(ctx: RepairContext) -> VerificationResult:
    row = ctx.storage.get_work(str(ctx.param("work_id")))
    if row is None:
        return VerificationResult(True, "work row is gone")
    if row.status is not SchedulerWorkStatus.RUNNING:
        return VerificationResult(True, f"work row is {row.status.value}")
    if row.lease_expires_at is not None and row.lease_expires_at > ctx.now:
        return VerificationResult(True, "a live lease now holds the row")
    return VerificationResult(False, "work row is still RUNNING with an expired lease")


def _dead_queue_rows(ctx: RepairContext, scheduler_id: str) -> list[Any]:
    rows = ctx.storage.list_work(status=SchedulerWorkStatus.QUEUED,
                                 scheduler_id=scheduler_id)
    if ctx.storage.scheduler_registration_live(scheduler_id, now=ctx.now):
        return []
    return rows


def _dead_queue_dry_run(ctx: RepairContext) -> DryRunResult:
    scheduler_id = str(ctx.param("scheduler_id"))
    rows = _dead_queue_rows(ctx, scheduler_id)
    if not rows:
        return DryRunResult(False, "no queued work for a scheduler with no live registration")
    # The store API is atomic over EVERY dead scheduler's queue, so the dry run
    # enumerates the complete set rather than only the motivating scheduler.
    others = [
        row for row in ctx.storage.list_work(status=SchedulerWorkStatus.QUEUED)
        if row.scheduler_id != scheduler_id
        and not ctx.storage.scheduler_registration_live(row.scheduler_id, now=ctx.now)
    ]
    return DryRunResult(
        True, f"{len(rows)} queued row(s) of dead scheduler {scheduler_id} would be ABANDONED",
        planned=tuple({
            "work_id": row.work_id, "task_id": row.task_id,
            "scheduler_id": row.scheduler_id,
        } for row in rows[:20]),
        detail={"also_affected_other_dead_schedulers": len(others)},
    )


def _dead_queue_apply(ctx: RepairContext) -> ApplyResult:
    scheduler_id = str(ctx.param("scheduler_id"))
    if not _dead_queue_rows(ctx, scheduler_id):
        return ApplyResult((), "queue already drained (idempotent no-op)")
    # A sentinel id that no scheduler can own: the store excludes the caller's
    # own rows, and every row it touches belongs to a scheduler with no live
    # registration - checked inside the store's own transaction.
    abandoned = ctx.storage.abandon_foreign_queued(
        scheduler_id="arion:maintenance-reclaim", now=ctx.now)
    return ApplyResult(({"scheduler_id": scheduler_id, "abandoned": abandoned},),
                       "dead scheduler queue abandoned",
                       detail={"abandoned_total": abandoned})


def _dead_queue_verify(ctx: RepairContext) -> VerificationResult:
    scheduler_id = str(ctx.param("scheduler_id"))
    remaining = ctx.storage.list_work(status=SchedulerWorkStatus.QUEUED,
                                      scheduler_id=scheduler_id)
    if not remaining:
        return VerificationResult(True, "no queued rows remain for the dead scheduler")
    return VerificationResult(False, f"{len(remaining)} queued row(s) remain")


def _goal_lease_dry_run(ctx: RepairContext) -> DryRunResult:
    lock = _find_internal_lock(ctx, str(ctx.param("lock_id")))
    if lock is None:
        return DryRunResult(False, "goal-run lease no longer exists (idempotent no-op)")
    if lock.expires_at > ctx.now:
        return DryRunResult(False, f"lease still valid until {lock.expires_at}")
    return DryRunResult(
        True, "expired per-goal run lease would be reclaimed",
        planned=({"lock_id": lock.lock_id, "goal_id": lock.resource,
                  "owner_id": lock.owner_id, "expires_at": lock.expires_at},),
    )


def _goal_lease_apply(ctx: RepairContext) -> ApplyResult:
    lock = _find_internal_lock(ctx, str(ctx.param("lock_id")))
    if lock is None:
        return ApplyResult((), "goal-run lease already gone (idempotent no-op)")
    if lock.expires_at > ctx.now:
        return ApplyResult((), "lease was renewed before apply")
    reclaimed = ctx.storage.reclaim_expired(
        now=ctx.now, resource_kind=GOAL_RUN_RESOURCE_KIND, resource=lock.resource)
    return ApplyResult(tuple({"lock_id": lid} for lid in reclaimed),
                       "expired per-goal run lease reclaimed")


def _goal_lease_verify(ctx: RepairContext) -> VerificationResult:
    lock = _find_internal_lock(ctx, str(ctx.param("lock_id")))
    if lock is None:
        return VerificationResult(True, "goal-run lease row is gone")
    if lock.expires_at > ctx.now:
        return VerificationResult(True, "a live goal-run lease now exists")
    return VerificationResult(False, "goal-run lease is still present and expired")


def _delivery_claim_dry_run(ctx: RepairContext) -> DryRunResult:
    delivery = ctx.storage.get_webhook_delivery(str(ctx.param("delivery_id")))
    if delivery is None:
        return DryRunResult(False, "delivery row no longer exists")
    if delivery.status.value != "delivering":
        return DryRunResult(False, f"delivery is {delivery.status.value}, not delivering")
    if delivery.lease_expires_at is None or delivery.lease_expires_at > ctx.now:
        return DryRunResult(False, "claim lease is still valid")
    stale = [
        row for row in ctx.storage.list_webhook_deliveries(limit=1000)
        if row.status.value == "delivering"
        and row.lease_expires_at is not None and row.lease_expires_at <= ctx.now
    ]
    return DryRunResult(
        True, "expired delivery claim(s) would return to PENDING",
        planned=tuple({"delivery_id": row.delivery_id,
                       "lease_expires_at": row.lease_expires_at} for row in stale[:20]),
        detail={"stale_claim_total": len(stale)},
    )


def _delivery_claim_apply(ctx: RepairContext) -> ApplyResult:
    reclaimed = ctx.storage.reclaim_stale_webhook_deliveries(now=ctx.now)
    return ApplyResult(tuple({"delivery_id": did} for did in reclaimed),
                       "expired delivery claim(s) reclaimed to PENDING",
                       detail={"reclaimed": list(reclaimed)})


def _delivery_claim_verify(ctx: RepairContext) -> VerificationResult:
    delivery = ctx.storage.get_webhook_delivery(str(ctx.param("delivery_id")))
    if delivery is None:
        return VerificationResult(True, "delivery row is gone")
    if delivery.status.value != "delivering":
        return VerificationResult(True, f"delivery is {delivery.status.value}")
    return VerificationResult(False, "delivery is still claimed")


def _stale_approval_candidates(ctx: RepairContext) -> list[dict[str, Any]] | None:
    """PENDING approvals older than the configured TTL (None: no TTL configured)."""
    from arion.maintenance.indicators import age_seconds

    engine = ctx.engine
    ttl = getattr(engine, "approval_ttl_seconds", None) if engine is not None else None
    if engine is None or ttl is None:
        return None
    ids = {str(i) for i in ctx.params.get("approval_ids", [])}
    candidates: list[dict[str, Any]] = []
    for request in ctx.storage.list_requests(status="pending"):
        age = age_seconds(request.created_at, ctx.now)
        if age is None or age <= float(ttl):
            continue
        if ids and request.approval_id not in ids:
            continue
        candidates.append({
            "approval_id": request.approval_id, "task_id": request.task_id,
            "step_index": request.step_index, "created_at": request.created_at,
            "age_seconds": round(age, 3),
        })
    return candidates


def _approval_expiry_dry_run(ctx: RepairContext) -> DryRunResult:
    candidates = _stale_approval_candidates(ctx)
    if candidates is None:
        return DryRunResult(False, "no approval TTL is configured; nothing to expire")
    if not candidates:
        return DryRunResult(False, "no pending approval exceeds the configured TTL")
    return DryRunResult(True, f"{len(candidates)} stale approval(s) would expire",
                        planned=tuple(candidates[:20]))


def _approval_expiry_apply(ctx: RepairContext) -> ApplyResult:
    expired = ctx.engine.expire_stale_approvals(now=ctx.now)
    return ApplyResult(tuple({"approval_id": aid} for aid in expired),
                       "stale approvals expired", detail={"expired": list(expired)})


def _approval_expiry_verify(ctx: RepairContext) -> VerificationResult:
    candidates = _stale_approval_candidates(ctx)
    if candidates is None:
        return VerificationResult(False, "the approval TTL is no longer configured")
    if not candidates:
        return VerificationResult(True, "no PENDING approval exceeds the TTL")
    return VerificationResult(
        False, f"{len(candidates)} approval(s) still exceed the TTL",
        detail={"approval_ids": [c["approval_id"] for c in candidates[:20]]})


# --------------------------------------------------------------------------- #
# POLICY tier: safe only under explicit per-playbook constraints
# --------------------------------------------------------------------------- #


def _dead_letter_dry_run(ctx: RepairContext) -> DryRunResult:
    delivery = ctx.storage.get_webhook_delivery(str(ctx.param("delivery_id")))
    if delivery is None:
        return DryRunResult(False, "delivery row no longer exists")
    if delivery.status.value not in ("failed", "dead_letter"):
        return DryRunResult(False, f"delivery is {delivery.status.value}; not retryable")
    if delivery.retry_eligible_until is None or delivery.retry_eligible_until < ctx.now:
        return DryRunResult(False, "retry horizon has passed; manual intervention required")
    return DryRunResult(
        True, "terminal delivery would be re-queued for one more attempt",
        planned=({"delivery_id": delivery.delivery_id, "attempts": delivery.attempts,
                  "retry_eligible_until": delivery.retry_eligible_until},),
    )


def _dead_letter_apply(ctx: RepairContext) -> ApplyResult:
    delivery_id = str(ctx.param("delivery_id"))
    changed = ctx.storage.manual_retry_webhook_delivery(delivery_id, now=ctx.now)
    if not changed:
        return ApplyResult((), "delivery was not eligible at apply time (no-op)")
    return ApplyResult(({"delivery_id": delivery_id, "status": "pending"},),
                       "delivery re-queued for retry")


def _dead_letter_verify(ctx: RepairContext) -> VerificationResult:
    delivery = ctx.storage.get_webhook_delivery(str(ctx.param("delivery_id")))
    if delivery is None:
        return VerificationResult(False, "delivery row disappeared")
    if delivery.status.value in ("pending", "delivering", "delivered"):
        return VerificationResult(True, f"delivery is {delivery.status.value}")
    return VerificationResult(False, f"delivery is still {delivery.status.value}")


def _wal_size(ctx: RepairContext) -> int:
    if not ctx.db_path:
        return 0
    try:
        return os.path.getsize(ctx.db_path + "-wal")
    except OSError:
        return 0


def _wal_dry_run(ctx: RepairContext) -> DryRunResult:
    size = _wal_size(ctx)
    threshold = ctx.policy.thresholds.wal_warn_bytes
    if size <= 0:
        return DryRunResult(False, "no write-ahead log to checkpoint")
    if size < threshold:
        return DryRunResult(False, f"WAL is {size} bytes; below the {int(threshold)} threshold")
    return DryRunResult(True, f"{size} bytes of WAL would be checkpointed",
                        detail={"wal_bytes": size, "mode": ctx.policy.wal_checkpoint_mode})


def _wal_apply(ctx: RepairContext) -> ApplyResult:
    if not ctx.db_path:
        raise MaintenanceError("WAL checkpoint requires a database path")
    conn = sqlite3.connect(ctx.db_path, timeout=5)
    try:
        row = conn.execute(
            f"PRAGMA wal_checkpoint({ctx.policy.wal_checkpoint_mode})").fetchone()
    finally:
        conn.close()
    busy, log_frames, checkpointed = (row or (0, 0, 0))
    return ApplyResult(
        ({"checkpointed_frames": int(checkpointed or 0)},),
        "WAL checkpoint executed",
        detail={"busy": int(busy or 0), "log_frames": int(log_frames or 0),
                "checkpointed_frames": int(checkpointed or 0),
                "mode": ctx.policy.wal_checkpoint_mode},
    )


def _wal_verify(ctx: RepairContext) -> VerificationResult:
    size = _wal_size(ctx)
    threshold = ctx.policy.thresholds.wal_warn_bytes
    if size < threshold:
        return VerificationResult(True, f"WAL is now {size} bytes",
                                  detail={"wal_bytes": size})
    return VerificationResult(False, f"WAL is still {size} bytes",
                              detail={"wal_bytes": size})


def _learning_backlog(ctx: RepairContext) -> int:
    memory = ctx.memory or getattr(ctx.engine, "memory", None)
    if memory is None or not hasattr(memory, "get_episode_by_task"):
        return 0
    backlog = 0
    for task in ctx.storage.list_tasks():
        if task.status not in TASK_TERMINAL_STATUSES:
            continue
        try:
            if memory.get_episode_by_task(task.id) is None:
                backlog += 1
        except Exception:
            continue
    return backlog


def _learning_dry_run(ctx: RepairContext) -> DryRunResult:
    if ctx.engine is None or getattr(ctx.engine, "memory", None) is None:
        return DryRunResult(False, "memory is not configured on this engine")
    backlog = _learning_backlog(ctx)
    if backlog <= 0:
        return DryRunResult(False, "no terminal task lacks an episode")
    limit = ctx.policy.learning_catchup_limit
    return DryRunResult(True, f"up to {min(backlog, limit)} episode(s) would be recorded",
                        detail={"backlog": backlog, "limit": limit})


def _learning_apply(ctx: RepairContext) -> ApplyResult:
    recorded = ctx.engine.learn_from_terminal_tasks(limit=ctx.policy.learning_catchup_limit)
    return ApplyResult(({"episodes_recorded": int(recorded)},),
                       "learning catch-up pass completed",
                       detail={"recorded": int(recorded)})


def _learning_verify(ctx: RepairContext) -> VerificationResult:
    backlog = _learning_backlog(ctx)
    if backlog < ctx.policy.thresholds.learning_backlog_warn_count:
        return VerificationResult(True, f"backlog is now {backlog}",
                                  detail={"backlog": backlog})
    return VerificationResult(False, f"backlog is still {backlog}",
                              detail={"backlog": backlog})


def _worker_running(ctx: RepairContext) -> bool | None:
    worker = ctx.webhook_worker
    if worker is None or not hasattr(worker, "health"):
        return None
    try:
        return bool(worker.health().get("running"))
    except Exception:
        return None


def _worker_dry_run(ctx: RepairContext) -> DryRunResult:
    if ctx.webhook_worker is None:
        return DryRunResult(False, "no notification worker is wired")
    running = _worker_running(ctx)
    if running is None:
        return DryRunResult(False, "worker health is unavailable")
    if running:
        return DryRunResult(False, "worker thread is already running")
    return DryRunResult(True, "the delivery worker thread would be started",
                        detail={"worker_id": getattr(ctx.webhook_worker, "worker_id", "")})


def _worker_apply(ctx: RepairContext) -> ApplyResult:
    ctx.webhook_worker.start()  # idempotent: a live thread is never restarted
    return ApplyResult(({"worker_id": getattr(ctx.webhook_worker, "worker_id", "")},),
                       "delivery worker start requested")


def _worker_verify(ctx: RepairContext) -> VerificationResult:
    running = _worker_running(ctx)
    if running:
        return VerificationResult(True, "worker thread is running")
    return VerificationResult(False, "worker thread is still not running")


def _retention_cutoff(ctx: RepairContext) -> str | None:
    days = ctx.policy.scheduler_event_retention_days
    if days is None:
        return None
    from datetime import datetime, timedelta, timezone

    dt = datetime.fromisoformat(ctx.now)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return (dt - timedelta(days=float(days))).isoformat()


def _prune_dry_run(ctx: RepairContext) -> DryRunResult:
    cutoff = _retention_cutoff(ctx)
    if cutoff is None:
        return DryRunResult(False, "no scheduler-event retention is configured")
    oldest = ctx.storage.oldest_scheduler_event()
    total = ctx.storage.scheduler_event_count()
    if oldest is None or oldest.ts >= cutoff:
        return DryRunResult(False, "no telemetry is older than the retention cutoff",
                            detail={"cutoff": cutoff, "total": total})
    return DryRunResult(True, "scheduler telemetry older than the cutoff would be pruned",
                        detail={"cutoff": cutoff, "total": total,
                                "oldest_ts": oldest.ts})


def _prune_apply(ctx: RepairContext) -> ApplyResult:
    cutoff = _retention_cutoff(ctx)
    if cutoff is None:
        raise MaintenanceError("prune requires a configured retention window")
    removed = ctx.storage.prune_scheduler_events(cutoff, batch_size=500)
    return ApplyResult(({"events_removed": int(removed)},),
                       "scheduler telemetry pruned", detail={"cutoff": cutoff,
                                                             "removed": int(removed)})


def _prune_verify(ctx: RepairContext) -> VerificationResult:
    cutoff = _retention_cutoff(ctx)
    oldest = ctx.storage.oldest_scheduler_event()
    if oldest is None or oldest.ts >= cutoff:
        return VerificationResult(True, "no telemetry older than the cutoff remains")
    return VerificationResult(False, f"oldest event {oldest.ts} precedes the cutoff")


# --------------------------------------------------------------------------- #
# HUMAN tier: proposed, never automatic
# --------------------------------------------------------------------------- #


def _recovery_dry_run(ctx: RepairContext) -> DryRunResult:
    record = ctx.storage.get_recovery(str(ctx.param("recovery_id")))
    if record is None:
        return DryRunResult(False, "recovery record no longer exists")
    if record.status.value != "required":
        return DryRunResult(False, f"recovery is already {record.status.value}")
    return DryRunResult(
        True, "the REQUIRED recovery would be acknowledged",
        planned=({"recovery_id": record.recovery_id, "task_id": record.task_id,
                  "reason": bound_text(record.reason, 200)},),
    )


def _recovery_apply(ctx: RepairContext) -> ApplyResult:
    recovery_id = str(ctx.param("recovery_id"))
    record = ctx.engine.acknowledge_recovery(
        recovery_id, actor=ctx.authorized_by or "maintenance:authorized-human")
    return ApplyResult(({"recovery_id": record.recovery_id,
                         "status": record.status.value},),
                       "recovery acknowledged by an authorized human")


def _recovery_verify(ctx: RepairContext) -> VerificationResult:
    record = ctx.storage.get_recovery(str(ctx.param("recovery_id")))
    if record is None:
        return VerificationResult(False, "recovery record disappeared")
    if record.status.value == "acknowledged":
        return VerificationResult(True, "recovery is ACKNOWLEDGED")
    return VerificationResult(False, f"recovery is still {record.status.value}")


def _pause_dry_run(ctx: RepairContext) -> DryRunResult:
    goal = ctx.storage.load_goal(str(ctx.param("goal_id")))
    if goal is None:
        return DryRunResult(False, "goal no longer exists")
    if goal.status_value != "active":
        return DryRunResult(False, f"goal is {goal.status_value}; only ACTIVE goals pause")
    return DryRunResult(True, "the goal would be PAUSED (containment)",
                        planned=({"goal_id": goal.id, "status": goal.status_value},))


def _pause_apply(ctx: RepairContext) -> ApplyResult:
    goal_id = str(ctx.param("goal_id"))
    goal = ctx.engine.goal_manager.pause(goal_id, reason="maintenance:containment")
    return ApplyResult(({"goal_id": goal.id, "status": goal.status_value},),
                       "goal paused for containment")


def _pause_verify(ctx: RepairContext) -> VerificationResult:
    goal = ctx.storage.load_goal(str(ctx.param("goal_id")))
    if goal is None:
        return VerificationResult(False, "goal disappeared")
    if goal.status_value == "paused":
        return VerificationResult(True, "goal is PAUSED")
    return VerificationResult(False, f"goal is {goal.status_value}")


def _pause_compensate(ctx: RepairContext) -> CompensationResult:
    goal_id = str(ctx.param("goal_id"))
    goal = ctx.engine.goal_manager.resume(goal_id, reason="maintenance:rollback")
    return CompensationResult(True, "goal resumed", detail={
        "goal_id": goal.id, "status": goal.status_value})


# --------------------------------------------------------------------------- #
# catalog
# --------------------------------------------------------------------------- #


def _pb(
    playbook_id: str,
    title: str,
    addresses: tuple[str, ...],
    tier: RepairTier,
    reversibility: Reversibility,
    blast_radius: BlastRadius,
    *,
    idempotent: bool,
    guidance: str,
    preconditions: tuple[str, ...] = (),
    dry_run: Callable[[RepairContext], DryRunResult] | None = None,
    apply: Callable[[RepairContext], ApplyResult] | None = None,
    verify: Callable[[RepairContext], VerificationResult] | None = None,
    compensate: Callable[[RepairContext], CompensationResult] | None = None,
) -> Playbook:
    return Playbook(
        playbook_id=playbook_id, title=title, addresses=frozenset(addresses),
        tier=tier, reversibility=reversibility, blast_radius=blast_radius,
        idempotent=idempotent, guidance=guidance, preconditions=preconditions,
        dry_run=dry_run, apply=apply, verify=verify, compensate=compensate,
    )


def _build_catalog() -> tuple[Playbook, ...]:
    return (
        # ---- AUTO: reclaim provably dead coordination rows ---------------- #
        _pb("PB-RECLAIM-EXPIRED-LOCK", "Reclaim an expired mutation lock",
            ("lock.expired_lease",), RepairTier.AUTO,
            Reversibility.IRREVERSIBLE_FAIL_CLOSED, BlastRadius.GOAL,
            idempotent=True,
            guidance="An expired lock can only mean its owner crashed or stalled; "
                     "reclaiming it un-wedges the resource without granting anything.",
            preconditions=("lock row exists and its lease has elapsed",),
            dry_run=_lock_dry_run, apply=_lock_apply, verify=_lock_verify),
        _pb("PB-RECLAIM-OVERDUE-WAITER", "Mark an overdue lock waiter timed_out",
            ("lock.waiter_overdue",), RepairTier.AUTO,
            Reversibility.IRREVERSIBLE_FAIL_CLOSED, BlastRadius.TASK,
            idempotent=True,
            guidance="An overdue waiter can never acquire; marking it timed_out "
                     "keeps the FIFO queue honest. The row is retained for audit.",
            preconditions=("waiter is queued and past its deadline",),
            dry_run=_waiter_dry_run, apply=_waiter_apply, verify=_waiter_verify),
        _pb("PB-RECLAIM-EXPIRED-WORK-LEASE", "Reclaim an expired scheduler work lease",
            ("scheduler.expired_work_lease",), RepairTier.AUTO,
            Reversibility.IRREVERSIBLE_FAIL_CLOSED, BlastRadius.TASK,
            idempotent=True,
            guidance="RUNNING -> ABANDONED for an expired lease. Abandoned work is "
                     "never re-executed by maintenance; re-running it is an operator "
                     "decision that re-enters the full authorization path.",
            preconditions=("work row is RUNNING with an elapsed lease",),
            dry_run=_work_dry_run, apply=_work_apply, verify=_work_verify),
        _pb("PB-ABANDON-DEAD-SCHEDULER-QUEUE", "Abandon a dead scheduler's queue",
            ("scheduler.dead_scheduler_queue",), RepairTier.AUTO,
            Reversibility.IRREVERSIBLE_FAIL_CLOSED, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="QUEUED rows owned by a scheduler with no live registration can "
                     "never run. The store checks liveness inside its own transaction; "
                     "the dry run enumerates every row the atomic call would touch.",
            preconditions=("target scheduler has no live registration",),
            dry_run=_dead_queue_dry_run, apply=_dead_queue_apply,
            verify=_dead_queue_verify),
        _pb("PB-RECLAIM-GOAL-RUN-LEASE", "Reclaim an expired per-goal run lease",
            ("goal_run.expired_lease",), RepairTier.AUTO,
            Reversibility.IRREVERSIBLE_FAIL_CLOSED, BlastRadius.GOAL,
            idempotent=True,
            guidance="An expired goal-run lease means its owner process is gone; "
                     "reclaiming it lets a later owned run claim the goal normally.",
            preconditions=("internal goal-run lease has elapsed",),
            dry_run=_goal_lease_dry_run, apply=_goal_lease_apply,
            verify=_goal_lease_verify),
        _pb("PB-RECLAIM-STALE-DELIVERY-CLAIM", "Reclaim an expired webhook claim",
            ("notifications.stale_delivery_claim",), RepairTier.AUTO,
            Reversibility.SELF_REVERTING, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="A delivery claimed under an elapsed lease returns to PENDING so "
                     "a live worker can claim it again. A worker that keeps dying "
                     "re-creates the fault, which the breaker then escalates.",
            preconditions=("delivery is DELIVERING with an elapsed lease",),
            dry_run=_delivery_claim_dry_run, apply=_delivery_claim_apply,
            verify=_delivery_claim_verify),
        _pb("PB-EXPIRE-STALE-APPROVALS", "Expire approvals past the configured TTL",
            ("approval.stale_pending",), RepairTier.AUTO,
            Reversibility.IRREVERSIBLE_FAIL_CLOSED, BlastRadius.TASK,
            idempotent=True,
            guidance="Only runs when an operator configured an approval TTL. Expiry is "
                     "fail-closed: a stale approval can never be granted later, and the "
                     "awaiting task needs fresh authorization.",
            preconditions=("engine.approval_ttl_seconds is configured",
                           "at least one PENDING request is older than the TTL"),
            dry_run=_approval_expiry_dry_run, apply=_approval_expiry_apply,
            verify=_approval_expiry_verify),

        # ---- POLICY: constrained automatic repairs ------------------------ #
        _pb("PB-RETRY-DEAD-LETTER-DELIVERY", "Re-queue a dead-lettered delivery",
            ("notifications.dead_letter",), RepairTier.POLICY,
            Reversibility.SELF_REVERTING, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="Re-sends a frozen, signed body to an already-authorized "
                     "destination within its retry horizon. Bounded by the per-playbook "
                     "budget; a delivery that fails again returns to dead_letter.",
            preconditions=("delivery is FAILED/DEAD_LETTER",
                           "retry horizon has not passed"),
            dry_run=_dead_letter_dry_run, apply=_dead_letter_apply,
            verify=_dead_letter_verify),
        _pb("PB-CHECKPOINT-WAL", "Checkpoint the SQLite write-ahead log",
            ("storage.wal_bloat",), RepairTier.POLICY,
            Reversibility.SELF_REVERTING, BlastRadius.SYSTEM,
            idempotent=True,
            guidance="Moves committed WAL frames into the main database file. Logical "
                     "content is unchanged; the WAL simply regrows if writes continue.",
            preconditions=("WAL size is at or above the configured threshold",),
            dry_run=_wal_dry_run, apply=_wal_apply, verify=_wal_verify),
        _pb("PB-LEARNING-CATCHUP", "Record episodes for terminal tasks",
            ("memory.learning_backlog",), RepairTier.POLICY,
            Reversibility.IRREVERSIBLE_FAIL_CLOSED, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="Runs the engine's existing idempotent catch-up pass. Memory is "
                     "informational and never authorizes; episodes are never deleted.",
            preconditions=("engine has a memory store",),
            dry_run=_learning_dry_run, apply=_learning_apply, verify=_learning_verify),
        _pb("PB-RESTART-NOTIFICATION-WORKER", "Start the webhook delivery worker",
            ("notifications.worker_down",), RepairTier.POLICY,
            Reversibility.SELF_REVERTING, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="Starts the in-process delivery thread (a no-op when it is alive). "
                     "A worker that cannot stay alive re-creates the fault; the breaker "
                     "and per-signature budget stop the restart loop.",
            preconditions=("worker is enabled and its thread is not running",),
            dry_run=_worker_dry_run, apply=_worker_apply, verify=_worker_verify),
        _pb("PB-PRUNE-SCHEDULER-EVENTS", "Prune old scheduler telemetry",
            ("storage.db_growth",), RepairTier.POLICY,
            Reversibility.IRREVERSIBLE, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="Deletes ONLY observational scheduler telemetry older than the "
                     "configured retention. The audit trail and every authority table "
                     "are never touched. Requires an explicit retention configuration.",
            preconditions=("policy.scheduler_event_retention_days is configured",),
            dry_run=_prune_dry_run, apply=_prune_apply, verify=_prune_verify),

        # ---- HUMAN: proposed, never automatic ----------------------------- #
        _pb("PB-ACKNOWLEDGE-RECOVERY", "Acknowledge a REQUIRED mutation recovery",
            ("recovery.unacknowledged",), RepairTier.HUMAN,
            Reversibility.IRREVERSIBLE, BlastRadius.GOAL,
            idempotent=False,
            guidance="Records that a human has handled the uncertain mutation. It is a "
                     "gate, never an authorization: the next mutation still needs its "
                     "own approval.",
            preconditions=("recovery is REQUIRED",),
            dry_run=_recovery_dry_run, apply=_recovery_apply, verify=_recovery_verify),
        _pb("PB-PAUSE-GOAL", "Pause a goal (containment)",
            ("scheduler.failure_burst", "task.stuck_running",
             "scheduler.queue_starvation"), RepairTier.HUMAN,
            Reversibility.COMPENSATABLE, BlastRadius.GOAL,
            idempotent=True,
            guidance="Containment, not repair: stops new capability starts while a "
                     "human investigates. Reversible by resuming the goal.",
            preconditions=("goal is ACTIVE",),
            dry_run=_pause_dry_run, apply=_pause_apply, verify=_pause_verify,
            compensate=_pause_compensate),
        _pb("PB-RECHECK-GOAL-BLOCKERS", "Re-check a goal's blockers",
            ("goal.stale_lock_blocker",), RepairTier.HUMAN,
            Reversibility.IRREVERSIBLE, BlastRadius.GOAL,
            idempotent=True,
            guidance="Normally unnecessary: the next owned goal run re-checks blockers "
                     "itself. Provided for an operator who wants to clear a stale "
                     "blocker without running the goal.",
            preconditions=("goal is BLOCKED",)),
        _pb("PB-RESUME-STUCK-TASK", "Resume a stuck task (operator action)",
            ("task.stuck_running",), RepairTier.HUMAN,
            Reversibility.IRREVERSIBLE, BlastRadius.TASK,
            idempotent=False,
            guidance="Maintenance never re-runs tasks. Use `arion resume <task_id>`; "
                     "every step it executes re-enters live authorization.",
            preconditions=("operator decides the task may resume",)),
        _pb("PB-RECONFIGURE-APPROVAL-TTL", "Configure an approval expiry TTL",
            ("approval.expiry_policy_missing",), RepairTier.HUMAN,
            Reversibility.IRREVERSIBLE, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="Set `approval_ttl_seconds` on the engine so stale approvals "
                     "expire deterministically instead of pending forever.",
            preconditions=("operator chooses a TTL",)),
        _pb("PB-REGISTER-CAPABILITY", "Register or reconfigure a missing capability",
            ("goal.blocked_missing_capability",), RepairTier.HUMAN,
            Reversibility.IRREVERSIBLE, BlastRadius.GOAL,
            idempotent=False,
            guidance="A goal blocked on an unregistered capability needs a code or "
                     "composition change. Never worked around by widening policy.",
            preconditions=("operator decides which capability to add",)),
        _pb("PB-RECONFIGURE-SCHEDULER", "Reconfigure scheduler policy",
            ("config.scheduler_infeasible", "scheduler.queue_starvation"),
            RepairTier.HUMAN, Reversibility.IRREVERSIBLE, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="Weights, reservations, ceilings and global capacity are operator "
                     "policy. Maintenance never changes them.",
            preconditions=("operator chooses the new configuration",)),
        _pb("PB-RECONFIGURE-PROVIDER", "Reconfigure the model provider",
            ("model.provider_error",), RepairTier.HUMAN,
            Reversibility.IRREVERSIBLE, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="Credentials, endpoint and model name are operator configuration "
                     "(ARION_LLM_*). Maintenance never reads or writes credentials.",
            preconditions=("operator supplies valid provider configuration",)),
        _pb("PB-INVESTIGATE-DEPENDENCY", "Investigate an external dependency",
            ("events.sink_failure", "notifications.delivery_backlog",
             "storage.integrity_failed"), RepairTier.HUMAN,
            Reversibility.IRREVERSIBLE, BlastRadius.SUBSYSTEM,
            idempotent=True,
            guidance="Inspect the dependency (filesystem, receiver, storage medium). "
                     "Storage corruption in particular must never be 'repaired' "
                     "automatically: restore from a verified backup.",
            preconditions=("operator investigates",)),
        _pb("PB-FIX-INVARIANT-VIOLATION", "Fix an internal invariant violation",
            ("scheduler.orphan_work_row", "scheduler.terminal_task_live_work",
             "approval.orphan_awaiting_task", "task.revision_zero",
             "config.planner_contract_violated", "goal.planner_contract_blocked"),
            RepairTier.HUMAN, Reversibility.IRREVERSIBLE, BlastRadius.SYSTEM,
            idempotent=False,
            guidance="A logic fault: the system's model of its own state is wrong. "
                     "Needs a code fix and a regression test, never an automatic patch.",
            preconditions=("engineer diagnoses the invariant breach",)),
        _pb("PB-REPAIR-MAINTENANCE-SELF", "Repair the maintenance subsystem",
            ("maintenance.probe_failed", "maintenance.detector_failed",
             "maintenance.inflight_repair", "maintenance.breaker_open",
             "maintenance.pending_authorization"), RepairTier.HUMAN,
            Reversibility.IRREVERSIBLE, BlastRadius.SYSTEM,
            idempotent=False,
            guidance="Self-reference guard: a subsystem that can repair its own "
                     "diagnostics can hide its own faults. Escalate to a human.",
            preconditions=("engineer investigates the maintenance subsystem",)),

        # ---- FORBIDDEN: named so that a proposal is refused, not ignored --- #
        _pb("PB-FORBIDDEN-RELAX-AUTHORIZATION",
            "Widen scopes, boundaries or approvals (never)",
            ("*",), RepairTier.FORBIDDEN, Reversibility.IRREVERSIBLE,
            BlastRadius.SYSTEM, idempotent=False,
            guidance="Refused. Authorization is decided only by the live policy and "
                     "the approval queue; maintenance cannot widen it."),
        _pb("PB-FORBIDDEN-DISABLE-SECURITY-CONTROL",
            "Disable a security control (never)",
            ("*",), RepairTier.FORBIDDEN, Reversibility.IRREVERSIBLE,
            BlastRadius.SYSTEM, idempotent=False,
            guidance="Refused. Fail-closed checks, approval gates, audit and recovery "
                     "gates may never be disabled to make a fault disappear."),
        _pb("PB-FORBIDDEN-SHELL-COMMAND", "Run a shell or system command (never)",
            ("*",), RepairTier.FORBIDDEN, Reversibility.IRREVERSIBLE,
            BlastRadius.SYSTEM, idempotent=False,
            guidance="Refused. Arion's core executes no shell and no subprocess, and "
                     "maintenance does not reintroduce one."),
        _pb("PB-FORBIDDEN-PRIVILEGE-ESCALATION", "Escalate privileges (never)",
            ("*",), RepairTier.FORBIDDEN, Reversibility.IRREVERSIBLE,
            BlastRadius.SYSTEM, idempotent=False,
            guidance="Refused. Maintenance runs with exactly the authority it already "
                     "has and never requests more."),
        _pb("PB-FORBIDDEN-DELETE-AUDIT-HISTORY", "Delete audit history (never)",
            ("*",), RepairTier.FORBIDDEN, Reversibility.IRREVERSIBLE,
            BlastRadius.SYSTEM, idempotent=False,
            guidance="Refused. The audit trail is append-only; only the explicitly "
                     "configured telemetry retention may prune scheduler events."),
        _pb("PB-FORBIDDEN-PROCESS-CONTROL", "Kill or restart a process (never)",
            ("*",), RepairTier.FORBIDDEN, Reversibility.IRREVERSIBLE,
            BlastRadius.SYSTEM, idempotent=False,
            guidance="Refused. Process lifecycle is outside the maintenance boundary."),
        _pb("PB-FORBIDDEN-RESTORE-LIVE-DATABASE",
            "Restore a live database from backup (never)",
            ("*",), RepairTier.FORBIDDEN, Reversibility.IRREVERSIBLE,
            BlastRadius.SYSTEM, idempotent=False,
            guidance="Refused. A file-level restore over a live database would clobber "
                     "concurrent commits. Recovery is a human operation on a quiesced "
                     "system."),
        _pb("PB-FORBIDDEN-REEXECUTE-WORK", "Re-execute tasks, goals or work (never)",
            ("*",), RepairTier.FORBIDDEN, Reversibility.IRREVERSIBLE,
            BlastRadius.SYSTEM, idempotent=False,
            guidance="Refused. Maintenance never resumes a task or runs a goal; "
                     "re-execution re-enters the ordinary authorization path under an "
                     "operator's control."),
    )


def validate_catalog(catalog: tuple[Playbook, ...]) -> None:
    """Fail closed on a catalog that could violate the repair contract."""
    seen: set[str] = set()
    for playbook in catalog:
        if not playbook.playbook_id or not playbook.playbook_id.startswith("PB-"):
            raise MaintenanceError(
                f"playbook id must start with 'PB-': {playbook.playbook_id!r}")
        if playbook.playbook_id in seen:
            raise MaintenanceError(f"duplicate playbook id: {playbook.playbook_id}")
        seen.add(playbook.playbook_id)
        if not playbook.addresses:
            raise MaintenanceError(f"{playbook.playbook_id} addresses no signature")
        if not playbook.guidance.strip():
            raise MaintenanceError(f"{playbook.playbook_id} must carry guidance")
        if playbook.tier is RepairTier.FORBIDDEN:
            if playbook.apply is not None or playbook.dry_run is not None:
                raise MaintenanceError(
                    f"forbidden playbook {playbook.playbook_id} must have no executable form")
            continue
        if playbook.reversibility is Reversibility.COMPENSATABLE:
            if playbook.compensate is None:
                raise MaintenanceError(
                    f"{playbook.playbook_id} declares COMPENSATABLE without a compensation")
        elif playbook.compensate is not None:
            raise MaintenanceError(
                f"{playbook.playbook_id} declares a compensation but is "
                f"{playbook.reversibility.value}")
        if playbook.tier in (RepairTier.AUTO, RepairTier.POLICY):
            if playbook.apply is None or playbook.dry_run is None or playbook.verify is None:
                raise MaintenanceError(
                    f"automatic playbook {playbook.playbook_id} must declare dry_run, "
                    "apply and verify")
            if not playbook.idempotent:
                raise MaintenanceError(
                    f"automatic playbook {playbook.playbook_id} must be idempotent")
        if playbook.tier is RepairTier.AUTO and playbook.reversibility not in (
                Reversibility.SELF_REVERTING, Reversibility.IRREVERSIBLE_FAIL_CLOSED):
            raise MaintenanceError(
                f"auto playbook {playbook.playbook_id} must be self-reverting or "
                "irreversible-fail-closed")


DEFAULT_PLAYBOOKS: tuple[Playbook, ...] = _build_catalog()
validate_catalog(DEFAULT_PLAYBOOKS)

PLAYBOOKS_BY_ID: Mapping[str, Playbook] = {p.playbook_id: p for p in DEFAULT_PLAYBOOKS}

#: Signature -> playbook ids that address it (forbidden entries use "*").
PLAYBOOKS_BY_SIGNATURE: dict[str, tuple[str, ...]] = {}
for _playbook in DEFAULT_PLAYBOOKS:
    for _signature in _playbook.addresses:
        PLAYBOOKS_BY_SIGNATURE.setdefault(_signature, ())
        PLAYBOOKS_BY_SIGNATURE[_signature] += (_playbook.playbook_id,)

#: Playbooks whose effect touches process or system state beyond coordination.
FORBIDDEN_PLAYBOOK_IDS = frozenset(
    p.playbook_id for p in DEFAULT_PLAYBOOKS if p.tier is RepairTier.FORBIDDEN)


def catalog_tiers() -> dict[str, RepairTier]:
    """playbook id -> tier, for policy validation."""
    return {p.playbook_id: p.tier for p in DEFAULT_PLAYBOOKS}


def playbooks_for_signature(signature: str) -> tuple[Playbook, ...]:
    ids = PLAYBOOKS_BY_SIGNATURE.get(signature, ())
    return tuple(PLAYBOOKS_BY_ID[pid] for pid in ids)


def get_playbook(playbook_id: str) -> Playbook:
    playbook = PLAYBOOKS_BY_ID.get(playbook_id)
    if playbook is None:
        raise RepairRefused(f"unknown playbook: {playbook_id!r} (closed catalog)")
    return playbook
