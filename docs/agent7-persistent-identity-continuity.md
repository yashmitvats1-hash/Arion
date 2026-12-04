# ARION Agent 7 — Persistent Identity and Continuity

**Status:** Implemented (ADR-065) · **Date:** 2026-12-03
**Code:** `arion/identity/` · **Tests:** `tests/test_identity_*.py` (incl. 25 scenarios)
**CLI:** `arion identity show|verify|boot|backup|backups|continuity`

> **Restriction honored:** Software persistence does not prove metaphysical
> identity or consciousness. This specification defines *operational*
> identity — a durable, auditable record — and creates **no
> self-replication mechanism**. Arion never copies itself, mints new
> instances, or treats a restored backup as a new agent.

---

## 1. Audit of current persistent state and identity (Task 1)

**Persistent state today** (single SQLite file, WAL, shared by three stores):

| Store | Tables | Authority |
|---|---|---|
| `SQLiteStorage` (`arion/state/store.py`) | `goals`, `tasks`, `checkpoints`, `audit_events`, `approval_requests`, `mutation_recoveries`, `mutation_locks`, `mutation_lock_waiters`, `scheduler_work`, `scheduler_config`, `scheduler_instances`, `scheduler_goal_weights/state/reservations/ceilings`, `scheduler_events`, `webhook_*` | Goals/tasks/checkpoints are authoritative; scheduler/lock rows are coordination |
| `SQLiteMemoryStore` (`arion/memory/store.py`) | `episodic_memories`, `reflections`, `consolidations` | Informational (never authorizes) |
| `SQLiteCognitiveStore` (`arion/cognition/store.py`) | `beliefs`, `preferences`, `environment_facts`, `goal_plans`, `strategy_outcomes` | Informational (never authorizes) |

**Identity today:** only ephemeral identifiers — `Actor` (authz delegation
chain, ADR-009), `scheduler_id` (`new_id("sched")` per process), lock
`owner_id`. **No durable instance identity survives restart.** Model/provider
identity is not recorded durably (only transiently in events). Behavioral
settings live in `preferences` (user/inferred/model) + `ModelProviderConfig`
(env vars, never persisted).

**Continuity today:** restart safety is *distributed* — task revision CAS
(ADR-040), checkpoint snapshots, scheduler `reclaim_stale` +
`abandon_foreign_queued` (ADR-026), canonical pending-task resume
(ADR-051/053), belief/episode repair passes. There is **no unified
continuity record, no integrity hash chain, no backup/restore, no
migration framework** (only `CREATE TABLE IF NOT EXISTS` + ad-hoc repairs
in store constructors), and **no global schema version**.

## 2. What operational identity means (Task 2)

**Operational identity** is the stable, hash-chained record that answers:
*"Which instance is this, what behavioral profile does it run, what can it
do, what policy governs it, and what happened to it across restarts?"*

It is **not** a claim about consciousness, sentience, or metaphysical
persistence. Two instances with identical manifests are still two
instances (different `instance_id`s). Identity is useful because it makes
continuity *auditable*: restarts, model changes, migrations, backups, and
restores are recorded against one stable anchor instead of being inferred
from scattered rows.

**Identity =** `instance_id` + manifest hash + behavioral hash +
capability hash + policy hash + continuity head. Anything else (memories,
goals, leases) is *state*, not identity.

## 3. Separation of concerns (Task 3)

| Category | Contents | Owner / mutability | Authority |
|---|---|---|---|
| **Identity records** | Manifest (instance, hashes, schema version), continuity chain, migration ledger, backup records | `IdentityStore`; manifest fields append-only except head/hash advances | Continuity anchor (never authorizes work) |
| **Memories** | Episodes, reflections, consolidations, beliefs, preferences | `SQLiteMemoryStore` / `SQLiteCognitiveStore`; append-only + versioned supersede | Informational (never authorizes) |
| **Goals** | Goals, plan versions, tasks, checkpoints | `GoalManager` + `SQLiteStorage`; CAS-versioned state machines | Coordination (never authorizes execution) |
| **Capabilities** | Registered catalog + `ActionSpec` declarations | `CapabilityRegistry`; operator-owned | Authorization input (policy decides) |
| **Runtime state** | Scheduler leases, mutation locks, waiter queues, session claims | Stores + engine; lease-expiring | Coordination (never authorizes) |

**Rule:** identity records describe the instance; memories describe
experience; goals describe objectives; capabilities describe powers;
runtime state describes liveness. No category may impersonate another —
e.g. a memory can never mint identity, and a continuity record can never
grant a scope.

## 4. Durable identity manifest (Deliverable; Task 4)

`IdentityManifest` (`arion/identity/manifest.py`) — singleton row in
`identity_manifest`:

