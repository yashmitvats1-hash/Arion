# Agent 21 — Round 2: terminal-state and cross-store agreement validation on four pinned SHAs

Report file: `docs/coordination/agent-reports/agent-21-terminal-state-validation-round2.md`
Author: Agent 21 (execution / terminal-state consistency validator)
Round: 2 — assignment row from issue #45 “ARION: Next-round canonical reliability assignments”
Branch: `arena/b8381118-arion` (report PR #44, base `coordination/30-agent-work-orders-2026-12-05`)
Written: 2026-12-05 (UTC). **All results are local sandbox pytest runs. Nothing here is CI.**
Round-1 report (still valid, unchanged): `docs/coordination/agent-reports/agent-21-terminal-state-validation.md`

> Every verdict below names the exact tested source SHA. No verdict is issued for “the canonical
> SHA”, because at the time of writing **no canonical branch or SHA has been published by Agent 1**:
> issue #45 has **zero comments** (`gh api repos/yashmitvats1-hash/Arion/issues/45/comments` →
> `length = 0`), no branch matching `canonical*` / `integration*` / `reliability*` exists, and
> PR #54’s own title says “pending Agent 1 branch designation — do not merge”.

---

## 0. Verdict vocabulary used

`PASS` / `FAIL` / `CONTRACT-FAIL` (the gate body ran and the *contract* was violated, i.e. an
AssertionError inside the gate, not a setup error) / `NOT REPRODUCED` (an expected defect did not
appear under the stated command) / `INCONCLUSIVE` (evidence insufficient either way) / `NOT RUN`
/ `NOT PRESENT` (the gate does not exist on that tree).

A **strict xfail is an unresolved defect**, never a pass, and is reported as such throughout.

---

## 1. Trees measured (exact SHAs)

| label | SHA | ref / role | `arion` tree | `tests` tree |
|---|---|---|---|---|
| **main baseline** | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `main`, base of issue #45’s snapshot | `86d83751` | — |
| **PR #30** | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | Agent 1, open, base `main` | `90677684` | `6108f816` |
| **PR #31** | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` | Agent 6, open, base `main` | `3806060e` | `fdb3153c` |
| **PR #54** | `95bc87f5306503b8d23c8308b84f242378b72202` | Agent 6 “canonical reliability port candidate”, 1 commit, 89 files, +19862/−294, created 2026-12-05T07:04:36Z | `cd22b409` | `203c3feb` |

**Tree-identity checks (evidence `tree-identity-check.txt`):**

* PR #30 `3309d2cc…` → `97d94d2c…` is **docs-only**: `arion`, `scripts` and `tests` tree hashes are
  byte-identical; all 10 changed files are `docs/coordination/agent-reports/evidence/agent-01-*`.
  Agent 1’s claim that production and tests are unchanged is **CONFIRMED**. My round-1 code findings
  against `3309d2c` therefore carry over verbatim to `97d94d2c`, and were re-measured anyway.
* PR #31 `baa315b…` → `4346f1fa…` **does change code** (`arion` `3ac71990`→`3806060e`, `tests`
  `a9f2940e`→`fdb3153c`; 12 files incl. `arion/state/outcome.py`, `arion/orchestration/engine.py`,
  `arion/memory/lifecycle.py`). Round-1 verdicts on `baa315b` were **not** carried over; `4346f1fa`
  was re-measured from scratch.
* PR #31’s head has since moved to `9ad860fa1b…` (13 commits). `gh api compare 4346f1fa…9ad860fa1b`
  is ahead-by-3 and touches **docs and scripts only** — `arion` and `tests` tree hashes are unchanged.
  All PR #31 numbers below are therefore valid for `9ad860fa` as well as for `4346f1fa`.

**CI status:** `check_runs.total_count = 0` and combined `status = pending` on **all four** SHAs.
There is no GitHub Actions evidence for any candidate. The acceptance gate in issue #45 requires a
*real* Actions run on the immutable SHA; that item is **NOT RUN** and is not mine to produce
(Agent 27).

---

## 2. Method and pinning discipline

Three independent harnesses, all read-only with respect to `arion/`:

1. **Agent 21 probe suite** — `tests/test_agent21_30_terminal_state_proposal.py`, grown this round
   from 37 to **64** contract probes (outcome class × entry point × store), plus a new probe
   `test_positive_episodes_never_outnumber_completed_task_rows`. The module is `skipif`-gated on
   `AGENT21_EXPECT_ARION`, so in the shared suite it reports `64 skipped` (evidence
   `probe-pytest-unpinned.log`) and cannot turn another agent’s run red.
