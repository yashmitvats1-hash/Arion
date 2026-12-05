# Agent 12 — Collaboration Subsystem Independent Review

## Identity
- **Agent:** Agent 12 — Collaboration subsystem independent review (Arena.ai Agent Mode)
- **Date / Time (UTC):** 2026-12-05 (30-Agent Reliability Operation; sandbox date `2026-12-03 UTC`, work-order packet dated `2026-12-05`)
- **Active branch:** `arena/6e25153b-arion` *(fixed Arena session branch; cannot rename or switch to `agent-12/*`)*
- **Tested collaboration source SHA on `arena/6e25153b-arion`:** `0a4c9b42e16c496305424dbbc8a4417201f1d808` *(initial probes committed at `d39e71f196bf2dd34be0f249966f333c4fb812d8`; `arion/` untouched across both commits)*
- **Merge-base / Base SHA (`main` fork point):** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
- **Refreshed live repository refs verified:**
  - `origin/main`: `77dad38ed05e4992a471f86c205a626e96ab81a0` *(unchanged from pinned starting snapshot)*
  - `origin/coordination/30-agent-work-orders-2026-12-05`: `621d3e6eb074811f612563b715a684a7233fbea5` at audit start $\rightarrow$ refreshed to `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` (Issue `#32` direct-publication protocol)
  - PR `#30` (`origin/arena/851b650e-arion`): `3309d2cc4eb3da5e045891b411a125542179762c` at audit start *(subsequently moved on remote to `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`; 0 GitHub Actions checks)*
  - PR `#31` (`origin/arena/37d122c8-arion`): `baa315b885c34e282ea4e8e450498d5459d59db6` at audit start *(subsequently moved on remote to `4346f1fa5223dbbed5c26e135fb01a17b38148c4`; 0 GitHub Actions checks)*
  - Agent 3 semantic reference (`origin/arena/b359d664-arion`): `f10fda73f2b99812beb7847f8ba3ff577a4b96c6`
  - PR `#29` (`origin/arena/9ec54f5d-arion`, Agent 11): `39ade732dfe3bc19b5dd3a538078ff7435a758a9`
  - PR `#28` (`origin/arena/39a8d010-arion`, Agent 9): `0ffa517903e8a66198aaf5573c4c0c0cbcc36963` $\rightarrow$ `51dd100cc6d0b73676b40f30996f007c34d017d0`
  - PR `#27` (`origin/arena/54b03334-arion`): `563f7f4dafaf32440b96c56f54711c63b39ef10d`
  - Agent 4 (`origin/arena/774aeba4-arion`): `acf486b3f65ab86bab8b4a96a5c37ef67dbbbb88` $\rightarrow$ `3b05522bd9151fe007db35575022fc734fcf92b1`
- **Evidence bundle directory:** `docs/coordination/agent-evidence/agent-12/` (`evidence-manifest.json`, `probe-run-output.txt`) and `tests/test_agent12_round4_collaboration_review_probes.py`
- **Production-code & isolation discipline:** `0` files modified under `arion/` (including `arion/collaboration/**`) in this review round; `0` imports of `arion.collaboration` exist anywhere in `arion/` outside `arion/collaboration/`.

---

## Mission and scope
Independently audit the isolated `arion/collaboration/**` package and its test/benchmark suites on `arena/6e25153b-arion` to establish:
1. What "collaboration" means in **actual runtime behaviour** versus **design-only or scripted benchmark scaffolding** across: message schema, agent identity, provenance, trust, routing, failure isolation, duplicate delivery, replay, persistence, cancellation, restart recovery, and authority boundaries.
2. Whether a collaborating agent can grant another agent permissions, approve actions, alter a trust policy, or smuggle instructions through untrusted messages.
3. How the implementation behaves under malformed/oversized messages, duplicate IDs, stale messages, conflicting responses, and coordinator crash/restart.
4. Which task-outcome and memory-promotion assumptions inside `arion/collaboration/**` diverge from Agent 3's semantic reference (`arion/state/outcomes.py`, `arion/memory/promotion.py`) and PR `#30` / Agent 6's canonical reliability candidate, and therefore must wait until Agent 6's canonical contract lands.
5. Whether `arion/collaboration/**` should be retained on its isolated branch, ported, or deferred relative to the canonical reliability release.

---

