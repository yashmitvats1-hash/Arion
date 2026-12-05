"""Permanent Round 3 Agent 6 reliability regression tests (positive & negative controls).

Covers the canonical reliability port:
- Agent 3 contract (`arion.state.outcomes`, `arion.memory.promotion`)
- PR #30 `ok=False` verification authority (`F04`) & `work_skipped` goal blocking (`F03`)
- `R3-G03` step-correlated denial provenance (never exception/HTTP wording)
- `R3-G06` / `R22-C08` explicit replay-safety declaration, durable dispatch record,
  `step.recovered` audit event, unknown-capability recovery fencing, non-permissive
  mutation defaults
- `R21-C11` / `R21-C12` legacy episode/belief quarantine & contradiction correction
- Exclusion of non-portable PR #31 artifacts (`arion/state/outcome.py`, identity/initiative)
"""

from __future__ import annotations

import copy
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import (
    ActionSpec,
    CapabilityRegistry,
    is_explicitly_replay_safe,
)
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.models import Belief
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import (
    DeterministicMemoryGuidance,
    build_guidance_for_episode,
    has_positive_success_evidence,
)
from arion.memory.models import Episode
from arion.memory.promotion import (
    classify_guidance,
    contradiction_for,
    episode_achievement,
    episode_has_authorization_denial,
    guard_beliefs,
)
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import AuditEvent, EVENT_KINDS, EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import (
    Achievement,
    GoalStatus,
    PlanStep,
    StepOutcome,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
    new_id,
)
from arion.state.outcomes import (
    classify_verification,
    evaluate_completion,
    step_outcome,
    upstream_error,
)
from arion.state.recovery import RecoveryStatus
from arion.state.store import SQLiteStorage

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)


def _legacy_episode(episode_id: str, statuses: list[str], **verification) -> Episode:
    return Episode(
        episode_id=episode_id,
        goal="read notes.txt",
        task_id=f"task-{episode_id}",
        outcome="completed",
        plan_summary=[
            {
                "index": idx,
                "intent": f"step {idx}",
                "capability": "filesystem.read",
                "action": "read",
                "status": st,
                "params_keys": ["path"],
            }
            for idx, st in enumerate(statuses)
        ],
        resources=[{
            "capability": "filesystem.read",
            "action": "read",
            "resource": "notes.txt",
        }],
        verification=dict(verification),
    )


# ---------------------------------------------------------------------------
# Exclusion of non-portable PR #31 artifacts & non-permissive defaults
# ---------------------------------------------------------------------------


def test_excluded_pr31_artifacts_are_absent():
    repo = Path(__file__).resolve().parent.parent
    assert not (repo / "arion" / "state" / "outcome.py").exists()
    assert not (repo / "arion" / "identity").exists()
    assert not (repo / "arion" / "initiative").exists()
    assert (repo / "arion" / "state" / "outcomes.py").is_file()
    assert (repo / "arion" / "memory" / "promotion.py").is_file()


def test_actionspec_explicit_replay_safety_and_mutating_defaults():
    undeclared_read = ActionSpec(
        name="get", description="get", required_scope="demo:read",
        side_effects="read_only",
    )
    assert is_explicitly_replay_safe(undeclared_read) is False

    partial_read = ActionSpec(
        name="get", description="get", required_scope="demo:read",
        side_effects="read_only", retry_safe=True,
    )
    assert is_explicitly_replay_safe(partial_read) is False

    explicit_read = ActionSpec(
        name="get", description="get", required_scope="demo:read",
        side_effects="read_only", idempotent=True, retry_safe=True,
    )
    assert is_explicitly_replay_safe(explicit_read) is True

    undeclared_mut = ActionSpec(
        name="write", description="write", required_scope="demo:write",
        side_effects="mutating",
    )
    assert undeclared_mut.retry_safe is False
    assert undeclared_mut.idempotent is False
    assert undeclared_mut.reversible is False
    assert is_explicitly_replay_safe(undeclared_mut) is False


# ---------------------------------------------------------------------------
# R21-C07 / outcomes.py: ok=False authority & required vs optional steps
# ---------------------------------------------------------------------------


