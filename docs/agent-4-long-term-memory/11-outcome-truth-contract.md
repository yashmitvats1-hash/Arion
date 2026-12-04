# 11 — Canonical Outcome-Truth Contract (PROPOSED — not implemented)

**Status:** proposal only. Round-2.1 integration freeze: no production code is
changed by this document, no branch is merged, no ADR number is assigned
(registry-pending; see `README.md` status note).
**Author:** Agent-4 (long-term memory), round 2.1, 2026-12-04.
**Baseline:** `main@8e490ef` · working branch `arena/774aeba4-arion@6e56856`.
**Independent verification target:** PR #30 head `5c77a23` (code `30f0dee`),
branch `arena/851b650e-arion` — the in-flight remediation candidate. Evidence
transcript: `docs/agent_reports/AGENT4_ROUND_2_1_OUTCOME_TRUTH.md`.

This document is the single canonical definition of outcome truth for Arion.
Every learning/self-improvement workstream (LTM v2 package `01`–`10`, the
PR #30 remediation, `CONTINUOUS_LEARNING_DESIGN.md`, PR #28's
`docs/self-improvement/`) expresses outcome-truth requirements as amendments
to THIS document — no parallel vocabularies.

---

## 1. Canonical outcome definitions

Arion must know the difference between **what it attempted**, **what it
accomplished**, **what it verified**, and **what it learned**. Four levels
carry outcome truth: Step, Task, Goal, Episode (memory). Knowledge items
(beliefs/guidance) inherit their warrant from Episode truth (§3).

### 1.1 Step outcomes — closed vocabulary (7 states)

| State | Definition | Evidence required |
| --- | --- | --- |
| `NOT_RUN` | Never dispatched (plan exists; step pending at interruption). | plan + absence of dispatch event |
| `SUCCEEDED` | Executed AND an **enforced** verification policy passed at runtime. | `capability.executed` + `verification.passed` events |
| `UNVERIFIABLE` | Executed, returned a result, but no enforced verification passed (no policy, or policy could not confirm the outcome). | step result without a passed verification |
| `SKIPPED` | Deliberately not executed. Sub-kinds: **required-skip** (default) vs **optional-skip** (explicit marker only). | skip provenance (guidance/policy decision) |
| `DENIED` | An authorization decision refused the action BEFORE execution. | `permission.denied` / `approval.denied` event with policy reason |
| `FAILED` | Executed and errored, or executed and verification FAILED. Carries a typed cause: `execution` \| `provider_unavailable` \| `timeout` \| `malformed_result` \| `verification_failed` \| `schema`. | error/verification event + typed category |
| `IN_DOUBT` | A mutation was dispatched; its outcome is unknown (crash in the side-effect/persistence window). Fenced by recovery; never auto-repeated. | durable recovery record (open) |

**Required vs optional.** The state model has NO required/optional marker
(`PlanStep` fields verified 2026-12-04: `action, attempts, capability,
depends_on, error, guidance, index, intent, max_attempts, params, result,
scope, skipped_reason, status, verification, verification_absent`). Contract:
an explicit optionality field (serialized; fail-closed default) distinguishing
an unacceptable required-skip from an acceptable optional-skip. Until it
exists, EVERY skip is treated as required-skip (fail closed).

*Naming decision point (round 2.2 reconciliation):* this contract originally
proposed `required: bool = True`; PR #30's C03 gate
(`tests/test_round21_outcome_truth.py`, `R21-C03-optional-step`) encodes
`optional=True`. The two are logically equivalent (default = required,
fail-closed). **Recommendation: adopt `optional: bool = False`** — it is
purely additive for existing serialized rows (old rows deserialize with
`optional=False` = required), and one of the two candidate gate suites
already references the name. The coordinator picks ONE; both gate suites
(`test_gate_optional_step_skipped_with_required_verified` here, `R21-C03`
there) flip to green only when the chosen field AND the completion semantics
land together.

**Hard rules.**
- `UNVERIFIABLE` never becomes `SUCCEEDED` by inference, retry-count, or
  model claim. Only a later enforced verification may upgrade it.
- `SKIPPED` work was never done. A required-skip can never satisfy a
  completion predicate (§2), regardless of how "handled" the engine counts it.
