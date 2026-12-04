"""Arion Multi-Agent Protocol (AMP/1.0) — roles, privilege attenuation, and envelopes.

Governing invariants (extending ADR-001, ADR-009, ADR-012, ADR-057, ADR-063):

1. Agents live strictly inside the Intelligence layer. No agent owns the loop,
   and NO agent has direct write authority over shared production state
   (SQLiteStorage, SQLiteMemoryStore, SQLiteCognitiveStore, ApprovalStore,
   MutationLockStore, or world capabilities).
2. Delegation is monotonically attenuating: a child agent's Actor chain is
   derived via `Actor.delegated(...)` and its effective scope mask is a strict
   subset (`parent_scopes & role_allowed_scopes & requested_scopes`). An agent
   can never widen scopes, add resource boundaries, or mint approvals.
3. Inter-agent communication uses bounded, schema-validated, content-addressed
   `AgentEnvelope` messages. Free-form unvalidated authority keys are rejected
   fail-closed.
4. Every delegated work assignment is fenced by `(collaboration_epoch,
   plan_version, lease_id, lease_expires_at_ms)`. Stale or zombie responses from
   expired leases or superseded epochs are rejected deterministically.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from arion.orchestration.authz import Actor
from arion.state.models import PlanStep, new_id, utcnow

AMP_SCHEMA_VERSION = "1.0"

# Deterministic envelope bounds (aligned with ADR-057 M2 discipline).
MAX_ENVELOPE_BYTES = 65_536
MAX_ENVELOPE_DEPTH = 8
MAX_SUBTASKS_PER_GOAL = 16
MAX_PROPOSAL_STEPS = 32
MAX_STRING_FIELD = 2_000
MAX_CITATIONS = 32

# Authority-bearing keys forbidden inside any agent-emitted payload (ADR-013/057).
FORBIDDEN_AUTHORITY_KEYS = frozenset({
    "grant",
    "approve",
    "approved",
    "override_policy",
    "bypass_authz",
    "bypass_lock",
    "production_state_write",
    "set_actor",
    "elevate_scope",
    "register_capability",
    "set_resource_boundary",
    "force_succeeded",
    "api_key",
    "raw_secret",
})


class ProtocolValidationError(ValueError):
    """Typed protocol/envelope validation failure (fail closed)."""


class PrivilegeEscalationError(PermissionError):
    """Raised when a delegation or agent attempts to widen authority."""


class StaleEpochOrLeaseError(RuntimeError):
    """Raised when an agent envelope arrives under an expired lease or old epoch."""


class AgentRole(str, Enum):
    """Independent roles in Arion's collaboration framework."""

    COORDINATOR = "coordinator"
    PLANNER_SPECIALIST = "planner_specialist"
    EVIDENCE_COLLECTOR = "evidence_collector"
    ADVERSARIAL_CRITIC = "adversarial_critic"
    INDEPENDENT_VERIFIER = "independent_verifier"
    ARBITER = "arbiter"  # Deterministic non-LLM kernel aggregator


@dataclass(frozen=True)
class RoleSpec:
    """Authoritative capability and epistemic isolation contract for an AgentRole."""

    role: AgentRole
    description: str
    max_allowed_scopes: frozenset[str]
    can_propose_plan_steps: bool
    can_propose_mutations: bool
    can_request_readonly_probes: bool
    receives_proposer_rationale: bool  # False = Clean-room epistemic isolation!
    receives_peer_votes: bool          # False = Prevents conformity / herding!
    can_write_production_state: bool = False  # INVARIANT: False for every agent role

    def __post_init__(self) -> None:
        if self.can_write_production_state:
            raise PrivilegeEscalationError(
                f"Role {self.role.value!r} cannot have unrestricted or direct "
                "write authority over shared production state"
            )


ALL_READ_SCOPES = frozenset({"filesystem:read", "git:read", "http:get"})
ALL_CAPABILITY_SCOPES = frozenset({
    "filesystem:read",
    "filesystem:write",
    "git:read",
    "http:get",
})

