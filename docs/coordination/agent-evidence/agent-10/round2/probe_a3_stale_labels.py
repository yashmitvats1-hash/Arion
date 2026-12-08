"""Agent 10 (round 2) — stale-label counterexamples for Agent 3's contract.

Target: arena/b359d664-arion @ f10fda73f2b99812beb7847f8ba3ff577a4b96c6.
The contract prefers persisted `PlanStep.outcome` and `Episode.achievement`
over the row's own evidence; these probes show what that accepts.

Run:
    PYTHONPATH=/tmp/arion-cmp/a3r2 python probe_a3_stale_labels.py
"""
import json
import sys


from arion.memory.models import Episode  # noqa: E402
from arion.memory.promotion import classify_guidance, episode_achievement  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep, StepStatus, Task, VerificationPolicy,
)
from arion.state.outcomes import (  # noqa: E402
    evaluate_completion, step_is_accomplished, step_outcome,
)


def step(status, outcome, required=True, attempts=0):
    return PlanStep(
        index=0, intent="x", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": "x"},
        verification=VerificationPolicy("non_empty"), status=status,
        attempts=attempts, required=required, outcome=outcome,
    )


def evaluate(s):
    return evaluate_completion(
        Task(id="t", goal_id="g", description="d", steps=[s]), [], None)


out = {}

# A skipped row that still carries a persisted success label.
s = step(StepStatus.SKIPPED, "succeeded")
v = evaluate(s)
out["stale_success_on_skipped_required_row"] = {
    "expected": "not achieved: the step was never executed",
    "step_outcome": step_outcome(s).value,
    "step_is_accomplished": step_is_accomplished(s),
    "achievement": v.achievement.value,
    "achieved": v.achieved,
}

# A FAILED row that still carries a persisted success label.
s = step(StepStatus.FAILED, "succeeded", attempts=2)
v = evaluate(s)
out["stale_success_on_failed_row"] = {
    "expected": "not achieved: verification failed",
    "step_outcome": step_outcome(s).value,
    "achievement": v.achievement.value,
    "achieved": v.achieved,
}

# A legacy episode with step statuses but no verification evidence at all.
ep = Episode(
    episode_id="e1", goal="g", outcome="completed",
    plan_summary=[{"index": 0, "status": "succeeded", "required": True}],
    actions=[{"capability": "filesystem.read", "action": "read",
              "status": "succeeded", "attempts": 1}],
)
out["legacy_episode_without_verification_evidence"] = {
    "expected": "unverified: nothing establishes the postcondition",
    "achievement": episode_achievement(ep).value,
    "allow_positive": classify_guidance(ep).allow_positive,
}

# A poisoned episode whose stored achievement contradicts every other field.
ep = Episode(
    episode_id="e2", goal="g", outcome="failed", achievement="achieved",
    failures=[{"step": 0, "error": "boom"}],
    verification={"unverifiable": [0]},
)
decision = classify_guidance(ep)
out["poisoned_stored_achievement"] = {
    "expected": "allow_positive False",
    "achievement": decision.achievement.value,
    "allow_positive": decision.allow_positive,
}

print(json.dumps(out, indent=1, sort_keys=True))
