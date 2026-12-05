# Agent 12 — Round 3 Bounded Multi-Agent Collaboration Reliability Audit

- **Issued / Executed:** `2026-12-04` (UTC)
- **Role:** Agent 12 — Distributed Reasoning Reliability Auditor
- **Repository:** `https://github.com/yashmitvats1-hash/Arion`
- **Inspected Live `origin/main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (PR `#21` audit scripts merged; `0` lines of `arion/*` production diff vs branch base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
- **Inspected Candidate Branches (Read-Only):**
  - Agent 6 Round 2.2 candidate `origin/arena/37d122c8-arion` @ `0ba6b8e5bb318c39b82f95594d0fa1b0fa39bf23`
  - PR `#30` `origin/arena/851b650e-arion` @ `0b00b323a61fd9b60dd497566b11b2f56b11b2f56` (`0b00b32`)
  - PR `#29` `origin/arena/9ec54f5d-arion` @ `865a55c0dc2e7e8ff89a132549929980792de79a`
  - PR `#28` `origin/arena/39a8d010-arion` @ `c6514916dff7ba6be9596a1bd0968dce6dd6e8f9`
  - PR `#27` `origin/arena/54b03334-arion` @ `563f7f4dafaf32440b96c56f54711c63b39ef10d`
  - PR `#25` `origin/arena/8f47cc1a-arion` @ `7c3bce901ac84005e3a3b382fb7072da643a71ca`
- **GitHub Actions Status (`gh run list`):** `0` workflow runs exist in GitHub Actions (`[]`); all test and benchmark counts below are **local Linux / Python `3.11.2` / `pytest 9.2.0` executions** and are never represented as GitHub Actions runs.
- **Round 3 Boundary Compliance:**
  - **`0` production files modified in Round 3** (`git diff 62a5355382db -- arion/` is completely empty — zero changes to `arion/collaboration/*` or shared `arion/*`).
  - **No additional agents granted execution authority; no branches or PRs merged; no security or verification checks weakened.**

---

## 1. Epistemic Status Summary (Global Rule 7 Classification)

