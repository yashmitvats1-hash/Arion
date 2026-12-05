"""Agent 12 — Round 4 (Issue #61): Post-Gate Backlog Maintenance Probes (`P11`, `X12`..`X14`).

Pins the new Round 4 normative contract & safety-gate deltas from Issue #61
onto `arion/collaboration/**` without touching any `arion/` production files
or shared gate modules:
  - `P11` (PASS control): `arion/collaboration/` remains strictly isolated (`0` external
    imports in `arion/`, no live orchestrator class/entrypoint).
  - `X12` (`F-COL-12`, strict xfail): Agent 22 / Agent 3 `V-AUTH-1b`, `V-AUTH-2`, `V-AUTH-2c` —
    `is_verification_policy_non_vacuous` accepts whitespace/non-string `schema_keys.keys`,
    and `classify_executed_step_outcome` / `EvidenceLedger` classify `{"ok": False}` and
    `{"error": "..."}` non-HTTP observations as `SUCCEEDED`.
  - `X13` (`F-COL-13`, strict xfail): Agent 3 `D-4` / `OBS-1..4` — `IndependentClaimVerifier.verify_disjoint`
    returns `verified=True` when two fresh `AUTHORITATIVE_LIVE` Tier-0 observations directly
    contradict each other on the same `topic_key`, instead of failing closed.
  - `X14` (`F-COL-14`, strict xfail): Agent 19 `F07b` — `HumanEscalationDossier` omits ordered
    complete `(role, kind, canonical_identity)` multi-resource bindings for competing two-role
    mutations (`source` -> `dest`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

import arion.collaboration as collab_pkg
from arion.capabilities.registry import ActionSpec, CapabilityRegistry, ResourceRole
from arion.collaboration.canonical_contracts import (
    CanonicalStepOutcome,
    classify_executed_step_outcome,
    is_verification_policy_non_vacuous,
)
from arion.collaboration.conflict import (
    CandidateBundle,
    ConflictResolver,
    ResolutionStatus,
)
from arion.collaboration.evidence import (
    EvidenceLedger,
    EvidenceTrustTier,
    _KernelEvidenceAuthority,
)
from arion.collaboration.protocol import CritiqueVerdict, PlanProposal
from arion.collaboration.verification import IndependentClaimVerifier
from arion.state.models import PlanStep, VerificationPolicy


class _TwoRoleMoveFixtureCap:
    name = "filesystem.move_fixture"
    description = "Two-role move fixture for F07b dossier verification"
    actions = [
        ActionSpec(
            name="move",
            description="Move source to dest",
            required_scope="filesystem:write",
            param_schema={
                "source": {"type": "string", "required": True},
                "dest": {"type": "string", "required": True},
            },
            risk="high",
            side_effects="mutating",
            reversible=True,
            idempotent=False,
            retry_safe=False,
            resources=[
                ResourceRole(role="source", kind="filesystem:path"),
                ResourceRole(role="dest", kind="filesystem:path"),
            ],
        )
    ]

    def execute(self, action: str, params: dict) -> dict:
        return {"moved": True}


def test_p11_no_live_collaboration_orchestrator_or_spine_integration_present() -> None:
    """P11: Confirm Issue #61 deferred-lane rule: no live CollaborationOrchestrator / swarm loop
    was added to `arion.collaboration`, and `arion/` outside `arion/collaboration/` remains clean."""
    exported = set(getattr(collab_pkg, "__all__", ()))
    forbidden_live_swarm_symbols = {
        "CollaborationOrchestrator",
        "LiveSwarmRunner",
        "AutonomousAgentLoop",
        "MultiAgentDaemon",
    }
    assert exported.isdisjoint(forbidden_live_swarm_symbols)

    arion_root = Path(__file__).resolve().parents[1] / "arion"
    non_collab_files = [
        p for p in arion_root.rglob("*.py") if "collaboration" not in p.parts
    ]
    assert len(non_collab_files) >= 40
    for py_file in non_collab_files:
        src = py_file.read_text(encoding="utf-8")
        assert "arion.collaboration" not in src, f"Unexpected reference in {py_file}"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "F-COL-12 (Issue #61 / Agent 22 / Agent 3 V-AUTH-1b,2,2c): collaboration classifiers "
        "accept blank/non-string schema_keys.keys and classify {'ok': False} / {'error': 'boom'} "
        "non-HTTP observations as SUCCEEDED."
    ),
)
def test_x12_blank_schema_keys_and_error_shaped_observations_fail_open() -> None:
    # Precondition / positive control: valid schema_keys with non-empty string key is True
    assert is_verification_policy_non_vacuous(
        VerificationPolicy(policy="schema_keys", args={"keys": ["content"]})
    ) is True

    # 1. Malformed schema_keys.keys: empty/whitespace strings and non-string ints
    blank_keys_accepted = is_verification_policy_non_vacuous(
        VerificationPolicy(policy="schema_keys", args={"keys": ["", "   "]})
    )
    int_keys_accepted = is_verification_policy_non_vacuous(
        VerificationPolicy(policy="schema_keys", args={"keys": [123]})
    )

    # 2. Explicit ok=False and top-level error-shaped dict on non-HTTP capability
    out_ok_false, _ = classify_executed_step_outcome(
        capability="filesystem.read",
        action="read",
        verification=VerificationPolicy(policy="non_empty", args={}),
        verification_passed=True,
        observation={"ok": False, "content": "partial"},
        attempts=1,
    )
    out_err_dict, _ = classify_executed_step_outcome(
        capability="filesystem.read",
        action="read",
        verification=VerificationPolicy(policy="non_empty", args={}),
        verification_passed=True,
        observation={"error": "disk_io_failure"},
        attempts=1,
    )

    kernel = _KernelEvidenceAuthority()
    ledger = EvidenceLedger(kernel)
    ev_err = ledger.mint_from_capability(
        kernel,
        goal_id="g-x12",
        capability="filesystem.read",
        action="read",
        source_uri="filesystem:bad.txt",
        independence_group="fs_live",
        trust_tier=EvidenceTrustTier.AUTHORITATIVE_LIVE,
        observation={"ok": False, "error": "read_failed"},
        captured_at_ms=100,
    )

    assert (
        not blank_keys_accepted
        and not int_keys_accepted
        and out_ok_false == CanonicalStepOutcome.FAILED
        and out_err_dict == CanonicalStepOutcome.FAILED
        and not ev_err.is_verified_success()
    ), (
        f"Fail-open on Issue #61 verification rules: blank_keys_accepted={blank_keys_accepted}, "
        f"int_keys_accepted={int_keys_accepted}, out_ok_false={out_ok_false}, "
        f"out_err_dict={out_err_dict}, ev_err.is_verified_success={ev_err.is_verified_success()}"
    )


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "F-COL-13 (Issue #61 / Agent 3 D-4 OBS-1..4): IndependentClaimVerifier.verify_disjoint "
        "returns verified=True when two fresh AUTHORITATIVE_LIVE observations disagree on the same topic."
    ),
)
def test_x13_conflicting_authoritative_live_observations_certified_verified_instead_of_fail_closed() -> None:
    kernel = _KernelEvidenceAuthority()
    ledger = EvidenceLedger(kernel)

    # Two distinct, fresh AUTHORITATIVE_LIVE sources report contradictory values for service.port
    ev1 = ledger.mint_from_capability(
        kernel,
        goal_id="g-x13",
        capability="filesystem.read",
        action="read",
        source_uri="filesystem:config_primary.json",
        independence_group="cfg_primary",
        trust_tier=EvidenceTrustTier.AUTHORITATIVE_LIVE,
        observation={"port": 8080},
        extracted_facts={"service.port": "8080"},
        captured_at_ms=100,
    )
    ev2 = ledger.mint_from_capability(
        kernel,
        goal_id="g-x13",
        capability="filesystem.read",
        action="read",
        source_uri="filesystem:config_replica.json",
        independence_group="cfg_replica",
        trust_tier=EvidenceTrustTier.AUTHORITATIVE_LIVE,
        observation={"port": 9443},
        extracted_facts={"service.port": "9443"},
        captured_at_ms=105,
    )
    assert ev1.is_fresh(110) and ev2.is_fresh(110)

    report = IndependentClaimVerifier().verify_disjoint(
        topic_key="service.port",
        excluded_independence_groups=set(),
        ledger=ledger,
        now_ms=110,
    )

    assert report.verified is False, (
        f"Expected conflicting AUTHORITATIVE_LIVE observations (8080 vs 9443) to fail closed "
        f"(verified=False per Agent 3 OBS-1..4), but got verified={report.verified}, "
        f"authoritative_value={report.authoritative_value!r}"
    )


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "F-COL-14 (Issue #61 / Agent 19 F07b): HumanEscalationDossier omits ordered complete "
        "(role, kind, canonical_identity) multi-resource bindings and approval digests."
    ),
)
def test_x14_human_escalation_dossier_omits_f07b_ordered_multi_resource_bindings() -> None:
    reg = CapabilityRegistry()
    reg.register(_TwoRoleMoveFixtureCap())
    ledger = EvidenceLedger(_KernelEvidenceAuthority())

    step_a = PlanStep(
        index=0,
        intent="Move draft to archive_a",
        capability="filesystem.move_fixture",
        action="move",
        scope="filesystem:write",
        params={"source": "draft.md", "dest": "archive_a.md"},
        verification=VerificationPolicy(policy="non_empty", args={}),
        max_attempts=1,
    )
    step_b = PlanStep(
        index=0,
        intent="Move draft to archive_b",
        capability="filesystem.move_fixture",
        action="move",
        scope="filesystem:write",
        params={"source": "draft.md", "dest": "archive_b.md"},
        verification=VerificationPolicy(policy="non_empty", args={}),
        max_attempts=1,
    )
    res = ConflictResolver(contested_mutation_margin=0.12).resolve(
        goal_description="Archive draft.md",
        candidates=[
            CandidateBundle(
                PlanProposal("pa", "s", "ag1", "m1", (step_a,), "move to archive_a.md", 0.85),
                CritiqueVerdict("pa", "c1", True, (), False),
            ),
            CandidateBundle(
                PlanProposal("pb", "s", "ag2", "m2", (step_b,), "move to archive_b.md", 0.84),
                CritiqueVerdict("pb", "c1", True, (), False),
            ),
        ],
        registry=reg,
        ledger=ledger,
    )
    assert res.status == ResolutionStatus.ESCALATE_HUMAN_APPROVAL
    assert res.escalation_dossier is not None

    dossier_items = res.escalation_dossier.competing_proposals
    assert len(dossier_items) == 2
    has_bound_resource_roles = all(
        "bound_resources" in item or "resource_roles" in item
        for item in dossier_items
    )

    assert has_bound_resource_roles, (
        "HumanEscalationDossier competing_proposals lack F07b ordered complete "
        f"(role, kind, canonical_identity) resource bindings; keys={sorted(dossier_items[0].keys())}"
    )
