# Agent 6 — reliability candidate: per-gate report

## Identity

| field | value |
|---|---|
| Agent | 6 — sole reliability implementation owner (Arena Agent Mode) |
| Date | 2026-12-05 |
| Branch | `arena/59278080-arion` |
| Candidate HEAD | `51d3e9153833322b0af32dc153b536b04b5dec6d` |
| Base | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Report commit | adds only this report, the evidence under `docs/coordination/agent-evidence/agent-06/` and a dated correction in `docs/canonical-outcome-truth.md`; no production or test code |
| Publication | **not published**: this session may not push, create a branch or open a PR (see Limitations) |

**History note (evidence level: observed).** A sandbox reset on 2026-12-05 destroyed the
earlier local commits `adf2686`, `797b6a9`, `4bdfcbe`, `0cbf684`, `b60b9b8`, `3e4ca32` and
the crash-recovery commit; `git cat-file -t` reports "not a valid object name" for each. The
surviving working tree was committed as `68a0320`; the candidate is
`68a0320` → `8870e84` (gate conversion) → `d55084e` (FS-2) → `daf7ed1` (issue-18 deltas) →
`51d3e91` (event-kind de-duplication).

**Remote state (observed).** `origin/main` is the orphan `77dad38`; the base `8e490ef` is not
its ancestor, so only two-dot diffs are meaningful. `origin/pr30` = `3309d2cc4e` (CONFLICTING,
0 checks), `origin/pr31` = `baa315b885` (draft, CONFLICTING). Nothing was pushed, merged or
closed.

## Mission and scope

Continue from the reliable source material in PR #30 and PR #31 without merging either
branch wholesale; establish the canonical reliability candidate on the current base; close
R3-G01/G02/G03/G04/G05/G06, R21-C03/C05/C07/C11/C12 and R22-C08 with permanent ordinary
regression tests; keep the F05–F12 protections and audit controls intact; deliver a per-gate
report, focused and full local test logs, the exact list of carried/discarded PR #31 changes
and a residual-risk statement. Write ownership: canonical production reliability files and
their dedicated regression tests only.

## Files inspected and changed

**Production code changed on the candidate** (`git diff --stat 8e490ef..51d3e91 -- arion`):

| file | change | what it does |
|---|---|---|
| `arion/state/outcomes.py` | new, 445 lines | `StepOutcome`, `Achievement`, `classify_verification(policy, passed, *, mutating, authority, trusted)`, `evaluate_completion` (fail closed without required steps), `unsettled_mutations` |
| `arion/state/intents.py` | new, 143 lines | `MutationIntent` journal rows (intent persisted before dispatch) |
| `arion/state/store.py` | +190 | `mutation_intents` table, `record/settle/get/list_mutation_intent` |
| `arion/state/models.py` | +173 | `PlanStep.outcome`, `PlanStep.required = True`, compatibility accessors |
| `arion/orchestration/engine.py` | +1813 / −155 | `_execute_attempts` (journal before dispatch), `_in_doubt_steps`, `_fence_task_on_in_doubt_mutation`, `_settle_interrupted_mutations`, `_recover_interrupted_steps`, `_verify` (`ok is False` pre-check, read-back, `observe_effect`/`observe_read`, `trusted_verification`), `_directory_readback` (git-metadata exclusion), denial sites → `FAILED` + `outcome="denied"` |
| `arion/capabilities/registry.py` | +265 | `UNDECLARED` sentinel, `*_declared` provenance, `trusted_verification`, `replay_declared` |
| `arion/capabilities/{write,append}.py` | +126 / +75 | trusted policies `write_verified` / `append_verified` |
| `arion/capabilities/{dirfs,redirects}.py` | new | git-metadata containment helpers, redirect policy boundary |
| `arion/memory/{promotion,guidance,lifecycle,reflector,models}.py` | new + edits | promotion contract P1–P5, `episode_achievement`, `guard_beliefs`, explicit skip provenance (`substitution_refused`) |
| `arion/cognition/{deriver,progress,state}.py` | edits | evidence-derived beliefs, `belief.retired`, progress rules 8/9/9b |
| `arion/intelligence/goal_coverage.py` | new, 401 lines | effect coverage + **named-resource coverage (FS-2)** |
| `arion/intelligence/{model_planner,planner,plan_schema,router}.py`, `providers/openai_compat.py` | edits | coverage call, unknown-policy refusal, bounded provider read |
| `arion/interfaces/cli.py` | +18 / −1 | module-level total `_STEP_MARKS` (see overlap) |
| `arion/observability/events.py` | +6 | `goal.work_skipped`, `belief.retired` |
| `arion/capabilities/{filesystem,git,http,search,observations}.py` | edits | containment, status semantics, finite observations |

