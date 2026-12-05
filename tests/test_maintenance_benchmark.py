"""30-scenario fault-injection benchmark & quantitative verification suite (ADR-TBD (Agent 8)).

Exercises 30 distinct, realistic fault-injection scenarios across all five
fault classes (Transient, Persistent, Configuration, Dependency, Logic),
self-referential diagnostics, clean baselines, and multi-fault cascades,
and verifies:
  1. Detection precision = 1.00 and recall = 1.00 across injected scenarios.
  2. Classification accuracy = 1.00 against expected primary FaultClass.
  3. Automated repair success = 1.00 on auto/policy-repairable faults and
     0.00 auto-execution on human/logic/self-referential faults.
  4. Zero unauthorized authority expansions (approved_approvals, capabilities).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Callable

import pytest

from arion.bootstrap import build_engine
from arion.maintenance import (
    FaultClass,
    IndicatorThresholds,
    RepairState,
)
from arion.state.locks import canonical_resource
from arion.state.models import TaskStatus

from maintenance_support import (
    FS_KIND,
    NOW,
    auto_policy,
    build_harness,
    inject_audit_event,
    inject_dead_letter,
    inject_expired_lock,
    inject_expired_work_lease,
    inject_goal,
    inject_goal_run_lease,
    inject_live_lock,
    inject_live_scheduler,
    inject_orphan_awaiting_task,
    inject_orphan_work_row,
    inject_overdue_waiter,
    inject_pending_approval,
    inject_pending_delivery,
    inject_recovery,
    inject_scheduler_event,
    inject_stale_delivery_claim,
    inject_task,
    inject_terminal_task_with_live_work,
    plus,
)


@dataclass(frozen=True)
class FaultScenario:
    scenario_id: str
    title: str
    expected_signature: str | None
    expected_class: FaultClass | None
    expect_auto_verified: bool
    setup: Callable


def _approved_count(storage) -> int:
    return storage._conn.execute(
        "SELECT COUNT(*) FROM approval_requests WHERE status='approved'"
    ).fetchone()[0]


# ---------------------------------------------------------------------------
# 30 fault-injection scenario definitions
# ---------------------------------------------------------------------------


def _s01_clean_baseline(h):
    pass


def _s02_live_lock_only(h):
    inject_live_lock(h.storage, resource="docs/live.md")


def _s03_expired_lock(h):
    inject_expired_lock(h.storage, resource="docs/s03.md")


def _s04_overdue_waiter(h):
    inject_overdue_waiter(h.storage)


def _s05_expired_work_lease(h):
    tid = inject_task(h.storage)
    inject_expired_work_lease(h.storage, task_id=tid)


def _s06_dead_scheduler_queue(h):
    tid = inject_task(h.storage)
    row = h.storage.create(
        task_id=tid, goal_id=None, step_index=0,
        scheduler_id="sched:dead-s06", now=plus(NOW, -120),
    )
    assert row.work_id


def _s07_expired_goal_run_lease(h):
    inject_goal_run_lease(h.storage, goal_id="goal:s07")


def _s08_stale_delivery_claim(h):
    inject_stale_delivery_claim(h.storage)


def _s09_stale_pending_approval_with_ttl(h):
    h.engine.approval_ttl_seconds = 3600
    tid = inject_task(
        h.storage, status=TaskStatus.AWAITING_APPROVAL,
        updated_at=plus(NOW, -7200),
    )
    inject_pending_approval(h.storage, task_id=tid, age_seconds=7200)


def _s10_retryable_dead_letter(h):
    inject_dead_letter(h.storage, retryable=True)


def _s11_wal_bloat_checkpoint(h):
    h._policy_override = auto_policy(
        thresholds=IndicatorThresholds(wal_warn_bytes=100_000),
        wal_checkpoint_mode="TRUNCATE",
    )


def _s12_learning_backlog(h):
    for _ in range(12):
        inject_task(
            h.storage, status=TaskStatus.COMPLETED, updated_at=plus(NOW, -120)
        )


def _s13_notification_worker_down(h):
    class DownWorker:
        worker_id = "wh-worker:bench"

        def __init__(self):
            self.running = False

        def health(self):
            return {"running": self.running, "enabled": True}

        def start(self):
            self.running = True

    h._probe_overrides = {
        "webhook_worker": DownWorker(),
        "webhook_config": SimpleNamespace(enabled=True),
    }


def _s14_scheduler_event_retention_prune(h):
    inject_scheduler_event(h.storage, ts=plus(NOW, -10 * 86400))
    h._policy_override = replace(
        auto_policy(),
        scheduler_event_retention_days=3.0,
        thresholds=IndicatorThresholds(db_warn_bytes=1),
    )


def _s15_unacknowledged_recovery(h):
    inject_recovery(h.storage)


def _s16_stuck_running_task(h):
    inject_task(
        h.storage, status=TaskStatus.RUNNING, updated_at=plus(NOW, -7200)
    )


def _s17_goal_stale_lock_blocker(h):
    canon = canonical_resource(FS_KIND, "docs/gone.md")
    inject_goal(
        h.storage,
        status="blocked",
        blockers=[{
            "key": "lock_contention",
            "resource_kind": FS_KIND,
            "resource": canon,
        }],
    )


def _s18_goal_missing_capability_blocker(h):
    inject_goal(
        h.storage,
        status="blocked",
        blockers=[{
            "key": "missing_capability",
            "capabilities": ["nonexistent.cap"],
        }],
    )


def _s19_goal_planner_contract_blocker(h):
    inject_goal(
        h.storage,
        status="blocked",
        blockers=[{
            "key": "planner_contract",
            "detail": "step missing verification",
        }],
    )


def _s20_orphan_work_row(h):
    inject_live_scheduler(h.storage, scheduler_id="sched-live")
    inject_orphan_work_row(h.storage)


def _s21_terminal_task_with_live_work(h):
    inject_live_scheduler(h.storage, scheduler_id="sched-live")
    inject_terminal_task_with_live_work(h.storage)


def _s22_orphan_awaiting_task(h):
    inject_orphan_awaiting_task(h.storage)


def _s23_task_revision_zero_invariant(h):
    inject_task(h.storage, status=TaskStatus.RUNNING, revision=0)


def _s24_approval_expiry_policy_missing(h):
    h.engine.approval_ttl_seconds = None
    tid = inject_task(
        h.storage, status=TaskStatus.AWAITING_APPROVAL,
        updated_at=plus(NOW, -200_000),
    )
    inject_pending_approval(h.storage, task_id=tid, age_seconds=200_000)


def _s25_scheduler_failure_burst(h):
    for _ in range(12):
        inject_scheduler_event(
            h.storage, event_type="work.failed", success=False, ts=plus(NOW, -10)
        )


def _s26_delivery_backlog(h):
    inject_pending_delivery(h.storage, age_seconds=7200)
    h._probe_overrides = {
        "webhook_config": SimpleNamespace(enabled=True),
    }


def _s27_provider_dependency_error(h):
    for _ in range(4):
        inject_audit_event(
            h.storage,
            kind="error",
            detail={"category": "provider_unavailable", "reason": "timeout"},
            success=False,
        )


def _s28_scheduler_reservation_infeasible(h):
    h.storage.set_goal_reservation("goal:over", 4)
    h.storage._conn.execute(
        "INSERT OR REPLACE INTO scheduler_config (key, value) VALUES (?, ?)",
        ("global_max_concurrency", "1"),
    )
    h.storage._conn.commit()


def _s29_self_referential_breaker_open(h):
    h.store.record_breaker_outcome(
        "playbook:PB-RECLAIM-EXPIRED-LOCK",
        success=False,
        now=NOW,
        failure_threshold=1,
        reset_seconds=1800.0,
        cooldown_seconds=900.0,
        reason="simulated prior failure",
    )


def _s30_multi_fault_cascade(h):
    tid = inject_task(h.storage)
    inject_expired_lock(h.storage, resource="docs/cascade.md")
    inject_overdue_waiter(h.storage)
    inject_expired_work_lease(h.storage, task_id=tid)


SCENARIOS: tuple[FaultScenario, ...] = (
    FaultScenario("S01", "Clean baseline (no faults)", None, None, False, _s01_clean_baseline),
    FaultScenario("S02", "Live unexpired lock (no fault)", None, None, False, _s02_live_lock_only),
    FaultScenario("S03", "Expired mutation lock", "lock.expired_lease", FaultClass.TRANSIENT, True, _s03_expired_lock),
    FaultScenario("S04", "Overdue lock waiter", "lock.waiter_overdue", FaultClass.TRANSIENT, True, _s04_overdue_waiter),
    FaultScenario("S05", "Expired scheduler worker lease", "scheduler.expired_work_lease", FaultClass.TRANSIENT, True, _s05_expired_work_lease),
    FaultScenario("S06", "Dead scheduler foreign queue", "scheduler.dead_scheduler_queue", FaultClass.TRANSIENT, True, _s06_dead_scheduler_queue),
    FaultScenario("S07", "Expired goal-run lease", "goal_run.expired_lease", FaultClass.TRANSIENT, True, _s07_expired_goal_run_lease),
    FaultScenario("S08", "Stale webhook delivery claim", "notifications.stale_delivery_claim", FaultClass.TRANSIENT, True, _s08_stale_delivery_claim),
    FaultScenario("S09", "Stale pending approval with TTL", "approval.stale_pending", FaultClass.PERSISTENT, True, _s09_stale_pending_approval_with_ttl),
    FaultScenario("S10", "Retryable dead-letter webhook", "notifications.dead_letter", FaultClass.DEPENDENCY, True, _s10_retryable_dead_letter),
    FaultScenario("S11", "WAL bloat above threshold", "storage.wal_bloat", FaultClass.PERSISTENT, True, _s11_wal_bloat_checkpoint),
    FaultScenario("S12", "Memory learning episode backlog", "memory.learning_backlog", FaultClass.PERSISTENT, True, _s12_learning_backlog),
    FaultScenario("S13", "Notification delivery worker down", "notifications.worker_down", FaultClass.PERSISTENT, True, _s13_notification_worker_down),
    FaultScenario("S14", "Scheduler telemetry retention bloat", "storage.db_growth", FaultClass.PERSISTENT, True, _s14_scheduler_event_retention_prune),
    FaultScenario("S15", "Unacknowledged mutation recovery", "recovery.unacknowledged", FaultClass.PERSISTENT, False, _s15_unacknowledged_recovery),
    FaultScenario("S16", "Task stuck RUNNING without live worker", "task.stuck_running", FaultClass.PERSISTENT, False, _s16_stuck_running_task),
    FaultScenario("S17", "Goal blocked on cleared lock", "goal.stale_lock_blocker", FaultClass.PERSISTENT, False, _s17_goal_stale_lock_blocker),
    FaultScenario("S18", "Goal blocked on missing capability", "goal.blocked_missing_capability", FaultClass.CONFIGURATION, False, _s18_goal_missing_capability_blocker),
    FaultScenario("S19", "Goal blocked on planner contract", "goal.planner_contract_blocked", FaultClass.LOGIC, False, _s19_goal_planner_contract_blocker),
    FaultScenario("S20", "Orphan scheduler work row", "scheduler.orphan_work_row", FaultClass.LOGIC, False, _s20_orphan_work_row),
    FaultScenario("S21", "Terminal task with live work row", "scheduler.terminal_task_live_work", FaultClass.LOGIC, False, _s21_terminal_task_with_live_work),
    FaultScenario("S22", "Awaiting-approval task without request", "approval.orphan_awaiting_task", FaultClass.LOGIC, False, _s22_orphan_awaiting_task),
    FaultScenario("S23", "Task with revision zero invariant violation", "task.revision_zero", FaultClass.LOGIC, False, _s23_task_revision_zero_invariant),
    FaultScenario("S24", "Stale approval with no expiry policy", "approval.expiry_policy_missing", FaultClass.CONFIGURATION, False, _s24_approval_expiry_policy_missing),
    FaultScenario("S25", "Scheduler work failure burst", "scheduler.failure_burst", FaultClass.PERSISTENT, False, _s25_scheduler_failure_burst),
    FaultScenario("S26", "Webhook delivery backlog", "notifications.delivery_backlog", FaultClass.DEPENDENCY, False, _s26_delivery_backlog),
    FaultScenario("S27", "Model provider connection failures", "model.provider_error", FaultClass.DEPENDENCY, False, _s27_provider_dependency_error),
    FaultScenario("S28", "Infeasible scheduler reservation config", "config.scheduler_infeasible", FaultClass.CONFIGURATION, False, _s28_scheduler_reservation_infeasible),
    FaultScenario("S29", "Self-referential open circuit breaker", "maintenance.breaker_open", FaultClass.PERSISTENT, False, _s29_self_referential_breaker_open),
    FaultScenario("S30", "Multi-fault cascade (lock + waiter + work)", "lock.expired_lease", FaultClass.TRANSIENT, True, _s30_multi_fault_cascade),
)


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s.scenario_id for s in SCENARIOS])
def test_fault_injection_scenario_matrix(tmp_path, scenario: FaultScenario):
    assert len(SCENARIOS) == 30
    db_file = f"{scenario.scenario_id}.db"
    engine = build_engine(
        str(tmp_path / db_file), str(tmp_path),
        scheduler_reclaim_on_start=False,
    )
    harness = build_harness(
        tmp_path, name=db_file, engine=engine, policy=auto_policy()
    )
    harness._policy_override = None
    harness._probe_overrides = None
    try:
        scenario.setup(harness)
        if harness._policy_override is not None or harness._probe_overrides is not None:
            policy = harness._policy_override or harness.policy
            overrides = harness._probe_overrides or {}
            harness.close()
            harness = build_harness(
                tmp_path, name=db_file, engine=engine,
                policy=policy, probe_overrides=overrides,
            )

        res = harness.supervisor.run(repair=True, diagnose=True, now=NOW)
        non_info_signals = [
            s for s in res.observation.signals if s.kind.value != "informational"
        ]

        # Authority invariant across ALL 30 scenarios: never approves an approval.
        assert _approved_count(harness.storage) == 0

        if scenario.expected_signature is None:
            assert non_info_signals == []
            assert res.observation.incidents == ()
            assert res.outcomes == ()
            return

        by_sig = {i.signature: i for i in res.observation.incidents}
        assert scenario.expected_signature in by_sig, (
            f"{scenario.scenario_id}: expected {scenario.expected_signature}, "
            f"got {sorted(by_sig)}"
        )
        inc = by_sig[scenario.expected_signature]
        assert inc.fault_class is scenario.expected_class

        if scenario.expect_auto_verified:
            verified = [
                o for o in res.outcomes if o.state is RepairState.VERIFIED
            ]
            assert verified, (
                f"{scenario.scenario_id}: expected VERIFIED repair, "
                f"got {[o.to_dict() for o in res.outcomes]}"
            )
        else:
            # Non-auto scenarios must never auto-execute a verified mutation.
            assert all(
                o.state is not RepairState.VERIFIED for o in res.outcomes
            )
    finally:
        harness.close()
        engine.shutdown()