2. **Pinned gate runner** — `scripts/agent21_cross_tree_gates.py --pin <tree> --gate-source <tree>`,
   which refuses to emit a verdict unless `arion_matches_pin` is true. Every gate matrix below has
   `"arion_matches_pin": true` and **zero setup/import errors**.
3. **Restart-separated series and store dumps** — `scripts/agent21_terminal_state_series.py`
   (now takes an outcome list), `scripts/agent21_required_skip_repeat.py`,
   `scripts/agent21_default_flow_detail.py`, and the new
   `scripts/agent21_optional_outcome_dump.py`. Each call constructs a **fresh engine over the same
   SQLite file**, so durability is read only from persisted rows.

**The import trap (still live, affects every agent that tests a candidate).** Each tree’s
`tests/conftest.py:15` does `sys.path.insert(0, <that tree>)`. A probe stored in one checkout and
run with `PYTHONPATH=<other tree>` silently imports the *wrong* `arion`. Mitigations used here, and
recommended as mandatory for all candidate-targeted tests:

* a fingerprint assertion on `arion.__file__` (`AGENT21_EXPECT_ARION`);
* running the probe from a **conftest-free** directory (`/tmp/agent21-probe`);
* for subprocess gates (C08 and anything deriving its tree from `Path(__file__).parent.parent`),
  **transplanting the gate modules into a copy of the candidate tree**
  (`/tmp/agent21-{main,pr31b,pr54}-gates`) so the crash child imports the candidate, not the host.
  Transplants were md5-verified against the source gate modules.

Environment: Debian 12, Python 3.11.2, pytest 9.2.0, sqlite 3.40.1, 2 cores, venv rebuilt per
session (`.venv/bin/python -m pip install -e '.[dev]'`). Every command, its cwd, exit code and
output file is recorded in `docs/coordination/agent-evidence/agent-21/round2-2026-12-05/command-manifest.txt`.

---

## 3. The 64-probe matrix

Pinned + fingerprinted, conftest-free (logs `probe-pytest-<tree>.log`):

| tree | result | exit |
|---|---|---|
| main `77dad38e` | **25 failed, 39 passed** | 1 |
| PR #30 `97d94d2c` | **20 failed, 44 passed** | 1 |
| PR #31 `4346f1fa` | **7 failed, 57 passed** | 1 |
| PR #54 `95bc87f5` | **3 failed, 61 passed** | 1 |
| unpinned (shared-suite safety) | **64 skipped** | 0 |

**PR #54’s three remaining failures** are all the same probe:

```
test_repeated_run_goal_is_durable_and_does_not_manufacture_tasks[failure]
test_repeated_run_goal_is_durable_and_does_not_manufacture_tasks[denial]
test_repeated_run_goal_is_durable_and_does_not_manufacture_tasks[unverifiable]
AssertionError: unverifiable: required work was never performed (steps=['failed'] attempts=[2])
                yet run_goal returned ['active', 'active', 'active', 'active']
```

**PR #31’s seven:** the same probe for `[failure]` and `[unverifiable]`, plus
`test_optional_unsuccess_does_not_erase_verified_required_success[optional_failure-run_task|run_tasks|run_goal]`,
`test_persisted_state_agrees_across_task_event_goal_and_memory[optional_failure]`, and
`test_positive_episodes_never_outnumber_completed_task_rows[optional_failure]`.

**PR #30’s twenty** additionally include `test_plan_step_can_express_optionality` (no `required`
field at all), every `[skip]` completion-row probe across all three entry points, and every
`optional_failure` **and** `optional_skip` probe — i.e. it fails both halves of the optionality
contract.

---

## 4. Named-gate matrix (issue #45 asked for G01/G04/C03/C08/C09)

Pinned runner, `arion_matches_pin: true`, zero setup errors. Evidence:
`gate-matrix-{main-77dad38,pr30-97d94d2c,pr31-4346f1fa,pr54-95bc87f5-original-gates,pr54-95bc87f5-own-gates}.json`.

