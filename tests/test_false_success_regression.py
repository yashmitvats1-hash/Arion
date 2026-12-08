"""FALSE-SUCCESS REGRESSION GATE (central integration review, 2026-12-03).

The central question this file answers permanently, end to end:

    Can Arion incorrectly believe it completed a task, RETAIN that belief,
    and make FUTURE DECISIONS based on it?

Pinned answer: NO. Skipped, denied, failed or unverified work can never
become a validated success or reliable knowledge:

  * An all-SKIPPED task does reach terminal COMPLETED - skipped steps are
    terminal BY DESIGN (the task must always reach a terminal state) and
    the completion is fully audited (step.skipped events + the
    task.completed skipped_steps count). But the LEARNING layer must never
    convert that into success:
      - no 'prefer' guidance is minted for a resource that never executed
        (guidance.py FALSE-SUCCESS GUARD),
      - the reflection never claims the steps succeeded or the goal is
        achievable (reflector.py FALSE-SUCCESS GUARD),
      - no "is achievable" belief is persisted to durable cognitive state,
      - a future planning context built from that memory contains no
        guidance acting on the unexecuted resource.
  * Denied work fails closed: permission.denied audit, task FAILED,
    episode 'denied', avoid/defer guidance, never 'prefer'.
  * Verification failure marks the task FAILED and teaches avoidance.
  * Verification refusal (a mutating action with no usable policy) is
    refused BEFORE execution - capability.executed is never emitted.

Every scenario runs the real engine with the real memory/reflection/
belief pipeline. Deterministic, offline, no LLM, no network (ADR-008).
"""

from __future__ import annotations

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import ActionSpec, CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


class _UndeclaredMutation:
    """A mutating capability whose ActionSpec declares NO verification."""

    name = "custom.mutate"
    description = "mutating capability with no declared verification"
    actions = [
        ActionSpec(
            name="mutate", description="mutate something",
            required_scope="filesystem:write", risk="low",
            side_effects="mutating", retry_safe=True,
            default_verification=None,
        ),
    ]

    def execute(self, action, params):  # pragma: no cover - must never run
        raise AssertionError("refused mutation must never execute")


def _engine(db_path, sandbox, *, allowed_scopes=None, with_mutation=False):
    """Real engine + real learning pipeline (memory, reflector, beliefs)."""
    storage = SQLiteStorage(db_path)
    memory = SQLiteMemoryStore(db_path)
    cog_store = SQLiteCognitiveStore(db_path)
    deriver = DeterministicBeliefDeriver()
    cognition = CognitiveState(memory, cog_store, deriver)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    if with_mutation:
        registry.register(_UndeclaredMutation())
    events = EventLogger(sinks=[storage])
    engine = ArionEngine(
        storage=storage, registry=registry, planner=DeterministicPlanner(),
        router=DeterministicRouter(DeterministicPlanner()), events=events,
        policy=ResourcePolicy(
            allowed_scopes=allowed_scopes,
            boundaries={FS: RelativePathBoundary()},
        ),
        memory=memory, reflector=DeterministicReflector(),
        cognition=cognition, belief_deriver=deriver,
    )
    return engine, storage, memory, cog_store


def _step(index, capability="filesystem.read", action="read", params=None,
          scope="filesystem:read", verification=None, depends_on=None):
    return PlanStep(
        index=index, intent=f"s{index}", capability=capability, action=action,
        scope=scope, params=params or {"path": "README.md"},
        verification=verification or VerificationPolicy("non_empty"),
        depends_on=list(depends_on or []),
    )


def _skip(step, reason="no safe alternative per memory guidance"):
    """Apply an explicit skip exactly as memory guidance does."""
    step.status = StepStatus.SKIPPED
    step.skipped_reason = reason
    step.guidance.append({
        "category": "step_skipped", "capability": step.capability,
        "action": step.action, "resource": step.params.get("path"),
        "guidance_id": "g_prev", "episode_id": "ep_prev",
        "reflection_id": "refl_prev", "reason": reason,
    })
    return step


def _run(engine, storage, steps, goal_text):
    goal = engine.submit_goal(goal_text)
    task = engine.create_task(goal)
    task.steps = steps
    storage.save_task(task)
    return engine.run_task(task.id)


def _episode_for(memory, task_id):
    ep = memory.get_episode_by_task(task_id)
    refl = memory.get_reflection(ep.reflection_id) if ep and ep.reflection_id else None
    return ep, refl


