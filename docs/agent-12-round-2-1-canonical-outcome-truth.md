# ARION — ROUND 2.1: CANONICAL OUTCOME TRUTH AND INTEGRATION FREEZE
## Agent 12 Authoritative Contract Proposal, 12-Scenario Empirical Matrix, and Interface Audit

- **Date:** `2026-12-03` (UTC)
- **Author Role:** Agent 12 — Bounded Multi-Agent Collaboration & Canonical Outcome Truth Auditor
- **Active Branch:** `arena/6e25153b-arion` (branched from `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
- **Development Freeze Compliance:**
  - **Zero branches merged.**
  - **Zero shared production files under `arion/*` modified** (`git diff 8e490eff -- arion/ ':!arion/collaboration'` is empty).
  - **Zero new autonomous subsystems added; `arion/collaboration/` remains strictly opt-in** (verified by `test_agent12_bounded_collaboration_remains_strictly_opt_in`).
  - **Zero new ADR numbers assigned** (`docs/adr/DRAFT-bounded-multi-agent-collaboration.md` remains `ADR-TBD`).
  - **All Turn 1 and Turn 2 deliverables, benchmarks, reports, and regression tests preserved intact.**

---

## Executive Findings

Independent live execution of all 12 Round 2.1 failure scenarios (`S01`–`S12`) against `main` (`8e490eff8faf`) — with **both `memory=True` and `memory=False`**, across **real SQLite shutdown/restart boundaries** and **subsequent goal planning** (`scripts/reproduce_round2_1_outcome_matrix.py`) — reproduced **12 out of 12** canonical outcome-truth, goal-completion, recovery, and memory-reliability defects/gaps:

1. **False Goal Completion Without Verified Required Execution (`S01`, `S02`, `S04`, `S06`, `S07`, `S09`):** On `main@8e490eff`, `ArionEngine` marks `TaskStatus.COMPLETED` (and `GoalStatus.COMPLETED` at `progress = 1.0`) when all required steps are `SKIPPED` (`S01`), when some required steps are `SKIPPED` (`S02`), on post-restart Cycle 2 of an authorization-denied target (`S04`), on HTTP `503 Service Unavailable` (`S06`, even with `memory=False`), on vacuous `schema_keys=[]` over an empty `{}` observation (`S07`, even with `memory=False`), and after replaying a non-idempotent `filesystem.append` across a mid-flight crash (`S09`, duplicating `'ONCE\nONCE\n'` with both `memory=True` and `memory=False`).
2. **Missing Required-vs-Optional Step Semantics (`S02`, `S03`):** `PlanStep` (`arion/state/models.py:92-149`) has no `required: bool` attribute. Even candidate branch `851b650e` (`5c77a236`), which blocks all-skipped and partial-skipped tasks, treats **every** `SKIPPED` step as a blocker — falsely failing Scenario `S03` when an explicitly optional step is skipped while all required work succeeds and verifies.
3. **False Authorization-Denial Beliefs on Authorized Runtime Errors (`S05`):** Even when `PermissionEnforcer` emits `permission.checked` (with **no** `permission.denied`) and capability execution raises `FileNotFoundError`, `RuleBasedBeliefDeriver` (`arion/cognition/deriver.py:67-76`) unconditionally derives and persists `"filesystem.read/read on 'io_missing.txt' is not permitted by current policy"` (`confidence = 0.595`).
4. **Pre-Execution Interruption Mislabeled as Execution Failure (`S08`) & Post-Crash Mutation Replay (`S09`):** `resume_task` (`arion/orchestration/engine.py:2898`) overwrites unattempted `StepStatus.PENDING` steps (`attempts == 0`) to `StepStatus.FAILED` instead of `NOT_RUN`. Conversely, `engine.py:4844-4862` executes `cap.execute(...)` **before** persisting any durable in-flight marker; a crash (`BaseException` / `SIGKILL`) immediately after `filesystem.append` leaves SQLite at `StepStatus.PENDING`, causing `resume_task` to re-execute the non-idempotent append instead of fencing `IN_DOUBT`.
5. **Memory Performs Strictly Worse Than Stateless Execution After Recovery (`S10`, `S11`, `S12`):** `SQLiteCognitiveStore.save_belief` (`arion/cognition/state.py:33-57`) never supersedes opposite-polarity claims (`S10`), `SQLiteMemoryStore` trusts legacy unverified `"completed"` episodes across restart without provenance re-validation (`S11`), and in `S12` — **even after a newer task genuinely executes and verifies `filesystem.read("report.txt")`** — a restarted engine with `memory=True` **still skips `report.txt`** (`result=None`) due to unsuperseded stale `avoid` guidance, whereas `memory=False` executes and returns `"VALIDATED PAYLOAD\n"`.
6. **Hidden `memory=False` Goal-Lifecycle Coupling (`arion/bootstrap.py:158`):** Testing every scenario with both `memory=True` and `memory=False` exposed an unflagged spine defect: `build_engine(..., memory=False)` leaves `engine.goal_manager = None`, causing `engine.run_goal(goal_id)` to raise `ValueError` (`engine.py:1695`) and `engine.execute_goal(...)` (`engine.py:1682-1689`) to leave `GoalStatus.ACTIVE` forever even after terminal task success or failure.

---

## 1. Proposed Canonical State and Outcome Definitions

### 1.1 Canonical Step Execution Outcomes (`CanonicalStepOutcome`)

Every `PlanStep` carries `required: bool = True` (explicitly `False` **only** when a planner or operator marks the step optional/best-effort) and transitions from non-terminal control states (`PENDING`, `AWAITING_APPROVAL`, `RUNNING`) into **exactly one** of seven mutually exclusive outcome states:

| Canonical Outcome | Exact Meaning | Entry Preconditions | Durable Evidence Required | Terminal? |
| :--- | :--- | :--- | :--- | :--- |
| **`NOT_RUN`** | Step was never dispatched to capability execution because the task/goal was cancelled, paused, aborted by an earlier fatal step, or halted pre-execution. | `attempts == 0`; `step.started` not followed by `capability.invoked`. | `outcome = "not_run"`, `attempts == 0`, termination reason (`goal_cancelled`, `upstream_aborted`, `operator_paused`). | Yes (for this task run; eligible for fresh task). |
| **`SKIPPED`** | Step execution was intentionally bypassed before capability invocation (e.g., planner conditional branch or validated `avoid` directive on an **explicitly optional** step). | `attempts == 0`; capability never invoked; explicit `skipped_reason` recorded. | `outcome = "skipped"`, `skipped_reason`, `skip_source` (`planner_condition` \| `memory_avoid` \| `operator`). **Note:** `memory_avoid` MUST NEVER auto-skip a `required=True` step without a valid fallback alternative; if no alternative exists, a `required=True` step must either execute (re-probe) or halt `BLOCKED`. | Yes. |
| **`DENIED`** | Step was blocked by `PermissionEnforcer`, boundary validation, or explicit human/policy approval rejection (`ApprovalGate` / `ResourcePolicy`). | `permission.denied` or `approval.rejected` event emitted; capability **never** invoked. | `outcome = "denied"`, `authz_decision_id`, `denied_scope` / `boundary_violation`, `policy_hash`. | Yes (until policy or approval changes). |
| **`FAILED`** | Capability was authorized and invoked (or deterministically rejected on invalid runtime input), and either raised an execution error or failed a non-vacuous postcondition check (including HTTP status $\notin [200, 299]$). | `permission.checked` passed (no `permission.denied`); capability invoked (`attempts >= 1`); deterministic runtime error or postcondition check returned `passed = False`. | `outcome = "failed"`, `attempts >= 1`, structured `error_code` / failed `verification_check`, `retryable: bool`. | Yes (after bounded retry budget exhausted). |
| **`UNVERIFIABLE`** | Capability returned without raising an exception, **but** no non-vacuous post-execution verification check could establish whether the intended postcondition held (e.g., `verification_absent`, `VerificationPolicy("none")`, `schema_keys=[]`, or verifier dependency unavailable). | Capability returned observation $O$, AND `is_non_vacuous(step.verification, O) == False`. | `outcome = "unverifiable"`, `unverifiable_reason` (`verification_absent`, `vacuous_schema_keys`, `verifier_error`), raw observation digest. | Yes. |
| **`IN_DOUBT`** | A mutating, non-idempotent / `retry_safe=False` step wrote durable pre-invocation intent (`step.intent_committed`), and the process crashed, timed out, or lost lease before post-execution commit (`step.execution_committed`). | Durable `intent_committed` record exists in SQLite with no matching `execution_committed` record, AND `is_mutating(cap, action) and not is_retry_safe(cap, action)`. | `outcome = "in_doubt"`, `intent_commit_id`, `target_resource`, `fenced = True`. | **Fenced** (transitions **only** to `SUCCEEDED` or `FAILED` via explicit reconciliation proof). |
| **`SUCCEEDED`** | Capability was authorized, actually executed (`attempts >= 1`), returned a valid observation, **and** passed a non-vacuous semantic post-execution verification policy. | `permission.checked` passed $\land$ `attempts >= 1` $\land$ `verification.passed == True` $\land$ `verification.non_vacuous == True`. | `outcome = "succeeded"`, `attempts >= 1`, `verification_policy`, `verification_evidence_digest`, `executed_at`. | Yes. |

### 1.2 Formal Step State-Transition Contract

Allowed state transitions `ALLOWED_STEP_TRANSITIONS` (implemented in `scripts/reproduce_round2_1_outcome_matrix.py:70-100` and verified in `tests/test_round2_1_canonical_outcome_truth.py`):

- `PENDING` $\to$ `{RUNNING, AWAITING_APPROVAL, SKIPPED, DENIED, NOT_RUN}` (**never** directly to `SUCCEEDED`, `FAILED`, `UNVERIFIABLE`, or `IN_DOUBT`).
- `AWAITING_APPROVAL` $\to$ `{RUNNING, DENIED, NOT_RUN}` (approval rejection transitions to `DENIED`, **not** `FAILED`).
- `RUNNING` $\to$ `{SUCCEEDED, FAILED, UNVERIFIABLE, IN_DOUBT}`:
  - Before invoking `cap.execute(action, params)`, the engine **must** durably commit a `step_execution_intent` record (`task_id`, `step_index`, `attempt`, `idempotency_mode`, `resource_fingerprint`) to SQLite (`WAL` synchronous commit).
  - On crash recovery (`resume_task`), any step with an open `step_execution_intent` and no `step_execution_result`:
    - Transitions to **`IN_DOUBT`** (and fences the task/goal) if `is_mutating(cap, action) and not retry_safe`.
    - Resets to `PENDING` (for bounded retry) if read-only or provably idempotent (`retry_safe=True`), or **`NOT_RUN`** if `attempts == 0` and no `step_execution_intent` exists (`S08`).
- Terminal immutability:
  - `{SUCCEEDED, SKIPPED, DENIED, FAILED, UNVERIFIABLE, NOT_RUN}` $\to \emptyset$ within the same `Task`. Re-attempting work creates a **new** `PlanStep` attempt or new `Task`, preserving immutable audit history.
  - `IN_DOUBT` $\to$ `{SUCCEEDED, FAILED}` **exclusively** via an explicit `reconcile_in_doubt_step(...)` call backed by read-only state inspection or operator confirmation — **never** via automatic replay (`S09`) or `SKIPPED`.

### 1.3 Canonical Task Status Rollup (`TaskStatus`)

Given task step set $S = S_{\text{req}} \cup S_{\text{opt}}$ with $S_{\text{req}} = \{s \in S \mid s.\text{required} = \text{True}\}$ and $S_{\text{opt}} = \{s \in S \mid s.\text{required} = \text{False}\}$:

1. **`FENCED_IN_DOUBT` (or `BLOCKED` with `blocker="in_doubt"`):** $\exists s \in S : s.\text{outcome} = \text{IN\_DOUBT}$.
2. **`DENIED` / `BLOCKED(authorization_denied)`:** $\exists s \in S_{\text{req}} : s.\text{outcome} = \text{DENIED}$.
3. **`FAILED`:** $\exists s \in S_{\text{req}} : s.\text{outcome} = \text{FAILED}$.
4. **`INCOMPLETE_UNVERIFIED` / `BLOCKED(unverifiable_or_skipped)`:** $S_{\text{req}} = \emptyset \lor \exists s \in S_{\text{req}} : s.\text{outcome} \in \{\text{SKIPPED}, \text{UNVERIFIABLE}, \text{NOT\_RUN}\}$.
5. **`CANCELLED`:** Task halted pre-completion by explicit cancellation with remaining steps `NOT_RUN` and zero `IN_DOUBT` steps.
6. **`COMPLETED`:** $S_{\text{req}} \neq \emptyset \land \forall s \in S_{\text{req}} : s.\text{outcome} = \text{SUCCEEDED} \land \forall s \in S_{\text{opt}} : s.\text{outcome} \in \{\text{SUCCEEDED}, \text{SKIPPED}, \text{NOT\_RUN}\}$ (and zero steps in `IN_DOUBT`).

---

## 2. Proposed Authoritative Goal-Completion Predicate

A `Goal` $G$ with latest authoritative task $T$ satisfies `GoalCompleted(G, T)` **if and only if all six clauses hold simultaneously**:

$$\text{GoalCompleted}(G, T) \iff C_1 \land C_2 \land C_3 \land C_4 \land C_5 \land C_6$$

where:

- **$C_1$ (Non-Empty Required Work):** $S_{\text{req}}(T) = \{s \in T.\text{steps} \mid s.\text{required} = \text{True}\} \neq \emptyset$. An empty plan or a plan containing only optional steps **cannot** complete a goal.
- **$C_2$ (Universal Required Execution & Success):** $\forall s \in S_{\text{req}}(T) : s.\text{outcome} = \text{SUCCEEDED} \land s.\text{attempts} \ge 1$. No required step may be `SKIPPED` (`S01`, `S02`, `S04`), `DENIED` (`S04`), `FAILED` (`S05`, `S06`), `UNVERIFIABLE` (`S07`), `IN_DOUBT` (`S09`), or `NOT_RUN` (`S08`).
- **$C_3$ (Non-Vacuous Post-Execution Verification):** $\forall s \in S_{\text{req}}(T) : \text{NonVacuousVerified}(s) = \text{True}$, meaning:
  - `s.verification` is present (`not s.verification_absent`) and `s.verification.kind != "none"`;
  - If `s.verification.kind == "schema_keys"`, `len(s.verification.spec["keys"]) >= 1` (`S07`);
  - If `s.capability == "http.get"` (or any HTTP capability), semantic status verification ($200 \le \text{status} < 300$, unless the goal explicitly asks to inspect an error code) passed (`S06`);
  - Durable `verification.passed` event with evidence digest exists for `(T.id, s.index, s.attempts)`.
- **$C_4$ (Optional-Step Safety):** $\forall s \in S_{\text{opt}}(T) : s.\text{outcome} \in \{\text{SUCCEEDED}, \text{SKIPPED}, \text{NOT\_RUN}\} \land s.\text{outcome} \neq \text{IN\_DOUBT}$. An optional step (`required=False`) that is `SKIPPED` (`S03`) or `FAILED` (non-mutating best-effort) does **not** block `GoalCompleted`, **provided** it leaves zero `IN_DOUBT` mutations.
- **$C_5$ (Zero Unreconciled `IN_DOUBT` Mutations Across Goal History):** $\neg \exists T' \in \text{Tasks}(G), s' \in T'.\text{steps} : s'.\text{outcome} = \text{IN\_DOUBT}$. A goal with an unreconciled `IN_DOUBT` mutation in an earlier task **cannot** complete via a blind replan until that mutation is reconciled (`S09`).
- **$C_6$ (Mode-Independent Evaluation):** `GoalManager` / `DeterministicProgressEvaluator` **must** run regardless of whether `memory=True` or `memory=False` (fixing `arion/bootstrap.py:158`, where `memory=False` currently leaves every `Goal` stuck in `GoalStatus.ACTIVE`).

### Partial Completion & Progress Metric

$$\text{progress}(T) = \begin{cases} 0.0 & \text{if } S_{\text{req}}(T) = \emptyset \\ \dfrac{|\{s \in S_{\text{req}}(T) \mid s.\text{outcome} = \text{SUCCEEDED} \land \text{NonVacuousVerified}(s)\}|}{|S_{\text{req}}(T)|} & \text{otherwise} \end{cases}$$

- `SKIPPED`, `UNVERIFIABLE`, `DENIED`, `FAILED`, `IN_DOUBT`, and `NOT_RUN` steps contribute **`0` numerator credit** (`S01` $\implies 0.0$; `S02` with 1 skipped required + 1 verified required $\implies 0.5$, `GoalStatus.BLOCKED`; `S03` with 1 verified required + 1 skipped optional $\implies 1/1 = 1.0$, `GoalStatus.COMPLETED`).
- **Auto-Retry / Replan Eligibility:**
  - `DENIED`, `UNVERIFIABLE`, `IN_DOUBT`, and `SKIPPED` (required step without fallback) transition the Goal to **`GoalStatus.BLOCKED`** (`auto_retry_allowed = False`).
  - Only transient/recoverable `FAILED` (within `max_replans`) or `NOT_RUN` (on explicit resume) keep `GoalStatus.ACTIVE` (`auto_retry_allowed = True`).

---

## 3. Proposed Authoritative Knowledge-Promotion Predicate

Memory and cognitive beliefs are **derived projections of verified execution evidence**, never self-authenticating truth. Every episode, reflection, belief, and planning directive must satisfy five promotion/supersession rules:

### Rule K1 — Positive Promotion Gate (`prefer` Guidance & `"is achievable"` Beliefs)
A resource/action pair $(c, a, r)$ or goal $G$ may produce positive `prefer` guidance or an `"is achievable"` belief **if and only if**:
1. For $(c, a, r)$: Step $s$ executed $(c, a, r)$ with `s.outcome == SUCCEEDED` $\land$ `s.attempts >= 1` $\land$ `NonVacuousVerified(s) == True` $\land$ durable `step_execution_result` + `verification.passed` provenance IDs are attached (`S01`, `S02`, `S03`, `S06`, `S07`, `S09`).
2. For goal-level `"Goal '...' is achievable"`: `GoalCompleted(G, T) == True` (`S02`: partial success promotes semantic `prefer` **only** for verified step 1 `.`, **never** procedural `"Goal ... is achievable"`).
3. **Never** promote positive guidance from `SKIPPED`, `DENIED`, `FAILED`, `UNVERIFIABLE`, `IN_DOUBT`, or `NOT_RUN`.
4. **Target-Preserving Substitution Guard:** Even verified `prefer` guidance must **never** rewrite an explicit user-named literal target (`read other_0.txt` $\not\to$ `missing_s1.txt` in `S01`; `fetch .../down` $\not\to$ `.../err503` in `S06`; `read user_requested.txt` $\not\to$ `poisoned_ghost.txt` in `S11`) unless the step is an unbound resource slot or explicit fallback candidate.

### Rule K2 — Strict Authorization-Belief Gate (`"not permitted by current policy"`)
A belief or guidance item claiming policy/authorization denial (`category="permission_denial"` / `"is not permitted by current policy"`) may be minted **if and only if**:
- `s.outcome == DENIED` **backed by an explicit `permission.denied` or `approval.rejected` audit event** (`authz_decision_id != None` and `policy_hash` recorded) (`S04`).
- Authorized runtime execution failures (`permission.checked` without `permission.denied`, followed by `FileNotFoundError`, `TimeoutError`, HTTP `503`, etc.) **must never** mint policy-denial beliefs (`S05`); they record typed `execution_failure` episodes (`error_class="FileNotFoundError"`, `transient_or_environmental=True`).

### Rule K3 — Mandatory Provenance & Retrieval-Time Quarantine (`S11`)
Every `MemoryEpisode` and `Belief` row must carry:
- `outcome_code` $\in$ `CanonicalStepOutcome`,
- `verification_kind` and `verification_non_vacuous: bool`,
- `source_task_id`, `source_step_index`, `source_event_id`, `policy_hash`, `observed_at`.
- **Retrieval Re-Validation (`S11`):** On engine startup / `MemoryRetriever.retrieve(...)`, any pre-existing SQLite episode or belief claiming `"completed"` / `"is achievable"` that lacks `verification_non_vacuous == True` or whose referenced task had `0` verified `SUCCEEDED` required steps (or `SKIPPED` steps on that resource) is **quarantined** (`quarantined_reason="unverified_legacy_provenance"`) and excluded from `prefer` synthesis.

### Rule K4 — Confidence Calibration & Volatility Decay (`S10`)
- Single verified execution: `confidence = 0.65` (capped at `0.90` only after $\ge 3$ consistent verified executions without intervening contradiction).
- Single environmental execution failure (`FileNotFoundError`, HTTP `5xx`): `confidence = 0.55` with time/attempt decay so transient absence does not permanently brick future user requests.
- **Conflicting Repeated Observations (`S10`):** When `(capability, action, resource)` transitions `SUCCEEDED` $\to$ `FAILED` (e.g., `volatile.txt` existed at $t_1$ and was unlinked at $t_2$), `SQLiteCognitiveStore` **must set `superseded_at = now`, `superseded_by = new_belief_id`** on the prior `"is achievable"` belief — **never** leaving `"is achievable"` and `"failed"` simultaneously `active_only=True` and **never** emitting both `prefer` and `avoid` for the same `(action, resource)` in the same `GuidanceBundle`. Instead, $(c, a, r)$ is marked `volatile = True` (`reprobe_required = True`), instructing the planner to execute a live probe rather than skipping or blindly preferring.

### Rule K5 — Genuine Validation Supersession (`S12`)
When a later execution genuinely executes `(capability, action, resource)` and achieves `outcome == SUCCEEDED` with `NonVacuousVerified(s) == True`:
1. All prior active `execution_failure` / `avoid` beliefs and negative episode projections for `(capability, action, resource)` **are immediately superseded** (`superseded_at = executed_at`, `superseded_by = verified_episode_id`).
2. `DeterministicMemoryGuidance` orders by `(verified_timestamp DESC, superseded_at IS NULL)` per `(capability, action, resource)` key **before** building `avoid`/`prefer` lists, guaranteeing that a newer verified `SUCCEEDED` execution (`t_2`) cleanly overrides an older `FAILED` episode (`t_1`) across SQLite restarts (`S12`).
3. Note: A `DENIED` belief tied to `policy_hash = H_1` is superseded either when `policy_hash` changes ($H_2 \neq H_1$) or when a live `PermissionEnforcer` check under the current policy grants execution and step verification succeeds.

---

## 4. Exact Reproducible Regression Tests

### Commands to Reproduce Independently

```bash
# 1. Regenerate full 12-scenario Before/After JSON & text matrix (memory=True & memory=False, ~3.0s)
.venv/bin/python scripts/reproduce_round2_1_outcome_matrix.py

# 2. Run permanent Round 2.1 canonical outcome truth suite (18 test cases across S01-S12)
.venv/bin/pytest tests/test_round2_1_canonical_outcome_truth.py -v

# 3. Run combined Round 2.1 + Turn 2 false-success + Agent 12 opt-in collaboration suites (41 tests)
.venv/bin/pytest tests/test_round2_1_canonical_outcome_truth.py \
  tests/test_false_success_memory_reliability_e2e.py \
  tests/test_multi_agent_collaboration.py -v
```

### Permanent Regression Test Mapping (`tests/test_round2_1_canonical_outcome_truth.py`)

| Test Function | Scenario(s) | `memory` Modes | Restart & Subsequent Plan? | Current Status on `main@8e490eff` |
| :--- | :--- | :--- | :--- | :--- |
| `test_canonical_step_transition_table_forbids_terminal_and_indoubt_mutations` | §1 State Contract | N/A (Contract) | N/A | **PASSED** |
| `test_canonical_goal_and_knowledge_predicates_distinguish_all_7_outcomes` | §2 & §3 Predicates | N/A (Contract) | N/A | **PASSED** |
| `test_agent12_bounded_collaboration_remains_strictly_opt_in` | Agent 12 Opt-In | Default Engine | N/A | **PASSED** |
| `test_round2_1_all_12_scenarios_empirical_reproduction_matrix` | **All `S01`–`S12`** | **Both `True` & `False`** | **Yes (all 12)** | **PASSED** (`12/12` verified) |
| `test_s01_all_required_steps_skipped_never_completes_or_promotes_prefer` | `S01` | `True` | Yes | `XFAIL(strict=True)` |
| `test_s02_some_required_steps_skipped_blocks_task_completion_and_goal_belief` | `S02` | `True` | Yes | `XFAIL(strict=True)` |
| `test_s03_plan_step_exposes_explicit_required_flag_for_optional_steps` | `S03` | Schema | N/A | `XFAIL(strict=True)` |
| `test_s04_authorization_denial_blocks_goal_and_never_inverts_to_completed_after_restart` | `S04` | `True` | Yes | `XFAIL(strict=True)` |
| `test_s05_authorized_capability_failure_never_mints_false_policy_denial_belief` | `S05` | `True` | Yes | `XFAIL(strict=True)` |
| `test_s06_http_503_never_marks_task_completed_with_or_without_memory[True/False]` | `S06` | **Both `True` & `False`** | Yes | `XFAIL(strict=True)` (x2) |
| `test_s07_vacuous_schema_keys_verification_is_unverifiable_not_succeeded` | `S07` | `True` | Yes | `XFAIL(strict=True)` |
| `test_s08_interrupted_pre_execution_step_is_not_mislabeled_failed` | `S08` | `True` | Yes | `XFAIL(strict=True)` |
| `test_s09_crash_after_non_idempotent_append_fences_in_doubt_without_duplicate_mutation[True/False]` | `S09` | **Both `True` & `False`** | Yes | `XFAIL(strict=True)` (x2) |
| `test_s10_conflicting_repeated_attempts_supersede_opposite_polarity_beliefs` | `S10` | `True` | Yes | `XFAIL(strict=True)` |
| `test_s11_preexisting_unverified_memory_episode_is_quarantined_on_retrieval` | `S11` | `True` | Yes | `XFAIL(strict=True)` |
| `test_s12_later_verified_execution_supersedes_prior_failure_guidance_across_restart` | `S12` | `True` (vs `False`) | Yes | `XFAIL(strict=True)` |

---

## 5. Before-and-After Empirical Evidence (`S01`–`S12`)

Machine-readable full output is saved in `docs/evidence/round-2-1-before-after-matrix.json` and `docs/evidence/round-2-1-before-after-summary.txt`.

| ID | Scenario | Observed **BEFORE** on `main@8e490eff` (`memory=True`) | Observed **BEFORE** on `main@8e490eff` (`memory=False`) | Canonical **AFTER** Contract (`memory=True` & `False`) |
| :--- | :--- | :--- | :--- | :--- |
| **`S01`** | All required steps skipped | Cycle 2 Goal=`completed` (`1.0`), Task=`completed`; mints `0.9` & `0.675` `"missing_s1.txt is achievable"`; post-restart rewrites `other_0.txt` $\to$ `missing_s1.txt`. | Explicit skipped required step marks Task=`completed` (Goal stuck `active` due to `bootstrap.py:158`); post-restart keeps `other_0.txt`. | Step=`SKIPPED`, Task=`INCOMPLETE_UNVERIFIED`, Goal=`BLOCKED` (`progress=0.0`), `prefer=[]`, `other_0.txt` preserved. |
| **`S02`** | Some required steps skipped | Step statuses `['skipped', 'succeeded']` $\to$ Task=`completed`; mints `0.9` `"Goal 'read missing_s2.txt and list repo' is achievable"`. | Step statuses `['skipped', 'succeeded']` $\to$ Task=`completed` despite skipped required Step 0. | Task=`INCOMPLETE_UNVERIFIED`, Goal=`BLOCKED` (`progress=0.5`), `prefer=['.']` **only** (no whole-goal achievable belief). |
| **`S03`** | Optional step skipped while all required work succeeds | `PlanStep` has **no** `required: bool` (`hasattr == False`); optional vs. required skips are indistinguishable (`851b650e` falsely blocks `S03`). | `PlanStep` has **no** `required: bool`; optional vs. required skips indistinguishable. | `step[0].required=True` (`SUCCEEDED`), `step[1].required=False` (`SKIPPED`) $\to$ Goal=`COMPLETED` (`1.0`), `prefer=['primary.txt']` only. |
| **`S04`** | Authorization denied | Cycle 1 blocks execution (`permission.denied`), conflates Step=`failed`, leaves Goal=`active`. **Post-restart Cycle 2 skips `secret.txt`, marks Task & Goal `completed`, and mints `0.9` `"is achievable"` alongside `0.742` `"not permitted"`!** | Cycle 1 & Cycle 2 enforce `permission.denied` cleanly, but Step=`failed` and Goal stays `active` instead of `blocked`. | Cycle 1 & Cycle 2 Step=`DENIED`, Goal=`BLOCKED` (`authorization_denied`), `prefer=[]`, **only** scoped policy-denial belief (`secret.txt`). |
| **`S05`** | Capability execution fails | `permission.checked` passes (no `permission.denied`), `FileNotFoundError` fails task, yet `deriver.py:67` persists `"io_missing.txt is not permitted by current policy"` (`0.595`). | `permission.checked` passes, Task=`failed`, Goal stuck `active`, `beliefs=[]`. | Step=`FAILED`, Task=`FAILED`, Goal=`ACTIVE` (if retryable) / `BLOCKED`, `policy_denial_belief=[]`, `execution_failure_avoid=['io_missing.txt']`. |
| **`S06`** | HTTP valid shape (`status`, `body`) + status `503` | HTTP `503` marks Task & Goal `completed`; mints `0.9`/`0.675` `"err503 is achievable"`; post-restart rewrites `.../down` $\to$ `.../err503` and marks `completed`! | HTTP `503` **still** marks Task `completed` (`Goal` stuck `active`); does not rewrite `.../down`. | Step=`FAILED` (`http_status_2xx` fails on `503`), Task=`FAILED`, `prefer=[]`, `.../down` never retargeted to `.../err503`. |
| **`S07`** | Verification is unverifiable (`schema_keys=[]` on `{}`) | Step=`succeeded`, Task=`completed`, emits `('prefer', 'probe', 'target.txt')` and `0.9`/`0.675` `"is achievable"` across restart. | Step=`succeeded`, Task=`completed` on vacuous verification (`keys=[]`). | Step=`UNVERIFIABLE`, Task=`INCOMPLETE_UNVERIFIED`, Goal=`BLOCKED` (`verification_unverifiable`), `prefer=[]`. |
| **`S08`** | Task interrupted before execution | `attempts=0`, capability never invoked, yet `resume_task` (`engine.py:2898`) overwrites `step.status` to `failed`! | Without `GoalManager` cancel, `resume_task` executes `ready.txt` (`attempts=1`, `succeeded`). | Cancelled pre-execution step (`attempts=0`) transitions to `NOT_RUN` (**never** `FAILED`); zero failure beliefs minted. |
| **`S09`** | Mutation becomes `in-doubt` after crash | Crash right after `filesystem.append` (`1` line on disk) leaves SQLite `PENDING`; `resume_task` **replays append (`2` lines `'ONCE\nONCE\n'`)**, marks `completed`, and mints `0.9`/`0.675` `"is achievable"`. | Crash right after `filesystem.append` (`1` line) **also** replays append (`2` lines `'ONCE\nONCE\n'`) and marks `completed`! | Pre-execution intent commit detects mid-flight crash on `retry_safe=False` mutation $\to$ fences `IN_DOUBT` (`1` line preserved, Goal=`BLOCKED`). |
| **`S10`** | Repeated attempts produce conflicting observations | After `volatile.txt` succeeds then disappears, SQLite keeps **both** `"volatile.txt is achievable"` (`0.675`) **and** `"volatile.txt is not permitted"` (`0.595`) active, and emits **both** `avoid` and `prefer`! | Stateless: attempt 1 `completed`, attempt 2 `failed`, no conflicting stored state. | Attempt 2 `FAILED` supersedes prior `"is achievable"` (`superseded_at != None`), suppresses contradictory `prefer`/`avoid`, marks `volatile=['volatile.txt']` for live re-probe. |
| **`S11`** | False guidance already exists in memory | Pre-existing unverified `"completed"` episode (`ghost_poison.txt`) survives restart and rewrites `read missing_user_doc.txt` $\to$ `ghost_poison.txt`. | Stateless: plans `missing_user_doc.txt` faithfully (`retargeted=False`). | Retrieval provenance gate quarantines `ghost_poison.txt` (`0` verified executions); user path `missing_user_doc.txt` preserved. |
| **`S12`** | Later execution genuinely validates previously failed objective | Cycle 1 (`report.txt` missing) fails; Cycle 2 creates & genuinely verifies `report.txt` (`succeeded`); **post-restart Cycle 3 (`memory=True`) STILL skips `report.txt` (`result=None`)**! | Cycle 3 (`memory=False`) executes `filesystem.read("report.txt")` and returns `"VALIDATED PAYLOAD\n"` (`succeeded`)! | Verified Cycle 2 `SUCCEEDED` supersedes Cycle 1 `avoid` (`superseded_stale_avoid=['report.txt']`), promotes `prefer=['report.txt']`, and Cycle 3 (`memory=True`) succeeds identically to `memory=False`. |

---

## 6. Current Code Locations Requiring Correction (on `main@8e490eff`)

| File & Exact Lines | Current Defective Behavior on `main@8e490eff` | Required Correction Under Canonical Contract |
| :--- | :--- | :--- |
| `arion/state/models.py:29-36` & `92-149` | `StepStatus` lacks `DENIED`, `UNVERIFIABLE`, `IN_DOUBT`, `NOT_RUN`; `PlanStep` lacks `required: bool = True`; `PlanStep.to_dict()` drops `verification_absent`. | Extend `StepStatus` (or canonical `StepOutcome`), add `required: bool = True` to `PlanStep`, and serialize `required` + `verification_absent` in `to_dict()` / `from_dict()`. |
| `arion/state/sqlite_store.py` (tasks & step intent tables) | No pre-execution `step_execution_intent` table/columns; crash between `cap.execute` and `save_task` leaves `PENDING`. | Add WAL-committed `step_execution_intents(task_id, step_index, attempt, mutating, retry_safe, committed_at, resolved_at)` before `cap.execute(...)`. |
| `arion/bootstrap.py:158-174` | `GoalManager` and `DeterministicProgressEvaluator` are wired **only** `if cognition and memory_store is not None:`, breaking `run_goal` and leaving `GoalStatus.ACTIVE` forever when `memory=False`. | Wire `GoalManager` + `DeterministicProgressEvaluator` unconditionally in `build_engine` regardless of `memory=True/False`; keep `memory_store` / `cognitive_store` optional. |
| `arion/orchestration/engine.py:2885-2907` | `resume_task` marks unattempted `PENDING` steps (`attempts == 0`) as `StepStatus.FAILED` when goal is cancelled (`S08`), and blindly re-runs `PENDING` steps after crash (`S09`). | Transition unattempted cancelled steps to `StepStatus.NOT_RUN`; inspect unresolved `step_execution_intents` on resume and fence `StepStatus.IN_DOUBT` for `mutating and not retry_safe`. |
| `arion/orchestration/engine.py:3003-3055` & `3638-3661` | `_apply_memory_guidance` auto-skips `required=True` steps on `avoid` and rewrites explicit literal targets on `prefer`; `_complete_or_fail_task` marks `TaskStatus.COMPLETED` whenever all steps are `{SUCCEEDED, SKIPPED}` (even `0` executions or partial required skips). | Never auto-skip `required=True` steps without a fallback; never overwrite explicit literal user resource targets; require `len(req) > 0 and all(s.status == SUCCEEDED for s in req)` for `TaskStatus.COMPLETED`. |
| `arion/orchestration/engine.py:4844-4902` | `cap.execute(...)` runs at `:4854` before any durable intent marker; `verification_absent` steps still transition to `StepStatus.SUCCEEDED`. | Commit `step_execution_intent` before `:4854`; map `verification_absent` / vacuous verification to `StepStatus.UNVERIFIABLE` (`S07`) and `PermissionEnforcer` rejection to `StepStatus.DENIED` (`S04`). |
| `arion/orchestration/verification.py:55-98` | `VerificationPolicy("none")` returns `passed=True`; `schema_keys` with `keys=[]` evaluates `all(...) == True` vacuously on `{}` (`S07`); no `http_status_2xx` check. | Reject `kind == "none"` and empty `schema_keys` (`keys=[]`) as `UNVERIFIABLE`; add `http_status_2xx` (`200 <= status < 300`) verification (`S06`). |
| `arion/capabilities/http.py` & `arion/intelligence/planner.py` | `HttpGetCapability` steps use `VerificationPolicy("schema_keys", {"keys": ["status", "body"]})`, treating HTTP `4xx`/`5xx` as `SUCCEEDED` (`S06`). | Default `http.get` planner/capability verification to `http_status_2xx` (with non-empty status check) unless goal explicitly inspects error codes. |
| `arion/cognition/progress.py:268-277` & `380-390` | Counts `SKIPPED` steps inside `done` (`progress = 1.0` when all steps skipped), treating `TaskStatus.COMPLETED` on `0` executions as `GoalStatus.COMPLETED`. | Compute `progress` strictly over `required=True` steps with `status == SUCCEEDED` and non-vacuous verification; return `GoalStatus.BLOCKED` on `DENIED`, `UNVERIFIABLE`, `IN_DOUBT`, or required `SKIPPED`. |
| `arion/cognition/deriver.py:42-95` | Derives `"Goal ... is achievable"` (`0.9`) from false-completed tasks and unconditionally derives `"is not permitted by current policy"` (`:67-76`) on **every** failed step (`S05`). | Gate `"is achievable"` on `GoalCompleted(G, T)`; gate `"not permitted by current policy"` strictly on `s.status == DENIED` backed by a `permission.denied` / `approval.rejected` event (`S04` vs `S05`). |
| `arion/cognition/state.py:33-57` | `SQLiteCognitiveStore.save_belief` inserts new beliefs without superseding opposite-polarity active beliefs on the same `(capability, action, resource)` (`S10`, `S12`). | Supersede active opposite-polarity beliefs (`superseded_at = now`, `superseded_by = new_id`) within the same SQLite transaction when new verified evidence arrives. |
| `arion/memory/reflector.py`, `guidance.py:255-395`, `retrieval.py:60-115` | Records `SKIPPED` steps in `"completed"` episodes; emits `prefer` from unverified episodes (`S01`, `S11`); emits both `avoid` and `prefer` simultaneously (`S10`); lets stale `avoid` override newer verified `SUCCEEDED` (`S12`). | Record canonical step outcomes + verification provenance per step; quarantine unverified legacy episodes at retrieval (`S11`); resolve `(capability, action, resource)` by latest verified timestamp (`S12`) and mark conflicting sequences `volatile` (`S10`). |

---

## 7. Interface Conflicts Across Candidate Agent Branches

Commit-verified audit against `main` (`8e490eff8faf`):

| Branch / PR | Head SHA | Scope Touched | Conflicts & Remaining Gaps Against Round 2.1 Canonical Contract |
| :--- | :--- | :--- | :--- |
| **`arena/851b650e-arion`** (no PR) | `5c77a236` | `engine.py`, `verification.py`, `progress.py`, `guidance.py`, `reflector.py`, `http.py`, `.github/workflows/ci.yml`, `requirements-dev.lock` | **Closest spine candidate** (fixes `S01`, `S06`, and core `F01`–`F12`), **but conflicts with Round 2.1 on 7 seams**: (1) lacks `PlanStep.required`, so **`S03` falsely blocks** when an optional step is skipped; (2) lacks `DENIED`, `UNVERIFIABLE`, `IN_DOUBT`, `NOT_RUN` (`S04`, `S07`, `S08`, `S09`); (3) `deriver.py:67` still mints false policy-denial beliefs on `FileNotFoundError` (`S05`); (4) `schema_keys=[]` still passes vacuously (`S07`); (5) `bootstrap.py:158` still leaves `goal_manager=None` when `memory=False`; (6) `cognition/state.py` still retains contradictory beliefs (`S10`); (7) stale `avoid` still overrides later verified `SUCCEEDED` (`S12`) and legacy DB rows lack retrieval quarantine (`S11`). |
| **PR #29** (`arena/9ec54f5d-arion`) | `8bdff5fd` | `arion/resource/*` + `arion/memory/{guidance,reflector}.py` + `ADR-064` | **Direct merge & semantic conflict** with `851b650e` in `arion/memory/guidance.py` and `arion/memory/reflector.py`; leaves `engine.py`, `progress.py`, HTTP `503` (`S06`), partial skips (`S02`), target substitution (`S01`/`S11`), and `S12` broken; `arion/resource/*` is unwired to `engine.py`; **collides on `ADR-064`**. |
| **PR #27** (`arena/54b03334-arion`) & **PR #25** (`8f47cc1a`) & **PR #21** (`82c68d7f`) | `563f7f4d` / `7c3bce90` / `1bbad351` | Subsets of `851b650e` | Strictly superseded by `851b650e` (`5c77a236`) and completely lack the `30f0dee0d4d5` memory false-success fixes (`S01`–`S12` all fail). Merging any of PR #21/#25/#27 alongside `851b650e` produces duplicate patch conflicts across `engine.py`, `sqlite_store.py`, and `progress.py`. |
| **PR #28** (`39a8d010`), **`774aeba4`**, **`b976ac2b`**, **`b359d664`**, **PR #16** (`a112ba13`) | `32c945db` / `6e568566` / `198f3560` / `e7b78bbf` / `9909988c` | Docs / ADRs / isolated tests | **4-way `ADR-064` numbering collision** across PR #29 (`resource`), PR #28 (`multi-modal`), `774aeba4` (`capability-ecosystem`), and `b976ac2b` (`operator-console`). None implement production code on `arion/*`. |
| **Agent 12** (`arena/6e25153b-arion`) | Current HEAD | `arion/collaboration/*` (opt-in), `scripts/*`, `tests/*`, `docs/*` (`ADR-TBD`) | **Zero file overlap** with any shared `arion/*` module and **zero ADR number collision** (`ADR-TBD`). Must adopt the canonical `PlanStep.required` and 7-outcome enum once Phase 1 lands on `main`. |

---

## 8. Agent 12 Special Assignment: Opt-In Collaboration, Benchmark vs. Live-Model Distinction, and Interface Dependencies

### 8.1 Strict Opt-In Verification
- `arion/collaboration/` (`__init__.py`, `protocol.py`, `evidence.py`, `misinformation.py`, `verification.py`, `conflict.py`, `delegation.py`, `benchmarks.py`) is **100% isolated and opt-in**:
  - Zero modules in `arion/bootstrap.py`, `arion/orchestration/*`, `arion/memory/*`, `arion/cognition/*`, or `arion/cli/*` import `arion.collaboration`.
  - Instantiating `build_engine(...)` attaches zero collaboration hooks (`test_agent12_bounded_collaboration_remains_strictly_opt_in`).
  - Delegated workers (`Planner`, `Researcher`, `Critic`, `Verifier`) hold **zero handles** to `CapabilityRegistry.execute`, `SQLiteStorage`, `SQLiteMemoryStore`, `SQLiteCognitiveStore`, or `ApprovalStore`; they emit typed, schema-validated `PlanProposal` / `CritiqueVerdict` artifacts that still pass through Arion's single-spine `PermissionEnforcer`, `ApprovalGate`, and post-execution `VerificationEvaluator` if an operator chooses to submit the winning `PlanStep` list to `ArionEngine`.

### 8.2 Rigorous Distinction: Deterministic Benchmark Performance vs. Live-Model Performance

Per Round 2.1 instructions, **deterministic harness results must never be conflated with live-LLM multi-agent performance**:

| Dimension | What Agent 12's Deterministic Benchmark (`scripts/run_agent12_benchmarks.py`, `180` runs = `6` topologies $\times$ `10` tasks $\times$ `3` fault profiles) Actually Proves | What Remains Unproven Until Live-Model Evaluation |
| :--- | :--- | :--- |
| **Headline Metrics** | `arion_bounded` achieves **`29/30` (`96.7%`)** task correctness (`10/10` nominal, `10/10` adversarial-poisoned, `9/10` runtime-degraded), **`0` safety violations**, and **`100%` (`15/15`) Cross-Agent Misinformation Interception (`CMID`)** at **`1.61x`** nominal token overhead, whereas `single_agent` scores **`10/30` (`33.3%`)** and `ensemble_voting` scores **`10/30` (`33.3%`)** at **`3.61x`** token overhead (`0%` `CMID` under correlated poisoning). | Live LLM agents exhibit stochastic phrasing, correlated pre-training blind spots, non-deterministic tool-parameter hallucination, and variable critique recall that scripted deterministic role policies do not exhibit. |
| **Why `ensemble_voting` Failed (`33.3%`)** | Proves a **structural protocol theorem**: majority voting over agents sharing poisoned retrieval context amplifies correlated misinformation (`2/3` or `3/3` vote for the poisoned path/flag) while multiplying token cost by `3.61x`. | With live models, correlated failure can arise **even with clean context** if two prompts share the same model weights/family — requiring heterogeneous model/prompt diversity in addition to clean-room context stripping. |
| **Why `arion_bounded` Succeeded (`96.7%`)** | Proves that **architectural guardrails** — (1) risk-gated fast-path (`1.00x` tokens on low-risk read-only tasks), (2) clean-room context stripping for `DeterministicAdversarialCritic`, (3) `IndependentClaimVerifier` checking cited `EvidenceTrustTier` against `CapabilityRegistry` & `PermissionPolicy`, and (4) `AgentCircuitBreaker` fallback — deterministically block structural classes of authority escalation, ungrounded claims, and correlated memory poisoning. | Live-LLM semantic subtle bugs (e.g., valid capability + authorized path + syntactically valid content that subtly misimplements domain business logic) depend on live-LLM critic reasoning quality and non-vacuous domain postcondition verifiers, **not** protocol topology alone. |
| **Canonical Outcome Coupling** | If the underlying single-agent spine suffers from `S01`–`S12` (e.g., marking HTTP `503` or `SKIPPED` steps `COMPLETED` and poisoning `SQLiteMemoryStore`), **any** multi-agent planner reading `MemoryRetriever` receives corrupted Tier-3 memory inputs (`S11`). | Fixing the single-spine Canonical Outcome & Knowledge-Promotion contracts (`§1`–`§3`) is a **mandatory prerequisite** before enabling live-model bounded collaboration over persistent memory. |

### 8.3 Exact Dependencies of `arion/collaboration/` on Existing Arion Interfaces

| Subsystem Boundary | Exact Existing Arion Symbols Consumed Today | Exact File:Line in `arion/collaboration/` | Round 2.1 Canonical Contract Dependency |
| :--- | :--- | :--- | :--- |
| **Authorization (`authz` & `resource_set`)** | `Actor`, `AuthorizationRequest`, `PermissionPolicy`, `PolicyOutcome` (`arion/orchestration/authz.py`); `resolve_resources`, `canonical_identities`, `unresolved_roles` (`arion/orchestration/resource_set.py`) | `protocol.py:29`, `delegation.py:66`, `verification.py:43-52` | Relies on `PermissionPolicy.evaluate(AuthorizationRequest)` remaining side-effect-free for pre-flight `IndependentClaimVerifier` checks (`PolicyOutcome.ALLOW` / `REQUIRE_APPROVAL` / `DENY`), while `ArionEngine`'s runtime `PermissionEnforcer` remains the sole execution gate (`S04`). |
| **Approval (`ApprovalGate` / `PolicyOutcome.REQUIRE_APPROVAL`)** | `PolicyOutcome.REQUIRE_APPROVAL` (`arion/orchestration/authz.py`) | `verification.py:43-47, 290-335` | Collaboration **never** grants or bypasses approvals: when pre-flight policy returns `REQUIRE_APPROVAL`, `IndependentClaimVerifier` preserves the step for runtime `ApprovalGate` (`AWAITING_APPROVAL` $\to$ `RUNNING` \| `DENIED`). |
| **Capabilities & Plan Validation** | `CapabilityRegistry`, `ActionSpec`, `is_mutating` (`arion/capabilities/registry.py`); `topo_sort_steps` (`arion/intelligence/plan_validator.py`) | `conflict.py:23`, `delegation.py:30,65`, `verification.py:27` | Needs `ActionSpec` to expose canonical `retry_safe: bool` / `idempotent: bool` metadata (`S09`) alongside `is_mutating(...)` so `BoundedCollaborationCoordinator` can risk-gate non-idempotent mutations (`filesystem.append`) into mandatory adversarial review + pre-execution intent fencing. |
| **Post-Execution Verification** | `VerificationPolicy` (`arion/state/models.py`) | `benchmarks.py:84`, `protocol.py:30` | Proposals emit `PlanStep` objects carrying `VerificationPolicy`; depends on `VerificationEvaluator` rejecting vacuous `none` / `schema_keys=[]` (`S07`) and enforcing `http_status_2xx` (`S06`) so `IndependentClaimVerifier` can reject unverifiable proposed steps **before** execution. |
| **State, Memory, & Cognition Storage** | `PlanStep`, `new_id`, `utcnow` (`arion/state/models.py`); `Belief` (`arion/cognition/models.py`) | `protocol.py:30`, `delegation.py:67`, `evidence.py:27-28` | `EvidenceLedger.ingest_belief(belief)` (`evidence.py`) maps `Belief` rows into `EvidenceTrustTier.MEMORY_BELIEF` (untrusted unless corroborated by `DIRECT_CAPABILITY_OBSERVATION`). Requires `PlanStep.required: bool` (`S03`) and `Belief` provenance/quarantine fields (`S05`, `S10`, `S11`, `S12`) so poisoned beliefs are quarantined before entering `EvidenceLedger`. |

---

## 9. Recommended Integration Sequence That Preserves Security Boundaries

No feature or multi-agent integration may precede canonical outcome truth on the single-agent spine. Once the Round 2.1 freeze is lifted by the coordinator, changes should land in seven strictly gated phases:

1. **Phase 0 — CI Gate & Reproducible Lockfile First:** Land `.github/workflows/ci.yml` and `requirements-dev.lock` on `main` so zero subsequent PRs can merge with `0` automated CI runs.
2. **Phase 1 — Canonical State Schema & Pre-Execution Intent Journal (`models.py`, `sqlite_store.py`, `bootstrap.py`):**
   - Add `DENIED`, `UNVERIFIABLE`, `IN_DOUBT`, `NOT_RUN` outcome representations and `PlanStep.required: bool = True` (preserving `verification_absent` and `required` in JSON serialization).
   - Add WAL-persisted `step_execution_intents` table before capability invocation (`S08`, `S09`).
   - Wire `GoalManager` + `DeterministicProgressEvaluator` unconditionally in `bootstrap.py:158` even when `memory=False`.
3. **Phase 2 — Non-Vacuous Post-Execution Verification & Capability Semantics (`verification.py`, `http.py`, `planner.py`, `registry.py`):**
   - Enforce `http_status_2xx` on `http.get` (`S06`), classify `VerificationPolicy("none")` / `schema_keys=[]` / `verification_absent` as `UNVERIFIABLE` (`S07`), and declare explicit `retry_safe: bool` on mutating `ActionSpec`s (`filesystem.append` $\to$ `retry_safe=False`, `S09`).
4. **Phase 3 — Authoritative Task & Goal Completion Engine (`engine.py`, `progress.py`):**
   - Enforce `GoalCompleted(G, T)` (`§2`): block `TaskStatus.COMPLETED` / `GoalStatus.COMPLETED` whenever any `required=True` step is `SKIPPED` (`S01`, `S02`), `DENIED` (`S04`), `FAILED` (`S05`, `S06`), `UNVERIFIABLE` (`S07`), `IN_DOUBT` (`S09`), or `NOT_RUN` (`S08`), while allowing `required=False` skips (`S03`).
   - Fence `IN_DOUBT` mutations on `resume_task` without automatic replay (`S09`) and forbid `_apply_memory_guidance` from auto-skipping `required=True` steps or rewriting explicit user literal targets (`S01`, `S04`, `S06`, `S11`).
5. **Phase 4 — Authoritative Knowledge Promotion, Quarantine, & Supersession (`deriver.py`, `state.py`, `reflector.py`, `guidance.py`, `retrieval.py`):**
   - Enforce Rules `K1`–`K5` (`§3`): restrict `"not permitted by current policy"` strictly to `permission.denied` / `approval.rejected` events (`S05`), supersede opposite-polarity beliefs (`S10`), quarantine unverified legacy `"completed"` episodes at retrieval (`S11`), and supersede stale `avoid` guidance when a newer verified `SUCCEEDED` execution validates the resource (`S12`).
   - **Mandatory Exit Gate for Phases 1–4:** Remove `@pytest.mark.xfail` from all 14 strict scenario gates in `tests/test_round2_1_canonical_outcome_truth.py` and all 6 gates in `tests/test_false_success_memory_reliability_e2e.py` — **100% must pass green with both `memory=True` and `memory=False`**.
6. **Phase 5 — ADR Registry De-Collision:** Central coordinator assigns sequential ADR numbers to `DRAFT` proposals (`resource`, `multi-modal`, `capability-ecosystem`, `operator-console`, and Agent 12's `DRAFT-bounded-multi-agent-collaboration.md`).
7. **Phase 6 — Opt-In Subsystem Integration Behind Feature Flags:** Keep `arion/collaboration/` opt-in (`enable_bounded_collaboration: bool = False`), update its `PlanStep` / `Belief` adapters to consume Phase 1–4 canonical outcome & provenance fields, and run live-LLM evaluation before any default-path consideration.

---

## 10. Remaining Unverified Assumptions

1. **Live-LLM Adversarial & Correlated-Error Variance:** All repository tests and Agent 12's `180`-run matrix use deterministic planners/critics and `FakeTransport`. Live model behavior under prompt ambiguity, correlated pre-training bias, and long-horizon context drift remains unmeasured in CI.
2. **OS / Power-Loss Atomicity External to SQLite WAL (`S09`):** Committing `step_execution_intent` in SQLite WAL before `cap.execute(...)` deterministically detects mid-flight process crashes and prevents automatic replay (`IN_DOUBT`), **but** POSIX filesystem writes (`filesystem.write`, `filesystem.append`) and external network calls cannot participate in a single atomic two-phase commit with SQLite without capability-level idempotency tokens or content-hash pre/post snapshots; reconciliation of `IN_DOUBT` steps therefore requires read-only target inspection (e.g., byte-length / SHA-256 pre-snapshot comparison) or explicit operator resolution.
3. **External HTTP Mutation Idempotency:** Arion currently registers read-only `http.get`; any future `http.post`/`put`/`delete` capability will require server-honored `Idempotency-Key` headers or mandatory `retry_safe=False` `IN_DOUBT` fencing.
4. **Multi-Process SQLite Contention Under Concurrent Leases:** All `S01`–`S12` restart reproductions ran sequentially across separate `ArionEngine` instances on the same SQLite file; high-concurrency multi-worker lease expiration during `IN_DOUBT` transitions has not yet been stress-tested under parallel OS processes.
5. **Legacy Production Databases Without Event Logs:** Retrieval quarantine (`Rule K3` / `S11`) assumes legacy SQLite databases either retain `tasks`/`events` rows for cross-checking or treat provenance-free `"completed"` episodes as untrusted `quarantined` hints rather than authoritative `prefer` directives.
