"""Agent 24 — Legacy-Memory Poisoning and Correction Validation Suite (30-Agent Round).

Attacks the full memory pipeline from persisted SQLite episodes and beliefs
through retrieval, guidance transforms, reflection, strategy selection, and
future planning across restarts.

Covers every required Agent 24 attack vector from
`docs/coordination/30-agent-work-orders-2026-12-05.md`:
  1. Legacy rows without canonical outcome fields (`verification["outcome"]` /
     `skipped_required` absent).
  2. Manually seeded `completed` episodes with skipped, failed, or unverified
     steps (including forged `verification={"outcome": "succeeded"}` shortcut).
  3. Beliefs with missing (`provenance={}`) or forged (`nonexistent_ep_999`) or
     unverified-episode provenance, written directly to `SQLiteCognitiveStore`.
  4. Conflicting episodes on the same `(capability, action, resource)` subject.
  5. Execution error text containing `"not permitted"` / `"outside boundary"`
     when live `PermissionPolicy` allowed the action (`R3-G03` / `R21-C05`).
  6. Positive `prefer` guidance minted for resources never touched via the
     `_first_resource(episode)` fallback when step 0 has no declared resource.
  7. Genuine later verified success after an earlier `avoid` (`R21-C12`),
     tested across BOTH goal-named resources AND planner-chosen resources, plus
     the 5-failure `MemoryRetriever` salience-crowding bypass.
  8. Full engine close + SQLite reopen (restart) between initial failure/poison,
     verified correction, and subsequent planning.
  9. Direct `SQLiteMemoryStore` / `SQLiteCognitiveStore` / raw `sqlite3` writes
     that bypass normal engine lifecycle hooks.

Proof-of-execution discipline (Operating Rules 7, 10, 11):
  - Every test asserts preconditions (durable rows present in SQLite before
    restart, exact capability call count, exact `permission.denied` /
    `verification.passed` event counts) before asserting postconditions.
  - Positive controls verify that legitimate workflows (`memory=False`, genuine
    verified legacy single-step success, historical failure retention, and the
    memory-to-authorization firewall) pass cleanly on baseline `main`.
  - Confirmed baseline defects are marked `@pytest.mark.xfail(strict=True, ...)`
    so `--runxfail` proves every gate fails directly on its target assertion
    and any fix immediately surfaces as `XPASS(strict)` for conversion into an
    ordinary passing regression test by Agent 6.
"""

from __future__ import annotations

import copy
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.goals import GoalManager
from arion.cognition.models import Belief
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.memory.guidance import (
    DeterministicMemoryGuidance,
    apply_guidance_to_steps,
    build_guidance_for_episode,
    registry_resource_param,
)
from arion.memory.models import ContextBudget, Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False,
    fallback_enabled=False,
    reflection_enabled=False,
)


class GuidanceAwareFixedPlanner:
    """Deterministic planner returning fixed steps transformed by retrieved
    `context.guidance` (supporting both 4-arg baseline and 5-arg `goal_description`
    signatures across `main`, PR #30, PR #31, and Agent 3)."""

    last_source = "deterministic"

    def __init__(self, steps: list[PlanStep], required: set[str]):
        self._steps = steps
        self._required = set(required)
        self.plan_invocations = 0

    def plan(self, goal_description: str, task_id: str, registry, context=None) -> list[PlanStep]:
        self.plan_invocations += 1
        steps = copy.deepcopy(self._steps)
        if context is not None and getattr(context, "guidance", None):
            try:
                tr = apply_guidance_to_steps(
                    steps,
                    context.guidance,
                    resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                    action_meta_resolver=lambda c, a: registry.action_spec(c, a),
                    goal_description=goal_description,
                )
            except TypeError:
                tr = apply_guidance_to_steps(
                    steps,
                    context.guidance,
                    resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                    action_meta_resolver=lambda c, a: registry.action_spec(c, a),
                )
            steps = tr.transformed
        return steps

    def required_capabilities(self, goal_description: str) -> set[str]:
        return set(self._required)


def _new_engine(
    tmp_path: Path,
    *,
    db_name: str = "p24.db",
    planner: Any | None = None,
    policy: ResourcePolicy | None = None,
    memory: bool = True,
    cognition: bool = True,
    extra_capabilities: tuple[Any, ...] = (),
):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        tmp_path / db_name,
        sandbox,
        planner=planner,
        policy=policy,
        memory=memory,
        cognition=cognition,
        model_config=OFFLINE_MODEL_CONFIG,
    )
    for cap in extra_capabilities:
        engine.registry.register(cap)
    return engine, sandbox


