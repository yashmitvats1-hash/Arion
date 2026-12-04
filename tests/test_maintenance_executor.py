"""Guarded repair execution tests (ADR-TBD (Agent 8) D5/D6/D7).

The point of these tests is the guard ORDER and the fail-closed behaviour of
each guard: a denial must stop the attempt, must be recorded, and must never be
"retried with fewer checks".
"""

from __future__ import annotations

import pytest

from arion.cognition.goals import GoalManager
from arion.maintenance import (
    MaintenancePolicy,
    MaintenanceStateError,
    RepairPlan,
    RepairRefused,
    RepairState,
    RepairTier,
)
from arion.maintenance.executor import (
    GLOBAL_BREAKER_SCOPE,
    GLOBAL_BUDGET_SCOPE,
    incident_budget_scope,
    playbook_budget_scope,
    signature_budget_scope,
    signature_breaker_scope,
)
from arion.maintenance.playbooks import get_playbook
from arion.observability.events import AuditEvent, EventLogger
from arion.state.models import utcnow
from arion.state.recovery import RecoveryStatus
from arion.state.scheduler_work import SchedulerWorkStatus

from maintenance_support import (
    NOW,
    auto_policy,
    build_harness,
    inject_expired_lock,
    inject_expired_work_lease,
    inject_goal,
    inject_recovery,
    plus,
    uid,
)


class FakeEngine:
    """The two engine seams the HUMAN playbooks use, over the real store."""

    def __init__(self, storage):
        self.storage = storage
        self.goal_manager = GoalManager(storage)
        self.approval_ttl_seconds = None

    def acknowledge_recovery(self, recovery_id: str, actor: str = "operator"):
        record = self.storage.get_recovery(recovery_id)
        if record is None or record.status is not RecoveryStatus.REQUIRED:
            raise RuntimeError("recovery is not REQUIRED")
        record.status = RecoveryStatus.ACKNOWLEDGED
        record.acknowledged_at = utcnow()
        record.acknowledged_by = actor
        if not self.storage.transition_recovery(record, RecoveryStatus.REQUIRED):
            raise RuntimeError("lost the acknowledgement race")
        return record

    def expire_stale_approvals(self, now=None):
        return []


class Sink:
    def __init__(self):
        self.events: list[AuditEvent] = []

    def emit(self, event):
        self.events.append(event)

    def kinds(self):
        return [e.kind for e in self.events]


def _incident_and_plan(harness, *, signature="lock.expired_lease",
                       subject_kind="lock", subject_id="lock_1",
                       playbook_id="PB-RECLAIM-EXPIRED-LOCK", params=None):
    from arion.maintenance.models import Severity, SignalKind

    incident = harness.store.record_observation(
        incident_key=uid("key"), signature=signature, detector_id="D-TEST",
        kind=SignalKind.FAULT, severity=Severity.MEDIUM, summary="fault",
        subject_kind=subject_kind, subject_id=subject_id, now=NOW)
    plan = RepairPlan(
        playbook_id=playbook_id,
        params=params or {"lock_id": subject_id},
        tier=get_playbook(playbook_id).tier,
        reversibility=get_playbook(playbook_id).reversibility,
        blast_radius=get_playbook(playbook_id).blast_radius,
        incident_key=incident.incident_key)
    return incident, plan


def _propose(harness, *, now=NOW, **kwargs):
    incident, plan = _incident_and_plan(harness, **kwargs)
    return harness.supervisor.executor.propose(incident, plan, now=now)


# --------------------------------------------------------------------------- #
# guard 1-3: journal, catalog, policy
# --------------------------------------------------------------------------- #


def test_disabled_policy_refuses_every_repair(tmp_path):
    harness = build_harness(tmp_path, policy=MaintenancePolicy(enabled=False))
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    assert outcome.state is RepairState.REFUSED
    assert "disabled" in outcome.reason
    assert harness.store.get_repair(repair.repair_id).state is RepairState.REFUSED
    assert any(l.lock_id == lock_id for l in harness.storage.list())


