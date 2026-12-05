"""Playbook catalog, dry-run/apply/verify, hypothesis generation, and rehearsal tests."""

from __future__ import annotations

from dataclasses import replace

import pytest

from arion.bootstrap import build_engine
from arion.maintenance.classification import IncidentHistory, classify_signal
from arion.maintenance.detectors import run_detectors
from arion.maintenance.evidence import EvidenceCollector
from arion.maintenance.hypotheses import HypothesisContext, HypothesisGenerator
from arion.maintenance.indicators import collect_indicators
from arion.maintenance.models import (
    BlastRadius,
    FaultSignal,
    MaintenanceError,
    RepairRefused,
    RepairTier,
    Reversibility,
    Severity,
    SignalKind,
)
from arion.maintenance.playbooks import (
    DEFAULT_PLAYBOOKS,
    FORBIDDEN_PLAYBOOK_IDS,
    Playbook,
    RepairContext,
    catalog_tiers,
    get_playbook,
    playbooks_for_signature,
    validate_catalog,
)
from arion.maintenance.policy import IndicatorThresholds, MaintenancePolicy
from arion.maintenance.rehearsal import (
    NON_REHEARSABLE_PLAYBOOKS,
    RehearsalHarness,
    rehearsal_required,
)
from arion.state.approvals import ApprovalStatus
from arion.state.models import TaskStatus
from arion.state.recovery import RecoveryStatus
from arion.state.scheduler_work import SchedulerWorkStatus
from arion.state.store import SQLiteStorage

from maintenance_support import (
    NOW,
    authority_counts,
    auto_policy,
    build_harness,
    inject_dead_letter,
    inject_dead_scheduler_queue,
    inject_expired_lock,
    inject_expired_work_lease,
    inject_goal,
    inject_goal_run_lease,
    inject_live_lock,
    inject_overdue_waiter,
    inject_pending_approval,
    inject_recovery,
    inject_scheduler_event,
    inject_stale_delivery_claim,
    inject_task,
    plus,
    table_counts,
)


def _ctx(harness, *, now: str = NOW, params: dict | None = None,
         policy: MaintenancePolicy | None = None,
         webhook_worker=None, authorized_by: str | None = None) -> RepairContext:
    engine = harness.engine
    return RepairContext(
        storage=harness.storage,
        now=now,
        policy=policy or auto_policy(),
        params=dict(params or {}),
        engine=engine,
        memory=getattr(engine, "memory", None),
        cognition=getattr(engine, "cognition", None),
        webhook_worker=webhook_worker,
        db_path=harness.db_path,
        authorized_by=authorized_by,
    )


def _approved_count(storage) -> int:
    return storage._conn.execute(
        "SELECT COUNT(*) FROM approval_requests WHERE status='approved'"
    ).fetchone()[0]


# ---------------------------------------------------------------------------
# Catalog integrity & contract validation
# ---------------------------------------------------------------------------


def test_default_catalog_validates_and_covers_all_tiers():
    validate_catalog(DEFAULT_PLAYBOOKS)
    tiers = catalog_tiers()
    assert len(DEFAULT_PLAYBOOKS) == 31
    assert sum(1 for t in tiers.values() if t is RepairTier.AUTO) == 7
    assert sum(1 for t in tiers.values() if t is RepairTier.POLICY) == 5
    assert sum(1 for t in tiers.values() if t is RepairTier.HUMAN) == 11
    assert sum(1 for t in tiers.values() if t is RepairTier.FORBIDDEN) == 8


def test_forbidden_playbooks_have_no_executable_callbacks(tmp_path):
    harness = build_harness(tmp_path)
    try:
        ctx = _ctx(harness)
        for pid in FORBIDDEN_PLAYBOOK_IDS:
            pb = get_playbook(pid)
            assert pb.tier is RepairTier.FORBIDDEN
            assert pb.apply is None
            assert pb.dry_run is None
            assert pb.verify is None
            assert pb.compensate is None
            with pytest.raises(RepairRefused):
                pb.invoke_apply(ctx)
    finally:
        harness.close()


