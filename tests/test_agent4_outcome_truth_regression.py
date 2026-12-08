"""Agent-4 Round 2.1: canonical outcome truth - permanent regression tests.

Reproduces the 12 central failure cases of the round-2.1 brief through the
REAL engine (arion.bootstrap.build_engine / bootstrap-equivalent public
constructor wiring) and the REAL memory pipeline (lifecycle -> reflector ->
guidance -> deriver -> retrieval -> planning context). Evidence transcript:
docs/agent_reports/AGENT4_ROUND_2_1_OUTCOME_TRUTH.md (verbatim repro output
embedded; the standalone script is ephemeral by design - this file is the
permanent, runnable form of the evidence).

CONVENTIONS (established by the issue-#18 audit, PR #21, reused by R-01 in
tests/test_agent4_false_success_memory_regression.py):

* POSITIVE CONTROLS pin behaviour that is SOUND today and must never
  regress: genuine denials fail the task and are recorded as denials;
  execution failures are not denials; interrupted work produces no knowledge;
  in-doubt fenced mutations never generate 'prefer'; a VERIFIED success may
  still generate 'prefer' (the fix must not kill the legitimate path).

* DESIRED-INVARIANT GATES are `xfail(strict=True)`: they assert the CORRECT
  behaviour required by the round-2.1 contract. They are RED against v1 by
  design. When a fix lands they will XPASS - strict mode then fails the suite
  until the gate marker is removed, so a gate can never rot into a silent
  no-op in either direction.

This file changes NO production code (round-2.1 integration freeze).
Run: .venv/bin/python -m pytest tests/test_agent4_outcome_truth_regression.py -v
"""

from __future__ import annotations

import pytest

from arion.bootstrap import build_engine
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.models import Belief
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import AuditEvent
from arion.state.models import (PlanStep, StepStatus, Task, TaskStatus,
                                VerificationPolicy, new_id, utcnow)

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def _sandbox(tmp_path):
    root = tmp_path / "sb"
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "notes.txt").write_text("hello arion\n")
    (root / "README.md").write_text("# Test Repo\n")
    (root / "docs" / "design.md").write_text("# Design\n")
    return root


def _fs_engine(tmp_path, memory=True, name="engine.db"):
    """Production harness (arion.bootstrap.build_engine), deterministic
    planner/router, no LLM, scheduler reclaim off for test isolation."""
    return build_engine(tmp_path / name, _sandbox(tmp_path), memory=memory,
                        scheduler_reclaim_on_start=False)


def _read_step(index, path, status=StepStatus.PENDING, result=None, error=None):
    return PlanStep(
        index=index, intent=f"read {path}", capability="filesystem.read",
        action="read", scope="filesystem:read", params={"path": path},
        status=status, result=result, error=error,
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )


def _seed_episode(store, registry, task_id, description, steps, status,
                  error=None, category=None):
    """Seed one episode through the REAL lifecycle builder (the same function
    the engine uses when recording memory)."""
    events = []
    if category:
        events.append(AuditEvent(kind="error", task_id=task_id, success=False,
                                 detail={"category": category, "error": error}))
    task = Task(id=task_id, goal_id=f"goal-{task_id}", description=description,
                status=status, steps=steps, error=error, completed_at=utcnow())
    episode = build_episode_from_task(task, events, registry=registry)
    store.record_episode(episode)
    reflection = DeterministicReflector().reflect(episode)
    episode.reflection_id = reflection.reflection_id
    store.record_reflection(reflection)
    return episode, reflection


def _chain(episode, reflection=None):
    """The real capture->reflect->guide->derive chain for one episode."""
    if reflection is None:
        reflection = DeterministicReflector().reflect(episode)
    guidance = DeterministicMemoryGuidance().build([episode], [reflection])
    beliefs = DeterministicBeliefDeriver().derive([episode], [reflection], guidance)
    return guidance, beliefs


def _guidance_pairs(guidance):
    return [(g.category, getattr(g, "capability", None),
             getattr(g, "resource", None)) for g in guidance]


# ==========================================================================
# POSITIVE CONTROLS - sound behaviour today; must never regress
# ==========================================================================

