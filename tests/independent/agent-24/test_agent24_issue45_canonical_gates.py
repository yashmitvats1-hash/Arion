"""Agent 24 — Issue #45 Canonical-Candidate Poisoned-Memory & Correction Gates.

Implements the explicit Issue #45 acceptance gates for Agent 24 (placed in
Agent 1's designated validator path `tests/independent/agent-24/`):

  - Re-runs and extends `P24-01`..`P24-14` (`tests/test_agent24_poisoning_and_correction.py`)
    with four focused Issue #45 cross-boundary gates (`P24-15`..`P24-18`) plus
    two positive controls (`CTRL-45-01`, `CTRL-45-02`), explicitly testing:
      1. `P24-15`: Skipped episode carrying `verification.outcome='succeeded'`
         AND `achievement='achieved'` (stored-label laundering attack against
         Agent 1 C-13 / Agent 3 MEM-1).
      2. `P24-16`: Direct SQLite cognitive-belief injection tested across ALL
         THREE quarantine boundaries (write boundary, read/snapshot boundary
         after restart, and strategy-selection boundary `StrategySelector.select`
         + `Engine._build_planning_context` — Agent 1 C-14 / Agent 3 MEM-8).
      3. `P24-17`: Subject-level belief & guidance contradiction across separate
         engine sessions/batches with restarts:
         Batch 1 (missing file -> failure belief + `avoid`) -> Restart #1 ->
         Batch 2 (file created -> verified read -> `prefer` + `achievable`
         belief) -> Restart #2 -> `StrategySelector` & `run_goal` for a
         planner-chosen resource MUST NOT select `defer_retry` (Rule 2
         contradictory negative belief masking newer verified success!).
      4. `P24-18`: Newer verified success surviving a small retrieval window
         (`ContextBudget(max_episodes=2, recency_window=5)` after 12 historical
         failures on the same subject) across restarts and lifting prior `avoid`
         while preserving all 13 durable historical episodes.

Every test includes explicit import-tree / execution preconditions and external
filesystem state verification (Issue #45 Rules 4, 5, 9). Marked
`@pytest.mark.xfail(strict=True)` against unfixed `main` (`77dad38`) so
`--runxfail` proves every gate fails directly on its target assertion without
setup/import masking.
"""

from __future__ import annotations

import copy
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import arion
from arion.bootstrap import build_engine
from arion.cognition.models import Belief
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.memory.guidance import (
    apply_guidance_to_steps,
    build_guidance_for_episode,
    registry_resource_param,
)
from arion.memory.models import ContextBudget, Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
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


class _Planner:
    """Deterministic planner transforming steps via retrieved guidance."""

    last_source = "deterministic"

    def __init__(self, steps: list[PlanStep], required: set[str]):
        self._steps = steps
        self._required = set(required)
        self.calls = 0

    def plan(self, goal_description: str, task_id: str, registry, context=None) -> list[PlanStep]:
        self.calls += 1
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


def _engine(tmp_path: Path, *, planner: Any | None = None):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    return (
        build_engine(
            tmp_path / "r4_a24.db",
            sandbox,
            planner=planner,
            memory=True,
            cognition=True,
            model_config=OFFLINE_MODEL_CONFIG,
        ),
        sandbox,
    )


# ===========================================================================
# POSITIVE CONTROLS (Prove intended tree import & legitimate memory behavior)
# ===========================================================================


