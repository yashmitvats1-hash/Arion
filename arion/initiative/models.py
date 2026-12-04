"""Autonomous initiative: domain models (ADR-064, Agent 6).

Initiative is COORDINATION, never authorization. A candidate proposes work;
only the live authorization layer (PermissionPolicy + approval + mutation
lock) decides whether a step may touch the world. Initiative state can
never grant scopes, boundaries, approvals, or capabilities.

Vocabulary:
  Opportunity   - a detected reason to consider work (sensor output)
  Candidate     - a concrete, ranked proposal for one unit of work
  Session       - a bounded autonomous work window (budget + lease)
  AutonomyLevel - how much initiative may do without a human in the loop
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from arion.state.models import new_id, utcnow

# ---------------------------------------------------------------------------
# Autonomy levels (ADR-064 §8). L4 is RESERVED and disabled: reaching it
# requires a new ADR and explicit human re-authorization. It is modelled so
# code fails closed if it is ever requested.
# ---------------------------------------------------------------------------


class AutonomyLevel(str, Enum):
    L0_SUPERVISED = "L0"   # propose only; human approves every promotion
    L1_READ_ONLY = "L1"    # auto-run read-only work within budget
    L2_ASSISTED = "L2"     # auto-run low-risk reversible work; rest needs approval
    L3_BOUNDED = "L3"      # auto-run within pre-approved scopes/budgets
    L4_RESERVED = "L4"     # RESERVED - never enabled without a new ADR


AUTONOMY_ORDER = {
    AutonomyLevel.L0_SUPERVISED: 0,
    AutonomyLevel.L1_READ_ONLY: 1,
    AutonomyLevel.L2_ASSISTED: 2,
    AutonomyLevel.L3_BOUNDED: 3,
    AutonomyLevel.L4_RESERVED: 4,
}


def autonomy_at_least(level: AutonomyLevel, minimum: AutonomyLevel) -> bool:
    return AUTONOMY_ORDER[level] >= AUTONOMY_ORDER[minimum]


# ---------------------------------------------------------------------------
# Candidate lifecycle
# ---------------------------------------------------------------------------


class CandidateStatus(str, Enum):
    PROPOSED = "proposed"        # generated, not yet ranked
    RANKED = "ranked"            # scored, awaiting promotion decision
    QUEUED = "queued"            # approved for execution, awaiting a session
    RUNNING = "running"          # claimed by a session
    COMPLETED = "completed"      # executed successfully (terminal)
    FAILED = "failed"            # executed and failed (terminal)
    DROPPED = "dropped"          # rejected by policy/dedup/budget (terminal)
    SUPERSEDED = "superseded"    # replaced by a newer candidate (terminal)
    PAUSED = "paused"            # session interrupted; resumable


CANDIDATE_TERMINAL = frozenset({
    CandidateStatus.COMPLETED, CandidateStatus.FAILED,
    CandidateStatus.DROPPED, CandidateStatus.SUPERSEDED,
})

CANDIDATE_TRANSITIONS: dict[CandidateStatus, frozenset[CandidateStatus]] = {
    CandidateStatus.PROPOSED: frozenset({
        CandidateStatus.RANKED, CandidateStatus.DROPPED,
        CandidateStatus.SUPERSEDED}),
    CandidateStatus.RANKED: frozenset({
        CandidateStatus.QUEUED, CandidateStatus.DROPPED,
        CandidateStatus.SUPERSEDED}),
    CandidateStatus.QUEUED: frozenset({
        CandidateStatus.RUNNING, CandidateStatus.DROPPED,
        CandidateStatus.SUPERSEDED, CandidateStatus.PAUSED}),
    CandidateStatus.RUNNING: frozenset({
        CandidateStatus.COMPLETED, CandidateStatus.FAILED,
        CandidateStatus.PAUSED, CandidateStatus.SUPERSEDED}),
    CandidateStatus.PAUSED: frozenset({
        CandidateStatus.QUEUED, CandidateStatus.RUNNING,
        CandidateStatus.DROPPED, CandidateStatus.SUPERSEDED}),
    CandidateStatus.COMPLETED: frozenset(),
    CandidateStatus.FAILED: frozenset(),
    CandidateStatus.DROPPED: frozenset(),
    CandidateStatus.SUPERSEDED: frozenset(),
}


class InitiativeStateError(ValueError):
    """Invalid initiative state transition (fail closed)."""


# Opportunity kinds (sensor vocabulary, ADR-064 §3).
OPPORTUNITY_KINDS = (
    "unfinished_objective",   # active goal with outstanding steps
    "blocked_resolved",       # blocker cleared / capability now available
    "world_change",           # material world-state change
    "memory_pattern",         # recurring failure/lesson -> preventive work
    "idle_opportunity",       # system idle, backlog non-empty
    "maintenance",            # stale facts / expired approvals / orphans
    "obsolescence",           # goal may be obsolete (propose, never auto-cancel)
)

# Candidate origins. Only APPROVED_PARENT may auto-promote; everything else
# requires the autonomy gate. There is no origin that invents a new
# top-level goal: every candidate MUST name a parent goal.
CANDIDATE_ORIGINS = (
    "approved_parent",   # derived from a user-approved long-term goal
    "detector",          # derived from an Opportunity sensor
    "model_proposal",    # model-proposed, deterministically validated
    "maintenance",       # housekeeping derived from durable state
)


def _tokens(text: str) -> set[str]:
    stop = {"a", "an", "the", "this", "that", "of", "in", "on", "for", "to",
            "and", "or", "with", "my", "your", "please", "can", "you", "me",
            "i", "it", "is", "are", "read", "list", "inspect", "summarize",
            "explore", "do", "make", "file"}
    return {t for t in re.findall(r"[a-z0-9_]+", (text or "").lower())
            if t not in stop and len(t) > 1}


def candidate_fingerprint(description: str, goal_id: str | None,
                          capabilities: list[str] | tuple[str, ...] | None = None,
                          resources: list[str] | tuple[str, ...] | None = None) -> str:
    """Stable dedup identity for a candidate (ADR-064 §7).

    Canonical form: goal_id + sorted tokens + sorted capabilities +
    sorted resources. Two candidates with the same fingerprint are the
    same work for dedup purposes, even if wording differs slightly.
    """
    canonical = {
        "goal_id": goal_id or "",
        "tokens": sorted(_tokens(description)),
        "capabilities": sorted(capabilities or []),
        "resources": sorted(resources or []),
    }
    blob = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]


@dataclass
class Opportunity:
    """One detected reason to consider work (sensor output, informational)."""

    opportunity_id: str
    kind: str                      # one of OPPORTUNITY_KINDS
    goal_id: str | None
    summary: str                   # bounded, human-readable
    evidence: dict[str, Any] = field(default_factory=dict)
    detected_at: str = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        if self.kind not in OPPORTUNITY_KINDS:
            raise ValueError(f"unknown opportunity kind {self.kind!r}")
        if not self.summary.strip():
            raise ValueError("opportunity summary must be non-empty")
        if len(self.summary) > 600:
            raise ValueError("opportunity summary exceeds 600 chars")

    def to_dict(self) -> dict[str, Any]:
        return {
            "opportunity_id": self.opportunity_id,
            "kind": self.kind,
            "goal_id": self.goal_id,
            "summary": self.summary[:600],
            "evidence": self.evidence,
            "detected_at": self.detected_at,
        }


@dataclass
class InitiativeCandidate:
    """A concrete proposal for one unit of autonomous work.

    Every candidate MUST name a parent goal (``goal_id``) that the user
    approved. There is no field for inventing a top-level goal: a
    candidate without a parent is invalid (fail closed in the store).
    """

    candidate_id: str
    description: str
    goal_id: str                   # REQUIRED: user-approved parent goal
    origin: str = "approved_parent"
    status: CandidateStatus = CandidateStatus.PROPOSED
    # Ranking inputs (all 0..1, deterministic; see ranking.py).
    usefulness: float = 0.5
    urgency: float = 0.5
    risk: float = 0.5
    cost: float = 0.5
    confidence: float = 0.5
    # Ranking outputs (filled by TaskRankingModel).
    score: float | None = None
    score_breakdown: dict[str, Any] = field(default_factory=dict)
    # Execution hints (informational; authorization decides independently).
    capabilities: list[str] = field(default_factory=list)
    resources: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)  # candidate ids
    fingerprint: str = ""
    rationale: str = ""
    opportunity_id: str | None = None
    attempts: int = 0
    last_attempt_at: str | None = None
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)
    version: int = 1               # CAS token

    def __post_init__(self) -> None:
        if not self.description.strip():
            raise ValueError("candidate description must be non-empty")
        if len(self.description) > 1000:
            raise ValueError("candidate description exceeds 1000 chars")
        if not self.goal_id or not str(self.goal_id).strip():
            raise ValueError(
                "candidate requires a parent goal_id (user-approved); "
                "initiative cannot invent top-level goals (fail closed)")
        if self.origin not in CANDIDATE_ORIGINS:
            raise ValueError(f"unknown candidate origin {self.origin!r}")
        for name in ("usefulness", "urgency", "risk", "cost", "confidence"):
            value = getattr(self, name)
            if not (0.0 <= float(value) <= 1.0):
                raise ValueError(f"candidate {name} must be within [0,1]")
        if isinstance(self.status, str):
            self.status = CandidateStatus(self.status)
        if not self.fingerprint:
            self.fingerprint = candidate_fingerprint(
                self.description, self.goal_id, self.capabilities, self.resources)

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "description": self.description[:1000],
            "goal_id": self.goal_id,
            "origin": self.origin,
            "status": self.status.value,
            "usefulness": round(float(self.usefulness), 3),
            "urgency": round(float(self.urgency), 3),
            "risk": round(float(self.risk), 3),
            "cost": round(float(self.cost), 3),
            "confidence": round(float(self.confidence), 3),
            "score": round(float(self.score), 4) if self.score is not None else None,
            "score_breakdown": self.score_breakdown,
            "capabilities": list(self.capabilities),
            "resources": list(self.resources),
            "depends_on": list(self.depends_on),
            "fingerprint": self.fingerprint,
            "rationale": (self.rationale or "")[:600],
            "opportunity_id": self.opportunity_id,
            "attempts": self.attempts,
            "last_attempt_at": self.last_attempt_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "InitiativeCandidate":
        return cls(
            candidate_id=d["candidate_id"],
            description=d["description"],
            goal_id=d["goal_id"],
            origin=d.get("origin", "approved_parent"),
            status=CandidateStatus(d.get("status", "proposed")),
            usefulness=float(d.get("usefulness", 0.5)),
            urgency=float(d.get("urgency", 0.5)),
            risk=float(d.get("risk", 0.5)),
            cost=float(d.get("cost", 0.5)),
            confidence=float(d.get("confidence", 0.5)),
            score=d.get("score"),
            score_breakdown=dict(d.get("score_breakdown", {}) or {}),
            capabilities=list(d.get("capabilities", []) or []),
            resources=list(d.get("resources", []) or []),
            depends_on=list(d.get("depends_on", []) or []),
            fingerprint=d.get("fingerprint", ""),
            rationale=d.get("rationale", ""),
            opportunity_id=d.get("opportunity_id"),
            attempts=int(d.get("attempts", 0)),
            last_attempt_at=d.get("last_attempt_at"),
            created_at=d.get("created_at", utcnow()),
            updated_at=d.get("updated_at", utcnow()),
            version=int(d.get("version", 1)),
        )


@dataclass
class SessionBudget:
    """Bounded resources for one autonomous work session (ADR-064 §10)."""

    max_tasks: int = 3
    max_minutes: int = 15
    max_mutations: int = 0          # L1 default: read-only sessions
    max_cost: float = 1.0           # sum of candidate costs
    max_risk: float = 0.5           # no candidate above this risk may run

    def __post_init__(self) -> None:
        if self.max_tasks < 0 or self.max_tasks > 20:
            raise ValueError("session max_tasks must be within [0,20]")
        if self.max_minutes < 1 or self.max_minutes > 120:
            raise ValueError("session max_minutes must be within [1,120]")
        if self.max_mutations < 0 or self.max_mutations > 10:
            raise ValueError("session max_mutations must be within [0,10]")
        if not (0.0 <= self.max_cost <= 10.0):
            raise ValueError("session max_cost must be within [0,10]")
        if not (0.0 <= self.max_risk <= 1.0):
            raise ValueError("session max_risk must be within [0,1]")


@dataclass
class SessionPlan:
    """The deterministic plan for one autonomous session."""

    session_id: str
    candidates: list[InitiativeCandidate]
    budget: SessionBudget
    started_at: str = field(default_factory=utcnow)
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "candidate_ids": [c.candidate_id for c in self.candidates],
            "budget": {
                "max_tasks": self.budget.max_tasks,
                "max_minutes": self.budget.max_minutes,
                "max_mutations": self.budget.max_mutations,
                "max_cost": self.budget.max_cost,
                "max_risk": self.budget.max_risk,
            },
            "started_at": self.started_at,
            "reason": self.reason[:300],
        }
