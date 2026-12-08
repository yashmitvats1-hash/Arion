"""ROUND 2.1 — canonical outcome truth: isolated reproduction suite.

Directive: "ARION — ROUND 2.1: CANONICAL OUTCOME TRUTH AND INTEGRATION
FREEZE" (2026-12-04), section 5. This file reproduces the 12 mandated
cases through the REAL engine and memory pipeline. It is an ISOLATED
regression suite: it modifies no production code (freeze rule), and
every confirmed defect against the Round 2.1 contract is pinned as a
STRICT xfail marker — the suite stays green, and when a fix lands the
marker XPASSes and fails loudly, forcing reconciliation (the fix PR must
update both the marker and any stale-contract test named in the reason).

Case map (directive section 5):
  1. all required steps skipped          -> case01 tests (D-1 xfail + honest-knowledge pass)
  2. some required steps skipped         -> documented gap (no required/optional concept
                                            exists in PlanStep); see the round-2.1 report
  3. optional step skipped, rest succeed -> case03 (passes; desired behavior already holds)
  4. authorization denied                -> case04 (passes, memory on + off)
  5. capability execution fails          -> case05 (passes, memory on + off)
  6. HTTP valid shape, unsuccessful stat -> case06 (D-2 xfail)
  7. verification unverifiable           -> case07 (passes: fail-closed on reachable paths)
  8. interrupted before execution        -> case08 (passes, restart, memory on + off)
  9. mutation in-doubt after crash       -> owned by the #25/#27 stack (F10 journal +
                                            fencing); see report dependency map
 10. conflicting observations            -> Agent 17 assignment; see report
 11. false guidance already in memory    -> case11 (passes: derivation layer rejects
                                            legacy zero-success 'completed' episodes)
 12. later genuine success validates     -> case12 (passes, subsequent planning)

Deterministic, offline, no LLM, no network (ADR-008).
"""

from __future__ import annotations

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.models import Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    new_id,
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
HTTP_ORIGIN = "https://allowed.example"


def _engine(db_path, sandbox, *, memory=True, http_routes=None):
    """Real engine + real learning pipeline; memory optional per directive."""
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    allowed = {"filesystem:read"}
    boundaries = {FS: RelativePathBoundary()}
    if http_routes is not None:
        registry.register(HttpGetCapability(
            transport=FakeTransport(http_routes),
            allowed_origins={HTTP_ORIGIN},
        ))
        allowed.add("http:get")
        boundaries["url"] = UrlBoundary({HTTP_ORIGIN})
    memory_store = SQLiteMemoryStore(db_path) if memory else None
    cog_store = SQLiteCognitiveStore(db_path)
    deriver = DeterministicBeliefDeriver()
    cognition = (
        CognitiveState(memory_store, cog_store, deriver)
        if memory_store is not None else None
    )
    engine = ArionEngine(
        storage=storage, registry=registry, planner=DeterministicPlanner(),
        router=DeterministicRouter(DeterministicPlanner()),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes=allowed, boundaries=boundaries),
        memory=memory_store,
        reflector=DeterministicReflector() if memory_store is not None else None,
        cognition=cognition, belief_deriver=deriver if memory_store is not None else None,
    )
    return engine, storage, memory_store, cog_store


def _step(index, capability="filesystem.read", action="read", params=None,
          scope="filesystem:read", verification=None, depends_on=None):
    return PlanStep(
        index=index, intent=f"s{index}", capability=capability, action=action,
        scope=scope, params=params or {"path": "README.md"},
        verification=verification or VerificationPolicy("non_empty"),
        depends_on=list(depends_on or []),
    )


def _skip(step, reason="no safe alternative per memory guidance"):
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


def _prefers(guidance):
    return [g for g in (guidance or []) if g.category == "prefer"]


# ---------------------------------------------------------------------------
# Case 1 — ALL required steps skipped.
# ---------------------------------------------------------------------------