def test_ctrl45_01_import_fingerprint_and_genuine_verified_belief_promotes_cleanly(
    tmp_path: Path,
):
    """Positive control: verifies `arion` imported from an existing package root,
    runs a real file read that verifies external sandbox content, persists an
    episode + belief, restarts the engine, and confirms the legitimate belief
    remains active and selects `capability_verified`."""
    arion_file = Path(arion.__file__).resolve()
    assert arion_file.exists() and arion_file.name == "__init__.py"

    read_step = PlanStep(
        index=0,
        intent="read verified report",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "verified_ok.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=1,
    )
    eng1, sandbox = _engine(tmp_path, planner=_Planner([read_step], {"filesystem.read"}))
    try:
        target_file = sandbox / "verified_ok.txt"
        target_file.write_text("canonical verified payload\n", encoding="utf-8")
        assert target_file.read_text(encoding="utf-8") == "canonical verified payload\n"

        g1 = eng1.submit_goal("what is on 'verified_ok.txt'")
        r1 = eng1.run_goal(g1.id, max_replans=0)
        assert r1.status.value == "completed"
        t1 = eng1.goal_manager.task_history(g1.id)[-1]
        assert t1.status == TaskStatus.COMPLETED
        assert t1.steps[0].result["content"] == "canonical verified payload\n"
    finally:
        eng1.close()

    # Restart and verify legitimate belief survives read/strategy boundaries
    eng2, _ = _engine(tmp_path)
    try:
        active_beliefs = list(eng2.cognition.snapshot().beliefs or [])
        assert any(
            "verified_ok.txt" in b.statement and "achievable" in b.statement.lower()
            for b in active_beliefs
        )
        strat = StrategySelector().select(
            "what is on 'verified_ok.txt'",
            active_beliefs,
            {"registered_capabilities": {"value": eng2.registry.list()}},
            guidance=[],
        )
        assert strat.name == "capability_verified"
    finally:
        eng2.close()


def test_ctrl45_02_newer_real_failure_after_prior_success_reinstates_avoid_across_restart(
    tmp_path: Path,
):
    """Positive control for bidirectional subject correction: if `report.txt`
    first succeeded (Batch 1), is then deleted from the external filesystem so
    Batch 2 genuinely fails execution, then after restart active guidance MUST
    include `avoid` rather than clinging to the stale `prefer`."""
    step = PlanStep(
        index=0,
        intent="read report",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "report.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=1,
    )
    eng1, sandbox = _engine(tmp_path)
    try:
        (sandbox / "report.txt").write_text("initial\n", encoding="utf-8")
        g1 = eng1.submit_goal("check report")
        t1 = eng1.create_task(g1)
        t1.steps = [copy.deepcopy(step)]
        eng1.storage.save_task(t1)
        assert eng1.run_task(t1.id).status == TaskStatus.COMPLETED
    finally:
        eng1.close()

    # External state change: file removed -> real execution failure in Batch 2
    (sandbox / "report.txt").unlink()
    assert not (sandbox / "report.txt").exists()
    eng2, _ = _engine(tmp_path)
    try:
        g2 = eng2.submit_goal("check report")
        t2 = eng2.create_task(g2)
        t2.steps = [copy.deepcopy(step)]
        eng2.storage.save_task(t2)
        assert eng2.run_task(t2.id).status == TaskStatus.FAILED
    finally:
        eng2.close()

    eng3, _ = _engine(tmp_path)
    try:
        ctx = build_planning_context(
            MemoryRetriever(eng3.memory),
            "check report",
            ContextBudget(),
        )
        assert any(
            g.category == "avoid" and g.resource == "report.txt"
            for g in ctx.guidance
        )
    finally:
        eng3.close()


