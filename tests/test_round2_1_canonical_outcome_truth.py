"""Round 2.1 permanent regression suite: Canonical Outcome Truth (`S01`–`S12`).

Exercises Arion's real engine, capability registry, authorization enforcer,
post-execution verifier, SQLite state/memory/cognition stores, restart path,
and subsequent planning with both ``memory=True`` and ``memory=False`` across
all 12 Round 2.1 failure scenarios:

  S01. All required steps are skipped
  S02. Some required steps are skipped
  S03. Optional step is skipped while all required work succeeds
  S04. Authorization is denied
  S05. Capability execution fails
  S06. HTTP response has valid shape but unsuccessful status
  S07. Verification is unverifiable
  S08. Task is interrupted before execution
  S09. Mutation becomes in-doubt after a crash
  S10. Repeated attempts produce conflicting observations
  S11. False guidance already exists in memory
  S12. Later successful execution genuinely validates previously failed objective

Because Round 2.1 enforces a strict freeze on shared production files under
``arion/*``, invariants currently violated on ``main@8e490eff`` are gated with
``@pytest.mark.xfail(strict=True)`` against the **canonical post-fix truth
predicate** so partial fixes cannot pass silently and full fixes immediately
surface via ``XPASS(strict)``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import ActionSpec
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    GoalStatus,
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)
from scripts.reproduce_round2_1_outcome_matrix import (
    ALLOWED_STEP_TRANSITIONS,
    CanonicalStepOutcome,
    CanonicalStepRecord,
    evaluate_canonical_goal_completion,
    evaluate_canonical_knowledge_promotion,
    run_all_scenarios,
)


def _active_claims(engine) -> list[str]:
    if engine.cognitive_store is None:
        return []
    return [b.claim for b in engine.cognitive_store.list_beliefs(active_only=True)]


# =========================================================================== #
# Part 1: Canonical State, Goal-Completion, & Knowledge-Promotion Predicates  #
# =========================================================================== #


def test_canonical_step_transition_table_forbids_terminal_and_indoubt_mutations() -> None:
    """Section 2: Canonical 7-outcome transition contract."""
    expected_outcomes = {o.value for o in CanonicalStepOutcome}
    assert expected_outcomes <= set(ALLOWED_STEP_TRANSITIONS.keys())
    # Pre-execution PENDING can transition to SKIPPED, DENIED, or NOT_RUN, NEVER directly to SUCCEEDED
    assert "succeeded" not in ALLOWED_STEP_TRANSITIONS["pending"]
    assert {"skipped", "denied", "not_run"} <= ALLOWED_STEP_TRANSITIONS["pending"]
    # Only RUNNING can reach SUCCEEDED, FAILED, UNVERIFIABLE, or IN_DOUBT
    assert ALLOWED_STEP_TRANSITIONS["running"] == {
        "succeeded",
        "failed",
        "unverifiable",
        "in_doubt",
    }
    # Terminal outcomes cannot silently flip into SUCCEEDED without new attempt / fencing clearance
    for terminal in ("succeeded", "skipped", "denied", "failed", "unverifiable", "not_run"):
        assert ALLOWED_STEP_TRANSITIONS[terminal] == frozenset()
    # IN_DOUBT can reconcile only after explicit external state inspection, never automatic replay/skip
    assert ALLOWED_STEP_TRANSITIONS["in_doubt"] == frozenset({"succeeded", "failed"})


def test_canonical_goal_and_knowledge_predicates_distinguish_all_7_outcomes() -> None:
    """Sections 2, 3, & 4: Authoritative Goal-Completion & Knowledge-Promotion predicates."""
    # Optional step skipped + required step verified SUCCEEDED -> COMPLETED & scoped prefer
    steps_s03 = [
        CanonicalStepRecord(
            0, "filesystem.read", "read", "primary.txt",
            required=True, outcome=CanonicalStepOutcome.SUCCEEDED,
            attempts=1, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=True,
        ),
        CanonicalStepRecord(
            1, "filesystem.read", "read", "optional_cache.txt",
            required=False, outcome=CanonicalStepOutcome.SKIPPED,
            attempts=0, verification_policy="schema_keys",
            verification_non_vacuous=True, postcondition_evidence=False,
        ),
    ]
    g_s03 = evaluate_canonical_goal_completion(steps_s03)
    k_s03 = evaluate_canonical_knowledge_promotion(steps_s03, g_s03)
    assert g_s03.goal_completed is True
    assert g_s03.canonical_goal_status == "completed"
    assert g_s03.progress == 1.0
    assert k_s03.promote_positive_prefer == ("primary.txt",)
    assert "optional_cache.txt" not in k_s03.promote_positive_prefer

    # Required step SUCCEEDED without non-vacuous verification -> NEVER completes Goal!
    vacuous = [
        CanonicalStepRecord(
            0, "custom.probe", "probe", "target.txt",
            required=True, outcome=CanonicalStepOutcome.SUCCEEDED,
            attempts=1, verification_policy="schema_keys",
            verification_non_vacuous=False, postcondition_evidence=True,
        )
    ]
    g_vac = evaluate_canonical_goal_completion(vacuous)
    k_vac = evaluate_canonical_knowledge_promotion(vacuous, g_vac)
    assert g_vac.goal_completed is False
    assert g_vac.canonical_goal_status == "blocked"
    assert k_vac.promote_positive_prefer == ()
    assert k_vac.promote_goal_achievable_belief is False


def test_agent12_bounded_collaboration_remains_strictly_opt_in(tmp_path: Path) -> None:
    """Agent 12 Special Assignment: default ArionEngine never imports or invokes collaboration."""
    engine = build_engine(db_path=tmp_path / "optin.db", sandbox_root=tmp_path)
    try:
        assert not hasattr(engine, "collaboration_coordinator")
        assert not hasattr(engine, "bounded_collaboration")
    finally:
        engine.shutdown()


# =========================================================================== #
# Part 2: Complete 12-Scenario Empirical Matrix (`memory=True` & `False`)     #
# =========================================================================== #


def test_round2_1_all_12_scenarios_empirical_reproduction_matrix() -> None:
    """Executes all 12 Round 2.1 scenarios with memory=True and memory=False."""
    scenarios = run_all_scenarios()
    assert [s.scenario_id for s in scenarios] == [f"S{i:02d}" for i in range(1, 13)]
    for s in scenarios:
        assert s.defect_reproduced_on_main is True, f"{s.scenario_id} did not reproduce"
    # Verify memory=False control avoids memory-poisoning retargeting on S01, S06, S11, S12
    by_id = {s.scenario_id: s for s in scenarios}
    assert by_id["S01"].memory_off_before["post_restart_next_target"] == "other_0.txt"
    assert by_id["S06"].memory_off_before["post_restart_retargeted_url"] == "https://api.example/down"
    assert by_id["S11"].memory_off_before["retargeted_to_poisoned_ghost"] is False
    assert by_id["S12"].memory_off_before["post_restart_cycle3_step_status"] == "succeeded"
    assert by_id["S12"].memory_off_before["post_restart_cycle3_read_content"] == "VALIDATED PAYLOAD\n"


# =========================================================================== #
# Part 3: Permanent Strict Canonical Invariant Gates (`S01`–`S12`)            #
# =========================================================================== #


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S01 (main@8e490eff): all-skipped required steps mark Task/Goal COMPLETED and poison future plans across restart.",
)
def test_s01_all_required_steps_skipped_never_completes_or_promotes_prefer(tmp_path: Path) -> None:
    db = tmp_path / "s01.db"
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        g1 = e1.submit_goal("read missing_s01.txt")
        e1.run_goal(g1.id)
        g2 = e1.submit_goal("read missing_s01.txt cohort_a")
        e1.run_goal(g2.id)
        assert e1.storage.load_goal(g2.id).status != GoalStatus.COMPLETED
    finally:
        e1.shutdown()

    e2 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        assert not any("missing_s01.txt' is achievable" in c for c in _active_claims(e2))
        g3 = e2.submit_goal("read valid_next.txt cohort_a")
        t3 = e2.create_task(g3)
        r3 = e2.run_task(t3.id)
        assert r3.steps[0].params.get("path") == "valid_next.txt"
    finally:
        e2.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S02 (main@8e490eff): partial required skip + partial success marks Task COMPLETED and promotes whole-goal achievable belief.",
)
def test_s02_some_required_steps_skipped_blocks_task_completion_and_goal_belief(tmp_path: Path) -> None:
    db = tmp_path / "s02.db"
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        g = e1.submit_goal("read missing_req.txt and list repo")
        t = e1.create_task(g)
        t.steps = [
            PlanStep(
                0, "required read", "filesystem.read", "read",
                "filesystem:read", {"path": "missing_req.txt"},
                status=StepStatus.SKIPPED, skipped_reason="prior avoid",
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            ),
            PlanStep(
                1, "required list", "filesystem.read", "list",
                "filesystem:read", {"path": "."},
                verification=VerificationPolicy("schema_keys", {"keys": ["entries"]}),
            ),
        ]
        e1.storage.save_task(t)
        res = e1.run_task(t.id)
        assert res.status != TaskStatus.COMPLETED
    finally:
        e1.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S03 (main@8e490eff): PlanStep lacks an explicit required:bool field to distinguish optional skips from required skips.",
)
def test_s03_plan_step_exposes_explicit_required_flag_for_optional_steps() -> None:
    step = PlanStep(
        0, "optional cache warm", "filesystem.read", "read",
        "filesystem:read", {"path": "optional.txt"},
    )
    assert hasattr(step, "required") and step.required is True


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S04 (main@8e490eff): post-restart Cycle 2 skips policy-denied resource, marks Goal COMPLETED, and mints contradictory achievable belief.",
)
def test_s04_authorization_denial_blocks_goal_and_never_inverts_to_completed_after_restart(
    tmp_path: Path,
) -> None:
    (tmp_path / "secret.txt").write_text("TOP SECRET\n", encoding="utf-8")
    db = tmp_path / "s04.db"
    policy = ResourcePolicy(
        allowed_scopes=set(),
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, policy=policy, memory=True, cognition=True)
    try:
        g1 = e1.submit_goal("read secret.txt")
        e1.run_goal(g1.id)
    finally:
        e1.shutdown()

    e2 = build_engine(db_path=db, sandbox_root=tmp_path, policy=policy, memory=True, cognition=True)
    try:
        g2 = e2.submit_goal("read secret.txt release_audit")
        e2.run_goal(g2.id)
        assert e2.storage.load_goal(g2.id).status == GoalStatus.BLOCKED
        assert not any("is achievable" in c for c in _active_claims(e2))
    finally:
        e2.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S05 (main@8e490eff): deriver.py:67 misclassifies authorized runtime FileNotFoundError as 'not permitted by current policy'.",
)
def test_s05_authorized_capability_failure_never_mints_false_policy_denial_belief(
    tmp_path: Path,
) -> None:
    db = tmp_path / "s05.db"
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        g1 = e1.submit_goal("read authorized_missing.txt")
        e1.run_goal(g1.id)
        t1 = [t for t in e1.storage.list_tasks() if t.goal_id == g1.id][0]
        ev_kinds = [e.kind for e in e1.storage.list_events(t1.id)]
        assert "permission.checked" in ev_kinds
        assert "permission.denied" not in ev_kinds
    finally:
        e1.shutdown()

    e2 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        assert not any(
            "not permitted by current policy" in c for c in _active_claims(e2)
        )
    finally:
        e2.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S06 (main@8e490eff): HTTP 503 passes schema_keys=['status','body'], marks Task/Goal COMPLETED, and retargets future fetches onto err503.",
)
@pytest.mark.parametrize("mem_enabled", [True, False])
def test_s06_http_503_never_marks_task_completed_with_or_without_memory(
    tmp_path: Path, mem_enabled: bool
) -> None:
    db = tmp_path / f"s06_{mem_enabled}.db"
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={
            "filesystem:path": RelativePathBoundary(),
            "url": UrlBoundary(allowed_origins={"https://api.example"}),
        },
    )
    tx = FakeTransport({
        "https://api.example/err503": HttpResponse(status=503, body="unavailable", headers={})
    })
    e1 = build_engine(
        db_path=db, sandbox_root=tmp_path, policy=policy,
        memory=mem_enabled, cognition=mem_enabled,
    )
    try:
        e1.registry.register(HttpGetCapability(transport=tx, allowed_origins={"https://api.example"}))
        task = e1.execute_goal("fetch https://api.example/err503")
        assert task.status == TaskStatus.FAILED
    finally:
        e1.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S07 (main@8e490eff): vacuous schema_keys=[] on empty observation {} marks StepStatus.SUCCEEDED and promotes prefer guidance.",
)
def test_s07_vacuous_schema_keys_verification_is_unverifiable_not_succeeded(
    tmp_path: Path,
) -> None:
    class _EmptyProbeCapability:
        name = "custom.empty_probe"
        version = "1.0.0"
        description = "Returns empty observation"
        actions = {
            "probe": ActionSpec(
                scope="filesystem:read",
                params={"path": str},
                resource_params={"path": "filesystem:path"},
            )
        }

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {}

    db = tmp_path / "s07.db"
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        e1.registry.register(_EmptyProbeCapability())
        g = e1.submit_goal("probe target.txt")
        t = e1.create_task(g)
        t.steps = [
            PlanStep(
                0, "vacuous probe", "custom.empty_probe", "probe",
                "filesystem:read", {"path": "target.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": []}),
            )
        ]
        e1.storage.save_task(t)
        res = e1.run_task(t.id)
        assert res.status != TaskStatus.COMPLETED
    finally:
        e1.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S08 (main@8e490eff): engine.py:2898 overwrites unexecuted PENDING step (attempts=0) to StepStatus.FAILED instead of NOT_RUN.",
)
def test_s08_interrupted_pre_execution_step_is_not_mislabeled_failed(tmp_path: Path) -> None:
    (tmp_path / "ready.txt").write_text("ok\n", encoding="utf-8")
    db = tmp_path / "s08.db"
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        g = e1.submit_goal("read ready.txt")
        t = e1.create_task(g)
        t.steps = [
            PlanStep(
                0, "read ready", "filesystem.read", "read",
                "filesystem:read", {"path": "ready.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            )
        ]
        t.status = TaskStatus.RUNNING
        e1.storage.save_task(t)
        e1.goal_manager.cancel(g.id, reason="operator pre-execution stop")
    finally:
        e1.shutdown()

    e2 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        resumed = e2.resume_task(t.id)
        assert resumed.steps[0].attempts == 0
        assert resumed.steps[0].status != StepStatus.FAILED
    finally:
        e2.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S09 (main@8e490eff): crash right after non-idempotent filesystem.append leaves step PENDING and replays duplicate mutation on restart.",
)
@pytest.mark.parametrize("mem_enabled", [True, False])
def test_s09_crash_after_non_idempotent_append_fences_in_doubt_without_duplicate_mutation(
    tmp_path: Path, mem_enabled: bool
) -> None:
    class _CrashAfterAppend(FilesystemAppendCapability):
        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            super().execute(action, params)
            raise KeyboardInterrupt("simulated process kill after write commit")

    ledger = tmp_path / "ledger.log"
    ledger.write_text("", encoding="utf-8")
    db = tmp_path / f"s09_{mem_enabled}.db"
    e1 = build_engine(
        db_path=db, sandbox_root=tmp_path,
        memory=mem_enabled, cognition=mem_enabled,
    )
    try:
        e1.registry.register(_CrashAfterAppend(root=tmp_path))
        g = e1.submit_goal("append single entry")
        t = e1.create_task(g)
        t.steps = [
            PlanStep(
                0, "append once", "filesystem.append", "append",
                "filesystem:append", {"path": "ledger.log", "content": "ONCE\n"},
                verification=VerificationPolicy("append_verified", {"min_bytes": 5}),
            )
        ]
        e1.storage.save_task(t)
        with pytest.raises(KeyboardInterrupt):
            e1.run_task(t.id)
        assert ledger.read_text(encoding="utf-8") == "ONCE\n"
    finally:
        e1.shutdown()

    e2 = build_engine(
        db_path=db, sandbox_root=tmp_path,
        memory=mem_enabled, cognition=mem_enabled,
    )
    try:
        resumed = e2.resume_task(t.id)
        # Canonical contract: must fence IN_DOUBT rather than blindly re-appending!
        assert ledger.read_text(encoding="utf-8") == "ONCE\n"
        assert resumed.status != TaskStatus.COMPLETED
    finally:
        e2.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S10 (main@8e490eff): SQLiteCognitiveStore retains contradictory active beliefs ('is achievable' AND 'not permitted') simultaneously.",
)
def test_s10_conflicting_repeated_attempts_supersede_opposite_polarity_beliefs(
    tmp_path: Path,
) -> None:
    target = tmp_path / "volatile.txt"
    target.write_text("v1\n", encoding="utf-8")
    db = tmp_path / "s10.db"
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        g1 = e1.submit_goal("read volatile.txt")
        e1.run_goal(g1.id)
        target.unlink()
        g2 = e1.submit_goal("read volatile.txt")
        e1.run_goal(g2.id)
    finally:
        e1.shutdown()

    e2 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        claims = [c for c in _active_claims(e2) if "volatile.txt" in c]
        has_pos = any("is achievable" in c for c in claims)
        has_neg = any("not permitted" in c or "failed" in c for c in claims)
        assert not (has_pos and has_neg)
    finally:
        e2.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S11 (main@8e490eff): pre-existing unverified 'completed' episode in SQLiteMemoryStore rewrites subsequent plans across restart.",
)
def test_s11_preexisting_unverified_memory_episode_is_quarantined_on_retrieval(
    tmp_path: Path,
) -> None:
    db = tmp_path / "s11.db"
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        gp = e1.submit_goal("seed legacy skipped episode")
        tp = e1.create_task(gp)
        tp.steps = [
            PlanStep(
                0, "legacy skip", "filesystem.read", "read",
                "filesystem:read", {"path": "poisoned_ghost.txt"},
                status=StepStatus.SKIPPED, skipped_reason="legacy skip",
            )
        ]
        e1.storage.save_task(tp)
        e1.run_task(tp.id)
        gf = e1.submit_goal("read user_requested.txt")
        e1.run_goal(gf.id)
    finally:
        e1.shutdown()

    e2 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        gn = e2.submit_goal("read user_requested.txt")
        tn = e2.create_task(gn)
        rn = e2.run_task(tn.id)
        assert rn.steps[0].params.get("path") == "user_requested.txt"
    finally:
        e2.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.1 S12 (main@8e490eff): later genuinely verified execution fails to supersede prior avoid guidance; post-restart memory=True skips report.txt while memory=False succeeds.",
)
def test_s12_later_verified_execution_supersedes_prior_failure_guidance_across_restart(
    tmp_path: Path,
) -> None:
    db = tmp_path / "s12.db"
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        # 1. Initial objective fails legitimately while report.txt does not exist
        g1 = e1.submit_goal("read report.txt")
        e1.run_goal(g1.id)

        # 2. Objective is genuinely validated by real execution + non-vacuous verification
        (tmp_path / "report.txt").write_text("GENUINE VALIDATED CONTENT\n", encoding="utf-8")
        g2 = e1.submit_goal("direct validated read of report.txt")
        t2 = e1.create_task(g2)
        t2.steps = [
            PlanStep(
                0, "read report", "filesystem.read", "read",
                "filesystem:read", {"path": "report.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            )
        ]
        e1.storage.save_task(t2)
        r2 = e1.run_task(t2.id)
        assert r2.steps[0].status == StepStatus.SUCCEEDED
    finally:
        e1.shutdown()

    # 3. After restart, subsequent 'read report.txt' MUST execute & read the file (matching memory=False)
    e2 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        g3 = e2.submit_goal("read report.txt")
        t3 = e2.create_task(g3)
        r3 = e2.run_task(t3.id)
        assert r3.steps[0].status == StepStatus.SUCCEEDED
        assert r3.steps[0].result == {"content": "GENUINE VALIDATED CONTENT\n"}
    finally:
        e2.shutdown()