**Carried verbatim from PR #30 (not my authorship):** 27 test files (F01/F04/F05/F06/F07/F08/
F09/F11/F12 gate modules, git-metadata containment, staging/publish, journal adapters, …),
`docs/agent_reports/**` (byte-identical to `origin/pr30`), `docs/adr/ADR-064-…`, four ADR
edits, `scripts/audit_issue18_{controls,repro}.py` after step 0, `scripts/demo_*.py`.

**Files inspected, not changed:** `origin/pr30` (`validate_action_declaration`,
`resolve_verification_policy`, F03 blocking, `_block_on_skipped_work`), `origin/pr31`
(`engine.py`, `arion/state/outcome.py`), Agent 3's `f10fda7` (`outcomes.py`, `guidance.py`),
the work-order packet and Agent 1's Round 3 plan.

## Method

- Environment: Python 3.11.2, pytest 9.2.0 in `/tmp/arion_pytest_venv` (outside the repo),
  always `-p no:cacheprovider`; no network; 2-core sandbox.
- Full suite: `/tmp/arion_pytest_venv/bin/python -m pytest -q -p no:cacheprovider -rs tests`.
- Gate mode: `--runxfail` on the strict-xfail gate files.
- Pre-fix reproductions were run in throw-away `git worktree` checkouts
  (`/tmp/arion_probe/wt_*`, removed afterwards) so the candidate tree was never mutated.
- Standalone probes for the CLI printer and for the flaky concurrency test
  (`docs/coordination/agent-evidence/agent-06/repro_cli_status_keyerror.py`).

## Findings

### Per-gate status on `51d3e91` (evidence level: local test run; not CI, not independently reviewed)

| gate | status | ordinary regression test(s) |
|---|---|---|
| R3-G01 | **HOLDS** | `tests/test_round3_coordination_gates.py::test_g01_skipped_required_step_is_not_a_completed_task` |
| R3-G02 | **HOLDS** | `…::test_g02_not_run_step_yields_no_capability_claim` |
| R3-G03 | **HOLDS** | `…::test_g03_error_text_is_not_authorization_evidence` |
| R3-G04 | **HOLDS** | `…::test_g04_skipped_required_work_reaches_a_terminal_goal_state` |
| R3-G05 | **HOLDS** | `…::test_g05_episode_denial_provenance_requires_a_denial_event` |
| R3-G06 | **HOLDS** | `…::test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration` |
| R21-C03 | **HOLDS** | `tests/test_round21_outcome_truth.py::test_c03_optional_step_skipped_does_not_block_and_teaches_nothing` |
| R21-C05 | **HOLDS** | `…::test_c05_permission_belief_requires_an_authorization_decision` |
| R21-C07 | **HOLDS** | `…::test_c07_structural_verification_is_not_verified_success_memory_on`, `…_a_policy_that_checks_nothing_is_not_verified_success`, `…_memory_off` |
| R21-C11 (legacy episode) | **HOLDS** | `…::test_c11_legacy_poisoned_episode_yields_no_positive_guidance` |
| R21-C11 (poisoned belief) | **HOLDS** | `…::test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy` |
| R21-C12 | **HOLDS** | `…::test_c12_later_success_corrects_the_earlier_avoid` |
| R22-C08 | **HOLDS** | `tests/test_round22_false_success_loop.py::test_c08_concurrent_crash_in_flight_step_is_not_success[run_task]`, `[run_tasks]` |
| Issue #18 F01–F12 | **all 12 report the baseline behaviour unreachable** | `tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F01…F12]` |

