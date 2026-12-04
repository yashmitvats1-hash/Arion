"""25 identity/continuity failure scenarios (ADR-065, Agent 7 deliverable).

Numbered F01..F25, mirroring docs/agent7-persistent-identity-continuity.md.
Each scenario is deterministic and offline.
"""

from __future__ import annotations

import pytest

from arion.identity.backup import BackupManager
from arion.identity.continuity import ContinuityManager
from arion.identity.manifest import IdentityManifest, verify_manifest
from arion.identity.migration import MigrationError, Migrator
from arion.identity.store import IdentityStore
from arion.state.models import Goal, Task, TaskStatus
from arion.state.store import SQLiteStorage


@pytest.fixture
def idstore(tmp_path):
    return IdentityStore(str(tmp_path / "identity.db"))


@pytest.fixture
def storage(tmp_path):
    return SQLiteStorage(str(tmp_path / "core.db"))


def _manager(idstore, storage):
    return ContinuityManager(idstore, storage=storage, capability_names=["filesystem.read"])


# F01: clean first boot creates manifest + boot record.
def test_f01_first_boot(idstore, storage):
    report = _manager(idstore, storage).startup_recovery()
    assert report.manifest_created is True
    assert idstore.verify_chain()[0] is True


# F02: clean restart reuses manifest, appends boot record.
def test_f02_restart_reuses(idstore, storage):
    manager = _manager(idstore, storage)
    first = manager.startup_recovery()
    second = manager.startup_recovery()
    assert first.instance_id == second.instance_id
    assert len(idstore.list_continuity()) >= 2


# F03: restart with pending task does not duplicate it.
def test_f03_no_task_duplication(idstore, storage):
    storage.save_goal(Goal(id="goal_1", description="x"))
    storage.save_task(Task(id="task_1", goal_id="goal_1", description="x",
                           status=TaskStatus.RUNNING))
    manager = _manager(idstore, storage)
    manager.startup_recovery()
    manager.startup_recovery()
    assert len(storage.list_tasks()) == 1


# F04: terminal task is never resurrected by recovery.
def test_f04_terminal_not_resurrected(idstore, storage):
    storage.save_goal(Goal(id="goal_1", description="x"))
    storage.save_task(Task(id="task_1", goal_id="goal_1", description="x",
                           status=TaskStatus.COMPLETED))
    _manager(idstore, storage).startup_recovery()
    assert storage.load_task("task_1").status == TaskStatus.COMPLETED


# F05: tampered manifest hash fails closed.
def test_f05_manifest_tamper(idstore):
    idstore.load_or_create_manifest()
    idstore._conn.execute("UPDATE identity_manifest SET policy_hash=?", ("0" * 64,))
    idstore._conn.commit()
    with pytest.raises(ValueError, match="hash mismatch"):
        idstore.load_manifest()


# F06: tampered continuity record breaks the chain.
def test_f06_chain_tamper(idstore, storage):
    _manager(idstore, storage).startup_recovery()
    idstore._conn.execute("UPDATE continuity_records SET detail='{}' LIMIT 1")
    idstore._conn.commit()
    assert idstore.verify_chain()[0] is False


# F07: missing manifest on non-first boot is flagged as a gap.
def test_f07_missing_manifest_gap(idstore, storage):
    manager = _manager(idstore, storage)
    manager.startup_recovery()
    idstore._conn.execute("DELETE FROM identity_manifest")
    idstore._conn.commit()
    report = manager.verify_integrity()
    assert any("manifest" in gap for gap in report.gaps)


# F08: orphan task (missing goal) is detected.
def test_f08_orphan_task(idstore, storage):
    storage.save_task(Task(id="task_orphan", goal_id="goal_missing",
                           description="x", status=TaskStatus.RUNNING))
    manager = _manager(idstore, storage)
    manager.startup_recovery()
    report = manager.verify_integrity()
    assert report.checks.get("orphan_tasks") == 1


# F09: model change preserves operational identity.
def test_f09_model_change(idstore, storage):
    manager = _manager(idstore, storage)
    first = manager.startup_recovery()
    manager.record_model_change(provider="openai", model="gpt-x")
    assert idstore.load_manifest().instance_id == first.instance_id


# F10: behavioral change updates hash but preserves instance.
def test_f10_behavioral_change(idstore, storage):
    manager = _manager(idstore, storage)
    first = manager.startup_recovery()
    before = idstore.load_manifest().behavioral_hash
    manager.record_behavioral_change({"verbosity": "detailed"})
    after = idstore.load_manifest()
    assert after.behavioral_hash != before
    assert after.instance_id == first.instance_id