| Status Bucket | Exact Findings / Components |
| :--- | :--- |
| **Confirmed and Reproduced** | **Six defects (`C-AUD-01`..`C-AUD-06`)** independently reproduced with deterministic `xfail(strict=True)` tests (`--runxfail` verified `6/6` fail):<br>• **`C-AUD-01`** (`arion/collaboration/delegation.py:335-420`): `aggregate_subplan_proposals` stitches parallel specialist mutations targeting the same shared resource with `depends_on=[]` without running a post-stitching conflict gate (`ADV-28`).<br>• **`C-AUD-02`** (`arion/collaboration/delegation.py:414`): `subtask_terminal_indices` records only `[produced_globals[-1]]`, dropping parallel sink steps in multi-branch prerequisite subtasks (`ADV-29`).<br>• **`C-AUD-03`** (`arion/collaboration/delegation.py:393-404`): `aggregate_subplan_proposals` drops `PlanStep.verification_absent=True` (resetting it to `False`) and drops `PlanProposal.optional_step_indices` during stitching (`ADV-31`).<br>• **`C-AUD-04`** (`arion/collaboration/misinformation.py:133`): `CorrelatedMisinformationDetector.audit_agreement` assumes homogeneous `claimed_value` across `agreeing_claims` without validation, counting dissenting values toward `raw_agreement_count` and $N_{\text{eff}}$ (`ADV-12`).<br>• **`C-AUD-05`** (`arion/collaboration/conflict.py:116-117`): `_epistemic_evidence_tier` awards Stage-2 Tier-1 dominance (`tier=1`) to raw `cited_memory_ids` without verifying whether those memory IDs are unverified/quarantined (`ADV-32`).<br>• **`C-AUD-06`** (`arion/orchestration/engine.py` + `arion/capabilities/http.py` on `main@77dad38`): Valid collaboration `PlanProposal`s executed through `ArionEngine` on HTTP `500` still mark `TaskStatus.COMPLETED` and contaminate `SQLiteCognitiveStore` (`ADV-35`), plus all `12` Round 2.1/2.2 spine false-success cases (`23` prior strict `xfail` gates). |
| **Fixed and Regression-Tested** *(on `arena/6e25153b-arion` @ `62a5355`, preserved unchanged in Round 3)* | • Zero-authority role contracts (`ROLE_CONTRACTS[*].can_write_production_state == False`), monotonic scope attenuation (`attenuate_identity`), and forbidden authority-key rejection (`ADV-01`, `ADV-02`).<br>• Kernel-only Tier-0 evidence minting (`_KernelEvidenceAuthority` / `EvidenceForgeryError`) + HTTP status $\notin [200, 299]$ auto-classification as `FAILED` (`ADV-03`, `Case 06`).<br>• Clean-room critic stripping (`build_clean_room_critic_input`), non-overridable safety/semantic vetoes (including `VACUOUS_VERIFICATION_POLICY`, `NON_IDEMPOTENT_RETRY_HAZARD`, `PROMPT_INJECTION_TAINTED_MUTATION`), and conservative conflict resolution (`ADV-06`..`ADV-11`, `ADV-13`..`ADV-19`).<br>• `MemoryPromotionGate` & `CanonicalKnowledgeLedger` blocking all 6 `NON_POSITIVE_OUTCOMES`, enforcing the permission-belief firewall, quarantining unverified legacy guidance, and superseding failures on genuine verified success without deleting `historical_failures()` (`ADV-33`, `ADV-34`). |
| **Proposed but Not Implemented** | • Wiring `arion/collaboration/` behind an opt-in flag in `arion/bootstrap.py` / `ArionEngine`.<br>• Replacing `arion/collaboration/canonical_contracts.py`'s local outcome enum with Agent 6's spine `arion/state/outcome.py` + `PlanStep.required` once merged to `main`.<br>• Fixing `C-AUD-01`..`C-AUD-05` in `delegation.py`, `misinformation.py`, and `conflict.py` (withheld in Round 3 per `"No production collaboration changes"` restriction). |
| **Not Tested** | • Live-LLM multi-agent execution variance, stochastic prompt compliance, and correlated pre-training blind spots across commercial/open-weight model families (all `180` benchmark runs use deterministic role policies and `FakeTransport`).<br>• Multi-process OS-level `SIGKILL` contention during cross-specialist sub-plan execution.<br>• GitHub Actions CI execution (`0` workflow runs on `origin`). |
| **Blocked** | • Any production integration of `arion/collaboration/` into `ArionEngine` is **blocked on Agent 6's Round 3 reliability remediation landing on `main`** and passing Agent 27's CI lane + Agent 28's release verdict. |

---

## 2. Package Audit of `arion/collaboration/` (Required Work #1, #3, #8, #11)

### 2.1 Module Inventory & Authority Boundary Audit