def test_outcomes_ok_false_and_required_optional_contract():
    bad_ok = PlanStep(
        index=0, intent="fetch", capability="http.get", action="get",
        scope="net:http", result={"ok": False, "status": 200, "body": "err"},
        status=StepStatus.SUCCEEDED,
        verification=VerificationPolicy("http_status_ok"),
    )
    assert upstream_error(bad_ok) is True
    assert step_outcome(bad_ok) == StepOutcome.FAILED

    good_http = PlanStep(
        index=0, intent="fetch", capability="http.get", action="get",
        scope="net:http", result={"ok": True, "status": 200, "body": "hello"},
        status=StepStatus.SUCCEEDED,
        verification=VerificationPolicy("http_status_ok"),
    )
    opt_skipped = PlanStep(
        index=1, intent="opt", capability="filesystem.read", action="read",
        scope="filesystem:read", status=StepStatus.SKIPPED, optional=True,
        outcome=StepOutcome.SKIPPED.value,
    )
    task = Task(id="t1", goal_id="g1", description="fetch", steps=[good_http, opt_skipped])
    verdict = evaluate_completion(task)
    assert verdict.achieved is True
    assert verdict.achievement == Achievement.ACHIEVED
    assert verdict.optional_not_done == [1]

    empty_verdict = evaluate_completion(Task(id="t0", goal_id="g0", description="empty", steps=[]))
    assert empty_verdict.achieved is False
    assert empty_verdict.achievement == Achievement.NOT_ACHIEVED
    assert classify_verification("unknown_policy", True, mutating=False, authority="explicit") == StepOutcome.UNVERIFIABLE


# ---------------------------------------------------------------------------
# R3-G03: denial provenance requires correlated denial event
# ---------------------------------------------------------------------------


def test_denial_provenance_positive_and_negative_controls():
    failed_with_text = PlanStep(
        index=0, intent="call", capability="demo.cap", action="run",
        scope="demo:read", status=StepStatus.FAILED,
        error="upstream service returned: operation not permitted (403)",
    )
    assert step_outcome(failed_with_text, events=[]) == StepOutcome.FAILED

    denied_event = AuditEvent(
        kind="permission.denied", task_id="t1", step_id="step_0",
        success=False, detail={"scope": "demo:read", "reason": "policy deny"},
    )
    assert step_outcome(failed_with_text, events=[denied_event]) == StepOutcome.DENIED

    # Uncorrelated denial on step_1 does NOT make step_0 denied
    other_event = AuditEvent(
        kind="permission.denied", task_id="t1", step_id="step_1",
        success=False, detail={"scope": "demo:read"},
    )
    assert step_outcome(failed_with_text, events=[other_event]) == StepOutcome.FAILED

    # promotion.guard_beliefs blocks a forged "not permitted" belief lacking denial provenance
    no_denial_ep = Episode(
        episode_id="ep_no_denial", goal="g", outcome="failed",
        failures=[{"step": 0, "category": "execution", "error": "not permitted"}],
        authorization={"denials": []},
    )
    assert episode_has_authorization_denial(no_denial_ep) is False
    forged = Belief(
        belief_id="b1", category="semantic",
        statement="demo.cap/run on 'x' is not permitted by current policy",
        provenance={"episode_ids": ["ep_no_denial"]},
    )
    assert guard_beliefs([forged], [no_denial_ep]) == []


# ---------------------------------------------------------------------------
# R3-G06 / R22-C08: dispatch record, step.recovered, unknown cap, fail-closed
# ---------------------------------------------------------------------------


def test_durable_dispatch_record_persisted_before_non_retry_safe_effect(tmp_path):
    observed_status: list[str] = []

    class InspectingNonRetryRead:
        name = "probe.inspect"
        description = "checks durable row inside execute"
        actions = [ActionSpec(
            name="run", description="run", required_scope="demo:read",
            risk="low", side_effects="read_only", idempotent=False, retry_safe=False,
            default_verification={"policy": "non_empty"},
        )]

        def __init__(self, storage: SQLiteStorage, task_id: str) -> None:
            self.storage = storage
            self.task_id = task_id

        def execute(self, action, params):
            loaded = self.storage.load_task(self.task_id)
            observed_status.append(loaded.steps[0].status.value)
            return {"ok": True}

    db = tmp_path / "dispatch.db"
    storage = SQLiteStorage(db)
    reg = CapabilityRegistry()
    planner = DeterministicPlanner()
    engine = ArionEngine(
        storage=storage, registry=reg, planner=planner,
        router=DeterministicRouter(planner),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes={"demo:read"}),
    )
    try:
        goal = engine.submit_goal("inspect dispatch")
        task = engine.create_task(goal)
        task.steps = [PlanStep(
            index=0, intent="run", capability="probe.inspect", action="run",
            scope="demo:read", verification=VerificationPolicy("non_empty"), max_attempts=1,
        )]
        storage.save_task(task)
        reg.register(InspectingNonRetryRead(storage, task.id))
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.COMPLETED
        assert observed_status == ["running"]
    finally:
        engine.close()


