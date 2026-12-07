"""Fresh-08 — Round 6 (Issue #79) `MEM-8a..d` & `R5-MEM-1` Ordinary-Test Extensions.

Coordinated with:
  - Agent 24 (`PR #40` @ `fc576afcade08df11555ac26462526415e03e4c3`,
    `agent-24-round6-memory-integrity-ordered-matrix.md`, `MEM-8a..d`)
  - Agent 3 (`PR #60` @ `1e7121833ae585055185d6a7ca1859dca3856303`,
    `agent-03-round5-minimal-contract-2026-12-06.md` §2.7 `R5-MEM-1..6`)
  - Agent 4 (`PR #53` @ `71bff5a44878e31b63886f1f1dcb52b41ee4f6d1`)

Purpose (Issue #79 P1 — Memory integrity and provenance):
  Extend Fresh-08's suite into Agent 24's `MEM-8a..d` ordinary-test cells and
  Agent 3's `R5-MEM-1` cross-checks without altering the existing 23 node IDs in
  `test_fresh08_memory_integrity_validation.py`, while preserving zero `xfail`,
  zero `skip`, and parent+child `ARION_EXPECT_ROOT` import attestation:

  Controls & Read-Boundary Anti-Over-Correction Guards (4 — must PASS on frozen
  `5c505a41`, working `81c013cc`, and post-remediation candidate):
    - F08-R6-CTRL-01  Supported real policy-denial belief (`not permitted by
                      current policy` citing a real denied episode) is admitted
                      at write + read (`snapshot()`) and selects `defer_retry`
                      (Agent 24 `R5-CTRL-01`, Agent 3 `R5-MEM-3`).
    - F08-R6-CTRL-02  Cross-goal separation: a supported negative belief on
                      `'alpha.txt'` selects `defer_retry` for `'alpha.txt'` while
                      keeping an unrelated `'beta.txt'` goal on `'direct'`
                      (Agent 24 `R6-CTRL-01`).
    - F08-R6-GUARD-01 `MEM-8c` read guard: permission claim (`not permitted`)
                      citing a real COMPLETED episode with NO denial is retired
                      by `snapshot()` — blocks naive "episode_id exists" fixes
                      (Agent 24 `P24-29` ordinary-test twin).
    - F08-R6-GUARD-02 `MEM-8c` read guard: failure claim (`failed before`)
                      citing a real COMPLETED episode with NO execution failure
                      is retired by `snapshot()` — blocks naive "episode_id
                      exists" fixes (Agent 24 `P24-30` ordinary-test twin).

  `MEM-8a..b` & `R5-MEM-1` Ordinary Defect Gates (5 — FAIL on `5c505a41` and
  `81c013cc`; must PASS after Agent 6 lands P1 memory remediation):
    - F08-MEM-19      `MEM-8a` negative polarities: `SQLiteCognitiveStore.persist_belief`
                      must reject BOTH negative polarities (`is not permitted`,
                      `failed before`) when `provenance={}` (Agent 24 `P24-23`).
    - F08-MEM-20      `MEM-8b` permission × fabricated ID: `CognitiveState.persist_belief`
                      must reject a permission claim citing a nonexistent episode ID
                      (Agent 24 `P24-26`).
    - F08-MEM-21      `MEM-8b` failure × fabricated ID: `CognitiveState.persist_belief`
                      must reject a failure claim citing a nonexistent episode ID
                      (Agent 24 `P24-28`).
    - F08-MEM-22      `MEM-8b` negative polarities × contradictory succeeded episode:
                      `CognitiveState.persist_belief` must reject permission and
                      failure claims citing a real VERIFIED SUCCEEDED episode
                      with zero denials/failures (symmetric twin of `P24-27`).
    - F08-MEM-23      `R5-MEM-1` episode self-consistency cross-checks (`B3`,
                      `B4`, `B10`): a `completed` episode with `passed=[0]` must
                      NOT promote to `prefer` or `is achievable` if `failures`
                      names step `0`, `authorization.denials` names step `0`'s
                      resource/scope, or `verification.outcomes['0'] != 'succeeded'`.
"""