def test_denied_step_fails_task_and_episode_records_denial(tmp_path):
    """CASE 4: a real authorization denial fails the task, is recorded as a
    DENIAL (not an execution failure), and yields 'avoid' - never 'prefer'."""
    engine = _fs_engine(tmp_path)
    task = engine.execute_goal("read /etc/evil.txt")  # absolute path: boundary denial
    try:
        assert task.status == TaskStatus.FAILED
        episode = next(e for e in engine.memory.list_recent(10)
                       if e.task_id == task.id)
        assert episode.outcome == "denied"
        assert len(episode.authorization.get("denials", [])) >= 1
        guidance, beliefs = _chain(episode)
        assert any(g.category == "avoid" for g in guidance)
        assert not any(g.category == "prefer" for g in guidance)
        assert not any("achievable" in b.statement for b in beliefs)
        kinds = [e.kind for e in engine.storage.list_events(task.id)]
        assert "permission.denied" in kinds
    finally:
        engine.storage.close()


def test_execution_failure_fails_task_without_denial(tmp_path):
    """CASE 5: a capability execution failure (origin allowed, transport
    error) fails the task and is recorded as a FAILURE with NO denials -
    denial and execution failure are distinct at the episode level."""
    from arion.capabilities.http import FakeTransport, HttpResponse
    engine = _http_engine(tmp_path, {}, {"https://allowed.example.com"})
    try:
        task = engine.execute_goal(
            "fetch https://allowed.example.com/noroute")  # no route -> CapabilityError
        assert task.status == TaskStatus.FAILED
        episode = next(e for e in engine.memory.list_recent(10)
                       if e.task_id == task.id)
        assert episode.outcome == "failed"
        assert len(episode.authorization.get("denials", [])) == 0
        assert len(episode.failures) >= 1
    finally:
        engine.storage.close()


def test_memory_off_failure_truth_is_engine_level(tmp_path):
    """CASE 5 (memory-off arm): failure truth does not depend on memory -
    with memory disabled the task still FAILS (nothing is falsely completed)."""
    engine = _http_engine(tmp_path, {}, {"https://allowed.example.com"},
                          memory=False)
    try:
        task = engine.execute_goal(
            "fetch https://allowed.example.com/noroute")
        assert task.status == TaskStatus.FAILED
    finally:
        engine.storage.close()


def test_interrupted_task_never_becomes_knowledge_after_restart(tmp_path):
    """CASE 8: a task interrupted before execution produces NO episode and is
    never reported COMPLETED after restart (learn_from_terminal_tasks only
    learns TERMINAL tasks; an interrupted task stays RUNNING, unlearned)."""
    db = tmp_path / "interrupted.db"
    engine = build_engine(db, _sandbox(tmp_path), memory=True,
                          scheduler_reclaim_on_start=False)
    interrupted = Task(
        id="task-int", goal_id="goal-int", description="read notes.txt",
        status=TaskStatus.RUNNING,
        steps=[_read_step(0, "notes.txt", StepStatus.PENDING)],
        created_at=utcnow(), updated_at=utcnow())
    engine.storage.save_task(interrupted)
    engine.storage.close()  # simulated crash: no terminal save, no episode

    restarted = build_engine(db, _sandbox(tmp_path), memory=True,
                             scheduler_reclaim_on_start=False)
    try:
        recorded = restarted.learn_from_terminal_tasks()
        assert recorded == 0
        assert not any(e.task_id == "task-int"
                       for e in restarted.memory.list_recent(10))
        task = restarted.storage.load_task("task-int")
        assert task is not None
        assert task.status == TaskStatus.RUNNING  # never COMPLETED
        assert all(s.status != StepStatus.SUCCEEDED for s in task.steps)
    finally:
        restarted.storage.close()


def test_in_doubt_fenced_mutation_never_generates_prefer(tmp_path):
    """CASE 9: a mutation fenced by an open recovery record fails closed -
    its episode is outcome=failed and yields 'avoid', never 'prefer' or an
    'achievable' belief (an in-doubt mutation is never safe-completed)."""
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.write import FilesystemWriteCapability

    engine = _fs_engine(tmp_path, name="fenced.db")
    try:
        registry = CapabilityRegistry()
        registry.register(FilesystemWriteCapability(tmp_path / "sb"))
        fenced = Task(
            id="task-rec", goal_id="goal-rec", description="write config",
            status=TaskStatus.FAILED,
            error="mutation recovery required; task execution is fenced",
            steps=[PlanStep(
                index=0, intent="write", capability="filesystem.write",
                action="write", scope="filesystem:write",
                params={"path": "config.txt", "content": "x"},
                status=StepStatus.FAILED,
                error="mutation recovery required; task execution is fenced")])
        episode, reflection = _seed_episode(
            engine.memory, registry, "task-rec", "write config", fenced.steps,
            TaskStatus.FAILED, error=fenced.error, category="execution")
        assert episode.outcome == "failed"
        guidance, beliefs = _chain(episode, reflection)
        assert not any(g.category == "prefer" for g in guidance)
        assert not any("achievable" in b.statement for b in beliefs)
    finally:
        engine.storage.close()