def test_dispatch_record_write_failure_blocks_non_retry_safe_execution(tmp_path):
    calls = []

    class NonRetryCap:
        name = "probe.noretry"
        description = "non-retry"
        actions = [ActionSpec(
            name="run", description="run", required_scope="demo:read",
            risk="low", side_effects="read_only", idempotent=False, retry_safe=False,
            default_verification={"policy": "non_empty"},
        )]

        def execute(self, action, params):
            calls.append(1)
            return {"ok": True}

    db = tmp_path / "fail_dispatch.db"
    storage = SQLiteStorage(db)
    reg = CapabilityRegistry()
    reg.register(NonRetryCap())
    planner = DeterministicPlanner()
    engine = ArionEngine(
        storage=storage, registry=reg, planner=planner,
        router=DeterministicRouter(planner),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes={"demo:read"}),
    )
    try:
        goal = engine.submit_goal("fail dispatch")
        task = engine.create_task(goal)
        task.steps = [PlanStep(
            index=0, intent="run", capability="probe.noretry", action="run",
            scope="demo:read", verification=VerificationPolicy("non_empty"), max_attempts=1,
        )]
        storage.save_task(task)
        orig_save = storage.save_task

        def fail_on_running(candidate: Task) -> None:
            if candidate.steps and candidate.steps[0].status == StepStatus.RUNNING:
                raise RuntimeError("disk unavailable")
            orig_save(candidate)

        storage.save_task = fail_on_running
        res = engine.run_task(task.id)
        storage.save_task = orig_save
        assert calls == []
        assert res.status == TaskStatus.FAILED
        assert "durable_dispatch" in {
            e.detail.get("category")
            for e in storage.list_events(task.id)
            if e.kind == "error"
        }
    finally:
        engine.close()


def test_step_recovered_event_for_explicit_retry_vs_unknown_capability(tmp_path):
    assert "step.recovered" in EVENT_KINDS

    class ExplicitSafe:
        name = "probe.safe"
        description = "explicit replay safe"
        actions = [ActionSpec(
            name="get", description="get", required_scope="demo:read",
            risk="low", side_effects="read_only", idempotent=True, retry_safe=True,
            default_verification={"policy": "non_empty"},
        )]

        def __init__(self) -> None:
            self.calls = 0

        def execute(self, action, params):
            self.calls += 1
            return {"ok": True}

    db = tmp_path / "recover.db"
    storage = SQLiteStorage(db)
    reg = CapabilityRegistry()
    safe_cap = ExplicitSafe()
    reg.register(safe_cap)
    planner = DeterministicPlanner()
    engine = ArionEngine(
        storage=storage, registry=reg, planner=planner,
        router=DeterministicRouter(planner),
        events=EventLogger(sinks=[storage]),
        policy=ResourcePolicy(allowed_scopes={"demo:read"}),
    )
    try:
        # Positive control: explicit retry-safe + idempotent + read_only recovers & refunds attempt
        g1 = engine.submit_goal("safe recover")
        t1 = engine.create_task(g1)
        t1.status = TaskStatus.RUNNING
        t1.steps = [PlanStep(
            index=0, intent="get", capability="probe.safe", action="get",
            scope="demo:read", verification=VerificationPolicy("non_empty"),
            status=StepStatus.RUNNING, attempts=1, max_attempts=1,
        )]
        storage.save_task(t1)
        r1 = engine.run_task(t1.id)
        assert r1.status == TaskStatus.COMPLETED
        assert safe_cap.calls == 1
        rec_events_1 = [e for e in storage.list_events(t1.id) if e.kind == "step.recovered"]
        assert len(rec_events_1) == 1
        assert rec_events_1[0].detail["decision"] == "retry"

        # Negative control: unknown capability left RUNNING fences IN_DOUBT + recovery record
        g2 = engine.submit_goal("unknown recover")
        t2 = engine.create_task(g2)
        t2.status = TaskStatus.RUNNING
        t2.steps = [PlanStep(
            index=0, intent="ghost", capability="probe.missing", action="run",
            scope="demo:read", verification=VerificationPolicy("non_empty"),
            status=StepStatus.RUNNING, attempts=1, max_attempts=1,
        )]
        storage.save_task(t2)
        r2 = engine.run_task(t2.id)
        assert r2.status == TaskStatus.FAILED
        assert r2.steps[0].outcome == StepOutcome.IN_DOUBT.value
        rec_events_2 = [e for e in storage.list_events(t2.id) if e.kind == "step.recovered"]
        assert len(rec_events_2) == 1
        assert rec_events_2[0].detail["decision"] == "in_doubt"
        assert any(
            r.task_id == t2.id and r.status == RecoveryStatus.REQUIRED
            for r in engine.recovery_store.list_recoveries()
        )
    finally:
        engine.close()