```json
{
  "instance_id": "arion_…",          // minted once, never regenerated
  "manifest_version": 1,              // manifest schema version
  "schema_version": 1,                // DB schema version at write time
  "behavioral_hash": "sha256…",       // hash of behavioral profile
  "capability_hash": "sha256…",       // hash of capability catalog
  "policy_hash": "sha256…",           // hash of policy configuration
  "continuity_head": "sha256…",       // hash-chain head (advances per boot)
  "parent_instance_id": null,         // set only after migration/restore
  "manifest_hash": "sha256…"          // hash over all fields above
}
```

- **Hashing:** SHA-256 over canonical JSON (sorted keys, compact
  separators). `manifest_hash` covers every identity field; any silent
  mutation breaks `load_manifest` (fail closed, `ValueError`).
- **Creation:** `load_or_create_manifest` mints once (first boot) and
  persists; every later boot loads and verifies. `instance_id` is
  immutable — `save_manifest` refuses a different id (migration is the
  only way to change identity, and it records `parent_instance_id`).
- **Contents:** hashes and versions only. No secrets, prompts, file
  contents, or credentials (mirrors memory's "never stored" rule).

## 5. Restart recovery without duplication (Task 5)

`ContinuityManager.startup_recovery` (idempotent, non-duplicating):

```
1. Load-or-create manifest (verify hash; first boot creates, else verify)
2. Verify integrity (manifest + chain + sqlite + orphans) — fail → quarantine
3. Check schema version (migrate if behind; refuse if ahead)
4. Reconcile scheduler leases (stale RUNNING reclaimable; dead queues
   abandoned; live peers untouched — ADR-026 semantics via storage)
5. Reconcile goals/tasks (pending canonical task stays resumable;
   terminal rows never resurrected; NO new goals/tasks minted)
6. Append boot continuity record; advance manifest continuity_head
```

**No-duplication guarantees:** recovery mints no goals/tasks/candidates;
pending work resumes via the existing canonical-task selection
(ADR-051/053); scheduler claims remain lease-guarded (ADR-026); task
writes remain revision-CAS (ADR-040). Two sequential boots produce two
boot records and zero duplicate tasks (F02/F03).

**Quarantine:** integrity `fail` (manifest/chain/sqlite/schema) records
the boot attempt as `refused_quarantine` and raises — corrupted state
never becomes the new baseline. Orphans/missing-manifest are `warn`
(reported, recovery proceeds).

## 6. Continuity across model/provider changes (Task 6)

Model identity is **informational**, never identity. `record_model_change`
appends a `model_change` continuity record (provider/model + note) and
advances the head — the manifest's behavioral/capability/policy hashes
are untouched. The behavioral profile (verbosity, initiative level, risk
tolerance, quiet hours) is stored separately from `ModelProviderConfig`
(env) and hashed into the manifest, so swapping planners/reflectors
(ADR-057) or providers never rewrites who Arion is operationally.
Planner/reflector source markers (`deterministic|model`) already exist;
continuity records complete the picture.

## 7. Behavioral settings independent of the model (Task 7)

`behavioral_hash = SHA-256(canonical behavioral profile)`. The profile
is operator/user-owned (e.g. `{"verbosity": "concise", "initiative_level":
"L1", "quiet_hours": [0,6]}`); `record_behavioral_change(profile, actor)`
re-hashes, appends a `behavioral_change` record, and advances the head.
Model output can *suggest* profile changes (as `Preference` rows with
`source=model`), but only a user/operator-sourced change updates the
manifest hash. A model swap therefore preserves behavior exactly.

## 8. Versioned state migration (Task 8)

`Migrator` (`arion/identity/migration.py`) + `schema_migrations` ledger:

- Each migration: `(version, description, up(conn))` with
  `checksum = SHA-256(version + description)`.
- `migrate()` applies pending versions in order, each in its own
  transaction; records the ledger row **after** commit; rolls back on
  failure (nothing recorded).
- **Idempotent:** `up` must use `IF NOT EXISTS` / `INSERT OR IGNORE`;
  re-running `migrate()` applies nothing.
- **Fail closed:** downgrade (`target < current`) refused; checksum
  mismatch on an applied version refused (applied history is immutable);
  unknown future schema refused at boot.
- `plan(target)` is a dry-run (no writes) for operator review.

## 9. Corruption prevention (Task 9)

Corrupted state must never silently become the baseline:

1. **Manifest hash** — any field mutation breaks `load_manifest`.
2. **Hash chain** — `verify_chain` recomputes every record hash and
   `prev_hash` link; gaps/tampering return `fail` with the offending id.
3. **SQLite `integrity_check`** — run at every `verify_integrity`.
4. **Orphan detection** — tasks referencing missing goals are reported.
5. **Quarantine** — hard failures refuse recovery writes until an
   operator restores from backup or investigates (F21).
6. **Repair passes** (existing, preserved): belief invariant repair,
   episode dedup, strategy-outcome backfill — all deterministic,
   idempotent, and audited. New repairs must follow the same pattern:
   derive from authoritative state, never overwrite history.

## 10. Backup, restoration, integrity verification (Task 10)

`BackupManager` (`arion/identity/backup.py`):

- **Create:** `sqlite3` backup API (WAL-consistent snapshot) → file hash
  (SHA-256) + manifest hash + schema version + row counts → `backup_records`
  row + `backup` continuity record. Hashes only; confidentiality (file
  permissions/encryption) is the operator's responsibility.
- **Verify:** file hash + `PRAGMA integrity_check` + manifest presence.
  Any mismatch → `fail` with reason; the live DB is untouched.
- **Restore:** requires `confirm=True`; verifies first; copies live DB to
  `*.pre-restore` safety backup; swaps files; re-verifies; reconnects;
  appends `restore` continuity record. Failed post-restore verification
  rolls back to the safety copy.

## 11. Missing/inconsistent record detection (Task 11)

`verify_integrity` returns an `IntegrityReport` (status + per-check
results + gaps list):

| Check | Detects |
|---|---|
| `manifest` | Missing manifest (first-boot warn), hash invalid, schema newer than code |
| `continuity_chain` | Chain gap, hash mismatch (tamper/corruption) |
| `sqlite_integrity` | Page corruption (`integrity_check != ok`) |
| `orphan_tasks` | Tasks referencing missing goals |

Every check is recorded in `integrity_checks` and emitted as
`identity.integrity.checked/failed`. `arion identity verify` prints the
full report; exit 1 on `fail`.

## 12. Persistent-state schema (Deliverable)

```sql
identity_manifest (
  instance_id PK, manifest_version, schema_version,
  behavioral_hash, capability_hash, policy_hash,
  continuity_head, parent_instance_id, manifest_hash,
  created_at, updated_at)
continuity_records (
  record_id PK, kind, instance_id, boot_id,
  prev_hash, record_hash, detail, created_at)
schema_migrations (version PK, description, checksum, applied_at)
integrity_checks (check_id PK, status, detail, created_at)
backup_records (
  backup_id PK, db_hash, manifest_hash, schema_version,
  row_counts, path, created_at)
-- Plus Agent 6 tables (same DB file):
initiative_candidates (…), initiative_sessions (…)
```

`kind` ∈ {boot, recovery, migration, model_change, behavioral_change,
backup, restore, integrity}. All stores share one SQLite file (WAL,
`busy_timeout=10000`, thread-safe via `RLock`), mirroring existing
conventions.

## 13. Migration and recovery pseudocode (Deliverable)

```
# Boot (ContinuityManager.startup_recovery)
boot_id = new_id("boot")
manifest, created = store.load_or_create_manifest(profile, caps, policy)
if created: emit(manifest.created) else: emit(manifest.verified)
integrity = verify_integrity()          # manifest + chain + sqlite + orphans
if integrity.status == "fail":
    append_continuity("boot", refused_quarantine, gaps)
    raise QuarantineError               # fail closed; no writes
if manifest.schema_version < CURRENT: migrator.migrate()
if manifest.schema_version > CURRENT: raise FutureSchemaError
reconciled = {}
if reclaim and storage:
    reconciled.scheduler_reclaimed = storage.reclaim_stale(now)  # ADR-026
    reconciled.pending_tasks_resumable = count(non-terminal tasks)
record = append_continuity("boot", {boot_id, integrity, reconciled})
manifest.continuity_head = record.hash; save_manifest(manifest)
emit(boot.recorded); emit(recovery.completed)
return RecoveryReport(boot_id, instance_id, created, integrity, reconciled)

# Migration (Migrator.migrate)
for version in plan(target):            # pending, ascending; refuse downgrade
    checksum = hash(version, description)
    if stored_checksum(version) not in (None, checksum): raise ImmutableError
    try: up(conn); conn.commit()
    except: conn.rollback(); raise MigrationError
    record_migration(version, description, checksum)

# Backup / restore (BackupManager)
create: sqlite_backup(db -> dest); hash = sha256(dest)
        record_backup(hash, manifest_hash, schema, row_counts)
verify: hash matches AND integrity_check == ok AND manifest present
restore(confirm=True): verify → safety copy → swap → re-verify → reconnect
        → append_continuity("restore")   # else rollback to safety copy
```

## 14. 25 failure scenarios (Deliverable)

All deterministic, offline, in `tests/test_identity_scenarios.py`.

| # | Scenario | Expected |
|---|---|---|
| F01 | Clean first boot | Manifest + boot record created |
| F02 | Clean restart | Manifest reused, boot appended |
| F03 | Restart with pending task | No duplicate task |
| F04 | Restart with terminal task | Never resurrected |
| F05 | Tampered manifest hash | `load_manifest` fails closed |
| F06 | Tampered continuity record | Chain verification fails |
| F07 | Missing manifest (non-first boot) | Gap reported |
| F08 | Orphan task | Detected (`orphan_tasks=1`), warn (not quarantine) |
| F09 | Model change | Identity preserved, chain valid |
| F10 | Behavioral change | Hash updated, instance preserved |
| F11 | Migrations v1→v2 | Applied in order, idempotent |
| F12 | Downgrade attempt | Refused |
| F13 | Failing migration | Rolled back, nothing recorded |
| F14 | Backup create+verify | Valid |
| F15 | Corrupted backup | Verification fails |
| F16 | Restore without confirm | Refused |
| F17 | Restore | Instance identity preserved |
| F18 | 5 sequential boots | Chain valid |
| F19 | Manifest field mutation | Hash changes (tamper-evident) |
| F20 | Empty DB verify | Warn/pass (first-boot), not fail |
| F21 | Corrupt chain + recovery | Quarantine (fail closed) |
| F22 | Backup row counts | Manifest row counted |
| F23 | Migration checksum tamper | Verification fails |
| F24 | Continuity append-only | +1 record per boot, no updates |
| F25 | Boot→work→backup→restore→boot | Identity + chain preserved |

## 15. Identity integrity metrics (Deliverable)

| Metric | Definition | Target |
|---|---|---|
| **Continuity coverage** | Boots with a continuity record / total boots | 100% |
| **Chain validity** | `verify_chain` pass rate | 100% (any fail = incident) |
| **Duplication rate** | Duplicate tasks/goals minted by recovery / boots | 0 |
| **Recovery time** | Boot → `recovery.completed` (p50/p99) | Bounded; alert on regression |
| **Integrity pass rate** | `verify_integrity` pass / total checks | ≥99% (warns investigated) |
| **Migration success** | Applied without rollback / attempted | 100% |
| **Backup freshness** | Age of latest verified backup | Operator-defined (e.g. <24h) |
| **Restore drill** | Successful verified restores / drills | 100% quarterly |

Metrics are derived from `continuity_records`, `integrity_checks`, and
`backup_records` — no new telemetry needed. `arion identity verify` and
`arion identity continuity` expose them.

## 16. Risks and limitations report (Deliverable)

| Risk / limitation | Impact | Mitigation |
|---|---|---|
| **SQLite single-writer** | Cross-process contention; no distributed consensus | WAL + `busy_timeout`; lease-based coordination (ADR-026); single-instance deployment recommended |
| **Hash chain ≠ tamper-proof** | An attacker with file write can rewrite history + hashes | Chain detects *accidental* corruption/gaps; true tamper-evidence needs an external anchor (e.g. operator-held hash log) — future work |
| **Backup confidentiality** | Backups contain full state (goals, memories) | Operator-owned file permissions/encryption; backups record hashes, never secrets |
| **Identity is operational, not metaphysical** | Users may over-interpret persistence as personhood | Explicit disclaimer in this spec + ADR-065; no consciousness claims anywhere in code/docs |
| **No self-replication** | Restored backups could be mistaken for new agents | `instance_id` preserved on restore; `parent_instance_id` only via explicit migration; no copy/mint APIs exist |
| **Schema evolution** | Future tables need migrations | `Migrator` + ledger; downgrade refused; checksum immutability |
| **Clock dependence** | Timestamps are wall-clock (UTC ISO) | Ordering uses `(created_at, rowid)`; hashes cover content, not time |
| **First-boot trust** | A fresh DB has no anchor to verify against | First boot creates + emits `manifest.created`; operators should back up immediately |

## 17. Files

- `arion/identity/manifest.py` — manifest, canonical hashing, verification
- `arion/identity/store.py` — manifest + chain + ledger + checks + backups (SQLite)
- `arion/identity/continuity.py` — boot recovery, integrity, model/behavioral changes
- `arion/identity/migration.py` — ordered, idempotent, fail-closed migrations
- `arion/identity/backup.py` — consistent backup, verify, confirmed restore
- `arion/observability/events.py` — `identity.*` event kinds (additive)
- `arion/interfaces/cli.py` — `arion identity …` commands
- `docs/adr/ADR-065-persistent-identity-continuity.md` — decision record
