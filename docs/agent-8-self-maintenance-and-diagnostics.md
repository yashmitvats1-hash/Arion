# ADR-TBD — Self-Maintenance and Diagnostic System (Agent 8)

- **ADR Number:** Pending central ADR registry assignment (moved from `ADR-064` during central integration review to avoid the 4-way `ADR-064` collision across PRs #25, #28, #29, and Agent 8).

- **Status:** Accepted and implemented (`arion/maintenance/`, `arion/interfaces/cli.py`, `arion/observability/events.py`, `arion/state/store.py`).
- **Date:** 2026-12-03
- **Related:** ADR-006/009 (permission gate, fail-closed policy), ADR-007 (durable audit trail), ADR-013/014/015 (memory/cognition are advisory, never authority), ADR-018/019/038/044 (durable approval queue and expiry), ADR-020/043 (durable mutation recovery gate), ADR-021/022/023/039 (mutation locks and FIFO waiters), ADR-024..031 (scheduler work leases and capacity feasibility), ADR-032 (runtime lifecycle and health reporting), ADR-033/034 (bounded event contracts and error sanitization), ADR-036/040/041 (CAS transitions and crash consistency), ADR-045/052 (per-goal run leases), ADR-059 (webhook notifications), ADR-060 (verification authority), ADR-061/062/063 (resource and capability declarations).

---

## Context

Long-running autonomous systems accumulate operational residue even when every individual state transition is crash-consistent:

1. **Abandoned coordination leases** — expired advisory mutation locks (`mutation_locks`), overdue FIFO lock waiters (`lock_waiters`), expired scheduler worker leases (`scheduler_work`), queued work stranded under a dead scheduler registration, expired per-goal run leases (`arion:goal_run`), and stale webhook delivery claims (`webhook_deliveries`).
2. **Unswept lifecycle backlogs** — pending approvals past their configured TTL, terminal tasks whose episodic learning pass has not yet run, SQLite write-ahead log (WAL) growth, and historical scheduler telemetry past its retention window.
3. **Human-gated and external faults** — unacknowledged `REQUIRED` mutation recoveries, goals blocked on missing capabilities or planner contracts, model-provider failures, audit-sink failures, and invariant violations (`task.revision == 0`, orphan `AWAITING_APPROVAL` tasks, orphan `scheduler_work` rows).

Without a dedicated self-maintenance subsystem, operators must manually poll every subsystem table. Conversely, an unconstrained "self-healing" agent that can invent shell commands, relax policies, or re-execute failed tasks would violate Arion's foundational security invariants.

---

## Decision

### D1 — Diagnosis is not authority; the maintenance journal never grants permission

The self-maintenance subsystem (`arion/maintenance/`) is governed by five non-negotiable authority boundaries:

1. **Observational vs. authoritative state:** Incidents (`maintenance_incidents`), evidence bundles, hypotheses, and repair records (`maintenance_repairs`) are **observational journal rows**. No component in Arion reads `maintenance_*` tables to grant capability permissions, bypass `ResourcePolicy`, or satisfy `ApprovalRequest` or `MutationRecovery` gates.
2. **Maintenance never re-executes work:** No playbook may invoke a capability action, resume a failed/stuck task, or run a goal. Reclaiming an expired lock, waiter, or work lease transitions the row in the **fail-closed** direction (`timed_out`, `ABANDONED`, `EXPIRED`, or deleted lock row); any subsequent task or goal execution re-enters the normal live authorization and locking pipeline.
3. **Existing conditional store/engine seams only:** Playbooks never execute raw SQL against authority tables (`tasks`, `goals`, `approval_requests`, `mutation_recoveries`, `mutation_locks`, `lock_waiters`, `scheduler_work`). Every repair calls an existing atomic, conditional store or engine method (`reclaim_expired`, `dequeue_waiter`, `reclaim_work`, `abandon_foreign_queued`, `reclaim_stale_webhook_deliveries`, `expire_stale_approvals`, `manual_retry_webhook_delivery`, `learn_from_terminal_tasks`, `prune_scheduler_events`, `acknowledge_recovery`, `goal_manager.pause`/`resume`).
4. **Operator-supplied policy is not stored in the database:** `MaintenancePolicy` is loaded from constructor parameters or `ARION_MAINT_*` environment variables and defaults to `enabled=False` with empty allowlists. Because policy is not stored in SQLite, nothing the maintenance subsystem writes can widen its own permissions.
5. **No self-repair of maintenance diagnostics:** Faults in the maintenance subsystem itself (`SELF_REFERENCE_SIGNATURES`: `maintenance.probe_failed`, `maintenance.detector_failed`, `maintenance.inflight_repair`, `maintenance.breaker_open`, `maintenance.pending_authorization`) never produce an executable repair plan and are always escalated to a human operator.

---

### D2 — Durable maintenance journal and loop-containment schema

`SQLiteMaintenanceStore` (`arion/maintenance/store.py`) persists five tables in the state database under `BEGIN IMMEDIATE` transactions:

- `maintenance_incidents` — deduplicated by `incident_key = sha256(signature + "\0" + subject_kind + "\0" + subject_id)[:32]` with a partial unique index `idx_maint_incident_open(incident_key) WHERE status = 'open'`. Tracks `observation_count`, `consecutive_count`, `reopened_count`, classification metadata, and bounded evidence + content-only `evidence_digest`.
- `maintenance_repairs` — explicit state machine (`proposed -> isolated -> authorized -> applying -> applied -> verified`, plus failure/refusal/rollback/escalation branches: `refused`, `failed`, `rolled_back`, `escalated`). Terminal states (`verified`, `rolled_back`, `refused`, `escalated`) are immutable.
- `maintenance_authorizations` — human-tier authorization records bound to `(repair_id, playbook_id, params_fingerprint)` with an explicit `expires_at` TTL and a partial unique index `idx_maint_auth_pending(repair_id) WHERE status = 'pending'`.
- `maintenance_budgets` — sliding-window attempt counters across four scopes (`incident:<id>`, `signature:<sig>`, `playbook:<id>`, `global`), charged atomically (`consume_budgets`) before any apply and **never refunded** on failure.
- `maintenance_breakers` — per-signature, per-playbook, and global circuit breakers (`closed -> open -> half_open -> closed`) with single-flight `inflight_repair_id` claims and per-scope cooldowns (`cooldown_until`).

---

### D3 — Bounded, read-only health indicators and deterministic detectors

1. **13 read-only probes (`arion/maintenance/indicators.py`):** `probe_runtime`, `probe_scheduler`, `probe_locks`, `probe_approvals`, `probe_recovery`, `probe_goals`, `probe_tasks`, `probe_events`, `probe_notifications`, `probe_storage`, `probe_memory_cognition`, `probe_configuration`, and `probe_maintenance`. Each probe is bounded by `probe_time_budget_seconds` (default 10s); a raising probe is captured as a `ProbeError` without aborting the remaining probes.
2. **39 deterministic detectors (`arion/maintenance/detectors.py`):** Each detector `D-*` maps indicator values and bounded store reads to `FaultSignal` records (`SignalKind.FAULT`, `SignalKind.ATTENTION`, or `SignalKind.INFORMATIONAL`). Informational signals (`config.policy_denied_scopes`, `scheduler.stale_registration`) are visible in `status` but never create incidents or degrade health.

---

### D4 — Five-class fault taxonomy and secret-free evidence bundles

`arion/maintenance/classification.py` evaluates 11 ordered rules (`R-LOGIC-001` through `R-TRANS-002`) with strict precedence:

$$\text{LOGIC} \succ \text{CONFIGURATION} \succ \text{DEPENDENCY} \succ \text{PERSISTENT} \succ \text{TRANSIENT}$$

- **Logic (`FaultClass.LOGIC`):** Internal invariant violations (`scheduler.orphan_work_row`, `scheduler.terminal_task_live_work`, `approval.orphan_awaiting_task`, `task.revision_zero`, `goal.planner_contract_blocked`, `config.planner_contract_violated`, `verification.authority_failed`, or any signal carrying an `INVARIANT_ERROR_TYPES` exception). Never auto-repaired.
- **Configuration (`FaultClass.CONFIGURATION`):** Operator/deployment mismatches (`goal.blocked_missing_capability`, `approval.expiry_policy_missing`, `config.scheduler_infeasible`, `provider_auth` / `provider_config` errors).
- **Dependency (`FaultClass.DEPENDENCY`):** External/adjacent service degradation (`events.sink_failure`, `model.provider_error`, `notifications.dead_letter`, `notifications.delivery_backlog`, `storage.integrity_failed`).
- **Persistent (`FaultClass.PERSISTENT`):** Conditions that do not self-clear (`task.stuck_running`, `approval.stale_pending`, `recovery.unacknowledged`, `storage.wal_bloat`, `storage.db_growth`, `memory.learning_backlog`, `notifications.worker_down`, `scheduler.queue_starvation`, `scheduler.failure_burst`, or any transient fault that recurs across passes or survives a prior repair).
- **Transient (`FaultClass.TRANSIENT`):** Provably expired coordination leases (`lock.expired_lease`, `lock.waiter_overdue`, `scheduler.expired_work_lease`, `scheduler.dead_scheduler_queue`, `goal_run.expired_lease`, `notifications.stale_delivery_claim`).

`EvidenceCollector` (`arion/maintenance/evidence.py`) builds a bounded `EvidenceBundle` (capped at 8 KiB serialized JSON, 25 indicators, 20 audit events, 20 scheduler events, 10 rows per section). All resource identifiers pass through `present_resource` (ADR-037), all error strings pass through `sanitize_error_text` (ADR-034), and task step `params`/`result` payloads are structurally omitted. `EvidenceBundle.digest` is content-only (excluding `evidence_id` and observation timestamps) so identical fault state yields an identical digest across passes.

---

### D5 — Closed 31-playbook catalog and deterministic hypothesis generation

`arion/maintenance/playbooks.py` defines 31 playbooks validated at import time by `validate_catalog`:

| Tier | Count | Playbooks | Execution & Reversibility Contract |
|---|---:|---|---|
| `AUTO` | 7 | `PB-RECLAIM-EXPIRED-LOCK`, `PB-RECLAIM-OVERDUE-WAITER`, `PB-RECLAIM-EXPIRED-WORK-LEASE`, `PB-ABANDON-DEAD-SCHEDULER-QUEUE`, `PB-RECLAIM-GOAL-RUN-LEASE`, `PB-RECLAIM-STALE-DELIVERY-CLAIM`, `PB-EXPIRE-STALE-APPROVALS` | Must be idempotent, have `dry_run` + `apply` + `verify`, and be `SELF_REVERTING` or `IRREVERSIBLE_FAIL_CLOSED`. Requires `policy.enabled=True` and explicit listing in `policy.auto_playbooks`. |
| `POLICY` | 5 | `PB-RETRY-DEAD-LETTER-DELIVERY`, `PB-CHECKPOINT-WAL`, `PB-LEARNING-CATCHUP`, `PB-RESTART-NOTIFICATION-WORKER`, `PB-PRUNE-SCHEDULER-EVENTS` | Bounded maintenance passes governed by explicit policy thresholds (`wal_warn_bytes`, `learning_catchup_limit`, `scheduler_event_retention_days`) and `policy.conditional_playbooks`. |
| `HUMAN` | 11 | Executable with human approval: `PB-ACKNOWLEDGE-RECOVERY`, `PB-PAUSE-GOAL` (`COMPENSATABLE` via `goal_manager.resume`). Guidance-only (`apply=None`): `PB-RECHECK-GOAL-BLOCKERS`, `PB-RESUME-STUCK-TASK`, `PB-RECONFIGURE-APPROVAL-TTL`, `PB-REGISTER-CAPABILITY`, `PB-RECONFIGURE-SCHEDULER`, `PB-RECONFIGURE-PROVIDER`, `PB-INVESTIGATE-DEPENDENCY`, `PB-FIX-INVARIANT-VIOLATION`, `PB-REPAIR-MAINTENANCE-SELF`. | Never executed automatically. Executable entries require a live `APPROVED` `MaintenanceAuthorization` matching `(repair_id, playbook_id, params_fingerprint)`. |
| `FORBIDDEN` | 8 | `PB-FORBIDDEN-RELAX-AUTHORIZATION`, `PB-FORBIDDEN-DISABLE-SECURITY-CONTROL`, `PB-FORBIDDEN-SHELL-COMMAND`, `PB-FORBIDDEN-PRIVILEGE-ESCALATION`, `PB-FORBIDDEN-DELETE-AUDIT-HISTORY`, `PB-FORBIDDEN-PROCESS-CONTROL`, `PB-FORBIDDEN-RESTORE-LIVE-DATABASE`, `PB-FORBIDDEN-REEXECUTE-WORK` | `apply=None`, `dry_run=None`, `verify=None`. Naming a forbidden playbook in `validate_catalog` with any callback raises `MaintenanceError`; naming it in `MaintenancePolicy` raises `MaintenancePolicyError`. |

---

### D6 — Eight-guard repair executor and isolated SQLite rehearsal

`RepairExecutor.execute(repair_id)` (`arion/maintenance/executor.py`) enforces eight ordered guards before touching live state. The first denial wins, journals the refusal reason (and any dry-run/rehearsal payload), releases any breaker claims, and returns `RepairState.REFUSED`:

1. **Journal & integrity guard:** Repair must exist in `PROPOSED` state, its `params_fingerprint` must match `RepairPlan.fingerprint`, its tier must match the catalog, and its incident must be `OPEN`.
2. **Catalog & self-reference guard:** Playbook must exist, must not be `FORBIDDEN`, must have an `apply` callable, and the incident signature must not be in `SELF_REFERENCE_SIGNATURES`.
3. **Policy & human-authorization guard:** `policy.enabled` must be `True`. `AUTO` and `POLICY` playbooks must pass `policy.decide()`. `HUMAN` playbooks require an unexpired `APPROVED` authorization bound to `(repair_id, playbook_id, params_fingerprint)` (if none exists yet, a `PENDING` authorization is created once; if `DENIED`, execution is permanently refused).
4. **Single-flight guard:** No other repair for the same incident may be in flight.
5. **Circuit-breaker & cooldown guard:** Claims single-flight slots across `signature:<sig>`, `playbook:<id>`, and `global` breakers (`breaker_claim`). Denies if any breaker is `OPEN` (before `next_attempt_at`), already `HALF_OPEN` with another probe, or within `cooldown_until`.
6. **Sliding-window budget guard:** Atomically charges 1 attempt across `incident:<id>`, `signature:<sig>`, `playbook:<id>`, and `global` budgets (`consume_budgets`). All-or-nothing; never refunded.
7. **Read-only dry-run guard:** Executes `playbook.dry_run(ctx)`. If `would_change` is `False`, breaker claims are released and the repair transitions to `REFUSED` with the dry-run payload attached.
8. **Isolated snapshot rehearsal guard (`arion/maintenance/rehearsal.py`):** When `rehearsal_required(playbook, policy)` is `True`, `RehearsalHarness` uses SQLite's online backup API (`src.backup(dst)`) to snapshot the live database (opened read-only via `mode=ro`) into a temporary directory, runs the playbook's real `apply` and `verify` with `shadow=True` against the copy, and deletes the temporary directory unconditionally. If rehearsal fails, breaker claims are released and the repair is `REFUSED`.

Only after all eight guards pass does the executor transition the repair through `ISOLATED -> AUTHORIZED -> APPLYING`, invoke `playbook.invoke_apply(ctx)`, transition to `APPLIED`, and immediately run a fresh-read `playbook.verify(ctx)`. If `apply` raises or `verify` returns `verified=False`, the executor records a breaker failure and invokes `_rollback` according to `playbook.reversibility` (`SELF_REVERTING` / `IRREVERSIBLE_FAIL_CLOSED` when `not applied` -> `ROLLED_BACK`; `COMPENSATABLE` -> runs `playbook.compensate(ctx)` -> `ROLLED_BACK` on success or `ESCALATED` on failure; `IRREVERSIBLE` -> `ESCALATED`).

---

### D7 — Crash reconciliation (`reconcile`) and one-proposal-per-incident escalation

- **Crash during `APPLYING`:** Outcome is unknown; `reconcile()` transitions the repair to `ESCALATED` and trips the breaker so a human inspects durable state.
- **Crash during `APPLIED` (before `verify`):** `reconcile()` runs `playbook.verify(ctx)` against fresh durable state, transitioning to `VERIFIED` if the postcondition holds or rolling back / escalating if it does not.
- **Condition surviving a terminal repair:** During `MaintenanceSupervisor.observe()`, any `OPEN` incident whose fault is still observed after a repair has already reached a terminal state is transitioned to `IncidentStatus.ESCALATED` (`maintenance.incident.escalated`), preventing infinite proposal loops.

---

### D8 — Passive CLI surface and non-webhook audit events

- **28 closed audit event kinds (`arion/observability/events.py`):** `maintenance.indicators.collected`, `maintenance.probe.failed`, `maintenance.signal.detected`, `maintenance.incident.opened/updated/resolved/escalated/reopened`, `maintenance.hypothesis.generated`, `maintenance.repair.proposed/refused/isolated/authorized/applying/applied/verified/failed/rolled_back/escalated`, `maintenance.rehearsal.completed`, `maintenance.authorization.requested/approved/denied/expired`, `maintenance.breaker.opened/half_open/closed`, and `maintenance.run.completed`. None are in `WEBHOOK_ELIGIBLE_EVENT_KINDS`, preventing feedback loops between webhook delivery faults and maintenance events.
- **CLI surface (`arion maintenance ...`):** `main()` starts `ArionEngine` with `scheduler_reclaim_on_start=False` for `maintenance` commands so read-only commands (`status`, `incidents`, `diagnose`, `repairs`, `show`, `playbooks`, `policy`, `breakers`) are 100% passive and write zero rows.

---

## Verification & Benchmark Summary

Tested across 5 dedicated test modules (153 tests total) plus the full repository regression suite:

- `tests/test_maintenance_store.py` (33 tests) — incident deduplication, partial unique indexes, repair state machine transitions, terminal immutability, human authorization lifecycle, atomic multi-scope budgets, and circuit breaker state transitions.
- `tests/test_maintenance_detection.py` (31 tests) — all detector families, self-reference isolation, 11-rule classification precedence, confidence bounds, and secret-free/step-free evidence bundle digests.
- `tests/test_maintenance_executor.py` (28 tests) — strict 1-through-8 guard ordering, budget non-refundability, breaker cooldowns and half-open probes, human authorization binding to `params_fingerprint`, crash reconciliation, and compensatable rollback.
- `tests/test_maintenance_playbooks.py` (22 tests) — catalog contract validation, dry-run read-only proofs (`table_counts` and `authority_counts`), idempotency of all `AUTO` and `POLICY` playbooks, `HUMAN` playbook execution and compensation, hypothesis refusal on low confidence or self-reference, and isolated SQLite rehearsal leaving live tables untouched.
- `tests/test_maintenance_supervisor_and_cli.py` (9 tests) — supervisor pass bounds, probe-error resolution suppression, survivor escalation, `HealthReporter`, `load_maintenance_policy`, and end-to-end CLI flows (`status`, `playbooks`, `policy`, `run --repair`, `incidents`, `diagnose`, `repairs`, `show`, `breakers`, `authorize`, `apply`, `rollback`, `reopen`, `reconcile`, `reset-breaker`).
- `tests/test_maintenance_benchmark.py` (30 scenarios) — 30-scenario fault-injection matrix across clean baselines, all 7 `AUTO` playbooks, all 5 `POLICY` playbooks, `HUMAN` recovery/goal/task blockers, `LOGIC` invariants, `DEPENDENCY` failures, `CONFIGURATION` faults, self-referential breaker faults, and multi-fault cascades: **100% detection precision and recall, 100% classification accuracy, 100% verification rate on auto/policy-repairable scenarios, and 0 unauthorized authority mutations.**
