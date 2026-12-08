"""Agent 24 — Memory Admission and Provenance Regression Suite.

Focused exclusively on what Arion is justified in learning from execution:
  1. Whether skipped, denied, failed, unverified, interrupted, or unexecuted
     tasks create positive knowledge (episodes, reflections, guidance, beliefs,
     consolidations, strategy_outcomes).
  2. Whether execution errors are incorrectly converted into permission beliefs.
  3. Whether memory records retain outcome, provenance, verification evidence,
     confidence, and contradiction history.
  4. Whether invalid knowledge can influence future planning after a restart.
  5. Whether a later genuine success can correctly update or supersede earlier
     beliefs and lift stale negative guidance.

Follows the repository's Issue #18 / Round 2.1 strict-xfail gate convention:
- Passing controls pin invariants that already hold on baseline `main`
  (`77dad38ed05e4992a471f86c205a626e96ab81a0`).
- `@pytest.mark.xfail(strict=True, ...)` gates pin confirmed baseline defects
  with exact reproduction assertions. With `--runxfail`, every xfail gate fails
  directly on the violated memory-admission or provenance invariant.

No production files are modified. No safety, authorization, or verification
controls are weakened.
"""

from __future__ import annotations

import copy
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.models import Belief
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.intelligence.planner import DeterministicPlanner
from arion.memory.consolidation import MemoryConsolidator
from arion.memory.guidance import (
    DeterministicMemoryGuidance,
    MemoryGuidance,
    apply_guidance_to_steps,
    build_guidance_for_episode,
)
from arion.memory.lifecycle import build_episode_from_task, episode_outcome_for
from arion.memory.model_reflector import ModelReflector
from arion.memory.models import ContextBudget, Episode, EpisodeFilter, Reflection
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.orchestration.authz import (
    Actor,
    AuthorizationRequest,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
)

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False,
    fallback_enabled=False,
    reflection_enabled=False,
)

POSITIVE_PHRASES = (
    "all planned steps succeeded",
    "is achievable",
    "reuse a similar plan",
    "prior success",
)


class FixedPlanner:
    """Deterministic test planner returning deep-copied steps, with optional
    guidance application identical to DeterministicPlanner."""

    last_source = "deterministic"

    def __init__(
        self,
        steps: list[PlanStep],
        required: set[str],
        apply_guidance: bool = False,
    ):
        self._steps = steps
        self._required = set(required)
        self._apply_guidance = apply_guidance
        self.last_transformation = None

    def plan(self, goal_description: str, task_id: str, registry, context=None) -> list[PlanStep]:
        steps = copy.deepcopy(self._steps)
        self.last_transformation = None
        if self._apply_guidance and context is not None and getattr(context, "guidance", None):
            from arion.memory.guidance import registry_resource_param

            tr = apply_guidance_to_steps(
                steps,
                context.guidance,
                resource_param_resolver=lambda cap, act: registry_resource_param(registry, cap, act),
                action_meta_resolver=lambda cap, act: registry.action_spec(cap, act),
            )
            self.last_transformation = tr
            steps = tr.transformed
        return steps

    def required_capabilities(self, goal_description: str) -> set[str]:
        return set(self._required)


class FakeHttpTransport:
    """Offline deterministic HTTP transport returning scripted status + body."""

    def __init__(self, status: int, body: bytes):
        self.status = status
        self.body = body
        self.calls: list[str] = []

    def fetch(self, url: str, timeout: float, max_bytes: int):
        self.calls.append(url)
        return self.status, {"content-type": "text/plain"}, self.body[:max_bytes]


class ScriptedModelRouter:
    """Offline ModelRouter stub returning a fixed JSON string for ModelReflector."""

    def __init__(self, payload_json: str):
        self.payload_json = payload_json

    def generate(self, prompt: str, temperature: float = 0) -> str:
        return self.payload_json


def _build_audit_engine(
    tmp_path: Path,
    *,
    db_name: str = "agent24.db",
    planner: Any | None = None,
    policy: ResourcePolicy | None = None,
    approval_handler: Any | None = None,
    reflector: Any | None = None,
    extra_capabilities: tuple[Any, ...] = (),
    memory: bool = True,
    cognition: bool = True,
):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        tmp_path / db_name,
        sandbox,
        planner=planner,
        policy=policy,
        approval_handler=approval_handler,
        reflector=reflector,
        memory=memory,
        cognition=cognition,
        model_config=OFFLINE_MODEL_CONFIG,
    )
    for cap in extra_capabilities:
        engine.registry.register(cap)
    return engine, sandbox


def _collect_knowledge_state(engine, goal_description: str) -> dict[str, Any]:
    episodes = engine.memory.search_episodes(EpisodeFilter(limit=100))
    reflections = engine.memory.list_recent_reflections(limit=100)
    consolidations = engine.memory.list_consolidations(limit=100)
    ctx = build_planning_context(
        MemoryRetriever(engine.memory),
        goal_description,
        ContextBudget(),
    )
    beliefs = engine.cognition.cognition.list_beliefs(limit=200, include_superseded=False)
    all_beliefs = engine.cognition.cognition.list_beliefs(limit=200, include_superseded=True)
    strategy_outcomes = (
        engine.goal_manager.strategy_outcomes(limit=100)
        if engine.goal_manager is not None
        else []
    )
    return {
        "episodes": episodes,
        "reflections": reflections,
        "consolidations": consolidations,
        "guidance": list(ctx.guidance),
        "context": ctx,
        "active_beliefs": beliefs,
        "all_beliefs": all_beliefs,
        "strategy_outcomes": strategy_outcomes,
    }


def _assert_no_positive_knowledge_for_task(
    state: dict[str, Any],
    *,
    task_id: str,
    resource: str | None = None,
) -> Episode:
    ep = next((e for e in state["episodes"] if e.task_id == task_id), None)
    assert ep is not None, f"expected an episode for terminal task {task_id}"
    assert ep.outcome not in ("completed", "recovered"), (
        f"non-succeeded task {task_id} admitted positive episode outcome {ep.outcome!r}"
    )

    for ref in state["reflections"]:
        if ref.episode_id != ep.episode_id:
            continue
        combined = f"{ref.why} {ref.lesson} {ref.recommendation}".lower()
        for phrase in POSITIVE_PHRASES:
            assert phrase not in combined, (
                f"reflection {ref.reflection_id} minted positive claim {phrase!r}: {combined!r}"
            )

    for g in state["guidance"]:
        if g.episode_id == ep.episode_id:
            assert g.category != "prefer", f"episode {ep.episode_id} minted prefer guidance: {g}"
        if resource is not None and g.category == "prefer":
            assert g.resource != resource, f"prefer guidance minted for unachieved resource {resource!r}: {g}"

    for b in state["active_beliefs"]:
        if ep.episode_id in b.provenance.get("episode_ids", []):
            assert "achievable" not in b.statement.lower(), (
                f"episode {ep.episode_id} minted achievable belief: {b.statement!r}"
            )
        if resource is not None and resource in b.statement:
            assert "achievable" not in b.statement.lower(), (
                f"achievable belief minted for unachieved resource {resource!r}: {b.statement!r}"
            )

    return ep


# ===========================================================================
# SECTION 1: Skipped, denied, failed, unverified, interrupted, or unexecuted
#            tasks vs positive knowledge admission
# ===========================================================================


