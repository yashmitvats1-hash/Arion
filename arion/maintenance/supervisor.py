"""The maintenance supervisor: one bounded observe/diagnose/repair pass.

The supervisor is the only component that sequences the subsystem, and it is
deliberately thin.  It never decides anything itself: detection is a catalog of
deterministic rules, classification is an ordered table, hypotheses come from a
model-free generator, and every state change goes through the guarded executor.

One pass:

1. **Observe** - run the read-only probes once, run the detectors once, and
   journal one deduplicated incident per signal (bounded by
   ``max_incidents_per_run``).
2. **Reconcile** - resolve incidents whose condition is gone; escalate an
   incident whose condition survived a repair that already reached a terminal
   state.  A pass with probe errors resolves nothing: if the subsystem could
   not see everything, it does not conclude that anything cleared.
3. **Diagnose** - for an incident with no repair yet, generate hypotheses from
   bounded evidence.
4. **Repair** - only when explicitly requested AND the policy is enabled:
   propose at most one repair per incident, and execute it through the guarded
   executor, bounded by ``max_repairs_per_run``.

Authority notes:

* ``observe(record=False)`` writes NOTHING - not even the journal - and is
  what the read-only ``status`` surface uses.
* Journaling an incident is not a repair: it touches only the maintenance
  tables, never an authority table.
* The supervisor never re-runs tasks, goals or capabilities.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, replace
from typing import Any, Callable

from arion.maintenance.classification import IncidentHistory, classify_signal
from arion.maintenance.detectors import run_detectors
from arion.maintenance.evidence import EvidenceCollector
from arion.maintenance.executor import (
    ExecutionOutcome,
    RepairEnvironment,
    RepairExecutor,
)
from arion.maintenance.hypotheses import Diagnosis, HypothesisContext, HypothesisGenerator
from arion.maintenance.indicators import ProbeContext, collect_indicators
from arion.maintenance.models import (
    REPAIR_TERMINAL_STATES,
    SEVERITY_ORDER,
    FaultSignal,
    Incident,
    IndicatorSnapshot,
    RepairState,
    RepairTier,
    SignalKind,
    bound_text,
)
from arion.maintenance.playbooks import Playbook, RepairContext
from arion.maintenance.policy import MaintenancePolicy
from arion.observability.events import AuditEvent, EventLogger
from arion.state.models import utcnow

#: Repairs that ended without clearing the condition; the incident is handed
#: to a human instead of being retried automatically.
_UNRESOLVED_TERMINAL_STATES = frozenset({
    RepairState.VERIFIED, RepairState.REFUSED, RepairState.FAILED,
    RepairState.ROLLED_BACK, RepairState.ESCALATED,
})

#: Outcomes that escalate the incident immediately (the attempt itself failed).
_FAILED_OUTCOME_STATES = frozenset({
    RepairState.FAILED, RepairState.ROLLED_BACK, RepairState.ESCALATED,
})


@dataclass(frozen=True)
class Observation:
    """The read side of one pass."""

    observed_at: str
    snapshot: IndicatorSnapshot
    signals: tuple[FaultSignal, ...]
    incidents: tuple[Incident, ...] = ()
    resolved: tuple[str, ...] = ()
    escalated: tuple[str, ...] = ()
    recorded: bool = True
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "observed_at": self.observed_at,
            "recorded": self.recorded,
            "overall_level": self.snapshot.overall_level().value,
            "counts": self.snapshot.counts(),
            "probe_errors": [e.to_dict() for e in self.snapshot.probe_errors],
            "signals": [s.to_dict() for s in self.signals],
            "incidents": [i.to_dict() for i in self.incidents],
            "resolved": list(self.resolved),
            "escalated": list(self.escalated),
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class MaintenanceRunResult:
    """Everything one supervisor pass did (bounded, JSON-serializable)."""

    observed_at: str
    observation: Observation
    diagnoses: tuple[tuple[str, Diagnosis], ...] = ()
    outcomes: tuple[ExecutionOutcome, ...] = ()
    escalated: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    duration_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "observed_at": self.observed_at,
            "duration_ms": self.duration_ms,
            "observation": self.observation.to_dict(),
            "diagnoses": {incident_id: diagnosis.to_dict()
                          for incident_id, diagnosis in self.diagnoses},
            "outcomes": [o.to_dict() for o in self.outcomes],
            "escalated": list(self.escalated),
            "warnings": list(self.warnings),
        }


def _severity_rank(incident: Incident) -> tuple[int, str, str]:
    return (-SEVERITY_ORDER[incident.severity], incident.signature, incident.subject_id)


class MaintenanceSupervisor:
    """Sequences one bounded maintenance pass over a wired Arion instance."""

    def __init__(
        self,
        *,
        probe: ProbeContext,
        store: Any,
        policy: MaintenancePolicy,
        events: EventLogger | None = None,
        environment: RepairEnvironment | None = None,
        executor: RepairExecutor | None = None,
        clock: Callable[[], str] = utcnow,
        sandbox_root: str | None = None,
    ) -> None:
        self._probe = probe
        self._store = store
        self._policy = policy
        self._events = events
        self._now = clock
        self._generator = HypothesisGenerator()
        self._executor = executor or RepairExecutor(
            store=store,
            policy=policy,
            events=events,
            environment=environment or self._default_environment(sandbox_root),
            clock=clock,
        )

    # ------------------------------------------------------------------ #
    # wiring
    # ------------------------------------------------------------------ #

    def _default_environment(self, sandbox_root: str | None) -> RepairEnvironment:
        probe = self._probe
        storage = probe.storage

        def context_factory(playbook: Playbook, params: dict[str, Any],
                            now: str) -> RepairContext:
            return RepairContext(
                storage=storage,
                now=now,
                policy=self._policy,
                params=dict(params),
                engine=probe.engine,
                memory=probe.memory,
                cognition=probe.cognition,
                webhook_worker=probe.webhook_worker,
                webhook_config=probe.webhook_config,
                db_path=probe.resolved_db_path(),
            )

        def store_factory(db_path: str) -> Any:
            # The rehearsal copy is opened by the SAME storage class as the
            # live database, so the playbook runs its real code path.
            return type(storage)(db_path)

        return RepairEnvironment(
            context_factory=context_factory,
            store_factory=store_factory,
            engine_factory=None,
        )

    @property
    def executor(self) -> RepairExecutor:
        return self._executor

    def _context(self, now: str) -> ProbeContext:
        return replace(
            self._probe,
            now=now,
            maintenance_store=self._store,
            maintenance_policy=self._policy,
        )

    # ------------------------------------------------------------------ #
    # observe
    # ------------------------------------------------------------------ #

    def observe(self, *, record: bool = True, now: str | None = None) -> Observation:
        now = now or self._now()
        probe = self._context(now)
        snapshot = collect_indicators(
            probe, time_budget_seconds=self._policy.probe_time_budget_seconds)
        signals = run_detectors(probe, snapshot)
        warnings: list[str] = []
        if not record:
            return Observation(observed_at=now, snapshot=snapshot,
                               signals=tuple(signals), recorded=False)
        if snapshot.probe_errors:
            warnings.append(
                f"{len(snapshot.probe_errors)} probe error(s): no incident is resolved "
                "in a pass that could not observe everything")
        incidents: list[Incident] = []
        for signal in signals[: self._policy.max_incidents_per_run]:
            if signal.kind is SignalKind.INFORMATIONAL:
                # "Observed, expected, no action implied": an informational
                # signal stays in the observation (and in `status` output) but
                # is not an incident, so it can never degrade health or be
                # proposed for repair.
                continue
            try:
                history = IncidentHistory(**self._store.incident_history(
                    signal.incident_key))
                classification = classify_signal(signal, snapshot, now=now,
                                                 history=history)
                evidence = EvidenceCollector(probe).collect(signal, snapshot, now=now)
                incident = self._store.record_observation(
                    incident_key=signal.incident_key,
                    signature=signal.signature,
                    detector_id=signal.detector_id,
                    kind=signal.kind,
                    severity=signal.severity,
                    summary=signal.summary,
                    subject_kind=signal.subject_kind,
                    subject_id=signal.subject_id,
                    now=now,
                    classification=classification.to_dict(),
                    evidence=evidence.bounded_dict(),
                    evidence_digest=evidence.digest,
                )
                incidents.append(incident)
            except Exception as exc:
                warnings.append(
                    f"incident for {signal.signature} could not be journaled: "
                    f"{type(exc).__name__}: {bound_text(exc, 160)}")
        resolved: list[str] = []
        if not snapshot.probe_errors:
            try:
                resolved = self._store.resolve_absent(
                    [s.incident_key for s in signals], now=now)
            except Exception as exc:  # pragma: no cover - defensive
                warnings.append(f"resolution pass failed: {type(exc).__name__}")
        escalated = self._escalate_survivors(now)
        self._emit("maintenance.indicators.collected",
                   overall_level=snapshot.overall_level().value,
                   indicators=len(snapshot.indicators),
                   probe_errors=len(snapshot.probe_errors),
                   signals=len(signals), incidents=len(incidents),
                   resolved=len(resolved), escalated=len(escalated))
        return Observation(
            observed_at=now, snapshot=snapshot, signals=tuple(signals),
            incidents=tuple(incidents), resolved=tuple(resolved),
            escalated=tuple(escalated), recorded=True, warnings=tuple(warnings),
        )

    def _escalate_survivors(self, now: str) -> list[str]:
        """Escalate incidents whose condition outlived a terminal repair.

        "One proposal per incident" means a second attempt would need a new
        incident; escalating instead keeps a human in the loop for a condition
        that a repair did not clear.
        """
        escalated: list[str] = []
        for incident in self._store.open_incidents():
            if incident.kind is SignalKind.INFORMATIONAL:
                continue
            repairs = self._store.list_repairs(incident_id=incident.incident_id)
            terminal = [r for r in repairs if r.state in _UNRESOLVED_TERMINAL_STATES
                        and r.completed_at is not None
                        and r.completed_at < incident.last_seen_at]
            if not terminal:
                continue
            latest = max(terminal, key=lambda r: r.completed_at or "")
            reason = bound_text(
                f"condition still present after repair {latest.repair_id} "
                f"({latest.playbook_id}) ended {latest.state.value}", 300)
            try:
                self._store.mark_escalated(incident.incident_id, now=now, reason=reason)
            except Exception:  # pragma: no cover - lost race with another pass
                continue
            escalated.append(incident.incident_id)
            self._emit("maintenance.incident.escalated", success=False,
                       incident_id=incident.incident_id,
                       signature=incident.signature, reason=reason)
        return escalated

    # ------------------------------------------------------------------ #
    # diagnose
    # ------------------------------------------------------------------ #

    def _signal_for(self, incident: Incident,
                    signals: list[FaultSignal]) -> FaultSignal:
        for signal in signals:
            if signal.incident_key == incident.incident_key:
                return signal
        # The condition is no longer observable (resolved or historical): build
        # the minimal signal the journal already holds so a diagnosis can still
        # explain it.
        return FaultSignal(
            detector_id=incident.detector_id,
            signature=incident.signature,
            kind=incident.kind,
            severity=incident.severity,
            summary=incident.summary,
            subject_kind=incident.subject_kind,
            subject_id=incident.subject_id,
            detail={"reconstructed_from": "incident journal"},
            observed_at=incident.last_seen_at,
        )

    def _diagnose(self, incident: Incident, probe: ProbeContext,
                  snapshot: IndicatorSnapshot, signals: list[FaultSignal],
                  now: str) -> Diagnosis:
        signal = self._signal_for(incident, signals)
        history = IncidentHistory(**self._store.incident_history(incident.incident_key))
        classification = classify_signal(signal, snapshot, now=now, history=history)
        evidence = EvidenceCollector(probe).collect(signal, snapshot, now=now)
        return self._generator.generate(HypothesisContext(
            signal=signal, classification=classification, evidence=evidence,
            history=history, now=now,
        ))

    def diagnose(self, incident_id: str, *, now: str | None = None) -> Diagnosis:
        """Fresh, read-only diagnosis of one incident (journal is not written)."""
        now = now or self._now()
        incident = self._store.get_incident(incident_id)
        if incident is None:
            raise KeyError(f"unknown incident id: {incident_id}")
        probe = self._context(now)
        snapshot = collect_indicators(
            probe, time_budget_seconds=self._policy.probe_time_budget_seconds)
        signals = run_detectors(probe, snapshot)
        diagnosis = self._diagnose(incident, probe, snapshot, signals, now)
        self._emit("maintenance.hypothesis.generated", incident_id=incident_id,
                   signature=incident.signature,
                   hypotheses=len(diagnosis.hypotheses),
                   recommended=(diagnosis.recommended.playbook_id
                                if diagnosis.recommended else None))
        return diagnosis

    # ------------------------------------------------------------------ #
    # run
    # ------------------------------------------------------------------ #

    def run(self, *, repair: bool = False, diagnose: bool = False,
            now: str | None = None) -> MaintenanceRunResult:
        """One bounded pass.  ``repair`` requires an enabled policy."""
        started = time.monotonic()
        now = now or self._now()
        observation = self.observe(now=now)
        warnings = list(observation.warnings)
        diagnoses: list[tuple[str, Diagnosis]] = []
        outcomes: list[ExecutionOutcome] = []
        escalated: list[str] = list(observation.escalated)

        if repair and not self._policy.enabled:
            warnings.append("repair requested but the maintenance policy is disabled; "
                            "no repair was proposed or applied")
            repair = False

        if repair or diagnose:
            probe = self._context(now)
            budget = self._policy.max_repairs_per_run
            candidates = sorted(
                (i for i in self._store.open_incidents()
                 if i.kind is not SignalKind.INFORMATIONAL),
                key=_severity_rank,
            )
            for incident in candidates:
                if repair and budget <= 0:
                    break
                if incident.kind is SignalKind.ATTENTION and not repair:
                    if diagnose:
                        diagnoses.append((incident.incident_id, self._diagnose(
                            incident, probe, observation.snapshot,
                            list(observation.signals), now)))
                    continue
                repairs = self._store.list_repairs(incident_id=incident.incident_id)
                live = [r for r in repairs if r.state not in REPAIR_TERMINAL_STATES]
                if live:
                    if not repair:
                        continue
                    record = max(live, key=lambda r: r.created_at)
                elif repairs:
                    # One proposal per incident: a condition that outlived a
                    # repair is escalated above, never silently retried.
                    continue
                else:
                    diagnosis = self._diagnose(
                        incident, probe, observation.snapshot,
                        list(observation.signals), now)
                    diagnoses.append((incident.incident_id, diagnosis))
                    if not repair or diagnosis.recommended is None:
                        continue
                    if (incident.kind is SignalKind.ATTENTION
                            and diagnosis.recommended.tier not in (
                                RepairTier.HUMAN, RepairTier.POLICY)):
                        # An attention signal is not a defect: only a human- or
                        # policy-tier proposal (never an unconditional auto
                        # repair) is made.
                        continue
                    try:
                        record = self._executor.propose(
                            incident, diagnosis.recommended, now=now)
                    except Exception as exc:
                        warnings.append(
                            f"proposal for {incident.signature} was refused: "
                            f"{type(exc).__name__}: {bound_text(exc, 160)}")
                        continue
                try:
                    outcome = self._executor.execute(record.repair_id, now=now)
                except Exception as exc:
                    warnings.append(
                        f"repair {record.repair_id} could not be executed: "
                        f"{type(exc).__name__}: {bound_text(exc, 160)}")
                    continue
                outcomes.append(outcome)
                budget -= 1
                warnings.extend(outcome.warnings)
                if outcome.state in _FAILED_OUTCOME_STATES:
                    reason = bound_text(
                        f"repair {outcome.repair_id} ended {outcome.state.value}: "
                        f"{outcome.reason}", 300)
                    try:
                        self._store.mark_escalated(
                            incident.incident_id, now=now, reason=reason)
                        escalated.append(incident.incident_id)
                        self._emit("maintenance.incident.escalated", success=False,
                                   incident_id=incident.incident_id,
                                   signature=incident.signature, reason=reason)
                    except Exception:  # pragma: no cover - lost race
                        pass

        duration_ms = int((time.monotonic() - started) * 1000)
        self._emit("maintenance.run.completed",
                   repair=repair, diagnose=diagnose,
                   signals=len(observation.signals),
                   incidents=len(observation.incidents),
                   repairs=len(outcomes), escalated=len(escalated),
                   duration_ms=duration_ms)
        return MaintenanceRunResult(
            observed_at=now, observation=observation,
            diagnoses=tuple(diagnoses), outcomes=tuple(outcomes),
            escalated=tuple(escalated), warnings=tuple(warnings),
            duration_ms=duration_ms,
        )

    # ------------------------------------------------------------------ #
    # helpers
    # ------------------------------------------------------------------ #

    def _emit(self, kind: str, **detail: Any) -> None:
        if self._events is None:
            return
        try:
            self._events.emit(AuditEvent(
                kind=kind, actor="maintenance",
                detail={k: v for k, v in detail.items() if v is not None}))
        except Exception:
            # The journal already holds the authoritative record; a sink
            # failure must not change what the pass did.
            pass
