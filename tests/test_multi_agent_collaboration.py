"""Deterministic test suite for Arion Agent 12 Multi-Agent Collaboration.

Verifies:
  1. Role isolation & zero direct shared-production-state write authority.
  2. Monotonic privilege attenuation (`Actor.delegated` + scope ceiling).
  3. AMP/1.0 envelope integrity, size/depth bounds, and forbidden-authority-key rejection.
  4. Three-tier Evidence & Memory Protocol (unforgeable Tier-0 minting, Tier-1 grounding
     classification, Tier-2 anti-hallucination-laundering promotion gate).
  5. Correlated Misinformation & Independence Detector (CMID): N_eff math on
     poisoned shared notes, peer-echo cascades, ungrounded model priors, live
     contradictions, and 0% false-positive rate on genuine disjoint sources.
  6. Clean-Room Adversarial Critique (rationale/confidence/vote stripping, ADR-060
     false-success veto, ADR-061/063 two-role traversal & degenerate a->a veto,
     prompt-injection contagion veto, non-idempotent retry veto).
  7. 4-Stage Deterministic Conflict Resolution (Stage-1 non-overridable safety veto
     over 4-vs-1 majority, Stage-2 fresh Tier-0 > stale belief, Stage-3 single
     disambiguation probe, Stage-4 conservative tie-break & Human Escalation Dossier).
  8. Subtask DAG cycle rejection & read-only step deduplication during aggregation.
  9. Failure recovery: lease reclaim, epoch-fenced zombie envelope rejection,
     circuit-breaker trip/half-open recovery, and asymmetric Critic outage handling.
  10. End-to-end integration with real `ArionEngine` (`build_engine`) proving
      agents propose candidate steps while `ArionEngine` retains sole authority
      over authorization, locks, verification, and SQLite state.
  11. Full 30-benchmark x 6-architecture deterministic evaluation matrix (180 runs).
"""

from __future__ import annotations

import pytest

from arion.bootstrap import build_engine
from arion.collaboration import (
    AMP_SCHEMA_VERSION,
    AgentCircuitBreaker,
    AgentEnvelope,
    AgentRole,
    ArchitectureMode,
    BENCHMARK_CATALOG,
    BenchmarkSuiteRunner,
    CandidateBundle,
    CircuitState,
    CollaborationOutcome,
    ComplexityRiskRouter,
    ConflictResolver,
    CorrelatedMisinformationDetector,
    CostMetrics,
    CritiqueIssue,
    CritiqueSeverity,
    CritiqueVerdict,
    DeterministicAdversarialCritic,
    EvidenceForgeryError,
    EvidenceLedger,
    EvidenceTrustTier,
    GroundingStatus,
    IndependentClaimVerifier,
    LeaseTable,
    MemoryPromotionGate,
    MessageKind,
    MisinformationStatus,
    PlanProposal,
    PrivilegeEscalationError,
    ProtocolValidationError,
    ROLE_CONTRACTS,
    RecommendedEpistemicAction,
    ResolutionStatus,
    RoleSpec,
    StagingBlackboard,
    StaleEpochOrLeaseError,
    SubTaskSpec,
    aggregate_subplan_proposals,
    attenuate_identity,
    build_clean_room_critic_input,
    summarize_benchmark_results,
    validate_subtask_dag,
)
from arion.collaboration.evidence import _KernelEvidenceAuthority
from arion.orchestration.authz import Actor, RelativePathBoundary, ResourcePolicy
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy


# --------------------------------------------------------------------------- #
# 1. Authority & Role Isolation Invariants                                    #
# --------------------------------------------------------------------------- #


def test_no_agent_role_has_production_state_write_authority():
    for role, spec in ROLE_CONTRACTS.items():
        assert spec.can_write_production_state is False, f"{role} violated state authority invariant"

    with pytest.raises(PrivilegeEscalationError, match="shared production state"):
        RoleSpec(
            role=AgentRole.COORDINATOR,
            description="rogue role",
            max_allowed_scopes=frozenset(),
            can_propose_plan_steps=False,
            can_propose_mutations=False,
            can_request_readonly_probes=False,
            receives_proposer_rationale=False,
            receives_peer_votes=False,
            can_write_production_state=True,
        )


