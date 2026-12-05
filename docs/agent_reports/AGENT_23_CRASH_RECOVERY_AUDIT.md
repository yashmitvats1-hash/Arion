# Agent 23 — Crash and Recovery Audit (Round 2 addendum)

> Historical initial audit, retained for provenance. Its process-crash observation is still valid for baseline `77dad38`, but the test was subsequently converted from documenting duplicate replay into an acceptance contract, strict-xfailed on the vulnerable baseline and satisfied by PR #30's mutation fence. The current test contract and independent PR #30 review are documented in `docs/agent_reports/AGENT_23_ROUND3_CRASH_RECOVERY.md`; consult that report for the latest verdict.

**Branch:** `arena/ef6bf8d5-arion`
**Base/current implementation commit examined:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
**Working tree changes:** this report and `tests/test_crash_recovery_at_least_once.py` only; no production implementation edits.
**Classification:** one reproduced at-least-once duplicate-side-effect boundary; no false-success exploit reproduced in this scope. The duplicate is consistent with ADR-010's documented contract, not an implementation claim of exactly-once behavior.

## Existing work checked

`docs/agent_reports/` contained the Issue 18 audit only; no prior Agent 23 report was present. Relevant existing coverage and design were read before the probe:

- `docs/adr/ADR-010-execution-semantics.md`: interrupted work is at-least-once and can be re-executed.
- `docs/adr/ADR-020-append-and-mutation-recovery.md`: handled non-retry-safe mutation failures create durable recovery requirements.
- `docs/adr/ADR-041-persistence-crash-consistency.md`: atomic recovery/task persistence and repair behavior, and explicitly documented hard-death ambiguity.
- `tests/test_persistence_crash_consistency.py`, `tests/test_task_lifecycle_fencing.py`, `tests/test_recovery_fencing.py`, `tests/test_append_execution.py`, and `tests/test_write_execution.py`.

## Reproduced: process death after an external effect but before capability return

The new focused test, `tests/test_crash_recovery_at_least_once.py::test_hard_crash_after_external_effect_reexecutes_unrecorded_step`, uses a local fake mutating capability and a separate append-only marker as the external side effect. The child process flushes and `fsync`s the marker, then calls `os._exit(73)` before returning an observation to Arion.

Observed sequence:

1. The external marker contains one effect.
2. The durable task row remains `PLANNED`; its step remains `PENDING` with `attempts == 0`; there is no `MutationRecovery` record. This is because the attempt/status/result have not been committed to the task row, and process death bypasses the exception path that creates recovery records.
3. After the dead process's short scheduler and goal-run leases expire, a fresh engine reclaims/re-admits the work and invokes the pending step.
4. The second invocation returns a valid fake observation; the task becomes `COMPLETED` with the step `SUCCEEDED`; the external marker contains two effects.

This demonstrates a real duplicate-side-effect window under the current documented at-least-once semantics. `retry_safe=False` prevents automatic retry after a handled failure; it cannot tell a restarted process whether a hard-killed invocation already took effect.

### Minimal reproduction

From repository root, with pytest installed:

```bash
.venv/bin/python -m pytest -q tests/test_crash_recovery_at_least_once.py
```

The regression test is deterministic in outcome but waits 0.5 seconds for configured short leases. It uses a fake capability and local file, not a live integration.

### Code path references