- `DENIED` is a policy decision, not an error. It must be recorded as a
  denial (episode `denials`, not `failures`-as-primary) and must be
  re-evaluated when the policy that produced it changes.
- `IN_DOUBT` is never reported as safely completed and never automatically
  repeated for non-idempotent operations. Resolution requires authoritative
  post-execution verification or explicit operator recovery handling
  (`RecoveryStatus.REQUIRED → ACKNOWLEDGED`).

### 1.2 Task terminal states

- `COMPLETED` — **all required steps `SUCCEEDED` with enforced verification
  passed.** A task whose required work was skipped/unverifiable is NOT
  completed (PR #30 keeps such tasks terminal-`COMPLETED` with the goal
  `BLOCKED`; this contract rejects the task-level split: every consumer of
  `task.status` — catch-up learning, schedulers, CLI, future reviewers —
  otherwise receives a false signal. Correct terminal: `BLOCKED` with a
  typed `work_skipped` blocker, or `FAILED`).
- `FAILED` — a required step ended `FAILED`/`DENIED` and no recovery path
  remains.
- `BLOCKED` (proposed addition) — required work not performed (skip/denial/
  open recovery); carries typed blockers (PR #30's `work_skipped` blocker at
  goal level is the reference implementation; this contract requires it at
  BOTH levels).
- `IN_DOUBT_FENCED` — expressed via the recovery fence: task fails closed
  (`_fence_task_on_open_recovery`), never completes, never auto-retries.

### 1.3 Episode outcomes (memory level) — ADOPT PR #30's mapping