def _achievable_beliefs(cog_store):
    return [b for b in cog_store.list_beliefs(limit=100)
            if "is achievable" in b.statement]


# ---------------------------------------------------------------------------
# A. ALL steps skipped: terminal COMPLETED is the designed contract, but it
#    must NEVER become validated success or reliable knowledge.
# ---------------------------------------------------------------------------

def test_all_skipped_completion_is_audited_not_hidden(tmp_path, sandbox):
    """The designed contract still holds: terminal state + full audit."""
    engine, storage, memory, cog = _engine(tmp_path / "a.db", sandbox)
    steps = [_skip(_step(0, params={"path": "README.md"})),
             _skip(_step(1, action="list", params={"path": "."}))]
    result = _run(engine, storage, steps, "all skipped goal")

    assert result.status == TaskStatus.COMPLETED  # terminal, by design
    kinds = [e.kind for e in storage.list_events(result.id)]
    assert kinds.count("step.skipped") == 2       # every skip audited
    completed = [e for e in storage.list_events(result.id)
                 if e.kind == "task.completed"][0]
    assert completed.detail["skipped_steps"] == 2  # completion is transparent
    assert "capability.executed" not in kinds      # nothing ran
    storage.close()
    memory.close()
    cog.close()


def test_all_skipped_never_mints_prefer_guidance(tmp_path, sandbox):
    """FALSE-SUCCESS GUARD: no 'prefer' for a resource that never executed."""
    engine, storage, memory, cog = _engine(tmp_path / "b.db", sandbox)
    steps = [_skip(_step(0, params={"path": "README.md"})),
             _skip(_step(1, action="list", params={"path": "."}))]
    result = _run(engine, storage, steps, "prefer guard goal")

    ep, refl = _episode_for(memory, result.id)
    assert ep is not None and ep.outcome == "completed"  # task-level terminal
    guidance = DeterministicMemoryGuidance().build([ep], [refl] if refl else [])
    assert not guidance or all(g.category != "prefer" for g in guidance), \
        "zero-execution completion must never mint 'prefer' guidance"
    storage.close()
    memory.close()
    cog.close()


def test_all_skipped_reflection_never_claims_success(tmp_path, sandbox):
    """The durable reflection text must not assert success or reuse."""
    engine, storage, memory, cog = _engine(tmp_path / "c.db", sandbox)
    steps = [_skip(_step(0, params={"path": "README.md"}))]
    result = _run(engine, storage, steps, "reflector guard goal")

    ep, refl = _episode_for(memory, result.id)
    assert refl is not None
    assert "no executed, verified work" in refl.lesson
    assert "achievable" not in refl.lesson.lower()
    assert "do not treat this as evidence of success" in refl.recommendation.lower()
    assert "reuse a similar plan" not in refl.recommendation.lower()
    assert refl.confidence == "low"
    storage.close()
    memory.close()
    cog.close()


def test_all_skipped_persists_no_achievable_belief(tmp_path, sandbox):
    """FALSE-SUCCESS GUARD: durable cognitive state learns nothing false."""
    engine, storage, memory, cog = _engine(tmp_path / "d.db", sandbox)
    steps = [_skip(_step(0, params={"path": "README.md"}))]
    result = _run(engine, storage, steps, "belief guard goal")

    assert result.status == TaskStatus.COMPLETED  # terminal by design...
    assert _achievable_beliefs(cog) == [], \
        "an unexecuted resource must never become an 'is achievable' belief"
    for b in cog.list_beliefs(limit=100):
        assert "README.md" not in b.statement or "not " in b.statement.lower()
    storage.close()
    memory.close()
    cog.close()


def test_all_skipped_memory_informs_no_future_decision(tmp_path, sandbox):
    """The 'future decisions' leg: a planning context built from this memory
    contains no guidance acting on the unexecuted resource."""
    from arion.memory.retrieval import MemoryRetriever, build_planning_context

    engine, storage, memory, cog = _engine(tmp_path / "e.db", sandbox)
    steps = [_skip(_step(0, params={"path": "README.md"})),
             _skip(_step(1, action="list", params={"path": "."}))]
    result = _run(engine, storage, steps, "decision guard goal")
    assert result.status == TaskStatus.COMPLETED  # terminal by design...

    ctx = build_planning_context(MemoryRetriever(memory), "decision guard goal")
    for g in ctx.guidance:
        assert not (g.category == "prefer" and g.resource in ("README.md", ".")), \
            "future planning must never prefer a never-executed resource"
    assert not _achievable_beliefs(cog)
    storage.close()
    memory.close()
    cog.close()