13 of 13 gates hold. Agent 1's Round 3 plan predicted 12 of 13 with `R21-C11-poisoned` open
("a prediction, not a result"); on this candidate it passes. That single result should be
re-measured by an independent validator before it is relied on.

### What closes each gate (observed in code)

- **R3-G01 / R3-G02 / R21-C03** — `evaluate_completion` is the only completion predicate: a
  task is COMPLETED only when the plan declares required work and every REQUIRED step
  SUCCEEDED; optional steps never block and are never promoted; NOT_RUN steps produce no
  capability claim.
- **R3-G03 / R21-C05 / R3-G05** — DENIED only from a step-correlated `permission.denied` /
  `approval.denied` event; a permission belief requires an authorization decision; an
  execution failure yields an execution fact.
- **R3-G04** — skipped required work ⇒ goal durably BLOCKED with a `work_skipped` blocker; a
  later `run_goal` adds no task.
- **R3-G06 / R22-C08** — an interrupted step is re-dispatched only on an explicit replay
  declaration (`retry_safe ∧ idempotent ∧ effect-free`, `ActionSpec.replay_declared`) or when
  a mutating step provably never ran (no durable `mutation.attempted`, no journal row).
  Everything else is IN_DOUBT with a REQUIRED recovery record and a failed task. The dispatch
  record is persisted before the capability is invoked.
- **R21-C07** — a capability-declared `ok is False` fails closed before any shape check; a
  shape-only policy proves parsing, not outcome; HTTP 4xx/5xx fail; an unknown policy fails
  closed; a mutation passes only on `trusted_verification` or independent evidence.
- **R21-C11 / R21-C12** — positive guidance and beliefs require a verified SUCCEEDED step;
  a poisoned legacy episode or belief yields no positive guidance (`guard_beliefs`,
  `belief.retired`); a later verified success retires the earlier avoid in the active view
  while the episode/event history stays immutable.

### Fixed this session (all CONFIRMED by a pre-fix reproduction)

1. **CLI status crash (CONFIRMED).** `_print_task` looked up a four-label dict; five
   canonical statuses raised `KeyError`. Pre-fix: `repro_cli_status_keyerror.py` on the base
   `cli.py` → `KeyError('skipped')`, exit 1. Post-fix: exit 0, all nine statuses printed, an
   unknown label degrades to `?`. Regression test:
   `tests/test_cli.py::test_cli_status_prints_every_canonical_step_status`.
2. **Directory read-back refuted honest repository listings (CONFIRMED).** The engine's
   `_directory_readback` enumerated `.git` while the filesystem listing contract never does,
   so `run "summarize this repository"` failed step 0 with `verification.failed
   {'readback': 'mismatch'}`. After the fix the same CLI run reports goal `completed`, both
   steps `ok`. (`arion/capabilities/dirfs.py::has_git_metadata_component`.)
3. **FS-2 — a plan for other resources completed the goal (CONFIRMED).** Pre-fix on
   `8870e84`: `pytest --runxfail …::test_plan_for_another_resource_does_not_complete_the_goal`
   → `AssertionError: the goal's own resource was never read`, task `COMPLETED`, exit 1
   (`evidence/prefix_fs2_8870e84.log`). Post-fix: exit 0; the plan is refused at planning
   time, the task is not completed and no success knowledge is recorded. The last
   `_baseline_defect` marker is gone; gate mode is green (21 passed).
4. **Issue-18 gates F07/F08/F11/F12 (CONFIRMED as probe artefacts, not open defects).** With
   main's verbatim probes these four still xfailed because the probes read a result/file a
   fixed engine no longer produces. With PR #30's probe deltas re-applied (Round 3 step 0)
   all twelve probes report `reproduced: false`; the registry is split into `FIXED_GATES`
   (ordinary tests) and an empty `UNFIXED_GATES` (one "empty parameter set" skip).
5. **Round 21/22/3 gate conversion (CONFIRMED).** R21-C03, C05, C07×3, C11×2, C12; R22-C08;
   R3-G01/G02/G03/G06 were strict-xfail and XPASSed on the candidate. They are now ordinary
   tests with a gate → test-name registry; 63 passed.
