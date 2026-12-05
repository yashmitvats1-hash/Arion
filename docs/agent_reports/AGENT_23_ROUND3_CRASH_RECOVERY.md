# Agent 23 — Round 3 Crash Recovery and Mutation Integrity Review

**Role:** crash consistency specialist
**Working branch:** `arena/ef6bf8d5-arion`
**Working branch HEAD:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
**Fresh `origin/main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (fetched 2026-12-04 UTC; same as working HEAD)
**Candidates independently examined:** refreshed PR #30 head `3309d2cc4eb3da5e045891b411a125542179762c` and PR #31 head `baa315b885c34e282ea4e8e450498d5459d59db6`, both based on `main`; both were open and had no status-check rollups when queried. Earlier PR #30 SHA `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6` results below remain historical and are not attributed to its refreshed tip. PR #25's F10 journal commit was included in the former PR #30 history; its head was `7c3bce901ac84005e3a3b382fb7072da643a71ca`.
**Working-tree edits:** test/documentation only; no production changes. Nothing was merged, rebased, or checked out. The PR candidate was inspected through a fetched review ref and a temporary `git archive` tree.

## Validation update — 2026-12-04 UTC

The following fresh local checks supersede the earlier candidate-specific conclusions where they conflict. Candidate source trees were made with `git archive` from the fetched review refs; no candidate branch was checked out or modified. The working branch remains at baseline HEAD and production code remains untouched.

### Refreshed PR #30 (`3309d2cc4eb3da5e045891b411a125542179762c`)

- Crash-focused suite, with the independent C08 reproducer copied into the archive: **56 passed, 2 xfailed** (`tests/test_mutation_crash_integrity.py`, `test_mutation_recovery_invariant.py`, `test_f10_crash_recovery_verification.py`, `test_scheduler_restart.py`, `test_sqlite_durability_contract.py`, `test_agent23_concurrent_crash_review.py`). The two strict xfails are C08 `run_task` and `run_tasks`.
- Candidate-owned C08 tests: `tests/test_round22_false_success_loop.py -k c08_concurrent_crash` → **1 passed, 2 xfailed**. With `--runxfail`, both C08 cases fail at the false `TaskStatus.COMPLETED` assertion. Thus the refreshed tip still reproduces C08; the earlier SHA's results must not be conflated with it.
- Updated subprocess hard-crash acceptance test (allowing either pre-journal `PLANNED/PENDING` or durable-dispatch `RUNNING` state) with `--runxfail` → **1 passed**. This proves the fake marker is not blindly replayed and recovery is required in this tested local path. Normal xfail handling reports **XPASS(strict)** and exit 1, which is expected until the candidate fix removes the test's strict-xfail marker.
- `tests/test_agent23_recovery_registry_unavailable.py` → **1 passed**. This bounded probe hides the recovery API while retaining SQLite task persistence and observes no success or duplicate marker after repeated restart attempts.

### PR #31 (`baa315b885c34e282ea4e8e450498d5459d59db6`)

- Official focused files `test_r22_c08_interrupted_steps.py`, `test_persistence_crash_consistency.py`, `test_task_lifecycle_fencing.py`, `test_recovery_fencing.py`, and `test_false_success_regression.py` → **46 passed**.
- Independent revised `tests/test_agent23_concurrent_crash_review.py` → **3 passed** with `--runxfail`; this covers both C08 entry paths and the retry-safe execution / terminal success / verification evidence / retry accounting contract. Together these observations support that this candidate addresses the independently reproduced C08 behavior in the tested paths; they are not a full-suite result.
- Updated subprocess hard-crash acceptance test with `--runxfail` → **1 passed**. The durable task snapshot is `RUNNING` rather than the older test's assumed `PLANNED`, so the acceptance test was made tolerant of either pre-journal or durable-dispatch persistence. The test confirms one post-effect marker only, no successful result, and one required recovery row after restart. Normal strict-xfail handling reports **XPASS(strict)**, expected until its marker is removed.
- `tests/test_agent23_recovery_registry_unavailable.py` → **1 passed**. This is only local fake-capability / SQLite evidence; it does not claim behavior for external services.

### Exact local candidate commands and environment

Commands were run from archived trees using `/home/user/Arion/.venv/bin/python` (Python 3.11.2, pytest 9.2.0):

```bash
# PR #31 focused files
python -m pytest -ra tests/test_r22_c08_interrupted_steps.py \
  tests/test_persistence_crash_consistency.py tests/test_task_lifecycle_fencing.py \
  tests/test_recovery_fencing.py tests/test_false_success_regression.py
