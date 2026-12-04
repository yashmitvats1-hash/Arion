# Round 2.2 — Closing the false-success loop

**Branch:** `arena/37d122c8-arion`
**Baseline:** `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
**Fix commit:** this commit (see `git log --oneline -1` on the branch)
**Canonical contracts:** `docs/round2-1-canonical-outcome-truth.md` (outcome truth), `docs/memory-promotion-contract.md` (learning)
**Evidence:** `docs/evidence/round2-2/repro-before.txt`, `repro-after.txt`

---

## 0. Verdict

The false-success loop is **closed for skipped, denied, failed, unverifiable,
in-doubt and never-run work** — at the task verdict, the goal completion
predicate, the episode record, the reflection, the guidance, and the belief set.
It is reproduced before the fix (8/8 chains), absent after the fix (0/8), and
gated by permanent tests rather than `xfail` markers.

One counterexample **remains** and is documented, not papered over: §R-1
(resource substitution can satisfy a *replanned* goal whose target differs from
the original description). It is a goal-modelling gap, not the skip/deny/fail
chain, and it needs a central design decision.

Full suite: **2226 passed, 2 skipped, 0 failed, 0 xfail** (local, Python 3.11.2,
177.81 s). No GitHub Actions lane exists; every number here is local (§8).

---

## 1. Agent 6 — the authoritative completion path, and the smallest fix

### 1.1 Where completion was actually decided

There was no single place. Three independent predicates each claimed success:

| # | Location | Predicate | Failure mode |
| --- | --- | --- | --- |
| 1 | `engine.run_task` completion branch (`~L3001`) | *no step is PENDING anymore* | all-skipped ⇒ `COMPLETED` |
| 2 | `engine._complete_task_shared` (`~L3652`) | same, for the multi-goal scheduler | all-skipped ⇒ `COMPLETED` |
| 3 | `progress.DeterministicProgressEvaluator` rule 8 | `expected ⊆ (succeeded ∪ skipped)` | all-skipped ⇒ goal `complete`, progress 1.0 |

Downstream, `memory.lifecycle.episode_outcome_for` mapped
`COMPLETED → "completed"`, and `guidance`/`deriver` turned that into `prefer`
guidance and an "is achievable" belief. Each layer was individually reasonable;
the defect was that **coordination state was the only input to an epistemic
claim**.

### 1.2 The fix (six files, ~120 lines of production change)

1. **`arion/state/outcome.py` (new, 240 lines)** — one vocabulary and one
   precedence rule:
   `SUCCEEDED | SKIPPED | DENIED | FAILED | UNVERIFIABLE | IN_DOUBT | NOT_RUN`;
   `step_outcome(step)`, `task_outcome(task, required-aware)`, `task_succeeded`,
   `unsatisfied_required`, `describe_unsatisfied`, `verification_status`.
   Denial evidence is a single marker set; `IN_DOUBT` is recognised from the
   recovery-fencing marker.
2. **`arion/state/models.py`** — `PlanStep.required: bool = True`, persisted
   only when `False` so every existing required-step snapshot stays
   byte-identical (no schema migration, no hash churn).
3. **`arion/orchestration/engine.py`** — both completion branches now call one
   `_finalize_task_outcome()`:
   `COMPLETED` **iff** `task_outcome(task) is SUCCEEDED`; otherwise a durable
   `FAILED` with a bounded reason, a `task.failed` event carrying
   `outcome`/`unsatisfied_required`, and a checkpoint reason. Learning runs in
   both branches — the episode's own outcome decides what may be learned.
   `_verify()` also gains a **content-aware gate**: a capability that declares
   `ok: False` (unsuccessful transport status) fails verification *before* any
   shape check.
4. **`arion/capabilities/http.py`** — the observation now carries
   `ok: 200 <= status < 300`. A 4xx/5xx with a well-formed JSON body is a
   failed fetch, not a successful payload.
5. **`arion/cognition/progress.py`** — rule 8 counts only **satisfied** indices
   (`succeeded ∪ optional-skipped`); required skips are excluded, surfaced in
   `evidence.required_skipped_steps`, and route to replan rather than complete.
6. **`arion/memory/{lifecycle,reflector,guidance}.py`, `arion/cognition/{deriver,models,state}.py`**
   — the learning side (§4/§5).

No authorization, approval, boundary, lock, recovery or scheduling logic was
touched. No new subsystem, no new autonomy surface, no ADR number claimed.

### 1.3 What this fix explicitly does **not** solve

- **Goal postconditions** (§R-1). "Did the goal's intended outcome occur?" is
  still unmodelled; a replan may legitimately substitute a target resource, and
  the goal then completes against the *new* plan.
- **Historical data.** Episodes written before ADR-060/round-1 that recorded
  `unverifiable` as empty cannot be distinguished from genuine successes. The
  `passed == []` arm still blocks the all-skipped subset only.
- **Resource exhaustion / cost.** A goal that keeps failing now burns replans
  up to `max_replans` before failing. Bounded, but not free.
- **Multi-agent or collaborative verification.** Out of scope this round.

---

## 2. Agent 14 — independent reproduction, then validation

### 2.1 Before the fix (baseline worktree, untouched code)

```
git worktree add /tmp/arion-before 8e490eff
python3 /tmp/arion-before/scripts/reproduce_false_success_round2_2.py --repo /tmp/arion-before
```
→ **8 false-success verdicts out of 8 cases.** Full transcript:
`docs/evidence/round2-2/repro-before.txt`. Highlights:

| Case | Baseline observation |
| --- | --- |
| 1 all required skipped | `task_status=completed`, `episode_outcome=completed`, `prefer:README.md`, `"filesystem.read/read on 'README.md' is achievable"` |
| 2 partial skip | `completed` + `prefer:.` — the *skipped* resource is preferred |
| 3 HTTP 500 | `step_status=succeeded` + `prefer:https://…/boom` + achievable belief |
| 4 unverifiable | `episode_outcome=completed` + `prefer` + achievable belief |
| 5 failure → replan → skip | `next_action=complete`, `progress=1.0` |
| 6 conflicting outcomes | `belief_kinds=[achievable, not_permitted, …]` — both active |
| 7 poisoned guidance | `prefer_guidance_for_unexecuted_resource=true`, `reuse_recommended=true` |
| 8 memory disabled | `task_status=completed` (the defect is not memory-specific) |