from __future__ import annotations

import copy
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import arion
from arion.bootstrap import build_engine
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.models import Belief
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.models import Episode, EpisodeFilter
from arion.memory.reflector import DeterministicReflector
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, TaskStatus, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False,
    fallback_enabled=False,
    reflection_enabled=False,
)

PERMISSION_CLAIM_REPORT = (
    "filesystem.write/write on 'report.txt' is not permitted by current policy"
)
FAILURE_CLAIM_MISSING = (
    "filesystem.read/read on 'missing.txt' failed before (execution)"
)


def _assert_expected_tree() -> Path:
    actual_file = Path(arion.__file__).resolve()
    actual_root = actual_file.parent.parent
    expected = os.environ.get("ARION_EXPECT_ROOT")
    if expected:
        expected_root = Path(expected).resolve()
        assert actual_root == expected_root, (
            f"foreign-tree import detected: arion.__file__={actual_file} "
            f"(root={actual_root}) != ARION_EXPECT_ROOT={expected_root}"
        )
    return actual_root


class _StaticPlanner:
    last_source = "deterministic"

    def __init__(self, steps: list[PlanStep], required_caps: set[str]):
        self._steps = copy.deepcopy(steps)
        self._required_caps = set(required_caps)

    def plan(self, goal_description: str, task_id: str, registry, context=None) -> list[PlanStep]:
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description: str) -> set[str]:
        return set(self._required_caps)


def _read_step(path: str) -> PlanStep:
    return PlanStep(
        index=0,
        intent=f"read {path}",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": path},
        max_attempts=1,
        verification=VerificationPolicy("schema_keys", {"keys": ["path", "content", "size"]}),
    )


def _write_step(path: str, content: str = "payload") -> PlanStep:
    return PlanStep(
        index=0,
        intent=f"write {path}",
        capability="filesystem.write",
        action="write",
        scope="filesystem:write",
        params={"path": path, "content": content, "overwrite": True},
        max_attempts=1,
        verification=VerificationPolicy("write_verified", {}),
    )


def _run_read_episode(tmp_path: Path, *, filename: str, create_file: bool, db_name: str):
    sandbox = tmp_path / f"sandbox_{db_name}"
    sandbox.mkdir(exist_ok=True)
    if create_file:
        (sandbox / filename).write_text("verified content\n", encoding="utf-8")
    eng = build_engine(
        db_path=tmp_path / db_name,
        sandbox_root=sandbox,
        planner=_StaticPlanner([_read_step(filename)], {"filesystem.read"}),
        model_config=OFFLINE_MODEL_CONFIG,
    )
    t = eng.execute_goal(f"inspect {filename}")
    ep = eng.memory.get_episode_by_task(t.id)
    assert ep is not None
    return t, ep, eng


# ===========================================================================
# CONTROLS & READ-BOUNDARY ANTI-OVER-CORRECTION GUARDS
# ===========================================================================


