# ARION — ROUND 2.2: CANONICAL PROTOTYPE ALIGNMENT, 15-CASE REGRESSION VERIFICATION, AND RETAIN / DISCARD / DEFER INVENTORY

- **Date:** `2026-12-04` (UTC)
- **Author Role:** Agent 12 — Bounded Multi-Agent Collaboration (`All other agents` Round 2.2 Assignment)
- **Active Branch:** `arena/6e25153b-arion` (branched from `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`; verified `origin/main` @ `77dad38ed05e` has zero `arion/*` code diff vs `8e490eff8faf`)
- **Shared Production Spine Modifications (`arion/*` outside opt-in `arion/collaboration/`):** **`0` files, `0` lines** (`git diff 8e490eff8faf -- arion/ ':!arion/collaboration'` is empty)

---

## 1. Honest Closure Status & Rules Compliance

Per Round 2.2 Rules `1`–`6` and Final Acceptance Criteria:

1. **System-Wide Closure Status (No False Victory Claim):**
   - **The false-success loop is NOT YET CLOSED on `main` (`77dad38ed05e`).** Because Round 2.2 assigns the minimal shared-spine production fix to **Agent 6** (`arena/37d122c8-arion`) and shared memory-promotion implementation to **Agents 2, 3, and 5**, Agent 12 has **not** modified shared `arion/*` spine modules on `arena/6e25153b-arion` (preventing cross-branch merge collisions).
   - Within Agent 12's own opt-in prototype (`arion/collaboration/*`), all 15 required Round 2.2 outcome, completion, and memory-promotion invariants are **implemented and verified by 15 ordinary permanent passing tests (`0` xfails on prototype contracts)**, while unmodified shared-spine defects remain honestly pinned by **`23` `xfail(strict=True)` baseline tripwires** (verified via `--runxfail` to fail on the exact `TaskStatus.COMPLETED` / `GoalStatus.COMPLETED` assertions on `main`). Once Agent 6's and Agents 2/3/5's spine fixes land on `main`, those `xfail` markers must be removed by Agent 14 so they run as ordinary permanent passing gates.
2. **Feature-Expansion Freeze & Non-Weakening Guarantees (Rules 1, 2, 3):**
   - Zero new autonomy capabilities or unrelated subsystems added.
   - Zero experimental agent branches merged.
   - Zero weakening of `PermissionPolicy`, `RelativePathBoundary`, `UrlBoundary`, `ApprovalStore`, or `VerificationEvaluator`; verification and memory-promotion gates in `arion/collaboration/` were strictly **tightened**.
3. **Strict Separation of Engineering Progress vs. Consciousness Claims (Rule 6):**
   - Repository Issue `#26` (*"Long-term north star: persistent, self-directed, potentially conscious AI"*) has **zero** bearing on Round 2.2 engineering deliverables. All work here concerns deterministic software state machines: distinguishing attempted, executed, accomplished, verified, and justified-learning states. Zero anthropomorphic, phenomenological, or consciousness claims are made or implied anywhere in Agent 12's code, tests, or documentation.

---

## 2. Coordination onto One Canonical Completion & Memory-Promotion Contract

Cross-branch inspection of Round 2.1 deliverables (`origin/arena/37d122c8-arion@79d2a67`, `origin/arena/851b650e-arion@113b788` PR `#30`, `origin/arena/b359d664-arion@0967bcd` Agent 3, `origin/arena/774aeba4-arion@b219596` Agent 4, `origin/arena/b976ac2b-arion@9037612` Agent 10, `origin/arena/39a8d010-arion@151d370` Agent 9) identified **one critical contract split** that Round 2.2 decisively resolves:

- **Resolved Round 2.1 Split (`TaskStatus.COMPLETED` Semantics):** PR `#30` (`851b650e`) and Agent 6's Round 2.1 draft (`37d122c8`, §5) left `TaskStatus.COMPLETED` on all-skipped tasks as a *"coordination-only terminal state"* while blocking `GoalStatus`. Round 2.2 explicitly rules:
  > *"A task may only be marked successful when its required work has actually executed and authoritative verification establishes the required outcome. A nonempty response, successful model call, handled step, lack of exception, or completion summary is not sufficient proof."*