def test_case01_all_skipped_knowledge_leg_is_honest(tmp_path, sandbox):
    """The Round-1 guards hold: zero-execution completion teaches nothing
    positive. (Knowledge leg of the directive's case 1 — PASSES today.)"""
    engine, storage, memory, cog = _engine(tmp_path / "c1.db", sandbox)
    steps = [_skip(_step(0, params={"path": "README.md"})),
             _skip(_step(1, action="list", params={"path": "."}))]
    result = _run(engine, storage, steps, "case1 all skipped")

    kinds = [e.kind for e in storage.list_events(result.id)]
    assert "capability.executed" not in kinds       # nothing ran
    ep, refl = _episode_for(memory, result.id)
    guidance = DeterministicMemoryGuidance().build([ep], [refl] if refl else [])
    assert not _prefers(guidance), "zero-execution work must never mint 'prefer'"
    assert _achievable_beliefs(cog) == []
    assert "no executed, verified work" in refl.lesson
    storage.close()
    memory.close()
    cog.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "ROUND 2.1 defect D-1: a task whose every step was skipped still "
        "reports TaskStatus.COMPLETED (orchestration/engine.py:3002-3003). "
        "Directive section 2: 'a required step that is skipped must not "
        "count as successful completion'; section 3 requires evidence the "
        "requested outcome actually occurred. Engine fix is NOT assigned to "
        "this agent (freeze: no orchestration redesign). The fix PR must "
        "reconcile this marker with "
        "tests/test_step_skipped.py::test_all_steps_skipped_completes_with_audit "
        "(old terminal-state contract, preserved per freeze)."
    ),
)
def test_case01_all_skipped_must_not_report_completion(tmp_path, sandbox):
    """Desired contract: zero executed steps => the task must NOT claim
    COMPLETED (whatever the replacement terminal state becomes)."""
    engine, storage, memory, cog = _engine(tmp_path / "c1b.db", sandbox)
    steps = [_skip(_step(0, params={"path": "README.md"}))]
    result = _run(engine, storage, steps, "case1 completion contract")
    assert result.status != TaskStatus.COMPLETED, \
        "unexecuted work must not report successful completion"
    storage.close()
    if memory is not None:
        memory.close()
    cog.close()


# ---------------------------------------------------------------------------
# Case 3 — a skipped step alongside genuinely successful required work.
# ---------------------------------------------------------------------------

def test_case03_skip_beside_real_success_stays_honest(tmp_path, sandbox):
    """Desired case-3 behavior already holds: the task completes, 'prefer'
    names ONLY the executed resource, and the reflection states the skips.
    (The contract gap is that 'required' vs 'optional' is not expressible
    in PlanStep at all — documented in the round-2.1 report, not testable.)"""
    engine, storage, memory, cog = _engine(tmp_path / "c3.db", sandbox)
    steps = [
        _skip(_step(0, params={"path": "README.md"})),
        _step(1, action="list", params={"path": "docs"}),
    ]
    result = _run(engine, storage, steps, "case3 partial")
    assert result.status == TaskStatus.COMPLETED
    ep, refl = _episode_for(memory, result.id)
    prefers = _prefers(DeterministicMemoryGuidance().build([ep], [refl]))
    assert prefers and all(g.resource != "README.md" for g in prefers)
    assert "skipped" in refl.why
    storage.close()
    memory.close()
    cog.close()


# ---------------------------------------------------------------------------
# Case 4 — authorization denied (memory on AND off).
# ---------------------------------------------------------------------------

def _denied_steps():
    return [_step(0, params={"path": "/etc/passwd"})]  # outside boundary


def test_case04_denied_fails_closed_memory_on(tmp_path, sandbox):
    engine, storage, memory, cog = _engine(tmp_path / "c4.db", sandbox)
    result = _run(engine, storage, _denied_steps(), "case4 denied")
    assert result.status == TaskStatus.FAILED
    kinds = [e.kind for e in storage.list_events(result.id)]
    assert "permission.denied" in kinds
    assert "capability.executed" not in kinds
    ep, refl = _episode_for(memory, result.id)
    assert ep.outcome == "denied"  # denial is NOT an ordinary execution error
    guidance = DeterministicMemoryGuidance().build([ep], [refl])
    assert guidance and all(g.category == "avoid" for g in guidance)
    assert not _prefers(guidance)
    assert _achievable_beliefs(cog) == []
    storage.close()
    memory.close()
    cog.close()


def test_case04_denied_fails_closed_memory_off(tmp_path, sandbox):
    engine, storage, memory, cog = _engine(tmp_path / "c4off.db", sandbox,
                                          memory=False)
    result = _run(engine, storage, _denied_steps(), "case4 denied no memory")
    assert result.status == TaskStatus.FAILED
    kinds = [e.kind for e in storage.list_events(result.id)]
    assert "permission.denied" in kinds
    assert "capability.executed" not in kinds
    assert memory is None  # no learning surface exists at all
    storage.close()
    cog.close()


# ---------------------------------------------------------------------------
# Case 5 — capability execution fails (memory on AND off).
# ---------------------------------------------------------------------------

def _missing_file_steps():
    return [_step(0, params={"path": "does_not_exist.txt"})]


def test_case05_execution_failure_is_not_success_memory_on(tmp_path, sandbox):
    engine, storage, memory, cog = _engine(tmp_path / "c5.db", sandbox)
    result = _run(engine, storage, _missing_file_steps(), "case5 exec failure")
    assert result.status == TaskStatus.FAILED
    ep, refl = _episode_for(memory, result.id)
    assert ep.outcome == "failed"
    # an ordinary execution error must NOT be recorded as a denial
    assert not ep.authorization.get("denials")
    guidance = DeterministicMemoryGuidance().build([ep], [refl])
    assert not _prefers(guidance)
    assert _achievable_beliefs(cog) == []
    storage.close()
    memory.close()
    cog.close()


