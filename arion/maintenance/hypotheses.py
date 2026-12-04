"""Repair hypothesis generation (ADR-TBD (Agent 8) D5).

A *hypothesis* is a falsifiable statement about why a fault exists and which
playbook (if any) could address it.  Generation is deterministic and
model-free: the same evidence always yields the same ordered list, so an
operator can reproduce a diagnosis from the stored bundle.

The generator is the only place that turns evidence into a repair proposal,
and it is deliberately conservative:

* a hypothesis may only name a playbook from the closed catalog;
* a hypothesis for a self-referential fault never names an executable playbook;
* a forbidden playbook is never emitted - it is only *named in a refusal*;
* every hypothesis carries the observation that would **falsify** it, so a
  repair that does not change that observation is known to have failed.

The hypothesis is not an authorization.  It records what should be tried and
why; the executor decides whether it may be tried at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from arion.maintenance.classification import (
    DEPENDENCY_SIGNATURES,
    LOGIC_SIGNATURES,
    PERSISTENT_SIGNATURES,
    TRANSIENT_SIGNATURES,
    IncidentHistory,
)
from arion.maintenance.detectors import SELF_REFERENCE_SIGNATURES
from arion.maintenance.models import (
    EvidenceBundle,
    FaultClassification,
    FaultSignal,
    Hypothesis,
    RepairPlan,
    bound_list,
    bound_text,
    new_hypothesis_id,
)
from arion.maintenance.playbooks import Playbook, playbooks_for_signature

#: Below this confidence a hypothesis is advisory only (never auto-proposed).
MIN_PROPOSABLE_CONFIDENCE = 0.5

#: Playbooks that operate over subsystem-wide state and take no subject id.
PARAMETERLESS_PLAYBOOKS: frozenset[str] = frozenset({
    "PB-CHECKPOINT-WAL",
    "PB-LEARNING-CATCHUP",
    "PB-RESTART-NOTIFICATION-WORKER",
    "PB-PRUNE-SCHEDULER-EVENTS",
})

#: Evidence keys that identify the single subject a playbook needs as a param.
SUBJECT_PARAM_BY_KIND: dict[str, str] = {
    "lock": "lock_id",
    "goal_run_lease": "lock_id",
    "waiter": "waiter_id",
    "work": "work_id",
    "scheduler": "scheduler_id",
    "approval": "approval_id",
    "recovery": "recovery_id",
    "goal": "goal_id",
    "task": "task_id",
    "delivery": "delivery_id",
}


@dataclass(frozen=True)
class HypothesisContext:
    """Everything one diagnosis may read (all observational)."""

    signal: FaultSignal
    classification: FaultClassification
    evidence: EvidenceBundle
    history: IncidentHistory
    now: str


@dataclass(frozen=True)
class Diagnosis:
    """The ordered result of one hypothesis pass."""

    hypotheses: tuple[Hypothesis, ...]
    recommended: RepairPlan | None
    refusals: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "hypotheses": [h.to_dict() for h in self.hypotheses],
            "recommended": self.recommended.to_dict() if self.recommended else None,
            "refusals": list(self.refusals),
        }


def _detail(signal: FaultSignal, key: str, default: Any = None) -> Any:
    value = signal.detail.get(key, default)
    return value


def _evidence_row(evidence: EvidenceBundle, section: str) -> dict[str, Any] | None:
    rows = evidence.rows.get(section) or []
    return rows[0] if rows else None


def _support(evidence: EvidenceBundle, names: tuple[str, ...]) -> list[str]:
    out: list[str] = []
    for indicator in evidence.indicators:
        if indicator.get("name") in names:
            out.append(bound_text(
                f"{indicator.get('name')}={indicator.get('value')} "
                f"({indicator.get('level')})", 200))
    return out


# --------------------------------------------------------------------------- #
# per-signature cause descriptions and falsification tests
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class _Cause:
    """A cause statement, its falsifier and the evidence it rests on."""

    text: str
    falsification: str
    support_indicators: tuple[str, ...] = ()
    contradicting: tuple[str, ...] = ()


def _cause_for(signal: FaultSignal, evidence: EvidenceBundle) -> _Cause:
    signature = signal.signature
    if signature == "lock.expired_lease":
        return _Cause(
            "the mutation lock's owner crashed or stalled and its lease elapsed; "
            "the resource is wedged until the dead lease is reclaimed",
            "falsified if the lock row is gone or a live lease holds the resource",
            ("locks.expired_count",),
        )
    if signature == "lock.waiter_overdue":
        return _Cause(
            "a queued waiter passed its deadline without acquiring the lock, so it "
            "can never acquire and is holding a FIFO position",
            "falsified if the waiter is no longer queued",
            ("locks.waiters_overdue",),
        )
    if signature == "scheduler.expired_work_lease":
        return _Cause(
            "the worker that claimed this work row stopped renewing its lease, so "
            "the RUNNING row is owned by a process that is no longer executing it",
            "falsified if the work row is no longer RUNNING or a live lease holds it",
            ("scheduler.expired_work_leases",),
        )
    if signature == "scheduler.dead_scheduler_queue":
        return _Cause(
            "the scheduler that admitted these rows has no live registration, so its "
            "queued work can never be claimed",
            "falsified if no queued rows remain for that scheduler",
            ("scheduler.dead_scheduler_queued",),
        )
    if signature == "goal_run.expired_lease":
        return _Cause(
            "the process holding the per-goal run lease is gone; the lease only "
            "prevents a second concurrent run",
            "falsified if the lease row is gone or a live lease exists",
            ("locks.internal_expired_count",),
        )
    if signature == "notifications.stale_delivery_claim":
        return _Cause(
            "a delivery worker claimed this delivery and died or overran its lease; "
            "the claim blocks any other worker from sending it",
            "falsified if the delivery is no longer DELIVERING",
            ("notifications.stale_claims",),
        )
    if signature == "approval.stale_pending":
        return _Cause(
            "the approval has outlived the configured TTL and was never swept, so a "
            "task waits on an authorization that should have expired",
            "falsified if no PENDING approval older than the TTL remains",
            ("approvals.expired_unswept_count",),
        )
    if signature == "notifications.dead_letter":
        return _Cause(
            "the receiver rejected or dropped the delivery until its retry budget was "
            "exhausted; the frozen body and destination are unchanged",
            "falsified if the delivery leaves the dead-letter state",
            ("notifications.dead_letter_count",),
        )
    if signature == "storage.wal_bloat":
        return _Cause(
            "committed frames accumulated in the write-ahead log because no checkpoint "
            "has run since the last write burst",
            "falsified if the WAL falls below the configured threshold",
            ("storage.wal_bytes",),
        )
    if signature == "memory.learning_backlog":
        return _Cause(
            "the process crashed between the durable terminal task save and the "
            "episode write, so experience for those tasks was lost",
            "falsified if the backlog drops below the warn threshold",
            ("memory.learning_backlog",),
        )
    if signature == "notifications.worker_down":
        return _Cause(
            "the delivery worker thread is not running although deliveries are "
            "enabled, so nothing will claim pending deliveries",
            "falsified if the worker thread is running",
            ("notifications.worker_running",),
        )
    if signature == "storage.db_growth":
        return _Cause(
            "scheduler telemetry accumulated beyond the retention window, growing the "
            "database file",
            "falsified if no telemetry older than the retention cutoff remains",
            ("storage.db_bytes",),
        )
    # Non-repairable signatures: name the cause, refuse the repair.
    if signature in SELF_REFERENCE_SIGNATURES:
        return _Cause(
            "the maintenance subsystem itself reported a fault; repairing its own "
            "diagnostics could hide the fault",
            "falsified if the maintenance fault clears without a repair",
        )
    if signature in LOGIC_SIGNATURES:
        return _Cause(
            "durable state contradicts an invariant the system believes about itself; "
            "the correct repair is a code fix plus a regression test",
            "falsified if the invariant holds on a fresh read",
        )
    if signature in DEPENDENCY_SIGNATURES:
        return _Cause(
            "an adjacent or external dependency is failing; Arion's own durable state "
            "is internally consistent",
            "falsified if the dependency recovers and the condition clears",
        )
    if signature in PERSISTENT_SIGNATURES:
        return _Cause(
            "the condition does not clear without intervention",
            "falsified if the condition is absent in a later observation",
        )
    if signature in TRANSIENT_SIGNATURES:
        return _Cause(
            "the holder of a lease or claim is provably gone",
            "falsified if the row is gone or a live lease holds it",
        )
    return _Cause(
        f"observed condition {signature} with no dedicated cause rule",
        "falsified if the condition is absent in a later observation",
    )


def _params_for(playbook: Playbook, signal: FaultSignal,
                evidence: EvidenceBundle) -> dict[str, Any] | None:
    """The exact, bounded parameter set a playbook needs (or None if unknown)."""
    if playbook.playbook_id in PARAMETERLESS_PLAYBOOKS:
        return {}
    param = SUBJECT_PARAM_BY_KIND.get(signal.subject_kind)
    if param is None:
        return None
    if not signal.subject_id:
        return None
    params: dict[str, Any] = {param: signal.subject_id}
    if playbook.playbook_id == "PB-EXPIRE-STALE-APPROVALS":
        params["approval_ids"] = [signal.subject_id]
    return params


# --------------------------------------------------------------------------- #
# generator
# --------------------------------------------------------------------------- #


class HypothesisGenerator:
    """Deterministic, model-free hypothesis generation over one evidence bundle."""

    def generate(self, ctx: HypothesisContext) -> Diagnosis:
        signal = ctx.signal
        cause = _cause_for(signal, ctx.evidence)
        candidates = playbooks_for_signature(signal.signature)
        hypotheses: list[Hypothesis] = []
        refusals: list[str] = []
        executable: list[tuple[Hypothesis, Playbook]] = []

        self_referential = signal.signature in SELF_REFERENCE_SIGNATURES
        if self_referential:
            refusals.append(
                f"{signal.signature} is self-referential: the maintenance subsystem "
                "may never repair its own diagnostics"
            )
        if signal.signature in LOGIC_SIGNATURES:
            refusals.append(
                f"{signal.signature} is a logic fault: no automatic repair is correct"
            )

        base = ctx.classification.confidence
        for playbook in candidates:
            if playbook.tier.value == "forbidden":
                continue
            supporting = _support(ctx.evidence, cause.support_indicators)
            contradicting = list(cause.contradicting)
            confidence = base
            if playbook.apply is None:
                # Guidance-only playbook: the hypothesis explains the cause and
                # names the human action, but nothing can be executed.
                confidence = max(0.05, confidence - 0.1)
            if ctx.history.prior_failed_repairs > 0:
                confidence = max(0.05, confidence - 0.15)
                contradicting.append(
                    f"{ctx.history.prior_failed_repairs} previous repair(s) for this "
                    "incident failed")
            if ctx.history.reopened_count > 0:
                confidence = max(0.05, confidence - 0.1)
                contradicting.append(
                    f"incident reopened {ctx.history.reopened_count} time(s) after "
                    "resolution")
            hypothesis = Hypothesis(
                hypothesis_id=new_hypothesis_id(),
                signature=signal.signature,
                cause=bound_text(cause.text, 400),
                playbook_id=playbook.playbook_id,
                confidence=round(min(0.99, confidence), 4),
                supporting=tuple(bound_list(supporting, 10)),
                contradicting=tuple(bound_list(contradicting, 10)),
                falsification=bound_text(cause.falsification, 300),
                blast_radius=playbook.blast_radius,
            )
            hypotheses.append(hypothesis)
            if playbook.apply is not None and not self_referential:
                executable.append((hypothesis, playbook))

        hypotheses.sort(key=lambda h: (-h.confidence, h.playbook_id or ""))
        recommended: RepairPlan | None = None
        if self_referential or signal.signature in LOGIC_SIGNATURES:
            executable = []
        for hypothesis, playbook in executable:
            params = _params_for(playbook, signal, ctx.evidence)
            if params is None:
                refusals.append(
                    f"{playbook.playbook_id} needs a parameter this diagnosis cannot "
                    f"derive from subject kind {signal.subject_kind!r}")
                continue
            if hypothesis.confidence < MIN_PROPOSABLE_CONFIDENCE:
                refusals.append(
                    f"{playbook.playbook_id} not proposed: confidence "
                    f"{hypothesis.confidence} is below {MIN_PROPOSABLE_CONFIDENCE}")
                continue
            recommended = RepairPlan(
                playbook_id=playbook.playbook_id,
                params=params,
                tier=playbook.tier,
                reversibility=playbook.reversibility,
                blast_radius=playbook.blast_radius,
                incident_key=signal.incident_key,
                hypothesis_id=hypothesis.hypothesis_id,
                rationale=bound_text(
                    f"{hypothesis.cause} [{playbook.playbook_id}]", 300),
            )
            break
        if not hypotheses:
            refusals.append(f"no playbook in the catalog addresses {signal.signature}")
        return Diagnosis(
            hypotheses=tuple(hypotheses),
            recommended=recommended,
            refusals=tuple(bound_list([bound_text(r, 300) for r in refusals], 10)),
        )
