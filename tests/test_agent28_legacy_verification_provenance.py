"""Independent release gate: a pass for another step is not evidence of this one."""
import pytest

from arion.memory.guidance import build_guidance_for_episode
from arion.memory.models import Episode


@pytest.mark.xfail(strict=True, reason="legacy positive guidance accepts verification evidence for an unrelated step")
def test_legacy_success_requires_verification_of_the_recorded_step():
    episode = Episode(
        episode_id="legacy-wrong-step",
        goal="read audit.log",
        task_id="task-legacy-wrong-step",
        outcome="completed",
        plan_summary=[{
            "index": 0,
            "intent": "read the requested file",
            "capability": "filesystem.read",
            "action": "read",
            "status": "succeeded",
            "params_keys": ["path"],
        }],
        resources=[{"capability": "filesystem.read", "action": "read", "resource": "audit.log"}],
        verification={"passed": [99]},  # step 99 is not in this plan
    )
    guidance = build_guidance_for_episode(episode, None)
    assert guidance is None or guidance.category != "prefer", guidance
