"""Rehearsal: testing a repair in isolation before it touches live state.

The rehearsal harness copies the production database into a disposable
sandbox file, re-runs the SAME playbook code against the copy, verifies the
postcondition on the copy, and then discards the copy.  Three properties make
this a real test rather than a simulation:

1. **Same code path.**  ``shadow=True`` runs the playbook's real ``apply`` and
   ``verify`` against the copied database.  There is no "rehearsal-only"
   implementation that could drift from the live one.
2. **The live database is never opened for writing.**  The copy is made with
   SQLite's online backup API (a consistent snapshot even while writers are
   active), and the rehearsal opens the copy with its own connection.  The
   live file is only ever read.
3. **The copy is removed unconditionally**, and it lives in a directory that
   is NOT the production database's directory when one is configured.

What a rehearsal can and cannot prove:

* It proves the playbook is applicable to this exact durable state and that
  its postcondition holds immediately after application on a copy.
* It cannot prove the repair will stay effective (the fault may recur) - that
  is what verification, the cooldown and the breaker are for.
* It cannot prove anything about an external dependency.  Playbooks whose
  effect is external (retrying a delivery, starting a worker thread, touching
  the WAL of the live file) are **not rehearsable**: for them the harness
  records ``not_rehearsable`` and the executor falls back to the dry run.

A rehearsal never grants permission: a passing rehearsal is evidence for the
guard, not an authorization.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
from dataclasses import dataclass, field
from typing import Any

from arion.maintenance.models import bound_text
from arion.maintenance.playbooks import (
    ApplyResult,
    Playbook,
    RepairContext,
    VerificationResult,
)


#: Playbooks whose effect leaves the database copy and therefore cannot be
#: rehearsed on a copy (the live system is the only thing they can change).
NON_REHEARSABLE_PLAYBOOKS = frozenset({
    "PB-RETRY-DEAD-LETTER-DELIVERY",   # re-sends to an external receiver
    "PB-RESTART-NOTIFICATION-WORKER",  # starts a thread in this process
    "PB-CHECKPOINT-WAL",               # checkpoints the live WAL file
    "PB-LEARNING-CATCHUP",             # writes to the memory store
    "PB-EXPIRE-STALE-APPROVALS",       # needs a second engine bound to the copy
    "PB-ACKNOWLEDGE-RECOVERY",         # human-tier; never automatic
    "PB-PAUSE-GOAL",                   # human-tier; never automatic
})

MAX_REHEARSAL_SECONDS = 10.0


@dataclass(frozen=True)
class RehearsalResult:
    """What one isolated rehearsal observed."""

    performed: bool
    passed: bool
    reason: str
    applied: dict[str, Any] = field(default_factory=dict)
    verified: dict[str, Any] = field(default_factory=dict)
    error: str = ""
    duration_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "performed": self.performed,
            "passed": self.passed,
            "reason": bound_text(self.reason, 300),
            "applied": dict(self.applied),
            "verified": dict(self.verified),
            "error": bound_text(self.error, 300),
            "duration_ms": int(self.duration_ms),
        }


def _copy_database(source_path: str, target_path: str) -> None:
    """Consistent online snapshot of ``source_path`` into ``target_path``."""
    src = sqlite3.connect(f"file:{source_path}?mode=ro", uri=True, timeout=5)
    try:
        dst = sqlite3.connect(target_path, timeout=5)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


class RehearsalHarness:
    """Runs one playbook against a disposable copy of the live database."""

    def __init__(self, *, sandbox_root: str | None = None) -> None:
        self._sandbox_root = sandbox_root

    def rehearse(
        self,
        playbook: Playbook,
        ctx: RepairContext,
        *,
        store_factory: Any,
        engine_factory: Any | None = None,
    ) -> RehearsalResult:
        """Apply + verify ``playbook`` on a copy; never touches the live database.

        ``store_factory(db_path)`` must return a storage object bound to
        ``db_path`` (the copy).  ``engine_factory(storage)`` is optional and
        used only by playbooks that need the engine seam.
        """
        import time

        if playbook.apply is None:
            return RehearsalResult(
                False, False, "playbook has no executable form; nothing to rehearse")
        if playbook.playbook_id in NON_REHEARSABLE_PLAYBOOKS:
            return RehearsalResult(
                False, False,
                "playbook changes state outside the database copy; not rehearsable")
        if not ctx.db_path or not os.path.exists(ctx.db_path):
            return RehearsalResult(
                False, False, "no live database file to snapshot")

        started = time.monotonic()
        root = self._sandbox_root or tempfile.gettempdir()
        workdir = tempfile.mkdtemp(prefix="arion-rehearsal-", dir=root)
        copy_path = os.path.join(workdir, "rehearsal.sqlite3")
        storage = None
        engine = None
        try:
            _copy_database(ctx.db_path, copy_path)
            storage = store_factory(copy_path)
            engine = engine_factory(storage) if engine_factory is not None else None
            shadow = RepairContext(
                storage=storage,
                now=ctx.now,
                policy=ctx.policy,
                params=dict(ctx.params),
                engine=engine,
                memory=None,
                cognition=None,
                webhook_worker=None,
                webhook_config=ctx.webhook_config,
                db_path=copy_path,
                authorized_by=ctx.authorized_by,
                shadow=True,
            )
            applied: ApplyResult = playbook.invoke_apply(shadow)
            verified: VerificationResult = playbook.verify(shadow)
            passed = bool(verified.verified)
            reason = ("rehearsal applied and verified on an isolated copy"
                      if passed else
                      f"rehearsal applied but verification failed: {verified.reason}")
            return RehearsalResult(
                True, passed, reason,
                applied=applied.to_dict(), verified=verified.to_dict(),
                duration_ms=int((time.monotonic() - started) * 1000),
            )
        except Exception as exc:
            return RehearsalResult(
                True, False,
                "rehearsal raised before verification completed",
                error=f"{type(exc).__name__}: {bound_text(exc, 240)}",
                duration_ms=int((time.monotonic() - started) * 1000),
            )
        finally:
            for closeable in (engine, storage):
                close = getattr(closeable, "close", None)
                if callable(close):
                    try:
                        close()
                    except Exception:  # pragma: no cover - defensive
                        pass
            shutil.rmtree(workdir, ignore_errors=True)


def rehearsal_required(playbook: Playbook, policy: Any) -> bool:
    """Whether this playbook must pass an isolated rehearsal before applying."""
    if not getattr(policy, "require_rehearsal", True):
        return False
    if playbook.playbook_id in NON_REHEARSABLE_PLAYBOOKS:
        return False
    return playbook.apply is not None


__all__ = [
    "RehearsalHarness",
    "RehearsalResult",
    "rehearsal_required",
    "NON_REHEARSABLE_PLAYBOOKS",
    "MAX_REHEARSAL_SECONDS",
]