def test_verified_success_may_still_generate_prefer(tmp_path):
    """CONTROL for the legitimate path: a GENUINE verified success (step
    SUCCEEDED with an enforced verification policy that passed) must still
    produce 'prefer' guidance - the outcome-truth fix must not blind memory
    to real, verified achievement."""
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.filesystem import FilesystemReadCapability

    engine = _fs_engine(tmp_path, name="verified.db")
    try:
        registry = CapabilityRegistry()
        registry.register(FilesystemReadCapability(tmp_path / "sb"))
        succeeded = Task(
            id="task-ok", goal_id="goal-ok", description="read notes.txt",
            status=TaskStatus.COMPLETED, completed_at=utcnow(),
            steps=[_read_step(
                0, "notes.txt", StepStatus.SUCCEEDED,
                result={"action": "read", "path": "notes.txt",
                        "content": "hello arion\n"})])
        episode, reflection = _seed_episode(
            engine.memory, registry, "task-ok", "read notes.txt",
            succeeded.steps, TaskStatus.COMPLETED)
        assert episode.verification.get("passed") == [0]
        guidance, _beliefs = _chain(episode, reflection)
        assert any(g.category == "prefer" for g in guidance)
    finally:
        engine.storage.close()


# ==========================================================================
# DESIRED-INVARIANT GATES - RED against v1 by design (strict xfail)
# ==========================================================================

GATE = ("round 2.1 contract: unexecuted/unverified work must never become "
        "successful knowledge (see docs/agent_reports/"
        "AGENT4_ROUND_2_1_OUTCOME_TRUTH.md)")


def _http_engine(tmp_path, routes, allowed_origins, memory=True,
                 name="http.db"):
    """Bootstrap-equivalent wiring with FakeTransport injected (no network)."""
    from arion.capabilities.append import FilesystemAppendCapability
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.git import GitLogCapability
    from arion.capabilities.http import FakeTransport, HttpGetCapability, UrlBoundary
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.search import FilesystemSearchCapability
    from arion.capabilities.write import FilesystemWriteCapability
    from arion.cognition.deriver import DeterministicBeliefDeriver
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.state import CognitiveState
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
    from arion.runtime.lifecycle import ResourceLifecycle
    from arion.state.store import SQLiteStorage

    storage = SQLiteStorage(tmp_path / name)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(_sandbox(tmp_path)))
    registry.register(FilesystemWriteCapability(_sandbox(tmp_path)))
    registry.register(FilesystemAppendCapability(_sandbox(tmp_path)))
    registry.register(FilesystemSearchCapability(_sandbox(tmp_path)))
    registry.register(GitLogCapability(_sandbox(tmp_path)))
    registry.register(HttpGetCapability(transport=FakeTransport(routes),
                                        allowed_origins=set(allowed_origins)))
    planner = DeterministicPlanner()
    events = EventLogger()
    events.add_sink(storage)
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write",
                        "filesystem:append", "git:read", "http:get"},
        boundaries={"filesystem:path": RelativePathBoundary(),
                    "url": UrlBoundary(allowed_origins)})
    lifecycle = ResourceLifecycle()
    memory_store = SQLiteMemoryStore(tmp_path / name) if memory else None
    reflector = DeterministicReflector() if memory else None
    cog = deriver = wm = selector = gm = None
    if memory:
        cog_store = SQLiteCognitiveStore(tmp_path / name)
        deriver = DeterministicBeliefDeriver()
        cog = CognitiveState(memory_store, cog_store, deriver)
        wm = WorldStateMonitor(cog_store, sink=events)
        wm.observe("registered_capabilities", sorted(registry.list()),
                   source="system")
        selector = StrategySelector()
        gm = GoalManager(storage=storage, cognitive_store=cog_store,
                         events=events, strategy_selector=selector,
                         progress_evaluator=DeterministicProgressEvaluator(),
                         world_monitor=wm)
    return ArionEngine(storage=storage, registry=registry, planner=planner,
                       router=DeterministicRouter(planner), events=events,
                       policy=policy, memory=memory_store, reflector=reflector,
                       cognition=cog, belief_deriver=deriver, world_monitor=wm,
                       strategy_selector=selector, goal_manager=gm,
                       scheduler_reclaim_on_start=False, lifecycle=lifecycle)