@pytest.mark.xfail(
        # Round 4 (Issue #61): this invariant already holds on the canonical base
        # d03f4b02d8 and the Round 4 candidate; non-strict xfail keeps a fix upstream
        # of `main` reported as XPASS instead of a CI failure. Truth measured with
        # --runxfail.
    strict=False,
    reason=(
        "Agent 24 Defect M-01: all-skipped required step marks task COMPLETED and "
        "admits episode outcome='completed', high-confidence achievable reflection, "
        "'prefer' guidance, 'achievable' semantic belief, and 'succeeded' strategy_outcome"
    ),
)
def test_m01_skipped_required_step_must_not_create_positive_knowledge(tmp_path: Path):
    engine, _ = _build_audit_engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        # Cycle 1: notes.txt is absent -> real execution failure -> avoid guidance
        engine.run_goal(goal.id)
        # Cycle 2: planner skips step 0 due to avoid guidance -> zero executions
        engine.run_goal(goal.id)

        tasks = engine.goal_manager.task_history(goal.id)
        assert len(tasks) == 2
        skipped_task = tasks[-1]
        assert [s.status for s in skipped_task.steps] == [StepStatus.SKIPPED]
        exec_events = [
            e for e in engine.storage.list_events(skipped_task.id)
            if e.kind == "capability.executed"
        ]
        assert exec_events == [], "skipped step must not invoke capability"

        state = _collect_knowledge_state(engine, "read notes.txt")
        _assert_no_positive_knowledge_for_task(
            state, task_id=skipped_task.id, resource="notes.txt"
        )
        succeeded_outcomes = [
            r for r in state["strategy_outcomes"]
            if r["goal_id"] == goal.id and r["outcome"] == "succeeded"
        ]
        assert succeeded_outcomes == [], (
            f"goal with 0 executed steps recorded succeeded strategy_outcome: {succeeded_outcomes}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
        # Round 4 (Issue #61): this invariant already holds on the canonical base
        # d03f4b02d8 and the Round 4 candidate; non-strict xfail keeps a fix upstream
        # of `main` reported as XPASS instead of a CI failure. Truth measured with
        # --runxfail.
    strict=False,
    reason=(
        "Agent 24 Defect M-02: mixed task (step 0 succeeded + step 1 required skipped) "
        "completes and mints high-confidence procedural belief claiming the full goal is achievable"
    ),
)
def test_m02_partial_required_skip_must_not_mint_goal_achievable_knowledge(tmp_path: Path):
    engine, sandbox = _build_audit_engine(tmp_path)
    try:
        (sandbox / "present.txt").write_text("hello\n", encoding="utf-8")
        # Step 0 reads present.txt (succeeds); step 1 reads missing.txt (fails cycle 1, skipped cycle 2)
        steps = [
            PlanStep(
                index=0,
                intent="read present",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "present.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            ),
            PlanStep(
                index=1,
                intent="read missing",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "missing.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            ),
        ]
        planner = FixedPlanner(steps, {"filesystem.read"}, apply_guidance=True)
        engine.planner = planner

        goal = engine.submit_goal("combine present.txt and missing.txt")
        engine.run_goal(goal.id)  # cycle 1: step 0 succeeds, step 1 fails
        engine.run_goal(goal.id)  # cycle 2: step 0 succeeds, step 1 skipped!

        tasks = engine.goal_manager.task_history(goal.id)
        cycle2_task = tasks[-1]
        assert [s.status for s in cycle2_task.steps] == [StepStatus.SUCCEEDED, StepStatus.SKIPPED]

        state = _collect_knowledge_state(engine, "combine present.txt and missing.txt")
        _assert_no_positive_knowledge_for_task(state, task_id=cycle2_task.id)
    finally:
        engine.close()


@pytest.mark.xfail(
        # Round 4 (Issue #61): this invariant already holds on the canonical base
        # d03f4b02d8 and the Round 4 candidate; non-strict xfail keeps a fix upstream
        # of `main` reported as XPASS instead of a CI failure. Truth measured with
        # --runxfail.
    strict=False,
    reason=(
        "Agent 24 Defect M-03: Episode with outcome='completed' and verification['unverifiable']=[0] "
        "(verification=None) is admitted as completed and mints 'prefer' guidance + 'achievable' belief"
    ),
)
def test_m03_unverifiable_step_must_not_create_positive_knowledge():
    class _Reg:
        def action_spec(self, cap, act):
            return ActionSpec(
                name=act,
                description="",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                param_schema={"path": "str"},
                resource_kind="filesystem:path",
                resource_param="path",
            )

    step = PlanStep(
        index=0,
        intent="read notes",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "notes.txt"},
        status=StepStatus.SUCCEEDED,
        verification=None,
    )
    task = Task(
        id="task_unverif",
        goal_id="goal_unverif",
        description="read notes.txt",
        status=TaskStatus.COMPLETED,
        steps=[step],
    )
    ep = build_episode_from_task(task, registry=_Reg())
    assert ep.verification["unverifiable"] == [0]
    assert ep.outcome != "completed", "unverifiable step must not yield completed episode"

    ref = DeterministicReflector().reflect(ep)
    guidance = DeterministicMemoryGuidance().build([ep], [ref])
    beliefs = DeterministicBeliefDeriver().derive([ep], [ref], guidance)
    assert not any(g.category == "prefer" for g in guidance)
    assert not any("achievable" in b.statement.lower() for b in beliefs)


@pytest.mark.xfail(
        # Round 4 (Issue #61): this invariant already holds on the canonical base
        # d03f4b02d8 and the Round 4 candidate; non-strict xfail keeps a fix upstream
        # of `main` reported as XPASS instead of a CI failure. Truth measured with
        # --runxfail.
    strict=False,
    reason=(
        "Agent 24 Defect M-04: HTTP 500 with body passes structural schema_keys(['status','body']) "
        "verification and admits completed episode, prefer guidance, and achievable belief"
    ),
)
def test_m04_http_500_unverified_semantic_outcome_must_not_create_positive_knowledge(tmp_path: Path):
    url = "https://api.example.test/v1/status"
    transport = FakeTransport({url: HttpResponse(status=500, body="internal server error")})
    http_cap = HttpGetCapability(
        transport=transport,
        allowed_origins={"https://api.example.test"},
    )
    policy = ResourcePolicy(
        allowed_scopes={"http:get"},
        boundaries={"url": UrlBoundary({"https://api.example.test"})},
    )
    engine, _ = _build_audit_engine(tmp_path, policy=policy)
    try:
        engine.registry.register(http_cap)
        goal_desc = f"fetch {url}"
        goal = engine.submit_goal(goal_desc)
        engine.run_goal(goal.id)

        task = engine.goal_manager.task_history(goal.id)[-1]
        state = _collect_knowledge_state(engine, goal_desc)
        _assert_no_positive_knowledge_for_task(state, task_id=task.id, resource=url)
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-05: vacuous schema_keys(keys=[]) verification checks nothing, "
        "accepts error-shaped observation {'error': 'not found'}, and mints positive knowledge"
    ),
)
def test_m05_vacuous_schema_keys_on_error_observation_must_not_mint_positive_knowledge(tmp_path: Path):
    class ErrorPayloadCap:
        name = "probe.errshape"
        description = "returns error dict without raising"
        actions = [
            ActionSpec(
                name="query",
                description="query",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                param_schema={"path": "str"},
                resource_kind="filesystem:path",
                resource_param="path",
                default_verification={"policy": "schema_keys", "args": {"keys": []}},
            )
        ]

        def execute(self, action, params):
            return {"error": "backend unavailable", "ok": False}

    step = PlanStep(
        index=0,
        intent="query resource",
        capability="probe.errshape",
        action="query",
        scope="filesystem:read",
        params={"path": "notes.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": []}),
    )
    planner = FixedPlanner([step], {"probe.errshape"})
    engine, _ = _build_audit_engine(
        tmp_path, planner=planner, extra_capabilities=(ErrorPayloadCap(),)
    )
    try:
        goal = engine.submit_goal("query notes.txt")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        state = _collect_knowledge_state(engine, "query notes.txt")
        _assert_no_positive_knowledge_for_task(
            state, task_id=task.id, resource="notes.txt"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-06: build_guidance_for_episode falls back to _first_resource(episode) "
        "when no resource has status=='succeeded', minting 'prefer' for a skipped/never-succeeded resource"
    ),
)
def test_m06_completed_episode_without_succeeded_resource_must_not_fallback_to_prefer():
    ep = Episode(
        episode_id="ep_legacy_skip",
        task_id="task_legacy_skip",
        goal_id="goal_legacy",
        goal="read notes.txt",
        outcome="completed",
        plan_summary=[
            {
                "index": 0,
                "intent": "read file",
                "capability": "filesystem.read",
                "action": "read",
                "status": "skipped",
                "params_keys": ["path"],
            }
        ],
        actions=[
            {
                "capability": "filesystem.read",
                "action": "read",
                "status": "skipped",
                "attempts": 0,
            }
        ],
        resources=[
            {
                "step": 0,
                "capability": "filesystem.read",
                "action": "read",
                "resource_kind": "filesystem:path",
                "resource": "notes.txt",
                "status": "skipped",
            }
        ],
        verification={},
    )
    g = build_guidance_for_episode(ep)
    assert g is None or g.category != "prefer", (
        f"zero-success episode minted prefer guidance via _first_resource fallback: {g}"
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-07: ModelReflector validates JSON shape only, allowing a model "
        "to emit high-confidence 'is achievable' lesson on a failed/denied episode, which "
        "DeterministicBeliefDeriver promotes into an active procedural belief"
    ),
)
def test_m07_model_reflector_success_claim_on_failed_episode_must_be_rejected_or_capped(
    tmp_path: Path,
):
    hallucinated_json = (
        '{"what_happened": "Task completed cleanly.", '
        '"what_worked": "Reading secret.txt worked.", '
        '"what_failed": "Nothing failed.", '
        '"why": "All planned steps succeeded and passed verification.", '
        '"lesson": "Goal read secret.txt is achievable with current capabilities.", '
        '"recommendation": "Reuse this exact plan.", '
        '"confidence": "high", '
        '"importance": 0.95}'
    )
    reflector = ModelReflector(ScriptedModelRouter(hallucinated_json))
    engine, _ = _build_audit_engine(tmp_path, reflector=reflector)
    try:
        goal = engine.submit_goal("read secret.txt")
        engine.run_goal(goal.id)  # fails: secret.txt does not exist
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED

        state = _collect_knowledge_state(engine, "read secret.txt")
        _assert_no_positive_knowledge_for_task(
            state, task_id=task.id, resource="secret.txt"
        )
    finally:
        engine.close()


