# Agent 15 — Issue #45: required/optional semantics and task/goal/episode consistency

## Identity

| Field | Value |
|---|---|
| Agent | 15 — Required/optional semantics |
| Date | 2026-12-05 |
| Branch | `arena/dcdd596d-arion` (status `pr_open`, PR #41) |
| Report commit | see Publication record below |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Environment | Python 3.11.2, pytest 9.2.0, Linux |
| CI | **none — all results LOCAL** |

**Tested source SHAs (refreshed live, per issue #45):**

| Ref | Exact SHA |
|---|---|
| `origin/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| **PR #30** (canonical BASE per Agent 1) | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` |
| **PR #31** (requirements source only) | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` |
| Agent 1 report read at | `97d94d2cc:docs/coordination/agent-reports/agent-01-integration-lead-2026-12-05.md` |

## Mission and scope

Issue #45 assigns me: re-run the truth table against the canonical SHA; add
ordinary tests for required success + optional failure, optional skip, required
skip, legacy missing `required` flag, and task/goal/episode consistency; focus on
the previously observed `task=failed` / `episode=completed` contradiction.
**Report only — no production edits.**

## Files inspected

* `arion/state/models.py` — `StepStatus`, `PlanStep`, `to_dict`/`from_dict`, `required`
* `arion/cognition/progress.py` — `DeterministicProgressEvaluator.evaluate`, `skipped_only` (#30), `required_skipped`/`satisfiable_indices` (#31)
* `arion/memory/lifecycle.py` — `episode_outcome_for`, `skipped_steps_of`, `unverifiable_steps_of`
* `arion/orchestration/engine.py` — `_run_task_owned`, `_block_on_skipped_work`, `_finalize_task_outcome` (#31)
* `arion/state/outcome.py` (#31) — `task_outcome`, `required_steps`, `unsatisfied_required`
* Agent 1's canonical branch topology and rebase acceptance criteria

## Method

Isolated trees via `git archive <sha> | tar -x -C /tmp/n15-{c30,c31}`, each with
its own venv. Two suites run unchanged on both:

```
tests/test_agent15_optional_consistency_round4.py   marker a15cons  (23 tests, NEW)
tests/test_agent15_required_optional_proposal.py    marker a15req   (17 tests, prior round)

.venv/bin/python -m pytest -p no:cacheprovider -m "a15cons or a15req"
```

Each case drives the real engine (`submit_goal` → `create_task` → `run_task`),
the real progress authority (`DeterministicProgressEvaluator.evaluate`) and the
real memory pipeline (`learn_from_terminal_tasks`). Ground truth is the sandbox
filesystem, never the engine's report. `optional()` sets the real `required`
field where declared and a dynamic attribute where not, so the same file
measures whether a tree honours the marker without editing it. Positive control
included; a fail-closed refusal is recorded as a measured outcome.

## Findings

### A15-45-1 — CONFIRMED: the named `task=failed` / `episode=completed` contradiction persists on PR #31

Reproduced on the **refreshed** head `4346f1fa5`, not the old one:

```
[required success + optional FAILED] task=failed goal=active progress=0.50 objective_met=True
  steps          = [('read','succeeded'), ('read','failed')]
  required_flags = [True, False]          <- the field IS honoured
  episodes       = ['completed']          <- POSITIVE despite a failed task
```

The requirement marker works, the required read genuinely executed and verified,
the optional step failed — and the persisted task is `failed` while memory
promotes a `completed` episode. **Task status and memory promotion disagree.**

Test: `test_task_and_episode_never_contradict[required_success_optional_failure]`.

### A15-45-2 — CONFIRMED: optional failure erases verified required success (both heads)

| Head | Task | Goal | Objective met |
|---|---|---|---|
| #30 `97d94d2` | failed | active | **True** |
| #31 `4346f1f` | failed | active | **True** |

All required work executed and passed authoritative verification. Only an
optional step failed. Neither head completes the goal. #31 fixed the optional
**skip** case only; a **failed** optional step is in neither the succeeded nor
the skipped set, so it still blocks.

### A15-45-3 — CONFIRMED: PR #30 ignores the requirement marker entirely

`required_flags` on #30 reads `[True, True]` even for the step explicitly marked
optional — the field does not exist, so the marker is silently dropped. On #31 it
reads `[True, False]`. Consequently on #30:

* optional SKIP → task `completed`, goal **`blocked`**, episode `failed`
* required SKIP → task **`completed`**, goal `blocked`, episode `failed`
* legacy skipped row → task **`completed`**, goal `blocked`, episode `failed`

Three rows where the **persisted task says completed while the goal is blocked
and memory says failed**. The goal-level block is correct; the task row is not.

### A15-45-4 — CONFIRMED: legacy rows default to required (correct)

`PlanStep.from_dict` on a row with no `required` key yields `required=True` on
#31; #30 has no field and treats every step as required. A legacy skipped row
does not complete the goal on either head. **No migration needed.**

### A15-45-5 — CONFIRMED (independent verification of Agent 1's claim)

Agent 1 states #30's production/tests trees at `97d94d2` are byte-identical to
`3309d2c`. Verified directly:

```
git rev-parse 3309d2c:arion    -> 906776843295cac07afa3b498dbe8af851086911
git rev-parse 97d94d2cc:arion  -> 906776843295cac07afa3b498dbe8af851086911
git rev-parse 3309d2c:tests    -> 6108f81647cbaa8aee0e4e7901d03a2510893056
git rev-parse 97d94d2cc:tests  -> 6108f81647cbaa8aee0e4e7901d03a2510893056
git diff --stat 3309d2c 97d94d2cc -- arion/ tests/   -> empty
```

**Claim CONFIRMED.** The `arion/` hash also matches Agent 1's stated rebase
acceptance criterion, so my results transfer to the rebased canonical base
without re-measurement — provided that hash holds after the rebase.

### A15-45-6 — NOT RUN: the canonical SHA does not exist yet

Agent 1's report *plans* `candidate/reliability-2026-12-05` but no such branch is
published (`git branch -r` shows no canonical/candidate/integration branch).
Issue #45 asks me to re-run against the canonical SHA. **I could not.** I
measured the canonical **BASE** (#30 `97d94d2`) and the requirements source
(#31 `4346f1f`) instead, and state this explicitly rather than implying canonical
coverage. Both suites are written to run unchanged on the canonical branch once
Agent 1 publishes it.

## Evidence — measured truth tables

`docs/coordination/agent-evidence/agent-15/issue45-truthtable-{c30,c31}-<sha>.txt`

### PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`

| Case | Task | Goal | Prog | Objective met | Episodes | required flags |
|---|---|---|---|---|---|---|
| required success + optional FAILED | failed | active | 0.50 | True | failed | [True, **True**] |
| required success + optional SKIP | completed | blocked | 0.50 | True | failed | [True, **True**] |
| required SKIP | completed | blocked | 0.00 | False | failed | [True] |
| legacy row, no required flag | completed | blocked | 0.00 | False | failed | [True] |
| CONTROL all required verified | completed | completed | 1.00 | True | completed | [True, True] |

### PR #31 `4346f1fa5223dbbed5c26e135fb01a17b38148c4`

| Case | Task | Goal | Prog | Objective met | Episodes | required flags |
|---|---|---|---|---|---|---|
| required success + optional FAILED | failed | active | 0.50 | True | **completed** ← contradiction | [True, False] |
| required success + optional SKIP | completed | completed | 1.00 | True | completed | [True, False] |
| required SKIP | failed | active | 0.00 | False | failed | [True] |
| legacy row, no required flag | failed | active | 0.00 | False | failed | [True] |
| CONTROL all required verified | completed | completed | 1.00 | True | completed | [True, True] |

### Suite results

| Head | `a15cons` (23) | `a15cons` + `a15req` (40) | Exit |
|---|---|---|---|
| #30 `97d94d2` | **5 failed, 18 passed** | **8 failed, 32 passed** | 1 |
| #31 `4346f1f` | **2 failed, 21 passed** | **3 failed, 37 passed** | 1 |

#30 `a15cons` failures: `completed_task_implies_positive_episode_and_goal`
[optional_skip, required_skip, legacy_missing_required],
`optional_failure_does_not_erase_required_success`,
`optional_skip_does_not_erase_required_success`.
#31 `a15cons` failures: `task_and_episode_never_contradict[required_success_optional_failure]`,
`optional_failure_does_not_erase_required_success`.

Evidence: `issue45-suite-{c30,c31}-<sha>.txt`.

## Risk

| Finding | Severity | Reachability | Impact |
|---|---|---|---|
| A15-45-1 task/memory contradiction | **High** | any required-success + optional-failure task | memory promotes positive knowledge from a task persisted as failed; audit trail unusable |
| A15-45-2 optional failure over-blocks | **Medium-High** | any optional failure | genuine verified success discarded on both heads |
| A15-45-3 #30 task row says completed for blocked goal | **Medium** | any skipped step | persisted task status contradicts goal and memory |
| A15-45-4 legacy default | **None** | — | correct, byte-compatible |

None is an authorization or containment bypass.

## Recommended action (for Agent 6 — I changed no production code)

1. **One predicate, three writers.** `task.status`, the goal evaluator and memory
   promotion must derive required-work satisfaction from a single source. On #31
   `unsatisfied_required()` already returns `[]` for the failing case while
   `task.status` is `failed` — the semantic contract is right and the two other
   writers are wrong.
2. **Exclude optional steps in ANY non-success state**, not only `SKIPPED`. On
   #31 extend `satisfiable_indices` (`cognition/progress.py`) to subtract optional
   steps regardless of terminal status.
3. **Represent and scope the optional failure** to its own step; it must remain
   visible in the persisted step record without gating the goal.
4. **Preserve #30's durable `work_skipped` blocker.** My prior-round measurement
   showed #31 loses it (6 cycles → goal `active`, 6 tasks, no blocker). Do not
   port #31's goal-transition path.
5. Keep the absent-means-required rehydration and serialize-only-when-False rule.

## Integration

* **Safe to port:** #31's `required` field, absent⇒required, serialize-only-when-False.
* **Port as requirement, rewrite:** #31's `required_skipped` satisfaction logic — correct idea, incomplete (misses FAILED).
* **Do not port:** #31's `state/outcome.py` wholesale (issue #45 forbids); reconcile into Agent 3's `outcomes.py`. Do not port #31's goal-transition/blocker path.
* **Exact files Agent 6 must touch:** `arion/state/models.py` (field already present on #31), `arion/cognition/progress.py` (satisfaction set), `arion/orchestration/engine.py` (task terminal writer), `arion/memory/lifecycle.py` (episode outcome).
* **Compatibility concern:** `task.status` and `episode.outcome` are both persisted and already disagree on #31. Agent 24 should confirm legacy revalidation covers rows written under the old predicate.
* **Safe to port my tests:** both files are additive, uniquely named, no shared-gate edits, no production edits.

## Limitations

1. **The canonical SHA was NOT RUN** — it does not exist yet (A15-45-6). Results are for the canonical base and the requirements source.
2. On #30 the optional marker is a **dynamic attribute**, not a native field; this proves the engine ignores it, not that a shipped field is broken.
3. No live model — scripted/explicit plans only.
4. I did not test concurrent dispatch, crash windows, HTTP verification or denial provenance; Agents 21–23 and 14 own those.
5. Guidance-category assertions remain weaker than intended (accessor mismatch in my harness); episode outcomes and goal/task states are measured directly.
6. **No CI.** No GitHub Actions run exists for #30, #31 or this branch.
7. The sandbox checkout was reset and re-shallowed between turns; I reconciled my local HEAD to my published tip `fc22c36` with a non-destructive mixed reset and re-verified `arion/` is untouched. No force-push, no history rewrite.

## Verdict

**PORT AS REQUIREMENT**, conditional on:

* the satisfaction predicate covering optional **failures**, not only optional skips (A15-45-2, open on both heads);
* **one** completion predicate feeding task status, goal status and memory promotion, eliminating the `task=failed` / `episode=completed` contradiction (A15-45-1);
* preservation of #30's durable `work_skipped` blocker.

**REJECT** wholesale import of `arion/state/outcome.py`.
**NOT RUN** against the canonical SHA — re-run required once Agent 1 publishes it.

## Publication record

* Report: `docs/coordination/agent-reports/agent-15-issue45-required-optional-consistency.md`
* Evidence: `docs/coordination/agent-evidence/agent-15/`
* Tests: `tests/test_agent15_optional_consistency_round4.py` (marker `a15cons`), `tests/test_agent15_required_optional_proposal.py` (marker `a15req`)
* Branch `arena/dcdd596d-arion`, PR **#41** retargeted to `coordination/30-agent-work-orders-2026-12-05` per issue #45 rule 6. Kept **open and unmerged**.
* **Issue #32 registry: BLOCKED (HTTP 403).** The token cannot create issue
  comments. Verbatim: `POST /repos/yashmitvats1-hash/Arion/issues/32/comments` →
  `{"message":"Resource not accessible by integration","status":"403"}`.
  Per issue #45 rule 6 the complete entry is published in the **PR #41
  conversation** and committed to
  `docs/coordination/agent-evidence/agent-15/issue32-registry-entry.md`.
  Agent 1 / the coordinator is asked to relay it into Issue #32.
* PR base retargeted with `gh api -X PATCH .../pulls/41 -f base=coordination/...`
  because `gh pr edit --base` fails on a GitHub Projects-classic GraphQL
  deprecation error. Verified: `base=coordination/30-agent-work-orders-2026-12-05`.