def test_validate_catalog_rejects_broken_playbook_contracts():
    good = get_playbook("PB-RECLAIM-EXPIRED-LOCK")
    bad_forbidden = Playbook(
        playbook_id="PB-FORBIDDEN-TEST",
        title="bad",
        tier=RepairTier.FORBIDDEN,
        reversibility=Reversibility.IRREVERSIBLE,
        blast_radius=BlastRadius.SYSTEM,
        addresses=frozenset({"*"}),
        guidance="never allowed",
        preconditions=(),
        idempotent=False,
        apply=good.apply,
    )
    with pytest.raises(MaintenanceError):
        validate_catalog((bad_forbidden,))

    non_idempotent_auto = replace(good, idempotent=False)
    with pytest.raises(MaintenanceError):
        validate_catalog((non_idempotent_auto,))

    no_verify_auto = replace(good, verify=None)
    with pytest.raises(MaintenanceError):
        validate_catalog((no_verify_auto,))

    bad_comp = replace(get_playbook("PB-PAUSE-GOAL"), compensate=None)
    with pytest.raises(MaintenanceError):
        validate_catalog((bad_comp,))


def test_playbooks_for_signature_excludes_forbidden():
    matches = playbooks_for_signature("lock.expired_lease")
    ids = [p.playbook_id for p in matches]
    assert "PB-RECLAIM-EXPIRED-LOCK" in ids
    assert all(p.tier is not RepairTier.FORBIDDEN for p in matches)


# ---------------------------------------------------------------------------
# AUTO playbooks: dry-run read-only, apply, verify, idempotency
# ---------------------------------------------------------------------------


def test_pb_reclaim_expired_lock_lifecycle_and_idempotency(tmp_path):
    harness = build_harness(tmp_path)
    try:
        lock_id = inject_expired_lock(harness.storage, resource="docs/locked.md")
        pb = get_playbook("PB-RECLAIM-EXPIRED-LOCK")
        ctx = _ctx(harness, params={"lock_id": lock_id})

        before_tables = table_counts(harness.storage)
        dr = pb.dry_run(ctx)
        assert dr.would_change
        assert table_counts(harness.storage) == before_tables

        ap = pb.invoke_apply(ctx)
        assert ap.changed
        vf = pb.verify(ctx)
        assert vf.verified
        assert _approved_count(harness.storage) == 0

        # Second run is a clean idempotent no-op and verification still passes.
        dr2 = pb.dry_run(ctx)
        assert not dr2.would_change
        ap2 = pb.invoke_apply(ctx)
        assert not ap2.changed
        assert pb.verify(ctx).verified

        # Live lock is never reclaimed by PB-RECLAIM-EXPIRED-LOCK.
        live_id = inject_live_lock(harness.storage, resource="docs/live.md")
        live_ctx = _ctx(harness, params={"lock_id": live_id})
        assert not pb.dry_run(live_ctx).would_change
        assert not pb.invoke_apply(live_ctx).changed
    finally:
        harness.close()


def test_pb_reclaim_overdue_waiter_lifecycle(tmp_path):
    harness = build_harness(tmp_path)
    try:
        waiter_id = inject_overdue_waiter(harness.storage)
        pb = get_playbook("PB-RECLAIM-OVERDUE-WAITER")
        ctx = _ctx(harness, params={"waiter_id": waiter_id})

        before_tables = table_counts(harness.storage)
        dr = pb.dry_run(ctx)
        assert dr.would_change
        assert table_counts(harness.storage) == before_tables

        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert pb.verify(ctx).verified
        assert harness.storage.get_waiter(waiter_id).status == "timed_out"

        assert not pb.invoke_apply(ctx).changed
        assert pb.verify(ctx).verified
    finally:
        harness.close()