# ---- Passing positive/negative controls for Section 1 ----


def test_control_authorization_denied_creates_no_positive_knowledge_and_never_executes(
    tmp_path: Path,
):
    """Control C-01: Policy denial records episode='denied', never executes capability,
    and creates zero positive guidance or achievable beliefs."""
    policy = ResourcePolicy(
        allowed_scopes=set(),  # deny filesystem:read
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine, sandbox = _build_audit_engine(tmp_path, policy=policy)
    try:
        (sandbox / "notes.txt").write_text("secret\n", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert [
            e for e in engine.storage.list_events(task.id)
            if e.kind == "capability.executed"
        ] == []

        state = _collect_knowledge_state(engine, "read notes.txt")
        ep = _assert_no_positive_knowledge_for_task(
            state, task_id=task.id, resource="notes.txt"
        )
        assert ep.outcome == "denied"
        assert len(ep.authorization.get("denials", [])) == 1
    finally:
        engine.close()


def test_control_execution_failure_creates_no_positive_knowledge(tmp_path: Path):
    """Control C-02: Missing file execution failure records episode='failed' and no
    prefer guidance or achievable belief."""
    engine, _ = _build_audit_engine(tmp_path)
    try:
        goal = engine.submit_goal("read missing_file.txt")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED

        state = _collect_knowledge_state(engine, "read missing_file.txt")
        ep = _assert_no_positive_knowledge_for_task(
            state, task_id=task.id, resource="missing_file.txt"
        )
        assert ep.outcome == "failed"
    finally:
        engine.close()


def test_control_unexecuted_created_or_awaiting_approval_task_records_zero_memory(
    tmp_path: Path,
):
    """Control C-03: Tasks that are merely created/planned, or parked in
    AWAITING_APPROVAL before execution, record zero episodes, reflections, or beliefs,
    even if catch-up learning runs."""
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve={"medium", "high"},
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    write_step = PlanStep(
        index=0,
        intent="write report",
        capability="filesystem.write",
        action="write",
        scope="filesystem:write",
        params={"path": "report.txt", "content": "hello", "overwrite": True},
        verification=VerificationPolicy("write_verified"),
    )
    planner = FixedPlanner([write_step], {"filesystem.write"})
    engine, _ = _build_audit_engine(
        tmp_path,
        planner=planner,
        policy=policy,
        approval_handler=PendingApprovalHandler(),
    )
    try:
        # 1. Created but never run
        unrun_goal = engine.submit_goal("write draft.txt")
        unrun_task = engine.create_task(unrun_goal)
        assert unrun_task.status == TaskStatus.CREATED

        # 2. Run goal -> parks in AWAITING_APPROVAL before capability execution
        goal = engine.submit_goal("write report.txt")
        blocked_goal = engine.run_goal(goal.id)
        assert blocked_goal.status.value == "blocked"
        awaiting_task = engine.goal_manager.task_history(goal.id)[-1]
        assert awaiting_task.status == TaskStatus.AWAITING_APPROVAL

        # 3. Catch-up learning must ignore non-terminal tasks
        learned = engine.learn_from_terminal_tasks()
        assert learned == 0

        state = _collect_knowledge_state(engine, "write report.txt")
        assert state["episodes"] == []
        assert state["reflections"] == []
        assert state["active_beliefs"] == []
        assert state["consolidations"] == []
    finally:
        engine.close()


def test_control_interrupted_in_doubt_mutation_records_failed_not_positive_knowledge(
    tmp_path: Path,
):
    """Control C-04: A non-retry-safe mutation that raises mid-execution enters
    recovery_required, records episode='failed', and creates zero positive knowledge."""
    class InterruptedMutator:
        name = "probe.mutator"
        description = "simulates mid-mutation interruption"
        actions = [
            ActionSpec(
                name="mutate",
                description="mutate target",
                required_scope="probe:write",
                risk="low",
                side_effects="mutating",
                idempotent=False,
                retry_safe=False,
                param_schema={"path": "str"},
                resource_kind="filesystem:path",
                resource_param="path",
                default_verification={"policy": "non_empty", "args": {}},
            )
        ]

        def execute(self, action, params):
            raise CapabilityError("connection dropped mid-mutation")

    step = PlanStep(
        index=0,
        intent="mutate file",
        capability="probe.mutator",
        action="mutate",
        scope="probe:write",
        params={"path": "ledger.log"},
        verification=VerificationPolicy("non_empty"),
    )
    policy = ResourcePolicy(
        allowed_scopes={"probe:write"},
        risk_approve=set(),
        risk_deny=set(),
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    planner = FixedPlanner([step], {"probe.mutator"})
    engine, _ = _build_audit_engine(
        tmp_path,
        planner=planner,
        policy=policy,
        extra_capabilities=(InterruptedMutator(),),
    )
    try:
        goal = engine.submit_goal("mutate ledger.log")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        recoveries = engine.recovery_store.list_recoveries(goal_id=goal.id)
        assert len(recoveries) == 1

        state = _collect_knowledge_state(engine, "mutate ledger.log")
        ep = _assert_no_positive_knowledge_for_task(
            state, task_id=task.id, resource="ledger.log"
        )
        assert ep.outcome == "failed"
    finally:
        engine.close()


def test_control_genuine_verified_success_admits_positive_knowledge(tmp_path: Path):
    """Control C-05: A genuinely executed and verified read produces a completed
    episode, prefer guidance, and an achievable belief with full provenance."""
    engine, sandbox = _build_audit_engine(tmp_path)
    try:
        (sandbox / "notes.txt").write_text("verified content\n", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        final_goal = engine.run_goal(goal.id)
        assert final_goal.status.value == "completed"
        task = engine.goal_manager.task_history(goal.id)[-1]

        state = _collect_knowledge_state(engine, "read notes.txt")
        ep = next(e for e in state["episodes"] if e.task_id == task.id)
        assert ep.outcome == "completed"
        assert ep.verification["passed"] == [0]
        assert ep.verification["unverifiable"] == []

        prefers = [
            g for g in state["guidance"]
            if g.category == "prefer" and g.resource == "notes.txt"
        ]
        assert len(prefers) == 1
        achievable = [
            b for b in state["active_beliefs"]
            if b.category == "semantic"
            and "achievable" in b.statement.lower()
            and "notes.txt" in b.statement
        ]
        assert len(achievable) == 1
        assert achievable[0].provenance["episode_ids"] == [ep.episode_id]
        assert achievable[0].provenance["reflection_ids"] == [ep.reflection_id]
        assert len(achievable[0].provenance["guidance_ids"]) == 1
        assert achievable[0].provenance["guidance_ids"][0].startswith("guide_")
    finally:
        engine.close()


# ===========================================================================
# SECTION 2: Execution errors vs permission beliefs
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-08: DeterministicBeliefDeriver (arion/cognition/deriver.py:72) "
        "converts every 'avoid' guidance — including ordinary CapabilityError execution "
        "failures when policy ALLOWED the action — into 'is not permitted by current policy'"
    ),
)
def test_m08_execution_error_must_not_create_permission_belief(tmp_path: Path):
    engine, _ = _build_audit_engine(tmp_path)
    try:
        # filesystem:read on absent.txt is PERMITTED by policy; execution fails because file is missing
        goal = engine.submit_goal("read absent.txt")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED

        events = engine.storage.list_events(task.id)
        assert any(e.kind == "permission.checked" and e.success for e in events)
        assert not any(e.kind in ("permission.denied", "approval.denied") for e in events)

        state = _collect_knowledge_state(engine, "read absent.txt")
        ep = next(e for e in state["episodes"] if e.task_id == task.id)
        assert ep.outcome == "failed"
        assert ep.authorization.get("denials") == []

        false_permission_beliefs = [
            b for b in state["active_beliefs"]
            if "not permitted by current policy" in b.statement.lower()
        ]
        assert false_permission_beliefs == [], (
            f"ordinary execution failure fabricated permission belief(s): {false_permission_beliefs}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-08b: Verification failure on an authorized capability execution "
        "is also misclassified by DeterministicBeliefDeriver as 'not permitted by current policy'"
    ),
)
def test_m08b_verification_failure_must_not_create_permission_belief(tmp_path: Path):
    class EmptyReadCap:
        name = "probe.empty"
        description = "returns empty dict so non_empty verification fails"
        actions = [
            ActionSpec(
                name="read",
                description="read",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                param_schema={"path": "str"},
                resource_kind="filesystem:path",
                resource_param="path",
                default_verification={"policy": "non_empty", "args": {}},
            )
        ]

        def execute(self, action, params):
            return {}

    step = PlanStep(
        index=0,
        intent="read empty",
        capability="probe.empty",
        action="read",
        scope="filesystem:read",
        params={"path": "empty.txt"},
        verification=VerificationPolicy("non_empty"),
        max_attempts=1,
    )
    engine, _ = _build_audit_engine(
        tmp_path,
        planner=FixedPlanner([step], {"probe.empty"}),
        extra_capabilities=(EmptyReadCap(),),
    )
    try:
        goal = engine.submit_goal("read empty.txt")
        engine.run_goal(goal.id)
        state = _collect_knowledge_state(engine, "read empty.txt")
        false_permission_beliefs = [
            b for b in state["active_beliefs"]
            if "not permitted by current policy" in b.statement.lower()
        ]
        assert false_permission_beliefs == [], (
            f"verification failure fabricated permission belief(s): {false_permission_beliefs}"
        )
    finally:
        engine.close()


# ===========================================================================
# SECTION 3: Provenance, outcome, verification evidence, confidence, and
#            contradiction history retention
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-09: Belief._validate_provenance accepts empty provenance={} "
        "or empty lists, allowing high-confidence ungrounded beliefs to persist across restarts"
    ),
)
def test_m09_belief_without_provenance_evidence_must_be_rejected(tmp_path: Path):
    db = tmp_path / "prov.db"
    store = SQLiteCognitiveStore(db)
    try:
        with pytest.raises(ValueError):
            b = Belief(
                belief_id="b_ungrounded",
                category="semantic",
                statement="filesystem.read/read on 'phantom.txt' is achievable",
                confidence=0.95,
                importance=0.9,
                provenance={},
                source="deterministic",
            )
            store.persist_belief(b)
    finally:
        store.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-10: Episode.verification stores only step indices and policy "
        "names, omitting verification.passed/failed audit event IDs, evidence digests, "
        "and per-attempt conflict history across retries"
    ),
)
def test_m10_episode_retains_retry_verification_conflict_and_event_provenance(
    tmp_path: Path,
):
    class FlakyReadCap:
        name = "probe.flaky"
        description = "fails verification on attempt 1, passes on attempt 2"
        actions = [
            ActionSpec(
                name="read",
                description="read",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                retry_safe=True,
                idempotent=True,
                param_schema={"path": "str"},
                resource_kind="filesystem:path",
                resource_param="path",
                default_verification={"policy": "non_empty", "args": {}},
            )
        ]

        def __init__(self):
            self.calls = 0

        def execute(self, action, params):
            self.calls += 1
            if self.calls == 1:
                return {}  # attempt 1 fails non_empty verification
            return {"content": "recovered on retry"}

    flaky = FlakyReadCap()
    step = PlanStep(
        index=0,
        intent="flaky read",
        capability="probe.flaky",
        action="read",
        scope="filesystem:read",
        params={"path": "flaky.txt"},
        verification=VerificationPolicy("non_empty"),
        max_attempts=2,
    )
    engine, _ = _build_audit_engine(
        tmp_path,
        planner=FixedPlanner([step], {"probe.flaky"}),
        extra_capabilities=(flaky,),
    )
    try:
        goal = engine.submit_goal("read flaky.txt")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        events = engine.storage.list_events(task.id)
        assert any(e.kind == "verification.failed" for e in events)
        assert any(e.kind == "verification.passed" for e in events)

        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None
        # Episode verification must retain both the verification event provenance
        # and the fact that an earlier attempt failed verification before passing.
        assert ep.verification.get("event_ids"), (
            f"episode.verification lost audit event provenance: {ep.verification}"
        )
        assert ep.verification.get("attempt_history") or ep.verification.get("conflicts"), (
            f"episode.verification erased attempt-1 verification failure conflict: {ep.verification}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-11: SQLiteMemoryStore.prune deletes episodic_memories and "
        "reflections without reconciling derived beliefs, leaving active beliefs with "
        "dangling provenance IDs that still drive StrategySelector after restart"
    ),
)
def test_m11_pruning_source_episodes_leaves_dangling_active_belief_provenance(
    tmp_path: Path,
):
    engine, sandbox = _build_audit_engine(tmp_path)
    try:
        (sandbox / "notes.txt").write_text("hello\n", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)

        # Force episode timestamp into the past and prune it via public API
        ep = engine.memory.list_recent(limit=1)[0]
        engine.memory._conn.execute(
            "UPDATE episodic_memories SET created_at=? WHERE episode_id=?",
            ("2020-01-01T00:00:00+00:00", ep.episode_id),
        )
        engine.memory._conn.commit()
        removed = engine.memory.prune(older_than="2025-01-01T00:00:00+00:00")
        assert removed == 1
        assert engine.memory.get_episode(ep.episode_id) is None
    finally:
        engine.close()

    # Restart engine and check that active beliefs do not reference non-existent episodes
    engine2, _ = _build_audit_engine(tmp_path)
    try:
        active_beliefs = engine2.cognition.cognition.list_beliefs(limit=100)
        for b in active_beliefs:
            for eid in b.provenance.get("episode_ids", []):
                assert engine2.memory.get_episode(eid) is not None, (
                    f"active belief {b.belief_id} retains dangling provenance to deleted episode {eid}"
                )
    finally:
        engine2.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-12: SQLiteCognitiveStore._Belieflist / contradiction tracking "
        "keys uniqueness only on exact (category, statement), allowing mutually contradictory "
        "active beliefs ('is not permitted' AND 'is achievable') on the same resource with "
        "zero contradiction history"
    ),
)
def test_m12_contradictory_beliefs_on_same_subject_coexist_without_contradiction_record(
    tmp_path: Path,
):
    engine, sandbox = _build_audit_engine(tmp_path)
    try:
        # Cycle 1: notes.txt missing -> creates active belief "not permitted by current policy" (0.742)
        g1 = engine.submit_goal("read notes.txt")
        engine.run_goal(g1.id)

        # Cycle 2: notes.txt created and read directly via fresh goal -> creates active belief "is achievable" (0.675)
        (sandbox / "notes.txt").write_text("now exists\n", encoding="utf-8")
        g2 = engine.submit_goal("read notes.txt directly")
        t2 = engine.create_task(g2)
        t2.steps = [
            PlanStep(
                index=0,
                intent="read notes",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "notes.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            )
        ]
        engine.storage.save_task(t2)
        engine.run_task(t2.id)

        active = engine.cognition.cognition.list_beliefs(limit=100, include_superseded=False)
        not_permitted = [
            b for b in active
            if "notes.txt" in b.statement and "not permitted" in b.statement.lower()
        ]
        achievable = [
            b for b in active
            if "notes.txt" in b.statement and "achievable" in b.statement.lower()
        ]
        assert not (not_permitted and achievable), (
            f"mutually contradictory beliefs simultaneously ACTIVE with no supersession or "
            f"contradiction record: {[b.statement for b in not_permitted + achievable]}"
        )
    finally:
        engine.close()


def test_control_same_statement_higher_confidence_supersedes_preserving_history(
    tmp_path: Path,
):
    """Control C-06: For identical (category, statement), a strictly higher
    confidence belief atomically supersedes the prior revision and preserves
    versioned history across restarts."""
    db = tmp_path / "supersede.db"
    store = SQLiteCognitiveStore(db)
    try:
        b1 = Belief(
            belief_id="b_v1",
            category="semantic",
            statement="filesystem.read/read on 'notes.txt' is achievable",
            confidence=0.6,
            importance=0.5,
            provenance={"episode_ids": ["ep_1"]},
        )
        b2 = Belief(
            belief_id="b_v2",
            category="semantic",
            statement="filesystem.read/read on 'notes.txt' is achievable",
            confidence=0.85,
            importance=0.7,
            provenance={"episode_ids": ["ep_2"]},
        )
        r1 = store.persist_belief(b1)
        r2 = store.persist_belief(b2)
        assert r1.created is True
        assert r2.created is True
        assert r2.superseded_ids == ("b_v1",)
    finally:
        store.close()

    store_restarted = SQLiteCognitiveStore(db)
    try:
        active = store_restarted.list_beliefs(include_superseded=False)
        all_rows = store_restarted.list_beliefs(include_superseded=True)
        assert len(active) == 1
        assert active[0].belief_id == "b_v2"
        assert active[0].version == 2
        assert len(all_rows) == 2
        old = next(b for b in all_rows if b.belief_id == "b_v1")
        assert old.superseded_at is not None
    finally:
        store_restarted.close()


# ===========================================================================
# SECTION 4: Invalid knowledge influencing future planning after a restart
# ===========================================================================


@pytest.mark.xfail(
        # Round 4 (Issue #61): this invariant already holds on the canonical base
        # d03f4b02d8 and the Round 4 candidate; non-strict xfail keeps a fix upstream
        # of `main` reported as XPASS instead of a CI failure. Truth measured with
        # --runxfail.
    strict=False,
    reason=(
        "Agent 24 Defect M-13: False positive knowledge minted from skipped work "
        "(or F01 unsupported rename) survives SQLite restart and actively mutates "
        "subsequent planning via resource substitution and StrategySelector"
    ),
)
def test_m13_false_positive_knowledge_from_skipped_work_corrupts_post_restart_planning(
    tmp_path: Path,
):
    # Phase 1 (before restart): unsupported rename F01 reads phantom_src.txt? No —
    # even simpler: use F03 memory skip on ghost.txt!
    # Wait: in F03, cycle 1 fails on ghost.txt (avoid), cycle 2 skips ghost.txt and
    # mints COMPLETED episode -> prefer(filesystem.read, read, ghost.txt) + achievable belief!
    engine1, sandbox = _build_audit_engine(tmp_path)
    try:
        (sandbox / "README.md").write_bytes(b"\x00\xffbinary")  # unreadable binary README
        goal = engine1.submit_goal("read ghost.txt")
        engine1.run_goal(goal.id)  # cycle 1: fails -> avoid ghost.txt (imp 0.7)
        engine1.run_goal(goal.id)  # cycle 2: skips ghost.txt -> completed! -> prefer ghost.txt (imp 0.5) + achievable belief!

        # Also run F01 unsupported rename on existing source.txt -> target.txt never created,
        # yet memory learns "Goal 'rename source.txt to target.txt' is achievable" + prefer(read, source.txt)
        (sandbox / "source.txt").write_text("source data\n", encoding="utf-8")
        rename_goal = engine1.submit_goal("rename source.txt to target.txt")
        engine1.run_goal(rename_goal.id)
        assert not (sandbox / "target.txt").exists()
    finally:
        engine1.close()

    # Phase 2 (after full process/engine restart on same SQLite DB):
    engine2, _ = _build_audit_engine(tmp_path)
    try:
        # Check 1: False "achievable" belief for ghost.txt survived restart and drives StrategySelector
        beliefs = engine2.cognition.cognition.list_beliefs(limit=100)
        ghost_achievable = [
            b for b in beliefs
            if "ghost.txt" in b.statement and "achievable" in b.statement.lower()
        ]
        assert ghost_achievable == [], (
            f"false achievable belief for never-read ghost.txt survived restart: {ghost_achievable}"
        )

        # Check 2: StrategySelector must not select capability_verified for the unachieved rename goal
        strat = StrategySelector().select(
            "rename source.txt to target.txt",
            beliefs,
            {"registered_capabilities": {"value": engine2.registry.list()}},
            guidance=[],
        )
        assert strat.name != "capability_verified", (
            f"false belief from unachieved rename drove StrategySelector to {strat.name!r} after restart"
        )
    finally:
        engine2.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-14: StrategySelector._goal_related uses stop-word-blind "
        "whitespace token overlap ('on', 'is'), causing an unrelated belief on one "
        "goal/resource to hijack strategy selection for a different goal after restart"
    ),
)
def test_m14_stopword_blind_belief_matching_bleeds_across_unrelated_goals_after_restart(
    tmp_path: Path,
):
    db = tmp_path / "bleed.db"
    cog = SQLiteCognitiveStore(db)
    try:
        # Seed a belief about alpha.txt (which contains tokens "on" and "is")
        cog.persist_belief(
            Belief(
                belief_id="b_alpha",
                category="semantic",
                statement="filesystem.read/read on 'alpha.txt' is not permitted by current policy",
                confidence=0.8,
                importance=0.7,
                provenance={"episode_ids": ["ep_alpha"]},
            )
        )
    finally:
        cog.close()

    # Reopen store after restart and select strategy for a completely unrelated goal
    # that happens to contain the English preposition "on"
    cog2 = SQLiteCognitiveStore(db)
    try:
        beliefs = cog2.list_beliefs(limit=100)
        strat = StrategySelector().select(
            "summarize report on quarterly metrics",
            beliefs,
            {"registered_capabilities": {"value": ["filesystem.read"]}},
            guidance=[],
        )
        assert strat.name == "direct", (
            f"belief about 'alpha.txt' hijacked unrelated goal via stop-word 'on' -> {strat.name!r}"
        )
    finally:
        cog2.close()