- `arion/orchestration/engine.py:14-18`: engine module documents at-least-once restart execution; retry-safety only controls within-step automatic retries.
- `arion/orchestration/engine.py:2853-2877`: task row is terminal authority; for revisioned tasks, checkpoint snapshots do not supersede the task row.
- `arion/orchestration/engine.py:2994-3011`: task loop selects `PENDING` steps; if none remain it marks the task completed.
- `arion/orchestration/engine.py:3533-3605`: scheduler work is admitted/claimed and its lease is the durable worker coordination record.
- `arion/orchestration/engine.py:4849-4866`: attempt count and `RUNNING` status are set in the worker's task object immediately before invoking the capability; they are not a pre-invocation durable intent record.
- `arion/orchestration/engine.py:4274-4280`: worker finally persists terminal step/task state after the invocation path returns; `4928-4945` stores the observation in the in-memory step and performs verification before the worker can persist it. A hard process exit bypasses that Python cleanup.
- `arion/state/models.py:25-35,79-85`: task terminal states are only `COMPLETED`/`FAILED`; step statuses have `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `SKIPPED`. There is no durable `IN_DOUBT` task/step status.
- `docs/adr/ADR-010-execution-semantics.md:4-18,36-48`: explicitly chooses at-least-once restart and documents idempotency/tolerance as capability-author obligations.
- `docs/adr/ADR-041-persistence-crash-consistency.md:126-150`: recovery/task atomicity covers engine-observed failures and persistence failures, while it does not create a distributed transaction with an external system.

Line references above are for commit `77dad38ed05e4992a471f86c205a626e96ab81a0`.

## What current recovery does and does not establish

### Reproduced / supported by tests

- **Handled non-retry-safe mutation exception:** existing tests inject a mutation that throws after or during an effect. The engine records a durable `REQUIRED` recovery condition, terminalizes/fences the task, and does not silently replay it. See `tests/test_recovery_fencing.py` and `tests/test_append_execution.py`.
- **Recovery/task persistence split:** ADR-041 adds a transactional recovery requirement + failed task transition for the default SQLite implementation, with fallback repair/fencing tests in `tests/test_persistence_crash_consistency.py`.
- **Task result committed before checkpoint/event failure:** existing task lifecycle coverage checks that durable terminal task state prevents replay even when a later checkpoint or event fails. Checkpoints are not the authoritative result row for revisioned tasks.
- **Hard process death before any result/recovery write:** reproduced above. Neither the task row nor the recovery registry can prove whether the external operation occurred. Restart can repeat it.

### Not established by these tests

- No guarantee that external APIs, devices, queues, or providers execute an operation exactly once.
- No exactly-once effect from SQLite task revisions, scheduler claims, mutation locks, or recovery records. These protect Arion's local coordination/state; they do not transactionally commit an unrelated external system.
- No live-provider reliability claim. The new repro is a controlled local fake.
- No independent test here of incorrect verification allowing success despite a failed external effect; that is outside this crash/recovery audit and should be evaluated by verification/red-team assignments.

## Recovery and duplicate-effect matrix

| Interruption point | Durable Arion evidence | Restart consequence | Result of this audit |
|---|---|---|---|
| Before capability invocation | Step/task remain pending; scheduler claim may be left running until lease expiry | Re-admit pending step | Safe to attempt from Arion's local perspective; no external effect expected |
| After external effect, before capability returns | Pending step, no result or recovery row | Re-executes after lease expiry; duplicate is possible | **Reproduced** |
| Capability returned, before task result persistence | No durable success result yet | Same uncertainty/re-execution boundary | Not separately timed in test, but same uncommitted local state boundary applies |
| Engine handles a non-retry-safe capability failure | Durable failed task + recovery-required record (SQLite atomic path) | Goal is recovery-gated; failed task is not silently retried | Existing regression coverage passed |
| Task result committed, later checkpoint/event fails | Revisioned task row contains outcome | Terminal/progress row remains authoritative; no replay | Existing regression coverage passed |
| Recovery record committed, task mirror write fails | Recovery row remains authoritative and task is fenced/repaired | No normal re-execution while recovery is required | Existing ADR-041 failure-injection coverage passed |

## Interpretation / severity

**Severity: High for non-idempotent external mutations if a product requirement expects exactly-once effects; expected limitation under the currently approved at-least-once contract.** The engine can only claim the task's second attempt returned an accepted observation and passed its configured verifier. It cannot identify, compensate for, or prove absence of the first external side effect. The reproduced test therefore demonstrates duplicate execution, not an unsupported claim that this particular completed task lacked success evidence.

The phrase “crash + resume re-executes exactly once” in ADR-010's consequences (`docs/adr/ADR-010-execution-semantics.md:42-45`) should be read as “one resume invocation” rather than “the external effect occurs exactly once”; the latter contradicts the decision and the reproduced behavior. Clarify this wording if the ADR is next edited, without changing the current semantics as part of this audit.

## Validation environment and commands

- Python: `3.11.2`.
- Test runner installed in ignored local `.venv`: `pytest 9.2.0`.
- Repro command:

  ```bash
  .venv/bin/python -m pytest -q tests/test_crash_recovery_at_least_once.py
  ```

  **Result: 1 passed.**

- Existing focused suites plus the new repro:

  ```bash
  .venv/bin/python -m pytest -q \
    tests/test_crash_recovery_at_least_once.py \
    tests/test_persistence_crash_consistency.py \
    tests/test_task_lifecycle_fencing.py \
    tests/test_recovery_fencing.py
  ```

  **Result: 33 passed.** Run on Linux in this sandbox, against the current branch/commit listed above plus this test-only change. No GitHub workflow run was checked; this report makes no CI claim.
