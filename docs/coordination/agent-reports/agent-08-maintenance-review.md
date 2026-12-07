# Agent 8 — Maintenance Subsystem Independent Review (`arion/maintenance/**`)

## First Synchronized Return

- **Exact HEAD and branch inspected**:
  - Active branch (`arena/0078b87a-arion`): `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420` (branched from base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
  - Live `origin/main`: `77dad38ed05e4992a471f86c205a626e96ab81a0` (Merge PR #21 from `arena/82c68d7f-arion`)
  - Coordination work-orders branch (`origin/coordination/30-agent-work-orders-2026-12-05`): `621d3e6eb074811f612563b715a684a7233fbea5`
  - PR #30 (`origin/arena/851b650e-arion`): `3309d2cc4eb3da5e045891b411a125542179762c` (moved forward from `0b00b323a61fd9b60dd497566b11b2f56b1c4ca6`)
  - PR #31 (`origin/arena/37d122c8-arion`): `baa315b885c34e282ea4e8e450498d5459d59db6` (moved forward from `0ba6b8e5bb318c39b82f95594d0fa1b0fa39bf23`)
  - PR #29 (`origin/arena/9ec54f5d-arion`): `39ade732dfe3bc19b5dd3a538078ff7435a758a9`
  - PR #28 (`origin/arena/39a8d010-arion`): `0ffa517903e8a66198aaf5573c4c0c0cbcc36963`
- **Files / PRs / Issues actually read**:
  - Coordination work orders: `docs/coordination/30-agent-work-orders-2026-12-05.md` (`621d3e6`)
  - Full `arion/maintenance/` package on `cbd98b0`: `__init__.py`, `models.py`, `policy.py`, `store.py`, `indicators.py`, `detectors.py`, `classification.py`, `evidence.py`, `playbooks.py`, `hypotheses.py`, `rehearsal.py`, `executor.py`, `supervisor.py`, `reporting.py`
  - Shared hooks on `cbd98b0`, `77dad38`, `3309d2c` (PR #30), `baa315b` (PR #31), and `39ade73` (PR #29): `arion/state/store.py`, `arion/observability/events.py`, `arion/interfaces/cli.py`, `docs/architecture.md`
  - Maintenance test suites on `cbd98b0`: `tests/maintenance_support.py`, `tests/test_maintenance_{store,detection,executor,playbooks,supervisor_and_cli,benchmark}.py`, `tests/test_agent8_round3_maintenance_audit.py`
  - Open GitHub PRs #16, #25, #27, #28, #29, #30, #31 and Issues #22, #23, #24, #26
- **Whether the relevant code/test path exists at that SHA**:
  - Yes: `arion/maintenance/**` (14 modules) and 7 dedicated test modules (185 tests) exist on `arena/0078b87a-arion` at `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420` (and are absent from `origin/main` `77dad38`, PR #30 `3309d2c`, and PR #31 `baa315b`, as expected for an isolated subsystem).
- **First three concrete questions or probes pursued**:
  1. **Capability, authority, and self-modification boundary probe**: Enumerate all 31 playbooks in `arion/maintenance/playbooks.py` (`DEFAULT_PLAYBOOKS`) and trace all 8 guards in `arion/maintenance/executor.py` to determine everything `arion/maintenance/**` can read, schedule, repair, or mutate, and prove whether any maintenance action can alter Arion's code, configuration, policy, or permissions.
  2. **Crash-recovery, single-flight, and budget/breaker invariants probe**: Probe `RepairExecutor.reconcile()`, `MaintenanceSupervisor.run()`, Guard 4 single-flight (`inflight_repairs()`), and `SQLiteMaintenanceStore.consume_budgets()` across crash states (`ISOLATED`, `AUTHORIZED`, `APPLYING`, `APPLIED`) and window rollovers.
  3. **Shared-hook overlap and single-registration-point compatibility probe**: Run read-only `git merge-tree` across `cbd98b0` vs `origin/main` (`77dad38`), PR #30 (`3309d2c`), PR #31 (`baa315b`), and PR #29 (`39ade73`) on `arion/state/store.py`, `arion/observability/events.py`, `arion/interfaces/cli.py`, and `docs/architecture.md`, and design a single CLI registration entry point that eliminates multi-hunk conflicts in `arion/interfaces/cli.py`.
- **Permission or environment blockers**:
  - None for local code/test/git inspection (`Python 3.11.2`, `pytest 9.0.3`, `git`, `gh` CLI available). Per Operating Rules 1, 4, and 12, shared hooks (`arion/state/store.py`, `arion/observability/events.py`, `arion/interfaces/cli.py`) are not edited in this round and no PRs are merged.

---

## Identity

- **Agent number**: Agent 8 — Maintenance Subsystem Reviewer
- **Date / time**: 2026-12-05 (UTC)
- **Branch**: `arena/0078b87a-arion`
- **Inspected code HEAD SHA**: `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420`
- **Base SHA**: `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
- **Compared remote refs**:
  - `origin/main`: `77dad38ed05e4992a471f86c205a626e96ab81a0`
  - `origin/coordination/30-agent-work-orders-2026-12-05`: `621d3e6eb074811f612563b715a684a7233fbea5`
  - PR #30 (`origin/arena/851b650e-arion`): `3309d2cc4eb3da5e045891b411a125542179762c`
  - PR #31 (`origin/arena/37d122c8-arion`): `baa315b885c34e282ea4e8e450498d5459d59db6`
  - PR #29 (`origin/arena/9ec54f5d-arion`): `39ade732dfe3bc19b5dd3a538078ff7435a758a9`
  - PR #28 (`origin/arena/39a8d010-arion`): `0ffa517903e8a66198aaf5573c4c0c0cbcc36963`

---

## Mission and Scope

Validate the isolated self-maintenance and diagnostics package (`arion/maintenance/**`) on `arena/0078b87a-arion` without integrating it into the canonical reliability candidate:
1. Determine everything `arion/maintenance/**` can read, schedule, repair, or mutate across all 14 package modules and all 31 playbooks.
2. Inspect authorization, resource boundaries, concurrency, persistence, auditability, failure recovery, and stop/cancel behaviour.
3. Audit the shared hooks overlapping with Agent 6 (`arion/state/store.py`, `arion/observability/events.py`, `arion/interfaces/cli.py`, plus `docs/architecture.md`) without editing those shared hooks during the active reliability port.
4. Verify whether any maintenance action can alter Arion's own code, configuration, policy, or permissions, and confirm that proposed changes to those surfaces remain non-executable recommendations rather than unattended self-modification.
5. Provide a future integration design through one documented CLI registration point, a complete test matrix, and deferred integration steps.

---

## Files Inspected

### 1. Isolated Maintenance Package (`arion/maintenance/**` at `cbd98b0`)
- `arion/maintenance/models.py` (913 lines): `FaultClass`, `Temporal`, `BlastRadius`, `Severity`, `HealthLevel`, `SignalKind`, `RepairTier`, `Reversibility`, `IncidentStatus`, `RepairState`, `AuthorizationStatus`, `BreakerState`, `INCIDENT_TRANSITIONS`, `REPAIR_TRANSITIONS`, `AUTHORIZATION_TRANSITIONS`, `digest()`, `seconds_between()`.
- `arion/maintenance/policy.py` (442 lines): `IndicatorThresholds`, `MaintenancePolicy` (`enabled=False` default, `auto_playbooks=frozenset()`, `conditional_playbooks=frozenset()`), `PolicyDecision`, `load_maintenance_policy()`.
- `arion/maintenance/store.py` (1,353 lines): `SQLiteMaintenanceStore` (`maintenance_incidents`, `maintenance_repairs`, `maintenance_authorizations`, `maintenance_budgets`, `maintenance_breakers`), `record_observation()`, `resolve_absent()`, `create_repair()`, `transition_repair()`, `inflight_repairs()`, `create_authorization()`, `decide_authorization()`, `approved_authorization_for()`, `consume_budget()`, `consume_budgets()`, `breaker_claim()`, `release_breaker_claim()`, `record_breaker_outcome()`.
- `arion/maintenance/indicators.py` (977 lines): `ProbeContext`, `DEFAULT_PROBES` (13 read-only probes, 37 indicators), `collect_indicators()`.
- `arion/maintenance/detectors.py` (1,054 lines): `DEFAULT_DETECTORS` (38 deterministic detector functions), `SELF_REFERENCE_SIGNATURES`, `run_detectors()`.
- `arion/maintenance/classification.py` (265 lines): `classify_signal()` (`FaultClass`, `Temporal`, `BlastRadius`, recurrence escalation).
- `arion/maintenance/evidence.py` (324 lines): `EvidenceCollector.collect()`, secret redaction, step-payload stripping (`step_free=True`), `MAX_EVIDENCE_BYTES = 8192`.
- `arion/maintenance/playbooks.py` (1,149 lines): `Playbook`, `DEFAULT_PLAYBOOKS` (31 playbooks: 7 `AUTO`, 5 `POLICY`, 11 `HUMAN`, 8 `FORBIDDEN`), `validate_catalog()`.
- `arion/maintenance/hypotheses.py` (388 lines): `HypothesisGenerator.generate()` (model-free deterministic ranking and single-plan selection).
- `arion/maintenance/rehearsal.py` (205 lines): `RehearsalHarness.rehearse()` (SQLite online backup via `file:{db}?mode=ro` into disposable temporary directory).
- `arion/maintenance/executor.py` (809 lines): `RepairExecutor` (`propose`, `request_authorization`, `decide_authorization`, `execute` Guards 1–8, `_apply_and_verify`, `_after_failure`, `_rollback`, `rollback`, `reconcile`, `reset_breaker`).
- `arion/maintenance/supervisor.py` (487 lines): `MaintenanceSupervisor` (`observe`, `diagnose`, `run`).
- `arion/maintenance/reporting.py` (310 lines): `HealthReporter` (`report`, `history`).
- `arion/maintenance/__init__.py` (125 lines): package exports.

### 2. Shared Hooks Inspected Across Branches (`8e490ef`, `cbd98b0`, `77dad38`, `3309d2c`, `baa315b`, `39ade73`)
- `arion/state/store.py` (`SQLiteStorage.recent_audit_events` on `cbd98b0` vs `mutation_intents` + `PRAGMA synchronous=FULL` on `3309d2c`).
- `arion/observability/events.py` (`EVENT_KINDS` additions on `cbd98b0` vs `"goal.work_skipped"` on `3309d2c` vs `"step.recovered"`, `"initiative.*"`, `"identity.*"` on `baa315b`).
- `arion/interfaces/cli.py` (`build_parser`, `main`, `_dispatch_command`, `_maintenance_command` on `cbd98b0` vs `_initiative_command` and `_identity_command` on `baa315b`).
- `docs/architecture.md` (EOF section on `cbd98b0` vs `39ade73`).

---

## Method

1. **Static & Structural Audit**: Inspected all 14 modules in `arion/maintenance/` and enumerated all 31 `Playbook` definitions in `DEFAULT_PLAYBOOKS`, verifying each playbook's `tier`, `reversibility`, `has_apply`, `has_compensation`, and underlying storage/engine call targets.
2. **Read-Only `git merge-tree` Conflict Analysis**: Executed `git merge-tree 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7 cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420 <target>` against `origin/main` (`77dad38`), PR #30 (`3309d2c`), PR #31 (`baa315b`), and PR #29 (`39ade73`).
3. **Deterministic Reproductions & Execution Probes**:
   - Ran the full 185-test maintenance suite (`tests/test_agent8_round3_maintenance_audit.py` + `tests/test_maintenance_*.py`) and `tests/test_cli.py` (190 tests total) under `Python 3.11.2` / `pytest 9.0.3`.
   - Executed standalone Python probes against `SQLiteMaintenanceStore.consume_budgets()` (`store.py:1098-1114`), `RepairExecutor.execute()` Guard 4 (`executor.py:354-358`), `RepairExecutor.reconcile()` (`executor.py:653-738`), and `MaintenanceSupervisor.run()` (`supervisor.py:412-450`).
   - Benchmarked 30-iteration latency distributions (`mean`, `p50`, `p95`, `max`) across healthy read-only observation, journaled observation, degraded multi-fault diagnosis, and shadow-rehearsed repair execution.

---

## Findings

### What `arion/maintenance/**` Can Read, Schedule, Repair, or Mutate (Inventory)

| Capability Surface | Permitted Behaviour in `arion/maintenance/**` | Hard Prohibitions Enforced in Code |
|---|---|---|
| **Read** | 13 read-only probes (`indicators.py`) and bounded evidence collector (`evidence.py`, capped at `8,192` bytes, secrets redacted, step payloads stripped) read SQLite coordination/lifecycle tables (`mutation_locks`, `lock_waiters`, `scheduler_work`, `schedulers`, `approval_requests`, `mutation_recoveries`, `goals`, `tasks`, `episodes`, `reflections`, `beliefs`, `webhook_deliveries`, `audit_events`, `scheduler_events`) and SQLite pragmas. `RehearsalHarness` reads the live DB via `file:{db}?mode=ro` online backup. | Probes never write, claim, heartbeat, or reclaim (`test_observe_record_false_writes_zero_bytes_across_all_tables`). |
| **Schedule** | **Nothing scheduled autonomously.** `MaintenanceSupervisor` has no background thread, timer, daemon, or polling loop; it executes one synchronous pass only when called, bounded by `max_repairs_per_run` (default `3`, clamped `[1, 16]`). | Cannot enqueue `scheduler_work`, cannot spawn processes/threads, cannot create `Goal` or `Task` rows (`PB-FORBIDDEN-REEXECUTE-WORK`, `PB-FORBIDDEN-PROCESS-CONTROL`). |
| **Repair / Mutate (`AUTO` tier — 7 playbooks)** | When `policy.enabled=True` AND playbook is in `policy.auto_playbooks` (both empty/`False` by default): reclaims expired `mutation_locks` (`PB-RECLAIM-EXPIRED-LOCK`), dequeues timed-out/orphan `lock_waiters` (`PB-RECLAIM-OVERDUE-WAITER`), reclaims expired `scheduler_work` leases (`PB-RECLAIM-EXPIRED-WORK-LEASE`), abandons queued work on dead schedulers (`PB-ABANDON-DEAD-SCHEDULER-QUEUE`), clears expired goal run leases (`PB-RECLAIM-GOAL-RUN-LEASE`), reclaims stale webhook claims (`PB-RECLAIM-STALE-DELIVERY-CLAIM`), and expires overdue pending approvals (`PB-EXPIRE-STALE-APPROVALS`). | Every `AUTO` playbook is fail-closed: it only releases leases/waiters/approvals whose deadline `<= now` and never grants approvals, never clears `mutation_recoveries`, and never marks tasks/goals `COMPLETED`. |
| **Repair / Mutate (`POLICY` tier — 5 playbooks)** | When `policy.enabled=True` AND playbook is in `policy.conditional_playbooks` (default `frozenset()`): `PB-RETRY-DEAD-LETTER-DELIVERY`, `PB-CHECKPOINT-WAL`, `PB-LEARNING-CATCHUP`, `PB-RESTART-NOTIFICATION-WORKER`, `PB-PRUNE-SCHEDULER-EVENTS`. | Cannot execute under `auto_playbooks`; bounded by per-incident (`1`), per-signature, per-playbook, and global budgets + circuit breakers. |
| **Repair / Mutate (`HUMAN` tier — 11 playbooks: 2 executable, 9 guidance-only)** | Only 2 `HUMAN` playbooks have `apply` functions: `PB-ACKNOWLEDGE-RECOVERY` (`engine.acknowledge_recovery`) and `PB-PAUSE-GOAL` (`engine.goal_manager.pause`, compensatable via `resume`). Both require a live, non-expired `AuthorizationStatus.APPROVED` row in `maintenance_authorizations` bound to `(repair_id, playbook_id, params_fingerprint)`. The other 9 `HUMAN` playbooks have `apply=None` (guidance-only recommendations). | Policy allowlists (`auto_playbooks`, `conditional_playbooks`) reject `HUMAN` playbooks at construction (`MaintenancePolicyError`). Unapproved execution stops at Guard 7 (`awaiting_authorization=True, applied=False`). |
| **Code / Config / Policy / Permission Self-Modification** | **Impossible.** All 8 `FORBIDDEN` playbooks (`PB-FORBIDDEN-RELAX-AUTHORIZATION`, `PB-FORBIDDEN-DISABLE-SECURITY-CONTROL`, `PB-FORBIDDEN-SHELL-COMMAND`, `PB-FORBIDDEN-PRIVILEGE-ESCALATION`, `PB-FORBIDDEN-DELETE-AUDIT-HISTORY`, `PB-FORBIDDEN-PROCESS-CONTROL`, `PB-FORBIDDEN-RESTORE-LIVE-DATABASE`, `PB-FORBIDDEN-REEXECUTE-WORK`) and all 9 configuration/code/invariant `HUMAN` playbooks (`PB-RECONFIGURE-APPROVAL-TTL`, `PB-REGISTER-CAPABILITY`, `PB-RECONFIGURE-SCHEDULER`, `PB-RECONFIGURE-PROVIDER`, `PB-FIX-INVARIANT-VIOLATION`, etc.) have `apply=None`. `MaintenancePolicy` is a frozen in-memory object never persisted in SQLite. | Any proposed configuration, capability-registration, or invariant change remains a non-executable recommendation (`Diagnosis.recommended` + `Playbook.guidance`). |
| **Stop / Cancel Behaviour** | 1. Setting `MaintenancePolicy(enabled=False)` immediately blocks all repairs at Guard 3 (`RepairState.REFUSED`).<br>2. Operator denial (`decide_authorization(..., approve=False)`) transitions the authorization to `DENIED`; Guard 3 transitions the `PROPOSED` repair to `RepairState.REFUSED` and never re-requests it.<br>3. Operator rollback (`executor.rollback(repair_id, actor=..., reason=...)`) runs compensation for `COMPENSATABLE` repairs (`PB-PAUSE-GOAL` -> resumes goal) or escalates irreversible repairs. | Note: There is no standalone `cancel_repair(repair_id)` API for an `AUTO`/`POLICY` repair in `RepairState.PROPOSED` other than running `execute()` under a disabled policy (which transitions it to `REFUSED`). |

---

### Labelled Audit Findings

1. **`M-F1` — CONFIRMED (Fixed on `arena/0078b87a-arion` at `cbd98b0`)**: Pre-apply crash window in `RepairState.ISOLATED` / `RepairState.AUTHORIZED`.
   - In `arion/maintenance/executor.py:459-480`, `execute()` commits `PROPOSED -> ISOLATED -> AUTHORIZED` after claiming `HALF_OPEN` circuit-breaker slots (Guard 5, lines 360–375) and charging budgets (Guard 6, lines 377–395), before `_apply_and_verify()` transitions `AUTHORIZED -> APPLYING` (line 492). Because `SQLiteMaintenanceStore.inflight_repairs()` (`store.py:730-737`) only queries `WHERE state IN ('applying', 'applied')`, a crash in `ISOLATED` or `AUTHORIZED` previously left the repair stranded in a non-terminal state and leaked any `HALF_OPEN` breaker claim.
   - **Resolution on `cbd98b0`**: `RepairExecutor.reconcile()` (`executor.py:663-681`) now sweeps `RepairState.ISOLATED` and `RepairState.AUTHORIZED`, releases `HALF_OPEN` breaker claims across all three scopes, and transitions the interrupted pre-apply repair to `RepairState.ESCALATED` (`applied=False, verified=False`).

2. **`M-F2` — CONFIRMED (Open inside `arion/maintenance/supervisor.py`)**: `MaintenanceSupervisor.run(repair=True)` does not auto-reconcile interrupted repairs before selecting live repairs.
   - In `arion/maintenance/supervisor.py:412-450`, `live = [r for r in repairs if r.state not in REPAIR_TERMINAL_STATES]` selects an interrupted non-terminal repair (`APPLYING`, `APPLIED`, `ISOLATED`, `AUTHORIZED`) and passes it to `self._executor.execute(record.repair_id)`, which refuses with `terminal=False` (`"repair is applying; only a PROPOSED repair may be executed"`) and still decrements the per-run `budget` (`budget -= 1`, line 450) unless `executor.reconcile()` was explicitly called first.

3. **`M-F3` — CONFIRMED (Open inside `arion/maintenance/executor.py`)**: Guard 4 single-flight check ignores unreconciled `RepairState.APPLIED` repairs.
   - In `arion/maintenance/executor.py:354-358`, Guard 4 filters `self._store.inflight_repairs()` down to `r.state is RepairState.APPLYING`. If repair `r1` crashed in `RepairState.APPLIED` (after `apply()` mutated live state, before `verify()` ran) and `reconcile()` has not yet been called, Guard 4 allows a second repair `r2` on a different incident to execute concurrently (`state='verified', applied=True`) while `r1` remains unreconciled in `APPLIED`.

4. **`M-F4` — CONFIRMED (Cross-subsystem dependency on Agent 6)**: `PB-LEARNING-CATCHUP` (`RepairTier.POLICY`) delegates to `ArionEngine.learn_from_terminal_tasks()`.
   - In `arion/maintenance/playbooks.py:628-632`, `PB-LEARNING-CATCHUP` invokes `ctx.engine.learn_from_terminal_tasks(limit=ctx.policy.learning_catchup_limit)`. On pre-Agent-6 `main` (`77dad38`), `learn_from_terminal_tasks()` promotes episodes/reflections from any `TaskStatus.COMPLETED` task without an episode — which would amplify legacy false-completed tasks (`F01`/`F03`/`R22-C08`) if an operator enabled `PB-LEARNING-CATCHUP` before Agent 6's canonical outcome (`arion/state/outcomes.py`) and memory-promotion (`arion/memory/promotion.py` + `R21-C11`) contracts land.

5. **`M-F5` — CONFIRMED (Open inside `arion/maintenance/store.py`)**: `SQLiteMaintenanceStore.consume_budgets()` sliding-window reset and rollover off-by-one (`store.py:1098-1114`).
   - Unlike single-scope `consume_budget()` (`store.py:1022-1035`), multi-scope `consume_budgets()` (`store.py:1098-1114`):
     1. Uses `ON CONFLICT(scope) DO UPDATE SET window_start=excluded.window_start` with `excluded.window_start = now` on every within-window charge (`used < limit`), sliding `window_start` forward on each attempt instead of keeping the window anchored at `window_start`.
     2. Appends `(scope, 0)` instead of `(scope, 1)` when `seconds_between(window_start, now) >= float(window_seconds)`, recording `used=0` on the first attempt of a new window and effectively granting `limit + 1` attempts after window rollover.

6. **`M-F6` — CONFIRMED & DESIGN PROPOSAL (Shared-hook overlap with Agent 6 / PR #30 / PR #31)**:
   - On `cbd98b0`, `arena/0078b87a-arion` touches four shared files outside `arion/maintenance/**`: `arion/state/store.py` (+28 lines), `arion/observability/events.py` (+32 lines), `arion/interfaces/cli.py` (+266 lines), and `docs/architecture.md` (+28 lines).
   - `git merge-tree` confirms `0` conflicts against `origin/main` (`77dad38`) and `0` conflicts against PR #30 (`3309d2c`), but `4` conflict hunks in `arion/interfaces/cli.py` and `1` conflict hunk in `arion/observability/events.py` against PR #31 (`baa315b`), plus `1` conflict hunk in `docs/architecture.md` against PR #29 (`39ade73`).
   - All `arion/maintenance/**` docs currently reference `ADR-TBD (Agent 8)` and require central ADR number allocation from Agent 1 to avoid the `ADR-064` / `ADR-065` collision across PRs #28, #29, #30, and #31.

---

## Evidence

### 1. Test Suite Execution (`cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420`, Local Linux Python 3.11.2)
```text
$ .venv/bin/python -m pytest -v tests/test_agent8_round3_maintenance_audit.py tests/test_maintenance_*.py
185 passed in 7.52s (exit_code: 0)

$ .venv/bin/python -m pytest -q tests/test_agent8_round3_maintenance_audit.py tests/test_maintenance_*.py tests/test_cli.py
190 passed in 7.91s (exit_code: 0)
```

### 2. Minimal Reproducer for `M-F5` (`SQLiteMaintenanceStore.consume_budgets`) and `M-F3` (Guard 4 Single-Flight on `APPLIED`)
Executed against `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420`:
```text
M-F5 budget probe: {'ok1': True, 'used1': 1, 'ok2': True, 'used2': 2, 'ok3_blocked': False, 'ok_after_exp': False, 'used_after_exp': 2}
out2 with lock_id: {'state': 'verified', 'applied': True, 'verified': True, 'r1_still_inflight': ['repair_a73b4e95e0b1']}
```
- **Observed vs Expected (`M-F5`)**: Charging `scopeA` (`limit=2, window_seconds=60`) at `t=0` and `t=10s` overwrote `window_start` to `t=10s`, so at `t=61s` (`61s` after the first charge, `51s` after the second) `seconds_between(window_start, now)` was `51.0 < 60.0` and `ok_after_exp` was `False` instead of rolling over the window at `t=60s`; once `t >= 70s`, `consume_budgets` resets `used` to `0` instead of `1`.
- **Observed vs Expected (`M-F3`)**: With `r1` in `RepairState.APPLIED` (present in `store.inflight_repairs()`), executing `r2` bypassed Guard 4 (`executor.py:354-358`) and completed (`state='verified', applied=True`) instead of refusing with `terminal=False` until `r1` is reconciled.

### 3. Read-Only `git merge-tree` Shared-Hook Evidence
```text
Base: 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7 | Ours: cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420
- vs origin/main (77dad38): 0 files changed in both, 0 conflict hunks.
- vs PR #30 (3309d2c): 2 files changed in both (arion/observability/events.py, arion/state/store.py), 0 conflict hunks (clean 3-way auto-merge).
- vs PR #31 (baa315b): 2 files changed in both (arion/interfaces/cli.py [4 conflict hunks], arion/observability/events.py [1 conflict hunk]).
- vs PR #29 (39ade73): 1 file changed in both (docs/architecture.md [1 conflict hunk at EOF]).
```

### 4. Complete 32-Scenario Maintenance Failure Test Matrix (`tests/test_agent8_round3_maintenance_audit.py`)

| ID | Category | Scenario Verified | Test Name | Result |
|---|---|---|---|---|
| `MF-01`..`MF-07` | Authority & Catalog | Diagnostic pass never auto-repairs; disabled policy fails closed; `FORBIDDEN` & `HUMAN` playbooks rejected in allowlists; self-referential signatures refused; tampered `params_fingerprint` or `tier` refused at Guard 1 | `test_mf01_*` .. `test_mf07_*` | `7/7 PASS` |
| `MF-08`..`MF-12` | Human Approval & Isolation | Unapproved `HUMAN` repair stops at Guard 7 (`awaiting_authorization=True`); denied repair never re-requested; expired TTL fails closed (`EXPIRED`); approval bound to exact `(repair_id, params_fingerprint)`; `maintenance_authorizations` never grants capability `ApprovalRequest` | `test_mf08_*` .. `test_mf12_*` | `5/5 PASS` |
| `MF-13`..`MF-18` | False Alarms & Missing Evidence | Cleared fault refused by `dry_run`; `INFORMATIONAL` signals never open incidents; `ATTENTION` signals never trigger `AUTO` repairs; probe failure skips `resolve_absent`; detector exception isolated as `maintenance.detector_failed`; deleted subject row refused cleanly | `test_mf13_*` .. `test_mf18_*` | `6/6 PASS` |
| `MF-19`..`MF-24` | Rehearsal, Verify & Rollback | Failed SQLite backup rehearsal refuses repair and leaves live DB untouched; `apply` exception -> `FAILED -> ESCALATED`; postcondition `verify=False` or exception -> `FAILED -> ROLLED_BACK/ESCALATED` (never `VERIFIED`); `PB-PAUSE-GOAL` compensates on failed verify; failed compensation escalates with error provenance | `test_mf19_*` .. `test_mf24_*` | `6/6 PASS` |
| `MF-25`..`MF-30` | Concurrency, Crash & Loop Containment | Single-flight blocks concurrent `APPLYING` repair; interrupted `ISOLATED`/`AUTHORIZED`, `APPLYING`, and `APPLIED` repairs reconcile safely across restart; surviving fault after `VERIFIED` repair escalates incident without looping; breaker cooldown and consumed budget persist across restart | `test_mf25_*` .. `test_mf30_*` | `6/6 PASS` |
| `MF-31`..`MF-32` | Memory Isolation & Cost | Failed/refused/escalated repairs create zero `Episode`, `Reflection`, `MemoryGuidance`, or `Belief` records; diagnostic cycle latency within budget (`p50 = 2.24 ms` read-only, `p50 = 22.45 ms` 9-fault diagnosis) | `test_mf31_*`, `test_mf32_*` | `2/2 PASS` |

---

## Risk

- **`M-F4` (`PB-LEARNING-CATCHUP` before Agent 6 reliability gate)**: **High severity if enabled early**, **Low reachability by default** (`MaintenancePolicy.enabled=False` and `conditional_playbooks=frozenset()`). Preconditions: operator explicitly sets `ARION_MAINT_ENABLED=true` and `ARION_MAINT_CONDITIONAL=PB-LEARNING-CATCHUP` on a database containing unverified legacy `COMPLETED` tasks before Agent 6's memory-promotion gate lands.
- **`M-F3` (Guard 4 single-flight ignores `APPLIED`) & `M-F2` (`supervisor.run` without prior `reconcile`)**: **Medium severity**, **Low reachability** (requires an unclean process crash inside the narrow window between `apply()` returning and `verify()` completing, followed by a new `execute()` call before `reconcile()` runs).
- **`M-F5` (`consume_budgets` window anchor & rollover count)**: **Low-to-Medium severity** (within-window charges extend `window_start`, which is more conservative/restrictive during bursts, while post-expiry rollover starts at `used=0` instead of `used=1`, allowing one extra attempt per window rollover).
- **`M-F6` (Shared-hook merge friction)**: **Medium integration risk** if `arena/0078b87a-arion`'s inline edits to `arion/interfaces/cli.py`, `arion/observability/events.py`, `arion/state/store.py`, and `docs/architecture.md` were merged concurrently with Agent 6's reliability candidate.

---

## Recommended Action

1. **Keep `arion/maintenance/**` deferred from the canonical reliability candidate** (per Agent 1's and Agent 8's work orders). Do not touch `arion/state/store.py`, `arion/observability/events.py`, or `arion/interfaces/cli.py` on the reliability candidate branch while Agent 6 completes the reliability port and Agent 28 judges it.
2. **Before post-reliability integration of `arion/maintenance/**`, apply three small self-contained fixes inside `arion/maintenance/`**:
   - In `arion/maintenance/store.py` (`consume_budgets`, lines 1098–1114): change expired-window rollover from `charged.append((scope, 0))` to `charged.append((scope, 1, now))` and preserve the existing `window_start` when `used < limit` (`charged.append((scope, used + 1, window_start))`).
   - In `arion/maintenance/executor.py` (Guard 4, lines 354–358): check `[r for r in self._store.inflight_repairs() if r.repair_id != repair_id]` (blocking both `APPLYING` and unreconciled `APPLIED` repairs).
   - In `arion/maintenance/supervisor.py` (`run()`, line 354): invoke `self._executor.reconcile(now=now)` at the start of `run(repair=True)` before proposing or executing new repairs.
3. **Move CLI parser and handler logic out of `arion/interfaces/cli.py` into `arion/maintenance/cli.py`** exposing a single registration entry point (`register_maintenance_cli` + `run_maintenance_cli`) for post-gate integration.

---

## Integration

### 1. Files Agent 6 Must Touch for the Canonical Reliability Candidate
- **None.** Agent 6 must **not** import or wire `arion/maintenance/**` into the canonical reliability candidate.

### 2. Hook Compatibility Proposal (Single Documented CLI Registration Point)
To eliminate the 266-line inline diff in `arion/interfaces/cli.py` and the optional helper in `arion/state/store.py` when `arion/maintenance/**` is integrated in a post-reliability round:
1. **`arion/state/store.py` (Zero-Edit Compatible Now)**:
   - `arion/maintenance/indicators.py:169` and `arion/maintenance/evidence.py:170` already guard `getattr(storage, "recent_audit_events", None)` and fall back to `storage.list_events()[-limit:]`. Therefore `arion/maintenance/**` functions without any edit to `arion/state/store.py`. (`SQLiteStorage.recent_audit_events` can be added later as an optional performance optimization.)
2. **`arion/observability/events.py` (Additive Tuple Extension Post-Gate)**:
   - Register the 27 observational `"maintenance.*"` event strings in `EVENT_KINDS` in a single contiguous block after Agent 6's `"goal.work_skipped"` and `"step.recovered"` kinds are finalized. None of the `"maintenance.*"` kinds are added to `WEBHOOK_ELIGIBLE_EVENT_KINDS` or denial-provenance sets.
3. **`arion/interfaces/cli.py` (Single CLI Registration Point in `arion/maintenance/cli.py`)**:
   - Encapsulate the entire `maintenance` subparser tree and command dispatcher inside `arion/maintenance/cli.py`:
     ```python
     # arion/maintenance/cli.py
     def register_maintenance_cli(
         subparsers: argparse._SubParsersAction,
         *,
         common_parents: Sequence[argparse.ArgumentParser],
     ) -> None: ...

     def run_maintenance_cli(args: argparse.Namespace, engine: ArionEngine) -> int: ...
     ```
   - Then `arion/interfaces/cli.py` needs only **one registration call in `build_parser()`** and **one dispatch branch in `_dispatch_command()`** (4 lines total instead of 266 lines, and reusing `args.db` from `common` instead of adding `db_maintenance` in `main()`):
     ```python
     # In build_parser():
     from arion.maintenance.cli import register_maintenance_cli
     register_maintenance_cli(sub, common_parents=(common, common_memory))

     # In _dispatch_command():
     elif args.command == "maintenance":
         from arion.maintenance.cli import run_maintenance_cli
         return run_maintenance_cli(args, engine)
     ```

### 3. Deferred Post-Reliability Integration Steps
1. **Wait for Release Gate Closure**: Agent 6 lands the canonical reliability candidate (rebased PR #30 + Agent 3 outcome/promotion contract + R22-C08/R21-C07/R21-C11/R21-C12 fixes), GitHub Actions passes on the exact candidate SHA, and Agent 28 issues `PASS`.
2. **Central ADR Allocation**: Obtain a permanent ADR number from Agent 1 (replacing `ADR-TBD (Agent 8)`) so it does not collide with `ADR-064` or `ADR-065`.
3. **Isolate & Patch `arion/maintenance/**`**: Apply the `M-F2`, `M-F3`, and `M-F5` fixes inside `arion/maintenance/{store,executor,supervisor}.py` and extract `arion/maintenance/cli.py`.
4. **Stage 0 Integration PR**: Open a post-gate PR containing `arion/maintenance/**`, `tests/test_maintenance_*.py`, `tests/test_agent8_round3_maintenance_audit.py`, the 4-line `register_maintenance_cli` hook in `arion/interfaces/cli.py`, and the `"maintenance.*"` `EVENT_KINDS` entries in `arion/observability/events.py`, with `MaintenancePolicy.enabled=False` by default.

---

## Limitations

- All 190 test executions (`185` maintenance tests + `5` CLI tests) and latency benchmarks were executed locally in the Linux Python 3.11.2 sandbox, not in GitHub Actions (`Local pytest is not CI`).
- In accordance with Agent 8's write-ownership rules, `arion/state/store.py`, `arion/observability/events.py`, `arion/interfaces/cli.py`, and `arion/maintenance/{store,executor,supervisor}.py` were not modified in this review commit so that `cbd98b0` remains a fixed, auditable code snapshot while the reliability port is active.
- `PB-LEARNING-CATCHUP` was not tested against Agent 6's final merged reliability candidate because Agent 6's canonical branch is still undergoing Round 3 integration; it was verified against the local engine contract and flagged for post-gate re-verification.

---

## Verdict

**DEFER** integration of `arion/maintenance/**` until after the canonical reliability candidate passes Agent 28's release gate, and **RETAIN** the isolated `arion/maintenance/**` package and its 185-test suite on `arena/0078b87a-arion` for post-gate integration via the single `register_maintenance_cli` registration point once `M-F2`, `M-F3`, `M-F5`, and central ADR numbering are applied.

---

## Issue #45 Follow-Up: Post-Reliability Backlog (`M-F2` / `M-F3` / `M-F5`) & `PB-LEARNING-CATCHUP` Gate Confirmation (Dated 2026-12-05)

*Added per [Issue #45 — Next-round canonical reliability assignments](https://github.com/yashmitvats1-hash/Arion/issues/45) (preserving all earlier sections intact per Rule 11).*

### 1. Refreshed Repository Snapshot & Candidate Isolation Confirmation
- **`origin/main`**: `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **PR #30 (`origin/arena/851b650e-arion`)**: `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` (Agent 1 canonical integration plan published; `arion/` tree `906776843295cac07afa3b498dbe8af851086911` verified byte-identical to `3309d2cc4eb3da5e045891b411a125542179762c`)
- **PR #31 (`origin/arena/37d122c8-arion`)**: `4346f1fa5223dbbed5c26e135fb01a17b38148c4`
- **Inspected `arion/maintenance/**` Source SHA**: `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420` (zero production edits made after `cbd98b0`)
- **Candidate Exclusion Confirmed**: `arion/maintenance/**` is **completely excluded** from the canonical reliability candidate (`candidate/reliability-2026-12-05`). Zero production files were modified in this round.

### 2. Explicit Confirmation: `PB-LEARNING-CATCHUP` Remains Disabled Until Memory-Promotion Is Accepted
- **Source location (`cbd98b0`)**: `arion/maintenance/playbooks.py:613-664` (`PB-LEARNING-CATCHUP`, `tier=RepairTier.POLICY`, `addresses=('memory.learning_backlog',)`).
- **Default state verified in code (`arion/maintenance/policy.py:160-175`)**:
  1. `MaintenancePolicy.enabled` defaults to `False` (all repairs refused fail-closed at Guard 3).
  2. `MaintenancePolicy.conditional_playbooks` defaults to `frozenset()` (even if `enabled=True` is set by an operator, `RepairTier.POLICY` playbooks including `PB-LEARNING-CATCHUP` remain disabled unless `PB-LEARNING-CATCHUP` is explicitly listed in `ARION_MAINT_CONDITIONAL`).
  3. Placing `PB-LEARNING-CATCHUP` in `ARION_MAINT_AUTO` raises `MaintenancePolicyError` (`test_load_maintenance_policy_parses_env_and_fails_closed`).
- **Hard Gating Rule (`M-F4`)**:
  - `PB-LEARNING-CATCHUP` calls `ctx.engine.learn_from_terminal_tasks(limit=ctx.policy.learning_catchup_limit)`.
  - It **must remain disabled and excluded from `conditional_playbooks`** until:
    1. Agent 3's normative outcome & memory-promotion contract (`ADR-070` / `ADR-071`: `arion/state/outcomes.py`, `arion/memory/promotion.py`) is implemented by Agent 6 on the canonical reliability candidate;
    2. `R21-C11` (poisoned legacy episodes/beliefs quarantine at write/read/strategy boundaries) and `R21-C12` (cross-batch/restart correction) pass ordinary regression gates and Agent 24's `P24-01..P24-14` validation suite; and
    3. Agent 28 issues a `PASS` release verdict on the exact candidate SHA.

### 3. Post-Reliability Remediation Backlog (`M-F2`, `M-F3`, `M-F5`, `M-F6`, `ADR-073`)

Proposed patch hunks are recorded in [`docs/coordination/agent-evidence/agent-08/post_reliability_backlog_patches.diff`](../agent-evidence/agent-08/post_reliability_backlog_patches.diff) (proposal only; not applied during the reliability freeze).

| Backlog ID | Finding | Exact Location (`cbd98b0`) | Defect / Hazard Summary | Exact Post-Gate Remediation | Acceptance Verification |
|---|---|---|---|---|---|
| **`MB-01`** | `M-F2` | `arion/maintenance/supervisor.py:354-366, 412-450` | `MaintenanceSupervisor.run(repair=True)` selects non-terminal interrupted repairs (`APPLYING`, `APPLIED`, `ISOLATED`, `AUTHORIZED`) into `live` and invokes `executor.execute(record.repair_id)`, which refuses (`terminal=False`) and decrements the per-run `budget` instead of reconciling the interrupted repair first. | Invoke `outcomes.extend(self._executor.reconcile(now=current))` at the start of `MaintenanceSupervisor.run(repair=True)` before scanning `open_incidents()`. | Add test asserting that `supervisor.run(repair=True)` after a simulated `APPLYING` crash reconciles the stranded repair to `ESCALATED` (`applied=False, verified=False`) in the same pass without wasting the run budget. |
| **`MB-02`** | `M-F3` | `arion/maintenance/executor.py:354-358` | Guard 4 single-flight filters `self._store.inflight_repairs()` with `r.state is RepairState.APPLYING`, allowing a second repair `r2` to execute (`state='verified', applied=True`) while an earlier repair `r1` is stranded in `RepairState.APPLIED` (post-apply, pre-verify crash) before `reconcile()` runs. | Remove `and r.state is RepairState.APPLYING` from Guard 4 so any repair returned by `self._store.inflight_repairs()` (`APPLYING` or `APPLIED`) blocks concurrent repair execution with `terminal=False`. | Re-run `probe_maintenance_review.py` (`M_F3_single_flight_applied_bypass`) and assert `out_b.state is RepairState.PROPOSED`, `out_b.applied is False`, `"is in flight" in out_b.reason`. |
| **`MB-03`** | `M-F5` | `arion/maintenance/store.py:1091-1116` | `SQLiteMaintenanceStore.consume_budgets()` (a) overwrites `window_start = now` on every within-window charge (`used < limit`), sliding the budget window forward on each attempt, and (b) appends `(scope, 0)` instead of `(scope, 1)` when `seconds_between(window_start, now) >= float(window_seconds)`, granting `limit + 1` attempts on window rollover. | Store `(scope, win_start, used)` tuples in `charged`: on expired window (`seconds_between(window_start, now) >= float(window_seconds)`), record `(scope, now, 1)`; on within-window charge (`used < limit`), record `(scope, window_start, used + 1)`. | Re-run `probe_maintenance_review.py` (`M_F5_consume_budgets_window_and_rollover`) and assert `t10_window_start == t0_window_start`, `granted_at_t61s is True`, and `used_after_rollover == 1`. |
| **`MB-04`** | `M-F4` | `arion/maintenance/playbooks.py:613-664` | `PB-LEARNING-CATCHUP` (`RepairTier.POLICY`) delegates to `ctx.engine.learn_from_terminal_tasks(limit=...)` and depends on canonical task-outcome and memory-promotion enforcement. | Keep disabled until Agent 6's `ADR-070`/`ADR-071` changes pass Agent 28's release gate; post-gate, add a precondition check in `_learning_dry_run` / `_learning_apply` verifying that `arion.memory.promotion` is present and active. | Verify `PB-LEARNING-CATCHUP` refuses to promote unverified/skipped/in-doubt tasks (`R21-C11`, `R22-C08`) when run against post-gate `ArionEngine`. |
| **`MB-05`** | `M-F6` | `arion/interfaces/cli.py`, `arion/state/store.py`, `arion/observability/events.py`, `docs/architecture.md`, `docs/agent-8-self-maintenance-and-diagnostics.md` | Shared-hook overlap (`4` conflict hunks in `cli.py` and `1` in `events.py` vs PR #31; `1` in `docs/architecture.md` vs PR #29) and `ADR-TBD (Agent 8)` placeholder. | Extract CLI parser/dispatch into `arion/maintenance/cli.py` (`register_maintenance_cli` / `run_maintenance_cli`, leaving a 4-line registration hook in `arion/interfaces/cli.py`), omit `arion/state/store.py` diff (fallback already exists in `indicators.py:169` & `evidence.py:170`), and assign **`ADR-073`** (first free ADR number in Agent 1's Appendix C register on `97d94d2`). | `git merge-tree` against the post-gate `main` shows zero conflict hunks; all 190 maintenance + CLI tests pass. |

### 4. Direct GitHub Publication & Issue #32 Permission Boundary Record
- **Report PR (Open, targeting `coordination/30-agent-work-orders-2026-12-05`)**: [PR #43](https://github.com/yashmitvats1-hash/Arion/pull/43)
- **Issue #32 Comment Permission Error Recorded**: Attempting `gh issue comment 32` / `POST /repos/yashmitvats1-hash/Arion/issues/32/comments` with the sandbox GitHub App installation token returns:
  ```json
  {"message":"Resource not accessible by integration","documentation_url":"https://docs.github.com/rest/issues/comments#create-an-issue-comment","status":"403"}
  ```
  Per Issue #45 Rule 6 (*"If the token cannot comment on #32, publish the complete response in your own PR conversation and commit the registry entry/evidence; record the exact 403/permission error"*), the complete Issue #32 registry entry is committed at [`docs/coordination/agent-evidence/agent-08/issue32_registry_entry.md`](../agent-evidence/agent-08/issue32_registry_entry.md) and published in the PR #43 description/conversation.

## Issue #61 (Round 4): Same-SHA Validation of the Canonical Reliability Candidate & Deferred-Lane Confirmation (Dated 2026-12-05)

*Added per [Issue #61 — Round 4: Canonical reliability candidate and same-SHA validation](https://github.com/yashmitvats1-hash/Arion/issues/61). All earlier sections are preserved intact (Rule 11). **Zero production edits** were made in this round: `arion/maintenance/**` remains a deferred lane and is excluded from the canonical candidate by construction, not by a patch in this round.*

### 1. Exact SHAs validated in this round (no other snapshot was treated as the candidate)

| Ref | SHA | `arion/` package set | `arion/maintenance/**` files |
|---|---|---|---|
| Agent 8 branch `arena/0078b87a-arion` (PR #43) | `77e3a63b1bbfc09ae35fb34cb5831a7b84850cb4` | 15 packages (incl. `maintenance`, `identity`, `initiative`, `resource`, `collaboration`) | 15 |
| Agent 8 inspected maintenance source | `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420` | same as above | 15 |
| **Round 4 canonical base (Appendix E Step 1)** | **`d03f4b02d8dc68efe589f5f86d23d4f84091a235`** (tree `22121b00ed3ad173716c789ac7ab2dfbba47abb5`) | `capabilities`, `cognition`, `intelligence`, `interfaces`, `memory`, `notifications`, `observability`, `orchestration`, `runtime`, `state` | **0** |
| **Round 4 canonical candidate** | **`c850715082d3618c7617669718ac785f4dec2401`** (tree `4551aad4e73cf8b0d2bde22666c7010e74f8989c`) | same 10 core packages | **0** |
| PR #62 head (docs-only delta on candidate lineage) | `8959ba233e3599e70ecf3f85a27967a2dc8a36ce` | same 10 core packages | **0** |
| Candidate docs-updated lineage tip | `e0905fdc2b150a281cc38bd8b23dd1671e330061` | same | **0** |
| Agent 6 earlier Issue #45 candidate (PR #54) | `95bc87f5306503b8d23c8308b84f242378b72202` | collected only for lineage comparison | — |

Verification commands and their captured output are committed as [`docs/coordination/agent-evidence/agent-08/round4_same_sha_validation.txt`](../agent-evidence/agent-08/round4_same_sha_validation.txt) (environment: Python `3.11.2`, `git 2.39.5`, POSIX shell; every section's exit code was `0`).

### 2. Deferred lane: `arion/maintenance/**` is absent from the candidate on the tested SHA (confirmed, not merely asserted)

- `git ls-tree -r --name-only d03f4b0 -- arion/maintenance/` → **0 files**; `git ls-tree -r --name-only c850715 -- arion/maintenance/` → **0 files**.
- `git ls-tree -d --name-only d03f4b0 arion/` and `… c850715 arion/` both list exactly ten packages: `capabilities cognition intelligence interfaces memory notifications observability orchestration runtime state`.
- Same-day cross-check: `arion/identity/`, `arion/initiative/`, `arion/resource/`, `arion/collaboration/` → **0 files** on both candidate SHAs. The non-core subsystem exclusion required by Issue #61 holds on the exact SHA Agent 24/Agent 28 will gate.
- **Agent 8 makes no request to add `arion/maintenance/**` to this candidate.** The lane stays deferred; the subsystem remains reviewable only on PR #43.

### 3. Same-SHA compatibility: git-level merge of Agent 8 into the candidate is clean, but whole-file hook application is *not* safe

- `git merge-tree 8e490ef cbd98b0 c850715` → **exit 0, 0 conflict markers**. Three files "changed in both" (`arion/interfaces/cli.py`, `arion/observability/events.py`, `arion/state/store.py`), all resolved by git without textual conflict.
- However, "clean merge" ≠ "safe to apply". Diffing the candidate forward to Agent 8's tree shows Agent 8's shared-hook files are **behind** the candidate, so taking them wholesale would *regress* Round 3 behaviour:
  - `arion/observability/events.py`: `+27` maintenance kinds but **`-2`** kinds — `goal.work_skipped` and `belief.retired` (both Round 3 additions now required by the candidate) would be **removed**.
  - `arion/interfaces/cli.py`: `_STEP_MARKS` (the candidate's *total* status-mark map that renders `skipped`/`denied`/`not_run`/`unverifiable`/`in_doubt` without crashing) is **absent** from `cbd98b0`; taking Agent 8's file would reintroduce the `KeyError`-class rendering hazard the candidate closed.
  - `arion/state/store.py`: candidate has `5487` lines vs Agent 8 `5325` — Agent 8 is **162 lines behind** and has no durable-outcome/promotion-era surface.
- **Consequence for the post-gate plan (`MB-05`)**: only a **minimal additive patch** (the `+27` event kinds) is ever eligible, applied on top of the gated candidate; Agent 8's `events.py`, `cli.py`, and `store.py` must never be taken as whole-file replacements. `MB-05` already mandates extracting the CLI into `arion/maintenance/cli.py` and **omitting** the `arion/state/store.py` diff; this round adds the `events.py` whole-file hazard and the `_STEP_MARKS` regression as explicit constraints.

### 4. `PB-LEARNING-CATCHUP` (catch-up learning) remains disabled on the canonical candidate — confirmed at both ends

Two independent gates were verified on the tested SHAs:

1. **On Agent 8's source (`cbd98b0`)**, the playbook cannot be authorized:
   - `arion/maintenance/policy.py:154` → `enabled: bool = False` (default off; `PolicyDecision(False, tier, "maintenance policy is disabled")` at `policy.py:255-256`).
   - `arion/maintenance/policy.py:156` → `conditional_playbooks: frozenset[str] = field(default_factory=frozenset)`; `PB-LEARNING-CATCHUP` is `RepairTier.POLICY` (`playbooks.py:909-912`), so it returns `"playbook is not listed in policy.conditional_playbooks"` unless an operator explicitly lists it. Listing it in `auto_playbooks` raises `MaintenancePolicyError` (pinned by `test_load_maintenance_policy_parses_env_and_fails_closed`).
2. **On the canonical candidate (`c850715`)**, the subsystem that owns the playbook does not exist (0 files), and `ArionEngine.learn_from_terminal_tasks` has exactly **one** caller in the whole tree — `scripts/demo_adr013_learning_loop.py:334`. There is **no autonomous invocation** from `arion/orchestration/engine.py`, the scheduler, or the CLI, so catch-up learning is not reachable in a deployed candidate even before policy.

Release-gating rule restated (`MB-04`, unchanged): `PB-LEARNING-CATCHUP` stays disabled until Agent 3's normative outcome/promotion contract (`D-1`..`D-9`, `OBS-1`, `GOAL-9` at `85ac43aa51b0c7ebdb06c231f6455580b858a141`) plus Agent 6's `R21-C11` belief quarantine pass Agent 24 and Agent 28 **on the immutable candidate SHA**. Note that Agent 3's own report records `OBS-1`/`GOAL-9` as *"specified but not exercised"* pending producers, so that gate is demonstrably not yet met.

### 5. Backlog status carried forward (no changes this round)

`MB-01` (`M-F2`, supervisor pre-pass reconcile), `MB-02` (`M-F3`, Guard 4 `APPLIED` single-flight), `MB-03` (`M-F5`, budget window/rollover), `MB-04` (`M-F4`/`PB-LEARNING-CATCHUP` gate), and `MB-05` (`M-F6` hook extraction, `ADR-073`) remain **proposed only**, with no application to any branch. This round adds one constraint to `MB-05` (§3 above) and one confirmation to `MB-04` (§4 above). The patch hunks remain at [`docs/coordination/agent-evidence/agent-08/post_reliability_backlog_patches.diff`](../agent-evidence/agent-08/post_reliability_backlog_patches.diff).

### 6. Evidence classification

- **Local-only evidence, not CI.** Every claim above is a local `git`/`ls-tree`/`merge-tree`/`diff` inspection plus previously committed local pytest results (`190 passed in 9.49s`, Python `3.11.2`, pytest `9.0.3`, exit `0`). **No GitHub Actions workflow run was observed or claimed for these SHAs.**
- Agent 8 did not run the candidate's test suite; gating that SHA belongs to Agent 24/Agent 28. Agent 8 asserts nothing about the candidate's behaviour beyond the structural facts in §§2–4.
- **No production code, shared gate, or other agent's file was modified in this round.** PR #43 stays open and unmerged; PR #62, #60, #54, #30, #31 are untouched by Agent 8.

### 7. Publication path (Rule 7)

Issue comments remain blocked with `HTTP 403 Resource not accessible by integration`; the complete Round 4 response is therefore published as a PR #43 review comment, with this report section and the evidence file committed to `arena/0078b87a-arion`, and the registry entry updated at [`docs/coordination/agent-evidence/agent-08/issue32_registry_entry.md`](../agent-evidence/agent-08/issue32_registry_entry.md).
## Issue #79 (Round 6, 7 December 2026): No Assigned Workstream, Deferred Lane Held, and Two P0 Cross-Checks From `arion/maintenance/**` (Dated 2026-12-07)

*Added per [Issue #79 — December 7 work orders](https://github.com/yashmitvats1-hash/Arion/issues/79). Earlier sections are preserved intact. **Zero production edits** and **zero changes to the candidate** were made in this round.*

### 1. Assignment status: Agent 8 is not named in any Issue #79 workstream

Issue #79 assigns P0/P1/P2 work to Agents 1, 2, 3, 5, 6, 10, 11, 13, 15, 16, 18, 21, 22, 23, 24, 25, 26, 27, 29, 30 and Fresh-01..Fresh-12. **`arion/maintenance/**` and Agent 8 appear in none of them**; the "no unrelated autonomy/learning/identity/resource subsystem work" rule and Issue #61's deferred-lane decision both continue to apply. Agent 8 therefore contributes no production code this round. What Agent 8 owes Issue #79 is what its own lane can prove or refute on the *exact* validated SHA, published here and in PR #43 — nothing else.

- **Agent 8 branch**: `arena/0078b87a-arion`, HEAD at the start of this round `b0d3184389a5a30f4906eb3a6c9a98eea807ccdb`; `arion/maintenance/**` unchanged since `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420`.
- **No merge, no release, no force-push, no autonomy expansion, no edits to `tests/conftest.py`, `.github/**`, `pyproject.toml`, or any shared gate.**

### 2. Frozen baseline `5c505a4` — structural verification only (Agent 8 does not gate the candidate)

| Property | Value |
|---|---|
| Commit | `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| Tree | `5410763bd0b46dab426bc28cceed0862cefd1d25` (matches Issue #79 §0) |
| Parents | `2538aba9…` and `8ba63203…` (a merge commit, not a rewritten tree) |
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| `merge-base(main, 5c505a4)` | `77dad38ed05e4992a471f86c205a626e96ab81a0`; `merge-base --is-ancestor` → **yes** |
| `arion/` packages | exactly `capabilities cognition intelligence interfaces memory notifications observability orchestration runtime state` |
| `arion/maintenance/**` | **0 files** |
| `arion/identity|initiative|resource|collaboration` | **0 files** |

The frozen ref was **read only** — not modified, amended or moved. Agent 8 asserts **nothing** about the candidate's runtime correctness; the HOLD stands and gating `5c505a4` (or the promised remediation descendant) remains Agent 24's and Agent 28's call. No remediation descendant was published at the time of this inspection, so agent-side revalidation against one would have been testing a moving name — Agent 8 did not do that.

### 3. P0-2 cross-check — the HTTP credential leak is one unmodified sanitizer, and `arion/maintenance/**` is a ninth sink family

This is the substantive finding of the round. `arion/observability/error_boundary.py::sanitize_error_text` is the single function every durable diagnostic string passes through, and it is **byte-identical** on `main` (`77dad38`), the frozen baseline (`5c505a4`) and Agent 8's branch: blob `3958373644c6b4d05566b15a442a5fd937c7c205` on all three.

Reproduced with a stdlib-only probe ([`probe_issue79_http_leak_maintenance.py`](../agent-evidence/agent-08/probe_issue79_http_leak_maintenance.py), exit `0`, output in [`round6_issue79_findings.txt`](../agent-evidence/agent-08/round6_issue79_findings.txt) §4):

- **6 of 6 leak cases survive**, at both the 300-char general bound and the 160-char maintenance-evidence bound: arbitrary query keys (`?receipt=AB12CD34&page=2`, `?id=9f2a77&sig=Zm9vYmFy`), fragments (`#frag-secret`), userinfo (`https://svc-user:s3cr3t@…`), and both Fresh-03 transport shapes — wrapped `OSError` (`<urlopen error https://…?receipt=…>`) and re-raised `CapabilityError`.
- **4 of 4 keyword positive controls still redact** (`Bearer …`, `?token=…`, `sk-…`, `password=…`), which is exactly why the defect persists: the mechanism matches *names*, and Issue #79's cases use non-credential names.

Why this concerns the maintenance lane specifically: `arion/maintenance/models.py:265` defines `bound_text()` as a direct alias of `sanitize_error_text`, and there are **76** `bound_text(...)` call sites across 11 maintenance modules, feeding five durable tables (`maintenance_incidents`, `maintenance_repairs`, `maintenance_authorizations`, `maintenance_budgets`, `maintenance_breakers`) plus report/CLI exports. `SQLiteMaintenanceStore(db_path)` is an operator-supplied **separate** database file (`store.py:193`), so Fresh-03's `_scan_non_exec_sinks_for_tokens` (one `db_path` + one JSONL path, `tests/independent/fresh-03/test_approval_boundary_adversarial.py:1068`) would not cover it.

Three consequences, stated with their limits:

1. **No defect is claimed in the frozen candidate from this.** `arion/maintenance/**` is absent from `5c505a4` (0 files), so the maintenance sinks cannot leak on that SHA. This matters only when the lane is integrated post-gate.
2. **The fix belongs in the sanitizer, not at call sites.** A URL-aware scrub in `sanitize_error_text` that preserves scheme/host/path and the refusal reason, and removes userinfo/query/fragment from *any* URL token (no keyword heuristics), reaches all 76 maintenance call sites with no maintenance-side change. That is the same conclusion Issue #79 §2 reaches for the engine boundary; this round adds a second, independent consumer of that function.
3. **Post-gate verification is required, and is now backlog item `MB-06`** (see §6).

### 4. P0-1 cross-check — the maintenance lane already implements the receipt pattern the engine lacks (static attestation, no candidate claim)

Read statically (not executed against `5c505a4`):

- `arion/maintenance/executor.py:318-321` (guard 1) refuses any repair whose state is not `RepairState.PROPOSED`: *"repair is {state}; only a PROPOSED repair may be executed"*, pinned by `tests/test_maintenance_executor.py:186`.
- `arion/maintenance/executor.py:649-700` (`reconcile()`) resolves interrupted work **without re-dispatch**: `APPLYING` → `ESCALATED` ("the outcome is unknown and a human must reconcile it"), `ISOLATED`/`AUTHORIZED` → `ESCALATED` ("no change was applied").

So a `VERIFIED`/`APPLIED` repair is never re-executed after restart or replan: the durable `RepairState` receipt, not path/text similarity, is the identity. This is the same shape Issue #79 §2 asks Agent 6 to build for engine steps ("propose the smallest safe identity for matching a completed effect to its replan descendant"), and it is available as a worked precedent inside this repository.

Two limits are stated plainly: (a) the pattern covers *maintenance repairs*, not engine step dispatch — it fixes nothing in the candidate; (b) the lane's own gaps `M-F2`/`M-F3` (`MB-01`/`MB-02`: a stranded `APPLIED` repair does not block single-flight, and the supervisor wastes a run budget instead of reconciling) remain **open** and are *not* replay defects — they are consistency defects around receipts.

### 5. Refreshed local test evidence on Agent 8's own SHA (local only — not CI, not the candidate)

A fresh virtualenv was created in this session (the previous one did not survive the container reset); the project declares zero runtime dependencies, so only `pytest` was installed.

```bash
python3 -m venv .venv && .venv/bin/python -m pip install pytest   # pytest 9.2.0, Python 3.11.2
.venv/bin/python -m pytest tests/test_agent8_round3_maintenance_audit.py tests/test_maintenance_*.py tests/test_cli.py
# -> 190 passed in 9.46s   (exit_code: 0)
.venv/bin/python docs/coordination/agent-evidence/agent-08/probe_issue79_http_leak_maintenance.py
# -> RESULT: DEFECT REPRODUCED + CONTROLS GREEN   (exit_code: 0)
```

Collected `190`, passed `190`, failed `0`, errors `0`, skipped `0`, xfail `0`. Tested source: `arion/**` at `b0d3184` (the only working-tree changes this round are documentation/evidence files). **These results are not evidence about `5c505a4`, are not GitHub Actions, and are not offered toward the release gate.**

### 6. Backlog delta and unchanged gates

- **New `MB-06`** (post-gate, test-only): add `tests/test_maintenance_redaction.py` that drives a real maintenance run whose evidence contains URL-bearing failures (arbitrary query names, fragment, userinfo, wrapped `OSError`, re-raised `CapabilityError`) and asserts **zero** query-name/query-value/fragment/userinfo occurrences in all five maintenance tables, the report output and the CLI export — i.e. apply Fresh-03's sink discipline to the maintenance `db_path` and exports. Blocked on the sanitizer fix landing on the candidate; the probe in §3 is its pre-fix negative control (currently 6/6 leaking).
- **`MB-01`..`MB-04` unchanged**; `MB-04` in particular is untouched by this round: catch-up learning stays disabled, and Issue #79 authorises no autonomy or self-learning expansion.
- **`MB-05` constraint unchanged** (only the 27 additive event kinds as a patch; never whole-file `events.py`/`cli.py`/`store.py`).

### 7. Evidence classification and publication

- All findings are **local** `git`/`ls-tree`/`git rev-parse` inspections plus one stdlib-only probe and one local pytest run (`Python 3.11.2`, `pytest 9.2.0`, `git 2.39.5`). **No GitHub Actions run was observed or claimed for any SHA in this round.** Local tests are not CI.
- Issue comments remain blocked (`HTTP 403 Resource not accessible by integration`), so the complete Round 6 response is published as a PR #43 review comment, with this section, the probe and the captured evidence committed to `arena/0078b87a-arion`.
- **Status: `DEFER` (unchanged) — maintenance lane excluded; `INCONCLUSIVE` for anything about the candidate, which Agent 8 did not test.**
