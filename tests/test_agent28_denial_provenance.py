"""Execution error text must not impersonate an authorization decision."""
import copy
import importlib.util
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.memory.models import EpisodeFilter
from arion.state.models import PlanStep, VerificationPolicy


class FailingCapability:
    name = "agent28.fail"
    description = "deterministic execution error"
    actions = [ActionSpec(name="get", description="get", required_scope="filesystem:read",
                          risk="low", side_effects="read_only",
                          resource_kind="filesystem:path", resource_param="path",
                          param_schema={"path": {"type": "string", "required": True}},
                          default_verification={"policy": "non_empty"})]

    def execute(self, action, params):
        raise CapabilityError("upstream operation not permitted by remote service")


class FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, step):
        self.step = step

    def plan(self, goal_description, task_id, registry, context=None):
        return [copy.deepcopy(self.step)]

    def required_capabilities(self, goal_description):
        return {"agent28.fail"}


@pytest.mark.xfail(importlib.util.find_spec("arion.state.outcome") is not None,
                   strict=True, reason="candidate outcome contract misclassifies execution error as denial")
def test_execution_error_containing_denial_words_is_not_authorization(tmp_path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    step = PlanStep(index=0, intent="probe", capability="agent28.fail", action="get",
                    scope="filesystem:read", params={"path": "notes.txt"}, max_attempts=1,
                    verification=VerificationPolicy("non_empty"))
    engine = build_engine(tmp_path / "state.db", sandbox, planner=FixedPlanner(step),
                          model_config=SimpleNamespace(enabled=False, fallback_enabled=False,
                                                       reflection_enabled=False))
    try:
        engine.registry.register(FailingCapability())
        goal = engine.submit_goal("probe failing service")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        events = engine.storage.list_events(task.id)
        assert not [e for e in events if e.kind in ("permission.denied", "approval.denied")]
        episodes = list(engine.memory.search_episodes(EpisodeFilter()))
        assert episodes and all(ep.outcome != "denied" for ep in episodes)
    finally:
        engine.close()
