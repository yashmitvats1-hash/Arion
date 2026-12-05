"""Detector, classification and evidence tests (ADR-TBD (Agent 8) D3/D4).

Every fault is a real durable row in a temporary database.  The assertions are
about determinism, deduplication, precedence, bounds and disclosure - never
about a mocked call sequence.
"""

from __future__ import annotations

import pytest

from arion.maintenance import (
    DEFAULT_DETECTORS,
    SELF_REFERENCE_SIGNATURES,
    DetectionContext,
    Detector,
    EvidenceCollector,
    FaultClass,
    IncidentHistory,
    Indicator,
    IndicatorSnapshot,
    ProbeContext,
    Severity,
    SignalKind,
    Temporal,
    classify,
    classify_signal,
    collect_indicators,
    run_detectors,
)
from arion.maintenance.classification import ClassificationInput
from arion.maintenance.models import FaultSignal, HealthLevel
from arion.state.models import PlanStep, StepStatus, TaskStatus

from maintenance_support import (
    NOW,
    build_harness,
    inject_audit_event,
    inject_dead_letter,
    inject_dead_scheduler_queue,
    inject_expired_lock,
    inject_expired_work_lease,
    inject_goal,
    inject_goal_run_lease,
    inject_live_lock,
    inject_orphan_awaiting_task,
    inject_orphan_work_row,
    inject_overdue_waiter,
    inject_pending_approval,
    inject_recovery,
    inject_stale_delivery_claim,
    inject_task,
    inject_terminal_task_with_live_work,
    plus,
    uid,
)


def _signals(tmp_path, **kwargs):
    harness = build_harness(tmp_path, **kwargs)
    snapshot = collect_indicators(harness.probe)
    return harness, run_detectors(harness.probe, snapshot)


def _by_signature(signals):
    return {s.signature: s for s in signals}


# --------------------------------------------------------------------------- #
# detectors
# --------------------------------------------------------------------------- #


def test_a_clean_database_produces_no_fault_signals(tmp_path):
    harness, signals = _signals(tmp_path)
    faults = [s for s in signals if s.kind is SignalKind.FAULT]
    assert faults == []
    assert harness.probe is not None


def test_expired_lock_is_detected_with_a_stable_incident_key(tmp_path):
    harness = build_harness(tmp_path)
    lock_id = inject_expired_lock(harness.storage)
    signals = run_detectors(harness.probe, collect_indicators(harness.probe))
    signal = _by_signature(signals)["lock.expired_lease"]
    assert signal.subject_kind == "lock" and signal.subject_id == lock_id
    assert signal.kind is SignalKind.FAULT
    assert signal.severity in (Severity.MEDIUM, Severity.HIGH)
    assert signal.detail["owner_id"] == "worker:dead"
    # The same state yields the same key (deduplication is deterministic).
    again = run_detectors(harness.probe, collect_indicators(harness.probe))
    assert _by_signature(again)["lock.expired_lease"].incident_key == signal.incident_key


def test_live_lock_is_not_reported(tmp_path):
    harness = build_harness(tmp_path)
    inject_live_lock(harness.storage)
    signals = run_detectors(harness.probe, collect_indicators(harness.probe))
    assert "lock.expired_lease" not in _by_signature(signals)


def test_overdue_waiter_is_detected_and_a_fresh_one_is_not(tmp_path):
    harness = build_harness(tmp_path)
    overdue = inject_overdue_waiter(harness.storage)
    fresh = harness.storage.enqueue_waiter(
        resource_kind="filesystem:path", resource="docs/other.md",
        task_id=uid("task"), goal_id=None, step_index=0,
        deadline=plus(NOW, 600), now=NOW)
    signals = run_detectors(harness.probe, collect_indicators(harness.probe))
    signal = _by_signature(signals)["lock.waiter_overdue"]
    assert signal.subject_id == overdue
    assert fresh.waiter_id not in {s.subject_id for s in signals}