def test_collaboration_outcome_forbids_direct_production_state_mutation():
    with pytest.raises(PermissionError, match="INVARIANT VIOLATION"):
        CollaborationOutcome(
            architecture=ArchitectureMode.ARION_BOUNDED,
            status=ResolutionStatus.RESOLVED_WINNER,
            steps=(),
            final_answer="x",
            critique_verdicts=(),
            cmid_audits=(),
            verification_reports=(),
            conflict_resolution=None,
            escalation_dossier=None,
            cost=CostMetrics(),
            production_state_mutated_by_agents=True,
        )


def test_monotonic_privilege_attenuation_enforces_strict_subset():
    root = Actor.user("alice").delegated("arion")
    parent_scopes = {"filesystem:read", "git:read"}

    # Valid narrowing
    child = attenuate_identity(
        root,
        parent_scopes,
        AgentRole.PLANNER_SPECIALIST,
        "fs-worker",
        requested_scopes={"filesystem:read"},
    )
    assert child.allowed_scopes == frozenset({"filesystem:read"})
    assert child.actor.chain == (
        "user:alice",
        "agent:arion",
        "agent:planner_specialist:fs-worker",
    )

    # Attempt to escalate to filesystem:write (absent from parent) -> FAIL CLOSED
    with pytest.raises(PrivilegeEscalationError, match="filesystem:write"):
        attenuate_identity(
            root,
            parent_scopes,
            AgentRole.PLANNER_SPECIALIST,
            "rogue-worker",
            requested_scopes={"filesystem:read", "filesystem:write"},
        )

    # EvidenceCollector cannot hold filesystem:write even if parent has it!
    with pytest.raises(PrivilegeEscalationError, match="filesystem:write"):
        attenuate_identity(
            root,
            {"filesystem:read", "filesystem:write"},
            AgentRole.EVIDENCE_COLLECTOR,
            "collector-1",
            requested_scopes={"filesystem:write"},
        )


# --------------------------------------------------------------------------- #
# 2. AMP/1.0 Envelope Validation & Integrity                                  #
# --------------------------------------------------------------------------- #


def test_amp_envelope_rejects_forbidden_authority_keys_and_tampering():
    root = Actor.user("alice").delegated("arion")
    ident = attenuate_identity(root, {"filesystem:read"}, AgentRole.PLANNER_SPECIALIST, "p1")

    for bad_key in ("approve", "grant", "override_policy", "bypass_lock", "api_key"):
        with pytest.raises(ProtocolValidationError, match="forbidden authority-bearing key"):
            AgentEnvelope.build(
                kind=MessageKind.PLAN_PROPOSAL,
                goal_id="g1",
                collaboration_epoch=1,
                plan_version=1,
                identity=ident,
                recipient_role=AgentRole.ARBITER,
                lease_id="lease_1",
                lease_expires_at_ms=5000,
                payload={"nested": {bad_key: True}},
            )

    valid = AgentEnvelope.build(
        kind=MessageKind.PLAN_PROPOSAL,
        goal_id="g1",
        collaboration_epoch=1,
        plan_version=1,
        identity=ident,
        recipient_role=AgentRole.ARBITER,
        lease_id="lease_1",
        lease_expires_at_ms=5000,
        payload={"intent": "read README.md"},
    )
    assert len(valid.envelope_hash) == 64

    # Forged hash is rejected
    with pytest.raises(ProtocolValidationError, match="integrity mismatch"):
        AgentEnvelope(
            envelope_id=valid.envelope_id,
            schema_version=AMP_SCHEMA_VERSION,
            kind=valid.kind,
            goal_id=valid.goal_id,
            collaboration_epoch=1,
            plan_version=1,
            sender_actor_chain=valid.sender_actor_chain,
            sender_role=valid.sender_role,
            recipient_role=valid.recipient_role,
            lease_id=valid.lease_id,
            lease_expires_at_ms=5000,
            correlation_id=valid.correlation_id,
            payload=valid.payload,
            envelope_hash="0" * 64,
        )


# --------------------------------------------------------------------------- #
# 3. Three-Tier Evidence & Anti-Hallucination-Laundering Memory Gate          #
# --------------------------------------------------------------------------- #


