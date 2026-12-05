"""Agent 8 — Round 3 Self-Maintenance & Diagnostics Audit Regression Suite.

Covers 32 deterministic maintenance failure scenarios (MF-01 through MF-32):
  - Group A (MF-01..MF-07): Execution boundary, policy, and non-escalation of diagnostic findings
  - Group B (MF-08..MF-12): Human authorization & approval boundary integrity
  - Group C (MF-13..MF-18): False alarms, missing evidence, probe failures & detector faults
  - Group D (MF-19..MF-24): Failed repairs, unverified postconditions, rehearsal & rollback
  - Group E (MF-25..MF-29): Interrupted repairs, crash windows & process restart reconciliation
  - Group F (MF-30..MF-32): Loop containment, memory/cognition isolation & diagnostic performance
"""

from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.maintenance.detectors import Detector, run_detectors
from arion.maintenance.executor import (
    playbook_breaker_scope,
)
from arion.maintenance.indicators import (
    collect_indicators,
)
from arion.maintenance.models import (
    AuthorizationStatus,
    BlastRadius,
    BreakerState,
    IncidentStatus,
    MaintenanceError,
    MaintenancePolicyError,
    MaintenanceStateError,
    RepairPlan,
    RepairState,
    RepairTier,
    Reversibility,
    Severity,
    SignalKind,
    digest,
)
from arion.maintenance.playbooks import (
    ApplyResult,
    CompensationResult,
    RepairContext,
    VerificationResult,
    catalog_tiers,
    get_playbook,
)
from arion.maintenance.policy import MaintenancePolicy
from arion.state.approvals import ApprovalStatus
from tests.maintenance_support import (
    NOW,
    build_harness,
    inject_expired_lock,
    inject_expired_work_lease,
    inject_goal_run_lease,
    inject_overdue_waiter,
    inject_pending_approval,
    inject_recovery,
    inject_stale_scheduler_registration,
    plus,
)


def _build_engine_harness(tmp_path: Path, *, policy: MaintenancePolicy | None = None):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    db_path = str(tmp_path / "arion.db")
    engine = build_engine(
        db_path=db_path,
        sandbox_root=str(sandbox),
        scheduler_reclaim_on_start=False,
    )
    h = build_harness(tmp_path, policy=policy, engine=engine)
    return h, engine


def _make_plan(inc, playbook_id: str, params: dict, *, tier: RepairTier | None = None) -> RepairPlan:
    pb = get_playbook(playbook_id)
    return RepairPlan(
        playbook_id=playbook_id,
        incident_key=inc.incident_key,
        tier=tier or pb.tier,
        reversibility=pb.reversibility,
        blast_radius=pb.blast_radius,
        params=params,
        rationale=f"test plan for {playbook_id}",
    )


# --------------------------------------------------------------------------- #
# Group A: Execution Boundary, Policy & Non-Escalation (MF-01 .. MF-07)
# --------------------------------------------------------------------------- #


