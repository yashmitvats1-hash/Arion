# Agent 21 — Round 4: validation of the published canonical candidate `e0905fdc`

Report file: `docs/coordination/agent-reports/agent-21-terminal-state-validation-round4.md`
Author: Agent 21 (execution / terminal-state consistency validator)
Round: 4 — assignment row from issue #61 “ARION — Round 4: canonical reliability candidate and same-SHA validation”
Branch: `arena/b8381118-arion` (report PR #44, base `coordination/30-agent-work-orders-2026-12-05`)
Written: 2026-12-05 (UTC). **All results are local sandbox pytest runs. Nothing here is CI:**
`check_runs.total_count = 0` on every SHA measured.

Issue #61 assignment (verbatim):

> **Agent 21 — Terminal-state validator** — Preserve the 64-probe matrix and convert the three
> residual PR #54 failures into explicit candidate checks: first-call terminality for required
> failure/denial/unverifiable outcomes; authorization-denied goal blocker; cross-store consistency.
> Once candidate SHA is published, run run_task/run_tasks/run_goal and restart-separated repetitions;
> verify SQLite rows, completion events, goals, episodes and memory agree. No production edits.

Evidence/probe/script commit: `c847b021bc7771627695f83d350c93a87963cce3` · registry entry (issue
comments are 403 for this integration, exact error recorded):
`docs/coordination/agent-evidence/agent-21/registry-submission-round4.md`

Round-2 report (unchanged, still the record for `77dad38e` / `97d94d2c` / `4346f1fa` / `95bc87f5`):
`docs/coordination/agent-reports/agent-21-terminal-state-validation-round2.md`.

---

## 0. Headline

**A candidate SHA now exists and I measured it.** Agent 6 executed Appendix E step 1 and published
the lineage in PR #62. The candidate tip is
**`e0905fdc2b150a281cc38bd8b23dd1671e330061`** — the SHA Agent 6 asks the maintainer/Agent 1 to push
as `candidate/reliability-2026-12-05`. **That branch does not exist yet** (49 remote branches, none
matching `canonical*` / `candidate*` / `reliability*` / `integration*`), and issue #61 has **zero
comments**, so Agent 1’s canonical designation is still outstanding. My verdict is therefore against
the published SHA, not against a designated branch.

**Verdict on `e0905fdc`: HOLD / NOT READY** — agreeing with Agent 6’s own status line and with
Agent 28’s standing HOLD. The named gates all ordinary-pass (8/8 with PR #30’s *original* strict-xfail
gate text transplanted in; 18/18 with the candidate’s own text, including G05, C07×2, **C11-poisoned×2**,
C12, C08×3, C09×2), the suite is green (**2787 passed, 3 skipped, 0 failed, 0 xfailed, exit 0**), and
the required-**skipped** path is now correct and durable. But:

* the three residual PR #54 defects are **still open** on the candidate (first-call terminality,
  task minting, authorization-denied goal blocker);
* the port introduced a **new release-blocking semantic conflict**: the candidate carries **two
  unsynchronised optionality flags and two disagreeing “which steps are REQUIRED?” predicates**, so a
  step declared optional as `required=False` is silently treated as required by the engine, the goal
  evaluator and the episode record — verified required success is erased, and an optional skip blocks
  the goal;
* a corrupt or hostile plan record can declare required work optional (`optional: "yes"` coerces to
  `True`) while the twin field `required` is type-checked — an asymmetric fail-open;
* one of the three suite skips is a **false skip of a path-containment security test**, and another is
  the empty-parameter-set skip that issue #61’s CI-truth rule makes a release-gate failure.

No `arion/` edit, no shared-gate edit, no merge, no force-push. Two uniquely named Agent 21 test
artifacts and one read-only diagnostic script were added (§8).

---

## 1. What exactly was tested (SHA, tree hashes, lineage)

| role | SHA | commit tree | `arion/` | `tests/` | `scripts/` |
|---|---|---|---|---|---|
| **canonical base** (Appendix E step 1) | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` | `22121b00` | `90677684` | `6108f816` | `9190c15e` |
| **candidate tip** (measured here) | `e0905fdc2b150a281cc38bd8b23dd1671e330061` | `e2f04c5e` | `ad5e617d` | `0beec2e5` | `348c5960` |
| Agent 6’s own tested SHA | `c850715082d3618c7617669718ac785f4dec2401` | `4551aad4` | `ad5e617d` | `0beec2e5` | `348c5960` |
| lineage merge recorded by Agent 6 | `64c259c8b7ba7fb0f64f3b270a395d48c1f19738` | `e2f04c5e` | `ad5e617d` | `0beec2e5` | `348c5960` |
| PR #62 head | `8959ba233e3599e70ecf3f85a27967a2dc8a36ce` | `78baf86b` | `ad5e617d` | `0beec2e5` | `348c5960` |
| PR #54 (round-2 best tree) | `95bc87f5306503b8d23c8308b84f242378b72202` | `970a6356` | `cd22b409` | `203c3feb` | `b350c369` |
| PR #31 reference | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` | `3bf5dfc1` | `3806060e` | `fdb3153c` | `1985c4d3` |
| PR #30 refreshed head | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | `22121b00` | `90677684` | `6108f816` | `9190c15e` |
| main baseline | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `386db08d` | `86d83751` | `7b1603ff` | `41387751` |

