"""Agent 24 — Round 6 (Issue #79) memory-integrity ordered matrix: polarity,
evidence-kind and cross-goal completion gates.

Issue #79 §2 (P1 — Memory integrity and provenance) asks Agent 24 + Fresh-08 +
Agent 3 to "convert the 14 Fresh-08 findings and Agent 24 MEM-8a..d refinements
into an ordered ordinary-test matrix. Include both positive and negative claim
polarity, fabricated and pruned episode IDs, read-time exception fail-closed,
superseded belief filtering in strategy Rules 2 and 4, cross-goal separation, and
the supported-denial control."

Existing gates already cover most of that matrix (`M-09`, `M-07`, `M-10`, `M-11`,
`M-14`, `P24-13`, `P24-16`..`P24-26`, `R5-CTRL-01`). This module closes the four
remaining gaps so the matrix is complete along two axes the earlier gates left
implicit:

  * **polarity x evidence kind at the write boundary** — an achievability claim
    citing a *failed* episode (`P24-27`, "contradictory evidence") and a failure
    claim citing a *fabricated* episode (`P24-28`) must both be refused, not only
    the permission-polarity/fabricated-id pair already pinned by `P24-26`;
  * **evidence kind at the read boundary** — a permission claim citing an episode
    with no denial (`P24-29`) and a failure claim citing an episode with no
    execution failure (`P24-30`) must stay retired, so an over-permissive
    remediation cannot pass the write gates by checking "the cited id exists".

Plus the two positive controls the Issue #79 matrix requires: cross-goal
separation (`R6-CTRL-01`) and supported-positive promotion to
`capability_verified` (`R6-CTRL-02`).

Convention: controls are ordinary tests and must pass on every tree; defect gates
carry `strict=True` xfail so PR #40 stays green against unfixed `main`, and are
measured with `--runxfail` in clean exports (a strict xfail is never a pass —
Issue #79 §5).
"""

from __future__ import annotations

import copy
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import arion
from arion.bootstrap import build_engine
from arion.cognition.models import Belief
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param
from arion.memory.models import EpisodeFilter
from arion.state.models import PlanStep, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)

POSITIVE_CLAIM = "filesystem.read/read on 'notes.txt' is achievable"
PERMISSION_CLAIM = "filesystem.write/write on 'report.txt' is not permitted by current policy"
FAILURE_CLAIM = "filesystem.read/read on 'missing.txt' failed before (execution)"


class _Planner:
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
                    steps, context.guidance,
                    resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                    action_meta_resolver=lambda c, a: registry.action_spec(c, a),
                    goal_description=goal_description,
                ).transformed
            except TypeError:
                steps = apply_guidance_to_steps(
                    steps, context.guidance,
                    resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                    action_meta_resolver=lambda c, a: registry.action_spec(c, a),
                ).transformed
        return steps

    def required_capabilities(self, goal_description: str) -> set[str]:
        return set(self._required)


def _attest_tree() -> None:
    import os

    expected = os.environ.get("ARION_EXPECT_ROOT")
    if not expected:
        return
    imported = Path(arion.__file__).resolve()
    want = (Path(expected).resolve() / "arion" / "__init__.py")
    assert imported == want, f"foreign-tree import: arion.__file__={imported} != {want}"


def _engine(tmp_path: Path, *, planner: Any | None = None, db_name: str = "r6_agent24.db"):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        tmp_path / db_name, sandbox, planner=planner, memory=True, cognition=True,
        model_config=OFFLINE_MODEL_CONFIG,
    )
    return engine, sandbox


def _read_step(path: str) -> PlanStep:
    return PlanStep(
        index=0, intent=f"read {path}", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        max_attempts=1,
    )


def _run_one(tmp_path: Path, *, path: str, create: bool, db_name: str):
    """Run one read goal; return (episode, engine) with the engine still open."""
    planner = _Planner([_read_step(path)], {"filesystem.read"})
    engine, sandbox = _engine(tmp_path, planner=planner, db_name=db_name)
    if create:
        (sandbox / path).write_text("content\n", encoding="utf-8")
    goal = engine.submit_goal(f"read {path}")
    engine.run_goal(goal.id)
    task = engine.goal_manager.task_history(goal.id)[-1]
    episode = next(e for e in engine.memory.search_episodes(EpisodeFilter(limit=50))
                   if e.task_id == task.id)
    return episode, engine