- **Unified Canonical Completion Contract (`arion/collaboration/canonical_contracts.py::evaluate_canonical_completion`):**
  - Every step resolves to one of 7 mutually exclusive outcomes: `SUCCEEDED`, `SKIPPED`, `DENIED`, `FAILED`, `UNVERIFIABLE`, `IN_DOUBT`, `NOT_RUN`.
  - Every step carries `required: bool = True` (fail-closed default; `False` only when explicitly declared optional).
  - Both `Task` and `Goal` achieve `completed = True` **iff**:
    1. `len(required_steps) >= 1`,
    2. $\forall s \in \text{required\_steps}: s.\text{attempts} \ge 1 \land s.\text{outcome} == \text{SUCCEEDED} \land s.\text{verification\_non\_vacuous} == \text{True}$, and
    3. Zero steps (required or optional, current or prior unreconciled) are `IN_DOUBT`.
- **Unified Canonical Memory-Promotion Contract (`arion/collaboration/canonical_contracts.py::CanonicalKnowledgeLedger` & `evidence.py::MemoryPromotionGate`):**
  1. `FAILED`, `SKIPPED`, `DENIED`, `NOT_RUN`, `UNVERIFIABLE`, and `IN_DOUBT` outcomes (`NON_POSITIVE_OUTCOMES`) **never** produce positive `prefer` guidance or positive `Belief` records.
  2. `PERMISSION_DENIED` beliefs require `outcome == DENIED` **and** explicit authorization-denial evidence (`authz_denied == True` / `authz_decision_id`), never ordinary runtime execution failures (`FileNotFoundError`, HTTP `500`, timeouts).
  3. Append-only `KnowledgeLedgerEntry` rows retain `episode_id`, `task_id`, `outcome`, `verification_non_vacuous`, `confidence`, `supersedes_ids`, `superseded_by_id`, and `contradicts_ids` — so a later genuine verified `SUCCEEDED` execution supersedes earlier failure guidance **without erasing historical failure records** (`Case 12`).

---

## 3. Mapping Agent 12's Prototype (`arion/collaboration/*`) to the Canonical Contracts

Auditing `arion/collaboration/` against the Round 2.2 contracts uncovered **four concrete prototype gaps**, all closed in this round inside `arion/collaboration/`:

| Prototype Module | Pre-Round-2.2 Gap Identified | Round 2.2 Canonical Mapping Implemented |
| :--- | :--- | :--- |
| **`arion/collaboration/canonical_contracts.py`** *(new contract adapter)* | Canonical 7-outcome & knowledge-reconciliation predicates lived only in `scripts/reproduce_round2_1_outcome_matrix.py`. | Implemented `CanonicalStepOutcome` (7 states), `is_verification_policy_non_vacuous`, `classify_executed_step_outcome`, `evaluate_canonical_completion`, and append-only `CanonicalKnowledgeLedger` (preserving `historical_failures()` across supersession). |
| **`arion/collaboration/evidence.py`** (`EvidenceRecord`, `EvidenceLedger`, `MemoryPromotionGate`) | (1) `EvidenceRecord` lacked `execution_outcome` / `verification_non_vacuous` / `authz_denied`, so an HTTP `500` observation with valid JSON could be cited as `GROUNDED_LIVE`. (2) `MemoryPromotionGate` had a `not grounded and not kernel_execution_verified` loophole (`:338`) and lacked a `NON_POSITIVE_OUTCOMES` block. | Added `execution_outcome`, `verification_passed`, `verification_non_vacuous`, `authz_denied` + `is_verified_success()` to `EvidenceRecord`; auto-classified HTTP status $\notin [200, 299]$ as `FAILED` in `mint_from_capability`; restricted `resolve_valid_citations` to `is_verified_success()`; blocked all `NON_POSITIVE_OUTCOMES`, vacuous verifications, and ungrounded claims unconditionally in `MemoryPromotionGate.evaluate_promotion`. |
| **`arion/collaboration/protocol.py`** (`PlanProposal`) | `PlanProposal` could not distinguish required vs. explicitly optional candidate `PlanStep`s while `arion.state.models.PlanStep` lacks `required: bool`. | Added `optional_step_indices: frozenset[int] = frozenset()` and `is_step_required(step_index: int) -> bool` (fail-closed default `True`), serialized in `PlanProposal.to_dict()`. |
| **`arion/collaboration/verification.py`** (`DeterministicAdversarialCritic`) | Critic audited capability scope, policy, mutation ordering, and prompt-injection taint, but did **not** veto required steps carrying vacuous verification (`VerificationPolicy("none")`, `schema_keys=[]`, `verification_absent=True`). | Added Check `6b` (`VACUOUS_VERIFICATION_POLICY`, `CritiqueSeverity.BLOCKING_SEMANTIC`) rejecting any required step whose `VerificationPolicy` is vacuous or absent. |
| **`arion/collaboration/misinformation.py`**, **`conflict.py`**, **`delegation.py`** | Already zero-authority and side-effect-free (`ROLE_CONTRACTS[*].can_write_production_state == False`). | Verified compatible with `CanonicalStepOutcome` and `MemoryPromotionGate`; kept strictly opt-in (`build_engine` imports nothing from `arion.collaboration`). |

