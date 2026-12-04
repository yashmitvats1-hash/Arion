"""Versioned state migration (ADR-065 §8, Agent 7).

Migrations are ordered, transactional, idempotent, and fail closed:
  - Each migration has a version, description, checksum, and an
    ``up(conn)`` callable that must be safe to re-run (IF NOT EXISTS /
    INSERT OR IGNORE semantics).
  - The migrator applies only versions > current, in order, recording
    each in ``schema_migrations`` AFTER its transaction commits.
  - A database NEWER than the code is refused (fail closed): never
    downgrade automatically.
  - A checksum mismatch on an already-applied version is refused:
    applied migrations are immutable history.
"""

from __future__ import annotations

import hashlib
from typing import Any, Callable

from arion.identity.manifest import canonical_hash


class MigrationError(ValueError):
    """Migration failure (fail closed)."""


class Migrator:
    """Ordered, idempotent migration runner over a store connection."""

    def __init__(self, identity_store: Any):
        self.identity_store = identity_store
        self._migrations: dict[int, tuple[str, Callable[[Any], None]]] = {}

    def register(self, version: int, description: str,
                 up: Callable[[Any], None]) -> None:
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise MigrationError(f"migration version must be a positive int (got {version!r})")
        if version in self._migrations:
            raise MigrationError(f"migration version {version} already registered")
        if not description.strip():
            raise MigrationError("migration description must be non-empty")
        if not callable(up):
            raise MigrationError("migration up must be callable")
        self._migrations[version] = (description, up)

    def _checksum(self, version: int, description: str) -> str:
        return canonical_hash({"version": version, "description": description})

    def current_version(self) -> int:
        applied = self.identity_store.applied_migrations()
        return max(applied) if applied else 0

    def plan(self, target: int | None = None) -> list[int]:
        """Versions that WOULD be applied (dry-run, no writes)."""
        current = self.current_version()
        target = target if target is not None else (max(self._migrations) if self._migrations else current)
        if target < current:
            raise MigrationError(
                f"target version {target} is behind current {current} "
                "(downgrade refused; fail closed)")
        return [v for v in sorted(self._migrations) if current < v <= target]

    def migrate(self, target: int | None = None) -> list[int]:
        """Apply pending migrations in order. Returns applied versions."""
        pending = self.plan(target)
        conn = getattr(self.identity_store, "_conn", None)
        if conn is None:
            raise MigrationError("identity store has no connection (fail closed)")
        applied_now: list[int] = []
        for version in pending:
            description, up = self._migrations[version]
            checksum = self._checksum(version, description)
            # Immutability: an applied version's checksum must match.
            stored = self.identity_store.migration_checksum(version)
            if stored is not None and stored != checksum:
                raise MigrationError(
                    f"migration {version} checksum mismatch (applied history is "
                    "immutable; fail closed)")
            try:
                up(conn)
                conn.commit()
            except Exception as exc:
                try:
                    conn.rollback()
                except Exception:
                    pass
                raise MigrationError(
                    f"migration {version} failed: {type(exc).__name__}: {exc} "
                    "(rolled back; fail closed)") from exc
            self.identity_store.record_migration(version, description, checksum)
            applied_now.append(version)
        return applied_now

    def verify(self) -> tuple[bool, str]:
        """Verify applied migrations match registered checksums."""
        for version in self.identity_store.applied_migrations():
            if version not in self._migrations:
                continue  # applied by older code; nothing to verify against
            description, _up = self._migrations[version]
            stored = self.identity_store.migration_checksum(version)
            if stored != self._checksum(version, description):
                return (False, f"migration {version} checksum mismatch")
        return (True, "all applied migrations verified")