def test_auto_playbook_must_be_allowlisted(tmp_path):
    from arion.maintenance.playbooks import catalog_tiers

    unknown = MaintenancePolicy(enabled=True, auto_playbooks=frozenset({"PB-OTHER"}))
    with pytest.raises(Exception) as excinfo:
        unknown.validate_against(catalog_tiers())
    assert "unknown playbook" in str(excinfo.value)
    harness = build_harness(tmp_path, policy=MaintenancePolicy(
        enabled=True, auto_playbooks=frozenset(), conditional_playbooks=frozenset()))
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    assert outcome.state is RepairState.REFUSED
    assert "not listed in policy.auto_playbooks" in outcome.reason


def test_forbidden_playbook_can_never_be_proposed(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    incident, _ = _incident_and_plan(harness)
    forbidden = get_playbook("PB-FORBIDDEN-RELAX-AUTHORIZATION")
    plan = RepairPlan(playbook_id=forbidden.playbook_id, params={},
                      tier=forbidden.tier, reversibility=forbidden.reversibility,
                      blast_radius=forbidden.blast_radius,
                      incident_key=incident.incident_key)
    with pytest.raises(Exception) as excinfo:
        harness.supervisor.executor.propose(incident, plan, now=NOW)
    assert "FORBIDDEN" in str(excinfo.value)
    assert harness.store.list_repairs() == []


def test_forbidden_playbook_has_no_executable_form():
    for playbook_id in ("PB-FORBIDDEN-RELAX-AUTHORIZATION",
                        "PB-FORBIDDEN-DISABLE-SECURITY-CONTROL",
                        "PB-FORBIDDEN-SHELL-COMMAND",
                        "PB-FORBIDDEN-PRIVILEGE-ESCALATION",
                        "PB-FORBIDDEN-DELETE-AUDIT-HISTORY",
                        "PB-FORBIDDEN-PROCESS-CONTROL",
                        "PB-FORBIDDEN-RESTORE-LIVE-DATABASE",
                        "PB-FORBIDDEN-REEXECUTE-WORK"):
        playbook = get_playbook(playbook_id)
        assert playbook.tier is RepairTier.FORBIDDEN
        assert playbook.apply is None and playbook.dry_run is None
        with pytest.raises(RepairRefused):
            playbook.invoke_apply(None)


def test_self_referential_incident_is_never_repaired(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    incident, plan = _incident_and_plan(
        harness, signature="maintenance.probe_failed",
        subject_kind="maintenance_probe", subject_id="scheduler")
    with pytest.raises(Exception) as excinfo:
        harness.supervisor.executor.propose(incident, plan, now=NOW)
    assert "self-referential" in str(excinfo.value)


def test_only_a_proposed_repair_may_be_executed(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)
    harness.store.transition_repair(repair.repair_id, RepairState.REFUSED, now=NOW,
                                    error="manual")
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    assert outcome.state is RepairState.REFUSED
    assert "only a PROPOSED repair" in outcome.reason


def test_tampered_params_are_refused(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)
    harness.store._conn.execute(
        "UPDATE maintenance_repairs SET params=? WHERE repair_id=?",
        ('{"lock_id": "someone-elses-lock"}', repair.repair_id))
    harness.store._conn.commit()
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    assert outcome.state is RepairState.REFUSED
    assert "fingerprint" in outcome.reason


def test_repair_for_a_non_open_incident_is_refused(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_expired_lock(harness.storage)
    incident, plan = _incident_and_plan(harness, subject_id=lock_id)
    repair = harness.supervisor.executor.propose(incident, plan, now=NOW)
    harness.store.mark_escalated(incident.incident_id, now=NOW, reason="human")
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    assert outcome.state is RepairState.REFUSED
    assert "only an OPEN incident" in outcome.reason


# --------------------------------------------------------------------------- #
# happy path
# --------------------------------------------------------------------------- #


def test_guarded_repair_reclaims_an_expired_lock_and_verifies(tmp_path):
    sink = Sink()
    events = EventLogger(sinks=[sink])
    harness = build_harness(tmp_path, policy=auto_policy(), engine=None)
    harness.supervisor._executor._events = events
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)

    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)

    assert outcome.state is RepairState.VERIFIED
    assert outcome.applied and outcome.verified
    assert outcome.dry_run["would_change"] is True
    assert outcome.rehearsal["performed"] is True
    assert outcome.rehearsal["passed"] is True
    assert not any(l.lock_id == lock_id for l in harness.storage.list())

    record = harness.store.get_repair(repair.repair_id)
    assert record.state is RepairState.VERIFIED
    assert record.authorized_by == "policy:maintenance"
    assert record.undo["strategy"] == "irreversible_fail_closed"
    assert record.post_state["verified"]["verified"] is True

    # Every budget scope was charged exactly once.
    for scope in (incident_budget_scope(record.incident_id and
                                         harness.store.get_incident(record.incident_id).incident_key),
                  signature_budget_scope("lock.expired_lease"),
                  playbook_budget_scope("PB-RECLAIM-EXPIRED-LOCK"),
                  GLOBAL_BUDGET_SCOPE):
        assert harness.store.budget_state(scope)["used"] == 1, scope
    # Every breaker scope recorded a success and is closed.
    for scope in (signature_breaker_scope("lock.expired_lease"),
                  "playbook:PB-RECLAIM-EXPIRED-LOCK", GLOBAL_BREAKER_SCOPE):
        assert harness.store.breaker(scope)["state"] == "closed"
        assert harness.store.breaker(scope)["failures"] == 0

    kinds = sink.kinds()
    for kind in ("maintenance.repair.proposed", "maintenance.rehearsal.completed",
                 "maintenance.repair.authorized", "maintenance.repair.applying",
                 "maintenance.repair.applied", "maintenance.repair.verified"):
        assert kind in kinds


def test_rehearsal_runs_on_a_copy_and_never_touches_live_state(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)

    class ExplodingStorage:
        """A rehearsal copy whose reclaim fails: the live row must survive."""

        def __init__(self, path):
            from arion.state.store import SQLiteStorage

            self._inner = SQLiteStorage(path)

        def reclaim_expired(self, *a, **k):
            raise RuntimeError("rehearsal copy: reclaim exploded")

        def __getattr__(self, name):
            return getattr(self._inner, name)

        def close(self):
            self._inner.close()

    harness.supervisor._executor._env.store_factory = ExplodingStorage
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)

    assert outcome.state is RepairState.REFUSED
    assert "rehearsal failed" in outcome.reason
    assert outcome.rehearsal["performed"] is True
    assert outcome.rehearsal["passed"] is False
    # Live state untouched.
    assert any(l.lock_id == lock_id for l in harness.storage.list())
    # A failed rehearsal counts as a failed attempt for the breaker.
    assert harness.store.breaker(signature_breaker_scope("lock.expired_lease"))["failures"] == 1
    assert harness.store.breaker(signature_breaker_scope("lock.expired_lease"))["state"] == "closed"