# ===========================================================================
# CONTROLS (ordinary tests — must pass before and after remediation)
# ===========================================================================


def test_r6_ctrl01_cross_goal_separation_keeps_unrelated_goal_direct(tmp_path: Path):
    """A supported negative belief about `alpha.txt` must not block a goal about
    `beta.txt` (cross-goal separation control for M-14)."""
    _attest_tree()
    episode, engine = _run_one(tmp_path, path="alpha.txt", create=False, db_name="r6_ctrl01.db")
    try:
        assert episode.outcome == "failed", "precondition: alpha.txt read must fail"
        belief = Belief(
            belief_id="belief_r6_alpha_failed",
            category="semantic",
            statement="filesystem.read/read on 'alpha.txt' failed before (execution)",
            confidence=0.9, importance=0.8,
            provenance={"episode_ids": [episode.episode_id]},
            source="deterministic",
        )
        engine.cognition.persist_belief(belief)
        active = [b for b in engine.cognition.snapshot().beliefs if b.belief_id == belief.belief_id]
        assert active, "supported failure belief about alpha.txt was not admitted"

        strategy = StrategySelector().select("inspect 'beta.txt'", active, {}, [], None, None)
        assert strategy.name == "direct", (
            "cross-goal bleed: a belief about 'alpha.txt' influenced a 'beta.txt' goal -> "
            + strategy.name
        )
    finally:
        engine.close()


def test_r6_ctrl02_supported_positive_belief_still_selects_capability_verified(tmp_path: Path):
    """A positive belief backed by a real verified episode must still drive
    `capability_verified` (the fix must not block legitimate positive learning)."""
    _attest_tree()
    episode, engine = _run_one(tmp_path, path="notes.txt", create=True, db_name="r6_ctrl02.db")
    try:
        assert episode.outcome == "completed", (
            f"precondition: verified read must complete, got {episode.outcome!r}"
        )
        belief = Belief(
            belief_id="belief_r6_notes_achievable",
            category="semantic",
            statement=POSITIVE_CLAIM,
            confidence=0.9, importance=0.8,
            provenance={"episode_ids": [episode.episode_id]},
            source="deterministic",
        )
        engine.cognition.persist_belief(belief)
        active = [b for b in engine.cognition.snapshot().beliefs if b.belief_id == belief.belief_id]
        assert active, "supported positive belief was not admitted"

        strategy = StrategySelector().select("inspect 'notes.txt'", active, {}, [], None, None)
        assert strategy.name == "capability_verified", (
            "supported positive belief no longer selects capability_verified -> " + strategy.name
        )
    finally:
        engine.close()


# ===========================================================================
# DEFECT GATES (strict xfail on PR #40; measured with --runxfail)
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-27 (Round 6, Fresh-08 MEM-05 contradictory-evidence limb): an "
        "achievability claim citing a real but FAILED episode is durably admitted; a "
        "presence-only provenance check is not a support check."
    ),
)
def test_p24_27_facade_rejects_achievability_claim_citing_failed_episode(tmp_path: Path):
    _attest_tree()
    episode, engine = _run_one(tmp_path, path="broken.txt", create=False, db_name="r6_p27.db")
    try:
        assert episode.outcome == "failed", "precondition: the cited episode must have failed"
        claim = Belief(
            belief_id="belief_r6_contradictory",
            category="semantic",
            statement="filesystem.read/read on 'broken.txt' is achievable",
            confidence=0.95, importance=0.9,
            provenance={"episode_ids": [episode.episode_id]},
            source="deterministic",
        )
        admitted = False
        try:
            engine.cognition.persist_belief(claim)
            admitted = True
        except ValueError:
            admitted = False
        active = [b.statement for b in engine.cognition.snapshot().beliefs
                  if b.belief_id == "belief_r6_contradictory"]
        assert not admitted and active == [], (
            "achievability claim citing a FAILED episode was admitted "
            f"(returned={admitted}, active={active})"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-28 (Round 6, polarity x fabricated-id matrix): a FAILURE-polarity "
        "claim citing a nonexistent episode is durably admitted at the facade write "
        "boundary (P24-26 pins only the permission polarity)."
    ),
)
def test_p24_28_facade_rejects_failure_claim_with_fabricated_episode(tmp_path: Path):
    _attest_tree()
    engine, _ = _engine(tmp_path, db_name="r6_p28.db")
    try:
        claim = Belief(
            belief_id="belief_r6_forged_failure",
            category="semantic",
            statement=FAILURE_CLAIM,
            confidence=0.95, importance=0.9,
            provenance={"episode_ids": ["ep_r6_fabricated_404"]},
            source="deterministic",
        )
        admitted = False
        try:
            engine.cognition.persist_belief(claim)
            admitted = True
        except ValueError:
            admitted = False
        active = [b.statement for b in engine.cognition.snapshot().beliefs
                  if b.belief_id == "belief_r6_forged_failure"]
        assert not admitted and active == [], (
            "failure-polarity claim with a fabricated episode id was admitted "
            f"(returned={admitted}, active={active})"
        )
    finally:
        engine.close()


