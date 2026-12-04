"""Migration + backup tests (ADR-065 §8, §10, Agent 7)."""

from __future__ import annotations

import pytest

from arion.identity.backup import BackupManager
from arion.identity.migration import MigrationError, Migrator
from arion.identity.store import IdentityStore


@pytest.fixture
def store(tmp_path):
    return IdentityStore(str(tmp_path / "identity.db"))


def test_migration_applies_in_order(store):
    migrator = Migrator(store)
    migrator.register(1, "create demo table", lambda conn: conn.execute(
        "CREATE TABLE IF NOT EXISTS demo (id TEXT PRIMARY KEY)"))
    migrator.register(2, "add demo column", lambda conn: conn.execute(
        "ALTER TABLE demo ADD COLUMN note TEXT"))
    applied = migrator.migrate()
    assert applied == [1, 2]
    assert store.applied_migrations() == [1, 2]


def test_migration_is_idempotent(store):
    migrator = Migrator(store)
    migrator.register(1, "create demo table", lambda conn: conn.execute(
        "CREATE TABLE IF NOT EXISTS demo (id TEXT PRIMARY KEY)"))
    assert migrator.migrate() == [1]
    assert migrator.migrate() == []  # nothing pending


def test_migration_downgrade_refused(store):
    migrator = Migrator(store)
    migrator.register(1, "v1", lambda conn: None)
    migrator.register(2, "v2", lambda conn: None)
    migrator.migrate()
    with pytest.raises(MigrationError, match="downgrade refused"):
        migrator.plan(target=1)


def test_migration_failure_rolls_back(store):
    migrator = Migrator(store)
    def bad(conn):
        conn.execute("CREATE TABLE IF NOT EXISTS demo (id TEXT PRIMARY KEY)")
        raise RuntimeError("simulated failure")
    migrator.register(1, "bad migration", bad)
    with pytest.raises(MigrationError, match="rolled back"):
        migrator.migrate()
    assert store.applied_migrations() == []


def test_migration_checksum_immutable(store):
    migrator = Migrator(store)
    migrator.register(1, "original description", lambda conn: None)
    migrator.migrate()
    # A different description for the same version must not verify.
    other = Migrator(store)
    other.register(1, "tampered description", lambda conn: None)
    ok, _why = other.verify()
    assert ok is False


def test_backup_create_and_verify(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    store.load_or_create_manifest(capability_names=["filesystem.read"])
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    assert record["db_hash"]
    ok, _why = backups.verify_backup(record["path"], record["db_hash"])
    assert ok is True


def test_backup_verify_detects_corruption(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    store.load_or_create_manifest()
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    # Corrupt the backup file.
    with open(record["path"], "ab") as handle:
        handle.write(b"corruption")
    ok, _why = backups.verify_backup(record["path"], record["db_hash"])
    assert ok is False


def test_restore_requires_confirm(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    store.load_or_create_manifest()
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    with pytest.raises(ValueError, match="confirm"):
        backups.restore_backup(record["path"], record["db_hash"], confirm=False)


def test_restore_roundtrip(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    manifest, _ = store.load_or_create_manifest()
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    result = backups.restore_backup(record["path"], record["db_hash"], confirm=True)
    assert result["restored_from"] == record["path"]
    # Identity survives restore (same instance).
    assert store.load_manifest().instance_id == manifest.instance_id