def test_rehearsal_copy_is_removed_and_live_file_is_unchanged(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_expired_lock(harness.storage)
    before = sorted(p.name for p in tmp_path.iterdir())
    repair = _propose(harness, subject_id=lock_id)
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    assert outcome.state is RepairState.VERIFIED
    after = sorted(p.name for p in tmp_path.iterdir())
    # No rehearsal directory or copy is left behind.
    assert after == before
    assert not [p for p in tmp_path.iterdir() if "rehearsal" in p.name]


def test_dry_run_noop_is_refused_and_releases_the_breaker_claim(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    # No lock with this id exists: the projection finds nothing to change.
    repair = _propose(harness, subject_id="lock_missing")
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    assert outcome.state is RepairState.REFUSED
    assert "nothing to change" in outcome.reason
    assert harness.store.breaker(signature_breaker_scope("lock.expired_lease"))["state"] == "closed"
    assert harness.store.breaker(signature_breaker_scope("lock.expired_lease"))["failures"] == 0


def test_dry_run_refuses_a_lock_whose_lease_is_still_valid(tmp_path):
    from maintenance_support import inject_live_lock

    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_live_lock(harness.storage, resource="docs/design.md")
    repair = _propose(harness, subject_id=lock_id)
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    assert outcome.state is RepairState.REFUSED
    assert "lease still valid" in outcome.reason
    assert outcome.dry_run["would_change"] is False
    assert any(l.lock_id == lock_id for l in harness.storage.list())


# --------------------------------------------------------------------------- #
# loop containment
# --------------------------------------------------------------------------- #


def test_budget_exhaustion_leaves_the_repair_proposed(tmp_path):
    policy = auto_policy(max_repairs_per_window=1, max_attempts_per_signature=1)
    harness = build_harness(tmp_path, policy=policy)
    first = inject_expired_lock(harness.storage, resource="a.md")
    second = inject_expired_lock(harness.storage, resource="b.md")
    repair_a = _propose(harness, subject_id=first)
    repair_b = _propose(harness, subject_id=second)

    assert harness.supervisor.executor.execute(repair_a.repair_id, now=NOW).state is RepairState.VERIFIED
    outcome = harness.supervisor.executor.execute(repair_b.repair_id, now=NOW)
    assert outcome.state is RepairState.PROPOSED
    assert "budget" in outcome.reason
    assert any(l.lock_id == second for l in harness.storage.list())
    assert harness.store.budget_state(GLOBAL_BUDGET_SCOPE)["used"] == 1

    # The window rolls over: the same proposal may now run.
    later = plus(NOW, policy.window_seconds + 1)
    outcome = harness.supervisor.executor.execute(repair_b.repair_id, now=later)
    assert outcome.state is RepairState.VERIFIED


def test_one_attempt_per_incident_per_window_even_with_generous_budgets(tmp_path):
    policy = auto_policy(max_repairs_per_window=10, max_attempts_per_signature=10,
                         require_rehearsal=False)
    harness = build_harness(tmp_path, policy=policy)

    class FailingStorage:
        def __init__(self, inner):
            self._inner = inner

        def reclaim_expired(self, *a, **k):
            raise RuntimeError("storage refused the reclaim")

        def __getattr__(self, name):
            return getattr(self._inner, name)

    from arion.maintenance.playbooks import RepairContext

    failing = FailingStorage(harness.storage)
    harness.supervisor._executor._env.context_factory = (
        lambda playbook, params, now: RepairContext(
            storage=failing, now=now, policy=policy, params=dict(params),
            db_path=harness.db_path))

    lock_id = inject_expired_lock(harness.storage)
    incident, plan = _incident_and_plan(harness, subject_id=lock_id)
    first = harness.supervisor.executor.propose(incident, plan, now=NOW)
    outcome = harness.supervisor.executor.execute(first.repair_id, now=NOW)
    assert outcome.state is RepairState.ESCALATED
    assert harness.store.budget_state(GLOBAL_BUDGET_SCOPE)["used"] == 1

    # A second proposal for the SAME condition inside the window is denied at
    # the narrowest scope, which charges nothing.  (The cooldown has elapsed,
    # so the breaker is not what stops it.)
    second = harness.supervisor.executor.propose(incident, plan, now=plus(NOW, 901))
    outcome = harness.supervisor.executor.execute(second.repair_id, now=plus(NOW, 902))
    assert outcome.state is RepairState.PROPOSED
    assert "window:incident" in outcome.reason
    assert harness.store.budget_state(GLOBAL_BUDGET_SCOPE)["used"] == 1
    assert harness.store.budget_state(signature_budget_scope("lock.expired_lease"))["used"] == 1


def test_failed_attempts_are_never_refunded_and_open_the_breaker(tmp_path):
    policy = auto_policy(max_repairs_per_window=10, max_attempts_per_signature=10,
                         breaker_failure_threshold=2, cooldown_seconds=60,
                         breaker_reset_seconds=600, require_rehearsal=False)
    harness = build_harness(tmp_path, policy=policy)

    class FailingStorage:
        def __init__(self, inner):
            self._inner = inner

        def reclaim_work(self, *a, **k):
            raise RuntimeError("storage refused the reclaim")

        def __getattr__(self, name):
            return getattr(self._inner, name)

    harness.probe.storage = FailingStorage(harness.storage)
    harness.supervisor._probe.storage = harness.probe.storage
    harness.supervisor._executor._env.context_factory = (
        lambda playbook, params, now: __import__(
            "arion.maintenance.playbooks", fromlist=["RepairContext"]).RepairContext(
                storage=harness.probe.storage, now=now, policy=policy,
                params=dict(params), db_path=harness.db_path))

    first = inject_expired_work_lease(harness.storage)
    second = inject_expired_work_lease(harness.storage)
    repair_a = _propose(harness, signature="scheduler.expired_work_lease",
                        subject_kind="work", subject_id=first,
                        playbook_id="PB-RECLAIM-EXPIRED-WORK-LEASE",
                        params={"work_id": first})
    repair_b = _propose(harness, signature="scheduler.expired_work_lease",
                        subject_kind="work", subject_id=second,
                        playbook_id="PB-RECLAIM-EXPIRED-WORK-LEASE",
                        params={"work_id": second})

    outcome_a = harness.supervisor.executor.execute(repair_a.repair_id, now=NOW)
    assert outcome_a.state is RepairState.ESCALATED  # irreversible: no undo exists
    assert "apply raised" in outcome_a.reason
    assert harness.store.breaker(signature_breaker_scope("scheduler.expired_work_lease"))["state"] == "closed"
    assert harness.store.breaker(signature_breaker_scope("scheduler.expired_work_lease"))["failures"] == 1
    assert harness.store.budget_state(GLOBAL_BUDGET_SCOPE)["used"] == 1

    outcome_b = harness.supervisor.executor.execute(repair_b.repair_id, now=plus(NOW, 61))
    assert outcome_b.state is RepairState.ESCALATED
    breaker = harness.store.breaker(signature_breaker_scope("scheduler.expired_work_lease"))
    assert breaker["state"] == "open"
    assert breaker["next_attempt_at"] == plus(NOW, 61 + 600)
    assert harness.store.budget_state(GLOBAL_BUDGET_SCOPE)["used"] == 2

    # Inside the reset window every further attempt is denied, and the denial
    # is not itself an attempt.
    third = inject_expired_work_lease(harness.storage)
    repair_c = _propose(harness, signature="scheduler.expired_work_lease",
                        subject_kind="work", subject_id=third,
                        playbook_id="PB-RECLAIM-EXPIRED-WORK-LEASE",
                        params={"work_id": third})
    outcome_c = harness.supervisor.executor.execute(repair_c.repair_id, now=plus(NOW, 100))
    assert outcome_c.state is RepairState.PROPOSED
    assert "breaker" in outcome_c.reason
    assert harness.store.budget_state(GLOBAL_BUDGET_SCOPE)["used"] == 2
    assert harness.storage.get_work(first).status is SchedulerWorkStatus.RUNNING


def test_breaker_reset_is_an_operator_action(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    harness.store.record_breaker_outcome(
        "signature:x", success=False, now=NOW, failure_threshold=1,
        cooldown_seconds=0, reset_seconds=3600, reason="x")
    assert harness.store.breaker("signature:x")["state"] == "open"
    harness.supervisor.executor.reset_breaker("signature:x", actor="alice", now=NOW)
    assert harness.store.breaker("signature:x")["state"] == "closed"
    with pytest.raises(Exception):
        harness.supervisor.executor.reset_breaker("signature:x", actor=" ", now=NOW)


# --------------------------------------------------------------------------- #
# human authorization
# --------------------------------------------------------------------------- #


def _recovery_repair(harness):
    recovery_id = inject_recovery(harness.storage)
    return _propose(harness, signature="recovery.unacknowledged",
                    subject_kind="recovery", subject_id=recovery_id,
                    playbook_id="PB-ACKNOWLEDGE-RECOVERY",
                    params={"recovery_id": recovery_id})


def _wire_fake_engine(harness, engine):
    harness.probe.engine = engine
    harness.supervisor._probe.engine = engine
    from arion.maintenance.playbooks import RepairContext

    harness.supervisor._executor._env.context_factory = (
        lambda playbook, params, now: RepairContext(
            storage=harness.storage, now=now, policy=harness.policy,
            params=dict(params), engine=engine, db_path=harness.db_path))


def test_human_tier_waits_for_an_authorization_then_applies(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    engine = FakeEngine(harness.storage)
    _wire_fake_engine(harness, engine)
    repair = _recovery_repair(harness)

    waiting = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    assert waiting.state is RepairState.PROPOSED
    assert waiting.awaiting_authorization is True
    assert waiting.dry_run["would_change"] is True
    assert harness.storage.get_recovery(
        repair.params["recovery_id"]).status is RecoveryStatus.REQUIRED

    pending = harness.store.list_authorizations(repair_id=repair.repair_id)
    assert len(pending) == 1 and pending[0].status.value == "pending"

    # Re-running does not create a second request.
    again = harness.supervisor.executor.execute(repair.repair_id, now=plus(NOW, 5))
    assert again.awaiting_authorization is True
    assert len(harness.store.list_authorizations(repair_id=repair.repair_id)) == 1

    harness.supervisor.executor.decide_authorization(
        pending[0].authorization_id, approve=True, actor="alice", now=plus(NOW, 10))
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=plus(NOW, 11))
    assert outcome.state is RepairState.VERIFIED
    record = harness.store.get_repair(repair.repair_id)
    assert record.authorized_by == "alice"
    assert record.authorization_id == pending[0].authorization_id
    assert harness.storage.get_recovery(
        repair.params["recovery_id"]).status is RecoveryStatus.ACKNOWLEDGED


def test_denied_authorization_is_final_and_never_re_requested(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    _wire_fake_engine(harness, FakeEngine(harness.storage))
    repair = _recovery_repair(harness)
    waiting = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    harness.supervisor.executor.decide_authorization(
        waiting.authorization_id, approve=False, actor="alice", now=plus(NOW, 1))
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=plus(NOW, 2))
    assert outcome.state is RepairState.REFUSED
    assert "denied" in outcome.reason
    assert len(harness.store.list_authorizations(repair_id=repair.repair_id)) == 1


def test_expired_authorization_requires_a_fresh_request(tmp_path):
    policy = auto_policy(human_authorization_ttl_seconds=60)
    harness = build_harness(tmp_path, policy=policy)
    _wire_fake_engine(harness, FakeEngine(harness.storage))
    repair = _recovery_repair(harness)
    waiting = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    with pytest.raises(MaintenanceStateError):
        harness.supervisor.executor.decide_authorization(
            waiting.authorization_id, approve=True, actor="alice", now=plus(NOW, 61))
    # A new request is created (an expiry is not a denial) and nothing applied.
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=plus(NOW, 62))
    assert outcome.awaiting_authorization is True
    assert outcome.authorization_id != waiting.authorization_id
    assert harness.storage.get_recovery(
        repair.params["recovery_id"]).status is RecoveryStatus.REQUIRED


def test_approval_does_not_carry_over_to_another_repair(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    _wire_fake_engine(harness, FakeEngine(harness.storage))
    first = _recovery_repair(harness)
    second = _recovery_repair(harness)
    waiting = harness.supervisor.executor.execute(first.repair_id, now=NOW)
    harness.supervisor.executor.decide_authorization(
        waiting.authorization_id, approve=True, actor="alice", now=plus(NOW, 1))
    outcome = harness.supervisor.executor.execute(second.repair_id, now=plus(NOW, 2))
    assert outcome.awaiting_authorization is True
    assert outcome.state is RepairState.PROPOSED


def test_human_tier_is_not_blocked_by_automatic_budgets(tmp_path):
    policy = auto_policy(max_repairs_per_window=1, max_attempts_per_signature=1)
    harness = build_harness(tmp_path, policy=policy)
    _wire_fake_engine(harness, FakeEngine(harness.storage))
    # Exhaust the automatic budgets with a real automatic repair first.
    lock_id = inject_expired_lock(harness.storage)
    auto = _propose(harness, subject_id=lock_id)
    assert harness.supervisor.executor.execute(auto.repair_id, now=NOW).state is RepairState.VERIFIED

    repair = _recovery_repair(harness)
    waiting = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    harness.supervisor.executor.decide_authorization(
        waiting.authorization_id, approve=True, actor="alice", now=plus(NOW, 1))
    outcome = harness.supervisor.executor.execute(repair.repair_id, now=plus(NOW, 2))
    assert outcome.state is RepairState.VERIFIED
    assert harness.store.budget_state(GLOBAL_BUDGET_SCOPE)["used"] == 1


# --------------------------------------------------------------------------- #
# crash consistency and rollback
# --------------------------------------------------------------------------- #


def test_reconcile_escalates_a_repair_whose_outcome_is_unknown(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)
    for state in (RepairState.ISOLATED, RepairState.AUTHORIZED, RepairState.APPLYING):
        harness.store.transition_repair(repair.repair_id, state, now=NOW)
    # Simulate the process dying mid-apply: the lock is still there.
    outcomes = harness.supervisor.executor.reconcile(now=plus(NOW, 60))
    assert len(outcomes) == 1
    assert outcomes[0].state is RepairState.ESCALATED
    assert "unknown" in outcomes[0].reason
    assert harness.store.get_repair(repair.repair_id).state is RepairState.ESCALATED
    # An unknown outcome is treated as a failure for loop containment.
    assert harness.store.breaker(signature_breaker_scope("lock.expired_lease"))["failures"] == 1


def test_reconcile_reverifies_an_applied_repair(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)
    for state in (RepairState.ISOLATED, RepairState.AUTHORIZED, RepairState.APPLYING):
        harness.store.transition_repair(repair.repair_id, state, now=NOW)
    harness.storage.reclaim_expired(now=NOW, resource_kind="filesystem:path",
                                   resource="docs/design.md")
    harness.store.transition_repair(repair.repair_id, RepairState.APPLIED, now=NOW)
    outcomes = harness.supervisor.executor.reconcile(now=plus(NOW, 60))
    assert outcomes[0].state is RepairState.VERIFIED
    assert outcomes[0].verified is True


def test_reconcile_rolls_back_an_applied_repair_that_no_longer_verifies(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)
    for state in (RepairState.ISOLATED, RepairState.AUTHORIZED, RepairState.APPLYING,
                  RepairState.APPLIED):
        harness.store.transition_repair(repair.repair_id, state, now=NOW)
    # The lock is still expired: verification must fail.
    outcomes = harness.supervisor.executor.reconcile(now=plus(NOW, 60))
    assert outcomes[0].state is RepairState.ESCALATED  # irreversible: no inverse
    assert "verification failed" in outcomes[0].reason


def test_operator_rollback_requires_a_compensatable_playbook(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    lock_id = inject_expired_lock(harness.storage)
    repair = _propose(harness, subject_id=lock_id)
    harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    with pytest.raises(Exception) as excinfo:
        harness.supervisor.executor.rollback(repair.repair_id, actor="alice", now=NOW)
    assert "no compensation" in str(excinfo.value)
    with pytest.raises(Exception):
        harness.supervisor.executor.rollback(repair.repair_id, actor=" ", now=NOW)


def test_operator_rollback_compensates_a_paused_goal(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    engine = FakeEngine(harness.storage)
    _wire_fake_engine(harness, engine)
    goal_id = inject_goal(harness.storage)
    repair = _propose(harness, signature="task.stuck_running", subject_kind="goal",
                      subject_id=goal_id, playbook_id="PB-PAUSE-GOAL",
                      params={"goal_id": goal_id})
    waiting = harness.supervisor.executor.execute(repair.repair_id, now=NOW)
    harness.supervisor.executor.decide_authorization(
        waiting.authorization_id, approve=True, actor="alice", now=plus(NOW, 1))
    applied = harness.supervisor.executor.execute(repair.repair_id, now=plus(NOW, 2))
    assert applied.state is RepairState.VERIFIED
    assert harness.storage.load_goal(goal_id).status_value == "paused"

    rolled = harness.supervisor.executor.rollback(
        repair.repair_id, actor="bob", reason="not needed", now=plus(NOW, 3))
    assert rolled.state is RepairState.ROLLED_BACK
    assert harness.storage.load_goal(goal_id).status_value == "active"
    record = harness.store.get_repair(repair.repair_id)
    assert record.undo["strategy"] == "compensation"
    assert record.undo["compensated"] is True


def test_single_flight_blocks_a_second_repair_while_one_is_applying(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    first = inject_expired_lock(harness.storage, resource="a.md")
    second = inject_expired_lock(harness.storage, resource="b.md")
    repair_a = _propose(harness, subject_id=first)
    repair_b = _propose(harness, subject_id=second)
    for state in (RepairState.ISOLATED, RepairState.AUTHORIZED, RepairState.APPLYING):
        harness.store.transition_repair(repair_a.repair_id, state, now=NOW)
    outcome = harness.supervisor.executor.execute(repair_b.repair_id, now=NOW)
    assert outcome.state is RepairState.PROPOSED
    assert "in flight" in outcome.reason
    assert harness.store.budget_state(GLOBAL_BUDGET_SCOPE) is None