def test_expired_work_lease_and_dead_scheduler_queue(tmp_path):
    harness = build_harness(tmp_path)
    work_id = inject_expired_work_lease(harness.storage)
    queued = inject_dead_scheduler_queue(harness.storage)
    signals = _by_signature(run_detectors(harness.probe,
                                          collect_indicators(harness.probe)))
    assert signals["scheduler.expired_work_lease"].subject_id == work_id
    dead = signals["scheduler.dead_scheduler_queue"]
    assert dead.subject_id == "sched-dead"
    assert dead.detail["queued_count"] == len(queued)
    assert sorted(dead.detail["work_ids"]) == sorted(queued)


def test_expired_goal_run_lease_is_detected_separately_from_public_locks(tmp_path):
    harness = build_harness(tmp_path)
    lease_id = inject_goal_run_lease(harness.storage)
    signals = _by_signature(run_detectors(harness.probe,
                                          collect_indicators(harness.probe)))
    assert signals["goal_run.expired_lease"].subject_id == lease_id
    assert "lock.expired_lease" not in signals


def test_stale_delivery_claim_and_dead_letter(tmp_path):
    harness = build_harness(tmp_path)
    claim = inject_stale_delivery_claim(harness.storage)
    dead = inject_dead_letter(harness.storage)
    signals = _by_signature(run_detectors(harness.probe,
                                          collect_indicators(harness.probe)))
    assert signals["notifications.stale_delivery_claim"].subject_id == claim
    assert signals["notifications.dead_letter"].subject_id == dead
    assert signals["notifications.dead_letter"].detail["retry_eligible"] is True


def test_logic_faults_are_detected_as_faults(tmp_path):
    harness = build_harness(tmp_path)
    orphan = inject_orphan_work_row(harness.storage)
    task_id, work_id = inject_terminal_task_with_live_work(harness.storage)
    awaiting = inject_orphan_awaiting_task(harness.storage)
    zero = inject_task(harness.storage, status=TaskStatus.RUNNING, revision=0)
    signals = _by_signature(run_detectors(harness.probe,
                                          collect_indicators(harness.probe)))
    assert signals["scheduler.orphan_work_row"].subject_id == orphan
    assert signals["scheduler.terminal_task_live_work"].subject_id == work_id
    assert signals["approval.orphan_awaiting_task"].subject_id == awaiting
    assert signals["task.revision_zero"].subject_id == zero
    for signature in ("scheduler.orphan_work_row", "scheduler.terminal_task_live_work",
                      "approval.orphan_awaiting_task", "task.revision_zero"):
        assert signals[signature].kind is SignalKind.FAULT
        assert signals[signature].severity is Severity.HIGH


def test_blocked_goal_and_stale_lock_blocker(tmp_path):
    harness = build_harness(tmp_path)
    blocked = inject_goal(harness.storage, status="blocked", blockers=[{
        "key": "missing_capability", "capabilities": ["http.get"],
        "detail": "planner requires unregistered capabilities"}])
    stale = inject_goal(harness.storage, blockers=[{
        "key": "lock_contention", "resource_kind": "filesystem:path",
        "resource": "docs/design.md"}])
    signals = _by_signature(run_detectors(harness.probe,
                                          collect_indicators(harness.probe)))
    assert signals["goal.blocked_missing_capability"].subject_id == blocked
    assert signals["goal.blocked_missing_capability"].detail["capabilities"] == ["http.get"]
    assert signals["goal.stale_lock_blocker"].subject_id == stale
    assert signals["goal.stale_lock_blocker"].kind is SignalKind.ATTENTION


def test_lock_contention_blocker_is_not_stale_while_the_lock_is_live(tmp_path):
    harness = build_harness(tmp_path)
    inject_live_lock(harness.storage, resource="docs/design.md")
    inject_goal(harness.storage, blockers=[{
        "key": "lock_contention", "resource_kind": "filesystem:path",
        "resource": "docs/design.md"}])
    signals = _by_signature(run_detectors(harness.probe,
                                          collect_indicators(harness.probe)))
    assert "goal.stale_lock_blocker" not in signals


