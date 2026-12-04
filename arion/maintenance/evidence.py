"""Bounded diagnostic evidence collection (ADR-TBD (Agent 8) D4).

Evidence is what a diagnosis is allowed to be based on.  It is collected from
durable state and live projections only, and it obeys the same disclosure
boundaries the rest of Arion already enforces:

* text is one-line, credential-redacted and length-bounded (ADR-034);
* resource identifiers are presented, never reproduced exactly (ADR-037);
* capability observations, prompts, model output, file contents, secrets and
  raw plan parameters never enter an evidence bundle (ADR-011/035);
* every section is bounded, and the durable projection is byte-bounded.

Evidence is **observational**: a bundle can justify a hypothesis, but nothing
in it can authorize a repair.
"""

from __future__ import annotations

from typing import Any

from arion.maintenance.indicators import ProbeContext
from arion.maintenance.models import (
    EvidenceBundle,
    FaultSignal,
    HealthLevel,
    IndicatorSnapshot,
    bound_list,
    bound_text,
    new_evidence_id,
)
from arion.resource_identifiers import present_resource

MAX_INDICATORS = 25
MAX_AUDIT_EVENTS = 20
MAX_SCHEDULER_EVENTS = 20
MAX_ROWS_PER_SECTION = 10
MAX_STEPS = 20


def _presented(kind: str | None, resource: str | None) -> dict[str, Any]:
    presentation = present_resource(kind, resource)
    return {
        "resource_kind": kind,
        "resource": presentation.display,
        "resource_fingerprint": presentation.fingerprint,
        "resource_redacted": presentation.redacted,
    }


def _project_event(event: Any) -> dict[str, Any]:
    detail = event.detail if isinstance(event.detail, dict) else {}
    projected: dict[str, Any] = {}
    for key in sorted(detail):
        value = detail[key]
        if isinstance(value, str):
            projected[key] = bound_text(value, 160)
        elif isinstance(value, (int, float, bool)) or value is None:
            projected[key] = value
        elif isinstance(value, (list, tuple)):
            projected[key] = bound_list(
                [bound_text(v, 80) if isinstance(v, str) else v for v in value], 10)
        elif isinstance(value, dict):
            projected[key] = {str(k): bound_text(v, 80) if isinstance(v, str) else v
                              for k, v in sorted(value.items()) if len(str(v)) <= 200}
    return {
        "id": event.id,
        "ts": event.ts,
        "kind": event.kind,
        "task_id": event.task_id,
        "step_id": event.step_id,
        "success": bool(event.success),
        "detail": projected,
    }


def _project_task(task: Any) -> dict[str, Any]:
    return {
        "task_id": task.id,
        "goal_id": task.goal_id,
        "status": task.status.value,
        "revision": task.revision,
        "current_step": task.current_step,
        "plan_version": task.plan_version,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "completed_at": task.completed_at,
        "error": bound_text(task.error or "", 300),
        "lock_wait": bool(task.lock_wait),
        # Deliberately NO params and NO results: a step's parameters can carry
        # file content and its result can carry capability output (ADR-035).
        "steps": [
            {
                "index": step.index,
                "capability": step.capability,
                "action": step.action,
                "status": step.status.value,
                "attempts": step.attempts,
                "max_attempts": step.max_attempts,
                "error": bound_text(step.error or "", 200),
            }
            for step in task.steps[:MAX_STEPS]
        ],
    }


def _project_goal(goal: Any) -> dict[str, Any]:
    blockers = []
    for blocker in bound_list(goal.blockers or [], 10):
        if not isinstance(blocker, dict):
            continue
        blockers.append({
            str(key): (bound_text(value, 160) if isinstance(value, str)
                       else bound_list(value, 10) if isinstance(value, (list, tuple))
                       else value)
            for key, value in sorted(blocker.items())
        })
    return {
        "goal_id": goal.id,
        "status": goal.status_value,
        "version": goal.version,
        "strategy": goal.strategy,
        "description": bound_text(goal.description, 200),
        "blockers": blockers,
        "last_replan_reason": bound_text(goal.last_replan_reason or "", 200),
        "created_at": goal.created_at,
        "updated_at": goal.updated_at,
    }


