"""Sink scanner: does a credential-bearing URL in a wrapped exception reach
durable state? Run from a tree root with PYTHONPATH=."""
import json
import tempfile
from pathlib import Path

import arion
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, VerificationPolicy
from arion.state.store import SQLiteStorage

SECRET = "ARBITRARYVALUE42"
URL1 = f"https://user:hunter2@api.example.invalid/v1/items?receipt={SECRET}#frag"
URL2 = f"http://svc:pw@other.example.invalid/path?x={SECRET}"
print("tree:", arion.__file__)


class Leaky:
    name = "probe.leaky"
    description = "fails with credential URLs"
    actions = [ActionSpec(name="run", description="run", required_scope="probe:run",
                          risk="low", side_effects="read_only", retry_safe=True,
                          idempotent=True)]

    def execute(self, action, params):
        try:
            raise OSError(f"connection reset reading {URL2}")
        except OSError as inner:
            raise CapabilityError(f"upstream failed for {URL1}") from inner


tmp = Path(tempfile.mkdtemp(prefix="sink-"))
sandbox = tmp / "repo"
sandbox.mkdir()
(tmp / "x").write_text("", encoding="utf-8")
db = tmp / "a.db"
storage = SQLiteStorage(db)
registry = CapabilityRegistry()
registry.register(FilesystemReadCapability(sandbox))
registry.register(Leaky())
events = EventLogger(sinks=[storage])
planner = DeterministicPlanner()
cog = SQLiteCognitiveStore(db)
wm = WorldStateMonitor(cog, sink=events)
wm.observe("registered_capabilities", sorted(registry.list()), source="system")
gm = GoalManager(storage=storage, cognitive_store=cog, events=events,
                 strategy_selector=StrategySelector(),
                 progress_evaluator=DeterministicProgressEvaluator(),
                 world_monitor=wm)
memory = SQLiteMemoryStore(db)
engine = ArionEngine(storage=storage, registry=registry, planner=planner,
                     router=DeterministicRouter(planner), events=events,
                     policy=ResourcePolicy(allowed_scopes={"filesystem:read", "probe:run"},
                                           boundaries={"filesystem:path": RelativePathBoundary()}),
                     goal_manager=gm, world_monitor=wm, memory=memory,
                     reflector=DeterministicReflector())
goal = engine.submit_goal("run the leaky probe")
task = engine.create_task(goal)
task.steps = [PlanStep(index=0, intent="run", capability="probe.leaky", action="run",
                       scope="probe:run", params={},
                       verification=VerificationPolicy("non_empty"))]
storage.save_task(task)
result = engine.run_task(task.id)
task = storage.load_task(result.id)

sinks = {
    "step.error": json.dumps([s.error for s in task.steps], default=str),
    "task.error": json.dumps(task.error, default=str),
    "events": json.dumps([{"kind": e.kind, "detail": e.detail} for e in storage.list_events()], default=str),
    "episodes": json.dumps([e.to_dict() for e in memory.list_recent(limit=50)], default=str),
    "reflections": json.dumps([r.to_dict() for r in memory.list_recent_reflections(limit=50)], default=str),
    "approvals": json.dumps([a.to_dict() for a in engine.approval_store.list_requests()], default=str),
    "recovery": json.dumps([r.to_dict() for r in storage.list_recoveries()], default=str),
}
reg = getattr(engine, "scheduler_registry", None)
sinks["scheduler"] = json.dumps(
    [w.to_dict() for w in reg.list_work()] if reg is not None else [], default=str)

leaks = {k: SECRET in v for k, v in sinks.items()}
print(json.dumps({"leaks": leaks, "step_error": task.steps[0].error}, indent=2, default=str))
print("RESULT: sinks_leaked=%s" % sorted(k for k, v in leaks.items() if v))
engine.shutdown()