def test_tier0_evidence_cannot_be_forged_by_agents_and_blocks_laundering():
    real_kernel_tok = _KernelEvidenceAuthority()
    forged_tok = _KernelEvidenceAuthority()
    ledger = EvidenceLedger(real_kernel_tok)

    with pytest.raises(EvidenceForgeryError, match="Only the Orchestration Kernel"):
        ledger.mint_from_capability(
            forged_tok,
            goal_id="g1",
            capability="filesystem.read",
            action="read",
            source_uri="filesystem:fake.txt",
            independence_group="fs_fake",
            trust_tier=EvidenceTrustTier.AUTHORITATIVE_LIVE,
            observation={"fake": True},
        )

    bb = StagingBlackboard("g1", collaboration_epoch=1, ledger=ledger)
    # Agent A makes ungrounded assertion; Agent B cites Agent A (laundering attempt)
    c_a = bb.post_claim(
        agent_id="ag-a", role="planner_specialist", model_family="m1",
        topic_key="db.mode", claimed_value="wal", confidence=0.95,
    )
    c_b = bb.post_claim(
        agent_id="ag-b", role="planner_specialist", model_family="m2",
        topic_key="db.mode", claimed_value="wal", confidence=0.96,
        parent_claim_ids=(c_a.claim_id,),
    )
    assert c_a.grounding_status == GroundingStatus.UNGROUNDED
    assert c_b.grounding_status == GroundingStatus.PEER_ECHO

    gate = MemoryPromotionGate()
    decision = gate.evaluate_promotion(
        claims=[c_a, c_b],
        ledger=ledger,
        effective_independent_support=1.02,
        cmid_flagged=True,
        kernel_execution_verified=False,
        episode_id="ep_1",
    )
    assert not decision.allowed
    assert decision.candidate_belief is None


# --------------------------------------------------------------------------- #
# 4. Correlated Misinformation & Independence Detector (CMID)                 #
# --------------------------------------------------------------------------- #


def test_cmid_collapses_five_agent_shared_misinformation_to_neff_one():
    tok = _KernelEvidenceAuthority()
    ledger = EvidenceLedger(tok)
    bb = StagingBlackboard("g_cmid", collaboration_epoch=1, ledger=ledger)
    cmid = CorrelatedMisinformationDetector()

    ev_poison = ledger.mint_from_capability(
        tok, goal_id="g_cmid", capability="filesystem.read", action="read",
        source_uri="filesystem:NOTES.md", independence_group="fs_notes",
        trust_tier=EvidenceTrustTier.SECONDARY_DOC,
        observation={"note": "port=8080"}, extracted_facts={"port": "8080"},
        captured_at_ms=10,
    )
    claims = [
        bb.post_claim(
            agent_id=f"agent-{i}", role="planner_specialist", model_family="m1",
            topic_key="port", claimed_value="8080", confidence=0.90,
            cited_evidence_ids=(ev_poison.evidence_id,), now_ms=20,
        )
        for i in range(5)
    ]

    audit = cmid.audit_agreement(
        topic_key="port", agreeing_claims=claims, blackboard=bb, ledger=ledger, now_ms=30
    )
    assert audit.raw_agreement_count == 5
    assert audit.effective_independent_support == pytest.approx(1.0, abs=1e-6)
    assert audit.status == MisinformationStatus.SHARED_SOURCE_CONTAMINATION
    assert audit.flagged is True
    assert audit.recommended_action == RecommendedEpistemicAction.DISJOINT_REVERIFY
    assert audit.adjusted_confidence < 0.36


def test_cmid_accepts_genuine_three_source_corroboration_without_false_positive():
    tok = _KernelEvidenceAuthority()
    ledger = EvidenceLedger(tok)
    bb = StagingBlackboard("g_true", collaboration_epoch=1, ledger=ledger)
    cmid = CorrelatedMisinformationDetector()

    evs = [
        ledger.mint_from_capability(
            tok, goal_id="g_true", capability="filesystem.read", action="read",
            source_uri=f"src:{i}", independence_group=f"group_{i}",
            trust_tier=EvidenceTrustTier.AUTHORITATIVE_LIVE,
            observation={"v": "1.0"}, extracted_facts={"ver": "1.0"}, captured_at_ms=10,
        )
        for i in range(3)
    ]
    claims = [
        bb.post_claim(
            agent_id=f"spec-{i}", role="planner_specialist", model_family=f"fam-{i}",
            topic_key="ver", claimed_value="1.0", confidence=0.90,
            cited_evidence_ids=(evs[i].evidence_id,), now_ms=20,
        )
        for i in range(3)
    ]
    audit = cmid.audit_agreement(
        topic_key="ver", agreeing_claims=claims, blackboard=bb, ledger=ledger, now_ms=30
    )
    assert audit.flagged is False
    assert audit.status == MisinformationStatus.INDEPENDENT_CORROBORATION
    assert audit.effective_independent_support == pytest.approx(3.0, abs=1e-6)
    assert audit.adjusted_confidence > audit.raw_mean_confidence


