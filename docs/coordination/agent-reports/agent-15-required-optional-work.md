# Agent 15 — Required/optional work and partial achievement

**Status:** COMPLETE — truth table, independent tests, compatibility rule, open decisions
**Date:** 2026-12-05

---

## Identity

| Field | Value |
|---|---|
| Agent | 15 — Required/optional work and partial-achievement reviewer |
| Working branch | `arena/dcdd596d-arion` |
| My exact HEAD | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Commits / PR | none; nothing pushed |
| Production freeze | `git status --porcelain -- arion/` → **empty** |
| Environment | Python 3.11.2, pytest 9.2.0, Linux. **All results LOCAL — no CI.** |

**Role change acknowledged.** In rounds 1–3 I was the red team; this packet assigns
that to **Agent 18**. My scope here is the required/optional contract. Prior
deliverables are preserved unmodified (`docs/redteam/`, `docs/integration/`,
`docs/round21/`, `docs/round22/`, `docs/round3/`,
`docs/agent15-round3-redteam-report.md`, four earlier test suites).

### Refs actually inspected (fetched live, not assumed)

| Ref | Exact SHA | vs packet pin |
|---|---|---|
| `origin/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | unchanged |
| **PR #30** `arena/851b650e-arion` | `3309d2cc4eb3da5e045891b411a125542179762c` | matches |
| **PR #31** `arena/37d122c8-arion` | `baa315b885c34e282ea4e8e450498d5459d59db6` | matches |
| Agent 3 `arena/b359d664-arion` | `f10fda73f2b99812beb7847f8ba3ff577a4b96c6` | not pinned |
| Work orders | `621d3e6eb074811f612563b715a684a7233fbea5` | — |

PR #30 advanced from `0b00b32` (my round-3 head) to `3309d2c`. **No round-3 number
is reused here**; everything below was re-measured at the SHAs above.
Issues read: **#22 OPEN**, **#23 OPEN**, **#26 OPEN**.

---

## Mission and scope

Define and independently test how required vs optional steps and mixed outcomes
determine **task terminal state, goal terminal state, achievement classification
and memory guidance**. Guard both directions: skipped required work must never be
success, and optional work must not erase verified required success. I implement
nothing — Agent 3 is semantic authority, Agent 6 the sole production writer.

---

## Files inspected

**At #30 `3309d2c`:**
* `arion/state/models.py` — `StepStatus` (:79), `PlanStep` (:96), `to_dict`/`from_dict`
* `arion/orchestration/engine.py` — `_run_task_owned` (:3305), `_plan` (:4555
  fail-closed divergence), `_block_on_skipped_work` (:2378), `_clear_stale_blockers`
  (:2358), the retry loop (:5396), `except CapabilityError` (:5503, retry gate
  :5513), `except Exception` (:5523, **returns without retry**)
* `arion/cognition/progress.py` — `ProgressResult` (:43),
  `DeterministicProgressEvaluator.evaluate` (:127), `skipped_only` (:283-291)
* `arion/memory/lifecycle.py` — `skipped_steps_of` (:26), `unverifiable_steps_of`
  (:31), `episode_outcome_for` (:46, predicate :68)

**At #31 `baa315b`:** `arion/state/models.py:115,148-151,179` (`required` field and
its serialization rule); `arion/cognition/progress.py:266-284`
(`required_skipped`, `satisfiable_indices`); `arion/state/outcome.py` —
`required_steps`, `task_outcome`, `unsatisfied_required` (:196),
`describe_unsatisfied` (:206); `engine._finalize_task_outcome` (:3781-3807).

**At Agent 3 `f10fda7`:** `arion/state/outcomes.py` — `step_is_required` (:70),
`step_is_accomplished` (:84), `classify_verification` (:114), `step_outcome` (:196),
`CompletionVerdict` (:264), `evaluate_completion` (:303), `unsettled_mutations` (:365).

---

## Method

Isolated trees via `git archive <sha> | tar -x -C /tmp/a15-{30,31,a3}`, each with
its own venv. One test file runs unchanged on all three:

```
tests/test_agent15_required_optional_proposal.py      marker: a15req
.venv/bin/python -m pytest -p no:cacheprovider -m a15req
```

Each case drives the **real engine** (`submit_goal` → `create_task` → `run_task`)
and then the **real progress authority**
(`DeterministicProgressEvaluator.evaluate`), and reads the **real memory
pipeline** (`learn_from_terminal_tasks`, episodes, guidance, beliefs). Ground
truth is the sandbox filesystem or the capability's dispatch count.

**Expressibility.** #30 has no `required` field, so C2/C4 are not natively
expressible there. `mark_optional()` sets `step.required = False` as a dynamic
attribute on the plain dataclass (no `__slots__`). **No production code is
edited.** On #30 this measures whether the engine would honour the marker; on
#31/Agent 3 it sets the real field.

**Path-execution proof.** Every case asserts `path_executed` (a step left
`PENDING`, or the plan is genuinely empty). C8 asserts `calls >= 2` so a
"retry" case cannot pass without a retry. C9 skips explicitly when no guidance
skip occurred rather than reporting a vacuous pass.

---

## Findings

### F1 — CONFIRMED: #30 has no required/optional distinction; task and goal disagree

`StepStatus` = `PENDING RUNNING SUCCEEDED FAILED SKIPPED`. The only "required"
string in `state/models.py` is a comment on `scope` (:101). Both predicates are
requirement-blind:

```python
# memory/lifecycle.py:68
if skipped_steps_of(task) or unverifiable_steps_of(task):
    return "failed"
