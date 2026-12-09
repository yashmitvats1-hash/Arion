# Agent 3 S1-A runtime evidence update

**Issue:** #92, Agent 3 fixed tasks 1–10.  
**Source SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged).  
**Branch:** `arena/8c77ac1d-arion`; report-only.  
**Evidence types:** SOURCE and LOCAL. Local results are not CI. No source, test, schema, or frozen-ref changes.  
**Environment:** CPython 3.11.2; pytest 9.2.0; editable install from this checkout in `.venv`; Linux sandbox. Focused test command/runtime and results below.

## Task 1 — Entry paths to durable state (SOURCE)

- CLI `run`: `arion/interfaces/cli.py::main` builds an engine then `_dispatch_command`; `run` calls `submit_goal` → `run_goal` → `_run_goal_owned`, prints goal and latest-task state; `finally` calls `engine.shutdown()`. Goal completion/active/blocked state is not the same call path as a one-shot task.
- CLI `resume`: `_dispatch_command` calls `run_task(task_id)` → acquires a goal-run lease → `_run_task_owned`; this resumes an existing task, with task row terminality checked before restoring a checkpoint. It prints task status and the CLI branch does not set a nonzero exit on failed task.
- Programmatic short path: `execute_goal(description)` does `submit_goal` → `create_task` → `run_task`, returns the persisted `Task`. This is not equivalent to CLI `run`'s long-horizon `run_goal` loop.
- Programmatic long path: `run_goal(goal_id)` claims/releases goal-run ownership around `_run_goal_owned`; that loop can re-evaluate/replan across cycles. `run_task` and `run_goal` have different completion/report contracts. `arion/interfaces/cli.py` also has the separate `goals run` management command path.
- Source: `arion/interfaces/cli.py` lines 352–402; `arion/orchestration/engine.py` methods `submit_goal` (1664), `create_task` (1675), `execute_goal` (1682), `run_goal` (1691), `_run_goal_owned` (1709), `run_task` (2812), `_run_task_owned` (2827). Line numbers refer to inspected SHA.

## Task 2 — `filesystem.read` pipeline (SOURCE)

`_run_goal_owned` obtains/evaluates goal work and creates or resumes its task; `_run_task_owned` claims/resumes task state and dispatches ready steps. `_run_step_worker` checks goal ownership, latest-plan currency and pause/terminal gates; `_execute_step` resolves capability and `ActionSpec`, normalizes verification, builds authorization request from declared metadata, emits permission decision, denies or pauses for approval as appropriate, then invokes `_execute_with_retries`. That path calls the capability, records observation/result, applies verification and updates step result. Worker `finally` persists task state before terminal durable scheduler work status. Task storage/checkpoint records are not interchangeable: comments identify the task row as terminal authority and checkpoints as recovery snapshots. Exact read implementation and verifier call lines can be located by symbols `_execute_with_retries`, `_verify`, `_run_step_worker`, `_execute_step`; see `arion/orchestration/engine.py` and `arion/capabilities/filesystem.py`.

**Caveat:** this is a code-path trace, not a successful independent run of every event/persistence boundary. Focused tests were run (below); they do not establish full end-to-end coverage.

## Task 3 — write/append, approval, mutation lock and recovery

**Partially traced (SOURCE); end-to-end approved and deny controls NOT RUN.** `_execute_step` computes policy decision before execution; `REQUIRE_APPROVAL` routes through `_handle_approval` and returns without dispatch while pending. When authorized, mutation dispatch revalidates authorization, uses the mutation lock coordination path and runs the capability; non-retry-safe uncertain mutation outcomes can create durable recovery records through `_record_recovery_required` / `_fence_task_on_open_recovery`. References: `engine.py` `_handle_approval` (4414), `_revalidate_before_mutation` (1286), `_acquire_mutation_lock` (924), `_record_recovery_required` (413), `_has_open_recovery` (313); `arion/state/approvals.py`, `locks.py`, `recovery.py`; tests `test_write_execution.py`, `test_append_execution.py`, `test_approval_queue.py`, `test_mutation_lock_engine.py`, `test_recovery_fencing.py`. The task asks for disposable write/append with approved and denied controls; this has not been represented as a separate local execution result here and is NOT claimed complete.

## Task 4 — independent J3/J4 count and rename checks (LOCAL)

Replayed the two exact prompts from Agent 9's PR #85 evidence using separate disposable DB files in `/tmp`; cwd was the inspected checkout, whose README was only read. Commands:

```sh
.venv/bin/python -m arion.interfaces.cli --db /tmp/agent3-j3.db run 'count the lines in README.md'
.venv/bin/python -m arion.interfaces.cli --db /tmp/agent3-j4.db run 'rename README.md to ARCHIVE.md'
```