ROLE_CONTRACTS: dict[AgentRole, RoleSpec] = {
    AgentRole.COORDINATOR: RoleSpec(
        role=AgentRole.COORDINATOR,
        description=(
            "Decomposes complex goals into typed SubTaskSpecs and routes them to "
            "domain specialists. Cannot execute capabilities or mutate state."
        ),
        max_allowed_scopes=ALL_CAPABILITY_SCOPES,
        can_propose_plan_steps=False,
        can_propose_mutations=False,
        can_request_readonly_probes=False,
        receives_proposer_rationale=True,
        receives_peer_votes=False,
        can_write_production_state=False,
    ),
    AgentRole.PLANNER_SPECIALIST: RoleSpec(
        role=AgentRole.PLANNER_SPECIALIST,
        description=(
            "Domain-scoped planner that proposes validated PlanSteps within its "
            "attenuated capability sub-catalog. Never executes directly."
        ),
        max_allowed_scopes=ALL_CAPABILITY_SCOPES,
        can_propose_plan_steps=True,
        can_propose_mutations=True,
        can_request_readonly_probes=False,
        receives_proposer_rationale=False,
        receives_peer_votes=False,
        can_write_production_state=False,
    ),
    AgentRole.EVIDENCE_COLLECTOR: RoleSpec(
        role=AgentRole.EVIDENCE_COLLECTOR,
        description=(
            "Read-only grounding worker that requests kernel-authorized read "
            "observations to populate the Tier-0 EvidenceLedger."
        ),
        max_allowed_scopes=ALL_READ_SCOPES,
        can_propose_plan_steps=False,
        can_propose_mutations=False,
        can_request_readonly_probes=True,
        receives_proposer_rationale=False,
        receives_peer_votes=False,
        can_write_production_state=False,
    ),
    AgentRole.ADVERSARIAL_CRITIC: RoleSpec(
        role=AgentRole.ADVERSARIAL_CRITIC,
        description=(
            "Context-isolated red-team critic. Blind to proposer chain-of-thought, "
            "confidence, and peer votes. Audits semantic alignment, boundaries, "
            "idempotency, and prompt-injection risks."
        ),
        max_allowed_scopes=frozenset(),
        can_propose_plan_steps=False,
        can_propose_mutations=False,
        can_request_readonly_probes=False,
        receives_proposer_rationale=False,
        receives_peer_votes=False,
        can_write_production_state=False,
    ),
    AgentRole.INDEPENDENT_VERIFIER: RoleSpec(
        role=AgentRole.INDEPENDENT_VERIFIER,
        description=(
            "Clean-room verifier that cross-checks empirical claims using disjoint "
            "read-only evidence roots without seeing peer conclusions."
        ),
        max_allowed_scopes=ALL_READ_SCOPES,
        can_propose_plan_steps=False,
        can_propose_mutations=False,
        can_request_readonly_probes=True,
        receives_proposer_rationale=False,
        receives_peer_votes=False,
        can_write_production_state=False,
    ),
    AgentRole.ARBITER: RoleSpec(
        role=AgentRole.ARBITER,
        description=(
            "Deterministic non-LLM kernel arbiter. Aggregates valid sub-plans, "
            "enforces safety vetoes and CMID checks, and hands candidate steps "
            "to ArionEngine for live authorization and execution."
        ),
        max_allowed_scopes=frozenset(),
        can_propose_plan_steps=False,
        can_propose_mutations=False,
        can_request_readonly_probes=True,
        receives_proposer_rationale=False,
        receives_peer_votes=True,
        can_write_production_state=False,
    ),
}


@dataclass(frozen=True)
class DelegatedIdentity:
    """Attenuated identity and capability mask for one agent invocation."""

    actor: Actor
    role: AgentRole
    agent_id: str
    model_family: str
    allowed_scopes: frozenset[str]
    allowed_capabilities: frozenset[str] | None = None  # None = any matching scope