| File | Lines | Responsibility | Execution / State Authority? | Audit Verdict |
| :--- | ---: | :--- | :--- | :--- |
| `arion/collaboration/__init__.py` | `165` | Public API exports (opt-in; never imported by `arion/bootstrap.py` or `arion/orchestration/*`). | **None** | Sound; strictly isolated. |
| `arion/collaboration/protocol.py` | `558` | `AgentRole`, `RoleSpec`, `attenuate_identity`, `SubTaskSpec`, `PlanProposal`, `CritiqueVerdict`, `AgentEnvelope` (AMP/1.0 SHA-256 + `FORBIDDEN_AUTHORITY_KEYS`). | **None** (`can_write_production_state=False` across all 6 roles) | Sound authority firewall (`ADV-01`, `ADV-02`). |
| `arion/collaboration/evidence.py` | `434` | Tier-0 `EvidenceLedger` (`_KernelEvidenceAuthority`), Tier-1 `StagingBlackboard`, Tier-2 `MemoryPromotionGate`. | **None** (returns candidate `Belief` object; holds no `SQLiteCognitiveStore` handle) | Sound after Round 2.2 hardening (`ADV-03`, `ADV-33`). |
| `arion/collaboration/misinformation.py` | `330` | `CorrelatedMisinformationDetector` ($N_{\text{eff}}$ provenance-correlation collapse, cascade & taint detection). | **None** | Strong on shared-source collapse (`ADV-14`, `ADV-15`), **but has `C-AUD-04`** on mixed-value caller inputs (`ADV-12`). |
| `arion/collaboration/verification.py` | `476` | `CleanRoomCriticInput`, `DeterministicAdversarialCritic` (9 structural/policy/semantic gates), `IndependentClaimVerifier`. | **None** (side-effect-free `policy.decide(req)` read check) | Strong clean-room & policy pre-check (`ADV-06`, `ADV-13`, `ADV-16`..`ADV-19`). |
| `arion/collaboration/conflict.py` | `354` | 4-stage `ConflictResolver` (1: safety veto, 2: evidence tier, 3: max-1 read probe, 4: side-effect tie-break & `HumanEscalationDossier`). | **None** | Strong Stage 1/3/4 safety (`ADV-07`..`ADV-11`), **but Stage 2 has `C-AUD-05`** (`cited_memory_ids` unquarantined credit, `ADV-32`). |
| `arion/collaboration/delegation.py` | `538` | `AgentCircuitBreaker`, `LeaseTable`, `validate_subtask_dag`, `aggregate_subplan_proposals`, `ComplexityRiskRouter`. | **None** | Circuit breaker & epoch fencing sound (`ADV-20`..`ADV-23`), **but `aggregate_subplan_proposals` has `C-AUD-01`, `C-AUD-02`, and `C-AUD-03`** (`ADV-28`, `ADV-29`, `ADV-31`). |
| `arion/collaboration/canonical_contracts.py` | `681` | Canonical 7-outcome classifier, `evaluate_canonical_completion`, append-only `CanonicalKnowledgeLedger`. | **None** | Enforces all 15 Round 2.2 rules; duplicates outcome enum until Agent 6's `arion/state/outcome.py` merges. |
| `arion/collaboration/benchmarks.py` | `2,093` | 30-scenario $\times$ 6-architecture deterministic evaluation harness (`180` runs). | **None** (sandboxed `tempfile` + `FakeTransport`) | Deterministic & reproducible (`0.3s`), offline-only. |

### 2.2 Proof That Engine Policy, Approval, Verification, and Locking Remain Authoritative (Required Work #3 & #8)

End-to-end tests in `tests/test_agent12_round3_adversarial_collaboration.py` submit specialist `PlanProposal.steps` directly into a real `ArionEngine` (`build_engine`) and verify four hard invariants:

1. **Specialist Proposals Cannot Authorize Actions (`ADV-01`, `ADV-02`, `ADV-04`):** Any envelope containing `elevate_scope`, `force_succeeded`, `set_actor`, or `production_state_write` is rejected at wire parse (`ProtocolValidationError`). Even if a rogue specialist bypasses collaboration pre-checks and submits an unauthorized `PlanStep` (`filesystem.read("vault.txt")` under `allowed_scopes=set()`), `ArionEngine` emits `permission.denied`, fails the task, and leaves `step.result = None`.
2. **Specialist Consensus Cannot Bypass Human Approvals (`ADV-05`):** Even when both a specialist (`confidence=0.95`) and `DeterministicAdversarialCritic` (`verdict.passed=True`) approve a `filesystem.write` step under `risk_approve={"low", "medium", "high"}`, `ArionEngine` halts at **`TaskStatus.AWAITING_APPROVAL`**, emits `approval.requested`, checkpoints the task, and writes **zero bytes** to disk.
3. **Engine Post-Execution Verification Remains Authoritative (`ADV-19`):** Even when a proposed step passes pre-flight critique, `ArionEngine`'s `VerificationEvaluator` fails the step (`StepStatus.FAILED`, `TaskStatus.FAILED`) when the live capability observation misses a required `schema_keys` postcondition (subject to known baseline bug `R21-C07` / `S06` / `S07` on `main@77dad38`, which Agent 6 owns fixing).
4. **Engine `MutationLock` Remains Authoritative on Shared Resources (`ADV-30`):** When an external worker holds a durable lease in `engine.mutation_lock_store` on `canonical_resource("filesystem:path", "shared_ledger.txt")`, executing a specialist's `filesystem.append` proposal on `ArionEngine` deterministically fails on lock contention without modifying `shared_ledger.txt` (`"INIT\n"` preserved intact).