def _project_approval(request: Any) -> dict[str, Any]:
    projected = {
        "approval_id": request.approval_id,
        "task_id": request.task_id,
        "goal_id": request.goal_id,
        "step_index": request.step_index,
        "capability": request.capability,
        "action": request.action,
        "scope": request.scope,
        "risk": request.risk,
        "side_effects": request.side_effects,
        "status": request.status.value,
        "params_keys": bound_list(list(request.params_keys or []), 20),
        "created_at": request.created_at,
        "updated_at": request.updated_at,
        "expired_at": request.expired_at,
    }
    projected.update(_presented(request.resource_kind, request.resource))
    return projected


class EvidenceCollector:
    """Builds one bounded :class:`EvidenceBundle` for one fault signal."""

    def __init__(self, probe: ProbeContext) -> None:
        self._probe = probe

    # -- sections ---------------------------------------------------------- #

    def _indicators(self, signal: FaultSignal,
                    snapshot: IndicatorSnapshot) -> list[dict[str, Any]]:
        named = set(signal.indicators)
        selected = [i for i in snapshot.indicators if i.name in named]
        notable = [i for i in snapshot.indicators
                   if i.level in (HealthLevel.WARN, HealthLevel.CRITICAL, HealthLevel.UNKNOWN)
                   and i.name not in named]
        out = [i.to_dict() for i in selected] + [i.to_dict() for i in notable]
        return bound_list(out, MAX_INDICATORS)

    def _audit_events(self, signal: FaultSignal) -> list[dict[str, Any]]:
        storage = self._probe.storage
        reader = getattr(storage, "recent_audit_events", None)
        try:
            if callable(reader):
                events = reader(MAX_AUDIT_EVENTS * 5)
            else:
                events = storage.list_events()[-MAX_AUDIT_EVENTS * 5:]
        except Exception:
            return []
        subject = signal.subject_id
        related = [e for e in events
                   if subject and (e.task_id == subject or subject in str(e.detail))]
        chosen = related[-MAX_AUDIT_EVENTS:] if related else events[-MAX_AUDIT_EVENTS:]
        return [_project_event(e) for e in chosen]

    def _scheduler_events(self, signal: FaultSignal) -> list[dict[str, Any]]:
        storage = self._probe.storage
        reader = getattr(storage, "recent_scheduler_events", None)
        if not callable(reader):
            return []
        try:
            events = reader(limit=MAX_SCHEDULER_EVENTS * 5)
        except Exception:
            return []
        subject = signal.subject_id
        related = [e for e in events
                   if subject and subject in str(getattr(e, "detail", {}))]
        chosen = related[-MAX_SCHEDULER_EVENTS:] if related else events[-MAX_SCHEDULER_EVENTS:]
        return [_project_event(e) for e in chosen]

    def _rows(self, signal: FaultSignal) -> dict[str, list[dict[str, Any]]]:
        storage = self._probe.storage
        kind, subject = signal.subject_kind, signal.subject_id
        rows: dict[str, list[dict[str, Any]]] = {}
        try:
            if kind == "lock":
                locks = [lock for lock in storage.list() if lock.lock_id == subject]
                rows["mutation_locks"] = [{
                    "lock_id": lock.lock_id, "owner_id": lock.owner_id,
                    "capability": lock.capability, "action": lock.action,
                    "acquired_at": lock.acquired_at, "expires_at": lock.expires_at,
                    **_presented(lock.resource_kind, lock.resource),
                } for lock in locks[:MAX_ROWS_PER_SECTION]]
            elif kind == "goal_run_lease":
                locks = [lock for lock in storage.list(resource_kind="arion:goal-run")
                         if lock.lock_id == subject]
                rows["goal_run_leases"] = [{
                    "lock_id": lock.lock_id, "goal_id": lock.resource,
                    "owner_id": lock.owner_id, "acquired_at": lock.acquired_at,
                    "expires_at": lock.expires_at,
                } for lock in locks[:MAX_ROWS_PER_SECTION]]
            elif kind == "waiter":
                waiters = [w for w in storage.list_waiters() if w.waiter_id == subject]
                rows["lock_waiters"] = [{
                    "waiter_id": w.waiter_id, "task_id": w.task_id,
                    "goal_id": w.goal_id, "step_index": w.step_index, "seq": w.seq,
                    "enqueued_at": w.enqueued_at, "deadline": w.deadline,
                    "attempts": w.attempts, "status": w.status.value,
                    **_presented(w.resource_kind, w.resource),
                } for w in waiters[:MAX_ROWS_PER_SECTION]]
            elif kind == "work":
                work = storage.get_work(subject) if hasattr(storage, "get_work") else None
                rows["scheduler_work"] = [work.to_dict()] if work else []
            elif kind == "approval":
                request = (storage.get_request(subject)
                           if hasattr(storage, "get_request") else None)
                rows["approval_requests"] = ([_project_approval(request)]
                                             if request else [])
            elif kind == "recovery":
                record = (storage.get_recovery(subject)
                          if hasattr(storage, "get_recovery") else None)
                rows["mutation_recoveries"] = [{
                    "recovery_id": record.recovery_id, "task_id": record.task_id,
                    "goal_id": record.goal_id, "step_index": record.step_index,
                    "capability": record.capability, "action": record.action,
                    "reason": bound_text(record.reason, 200),
                    "status": record.status.value, "created_at": record.created_at,
                    **_presented(None, record.resource),
                }] if record else []
            elif kind == "goal":
                goal = storage.load_goal(subject)
                rows["goals"] = [_project_goal(goal)] if goal else []
            elif kind == "task":
                task = storage.load_task(subject)
                rows["tasks"] = [_project_task(task)] if task else []
            elif kind == "delivery":
                delivery = (storage.get_webhook_delivery(subject)
                            if hasattr(storage, "get_webhook_delivery") else None)
                rows["webhook_deliveries"] = ([delivery.public_dict()]
                                              if delivery else [])
        except Exception as exc:
            rows["collection_errors"] = [{
                "error_type": type(exc).__name__,
                "detail": bound_text(exc, 200),
            }]
        return rows

    def _configuration(self) -> dict[str, Any]:
        probe = self._probe
        policy = probe.policy or getattr(probe.engine, "policy", None)
        registry = probe.registry or getattr(probe.engine, "registry", None)
        engine = probe.engine
        config: dict[str, Any] = {
            "policy_allowed_scopes": sorted(getattr(policy, "allowed_scopes", []) or []),
            "policy_denied_scopes": sorted(getattr(policy, "denied_scopes", []) or []),
            "policy_boundaries": sorted(getattr(policy, "boundaries", {}) or {}),
            "registered_capabilities": sorted(registry.list()) if registry else [],
            "approval_ttl_configured": getattr(engine, "approval_ttl_seconds", None) is not None,
            "lock_wait_max_seconds": getattr(engine, "lock_wait_max_seconds", None),
            "scheduler_global_max": (
                probe.storage.get_scheduler_global_max()
                if hasattr(probe.storage, "get_scheduler_global_max") else None
            ),
            "model_provider_enabled": bool(getattr(probe.model_config, "enabled", False)),
            "webhook_enabled": bool(getattr(probe.webhook_config, "enabled", False)),
            "maintenance_enabled": bool(getattr(probe.maintenance_policy, "enabled", False)),
            "thresholds": probe.thresholds.to_dict(),
        }
        return config

    def _errors(self, snapshot: IndicatorSnapshot) -> list[dict[str, Any]]:
        return [{
            "probe": error.probe,
            "error_type": error.error_type,
            "detail": bound_text(error.detail, 200),
        } for error in snapshot.probe_errors]

    # -- entry point ------------------------------------------------------- #

    def collect(
        self,
        signal: FaultSignal,
        snapshot: IndicatorSnapshot,
        *,
        now: str,
        notes: tuple[str, ...] = (),
    ) -> EvidenceBundle:
        return EvidenceBundle(
            evidence_id=new_evidence_id(),
            incident_key=signal.incident_key,
            signature=signal.signature,
            collected_at=now,
            indicators=tuple(self._indicators(signal, snapshot)),
            audit_events=tuple(self._audit_events(signal)),
            scheduler_events=tuple(self._scheduler_events(signal)),
            rows=self._rows(signal),
            configuration=self._configuration(),
            errors=tuple(self._errors(snapshot)),
            notes=(
                "evidence is observational; it never authorizes a repair",
                "resources are presented, never reproduced exactly (ADR-037)",
                *notes,
            ),
        )