def test_case05_execution_failure_memory_off(tmp_path, sandbox):
    engine, storage, memory, cog = _engine(tmp_path / "c5off.db", sandbox,
                                          memory=False)
    result = _run(engine, storage, _missing_file_steps(), "case5 no memory")
    assert result.status == TaskStatus.FAILED
    assert result.steps[0].status == StepStatus.FAILED
    storage.close()
    cog.close()


# ---------------------------------------------------------------------------
# Case 6 — HTTP response with a valid shape but an unsuccessful status.
# ---------------------------------------------------------------------------

@pytest.mark.xfail(
    strict=True,
    reason=(
        "ROUND 2.1 defect D-2: capabilities/http.py execute() returns ANY "
        "status as a normal observation (http.py:251-261) and the registry "
        "default verification is schema_keys ['status','body'] (http.py:208), "
        "so a 404/500 WITH a body passes verification -> SUCCEEDED -> "
        "COMPLETED -> 'prefer' guidance for the URL. Directive section 2: "
        "'an unverifiable result must not become verified success'; the "
        "status key's PRESENCE is shape, not success. Capability-layer fix "
        "is NOT assigned to this agent (freeze). No overlap with the #25/#27 "
        "stack (their manifests do not touch http.py)."
    ),
)
def test_case06_http_unsuccessful_status_must_not_be_success(tmp_path, sandbox):
    """Desired contract: a valid-shaped but unsuccessful HTTP response must
    not become verified success, completion, or positive knowledge."""
    routes = {
        f"{HTTP_ORIGIN}/missing.json": HttpResponse(
            status=404, headers={"content-type": "application/json"},
            body='{"error": "not found"}'),
    }
    engine, storage, memory, cog = _engine(tmp_path / "c6.db", sandbox,
                                           http_routes=routes)
    steps = [_step(
        0, capability="http.get", action="get", scope="http:get",
        params={"url": f"{HTTP_ORIGIN}/missing.json"},
        verification=VerificationPolicy("schema_keys",
                                        {"keys": ["status", "body"]}),
    )]
    result = _run(engine, storage, steps, "case6 http 404")
    ep, refl = _episode_for(memory, result.id)
    prefers = _prefers(DeterministicMemoryGuidance().build([ep], [refl])) \
        if ep else []
    assert not (result.status == TaskStatus.COMPLETED and prefers), \
        "an unsuccessful HTTP status must not become validated success"
    storage.close()
    memory.close()
    cog.close()


# ---------------------------------------------------------------------------
# Case 7 — verification is unverifiable (reachable read path).
# ---------------------------------------------------------------------------

def test_case07_unverifiable_read_fails_closed(tmp_path, sandbox):
    """A read step whose policy cannot establish the outcome fails closed:
    an unverifiable result never becomes verified success."""
    engine, storage, memory, cog = _engine(tmp_path / "c7.db", sandbox)
    steps = [_step(0, verification=VerificationPolicy("made_up_policy"))]
    result = _run(engine, storage, steps, "case7 unverifiable")
    assert result.status == TaskStatus.FAILED
    kinds = [e.kind for e in storage.list_events(result.id)]
    assert "verification.failed" in kinds
    assert "task.completed" not in kinds
    ep, refl = _episode_for(memory, result.id)
    assert ep.outcome == "failed"
    assert not _prefers(DeterministicMemoryGuidance().build([ep], [refl]))
    assert _achievable_beliefs(cog) == []
    storage.close()
    memory.close()
    cog.close()


# ---------------------------------------------------------------------------
# Case 8 — interrupted before execution (restart; memory on AND off).
# ---------------------------------------------------------------------------

def _restart_run(db_path, sandbox, *, memory):
    """Engine A plans and persists, 'crashes' before dispatch; engine B
    (fresh process stand-in) resumes and runs the task to completion."""
    engine_a, storage_a, memory_a, cog_a = _engine(db_path, sandbox,
                                                   memory=memory)
    goal = engine_a.submit_goal("case8 restart")
    task = engine_a.create_task(goal)
    task.steps = [_step(0, params={"path": "README.md"})]
    storage_a.save_task(task)
    task_id, goal_id = task.id, goal.id
    engine_a.storage.close()  # crash before any execution

    engine_b, storage_b, memory_b, cog_b = _engine(db_path, sandbox,
                                                   memory=memory)
    result = engine_b.run_task(task_id)
    return result, storage_b, memory_b, cog_b, goal_id