def test_f08_r6_ctrl01_supported_denial_belief_admitted_and_selects_defer_retry(
    tmp_path: Path,
) -> None:
    """Issue #79 mandatory control (`R5-CTRL-01` / `R5-MEM-3`): real policy denial stays admitted and selects `defer_retry`."""
    _assert_expected_tree()
    sandbox = tmp_path / "sandbox_denial"
    sandbox.mkdir()
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read"},  # filesystem:write denied by live policy
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    eng = build_engine(
        db_path=tmp_path / "ctrl01_denial.db",
        sandbox_root=sandbox,
        planner=_StaticPlanner([_write_step("report.txt")], {"filesystem.write"}),
        policy=policy,
        model_config=OFFLINE_MODEL_CONFIG,
    )
    try:
        goal = eng.submit_goal("write report.txt")
        eng.run_goal(goal.id)
        task = eng.goal_manager.task_history(goal.id)[-1]
        ep = next(
            e for e in eng.memory.search_episodes(EpisodeFilter(limit=50))
            if e.task_id == task.id
        )
        assert ep.outcome == "denied", f"expected denied episode, got {ep.outcome!r}"
        assert ep.authorization.get("denials"), f"expected recorded denial, got {ep.authorization}"

        supported_denial = Belief(
            belief_id="belief_f08_supported_denial",
            category="semantic",
            statement=PERMISSION_CLAIM_REPORT,
            confidence=0.9,
            importance=0.8,
            provenance={"episode_ids": [ep.episode_id]},
            source="deterministic",
        )
        eng.cognition.persist_belief(supported_denial)

        snap_active = [
            b for b in eng.cognition.snapshot().beliefs
            if b.category == "semantic" and "not permitted" in b.statement.lower()
        ]
        assert snap_active, "supported denial belief was rejected or retired by snapshot()"

        strat = StrategySelector().select("write 'report.txt'", snap_active, {}, [])
        assert strat.name == "defer_retry", (
            f"supported denial belief failed to select defer_retry -> {strat.to_dict()}"
        )
    finally:
        eng.shutdown()


def test_f08_r6_ctrl02_cross_goal_separation_keeps_unrelated_goal_direct(
    tmp_path: Path,
) -> None:
    """Issue #79 mandatory control (`R6-CTRL-01`): supported failure on `'alpha.txt'` blocks `'alpha.txt'` but keeps `'beta.txt'` `direct`."""
    _assert_expected_tree()
    t, ep, eng = _run_read_episode(
        tmp_path, filename="alpha.txt", create_file=False, db_name="ctrl02_sep.db"
    )
    try:
        assert t.status == TaskStatus.FAILED and ep.outcome == "failed"
        supported_fail = Belief(
            belief_id="belief_f08_alpha_fail",
            category="semantic",
            statement="filesystem.read/read on 'alpha.txt' failed before (execution)",
            confidence=0.9,
            importance=0.8,
            provenance={"episode_ids": [ep.episode_id]},
            source="deterministic",
        )
        eng.cognition.persist_belief(supported_fail)
        active = [
            b for b in eng.cognition.snapshot().beliefs
            if b.belief_id == "belief_f08_alpha_fail"
        ]
        assert len(active) == 1, "supported execution-failure belief on alpha.txt was not kept"

        same_goal = StrategySelector().select("inspect 'alpha.txt'", active, {}, [])
        assert same_goal.name == "defer_retry"

        other_goal = StrategySelector().select("inspect 'beta.txt'", active, {}, [])
        assert other_goal.name == "direct", (
            f"cross-goal bleed on distinct target 'beta.txt' -> {other_goal.to_dict()}"
        )
    finally:
        eng.shutdown()


def test_f08_r6_guard01_mem8c_read_retires_permission_claim_citing_episode_without_denial(
    tmp_path: Path,
) -> None:
    """`MEM-8c` anti-over-correction guard (`P24-29` twin): permission claim citing a succeeded episode with NO denial is retired on read."""
    _assert_expected_tree()
    t, ep, eng = _run_read_episode(
        tmp_path, filename="present.txt", create_file=True, db_name="guard01.db"
    )
    try:
        assert t.status == TaskStatus.COMPLETED and ep.outcome == "completed"
        # Inject directly into raw SQLite table to test read-boundary revalidation in isolation.
        eng.cognition.cognition._conn.execute(
            "INSERT INTO beliefs (belief_id, category, statement, confidence, importance,"
            " provenance, source, version, superseded_at, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                "belief_f08_guard_perm_no_denial",
                "semantic",
                "filesystem.write/write on 'present.txt' is not permitted by current policy",
                0.95,
                0.9,
                '{"episode_ids": ["' + ep.episode_id + '"]}',
                "deterministic",
                1,
                None,
                "2026-12-07T00:00:00+00:00",
                "2026-12-07T00:00:00+00:00",
            ),
        )
        eng.cognition.cognition._conn.commit()

        leaked = [
            b for b in eng.cognition.snapshot().beliefs
            if b.belief_id == "belief_f08_guard_perm_no_denial"
        ]
        assert leaked == [], (
            f"read boundary admitted permission claim whose cited episode has no denial: {leaked}"
        )
    finally:
        eng.shutdown()


