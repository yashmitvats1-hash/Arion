# F10 Crash-Recovery Verification (issue #22 Task 3)

**Branch:** `arena/851b650e-arion` · **Base:** PR #25 head `7c3bce901ac84005e3a3b382fb7072da643a71ca`
**Date:** 2026-12-03 · **Environment:** Linux, Python 3.11.2, pytest 9.2.0
**Executable evidence:** `tests/test_f10_crash_recovery_verification.py` (30 tests) plus the earlier F10 suites cited below.
Line numbers refer to the working tree at this commit.

---

## 0. Verdict

F10's crash integrity — "a replay-unsafe mutation dispatches at most once per step lifetime, and an
uncertain outcome fences into recovery instead of being replayed" — **holds for every crash window
except one, which this verification found and corrected (W6).**

| | Before this verification | After |
|---|---|---|
| Verification module on PR #25 head | **9 failed, 21 passed** | — |
| Verification module on this branch | — | **30 passed** |
| F10 / recovery / journal / lock suites (the 12 existing files) | 110 passed, 9 xfailed | 110 passed, 9 xfailed |
| Same 12 files + the new verification module | — | **140 passed, 9 xfailed** |
| Full suite | 2251 passed, 2 skipped, 9 xfailed | **2281 passed, 2 skipped, 9 xfailed, 0 failed**, exit 0, 228.41 s |
| `scripts/audit_issue18_repro.py` | exit 1, 9/12 reproduced (F10 not among them) | unchanged |
| `scripts/audit_issue18_controls.py` | exit 0, 9/9 hostile inputs rejected | unchanged |

The 9 xfails are the nine remaining issue-#22 defects (F01–F04, F07–F09, F11, F12); none is F10.

### The defect (one paragraph)

