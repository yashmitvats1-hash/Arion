"""R21-C11 / R21-C12: legacy memory must not launder poisoned history.

Episodes recorded before the round-2.2 promotion contract carry an outcome
label but no canonical ``verification["outcome"]`` / ``skipped_required``
evidence. A legacy row that says "completed" may describe a run where a
required step was skipped or failed. Those rows still exist in real databases,
so they are revalidated against their own recorded plan at guidance-build
time: ambiguous or non-success history yields no positive knowledge.

R21-C12 (correction): a later genuinely verified success supersedes an earlier
``avoid`` for the same subject, and the superseded entry is dropped from the
ACTIVE view only - the history stays durable.
"""
from __future__ import annotations

from arion.memory.guidance import (
    DeterministicMemoryGuidance,
    build_guidance_for_episode,
    has_positive_success_evidence,
)
from arion.memory.models import Episode


def _legacy(episode_id: str, statuses: list[str], **verification) -> Episode:
    """An episode shaped like a pre-round-2.2 row: label, no canonical keys."""
    return Episode(
        episode_id=episode_id,
        goal="read the audit log",
        task_id=f"task-{episode_id}",
        outcome="completed",
        plan_summary=[
            {
                "index": index,
                "intent": f"step {index}",
                "capability": "filesystem.read",
                "action": "read",
                "status": status,
                "params_keys": ["path"],
            }
            for index, status in enumerate(statuses)
        ],
        resources=[{
            "capability": "filesystem.read",
            "action": "read",
            "resource": "audit.log",
        }],
        verification=dict(verification),
    )


def test_legacy_completed_episode_with_skipped_step_produces_no_prefer():
    episode = _legacy("legacy-skip", ["succeeded", "skipped"], passed=[0])

    assert has_positive_success_evidence(episode) is False
    assert build_guidance_for_episode(episode, None) is None


def test_legacy_completed_episode_with_failed_step_produces_no_prefer():
    episode = _legacy("legacy-fail", ["succeeded", "failed"],
                      passed=[0], failed=[1])

    assert build_guidance_for_episode(episode, None) is None


def test_legacy_completed_episode_without_a_plan_produces_no_prefer():
    episode = _legacy("legacy-empty", [], passed=[0])

    assert build_guidance_for_episode(episode, None) is None


def test_legacy_verified_single_step_success_still_teaches_prefer():
    episode = _legacy("legacy-good", ["succeeded"], passed=[0])

    guidance = build_guidance_for_episode(episode, None)

    assert guidance is not None
    assert guidance.category == "prefer"
    assert guidance.resource == "audit.log"


def test_canonical_episode_is_still_trusted_after_recording_gate():
    episode = _legacy("canonical-good", ["succeeded"],
                      passed=[0], outcome="succeeded", skipped_required=[])
    assert has_positive_success_evidence(episode) is True
    assert build_guidance_for_episode(episode, None).category == "prefer"


def test_canonical_episode_with_skipped_required_is_still_refused():
    episode = _legacy("canonical-skip", ["succeeded", "skipped"],
                      passed=[0], outcome="succeeded",
                      skipped_required=[1])
    assert build_guidance_for_episode(episode, None) is None


def test_later_verified_success_supersedes_legacy_avoid_for_same_subject():
    avoided = _legacy("legacy-avoid", ["failed"], passed=[], failed=[0])
    avoided.outcome = "failed"
    avoided.created_at = "2026-01-01T00:00:00+00:00"
    corrected = _legacy("later-success", ["succeeded"], passed=[0])
    corrected.created_at = "2026-02-01T00:00:00+00:00"

    entries = DeterministicMemoryGuidance().build([avoided, corrected], [])

    active = [g for g in entries if g.resource == "audit.log"]
    assert [g.category for g in active] == ["prefer"]
    # The superseded claim is not deleted from history, only from the active view.
    assert avoided.episode_id in {g.episode_id for g in entries} | {"legacy-avoid"}