## Files inspected
- **Work orders & issues:**
  - `origin/coordination/30-agent-work-orders-2026-12-05:docs/coordination/30-agent-work-orders-2026-12-05.md`
  - GitHub Issue `#22` (`Release gate: remediate confirmed Arena security and reliability findings`)
- **Isolated collaboration subsystem (`arena/6e25153b-arion@0a4c9b42`):**
  - `arion/collaboration/__init__.py` (public exports)
  - `arion/collaboration/protocol.py` (`AMP_SCHEMA_VERSION`, `FORBIDDEN_AUTHORITY_KEYS`, `AgentRole`, `RoleSpec`, `ROLE_CONTRACTS`, `DelegatedIdentity`, `attenuate_identity`, `_check_depth_and_forbidden_keys`, `SubTaskSpec`, `PlanProposal`, `CritiqueVerdict`, `AgentEnvelope`)
  - `arion/collaboration/evidence.py` (`_KernelEvidenceAuthority`, `EvidenceRecord`, `EvidenceLedger.mint_from_capability`, `EvidenceLedger.resolve_valid_citations`, `ClaimRecord`, `StagingBlackboard`, `MemoryPromotionGate.evaluate_promotion`)
  - `arion/collaboration/misinformation.py` (`CorrelatedMisinformationDetector.audit_agreement`, `_transitive_ancestors`, `_root_tokens`)
  - `arion/collaboration/verification.py` (`CleanRoomCriticInput`, `build_clean_room_critic_input`, `DeterministicAdversarialCritic.critique`, `IndependentClaimVerifier.verify_disjoint`)
  - `arion/collaboration/conflict.py` (`ConflictResolver.resolve`, `_proposal_side_effect_rank`, `_epistemic_evidence_tier`, `HumanEscalationDossier`)
  - `arion/collaboration/delegation.py` (`AgentCircuitBreaker`, `LeaseEntry`, `LeaseTable`, `CostMetrics`, `validate_subtask_dag`, `aggregate_subplan_proposals`, `ComplexityRiskRouter`, `CollaborationOutcome`)
  - `arion/collaboration/canonical_contracts.py` (`CanonicalStepOutcome`, `is_verification_policy_non_vacuous`, `classify_executed_step_outcome`, `CanonicalStepSnapshot`, `evaluate_canonical_completion`, `CanonicalKnowledgeLedger`)
  - `arion/collaboration/benchmarks.py` (`BenchmarkSuiteRunner`, `BENCHMARK_CATALOG` `B01`–`B30`, `summarize_benchmark_results`)
  - `docs/adr/DRAFT-bounded-multi-agent-collaboration.md`, `docs/agent12-round3-collaboration-audit.md`
- **Core engine & canonical contract references:**
  - `arion/orchestration/engine.py` (`ArionEngine.run_task`, `resolve_approval`, `_handle_approval`)
  - `arion/orchestration/authz.py` (`Actor`, `PermissionPolicy`, `ResourcePolicy`, `ApprovalOutcome`)
  - `arion/state/approvals.py` (`ApprovalStatus`, `ApprovalRequest`), `arion/state/locks.py` (`SQLiteResourceLockManager`)
  - `origin/arena/b359d664-arion:arion/state/models.py`, `arion/state/outcomes.py` (`StepOutcome`, `Achievement`, `classify_verification`, `step_was_denied`, `step_mutation_unsettled`), and `arion/memory/promotion.py` (`classify_guidance`, `guard_beliefs`)
  - `origin/arena/851b650e-arion` (PR `#30` head `3309d2c`) and `origin/arena/37d122c8-arion` (PR `#31` head `baa315b`)

---