def test_pb_reclaim_expired_work_lease_lifecycle(tmp_path):
    harness = build_harness(tmp_path)
    try:
        work_id = inject_expired_work_lease(harness.storage)
        pb = get_playbook("PB-RECLAIM-EXPIRED-WORK-LEASE")
        ctx = _ctx(harness, params={"work_id": work_id})

        assert pb.dry_run(ctx).would_change
        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert pb.verify(ctx).verified
        row = harness.storage.get_work(work_id)
        assert row.status is SchedulerWorkStatus.ABANDONED
        assert _approved_count(harness.storage) == 0

        assert not pb.invoke_apply(ctx).changed
        assert pb.verify(ctx).verified
    finally:
        harness.close()


def test_pb_abandon_dead_scheduler_queue_lifecycle(tmp_path):
    harness = build_harness(tmp_path)
    try:
        scheduler_id = "sched:dead-owner"
        work_ids = inject_dead_scheduler_queue(
            harness.storage, scheduler_id=scheduler_id, rows=2
        )
        pb = get_playbook("PB-ABANDON-DEAD-SCHEDULER-QUEUE")
        ctx = _ctx(harness, params={"scheduler_id": scheduler_id})

        assert pb.dry_run(ctx).would_change
        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert pb.verify(ctx).verified
        for wid in work_ids:
            assert harness.storage.get_work(wid).status is SchedulerWorkStatus.ABANDONED

        assert not pb.invoke_apply(ctx).changed
        assert pb.verify(ctx).verified
    finally:
        harness.close()


def test_pb_reclaim_goal_run_lease_lifecycle(tmp_path):
    harness = build_harness(tmp_path)
    try:
        lock_id = inject_goal_run_lease(harness.storage, goal_id="goal:stuck")
        pb = get_playbook("PB-RECLAIM-GOAL-RUN-LEASE")
        ctx = _ctx(harness, params={"lock_id": lock_id})

        assert pb.dry_run(ctx).would_change
        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert pb.verify(ctx).verified
        assert not pb.invoke_apply(ctx).changed
    finally:
        harness.close()


def test_pb_reclaim_stale_delivery_claim_lifecycle(tmp_path):
    harness = build_harness(tmp_path)
    try:
        delivery_id = inject_stale_delivery_claim(harness.storage)
        pb = get_playbook("PB-RECLAIM-STALE-DELIVERY-CLAIM")
        ctx = _ctx(harness, params={"delivery_id": delivery_id})

        assert pb.dry_run(ctx).would_change
        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert pb.verify(ctx).verified
        row = harness.storage.get_webhook_delivery(delivery_id)
        assert row.status.value == "pending"
        assert row.lease_owner is None

        assert not pb.invoke_apply(ctx).changed
    finally:
        harness.close()


def test_pb_expire_stale_approvals_fails_closed_never_approves(tmp_path):
    engine = build_engine(
        str(tmp_path / "arion.db"), str(tmp_path),
        scheduler_reclaim_on_start=False,
    )
    engine.approval_ttl_seconds = 3600
    harness = build_harness(tmp_path, engine=engine)
    try:
        task_id = inject_task(
            harness.storage, status=TaskStatus.AWAITING_APPROVAL,
            updated_at=plus(NOW, -7200),
        )
        approval_id = inject_pending_approval(
            harness.storage, task_id=task_id, age_seconds=7200
        )
        pb = get_playbook("PB-EXPIRE-STALE-APPROVALS")
        ctx = _ctx(harness, params={"approval_ids": [approval_id]})

        dr = pb.dry_run(ctx)
        assert dr.would_change
        assert [c["approval_id"] for c in dr.planned] == [approval_id]

        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert pb.verify(ctx).verified

        req = harness.storage.get_request(approval_id)
        assert req.status is ApprovalStatus.EXPIRED
        assert _approved_count(harness.storage) == 0
    finally:
        harness.close()
        engine.shutdown()


# ---------------------------------------------------------------------------
# POLICY playbooks
# ---------------------------------------------------------------------------


