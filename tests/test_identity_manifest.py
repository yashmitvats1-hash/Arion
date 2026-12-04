"""Identity manifest tests (ADR-065 §4, Agent 7)."""

from __future__ import annotations

import pytest

from arion.identity.manifest import (
    IdentityManifest, canonical_hash, hash_behavioral, hash_catalog,
    hash_policy, verify_manifest)
from arion.identity.store import IdentityStore


@pytest.fixture
def store(tmp_path):
    return IdentityStore(str(tmp_path / "identity.db"))


def test_manifest_create_and_verify():
    manifest = IdentityManifest.create(
        behavioral_profile={"verbosity": "concise"},
        capability_names=["filesystem.read", "git.log"],
        policy_summary={"allowed_scopes": ["filesystem:read"]})
    ok, _why = verify_manifest(manifest)
    assert ok is True
    assert len(manifest.manifest_hash()) == 64


def test_manifest_hash_detects_tampering():
    manifest = IdentityManifest.create(capability_names=["filesystem.read"])
    original = manifest.manifest_hash()
    manifest.capability_hash = hash_catalog(["filesystem.write"])
    assert manifest.manifest_hash() != original


def test_manifest_store_roundtrip(store):
    manifest, created = store.load_or_create_manifest(
        behavioral_profile={"verbosity": "concise"},
        capability_names=["filesystem.read"])
    assert created is True
    loaded, created2 = store.load_or_create_manifest()
    assert created2 is False
    assert loaded.instance_id == manifest.instance_id
    assert loaded.manifest_hash() == manifest.manifest_hash()


def test_manifest_instance_id_immutable(store):
    manifest, _ = store.load_or_create_manifest()
    other = IdentityManifest.create()
    with pytest.raises(ValueError, match="instance_id mismatch"):
        store.save_manifest(other)


def test_manifest_tampered_row_fails_closed(store):
    store.load_or_create_manifest()
    # Simulate silent corruption: valid-format but wrong hash value.
    store._conn.execute("UPDATE identity_manifest SET behavioral_hash=?", ("0" * 64,))
    store._conn.commit()
    with pytest.raises(ValueError, match="hash mismatch"):
        store.load_manifest()


def test_hash_helpers_are_stable():
    assert hash_catalog(["b", "a"]) == hash_catalog(["a", "b"])  # order-independent
    assert hash_behavioral({"a": 1}) == hash_behavioral({"a": 1})
    assert hash_policy({"x": 1}) != hash_policy({"x": 2})
    assert canonical_hash({"b": 1, "a": 2}) == canonical_hash({"a": 2, "b": 1})


def test_manifest_rejects_bad_hash():
    with pytest.raises(ValueError, match="SHA-256"):
        IdentityManifest(instance_id="arion_x", behavioral_hash="not-a-hash")
