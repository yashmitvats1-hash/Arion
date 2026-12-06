# Agent 6 — Round 3 implementation report

Date: 2026-12-04. Branch: `arena/59278080-arion` (base `8e490ef`).
Agent 6 is the sole production owner for Round 3; every other agent's pull
request is an input, never an integration.

## 1. Commit under test

| | |
|---|---|
| Commit | `adf26869aeefe2dfdd54f0a61d09bf135ffe4472` (`adf2686`) |
| Base | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Tree | 138 files changed (17 production modules + 1 script, 36 test files, 84 doc/evidence files) |
| Python | 3.11.2 (CPython) |
| pytest | 9.2.0 |

The Round 2.2 commit (`3029b90`) is not an object in this checkout, so
`adf2686` carries the Round 2.2 false-success fix **and** the Round 3 work on
top of `8e490ef`.

## 2. Verification on the commit

```
python -m pytest -q            # from the repository root, clean tree
2156 passed, 2 skipped, 8 xfailed, exit code 0
```

The five gate files (`test_round3_release_gates`, `test_canonical_outcome_contract`,
`test_replanning`, `test_false_success_end_to_end`, `test_scheduler_restart`):
118 passed, 8 xfailed, exit 0.

Flake disclosure: an earlier full-suite run of the same commit, executed while
a second pytest process and a tree copy were running, reported one failure in
`tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`
(`task.lock_wait is None` after a simulated crash). That test file is unchanged
from the base. It passed 30/30 unloaded and 30/30 under CPU load on `adf2686`,
and 30/30 under the same load on `8e490ef`; the clean run above is the result
of record.

## 3. What Round 3 changed

| Gate | Defect | Production change | Pinned by |
|---|---|---|---|
| P0 | a plan with no required work could be "achieved" | `PlanStep.optional`, `task_required_steps`, `_task_completion` = P0 ∧ P1 ∧ P2 | `test_round3_release_gates.py`, `test_canonical_outcome_contract.py` |
| R21-C03 | memory guidance changed the optionality of work | `apply_guidance_to_steps` never changes optionality; a goal-named required step is attempted with a `guidance_declined` record (decision D6) | `test_c03_*` |
| R21-C05 | a permission belief could be minted without a denial | `belief_is_supported` requires claim-kind evidence; scope-scoped denials | `test_c05_*` |
| R21-C07 | structural verification counted as outcome verification | unusable `schema_keys` / policy refused; HTTP evidence bound to `requested_url_fingerprint`; opt-in `observe_read` | `test_c07_*` |
| R21-C11 / C12 | poisoned legacy memory yielded positive knowledge; stale beliefs survived | belief revalidation, `belief.retired` | `test_c11_*`, `test_c12_*` |
| R22-C08 | a crash with a required step in flight was read as completion | interrupted steps are settled, never read as handled | `test_c08_*` |
| R3-G06 | an interrupted step was replayed on a permissive default | the crash-replay contract (T13, §4) | `test_c08_*` |
| F03 | skipped required work completed the goal | `work_skipped` blocker in the evaluator, the engine and the audit trail; typed memory records | skipped-work tests in `test_round3_release_gates.py`, `test_replanning.py` |
| F10 | scheduler restart replayed an interrupted mutation | crash before the write-ahead intent → one dispatch; crash inside a mutation → fenced | `test_scheduler_restart.py` |

## 4. The crash-replay contract (T13)

An attempt that a dead process left without a settled outcome is re-dispatched
only when repeating it cannot duplicate an external effect:

* the action's spec **explicitly** declares `retry_safe=True`, `idempotent=True`
  and `side_effects` in {`none`, `read_only`} — `ActionSpec.replay_declared`; or
* the action is a mutation and no write-ahead `mutation.attempted` intent exists
  for the step, which proves the capability was never invoked.

Everything else is fenced: the step becomes `IN_DOUBT` with a REQUIRED recovery
record and the task fails. That covers an undeclared action, a mutation whose
attempt was recorded (whatever its `retry_safe` value — that flag governs a
*reported* failure, never an unknown outcome), an unregistered capability and an
unreadable audit trail. A permissive `ActionSpec` default is not a declaration:
`side_effects`, `idempotent` and `retry_safe` now default to `None`
("undeclared"), are resolved to their previous values in `__post_init__`, and
the spec records which of the three the author actually passed.

