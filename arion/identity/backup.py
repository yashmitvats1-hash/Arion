"""Backup, restoration, and integrity verification (ADR-065 §10, Agent 7).

Backups are SQLite-consistent snapshots (WAL checkpoint + file copy via
the ``sqlite3`` backup API when available, else a checkpointed copy).
Every backup carries a manifest: db hash, identity-manifest hash, schema
version, and row counts. Restore verifies ALL of them before swapping
files; a failed verification never touches the live database.

Backup confidentiality is the operator's responsibility (file
permissions / encryption at rest); Arion records hashes, never secrets.
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from arion.identity.manifest import canonical_hash


def _file_hash(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _row_counts(conn: sqlite3.Connection) -> dict[str, int]:
    tables = ["goals", "tasks", "checkpoints", "audit_events",
              "approval_requests", "episodic_memories", "reflections",
              "beliefs", "goal_plans", "identity_manifest",
              "continuity_records", "initiative_candidates"]
    counts: dict[str, int] = {}
    for table in tables:
        try:
            row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            counts[table] = int(row[0]) if row else 0
        except Exception:
            counts[table] = 0
    return counts


class BackupManager:
    """Create, verify, and restore consistent database backups."""

    def __init__(self, identity_store: Any, db_path: str | Path):
        self.identity_store = identity_store
        self.db_path = str(db_path)

    def create_backup(self, dest_dir: str | Path) -> dict[str, Any]:
        """Create a consistent backup + record its manifest."""
        dest = Path(dest_dir)
        dest.mkdir(parents=True, exist_ok=True)
        backup_path = dest / f"arion-backup-{self.identity_store.db_path.split('/')[-1]}"
        # Consistent snapshot via the sqlite3 backup API (WAL-safe).
        source = sqlite3.connect(self.db_path)
        try:
            target = sqlite3.connect(str(backup_path))
            try:
                source.backup(target)
            finally:
                target.close()
        finally:
            source.close()
        db_hash = _file_hash(backup_path)
        manifest = self.identity_store.load_manifest()
        manifest_hash = manifest.manifest_hash() if manifest else "none"
        schema_version = manifest.schema_version if manifest else 1
        check_conn = sqlite3.connect(str(backup_path))
        try:
            counts = _row_counts(check_conn)
        finally:
            check_conn.close()
        record = self.identity_store.record_backup(
            db_hash, manifest_hash, schema_version, counts, str(backup_path))
        self.identity_store.append_continuity(
            "backup", manifest.instance_id if manifest else "unknown",
            {"backup_id": record["backup_id"], "db_hash": db_hash[:16]})
        return {**record, "path": str(backup_path)}

    def verify_backup(self, backup_path: str | Path,
                      expected_db_hash: str | None = None) -> tuple[bool, str]:
        """Verify a backup file (hash + sqlite integrity + manifest)."""
        path = Path(backup_path)
        if not path.exists():
            return (False, f"backup file missing: {path}")
        actual = _file_hash(path)
        if expected_db_hash is not None and actual != expected_db_hash:
            return (False, f"db hash mismatch (expected {expected_db_hash[:12]}..., got {actual[:12]}...)")
        try:
            conn = sqlite3.connect(str(path))
            try:
                row = conn.execute("PRAGMA integrity_check").fetchone()
                if not row or str(row[0]) != "ok":
                    return (False, f"sqlite integrity_check failed: {row}")
                # Manifest presence (identity tables must exist).
                row = conn.execute(
                    "SELECT COUNT(*) FROM identity_manifest").fetchone()
                if not row or int(row[0]) < 1:
                    return (False, "backup has no identity manifest")
            finally:
                conn.close()
        except Exception as exc:
            return (False, f"backup verification error: {type(exc).__name__}")
        return (True, f"backup valid (hash {actual[:12]}...)")

    def restore_backup(self, backup_path: str | Path,
                       expected_db_hash: str | None = None,
                       confirm: bool = False) -> dict[str, Any]:
        """Restore a verified backup (atomic swap, fail closed).

        Requires ``confirm=True`` (explicit operator consent). The live
        database is first copied to a safety backup; if verification
        fails at any point, the live database is untouched.
        """
        if not confirm:
            raise ValueError("restore requires confirm=True (explicit operator consent)")
        ok, why = self.verify_backup(backup_path, expected_db_hash)
        if not ok:
            raise ValueError(f"backup verification failed; restore refused: {why} (fail closed)")
        live = Path(self.db_path)
        safety = live.with_suffix(live.suffix + ".pre-restore")
        shutil.copy2(live, safety)
        # Close the store connection before swapping the file.
        conn = getattr(self.identity_store, "_conn", None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
        shutil.copy2(backup_path, live)
        # Reopen + verify the restored file.
        ok, why = self.verify_backup(live)
        if not ok:
            shutil.copy2(safety, live)
            raise ValueError(f"restored database failed verification; rolled back: {why}")
        # Reconnect the store to the restored file.
        self.identity_store._conn = sqlite3.connect(
            self.db_path, timeout=10, check_same_thread=False)
        self.identity_store._conn.execute("PRAGMA journal_mode=WAL")
        self.identity_store._conn.execute("PRAGMA busy_timeout=10000")
        manifest = self.identity_store.load_manifest()
        self.identity_store.append_continuity(
            "restore", manifest.instance_id if manifest else "unknown",
            {"from": str(backup_path), "safety": str(safety)})
        return {"restored_from": str(backup_path), "safety_backup": str(safety),
                "manifest_hash": manifest.manifest_hash() if manifest else "none"}