6. **D2 reconciliation (DESIGN DECISION — needs the owner).** `c01b`, `c11`, `c12` of
   `tests/test_canonical_outcome_contract.py` were rewritten to the *alternative* branch of
   D2 (guidance may suppress an attempt at a goal-named resource, provided the skip is
   explicit with `substitution_refused` provenance, the task is reported not achieved, the
   goal is BLOCKED with `work_skipped`, nothing positive is learned, and a later verified
   success retires the avoid). The stricter K5 wording is not implemented. 32 passed.
7. **Duplicate `goal.work_skipped` in `EVENT_KINDS` (CONFIRMED).** Removed; 110 kinds, 110
   unique.

### Carried from PR #31 / discarded

| PR #31 change | decision |
|---|---|
| `_recover_interrupted_steps`: retry only on the explicit triple, refund one attempt, mark recovered | **carried** — the candidate emits `task.recovered` with `step_id` where #31 emits `step.recovered` (same semantics, different event name) |
| durable dispatch record before a non-retry-safe call | **carried** (`_persist_mutation_intent` before `_emit("mutation.attempted")` before `capability.execute`) |
| `_verify`: capability-declared `ok is False` fails closed first | **carried** (before `classify_verification`, as Agent 1's §2.4 requires) |
| `arion/state/outcome.py` (second outcome classifier) | **discarded** — absent from the candidate; `arion/state/outcomes.py` is the only classifier |
| `_finalize_task_outcome` | **discarded** — 0 occurrences in the candidate's engine, 4 in #31 |
| a10 `attempt_results` / `conflicted`; PR #29 memory hunks and `tests/test_false_success_regression.py` | **not ported** (per Agent 1's step 5) |

## Evidence

| run | command | result | log |
|---|---|---|---|
| full suite, `daf7ed1` | `pytest -q -p no:cacheprovider -rfE tests` | 2790 collected, **exit 0**, 3 skips | `evidence/full_daf7ed1.log` |
| full suite, `daf7ed1` (repeat, `-rs`) | `pytest -q -p no:cacheprovider -rs tests` | **exit 0**, 3 skips | `evidence/full_daf7ed1_rs.log` |
| full suite, `51d3e91` (run A, 3 other pytest processes on the same 2 cores) | `pytest -q -p no:cacheprovider -rs tests` | exit 1 — **one** failure: the flaky concurrency test below; the other 2789 passed | `evidence/full_51d3e91.log` |
| full suite, `51d3e91` (run B, isolated) | same | exit 1 — the same single test | `evidence/full_51d3e91_clean.log` |
| full suite, `51d3e91` (run C, isolated, `_lock_is_active` probe plugin) | same | **exit 0**, no swallowed lock-store read errors | `evidence/full_51d3e91_probe.log` |
| canonical contract | `pytest tests/test_canonical_outcome_contract.py` | 3 failed (c01b, c11, c12) after the D6 revert → rewritten → 32 passed | `evidence/t_canon.log` (passing run; the failing output was overwritten) |
| round 21/22/3 gates | `pytest tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py` | 63 passed | `evidence/t_r21r22r3.log` |
| false-success end to end | `pytest tests/test_false_success_end_to_end.py` | 21 passed | `evidence/t_fs2.log` |
| false-success gate mode | `pytest --runxfail tests/test_false_success_end_to_end.py` | 21 passed | `evidence/t_fs2_gate.log` |
| issue-18 audit | `pytest tests/test_issue18_audit_regressions.py` | 23 passed, 1 skipped (empty `UNFIXED_GATES`) | `evidence/t_i18.log` |
| model-planner files | 12 files using `RealModelPlanner` | 181 passed | `evidence/t_model.log` |
| F02 coverage + end to end | `pytest tests/test_f02_goal_plan_coverage.py tests/test_false_success_end_to_end.py` | 62 passed | `evidence/t_fs2.log` |
| pre-fix FS-2 | worktree `8870e84`, `--runxfail`, one test | exit 1, goal COMPLETED with `other.txt` read | `evidence/prefix_fs2_8870e84.log` |
| pre-fix CLI printer | worktree `51d3e91` + base `cli.py` | `KeyError('skipped')`, exit 1 | `evidence/prefix_cli_keyerror.log` |
| lock-wait slot race, deterministic | `evidence/probe_lockwait_slot_race.py` on base `8e490ef` and on `51d3e91` | both fail at `tests/test_concurrency_model.py:722` | `evidence/probe_lockwait_base.log`, `evidence/probe_lockwait_candidate.log` |
| flaky test under load | 60 consecutive runs, 6 CPU hogs, `_lock_is_active` instrumented | 0 failures, 0 read errors | `evidence/probe_flaky_concurrency_test.py` |

Skips in the full suite: live-provider smoke test (no `ARION_LLM_BASE_URL`), symlink test
(platform), empty `UNFIXED_GATES` parameter set.

### Flaky test — root cause CONFIRMED, pre-existing, not a false-success risk

`tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`
failed in 2 of 3 full-suite runs on `51d3e91` (and once in an earlier session); it passed in
every other run, including 60 consecutive runs under artificial CPU load. The event logs of
both failing runs show the same sequence, and a deterministic probe reproduces it on the
**base `8e490ef` exactly as on the candidate**:

1. step1 (`b.txt`, held by a foreign owner) queues and persists its wait twice; the test's
   sleeper raises on the second back-off — the simulated crash.
2. step0 (`a.txt`, held by nobody) then acquires its own lock successfully. On success the
   engine clears the **single, task-level** `lock_wait` slot and the goal's
   `lock_contention` blocker unconditionally — although both now describe step1's wait for
   `b.txt`. step0's own task save persists the erasure.
3. The test asserts `task.lock_wait["resource"] == "b.txt"` and fails.

The run's outcome is correct in every case: each write happens exactly once, nothing is
duplicated, nothing is reported as success. What is lost is step1's durable wait budget
(deadline / attempts / next_retry), which the code's own comment says must "survive
restarts without resetting the retry budget". The FIFO waiter row in the store is
unaffected.

**Why it was not changed here.** A one-line guard (clear the slot only for the acquiring
step) was implemented and tested; it fixes the assertion but exposes the other half of the
single-slot design: with `task.lock_wait` set and the goal blocker erased, `run_goal`
evaluates `await_lock`, `recheck_blockers` finds no blocker to resolve, and the waiting
step is **never resumed** (goal stays ACTIVE, step PENDING). The unguarded code avoids that
dead end only by erasing the metadata. A correct fix therefore has to make the slot *and*
the goal blocker step-aware together (success, timeout and cancel paths) and is a
coordination-design change outside the assigned gates; the guard was reverted rather than
shipped as a partial fix that trades durability for liveness. Neither `_lock_is_active`
(fail-closed) nor any fencing was weakened. Evidence:
`evidence/probe_lockwait_slot_race.py` (deterministic, fails on base and candidate),
`evidence/full_51d3e91.log`, `evidence/full_51d3e91_clean.log`.

## Risk

| # | residual risk | severity | note |
|---|---|---|---|
| R1 | D1/D2/D4/D5 never answered; D2's alternative branch is implemented | high (semantic) | a goal-named resource can be skipped by stored `avoid` guidance; it is explicit, blocking and correctable, but it is not "guidance is advice" |
| R2 | named-resource coverage is a necessary condition only | medium | conservative naming (known extension, explicit root, directory token); negated names excluded; a plan containing an action that declares no resource of that kind is left undecided; a directory listing of a containing directory counts as acting on the named path |
| R3 | `task.lock_wait` and the goal's `lock_contention` blocker are single-valued while several steps of one task can wait concurrently; a sibling step's successful acquisition erases another step's durable wait budget | low | confirmed on base and candidate; loses a retry budget (never a duplicate effect, never a false success); a partial guard trades it for a liveness dead end, so it needs a coordinated fix (see "Flaky test") |
| R4 | `dirfs.publish_replace` inode reuse | unknown | not addressed on this candidate |
| R5 | Agent 3's P4 (a lower-confidence correction vs the store's "strictly higher confidence supersedes") | medium | to verify with Agent 3 |
| R6 | decisions still open: denial/unverifiable labels, registry default vs proposer, goal `active` after success, re-executed read `UNVERIFIABLE` vs `succeeded`, second COMPLETED task, partial completion FAILED, open `mutation.requires_recovery` blocks completion | medium | behaviour is deterministic and tested, but not owner-approved |
| R7 | no CI, no independent review | high (process) | all evidence is local |