def test_partial_skip_prefer_names_only_the_executed_success(tmp_path, sandbox):
    """A task that really did succeed keeps honest learning: 'prefer' names
    the SUCCEEDED resource only, never the skipped one."""
    engine, storage, memory, cog = _engine(tmp_path / "f.db", sandbox)
    steps = [
        _skip(_step(0, params={"path": "README.md"})),
        _step(1, action="list", params={"path": "docs"}),
    ]
    result = _run(engine, storage, steps, "partial skip goal")
    assert result.status == TaskStatus.COMPLETED

    ep, refl = _episode_for(memory, result.id)
    assert ep.outcome == "completed"
    guidance = [g for g in (DeterministicMemoryGuidance().build([ep], [refl]) or [])
                if g.category == "prefer"]
    assert guidance, "a real success must still teach preference"
    assert all(g.resource != "README.md" for g in guidance), \
        "'prefer' must never name the skipped resource"
    storage.close()
    memory.close()
    cog.close()


# ---------------------------------------------------------------------------
# B/C/D. Denied, verification-failed, verification-refused: all fail closed
#        and all teach AVOIDANCE - never success.
# ---------------------------------------------------------------------------

def test_denied_task_fails_closed_and_learns_avoidance(tmp_path, sandbox):
    engine, storage, memory, cog = _engine(
        tmp_path / "g.db", sandbox, allowed_scopes={"filesystem:read"})
    steps = [_step(0, params={"path": "/etc/passwd"})]  # outside boundary
    result = _run(engine, storage, steps, "denied goal")

    assert result.status == TaskStatus.FAILED
    kinds = [e.kind for e in storage.list_events(result.id)]
    assert "permission.denied" in kinds
    assert "capability.executed" not in kinds  # denied work never runs

    ep, refl = _episode_for(memory, result.id)
    assert ep.outcome == "denied"
    guidance = DeterministicMemoryGuidance().build([ep], [refl] if refl else [])
    assert guidance and all(g.category == "avoid" for g in guidance)
    assert any(g.strategy == "defer" for g in guidance)
    assert _achievable_beliefs(cog) == []
    storage.close()
    memory.close()
    cog.close()


def test_verification_failure_is_never_success(tmp_path, sandbox):
    engine, storage, memory, cog = _engine(tmp_path / "h.db", sandbox)
    steps = [_step(0, verification=VerificationPolicy(
        "schema_keys", {"keys": ["definitely_not_in_result"]}))]
    result = _run(engine, storage, steps, "verify-fail goal")

    assert result.status == TaskStatus.FAILED
    kinds = [e.kind for e in storage.list_events(result.id)]
    assert "verification.failed" in kinds
    assert "task.completed" not in kinds

    ep, refl = _episode_for(memory, result.id)
    assert ep.outcome == "failed"
    guidance = DeterministicMemoryGuidance().build([ep], [refl] if refl else [])
    assert not guidance or all(g.category != "prefer" for g in guidance)
    assert _achievable_beliefs(cog) == []
    storage.close()
    memory.close()
    cog.close()


def test_verification_refused_never_executes_and_never_succeeds(tmp_path, sandbox):
    engine, storage, memory, cog = _engine(
        tmp_path / "i.db", sandbox,
        allowed_scopes={"filesystem:write"}, with_mutation=True)
    steps = [_step(0, capability="custom.mutate", action="mutate",
                   scope="filesystem:write", params={},
                   verification=VerificationPolicy("made_up_policy"))]
    result = _run(engine, storage, steps, "refused goal")

    assert result.status == TaskStatus.FAILED
    kinds = [e.kind for e in storage.list_events(result.id)]
    assert "verification.refused" in kinds
    assert "capability.executed" not in kinds  # refused BEFORE execution

    ep, refl = _episode_for(memory, result.id)
    assert ep.outcome == "failed"
    guidance = DeterministicMemoryGuidance().build([ep], [refl] if refl else [])
    assert not guidance or all(g.category != "prefer" for g in guidance)
    assert _achievable_beliefs(cog) == []
    storage.close()
    memory.close()
    cog.close()