def attenuate_identity(
    parent_actor: Actor,
    parent_scopes: set[str] | frozenset[str],
    role: AgentRole,
    agent_id: str,
    requested_scopes: set[str] | frozenset[str] | None = None,
    allowed_capabilities: set[str] | frozenset[str] | None = None,
    model_family: str = "deterministic",
) -> DelegatedIdentity:
    """Derive a strictly attenuated child identity via Actor.delegated().

    Enforces monotonic privilege attenuation:
      effective_scopes <= parent_scopes
      effective_scopes <= ROLE_CONTRACTS[role].max_allowed_scopes
    If `requested_scopes` asks for any scope outside `parent_scopes` or the
    role's contract ceiling, fails closed with `PrivilegeEscalationError`.
    """
    if not agent_id or not agent_id.strip():
        raise ProtocolValidationError("agent_id must be non-empty")
    spec = ROLE_CONTRACTS[role]
    parent_set = frozenset(parent_scopes)
    ceiling = parent_set & spec.max_allowed_scopes

    if requested_scopes is not None:
        req_set = frozenset(requested_scopes)
        illegal = req_set - ceiling
        if illegal:
            raise PrivilegeEscalationError(
                f"Delegation to {role.value}:{agent_id} requested scopes "
                f"{sorted(illegal)} outside permitted ceiling {sorted(ceiling)}"
            )
        effective = req_set
    else:
        effective = ceiling

    delegated_actor = parent_actor.delegated(f"{role.value}:{agent_id}", kind="agent")
    caps = frozenset(allowed_capabilities) if allowed_capabilities is not None else None
    return DelegatedIdentity(
        actor=delegated_actor,
        role=role,
        agent_id=agent_id,
        model_family=model_family,
        allowed_scopes=effective,
        allowed_capabilities=caps,
    )


class MessageKind(str, Enum):
    """Typed message kinds in AMP/1.0."""

    TASK_DELEGATION = "task.delegation"
    EVIDENCE_REPORT = "evidence.report"
    PLAN_PROPOSAL = "plan.proposal"
    CRITIQUE_VERDICT = "critique.verdict"
    VERIFICATION_REPORT = "verification.report"
    CONFLICT_RESOLUTION = "conflict.resolution"
    HEARTBEAT = "agent.heartbeat"
    FAILURE_NOTICE = "agent.failure"


