"""Autonomous initiative (ADR-064, Agent 6).

Initiative discovers worthwhile work from user-approved goals and runs
it in bounded sessions. It never invents top-level goals, never acquires
resources, and never bypasses approval. See
``docs/agent6-autonomous-initiative.md``.
"""

from arion.initiative.backlog import InitiativeBacklog
from arion.initiative.dedup import (
    detect_dependencies, find_duplicates, has_cycle, is_duplicate,
    resource_conflicts, topological_order)
from arion.initiative.detector import OpportunityDetector
from arion.initiative.models import (
    AutonomyLevel, CandidateStatus, InitiativeCandidate, Opportunity,
    SessionBudget, SessionPlan, candidate_fingerprint)
from arion.initiative.policy import AutonomyPolicy
from arion.initiative.ranking import TaskRankingModel, estimate_risk_cost
from arion.initiative.scheduler import AutonomousSessionScheduler
from arion.initiative.store import InitiativeStore

__all__ = [
    "AutonomyLevel", "AutonomyPolicy", "AutonomousSessionScheduler",
    "CandidateStatus", "InitiativeBacklog", "InitiativeCandidate",
    "InitiativeStore", "Opportunity", "OpportunityDetector",
    "SessionBudget", "SessionPlan", "TaskRankingModel",
    "candidate_fingerprint", "detect_dependencies", "estimate_risk_cost",
    "find_duplicates", "has_cycle", "is_duplicate", "resource_conflicts",
    "topological_order",
]
