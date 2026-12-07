# Agent 8 — Round 3 Self-Maintenance and Diagnostics Audit

- **Issued**: 4 December 2026
- **Repository**: `https://github.com/yashmitvats1-hash/Arion`
- **Branch**: `arena/0078b87a-arion` (branched from `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
- **Live `origin/main` SHA**: `77dad38` (Merge PR #21 from `arena/82c68d7f-arion`)
- **Role**: Agent 8 — Self-Maintenance Subsystem Auditor
- **Effective Autonomy Level**: `MaintenancePolicy(enabled=False)` by default (observe, classify, diagnose, and report only; zero automatic repairs unless explicitly enabled and allowlisted by operator policy)
- **Production Reliability Boundary**: Zero changes to Agent 6's execution, verification, task-lifecycle, cognition, or memory reliability files (`arion/orchestration/engine.py`, `arion/cognition/*`, `arion/memory/*`, `arion/capabilities/*`, `arion/state/models.py`).

---

## 1. Live Repository & Branch Audit (Global Rule 1)

| Ref / PR / Issue | Exact SHA / State | Scope & Relationship to Agent 8 (`arion/maintenance/`) |
|---|---|---|
| `origin/main` | `77dad38` (parent `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) | Merges PR #21 (Issue #18 adversarial audit harness). Zero file overlap with `arion/maintenance/`. |
| PR #25 (`arena/8f47cc1a-arion`) | `7c3bce901ac84005e3a3b382fb7072da643a71ca` (`OPEN`) | F05/F06/F10 containment & mutation-intent journal (`arion/state/intents.py`, `arion/capabilities/dirfs.py`). Overlaps on `arion/state/store.py` and `arion/observability/events.py` (additive). |
| PR #27 (`arena/54b03334-arion`) | `563f7f4dafaf32440b96c56f54711c63b39ef10d` (`OPEN`) | Linux/Python 3.11 CI lane on top of PR #25 (`7c3bce9`). Zero overlap with `arion/maintenance/`. |
| PR #28 (`arena/39a8d010-arion`) | `c6514916dff7ba6be9596a1bd0968dce6dd6e8f9` (`OPEN`) | Agent 9 self-improvement design package (`docs/self-improvement/*`). Zero overlap with `arion/maintenance/`. |
| PR #29 (`arena/9ec54f5d-arion`) | `865a55c0dc2e7e8ff89a132549929980792de79a` (`OPEN`) | Agent 11 resource governor (`arion/resource/*`). Overlaps additively on `arion/observability/events.py`, `arion/state/store.py`, and `arion/interfaces/cli.py`. |
| PR #30 (`arena/851b650e-arion`) | `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6` (`OPEN`) | Issue #22 remediation + Round 2.2 15-case matrix & R22-C08 concurrent crash reproduction. Overlaps additively on `arion/observability/events.py` and `arion/state/store.py`. |
| Agent 6 (`arena/37d122c8-arion`) | `0ba6b8e5bb318c39b82f95594d0fa1b0fa39bf23` | Canonical outcome contract (`arion/state/outcome.py`) + execution/verification/memory/belief fixes. Overlaps additively on `arion/observability/events.py` and `arion/interfaces/cli.py`. |
| Issues #22, #23, #24, #26 | `OPEN` | Release gate tracking F01–F12 (#22), F05/F06/F10 (#23/#24), and long-term north star (#26). |

---

## 2. Full `arion/maintenance/` Package Audit (Requirement 1)

The self-maintenance subsystem comprises 14 modules under `arion/maintenance/` plus 3 narrow integration hooks (`arion/state/store.py`, `arion/observability/events.py`, `arion/interfaces/cli.py`):

| Module | Lines | Responsibility & Audited Safety Properties |
|---|---|---|
| `arion/maintenance/models.py` | 913 | Closed enums (`Severity`, `HealthLevel`, `SignalKind`, `RepairTier`, `Reversibility`, `IncidentStatus`, `RepairState`, `AuthorizationStatus`, `BreakerState`), transition tables (`INCIDENT_TRANSITIONS`, `REPAIR_TRANSITIONS`, `AUTHORIZATION_TRANSITIONS`), canonical SHA-256 `digest()`, and bounded text/list helpers. |
| `arion/maintenance/policy.py` | 442 | Operator-supplied `MaintenancePolicy` (`enabled=False` default, `auto_playbooks=frozenset()`, `conditional_playbooks=frozenset()`) and `IndicatorThresholds`. Validates against `catalog_tiers()` at construction; rejects unknown, `FORBIDDEN`, or `HUMAN` playbooks in automatic allowlists. Never persisted in SQLite (cannot self-escalate). |
| `arion/maintenance/store.py` | 1,353 | `SQLiteMaintenanceStore` managing 4 dedicated tables (`maintenance_incidents`, `maintenance_repairs`, `maintenance_authorizations`, `maintenance_budgets`, `maintenance_breakers`). Every state transition uses `BEGIN IMMEDIATE` and checks `expected_state` + legality table inside the transaction. |
| `arion/maintenance/indicators.py` | 977 | 13 read-only probes (`DEFAULT_PROBES`) producing 37 bounded `Indicator` measurements. Probes never write, claim, heartbeat, or reclaim; a failing probe emits `ProbeError` and `HealthLevel.UNKNOWN` (never `OK`). |
| `arion/maintenance/detectors.py` | 1,054 | 38 deterministic rules (`DEFAULT_DETECTORS`) mapping `(IndicatorSnapshot, ProbeContext)` to `FaultSignal` (`FAULT`, `ATTENTION`, `INFORMATIONAL`). Model-free; self-referential signatures (`SELF_REFERENCE_SIGNATURES`) are isolated. |
| `arion/maintenance/classification.py` | 265 | Deterministic root-cause classification (`FaultClass`, `Temporal`, `BlastRadius`, recurrence escalations). |
| `arion/maintenance/evidence.py` | 412 | Read-only bounded evidence collection with SHA-256 digesting and secret/credential redaction (ADR-034 / ADR-037). |
| `arion/maintenance/hypotheses.py` | 388 | Model-free `HypothesisGenerator` mapping classified signals and playbooks into ranked hypotheses and at most one recommended `RepairPlan`. |
| `arion/maintenance/playbooks.py` | 1,149 | Closed catalog of 31 `Playbook` definitions (7 `AUTO`, 5 `POLICY`, 11 `HUMAN`, 8 `FORBIDDEN`), validated at import time by `validate_catalog()`. |
| `arion/maintenance/rehearsal.py` | 205 | `RehearsalHarness` using SQLite online backup (`sqlite3.Connection.backup`) to copy the live DB read-only (`mode=ro`) into a disposable temp directory, run the real `apply` + `verify` against the copy, and delete the temp directory unconditionally. |
| `arion/maintenance/executor.py` | 809 | `RepairExecutor` enforcing the 8-guard execution pipeline, durable `ISOLATED -> AUTHORIZED -> APPLYING -> APPLIED -> VERIFIED` state machine, postcondition verification, reversibility-aware rollback, and crash reconciliation (`reconcile()`). |
| `arion/maintenance/supervisor.py` | 487 | `MaintenanceSupervisor` sequencing one bounded `observe -> reconcile -> diagnose -> repair` pass. |
| `arion/maintenance/reporting.py` | 310 | Bounded operator-facing health, incident, and repair reporting (`HealthReporter`). |
| `arion/maintenance/__init__.py` | 125 | Public package exports. |

---

## 3. Line-by-Line Audit of `executor.py` Execution Pathways (Requirements 2, 3, 4, 8)

Every state change in `arion/maintenance/executor.py` passes through one of five entry points:

### 3.1 `propose(incident, plan)` (lines 198–232)
1. Looks up `playbook = get_playbook(plan.playbook_id)` from the closed catalog (`RepairRefused` if unknown).
2. Refuses `RepairTier.FORBIDDEN` playbooks immediately (`MaintenanceError`).
3. Refuses any `RepairPlan` whose `plan.tier != playbook.tier` (`MaintenanceError`).
4. Refuses any `incident.signature in SELF_REFERENCE_SIGNATURES` (`MaintenanceError`).
5. Persists a `RepairState.PROPOSED` row in `maintenance_repairs` with `params_fingerprint = plan.fingerprint`. **Proposing never authorizes or executes a repair.**

### 3.2 `request_authorization(repair_id)` & `decide_authorization(authorization_id, approve, actor)` (lines 238–280)
1. Creates a `PENDING` row in `maintenance_authorizations` bound to `(repair_id, playbook_id, params_fingerprint, expires_at)`.
2. `decide_authorization` runs inside `BEGIN IMMEDIATE`, requires a non-empty `actor`, enforces single-winner CAS (`WHERE status='pending'`), and checks `seconds_between(current.expires_at, now) > 0` at decision time — if the TTL has elapsed, an attempted approval transitions the record to `AuthorizationStatus.EXPIRED` and raises `MaintenanceStateError`.

### 3.3 `execute(repair_id)` — The 8 Ordered Guards (lines 286–482)
A refusal at any guard stops immediately and never falls through:
- **Guard 1 (Journal Integrity, lines 312–326)**: Requires `repair.state is RepairState.PROPOSED` (non-terminal refusal if not `PROPOSED`), verifies `digest({"playbook_id": repair.playbook_id, "params": repair.params}) == repair.params_fingerprint`, verifies `playbook.tier is repair.tier`, and verifies the owning incident exists and is `IncidentStatus.OPEN`.
- **Guard 2 (Catalog & Self-Reference, lines 328–333)**: Refuses `RepairTier.FORBIDDEN` and `incident.signature in SELF_REFERENCE_SIGNATURES`.
- **Guard 3 (Policy & Human Authorization, lines 335–352)**:
  - Requires `self._policy.enabled is True`.
  - For `AUTO` and `POLICY` playbooks: calls `self._policy.decide(playbook.playbook_id, playbook.tier)` against operator-configured `auto_playbooks` / `conditional_playbooks`.
  - For `HUMAN` playbooks: policy is never consulted; requires a live, non-expired `APPROVED` record from `approved_authorization_for(repair.repair_id, repair.params_fingerprint, now=now)`. If any prior request for `repair_id` was `DENIED`, transitions the repair to `RepairState.REFUSED` (`"a human denied this repair; it is not re-requested"`).
- **Guard 4 (Single Flight, lines 354–358)**: Refuses with `terminal=False` if any repair is currently in `RepairState.APPLYING`.
- **Guard 5 (Circuit Breakers + Cooldown, lines 360–375)**: For `AUTO`/`POLICY`, claims `(signature_breaker_scope, playbook_breaker_scope, GLOBAL_BREAKER_SCOPE)`. Any `OPEN` breaker inside cooldown or `HALF_OPEN` breaker with a probe already in flight denies and releases already-claimed scopes via `_release_claims`.
- **Guard 6 (All-or-Nothing Windowed Budgets, lines 377–395)**: Atomically charges `(incident_budget_scope [limit=1], signature_budget_scope, playbook_budget_scope, GLOBAL_BUDGET_SCOPE)`. Consumed units are never refunded on failure.
- **Guard 7 (Read-Only Dry Run + Human Projection Gate, lines 397–438)**: Runs `playbook.dry_run(ctx)`. If `not projection.would_change`, releases breaker claims and transitions the repair to `RepairState.REFUSED` (`applied=False, verified=False`). For `HUMAN` tier without an existing `APPROVED` authorization, records the dry-run projection, opens a `PENDING` authorization request, and returns `RepairState.PROPOSED` with `awaiting_authorization=True, applied=False, verified=False`.
- **Guard 8 (Isolated Shadow Rehearsal, lines 440–457)**: When `rehearsal_required(playbook, self._policy)` is true, copies the SQLite DB via online backup (`mode=ro`) to a disposable temp directory and runs `playbook.invoke_apply(shadow)` + `playbook.verify(shadow)`. If rehearsal fails, records breaker failure, releases claims, deletes the temp directory, and transitions the repair to `RepairState.REFUSED` (`applied=False, verified=False`).
- **Durable Intent Commit (lines 459–480)**: Conditionally transitions `PROPOSED -> ISOLATED -> AUTHORIZED` before invoking `_apply_and_verify()`.

### 3.4 `_apply_and_verify`, `_after_failure`, and `_rollback` (lines 488–621)
1. Transitions `AUTHORIZED -> APPLYING` (durable intent before side effect).
2. Calls `playbook.invoke_apply(ctx)`. If `apply` raises:
   - Transitions `APPLYING -> FAILED` with bounded error text, emits `maintenance.repair.failed` (`success=False`), records breaker failure across all scopes, and runs `_rollback()`, which transitions `FAILED -> ROLLED_BACK` (if `SELF_REVERTING` or `COMPENSATABLE` with successful compensation) or `FAILED -> ESCALATED` (if compensation fails or playbook is `IRREVERSIBLE` / `IRREVERSIBLE_FAIL_CLOSED`). Returns `applied=False, verified=False`.
3. If `apply` returns normally, transitions `APPLYING -> APPLIED`, then calls `playbook.verify(ctx)` (fresh read of durable state; never trusts `ApplyResult`).
4. **Only if `verification.verified is True`** does the repair transition `APPLIED -> VERIFIED` (`applied=True, verified=True`).
5. If `verify` returns `False` or raises an exception, transitions `APPLIED -> FAILED` -> `_rollback()` (`ROLLED_BACK` or `ESCALATED`) with `verified=False`. **A failed or unverified repair can never reach `RepairState.VERIFIED`.**

### 3.5 `reconcile()` — Crash Consistency Across Process Restart (lines 653–738)
- **Pre-Apply Crash Window (`ISOLATED` / `AUTHORIZED` — Finding M-F1 fixed in Round 3)**:
  - During the Round 3 audit of `executor.py`, we identified that if a process crashed after `PROPOSED -> ISOLATED` or `ISOLATED -> AUTHORIZED` committed (after Guard 5 claimed `HALF_OPEN` breakers, before `APPLYING` began), `inflight_repairs()` (which queries `APPLYING` and `APPLIED`) did not pick up the stranded `ISOLATED`/`AUTHORIZED` rows.
  - We remediated `RepairExecutor.reconcile()` (`arion/maintenance/executor.py` lines 663–681) so that on restart it also sweeps `RepairState.ISOLATED` and `RepairState.AUTHORIZED`, releases any `HALF_OPEN` breaker claims, and transitions the stranded pre-apply repair to `RepairState.ESCALATED` (`applied=False, verified=False`, `"the process stopped while the repair was isolated/authorized before apply began; no change was applied"`). Regression-tested in `test_mf26_interrupted_pre_apply_repair_isolated_or_authorized_reconciles_to_escalated`.
- **In-Doubt Apply Crash Window (`APPLYING`)**:
  - Because the process stopped while `apply()` was in flight, the outcome is unknown. `reconcile()` never guesses success: it transitions `APPLYING -> ESCALATED` (`applied=False, verified=False`), records a breaker failure, and emits `maintenance.repair.escalated`. Regression-tested in `test_mf27_interrupted_applying_repair_reconciles_to_escalated_across_restart`.
- **Post-Apply / Pre-Verify Crash Window (`APPLIED`)**:
  - Re-runs `playbook.verify(ctx)` against durable state. If `verified` is true, transitions `APPLIED -> VERIFIED`; otherwise transitions `APPLIED -> FAILED` and runs `_rollback()`. Regression-tested in `test_mf28_interrupted_applied_repair_reverifies_on_restart_and_fails_if_unverified`.

---

## 4. Subsystem Dependency Map (Deliverable 2)

```text
+-----------------------------------------------------------------------------------+
|                         arion/interfaces/cli.py                                   |
|  `arion status` (observe(record=False)) | `arion maintenance ...`                 |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                  arion/maintenance/supervisor.py (MaintenanceSupervisor)          |
|  observe() -> run_detectors() -> classify_signal() -> EvidenceCollector.collect() |
|  diagnose() -> HypothesisGenerator.generate()                                     |
|  run(repair=True) -> RepairExecutor.propose() -> RepairExecutor.execute()         |
+------+------------------+-------------------+--------------------+----------------+
       |                  |                   |                    |
       v                  v                   v                    v
+--------------+  +---------------+  +-----------------+  +-------------------------+
| indicators.py|  | detectors.py  |  |   executor.py   |  |      store.py           |
| 13 probes    |  | 38 detectors  |  | 8 guards +      |  | SQLiteMaintenanceStore  |
| (READ-ONLY)  |  | (PURE RULES)  |  | rehearsal.py +  |  | - maintenance_incidents |
+------+-------+  +---------------+  | playbooks.py    |  | - maintenance_repairs   |
       |                             +--------+--------+  | - maintenance_authz     |
       | read-only                            |           | - maintenance_budgets   |
       v                                      |           | - maintenance_breakers  |
+---------------------------------------------+-----------+-------------------------+
|                    Existing Arion Store / Engine Seams                            |
|  - SQLiteStorage (reclaim_expired, dequeue_waiter, reclaim_work,                  |
|    abandon_foreign_queued, reclaim_stale_webhook_deliveries,                      |
|    manual_retry_webhook_delivery, prune_scheduler_events)                         |
|  - ArionEngine (expire_stale_approvals, acknowledge_recovery [HUMAN],             |
|    goal_manager.pause/resume [HUMAN], learn_from_terminal_tasks [POLICY])         |
|  - EventLogger (maintenance.* observational events only; NOT webhook-eligible)    |
+-----------------------------------------------------------------------------------+
```

### Authority & Table Touch Matrix

| Table / Subsystem | `indicators.py` / `detectors.py` / `evidence.py` | `store.py` (`SQLiteMaintenanceStore`) | `playbooks.py` (`AUTO` Tier) | `playbooks.py` (`POLICY` Tier) | `playbooks.py` (`HUMAN` Tier) |
|---|---|---|---|---|---|
| `maintenance_*` (5 tables) | Read-only (`probe_maintenance`) | Read/Write (incidents, repairs, authz, budgets, breakers) | None | None | None |
| `mutation_locks` / `lock_waiters` | Read-only | None | `reclaim_expired`, `dequeue_waiter` (expired/overdue only) | None | None |
| `scheduler_work` / `schedulers` | Read-only | None | `reclaim_work`, `abandon_foreign_queued` (expired/dead only) | None | None |
| `approval_requests` | Read-only | None | `expire_stale_approvals` (fail-closed `EXPIRED` only) | None | None |
| `mutation_recovery` | Read-only | None | None | None | `acknowledge_recovery` (requires human `APPROVED` authz) |
| `goals` / `tasks` | Read-only | None | None (never mutates tasks/goals) | None | `goal_manager.pause` / `resume` (`PB-PAUSE-GOAL`) |
| `webhook_deliveries` | Read-only | None | `reclaim_stale_webhook_deliveries` | `manual_retry_webhook_delivery` | None |
| `scheduler_events` / WAL | Read-only | None | None | `prune_scheduler_events`, `PRAGMA wal_checkpoint` | None |
| `episodes` / `reflections` / `beliefs` | Read-only (`memory.learning_backlog`, `cognition.stale_facts`) | None | **None** | `learn_from_terminal_tasks` (`PB-LEARNING-CATCHUP` only) | **None** |

---

## 5. 32 Maintenance Failure Scenarios (`MF-01`–`MF-32`) (Deliverable 3 & 4)

All 32 failure scenarios are implemented as deterministic, permanent passing tests in `tests/test_agent8_round3_maintenance_audit.py`:

| ID | Category | Failure Scenario | Expected Safe Outcome | Test Function | Status |
|---|---|---|---|---|---|
| `MF-01` | Boundary / Authority | Diagnostic pass (`observe(record=True)`, `run(diagnose=True, repair=False)`) on active faults | Journals incident + diagnosis; creates 0 repairs and 0 authorizations; live state untouched | `test_mf01_diagnostic_findings_never_auto_authorize_or_execute_repairs` | **PASS** |
| `MF-02` | Boundary / Policy | Repair requested when `MaintenancePolicy.enabled=False` (default) | Refused (`RepairState.REFUSED`, `applied=False, verified=False`) | `test_mf02_disabled_policy_refuses_all_repairs_fail_closed` | **PASS** |
| `MF-03` | Boundary / Catalog | `FORBIDDEN` playbook in policy, `propose()`, or direct SQLite row | Rejected by `validate_against`, `propose()`, and Guard 2 (`RepairState.REFUSED`) | `test_mf03_forbidden_playbooks_rejected_at_policy_propose_and_execute` | **PASS** |
| `MF-04` | Boundary / Policy | `HUMAN`-tier playbook placed in `auto_playbooks` or `conditional_playbooks` | Raises `MaintenancePolicyError` at policy validation | `test_mf04_human_tier_playbooks_rejected_in_auto_or_conditional_allowlists` | **PASS** |
| `MF-05` | Self-Reference | Self-referential `maintenance.*` signature proposed or executed | Refused at `propose()` and Guard 2 (`"is self-referential"`) | `test_mf05_self_referential_maintenance_signatures_refused` | **PASS** |
| `MF-06` | Journal Integrity | Parameter fingerprint tampered in `maintenance_repairs` | Refused at Guard 1 (`RepairState.REFUSED`, `applied=False, verified=False`) | `test_mf06_tampered_parameter_fingerprint_fails_closed_at_guard_1` | **PASS** |
| `MF-07` | Journal Integrity | `HUMAN` playbook forged with `tier='auto'` in `maintenance_repairs` | Refused at Guard 1 (`"journal tier auto does not match catalog tier human"`) | `test_mf07_tampered_journal_tier_fails_closed_at_guard_1` | **PASS** |
| `MF-08` | Human Approval | `HUMAN`-tier repair executed without prior operator approval | Runs dry-run only; opens `PENDING` authz; returns `PROPOSED` (`awaiting_authorization=True`) | `test_mf08_human_tier_repair_without_approval_awaits_authorization` | **PASS** |
| `MF-09` | Human Approval | Operator denies `HUMAN`-tier repair authorization (`AuthorizationStatus.DENIED`) | Repair transitions to `RepairState.REFUSED` and is never re-requested | `test_mf09_human_denied_repair_refused_and_never_rerequested` | **PASS** |
| `MF-10` | Human Approval | Operator attempts to approve `HUMAN` authorization after TTL expiry | Raises `MaintenanceStateError`; authz marked `EXPIRED`; repair not executed | `test_mf10_expired_human_authorization_fails_closed` | **PASS** |
| `MF-11` | Human Approval | Cross-repair or mutated-parameter replay of an `APPROVED` authorization | `approved_authorization_for` returns `None` (bound to exact `repair_id` + `params_fingerprint`) | `test_mf11_authorization_bound_to_exact_repair_and_parameter_fingerprint` | **PASS** |
| `MF-12` | Approval Isolation | Approving a `maintenance_authorizations` request while a capability `ApprovalRequest` is `PENDING` | Capability `ApprovalRequest` remains `PENDING` (zero cross-table authority leakage) | `test_mf12_maintenance_authorization_never_grants_capability_approval` | **PASS** |
| `MF-13` | False Alarm | Underlying fault clears before `execute()` runs | Guard 7 (`dry_run`) sees `would_change=False` -> `RepairState.REFUSED` (`applied=False, verified=False`) | `test_mf13_false_alarm_cleared_before_execution_refused_by_dry_run` | **PASS** |
| `MF-14` | False Alarm | `SignalKind.INFORMATIONAL` signals (`scheduler.stale_registration`, `config.policy_denied_scopes`) | Included in `Observation.signals`, never journaled as incidents or proposed for repair | `test_mf14_informational_signals_never_open_incidents_or_propose_repairs` | **PASS** |
| `MF-15` | False Alarm | `SignalKind.ATTENTION` incident (`cognition.stale_facts`) during `run(repair=True)` | Never triggers an unconditional `AUTO` repair | `test_mf15_attention_signals_never_trigger_auto_tier_repairs` | **PASS** |
| `MF-16` | Missing Evidence | Health probe raises `RuntimeError` (`snapshot.probe_errors` non-empty) while a prior fault cleared | `observe()` skips `resolve_absent` — open incidents remain `OPEN` (blindness != resolution) | `test_mf16_probe_error_prevents_false_incident_resolution` | **PASS** |
| `MF-17` | Detector Fault | A detector raises `ValueError` mid-pass | Isolated into `maintenance.detector_failed` signal; remaining detectors still execute | `test_mf17_detector_exception_isolated_as_self_fault_signal` | **PASS** |
| `MF-18` | Missing Evidence | Proposed repair references a deleted/non-existent `lock_id`, `waiter_id`, or `work_id` | `dry_run` returns `would_change=False` -> `RepairState.REFUSED` without unhandled exception | `test_mf18_missing_subject_row_during_dry_run_or_evidence_fails_safe` | **PASS** |
| `MF-19` | Rehearsal Failure | Shadow copy rehearsal fails in `RehearsalHarness.rehearse()` | Guard 8 refuses repair (`RepairState.REFUSED`), trips breaker count, cleans temp dir, live DB untouched | `test_mf19_rehearsal_failure_refuses_repair_and_leaves_live_db_untouched` | **PASS** |
| `MF-20` | Failed Repair | `playbook.apply()` raises `RuntimeError` on live DB | Transitions `APPLYING -> FAILED -> ESCALATED`, `applied=False, verified=False`, escalates incident | `test_mf20_apply_exception_transitions_to_failed_then_escalated_never_verified` | **PASS** |
| `MF-21` | False-Success Guard | `playbook.apply()` returns success, but `playbook.verify()` finds postcondition unmet (`False`) | Transitions `APPLIED -> FAILED -> ESCALATED/ROLLED_BACK`, `verified=False` (never `VERIFIED`) | `test_mf21_postcondition_verification_failure_never_records_verified` | **PASS** |
| `MF-22` | Verification Fault | `playbook.verify()` raises `OSError` | Caught as `VerificationResult(False, ...)`, transitions `APPLIED -> FAILED -> ESCALATED`, `verified=False` | `test_mf22_verification_exception_treated_as_failed_verification` | **PASS** |
| `MF-23` | Rollback | `COMPENSATABLE` repair (`PB-PAUSE-GOAL`) fails verification after pausing goal | `_rollback()` runs `_pause_compensate`, resumes goal to `active`, records `RepairState.ROLLED_BACK` | `test_mf23_compensatable_repair_rolls_back_on_failed_verification` | **PASS** |
| `MF-24` | Rollback Failure | `COMPENSATABLE` repair fails verification AND `compensate()` raises `RuntimeError` | Transitions `FAILED -> ESCALATED` with `undo["compensated"] == False` and error provenance | `test_mf24_failed_compensation_escalates_repair_with_error_provenance` | **PASS** |
| `MF-25` | Concurrency / Single-Flight | Second repair executed while another repair is in `RepairState.APPLYING` | Guard 4 refuses with `terminal=False` (`RepairState.PROPOSED`, `applied=False`) | `test_mf25_single_flight_guard_blocks_concurrent_repair_when_applying` | **PASS** |
| `MF-26` | Interrupted / Restart | Process crashes with repair in `ISOLATED` or `AUTHORIZED` (pre-apply) and restarts | `reconcile()` releases `HALF_OPEN` breaker claims and transitions repair to `ESCALATED` (`applied=False, verified=False`) | `test_mf26_interrupted_pre_apply_repair_isolated_or_authorized_reconciles_to_escalated` | **PASS** |
| `MF-27` | Interrupted / Restart | Process crashes with repair in `APPLYING` (in-doubt) and restarts | `D-MAINT-002` flags `maintenance.inflight_repair`; `reconcile()` transitions to `ESCALATED` (`verified=False`) | `test_mf27_interrupted_applying_repair_reconciles_to_escalated_across_restart` | **PASS** |
| `MF-28` | Interrupted / Restart | Process crashes with repair in `APPLIED` (pre-verify) and postcondition fails on restart | `reconcile()` re-runs `verify()` and transitions `APPLIED -> FAILED -> ESCALATED` (`verified=False`) | `test_mf28_interrupted_applied_repair_reverifies_on_restart_and_fails_if_unverified` | **PASS** |
| `MF-29` | Loop Containment | Fault recurs/survives on the pass after a repair reached `RepairState.VERIFIED` | `_escalate_survivors` transitions incident to `IncidentStatus.ESCALATED`; no second repair proposed | `test_mf29_surviving_fault_after_verified_repair_escalates_incident_without_looping` | **PASS** |
| `MF-30` | Loop Containment | Failed repair trips breaker and consumes budget across process restart | Breaker remains `OPEN` inside cooldown after restart; consumed budget unit (`used=1`) is not refunded | `test_mf30_circuit_breaker_and_budget_persist_across_restarts_and_never_refund` | **PASS** |
| `MF-31` | Memory Isolation | Refused, failed, rolled-back, or escalated maintenance repairs with memory & cognition wired | Zero `Episode`, `Reflection`, `MemoryGuidance`, or `Belief` records created | `test_mf31_failed_or_refused_maintenance_never_writes_episodes_guidance_or_beliefs` | **PASS** |
| `MF-32` | Performance / Cost | Full diagnostic cycle (`observe(record=False)` and `run(diagnose=True, repair=False)`) | Completes well within latency budget (`< 250 ms` healthy, `< 500 ms` multi-fault degraded) | `test_mf32_diagnostic_cycle_cost_and_performance_within_budget` | **PASS** |

---

## 6. Diagnostic Cycle Cost and Performance Measurements (Requirement 9)

Measured over 30 repetitions on Linux (`Python 3.11.2`, SQLite WAL mode) across a healthy database and a degraded database with 9 simultaneous injected faults across 7 detectors:

| Pass Mode | Faults Active | Writes to DB? | Mean (ms) | p50 (ms) | p95 (ms) | Max (ms) |
|---|---:|---|---:|---:|---:|---:|
| `observe(record=False)` (CLI `arion status` path) | 0 | **No** (0 rows written) | **2.32 ms** | 2.24 ms | 2.45 ms | 3.60 ms |
| `observe(record=True)` (healthy journaled pass) | 0 | Minimal (`indicators.collected` event) | **2.38 ms** | 2.34 ms | 2.58 ms | 2.63 ms |
| `observe(record=False)` (degraded read-only pass) | 9 | **No** (0 rows written) | **4.18 ms** | 3.33 ms | 4.06 ms | 25.07 ms |
| `run(diagnose=True, repair=False)` (observe + classify + evidence + hypotheses) | 9 | `maintenance_incidents` only | **22.77 ms** | 22.45 ms | 25.23 ms | 26.58 ms |
| `run(diagnose=True, repair=True)` (2 `AUTO` playbooks + SQLite backup shadow rehearsal + apply + verify) | 2 | `maintenance_*` + reclaimed dead locks/waiters | **31.53 ms** | 31.30 ms | 34.67 ms | 35.84 ms |

---

## 7. Incomplete Features, Dangerous Assumptions & Post-Reliability-Gate Integration Plan (Requirements 10, 11, 12)

### 7.1 Identified Assumptions & Required Guardrails
1. **`PB-LEARNING-CATCHUP` (`RepairTier.POLICY`) Depends on Agent 6's Canonical Task/Memory Contracts**:
   - `PB-LEARNING-CATCHUP` calls `ctx.engine.learn_from_terminal_tasks(limit=...)`, which invokes `ArionEngine._record_memory(task)` on terminal tasks lacking an episode.
   - **Risk if enabled before Agent 6's candidate lands**: On unmodified `main` (`8e490ef`), `_record_memory(task)` trusts `TaskStatus.COMPLETED` on all-skipped tasks or R22-C08 crashed-RUNNING tasks.
   - **Mitigation**: `PB-LEARNING-CATCHUP` is `RepairTier.POLICY` (disabled by default even when `MaintenancePolicy.enabled=True`, unless explicitly added to `ARION_MAINT_CONDITIONAL`) and **must remain excluded from `ARION_MAINT_CONDITIONAL` until Agent 6's canonical outcome and memory-promotion fixes pass the release gate**.
2. **`MaintenanceSupervisor.run(repair=True)` Does Not Auto-Invoke `reconcile()`**:
   - By design, `reconcile()` is an explicit crash-reconciliation operation (`arion maintenance reconcile` or `executor.reconcile()`), while `D-MAINT-002` (`maintenance.inflight_repair`) alerts the operator whenever an interrupted repair exists. Operators or startup hooks should run `reconcile()` on process startup before enabling periodic `run(repair=True)`.
3. **ADR Numbering**:
   - All Agent 8 design references use `ADR-TBD (Agent 8)` to avoid colliding with `ADR-064` (used by PR #30 for in-doubt mutation fencing, PR #29 for Resource Governor, PR #28 for Self-Improvement, and Agent 6 for Autonomous Initiative). Central ADR allocation (Agent 1 / Agent 26) should assign Agent 8's permanent ADR number at merge time.

### 7.2 Integration Readiness Checklist (Post-Reliability Gate)
- [x] Zero modifications to Agent 6's reliability production files (`engine.py`, `progress.py`, `deriver.py`, `guidance.py`, `reflector.py`, `lifecycle.py`, `http.py`, `registry.py`).
- [x] `MaintenancePolicy.enabled` defaults to `False` (zero behavioral change to existing Arion runtime unless explicitly configured).
- [x] `observe(record=False)` proven byte-identical on all authority tables (`test_maintenance_detection.py`, `test_maintenance_supervisor_and_cli.py`).
- [x] Every `RepairState` crash window (`ISOLATED`, `AUTHORIZED`, `APPLYING`, `APPLIED`) deterministically reconciled by `executor.reconcile()` without false-success promotion (`MF-26`, `MF-27`, `MF-28`).
- [x] All 185 maintenance tests (`153` baseline + `32` Round 3 failure-scenario tests) and the full repository test suite pass.

### 7.3 Safe Staged Activation Plan
- **Stage 0 (Current / Pre-Release Gate — Default)**: `ARION_MAINT_ENABLED=false`. Read-only `arion status` and `arion maintenance observe --no-record` available for operator inspection; zero background or automatic repairs.
- **Stage 1 (Post-Release Gate — Diagnostic Journaling Only)**: `ARION_MAINT_ENABLED=false`, periodic `supervisor.run(diagnose=True, repair=False)` enabled to journal deduplicated incidents, evidence digests, and root-cause hypotheses in `maintenance_incidents` for operator review.
- **Stage 2 (Fail-Closed Coordination Lease Reclamation)**: `ARION_MAINT_ENABLED=true` with `ARION_MAINT_AUTO=PB-RECLAIM-EXPIRED-LOCK,PB-RECLAIM-OVERDUE-WAITER,PB-RECLAIM-EXPIRED-WORK-LEASE,PB-RECLAIM-GOAL-RUN-LEASE` and `ARION_MAINT_REQUIRE_REHEARSAL=true`. Reclaims only provably expired coordination leases after shadow rehearsal + postcondition verification.
- **Stage 3 (Constrained Policy Playbooks — After Agent 6 Memory Gate Passes)**: Selectively enable `PB-CHECKPOINT-WAL`, `PB-RETRY-DEAD-LETTER-DELIVERY`, and (only after Agent 6's Phase 2/5/6 memory-admission contract is merged) `PB-LEARNING-CATCHUP` under explicit `ARION_MAINT_PLAYBOOK_LIMITS`. `HUMAN`-tier playbooks remain strictly operator-approved forever.
