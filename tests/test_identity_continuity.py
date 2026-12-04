"""Continuity + recovery tests (ADR-065 §5-6, Agent 7)."""

from __future__ import annotations

import pytest

from arion.identity.continuity import ContinuityManager
from arion.identity.store import IdentityStore
from arion.state.store import SQLiteStorage


@pytest.fixture
def identity_store(tmp_path):
    return IdentityStore(str(tmp_path / "identity.db"))


@pytest.fixture
def storage(tmp_path):
    return SQLiteStorage(str(tmp_path / "core.db"))


def test_first_boot_creates_manifest(identity_store, storage):
    manager = ContinuityManager(identity_store, storage=storage,
                                capability_names=["filesystem.read"])
    report = manager.startup_recovery()
    assert report.manifest_created is True
    assert report.instance_id
    assert report.integrity.status in ("pass", "warn")


def test_second_boot_reuses_manifest(identity_store, storage):
    manager = ContinuityManager(identity_store, storage=storage)
    first = manager.startup_recovery()
    second = manager.startup_recovery()
    assert second.manifest_created is False
    assert second.instance_id == first.instance_id
    assert second.boot_id != first.boot_id


def test_continuity_chain_valid(identity_store, storage):
    manager = ContinuityManager(identity_store, storage=storage)
    manager.startup_recovery()
    manager.startup_recovery()
    ok, why = identity_store.verify_chain()
    assert ok is True
    assert "2 records" in why or "valid" in why


def test_continuity_chain_detects_tampering(identity_store, storage):
    manager = ContinuityManager(identity_store, storage=storage)
    manager.startup_recovery()
    # Tamper with a stored record's detail.
    identity_store._conn.execute(
        "UPDATE continuity_records SET detail='{\"forged\": true}' LIMIT 1")
    identity_store._conn.commit()
    ok, why = identity_store.verify_chain()
    assert ok is False


def test_recovery_does_not_duplicate_tasks(identity_store, storage):
    from arion.state.models import Goal, Task, TaskStatus
    storage.save_goal(Goal(id="goal_1", description="summarize repository"))
    storage.save_task(Task(id="task_1", goal_id="goal_1",
                           description="summarize repository", status=TaskStatus.RUNNING))
    manager = ContinuityManager(identity_store, storage=storage)
    manager.startup_recovery()
    manager.startup_recovery()
    tasks = storage.list_tasks()
    assert len(tasks) == 1  # recovery minted no new tasks
    assert tasks[0].status == TaskStatus.RUNNING  # resumable, not resurrected


def test_model_change_preserves_identity(identity_store, storage):
    manager = ContinuityManager(identity_store, storage=storage)
    first = manager.startup_recovery()
    manager.record_model_change(provider="openai", model="gpt-x")
    manifest = identity_store.load_manifest()
    assert manifest.instance_id == first.instance_id
    ok, _why = identity_store.verify_chain()
    assert ok is True


def test_behavioral_change_updates_hash(identity_store, storage):
    manager = ContinuityManager(identity_store, storage=storage)
    manager.startup_recovery()
    before = identity_store.load_manifest().behavioral_hash
    manager.record_behavioral_change({"verbosity": "detailed"}, actor="tester")
    after = identity_store.load_manifest().behavioral_hash
    assert before != after


def test_integrity_report_shape(identity_store, storage):
    manager = ContinuityManager(identity_store, storage=storage)
    manager.startup_recovery()
    report = manager.verify_integrity()
    assert report.status in ("pass", "warn", "fail")
    assert "manifest" in report.checks
    assert "continuity_chain" in report.checks