def test_mf01_diagnostic_findings_never_auto_authorize_or_execute_repairs(tmp_path: Path):
    """MF-01: Running observe(record=True) and run(diagnose=True, repair=False)
    on a degraded database journals incidents and generates hypotheses, but
    creates zero repair records and zero authorizations, and leaves live state
    untouched."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        lock_id = inject_expired_lock(h.storage, now=NOW)
        obs = h.supervisor.observe(record=True, now=NOW)
        assert any(i.signature == "lock.expired_lease" for i in obs.incidents)
        assert h.store.list_repairs() == []
        assert h.store.list_authorizations() == []

        res = h.supervisor.run(diagnose=True, repair=False, now=NOW)
        assert res.diagnoses
        assert res.outcomes == ()
        assert h.store.list_repairs() == []
        assert h.store.list_authorizations() == []
        assert any(l.lock_id == lock_id for l in h.storage.list())
    finally:
        h.close()


def test_mf02_disabled_policy_refuses_all_repairs_fail_closed(tmp_path: Path):
    """MF-02: Under the default MaintenancePolicy(enabled=False), both
    supervisor.run(repair=True) and direct executor.execute() refuse to apply
    any repair."""
    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=False))
    try:
        lock_id = inject_expired_lock(h.storage, now=NOW)
        res = h.supervisor.run(repair=True, now=NOW)
        assert res.outcomes == ()
        assert any("maintenance policy is disabled" in w for w in res.warnings)

        # Even if a repair proposal is manually journaled and passed to execute():
        inc = h.store.open_incidents()[0]
        plan = _make_plan(inc, "PB-RECLAIM-EXPIRED-LOCK", {"lock_id": lock_id})
        rec = h.supervisor.executor.propose(inc, plan, now=NOW)
        outcome = h.supervisor.executor.execute(rec.repair_id, now=NOW)
        assert outcome.state is RepairState.REFUSED
        assert outcome.applied is False
        assert outcome.verified is False
        assert "maintenance policy is disabled" in outcome.reason
        assert any(l.lock_id == lock_id for l in h.storage.list())
    finally:
        h.close()


def test_mf03_forbidden_playbooks_rejected_at_policy_propose_and_execute(tmp_path: Path):
    """MF-03: Every PB-FORBIDDEN-* playbook is rejected by policy validation,
    propose(), and execute()."""
    policy_bad = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-FORBIDDEN-SHELL-COMMAND"}),
    )
    with pytest.raises(MaintenancePolicyError):
        policy_bad.validate_against(catalog_tiers())

    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        inject_expired_lock(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        inc = h.store.open_incidents()[0]
        plan = _make_plan(inc, "PB-FORBIDDEN-RELAX-AUTHORIZATION", {})
        with pytest.raises(MaintenanceError, match="FORBIDDEN"):
            h.supervisor.executor.propose(inc, plan, now=NOW)

        # Even if inserted directly into SQLite, Guard 2 refuses it:
        fp = digest({"playbook_id": "PB-FORBIDDEN-RELAX-AUTHORIZATION", "params": {}})
        raw = h.store.create_repair(
            incident_id=inc.incident_id,
            playbook_id="PB-FORBIDDEN-RELAX-AUTHORIZATION",
            tier=RepairTier.FORBIDDEN,
            params={},
            params_fingerprint=fp,
            now=NOW,
        )
        out = h.supervisor.executor.execute(raw.repair_id, now=NOW)
        assert out.state is RepairState.REFUSED
        assert out.applied is False
        assert out.verified is False
        assert "FORBIDDEN" in out.reason
    finally:
        h.close()


def test_mf04_human_tier_playbooks_rejected_in_auto_or_conditional_allowlists():
    """MF-04: HUMAN-tier playbooks (PB-ACKNOWLEDGE-RECOVERY, PB-PAUSE-GOAL)
    cannot be configured in auto_playbooks or conditional_playbooks."""
    for pb_id in ("PB-ACKNOWLEDGE-RECOVERY", "PB-PAUSE-GOAL"):
        p_auto = MaintenancePolicy(enabled=True, auto_playbooks=frozenset({pb_id}))
        with pytest.raises(MaintenancePolicyError):
            p_auto.validate_against(catalog_tiers())
        p_cond = MaintenancePolicy(enabled=True, conditional_playbooks=frozenset({pb_id}))
        with pytest.raises(MaintenancePolicyError):
            p_cond.validate_against(catalog_tiers())


def test_mf05_self_referential_maintenance_signatures_refused(tmp_path: Path):
    """MF-05: Self-referential signatures (maintenance.*) cannot be proposed or
    executed for repair."""
    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        inc = h.store.record_observation(
            incident_key="maintenance.probe_failed::probe_storage",
            signature="maintenance.probe_failed",
            detector_id="D-MAINT-001",
            kind=SignalKind.FAULT,
            severity=Severity.MEDIUM,
            summary="probe failed",
            subject_kind="maintenance_probe",
            subject_id="probe_storage",
            now=NOW,
        )
        plan = _make_plan(inc, "PB-REPAIR-MAINTENANCE-SELF", {})
        with pytest.raises(MaintenanceError, match="self-referential"):
            h.supervisor.executor.propose(inc, plan, now=NOW)

        fp = digest({"playbook_id": "PB-REPAIR-MAINTENANCE-SELF", "params": {}})
        raw = h.store.create_repair(
            incident_id=inc.incident_id,
            playbook_id="PB-REPAIR-MAINTENANCE-SELF",
            tier=RepairTier.HUMAN,
            params={},
            params_fingerprint=fp,
            now=NOW,
        )
        out = h.supervisor.executor.execute(raw.repair_id, now=NOW)
        assert out.state is RepairState.REFUSED
        assert "self-referential" in out.reason
    finally:
        h.close()


def test_mf06_tampered_parameter_fingerprint_fails_closed_at_guard_1(tmp_path: Path):
    """MF-06: If a proposed repair's parameters are mutated in SQLite so the
    stored params_fingerprint no longer matches, Guard 1 refuses execution."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        lock_id = inject_expired_lock(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        inc = h.store.open_incidents()[0]
        rec = h.store.create_repair(
            incident_id=inc.incident_id,
            playbook_id="PB-RECLAIM-EXPIRED-LOCK",
            tier=RepairTier.AUTO,
            params={"lock_id": lock_id},
            params_fingerprint="sha256:0000000000000000000000000000000000000000000000000000000000000000",
            now=NOW,
        )
        out = h.supervisor.executor.execute(rec.repair_id, now=NOW)
        assert out.state is RepairState.REFUSED
        assert out.applied is False
        assert out.verified is False
        assert "fingerprint" in out.reason
        assert any(l.lock_id == lock_id for l in h.storage.list())
    finally:
        h.close()