### 2.2 After the fix

```
python3 scripts/reproduce_false_success_round2_2.py --repo .
```
→ **0 false-success verdicts out of 8.** `docs/evidence/round2-2/repro-after.txt`.

The script uses only API that exists on *both* revisions, so it cannot depend on
the fix it measures. It is deterministic and reruns in <1 s.

### 2.3 Test conversion (no critical defect left as xfail)

| Suite | Before | After |
| --- | --- | --- |
| `tests/test_canonical_outcome_round2_1.py` | 11 pass, **5 `xfail(strict)`** | **16 pass, 0 xfail** |
| `tests/test_false_success_regression.py` | 6 pass (round-1 guards) | 6 pass, assertions tightened to the new contract |
| `tests/test_step_skipped.py` | asserted `COMPLETED` for skipped work | 6 pass, asserts `FAILED` + full audit trail |
| `tests/test_replanning.py` | asserted goal `completed` after a skip | 9 pass, asserts **not** completed |
| **`tests/test_outcome_truth_round2_2.py`** (new) | — | **29 pass** (the 15 required cases + vocabulary/contract checks) |
| **`tests/test_redteam_outcome_chains.py`** (new) | — | **5 pass** (multi-cycle red-team chains) |

Every former `xfail` is now an ordinary passing test; a regression fails the
build.

---

## 3. Agent 15 — red team: multi-cycle chains and remaining counterexample

### 3.1 Chains that hold

| Chain | Verdict |
| --- | --- |
| skip → skip → skip (3 cycles) | never `COMPLETED`; **no** positive claim accumulates |
| deny → replan → deny | never `COMPLETED`; only a *permission* belief is learned |
| fail → unverifiable → skip | never `COMPLETED`; no positive claim at any stage |
| poison + restart + catch-up learning | still no `prefer` after restart |
| in-doubt + restart | still `IN_DOUBT`, still unlearned |

