"""Durable maintenance store: incidents, repairs, authorizations, budgets, breakers.

The store owns five tables in the SAME SQLite file as the rest of Arion's
state (the convention used by the memory and cognition stores).  It is a
coordination/journal substrate for the maintenance subsystem and nothing else:

* ``maintenance_incidents`` / ``maintenance_repairs`` / ``maintenance_authorizations``
  are a JOURNAL.  A row here never grants permission, never executes anything
  and never overrides the live authorization layer.  The supervisor
  re-derives every decision from live probes plus the operator policy; a forged
  or stale row can at most cause a refusal.
* ``maintenance_budgets`` / ``maintenance_breakers`` are LOOP CONTAINMENT.  They
  are durable on purpose: a crash or restart must not reset the attempt
  budget, the cooldown or an open circuit breaker, or a crash-looping repair
  would regain a fresh budget on every restart.

Every conditional transition runs inside ``BEGIN IMMEDIATE`` with an expected
state predicate, so concurrent processes produce exactly one winner and a
stale snapshot can never reverse a committed decision (the discipline used by
ADR-038 approvals, ADR-043 recovery acknowledgement and ADR-042 scheduler
leases).
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

from arion.maintenance.models import (
    AUTHORIZATION_TRANSITIONS,
    REPAIR_TRANSITIONS,
    REPAIR_TERMINAL_STATES,
    AuthorizationStatus,
    BlastRadius,
    BreakerState,
    FaultClass,
    Incident,
    IncidentStatus,
    MaintenanceAuthorization,
    MaintenanceError,
    MaintenanceStateError,
    RepairRecord,
    RepairState,
    RepairTier,
    Reversibility,
    Severity,
    SignalKind,
    Temporal,
    canonical_json,
    new_authorization_id,
    new_incident_id,
    new_repair_id,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS maintenance_incidents (
    incident_id        TEXT PRIMARY KEY,
    incident_key       TEXT NOT NULL,
    signature          TEXT NOT NULL,
    detector_id        TEXT NOT NULL,
    kind               TEXT NOT NULL,
    severity           TEXT NOT NULL,
    status             TEXT NOT NULL,
    summary            TEXT NOT NULL,
    subject_kind       TEXT NOT NULL DEFAULT '',
    subject_id         TEXT NOT NULL DEFAULT '',
    fault_class        TEXT,
    temporal           TEXT,
    blast_radius       TEXT,
    confidence         REAL,
    rationale          TEXT NOT NULL DEFAULT '[]',
    evidence_digest    TEXT NOT NULL DEFAULT '',
    evidence           TEXT NOT NULL DEFAULT '{}',
    observation_count  INTEGER NOT NULL DEFAULT 1,
    consecutive_count  INTEGER NOT NULL DEFAULT 1,
    first_seen_at      TEXT NOT NULL,
    last_seen_at       TEXT NOT NULL,
    resolved_at        TEXT,
    resolution_reason  TEXT NOT NULL DEFAULT '',
    last_repair_id     TEXT,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_maint_incident_open
    ON maintenance_incidents(incident_key) WHERE status='open';
CREATE INDEX IF NOT EXISTS idx_maint_incident_signature
    ON maintenance_incidents(signature, status);
CREATE INDEX IF NOT EXISTS idx_maint_incident_status
    ON maintenance_incidents(status, last_seen_at);

CREATE TABLE IF NOT EXISTS maintenance_repairs (
    repair_id           TEXT PRIMARY KEY,
    incident_id         TEXT NOT NULL,
    playbook_id         TEXT NOT NULL,
    tier                TEXT NOT NULL,
    state               TEXT NOT NULL,
    params              TEXT NOT NULL DEFAULT '{}',
    params_fingerprint  TEXT NOT NULL DEFAULT '',
    hypothesis_id       TEXT,
    dry_run             TEXT NOT NULL DEFAULT '{}',
    rehearsal           TEXT NOT NULL DEFAULT '{}',
    pre_state           TEXT NOT NULL DEFAULT '{}',
    post_state          TEXT NOT NULL DEFAULT '{}',
    undo                TEXT NOT NULL DEFAULT '{}',
    authorization_id    TEXT,
    authorized_by       TEXT,
    error               TEXT NOT NULL DEFAULT '',
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    applied_at          TEXT,
    completed_at        TEXT
);
CREATE INDEX IF NOT EXISTS idx_maint_repairs_incident
    ON maintenance_repairs(incident_id, state);
CREATE INDEX IF NOT EXISTS idx_maint_repairs_state
    ON maintenance_repairs(state, created_at);

CREATE TABLE IF NOT EXISTS maintenance_authorizations (
    authorization_id    TEXT PRIMARY KEY,
    repair_id           TEXT NOT NULL,
    playbook_id         TEXT NOT NULL,
    params_fingerprint  TEXT NOT NULL,
    status              TEXT NOT NULL,
    requested_by        TEXT NOT NULL,
    decided_by          TEXT,
    decided_at          TEXT,
    expires_at          TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_maint_auth_pending
    ON maintenance_authorizations(repair_id) WHERE status='pending';
CREATE INDEX IF NOT EXISTS idx_maint_auth_repair
    ON maintenance_authorizations(repair_id, status);

CREATE TABLE IF NOT EXISTS maintenance_budgets (
    scope        TEXT PRIMARY KEY,
    window_start TEXT NOT NULL,
    used         INTEGER NOT NULL DEFAULT 0,
    updated_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS maintenance_breakers (
    scope           TEXT PRIMARY KEY,
    state           TEXT NOT NULL,
    failures        INTEGER NOT NULL DEFAULT 0,
    opened_at       TEXT,
    last_failure_at TEXT,
    next_attempt_at TEXT,
    reason          TEXT NOT NULL DEFAULT '',
    updated_at      TEXT NOT NULL
);
"""


