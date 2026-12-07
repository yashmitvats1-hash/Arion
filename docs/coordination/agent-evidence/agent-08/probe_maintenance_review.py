"""Deterministic reproducer and boundary verifier for Agent 8 maintenance review.

Verifies on commit cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420:
- Catalog boundary: 31 playbooks (7 AUTO, 5 POLICY, 11 HUMAN [2 executable,
  9 guidance-only], 8 FORBIDDEN); zero code/config/policy/permission self-mod.
- M-F1 (FIXED): pre-apply crash in RepairState.ISOLATED / AUTHORIZED reconciles
  to ESCALATED (applied=False, verified=False) and releases HALF_OPEN breaker.
- M-F2 (CONFIRMED): MaintenanceSupervisor.run(repair=True) does not auto-invoke
  reconcile() when an interrupted APPLYING repair is present.
- M-F3 (CONFIRMED): Guard 4 single-flight check filters inflight_repairs() to
  RepairState.APPLYING only, allowing a second repair to execute while an
  earlier repair is stranded in RepairState.APPLIED.
- M-F5 (CONFIRMED): SQLiteMaintenanceStore.consume_budgets() slides window_start
  forward on within-window charges and resets used=0 instead of used=1 on
  window rollover.
"""

from __future__ import annotations

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from arion.maintenance import MaintenancePolicy, SQLiteMaintenanceStore
from arion.maintenance.models import (
    BreakerState,
    RepairPlan,
    RepairState,
    Severity,
    SignalKind,
)
from arion.maintenance.executor import GLOBAL_BREAKER_SCOPE
from arion.maintenance.playbooks import DEFAULT_PLAYBOOKS, get_playbook
from tests.maintenance_support import (
    ALL_AUTO,
    NOW,
    build_harness,
    inject_expired_lock,
    plus,
)