### 3.2 R-1 — REMAINING COUNTEREXAMPLE (not fixed, documented)

**Reproduction** (`tests/test_outcome_truth_round2_2.py::test_remaining_counterexample_resource_substitution_is_not_goal_success`):

1. Goal "read README.md" → verified success → `prefer filesystem.read/README.md`.
2. Goal **"read ghost.txt"** → read fails (`ghost.txt` does not exist).
3. Replan: guidance substitutes the resource → `README.md`; the step executes and
   verifies.
4. **The goal reports `completed`**, although `ghost.txt` was never read.

**Why it is not the closed chain.** Real, verified work executed; the plan
version records the substitution with provenance
(`guidance[0] = {category: resource_substitution, original_resource: ghost.txt,
new_resource: README.md}`). Nothing was skipped or denied.

**Why it is still a false success.** The completion predicate is "the latest
plan's required steps are verified". A replan can rewrite the intent, so the
goal is judged against a plan that no longer matches its description.

**Containment applied this round (no semantic change):** the divergence is now
surfaced in progress evidence as `substituted_required_steps`, and the test pins
the behaviour so it cannot drift silently.

**To close it** requires goal-level success criteria (postconditions) and a rule
for when a substitution is a legitimate alternative versus a silent intent
change. That is a central design decision and is **not** claimed as done.

---

## 4. Agents 2 / 3 / 5 — the shared memory-promotion contract

Published as `docs/memory-promotion-contract.md`, implemented in code, and
enforced by tests. Summary of the three gates:

- **G1 outcome truth** (`arion/state/outcome.py`) — the only source of "did this
  work".
- **G2 episode honesty** (`arion/memory/lifecycle.py`) — the episode must carry
  the outcome, the verification status, and the required/optional split;
  required-but-unexecuted work is recorded as a failure of the *outcome* with
  `category=not_executed`, never as executed.
- **G3 promotion** (`reflector`, `guidance`, `deriver`) — a claim must be
  licensed by its own evidence class:
  verified success → `prefer`/achievable; authorization denial → "not
  permitted"; executed failure → "fails (category)"; **everything else → no claim**.

Applied to `episode_outcome_for`: the episode outcome is now derived from
`task_outcome`, so a task that reached a terminal state without verified
required work can never be recorded as `completed` — the learning layer cannot
be fed a success that did not happen.

**Reconciliation.** Knowledge is a current view: guidance is reconciled per
subject at build time and beliefs per subject at persistence time
(`subject_keys` provenance + `CognitiveState._reconcile_subject`), so an older
contradicting claim is superseded while the episode, reflection and superseded
belief row remain queryable. A later verified success therefore replaces a stale
failure claim **without erasing history** (case 12).

---

## 5. Agent 17 — achievability and permission beliefs

| Requirement | Status | Evidence |
| --- | --- | --- |
| Skipped work cannot create an achievability belief | **Enforced** | `test_case01*`, `test_chain_a` |
| Unverifiable outcome cannot create one | **Enforced** | `test_case07`, `test_chain_c` |
| In-doubt cannot create one | **Enforced** | `test_case09`, `test_chain_e` |
| Execution error does not become a permission belief | **Enforced** | `test_case05` (asserts a `fails (…)` belief and **no** "not permitted") |
| Permission belief only from authorization evidence | **Enforced** | `test_case04`, `is_denial()` unit test, `category=authorization` provenance |
| Verified success still teaches (no over-correction) | **Enforced** | `test_case03`, `test_case06b` |

---

## 6. Agent 20 — patch audit against the baseline

### 6.1 Call-path audit (not just the reported lines)

Every writer of a task's terminal status was enumerated, and every reader of a
task/episode outcome was inspected:

**Writers:** `run_task` completion branch ✔ (routes through
`_finalize_task_outcome`), `_complete_task_shared` ✔ (same), approval-denied
path (already `FAILED`), recovery fencing (already `FAILED`), superseded-plan
fencing (already `FAILED`), `_fail_task_for_terminal_goal` (already `FAILED`).
No other assignment of `TaskStatus.COMPLETED` exists in `arion/` (verified by
grep).