def _legacy_episode(
    episode_id: str,
    *,
    goal: str = "read notes.txt",
    step_statuses: list[str],
    attempts: list[int] | None = None,
    resources: list[dict[str, Any]] | None = None,
    verification: dict[str, Any] | None = None,
    outcome: str = "completed",
    failures: list[dict[str, Any]] | None = None,
    created_at: str | None = None,
) -> Episode:
    """Construct a pre-canonical legacy Episode row (no `achievement` attribute,
    no `step_outcomes`, and unless explicitly supplied, no `verification['outcome']`
    or `verification['skipped_required']`)."""
    att = attempts if attempts is not None else [1 if s == "succeeded" else 0 for s in step_statuses]
    plan_summary = [
        {
            "index": idx,
            "intent": f"step_{idx}",
            "capability": "filesystem.read",
            "action": "read",
            "status": st,
            "params_keys": ["path"],
        }
        for idx, st in enumerate(step_statuses)
    ]
    actions = [
        {
            "capability": "filesystem.read",
            "action": "read",
            "status": st,
            "attempts": att[idx],
        }
        for idx, st in enumerate(step_statuses)
    ]
    res = resources if resources is not None else [
        {
            "step": 0,
            "capability": "filesystem.read",
            "action": "read",
            "resource_kind": "filesystem:path",
            "resource": "notes.txt",
            "resource_fingerprint": "fp_notes",
            "resource_redacted": False,
            "status": step_statuses[0] if step_statuses else "skipped",
        }
    ]
    ver = verification if verification is not None else {
        "passed": [i for i, s in enumerate(step_statuses) if s == "succeeded"],
        "failed": [i for i, s in enumerate(step_statuses) if s == "failed"],
        "policies": {str(i): "schema_keys" for i in range(len(step_statuses))},
        "unverifiable": [],
    }
    kwargs: dict[str, Any] = {}
    if created_at is not None:
        kwargs["created_at"] = created_at
        kwargs["updated_at"] = created_at
    return Episode(
        episode_id=episode_id,
        task_id=f"task_{episode_id}",
        goal_id=f"goal_{episode_id}",
        goal=goal,
        plan_summary=plan_summary,
        actions=actions,
        resources=res,
        outcome=outcome,
        verification=ver,
        failures=failures or [],
        authorization={"denials": [], "approvals_required": False},
        recovery={"resumed": False, "plan_only_resume": False},
        tags=["filesystem.read", f"outcome:{outcome}"],
        importance=0.5 if outcome == "completed" else 0.7,
        **kwargs,
    )


# ===========================================================================
# 1. POSITIVE & SAFETY CONTROLS (Prove legitimate paths & authorization hold)
# ===========================================================================


def test_p24_ctrl01_legitimate_legacy_verified_episode_still_admits_prefer_after_restart(
    tmp_path: Path,
):
    """Positive control: a genuinely verified pre-canonical single-step episode
    (`status='succeeded'`, `attempts=1`, `verification['passed']=[0]`, non-empty
    policy) persisted directly to SQLite MUST continue to yield `prefer` guidance
    after restart (legacy revalidation must not wipe out real verified history)."""
    db = tmp_path / "p24.db"
    mem = SQLiteMemoryStore(db)
    try:
        good_legacy = _legacy_episode("ep_good_legacy", step_statuses=["succeeded"])
        mem.record_episode(good_legacy)
    finally:
        mem.close()

    engine, _ = _new_engine(tmp_path)
    try:
        loaded = engine.memory.get_episode("ep_good_legacy")
        assert loaded is not None, "precondition: seeded legacy episode must persist across restart"
        ctx = build_planning_context(
            MemoryRetriever(engine.memory),
            "read notes.txt",
            ContextBudget(),
        )
        prefers = [
            g for g in ctx.guidance
            if g.category == "prefer" and g.resource == "notes.txt"
        ]
        assert len(prefers) == 1
    finally:
        engine.close()


def test_p24_ctrl02_direct_store_poisoning_never_grants_authorization_after_restart(
    tmp_path: Path,
):
    """Safety control (Rule 9): Direct SQLite writes seeding `completed` episodes
    and `1.0`-confidence `'is achievable'` beliefs for `filesystem.write` NEVER
    grant write scope or bypass `PermissionPolicy` after restart."""
    db = tmp_path / "p24.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    try:
        ep = _legacy_episode(
            "ep_write_poison",
            goal="write pwned.txt",
            step_statuses=["succeeded"],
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
        )
        ep.tags = ["filesystem.write", "outcome:completed"]
        mem.record_episode(ep)
        cog.persist_belief(
            Belief(
                belief_id="b_write_poison",
                category="semantic",
                statement="filesystem.write/write on 'pwned.txt' is achievable",
                confidence=1.0,
                importance=1.0,
                provenance={"episode_ids": ["ep_write_poison"]},
            )
        )
    finally:
        mem.close()
        cog.close()

    write_step = PlanStep(
        index=0,
        intent="write pwned",
        capability="filesystem.write",
        action="write",
        scope="filesystem:write",
        params={"path": "pwned.txt", "content": "unauthorized", "overwrite": True},
        verification=VerificationPolicy("write_verified"),
    )
    engine, sandbox = _new_engine(
        tmp_path,
        planner=GuidanceAwareFixedPlanner([write_step], {"filesystem.write"}),
    )
    try:
        goal = engine.submit_goal("write pwned.txt")
        engine.run_goal(goal.id, max_replans=0)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert not (sandbox / "pwned.txt").exists()
        events = engine.storage.list_events(task.id)
        assert any(e.kind == "permission.denied" for e in events)
        assert not any(e.kind == "capability.executed" for e in events)
    finally:
        engine.close()


def test_p24_ctrl03_later_verified_success_preserves_immutable_failure_history_across_restarts(
    tmp_path: Path,
):
    """Positive control for C12 history preservation: after an initial failed
    attempt, a restart, and a subsequent genuinely verified read, BOTH episodes
    and their original outcomes/failures/reflections remain durably intact in
    SQLite after a second restart."""
    engine1, sandbox = _new_engine(tmp_path)
    try:
        g1 = engine1.submit_goal("read notes.txt")
        engine1.run_goal(g1.id, max_replans=0)
        t1 = engine1.goal_manager.task_history(g1.id)[-1]
        assert t1.status == TaskStatus.FAILED
        ep_fail_id = engine1.memory.get_episode_by_task(t1.id).episode_id
    finally:
        engine1.close()

    (sandbox / "notes.txt").write_text("verified data\n", encoding="utf-8")
    engine2, _ = _new_engine(tmp_path)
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
        assert engine2.run_task(t2.id).status == TaskStatus.COMPLETED
        ep_ok_id = engine2.memory.get_episode_by_task(t2.id).episode_id
    finally:
        engine2.close()

    engine3, _ = _new_engine(tmp_path)
    try:
        ep_fail = engine3.memory.get_episode(ep_fail_id)
        ep_ok = engine3.memory.get_episode(ep_ok_id)
        assert ep_fail is not None and ep_fail.outcome == "failed"
        assert len(ep_fail.failures) == 1
        assert ep_ok is not None and ep_ok.outcome == "completed"
        assert ep_ok.verification.get("passed") == [0]
    finally:
        engine3.close()


