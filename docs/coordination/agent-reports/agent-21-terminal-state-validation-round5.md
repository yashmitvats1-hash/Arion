# Agent 21 — Round 5 (issue #78): persisted terminal states and repeated calls on the frozen validation SHA

**Lane:** Agent 21 — execution / terminal-state consistency validator.
**Assignment (issue #78 §4, Phase A):** *"Agent 21: independently validate persisted task/goal/step terminal states and repeated-call behavior; coordinate with Fresh-04/12."*
**Verdict: HOLD / NOT READY.** The frozen pin is not a release candidate. Local sandbox pytest only — **nothing in this report is CI evidence**.
**Production code changed by me: none.** Zero edits under `arion/**`, shared gates, shared fixtures, `docs/agent_reports/**`, or any other agent's namespace.

| Field | Value |
|---|---|
| Frozen validation ref | `candidate/reliability-2026-12-05` |
| **Frozen validation SHA (everything below was measured on this exact commit)** | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** |
| Commit tree / subtrees | tree `5410763b`; `arion` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`; `tests` `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`; `scripts` `4d762df6` |
| Merge parents / date | `2538aba9` + `8ba63203`, committed 2026-12-05T10:10:50Z |
| Lineage vs `main` `77dad38e` | behind **0**; ahead **61** (`gh api compare`), **38** (`git rev-list --count --first-parent`), **159** (`git rev-list --count`) — three defensible numbers for the same pin, so this report cites `behind_by = 0` plus the tree objects instead of a bare count |
| Lineage vs round-4 candidate `e0905fdc` | ahead 9 / behind 0; **`git diff --stat e0905fdc..5c505a41 -- arion/` is EMPTY** (15 changed files, none under `arion/`) |
| `arion/` byte identity | inventory md5 over 78 files = `a5c8328f5b6b90ef678eb0b46266edb9`, computed from a pristine codeload extraction (`/tmp/agent21-pristine`) and re-verified at run time inside every probe run by check `test_r5_tree_fingerprint_the_frozen_pin_was_really_imported` |
| CI truth on the pin | `check_runs.total_count = 0`; combined status `pending`; repository has **0 workflows, 0 runs** |
| Environment | Linux 6.1.158+ x86_64, **2 CPUs**, 3939 MB RAM; CPython 3.11.2; pytest 9.2.0; sqlite 3.40.1; `.venv` recreated this round (`python3 -m venv .venv && pip install -e '.[dev]'`) |
| Editable-install hazard (declared) | `pip list` resolves `arion 0.1.0` to `/home/user/Arion` (= `main`'s code). Every measurement therefore pins `PYTHONPATH` to the tree under test **and** is guarded by the byte-level import fingerprint above; a run whose fingerprint does not match is invalid, not merely noisy |
| My branch / PR | `arena/b8381118-arion`, PR **#44** (open, unmerged, base `coordination/30-agent-work-orders-2026-12-05` — verified this round, no base change needed) |
| Report + evidence paths | `docs/coordination/agent-reports/agent-21-terminal-state-validation-round5.md`, `docs/coordination/agent-evidence/agent-21/round5-2026-12-06/` (30 files) |
| Prior rounds | round 1 (issue #32), round 2 (issue #45), round 4 (issue #61, verdict HOLD on `e0905fdc`). Round 3 was never published as a report; its leftovers remain untracked and uncommitted |

---

## 1. What Phase A required, and what I did

Issue #78 §4 Phase A: inspect the Fresh reports and evidence, record **REPRODUCED / CONTRADICTED / INCONCLUSIVE** *on the frozen SHA*, and publish **minimal acceptance criteria**. Nobody moves the frozen SHA. I did not start any candidate-specific rerun against a moving branch (Phase C is Agent 1's designation, not mine).

Measured on `5c505a41`, in this order:

1. Pin identity, ancestry, subtree hashes, production delta, CI truth (§2, `pin-verification.txt`).
2. The **full pinned suite three times** — once with the pin's own `addopts` overridden and twice with the shipped configuration (§3.1).
3. The pin's **own gate family** (issue-18 F01–F12 + F10 child-import attestation + F10 crash recovery), with exact node IDs (§3.2).
4. A **new 108-item round-5 check module** in my own namespace (§3.3), plus a **byte-identical re-run** of my round-2 64-probe module and round-4 36-check module (§3.4).
5. **Bounded repeated-call series with corrected invocation accounting** (§3.5) and an **entry-path sensitivity** experiment (§3.6).
6. Independent cross-checks of **Fresh-04** (§3.8) and **Fresh-12** (§3.7), and of the harness false-green items issue #78 §2 lists as cross-cutting (§3.9).

No count in this report is pooled with any other SHA or environment. Where a round-4 number is quoted for comparison it is labelled with its own SHA (`e0905fdc`).

---

## 2. Harness, guards and the import trap

* **Import trap.** Every tree's `tests/conftest.py:15` inserts *that* tree into `sys.path[0]`. My probe modules are therefore executed as byte-identical copies from `/tmp/agent21-probe` (no `conftest.py` in scope) with `PYTHONPATH=/tmp/agent21-frozen`, and each module asserts the imported tree's identity before any contract check.
* **Skip guard.** All three Agent-21 modules carry `pytestmark = pytest.mark.skipif(not os.environ.get("AGENT21_EXPECT_ARION"), ...)`. In the shared repository suite they report **skips, never greens** — re-verified this round by check `test_r5_agent21_probe_modules_are_inert_in_the_shared_suite` (PASS).
* **Bounded series.** Every repeated-call series is bounded and the bound is declared: 1, 2, 3, 5 and 9 invocations. Nothing loops until convergence.
* **Scenario builders are single-sourced.** The round-5 module imports the round-2 64-probe module *by file path* and the round-4 module *by file path*, so there is exactly one definition of each outcome class across rounds 2/4/5 and they cannot drift. md5 of the frozen copies: `f1ee3371f28c90b4b3085f662aaab67c` (64-probe), `70971ec7a5e0313a189c2d7b18037f91` (round-4 36-check).
* **Outcome classes.** `success`, `failure` (capability error), `unverifiable` (executed, verification policy unsatisfiable), `skip` (required step arrives SKIPPED), `denial` (live authorization refusal), `optional_failure`, `optional_skip`; optionality is parametrized over **both** spellings (`required=False`, `optional=True`) because they are not interchangeable on this tree.
* **Probe-bug audit.** Every one of the 39 failures below was inspected individually before being published. Four probe bugs were found and fixed during this round and are disclosed in §6.4 rather than quietly dropped: a `_record(case=...)` keyword collision, a goal-status vocabulary error (`"achieved"` vs this tree's `"completed"`), a `mkdir(parents=...)` omission, and a wrong approval-attribution field name (`decided_by` vs the real `decision_actor`). Two of them had produced false failures in an intermediate run; the numbers in this report are from the final run (module md5 `5f1bd814dfed1d787b26e955da78a295`).

---

## 3. Results on `5c505a413de867d485a53ad8d66da5bd097cb9c2`

### 3.1 The full pinned suite is **not** deterministically green — one timing-dependent node fails intermittently

Three full-suite runs, each alone (no other pytest or heavy process running), same tree, same interpreter, same sandbox:

| Run | pytest configuration | Result | Exit | Wall |
|---|---|---|---|---|
| 1 | `-o addopts=''` (pin's `addopts` overridden) | **2794 passed, 3 skipped** | 0 | 242.61 s |
| 2 | shipped `addopts` = `-q --strict-markers --strict-config` | **1 failed, 2793 passed, 3 skipped** | **1** | 240.72 s |
| 3 | shipped `addopts` | **2794 passed, 3 skipped** | 0 | 241.55 s |

Run 2's single failure, verbatim:

```
FAILED tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate
>       assert task.lock_wait is not None and task.lock_wait["resource"] == "b.txt"
E       AssertionError: assert (None is not None)
E        +  where None = Task(id='task_17745dfbf5f6', ..., status=<TaskStatus.RUNNING: 'ru...
tests/test_concurrency_model.py:722: AssertionError
```

Isolation, all on the pin:

| Measurement | Result |
|---|---|
| that node alone, 10 separate processes | **10/10 passed**, exit 0 each |
| `tests/test_concurrency_model.py` alone | **17 passed in 4.24 s**, exit 0 |

The test uses a real clock (`time.sleep`), a `CrashSleeper` that raises on its *second* call, `max_concurrency=2` and lock-wait backoff of 0.01–0.02 s, on a **2-CPU** host under full-suite load. Verdict: **FLAKE, reproduced independently** — not a configuration-dependent failure (`-q`/`--strict-*` cannot affect it) and not a stable defect.

This is the concrete instance of the "one unexplained concurrency failure" issue #78 §2 attributes to Fresh-01 and classifies as an unresolved flake. Consequence for the release gate: **"the full suite passes" is not a reproducible property of this pin in a declared clean environment**, so a Phase-C PASS cannot rest on a single full-suite run. Minimum: N declared runs with the node-level result of every run recorded, plus a disposition for this node (quarantine with an owner, or a deterministic clock/lock-wait injection).

The three skips are identical in all three runs and are accounted for individually in §3.9:

```
tests/smoke/test_live_provider.py:265              ARION_LLM_BASE_URL / ARION_LLM_API_KEY not set  -> legitimate
tests/test_capabilities.py:53                      "symlinks not supported on this platform"       -> FALSE SKIP
tests/test_issue18_audit_regressions.py:87         empty parameter set                            -> harness artefact
```

(node ID of the third: `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]`. Round 4 cited this skip at line **74**; at the pin it is line **87** — the file changed between `0beec2e5` and `bba9a3b9`. Stale line numbers are exactly the false-green risk issue #78 §2 warns about.)

### 3.2 The pin's own gate family: 60 passed, 1 skipped, exit 0

```
env PYTHONPATH=/tmp/agent21-frozen pytest -vv -rxs -p no:cacheprovider \
    tests/test_issue18_audit_regressions.py \
    tests/test_f10_child_import_attestation.py \
    tests/test_f10_crash_recovery_verification.py
-> 60 passed, 1 skipped in 8.44s ; exit 0
```

* All twelve issue-18 findings run as **ordinary passing** gates, node IDs `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F01-deterministic-rename|F02-model-rename|F03-memory-skip|F04-http-500|F05-git-dotgit-symlink|F06-write-temp-symlink|F07-approval-payload|F08-redirect-boundary|F09-provider-read-bound|F10-crash-append|F11-declaration-taxonomy|F12-finite-observation]` — **12/12 PASS, 0 strict xfails**.
* `UNFIXED_GATES` is empty, so the strict-xfail gate is dormant and pytest reports one skip. My check `test_r5_issue18_gate_coverage_is_complete_when_the_strict_xfail_list_is_empty` (**PASS**) verifies the only property that makes an empty list legitimate: every finding F01–F12 is covered by an ordinary gate. Fresh-02's "empty `UNFIXED_GATES` makes strict-xfail coverage dormant" is therefore **REPRODUCED as a fact and NOT a coverage hole** at this pin — the dormancy is documented in-file (`tests/test_issue18_audit_regressions.py:67–77`) and all twelve findings remain gated.
* **F10 is fixed at the pin and now attested.** `tests/test_f10_child_import_attestation.py` exists (new at this pin, +167 lines) and all seven of its nodes PASS, including two wrong-tree sabotage controls: `test_f10_foreign_tree_child_fails_the_probe`, `test_f10_foreign_tree_child_fails_the_issue18_gate`. My round-4 "NOT RUN: F10 attestation" item is closed — see §3.9 for my independent sabotage control.
* No cross-tree gate **transplant** was performed this round. PR #30's head moved off its round-4 SHA (`97d94d2c` → `15a3dd0f2e`, whose `arion` subtree `90677684` is the canonical base's), so there is no longer gate text at a moving head to transplant onto the pin; measuring the pin's own gates directly is the stronger and only well-defined option.

### 3.3 Round-5 check module — 108 items: **39 failed, 68 passed, 1 skipped (INCONCLUSIVE)**, exit 1, 13.99 s

`tests/test_agent21_78_candidate_terminality_checks.py` (md5 `5f1bd814dfed1d787b26e955da78a295`), executed byte-identical from `/tmp/agent21-probe/r5-candidate-checks.py`. Every failure below is a contract violation measured on the pin; the full list of node IDs is in `r5checks-frozen-5c505a41-final.log` and per-node verdicts in `r5-candidate-checks-frozen-5c505a41-verbose.log`; the underlying observations (goal/task/step rows, blockers, event kinds, episode outcomes, per-invocation series) are in `r5-observations-frozen-5c505a41.json`.

**FAILURES (39), grouped by defect**

| # | Defect | Node IDs (module `r5-candidate-checks.py::`) |
|---|---|---|
| D1′ | No first-call terminality: invocation 1 leaves the goal `active`, zero blockers, task `failed`, `next_action replan` (or `skipped_work`) | `test_r5_required_unsuccess_is_terminal_on_the_first_call[failure\|denial\|unverifiable\|skip]` (4) |
| D1′ | Invocation 2 **changes** the durable decision or **adds a task row** | `test_r5_the_second_invocation_does_not_change_the_terminal_decision[failure\|skip\|denial\|unverifiable\|optional_failure\|optional_skip]` (6) |
| D1′ | Repeated calls mint one new failed task per call until the replan budget fires | `test_r5_repeated_run_goal_never_mints_a_new_task[failure\|denial\|unverifiable]` (3) |
| D2 | A step-correlated authorization denial never becomes a goal-level blocker | `test_r5_denial_blocks_the_goal_on_the_observing_call`, `test_r5_denial_blocker_eventually_appears_and_then_stays` (2) |
| D1′/N1 | Skipped required work is not blocked on the observing call (pre-planned entry path) | `test_r5_skip_blocks_the_goal_on_the_observing_call` (1) |
| **N1** | **The durable terminal state depends on the entry path** (pre-planned task vs plain `run_goal`) | `test_r5_the_durable_terminal_state_does_not_depend_on_the_entry_path[skip]` (1) |
| D8 | `active` + every task terminal + **zero** blockers (operator dead end) | `test_r5_an_active_goal_whose_tasks_are_all_terminal_carries_a_blocker[failure\|skip\|denial\|unverifiable\|optional_failure\|optional_skip]` (6) |
| **N4** | Persisted progress snapshot contradicts the durable rows it summarizes | `test_r5_the_persisted_progress_snapshot_describes_the_rows_it_summarizes[failure\|denial\|unverifiable\|skip]` (4) |
| D5 | A declared-optional step's outcome erases verified required success (`required=False` spelling only) | `test_r5_optional_unsuccess_never_erases_verified_required_success[required_false-optional_failure\|required_false-optional_skip]` (2) |
| D5 | Two production predicates disagree about which steps are required | `test_r5_required_predicates_agree_for_one_plan[required_false]` (1) |
| **N2** | The all-optional (P0) refusal **destroys the plan it refused** — task row carries 0 of 2 planned steps (`optional=True` spelling only) | `test_r5_all_optional_plan_preserves_its_planned_steps[optional_true]` (1) |
| D6 | A malformed `optional` declaration silently demotes required work | `test_r5_non_boolean_optionality_declaration_fails_closed[false\|no\|0\|1\|yes]` (5) |
| **N3** | Cancellation leaves a live PENDING approval; nothing settles it | `test_r5_cancelled_goal_leaves_no_live_pending_approval` (1) |
| **N3** | The production composition root cannot bound a pending approval's lifetime (no `approval_ttl_seconds`) | `test_r5_production_bootstrap_bounds_the_lifetime_of_a_pending_approval` (1) |
| D7 | The shared harness's symlink-containment **security** test can never execute | `test_r5_symlink_containment_test_is_reachable_in_the_pinned_harness` (1) |

**PASSES (68) — the properties that hold at the pin, including every positive control**

* `test_r5_tree_fingerprint_the_frozen_pin_was_really_imported` — the imported `arion/` is byte-identical to the pin (78 files, md5 `a5c8328f5b6b90ef678eb0b46266edb9`).
* **No false success anywhere**: `test_r5_no_success_signal_without_verified_required_work[failure|denial|unverifiable|skip]`, `test_r5_stores_agree_on_the_terminal_state[success|failure|skip|denial|optional_failure]` (task row ⇔ `task.completed` event ⇔ goal row), `test_r5_one_invocation_records_at_most_one_episode_per_task[×4]`, `test_r5_all_optional_plan_is_never_reported_completed[×2]`, and the negative control `test_r5_required_unverified_with_optional_success_still_fails[×2]` (an optional success cannot buy a completion).
* **Planned steps are preserved for all seven standard outcome classes**: `test_r5_task_row_preserves_every_planned_step[×7]` — so N2 is specific to the all-optional *refusal* path, not a general erasure.
* **Durable state is stable across restarts and readable twice**: `test_r5_terminal_state_is_stable_across_a_restart[×7]`.
* `test_r5_an_active_goal_always_carries_a_blocker_or_a_next_action[×7]` (the weak form of the operator-state requirement passes: a `next_action` is always present).
* **Skip does converge and then stays**: `test_r5_skip_converges_to_a_durable_blocker_and_stays` (blocker `work_skipped` from invocation 2, `task_count` stable at 1 over 3 invocations) — the positive control that keeps D1′/N1 honest.
* **Operator path is correct for skip**: `test_r5_plain_run_goal_records_the_blocker_on_the_first_call[failure|denial|unverifiable|skip]` (4/4 PASS) — with no pre-existing task row, invocation 1 already records `blocked ['work_skipped']`.
* Entry-path agreement holds for the three executed-failure classes: `test_r5_the_durable_terminal_state_does_not_depend_on_the_entry_path[failure|denial|unverifiable]`.
* Optionality: `test_r5_optional_unsuccess_never_erases_verified_required_success[optional_true-×2]`, `test_r5_required_predicates_agree_for_one_plan[optional_true]`, `test_r5_persisted_flags_match_the_declaration[×2]`, `test_r5_optionality_survives_a_persistence_round_trip[×2]`, `test_r5_legacy_step_without_optionality_flags_rehydrates_as_required`, and `test_r5_non_boolean_optionality_declaration_fails_closed[""]` (the one junk value that does **not** demote, because `bool("")` is False).
* Approval safety: `test_r5_pending_approval_never_executes_the_step` (3 bounded invocations: step not executed, task not completed, no new task rows), `test_r5_cancellation_is_terminal_and_stable_across_restarts`, `test_r5_approval_expiry_works_when_a_ttl_is_configured` (positive control: with `approval_ttl_seconds=0.0` and a future `now`, `expire_stale_approvals()` settles the row — so N3 is a **wiring** gap, not a broken mechanism), `test_r5_a_terminal_goal_closure_is_distinguishable_from_an_operator_denial` (approve-after-cancel is **refused** with `ApprovalError: approval … cannot revive a terminal goal`, no row stays pending, and the closure is attributed to `decision_actor='system:terminal_goal'`).
* Harness: `test_r5_symlink_containment_positive_control_with_a_fresh_target_name` (with a fresh target name the escaping symlink **is** refused and the in-sandbox read still works — the containment logic is sound, only the shipped test is unreachable), `test_r5_issue18_gate_coverage_is_complete_when_the_strict_xfail_list_is_empty`, `test_r5_child_import_attestation_is_wired_into_the_crash_probe`, `test_r5_agent21_probe_modules_are_inert_in_the_shared_suite`.

**SKIPPED (1) — declared INCONCLUSIVE, not a pass**

`test_r5_conflicting_optionality_record_is_inconclusive` → `pytest.skip("INCONCLUSIVE by ownership: …")`. A record with `required=True` **and** `optional=True` resolves to **OPTIONAL** (`outcomes.step_is_required` → `False`; `models.task_required_steps` → `[]`; `evaluate_completion.required` → `[]`). Issue #78 §2 (Fresh-04) defers that semantic ruling to **Agent 3**, so this lane records the observation (`r5-observations-frozen-5c505a41.json`, check `C8_conflicting_declaration`) and asserts no verdict.
Structural fact measured alongside it: at this pin `PlanStep.optional` defaults to **False** (`arion/state/models.py:247`) while `PlanStep.required` defaults to **True** (`:268`), so *every* step marked optional through the `optional` field alone is necessarily a conflicting record. The conflict is not an exotic input; it is what the second spelling produces, and `to_dict` (`:300–303`) round-trips it unchanged.

### 3.4 Round-2 and round-4 probes re-run byte-identical on the pin (determinism evidence)

| Module (md5) | Items | Result on `5c505a41` | Result on `e0905fdc` (round 4, published) |
|---|---|---|---|
| `terminal-state-probe-64.py` (`f1ee3371…`) | 64 | **9 failed, 55 passed**, exit 1, 9.17 s | 9 failed, 55 passed |
| `r4-candidate-checks-36.py` (`70971ec7…`) | 36 | **11 failed, 25 passed, 0 skipped**, exit 1, 5.18 s | 11 failed, 25 passed, 0 skipped |

Identical results are *expected* (the two SHAs share the byte-identical `arion` subtree `ad5e617d`) and are reported per SHA, never pooled. Their value here is as a determinism control: the same modules, the same interpreter version, a different sandbox instance and a different day produce the same verdicts — so the 39 failures in §3.3 are not sandbox noise.

The round-4 36-check module's 11 failures at the pin are the same node IDs as at `e0905fdc`: `test_r4_first_call_terminality_for_required_unsuccess[failure|denial|unverifiable]`, `test_r4_repeated_run_goal_never_mints_a_new_task[same]` ×3, `test_r4_step_correlated_denial_reaches_a_durable_authorization_blocker`, `test_r4_required_predicates_agree_for_one_plan[required_false]`, `test_r4_optional_unsuccess_never_erases_verified_required_success[…-required_false]` ×2, `test_r4_non_boolean_optionality_flag_fails_closed`. **One of those node IDs must no longer be read as evidence of first-call behaviour** — see §5.

### 3.5 Bounded repeated-call series with corrected invocation accounting

`scripts/agent21_r5_invocation_series.py` (new; the round-4 script is left byte-identical as published evidence). Durable state is snapshotted after **every** invocation and invocations are numbered from the **first** `run_goal`.

9 invocations, `series-frozen-5c505a41-9calls.json`:

| Outcome | goal status per invocation | task_count per invocation | blockers per invocation | next_action per invocation |
|---|---|---|---|---|
| `skip` | `active`, then `blocked` ×8 | 1,1,1,1,1,1,1,1,1 | `[]`, then `['work_skipped']` ×8 | `skipped_work`, then `resolve_blocker` ×8 |
| `failure` | `active` ×6, then `failed` ×3 | **1,2,3,4,5,6**,6,6,6 | `[]` throughout | `replan` ×6, then `none` ×3 |
| `denial` | `active` ×6, then `failed` ×3 | **1,2,3,4,5,6**,6,6,6 | `[]` throughout | `replan` ×6, then `none` ×3 |
| `unverifiable` | `active` ×6, then `failed` ×3 | **1,2,3,4,5,6**,6,6,6 | `[]` throughout | `replan` ×6, then `none` ×3 |

5 invocations, `series-frozen-5c505a41-optional.json` (both scenarios use the `required=False` spelling):

| Outcome | after invocation 1 | invocations 1→5 |
|---|---|---|
| `optional_failure` | task `failed` with steps `['succeeded','failed']`, goal `active`, blockers `[]` | goal `active` ×5, **task_count 1,2,3,4,5**, episodes 1,2,3,4,5 (one new episode per invocation — no duplicates within an invocation) |
| `optional_skip` | task `failed` with steps `['succeeded','skipped']`, goal `active`, blockers `[]` | goal `blocked ['work_skipped']` from invocation 2, task_count stable 1 |

Read together, these two rows are D5's operator-visible consequence: **the same declaration (`required=False`) produces two different wrong behaviours depending on how the optional step missed** — an optional *failure* erases the verified required success and then re-litigates it forever (a new failed task and a new episode per call, goal never terminal within the bound), while an optional *skip* blocks the goal as if the work had been required.

### 3.6 N1 — the durable terminal state depends on the entry path (`skip` only)

`entry-path-sensitivity-frozen-5c505a41.log`, `restart-sensitivity-frozen-5c505a41.json`, `scenario-variables-frozen-5c505a41.log`; checks `test_r5_the_durable_terminal_state_does_not_depend_the_entry_path[×4]` (1 FAIL / 3 PASS) and `test_r5_plain_run_goal_records_the_blocker_on_the_first_call[×4]` (4 PASS).

| Outcome | pre-planned task (`engine._plan_for_goal` then `run_goal`) — invocation 1 | plain `run_goal` (operator/CLI path) — invocation 1 |
|---|---|---|
| `skip` | returned `active`; durable goal `active`, blockers `[]`, task `failed` | returned `blocked`; durable goal **`blocked`**, blockers **`['work_skipped']`**, task `failed` |
| `failure` | `active`, `[]` | `active`, `[]` (identical) |
| `denial` | `active`, `[]` | `active`, `[]` (identical) |
| `unverifiable` | `active`, `[]` | `active`, `[]` (identical) |

Controls that **refuted** the competing explanations, so the entry path is the only variable left:

* restart sensitivity — same-engine vs restarted-engine invocation, 4 outcomes × 2 modes: **identical** in all 8 cells (`restart-sensitivity-frozen-5c505a41.json`);
* scenario variables — goal description (specific vs `MIXED_GOAL`) × sandbox contents (with/without the second payload) × step builder (probe vs hand-built): **16/16 combinations identical** (`scenario-variables-frozen-5c505a41.log`).

Mechanism (region cited, not a fix proposal — `arion/**` is Agent 6's): the goal loop's two `failed_only_by_skips(task)` → `continue` sites (`arion/orchestration/engine.py:2340–2344` and `:2389–2392`) only reach `_block_on_skipped_work` (`:2415–2438`, which calls `gm.set_blocked(...)` and emits `goal.work_skipped`) on a *subsequent* loop iteration. Whether that iteration happens inside the same invocation depends on which branch the loop took, and that depends on whether a task row already existed when `run_goal` was called (`:2356–2367`).

Why this matters beyond one scenario: **a resumed or restarted caller and a first-time caller leave different durable records for the same plan and the same outcome.** It also explains a discrepancy between two of my own published harnesses (§5).

### 3.7 Fresh-12 operator-state cross-check (independent, engine-level, on the pin)

Fresh-12 measures the **CLI surfaces**; I measured the same properties through the engine/goal-manager API on the same SHA. Their report is `docs/coordination/agent-reports/fresh-agent-12-operator-state-approval-lifecycle.md` (PR #67, head `6a82a29314`), §10.2 giving per-node results at the pin.

| Fresh-12 finding | My independent measurement at `5c505a41` | Verdict |
|---|---|---|
| **F12-01** (HIGH) a policy-denied goal is reported `active` with zero blockers | `test_r5_an_active_goal_whose_tasks_are_all_terminal_carries_a_blocker[denial]` FAIL: goal `active`, tasks `['failed']`, blockers `[]`, `next_action='replan'`, `reason='task_failed'`. Also holds for `failure`, `unverifiable`, `skip`, `optional_failure`, `optional_skip` (6 nodes) and persists for 3 invocations (`test_r5_denial_blocker_eventually_appears_and_then_stays` FAIL) | **REPRODUCED** (engine level; I make no CLI claim) |
| **F12-02** (HIGH) `goals show` renders a stale evaluation contradicting `goals progress` | `test_r5_the_persisted_progress_snapshot_describes_the_rows_it_summarizes[×4]` FAIL. For `skip`: persisted snapshot `status='active'`, `next_action='continue'`, `evidence.failed=0`, `evidence.pending=1`, while the store holds **1 task, terminally `failed`** and the live evaluation says `status='blocked'` with a `work_skipped` blocker. `GoalManager.summarize()` returns `goal.progress_metadata` (`arion/cognition/goals.py:916–938`); `evaluate()` persists fresh metadata (`:829–854`) | **REPRODUCED at data level** — the persisted snapshot contradicts the rows it summarizes, before any rendering |
| **F12-03** (HIGH) cancelling a goal leaves an actionable-looking approval | `test_r5_cancelled_goal_leaves_no_live_pending_approval` FAIL: goal `cancelled`, **1 request still PENDING**, `expire_stale_approvals()` returned `[]`, task still `awaiting_approval` with step `pending` | **REPRODUCED** |
| **F12-04** (MEDIUM) a rejected approval command still mutates the row, shown as a plain `denied` | `test_r5_a_terminal_goal_closure_is_distinguishable_from_an_operator_denial` **PASS**: `resolve_approval_request(..., APPROVED)` raises `ApprovalError: approval … cannot revive a terminal goal`, no row stays pending, and the persisted row is `status='denied'`, `decision_actor='system:terminal_goal'` (`arion/state/approvals.py:59` — the field is `decision_actor`; there is no `decided_by`) | **PARTIALLY CONTRADICTED**: the *data* **is** distinguishable from a human denial. Only the rendering is not, and rendering is Fresh-12/Agent 16's lane — **NOT RUN** here |
| **F12-05** (HIGH) the shipped CLI can never expire an approval | `test_r5_production_bootstrap_bounds_the_lifetime_of_a_pending_approval` FAIL: `arion.bootstrap.build_engine` produced `approval_ttl_seconds=None` and **does not accept that parameter at all** (`arion/bootstrap.py:55–68`), although `ArionEngine.__init__` does (`arion/orchestration/engine.py:199`) and constructs `ArionEngine` without it (`:213–230`). With `None`, `expire_stale_approvals()` returns `[]` unconditionally (`:2079`) and `_approval_request_is_expired()` is always `False` (`:2569–2572`). Positive control `test_r5_approval_expiry_works_when_a_ttl_is_configured` PASS | **REPRODUCED, and sharpened**: it is not only the CLI — *no* engine built by the production composition root can expire an approval |
| F12-06 / F12-07 (vocabulary, `tasks` collapsing failure modes) | display/vocabulary lane | **NOT RUN** (no CLI, no rendering measured) |

Fresh-12's §10.1 lineage caution is **confirmed** by my own measurement: 61 / 38 / 159 are all reproducible for this pin depending on the counting method, `behind_by = 0`, merge-base `77dad38e`.

### 3.8 Fresh-04 task/goal/episode cross-check (on the pin)

Fresh-04's report is `docs/coordination/agent-reports/fresh-agent-04-candidate-validation-5c505a4.md` (PR #70, head `62bcd2eee3`), 32-node matrix, run 2 = 25 passed / 7 failed.

| Fresh-04 finding | My independent measurement at `5c505a41` | Verdict |
|---|---|---|
| **F04-C1** non-boolean declarations silently coerced (`optional="false"` → optional; `required="true"`/`1` → required) | `test_r5_non_boolean_optionality_declaration_fails_closed[false\|no\|0\|1\|yes]` FAIL (5), `[""]` PASS. `PlanStep.from_dict(optional='false')` → `optional=True, required=True`. Cause: `arion/state/models.py:333` `optional=bool(d.get("optional", False))` against `:336` where `required` **is** type-checked. Asymmetric, so it is not a missing feature but an inconsistent one | **REPRODUCED** (= my round-4 D6) |
| **F04-C2** `required=False` honoured by `step_is_required` but not by engine completion | `test_r5_optional_unsuccess_never_erases_verified_required_success[required_false-×2]` FAIL, `[optional_true-×2]` PASS; `test_r5_required_predicates_agree_for_one_plan[required_false]` FAIL (`models.task_required_steps` → `[0,1]` vs `outcomes.step_is_required` → `[0]` for the same persisted task) | **REPRODUCED** (= my round-4 D5) |
| **F04-C3** all-optional plan → task row carries **0 of 2** planned steps, status failed | `test_r5_all_optional_plan_preserves_its_planned_steps[optional_true]` FAIL: 2 planned, **0 persisted**, task `failed`. **New precision:** `[required_false]` **PASSES** (2 of 2 preserved), and `test_r5_task_row_preserves_every_planned_step[×7]` PASSES for all standard outcomes — so the erasure is specific to the P0 refusal path in `engine._task_completion` (`arion/orchestration/engine.py:3566–3583`, `if not required: return False, "no_required_work", []`), which fires for one spelling only because the two predicates disagree | **REPRODUCED, and narrowed** (this is N2) |
| **F04-C4** 3× `run_goal` after required failure → failed tasks `[1,2,3]`, goal `active`, no blocker | `series-frozen-5c505a41-9calls.json`: task_count `1,2,3,4,5,6,6,6,6`, goal `active` ×6 then `failed` ×3, blockers `[]` throughout; `test_r5_repeated_run_goal_never_mints_a_new_task[×3]` FAIL | **REPRODUCED** (= my D1, now with corrected accounting: their "3 calls" and my invocations 1–3 agree exactly) |
| D5-conflict case (`required=True, optional=True`) → silently optional, deferred to Agent 3 | `test_r5_conflicting_optionality_record_is_inconclusive` → documented **skip**, observation recorded | **INCONCLUSIVE** (agreed; ownership respected) |
| Fresh-04's lineage-count discrepancy for Agent 1 (159 / 38 / 11 vs "61 ahead") | all three numbers reproduced (§ header table); `--ancestry-path` not re-measured | **REPRODUCED as a counting-method artefact**, not a lineage defect |

### 3.9 Harness false-green items (report-only; Agent 29 owns the fixes)

**D7 — the symlink-containment security test can never execute. REPRODUCED at the pin, with a positive control.**

* `tests/conftest.py:56–70` (`sandbox` fixture) pre-creates `(root / "escape.txt").symlink_to(outside)` at **line 68**, swallowing `OSError`.
* `tests/test_capabilities.py:46–56` (`test_escape_via_symlink_blocked`) creates the **same** name `sandbox / "escape.txt"` (line 49) and calls `symlink_to` (line 51). That raises `FileExistsError`, which **is** an `OSError` subclass, so the handler at **line 53** reports `pytest.skip("symlinks not supported on this platform")`.
* Independent reproduction (`symlink-false-skip-repro-frozen-5c505a41.json`): the platform **does** support symlinks (`supported: true`, `islink: true`, `readlink` resolved); the mechanism reproduces the exact `FileExistsError: [Errno 17] File exists: … -> …/repo/escape.txt`; verdict string `FALSE-SKIP`.
* Suite-level confirmation: all three full-suite runs report `SKIPPED [1] tests/test_capabilities.py:53: symlinks not supported on this platform`.
* **Positive control with a fresh target name** (`test_r5_symlink_containment_positive_control_with_a_fresh_target_name`, PASS): with `agent21-escape-<uuid8>.txt` the symlink is created, `FilesystemReadCapability.execute("read", …)` raises `CapabilityError`, and an in-sandbox read still succeeds. So the containment logic is sound and the *only* defect is that the shipped test never runs.
* Minimal fix (issue #78 §2 asks for exactly this): a fresh target name in the test **plus** a positive control asserting the link was really created (`assert link.is_symlink()`) before asserting the refusal, so a future collision fails instead of skipping. Static gate: `test_r5_symlink_containment_test_is_reachable_in_the_pinned_harness` (FAIL now, passes once the two names stop colliding).
* The third skip (`test_issue18_desired_invariant[NOTSET]`, line 87) is a **harness artefact**, documented in-file, with complete F01–F12 coverage by ordinary gates (§3.2). The `tests/smoke/test_live_provider.py:265` skip is **legitimate** (no live provider configured).

**F10 child-import attestation — landed at the pin, and it bites. Independent negative control.**

`scripts/agent21_child_import_sabotage_control.py` → `child-import-sabotage-control.json`, exit 0:

| Control | parent imports | harness `_REPO` | child attested | Result |
|---|---|---|---|---|
| positive | `/tmp/agent21-frozen` | `/tmp/agent21-frozen` | `/tmp/agent21-frozen/arion/__init__.py` | probe ran to completion: `child_returncode == 86` (intended crash point), `reproduced: False`, `after_crash == after_restart == "BASEA"`, `append_attempts_total == 1`, `recovery_records == 1` → **F10 is fixed at the pin** |
| sabotage | `/tmp/agent21-foreign` (main `77dad38e`) | `/tmp/agent21-frozen` | `/tmp/agent21-frozen/arion/__init__.py` | **`RuntimeError: crash child imported another tree`** — the gate fails loudly instead of reporting `reproduced: false` (the child's own returncode was 1, so two independent fences fire: `_attest_child_tree` at `scripts/audit_issue18_repro.py:70–101`, which compares the child's marker against **both** the parent's `arion.__file__` and `_REPO`, and `_require_intended_crash` at `:103–115`) |

Fresh-06's broader claim (86 child-spawning tests, only 10 attesting, 76 green under wrong-tree sabotage) is **NOT RUN** in my lane: I verified the F10/issue-18 gate family (61 nodes) and its attestation, not the other child-spawning tests. That inventory belongs to Fresh-06/Agent 29.

---

## 4. Defect register at the frozen pin

Severity is about **truthfulness of persisted terminal state**, which is this lane's contract. `FIX` ownership is Agent 6 for `arion/**` and Agent 29 for the shared harness; I propose no patch.

### D1′ (RELEASE-BLOCKING) — no first-call terminality, and invocation 2 un-terminates or duplicates
Invocation 1 over required work that can never succeed leaves the goal **`active` with zero blockers** (task `failed`, `next_action='replan'`, or `'skipped_work'` for the skip class). Invocation 2 then either (a) mints a **new failed task row** and repeats until the `max_replans` budget is exhausted at invocation 7 (`failure`/`denial`/`unverifiable`: task_count `1,2,3,4,5,6,6,6,6`), or (b) for `skip`, finally records `blocked ['work_skipped']`. Terminality is therefore produced by a **budget backstop**, not by the terminal decision, and every caller in between re-litigates finished work.
Evidence: `test_r5_required_unsuccess_is_terminal_on_the_first_call[×4]`, `test_r5_the_second_invocation_does_not_change_the_terminal_decision[×6]`, `test_r5_repeated_run_goal_never_mints_a_new_task[×3]`, `series-frozen-5c505a41-9calls.json`.
Supersedes round-4 D1's presentation (see §5).

### D2 (RELEASE-BLOCKING) — a denial is durable only in episode provenance
No goal-level blocker naming the authorization refusal appears in 3 bounded invocations, so the goal row cannot tell an operator *why* work stopped. (`blocked ['authorization_denied']` was measured on PR #31's round-2 tree only.)
Evidence: `test_r5_denial_blocks_the_goal_on_the_observing_call`, `test_r5_denial_blocker_eventually_appears_and_then_stays`.

### D5 (RELEASE-BLOCKING) — two disagreeing required-set predicates
`arion/state/models.py:173–175 task_required_steps` filters **only** `optional`; `arion/state/outcomes.py:82–93 step_is_required` honours `required` too. For one persisted task with a `required=False` step they return `[0,1]` and `[0]`. The engine completes tasks with the first (`arion/orchestration/engine.py:3566–3583 _task_completion`, also `:3595`, `:3823`, `:4492`; mirrored in `arion/memory/lifecycle.py:189–190`), so a declared-optional step's failure **erases a verified required success** (task `failed`, goal `active`, then a new task and a new episode per call), while a declared-optional **skip** blocks the goal as if it were required. `outcomes.evaluate_completion` still has no production caller.
Evidence: `test_r5_optional_unsuccess_never_erases_verified_required_success[required_false-×2]`, `test_r5_required_predicates_agree_for_one_plan[required_false]`, `series-frozen-5c505a41-optional.json`, `optional-dump-frozen-5c505a41.json` (the persisted episode's verification record also lists `required: [0,1]`, `optional: []` for that plan).

### D6 (HIGH) — malformed optionality declarations demote required work
`arion/state/models.py:333` coerces with `bool(...)`, while `:336` type-checks `required`. `optional="false"|"no"|"0"|"1"|"yes"` all yield `optional=True`; only `""` fails closed. Combined with D5's defaults (`:247` `optional=False`, `:268` `required=True`) a data-driven inversion of the completion contract is reachable from any planner or stored plan.
Evidence: `test_r5_non_boolean_optionality_declaration_fails_closed[×6]`, `test_r5_legacy_step_without_optionality_flags_rehydrates_as_required` (PASS control).

### N1 (HIGH, new) — the durable terminal state depends on the entry path
For the `skip` class, a pre-existing task row and a plain `run_goal` produce **different** durable goal states after invocation 1 (`active`/`[]` vs `blocked`/`['work_skipped']`). A resumed/restarted caller and a first-time caller must not leave different records for the same plan and outcome. §3.6 lists the controls that refuted restart sensitivity and scenario variables.

### N2 (HIGH, new) — the all-optional refusal destroys the plan it refused
When `_task_completion` takes the P0 branch (`engine.py:3578–3580`, `return False, "no_required_work", []`), the persisted task row carries **0 of 2** planned steps — but only for the `optional=True` spelling; with `required=False` the same plan keeps 2 of 2 (because D5 makes the two predicates disagree about whether the plan is all-optional). The record cannot show what was declined. Refusing is correct (P0 holds: `test_r5_all_optional_plan_is_never_reported_completed[×2]` PASS); erasing is not.

### N3 (HIGH, new) — a pending approval has no bounded lifetime, and cancellation does not settle it
`arion/bootstrap.py:55–68` has no `approval_ttl_seconds` parameter and `:213–230` does not pass one, so every engine from the production composition root runs with `None` → `expire_stale_approvals()` returns `[]` (`engine.py:2079`) and `_approval_request_is_expired()` is always `False` (`:2569–2572`). Cancelling the goal leaves the request PENDING (`test_r5_cancelled_goal_leaves_no_live_pending_approval` FAIL). The mechanism itself works when configured (positive control PASS), and the *safety* property holds: approve-after-cancel is refused and attributed to `system:terminal_goal` (E6 PASS). So this is a wiring/lifetime defect, not an authority defect — the operator-facing consequence is Fresh-12's F12-03 dead end.

### N4 (MEDIUM, new) — the persisted progress snapshot contradicts the rows it summarizes
`GoalManager.summarize()` returns creation-time `progress_metadata` (`arion/cognition/goals.py:916–938`) that still says `status='active'`, `next_action='continue'`, `failed=0`, `pending=1` after the only task terminally failed, while `evaluate()` (`:829–854`) says `blocked`. Any surface or caller reading the persisted snapshot reports progress that the durable rows refute. Data-level counterpart of Fresh-12 F12-02.

### D7 (MEDIUM, harness — Agent 29) — a path-containment security test that can never run
§3.9. Two of the pin's three suite skips are accounted for as FALSE SKIP (`tests/test_capabilities.py:53`) and harness artefact (`tests/test_issue18_audit_regressions.py:87`); the third is legitimate.

### N5 (MEDIUM, new) — the full suite is not reproducibly green at the pin
§3.1: 1 of 3 full-suite runs failed on `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`, which passes 10/10 in isolation and 17/17 as a file. A load-dependent flake on a 2-CPU host. Until it is dispositioned, a single green full-suite run is not evidence.

### Not reproduced / not confirmed at the pin
* **No false success**: no `task.completed` event, completed task row, achieved goal, or positive episode promotion for any unsuccess class (B4 ×4, D1 ×5, D2 ×4 all PASS).
* **No duplicate episodes** within one invocation (D2 ×4 PASS).
* **No cross-store disagreement** between task row, event log and goal row (D1 ×5 PASS).
* **No silently executed skipped/awaiting-approval step** (E1 PASS).
* **Cancellation is terminal and stable** across restarts and further invocations (E2 PASS).
* PR #54's round-2 concurrency failure: **NOT RE-TESTED** — PR #54's head moved (`95bc87f5` → `3f4c711377`, `arion` `b1569cc4`), and issue #78 §4 forbids candidate-specific reruns against moving branches in Phase A. N5 above is a *different*, reproducible-at-the-pin node.

---

## 5. Self-corrections to my published round-4 claims

Issue #78 §5 requires exactness; these are my errors, found by re-measuring with correct accounting. The round-4 report and evidence are **not** edited (published history); this section is the correction of record.

1. **Off-by-one invocation labelling (affects round-4 report §3 and its series evidence).** `scripts/agent21_terminal_state_series.py` performs one `run_goal` via `probe._drive(...)` and then numbers its own series from `call: 1`. Everything round 4 published as "call N" was true invocation **N+1**. Corrected sequence at the pin (9 invocations): `active` ×6 then `failed` ×3 with task_count `1,2,3,4,5,6,6,6,6` — round 4's `active`×5/`failed`×4 and `2,3,4,5,6,6,6,6,6` were invocations 2–10 (that harness drove once *and* ran 9 series calls).
2. **The `after_drive` key was mislabelled.** In that script the `after_drive` snapshot is built *after* the series loop, so it holds the state after `calls` invocations, not after the drive. Round 4's "required skipped work correct and durable (`blocked ['work_skipped']` on call 1)" therefore described a later invocation. **Corrected claim:** with a pre-planned task, invocation 1 leaves the goal `active` with zero blockers; the `work_skipped` blocker appears at invocation 2 (`test_r5_skip_blocks_the_goal_on_the_observing_call` FAIL, `test_r5_skip_converges_to_a_durable_blocker_and_stays` PASS). With the plain operator path, invocation 1 *does* block correctly (`test_r5_plain_run_goal_records_the_blocker_on_the_first_call[skip]` PASS) — the difference is N1.
3. **One round-4 node ID must no longer be cited as first-call evidence.** `tests/test_agent21_61_candidate_terminality_checks.py::test_r4_first_call_terminality_for_required_unsuccess[skip]` PASSED at `e0905fdc` and PASSES again at the pin, but `_series(root, outcome, 1)` asserts on `series[0]`, i.e. invocation **2**. The three sibling nodes (`[failure]`, `[denial]`, `[unverifiable]`) fail at both invocations 1 and 2, so their FAILs are unaffected. Round-5 checks B1/B6a/B6b/B7/B10/B11 replace this node with correctly accounted ones; the round-4 module is left byte-identical so its published counts remain reproducible.
4. **Withdrawn earlier (round 4, still withdrawn):** the "303 committed `.pyc` files" claim was wrong (`gh api …/git/trees/<sha>?recursive=1` → 0). Repository hygiene at the pin was re-verified by subtree hash and by the pristine-vs-used `diff -rq` (§2 of the manifest), not by inspecting a post-run working directory.

---

## 6. Minimal acceptance criteria (Phase A deliverable)

Each criterion is mechanically checkable at a designated SHA by re-running the named node ID from `tests/test_agent21_78_candidate_terminality_checks.py` (plus the two byte-identical earlier modules). They are *minimal*: they state what must become true, not how.

| AC | Criterion | Node ID(s) that decide it |
|---|---|---|
| **AC-1** | For every required-unsuccess class (`failure`, `denial`, `unverifiable`, `skip`), **invocation 1** leaves a durable non-success goal state (`blocked`/`failed`/`cancelled`) with a non-empty blocker set, and `next_action != 'replan'` | `test_r5_required_unsuccess_is_terminal_on_the_first_call[×4]` |
| **AC-2** | Invocation 2 changes nothing: same task status, same step statuses, same goal status, same blockers, and `task_count` stays 1 | `test_r5_the_second_invocation_does_not_change_the_terminal_decision[×7]` |
| **AC-3** | Over 5 further restart-separated invocations no new task row appears and no state drifts | `test_r5_repeated_run_goal_never_mints_a_new_task[×4]` |
| **AC-4** | An authorization denial produces a durable goal-level blocker naming the refusal, on the observing invocation, and it never disappears | `test_r5_denial_blocks_the_goal_on_the_observing_call`, `…_eventually_appears_and_then_stays` |
| **AC-5** | The durable terminal state is **entry-path independent**: pre-planned task and plain `run_goal` agree for all four classes | `test_r5_the_durable_terminal_state_does_not_depend_on_the_entry_path[×4]`, `test_r5_plain_run_goal_records_the_blocker_on_the_first_call[×4]` |
| **AC-6** | A goal that is `active` while every task is terminal carries at least one blocker | `test_r5_an_active_goal_whose_tasks_are_all_terminal_carries_a_blocker[×7]` |
| **AC-7** | The persisted progress snapshot agrees with the durable rows (task count and no `next_action='continue'` when every task is terminal) | `test_r5_the_persisted_progress_snapshot_describes_the_rows_it_summarizes[×4]` |
| **AC-8** | One canonical required-set predicate: `models.task_required_steps` and `outcomes.step_is_required` return the same index set for **both** spellings, and a declared-optional step's failure or skip neither fails the task nor blocks the goal | `test_r5_required_predicates_agree_for_one_plan[×2]`, `test_r5_optional_unsuccess_never_erases_verified_required_success[×4]` |
| **AC-9** | Required work stays required: an unverified required step fails the task even when an optional step succeeded (negative control — must not be broken by the AC-8 fix) | `test_r5_required_unverified_with_optional_success_still_fails[×2]`, `test_r5_all_optional_plan_is_never_reported_completed[×2]` |
| **AC-10** | Every planned step survives in the persisted task row with a status, for all seven outcome classes **and** for the refused all-optional plan under both spellings | `test_r5_task_row_preserves_every_planned_step[×7]`, `test_r5_all_optional_plan_preserves_its_planned_steps[×2]` |
| **AC-11** | Malformed optionality declarations fail closed (refuse or resolve to required) for every non-boolean value; legacy records stay required; declarations survive a round trip | `test_r5_non_boolean_optionality_declaration_fails_closed[×6]`, `test_r5_legacy_step_without_optionality_flags_rehydrates_as_required`, `test_r5_optionality_survives_a_persistence_round_trip[×2]`, `test_r5_persisted_flags_match_the_declaration[×2]` |
| **AC-12** | A pending approval has a bounded lifetime on any engine built by the production composition root, and cancelling a goal settles its pending approvals | `test_r5_production_bootstrap_bounds_the_lifetime_of_a_pending_approval`, `test_r5_cancelled_goal_leaves_no_live_pending_approval`, with `test_r5_approval_expiry_works_when_a_ttl_is_configured` and `test_r5_a_terminal_goal_closure_is_distinguishable_from_an_operator_denial` staying green |
| **AC-13** | No false success and no store disagreement (already true — must not regress) | `test_r5_no_success_signal_without_verified_required_work[×4]`, `test_r5_stores_agree_on_the_terminal_state[×5]`, `test_r5_one_invocation_records_at_most_one_episode_per_task[×4]`, `test_r5_terminal_state_is_stable_across_a_restart[×7]` |
| **AC-14** (Agent 29) | The symlink-containment test executes: fresh target name + `assert link.is_symlink()` positive control; the shared suite then reports **2** skips, not 3, and the containment refusal is asserted | `test_r5_symlink_containment_test_is_reachable_in_the_pinned_harness`, `test_r5_symlink_containment_positive_control_with_a_fresh_target_name` |
| **AC-15** (Agent 29 / Agent 1) | The full suite is reproducibly green: the concurrency flake is dispositioned (deterministic clock/lock injection or an owned quarantine), and a Phase-C claim cites N runs with per-node results | §3.1 measurements, `flake-repeat-concurrency-node.log` |
| **AC-16** (Agent 1 / Agent 27) | A designated immutable SHA with a **real** Actions run. At the frozen pin `check_runs = 0`, status `pending`, 0 workflows, 0 runs, so issue-61 exit criteria 1, 6 and 7 remain unmet | `pin-verification.txt` |

### 6.4 Probe defects found and fixed in my own harness this round (disclosed, not hidden)
1. `_record(case=…)` collided with a parametrized field named `case` → 4 false failures in an intermediate run. Fixed by renaming the hook's first parameter to `check_id`.
2. Goal-status vocabulary: asserted `"achieved"` where this tree persists `"completed"` → would have produced 3 false failures. Fixed.
3. `sandbox.mkdir(exist_ok=True)` without `parents=True` → `FileNotFoundError` in the two-root B10 check (4 false failures). Fixed.
4. Approval attribution read `row.decided_by`, which does not exist; the real field is `decision_actor` (`arion/state/approvals.py:59`) → 1 false failure. Fixed, and both names are now recorded in the evidence dump.
An intermediate run of the module reported 37 and then 38 failures; the published figure (**39 failed, 68 passed, 1 skipped**) is from the final module md5 `5f1bd814dfed1d787b26e955da78a295`, and the intermediate logs were overwritten deliberately — the manifest records that the final quiet run and the verbose run agree.

---

## 7. NOT RUN / NOT VERIFIED (explicit)

* **No CI, anywhere.** 0 workflows, 0 runs, 0 check runs on the pin. Nothing here is a CI result, and no local pass is presented as one.
* **CLI and rendering surfaces** (`arion goals|tasks|status|approvals|recovery`, `arion/interfaces/cli.py`, the approval API): not exercised. Fresh-12/Agent 16's lane; my cross-checks are engine-level only.
* **Fresh-06's full child-spawning inventory** (86 tests / 10 attesting / 76 green under sabotage): I verified only the F10/issue-18 family (61 nodes) and its attestation bite.
* **Real multi-process races**, `run_goals` busy-spin (round-1 ES-13), model-backed planning (no provider configured), plans longer than 2 steps, and the six semantic-conflict paths (Fresh-10's lane).
* **Other agents' moving PR heads.** PR #30 `15a3dd0f2e` (`arion 90677684`), PR #31 `55c9f768af` (`arion 94be44c9`), PR #54 `3f4c711377` (`arion b1569cc4`), PR #63 `15a3dd0f2e`, PR #73 `421da8e1a9`, PR #72 `7f5e4e888e` — heads and subtree hashes recorded, `check_runs = 0` on each, **not measured** (issue #78 §4: no candidate-specific reruns against moving branches in Phase A). My round-2/round-4 results for their earlier SHAs remain valid for those exact SHAs.
* **Agent 3's ruling** on `required=True` + `optional=True` (recorded INCONCLUSIVE), **Agent 28's** PASS/CONDITIONAL/REJECT, **Agent 27's** Actions verification.

---

## 8. Reproduce

```bash
# 0. environment
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'      # CPython 3.11.2, pytest 9.2.0
git fetch origin candidate/reliability-2026-12-05 && git rev-parse FETCH_HEAD
#   -> 5c505a413de867d485a53ad8d66da5bd097cb9c2
mkdir -p /tmp/agent21-frozen && curl -sSL \
  https://codeload.github.com/yashmitvats1-hash/Arion/tar.gz/5c505a413de867d485a53ad8d66da5bd097cb9c2 \
  | tar -xz -C /tmp/agent21-frozen --strip-components=1

# 1. probes (run from a directory with no conftest.py - see §2)
mkdir -p /tmp/agent21-probe && cp \
  tests/test_agent21_30_terminal_state_proposal.py /tmp/agent21-probe/terminal-state-probe-64.py && \
cp tests/test_agent21_61_candidate_terminality_checks.py /tmp/agent21-probe/r4-candidate-checks-36.py && \
cp tests/test_agent21_78_candidate_terminality_checks.py /tmp/agent21-probe/r5-candidate-checks.py
cd /tmp/agent21-probe
env PYTHONPATH=/tmp/agent21-frozen \
    AGENT21_EXPECT_ARION=/tmp/agent21-frozen/arion/ \
    AGENT21_PIN_TREE=/tmp/agent21-frozen \
    AGENT21_PROBE=/tmp/agent21-probe/terminal-state-probe-64.py \
    AGENT21_R4=/tmp/agent21-probe/r4-candidate-checks-36.py \
    AGENT21_REPO_TESTS=/home/user/Arion/tests \
    AGENT21_R5_DUMP=r5-observations.json \
  /home/user/Arion/.venv/bin/python -m pytest -o addopts='' -q -ra -p no:cacheprovider \
    r5-candidate-checks.py          # -> 39 failed, 68 passed, 1 skipped ; exit 1
#   repeat with terminal-state-probe-64.py  -> 9 failed, 55 passed
#   repeat with r4-candidate-checks-36.py   -> 11 failed, 25 passed

# 2. suite, gates, series, controls  (cwd /tmp/agent21-frozen for the first three)
cd /tmp/agent21-frozen
env PYTHONPATH=/tmp/agent21-frozen /home/user/Arion/.venv/bin/python -m pytest -rxs -p no:cacheprovider
env PYTHONPATH=/tmp/agent21-frozen /home/user/Arion/.venv/bin/python -m pytest -vv -rxs -p no:cacheprovider \
  tests/test_issue18_audit_regressions.py tests/test_f10_child_import_attestation.py \
  tests/test_f10_crash_recovery_verification.py                     # -> 60 passed, 1 skipped
cd /home/user/Arion
env AGENT21_PROBE=/tmp/agent21-probe/terminal-state-probe-64.py .venv/bin/python \
  scripts/agent21_r5_invocation_series.py /tmp/agent21-frozen 9
env AGENT21_PROBE=/tmp/agent21-probe/terminal-state-probe-64.py .venv/bin/python \
  scripts/agent21_r5_invocation_series.py /tmp/agent21-frozen 5 optional_failure,optional_skip
.venv/bin/python scripts/agent21_symlink_false_skip_repro.py /tmp/agent21-frozen
.venv/bin/python scripts/agent21_child_import_sabotage_control.py /tmp/agent21-frozen /tmp/agent21-foreign
.venv/bin/python scripts/agent21_default_flow_detail.py /tmp/agent21-frozen
.venv/bin/python scripts/agent21_optional_outcome_dump.py /tmp/agent21-frozen
.venv/bin/python scripts/agent21_required_skip_repeat.py --pin /tmp/agent21-frozen --calls 6
```

---

## 9. Evidence index — `docs/coordination/agent-evidence/agent-21/round5-2026-12-06/`

| File | What it is |
|---|---|
| `command-manifest.txt` | every command, cwd, exit code, output file, environment declaration |
| `pin-verification.txt` | ref/head from two endpoints, ancestry, subtree hashes, `arion/` delta vs `e0905fdc`, CI truth |
| `suite-frozen-5c505a41-run1-addopts-overridden.log` | 2794 passed, 3 skipped, exit 0, 242.61 s |
| `suite-frozen-5c505a41-run2-shipped-config.log` | **1 failed**, 2793 passed, 3 skipped, exit 1 — the flake, with its traceback |
| `suite-frozen-5c505a41-run3-shipped-config.log` | 2794 passed, 3 skipped, exit 0, 241.55 s |
| `flake-repeat-concurrency-node.log` | that node alone, 10 processes, 10/10 passed |
| `concurrency-file-alone-frozen-5c505a41.log` | `tests/test_concurrency_model.py` alone: 17 passed in 4.24 s |
| `gates-frozen-5c505a41.log`, `gate-node-ids-frozen-5c505a41.log` | pinned gate family: 60 passed, 1 skipped, with all 61 node IDs and verdicts |
| `r5-candidate-checks-108.py` | byte-identical copy of the round-5 module (md5 `5f1bd814dfed1d787b26e955da78a295`) |
| `r5checks-frozen-5c505a41-final.log` | round-5 module: 39 failed, 68 passed, 1 skipped, exit 1, full failure list + assertion text |
| `r5-candidate-checks-frozen-5c505a41-verbose.log` | same run with per-node PASSED/FAILED/SKIPPED verdicts |
| `r5-observations-frozen-5c505a41.json` | 108 observations: goal/task/step rows, blockers, event kinds, episodes, per-invocation series, snapshot vs live evaluation, approval rows |
| `terminal-state-probe-64-frozen-5c505a41{,-verbose}.log` | round-2 module re-run: 9 failed, 55 passed |
| `r4-candidate-checks-36-frozen-5c505a41{,-verbose}.log` | round-4 module re-run: 11 failed, 25 passed |
| `series-frozen-5c505a41-9calls.json` | corrected-accounting series, 9 invocations × 4 outcomes |
| `series-frozen-5c505a41-optional.json` | corrected-accounting series, 5 invocations × 2 optional outcomes |
| `entry-path-sensitivity-frozen-5c505a41.log`, `agent21_diag_entry_path.py` | N1: pre-planned vs plain `run_goal`, 4 outcomes |
| `restart-sensitivity-frozen-5c505a41.json`, `agent21_diag_restart_sensitivity.py` | control: same-engine vs restarted engine, 8 cells identical |
| `scenario-variables-frozen-5c505a41.log`, `agent21_diag_scenario_variables.py` | control: description × sandbox contents × step builder, 16 cells identical |
| `symlink-false-skip-repro-frozen-5c505a41.json` | D7 mechanism + platform capability, verdict FALSE-SKIP |
| `child-import-sabotage-control.json` | F10 positive control (F10 fixed) + wrong-tree sabotage refused |
| `default-flow-frozen-5c505a41.json`, `optional-dump-frozen-5c505a41.json`, `repeat-frozen-5c505a41.json` | default-planner flow, optionality/predicate dump, bounded required-skip repetition |

---

## 10. Compliance

| Rule (issue #78 §3/§5) | Status |
|---|---|
| No edits under `arion/**` by me | `git diff --stat 77dad38e..HEAD -- arion/` is **empty** on my branch; re-verified before committing this round |
| No shared-gate / shared-fixture edits (Agent 29 owns the harness false-green audit) | none: D7 and the flake are **report-only**, with the fix expressed as AC-14/AC-15 for their owners |
| No edits to `docs/agent_reports/**` or other agents' namespaces | none; my files are under `docs/coordination/agent-{reports,evidence}/agent-21/`, `tests/test_agent21_78_*`, `scripts/agent21_*` |
| No merging / transplanting other agents' PRs; no force-push; no ref movement; frozen SHA never moved | none. The frozen ref was only fetched and read |
| Stay on the pinned branch `arena/b8381118-arion` | yes. **Protocol deviation disclosed:** this session cannot create, rename or switch branches, so I cannot open a *new* branch per round; PR #44 from this branch is my publication channel and its base is `coordination/30-agent-work-orders-2026-12-05` as §5 requires |
| Publication channel | open, unmerged PR #44 (base verified), COMMENT reviews on the relevant PRs, and a committed registry entry. Issue comments return **403 `Resource not accessible by integration`** — re-verified this round on `/issues/78/comments` and recorded verbatim in the registry file; no owner-as-relay was used |
| Bounded repeated-call series | 1, 2, 3, 5, 9 invocations, each bound declared in the module and the manifest |
| Never present sandbox pytest as CI | stated in the module docstring, the manifest header, §3.1 and the verdict |

## 11. Verdict

**HOLD / NOT READY** on `5c505a413de867d485a53ad8d66da5bd097cb9c2` — unchanged from issue #78's current decision, and now supported by same-SHA measurements in this lane.

The pin is a real improvement over `main` (issue-18 F01–F12 all gated and passing, F10 fixed and attested with controls that bite, no false success, no duplicate episodes, no cross-store disagreement, cancellation terminal, approval safety intact). It is **not** release-ready in this lane because persisted terminal state is still not truthful on the first invocation: 39 of 108 contract checks fail, including all four first-call terminality classes (D1′), the denial blocker (D2), the dual required-set predicate and its erasure/over-blocking consequences (D5), malformed-declaration fail-open (D6), entry-path dependence (N1), plan erasure on the P0 refusal path (N2), an unbounded pending-approval lifetime (N3), a self-contradicting persisted progress snapshot (N4) — plus two harness truths that no green count can carry: a containment security test that never runs (D7) and a full suite that is not reproducibly green (N5).

Phase C should not be entered until Agent 1 designates a new immutable SHA, Agent 6's fixes satisfy AC-1…AC-13, Agent 29 satisfies AC-14/AC-15, and Agent 27 produces a real Actions run for AC-16.
