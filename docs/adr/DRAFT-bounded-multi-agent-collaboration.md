# ADR-TBD (Draft — Pending Central ADR Registry) — Risk-Gated Multi-Agent Collaboration and Epistemic Isolation

- **Status:** Draft Proposal — **ADR number intentionally deferred to the Central ADR Registry** per Central Integration Round Instruction 3 (resolving the 4-way `ADR-064` numbering collision across open PRs `#25`/`#27`, `#28`, `#29`, and Agent 12's initial Turn-1 draft). Reference library & 30-benchmark verification suite implemented in `arion/collaboration/`; default `bootstrap.build_engine()` spine unchanged.
- **Date:** 2026-12-03
- **Baseline:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`)
- **Related:** ADR-001 (architectural boundaries), ADR-004 (explicit orchestration state machine), ADR-005 (`ModelRouter` abstraction), ADR-009 (resource-aware authorization & `Actor` delegation chains), ADR-010 (execution semantics), ADR-012/013/014 (memory ≠ authority, poisoning defenses, provenance beliefs), ADR-018/058 (durable approval queue & API), ADR-021..031 (locks, scheduler, capacity & goal ceilings), ADR-040..056 (revision & plan-lineage fences), ADR-057 (model-backed intelligence path), ADR-060 (verified outcome execution), ADR-061/062/063 (multi-resource declarations, projections & lock/approval coverage).
- **Full Investigation & Empirical Benchmark Report:** [`docs/agent-12-multi-agent-collaboration.md`](../agent-12-multi-agent-collaboration.md)

---

## Context

As Arion expands beyond single-capability repository inspection toward multi-domain workflows (`filesystem`, `git`, `http`, notifications) and multi-resource mutations (`M9-B.3`), a recurring architectural question arises: **should Arion replace or augment its single-planner cognitive seam with multiple collaborating agents?**

Two failure classes bound the design space in opposite directions:

1. **Unconditional multi-agent swarms degrade efficiency and amplify correlated error.** Measured across 30 deterministic benchmarks (`B01`–`B30` in `arion/collaboration/benchmarks.py`), a 5-agent homogeneous ensemble (`ensemble_voting`) achieves no better verified accuracy than a single agent (`10/30`, `33.3%`) while multiplying token spend by `3.61x`, driving net utility negative (`-0.0478`), and unanimously endorsing poisoned shared documents (`B16`, `5/5` agreement with `N_eff = 1.00`). Supervisor–worker hierarchies lose exact boundary parameters across summarization hops (`B03`) and amplify provider `429` storms (`B30`).
2. **Unchecked single-proposer cognition is vulnerable to self-licensing, prompt injection, and cross-domain omission.** Without an epistemically isolated critic and source-lineage verification, single-proposer plans emit read-only false successes on mutating goals (`ADR-060 §1.1`, `B11`), miss secondary-role path traversals (`B12`), follow indirect prompt injections (`B13`), and trust stale beliefs over fresh observations (`B22`).

---

## Decisions

### D1 — Agents Propose; the Orchestration Kernel Commits (Zero Agent State Authority)

All collaborating roles (`Coordinator`, `PlannerSpecialist`, `EvidenceCollector`, `AdversarialCritic`, `IndependentVerifier`) reside strictly inside the **Intelligence** layer (`ADR-001`). **No agent holds a reference to, or direct write authority over, `SQLiteStorage`, `SQLiteMemoryStore`, `SQLiteCognitiveStore`, `ApprovalStore`, `MutationLockStore`, or live `Capability.execute()`.** Collaboration produces an immutable `CollaborationOutcome` containing candidate `PlanStep` objects (or a fail-closed refusal / `HumanEscalationDossier`) that must traverse `ArionEngine`'s unchanged authorization, approval, canonical lock-set, execution, and `_verify()` spine.

### D2 — Risk-Gated Escalation (`ComplexityRiskRouter`), Never Always-On Swarms

Single-domain read-only goals with clean context remain on the `max_agents = 1` fast path (`1.0x` token and latency cost). Multi-agent roles activate **only** when `ComplexityRiskRouter` detects multi-domain scope ($\ge 2$ capability domains), state-mutating intent (`is_mutating(spec)`), or untrusted/conflicting evidence sources.

### D3 — Monotonic Privilege Attenuation via `Actor.delegated()`

Every delegated invocation constructs a child `DelegatedIdentity` whose actor chain extends `parent_actor.delegated(f"{role}:{agent_id}")` and whose effective scope set satisfies:

$$\mathcal{S}_{\text{child}} \subseteq \mathcal{S}_{\text{parent}} \cap \mathcal{S}_{\text{role\_max}}$$

Any attempt to request a scope outside this intersection raises `PrivilegeEscalationError` (fail closed). `AdversarialCritic` and `Arbiter` hold $\mathcal{S} = \emptyset$; `EvidenceCollector` and `IndependentVerifier` are restricted to read-only scopes.

### D4 — Typed, Content-Addressed, Epoch-Fenced Wire Envelopes (`AMP/1.0`)

Agents communicate exclusively with the kernel via `AgentEnvelope` (`schema_version = "1.0"`), enforcing `MAX_ENVELOPE_BYTES = 65,536`, `MAX_ENVELOPE_DEPTH = 8`, `FORBIDDEN_AUTHORITY_KEYS` rejection at all depths, canonical `SHA-256` hash verification, and `(collaboration_epoch, plan_version, lease_id, lease_expires_at_ms)` fencing via `LeaseTable`. Late envelopes from timed-out ("zombie") agents are rejected with `StaleEpochOrLeaseError`.

### D5 — Three-Tier Epistemic Evidence & Anti-Laundering Memory Gate

Shared Collaboration state is separated into:
- **Tier 0 (`EvidenceLedger`):** Immutable observations minted **exclusively** by the kernel (`_KernelEvidenceAuthority`) from authorized read-only capability runs, tagged with `independence_group` and `EvidenceTrustTier`.
- **Tier 1 (`StagingBlackboard`):** Ephemeral `(goal_id, epoch)`-scoped `ClaimRecord`s classified as `GROUNDED_LIVE`, `MEMORY_ONLY`, `PEER_ECHO`, or `UNGROUNDED`.
- **Tier 2 (`MemoryPromotionGate`):** Blocks `PEER_ECHO`, `UNGROUNDED`, prompt-injection-tainted, and `CMID`-flagged claims from ever entering durable `Belief` / `Episode` tables (`ADR-012/014`), foreclosing multi-agent hallucination laundering.

### D6 — Lineage-Based Correlated Misinformation Detection (`CMID`)

Consensus across $k \ge 2$ claims is evaluated by computing the provenance-lineage correlation matrix $\Sigma_{ij} \in [0, 1]$ (combining message-ancestry cascades, root Jaccard overlap over Tier-0 `independence_group`s and Tier-2 memory IDs, and ungrounded model-prior correlation) and the **Effective Independent Sample Size**:

$$N_{\text{eff}} = \frac{\left(\sum_i w_i\right)^2}{\sum_i \sum_j w_i w_j \Sigma_{ij}} \in [1.0, k]$$

Unanimous agreement with $N_{\text{eff}} < 1.5$ over non-authoritative/peer-echo/ungrounded roots — or any consensus contradicted by fresh `AUTHORITATIVE_LIVE` Tier-0 evidence — is flagged (`flagged = True`), stripped of artificial confidence inflation, and routed to `IndependentClaimVerifier.verify_disjoint()` excluding contaminated `independence_group`s.

### D7 — Clean-Room Adversarial Critique & Asymmetric Outage Recovery

`build_clean_room_critic_input()` strips proposer rationale, self-confidence, proposer identity, and peer vote counts before invoking `AdversarialCritic`. If the model-backed `AdversarialCritic` is unavailable (`503`/timeout):
- **Read-only plans** degrade gracefully (audited) to `DeterministicAdversarialCritic`.
- **Mutating/irreversible plans (`is_mutating(spec) == True`)** **fail closed** to `ESCALATE_HUMAN_APPROVAL` — never auto-passing an uncritiqued mutation.

### D8 — Deterministic 4-Stage Conflict Resolution (`ConflictResolver`)

Disagreements resolve deterministically without open-ended debate: (1) Non-overridable Hard Safety/Semantic Veto, (2) Epistemic Evidence Tier Dominance (`AUTHORITATIVE_LIVE > SECONDARY_DOC > Memory > Ungrounded`), (3) At most one bounded read-only disambiguation probe, and (4) $N_{\text{eff}}$-weighted utility with conservative side-effect tie-breaking (`read_only > mutating > irreversible`) and mandatory `HumanEscalationDossier` (`REQUIRE_APPROVAL`) when valid mutating proposals remain contested within margin $\Delta U < 0.12$.

---

## Invariants

Numbering continues from ADR-063 (which ends at Invariant 44).

| # | Statement | Source |
|---|---|---|
| 45 | **Zero Direct Agent State Authority:** No agent role holds write authority over `SQLiteStorage`, `SQLiteMemoryStore`, `SQLiteCognitiveStore`, `ApprovalStore`, `MutationLockStore`, or capability execution (`ROLE_CONTRACTS[r].can_write_production_state is False` for all $r$). | D1 |
| 46 | **Monotonic Delegation Attenuation:** Every delegated agent's allowed scopes satisfy $\mathcal{S}_{\text{child}} \subseteq \mathcal{S}_{\text{parent}} \cap \mathcal{S}_{\text{role\_max}}$; any widening attempt fails closed (`PrivilegeEscalationError`). | D3 |
| 47 | **Clean-Room Critic Isolation:** `AdversarialCritic` and `IndependentVerifier` inputs never include proposer chain-of-thought rationale, self-reported confidence, or peer vote counts. | D7 |
| 48 | **Unforgeable Tier-0 Evidence:** Tier-0 `EvidenceRecord` entries can be minted only with the kernel's private `_KernelEvidenceAuthority` from real capability observations, never from agent assertions. | D5 |
| 49 | **Anti-Hallucination-Laundering Promotion Gate:** Claims with `grounding_status in {PEER_ECHO, UNGROUNDED}` or `cmid_flagged == True` are never promoted to durable Tier-2 `Belief` or `Episode` records. | D5, D6 |
| 50 | **Effective Epistemic Independence Bound:** $k$ agents citing a single shared root or a sequential `parent_claim_ids` cascade yield $N_{\text{eff}} < 1.5$ and never receive multi-source confidence amplification. | D6 |
| 51 | **Disjoint Clean-Room Re-Verification:** Re-verification of a `CMID`-flagged claim excludes all contaminated `independence_group`s cited by the flagged consensus. | D6, D7 |
| 52 | **Non-Overridable Safety Veto:** A single valid Stage-1 `BLOCKING_SAFETY` or `BLOCKING_SEMANTIC` critique veto eliminates a candidate regardless of how many peer agents voted for it. | D8 |
| 53 | **No Agent Guesswork on Contested Mutations:** Competing valid proposals that differ on `is_mutating(spec)` actions within utility margin $\Delta U < 0.12$ escalate to `ESCALATE_HUMAN_APPROVAL`, never auto-selecting a mutation by coin-flip or slight confidence edge. | D8 |
| 54 | **Epoch & Lease Zombie Fencing:** Any `AgentEnvelope` arriving with `collaboration_epoch != active_epoch`, `lease.reclaimed == True`, or `now_ms > lease_expires_at_ms` is rejected (`StaleEpochOrLeaseError`). | D4 |
| 55 | **Asymmetric Critic Outage Safety:** Unavailability of `AdversarialCritic` on a plan containing any `is_mutating(spec)` step fails closed / escalates to human approval; only read-only plans may degrade to `DeterministicAdversarialCritic`. | D7 |
| 56 | **Sole Post-Execution Verification Authority Preserved:** Multi-agent verifiers and critics operate strictly pre-commit; `ArionEngine._verify()` (`ADR-060 D1`) remains the sole authority promoting an executed `PlanStep` to `StepStatus.SUCCEEDED`. | D1, D7 |

---

## Rejected Alternatives

- **R1 — Always-on $K$-agent voting ensemble.** Multiplies routine token cost by $K$ (`3.6x–5.1x`) while remaining 100% vulnerable to shared context misinformation (`B16`–`B19`) and safety blind spots (`B11`–`B15`).
- **R2 — Conversational multi-turn peer debate with shared scratchpad.** Induces sequential herding cascades (`B17`), sycophantic pass-through of confident errors (`B11`), and unbounded latency (`P50 = 950ms`).
- **R3 — Shared Blackboard with direct agent write access to `SQLiteCognitiveStore`.** Enables hallucination laundering where peer echoes harden into durable beliefs that steer future `MemoryGuidance` (`ADR-013`).
- **R4 — Failing open on `AdversarialCritic` timeouts for all plans.** Allows transient `503`/`429` outages (or resource-exhaustion attacks) to strip safety verification from high-risk state mutations (`B28`).
