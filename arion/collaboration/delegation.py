"""Task Delegation, Result Aggregation, Cost Accounting, and Failure Recovery
(Tasks 1, 2, 4, 9, 10).

Key guarantees:
  - Monotonic scope attenuation on every subtask dispatch.
  - Subtask DAG validation (cycle & missing-dependency rejection).
  - Deterministic step-DAG stitching with index remapping and read-only step
    deduplication (`aggregate_subplan_proposals`).
  - Lease & collaboration-epoch fencing (`LeaseTable`): late responses from
    timed-out or crashed ("zombie") agents are deterministically dropped.
  - Per-agent `AgentCircuitBreaker` (`CLOSED -> OPEN -> HALF_OPEN`).
  - Role-asymmetric failure recovery:
      * Specialist unavailable -> backup specialist / deterministic planner.
      * Coordinator unavailable -> fallback to Single-Agent spine.
      * Critic unavailable on READ-ONLY plan -> audited degradation to
        `DeterministicAdversarialCritic`.
      * Critic unavailable on MUTATING plan -> FAIL CLOSED / Human Escalation
        (`REQUIRE_APPROVAL`), never silent auto-pass!
  - Full accounting of LLM calls, prompt/completion tokens, AMP envelopes,
    wire bytes, coordination operations, latency, and USD cost.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from arion.capabilities.registry import CapabilityRegistry, is_mutating
from arion.collaboration.conflict import (
    CandidateBundle,
    ConflictResolutionResult,
    ConflictResolver,
    HumanEscalationDossier,
    ResolutionStatus,
)
from arion.collaboration.evidence import (
    EvidenceLedger,
    StagingBlackboard,
    _KernelEvidenceAuthority,
)
from arion.collaboration.misinformation import (
    CorrelatedMisinformationDetector,
    MisinformationAuditResult,
)
from arion.collaboration.protocol import (
    AgentEnvelope,
    AgentRole,
    CritiqueVerdict,
    DelegatedIdentity,
    MAX_SUBTASKS_PER_GOAL,
    MessageKind,
    PlanProposal,
    ProtocolValidationError,
    StaleEpochOrLeaseError,
    SubTaskSpec,
    attenuate_identity,
)
from arion.collaboration.verification import (
    CleanRoomVerificationReport,
    DeterministicAdversarialCritic,
    IndependentClaimVerifier,
)
from arion.intelligence.plan_validator import topo_sort_steps
from arion.orchestration.authz import Actor, PermissionPolicy
from arion.state.models import PlanStep, new_id


class ArchitectureMode(str, Enum):
    """The six collaboration topologies evaluated in Agent 12."""

    SINGLE_AGENT = "single_agent"
    SUPERVISOR_WORKER = "supervisor_worker"
    PEER_REVIEW = "peer_review"
    SPECIALIST_ROUTER = "specialist_router"
    ENSEMBLE_VOTING = "ensemble_voting"
    ARION_BOUNDED = "arion_bounded"  # Recommended Risk-Gated Epistemic Collaboration


class AgentUnavailableError(RuntimeError):
    """Raised when an invoked agent times out, crashes, or hits rate limits."""

    def __init__(self, agent_id: str, reason: str = "agent_timeout") -> None:
        super().__init__(f"agent {agent_id!r} unavailable: {reason}")
        self.agent_id = agent_id
        self.reason = reason


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class AgentCircuitBreaker:
    """Sliding-threshold circuit breaker isolating unhealthy agent endpoints."""

    failure_threshold: int = 2
    cooldown_ms: int = 30_000
    _failures: dict[str, int] = field(default_factory=dict)
    _opened_at_ms: dict[str, int] = field(default_factory=dict)
    _states: dict[str, CircuitState] = field(default_factory=dict)

    def state(self, agent_id: str, now_ms: int) -> CircuitState:
        st = self._states.get(agent_id, CircuitState.CLOSED)
        if st == CircuitState.OPEN:
            opened_at = self._opened_at_ms.get(agent_id, 0)
            if now_ms - opened_at >= self.cooldown_ms:
                self._states[agent_id] = CircuitState.HALF_OPEN
                return CircuitState.HALF_OPEN
        return st

    def allow_request(self, agent_id: str, now_ms: int) -> bool:
        return self.state(agent_id, now_ms) in (
            CircuitState.CLOSED,
            CircuitState.HALF_OPEN,
        )

    def record_success(self, agent_id: str) -> None:
        self._failures[agent_id] = 0
        self._states[agent_id] = CircuitState.CLOSED
        self._opened_at_ms.pop(agent_id, None)

    def record_failure(self, agent_id: str, now_ms: int) -> CircuitState:
        count = self._failures.get(agent_id, 0) + 1
        self._failures[agent_id] = count
        if count >= self.failure_threshold:
            self._states[agent_id] = CircuitState.OPEN
            self._opened_at_ms[agent_id] = now_ms
        return self._states.get(agent_id, CircuitState.CLOSED)


@dataclass(frozen=True)
class LeaseEntry:
    lease_id: str
    goal_id: str
    collaboration_epoch: int
    plan_version: int
    agent_id: str
    role: AgentRole
    issued_at_ms: int
    expires_at_ms: int
    reclaimed: bool = False


class LeaseTable:
    """Epoch- and deadline-fenced lease registry for delegated agent tasks.

    Mirrors ADR-025/042/052 lease discipline: if an agent times out, its lease
    is marked `reclaimed=True` and `collaboration_epoch` advances. If the slow
    agent wakes up later and submits an envelope, `verify_envelope_fencing`
    deterministically rejects it (`StaleEpochOrLeaseError`).
    """

    def __init__(self) -> None:
        self._leases: dict[str, LeaseEntry] = {}
        self.active_epoch: int = 1

    def issue_lease(
        self,
        *,
        goal_id: str,
        plan_version: int,
        agent_id: str,
        role: AgentRole,
        now_ms: int,
        ttl_ms: int = 5_000,
    ) -> LeaseEntry:
        lid = new_id("lease")
        entry = LeaseEntry(
            lease_id=lid,
            goal_id=goal_id,
            collaboration_epoch=self.active_epoch,
            plan_version=plan_version,
            agent_id=agent_id,
            role=role,
            issued_at_ms=now_ms,
            expires_at_ms=now_ms + ttl_ms,
            reclaimed=False,
        )
        self._leases[lid] = entry
        return entry

    def reclaim_lease_and_advance_epoch(self, lease_id: str) -> int:
        old = self._leases.get(lease_id)
        if old is not None and not old.reclaimed:
            self._leases[lease_id] = LeaseEntry(
                lease_id=old.lease_id,
                goal_id=old.goal_id,
                collaboration_epoch=old.collaboration_epoch,
                plan_version=old.plan_version,
                agent_id=old.agent_id,
                role=old.role,
                issued_at_ms=old.issued_at_ms,
                expires_at_ms=old.expires_at_ms,
                reclaimed=True,
            )
        self.active_epoch += 1
        return self.active_epoch

    def verify_envelope_fencing(self, envelope: AgentEnvelope, now_ms: int) -> None:
        if envelope.collaboration_epoch != self.active_epoch:
            raise StaleEpochOrLeaseError(
                f"Zombie envelope {envelope.envelope_id} rejected: envelope epoch "
                f"{envelope.collaboration_epoch} != active epoch {self.active_epoch}"
            )
        lease = self._leases.get(envelope.lease_id)
        if lease is None:
            raise StaleEpochOrLeaseError(
                f"Unknown lease_id {envelope.lease_id!r} on envelope {envelope.envelope_id}"
            )
        if lease.reclaimed:
            raise StaleEpochOrLeaseError(
                f"Reclaimed lease {lease.lease_id!r} cannot submit envelope {envelope.envelope_id}"
            )
        if now_ms > lease.expires_at_ms:
            raise StaleEpochOrLeaseError(
                f"Expired lease {lease.lease_id!r}: now_ms={now_ms} > expires_at_ms={lease.expires_at_ms}"
            )


@dataclass
class CostMetrics:
    """Exact resource, communication, coordination, and latency accounting."""

    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    envelopes_exchanged: int = 0
    envelope_bytes: int = 0
    coordination_ops: int = 0   # Lease claims, schema checks, DAG validations, CMID passes
    wall_latency_ms: float = 0.0
    degraded_events: int = 0
    failover_count: int = 0

    # Reference blended pricing ($3.00 / 1M prompt tokens, $15.00 / 1M completion tokens)
    PROMPT_USD_PER_1M: float = 3.00
    COMPLETION_USD_PER_1M: float = 15.00

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def estimated_usd(self) -> float:
        return (
            (self.prompt_tokens / 1_000_000.0) * self.PROMPT_USD_PER_1M
            + (self.completion_tokens / 1_000_000.0) * self.COMPLETION_USD_PER_1M
        )

    def record_envelope(self, env: AgentEnvelope, sequential_latency: bool = True) -> None:
        self.envelopes_exchanged += 1
        raw = json.dumps(env.payload, sort_keys=True).encode("utf-8")
        self.envelope_bytes += len(raw) + 256  # header + hash overhead
        self.coordination_ops += 1
        if env.token_cost_prompt > 0 or env.token_cost_completion > 0:
            self.llm_calls += 1
            self.prompt_tokens += env.token_cost_prompt
            self.completion_tokens += env.token_cost_completion
        if sequential_latency:
            self.wall_latency_ms += env.latency_ms

    def record_parallel_wave(self, envelopes: list[AgentEnvelope]) -> None:
        max_lat = 0.0
        for env in envelopes:
            self.record_envelope(env, sequential_latency=False)
            max_lat = max(max_lat, env.latency_ms)
        self.wall_latency_ms += max_lat

    def to_dict(self) -> dict[str, Any]:
        return {
            "llm_calls": self.llm_calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "envelopes_exchanged": self.envelopes_exchanged,
            "envelope_bytes": self.envelope_bytes,
            "coordination_ops": self.coordination_ops,
            "wall_latency_ms": round(self.wall_latency_ms, 2),
            "estimated_usd": round(self.estimated_usd, 6),
            "degraded_events": self.degraded_events,
            "failover_count": self.failover_count,
        }


def validate_subtask_dag(subtasks: list[SubTaskSpec]) -> list[SubTaskSpec]:
    """Validate subtask count, uniqueness, dependencies, and acyclicity (Kahn's algorithm)."""
    if not subtasks:
        raise ProtocolValidationError("Coordinator produced zero subtasks")
    if len(subtasks) > MAX_SUBTASKS_PER_GOAL:
        raise ProtocolValidationError(
            f"Subtask count {len(subtasks)} exceeds MAX_SUBTASKS_PER_GOAL={MAX_SUBTASKS_PER_GOAL}"
        )
    by_id: dict[str, SubTaskSpec] = {}
    for st in subtasks:
        if st.subtask_id in by_id:
            raise ProtocolValidationError(f"Duplicate subtask_id {st.subtask_id!r}")
        by_id[st.subtask_id] = st

    in_deg: dict[str, int] = {st.subtask_id: 0 for st in subtasks}
    children: dict[str, list[str]] = {st.subtask_id: [] for st in subtasks}

    for st in subtasks:
        for dep in st.depends_on_subtasks:
            if dep not in by_id:
                raise ProtocolValidationError(
                    f"Subtask {st.subtask_id!r} depends on unknown subtask {dep!r}"
                )
            if dep == st.subtask_id:
                raise ProtocolValidationError(
                    f"Subtask {st.subtask_id!r} cannot depend on itself"
                )
            in_deg[st.subtask_id] += 1
            children[dep].append(st.subtask_id)

    ready = [st.subtask_id for st in subtasks if in_deg[st.subtask_id] == 0]
    ordered: list[SubTaskSpec] = []
    while ready:
        curr = ready.pop(0)
        ordered.append(by_id[curr])
        for ch in children[curr]:
            in_deg[ch] -= 1
            if in_deg[ch] == 0:
                ready.append(ch)

    if len(ordered) != len(subtasks):
        raise ProtocolValidationError("Cycle detected in SubTaskSpec dependency graph")
    return ordered


def aggregate_subplan_proposals(
    ordered_subtasks: list[SubTaskSpec],
    proposals_by_subtask: dict[str, PlanProposal],
    registry: CapabilityRegistry,
) -> tuple[PlanStep, ...]:
    """Deterministic stitching of sub-task PlanProposals into one valid DAG of PlanSteps.

    1. Remaps local step indices into a single global topological namespace.
    2. Wires inter-subtask `depends_on` edges so every first step of child
       subtask B waits on terminal step(s) of prerequisite subtask A.
    3. Deduplicates identical read-only `(capability, action, canonical_params)`
       steps across specialists, rewiring downstream dependencies cleanly!
    4. Never deduplicates mutating steps (`is_mutating(spec) == True`).
    """
    merged: list[PlanStep] = []
    readonly_dedup_index: dict[str, int] = {}
    subtask_terminal_indices: dict[str, list[int]] = {}

    for st in ordered_subtasks:
        prop = proposals_by_subtask.get(st.subtask_id)
        if prop is None:
            if st.optional:
                subtask_terminal_indices[st.subtask_id] = []
                continue
            raise ProtocolValidationError(
                f"Missing required proposal for subtask {st.subtask_id!r}"
            )

        prereq_terminals: list[int] = []
        for dep_st_id in st.depends_on_subtasks:
            prereq_terminals.extend(subtask_terminal_indices.get(dep_st_id, []))

        local_to_global: dict[int, int] = {}
        produced_globals: list[int] = []

        for local_step in topo_sort_steps(list(prop.steps)):
            spec = registry.action_spec(local_step.capability, local_step.action)
            read_only = spec is not None and not is_mutating(spec)
            dedup_key = json.dumps(
                {
                    "c": local_step.capability,
                    "a": local_step.action,
                    "p": local_step.params,
                },
                sort_keys=True,
            )

            if read_only and dedup_key in readonly_dedup_index:
                existing_idx = readonly_dedup_index[dedup_key]
                local_to_global[local_step.index] = existing_idx
                produced_globals.append(existing_idx)
                continue

            remapped_deps: list[int] = []
            if local_step.depends_on:
                for d in local_step.depends_on:
                    if d in local_to_global and local_to_global[d] not in remapped_deps:
                        remapped_deps.append(local_to_global[d])
            else:
                for pt in prereq_terminals:
                    if pt not in remapped_deps:
                        remapped_deps.append(pt)

            global_idx = len(merged)
            new_step = PlanStep(
                index=global_idx,
                intent=local_step.intent,
                capability=local_step.capability,
                action=local_step.action,
                scope=spec.required_scope if spec is not None else local_step.scope,
                params=dict(local_step.params),
                verification=local_step.verification,
                max_attempts=local_step.max_attempts,
                depends_on=sorted(remapped_deps),
                guidance=list(local_step.guidance),
            )
            merged.append(new_step)
            local_to_global[local_step.index] = global_idx
            produced_globals.append(global_idx)
            if read_only:
                readonly_dedup_index[dedup_key] = global_idx

        subtask_terminal_indices[st.subtask_id] = (
            [produced_globals[-1]] if produced_globals else prereq_terminals
        )

    return tuple(merged)


@dataclass(frozen=True)
class RoutingDecision:
    """Decision of Arion's Complexity & Risk Router (`ARION_BOUNDED`)."""

    use_specialists: bool
    run_adversarial_critic: bool
    run_independent_verifier: bool
    max_agents: int
    reason: str


class ComplexityRiskRouter:
    """Deterministic gatekeeper preventing unnecessary multi-agent overhead!

    Directly enforces Agent 12 Restriction 1 ("Do not assume more agents
    automatically produce better answers"):
      - Routine single-domain read-only goals stay on the fast Single-Agent
        spine (1 agent, 1x cost, 0 handoff overhead).
      - Multi-domain goals activate domain-scoped Specialists (`<= 3` workers).
      - Mutating, security-sensitive, prompt-injection-exposed, or ambiguous
        goals activate the Clean-Room `AdversarialCritic` (+ `IndependentVerifier`
        when shared-source / conflict risk is present).
    """

    _MUTATION_HINTS = (
        "write",
        "append",
        "rename",
        "move",
        "delete",
        "remove",
        "update",
        "modify",
        "overwrite",
        "cleanup",
    )

    def route(
        self,
        goal_description: str,
        *,
        detected_domains: set[str],
        has_untrusted_or_multi_source_evidence: bool = False,
        budget_tight: bool = False,
    ) -> RoutingDecision:
        low = goal_description.lower()
        mutating_intent = any(tok in low for tok in self._MUTATION_HINTS)
        multi_domain = len(detected_domains) >= 2

        if budget_tight and not mutating_intent and not has_untrusted_or_multi_source_evidence:
            return RoutingDecision(
                use_specialists=False,
                run_adversarial_critic=False,
                run_independent_verifier=False,
                max_agents=1,
                reason="tight-budget single-domain read-only fast path",
            )

        if not multi_domain and not mutating_intent and not has_untrusted_or_multi_source_evidence:
            return RoutingDecision(
                use_specialists=False,
                run_adversarial_critic=False,
                run_independent_verifier=False,
                max_agents=1,
                reason="routine single-domain read-only goal -> Single-Agent fast path",
            )

        use_spec = multi_domain and not budget_tight
        run_critic = mutating_intent or has_untrusted_or_multi_source_evidence or multi_domain
        run_verifier = has_untrusted_or_multi_source_evidence
        max_ag = (
            (1 + len(detected_domains) if use_spec else 1)
            + (1 if run_critic else 0)
            + (1 if run_verifier else 0)
        )
        return RoutingDecision(
            use_specialists=use_spec,
            run_adversarial_critic=run_critic,
            run_independent_verifier=run_verifier,
            max_agents=min(6, max_ag),
            reason=(
                f"risk-gated escalation (multi_domain={multi_domain}, "
                f"mutating={mutating_intent}, untrusted_or_conflict={has_untrusted_or_multi_source_evidence})"
            ),
        )


@dataclass(frozen=True)
class CollaborationOutcome:
    """Immutable result produced by any architecture mode.

    Notice: NO production state has been mutated! The caller (`ArionEngine`)
    receives a validated candidate `PlanStep` tuple (or a fail-closed refusal
    or a Human Escalation Dossier) plus full audit/cost telemetry.
    """

    architecture: ArchitectureMode
    status: ResolutionStatus
    steps: tuple[PlanStep, ...]
    final_answer: str
    critique_verdicts: tuple[CritiqueVerdict, ...]
    cmid_audits: tuple[MisinformationAuditResult, ...]
    verification_reports: tuple[CleanRoomVerificationReport, ...]
    conflict_resolution: ConflictResolutionResult | None
    escalation_dossier: HumanEscalationDossier | None
    cost: CostMetrics
    zombie_envelopes_dropped: int = 0
    degraded_mode: bool = False
    production_state_mutated_by_agents: bool = False  # Always False by invariant!
    explanation: str = ""

    def __post_init__(self) -> None:
        if self.production_state_mutated_by_agents:
            raise PermissionError(
                "INVARIANT VIOLATION: agents must never directly mutate shared production state"
            )