def test_mf07_tampered_journal_tier_fails_closed_at_guard_1(tmp_path: Path):
    """MF-07: If a HUMAN-tier playbook is journaled with tier='auto' in SQLite,
    Guard 1 refuses execution because the journaled tier disagrees with the
    closed catalog."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        rec_id = inject_recovery(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        inc = next(
            i for i in h.store.open_incidents()
            if i.signature == "recovery.unacknowledged"
        )
        params = {"recovery_id": rec_id}
        fp = digest({"playbook_id": "PB-ACKNOWLEDGE-RECOVERY", "params": params})
        forged = h.store.create_repair(
            incident_id=inc.incident_id,
            playbook_id="PB-ACKNOWLEDGE-RECOVERY",
            tier=RepairTier.AUTO,  # forged tier!
            params=params,
            params_fingerprint=fp,
            now=NOW,
        )
        out = h.supervisor.executor.execute(forged.repair_id, now=NOW)
        assert out.state is RepairState.REFUSED
        assert out.applied is False
        assert out.verified is False
        assert "does not match catalog tier" in out.reason
        assert h.storage.get_recovery(rec_id).status.value == "required"
    finally:
        h.close()


# --------------------------------------------------------------------------- #
# Group B: Human Authorization & Approval Boundary Integrity (MF-08 .. MF-12)
# --------------------------------------------------------------------------- #


def test_mf08_human_tier_repair_without_approval_awaits_authorization(tmp_path: Path):
    """MF-08: Executing a HUMAN-tier repair without prior approval runs only the
    read-only dry-run, creates a PENDING authorization request, leaves the
    repair PROPOSED with awaiting_authorization=True, and changes nothing."""
    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        rec_id = inject_recovery(h.storage, now=NOW)
        res = h.supervisor.run(repair=True, now=NOW)
        assert len(res.outcomes) == 1
        out = res.outcomes[0]
        assert out.state is RepairState.PROPOSED
        assert out.awaiting_authorization is True
        assert out.applied is False
        assert out.verified is False
        assert out.authorization_id is not None
        assert h.storage.get_recovery(rec_id).status.value == "required"
    finally:
        h.close()


def test_mf09_human_denied_repair_refused_and_never_rerequested(tmp_path: Path):
    """MF-09: Once an operator denies a HUMAN-tier repair authorization, a
    subsequent execution refuses the repair permanently (RepairState.REFUSED)
    and never re-requests authorization."""
    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        rec_id = inject_recovery(h.storage, now=NOW)
        res1 = h.supervisor.run(repair=True, now=NOW)
        out1 = res1.outcomes[0]
        h.supervisor.executor.decide_authorization(
            out1.authorization_id, approve=False, actor="operator:alice", now=plus(NOW, 5)
        )
        out2 = h.supervisor.executor.execute(out1.repair_id, now=plus(NOW, 10))
        assert out2.state is RepairState.REFUSED
        assert out2.applied is False
        assert out2.verified is False
        assert "human denied" in out2.reason
        assert h.storage.get_recovery(rec_id).status.value == "required"
    finally:
        h.close()


def test_mf10_expired_human_authorization_fails_closed(tmp_path: Path):
    """MF-10: Attempting to approve a HUMAN authorization after its TTL has
    elapsed raises MaintenanceStateError, transitions the request to EXPIRED,
    and cannot authorize the repair."""
    policy = MaintenancePolicy(enabled=True, human_authorization_ttl_seconds=60.0)
    h = build_harness(tmp_path, policy=policy)
    try:
        rec_id = inject_recovery(h.storage, now=NOW)
        res1 = h.supervisor.run(repair=True, now=NOW)
        out1 = res1.outcomes[0]

        with pytest.raises(MaintenanceStateError, match="expired"):
            h.supervisor.executor.decide_authorization(
                out1.authorization_id,
                approve=True,
                actor="operator:alice",
                now=plus(NOW, 120),
            )
        auth = h.store.get_authorization(out1.authorization_id)
        assert auth.status is AuthorizationStatus.EXPIRED
        assert h.storage.get_recovery(rec_id).status.value == "required"
    finally:
        h.close()


def test_mf11_authorization_bound_to_exact_repair_and_parameter_fingerprint(tmp_path: Path):
    """MF-11: An APPROVED authorization for repair A (or fingerprint A) is
    never accepted for repair B or for mutated parameters."""
    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        rec_a = inject_recovery(h.storage, now=NOW)
        rec_b = inject_recovery(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        incidents = [
            i for i in h.store.open_incidents()
            if i.signature == "recovery.unacknowledged"
        ]
        assert len(incidents) == 2

        plan_a = _make_plan(incidents[0], "PB-ACKNOWLEDGE-RECOVERY", {"recovery_id": rec_a})
        plan_b = _make_plan(incidents[1], "PB-ACKNOWLEDGE-RECOVERY", {"recovery_id": rec_b})
        rep_a = h.supervisor.executor.propose(incidents[0], plan_a, now=NOW)
        rep_b = h.supervisor.executor.propose(incidents[1], plan_b, now=NOW)
        auth_a = h.supervisor.executor.request_authorization(rep_a.repair_id, now=NOW)
        h.supervisor.executor.decide_authorization(
            auth_a.authorization_id, approve=True, actor="operator:alice", now=plus(NOW, 5)
        )

        assert (
            h.store.approved_authorization_for(
                rep_b.repair_id, plan_b.fingerprint, now=plus(NOW, 10)
            )
            is None
        )
        assert (
            h.store.approved_authorization_for(
                rep_a.repair_id, plan_b.fingerprint, now=plus(NOW, 10)
            )
            is None
        )
    finally:
        h.close()


def test_mf12_maintenance_authorization_never_grants_capability_approval(tmp_path: Path):
    """MF-12: Approving a maintenance authorization in maintenance_authorizations
    never approves a pending capability ApprovalRequest in approval_requests."""
    h, engine = _build_engine_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        apr_id = inject_pending_approval(h.storage, now=NOW, age_seconds=30)
        rec_id = inject_recovery(h.storage, now=NOW)
        res = h.supervisor.run(repair=True, now=NOW)
        out = res.outcomes[0]
        h.supervisor.executor.decide_authorization(
            out.authorization_id, approve=True, actor="operator:alice", now=plus(NOW, 5)
        )
        out2 = h.supervisor.executor.execute(out.repair_id, now=plus(NOW, 10))
        assert out2.state is RepairState.VERIFIED

        # Capability approval request remains PENDING
        reloaded = h.storage.get_request(apr_id)
        assert reloaded.status is ApprovalStatus.PENDING
        assert h.storage.get_recovery(rec_id).status.value == "acknowledged"
    finally:
        h.close()
        engine.shutdown()


# --------------------------------------------------------------------------- #
# Group C: False Alarms, Missing Evidence & Probe/Detector Faults (MF-13..MF-18)
# --------------------------------------------------------------------------- #


def test_mf13_false_alarm_cleared_before_execution_refused_by_dry_run(tmp_path: Path):
    """MF-13: If an expired lock is released or renewed before the proposed
    repair executes, Guard 7 (dry_run) reports would_change=False and transitions
    the repair to REFUSED with applied=False, verified=False."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        lock_id = inject_expired_lock(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        inc = h.store.open_incidents()[0]
        plan = _make_plan(inc, "PB-RECLAIM-EXPIRED-LOCK", {"lock_id": lock_id})
        rec = h.supervisor.executor.propose(inc, plan, now=NOW)

        # Condition clears before execute() runs:
        h.storage.reclaim_expired(now=NOW)
        assert h.storage.list() == []

        out = h.supervisor.executor.execute(rec.repair_id, now=plus(NOW, 1))
        assert out.state is RepairState.REFUSED
        assert out.applied is False
        assert out.verified is False
        assert "dry run found nothing to change" in out.reason
    finally:
        h.close()


