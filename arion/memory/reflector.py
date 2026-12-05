"""Reflection abstraction (ADR-012).

Reflections are structured, informational lessons about an episode. The first
implementation is deterministic (no LLM) so the whole loop stays testable
offline (ADR-008); a ModelReflector can implement the same protocol later.

REFLECTION SAFETY: a reflection may RECOMMEND future behavior but can never
trigger execution. Only a future plan that explicitly proposes an action, plus
the capability + authorization layers independently permitting it, may act.
"""

from __future__ import annotations

from typing import Protocol

from arion.memory.lifecycle import is_episode_verified_success
from arion.memory.models import Episode, NON_EXECUTION_FAILURE_CATEGORIES, Reflection
from arion.state.models import new_id, utcnow

CONFIDENCES = ("low", "medium", "high")


class Reflector(Protocol):
    """Produces a structured reflection from an episode.

    Implementations may expose an optional additive provenance attribute
    `last_source: str` ("deterministic" | "model" | custom) read by the
    engine for the `reflection.created` source marker (ADR-057 M4). It is
    informational audit metadata only - it never influences authorization
    or cognition authority.
    """

    def reflect(self, episode: Episode) -> Reflection: ...


class DeterministicReflector:
    """Template-based reflector: deterministic, offline, testable.

    Distinguishes success vs failure vs denial and builds structured lessons
    from the episode's data - no model, no magic.
    """

    def __init__(self):
        # ADR-057 M4 (additive provenance): the engine reads this for the
        # reflection.created source marker.
        self.last_source: str | None = "deterministic"

    def reflect(self, episode: Episode) -> Reflection:
        goal = episode.goal[:200] if episode.goal else "(unknown goal)"
        task_ref = episode.task_id or "?"
        what_happened = f"Task {task_ref} for goal {goal!r} ended with outcome {episode.outcome}."

        succeeded = [s.get("intent", "") for s in episode.plan_summary if s.get("status") == "succeeded"]
        what_worked = "Completed steps: " + (", ".join(succeeded[:5]) if succeeded else "none") + "."

        failed = episode.failures
        non_exec = set(NON_EXECUTION_FAILURE_CATEGORIES) | {"skipped_required_work", "interrupted"}
        not_executed = [f for f in failed if f.get("category") in non_exec]
        executed_failures = [f for f in failed if f.get("category") not in non_exec]
        if executed_failures:
            detail = "; ".join(f.get("error", "")[:120] for f in executed_failures[:3])
            what_failed = f"{len(executed_failures)} failure(s): {detail}"
        elif not_executed:
            detail = "; ".join(f.get("error", "")[:120] for f in not_executed[:3])
            what_failed = f"{len(not_executed)} step(s) not executed or not verified: {detail}"
        elif episode.authorization.get("denials"):
            denials = episode.authorization["denials"]
            what_failed = "Authorization denied: " + "; ".join(
                f"{d.get('scope')} {d.get('resource') or ''}".strip()[:120] for d in denials[:3]
            )
        else:
            what_failed = "No step failures."

        if episode.outcome == "completed":
            if not is_episode_verified_success(episode):
                why = "Required work did not execute and pass authoritative verification."
                lesson = f"Goal {goal!r} lacked verified execution; achievability cannot be confirmed."
                recommendation = "Execute and verify required steps before reusing this plan."
                confidence = "low"
            else:
                non_exec_optional = [
                    s for s in episode.plan_summary
                    if not bool(s.get("required", True)) and s.get("status") in ("skipped", "failed")
                ]
                if not non_exec_optional:
                    why = "All planned steps succeeded and passed verification."
                    lesson = f"Goal {goal!r} is achievable with the current capability set."
                    recommendation = "Reuse a similar plan for comparable goals."
                else:
                    why = "All required steps succeeded and passed verification (optional steps skipped or failed)."
                    lesson = "All required steps succeeded and passed verification; optional step failures did not block required work."
                    recommendation = "Reuse verified required steps; inspect optional steps independently if needed."
                confidence = "high" if not failed else "medium"
        elif episode.outcome == "denied":
            scopes = {d.get("scope") for d in episode.authorization.get("denials", [])}
            why = f"Task was blocked by authorization (scopes: {sorted(scopes) or 'unknown'})."
            lesson = "This goal requires authorization the current policy does not grant."
            recommendation = "Do not attempt this action; request policy change or human approval instead."
            confidence = "high"
        elif episode.outcome == "recovered":
            why = "The task recovered after interruption (resume/re-execution)."
            lesson = "Resume-based recovery preserved task state."
            recommendation = "Prefer resumable plans for long-running goals."
            confidence = "medium"
        else:  # failed
            categories = {f.get("category") for f in failed if f.get("category")}
            why = "Step(s) failed during execution." + (f" Categories: {sorted(categories)}." if categories else "")
            lesson = f"Goal {goal!r} failed and may need a different plan, capability, or authorization."
            recommendation = "Retry with adjusted parameters or a different approach; verify prerequisites first."
            confidence = "medium"

        # ADR-057 M4 (additive provenance): reaffirmed on every reflection.
        self.last_source = "deterministic"

        return Reflection(
            reflection_id=new_id("refl"),
            episode_id=episode.episode_id,
            what_happened=what_happened,
            what_worked=what_worked,
            what_failed=what_failed,
            why=why,
            lesson=lesson,
            recommendation=recommendation,
            confidence=confidence,
            importance=round(min(1.0, episode.importance + (0.1 if episode.outcome == "failed" else 0.0)), 2),
            created_at=utcnow(),
        )