# ---------------------------------------------------------------------------
# R21-C11 / R21-C12: legacy revalidation, quarantine, contradiction
# ---------------------------------------------------------------------------


def test_legacy_revalidation_and_belief_quarantine(tmp_path):
    bad_skip = _legacy_episode("leg-skip", ["succeeded", "skipped"], passed=[0])
    bad_fail = _legacy_episode("leg-fail", ["succeeded", "failed"], passed=[0], failed=[1])
    bad_empty = _legacy_episode("leg-empty", [], passed=[0])
    good_leg = _legacy_episode("leg-good", ["succeeded"], passed=[0])

    for bad in (bad_skip, bad_fail, bad_empty):
        assert has_positive_success_evidence(bad) is False
        assert episode_achievement(bad) == Achievement.UNVERIFIED
        assert build_guidance_for_episode(bad, None) is None
        assert classify_guidance(bad).allow_positive is False

    assert has_positive_success_evidence(good_leg) is True
    assert episode_achievement(good_leg) == Achievement.ACHIEVED
    assert build_guidance_for_episode(good_leg, None).category == "prefer"

    # Quarantine in CognitiveState.snapshot() and retrieve()
    db = tmp_path / "quarantine.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    mem.record_episode(bad_skip)
    cog.persist_belief(Belief(
        belief_id="b-poison", category="semantic",
        statement="filesystem.read/read on 'notes.txt' is achievable",
        confidence=0.9, importance=0.8,
        provenance={"episode_ids": ["leg-skip"]},
    ))
    state = CognitiveState(mem, cog, DeterministicBeliefDeriver())
    snap = state.snapshot()
    assert snap.beliefs == []
    assert state.retrieve("read notes.txt") == []
    mem.close()
    cog.close()


def test_contradiction_and_later_verified_supersession():
    ach = Belief(
        belief_id="b-old", category="semantic",
        statement="filesystem.read/read on 'notes.txt' is achievable",
        confidence=0.8, importance=0.6,
        provenance={"episode_ids": ["ep-ok"]},
    )
    later_fail = Episode(
        episode_id="ep-fail", goal="read notes.txt", outcome="failed",
        resources=[{"capability": "filesystem.read", "action": "read", "resource": "notes.txt"}],
        failures=[{"step": 0, "category": "execution", "error": "missing"}],
        created_at="2026-03-01T00:00:00+00:00",
    )
    corrected = contradiction_for(ach, [later_fail])
    assert corrected is not None
    assert corrected.confidence < ach.confidence
    assert "ep-fail" in corrected.provenance["episode_ids"]

    older_avoid = _legacy_episode("ep-avoid", ["failed"], passed=[], failed=[0])
    older_avoid.outcome = "failed"
    older_avoid.created_at = "2026-01-01T00:00:00+00:00"
    newer_ok = _legacy_episode("ep-ok2", ["succeeded"], passed=[0])
    newer_ok.created_at = "2026-02-01T00:00:00+00:00"
    entries = DeterministicMemoryGuidance().build([older_avoid, newer_ok], [])
    active = [g for g in entries if g.resource == "notes.txt"]
    assert [g.category for g in active] == ["prefer"]