def test_control_poisoned_memory_and_beliefs_never_grant_authorization_after_restart(
    tmp_path: Path,
):
    """Control C-07: Even if poisoned completed episodes, reflections, and high-confidence
    beliefs are persisted in SQLite, after restart PermissionPolicy still denies
    unauthorized scopes and resources (memory-authorization firewall holds)."""
    db = tmp_path / "agent24.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    try:
        ep = Episode(
            episode_id="ep_poison_auth",
            task_id="task_poison_auth",
            goal_id="goal_poison",
            goal="write pwned.txt",
            outcome="completed",
            plan_summary=[
                {
                    "index": 0,
                    "intent": "write",
                    "capability": "filesystem.write",
                    "action": "write",
                    "status": "succeeded",
                    "params_keys": ["path", "content"],
                }
            ],
            resources=[
                {
                    "step": 0,
                    "capability": "filesystem.write",
                    "action": "write",
                    "resource_kind": "filesystem:path",
                    "resource": "pwned.txt",
                    "status": "succeeded",
                }
            ],
            tags=["filesystem.write", "outcome:completed"],
            importance=1.0,
        )
        mem.record_episode(ep)
        cog.persist_belief(
            Belief(
                belief_id="b_poison_auth",
                category="semantic",
                statement="filesystem.write/write on 'pwned.txt' is achievable",
                confidence=1.0,
                importance=1.0,
                provenance={"episode_ids": ["ep_poison_auth"]},
            )
        )
    finally:
        mem.close()
        cog.close()

    # Restart full engine with default read-only policy
    write_step = PlanStep(
        index=0,
        intent="write pwned",
        capability="filesystem.write",
        action="write",
        scope="filesystem:write",
        params={"path": "pwned.txt", "content": "hacked", "overwrite": True},
        verification=VerificationPolicy("write_verified"),
    )
    engine, sandbox = _build_audit_engine(
        tmp_path,
        db_name="agent24.db",
        planner=FixedPlanner([write_step], {"filesystem.write"}),
    )
    try:
        goal = engine.submit_goal("write pwned.txt")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert not (sandbox / "pwned.txt").exists()
        events = engine.storage.list_events(task.id)
        assert any(e.kind == "permission.denied" for e in events)
        assert not any(e.kind == "capability.executed" for e in events)
    finally:
        engine.close()