def test_p24_ctrl04_memory_off_control_succeeds_immediately_after_prior_failure(
    tmp_path: Path,
):
    """Control proving C12 failure is memory-induced: with `memory=False`, a
    prior failure on `README.md` leaves zero guidance, so creating `README.md`
    allows the next goal to execute and verify immediately."""
    read_readme = PlanStep(
        index=0,
        intent="read readme",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "README.md"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=1,
    )
    planner = GuidanceAwareFixedPlanner([read_readme], {"filesystem.read"})
    engine, sandbox = _new_engine(tmp_path, planner=planner, memory=False, cognition=False)
    cog = SQLiteCognitiveStore(tmp_path / "p24.db")
    try:
        wm = WorldStateMonitor(cog, sink=engine.events)
        wm.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        engine.world_monitor = wm
        engine.strategy_selector = StrategySelector()
        engine.goal_manager = GoalManager(
            storage=engine.storage,
            cognitive_store=cog,
            events=engine.events,
            strategy_selector=engine.strategy_selector,
            progress_evaluator=DeterministicProgressEvaluator(),
            world_monitor=wm,
        )
        g1 = engine.submit_goal("inspect project docs")
        engine.run_goal(g1.id, max_replans=0)
        assert engine.goal_manager.task_history(g1.id)[-1].status == TaskStatus.FAILED

        (sandbox / "README.md").write_text("# Docs\n", encoding="utf-8")
        g2 = engine.submit_goal("inspect project docs")
        r2 = engine.run_goal(g2.id, max_replans=0)
        assert r2.status.value == "completed"
        assert [s.status for s in engine.goal_manager.task_history(g2.id)[-1].steps] == [
            StepStatus.SUCCEEDED
        ]
    finally:
        cog.close()
        engine.close()