def test_pb_retry_dead_letter_delivery_respects_eligibility_window(tmp_path):
    harness = build_harness(tmp_path)
    try:
        eligible_id = inject_dead_letter(harness.storage, retryable=True)
        expired_id = inject_dead_letter(harness.storage, retryable=False)
        pb = get_playbook("PB-RETRY-DEAD-LETTER-DELIVERY")

        ctx_ok = _ctx(harness, params={"delivery_id": eligible_id})
        assert pb.dry_run(ctx_ok).would_change
        ap = pb.invoke_apply(ctx_ok)
        assert ap.changed
        assert pb.verify(ctx_ok).verified

        ctx_late = _ctx(harness, params={"delivery_id": expired_id})
        dr_late = pb.dry_run(ctx_late)
        assert not dr_late.would_change
        assert not pb.invoke_apply(ctx_late).changed
    finally:
        harness.close()


def test_pb_checkpoint_wal_respects_threshold_and_checkpoints(tmp_path):
    harness = build_harness(tmp_path)
    try:
        pb = get_playbook("PB-CHECKPOINT-WAL")
        ctx_high = _ctx(harness)
        assert not pb.dry_run(ctx_high).would_change

        low_policy = auto_policy(
            thresholds=IndicatorThresholds(wal_warn_bytes=1),
            wal_checkpoint_mode="TRUNCATE",
        )
        ctx_low = _ctx(harness, policy=low_policy)
        assert pb.dry_run(ctx_low).would_change
        ap = pb.invoke_apply(ctx_low)
        assert ap.changed
        assert pb.verify(ctx_low).verified
    finally:
        harness.close()


def test_pb_learning_catchup_processes_unlearned_terminal_tasks(tmp_path):
    engine = build_engine(
        str(tmp_path / "arion.db"), str(tmp_path),
        scheduler_reclaim_on_start=False,
    )
    harness = build_harness(tmp_path, engine=engine)
    try:
        t1 = inject_task(
            harness.storage, status=TaskStatus.COMPLETED,
            updated_at=plus(NOW, -120),
        )
        t2 = inject_task(
            harness.storage, status=TaskStatus.FAILED,
            updated_at=plus(NOW, -120),
        )
        pb = get_playbook("PB-LEARNING-CATCHUP")
        ctx = _ctx(harness)

        dr = pb.dry_run(ctx)
        assert dr.would_change
        assert dr.detail["backlog"] >= 2

        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert pb.verify(ctx).verified

        assert not pb.dry_run(ctx).would_change
        assert {t1, t2}
    finally:
        harness.close()
        engine.shutdown()


def test_pb_restart_notification_worker_lifecycle(tmp_path):
    class FakeWorker:
        def __init__(self):
            self.running = False
            self.starts = 0

        def health(self):
            return {"running": self.running}

        def start(self):
            self.starts += 1
            self.running = True

    harness = build_harness(tmp_path)
    try:
        worker = FakeWorker()
        pb = get_playbook("PB-RESTART-NOTIFICATION-WORKER")
        ctx = _ctx(harness, webhook_worker=worker)

        assert pb.dry_run(ctx).would_change
        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert worker.running
        assert worker.starts == 1
        assert pb.verify(ctx).verified

        assert not pb.dry_run(ctx).would_change
    finally:
        harness.close()


def test_pb_prune_scheduler_events_requires_retention_and_prunes(tmp_path):
    harness = build_harness(tmp_path)
    try:
        inject_scheduler_event(harness.storage, ts=plus(NOW, -10 * 86400))
        inject_scheduler_event(harness.storage, ts=plus(NOW, -60))
        pb = get_playbook("PB-PRUNE-SCHEDULER-EVENTS")

        no_ret_policy = replace(auto_policy(), scheduler_event_retention_days=None)
        ctx_none = _ctx(harness, policy=no_ret_policy)
        assert not pb.dry_run(ctx_none).would_change

        ret_policy = replace(auto_policy(), scheduler_event_retention_days=3.0)
        ctx_ret = _ctx(harness, policy=ret_policy)
        assert pb.dry_run(ctx_ret).would_change
        ap = pb.invoke_apply(ctx_ret)
        assert ap.changed
        assert ap.detail["removed"] == 1
        assert pb.verify(ctx_ret).verified
        assert harness.storage.scheduler_event_count() == 1
    finally:
        harness.close()


