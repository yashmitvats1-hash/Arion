# ADR-065 — Persistent Identity and Continuity

- **Status:** Approved & implemented (2026-12-03)
- **Deciders:** Arena AI (engineering agent)
- **Full spec:** [`docs/agent7-persistent-identity-continuity.md`](../agent7-persistent-identity-continuity.md)

## Context

Arion persists state durably (goals/tasks/memory/cognition in one SQLite
file) and recovers safely via distributed CAS/lease mechanisms
(ADR-026/040/051), but has **no durable instance identity**: `scheduler_id`
is ephemeral, model identity is unrecorded, behavioral settings are
unhashed, and there is no unified continuity record, migration framework,
or backup/restore.

## Decision

Add an operational identity layer (a *record*, not a metaphysical claim):

1. **Manifest** (`IdentityManifest`): singleton with stable `instance_id`,
   behavioral/capability/policy hashes, schema version, continuity head.
   SHA-256 over canonical JSON; any mutation fails closed on load.
2. **Continuity chain** (`continuity_records`): hash-chained boot/recovery/
   migration/model/behavioral/backup/restore records. Gaps/tampering are
   detectable via `verify_chain`.
3. **Recovery** (`ContinuityManager.startup_recovery`): idempotent,
   non-duplicating (no new goals/tasks); integrity `fail` quarantines
   (refuses writes) instead of adopting corrupted state as baseline.
4. **Migrations** (`Migrator` + `schema_migrations`): ordered,
   transactional, idempotent, checksum-immutable; downgrade refused.
5. **Backups** (`BackupManager`): WAL-consistent snapshots with hash +
   manifest + row-count records; restore requires `confirm=True`,
   verifies before/after, rolls back on failure.

## Consequences

- Model/provider changes are continuity *events*, never identity changes;
  behavioral profile is model-independent (hashed separately).
- Identity records never authorize work (mirrors memory/cognition
  informational-only rule).
- New `identity.*` audit events (additive to `EVENT_KINDS`).
- CLI: `arion identity show|verify|boot|backup|backups|continuity`.
- Tests: 3 unit files + 25 failure scenarios, all deterministic/offline.
- **No self-replication:** no API copies or mints instances; restores
  preserve `instance_id`.

## Non-goals

No consciousness/personhood claims; no distributed consensus (SQLite
single-writer remains); no external tamper anchor (future work).

## Related

ADR-001 (layers), ADR-003 (SQLite), ADR-009 (Actor identity),
ADR-016/026/040/051 (recovery semantics), ADR-057 (model path),
ADR-064 (initiative).