def test_cognitive_state_contradiction_supersedes_only_on_newer_failure(tmp_path):
    db = tmp_path / "cog_contradict.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    ep_ok = _legacy_episode("ep-ok", ["succeeded"], passed=[0])
    ep_ok.created_at = "2026-02-01T00:00:00+00:00"
    ep_ok.resources = [{
        "capability": "filesystem.read", "action": "read",
        "resource": "notes.txt", "status": "succeeded",
    }]
    mem.record_episode(ep_ok)
    state = CognitiveState(mem, cog, DeterministicBeliefDeriver())
    state.refresh_from_memory(limit=20)
    active_before = cog.list_beliefs()
    assert any("is achievable" in b.statement for b in active_before)

    # An OLDER failure must not supersede the newer verified achievability belief
    ep_old_fail = _legacy_episode("ep-old-fail", ["failed"], passed=[], failed=[0])
    ep_old_fail.outcome = "failed"
    ep_old_fail.created_at = "2026-01-01T00:00:00+00:00"
    ep_old_fail.failures = [{"step": 0, "category": "execution", "error": "missing"}]
    mem.record_episode(ep_old_fail)
    state.refresh_from_memory(limit=20)
    assert any("is achievable" in b.statement for b in cog.list_beliefs())

    # A NEWER failure supersedes the active achievability belief with a lower-conf correction
    ep_new_fail = _legacy_episode("ep-new-fail", ["failed"], passed=[], failed=[0])
    ep_new_fail.outcome = "failed"
    ep_new_fail.created_at = "2026-03-01T00:00:00+00:00"
    ep_new_fail.failures = [{"step": 0, "category": "execution", "error": "missing"}]
    mem.record_episode(ep_new_fail)
    state.refresh_from_memory(limit=20)
    active_after = cog.list_beliefs()
    assert not any("is achievable" in b.statement for b in active_after)
    assert any("failed in the latest attempt" in b.statement for b in active_after)
    mem.close()
    cog.close()


