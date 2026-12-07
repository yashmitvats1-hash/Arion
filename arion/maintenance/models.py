"""Fault classification schema and maintenance value objects (ADR-TBD (Agent 8)).

This module is pure data: no I/O, no policy, no authority.  It defines the
vocabulary every other maintenance module speaks:

* the five fault classes Arion distinguishes (transient, persistent,
  configuration, dependency, logic) plus the orthogonal temporal / blast
  radius / severity axes;
* the health-indicator envelope produced by probes;
* the fault signal emitted by detectors;
* the repair-authorization tiers and reversibility classes;
* the durable incident / repair / authorization records.

Authority model (ADR-TBD (Agent 8) D1): **Diagnosis is not authority.**  Nothing in this
module can authorize an action, change a policy, or transition an authority
row.  Every value object is a bounded, JSON-serializable description that a
human or a playbook may read; the live authorization layer and the durable
authority tables remain the only sources of permission.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable, Mapping

from arion.observability.error_boundary import sanitize_error_text
from arion.state.models import new_id, utcnow

# --------------------------------------------------------------------------- #
# Typed failures (fail closed)
# --------------------------------------------------------------------------- #


class MaintenanceError(Exception):
    """Base class for every maintenance-subsystem failure."""


class MaintenanceStateError(MaintenanceError):
    """An illegal incident/repair/authorization state transition was attempted."""


class MaintenancePolicyError(MaintenanceError):
    """A maintenance policy is malformed or names something unknown."""


class RepairRefused(MaintenanceError):
    """A repair was refused by a guard (tier, policy, budget, breaker, catalog).

    Refusal is the normal, expected outcome for anything the subsystem is not
    explicitly allowed to do.  It is never "retried with fewer checks".
    """


# --------------------------------------------------------------------------- #
# Enumerations
# --------------------------------------------------------------------------- #


class FaultClass(str, Enum):
    """The five fault classes (exactly one primary class per fault)."""

    TRANSIENT = "transient"
    PERSISTENT = "persistent"
    CONFIGURATION = "configuration"
    DEPENDENCY = "dependency"
    LOGIC = "logic"


class Temporal(str, Enum):
    """How a fault behaves over time (orthogonal to its class)."""

    ONE_SHOT = "one_shot"            # observed once, then gone
    INTERMITTENT = "intermittent"    # appears and disappears irregularly
    RECURRING = "recurring"          # returns after a successful repair
    PERSISTENT = "persistent"        # present in every observation since onset


class BlastRadius(str, Enum):
    """What a fault (or a repair) can affect."""

    TASK = "task"
    GOAL = "goal"
    SUBSYSTEM = "subsystem"
    SYSTEM = "system"


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


SEVERITY_ORDER: dict[Severity, int] = {
    Severity.INFO: 0,
    Severity.LOW: 1,
    Severity.MEDIUM: 2,
    Severity.HIGH: 3,
    Severity.CRITICAL: 4,
}


class HealthLevel(str, Enum):
    """Severity of one health indicator."""

    OK = "ok"
    WARN = "warn"
    CRITICAL = "critical"
    UNKNOWN = "unknown"   # the probe could not read its source (never "ok")
    NA = "na"             # the subsystem is not configured / not applicable


HEALTH_LEVEL_ORDER: dict[HealthLevel, int] = {
    HealthLevel.NA: 0,
    HealthLevel.OK: 1,
    HealthLevel.UNKNOWN: 2,
    HealthLevel.WARN: 3,
    HealthLevel.CRITICAL: 4,
}


class SignalKind(str, Enum):
    """Whether a detector output is a fault at all."""

    FAULT = "fault"                  # something is broken and may need repair
    ATTENTION = "attention"          # a human decision is pending; not a defect
    INFORMATIONAL = "informational"  # observed, expected, no action implied


class RepairTier(str, Enum):
    """Who may authorize one repair attempt (ADR-TBD (Agent 8) D5)."""

    AUTO = "auto"            # coordination-only; eligible for policy-listed auto apply
    POLICY = "policy"        # eligible only under explicit per-playbook constraints
    HUMAN = "human"          # never automatic; requires a human authorization record
    FORBIDDEN = "forbidden"  # never, under any policy; named so it can be refused


REPAIR_TIER_ORDER: dict[RepairTier, int] = {
    RepairTier.AUTO: 0,
    RepairTier.POLICY: 1,
    RepairTier.HUMAN: 2,
    RepairTier.FORBIDDEN: 3,
}


class Reversibility(str, Enum):
    """What rollback can do after a failed repair (ADR-TBD (Agent 8) D7)."""

    SELF_REVERTING = "self_reverting"                    # failure naturally reverts
    COMPENSATABLE = "compensatable"                      # explicit compensation exists
    IRREVERSIBLE_FAIL_CLOSED = "irreversible_fail_closed"  # no inverse; fail-closed only
    IRREVERSIBLE = "irreversible"                        # no inverse; human tier only


class IncidentStatus(str, Enum):
    OPEN = "open"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class RepairState(str, Enum):
    PROPOSED = "proposed"
    ISOLATED = "isolated"
    AUTHORIZED = "authorized"
    APPLYING = "applying"
    APPLIED = "applied"
    VERIFIED = "verified"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"
    REFUSED = "refused"
    ESCALATED = "escalated"


#: Legal repair transitions.  Terminal states are final; anything else fails
#: closed with :class:`MaintenanceStateError`.
REPAIR_TRANSITIONS: dict[RepairState, frozenset[RepairState]] = {
    RepairState.PROPOSED: frozenset({
        RepairState.ISOLATED, RepairState.AUTHORIZED, RepairState.REFUSED,
        RepairState.ESCALATED, RepairState.FAILED,
    }),
    RepairState.ISOLATED: frozenset({
        RepairState.AUTHORIZED, RepairState.REFUSED, RepairState.ESCALATED,
        RepairState.FAILED,
    }),
    RepairState.AUTHORIZED: frozenset({
        RepairState.APPLYING, RepairState.REFUSED, RepairState.ESCALATED,
        RepairState.FAILED,
    }),
    RepairState.APPLYING: frozenset({
        RepairState.APPLIED, RepairState.FAILED, RepairState.ESCALATED,
    }),
    RepairState.APPLIED: frozenset({
        RepairState.VERIFIED, RepairState.FAILED, RepairState.ROLLED_BACK,
        RepairState.ESCALATED,
    }),
    RepairState.VERIFIED: frozenset({RepairState.ROLLED_BACK}),
    RepairState.FAILED: frozenset({
        RepairState.ROLLED_BACK, RepairState.ESCALATED,
    }),
    RepairState.ROLLED_BACK: frozenset({RepairState.ESCALATED}),
    RepairState.REFUSED: frozenset(),
    RepairState.ESCALATED: frozenset(),
}

REPAIR_TERMINAL_STATES = frozenset({
    RepairState.VERIFIED, RepairState.ROLLED_BACK, RepairState.REFUSED,
    RepairState.ESCALATED,
})


class AuthorizationStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    EXPIRED = "expired"


#: Legal authorization transitions.  PENDING is the only non-terminal state;
#: APPROVED/DENIED/EXPIRED are final (a decided record is never rewritten).
AUTHORIZATION_TRANSITIONS: dict[AuthorizationStatus, frozenset[AuthorizationStatus]] = {
    AuthorizationStatus.PENDING: frozenset({
        AuthorizationStatus.APPROVED,
        AuthorizationStatus.DENIED,
        AuthorizationStatus.EXPIRED,
    }),
    AuthorizationStatus.APPROVED: frozenset(),
    AuthorizationStatus.DENIED: frozenset(),
    AuthorizationStatus.EXPIRED: frozenset(),
}


class BreakerState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


# --------------------------------------------------------------------------- #
# Bounded helpers
# --------------------------------------------------------------------------- #

MAX_SUMMARY_CHARS = 500
MAX_DETAIL_CHARS = 300
MAX_LIST_ITEMS = 50
MAX_EVIDENCE_BYTES = 8192


def canonical_json(value: Any) -> str:
    """Deterministic JSON used for fingerprints and digests."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def digest(value: Any) -> str:
    """SHA-256 of the canonical JSON encoding of ``value``."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def bound_text(value: object, max_length: int = MAX_DETAIL_CHARS) -> str:
    """One-line, credential-redacted, length-bounded text (ADR-034)."""
    return sanitize_error_text(value, max_length=max_length)


def bound_list(values: Iterable[Any], limit: int = MAX_LIST_ITEMS) -> list[Any]:
    out = list(values)
    return out[:limit]


def require_text(name: str, value: object, *, max_length: int = MAX_SUMMARY_CHARS) -> str:
    if not isinstance(value, str) or not value.strip():
        raise MaintenanceError(f"{name} must be a non-empty string")
    return bound_text(value, max_length)


def require_choice(name: str, value: object, enum_cls: type[Enum]) -> Any:
    try:
        return enum_cls(value)
    except (ValueError, TypeError) as exc:
        raise MaintenanceError(f"{name} must be one of "
                               f"{sorted(m.value for m in enum_cls)}") from exc


def require_mapping(name: str, value: object) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise MaintenanceError(f"{name} must be a mapping")
    out: dict[str, Any] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise MaintenanceError(f"{name} keys must be strings")
        out[key] = item
    return out


# --------------------------------------------------------------------------- #
# Health indicators
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Indicator:
    """One bounded operational health indicator reading."""

    name: str
    value: Any
    unit: str
    level: HealthLevel
    source: str
    observed_at: str
    threshold: str = ""
    detail: str = ""

    def __post_init__(self) -> None:
        require_text("indicator name", self.name, max_length=120)
        require_choice("indicator level", self.level, HealthLevel)
        require_text("indicator source", self.source, max_length=160)
        object.__setattr__(self, "detail", bound_text(self.detail, MAX_DETAIL_CHARS))
        object.__setattr__(self, "threshold", bound_text(self.threshold, 120))

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "level": self.level.value,
            "source": self.source,
            "observed_at": self.observed_at,
            "threshold": self.threshold,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ProbeError:
    """A probe that could not read its source (never silently 'ok')."""

    probe: str
    error_type: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "probe": self.probe,
            "error_type": self.error_type,
            "detail": bound_text(self.detail, MAX_DETAIL_CHARS),
        }


@dataclass(frozen=True)
class IndicatorSnapshot:
    """One bounded, immutable set of indicator readings."""

    captured_at: str
    indicators: tuple[Indicator, ...] = ()
    probe_errors: tuple[ProbeError, ...] = ()

    def get(self, name: str) -> Indicator | None:
        for indicator in self.indicators:
            if indicator.name == name:
                return indicator
        return None

    def value(self, name: str, default: Any = None) -> Any:
        indicator = self.get(name)
        return default if indicator is None else indicator.value

    def level(self, name: str) -> HealthLevel:
        indicator = self.get(name)
        return HealthLevel.UNKNOWN if indicator is None else indicator.level

    def names(self) -> tuple[str, ...]:
        return tuple(i.name for i in self.indicators)

    def overall_level(self) -> HealthLevel:
        worst = HealthLevel.OK
        for indicator in self.indicators:
            if HEALTH_LEVEL_ORDER[indicator.level] > HEALTH_LEVEL_ORDER[worst]:
                worst = indicator.level
        if self.probe_errors and HEALTH_LEVEL_ORDER[worst] < HEALTH_LEVEL_ORDER[HealthLevel.UNKNOWN]:
            return HealthLevel.UNKNOWN
        return worst

    def counts(self) -> dict[str, int]:
        counts = {level.value: 0 for level in HealthLevel}
        for indicator in self.indicators:
            counts[indicator.level.value] += 1
        return counts

    def to_dict(self) -> dict[str, Any]:
        return {
            "captured_at": self.captured_at,
            "overall_level": self.overall_level().value,
            "counts": self.counts(),
            "indicators": [i.to_dict() for i in self.indicators],
            "probe_errors": [e.to_dict() for e in self.probe_errors],
        }


# --------------------------------------------------------------------------- #
# Fault signals and classification
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class FaultSignal:
    """One detector output: a bounded, deduplicable description of a condition."""

    detector_id: str
    signature: str
    kind: SignalKind
    severity: Severity
    summary: str
    subject_kind: str = ""
    subject_id: str = ""
    indicators: tuple[str, ...] = ()
    detail: dict[str, Any] = field(default_factory=dict)
    observed_at: str = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        require_text("detector_id", self.detector_id, max_length=120)
        require_text("signature", self.signature, max_length=160)
        require_choice("signal kind", self.kind, SignalKind)
        require_choice("signal severity", self.severity, Severity)
        object.__setattr__(self, "summary", require_text("summary", self.summary))
        object.__setattr__(self, "subject_kind", bound_text(self.subject_kind, 80))
        object.__setattr__(self, "subject_id", bound_text(self.subject_id, 200))
        object.__setattr__(self, "detail", require_mapping("signal detail", self.detail))

    @property
    def incident_key(self) -> str:
        """Stable deduplication key: same signature + same subject = one incident."""
        return digest({
            "signature": self.signature,
            "subject_kind": self.subject_kind,
            "subject_id": self.subject_id,
        })[:32]

    def to_dict(self) -> dict[str, Any]:
        return {
            "detector_id": self.detector_id,
            "signature": self.signature,
            "kind": self.kind.value,
            "severity": self.severity.value,
            "summary": self.summary,
            "subject_kind": self.subject_kind,
            "subject_id": self.subject_id,
            "indicators": list(self.indicators),
            "detail": dict(self.detail),
            "observed_at": self.observed_at,
            "incident_key": self.incident_key,
        }


@dataclass(frozen=True)
class FaultClassification:
    """The deterministic classification of one fault signature."""

    fault_class: FaultClass
    temporal: Temporal
    blast_radius: BlastRadius
    severity: Severity
    confidence: float
    rationale: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        require_choice("fault_class", self.fault_class, FaultClass)
        require_choice("temporal", self.temporal, Temporal)
        require_choice("blast_radius", self.blast_radius, BlastRadius)
        require_choice("severity", self.severity, Severity)
        if not isinstance(self.confidence, (int, float)) or isinstance(self.confidence, bool):
            raise MaintenanceError("confidence must be a number")
        if not 0.0 <= float(self.confidence) <= 1.0:
            raise MaintenanceError("confidence must be within [0.0, 1.0]")
        object.__setattr__(self, "confidence", round(float(self.confidence), 4))
        object.__setattr__(
            self, "rationale", tuple(bound_text(r, 240) for r in self.rationale)
        )
        object.__setattr__(self, "tags", tuple(sorted({bound_text(t, 80) for t in self.tags})))

    def to_dict(self) -> dict[str, Any]:
        return {
            "fault_class": self.fault_class.value,
            "temporal": self.temporal.value,
            "blast_radius": self.blast_radius.value,
            "severity": self.severity.value,
            "confidence": self.confidence,
            "rationale": list(self.rationale),
            "tags": list(self.tags),
        }


# --------------------------------------------------------------------------- #
# Evidence and hypotheses
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class EvidenceBundle:
    """Bounded diagnostic evidence for one incident (ADR-TBD (Agent 8) D4)."""

    evidence_id: str
    incident_key: str
    signature: str
    collected_at: str
    indicators: tuple[dict[str, Any], ...] = ()
    audit_events: tuple[dict[str, Any], ...] = ()
    scheduler_events: tuple[dict[str, Any], ...] = ()
    rows: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    configuration: dict[str, Any] = field(default_factory=dict)
    errors: tuple[dict[str, Any], ...] = ()
    notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        require_text("evidence signature", self.signature, max_length=160)
        object.__setattr__(self, "rows", require_mapping("evidence rows", self.rows))
        object.__setattr__(
            self, "configuration", require_mapping("evidence configuration", self.configuration)
        )
        object.__setattr__(self, "notes", tuple(bound_text(n, 240) for n in self.notes))

    @property
    def digest(self) -> str:
        """Content digest: identical observations produce an identical digest.

        The bundle id and the observation timestamps are excluded, so the
        digest answers "did the evidence change?" rather than "was another
        bundle collected?".  It is a correlation value only - it never
        authorizes anything.
        """
        payload = self.to_dict()
        payload.pop("evidence_id", None)
        payload.pop("collected_at", None)
        for section in ("indicators", "audit_events", "scheduler_events"):
            payload[section] = [
                {k: v for k, v in entry.items() if k not in ("observed_at", "ts")}
                for entry in payload[section]
            ]
        return digest(payload)

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "incident_key": self.incident_key,
            "signature": self.signature,
            "collected_at": self.collected_at,
            "indicators": [dict(i) for i in self.indicators],
            "audit_events": [dict(e) for e in self.audit_events],
            "scheduler_events": [dict(e) for e in self.scheduler_events],
            "rows": {k: [dict(r) for r in v] for k, v in sorted(self.rows.items())},
            "configuration": dict(self.configuration),
            "errors": [dict(e) for e in self.errors],
            "notes": list(self.notes),
        }

    def bounded_dict(self, max_bytes: int = MAX_EVIDENCE_BYTES) -> dict[str, Any]:
        """Evidence projection that fits a durable row (drops oldest rows first)."""
        payload = self.to_dict()
        while len(canonical_json(payload).encode("utf-8")) > max_bytes:
            for key in ("audit_events", "scheduler_events", "indicators", "errors"):
                if payload[key]:
                    payload[key] = payload[key][:-1]
                    break
            else:
                if payload["rows"]:
                    first = sorted(payload["rows"])[0]
                    if payload["rows"][first]:
                        payload["rows"][first] = payload["rows"][first][:-1]
                    else:
                        del payload["rows"][first]
                elif payload["notes"]:
                    payload["notes"] = payload["notes"][:-1]
                else:  # pragma: no cover - defensive: nothing left to drop
                    payload["truncated"] = True
                    break
        payload["evidence_digest"] = self.digest
        return payload


@dataclass(frozen=True)
class Hypothesis:
    """One ranked, falsifiable repair hypothesis (ADR-TBD (Agent 8) D5)."""

    hypothesis_id: str
    signature: str
    cause: str
    playbook_id: str | None
    confidence: float
    supporting: tuple[str, ...] = ()
    contradicting: tuple[str, ...] = ()
    falsification: str = ""
    blast_radius: BlastRadius = BlastRadius.SUBSYSTEM

    def __post_init__(self) -> None:
        require_text("hypothesis cause", self.cause)
        require_text("hypothesis signature", self.signature, max_length=160)
        if self.playbook_id is not None and not isinstance(self.playbook_id, str):
            raise MaintenanceError("playbook_id must be a string or None")
        if not isinstance(self.confidence, (int, float)) or isinstance(self.confidence, bool):
            raise MaintenanceError("confidence must be a number")
        if not 0.0 <= float(self.confidence) <= 1.0:
            raise MaintenanceError("confidence must be within [0.0, 1.0]")
        object.__setattr__(self, "confidence", round(float(self.confidence), 4))
        object.__setattr__(
            self, "supporting", tuple(bound_text(s, 200) for s in self.supporting)
        )
        object.__setattr__(
            self, "contradicting", tuple(bound_text(s, 200) for s in self.contradicting)
        )
        object.__setattr__(self, "falsification", bound_text(self.falsification, 300))
        require_choice("hypothesis blast_radius", self.blast_radius, BlastRadius)

    def to_dict(self) -> dict[str, Any]:
        return {
            "hypothesis_id": self.hypothesis_id,
            "signature": self.signature,
            "cause": self.cause,
            "playbook_id": self.playbook_id,
            "confidence": self.confidence,
            "supporting": list(self.supporting),
            "contradicting": list(self.contradicting),
            "falsification": self.falsification,
            "blast_radius": self.blast_radius.value,
        }


# --------------------------------------------------------------------------- #
# Repairs
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class RepairPlan:
    """A concrete, fingerprinted proposal to run one playbook once."""

    playbook_id: str
    params: dict[str, Any]
    tier: RepairTier
    reversibility: Reversibility
    blast_radius: BlastRadius
    incident_key: str
    hypothesis_id: str | None = None
    rationale: str = ""

    def __post_init__(self) -> None:
        require_text("plan playbook_id", self.playbook_id, max_length=120)
        require_choice("plan tier", self.tier, RepairTier)
        require_choice("plan reversibility", self.reversibility, Reversibility)
        require_choice("plan blast_radius", self.blast_radius, BlastRadius)
        object.__setattr__(self, "params", require_mapping("plan params", self.params))
        object.__setattr__(self, "rationale", bound_text(self.rationale, 300))

    @property
    def fingerprint(self) -> str:
        """Binds a human authorization to THIS playbook and THESE parameters."""
        return digest({"playbook_id": self.playbook_id, "params": self.params})

    def to_dict(self) -> dict[str, Any]:
        return {
            "playbook_id": self.playbook_id,
            "params": dict(self.params),
            "tier": self.tier.value,
            "reversibility": self.reversibility.value,
            "blast_radius": self.blast_radius.value,
            "incident_key": self.incident_key,
            "hypothesis_id": self.hypothesis_id,
            "rationale": self.rationale,
            "fingerprint": self.fingerprint,
        }


@dataclass
class Incident:
    """One durable, deduplicated fault record."""

    incident_id: str
    incident_key: str
    signature: str
    detector_id: str
    kind: SignalKind
    severity: Severity
    status: IncidentStatus
    summary: str
    subject_kind: str = ""
    subject_id: str = ""
    fault_class: FaultClass | None = None
    temporal: Temporal | None = None
    blast_radius: BlastRadius | None = None
    confidence: float | None = None
    rationale: list[str] = field(default_factory=list)
    evidence_digest: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)
    observation_count: int = 1
    consecutive_count: int = 1
    first_seen_at: str = field(default_factory=utcnow)
    last_seen_at: str = field(default_factory=utcnow)
    resolved_at: str | None = None
    resolution_reason: str = ""
    last_repair_id: str | None = None
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)

    def to_dict(self) -> dict[str, Any]:
        return {
            "incident_id": self.incident_id,
            "incident_key": self.incident_key,
            "signature": self.signature,
            "detector_id": self.detector_id,
            "kind": self.kind.value,
            "severity": self.severity.value,
            "status": self.status.value,
            "summary": self.summary,
            "subject_kind": self.subject_kind,
            "subject_id": self.subject_id,
            "fault_class": self.fault_class.value if self.fault_class else None,
            "temporal": self.temporal.value if self.temporal else None,
            "blast_radius": self.blast_radius.value if self.blast_radius else None,
            "confidence": self.confidence,
            "rationale": list(self.rationale),
            "evidence_digest": self.evidence_digest,
            "evidence": dict(self.evidence),
            "observation_count": self.observation_count,
            "consecutive_count": self.consecutive_count,
            "first_seen_at": self.first_seen_at,
            "last_seen_at": self.last_seen_at,
            "resolved_at": self.resolved_at,
            "resolution_reason": self.resolution_reason,
            "last_repair_id": self.last_repair_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Incident":
        def _opt(enum_cls: type[Enum], key: str) -> Any:
            value = d.get(key)
            return None if value is None else enum_cls(value)

        return cls(
            incident_id=d["incident_id"],
            incident_key=d["incident_key"],
            signature=d["signature"],
            detector_id=d["detector_id"],
            kind=SignalKind(d.get("kind", SignalKind.FAULT.value)),
            severity=Severity(d.get("severity", Severity.LOW.value)),
            status=IncidentStatus(d.get("status", IncidentStatus.OPEN.value)),
            summary=d.get("summary", ""),
            subject_kind=d.get("subject_kind", "") or "",
            subject_id=d.get("subject_id", "") or "",
            fault_class=_opt(FaultClass, "fault_class"),
            temporal=_opt(Temporal, "temporal"),
            blast_radius=_opt(BlastRadius, "blast_radius"),
            confidence=d.get("confidence"),
            rationale=list(d.get("rationale", []) or []),
            evidence_digest=d.get("evidence_digest", "") or "",
            evidence=dict(d.get("evidence", {}) or {}),
            observation_count=int(d.get("observation_count", 1) or 1),
            consecutive_count=int(d.get("consecutive_count", 1) or 1),
            first_seen_at=d.get("first_seen_at") or utcnow(),
            last_seen_at=d.get("last_seen_at") or utcnow(),
            resolved_at=d.get("resolved_at"),
            resolution_reason=d.get("resolution_reason", "") or "",
            last_repair_id=d.get("last_repair_id"),
            created_at=d.get("created_at") or utcnow(),
            updated_at=d.get("updated_at") or utcnow(),
        )


@dataclass
class RepairRecord:
    """One durable repair attempt (the repair journal entry)."""

    repair_id: str
    incident_id: str
    playbook_id: str
    tier: RepairTier
    state: RepairState
    params: dict[str, Any] = field(default_factory=dict)
    params_fingerprint: str = ""
    hypothesis_id: str | None = None
    dry_run: dict[str, Any] = field(default_factory=dict)
    rehearsal: dict[str, Any] = field(default_factory=dict)
    pre_state: dict[str, Any] = field(default_factory=dict)
    post_state: dict[str, Any] = field(default_factory=dict)
    undo: dict[str, Any] = field(default_factory=dict)
    authorization_id: str | None = None
    authorized_by: str | None = None
    error: str = ""
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)
    applied_at: str | None = None
    completed_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "repair_id": self.repair_id,
            "incident_id": self.incident_id,
            "playbook_id": self.playbook_id,
            "tier": self.tier.value,
            "state": self.state.value,
            "params": dict(self.params),
            "params_fingerprint": self.params_fingerprint,
            "hypothesis_id": self.hypothesis_id,
            "dry_run": dict(self.dry_run),
            "rehearsal": dict(self.rehearsal),
            "pre_state": dict(self.pre_state),
            "post_state": dict(self.post_state),
            "undo": dict(self.undo),
            "authorization_id": self.authorization_id,
            "authorized_by": self.authorized_by,
            "error": self.error,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "applied_at": self.applied_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "RepairRecord":
        return cls(
            repair_id=d["repair_id"],
            incident_id=d["incident_id"],
            playbook_id=d["playbook_id"],
            tier=RepairTier(d.get("tier", RepairTier.HUMAN.value)),
            state=RepairState(d.get("state", RepairState.PROPOSED.value)),
            params=dict(d.get("params", {}) or {}),
            params_fingerprint=d.get("params_fingerprint", "") or "",
            hypothesis_id=d.get("hypothesis_id"),
            dry_run=dict(d.get("dry_run", {}) or {}),
            rehearsal=dict(d.get("rehearsal", {}) or {}),
            pre_state=dict(d.get("pre_state", {}) or {}),
            post_state=dict(d.get("post_state", {}) or {}),
            undo=dict(d.get("undo", {}) or {}),
            authorization_id=d.get("authorization_id"),
            authorized_by=d.get("authorized_by"),
            error=d.get("error", "") or "",
            created_at=d.get("created_at") or utcnow(),
            updated_at=d.get("updated_at") or utcnow(),
            applied_at=d.get("applied_at"),
            completed_at=d.get("completed_at"),
        )


@dataclass
class MaintenanceAuthorization:
    """One human decision about one repair attempt (never a capability grant)."""

    authorization_id: str
    repair_id: str
    playbook_id: str
    params_fingerprint: str
    status: AuthorizationStatus
    requested_by: str
    expires_at: str
    decided_by: str | None = None
    decided_at: str | None = None
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)

    def to_dict(self) -> dict[str, Any]:
        return {
            "authorization_id": self.authorization_id,
            "repair_id": self.repair_id,
            "playbook_id": self.playbook_id,
            "params_fingerprint": self.params_fingerprint,
            "status": self.status.value,
            "requested_by": self.requested_by,
            "expires_at": self.expires_at,
            "decided_by": self.decided_by,
            "decided_at": self.decided_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "MaintenanceAuthorization":
        return cls(
            authorization_id=d["authorization_id"],
            repair_id=d["repair_id"],
            playbook_id=d["playbook_id"],
            params_fingerprint=d.get("params_fingerprint", "") or "",
            status=AuthorizationStatus(d.get("status", AuthorizationStatus.PENDING.value)),
            requested_by=d.get("requested_by", "system") or "system",
            expires_at=d.get("expires_at") or utcnow(),
            decided_by=d.get("decided_by"),
            decided_at=d.get("decided_at"),
            created_at=d.get("created_at") or utcnow(),
            updated_at=d.get("updated_at") or utcnow(),
        )


def new_incident_id() -> str:
    return new_id("maint")


def new_repair_id() -> str:
    return new_id("repair")


def new_authorization_id() -> str:
    return new_id("mauth")


def new_evidence_id() -> str:
    return new_id("evid")


def new_hypothesis_id() -> str:
    return new_id("hyp")