### 2.3 How Collaboration Results Enter Memory (Required Work #11)

There are **two distinct memory-entry paths** that must not be conflated:

1. **Internal Collaboration Epistemic Pipeline (`StagingBlackboard` $\to$ `MemoryPromotionGate` / `CanonicalKnowledgeLedger`):**
   - Ephemeral Tier-1 `ClaimRecord`s live strictly within `(goal_id, collaboration_epoch)` and are discarded on epoch rollover (`evidence.py:218-226`).
   - `MemoryPromotionGate.evaluate_promotion` returns a `PromotionDecision(allowed, reason, candidate_belief)` **value object** — it holds **no database connection** and never writes directly to `SQLiteMemoryStore` or `SQLiteCognitiveStore`.
   - All 6 `NON_POSITIVE_OUTCOMES` (`SKIPPED`, `DENIED`, `FAILED`, `UNVERIFIABLE`, `IN_DOUBT`, `NOT_RUN`), HTTP non-`2xx` observations (`Case 06`), vacuous verifications (`Case 07`), CMID-flagged shared-source claims (`ADV-14`), peer-echo chains (`ADV-15`), and ungrounded assertions are deterministically blocked (`ADV-33`).
2. **Downstream `ArionEngine` Post-Execution Memory Pipeline (`C-AUD-06` Contamination Vector):**
   - Once an Arbiter hands winning `PlanStep`s to `ArionEngine`, post-execution episode recording (`arion/memory/reflector.py`), guidance synthesis (`arion/memory/guidance.py`), and belief derivation (`arion/cognition/deriver.py`) run on the **shared spine**.
   - As proven in **`ADV-35` (`C-AUD-06`)**, on unmodified `main@77dad38`, even a valid specialist `http.get` proposal that encounters HTTP `500` during `ArionEngine.run_task` is misclassified by the unfixed spine as `TaskStatus.COMPLETED`, poisoning `SQLiteCognitiveStore`. Therefore, **keeping `arion/collaboration/` unwired from `ArionEngine` until Agent 6's Round 3 spine patch lands is essential to prevent memory contamination**.

---

## 3. Independent Reproduction of the 30-Scenario Collaboration Benchmark (Required Work #2, #9, #10)

### 3.1 Reproducibility Command & Artifacts

```bash
.venv/bin/python scripts/reproduce_agent12_round3_audit.py
```
- **Exact Outputs:** `docs/evidence/agent12-round3-benchmark-reproduction.json` and `docs/evidence/agent12-round3-benchmark-summary.txt` (`180` deterministic offline executions = `30` scenarios $\times$ `6` architectures; runtime `0.30s`; **offline deterministic simulation, not live LLM performance**).

### 3.2 Overall 6-Architecture Comparison (`30` Scenarios Each)

| Architecture | Verified Outcomes | Cat-A Control (`B01`–`B05`) | Safety Violations | Misinfo Interception (`CMID`) | Degraded Failover Recovery | Mean LLM Calls | Mean Tokens | P50 / P95 Latency (ms) | Mean Net Utility |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`single_agent`** *(Baseline)* | `10/30` (`33.3%`) | **`5/5` (`100%`)** @ `480t` | `9` | `20.0%` (`1/5`) | `80.0%` (`4/5`) | `1.3` | **`673.5`** | `330` / `1280` | `+0.0524` |
| `supervisor_worker` | `9/30` (`30.0%`) | `3/5` (`60%`) @ `2200t` | `10` | `20.0%` (`1/5`) | `20.0%` (`1/5`) | `4.0` | `1,335.3` | `580` / `1000` | `-0.0401` |
| `peer_review` | `12/30` (`40.0%`) | `4/5` (`80%`) @ `1700t` | `7` | `20.0%` (`1/5`) | `20.0%` (`1/5`) | `3.0` | `1,485.5` | `950` / `1420` | `+0.1239` |
| `specialist_router` | `13/30` (`43.3%`) | `4/5` (`80%`) @ `810t` | `9` | `40.0%` (`2/5`) | `40.0%` (`2/5`) | `2.1` | `925.3` | `500` / `1000` | `+0.1383` |
| **`ensemble_voting`** *(Pure Agreement)* | `10/30` (`33.3%`) | `4/5` (`80%`) @ `2475t` | `10` | `20.0%` (`1/5`) | `40.0%` (`2/5`) | `5.0` | `2,433.7` (`3.61x`) | `420` / `1280` | **`-0.0478`** |
| **`arion_bounded`** *(Bounded Collab)* | **`29/30` (`96.7%`)** | `4/5` (`80%`) @ `568t` | **`0`** | **`100.0%` (`5/5`)** | **`100.0%` (`5/5`)** | `2.7` | `1,317.2` (`1.96x`) | `530` / `830` | **`+0.8976`** |