For a step with **no lockable resource** (`resource_kind`/`resource_param` absent — the shape of a
real external side effect), `_execute_with_retries` settles the mutation-intent row in its `finally`
**before** `_run_step_worker` persists the step outcome. A hard crash in that window left a *settled*
row with a *non-terminal* step. `_in_doubt_steps` consulted only **open** rows, so it reported
"nothing in doubt"; the step was re-dispatched, the journal refused the duplicate row, and the
refusal was classified as a **clean failure** (the path designed for "the journal could not be
written, so nothing happened"). The task failed, the goal replanned, and the replay-unsafe external
effect was applied a **second time with no operator acknowledgement**. Reproduced with a real
`os._exit` in a child process; see §5.

---

## 1. What F10 guarantees, and what it does not

**Guaranteed (enforced in code, verified below):**

1. **At most one dispatch per `(task_id, step_index)` lifetime.** Not per attempt: the journal row
   is keyed by `(task_id, step_index)` and a second row is refused whatever the attempt counter says
   (`store.py:1575`; `test_at_most_once_is_per_step_lifetime_not_per_attempt`).
2. **An uncertain outcome never becomes a clean success or a clean failure.** Any journal row —
   open *or settled* — for a replay-unsafe step with no durable terminal outcome fences into a
   REQUIRED recovery record and gates the goal (`engine.py:876`, `engine.py:926`).
3. **No dispatch without a usable recovery mechanism and a complete journal interface**
   (`engine.py:700`, `engine.py:726`).
4. **An unreadable journal is an UNKNOWN, never "no intents"** (`engine.py:815`).

**NOT guaranteed — stated plainly:**

* **Exactly-once external side effects.** The engine cannot observe an external system. A fenced
  step means "the effect may or may not have been applied"; an operator decides. Reasons a single
  effect can still occur zero or two times:
  * *zero* — a crash before the journal row commits (W0) or inside the capability before the effect
    (W1/W2): the fence records an obligation for an effect that never happened;
  * *two, with explicit acknowledgement* — after `acknowledge_recovery`, a fresh plan runs again
    through the full authorization pipeline. This is the designed ADR-020/ADR-043 behaviour
    ("acknowledgement is a gate, not an authorization"), pinned by
    `test_resume_with_recovery_mechanism_fences_into_recovery` and
    `test_fresh_approval_solicited_per_execution_attempt`;
  * *two, across different goals/tasks* — at-most-once is scoped to one `(task, step)`. A different
    task is a different authorization decision;
  * *partial application* — the capability itself may be non-atomic; the journal does not make an
    external call transactional.
* **At-most-once for retry-safe mutations** — those are deliberately not journaled; replay is their
  declared contract (`test_retry_safe_mutation_replays_after_crash`).
* **Durability beyond SQLite's `synchronous=FULL`** — e.g. a lying storage layer or a filesystem that
  acknowledges before flushing is outside the model (accepted TCB boundary).

---

## 2. Source map

| Concern | Location |
|---|---|
| Typed duplicate refusal | `arion/orchestration/engine.py:121` `MutationIntentAlreadyJournaled` |
| Pre-dispatch guards (recovery mechanism, journal interface, enumeration probe, row write) | `engine.py:700` `_recovery_mechanism_usable`, `engine.py:726` `_persist_mutation_intent` |
| Journal enumeration contract | `engine.py:815` `_journal_steps`, `engine.py:845` `_journal_open_steps` |
| In-doubt classification | `engine.py:849` `_replay_unsafe_unfinished`, `engine.py:876` `_in_doubt_steps` |
| Fence / fail-closed paths | `engine.py:926` `_fence_task_on_in_doubt_mutation`, `engine.py:974` `_fail_in_doubt_without_recovery`, `engine.py:451` `_fail_task_unreadable_journal` |
| Recovery record + task mirror | `engine.py:487` `_record_recovery_required`; `store.py:1364` `create_recovery`, `store.py:1394` `commit_recovery_requirement` |
| Acknowledgement | `engine.py:633` `acknowledge_recovery`; `store.py:1533` `transition_recovery`, `store.py:1502` `update_recovery` |
| Dispatch path (row → capability → outcome) | `engine.py:5269` `_execute_attempts` (row at `:5299`, capability at `:5353`), `engine.py:5150` `_execute_with_retries` (settle **site 1** at `:5263`) |
| Durable per-step outcome (settle **site 2**) | `engine.py:4604` `_run_step_worker` (`finally` persists, then settles at `:4703`) |
| Resume entry points that fence | `engine.py:3336`, `:3404`, `:3653`, `:4750` |
| Journal store | `store.py:1575` `record_mutation_intent`, `:1616` `settle_mutation_intent`, `:1663` `get_mutation_intent`, `:1678` `list_mutation_intents` |
| Durability PRAGMAs | `store.py:385` `journal_mode=WAL`, `:386` `busy_timeout=10000`, `:401` `synchronous=FULL` + read-back |
| Row states / outcomes | `arion/state/intents.py:41` `MutationIntentError`, `:47` `in_flight`, `:48` `settled`, `:50–52` `succeeded|failed|recovery` |

---

## 3. Verified items

| # | Item (work order) | Mechanism | Executable evidence | Result |
|---|---|---|---|---|
| 1 | Journal-capable adapter **without** recovery registry | `_recovery_mechanism_usable` requires create+list+get+transition; dispatch refused **before** the row and before the capability | `test_mutation_recovery_invariant.py::test_dispatch_refused_when_recovery_storage_absent`, `::test_dispatch_refusal_message_names_the_invariant`, `::test_stranded_open_intent_without_recovery_fails_closed`, `::test_retry_safe_mutation_still_dispatches_without_recovery` | pass (unchanged by this work) |
| 2 | **Missing** enumeration | `getattr(..., None)` not callable → `None` | `test_journal_interface_adapters.py::test_record_without_enumerator_refuses_dispatch_zero_capability_calls`; `test_unusable_enumeration_is_unknown_never_empty[absent]` | pass |
| 3 | **Raising** enumeration | `except Exception → None` | `...[raising]`, `test_untrusted_enumeration_refuses_dispatch_and_fails_closed[enumerator-raises]`, `::test_open_intent_with_enumeration_gone_fails_closed_no_settlement` | pass |
| 4 | **Malformed** enumeration | non-int / bool `step_index` → `None` | `...[malformed]`, `...[enumerator-malformed-rows]` | pass |
| 5 | Enumeration returning `None` | `rows is None → None` | `...[returns-none]` | pass |
| 6 | **Empty** enumeration (must NOT over-block) | `[] → set()`; dispatch guard accepts it | `test_empty_enumeration_is_usable_and_means_no_intents`, `test_real_empty_journal_fences_nothing`, `test_empty_all_rows_enumeration_is_usable` | pass |
| 7 | Crash windows **W0–W9** | see §4 | `test_w0…`, `test_w1_w2_w3…`, `test_w4…`, `test_w5_lockable…`, `test_w5_non_lockable…`, `test_w6…`, `test_w7…`, `test_w8…`, `test_w9…` | pass after the W6 correction |
| 8 | **Orphan intent** settlement | durable terminal step is authoritative; the fence only considers non-terminal steps; the row is left open as residue | `test_w5_lockable_durable_outcome_before_the_settle_leaves_an_orphan_row` | pass (residue documented in §6) |
| 9 | **Recovery-row uniqueness** | `create_recovery`/`commit_recovery_requirement` adopt an existing REQUIRED row per `(task, step)` | `test_repeated_fencing_adopts_one_row_per_step`, `test_two_in_doubt_steps_get_one_row_each`, `test_w7_recovery_row_without_task_mirror_is_repaired_on_resume` | pass |
| 10 | **Ack + blocker clearing** | `transition_recovery` CAS REQUIRED→ACKNOWLEDGED; blocker clears only when no open row remains; stale blocker dropped by `recovery_required_resolver` | `test_partial_acknowledgement_keeps_the_goal_gated`, `test_acknowledgement_is_a_one_way_cas`, `test_w8_crash_between_ack_transition_and_blocker_mirror_is_repaired` | pass |
| 11 | **Fresh authorization after ack** | ack executes nothing and solicits no approval; the post-ack task is a NEW task through the live pipeline; a denial is honoured | `test_recovery_ack_fresh_authorization.py::test_fresh_approval_solicited_per_execution_attempt`, `::test_acknowledge_recovery_grants_no_authorization`, `::test_denied_fresh_approval_is_honored_post_ack` | pass (unchanged) |
| 12 | **SQLite WAL / synchronous on the actual connection** | `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=FULL` + read-back (raises if ≠ 2) | `test_wal_and_full_synchronous_on_the_actual_engine_connection`, `test_journal_row_survives_a_hard_process_exit`, `test_sqlite_durability_contract.py` (3 tests) | pass |
| 13 | Hard crash in the side-effect window (child process, real `os._exit`) | open row + non-terminal step → fence | `test_mutation_crash_integrity.py::test_crash_window_no_blind_replay_and_recovery_fences` | pass (unchanged) |
| 14 | Intent journaled **before** dispatch; journal write failure fails closed with zero capability calls | `_persist_mutation_intent` before `capability.execute` | `::test_intent_persisted_before_dispatch_and_settled_after`, `::test_journal_write_failure_fails_closed_without_dispatch`, `::test_duplicate_intent_refused_fail_closed`, `::test_settle_is_idempotent_and_filters` | pass (unchanged) |

---

## 4. Crash-window map (W0–W9)

Dispatch path for a replay-unsafe mutation: **row** (`_execute_attempts:5299`) → **capability**
(`:5353`) → **settle site 1** (`_execute_with_retries:5263`) → **durable outcome + settle site 2**
(`_run_step_worker:4681–4703`). The lock branch persists the outcome *before* site 1; a step with no
lockable resource has nothing durable until site 2.

| Window | Crash point | Residue | Disposition | Test |
|---|---|---|---|---|
| **W0** | before the journal row commits | no row, no effect | resume dispatches — legitimate, nothing happened | `test_w0_crash_before_the_journal_row_replays_exactly_once` |
| **W1** | after the row, before the capability starts | open row, non-terminal step | fence → REQUIRED recovery; no replay | `test_w1_w2_w3…[W1/W2-before-effect]` |
| **W2** | inside the capability, before the effect | same as W1 (indistinguishable) | fence; records an obligation for an effect that may not exist | same |
| **W3** | inside the capability, after the effect | same as W1 | fence; no replay (the classic F10 window) | `…[W3-after-effect]`, `test_crash_window_no_blind_replay_and_recovery_fences` |
| **W4** | after the capability returns, before settle site 1 | open row, outcome not durable | fence; no replay | `test_w4_crash_after_the_capability_before_the_settle_fences` |
| **W5** | outcome durable, row not yet settled | **terminal step + open row** (orphan) | no fence, no replay; row stays open (residue) | `test_w5_lockable…`, `test_w5_non_lockable…` |
| **W6** | after settle site 1, before the durable outcome (**non-lockable only**) | settled row, non-terminal step | **fence** — *was: clean failure + goal replan + duplicate effect* | `test_w6_settled_before_the_durable_outcome_fences_instead_of_replanning` |
| **W7** | during `_record_recovery_required`: row committed, task mirror not | REQUIRED row, non-terminal task | next resume fences the task from the row; row adopted, not duplicated | `test_w7_recovery_row_without_task_mirror_is_repaired_on_resume` |
| **W8** | during `acknowledge_recovery`: transition committed, blocker mirror not cleared | ACKNOWLEDGED row, stale goal blocker | resolver drops the stale blocker; goal proceeds to a fresh plan | `test_w8_crash_between_ack_transition_and_blocker_mirror_is_repaired` |
| **W9** | after every durable write | terminal step, settled row | nothing in doubt; resume completes; no re-application | `test_w9_after_everything_is_durable_nothing_is_in_doubt` |

**Crash model.** W0–W6 and W9 use a real `os._exit(86)` in a child process. An in-process
`BaseException` is *not* a faithful model for W4–W6, because `_run_step_worker`'s `finally` persists
the terminal outcome even after the "crash" — a hard kill does not. (This was discovered by running
the in-process model first and observing a durable `succeeded` step where the hard-crash probe
showed `pending`.)

---

## 5. The W6 defect: reproduction, root cause, correction

### Reproduction (pre-fix, PR #25 head)

A step on a capability declared `side_effects="irreversible"`, `retry_safe=False`, **no**
`resource_kind`/`resource_param`. The journal row is settled, then the process dies:

```
child rc: 86
SETTLED rows=1 {'task_id': 'task_…', 'step_index': 0, 'outcome': 'succeeded'}
effects after crash: ['EFFECT']
task status before resume: planned   step: pending
open intents: [(0, 'settled')]
run_task status: failed  step: failed
  err: mutation intent persistence failed closed: mutation intent already journaled
       for task task_… step 0 (refusing duplicate dispatch)
final goal status: completed
effects after resume: ['EFFECT', 'EFFECT']   ← duplicate, no acknowledgement
recoveries: []
```

On this branch the same scenario yields: `run_task → failed (in-doubt … recovery required instead of
blind replay)`, `goal → blocked`, `effects: ['EFFECT']`, `recoveries: [(0, 'required')]`.

### Root cause (two halves)

1. **Ordering.** `_execute_with_retries`'s `finally` settles the row whenever the step is terminal,
   but the durable outcome for a non-lockable step is written later, by `_run_step_worker`'s
   `finally`. The comment at the settle site ("once the terminal step outcome is durable") was true
   only inside the `if lock is not None` branch above it.
2. **Classification.** `_in_doubt_steps` enumerated **open rows only**, so a settled row with no
   durable outcome read as "nothing in doubt"; and the dispatch path's
   `except Exception` around `_persist_mutation_intent` treated *every* journal failure as "the
   capability never ran, so no side effect exists" — false for a duplicate row, which proves an
   earlier dispatch happened.

### Correction (narrow, three edits in `engine.py`)

* `MutationIntentAlreadyJournaled(MutationIntentError)` (`:121`): a typed refusal for the one
  failure the journal contract defines for the recorder — a row already exists.
* `_persist_mutation_intent` re-raises the recorder's `MutationIntentError` as that type (`:726`).
* `_execute_attempts` handles it **before** the generic handler and fences into recovery
  (`_record_recovery_required`, or `_fail_in_doubt_without_recovery` when no mechanism is usable),
  leaving the step status to the fence (`:5300`).
* `_journal_steps(task, *, open_only)` (`:815`) generalises the enumeration; `_in_doubt_steps` now
  uses **all rows** and treats a settled row without a durable terminal step as in doubt (`:876`).

No other behaviour changed: the lock branch, the orphan-row handling, the retry-safe contract, the
unreadable-journal fail-closed path, and every store method are untouched.

### Why not "persist the outcome earlier" instead?

Persisting the outcome before site 1 for non-lockable steps would shrink the window but adds a
`save_task` to the concurrent dispatch path (revision-CAS conflicts → new recovery records under
contention). The fence is the conservative direction the design already uses everywhere else, so it
was chosen. Recorded as an optional improvement in §6.

---

## 6. Residual risks and things deliberately not claimed

1. **Orphan open intents (W5).** A row can stay `in_flight` forever for a step whose durable outcome
   is terminal. It is never fenced and never replayed (a terminal step is not "unfinished"), but the
   journal does not reflect the final outcome. `list_mutation_intents(open_only=True)` will show it.
   A resume-time "settle rows whose step is durably terminal" pass would tidy this; it adds a write
   at resume and was not needed for safety, so it was not made.
2. **W6 is closed by fencing, not by ordering.** A crash in W6 now produces a recovery obligation
   for a mutation that (in the common case) actually succeeded. The operator reconciles. This is the
   same trade-off as W1–W4.
3. **Non-atomic capabilities.** The journal records dispatch, not the external system's state.
4. **Duplicate effects after acknowledgement are by design** (§1).
5. **Same-process crash model limits.** Any future test of a window inside a `finally` must use a
   real process exit; an in-process exception will silently persist state the crash would have lost.
6. **The lying-store boundary** is unchanged: all guarantees assume the SQLite store reports its
   rows honestly.

---

## 7. Reproduction

```bash
git checkout arena/851b650e-arion
.venv/bin/python -m pytest -p no:cacheprovider tests/test_f10_crash_recovery_verification.py
# 30 passed

# the defect, on the pre-fix base
mkdir -p /tmp/baseline && git archive 7c3bce9 | tar -x -C /tmp/baseline
cp tests/test_f10_crash_recovery_verification.py /tmp/baseline/tests/
cd /tmp/baseline && PYTHONPATH=/tmp/baseline /home/user/Arion/.venv/bin/python -m pytest \
  -p no:cacheprovider tests/test_f10_crash_recovery_verification.py
# 9 failed, 21 passed
#   test_w6_settled_before_the_durable_outcome_fences_instead_of_replanning
#       AssertionError: the goal replanned around an uncertain outcome and applied
#       the replay-unsafe effect a second time   (['EFFECT', 'EFFECT'] == ['EFFECT'])
#   test_w6_dispatch_path_fences_a_duplicate_intent_without_the_resume_fence
#       assert 0 == 1   (no REQUIRED recovery record was created)
#   + 7 failures for API introduced by the fix (_journal_steps,
#     MutationIntentAlreadyJournaled), which do not exist on the base.

# full suite on this branch
cd /home/user/Arion && .venv/bin/python -m pytest -ra -p no:cacheprovider
# 2281 passed, 2 skipped, 9 xfailed, 0 failed, exit 0
```