def test_unacknowledged_recovery_is_attention_not_a_defect(tmp_path):
    harness = build_harness(tmp_path)
    recovery_id = inject_recovery(harness.storage)
    signal = _by_signature(run_detectors(harness.probe,
                                         collect_indicators(harness.probe)))[
        "recovery.unacknowledged"]
    assert signal.subject_id == recovery_id
    assert signal.kind is SignalKind.ATTENTION


def test_stale_approval_requires_a_configured_ttl(tmp_path):
    harness = build_harness(tmp_path)
    inject_pending_approval(harness.storage, age_seconds=200_000)
    signals = _by_signature(run_detectors(harness.probe,
                                          collect_indicators(harness.probe)))
    assert "approval.stale_pending" not in signals
    # Without a TTL, a long-pending approval is a policy gap instead.
    assert "approval.expiry_policy_missing" in signals


def test_probe_failure_becomes_a_self_referential_signal(tmp_path):
    class BrokenStorage:
        def list_tasks(self, *a, **k):
            raise RuntimeError("storage unavailable")

        def __getattr__(self, name):
            raise AttributeError(name)

    probe = ProbeContext(storage=BrokenStorage(), now=NOW)
    snapshot = collect_indicators(probe)
    assert snapshot.probe_errors
    signals = run_detectors(probe, snapshot)
    assert any(s.signature == "maintenance.probe_failed" for s in signals)
    assert all(s.signature in SELF_REFERENCE_SIGNATURES or s.kind is not SignalKind.FAULT
               or s.signature == "maintenance.probe_failed" for s in signals)


def test_a_raising_detector_is_reported_as_a_detector_failure():
    def boom(ctx: DetectionContext):
        raise ValueError("detector defect")

    detector = Detector(detector_id="D-TEST-001", signature="test.signature",
                        title="raises", indicators=(), evaluate=boom)
    probe = ProbeContext(storage=None, now=NOW)
    signals = run_detectors(probe, IndicatorSnapshot(captured_at=NOW),
                            detectors=(detector,))
    assert len(signals) == 1
    assert signals[0].signature == "maintenance.detector_failed"
    assert signals[0].subject_id == "D-TEST-001"
    assert signals[0].detail["error_type"] == "ValueError"


def test_detector_catalog_is_closed_and_unique():
    ids = [d.detector_id for d in DEFAULT_DETECTORS]
    signatures = [d.signature for d in DEFAULT_DETECTORS]
    assert len(ids) == len(set(ids))
    assert len(signatures) == len(set(signatures))
    assert all(d.detector_id.startswith("D-") for d in DEFAULT_DETECTORS)


def test_self_reference_signatures_are_exactly_the_maintenance_ones():
    assert SELF_REFERENCE_SIGNATURES == frozenset({
        "maintenance.probe_failed", "maintenance.detector_failed",
        "maintenance.inflight_repair", "maintenance.breaker_open",
        "maintenance.pending_authorization"})


# --------------------------------------------------------------------------- #
# classification
# --------------------------------------------------------------------------- #


def _signal(signature: str, *, severity=Severity.MEDIUM, detail=None,
            subject_id="x"):
    return FaultSignal(detector_id="D-TEST", signature=signature,
                       kind=SignalKind.FAULT, severity=severity,
                       summary="s", subject_kind="k", subject_id=subject_id,
                       detail=detail or {}, observed_at=NOW)


SNAPSHOT = IndicatorSnapshot(captured_at=NOW)


def _classify(signal, history=None, now=NOW):
    return classify(ClassificationInput(signal=signal, snapshot=SNAPSHOT,
                                        history=history or IncidentHistory(),
                                        now=now))


def test_logic_precedes_every_other_class():
    result = _classify(_signal("scheduler.orphan_work_row"))
    assert result.fault_class is FaultClass.LOGIC
    assert result.confidence == 0.9
    assert any(r.startswith("R-LOGIC-001") for r in result.rationale)