def _parse_iso(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def seconds_between(start: str, end: str) -> float:
    """Signed seconds from ``start`` to ``end`` (ISO-8601, tz-safe)."""
    return (_parse_iso(end) - _parse_iso(start)).total_seconds()


def _threadsafe(method):
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    wrapper.__name__ = method.__name__
    wrapper.__doc__ = method.__doc__
    return wrapper


def _json_load(text: str | None, default: Any) -> Any:
    if not text:
        return default
    try:
        return json.loads(text)
    except (TypeError, ValueError):  # pragma: no cover - defensive
        return default


class SQLiteMaintenanceStore:
    """Durable journal + loop-containment state for the maintenance subsystem."""

    def __init__(self, db_path: str):
        self.db_path = str(db_path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=10000")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    # ------------------------------------------------------------------ #
    # lifecycle
    # ------------------------------------------------------------------ #

    @_threadsafe
    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:  # pragma: no cover - defensive
            pass

    # ------------------------------------------------------------------ #
    # incidents
    # ------------------------------------------------------------------ #

    _INCIDENT_COLS = (
        "incident_id, incident_key, signature, detector_id, kind, severity, status, "
        "summary, subject_kind, subject_id, fault_class, temporal, blast_radius, "
        "confidence, rationale, evidence_digest, evidence, observation_count, "
        "consecutive_count, first_seen_at, last_seen_at, resolved_at, "
        "resolution_reason, last_repair_id, created_at, updated_at"
    )

    def _incident_from_row(self, row: tuple[Any, ...]) -> Incident:
        d = dict(zip(self._INCIDENT_COLS.split(", "), row))
        return Incident.from_dict({
            "incident_id": d["incident_id"],
            "incident_key": d["incident_key"],
            "signature": d["signature"],
            "detector_id": d["detector_id"],
            "kind": d["kind"],
            "severity": d["severity"],
            "status": d["status"],
            "summary": d["summary"],
            "subject_kind": d["subject_kind"],
            "subject_id": d["subject_id"],
            "fault_class": d["fault_class"],
            "temporal": d["temporal"],
            "blast_radius": d["blast_radius"],
            "confidence": d["confidence"],
            "rationale": _json_load(d["rationale"], []),
            "evidence_digest": d["evidence_digest"],
            "evidence": _json_load(d["evidence"], {}),
            "observation_count": d["observation_count"],
            "consecutive_count": d["consecutive_count"],
            "first_seen_at": d["first_seen_at"],
            "last_seen_at": d["last_seen_at"],
            "resolved_at": d["resolved_at"],
            "resolution_reason": d["resolution_reason"],
            "last_repair_id": d["last_repair_id"],
            "created_at": d["created_at"],
            "updated_at": d["updated_at"],
        })

    @_threadsafe
    def record_observation(
        self,
        *,
        incident_key: str,
        signature: str,
        detector_id: str,
        kind: SignalKind,
        severity: Severity,
        summary: str,
        subject_kind: str,
        subject_id: str,
        now: str,
        classification: Mapping[str, Any] | None = None,
        evidence: Mapping[str, Any] | None = None,
        evidence_digest: str = "",
    ) -> Incident:
        """Create or refresh the incident for one observation.

        Durable, not check-then-act: the open-row lookup and the write share one
        ``BEGIN IMMEDIATE`` transaction, and a partial UNIQUE index on
        ``incident_key WHERE status='open'`` is the cross-process backstop.
        An observation of an already-open incident increments its counters and
        refreshes classification/evidence; it never duplicates the incident.

        An ESCALATED incident ABSORBS later observations of the same key: its
        counters and evidence are refreshed but its status is not reopened.  A
        condition that has been handed to a human therefore never silently
        re-enters the automatic repair path; only an explicit operator reopen
        does that.
        """
        classification = dict(classification or {})
        evidence = dict(evidence or {})
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute(
                f"SELECT {self._INCIDENT_COLS} FROM maintenance_incidents "
                "WHERE incident_key=? AND status='open'",
                (incident_key,),
            ).fetchone()
            if row is None:
                row = self._conn.execute(
                    f"SELECT {self._INCIDENT_COLS} FROM maintenance_incidents "
                    "WHERE incident_key=? AND status='escalated' "
                    "ORDER BY last_seen_at DESC LIMIT 1",
                    (incident_key,),
                ).fetchone()
            if row is None:
                incident_id = new_incident_id()
                self._conn.execute(
                    f"INSERT INTO maintenance_incidents ({self._INCIDENT_COLS}) "
                    f"VALUES ({', '.join('?' * len(self._INCIDENT_COLS.split(', ')))})",
                    (
                        incident_id, incident_key, signature, detector_id,
                        kind.value, severity.value, IncidentStatus.OPEN.value,
                        summary, subject_kind, subject_id,
                        classification.get("fault_class"),
                        classification.get("temporal"),
                        classification.get("blast_radius"),
                        classification.get("confidence"),
                        canonical_json(list(classification.get("rationale", []))),
                        evidence_digest, canonical_json(evidence),
                        1, 1, now, now, None, "", None, now, now,
                    ),
                )
            else:
                existing = self._incident_from_row(row)
                incident_id = existing.incident_id
                self._conn.execute(
                    "UPDATE maintenance_incidents SET detector_id=?, kind=?, "
                    "severity=?, summary=?, subject_kind=?, subject_id=?, "
                    "fault_class=?, temporal=?, blast_radius=?, confidence=?, "
                    "rationale=?, evidence_digest=?, evidence=?, "
                    "observation_count=observation_count+1, "
                    "consecutive_count=consecutive_count+1, "
                    "last_seen_at=?, updated_at=? "
                    "WHERE incident_id=? AND status=?",
                    (
                        detector_id, kind.value, severity.value, summary,
                        subject_kind, subject_id,
                        classification.get("fault_class", existing.fault_class.value
                                           if existing.fault_class else None),
                        classification.get("temporal", existing.temporal.value
                                           if existing.temporal else None),
                        classification.get("blast_radius", existing.blast_radius.value
                                           if existing.blast_radius else None),
                        classification.get("confidence", existing.confidence),
                        canonical_json(list(classification.get(
                            "rationale", existing.rationale))),
                        evidence_digest or existing.evidence_digest,
                        canonical_json(evidence) if evidence else canonical_json(existing.evidence),
                        now, now, incident_id, existing.status.value,
                    ),
                )
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        incident = self.get_incident(incident_id)
        assert incident is not None  # just committed
        return incident

    @_threadsafe
    def get_incident(self, incident_id: str) -> Incident | None:
        row = self._conn.execute(
            f"SELECT {self._INCIDENT_COLS} FROM maintenance_incidents WHERE incident_id=?",
            (incident_id,),
        ).fetchone()
        return self._incident_from_row(row) if row else None

    @_threadsafe
    def list_incidents(
        self,
        *,
        status: IncidentStatus | str | None = None,
        signature: str | None = None,
        limit: int = 100,
    ) -> list[Incident]:
        limit = max(1, min(int(limit), 1000))
        clauses: list[str] = []
        params: list[Any] = []
        if status is not None:
            clauses.append("status=?")
            params.append(IncidentStatus(status).value)
        if signature is not None:
            clauses.append("signature=?")
            params.append(signature)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self._conn.execute(
            f"SELECT {self._INCIDENT_COLS} FROM maintenance_incidents {where} "
            "ORDER BY last_seen_at DESC, incident_id LIMIT ?",
            (*params, limit),
        ).fetchall()
        return [self._incident_from_row(r) for r in rows]

    @_threadsafe
    def open_incidents(self, limit: int = 200) -> list[Incident]:
        return self.list_incidents(status=IncidentStatus.OPEN, limit=limit)

    @_threadsafe
    def get_open_incident(self, incident_key: str) -> Incident | None:
        row = self._conn.execute(
            f"SELECT {self._INCIDENT_COLS} FROM maintenance_incidents "
            "WHERE incident_key=? AND status='open'",
            (incident_key,),
        ).fetchone()
        return self._incident_from_row(row) if row else None

    @_threadsafe
    def incident_history(self, incident_key: str) -> dict[str, Any]:
        """Durable observation/repair history for one incident key (advisory).

        Classification reads this so that a restart cannot make a persistent
        or recurring fault look new: the counters come from the journal, not
        from process memory.
        """
        open_row = self._conn.execute(
            "SELECT observation_count, consecutive_count, first_seen_at "
            "FROM maintenance_incidents WHERE incident_key=? AND status='open'",
            (incident_key,),
        ).fetchone()
        reopened = self._conn.execute(
            "SELECT COUNT(*) FROM maintenance_incidents "
            "WHERE incident_key=? AND status='resolved'",
            (incident_key,),
        ).fetchone()[0]
        attempts = self._conn.execute(
            "SELECT COUNT(*) FROM maintenance_repairs r "
            "JOIN maintenance_incidents i ON i.incident_id = r.incident_id "
            "WHERE i.incident_key=? AND r.state IN "
            "('applying','applied','verified','failed','rolled_back','escalated')",
            (incident_key,),
        ).fetchone()[0]
        failed = self._conn.execute(
            "SELECT COUNT(*) FROM maintenance_repairs r "
            "JOIN maintenance_incidents i ON i.incident_id = r.incident_id "
            "WHERE i.incident_key=? AND r.state IN ('failed','rolled_back','escalated')",
            (incident_key,),
        ).fetchone()[0]
        return {
            "observation_count": int(open_row[0]) if open_row else 0,
            "consecutive_count": int(open_row[1]) if open_row else 0,
            "first_seen_at": open_row[2] if open_row else None,
            "prior_repair_attempts": int(attempts),
            "prior_failed_repairs": int(failed),
            "reopened_count": int(reopened),
        }

    @_threadsafe
    def resolve_absent(
        self,
        present_keys: Iterable[str],
        *,
        now: str,
        reason: str = "signature absent in observation",
    ) -> list[str]:
        """Resolve incidents whose signature was NOT observed at ``now``.

        OPEN incidents resolve with ``reason``.  ESCALATED incidents resolve
        with an explicit "cleared after escalation" reason, so an escalation
        that a human never had to answer does not keep health degraded
        forever; the row keeps its history.

        Only rows last seen strictly before ``now`` are eligible, so an
        incident recorded during this very observation can never be resolved by
        the same observation.
        """
        keys = set(present_keys)
        resolved: list[str] = []
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            rows = self._conn.execute(
                "SELECT incident_id, incident_key, status FROM maintenance_incidents "
                "WHERE status IN ('open','escalated') AND last_seen_at < ?",
                (now,),
            ).fetchall()
            for incident_id, key, status in rows:
                if key in keys:
                    continue
                row_reason = (reason if status == IncidentStatus.OPEN.value
                              else "condition cleared after escalation")
                cur = self._conn.execute(
                    "UPDATE maintenance_incidents SET status=?, resolved_at=?, "
                    "resolution_reason=?, consecutive_count=0, updated_at=? "
                    "WHERE incident_id=? AND status=?",
                    (IncidentStatus.RESOLVED.value, now, row_reason, now,
                     incident_id, status),
                )
                if cur.rowcount == 1:
                    resolved.append(incident_id)
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        return resolved

    @_threadsafe
    def mark_escalated(self, incident_id: str, *, now: str, reason: str) -> Incident:
        cur = self._conn.execute(
            "UPDATE maintenance_incidents SET status=?, resolution_reason=?, "
            "updated_at=? WHERE incident_id=? AND status='open'",
            (IncidentStatus.ESCALATED.value, reason, now, incident_id),
        )
        self._conn.commit()
        if cur.rowcount != 1:
            raise MaintenanceStateError(
                f"incident {incident_id} is not open; cannot escalate"
            )
        incident = self.get_incident(incident_id)
        assert incident is not None
        return incident

    @_threadsafe
    def reopen_incident(self, incident_id: str, *, now: str, reason: str) -> Incident:
        """Operator decision: return an ESCALATED/RESOLVED incident to OPEN.

        Fails closed when an OPEN incident for the same key already exists,
        because two open rows for one key would break deduplication.
        """
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute(
                "SELECT incident_key, status FROM maintenance_incidents "
                "WHERE incident_id=?",
                (incident_id,),
            ).fetchone()
            if row is None:
                raise MaintenanceStateError(f"unknown incident id: {incident_id}")
            incident_key, status = row[0], row[1]
            if status == IncidentStatus.OPEN.value:
                raise MaintenanceStateError(f"incident {incident_id} is already open")
            clash = self._conn.execute(
                "SELECT incident_id FROM maintenance_incidents "
                "WHERE incident_key=? AND status='open'",
                (incident_key,),
            ).fetchone()
            if clash is not None:
                raise MaintenanceStateError(
                    f"incident {clash[0]} is already open for this condition"
                )
            cur = self._conn.execute(
                "UPDATE maintenance_incidents SET status=?, resolved_at=NULL, "
                "resolution_reason=?, consecutive_count=1, updated_at=? "
                "WHERE incident_id=? AND status=?",
                (IncidentStatus.OPEN.value, reason, now, incident_id, status),
            )
            if cur.rowcount != 1:  # pragma: no cover - guarded by BEGIN IMMEDIATE
                raise MaintenanceStateError("incident changed during reopen")
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        incident = self.get_incident(incident_id)
        assert incident is not None
        return incident

    @_threadsafe
    def attach_repair(self, incident_id: str, repair_id: str, *, now: str) -> None:
        self._conn.execute(
            "UPDATE maintenance_incidents SET last_repair_id=?, updated_at=? "
            "WHERE incident_id=?",
            (repair_id, now, incident_id),
        )
        self._conn.commit()

    # ------------------------------------------------------------------ #
    # repairs
    # ------------------------------------------------------------------ #

    _REPAIR_COLS = (
        "repair_id, incident_id, playbook_id, tier, state, params, "
        "params_fingerprint, hypothesis_id, dry_run, rehearsal, pre_state, "
        "post_state, undo, authorization_id, authorized_by, error, created_at, "
        "updated_at, applied_at, completed_at"
    )

    def _repair_from_row(self, row: tuple[Any, ...]) -> RepairRecord:
        d = dict(zip(self._REPAIR_COLS.split(", "), row))
        return RepairRecord.from_dict({
            "repair_id": d["repair_id"],
            "incident_id": d["incident_id"],
            "playbook_id": d["playbook_id"],
            "tier": d["tier"],
            "state": d["state"],
            "params": _json_load(d["params"], {}),
            "params_fingerprint": d["params_fingerprint"],
            "hypothesis_id": d["hypothesis_id"],
            "dry_run": _json_load(d["dry_run"], {}),
            "rehearsal": _json_load(d["rehearsal"], {}),
            "pre_state": _json_load(d["pre_state"], {}),
            "post_state": _json_load(d["post_state"], {}),
            "undo": _json_load(d["undo"], {}),
            "authorization_id": d["authorization_id"],
            "authorized_by": d["authorized_by"],
            "error": d["error"],
            "created_at": d["created_at"],
            "updated_at": d["updated_at"],
            "applied_at": d["applied_at"],
            "completed_at": d["completed_at"],
        })

    @_threadsafe
    def create_repair(
        self,
        *,
        incident_id: str,
        playbook_id: str,
        tier: RepairTier,
        params: Mapping[str, Any],
        params_fingerprint: str,
        now: str,
        hypothesis_id: str | None = None,
    ) -> RepairRecord:
        repair_id = new_repair_id()
        self._conn.execute(
            f"INSERT INTO maintenance_repairs ({self._REPAIR_COLS}) "
            f"VALUES ({', '.join('?' * len(self._REPAIR_COLS.split(', ')))})",
            (
                repair_id, incident_id, playbook_id, tier.value,
                RepairState.PROPOSED.value, canonical_json(dict(params)),
                params_fingerprint, hypothesis_id, "{}", "{}", "{}", "{}", "{}",
                None, None, "", now, now, None, None,
            ),
        )
        self._conn.commit()
        record = self.get_repair(repair_id)
        assert record is not None
        return record

    @_threadsafe
    def get_repair(self, repair_id: str) -> RepairRecord | None:
        row = self._conn.execute(
            f"SELECT {self._REPAIR_COLS} FROM maintenance_repairs WHERE repair_id=?",
            (repair_id,),
        ).fetchone()
        return self._repair_from_row(row) if row else None

    @_threadsafe
    def list_repairs(
        self,
        *,
        state: RepairState | str | None = None,
        incident_id: str | None = None,
        limit: int = 100,
    ) -> list[RepairRecord]:
        limit = max(1, min(int(limit), 1000))
        clauses: list[str] = []
        params: list[Any] = []
        if state is not None:
            clauses.append("state=?")
            params.append(RepairState(state).value)
        if incident_id is not None:
            clauses.append("incident_id=?")
            params.append(incident_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self._conn.execute(
            f"SELECT {self._REPAIR_COLS} FROM maintenance_repairs {where} "
            "ORDER BY created_at DESC, repair_id LIMIT ?",
            (*params, limit),
        ).fetchall()
        return [self._repair_from_row(r) for r in rows]

    @_threadsafe
    def transition_repair(
        self,
        repair_id: str,
        to_state: RepairState,
        *,
        now: str,
        expected_state: RepairState | None = None,
        **fields: Any,
    ) -> RepairRecord:
        """Conditionally commit one legal repair transition.

        The legality table is checked against the DURABLE state inside the
        transaction; an illegal or lost-race transition fails closed and
        changes nothing.
        """
        allowed_fields = {
            "dry_run", "rehearsal", "pre_state", "post_state", "undo",
            "authorization_id", "authorized_by", "error", "applied_at",
            "completed_at", "hypothesis_id",
        }
        unknown = set(fields) - allowed_fields
        if unknown:
            raise MaintenanceError(f"unknown repair fields: {sorted(unknown)}")
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute(
                "SELECT state FROM maintenance_repairs WHERE repair_id=?",
                (repair_id,),
            ).fetchone()
            if row is None:
                raise MaintenanceStateError(f"unknown repair id: {repair_id}")
            current = RepairState(row[0])
            if expected_state is not None and current is not expected_state:
                raise MaintenanceStateError(
                    f"repair {repair_id} is {current.value}, expected "
                    f"{expected_state.value} (fail closed)"
                )
            if to_state not in REPAIR_TRANSITIONS[current]:
                raise MaintenanceStateError(
                    f"illegal repair transition {current.value} -> {to_state.value}"
                )
            sets = ["state=?", "updated_at=?"]
            values: list[Any] = [to_state.value, now]
            for key in sorted(fields):
                value = fields[key]
                if key in {"dry_run", "rehearsal", "pre_state", "post_state", "undo"}:
                    value = canonical_json(dict(value or {}))
                sets.append(f"{key}=?")
                values.append(value)
            if to_state in REPAIR_TERMINAL_STATES and "completed_at" not in fields:
                sets.append("completed_at=?")
                values.append(now)
            if to_state is RepairState.APPLIED and "applied_at" not in fields:
                sets.append("applied_at=?")
                values.append(now)
            values.append(repair_id)
            values.append(current.value)
            cur = self._conn.execute(
                f"UPDATE maintenance_repairs SET {', '.join(sets)} "
                "WHERE repair_id=? AND state=?",
                values,
            )
            if cur.rowcount != 1:  # pragma: no cover - guarded by BEGIN IMMEDIATE
                raise MaintenanceStateError(
                    f"repair {repair_id} changed during transition (fail closed)"
                )
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        record = self.get_repair(repair_id)
        assert record is not None
        return record

    @_threadsafe
    def inflight_repairs(self) -> list[RepairRecord]:
        """Repairs whose outcome is unknown (crash-consistency reconciliation)."""
        rows = self._conn.execute(
            f"SELECT {self._REPAIR_COLS} FROM maintenance_repairs "
            "WHERE state IN (?, ?) ORDER BY created_at",
            (RepairState.APPLYING.value, RepairState.APPLIED.value),
        ).fetchall()
        return [self._repair_from_row(r) for r in rows]

    #: Journal fields a caller may attach without changing the repair state.
    REPAIR_ANNOTATION_FIELDS = frozenset({
        "dry_run", "rehearsal", "pre_state", "post_state", "undo", "error",
        "hypothesis_id",
    })

    @_threadsafe
    def annotate_repair(self, repair_id: str, *, now: str, **fields: Any) -> RepairRecord:
        """Attach bounded journal fields to a NON-TERMINAL repair.

        Annotation never changes state and never touches authority fields
        (``authorization_id``/``authorized_by`` are committed only by the
        AUTHORIZED transition).  A terminal repair is immutable, so annotating
        one fails closed.
        """
        unknown = set(fields) - self.REPAIR_ANNOTATION_FIELDS
        if unknown:
            raise MaintenanceError(f"unknown repair fields: {sorted(unknown)}")
        if not fields:
            raise MaintenanceError("annotate_repair requires at least one field")
        row = self._conn.execute(
            "SELECT state FROM maintenance_repairs WHERE repair_id=?", (repair_id,)
        ).fetchone()
        if row is None:
            raise MaintenanceStateError(f"unknown repair id: {repair_id}")
        if RepairState(row[0]) in REPAIR_TERMINAL_STATES:
            raise MaintenanceStateError(
                f"repair {repair_id} is {row[0]}; a terminal repair is immutable"
            )
        sets = ["updated_at=?"]
        values: list[Any] = [now]
        for key in sorted(fields):
            value = fields[key]
            if key in {"dry_run", "rehearsal", "pre_state", "post_state", "undo"}:
                value = canonical_json(dict(value or {}))
            elif key == "error":
                value = str(value or "")
            sets.append(f"{key}=?")
            values.append(value)
        values.append(repair_id)
        cur = self._conn.execute(
            f"UPDATE maintenance_repairs SET {', '.join(sets)} WHERE repair_id=?",
            values,
        )
        self._conn.commit()
        if cur.rowcount != 1:  # pragma: no cover - guarded by the read above
            raise MaintenanceStateError(f"repair {repair_id} disappeared")
        record = self.get_repair(repair_id)
        assert record is not None
        return record

    # ------------------------------------------------------------------ #
    # human authorizations
    # ------------------------------------------------------------------ #

    _AUTH_COLS = (
        "authorization_id, repair_id, playbook_id, params_fingerprint, status, "
        "requested_by, decided_by, decided_at, expires_at, created_at, updated_at"
    )

    def _auth_from_row(self, row: tuple[Any, ...]) -> MaintenanceAuthorization:
        return MaintenanceAuthorization.from_dict(
            dict(zip(self._AUTH_COLS.split(", "), row))
        )

    @_threadsafe
    def request_authorization(
        self,
        *,
        repair_id: str,
        playbook_id: str,
        params_fingerprint: str,
        requested_by: str,
        expires_at: str,
        now: str,
    ) -> MaintenanceAuthorization:
        """Create (or adopt) the single PENDING authorization for one repair."""
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute(
                f"SELECT {self._AUTH_COLS} FROM maintenance_authorizations "
                "WHERE repair_id=? AND status='pending'",
                (repair_id,),
            ).fetchone()
            if row is None:
                authorization_id = new_authorization_id()
                self._conn.execute(
                    f"INSERT INTO maintenance_authorizations ({self._AUTH_COLS}) "
                    f"VALUES ({', '.join('?' * len(self._AUTH_COLS.split(', ')))})",
                    (
                        authorization_id, repair_id, playbook_id,
                        params_fingerprint, AuthorizationStatus.PENDING.value,
                        requested_by, None, None, expires_at, now, now,
                    ),
                )
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        authorization = self.pending_authorization_for(repair_id)
        assert authorization is not None
        return authorization

    @_threadsafe
    def pending_authorization_for(self, repair_id: str) -> MaintenanceAuthorization | None:
        row = self._conn.execute(
            f"SELECT {self._AUTH_COLS} FROM maintenance_authorizations "
            "WHERE repair_id=? AND status='pending'",
            (repair_id,),
        ).fetchone()
        return self._auth_from_row(row) if row else None

    @_threadsafe
    def get_authorization(self, authorization_id: str) -> MaintenanceAuthorization | None:
        row = self._conn.execute(
            f"SELECT {self._AUTH_COLS} FROM maintenance_authorizations "
            "WHERE authorization_id=?",
            (authorization_id,),
        ).fetchone()
        return self._auth_from_row(row) if row else None

    @_threadsafe
    def list_authorizations(
        self,
        *,
        status: AuthorizationStatus | str | None = None,
        repair_id: str | None = None,
        limit: int = 100,
    ) -> list[MaintenanceAuthorization]:
        limit = max(1, min(int(limit), 1000))
        clauses: list[str] = []
        params: list[Any] = []
        if status is not None:
            clauses.append("status=?")
            params.append(AuthorizationStatus(status).value)
        if repair_id is not None:
            clauses.append("repair_id=?")
            params.append(repair_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self._conn.execute(
            f"SELECT {self._AUTH_COLS} FROM maintenance_authorizations {where} "
            "ORDER BY created_at DESC, authorization_id LIMIT ?",
            (*params, limit),
        ).fetchall()
        return [self._auth_from_row(r) for r in rows]

    @_threadsafe
    def decide_authorization(
        self,
        authorization_id: str,
        status: AuthorizationStatus,
        *,
        actor: str,
        now: str,
    ) -> MaintenanceAuthorization:
        """Commit one human decision (PENDING -> APPROVED|DENIED|EXPIRED).

        Single-winner and idempotent for a repeated same-outcome decision; an
        opposite outcome fails closed.  A decision after ``expires_at`` is
        refused and the record is expired instead (the TTL is enforced when
        deciding, not only by a sweep).
        """
        if status is AuthorizationStatus.PENDING:
            raise MaintenanceStateError("cannot decide an authorization back to pending")
        if not isinstance(actor, str) or not actor.strip():
            raise MaintenanceStateError("a decision requires a non-empty actor")
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute(
                f"SELECT {self._AUTH_COLS} FROM maintenance_authorizations "
                "WHERE authorization_id=?",
                (authorization_id,),
            ).fetchone()
            if row is None:
                raise MaintenanceStateError(
                    f"unknown authorization id: {authorization_id}"
                )
            current = self._auth_from_row(row)
            if current.status is not AuthorizationStatus.PENDING:
                if current.status is status:
                    self._conn.commit()
                    return current  # idempotent same-outcome retry
                raise MaintenanceStateError(
                    f"authorization {authorization_id} is already "
                    f"{current.status.value}; refusing {status.value}"
                )
            target = status
            if seconds_between(current.expires_at, now) > 0:
                target = AuthorizationStatus.EXPIRED
            if target not in AUTHORIZATION_TRANSITIONS[current.status]:  # pragma: no cover
                raise MaintenanceStateError("illegal authorization transition")
            cur = self._conn.execute(
                "UPDATE maintenance_authorizations SET status=?, decided_by=?, "
                "decided_at=?, updated_at=? WHERE authorization_id=? AND status='pending'",
                (target.value, actor, now, now, authorization_id),
            )
            if cur.rowcount != 1:  # pragma: no cover - guarded by BEGIN IMMEDIATE
                raise MaintenanceStateError(
                    "authorization changed during decision (fail closed)"
                )
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        decided = self.get_authorization(authorization_id)
        assert decided is not None
        if decided.status is AuthorizationStatus.EXPIRED and status is not decided.status:
            raise MaintenanceStateError(
                f"authorization {authorization_id} expired at {decided.expires_at}; "
                "a new request is required"
            )
        return decided

    @_threadsafe
    def approved_authorization_for(
        self,
        repair_id: str,
        params_fingerprint: str,
        *,
        now: str,
    ) -> MaintenanceAuthorization | None:
        """The live APPROVED record bound to this exact repair + fingerprint."""
        row = self._conn.execute(
            f"SELECT {self._AUTH_COLS} FROM maintenance_authorizations "
            "WHERE repair_id=? AND status='approved' AND params_fingerprint=? "
            "ORDER BY decided_at DESC LIMIT 1",
            (repair_id, params_fingerprint),
        ).fetchone()
        if row is None:
            return None
        authorization = self._auth_from_row(row)
        if seconds_between(authorization.expires_at, now) > 0:
            return None
        return authorization

    # ------------------------------------------------------------------ #
    # budgets (durable loop containment)
    # ------------------------------------------------------------------ #

    @_threadsafe
    def consume_budget(
        self,
        scope: str,
        *,
        limit: int,
        window_seconds: float,
        now: str,
    ) -> bool:
        """Atomically consume one unit of a windowed budget.

        Returns False when the budget is exhausted.  The window is derived
        from durable state, so a restart never grants a fresh budget inside an
        open window.  A consumed unit is never refunded - a failed attempt
        costs exactly as much as a successful one, or a failing repair would
        loop for free.
        """
        if not isinstance(scope, str) or not scope.strip():
            raise MaintenanceError("budget scope must be a non-empty string")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise MaintenanceError("budget limit must be a positive integer")
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute(
                "SELECT window_start, used FROM maintenance_budgets WHERE scope=?",
                (scope,),
            ).fetchone()
            if row is None:
                self._conn.execute(
                    "INSERT INTO maintenance_budgets (scope, window_start, used, "
                    "updated_at) VALUES (?, ?, 1, ?)",
                    (scope, now, now),
                )
                granted = True
            else:
                window_start, used = row[0], int(row[1])
                if seconds_between(window_start, now) >= float(window_seconds):
                    self._conn.execute(
                        "UPDATE maintenance_budgets SET window_start=?, used=1, "
                        "updated_at=? WHERE scope=?",
                        (now, now, scope),
                    )
                    granted = True
                elif used < limit:
                    self._conn.execute(
                        "UPDATE maintenance_budgets SET used=used+1, updated_at=? "
                        "WHERE scope=? AND used < ?",
                        (now, scope, limit),
                    )
                    granted = True
                else:
                    granted = False
            self._conn.commit()
            return granted
        except Exception:
            self._conn.rollback()
            raise

    @_threadsafe
    def budget_state(self, scope: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT scope, window_start, used, updated_at FROM maintenance_budgets "
            "WHERE scope=?",
            (scope,),
        ).fetchone()
        if row is None:
            return None
        return {
            "scope": row[0], "window_start": row[1], "used": int(row[2]),
            "updated_at": row[3],
        }

    @_threadsafe
    def consume_budgets(
        self,
        scopes: "Iterable[tuple[str, int]]",
        *,
        window_seconds: float,
        now: str,
    ) -> tuple[bool, str]:
        """All-or-nothing consumption across several windowed budgets.

        One repair attempt is bounded by several scopes at once (per incident,
        per signature, per playbook and globally).  They must be charged
        together or not at all: a denial at the narrowest scope must not cost
        the wider ones, and a grant must never leave a scope uncharged.

        Returns ``(granted, reason)``.  As with :meth:`consume_budget`, a
        consumed unit is never refunded - a failed attempt costs exactly as
        much as a successful one.
        """
        entries: list[tuple[str, int]] = []
        seen: set[str] = set()
        for scope, limit in scopes:
            if not isinstance(scope, str) or not scope.strip():
                raise MaintenanceError("budget scope must be a non-empty string")
            if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
                raise MaintenanceError("budget limit must be a positive integer")
            if scope in seen:
                raise MaintenanceError(f"duplicate budget scope: {scope}")
            seen.add(scope)
            entries.append((scope, limit))
        if not entries:
            raise MaintenanceError("consume_budgets requires at least one scope")
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            charged: list[tuple[str, int]] = []
            for scope, limit in entries:
                row = self._conn.execute(
                    "SELECT window_start, used FROM maintenance_budgets WHERE scope=?",
                    (scope,),
                ).fetchone()
                if row is None:
                    charged.append((scope, 1))
                    continue
                window_start, used = row[0], int(row[1])
                if seconds_between(window_start, now) >= float(window_seconds):
                    charged.append((scope, 0))   # window elapsed: starts fresh
                elif used < limit:
                    charged.append((scope, used + 1))
                else:
                    self._conn.rollback()
                    return False, f"budget exhausted for scope {scope} ({used}/{limit})"
            for scope, used in charged:
                self._conn.execute(
                    "INSERT INTO maintenance_budgets (scope, window_start, used, "
                    "updated_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(scope) DO UPDATE SET window_start=excluded.window_start, "
                    "used=excluded.used, updated_at=excluded.updated_at",
                    (scope, now, used, now),
                )
            self._conn.commit()
            return True, "budget granted for " + ", ".join(s for s, _ in entries)
        except Exception:
            self._conn.rollback()
            raise

    @_threadsafe
    def release_breaker_claim(self, scope: str, *, now: str) -> None:
        """Return a HALF_OPEN single-flight claim to OPEN when nothing ran.

        ``breaker_claim`` moves OPEN -> HALF_OPEN so exactly one caller may
        probe.  If that caller is then refused by a later guard (budget,
        dry run, rehearsal) no attempt was actually made, so the breaker must
        not stay HALF_OPEN forever: this puts it back to OPEN with its existing
        ``next_attempt_at`` untouched.  A CLOSED breaker is left alone.
        """
        self._conn.execute(
            "UPDATE maintenance_breakers SET state=?, updated_at=? "
            "WHERE scope=? AND state=?",
            (BreakerState.OPEN.value, now, scope, BreakerState.HALF_OPEN.value),
        )
        self._conn.commit()


    @_threadsafe
    def list_budgets(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT scope, window_start, used, updated_at FROM maintenance_budgets "
            "ORDER BY scope"
        ).fetchall()
        return [
            {"scope": r[0], "window_start": r[1], "used": int(r[2]), "updated_at": r[3]}
            for r in rows
        ]

    # ------------------------------------------------------------------ #
    # circuit breakers + cooldowns
    # ------------------------------------------------------------------ #

    @_threadsafe
    def breaker(self, scope: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT scope, state, failures, opened_at, last_failure_at, "
            "next_attempt_at, reason, updated_at FROM maintenance_breakers WHERE scope=?",
            (scope,),
        ).fetchone()
        if row is None:
            return None
        return {
            "scope": row[0], "state": row[1], "failures": int(row[2]),
            "opened_at": row[3], "last_failure_at": row[4],
            "next_attempt_at": row[5], "reason": row[6], "updated_at": row[7],
        }

    @_threadsafe
    def list_breakers(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT scope, state, failures, opened_at, last_failure_at, "
            "next_attempt_at, reason, updated_at FROM maintenance_breakers "
            "ORDER BY scope"
        ).fetchall()
        return [
            {
                "scope": r[0], "state": r[1], "failures": int(r[2]),
                "opened_at": r[3], "last_failure_at": r[4],
                "next_attempt_at": r[5], "reason": r[6], "updated_at": r[7],
            }
            for r in rows
        ]

    @_threadsafe
    def breaker_claim(self, scope: str, *, now: str) -> tuple[bool, str]:
        """Claim permission for one attempt on ``scope``.

        * CLOSED and past any cooldown -> allowed.
        * OPEN and past ``next_attempt_at`` -> transitions to HALF_OPEN and
          allows EXACTLY ONE attempt (single-flight; a second caller is denied).
        * HALF_OPEN -> denied (an attempt is already in flight).
        * OPEN before ``next_attempt_at`` or inside a cooldown -> denied.
        """
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute(
                "SELECT state, next_attempt_at FROM maintenance_breakers WHERE scope=?",
                (scope,),
            ).fetchone()
            if row is None:
                self._conn.execute(
                    "INSERT INTO maintenance_breakers (scope, state, failures, "
                    "opened_at, last_failure_at, next_attempt_at, reason, updated_at) "
                    "VALUES (?, ?, 0, NULL, NULL, NULL, '', ?)",
                    (scope, BreakerState.CLOSED.value, now),
                )
                self._conn.commit()
                return True, "breaker closed"
            state, next_attempt_at = row[0], row[1]
            if next_attempt_at is not None and seconds_between(next_attempt_at, now) < 0:
                self._conn.commit()
                return False, f"cooldown active until {next_attempt_at}"
            if state == BreakerState.CLOSED.value:
                self._conn.commit()
                return True, "breaker closed"
            if state == BreakerState.OPEN.value:
                cur = self._conn.execute(
                    "UPDATE maintenance_breakers SET state=?, updated_at=? "
                    "WHERE scope=? AND state=?",
                    (BreakerState.HALF_OPEN.value, now, scope, BreakerState.OPEN.value),
                )
                self._conn.commit()
                if cur.rowcount == 1:
                    return True, "breaker half-open: single probe attempt"
                return False, "breaker changed concurrently"
            self._conn.commit()
            return False, "breaker half-open: an attempt is already in flight"
        except Exception:
            self._conn.rollback()
            raise

    @_threadsafe
    def record_breaker_outcome(
        self,
        scope: str,
        *,
        success: bool,
        now: str,
        failure_threshold: int,
        cooldown_seconds: float,
        reset_seconds: float,
        reason: str = "",
    ) -> str:
        """Record one attempt outcome and return the resulting breaker state."""
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute(
                "SELECT state, failures FROM maintenance_breakers WHERE scope=?",
                (scope,),
            ).fetchone()
            state = row[0] if row else BreakerState.CLOSED.value
            failures = int(row[1]) if row else 0
            if success:
                new_state = BreakerState.CLOSED.value
                failures = 0
                next_attempt_at = None
                opened_at = None
            else:
                failures += 1
                from datetime import timedelta

                next_attempt_at = (
                    _parse_iso(now) + timedelta(seconds=max(0.0, float(cooldown_seconds)))
                ).isoformat()
                if state == BreakerState.HALF_OPEN.value or failures >= int(failure_threshold):
                    new_state = BreakerState.OPEN.value
                    reset = max(float(cooldown_seconds), float(reset_seconds))
                    next_attempt_at = (
                        _parse_iso(now) + timedelta(seconds=reset)
                    ).isoformat()
                    opened_at = now
                else:
                    new_state = BreakerState.CLOSED.value
                    opened_at = None
            self._conn.execute(
                "INSERT INTO maintenance_breakers (scope, state, failures, opened_at, "
                "last_failure_at, next_attempt_at, reason, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(scope) DO UPDATE SET state=excluded.state, "
                "failures=excluded.failures, opened_at=excluded.opened_at, "
                "last_failure_at=excluded.last_failure_at, "
                "next_attempt_at=excluded.next_attempt_at, reason=excluded.reason, "
                "updated_at=excluded.updated_at",
                (
                    scope, new_state, failures, opened_at,
                    None if success else now, next_attempt_at, reason, now,
                ),
            )
            self._conn.commit()
            return new_state
        except Exception:
            self._conn.rollback()
            raise

    @_threadsafe
    def reset_breaker(self, scope: str, *, now: str) -> None:
        """Human reset of one breaker (operator surface only; never automatic)."""
        self._conn.execute(
            "INSERT INTO maintenance_breakers (scope, state, failures, opened_at, "
            "last_failure_at, next_attempt_at, reason, updated_at) "
            "VALUES (?, ?, 0, NULL, NULL, NULL, 'reset by operator', ?) "
            "ON CONFLICT(scope) DO UPDATE SET state=excluded.state, failures=0, "
            "opened_at=NULL, last_failure_at=NULL, next_attempt_at=NULL, "
            "reason=excluded.reason, updated_at=excluded.updated_at",
            (scope, BreakerState.CLOSED.value, now),
        )
        self._conn.commit()

    # ------------------------------------------------------------------ #
    # bounded diagnostics
    # ------------------------------------------------------------------ #

    @_threadsafe
    def summary(self) -> dict[str, Any]:
        """Bounded counts for health reporting (never content)."""
        def _count(sql: str, params: tuple[Any, ...] = ()) -> int:
            row = self._conn.execute(sql, params).fetchone()
            return int(row[0]) if row else 0

        return {
            "incidents_open": _count(
                "SELECT COUNT(*) FROM maintenance_incidents WHERE status='open'"),
            "incidents_escalated": _count(
                "SELECT COUNT(*) FROM maintenance_incidents WHERE status='escalated'"),
            "incidents_resolved": _count(
                "SELECT COUNT(*) FROM maintenance_incidents WHERE status='resolved'"),
            "repairs_proposed": _count(
                "SELECT COUNT(*) FROM maintenance_repairs WHERE state='proposed'"),
            "repairs_inflight": _count(
                "SELECT COUNT(*) FROM maintenance_repairs WHERE state IN ('applying','applied')"),
            "repairs_verified": _count(
                "SELECT COUNT(*) FROM maintenance_repairs WHERE state='verified'"),
            "repairs_failed": _count(
                "SELECT COUNT(*) FROM maintenance_repairs WHERE state='failed'"),
            "authorizations_pending": _count(
                "SELECT COUNT(*) FROM maintenance_authorizations WHERE status='pending'"),
            "breakers_open": _count(
                "SELECT COUNT(*) FROM maintenance_breakers WHERE state='open'"),
            "breakers_half_open": _count(
                "SELECT COUNT(*) FROM maintenance_breakers WHERE state='half_open'"),
        }


__all__ = [
    "SQLiteMaintenanceStore",
    "SCHEMA",
    "seconds_between",
    # re-exported so callers do not need two imports for the journal types
    "Incident", "RepairRecord", "MaintenanceAuthorization", "IncidentStatus",
    "RepairState", "RepairTier", "Reversibility", "AuthorizationStatus",
    "BreakerState", "Severity", "SignalKind", "FaultClass", "Temporal",
    "BlastRadius",
]
