"""Durable identity/continuity store (ADR-065 §5, Agent 7).

SQLite tables (same DB file as core state, WAL, thread-safe):
  identity_manifest    - singleton row (instance_id PRIMARY KEY)
  continuity_records   - hash-chained boot/recovery/migration records
  schema_migrations    - applied migration versions (idempotent)
  integrity_checks     - bounded integrity verification history
  backup_records       - backup manifest history (hashes, never secrets)

The store is the continuity authority: it records WHAT happened and
WHEN, with a hash chain so gaps/tampering are detectable. It never
authorizes work and never executes capabilities.
"""

from __future__ import annotations

import functools
import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from arion.identity.manifest import (
    CURRENT_SCHEMA_VERSION, IdentityManifest, canonical_hash)
from arion.state.models import new_id, utcnow

SCHEMA = """
CREATE TABLE IF NOT EXISTS identity_manifest (
    instance_id        TEXT PRIMARY KEY,
    manifest_version   INTEGER NOT NULL DEFAULT 1,
    schema_version     INTEGER NOT NULL DEFAULT 1,
    behavioral_hash    TEXT NOT NULL DEFAULT '',
    capability_hash    TEXT NOT NULL DEFAULT '',
    policy_hash        TEXT NOT NULL DEFAULT '',
    continuity_head    TEXT NOT NULL DEFAULT 'genesis',
    parent_instance_id TEXT,
    manifest_hash      TEXT NOT NULL,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS continuity_records (
    record_id     TEXT PRIMARY KEY,
    kind          TEXT NOT NULL,
    instance_id   TEXT NOT NULL,
    boot_id       TEXT,
    prev_hash     TEXT NOT NULL,
    record_hash   TEXT NOT NULL,
    detail        TEXT NOT NULL DEFAULT '{}',
    created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_continuity_created ON continuity_records(created_at);
CREATE INDEX IF NOT EXISTS idx_continuity_kind ON continuity_records(kind, created_at);
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    description TEXT NOT NULL,
    checksum    TEXT NOT NULL,
    applied_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS integrity_checks (
    check_id    TEXT PRIMARY KEY,
    status      TEXT NOT NULL,
    detail      TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_integrity_created ON integrity_checks(created_at);
CREATE TABLE IF NOT EXISTS backup_records (
    backup_id   TEXT PRIMARY KEY,
    db_hash     TEXT NOT NULL,
    manifest_hash TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    row_counts  TEXT NOT NULL DEFAULT '{}',
    path        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_backups_created ON backup_records(created_at);
"""

CONTINUITY_KINDS = (
    "boot", "recovery", "migration", "model_change",
    "behavioral_change", "backup", "restore", "integrity",
)