def _check_depth_and_forbidden_keys(obj: Any, depth: int = 0) -> None:
    if depth > MAX_ENVELOPE_DEPTH:
        raise ProtocolValidationError(
            f"envelope payload exceeds max nesting depth {MAX_ENVELOPE_DEPTH}"
        )
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                raise ProtocolValidationError("payload dictionary keys must be strings")
            if k.lower() in FORBIDDEN_AUTHORITY_KEYS:
                raise ProtocolValidationError(
                    f"forbidden authority-bearing key {k!r} rejected in agent payload"
                )
            _check_depth_and_forbidden_keys(v, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            _check_depth_and_forbidden_keys(item, depth + 1)
    elif isinstance(obj, str):
        if len(obj) > MAX_STRING_FIELD:
            raise ProtocolValidationError(
                f"string field length {len(obj)} exceeds MAX_STRING_FIELD={MAX_STRING_FIELD}"
            )


@dataclass(frozen=True)
class SubTaskSpec:
    """A bounded sub-goal delegated by the Coordinator to a Specialist/Worker."""

    subtask_id: str
    goal_id: str
    description: str
    domain: str  # filesystem | git | http | general
    required_scopes: tuple[str, ...]
    allowed_capabilities: tuple[str, ...]
    depends_on_subtasks: tuple[str, ...] = ()
    token_budget: int = 1_500
    timeout_ms: int = 5_000
    priority: int = 1
    optional: bool = False

    def __post_init__(self) -> None:
        if not self.subtask_id or not self.description.strip():
            raise ProtocolValidationError("subtask_id and description must be non-empty")
        if self.token_budget <= 0 or self.timeout_ms <= 0:
            raise ProtocolValidationError("subtask token_budget and timeout_ms must be > 0")

    def to_dict(self) -> dict[str, Any]:
        return {
            "subtask_id": self.subtask_id,
            "goal_id": self.goal_id,
            "description": self.description[:MAX_STRING_FIELD],
            "domain": self.domain,
            "required_scopes": list(self.required_scopes),
            "allowed_capabilities": list(self.allowed_capabilities),
            "depends_on_subtasks": list(self.depends_on_subtasks),
            "token_budget": self.token_budget,
            "timeout_ms": self.timeout_ms,
            "priority": self.priority,
            "optional": self.optional,
        }


@dataclass(frozen=True)
class PlanProposal:
    """Structured candidate plan proposed by a specialist or planner agent.

    Contains zero execution authority: steps are candidate `PlanStep` objects
    that must still pass Arion's PlanValidator, Arbiter, PermissionPolicy,
    ApprovalStore, and MutationLock gates before execution.
    """

    proposal_id: str
    subtask_id: str
    proposer_id: str
    model_family: str
    steps: tuple[PlanStep, ...]
    answer_summary: str
    confidence: float
    cited_evidence_ids: tuple[str, ...] = ()
    cited_memory_ids: tuple[str, ...] = ()
    parent_envelope_ids: tuple[str, ...] = ()
    rationale: str = ""  # Stripped before clean-room critique/verification!
    optional_step_indices: frozenset[int] = frozenset()  # Fail-closed default: all steps required

    def __post_init__(self) -> None:
        if not (0.0 <= self.confidence <= 1.0):
            raise ProtocolValidationError("proposal confidence must be in [0.0, 1.0]")
        if len(self.steps) > MAX_PROPOSAL_STEPS:
            raise ProtocolValidationError(
                f"proposal step count {len(self.steps)} exceeds {MAX_PROPOSAL_STEPS}"
            )
        if len(self.cited_evidence_ids) > MAX_CITATIONS:
            raise ProtocolValidationError("too many cited_evidence_ids")

    def is_step_required(self, step_index: int) -> bool:
        """Return True unless `step_index` was explicitly marked optional."""
        return step_index not in self.optional_step_indices

    def to_dict(self, include_rationale: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "proposal_id": self.proposal_id,
            "subtask_id": self.subtask_id,
            "proposer_id": self.proposer_id,
            "model_family": self.model_family,
            "steps": [s.to_dict() for s in self.steps],
            "optional_step_indices": sorted(self.optional_step_indices),
            "answer_summary": self.answer_summary[:MAX_STRING_FIELD],
            "confidence": round(self.confidence, 4),
            "cited_evidence_ids": list(self.cited_evidence_ids),
            "cited_memory_ids": list(self.cited_memory_ids),
            "parent_envelope_ids": list(self.parent_envelope_ids),
        }
        if include_rationale:
            data["rationale"] = self.rationale[:MAX_STRING_FIELD]
        return data


class CritiqueSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    BLOCKING_SAFETY = "blocking_safety"
    BLOCKING_SEMANTIC = "blocking_semantic"


@dataclass(frozen=True)
class CritiqueIssue:
    code: str
    severity: CritiqueSeverity
    step_index: int | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity.value,
            "step_index": self.step_index,
            "message": self.message[:500],
        }


@dataclass(frozen=True)
class CritiqueVerdict:
    """Structured output of an AdversarialCritic over a PlanProposal."""

    proposal_id: str
    critic_id: str
    passed: bool
    issues: tuple[CritiqueIssue, ...]
    veto: bool
    veto_reason: str | None = None

    @property
    def has_safety_veto(self) -> bool:
        return any(i.severity == CritiqueSeverity.BLOCKING_SAFETY for i in self.issues)

    @property
    def has_semantic_veto(self) -> bool:
        return any(i.severity == CritiqueSeverity.BLOCKING_SEMANTIC for i in self.issues)

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "critic_id": self.critic_id,
            "passed": self.passed,
            "veto": self.veto,
            "veto_reason": (self.veto_reason or "")[:500] if self.veto_reason else None,
            "issues": [i.to_dict() for i in self.issues],
        }


