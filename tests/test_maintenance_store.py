"""Durable maintenance journal + loop-containment tests (ADR-TBD (Agent 8) D2/D6).

These cover the store's two jobs:

* a JOURNAL (incidents, repairs, authorizations) that can never grant
  permission, and
* LOOP CONTAINMENT (budgets, breakers, cooldowns) that survives a restart.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from arion.maintenance.models import (
    AuthorizationStatus,
    BreakerState,
    IncidentStatus,
    MaintenanceError,
    MaintenanceStateError,
    RepairState,
    RepairTier,
    Severity,
    SignalKind,
)
from arion.maintenance.store import SQLiteMaintenanceStore, seconds_between


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _plus(now: str, seconds: float) -> str:
    return _iso(datetime.fromisoformat(now) + timedelta(seconds=seconds))


@pytest.fixture
def maint_store(tmp_path) -> SQLiteMaintenanceStore:
    store = SQLiteMaintenanceStore(str(tmp_path / "arion.db"))
    try:
        yield store
    finally:
        store.close()


def _observe(store: SQLiteMaintenanceStore, *, key: str = "key-1", now: str,
             signature: str = "lock.expired_lease", subject: str = "lock_1",
             severity: Severity = Severity.MEDIUM):
    return store.record_observation(
        incident_key=key, signature=signature, detector_id="D-LOCK-001",
        kind=SignalKind.FAULT, severity=severity, summary="expired lock",
        subject_kind="lock", subject_id=subject, now=now,
        classification={"fault_class": "transient", "temporal": "one_shot",
                        "blast_radius": "goal", "confidence": 0.8,
                        "rationale": ["R-TRANS-001"]},
        evidence={"rows": {}}, evidence_digest="digest-1",
    )


NOW = "2026-12-03T12:00:00+00:00"


# --------------------------------------------------------------------------- #
# incidents
# --------------------------------------------------------------------------- #


def test_observation_deduplicates_by_key(maint_store):
    first = _observe(maint_store, now=NOW)
    second = _observe(maint_store, now=_plus(NOW, 60))
    assert first.incident_id == second.incident_id
    assert second.observation_count == 2
    assert second.consecutive_count == 2
    assert second.first_seen_at == NOW
    assert second.last_seen_at == _plus(NOW, 60)
    assert len(maint_store.list_incidents()) == 1


def test_distinct_subjects_are_distinct_incidents(maint_store):
    a = _observe(maint_store, key="a", now=NOW, subject="lock_1")
    b = _observe(maint_store, key="b", now=NOW, subject="lock_2")
    assert a.incident_id != b.incident_id
    assert len(maint_store.open_incidents()) == 2


def test_resolve_absent_only_resolves_unobserved_keys(maint_store):
    kept = _observe(maint_store, key="kept", now=NOW)
    gone = _observe(maint_store, key="gone", now=NOW)
    resolved = maint_store.resolve_absent(["kept"], now=_plus(NOW, 30))
    assert resolved == [gone.incident_id]
    assert maint_store.get_incident(gone.incident_id).status is IncidentStatus.RESOLVED
    assert maint_store.get_incident(kept.incident_id).status is IncidentStatus.OPEN


def test_resolve_absent_never_resolves_an_incident_seen_in_this_pass(maint_store):
    incident = _observe(maint_store, now=NOW)
    # last_seen_at == now: not eligible, even though its key is "absent".
    assert maint_store.resolve_absent([], now=NOW) == []
    assert maint_store.get_incident(incident.incident_id).status is IncidentStatus.OPEN


def test_escalated_incident_absorbs_observations_and_is_not_reopened(maint_store):
    incident = _observe(maint_store, now=NOW)
    maint_store.mark_escalated(incident.incident_id, now=_plus(NOW, 10),
                               reason="repair failed")
    again = _observe(maint_store, now=_plus(NOW, 60))
    assert again.incident_id == incident.incident_id
    assert again.status is IncidentStatus.ESCALATED
    assert again.observation_count == 2
    # No parallel OPEN row for the same key exists.
    assert maint_store.get_open_incident(incident.incident_key) is None


def test_escalated_incident_resolves_when_the_condition_clears(maint_store):
    incident = _observe(maint_store, now=NOW)
    maint_store.mark_escalated(incident.incident_id, now=_plus(NOW, 10), reason="x")
    resolved = maint_store.resolve_absent([], now=_plus(NOW, 60))
    assert resolved == [incident.incident_id]
    row = maint_store.get_incident(incident.incident_id)
    assert row.status is IncidentStatus.RESOLVED
    assert "escalation" in row.resolution_reason


def test_reopen_requires_an_operator_and_refuses_a_duplicate_open_row(maint_store):
    incident = _observe(maint_store, now=NOW)
    maint_store.mark_escalated(incident.incident_id, now=_plus(NOW, 10), reason="x")
    reopened = maint_store.reopen_incident(incident.incident_id, now=_plus(NOW, 20),
                                           reason="operator reopened")
    assert reopened.status is IncidentStatus.OPEN
    with pytest.raises(MaintenanceStateError):
        maint_store.reopen_incident(incident.incident_id, now=_plus(NOW, 30),
                                    reason="again")
    # A resolved row cannot be reopened while a newer row for the key is open
    # (two OPEN rows for one key would break deduplication).
    maint_store.resolve_absent([], now=_plus(NOW, 40))
    other = maint_store.record_observation(
        incident_key=incident.incident_key, signature="lock.expired_lease",
        detector_id="D", kind=SignalKind.FAULT, severity=Severity.LOW,
        summary="s", subject_kind="lock", subject_id="lock_1", now=_plus(NOW, 50))
    assert other.incident_id != incident.incident_id
    with pytest.raises(MaintenanceStateError):
        maint_store.reopen_incident(incident.incident_id, now=_plus(NOW, 60),
                                    reason="z")


def test_incident_history_counts_reopenings_and_failed_repairs(maint_store):
    incident = _observe(maint_store, now=NOW)
    maint_store.resolve_absent([], now=_plus(NOW, 10))
    again = _observe(maint_store, now=_plus(NOW, 20))
    assert again.incident_id != incident.incident_id
    history = maint_store.incident_history(incident.incident_key)
    assert history["reopened_count"] == 1
    assert history["observation_count"] == 1
    repair = maint_store.create_repair(
        incident_id=again.incident_id, playbook_id="PB-RECLAIM-EXPIRED-LOCK",
        tier=RepairTier.AUTO, params={"lock_id": "lock_1"},
        params_fingerprint="fp", now=_plus(NOW, 30))
    maint_store.transition_repair(repair.repair_id, RepairState.AUTHORIZED,
                                  now=_plus(NOW, 31))
    maint_store.transition_repair(repair.repair_id, RepairState.APPLYING,
                                  now=_plus(NOW, 32))
    maint_store.transition_repair(repair.repair_id, RepairState.FAILED,
                                  now=_plus(NOW, 33), error="boom")
    history = maint_store.incident_history(incident.incident_key)
    assert history["prior_repair_attempts"] == 1
    assert history["prior_failed_repairs"] == 1


# --------------------------------------------------------------------------- #
# repairs
# --------------------------------------------------------------------------- #


def _proposed(store, *, now=NOW, tier=RepairTier.AUTO, params=None):
    incident = _observe(store, now=now)
    return store.create_repair(
        incident_id=incident.incident_id, playbook_id="PB-RECLAIM-EXPIRED-LOCK",
        tier=tier, params=params or {"lock_id": "lock_1"},
        params_fingerprint="fp", now=now)


def test_repair_transitions_follow_the_legality_table(maint_store):
    repair = _proposed(maint_store)
    for state in (RepairState.ISOLATED, RepairState.AUTHORIZED, RepairState.APPLYING,
                  RepairState.APPLIED, RepairState.VERIFIED):
        repair = maint_store.transition_repair(repair.repair_id, state, now=NOW)
    assert repair.state is RepairState.VERIFIED
    assert repair.completed_at == NOW
    assert repair.applied_at == NOW


def test_illegal_repair_transition_fails_closed(maint_store):
    repair = _proposed(maint_store)
    with pytest.raises(MaintenanceStateError):
        maint_store.transition_repair(repair.repair_id, RepairState.APPLIED, now=NOW)
    assert maint_store.get_repair(repair.repair_id).state is RepairState.PROPOSED


def test_expected_state_fences_a_lost_race(maint_store):
    repair = _proposed(maint_store)
    maint_store.transition_repair(repair.repair_id, RepairState.ISOLATED, now=NOW)
    with pytest.raises(MaintenanceStateError):
        maint_store.transition_repair(repair.repair_id, RepairState.AUTHORIZED,
                                      now=NOW, expected_state=RepairState.PROPOSED)


def test_terminal_repair_is_immutable(maint_store):
    repair = _proposed(maint_store)
    maint_store.transition_repair(repair.repair_id, RepairState.REFUSED, now=NOW,
                                  error="policy")
    with pytest.raises(MaintenanceStateError):
        maint_store.transition_repair(repair.repair_id, RepairState.ISOLATED, now=NOW)
    with pytest.raises(MaintenanceStateError):
        maint_store.annotate_repair(repair.repair_id, now=NOW, error="late")


def test_annotate_repair_rejects_unknown_fields_and_keeps_state(maint_store):
    repair = _proposed(maint_store)
    annotated = maint_store.annotate_repair(repair.repair_id, now=NOW,
                                            dry_run={"would_change": True})
    assert annotated.state is RepairState.PROPOSED
    assert annotated.dry_run == {"would_change": True}
    with pytest.raises(MaintenanceError):
        maint_store.annotate_repair(repair.repair_id, now=NOW, authorized_by="me")
    with pytest.raises(MaintenanceError):
        maint_store.annotate_repair(repair.repair_id, now=NOW)


def test_inflight_repairs_lists_unknown_outcomes(maint_store):
    repair = _proposed(maint_store)
    assert maint_store.inflight_repairs() == []
    maint_store.transition_repair(repair.repair_id, RepairState.AUTHORIZED, now=NOW)
    maint_store.transition_repair(repair.repair_id, RepairState.APPLYING, now=NOW)
    assert [r.repair_id for r in maint_store.inflight_repairs()] == [repair.repair_id]


# --------------------------------------------------------------------------- #
# budgets
# --------------------------------------------------------------------------- #


def test_budget_is_consumed_and_never_refunded(maint_store):
    assert maint_store.consume_budget("s", limit=2, window_seconds=60, now=NOW)
    assert maint_store.consume_budget("s", limit=2, window_seconds=60, now=NOW)
    assert not maint_store.consume_budget("s", limit=2, window_seconds=60, now=NOW)
    assert maint_store.budget_state("s")["used"] == 2


def test_budget_window_rolls_over(maint_store):
    assert maint_store.consume_budget("s", limit=1, window_seconds=60, now=NOW)
    assert not maint_store.consume_budget("s", limit=1, window_seconds=60,
                                          now=_plus(NOW, 59))
    assert maint_store.consume_budget("s", limit=1, window_seconds=60,
                                      now=_plus(NOW, 60))
    assert maint_store.budget_state("s")["used"] == 1


def test_budget_survives_a_restart(tmp_path):
    path = str(tmp_path / "arion.db")
    first = SQLiteMaintenanceStore(path)
    assert first.consume_budget("s", limit=1, window_seconds=3600, now=NOW)
    first.close()
    second = SQLiteMaintenanceStore(path)
    try:
        assert not second.consume_budget("s", limit=1, window_seconds=3600, now=NOW)
    finally:
        second.close()


def test_multi_scope_budget_is_all_or_nothing(maint_store):
    granted, _ = maint_store.consume_budgets(
        [("incident", 1), ("signature", 1)], window_seconds=60, now=NOW)
    assert granted
    # The narrowest scope is exhausted: nothing may be charged anywhere.
    granted, reason = maint_store.consume_budgets(
        [("incident", 1), ("signature", 5)], window_seconds=60, now=NOW)
    assert not granted and "incident" in reason
    assert maint_store.budget_state("signature")["used"] == 1


def test_multi_scope_budget_rejects_duplicates_and_bad_limits(maint_store):
    with pytest.raises(MaintenanceError):
        maint_store.consume_budgets([("a", 1), ("a", 1)], window_seconds=60, now=NOW)
    with pytest.raises(MaintenanceError):
        maint_store.consume_budgets([("a", 0)], window_seconds=60, now=NOW)
    with pytest.raises(MaintenanceError):
        maint_store.consume_budgets([], window_seconds=60, now=NOW)


# --------------------------------------------------------------------------- #
# breakers
# --------------------------------------------------------------------------- #


def _fail(store, scope, now):
    return store.record_breaker_outcome(
        scope, success=False, now=now, failure_threshold=2,
        cooldown_seconds=100, reset_seconds=1000, reason="failed")


def test_breaker_opens_after_the_failure_threshold(maint_store):
    assert _fail(maint_store, "sig", NOW) == BreakerState.CLOSED.value
    assert _fail(maint_store, "sig", _plus(NOW, 1)) == BreakerState.OPEN.value
    row = maint_store.breaker("sig")
    assert row["failures"] == 2
    # The reset window is measured from the failure that tripped the breaker.
    assert row["next_attempt_at"] == _plus(NOW, 1001)


def test_cooldown_denies_even_a_closed_breaker(maint_store):
    _fail(maint_store, "sig", NOW)
    granted, reason = maint_store.breaker_claim("sig", now=_plus(NOW, 10))
    assert not granted and "cooldown" in reason
    granted, _ = maint_store.breaker_claim("sig", now=_plus(NOW, 101))
    assert granted


def test_open_breaker_allows_exactly_one_half_open_probe(maint_store):
    _fail(maint_store, "sig", NOW)
    _fail(maint_store, "sig", _plus(NOW, 1))
    granted, reason = maint_store.breaker_claim("sig", now=_plus(NOW, 1001))
    assert granted and "half-open" in reason
    granted, reason = maint_store.breaker_claim("sig", now=_plus(NOW, 1002))
    assert not granted and "in flight" in reason
    # A failed probe re-opens the breaker for the full reset window.
    assert _fail(maint_store, "sig", _plus(NOW, 1003)) == BreakerState.OPEN.value
    granted, _ = maint_store.breaker_claim("sig", now=_plus(NOW, 1100))
    assert not granted


def test_successful_probe_closes_the_breaker(maint_store):
    _fail(maint_store, "sig", NOW)
    _fail(maint_store, "sig", _plus(NOW, 1))
    maint_store.breaker_claim("sig", now=_plus(NOW, 1001))
    state = maint_store.record_breaker_outcome(
        "sig", success=True, now=_plus(NOW, 1002), failure_threshold=2,
        cooldown_seconds=100, reset_seconds=1000)
    assert state == BreakerState.CLOSED.value
    assert maint_store.breaker("sig")["failures"] == 0


def test_released_half_open_claim_returns_to_open(maint_store):
    _fail(maint_store, "sig", NOW)
    _fail(maint_store, "sig", _plus(NOW, 1))
    granted, _ = maint_store.breaker_claim("sig", now=_plus(NOW, 1001))
    assert granted
    maint_store.release_breaker_claim("sig", now=_plus(NOW, 1002))
    assert maint_store.breaker("sig")["state"] == BreakerState.OPEN.value
    # The original next_attempt_at is untouched, so the probe window is not
    # extended by a caller that never actually attempted anything.
    assert maint_store.breaker("sig")["next_attempt_at"] == _plus(NOW, 1001)
    # A second caller can take the single probe slot again.
    granted, _ = maint_store.breaker_claim("sig", now=_plus(NOW, 1003))
    assert granted


def test_reset_breaker_is_the_only_way_back_from_open(maint_store):
    _fail(maint_store, "sig", NOW)
    _fail(maint_store, "sig", _plus(NOW, 1))
    maint_store.reset_breaker("sig", now=_plus(NOW, 5))
    row = maint_store.breaker("sig")
    assert row["state"] == BreakerState.CLOSED.value and row["failures"] == 0
    granted, _ = maint_store.breaker_claim("sig", now=_plus(NOW, 6))
    assert granted


# --------------------------------------------------------------------------- #
# authorizations
# --------------------------------------------------------------------------- #


def _request(store, repair_id, *, now=NOW, ttl=3600):
    return store.request_authorization(
        repair_id=repair_id, playbook_id="PB-PAUSE-GOAL",
        params_fingerprint="fp", requested_by="maintenance",
        expires_at=_plus(now, ttl), now=now)


def test_one_pending_authorization_per_repair(maint_store):
    repair = _proposed(maint_store)
    first = _request(maint_store, repair.repair_id)
    second = _request(maint_store, repair.repair_id, now=_plus(NOW, 5))
    assert first.authorization_id == second.authorization_id
    assert len(maint_store.list_authorizations(repair_id=repair.repair_id)) == 1


def test_authorization_decision_is_single_winner(maint_store):
    repair = _proposed(maint_store)
    auth = _request(maint_store, repair.repair_id)
    approved = maint_store.decide_authorization(
        auth.authorization_id, AuthorizationStatus.APPROVED, actor="alice", now=NOW)
    assert approved.status is AuthorizationStatus.APPROVED
    # Same outcome again is idempotent.
    again = maint_store.decide_authorization(
        auth.authorization_id, AuthorizationStatus.APPROVED, actor="bob", now=NOW)
    assert again.decided_by == "alice"
    # The opposite outcome fails closed.
    with pytest.raises(MaintenanceStateError):
        maint_store.decide_authorization(
            auth.authorization_id, AuthorizationStatus.DENIED, actor="bob", now=NOW)


def test_decision_after_expiry_expires_the_record(maint_store):
    repair = _proposed(maint_store)
    auth = _request(maint_store, repair.repair_id, ttl=60)
    with pytest.raises(MaintenanceStateError):
        maint_store.decide_authorization(
            auth.authorization_id, AuthorizationStatus.APPROVED, actor="alice",
            now=_plus(NOW, 61))
    row = maint_store.get_authorization(auth.authorization_id)
    assert row.status is AuthorizationStatus.EXPIRED
    assert maint_store.approved_authorization_for(
        repair.repair_id, "fp", now=_plus(NOW, 61)) is None


def test_approval_is_bound_to_the_exact_repair_and_fingerprint(maint_store):
    repair = _proposed(maint_store)
    auth = _request(maint_store, repair.repair_id)
    maint_store.decide_authorization(auth.authorization_id,
                                     AuthorizationStatus.APPROVED, actor="alice",
                                     now=NOW)
    assert maint_store.approved_authorization_for(repair.repair_id, "fp", now=NOW)
    assert maint_store.approved_authorization_for(repair.repair_id, "other", now=NOW) is None
    assert maint_store.approved_authorization_for("other-repair", "fp", now=NOW) is None
    # An approval does not outlive its TTL even if nobody sweeps it.
    assert maint_store.approved_authorization_for(
        repair.repair_id, "fp", now=_plus(NOW, 3601)) is None


def test_decision_requires_an_actor(maint_store):
    repair = _proposed(maint_store)
    auth = _request(maint_store, repair.repair_id)
    with pytest.raises(MaintenanceStateError):
        maint_store.decide_authorization(
            auth.authorization_id, AuthorizationStatus.APPROVED, actor="  ", now=NOW)
    with pytest.raises(MaintenanceStateError):
        maint_store.decide_authorization(
            auth.authorization_id, AuthorizationStatus.PENDING, actor="alice", now=NOW)


# --------------------------------------------------------------------------- #
# bounded diagnostics
# --------------------------------------------------------------------------- #


def test_summary_is_counts_only(maint_store):
    _observe(maint_store, now=NOW)
    summary = maint_store.summary()
    assert summary["incidents_open"] == 1
    assert set(summary) == {
        "incidents_open", "incidents_escalated", "incidents_resolved",
        "repairs_proposed", "repairs_inflight", "repairs_verified",
        "repairs_failed", "authorizations_pending", "breakers_open",
        "breakers_half_open",
    }


def test_store_uses_wal_and_coexists_with_the_main_state_file(tmp_path):
    path = str(tmp_path / "arion.db")
    store = SQLiteMaintenanceStore(path)
    try:
        mode = store._conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert mode.lower() == "wal"
        tables = {r[0] for r in store._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"maintenance_incidents", "maintenance_repairs",
                "maintenance_authorizations", "maintenance_budgets",
                "maintenance_breakers"} <= tables
        # Re-opening is idempotent (CREATE TABLE IF NOT EXISTS).
        SQLiteMaintenanceStore(path).close()
    finally:
        store.close()


def test_seconds_between_handles_naive_timestamps():
    assert seconds_between("2026-12-03T12:00:00", "2026-12-03T12:01:00") == 60.0
    assert seconds_between("2026-12-03T12:01:00+00:00", "2026-12-03T12:00:00+00:00") == -60.0