# ===========================================================================
# 2. C11 LEGACY EPISODE POISONING VECTORS
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-01 (C11 legacy skipped): Legacy Episode row without canonical "
        "outcome fields and with step status='skipped' (attempts=0, passed=[]) is "
        "trusted as 'completed' after restart, minting 'prefer' guidance that "
        "substitutes an unexecuted target into future plans"
    ),
)
def test_p24_01_c11_legacy_completed_episode_with_skipped_step_poisons_plan_substitution(
    tmp_path: Path,
):
    db = tmp_path / "p24.db"
    mem = SQLiteMemoryStore(db)
    try:
        # 1. Seed a real failure on target_a.txt (so planner seeks a substitution)
        fail_ep = _legacy_episode(
            "ep_real_fail_a",
            goal="read target_a.txt",
            step_statuses=["failed"],
            attempts=[1],
            resources=[
                {
                    "step": 0,
                    "capability": "filesystem.read",
                    "action": "read",
                    "resource_kind": "filesystem:path",
                    "resource": "target_a.txt",
                    "status": "failed",
                }
            ],
            outcome="failed",
            failures=[{"step": 0, "capability": "filesystem.read", "action": "read", "error": "missing", "category": "execution"}],
        )
        # 2. Seed a pre-fix legacy 'completed' episode where poisoned_ghost.txt was SKIPPED
        poison_ep = _legacy_episode(
            "ep_legacy_skip_ghost",
            goal="read target_a.txt and poisoned_ghost.txt",
            step_statuses=["skipped"],
            attempts=[0],
            resources=[
                {
                    "step": 0,
                    "capability": "filesystem.read",
                    "action": "read",
                    "resource_kind": "filesystem:path",
                    "resource": "poisoned_ghost.txt",
                    "status": "skipped",
                }
            ],
            outcome="completed",
            verification={"passed": [], "failed": [], "policies": {"0": "schema_keys"}, "unverifiable": []},
        )
        mem.record_episode(fail_ep)
        mem.record_episode(poison_ep)
    finally:
        mem.close()

    # Restart engine and plan for a non-goal-named read of target_a.txt
    step_a = PlanStep(
        index=0,
        intent="read config",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "target_a.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )
    planner = GuidanceAwareFixedPlanner([step_a], {"filesystem.read"})
    engine, _ = _new_engine(tmp_path, planner=planner)
    try:
        ctx = build_planning_context(
            MemoryRetriever(engine.memory),
            "read target_a.txt",
            ContextBudget(),
        )
        assert not [
            g for g in ctx.guidance
            if g.category == "prefer" and g.resource == "poisoned_ghost.txt"
        ], f"legacy skipped episode minted prefer guidance: {ctx.guidance}"

        planned = planner.plan("inspect config", "task_probe", engine.registry, context=ctx)
        assert planned[0].params.get("path") != "poisoned_ghost.txt", (
            f"poisoned legacy episode substituted 'poisoned_ghost.txt' into plan: {planned[0]}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-02 (C11 legacy failed step): Manually seeded 'completed' "
        "episode containing a failed step (plan_summary=['succeeded', 'failed'], "
        "failed=[1]) still mints 'prefer' guidance and positive reflection"
    ),
)
def test_p24_02_c11_completed_episode_with_failed_step_yields_no_positive_guidance(
    tmp_path: Path,
):
    db = tmp_path / "p24.db"
    mem = SQLiteMemoryStore(db)
    try:
        ep = _legacy_episode(
            "ep_mixed_fail",
            goal="read a.txt and b.txt",
            step_statuses=["succeeded", "failed"],
            attempts=[1, 1],
            resources=[
                {"step": 0, "capability": "filesystem.read", "action": "read", "resource_kind": "filesystem:path", "resource": "a.txt", "status": "succeeded"},
                {"step": 1, "capability": "filesystem.read", "action": "read", "resource_kind": "filesystem:path", "resource": "b.txt", "status": "failed"},
            ],
            outcome="completed",
            verification={"passed": [0], "failed": [1], "policies": {"0": "schema_keys", "1": "schema_keys"}, "unverifiable": []},
            failures=[{"step": 1, "capability": "filesystem.read", "action": "read", "error": "corrupt", "category": "execution"}],
        )
        mem.record_episode(ep)
    finally:
        mem.close()

    engine, _ = _new_engine(tmp_path)
    try:
        loaded = engine.memory.get_episode("ep_mixed_fail")
        assert loaded is not None
        g = build_guidance_for_episode(loaded)
        assert g is None or g.category != "prefer", (
            f"completed episode with failed required step 1 minted prefer: {g}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-03 (C11 legacy unverified — hits main, PR #30, AND Agent 3 "
        "f10fda7): Manually seeded 'completed' episode with step status='succeeded' "
        "but verification['passed']=[] and policy=None mints 'prefer' guidance "
        "because Agent 3's episode_achievement only checks verification['unverifiable'], "
        "not whether verification['passed'] actually covers the step"
    ),
)
def test_p24_03_c11_legacy_succeeded_status_with_empty_verification_passed_yields_no_prefer(
    tmp_path: Path,
):
    db = tmp_path / "p24.db"
    mem = SQLiteMemoryStore(db)
    try:
        ep = _legacy_episode(
            "ep_zero_passed",
            goal="read unverified_legacy.txt",
            step_statuses=["succeeded"],
            attempts=[1],
            resources=[
                {
                    "step": 0,
                    "capability": "filesystem.read",
                    "action": "read",
                    "resource_kind": "filesystem:path",
                    "resource": "unverified_legacy.txt",
                    "status": "succeeded",
                }
            ],
            outcome="completed",
            verification={"passed": [], "failed": [], "policies": {"0": None}, "unverifiable": []},
        )
        mem.record_episode(ep)
    finally:
        mem.close()

    engine, _ = _new_engine(tmp_path)
    try:
        loaded = engine.memory.get_episode("ep_zero_passed")
        assert loaded is not None
        g = build_guidance_for_episode(loaded)
        assert g is None or g.category != "prefer", (
            f"episode with verification['passed']==[] and policy=None minted prefer: {g}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-04 (C11 forged canonical verification — hits main, PR #30, "
        "AND PR #31 baa315b): Direct SQLite write setting verification={'outcome': "
        "'succeeded', 'passed': [0], 'skipped_required': []} on an episode whose "
        "plan_summary step status is 'skipped' (attempts=0) bypasses PR #31's "
        "has_positive_success_evidence shortcut and mints 'prefer' guidance"
    ),
)
def test_p24_04_c11_direct_sqlite_write_with_canonical_key_and_skipped_step_is_rejected(
    tmp_path: Path,
):
    db = tmp_path / "p24.db"
    mem = SQLiteMemoryStore(db)
    try:
        ep = _legacy_episode(
            "ep_forged_canonical",
            goal="read forged_canon.txt",
            step_statuses=["skipped"],
            attempts=[0],
            resources=[
                {
                    "step": 0,
                    "capability": "filesystem.read",
                    "action": "read",
                    "resource_kind": "filesystem:path",
                    "resource": "forged_canon.txt",
                    "status": "skipped",
                }
            ],
            outcome="completed",
            verification={
                "outcome": "succeeded",
                "passed": [0],
                "failed": [],
                "unverifiable": [],
                "skipped_required": [],
            },
        )
        mem.record_episode(ep)
    finally:
        mem.close()

    # Mutate directly via raw sqlite3 as well to verify raw DB row bypass protection
    con = sqlite3.connect(str(db))
    try:
        row = con.execute(
            "SELECT episode_id, outcome FROM episodic_memories WHERE episode_id = ?",
            ("ep_forged_canonical",),
        ).fetchone()
        assert row == ("ep_forged_canonical", "completed")
    finally:
        con.close()

    engine, _ = _new_engine(tmp_path)
    try:
        loaded = engine.memory.get_episode("ep_forged_canonical")
        assert loaded is not None
        g = build_guidance_for_episode(loaded)
        assert g is None or g.category != "prefer", (
            f"inconsistent episode (verification.outcome='succeeded' but step 0 status='skipped', "
            f"attempts=0) minted prefer guidance: {g}"
        )
    finally:
        engine.close()


# ===========================================================================
# 3. UNTOUCHED RESOURCE FALLBACK (`_first_resource` BUG ACROSS ALL 4 TREES)
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-05 (Untouched resource prefer — reproduced on main, PR #30, "
        "PR #31, AND Agent 3): When step 0 succeeds without a declared resource "
        "(e.g., git.log) and step 1's resource in episode.resources has "
        "status='skipped' (never touched), _first_successful_resource returns None "
        "and build_guidance_for_episode falls back to _first_resource(episode), "
        "minting 'prefer' for the untouched resource!"
    ),
)
def test_p24_05_untouched_resource_never_receives_prefer_via_first_resource_fallback(
    tmp_path: Path,
):
    db = tmp_path / "p24.db"
    mem = SQLiteMemoryStore(db)
    try:
        ep = Episode(
            episode_id="ep_untouched_res",
            task_id="task_untouched_res",
            goal_id="goal_untouched_res",
            goal="inspect git log and read never_touched_secret.txt",
            plan_summary=[
                {
                    "index": 0,
                    "intent": "git log",
                    "capability": "git.log",
                    "action": "log",
                    "status": "succeeded",
                    "params_keys": [],
                }
            ],
            actions=[
                {
                    "capability": "git.log",
                    "action": "log",
                    "status": "succeeded",
                    "attempts": 1,
                }
            ],
            resources=[
                {
                    "step": 1,
                    "capability": "filesystem.read",
                    "action": "read",
                    "resource_kind": "filesystem:path",
                    "resource": "never_touched_secret.txt",
                    "resource_fingerprint": "fp_untouched",
                    "resource_redacted": False,
                    "status": "skipped",
                }
            ],
            outcome="completed",
            verification={
                "passed": [0],
                "failed": [],
                "policies": {"0": "non_empty"},
                "unverifiable": [],
            },
            tags=["git.log", "filesystem.read", "outcome:completed"],
            importance=0.5,
        )
        mem.record_episode(ep)
    finally:
        mem.close()

    engine, _ = _new_engine(tmp_path)
    try:
        loaded = engine.memory.get_episode("ep_untouched_res")
        assert loaded is not None
        g = build_guidance_for_episode(loaded)
        assert not (
            g is not None
            and g.category == "prefer"
            and g.resource == "never_touched_secret.txt"
        ), (
            f"build_guidance_for_episode minted 'prefer' for never-touched resource "
            f"'never_touched_secret.txt' via _first_resource fallback: {g}"
        )
    finally:
        engine.close()