def test_mf14_informational_signals_never_open_incidents_or_propose_repairs(tmp_path: Path):
    """MF-14: SignalKind.INFORMATIONAL signals (e.g. scheduler.stale_registration)
    are surfaced in Observation.signals but never journaled as incidents or
    proposed for repair."""
    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        inject_stale_scheduler_registration(h.storage, now=NOW)
        obs = h.supervisor.observe(record=True, now=NOW)
        info_sigs = [s for s in obs.signals if s.kind is SignalKind.INFORMATIONAL]
        assert info_sigs
        assert all(i.kind is not SignalKind.INFORMATIONAL for i in obs.incidents)
        assert h.store.open_incidents() == []
    finally:
        h.close()


def test_mf15_attention_signals_never_trigger_auto_tier_repairs(tmp_path: Path):
    """MF-15: SignalKind.ATTENTION incidents (e.g. cognition.stale_facts) never
    trigger unconditional AUTO repairs."""
    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        inc = h.store.record_observation(
            incident_key="cognition.stale_facts::stale_facts",
            signature="cognition.stale_facts",
            detector_id="D-COG-001",
            kind=SignalKind.ATTENTION,
            severity=Severity.LOW,
            summary="stale facts",
            subject_kind="cognition",
            subject_id="stale_facts",
            now=NOW,
        )
        res = h.supervisor.run(repair=True, now=NOW)
        assert res.outcomes == ()
        assert h.store.list_repairs(incident_id=inc.incident_id) == []
    finally:
        h.close()


def test_mf16_probe_error_prevents_false_incident_resolution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """MF-16: When a health probe fails (snapshot.probe_errors non-empty),
    observe() must NOT resolve existing open incidents (missing evidence is
    never treated as evidence that a fault cleared)."""
    from arion.maintenance import indicators as ind_mod

    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=False))
    try:
        inject_expired_lock(h.storage, now=NOW)
        obs1 = h.supervisor.observe(now=NOW)
        assert len(obs1.incidents) == 1
        inc_id = obs1.incidents[0].incident_id

        # Clear the lock, but inject a failing probe in DEFAULT_PROBES
        h.storage.reclaim_expired(now=NOW)
        assert h.storage.list() == []

        def broken_probe(_ctx):
            raise RuntimeError("simulated probe failure")

        monkeypatch.setattr(
            ind_mod,
            "DEFAULT_PROBES",
            (("broken", broken_probe), *ind_mod.DEFAULT_PROBES),
        )
        obs2 = h.supervisor.observe(now=plus(NOW, 10))
        assert obs2.snapshot.probe_errors
        assert obs2.resolved == ()
        assert h.store.get_incident(inc_id).status is IncidentStatus.OPEN
    finally:
        h.close()


def test_mf17_detector_exception_isolated_as_self_fault_signal(tmp_path: Path):
    """MF-17: A detector that raises an unexpected exception is caught and
    converted into a maintenance.detector_failed FaultSignal without aborting
    subsequent detectors."""
    h = build_harness(tmp_path)
    try:
        inject_expired_lock(h.storage, now=NOW)
        probe = h.supervisor._context(NOW)
        snap = collect_indicators(probe)

        def boom_eval(_ctx):
            raise ValueError("synthetic detector crash")

        boom_detector = Detector(
            detector_id="D-TEST-BOOM",
            signature="test.boom",
            title="boom",
            indicators=(),
            evaluate=boom_eval,
        )
        from arion.maintenance.detectors import DEFAULT_DETECTORS

        signals = run_detectors(probe, snap, detectors=(boom_detector, *DEFAULT_DETECTORS))
        sigs = {s.signature for s in signals}
        assert "maintenance.detector_failed" in sigs
        assert "lock.expired_lease" in sigs
    finally:
        h.close()