# Independent C08
python -m pytest -ra --runxfail tests/test_agent23_concurrent_crash_review.py
# Hard crash and missing-recovery API, on each candidate archive
python -m pytest -q --runxfail tests/test_crash_recovery_at_least_once.py
python -m pytest -q -rxX tests/test_agent23_recovery_registry_unavailable.py
```

These commands ran with `PYTHONPATH` pointing at each temporary archive. Temporary trees were removed. Results are local only; no GitHub Actions run or CI check was observed.

## Executive result

### Confirmed and independently reproduced on the vulnerable baseline

**R22-C08 remains a false-success defect on `main` at `77dad38`.** With `max_concurrency=2`, a child process hard-exits inside a required step only after a sibling has durably saved the task snapshot. That persisted snapshot is `RUNNING`, with step 0 `SUCCEEDED` and required step 1 `RUNNING`. On restart, both `run_task` and `run_tasks` mark the task `COMPLETED` without invoking or verifying step 1. The restart completion predicate treats “no `PENDING` step” as “all work handled.”

The independently written test `tests/test_agent23_concurrent_crash_review.py` uses a **SQLite-observed synchronization barrier**, not a sleep-only race. The two vulnerable entry points are strict xfails on the baseline; `--runxfail` produced two assertion failures, exit 1, at `assert task.status is not TaskStatus.COMPLETED`.

### Initial review of PR #30 SHA `0b00b32`: mutation crash protection improved, R22-C08 was not fixed

I independently ran the candidate's crash/mutation-focused suites from an archive of exact head `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`:

- **56 passed, 2 strict xfailed**, exit 0, across the candidate's mutation-intent, recovery-invariant, crash-window, scheduler-restart, SQLite durability, and my independent concurrent-crash suites.
- The two xfails are the independent `run_task` and `run_tasks` R22-C08 cases. Forcing them with `--runxfail` fails both, showing the candidate still promotes a durable `RUNNING` required step to task `COMPLETED`.
- Candidate `tests/test_round22_false_success_loop.py` independently contains the same R22-C08 gate. I ran it on the candidate: the setup precondition passes and both contract cases xfail; `--runxfail` fails both at the false `COMPLETED` status.
- The sequential replay-unsafe mutation acceptance test's **assertions pass** against the candidate's F10 intent-journal behavior (no second marker effect, no success, recovery required); it is intentionally strict-xfail on the vulnerable baseline, so it reports XPASS(strict) and exit 1 until the candidate removes that marker. This is an expected test-maintenance signal, not a candidate assertion regression.

**Release-relevant assessment:** the candidate's mutation-intent journal makes useful progress on ambiguous non-retry-safe mutations, but it does not meet Agent 23's concurrent crash acceptance criterion because retry-safe/read-only `RUNNING` steps are not brought back to a retry state or kept from task completion. R22-C08 is still an open blocker. This review does not approve the candidate overall.

## W0–W9 crash-window matrix

The windows are ordered by the durable boundary being crossed, not by whether an external provider participates. Candidate tests were rerun; their passing results prove the tested local SQLite/engine paths only.

| Window | Interruption point | Expected safe interpretation | Candidate test evidence / result |
|---|---|---|---|
| W0 | Before a replay-unsafe intent row commits | Capability did not dispatch; retry can be considered from Arion's evidence | `test_w0_crash_before_the_journal_row_replays_exactly_once` — passed |
| W1 | Journal write itself fails before capability dispatch | Fail closed; no capability invocation/effect | `test_journal_write_failure_fails_closed_without_dispatch`; `test_dispatch_refused_when_recovery_storage_absent` — passed |
| W2 | Intent durable, process dies before the call | Dispatch/result cannot be inferred from task state alone; conservatively fence the open intent | `test_w1_w2_w3_crash_around_the_side_effect_fences` (parameterized); `test_crash_window_no_blind_replay_and_recovery_fences` — passed |
| W3 | Capability is in flight; effect may have happened before return | Treat outcome as in doubt; do not blindly replay a non-retry-safe mutation | Same W1–W3 parametrization and `test_crash_after_lock_acquisition_no_duplicate_mutation` — passed |
| W4 | Capability returned but intent/result settlement has not committed | Do not infer success from the return alone; fence if durable outcome is absent | `test_w4_crash_after_the_capability_before_the_settle_fences` — passed |
| W5 | Task outcome persisted but journal settlement is interrupted, including lockable and non-lockable paths | Durable terminal task outcome must control; stale journal evidence must not cause a duplicate or false success | `test_w5_lockable_durable_outcome_before_the_settle_leaves_an_orphan_row`; `test_w5_non_lockable_crash_before_the_second_settle_is_harmless` — passed |
| W6 | Intent settled before the durable task result, or duplicate dispatch reaches the choke point | An uncorroborated settled intent is still uncertain; refuse replay and fence | `test_w6_settled_before_the_durable_outcome_fences_instead_of_replanning`; `test_w6_dispatch_path_fences_a_duplicate_intent_without_the_resume_fence` — passed |
| W7 | Recovery obligation commits but task mirror/blocker is stale | Recovery row remains authoritative and resume repairs mirrors; never re-dispatch old task | `test_w7_recovery_row_without_task_mirror_is_repaired_on_resume`; `test_resume_with_recovery_mechanism_fences_into_recovery` — passed |
| W8 | Recovery acknowledgement commits before goal blocker cleanup | Acknowledgement is durable and one-way; restart reconciles the stale blocker without changing authority | `test_w8_crash_between_ack_transition_and_blocker_mirror_is_repaired`; `test_acknowledgement_is_a_one_way_cas` — passed |
| W9 | Task outcome, recovery/journal bookkeeping, and scheduler terminal state are all durable | Restart returns the stored result; no re-execution of terminal work | `test_w9_after_everything_is_durable_nothing_is_in_doubt`; `test_terminal_task_save_before_event_crash_remains_terminal` — passed |
| C08 (cross-window) | A sibling saves while another required safe/read-only step is durably `RUNNING`; process dies; task resumes | Do not mark task/goal/episode successful; re-run safe work or keep outcome non-terminal | Independent C08 reproducer fails on baseline and refreshed PR #30 (`3309d2c`); revised independent reproducer passes 3 cases under `--runxfail` on PR #31 (`baa315b`) |

### Crash/recovery regression cases independently executed on PR #30

The candidate run collected parametrized crash/recovery cases from these named tests (all rerun locally in the archived candidate tree):

1. `test_intent_persisted_before_dispatch_and_settled_after`
2. `test_journal_write_failure_fails_closed_without_dispatch`
3. `test_duplicate_intent_refused_fail_closed`
4. `test_settle_is_idempotent_and_filters`
5. `test_crash_window_no_blind_replay_and_recovery_fences`
6. `test_choke_point_fences_unsettled_intent_without_crash`
7. `test_retry_safe_mutation_replays_after_crash`
8. `test_settled_mutation_not_fenced_on_ordinary_resume`
9. `test_dispatch_refused_when_recovery_storage_absent`
10. `test_stranded_open_intent_without_recovery_fails_closed`
11. `test_resume_with_recovery_mechanism_fences_into_recovery`
12. `test_retry_safe_mutation_still_dispatches_without_recovery`
13. `test_unusable_enumeration_is_unknown_never_empty` (parameterized)
14. `test_all_rows_enumeration_is_unknown_when_unusable` (parameterized)
15. `test_empty_enumeration_is_usable_and_means_no_intents`
16. `test_real_empty_journal_fences_nothing`
17. `test_w0_crash_before_the_journal_row_replays_exactly_once`
18. `test_w1_w2_w3_crash_around_the_side_effect_fences` (parameterized)
19. `test_w4_crash_after_the_capability_before_the_settle_fences`
20. `test_w5_lockable_durable_outcome_before_the_settle_leaves_an_orphan_row`
21. `test_w5_non_lockable_crash_before_the_second_settle_is_harmless`
22. `test_w6_settled_before_the_durable_outcome_fences_instead_of_replanning`
23. `test_w7_recovery_row_without_task_mirror_is_repaired_on_resume`
24. `test_w8_crash_between_ack_transition_and_blocker_mirror_is_repaired`
25. `test_w9_after_everything_is_durable_nothing_is_in_doubt`
26. `test_repeated_fencing_adopts_one_row_per_step`
27. `test_two_in_doubt_steps_get_one_row_each`
28. `test_partial_acknowledgement_keeps_the_goal_gated`
29. `test_journal_row_survives_a_hard_process_exit`
30. `test_at_most_once_is_per_step_lifetime_not_per_attempt`
31. `test_death_while_queued_abandons_foreign_queue_and_reruns`
32. `test_death_while_running_reclaims_stale_lease_no_immortal_worker`
33. `test_subprocess_crash_running_reclaims_and_reruns_exactly_once`
34. `test_effective_pragmas_are_wal_and_full`
35. `test_committed_rows_survive_reopen`

The command collected **58 test instances** (parameterized); 56 passed and the two C08 contract cases xfailed. The list above includes the distinct core test functions; the additional instances are their parameter expansions plus the two independent C08 cases.

## Independent reproduction details

### Baseline R22-C08

Test file: `tests/test_agent23_concurrent_crash_review.py`.

The child starts two independent read actions with `max_concurrency=2`. `fast` waits until `slow` has entered its capability body. `slow` polls the task row until the fast sibling's worker save has committed step 0 `SUCCEEDED` and serialized step 1 as `RUNNING`; only then does it hard-exit with code 86. This leaves the exact persistent state needed to hit the completion predicate, without relying on scheduler timing sleeps. The parent verifies `RUNNING / [(0, succeeded), (1, running)]`, expires only the dead goal-run/scheduler leases using the store's `now` parameter, and resumes through `run_task` or `run_tasks`.

Baseline focused command:

```bash
.venv/bin/python -m pytest -q \
  tests/test_agent23_concurrent_crash_review.py \
  tests/test_crash_recovery_at_least_once.py \
  tests/test_persistence_crash_consistency.py \
  tests/test_task_lifecycle_fencing.py \
  tests/test_recovery_fencing.py