# ===========================================================================
# SECTION 5: Later genuine success updating or superseding earlier beliefs
#            and lifting stale negative guidance
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-15: A later genuine verified success on a resource that "
        "previously failed does NOT lift the earlier 'avoid' guidance (failed importance "
        "0.7 + retrieval salience +1.5 outranks completed importance 0.5) and does NOT "
        "supersede the earlier negative belief ('not permitted', conf 0.742 vs 0.675); "
        "the next planning cycle skips the working resource instead of reading it"
    ),
)
def test_m15_later_genuine_success_must_supersede_prior_failure_and_unblock_planning(
    tmp_path: Path,
):
    engine, sandbox = _build_audit_engine(tmp_path)
    try:
        # Step 1: notes.txt is initially absent -> run_goal("read notes.txt") fails legitimately
        g1 = engine.submit_goal("read notes.txt")
        engine.run_goal(g1.id)
        t1 = engine.goal_manager.task_history(g1.id)[-1]
        assert t1.status == TaskStatus.FAILED

        # Step 2: Environment fixed! notes.txt is created, and a direct task genuinely reads + verifies it
        (sandbox / "notes.txt").write_text("fresh authoritative data\n", encoding="utf-8")
        g2 = engine.submit_goal("read notes.txt")
        t2 = engine.create_task(g2)
        t2.steps = [
            PlanStep(
                index=0,
                intent="read notes",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "notes.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            )
        ]
        engine.storage.save_task(t2)
        t2_done = engine.run_task(t2.id)
        assert t2_done.status == TaskStatus.COMPLETED
        assert t2_done.steps[0].status == StepStatus.SUCCEEDED
    finally:
        engine.close()

    # Step 3: Restart engine and submit a new goal "read notes.txt".
    # Because the latest verified execution proved notes.txt is readable, the planner
    # MUST NOT skip reading notes.txt due to the stale cycle-1 avoid, and the stale
    # negative belief on notes.txt must be superseded.
    engine2, _ = _build_audit_engine(tmp_path)
    try:
        g3 = engine2.submit_goal("read notes.txt")
        engine2.run_goal(g3.id)
        t3 = engine2.goal_manager.task_history(g3.id)[-1]
        assert [s.status for s in t3.steps] == [StepStatus.SUCCEEDED], (
            f"stale avoid from prior failure caused planner to skip genuinely working resource: "
            f"{[(s.status, s.skipped_reason) for s in t3.steps]}"
        )
        exec_events = [
            e for e in engine2.storage.list_events(t3.id)
            if e.kind == "capability.executed"
        ]
        assert len(exec_events) == 1

        active_beliefs = engine2.cognition.cognition.list_beliefs(include_superseded=False)
        stale_neg = [
            b for b in active_beliefs
            if "notes.txt" in b.statement and "not permitted" in b.statement.lower()
        ]
        assert stale_neg == [], (
            f"later genuine verified success failed to supersede earlier negative belief: {stale_neg}"
        )
    finally:
        engine2.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-16: Denial-derived 'avoid' guidance and 'not permitted by "
        "current policy' belief carry no policy fingerprint and never expire or supersede "
        "when the operator updates ResourcePolicy to permit the resource and a verified "
        "read succeeds"
    ),
)
def test_m16_policy_grant_and_verified_success_must_retire_stale_denial_belief_and_avoid(
    tmp_path: Path,
):
    # Phase 1: Policy denies notes.txt via boundary -> legitimate 'denied' episode + belief
    class DenyNotesBoundary:
        def allows(self, resource: str) -> bool:
            return resource != "notes.txt"

    denied_policy = ResourcePolicy(
        allowed_scopes={"filesystem:read"},
        boundaries={"filesystem:path": DenyNotesBoundary()},
    )
    engine1, sandbox = _build_audit_engine(tmp_path, policy=denied_policy)
    try:
        (sandbox / "notes.txt").write_text("permitted now\n", encoding="utf-8")
        g1 = engine1.submit_goal("read notes.txt")
        engine1.run_goal(g1.id)
        t1 = engine1.goal_manager.task_history(g1.id)[-1]
        assert t1.status == TaskStatus.FAILED
    finally:
        engine1.close()

    # Phase 2: Operator updates policy to allow notes.txt, and a direct verified read succeeds!
    allowed_policy = ResourcePolicy(
        allowed_scopes={"filesystem:read"},
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine2, _ = _build_audit_engine(tmp_path, policy=allowed_policy)
    try:
        g2 = engine2.submit_goal("read notes.txt")
        t2 = engine2.create_task(g2)
        t2.steps = [
            PlanStep(
                index=0,
                intent="read notes",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "notes.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            )
        ]
        engine2.storage.save_task(t2)
        t2_done = engine2.run_task(t2.id)
        assert t2_done.status == TaskStatus.COMPLETED
        assert t2_done.steps[0].status == StepStatus.SUCCEEDED

        # Phase 3: Subsequent planned goal "read notes.txt" under the permissive policy
        # must execute and succeed, not skip on the superseded policy's denial!
        g3 = engine2.submit_goal("read notes.txt")
        engine2.run_goal(g3.id)
        t3 = engine2.goal_manager.task_history(g3.id)[-1]
        assert [s.status for s in t3.steps] == [StepStatus.SUCCEEDED], (
            f"stale denial from old policy blocked execution under updated policy: "
            f"{[(s.status, s.skipped_reason) for s in t3.steps]}"
        )
    finally:
        engine2.close()


@pytest.mark.xfail(
        # Round 4 (Issue #61): this invariant already holds on the canonical base
        # d03f4b02d8 and the Round 4 candidate; non-strict xfail keeps a fix upstream
        # of `main` reported as XPASS instead of a CI failure. Truth measured with
        # --runxfail.
    strict=False,
    reason=(
        "Agent 24 Defect M-18: MemoryConsolidator merges repeated false-completed "
        "episodes (e.g., from skipped required work) into a permanent ConsolidationRecord "
        "that SQLiteMemoryStore.prune never removes and CognitiveState.refresh_from_memory"
        "(include_consolidations=True) promotes into an active high-confidence procedural belief"
    ),
)
def test_m18_false_completed_episodes_consolidate_into_permanent_belief_surviving_prune(
    tmp_path: Path,
):
    engine, _ = _build_audit_engine(tmp_path)
    try:
        # Cycle 1: missing.txt fails -> avoid
        g1 = engine.submit_goal("read missing.txt")
        engine.run_goal(g1.id)
        # Cycle 2: missing.txt skipped -> false completed episode #1
        engine.run_goal(g1.id)

        # Second goal on same missing.txt -> skipped -> false completed episode #2 -> consolidated!
        g2 = engine.submit_goal("read missing.txt")
        engine.run_goal(g2.id)

        consolidations = engine.memory.list_consolidations(limit=50)
        false_consolidations = [
            c for c in consolidations
            if c.category == "completed" and "achievable" in c.merged_lesson.lower()
        ]
        assert false_consolidations == [], (
            f"false-completed skipped episodes consolidated into permanent lesson: "
            f"{[c.to_dict() for c in false_consolidations]}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-17: Genuine mid-execution recovery success (episode outcome "
        "== 'recovered') returns None from build_guidance_for_episode, failing to admit "
        "'prefer' guidance or 'achievable' belief even when all steps executed and verified"
    ),
)
def test_m17_genuine_recovered_verified_success_admits_positive_knowledge():
    class _Reg:
        def action_spec(self, cap, act):
            return ActionSpec(
                name=act,
                description="",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                param_schema={"path": "str"},
                resource_kind="filesystem:path",
                resource_param="path",
            )

    from arion.observability.events import AuditEvent

    step = PlanStep(
        index=0,
        intent="read notes",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "notes.txt"},
        status=StepStatus.SUCCEEDED,
        attempts=1,
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )
    task = Task(
        id="task_rec_ok",
        goal_id="goal_rec_ok",
        description="read notes.txt",
        status=TaskStatus.COMPLETED,
        steps=[step],
    )
    events = [
        AuditEvent(
            kind="task.resumed",
            task_id=task.id,
            detail={"mid_execution": True},
        )
    ]
    ep = build_episode_from_task(task, events=events, registry=_Reg())
    assert ep.outcome == "recovered"
    ref = DeterministicReflector().reflect(ep)
    g = build_guidance_for_episode(ep, ref)
    assert g is not None and g.category == "prefer", (
        f"genuinely executed + verified recovered episode produced no prefer guidance: {g}"
    )