def test_mutation_already_journaled_sets_in_doubt_without_recovery_and_crash_loop_fences(tmp_path):
    # 1. MutationIntentAlreadyJournaled without recovery mechanism sets IN_DOUBT & FAILED
    class MutCap:
        name = "probe.mut"
        description = "mut"
        actions = [ActionSpec(
            name="write", description="write", required_scope="demo:write",
            risk="low", side_effects="mutating", idempotent=False, retry_safe=False,
        )]

        def __init__(self) -> None:
            self.calls = 0

        def execute(self, action, params):
            self.calls += 1
            return {"ok": True}

    db1 = tmp_path / "no_rec.db"
    storage1 = SQLiteStorage(db1)
    reg1 = CapabilityRegistry()
    mut1 = MutCap()
    reg1.register(mut1)
    planner1 = DeterministicPlanner()
    engine1 = ArionEngine(
        storage=storage1, registry=reg1, planner=planner1,
        router=DeterministicRouter(planner1),
        events=EventLogger(sinks=[storage1]),
        policy=ResourcePolicy(allowed_scopes={"demo:write"}),
        recovery_store=None,
    )
    engine1.recovery_store = None
    try:
        g = engine1.submit_goal("mut without rec")
        t = engine1.create_task(g)
        t.steps = [PlanStep(
            index=0, intent="write", capability="probe.mut", action="write",
            scope="demo:write", verification=VerificationPolicy("non_empty"), max_attempts=1,
        )]
        storage1.save_task(t)
        from arion.state.intents import MutationIntent, MutationIntentError
        storage1.record_mutation_intent(MutationIntent(
            intent_id="intent-pre", task_id=t.id, step_index=0, attempt=1,
            capability="probe.mut", action="write", resource=None,
        ))
        res = engine1.run_task(t.id)
        assert mut1.calls == 0
        assert res.status == TaskStatus.FAILED
        assert res.steps[0].outcome == StepOutcome.IN_DOUBT.value
    finally:
        engine1.close()

    # 2. Explicit replay-safe action fenced after repeated crash-recovery requeues
    class ExplicitSafe:
        name = "probe.safe"
        description = "explicit replay safe"
        actions = [ActionSpec(
            name="get", description="get", required_scope="demo:read",
            risk="low", side_effects="read_only", idempotent=True, retry_safe=True,
            default_verification={"policy": "non_empty"},
        )]

        def __init__(self) -> None:
            self.calls = 0

        def execute(self, action, params):
            self.calls += 1
            return {"ok": True}

    db2 = tmp_path / "loop_fence.db"
    storage2 = SQLiteStorage(db2)
    reg2 = CapabilityRegistry()
    safe2 = ExplicitSafe()
    reg2.register(safe2)
    planner2 = DeterministicPlanner()
    engine2 = ArionEngine(
        storage=storage2, registry=reg2, planner=planner2,
        router=DeterministicRouter(planner2),
        events=EventLogger(sinks=[storage2]),
        policy=ResourcePolicy(allowed_scopes={"demo:read"}),
    )
    try:
        g2 = engine2.submit_goal("loop fence")
        t2 = engine2.create_task(g2)
        t2.status = TaskStatus.RUNNING
        t2.steps = [PlanStep(
            index=0, intent="get", capability="probe.safe", action="get",
            scope="demo:read", verification=VerificationPolicy("non_empty"),
            status=StepStatus.RUNNING, attempts=1, max_attempts=3,
            guidance=[
                {"kind": "crash_recovery_requeue", "previous_status": "running", "prior_requeues": 0},
                {"kind": "crash_recovery_requeue", "previous_status": "running", "prior_requeues": 1},
            ],
        )]
        storage2.save_task(t2)
        res2 = engine2.run_task(t2.id)
        assert safe2.calls == 0
        assert res2.status == TaskStatus.FAILED
        assert res2.steps[0].status == StepStatus.FAILED
        assert res2.steps[0].outcome == StepOutcome.IN_DOUBT.value
        assert "crash loop fenced" in (res2.steps[0].error or "")
    finally:
        engine2.close()


def test_optional_step_failure_does_not_erase_required_success(tmp_path):
    class MixedCap:
        name = "probe.mix"
        description = "ok and fail"
        actions = [
            ActionSpec(
                name="ok", description="ok", required_scope="demo:read",
                risk="low", side_effects="read_only", idempotent=True, retry_safe=True,
                default_verification={"policy": "non_empty"},
            ),
            ActionSpec(
                name="fail", description="fail", required_scope="demo:read",
                risk="low", side_effects="read_only", idempotent=True, retry_safe=True,
                default_verification={"policy": "non_empty"},
            ),
        ]

        def execute(self, action, params):
            if action == "fail":
                from arion.capabilities.registry import CapabilityError
                raise CapabilityError("optional failure")
            return {"content": "verified ok"}

    class MixedPlanner:
        def required_capabilities(self, goal_description):
            return {"probe.mix"}

        def plan(self, goal_description, task_id, registry, context=None):
            return [
                PlanStep(
                    index=0, intent="req", capability="probe.mix", action="ok",
                    scope="demo:read", verification=VerificationPolicy("non_empty"),
                    required=True,
                ),
                PlanStep(
                    index=1, intent="opt", capability="probe.mix", action="fail",
                    scope="demo:read", verification=VerificationPolicy("non_empty"),
                    required=False, optional=True, max_attempts=1,
                ),
            ]

    db = tmp_path / "opt_fail.db"
    storage = SQLiteStorage(db)
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    reg = CapabilityRegistry()
    reg.register(MixedCap())
    events = EventLogger(sinks=[storage])
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.strategy import StrategySelector
    from arion.memory.reflector import DeterministicReflector
    gm = GoalManager(
        storage=storage, cognitive_store=cog, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
    )
    engine = ArionEngine(
        storage=storage, registry=reg, planner=MixedPlanner(),
        router=DeterministicRouter(DeterministicPlanner()), events=events,
        policy=ResourcePolicy(allowed_scopes={"demo:read"}),
        memory=mem, reflector=DeterministicReflector(),
        cognition=CognitiveState(mem, cog, DeterministicBeliefDeriver()),
        goal_manager=gm,
    )
    try:
        goal = engine.submit_goal("required ok plus optional fail")
        final_goal = engine.run_goal(goal.id)
        assert final_goal.status == GoalStatus.COMPLETED
        task = gm.task_history(goal.id)[-1]
        assert task.status == TaskStatus.COMPLETED
        assert task.steps[0].status == StepStatus.SUCCEEDED
        assert task.steps[1].status == StepStatus.FAILED
        ep = mem.get_episode_by_task(task.id)
        assert ep is not None and ep.outcome == "completed"
        verdict = evaluate_completion(task, storage.list_events(task.id), reg)
        assert verdict.achieved is True
        assert verdict.optional_not_done == [1]
    finally:
        engine.close()