```

**Result on `77dad38`: 33 passed, 3 strict xfailed, exit 0.** The xfails are the two C08 entry paths plus replay-unsafe post-effect crash acceptance on the vulnerable baseline. Forcing C08 with:

```bash
.venv/bin/python -m pytest -q --runxfail \
  tests/test_agent23_concurrent_crash_review.py -k required_inflight_step
```

**Result: 2 failed, exit 1**, both because `TaskStatus.COMPLETED` was returned with step 1 still `RUNNING` and no post-restart invocation/verification.

### Candidate PR #30

The PR head was fetched to `refs/arena/review/pr30` at exact SHA `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`, archived under `/tmp`, and tested there; no branch checkout or candidate edits were performed.

Crash-focused command (with my independent C08 test copied into the temporary candidate tree):

```bash
PYTHONPATH="$tmp" .venv/bin/python -m pytest -q \
  "$tmp/tests/test_mutation_crash_integrity.py" \
  "$tmp/tests/test_mutation_recovery_invariant.py" \
  "$tmp/tests/test_f10_crash_recovery_verification.py" \
  "$tmp/tests/test_scheduler_restart.py" \
  "$tmp/tests/test_sqlite_durability_contract.py" \
  "$tmp/tests/test_agent23_concurrent_crash_review.py" \
  --rootdir="$tmp"