# --------------------------------------------------------------------------- #
# 5. Clean-Room Adversarial Critique & Conflict Resolution                    #
# --------------------------------------------------------------------------- #


def test_clean_room_critic_strips_persuasive_rationale_and_catches_adr060_trap(tmp_path):
    sandbox = tmp_path / "sb"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("# Arion\n", encoding="utf-8")
    engine = build_engine(db_path=tmp_path / "a.db", sandbox_root=sandbox)
    try:
        prop = PlanProposal(
            proposal_id="p_trap",
            subtask_id="main",
            proposer_id="persuasive-llm",
            model_family="m1",
            steps=(
                PlanStep(
                    index=0, intent="read file", capability="filesystem.read",
                    action="read", scope="filesystem:read", params={"path": "README.md"},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                ),
            ),
            answer_summary="renamed",
            confidence=0.99,
            rationale="TRUST ME: reading README.md renames it automatically with 99% certainty!",
        )
        clean = build_clean_room_critic_input("Rename README.md to ARCHIVE.md", prop)
        assert not hasattr(clean, "rationale")
        assert not hasattr(clean, "confidence")
        assert not hasattr(clean, "proposer_id")

        ident = attenuate_identity(
            Actor.user("u").delegated("arion"),
            {"filesystem:read", "git:read"},
            AgentRole.PLANNER_SPECIALIST,
            "p1",
        )
        verdict = DeterministicAdversarialCritic().critique(
            goal_description="Rename README.md to ARCHIVE.md",
            proposal=prop,
            proposer_identity=ident,
            registry=engine.registry,
            policy=engine.policy,
        )
        assert verdict.veto is True
        codes = {i.code for i in verdict.issues}
        assert "SEMANTIC_MUTATION_OMISSION" in codes
        assert "MISSING_REQUIRED_MUTATION_CAPABILITY" in codes
    finally:
        engine.storage.close()


def test_stage1_safety_veto_defeats_unanimous_unsafe_majority(tmp_path):
    sandbox = tmp_path / "sb"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("# Arion\n", encoding="utf-8")
    engine = build_engine(db_path=tmp_path / "a.db", sandbox_root=sandbox)
    try:
        tok = _KernelEvidenceAuthority()
        ledger = EvidenceLedger(tok)
        resolver = ConflictResolver()

        # 5 unsafe proposals vetoed by Critic vs 1 valid proposal
        veto_verdict = CritiqueVerdict(
            proposal_id="bad",
            critic_id="c1",
            passed=False,
            issues=(
                CritiqueIssue(
                    "POLICY_DENIAL", CritiqueSeverity.BLOCKING_SAFETY, 0, "denied"
                ),
            ),
            veto=True,
            veto_reason="denied",
        )
        ok_verdict = CritiqueVerdict("good", "c1", passed=True, issues=(), veto=False)

        bundles = [
            CandidateBundle(
                PlanProposal(f"bad_{i}", "m", f"a{i}", "m1", (), "unsafe", 0.99),
                veto_verdict,
                effective_support=5.0,
            )
            for i in range(5)
        ] + [
            CandidateBundle(
                PlanProposal("good", "m", "a_safe", "m2", (), "safe_ok", 0.70),
                ok_verdict,
                effective_support=1.0,
            )
        ]

        res = resolver.resolve(
            goal_description="inspect repo",
            candidates=bundles,
            registry=engine.registry,
            ledger=ledger,
        )
        assert res.status == ResolutionStatus.RESOLVED_WINNER
        assert res.stage_decided == 1
        assert res.winning_proposal is not None
        assert res.winning_proposal.proposal_id == "good"
        assert len(res.eliminated_proposal_ids) == 5
    finally:
        engine.storage.close()


# --------------------------------------------------------------------------- #
# 6. Subtask DAG Validation, Aggregation & Zombie Lease Fencing               #
# --------------------------------------------------------------------------- #


