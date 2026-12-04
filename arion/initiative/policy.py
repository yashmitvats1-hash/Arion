"""Autonomy and safety policy (ADR-064 §2, §11, Agent 6).

The policy is the ONLY place that decides whether initiative may act
without a human. It never authorizes execution: even when the policy
allows auto-promotion, every step still passes live authorization
(PermissionPolicy + approval + mutation lock). The policy answers
"may initiative PROPOSE / PROMOTE / RUN this work?", never "may this
capability touch the world?".

Hard restrictions (never relaxable by configuration):
  - No top-level goal invention (every candidate needs a parent goal).
  - No new scopes, boundaries, or capabilities (no resource acquisition).
  - No approval bypass (REQUIRE_APPROVAL always routes to a human).
  - No unlimited goals (caps on active goals, candidates, sessions).
  - L4 is disabled without a new ADR.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from arion.initiative.models import (
    AutonomyLevel, InitiativeCandidate, SessionBudget, autonomy_at_least)

# Risk ceilings per level: the highest candidate risk that may auto-run.
LEVEL_RISK_CEILING: dict[AutonomyLevel, float] = {
    AutonomyLevel.L0_SUPERVISED: 0.0,   # nothing auto-runs
    AutonomyLevel.L1_READ_ONLY: 0.25,   # read-only only (risk <= low)
    AutonomyLevel.L2_ASSISTED: 0.65,    # low + reversible medium
    AutonomyLevel.L3_BOUNDED: 0.85,     # within pre-approved scopes
    AutonomyLevel.L4_RESERVED: 0.0,     # disabled
}

# Mutation allowances per level (per session).
LEVEL_MUTATIONS: dict[AutonomyLevel, int] = {
    AutonomyLevel.L0_SUPERVISED: 0,
    AutonomyLevel.L1_READ_ONLY: 0,
    AutonomyLevel.L2_ASSISTED: 2,
    AutonomyLevel.L3_BOUNDED: 5,
    AutonomyLevel.L4_RESERVED: 0,
}


@dataclass
class AutonomyPolicy:
    """Bounded autonomy configuration (operator-owned, auditable)."""

    level: AutonomyLevel = AutonomyLevel.L0_SUPERVISED
    max_active_goals: int = 10
    max_candidates: int = 50
    max_sessions_per_day: int = 4
    session_budget: SessionBudget = field(default_factory=SessionBudget)
    # Pre-approved scopes for L3 (e.g. {"filesystem:read"}). Empty = none.
    preapproved_scopes: set[str] = field(default_factory=set)
    # Quiet hours: (start_hour, end_hour) UTC during which no session runs.
    quiet_hours: tuple[int, int] | None = None
    # Human override: when True, any human activity pauses initiative.
    pause_on_human_activity: bool = True

    def __post_init__(self) -> None:
        if isinstance(self.level, str):
            self.level = AutonomyLevel(self.level)
        if self.level == AutonomyLevel.L4_RESERVED:
            raise ValueError(
                "autonomy level L4 is reserved and disabled without a new ADR "
                "(fail closed)")
        if not (1 <= self.max_active_goals <= 100):
            raise ValueError("max_active_goals must be within [1,100]")
        if not (1 <= self.max_candidates <= 500):
            raise ValueError("max_candidates must be within [1,500]")
        if not (0 <= self.max_sessions_per_day <= 24):
            raise ValueError("max_sessions_per_day must be within [0,24]")
        if self.quiet_hours is not None:
            start, end = self.quiet_hours
            if not (0 <= start <= 23 and 0 <= end <= 23):
                raise ValueError("quiet_hours must be hours within [0,23]")

    # -- gates ---------------------------------------------------------- #

    def can_generate(self, active_goals: int, candidate_count: int) -> tuple[bool, str]:
        """May initiative generate new candidates at all?"""
        if active_goals > self.max_active_goals:
            return (False, f"active goals {active_goals} exceed cap {self.max_active_goals}")
        if candidate_count >= self.max_candidates:
            return (False, f"candidate backlog {candidate_count} at cap {self.max_candidates}")
        return (True, "within generation caps")

    def can_auto_promote(self, candidate: InitiativeCandidate) -> tuple[bool, str]:
        """May this candidate be promoted without human approval?"""
        if self.level == AutonomyLevel.L0_SUPERVISED:
            return (False, "L0 supervised: every promotion needs human approval")
        ceiling = LEVEL_RISK_CEILING[self.level]
        if float(candidate.risk) > ceiling:
            return (False, f"risk {candidate.risk:.2f} exceeds L{self.level.value} ceiling {ceiling:.2f}")
        if self.level == AutonomyLevel.L3_BOUNDED:
            # L3 requires the candidate's capabilities to be pre-approved.
            # Capabilities are names like "filesystem.read"; scopes are
            # "filesystem:read". Match on the capability prefix.
            if not self.preapproved_scopes:
                return (False, "L3 requires non-empty preapproved_scopes")
            for cap in candidate.capabilities:
                scope_prefix = cap.split(".")[0] + ":"
                if not any(s.startswith(scope_prefix) for s in self.preapproved_scopes):
                    return (False, f"capability {cap!r} not in preapproved scopes")
        return (True, f"within {self.level.value} auto-promotion ceiling")

    def can_run_in_session(self, candidate: InitiativeCandidate,
                           mutations_used: int) -> tuple[bool, str]:
        """May this candidate run in the current session (budget check)?"""
        ceiling = LEVEL_RISK_CEILING[self.level]
        if float(candidate.risk) > ceiling:
            return (False, f"risk {candidate.risk:.2f} exceeds session ceiling {ceiling:.2f}")
        if float(candidate.risk) > float(self.session_budget.max_risk):
            return (False, f"risk {candidate.risk:.2f} exceeds session budget max_risk")
        # Mutating work consumes the mutation budget. Risk > 0.25 is
        # treated as mutating for budget purposes (conservative).
        is_mutating = float(candidate.risk) > 0.25
        if is_mutating:
            allowed = min(LEVEL_MUTATIONS[self.level], self.session_budget.max_mutations)
            if mutations_used >= allowed:
                return (False, f"mutation budget exhausted ({mutations_used}/{allowed})")
        return (True, "within session budget")

    def in_quiet_hours(self, hour_utc: int) -> bool:
        if self.quiet_hours is None:
            return False
        start, end = self.quiet_hours
        if start == end:
            return False
        if start < end:
            return start <= hour_utc < end
        return hour_utc >= start or hour_utc < end

    def session_allowed(self, sessions_today: int, hour_utc: int,
                        human_active: bool = False) -> tuple[bool, str]:
        if sessions_today >= self.max_sessions_per_day:
            return (False, f"daily session cap {self.max_sessions_per_day} reached")
        if self.in_quiet_hours(hour_utc):
            return (False, "quiet hours")
        if self.pause_on_human_activity and human_active:
            return (False, "human activity pauses initiative")
        return (True, "session allowed")

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level.value,
            "max_active_goals": self.max_active_goals,
            "max_candidates": self.max_candidates,
            "max_sessions_per_day": self.max_sessions_per_day,
            "session_budget": {
                "max_tasks": self.session_budget.max_tasks,
                "max_minutes": self.session_budget.max_minutes,
                "max_mutations": self.session_budget.max_mutations,
                "max_cost": self.session_budget.max_cost,
                "max_risk": self.session_budget.max_risk,
            },
            "preapproved_scopes": sorted(self.preapproved_scopes),
            "quiet_hours": list(self.quiet_hours) if self.quiet_hours else None,
            "pause_on_human_activity": self.pause_on_human_activity,
        }
