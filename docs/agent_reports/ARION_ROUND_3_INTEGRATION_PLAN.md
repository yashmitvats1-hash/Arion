# ARION — Round 3 integration plan

| Field | Value |
| --- | --- |
| Author | Agent 1 — Arena lead implementer and delivery coordinator |
| Date | 2026-12-04 |
| Status | **Proposal with one binding decision (D-1).** Nothing in this plan has been executed. No branch was merged. |
| Evidence | `ARION_ROUND_3_MASTER_STATUS.md`, `evidence/round3-gate-matrix.txt`, `evidence/round3-pr30-tests-on-candidates.txt`, `evidence/round3-conflict-matrix.txt` |

## 0. Scope

This plan answers one question: **what is the canonical outcome contract, and
in what order may branches land?** It does not authorize a merge. The round's
constraints — no production edits by the coordinator, no merges, no
release-ready claim — are unchanged.

## 1. The problem in one table

Four trees carry a different answer to "when may a task be called successful".

| | PR #30 `0b00b32` | a6r3 `baa315b` | a3r3 `f10fda7` | a10r3 `1b1f691` |
| --- | --- | --- | --- | --- |
| Owner | Agent 1 | Agent 6 | Agent 3 | Agent 10 |
| Gates held (of 13) | 2 | 8 | 10 | 9 |
| Round 3 gates held | G04, G05 | G01, G02, G05 | G01, G02, G03, G05, G06 | G01, G02, G03, G06 |
| Round 2 gates open | C03, C05, C07, C11-legacy, C11-poisoned, C12, R22-C08 | C07, C11-poisoned | C07, C11-poisoned | C07, C11-poisoned |
| PR #30 regression tests that fail (of 361 passing) | 0 | 128 | 105 | 125 |
| … that cannot even be collected | 0 | 139 | 161 | 161 |
| Production files changed vs `8e490ef` | 26 | 28 | 19 | 15 |
| Conflicts with PR #30 | — | 11 files | 12 files | 12 files |

No tree is sufficient. PR #30 has the security fixes and almost none of the
outcome contract. The three candidates have an outcome contract and none of
the security fixes. Merging any candidate as the base would drop between 105
and 128 passing regressions and make 138 more unrunnable.

## 2. Decision D-1 — the canonical outcome contract

### 2.1 What it is

The canonical contract is a **specification**. Its reference implementation is
Agent 3's classification and promotion modules
(`arion/state/outcomes.py`, `arion/memory/promotion.py` at `f10fda7`); its base
is PR #30; its goal-level rule is PR #30's. Agent 6's
`arion/state/outcome.py` and Agent 10's model-level contract are **retired as
implementations**.

Normative rules (R3-CANON):

| # | Rule | Gate |
| --- | --- | --- |
| 1 | Vocabulary: `StepOutcome` ∈ {SUCCEEDED, FAILED, SKIPPED, NOT_RUN, DENIED, UNVERIFIABLE, IN_DOUBT}; `Achievement` ∈ {ACHIEVED, PARTIAL, NOT_ACHIEVED, IN_DOUBT, UNVERIFIED}. | — |
| 2 | A step is SUCCEEDED only if it executed on the current attempt **and** an authoritative verification passed. Shape-only policies prove parsing, not outcome. A capability-declared `ok is False` fails closed before any shape check. | R21-C07, F04 |
| 3 | DENIED only from an authorization decision: a `permission.denied` / `approval.denied` event for that step. **Never from error text.** | R3-G03, R21-C05 |
| 4 | IN_DOUBT when a non-idempotent mutation's ledger entry is unsettled, or when a step was interrupted and its spec does not explicitly declare replay-safe semantics. | R22-C08, R3-G06 |
| 5 | A task is COMPLETED only when every required step is SUCCEEDED. A plan that declares no required work cannot be achieved. An optional step may be anything and is reported as not done. | R3-G01, R21-C03 |
| 6 | Optionality is explicit and fail-closed: `PlanStep.required: bool = True`. Legacy rows are read through a compatibility accessor. | R21-C03 |
| 7 | An interrupted step is re-dispatched **only** on an explicit declaration (`retry_safe ∧ idempotent ∧ side_effects ∈ {none, read_only}`). Undeclared is unknown and is fenced; the task is finalized as non-success and a recovery record is written. | R3-G06 |
| 8 | Skipped or unexecuted required work puts the goal into a durable non-success state; a later `run_goal` adds no task. | R3-G04 |
| 9 | Memory promotion re-derives achievement from the episode's own recorded plan. Positive guidance and beliefs require a succeeded step. A non-authorization failure yields an execution fact, never a permission claim. A later verified success corrects an earlier avoid. | R3-G02, R21-C11, R21-C12 |
| 10 | One `task.outcome` event carries the verdict. Gates assert semantics, never wording or schema. | D-2 |

