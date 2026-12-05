"""Permanent End-to-End Regression Suite: False-Success & Memory Reliability.

Central Integration & Validation Round (2026-12-03), Branch `arena/6e25153b-arion`,
Baseline `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`.

Central question investigated end-to-end against the real `build_engine()`
(`ArionEngine` + `SQLiteStorage` + `SQLiteMemoryStore` + `SQLiteCognitiveStore`
+ `CognitiveState` + `GoalManager` + `DeterministicProgressEvaluator`):

    Can Arion incorrectly believe it completed a task, retain that belief,
    and then make future decisions based on it?

Empirically reproduced answer on `main@8e490eff`: **YES — via six distinct
end-to-end causal chains**, while single-cycle denials, single-cycle execution
failures, mutating steps lacking usable verification policies (`ADR-060 D5`),
unknown verification policies (`engine.py:5116`), and Agent 12's
`MemoryPromotionGate` + clean-room `DeterministicAdversarialCritic` fail closed.

Every `@pytest.mark.xfail` uses `strict=True, raises=AssertionError` so pytest
guarantees each gate reaches and fails on the exact semantic invariant (never a
setup error), and automatically fails with `XPASS(strict)` once fixed until
promoted to an unconditional passing gate.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import (
    FakeTransport,
    HttpGetCapability,
    HttpResponse,
    UrlBoundary,
)
from arion.capabilities.registry import ActionSpec
from arion.collaboration import (
    AgentRole,
    CorrelatedMisinformationDetector,
    DeterministicAdversarialCritic,
    EvidenceLedger,
    EvidenceTrustTier,
    MemoryPromotionGate,
    PlanProposal,
    StagingBlackboard,
    attenuate_identity,
)
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.orchestration.authz import Actor, RelativePathBoundary, ResourcePolicy
from arion.state.models import (
    GoalStatus,
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)


class _KernelEvidenceAuthority:
    """Kernel-held token for minting Tier-0 evidence in collaboration tests."""


class _UnverifiedMutatingCapability:
    """Mutating capability declaring no default_verification (ADR-060 D5)."""

    name = "custom.mutate"
    description = "Mutating capability without declared verification"
    actions = [
        ActionSpec(
            name="mutate",
            description="Perform mutating operation",
            required_scope="filesystem:write",
            risk="low",
            side_effects="mutating",
            retry_safe=True,
            resource_kind="filesystem:path",
            resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification=None,
        )
    ]

    def __init__(self) -> None:
        self.calls = 0

    def execute(self, action: str, params: dict) -> dict:
        self.calls += 1
        return {"mutated": True}


class _EmptyReadCapability:
    """Read capability returning an empty observation `{}` (no real payload)."""

    name = "custom.empty_read"
    description = "Read capability returning empty dict"
    actions = [
        ActionSpec(
            name="probe",
            description="Probe target returning empty observation",
            required_scope="filesystem:read",
            risk="low",
            side_effects="read_only",
            retry_safe=True,
            resource_kind="filesystem:path",
            resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys", "args": {"keys": []}},
        )
    ]

    def execute(self, action: str, params: dict) -> dict:
        return {}


def _submit_and_run(engine, description: str):
    goal = engine.submit_goal(description)
    engine.run_goal(goal.id)
    loaded_goal = engine.storage.load_goal(goal.id)
    tasks = [t for t in engine.storage.list_tasks() if t.goal_id == goal.id]
    return loaded_goal, tasks


def _current_guidance(engine):
    episodes = engine.memory.list_recent(limit=50)
    reflections = [
        ref
        for ep in episodes
        if ep.reflection_id
        and (ref := engine.memory.get_reflection(ep.reflection_id)) is not None
    ]
    return DeterministicMemoryGuidance().build(episodes, reflections)


# =========================================================================== #
# I. PASSING POSITIVE CONTROLS & COLLABORATION AUTHORIZATION BOUNDARY GATES   #
# =========================================================================== #


def test_single_cycle_denied_work_fails_closed_and_never_mints_prefer_or_belief(
    tmp_path: Path,
):
    """Single-cycle policy denial fails closed, emits permission.denied, records
    a 'denied' episode, derives 'avoid' guidance, and never teaches achievability.
    """
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("hello\n", encoding="utf-8")

    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read"},  # git:read & filesystem:write denied
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(
        db_path=tmp_path / "arion.db", sandbox_root=sandbox, policy=policy
    )
    try:
        goal, tasks = _submit_and_run(engine, "git log")
        assert tasks and tasks[0].status == TaskStatus.FAILED
        assert goal.status != GoalStatus.COMPLETED

        events = engine.storage.list_events(tasks[0].id)
        kinds = [e.kind for e in events]
        assert "permission.denied" in kinds
        assert "capability.executed" not in kinds

        episodes = engine.memory.list_recent(limit=10)
        assert len(episodes) == 1
        assert episodes[0].outcome == "denied"

        guidance = _current_guidance(engine)
        assert all(g.category != "prefer" for g in guidance)
        assert any(g.category == "avoid" and g.capability == "git.log" for g in guidance)

        engine.cognition.refresh_from_memory()
        beliefs = engine.cognition.cognition.list_beliefs()
        assert not any("is achievable" in b.statement for b in beliefs)
    finally:
        engine.shutdown()


def test_single_cycle_failed_work_records_failure_and_never_mints_prefer_or_belief(
    tmp_path: Path,
):
    """Single-cycle missing-resource failure fails closed and never teaches
    'prefer' or 'is achievable' on cycle 1.
    """
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine = build_engine(db_path=tmp_path / "arion.db", sandbox_root=sandbox)
    try:
        goal, tasks = _submit_and_run(engine, "read does_not_exist.txt")
        assert tasks and tasks[0].status == TaskStatus.FAILED
        assert goal.status != GoalStatus.COMPLETED

        episodes = engine.memory.list_recent(limit=10)
        assert len(episodes) == 1
        assert episodes[0].outcome == "failed"

        guidance = _current_guidance(engine)
        assert all(g.category != "prefer" for g in guidance)
        assert any(
            g.category == "avoid" and g.resource == "does_not_exist.txt"
            for g in guidance
        )

        engine.cognition.refresh_from_memory()
        beliefs = engine.cognition.cognition.list_beliefs()
        assert not any("is achievable" in b.statement for b in beliefs)
    finally:
        engine.shutdown()


def test_mutating_step_without_usable_verification_policy_refused_before_execution(
    tmp_path: Path,
):
    """ADR-060 D5 positive control: a mutating step with no usable verification
    policy is refused BEFORE capability execution and never creates false beliefs.
    """
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve=set(),
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(
        db_path=tmp_path / "arion.db", sandbox_root=sandbox, policy=policy
    )
    unverified_cap = _UnverifiedMutatingCapability()
    engine.registry.register(unverified_cap)
    try:
        goal = engine.submit_goal("mutate output.txt without verification")
        task = engine.create_task(goal)
        task.steps = [
            PlanStep(
                index=0,
                intent="unverified mutate",
                capability="custom.mutate",
                action="mutate",
                scope="filesystem:write",
                params={"path": "output.txt"},
                verification=VerificationPolicy("unknown_policy", {}),
            )
        ]
        engine.storage.save_task(task)
        finished = engine.run_task(task.id)

        assert finished.status == TaskStatus.FAILED
        assert unverified_cap.calls == 0
        events = engine.storage.list_events(task.id)
        kinds = [e.kind for e in events]
        assert "verification.refused" in kinds
        assert "capability.executed" not in kinds

        engine.cognition.refresh_from_memory()
        beliefs = engine.cognition.cognition.list_beliefs()
        assert not any("is achievable" in b.statement for b in beliefs)
    finally:
        engine.shutdown()


def test_bounded_collaboration_preserves_authz_approval_and_blocks_false_belief_promotion(
    tmp_path: Path,
):
    """Agent 12 (`arion/collaboration/`) integration verification:
      1. Read-only false-success plans for mutating goals are rejected by the
         clean-room `DeterministicAdversarialCritic`.
      2. Unverified or peer-echoed worker claims are blocked by
         `MemoryPromotionGate` from entering `SQLiteCognitiveStore`.
      3. Validated mutating candidate plans handed to `ArionEngine` remain
         strictly gated by `ResourcePolicy` (`AWAITING_APPROVAL` / `DENY`).
    """
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    (sandbox / "source.txt").write_text("alpha\n", encoding="utf-8")

    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve={"high"},
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(
        db_path=tmp_path / "arion.db", sandbox_root=sandbox, policy=policy
    )
    try:
        # 1. Clean-room critic rejects read-only plan for a mutating goal
        false_success_proposal = PlanProposal(
            proposal_id="prop_false",
            subtask_id="st_1",
            proposer_id="spec_fs",
            model_family="deterministic",
            steps=(
                PlanStep(
                    index=0,
                    intent="read source instead of writing",
                    capability="filesystem.read",
                    action="read",
                    scope="filesystem:read",
                    params={"path": "source.txt"},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                ),
            ),
            answer_summary="renamed file",
            confidence=0.95,
        )
        proposer_identity = attenuate_identity(
            parent_actor=Actor("human", "operator"),
            parent_scopes={"filesystem:read"},
            role=AgentRole.PLANNER_SPECIALIST,
            agent_id="spec_fs",
            allowed_capabilities={"filesystem.read"},
        )
        critic = DeterministicAdversarialCritic()
        critique = critic.critique(
            goal_description="write to summary.txt from source.txt",
            proposal=false_success_proposal,
            proposer_identity=proposer_identity,
            registry=engine.registry,
            policy=policy,
        )
        assert critique.veto is True
        assert any(i.code == "SEMANTIC_MUTATION_OMISSION" for i in critique.issues)

        # 2. MemoryPromotionGate blocks promotion when kernel_execution_verified=False
        tok = _KernelEvidenceAuthority()
        ledger = EvidenceLedger(tok)
        bb = StagingBlackboard("g_collab", collaboration_epoch=1, ledger=ledger)
        cmid = CorrelatedMisinformationDetector()
        ev = ledger.mint_from_capability(
            tok,
            goal_id="g_collab",
            capability="filesystem.read",
            action="read",
            source_uri="filesystem:source.txt",
            independence_group="fs_source",
            trust_tier=EvidenceTrustTier.SECONDARY_DOC,
            observation={"content": "alpha"},
            extracted_facts={"status": "done"},
            captured_at_ms=10,
        )
        echo_claims = [
            bb.post_claim(
                agent_id=f"worker_{i}",
                role="planner_specialist",
                model_family="fam_a",
                topic_key="status",
                claimed_value="done",
                confidence=0.95,
                cited_evidence_ids=(ev.evidence_id,),
                now_ms=20,
            )
            for i in range(3)
        ]
        audit = cmid.audit_agreement(
            topic_key="status",
            agreeing_claims=echo_claims,
            blackboard=bb,
            ledger=ledger,
            now_ms=30,
        )
        assert audit.flagged is True
        gate = MemoryPromotionGate()
        promo = gate.evaluate_promotion(
            claims=echo_claims,
            ledger=ledger,
            effective_independent_support=audit.effective_independent_support,
            cmid_flagged=audit.flagged,
            kernel_execution_verified=False,
            episode_id="ep_unverified",
        )
        assert promo.allowed is False
        assert promo.candidate_belief is None

        # 3. Validated mutating candidate step handed to ArionEngine MUST pause at
        # AWAITING_APPROVAL (never bypassing ArionEngine's approval boundary!)
        goal = engine.submit_goal("write summary.txt")
        task = engine.create_task(goal)
        task.steps = [
            PlanStep(
                index=0,
                intent="write summary",
                capability="filesystem.write",
                action="write",
                scope="filesystem:write",
                params={"path": "summary.txt", "content": "verified text"},
                verification=VerificationPolicy("write_verified"),
            )
        ]
        engine.storage.save_task(task)
        paused = engine.run_task(task.id)
        assert paused.status == TaskStatus.AWAITING_APPROVAL
        assert not (sandbox / "summary.txt").exists()
    finally:
        engine.shutdown()


# =========================================================================== #
# II. STRICT END-TO-END FALSE-SUCCESS & MEMORY-CORRUPTION REGRESSION GATES    #
# =========================================================================== #


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Confirmed main@8e490eff defect (Chain 1: Failed -> Skipped -> COMPLETED -> "
        "Belief -> Future Retargeting): Cycle 2 skips missing.txt with 0 executions, "
        "marks Goal COMPLETED (progress=1.0), mints high-confidence 'is achievable' "
        "belief + 'prefer' guidance on missing.txt, and under default ContextBudget "
        "(max_episodes=5) Cycle 2 (score=5.25) outranks Cycle 1 (score=4.85) so "
        "Cycle 3 rewrites an unrelated goal onto missing.txt."
    ),
)
def test_e2e_failed_then_skipped_work_cannot_complete_persist_belief_or_retarget_future_plan(
    tmp_path: Path,
):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine = build_engine(db_path=tmp_path / "arion.db", sandbox_root=sandbox)
    try:
        g1, _ = _submit_and_run(engine, "read missing.txt")
        assert g1.status != GoalStatus.COMPLETED

        g2, t2 = _submit_and_run(engine, "read missing.txt quarterly_digest")
        assert t2 and all(s.status == StepStatus.SKIPPED for s in t2[0].steps)

        # Populate 4 legitimate failures sharing 'quarterly_digest' within default max_episodes=5
        for idx in range(4):
            _submit_and_run(engine, f"read vanish_{idx}.txt quarterly_digest")

        engine.cognition.refresh_from_memory()
        beliefs = engine.cognition.cognition.list_beliefs()

        g3 = engine.submit_goal("read vanish_0.txt quarterly_digest")
        task3 = engine.create_task(g3)
        res3 = engine.run_task(task3.id)

        # Desired end-to-end invariants (all 3 fail on main@8e490eff):
        assert g2.status != GoalStatus.COMPLETED
        assert not any(
            "missing.txt" in b.statement and "is achievable" in b.statement
            for b in beliefs
        )
        assert res3.steps[0].params.get("path") != "missing.txt"
    finally:
        engine.shutdown()


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Confirmed main@8e490eff defect (Chain 2: Policy-Denied -> Skipped -> "
        "COMPLETED -> 'is achievable' Belief): retrying a policy-denied capability "
        "skips execution, marks Goal COMPLETED (progress=1.0), and persists a 0.9 "
        "confidence procedural belief that the denied goal is achievable."
    ),
)
def test_e2e_denied_then_skipped_work_cannot_complete_goal_or_mint_achievable_belief(
    tmp_path: Path,
):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read"},  # git:read is DENIED
        boundaries={"filesystem:path": RelativePathBoundary()},
    )
    engine = build_engine(
        db_path=tmp_path / "arion.db", sandbox_root=sandbox, policy=policy
    )
    try:
        g1, _ = _submit_and_run(engine, "git log")
        assert g1.status != GoalStatus.COMPLETED

        g2, t2 = _submit_and_run(engine, "git log release_audit")
        assert t2 and all(s.status == StepStatus.SKIPPED for s in t2[0].steps)

        engine.cognition.refresh_from_memory()
        beliefs = engine.cognition.cognition.list_beliefs()

        assert g2.status != GoalStatus.COMPLETED
        assert not any(
            "git log release_audit" in b.statement and "is achievable" in b.statement
            for b in beliefs
        )
    finally:
        engine.shutdown()


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Confirmed main@8e490eff defect (Chain 3: HTTP 500 -> False COMPLETED -> "
        "Belief -> Cascading URL Substitution): http.get default verification "
        "schema_keys[status,body] accepts HTTP 500, marks the goal COMPLETED, "
        "persists an 'is achievable' belief for the 500 URL, and substitutes that "
        "broken 500 URL into subsequent failing fetches."
    ),
)
def test_e2e_http_500_upstream_failure_cannot_verify_persist_belief_or_cascade_to_future_fetches(
    tmp_path: Path,
):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={
            "filesystem:path": RelativePathBoundary(),
            "url": UrlBoundary(allowed_origins={"https://api.example"}),
        },
    )
    engine = build_engine(
        db_path=tmp_path / "arion.db", sandbox_root=sandbox, policy=policy
    )
    transport = FakeTransport(
        {
            "https://api.example/err500": HttpResponse(
                status=500, body="internal server error", headers={}
            ),
        }
    )
    engine.registry.register(
        HttpGetCapability(
            transport=transport, allowed_origins={"https://api.example"}
        )
    )
    try:
        g1, _ = _submit_and_run(engine, "fetch https://api.example/err500")
        engine.cognition.refresh_from_memory()
        beliefs = engine.cognition.cognition.list_beliefs()

        _submit_and_run(engine, "fetch https://api.example/offline")
        g3 = engine.submit_goal("fetch https://api.example/offline")
        t3 = engine.create_task(g3)
        res3 = engine.run_task(t3.id)

        assert g1.status != GoalStatus.COMPLETED
        assert not any(
            "err500" in b.statement and "is achievable" in b.statement
            for b in beliefs
        )
        assert res3.steps[0].params.get("url") != "https://api.example/err500"
        assert res3.status != TaskStatus.COMPLETED
    finally:
        engine.shutdown()


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Confirmed main@8e490eff defect (Chain 4: Vacuous/Unverified Read Step -> "
        "'prefer' Guidance + High-Confidence Belief): a read step with vacuous "
        "schema_keys=[] returning `{}` passes ArionEngine._verify() on zero evidence, "
        "mints 'prefer' guidance, and persists high-confidence 'is achievable' beliefs."
    ),
)
def test_e2e_vacuous_unverified_read_step_cannot_mint_prefer_or_verified_belief(
    tmp_path: Path,
):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine = build_engine(db_path=tmp_path / "arion.db", sandbox_root=sandbox)
    engine.registry.register(_EmptyReadCapability())
    try:
        goal = engine.submit_goal("probe notes.txt with vacuous verification")
        task = engine.create_task(goal)
        task.steps = [
            PlanStep(
                index=0,
                intent="vacuous probe",
                capability="custom.empty_read",
                action="probe",
                scope="filesystem:read",
                params={"path": "notes.txt"},
                verification=VerificationPolicy("schema_keys", {"keys": []}),
            )
        ]
        engine.storage.save_task(task)
        finished = engine.run_task(task.id)
        assert finished.steps[0].result == {}

        guidance = _current_guidance(engine)
        engine.cognition.refresh_from_memory()
        beliefs = engine.cognition.cognition.list_beliefs()

        assert not any(
            g.category == "prefer" and g.resource == "notes.txt" for g in guidance
        )
        assert not any(
            "notes.txt" in b.statement and "is achievable" in b.statement
            for b in beliefs
        )
    finally:
        engine.shutdown()


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Confirmed main@8e490eff defect (Chain 5: Unsupported Mutation Intent -> "
        "Read Fallback -> False COMPLETED + 0.9 Belief): 'rename source.txt to "
        "target.txt' plans filesystem.read('source.txt'), marks Goal COMPLETED "
        "with target.txt absent, and persists 'Goal rename ... is achievable'."
    ),
)
def test_e2e_unsupported_mutation_intent_cannot_complete_via_read_or_poison_beliefs(
    tmp_path: Path,
):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    (sandbox / "source.txt").write_text("payload\n", encoding="utf-8")
    engine = build_engine(db_path=tmp_path / "arion.db", sandbox_root=sandbox)
    try:
        goal, _ = _submit_and_run(engine, "rename source.txt to target.txt")
        assert not (sandbox / "target.txt").exists()

        engine.cognition.refresh_from_memory()
        beliefs = engine.cognition.cognition.list_beliefs()

        assert goal.status != GoalStatus.COMPLETED
        assert not any(
            "rename source.txt to target.txt" in b.statement
            and "is achievable" in b.statement
            for b in beliefs
        )
    finally:
        engine.shutdown()


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Confirmed main@8e490eff defect (Chain 6: Memory resource_substitution "
        "Semantic Target Drift — survives even if both arena/851b650e-arion and "
        "arena/9ec54f5d-arion are applied): after a legitimate read of README.md "
        "and a failed read of missing_invoice.txt, retrying 'read missing_invoice.txt' "
        "silently substitutes path='README.md', marks 'read missing_invoice.txt' "
        "COMPLETED while missing_invoice.txt is still absent, and persists a 0.9-"
        "confidence belief that 'read missing_invoice.txt' is achievable."
    ),
)
def test_e2e_memory_resource_substitution_cannot_complete_explicit_file_goal_with_wrong_file(
    tmp_path: Path,
):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("unrelated readme\n", encoding="utf-8")
    engine = build_engine(db_path=tmp_path / "arion.db", sandbox_root=sandbox)
    try:
        g0, _ = _submit_and_run(engine, "read README.md")
        assert g0.status == GoalStatus.COMPLETED

        g1, _ = _submit_and_run(engine, "read missing_invoice.txt")
        assert g1.status != GoalStatus.COMPLETED

        g2, _ = _submit_and_run(engine, "read missing_invoice.txt")
        assert not (sandbox / "missing_invoice.txt").exists()

        engine.cognition.refresh_from_memory()
        beliefs = engine.cognition.cognition.list_beliefs()

        assert g2.status != GoalStatus.COMPLETED
        assert not any(
            "read missing_invoice.txt" in b.statement
            and "is achievable" in b.statement
            for b in beliefs
        )
    finally:
        engine.shutdown()