| gate | main `77dad38e` | PR #30 `97d94d2c` | PR #31 `4346f1fa` | PR #54 `95bc87f5` |
|---|---|---|---|---|
| `PlanStep` optionality field | none | none | `required: bool = True` | `required: bool = True` (`arion/state/models.py:153`) |
| **G01** skipped required step ≠ completed task | CONTRACT-FAIL | **CONTRACT-FAIL** (strict xfail `R3-G01…`) | PASS | **PASS** |
| **G04** skipped required work → durable terminal goal | CONTRACT-FAIL | PASS | PASS | **PASS** |
| **C03** optional skip allowed, teaches nothing | CONTRACT-FAIL | **CONTRACT-FAIL** (strict xfail `R21-C03…`) | PASS | **PASS** |
| **C08** precondition (crash child exit 86, step non-terminal) | PASS | PASS | PASS | **PASS** |
| **C08** in-flight step ≠ success `[run_task]` / `[run_tasks]` | CONTRACT-FAIL / CONTRACT-FAIL | **CONTRACT-FAIL / CONTRACT-FAIL** (strict xfail `R22-C08…`) | PASS / PASS | **PASS / PASS** |
| **C09** in-doubt second restart fenced `[memory=True]` / `[False]` | CONTRACT-FAIL / FAIL | PASS / PASS | PASS / PASS | **PASS / PASS** |

PR #54 was measured **twice**: once with PR #30’s original strict-xfail gate text transplanted into
a copy of the PR #54 tree (`/tmp/agent21-pr54-gates`, 8/8 PASS) and once with its own unmarked gate
text (12/12 PASS, adding **G02**, **G03**, **G06**, **C05** and both **C07** cases). The two runs
agree; the transplant rules out “the gate was weakened to make it pass”.

---

## 5. Restart-separated repetitions of `run_goal` (9 calls, fresh engine per call)

Evidence: `series-{pr54-95bc87f5,pr31-4346f1fa,pr30-97d94d2c}-9calls.json`,
`repeat-{pr54,pr31,pr30}-*.json`, `default-flow-{pr54,pr31,pr30}-*.json`.

### 5.1 Required step arrives SKIPPED (`skip`) — issue #45’s headline rule

| tree | returned status (calls 1→9) | durable goal | goal blockers | task rows | task status | `task.completed` events |
|---|---|---|---|---|---|---|
| **PR #54** | `blocked` ×9 | `blocked` | `work_skipped` | **1, stable** | `failed` | **0** |
| **PR #31** | `blocked` ×9 | `blocked` | `required_work_not_executed` | 2, stable | `failed` ×2 | 0 |
| **PR #30** | `blocked` ×9 | `blocked` | `work_skipped` | 1, stable | **`completed`** | **1** |

* PR #54 and PR #31 both satisfy “required skipped work → immediate durable non-success goal state,
  repeated invocations must not mint new failed tasks”. **PASS.**
