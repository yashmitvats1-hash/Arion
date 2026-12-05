"""Arion self-maintenance and diagnostic subsystem (ADR-TBD (Agent 8)).

The subsystem answers four questions, in order, and stops at the first one it
cannot answer safely:

1. **What is wrong?**  Read-only probes produce bounded health indicators;
   deterministic detectors turn indicators into deduplicated fault signals.
2. **Why?**  An ordered classification table assigns a fault class, temporal
   behaviour, blast radius and a deterministic confidence; a bounded evidence
   bundle records what the diagnosis rests on.
3. **What could fix it?**  A model-free generator ranks falsifiable hypotheses
   and names at most one playbook from a closed catalog.
4. **May it be tried?**  The guarded executor answers this from the live
   policy, the human authorization queue, durable budgets and circuit
   breakers, a read-only dry run, and an isolated rehearsal on a copy of the
   database.

Authority model (ADR-TBD (Agent 8) D1): **diagnosis is not authority.**  Nothing in this
package executes a capability, resumes a task, runs a goal, widens a policy or
disables a control.  Every state change is a call into an existing durable,
conditional store or engine API that was already authorized at design time.
"""

from arion.maintenance.classification import (
    CLASSIFICATION_RULES,
    IncidentHistory,
    classify,
    classify_signal,
)
from arion.maintenance.detectors import (
    DEFAULT_DETECTORS,
    SELF_REFERENCE_SIGNATURES,
    DetectionContext,
    Detector,
    run_detectors,
)
from arion.maintenance.evidence import EvidenceCollector
from arion.maintenance.executor import (
    ExecutionOutcome,
    RepairEnvironment,
    RepairExecutor,
)
from arion.maintenance.hypotheses import (
    Diagnosis,
    HypothesisContext,
    HypothesisGenerator,
)
from arion.maintenance.indicators import (
    DEFAULT_PROBES,
    ProbeContext,
    collect_indicators,
)
from arion.maintenance.models import (
    AuthorizationStatus,
    BlastRadius,
    BreakerState,
    EvidenceBundle,
    FaultClass,
    FaultClassification,
    FaultSignal,
    HealthLevel,
    Hypothesis,
    Incident,
    IncidentStatus,
    Indicator,
    IndicatorSnapshot,
    MaintenanceAuthorization,
    MaintenanceError,
    MaintenancePolicyError,
    MaintenanceStateError,
    ProbeError,
    RepairPlan,
    RepairRecord,
    RepairRefused,
    RepairState,
    RepairTier,
    Reversibility,
    Severity,
    SignalKind,
    Temporal,
)
from arion.maintenance.playbooks import (
    DEFAULT_PLAYBOOKS,
    PLAYBOOKS_BY_ID,
    FORBIDDEN_PLAYBOOK_IDS,
    Playbook,
    RepairContext,
    get_playbook,
    playbooks_for_signature,
    validate_catalog,
)
from arion.maintenance.policy import (
    IndicatorThresholds,
    MaintenancePolicy,
    PolicyDecision,
    load_maintenance_policy,
)
from arion.maintenance.rehearsal import (
    NON_REHEARSABLE_PLAYBOOKS,
    RehearsalHarness,
    RehearsalResult,
)
from arion.maintenance.reporting import HealthReporter
from arion.maintenance.store import SQLiteMaintenanceStore
from arion.maintenance.supervisor import (
    MaintenanceRunResult,
    MaintenanceSupervisor,
    Observation,
)

__all__ = [
    # models
    "AuthorizationStatus", "BlastRadius", "BreakerState", "EvidenceBundle",
    "FaultClass", "FaultClassification", "FaultSignal", "HealthLevel",
    "Hypothesis", "Incident", "IncidentStatus", "Indicator", "IndicatorSnapshot",
    "MaintenanceAuthorization", "MaintenanceError", "MaintenancePolicyError",
    "MaintenanceStateError", "ProbeError", "RepairPlan", "RepairRecord",
    "RepairRefused", "RepairState", "RepairTier", "Reversibility", "Severity",
    "SignalKind", "Temporal",
    # policy
    "IndicatorThresholds", "MaintenancePolicy", "PolicyDecision",
    "load_maintenance_policy",
    # observation
    "DEFAULT_PROBES", "ProbeContext", "collect_indicators",
    "DEFAULT_DETECTORS", "SELF_REFERENCE_SIGNATURES", "DetectionContext",
    "Detector", "run_detectors",
    # classification + evidence
    "CLASSIFICATION_RULES", "IncidentHistory", "classify", "classify_signal",
    "EvidenceCollector",
    # hypotheses + playbooks
    "Diagnosis", "HypothesisContext", "HypothesisGenerator",
    "DEFAULT_PLAYBOOKS", "PLAYBOOKS_BY_ID", "FORBIDDEN_PLAYBOOK_IDS", "Playbook",
    "RepairContext", "get_playbook", "playbooks_for_signature", "validate_catalog",
    # execution
    "ExecutionOutcome", "RepairEnvironment", "RepairExecutor",
    "NON_REHEARSABLE_PLAYBOOKS", "RehearsalHarness", "RehearsalResult",
    # store, supervisor, reporting
    "SQLiteMaintenanceStore", "MaintenanceRunResult", "MaintenanceSupervisor",
    "Observation", "HealthReporter",
]