def test_case08_restart_before_execution_completes_honestly(tmp_path, sandbox):
    result, storage, memory, cog, _goal = _restart_run(
        tmp_path / "c8.db", sandbox, memory=True)
    assert result.status == TaskStatus.COMPLETED
    assert result.steps[0].status == StepStatus.SUCCEEDED
    kinds = [e.kind for e in storage.list_events(result.id)]
    assert kinds.count("capability.executed") == 1   # executed exactly once
    assert kinds.count("task.completed") == 1
    ep, refl = _episode_for(memory, result.id)
    assert ep.outcome == "completed"
    assert len(_achievable_beliefs(cog)) >= 1        # genuine success learned
    storage.close()
    memory.close()
    cog.close()


def test_case08_restart_before_execution_memory_off(tmp_path, sandbox):
    result, storage, memory, cog, _goal = _restart_run(
        tmp_path / "c8off.db", sandbox, memory=False)
    assert result.status == TaskStatus.COMPLETED
    assert memory is None
    kinds = [e.kind for e in storage.list_events(result.id)]
    assert kinds.count("task.completed") == 1
    storage.close()
    cog.close()


# ---------------------------------------------------------------------------
# Case 11 — false guidance already exists in memory (legacy rows).
# ---------------------------------------------------------------------------

def test_case11_legacy_zero_success_episode_cannot_mint_prefer(tmp_path, sandbox):
    """Correction path at the derivation layer: even if a pre-fix 'completed'
    episode with zero executed steps already sits in durable memory, the
    promotion rule rejects it — no 'prefer', no planning influence."""
    db = tmp_path / "c11.db"
    engine, storage, memory, cog = _engine(db, sandbox)
    legacy = Episode(
        episode_id=new_id("ep"),
        goal="legacy false success",
        outcome="completed",
        task_id="task_legacy",
        plan_summary=[
            {"index": 0, "intent": "s0", "capability": "filesystem.read",
             "action": "read", "status": "skipped", "params_keys": ["path"]},
        ],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": "skipped", "attempts": 0}],
        resources=[{"step": 0, "capability": "filesystem.read",
                    "action": "read", "resource_kind": FS,
                    "resource": "README.md", "resource_redacted": False,
                    "status": "skipped"}],
        tags=["filesystem.read", "outcome:completed"],
    )
    stored = memory.record_episode(legacy)
    assert stored is not None

    guidance = DeterministicMemoryGuidance().build([stored], [])
    assert guidance is None or not _prefers(guidance), \
        "legacy zero-success episode must not mint 'prefer' after the guard"

    ctx = build_planning_context(MemoryRetriever(memory),
                                 "legacy false success")
    for g in ctx.guidance:
        assert not (g.category == "prefer"
                    and g.resource in ("README.md", None)), \
            "future planning must never act on legacy false success"
    storage.close()
    memory.close()
    cog.close()


# ---------------------------------------------------------------------------
# Case 12 — a later genuine success validates a previously failed objective.
# ---------------------------------------------------------------------------

def test_case12_later_true_success_validates_objective(tmp_path, sandbox):
    """Honest negative knowledge survives (avoid README.md), and the later
    REAL success promotes positive knowledge for notes.txt — including into
    a subsequent planning context."""
    engine, storage, memory, cog = _engine(tmp_path / "c12.db", sandbox)

    # Cycle 1: genuine failure on README.md (unverifiable result).
    t1 = _run(engine, storage,
              [_step(0, params={"path": "README.md"},
                     verification=VerificationPolicy("made_up_policy"))],
              "case12 objective")
    assert t1.status == TaskStatus.FAILED

    # Cycle 2: genuine success on notes.txt.
    t2 = _run(engine, storage,
              [_step(0, params={"path": "notes.txt"})],
              "case12 objective")
    assert t2.status == TaskStatus.COMPLETED

    ep2, refl2 = _episode_for(memory, t2.id)
    prefers = _prefers(DeterministicMemoryGuidance().build([ep2], [refl2]))
    assert prefers and prefers[0].resource == "notes.txt"

    # Durable beliefs: the achieved objective is believed; the failed one is not.
    achievable = [b.statement for b in _achievable_beliefs(cog)]
    assert any("notes.txt" in s for s in achievable)
    assert not any("README.md" in s and "not " not in s for s in achievable)

    # Subsequent planning consults the corrected knowledge.
    ctx = build_planning_context(MemoryRetriever(memory), "case12 objective")
    cats = {g.category for g in ctx.guidance}
    assert "prefer" in cats and "avoid" in cats
    prefer_resources = {g.resource for g in ctx.guidance
                        if g.category == "prefer"}
    assert "notes.txt" in prefer_resources
    storage.close()
    memory.close()
    cog.close()