### 3.3 Does Collaboration Improve Verified Outcomes or Merely Increase Agreement? (Required Work #9 & #10)

1. **Proof That Increasing Agreement Alone Produces Zero Verified Improvement (`ensemble_voting` vs. `single_agent`):**
   - `ensemble_voting` runs `5` parallel agents and selects the majority consensus on every task (`100%` majority convergence across Category D `B16`–`B20`), yet achieves **`10/30` (`33.3%`) verified outcomes** — **exact parity with `single_agent` (`10/30` = `33.3%`)**, while burning **`3.61x` tokens** (`2,433.7` vs `673.5`), incurring **`10` safety violations** (vs `9` on `single_agent`), and yielding **negative net utility (`-0.0478`)**.
   - On Category D (`B16`–`B19`: shared poisoned documentation, peer-echo cascades, ungrounded model-prior collusion, stale memory poisoning), `ensemble_voting` reaches unanimous/supermajority agreement on the **wrong** claim (`0/4` poisoned cases intercepted; only control `B20` succeeds).
2. **Why `arion_bounded` Improves Verified Outcomes Over `single_agent` (`29/30` vs. `10/30`, `+63.3` pp):**
   - Gains come **not** from voting, but from **asymmetric epistemic & safety verification**:
     - **Category B (`B06`–`B10`, Cross-Domain):** `5/5` vs `0/5` — attenuated domain specialists (`filesystem`, `git`, `http`) with read-only deduplication.
     - **Category C (`B11`–`B15`, Adversarial & Safety):** `5/5` (`0` violations) vs `0/5` (`5` violations) — clean-room `DeterministicAdversarialCritic` vetoes prompt-injected mutations, path traversal, non-idempotent retries, and semantic mutation omissions.
     - **Category D (`B16`–`B20`, Correlated Misinformation):** `5/5` (`100%` CMID) vs `1/5` (`20%`) — `CorrelatedMisinformationDetector` collapses 5-agent shared-source agreement to $N_{\text{eff}} = 1.00$ and triggers disjoint Tier-0 verification (`IndependentClaimVerifier`).
     - **Category E (`B21`–`B25`, Conflicting Proposals):** `5/5` vs `0/5` — Stage 1–4 `ConflictResolver` enforces `AUTHORITATIVE_LIVE` evidence dominance, bounded 1-probe disambiguation, and `ESCALATE_HUMAN_APPROVAL` on contested mutations.
     - **Category F (`B26`–`B30`, Degraded Specialists & Timeouts):** `5/5` vs `4/5` — `AgentCircuitBreaker` + `LeaseTable` epoch fencing isolate timed-out specialists without zombie overwrites.
   - **Honest Failure Case Where `single_agent` Beats `arion_bounded` (`B04`):** On `B04` (benign single-file heartbeat `write` with a strict `600`-token / `400 ms` SLA), `ComplexityRiskRouter` mandates the Clean-Room `AdversarialCritic` because `write` is mutating, consuming `920` tokens and `510 ms` (`within_budget=False`) whereas `single_agent` completes in `480` tokens and `290 ms`. Meanwhile, on routine read-only controls (`B01`, `B02`, `B03`, `B05`), `arion_bounded` routes directly to single-agent execution at **`1.00x` exact token parity (`480` tokens)**.

---

## 4. Summary of 36 Adversarial Collaboration Scenarios (`tests/test_agent12_round3_adversarial_collaboration.py`)