Before / after, on a copy of `adf2686` with only this production change reverted:

| Test | before | after |
|---|---|---|
| `test_c08_interrupted_undeclared_action_is_fenced_not_replayed` | FAILED — step re-run, `failed != in_doubt` | passed |
| `test_c08_interrupted_retry_safe_mutation_with_recorded_attempt_is_fenced` | FAILED — `completed != failed` | passed |
| `test_c08_real_crash_inside_an_undeclared_action_is_never_replayed` | FAILED — effect re-applied, `unverifiable != in_doubt` | passed |
| `test_c08_interrupted_mutation_without_recorded_attempt_runs_exactly_once` | passed (pin) | passed |

PR #30's own `R3-G06` and `R3-G02` coordination gates, which failed on this
tree before the change ("the interrupted effect was applied 2 times";
`unverifiable != succeeded`), pass after it.

## 5. PR #30's gate modules on this tree

Run with `--runxfail` on a copy of the committed tree with PR #30's
`test_round21_outcome_truth`, `test_round22_false_success_loop`,
`test_false_success_memory_invariant`, `test_f03_skipped_work` and
`test_round3_coordination_gates` (head `3309d2cc4e`):
**85 passed, 24 failed, exit 1.** `test_f10_crash_recovery_verification.py` needs
`arion/state/intents.py` from PR #30 and was not run.

| Class | Count | Tests |
|---|---|---|
| Goal-named required work must be skipped and never re-attempted (conflicts with D6) | 13 | r21 C01; r22 C05, C14, C15; memory invariants ×4; f03 ×5 |
| Denial should be `FAILED`, not `DENIED` | 4 | r21 C04 ×2; r22 C04 ×2 |
| A successful run should end the goal `completed`, not `active` | 2 | r21 C06, C10 |
| Registry default verification should override the proposer's policy | 2 | r22 C06 ×2 |
| A re-executed read should be `succeeded` without observable evidence (this tree says `UNVERIFIABLE`) | 2 | r22 C08 sequential + precondition |
| A task that failed only by skips should `replan`, not block | 1 | f03 precedence |

None of these were resolved by weakening the engine.

## 6. Deviations from other agents' work

* PR #30 gates Rule 9 on `failed_only_by_skips`; here a task whose only
  unachieved required work is skipped is FAILED and blocks the goal
  (`work_skipped`) instead of replanning.
* PR #30 expects goal-named required work to be skipped, blocked and never
  re-attempted. This tree follows the canonical contract K5 (guidance is
  advice) and decision D6: the work is attempted as planned. Skipping it broke
  `test_c01b_goal_named_required_work_is_never_skipped`,
  `test_c11_false_negative_guidance_cannot_skip_required_work` and
  `test_c12_later_genuine_success_corrects_earlier_failure`.
* Nothing was integrated from #21, #25, #27, #28 or #29.

## 7. Open decisions

| # | Decision | Current behaviour |
|---|---|---|
| D6 | goal-named required work under `avoid` guidance | attempted (K5); PR #30 wants skipped |
| b | outcome of an authorization denial | `DENIED`; PR #30 wants `FAILED` |
| c | registry default verification vs the proposer's policy | proposer policy is not overridden by a default |
| d | goal status after a successful task | `active` until the evaluator completes the goal |
| e | a re-executed read with no observable evidence | `UNVERIFIABLE` |
| f | memory invariants that expect a second COMPLETED task | not produced |
| h | a procedural "achievable" belief (C03) | not minted |
| i | a real execution failure vs skipped work | execution failure replans; skip-only blocks |

D1–D5 (optional steps never block or promote; partial completion is FAILED with
a canonical reason; the new statuses; the episode's explicit `achieved`; `avoid`
from failure superseded by newer evidence) remain unconfirmed.

## 8. Reproduction

```
git checkout adf26869aeefe2dfdd54f0a61d09bf135ffe4472
python -m pytest -q
python -m pytest -q tests/test_round3_release_gates.py \
    tests/test_canonical_outcome_contract.py tests/test_replanning.py \
    tests/test_false_success_end_to_end.py tests/test_scheduler_restart.py
```
