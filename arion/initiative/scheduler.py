"""Autonomous work-session scheduler (ADR-064 §10, Agent 6).

A session is a bounded window: at most N tasks, M minutes, K mutations,
total cost C, max risk R. Sessions run the backlog in rank order through
an injected executor (normally ``engine.run_goal``). The scheduler never
authorizes: the executor (engine) still passes every step through live
authorization. Interruption (budget exhausted, approval needed, human
activity, quiet hours) stops the session cleanly; claimed candidates
return to QUEUED/PAUSED, never lost.

This scheduler sits ABOVE the execution scheduler (StepScheduler /
SchedulerWork): initiative decides WHICH goal next; execution decides
HOW each step runs.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from arion.initiative.models import (
    CandidateStatus, InitiativeCandidate, SessionBudget, SessionPlan)
from arion.initiative.policy import AutonomyPolicy
from arion.state.models import new_id, utcnow


class AutonomousSessionScheduler:
    """Plans and runs bounded autonomous sessions."""

    def __init__(self, store: Any, policy: AutonomyPolicy,
                 events: Any | None = None,
                 clock: Callable[[], datetime] | None = None):
        self.store = store
        self.policy = policy
        self.events = events
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def _emit(self, kind: str, detail: dict[str, Any]) -> None:
        if self.events is None:
            return
        try:
            from arion.observability.events import AuditEvent
            self.events.emit(AuditEvent(kind=kind, detail=detail))
        except Exception:
            pass

    def _now(self) -> datetime:
        return self.clock()

    def plan_session(self, queued: list[InitiativeCandidate] | None = None,
                     sessions_today: int = 0, human_active: bool = False) -> SessionPlan | None:
        """Deterministic session plan, or None when no session may run."""
        now = self._now()
        allowed, _reason = self.policy.session_allowed(
            sessions_today, now.hour, human_active)
        if not allowed:
            return None
        if queued is None:
            queued = self.store.list_queued(limit=50)
        budget = self.policy.session_budget
        selected: list[InitiativeCandidate] = []
        mutations = 0
        total_cost = 0.0
        for candidate in queued:
            if len(selected) >= budget.max_tasks:
                break
            if total_cost + float(candidate.cost) > budget.max_cost:
                continue
            ok, _why = self.policy.can_run_in_session(candidate, mutations)
            if not ok:
                continue
            selected.append(candidate)
            total_cost += float(candidate.cost)
            if float(candidate.risk) > 0.25:
                mutations += 1
        if not selected:
            return None
        return SessionPlan(session_id=new_id("sess"), candidates=selected,
                           budget=budget, started_at=utcnow(),
                           reason="rank-ordered backlog within budget")

    def run_session(self, executor: Callable[[str], Any],
                    sessions_today: int = 0, human_active: bool = False,
                    queued: list[InitiativeCandidate] | None = None) -> dict[str, Any]:
        """Run one session. ``executor(goal_id)`` runs one goal's work.

        Returns a bounded summary. Executor exceptions are recorded per
        candidate (FAILED) and never crash the session loop; the session
        itself is marked interrupted/failed accordingly.
        """
        plan = self.plan_session(queued, sessions_today, human_active)
        if plan is None:
            return {"ran": False, "reason": "no session allowed or backlog empty"}
        self.store.start_session(plan.session_id,
                                 [c.candidate_id for c in plan.candidates],
                                 plan.reason)
        self._emit("initiative.session.started", {
            "session_id": plan.session_id,
            "candidates": [c.candidate_id for c in plan.candidates],
        })
        tasks_run = 0
        mutations = 0
        total_cost = 0.0
        failures: list[str] = []
        interrupted = False
        for candidate in plan.candidates:
            # Re-check human activity between tasks (clean stop).
            if self.policy.pause_on_human_activity and human_active:
                interrupted = True
                break
            try:
                self.store.transition(candidate.candidate_id,
                                      CandidateStatus.RUNNING.value)
            except Exception:
                continue  # already claimed elsewhere; skip, never double-run
            self.store.record_attempt(candidate.candidate_id)
            try:
                executor(candidate.goal_id)
                self.store.transition(candidate.candidate_id,
                                      CandidateStatus.COMPLETED.value)
                tasks_run += 1
                total_cost += float(candidate.cost)
                if float(candidate.risk) > 0.25:
                    mutations += 1
            except Exception as exc:
                failures.append(candidate.candidate_id)
                try:
                    self.store.transition(candidate.candidate_id,
                                          CandidateStatus.FAILED.value)
                except Exception:
                    pass
                # A failure never stops the session loop: remaining
                # independent work may still run (bounded by budget).
                continue
        status = "interrupted" if interrupted else ("failed" if failures and tasks_run == 0 else "completed")
        # Return un-run candidates to QUEUED (never lose work on interrupt).
        if interrupted:
            for candidate in plan.candidates:
                current = self.store.get_candidate(candidate.candidate_id)
                if current is not None and current.status == CandidateStatus.RUNNING:
                    try:
                        self.store.transition(candidate.candidate_id,
                                              CandidateStatus.PAUSED.value)
                    except Exception:
                        pass
        self.store.complete_session(plan.session_id, status=status,
                                    tasks_run=tasks_run, mutations=mutations,
                                    total_cost=total_cost,
                                    detail={"failures": failures})
        self._emit("initiative.session.completed" if status == "completed"
                   else "initiative.session.interrupted", {
                       "session_id": plan.session_id, "status": status,
                       "tasks_run": tasks_run, "mutations": mutations,
                       "failures": failures,
                   })
        return {"ran": True, "session_id": plan.session_id, "status": status,
                "tasks_run": tasks_run, "mutations": mutations,
                "total_cost": round(total_cost, 3), "failures": failures}
