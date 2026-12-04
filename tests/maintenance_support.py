"""Shared fault-injection helpers for the self-maintenance tests (ADR-TBD (Agent 8)).

Faults are injected as REAL durable rows in a temporary SQLite database - the
same shape production code writes - so the probes, detectors, playbooks and
guards are exercised against the real store, never against mocks.  Raw SQL is
used only to *create* the fault (test-only); the subsystem itself never uses
raw SQL against an authority table.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from arion.maintenance import (
    MaintenancePolicy,
    MaintenanceSupervisor,
    ProbeContext,
    SQLiteMaintenanceStore,
)
from arion.maintenance.playbooks import DEFAULT_PLAYBOOKS
from arion.state.locks import GOAL_RUN_RESOURCE_KIND
from arion.observability.events import AuditEvent
from arion.state.approvals import ApprovalRequest, ApprovalStatus
from arion.state.models import Goal, PlanStep, StepStatus, Task, TaskStatus
from arion.state.recovery import MutationRecovery, RecoveryStatus
from arion.state.store import SQLiteStorage

FS_KIND = "filesystem:path"
NOW = "2026-12-03T12:00:00+00:00"

#: Every playbook that is eligible for automatic application in the benchmark.
ALL_AUTO = frozenset(p.playbook_id for p in DEFAULT_PLAYBOOKS
                     if p.tier.value == "auto")
ALL_POLICY = frozenset(p.playbook_id for p in DEFAULT_PLAYBOOKS
                       if p.tier.value == "policy")


def plus(now: str, seconds: float) -> str:
    dt = datetime.fromisoformat(now)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return (dt + timedelta(seconds=seconds)).astimezone(timezone.utc).isoformat()


def uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def new_db(tmp_path: Path, name: str = "arion.db") -> str:
    return str(tmp_path / name)


# --------------------------------------------------------------------------- #
# fault injectors
# --------------------------------------------------------------------------- #


def inject_expired_lock(storage: SQLiteStorage, *, now: str = NOW,
                        resource: str = "docs/design.md",
                        owner: str = "worker:dead") -> str:
    lock = storage.acquire(
        resource_kind=FS_KIND, resource=resource, capability="filesystem.write",
        action="write", owner_id=owner, lease_seconds=0.0, now=now)
    return lock.lock_id


def inject_live_lock(storage: SQLiteStorage, *, now: str = NOW,
                     resource: str = "docs/live.md") -> str:
    lock = storage.acquire(
        resource_kind=FS_KIND, resource=resource, capability="filesystem.write",
        action="write", owner_id="worker:live", lease_seconds=3600.0, now=now)
    return lock.lock_id


def inject_overdue_waiter(storage: SQLiteStorage, *, now: str = NOW,
                          deadline: str | None = None) -> str:
    waiter = storage.enqueue_waiter(
        resource_kind=FS_KIND, resource="docs/design.md", task_id=uid("task"),
        goal_id=None, step_index=0,
        deadline=deadline or plus(now, -30), now=plus(now, -60))
    return waiter.waiter_id


def inject_expired_work_lease(storage: SQLiteStorage, *, now: str = NOW,
                              task_id: str | None = None) -> str:
    row = storage.create(task_id=task_id or uid("task"), goal_id=None,
                         step_index=0, scheduler_id="sched-live", now=plus(now, -120))
    storage.mark_running(row.work_id, worker_id="worker:dead",
                         lease_seconds=0.0, now=plus(now, -60))
    return row.work_id


def inject_dead_scheduler_queue(storage: SQLiteStorage, *, now: str = NOW,
                                scheduler_id: str = "sched-dead",
                                rows: int = 2) -> list[str]:
    ids = []
    for _ in range(rows):
        row = storage.create(task_id=uid("task"), goal_id=None, step_index=0,
                             scheduler_id=scheduler_id, now=plus(now, -120))
        ids.append(row.work_id)
    return ids


def inject_goal_run_lease(storage: SQLiteStorage, *, now: str = NOW,
                          goal_id: str | None = None) -> str:
    lock = storage.acquire(
        resource_kind=GOAL_RUN_RESOURCE_KIND, resource=goal_id or uid("goal"),
        capability="goal.run", action="claim", owner_id="process:dead",
        lease_seconds=0.0, now=now)
    return lock.lock_id


def inject_delivery(storage: SQLiteStorage, *, now: str = NOW, status: str,
                    lease_expires_at: str | None = None,
                    retry_eligible_until: str | None = None,
                    attempts: int = 0, created_at: str | None = None) -> str:
    delivery_id = uid("whd")
    created = created_at or plus(now, -600)
    storage._conn.execute(
        "INSERT INTO webhook_deliveries (delivery_id, subscription_id, event_id, "
        "event_kind, occurred_at, sequence, secret_version, body_bytes, url, status, "
        "attempts, next_attempt_at, lease_owner, lease_expires_at, last_error, "
        "retry_eligible_until, created_at, updated_at, completed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (delivery_id, uid("sub"), uid("evt"), "approval.requested", created,
         int(uuid.uuid4().int % 1_000_000_000), 1, b"{}", "https://example.invalid/hook",
         status, attempts, created, "worker:dead" if lease_expires_at else None,
         lease_expires_at, "receiver refused" if status in ("failed", "dead_letter") else None,
         retry_eligible_until, created, created,
         created if status in ("delivered", "dead_letter", "failed", "cancelled") else None),
    )
    storage._conn.commit()
    return delivery_id


def inject_stale_delivery_claim(storage: SQLiteStorage, *, now: str = NOW) -> str:
    return inject_delivery(storage, now=now, status="delivering",
                           lease_expires_at=plus(now, -30))


def inject_dead_letter(storage: SQLiteStorage, *, now: str = NOW,
                       retryable: bool = True) -> str:
    return inject_delivery(
        storage, now=now, status="dead_letter", attempts=5,
        retry_eligible_until=plus(now, 3600) if retryable else plus(now, -1))


def inject_pending_delivery(storage: SQLiteStorage, *, now: str = NOW,
                            age_seconds: float = 7200) -> str:
    return inject_delivery(storage, now=now, status="pending",
                           created_at=plus(now, -age_seconds))


def inject_task(storage: SQLiteStorage, *, now: str = NOW,
                status: TaskStatus = TaskStatus.RUNNING,
                updated_at: str | None = None, task_id: str | None = None,
                goal_id: str | None = None, steps: list[PlanStep] | None = None,
                revision: int | None = None) -> str:
    task = Task(
        id=task_id or uid("task"), goal_id=goal_id or uid("goal"),
        description="fault-injected task", status=status,
        steps=steps if steps is not None else [PlanStep(
            index=0, intent="read", capability="filesystem.read", action="read",
            scope="filesystem:read", params={"path": "README.md"},
            status=StepStatus.PENDING)],
        created_at=plus(now, -3600), updated_at=updated_at or now,
    )
    storage.save_task(task)
    # save_task stamps updated_at with the wall clock; a fault-injected row
    # needs the deterministic timestamp the scenario asks for.
    storage._conn.execute(
        "UPDATE tasks SET updated_at=?, revision=? WHERE id=?",
        (updated_at or now, task.revision if revision is None else revision, task.id))
    storage._conn.commit()
    return task.id


def inject_goal(storage: SQLiteStorage, *, now: str = NOW,
                blockers: list[dict[str, Any]] | None = None,
                status: str = "active", goal_id: str | None = None) -> str:
    goal = Goal(id=goal_id or uid("goal"), description="fault-injected goal",
                source="test", status=status, blockers=blockers or [],
                created_at=plus(now, -3600), updated_at=now)
    storage.save_goal(goal)
    return goal.id


def inject_recovery(storage: SQLiteStorage, *, now: str = NOW) -> str:
    record = MutationRecovery(
        recovery_id=uid("rec"), task_id=uid("task"), goal_id=None, step_index=0,
        capability="filesystem.write", action="write", resource="docs/design.md",
        reason="mutation outcome uncertain", status=RecoveryStatus.REQUIRED,
        created_at=plus(now, -600))
    storage.create_recovery(record)
    return record.recovery_id


def inject_pending_approval(storage: SQLiteStorage, *, now: str = NOW,
                            age_seconds: float = 7200,
                            task_id: str | None = None,
                            step_index: int = 0) -> str:
    created = plus(now, -age_seconds)
    request = ApprovalRequest(
        approval_id=uid("apr"), task_id=task_id or uid("task"),
        step_index=step_index, goal_id=None, capability="filesystem.write",
        action="write", scope="filesystem:write", risk="medium",
        side_effects="mutating", resource_kind=FS_KIND, resource="docs/design.md",
        summary="write docs/design.md", status=ApprovalStatus.PENDING,
        requester_actor="agent:test", actor_chain=("agent:test",),
        params_keys=["path", "content"],
        fingerprint={"capability": "filesystem.write", "action": "write",
                     "scope": "filesystem:write", "resource": "docs/design.md",
                     "params": {"path": "docs/design.md", "content": "..."}},
        created_at=created, updated_at=created)
    storage.create_request(request)
    return request.approval_id


def inject_orphan_work_row(storage: SQLiteStorage, *, now: str = NOW) -> str:
    row = storage.create(task_id=uid("missing"), goal_id=None, step_index=0,
                         scheduler_id="sched-live", now=plus(now, -60))
    return row.work_id


def inject_terminal_task_with_live_work(storage: SQLiteStorage, *,
                                        now: str = NOW) -> tuple[str, str]:
    task_id = inject_task(storage, now=now, status=TaskStatus.COMPLETED,
                          updated_at=plus(now, -60))
    row = storage.create(task_id=task_id, goal_id=None, step_index=0,
                         scheduler_id="sched-live", now=plus(now, -30))
    return task_id, row.work_id


def inject_orphan_awaiting_task(storage: SQLiteStorage, *, now: str = NOW) -> str:
    return inject_task(storage, now=now, status=TaskStatus.AWAITING_APPROVAL,
                       updated_at=plus(now, -60))


def inject_stale_scheduler_registration(storage: SQLiteStorage, *, now: str = NOW,
                                        scheduler_id: str = "sched-gone") -> None:
    storage.register_scheduler(scheduler_id, pid=4242, lease_seconds=0.0,
                               now=plus(now, -600))


def inject_live_scheduler(storage: SQLiteStorage, *, now: str = NOW,
                          scheduler_id: str = "sched-live") -> None:
    storage.register_scheduler(scheduler_id, pid=1, lease_seconds=3600.0, now=now)


def inject_scheduler_event(storage: SQLiteStorage, *, now: str = NOW,
                          event_type: str = "work.failed", success: bool = False,
                          ts: str | None = None) -> None:
    storage._conn.execute(
        "INSERT INTO scheduler_events (id, ts, scheduler_id, worker_id, goal_id, "
        "task_id, work_id, step_index, event_type, reason, success, detail, "
        "schema_version) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)",
        (uid("se"), ts or now, "sched-live", "worker:1", None, uid("task"),
         uid("sw"), 0, event_type, "injected", int(success), "{}"))
    storage._conn.commit()


def inject_audit_event(storage: SQLiteStorage, *, now: str = NOW, kind: str,
                       detail: dict[str, Any], success: bool = False) -> None:
    storage.append_event(AuditEvent(
        kind=kind, ts=now, task_id=uid("task"), step_id="step_0",
        success=success, detail=detail, actor="test"))


# --------------------------------------------------------------------------- #
# wiring
# --------------------------------------------------------------------------- #


@dataclass
class Harness:
    """A wired maintenance subsystem over one temporary database."""

    storage: SQLiteStorage
    store: SQLiteMaintenanceStore
    policy: MaintenancePolicy
    probe: ProbeContext
    supervisor: MaintenanceSupervisor
    db_path: str
    now: str = NOW
    engine: Any | None = None

    def close(self) -> None:
        self.store.close()
        self.storage.close()


def build_harness(tmp_path: Path, *, now: str = NOW,
                  policy: MaintenancePolicy | None = None,
                  engine: Any | None = None,
                  probe_overrides: dict[str, Any] | None = None,
                  name: str = "arion.db") -> Harness:
    db_path = new_db(tmp_path, name)
    storage = SQLiteStorage(db_path)
    store = SQLiteMaintenanceStore(db_path)
    policy = policy or MaintenancePolicy()
    kwargs: dict[str, Any] = dict(
        storage=storage, now=now, thresholds=policy.thresholds, engine=engine,
        db_path=db_path,
    )
    if engine is not None:
        kwargs.update(
            registry=engine.registry, policy=engine.policy, events=engine.events,
            memory=engine.memory, cognition=engine.cognition,
            world_monitor=engine.world_monitor, planner=engine.planner,
        )
    kwargs.update(probe_overrides or {})
    probe = ProbeContext(**kwargs)
    supervisor = MaintenanceSupervisor(
        probe=probe, store=store, policy=policy,
        events=engine.events if engine is not None else None)
    return Harness(storage=storage, store=store, policy=policy, probe=probe,
                   supervisor=supervisor, db_path=db_path, now=now, engine=engine)


def auto_policy(*, playbooks: frozenset[str] | None = None,
                conditional: frozenset[str] | None = None,
                **overrides: Any) -> MaintenancePolicy:
    return MaintenancePolicy(
        enabled=True,
        auto_playbooks=playbooks if playbooks is not None else ALL_AUTO,
        conditional_playbooks=(conditional if conditional is not None
                               else ALL_POLICY),
        **overrides,
    )


def table_counts(storage: SQLiteStorage) -> dict[str, int]:
    """Row counts for every table (the read-only proof's comparison basis)."""
    names = [r[0] for r in storage._conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    counts = {}
    for name in names:
        counts[name] = storage._conn.execute(
            f"SELECT COUNT(*) FROM {name}").fetchone()[0]
    return counts


def authority_counts(storage: SQLiteStorage) -> dict[str, int]:
    """Counts for tables that carry authority or execution state."""
    counts = table_counts(storage)
    return {k: v for k, v in counts.items() if not k.startswith("maintenance_")}