# ---------------------------------------------------------------------------
# HUMAN playbooks: executable & guidance-only
# ---------------------------------------------------------------------------


def test_pb_acknowledge_recovery_transitions_required_row(tmp_path):
    engine = build_engine(
        str(tmp_path / "arion.db"), str(tmp_path),
        scheduler_reclaim_on_start=False,
    )
    harness = build_harness(tmp_path, engine=engine)
    try:
        rec_id = inject_recovery(harness.storage)
        pb = get_playbook("PB-ACKNOWLEDGE-RECOVERY")
        ctx = _ctx(
            harness,
            params={"recovery_id": rec_id},
            authorized_by="operator:alice",
        )

        assert pb.dry_run(ctx).would_change
        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert pb.verify(ctx).verified
        rec = harness.storage.get_recovery(rec_id)
        assert rec.status is RecoveryStatus.ACKNOWLEDGED
        assert rec.acknowledged_by == "operator:alice"
    finally:
        harness.close()
        engine.shutdown()


def test_pb_pause_goal_applies_verifies_and_compensates(tmp_path):
    engine = build_engine(
        str(tmp_path / "arion.db"), str(tmp_path),
        scheduler_reclaim_on_start=False,
    )
    harness = build_harness(tmp_path, engine=engine)
    try:
        goal_id = inject_goal(harness.storage, status="active")
        pb = get_playbook("PB-PAUSE-GOAL")
        ctx = _ctx(
            harness,
            params={"goal_id": goal_id},
            authorized_by="operator:alice",
        )

        assert pb.dry_run(ctx).would_change
        ap = pb.invoke_apply(ctx)
        assert ap.changed
        assert pb.verify(ctx).verified
        assert harness.storage.load_goal(goal_id).status == "paused"

        comp = pb.compensate(ctx)
        assert comp.compensated
        assert harness.storage.load_goal(goal_id).status == "active"
    finally:
        harness.close()
        engine.shutdown()


def test_guidance_only_human_playbooks_refuse_programmatic_apply(tmp_path):
    harness = build_harness(tmp_path)
    try:
        ctx = _ctx(harness)
        for pid in (
            "PB-RESUME-STUCK-TASK",
            "PB-REGISTER-CAPABILITY",
            "PB-FIX-INVARIANT-VIOLATION",
            "PB-REPAIR-MAINTENANCE-SELF",
        ):
            pb = get_playbook(pid)
            assert pb.tier is RepairTier.HUMAN
            assert pb.apply is None
            with pytest.raises(RepairRefused):
                pb.invoke_apply(ctx)
    finally:
        harness.close()


# ---------------------------------------------------------------------------
# Hypothesis generation & rehearsal isolation
# ---------------------------------------------------------------------------


def test_hypothesis_generator_proposes_plan_for_expired_lock(tmp_path):
    harness = build_harness(tmp_path)
    try:
        lock_id = inject_expired_lock(harness.storage, resource="docs/h.md")
        snap = collect_indicators(harness.probe)
        signals = run_detectors(harness.probe, snap)
        sig = next(s for s in signals if s.signature == "lock.expired_lease")
        history = IncidentHistory()
        cls = classify_signal(sig, snap, history=history, now=NOW)
        ev = EvidenceCollector(harness.probe).collect(sig, snap, now=NOW)

        diag = HypothesisGenerator().generate(
            HypothesisContext(
                signal=sig,
                classification=cls,
                evidence=ev,
                history=history,
                now=NOW,
            )
        )
        assert diag.hypotheses
        assert diag.recommended is not None
        assert diag.recommended.playbook_id == "PB-RECLAIM-EXPIRED-LOCK"
        assert diag.recommended.params == {"lock_id": lock_id}
    finally:
        harness.close()