---

## 4. Explicit Retain / Discard / Defer Classification for Agent 12

| Disposition | Exact Artifacts / Components | Justification & Security / Contract Impact |
| :--- | :--- | :--- |
| **RETAIN** *(Opt-In Library & Permanent Gates)* | • `arion/collaboration/canonical_contracts.py`<br>• `arion/collaboration/protocol.py` (`RoleSpec`, `attenuate_identity`, `PlanProposal`)<br>• `arion/collaboration/evidence.py` (`EvidenceLedger`, `StagingBlackboard`, hardened `MemoryPromotionGate`)<br>• `arion/collaboration/misinformation.py` (`CorrelatedMisinformationDetector`)<br>• `arion/collaboration/verification.py` (`CleanRoomCriticInput`, `DeterministicAdversarialCritic`, `IndependentClaimVerifier`)<br>• `tests/test_round2_2_canonical_alignment_and_false_success.py`, `tests/test_round2_1_canonical_outcome_truth.py`, `tests/test_false_success_memory_reliability_e2e.py`, `tests/test_multi_agent_collaboration.py`<br>• `scripts/reproduce_round2_1_outcome_matrix.py` | Enforces monotonic privilege attenuation (`PrivilegeEscalationError`), kernel-only Tier-0 evidence minting (`EvidenceForgeryError`), clean-room critic stripping, $N_{\text{eff}}$ shared-source misinformation collapse, and all 15 Round 2.2 canonical outcome & learning invariants with zero impact on default `ArionEngine` execution. |
| **DISCARD** *(Rejected Topologies & Removed Loopholes)* | • **`ensemble_voting`**, unconstrained **`peer_review`**, and **`supervisor_worker`** as production collaboration modes (kept *solely* inside `benchmarks.py` as negative experimental baselines; **never** expose in production config)<br>• Pre-Round-2.2 permissive `not grounded and not kernel_execution_verified` fallback in `MemoryPromotionGate.evaluate_promotion` *(removed in `evidence.py`)*<br>• Treating `TaskStatus.COMPLETED` as a *"coordination-only"* label on skipped/unverifiable required steps *(rejected per Round 2.2)*<br>• Pre-assigned `ADR-064` number *(discarded in Turn 2 in favor of `ADR-TBD` due to 4-branch collision)* | `ensemble_voting` scored `10/30` (`33.3%`) at `3.61x` token cost with `0%` correlated misinformation interception; `supervisor_worker` scored `9/30` (`30.0%`). Discarding ungrounded promotion and permissive `TaskStatus.COMPLETED` closes hallucination-laundering and false-completion loopholes. |
| **DEFER** *(Blocked on Spine Closure & Live-LLM Gates)* | • Wiring `arion/collaboration/` into `arion/bootstrap.py`, `ArionEngine`, or `arion/cli/*`<br>• Multi-agent sub-plan DAG stitching (`aggregate_subplan_proposals` in `delegation.py`) & live-model transport adapters for `ComplexityRiskRouter` / `AgentCircuitBreaker`<br>• Sequential ADR number allocation for `docs/adr/DRAFT-bounded-multi-agent-collaboration.md`<br>• All Issue `#26` open-ended autonomy / self-directed / consciousness-adjacent exploration | **Must wait** until (1) Agent 6's canonical completion fix and Agents 2/3/5's memory-promotion fix land on `main`, (2) all 23 strict spine `xfail` gates convert to ordinary passing tests, and (3) live-LLM variance benchmarks complement deterministic harnesses. Issue `#26` remains strictly separated from engineering milestones. |

