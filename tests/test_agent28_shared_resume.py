"""Shared scheduler must actually recover retry-safe interrupted work."""
import pytest

from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage


class RetrySafeRead:
    name = "agent28.retry_read"
    description = "retry safe read"
    actions = [ActionSpec(name="read", description="read", required_scope="agent28:read",
                          risk="low", side_effects="read_only", retry_safe=True,
                          idempotent=True)]

    def __init__(self):
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        return {"content": "verified read"}


@pytest.mark.xfail(strict=True, reason="shared scheduler does not recover durable RUNNING retry-safe steps")
def test_shared_scheduler_redispatches_interrupted_retry_safe_step(tmp_path):
    db = SQLiteStorage(tmp_path / "state.db")
    capability = RetrySafeRead()
    registry = CapabilityRegistry()
    registry.register(capability)
    planner = DeterministicPlanner()
    engine = ArionEngine(storage=db, registry=registry, planner=planner,
                         router=DeterministicRouter(planner), events=EventLogger(sinks=[db]),
                         policy=ResourcePolicy(allowed_scopes={"agent28:read"}),
                         max_concurrency=2, scheduler_reclaim_on_start=False)
    try:
        goal = engine.submit_goal("retry interrupted read")
        task = Task(id="agent28-interrupted", goal_id=goal.id, description="retry read")
        task.steps = [PlanStep(index=0, intent="read", capability=capability.name, action="read",
                               scope="agent28:read", params={}, status=StepStatus.RUNNING,
                               attempts=1, max_attempts=1, verification=VerificationPolicy("non_empty"))]
        db.save_task(task)
        result = engine.run_tasks([task.id])[task.id]
        assert capability.calls == 1, (capability.calls, result.status, result.steps[0].status)
        assert result.status == TaskStatus.COMPLETED
        assert result.steps[0].status == StepStatus.SUCCEEDED
    finally:
        engine.shutdown()
