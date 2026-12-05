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

from arion.memory.models import Episode, Reflection
from arion.memory.promotion import (
    NON_EXECUTION_FAILURE_CATEGORIES,
    promotion_verdict,
)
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
        verification = episode.verification if isinstance(episode.verification, dict) else {}
        not_succeeded = {
            key: [i for i in (verification.get(key) or [])]
            for key in ("failed", "skipped", "denied", "unverifiable", "in_doubt", "not_run")
        }
        not_succeeded = {k: v for k, v in not_succeeded.items() if v}

        def _describe(parts: dict[str, list[int]]) -> str:
            labels = {"failed": "failed", "skipped": "skipped", "denied": "denied",
                      "unverifiable": "unverifiable", "in_doubt": "in doubt",
                      "not_run": "not run"}
            return ", ".join(f"{labels[k]} {v}" for k, v in sorted(parts.items()))

        if failed:
            detail = "; ".join(f.get("error", "")[:120] for f in failed[:3])
            what_failed = f"{len(failed)} failure(s): {detail}"
        elif episode.authorization.get("denials"):
            denials = episode.authorization["denials"]
            what_failed = "Authorization denied: " + "; ".join(
                f"{d.get('scope')} {d.get('resource') or ''}".strip()[:120] for d in denials[:3]
            )
        elif not_succeeded:
            what_failed = "No step failures; work not achieved: " + _describe(not_succeeded) + "."
        else:
            what_failed = "No step failures."

        verdict = promotion_verdict(episode)
        if episode.outcome == "completed" and verdict.promotable:
            if not_succeeded:
                # Part of the plan (optional work) was not performed. The
                # goal-level claim must never read as a claim about the work
                # that did not happen, so it names only the required steps
                # and states plainly what proves nothing.
                why = ("All required steps succeeded and their outcomes were "
                       "verified; other planned work was not performed: "
                       + _describe(not_succeeded) + ".")
                lesson = ("The required steps of this plan are achievable with the "
                          "current capability set; the work not performed ("
                          + _describe(not_succeeded) + ") proves nothing.")
                recommendation = ("Reuse the required steps for comparable goals; do "
                                  "not assume the unperformed work is achievable.")
            else:
                why = ("All required steps succeeded and their outcomes were "
                       "verified.")
                lesson = f"Goal {goal!r} is achievable with the current capability set."
                recommendation = "Reuse a similar plan for comparable goals."
            confidence = "high" if not failed else "medium"
        elif episode.outcome == "completed":
            # The task flag says COMPLETED but the canonical predicate does
            # not hold: never narrate it as a verified success.
            why = ("The task was recorded as completed, but its required work "
                   "was not achieved and verified: " + _describe(not_succeeded or {"unverifiable": []}) + ".")
            lesson = ("A completed task is not evidence of success unless every "
                      "required step succeeded and was verified.")
            recommendation = ("Do not reuse this plan on the strength of this "
                              "run; establish the outcome before relying on it.")
            confidence = "low"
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
            confidence = "medium" if verdict.promotable else "low"
        else:  # failed
            categories = {f.get("category") for f in failed if f.get("category")}
            if failed and categories <= NON_EXECUTION_FAILURE_CATEGORIES:
                # Nothing was attempted and failed: the required work was
                # skipped or left unverified. Say so - never narrate avoided
                # work as an execution failure, and never as success.
                why = ("Required work was skipped or left unverified; nothing "
                       "established the requested outcome: "
                       + _describe(not_succeeded or {"skipped": []}) + ".")
                lesson = (f"Skipped or unverified work is not success: goal {goal!r} "
                          "failed without achieving its required steps.")
                recommendation = ("Establish the skipped or unverified outcome before "
                                  "reusing this plan; do not treat avoided work as done.")
                confidence = "low"
            else:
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