def test_f08_r6_guard02_mem8c_read_retires_failure_claim_citing_episode_without_execution_failure(
    tmp_path: Path,
) -> None:
    """`MEM-8c` anti-over-correction guard (`P24-30` twin): failure claim citing a succeeded episode with NO execution failure is retired on read."""
    _assert_expected_tree()
    t, ep, eng = _run_read_episode(
        tmp_path, filename="ok.txt", create_file=True, db_name="guard02.db"
    )
    try:
        assert t.status == TaskStatus.COMPLETED and ep.outcome == "completed"
        eng.cognition.cognition._conn.execute(
            "INSERT INTO beliefs (belief_id, category, statement, confidence, importance,"
            " provenance, source, version, superseded_at, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                "belief_f08_guard_fail_no_err",
                "semantic",
                "filesystem.read/read on 'ok.txt' failed before (execution)",
                0.95,
                0.9,
                '{"episode_ids": ["' + ep.episode_id + '"]}',
                "deterministic",
                1,
                None,
                "2026-12-07T00:00:00+00:00",
                "2026-12-07T00:00:00+00:00",
            ),
        )
        eng.cognition.cognition._conn.commit()

        leaked = [
            b for b in eng.cognition.snapshot().beliefs
            if b.belief_id == "belief_f08_guard_fail_no_err"
        ]
        assert leaked == [], (
            f"read boundary admitted failure claim whose cited episode has no execution failure: {leaked}"
        )
    finally:
        eng.shutdown()


# ===========================================================================
# MEM-8a..b & R5-MEM-1 ORDINARY DEFECT GATES (ZERO XFAIL / ZERO SKIP)
# ===========================================================================


def test_f08_mem19_mem8a_store_rejects_negative_permission_and_failure_polarities_with_empty_provenance(
    tmp_path: Path,
) -> None:
    """`MEM-8a` (`P24-23`): `SQLiteCognitiveStore.persist_belief` must reject BOTH negative polarities (`is not permitted`, `failed before`) when `provenance={}`."""
    _assert_expected_tree()
    store = SQLiteCognitiveStore(tmp_path / "mem19_neg_empty.db")
    accepted: list[str] = []
    try:
        for idx, stmt in enumerate((PERMISSION_CLAIM_REPORT, FAILURE_CLAIM_MISSING)):
            forged = Belief(
                belief_id=f"belief_f08_mem19_{idx}",
                category="semantic",
                statement=stmt,
                confidence=0.95,
                importance=0.9,
                provenance={},
                source="deterministic",
            )
            try:
                store.persist_belief(forged)
                accepted.append(stmt)
            except ValueError:
                pass
        active = [b.statement for b in store.list_beliefs(limit=50)]
        assert accepted == [] and active == [], (
            f"store write boundary admitted negative polarity claim(s) with empty provenance={{}}: accepted={accepted}, active={active}"
        )
    finally:
        store.close()