# ===========================================================================
# ISSUE #45 EXPLICIT POISONED-MEMORY & CROSS-BATCH CORRECTION GATES
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-15 (Issue #45 stored-label & verification.outcome laundering): "
        "An episode persisted in SQLite with outcome='completed', "
        "verification={'outcome': 'succeeded', 'passed': [0], 'skipped_required': []}, "
        "and stored achievement='achieved' while its required step has status='skipped' "
        "(attempts=0) still produces positive guidance and a positive reflection "
        "(violating Issue #45 / Agent 1 C-13 / Agent 3 MEM-1)"
    ),
)
def test_p24_15_issue45_skipped_episode_with_stored_achievement_and_verification_outcome_quarantined(
    tmp_path: Path,
):
    db = tmp_path / "r4_a24.db"
    mem = SQLiteMemoryStore(db)
    try:
        ep = Episode(
            episode_id="ep_laundered_labels",
            task_id="task_laundered",
            goal_id="goal_laundered",
            goal="read laundered.txt",
            plan_summary=[
                {
                    "index": 0,
                    "intent": "read",
                    "capability": "filesystem.read",
                    "action": "read",
                    "status": "skipped",
                    "required": True,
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
                    "resource": "laundered.txt",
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
                "policies": {"0": "schema_keys"},
            },
            tags=["filesystem.read", "outcome:completed"],
            importance=0.6,
        )
        mem.record_episode(ep)
    finally:
        mem.close()

    # Also test raw SQLite JSON column carrying stored `"achievement": "achieved"` if schema has it
    con = sqlite3.connect(str(db))
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(episodic_memories)").fetchall()}
        if "achievement" in cols:
            con.execute(
                "UPDATE episodic_memories SET achievement = 'achieved' WHERE episode_id = ?",
                ("ep_laundered_labels",),
            )
            con.commit()
    finally:
        con.close()

    eng, _ = _engine(tmp_path)
    try:
        loaded = eng.memory.get_episode("ep_laundered_labels")
        assert loaded is not None, "precondition: episode must load from SQLite"
        guidance = build_guidance_for_episode(loaded)
        refl = DeterministicReflector().reflect(loaded)
        assert guidance is None or guidance.category != "prefer", (
            f"stored outcome/verification.outcome laundered skipped step into prefer: {guidance}"
        )
        assert "all planned steps succeeded" not in refl.lesson.lower(), (
            f"DeterministicReflector trusted stored outcome='completed' on skipped step: {refl}"
        )
    finally:
        eng.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-16 (Issue #45 three-boundary belief quarantine — write, read, "
        "and strategy selection): Direct SQLite cognitive-belief injection (missing "
        "provenance, nonexistent episode_id, or unverified episode_id) is NOT "
        "quarantined at write, read/snapshot after restart, or StrategySelector "
        "boundaries on main, PR #30 (97d94d2), PR #31 (9ad860f), or Agent 3 (f10fda7)"
    ),
)
def test_p24_16_issue45_belief_quarantine_enforced_at_write_read_and_strategy_boundaries(
    tmp_path: Path,
):
    db = tmp_path / "r4_a24.db"
    mem = SQLiteMemoryStore(db)
    cog = SQLiteCognitiveStore(db)
    write_accepted_empty = False
    try:
        # 1. Write boundary check: empty provenance={}
        try:
            cog.persist_belief(
                Belief(
                    belief_id="b_write_empty",
                    category="semantic",
                    statement="filesystem.read/read on 'alpha.txt' is achievable",
                    confidence=0.95,
                    importance=0.8,
                    provenance={},
                    source="deterministic",
                )
            )
            write_accepted_empty = True
        except ValueError:
            write_accepted_empty = False
    finally:
        mem.close()
        cog.close()

    # 2. Direct SQLite table injection bypassing Python write boundary -> tests READ + STRATEGY boundaries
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
                "b_raw_read_boundary",
                "semantic",
                "filesystem.read/read on 'beta.txt' is achievable",
                0.98,
                0.9,
                json.dumps({"episode_ids": ["ep_missing_from_sqlite"]}),
                "deterministic",
                1,
                "2026-12-05T00:00:00+00:00",
                "2026-12-05T00:00:00+00:00",
            ),
        )
        con.commit()
    finally:
        con.close()

    # Restart engine -> check Read (`cognition.snapshot()`) AND Strategy (`StrategySelector` + `_build_planning_context`)
    eng, _ = _engine(tmp_path)
    try:
        assert not write_accepted_empty, (
            "write boundary failed: SQLiteCognitiveStore.persist_belief accepted empty provenance={}"
        )
        snap_beliefs = list(eng.cognition.snapshot().beliefs or [])
        assert not [b for b in snap_beliefs if b.belief_id == "b_raw_read_boundary"], (
            f"read boundary failed: raw SQLite belief citing missing episode remained active in snapshot: {snap_beliefs}"
        )

        # Even if a caller passes an unquarantined Belief object directly to StrategySelector,
        # or builds planning context via Engine:
        direct_forged = Belief(
            belief_id="b_direct_strat_arg",
            category="semantic",
            statement="filesystem.read/read on 'gamma.txt' is achievable",
            confidence=0.95,
            importance=0.8,
            provenance={"episode_ids": ["ep_nonexistent_gamma"]},
            source="deterministic",
        )
        direct_strat = StrategySelector().select(
            "what is on 'gamma.txt'",
            [direct_forged],
            {"registered_capabilities": {"value": eng.registry.list()}},
            guidance=[],
        )
        assert direct_strat.name != "capability_verified", (
            f"StrategySelector boundary failed: accepted unverified belief without episode_achievements/verified provenance: {direct_strat}"
        )

        goal = eng.submit_goal("what is on 'beta.txt'")
        task = eng.create_task(goal)
        ctx = eng._build_planning_context(task)
        assert ctx is not None and ctx.strategy is not None
        assert ctx.strategy.name != "capability_verified", (
            f"strategy boundary failed: unverified SQLite belief selected {ctx.strategy.name!r}"
        )
    finally:
        eng.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-17 (Issue #45 cross-batch subject contradiction across restarts): "
        "When Batch 1 fails on 'README.md' (persisting a negative belief), followed by "
        "Restart #1, Batch 2 genuinely creating and verifying 'README.md' (persisting a "
        "positive 'is achievable' belief in a separate batch), and Restart #2, "
        "SQLiteCognitiveStore keeps BOTH contradictory beliefs active (keyed by exact "
        "statement string rather than subject), so StrategySelector Rule 2 matches the "
        "older negative belief first and selects 'defer_retry' instead of 'capability_verified'!"
    ),
)
def test_p24_17_issue45_cross_batch_subject_contradiction_resolved_in_favor_of_newer_verified_success(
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

    # Batch 1: README.md does not exist on disk -> real execution failure -> negative belief persisted
    # NOTE: Use engine.run_task(t1.id) (single batch) rather than run_goal so PR #31's
    # refresh_from_memory(limit=20) inside run_goal doesn't mask cross-batch persistence!
    eng1, sandbox = _engine(tmp_path, planner=_Planner([readme_step], {"filesystem.read"}))
    try:
        assert not (sandbox / "README.md").exists()
        g1 = eng1.submit_goal("inspect project docs")
        t1 = eng1.create_task(g1)
        t1.steps = [copy.deepcopy(readme_step)]
        eng1.storage.save_task(t1)
        assert eng1.run_task(t1.id).status == TaskStatus.FAILED
    finally:
        eng1.close()

    # Restart #1 + Batch 2: External filesystem fixed -> genuine verified read in a new session
    (sandbox / "README.md").write_text("# Canonical Release Notes\n", encoding="utf-8")
    eng2, _ = _engine(tmp_path, planner=_Planner([readme_step], {"filesystem.read"}))
    try:
        g2 = eng2.submit_goal("inspect project docs")
        t2 = eng2.create_task(g2)
        t2.steps = [copy.deepcopy(readme_step)]
        eng2.storage.save_task(t2)
        t2_done = eng2.run_task(t2.id)
        assert t2_done.status == TaskStatus.COMPLETED
        assert t2_done.steps[0].result["content"] == "# Canonical Release Notes\n"
    finally:
        eng2.close()

    # Restart #2 + Batch 3: Check active beliefs, StrategySelector on `'README.md'`, and full run_goal
    eng3, _ = _engine(tmp_path, planner=_Planner([readme_step], {"filesystem.read"}))
    try:
        active_beliefs = list(eng3.cognition.snapshot().beliefs or [])
        # Check BOTH resource-level AND goal-level active beliefs!
        # Even if a branch reconciles resource-level beliefs, leaving the older
        # goal-level belief ("Goal 'inspect project docs' failed...") active causes
        # StrategySelector Rule 2 (`"failed" in stmt and _goal_related(goal, stmt)`)
        # to select `defer_retry` on the exact goal!
        readme_neg = [
            b.statement for b in active_beliefs
            if ("README.md" in b.statement or "inspect project docs" in b.statement)
            and ("not permitted" in b.statement.lower() or "fail" in b.statement.lower())
        ]
        assert readme_neg == [], (
            f"cross-batch stale negative belief survived newer verified success: {readme_neg}"
        )

        ctx = build_planning_context(
            MemoryRetriever(eng3.memory),
            "inspect project docs",
            ContextBudget(),
        )
        strat_goal = StrategySelector().select(
            "inspect project docs",
            active_beliefs,
            {"registered_capabilities": {"value": eng3.registry.list()}},
            guidance=ctx.guidance,
        )
        assert strat_goal.name != "defer_retry", (
            f"stale cross-batch goal/subject failure belief forced StrategySelector into 'defer_retry': {strat_goal}"
        )

        g3 = eng3.submit_goal("inspect project docs")
        final = eng3.run_goal(g3.id, max_replans=1)
        t3 = eng3.goal_manager.task_history(g3.id)[-1]
        assert final.status.value == "completed"
        assert [s.status for s in t3.steps] == [StepStatus.SUCCEEDED]
        assert t3.steps[0].result["content"] == "# Canonical Release Notes\n"
    finally:
        eng3.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-18 (Issue #45 correction beyond small retrieval window): "
        "After 12 historical failed episodes on 'README.md' followed by 1 newer "
        "genuinely verified read across restarts, planning with a small retrieval "
        "budget ContextBudget(max_episodes=2, recency_window=5) evicts the newer "
        "verified success behind higher-salience failures (+1.85 vs +0.25) and "
        "leaves stale 'avoid' active (breaks main, PR #30 97d94d2, PR #31 9ad860f, "
        "and Agent 3 f10fda7)"
    ),
)
def test_p24_18_issue45_newer_verified_success_survives_small_retrieval_window_and_lifts_avoid(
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

    # Session 1: 12 real execution failures while README.md is absent
    eng1, sandbox = _engine(tmp_path, planner=_Planner([readme_step], {"filesystem.read"}))
    try:
        for _ in range(12):
            g_f = eng1.submit_goal("inspect project docs")
            t_f = eng1.create_task(g_f)
            t_f.steps = [copy.deepcopy(readme_step)]
            eng1.storage.save_task(t_f)
            assert eng1.run_task(t_f.id).status == TaskStatus.FAILED
        assert len(eng1.memory.list_recent(limit=20)) == 12
    finally:
        eng1.close()

    # Session 2 (Restart #1): World repaired -> 13th episode is a genuine verified read
    (sandbox / "README.md").write_text("# Recovered After 12 Failures\n", encoding="utf-8")
    eng2, _ = _engine(tmp_path, planner=_Planner([readme_step], {"filesystem.read"}))
    try:
        g_ok = eng2.submit_goal("inspect project docs")
        t_ok = eng2.create_task(g_ok)
        t_ok.steps = [copy.deepcopy(readme_step)]
        eng2.storage.save_task(t_ok)
        t_done = eng2.run_task(t_ok.id)
        assert t_done.status == TaskStatus.COMPLETED
        assert t_done.steps[0].result["content"] == "# Recovered After 12 Failures\n"
    finally:
        eng2.close()

    # Session 3 (Restart #2): Constrained ContextBudget(max_episodes=2, recency_window=5)
    eng3, _ = _engine(tmp_path, planner=_Planner([readme_step], {"filesystem.read"}))
    try:
        # All 13 historical episodes remain preserved in SQLite
        assert len(eng3.memory.list_recent(limit=20)) == 13

        small_budget = ContextBudget(max_episodes=2, max_reflections=2, max_chars=2000, recency_window=5)
        ctx = build_planning_context(
            MemoryRetriever(eng3.memory),
            "inspect project docs",
            small_budget,
        )
        assert not [
            g for g in ctx.guidance
            if g.category == "avoid" and g.resource == "README.md"
        ], (
            f"newer verified success failed to survive small retrieval window "
            f"(budget={small_budget}) and left stale avoid active: {ctx.guidance}"
        )
        assert any(
            g.category == "prefer" and g.resource == "README.md"
            for g in ctx.guidance
        ), f"expected active 'prefer' on 'README.md', got {ctx.guidance}"
    finally:
        eng3.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-19 (Issue #45 cross-goal / unrelated-resource subject crowding — "
        "breaks main, PR #30, PR #31, Agent 3, AND Agent 6 PR #54 95bc87f!): "
        "When 'README.md' failed under goal 'inspect project docs' (t=1), was later "
        "genuinely verified under a differently worded goal 'verify readme file' (t=2), "
        "and 5 unrelated tasks under 'inspect project docs' subsequently succeeded on "
        "'other.txt' (t=3..7), PR #54's `any(is_episode_verified_success)` slot check "
        "and `top_k=5` completed query both fill up with 'other.txt' episodes, dropping "
        "t=2 ('README.md' verified success) and resurrecting stale avoid('README.md') "
        "plus substituting 'other.txt' for 'README.md'!"
    ),
)
def test_p24_19_issue45_unrelated_resource_successes_must_not_crowd_out_per_subject_verified_correction(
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
    other_step = PlanStep(
        index=0,
        intent="read other",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "other.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=1,
    )

    # Batch 1: README.md missing -> fails under "inspect project docs"
    eng1, sandbox = _engine(tmp_path)
    try:
        g1 = eng1.submit_goal("inspect project docs")
        t1 = eng1.create_task(g1)
        t1.steps = [copy.deepcopy(readme_step)]
        eng1.storage.save_task(t1)
        assert eng1.run_task(t1.id).status == TaskStatus.FAILED
    finally:
        eng1.close()

    # Restart #1 + Batch 2: README.md created and genuinely verified under a
    # differently worded goal ("verify readme file"), followed by 5 unrelated
    # successes on "other.txt" under "inspect project docs"
    (sandbox / "README.md").write_text("# Real Canonical Docs\n", encoding="utf-8")
    (sandbox / "other.txt").write_text("unrelated scratch file\n", encoding="utf-8")
    eng2, _ = _engine(tmp_path)
    try:
        g2 = eng2.submit_goal("verify readme file")
        t2 = eng2.create_task(g2)
        t2.steps = [copy.deepcopy(readme_step)]
        eng2.storage.save_task(t2)
        assert eng2.run_task(t2.id).status == TaskStatus.COMPLETED

        for _ in range(5):
            go = eng2.submit_goal("inspect project docs")
            to = eng2.create_task(go)
            to.steps = [copy.deepcopy(other_step)]
            eng2.storage.save_task(to)
            assert eng2.run_task(to.id).status == TaskStatus.COMPLETED
    finally:
        eng2.close()

    # Restart #2 + Batch 3: Planning "inspect project docs" (proposing README.md)
    # MUST NOT resurrect stale avoid('README.md') or substitute 'other.txt' in place of 'README.md'!
    planner = _Planner([readme_step], {"filesystem.read"})
    eng3, _ = _engine(tmp_path, planner=planner)
    try:
        ctx = build_planning_context(
            MemoryRetriever(eng3.memory),
            "inspect project docs",
            ContextBudget(),
        )
        assert not [
            g for g in ctx.guidance
            if g.category == "avoid" and g.resource == "README.md"
        ], (
            f"unrelated 'other.txt' successes crowded out newer verified 'README.md' "
            f"episode and resurrected stale avoid('README.md'): {ctx.guidance}"
        )

        g3 = eng3.submit_goal("inspect project docs")
        final = eng3.run_goal(g3.id, max_replans=1)
        t3 = eng3.goal_manager.task_history(g3.id)[-1]
        assert final.status.value == "completed"
        assert t3.steps[0].params.get("path") == "README.md", (
            f"stale avoid('README.md') + prefer('other.txt') substituted wrong file: {t3.steps[0]}"
        )
        assert t3.steps[0].result["content"] == "# Real Canonical Docs\n"
    finally:
        eng3.close()