### 2.2 Why Agent 3's implementation is the reference

- It is the only tree family that holds R3-G01, G02, G03, G05, G06 **and**
  R21-C03, C05, C11-legacy, C12, R22-C08 — ten of thirteen gates.
- Its denial rule is event-based (`step_was_denied` reads
  `permission.denied` / `approval.denied`), so an upstream error whose text
  says "not permitted" stays an execution failure (R3-G03).
- Its recovery rule never replays: after the crash the task fails, the step
  stays non-terminal with outcome `not_run`, and the capability is not called
  again (R3-G06).
- Its episode verification records `outcomes`, `achievement`,
  `required_steps` and observation digests, so "what was learned" is auditable.
- Its promotion API (`episode_achievement`, `classify_guidance`,
  `filter_guidance`, `guard_beliefs`, `corrections_for`) is the only one that
  separates execution facts from permission claims.

### 2.3 What is retired, and what is kept from the retired contracts

| Source | Retired | Kept as a requirement |
| --- | --- | --- |
| Agent 6 `arion/state/outcome.py` | the module; the error-text denial inference; the permissive `ActionSpec` defaults | the durable dispatch record (`step.status = RUNNING` persisted before a non-retry-safe call) and the `step.recovered` audit event — both make at-most-once dispatch knowable and are compatible with rule 7 |
| Agent 10 model-level contract | `completion_shortfall`, `step_earned_success`, `attempt_results`, `conflicted`; the `verification["denied"]` list derived from every event | nothing that is not already rule 2 and rule 5; its "conflicting attempts never complete" reading is rejected because it fails R21-C10 "last attempt decides and the conflict is auditable" |

### 2.4 Incompatibilities the port must resolve

1. **PR #30's F04 rule versus Agent 3's policy authority.** a3r3 fails
   `c06_http_500_valid_body_proposer_policy_is_overridden`: when the proposer
   overrides the policy, an HTTP 500 with a valid JSON body verifies as
   success. The port keeps PR #30's rule (capability-declared `ok is False`
   fails closed first). a3's `classify_verification` is applied only after
   that check.
2. **Goal-level terminal state.** a3r3 leaves the goal `active` after skipped
   required work — seven non-gate failures plus R3-G04. The port keeps PR
   #30's F03 blocking (`work_skipped` → `blocked`).
3. **Audit event kinds.** a3 emits `verification.unverifiable` where PR #30
   emits `verification.failed`. The test is now semantic (D-2); the port may
   use either name.
4. **Negated success phrases.** a3's reflection for a conflicting run says
   "do not treat it as a stable prior success"; the phrase check is now
   negation-aware (D-2).
5. **Persisted rows.** Rule 6 and rule 9 must read legacy rows (no `required`
   field, no canonical `verification["outcome"]`) without a migration.

## 3. Port sequence

The port is production work. It is assigned to the reliability owner
(Agent 6), with Agent 3 as semantic reviewer and Agent 1 re-measuring. It must
be done on a branch that starts from the rebased PR #30 head; the coordinator
recommends a dedicated integration branch so that PR #30 stays the reviewed
security base.

| Step | Work | Acceptance |
| --- | --- | --- |
| 0 | Rebase PR #30 onto `main` (`77dad38`). Three conflicts, all audit assets: `scripts/audit_issue18_controls.py`, `scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py`. `main`'s versions are canonical; PR #30's deltas (8, 48 and 34 lines) are re-applied on top. | `git merge-tree origin/main <head>` is clean; full suite green; the 13 gates unchanged. |
| 1 | Add the vocabulary and optionality: `StepOutcome`, `Achievement`, `PlanStep.outcome`, `PlanStep.required = True`, compatibility accessors; add `arion/state/outcomes.py` (416 lines at `f10fda7`). | R21-C03 holds; no other gate changes. |
| 2 | Make `evaluate_completion` the only completion predicate in `arion/orchestration/engine.py`; persist `step.outcome`; emit `task.outcome`. Keep PR #30's F04 check and F03 goal blocking. | R3-G01, R3-G04, R21-C07 hold; `c06_http_500…` stays green. |
| 3 | Fence interrupted steps: unknown semantics are `IN_DOUBT`; `ActionSpec` defaults become unknown, not permissive; persist the dispatch record before a non-retry-safe call; write the recovery record and `step.recovered`. | R3-G06 and R22-C08 hold, including the "applied exactly once" precondition. |
| 4 | Promotion contract: add `arion/memory/promotion.py` (507 lines) and the memory/cognition hooks (`lifecycle`, `guidance`, `reflector`, `models`, `store`, `deriver`, `progress`, `goals`, `state`). | R3-G02, R3-G03, R3-G05, R21-C05, R21-C11-legacy, R21-C12 hold. |
| 5 | Retire duplicates: do not port `arion/state/outcome.py`; do not port a10's `attempt_results`/`conflicted`; drop PR #29's two memory hunks and its `tests/test_false_success_regression.py`; do not port a3's test rewrites or conftest helpers. | No two modules classify outcomes; no duplicate test file. |
| 6 | Re-measure: 13 gates + full suite + PR #30's 367-test regression set on the ported head; publish the matrix. | Predicted: 12 of 13 gates hold (only R21-C11-poisoned open). A prediction, not a result. |
| 7 | CI: land Agent 27's lane on the ported head. The workflow file must be pushed by a human with `workflows` permission; the sandbox App token cannot. | A real GitHub Actions run on the exact SHA. Until then no CI claim. |
| 8 | Independent review: a reviewer who did not write the code reproduces the issue #22 counterexamples on the ported head. | Issue #22's acceptance criteria. |

