"""Agent 10 (round 2): counterexamples against Agent 3's implied contract.

Target: arena/b359d664-arion @ f10fda7 (no normative contract document has
been published yet; this probes arion/state/outcomes.py and
arion/memory/promotion.py as the only normative artifact).

Run: PYTHONPATH=/tmp/arion-cmp/a3r2 python probe_a3_contract.py
"""
import json
import sys
from types import SimpleNamespace


from arion.capabilities.registry import ActionSpec, CapabilityRegistry  # noqa: E402
from arion.memory.lifecycle import build_episode_from_task  # noqa: E402
from arion.memory.models import Episode  # noqa: E402
from arion.memory.promotion import classify_guidance  # noqa: E402
from arion.memory.reflector import DeterministicReflector  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep, StepOutcome, StepStatus, Task, TaskStatus, VerificationPolicy,
)
from arion.state.outcomes import (  # noqa: E402
    evaluate_completion, step_outcome, step_outcomes, unsettled_mutations,
)


def step(index=0, status=StepStatus.SUCCEEDED, *, attempts=1, outcome=None,
         policy="non_empty", params=None, result=None, error=None, required=True,
         capability="filesystem.read", action="read", skipped_reason=None):
    return PlanStep(
        index=index, intent="do work", capability=capability, action=action,
        scope="filesystem:read", params=params or {"path": "x"},
        verification=VerificationPolicy(policy, {}), status=status,
        attempts=attempts, result=result, error=error, required=required,
        outcome=outcome, skipped_reason=skipped_reason,
    )


def task(steps, status=TaskStatus.COMPLETED, description="do work"):
    return Task(id="t1", goal_id="g1", description=description, status=status,
                steps=steps)


def ev(kind, index=0, **detail):
    return SimpleNamespace(kind=kind, step_id=f"step_{index}", detail=detail)


def evaluate(steps, events=None, registry=None, description="do work"):
    t = task(steps, description=description)
    verdict = evaluate_completion(t, events or [], registry)
    outcomes = None
    return verdict


def episode_view(t, events=None, registry=None):
    ep = build_episode_from_task(t, events or [], registry)
    decision = classify_guidance(ep)
    return {
        "episode_outcome": ep.outcome,
        "episode_achievement": ep.achievement,
        "step_outcomes": ep.step_outcomes,
        "failures": len(ep.failures or []),
        "allow_positive": decision.allow_positive,
        "allow_negative": decision.allow_negative_observation,
        "lesson": DeterministicReflector().reflect(ep).lesson[:160],
    }


class MutationSpec:
    side_effects = "mutating"
    idempotent = False
    retry_safe = False
    trusted_verification = ()
    resource_kind = None
    resource_param = None


class MutatingRegistry:
    def action_spec(self, capability, action):
        return MutationSpec()


class EmptyRegistry:
    def action_spec(self, capability, action):
        return None


results = {}

# C1 — a stale persisted outcome on a FAILED row
s = step(0, StepStatus.FAILED, attempts=2, outcome="succeeded",
         error="verification failed", result={"v": 1})
t = task([s], TaskStatus.FAILED)
v = evaluate_completion(t, [], None)
results["C1_stale_outcome_on_failed_row"] = {
    "expected": "not_achieved (a FAILED row is not success)",
    "step_outcome": step_outcome(s).value,
    "achievement": v.achievement.value,
    "achieved": v.achieved,
}

# C1b — a stale SUCCEEDED row with no attempt and a persisted outcome
s = step(0, StepStatus.SUCCEEDED, attempts=0, outcome="succeeded", result={"v": 1})
v = evaluate_completion(task([s]), [], None)
results["C1b_succeeded_zero_attempts"] = {
    "expected": "not_achieved (no execution record)",
    "step_outcome": step_outcome(s).value,
    "achievement": v.achievement.value,
    "achieved": v.achieved,
}

# C2 — poisoned episode: stored achievement disagrees with its own evidence
ep = Episode(episode_id="ep1", goal="read notes.txt", outcome="failed",
             achievement="achieved", failures=[{"step": 0, "error": "boom"}],
             verification={"unverifiable": [0]})
d = classify_guidance(ep)
results["C2_poisoned_stored_achievement"] = {
    "expected": "allow_positive False (outcome failed, failure recorded, step unverifiable)",
    "allow_positive": d.allow_positive,
    "achievement": d.achievement.value,
}

# C2b — completed label, stored achievement, but unverifiable evidence
ep = Episode(episode_id="ep2", goal="read notes.txt", outcome="completed",
             achievement="achieved", verification={"unverifiable": [0]},
             plan_summary=[{"index": 0, "status": "succeeded", "required": True}])
d = classify_guidance(ep)
results["C2b_unverifiable_evidence_stored_achieved"] = {
    "expected": "allow_positive False (verification.unverifiable non-empty)",
    "allow_positive": d.allow_positive,
}

# C3 — goal postcondition is not an input to the predicate
s = step(0, StepStatus.SUCCEEDED, params={"path": "other.txt"},
         result={"content": "unrelated"})
v = evaluate_completion(task([s], description="read notes.txt"), [], None)
results["C3_substituted_resource_vs_goal"] = {
    "expected": "not achieved / unverified for the requested target",
    "goal": "read notes.txt",
    "step_target": "other.txt",
    "achievement": v.achievement.value,
    "achieved": v.achieved,
    "signature_has_goal": "description" in evaluate_completion.__code__.co_varnames[:2],
}