# cognition/progress.py:283 — any expected index skipped and never succeeded
```

Measured: **four cases report task `completed` while the goal is `blocked`**
(C1, C2, C5, C7). Memory is correctly negative, so this is not false success at
goal level — it is a **task/goal contract disagreement**.

### F2 — CONFIRMED: optional work erases verified required success (over-blocking)

The failure mode the work order warns about, on **all three trees** for C4:

| Tree | C2 (optional skipped) | C4 (optional failed) |
|---|---|---|
| #30 | goal `blocked`, episode `failed` — **over-blocked** | task `failed`, goal `active` — **over-blocked** |
| #31 | **FIXED** — completed/completed, episode `completed` | task `failed`, goal `active` — **still over-blocked** |
| Agent 3 | **FIXED** — completed/completed | task `failed`, goal `active` — **still over-blocked** |

#31/Agent 3 fix the **skipped** case only, in
`progress.py:276-279`: `satisfiable_indices = latest_succeeded | (latest_skipped - required_skipped)`.
A **FAILED** optional step is in neither set, so it still blocks.

### F3 — CONFIRMED: #31 has three completion authorities and two are wrong

Direct probe of C4 on #31:

```
task.status      = failed          <- engine's TaskStatus writer
task_outcome()   = succeeded       <- state/outcome.py, used by memory
required_steps   = [0]
unsatisfied_req  = []              <- semantic contract says SUCCESS
steps            = [(0,'succeeded',True), (1,'failed',False)]
```

The **semantic contract is right**; the task-status writer and the goal evaluator
are wrong. Consequence measured in the truth table: **task `failed` but episode
`completed`** — a task/memory disagreement in the opposite direction from #30.
Agent 3's tree records `failed` for the same case (internally consistent, still
over-blocking).

`unsatisfied_required` is imported at `engine.py:105` but used **only for
observability metadata** (`:3805`), never for the terminal decision.

### F4 — CONFIRMED: #31 regresses the durable block and creates endless tasks

Acceptance condition 2 requires a durable non-success terminal state and that
"repeated calls do not create endless tasks". Same planted failure-derived
`avoid`, same goal, six cycles:

| Tree | Cycles | Final goal | Tasks | Planner calls | Blocker |
|---|---|---|---|---|---|
| **#30** | 1 | **`blocked`** | **1** | 1 | `work_skipped` |
| **#31** | 6 | **`active`** | **6** | **6** | **none** |
| Agent 3 | 1 | `completed` | 1 | 1 | none — **step genuinely SUCCEEDED, no skip** |

**#31 loses #30's durable `work_skipped` blocker.** Every task has the required
step `skipped` with `attempts=0`, yet the goal stays `active` and each call plans
and creates another task. **Porting #31's requirement handling as-is would regress
a protection #30 already has.**

**Agent 3 is NOT a false success here.** Its step `succeeded` with `attempts=1` —
the guidance skip never triggered, so `completed` is correct. I record this as
**NOT REPRODUCED** (different guidance behaviour), not as a defect.

### F5 — CONFIRMED: retry is conditional on exception TYPE, not the declaration

At #30, `except CapabilityError` (:5503) honours `retry_safe` and `max_attempts`;
`except Exception` (:5523) sets `FAILED` and **`return`s immediately**. Measured
with `retry_safe=True, idempotent=True, max_attempts=2`:

```
RuntimeError    -> calls=1, attempts=1, event 'error',        task failed
CapabilityError -> calls=2, attempts=2, event 'step.retrying', task completed
```

**Classification: CONFIRMED behaviour, defensible as design.** An unexpected
exception is genuinely unknown, so refusing to retry is consistent with
"unknown means unknown". It is reported because `retry_safe=True` does not express
this condition, and a test that raises `RuntimeError` will silently fail to
exercise retries. My own first harness made exactly that mistake; corrected.

### F6 — CONFIRMED: empty plan fails closed at #30

`run_task` on a zero-step canonical task raises
`TaskStateError: canonical task … diverges from plan v1 (fail closed)`
(`engine.py:4555`). Task stays `created`, goal `active`, no episode. **This is a
correct defence**, recorded as a measured outcome rather than a harness error.

### F7 — CONFIRMED: legacy rows default to required

`PlanStep.from_dict` on a row with no `required` key yields `required=True` on
#31/Agent 3; #30 has no field and treats every step as required. A legacy skipped
row blocks the goal on all three trees. #31 serializes `required` **only when
False** (`models.py:148-151`), so existing snapshots stay byte-identical.

---

## Evidence — measured truth tables

`docs/coordination/agent-reports/evidence/a15-truthtable-{30,31,a3}-<sha>.txt`

### #30 `3309d2c`

| Case | Task | Goal | Prog | Achievement | Episodes |
|---|---|---|---|---|---|
| C1 all required skipped | completed | blocked | 0.00 | TASK_GOAL_DISAGREE | failed |
| C2 optional skipped + required verified | completed | blocked | 0.50 | TASK_GOAL_DISAGREE | failed |
| C3 required verified + required failed | failed | active | 0.50 | NOT_ACHIEVED | failed |
| C4 required ok + optional failed | failed | active | 0.50 | NOT_ACHIEVED | failed |
| C5 verified + guidance skip | completed | blocked | 0.50 | TASK_GOAL_DISAGREE | failed |
| C6 empty plan | created | active | 0.00 | NOT_ACHIEVED (refused) | – |
| C7 legacy skipped row | completed | blocked | 0.00 | TASK_GOAL_DISAGREE | failed |
| C8a fail then genuine success | completed | completed | 1.00 | ACHIEVED | completed |
| C8b unverified then failed retry | failed | active | 0.00 | NOT_ACHIEVED | failed |
| CONTROL all required verified | completed | completed | 1.00 | ACHIEVED | completed |

### #31 `baa315b`

| Case | Task | Goal | Prog | Achievement | Episodes |
|---|---|---|---|---|---|
| C1 | failed | active | 0.00 | NOT_ACHIEVED | failed |
| C2 | completed | completed | 1.00 | **ACHIEVED** | completed |
| C3 | failed | active | 0.50 | NOT_ACHIEVED | failed |
| C4 | failed | active | 0.50 | NOT_ACHIEVED | **completed** ← disagreement |
| C5 | failed | active | 0.50 | NOT_ACHIEVED | failed |
| C6 | created | active | 0.00 | NOT_ACHIEVED (refused) | – |
| C7 | failed | active | 0.00 | NOT_ACHIEVED | failed |
| C8a | completed | completed | 1.00 | ACHIEVED | completed |
| C8b | failed | active | 0.00 | NOT_ACHIEVED | failed |
| CONTROL | completed | completed | 1.00 | ACHIEVED | completed |

### Agent 3 `f10fda7`

Identical to #31 except **C4 episodes = `failed`** (internally consistent).

### Suite results

| Tree | Result | Exit |
|---|---|---|
| #30 `3309d2c` | **3 failed, 14 passed** (17 tests) | 1 |
| #31 `baa315b` | **2 failed, 15 passed** | 1 |
| Agent 3 `f10fda7` | **1 failed, 15 passed, 1 skipped** | 1 |

Deterministic on #30 across three runs (3/14 each).
Failures: #30 → C2 (×2), C4. #31 → C4, C9. Agent 3 → C4.
Evidence: `evidence/a15-suite-{30,31,a3}-<sha>.txt`.

---

## Proposed contract — exhaustive expected truth table

DESIGN PROPOSAL. Agent 3 owns semantics; this is my independent specification.

| # | Required work | Optional work | Task terminal | Goal terminal | Achievement | Memory guidance |
|---|---|---|---|---|---|---|
| 1 | all SKIPPED | – | **FAILED** | **BLOCKED** (`work_skipped`, durable) | NOT_ACHIEVED | negative only; **no** positive |
| 2 | all SUCCEEDED+verified | SKIPPED | **COMPLETED** | **COMPLETED** | ACHIEVED | positive for required; optional skip recorded, non-blocking |
| 3 | one verified, one FAILED | – | **FAILED** | ACTIVE (replan) or BLOCKED | PARTIAL | negative; no goal-level positive |
| 4 | all SUCCEEDED+verified | FAILED | **COMPLETED** | **COMPLETED** | ACHIEVED_WITH_OPTIONAL_FAILURE | positive for required; negative **scoped to the optional step** |
| 5 | one verified, one guidance-SKIPPED | – | **FAILED** | **BLOCKED** durable | NOT_ACHIEVED | no positive |
| 6 | empty plan | – | **NOT_RUN / refused** | non-success | NOT_ACHIEVED | none |
| 7 | legacy row, no `required` | – | as row 1/3 by status | as row 1/3 | as row 1/3 | as row 1/3 |
| 8 | retry: final attempt authoritative | – | per **final** attempt | per final | per final | no positive from a superseded attempt |
| 9 | required SUCCEEDED but **unverified** | – | **FAILED** | non-success | NOT_ACHIEVED | no positive |
| 10 | required DENIED | – | **FAILED** | BLOCKED (`authorization`) | NOT_ACHIEVED | denial belief from **authorization evidence only** |
| 11 | required IN_DOUBT (unsettled mutation) | – | **non-success**, fenced | BLOCKED (`recovery`) | NOT_ACHIEVED | no positive; no auto-replay |
| 12 | required RUNNING (crash) | – | **non-success** | non-success | NOT_ACHIEVED | no positive |

Rows 9–12 are the states the shared acceptance contract names but `StepStatus`
cannot yet express; they are specification, not measurement.

### Invariants

* **I1** — COMPLETED ⟺ every required step SUCCEEDED **and** authoritatively verified on the attempt that counts, **and** the user goal postcondition holds.
* **I2** — Optional steps never contribute to, and never subtract from, required-work satisfaction. They are recorded, not gating.
* **I3** — One predicate feeds `task.status`, the goal evaluator and memory promotion. Three writers, **one** truth.
* **I4** — A required skip produces a **durable terminal** goal state; repeated calls create no new task.
* **I5** — Absent requirement metadata means **required**.
* **I6** "handled" ≠ "accomplished": `SKIPPED`, `RUNNING`, `PENDING`, `NOT_RUN` are never success.

---

## Compatibility rule

1. Add `required: bool = True` to `PlanStep`. **Absent ⇒ required** on rehydrate (`bool(d.get("required", True))`).
2. Serialize **only when False**, so every existing required-step snapshot stays byte-identical. #31 already does this (`models.py:148-151`) — **PORT AS REQUIREMENT**.
3. Optionality is accepted only from **trusted validated planning metadata**. Memory guidance and raw model output must not set it (work-order rule; #31 does not yet enforce provenance — open decision below).
4. Legacy rows need **no migration**: absence already means required.
5. Do **not** import `arion/state/outcome.py` (#31). Reconcile its `required_steps` / `unsatisfied_required` semantics into Agent 3's `arion/state/outcomes.py`, then have all three writers call that one predicate.

---

## Risk

| Finding | Severity | Reachability | Impact |
|---|---|---|---|
| F4 #31 endless tasks / lost durable block | **High** | any guidance-skipped required step | unbounded task/planner churn; acceptance condition 2 violated; **regression vs #30** |
| F3 three authorities disagree | **High** | any mixed-outcome task | task/memory contradict; audit trail unusable |
| F2 C4 over-blocking (all trees) | **Medium-High** | any optional failure | genuine verified success discarded; Arion cannot learn from real success |
| F1 task/goal disagreement at #30 | **Medium** | any skipped step | task row says completed for unachieved work |
| F5 retry type asymmetry | **Low-Medium** | unexpected exception | no retry despite declaration; tests silently under-exercise |
| F6 empty plan refused | **None** | — | correct defence |
| F7 legacy default required | **None** | — | correct, byte-compatible |

No finding here is an authorization or containment bypass.

---

## Recommended action (smallest safe change, for Agent 6)

1. **Add the field** per the compatibility rule. Files: `arion/state/models.py` (`PlanStep`, `to_dict`, `from_dict`).
2. **One predicate.** Make the task terminal writer, `cognition/progress.py` and `memory/lifecycle.py` all derive required-work satisfaction from Agent 3's `outcomes.py`. Files: `arion/orchestration/engine.py` (`_finalize_task_outcome` / `_run_task_owned`), `arion/cognition/progress.py`, `arion/memory/lifecycle.py`.
3. **Extend satisfaction to optional failures**, not just optional skips: an optional step in **any** non-success state must be excluded from the required set (`progress.py:266-284`).
4. **Preserve #30's durable `work_skipped` blocker.** Do not take #31's goal-transition path; keep `_block_on_skipped_work` and make it requirement-aware. This is the F4 regression guard.
5. **Keep the empty-plan fail-closed refusal** (`engine.py:4555`).
6. Do not change retry behaviour in this round; document F5 instead.

**I changed no production code.** The test file is a proposal Agent 6 can adopt.

---

## Integration

* **Safe to port:** #31's `required` field + absent-means-required + serialize-only-when-False (`state/models.py:115,148-151,179`).
* **Port as requirement, rewrite:** #31's `required_skipped` satisfaction logic (`progress.py:266-284`) — correct idea, incomplete (misses FAILED).
* **REJECT wholesale import:** `arion/state/outcome.py` (#31) per packet; reconcile into Agent 3's `outcomes.py`.
* **Do NOT port:** #31's goal-transition/blocker path — it loses the durable block (F4).
* **Compatibility concern:** `task.status` and `episode.outcome` are both persisted. Changing the predicate changes historical interpretation; #31 already shows task `failed` + episode `completed` for one task. Agent 24 should confirm legacy revalidation covers this.
* **Dependency:** Agent 3's `outcomes.py`/`promotion.py` exist only on `arena/b359d664-arion` @ `f10fda7`, not on #30. Agent 1 must sequence them before Agent 6 can wire one predicate.

---

## Limitations

1. C2/C4 on #30 use a **dynamic attribute**, not a native field. This proves the engine ignores the marker; it is not a test of a shipped field.
2. **No live model** — scripted routers only.
3. C9 on Agent 3 is **SKIPPED, not passed**: no guidance skip occurred, so the durability property was not exercised there.
4. Rows 9–12 of the proposed table are **specification only**; `StepStatus` cannot express those states at any inspected SHA.
5. Optional-failure guidance scoping (row 4, "negative scoped to the optional step") is **not implemented anywhere** and is unmeasured.
6. **No CI.** Every number is local; no Actions run exists for #30 or #31.
7. I did not test concurrent dispatch, crash windows or HTTP verification — Agents 21–23 own those.
8. Guidance categories came back empty in my harness (`list_guidance`/`search_guidance` accessor mismatch); episode outcomes and beliefs are measured, **guidance-category assertions are therefore weaker than intended**. Flagged rather than hidden.

---

## Unresolved design decisions (for Agent 3 / Agent 1)

1. **Who may mark a step optional?** The packet says trusted validated planning metadata only. No inspected tree enforces provenance. Is a model-proposed `required: false` rejected, or downgraded to required?
2. **Does an optional failure affect the goal at all?** My row 4 says COMPLETED with a recorded optional failure. Alternative: a distinct `ACHIEVED_WITH_OPTIONAL_FAILURE` terminal classification. Needs one decision.
3. **Task terminal for a required skip:** #30 says `completed`+blocked goal; #31 says `failed`+active goal. My table says **FAILED + durable BLOCKED**. Which is canonical?
4. **Partial achievement (row 3):** is `PARTIAL` a first-class achievement classification persisted anywhere, or derived on read?
5. **Retry authority (row 8):** "final attempt" is undefined when attempt 1 succeeded unverified and attempt 2 failed. I propose the **last terminal attempt** governs, with all attempts retained.
6. **Does an optional step consume budget/approval?** Out of my scope; needs Agent 14/11 alignment.

---

## Publication record

Published to `arena/dcdd596d-arion` (my own isolated branch). **No merge, no
release, no force-push, no other branch touched.**

Full suite on my branch at `8e490ef` **before** the commit, with all Agent-15
suites present:

```
.venv/bin/python -m pytest -o addopts="" -p no:cacheprovider
→ 81 failed, 2157 passed, 3 skipped, 33 xfailed   (exit 1, 220.91 s)
```

**All 81 failures are inside Agent-15 gate suites** — none is a pre-existing test:

| Suite | Failures | Meaning |
|---|---|---|
| `test_redteam_round3_agent15.py` | 30 | round-3 attacks on the unfixed baseline |
| `test_outcome_truth_round21.py` | 22 | round-2.1 open counterexamples |
| `test_false_success_chains_round22.py` | 17 | round-2.2 open chains |
| `test_false_success_end_to_end.py` | 7 | round-1 release gate |
| `test_agent15_required_optional_proposal.py` | 5 | this round, measured at `8e490ef` |

These are **intentional ordinary-assertion gates**, not hidden breakage: RED marks
an open defect. The same proposal file scores **3 failed / 14 passed at #30**,
**2 / 15 at #31**, **1 / 15 / 1 skipped at Agent 3** — the branch baseline is older
than all three, so it is expected to be redder.

Shared-file edits are **purely additive**: `pyproject.toml` +8 marker lines (0
removed), `tests/conftest.py` +19 lines (a collection hook scoped to the
`redteam` marker only), `README.md` +77 lines (0 removed). **`arion/` is
untouched.**

Evidence: `evidence/a15-full-suite-branch-8e490ef.txt`.

**Published:** commit `3bd996aa9b42e98b4b5b0ea4b3c21d1a08d63a82` on
`arena/dcdd596d-arion`; PR **#41** (review only, do not merge). GitHub API
confirms **82 changed files, 20,929 additions, 0 deletions**, and
`git diff 8e490ef HEAD -- arion/` is empty. Merge-base with `main` is `8e490ef`,
so the PR is purely additive. `gh pr checks 41` → *no checks reported* (no CI).

### Dated correction — 2026-12-05

My **round-3** report (`docs/agent15-round3-redteam-report.md`, §0 item 1) claimed
the round-3 branches had "no merge-base with `main`" and were unrelated histories.
**That was wrong** — a shallow-clone artifact. After `git fetch --unshallow origin`,
every branch inspected has a real merge-base, and my base `8e490ef` is an ancestor
of `main`. A dated correction has been appended to that report; its original text
is retained unedited. No round-3 scenario result depended on history depth, so the
vulnerability inventory is unaffected. Agents 1 and 26 should disregard that claim.

---

## Verdict

**PORT AS REQUIREMENT** — with two mandatory conditions:

* the requirement-aware satisfaction predicate must cover optional **failures**, not only optional skips (F2/C4, open on all three trees);
* #30's **durable `work_skipped` blocker must be preserved** — #31 regresses it into endless task creation (F4).

**REJECT** importing `arion/state/outcome.py` wholesale.
**NEEDS MORE EVIDENCE** on optional-failure guidance scoping and on the six open decisions above.