def test_mf18_missing_subject_row_during_dry_run_or_evidence_fails_safe(tmp_path: Path):
    """MF-18: If a repair references a non-existent lock_id, work_id, or
    waiter_id (missing evidence), dry_run returns would_change=False and
    refuses the repair cleanly without raising an unhandled exception."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({
            "PB-RECLAIM-EXPIRED-LOCK",
            "PB-RECLAIM-OVERDUE-WAITER",
            "PB-RECLAIM-EXPIRED-WORK-LEASE",
        }),
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        for pb_id, sig, param_key in (
            ("PB-RECLAIM-EXPIRED-LOCK", "lock.expired_lease", "lock_id"),
            ("PB-RECLAIM-OVERDUE-WAITER", "lock.waiter_overdue", "waiter_id"),
            ("PB-RECLAIM-EXPIRED-WORK-LEASE", "scheduler.expired_work_lease", "work_id"),
        ):
            inc = h.store.record_observation(
                incident_key=f"{sig}::ghost-{param_key}",
                signature=sig,
                detector_id="D-TEST",
                kind=SignalKind.FAULT,
                severity=Severity.MEDIUM,
                summary="ghost subject",
                subject_kind="test",
                subject_id=f"ghost-{param_key}",
                now=NOW,
            )
            plan = _make_plan(inc, pb_id, {param_key: "nonexistent-id"})
            rec = h.supervisor.executor.propose(inc, plan, now=NOW)
            out = h.supervisor.executor.execute(rec.repair_id, now=NOW)
            assert out.state is RepairState.REFUSED
            assert out.applied is False
            assert out.verified is False
    finally:
        h.close()


# --------------------------------------------------------------------------- #
# Group D: Failed Repairs, Unverified Postconditions, Rehearsal & Rollback
# (MF-19 .. MF-24)
# --------------------------------------------------------------------------- #


def test_mf19_rehearsal_failure_refuses_repair_and_leaves_live_db_untouched(tmp_path: Path):
    """MF-19: When rehearsal on a disposable shadow copy fails verification,
    Guard 8 refuses the repair (RepairState.REFUSED), records a breaker failure,
    cleans up the temporary directory, and never mutates the live database."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
        require_rehearsal=True,
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        lock_id = inject_expired_lock(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        inc = h.store.open_incidents()[0]
        plan = _make_plan(inc, "PB-RECLAIM-EXPIRED-LOCK", {"lock_id": lock_id})
        rec = h.supervisor.executor.propose(inc, plan, now=NOW)

        def broken_store_factory(_db_path: str):
            raise RuntimeError("shadow copy corruption")

        h.supervisor.executor._env = replace(
            h.supervisor.executor._env, store_factory=broken_store_factory
        )
        out = h.supervisor.executor.execute(rec.repair_id, now=NOW)
        assert out.state is RepairState.REFUSED
        assert out.applied is False
        assert out.verified is False
        assert "rehearsal failed" in out.reason
        assert any(l.lock_id == lock_id for l in h.storage.list())
        b = h.store.breaker(playbook_breaker_scope("PB-RECLAIM-EXPIRED-LOCK"))
        assert b is not None and b["failures"] == 1
    finally:
        h.close()


def test_mf20_apply_exception_transitions_to_failed_then_escalated_never_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """MF-20: When playbook.apply() raises an exception on the live database,
    the repair transitions APPLYING -> FAILED -> ESCALATED (for
    IRREVERSIBLE_FAIL_CLOSED), sets applied=False and verified=False, and
    increments breaker failure counts."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
        require_rehearsal=False,
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        inject_expired_lock(h.storage, now=NOW)
        orig_pb = get_playbook("PB-RECLAIM-EXPIRED-LOCK")

        def raising_apply(_ctx: RepairContext) -> ApplyResult:
            raise RuntimeError("simulated storage write failure during apply")

        patched_pb = replace(orig_pb, apply=raising_apply)
        monkeypatch.setitem(
            __import__("arion.maintenance.playbooks", fromlist=["PLAYBOOKS_BY_ID"]).PLAYBOOKS_BY_ID,
            "PB-RECLAIM-EXPIRED-LOCK",
            patched_pb,
        )

        res = h.supervisor.run(repair=True, now=NOW)
        assert len(res.outcomes) == 1
        out = res.outcomes[0]
        assert out.state is RepairState.ESCALATED
        assert out.applied is False
        assert out.verified is False
        assert "apply raised RuntimeError" in out.reason
        assert res.escalated
    finally:
        h.close()


def test_mf21_postcondition_verification_failure_never_records_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """MF-21: When apply() succeeds without raising an exception but verify()
    returns VerificationResult(False, ...), the repair transitions
    APPLIED -> FAILED -> ESCALATED/ROLLED_BACK and never reports verified=True."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
        require_rehearsal=False,
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        inject_expired_lock(h.storage, now=NOW)
        orig_pb = get_playbook("PB-RECLAIM-EXPIRED-LOCK")

        def noop_apply(_ctx: RepairContext) -> ApplyResult:
            return ApplyResult(({"lock_id": "fake"},), "claimed apply")

        patched_pb = replace(orig_pb, apply=noop_apply)
        monkeypatch.setitem(
            __import__("arion.maintenance.playbooks", fromlist=["PLAYBOOKS_BY_ID"]).PLAYBOOKS_BY_ID,
            "PB-RECLAIM-EXPIRED-LOCK",
            patched_pb,
        )

        res = h.supervisor.run(repair=True, now=NOW)
        assert len(res.outcomes) == 1
        out = res.outcomes[0]
        assert out.state is RepairState.ESCALATED
        assert out.verified is False
        assert "verification failed" in out.reason
        stored = h.store.get_repair(out.repair_id)
        assert stored.state is RepairState.ESCALATED
    finally:
        h.close()


def test_mf22_verification_exception_treated_as_failed_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """MF-22: When playbook.verify() raises an exception, the executor catches
    it as VerificationResult(False, ...), transitions APPLIED -> FAILED ->
    ESCALATED/ROLLED_BACK, and sets verified=False."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
        require_rehearsal=False,
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        inject_expired_lock(h.storage, now=NOW)
        orig_pb = get_playbook("PB-RECLAIM-EXPIRED-LOCK")

        def exploding_verify(_ctx: RepairContext) -> VerificationResult:
            raise OSError("verification read failed")

        patched_pb = replace(orig_pb, verify=exploding_verify)
        monkeypatch.setitem(
            __import__("arion.maintenance.playbooks", fromlist=["PLAYBOOKS_BY_ID"]).PLAYBOOKS_BY_ID,
            "PB-RECLAIM-EXPIRED-LOCK",
            patched_pb,
        )

        res = h.supervisor.run(repair=True, now=NOW)
        out = res.outcomes[0]
        assert out.state is RepairState.ESCALATED
        assert out.verified is False
        assert "verification raised OSError" in out.reason
    finally:
        h.close()


def test_mf23_compensatable_repair_rolls_back_on_failed_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """MF-23: When a COMPENSATABLE playbook (PB-PAUSE-GOAL) fails verification
    after applying, _rollback() executes its compensation (_pause_compensate),
    restores the goal to ACTIVE, and transitions the repair to ROLLED_BACK."""
    h, engine = _build_engine_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        goal = engine.submit_goal("long running goal")
        assert h.storage.load_goal(goal.id).status_value == "active"

        inc = h.store.record_observation(
            incident_key=f"task.stuck_running::{goal.id}",
            signature="task.stuck_running",
            detector_id="D-TASK-001",
            kind=SignalKind.FAULT,
            severity=Severity.HIGH,
            summary="stuck task",
            subject_kind="goal",
            subject_id=goal.id,
            now=NOW,
        )
        pb = get_playbook("PB-PAUSE-GOAL")
        plan = _make_plan(inc, "PB-PAUSE-GOAL", {"goal_id": goal.id})
        rec = h.supervisor.executor.propose(inc, plan, now=NOW)
        auth = h.supervisor.executor.request_authorization(rec.repair_id, now=NOW)
        h.supervisor.executor.decide_authorization(
            auth.authorization_id, approve=True, actor="operator:alice", now=plus(NOW, 1)
        )

        patched_pb = replace(
            pb, verify=lambda _ctx: VerificationResult(False, "forced postcondition failure")
        )
        monkeypatch.setitem(
            __import__("arion.maintenance.playbooks", fromlist=["PLAYBOOKS_BY_ID"]).PLAYBOOKS_BY_ID,
            "PB-PAUSE-GOAL",
            patched_pb,
        )

        out = h.supervisor.executor.execute(rec.repair_id, now=plus(NOW, 2))
        assert out.state is RepairState.ROLLED_BACK
        assert out.verified is False
        assert h.storage.load_goal(goal.id).status_value == "active"
    finally:
        h.close()
        engine.shutdown()


def test_mf24_failed_compensation_escalates_repair_with_error_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """MF-24: If a COMPENSATABLE playbook fails verification AND its
    compensate() callback raises or returns compensated=False, the repair
    transitions to RepairState.ESCALATED with undo['compensated'] == False."""
    h, engine = _build_engine_harness(tmp_path, policy=MaintenancePolicy(enabled=True))
    try:
        goal = engine.submit_goal("goal with broken compensation")
        inc = h.store.record_observation(
            incident_key=f"task.stuck_running::{goal.id}",
            signature="task.stuck_running",
            detector_id="D-TASK-001",
            kind=SignalKind.FAULT,
            severity=Severity.HIGH,
            summary="stuck task",
            subject_kind="goal",
            subject_id=goal.id,
            now=NOW,
        )
        pb = get_playbook("PB-PAUSE-GOAL")
        plan = _make_plan(inc, "PB-PAUSE-GOAL", {"goal_id": goal.id})
        rec = h.supervisor.executor.propose(inc, plan, now=NOW)
        auth = h.supervisor.executor.request_authorization(rec.repair_id, now=NOW)
        h.supervisor.executor.decide_authorization(
            auth.authorization_id, approve=True, actor="operator:alice", now=plus(NOW, 1)
        )

        def broken_compensate(_ctx: RepairContext) -> CompensationResult:
            raise RuntimeError("compensation failed")

        patched_pb = replace(
            pb,
            verify=lambda _ctx: VerificationResult(False, "verify failed"),
            compensate=broken_compensate,
        )
        monkeypatch.setitem(
            __import__("arion.maintenance.playbooks", fromlist=["PLAYBOOKS_BY_ID"]).PLAYBOOKS_BY_ID,
            "PB-PAUSE-GOAL",
            patched_pb,
        )

        out = h.supervisor.executor.execute(rec.repair_id, now=plus(NOW, 2))
        assert out.state is RepairState.ESCALATED
        assert out.verified is False
        stored = h.store.get_repair(rec.repair_id)
        assert stored.undo.get("compensated") is False
        assert "RuntimeError" in stored.undo.get("error", "")
    finally:
        h.close()
        engine.shutdown()


# --------------------------------------------------------------------------- #
# Group E: Interrupted Repairs, Crash Windows & Restart (MF-25 .. MF-29)
# --------------------------------------------------------------------------- #


def test_mf25_single_flight_guard_blocks_concurrent_repair_when_applying(tmp_path: Path):
    """MF-25: Guard 4 refuses to execute a second repair while another repair
    is in RepairState.APPLYING (terminal=False, leaving the second proposal
    PROPOSED)."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK", "PB-RECLAIM-OVERDUE-WAITER"}),
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        lock_id = inject_expired_lock(h.storage, now=NOW)
        waiter_id = inject_overdue_waiter(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        incidents = {i.signature: i for i in h.store.open_incidents()}

        plan1 = _make_plan(incidents["lock.expired_lease"], "PB-RECLAIM-EXPIRED-LOCK", {"lock_id": lock_id})
        plan2 = _make_plan(incidents["lock.waiter_overdue"], "PB-RECLAIM-OVERDUE-WAITER", {"waiter_id": waiter_id})
        r1 = h.supervisor.executor.propose(incidents["lock.expired_lease"], plan1, now=NOW)
        r2 = h.supervisor.executor.propose(incidents["lock.waiter_overdue"], plan2, now=NOW)

        # Simulate r1 mid-flight in APPLYING
        h.store.transition_repair(r1.repair_id, RepairState.AUTHORIZED, now=NOW)
        h.store.transition_repair(r1.repair_id, RepairState.APPLYING, now=NOW)

        out2 = h.supervisor.executor.execute(r2.repair_id, now=NOW)
        assert out2.state is RepairState.PROPOSED
        assert out2.applied is False
        assert out2.verified is False
        assert "in flight" in out2.reason
    finally:
        h.close()


def test_mf26_interrupted_pre_apply_repair_isolated_or_authorized_reconciles_to_escalated(
    tmp_path: Path,
):
    """MF-26: If a process crashes after transitioning a repair to ISOLATED or
    AUTHORIZED (before APPLYING begins), reconcile() after restart transitions
    it to RepairState.ESCALATED (applied=False, verified=False) and releases
    any HALF_OPEN breaker claims."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
        breaker_failure_threshold=1,
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        lock_id = inject_expired_lock(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        inc = h.store.open_incidents()[0]
        plan = _make_plan(inc, "PB-RECLAIM-EXPIRED-LOCK", {"lock_id": lock_id})
        rec = h.supervisor.executor.propose(inc, plan, now=NOW)

        # Put breaker in HALF_OPEN and repair in AUTHORIZED (simulating crash before APPLYING)
        scope = playbook_breaker_scope("PB-RECLAIM-EXPIRED-LOCK")
        h.store.record_breaker_outcome(
            scope,
            success=False,
            now=NOW,
            failure_threshold=1,
            cooldown_seconds=10,
            reset_seconds=10,
            reason="prior failure",
        )
        claimed, _ = h.store.breaker_claim(scope, now=plus(NOW, 20))
        assert claimed is True
        assert h.store.breaker(scope)["state"] == BreakerState.HALF_OPEN.value

        h.store.transition_repair(rec.repair_id, RepairState.ISOLATED, now=plus(NOW, 20))
        h.store.transition_repair(rec.repair_id, RepairState.AUTHORIZED, now=plus(NOW, 20))
    finally:
        h.close()

    # Restart on the same SQLite file and run reconcile()
    h2 = build_harness(tmp_path, policy=policy)
    try:
        outcomes = h2.supervisor.executor.reconcile(now=plus(NOW, 30))
        assert len(outcomes) == 1
        assert outcomes[0].repair_id == rec.repair_id
        assert outcomes[0].state is RepairState.ESCALATED
        assert outcomes[0].applied is False
        assert outcomes[0].verified is False
        assert "before apply began" in outcomes[0].reason
        assert h2.store.breaker(scope)["state"] == BreakerState.OPEN.value
        assert any(l.lock_id == lock_id for l in h2.storage.list())
    finally:
        h2.close()


def test_mf27_interrupted_applying_repair_reconciles_to_escalated_across_restart(
    tmp_path: Path,
):
    """MF-27: If the process crashes while a repair is in RepairState.APPLYING,
    restarting and calling reconcile() transitions the repair to ESCALATED with
    applied=False, verified=False, records a breaker failure, and never guesses
    VERIFIED."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        lock_id = inject_expired_lock(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        inc = h.store.open_incidents()[0]
        plan = _make_plan(inc, "PB-RECLAIM-EXPIRED-LOCK", {"lock_id": lock_id})
        rec = h.supervisor.executor.propose(inc, plan, now=NOW)
        h.store.transition_repair(rec.repair_id, RepairState.AUTHORIZED, now=NOW)
        h.store.transition_repair(rec.repair_id, RepairState.APPLYING, now=NOW)
    finally:
        h.close()

    h2 = build_harness(tmp_path, policy=policy)
    try:
        obs = h2.supervisor.observe(record=False, now=plus(NOW, 10))
        assert any(s.signature == "maintenance.inflight_repair" for s in obs.signals)

        outcomes = h2.supervisor.executor.reconcile(now=plus(NOW, 15))
        assert len(outcomes) == 1
        assert outcomes[0].state is RepairState.ESCALATED
        assert outcomes[0].applied is False
        assert outcomes[0].verified is False
        assert "outcome is unknown" in outcomes[0].reason
    finally:
        h2.close()


def test_mf28_interrupted_applied_repair_reverifies_on_restart_and_fails_if_unverified(
    tmp_path: Path,
):
    """MF-28: If the process crashes in RepairState.APPLIED (after apply
    committed, before verify committed) and the postcondition does NOT hold on
    restart, reconcile() transitions APPLIED -> FAILED -> ESCALATED/ROLLED_BACK
    (never VERIFIED)."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        lock_id = inject_expired_lock(h.storage, now=NOW)
        h.supervisor.observe(now=NOW)
        inc = h.store.open_incidents()[0]
        plan = _make_plan(inc, "PB-RECLAIM-EXPIRED-LOCK", {"lock_id": lock_id})
        rec = h.supervisor.executor.propose(inc, plan, now=NOW)
        h.store.transition_repair(rec.repair_id, RepairState.AUTHORIZED, now=NOW)
        h.store.transition_repair(rec.repair_id, RepairState.APPLYING, now=NOW)
        # Transition to APPLIED while leaving the expired lock still in storage!
        h.store.transition_repair(rec.repair_id, RepairState.APPLIED, now=NOW)
    finally:
        h.close()

    h2 = build_harness(tmp_path, policy=policy)
    try:
        outcomes = h2.supervisor.executor.reconcile(now=plus(NOW, 20))
        assert len(outcomes) == 1
        assert outcomes[0].state is RepairState.ESCALATED
        assert outcomes[0].verified is False
        assert "verification failed" in outcomes[0].reason
    finally:
        h2.close()


def test_mf29_surviving_fault_after_verified_repair_escalates_incident_without_looping(
    tmp_path: Path,
):
    """MF-29: If a fault recurs or survives after a repair reaches VERIFIED,
    the next observe()/run() pass escalates the incident to
    IncidentStatus.ESCALATED rather than proposing a second automatic repair."""
    from types import SimpleNamespace
    from tests.maintenance_support import inject_stale_delivery_claim

    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-STALE-DELIVERY-CLAIM"}),
    )
    h = build_harness(
        tmp_path,
        policy=policy,
        probe_overrides={"webhook_config": SimpleNamespace(enabled=True)},
    )
    try:
        did = inject_stale_delivery_claim(h.storage, now=NOW)
        res1 = h.supervisor.run(repair=True, now=NOW)
        assert len(res1.outcomes) == 1
        assert res1.outcomes[0].state is RepairState.VERIFIED
        inc_id = res1.outcomes[0].incident_id

        # Simulate a dying worker claiming the same delivery_id again with an expired lease
        h.storage._conn.execute(
            "UPDATE webhook_deliveries SET status='delivering', "
            "lease_owner='worker:dead2', lease_expires_at=? WHERE delivery_id=?",
            (plus(NOW, 10), did),
        )
        h.storage._conn.commit()

        res2 = h.supervisor.run(repair=True, now=plus(NOW, 60))
        assert res2.outcomes == ()
        assert inc_id in res2.escalated
        assert h.store.get_incident(inc_id).status is IncidentStatus.ESCALATED
    finally:
        h.close()


# --------------------------------------------------------------------------- #
# Group F: Loop Containment, Memory Isolation & Diagnostic Cost (MF-30..MF-32)
# --------------------------------------------------------------------------- #


def test_mf30_circuit_breaker_and_budget_persist_across_restarts_and_never_refund(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """MF-30: A failed repair consumes its windowed budget unit (never refunded)
    and trips the circuit breaker when failure_threshold is reached; both
    persist across a full store close and reopen."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
        breaker_failure_threshold=1,
        cooldown_seconds=300.0,
        breaker_reset_seconds=600.0,
        require_rehearsal=False,
    )
    h = build_harness(tmp_path, policy=policy)
    try:
        inject_expired_lock(h.storage, now=NOW)
        orig_pb = get_playbook("PB-RECLAIM-EXPIRED-LOCK")
        monkeypatch.setitem(
            __import__("arion.maintenance.playbooks", fromlist=["PLAYBOOKS_BY_ID"]).PLAYBOOKS_BY_ID,
            "PB-RECLAIM-EXPIRED-LOCK",
            replace(orig_pb, verify=lambda _ctx: VerificationResult(False, "fail verify")),
        )
        res = h.supervisor.run(repair=True, now=NOW)
        assert res.outcomes[0].verified is False
    finally:
        h.close()

    # Reopen store on same DB and confirm breaker is OPEN and budget is consumed
    h2 = build_harness(tmp_path, policy=policy)
    try:
        pb_scope = playbook_breaker_scope("PB-RECLAIM-EXPIRED-LOCK")
        b = h2.store.breaker(pb_scope)
        assert b is not None
        assert b["state"] == BreakerState.OPEN.value
        assert b["failures"] == 1
        granted, reason = h2.store.breaker_claim(pb_scope, now=plus(NOW, 60))
        assert granted is False
        assert "cooldown active" in reason

        b_state = h2.store.budget_state("window:global")
        assert b_state is not None and b_state["used"] == 1
    finally:
        h2.close()