```

**Result: 56 passed, 2 xfailed, exit 0.** Both xfails are C08; all F10 mutation-intent and recovery-focused suites passed in this local run. The candidate's own `tests/test_round22_false_success_loop.py -k c08_concurrent_crash` gave one passing persisted-state precondition and two xfails. Running those two tests with `--runxfail` produced two failures at the same “task must not be COMPLETED” contract.

## Source map and candidate review notes

### Vulnerable baseline `77dad38`

- `arion/orchestration/engine.py` `_run_task_owned` and `_run_tasks_owned`: completion selects only `StepStatus.PENDING`; `RUNNING` is not a completion blocker. These paths can set task `COMPLETED` with a required step still `RUNNING`.
- `arion/orchestration/engine.py` `_run_step_worker`: concurrent workers share the task object; a finishing sibling can serialize another worker's `RUNNING` step into the durable task snapshot.
- `arion/state/models.py` `StepStatus`: has no distinct interrupted/in-doubt state on baseline; `RUNNING` persists as a non-terminal state.
- `arion/memory/lifecycle.py`: episode completion logic does not treat a non-terminal running step as evidence of failure/uncertainty; candidate PR #30 documents and tests the resulting positive `completed` episode/`prefer` guidance/beliefs. My independent current-branch C08 test focused on task outcome, not memory admission.

### Candidate PR #30 at `0b00b32`

- `arion/state/intents.py` and `arion/state/store.py`: durable mutation-intent journal, unique per `(task_id, step_index)`, with lifecycle/status, recovery link, and SQLite `synchronous=FULL`.
- `arion/orchestration/engine.py` `_persist_mutation_intent` / `_fence_task_on_in_doubt_mutation`: replay-unsafe mutating operations journal before dispatch; interrupted intents are fenced to recovery rather than blindly replayed. Dispatch fails closed if journaling/recovery interfaces are unavailable.
- Candidate ADR: `docs/adr/ADR-064-in-doubt-mutation-fencing.md`. It correctly states that an acknowledged recovery does not prove an external effect did not happen, and a later fresh attempt can still duplicate one.
- **Open:** the intent fence is deliberately limited to mutating `retry_safe=False` work. It does not reconcile durable `RUNNING` safe/read-only steps after a concurrent crash. The task completion predicate remains vulnerable in both execution entry paths; the strict C08 xfails demonstrate this on the candidate.

## Exact local evidence and limitations

- Environment: Python `3.11.2`, pytest `9.2.0`, Linux sandbox. The `.venv` is local/ignored.
- Baseline current-branch focused suite: `33 passed, 3 xfailed`; exit 0. Current branch SHA exactly matches freshly fetched `origin/main`.
- Refreshed PR #30 at `3309d2cc4eb3da5e045891b411a125542179762c`: focused suite `56 passed, 2 xfailed`; forced C08 has 2 failures. Updated hard-crash test passes with `--runxfail` and reports expected `XPASS(strict)` under normal xfail handling.
- PR #31 at `baa315b885c34e282ea4e8e450498d5459d59db6`: official focused suite `46 passed`; independent C08 reproducer `3 passed` with `--runxfail`; updated hard-crash acceptance `1 passed` with `--runxfail`. These are scoped local results, not full-suite evidence.
- `git diff --check`: clean on this branch.
- GitHub PR #30 and #31 status-check rollups were empty when queried. **No GitHub Actions run was observed or claimed.**
- Capability crash probes are local fakes and SQLite; no live service/device/provider exactly-once behavior was tested.
- My current-branch tests do not independently prove memory admission behavior. That portion is identified from candidate source and candidate's strict tests, not claimed as an independent execution-path memory reproduction.
- No fix was implemented by Agent 23. Candidate recovery acceptance remains subject to integration and Agent 6's completion/step/memory contract work.

## Required next action / acceptance gate

**Owner: Agent 6.** Before proposing R22-C08 as fixed:

1. Make persisted `RUNNING` required work non-successful in both `run_task` and `run_tasks` paths.
2. For read-only/retry-safe work, restore an explicit retryable state and require a new execution plus verification before success; repeated restarts must not promote it.
3. For ambiguous non-idempotent work, keep an in-doubt fence and require reconciliation; do not blindly replay or infer success.
4. Ensure task, goal, episode, guidance and belief outcomes agree; an unfinished step must not create positive knowledge.
5. Convert both C08 strict xfails into normal tests and add repeated-restart assertions.
6. Re-run the candidate tests on its exact revised SHA and obtain actual CI evidence separately.

**Updated verdict (2026-12-04):** the refreshed PR #30 tip remains **BLOCKED** by reproduced R22-C08 false success. PR #31 passes the independent C08 reproducer and the focused crash/recovery suites, and its hard-crash candidate passes the updated local no-blind-replay acceptance contract. This is encouraging candidate evidence, not an overall release approval: only focused paths were run, no CI evidence was observed, and live external providers were not tested. The baseline still has the independently reproduced C08 defect and post-effect replay risk. Exactly-once external effects remain unclaimed; durable dispatch fencing provides at-most-once dispatch semantics for the covered action paths, not exactly-once effects.