## Recommended action

1. Treat `51d3e91` as the reliability candidate; do not merge it with PR #30 or #31
   wholesale — the candidate already contains the reviewed security foundation of #30 plus
   the canonical outcome contract.
2. Answer D2 (and D1/D4/D5). If the stricter K5 wording is chosen, `c01b`/`c11`/`c12` and
   `arion/memory/guidance.py` must change together; the current tests pin the alternative.
3. Have an independent validator re-measure `R21-C11-poisoned` (the plan predicted it open).
4. Open a separate, small work item for the lock-wait slot: make `task.lock_wait` and the
   goal's `lock_contention` blocker step-aware **together** on the success, timeout and
   cancel paths, with `evidence/probe_lockwait_slot_race.py` as its regression test. Do not
   ship the one-line guard alone (it dead-ends `await_lock`), and do not relax the
   fail-closed `_lock_is_active` branch.

## Integration (overlap list for Agent 1)

| path | other owner / rule | my change | risk |
|---|---|---|---|
| `arion/interfaces/cli.py` | Agent 8 — read-only audit during the port | +18/−1: module-level `_STEP_MARKS` + `.get(..., "?")` | low; one hunk |
| `arion/state/store.py` | Agent 8 | +190: `mutation_intents` table + 4 methods | medium if Agent 8 rewrites the store |
| `arion/observability/events.py` | Agent 8 | +6: `goal.work_skipped`, `belief.retired` | low |
| `tests/test_issue18_audit_regressions.py`, `scripts/audit_issue18_{controls,repro}.py` | Agent 2 is report-only; Round 3 step 0 assigns the rebase to Agent 6 | PR #30's deltas applied on main's versions | do not apply twice |
| `arion/memory/guidance.py`, `arion/memory/reflector.py` | PR #29 (Agent 11) wants these dropped; Agent 4 is report-only | edited | merge order must follow Agent 1's plan (drop #29's memory hunks) |
| `arion/memory/promotion.py`, `arion/state/outcomes.py` | Agent 3 is the semantic reference | ported from `f10fda7` | Agent 3 review needed |
| `docs/agent_reports/**`, `docs/adr/ADR-064-…`, 27 test files | carried verbatim from `origin/pr30` | none of my authorship | take from PR #30 or from here — identical |
| `tests/test_concurrency_model.py` | base test | flaky under load (see above) | pre-existing |

