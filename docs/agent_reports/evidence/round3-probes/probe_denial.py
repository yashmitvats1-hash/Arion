"""Round 3 Agent 1 probe: is an ordinary capability failure whose ERROR TEXT
happens to contain an authorization phrase classified as DENIED?
(Agent 6's arion/state/outcome.py infers DENIED/IN_DOUBT from substrings.)
"""
import importlib, json, sys, tempfile
from pathlib import Path
repo = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(repo))
m = importlib.import_module("tests.test_round21_outcome_truth")
from arion.capabilities.registry import ActionSpec

class TextualFailure:
    """A capability that fails for a NON-authorization reason whose message
    contains the words an authorization denial would use."""
    name = "probe.upstream"
    description = "fails with upstream wording"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={},
        default_verification={"policy": "non_empty"},
    )]
    def execute(self, action, params):
        raise RuntimeError("remote service: operation not permitted by upstream provider")

root = Path(tempfile.mkdtemp(prefix="denialprobe-"))
step = m.PlanStep(index=0, intent="probe", capability="probe.upstream", action="get",
                  scope="filesystem:read", params={},
                  verification=m.VerificationPolicy("non_empty"), max_attempts=1)
engine, _ = m._engine(root, planner=m.FixedPlanner([step], {"probe.upstream"}),
                      capabilities=[TextualFailure()])
try:
    goal = engine.submit_goal("probe the upstream tool")
    final = engine.run_goal(goal.id)
    task = engine.goal_manager.task_history(goal.id)[-1]
    out = {"tree": repo.name, "goal": final.status.value,
           "task_status": task.status.value, "task_error": task.error,
           "step_status": task.steps[0].status.value, "step_error": task.steps[0].error,
           "step_outcome_field": getattr(task.steps[0], "outcome", "<absent>")}
    try:
        events = engine.storage.list_events(task.id)
        out["task_terminal_events"] = [
            (e.kind, {k: v for k, v in (e.detail or {}).items()
                      if k in ("outcome", "error", "unsatisfied_required", "reason")})
            for e in events if e.kind in ("task.completed", "task.failed", "task.outcome")
            or e.kind.startswith("verification.")
        ]
        out["denial_events"] = [e.kind for e in events
                                if e.kind in ("permission.denied", "approval.denied")]
    except Exception as exc:
        out["events_error"] = repr(exc)
    try:
        episodes, reflections, guidance, beliefs = m._knowledge(engine, "probe the upstream tool")
        out["episode_outcomes"] = [e.outcome for e in episodes]
        out["guidance"] = [(g.category, getattr(g, "strategy", None)) for g in guidance]
        out["beliefs"] = [(b.confidence, b.statement[:140]) for b in beliefs]
    except Exception as exc:
        out["knowledge_error"] = repr(exc)
    print(json.dumps(out, indent=1, default=str))
finally:
    engine.close()