def _threadsafe(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._sql_lock:
            return method(self, *args, **kwargs)
    return wrapper


class IdentityStore:
    """Durable identity manifest + continuity chain + migration ledger."""

    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        self._sql_lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=10000")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    # -- manifest ------------------------------------------------------- #

    @_threadsafe
    def load_manifest(self) -> IdentityManifest | None:
        row = self._conn.execute(
            "SELECT instance_id, manifest_version, schema_version, behavioral_hash, "
            "capability_hash, policy_hash, continuity_head, parent_instance_id, "
            "manifest_hash, created_at, updated_at FROM identity_manifest LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        manifest = IdentityManifest.from_dict({
            "instance_id": row[0], "manifest_version": row[1],
            "schema_version": row[2], "behavioral_hash": row[3],
            "capability_hash": row[4], "policy_hash": row[5],
            "continuity_head": row[6], "parent_instance_id": row[7],
            "created_at": row[9], "updated_at": row[10],
        })
        stored_hash = row[8]
        if manifest.manifest_hash() != stored_hash:
            raise ValueError(
                f"identity manifest hash mismatch (stored {str(stored_hash)[:12]}..., "
                f"computed {manifest.manifest_hash()[:12]}...); fail closed")
        return manifest

    @_threadsafe
    def save_manifest(self, manifest: IdentityManifest) -> IdentityManifest:
        """Insert or update the singleton manifest (hash-verified)."""
        now = utcnow()
        manifest.updated_at = now
        digest = manifest.manifest_hash()
        existing = self._conn.execute(
            "SELECT instance_id FROM identity_manifest LIMIT 1").fetchone()
        if existing is None:
            self._conn.execute(
                "INSERT INTO identity_manifest (instance_id, manifest_version, "
                "schema_version, behavioral_hash, capability_hash, policy_hash, "
                "continuity_head, parent_instance_id, manifest_hash, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (manifest.instance_id, manifest.manifest_version,
                 manifest.schema_version, manifest.behavioral_hash,
                 manifest.capability_hash, manifest.policy_hash,
                 manifest.continuity_head, manifest.parent_instance_id,
                 digest, manifest.created_at, now))
        else:
            if existing[0] != manifest.instance_id:
                raise ValueError(
                    "instance_id mismatch: manifest is immutable per instance "
                    "(fail closed; use migration to change identity)")
            self._conn.execute(
                "UPDATE identity_manifest SET manifest_version=?, schema_version=?, "
                "behavioral_hash=?, capability_hash=?, policy_hash=?, "
                "continuity_head=?, parent_instance_id=?, manifest_hash=?, updated_at=? "
                "WHERE instance_id=?",
                (manifest.manifest_version, manifest.schema_version,
                 manifest.behavioral_hash, manifest.capability_hash,
                 manifest.policy_hash, manifest.continuity_head,
                 manifest.parent_instance_id, digest, now, manifest.instance_id))
        self._conn.commit()
        return manifest

    @_threadsafe
    def load_or_create_manifest(self, behavioral_profile: dict[str, Any] | None = None,
                                capability_names: list[str] | None = None,
                                policy_summary: dict[str, Any] | None = None) -> tuple[IdentityManifest, bool]:
        """Load the manifest, or create + persist a fresh one. (manifest, created)."""
        existing = self.load_manifest()
        if existing is not None:
            return (existing, False)
        fresh = IdentityManifest.create(behavioral_profile, capability_names, policy_summary)
        self.save_manifest(fresh)
        return (fresh, True)

    # -- continuity chain ----------------------------------------------- #

    @_threadsafe
    def append_continuity(self, kind: str, instance_id: str,
                          detail: dict[str, Any] | None = None,
                          boot_id: str | None = None) -> dict[str, Any]:
        """Append one hash-chained record. Returns the record dict."""
        if kind not in CONTINUITY_KINDS:
            raise ValueError(f"unknown continuity kind {kind!r}")
        head_row = self._conn.execute(
            "SELECT record_hash FROM continuity_records ORDER BY created_at DESC, rowid DESC LIMIT 1"
        ).fetchone()
        prev_hash = head_row[0] if head_row else "genesis"
        record_id = new_id("cont")
        created_at = utcnow()
        payload = {"record_id": record_id, "kind": kind, "instance_id": instance_id,
                   "boot_id": boot_id, "prev_hash": prev_hash,
                   "detail": detail or {}, "created_at": created_at}
        record_hash = canonical_hash(payload)
        self._conn.execute(
            "INSERT INTO continuity_records (record_id, kind, instance_id, boot_id, "
            "prev_hash, record_hash, detail, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (record_id, kind, instance_id, boot_id, prev_hash, record_hash,
             json.dumps(detail or {}), created_at))
        self._conn.commit()
        return {"record_id": record_id, "kind": kind, "instance_id": instance_id,
                "boot_id": boot_id, "prev_hash": prev_hash, "record_hash": record_hash,
                "detail": detail or {}, "created_at": created_at}

    @_threadsafe
    def list_continuity(self, limit: int = 200) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT record_id, kind, instance_id, boot_id, prev_hash, record_hash, "
            "detail, created_at FROM continuity_records "
            "ORDER BY created_at ASC, rowid ASC LIMIT ?",
            (max(1, min(2000, int(limit))),)).fetchall()
        return [{"record_id": r[0], "kind": r[1], "instance_id": r[2],
                 "boot_id": r[3], "prev_hash": r[4], "record_hash": r[5],
                 "detail": json.loads(r[6] or "{}"), "created_at": r[7]} for r in rows]

    @_threadsafe
    def verify_chain(self) -> tuple[bool, str]:
        """Verify the hash chain end-to-end (gap/tamper detection)."""
        records = self.list_continuity(limit=5000)
        prev = "genesis"
        for record in records:
            if record["prev_hash"] != prev:
                return (False, f"chain gap at {record['record_id']}: prev_hash mismatch")
            payload = {"record_id": record["record_id"], "kind": record["kind"],
                       "instance_id": record["instance_id"], "boot_id": record["boot_id"],
                       "prev_hash": record["prev_hash"], "detail": record["detail"],
                       "created_at": record["created_at"]}
            if canonical_hash(payload) != record["record_hash"]:
                return (False, f"hash mismatch at {record['record_id']} (tamper/corruption)")
            prev = record["record_hash"]
        return (True, f"chain valid ({len(records)} records)")

    # -- migrations ----------------------------------------------------- #

    @_threadsafe
    def applied_migrations(self) -> list[int]:
        rows = self._conn.execute(
            "SELECT version FROM schema_migrations ORDER BY version ASC").fetchall()
        return [int(r[0]) for r in rows]

    @_threadsafe
    def record_migration(self, version: int, description: str, checksum: str) -> None:
        self._conn.execute(
            "INSERT OR IGNORE INTO schema_migrations (version, description, checksum, applied_at) "
            "VALUES (?,?,?,?)",
            (int(version), description[:500], checksum, utcnow()))
        self._conn.commit()

    @_threadsafe
    def migration_checksum(self, version: int) -> str | None:
        row = self._conn.execute(
            "SELECT checksum FROM schema_migrations WHERE version=?", (int(version),)).fetchone()
        return row[0] if row else None

    # -- integrity + backups -------------------------------------------- #

    @_threadsafe
    def record_integrity_check(self, status: str, detail: dict[str, Any] | None = None) -> dict[str, Any]:
        if status not in ("pass", "fail", "warn"):
            raise ValueError(f"unknown integrity status {status!r}")
        check_id = new_id("integ")
        created_at = utcnow()
        self._conn.execute(
            "INSERT INTO integrity_checks (check_id, status, detail, created_at) VALUES (?,?,?,?)",
            (check_id, status, json.dumps(detail or {}), created_at))
        self._conn.commit()
        return {"check_id": check_id, "status": status, "detail": detail or {},
                "created_at": created_at}

    @_threadsafe
    def list_integrity_checks(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT check_id, status, detail, created_at FROM integrity_checks "
            "ORDER BY created_at DESC LIMIT ?",
            (max(1, min(500, int(limit))),)).fetchall()
        return [{"check_id": r[0], "status": r[1],
                 "detail": json.loads(r[2] or "{}"), "created_at": r[3]} for r in rows]

    @_threadsafe
    def record_backup(self, db_hash: str, manifest_hash: str, schema_version: int,
                      row_counts: dict[str, int], path: str = "") -> dict[str, Any]:
        backup_id = new_id("backup")
        created_at = utcnow()
        self._conn.execute(
            "INSERT INTO backup_records (backup_id, db_hash, manifest_hash, schema_version, "
            "row_counts, path, created_at) VALUES (?,?,?,?,?,?,?)",
            (backup_id, db_hash, manifest_hash, int(schema_version),
             json.dumps(row_counts or {}), path[:500], created_at))
        self._conn.commit()
        return {"backup_id": backup_id, "db_hash": db_hash, "manifest_hash": manifest_hash,
                "schema_version": int(schema_version), "row_counts": row_counts or {},
                "path": path, "created_at": created_at}

    @_threadsafe
    def list_backups(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT backup_id, db_hash, manifest_hash, schema_version, row_counts, path, created_at "
            "FROM backup_records ORDER BY created_at DESC LIMIT ?",
            (max(1, min(500, int(limit))),)).fetchall()
        return [{"backup_id": r[0], "db_hash": r[1], "manifest_hash": r[2],
                 "schema_version": r[3], "row_counts": json.loads(r[4] or "{}"),
                 "path": r[5], "created_at": r[6]} for r in rows]

    def close(self) -> None:
        with self._sql_lock:
            try:
                self._conn.close()
            except Exception:
                pass
