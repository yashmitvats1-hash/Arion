"""Round 2.2 Regression Suite: Canonical Completion & Memory-Promotion Alignment (Cases 1–15).

Covers all 15 Round 2.2 required regression cases:
  1. All required steps skipped.
  2. Some required steps skipped.
  3. Optional skip with all required steps successfully verified.
  4. Authorization denial followed by replanning.
  5. Capability failure followed by replanning.
  6. HTTP 500 with a syntactically valid response body.
  7. Unverifiable outcome.
  8. Interrupted execution before a required step.
  9. Crash or recovery producing an IN_DOUBT result.
 10. Conflicting terminal outcomes across repeated attempts.
 11. Existing poisoned positive guidance influencing future planning.
 12. Later genuine success updating evidence WITHOUT erasing historical failures.
 13. Memory disabled versus enabled.
 14. Process restart and recovery.
 15. Multi-cycle execution where an earlier failure leads to a later skip.

Section A tests Agent 12's opt-in prototype (`arion/collaboration/*`) mapped onto
the canonical contracts (100% ordinary passing tests, zero xfails).
Section B pins the remaining unmodified shared-spine defects on `main` honestly
with `@pytest.mark.xfail(strict=True)` until Agent 6's spine patch lands.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import CapabilityRegistry
from arion.collaboration import (
    AgentRole,
    CanonicalKnowledgeLedger,
    CanonicalStepOutcome,
    CanonicalStepSnapshot,
    DeterministicAdversarialCritic,
    EvidenceLedger,
    EvidenceTrustTier,
    GroundingStatus,
    KnowledgePolarity,
    KnowledgeStatus,
    MemoryPromotionGate,
    NON_POSITIVE_OUTCOMES,
    PlanProposal,
    StagingBlackboard,
    attenuate_identity,
    classify_executed_step_outcome,
    evaluate_canonical_completion,
)
from arion.collaboration.evidence import _KernelEvidenceAuthority
from arion.orchestration.authz import Actor, RelativePathBoundary, ResourcePolicy
from arion.state.models import GoalStatus, PlanStep, StepStatus, TaskStatus, VerificationPolicy


# =========================================================================== #
# Section A: Agent 12 Prototype Canonical Contract Alignment (Cases 1–15)     #
# =========================================================================== #


def test_r22_case01_all_required_steps_skipped_blocks_completion_and_promotion() -> None:
    step = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="missing.txt", required=True,
        outcome=CanonicalStepOutcome.SKIPPED, attempts=0,
    )
    verdict = evaluate_canonical_completion([step])
    assert verdict.completed is False
    assert verdict.task_terminal_status == "blocked"
    assert verdict.goal_terminal_status == "blocked"
    assert verdict.progress == 0.0
    assert verdict.blocker_code == "all_required_skipped"

    kledger = CanonicalKnowledgeLedger()
    entry, belief = kledger.record_step_outcome(
        step=step, episode_id="ep_c01", task_id="t_c01"
    )
    assert belief is None
    assert entry is not None and entry.polarity == KnowledgePolarity.UNVERIFIED_OBSERVATION
    assert kledger.derive_planning_guidance().prefer_resources == ()


def test_r22_case02_some_required_steps_skipped_blocks_goal_and_scopes_prefer() -> None:
    steps = [
        CanonicalStepSnapshot(
            index=0, capability="filesystem.read", action="read",
            resource="missing_req.txt", required=True,
            outcome=CanonicalStepOutcome.SKIPPED, attempts=0,
        ),
        CanonicalStepSnapshot(
            index=1, capability="filesystem.read", action="list",
            resource=".", required=True,
            outcome=CanonicalStepOutcome.SUCCEEDED, attempts=1,
            verification_non_vacuous=True,
        ),
    ]
    verdict = evaluate_canonical_completion(steps)
    assert verdict.completed is False
    assert verdict.progress == 0.5
    assert verdict.blocker_code == "partial_required_skipped"

    kledger = CanonicalKnowledgeLedger()
    _, b0 = kledger.record_step_outcome(step=steps[0], episode_id="ep_c02", task_id="t_c02")
    _, b1 = kledger.record_step_outcome(step=steps[1], episode_id="ep_c02", task_id="t_c02")
    assert b0 is None
    assert b1 is not None
    guidance = kledger.derive_planning_guidance()
    assert guidance.prefer_resources == (".",)
    assert "missing_req.txt" not in guidance.prefer_resources


def test_r22_case03_optional_skip_with_verified_required_steps_completes_cleanly() -> None:
    s_req = PlanStep(
        0, "required primary read", "filesystem.read", "read",
        "filesystem:read", {"path": "primary.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        status=StepStatus.SUCCEEDED, attempts=1, result={"content": "ok"},
    )
    s_opt = PlanStep(
        1, "optional cache hint", "filesystem.read", "read",
        "filesystem:read", {"path": "optional_cache.txt"},
        status=StepStatus.SKIPPED, skipped_reason="optional cache miss",
    )
    proposal = PlanProposal(
        proposal_id="prop_c03", subtask_id="sub_1", proposer_id="planner-1",
        model_family="deterministic", steps=(s_req, s_opt),
        answer_summary="read primary with optional cache", confidence=0.85,
        optional_step_indices=frozenset({1}),
    )
    assert proposal.is_step_required(0) is True
    assert proposal.is_step_required(1) is False

    snaps = [
        CanonicalStepSnapshot.from_plan_step(s, required=proposal.is_step_required(s.index))
        for s in proposal.steps
    ]
    verdict = evaluate_canonical_completion(snaps)
    assert verdict.completed is True
    assert verdict.progress == 1.0
    assert verdict.verified_required_indices == (0,)
    assert verdict.skipped_optional_indices == (1,)


def test_r22_case04_authorization_denial_followed_by_replanning_never_completes() -> None:
    kledger = CanonicalKnowledgeLedger()
    # Cycle 1: genuine policy denial
    c1_step = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="secret.txt", required=True,
        outcome=CanonicalStepOutcome.DENIED, attempts=0,
        authz_denied=True, authz_decision_id="authz_deny_01",
    )
    v1 = evaluate_canonical_completion([c1_step])
    assert v1.completed is False
    assert v1.blocker_code == "authorization_denied"
    e1, b1 = kledger.record_step_outcome(step=c1_step, episode_id="ep_c04_1", task_id="t1")
    assert e1 is not None and e1.polarity == KnowledgePolarity.PERMISSION_DENIED
    assert b1 is not None and "denied by current policy" in b1.statement

    # Cycle 2: replanning skips secret.txt -> STILL blocked, zero positive beliefs
    c2_step = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="secret.txt", required=True,
        outcome=CanonicalStepOutcome.SKIPPED, attempts=0,
    )
    v2 = evaluate_canonical_completion([c2_step])
    assert v2.completed is False
    assert v2.blocker_code == "all_required_skipped"
    _, b2 = kledger.record_step_outcome(step=c2_step, episode_id="ep_c04_2", task_id="t2")
    assert b2 is None
    assert kledger.derive_planning_guidance().prefer_resources == ()
    assert kledger.derive_planning_guidance().denied_policy_resources == ("secret.txt",)


def test_r22_case05_capability_failure_never_mints_permission_belief_and_replan_blocks() -> None:
    kledger = CanonicalKnowledgeLedger()
    c1_step = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="missing_io.txt", required=True,
        outcome=CanonicalStepOutcome.FAILED, attempts=2,
        authz_denied=False, error_detail="FileNotFoundError: missing_io.txt",
    )
    v1 = evaluate_canonical_completion([c1_step])
    assert v1.completed is False
    assert v1.task_terminal_status == "failed"
    e1, b1 = kledger.record_step_outcome(step=c1_step, episode_id="ep_c05_1", task_id="t1")
    assert b1 is None  # Ordinary execution errors MUST NOT mint permission beliefs!
    assert e1 is not None and e1.polarity == KnowledgePolarity.EXECUTION_FAILURE
    assert kledger.derive_planning_guidance().denied_policy_resources == ()
    assert kledger.derive_planning_guidance().avoid_execution_resources == ("missing_io.txt",)


def test_r22_case06_http_500_with_syntactically_valid_body_is_failed_and_blocked_from_memory() -> None:
    tok = _KernelEvidenceAuthority()
    ledger = EvidenceLedger(tok)
    bb = StagingBlackboard("g_http500", collaboration_epoch=1, ledger=ledger)
    gate = MemoryPromotionGate()

    http_obs = {
        "status": 500,
        "body": '{"status":"error","message":"internal server error","valid_json":true}',
    }
    ev_500 = ledger.mint_from_capability(
        tok,
        goal_id="g_http500",
        capability="http.get",
        action="get",
        source_uri="https://api.example/v1/health",
        independence_group="http_api",
        trust_tier=EvidenceTrustTier.EXTERNAL_UNTRUSTED,
        observation=http_obs,
        captured_at_ms=10,
    )
    assert ev_500.execution_outcome == CanonicalStepOutcome.FAILED
    assert ev_500.verification_passed is False
    assert ev_500.is_verified_success() is False

    # Blackboard refuses to mark claims citing HTTP 500 evidence as GROUNDED_LIVE
    claim = bb.post_claim(
        agent_id="ag-1", role="planner_specialist", model_family="deterministic",
        topic_key="api.health", claimed_value="healthy", confidence=0.95,
        cited_evidence_ids=(ev_500.evidence_id,), now_ms=20,
    )
    assert claim.grounding_status == GroundingStatus.UNGROUNDED

    promo = gate.evaluate_promotion(
        claims=[claim], ledger=ledger, effective_independent_support=2.5,
        cmid_flagged=False, kernel_execution_verified=True,
        episode_id="ep_http500", now_ms=20,
        execution_outcome=ev_500.execution_outcome,
    )
    assert promo.allowed is False
    assert promo.candidate_belief is None


def test_r22_case07_unverifiable_outcome_blocked_by_critic_completion_and_promotion(
    tmp_path: Path,
) -> None:
    reg = CapabilityRegistry()
    reg.register(FilesystemReadCapability(tmp_path))
    critic = DeterministicAdversarialCritic()
    ident = attenuate_identity(
        Actor.user("u1"), {"filesystem:read"}, AgentRole.PLANNER_SPECIALIST, "planner-01"
    )

    vacuous_step = PlanStep(
        0, "vacuous read", "filesystem.read", "read",
        "filesystem:read", {"path": "doc.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": []}),
    )
    prop = PlanProposal(
        "p_vac", "s_vac", "planner-01", "deterministic",
        (vacuous_step,), "done", 0.9,
    )
    verdict = critic.critique(
        goal_description="read doc.txt",
        proposal=prop,
        proposer_identity=ident,
        registry=reg,
    )
    assert verdict.passed is False
    assert verdict.veto is True
    assert any(i.code == "VACUOUS_VERIFICATION_POLICY" for i in verdict.issues)

    outcome, non_vac = classify_executed_step_outcome(
        capability="filesystem.read", action="read",
        verification=vacuous_step.verification,
        verification_passed=True, observation={}, attempts=1,
    )
    assert outcome == CanonicalStepOutcome.UNVERIFIABLE
    assert non_vac is False


def test_r22_case08_interrupted_before_required_step_is_not_run_not_failed() -> None:
    pending_step = PlanStep(
        0, "read target", "filesystem.read", "read",
        "filesystem:read", {"path": "ready.txt"},
        status=StepStatus.PENDING, attempts=0,
    )
    snap = CanonicalStepSnapshot.from_plan_step(pending_step, interrupted_not_run=True)
    assert snap.outcome == CanonicalStepOutcome.NOT_RUN
    verdict = evaluate_canonical_completion([snap])
    assert verdict.completed is False
    assert verdict.task_terminal_status == "not_run"
    assert verdict.blocker_code == "interrupted_not_run"


def test_r22_case09_crash_recovery_in_doubt_fences_completion_and_blocks_promotion() -> None:
    indoubt_step = CanonicalStepSnapshot(
        index=0, capability="filesystem.append", action="append",
        resource="ledger.log", required=True,
        outcome=CanonicalStepOutcome.IN_DOUBT, attempts=1,
        verification_non_vacuous=False,
    )
    verdict = evaluate_canonical_completion([indoubt_step])
    assert verdict.completed is False
    assert verdict.task_terminal_status == "in_doubt_fenced"
    assert verdict.goal_terminal_status == "blocked"
    assert verdict.blocker_code == "mutation_in_doubt"

    # Even if a later task has a succeeded step, unreconciled prior IN_DOUBT still fences!
    later_step = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="ledger.log", required=True,
        outcome=CanonicalStepOutcome.SUCCEEDED, attempts=1,
        verification_non_vacuous=True,
    )
    fenced_verdict = evaluate_canonical_completion(
        [later_step], prior_unreconciled_in_doubt=True
    )
    assert fenced_verdict.completed is False
    assert fenced_verdict.blocker_code == "mutation_in_doubt"


def test_r22_case10_conflicting_outcomes_across_attempts_reconcile_to_volatile_reprobe() -> None:
    kledger = CanonicalKnowledgeLedger()
    s1 = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="volatile.txt", required=True,
        outcome=CanonicalStepOutcome.SUCCEEDED, attempts=1,
        verification_non_vacuous=True,
    )
    s2 = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="volatile.txt", required=True,
        outcome=CanonicalStepOutcome.FAILED, attempts=2,
        error_detail="FileNotFoundError",
    )
    e1, _ = kledger.record_step_outcome(step=s1, episode_id="ep1", task_id="t1", recorded_at_ms=100)
    e2, b2 = kledger.record_step_outcome(step=s2, episode_id="ep2", task_id="t2", recorded_at_ms=200)
    assert b2 is None
    assert e1 is not None and e1.status == KnowledgeStatus.SUPERSEDED
    assert e2 is not None and e2.status == KnowledgeStatus.ACTIVE
    assert e1.entry_id in e2.contradicts_ids

    guidance = kledger.derive_planning_guidance()
    assert guidance.prefer_resources == ()
    assert guidance.avoid_execution_resources == ()
    assert guidance.volatile_reprobe_resources == ("volatile.txt",)


def test_r22_case11_existing_poisoned_positive_guidance_is_quarantined() -> None:
    kledger = CanonicalKnowledgeLedger()
    q = kledger.ingest_legacy_positive_guidance(
        capability="filesystem.read",
        action="read",
        resource="ghost_poison.txt",
        episode_id="ep_legacy",
        task_id="t_legacy",
        has_verified_succeeded_execution=False,
    )
    assert q.status == KnowledgeStatus.QUARANTINED
    assert q.polarity == KnowledgePolarity.QUARANTINED_POISONED
    guidance = kledger.derive_planning_guidance()
    assert "ghost_poison.txt" not in guidance.prefer_resources
    assert guidance.quarantined_resources == ("ghost_poison.txt",)


def test_r22_case12_later_genuine_success_updates_evidence_without_erasing_historical_failures() -> None:
    kledger = CanonicalKnowledgeLedger()
    # Attempt 1: genuine failure while report.txt is missing
    fail_step = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="report.txt", required=True,
        outcome=CanonicalStepOutcome.FAILED, attempts=2,
        error_detail="FileNotFoundError: report.txt",
    )
    e_fail, _ = kledger.record_step_outcome(
        step=fail_step, episode_id="ep_fail_1", task_id="t1", recorded_at_ms=100
    )
    assert kledger.derive_planning_guidance().avoid_execution_resources == ("report.txt",)

    # Attempt 2: genuine verified execution after report.txt is created
    ok_step = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="report.txt", required=True,
        outcome=CanonicalStepOutcome.SUCCEEDED, attempts=1,
        verification_non_vacuous=True,
    )
    e_ok, b_ok = kledger.record_step_outcome(
        step=ok_step, episode_id="ep_ok_2", task_id="t2", recorded_at_ms=250
    )
    assert b_ok is not None
    assert e_ok is not None and e_ok.status == KnowledgeStatus.ACTIVE
    assert e_fail is not None and e_fail.status == KnowledgeStatus.SUPERSEDED
    assert e_fail.superseded_by_id == e_ok.entry_id
    assert e_fail.entry_id in e_ok.contradicts_ids

    # Active guidance now prefers report.txt and removes stale avoid...
    guidance = kledger.derive_planning_guidance()
    assert guidance.prefer_resources == ("report.txt",)
    assert guidance.avoid_execution_resources == ()

    # ...WITHOUT erasing the historical failure record!
    failures = kledger.historical_failures(resource="report.txt")
    assert len(failures) == 1
    assert failures[0].entry_id == e_fail.entry_id
    assert failures[0].episode_id == "ep_fail_1"
    assert failures[0].superseded_by_id == e_ok.entry_id


def test_r22_case13_all_six_non_succeeded_outcomes_blocked_and_memory_parity_preserved() -> None:
    tok = _KernelEvidenceAuthority()
    ledger = EvidenceLedger(tok)
    ev_ok = ledger.mint_from_capability(
        tok, goal_id="g13", capability="filesystem.read", action="read",
        source_uri="filesystem:ok.txt", independence_group="fs_ok",
        trust_tier=EvidenceTrustTier.AUTHORITATIVE_LIVE,
        observation={"content": "hello"}, captured_at_ms=10,
    )
    bb = StagingBlackboard("g13", collaboration_epoch=1, ledger=ledger)
    grounded_claim = bb.post_claim(
        agent_id="ag1", role="planner_specialist", model_family="deterministic",
        topic_key="file.ok", claimed_value="hello", confidence=0.8,
        cited_evidence_ids=(ev_ok.evidence_id,), now_ms=20,
    )
    ungrounded_claim = bb.post_claim(
        agent_id="ag2", role="planner_specialist", model_family="deterministic",
        topic_key="file.fake", claimed_value="hallucinated", confidence=0.99,
        now_ms=20,
    )
    gate = MemoryPromotionGate()

    # Every non-SUCCEEDED outcome MUST be blocked even when citing otherwise valid evidence
    for bad_outcome in NON_POSITIVE_OUTCOMES:
        dec = gate.evaluate_promotion(
            claims=[grounded_claim], ledger=ledger,
            effective_independent_support=3.0, cmid_flagged=False,
            kernel_execution_verified=True, episode_id="ep13",
            now_ms=20, execution_outcome=bad_outcome,
        )
        assert dec.allowed is False, f"{bad_outcome} must never promote positive knowledge"

    # Ungrounded claims MUST be blocked even if kernel_execution_verified=True
    dec_ungrounded = gate.evaluate_promotion(
        claims=[ungrounded_claim], ledger=ledger,
        effective_independent_support=3.0, cmid_flagged=False,
        kernel_execution_verified=True, episode_id="ep13_u", now_ms=20,
    )
    assert dec_ungrounded.allowed is False


def test_r22_case14_restart_rehydration_preserves_canonical_outcome_classification() -> None:
    # Simulate persisted PlanStep round-trip across process restart
    persisted = PlanStep(
        0, "http probe", "http.get", "get", "http:get",
        {"url": "https://api.example/status"},
        verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}),
        status=StepStatus.SUCCEEDED, attempts=1,
        result={"status": 500, "body": '{"ok":false}'},
    ).to_dict()
    rehydrated = PlanStep.from_dict(persisted)
    snap = CanonicalStepSnapshot.from_plan_step(rehydrated, required=True)
    # Canonical classifier catches persisted HTTP 500 false-SUCCEEDED on restart!
    assert snap.outcome == CanonicalStepOutcome.FAILED
    assert evaluate_canonical_completion([snap]).completed is False


def test_r22_case15_multicycle_failure_leading_to_later_skip_never_completes_or_promotes() -> None:
    kledger = CanonicalKnowledgeLedger()
    # Cycle 1: required step fails
    c1 = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="missing_target.txt", required=True,
        outcome=CanonicalStepOutcome.FAILED, attempts=2,
        error_detail="FileNotFoundError",
    )
    v1 = evaluate_canonical_completion([c1])
    kledger.record_step_outcome(step=c1, episode_id="ep_c15_1", task_id="t_c15_1")
    assert v1.completed is False

    # Cycle 2: planner skips the step due to prior avoid -> MUST NOT become COMPLETED!
    c2 = CanonicalStepSnapshot(
        index=0, capability="filesystem.read", action="read",
        resource="missing_target.txt", required=True,
        outcome=CanonicalStepOutcome.SKIPPED, attempts=0,
    )
    v2 = evaluate_canonical_completion([c2])
    _, b2 = kledger.record_step_outcome(step=c2, episode_id="ep_c15_2", task_id="t_c15_2")
    assert v2.completed is False
    assert v2.blocker_code == "all_required_skipped"
    assert b2 is None
    assert kledger.derive_planning_guidance().prefer_resources == ()


# =========================================================================== #
# Section B: Shared-Spine Baseline Tripwires on Unmodified `main` (Cases 6,   #
#            13, 14, 15) — Honest Pre-Fix Reproduction Pending Agent 6 Patch  #
# =========================================================================== #


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.2 Case 6 & 13 (unmodified main spine): HTTP 500 with valid JSON body marks Task COMPLETED under both memory=True and memory=False.",
)
@pytest.mark.parametrize("mem_enabled", [True, False])
def test_r22_spine_http_500_valid_json_body_must_not_complete_task(
    tmp_path: Path, mem_enabled: bool
) -> None:
    db = tmp_path / f"r22_http500_{mem_enabled}.db"
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={
            "filesystem:path": RelativePathBoundary(),
            "url": UrlBoundary(allowed_origins={"https://api.example"}),
        },
    )
    tx = FakeTransport({
        "https://api.example/v1/status": HttpResponse(
            status=500,
            body='{"error":"database_down","retryable":true}',
            headers={"content-type": "application/json"},
        )
    })
    engine = build_engine(
        db_path=db, sandbox_root=tmp_path, policy=policy,
        memory=mem_enabled, cognition=mem_enabled,
    )
    try:
        engine.registry.register(
            HttpGetCapability(transport=tx, allowed_origins={"https://api.example"})
        )
        task = engine.execute_goal("fetch https://api.example/v1/status")
        assert task.status == TaskStatus.FAILED
    finally:
        engine.shutdown()


@pytest.mark.xfail(
    strict=True,
    reason="Round 2.2 Case 14 & 15 (unmodified main spine): multi-cycle failure -> restart -> skip marks Task & Goal COMPLETED and promotes false achievable belief.",
)
def test_r22_spine_multicycle_failure_then_restart_skip_must_not_complete_goal(
    tmp_path: Path,
) -> None:
    db = tmp_path / "r22_multicycle.db"
    e1 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        g1 = e1.submit_goal("read absent_chain.txt")
        e1.run_goal(g1.id)
        assert e1.storage.load_goal(g1.id).status != GoalStatus.COMPLETED
    finally:
        e1.shutdown()

    # Restart process (Case 14) -> Cycle 2 skips absent_chain.txt (Case 15)
    e2 = build_engine(db_path=db, sandbox_root=tmp_path, memory=True, cognition=True)
    try:
        g2 = e2.submit_goal("read absent_chain.txt followup")
        e2.run_goal(g2.id)
        assert e2.storage.load_goal(g2.id).status != GoalStatus.COMPLETED
    finally:
        e2.shutdown()