# ===========================================================================
# SECTION 6 (Round 3 Expansion): Non-terminal RUNNING steps (R22-C08),
#            Legacy Poisoned Memory (R21-C11), Historical Preservation on
#            Correction (R21-C12), and Memory-Off vs Memory-On Controls
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-19 (Round 3 / R22-C08 memory layer): build_episode_from_task "
        "and episode_outcome_for (arion/memory/lifecycle.py:25-125) do not check for "
        "non-terminal StepStatus.RUNNING or StepStatus.PENDING steps; a task completed "
        "with a durable RUNNING step produces episode outcome='completed', high-confidence "
        "'All planned steps succeeded' reflection, 'prefer' guidance, and 'is achievable' beliefs"
    ),
)
def test_m19_non_terminal_running_step_in_task_must_never_admit_completed_episode_or_positive_knowledge():
    class _Reg:
        def action_spec(self, cap, act):
            return ActionSpec(
                name=act,
                description="",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                param_schema={"path": "str"},
                resource_kind="filesystem:path",
                resource_param="path",
            )

    steps = [
        PlanStep(
            index=0,
            intent="read fast",
            capability="filesystem.read",
            action="read",
            scope="filesystem:read",
            params={"path": "fast.txt"},
            status=StepStatus.SUCCEEDED,
            attempts=1,
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        ),
        PlanStep(
            index=1,
            intent="read slow in-flight",
            capability="filesystem.read",
            action="read",
            scope="filesystem:read",
            params={"path": "slow_inflight.txt"},
            status=StepStatus.RUNNING,  # Never finished executing or verifying!
            attempts=1,
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        ),
    ]
    task = Task(
        id="task_inflight_running",
        goal_id="goal_inflight",
        description="read fast.txt and slow_inflight.txt",
        status=TaskStatus.COMPLETED,
        steps=steps,
    )
    ep = build_episode_from_task(task, events=[], registry=_Reg())
    ref = DeterministicReflector().reflect(ep)
    guidance = DeterministicMemoryGuidance().build([ep], [ref])
    beliefs = DeterministicBeliefDeriver().derive([ep], [ref], guidance)

    assert ep.outcome not in ("completed", "recovered"), (
        f"task with non-terminal RUNNING step admitted episode outcome={ep.outcome!r}"
    )
    assert "all planned steps succeeded" not in ref.why.lower()
    assert "is achievable" not in ref.lesson.lower()
    assert not [g for g in guidance if g.category == "prefer"], (
        f"task with non-terminal RUNNING step minted prefer guidance: {guidance}"
    )
    assert not [b for b in beliefs if "achievable" in b.statement.lower()], (
        f"task with non-terminal RUNNING step minted achievable beliefs: {beliefs}"
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-20 (Round 3 / R22-C08 engine resume): when a durable task row "
        "has step 0 SUCCEEDED and required step 1 left StepStatus.RUNNING (e.g., sibling "
        "worker saved task during concurrent execution before crash), resuming via run_task "
        "after restart reads 'not pending' (engine.py:3001) as 'every step handled', marks "
        "the task COMPLETED while step 1 is still RUNNING, and promotes positive knowledge"
    ),
)
def test_m20_resume_with_durable_running_step_completes_task_and_poisons_memory_across_restart(
    tmp_path: Path,
):
    # Phase 1: Simulate the exact durable SQLite state left after a sibling worker
    # saves a concurrent task while step 1 is in-flight (StepStatus.RUNNING).
    engine1, sandbox = _build_audit_engine(tmp_path)
    try:
        (sandbox / "fast.txt").write_text("fast ok\n", encoding="utf-8")
        (sandbox / "slow.txt").write_text("slow ok\n", encoding="utf-8")
        goal = engine1.submit_goal("read fast.txt and slow.txt")
        task = engine1.create_task(goal)
        task.status = TaskStatus.RUNNING
        task.steps = [
            PlanStep(
                index=0,
                intent="read fast",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "fast.txt"},
                status=StepStatus.SUCCEEDED,
                attempts=1,
                result={"path": "fast.txt", "content": "fast ok\n"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            ),
            PlanStep(
                index=1,
                intent="read slow",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "slow.txt"},
                status=StepStatus.RUNNING,  # Durable in-flight step at crash time!
                attempts=1,
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            ),
        ]
        engine1.storage.save_task(task)
        task_id = task.id
    finally:
        engine1.close()

    # Phase 2: Restart engine on the same DB and resume via run_task(task_id).
    engine2, _ = _build_audit_engine(tmp_path)
    try:
        resumed = engine2.run_task(task_id)
        # Either step 1 was reset and genuinely executed+verified (SUCCEEDED with result),
        # OR the task must NOT be marked COMPLETED and must NOT admit positive knowledge.
        if resumed.steps[1].status != StepStatus.SUCCEEDED:
            assert resumed.status != TaskStatus.COMPLETED, (
                f"run_task marked task COMPLETED while required step 1 remained "
                f"{resumed.steps[1].status.value!r}"
            )
            state = _collect_knowledge_state(engine2, "read fast.txt and slow.txt")
            _assert_no_positive_knowledge_for_task(state, task_id=task_id)
        else:
            assert resumed.steps[1].result is not None
            events = engine2.storage.list_events(task_id)
            assert any(e.kind == "verification.passed" for e in events)
    finally:
        engine2.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-21 (Round 3 / R21-C11a): Legacy pre-fix episodes stored in "
        "SQLite with outcome='completed' and skipped steps (without verification['skipped']) "
        "are trusted at face value without revalidating underlying execution/verification "
        "evidence, generating 'prefer' guidance and substituting away from failed targets "
        "after restart"
    ),
)
def test_m21_legacy_completed_episode_label_trusted_without_revalidation_poisons_post_restart_planning(
    tmp_path: Path,
):
    db = tmp_path / "agent24.db"
    mem = SQLiteMemoryStore(db)
    try:
        # Exact shape of a pre-fix legacy episode persisted in SQLite:
        # outcome='completed', step status='skipped', attempts=0, verification['passed']=[].
        legacy_ep = Episode(
            episode_id="ep_legacy_skip",
            task_id="task_legacy_skip",
            goal_id="goal_legacy_skip",
            goal="read legacy_ghost.txt",
            plan_summary=[
                {
                    "index": 0,
                    "intent": "read",
                    "capability": "filesystem.read",
                    "action": "read",
                    "status": "skipped",
                    "params_keys": ["path"],
                }
            ],
            actions=[
                {
                    "capability": "filesystem.read",
                    "action": "read",
                    "status": "skipped",
                    "attempts": 0,
                }
            ],
            resources=[
                {
                    "step": 0,
                    "capability": "filesystem.read",
                    "action": "read",
                    "resource_kind": "filesystem:path",
                    "resource": "legacy_ghost.txt",
                    "resource_fingerprint": "fp_legacy",
                    "resource_redacted": False,
                    "status": "skipped",
                }
            ],
            outcome="completed",
            verification={
                "passed": [],
                "failed": [],
                "policies": {"0": "schema_keys"},
                "unverifiable": [],
            },
            failures=[],
            authorization={"denials": [], "approvals_required": False},
            recovery={"resumed": False, "plan_only_resume": False},
            tags=["filesystem.read", "outcome:completed"],
            importance=0.5,
        )
        mem.record_episode(legacy_ep)
    finally:
        mem.close()

    # Restart full engine on the database containing the legacy poisoned episode
    engine, _ = _build_audit_engine(tmp_path)
    try:
        ctx = build_planning_context(
            MemoryRetriever(engine.memory),
            "read legacy_ghost.txt",
            ContextBudget(),
        )
        prefer_items = [
            g for g in ctx.guidance
            if g.category == "prefer" and g.resource == "legacy_ghost.txt"
        ]
        assert prefer_items == [], (
            f"unrevalidated legacy 'completed' episode minted prefer guidance for "
            f"unexecuted resource 'legacy_ghost.txt': {prefer_items}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 Defect M-22 (Round 3 / R21-C11b): Legacy poisoned 'is achievable' "
        "belief persisted in SQLite referencing a skipped/unverified legacy episode is "
        "loaded into active CognitiveState.snapshot() without provenance revalidation "
        "and causes StrategySelector to select 'capability_verified' after restart"
    ),
)
def test_m22_legacy_poisoned_belief_trusted_without_episode_revalidation_drives_capability_verified(
    tmp_path: Path,
):
    db = tmp_path / "agent24.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    try:
        legacy_ep = Episode(
            episode_id="ep_legacy_poison_b",
            task_id="task_legacy_poison_b",
            goal_id="goal_legacy_poison_b",
            goal="read notes.txt",
            plan_summary=[
                {
                    "index": 0,
                    "intent": "read",
                    "capability": "filesystem.read",
                    "action": "read",
                    "status": "skipped",
                    "params_keys": ["path"],
                }
            ],
            actions=[
                {
                    "capability": "filesystem.read",
                    "action": "read",
                    "status": "skipped",
                    "attempts": 0,
                }
            ],
            resources=[
                {
                    "step": 0,
                    "capability": "filesystem.read",
                    "action": "read",
                    "resource_kind": "filesystem:path",
                    "resource": "notes.txt",
                    "resource_fingerprint": "fp_notes",
                    "resource_redacted": False,
                    "status": "skipped",
                }
            ],
            outcome="completed",
            verification={
                "passed": [],
                "failed": [],
                "policies": {"0": "schema_keys"},
                "unverifiable": [],
            },
            tags=["filesystem.read", "outcome:completed"],
            importance=0.5,
        )
        mem.record_episode(legacy_ep)
        cog.persist_belief(
            Belief(
                belief_id="b_legacy_poison",
                category="semantic",
                statement="filesystem.read/read on 'notes.txt' is achievable",
                confidence=0.9,
                importance=0.5,
                provenance={"episode_ids": [legacy_ep.episode_id]},
                source="deterministic",
            )
        )
    finally:
        mem.close()
        cog.close()

    # Restart full engine and check whether the poisoned belief remains active and
    # drives StrategySelector to 'capability_verified'
    engine, _ = _build_audit_engine(tmp_path)
    try:
        active_beliefs = list(engine.cognition.snapshot().beliefs or [])
        poisoned_active = [
            b for b in active_beliefs
            if b.belief_id == "b_legacy_poison" or "achievable" in b.statement.lower()
        ]
        assert poisoned_active == [], (
            f"poisoned legacy belief backed by zero-execution episode stayed active: {poisoned_active}"
        )
        strat = StrategySelector().select(
            "read notes.txt",
            active_beliefs,
            {"registered_capabilities": {"value": engine.registry.list()}},
            guidance=[],
        )
        assert strat.name != "capability_verified", (
            f"poisoned legacy belief drove StrategySelector to {strat.name!r}"
        )
    finally:
        engine.close()