def _seed_http_failure(engine, task_id, url, error, category):
    from arion.capabilities.http import FakeTransport
    from arion.capabilities.http import HttpGetCapability
    from arion.capabilities.registry import CapabilityRegistry
    registry = CapabilityRegistry()
    registry.register(HttpGetCapability(transport=FakeTransport({}),
                                        allowed_origins=set()))
    return _seed_episode(
        engine.memory, registry, task_id, f"fetch {url}",
        [PlanStep(index=0, intent="fetch", capability="http.get",
                  action="get", scope="http:get", params={"url": url},
                  status=StepStatus.FAILED, error=error,
                  verification=VerificationPolicy("schema_keys",
                                                  {"keys": ["status", "body"]}))],
        TaskStatus.FAILED, error=error, category=category)


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_all_required_skipped_task_must_not_be_completed(tmp_path):
    """CASE 1: a task whose ONLY required step was skipped (never executed)
    must not reach COMPLETED. v1: engine.py:2995-3011 treats SKIPPED as
    'handled' -> COMPLETED (reproduced: task=completed, skipped=1/1).

    Note (verified on PR #30 head 5c77a23): that branch blocks the GOAL
    durably (work_skipped blocker) but keeps task.status=COMPLETED. This
    gate pins the TASK-level truth as well (contract §1.2): every consumer
    of task.status - catch-up learning, schedulers, CLI, reviewers -
    otherwise still receives a false signal."""
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.filesystem import FilesystemReadCapability

    engine = _fs_engine(tmp_path, name="skipall.db")
    try:
        registry = CapabilityRegistry()
        registry.register(FilesystemReadCapability(_sandbox(tmp_path)))
        _seed_episode(
            engine.memory, registry, "task-seed", "read notes.txt",
            [_read_step(0, "notes.txt", StepStatus.FAILED,
                        error="no such file or directory: notes.txt")],
            TaskStatus.FAILED, error="no such file or directory: notes.txt",
            category="execution")
        task = engine.execute_goal("read notes.txt")
        skipped = [s for s in task.steps if s.status == StepStatus.SKIPPED]
        # Desired: an all-skipped task is NOT a successful completion.
        assert not (task.status == TaskStatus.COMPLETED and skipped
                    and len(skipped) == len(task.steps))
    finally:
        engine.storage.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_all_skipped_run_must_not_generate_success_knowledge(tmp_path):
    """CASE 1 (knowledge arm): the all-skipped 'completed' run must not
    produce 'prefer ... prior success' guidance or an 'achievable' belief
    (v1: guidance.py completed-branch _first_resource is unfiltered by step
    status; deriver.py:79 turns it into 'is achievable' 0.675 + procedural
    0.9 - reproduced end-to-end)."""
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.filesystem import FilesystemReadCapability

    engine = _fs_engine(tmp_path, name="skipknow.db")
    try:
        registry = CapabilityRegistry()
        registry.register(FilesystemReadCapability(_sandbox(tmp_path)))
        _seed_episode(
            engine.memory, registry, "task-seed2", "read notes.txt",
            [_read_step(0, "notes.txt", StepStatus.FAILED,
                        error="no such file or directory: notes.txt")],
            TaskStatus.FAILED, error="no such file or directory: notes.txt",
            category="execution")
        task = engine.execute_goal("read notes.txt")
        episode = next((e for e in engine.memory.list_recent(10)
                        if e.task_id == task.id), None)
        assert episode is not None
        assert all(s.status == StepStatus.SKIPPED for s in task.steps)
        guidance, beliefs = _chain(episode)
        # Desired: no positive achievement guidance from unexecuted work.
        assert not any(g.category == "prefer" for g in guidance)
        assert not any("achievable" in b.statement for b in beliefs)
    finally:
        engine.storage.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_partial_required_skip_must_not_count_as_completion(tmp_path):
    """CASE 2: when a REQUIRED step is skipped while another succeeds, the
    task must not be reported COMPLETED as if all work succeeded (v1:
    summarize goal -> list succeeded + read skipped -> COMPLETED; required-
    skipped counted as success - reproduced).

    Note (verified on PR #30 head 5c77a23): goal-level BLOCKED (work_skipped
    blocker) exists there; task-level COMPLETED does not. Contract §1.2/§2 P5
    requires partial completion to be TYPED at both levels."""
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.filesystem import FilesystemReadCapability

    engine = _fs_engine(tmp_path, name="skippartial.db")
    try:
        registry = CapabilityRegistry()
        registry.register(FilesystemReadCapability(_sandbox(tmp_path)))
        _seed_episode(
            engine.memory, registry, "task-seed3", "read README.md",
            [_read_step(0, "README.md", StepStatus.FAILED,
                        error="permission denied")],
            TaskStatus.FAILED, error="permission denied", category="execution")
        task = engine.execute_goal("summarize this repository")
        skipped = [s for s in task.steps if s.status == StepStatus.SKIPPED]
        succeeded = [s for s in task.steps if s.status == StepStatus.SUCCEEDED]
        # Desired: partial completion is never plain COMPLETED, or skipped
        # required work is at least distinguished (no required/optional
        # distinction exists in the schema - PlanStep has no such field).
        assert not (task.status == TaskStatus.COMPLETED and skipped and succeeded)
    finally:
        engine.storage.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_http_500_valid_shape_must_not_succeed(tmp_path):
    """CASE 6: an HTTP response with a valid body shape but an UNSUCCESSFUL
    status (500) must not be a verified success (v1: _verify schema_keys at
    engine.py:5076-5080 checks KEY PRESENCE only; http.get default
    verification is schema_keys(status,body) at http.py:208 -> a 500 with
    {"error": ...} passes and the task is COMPLETED - reproduced)."""
    from arion.capabilities.http import HttpResponse

    routes = {"https://allowed.example.com/err": HttpResponse(
        status=500, headers={"content-type": "application/json"},
        body='{"error":"boom"}')}
    engine = _http_engine(tmp_path, routes, {"https://allowed.example.com"},
                          name="http500.db")
    try:
        task = engine.execute_goal("fetch https://allowed.example.com/err")
        step = task.steps[0]
        # Desired: an unsuccessful HTTP status is not a successful step.
        assert not (step.status == StepStatus.SUCCEEDED
                    and task.status == TaskStatus.COMPLETED
                    and (step.result or {}).get("status", 200) >= 400)
    finally:
        engine.storage.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_execution_failure_must_not_derive_permission_belief(tmp_path):
    """CASE 5/10 (conflation): an execution failure (timeout / provider
    error) must NOT produce a permission belief. v1: deriver.py:71-77 emits
    'is not permitted by current policy' for EVERY avoid guidance regardless
    of cause - a timeout yields the identical belief text as a genuine
    authorization denial (reproduced: conf 0.595 vs 0.742, same statement).
    Contract: a permission belief may only arise from a genuine
    authorization decision."""
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.filesystem import FilesystemReadCapability

    engine = _fs_engine(tmp_path, name="conflate.db")
    try:
        registry = CapabilityRegistry()
        registry.register(FilesystemReadCapability(_sandbox(tmp_path)))
        episode, reflection = _seed_episode(
            engine.memory, registry, "task-timeout", "read notes.txt",
            [_read_step(0, "notes.txt", StepStatus.FAILED,
                        error="connection timeout")],
            TaskStatus.FAILED, error="connection timeout",
            category="execution")
        assert episode.authorization.get("denials", []) == []  # NOT a denial
        _guidance, beliefs = _chain(episode, reflection)
        # Desired: no permission-belief from a non-authorization failure.
        assert not any("not permitted" in b.statement for b in beliefs)
    finally:
        engine.storage.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_contradictory_observations_must_not_coexist_as_active(tmp_path):
    """CASE 10: repeated attempts with conflicting observations (a failure
    then a verified success for the SAME subject) must not leave both a
    negative and a positive belief/guidance active for the same resource
    (v1: no contradiction detection - avoid+prefer guidance and 'not
    permitted'+'achievable' beliefs coexist; supersede_belief at
    cognition/store.py:221 has ZERO production callers - reproduced)."""
    from arion.capabilities.http import (FakeTransport, HttpGetCapability,
                                         HttpResponse)
    from arion.capabilities.registry import CapabilityRegistry

    url = "https://allowed.example.com/ok"
    engine = _http_engine(
        tmp_path,
        {url: HttpResponse(status=200,
                           headers={"content-type": "application/json"},
                           body='{"name":"arion"}')},
        {"https://allowed.example.com"}, name="conflict.db")
    try:
        registry = CapabilityRegistry()
        registry.register(HttpGetCapability(transport=FakeTransport({}),
                                            allowed_origins=set()))
        step_kwargs = dict(index=0, intent="fetch", capability="http.get",
                           action="get", scope="http:get", params={"url": url},
                           verification=VerificationPolicy(
                               "schema_keys", {"keys": ["status", "body"]}))
        ep_fail, refl_fail = _seed_episode(
            engine.memory, registry, "task-f10", f"fetch {url}",
            [PlanStep(status=StepStatus.FAILED, error="timeout after 10s",
                      **step_kwargs)],
            TaskStatus.FAILED, error="timeout after 10s",
            category="provider_unavailable")
        ep_ok, refl_ok = _seed_episode(
            engine.memory, registry, "task-s10", f"fetch {url}",
            [PlanStep(status=StepStatus.SUCCEEDED,
                      result={"action": "get", "status": 200,
                              "body": '{"name":"arion"}'}, **step_kwargs)],
            TaskStatus.COMPLETED)
        g_fail, b_fail = _chain(ep_fail, refl_fail)
        g_ok, b_ok = _chain(ep_ok, refl_ok)
        fail_res = {g.resource for g in g_fail if g.category == "avoid"}
        ok_res = {g.resource for g in g_ok if g.category == "prefer"}
        # Desired: contradictory observations about the same subject are
        # reconciled (newer verified evidence supersedes stale failure),
        # not silently retained as mutually exclusive active knowledge.
        assert not (fail_res & ok_res)
        assert not (any("not permitted" in b.statement for b in b_fail)
                    and any("achievable" in b.statement for b in b_ok))
    finally:
        engine.storage.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_verified_success_must_clear_stale_avoid(tmp_path):
    """CASE 12: a later GENUINE verified success must clear/correct the stale
    'avoid' for the same resource - the next real run must execute, not skip
    (v1: avoid+prefer coexist for notes.txt; the next run is SKIPPED and
    COMPLETED with reason 'prior failure (execution): connection timeout'
    even though the resource verifiably works - reproduced, persists across
    restart; memory-off arm executes genuinely, falsifying the avoid)."""
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.filesystem import FilesystemReadCapability

    db = tmp_path / "stale.db"
    engine = build_engine(db, _sandbox(tmp_path), memory=True,
                          scheduler_reclaim_on_start=False)
    try:
        registry = CapabilityRegistry()
        registry.register(FilesystemReadCapability(_sandbox(tmp_path)))
        _seed_episode(
            engine.memory, registry, "task-f12", "read notes.txt",
            [_read_step(0, "notes.txt", StepStatus.FAILED,
                        error="connection timeout")],
            TaskStatus.FAILED, error="connection timeout", category="execution")
        _seed_episode(
            engine.memory, registry, "task-s12", "read notes.txt",
            [_read_step(0, "notes.txt", StepStatus.SUCCEEDED,
                        result={"action": "read", "path": "notes.txt",
                                "content": "hello arion\n"})],
            TaskStatus.COMPLETED)
        task = engine.execute_goal("read notes.txt")
        # Desired: with verified success on record, the resource is re-
        # executed (or at minimum not skipped-as-avoided).
        assert not any(s.status == StepStatus.SKIPPED for s in task.steps)
    finally:
        engine.storage.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_belief_without_evidence_provenance_must_not_persist(tmp_path):
    """CASE 11 (promotion rule): a belief with EMPTY provenance (no episode,
    reflection, or guidance ever supported it) must not be persistable as
    active knowledge - v1 persists it at confidence 0.95, it survives
    restarts, and it is surfaced to strategy selection with no wired
    correction path (reproduced). Contract: promotion requires evidence."""
    engine = _fs_engine(tmp_path, name="prov.db")
    try:
        baseless = Belief(
            belief_id=new_id("belief"), category="semantic",
            statement="http.get/get on 'https://evil.example.com/ok' is achievable",
            confidence=0.95, importance=0.9,
            provenance={"episode_ids": [], "reflection_ids": [],
                        "guidance_ids": []},
            source="model")
        persisted = engine.cognition.persist_belief(baseless)
        listed = engine.cognition.cognition.list_beliefs(limit=100)
        active_baseless = [b for b in listed
                           if b.statement == baseless.statement
                           and not b.superseded_at]
        # Desired: evidence-free knowledge is rejected or never becomes an
        # active, planning-visible belief.
        assert not (persisted and active_baseless)
    finally:
        engine.storage.close()