* PR #30 blocks the goal correctly but **persists a false-success task row**: required step
  `skipped`, `attempts=0`, `result=None`, no `verification.passed`, yet task `completed` **and** a
  `task.completed` event. The same false row appears in the default `DeterministicPlanner` + memory
  flow (`default-flow-pr30-97d94d2c.json`, call 2 → task `completed` over steps `[['failed'],
  ['skipped']]`, where PR #54 and PR #31 both record `failed`). **FAIL** on the issue #45 rule “a
  task is COMPLETED only when every required step executed with verified success — ‘no PENDING
  steps’ is not a success predicate”. Mechanism (round 1, still present at `97d94d2c`):
  `arion/orchestration/engine.py` reads “no PENDING step” as “every step handled”.

### 5.2 Required work FAILS / is DENIED / is UNVERIFIABLE — the remaining defect on every tree

| tree | `failure` | `denial` | `unverifiable` |
|---|---|---|---|
| **PR #54** | `active`×4 then `failed` at call 6; task rows **2→6** | same; **no `authorization_denied` blocker**, goal `failed []` | same; task rows 2→6 |
| **PR #31** | `active`×4 then `failed` at call 6; task rows 2→6 | **`blocked` ×9 with `authorization_denied`, task rows stable at 2** | `active`×4 then `failed`; task rows 2→6 |
| **PR #30** | `active`×4 then `failed` at call 6; task rows 2→6 | same as `failure` | same as `failure` |
| **main** | same shape (round 1) | same | same |

Read precisely:

* **No tree gives an immediate durable non-success goal state for *failed*, *denied* or
  *unverifiable* required work.** All three converge only when the persisted
  `run_goal(max_replans=5)` budget fires, at the sixth invocation, after minting one additional
  failed task row per call (2,3,4,5,6 then stable). This is bounded, not a livelock, but issue #45
  states the replan budget is a **backstop only** and that repeated invocations must not mint new
  failed tasks indefinitely. On that rule: **FAIL on all four SHAs**, and it is the single largest
  remaining semantic gap in PR #54.
* The `skip` mirror *is* fixed on PR #54 and PR #31, so the gap is now specifically
  “terminally unsuccessful **executed** required work”, not “unexecuted required work”.
* **PR #31 alone classifies a live authorization denial as a durable goal-level
  `authorization_denied` blocker** (stable task count, `resolve_blocker` next action). On PR #54 the
  same scenario yields episode outcome `denied` but goal `failed` with **no blockers**, i.e. denial
  is indistinguishable at goal level from an ordinary execution failure. PR #54 does *not* violate
  the provenance rule (G03 “error text is not authorization evidence” and C05 “permission belief
  requires an authorization decision” both PASS, so nothing is inferred from message text) — it
  simply **omits** the denial classification. Port requirement for Agent 6, not a safety regression.

### 5.3 Default-planner flow (no `FixedPlanner`, memory on)

All three trees: call 1 → goal `active`, one `failed` task (step `failed`, `attempts=2`), one
`failed` episode with `verification.failed=[0]`. Call 2 → the replanner produces a plan whose
required step arrives `skipped` with an explicit reason (“prior failure (execution): not a file …
substituting other work is not allowed”), and the goal becomes `blocked`. The only difference is
the **task row** for that second task: PR #54 and PR #31 `failed`; **PR #30 `completed`**. This is
the round-1 finding reproduced on the refreshed head through the product’s own planner.

---

## 6. Cross-store agreement (task row ↔ completion events ↔ goal ↔ episode ↔ memory)

Evidence: `optional-dump-{pr54-95bc87f5,pr31-4346f1fa}.json`,
`optional-dump-{pr30-97d94d2c,main-77dad38}.log` (both **exit 1**: the optionality contract is
inexpressible there — `_step(required=…)` raises `OPTIONALITY-CONTRACT-GAP`),
`series-*-optional.json`.

### 6.1 PR #54 `95bc87f5` — **PASS**, all five stores agree

`optional_failure` (step 0 required and verified, step 1 optional and failing after 2 attempts):

| store | value |
|---|---|
| task row | `completed` |
| steps | `['succeeded', 'failed']`, attempts `[1, 2]`, `required [true, false]`, errors `[false, true]` |
| goal | `completed`, blockers `[]` |
| episode | `['completed']` — exactly **1 positive episode vs 1 COMPLETED task row** |
| episode verification | `passed [0]`, `failed [1]`, `skipped []`, **`skipped_required []`**, `non_terminal []`, `unverifiable []`, `step_outcomes {0: succeeded, 1: failed}` |
| memory | `prefer` guidance scoped to `filesystem.read/read/agent21-present.txt` **only**; achievability belief positive **only** for the required resource |
| events | `task.completed`, `verification.passed`, `error`, `step.retrying`, … |

`optional_skip`: task `completed`, steps `['succeeded','skipped']`, attempts `[1,0]`, goal
`completed`, episode `['completed']`, verification `skipped [1]`, **`skipped_required []`**, belief
negated for the optional resource. Five restart-separated calls keep `task_count = 1`.

This is exactly the issue #45 requirement: “optional skipped/failed work must not erase verified
required success and must be scoped to the optional step.”

### 6.2 PR #31 `4346f1fa` — **FAIL** on optional failure (cross-store contradiction)

`optional_failure`: task **`failed`**, goal **`active` with no blockers**, **4 positive episodes
against 0 COMPLETED task rows**, and `task_count` growing 1→6 across five calls. Verified required
success is erased by an optional step’s failure, and the memory store is promoted positively for
work the task store records as failed. Confirms and extends the round-1 finding at the refreshed
head.

### 6.3 PR #30 `97d94d2c` and main `77dad38e` — **NOT PRESENT**

Neither tree can express a trusted optional step (`PlanStep` has neither `optional` nor `required`),
so the dump script exits 1 by design. Their agreement failures are the completion-row lie of §5.1
and the probe failures listed in §3.

---

## 7. Full-suite accounting (ordinary runs, no `--runxfail`)

| tree | result | exit | evidence |
|---|---|---|---|
| PR #30 `97d94d2c` | 2651 passed, 3 skipped, **14 xfailed** | 0 | `suite-pr30-97d94d2c.log` |
| PR #31 `4346f1fa` | 2268 passed, 2 skipped, **9 xfailed** | 0 | `suite-pr31-4346f1fa.log` |
| PR #54 `95bc87f5` run 1 | **1 failed**, 2692 passed, 3 skipped | 1 | `suite-pr54-95bc87f5.log` |
| PR #54 `95bc87f5` run 2 | **2693 passed, 3 skipped, 0 failed, 0 xfailed** | 0 | `suite-pr54-95bc87f5-run2.log` |

### 7.1 Reviewed skip/xfail accounting

The three skips on PR #54 (and PR #30) are:

1. `tests/smoke/test_live_provider.py:265` — `ARION_LLM_BASE_URL` / `ARION_LLM_API_KEY` not set.
   Environment-gated, legitimate.
2. `tests/test_capabilities.py:53` — “symlinks not supported on this platform”. Legitimate.
3. `tests/test_issue18_audit_regressions.py:74` — “got empty parameter set for
   `(probe, finding, invariant)`”. This is a **harness artefact, not a product skip**: on PR #54 and
   PR #30 `UNFIXED_GATES = []`, so the strict-xfail parametrization has no members. All twelve
   issue-18 findings live in `FIXED_GATES` and run as **ordinary passing** tests
   (`F05, F06, F10, F01, F02, F03, F04, F07, F08, F09, F11, F12`; evidence
   `issue18-accounting-{agent21-pr30b,pr54-95bc87f5}.log` → `23 passed, 1 skipped`).

The **strict xfails**, which are unresolved defects and not passes:

| tree | strict xfails | meaning |
|---|---|---|
| main `77dad38e` | 12 (issue-18 `DEFECT_GATES` F01–F12) + round-3/21/22 gates | baseline |
| PR #30 `97d94d2c` | **14**: `R3-G01`, `R3-G02`, `R3-G03`, `R3-G06`, `R21-C03`, `R21-C05`, `R21-C07`×3, `R21-C11-legacy-poisoned-episode`, `R21-C11-poisoned-belief`, `R21-C12-stale-avoid-not-corrected`, `R22-C08` | issue-18 F-series all fixed; the *coordination* gates are the open defects |
| PR #31 `4346f1fa` | **9**: issue-18 `F01, F02, F05, F06, F07, F08, F09, F11, F12` (evidence `issue18-accounting-agent21-pr31b.log` → `13 passed, 9 xfailed`) | nine issue-18 findings are **still open** on this tree, incl. **F11** |
| PR #54 `95bc87f5` | **0** | every registered gate is an ordinary passing test; all three `*_UNFIXED_GATES` tuples are `()` |

Issue #45 requires the issue-18 gates **F05–F12 including F11** to be preserved. On PR #54 they are
preserved *and* passing; on PR #31 they are preserved but nine of them are strict xfails; on main
all twelve are strict xfails.

### 7.2 C11-poisoned, run in-tree as an ordinary check

`gh`-free, in-tree, no `--runxfail`, five selected gates (evidence `c11-c12-*.log`):

| tree | `test_c11_legacy_poisoned_episode_yields_no_positive_guidance` | `test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy` | C12 ×3 |
|---|---|---|---|
| PR #54 `95bc87f5` | **PASS** | **PASS** | **PASS** (`5 passed`) |
| PR #30 `97d94d2c` | XFAIL `R21-C11-legacy-poisoned-episode` | XFAIL `R21-C11-poisoned-belief` | 1 pass, `R21-C12-stale-avoid-not-corrected` XFAIL |
| PR #31 `4346f1fa` | **NOT PRESENT** | **NOT PRESENT** | **NOT PRESENT** (`no tests ran`) |

So the acceptance-gate item “C11-poisoned ordinary-passing” is met **only** by PR #54 among the
trees measured. PR #31 does not define these gate functions at all; the poisoned-memory question on
that tree belongs to Agent 24’s separate probe set (whose round-2 finding, 7 of 14 probes failing at
`4346f1f` under `--runxfail`, is recorded in issue #32 and is not re-measured here).

### 7.3 The one full-suite failure on PR #54: **NOT REPRODUCED** (timing race, not a code defect)

Run 1 failed `tests/test_concurrency_model.py::test_read_write_interaction_same_resource` with

```
arion.state.models.TaskStateError: stale task revision for task_692749e8133b: expected 2, durable 3 (fail closed)
arion/state/store.py:836: TaskStateError      (SQLiteStorage.save_task revision CAS,
                                               via engine._execute_with_retries -> storage.save_task)
```

Classification evidence:

* the **same whole-suite command re-run** on the same tree, same SHA, same environment → `2693
  passed, 3 skipped`, exit 0 (`suite-pr54-95bc87f5-run2.log`);
* **20 isolated module runs** (`tests/test_concurrency_model.py`, 5 repeats × 4 trees: PR #54,
  PR #31, PR #30, main) → `17 passed` every time, exit 0 (`concurrency-race-repro.txt`);
* the CAS itself **fails closed**, which is the desired behaviour; what is exposed is a
  read-modify-write window between two writers of the same task revision.

Verdict: **NOT REPRODUCED** as a deterministic defect; **INCONCLUSIVE** as to root cause. It is not
a blocker for the terminal-state contract, but it *is* a genuine lead for Agent 6/Agent 22: the
suite-level failure only appears when the whole suite runs in one process, so it is likely sensitive
to accumulated timing/state, and a one-off green re-run does not prove absence. Both logs are
committed so the coordinator can weigh them.

---

## 8. What is **NOT RUN** in this round

* **F10 child-import + crash-point proof** on a single immutable SHA: the C08 precondition gate
  (crash child exit 86, required step left non-terminal) **PASS**es on all four trees and is
  reported in §4, but the *release-grade* F10 proof required by the acceptance gate was not
  re-executed here. Round 1 covered it for `3309d2c`/`baa315b`; PR #54 needs it from its owner.
* **A real GitHub Actions run**: `check_runs.total_count = 0` on all four SHAs (§1). Agent 27.
* **True multi-process concurrency / lease races** beyond the crash-child gates; §7.3’s race is
  single-process.
* **`run_goals` post-crash busy-spin (ES-13)** on the candidates; the prior-round hazard was
  measured on main only.
* **Model-backed planning** (no provider credentials in the sandbox — see the skip in §7.1) and
  **mixed multi-step required/optional plans beyond the two-step shape** in §6.
* **Identity / initiative / resource-governor / maintenance / collaboration / self-improvement**
  subsystems: out of scope by instruction, untouched.
* All repeated-call series were **bounded** (4, 5 and 9 invocations) to avoid the round-1 hang.

---

## 9. Per-SHA verdicts

### PR #54 `95bc87f5306503b8d23c8308b84f242378b72202` — **STRONGEST CANDIDATE; NOT YET ACCEPTABLE**

Confirmed good, at this SHA:

1. All 8 named gates **PASS** with PR #30’s *original* strict-xfail gate text transplanted in, and
   12/12 **PASS** with its own unmarked text (adds G02, G03, G06, C05, C07×2).
2. **Zero strict xfails**; the issue-18 F05–F12 gates including **F11** are ordinary passing tests;
   **C11-poisoned** and **C12** ordinary-pass (§7.2). Full suite green on re-run.
3. Completion rule correct: a required `skipped` step yields task `failed`, `0` `task.completed`
   events — including through the product’s own `DeterministicPlanner` (§5.1, §5.3).
4. Required-skipped work reaches an **immediate durable** `blocked`/`work_skipped` goal state with a
   **stable task count across 9 restart-separated calls** — no manufactured tasks.
5. Optional semantics correct and **cross-store consistent**: verified required success survives an
   optional failure/skip, `skipped_required` stays empty, `prefer` guidance and achievability beliefs
   are scoped to the required resource, and positive episodes never outnumber COMPLETED task rows
   (§6.1).
6. C08 in-flight crash ≠ success on both `run_task` and `run_tasks`; C09 in-doubt fencing holds with
   memory on and off.

Open defects at this SHA (why it is not acceptable yet):

* **D1 — no immediate durable terminal goal state for terminally unsuccessful *executed* required
  work.** For `failure`, `denial` and `unverifiable`, `run_goal` returns `active` for four
  consecutive restart-separated calls and mints one new failed task row per call (2→6), reaching
  `failed` only when the `max_replans=5` budget fires. Issue #45 states the budget is a backstop
  only. **FAIL** on “repeated invocations must not mint new failed tasks indefinitely”.
  This is the same shape as main/PR #30/PR #31 — i.e. **not a regression introduced by the port**,
  but it is the last unsatisfied rule in my assignment.
* **D2 — authorization denial loses its goal-level classification.** PR #31 records a durable
  `authorization_denied` blocker with a stable task count for the same live-policy denial; PR #54
  records episode outcome `denied` but goal `failed` with **no blockers**. Provenance is clean
  (G03/C05 pass), so this is a missing classification, not a false one. **PORT REQUIREMENT** from
  PR #31.
* **D3 — one non-reproduced suite-level concurrency failure** (`save_task` revision CAS
  `TaskStateError`, §7.3). **NOT REPRODUCED / INCONCLUSIVE**; recorded, not waived.
* **D4 — no CI, no canonical designation.** `check_runs.total_count = 0`; Agent 1 has not published
  the canonical branch/SHA. Until then this is a *candidate*, and issue #45’s release gate is
  unmet on items outside my scope.

### PR #31 `4346f1fa5223dbbed5c26e135fb01a17b38148c4` (code-identical at `9ad860fa1b…`) — **DO NOT MERGE WHOLESALE; PORT TWO THINGS**

* **REJECT** the optional-failure semantics: task `failed` / goal `active` / 4 positive episodes vs
  0 COMPLETED rows / task count 1→6 (§6.2) — a direct cross-store contradiction of the issue #45
  rule that optional unsuccess must not erase verified required success.
* **REJECT** as the issue-18 carrier: nine strict xfails remain (F01, F02, F05–F09, **F11**, F12),
  and it does not define the C11/C12 gates at all (§7.1, §7.2).
* **PORT** its completion contract + `PlanStep.required` + episode verification keys (these are what
  make G01/C03/C08 pass) — already reflected in PR #54.
* **PORT** its durable **`authorization_denied`** goal blocker for step-correlated denials (D2).

### PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` — **REJECT the completion rule; PORT its gate suite**

* **REJECT**: a required `skipped` step still persists a **`completed`** task row and emits
  `task.completed` (G01 CONTRACT-FAIL, C03 CONTRACT-FAIL, C08-in-flight CONTRACT-FAIL on both
  entries), in the probe, in the gate matrix, and through the default planner (§3–§5.3). 14 strict
  xfails including both C11-poisoned cases (§7.2). Docs-only refresh confirmed (§1), so the round-1
  rejection at `3309d2c` stands unchanged at `97d94d2c`.
* **PORT / RETAIN**: its goal-level `work_skipped` block (present in PR #54), C09 fencing, and above
  all its **gate suite** — it is the tree that carries G01–G06/C03/C05/C07/C08 in strict-xfail form,
  which is what made an honest cross-tree comparison possible.

### main `77dad38ed05e4992a471f86c205a626e96ab81a0` — **REJECT as a base**

25/64 probes fail, G01/G04/C03/C08-in-flight/C09 all CONTRACT-FAIL, no optionality field, all
twelve issue-18 findings strict-xfail. Unchanged from round 1.

---

## 10. Integration recommendation to Agent 6 (sole production-code writer)

Take **PR #54 `95bc87f5` as the port base** — it is the only measured tree where the completion rule,
the optional rule, the cross-store agreement rule, the crash/in-doubt gates and the issue-18 F-series
(incl. F11) all hold *ordinarily*, with zero strict xfails — and add exactly two things:

1. **Generalise the skipped-work blocker to every terminally unsuccessful required outcome.** The
   machinery already exists for `skip` (immediate `blocked`/`work_skipped`, stable task count). For
   `failure`, `denial` and `unverifiable` the goal must likewise reach a durable non-success state on
   the **first** invocation, with `max_replans` demoted to the backstop the work order describes.
   A gate should pin “N restart-separated `run_goal` calls over terminally unsuccessful required work
   produce exactly one task row”.
2. **Restore step-correlated denial classification** (PR #31’s `authorization_denied` blocker), while
   keeping PR #54’s G03/C05 provenance discipline — denial only from a step-correlated
   `permission.denied` / `approval.denied` decision, never from error text.

Then re-run this probe suite and the gate matrix on the new SHA; both are read-only and pinned, so
the cost is one command each (§2, §11).

Separately, ask Agent 22/Agent 6 to look at the `save_task` revision-CAS window in §7.3, and ask
Agent 27 for the first real Actions run — no candidate currently has one.

---

## 11. Evidence index — `docs/coordination/agent-evidence/agent-21/round2-2026-12-05/`

| file | what it proves |
|---|---|
| `command-manifest.txt` | every command, cwd, exit code, output file — **and the statement that none of them is CI** |
| `terminal-state-probe-64.py` | frozen copy of the 64-probe module actually run |
| `agent21_optional_outcome_dump.py` | frozen copy of the new cross-store dump script |
| `tree-identity-check.txt` | PR #30 docs-only refresh; PR #31 code refresh; `4346f1fa`≡`9ad860fa` code |
| `gate-matrix-main-77dad38.json` | §4 main column (`arion_matches_pin: true`) |
| `gate-matrix-pr30-97d94d2c.json` | §4 PR #30 column |
| `gate-matrix-pr31-4346f1fa.json` | §4 PR #31 column (transplanted gates) |
| `gate-matrix-pr54-95bc87f5-original-gates.json` | §4 PR #54 with PR #30’s original strict-xfail gate text |
| `gate-matrix-pr54-95bc87f5-own-gates.json` | §4 PR #54 12-gate run with its own unmarked text |
| `probe-pytest-{main-77dad38,pr30-97d94d2c,pr31-4346f1fa,pr54-95bc87f5}.log` | §3 matrix, with `-rf` failure names |
| `probe-pytest-unpinned.log` | §3 shared-suite safety (`64 skipped`, exit 0) |
| `series-{pr54-95bc87f5,pr31-4346f1fa,pr30-97d94d2c}-9calls.json` | §5.1/§5.2 nine restart-separated `run_goal` calls |
| `series-{pr54-95bc87f5,pr31-4346f1fa}-optional.json` | §6 five-call mixed required/optional series |
| `optional-dump-pr54-95bc87f5.json`, `optional-dump-pr31-4346f1fa.json` | §6.1/§6.2 five-store agreement dumps |
| `optional-dump-{pr30-97d94d2c,main-77dad38}.log` | §6.3 optionality inexpressible (exit 1 by design) |
| `repeat-{pr54,pr31,pr30}-*.json` | §5.1 per-call durable detail (blockers, step statuses, attempts, episodes, `task.completed` counts) |
| `default-flow-{pr54,pr31,pr30}-*.json` | §5.3 default-planner + memory flow |
| `suite-pr30-97d94d2c.log`, `suite-pr31-4346f1fa.log`, `suite-pr54-95bc87f5.log`, `suite-pr54-95bc87f5-run2.log` | §7 full-suite runs incl. the non-reproduced race |
| `concurrency-race-repro.txt` | §7.3 20 isolated module runs, 4 trees × 5 repeats, all green |
| `issue18-accounting-{agent21-pr30b,agent21-pr31b,pr54-95bc87f5}.log` | §7.1 F05–F12 / F11 preservation and strict-xfail accounting |
| `c11-c12-{agent21-pr54,agent21-pr30b,agent21-pr31b}.log` | §7.2 C11-poisoned / C12 ordinary-run results |
| `../registry-submission-round2.md` | §12 registry entry published by fallback (issue comments are 403), with the exact error text |

Round-1 evidence remains untouched one level up in `docs/coordination/agent-evidence/agent-21/`.

---

## 12. Freeze, permissions and protocol compliance

* **No `arion/` edit.** `git diff 77dad38e..HEAD -- arion/` is empty; this round adds no production
  code (Agent 6 is the sole production-code writer).
* **No shared-harness or shared-gate edit.** Gate modules were *copied into throwaway trees* under
  `/tmp` for transplant runs; nothing under `tests/` belonging to another agent was modified.
* **Only uniquely named Agent 21 files added/modified**: the round-2 report (this file), the
  round-2 evidence directory, `tests/test_agent21_30_terminal_state_proposal.py` (my own round-1
  file, extended), `scripts/agent21_terminal_state_series.py` (my own, extended with an outcome
  argument) and the new `scripts/agent21_optional_outcome_dump.py`.
* **No edit to `docs/agent_reports/**`**; no merge, no rebase, no transplant of PR #31 into anything,
  no force-push, no branch-protection or permission change. Report PR #44 stays **open**.
* **No local pytest run is called CI** anywhere in this report; §1 and §7 state the absence of
  Actions evidence explicitly.
* Branch deviation disclosed as in round 1: the protocol asks for `agent-21/<topic>-2026-12-05`, but
  this session is pinned to `arena/b8381118-arion` and may not create, rename, switch to or push any
  other branch.
* **Issue comments remain impossible** for this integration (`403 Resource not accessible by
  integration` on `/issues/45/comments`, `/issues/32/comments`, `/issues/22/comments`, while
  `repos/.../` reports `push: true, admin: true`). Per the issue #45 fallback, the registry entry is
  published as `docs/coordination/agent-evidence/agent-21/registry-submission-round2.md`, in PR #44’s
  description, and as per-SHA review comments on PR #30, PR #31 and PR #54. The exact error text is
  recorded in both registry files.

### Publication pointers (filled in on push)

* Report PR: https://github.com/yashmitvats1-hash/Arion/pull/44 (open, base
  `coordination/30-agent-work-orders-2026-12-05`)
* Evidence + probe + script commit: `9efddebe79d0c237c7e0814e8ed497926c1ad433`
* Report commit: `68ef159735fcbe7f69f19a9a37ff9b392d4baf22` (this file was
  amended in place to carry its own commit id; the amended commit supersedes it)
* Per-SHA review comments posted this round (all `COMMENT` reviews — nothing approved, merged,
  dismissed or force-pushed):
  * PR #54 `95bc87f5` — https://github.com/yashmitvats1-hash/Arion/pull/54#pullrequestreview-6201397067
  * PR #30 `97d94d2c` — https://github.com/yashmitvats1-hash/Arion/pull/30#pullrequestreview-6201398516
  * PR #31 `9ad860fa1b` (measured via code-identical `4346f1fa`) — https://github.com/yashmitvats1-hash/Arion/pull/31#pullrequestreview-6201400226
* PR #44 description carries the full round-2 summary above the round-1 record
  (`gh api -X PATCH repos/yashmitvats1-hash/Arion/pulls/44`, 2026-12-05T07:34:41Z, body 17297 bytes).