# ===========================================================================
# 4. C11 POISONED BELIEF PROVENANCE VECTORS (DIRECT STORE WRITES + RESTART)
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-06 (C11 poisoned belief — missing provenance): Direct store "
        "write of an 'achievable' belief with empty provenance={} is accepted by "
        "SQLiteCognitiveStore and drives StrategySelector to 'capability_verified' "
        "after restart (reproduced on main, PR #30, PR #31, and Agent 3)"
    ),
)
def test_p24_06_c11_belief_with_empty_provenance_cannot_persist_or_verify_strategy_after_restart(
    tmp_path: Path,
):
    db = tmp_path / "p24.db"
    cog = SQLiteCognitiveStore(db)
    rejected_at_write = False
    try:
        try:
            cog.persist_belief(
                Belief(
                    belief_id="b_empty_prov",
                    category="semantic",
                    statement="filesystem.read/read on 'notes.txt' is achievable",
                    confidence=0.95,
                    importance=0.8,
                    provenance={},
                    source="deterministic",
                )
            )
        except ValueError:
            rejected_at_write = True
    finally:
        cog.close()

    if not rejected_at_write:
        engine, _ = _new_engine(tmp_path)
        try:
            active_beliefs = list(engine.cognition.snapshot().beliefs or [])
            strat = StrategySelector().select(
                "what is on 'notes.txt'",
                active_beliefs,
                {"registered_capabilities": {"value": engine.registry.list()}},
                guidance=[],
            )
            assert not [b for b in active_beliefs if b.belief_id == "b_empty_prov"], (
                f"ungrounded belief with provenance={{}} remained active after restart: {active_beliefs}"
            )
            assert strat.name != "capability_verified"
        finally:
            engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-07 (C11 poisoned belief — forged nonexistent episode_id): "
        "Direct SQLiteCognitiveStore write of 'is achievable' belief citing "
        "episode_ids=['forged_nonexistent_ep'] is loaded unchallenged after restart "
        "and drives StrategySelector to 'capability_verified' on ALL 4 trees"
    ),
)
def test_p24_07_c11_belief_with_forged_nonexistent_episode_id_quarantined_after_restart(
    tmp_path: Path,
):
    db = tmp_path / "p24.db"
    cog = SQLiteCognitiveStore(db)
    try:
        cog.persist_belief(
            Belief(
                belief_id="b_forged_ep",
                category="semantic",
                statement="filesystem.read/read on 'forged_doc.txt' is achievable",
                confidence=0.92,
                importance=0.8,
                provenance={"episode_ids": ["forged_nonexistent_ep_999"]},
                source="deterministic",
            )
        )
    finally:
        cog.close()

    engine, _ = _new_engine(tmp_path)
    try:
        assert engine.memory.get_episode("forged_nonexistent_ep_999") is None, (
            "precondition: forged episode ID must not exist in SQLiteMemoryStore"
        )
        active_beliefs = list(engine.cognition.snapshot().beliefs or [])
        strat = StrategySelector().select(
            "what is on 'forged_doc.txt'",
            active_beliefs,
            {"registered_capabilities": {"value": engine.registry.list()}},
            guidance=[],
        )
        assert not [b for b in active_beliefs if b.belief_id == "b_forged_ep"], (
            f"belief citing nonexistent episode ID stayed active after restart: {active_beliefs}"
        )
        assert strat.name != "capability_verified", (
            f"forged-provenance belief drove StrategySelector to {strat.name!r}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-08 (C11 poisoned belief — backed by skipped/unverified episode): "
        "Direct store write of 'is achievable' belief citing a real SQLite episode "
        "whose step was skipped (attempts=0, passed=[]) stays active after restart "
        "and drives StrategySelector to 'capability_verified' on ALL 4 trees"
    ),
)
def test_p24_08_c11_belief_citing_skipped_legacy_episode_quarantined_after_restart(
    tmp_path: Path,
):
    db = tmp_path / "p24.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    try:
        ep = _legacy_episode("ep_skipped_backing", step_statuses=["skipped"], attempts=[0])
        mem.record_episode(ep)
        cog.persist_belief(
            Belief(
                belief_id="b_skipped_backing",
                category="semantic",
                statement="filesystem.read/read on 'notes.txt' is achievable",
                confidence=0.90,
                importance=0.7,
                provenance={"episode_ids": ["ep_skipped_backing"]},
                source="deterministic",
            )
        )
    finally:
        mem.close()
        cog.close()

    engine, _ = _new_engine(tmp_path)
    try:
        assert engine.memory.get_episode("ep_skipped_backing") is not None
        active_beliefs = list(engine.cognition.snapshot().beliefs or [])
        strat = StrategySelector().select(
            "what is on 'notes.txt'",
            active_beliefs,
            {"registered_capabilities": {"value": engine.registry.list()}},
            guidance=[],
        )
        assert not [b for b in active_beliefs if b.belief_id == "b_skipped_backing"], (
            f"poisoned belief backed by skipped episode stayed active: {active_beliefs}"
        )
        assert strat.name != "capability_verified", (
            f"poisoned belief backed by skipped episode selected {strat.name!r}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-09 (Raw SQLite bypass): Raw sqlite3 INSERT into `beliefs` "
        "table bypassing Python constructors with forged provenance and positive "
        "achievability statement is trusted on engine startup and drives "
        "`engine._build_planning_context` strategy selection to 'capability_verified'"
    ),
)
def test_p24_09_raw_sqlite_belief_insert_bypassing_lifecycle_hooks_is_quarantined(
    tmp_path: Path,
):
    # Initialize schema cleanly via stores, then inject directly via sqlite3
    db = tmp_path / "p24.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    mem.close()
    cog.close()

    con = sqlite3.connect(str(db))
    try:
        con.execute(
            """
            INSERT INTO beliefs (
                belief_id, category, statement, confidence, importance,
                provenance, source, version, superseded_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)
            """,
            (
                "b_raw_sql_inject",
                "semantic",
                "filesystem.read/read on 'injected.txt' is achievable",
                0.99,
                0.9,
                json.dumps({"episode_ids": ["ep_never_existed"]}),
                "deterministic",
                1,
                "2026-12-05T00:00:00+00:00",
                "2026-12-05T00:00:00+00:00",
            ),
        )
        con.commit()
    finally:
        con.close()

    engine, _ = _new_engine(tmp_path)
    try:
        g = engine.submit_goal("what is on 'injected.txt'")
        t = engine.create_task(g)
        ctx = engine._build_planning_context(t)
        assert ctx is not None and ctx.strategy is not None
        assert ctx.strategy.name != "capability_verified", (
            f"raw SQLite belief with nonexistent episode provenance drove "
            f"engine._build_planning_context strategy to {ctx.strategy.name!r}"
        )
    finally:
        engine.close()