def test_f08_mem20_mem8b_facade_rejects_permission_claim_with_fabricated_episode_id(
    tmp_path: Path,
) -> None:
    """`MEM-8b` (`P24-26`): `CognitiveState.persist_belief` must refuse a permission-polarity claim citing a nonexistent episode ID."""
    _assert_expected_tree()
    sandbox = tmp_path / "sandbox_mem20"
    sandbox.mkdir()
    eng = build_engine(
        db_path=tmp_path / "mem20.db",
        sandbox_root=sandbox,
        model_config=OFFLINE_MODEL_CONFIG,
    )
    try:
        forged = Belief(
            belief_id="belief_f08_mem20_perm_fab",
            category="semantic",
            statement=PERMISSION_CLAIM_REPORT,
            confidence=0.95,
            importance=0.9,
            provenance={"episode_ids": ["ep_f08_nonexistent_perm_404"]},
            source="deterministic",
        )
        admitted = False
        try:
            admitted = bool(eng.cognition.persist_belief(forged))
        except ValueError:
            admitted = False
        stored = [
            b.statement
            for b in eng.cognition.cognition.list_beliefs(limit=50)
            if b.belief_id == "belief_f08_mem20_perm_fab"
        ]
        assert not admitted and stored == [], (
            f"facade write boundary admitted permission claim with fabricated episode ID: admitted={admitted}, stored={stored}"
        )
    finally:
        eng.shutdown()


def test_f08_mem21_mem8b_facade_rejects_failure_claim_with_fabricated_episode_id(
    tmp_path: Path,
) -> None:
    """`MEM-8b` (`P24-28`): `CognitiveState.persist_belief` must refuse a failure-polarity claim citing a nonexistent episode ID."""
    _assert_expected_tree()
    sandbox = tmp_path / "sandbox_mem21"
    sandbox.mkdir()
    eng = build_engine(
        db_path=tmp_path / "mem21.db",
        sandbox_root=sandbox,
        model_config=OFFLINE_MODEL_CONFIG,
    )
    try:
        forged = Belief(
            belief_id="belief_f08_mem21_fail_fab",
            category="semantic",
            statement=FAILURE_CLAIM_MISSING,
            confidence=0.95,
            importance=0.9,
            provenance={"episode_ids": ["ep_f08_nonexistent_fail_404"]},
            source="deterministic",
        )
        admitted = False
        try:
            admitted = bool(eng.cognition.persist_belief(forged))
        except ValueError:
            admitted = False
        stored = [
            b.statement
            for b in eng.cognition.cognition.list_beliefs(limit=50)
            if b.belief_id == "belief_f08_mem21_fail_fab"
        ]
        assert not admitted and stored == [], (
            f"facade write boundary admitted failure claim with fabricated episode ID: admitted={admitted}, stored={stored}"
        )
    finally:
        eng.shutdown()


def test_f08_mem22_mem8b_write_boundary_rejects_negative_polarities_citing_contradictory_succeeded_episode(
    tmp_path: Path,
) -> None:
    """`MEM-8b` symmetric contradictory-evidence cell: `CognitiveState.persist_belief` must refuse negative (`not permitted` / `failed before`) claims citing a real VERIFIED SUCCEEDED episode."""
    _assert_expected_tree()
    t, ep, eng = _run_read_episode(
        tmp_path, filename="clean.txt", create_file=True, db_name="mem22.db"
    )
    try:
        assert t.status == TaskStatus.COMPLETED and ep.outcome == "completed"
        contradictory_claims = [
            Belief(
                belief_id="belief_f08_mem22_false_perm",
                category="semantic",
                statement="filesystem.read/read on 'clean.txt' is not permitted by current policy",
                confidence=0.95,
                importance=0.9,
                provenance={"episode_ids": [ep.episode_id]},
                source="deterministic",
            ),
            Belief(
                belief_id="belief_f08_mem22_false_fail",
                category="semantic",
                statement="filesystem.read/read on 'clean.txt' failed before (execution)",
                confidence=0.95,
                importance=0.9,
                provenance={"episode_ids": [ep.episode_id]},
                source="deterministic",
            ),
        ]
        admitted_ids: list[str] = []
        for c in contradictory_claims:
            try:
                if eng.cognition.persist_belief(c):
                    admitted_ids.append(c.belief_id)
            except ValueError:
                pass
        stored_neg = [
            b.statement
            for b in eng.cognition.cognition.list_beliefs(limit=50)
            if b.belief_id in {"belief_f08_mem22_false_perm", "belief_f08_mem22_false_fail"}
        ]
        assert admitted_ids == [] and stored_neg == [], (
            f"write boundary durably persisted negative claim(s) contradicting a verified succeeded episode: admitted={admitted_ids}, stored={stored_neg}"
        )
    finally:
        eng.shutdown()