Both exited **0**. J3 output: goal `goal_74ef174b0d24`, `COMPLETED`; task `task_8b1f24e63abb`, `COMPLETED`; sole step `filesystem.read/read`; no line count was produced. J4 output: goal `goal_a6c74891b230`, `COMPLETED`; task `task_b8ecb825b747`, `COMPLETED`; sole step `filesystem.read/read`. External filesystem oracle after both: `README.md` exists; `ARCHIVE.md` does not exist. This independently reproduces false success on this SHA. These are local runs, not CI. No test result is pooled with them.

## Task 5 — completion fields and potential divergence (SOURCE)

- Step outcome: step status/result/verification data are held on `PlanStep` within task serialization; verification is action-policy based (`_normalize_step_verification`, `_execute_with_retries` / verifier path). A step status is not itself proof of goal postcondition.
- Task outcome: `Task.status` is persisted in the task row; `_run_task_owned` refuses to restore a checkpoint over a terminal task row. `_complete_task_shared` coordinates task terminalization and durable scheduler ordering.
- Plan authority: task `plan_version` and immutable goal plan history are checked by `_task_matches_latest_plan`, `_task_implements_latest_plan`, and superseded-plan fencing.
- Goal outcome: `GoalManager`'s persisted goal status, blockers and progress/evaluation are used by `_run_goal_owned`; it may return active/blocked while a latest task is failed or awaiting approval. `run_goal`'s goal return and `run_task`'s task return are distinct observables.
- CLI observable: `run` returns 1 only when goal status is exactly `failed`; a task can be FAILED while its goal remains ACTIVE, resulting in process exit 0. This specific mismatch is also reported by Agent 9's J5 transcript; J3/J4 independently show completed goal/task labels without goal satisfaction.
- Authority evidence: `engine.py` `_terminal_goal_status`, `_complete_task_shared`, `_task_matches_latest_plan`, `_task_implements_latest_plan`; `arion/state/models.py`; goal manager in `arion/cognition/goal_manager.py`. Exact authoritative transaction semantics should be confirmed with Agent 4; no claim about power-loss durability.

## Task 6 — five replay triggers (reported, not reproduced here)

Issue #79 reports completed, verified external effects re-dispatched after later execution failure, verification failure, policy denial, approval denial, and approval expiry, with external count 1→2 in each. I did not reproduce the five trigger matrix in this update. Distinction: `retry_safe`/`idempotent` declarations govern whether an unsuccessful attempt can safely be retried; they do not establish that a previous attempt completed and was verified. A durable step/task success flag can fence task resume, but a replan creates a new plan/task lineage; the critical question is whether a verified effect receipt is carried/validated for the legitimate descendant without suppressing a new semantically distinct action. Exact effect identity and receipt semantics remain **INCONCLUSIVE** pending counterexample matrix and storage review. Relevant sources: `engine.py` `_run_goal_owned`, `_run_task_owned`, `_execute_with_retries`, recovery functions; ADR-010, ADR-020, ADR-060; Issue #79 replay findings.

## Task 7 — approval lifecycle (SOURCE; no synthetic transition run)

Approval is requested at the authorization seam when policy returns `REQUIRE_APPROVAL`; `resolve_approval` / `resolve_approval_request` resolve legacy task mirrors or durable approval requests. Approval request/payload identity and consistency paths include `_approval_request_is_expired`, `_queue_request_from_auth`, `_mirror_from_request`, `_apply_approval_status`, `_after_approval_commit`, `_reconcile_decided_request`, plus `arion/state/approvals.py`. Task pause is `AWAITING_APPROVAL`; CLI exposes `approvals list|show|approve|deny`, and a resumed task should continue the exact pending step after decision. Issue #79 identifies TTL/cancellation distinctions as still open. I have not independently run altered payload, expired, cancellation, approve/deny and unchanged-approved controls here; those acceptance results are NOT RUN. Relevant tests: `test_approval_expiry.py`, `test_atomic_approval.py`, `test_approval_compatibility_fencing.py`, `test_goal_approval.py`, `test_approval_queue.py`.

## Task 8 — coordination layers (SOURCE)

