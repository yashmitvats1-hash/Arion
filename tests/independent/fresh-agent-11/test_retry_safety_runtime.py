"""Fresh-11 runtime reproducer: truthiness of retry_safe drives real retries.

Baseline / interim / non-canonical: main @ 77dad38.
Uses the SHIPPED filesystem.append capability harness
(tests/test_append_execution.py pattern) but swaps only the ActionSpec
declaration - nothing in arion/** is modified.

Expected on baseline: a mutating, non-idempotent append declared with
`retry_safe="false"` (string) or with retry_safe OMITTED (default True)
is RETRIED by the engine, and no recovery record is written - i.e. a
declaration error turns into repeated mutation. These tests FAIL on
baseline; the failure is the evidence.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
import arion
assert str(REPO) in arion.__file__

import pytest

from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.observability.events import EventLogger
from arion.orchestration.authz import (
    ApprovalOutcome, PendingApprovalHandler, RelativePathBoundary, ResourcePolicy,
)
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
GOOD = dict(name="append", description="append", required_scope="filesystem:write",
            risk="high", side_effects="mutating", reversible=False, idempotent=False)


def _spec(**overrides) -> ActionSpec:
    kwargs = dict(GOOD)
    kwargs.update(overrides)
    return ActionSpec(**kwargs)


class _DeclaredAppend(FilesystemAppendCapability):
    """Shipped append, with an intentionally malformed retry declaration."""

    def __init__(self, sandbox, spec: ActionSpec):
        super().__init__(sandbox)
        self.actions = [spec]
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        super().execute(action, dict(params))
        raise CapabilityError("fsync failed after append")


class AppendPlanner:
    def plan(self, goal_description, task_id, registry, context=None):
        return [
            PlanStep(index=0, intent="append notes", capability="filesystem.append",
                     action="append", scope="filesystem:write",
                     params={"path": "notes.txt", "content": " world", "create": False},
                     verification=VerificationPolicy("append_verified")),
        ]

    def required_capabilities(self, goal_description):
        return {"filesystem.append"}


def _policy():
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(), risk_approve={"high"},
        boundaries={FS: RelativePathBoundary()},
    )


def _engine(db_path, sandbox, cap):
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    registry.register(cap)
    events = EventLogger(sinks=[storage])
    planner = AppendPlanner()
    cognitive = SQLiteCognitiveStore(db_path)
    wm = WorldStateMonitor(cognitive, sink=events)
    wm.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(storage=storage, cognitive_store=cognitive, events=events,
                     strategy_selector=StrategySelector(),
                     progress_evaluator=DeterministicProgressEvaluator(),
                     world_monitor=wm)
    engine = ArionEngine(storage=storage, registry=registry, planner=planner,
                         router=DeterministicRouter(planner), events=events,
                         policy=_policy(), approval_handler=PendingApprovalHandler(),
                         goal_manager=gm, world_monitor=wm)
    return engine, gm, storage


def _sandbox(tmp_path):
    sb = tmp_path / "asandbox"
    sb.mkdir(parents=True, exist_ok=True)
    (sb / "notes.txt").write_text("hello", encoding="utf-8")
    return sb


def _run(tmp_path, cap):
    sb = _sandbox(tmp_path)
    engine, gm, storage = _engine(tmp_path / "t.db", sb, cap)
    gid = engine.submit_goal("append notes").id
    engine.run_goal(gid)
    req = engine.approval_store.list_requests()[-1]
    engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED, actor="user:alice")
    engine.run_goal(gid)
    task = gm.task_history(gid)[-1]
    recoveries = list(engine.recovery_store.list_recoveries())
    storage.close()
    return task, recoveries, sb


def test_control_well_declared_mutation_is_attempted_once_with_recovery(tmp_path):
    """Positive control: correct declaration => 1 attempt + recovery required."""
    cap = _DeclaredAppend(_sandbox(tmp_path), _spec(retry_safe=False))
    cap.sandbox_root = tmp_path / "asandbox"  # unused; kept for clarity
    task, recoveries, sb = _run(tmp_path, cap)
    assert task.status == TaskStatus.FAILED
    assert cap.calls == 1, f"attempted {cap.calls}x"
    assert "recovery required" in (task.error or "")
    assert len(recoveries) == 1


def test_string_retry_safe_false_causes_retry_of_mutation(tmp_path):
    """DEFECT: retry_safe='false' (truthy string) retries a mutation."""
    cap = _DeclaredAppend(_sandbox(tmp_path), _spec(retry_safe="false"))
    task, recoveries, sb = _run(tmp_path, cap)
    assert cap.calls == 1, (
        f"mutating append attempted {cap.calls}x because retry_safe="
        f"{cap.actions[0].retry_safe!r} is truthy"
    )
    assert len(recoveries) == 1, "no recovery record written for a failed non-retry-safe mutation"
    duplicated = (sb / "notes.txt").read_text(encoding="utf-8")
    assert duplicated == "hello world", (
        f"mutation applied repeatedly: notes.txt={duplicated!r}"
    )


def test_omitted_retry_safe_on_mutation_causes_retry(tmp_path):
    """DEFECT: omitting retry_safe defaults to True and retries a mutation."""
    spec = ActionSpec(name="append", description="append",
                      required_scope="filesystem:write", risk="high",
                      side_effects="mutating", reversible=False, idempotent=False)
    cap = _DeclaredAppend(_sandbox(tmp_path), spec)
    task, recoveries, sb = _run(tmp_path, cap)
    assert cap.calls == 1, (
        f"mutating append attempted {cap.calls}x with retry_safe omitted "
        f"(default={spec.retry_safe!r}); notes.txt="
        f"{(sb / 'notes.txt').read_text(encoding='utf-8')!r}"
    )