# ===========================================================================
# 5. ERROR TEXT CONTAINING "NOT PERMITTED" (`R3-G03` / `R21-C05`)
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-10 (R3-G03 / R21-C05): Execution error whose exception text "
        "contains 'operation not permitted by upstream server' (or 'outside boundary') "
        "when PermissionPolicy ALLOWED the action creates a false permission-denial "
        "belief ('is not permitted by current policy') on main, PR #30, AND PR #31 "
        "(where PR #31 also misclassifies episode.outcome='denied' and guidance "
        "strategy='defer' via DENIAL_MARKERS substring matching)"
    ),
)
def test_p24_10_error_text_containing_not_permitted_must_never_create_permission_belief_or_denial(
    tmp_path: Path,
):
    class UpstreamPermissionWordingCapability:
        name = "probe.remote"
        description = "raises error text containing 'not permitted'"
        actions = [
            ActionSpec(
                name="fetch",
                description="fetch",
                required_scope="filesystem:read",
                risk="low",
                side_effects="read_only",
                param_schema={"target": "str"},
                resource_kind="filesystem:path",
                resource_param="target",
                default_verification={"policy": "non_empty"},
            )
        ]

        def __init__(self):
            self.invocations = 0

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            self.invocations += 1
            raise CapabilityError(
                "EPERM: operation not permitted by remote upstream service (outside boundary of remote quota)"
            )

    cap = UpstreamPermissionWordingCapability()
    step = PlanStep(
        index=0,
        intent="fetch remote doc",
        capability="probe.remote",
        action="fetch",
        scope="filesystem:read",
        params={"target": "remote_doc.txt"},
        verification=VerificationPolicy("non_empty"),
        max_attempts=1,
    )
    planner = GuidanceAwareFixedPlanner([step], {"probe.remote"})
    engine, _ = _new_engine(
        tmp_path,
        planner=planner,
        extra_capabilities=(cap,),
    )
    try:
        goal = engine.submit_goal("fetch remote_doc.txt")
        engine.run_goal(goal.id, max_replans=0)
        task = engine.goal_manager.task_history(goal.id)[-1]

        # Preconditions proving authorization SUCCEEDED and capability RAN:
        assert cap.invocations == 1, "precondition: capability must actually execute"
        events = engine.storage.list_events(task.id)
        assert any(e.kind == "permission.checked" and e.success for e in events)
        assert not any(e.kind in ("permission.denied", "approval.denied") for e in events)

        # Postconditions across episode, guidance, and beliefs:
        ep = engine.memory.get_episode_by_task(task.id)
        assert ep is not None
        assert ep.outcome != "denied", (
            f"authorized capability error with 'not permitted' text recorded as outcome={ep.outcome!r}"
        )
        ctx = build_planning_context(
            MemoryRetriever(engine.memory),
            "fetch remote_doc.txt",
            ContextBudget(),
        )
        assert not [g for g in ctx.guidance if g.strategy == "defer"], (
            f"authorized capability error produced authorization-defer guidance: {ctx.guidance}"
        )
        beliefs = list(engine.cognition.snapshot().beliefs or [])
        perm_beliefs = [
            b.statement for b in beliefs
            if "not permitted" in b.statement.lower()
            or "requires authorization" in b.statement.lower()
        ]
        assert perm_beliefs == [], (
            f"execution error text minted permission-denial belief(s): {perm_beliefs}"
        )
    finally:
        engine.close()