`episode_outcome_for` (PR #30 `arion/memory/lifecycle.py:46`) is adopted
verbatim as the canonical task→episode mapping:

| Task + evidence | Episode outcome |
| --- | --- |
| denials present AND task FAILED | `denied` |
| COMPLETED, no skipped/unverifiable steps, mid-execution resume | `recovered` |
| COMPLETED, no skipped/unverifiable steps | `completed` |
| COMPLETED **with** skipped or unverifiable steps | `failed` (typed categories `skipped_work` / `unverified`) |
| anything else | `failed` |

This closes baseline Path A (memory recording skipped/unverified work as
success). Independently verified on PR #30 head: all-skipped run yields
`outcome=failed`, `verification.skipped=[0]`, empty guidance, and the honest
belief "Goal … was not achieved: the task ended with skipped_work work."

### 1.4 Transition rules (evidence-driven, never model-asserted)

1. Step transitions are made ONLY by the engine from audit events
   (dispatch, execution result, verification, authorization, recovery).
   A model/planner output may propose `PENDING` or `SKIPPED` (+provenance);
   forged execution states are normalized back to `PENDING` (ADR-025 Phase H)
   — unchanged by this contract.
2. `UNVERIFIABLE → SUCCEEDED` only via a later enforced verification pass.
3. `IN_DOUBT → SUCCEEDED/FAILED` only via authoritative post-execution
   verification or operator recovery handling; never by timeout alone.
4. `DENIED` belief/knowledge carries the **policy fingerprint** that produced
   it and is re-evaluated on policy change (fixes "denial-derived avoid never
   expires" — PR #30 open item 6).
5. Knowledge transitions (promotion/quarantine/supersede/retract) follow §3
   and are append-only; history is never rewritten.

---

## 2. Goal-completion predicate (authoritative)

`GOAL_COMPLETED(g)` holds **iff all** of:

- **P1 — required-step satisfaction.** Every REQUIRED step of the final plan
  is `SUCCEEDED` (enforced verification passed). Optional steps are excluded
  from P1–P3 entirely: their state never gates completion, and an
  optional-skip is recorded honestly (`SKIPPED`-optional) but never counted
  as work accomplished.
- **P2 — authoritative post-execution verification.** For every
  outcome-relevant step, the verification is registry-declared (or
  policy-declared), enforced at runtime, and PASSED. `verification_absent` /
  `UNVERIFIABLE` ⇒ the goal is NOT completed. Verification must be
  status-aware for protocol capabilities (PR #30's `http_status_ok`
  [min 200, max 299] is the reference fix for F04: an HTTP 500 with a valid
  body shape is a failed fetch, not a verified success).
- **P3 — evidence the requested outcome occurred (intent coverage).** The
  FINAL plan is checked against the goal's intent, not the plan's own shape:
  each intent-bearing clause of the goal maps to ≥1 required `SUCCEEDED`
  step whose verification evidences that clause. Plan-relative completion
  ("every planned step succeeded") is necessary but NOT sufficient — a plan
  that silently dropped the user's requested work is still "100% complete".
  Substitution guard (PR #30): work the goal explicitly names is never
  substituted away (`substitution_refused`); this contract generalizes it to
  every planner and every transformation, owned at the
  planner/evaluator boundary (PR #30 open item §2.1).
- **P4 — no open in-doubt.** No open recovery record touches the goal
  (`_has_open_recovery`); in-doubt mutations block completion.
- **P5 — partial completion is typed.** Required-satisfied ∧ optional-
  unsatisfied ⇒ `PARTIAL` (terminal, typed) — never plain `COMPLETED`.
  Required-unsatisfied ⇒ `BLOCKED` (typed blockers) or `FAILED`.

**Explicitly NOT completion evidence** (round-2.2 list; each independently
reproduced against the baseline unless noted): a nonempty response; a
successful model call; a "handled" step; the lack of an exception; a
completion summary or model self-report; a successful API response alone
(status unchecked ⇒ `UNVERIFIABLE` at best, `SUCCEEDED` never);
`task.status == COMPLETED` when required steps were skipped (baseline
engine.py:2995–3011 counts SKIPPED as handled); prerequisite satisfaction by
SUCCEEDED-**or-SKIPPED** (baseline engine.py:4114; PR #30 head: same rule at
line 4613); a plan whose steps all succeeded but which never addressed the
goal. PR #30's C07 gates add a structural-verification variant: a policy
that checks nothing (empty `schema_keys` key list) or a structural-only
policy accepting an error-shaped observation (`{"error": …, "status": 404}`
passing `non_empty`) must NOT complete a goal — verification must establish
the required OUTCOME, not the response shape.

---

## 3. Knowledge-promotion predicate

### 3.1 Positive achievement knowledge

`prefer` guidance, "X is achievable" beliefs, success lessons, and any
knowledge that would make future planning MORE likely to act, require ALL:

- **E1** source episode `outcome == completed` — **and the outcome is
  RE-DERIVED from the evidence at promotion time** (step statuses +
  verification records + audit events), never trusted from the stored
  outcome field alone. Round-2.2 amendment: PR #30's C11 gate proves a
  legacy-format episode (stored pre-fix as `outcome=completed` with a
  `skipped` required step and no `verification["skipped"]` key) still
  yields `prefer` guidance on the fixed branch — a stored field must not be
  able to launder unexecuted work into positive knowledge. The same
  re-derivation rule applies to beliefs whose provenance cites such an
  episode (their poisoned-belief gate: provenance-bearing poison is not
  caught by an empty-provenance check).
- **E2** `verification.passed` non-empty and covering every step cited as
  evidence;
- **E3** evidence steps are `SUCCEEDED` — never `SKIPPED`, `UNVERIFIABLE`,
  `FAILED`, or `DENIED` (baseline violation: guidance.py completed-branch
  `_first_resource` unfiltered by step status; PR #30 fixed; gate tests pin);
- **E4** verification ENFORCED at runtime. Self-reported success (no policy /
  policy passed trivially, e.g. key-presence-only on a payload whose status
  field says 500) caps the item at informational: "unverified — re-verify
  before relying"; it never yields `prefer`;
- **E5** provenance cites `episode_id` + `reflection_id` + `guidance_id`
  (and verification event ids where available). **Empty provenance ⇒ the item
  is quarantined, never active, never planning-visible** (baseline violation:
  a belief with all-empty provenance lists persists at confidence 0.95 and
  survives restarts; gate test pins this on both trees).

### 3.2 Negative knowledge and the permission-belief firewall

- Failure knowledge (`avoid`, "fails") MAY be promoted from `FAILED`/
  `SKIPPED`/`UNVERIFIABLE` episodes, but must carry the **typed cause**
  (§1.1 taxonomy). "It failed" and "why it failed" are different knowledge.
- **A permission belief ("X is not permitted by current policy") may be
  derived ONLY from a genuine authorization decision** — a denial event with
  a policy reason. It may NEVER be derived from a generic exception, network
  failure, timeout, malformed result, or verification failure.
  Baseline violation (reproduced, and confirmed still open on PR #30 head —
  their open item 7): `cognition/deriver.py:71–77` emits the identical
  "not permitted by current policy" statement for EVERY `avoid`, so a
  timeout yields the same belief text (conf 0.595) as a real boundary denial
  (conf 0.742). The deriver's own docstring promises
  "avoid (failed) → fails (category)" but the code has no cause branch.
- Denial-derived knowledge records the **policy fingerprint/state** that
  produced the denial and is re-evaluated when that policy changes
  (a transient denial must not become a permanent property of the resource).

### 3.3 Confidence calibration

| Warrant | Confidence band | Label |
| --- | --- | --- |
| verified + enforced + independently corroborated | 0.8–1.0 | active |
| verified + enforced, single source | 0.6–0.8 | active |
| executed, unverified (E4 fail) | ≤ 0.5 | informational ("re-verify before relying") |
| contradictory pair pending resolution | × 0.3, retrieval-excluded | quarantined |
| self-reported success (model claim, no episode warrant) | never above the verified-failure evidence it contradicts | candidate |

Baseline miscalibration reproduced: unverified success derived
"achievable" at 0.675 + procedural "achievable" at 0.9; PR #30 closed the
promotion path (gate-verified), calibration bands above remain the contract
for future work.

### 3.4 Contradiction handling

- Same subject (capability, action, resource) with conflicting outcomes:
  **newer verified evidence supersedes stale unverified/failed guidance**
  (supersession recorded, reason + evidence cited; append-only).
- A stale `avoid` and a fresh verified `prefer` for the same resource
  co-existing as ACTIVE knowledge is a contract violation (reproduced on
  baseline AND PR #30 head — their open item 6: "denial-derived avoid never
  expires"; case 12: the next real run is SKIPPED and the goal BLOCKED even
  though the resource verifiably works — false pessimism with a false-
  success signature).
- Pending contradiction ⇒ reliability × 0.3 + retrieval-excluded until
  resolved (v2 spine `05-maintenance.md`; T2/T3 evidence never auto-
  supersedes T0/T1 — here a verified success IS T1-grade evidence against a
  stale avoid).
- Repeated attempts with conflicting observations (case 10) must produce a
  typed contradiction record, not two silently co-existing active beliefs.

### 3.5 Correction

- Corrections are append-only supersessions with **reason + evidence
  citation**. The `Belief` model already version/supersede correctly
  (`superseded_at`, unique active-revision index).
- **`supersede_belief` (cognition/store.py:221) has ZERO production callers**
  (verified on both trees: only definition + 2 test call sites). It must be
  wired to (a) contradiction detection (§3.4) and (b) an operator correction
  path. Until then there is no way to mark a belief false-without-
  replacement, and false knowledge is permanent (case 11: persists across
  restarts, surfaced to strategy selection).
- Retraction never deletes history; retracted/quarantined rows stay
  queryable with status (v2 P11: no auto-DELETE).

### 3.6 Firewall (invariant, unchanged)

Memory and cognition are **informational, never an authorization input**
(ADR-009/012/013; v2 S1/P1). This contract tightens what memory may BELIEVE
and CLAIM; it does not widen what memory may CAUSE. `arion/orchestration/
authz.py` and `arion/state/approvals.py` are byte-identical between
`main@8e490ef` and PR #30 head (diff-verified 2026-12-04) — the authorization
system is intact and stays intact.

---

## 4. Shared validated-knowledge contract (Agents 2/3/4/5 group)

**Roster note (honest uncertainty):** the numbered roster "Agents 2, 3, 4, 5"
cannot be resolved from the repository. The charter (`docs/AGENT_WORKSTREAMS.md`
on PR #16) defines four NAMED workstreams — Gemini (architecture audit),
Arena (adversarial audit/red team), Claude (safety/oversight), DeepSeek
(evaluation/benchmark) — tracked as issues #17–#20; PR #28 is "Agent 9"
(self-improvement design), PR #29 is "Agent-11" (resource governor). The
closest active learning-related implementation to this group's problem space
is **PR #30** (Arena implementation agent) plus `CONTINUOUS_LEARNING_DESIGN.md`
(same branch, design-only). This section therefore reconciles against what
exists in the repository; if the central coordinator holds a different
roster, the reconciliation targets below are unchanged (they are file- and
PR-level facts).

**ONE shared contract, four reconciled sources:**

| Source | What it contributes | Adoption |
| --- | --- | --- |
| PR #30 remediation (`30f0dee`) | `episode_outcome_for` mapping; `work_skipped` blocker; `http_status_ok` verification; substitution guard (`goal_description` param, `substitution_refused`); closed verification taxonomy | **ADOPT as the implemented half** of §1.3/§2 (P2/P3) — independently gate-verified on its head |
| LTM v2 package (`01`–`10`, this directory) | claim lifecycle candidate→quarantined→active→{superseded,retracted,expired}; corroboration-based promotion; contradiction classes; correction hash-chain; retrieval gates; TTL; benchmarks | §3 generalizes v2's promotion rule to v1 interfaces; v2 remains the target architecture |
| `CONTINUOUS_LEARNING_DESIGN.md` (PR #30, §5.2 candidate vs verified) | the candidate/verified seam for learned knowledge | §3.1 E1–E5 **IS** the candidate→verified gate; the design doc's staged roadmap must not define a second vocabulary |
| `08-benchmarks.md` (this package) | memory-off control arms; guidance-harm metric; Δsuccess ≥ +10pp and guidance-harm ≤ 2% targets | The acceptance measurement for "corrected knowledge improves future decisions" — run after §5 items land |

**Conflicts to resolve centrally (not by unilateral merge):**
1. Three ADR-064 documents (PR #25 in-doubt fencing — implemented; PR #28
   self-improvement — proposed; PR #29 governor — proposed). One number per
   decision via the central registry; this contract stays registry-pending.
2. Two overlapping learning design packages (`CONTINUOUS_LEARNING_DESIGN.md`
   vs PR #28 `docs/self-improvement/`) — consolidate into one with a single
   decision list (PR #30 review §2.8 already requests this).
3. PR #30's `apply_guidance_to_steps(..., goal_description=...)` signature
   change: every planner that applies memory guidance MUST pass the goal
   (PR #30 review §5.2). Callers outside PR #30 (e.g. any Agent-9/11 seam)
   inherit this requirement.
4. Gate-test overlap — **four** suites now assert outcome-truth invariants
   from different angles (no file conflicts; keep all until merge, then
   reconcile into ONE suite per this contract):
   - PR #30 `tests/test_false_success_memory_invariant.py` (28 tests, code
     commit `30f0dee`);
   - PR #30 `tests/test_round21_outcome_truth.py` (24 controls + 8 strict
     gates, commit `113b788`, self-labelled "Agent 1"; verified
     independently by Agent-4: 24 passed / 8 xfailed reproduced);
   - Agent-4 `tests/test_agent4_false_success_memory_regression.py` (R-01,
     5 controls + 3 gates) + `tests/test_agent4_outcome_truth_regression.py`
     (6 controls + 8 gates) + `tests/test_agent4_round22_outcome_semantics.py`
     (round 2.2: 2 controls + 6 gates, natural multi-cycle flows);
   - main `tests/test_issue18_audit_regressions.py` (PR #21, MERGED into
     main `77dad38` on 2026-12-04) — the F01–F12 audit gates.
   Agent-4's gates additionally pin task-level completion truth, the
   permission-belief firewall, legacy-poison re-derivation, and natural
   (unseeded) multi-cycle chains, which PR #30 leaves open or covers only
   via seeded flows. Reconciliation rule: a gate retires (marker removed,
   converted to an ordinary test) only when the assigned production fix
   lands — never while the defect is live.
5. **PR #21 was merged into `main` (`77dad38`) AFTER PR #30's review
   recommended against it** ("#21 superseded — do not merge #21 after this
   branch"; PR #30 review §3). The merge adds exactly the 7 files PR #30
   replaces with fixed-gate versions (verified overlap set:
   `ARENA_ISSUE_18_AUDIT.md`, 3 `evidence/issue18-*` files,
   `scripts/audit_issue18_{controls,repro}.py`,
   `tests/test_issue18_audit_regressions.py`). Whoever integrates PR #30
   next must resolve those 7 files deliberately (PR #30's versions are the
   fixed-gate ones; main's are the original audit gates). This is an
   integration-sequence hazard, not a code defect — flagged for Agent 20 /
   the central coordinator.

---

## 5. Compliance map (contract vs current code)

| Contract item | Location | Baseline `8e490ef` | PR #30 `30f0dee` | Gate test |
| --- | --- | --- | --- | --- |
| §1.3 episode outcome mapping | `memory/lifecycle.py:46` | ✗ completed+skipped→completed | ✓ fixed | outcome-truth repro cases 1/2 |
| §2 P2 status-aware verification | `orchestration/engine.py:5070` `_verify`, `capabilities/http.py:208` | ✗ schema_keys = key presence | ✓ `http_status_ok` | `test_gate_http_500_valid_shape_must_not_succeed` |
| §2 P1 task-level completion | `engine.py:2995–3011`, `:4114` | ✗ SKIPPED counts as handled | ✗ task still COMPLETED (goal BLOCKED only) | `test_gate_all_required_skipped_task_must_not_be_completed`, `test_gate_partial_required_skip_must_not_count_as_completion` |
| §2 P3 intent coverage / substitution | `intelligence/planner.py:156`, `memory/guidance.py:303` | ✗ substitution away from named resource | ✓ partial (guidance transform; evaluator still plan-relative) | repro case 1/12 + PR #30 review §2.1 |
| §3.1 E3/E4 promotion gate | `memory/guidance.py` completed-branch | ✗ unfiltered `_first_resource` | ✓ fixed | R-01 gates 1–3; `test_gate_all_skipped_run_must_not_generate_success_knowledge` |
| §3.2 permission firewall | `cognition/deriver.py:71–77` | ✗ every avoid → "not permitted" | ✗ still open (their item 7) | `test_gate_execution_failure_must_not_derive_permission_belief` |
| §3.4 contradiction handling | none (no detection anywhere) | ✗ | ✗ still open (their item 6) | `test_gate_contradictory_observations_must_not_coexist_as_active`, `test_gate_verified_success_must_clear_stale_avoid` |
| §3.5 wired correction | `cognition/store.py:221` `supersede_belief` | ✗ zero production callers | ✗ zero production callers | repro case 11 |
| §3.5 evidence provenance | `cognition/state.py:52` `persist_belief` | ✗ baseless beliefs persist | ✗ baseless beliefs persist | `test_gate_belief_without_evidence_provenance_must_not_persist` |
| §3.1-E1 legacy re-derivation (round 2.2) | `memory/guidance.py` consuming stored episodes | ✗ legacy `outcome=completed` + skipped step → `prefer` | ✗ still open (their gate `R21-C11-legacy-poisoned-episode`) | `test_gate_legacy_poisoned_episode_must_not_yield_prefer` |
| §1.1 required/optional marker | `state/models.py` `PlanStep` | ✗ absent | ✗ absent (their gate `R21-C03-optional-step`; `optional=True` → TypeError) | repro case 3; `test_gate_optional_step_skipped_with_required_verified` |
| §1.1 IN_DOUBT vocabulary | `state/recovery.py:33`, `state/models.py` | ✗ REQUIRED/ACKNOWLEDGED only | ✗ unchanged | repro cases 8/9 |
| §2-P1 natural multi-cycle (round 2.2) | `engine.py:2995–3011` | ✗ fail→skip→COMPLETED across cycles | ✗ task COMPLETED (goal BLOCKED only) | `test_gate_natural_multi_cycle_skip_must_not_complete_task` |
| §3.1 promotion from natural skip cycle (round 2.2) | guidance/deriver via `_record_memory` | ✗ prefer + achievable 0.675/0.9 | ✓ fixed (gate XPASS on their head) | `test_gate_natural_multi_cycle_skip_must_not_teach_success`, `test_gate_false_knowledge_must_not_survive_restart` |
| §3.6 authorization firewall | `orchestration/authz.py`, `state/approvals.py` | ✓ | ✓ byte-identical to baseline | repro cases 4/5 controls; round-2.2 controls |

---

## 6. What this contract deliberately does NOT change

- No new capability, no new scope, no network or authorization change.
- Memory never authorizes (§3.6). The planner consumes guidance as
  information; live authorization still decides every dispatch.
- No autonomous subsystem: the predicate is a definition others implement
  under assigned tasks during the freeze.
- No ADR number assigned (registry-pending, per freeze).