"""Restart recovery and continuity verification (ADR-065 §5-6, Agent 7).

Recovery is IDEMPOTENT and NON-DUPLICATING: it reconciles durable state
(leases, pending tasks, approvals, recoveries, locks) without minting
new goals or tasks. The algorithm:

  1. Load + verify the identity manifest (hash check, fail closed).
  2. Verify the continuity hash chain (gap/tamper detection).
  3. Check schema version (migrate if behind, refuse if ahead).
  4. Reconcile scheduler leases (stale RUNNING -> reclaimable; dead
     scheduler queues -> abandoned; live peers untouched).
  5. Reconcile goals/tasks (pending canonical task per goal is resumable;
     terminal rows are never resurrected).
  6. Record a boot + recovery continuity entry (hash-chained).

Corrupted state NEVER silently becomes the new baseline: verification
failures quarantine (record integrity failure, refuse to proceed with
writes until an operator restores from backup or acknowledges).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from arion.identity.manifest import CURRENT_SCHEMA_VERSION, verify_manifest
from arion.state.models import new_id, utcnow


@dataclass
class IntegrityReport:
    """Bounded integrity verification result (observational)."""

    status: str  # pass | fail | warn
    checks: dict[str, Any] = field(default_factory=dict)
    gaps: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utcnow)

    def to_dict(self) -> dict[str, Any]:
        return {"status": self.status, "checks": self.checks,
                "gaps": self.gaps, "created_at": self.created_at}


@dataclass
class RecoveryReport:
    """Bounded restart-recovery result (observational)."""

    boot_id: str
    instance_id: str
    manifest_created: bool
    integrity: IntegrityReport
    reconciled: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utcnow)

    def to_dict(self) -> dict[str, Any]:
        return {"boot_id": self.boot_id, "instance_id": self.instance_id,
                "manifest_created": self.manifest_created,
                "integrity": self.integrity.to_dict(),
                "reconciled": self.reconciled, "created_at": self.created_at}


class ContinuityManager:
    """Owns boot recovery + integrity verification for one instance."""

    def __init__(self, identity_store: Any, storage: Any | None = None,
                 events: Any | None = None,
                 behavioral_profile: dict[str, Any] | None = None,
                 capability_names: list[str] | None = None,
                 policy_summary: dict[str, Any] | None = None):
        self.identity_store = identity_store
        self.storage = storage
        self.events = events
        self.behavioral_profile = behavioral_profile or {}
        self.capability_names = capability_names or []
        self.policy_summary = policy_summary or {}

    def _emit(self, kind: str, detail: dict[str, Any]) -> None:
        if self.events is None:
            return
        try:
            from arion.observability.events import AuditEvent
            self.events.emit(AuditEvent(kind=kind, detail=detail))
        except Exception:
            pass

    # -- verification --------------------------------------------------- #

    def verify_integrity(self) -> IntegrityReport:
        """Run all integrity checks. Pure read-only (plus audit record)."""
        checks: dict[str, Any] = {}
        gaps: list[str] = []
        # 1. Manifest presence + hash.
        try:
            manifest = self.identity_store.load_manifest()
            if manifest is None:
                checks["manifest"] = "missing (first boot)"
                gaps.append("no identity manifest (expected on first boot only)")
            else:
                ok, why = verify_manifest(manifest)
                checks["manifest"] = "valid" if ok else f"invalid: {why}"
                if not ok:
                    gaps.append(f"manifest invalid: {why}")
                checks["schema_version"] = manifest.schema_version
                if manifest.schema_version > CURRENT_SCHEMA_VERSION:
                    gaps.append(
                        f"schema version {manifest.schema_version} newer than code "
                        f"{CURRENT_SCHEMA_VERSION} (fail closed)")
        except Exception as exc:
            checks["manifest"] = f"error: {type(exc).__name__}"
            gaps.append(f"manifest load failed: {type(exc).__name__}")
        # 2. Continuity chain.
        try:
            ok, why = self.identity_store.verify_chain()
            checks["continuity_chain"] = why
            if not ok:
                gaps.append(f"continuity chain: {why}")
        except Exception as exc:
            checks["continuity_chain"] = f"error: {type(exc).__name__}"
            gaps.append(f"continuity verification failed: {type(exc).__name__}")
        # 3. SQLite integrity (when storage exposes the connection).
        try:
            conn = getattr(self.storage, "_conn", None)
            if conn is not None:
                row = conn.execute("PRAGMA integrity_check").fetchone()
                result = str(row[0]) if row else "unknown"
                checks["sqlite_integrity"] = result
                if result != "ok":
                    gaps.append(f"sqlite integrity_check: {result}")
            else:
                checks["sqlite_integrity"] = "skipped (no storage connection)"
        except Exception as exc:
            checks["sqlite_integrity"] = f"error: {type(exc).__name__}"
            gaps.append(f"sqlite check failed: {type(exc).__name__}")
        # 4. Orphan detection (tasks referencing missing goals).
        try:
            if self.storage is not None and hasattr(self.storage, "list_tasks"):
                goals = {g.id for g in self.storage.list_goals()}
                orphans = [t.id for t in self.storage.list_tasks()
                           if t.goal_id not in goals]
                checks["orphan_tasks"] = len(orphans)
                if orphans:
                    gaps.append(f"{len(orphans)} orphan task(s): {orphans[:5]}")
        except Exception as exc:
            checks["orphan_tasks"] = f"error: {type(exc).__name__}"
        # Fail only on hard integrity violations (manifest/chain/sqlite/schema).
        # Orphans and missing-manifest-on-first-boot are warnings: they are
        # detectable gaps that must be reported, not quarantine triggers.
        manifest_val = str(checks.get("manifest", ""))
        chain_val = str(checks.get("continuity_chain", ""))
        sqlite_val = checks.get("sqlite_integrity")
        hard_fail = (
            manifest_val.startswith(("invalid", "error"))
            or "mismatch" in manifest_val
            or "mismatch" in chain_val
            or "gap" in chain_val.lower()
            or chain_val.startswith("error")
            or (sqlite_val not in ("ok", "skipped (no storage connection)", None)
                and not str(sqlite_val).startswith("skipped"))
            or any("newer than code" in gap for gap in gaps)
        )
        if hard_fail:
            status = "fail"
        elif gaps:
            status = "warn"
        else:
            status = "pass"
        report = IntegrityReport(status=status, checks=checks, gaps=gaps)
        try:
            self.identity_store.record_integrity_check(status, report.to_dict())
        except Exception:
            pass
        self._emit("identity.integrity.checked" if status != "fail"
                   else "identity.integrity.failed",
                   {"status": status, "gaps": gaps[:5]})
        return report

    # -- recovery ------------------------------------------------------- #

    def startup_recovery(self, reclaim: bool = True) -> RecoveryReport:
        """Idempotent restart recovery (never duplicates active work)."""
        boot_id = new_id("boot")
        manifest, created = self.identity_store.load_or_create_manifest(
            self.behavioral_profile, self.capability_names, self.policy_summary)
        if created:
            self._emit("identity.manifest.created", {
                "instance_id": manifest.instance_id,
                "manifest_hash": manifest.manifest_hash()[:16],
            })
        else:
            self._emit("identity.manifest.verified", {
                "instance_id": manifest.instance_id,
                "manifest_hash": manifest.manifest_hash()[:16],
            })
        integrity = self.verify_integrity()
        if integrity.status == "fail":
            # Quarantine: record the boot attempt but refuse to reconcile
            # writes. Corrupted state never becomes the new baseline.
            self.identity_store.append_continuity(
                "boot", manifest.instance_id,
                {"boot_id": boot_id, "recovery": "refused_quarantine",
                 "gaps": integrity.gaps[:5]}, boot_id=boot_id)
            raise ValueError(
                f"integrity verification failed; recovery refused (quarantine). "
                f"Gaps: {integrity.gaps[:3]}. Restore from backup or investigate "
                f"before restarting (fail closed)")
        reconciled: dict[str, Any] = {}
        if reclaim and self.storage is not None:
            # Scheduler lease reconciliation (ADR-026 semantics): stale
            # RUNNING leases are reclaimable; dead schedulers' QUEUED rows
            # are abandoned; live peers are never touched. Delegated to the
            # storage backend's reclaim_stale when available.
            try:
                reclaim_fn = getattr(self.storage, "reclaim_stale", None)
                if callable(reclaim_fn):
                    reclaimed = reclaim_fn(now=utcnow())
                    reconciled["scheduler_reclaimed"] = len(reclaimed or [])
                else:
                    reconciled["scheduler_reclaimed"] = 0
            except Exception as exc:
                reconciled["scheduler_reclaimed"] = f"error: {type(exc).__name__}"
            # Pending-task reconciliation is observational here: the
            # canonical pending task per goal (GoalManager.pending_task)
            # remains resumable; recovery mints NO new tasks/goals.
            try:
                tasks = self.storage.list_tasks()
                pending = [t for t in tasks if t.status.value not in ("completed", "failed")]
                reconciled["pending_tasks_resumable"] = len(pending)
            except Exception as exc:
                reconciled["pending_tasks_resumable"] = f"error: {type(exc).__name__}"
        record = self.identity_store.append_continuity(
            "boot", manifest.instance_id,
            {"boot_id": boot_id, "manifest_created": created,
             "integrity": integrity.status, "reconciled": reconciled},
            boot_id=boot_id)
        # Advance the manifest continuity head (hash-chained anchor).
        manifest.continuity_head = record["record_hash"]
        self.identity_store.save_manifest(manifest)
        self._emit("identity.boot.recorded", {
            "boot_id": boot_id, "instance_id": manifest.instance_id,
            "record_hash": record["record_hash"][:16],
        })
        self._emit("identity.recovery.completed", {
            "boot_id": boot_id, "reconciled": reconciled,
        })
        return RecoveryReport(boot_id=boot_id, instance_id=manifest.instance_id,
                              manifest_created=created, integrity=integrity,
                              reconciled=reconciled)

    def record_model_change(self, provider: str | None, model: str | None) -> dict[str, Any]:
        """Record a model/provider change as a continuity event.

        Model identity is INFORMATIONAL: changing models never changes
        operational identity (behavioral profile is model-independent).
        """
        manifest = self.identity_store.load_manifest()
        if manifest is None:
            raise ValueError("no identity manifest (fail closed)")
        record = self.identity_store.append_continuity(
            "model_change", manifest.instance_id,
            {"provider": provider, "model": model,
             "note": "model identity is informational; behavioral profile unchanged"})
        manifest.continuity_head = record["record_hash"]
        self.identity_store.save_manifest(manifest)
        return record

    def record_behavioral_change(self, profile: dict[str, Any],
                                 actor: str = "operator") -> dict[str, Any]:
        """Record a behavioral-profile change (user-sourced only)."""
        from arion.identity.manifest import hash_behavioral
        manifest = self.identity_store.load_manifest()
        if manifest is None:
            raise ValueError("no identity manifest (fail closed)")
        manifest.behavioral_hash = hash_behavioral(profile)
        record = self.identity_store.append_continuity(
            "behavioral_change", manifest.instance_id,
            {"actor": actor, "behavioral_hash": manifest.behavioral_hash[:16]})
        manifest.continuity_head = record["record_hash"]
        self.identity_store.save_manifest(manifest)
        return record
