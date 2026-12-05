"""System health reporting and repair history (ADR-TBD (Agent 8) D8).

Two surfaces, both bounded and read-only:

* :meth:`HealthReporter.report` - one JSON-serializable document describing
  the health of the system, what is currently wrong, what maintenance has
  done about it, and what is containing it from looping.
* :meth:`HealthReporter.history` - the repair journal: every attempt, its
  playbook, tier, state, authorization and the reason it ended where it did.

Neither surface can authorize anything.  A health report is a description; the
live policy and the approval queue remain the only sources of permission.
"""

from __future__ import annotations

from typing import Any, Callable

from arion.maintenance.models import (
    REPAIR_TERMINAL_STATES,
    AuthorizationStatus,
    HealthLevel,
    IncidentStatus,
    RepairState,
    bound_text,
)
from arion.maintenance.policy import MaintenancePolicy
from arion.state.models import utcnow

MAX_INCIDENTS = 20
MAX_REPAIRS = 20
MAX_AUTHORIZATIONS = 20
MAX_INDICATORS = 25
MAX_BUDGETS = 25
MAX_BREAKERS = 25

_NOTABLE_LEVELS = (HealthLevel.CRITICAL, HealthLevel.WARN, HealthLevel.UNKNOWN)


def _incident_view(incident: Any) -> dict[str, Any]:
    return {
        "incident_id": incident.incident_id,
        "incident_key": incident.incident_key,
        "signature": incident.signature,
        "detector_id": incident.detector_id,
        "kind": incident.kind.value,
        "severity": incident.severity.value,
        "status": incident.status.value,
        "summary": incident.summary,
        "subject_kind": incident.subject_kind,
        "subject_id": incident.subject_id,
        "fault_class": incident.fault_class.value if incident.fault_class else None,
        "temporal": incident.temporal.value if incident.temporal else None,
        "blast_radius": (incident.blast_radius.value
                         if incident.blast_radius else None),
        "confidence": incident.confidence,
        "rationale": list(incident.rationale)[:6],
        "observation_count": incident.observation_count,
        "consecutive_count": incident.consecutive_count,
        "first_seen_at": incident.first_seen_at,
        "last_seen_at": incident.last_seen_at,
        "resolution_reason": incident.resolution_reason,
        "last_repair_id": incident.last_repair_id,
        "evidence_digest": incident.evidence_digest,
    }


def _repair_view(repair: Any, incident: Any | None = None) -> dict[str, Any]:
    view = {
        "repair_id": repair.repair_id,
        "incident_id": repair.incident_id,
        "playbook_id": repair.playbook_id,
        "tier": repair.tier.value,
        "state": repair.state.value,
        "terminal": repair.state in REPAIR_TERMINAL_STATES,
        "params": dict(repair.params),
        "params_fingerprint": repair.params_fingerprint,
        "hypothesis_id": repair.hypothesis_id,
        "dry_run": dict(repair.dry_run),
        "rehearsal": dict(repair.rehearsal),
        "undo": dict(repair.undo),
        "authorization_id": repair.authorization_id,
        "authorized_by": repair.authorized_by,
        "error": repair.error,
        "created_at": repair.created_at,
        "applied_at": repair.applied_at,
        "completed_at": repair.completed_at,
    }
    if incident is not None:
        view["signature"] = incident.signature
        view["subject_kind"] = incident.subject_kind
        view["subject_id"] = incident.subject_id
    return view


class HealthReporter:
    """Bounded health + repair-history reporting over the maintenance journal."""

    def __init__(self, *, store: Any, policy: MaintenancePolicy,
                 clock: Callable[[], str] = utcnow) -> None:
        self._store = store
        self._policy = policy
        self._now = clock

    # ------------------------------------------------------------------ #
    # health
    # ------------------------------------------------------------------ #

    def report(self, *, observation: Any | None = None,
               now: str | None = None) -> dict[str, Any]:
        now = now or self._now()
        summary = self._store.summary()
        health: dict[str, Any] = {
            "overall_level": HealthLevel.UNKNOWN.value,
            "counts": {},
            "notable_indicators": [],
            "probe_errors": [],
            "observed_at": None,
        }
        if observation is not None:
            snapshot = observation.snapshot
            health = {
                "overall_level": snapshot.overall_level().value,
                "counts": snapshot.counts(),
                "notable_indicators": [
                    i.to_dict() for i in snapshot.indicators
                    if i.level in _NOTABLE_LEVELS
                ][:MAX_INDICATORS],
                "probe_errors": [e.to_dict() for e in snapshot.probe_errors],
                "observed_at": observation.observed_at,
            }
        open_incidents = self._store.list_incidents(
            status=IncidentStatus.OPEN, limit=MAX_INCIDENTS)
        escalated = self._store.list_incidents(
            status=IncidentStatus.ESCALATED, limit=MAX_INCIDENTS)
        pending = self._store.list_authorizations(
            status=AuthorizationStatus.PENDING, limit=MAX_AUTHORIZATIONS)
        repairs = self._store.list_repairs(limit=MAX_REPAIRS)
        incidents_by_id = {}
        for incident in self._store.list_incidents(limit=MAX_INCIDENTS * 4):
            incidents_by_id[incident.incident_id] = incident
        return {
            "generated_at": now,
            "policy": self._policy.to_dict(),
            "health": health,
            "summary": summary,
            "incidents": {
                "open": [_incident_view(i) for i in open_incidents],
                "escalated": [_incident_view(i) for i in escalated],
                "open_total": summary["incidents_open"],
                "escalated_total": summary["incidents_escalated"],
            },
            "repairs": {
                "recent": [
                    _repair_view(r, incidents_by_id.get(r.incident_id))
                    for r in repairs
                ],
                "counts": self.repair_counts(),
            },
            "authorizations": {
                "pending": [
                    {
                        "authorization_id": a.authorization_id,
                        "repair_id": a.repair_id,
                        "playbook_id": a.playbook_id,
                        "params_fingerprint": a.params_fingerprint,
                        "requested_by": a.requested_by,
                        "expires_at": a.expires_at,
                    }
                    for a in pending
                ],
                "pending_total": summary["authorizations_pending"],
            },
            "loop_containment": {
                "budgets": self._store.list_budgets()[:MAX_BUDGETS],
                "breakers": self._store.list_breakers()[:MAX_BREAKERS],
                "window_seconds": self._policy.window_seconds,
                "cooldown_seconds": self._policy.cooldown_seconds,
                "breaker_failure_threshold": self._policy.breaker_failure_threshold,
                "max_repairs_per_window": self._policy.max_repairs_per_window,
                "max_attempts_per_signature": self._policy.max_attempts_per_signature,
            },
        }

    # ------------------------------------------------------------------ #
    # history
    # ------------------------------------------------------------------ #

    def repair_counts(self) -> dict[str, int]:
        counts = {state.value: 0 for state in RepairState}
        for record in self._store.list_repairs(limit=1000):
            counts[record.state.value] += 1
        return counts

    def history(self, *, limit: int = 50, state: RepairState | str | None = None,
                incident_id: str | None = None) -> dict[str, Any]:
        limit = max(1, min(int(limit), 500))
        records = self._store.list_repairs(state=state, incident_id=incident_id,
                                           limit=limit)
        incidents = {i.incident_id: i
                     for i in self._store.list_incidents(limit=1000)}
        return {
            "count": len(records),
            "repairs": [_repair_view(r, incidents.get(r.incident_id))
                        for r in records],
            "counts": self.repair_counts(),
            "note": bound_text(
                "the repair journal is a record, not an authority: a row never "
                "grants permission and never re-runs anything", 300),
        }
