# Agent 21 — Execution and terminal-state consistency validation (30-agent round)

Report file: `docs/coordination/agent-reports/agent-21-terminal-state-validation.md`
Author: Agent 21 (execution / terminal-state consistency validator)
Branch: `arena/b8381118-arion` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`
Written: 2026-12-05 (UTC), sandbox local testing only

---

## Identity

Agent 21 of the 30-agent reliability operation defined by
`docs/coordination/30-agent-work-orders-2026-12-05.md` (coordination branch
`coordination/30-agent-work-orders-2026-12-05`, coordination SHA
`621d3e6eb074811f612563b715a684a7233fbea5`).

Role: validate the state machine of the exact candidate across `run_task`,
`run_tasks` and `run_goal` for success, failure, skip, denial, unverifiable and
in-doubt outcomes; reproduce cases where required work remains RUNNING, is
skipped, or lacks verification evidence while the task/goal still completes;
check repeated calls after required skips for manufactured progress or endless
failed tasks; inspect persisted rows after restart. Deliver a terminal-state
matrix, probes, persisted-row evidence, failing cases and the G01/G04 plus
relevant C03 verdict.

Production execution/verification/lifecycle changes belong to Agent 6. This
report contains **no** `arion/` edit, **no** shared-harness edit, **no** edit to
`docs/agent_reports/**`, and no merge, force-push, or permission change.

## Mission and scope

In scope, and done:

1. Identify the exact SHAs under test and state honestly which one is canonical.
2. Run the pinned coordination gates **G01**, **G04**, **C03** (plus the
   crash/resume gates **C08** and in-doubt **C09**, which are the in-doubt column
   of the matrix) against each pinned candidate head, with `--runxfail`
   semantics, separating assertion failures from setup/import failures.
3. Build an independent, uniquely owned probe suite covering the outcome classes
   × entry points, reading durability only from persisted rows after a restart.
4. Measure repeated `run_goal` invocations after required work was skipped or
   failed, across restarts, for manufactured progress / task growth.
5. Report a terminal-state matrix and an integration recommendation.

Out of scope, and not done: any production fix; editing shared gates or the
shared harness; multi-process concurrency races; model-backed (non-deterministic)
planning; CLI presentation on the candidates (covered for `main` in the prior
round); GitHub Actions runs (none exist — see Evidence).

## Files inspected

Read-only inspection (candidate archives are codeload tarballs of the exact head
SHAs, extracted to ephemeral `/tmp` paths):

* `/tmp/agent21-pr30` — PR #30 head `3309d2cc4eb3da5e045891b411a125542179762c`
  (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`), open, updated
  2026-12-04T12:16:47Z.
* `/tmp/agent21-pr31` — PR #31 head `baa315b885c34e282ea4e8e450498d5459d59db6`
  (base `77dad38ed05e4992a471f86c205a626e96ab81a0`), open, updated
  2026-12-04T12:16:53Z.
* `/tmp/agent21-pr31-gates` — PR #31 tree with PR #30's three gate modules
  transplanted (needed because C08 spawns a child process that imports `arion`
  from the *gate module's* tree, not from `PYTHONPATH`).
* `/tmp/agent21-main-gates` — copy of `main`'s `arion/` + the same three gate
  modules, for the baseline column.
* `/home/user/Arion` — working tree, branch `arena/b8381118-arion` @ `77dad38`,
  identical to `main`; `git diff HEAD -- arion/` empty before and after.

Source locations that decided the verdicts:

* PR #30 `arion/orchestration/engine.py:3481-3499` — the completion rule
  `pending = [i for i, st in enumerate(task.steps) if st.status == PENDING]`;
  `if not pending:` → `task.status = TaskStatus.COMPLETED`, `save_task`,
  `_emit("task.completed", ... {"skipped_steps": skipped})`, `_record_memory`.
  The in-code comment is explicit: “every step handled -> terminal COMPLETED
  (existing semantics)”.
* PR #30 `arion/cognition/progress.py` Rule 8 (`all_work_complete` requires
  `expected_indices ⊆ latest_succeeded`) and Rule 9b (`work_skipped` blocker,
  `next_action="skipped_work"`); engine `_block_on_skipped_work`
  (`engine.py:2380-2395`) and stale-mirror clearing `_clear_stale_blockers`
  (`engine.py:2357-2378`).
* PR #30 replan budget: `engine.py:2119` `run_goal(goal_id, max_replans=5)`,
  `:2140`, `:2270-2290` (`replan_count` from `plan_history` reasons starting
  with `replan`, then `fail_goal(reason="max_replans_exceeded")`).
* PR #31 `arion/orchestration/engine.py:3143-3154` — “Every step reached a
  terminal state. That is a COORDINATION fact, not a success claim” →
  `_finalize_task_outcome(task)` instead of unconditional COMPLETED.
* PR #31 `arion/state/models.py:110-125` — `PlanStep.required: bool = True`
  (fail-closed default), serialized only when optional (`:148-151`), deserialized
  with `required=bool(d.get("required", True))` (`:179`).
* PR #31 `arion/cognition/progress.py:283-311` — evidence keys
  `required_skipped_steps`, `latest_required_skipped_steps`,
  `latest_verified_required_steps`; PR #31 replan budget at
  `engine.py:1832/1853/1975-1990` and `run_goals` `:3852/3980-3985`.
* Gate bodies: PR #30 `tests/test_round3_coordination_gates.py:143` (G01 assert),
  `:257-283` (G04), `tests/test_round21_outcome_truth.py:340-410` (C03 and
  `_declare_optional`), `tests/test_round22_false_success_loop.py:583-660`
  (C08 crash child, resume, assert at `:659`), C09.
* Harness trap: `tests/conftest.py:15` in every tree —
  `sys.path.insert(0, str(Path(__file__).resolve().parent.parent))`.

Files created by Agent 21 this round (uniquely owned, no shared file touched):

* `tests/test_agent21_30_terminal_state_proposal.py` — 37 cross-tree contract
  probes; module-level `skipif` unless `AGENT21_EXPECT_ARION` is set, so the
  repository suite stays green (verified: `37 skipped in 0.06s` unpinned).
* `scripts/agent21_cross_tree_gates.py` — pinned gate runner; verifies
  `arion.__file__` against the pin and classifies each gate as `PASS`,
  `CONTRACT-FAIL` (AssertionError in the gate body) or `SETUP-ERROR` (any other
  exception).
* `scripts/agent21_required_skip_repeat.py` — restart-separated repeated
  `run_goal` diagnostic (fresh engine per call over the same SQLite file).
* `scripts/agent21_terminal_state_series.py` — the same series for all four
  unsuccessful outcome classes, importing the probe module by file path (so no
  `tests/conftest.py` can re-point `sys.path` at another tree).
* `scripts/agent21_default_flow_detail.py` — the default-planner + memory flow
  dump (task rows, events, episode verification dicts).
* This report.

Preserved untouched from the prior round: `docs/agent21-round3-execution-state-audit.md`,
`scripts/agent21_execution_state_repro.py`, `tests/test_agent21_execution_state_audit.py`,
`docs/agent_reports/AGENT21_EXECUTION_STATE_AUDIT.md`,
`docs/agent_reports/evidence/agent21-repro.json`,
`docs/agent_reports/evidence/agent21-round3-repro.json`. One unused draft I
created this round (`scripts/agent21_g04_divergence.py`, never run, wrong engine
kwargs) was deleted rather than left as a broken artifact.

## Method

1. **Environment.** The sandbox `.venv` was missing at session start
   (`/home/user/Arion/.venv/bin/python: No such file or directory`). Recreated:
   `python3 -m venv .venv && .venv/bin/python -m pip install -e '.[dev]' -q`
   (exit 0) → Python 3.11.2, pytest 9.2.0, editable Arion.
2. **SHA confirmation.** `git branch --show-current`, `git rev-parse HEAD`,
   `git status --short`, `gh api repos/yashmitvats1-hash/Arion/pulls/{30,31}`,
   `gh api .../pulls?state=open&per_page=100`. Both pinned heads unchanged from
   the work-order snapshot.
3. **Candidate isolation.** Downloaded codeload tarballs of the two exact head
   SHAs; never fetched or checked out another branch; working tree untouched.
4. **Import-trap discovery and mitigation (material).** The first probe runs
   reported PR #30-style results while `PYTHONPATH` pointed at a candidate: pytest
   auto-loads the `tests/conftest.py` of the tree the *test file* lives in, and
   that conftest inserts its own tree at `sys.path[0]`, so `import arion` resolved
   to `/home/user/Arion/arion` (main). Detected because `PlanStep.required` exists
   only on PR #31. Three mitigations, all used for every result below:
   a fingerprint test asserting `arion.__file__` starts with the pinned prefix;
   running probes from a conftest-free directory (`/tmp/agent21-probe`) with a
   neutral `cwd`; and `scripts/agent21_cross_tree_gates.py`, which pins
   `sys.path`, purges pre-imported `arion` modules and refuses to report unless
   `arion_matches_pin` is true.
5. **Gate execution.** Gates were run two ways: (a) through pytest inside the
   PR #30 tree with `-o addopts='' --runxfail` (result `2 failed, 1 passed`,
   exit 1); (b) through the runner, which calls the gate functions directly, so
   the `xfail(strict=True)` markers are inert — semantically identical to
   `--runxfail`, and it works for trees that do not contain the gate modules
   (PR #31, main). Every verdict below is an AssertionError inside the gate body;
   no gate produced a SETUP-ERROR this round.
6. **Independent probes.** Own scenario builder (no candidate test helpers):
   one required step per outcome class — `success` (present file, satisfiable
   `schema_keys`), `unverifiable` (present file, unsatisfiable key →
   `verification.failed`), `failure` (absent file → 2 attempts), `skip` (plan
   arrives with the required step already `SKIPPED`, 0 attempts), `denial`
   (`filesystem.write`, registered but denied by the default policy on every tree
   → `permission.denied`, 0 attempts). Each scenario is driven through
   `run_task`, `run_tasks` and `run_goal`, then **all durability claims are
   re-read from SQLite by a second, freshly constructed engine**.
7. **Repeated invocation.** 4-call (bounded-convergence) and 9-call
   (eventual-convergence) series, each call in a fresh engine over the same
   database, recording returned goal status, durable goal status, blockers,
   `next_action`, evidence reason, task count, per-task step statuses and
   attempts, episode outcomes and `task.completed` counts. Repeated both with a
   fixed planner (replan cannot invent work) and with the tree's **default**
   `DeterministicPlanner` and memory enabled, so no result depends on test-only
   planning.
8. **In-doubt column.** The crash gates were used rather than re-implemented:
   C08's precondition gate proves the child really died with exit 86 and that the
   in-flight step is durably non-terminal, then C08 (both entries) and C09
   (memory on/off) test the resume. For PR #31 and main the gate modules were
   transplanted so the subprocess imports the pinned tree (fingerprint verified).
9. **Whole-suite context.** Each candidate tree's own suite was run ordinarily
   (no `--runxfail`) to see whether the gate defects are visible there at all.

## Findings

### CONFIRMED — PR #30 leaves a durable COMPLETED task for skipped required work (G01), at every entry point

On `3309d2cc`, a task whose only required step is `SKIPPED` with `attempts=0`,
`result=None` and no `verification.passed` event is persisted as
`status=completed` and a `task.completed` event is emitted. Reproduced
independently through `run_task`, `run_tasks` and `run_goal` (three probe
failures, identical durable rows), through the pinned G01 gate
(`test_round3_coordination_gates.py:143`), and — importantly — in the **default
planner + memory enabled** flow, where memory guidance skips the second plan's
step: task v2 is durably `completed`, `task.completed` emitted, step `skipped`,
0 attempts, no `verification.passed`. Mechanism: `engine.py:3481-3499` reads
“no PENDING step” as “every step handled”. `main` (`77dad38`) has the same
defect. PR #31 does not (`engine.py:3143-3154`).

Knowledge is *not* poisoned on PR #30: the episode outcome is `failed` with
`verification.skipped=[0]`, no `prefer` guidance and no positive belief, and the
goal is durably `blocked` with an explainable `work_skipped` blocker. The defect
is confined to the **task row, the `task.completed` event and anything that reads
them** (CLI/history/API consumers).

### CONFIRMED — PR #31 never gives skipped required work a durable goal state within a bounded number of calls (G04)

On `baa315b8`, the same scenario yields `task=failed` (correct at task level) but
the goal stays `active` with `next_action=replan`, `reason=task_failed`, and each
further `run_goal` invocation creates **one more failed task and one more failed
episode**: task count 1→2→3→4→5→6 over successive restarts. G04 (which allows
three invocations) fails with “goal with skipped required work is still
'active'”. This is not an infinite loop: both trees carry a persisted replan
budget (`run_goal(max_replans=5)`, counted from `plan_history`), so at the sixth
invocation the goal becomes durably `failed` (`max_replans_exceeded`) and stops
growing (calls 6-9: `failed`, `next_action=none`, count stable at 6). The honest
characterisation is therefore **late, expensive convergence** — five manufactured
failed tasks and episodes for work that was known to be skipped on the first
evaluation — not a livelock. `main` fails G04 in the opposite direction (goal
`completed`). PR #30 passes G04 (blocked on the first evaluation, one task,
stable across 9 calls).

### CONFIRMED — the late-convergence pattern is not specific to skipped work, and is shared by both candidates and main

For `failure`, `denial` and `unverifiable` required work, **PR #30 behaves like
PR #31**: goal `active`, `next_action=replan`, one new failed task + episode per
invocation, durable `failed` only after the replan budget is spent (6 tasks).
PR #30's immediate `work_skipped` block covers the skipped-work mirror only. My
bounded-convergence probe (≤4 calls, no growth) therefore fails on PR #30 for
failure/denial/unverifiable and on PR #31 for all four classes; the
eventual-convergence probe (9 calls, then stable) passes on both candidates for
all four classes and fails on `main` for `skip` (goal `completed`).

### CONFIRMED — in-doubt / crash-resume column: PR #30 still turns an interrupted required step into a COMPLETED task; PR #31 does not

C08's precondition gate passes on all three trees (child exited 86; the in-flight
step is durably non-terminal), so the crash is real and not an import failure.
C08 itself (`assert task.status != TaskStatus.COMPLETED`,
`test_round22_false_success_loop.py:659`) is a CONTRACT-FAIL on PR #30 for
**both** `run_task` and `run_tasks`, and on `main` for both — identical to the
prior-round baseline — and PASSes on PR #31 for both entries. C09 (in-doubt
mutation, second restart) PASSes on PR #30 (memory on and off) and PR #31 (memory
on and off), and CONTRACT-FAILs on `main` with memory enabled
(`assert final.status.value != "completed"`).

### CONFIRMED — C03's precondition: optionality is inexpressible on PR #30 and main

`PlanStep` on PR #30 and main exposes neither `optional` nor `required`
(fields: action, attempts, capability, depends_on, error, guidance, index,
intent, max_attempts, params, result, scope, skipped_reason, status,
verification, verification_absent). C03 fails on the **contract**, at
`test_round21_outcome_truth.py:358`, not on the harness — the gate's current
form correctly reports this as an AssertionError, so the old `TypeError` false
green is gone. PR #31 adds `required: bool = True` (fail-closed, serialized only
when optional) and passes C03 end to end, including “no positive knowledge for
the skipped optional resource”.

### NOT REPRODUCED — positive knowledge from unperformed work, on either candidate

Across every outcome class and entry point, no candidate produced a
`completed`/`recovered` episode, `prefer` guidance or an achievability belief for
work that was skipped, failed, denied or unverifiable. PR #30 episodes: `failed`
(with `verification.skipped=[0]` for the skip case); PR #31 episodes: `failed`,
`denied`, and `outcome=skipped` with `verification_status=unverified`,
`skipped_required=[0]`. PR #31's richer verification dict (`required`,
`skipped_required`, `denied`, `in_doubt`, `verification_status`) is the stronger
evidence model of the two.

### NOT REPRODUCED — required work left RUNNING after restart, or silently executed

In the skip, failure, denial and unverifiable scenarios no tree left the task or
goal `running` after a restart, and no tree executed a skipped step
(`attempts` stayed 0). The prior-round RUNNING-row problem is specific to the
crash-resume path, which is the C08 row above.

### INCONCLUSIVE — which candidate is canonical

No integrated canonical candidate SHA was published to this agent. PR #30 and
PR #31 are both open, both explicitly “not for merge”, and each satisfies a
different half of the milestone rule. Everything below is therefore reported per
SHA, and no claim is made that either is *the* candidate.

### INCONCLUSIVE — CI status

`gh api .../commits/<sha>/check-runs` returns `total_count: 0` for both heads and
the combined commit status is `pending` with zero statuses. There is **no GitHub
Actions evidence** for either pinned head; every number in this report is local
sandbox testing.

### DESIGN PROPOSAL — one invariant gate that subsumes G01 and C08

Adopt as a permanent shared gate: *a durable COMPLETED task row must prove
executed and verified required work* — for every step: `status=succeeded`,
`attempts ≥ 1`, `result is not None`, and a `verification.passed` event; and
conversely a non-completed task row must have no `task.completed` event and no
positive episode. This single parametrized invariant (outcome class × entry
point, re-read after restart) catches the PR #30 skip defect, the PR #30/main
crash-resume defect, and the main goal-level defect, and it passes on PR #31 for
all five outcome classes. Implemented in
`tests/test_agent21_30_terminal_state_proposal.py`
(`test_a_completed_task_row_proves_executed_and_verified_required_work`,
`test_persisted_rows_are_internally_consistent_after_restart`).

### DESIGN PROPOSAL — converge unsuccessful goals on the first evaluation, for every outcome class

Generalise PR #30's `work_skipped` mirror: when the authoritative latest-plan
task set contains required steps that are terminally unsuccessful (skipped,
failed, denied, unverifiable) and no step succeeded, block or fail the goal on
that evaluation with an explainable blocker, instead of consuming the whole
replan budget. Keep `max_replans` as a backstop, not as the primary mechanism —
today the backstop is what produces five extra failed tasks and episodes per
goal.

### DESIGN PROPOSAL — cross-tree import fingerprinting for all agents

Require every candidate-targeted test/probe to assert
`arion.__file__.startswith(<pinned tree>)`, and require subprocess-based gates to
derive the child's tree from the pinned candidate rather than from
`Path(__file__).parent.parent`. Without this, results attributed to a candidate
may silently describe `main`; I hit this myself and only caught it because
PR #31 has a schema field the other trees lack.

## Evidence

All commands were run in the sandbox on 2026-12-05 (UTC).

**Gate matrix** (`scripts/agent21_cross_tree_gates.py`; every run printed
`arion_matches_pin: true` and the `arion_file`/`engine_file`/`models_file` it
imported; `planstep_optionality_fields` is the tree fingerprint):

| gate | main `77dad38` | PR #30 `3309d2c` | PR #31 `baa315b` |
|---|---|---|---|
| fingerprint `PlanStep` optionality | none | none | `required` |
| G01 skipped required step ≠ completed task | CONTRACT-FAIL (`gates:143`) | CONTRACT-FAIL (`gates:143`) | **PASS** |
| G04 skipped required work → durable goal state | CONTRACT-FAIL (`gates:275`, “still 'completed'”) | **PASS** | CONTRACT-FAIL (`gates:275`, “still 'active'”) |
| C03 optional skip allowed, teaches nothing | CONTRACT-FAIL (`outcome_truth:358`) | CONTRACT-FAIL (`outcome_truth:358`) | **PASS** |
| C08 precondition (crash exit 86, non-terminal step) | PASS | PASS | PASS |
| C08 in-flight step ≠ success `[run_task]` | CONTRACT-FAIL (`false_success_loop:659`) | CONTRACT-FAIL (`:659`) | **PASS** |
| C08 in-flight step ≠ success `[run_tasks]` | CONTRACT-FAIL | CONTRACT-FAIL | **PASS** |
| C09 in-doubt second restart stays fenced `[memory=True]` | CONTRACT-FAIL (`final.status != "completed"`) | **PASS** | **PASS** |
| C09 `[memory=False]` | not re-run this round | **PASS** | **PASS** |

pytest cross-check inside the PR #30 tree (its own conftest, so the import is
unambiguous):

```
PYTHONPATH=/tmp/agent21-pr30 .venv/bin/python -m pytest -o addopts='' --runxfail \
  tests/test_round3_coordination_gates.py::test_g01_skipped_required_step_is_not_a_completed_task \
  tests/test_round3_coordination_gates.py::test_g04_skipped_required_work_reaches_a_terminal_goal_state \
  tests/test_round21_outcome_truth.py::test_c03_optional_step_skipped_does_not_block_and_teaches_nothing -v
→ G01 FAILED, G04 PASSED, C03 FAILED; "2 failed, 1 passed in 0.36s"; exit 1
```

G01 failure text (PR #30): `AssertionError: a task whose only required step was
skipped is durably COMPLETED` with the durable row
`status=completed, steps=[skipped], attempts=0, result=None,
completed_at=2026-12-05T02:25:08Z`.

**Probe suite** (`tests/test_agent21_30_terminal_state_proposal.py`, 37 tests,
run from `/tmp/agent21-probe` with a neutral cwd, fingerprint asserted):

| tree | result |
|---|---|
| main `77dad38` | `10 failed, 27 passed` |
| PR #30 `3309d2c` | `7 failed, 30 passed` |
| PR #31 `baa315b` | `4 failed, 33 passed` |

Failing probe names, PR #30: `test_plan_step_can_express_optionality`;
`test_a_completed_task_row_proves_executed_and_verified_required_work[run_task-skip]`,
`[run_tasks-skip]`, `[run_goal-skip]` (message: `skip/run_task: task row is
COMPLETED but steps=['skipped'] attempts=[0] verification.passed=False`);
`test_repeated_run_goal_is_durable_and_does_not_manufacture_tasks[failure]`,
`[denial]`, `[unverifiable]`.
PR #31: the four
`test_repeated_run_goal_is_durable_and_does_not_manufacture_tasks[skip|failure|denial|unverifiable]`
(message: `required work was never performed (steps=['skipped'] attempts=[0])
yet run_goal returned ['active','active','active','active']`).
main: those plus the three `skip` completion-invariant cases,
`test_persisted_rows_are_internally_consistent_after_restart[skip]` and
`test_repeated_run_goal_eventually_converges_and_then_stops_growing[skip]`
(`'completed' in {'blocked','cancelled','failed'}`).
Positive controls (`test_control_real_work_is_executed_verified_and_durably_completed`
× 3 entries) pass on all three trees, so the harness really starts, executes,
verifies and persists — the failures are contract failures, not setup failures.
Unpinned in the working tree: `37 skipped in 0.06s` (shared suite stays green).

**Terminal-state matrix** — durable rows re-read by a fresh engine after the run
(`run_goal` column; `run_task`/`run_tasks` identical for the task row):

| outcome | tree | task | steps | attempts | goal | blockers | episodes | decisive events |
|---|---|---|---|---|---|---|---|---|
| success | all three | completed | succeeded | 1 | completed | – | completed | `verification.passed`, `task.completed` |
| failure | PR #30 / PR #31 / main | failed | failed | 2 | active | – | failed | `capability.executed`, `step.retrying`, `task.failed` |
| unverifiable | all three | failed | failed | 2 | active | – | failed | `verification.failed`, `observation.recorded` |
| denial | all three | failed | failed | 0 | active | – | `denied` | `permission.checked`, `permission.denied` |
| skip (required) | PR #30 | **completed** | skipped | 0 | blocked | `work_skipped` | failed, `verification.skipped=[0]` | **`task.completed`**, `step.skipped`, no `verification.passed` |
| skip (required) | PR #31 | failed | skipped | 0 | active → failed after budget | – | failed, `outcome=skipped`, `skipped_required=[0]`, `verification_status=unverified` | `task.failed`, `step.skipped` |
| skip (required) | main | **completed** | skipped | 0 | **completed** | – | failed | **`task.completed`** |
| in-doubt (crash, C08) | PR #30 / main | **completed** after resume | step 0 succeeded, step 1 non-terminal | step 1: 0 | – | – | completed episode | `task.completed` on resume |
| in-doubt (crash, C08) | PR #31 | not completed | fenced | – | – | – | no positive episode | – |

**Repeated `run_goal`, fresh engine per call, same SQLite file**
(`scripts/agent21_required_skip_repeat.py`,
`scripts/agent21_terminal_state_series.py`; tuple =
(call, returned status, next_action, reason, task_count, blockers)):

* PR #30, skip: `(1..9, 'blocked', 'resolve_blocker', 'blocked', 1, ['work_skipped'])`
  — immediate, explainable, zero manufactured tasks.
* PR #31, skip: `(1,'active','replan','task_failed',2,[]) … (5,…,6,[])`,
  `(6..9,'failed','none',None,6,[])` — converges at the sixth invocation, then stable.
* PR #30 and PR #31, failure / denial / unverifiable: identical to PR #31's skip
  series (2→6 tasks, durable `failed` from call 6, stable to call 9).
* main, skip: goal `completed` on the first invocation (false success at goal level).
* Default-planner confirmation (no test planner, memory enabled, goal
  “read agent21-absent.txt”): PR #30 → call 1 task v1 `failed` (2 attempts),
  call 2 task v2 **`completed`** with step `skipped` (0 attempts) and
  `task.completed`, goal `blocked` `work_skipped`; PR #31 → call 2 task v2
  `failed`, step `skipped`, episode `outcome=skipped`,
  `verification_status=unverified`, goal `active` with 2 tasks.

**Whole candidate suites, ordinary run (no `--runxfail`), inside each tree:**

* PR #30: `2651 passed, 3 skipped, 14 xfailed` — exit 0, first run `259.72s`,
  logged re-run `223.51s` (`agent-evidence/agent-21/suite-pr30.log`). Pinned
  strict-xfail reasons: `R3-G01`, `R3-G02`, `R3-G03`, `R3-G06`, `R21-C03`,
  `R21-C05`, `R21-C07`, `R21-C11` (×2), `R21-C12`, `R22-C08`, Issue #18.
* PR #31: `2259 passed, 2 skipped, 9 xfailed` — exit 0, first run `242.23s`,
  logged re-run `208.96s` (`agent-evidence/agent-21/suite-pr31.log`). Only the
  Issue #18 baseline defect is pinned — PR #31's suite contains **no** G01/G04/
  C03/C08 gate, so its green suite is not evidence for those contracts.
* GitHub Actions: `check-runs.total_count = 0` for both heads; combined status
  `pending`, zero statuses. Local results only.

**Machine-readable evidence** for every row above is committed under
`docs/coordination/agent-evidence/agent-21/` (gate matrices per tree, probe pytest
logs per tree, restart-separated `run_goal` series, default-planner flow dumps,
full-suite logs, a `command-manifest.txt` with each command's cwd/exit code, an
`environment.md` with toolchain versions and the pinned SHAs, plus copies of the
probe module and the four diagnostics).

## Risk

* **Merging PR #30 as-is** ships a durable false-success row: required work that
  was never attempted is persisted as `completed`, announced by
  `task.completed`, and (via C08) an interrupted required step is also completed
  on resume. Any consumer of task rows, history or the CLI would report work
  done that was not done. The goal-level `work_skipped` block and the clean
  episode/guidance behaviour mitigate, but do not repair, the task-level claim.
* **Merging PR #31 as-is** ships non-convergent goal state for skipped required
  work: five manufactured failed tasks and failed episodes per goal before the
  replan budget fails it, and G04 fails as written. It also carries no gate for
  the properties it does satisfy, so a future regression there would be silent.
* **Either candidate alone** leaves the milestone rule half-met; the two defects
  are complementary, not alternative.
* **Process risk (highest confidence, broadest blast radius):** the
  `tests/conftest.py` `sys.path` insertion makes candidate-targeted testing
  silently test the wrong tree. Agents that ran probes stored in their own
  checkout against a candidate archive may have reported `main` behaviour as
  candidate behaviour. Subprocess-based gates (C08 and anything using
  `Path(__file__).parent.parent`) have the same hazard in a stronger form.
* **Evidence risk:** with zero CI check runs on both heads, no independent
  environment corroborates any local result here.

## Recommended action

1. **Do not merge PR #30 or PR #31 as the reliability base.** Each satisfies one
   half of “required skipped work cannot become success”.
2. **Agent 6 (production owner) should combine both halves**, in this order:
   a. PR #31's task-completion contract (`engine.py:3143-3154` +
      `PlanStep.required` + `_finalize_task_outcome`) — this is what makes G01,
      C03 and C08 pass;
   b. PR #30's goal-level `work_skipped` mirror (`progress.py` Rule 9b +
      `_block_on_skipped_work`) — this is what makes G04 pass immediately;
   c. generalise (b) to every terminally unsuccessful required outcome
      (failure, denial, unverifiable) so the replan budget stays a backstop;
   d. keep PR #30's C09 in-doubt fencing (both trees already pass it).
3. **Adopt the completion-invariant probe as a shared gate** (Agent 21 can hand
   over `tests/test_agent21_30_terminal_state_proposal.py`; the gate owner should
   register per-candidate strict xfails rather than the current skip-guard).
4. **Coordination should publish the canonical integrated SHA.** Until then no
   agent can validate “the exact candidate”, and per-PR verdicts will keep
   diverging.
5. **Coordination should require import fingerprinting** in every
   candidate-targeted test, and require subprocess gates to pin the child's tree
   explicitly.
6. **Trigger CI on whichever head becomes canonical**; there is currently no
   Actions evidence for either.

## Integration

* **From PR #31 → port as requirement (and patch):** the canonical completion
  contract (“every step terminal is a coordination fact, not a success claim”),
  `PlanStep.required` defaulting to True with fail-closed serialization, the
  richer episode verification dict (`required`, `skipped_required`, `denied`,
  `in_doubt`, `verification_status`), and the C08 crash-resume behaviour.
  Per the work order, PR #31's competing outcome classifier and its retry
  defaults must **not** be ported wholesale; only the terminal-state semantics
  above are endorsed here, and they are endorsed because they were reproduced,
  not because the PR claims them.
* **From PR #30 → port as requirement (and patch):** the F03 `work_skipped`
  goal block with its stale-mirror clearing, the C09 in-doubt fencing, and the
  gate suite itself (G01-G06, C03, C08) — PR #30 is currently the only tree that
  carries these gates, which is why PR #31's green suite proves little.
* **Reject for both:** PR #30's `engine.py:3481-3499` completion rule and its
  crash-resume completion (C08); PR #31's reliance on the replan budget as the
  only convergence mechanism for skipped required work.
* **No conflict with Agent 6's ownership:** everything above is stated as a
  requirement plus a test, with no production edit by Agent 21.
* **Compatibility note for the integrator:** the two trees' episode verification
  dicts differ (PR #31 adds keys). Gates that assert exact dicts will need the
  semantic form used by C03/C08 rather than key-for-key equality.

## Publication (issue #32 direct-publication protocol)

Published per “ARION: 30-Agent Report Registry and Direct-Publication Protocol”
(issue **#32**, created 2026-12-05T02:38:38Z; work-order packet on
`coordination/30-agent-work-orders-2026-12-05`, PR **#33**):

* **Report path:** `docs/coordination/agent-reports/agent-21-terminal-state-validation.md`
  (uniquely Agent 21's file; no other agent's report touched).
* **Evidence path:** `docs/coordination/agent-evidence/agent-21/` (see Evidence).
* **Branch:** `arena/b8381118-arion`, based on `main` @ `77dad38`. Report commit
  `236896ec2eec448e0bbbd3aef83868f5e18f3beb`; evidence commit recorded in the PR.
  **Deviation, stated explicitly:** step 2 of the protocol asks for a branch named
  `agent-21/<short-topic>-2026-12-05`. This agent session is pinned to the single
  branch `arena/b8381118-arion` and is not permitted to create, rename, switch to
  or push any other branch, so the required name could not be used. The content and
  paths follow the protocol; only the branch name differs. (Agent 4's PR #34 shows
  the same arena-branch reality.)
* **Pull request:** opened from `arena/b8381118-arion` targeting
  `coordination/30-agent-work-orders-2026-12-05`, kept **open**, not merged.
* **Registry comment (step 6): BLOCKED by permissions, published by fallback.**
  `gh api repos/yashmitvats1-hash/Arion/issues/32/comments` returns
  `403 Resource not accessible by integration` (same on issue #22), even though
  `.permissions` reports `push`/`admin` true — the integration token lacks
  `issues: write`. Fallback used, as the protocol's “if an agent cannot …” clause
  allows: the complete registry entry is (a) posted as a `COMMENT` review on
  PR #44 — the only working GitHub publication channel found — and (b) committed
  verbatim as `docs/coordination/agent-evidence/agent-21/registry-submission.md`,
  including the recorded 403 responses. A two-word permission-probe review
  (`pullrequestreview-6199990075`) created while discovering the channels cannot
  be dismissed or deleted (`422 Can not dismiss a commented pull request review`)
  and remains as visible noise; this is disclosed rather than hidden.
* **Complete report published inline** (the fallback clause of issue #32 asks for
  the complete report as a comment when issue comments are unavailable):
  https://github.com/yashmitvats1-hash/Arion/pull/44#pullrequestreview-6199995531
  Registry entry review:
  https://github.com/yashmitvats1-hash/Arion/pull/44#pullrequestreview-6199993070
* **Cross-posted per-SHA verdicts** (so Agent 6 and the coordinator see them
  where the candidates live): review
  https://github.com/yashmitvats1-hash/Arion/pull/30#pullrequestreview-6199998905
  on PR #30 head `3309d2c`, and review
  https://github.com/yashmitvats1-hash/Arion/pull/31#pullrequestreview-6200000047
  on PR #31 head `baa315b`. Both are `COMMENT` reviews: nothing was approved,
  merged, dismissed or force-pushed.
* **Tested source SHAs:** PR #30 head `3309d2cc4eb3da5e045891b411a125542179762c`,
  PR #31 head `baa315b885c34e282ea4e8e450498d5459d59db6`, baseline `main`
  `77dad38ed05e4992a471f86c205a626e96ab81a0`. No GitHub Actions evidence exists for
  any of them.
* **Unresolved blocker:** the canonical integrated candidate SHA has not been
  published to this agent, so no verdict is given for “the exact candidate” —
  only per-SHA verdicts.

## Limitations

* Local sandbox only; no GitHub Actions run exists for either head
  (`check-runs.total_count = 0`), so nothing here is corroborated by CI.
* The canonical integrated candidate was never identified; all verdicts are per
  pinned SHA (`3309d2c`, `baa315b`) plus the `main` baseline `77dad38`.
* Single-process testing with restart separation (fresh engine per call over the
  same SQLite file). True concurrent multi-process contention, lease races and
  the prior-round `run_goals` post-crash busy-spin (ES-13) were **not**
  re-tested on the candidates; all repeated-call series were bounded (4 and 9
  invocations), so “no hang observed” is bounded evidence only.
* The in-doubt column relies on the shared C08/C09 gates (including their
  subprocess crash child); my own probe suite does not spawn crash children, so
  in-doubt coverage is exactly as broad as those gates.
* C09 `[memory=False]` was run on both candidates but not re-run on `main` this
  round; the `main` C09 verdict rests on the `[memory=True]` run plus prior-round
  evidence.
* C08/C09 on PR #31 and `main` were executed against **transplanted** gate
  modules (`/tmp/agent21-pr31-gates`, `/tmp/agent21-main-gates`) because the
  crash child imports from the gate module's own tree. The transplant was
  fingerprint-verified, but it is not the candidates' own committed test layout.
* Gate functions invoked directly by the runner bypass pytest fixtures; these
  gates take only `tmp_path` (and parametrized `entry`/`memory`, supplied
  explicitly), but any fixture-dependent gate would need pytest and is not
  covered by that path.
* `/tmp` candidate archives and transplants are ephemeral; the report, the probe
  file and the five `scripts/agent21_*` diagnostics persist in the workspace, and
  every archive can be rebuilt from the recorded SHAs with codeload, so each
  result is reproducible.
* Outcome classes were exercised with one required step each. Multi-step plans
  with mixed required/optional outcomes (C03's shape) were validated only through
  the shared C03 gate on PR #31.

## Verdict

* **Canonical candidate identification: NEEDS MORE EVIDENCE** — no integrated
  canonical SHA was published to this agent; per-SHA verdicts follow.
* **PR #30 `3309d2cc` (task-level truth: G01, C08): REJECT** the completion rule
  as it stands; **PORT AS REQUIREMENT** its goal-level `work_skipped` block, its
  C09 in-doubt fencing and its gate suite.
* **PR #31 `baa315b` (task-level truth: G01, C03, C08): PORT PATCH** — its
  completion contract, `PlanStep.required` and episode verification keys should
  be carried into the integrated candidate; **PORT AS REQUIREMENT** the
  still-missing goal-level terminal state for skipped required work (G04) and a
  gate that pins it.
* **`main` `77dad38`: REJECT as a base** — it fails G01, G04, C03, C08 (both
  entries) and C09 `[memory=True]`.
* **Completion-invariant probe and cross-tree runner: RETAIN** as Agent 21-owned
  artifacts, offered to the gate owner for adoption as a shared gate.
* **Overall for this work order: NEEDS MORE EVIDENCE on the canonical candidate;
  the terminal-state requirements themselves are CONFIRMED and must be met
  jointly, not by either PR alone.**