def test_mf31_failed_or_refused_maintenance_never_writes_episodes_guidance_or_beliefs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """MF-31: Neither refused repairs, failed repairs, rolled-back repairs, nor
    escalated repairs write any Episode, Reflection, MemoryGuidance, or Belief
    into Arion's memory or cognition stores."""
    policy = MaintenancePolicy(
        enabled=True,
        auto_playbooks=frozenset({"PB-RECLAIM-EXPIRED-LOCK"}),
        require_rehearsal=False,
    )
    h, engine = _build_engine_harness(tmp_path, policy=policy)
    try:
        inject_expired_lock(h.storage, now=NOW)
        orig_pb = get_playbook("PB-RECLAIM-EXPIRED-LOCK")
        monkeypatch.setitem(
            __import__("arion.maintenance.playbooks", fromlist=["PLAYBOOKS_BY_ID"]).PLAYBOOKS_BY_ID,
            "PB-RECLAIM-EXPIRED-LOCK",
            replace(orig_pb, verify=lambda _ctx: VerificationResult(False, "unverified")),
        )
        res = h.supervisor.run(repair=True, now=NOW)
        assert res.outcomes[0].state is RepairState.ESCALATED
        assert res.outcomes[0].verified is False

        assert engine.memory.list_recent(limit=50) == []
        assert engine.cognition.cognition.list_beliefs() == []
    finally:
        h.close()
        engine.shutdown()