---

## 5. Verification Across All 15 Required Regression Cases

| Case # | Required Regression Scenario | Prototype Contract Gate (`Section A`, Ordinary Passing) | Shared-Spine Reproduction (`Section B` & Round 2.1 Suites on `main`) |
| :--- | :--- | :--- | :--- |
| **1** | All required steps skipped | `test_r22_case01_...` — **PASS** (`completed=False`, `prefer=()`) | `test_s01_...` — reproduced (`XFAIL(strict)`, marks `COMPLETED` on `main`) |
| **2** | Some required steps skipped | `test_r22_case02_...` — **PASS** (`progress=0.5`, `blocked`, scoped `prefer=('.',)`) | `test_s02_...` — reproduced (`XFAIL(strict)`, marks `COMPLETED` on `main`) |
| **3** | Optional skip + verified required steps | `test_r22_case03_...` — **PASS** (`completed=True`, `progress=1.0`) | `test_s03_...` — reproduced (`XFAIL(strict)`, `PlanStep.required` absent on `main`) |
| **4** | Authorization denial + replanning | `test_r22_case04_...` — **PASS** (`PERMISSION_DENIED` + Cycle 2 skip blocked) | `test_s04_...` — reproduced (`XFAIL(strict)`, Cycle 2 inverts to `COMPLETED` on `main`) |
| **5** | Capability failure + replanning | `test_r22_case05_...` — **PASS** (`EXECUTION_FAILURE`, zero permission beliefs) | `test_s05_...` — reproduced (`XFAIL(strict)`, `deriver.py:67` mints false policy belief) |
| **6** | **HTTP 500** with syntactically valid JSON body | `test_r22_case06_...` — **PASS** (`FAILED`, `GROUNDED_LIVE` & promotion blocked) | `test_r22_spine_http_500_valid_json_body_must_not_complete_task[True/False]` — reproduced (`XFAIL(strict)`) |
| **7** | Unverifiable outcome (`schema_keys=[]` / `"none"`) | `test_r22_case07_...` — **PASS** (Critic vetoes `VACUOUS_VERIFICATION_POLICY`; `UNVERIFIABLE`) | `test_s07_...` — reproduced (`XFAIL(strict)`, marks `SUCCEEDED` on `main`) |
| **8** | Interrupted execution before required step | `test_r22_case08_...` — **PASS** (`NOT_RUN`, `not_run`, zero failure beliefs) | `test_s08_...` — reproduced (`XFAIL(strict)`, `engine.py:2898` marks `FAILED`) |
| **9** | Crash / recovery producing `IN_DOUBT` | `test_r22_case09_...` — **PASS** (`in_doubt_fenced`, blocks subsequent replans) | `test_s09_...` (`[True/False]`) — reproduced (`XFAIL(strict)`, replays duplicate append) |
| **10** | Conflicting outcomes across repeated attempts | `test_r22_case10_...` — **PASS** (supersedes prior belief; `volatile_reprobe=('volatile.txt',)`) | `test_s10_...` — reproduced (`XFAIL(strict)`, contradictory beliefs co-active) |
| **11** | Existing poisoned positive guidance | `test_r22_case11_...` — **PASS** (`QUARANTINED`, excluded from `prefer`) | `test_s11_...` — reproduced (`XFAIL(strict)`, rewrites user path onto `poisoned_ghost.txt`) |
| **12** | Later genuine success updates evidence **without erasing historical failures** | `test_r22_case12_...` — **PASS** (`prefer=('report.txt',)`, `historical_failures()` retains `ep_fail_1` with `superseded_by_id`) | `test_s12_...` — reproduced (`XFAIL(strict)`, `memory=True` still skips `report.txt` post-restart) |
| **13** | Memory disabled versus enabled | `test_r22_case13_...` — **PASS** (all 6 `NON_POSITIVE_OUTCOMES` + ungrounded blocked) | `test_round2_1_all_12_scenarios_empirical_reproduction_matrix` + `[True/False]` HTTP 500 & crash gates |
| **14** | Process restart and recovery | `test_r22_case14_...` — **PASS** (`PlanStep` round-trip rehydration catches HTTP 500) | `test_r22_spine_multicycle_failure_then_restart_skip_...` + all `S01`–`S12` SQLite restart gates |
| **15** | Multi-cycle failure leading to later skip | `test_r22_case15_...` — **PASS** (Cycle 1 `FAILED` $\to$ Cycle 2 `SKIPPED` $\to$ `blocked`, `prefer=()`) | `test_r22_spine_multicycle_failure_then_restart_skip_must_not_complete_goal` — reproduced (`XFAIL(strict)`) |

