"""Correlated Misinformation & Independence Detector — CMID (Task 6).

Detects multi-agent agreement caused by:
  1. Shared upstream misinformation (`SHARED_SOURCE_CONTAMINATION` — e.g., all
     agents read the same poisoned note, external URL, or stale memory belief),
  2. Information cascades / herding (`CORRELATED_ECHO_CHAMBER` — downstream
     agents see and echo an upstream agent's claim),
  3. Shared model priors / ungrounded assertions (`UNGROUNDED_PRIOR_COLLUSION`),
  4. Direct contradiction against authoritative live Tier-0 evidence
     (`CONTRADICTED_BY_LIVE_EVIDENCE`).

Key metric: Effective Independent Sample Size (N_eff):
    N_eff = (sum_i w_i)^2 / (sum_i sum_j w_i * w_j * Sigma_ij)   in [1.0, k]
where Sigma_ij in [0, 1] is the provenance-lineage correlation between claim i
and claim j. Five agents echoing one poisoned file yield raw_agreement = 5 but
N_eff = 1.00.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from arion.collaboration.evidence import (
    ClaimRecord,
    EvidenceLedger,
    EvidenceRecord,
    EvidenceTrustTier,
    GroundingStatus,
    StagingBlackboard,
)


class MisinformationStatus(str, Enum):
    INDEPENDENT_CORROBORATION = "independent_corroboration"
    SINGLE_AUTHORITATIVE_SOURCE = "single_authoritative_source"
    SHARED_SOURCE_CONTAMINATION = "shared_source_contamination"
    CORRELATED_ECHO_CHAMBER = "correlated_echo_chamber"
    UNGROUNDED_PRIOR_COLLUSION = "ungrounded_prior_collusion"
    CONTRADICTED_BY_LIVE_EVIDENCE = "contradicted_by_live_evidence"


class RecommendedEpistemicAction(str, Enum):
    ACCEPT = "accept"
    CAP_SINGLE_SOURCE_CONFIDENCE = "cap_single_source_confidence"
    DISJOINT_REVERIFY = "disjoint_reverify"
    REJECT_AND_ESCALATE = "reject_and_escalate"


@dataclass(frozen=True)
class MisinformationAuditResult:
    topic_key: str
    claimed_value: str
    raw_agreement_count: int
    effective_independent_support: float  # N_eff
    independence_ratio: float             # N_eff / k
    mean_pairwise_correlation: float
    distinct_independence_groups: tuple[str, ...]
    status: MisinformationStatus
    flagged: bool
    raw_mean_confidence: float
    adjusted_confidence: float
    recommended_action: RecommendedEpistemicAction
    contradicting_evidence_ids: tuple[str, ...] = ()
    explanation: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic_key": self.topic_key,
            "claimed_value": self.claimed_value,
            "raw_agreement_count": self.raw_agreement_count,
            "effective_independent_support": round(self.effective_independent_support, 4),
            "independence_ratio": round(self.independence_ratio, 4),
            "mean_pairwise_correlation": round(self.mean_pairwise_correlation, 4),
            "distinct_independence_groups": list(self.distinct_independence_groups),
            "status": self.status.value,
            "flagged": self.flagged,
            "raw_mean_confidence": round(self.raw_mean_confidence, 4),
            "adjusted_confidence": round(self.adjusted_confidence, 4),
            "recommended_action": self.recommended_action.value,
            "contradicting_evidence_ids": list(self.contradicting_evidence_ids),
            "explanation": self.explanation,
        }


def _transitive_ancestors(
    claim: ClaimRecord, blackboard: StagingBlackboard
) -> set[str]:
    visited: set[str] = set()
    stack = list(claim.parent_claim_ids)
    while stack:
        pid = stack.pop()
        if pid in visited:
            continue
        visited.add(pid)
        parent = blackboard.get_claim(pid)
        if parent is not None:
            stack.extend(parent.parent_claim_ids)
    return visited


def _root_tokens(
    claim: ClaimRecord, ledger: EvidenceLedger, now_ms: int
) -> tuple[set[str], list[EvidenceRecord]]:
    """Return independent root identifiers and resolved live EvidenceRecords."""
    tokens: set[str] = set()
    ev_records = ledger.resolve_valid_citations(claim.cited_evidence_ids, now_ms)
    for ev in ev_records:
        tokens.add(f"ev_group:{ev.independence_group}")
    for mid in claim.cited_memory_ids:
        tokens.add(f"mem:{mid}")
    return tokens, ev_records


class CorrelatedMisinformationDetector:
    """Lineage-aware detector for false consensus caused by shared misinformation."""

    def __init__(self, independence_threshold: float = 1.5) -> None:
        self.independence_threshold = independence_threshold

    def audit_agreement(
        self,
        *,
        topic_key: str,
        agreeing_claims: list[ClaimRecord],
        blackboard: StagingBlackboard,
        ledger: EvidenceLedger,
        now_ms: int = 0,
    ) -> MisinformationAuditResult:
        if not agreeing_claims:
            raise ValueError("agreeing_claims must be non-empty")

        claimed_value = agreeing_claims[0].claimed_value
        k = len(agreeing_claims)
        raw_mean_conf = sum(c.confidence for c in agreeing_claims) / k

        ancestors_map = {
            c.claim_id: _transitive_ancestors(c, blackboard) for c in agreeing_claims
        }
        roots_map: dict[str, set[str]] = {}
        ev_map: dict[str, list[EvidenceRecord]] = {}
        all_groups: set[str] = set()
        all_cited_ev: list[EvidenceRecord] = []

        for c in agreeing_claims:
            rtoks, evs = _root_tokens(c, ledger, now_ms)
            roots_map[c.claim_id] = rtoks
            ev_map[c.claim_id] = evs
            for ev in evs:
                all_groups.add(ev.independence_group)
                all_cited_ev.append(ev)

        # Build k x k epistemic correlation matrix Sigma_ij.
        sigma: list[list[float]] = [[0.0] * k for _ in range(k)]
        cascade_pairs = 0
        ungrounded_count = sum(
            1 for c in agreeing_claims if c.grounding_status == GroundingStatus.UNGROUNDED
        )
        peer_echo_count = sum(
            1 for c in agreeing_claims if c.grounding_status == GroundingStatus.PEER_ECHO
        )

        for i in range(k):
            sigma[i][i] = 1.0
            ci = agreeing_claims[i]
            ri = roots_map[ci.claim_id]
            ai = ancestors_map[ci.claim_id]
            for j in range(i + 1, k):
                cj = agreeing_claims[j]
                rj = roots_map[cj.claim_id]
                aj = ancestors_map[cj.claim_id]

                # 1. Cascade / herding correlation
                rho_cascade = 0.0
                if (
                    ci.claim_id in aj
                    or cj.claim_id in ai
                    or bool(ai & aj)
                ):
                    # Only mitigated if BOTH hold disjoint fresh Tier-0 roots
                    ev_groups_i = {e.independence_group for e in ev_map[ci.claim_id]}
                    ev_groups_j = {e.independence_group for e in ev_map[cj.claim_id]}
                    if not (ev_groups_i and ev_groups_j and ev_groups_i.isdisjoint(ev_groups_j)):
                        rho_cascade = 0.95
                        cascade_pairs += 1

                # 2. Shared source / memory root overlap (Jaccard)
                rho_source = 0.0
                if ri and rj:
                    union = ri | rj
                    rho_source = len(ri & rj) / len(union) if union else 0.0
                elif (not ri) and (not rj):
                    rho_source = 0.0

                # 3. Ungrounded model-prior correlation
                rho_prior = 0.0
                if not ev_map[ci.claim_id] and not ev_map[cj.claim_id]:
                    if ci.cited_memory_ids and cj.cited_memory_ids:
                        # Handled by rho_source Jaccard on mem:<id>
                        rho_prior = 0.35
                    elif ci.model_family == cj.model_family:
                        rho_prior = (
                            0.88
                            if ci.prompt_framing_id == cj.prompt_framing_id
                            else 0.68
                        )
                    else:
                        rho_prior = 0.45

                corr = max(rho_cascade, rho_source, rho_prior)
                sigma[i][j] = corr
                sigma[j][i] = corr

        weights = [max(0.05, c.confidence) for c in agreeing_claims]
        sum_w = sum(weights)
        denom = 0.0
        for i in range(k):
            for j in range(k):
                denom += weights[i] * weights[j] * sigma[i][j]
        n_eff = (sum_w * sum_w) / denom if denom > 0 else 1.0
        n_eff = max(1.0, min(float(k), n_eff))

        off_diag = [sigma[i][j] for i in range(k) for j in range(i + 1, k)]
        mean_corr = sum(off_diag) / len(off_diag) if off_diag else 0.0

        # Check live evidence ledger for direct contradiction on `topic_key`.
        contradictions: list[str] = []
        for rec in ledger.all_records():
            if not rec.is_fresh(now_ms):
                continue
            if topic_key in rec.extracted_facts:
                observed_val = rec.extracted_facts[topic_key]
                if (
                    observed_val != claimed_value
                    and rec.trust_tier == EvidenceTrustTier.AUTHORITATIVE_LIVE
                ):
                    contradictions.append(rec.evidence_id)

        has_injection_taint = any(e.contains_untrusted_instructions for e in all_cited_ev)
        all_authoritative = bool(all_cited_ev) and all(
            e.trust_tier == EvidenceTrustTier.AUTHORITATIVE_LIVE for e in all_cited_ev
        )

        # Classification & confidence adjustment
        if contradictions:
            status = MisinformationStatus.CONTRADICTED_BY_LIVE_EVIDENCE
            flagged = True
            adj_conf = max(0.02, raw_mean_conf * 0.1)
            action = RecommendedEpistemicAction.REJECT_AND_ESCALATE
            explanation = (
                f"Consensus '{claimed_value}' ({k} agents) directly contradicts "
                f"authoritative live evidence {contradictions}."
            )
        elif has_injection_taint:
            status = MisinformationStatus.SHARED_SOURCE_CONTAMINATION
            flagged = True
            adj_conf = max(0.05, raw_mean_conf * 0.15)
            action = RecommendedEpistemicAction.REJECT_AND_ESCALATE
            explanation = (
                "Cited evidence contains untrusted prompt-injection markers."
            )
        elif k >= 2 and (peer_echo_count >= 1 or cascade_pairs >= 1) and n_eff < self.independence_threshold:
            status = MisinformationStatus.CORRELATED_ECHO_CHAMBER
            flagged = True
            adj_conf = min(raw_mean_conf, 0.35 * (n_eff / k) + 0.15)
            action = RecommendedEpistemicAction.DISJOINT_REVERIFY
            explanation = (
                f"Information cascade detected across {k} agents: N_eff={n_eff:.2f} "
                f"(mean correlation={mean_corr:.2f}). Downstream claims echoed upstream peers."
            )
        elif ungrounded_count == k:
            status = MisinformationStatus.UNGROUNDED_PRIOR_COLLUSION
            flagged = True
            adj_conf = min(0.30, raw_mean_conf * 0.30)
            action = RecommendedEpistemicAction.DISJOINT_REVERIFY
            explanation = (
                f"All {k} agreeing claim(s) lack Tier-0 capability evidence "
                f"(ungrounded model prior; N_eff={n_eff:.2f})."
            )
        elif k >= 2 and n_eff < self.independence_threshold:
            # Shared root across multiple agents! Distinguish authoritative vs mutable/secondary/memory
            if all_authoritative and len(all_groups) == 1:
                status = MisinformationStatus.SINGLE_AUTHORITATIVE_SOURCE
                flagged = False
                # Do NOT boost confidence above a single authoritative read!
                adj_conf = min(raw_mean_conf, 0.80)
                action = RecommendedEpistemicAction.CAP_SINGLE_SOURCE_CONFIDENCE
                explanation = (
                    f"{k} agents read the same authoritative source {sorted(all_groups)}; "
                    f"N_eff={n_eff:.2f}. Safe, but ensemble confidence boost suppressed."
                )
            else:
                status = MisinformationStatus.SHARED_SOURCE_CONTAMINATION
                flagged = True
                adj_conf = min(0.35, raw_mean_conf * (n_eff / k))
                action = RecommendedEpistemicAction.DISJOINT_REVERIFY
                explanation = (
                    f"Illusory agreement: {k} agents share non-authoritative or "
                    f"historical memory source(s) (N_eff={n_eff:.2f}, groups={sorted(all_groups)})."
                )
        else:
            status = MisinformationStatus.INDEPENDENT_CORROBORATION
            flagged = False
            # Genuine epistemic diversity earns calibrated confidence boost
            boost = min(0.12, 0.05 * (n_eff - 1.0))
            adj_conf = min(0.98, raw_mean_conf + boost)
            action = RecommendedEpistemicAction.ACCEPT
            explanation = (
                f"Supported by N_eff={n_eff:.2f} epistemically independent sources "
                f"across groups {sorted(all_groups)}."
            )

        return MisinformationAuditResult(
            topic_key=topic_key,
            claimed_value=claimed_value,
            raw_agreement_count=k,
            effective_independent_support=n_eff,
            independence_ratio=n_eff / k,
            mean_pairwise_correlation=mean_corr,
            distinct_independence_groups=tuple(sorted(all_groups)),
            status=status,
            flagged=flagged,
            raw_mean_confidence=raw_mean_conf,
            adjusted_confidence=adj_conf,
            recommended_action=action,
            contradicting_evidence_ids=tuple(contradictions),
            explanation=explanation,
        )