# C4 — two verified reads of one resource that disagree
steps = [step(0, result={"content": "A"}), step(1, result={"content": "B"})]
v = evaluate_completion(task(steps), [], None)
results["C4_conflicting_observations"] = {
    "expected": "unverified for the target; no positive guidance",
    "achievement": v.achievement.value,
    "achieved": v.achieved,
}

# C5 — interrupted mutation, durable row still RUNNING
s = step(0, StepStatus.RUNNING, attempts=1)
v = evaluate_completion(task([s], TaskStatus.FAILED), [ev("mutation.attempted")],
                        MutatingRegistry())
results["C5_interrupted_before_effect"] = {
    "expected": "in_doubt",
    "step_outcome": step_outcome(s, [ev("mutation.attempted")], MutationSpec()).value,
    "achievement": v.achievement.value,
}

# C5b — same row, settlement event present (effect applied)
s = step(0, StepStatus.RUNNING, attempts=1)
events = [ev("mutation.attempted"), ev("mutation.succeeded")]
v = evaluate_completion(task([s], TaskStatus.FAILED), events, MutatingRegistry())
results["C5b_interrupted_after_effect"] = {
    "expected": "in_doubt / at least not not_run",
    "step_outcome": step_outcome(s, events, MutationSpec()).value,
    "achievement": v.achievement.value,
}

# C6 — recovery with the capability no longer registered
s = step(0, StepStatus.RUNNING, attempts=1, capability="probe.gone",
         action="mutate")
t = task([s], TaskStatus.RUNNING)
fenced = unsettled_mutations(t, [ev("mutation.attempted")], EmptyRegistry())
results["C6_unknown_capability_at_recovery"] = {
    "expected": "fenced (unknown retry safety is not safe)",
    "fenced_steps": [st.index for st, _spec in fenced],
}

# C7 — required success + optional failure
steps = [step(0, result={"v": 1}),
         step(1, StepStatus.FAILED, error="optional step failed", required=False)]
t = task(steps)
v = evaluate_completion(t, [], None)
t.status = TaskStatus.COMPLETED
results["C7_optional_failure"] = {
    "expected": "achieved task; optional failure recorded; no claim the optional step succeeded",
    "achievement": v.achievement.value,
    "achieved": v.achieved,
    "episode": episode_view(t),
}

# C8 — retry orders
for name, status, first_ok in (
        ("C8a_failure_then_success", StepStatus.SUCCEEDED, False),
        ("C8b_success_then_failure", StepStatus.FAILED, True),
        ("C8c_failure_then_success_same_value", StepStatus.SUCCEEDED, False)):
    s = step(0, status, attempts=2, result={"v": 2}, error=None if status ==
             StepStatus.SUCCEEDED else "verification failed")
    v = evaluate_completion(task([s]), [], None)
    results[name] = {"expected": "achieved" if status is StepStatus.SUCCEEDED
                     else "not_achieved",
                     "achievement": v.achievement.value, "achieved": v.achieved}

# C9 — partial achievement (some required work missing)
steps = [step(0, result={"v": 1}),
         step(1, StepStatus.SKIPPED, attempts=0, skipped_reason="guidance")]
v = evaluate_completion(task(steps), [], None)
results["C9_partial_required_skip"] = {
    "expected": "non-success, partial",
    "achievement": v.achievement.value,
}

# C10 — no required work at all
steps = [step(0, required=False, result={"v": 1})]
v = evaluate_completion(task(steps), [], None)
results["C10_no_required_work"] = {
    "expected": "not achieved (fail closed)",
    "achievement": v.achievement.value,
}

# C11 — legacy row with no `required` field, skipped
s = step(0, StepStatus.SKIPPED, attempts=0)
s.required = True  # simulates the from_dict default
v = evaluate_completion(task([s]), [], None)
results["C11_legacy_missing_required_flag"] = {
    "expected": "required (fail closed) => not achieved",
    "achievement": v.achievement.value,
}

# C12 — verification absent on a success row
s = step(0, StepStatus.SUCCEEDED, policy="")
v = evaluate_completion(task([s]), [], None)
results["C12_success_without_policy"] = {
    "expected": "unverified",
    "step_outcome": step_outcome(s).value,
    "achievement": v.achievement.value,
}

# C13 — HTTP 500 with a shape policy and with the semantic policy
for label, policy, status_code in (
        ("C13a_http_500_shape_policy", "non_empty", 500),
        ("C13b_http_200_semantic_policy", "http_status_ok", 200),
        ("C13c_http_500_error_body_semantic", "http_status_ok", 500)):
    s = step(0, StepStatus.SUCCEEDED, policy=policy,
             params={"url": "https://example.test/x"},
             result={"status": status_code, "body": "body"},
             capability="http.get", action="get")
    v = evaluate_completion(task([s]), [], None)
    results[label] = {"expected": "non-success" if status_code >= 400 else "success",
                      "achievement": v.achievement.value,
                      "step_outcome": step_outcome(s).value}

# C14 — FAILED row with an unsettled mutation
s = step(0, StepStatus.FAILED, attempts=1, error="boom",
         capability="probe.mutate", action="mutate")
v = evaluate_completion(task([s], TaskStatus.FAILED), [ev("mutation.attempted")],
                        MutatingRegistry())
results["C14_failed_unsettled_mutation"] = {
    "expected": "in_doubt",
    "step_outcome": step_outcome(s, [ev("mutation.attempted")], MutationSpec()).value,
    "achievement": v.achievement.value,
}

print(json.dumps(results, indent=1, sort_keys=True))