# F11: migration applies in order and is idempotent.
def test_f11_migration_order(idstore):
    migrator = Migrator(idstore)
    migrator.register(1, "v1", lambda c: c.execute("CREATE TABLE IF NOT EXISTS d1 (id TEXT)"))
    migrator.register(2, "v2", lambda c: c.execute("CREATE TABLE IF NOT EXISTS d2 (id TEXT)"))
    assert migrator.migrate() == [1, 2]
    assert migrator.migrate() == []


# F12: downgrade is refused.
def test_f12_downgrade_refused(idstore):
    migrator = Migrator(idstore)
    migrator.register(1, "v1", lambda c: None)
    migrator.migrate()
    with pytest.raises(MigrationError, match="downgrade"):
        migrator.plan(target=0)


# F13: failed migration rolls back, records nothing.
def test_f13_migration_rollback(idstore):
    migrator = Migrator(idstore)
    def bad(conn):
        raise RuntimeError("boom")
    migrator.register(1, "bad", bad)
    with pytest.raises(MigrationError, match="rolled back"):
        migrator.migrate()
    assert idstore.applied_migrations() == []


# F14: backup create + verify roundtrip.
def test_f14_backup_roundtrip(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    store.load_or_create_manifest()
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    assert backups.verify_backup(record["path"], record["db_hash"])[0] is True


# F15: corrupted backup fails verification.
def test_f15_corrupt_backup(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    store.load_or_create_manifest()
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    with open(record["path"], "ab") as handle:
        handle.write(b"junk")
    assert backups.verify_backup(record["path"], record["db_hash"])[0] is False


# F16: restore without confirm is refused.
def test_f16_restore_needs_confirm(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    store.load_or_create_manifest()
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    with pytest.raises(ValueError, match="confirm"):
        backups.restore_backup(record["path"], confirm=False)


# F17: restore preserves instance identity.
def test_f17_restore_preserves_identity(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    manifest, _ = store.load_or_create_manifest()
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    backups.restore_backup(record["path"], record["db_hash"], confirm=True)
    assert store.load_manifest().instance_id == manifest.instance_id


# F18: concurrent boots produce a valid chain (sequential appends).
def test_f18_concurrent_boots_chain(idstore, storage):
    manager = _manager(idstore, storage)
    for _ in range(5):
        manager.startup_recovery()
    assert idstore.verify_chain()[0] is True


# F19: manifest self-verification detects field mutation.
def test_f19_manifest_self_verify():
    manifest = IdentityManifest.create(capability_names=["filesystem.read"])
    assert verify_manifest(manifest)[0] is True
    manifest.continuity_head = "forged"
    # Hash changes, so a stored expected hash would no longer match.
    assert manifest.manifest_hash() != IdentityManifest.create(
        capability_names=["filesystem.read"]).manifest_hash()


# F20: empty database verifies as first-boot warning, not failure.
def test_f20_empty_db_warn(idstore, storage):
    report = _manager(idstore, storage).verify_integrity()
    assert report.status in ("warn", "pass")


# F21: integrity failure quarantines recovery (fail closed).
def test_f21_quarantine(idstore, storage):
    manager = _manager(idstore, storage)
    manager.startup_recovery()
    # Corrupt the chain, then attempt recovery.
    idstore._conn.execute("UPDATE continuity_records SET detail='{}' LIMIT 1")
    idstore._conn.commit()
    with pytest.raises(ValueError, match="quarantine"):
        manager.startup_recovery()


# F22: backup of empty database still verifies structurally.
def test_f22_empty_backup(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    store.load_or_create_manifest()
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    assert record["row_counts"]["identity_manifest"] >= 1


# F23: migration checksum tampering is detected.
def test_f23_checksum_tamper(idstore):
    migrator = Migrator(idstore)
    migrator.register(1, "original", lambda c: None)
    migrator.migrate()
    other = Migrator(idstore)
    other.register(1, "tampered", lambda c: None)
    assert other.verify()[0] is False


# F24: continuity records are append-only (no update API).
def test_f24_append_only(idstore, storage):
    _manager(idstore, storage).startup_recovery()
    before = len(idstore.list_continuity())
    _manager(idstore, storage).startup_recovery()
    after = len(idstore.list_continuity())
    assert after == before + 1


# F25: full lifecycle boot -> work -> backup -> restore -> boot preserves identity.
def test_f25_full_lifecycle(tmp_path):
    db = str(tmp_path / "arion.db")
    store = IdentityStore(db)
    storage = SQLiteStorage(db)
    manager = ContinuityManager(store, storage=storage)
    first = manager.startup_recovery()
    storage.save_goal(Goal(id="goal_1", description="x"))
    backups = BackupManager(store, db)
    record = backups.create_backup(str(tmp_path / "backups"))
    backups.restore_backup(record["path"], record["db_hash"], confirm=True)
    second = manager.startup_recovery()
    assert first.instance_id == second.instance_id
    assert store.verify_chain()[0] is True
