"""Durable identity manifest (ADR-065 §4, Agent 7).

Operational identity is a RECORD, not a metaphysical claim. The manifest
is the stable, hash-chained description of one Arion instance:

  instance_id      - stable UUID minted once, never regenerated
  manifest_version - manifest schema version (migration target)
  schema_version   - database schema version the manifest was written under
  behavioral_hash  - hash of the behavioral profile (model-independent)
  capability_hash  - hash of the registered capability catalog
  policy_hash      - hash of the authorization policy configuration
  continuity_head  - hash-chain head over boot/recovery records
  parent_instance  - previous instance id after a migration/restore (or None)

The manifest hash (SHA-256 over canonical JSON) is the integrity anchor:
any silent mutation of identity fields breaks verification. The manifest
never contains secrets, prompts, or file contents.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from arion.state.models import new_id, utcnow

MANIFEST_VERSION = 1
CURRENT_SCHEMA_VERSION = 1


def canonical_hash(payload: dict[str, Any]) -> str:
    """SHA-256 over canonical JSON (sorted keys, compact separators)."""
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def hash_catalog(names: list[str]) -> str:
    return canonical_hash({"capabilities": sorted(names)})


def hash_policy(policy_summary: dict[str, Any]) -> str:
    return canonical_hash({"policy": policy_summary})


def hash_behavioral(profile: dict[str, Any]) -> str:
    return canonical_hash({"profile": profile})


@dataclass
class IdentityManifest:
    """The durable operational identity of one Arion instance."""

    instance_id: str
    manifest_version: int = MANIFEST_VERSION
    schema_version: int = CURRENT_SCHEMA_VERSION
    behavioral_hash: str = ""
    capability_hash: str = ""
    policy_hash: str = ""
    continuity_head: str = "genesis"
    parent_instance_id: str | None = None
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        if not self.instance_id or not str(self.instance_id).strip():
            raise ValueError("instance_id must be non-empty")
        if self.manifest_version < 1:
            raise ValueError("manifest_version must be >= 1")
        if self.schema_version < 1:
            raise ValueError("schema_version must be >= 1")
        for name in ("behavioral_hash", "capability_hash", "policy_hash"):
            value = getattr(self, name)
            if value and (len(value) != 64 or any(c not in "0123456789abcdef" for c in value)):
                raise ValueError(f"{name} must be a SHA-256 hex digest or empty")

    def identity_payload(self) -> dict[str, Any]:
        """The hash-covered identity fields (excludes timestamps)."""
        return {
            "instance_id": self.instance_id,
            "manifest_version": self.manifest_version,
            "schema_version": self.schema_version,
            "behavioral_hash": self.behavioral_hash,
            "capability_hash": self.capability_hash,
            "policy_hash": self.policy_hash,
            "continuity_head": self.continuity_head,
            "parent_instance_id": self.parent_instance_id,
        }

    def manifest_hash(self) -> str:
        return canonical_hash(self.identity_payload())

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.identity_payload(),
            "manifest_hash": self.manifest_hash(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "IdentityManifest":
        return cls(
            instance_id=d["instance_id"],
            manifest_version=int(d.get("manifest_version", MANIFEST_VERSION)),
            schema_version=int(d.get("schema_version", CURRENT_SCHEMA_VERSION)),
            behavioral_hash=d.get("behavioral_hash", ""),
            capability_hash=d.get("capability_hash", ""),
            policy_hash=d.get("policy_hash", ""),
            continuity_head=d.get("continuity_head", "genesis"),
            parent_instance_id=d.get("parent_instance_id"),
            created_at=d.get("created_at", utcnow()),
            updated_at=d.get("updated_at", utcnow()),
        )

    @classmethod
    def create(cls, behavioral_profile: dict[str, Any] | None = None,
               capability_names: list[str] | None = None,
               policy_summary: dict[str, Any] | None = None,
               parent_instance_id: str | None = None) -> "IdentityManifest":
        return cls(
            instance_id=new_id("arion"),
            behavioral_hash=hash_behavioral(behavioral_profile or {}),
            capability_hash=hash_catalog(capability_names or []),
            policy_hash=hash_policy(policy_summary or {}),
            parent_instance_id=parent_instance_id,
        )


def verify_manifest(manifest: IdentityManifest, expected_hash: str | None = None) -> tuple[bool, str]:
    """Verify a manifest's self-hash (and optionally an expected hash)."""
    actual = manifest.manifest_hash()
    if expected_hash is not None and actual != expected_hash:
        return (False, f"manifest hash mismatch: expected {expected_hash[:12]}..., got {actual[:12]}...")
    return (True, "manifest hash valid")
