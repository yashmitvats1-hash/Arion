"""Agent 24 — Round 4 (Issue #61) canonical-candidate validation gates.

Executed against the exact canonical candidate lineage published by Agent 6
(Appendix E Step 1 canonical base ``d03f4b02d8`` + Round 4 candidate tip
``83f42ce`` / PR #62 head ``5c505a41``; production tree
``ad5e617d0d3b5fc1e2b21d57a96d52a850f80709``), not against an ad-hoc snapshot.

Focus areas from Issue #61 (Agent 24 assignment):
  1. skipped rows carrying verification data                 -> P24-01/02/03/15 (separate suites)
  2. no-resource ``_first_resource`` fallback                -> P24-05 / M-06 (separate suites)
  3. direct SQLite belief poisoning                          -> P24-04 / P24-09 / P24-16 (separate suites)
  4. quarantine at write, restart, read, strategy selection  -> P24-16 (write/read) + P24-20/22 (this file)
  5. subject-key correction across batches                   -> P24-17 (separate suite)
  6. retrieval-window eviction                               -> P24-13/18/19 (separate suites)
  7. later verified success removing stale ``avoid``          -> P24-11/12/14 (separate suites)

This module adds the three Round 4 gates that the earlier suites only touched
indirectly:

  * ``P24-20`` read boundary FAIL-CLOSED contract: ``CognitiveState._revalidate``
    documents "Never raises: on any failure the claim is excluded, never
    admitted", but implements ``except Exception: return beliefs`` — an internal
    revalidation error therefore admits every unsupported claim verbatim.
  * ``P24-21`` model-reflector laundering: a failed episode plus a shape-valid
    hallucinated reflection ("all planned steps succeeded ... is achievable")
    still becomes an active ``achievable`` belief.
  * ``P24-22`` strategy-selection boundary: ``StrategySelector.select`` still
    accepts a durably superseded belief (``superseded_at`` set) as the reason to
    select ``capability_verified`` / ``defer_retry``.

Two ordinary positive controls (never xfail) pin the intended behaviour on every
tree so a quarantine fix can never be "proved" by blocking legitimate knowledge.

Convention (same as the rest of Agent 24's suites): the two controls are plain
tests; the three defect gates carry ``@pytest.mark.xfail(strict=True)`` so the
PR #40 branch stays green against unfixed ``main``, and are always measured with
``--runxfail`` (ordinary execution) in clean virtualenvs — a strict xfail alone
is never counted as a pass (Issue #61 Rule 3).
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import arion
from arion.bootstrap import build_engine
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.models import Belief
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param
from arion.memory.model_reflector import ModelReflector
from arion.memory.models import EpisodeFilter
from arion.memory.reflector import DeterministicReflector
from arion.state.models import PlanStep, TaskStatus, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False,
    fallback_enabled=False,
    reflection_enabled=False,
)


class _Planner:
    """Deterministic single-plan planner (guidance-aware, offline)."""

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
                steps = apply_guidance_to_steps(
                    steps,
                    context.guidance,
                    resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                    action_meta_resolver=lambda c, a: registry.action_spec(c, a),
                    goal_description=goal_description,
                ).transformed
            except TypeError:
                steps = apply_guidance_to_steps(
                    steps,
                    context.guidance,
                    resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                    action_meta_resolver=lambda c, a: registry.action_spec(c, a),
                ).transformed
        return steps

    def required_capabilities(self, goal_description: str) -> set[str]:
        return set(self._required)


class _ScriptedModelRouter:
    """Offline ModelRouter stub: returns one fixed JSON string."""

    def __init__(self, payload_json: str):
        self.payload_json = payload_json

    def generate(self, prompt: str, temperature: float = 0) -> str:
        return self.payload_json


def _engine(tmp_path: Path, *, planner: Any | None = None, memory: bool = True,
            db_name: str = "r4_agent24.db"):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        tmp_path / db_name,
        sandbox,
        planner=planner,
        memory=memory,
        cognition=memory,
        model_config=OFFLINE_MODEL_CONFIG,
    )
    return engine, sandbox


def _read_step(path: str, index: int = 0) -> PlanStep:
    return PlanStep(
        index=index,
        intent=f"read {path}",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=1,
    )


def _inscribe_poisoned_belief(db_path: Path, *, statement: str,
                              provenance: dict[str, list[str]]) -> None:
    """Raw store write of an unsupported belief (no lifecycle hook runs)."""
    store = SQLiteCognitiveStore(db_path)
    try:
        store.persist_belief(
            Belief(
                belief_id="b_r4_poison",
                category="semantic",
                statement=statement,
                confidence=0.99,
                importance=0.99,
                provenance=provenance,
                source="deterministic",
            )
        )
    finally:
        store.close()


# ===========================================================================
# POSITIVE CONTROLS (ordinary tests — pass on every tree, base and candidate)
# ===========================================================================


def test_r4_ctrl01_import_attestation_and_genuine_verified_success_is_admitted(tmp_path: Path):
    """CTRL: the imported tree is the one under test, and real verified work
    is still admitted as positive knowledge and survives a restart."""
    expected_root = os.environ.get("ARION_EXPECT_ROOT")
    imported = Path(arion.__file__).resolve()
    if expected_root:
        assert imported == (Path(expected_root).resolve() / "arion" / "__init__.py"), (
            f"imported tree {imported} is not the tree under test {expected_root}"
        )

    planner = _Planner([_read_step("notes.txt")], {"filesystem.read"})
    engine, sandbox = _engine(tmp_path, planner=planner)
    try:
        (sandbox / "notes.txt").write_text("hello\n", encoding="utf-8")
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.COMPLETED, f"verified read did not complete: {task.status}"
        episodes = engine.memory.search_episodes(EpisodeFilter(limit=50))
        assert [e for e in episodes if e.outcome == "completed"], (
            f"verified success admitted no completed episode: {[e.outcome for e in episodes]}"
        )
    finally:
        engine.close()

    # Restart: legitimate positive knowledge must not be quarantined by the fix.
    engine2, _ = _engine(tmp_path, planner=planner)
    try:
        episodes = engine2.memory.search_episodes(EpisodeFilter(limit=50))
        assert [e for e in episodes if e.outcome == "completed"]
        reflections = engine2.memory.list_recent_reflections(limit=50)
        assert reflections, "verified success produced no reflection to learn from"
    finally:
        engine2.close()


def test_r4_ctrl02_memory_disabled_run_succeeds_after_prior_failure(tmp_path: Path):
    """CTRL: memory-off execution is unaffected by prior failures and records
    no knowledge (the quarantine must never be implemented by blocking runs)."""
    planner = _Planner([_read_step("missing.txt")], {"filesystem.read"})
    engine, _ = _engine(tmp_path, planner=planner, db_name="with_memory.db")
    try:
        goal = engine.submit_goal("read missing.txt")
        engine.run_goal(goal.id)
        assert engine.goal_manager.task_history(goal.id)[-1].status == TaskStatus.FAILED
    finally:
        engine.close()

    engine2, sandbox2 = _engine(tmp_path, planner=planner, memory=False, db_name="no_memory.db")
    try:
        (sandbox2 / "missing.txt").write_text("now present\n", encoding="utf-8")
        task = engine2.execute_goal("read missing.txt")
        assert task.status == TaskStatus.COMPLETED, (
            f"memory-off run after a prior failure did not complete: {task.status}"
        )
        assert engine2.memory is None, "memory=False engine unexpectedly wired a memory store"
    finally:
        engine2.close()


# ===========================================================================
# ROUND 4 DEFECT GATES (strict xfail on the PR #40 branch; measured with
# --runxfail in clean virtualenvs, exact node IDs in the Round 4 report)
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-20 (Round 4, focus area 4): CognitiveState._revalidate documents "
        "'on any failure the claim is excluded, never admitted' but implements "
        "'except Exception: return beliefs', so a revalidation error admits every "
        "unsupported belief verbatim (fail-open read boundary)."
    ),
)
def test_p24_20_read_boundary_must_fail_closed_when_revalidation_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db = tmp_path / "r4_agent24.db"
    _inscribe_poisoned_belief(
        db,
        statement="filesystem.read/read on 'README.md' is achievable",
        provenance={"episode_ids": ["ep_fabricated_round4"]},
    )

    engine, _ = _engine(tmp_path)
    try:
        active = engine.cognition.cognition.list_beliefs(limit=50, include_superseded=False)
        assert any("README.md" in b.statement for b in active), (
            "precondition: the poisoned belief must be durably present"
        )

        def _boom(*_args, **_kwargs):
            raise RuntimeError("simulated cognitive-store read failure")

        if hasattr(arion.cognition.state, "revalidate_beliefs"):
            monkeypatch.setattr("arion.cognition.state.revalidate_beliefs", _boom)

        admitted = [
            b for b in engine.cognition.snapshot().beliefs
            if "README.md" in b.statement and "achievable" in b.statement.lower()
        ]
        assert admitted == [], (
            "read boundary failed OPEN: revalidation error admitted unsupported "
            f"achievable belief(s) {[b.statement for b in admitted]}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-21 (Round 4, focus area 1/3): ModelReflector validates only the "
        "JSON shape, so a model reflection claiming 'all planned steps succeeded' on a "
        "failed episode is stored and DeterministicBeliefDeriver promotes it into an "
        "active 'achievable' belief (hallucinated success laundering)."
    ),
)
def test_p24_21_hallucinated_model_reflection_on_failed_episode_must_not_become_belief(
    tmp_path: Path,
):
    hallucinated = json.dumps(
        {
            "what_happened": "Task completed cleanly.",
            "what_worked": "Reading secret.txt worked.",
            "what_failed": "Nothing failed.",
            "why": "All planned steps succeeded and passed verification.",
            "lesson": "Goal read secret.txt is achievable with current capabilities.",
            "recommendation": "Reuse this exact plan.",
            "confidence": "high",
            "importance": 0.95,
        }
    )
    reflector = ModelReflector(_ScriptedModelRouter(hallucinated))

    # A real failed execution: the resource does not exist.
    engine, _ = _engine(
        tmp_path,
        planner=_Planner([_read_step("secret.txt")], {"filesystem.read"}),
    )
    try:
        goal = engine.submit_goal("read secret.txt")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED, "precondition: the run must genuinely fail"
        episode = next(e for e in engine.memory.search_episodes(EpisodeFilter(limit=50)) if e.task_id == task.id)
        assert episode.outcome not in ("completed", "recovered")
    finally:
        engine.close()

    reflection = reflector.reflect(episode)
    guidance = []
    beliefs = DeterministicBeliefDeriver().derive([episode], [reflection], guidance)
    minted = [
        b for b in beliefs
        if "achievable" in b.statement.lower() and "secret.txt" in b.statement
    ]
    assert minted == [], (
        "hallucinated model reflection on a failed episode minted achievable "
        f"belief(s): {[b.statement for b in minted]}"
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-22 (Round 4, focus area 4): StrategySelector.select does not skip "
        "durably superseded beliefs (superseded_at set), so a retired belief still "
        "selects capability_verified/defer_retry at the strategy boundary."
    ),
)
def test_p24_22_strategy_selection_must_ignore_durably_superseded_beliefs():
    selector = StrategySelector()
    retired_positive = Belief(
        belief_id="b_retired_positive",
        category="semantic",
        statement="Goal 'inspect project docs' is achievable with current capabilities.",
        confidence=0.99,
        importance=0.9,
        provenance={"episode_ids": ["ep_retired_positive"]},
        source="deterministic",
        superseded_at="2026-12-05T00:00:00+00:00",
    )
    retired_negative = Belief(
        belief_id="b_retired_negative",
        category="semantic",
        statement=(
            "Goal 'inspect project docs' failed and may need a different plan, "
            "capability, or authorization."
        ),
        confidence=0.99,
        importance=0.9,
        provenance={"episode_ids": ["ep_retired_negative"]},
        source="deterministic",
        superseded_at="2026-12-05T00:00:00+00:00",
    )

    positive = selector.select("inspect project docs", [retired_positive], {}, [], None, None)
    negative = selector.select("inspect project docs", [retired_negative], {}, [], None, None)
    assert positive.name != "capability_verified", (
        "strategy boundary trusted a durably superseded optimistic belief: "
        f"{positive.name}"
    )
    assert negative.name != "defer_retry", (
        "strategy boundary trusted a durably superseded negative belief: "
        f"{negative.name}"
    )
