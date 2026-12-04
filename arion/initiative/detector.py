"""Opportunity detection (ADR-064 §3, Agent 6).

Sensors are deterministic rules over durable state. They never execute
work and never authorize anything: they emit Opportunities, which the
backlog turns into ranked Candidates, which the policy gates, which the
session scheduler runs. Every sensor is pure (inputs in, list out) so
detection is testable offline.

Inputs are duck-typed (Goal / Task / Episode-like objects or dicts) so
the detector works with or without the full engine.
"""

from __future__ import annotations

from typing import Any

from arion.initiative.models import Opportunity
from arion.state.models import new_id

# Staleness thresholds (deterministic, operator-tunable).
STALE_GOAL_DAYS = 14
STALE_FACT_DAYS = 7
REPEAT_FAILURE_THRESHOLD = 3


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _status_value(obj: Any) -> str:
    status = _get(obj, "status", "")
    return status.value if hasattr(status, "value") else str(status)


class OpportunityDetector:
    """Deterministic sensors over goals, tasks, world, and memory."""

    def scan_unfinished(self, goals: list, tasks: list,
                        progress: dict[str, Any] | None = None) -> list[Opportunity]:
        """Active goals with outstanding work (next_action=continue/replan)."""
        progress = progress or {}
        out: list[Opportunity] = []
        tasks_by_goal: dict[str, list] = {}
        for task in tasks:
            tasks_by_goal.setdefault(str(_get(task, "goal_id", "")), []).append(task)
        for goal in goals:
            if _status_value(goal) != "active":
                continue
            goal_id = str(_get(goal, "id", ""))
            result = progress.get(goal_id)
            next_action = _get(result, "next_action", "continue") if result else "continue"
            if next_action in ("none", "paused", "await_approval", "await_lock",
                               "resolve_blocker", "complete"):
                continue
            pending = [t for t in tasks_by_goal.get(goal_id, [])
                       if _status_value(t) not in ("completed", "failed")]
            out.append(Opportunity(
                opportunity_id=new_id("opp"),
                kind="unfinished_objective",
                goal_id=goal_id,
                summary=f"Goal {goal_id} has outstanding work (next={next_action})",
                evidence={"next_action": next_action, "pending_tasks": len(pending)},
            ))
        return out

    def scan_blocked_resolved(self, goals: list) -> list[Opportunity]:
        """Blocked goals whose blockers have cleared (recheck seam)."""
        out = []
        for goal in goals:
            if _status_value(goal) != "blocked":
                continue
            blockers = _get(goal, "blockers", []) or []
            if not blockers:
                out.append(Opportunity(
                    opportunity_id=new_id("opp"),
                    kind="blocked_resolved",
                    goal_id=str(_get(goal, "id", "")),
                    summary=f"Blocked goal {_get(goal, 'id', '')} has no remaining blockers",
                    evidence={"blockers": 0},
                ))
        return out

    def scan_world_changes(self, changes: list, goals: list) -> list[Opportunity]:
        """Material world changes relevant to an active goal."""
        if not changes:
            return []
        out = []
        active_ids = {str(_get(g, "id", "")) for g in goals
                      if _status_value(g) == "active"}
        # Capability changes are material to every active goal; other keys
        # only when mentioned in the goal description (mirrors
        # GoalManager._relevant_world_changes).
        for change in changes:
            key = str(_get(change, "key", ""))
            if key == "registered_capabilities":
                for goal_id in sorted(active_ids):
                    out.append(Opportunity(
                        opportunity_id=new_id("opp"),
                        kind="world_change",
                        goal_id=goal_id,
                        summary=f"Capability set changed; goal {goal_id} may need replan",
                        evidence={"key": key},
                    ))
            else:
                for goal in goals:
                    if _status_value(goal) != "active":
                        continue
                    desc = str(_get(goal, "description", "")).lower()
                    if key.lower() in desc:
                        out.append(Opportunity(
                            opportunity_id=new_id("opp"),
                            kind="world_change",
                            goal_id=str(_get(goal, "id", "")),
                            summary=f"World fact {key!r} changed for goal {_get(goal, 'id', '')}",
                            evidence={"key": key},
                        ))
        return out

    def scan_memory_patterns(self, episodes: list) -> list[Opportunity]:
        """Recurring failures -> preventive work (threshold-based)."""
        failures: dict[str, list] = {}
        for ep in episodes:
            outcome = str(_get(ep, "outcome", ""))
            if outcome not in ("failed", "denied"):
                continue
            goal = str(_get(ep, "goal", "") or _get(ep, "goal_id", ""))
            if goal:
                failures.setdefault(goal, []).append(ep)
        out = []
        for goal, eps in sorted(failures.items()):
            if len(eps) >= REPEAT_FAILURE_THRESHOLD:
                out.append(Opportunity(
                    opportunity_id=new_id("opp"),
                    kind="memory_pattern",
                    goal_id=None,
                    summary=f"{len(eps)} repeated failures for {goal[:80]}; preventive work may help",
                    evidence={"goal": goal[:200], "failures": len(eps)},
                ))
        return out

    def scan_idle(self, active_work: int, backlog_count: int) -> list[Opportunity]:
        """System idle with queued work waiting."""
        if active_work == 0 and backlog_count > 0:
            return [Opportunity(
                opportunity_id=new_id("opp"),
                kind="idle_opportunity",
                goal_id=None,
                summary=f"System idle with {backlog_count} queued candidate(s)",
                evidence={"backlog": backlog_count},
            )]
        return []

    def scan_maintenance(self, stale_facts: list, expired_approvals: list,
                         orphan_tasks: list) -> list[Opportunity]:
        """Housekeeping signals (read-only checks, never mutations)."""
        out = []
        if stale_facts:
            out.append(Opportunity(
                opportunity_id=new_id("opp"),
                kind="maintenance",
                goal_id=None,
                summary=f"{len(stale_facts)} stale world fact(s) need re-observation",
                evidence={"stale_facts": len(stale_facts)},
            ))
        if expired_approvals:
            out.append(Opportunity(
                opportunity_id=new_id("opp"),
                kind="maintenance",
                goal_id=None,
                summary=f"{len(expired_approvals)} expired approval(s) need review",
                evidence={"expired_approvals": len(expired_approvals)},
            ))
        if orphan_tasks:
            out.append(Opportunity(
                opportunity_id=new_id("opp"),
                kind="maintenance",
                goal_id=None,
                summary=f"{len(orphan_tasks)} orphan task(s) reference missing goals",
                evidence={"orphan_tasks": len(orphan_tasks)},
            ))
        return out

    def scan_obsolescence(self, goals: list, days_since_progress: dict[str, float],
                          invalidated: set[str] | None = None) -> list[Opportunity]:
        """Goals that may be obsolete. PROPOSE only: never auto-cancel."""
        invalidated = invalidated or set()
        out = []
        for goal in goals:
            if _status_value(goal) not in ("active", "paused", "blocked"):
                continue
            goal_id = str(_get(goal, "id", ""))
            idle_days = float(days_since_progress.get(goal_id, 0.0))
            if goal_id in invalidated or idle_days >= STALE_GOAL_DAYS:
                reason = ("world fact invalidated" if goal_id in invalidated
                          else f"no progress in {idle_days:.0f} days")
                out.append(Opportunity(
                    opportunity_id=new_id("opp"),
                    kind="obsolescence",
                    goal_id=goal_id,
                    summary=f"Goal {goal_id} may be obsolete ({reason}); propose review",
                    evidence={"idle_days": round(idle_days, 1), "reason": reason},
                ))
        return out

    def scan_all(self, goals: list, tasks: list, changes: list | None = None,
                 episodes: list | None = None, backlog_count: int = 0,
                 active_work: int = 0, progress: dict[str, Any] | None = None,
                 stale_facts: list | None = None, expired_approvals: list | None = None,
                 orphan_tasks: list | None = None,
                 days_since_progress: dict[str, float] | None = None,
                 invalidated: set[str] | None = None) -> list[Opportunity]:
        """Run every sensor; deterministic order (sensor order, then id)."""
        out: list[Opportunity] = []
        out += self.scan_unfinished(goals, tasks, progress)
        out += self.scan_blocked_resolved(goals)
        out += self.scan_world_changes(changes or [], goals)
        out += self.scan_memory_patterns(episodes or [])
        out += self.scan_idle(active_work, backlog_count)
        out += self.scan_maintenance(stale_facts or [], expired_approvals or [],
                                     orphan_tasks or [])
        out += self.scan_obsolescence(goals, days_since_progress or {}, invalidated)
        return out