Two identity facts that shape everything below:

1. **The canonical base `d03f4b0` is code-identical to PR #30 `97d94d2c`** — the *same tree object*
   `22121b00ed3ad173716c789ac7ab2dfbba47abb5`. The rebase onto `main` changed history, not content
   (PR #30’s base `8e490eff` is already an ancestor of `main` `77dad38`). I therefore did **not**
   re-run the 4-minute suite on `d03f4b0` (round-2 log applies verbatim), but I **did** download the
   `d03f4b0` tarball and re-run both probe matrices on it: they reproduce PR #30’s numbers exactly
   (64-probe `20 failed, 44 passed`; focused checks `10 failed, 11 passed, 15 skipped`).
2. **`e0905fd`, `c850715`, `64c259c8` and PR #62’s head `8959ba23` share one `arion/` + `tests/`
   pair** (`ad5e617d` / `0beec2e5`). Whichever of them becomes the named branch, the *code* I measured
   is the code that ships. `arion/` `ad5e617d` differs from PR #30 (`90677684`), PR #31 (`3806060e`)
   and PR #54 (`cd22b409`), so nothing was carried over by assumption: every number here was
   re-measured on a fresh tarball of `e0905fd`.

Environment: Debian 12, CPython 3.11.2, pytest 9.2.0, sqlite 3.40.1, 2 cores, venv rebuilt this
session (`pip install -e '.[dev]'`). Trees extracted with `codeload.github.com/.../tar.gz/<sha>`.
Every command, cwd, exit code and output file: `round4-2026-12-05/command-manifest.txt`.

**CI:** `check_runs.total_count = 0` and combined status `pending` on `d03f4b0`, `c850715`,
`e0905fd`, `64c259c8`, `8959ba23`, `95bc87f5`, `97d94d2c`, `4346f1fa`, `77dad38`. Exit criterion 6 of
issue #61 (a real GitHub Actions run on the exact candidate SHA) is **NOT RUN** and is Agent 27’s.

---

## 2. Harness: preserved matrix + the three residuals converted into named checks

**Preserved.** `tests/test_agent21_30_terminal_state_proposal.py` is byte-identical to the round-2
publication (md5 `f1ee3371f28c90b4b3085f662aaab67c`, frozen copy in
`round4-2026-12-05/terminal-state-probe-64.py`); its 64 node ids are unchanged. As a control that the
sandbox reset changed nothing, I re-ran it against PR #54, PR #31, PR #30 and main: **3F/61P, 7F/57P,
20F/44P, 25F/39P** — identical to round 2.

**Converted.** New module `tests/test_agent21_61_candidate_terminality_checks.py` (36 tests, md5
`70971ec7a5e0313a189c2d7b18037f91`, frozen copy `round4-2026-12-05/r4-candidate-checks-36.py`) turns
the three residual PR #54 failures into individually reportable candidate checks, and adds what the
candidate makes newly testable:

| check | node ids | issue #61 rule |
|---|---|---|
| **1 first-call terminality** | `test_r4_first_call_terminality_for_required_unsuccess[failure\|denial\|unverifiable\|skip]` | required failure/denial/unverifiable must reach a durable non-success state; the replan budget is a backstop only |
| **2 no manufactured tasks** | `test_r4_repeated_run_goal_never_mints_a_new_task[…×4]` | repeated invocations must not mint a new failed task each time |
| **3 authorization blocker (+ negative control)** | `test_r4_step_correlated_denial_reaches_a_durable_authorization_blocker`, `test_r4_ordinary_failure_is_not_relabelled_as_an_authorization_denial` | denial only from a step-correlated authorization decision; never from error text |
| **4 cross-store consistency** | `test_r4_task_row_completion_event_goal_episode_and_memory_agree[…×7]`, `test_r4_one_invocation_records_at_most_one_episode_per_task[…×3]` | task row, completion events, goal, episode, memory must agree |
| **5 one plan, one required set** | `test_r4_required_predicates_agree_for_one_plan[required_false\|optional_true]`, `test_r4_persisted_episode_required_list_matches_the_completion_predicate[…×4]`, `test_r4_optionality_survives_a_persistence_round_trip[…×2]`, `test_r4_optional_unsuccess_never_erases_verified_required_success[…×4]`, `test_r4_a_plan_with_no_required_work_is_never_completed` | optional unsuccess must not erase verified required success; optionality must never weaken the contract |
| **6 legacy default** | `test_r4_legacy_step_without_optionality_flags_rehydrates_as_required`, `test_r4_non_boolean_optionality_flag_fails_closed` | legacy records with no required flag default to required |

Both modules are `skipif`-gated on `AGENT21_EXPECT_ARION`, so in the shared suite they report
`64 skipped` and `36 skipped` (exit 0) and cannot redden another agent’s run. Both were run from a
conftest-free directory with the `arion.__file__` fingerprint asserted, because `tests/conftest.py:15`
inserts its own tree at the head of `sys.path` (round-1 finding, still live). Subprocess gates were run
against a **transplant** of PR #30’s original gate modules into a copy of the candidate tree
(`/tmp/agent21-cand-gates`, md5-verified `10298f91…` / `4de544c0…` / `e31de84d…` — the same three files
used in round 2), so the C08 crash child imports the candidate and not the host checkout.

**Zero setup/import errors anywhere**: every failure quoted below is an `AssertionError` inside a check
body, which is the difference between a reproduced contract violation and a harness that could not
express the case.

---

## 3. Results on the candidate `e0905fdc`

### 3.1 Matrices

| suite | candidate `e0905fd` | canonical base `d03f4b0` | PR #54 `95bc87f5` | PR #31 `4346f1fa` | PR #30 `97d94d2c` | main `77dad38` |
|---|---|---|---|---|---|---|
| 64-probe matrix | **9 failed, 55 passed** | 20F, 44P | 3F, 61P | 7F, 57P | 20F, 44P | 25F, 39P |
| 36 focused round-4 checks | **11 failed, 25 passed, 0 skipped** | 10F, 11P, 15S | 7F, 21P, 8S | 8F, 20P, 8S | 10F, 11P, 15S | 12F, 9P, 15S |

Skips in the focused module mean “this tree cannot express that spelling / has no such predicate”, so
the candidate is the only tree where all 36 checks are actually executable — itself a signal that it
is the first tree with a complete optionality contract. Its 11 failures:

```
test_r4_first_call_terminality_for_required_unsuccess[failure|denial|unverifiable]
test_r4_repeated_run_goal_never_mints_a_new_task[failure|denial|unverifiable]
test_r4_step_correlated_denial_reaches_a_durable_authorization_blocker
test_r4_required_predicates_agree_for_one_plan[required_false]
test_r4_optional_unsuccess_never_erases_verified_required_success[optional_failure-required_false]
test_r4_optional_unsuccess_never_erases_verified_required_success[optional_skip-required_false]
test_r4_non_boolean_optionality_flag_fails_closed
```

PR #54 fails exactly seven of these — the three residuals from round 2 — and nothing else, which is
the control that this module measures what it claims to measure.

### 3.2 Named gates (issue #45/#61 list) — **all ordinary-passing on the candidate**

Pinned runner, `arion_matches_pin: true`, xfail markers inert (equivalent to `--runxfail`):

| gate | candidate `e0905fd` with **PR #30’s original strict-xfail text** transplanted | candidate `e0905fd` with its **own** text |
|---|---|---|
| G01 skipped required step ≠ completed task | **PASS** | **PASS** |
| G02 not-run step yields no capability claim | — | **PASS** |
| G03 error text is not authorization evidence | — | **PASS** |
| G04 skipped required work → terminal goal state | **PASS** | **PASS** |
| G05 episode denial provenance requires a denial event | — | **PASS** |
| G06 interrupted step not replayed without a retry declaration | — | **PASS** |
| C03 optional step skipped doesn’t block, teaches nothing | **PASS** | **PASS** |
| C05 permission belief requires an authorization decision | — | **PASS** |
| C07 structural verification ≠ verified success (×2) | — | **PASS / PASS** |
| **C11 poisoned** (legacy episode, poisoned belief) | — | **PASS / PASS** |
| C12 later success corrects the earlier avoid | — | **PASS** |
| C08 precondition (crash child exit 86, step non-terminal) | **PASS** | **PASS** |
| C08 in-flight step ≠ success `[run_task]` / `[run_tasks]` | **PASS / PASS** | **PASS / PASS** |
| C09 in-doubt second restart fenced `[memory=True]` / `[False]` | **PASS / PASS** | **PASS / PASS** |

`8/8` and `18/18`, evidence `gate-matrix-cand-e0905fd-{pr30-original-gates,own-gates}.json`. The
transplant matters: it proves the gates were not weakened to make them green. Strict-xfail count on the
candidate: **0** (all three `*_UNFIXED_GATES` tuples empty; issue-18 `FIXED_GATES` carries all twelve
findings F01–F12 **including F11** as ordinary passing tests).

### 3.3 Restart-separated repetitions and cross-store agreement

Nine `run_goal` invocations, each with a **fresh engine over the same SQLite file**
(`series-cand-e0905fd-9calls.json`):

| outcome | returned (calls 1→9) | `task_count` | goal blockers | `next_action` | task row / steps / attempts | episodes |
|---|---|---|---|---|---|---|
| **skip** (required, arrives SKIPPED) | `blocked` ×9 | **1, stable** | `work_skipped` | `resolve_blocker` | `failed` / `['skipped']` / `[0]`, **0 `task.completed`** | `failed`, verification `skipped:[0] required:[0] achieved:false` |
| **failure** | `active`×5 then `failed` at call 6 | **2→6** | `[]` | `replan`×5 then `none` | `failed` / `['failed']` / `[2]` | `failed`×6, `failed:[0]` |
| **denial** (live policy refuses `filesystem.write`) | `active`×5 then `failed` at call 6 | **2→6** | **`[]`** | `replan`×5 | `failed` / `['failed']` / `[0]` | **`denied`×6**, `denied:[0]`, policy `write_verified` |
| **unverifiable** | `active`×5 then `failed` at call 6 | **2→6** | `[]` | `replan`×5 | `failed` / `['failed']` / `[2]` | `failed`×6 |

* The **skip** row is what issue #61 asks for and it is now right: durable non-success on the first
  call, `resolve_blocker` rather than `replan`, no manufactured tasks, no completion event. It also
  holds through the product’s own `DeterministicPlanner` + memory flow
  (`default-flow-cand-e0905fd.json`: call 2 → task **`failed`** over steps `[['failed'],['skipped']]`,
  goal `blocked`/`work_skipped` — PR #30 and the canonical base record `completed` there).
* **failure / denial / unverifiable are unchanged from PR #54, PR #31, PR #30 and main**: bounded
  late convergence at the `max_replans=5` budget, with one new failed task row per invocation. Issue
  #61 states the budget is a backstop, not the terminality mechanism → **FAIL**, checks 1 and 2.
* **denial** is correctly provenanced at *episode* level (outcome `denied`, `verification.denied:[0]`,
  and G05/C05/G03 pass, so nothing is inferred from error text) but produces **no goal-level
  blocker** → **FAIL**, check 3. PR #31 `4346f1fa` is still the only measured tree that records a
  durable `authorization_denied` blocker with a stable task count; that remains a port requirement.
* Cross-store agreement for the unsuccessful classes is otherwise clean: `task.completed` appears
  **iff** the row is `completed`, no positive episode / `prefer` guidance / achievability belief is
  promoted for unperformed work, and one invocation records at most one episode per task (checks 4
  and 7 **PASS** on the candidate for `success`, `failure`, `skip`, `denial`, `unverifiable`).

### 3.4 **NEW — two competing “which steps are REQUIRED?” predicates (release blocker)**

The candidate’s `PlanStep` carries **both** flags, `optional: bool = False` (`models.py:247`) and
`required: bool = True`, and `PlanStep.from_dict` reads **both** (`models.py:333` and `:336`). But the
functions that answer “which steps are required?” do not agree
(`candidate-optionality-predicates.txt`, check `test_r4_required_predicates_agree_for_one_plan[required_false]`):

```
required_false: the functions that decide REQUIRED work disagree about the same persisted task:
  {'arion.state.models.task_required_steps': [0, 1],
   'arion.state.outcomes.step_is_required': [0],
   'arion.state.outcomes.evaluate_completion.required': [0]}
Raw step flags: {'flag required==True': [0], 'flag optional==False': [0, 1]}
```

* `arion/state/models.py:173-175` — `task_required_steps()` returns
  `[s for s in task.steps if not getattr(s, "optional", False)]`: it **ignores `PlanStep.required`**.
* `arion/orchestration/engine.py:3566-3583` — `_task_completion()`, documented “the canonical
  completion predicate”, calls `task_required_steps(task)`. So does `models.task_achieved()`.
* `arion/memory/lifecycle.py:189-190` — the persisted episode record’s `required`/`optional` lists are
  computed inline from `getattr(s, "optional", False)` only.
* `arion/state/outcomes.py:82-93` — `step_is_required()` honours **both** spellings; it is used by
  `outcomes.evaluate_completion()` (`outcomes.py:330`), whose docstring calls it “The authoritative
  task-completion predicate”. **`evaluate_completion` has zero production callers and zero test
  callers on this tree** (`grep -rn "evaluate_completion" arion/ tests/` → only its definition and its
  `__all__` entry). The function documented as authoritative is dead code, and it disagrees with the
  function that actually decides.

Consequences, measured (`optional-dump-cand-e0905fd.json`, `series-cand-e0905fd-optional.json`):

| plan spelling | `optional_failure` | `optional_skip` |
|---|---|---|
| **`required=False`** (PR #31 / PR #54 convention; accepted and persisted by `from_dict`) | task **`failed`**, goal **`active`**, `task_count` **2→6** over 5 calls, episode `failed`, record `required:[0,1] optional:[]` — verified required success **erased** | task **`failed`**, goal **`blocked` `work_skipped`**, `task_count` 1, episode `failed`, record `required:[0,1]` — an optional skip **blocks the goal** |
| **`optional=True`** (the candidate’s native spelling) | task `completed`, goal `completed`, 1 positive episode vs 1 COMPLETED row, `prefer` guidance scoped to `agent21-present.txt`, belief positive only for the required resource — **PASS** | same, `verification.skipped:[1]` — **PASS** |

So the same declaration, written the way two of the three source branches write it, produces a
different product. This is precisely the “silent semantic conflict in `state/models.py`” that issue #61
asks Agent 1 to resolve explicitly, and it violates the release blocker “optional failed/skipped work
must not erase verified required success”. It is **not** a probe-convention artifact: `PlanStep`
exposes `required`, `from_dict` deserialises it with a fail-closed default, `to_dict` serialises
`required: False`, and `outcomes.step_is_required` treats it as authoritative — the engine simply
never asks that function.

Note the direction of the error is fail-**closed** for completion (optional work is upgraded to
required, so nothing false is reported as success) and fail-**open** for liveness (the goal blocks or
keeps replanning over work the plan declared optional). Both are wrong, and the second is what mints
tasks.

### 3.5 **NEW — a corrupt `optional` value silently removes work from the required set**

```
$ PlanStep.from_dict({..., "status": "succeeded", "attempts": 1, "optional": "yes"}).optional
True
```

`models.py:333` coerces with `bool(d.get("optional", False))`, so **any** truthy junk (`"yes"`,
`"no"`, `1`, `[0]`) marks a step optional, while the twin field is type-checked at `models.py:336`
(`required=(d.get("required", True) if isinstance(..., bool) else True)`). Check
`test_r4_non_boolean_optionality_flag_fails_closed` **FAILS** on the candidate. Issue #61’s rule for
retry metadata — undeclared means UNKNOWN, never implicitly safe — applies with more force here,
because an accidentally-optional step disappears from the completion predicate entirely.

### 3.6 Full suite and reviewed skip accounting

```
cwd=/tmp/agent21-cand
$ env PYTHONPATH=/tmp/agent21-cand .venv/bin/python -m pytest -o addopts='' -q -rxs -p no:cacheprovider
2787 passed, 3 skipped in 241.70s (0:04:01)      exit 0
```

`suite-cand-e0905fd.log`. **0 failed, 0 xfailed** — this independently confirms Agent 6’s reported
count (`2787 passed, 3 skipped, 0 failed, 0 xfailed`) on the same code (`arion ad5e617d`,
`tests 0beec2e5`). The three skips, reviewed individually as issue #61 requires:

1. `tests/smoke/test_live_provider.py:265` — `ARION_LLM_BASE_URL` / `ARION_LLM_API_KEY` not set.
   **Legitimate** (no provider credentials in the sandbox).
2. `tests/test_capabilities.py:53` — “symlinks not supported on this platform”. **FALSE SKIP.**
   Symlinks *are* supported here (`os.symlink` succeeds; `scripts/agent21_symlink_false_skip_repro.py`,
   evidence `symlink-false-skip-repro.json`). The `sandbox` fixture (`tests/conftest.py:64-70`) already
   creates `escape.txt` as a symlink, so `test_escape_via_symlink_blocked`’s own
   `link.symlink_to(outside)` raises `FileExistsError` — an `OSError` subclass — and the `except
   OSError` turns a fixture collision into a platform claim. A **path-containment security test never
   runs**. Pre-existing on every tree I measured (candidate, canonical base, PR #54, PR #31, PR #30,
   main), so it is not introduced by the port; issue #61 assigns F19-10 to **Agent 19**, and this is
   supplied as reproduction only.
3. `tests/test_issue18_audit_regressions.py:74` — “got empty parameter set”. `UNFIXED_GATES = []`, so
   the strict-xfail parametrization has no members; all twelve issue-18 findings (F01–F12, **including
   F11**) live in `FIXED_GATES` and pass ordinarily (`23 passed, 1 skipped`). The skip is a harness
   artefact, **but issue #61’s CI-truth rule is explicit**: “empty parameter sets … fail the release
   gate”, and Agent 2 is told to “resolve F11 empty-parameter/silent-skip accounting”. So this skip
   blocks exit criterion 3 as written, even though nothing is being hidden. Cheapest fix: drop the
   empty parametrization (keep the mechanism behind a non-parametrized test that asserts the registry
   is empty) so the suite reports `2787 passed, 2 skipped`.

---

## 4. Comparison with the other trees, on the focused checks

| check | candidate `e0905fd` | base `d03f4b0` (= PR #30) | PR #54 `95bc87f5` | PR #31 `4346f1fa` | main `77dad38` |
|---|---|---|---|---|---|
| 1 first-call terminality (failure/denial/unverifiable) | **FAIL ×3** | FAIL ×3 | FAIL ×3 | FAIL ×2 (**denial PASS**) | FAIL ×3 (+`skip`) |
| 2 no minted tasks across repetitions | **FAIL ×3** | FAIL ×3 | FAIL ×3 | FAIL ×2 (**denial PASS**) | FAIL ×4 |
| 3 authorization-denied goal blocker | **FAIL** | FAIL | FAIL | **PASS** | FAIL |
| 3b failure not relabelled as denial | PASS | PASS | PASS | PASS | PASS |
| 4 cross-store agreement ×7 | **PASS ×7** | FAIL on `skip`, `optional_failure`, `optional_skip` | PASS ×7 | FAIL on `optional_failure` | FAIL ×3 |
| 5 predicates agree (`required_false`) | **FAIL** | NOT PRESENT (no optionality) | PASS | NOT PRESENT (no predicate fn) | NOT PRESENT |
| 5 optional unsuccess doesn’t erase required success | **FAIL ×2 (`required_false`), PASS ×2 (`optional_true`)** | FAIL ×4 | PASS ×2 (`required_false`) | FAIL ×1 | FAIL ×4 |
| 5 all-optional plan never completed (P0) | **PASS** | PASS | PASS | **FAIL** (all-optional plan reported COMPLETED) | PASS |
| 6 legacy record defaults to required | **PASS** | NOT PRESENT | PASS | NOT PRESENT | NOT PRESENT |
| 6 non-boolean flag fails closed | **FAIL** | NOT PRESENT | PASS (`required` type-checked) | NOT PRESENT | NOT PRESENT |

Two things worth the coordinator’s attention besides the candidate itself:

* **PR #31 violates P0**: a plan whose only step is optional is reported **COMPLETED**
  (`steps=['succeeded'] attempts=[1]`). The candidate and PR #54 both refuse it. Another reason not
  to port PR #31’s classifier wholesale.
* **PR #54 remains the cleanest tree on the optional/cross-store axes** — but it expresses optionality
  only as `required`, and the candidate’s engine reads only `optional`. Whichever branch is chosen as
  the port base, the flag unification in §3.4 has to happen, or PR #54’s optional semantics will be
  lost exactly as they were here.

---

## 5. Verdict

**Canonical candidate `e0905fdc2b150a281cc38bd8b23dd1671e330061` (code ≡ `c850715` ≡ `64c259c8` ≡
PR #62 head `8959ba23`): HOLD / NOT READY.** Local evidence only; no CI; branch not yet designated.

Ordinary-passing at this SHA, measured independently: 8/8 transplanted gates, 18/18 own gates
(including **C11-poisoned ×2**, C12, G05, C07×2, C08×3, C09×2), full suite `2787 passed, 0 failed,
0 xfailed`, zero strict xfails, issue-18 F05–F12 **including F11** preserved as ordinary tests,
required-**skipped** work terminal and durable on the first call with no manufactured tasks, and clean
cross-store agreement for `success`/`failure`/`skip`/`denial`/`unverifiable`.

Open at this SHA, in priority order:

* **D5 (new, release-blocking)** — two unsynchronised optionality flags and two disagreeing required-set
  predicates; `required=False` is ignored by the engine, the goal evaluator and the episode record, so
  optional failure erases verified required success (and mints tasks) while optional skip blocks the
  goal. `outcomes.evaluate_completion`, documented as authoritative, is dead code. §3.4.
* **D1** — no first-call durable terminal goal state for required `failure`/`denial`/`unverifiable`;
  `task_count` 2→6 to the `max_replans` backstop. §3.3. (Agent 6 already lists this as not yet ported.)
* **D2** — no goal-level `authorization_denied` blocker for a step-correlated denial, although episode
  provenance is correct. PR #31 has the behaviour to port. §3.3.
* **D6 (new)** — non-boolean `optional` coerces truthy and removes work from the required set, while
  `required` is type-checked. §3.5.
* **D7 (new, not introduced by the port)** — false skip of the symlink-escape containment test, and the
  empty-parameter-set skip that issue #61’s CI-truth rule makes a release-gate failure. §3.6.
* **D4** — no GitHub Actions run (`check_runs = 0`) and no designated canonical branch; exit criteria
  1, 6 and 7 of issue #61 cannot be met from where I sit.

**NOT REPRODUCED on the candidate:** any false-success task row (PR #30’s defect is gone, including
through the default planner); positive memory promotion for unperformed work; duplicate episodes for
one invocation; a skipped step silently executed; the round-2 PR #54 whole-suite concurrency failure
(`test_read_write_interaction_same_resource`) — the candidate’s suite is green in one run, and that
failure did not reproduce in round 2 either (20 isolated runs + a green re-run). It stays classified
**NOT REPRODUCED / INCONCLUSIVE**, not fixed-by-inspection.

**NOT RUN this round:** release-grade F10 child-import attestation (Agent 29’s SG-01/SG-05 — the C08
precondition gate passes, but that is not the attestation issue #61 requires); true multi-process
concurrency/lease races; `run_goals` post-crash busy-spin (ES-13); model-backed planning (no provider
credentials); mixed plans beyond two steps; all deferred-lane subsystems. Repeated-call series bounded
at 1/4/5/9 invocations.

---

## 6. Recommended minimal fix set for Agent 6 (sole production-code writer)

1. **One predicate.** Make `arion.state.models.task_required_steps` delegate to
   `arion.state.outcomes.step_is_required` (or the reverse), and make
   `arion/memory/lifecycle.py:189-190` use it, so `required=False` and `optional=True` are the same
   declaration everywhere. Then either keep both fields synchronised in `to_dict`/`from_dict` or drop
   one. Add a gate: *the required set is a function of the plan, not of the module that asks.*
   My `test_r4_required_predicates_agree_for_one_plan` and
   `test_r4_persisted_episode_required_list_matches_the_completion_predicate` are ready to pin it.
2. **Fail closed on junk.** `optional` must be honoured only when `isinstance(value, bool)`, exactly as
   `required` already is (`test_r4_non_boolean_optionality_flag_fails_closed`).
3. **Close D1/D2** as in round 2: generalise the existing `work_skipped` blocker path to every
   terminally unsuccessful required outcome so the goal reaches a durable non-success state on the
   **first** invocation and repetitions add no task row; and add the step-correlated
   `authorization_denied` blocker (PR #31’s behaviour) while keeping G03/G05/C05 provenance discipline.
4. **Wire up or delete `outcomes.evaluate_completion`.** Dead code documented as “the authoritative
   task-completion predicate” is a trap for the next porter — it is how §3.4 arose.
5. **Skip accounting:** remove the empty `UNFIXED_GATES` parametrization (or make it a non-parametrized
   registry assertion), and let `test_escape_via_symlink_blocked` use the link the `sandbox` fixture
   already created instead of re-creating it (Agent 19 owns F19-10; the reproduction is committed).

Both of my suites are read-only and pinned; re-verifying a new SHA is two commands (§7).

**For Agent 1:** `arion/state/models.py` is on your silent-semantic-conflict list, and §3.4 is exactly
such a conflict — PR #30/base has neither flag, PR #31 and PR #54 use `required`, Agent 6’s round-3
transplant uses `optional`, and the merged candidate carries both without a single reader. Please name
the authoritative spelling in the integration record when you designate the branch.

**For Agent 2:** node ids for every check above are in §2; the 36 focused checks are
`tests/test_agent21_61_candidate_terminality_checks.py::test_r4_*` and the preserved matrix is
`tests/test_agent21_30_terminal_state_proposal.py` (64 ids, unchanged since round 2).

**For Agent 27/28:** no candidate SHA has any Actions run; my numbers are local and are labelled as
such everywhere.

---

## 7. Reproduce

```
# matrices (pinned + fingerprinted, from a conftest-free directory)
cd /tmp && PYTHONPATH=<tree> AGENT21_EXPECT_ARION=<tree>/arion/ python -m pytest -o addopts='' \
  -q -rf --tb=line -p no:cacheprovider \
  /tmp/agent21-probe/test_agent21_30_terminal_state_proposal.py \
  /tmp/agent21-probe/test_agent21_61_candidate_terminality_checks.py

# gates (the runner refuses to report unless arion_matches_pin is true)
python scripts/agent21_cross_tree_gates.py --pin /tmp/agent21-cand-gates \
  --gate-source /tmp/agent21-cand-gates --gates test_g01_... test_g04_... test_c03_... \
  test_c08_concurrent_crash_leaves_a_required_step_non_terminal \
  'test_c08_concurrent_crash_in_flight_step_is_not_success:entry=run_task' ...

# durability / agreement / flows
python scripts/agent21_terminal_state_series.py /tmp/agent21-cand 9
python scripts/agent21_terminal_state_series.py /tmp/agent21-cand 5 optional_failure,optional_skip
python scripts/agent21_optional_outcome_dump.py /tmp/agent21-cand
python scripts/agent21_required_skip_repeat.py --pin /tmp/agent21-cand --calls 4
python scripts/agent21_default_flow_detail.py /tmp/agent21-cand
python scripts/agent21_symlink_false_skip_repro.py /tmp/agent21-cand ...   # read-only

# full suite
cd /tmp/agent21-cand && PYTHONPATH=/tmp/agent21-cand python -m pytest -o addopts='' -q -rxs -p no:cacheprovider
```

---

## 8. Evidence index — `docs/coordination/agent-evidence/agent-21/round4-2026-12-05/`

| file | what it proves |
|---|---|
| `command-manifest.txt` | every command, cwd, exit code, output file — and the statement that none of them is CI |
| `terminal-state-probe-64.py`, `r4-candidate-checks-36.py` | frozen copies of the two modules actually run (md5s in §2) |
| `agent21_optional_outcome_dump.py`, `agent21_symlink_false_skip_repro.py` | frozen copies of the read-only diagnostics |
| `probe64-{cand-e0905fd,candbase-d03f4b0,pr54-95bc87f5-control,pr31-4346f1fa,pr30-97d94d2c,main-77dad38}.log` | §3.1 / §4 matrix, with `-rf` failure names |
| `r4checks-{cand-e0905fd,candbase-d03f4b0,pr54-95bc87f5,pr31-4346f1fa,pr30-97d94d2c,main-77dad38,unpinned}.log` | §3.1 / §4 focused checks, incl. the shared-suite-safety control |
| `gate-matrix-cand-e0905fd-pr30-original-gates.json` | §3.2 8/8 with PR #30’s original strict-xfail text transplanted (md5-verified) |
| `gate-matrix-cand-e0905fd-own-gates.json` | §3.2 18/18 with the candidate’s own text |
| `series-cand-e0905fd-9calls.json`, `series-cand-e0905fd-optional.json` | §3.3 / §3.4 nine- and five-call restart-separated series |
| `repeat-cand-e0905fd.json`, `default-flow-cand-e0905fd.json` | §3.3 per-call durable detail and the default-planner + memory flow |
| `optional-dump-cand-e0905fd.json`, `optional-dump-pr54-95bc87f5-control.json` | §3.4 five-store dumps, candidate vs the tree that got it right |
| `optional-dump-candbase-d03f4b0.log` | canonical base cannot express optionality (exit 1 by design) |
| `candidate-optionality-predicates.txt` | §3.4 source-level evidence with line numbers, the dead-code grep, and the withdrawn `__pycache__` item |
| `symlink-false-skip-repro.json` | §3.6 the false skip, on six trees |
| `suite-cand-e0905fd.log` | §3.6 full suite, 2787 passed / 3 skipped / exit 0, with skip reasons |

Round-1 and round-2 evidence remain untouched in `docs/coordination/agent-evidence/agent-21/` and
`.../round2-2026-12-05/`.

---

## 9. Freeze, permissions and protocol compliance

* **No `arion/` edit**: `git diff 77dad38e..HEAD -- arion/` is empty. Agent 6 is the sole
  production-code writer.
* **No shared-harness or shared-gate edit.** PR #30’s gate modules were copied into a throwaway
  `/tmp` tree for the transplant run; nothing under another agent’s ownership was modified. The
  symlink finding is reproduced by a **new read-only script**, not by editing `tests/conftest.py` or
  `tests/test_capabilities.py`.
* **Only uniquely named Agent 21 files added**: this report,
  `tests/test_agent21_61_candidate_terminality_checks.py`,
  `scripts/agent21_symlink_false_skip_repro.py`, the round-4 evidence directory, and
  `docs/coordination/agent-evidence/agent-21/registry-submission-round4.md`.
* No merge, rebase, transplant of PR #31, force-push, branch-protection or permission change. PR #44
  stays **open and unmerged**; nothing was routed through the repository owner.
* **No local pytest run is called CI** anywhere in this report; §1 and §3.6 state the absence of
  Actions evidence explicitly.
* Branch deviation as in rounds 1–2: the protocol asks for `agent-21/<topic>-2026-12-05`, but this
  session is pinned to `arena/b8381118-arion` and may not create, rename, switch to or push any other
  branch — which is also why I cannot create `candidate/reliability-2026-12-05` myself.
* **Issue comments remain impossible** for this integration (`403 Resource not accessible by
  integration` on `/issues/61/comments`, re-verified this round; the exact text is in
  `registry-submission-round4.md`). Per issue #61 rule 7, the complete response is published in the
  repository, in the PR #44 conversation, and as a per-SHA review on PR #62.
