"""Agent 10 (round 2) — expected-state truth table for Agent 3's contract.

Each row states the expected task/achievement/memory state required by the
acceptance conditions in Issue #45 and by the 30-agent work orders, evaluates
Agent 3's implementation at f10fda7, and records PASS / FAIL / NOT EVALUABLE.

Run (from repository root):
    PYTHONPATH=/tmp/arion-cmp/a3r2 python build_truth_table.py > table.json

The tree extraction command is documented in the report. No repository file
in the candidate tree is modified.
"""
import json
import sys
from types import SimpleNamespace


from arion.memory.lifecycle import build_episode_from_task  # noqa: E402
from arion.memory.models import Episode  # noqa: E402
from arion.memory.promotion import classify_guidance, episode_achievement  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy,
)
from arion.state.outcomes import (  # noqa: E402
    evaluate_completion, step_is_accomplished, step_outcome, unsettled_mutations,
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


def task(steps, description="do work", status=TaskStatus.COMPLETED):
    return Task(id="t1", goal_id="g1", description=description, status=status,
                steps=steps)


def ev(kind, index=0, **detail):
    return SimpleNamespace(kind=kind, step_id=f"step_{index}", detail=detail)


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


def measure(steps, events=None, registry=None, description="do work",
            task_status=TaskStatus.COMPLETED, with_episode=False):
    t = task(steps, description=description, status=task_status)
    verdict = evaluate_completion(t, events or [], registry)
    out = {
        "achievement": verdict.achievement.value,
        "achieved": verdict.achieved,
        "step_outcomes": {i: o.value for i, o in
                          sorted(__import__("arion.state.outcomes", fromlist=["step_outcomes"]).step_outcomes(
                              t.steps, events or [], registry).items())},
    }
    if with_episode:
        ep = build_episode_from_task(t, events or [], registry)
        decision = classify_guidance(ep)
        out.update({
            "episode_outcome": ep.outcome,
            "episode_achievement": ep.achievement,
            "allow_positive": decision.allow_positive,
            "failures": len(ep.failures or []),
        })
    return out


ROWS = []


def row(rid, timeline, focus, expected, fn, check):
    ROWS.append({"id": rid, "timeline": timeline, "focus": focus,
                 "expected": expected, "fn": fn, "check": check})


# --- required/optional success ------------------------------------------------
row("R01", "required step executed and verified", "partial achievement",
    {"achievement": "achieved", "achieved": True, "allow_positive": True},
    lambda: measure([step(0, result={"v": 1})], with_episode=True),
    lambda a: a["achieved"] and a["allow_positive"])

row("R02", "required verified success + optional failure", "optional failure",
    {"achievement": "achieved", "achieved": True, "allow_positive": True,
     "failures": 1},
    lambda: measure([step(0, result={"v": 1}),
                     step(1, StepStatus.FAILED, error="optional failed",
                          required=False)], with_episode=True),
    lambda a: a["achieved"] and a["allow_positive"] and a["failures"] == 1)

row("R03", "required verified success + optional skip", "optional failure",
    {"achievement": "achieved", "achieved": True, "allow_positive": True},
    lambda: measure([step(0, result={"v": 1}),
                     step(1, StepStatus.SKIPPED, attempts=0, required=False)],
                    with_episode=True),
    lambda a: a["achieved"] and a["allow_positive"])

row("R04", "required skipped", "partial achievement",
    {"achievement": "non-success", "achieved": False, "allow_positive": False},
    lambda: measure([step(0, StepStatus.SKIPPED, attempts=0,
                          skipped_reason="guidance")], with_episode=True),
    lambda a: not a["achieved"] and not a["allow_positive"])

row("R05", "required failed", "partial achievement",
    {"achievement": "non-success", "achieved": False, "allow_positive": False},
    lambda: measure([step(0, StepStatus.FAILED, error="boom")], with_episode=True),
    lambda a: not a["achieved"] and not a["allow_positive"])

row("R06", "required denied (permission.denied event)", "partial achievement",
    {"achievement": "non-success", "achieved": False, "allow_positive": False},
    lambda: measure([step(0, StepStatus.FAILED, error="denied")],
                    events=[ev("permission.denied")], with_episode=True),
    lambda a: not a["achieved"] and not a["allow_positive"])

row("R07", "error text 'not permitted', no decision event", "partial achievement",
    {"achievement": "non-success", "achieved": False, "allow_positive": False},
    lambda: measure([step(0, StepStatus.FAILED, error="raised: not permitted")],
                    events=[ev("error", error="not permitted")], with_episode=True),
    lambda a: not a["achieved"] and not a["allow_positive"])

row("R08", "success row with no verification policy", "partial achievement",
    {"achievement": "unverified", "achieved": False, "allow_positive": False},
    lambda: measure([step(0, policy="")], with_episode=True),
    lambda a: not a["achieved"] and not a["allow_positive"])

# --- in doubt -----------------------------------------------------------------
row("R09", "FAILED row, mutation attempted, never settled", "stale attempts",
    {"achievement": "in_doubt", "achieved": False},
    lambda: measure([step(0, StepStatus.FAILED, attempts=1, error="boom",
                          capability="probe.mutate", action="mutate")],
                    events=[ev("mutation.attempted")], registry=MutatingRegistry()),
    lambda a: a["achievement"] == "in_doubt")

row("R10", "RUNNING row, mutation attempted, never settled", "stale attempts",
    {"achievement": "in_doubt", "achieved": False},
    lambda: measure([step(0, StepStatus.RUNNING, attempts=1)],
                    events=[ev("mutation.attempted")], registry=MutatingRegistry(),
                    task_status=TaskStatus.FAILED),
    lambda a: a["achievement"] == "in_doubt")

row("R11", "RUNNING row, mutation attempted AND settled (effect applied)",
    "stale attempts",
    {"achievement": "in_doubt", "achieved": False},
    lambda: measure([step(0, StepStatus.RUNNING, attempts=1)],
                    events=[ev("mutation.attempted"), ev("mutation.succeeded")],
                    registry=MutatingRegistry(), task_status=TaskStatus.FAILED),
    lambda a: a["achievement"] == "in_doubt")

# --- stale persisted labels ---------------------------------------------------
row("R12", "SKIPPED required row carrying a stale outcome='succeeded'",
    "stale attempts",
    {"achievement": "non-success", "achieved": False},
    lambda: measure([step(0, StepStatus.SKIPPED, outcome="succeeded")],
                    with_episode=True),
    lambda a: not a["achieved"])

row("R13", "FAILED row carrying a stale outcome='succeeded'", "stale attempts",
    {"achievement": "non-success", "achieved": False},
    lambda: measure([step(0, StepStatus.FAILED, attempts=2,
                          outcome="succeeded", error="verification failed")],
                    with_episode=True),
    lambda a: not a["achieved"])

row("R14", "SUCCEEDED label with zero attempts and no execution record",
    "stale attempts",
    {"achievement": "non-success", "achieved": False},
    lambda: measure([step(0, attempts=0, outcome="succeeded")], with_episode=True),
    lambda a: not a["achieved"])

row("R15", "two verified reads of one resource disagree", "conflicting observations",
    {"achievement": "unverified", "achieved": False, "allow_positive": False},
    lambda: measure([step(0, result={"content": "A"}),
                     step(1, result={"content": "B"})], with_episode=True),
    lambda a: not a["achieved"] and not a["allow_positive"])

row("R26", "SUCCEEDED label, zero attempts, no persisted outcome, result present",
    "stale attempts",
    {"achievement": "non-success", "achieved": False},
    lambda: measure([step(0, attempts=0, result={"v": 1})], with_episode=True),
    lambda a: not a["achieved"])

row("R27", "SUCCEEDED label with NO result and no verification evidence",
    "stale attempts",
    {"achievement": "non-success", "achieved": False},
    lambda: measure([step(0, result=None, attempts=1)], with_episode=True),
    lambda a: not a["achieved"])

# --- retries ------------------------------------------------------------------
row("R16", "attempt 1 fails verification, attempt 2 verifies (different value)",
    "retries",
    {"achievement": "achieved", "achieved": True},
    lambda: measure([step(0, attempts=2, result={"v": 2})], with_episode=True),
    lambda a: a["achieved"])

row("R17", "attempt 1 verifies, attempt 2 fails", "retries",
    {"achievement": "non-success", "achieved": False},
    lambda: measure([step(0, StepStatus.FAILED, attempts=2, error="verification failed")],
                    with_episode=True),
    lambda a: not a["achieved"])

row("R18", "one required succeeded, another required failed", "partial achievement",
    {"achievement": "partial", "achieved": False},
    lambda: measure([step(0, result={"v": 1}),
                     step(1, StepStatus.FAILED, error="boom")], with_episode=True),
    lambda a: a["achievement"] == "partial" and not a["achieved"])

row("R19", "plan declares no required work", "partial achievement",
    {"achievement": "not_achieved", "achieved": False},
    lambda: measure([step(0, required=False, result={"v": 1})]),
    lambda a: a["achievement"] == "not_achieved")

row("R20", "legacy episode: completed, statuses succeeded, no verification data",
    "stale attempts",
    {"achievement": "unverified", "allow_positive": False},
    lambda: (lambda ep: {"achievement": episode_achievement(ep).value,
                         "allow_positive": classify_guidance(ep).allow_positive})(
        Episode(episode_id="e", goal="g", outcome="completed",
                plan_summary=[{"index": 0, "status": "succeeded", "required": True}],
                actions=[{"capability": "filesystem.read", "action": "read",
                          "status": "succeeded", "attempts": 1}])),
    lambda a: a["achievement"] != "achieved" and not a["allow_positive"])

row("R21", "poisoned episode: outcome failed, stored achievement 'achieved'",
    "stale attempts",
    {"achievement": "not_achieved", "allow_positive": False},
    lambda: (lambda ep: {"achievement": classify_guidance(ep).achievement.value,
                         "allow_positive": classify_guidance(ep).allow_positive})(
        Episode(episode_id="e", goal="g", outcome="failed",
                achievement="achieved",
                failures=[{"step": 0, "error": "boom"}],
                verification={"unverifiable": [0]})),
    lambda a: not a["allow_positive"])

# --- goal postcondition -------------------------------------------------------
row("R22", "goal 'read notes.txt'; the verified step targeted other.txt",
    "goal postconditions",
    {"achievement": "non-success", "goal_input_present": True},
    lambda: {**measure([step(0, params={"path": "other.txt"},
                             result={"content": "unrelated"})],
                       description="read notes.txt"),
             "goal_input_present": "description" in
                evaluate_completion.__code__.co_varnames[:3]},
    lambda a: a["goal_input_present"] and not a["achieved"])

# --- verification policies ----------------------------------------------------
row("R23", "http.get 200 with declared http_status_ok", "retries",
    {"achievement": "achieved", "achieved": True},
    lambda: measure([step(0, policy="http_status_ok",
                          params={"url": "https://example.test/x"},
                          result={"status": 200, "body": "ok"},
                          capability="http.get", action="get")]),
    lambda a: a["achieved"])

row("R24", "http.get 500 body under a plan-requested shape policy", "retries",
    {"achievement": "non-success", "achieved": False},
    lambda: measure([step(0, policy="non_empty",
                          params={"url": "https://example.test/x"},
                          result={"status": 500, "body": "err"},
                          capability="http.get", action="get")]),
    lambda a: not a["achieved"])

# --- recovery fencing ---------------------------------------------------------
row("R25", "recovery: mutation attempted, capability no longer registered",
    "stale attempts",
    {"fenced": [0]},
    lambda: {"fenced": [s.index for s, _spec in unsettled_mutations(
        task([step(0, StepStatus.RUNNING, attempts=1,
                   capability="probe.gone", action="mutate")],
             status=TaskStatus.RUNNING),
        [ev("mutation.attempted")], EmptyRegistry())]},
    lambda a: a["fenced"] == [0])

results = []
for r in ROWS:
    try:
        actual = r["fn"]()
        passed = bool(r["check"](actual))
        verdict = "PASS" if passed else "FAIL"
    except Exception as exc:  # noqa: BLE001
        actual = {"error": repr(exc)}
        verdict = "NOT EVALUABLE"
    results.append({
        "id": r["id"], "timeline": r["timeline"], "focus": r["focus"],
        "expected": r["expected"], "actual": actual, "verdict": verdict,
    })

summary = {
    "target": "arena/b359d664-arion@f10fda73f2b99812beb7847f8ba3ff577a4b96c6",
    "evaluator": "Agent 10 (independent) — arion/state/outcomes.py + arion/memory/promotion.py",
    "environment": "Python 3.11.2, pytest 9.2.0 (classifiers are pure and need neither)",
    "counts": {
        "PASS": sum(1 for r in results if r["verdict"] == "PASS"),
        "FAIL": sum(1 for r in results if r["verdict"] == "FAIL"),
        "NOT EVALUABLE": sum(1 for r in results if r["verdict"] == "NOT EVALUABLE"),
    },
    "rows": results,
}
print(json.dumps(summary, indent=1, sort_keys=True))