def test_typed_invariant_error_in_evidence_is_a_logic_fault():
    result = _classify(_signal("scheduler.expired_work_lease",
                               detail={"error_type": "SchedulerStateError"}))
    assert result.fault_class is FaultClass.LOGIC
    assert any("R-LOGIC-002" in r for r in result.rationale)


def test_configuration_dependency_persistent_transient_precedence():
    assert _classify(_signal("goal.blocked_missing_capability")).fault_class is FaultClass.CONFIGURATION
    assert _classify(_signal("events.sink_failure")).fault_class is FaultClass.DEPENDENCY
    assert _classify(_signal("task.stuck_running")).fault_class is FaultClass.PERSISTENT
    assert _classify(_signal("lock.expired_lease")).fault_class is FaultClass.TRANSIENT


def test_provider_auth_is_configuration_and_unavailable_is_dependency():
    auth = _classify(_signal("model.provider_error", detail={"categories": ["provider_auth"]}))
    unavailable = _classify(_signal("model.provider_error",
                                    detail={"categories": ["provider_unavailable"]}))
    assert auth.fault_class is FaultClass.CONFIGURATION
    assert unavailable.fault_class is FaultClass.DEPENDENCY


def test_recurring_transient_becomes_persistent_and_keeps_the_transient_tag():
    history = IncidentHistory(observation_count=4, consecutive_count=4,
                              first_seen_at=plus(NOW, -60), reopened_count=1)
    result = _classify(_signal("lock.expired_lease"), history)
    assert result.fault_class is FaultClass.PERSISTENT
    assert "transient" in result.tags
    assert result.temporal is Temporal.RECURRING


def test_repeated_observation_alone_makes_a_fault_persistent():
    history = IncidentHistory(observation_count=3, consecutive_count=3,
                              first_seen_at=plus(NOW, -10))
    result = _classify(_signal("lock.expired_lease"), history)
    assert result.fault_class is FaultClass.PERSISTENT
    assert result.temporal is Temporal.PERSISTENT


def test_age_alone_makes_a_fault_persistent():
    history = IncidentHistory(first_seen_at=plus(NOW, -901))
    result = _classify(_signal("lock.expired_lease"), history)
    assert result.fault_class is FaultClass.PERSISTENT


def test_confidence_is_deterministic_and_bounded():
    fresh = _classify(_signal("lock.expired_lease"))
    repeated = _classify(_signal("lock.expired_lease"),
                         IncidentHistory(consecutive_count=2))
    battered = _classify(
        _signal("lock.expired_lease"),
        IncidentHistory(consecutive_count=5, reopened_count=3, prior_failed_repairs=3))
    assert fresh.confidence == 0.8
    assert repeated.confidence == pytest.approx(0.85)
    assert battered.confidence == pytest.approx(0.65)
    assert 0.05 <= battered.confidence <= 0.99
    # Same input, same output.
    assert _classify(_signal("lock.expired_lease")).to_dict() == fresh.to_dict()


def test_blast_radius_and_severity_are_carried_through():
    result = _classify(_signal("storage.integrity_failed", severity=Severity.CRITICAL))
    assert result.blast_radius.value == "system"
    assert result.severity is Severity.CRITICAL


def test_classify_signal_wrapper_matches_classify():
    signal = _signal("lock.expired_lease")
    assert (classify_signal(signal, SNAPSHOT, now=NOW).to_dict()
            == _classify(signal).to_dict())


# --------------------------------------------------------------------------- #
# evidence
# --------------------------------------------------------------------------- #


