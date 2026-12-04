"""Prioritized backlog architecture (ADR-064 §4, Agent 6).

Pipeline: Opportunity -> Candidate (propose) -> Rank -> Policy gate ->
Queue -> Session. Every step is durable and auditable. The backlog
never executes work itself; it only orders and gates proposals.

Promotion rules:
  - L0: nothing auto-promotes (human promotes via CLI/API).
  - L1+: auto-promote only when policy.can_auto_promote AND score >=
    threshold AND no duplicate AND dependencies satisfied.
  - Anything requiring approval (risk above ceiling) stays RANKED until
    a human promotes it. Initiative never bypasses approval.
"""

from __future__ import annotations

from typing import Any

from arion.initiative.dedup import detect_dependencies, find_duplicates, has_cycle
from arion.initiative.models import (
    CandidateStatus, InitiativeCandidate, InitiativeStateError, Opportunity)
from arion.initiative.policy import AutonomyPolicy
from arion.initiative.ranking import TaskRankingModel
from arion.state.models import new_id, utcnow


class InitiativeBacklog:
    """Durable, ranked, policy-gated candidate backlog."""

    def __init__(self, store: Any, policy: AutonomyPolicy | None = None,
                 ranker: TaskRankingModel | None = None, events: Any | None = None):
        self.store = store
        self.policy = policy or AutonomyPolicy()
        self.ranker = ranker or TaskRankingModel(level=self.policy.level)
        self.events = events

    def _emit(self, kind: str, detail: dict[str, Any]) -> None:
        if self.events is None:
            return
        try:
            from arion.observability.events import AuditEvent
            self.events.emit(AuditEvent(kind=kind, detail=detail))
        except Exception:
            pass

    # -- proposal ------------------------------------------------------- #

    def propose_from_opportunity(self, opportunity: Opportunity,
                                 description: str, goal_id: str,
                                 usefulness: float = 0.5, urgency: float = 0.5,
                                 risk: float = 0.5, cost: float = 0.5,
                                 confidence: float = 0.5,
                                 capabilities: list[str] | None = None,
                                 resources: list[str] | None = None,
                                 rationale: str = "") -> InitiativeCandidate:
        """Create a candidate from a detected opportunity (fail closed)."""
        if not goal_id or not str(goal_id).strip():
            raise InitiativeStateError(
                "candidate requires a parent goal_id (fail closed)")
        allowed, reason = self.policy.can_generate(
            active_goals=0, candidate_count=self.store.count_live())
        if not allowed:
            raise InitiativeStateError(f"generation refused: {reason} (fail closed)")
        candidate = InitiativeCandidate(
            candidate_id=new_id("cand"),
            description=description,
            goal_id=goal_id,
            origin="detector",
            usefulness=usefulness, urgency=urgency, risk=risk, cost=cost,
            confidence=confidence,
            capabilities=list(capabilities or []),
            resources=list(resources or []),
            rationale=rationale or opportunity.summary,
            opportunity_id=opportunity.opportunity_id,
        )
        # Near-duplicate check against live work (exact is enforced by store).
        live = self.store.list_candidates(limit=500)
        dups = find_duplicates(candidate, live)
        if dups:
            other, why = dups[0]
            raise InitiativeStateError(
                f"duplicate of live candidate {other.candidate_id} ({why}); fail closed")
        stored = self.store.propose(candidate)
        self._emit("initiative.candidate.proposed", {
            "candidate_id": stored.candidate_id, "goal_id": goal_id,
            "opportunity_id": opportunity.opportunity_id,
            "fingerprint": stored.fingerprint,
        })
        return stored

    def propose(self, description: str, goal_id: str,
                usefulness: float = 0.5, urgency: float = 0.5,
                risk: float = 0.5, cost: float = 0.5, confidence: float = 0.5,
                capabilities: list[str] | None = None,
                resources: list[str] | None = None,
                rationale: str = "", origin: str = "approved_parent",
                depends_on: list[str] | None = None) -> InitiativeCandidate:
        """Create a candidate directly (e.g. from an approved goal)."""
        if not goal_id or not str(goal_id).strip():
            raise InitiativeStateError(
                "candidate requires a parent goal_id (fail closed)")
        allowed, reason = self.policy.can_generate(
            active_goals=0, candidate_count=self.store.count_live())
        if not allowed:
            raise InitiativeStateError(f"generation refused: {reason} (fail closed)")
        candidate = InitiativeCandidate(
            candidate_id=new_id("cand"),
            description=description,
            goal_id=goal_id,
            origin=origin,
            usefulness=usefulness, urgency=urgency, risk=risk, cost=cost,
            confidence=confidence,
            capabilities=list(capabilities or []),
            resources=list(resources or []),
            rationale=rationale,
            depends_on=list(depends_on or []),
        )
        live = self.store.list_candidates(limit=500)
        dups = find_duplicates(candidate, live)
        if dups:
            other, why = dups[0]
            raise InitiativeStateError(
                f"duplicate of live candidate {other.candidate_id} ({why}); fail closed")
        # Dependency cycle check (fail closed).
        batch = live + [candidate]
        deps = detect_dependencies(batch)
        if has_cycle(deps):
            raise InitiativeStateError("dependency cycle detected (fail closed)")
        stored = self.store.propose(candidate)
        self._emit("initiative.candidate.proposed", {
            "candidate_id": stored.candidate_id, "goal_id": goal_id,
            "origin": origin, "fingerprint": stored.fingerprint,
        })
        return stored

    # -- ranking + promotion -------------------------------------------- #

    def rank_candidate(self, candidate_id: str, age_hours: float = 0.0,
                       prior_failures: int = 0) -> dict[str, Any]:
        candidate = self.store.get_candidate(candidate_id)
        if candidate is None:
            raise KeyError(f"candidate not found: {candidate_id}")
        result = self.ranker.score(candidate, age_hours=age_hours,
                                   prior_failures=prior_failures)
        self.store.record_score(candidate_id, result.score, result.breakdown)
        if candidate.status == CandidateStatus.PROPOSED:
            self.store.transition(candidate_id, CandidateStatus.RANKED.value)
        self._emit("initiative.candidate.ranked", {
            "candidate_id": candidate_id, "score": round(result.score, 4),
            "promotable": result.promotable,
        })
        return result.to_dict()

    def try_auto_promote(self, candidate_id: str) -> dict[str, Any]:
        """Promote iff policy + score + dedup + deps all allow (fail closed)."""
        candidate = self.store.get_candidate(candidate_id)
        if candidate is None:
            raise KeyError(f"candidate not found: {candidate_id}")
        if candidate.status not in (CandidateStatus.RANKED, CandidateStatus.PROPOSED):
            return {"promoted": False, "reason": f"status {candidate.status.value} not promotable"}
        if candidate.score is None:
            self.rank_candidate(candidate_id)
            candidate = self.store.get_candidate(candidate_id)
            assert candidate is not None
        if candidate.score is None or candidate.score < 0.10:
            self.store.transition(candidate_id, CandidateStatus.DROPPED.value)
            self._emit("initiative.candidate.dropped", {
                "candidate_id": candidate_id, "reason": "score below threshold"})
            return {"promoted": False, "reason": "score below threshold; dropped"}
        allowed, reason = self.policy.can_auto_promote(candidate)
        if not allowed:
            return {"promoted": False, "reason": reason}
        # Dependencies must be terminal or queued-ahead (never run out of order).
        live = self.store.list_candidates(limit=500)
        deps = detect_dependencies(live)
        if has_cycle(deps):
            return {"promoted": False, "reason": "dependency cycle in backlog (fail closed)"}
        for dep_id in candidate.depends_on:
            dep = self.store.get_candidate(dep_id)
            if dep is not None and dep.status not in (
                    CandidateStatus.COMPLETED, CandidateStatus.FAILED,
                    CandidateStatus.DROPPED, CandidateStatus.SUPERSEDED):
                return {"promoted": False,
                        "reason": f"dependency {dep_id} not terminal ({dep.status.value})"}
        promoted = self.store.transition(candidate_id, CandidateStatus.QUEUED.value)
        self._emit("initiative.candidate.promoted", {
            "candidate_id": candidate_id, "goal_id": candidate.goal_id,
            "score": round(float(candidate.score), 4),
        })
        return {"promoted": True, "reason": reason, "candidate": promoted.to_dict()}

    def promote_human(self, candidate_id: str, actor: str = "operator") -> InitiativeCandidate:
        """Human promotion (works at any level, including L0)."""
        candidate = self.store.get_candidate(candidate_id)
        if candidate is None:
            raise KeyError(f"candidate not found: {candidate_id}")
        if candidate.status == CandidateStatus.PROPOSED:
            self.rank_candidate(candidate_id)
        promoted = self.store.transition(candidate_id, CandidateStatus.QUEUED.value)
        self._emit("initiative.candidate.promoted", {
            "candidate_id": candidate_id, "goal_id": candidate.goal_id,
            "actor": actor, "human": True,
        })
        return promoted

    def drop(self, candidate_id: str, reason: str = "operator") -> InitiativeCandidate:
        dropped = self.store.transition(candidate_id, CandidateStatus.DROPPED.value)
        self._emit("initiative.candidate.dropped", {
            "candidate_id": candidate_id, "reason": reason[:200]})
        return dropped

    def supersede(self, candidate_id: str, reason: str = "replaced") -> InitiativeCandidate:
        superseded = self.store.transition(candidate_id, CandidateStatus.SUPERSEDED.value)
        self._emit("initiative.candidate.superseded", {
            "candidate_id": candidate_id, "reason": reason[:200]})
        return superseded

    def queued(self, limit: int = 50) -> list[InitiativeCandidate]:
        return self.store.list_queued(limit=limit)
