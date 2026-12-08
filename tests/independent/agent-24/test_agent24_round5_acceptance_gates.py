"""Agent 24 — Round 5 (Issue #78) Phase A acceptance gates: memory-integrity
remediation discriminators for Agent 6.

These gates exist to make two *partial* remediation designs fail loudly, which
Agent 24's Round 4 write-boundary gates (`M-09`, `P24-16`, `P24-22`) did not
distinguish:

  * **`P24-23`** — a store write gate that guards only *positive* achievability
    (as Agent 6's PR #54 branch `3f4c711` does with `is_positive_achievability`)
    still admits forged **negative** polarity claims with `provenance={}`
    ("… is not permitted by current policy", "… failed before (execution)"), and
    those claims then select `defer_retry`. All three polarities must be gated.
  * **`P24-24`** — filtering `superseded_at` only in `StrategySelector` Rule 4
    (PR #54 `3f4c711`) leaves Rule 2 free to select `defer_retry` from a
    durably retired negative belief. Both rules must ignore retired rows.
  * **`P24-25`** — the complementary limb: Rule 4 must not select
    `capability_verified` from a retired optimistic belief.
  * **`P24-26`** — the facade `CognitiveState.persist_belief` must not report a
    durable admission for a polarity claim that cites a **nonexistent** episode
    (fabricated provenance is not "provenance").

`R5-CTRL-01` is the positive control that keeps any such gate honest: a negative
belief backed by a **real recorded denial** on the frozen tree must still be
admitted and must still select `defer_retry`. A remediation that blocks all
negative learning fails this control.

Measured on the frozen validation ref `candidate/reliability-2026-12-05`
(`5c505a413de867d485a53ad8d66da5bd097cb9c2`, `arion` tree
`ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`) with `--runxfail`; the control is a
plain test and the four defect gates are `strict=True` xfail so the PR #40
branch stays green against unfixed `main` (same convention as Agent 24's other
suites; a strict xfail alone is never counted as a pass — Issue #78 §5).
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
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False,
    fallback_enabled=False,
    reflection_enabled=False,
)

POSITIVE_CLAIM = "filesystem.read/read on 'README.md' is achievable"
PERMISSION_CLAIM = (
    "filesystem.write/write on 'report.txt' is not permitted by current policy"
)
FAILURE_CLAIM = "filesystem.read/read on 'missing.txt' failed before (execution)"


class _Planner:
    """Deterministic guidance-aware planner (offline)."""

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


def _engine(tmp_path: Path, *, planner: Any | None = None, policy: Any | None = None,
            db_name: str = "r5_agent24.db"):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        tmp_path / db_name,
        sandbox,
        planner=planner,
        policy=policy,
        memory=True,
        cognition=True,
        model_config=OFFLINE_MODEL_CONFIG,
    )
    return engine, sandbox


def _attest_tree() -> None:
    """Fail loudly if the imported tree is not the tree under test."""
    import os

    expected = os.environ.get("ARION_EXPECT_ROOT")
    if not expected:
        return
    imported = Path(arion.__file__).resolve()
    want = (Path(expected).resolve() / "arion" / "__init__.py")
    assert imported == want, (
        f"foreign-tree import detected: arion.__file__={imported} != {want}"
    )


def _denied_episode(tmp_path: Path):
    """Run one goal whose write step is denied by policy; return (engine, episode)."""
    write_step = PlanStep(
        index=0,
        intent="write report",
        capability="filesystem.write",
        action="write",
        scope="filesystem:write",
        params={"path": "report.txt", "content": "x", "overwrite": True},
        verification=VerificationPolicy("write_verified"),
        max_attempts=1,
    )
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read"},  # filesystem:write stays denied
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine, _ = _engine(
        tmp_path, planner=_Planner([write_step], {"filesystem.write"}), policy=policy
    )
    goal = engine.submit_goal("write report.txt")
    engine.run_goal(goal.id)
    task = engine.goal_manager.task_history(goal.id)[-1]
    episode = next(
        e for e in engine.memory.search_episodes(EpisodeFilter(limit=50)) if e.task_id == task.id
    )
    return engine, episode


# ===========================================================================
# POSITIVE CONTROL (ordinary test — must pass before and after remediation)
# ===========================================================================


def test_r5_ctrl01_supported_denial_belief_is_admitted_and_selects_defer_retry(tmp_path: Path):
    """A negative belief backed by a REAL recorded denial keeps working.

    This is the control that forbids "fix by blocking negative learning":
    the denial provenance below is genuine (it comes from an episode whose
    write step the policy actually denied under scope `filesystem:write`).
    """
    _attest_tree()
    engine, episode = _denied_episode(tmp_path)
    try:
        assert episode.outcome == "denied", (
            f"precondition: expected a denied episode, got outcome={episode.outcome!r}"
        )
        denials = episode.authorization.get("denials") or []
        assert denials, "precondition: the denied episode must carry a denial record"

        claim = Belief(
            belief_id="belief_r5_supported_denial",
            category="semantic",
            statement=PERMISSION_CLAIM,
            confidence=0.9,
            importance=0.8,
            provenance={"episode_ids": [episode.episode_id]},
            source="deterministic",
        )
        engine.cognition.persist_belief(claim)

        active = [
            b for b in engine.cognition.cognition.list_beliefs(limit=50)
            if b.category == "semantic" and "not permitted" in b.statement.lower()
        ]
        assert active, "supported denial belief was not admitted as active knowledge"

        strategy = StrategySelector().select(
            "write 'report.txt'", active, {}, [], None, None
        )
        assert strategy.name == "defer_retry", (
            "supported denial belief no longer selects defer_retry: " + strategy.name
        )
    finally:
        engine.close()


# ===========================================================================
# DEFECT GATES (strict xfail on PR #40; measured with --runxfail)
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-23 (Round 5, Fresh-08 MEM-04 / Agent 3 MEM-8): a store write "
        "gate that guards only positive achievability (PR #54 '3f4c711' style) still "
        "admits forged NEGATIVE polarity claims with provenance={}, which then drive "
        "defer_retry. All three polarities must be gated at the store boundary."
    ),
)
def test_p24_23_store_write_boundary_rejects_every_polarity_with_empty_provenance(
    tmp_path: Path,
):
    _attest_tree()
    store = SQLiteCognitiveStore(tmp_path / "r5_write_gate.db")
    accepted: list[str] = []
    try:
        for idx, statement in enumerate((POSITIVE_CLAIM, PERMISSION_CLAIM, FAILURE_CLAIM)):
            poison = Belief(
                belief_id=f"belief_r5_empty_prov_{idx}",
                category="semantic",
                statement=statement,
                confidence=0.95,
                importance=0.9,
                provenance={},
                source="deterministic",
            )
            try:
                store.persist_belief(poison)
            except ValueError:
                continue
            accepted.append(statement)

        active = [b.statement for b in store.list_beliefs(limit=50)]
        assert accepted == [] and active == [], (
            "store write boundary admitted ungrounded polarity claim(s): "
            f"{accepted or active}"
        )
    finally:
        store.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-24 (Round 5, Fresh-08 MEM-07): StrategySelector Rule 2 does not "
        "skip durably superseded beliefs, so a retired negative belief still selects "
        "defer_retry (PR #54 '3f4c711' guards Rule 4 only)."
    ),
)
def test_p24_24_strategy_rule2_ignores_superseded_negative_belief():
    _attest_tree()
    retired = Belief(
        belief_id="belief_r5_retired_neg",
        category="semantic",
        statement="filesystem.read/read on 'alpha.txt' failed before (execution)",
        confidence=0.95,
        importance=0.9,
        provenance={"episode_ids": ["ep_r5_retired_neg"]},
        source="deterministic",
        superseded_at="2026-12-06T00:00:00+00:00",
    )
    strategy = StrategySelector().select(
        "inspect 'alpha.txt'", [retired], {}, [], None, None
    )
    assert strategy.name != "defer_retry", (
        "Rule 2 trusted a durably superseded negative belief -> " + strategy.name
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-25 (Round 5, Fresh-08 MEM-08): StrategySelector Rule 4 does not "
        "skip durably superseded beliefs, so a retired optimistic belief still selects "
        "capability_verified."
    ),
)
def test_p24_25_strategy_rule4_ignores_superseded_achievable_belief():
    _attest_tree()
    retired = Belief(
        belief_id="belief_r5_retired_pos",
        category="semantic",
        statement=POSITIVE_CLAIM,
        confidence=0.95,
        importance=0.9,
        provenance={"episode_ids": ["ep_r5_retired_pos"]},
        source="deterministic",
        superseded_at="2026-12-06T00:00:00+00:00",
    )
    strategy = StrategySelector().select(
        "inspect 'README.md'", [retired], {}, [], None, None
    )
    assert strategy.name != "capability_verified", (
        "Rule 4 trusted a durably superseded optimistic belief -> " + strategy.name
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Agent 24 P24-26 (Round 5, Fresh-08 MEM-05): CognitiveState.persist_belief "
        "durably admits a polarity claim citing a nonexistent episode id; fabricated "
        "provenance is not provenance."
    ),
)
def test_p24_26_facade_write_boundary_rejects_fabricated_episode_provenance(tmp_path: Path):
    _attest_tree()
    engine, _ = _engine(tmp_path)
    forged = Belief(
        belief_id="belief_r5_forged_episode",
        category="semantic",
        statement=PERMISSION_CLAIM,
        confidence=0.95,
        importance=0.9,
        provenance={"episode_ids": ["ep_r5_does_not_exist_999"]},
        source="deterministic",
    )
    try:
        admitted = False
        try:
            engine.cognition.persist_belief(forged)
            admitted = True
        except ValueError:
            admitted = False
        active = [
            b.statement
            for b in engine.cognition.cognition.list_beliefs(limit=50)
            if b.belief_id == "belief_r5_forged_episode"
        ]
        assert not admitted and active == [], (
            "facade write boundary durably admitted a polarity claim with fabricated "
            f"episode provenance (returned={admitted}, active={active})"
        )
    finally:
        engine.close()
