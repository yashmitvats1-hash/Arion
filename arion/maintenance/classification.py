"""Deterministic fault classification (ADR-TBD (Agent 8) D3).

Classification answers four orthogonal questions about one fault signature:

* **class** - transient / persistent / configuration / dependency / logic
  (exactly one primary class, assigned by an ordered, inspectable rule table);
* **temporal** - one-shot / recurring / persistent (derived from durable
  observation history, so a restart cannot make a persistent fault look new);
* **blast radius** - what the fault can affect;
* **confidence** - a deterministic number in [0, 1], never a model opinion.

The five classes are assigned by a fixed precedence that reflects how each
class constrains repair:

1. **logic** - an internal invariant was violated.  No automatic repair can be
   correct, because the system's own model of itself is wrong.
2. **configuration** - the inputs an operator controls are wrong or missing.
   Repair is a configuration change, which is a human decision.
3. **dependency** - an adjacent or external component misbehaves.  Repair may
   be possible (retry, reclaim) but the fault is not Arion's own state.
4. **persistent** - the condition does not clear on its own.
5. **transient** - a lease holder crashed or stalled; the row is provably dead.

Precedence matters: a recurring transient lease expiry is classified
``persistent`` (rule R-PERS-003) *and* keeps the ``transient`` tag, so the
repair catalog can still see what kind of row it is while the loop safeguards
treat it as persistent.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from arion.maintenance.indicators import age_seconds
from arion.maintenance.models import (
    BlastRadius,
    FaultClass,
    FaultClassification,
    FaultSignal,
    IndicatorSnapshot,
    Temporal,
    bound_text,
)

#: Observations (or age) after which a fault is treated as persistent.
PERSISTENCE_OBSERVATIONS = 3
PERSISTENCE_SECONDS = 900.0

LOGIC_SIGNATURES = frozenset({
    "scheduler.orphan_work_row",
    "scheduler.terminal_task_live_work",
    "approval.orphan_awaiting_task",
    "task.revision_zero",
    "config.planner_contract_violated",
    "goal.planner_contract_blocked",
    "maintenance.probe_failed",
    "maintenance.detector_failed",
    "maintenance.inflight_repair",
})

CONFIGURATION_SIGNATURES = frozenset({
    "goal.blocked_missing_capability",
    "config.scheduler_infeasible",
    "approval.expiry_policy_missing",
})

DEPENDENCY_SIGNATURES = frozenset({
    "events.sink_failure",
    "model.provider_error",
    "notifications.dead_letter",
    "notifications.delivery_backlog",
    "storage.integrity_failed",
})

TRANSIENT_SIGNATURES = frozenset({
    "lock.expired_lease",
    "lock.waiter_overdue",
    "scheduler.expired_work_lease",
    "scheduler.dead_scheduler_queue",
    "goal_run.expired_lease",
    "notifications.stale_delivery_claim",
})

PERSISTENT_SIGNATURES = frozenset({
    "approval.stale_pending",
    "task.stuck_running",
    "scheduler.queue_starvation",
    "scheduler.failure_burst",
    "memory.learning_backlog",
    "notifications.worker_down",
    "storage.wal_bloat",
    "storage.db_growth",
    "runtime.component_unhealthy",
    "recovery.unacknowledged",
    "goal.stale_lock_blocker",
    "cognition.stale_facts",
    "maintenance.breaker_open",
    "maintenance.pending_authorization",
})

#: Typed internal-invariant errors that are always logic faults when they
#: appear in evidence (the system broke its own contract).
INVARIANT_ERROR_TYPES = frozenset({
    "TaskStateError", "GoalStateError", "GoalPlanLineageError",
    "CapabilityDeclarationError", "ResourceDeclarationError",
    "ObservationContractError", "VerificationResolutionError",
    "SchedulerStateError", "MaintenanceStateError", "AssertionError",
})

BLAST_RADIUS_BY_SIGNATURE: dict[str, BlastRadius] = {
    "lock.expired_lease": BlastRadius.GOAL,
    "lock.waiter_overdue": BlastRadius.TASK,
    "scheduler.expired_work_lease": BlastRadius.TASK,
    "scheduler.dead_scheduler_queue": BlastRadius.SUBSYSTEM,
    "goal_run.expired_lease": BlastRadius.GOAL,
    "approval.stale_pending": BlastRadius.TASK,
    "approval.orphan_awaiting_task": BlastRadius.TASK,
    "approval.expiry_policy_missing": BlastRadius.SUBSYSTEM,
    "recovery.unacknowledged": BlastRadius.GOAL,
    "goal.blocked_missing_capability": BlastRadius.GOAL,
    "goal.planner_contract_blocked": BlastRadius.GOAL,
    "goal.stale_lock_blocker": BlastRadius.GOAL,
    "task.stuck_running": BlastRadius.TASK,
    "task.revision_zero": BlastRadius.TASK,
    "scheduler.orphan_work_row": BlastRadius.SUBSYSTEM,
    "scheduler.terminal_task_live_work": BlastRadius.TASK,
    "scheduler.queue_starvation": BlastRadius.SUBSYSTEM,
    "scheduler.failure_burst": BlastRadius.SUBSYSTEM,
    "events.sink_failure": BlastRadius.SUBSYSTEM,
    "model.provider_error": BlastRadius.SUBSYSTEM,
    "notifications.stale_delivery_claim": BlastRadius.SUBSYSTEM,
    "notifications.dead_letter": BlastRadius.SUBSYSTEM,
    "notifications.delivery_backlog": BlastRadius.SUBSYSTEM,
    "notifications.worker_down": BlastRadius.SUBSYSTEM,
    "storage.integrity_failed": BlastRadius.SYSTEM,
    "storage.wal_bloat": BlastRadius.SYSTEM,
    "storage.db_growth": BlastRadius.SYSTEM,
    "memory.learning_backlog": BlastRadius.SUBSYSTEM,
    "cognition.stale_facts": BlastRadius.SUBSYSTEM,
    "config.scheduler_infeasible": BlastRadius.SUBSYSTEM,
    "config.planner_contract_violated": BlastRadius.SUBSYSTEM,
    "runtime.component_unhealthy": BlastRadius.SYSTEM,
    "maintenance.probe_failed": BlastRadius.SYSTEM,
    "maintenance.detector_failed": BlastRadius.SYSTEM,
    "maintenance.inflight_repair": BlastRadius.SYSTEM,
}


@dataclass(frozen=True)
class IncidentHistory:
    """Durable observation history for one incident key."""

    observation_count: int = 1
    consecutive_count: int = 1
    first_seen_at: str | None = None
    prior_repair_attempts: int = 0
    prior_failed_repairs: int = 0
    reopened_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "observation_count": self.observation_count,
            "consecutive_count": self.consecutive_count,
            "first_seen_at": self.first_seen_at,
            "prior_repair_attempts": self.prior_repair_attempts,
            "prior_failed_repairs": self.prior_failed_repairs,
            "reopened_count": self.reopened_count,
        }


@dataclass(frozen=True)
class ClassificationInput:
    """Everything one classification decision may read."""

    signal: FaultSignal
    snapshot: IndicatorSnapshot
    history: IncidentHistory
    now: str


@dataclass(frozen=True)
class ClassificationRule:
    """One ordered, inspectable classification rule."""

    rule_id: str
    fault_class: FaultClass
    base_confidence: float
    rationale: str
    matches: Callable[[ClassificationInput], bool]

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "fault_class": self.fault_class.value,
            "base_confidence": self.base_confidence,
            "rationale": self.rationale,
        }


def _detail_error_types(inp: ClassificationInput) -> set[str]:
    detail = inp.signal.detail
    found: set[str] = set()
    for key in ("error_type", "error_class", "exception_type"):
        value = detail.get(key)
        if isinstance(value, str):
            found.add(value)
    errors = detail.get("errors")
    if isinstance(errors, (list, tuple)):
        for entry in errors:
            if isinstance(entry, dict) and isinstance(entry.get("error_type"), str):
                found.add(entry["error_type"])
    return found


def _provider_categories(inp: ClassificationInput) -> set[str]:
    categories = inp.signal.detail.get("categories")
    if isinstance(categories, (list, tuple, set, frozenset)):
        return {str(c) for c in categories}
    return set()


def _build_rules() -> tuple[ClassificationRule, ...]:
    return (
        ClassificationRule(
            "R-LOGIC-001", FaultClass.LOGIC, 0.9,
            "signature names an internal invariant violation",
            lambda inp: inp.signal.signature in LOGIC_SIGNATURES,
        ),
        ClassificationRule(
            "R-LOGIC-002", FaultClass.LOGIC, 0.85,
            "evidence carries a typed internal-invariant error",
            lambda inp: bool(_detail_error_types(inp) & INVARIANT_ERROR_TYPES),
        ),
        ClassificationRule(
            "R-CONFIG-001", FaultClass.CONFIGURATION, 0.85,
            "signature names an operator-controlled configuration gap",
            lambda inp: inp.signal.signature in CONFIGURATION_SIGNATURES,
        ),
        ClassificationRule(
            "R-CONFIG-002", FaultClass.CONFIGURATION, 0.8,
            "model provider rejected credentials or request configuration",
            lambda inp: (inp.signal.signature == "model.provider_error"
                         and bool(_provider_categories(inp)
                                  & {"provider_auth", "provider_config"})),
        ),
        ClassificationRule(
            "R-DEP-001", FaultClass.DEPENDENCY, 0.75,
            "signature names an adjacent or external dependency",
            lambda inp: inp.signal.signature in DEPENDENCY_SIGNATURES,
        ),
        ClassificationRule(
            "R-DEP-002", FaultClass.DEPENDENCY, 0.75,
            "model provider was unavailable, rate-limited or malformed",
            lambda inp: (inp.signal.signature == "model.provider_error"
                         and bool(_provider_categories(inp)
                                  & {"provider_unavailable", "provider_rate_limit",
                                     "malformed_response"})),
        ),
        ClassificationRule(
            "R-PERS-003", FaultClass.PERSISTENT, 0.8,
            "the fault recurred after a repair or a previous repair failed",
            lambda inp: (inp.history.reopened_count > 0
                         or inp.history.prior_failed_repairs > 0),
        ),
        ClassificationRule(
            "R-PERS-001", FaultClass.PERSISTENT, 0.75,
            "signature names a condition that does not clear without intervention",
            lambda inp: inp.signal.signature in PERSISTENT_SIGNATURES,
        ),
        ClassificationRule(
            "R-PERS-002", FaultClass.PERSISTENT, 0.7,
            f"observed in {PERSISTENCE_OBSERVATIONS}+ consecutive passes or for "
            f"{PERSISTENCE_SECONDS:.0f}s+",
            lambda inp: (inp.history.consecutive_count >= PERSISTENCE_OBSERVATIONS
                         or _history_age(inp) >= PERSISTENCE_SECONDS),
        ),
        ClassificationRule(
            "R-TRANS-001", FaultClass.TRANSIENT, 0.8,
            "signature names a lease or claim whose holder is provably gone",
            lambda inp: inp.signal.signature in TRANSIENT_SIGNATURES,
        ),
        ClassificationRule(
            "R-TRANS-002", FaultClass.TRANSIENT, 0.6,
            "first observation with no recurrence evidence",
            lambda inp: (inp.history.observation_count <= 1
                         and inp.history.reopened_count == 0),
        ),
    )


def _history_age(inp: ClassificationInput) -> float:
    if not inp.history.first_seen_at:
        return 0.0
    return age_seconds(inp.history.first_seen_at, inp.now) or 0.0


CLASSIFICATION_RULES: tuple[ClassificationRule, ...] = _build_rules()


def _derive_temporal(inp: ClassificationInput) -> Temporal:
    if inp.history.reopened_count > 0:
        return Temporal.RECURRING
    if (inp.history.consecutive_count >= PERSISTENCE_OBSERVATIONS
            or _history_age(inp) >= PERSISTENCE_SECONDS):
        return Temporal.PERSISTENT
    return Temporal.ONE_SHOT


def classify(inp: ClassificationInput) -> FaultClassification:
    """Assign the primary class and the orthogonal axes, deterministically."""
    matched = [rule for rule in CLASSIFICATION_RULES if rule.matches(inp)]
    rationale: list[str] = []
    tags: set[str] = set()
    if matched:
        primary = matched[0]
        fault_class = primary.fault_class
        confidence = primary.base_confidence
        rationale.append(f"{primary.rule_id}: {primary.rationale}")
        for rule in matched[1:]:
            tags.add(rule.fault_class.value)
            if rule.fault_class is not primary.fault_class:
                rationale.append(f"also {rule.rule_id} ({rule.fault_class.value})")
    else:  # pragma: no cover - the table ends in a catch-all rule
        fault_class = FaultClass.TRANSIENT
        confidence = 0.5
        rationale.append("R-DEFAULT: no rule matched; treated as transient")
    if fault_class is FaultClass.TRANSIENT and _derive_temporal(inp) is Temporal.PERSISTENT:
        tags.add(FaultClass.PERSISTENT.value)

    history = inp.history
    if history.consecutive_count >= 2:
        confidence += 0.05
        rationale.append(f"observed in {history.consecutive_count} consecutive passes")
    if history.reopened_count > 0:
        confidence -= 0.1
        rationale.append(f"reopened {history.reopened_count} time(s) after resolution")
    if history.prior_failed_repairs > 0:
        confidence -= 0.1
        rationale.append(f"{history.prior_failed_repairs} previous repair(s) failed")
    confidence = max(0.05, min(0.99, confidence))

    blast_radius = BLAST_RADIUS_BY_SIGNATURE.get(
        inp.signal.signature, BlastRadius.SUBSYSTEM)
    return FaultClassification(
        fault_class=fault_class,
        temporal=_derive_temporal(inp),
        blast_radius=blast_radius,
        severity=inp.signal.severity,
        confidence=confidence,
        rationale=tuple(bound_text(r, 240) for r in rationale),
        tags=tuple(sorted(tags)),
    )


def classify_signal(
    signal: FaultSignal,
    snapshot: IndicatorSnapshot,
    *,
    now: str,
    history: IncidentHistory | None = None,
) -> FaultClassification:
    """Convenience wrapper used by the read-only diagnostic surface."""
    return classify(ClassificationInput(
        signal=signal,
        snapshot=snapshot,
        history=history or IncidentHistory(),
        now=now,
    ))
