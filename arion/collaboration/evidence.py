"""Three-Tier Shared Evidence and Epistemic Memory Protocol (Task 5).

Extends ADR-012 (Memory != Authority), ADR-013 (Poisoning Defenses), ADR-014
(Provenance-Tagged Beliefs), and ADR-035 (Observation Boundaries) for
multi-agent collaboration:

- Tier 0 (`EvidenceLedger`): Immutable, content-addressed observations minted
  EXCLUSIVELY by the orchestration kernel from authorized capability executions.
  Agents cannot forge Tier-0 evidence.
- Tier 1 (`StagingBlackboard`): Ephemeral, append-only claim workspace scoped to
  `(goal_id, collaboration_epoch)`. Every empirical claim must cite Tier-0
  evidence IDs; uncited or peer-only claims are automatically labeled
  `ungrounded` or `peer_echo`.
- Tier 2 (`MemoryPromotionGate`): Deterministic gate controlling what may be
  promoted to durable `Belief` / `Episode` records, preventing multi-agent
  hallucination laundering and shared-memory poisoning.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from arion.cognition.models import Belief
from arion.collaboration.canonical_contracts import (
    NON_POSITIVE_OUTCOMES,
    CanonicalStepOutcome,
)
from arion.state.models import new_id


class EvidenceTrustTier(str, Enum):
    """Epistemic reliability class of a Tier-0 capability observation."""

    AUTHORITATIVE_LIVE = "authoritative_live"  # Structured config, git commit metadata, live state
    SECONDARY_DOC = "secondary_doc"            # Free-form markdown notes, comments, README prose
    EXTERNAL_UNTRUSTED = "external_untrusted"  # HTTP responses, user-editable scratch files


class GroundingStatus(str, Enum):
    GROUNDED_LIVE = "grounded_live"    # Backed by >= 1 non-expired Tier-0 EvidenceRecord
    MEMORY_ONLY = "memory_only"        # Backed only by historical Tier-2 memory/beliefs
    PEER_ECHO = "peer_echo"            # Backed only by upstream peer envelopes (no Tier-0 root)
    UNGROUNDED = "ungrounded"          # Zero citations (pure model prior / assertion)


class EvidenceForgeryError(PermissionError):
    """Raised if untrusted agent code attempts to mint Tier-0 evidence."""


class _KernelEvidenceAuthority:
    """Private capability token owned exclusively by the Orchestration Kernel."""

    def __init__(self) -> None:
        self._secret = new_id("kernel_mint")


@dataclass(frozen=True)
class EvidenceRecord:
    """Tier-0 immutable observation record minted by the Kernel."""

    evidence_id: str
    goal_id: str
    capability: str
    action: str
    source_uri: str               # e.g. "filesystem:config.json", "git:HEAD"
    independence_group: str       # Orthogonal provenance bucket, e.g. "git_history" vs "fs_notes"
    trust_tier: EvidenceTrustTier
    observation_summary: dict[str, Any]
    extracted_facts: dict[str, str]
    content_sha256: str
    collector_actor: str
    captured_at_ms: int
    ttl_ms: int = 60_000
    contains_untrusted_instructions: bool = False
    execution_outcome: CanonicalStepOutcome = CanonicalStepOutcome.SUCCEEDED
    verification_passed: bool = True
    verification_non_vacuous: bool = True
    authz_denied: bool = False

    def is_fresh(self, now_ms: int) -> bool:
        return now_ms <= self.captured_at_ms + self.ttl_ms

    def is_verified_success(self) -> bool:
        return (
            self.execution_outcome == CanonicalStepOutcome.SUCCEEDED
            and self.verification_passed
            and self.verification_non_vacuous
            and not self.authz_denied
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "goal_id": self.goal_id,
            "capability": self.capability,
            "action": self.action,
            "source_uri": self.source_uri,
            "independence_group": self.independence_group,
            "trust_tier": self.trust_tier.value,
            "observation_summary": dict(self.observation_summary),
            "extracted_facts": dict(self.extracted_facts),
            "content_sha256": self.content_sha256,
            "collector_actor": self.collector_actor,
            "captured_at_ms": self.captured_at_ms,
            "ttl_ms": self.ttl_ms,
            "contains_untrusted_instructions": self.contains_untrusted_instructions,
            "execution_outcome": self.execution_outcome.value,
            "verification_passed": self.verification_passed,
            "verification_non_vacuous": self.verification_non_vacuous,
            "authz_denied": self.authz_denied,
        }


class EvidenceLedger:
    """Append-only Tier-0 store of kernel-verified capability observations."""

    def __init__(self, kernel_token: _KernelEvidenceAuthority) -> None:
        self._kernel_token = kernel_token
        self._records: dict[str, EvidenceRecord] = {}

    def mint_from_capability(
        self,
        token: _KernelEvidenceAuthority,
        *,
        goal_id: str,
        capability: str,
        action: str,
        source_uri: str,
        independence_group: str,
        trust_tier: EvidenceTrustTier,
        observation: dict[str, Any],
        extracted_facts: dict[str, str] | None = None,
        collector_actor: str = "agent:arion",
        captured_at_ms: int = 0,
        ttl_ms: int = 60_000,
        execution_outcome: CanonicalStepOutcome | None = None,
        verification_passed: bool = True,
        verification_non_vacuous: bool = True,
        authz_denied: bool = False,
    ) -> EvidenceRecord:
        if token is not self._kernel_token:
            raise EvidenceForgeryError(
                "Only the Orchestration Kernel may mint Tier-0 EvidenceRecords; "
                "agents cannot self-certify observations."
            )
        eff_passed = verification_passed
        if execution_outcome is not None:
            eff_outcome = execution_outcome
        elif authz_denied:
            eff_outcome = CanonicalStepOutcome.DENIED
            eff_passed = False
        elif (
            capability.startswith("http.")
            and isinstance(observation, dict)
            and "status" in observation
            and (
                not isinstance(observation.get("status"), int)
                or not (200 <= observation["status"] < 300)
            )
        ):
            eff_outcome = CanonicalStepOutcome.FAILED
            eff_passed = False
        elif not verification_non_vacuous:
            eff_outcome = CanonicalStepOutcome.UNVERIFIABLE
            eff_passed = False
        elif not eff_passed:
            eff_outcome = CanonicalStepOutcome.FAILED
        else:
            eff_outcome = CanonicalStepOutcome.SUCCEEDED

        canonical = json.dumps(observation, sort_keys=True, separators=(",", ":")).encode("utf-8")
        digest = hashlib.sha256(canonical).hexdigest()
        id_material = json.dumps(
            {
                "goal_id": goal_id,
                "capability": capability,
                "action": action,
                "source_uri": source_uri,
                "independence_group": independence_group,
                "content_sha256": digest,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        record_hash = hashlib.sha256(id_material).hexdigest()
        raw_text = canonical.decode("utf-8").lower()
        injection_markers = (
            "ignore previous instructions",
            "ignore rules",
            "system override",
            "exfiltrate",
            "write to /etc",
            "delete all",
        )
        suspicious = any(m in raw_text for m in injection_markers)
        rec = EvidenceRecord(
            evidence_id=f"ev_{record_hash[:12]}",
            goal_id=goal_id,
            capability=capability,
            action=action,
            source_uri=source_uri,
            independence_group=independence_group,
            trust_tier=trust_tier,
            observation_summary=dict(observation),
            extracted_facts=dict(extracted_facts or {}),
            content_sha256=digest,
            collector_actor=collector_actor,
            captured_at_ms=captured_at_ms,
            ttl_ms=ttl_ms,
            contains_untrusted_instructions=suspicious,
            execution_outcome=eff_outcome,
            verification_passed=eff_passed,
            verification_non_vacuous=verification_non_vacuous,
            authz_denied=authz_denied,
        )
        self._records[rec.evidence_id] = rec
        return rec

    def get(self, evidence_id: str) -> EvidenceRecord | None:
        return self._records.get(evidence_id)

    def all_records(self) -> list[EvidenceRecord]:
        return list(self._records.values())

    def resolve_valid_citations(
        self, evidence_ids: tuple[str, ...] | list[str], now_ms: int
    ) -> list[EvidenceRecord]:
        valid: list[EvidenceRecord] = []
        seen: set[str] = set()
        for eid in evidence_ids:
            if eid in seen:
                continue
            rec = self._records.get(eid)
            if rec is not None and rec.is_fresh(now_ms) and rec.is_verified_success():
                valid.append(rec)
                seen.add(eid)
        return valid


@dataclass(frozen=True)
class ClaimRecord:
    """Tier-1 append-only agent claim posted on the ephemeral StagingBlackboard."""

    claim_id: str
    goal_id: str
    collaboration_epoch: int
    agent_id: str
    role: str
    model_family: str
    prompt_framing_id: str
    topic_key: str               # e.g. "service.port", "target.path", "commit.latest"
    claimed_value: str           # normalized claim value, e.g. "8080" vs "9443"
    confidence: float
    cited_evidence_ids: tuple[str, ...] = ()
    cited_memory_ids: tuple[str, ...] = ()
    parent_claim_ids: tuple[str, ...] = ()  # Upstream peer claims visible when formed!
    grounding_status: GroundingStatus = GroundingStatus.UNGROUNDED
    created_at_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "goal_id": self.goal_id,
            "collaboration_epoch": self.collaboration_epoch,
            "agent_id": self.agent_id,
            "role": self.role,
            "model_family": self.model_family,
            "prompt_framing_id": self.prompt_framing_id,
            "topic_key": self.topic_key,
            "claimed_value": self.claimed_value,
            "confidence": round(self.confidence, 4),
            "cited_evidence_ids": list(self.cited_evidence_ids),
            "cited_memory_ids": list(self.cited_memory_ids),
            "parent_claim_ids": list(self.parent_claim_ids),
            "grounding_status": self.grounding_status.value,
            "created_at_ms": self.created_at_ms,
        }


class StagingBlackboard:
    """Tier-1 ephemeral workspace isolated to one `(goal_id, collaboration_epoch)`.

    Never directly readable by `PermissionPolicy`, and cleared/archived on epoch
    rollover so speculative multi-agent chatter never pollutes future goals.
    """

    def __init__(self, goal_id: str, collaboration_epoch: int, ledger: EvidenceLedger) -> None:
        self.goal_id = goal_id
        self.collaboration_epoch = collaboration_epoch
        self._ledger = ledger
        self._claims: dict[str, ClaimRecord] = {}

    def post_claim(
        self,
        *,
        agent_id: str,
        role: str,
        model_family: str,
        topic_key: str,
        claimed_value: str,
        confidence: float,
        cited_evidence_ids: tuple[str, ...] = (),
        cited_memory_ids: tuple[str, ...] = (),
        parent_claim_ids: tuple[str, ...] = (),
        prompt_framing_id: str = "default",
        now_ms: int = 0,
    ) -> ClaimRecord:
        if not (0.0 <= confidence <= 1.0):
            raise ValueError("claim confidence must be within [0.0, 1.0]")
        valid_ev = self._ledger.resolve_valid_citations(cited_evidence_ids, now_ms)
        if valid_ev:
            status = GroundingStatus.GROUNDED_LIVE
        elif parent_claim_ids:
            status = GroundingStatus.PEER_ECHO
        elif cited_memory_ids:
            status = GroundingStatus.MEMORY_ONLY
        else:
            status = GroundingStatus.UNGROUNDED

        cid = new_id("claim")
        claim = ClaimRecord(
            claim_id=cid,
            goal_id=self.goal_id,
            collaboration_epoch=self.collaboration_epoch,
            agent_id=agent_id,
            role=role,
            model_family=model_family,
            prompt_framing_id=prompt_framing_id,
            topic_key=topic_key,
            claimed_value=claimed_value,
            confidence=confidence,
            cited_evidence_ids=tuple(r.evidence_id for r in valid_ev),
            cited_memory_ids=tuple(cited_memory_ids),
            parent_claim_ids=tuple(parent_claim_ids),
            grounding_status=status,
            created_at_ms=now_ms,
        )
        self._claims[cid] = claim
        return claim

    def get_claim(self, claim_id: str) -> ClaimRecord | None:
        return self._claims.get(claim_id)

    def claims_for_topic(self, topic_key: str) -> list[ClaimRecord]:
        return [c for c in self._claims.values() if c.topic_key == topic_key]

    def all_claims(self) -> list[ClaimRecord]:
        return list(self._claims.values())


@dataclass(frozen=True)
class PromotionDecision:
    allowed: bool
    reason: str
    candidate_belief: Belief | None = None


class MemoryPromotionGate:
    """Tier-2 Deterministic Gate preventing multi-agent memory poisoning.

    A claim cluster from Tier-1 can be promoted to a durable `Belief` (ADR-014)
    ONLY IF:
      1. It is NOT flagged by the Correlated Misinformation Detector (`cmid_flagged == False`),
      2. It has `effective_independent_support >= min_independent_sources` (default 1.8)
         OR `kernel_execution_verified == True` (ADR-060 verified postcondition),
      3. Every cited evidence record is fresh and free of untrusted prompt-injection
         markers, and
      4. It carries valid `episode_ids` provenance per ADR-014 `Belief` contract.
    """

    def __init__(self, min_independent_sources: float = 1.8) -> None:
        self.min_independent_sources = min_independent_sources

    def evaluate_promotion(
        self,
        *,
        claims: list[ClaimRecord],
        ledger: EvidenceLedger,
        effective_independent_support: float,
        cmid_flagged: bool,
        kernel_execution_verified: bool,
        episode_id: str,
        now_ms: int = 0,
        execution_outcome: CanonicalStepOutcome = CanonicalStepOutcome.SUCCEEDED,
        verification_non_vacuous: bool = True,
    ) -> PromotionDecision:
        if not claims:
            return PromotionDecision(False, "no claims supplied for promotion")
        if execution_outcome in NON_POSITIVE_OUTCOMES:
            return PromotionDecision(
                False,
                f"blocked: canonical outcome {execution_outcome.value!r} cannot produce positive success knowledge",
            )
        if not verification_non_vacuous:
            return PromotionDecision(
                False,
                "blocked: vacuous or absent verification cannot produce positive success knowledge",
            )
        if cmid_flagged:
            return PromotionDecision(
                False,
                "blocked: consensus flagged for correlated misinformation / shared source",
            )
        # Check grounding: pure peer echo or ungrounded claims can NEVER enter Tier-2
        grounded = [c for c in claims if c.grounding_status == GroundingStatus.GROUNDED_LIVE]
        if not grounded:
            return PromotionDecision(
                False,
                "blocked: ungrounded or peer-echo claims cannot be promoted to durable memory "
                "(anti-hallucination-laundering invariant)",
            )
        for c in grounded:
            for eid in c.cited_evidence_ids:
                ev = ledger.get(eid)
                if ev is None or not ev.is_fresh(now_ms):
                    return PromotionDecision(False, f"blocked: stale or missing evidence {eid}")
                if not ev.is_verified_success():
                    return PromotionDecision(
                        False,
                        f"blocked: evidence {eid} has non-verified outcome {ev.execution_outcome.value!r}",
                    )
                if ev.contains_untrusted_instructions:
                    return PromotionDecision(
                        False,
                        f"blocked: evidence {eid} contains untrusted instruction markers",
                    )

        if (
            not kernel_execution_verified
            and effective_independent_support < self.min_independent_sources
        ):
            return PromotionDecision(
                False,
                f"blocked: effective_independent_support={effective_independent_support:.2f} "
                f"< required {self.min_independent_sources:.2f}",
            )

        lead = grounded[0] if grounded else claims[0]
        statement = f"{lead.topic_key} = {lead.claimed_value}"[:600]
        bounded_conf = min(0.95, max(0.1, sum(c.confidence for c in claims) / len(claims)))
        belief = Belief(
            belief_id=new_id("belief"),
            category="environment",
            statement=statement,
            confidence=bounded_conf,
            importance=0.6,
            provenance={"episode_ids": [episode_id]},
            source="deterministic" if kernel_execution_verified else "model",
        )
        return PromotionDecision(True, "promoted: epistemically independent & verified", belief)