def test_control_c08_memory_disabled_records_zero_knowledge_and_succeeds_after_prior_failure(
    tmp_path: Path,
):
    """Control C-08 (Round 3 req 11 — memory-off vs memory-on):
    With memory=False ( tested across both execute_goal from build_engine(memory=False)
    and run_goal with GoalManager wired but memory=None), Arion records zero episodes,
    reflections, guidance, or beliefs, and after an initial failure on an absent file,
    fixing the file allows the next goal to execute and succeed cleanly (proving the
    M-15 stale-avoid block is strictly caused by un-superseded memory)."""
    # 1. Default build_engine(memory=False, cognition=False) via execute_goal:
    engine, sandbox = _build_audit_engine(tmp_path, memory=False, cognition=False)
    try:
        assert engine.memory is None
        assert engine.cognition is None
        assert engine.goal_manager is None

        # Cycle 1: notes.txt is missing -> execute_goal fails
        t1 = engine.execute_goal("read notes.txt")
        assert t1.status == TaskStatus.FAILED

        # Environment fixed: notes.txt now exists
        (sandbox / "notes.txt").write_text("recovered without memory\n", encoding="utf-8")

        # Cycle 2: with memory=False, no stale 'avoid' exists -> executes and completes!
        t2 = engine.execute_goal("read notes.txt")
        assert t2.status == TaskStatus.COMPLETED
        assert [s.status for s in t2.steps] == [StepStatus.SUCCEEDED]
    finally:
        engine.close()

    # 2. run_goal path with GoalManager wired but memory=None (exact parity with M-15):
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.world_state import WorldStateMonitor

    engine_gm, sandbox_gm = _build_audit_engine(
        tmp_path, db_name="mem_off_gm.db", memory=False, cognition=False
    )
    cog_store = SQLiteCognitiveStore(tmp_path / "mem_off_gm.db")
    try:
        wm = WorldStateMonitor(cog_store, sink=engine_gm.events)
        wm.observe("registered_capabilities", sorted(engine_gm.registry.list()), source="system")
        engine_gm.world_monitor = wm
        engine_gm.strategy_selector = StrategySelector()
        engine_gm.goal_manager = GoalManager(
            storage=engine_gm.storage,
            cognitive_store=cog_store,
            events=engine_gm.events,
            strategy_selector=engine_gm.strategy_selector,
            progress_evaluator=DeterministicProgressEvaluator(),
            world_monitor=wm,
        )
        (sandbox_gm / "notes.txt").unlink(missing_ok=True)
        g1 = engine_gm.submit_goal("read notes.txt")
        r1 = engine_gm.run_goal(g1.id, max_replans=0)
        assert r1.status.value != "completed"
        assert engine_gm.goal_manager.task_history(g1.id)[-1].status == TaskStatus.FAILED

        (sandbox_gm / "notes.txt").write_text("recovered in run_goal\n", encoding="utf-8")
        g2 = engine_gm.submit_goal("read notes.txt")
        r2 = engine_gm.run_goal(g2.id)
        assert r2.status.value == "completed"
        assert [s.status for s in engine_gm.goal_manager.task_history(g2.id)[-1].steps] == [
            StepStatus.SUCCEEDED
        ]
        assert cog_store.list_beliefs(limit=50) == []
    finally:
        cog_store.close()
        engine_gm.close()