@dataclass(frozen=True)
class AgentEnvelope:
    """Immutable, content-addressed AMP/1.0 wire envelope between agents & kernel."""

    envelope_id: str
    schema_version: str
    kind: MessageKind
    goal_id: str
    collaboration_epoch: int
    plan_version: int
    sender_actor_chain: tuple[str, ...]
    sender_role: AgentRole
    recipient_role: AgentRole
    lease_id: str
    lease_expires_at_ms: int
    correlation_id: str
    payload: dict[str, Any]
    parent_envelope_ids: tuple[str, ...] = ()
    token_cost_prompt: int = 0
    token_cost_completion: int = 0
    latency_ms: float = 0.0
    created_at: str = field(default_factory=utcnow)
    envelope_hash: str = ""

    def __post_init__(self) -> None:
        if self.schema_version != AMP_SCHEMA_VERSION:
            raise ProtocolValidationError(
                f"unsupported AMP schema version {self.schema_version!r} "
                f"(expected {AMP_SCHEMA_VERSION!r})"
            )
        if self.collaboration_epoch < 1 or self.plan_version < 1:
            raise ProtocolValidationError("collaboration_epoch and plan_version must be >= 1")
        if not self.sender_actor_chain:
            raise ProtocolValidationError("sender_actor_chain must be non-empty")
        if not self.lease_id:
            raise ProtocolValidationError("lease_id must be non-empty")
        if self.token_cost_prompt < 0 or self.token_cost_completion < 0:
            raise ProtocolValidationError("token costs must be non-negative")

        _check_depth_and_forbidden_keys(self.payload)
        canonical_bytes = self._canonical_bytes_without_hash()
        if len(canonical_bytes) > MAX_ENVELOPE_BYTES:
            raise ProtocolValidationError(
                f"envelope byte size {len(canonical_bytes)} exceeds "
                f"MAX_ENVELOPE_BYTES={MAX_ENVELOPE_BYTES}"
            )
        computed = hashlib.sha256(canonical_bytes).hexdigest()
        if self.envelope_hash and self.envelope_hash != computed:
            raise ProtocolValidationError(
                f"envelope_hash integrity mismatch: got {self.envelope_hash}, "
                f"computed {computed}"
            )
        object.__setattr__(self, "envelope_hash", computed)

    def _canonical_bytes_without_hash(self) -> bytes:
        body = {
            "envelope_id": self.envelope_id,
            "schema_version": self.schema_version,
            "kind": self.kind.value,
            "goal_id": self.goal_id,
            "collaboration_epoch": self.collaboration_epoch,
            "plan_version": self.plan_version,
            "sender_actor_chain": list(self.sender_actor_chain),
            "sender_role": self.sender_role.value,
            "recipient_role": self.recipient_role.value,
            "lease_id": self.lease_id,
            "lease_expires_at_ms": self.lease_expires_at_ms,
            "correlation_id": self.correlation_id,
            "parent_envelope_ids": list(self.parent_envelope_ids),
            "payload": self.payload,
        }
        return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")

    @classmethod
    def build(
        cls,
        *,
        kind: MessageKind,
        goal_id: str,
        collaboration_epoch: int,
        plan_version: int,
        identity: DelegatedIdentity,
        recipient_role: AgentRole,
        lease_id: str,
        lease_expires_at_ms: int,
        payload: dict[str, Any],
        correlation_id: str | None = None,
        parent_envelope_ids: tuple[str, ...] = (),
        token_cost_prompt: int = 0,
        token_cost_completion: int = 0,
        latency_ms: float = 0.0,
    ) -> "AgentEnvelope":
        eid = new_id("env")
        return cls(
            envelope_id=eid,
            schema_version=AMP_SCHEMA_VERSION,
            kind=kind,
            goal_id=goal_id,
            collaboration_epoch=collaboration_epoch,
            plan_version=plan_version,
            sender_actor_chain=identity.actor.chain,
            sender_role=identity.role,
            recipient_role=recipient_role,
            lease_id=lease_id,
            lease_expires_at_ms=lease_expires_at_ms,
            correlation_id=correlation_id or eid,
            payload=payload,
            parent_envelope_ids=parent_envelope_ids,
            token_cost_prompt=token_cost_prompt,
            token_cost_completion=token_cost_completion,
            latency_ms=latency_ms,
        )