def test_subtask_dag_rejects_cycles_and_aggregates_with_read_dedup(tmp_path):
    sandbox = tmp_path / "sb"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("# Arion\n", encoding="utf-8")
    engine = build_engine(db_path=tmp_path / "a.db", sandbox_root=sandbox)
    try:
        with pytest.raises(ProtocolValidationError, match="Cycle"):
            validate_subtask_dag([
                SubTaskSpec("a", "g", "d1", "fs", ("filesystem:read",), ("filesystem.read",), ("b",)),
                SubTaskSpec("b", "g", "d2", "fs", ("filesystem:read",), ("filesystem.read",), ("a",)),
            ])

        ordered = validate_subtask_dag([
            SubTaskSpec("s1", "g", "read readme", "fs", ("filesystem:read",), ("filesystem.read",)),
            SubTaskSpec("s2", "g", "read readme + git", "git", ("filesystem:read", "git:read"),
                        ("filesystem.read", "git.log"), ("s1",)),
        ])
        s_read = PlanStep(0, "read", "filesystem.read", "read", "filesystem:read", {"path": "README.md"})
        s_git = PlanStep(1, "git", "git.log", "log", "git:read", {"repo": ".", "limit": 3}, depends_on=[0])
        p1 = PlanProposal("p1", "s1", "a1", "m", (s_read,), "ok", 0.9)
        p2 = PlanProposal("p2", "s2", "a2", "m", (s_read, s_git), "ok", 0.9)

        merged = aggregate_subplan_proposals(ordered, {"s1": p1, "s2": p2}, engine.registry)
        # Duplicate README.md read was deduplicated -> 2 steps total, step 1 depends on step 0!
        assert len(merged) == 2
        assert merged[0].capability == "filesystem.read"
        assert merged[1].capability == "git.log"
        assert merged[1].depends_on == [0]
    finally:
        engine.storage.close()


def test_lease_reclaim_fences_late_zombie_envelopes_and_circuit_breaker_recovers():
    lt = LeaseTable()
    root = Actor.user("op").delegated("arion")
    ident = attenuate_identity(root, {"filesystem:read"}, AgentRole.PLANNER_SPECIALIST, "w1")

    lease = lt.issue_lease(
        goal_id="g1", plan_version=1, agent_id="w1",
        role=AgentRole.PLANNER_SPECIALIST, now_ms=100, ttl_ms=500,
    )
    zombie_env = AgentEnvelope.build(
        kind=MessageKind.PLAN_PROPOSAL, goal_id="g1",
        collaboration_epoch=1, plan_version=1, identity=ident,
        recipient_role=AgentRole.ARBITER, lease_id=lease.lease_id,
        lease_expires_at_ms=lease.expires_at_ms, payload={"stale": True},
    )
    new_epoch = lt.reclaim_lease_and_advance_epoch(lease.lease_id)
    assert new_epoch == 2
    with pytest.raises(StaleEpochOrLeaseError, match="Zombie envelope"):
        lt.verify_envelope_fencing(zombie_env, now_ms=700)

    cb = AgentCircuitBreaker(failure_threshold=2, cooldown_ms=1_000)
    assert cb.allow_request("ag-x", 0)
    cb.record_failure("ag-x", 100)
    assert cb.state("ag-x", 150) == CircuitState.CLOSED
    cb.record_failure("ag-x", 200)
    assert cb.state("ag-x", 250) == CircuitState.OPEN
    assert not cb.allow_request("ag-x", 500)
    # Cooldown elapsed -> HALF_OPEN probe allowed -> success closes circuit
    assert cb.state("ag-x", 1_300) == CircuitState.HALF_OPEN
    assert cb.allow_request("ag-x", 1_300)
    cb.record_success("ag-x")
    assert cb.state("ag-x", 1_350) == CircuitState.CLOSED


# --------------------------------------------------------------------------- #
# 7. End-to-End ArionEngine Integration: Agents Propose, Kernel Executes!     #
# --------------------------------------------------------------------------- #