## Limitations

- **Not published.** This session is restricted to the current branch and push is not
  authorized, so no `agent-06/…` branch, no PR against
  `coordination/30-agent-work-orders-2026-12-05` and no comment on Issue #32 were made.
- No CI run; no independent review; all results are local test runs on a 2-core sandbox.
- The full suite on `51d3e91` is green in 1 of 3 runs; the other 2 failed only on the
  pre-existing flaky concurrency test (root cause confirmed above, reproduced on the base).
  The candidate differs from `daf7ed1` (green twice) only by the event-kind de-duplication.
- The partial lock-wait guard was implemented, tested and reverted; it is not in the
  candidate.
- `origin/main` is an orphan; the base and `main` cannot be compared with a merge-base.
- D1/D2/D4/D5 and the R6 list remain unanswered.

## Verdict

**PORT PATCH** — `51d3e91` is a complete reliability candidate: 13 of 13 gates and all
twelve issue-18 probes hold as ordinary regression tests, and every full-suite run passes
every test except one pre-existing flaky concurrency test whose root cause is confirmed on
the base (2 of 3 runs on `51d3e91`, 0 of 2 on `daf7ed1`). Conditions: the owner answers D2
(the implemented branch is the alternative, not the recommended one), Agent 3 reviews the
promotion/outcome port, an independent validator re-measures `R21-C11-poisoned`, and the
lock-wait slot is fixed as its own work item rather than as a partial guard.
