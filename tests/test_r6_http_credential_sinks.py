"""Issue #79 P0: no credential-bearing URL may reach a durable sink.

Fresh-03's follow-up found my first redaction increment insufficient: wrapped
`OSError` and propagated `CapabilityError` still carried arbitrary query keys
and fragments into durable state. Keyword rules ("token", "secret", "key") are
the wrong instrument - the exposure is *any* URL token inside *any* exception
text.

These tests drive a capability that raises nested exceptions carrying URLs with
an arbitrary query key (`receipt=`), userinfo and fragments, through the full
engine, and then scan every non-execution sink.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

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
from arion.resource_identifiers import scrub_urls
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
SECRET = "ARBITRARYVALUE42"
LEAKY_URL = f"https://user:hunter2@api.example.invalid/v1/items?receipt={SECRET}#frag"
SECOND_URL = f"http://svc:pw@other.example.invalid/path?x={SECRET}"


class LeakyCapability:
    """Raises a nested, wrapped exception carrying URLs the engine never saw."""

    name = "probe.leaky"
    description = "always fails with a credential-bearing URL in the text"
    actions = [ActionSpec(
        name="run", description="run", required_scope="probe:run",
        risk="low", side_effects="read_only", retry_safe=True, idempotent=True,
    )]

    def execute(self, action, params):
        try:
            raise OSError(f"connection reset by peer while reading {SECOND_URL}")
        except OSError as inner:
            raise CapabilityError(f"upstream failed for {LEAKY_URL}") from inner


def _engine(db: Path, sandbox: Path):
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(LeakyCapability())
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    cognitive = SQLiteCognitiveStore(db)
    wm = WorldStateMonitor(cognitive, sink=events)
    wm.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=wm,
    )
    memory = SQLiteMemoryStore(db)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read", "probe:run"},
            boundaries={FS: RelativePathBoundary()},
        ),
        goal_manager=gm, world_monitor=wm,
        memory=memory, reflector=DeterministicReflector(),
    )
    return engine, gm, storage, memory


def _sinks(engine, storage, memory, task) -> dict[str, str]:
    """The eight non-execution sinks, serialised for scanning."""
    episodes = memory.list_recent(limit=50)
    reflections = memory.list_recent_reflections(limit=50)
    approvals = engine.approval_store.list_requests()
    recoveries = storage.list_recoveries()
    registry = getattr(engine, "scheduler_registry", None)
    work = registry.list_work() if registry is not None else []
    return {
        "step.error": json.dumps([s.error for s in task.steps], default=str),
        "task.error": json.dumps(task.error, default=str),
        "events": json.dumps(
            [{"kind": e.kind, "detail": e.detail}
             for e in storage.list_events()], default=str),
        "episodes": json.dumps([e.to_dict() for e in episodes], default=str),
        "reflections": json.dumps([r.to_dict() for r in reflections], default=str),
        "approvals": json.dumps([a.to_dict() for a in approvals], default=str),
        "recovery": json.dumps([r.to_dict() for r in recoveries], default=str),
        "scheduler": json.dumps([w.to_dict() for w in work], default=str),
    }


@pytest.fixture()
def failing_run(tmp_path):
    sandbox = tmp_path / "repo"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("hello", encoding="utf-8")
    engine, gm, storage, memory = _engine(tmp_path / "leak.db", sandbox)
    goal = engine.submit_goal("run the leaky probe")
    task = engine.create_task(goal)
    from arion.state.models import PlanStep, VerificationPolicy

    task.steps = [PlanStep(
        index=0, intent="run probe", capability="probe.leaky", action="run",
        scope="probe:run", params={}, verification=VerificationPolicy("non_empty"),
    )]
    engine.storage.save_task(task)
    result = engine.run_task(task.id)
    yield engine, gm, storage, memory, result
    engine.shutdown()
    memory.close()


def test_no_sink_contains_the_credential(failing_run):
    engine, gm, storage, memory, result = failing_run
    task = storage.load_task(result.id)
    sinks = _sinks(engine, storage, memory, task)

    leaked = {name: SECRET in blob for name, blob in sinks.items()}
    assert not any(leaked.values()), f"credential reached: {leaked}"
    for blob in sinks.values():
        assert "hunter2" not in blob
        assert "pw@" not in blob


def test_eight_sinks_are_actually_scanned(failing_run):
    """Positive control for the scanner itself: it reads real rows."""
    engine, gm, storage, memory, result = failing_run
    task = storage.load_task(result.id)
    sinks = _sinks(engine, storage, memory, task)

    assert sinks["step.error"] not in ("[]", "")
    assert "probe.leaky" in sinks["events"]
    assert "task.failed" in sinks["events"] or "task.completed" in sinks["events"]
    assert len(sinks) == 8


def test_the_diagnosis_survives(failing_run):
    """Redaction must keep the refusal actionable: host, path and reason."""
    engine, gm, storage, memory, result = failing_run
    task = storage.load_task(result.id)
    error = task.steps[0].error or ""

    assert "api.example.invalid" in error
    assert "/v1/items" in error
    assert "query omitted" in error


def test_scrub_urls_is_structural_not_keyword_based():
    text = (
        f"failed {LEAKY_URL} and {SECOND_URL} (retry 1); "
        "plain words remain unchanged"
    )
    scrubbed = scrub_urls(text)

    assert SECRET not in scrubbed
    assert "hunter2" not in scrubbed
    assert "api.example.invalid/v1/items" in scrubbed
    assert "other.example.invalid/path" in scrubbed
    assert "plain words remain unchanged" in scrubbed


def test_scrub_urls_leaves_non_urls_alone():
    text = "file:///tmp/x is not fetched; relative/path stays"
    assert scrub_urls(text) == text