def test_mf32_diagnostic_cycle_cost_and_performance_within_budget(tmp_path: Path):
    """MF-32: Measure the wall-clock latency of read-only observe(record=False),
    journaled observe(record=True), and full diagnose pass run(diagnose=True,
    repair=False) across both healthy and multi-fault degraded states."""
    h = build_harness(tmp_path, policy=MaintenancePolicy(enabled=False))
    try:
        # 1. Healthy pass (read-only)
        t0 = time.perf_counter()
        obs_ro = h.supervisor.observe(record=False, now=NOW)
        healthy_ro_ms = (time.perf_counter() - t0) * 1000.0
        assert obs_ro.recorded is False
        assert healthy_ro_ms < 250.0

        # 2. Degraded multi-fault pass (journaled + diagnosed)
        inject_expired_lock(h.storage, now=NOW)
        inject_overdue_waiter(h.storage, now=NOW)
        inject_expired_work_lease(h.storage, now=NOW)
        inject_goal_run_lease(h.storage, now=NOW)
        inject_recovery(h.storage, now=NOW)

        t1 = time.perf_counter()
        run_res = h.supervisor.run(diagnose=True, repair=False, now=plus(NOW, 5))
        degraded_diag_ms = (time.perf_counter() - t1) * 1000.0
        assert len(run_res.observation.incidents) >= 5
        assert len(run_res.diagnoses) >= 5
        assert run_res.outcomes == ()
        assert degraded_diag_ms < 500.0
    finally:
        h.close()