## 4. Merge order after the port

Only after steps 6–8. Each merge is a separate review.

| Order | Branch | Why here | Conditions |
| --- | --- | --- | --- |
| 1 | canonical base (PR #30 rebased + port) | the only tree with the security fixes and the contract | steps 0–8 complete |
| 2 | `arena/6e25153b-arion` (Agent 12, `0a4c9b4`) | `arion/collaboration/**` is conflict-free with every contract tree | rebase; its 29 strict xfails stay visible |
| 3 | PR #29 (Agent 11, `39ade73`) | `arion/resource/**` is isolated | drop `arion/memory/guidance.py`, `arion/memory/reflector.py`, `tests/test_false_success_regression.py`; renumber `ADR-PENDING` |
| 4 | `arena/0078b87a-arion` (Agent 8, `cbd98b0`) | `arion/maintenance/**` is isolated | rebase; resolve `arion/interfaces/cli.py` and `arion/observability/events.py` with Agent 6; open a PR |
| 5 | docs packages: PR #28 (Agent 9), `arena/774aeba4-arion` (Agent 4), `arena/c1c7c4b5-arion` (Agent 22), `arena/ab1896cc-arion` (Agent 24), `arena/10181e62-arion` (Agent 19) | no production reliability code | rebase onto the canonical base; fix PR #28's title (it says ADR-064, the file is ADR-066) |
| 6 | `arena/d5a28be7-arion` (Agent 27, `5d0067f`) | CI lane | needs the workflow push |
| — | PR #25, PR #27 | superseded: PR #25 is contained in PR #30; PR #27's lockfile and `.gitignore` are on Agent 27's branch | close with a reference to the canonical base |
| — | PR #16 | docs only, orthogonal | independent decision |

## 5. Risks

| ID | Risk | Mitigation |
| --- | --- | --- |
| R-1 | The port is about 1,900 lines across 19 production files and conflicts with 8 of PR #30's production files. | Port in the order of §3; re-measure after every step; never merge a partially ported tree. |
| R-2 | No CI exists. | Step 7 needs a human. Until then every claim is local evidence. |
| R-3 | R21-C11-poisoned has no implementation on any tree. | It stays a strict xfail until a design decision (quarantine or provenance requirement) is made. |
| R-4 | a3's own suite (2115 passing tests, with its conftest helpers and about 20 rewritten test files) is not the acceptance suite. | Acceptance is PR #30's suite plus the 13 gates; a3's tests are not ported. |
| R-5 | Legacy rows and in-flight tasks. | Compatibility accessors instead of a migration; the crash-recovery gates cover restart. |
| R-6 | Agent 6's branch also carries `arion/identity/**` and `arion/initiative/**` (15 files) that are unrelated to the contract. | Out of scope for the port; reviewed separately. |

## 6. Retain / discard / defer / combine at a glance

The per-submission verdicts are in `ARION_ROUND_3_SUBMISSION_VERDICTS.md`.

| Verdict | Submissions |
| --- | --- |
| **Retain** | PR #30 (as the base), a3r3's `outcomes.py` + `promotion.py` (as the reference), a12r3 (`collaboration/`), a8 (`maintenance/`), PR #29's `arion/resource/**`, Agent 27's CI lane, all docs packages |
| **Discard** | a6's `arion/state/outcome.py`; a10's model-level contract; PR #29's two memory hunks and its `tests/test_false_success_regression.py`; PR #25 and PR #27 as separate PRs (superseded) |
| **Defer** | a6r3's `identity/` and `initiative/`; a10's skill-acquisition docs and benchmarks; every docs-only branch until the canonical base exists |
| **Combine** | PR #30 + a3's contract (the port); a6's dispatch record and `step.recovered` into rule 7; a6's legacy revalidation into rule 9 |