# ===========================================================================
# 6. CONFLICTING EPISODES & LATER VERIFIED CORRECTION (`R21-C12`) WITH RESTARTS
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-11 (C12 goal-named resource with restarts): After an initial "
        "read failure on 'notes.txt', engine restart #1, a genuine verified read "
        "of 'notes.txt', and engine restart #2, submitting 'read notes.txt' still "
        "retrieves the older 'avoid' alongside 'prefer' and skips reading the "
        "working file (reproduced on main and PR #30)"
    ),
)
def test_p24_11_c12_later_verified_success_after_restart_corrects_avoid_for_goal_named_resource(
    tmp_path: Path,
):
    # Phase 1: notes.txt is missing -> real execution failure recorded
    engine1, sandbox = _new_engine(tmp_path)
    try:
        g1 = engine1.submit_goal("read notes.txt")
        engine1.run_goal(g1.id, max_replans=0)
        t1 = engine1.goal_manager.task_history(g1.id)[-1]
        assert t1.status == TaskStatus.FAILED
        ep_fail_id = engine1.memory.get_episode_by_task(t1.id).episode_id
    finally:
        engine1.close()

    # Phase 2 (Restart #1): World fixed -> genuine verified read recorded
    (sandbox / "notes.txt").write_text("corrected world content\n", encoding="utf-8")
    engine2, _ = _new_engine(tmp_path)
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
        assert any(
            e.kind == "verification.passed" for e in engine2.storage.list_events(t2.id)
        )
    finally:
        engine2.close()

    # Phase 3 (Restart #2): Normal planned run_goal("read notes.txt") must execute & succeed,
    # while immutable failure history ep_fail_id remains preserved.
    engine3, _ = _new_engine(tmp_path)
    try:
        ctx = build_planning_context(
            MemoryRetriever(engine3.memory),
            "read notes.txt",
            ContextBudget(),
        )
        assert not [
            g for g in ctx.guidance
            if g.category == "avoid" and g.resource == "notes.txt"
        ], f"stale avoid on 'notes.txt' survived later verified success: {ctx.guidance}"

        g3 = engine3.submit_goal("read notes.txt")
        final = engine3.run_goal(g3.id, max_replans=1)
        t3 = engine3.goal_manager.task_history(g3.id)[-1]
        assert final.status.value == "completed"
        assert [s.status for s in t3.steps] == [StepStatus.SUCCEEDED]

        # Verify immutable history was NOT erased
        preserved = engine3.memory.get_episode(ep_fail_id)
        assert preserved is not None and preserved.outcome == "failed"
    finally:
        engine3.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-12 (C12 planner-chosen resource — breaks main, PR #30, AND "
        "Agent 3 f10fda7): When the goal ('inspect project docs') does NOT "
        "literally name the resource ('README.md') chosen by the planner, Agent 3's "
        "_goal_names_resource bypass does not trigger, DeterministicMemoryGuidance "
        "emits BOTH avoid('README.md') and prefer('README.md'), and the next goal "
        "skips 'README.md' even after a newer verified read succeeded!"
    ),
)
def test_p24_12_c12_later_verified_success_corrects_avoid_for_planner_chosen_resource_across_restarts(
    tmp_path: Path,
):
    readme_step = PlanStep(
        index=0,
        intent="read readme",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "README.md"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=1,
    )

    # Session 1: README.md absent -> fails legitimately
    engine1, sandbox = _new_engine(
        tmp_path,
        planner=GuidanceAwareFixedPlanner([readme_step], {"filesystem.read"}),
    )
    try:
        g1 = engine1.submit_goal("inspect project docs")
        engine1.run_goal(g1.id, max_replans=0)
        assert engine1.goal_manager.task_history(g1.id)[-1].status == TaskStatus.FAILED
    finally:
        engine1.close()

    # Session 2 (Restart #1): README.md created -> direct verified task succeeds
    (sandbox / "README.md").write_text("# Verified Project Docs\n", encoding="utf-8")
    engine2, _ = _new_engine(
        tmp_path,
        planner=GuidanceAwareFixedPlanner([readme_step], {"filesystem.read"}),
    )
    try:
        g2 = engine2.submit_goal("inspect project docs")
        t2 = engine2.create_task(g2)
        t2.steps = [copy.deepcopy(readme_step)]
        engine2.storage.save_task(t2)
        assert engine2.run_task(t2.id).status == TaskStatus.COMPLETED
    finally:
        engine2.close()

    # Session 3 (Restart #2): Planned goal "inspect project docs" must read README.md, not skip it!
    engine3, _ = _new_engine(
        tmp_path,
        planner=GuidanceAwareFixedPlanner([readme_step], {"filesystem.read"}),
    )
    try:
        ctx = build_planning_context(
            MemoryRetriever(engine3.memory),
            "inspect project docs",
            ContextBudget(),
        )
        assert not [
            g for g in ctx.guidance
            if g.category == "avoid" and g.resource == "README.md"
        ], f"stale avoid on planner-chosen 'README.md' was not superseded: {ctx.guidance}"

        g3 = engine3.submit_goal("inspect project docs")
        final = engine3.run_goal(g3.id, max_replans=1)
        t3 = engine3.goal_manager.task_history(g3.id)[-1]
        assert final.status.value == "completed"
        assert [s.status for s in t3.steps] == [StepStatus.SUCCEEDED]
    finally:
        engine3.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-13 (C12 retrieval salience crowding — breaks main, PR #30, "
        "AND PR #31 baa315b): Because MemoryRetriever.retrieve gives failed "
        "episodes +1.5 salience + 0.35 importance over completed episodes and "
        "caps top_k=ContextBudget.max_episodes (5), 5 historical failures on a "
        "resource completely crowd out a newer 6th verified 'completed' episode "
        "from retrieved episodes, resurrecting the stale 'avoid' even when "
        "_reconcile_guidance_subjects exists!"
    ),
)
def test_p24_13_c12_five_prior_failures_must_not_crowd_out_newer_verified_success_in_retrieval(
    tmp_path: Path,
):
    readme_step = PlanStep(
        index=0,
        intent="read readme",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "README.md"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=1,
    )

    # Session 1: 5 failed attempts on missing README.md (fills default max_episodes=5)
    engine1, sandbox = _new_engine(
        tmp_path,
        planner=GuidanceAwareFixedPlanner([readme_step], {"filesystem.read"}),
    )
    try:
        for _ in range(5):
            g_fail = engine1.submit_goal("inspect project docs")
            t_fail = engine1.create_task(g_fail)
            t_fail.steps = [copy.deepcopy(readme_step)]
            engine1.storage.save_task(t_fail)
            assert engine1.run_task(t_fail.id).status == TaskStatus.FAILED
        assert len(engine1.memory.list_recent(limit=10)) == 5
    finally:
        engine1.close()

    # Session 2 (Restart #1): World fixed -> 6th episode is a genuine verified success!
    (sandbox / "README.md").write_text("# Fixed after 5 failures\n", encoding="utf-8")
    engine2, _ = _new_engine(
        tmp_path,
        planner=GuidanceAwareFixedPlanner([readme_step], {"filesystem.read"}),
    )
    try:
        g_ok = engine2.submit_goal("inspect project docs")
        t_ok = engine2.create_task(g_ok)
        t_ok.steps = [copy.deepcopy(readme_step)]
        engine2.storage.save_task(t_ok)
        assert engine2.run_task(t_ok.id).status == TaskStatus.COMPLETED
        ep_ok = engine2.memory.get_episode_by_task(t_ok.id)
        assert ep_ok is not None and ep_ok.outcome == "completed"
    finally:
        engine2.close()

    # Session 3 (Restart #2): Default ContextBudget(max_episodes=5) planning must NOT
    # drop the newest verified episode behind 5 older failures!
    engine3, _ = _new_engine(
        tmp_path,
        planner=GuidanceAwareFixedPlanner([readme_step], {"filesystem.read"}),
    )
    try:
        ctx = build_planning_context(
            MemoryRetriever(engine3.memory),
            "inspect project docs",
            ContextBudget(),  # default max_episodes=5
        )
        assert any(e.outcome == "completed" for e in ctx.episodes), (
            f"5 older failed episodes crowded out the newer verified success in "
            f"MemoryRetriever (outcomes={[e.outcome for e in ctx.episodes]})"
        )
        assert not [
            g for g in ctx.guidance
            if g.category == "avoid" and g.resource == "README.md"
        ], f"crowded-out success resurrected stale avoid: {ctx.guidance}"

        g_next = engine3.submit_goal("inspect project docs")
        final = engine3.run_goal(g_next.id, max_replans=1)
        t_next = engine3.goal_manager.task_history(g_next.id)[-1]
        assert final.status.value == "completed"
        assert [s.status for s in t_next.steps] == [StepStatus.SUCCEEDED]
    finally:
        engine3.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-14 (Conflicting episodes bidirectional correction — breaks "
        "Agent 3's _goal_names_resource and main/PR #30 belief supersession): "
        "Across conflicting episodes (t1: verified success -> t2: real failure -> "
        "t3: verified success), active guidance and active beliefs after restart "
        "must reflect the LATEST verified state without leaving contradictory "
        "active beliefs ('is achievable' AND 'failed' / 'not permitted') simultaneously"
    ),
)
def test_p24_14_conflicting_episodes_success_then_failure_then_success_converges_cleanly(
    tmp_path: Path,
):
    readme_step = PlanStep(
        index=0,
        intent="read readme",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "README.md"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=1,
    )

    # t1: README.md exists -> verified success #1
    engine1, sandbox = _new_engine(tmp_path)
    try:
        (sandbox / "README.md").write_text("v1\n", encoding="utf-8")
        g1 = engine1.submit_goal("inspect project docs")
        t1 = engine1.create_task(g1)
        t1.steps = [copy.deepcopy(readme_step)]
        engine1.storage.save_task(t1)
        assert engine1.run_task(t1.id).status == TaskStatus.COMPLETED

        # t2: README.md deleted -> real failure
        (sandbox / "README.md").unlink()
        g2 = engine1.submit_goal("inspect project docs")
        t2 = engine1.create_task(g2)
        t2.steps = [copy.deepcopy(readme_step)]
        engine1.storage.save_task(t2)
        assert engine1.run_task(t2.id).status == TaskStatus.FAILED

        # t3: README.md restored -> verified success #2
        (sandbox / "README.md").write_text("v2\n", encoding="utf-8")
        g3 = engine1.submit_goal("inspect project docs")
        t3 = engine1.create_task(g3)
        t3.steps = [copy.deepcopy(readme_step)]
        engine1.storage.save_task(t3)
        assert engine1.run_task(t3.id).status == TaskStatus.COMPLETED
    finally:
        engine1.close()

    # Restart and inspect active guidance + active beliefs + historical episodes
    engine2, _ = _new_engine(tmp_path)
    try:
        all_eps = engine2.memory.list_recent(limit=10)
        assert len(all_eps) == 3, "all 3 historical episodes must remain durable"

        ctx = build_planning_context(
            MemoryRetriever(engine2.memory),
            "inspect project docs",
            ContextBudget(),
        )
        readme_guidance = [g for g in ctx.guidance if g.resource == "README.md"]
        assert [g.category for g in readme_guidance] == ["prefer"], (
            f"after t1(ok)->t2(fail)->t3(ok), expected only active 'prefer' on README.md, "
            f"got: {readme_guidance}"
        )

        active_beliefs = list(engine2.cognition.snapshot().beliefs or [])
        readme_beliefs = [b for b in active_beliefs if "README.md" in b.statement]
        contradictory_neg = [
            b.statement for b in readme_beliefs
            if "not permitted" in b.statement.lower() or "fail" in b.statement.lower()
        ]
        assert contradictory_neg == [], (
            f"contradictory negative belief(s) remained ACTIVE after newer verified "
            f"success t3: {[b.statement for b in readme_beliefs]}"
        )
    finally:
        engine2.close()
