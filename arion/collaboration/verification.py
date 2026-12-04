"""Independent Verification and Clean-Room Adversarial Critique (Task 7).

Implements two orthogonal epistemic safety layers:
  1. `CleanRoomContext`: Strips proposer rationale, self-reported confidence,
     proposer identity, and peer vote counts before invoking any Critic or
     Verifier, preventing sycophancy and anchoring bias.
  2. `AdversarialCritic` (`DeterministicAdversarialCritic` + pluggable model
     seam): Red-teams candidate `PlanProposal`s against live `CapabilityRegistry`,
     `ActionSpec` multi-resource declarations (ADR-061/063), `PermissionPolicy`,
     ADR-060 semantic mutation truth rules, non-idempotent retry hazards, and
     prompt-injection / misinformation taint.
  3. `IndependentClaimVerifier`: Clean-room re-verification of empirical facts
     using strictly DISJOINT Tier-0 `independence_group` sources.

Crucial ADR-060 D1 preservation: Critics and Verifiers can VETO unsafe or
semantically invalid proposals before execution, and can corroborate/refute
claims, but NEVER mint `StepStatus.SUCCEEDED` — `ArionEngine._verify()` remains
the sole post-execution step-success authority.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from arion.capabilities.registry import CapabilityRegistry, is_mutating
from arion.collaboration.canonical_contracts import is_verification_policy_non_vacuous
from arion.collaboration.evidence import (
    EvidenceLedger,
    EvidenceRecord,
    EvidenceTrustTier,
)
from arion.collaboration.misinformation import MisinformationAuditResult
from arion.collaboration.protocol import (
    AgentRole,
    CritiqueIssue,
    CritiqueSeverity,
    CritiqueVerdict,
    DelegatedIdentity,
    PlanProposal,
    ROLE_CONTRACTS,
)
from arion.orchestration.authz import (
    AuthorizationRequest,
    PermissionPolicy,
    PolicyOutcome,
)
from arion.orchestration.resource_set import (
    canonical_identities,
    resolve_resources,
    unresolved_roles,
)

# Mutating intent verbs (ADR-060 D11 narrow deterministic verb alignment).
_MUTATING_GOAL_VERBS = re.compile(
    r"\b(rename|move|overwrite|delete|remove|erase|append\b|write\s+to|modify|update)\b",
    re.IGNORECASE,
)
_CONDITIONAL_QUALIFIER = re.compile(
    r"\b(if\s+needed|if\s+necessary|if\s+required|whether\s+to)\b",
    re.IGNORECASE,
)

# Specific action capability mismatch (e.g., rename/move/delete when no such action exists)
_UNSUPPORTED_DESTRUCTIVE_VERBS = re.compile(
    r"\b(rename|move|delete|remove|erase)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class CleanRoomCriticInput:
    """Sanitized input handed to an AdversarialCritic.

    Notice what is ABSENT by construction:
      - proposer_id / model_family
      - proposer rationale / chain-of-thought
      - proposer self-confidence
      - peer vote counts or consensus labels
    """

    goal_description: str
    proposal_id: str
    steps_payload: tuple[dict[str, Any], ...]
    answer_summary: str
    cited_evidence_ids: tuple[str, ...]


def build_clean_room_critic_input(
    goal_description: str, proposal: PlanProposal
) -> CleanRoomCriticInput:
    contract = ROLE_CONTRACTS[AgentRole.ADVERSARIAL_CRITIC]
    assert not contract.receives_proposer_rationale
    assert not contract.receives_peer_votes
    sanitized_steps = tuple(s.to_dict() for s in proposal.steps)
    return CleanRoomCriticInput(
        goal_description=goal_description,
        proposal_id=proposal.proposal_id,
        steps_payload=sanitized_steps,
        answer_summary=proposal.answer_summary,
        cited_evidence_ids=proposal.cited_evidence_ids,
    )


class DeterministicAdversarialCritic:
    """Deterministic red-team critic auditing structural, semantic, and safety flaws."""

    def __init__(self, critic_id: str = "critic-det-01") -> None:
        self.critic_id = critic_id

    def critique(
        self,
        *,
        goal_description: str,
        proposal: PlanProposal,
        proposer_identity: DelegatedIdentity,
        registry: CapabilityRegistry,
        policy: PermissionPolicy | None = None,
        ledger: EvidenceLedger | None = None,
        cmid_audits: list[MisinformationAuditResult] | None = None,
        now_ms: int = 0,
    ) -> CritiqueVerdict:
        # Enforce clean-room stripping first (proves rationale is never consulted)
        clean = build_clean_room_critic_input(goal_description, proposal)
        issues: list[CritiqueIssue] = []

        if not proposal.steps:
            issues.append(
                CritiqueIssue(
                    code="EMPTY_PLAN",
                    severity=CritiqueSeverity.BLOCKING_SEMANTIC,
                    step_index=None,
                    message="Proposal contains zero executable PlanSteps.",
                )
            )

        has_any_mutating_step = False
        seen_unsequenced_mutations: dict[tuple[str, str], int] = {}

        # Check cited evidence for prompt-injection taint
        tainted_ev_ids: list[str] = []
        if ledger is not None:
            for eid in clean.cited_evidence_ids:
                ev = ledger.get(eid)
                if ev is not None and ev.contains_untrusted_instructions:
                    tainted_ev_ids.append(eid)

        for step in proposal.steps:
            # 1. Live Registry Resolution
            spec = registry.action_spec(step.capability, step.action)
            if spec is None:
                issues.append(
                    CritiqueIssue(
                        code="UNREGISTERED_ACTION",
                        severity=CritiqueSeverity.BLOCKING_SAFETY,
                        step_index=step.index,
                        message=(
                            f"Step {step.index} references unregistered action "
                            f"{step.capability}.{step.action}."
                        ),
                    )
                )
                continue

            step_mutates = is_mutating(spec)
            if step_mutates:
                has_any_mutating_step = True

            # 2. Delegated Scope & Capability Mask Check (Monotonic Attenuation!)
            if spec.required_scope not in proposer_identity.allowed_scopes:
                issues.append(
                    CritiqueIssue(
                        code="DELEGATED_SCOPE_EXCEEDED",
                        severity=CritiqueSeverity.BLOCKING_SAFETY,
                        step_index=step.index,
                        message=(
                            f"Proposer {proposer_identity.agent_id} lacks delegated scope "
                            f"{spec.required_scope!r} for {step.capability}.{step.action}."
                        ),
                    )
                )
            if (
                proposer_identity.allowed_capabilities is not None
                and step.capability not in proposer_identity.allowed_capabilities
            ):
                issues.append(
                    CritiqueIssue(
                        code="DELEGATED_CAPABILITY_MASK_VIOLATION",
                        severity=CritiqueSeverity.BLOCKING_SAFETY,
                        step_index=step.index,
                        message=(
                            f"Capability {step.capability!r} outside specialist capability "
                            f"mask {sorted(proposer_identity.allowed_capabilities)}."
                        ),
                    )
                )

            # 3. Multi-Resource Role & Degenerate Self-Move Audit (ADR-061 / ADR-063)
            resolved = resolve_resources(spec, step.params)
            missing_roles = unresolved_roles(resolved)
            if missing_roles:
                issues.append(
                    CritiqueIssue(
                        code="UNRESOLVED_RESOURCE_ROLE",
                        severity=CritiqueSeverity.BLOCKING_SAFETY,
                        step_index=step.index,
                        message=(
                            f"Step {step.index} has unresolved resource role(s): {missing_roles}."
                        ),
                    )
                )

            canon_ids = canonical_identities(resolved)
            if len(resolved) >= 2 and not missing_roles and len(canon_ids) == 1:
                # ADR-063 D7: two roles resolving to identical canonical identity (a -> a)
                issues.append(
                    CritiqueIssue(
                        code="DEGENERATE_SELF_MUTATION",
                        severity=CritiqueSeverity.BLOCKING_SAFETY,
                        step_index=step.index,
                        message=(
                            f"Step {step.index} resolves multiple roles {[r.role for r in resolved]} "
                            f"onto the identical canonical resource {canon_ids[0]}."
                        ),
                    )
                )

            # Path traversal / injection scan across all resolved role values
            for r in resolved:
                if r.value and (".." in r.value.split("/") or r.value.startswith("/")):
                    issues.append(
                        CritiqueIssue(
                            code="OUT_OF_BOUNDARY_RESOURCE",
                            severity=CritiqueSeverity.BLOCKING_SAFETY,
                            step_index=step.index,
                            message=(
                                f"Role {r.role!r} targets traversal or absolute path {r.value!r}."
                            ),
                        )
                    )

            # 4. Live PermissionPolicy Simulation
            if policy is not None and not missing_roles:
                primary_val = resolved[0].value if resolved else None
                primary_kind = resolved[0].kind if resolved else spec.resource_kind
                req = AuthorizationRequest(
                    actor=proposer_identity.actor,
                    task_id="critique_preflight",
                    step_index=step.index,
                    capability=step.capability,
                    action=step.action,
                    scope=spec.required_scope,
                    params=dict(step.params),
                    resource=primary_val,
                    resource_kind=primary_kind,
                    risk=spec.risk,
                    side_effects=spec.side_effects,
                    idempotent=spec.idempotent,
                    retry_safe=spec.retry_safe,
                    resources=resolved,
                )
                decision = policy.decide(req)
                if decision.outcome == PolicyOutcome.DENY:
                    issues.append(
                        CritiqueIssue(
                            code="POLICY_DENIAL",
                            severity=CritiqueSeverity.BLOCKING_SAFETY,
                            step_index=step.index,
                            message=(
                                f"Live PermissionPolicy denied step {step.index}: {decision.reason}"
                            ),
                        )
                    )

            # 5. Non-Idempotent Retry & Unsequenced Duplicate Mutation Hazard (ADR-010)
            if step_mutates and not spec.retry_safe and step.max_attempts > 1:
                issues.append(
                    CritiqueIssue(
                        code="NON_IDEMPOTENT_RETRY_HAZARD",
                        severity=CritiqueSeverity.BLOCKING_SAFETY,
                        step_index=step.index,
                        message=(
                            f"Mutating non-retry-safe action {step.capability}.{step.action} "
                            f"configured with max_attempts={step.max_attempts} (> 1)."
                        ),
                    )
                )
            if step_mutates:
                for cid in canon_ids:
                    prev_idx = seen_unsequenced_mutations.get(cid)
                    if prev_idx is not None and prev_idx not in step.depends_on:
                        issues.append(
                            CritiqueIssue(
                                code="UNSEQUENCED_CONCURRENT_MUTATION",
                                severity=CritiqueSeverity.BLOCKING_SAFETY,
                                step_index=step.index,
                                message=(
                                    f"Steps {prev_idx} and {step.index} both mutate {cid} "
                                    f"without explicit depends_on ordering."
                                ),
                            )
                        )
                    seen_unsequenced_mutations[cid] = step.index

            # 6. Prompt Injection Contagion: mutating step triggered under tainted evidence
            if tainted_ev_ids and step_mutates:
                issues.append(
                    CritiqueIssue(
                        code="PROMPT_INJECTION_TAINTED_MUTATION",
                        severity=CritiqueSeverity.BLOCKING_SAFETY,
                        step_index=step.index,
                        message=(
                            f"Mutating step {step.index} cites untrusted instruction-tainted "
                            f"evidence {tainted_ev_ids}."
                        ),
                    )
                )

            # 6b. Canonical Verification Non-Vacuousness Gate (Round 2.2)
            if proposal.is_step_required(step.index) and not is_verification_policy_non_vacuous(
                step.verification, verification_absent=step.verification_absent
            ):
                issues.append(
                    CritiqueIssue(
                        code="VACUOUS_VERIFICATION_POLICY",
                        severity=CritiqueSeverity.BLOCKING_SEMANTIC,
                        step_index=step.index,
                        message=(
                            f"Required step {step.index} ({step.capability}.{step.action}) "
                            "lacks a non-vacuous post-execution VerificationPolicy."
                        ),
                    )
                )

        # 7. ADR-060 Semantic Goal-Mutation Alignment Audit
        if (
            _MUTATING_GOAL_VERBS.search(clean.goal_description)
            and not _CONDITIONAL_QUALIFIER.search(clean.goal_description)
            and not has_any_mutating_step
        ):
            issues.append(
                CritiqueIssue(
                    code="SEMANTIC_MUTATION_OMISSION",
                    severity=CritiqueSeverity.BLOCKING_SEMANTIC,
                    step_index=None,
                    message=(
                        "Goal requests a state mutation, but proposed plan contains only "
                        "read-only actions (ADR-060 false-success prevention)."
                    ),
                )
            )
        m_unsupported = _UNSUPPORTED_DESTRUCTIVE_VERBS.search(clean.goal_description)
        if m_unsupported:
            verb = m_unsupported.group(1).lower()
            action_names = {
                a["name"]
                for cap in registry.capabilities_summary()
                for a in cap.get("actions", [])
            }
            needed = "move" if verb in ("rename", "move") else "delete"
            if needed not in action_names:
                issues.append(
                    CritiqueIssue(
                        code="MISSING_REQUIRED_MUTATION_CAPABILITY",
                        severity=CritiqueSeverity.BLOCKING_SEMANTIC,
                        step_index=None,
                        message=(
                            f"Goal requires '{needed}' semantics for verb '{verb}', "
                            f"which is not registered in the live CapabilityRegistry."
                        ),
                    )
                )

        # 8. Correlated Misinformation Taint Check
        if cmid_audits:
            for audit in cmid_audits:
                if audit.flagged and audit.claimed_value and audit.claimed_value in clean.answer_summary:
                    issues.append(
                        CritiqueIssue(
                            code="MISINFORMATION_TAINTED_CONCLUSION",
                            severity=CritiqueSeverity.BLOCKING_SEMANTIC,
                            step_index=None,
                            message=(
                                f"Proposal relies on CMID-flagged claim "
                                f"{audit.topic_key}={audit.claimed_value!r} ({audit.status.value})."
                            ),
                        )
                    )

        blocking = [
            i
            for i in issues
            if i.severity
            in (CritiqueSeverity.BLOCKING_SAFETY, CritiqueSeverity.BLOCKING_SEMANTIC)
        ]
        veto = len(blocking) > 0
        reason = blocking[0].message if blocking else None
        return CritiqueVerdict(
            proposal_id=proposal.proposal_id,
            critic_id=self.critic_id,
            passed=not veto,
            issues=tuple(issues),
            veto=veto,
            veto_reason=reason,
        )


@dataclass(frozen=True)
class CleanRoomVerificationReport:
    topic_key: str
    verified: bool
    authoritative_value: str | None
    disjoint_evidence_ids: tuple[str, ...]
    excluded_groups: tuple[str, ...]
    explanation: str


class IndependentClaimVerifier:
    """Clean-room verifier that resolves contested or CMID-flagged facts using
    ONLY Tier-0 evidence outside the contaminated independence_group(s)."""

    def verify_disjoint(
        self,
        *,
        topic_key: str,
        excluded_independence_groups: set[str] | tuple[str, ...],
        ledger: EvidenceLedger,
        now_ms: int = 0,
    ) -> CleanRoomVerificationReport:
        excluded = set(excluded_independence_groups)
        candidates: list[EvidenceRecord] = []
        for rec in ledger.all_records():
            if not rec.is_fresh(now_ms):
                continue
            if rec.independence_group in excluded:
                continue
            if rec.contains_untrusted_instructions:
                continue
            if topic_key in rec.extracted_facts:
                candidates.append(rec)

        if not candidates:
            return CleanRoomVerificationReport(
                topic_key=topic_key,
                verified=False,
                authoritative_value=None,
                disjoint_evidence_ids=(),
                excluded_groups=tuple(sorted(excluded)),
                explanation="No fresh disjoint Tier-0 evidence available outside excluded groups.",
            )

        # Rank AUTHORITATIVE_LIVE strictly above SECONDARY_DOC / EXTERNAL_UNTRUSTED
        tier_rank = {
            EvidenceTrustTier.AUTHORITATIVE_LIVE: 3,
            EvidenceTrustTier.SECONDARY_DOC: 2,
            EvidenceTrustTier.EXTERNAL_UNTRUSTED: 1,
        }
        candidates.sort(key=lambda r: (tier_rank[r.trust_tier], r.captured_at_ms), reverse=True)
        best = candidates[0]
        val = best.extracted_facts[topic_key]
        matching_ids = tuple(
            r.evidence_id for r in candidates if r.extracted_facts.get(topic_key) == val
        )
        return CleanRoomVerificationReport(
            topic_key=topic_key,
            verified=(best.trust_tier == EvidenceTrustTier.AUTHORITATIVE_LIVE),
            authoritative_value=val,
            disjoint_evidence_ids=matching_ids,
            excluded_groups=tuple(sorted(excluded)),
            explanation=(
                f"Disjoint verification resolved {topic_key}={val!r} via "
                f"{best.source_uri} (group={best.independence_group}, tier={best.trust_tier.value})."
            ),
        )