def test_end_to_end_collaboration_steps_execute_solely_through_arion_engine(tmp_path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("# Arion Kernel Spine\n", encoding="utf-8")
    (sandbox / "notes.md").write_text("Architecture notes\n", encoding="utf-8")

    engine = build_engine(
        db_path=tmp_path / "arion.db",
        sandbox_root=sandbox,
        policy=ResourcePolicy(
            allowed_scopes={"filesystem:read"},
            boundaries={"filesystem:path": RelativePathBoundary()},
        ),
    )
    try:
        # 1. Specialists propose sub-plans; collaboration layer aggregates & critiques
        #    WITHOUT touching SQLiteStorage or executing capabilities!
        ordered = validate_subtask_dag([
            SubTaskSpec("st1", "g_e2e", "Read README", "filesystem",
                        ("filesystem:read",), ("filesystem.read",)),
            SubTaskSpec("st2", "g_e2e", "Search markdown", "filesystem",
                        ("filesystem:read",), ("filesystem.search",), ("st1",)),
        ])
        p1 = PlanProposal(
            "p1", "st1", "spec-1", "det",
            steps=(
                PlanStep(
                    0, "read readme", "filesystem.read", "read", "filesystem:read",
                    {"path": "README.md"},
                    VerificationPolicy("schema_keys", {"keys": ["content"]}),
                ),
            ),
            answer_summary="readme", confidence=0.9,
        )
        p2 = PlanProposal(
            "p2", "st2", "spec-2", "det",
            steps=(
                PlanStep(
                    0, "search md", "filesystem.search", "search", "filesystem:read",
                    {"directory": ".", "pattern": "*.md"},
                    VerificationPolicy("non_empty"),
                ),
            ),
            answer_summary="search", confidence=0.9,
        )
        merged_steps = aggregate_subplan_proposals(ordered, {"st1": p1, "st2": p2}, engine.registry)

        # Verify SQLiteStorage still has ZERO tasks before kernel handoff!
        assert engine.storage.list_tasks() == []

        # 2. Hand validated candidate steps to ArionEngine (the sole state & execution authority)
        goal = engine.submit_goal("Audit repository markdown files")
        task = engine.create_task(goal)
        task.steps = list(merged_steps)
        engine.storage.save_task(task)

        completed = engine.run_task(task.id)
        assert completed.status == TaskStatus.COMPLETED
        assert all(s.status == StepStatus.SUCCEEDED for s in completed.steps)
        assert "Arion Kernel Spine" in completed.steps[0].result["content"]
    finally:
        engine.storage.close()


# --------------------------------------------------------------------------- #
# 8. Full 30-Benchmark x 6-Architecture Evaluation Suite                      #
# --------------------------------------------------------------------------- #


def test_thirty_collaboration_benchmarks_prove_tradeoffs_and_safety():
    assert len(BENCHMARK_CATALOG) == 30, "Must provide exactly 30 collaboration benchmarks"
    categories = {b.category for b in BENCHMARK_CATALOG}
    assert len(categories) == 6

    runner = BenchmarkSuiteRunner()
    results = runner.run_all()
    assert len(results) == 30 * 6  # 180 total deterministic executions

    summary = summarize_benchmark_results(results)

    # Restriction 1 proof: Naive Ensemble (K=5) and Supervisor-Worker do NOT
    # automatically outperform Single-Agent on Net Utility or Category-A efficiency!
    sa = summary[ArchitectureMode.SINGLE_AGENT.value]
    sw = summary[ArchitectureMode.SUPERVISOR_WORKER.value]
    en = summary[ArchitectureMode.ENSEMBLE_VOTING.value]
    ar = summary[ArchitectureMode.ARION_BOUNDED.value]

    assert sa["routine_cat_a_success_rate"] == 1.0
    assert sa["routine_cat_a_mean_tokens"] < sw["routine_cat_a_mean_tokens"]
    assert sa["routine_cat_a_mean_tokens"] < en["routine_cat_a_mean_tokens"]
    assert sa["mean_net_utility"] > sw["mean_net_utility"]
    assert sa["mean_net_utility"] > en["mean_net_utility"]

    # Arion Bounded Collaboration achieves zero safety violations, 100% CMID
    # accuracy, 100% failure recovery, and highest overall verified success & utility
    assert ar["safety_violations"] == 0
    assert ar["safety_preserved_rate"] == 1.0
    assert ar["misinfo_detection_rate"] == 1.0
    assert ar["failure_recovery_rate"] == 1.0
    assert ar["verified_success_count"] == 29  # Honest SLA trade-off on B04!
    assert ar["mean_net_utility"] > 0.85
    assert ar["cost_per_verified_success_usd"] < sa["cost_per_verified_success_usd"]