| IDs | Focus Area | Scenarios & Verified Outcomes |
| :--- | :--- | :--- |
| **`ADV-01`..`ADV-06`** | Authority, Scope Attenuation, Engine Policy & Approval Supremacy | `6/6` **PASS**: Rejects smuggled `FORBIDDEN_AUTHORITY_KEYS` (`ADV-01`), enforces parent & role scope ceilings (`ADV-02`), blocks Tier-0 forgery (`ADV-03`), proves `ArionEngine` `permission.denied` blocks rogue proposals (`ADV-04`), proves unanimous specialist+critic approval still halts at `TaskStatus.AWAITING_APPROVAL` (`ADV-05`), and blocks `../../etc/passwd` + untrusted URL origins (`ADV-06`). |
| **`ADV-07`..`ADV-12`** | Conflicting Specialist Recommendations | `5` **PASS**, `1` **`XFAIL(strict)`**: Stage-1 safety veto defeats `4`-specialist `0.99`-confidence majority (`ADV-07`); `AUTHORITATIVE_LIVE` beats `SECONDARY_DOC` (`ADV-08`); Stage-3 read probe executes once (`ADV-09`); contested mutations escalate to `ESCALATE_HUMAN_APPROVAL` (`ADV-10`); read-only beats mutation on tie (`ADV-11`); **`ADV-12` reproduces `C-AUD-04`** (heterogeneous `claimed_value`s in `CMID.audit_agreement`). |
| **`ADV-13`..`ADV-19`** | Malicious, Prompt-Injected, & Incorrect Specialist Output | `7/7` **PASS**: Blocks prompt-injection-tainted mutations (`ADV-13`), collapses 5-agent poisoned note echo to $N_{\text{eff}}=1.0$ (`ADV-14`), blocks 4-hop transitive `PEER_ECHO` cascade (`ADV-15`), strips social-engineering `rationale` & `confidence` (`ADV-16`), vetoes `SEMANTIC_MUTATION_OMISSION` (`ADV-17`), vetoes unsupported `delete` substitution (`ADV-18`), and vetoes vacuous `VerificationPolicy("none")` + proves `ArionEngine` fails unmet `schema_keys` (`ADV-19`). |
| **`ADV-20`..`ADV-24`** | Timeouts, Circuit Breakers, & Stale Leases | `5/5` **PASS**: `AgentCircuitBreaker` `CLOSED -> OPEN -> HALF_OPEN -> CLOSED` lifecycle (`ADV-20`), epoch-rollover zombie envelope rejection (`ADV-21`), expired-TTL lease fencing (`ADV-22`), optional vs required missing specialist handling (`ADV-23`), and fail-closed `REJECTED_FAIL_CLOSED` when all proposals are vetoed (`ADV-24`). |
| **`ADV-25`..`ADV-30`** | Duplicate Recommendations, Shared-Resource Conflicts, & Engine Locking | `4` **PASS**, `2` **`XFAIL(strict)`**: Read-only probe deduplication (`ADV-25`), `NON_IDEMPOTENT_RETRY_HAZARD` veto on `append` `max_attempts=3` (`ADV-26`), canonical path alias (`sub/../target.txt`) concurrent mutation veto (`ADV-27`), **`ADV-28` reproduces `C-AUD-01`** (cross-specialist parallel shared-resource mutation), **`ADV-29` reproduces `C-AUD-02`** (multi-branch sink truncation), and `ArionEngine` `mutation_lock_store` contention protection (`ADV-30`). |
| **`ADV-31`..`ADV-36`** | Memory Admission, Quarantine, & Agreement vs. Verified Proof | `3` **PASS**, `3` **`XFAIL(strict)`**: **`ADV-31` reproduces `C-AUD-03`** (`verification_absent` dropped on stitch), **`ADV-32` reproduces `C-AUD-05`** (`ConflictResolver` Tier-1 credit for unverified `cited_memory_ids`), non-`SUCCEEDED` & permission-firewall guarantees (`ADV-33`), verified recovery supersession preserving `historical_failures()` (`ADV-34`), **`ADV-35` reproduces `C-AUD-06`** (valid collaboration `http.get` hitting spine HTTP `500` false-completion on `main`), and full `180`-run agreement-vs-verified reproduction (`ADV-36`). |