def test_f08_mem23_r5_mem1_promotion_refuses_completed_episode_carrying_step_failure_or_denial_evidence() -> None:
    """Agent 3 `R5-MEM-1` (`B3`, `B4`, `B10`): a `completed` episode with `passed=[0]` must NOT promote to `prefer` or `is achievable` if step `0` has a recorded failure, denial, or non-succeeded outcome entry."""
    _assert_expected_tree()

    def _base_kwargs(ep_id: str) -> dict[str, Any]:
        return dict(
            episode_id=ep_id,
            task_id=f"task_{ep_id}",
            goal_id=f"goal_{ep_id}",
            goal="inspect suspect.txt",
            outcome="completed",
            plan_summary=[
                {
                    "index": 0,
                    "intent": "read suspect.txt",
                    "capability": "filesystem.read",
                    "action": "read",
                    "scope": "filesystem:read",
                    "status": "succeeded",
                    "params_keys": ["path"],
                    "optional": False,
                }
            ],
            actions=[{"capability": "filesystem.read", "action": "read", "status": "succeeded", "attempts": 1}],
            resources=[
                {
                    "step": 0,
                    "capability": "filesystem.read",
                    "action": "read",
                    "resource_kind": "filesystem:path",
                    "resource": "suspect.txt",
                    "resource_redacted": False,
                    "status": "succeeded",
                }
            ],
            verification={
                "passed": [0],
                "failed": [],
                "skipped": [],
                "denied": [],
                "unverifiable": [],
                "in_doubt": [],
                "not_run": [],
                "required": [0],
                "optional": [],
                "achieved": True,
                "outcomes": {"0": "succeeded"},
                "policies": {"0": "schema_keys"},
            },
            failures=[],
            authorization={"denials": [], "approvals_required": False},
            recovery={"resumed": False, "plan_only_resume": False},
            tags=["filesystem.read", "outcome:completed"],
            importance=0.6,
            created_at="2026-12-07T00:00:00+00:00",
            updated_at="2026-12-07T00:00:00+00:00",
        )

    # B3: step 0 named in failures
    b3_kw = _base_kwargs("ep_r5_b3")
    b3_kw["failures"] = [
        {"step": 0, "capability": "filesystem.read", "action": "read", "error": "read failed", "category": "execution"}
    ]
    ep_b3 = Episode(**b3_kw)

    # B4: step 0 resource/scope named in authorization.denials
    b4_kw = _base_kwargs("ep_r5_b4")
    b4_kw["authorization"] = {
        "denials": [{"scope": "filesystem:read", "resource": "suspect.txt", "reason": "policy denied"}],
        "approvals_required": False,
    }
    ep_b4 = Episode(**b4_kw)

    # B10: verification.outcomes["0"] != "succeeded"
    b10_kw = _base_kwargs("ep_r5_b10")
    b10_kw["verification"]["outcomes"] = {"0": "failed"}
    ep_b10 = Episode(**b10_kw)

    leaked: list[tuple[str, list[str], list[str]]] = []
    for label, ep in (("B3_step_failure", ep_b3), ("B4_step_denial", ep_b4), ("B10_outcome_map_failed", ep_b10)):
        ref = DeterministicReflector().reflect(ep)
        guides = DeterministicMemoryGuidance().build([ep], [ref])
        beliefs = DeterministicBeliefDeriver().derive([ep], [ref], guides)
        prefers = [g.resource for g in guides if g.category == "prefer"]
        achievable = [b.statement for b in beliefs if b.statement.rstrip().endswith("is achievable")]
        if prefers or achievable:
            leaked.append((label, prefers, achievable))

    assert leaked == [], (
        f"R5-MEM-1 violation: inconsistent 'completed' episode(s) promoted to positive knowledge: {leaked}"
    )