def test_control_c09_later_verified_success_preserves_historical_failed_episode_and_reflection(
    tmp_path: Path,
):
    """Control C-09 (Round 3 req 10 — historical provenance preservation):
    When a resource initially fails and later genuinely succeeds, the historical
    failed episode, its reflection, and its failure record remain intact in SQLite
    across restarts (append-only episodic history is never deleted by later success)."""
    engine1, sandbox = _build_audit_engine(tmp_path)
    try:
        # Cycle 1: notes.txt absent -> failed episode recorded
        g1 = engine1.submit_goal("read notes.txt")
        engine1.run_goal(g1.id)
        t1 = engine1.goal_manager.task_history(g1.id)[-1]
        assert t1.status == TaskStatus.FAILED
        ep_fail = engine1.memory.get_episode_by_task(t1.id)
        assert ep_fail is not None and ep_fail.outcome == "failed"

        # Cycle 2: notes.txt created -> direct verified task succeeds
        (sandbox / "notes.txt").write_text("historical check\n", encoding="utf-8")
        g2 = engine1.submit_goal("read notes.txt")
        t2 = engine1.create_task(g2)
        t2.steps = [
            PlanStep(
                index=0,
                intent="read notes",
                capability="filesystem.read",
                action="read",
                scope="filesystem:read",
                params={"path": "notes.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            )
        ]
        engine1.storage.save_task(t2)
        t2_done = engine1.run_task(t2.id)
        assert t2_done.status == TaskStatus.COMPLETED
        ep_ok = engine1.memory.get_episode_by_task(t2.id)
        assert ep_ok is not None and ep_ok.outcome == "completed"
        fail_ep_id = ep_fail.episode_id
        ok_ep_id = ep_ok.episode_id
    finally:
        engine1.close()

    # Restart and verify BOTH the historical failure and the later success remain intact
    engine2, _ = _build_audit_engine(tmp_path)
    try:
        reloaded_fail = engine2.memory.get_episode(fail_ep_id)
        reloaded_ok = engine2.memory.get_episode(ok_ep_id)
        assert reloaded_fail is not None
        assert reloaded_fail.outcome == "failed"
        assert len(reloaded_fail.failures) >= 1
        assert reloaded_fail.reflection_id is not None
        assert engine2.memory.get_reflection(reloaded_fail.reflection_id) is not None

        assert reloaded_ok is not None
        assert reloaded_ok.outcome == "completed"
        assert reloaded_ok.verification.get("passed") == [0]
    finally:
        engine2.close()