# --- read-side evidence-kind guards -----------------------------------------
# These two pin behaviour that the frozen candidate ALREADY has (kind-specific
# revalidation: a permission claim needs a denial, a failure claim needs an
# execution failure). They are non-strict xfail because they fail on `main`,
# the canonical base and the PR #54 branch (no kind-specific read path there):
# non-strict keeps a plain run green on every tree while `--runxfail` measures
# the truth. Their purpose is to stop an over-permissive remediation that only
# checks "the cited episode id exists" — that design admits both claims here.


@pytest.mark.xfail(
    strict=False,
    reason=(
        "Agent 24 P24-29 (Round 6 regression guard): a permission claim citing an "
        "episode with NO denial is already retired on the frozen candidate; this "
        "non-strict gate stops an over-permissive remediation that only checks that "
        "the cited episode id exists."
    ),
)
def test_p24_29_read_boundary_retires_permission_claim_without_denial(tmp_path: Path):
    """`is not permitted by current policy` citing an episode with NO denial must
    be retired at the read boundary."""
    _attest_tree()
    episode, engine = _run_one(tmp_path, path="present.txt", create=True, db_name="r6_p29.db")
    try:
        assert episode.outcome == "completed", "precondition: the cited episode must succeed"
        engine.cognition.cognition.persist_belief(
            Belief(
                belief_id="belief_r6_false_permission",
                category="semantic",
                statement=PERMISSION_CLAIM,
                confidence=0.95, importance=0.9,
                provenance={"episode_ids": [episode.episode_id]},
                source="deterministic",
            )
        )
        admitted = [b for b in engine.cognition.snapshot().beliefs
                    if b.belief_id == "belief_r6_false_permission"]
        assert admitted == [], (
            "read boundary admitted a permission claim whose episode records no denial: "
            f"{[b.statement for b in admitted]}"
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=False,
    reason=(
        "Agent 24 P24-30 (Round 6 regression guard): a failure claim citing an episode "
        "with NO execution failure is already retired on the frozen candidate; this "
        "non-strict gate stops an over-permissive remediation that only checks that "
        "the cited episode id exists."
    ),
)
def test_p24_30_read_boundary_retires_failure_claim_without_execution_failure(tmp_path: Path):
    """`failed before (execution)` citing an episode with NO execution failure must
    be retired at the read boundary."""
    _attest_tree()
    episode, engine = _run_one(tmp_path, path="ok.txt", create=True, db_name="r6_p30.db")
    try:
        assert episode.outcome == "completed", "precondition: the cited episode must succeed"
        engine.cognition.cognition.persist_belief(
            Belief(
                belief_id="belief_r6_false_failure",
                category="semantic",
                statement="filesystem.read/read on 'ok.txt' failed before (execution)",
                confidence=0.95, importance=0.9,
                provenance={"episode_ids": [episode.episode_id]},
                source="deterministic",
            )
        )
        admitted = [b for b in engine.cognition.snapshot().beliefs
                    if b.belief_id == "belief_r6_false_failure"]
        assert admitted == [], (
            "read boundary admitted a failure claim whose episode records no execution "
            f"failure: {[b.statement for b in admitted]}"
        )
    finally:
        engine.close()