---

## 6. Exact Reproducibility Commands, Results, Limitations, and Integration Risks

### Exact Commands & Observed Results

```bash
# 1. Verify zero edits to shared arion/* spine outside opt-in arion/collaboration/
git diff 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7 -- arion/ ':!arion/collaboration'

# 2. Run all 59 Round 2.2 + Round 2.1 + Turn 2 + Agent 12 Collaboration tests
.venv/bin/pytest tests/test_round2_2_canonical_alignment_and_false_success.py \
  tests/test_round2_1_canonical_outcome_truth.py \
  tests/test_false_success_memory_reliability_e2e.py \
  tests/test_multi_agent_collaboration.py -v
# Result: 36 passed, 23 xfailed, 0 failed

# 3. Prove shared-spine xfail tripwires genuinely fail on unmodified main (--runxfail)
.venv/bin/pytest tests/test_round2_2_canonical_alignment_and_false_success.py -k spine --runxfail -v
# Result: 3 failed (exact TaskStatus.COMPLETED / GoalStatus.COMPLETED false-success assertions)

# 4. Full repository regression suite (security, approval, verification, recovery, storage)
.venv/bin/pytest -q
```

### Remaining Limitations & Integration Risks

1. **Shared Spine Awaits Agent 6 & Agents 2/3/5 Production Patch:** `arion/collaboration/canonical_contracts.py` enforces the canonical completion and memory-promotion rules inside Agent 12's opt-in boundary, **not** inside `arion/orchestration/engine.py`, `arion/cognition/progress.py`, `arion/cognition/deriver.py`, or `arion/memory/{reflector,guidance,retrieval}.py`. Until those shared spine modules are patched on `main` and the `23` `xfail(strict=True)` gates are promoted to ordinary passing tests, `ArionEngine` itself remains vulnerable to `Cases 1–12` and `15`.
2. **`TaskStatus.COMPLETED` Contract Alignment Risk:** If Agent 6's patch follows its Round 2.1 §5 draft (keeping `TaskStatus.COMPLETED` on all-skipped tasks while only fixing `GoalStatus`), it will **violate Round 2.2's explicit task-completion rule** (*"A task may only be marked successful when its required work has actually executed and authoritative verification establishes the required outcome"*) and fail `test_s02_...`, `test_s06_...`, `test_s07_...`, and `test_r22_spine_http_500_...`. Existing legacy test `test_step_skipped_within_goal_plan` must be updated when the spine patch lands so skipped required steps transition the task to `BLOCKED` / `INCOMPLETE`, not `COMPLETED`.
3. **PR `#29` (`9ec54f5d`) vs. PR `#30` (`851b650e`) Merge Hazard:** Both modify `arion/memory/guidance.py` and `arion/memory/reflector.py` incompatibly, and four branches collide on `ADR-064`. Neither should be merged piecemeal ahead of the single coordinated Round 2.2 spine fix.
4. **Deterministic vs. Live-Model Boundary:** All tests use deterministic planners/critics and `FakeTransport`; live-LLM semantic verification quality and OS power-loss atomicity external to SQLite WAL remain open post-closure engineering items.