def test_evidence_is_bounded_and_omits_step_params_and_results(tmp_path):
    harness = build_harness(tmp_path)
    secret = "SECRET-CONTENT-abc123"
    task_id = inject_task(
        harness.storage, status=TaskStatus.RUNNING, updated_at=plus(NOW, -3600),
        steps=[PlanStep(index=0, intent="write", capability="filesystem.write",
                        action="write", scope="filesystem:write",
                        params={"path": "a.txt", "content": secret},
                        status=StepStatus.FAILED,
                        result={"output": secret}, error="write failed")])
    for i in range(60):
        inject_audit_event(harness.storage, kind="error",
                           detail={"n": i, "note": "x" * 500})
    snapshot = collect_indicators(harness.probe)
    signals = run_detectors(harness.probe, snapshot)
    signal = next(s for s in signals if s.signature == "task.stuck_running")
    bundle = EvidenceCollector(harness.probe).collect(signal, snapshot, now=NOW)
    payload = bundle.to_dict()
    blob = __import__("json").dumps(payload)
    assert secret not in blob
    assert "params" not in blob and "result" not in blob
    task_row = payload["rows"]["tasks"][0]
    assert task_row["task_id"] == task_id
    assert set(task_row["steps"][0]) == {
        "index", "capability", "action", "status", "attempts", "max_attempts", "error"}
    assert len(payload["audit_events"]) <= 20
    assert len(payload["indicators"]) <= 25
    assert len(bundle.bounded_dict()["audit_events"]) <= 20


def test_evidence_presents_resources_instead_of_reproducing_them(tmp_path):
    harness = build_harness(tmp_path)
    lock_id = inject_expired_lock(harness.storage, resource="docs/design.md")
    snapshot = collect_indicators(harness.probe)
    signal = next(s for s in run_detectors(harness.probe, snapshot)
                  if s.signature == "lock.expired_lease")
    bundle = EvidenceCollector(harness.probe).collect(signal, snapshot, now=NOW)
    row = bundle.rows["mutation_locks"][0]
    assert row["lock_id"] == lock_id
    # ADR-037 presentation: a display value plus a stable correlation
    # fingerprint, never a raw executable identifier.
    assert row["resource"] == "docs/design.md"
    assert len(row["resource_fingerprint"]) == 64
    assert row["resource_kind"] == "filesystem:path"
    # A URL resource has its query and fragment omitted.
    from arion.resource_identifiers import present_resource

    presented = present_resource("url", "https://example.invalid/hook?token=secret")
    assert presented.redacted is True
    assert "secret" not in presented.display


def test_evidence_records_probe_errors_and_never_authorizes(tmp_path):
    class BrokenStorage:
        def list_tasks(self, *a, **k):
            raise RuntimeError("storage unavailable")

        def __getattr__(self, name):
            raise AttributeError(name)

    probe = ProbeContext(storage=BrokenStorage(), now=NOW)
    snapshot = collect_indicators(probe)
    signal = FaultSignal(detector_id="D", signature="maintenance.probe_failed",
                         kind=SignalKind.FAULT, severity=Severity.MEDIUM,
                         summary="probe failed", observed_at=NOW)
    bundle = EvidenceCollector(probe).collect(signal, snapshot, now=NOW)
    assert bundle.errors
    assert any(e["error_type"] == "RuntimeError" for e in bundle.errors)
    assert "never authorizes" in " ".join(bundle.notes)


def test_evidence_digest_is_stable_for_identical_content(tmp_path):
    harness = build_harness(tmp_path)
    inject_expired_lock(harness.storage)
    snapshot = collect_indicators(harness.probe)
    signal = next(s for s in run_detectors(harness.probe, snapshot)
                  if s.signature == "lock.expired_lease")
    first = EvidenceCollector(harness.probe).collect(signal, snapshot, now=NOW)
    second = EvidenceCollector(harness.probe).collect(signal, snapshot, now=NOW)
    assert first.digest == second.digest


def test_indicator_snapshot_helpers():
    snapshot = IndicatorSnapshot(captured_at=NOW, indicators=(
        Indicator(name="a", value=1, unit="count", level=HealthLevel.OK,
                  source="s", observed_at=NOW),
        Indicator(name="b", value=2, unit="count", level=HealthLevel.CRITICAL,
                  source="s", observed_at=NOW),
    ))
    assert snapshot.value("a") == 1
    assert snapshot.value("missing", 7) == 7
    assert snapshot.level("missing") is HealthLevel.UNKNOWN
    assert snapshot.overall_level() is HealthLevel.CRITICAL
    assert snapshot.counts() == {"ok": 1, "warn": 0, "critical": 1,
                                 "unknown": 0, "na": 0}