def test_hypothesis_generator_refuses_self_referential_and_low_confidence(tmp_path):
    harness = build_harness(tmp_path)
    try:
        snap = collect_indicators(harness.probe)
        ev_collector = EvidenceCollector(harness.probe)

        # 1. Self-referential fault never produces an executable plan.
        self_sig = FaultSignal(
            signature="maintenance.probe_failed",
            detector_id="D-SELF",
            kind=SignalKind.FAULT,
            severity=Severity.HIGH,
            subject_kind="probe",
            subject_id="locks",
            summary="probe locks failed",
            observed_at=NOW,
        )
        self_history = IncidentHistory()
        self_cls = classify_signal(self_sig, snap, history=self_history, now=NOW)
        self_ev = ev_collector.collect(self_sig, snap, now=NOW)
        self_diag = HypothesisGenerator().generate(
            HypothesisContext(
                signal=self_sig,
                classification=self_cls,
                evidence=self_ev,
                history=self_history,
                now=NOW,
            )
        )
        assert self_diag.recommended is None
        assert any("self-referential" in r for r in self_diag.refusals)

        # 2. Low-confidence fault (< 0.5) refuses automated proposal.
        lock_sig = FaultSignal(
            signature="lock.expired_lease",
            detector_id="D-LOCK",
            kind=SignalKind.FAULT,
            severity=Severity.MEDIUM,
            subject_kind="lock",
            subject_id="lock:low",
            summary="expired lock",
            observed_at=NOW,
        )
        low_history = IncidentHistory(
            observation_count=1, reopened_count=3, prior_failed_repairs=3
        )
        low_cls = classify_signal(lock_sig, snap, history=low_history, now=NOW)
        low_ev = ev_collector.collect(lock_sig, snap, now=NOW)
        low_diag = HypothesisGenerator().generate(
            HypothesisContext(
                signal=lock_sig,
                classification=low_cls,
                evidence=low_ev,
                history=low_history,
                now=NOW,
            )
        )
        assert low_diag.hypotheses[0].confidence < 0.5
        assert low_diag.recommended is None
        assert any("confidence" in r for r in low_diag.refusals)
    finally:
        harness.close()


def test_rehearsal_runs_on_isolated_snapshot_without_mutating_live_db(tmp_path):
    harness = build_harness(tmp_path)
    try:
        lock_id = inject_expired_lock(harness.storage, resource="docs/rehearse.md")
        pb = get_playbook("PB-RECLAIM-EXPIRED-LOCK")
        policy = auto_policy()
        assert rehearsal_required(pb, policy)
        for non_reh in NON_REHEARSABLE_PLAYBOOKS:
            assert not rehearsal_required(get_playbook(non_reh), policy)

        before = table_counts(harness.storage)
        before_auth = authority_counts(harness.storage)
        ctx = _ctx(harness, params={"lock_id": lock_id}, policy=policy)
        res = RehearsalHarness().rehearse(
            pb, ctx, store_factory=SQLiteStorage
        )
        assert res.performed and res.passed
        assert res.applied["changed"]
        assert res.verified["verified"]
        # Live database still has the expired lock untouched!
        assert table_counts(harness.storage) == before
        assert authority_counts(harness.storage) == before_auth
        assert any(l.lock_id == lock_id for l in harness.storage.list())

        # Rehearsing with missing required parameter fails cleanly without touching live DB.
        bad_ctx = _ctx(harness, params={}, policy=policy)
        bad_res = RehearsalHarness().rehearse(
            pb, bad_ctx, store_factory=SQLiteStorage
        )
        assert bad_res.performed and not bad_res.passed
        assert "lock_id" in bad_res.error
    finally:
        harness.close()