**Readers:** `memory.lifecycle.episode_outcome_for` ✔ (canonical),
`progress` completion predicate ✔ (required-aware), `cognition.goals` task
counts (observational only — correctness not affected), `initiative` backlog
(reads goal status, not task success), `cli` display (observational).

**Residual reader:** `cognition/strategy.py` success-preference layer uses
recorded strategy outcomes (`succeeded`/`failed`), which are written from goal
status — audit recommends switching it to `task_outcome` when the strategy layer
is next touched. Listed as risk **I-3**, not changed here (out of scope).

### 6.2 Merge conflicts and duplicate interfaces

| Branch / PR | Overlap with this patch | Action |
| --- | --- | --- |
| `arena/9ec54f5d-arion` (PR #29) | **`memory/guidance.py`, `memory/reflector.py`** — an independent, narrower guard (all-skipped only; misses ADR-060 D9 unverifiable) plus a **duplicate `tests/test_false_success_regression.py`** | **Discard its memory guards, adopt this branch's.** Take PR #29 for `arion/resource/` only |
| `arena/851b650e-arion` (PR #27 lineage) | **8 of my 15 files**: `http.py`, `deriver.py`, `progress.py`, `guidance.py`, `lifecycle.py`, `reflector.py`, `engine.py`, `models.py` — includes a **competing completion contract** (`next_action="skipped_work"` + `work_skipped` blocker) | **Hard conflict.** Two implementations of one contract must not both land. Mine is task-level + memory-level + HTTP; theirs is progress-level only. Central must pick one (§6.3) |
| `arena/8f47cc1a-arion` (PR #25) | `engine.py` (mutation-intent fencing) | Mergeable in principle; text conflict in `engine.py` likely |
| `arena/6e25153b-arion`, `774aeba4`, `39a8d010`, `b359d664`, `b976ac2b` | no production-file overlap | unaffected |
| ADR registry | ADR-064 claimed 4× | this round claims **no** ADR number |

### 6.3 Recommendation on the competing contract

Keep **one** contract — this one — because it is the only implementation that
enforces at all three layers (task verdict, goal predicate, learning) and the
only one that closes the HTTP and belief-contradiction paths. The competitor's
`work_skipped` blocker is a genuinely better *UX* than "replan until
`max_replans`"; the recommendation is to adopt that blocker inside this
contract's rule 10 later, as a follow-up, not to keep two predicates.

### 6.4 Contract-change log (tests that encoded the old semantics)

These assertions changed deliberately, and the reason is recorded in each test:

| Test | Old assertion | New assertion | Why |
| --- | --- | --- | --- |
| `test_step_skipped::test_all_steps_skipped_completes_with_audit` | `COMPLETED` | `FAILED` + `outcome=skipped` in the audit event | required work never ran |
| `test_step_skipped::test_partially_skipped_executes_rest` | `COMPLETED` | `FAILED` | one required step unexecuted |
| `test_step_skipped::test_skipped_step_satisfies_dependencies` | `COMPLETED` | dependency behaviour kept, verdict `FAILED` | skip ≠ satisfaction |
| `test_step_skipped::test_restart_resume_skipped_not_reexecuted` | `COMPLETED` | `FAILED` | restart must not upgrade a skip |
| `test_step_skipped::test_skipped_steps_persist_in_memory_provenance` | `episode.outcome == completed` | `failed` + `skipped_required=[0]` | episode honesty |
| `test_replanning::test_step_skipped_within_goal_plan` | `next_action == complete` | `!= complete`, `progress < 1.0` | goal completion predicate |
| `test_replanning::test_replan_after_failure_cycle` | goal `completed` | `!= completed` | the exact reported defect |
| `test_replanning::test_strategy_escalation_reaches_defer_retry` | goal `completed` | `!= completed` | defer_retry skips the read |
| `test_false_success_regression` (3) | `COMPLETED` / `completed` | `FAILED` / `failed` | round-1 suite aligned to round-2 contract |

No security, authorization, approval, lock, recovery or scheduling assertion was
changed.

---

## 7. Acceptance criteria

| Criterion | Status | Evidence |
| --- | --- | --- |
| Original chains independently reproduced **before** the fix | ✅ | `repro-before.txt`, 8/8 |
| Fix prevents them without weakening authorization/verification | ✅ | `repro-after.txt` 0/8; round-1 authz/approval suites unchanged and green |
| Permanent regression tests for direct **and** multi-cycle paths | ✅ | `test_outcome_truth_round2_2.py` (29), `test_redteam_outcome_chains.py` (5) |
| Memory cannot promote invalid outcomes into positive knowledge | ✅ | promotion contract + `test_case01/05/07/09/11` |
| Restart/recovery do not restore false success | ✅ | `test_case14`, `test_chain_d`, `test_chain_e` |
| Security/approval/verification/recovery tests pass | ✅ | full suite 2226 passed |
| Exact branch/commit/commands/results/limitations/risks reported | ✅ | §8, §9, §R-1 |
| All 15 required regression cases covered | ✅ | `tests/test_outcome_truth_round2_2.py::test_case01…case15` |

---

## 8. Exact commands and results (local only)

```bash
# 1. reproduce BEFORE (untouched baseline)
git worktree add /tmp/arion-before 8e490eff
python3 /tmp/arion-before/scripts/reproduce_false_success_round2_2.py --repo /tmp/arion-before
#    -> 8 false-success verdict(s) out of 8 cases

# 2. reproduce AFTER
python3 scripts/reproduce_false_success_round2_2.py --repo .
#    -> 0 false-success verdict(s) out of 8 cases

# 3. targeted suites
python3 -m pytest tests/test_outcome_truth_round2_2.py      # 29 passed
python3 -m pytest tests/test_redteam_outcome_chains.py      #  5 passed
python3 -m pytest tests/test_canonical_outcome_round2_1.py  # 16 passed (0 xfail)
python3 -m pytest tests/test_false_success_regression.py    #  6 passed
python3 -m pytest tests/test_step_skipped.py tests/test_replanning.py  # 15 passed

# 4. full suite
python3 -m pytest
#    -> 2226 passed, 2 skipped in 177.81s
```

**Local vs CI.** There is **no GitHub Actions workflow in this repository** —
`gh pr checks` returns nothing and the workflows API is empty. Every figure
above is a local run on Python 3.11.2. Treat all branch evidence (this one
included) as local-only until PR #27's CI lane lands.

---

## 9. Remaining limitations and integration risks

| # | Item | Severity | Owner |
| --- | --- | --- | --- |
| R-1 | **Resource substitution can satisfy a replanned goal whose target differs from its description** (goal postconditions unmodelled) | 🟡 High (design) | Central ADR |
| R-2 | Pre-ADR-060 episodes with `passed=[0]` and empty `unverifiable` are indistinguishable from verified successes | 🟢 Low (data debt) | memory owner |
| R-3 | A goal that keeps failing burns replans to `max_replans` before failing | 🟢 Low (cost) | follow-up: adopt the `work_skipped` blocker |
| I-1 | **Competing completion contract** on `arena/851b650e-arion` (8 shared files) — must not both merge | 🔴 Blocking | Central |
| I-2 | **Duplicate `test_false_success_regression.py`** on PR #29 (same path, different content) | 🟡 Blocking for PR #29 | Central |
| I-3 | `cognition/strategy.py` success-preference still reads goal-status outcomes rather than `task_outcome` | 🟢 Low | follow-up |
| I-4 | Four-way ADR-064 collision unchanged; this round adds no claim | 🔴 Blocking any merge | Central registry |
| I-5 | No CI lane — all evidence local | 🔴 Blocking for release | Central (PR #27) |

**Recommendation:** retain this patch; retain `docs/memory-promotion-contract.md`
as the shared contract; discard PR #29's memory guards and PR #27's competing
`skipped_work` predicate (adopt its blocker wording later); do **not** merge any
branch until I-1, I-2 and I-4 are resolved centrally.