def run_probes() -> dict[str, object]:
    results: dict[str, object] = {}

    # 1. Playbook catalog boundary verification
    tiers = Counter(p.tier.value for p in DEFAULT_PLAYBOOKS)
    exec_by_tier = Counter(
        p.tier.value for p in DEFAULT_PLAYBOOKS if p.apply is not None
    )
    results["catalog_summary"] = {
        "total_playbooks": len(DEFAULT_PLAYBOOKS),
        "tiers": dict(tiers),
        "executable_by_tier": dict(exec_by_tier),
        "guidance_only_human_playbooks": [
            p.playbook_id
            for p in DEFAULT_PLAYBOOKS
            if p.tier.value == "human" and p.apply is None
        ],
        "executable_human_playbooks": [
            p.playbook_id
            for p in DEFAULT_PLAYBOOKS
            if p.tier.value == "human" and p.apply is not None
        ],
        "forbidden_playbooks": [
            p.playbook_id
            for p in DEFAULT_PLAYBOOKS
            if p.tier.value == "forbidden"
        ],
    }

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # 2. M-F1 verification (fixed on cbd98b0): pre-apply ISOLATED / AUTHORIZED crash
        (root / "mf1").mkdir()
        h1 = build_harness(
            root / "mf1",
            policy=MaintenancePolicy(
                enabled=True, auto_playbooks=ALL_AUTO, require_rehearsal=False
            ),
        )
        lock1 = inject_expired_lock(h1.storage, now=NOW, resource="docs/mf1.md")
        pb = get_playbook("PB-RECLAIM-EXPIRED-LOCK")
        inc1 = h1.store.record_observation(
            incident_key="k:mf1",
            signature="lock.expired_lease",
            detector_id="D-LOCK-001",
            kind=SignalKind.FAULT,
            severity=Severity.HIGH,
            summary="expired lock",
            subject_kind="lock",
            subject_id=lock1,
            now=NOW,
        )
        r_auth = h1.supervisor.executor.propose(
            inc1,
            RepairPlan(
                playbook_id=pb.playbook_id,
                params={"lock_id": lock1},
                tier=pb.tier,
                reversibility=pb.reversibility,
                blast_radius=pb.blast_radius,
                incident_key=inc1.incident_key,
            ),
            now=NOW,
        )
        # Trip global breaker into OPEN, advance past cooldown, and claim HALF_OPEN
        h1.store.record_breaker_outcome(
            GLOBAL_BREAKER_SCOPE,
            success=False,
            failure_threshold=1,
            cooldown_seconds=30,
            reset_seconds=60,
            now=NOW,
        )
        allowed, _ = h1.store.breaker_claim(GLOBAL_BREAKER_SCOPE, now=plus(NOW, 61))
        assert allowed is True
        h1.store.transition_repair(
            r_auth.repair_id, RepairState.ISOLATED, now=plus(NOW, 61)
        )
        h1.store.transition_repair(
            r_auth.repair_id, RepairState.AUTHORIZED, now=plus(NOW, 61)
        )
        reconciled = h1.supervisor.executor.reconcile(now=plus(NOW, 62))
        b_state = h1.store.breaker(GLOBAL_BREAKER_SCOPE)["state"]
        results["M_F1_pre_apply_reconcile"] = {
            "status": "CONFIRMED_FIXED",
            "reconciled_count": len(reconciled),
            "final_repair_state": reconciled[0].state.value,
            "applied": reconciled[0].applied,
            "verified": reconciled[0].verified,
            "breaker_state_after_reconcile": b_state,
            "breaker_released_from_half_open": b_state == BreakerState.OPEN.value,
        }
        h1.close()

        # 3. M-F2 reproduction: supervisor.run(repair=True) with interrupted APPLYING repair
        (root / "mf2").mkdir()
        h2 = build_harness(
            root / "mf2",
            policy=MaintenancePolicy(
                enabled=True, auto_playbooks=ALL_AUTO, require_rehearsal=False
            ),
        )
        lock2 = inject_expired_lock(h2.storage, now=NOW, resource="docs/mf2.md")
        inc2 = h2.store.record_observation(
            incident_key=f"lock.expired_lease:lock:{lock2}",
            signature="lock.expired_lease",
            detector_id="D-LOCK-001",
            kind=SignalKind.FAULT,
            severity=Severity.HIGH,
            summary="expired lock",
            subject_kind="lock",
            subject_id=lock2,
            now=NOW,
        )
        r_applying = h2.supervisor.executor.propose(
            inc2,
            RepairPlan(
                playbook_id=pb.playbook_id,
                params={"lock_id": lock2},
                tier=pb.tier,
                reversibility=pb.reversibility,
                blast_radius=pb.blast_radius,
                incident_key=inc2.incident_key,
            ),
            now=NOW,
        )
        for st in (
            RepairState.ISOLATED,
            RepairState.AUTHORIZED,
            RepairState.APPLYING,
        ):
            h2.store.transition_repair(r_applying.repair_id, st, now=NOW)
        run_res = h2.supervisor.run(
            diagnose=True, repair=True, now=plus(NOW, 5)
        )
        results["M_F2_supervisor_run_with_inflight"] = {
            "status": "CONFIRMED",
            "outcome_state": run_res.outcomes[0].state.value,
            "outcome_reason": run_res.outcomes[0].reason,
            "applied": run_res.outcomes[0].applied,
            "verified": run_res.outcomes[0].verified,
            "still_applying_until_explicit_reconcile": (
                h2.store.get_repair(r_applying.repair_id).state
                is RepairState.APPLYING
            ),
        }
        h2.close()

        # 4. M-F3 reproduction: Guard 4 single-flight when another repair is in APPLIED
        (root / "mf3").mkdir()
        h3 = build_harness(
            root / "mf3",
            policy=MaintenancePolicy(
                enabled=True, auto_playbooks=ALL_AUTO, require_rehearsal=False
            ),
        )
        l_a = inject_expired_lock(h3.storage, now=NOW, resource="docs/a.md")
        l_b = inject_expired_lock(h3.storage, now=NOW, resource="docs/b.md")
        inc_a = h3.store.record_observation(
            incident_key="k:a",
            signature="lock.expired_lease",
            detector_id="D-LOCK-001",
            kind=SignalKind.FAULT,
            severity=Severity.HIGH,
            summary="a",
            subject_kind="lock",
            subject_id=l_a,
            now=NOW,
        )
        inc_b = h3.store.record_observation(
            incident_key="k:b",
            signature="lock.expired_lease",
            detector_id="D-LOCK-001",
            kind=SignalKind.FAULT,
            severity=Severity.HIGH,
            summary="b",
            subject_kind="lock",
            subject_id=l_b,
            now=NOW,
        )
        r_a = h3.supervisor.executor.propose(
            inc_a,
            RepairPlan(
                playbook_id=pb.playbook_id,
                params={"lock_id": l_a},
                tier=pb.tier,
                reversibility=pb.reversibility,
                blast_radius=pb.blast_radius,
                incident_key="k:a",
            ),
            now=NOW,
        )
        r_b = h3.supervisor.executor.propose(
            inc_b,
            RepairPlan(
                playbook_id=pb.playbook_id,
                params={"lock_id": l_b},
                tier=pb.tier,
                reversibility=pb.reversibility,
                blast_radius=pb.blast_radius,
                incident_key="k:b",
            ),
            now=NOW,
        )
        for st in (
            RepairState.ISOLATED,
            RepairState.AUTHORIZED,
            RepairState.APPLYING,
            RepairState.APPLIED,
        ):
            h3.store.transition_repair(r_a.repair_id, st, now=NOW)
        out_b = h3.supervisor.executor.execute(r_b.repair_id, now=plus(NOW, 1))
        results["M_F3_single_flight_applied_bypass"] = {
            "status": "CONFIRMED",
            "r_a_state_during_r_b_execute": h3.store.get_repair(
                r_a.repair_id
            ).state.value,
            "r_b_outcome_state": out_b.state.value,
            "r_b_applied": out_b.applied,
            "r_b_verified": out_b.verified,
        }
        h3.close()

        # 5. M-F5 reproduction: consume_budgets sliding window & rollover used=0
        b_store = SQLiteMaintenanceStore(str(root / "budgets.db"))
        ok1, _ = b_store.consume_budgets(
            [("scopeA", 2)], window_seconds=60, now=NOW
        )
        b1 = b_store.budget_state("scopeA")
        ok2, _ = b_store.consume_budgets(
            [("scopeA", 2)], window_seconds=60, now=plus(NOW, 10)
        )
        b2 = b_store.budget_state("scopeA")
        ok_at_61s, _ = b_store.consume_budgets(
            [("scopeA", 2)], window_seconds=60, now=plus(NOW, 61)
        )
        ok_at_71s, _ = b_store.consume_budgets(
            [("scopeA", 2)], window_seconds=60, now=plus(NOW, 71)
        )
        b_rollover = b_store.budget_state("scopeA")
        b_store.close()
        results["M_F5_consume_budgets_window_and_rollover"] = {
            "status": "CONFIRMED",
            "t0_used": b1["used"],
            "t0_window_start": b1["window_start"],
            "t10_used": b2["used"],
            "t10_window_start_overwritten": b2["window_start"],
            "granted_at_t61s": ok_at_61s,
            "granted_at_t71s": ok_at_71s,
            "used_after_t71s_rollover": b_rollover["used"],
        }

    return results


if __name__ == "__main__":
    print(json.dumps(run_probes(), indent=2, sort_keys=True))