| Mechanism | Scope/race addressed | Evidence pointers |
|---|---|---|
| `StepScheduler` | In-process worker queue/concurrency and shutdown; does not itself persist work ownership | `arion/orchestration/scheduler.py`; ADR-024; `test_scheduler_registry.py` |
| Durable scheduler work registry | Cross-process queued/claimed work, worker leases/heartbeat and stale reclaim | engine `scheduler_registry` wiring, `_run_step_worker`, `_start_scheduler_heartbeat`; ADR-026; `test_multi_process_scheduler.py`, `test_scheduler_restart.py` |
| Goal-run lease | One owner advancing a goal/task lifecycle; fencing stale goal runner | `_acquire_goal_run_lease`, `_goal_run_lease_current`; ADR-045/052; `test_goal_run_lease.py`, `test_goal_run_ownership_fencing.py` |
| Mutation lock + waiters | Serialize side effects on resource identity, bounded/fair waiting, uncertainty recovery | `_acquire_mutation_lock`, `_persist_lock_wait`; ADR-021–023/039; `test_mutation_lock_engine.py`, `test_lock_waiter_queue.py` |
| Recovery registry | Preserve unresolved mutation uncertainty and prevent re-dispatch until explicit acknowledgement | `_record_recovery_required`, `_fence_task_on_open_recovery`; ADR-020/043; `test_recovery_fencing.py`, `test_atomic_recovery_acknowledgement.py` |

These have overlapping task/goal coordination but appear to protect distinct lifetimes (goal ownership vs work-item ownership vs resource exclusion vs side-effect uncertainty). Redundancy is **not demonstrated**. Agent 4 should validate persistence ownership and Agent 2 call paths; no consolidation recommendation yet.

## Task 9 — errors/observations and false success (SOURCE + LOCAL evidence)

`_execute_step` handles missing capability/action and DENY as failed step; approval pending pauses; otherwise `_execute_with_retries` receives capability result/error and verification policy. Events and task errors are emitted/persisted around these transitions. Issue #79 reports HTTP error URL data leakage across durable sinks; test `test_sensitive_error_boundary.py` is relevant, but no sink-scan rerun performed here. J3/J4 are direct false-success examples: shape-valid `filesystem.read` output passed verification while not satisfying count/rename intent. HTTP non-success and malformed observation routes were not separately executed here. No evidence that all exception paths are sanitized; classify that question **reported blocker / not independently retested**.

## Task 10 — preliminary mechanism disposition

1. Goal-run lease: **KEEP** pending race-window proof; protects whole-goal advancement.
2. Durable scheduler work lease: **KEEP** pending Agent 4/2 map; protects claimed work across process boundaries.
3. In-process `StepScheduler`: **KEEP** pending distinct consumer/scope validation; governs local worker dispatch.
4. Mutation lock: **KEEP**; independent external-effect serialization safety boundary.
5. Recovery registry: **KEEP**; represents unresolved effect uncertainty, not retry declaration.
6. Retry declaration metadata: **KEEP** but insufficient as completed-effect receipt; semantics require #79 resolution.
7. Task checkpoints: **KEEP** as recovery snapshots; terminal task row remains authoritative per engine comments/ADR-040.
8. Goal progress/evaluation cache or snapshot fields: **UNRESOLVED**; compare against persisted tasks and independent postcondition before any consolidation.
9. Verification policy/result fields: **KEEP** as separate attempt-correlated evidence; J3/J4 demonstrate policy/prompt alignment is not currently sufficient to establish user goal completion.
10. Approval request plus task mirror: **UNRESOLVED**; test atomic/compatibility fencing and durable consistency before proposing consolidation.

No REMOVE decision; no production change authorized.

## Local focused tests

Command:

```sh
.venv/bin/python -m pytest -q tests/test_verification_authority.py tests/test_verification_engine_authority.py tests/test_goal_transition_invariant.py tests/test_latest_plan_completion_authority.py tests/test_task_lifecycle_fencing.py tests/test_semantics.py
```

Environment: CPython 3.11.2, pytest 9.2.0, editable install, inspected checkout at source SHA above. Exit 0; runtime approximately 2 seconds; pytest output showed 56 passing dots, no failure/error/skip/xfail markers. `--collect-only -q` per-file counts: `test_task_lifecycle_fencing.py` 11, `test_verification_authority.py` 17, `test_verification_engine_authority.py` 8; total collection also includes three other files (exact aggregate: 56). **LOCAL only, not CI.** The tests passed on the same source SHA, not evidence that defects from #79 are resolved; J3/J4 defect reproductions remain positive counterexamples.

## Remaining blockers / scope

Tasks 3, 6, 7 and 9 are only partially source-traced and need separate disposable action/approval/replay/error probes with external controls. Task 4 is completed with independent local reproduction. Tasks 1, 2, 5, 8 and 10 have source-level maps, with persistence/ownership cross-check dependency on Agent 4 and structural call graph dependency on Agent 2. No tests from separate SHAs were combined; no CI was claimed.