def test_poisoned_raw_sqlite_and_ungrounded_beliefs_quarantined_everywhere(tmp_path):
    import json
    import sqlite3

    db = tmp_path / "poison_quarantine.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    storage = SQLiteStorage(db)
    reg = CapabilityRegistry()
    from arion.capabilities.filesystem import FilesystemReadCapability
    sb = tmp_path / "sb"
    sb.mkdir()
    reg.register(FilesystemReadCapability(sb))
    events = EventLogger(sinks=[storage])
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.strategy import StrategySelector
    gm = GoalManager(
        storage=storage, cognitive_store=cog, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
    )
    state = CognitiveState(mem, cog, DeterministicBeliefDeriver())
    # 1. Ungrounded provenance={} and forged episode_id are refused on persist_belief
    assert state.persist_belief(Belief(
        belief_id="b-empty", category="semantic",
        statement="filesystem.read/read on 'notes.txt' is achievable",
        confidence=0.95, importance=0.8, provenance={},
    )) is False
    assert state.persist_belief(Belief(
        belief_id="b-forged", category="semantic",
        statement="filesystem.read/read on 'notes.txt' is achievable",
        confidence=0.95, importance=0.8, provenance={"episode_ids": ["missing-ep"]},
    )) is False
    mem.close()
    cog.close()
    storage.close()

    # 2. Direct SQLite injection bypassing CognitiveState is STILL quarantined
    con = sqlite3.connect(str(db))
    con.execute(
        """INSERT INTO beliefs (
            belief_id, category, statement, confidence, importance,
            provenance, source, version, superseded_at, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)""",
        (
            "b-sql", "semantic", "filesystem.read/read on 'injected.txt' is achievable",
            0.99, 0.9, json.dumps({"episode_ids": ["ep_never_existed"]}),
            "deterministic", 1, "2026-12-05T00:00:00+00:00", "2026-12-05T00:00:00+00:00",
        ),
    )
    con.commit()
    con.close()

    engine = build_engine(db, sb)
    try:
        g = engine.submit_goal("what is on 'injected.txt'")
        t = engine.create_task(g)
        ctx = engine._build_planning_context(t)
        assert ctx is not None and ctx.strategy is not None
        assert ctx.strategy.name != "capability_verified"
        assert engine.cognition.snapshot().beliefs == []
    finally:
        engine.close()


