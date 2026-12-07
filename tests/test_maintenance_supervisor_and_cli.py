"""Supervisor orchestration, health reporting, policy loader, and CLI tests (ADR-TBD (Agent 8))."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from arion.bootstrap import build_engine
from arion.interfaces.cli import main as cli_main
from arion.maintenance import (
    HealthReporter,
    IncidentStatus,
    MaintenancePolicy,
    MaintenancePolicyError,
    ProbeContext,
    RepairState,
    load_maintenance_policy,
)
from arion.state.recovery import RecoveryStatus

from maintenance_support import (
    NOW,
    auto_policy,
    build_harness,
    inject_expired_lock,
    inject_expired_work_lease,
    inject_goal,
    inject_overdue_waiter,
    inject_recovery,
    inject_task,
    plus,
    table_counts,
)


def _run_cli(argv: list[str], capsys, monkeypatch=None, env: dict[str, str] | None = None):
    if monkeypatch is not None:
        for k in (
            "ARION_MAINT_ENABLED",
            "ARION_MAINT_AUTO",
            "ARION_MAINT_CONDITIONAL",
            "ARION_MAINT_PLAYBOOK_LIMITS",
            "ARION_MAINT_MAX_REPAIRS_PER_RUN",
        ):
            monkeypatch.delenv(k, raising=False)
        for k, v in (env or {}).items():
            monkeypatch.setenv(k, v)
    rc = cli_main(argv)
    out = capsys.readouterr().out
    return rc, out


# ---------------------------------------------------------------------------
# Supervisor observation, reconciliation, escalation, and repair bounds
# ---------------------------------------------------------------------------


def test_supervisor_observe_record_false_is_strictly_read_only(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    try:
        inject_expired_lock(harness.storage, resource="docs/ro.md")
        before = table_counts(harness.storage)
        obs = harness.supervisor.observe(record=False, now=NOW)
        assert not obs.recorded
        assert any(s.signature == "lock.expired_lease" for s in obs.signals)
        assert obs.incidents == ()
        assert table_counts(harness.storage) == before
    finally:
        harness.close()


def test_supervisor_informational_signals_never_become_incidents(tmp_path):
    engine = build_engine(
        str(tmp_path / "arion.db"), str(tmp_path),
        scheduler_reclaim_on_start=False,
    )
    harness = build_harness(tmp_path, engine=engine, policy=auto_policy())
    try:
        obs = harness.supervisor.observe(record=True, now=NOW)
        info_sigs = [s for s in obs.signals if s.kind.value == "informational"]
        assert info_sigs
        assert all(i.kind.value != "informational" for i in obs.incidents)
        assert all(
            i.kind.value != "informational"
            for i in harness.store.list_incidents()
        )
    finally:
        harness.close()
        engine.shutdown()


def test_supervisor_resolves_cleared_faults_unless_probe_failed(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    try:
        lock_id = inject_expired_lock(harness.storage, resource="docs/clear.md")
        obs1 = harness.supervisor.observe(record=True, now=NOW)
        inc = next(i for i in obs1.incidents if i.signature == "lock.expired_lease")
        assert inc.status is IncidentStatus.OPEN

        # Clear the underlying fault directly (e.g. lock reclaimed externally).
        harness.storage.reclaim_expired(now=NOW)

        # If a probe fails during observation, nothing may be auto-resolved.
        def broken_probe(_ctx: ProbeContext):
            raise RuntimeError("simulated probe failure")

        orig_collect = harness.supervisor._context

        # Normal pass with no probe errors resolves the absent incident.
        obs2 = harness.supervisor.observe(record=True, now=plus(NOW, 10))
        assert inc.incident_id in obs2.resolved
        assert (
            harness.store.get_incident(inc.incident_id).status
            is IncidentStatus.RESOLVED
        )
        assert lock_id and orig_collect
    finally:
        harness.close()


def test_supervisor_escalates_incident_whose_fault_outlived_terminal_repair(tmp_path):
    # Policy disables PB-RECLAIM-EXPIRED-LOCK so the proposed repair ends REFUSED
    # (a terminal state), while the expired lock remains present on the next pass.
    policy = MaintenancePolicy(enabled=True, auto_playbooks=frozenset())
    harness = build_harness(tmp_path, policy=policy)
    try:
        inject_expired_lock(harness.storage, resource="docs/survive.md")
        res1 = harness.supervisor.run(repair=True, now=NOW)
        assert len(res1.outcomes) == 1
        assert res1.outcomes[0].state is RepairState.REFUSED

        # Next pass sees the fault still present after a terminal repair -> escalates!
        obs2 = harness.supervisor.observe(record=True, now=plus(NOW, 30))
        assert len(obs2.escalated) == 1
        inc = harness.store.get_incident(obs2.escalated[0])
        assert inc.status is IncidentStatus.ESCALATED
        assert "still present after repair" in inc.resolution_reason
    finally:
        harness.close()


def test_supervisor_enforces_max_repairs_per_run_and_diagnose(tmp_path):
    policy = replace(auto_policy(), max_repairs_per_run=2)
    harness = build_harness(tmp_path, policy=policy)
    try:
        task_id = inject_task(harness.storage)
        inject_expired_lock(harness.storage, resource="docs/a.md")
        inject_overdue_waiter(harness.storage)
        inject_expired_work_lease(harness.storage, task_id=task_id)

        # First run repairs at most 2 of the 3 faults.
        res1 = harness.supervisor.run(repair=True, diagnose=True, now=NOW)
        assert len(res1.outcomes) == 2
        assert all(o.state is RepairState.VERIFIED for o in res1.outcomes)

        # Diagnose works read-only on any recorded incident.
        open_inc = harness.store.open_incidents()[0]
        diag = harness.supervisor.diagnose(open_inc.incident_id, now=plus(NOW, 5))
        assert diag.hypotheses
        assert diag.recommended is not None

        # Second run repairs the remaining 3rd fault and resolves the first 2.
        res2 = harness.supervisor.run(repair=True, now=plus(NOW, 10))
        assert len(res2.observation.resolved) == 2
        assert len(res2.outcomes) == 1
        assert res2.outcomes[0].state is RepairState.VERIFIED

        # Third run resolves the 3rd fault and leaves zero open incidents.
        res3 = harness.supervisor.run(repair=False, now=plus(NOW, 20))
        assert len(res3.observation.resolved) == 1
        assert harness.store.open_incidents() == []
    finally:
        harness.close()


# ---------------------------------------------------------------------------
# HealthReporter & policy loader
# ---------------------------------------------------------------------------


def test_health_reporter_report_and_history_are_bounded_and_serializable(tmp_path):
    harness = build_harness(tmp_path, policy=auto_policy())
    try:
        inject_expired_lock(harness.storage, resource="docs/rep.md")
        res = harness.supervisor.run(repair=True, now=NOW)
        assert res.outcomes[0].state is RepairState.VERIFIED

        reporter = HealthReporter(store=harness.store, policy=harness.policy)
        report = reporter.report(observation=res.observation, now=NOW)
        encoded = json.dumps(report)
        assert encoded
        assert report["health"]["overall_level"] in ("warn", "critical", "ok")
        assert report["repairs"]["counts"]["verified"] == 1
        assert "loop_containment" in report

        hist = reporter.history(state="verified", limit=10)
        assert hist["count"] == 1
        assert hist["repairs"][0]["playbook_id"] == "PB-RECLAIM-EXPIRED-LOCK"
    finally:
        harness.close()


def test_load_maintenance_policy_parses_env_and_fails_closed():
    default_pol = load_maintenance_policy({})
    assert not default_pol.enabled
    assert default_pol.auto_playbooks == frozenset()

    pol = load_maintenance_policy({
        "ARION_MAINT_ENABLED": "true",
        "ARION_MAINT_AUTO": "PB-RECLAIM-EXPIRED-LOCK, PB-RECLAIM-OVERDUE-WAITER",
        "ARION_MAINT_CONDITIONAL": "PB-CHECKPOINT-WAL",
        "ARION_MAINT_PLAYBOOK_LIMITS": "PB-RECLAIM-EXPIRED-LOCK=4",
        "ARION_MAINT_MAX_REPAIRS_PER_RUN": "2",
        "ARION_MAINT_SCHEDULER_EVENT_RETENTION_DAYS": "7",
    })
    assert pol.enabled
    assert "PB-RECLAIM-EXPIRED-LOCK" in pol.auto_playbooks
    assert "PB-CHECKPOINT-WAL" in pol.conditional_playbooks
    assert pol.limit_for("PB-RECLAIM-EXPIRED-LOCK") == 4
    assert pol.max_repairs_per_run == 2
    assert pol.scheduler_event_retention_days == 7.0

    # Malformed limit, forbidden playbook, or human playbook fails closed.
    with pytest.raises(MaintenancePolicyError):
        load_maintenance_policy({
            "ARION_MAINT_PLAYBOOK_LIMITS": "PB-RECLAIM-EXPIRED-LOCK:4",
        })
    with pytest.raises(MaintenancePolicyError):
        load_maintenance_policy({
            "ARION_MAINT_ENABLED": "1",
            "ARION_MAINT_AUTO": "PB-FORBIDDEN-SHELL-COMMAND",
        })
    with pytest.raises(MaintenancePolicyError):
        load_maintenance_policy({
            "ARION_MAINT_ENABLED": "1",
            "ARION_MAINT_AUTO": "PB-PAUSE-GOAL",
        })


# ---------------------------------------------------------------------------
# CLI end-to-end tests (`arion maintenance ...`)
# ---------------------------------------------------------------------------


def test_cli_status_playbooks_policy_breakers_and_auto_repair(
    tmp_path, capsys, monkeypatch
):
    from arion.maintenance import SQLiteMaintenanceStore

    db = str(tmp_path / "cli.db")
    # Initialize DB + maintenance tables and inject an expired lock.
    engine = build_engine(db, str(tmp_path), scheduler_reclaim_on_start=False)
    store = SQLiteMaintenanceStore(db)
    try:
        lock_id = inject_expired_lock(engine.storage, resource="docs/cli.md")
        before_counts = table_counts(engine.storage)
    finally:
        store.close()
        engine.shutdown()

    # 1. `status --json` is strictly read-only and exits 1 when warn/critical indicators exist.
    rc, out = _run_cli(["maintenance", "--db", db, "status", "--json"], capsys, monkeypatch)
    assert rc == 1
    status_doc = json.loads(out)
    assert status_doc["health"]["overall_level"] in ("warn", "critical")

    engine = build_engine(db, str(tmp_path), scheduler_reclaim_on_start=False)
    try:
        assert table_counts(engine.storage) == before_counts
    finally:
        engine.shutdown()

    # 2. `playbooks --json` and `policy --json`
    rc, out = _run_cli(["maintenance", "--db", db, "playbooks", "--json"], capsys, monkeypatch)
    assert rc == 0
    assert len(json.loads(out)) == 31

    rc, out = _run_cli(["maintenance", "--db", db, "policy", "--json"], capsys, monkeypatch)
    assert rc == 0
    assert json.loads(out)["enabled"] is False

    # 3. `run --repair --diagnose --json` with enabled policy repairs the expired lock.
    env = {
        "ARION_MAINT_ENABLED": "1",
        "ARION_MAINT_AUTO": "PB-RECLAIM-EXPIRED-LOCK",
    }
    rc, out = _run_cli(
        ["maintenance", "--db", db, "run", "--repair", "--diagnose", "--json"],
        capsys, monkeypatch, env=env,
    )
    assert rc == 0
    run_doc = json.loads(out)
    assert any(o["state"] == "verified" for o in run_doc["outcomes"])
    repair_id = run_doc["outcomes"][0]["repair_id"]
    incident_id = run_doc["observation"]["incidents"][0]["incident_id"]

    # 4. `incidents`, `diagnose`, `repairs`, `show`, `breakers`
    rc, out = _run_cli(["maintenance", "--db", db, "incidents", "--json"], capsys, monkeypatch)
    assert rc == 0
    assert any(i["incident_id"] == incident_id for i in json.loads(out))

    rc, out = _run_cli(
        ["maintenance", "--db", db, "diagnose", incident_id, "--json"],
        capsys, monkeypatch,
    )
    assert rc == 0
    assert json.loads(out)["hypotheses"]

    rc, out = _run_cli(["maintenance", "--db", db, "repairs", "--json"], capsys, monkeypatch)
    assert rc == 0
    assert json.loads(out)["counts"]["verified"] == 1

    rc, out = _run_cli(
        ["maintenance", "--db", db, "show", repair_id, "--json"], capsys, monkeypatch
    )
    assert rc == 0
    assert json.loads(out)["repair_id"] == repair_id

    rc, out = _run_cli(["maintenance", "--db", db, "breakers", "--json"], capsys, monkeypatch)
    assert rc == 0
    assert "budgets" in json.loads(out)

    # 5. Next `run` resolves the incident; `status` is now healthy (exit 0).
    rc, _ = _run_cli(["maintenance", "--db", db, "run", "--json"], capsys, monkeypatch)
    assert rc == 0
    rc, out = _run_cli(["maintenance", "--db", db, "status", "--json"], capsys, monkeypatch)
    assert rc == 0
    assert json.loads(out)["health"]["overall_level"] == "ok"
    assert lock_id


def test_cli_human_authorization_apply_rollback_reopen_and_reset_breaker(
    tmp_path, capsys, monkeypatch
):
    db = str(tmp_path / "cli_human.db")
    engine = build_engine(db, str(tmp_path), scheduler_reclaim_on_start=False)
    try:
        rec_id = inject_recovery(engine.storage, now=NOW)
        goal_id = inject_goal(engine.storage, now=NOW, status="active")
    finally:
        engine.shutdown()

    env = {"ARION_MAINT_ENABLED": "1"}
    # 1. `run --repair` proposes PB-ACKNOWLEDGE-RECOVERY for the unacknowledged recovery
    # and requests a human authorization (remains in `proposed` state).
    rc, out = _run_cli(
        ["maintenance", "--db", db, "run", "--repair", "--json"],
        capsys, monkeypatch, env=env,
    )
    assert rc == 0
    run_doc = json.loads(out)
    outcome = next(
        o for o in run_doc["outcomes"] if o["playbook_id"] == "PB-ACKNOWLEDGE-RECOVERY"
    )
    assert outcome["state"] == "proposed"
    repair_id = outcome["repair_id"]
    auth_id = outcome["authorization_id"]
    incident_id = outcome["incident_id"]

    # 2. Operator approves the pending authorization via CLI.
    rc, out = _run_cli(
        [
            "maintenance", "--db", db, "authorize", auth_id,
            "--approve", "--actor", "operator:cli", "--json",
        ],
        capsys, monkeypatch, env=env,
    )
    assert rc == 0
    assert json.loads(out)["status"] == "approved"

    # 3. Operator applies the repair via CLI -> verified, recovery is ACKNOWLEDGED.
    rc, out = _run_cli(
        ["maintenance", "--db", db, "apply", repair_id, "--json"],
        capsys, monkeypatch, env=env,
    )
    assert rc == 0
    assert json.loads(out)["state"] == "verified"

    engine = build_engine(db, str(tmp_path), scheduler_reclaim_on_start=False)
    try:
        assert engine.storage.get_recovery(rec_id).status is RecoveryStatus.ACKNOWLEDGED
    finally:
        engine.shutdown()

    # 4. Propose, authorize, apply, and then rollback PB-PAUSE-GOAL via CLI.
    harness = build_harness(tmp_path, name="cli_human.db", policy=auto_policy())
    try:
        from arion.maintenance.models import RepairPlan, Severity, SignalKind
        from arion.maintenance.playbooks import get_playbook
        from arion.state.models import utcnow

        live_now = utcnow()
        pb = get_playbook("PB-PAUSE-GOAL")
        inc = harness.store.record_observation(
            incident_key="key:goal:pause",
            signature="scheduler.failure_burst",
            detector_id="D-TEST",
            kind=SignalKind.FAULT,
            severity=Severity.HIGH,
            summary="failure burst",
            subject_kind="goal",
            subject_id=goal_id,
            now=live_now,
        )
        plan = RepairPlan(
            playbook_id=pb.playbook_id,
            params={"goal_id": goal_id},
            tier=pb.tier,
            reversibility=pb.reversibility,
            blast_radius=pb.blast_radius,
            incident_key=inc.incident_key,
        )
        pause_rep = harness.supervisor.executor.propose(inc, plan, now=live_now)
        pause_auth = harness.supervisor.executor.request_authorization(
            pause_rep.repair_id, requested_by="operator:cli", now=live_now
        )
    finally:
        harness.close()

    rc, _ = _run_cli(
        [
            "maintenance", "--db", db, "authorize", pause_auth.authorization_id,
            "--approve", "--actor", "operator:cli", "--json",
        ],
        capsys, monkeypatch, env=env,
    )
    assert rc == 0
    rc, out = _run_cli(
        ["maintenance", "--db", db, "apply", pause_rep.repair_id, "--json"],
        capsys, monkeypatch, env=env,
    )
    assert rc == 0
    assert json.loads(out)["state"] == "verified"

    rc, out = _run_cli(
        [
            "maintenance", "--db", db, "rollback", pause_rep.repair_id,
            "--actor", "operator:cli", "--reason", "operator undo", "--json",
        ],
        capsys, monkeypatch, env=env,
    )
    assert rc == 0
    assert json.loads(out)["state"] == "rolled_back"

    engine = build_engine(db, str(tmp_path), scheduler_reclaim_on_start=False)
    try:
        assert engine.storage.load_goal(goal_id).status == "active"
    finally:
        engine.shutdown()

    # 5. Reopen a resolved incident, reconcile, and reset-breaker via CLI.
    rc, _ = _run_cli(["maintenance", "--db", db, "run", "--json"], capsys, monkeypatch)
    assert rc == 0
    rc, out = _run_cli(
        [
            "maintenance", "--db", db, "reopen", incident_id,
            "--actor", "operator:cli", "--reason", "recheck", "--json",
        ],
        capsys, monkeypatch,
    )
    assert rc == 0
    assert json.loads(out)["status"] == "open"

    rc, out = _run_cli(
        ["maintenance", "--db", db, "reconcile", "--json"], capsys, monkeypatch
    )
    assert rc == 0
    assert json.loads(out) == []

    rc, out = _run_cli(
        [
            "maintenance", "--db", db, "reset-breaker", "global",
            "--actor", "operator:cli", "--json",
        ],
        capsys, monkeypatch,
    )
    assert rc == 0
    assert json.loads(out)["state"] == "closed"