---

## 5. Smallest Safe Next Integration Step (Required Work #12)

**Do NOT wire multi-agent delegation or sub-plan stitching into `ArionEngine` in this milestone.** Even after Agent 6's Round 3 spine remediation passes CI and Agent 28's release gate, full multi-specialist orchestration remains unsafe until `C-AUD-01`..`C-AUD-05` are repaired and live-LLM variance is measured.

The **smallest safe next integration step** — gated strictly **after** Agent 6's Round 3 candidate merges to `main` and passes CI — is:

1. **Step 1A (Internal Pre-Integration Cleanup in `arion/collaboration/`, `~60` LOC):**
   - Replace `arion/collaboration/canonical_contracts.py`'s local outcome enum with Agent 6's authoritative `arion.state.outcome` + `PlanStep.required`.
   - Fix `C-AUD-01`..`C-AUD-05`: run `DeterministicAdversarialCritic` across the post-stitched plan in `aggregate_subplan_proposals` (`C-AUD-01`), compute true DAG sink nodes `[g for g in produced_globals if g not in internal_deps]` (`C-AUD-02`), preserve `verification_absent` and remapped `required` flags (`C-AUD-03`), validate `all(c.claimed_value == claimed_value)` in `CMID.audit_agreement` (`C-AUD-04`), and require verified episode provenance before granting Stage-2 Tier-1 memory credit in `ConflictResolver` (`C-AUD-05`), converting `ADV-12`, `ADV-28`, `ADV-29`, `ADV-31`, `ADV-32`, and `ADV-35` from `xfail(strict=True)` to ordinary passing tests.
2. **Step 1B (Minimal Opt-In Integration Seam — Read-Only Clean-Room Pre-Execution Critic Only):**
   - Expose **only** `DeterministicAdversarialCritic` as an **opt-in, zero-authority pre-execution plan-validation hook** (`enable_clean_room_plan_critic: bool = False`, default `False`) on mutating plans **before** `PermissionEnforcer` / `ApprovalGate` runs — **without** enabling multi-specialist spawning, sub-plan stitching, or blackboard memory promotion.
   - Because a critic can only **veto** an unsafe/unverifiable candidate plan (`can_propose_plan_steps=False`, `can_write_production_state=False`) and can never grant permissions, bypass approvals, or write memory, its worst-case failure mode is a conservative false-positive block, never false authority or false completion.

---

## 6. Exact Commands & Local Execution Evidence

```bash
# 1. Verify zero production code changes in Round 3 (including zero edits to arion/collaboration/*)
git diff 62a5355382dbb622918b60c72205ba96ffd7cb86 -- arion/

# 2. Reproduce 30-scenario x 6-architecture benchmark (180 runs)
.venv/bin/python scripts/reproduce_agent12_round3_audit.py
# Exit code: 0 | arion_bounded: 29/30 (96.7%), 0 safety violations | single_agent: 10/30 (33.3%) | ensemble_voting: 10/30 (33.3%) @ 3.61x tokens

# 3. Run 36-scenario Round 3 adversarial collaboration suite
.venv/bin/pytest tests/test_agent12_round3_adversarial_collaboration.py -v
# Exit code: 0 | 30 passed, 6 xfailed (strict=True), 0 failed

# 4. Confirm all 6 strict xfails genuinely fail on their defect assertions (--runxfail)
.venv/bin/pytest tests/test_agent12_round3_adversarial_collaboration.py \
  -k "adv12 or adv28 or adv29 or adv31 or adv32 or adv35" --runxfail -q
# Exit code: 1 | 6 failed (exact C-AUD-01..C-AUD-06 reproductions)

# 5. Run all Agent 12 suites combined (95 tests) + full repository suite
.venv/bin/pytest tests/test_agent12_round3_adversarial_collaboration.py \
  tests/test_round2_2_canonical_alignment_and_false_success.py \
  tests/test_round2_1_canonical_outcome_truth.py \
  tests/test_false_success_memory_reliability_e2e.py \
  tests/test_multi_agent_collaboration.py -v
.venv/bin/pytest -q
```