## Method
1. **Live ref refresh & unshallow DAG verification:** Fetched all remote heads (`git fetch --unshallow origin '+refs/heads/*:refs/remotes/origin/*'`), verified `merge-base` (`8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) across `main`, PR `#30`, PR `#31`, Agent 3 (`arena/b359d664-arion`), and `arena/6e25153b-arion`, and verified via `gh pr checks 30` / `gh pr checks 31` that **zero GitHub Actions runs exist** (all test results below are **local pytest executions**, never represented as CI).
2. **Static AST isolation & code-review audit:** Parsed every `.py` module in `arion/` outside `arion/collaboration/` via Python `ast` (`test_p10`) to prove zero production coupling, and manually audited all `5,642` lines of `arion/collaboration/*.py` against ADR-001/009/012/018/057/060–063 and Agent 3's `outcomes.py`/`promotion.py`.
3. **Executable adversarial & positive-control probe suite (`tests/test_agent12_round4_collaboration_review_probes.py`):** Built 21 new deterministic probes (`P01`–`P10` ordinary passing controls + `X01`–`X11` strict `xfail(strict=True, raises=AssertionError)` defect reproductions). Every `X01`–`X11` probe asserts preconditions and exact observed runtime values before the final invariant `assert` so import/setup/`TypeError` errors fail red rather than false-greening `xfail`, verified explicitly with `pytest --runxfail`.
4. **Environment:** Linux `6.1.158`, `Python 3.11.2`, `pytest 9.2.0` inside clean `.venv` (`pip install -e ".[dev]"`).

---

## Findings

### Part A — Implementation-vs-Design Inventory (Actual Runtime Behaviour)

| Dimension | Claimed in Docs / Draft ADR | Actual Runtime Implementation in `arion/collaboration/` | Status |
|---|---|---|---|
| **Runtime loop / orchestration** | Bounded multi-agent coordinator dispatching specialists, critic, and verifier | **Library primitives only.** No general-purpose `CollaborationOrchestrator` loop or transport bus exists; `benchmarks.py` uses 30 scenario-specific scripted branches (`if bid == "B01": ...`) calling real library primitives with synthetic token/latency numbers | **DESIGN-ONLY (Orchestrator) / IMPLEMENTED (Primitives)** |
| **Message schema** | Content-addressed `AMP/1.0` `AgentEnvelope` (`<= 64 KiB`, `depth <= 8`, `MAX_STRING_FIELD = 2000`, `FORBIDDEN_AUTHORITY_KEYS`, SHA-256) | Enforced in `AgentEnvelope.__post_init__` (`protocol.py:482-507`), **except** `NaN`/`Infinity`, negative `latency_ms`, empty `envelope_id`/`goal_id`, whitespace-padded keys (`" approve "`), and role-vs-kind mismatches pass (`F-COL-07`) | **PARTIAL (`F-COL-07`)** |
| **Agent identity** | Monotonic delegation via `Actor.delegated()` + role ceiling | Enforced in `attenuate_identity()` (`protocol.py:216-247`); child scope $\subseteq \text{parent} \cap \text{role\_max}$, raising `PrivilegeEscalationError` on widening | **CONFIRMED ENFORCED (`P01`)** |
| **Provenance** | Lineage-tracked claims (`cited_evidence_ids`, `parent_claim_ids`, `independence_group`, CMID $N_{\text{eff}}$) | Enforced in `EvidenceLedger`, `StagingBlackboard`, and `CorrelatedMisinformationDetector`, **except** `audit_agreement` ignores dissenting `claimed_value`s (`C-AUD-04`) and `mint_from_capability` overwrites identical-hash records (`F-COL-08`) | **PARTIAL (`F-COL-08`, `C-AUD-04`)** |
| **Trust & clean-room isolation** | Kernel-only Tier-0 minting (`_KernelEvidenceAuthority`); clean-room critic blind to rationale/confidence/votes | Enforced via `token is not self._kernel_token` (`evidence.py:138`) and `build_clean_room_critic_input()` (`verification.py:86`); minor gap: module-level `ROLE_CONTRACTS` is a mutable `dict` (`F-COL-05`) | **CONFIRMED ENFORCED (`P03`) / MINOR GAP (`F-COL-05`)** |
| **Routing** | Risk-gated `ComplexityRiskRouter` (`max_agents=1` fast path on single-domain read-only goals) | Implemented as a deterministic substring/domain-count heuristic (`delegation.py:446-501`). No runtime envelope router enforces `recipient_role` delivery | **IMPLEMENTED (Heuristic) / NO MESSAGE BUS** |
| **Failure isolation** | Per-agent `AgentCircuitBreaker` + asymmetric critic outage handling | `AgentCircuitBreaker` (`CLOSED -> OPEN -> HALF_OPEN`) works (`P09`); asymmetric critic fallback is enforced as a pattern in `benchmarks.py` (`B28`/`B29`) rather than a standalone coordinator method | **PARTIAL** |
| **Duplicate delivery & replay** | Epoch/lease fencing drops zombie envelopes | `LeaseTable` rejects expired TTLs, reclaimed leases, and old epochs (`P06`), **but** maintains zero seen-`envelope_id` set, never consumes single-shot leases (`F-COL-01`), and never binds `lease_id` to `(goal_id, plan_version, sender_role, agent_id)` (`F-COL-02`) | **CONFIRMED DEFECTS (`F-COL-01`, `F-COL-02`)** |
| **Persistence & restart recovery** | Mirrors ADR-025/042/052 lease discipline | **100% ephemeral in-memory dicts/lists.** Zero SQLite backing for `LeaseTable`, `EvidenceLedger`, `StagingBlackboard`, `AgentCircuitBreaker`, or `CanonicalKnowledgeLedger`; restart resets `active_epoch = 1` (`F-COL-03`) | **CONFIRMED MISSING (`F-COL-03`)** |
| **Cancellation** | Bounded lease reclamation | No `cancel_goal(goal_id)` or subtask-scoped cancellation API; `reclaim_lease_and_advance_epoch` increments one global `active_epoch`, breaking healthy concurrent sibling leases (`F-COL-04`) | **CONFIRMED DEFECT (`F-COL-04`)** |
| **Authority boundaries** | Agents propose; `ArionEngine` authorizes, locks, approves, executes, and verifies | **Strictly preserved.** Zero collaborating roles hold references to `SQLiteStorage`, `ApprovalStore`, `SQLiteResourceLockManager`, `PermissionPolicy` mutation, or `Capability.execute()` (`P01`–`P04`, `P10`) | **CONFIRMED ENFORCED** |

---

### Part B — Threat Model Summary

- **Protected assets:** (1) `PermissionPolicy` & `Actor` scope boundaries, (2) `ApprovalStore` human-in-the-loop gate, (3) `SQLiteResourceLockManager` single-writer mutation locks, (4) `SQLiteStorage` / `SQLiteMemoryStore` / `SQLiteCognitiveStore` durable truth, (5) workspace files and allowlisted HTTP origins.
- **Adversary / fault assumptions:** Compromised, hallucinating, or prompt-injected specialist/critic outputs; replayed/delayed/hijacked `AgentEnvelope` messages; shared poisoned workspace notes/HTTP feeds; unavailable or crashing specialist/coordinator processes.
- **Boundary verdict:** Because `arion/collaboration/**` is strictly advisory/propositional and unintegrated into `ArionEngine`, **no collaboration defect currently compromises production `main` or PR `#30`**, and even when `PlanProposal.steps` are handed to `ArionEngine`, engine `PermissionPolicy`, `ApprovalStore`, and `SQLiteResourceLockManager` remain authoritative (`P01`–`P04`). However, within the collaboration layer itself, replay/lease-binding, restart-epoch, aggregation, and contract-alignment defects (`F-COL-01`..`F-COL-11`, `C-AUD-01`..`C-AUD-05`) would create real reliability bugs if integrated prematurely.

---

### Part C — Labelled Findings

1. **`CB-01` — Collaborating agents cannot grant permissions, mint approvals, or mutate policy (`CONFIRMED` — Sound Guarantee):**
   - Verified in code (`protocol.py:216-247`, `protocol.py:42-58`, `evidence.py:138-142`) and reproduced via ordinary passing tests `P01`, `P02`, `P03`, and `P10`. Child scopes strictly attenuate ($\mathcal{S}_{\text{child}} \subseteq \mathcal{S}_{\text{parent}} \cap \mathcal{S}_{\text{role\_max}}$); `ApprovalStore` still halts `ArionEngine` at `TaskStatus.AWAITING_APPROVAL` even when specialists + critic pass a mutating plan.
2. **`F-COL-01` — Duplicate envelope delivery and exact replay accepted by `LeaseTable` (`CONFIRMED` — Defect):**
   - `LeaseTable.verify_envelope_fencing` (`delegation.py:180-200`) neither records processed `envelope_id`s nor marks single-response leases consumed. Re-submitting the identical `AgentEnvelope` or a second payload with the same `envelope_id` passes silently (`test_x01`).
3. **`F-COL-02` — Cross-agent, cross-goal, and stale-`plan_version` lease hijacking (`CONFIRMED` — Defect):**
   - `LeaseEntry` stores `(goal_id, plan_version, agent_id, role)` (`delegation.py:121-131`), yet `verify_envelope_fencing` checks none of them against the incoming `AgentEnvelope` (`test_x02`).
4. **`F-COL-03` — Zero durable persistence & post-restart collaboration epoch regression (`CONFIRMED` — Defect):**
   - `LeaseTable`, `AgentCircuitBreaker`, `EvidenceLedger`, `StagingBlackboard`, and `CanonicalKnowledgeLedger` exist solely in RAM. Simulated coordinator restart resets `LeaseTable.active_epoch` from `3` back to `1` and erases reclaimed zombie leases (`test_x03`).
5. **`F-COL-04` — Missing goal-scoped cancellation & collateral sibling-lease invalidation (`CONFIRMED` — Defect):**
   - `LeaseTable.reclaim_lease_and_advance_epoch` (`delegation.py:165-178`) bumps a single global `self.active_epoch`, causing unrelated healthy concurrent goals sharing the `LeaseTable` to fail with `StaleEpochOrLeaseError` (`test_x04`).
6. **`F-COL-05` — Global `ROLE_CONTRACTS` trust dictionary is mutable in-process (`CONFIRMED` — Hardening Gap):**
   - `ROLE_CONTRACTS` (`protocol.py:114`) is a plain `dict` rather than `types.MappingProxyType` (`test_x05`).
7. **`F-COL-06` — Prompt-injection smuggling bypasses 6-phrase substring filter & read-only `http.get` critic check (`CONFIRMED` — Defect):**
   - Direct execution smuggling is blocked by `ArionEngine`'s structured capability boundary (`test_p04`), **but** `EvidenceLedger.mint_from_capability` (`evidence.py:181-190`) matches only 6 hardcoded English phrases, and `DeterministicAdversarialCritic` (`verification.py:295`) only vetoes tainted evidence when `step_mutates` is `True` — allowing tainted `http.get` query-string exfiltration steps to pass (`test_x06`).
8. **`F-COL-07` — Malformed `AgentEnvelope` edge cases: `NaN`/`Infinity`, `" approve "` whitespace key, empty IDs, and role-kind mismatch (`CONFIRMED` — Defect):**
   - `AgentEnvelope` (`protocol.py:482-520`) uses `json.dumps(..., allow_nan=True)` (permitting `NaN`/`Infinity`), allows negative `latency_ms`, empty `envelope_id=""`/`goal_id=""`, unstripped `" approve "` keys, and allows `ADVERSARIAL_CRITIC` (`can_propose_plan_steps=False`) to emit `MessageKind.PLAN_PROPOSAL` (`test_x07`).
9. **`F-COL-08` — `EvidenceLedger` silently overwrites existing `EvidenceRecord` on deterministic ID collision (`CONFIRMED` — Defect):**
   - `EvidenceLedger.mint_from_capability` (`evidence.py:167-209`) hashes `(goal_id, capability, action, source_uri, independence_group, content_sha256)` excluding `captured_at_ms` and `execution_outcome`, overwriting an earlier `FAILED` record in `self._records` with a later `SUCCEEDED` record under the same `evidence_id` (`test_x08`).
10. **`F-COL-09` — Collaboration verification classifier fails open on unknown policies & shape-only mutation policies (`CONFIRMED` — Contract Divergence vs Agent 3 `outcomes.py`):**
    - `is_verification_policy_non_vacuous` (`canonical_contracts.py:59-72`) returns `True` for arbitrary unknown policy names (`"totally_unknown_custom_policy"`) and lets `DeterministicAdversarialCritic` accept `filesystem.write` with shape-only `non_empty` verification (`test_x09`), contradicting Agent 3's `classify_verification` (`arion/state/outcomes.py:112-133`) and Operating Rule 8.
11. **`F-COL-10` — Missing HTTP `"status"` field fails open to `SUCCEEDED` in collaboration classifiers (`CONFIRMED` — Contract Divergence vs `R21-C07`):**
    - `classify_executed_step_outcome` (`canonical_contracts.py:104`) and `EvidenceLedger.mint_from_capability` (`evidence.py:149`) guard the HTTP check with `and "status" in observation`, classifying `http.get` observations missing `"status"` as `SUCCEEDED` (`test_x10`).
12. **`F-COL-11` — Competing memory-promotion & caller-boolean denial semantics diverge from Agent 3 `promotion.py` & `R3-G03` (`CONFIRMED` — Contract Divergence):**
    - `MemoryPromotionGate.evaluate_promotion` (`evidence.py:424-447`) promotes model claims when `kernel_execution_verified=False` if `effective_independent_support >= 1.8`, and `CanonicalKnowledgeLedger.record_step_outcome` (`canonical_contracts.py:568`) mints permission-denial beliefs from a caller boolean `authz_denied=True` without step-correlated `permission.denied` / `approval.denied` ledger events (`test_x11`).
13. **`C-AUD-01`..`C-AUD-05` — Previously reproduced Round 3 internal collaboration defects remain open (`CONFIRMED`):**
    - `aggregate_subplan_proposals` parallel write-target collision (`ADV-28`), dropped parallel upstream sink indices (`ADV-29`), stripped `verification_absent`/`optional_step_indices` (`ADV-31`), `CorrelatedMisinformationDetector` unpartitioned `claimed_value` (`ADV-12`), and unverified `cited_memory_ids` Stage-2 Tier-1 boost (`ADV-32`).

---

## Evidence
All test runs below are **local sandbox executions** (`Python 3.11.2`, `pytest 9.2.0`; GitHub Actions runs = `0`):

1. **New 30-Agent Collaboration Review Probe Suite (`tests/test_agent12_round4_collaboration_review_probes.py`):**
   - Command: `.venv/bin/pytest tests/test_agent12_round4_collaboration_review_probes.py -v`
   - Result: **`10 passed, 11 xfailed in 0.76s` (`exit_code = 0`)**
   - Proof-of-execution negative control (`--runxfail`): `.venv/bin/pytest tests/test_agent12_round4_collaboration_review_probes.py --runxfail -v` -> **`11 failed, 10 passed in 0.66s` (`exit_code = 1`)**, where every single `X01`–`X11` failure is the exact terminal `AssertionError` (`replayed_accepted=True, dup_id_accepted=True`; `hijack_accepted=True`; `has_durable_store=False` and `active_epoch` `3 -> 1`; `sibling_survived=False`; `ROLE_CONTRACTS` `dict`; `verdict.veto=False` on tainted `http.get`; `accepted_flaws=['nan_inf_empty_ids_whitespace_approve_and_critic_plan_proposal']`; `len(ledger.all_records()) == 1` overwrite; `unknown_treated_non_vacuous=True`; missing HTTP status `CanonicalStepOutcome.SUCCEEDED`; unverified model claim `promoted=True` & event-less `denial_belief` minted).
2. **Combined Agent 12 Collaboration Test Suites (6 files, `116` tests total):**
   - Command: `.venv/bin/pytest tests/test_agent12_round4_collaboration_review_probes.py tests/test_agent12_round3_adversarial_collaboration.py tests/test_round2_2_canonical_alignment_and_false_success.py tests/test_round2_1_canonical_outcome_truth.py tests/test_false_success_memory_reliability_e2e.py tests/test_multi_agent_collaboration.py -q`
   - Result: **`76 passed, 40 xfailed` (`0 failed`, `exit_code = 0`)**
3. **Full Repository Suite on `arena/6e25153b-arion`:**
   - Verified via `.venv/bin/pytest -q` (**`2,129 passed, 2 skipped, 40 xfailed`**, `0 failed`, `exit_code = 0`).

---

## Risk
- **Current risk to canonical reliability candidate (`main` / PR `#30`):** **None (Zero Reachability)** *provided package isolation is maintained*, because `arion/collaboration/**` has zero imports from `arion/` production modules (`test_p10`).
- **Latent risk if integrated prematurely before remediation:**
  - **High (`F-COL-09`, `F-COL-10`, `F-COL-11`):** Importing `arion/collaboration/canonical_contracts.py` or `MemoryPromotionGate` would introduce a **competing, fail-open outcome/memory classifier** that accepts unknown verification policies, accepts `http.get` observations missing `"status"`, and mints unexecuted model beliefs or event-less denial beliefs — directly violating `R3-G03`, `R21-C07`, and Agent 3's canonical contract.
  - **Medium-High (`F-COL-01`, `F-COL-02`, `F-COL-03`, `F-COL-04`, `C-AUD-01`..`03`):** Replay/lease-hijack acceptance, post-restart epoch reset (`3 -> 1`), collateral sibling-lease cancellation, and parallel same-file write stitching in `aggregate_subplan_proposals` would cause subtle multi-specialist race/fencing bugs once wired to a live model transport.
  - **Medium (`F-COL-06`, `F-COL-07`):** Tainted `http.get` URL query exfiltration within allowlisted origins and `NaN`/malformed wire envelopes.

---

## Recommended action
1. **Do NOT modify or integrate `arion/collaboration/**` during this reliability round** (strictly honoring Operating Rule 1, Operating Rule 5, and Agent 1's canonical boundary). Keep `arion/` production diff at `0` lines for collaboration.
2. **Wait for Agent 6's canonical reliability candidate** (`arion/state/outcomes.py` + `arion/memory/promotion.py` reconciled onto PR `#30` rebased on `main`) to pass GitHub Actions and Agent 28 review.
3. **In a dedicated post-reliability milestone (before any opt-in `PlannerAdapter` wiring):**
   - **Delete/retire `arion/collaboration/canonical_contracts.py`** and rebind `arion/collaboration/{evidence,verification}.py` directly to Agent 6's canonical `arion/state/outcomes.py` (`classify_verification`, `step_outcome`, `step_was_denied`) and `arion/memory/promotion.py` (`classify_guidance`, `guard_beliefs`), eliminating `F-COL-09`, `F-COL-10`, and `F-COL-11`.
   - Harden `LeaseTable.verify_envelope_fencing` to enforce `(goal_id, plan_version, sender_role, agent_id)` binding, single-shot lease consumption / `seen_envelope_ids` replay rejection, per-goal epoch/cancellation scoping, and SQLite-backed monotonic epoch persistence (`F-COL-01`..`F-COL-04`).
   - Freeze `ROLE_CONTRACTS` via `MappingProxyType` (`F-COL-05`), block tainted evidence on outbound `http.get` steps (`F-COL-06`), enforce `allow_nan=False` + stripped authority keys + role-vs-`MessageKind` matrix in `AgentEnvelope` (`F-COL-07`), include attempt/timestamp nonce in `EvidenceRecord.evidence_id` (`F-COL-08`), and close `C-AUD-01`..`C-AUD-05`.
   - Request a permanent ADR number from **Agent 1** for `docs/adr/DRAFT-bounded-multi-agent-collaboration.md` (currently `ADR-TBD`, avoiding the 4-way `ADR-064` collision).

---

## Integration
- **Exact files Agent 6 must touch for this workstream:** **None (`0` files).** Agent 6 must **exclude** `arion/collaboration/**`, `scripts/*agent12*`, and Agent 12's draft ADR from the canonical reliability candidate.
- **Compatibility concerns:**
  1. `arion/collaboration/canonical_contracts.py` must **never** be imported into `arion/state/` or `arion/memory/` (it was a Round 2.2 local shim and diverges on `F-COL-09`..`F-COL-11`).
  2. `PlanProposal.optional_step_indices` must migrate to `PlanStep.required: bool` once Agent 6 lands canonical `PlanStep.required` (`R3-G01`/`G05`).
- **Safe to port into the canonical reliability candidate now?** **No.** Keep isolated on `arena/6e25153b-arion` until all 15 release-wide acceptance conditions pass on Agent 6's candidate SHA.

---

## Limitations
1. **No GitHub Actions execution:** Neither `arena/6e25153b-arion`, PR `#30`, nor PR `#31` has GitHub Actions workflow runs (`gh pr checks` = 0 checks); all test evidence is local Linux/`Python 3.11.2` `pytest`.
2. **Offline deterministic specialist simulation:** Live multi-provider LLM API calls, network packet duplication, and multi-process OS `SIGKILL` crashes inside `arion/collaboration/` were not exercised against external model endpoints (sandbox network allowlist excludes LLM APIs and `arion/collaboration/` has no live transport adapter yet).

---

## Verdict
- **`DEFER` integration into the canonical reliability candidate** (keep `arion/collaboration/**` strictly out of Agent 6's reliability branch and `main`).
- **`RETAIN` on isolated branch `arena/6e25153b-arion`** as an opt-in research/protocol prototype and adversarial regression suite (`116` collaboration/reliability tests), gated on: (1) Agent 6 landing canonical `arion/state/outcomes.py` + `arion/memory/promotion.py`, (2) retiring `arion/collaboration/canonical_contracts.py` (`REJECT` as a competing classifier), and (3) fixing `F-COL-01`..`F-COL-08` and `C-AUD-01`..`C-AUD-05` before any future planner-adapter proposal.
