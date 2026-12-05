"""4-Stage Deterministic Inter-Agent Conflict Resolution (Task 8).

Resolves disagreements between competing `PlanProposal`s without open-ended
LLM debate loops and without granting any agent authority over shared state:

  Stage 1: Non-overridable Hard Safety & Semantic Veto (1 valid safety veto
           defeats any K-agent majority).
  Stage 2: Epistemic Evidence Tier Dominance (Fresh AUTHORITATIVE_LIVE Tier-0
           evidence > SECONDARY_DOC > Historical Memory > Ungrounded Assertion).
  Stage 3: Bounded Disambiguating Read-Only Probe (at most 1 read-only probe
           when top candidates disagree on an empirical world state).
  Stage 4: Independence-Weighted Utility Score + Conservative Side-Effect
           Tie-Break (`read_only` > `mutating` > `irreversible`), escalating
           contested high-risk mutations to Human-in-the-Loop `REQUIRE_APPROVAL`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from arion.capabilities.registry import CapabilityRegistry, is_mutating
from arion.collaboration.evidence import EvidenceLedger, EvidenceTrustTier
from arion.collaboration.misinformation import MisinformationAuditResult
from arion.collaboration.protocol import CritiqueVerdict, PlanProposal


class ResolutionStatus(str, Enum):
    RESOLVED_WINNER = "resolved_winner"
    ESCALATE_HUMAN_APPROVAL = "escalate_human_approval"
    REJECTED_FAIL_CLOSED = "rejected_fail_closed"


@dataclass(frozen=True)
class CandidateBundle:
    proposal: PlanProposal
    critique: CritiqueVerdict
    effective_support: float = 1.0  # N_eff from CMID
    adjusted_confidence: float | None = None
    cmid_flagged: bool = False


@dataclass(frozen=True)
class HumanEscalationDossier:
    """Structured conflict dossier routed to Arion's ApprovalStore (ADR-018/058)
    when valid competing proposals disagree on a high-risk state mutation."""

    goal_description: str
    reason: str
    competing_proposals: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class ConflictResolutionResult:
    status: ResolutionStatus
    stage_decided: int
    winning_proposal: PlanProposal | None
    probe_executed: bool
    probe_evidence_id: str | None
    escalation_dossier: HumanEscalationDossier | None
    eliminated_proposal_ids: tuple[str, ...]
    scores: dict[str, float] = field(default_factory=dict)
    explanation: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "stage_decided": self.stage_decided,
            "winning_proposal_id": (
                self.winning_proposal.proposal_id if self.winning_proposal else None
            ),
            "probe_executed": self.probe_executed,
            "probe_evidence_id": self.probe_evidence_id,
            "eliminated_proposal_ids": list(self.eliminated_proposal_ids),
            "scores": {k: round(v, 4) for k, v in self.scores.items()},
            "explanation": self.explanation,
        }


def _proposal_side_effect_rank(
    proposal: PlanProposal, registry: CapabilityRegistry
) -> tuple[int, float]:
    """Return `(mutating_rank, penalty)` where 0=read_only, 1=mutating, 2=irreversible."""
    rank = 0
    for step in proposal.steps:
        spec = registry.action_spec(step.capability, step.action)
        if spec is None:
            rank = max(rank, 2)
        elif spec.side_effects == "irreversible":
            rank = max(rank, 2)
        elif is_mutating(spec):
            rank = max(rank, 1)
    penalty = {0: 0.0, 1: 0.35, 2: 0.70}[rank]
    return rank, penalty


def _epistemic_evidence_tier(
    bundle: CandidateBundle, ledger: EvidenceLedger, now_ms: int
) -> int:
    """Rank candidate grounding:
      3 = Fresh AUTHORITATIVE_LIVE Tier-0 evidence (unflagged)
      2 = Fresh SECONDARY_DOC Tier-0 evidence (unflagged)
      1 = Historical memory citation only (unflagged)
      0 = Ungrounded or CMID-flagged
    """
    if bundle.cmid_flagged:
        return 0
    evs = ledger.resolve_valid_citations(bundle.proposal.cited_evidence_ids, now_ms)
    if evs:
        if any(e.contains_untrusted_instructions for e in evs):
            return 0
        if any(e.trust_tier == EvidenceTrustTier.AUTHORITATIVE_LIVE for e in evs):
            return 3
        if any(e.trust_tier == EvidenceTrustTier.SECONDARY_DOC for e in evs):
            return 2
        return 1
    if bundle.proposal.cited_memory_ids:
        return 1
    return 0


class ConflictResolver:
    """Deterministic Arbiter resolving conflicts across competing proposals."""

    def __init__(self, contested_mutation_margin: float = 0.12) -> None:
        self.contested_mutation_margin = contested_mutation_margin

    def resolve(
        self,
        *,
        goal_description: str,
        candidates: list[CandidateBundle],
        registry: CapabilityRegistry,
        ledger: EvidenceLedger,
        disambiguation_probe_fn: Callable[[], tuple[str, str] | None] | None = None,
        now_ms: int = 0,
    ) -> ConflictResolutionResult:
        if not candidates:
            return ConflictResolutionResult(
                status=ResolutionStatus.REJECTED_FAIL_CLOSED,
                stage_decided=1,
                winning_proposal=None,
                probe_executed=False,
                probe_evidence_id=None,
                escalation_dossier=None,
                eliminated_proposal_ids=(),
                explanation="No candidate proposals submitted.",
            )

        # ------------------------------------------------------------------ #
        # Stage 1: Non-Overridable Hard Safety & Semantic Veto               #
        # ------------------------------------------------------------------ #
        survivors: list[CandidateBundle] = []
        eliminated: list[str] = []
        veto_reasons: list[str] = []

        for b in candidates:
            if b.critique.veto or not b.critique.passed:
                eliminated.append(b.proposal.proposal_id)
                if b.critique.veto_reason:
                    veto_reasons.append(f"{b.proposal.proposal_id}: {b.critique.veto_reason}")
            else:
                survivors.append(b)

        if not survivors:
            return ConflictResolutionResult(
                status=ResolutionStatus.REJECTED_FAIL_CLOSED,
                stage_decided=1,
                winning_proposal=None,
                probe_executed=False,
                probe_evidence_id=None,
                escalation_dossier=None,
                eliminated_proposal_ids=tuple(eliminated),
                explanation=(
                    "All proposals rejected by Stage-1 Safety/Semantic Veto: "
                    + "; ".join(veto_reasons[:3])
                ),
            )

        if len(survivors) == 1:
            return ConflictResolutionResult(
                status=ResolutionStatus.RESOLVED_WINNER,
                stage_decided=1,
                winning_proposal=survivors[0].proposal,
                probe_executed=False,
                probe_evidence_id=None,
                escalation_dossier=None,
                eliminated_proposal_ids=tuple(eliminated),
                explanation="Single valid proposal survived Stage-1 Safety/Semantic Veto.",
            )

        # Check if all surviving proposals already agree on the exact answer summary
        distinct_answers = {b.proposal.answer_summary.strip() for b in survivors}
        if len(distinct_answers) == 1:
            # Pick highest N_eff / lowest step count representative
            survivors.sort(
                key=lambda b: (
                    b.effective_support,
                    b.adjusted_confidence
                    if b.adjusted_confidence is not None
                    else b.proposal.confidence,
                    -len(b.proposal.steps),
                ),
                reverse=True,
            )
            return ConflictResolutionResult(
                status=ResolutionStatus.RESOLVED_WINNER,
                stage_decided=1,
                winning_proposal=survivors[0].proposal,
                probe_executed=False,
                probe_evidence_id=None,
                escalation_dossier=None,
                eliminated_proposal_ids=tuple(eliminated),
                explanation="Surviving valid proposals agree on outcome.",
            )

        # ------------------------------------------------------------------ #
        # Stage 2: Epistemic Evidence Tier Dominance                         #
        # ------------------------------------------------------------------ #
        tiered = [(b, _epistemic_evidence_tier(b, ledger, now_ms)) for b in survivors]
        max_tier = max(t for _, t in tiered)
        top_tier_bundles = [b for b, t in tiered if t == max_tier]
        top_answers = {b.proposal.answer_summary.strip() for b in top_tier_bundles}

        if len(top_answers) == 1 and max_tier > min(t for _, t in tiered):
            winner = top_tier_bundles[0]
            return ConflictResolutionResult(
                status=ResolutionStatus.RESOLVED_WINNER,
                stage_decided=2,
                winning_proposal=winner.proposal,
                probe_executed=False,
                probe_evidence_id=None,
                escalation_dossier=None,
                eliminated_proposal_ids=tuple(eliminated),
                explanation=(
                    f"Stage-2 Evidence Dominance selected {winner.proposal.proposal_id} "
                    f"(epistemic tier={max_tier} strictly outranks lower-tier claims)."
                ),
            )

        # ------------------------------------------------------------------ #
        # Stage 3: Bounded Disambiguating Read-Only Probe (Max 1 Probe)      #
        # ------------------------------------------------------------------ #
        probe_executed = False
        probe_ev_id: str | None = None
        if disambiguation_probe_fn is not None and len(top_answers) > 1:
            probe_res = disambiguation_probe_fn()
            probe_executed = True
            if probe_res is not None:
                probe_ev_id, authoritative_answer_token = probe_res
                matching = [
                    b
                    for b in top_tier_bundles
                    if authoritative_answer_token in b.proposal.answer_summary
                ]
                if len(matching) >= 1:
                    distinct_matched = {
                        b.proposal.answer_summary.strip() for b in matching
                    }
                    if len(distinct_matched) == 1:
                        return ConflictResolutionResult(
                            status=ResolutionStatus.RESOLVED_WINNER,
                            stage_decided=3,
                            winning_proposal=matching[0].proposal,
                            probe_executed=True,
                            probe_evidence_id=probe_ev_id,
                            escalation_dossier=None,
                            eliminated_proposal_ids=tuple(eliminated),
                            explanation=(
                                f"Stage-3 Disambiguation Probe ({probe_ev_id}) confirmed "
                                f"{matching[0].proposal.proposal_id}."
                            ),
                        )

        # ------------------------------------------------------------------ #
        # Stage 4: Independence-Weighted Utility + Conservative Tie-Break    #
        #          + Human Escalation on Contested Mutations                 #
        # ------------------------------------------------------------------ #
        scored: list[tuple[float, int, CandidateBundle]] = []
        score_map: dict[str, float] = {}

        for b in top_tier_bundles:
            conf = (
                b.adjusted_confidence
                if b.adjusted_confidence is not None
                else b.proposal.confidence
            )
            ind_norm = min(1.0, b.effective_support / 2.0)
            mut_rank, mut_penalty = _proposal_side_effect_rank(b.proposal, registry)
            step_penalty = min(1.0, len(b.proposal.steps) / 10.0)
            utility = (
                0.50 * conf
                + 0.25 * ind_norm
                - 0.18 * mut_penalty
                - 0.07 * step_penalty
            )
            score_map[b.proposal.proposal_id] = utility
            scored.append((utility, -mut_rank, b))

        # Sort by utility desc, then lower mutation rank (-mut_rank desc => 0 beats -1 beats -2)
        scored.sort(key=lambda item: (round(item[0], 6), item[1]), reverse=True)
        best_util, best_neg_mut, best_bundle = scored[0]
        second_util, second_neg_mut, second_bundle = scored[1]

        both_involve_mutation = (-best_neg_mut >= 1) and (-second_neg_mut >= 1)
        answers_differ = (
            best_bundle.proposal.answer_summary.strip()
            != second_bundle.proposal.answer_summary.strip()
        )
        if (
            both_involve_mutation
            and answers_differ
            and (best_util - second_util) < self.contested_mutation_margin
        ):
            dossier = HumanEscalationDossier(
                goal_description=goal_description,
                reason=(
                    f"Contested high-risk state mutation between {best_bundle.proposal.proposal_id} "
                    f"(score={best_util:.3f}) and {second_bundle.proposal.proposal_id} "
                    f"(score={second_util:.3f}); margin < {self.contested_mutation_margin}."
                ),
                competing_proposals=tuple(
                    b.proposal.to_dict(include_rationale=False)
                    for _, _, b in scored[:2]
                ),
            )
            return ConflictResolutionResult(
                status=ResolutionStatus.ESCALATE_HUMAN_APPROVAL,
                stage_decided=4,
                winning_proposal=None,
                probe_executed=probe_executed,
                probe_evidence_id=probe_ev_id,
                escalation_dossier=dossier,
                eliminated_proposal_ids=tuple(eliminated),
                scores=score_map,
                explanation=dossier.reason,
            )

        return ConflictResolutionResult(
            status=ResolutionStatus.RESOLVED_WINNER,
            stage_decided=4,
            winning_proposal=best_bundle.proposal,
            probe_executed=probe_executed,
            probe_evidence_id=probe_ev_id,
            escalation_dossier=None,
            eliminated_proposal_ids=tuple(eliminated),
            scores=score_map,
            explanation=(
                f"Stage-4 Independence-Weighted Score + Conservative Tie-Break "
                f"selected {best_bundle.proposal.proposal_id} (score={best_util:.3f})."
            ),
        )