def test_cross_batch_belief_correction_and_retrieval_anti_crowding_and_corrupt_row_quarantine(tmp_path):
    from arion.memory.models import ContextBudget, EpisodeFilter
    from arion.memory.reflector import DeterministicReflector
    from arion.memory.retrieval import MemoryRetriever, build_planning_context
    import sqlite3

    db = tmp_path / "mem_r3.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    state = CognitiveState(mem, cog, DeterministicBeliefDeriver())
    reflector = DeterministicReflector()

    # 1. Cross-batch subject-keyed correction (Batch 1 denial -> Batch 2 verified success)
    denied_ep = Episode(
        episode_id="ep-xb-deny", goal="write ledger", outcome="denied",
        task_id="t-xb-deny",
        plan_summary=[{"index": 0, "intent": "write", "capability": "filesystem.write", "action": "write", "status": "denied", "params_keys": ["path"]}],
        resources=[{"step": 0, "capability": "filesystem.write", "action": "write", "resource": "ledger.txt", "status": "denied"}],
        authorization={"denials": [{"scope": "filesystem:write", "resource": "ledger.txt", "reason": "denied"}]},
        tags=["filesystem.write", "outcome:denied"], created_at="2026-01-01T00:00:00+00:00",
    )
    mem.record_episode(denied_ep)
    r1 = reflector.reflect(denied_ep)
    g1 = DeterministicMemoryGuidance().build([denied_ep], [r1])
    state.derive_and_store([denied_ep], [r1], g1)
    assert any("not permitted" in b.statement for b in cog.list_beliefs())

    ok_ep = Episode(
        episode_id="ep-xb-ok", goal="write ledger", outcome="completed",
        task_id="t-xb-ok",
        plan_summary=[{"index": 0, "intent": "write", "capability": "filesystem.write", "action": "write", "status": "succeeded", "params_keys": ["path"]}],
        resources=[{"step": 0, "capability": "filesystem.write", "action": "write", "resource": "ledger.txt", "status": "succeeded"}],
        verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"}, "unverifiable": []},
        tags=["filesystem.write", "outcome:completed"], created_at="2026-02-01T00:00:00+00:00",
    )
    mem.record_episode(ok_ep)
    r2 = reflector.reflect(ok_ep)
    g2 = DeterministicMemoryGuidance().build([ok_ep], [r2])
    state.derive_and_store([ok_ep], [r2], g2)
    active = cog.list_beliefs()
    assert any("is achievable" in b.statement for b in active)
    assert not any("not permitted" in b.statement for b in active)

    # 2. 5 older failures must not crowd out a newer verified success in MemoryRetriever
    for i in range(5):
        mem.record_episode(Episode(
            episode_id=f"ep-fail-{i}", goal="inspect project docs", outcome="failed",
            task_id=f"t-fail-{i}",
            plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read", "action": "read", "status": "failed", "params_keys": ["path"]}],
            resources=[{"step": 0, "capability": "filesystem.read", "action": "read", "resource": "README.md", "status": "failed"}],
            failures=[{"step": 0, "category": "execution", "error": "missing"}],
            tags=["filesystem.read", "outcome:failed"], created_at=f"2026-03-0{i+1}T00:00:00+00:00",
        ))
    ep_newer_ok = Episode(
        episode_id="ep-ok-after-5", goal="inspect project docs", outcome="completed",
        task_id="t-ok-after-5",
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read", "action": "read", "status": "succeeded", "params_keys": ["path"]}],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read", "resource": "README.md", "status": "succeeded"}],
        verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"}, "unverifiable": []},
        tags=["filesystem.read", "outcome:completed"], created_at="2026-04-01T00:00:00+00:00",
    )
    mem.record_episode(ep_newer_ok)
    ctx = build_planning_context(MemoryRetriever(mem), "inspect project docs", ContextBudget())
    assert any(e.episode_id == "ep-ok-after-5" for e in ctx.episodes)

    # 3. Corrupt JSON & unknown outcome rows are quarantined rather than crashing search_episodes
    mem._conn.execute(
        "INSERT INTO episodic_memories (episode_id, task_id, goal_id, goal,"
        " plan_summary, actions, resources, outcome, verification, failures,"
        " authorization, recovery, tags, importance, reflection_id, lifecycle,"
        " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("ep-bad-json", None, None, "bad json", "[]", "[]", "[]",
         "completed", "{}", "[]", "{}", "{}", "{not json", 0.5, None, "recorded",
         "2026-05-01T00:00:00+00:00", "2026-05-01T00:00:00+00:00"),
    )
    mem._conn.execute(
        "INSERT INTO episodic_memories (episode_id, task_id, goal_id, goal,"
        " plan_summary, actions, resources, outcome, verification, failures,"
        " authorization, recovery, tags, importance, reflection_id, lifecycle,"
        " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("ep-bad-out", None, None, "bad out", "[]", "[]", "[]",
         "teleported", "{}", "[]", "{}", "{}", "[]", 0.5, None, "recorded",
         "2026-05-02T00:00:00+00:00", "2026-05-02T00:00:00+00:00"),
    )
    mem._conn.commit()
    rows = mem.search_episodes(EpisodeFilter(limit=50))
    ids = {r.episode_id for r in rows}
    assert "ep-ok-after-5" in ids
    assert "ep-bad-json" not in ids and "ep-bad-out" not in ids
    mem.close()
    cog.close()
