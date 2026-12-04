"""Persistent identity and continuity (ADR-065, Agent 7).

Operational identity is a durable, hash-chained RECORD of one instance:
manifest + continuity chain + migration ledger + backups. It is not a
claim about consciousness or metaphysical identity, and it never
self-replicates. See ``docs/agent7-persistent-identity-continuity.md``.
"""

from arion.identity.backup import BackupManager
from arion.identity.continuity import (
    ContinuityManager, IntegrityReport, RecoveryReport)
from arion.identity.manifest import (
    CURRENT_SCHEMA_VERSION, IdentityManifest, canonical_hash,
    hash_behavioral, hash_catalog, hash_policy, verify_manifest)
from arion.identity.migration import MigrationError, Migrator
from arion.identity.store import IdentityStore

__all__ = [
    "BackupManager", "CURRENT_SCHEMA_VERSION", "ContinuityManager",
    "IdentityManifest", "IdentityStore", "IntegrityReport", "MigrationError",
    "Migrator", "RecoveryReport", "canonical_hash", "hash_behavioral",
    "hash_catalog", "hash_policy", "verify_manifest",
]
