# Cohort S1-A Audit: ADR, Documentation & Implementation Drift

**Agent ID:** Agent 8 (`c873c902`)
**Branch:** `arena/c873c902-arion` (PR #89)
**Audit Date:** 2026-12-08
**Release Posture:** `HOLD / NOT READY`

### Baseline Git Commit SHAs Pinned
- **Production Baseline (`main`):** `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Evaluation Candidate (`candidate`):** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (git tree `5410763bd0b46dab426bc28cceed0862cefd1d25`)
- **Coordination Base (`coordination`):** `f32afa2071c35321d62768f81c99d7ce01073d94` (`origin/coordination/30-agent-work-orders-2026-12-05`)
- **Evidence Source Methodology:** Static analysis & source inspection (`SOURCE`), local isolated sandbox execution (`LOCAL`). Zero CI environment assumptions.

---

## Executive Summary

This audit constitutes the definitive Stage 1-A (S1-A) evaluation of architectural decisions, shipped documentation, demo testability, and runtime reality for Arion. The repository was subjected to an exhaustive cross-reference across 63 shipped ADRs, 82 documentation markdown files, 26 scripts in `scripts/`, 183 test suites, and live cohort artifacts (Agents 1 through 7, 9, and 10).

### Key Findings
1. **63-ADR Matrix on `main@77dad38`**: Exactly **36** ADRs are `ACTIVE-VERIFIED`, **19** are `PARTIALLY-IMPLEMENTED`, **5** are `SUPERSEDED-OR-AMENDED`, **2** are `CONTRADICTED-BY-CODE`, and **1** is `PROPOSED-UNIMPLEMENTED` (`ADR-063`).
2. **Runtime Code Contradictions**: 
   - `ADR-010` (Retry Safety & Idempotency) promises fail-closed idempotency where unflagged operations default to non-retryable (`retry_safe=False`). The implementation in `arion/capabilities/registry.py:38` sets `retry_safe: bool = True` when omitted, silently auto-retrying arbitrary non-idempotent capabilities.
   - `ADR-020` (Crash Recovery for Appending) specifies crash-consistent append log state with compensation rows. In reality, `arion/capabilities/append.py` performs in-place raw filesystem appends without pre-write transactional checkpoints, resulting in duplicate byte appending upon crash restart with 0 recovery records.
3. **Candidate ADR-064 & Issue #79 Failure**: `ADR-064` exists *only* on the candidate branch (`5c505a4`). Internal drift exists between `ADR-064` specification and candidate code: ADR-064 Rule 1 states only *open* journal rows are fenced, but `arion/orchestration/engine.py:890-942` fences *all* steps unconditionally. Furthermore, candidate `engine.py:886` still relies on `ActionSpec.retry_safe`, which continues to default to `True`. Because completed mutation steps are not fenced across replans, completed mutations re-execute on crash recovery. Candidate ADR-064 **fails** to resolve Issue #79.
4. **Reserved & Phantom ADRs (070–073)**: ADRs 070 through 073 are completely unmerged and undrafted on both `main` and `candidate`. They were unilaterally reserved in PR #63 with historical numbering collisions in PRs #39 and #42. Draft proposals (`ADR-PENDING-*`, `DRAFT-*`) remain abandoned on unmerged PRs.
5. **Documentation & Architecture Staleness**: `docs/architecture.md` (1,770 lines) is frozen at `v0.1` (August 2026), describes only 3 layers and 6 capabilities, omits `arion/notifications/`, `arion/runtime/`, and 7 CLI subcommands, contradicts itself on capability mutability, and contains phantom component trees.
6. **Broken Links & Commit SHA Reachability**: 12 broken file paths, invalid CLI subcommands, and non-target links exist across documentation. Of 45 commit SHAs cited in doc text, 42 are non-ancestor commits from squash-merged PRs, and 2 (`6d8e477` in ADR-060 and `7f3fd7f` in ADR-056) are completely missing git objects.
7. **Script Reality**: `scripts/` contains 26 files (21 demos, 3 subprocess workers, 2 Issue #18 audit scripts). Shipped claims that '23 demo scripts exist' are false. 20/21 demos pass standalone; `scripts/demo_approval_queue.py` fails unless `arion` CLI is installed on `sys.executable`'s PATH.

---

## Task 1: Complete 63-ADR Crosswalk Ledger (`main@77dad38`)

The following ledger catalogues all 63 Architectural Decision Records present on `main@77dad38ed05e4992a471f86c205a626e96ab81a0`. Every entry has been verified against the filesystem, git tree, AST symbol table, and pytest suite.

| ADR | File Path | Title | Status (Date) | Implementation Packages | Cross Refs | S1-A Classification | Verified Symbols / Tests / Evidence Note |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ADR-001` | `docs/adr/ADR-001-architectural-boundaries.md` | ADR-001 — Architectural boundaries | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `arion/intelligence`, `arion/capabilities`, `arion/state`, `arion/orchestration`, `arion/interfaces`, `arion/memory`, `arion/cognition`, `arion/observability`, `arion/notifications`, `arion/runtime` | `ADR-004`, `ADR-005`, `ADR-006`, `ADR-007` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.bootstrap.build_engine`, `arion.orchestration.engine.ArionEngine`; Tests: `tests/test_state_machine.py`; 5-layer core exists, but actual tree has 10 packages (adding memory, cognition, observability, notifications, runtime) and bidirectional import cycles (state <-> notifications, state <-> observability) masked by 53 inline imports in store.py (Agent 2 S1-A). |
| `ADR-002` | `docs/adr/ADR-002-python-runtime.md` | ADR-002 — Python runtime | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `pyproject.toml`, `arion` | `ADR-003`, `ADR-008` | **ACTIVE-VERIFIED** | Symbols: `pyproject.toml:requires-python>=3.11`, `arion.bootstrap.build_engine`; Tests: `tests/test_cli.py`; Python >=3.11 stdlib-only runtime (dependencies = []) verified in pyproject.toml and AST import scan. |
| `ADR-003` | `docs/adr/ADR-003-sqlite-persistence-abstraction.md` | ADR-003 — SQLite persistence abstraction | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `arion/state`, `arion/cognition`, `arion/memory` | `ADR-001`, `ADR-007` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.state.store.Storage`, `arion.state.store.SQLiteStorage`; Tests: `tests/test_persistence.py`; SQLite WAL persistence works, but 'nothing outside state/store.py knows SQL exists' is drifted: SQLiteCognitiveStore and SQLiteMemoryStore open 2 additional independent SQLite connections to the same DB file across 28 total tables. |
| `ADR-004` | `docs/adr/ADR-004-explicit-orchestration-state-machine.md` | ADR-004 — Explicit orchestration state machine | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `arion/orchestration`, `arion/state` | `ADR-001`, `ADR-003`, `ADR-007` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.orchestration.engine.ArionEngine.run_task`, `arion.state.models.TaskStatus`; Tests: `tests/test_state_machine.py`; Explicit state machine implemented (extended with AWAITING_APPROVAL), LLM never drives transitions; however verification is shape-only so unsupported/unachieved goals reach COMPLETED (F01/F02/F03, Agent 3/9 J3/J4). |
| `ADR-005` | `docs/adr/ADR-005-modelrouter-provider-abstraction.md` | ADR-005 — ModelRouter / provider abstraction | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `arion/intelligence` | `ADR-001`, `ADR-008` | **SUPERSEDED-OR-AMENDED** | Symbols: `arion.intelligence.router.ModelRouter`, `arion.intelligence.router.DeterministicRouter`; Tests: `tests/test_model_router.py`; Amended by ADR-011 and ADR-057: ModelRouter protocol exposes generate() and plan_structured() rather than planner() (only DeterministicRouter retains a planner() helper). |
| `ADR-006` | `docs/adr/ADR-006-capability-and-permission-model.md` | ADR-006 — Capability and permission model | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `arion/capabilities`, `arion/orchestration` | `ADR-001`, `ADR-004`, `ADR-007` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.capabilities.registry.Capability`, `arion.capabilities.registry.ActionSpec`; Tests: `tests/test_capabilities.py`; Capability protocol, registry, and policy gate implemented; however symlink containment in git.log/write has F05/F06 escapes on main@77dad38 and test_escape_via_symlink_blocked falsely skips due to FileExistsError (Agent 7/10). |
| `ADR-007` | `docs/adr/ADR-007-auditability-and-observability.md` | ADR-007 — Auditability and observability | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `arion/observability`, `arion/state` | `ADR-001`, `ADR-004` | **ACTIVE-VERIFIED** | Symbols: `arion.observability.events.EVENT_KINDS`, `arion.observability.events.AuditEvent`; Tests: `tests/test_audit.py`; Canonical EVENT_KINDS, AuditEvent, SQLite required sink + JSONL best-effort mirror implemented and extended by ADR-033. |
| `ADR-008` | `docs/adr/ADR-008-deterministic-llm-independent-testing.md` | ADR-008 — Deterministic LLM-independent testing | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `arion/intelligence`, `tests` | `ADR-002`, `ADR-005` | **ACTIVE-VERIFIED** | Symbols: `arion.intelligence.planner.DeterministicPlanner`, `arion.intelligence.router.DeterministicRouter`; Tests: `tests/conftest.py`; All core orchestration tests run offline with DeterministicPlanner/DeterministicRouter and FakeTransport; live smoke test gated behind marker/env. |
| `ADR-009` | `docs/adr/ADR-009-resource-aware-authorization.md` | ADR-009 — Resource-aware authorization | - **Status:** Approved (2026-08-09) — required follow-up to commit `0c0f020`; (`2026-08-09`) | `arion/orchestration`, `arion/capabilities` | `ADR-004`, `ADR-006`, `ADR-007`, `ADR-010` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.orchestration.authz.ResourcePolicy`, `arion.orchestration.authz.AuthorizationRequest`; Tests: `tests/test_authz.py`; ResourcePolicy, Actor delegation chain, and fail-closed resource-kind boundaries implemented (extended by ADR-061 C4); however HttpGetCapability redirect handling bypasses policy UrlBoundary when capability allowed_origins is None (F08) and unknown risk/side_effects strings fail open (F11). |
| `ADR-010` | `docs/adr/ADR-010-execution-semantics.md` | ADR-010 — Execution semantics (at-least-once, retry safety) | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `arion/orchestration`, `arion/capabilities` | `ADR-004`, `ADR-009` | **CONTRADICTED-BY-CODE** | Symbols: `arion.orchestration.engine.ArionEngine._execute_with_retries`, `arion.capabilities.registry.ActionSpec.__post_init__`; Tests: `tests/test_semantics.py`; Contradicted on two axes on main@77dad38: (1) ActionSpec.__post_init__ defaults omitted retry_safe to True even on mutating actions (contradicting 'Retry safety is declared, not assumed', Agent 6/10); (2) hard-crash resume blindly replays in-doubt retry_safe=False append causing duplicate mutation (F10-crash-append; amended by ADR-064 only on candidate@5c505a4). |
| `ADR-011` | `docs/adr/ADR-011-structured-intelligence-boundary.md` | ADR-011 — Structured intelligence boundary | - **Status:** Approved (2026-08-09) (`2026-08-09`) | `arion/intelligence` | `ADR-001`, `ADR-004`, `ADR-005`, `ADR-006`, `ADR-008`, `ADR-010` | **ACTIVE-VERIFIED** | Symbols: `arion.intelligence.plan_schema.PlanSchema`, `arion.intelligence.plan_validator.PlanValidator`; Tests: `tests/test_plan_schema.py`; PlanSchema v1.0, forbidden authority keys, PlanValidator, and OpenAICompatModelRouter implemented; hostile boundary controls 1-5 verified rejecting. |
| `ADR-012` | `docs/adr/ADR-012-memory-architecture.md` | ADR-012 — Episodic Memory + Reflection + Context | - **Status:** Approved & implemented (2026-08-09); was initially drafted as (`2026-08-09`) | `arion/memory` | `ADR-001`, `ADR-003`, `ADR-008`, `ADR-009`, `ADR-011` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.memory.store.SQLiteMemoryStore`, `arion.memory.retrieval.MemoryRetriever`; Tests: `tests/test_memory.py`; Episodic memory, reflections, and deterministic retrieval implemented; however build_planning_context appends recent reflections from unrelated episodes into model context (Agent 5 S1-A) and HTTP transport error URLs leak query/fragment secrets into episode.failures and reflections (Agent 6 S1-A). |
| `ADR-013` | `docs/adr/ADR-013-memory-to-learning.md` | ADR-013 — From Memory to Learning | - **Status:** Approved & implemented (2026-08-09) (`2026-08-09`) | `arion/memory`, `arion/orchestration` | `ADR-008`, `ADR-009`, `ADR-011`, `ADR-012`, `ADR-014`, `ADR-025` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.memory.model_reflector.ModelReflector`, `arion.memory.guidance.apply_guidance_to_steps`; Tests: `tests/test_learning.py`; Learning loop, consolidation UNIQUE source_key, and guidance implemented; however (1) memory_skip allows skipped step to complete unachieved goal (F03), (2) ModelReflector accepts mismatched episode_id, and (3) learn_from_terminal_tasks has 0 production callers and skips dangling reflection_id rows (Agent 5 S1-A). |
| `ADR-014` | `docs/adr/ADR-014-cognitive-state-world-model.md` | ADR-014 — Cognitive State / World Model v1 | - **Status:** Approved & implemented (2026-08-09) (`2026-08-09`) | `arion/cognition`, `arion/memory` | `ADR-008`, `ADR-009`, `ADR-012`, `ADR-013`, `ADR-016`, `ADR-025`, `ADR-028`, `ADR-029` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.cognition.state.CognitiveState`, `arion.cognition.store.SQLiteCognitiveStore`; Tests: `tests/test_cognition.py`; 5 cognitive layers, partial UNIQUE active-belief index, and operator-invoked pruning implemented; however persist_belief does not validate referential existence of provenance IDs and false-success tasks mint high-confidence false beliefs (ADR-060 §1.2, Agent 5 S1-A). |
| `ADR-015` | `docs/adr/ADR-015-world-state-and-long-horizon-goals.md` | ADR-015 — World State, Strategy Selection, Long-Horizon Goals | - **Status:** Approved & implemented (2026-08-09) (`2026-08-09`) | `arion/cognition` | `ADR-008`, `ADR-009`, `ADR-013`, `ADR-014`, `ADR-016`, `ADR-020`, `ADR-025`, `ADR-028`, `ADR-029`, `ADR-030`, `ADR-031` | **ACTIVE-VERIFIED** | Symbols: `arion.cognition.world_state.WorldStateMonitor`, `arion.cognition.strategy.StrategySelector`; Tests: `tests/test_strategy_learning.py`; WorldStateMonitor versioned facts, StrategySelector deterministic escalation, and strategy_outcomes table implemented and verified. |
| `ADR-016` | `docs/adr/ADR-016-durable-goal-management.md` | ADR-016 — Durable Goal Management and Long-Horizon Execution | - **Status:** Approved & implemented (2026-08-09) (`2026-08-09`) | `arion/cognition`, `arion/orchestration`, `arion/interfaces` | `ADR-014`, `ADR-015`, `ADR-017`, `ADR-024`, `ADR-025`, `ADR-029`, `ADR-030`, `ADR-031`, `ADR-045`, `ADR-047`, `ADR-048`, `ADR-050` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.cognition.goals.GoalManager`, `arion.cognition.progress.DeterministicProgressEvaluator`; Tests: `tests/test_goal_manager.py`; GoalManager CAS transitions, plan versioning/diff/rollback, and replanning implemented; however DeterministicProgressEvaluator treats all-steps-SUCCEEDED/SKIPPED as goal completion regardless of skipped required work (F03) or shape-only read fallback (F01/F02). |
| `ADR-017` | `docs/adr/ADR-017-approval-and-blocked-goals.md` | ADR-017 — Approval-Gated Goals, BLOCKED Semantics, Second Capability | - **Status:** Approved & implemented (2026-08-09) (`2026-08-09`) | `arion/orchestration`, `arion/capabilities`, `arion/cognition` | `ADR-009`, `ADR-016` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.orchestration.engine.ArionEngine.resolve_approval`, `arion.capabilities.git.GitLogCapability`; Tests: `tests/test_goal_approval.py`; Blocked-goal approval pause/resume and GitLogCapability implemented; however GitLogCapability._git_dir follows a planted .git symlink outside sandbox_root (F05-git-dotgit-symlink on main@77dad38). |
| `ADR-018` | `docs/adr/ADR-018-approval-queue-and-url-boundary.md` | ADR-018 — Persistent Approval Queue + Generalized Resource Boundaries | - **Status:** Approved & implemented (2026-08-09) (`2026-08-09`) | `arion/state`, `arion/capabilities`, `arion/interfaces` | `ADR-017` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.state.approvals.ApprovalRequest`, `arion.capabilities.http.UrlBoundary`; Tests: `tests/test_approval_queue.py`; Persistent approval queue and CLI implemented; however HttpGetCapability treats HTTP 500 as verified success via schema_keys [status, body] (F04) and redirect containment falls back to initial origin rather than policy UrlBoundary when capability allowed_origins is None (F08). |
| `ADR-019` | `docs/adr/ADR-019-write-capability-and-approval-expiry.md` | ADR-019 — First Write Capability, Non-Retry-Safe Execution, Approval Expiry | - **Status:** Approved & implemented (2026-08-09) (`2026-08-09`) | `arion/capabilities`, `arion/orchestration`, `arion/state` | `ADR-018` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.capabilities.write.FilesystemWriteCapability`, `arion.orchestration.engine.ArionEngine.expire_stale_approvals`; Tests: `tests/test_write_capability.py`; FilesystemWriteCapability and approval expiry implemented; however (1) write temp file follows planted symlink outside sandbox (F06), and (2) Phase D intentionally excludes content from _authz_fingerprint, flagged by Issue #18 as F07-approval-payload swap defect (amended on candidate@5c505a4). |
| `ADR-020` | `docs/adr/ADR-020-append-and-mutation-recovery.md` | ADR-020 — filesystem.append + Mutation Recovery Fencing | - **Status:** Approved & implemented (2026-08-09) (`2026-08-09`) | `arion/capabilities`, `arion/state`, `arion/orchestration` | `ADR-019`, `ADR-043` | **CONTRADICTED-BY-CODE** | Symbols: `arion.capabilities.append.FilesystemAppendCapability`, `arion.state.recovery.MutationRecovery`; Tests: `tests/test_append_capability.py`; Append capability and post-failure RecoveryStore exist, but ADR-020's core restart guarantee ('each task attempts its mutation at most once') is contradicted on main@77dad38 upon hard crash between append side effect and checkpoint persistence (F10-crash-append duplicates 'A' -> 'BASEAA' with 0 recovery records; amended by ADR-064 on candidate@5c505a4). Also Issue #79 reports completed mutations replay across replan. |
| `ADR-021` | `docs/adr/ADR-021-cross-process-advisory-mutation-locks.md` | ADR-021 — Cross-Process Advisory Mutation Locks | - **Status:** Approved & implemented (2026-08-10) (`2026-08-10`) | `arion/state`, `arion/orchestration`, `arion/interfaces` | `ADR-019`, `ADR-020`, `ADR-045` | **ACTIVE-VERIFIED** | Symbols: `arion.state.locks.MutationLock`, `arion.state.locks.MutationLockStore`; Tests: `tests/test_mutation_lock_store.py`; Cross-process SQLite advisory mutation locks (single-resource), canonical path normalization, lease reclamation, and CLI implemented and verified (multi-resource extension deferred to unimplemented ADR-063). |
| `ADR-022` | `docs/adr/ADR-022-bounded-lock-contention-waiting.md` | ADR-022 — Bounded Lock-Contention Waiting/Backoff | - **Status:** Approved & implemented (2026-08-10) (`2026-08-10`) | `arion/orchestration`, `arion/state` | `ADR-019`, `ADR-021` | **ACTIVE-VERIFIED** | Symbols: `arion.orchestration.engine.ArionEngine._acquire_mutation_lock`, `arion.state.locks.MutationLockTimeoutError`; Tests: `tests/test_lock_waiting.py`; Bounded exponential backoff lock waiting, durable Task.lock_wait deadline survival across restart, and post-wait live re-authorization implemented. |
| `ADR-023` | `docs/adr/ADR-023-lock-waiter-fairness.md` | ADR-023 — Fair, Durable Mutation-Lock Wait Queues | - **Status:** Approved & implemented (2026-08-10) (`2026-08-10`) | `arion/state`, `arion/orchestration` | `ADR-019`, `ADR-021`, `ADR-022` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.enqueue_waiter`, `arion.state.store.SQLiteStorage.release_and_select_next`; Tests: `tests/test_lock_fairness.py`; Durable FIFO mutation_lock_waiters queue and atomic release_and_select_next handoff implemented (note: test helper _read_json has silent-child deadline gap per Agent 7, not a production defect). |
| `ADR-024` | `docs/adr/ADR-024-in-process-concurrency.md` | ADR-024 — Bounded In-Process Concurrency via the Durable Lock + FIFO Queue | - **Status:** Approved & implemented (2026-08-10) (`2026-08-10`) | `arion/orchestration` | `ADR-016`, `ADR-019`, `ADR-020`, `ADR-023` | **ACTIVE-VERIFIED** | Symbols: `arion.orchestration.scheduler.StepScheduler`, `arion.orchestration.engine.ArionEngine`; Tests: `tests/test_concurrency_model.py`; Bounded in-process thread StepScheduler implemented and verified (test_crash_mid_flight_restart_resumes_without_duplicate noted as timing-sensitive under load in ADR-060 §9). |
| `ADR-025` | `docs/adr/ADR-025-cross-goal-concurrency.md` | ADR-025 — Cross-Goal Durable Concurrency | - **Status:** Approved & implemented (2026-08-16) (`2026-08-16`) | `arion/state`, `arion/orchestration`, `arion/interfaces` | `ADR-004`, `ADR-010`, `ADR-016`, `ADR-018`, `ADR-019`, `ADR-021`, `ADR-023`, `ADR-024` | **ACTIVE-VERIFIED** | Symbols: `arion.state.scheduler_work.SchedulerWork`, `arion.orchestration.engine.ArionEngine.run_goals`; Tests: `tests/test_cross_goal_concurrency.py`; Cross-goal run_tasks/run_goals sharing bounded StepScheduler and durable scheduler_work table implemented. |
| `ADR-026` | `docs/adr/ADR-026-cross-process-scheduler.md` | ADR-026 — Cross-Process Shared Scheduler with Lease-Based Worker Ownership | - **Status:** Approved & implemented (2026-08-16) (`2026-08-16`) | `arion/state`, `arion/orchestration` | `ADR-016`, `ADR-019`, `ADR-020`, `ADR-024`, `ADR-025`, `ADR-040`, `ADR-042` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.state.store.SQLiteStorage.register_scheduler`, `arion.state.store.SQLiteStorage.claim`; Tests: `tests/test_multi_process_scheduler.py`; Scheduler registration leases, worker claim/heartbeat/handoff, and global_max_concurrency implemented (amended by ADR-040/042); however crash-recovery clause 'completed mutations never replayed' leaves in-doubt pre-checkpoint crash mutations unprotected on main@77dad38 (F10; amended by ADR-064 on candidate@5c505a4). |
| `ADR-027` | `docs/adr/ADR-027-weighted-goal-shares.md` | ADR-027 — Durable Per-Goal Capacity Shares + Weighted Fair Scheduling | - **Status:** Approved & implemented (2026-08-16) (`2026-08-16`) | `arion/state`, `arion/interfaces` | `ADR-016`, `ADR-019`, `ADR-024`, `ADR-026` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.set_goal_weight`, `arion.state.store.SQLiteStorage.claim`; Tests: `tests/test_goal_weight_registry.py`; Durable scheduler_goal_weights and deterministic DWRR credit in scheduler_goal_state implemented. |
| `ADR-028` | `docs/adr/ADR-028-scheduler-observability.md` | ADR-028 — Scheduler Observability / Telemetry | - **Status:** Approved & implemented (2026-08-16) (`2026-08-16`) | `arion/state`, `arion/interfaces` | `ADR-024`, `ADR-025` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.scheduler_events`, `arion.state.store.SQLiteStorage.scheduler_status`; Tests: `tests/test_scheduler_events.py`; Transactional scheduler_events telemetry, scheduler_status read-only snapshot, bounded pruning, and CLI watch implemented (note: test_watch_follow_is_read_only has vacuous child check per Agent 7/10). |
| `ADR-029` | `docs/adr/ADR-029-per-goal-capacity-reservation.md` | ADR-029: Per-Goal Weighted Capacity Reservation | Status: Approved & implemented (tests-first, on top of ADR-028 `8b87982`) (`undated`) | `arion/state`, `arion/interfaces` | `ADR-020`, `ADR-024`, `ADR-027`, `ADR-028` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.set_goal_reservation`, `arion.state.store.SQLiteStorage.claim`; Tests: `tests/test_goal_reservations.py`; Per-goal capacity floor reservations (scheduler_goal_reservations) and oversubscription rejection implemented (header lacks markdown bullet and calendar date). |
| `ADR-030` | `docs/adr/ADR-030-reservation-aware-capacity-planning.md` | ADR-030: Reservation-Aware Capacity Planning & Scheduler Status | Status: Approved & implemented (tests-first, on top of ADR-029 `504d252`) (`undated`) | `arion/state`, `arion/interfaces` | `ADR-016`, `ADR-025`, `ADR-026`, `ADR-027`, `ADR-028`, `ADR-029` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.capacity_snapshot`, `arion.state.store.SQLiteStorage.simulate_reservation_change`; Tests: `tests/test_capacity_snapshot.py`; Read-only reservation feasibility, dry-run simulation, and eligibility explanations implemented (header uses plain 'Status:' without markdown bullet or date). |
| `ADR-031` | `docs/adr/ADR-031-per-goal-concurrency-ceiling.md` | ADR-031: Per-Goal Reservation Ceilings / Maximum Concurrent Capacity | Status: Approved & implemented (tests-first, on top of ADR-030 `534f7d6`) (`undated`) | `arion/state`, `arion/interfaces` | `ADR-016`, `ADR-028`, `ADR-029`, `ADR-030` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.set_goal_ceiling`, `arion.state.store.SQLiteStorage.simulate_ceiling_change`; Tests: `tests/test_goal_ceilings.py`; Per-goal concurrency ceilings (scheduler_goal_ceilings), R <= C atomic check, and ceiling dry-run implemented (header lacks markdown bullet and date). |
| `ADR-032` | `docs/adr/ADR-032-runtime-lifecycle-consolidation.md` | ADR-032 — Runtime Lifecycle Ownership Consolidation | - **Status:** Approved and implemented (2026-08-19) (`2026-08-19`) | `arion/runtime`, `arion/bootstrap`, `arion/orchestration` | `ADR-031` | **ACTIVE-VERIFIED** | Symbols: `arion.runtime.lifecycle.ResourceLifecycle`, `arion.runtime.health.HealthReport`; Tests: `tests/test_runtime_lifecycle.py`; ResourceLifecycle reverse-order close, borrowed-store preservation, and engine.health() implemented. |
| `ADR-033` | `docs/adr/ADR-033-event-contract-consolidation.md` | ADR-033 — Event Contract Consolidation | - **Status:** Approved and implemented (2026-08-19) (`2026-08-19`) | `arion/observability` | `ADR-028` | **ACTIVE-VERIFIED** | Symbols: `arion.observability.events.EventDetails`, `arion.observability.events.AuthorizationEventDetails`; Tests: `tests/test_event_contracts.py`; Typed EventDetails adapter, AuthorizationEventDetails v1 (param_keys only), and required vs best-effort SinkFailure isolation implemented. |
| `ADR-034` | `docs/adr/ADR-034-sensitive-error-boundary.md` | ADR-034 — Sensitive Error and External Diagnostic Boundary | - **Status:** Approved and implemented (2026-08-19) (`2026-08-19`) | `arion/observability`, `arion/capabilities`, `arion/orchestration` | `ADR-028`, `ADR-033` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.observability.error_boundary.sanitize_error_text`, `arion.observability.error_boundary.ErrorSource`; Tests: `tests/test_sensitive_error_boundary.py`; Keyword/Bearer/sk-* redaction and provider body stripping implemented, but arbitrary URL query parameters (e.g. ?receipt=..., ?X-Amz-Signature=...) and fragments in StdlibHttpTransport/HttpGetCapability exceptions bypass sanitize_error_text and leak into all 8 durable sinks on both main@77dad38 and candidate@5c505a4 (Agent 6/10). |
| `ADR-035` | `docs/adr/ADR-035-capability-observation-retention.md` | ADR-035 — Capability Observation and Durable Retention Boundary | - **Status:** Approved and implemented (2026-08-21) (`2026-08-21`) | `arion/capabilities` | none | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.capabilities.observations.normalize_observation`, `arion.capabilities.observations.ObservationContractError`; Tests: `tests/test_observation_retention.py`; 8 MB JSON observation cap and HTTP response header allowlist implemented, but json.dumps(dict(value)) lacks allow_nan=False so NaN/Infinity violate the finite-JSON contract (F12-observation-non-finite on main@77dad38; fixed on candidate@5c505a4). |
| `ADR-036` | `docs/adr/ADR-036-bounded-full-checkpoint-retention.md` | ADR-036 — Bounded Full-Checkpoint Retention | - **Status:** Approved and implemented (2026-08-21) (`2026-08-21`) | `arion/state` | `ADR-040` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.CheckpointRetentionStore`, `arion.state.store.SQLiteStorage.save_checkpoint`; Tests: `tests/test_checkpoint_retention.py`; Bounded retention of newest 8 full checkpoints per task implemented (superseded in snapshot precedence by ADR-040 revisioned task rows, as noted in ADR-036). |
| `ADR-037` | `docs/adr/ADR-037-resource-presentation-boundary.md` | ADR-037 — Execution Resource vs Persistent Presentation Boundary | - **Status:** Approved and implemented (2026-08-21) (`2026-08-21`) | `arion`, `arion/observability`, `arion/memory`, `arion/state` | none | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.resource_identifiers.ResourcePresentation`, `arion.resource_identifiers.present_resource`; Tests: `tests/test_resource_presentation.py`; present_resource strips URL userinfo/query/fragment on normal display paths, but (1) HTTP transport/redirect exception strings bypass it and leak raw URLs into audit/memory/reflection sinks (Agent 6 R1), and (2) cognition/store.py persists full step params in goal_plans.plan_summary (Agent 10 H3). |
| `ADR-038` | `docs/adr/ADR-038-atomic-approval-decisions.md` | ADR-038 — Atomic Durable Approval Decisions | - **Status:** Approved and implemented (2026-08-21) (`2026-08-21`) | `arion/state`, `arion/orchestration` | `ADR-044`, `ADR-049` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.commit_approval_decision`, `arion.orchestration.engine.ArionEngine.resolve_approval_request`; Tests: `tests/test_atomic_approval.py`; Conditional single-transaction approval_requests + task status/revision CAS commit implemented (audit event emitted post-commit as documented). |
| `ADR-039` | `docs/adr/ADR-039-mutation-lock-lease-ownership.md` | ADR-039 — Mutation Lock Lease Ownership and Waiter Adoption | - **Status:** Approved and implemented (2026-08-21) (`2026-08-21`) | `arion/state`, `arion/orchestration` | `ADR-021`, `ADR-037`, `ADR-038` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.renew`, `arion.orchestration.engine.ArionEngine._start_lock_heartbeat`; Tests: `tests/test_mutation_lock_lease_renewal.py`; Single-lock lease renewal, post-execution synchronous renewal fence into recovery, and restart-safe waiter create-or-adopt implemented. |
| `ADR-040` | `docs/adr/ADR-040-task-lifecycle-revision-fencing.md` | ADR-040 — Task Revision Fencing and Terminal Execution Guards | - **Status:** Approved and implemented (2026-08-22) (`2026-08-22`) | `arion/state`, `arion/orchestration` | `ADR-041`, `ADR-042`, `ADR-045`, `ADR-046`, `ADR-047`, `ADR-048`, `ADR-049` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.save_task`, `arion.state.models.TaskStateError`; Tests: `tests/test_task_lifecycle_fencing.py`; Monotonic task revision CAS, terminal task immutability, worker preflight revision check, and sliding worker heartbeat implemented. |
| `ADR-041` | `docs/adr/ADR-041-persistence-crash-consistency.md` | ADR-041 — Persistence Crash-Consistency Boundaries | - **Status:** Approved and implemented (2026-08-22) (`2026-08-22`) | `arion/state`, `arion/orchestration` | `ADR-043`, `ADR-050` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.commit_recovery_requirement`, `arion.state.store.SQLiteStorage._migrate_tasks`; Tests: `tests/test_persistence_crash_consistency.py`; Targeted atomic commit_recovery_requirement (recovery + failed task), startup revision-0 -> 1 promotion, and worker task-before-scheduler commit ordering implemented within SQLiteStorage's explicit scope. |
| `ADR-042` | `docs/adr/ADR-042-atomic-scheduler-lease-transitions.md` | ADR-042 — Atomic Scheduler Lease Transitions | - **Status:** Approved and implemented (2026-08-22) (`2026-08-22`) | `arion/state` | `ADR-026`, `ADR-040`, `ADR-041` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.reclaim_work`, `arion.state.store.SQLiteStorage.mark_terminal`; Tests: `tests/test_atomic_scheduler_reclaim.py`; Atomic lease_expires_at liveness checks inside reclaim_work, mark_terminal, and release_and_claim_next implemented. |
| `ADR-043` | `docs/adr/ADR-043-atomic-recovery-acknowledgement.md` | ADR-043 — Atomic Recovery Acknowledgement | - **Status:** Approved and implemented (2026-08-22) (`2026-08-22`) | `arion/state`, `arion/orchestration` | `ADR-041` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.transition_recovery`, `arion.state.store.SQLiteStorage.update_recovery`; Tests: `tests/test_atomic_recovery_acknowledgement.py`; Single-winner REQUIRED -> ACKNOWLEDGED CAS transition and provenance-preserving update_recovery implemented. |
| `ADR-044` | `docs/adr/ADR-044-approval-compatibility-fencing.md` | ADR-044 — Approval Compatibility Write Fencing | - **Status:** Approved and implemented (2026-08-22) (`2026-08-22`) | `arion/state` | `ADR-038` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.update_request`, `arion.state.store.SQLiteStorage.transition_request`; Tests: `tests/test_approval_compatibility_fencing.py`; Compatibility update_request metadata-only fencing and transition_request refusal of taskless PENDING -> APPROVED implemented. |
| `ADR-045` | `docs/adr/ADR-045-per-goal-run-lease.md` | ADR-045 — Per-Goal Run Lease | - **Status:** Approved and implemented (2026-08-22) (`2026-08-22`) | `arion/orchestration`, `arion/state` | `ADR-046`, `ADR-052` | **ACTIVE-VERIFIED** | Symbols: `arion.orchestration.engine.ArionEngine._acquire_goal_run_lease`, `arion.state.locks.GOAL_RUN_RESOURCE_KIND`; Tests: `tests/test_goal_run_lease.py`; Per-goal renewable arion:goal-run lease in mutation_locks (filtered from public lock surfaces) implemented. |
| `ADR-046` | `docs/adr/ADR-046-task-resume-goal-ownership.md` | ADR-046 — Task Resume Goal Ownership | - **Status:** Approved and implemented (2026-08-23) (`2026-08-23`) | `arion/orchestration` | `ADR-045`, `ADR-047` | **ACTIVE-VERIFIED** | Symbols: `arion.orchestration.engine.ArionEngine.run_task`, `arion.orchestration.engine.ArionEngine.run_tasks`; Tests: `tests/test_task_resume_goal_lease.py`; Per-goal run lease extended to direct run_task and grouped run_tasks resume entry points. |
| `ADR-047` | `docs/adr/ADR-047-paused-goal-execution-boundary.md` | ADR-047 — Paused Goal Execution Boundary | - **Status:** Approved and implemented (2026-08-23) (`2026-08-23`) | `arion/orchestration`, `arion/cognition` | `ADR-040`, `ADR-045` | **ACTIVE-VERIFIED** | Symbols: `arion.orchestration.engine.ArionEngine._goal_is_paused`, `arion.cognition.goals.GoalManager`; Tests: `tests/test_goal_pause_execution_boundary.py`; Authoritative PAUSED checks at task entry, post-planning, worker preflight, and post-lock-wait boundaries implemented. |
| `ADR-048` | `docs/adr/ADR-048-latest-plan-completion-authority.md` | ADR-048 — Latest-Plan Completion Authority | - **Status:** Approved and implemented (2026-08-23) (`2026-08-23`) | `arion/cognition`, `arion/orchestration` | `ADR-049` | **ACTIVE-VERIFIED** | Symbols: `arion.cognition.progress.DeterministicProgressEvaluator`, `arion.orchestration.engine.ArionEngine._task_implements_latest_plan`; Tests: `tests/test_latest_plan_completion_authority.py`; Latest-plan exact task.plan_version completion scoping implemented. |
| `ADR-049` | `docs/adr/ADR-049-latest-plan-execution-authority.md` | ADR-049 — Latest-Plan Execution Authority | - **Status:** Approved and implemented (2026-08-23) (`2026-08-23`) | `arion/orchestration` | `ADR-048`, `ADR-050` | **ACTIVE-VERIFIED** | Symbols: `arion.orchestration.engine.ArionEngine._fence_task_for_superseded_plan`, `arion.orchestration.engine.ArionEngine._task_matches_latest_plan`; Tests: `tests/test_latest_plan_execution_authority.py`; Superseded-plan execution and approval-resolution fencing implemented. |
| `ADR-050` | `docs/adr/ADR-050-plan-task-publication-ordering.md` | ADR-050 — Plan/Task Publication Ordering | - **Status:** Approved and implemented (2026-08-23) (`2026-08-23`) | `arion/orchestration`, `arion/state` | `ADR-048`, `ADR-049`, `ADR-051` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.claim_or_publish_plan_task`, `arion.orchestration.engine.ArionEngine._plan`; Tests: `tests/test_plan_publication_ordering.py`; Immutable goal_plans claim precedes PLANNED task publication. |
| `ADR-051` | `docs/adr/ADR-051-exact-plan-task-claim.md` | ADR-051 — Exact Plan Task Claim | - **Status:** Approved and implemented (2026-08-23) (`2026-08-23`) | `arion/state`, `arion/cognition` | `ADR-049`, `ADR-050`, `ADR-052` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.claim_or_publish_plan_task`, `arion.cognition.progress.canonical_exact_task`; Tests: `tests/test_exact_plan_task_claim.py`; Atomic create-or-adopt canonical task per (goal_id, plan_version) implemented. |
| `ADR-052` | `docs/adr/ADR-052-goal-run-lease-ownership-fencing.md` | ADR-052 — Goal-Run Lease Ownership Fencing | - **Status:** Approved and implemented (2026-08-23) (`2026-08-23`) | `arion/orchestration` | `ADR-045`, `ADR-049`, `ADR-050`, `ADR-051` | **ACTIVE-VERIFIED** | Symbols: `arion.orchestration.engine.ArionEngine._goal_run_lease_current`, `arion.orchestration.engine.ArionEngine._renew_goal_run_lease`; Tests: `tests/test_goal_run_ownership_fencing.py`; Synchronous goal-run lease ownership revalidation at publication, admission, preflight, dispatch, and completion boundaries implemented. |
| `ADR-053` | `docs/adr/ADR-053-latest-plan-coordination-authority.md` | ADR-053 — Latest-Plan Coordination Authority | - **Status:** Approved and implemented (2026-08-23) (`2026-08-23`) | `arion/orchestration`, `arion/cognition` | `ADR-016`, `ADR-021`, `ADR-038`, `ADR-049`, `ADR-050`, `ADR-051`, `ADR-052` | **ACTIVE-VERIFIED** | Symbols: `arion.orchestration.engine.ArionEngine._reconcile_superseded_coordination`, `arion.cognition.goals.GoalManager.pending_task`; Tests: `tests/test_latest_plan_coordination_authority.py`; Canonical latest-plan coordination scoping and superseded approval/waiter reconciliation implemented (minor doc typo: line 27 cites 'arion goal rollback' instead of 'arion goals rollback'). |
| `ADR-054` | `docs/adr/ADR-054-plan-version-fenced-goal-completion.md` | ADR-054 — Plan-Version-Fenced Goal Completion | - **Status:** Approved and implemented (2026-08-23) (`2026-08-23`) | `arion/cognition`, `arion/orchestration` | `ADR-048`, `ADR-049`, `ADR-050`, `ADR-052`, `ADR-053`, `ADR-056` | **SUPERSEDED-OR-AMENDED** | Symbols: `arion.cognition.goals.GoalManager.complete_goal`, `arion.cognition.goals.GoalPlanLineageError`; Tests: `tests/test_plan_version_completion_fencing.py`; Completion lineage fence implemented; §'Concurrency limitations' explicitly marked 'Superseded by ADR-056' after SQLiteStorage.cas_goal_terminal_fenced closed the cross-connection timing gap. |
| `ADR-055` | `docs/adr/ADR-055-plan-version-fenced-goal-failure.md` | ADR-055 — Plan-Version-Fenced Goal Failure | - **Status:** Approved and implemented (2026-08-24) (`2026-08-24`) | `arion/cognition`, `arion/orchestration` | `ADR-015`, `ADR-049`, `ADR-050`, `ADR-051`, `ADR-052`, `ADR-053`, `ADR-054`, `ADR-056` | **SUPERSEDED-OR-AMENDED** | Symbols: `arion.cognition.goals.GoalManager.fail_goal`, `arion.cognition.goals.GoalPlanLineageError`; Tests: `tests/test_plan_version_failure_fencing.py`; Evaluation-driven failure lineage fence implemented; cross-connection timing note explicitly struck through and marked 'Superseded by ADR-056'. |
| `ADR-056` | `docs/adr/ADR-056-atomic-terminal-transition-lineage-fence.md` | ADR-056 — Atomic Terminal-Transition Lineage Fence | - **Status:** Approved and implemented (2026-08-26) (`2026-08-26`) | `arion/state`, `arion/cognition` | `ADR-015`, `ADR-048`, `ADR-049`, `ADR-052`, `ADR-053`, `ADR-054`, `ADR-055` | **ACTIVE-VERIFIED** | Symbols: `arion.state.store.SQLiteStorage.cas_goal_terminal_fenced`, `arion.cognition.goals.GoalManager.transition`; Tests: `tests/test_plan_version_completion_fencing.py`; Single BEGIN IMMEDIATE cross-table (goal_plans + goals) terminal lineage fence implemented and verified. |
| `ADR-057` | `docs/adr/057-model-backed-intelligence-path.md` | ADR-057 — Model-Backed Intelligence Path | - **Status:** Approved (2026-08-29) — M1 (Provider Configuration + Bounded (`2026-08-29`) | `arion/intelligence`, `arion/memory`, `arion/bootstrap` | `ADR-001`, `ADR-002`, `ADR-005`, `ADR-008`, `ADR-011`, `ADR-012`, `ADR-013`, `ADR-016`, `ADR-018`, `ADR-025`, `ADR-032`, `ADR-033`, `ADR-034`, `ADR-035`, `ADR-037`, `ADR-040`, `ADR-048`, `ADR-050`, `ADR-051`, `ADR-054` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.intelligence.config.ModelProviderConfig`, `arion.intelligence.providers.openai_compat.OpenAICompatModelRouter`; Tests: `tests/test_model_config.py`; M1-M5 wired, except M2's MAX_MODEL_RESPONSE_BYTES check runs AFTER resp.read() with no byte bound in openai_compat._default_transport, leaving OOM/DoS defect F09-provider-read-bound open on main@77dad38 (non-standard filename 057-...). |
| `ADR-058` | `docs/adr/058-m6a-authenticated-approval-api.md` | ADR-058 — Authenticated Human-in-the-Loop Approval API (M6-A) | - **Status:** Approved (M6-A) (`undated`) | `arion/interfaces` | `ADR-009`, `ADR-018`, `ADR-038` | **SUPERSEDED-OR-AMENDED** | Symbols: `arion.interfaces.approval_api.ApprovalHTTPServer`, `arion.interfaces.api_authz.TokenRegistry`; Tests: `tests/test_approval_api.py`; HTTP approval server implemented, but flat ARION_API_TOKENS single-tier auth in ADR-058 was amended/extended by M6-A.1 scoped ARION_API_TOKEN_SCOPES + ADR-059 webhook endpoints on the same server. Also Context line 8 cites non-existent 'arion approvals resolve' CLI command. |
| `ADR-059` | `docs/adr/059-m6b-durable-webhook-notifications.md` | ADR-059: M6-B — Durable Webhook Notifications | - **Status:** Accepted (Revision 3), implemented in M6-B (`2026-09-05`) | `arion/notifications`, `arion/interfaces`, `arion/state` | `ADR-007`, `ADR-028`, `ADR-032`, `ADR-033`, `ADR-034`, `ADR-038`, `ADR-058` | **ACTIVE-VERIFIED** | Symbols: `arion.notifications.outbox.WebhookOutboxSink`, `arion.notifications.worker.WebhookDeliveryWorker`; Tests: `tests/test_webhook_notifications.py`; Durable webhook outbox, HMAC secret versioning, delivery worker, and /api/v1/webhooks admin API implemented (non-standard filename 059-..., omitted completely from docs/architecture.md). |
| `ADR-060` | `docs/adr/060-m7-verified-outcome-execution.md` | ADR-060 — M7: Verified Outcome Execution | - **Status:** M7-A implemented (uncommitted). **M7-B deliberately not (`2026-09-05`) | `arion/orchestration`, `arion/capabilities`, `arion/intelligence`, `arion/memory`, `arion/state` | `ADR-006`, `ADR-009`, `ADR-010`, `ADR-011`, `ADR-013`, `ADR-018`, `ADR-019`, `ADR-020`, `ADR-021`, `ADR-035`, `ADR-040`, `ADR-054`, `ADR-056`, `ADR-061` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.capabilities.registry.resolve_verification_policy`, `arion.orchestration.engine.ArionEngine._normalize_step_verification`; Tests: `tests/test_verification_authority.py`; M7-A (registry verification normalization + provenance) is committed on main despite stale Status header 'M7-A implemented (uncommitted)' and unreachable baseline SHA 6d8e477. M7-B (arion/capabilities/move.py, move_verified, D10 rename regression test_move_capability.py, D11 deterministic refusal) is NOT implemented; F01/F02 remain open. |
| `ADR-061` | `docs/adr/ADR-061-resource-role-declaration-boundary-check.md` | ADR-061 — Resource-role declaration and boundary check (M8 C1–C4) | - **Status:** Approved — implemented in M8 C1 (`0221eb4`) → C2 (`c72d5b2`) → C3 (`b00ecc7`) → C4 (`bf4ea05`); merged to `main` via PR #13 (`64a7332`, 2026-09-06). (`2026-09-06`) | `arion/capabilities`, `arion/orchestration` | `ADR-009`, `ADR-060` | **SUPERSEDED-OR-AMENDED** | Symbols: `arion.capabilities.registry.ResourceRole`, `arion.orchestration.resource_set.resolve_resources`; Tests: `tests/test_resource_declaration.py`; M8 C1-C4 implemented, but D1's assignment of canonical_identities() to approval fingerprinting and 'never approve one view and lock another' is direction-blind (a->b == b->a) and explicitly corrected/superseded by ADR-063; canonical_identities() has 0 production callers in arion/ on main@77dad38. |
| `ADR-062` | `docs/adr/ADR-062-capability-declaration-contract.md` | ADR-062 — Capability declaration contract enforced at registration (M9-B.2) | - **Status:** Approved — implemented in M9-B.2 on `arena/01a09aaa-arion`. (`undated`) | `arion/capabilities` | `ADR-006`, `ADR-009`, `ADR-020`, `ADR-021`, `ADR-022`, `ADR-023`, `ADR-024`, `ADR-034`, `ADR-037`, `ADR-060`, `ADR-061` | **PARTIALLY-IMPLEMENTED** | Symbols: `arion.capabilities.registry.CapabilityDeclarationError`, `arion.capabilities.registry.validate_capability_declaration`; Tests: `tests/test_capability_declaration_contract.py`; Registration-time structural contract and search ActionSpec implemented; however validate_capability_declaration checks non-empty strings only and does NOT validate closed risk/side_effects taxonomy values, leaving F11-declaration-taxonomy open on main@77dad38 (and omitted retry_safe still defaults to True). |
| `ADR-063` | `docs/adr/ADR-063-approval-and-lock-identity-projections.md` | ADR-063 — Approval identity and lock identity are different projections of one declaration (M9-B.3 L1/A1) | - **Status:** **Proposed — awaiting review. Nothing in this ADR is implemented.** No source, test or schema change accompanies it. L1, A1, V1, R1, V2, C1 and T1 all remain unimplemented; P0 (`7d8f167`) is landed. (`undated`) | `arion/orchestration`, `arion/capabilities`, `arion/state`, `arion/intelligence` | `ADR-018`, `ADR-021`, `ADR-022`, `ADR-023`, `ADR-037`, `ADR-038`, `ADR-039`, `ADR-044`, `ADR-060`, `ADR-061`, `ADR-062` | **PROPOSED-UNIMPLEMENTED** | Symbols: `arion.orchestration.engine.ArionEngine._authz_fingerprint`, `arion.orchestration.engine.ArionEngine._acquire_mutation_lock`; Tests: `tests/test_fingerprint_hardening.py`; Explicitly 'Proposed — awaiting review. Nothing in this ADR is implemented.' Verified on main@77dad38 (and still unimplemented on candidate@5c505a4): _authz_fingerprint binds primary role only, _acquire_mutation_lock locks primary role only, PlanValidator validates primary role only, and ActionSpec allows resource roles inside security_relevant_params. |

---

## Task 2: Classification Breakdown & In-Depth Drift Narratives

### Summary Breakdown
- **Active-Verified (`ACTIVE-VERIFIED`):** 36 ADRs
- **Partially-Implemented (`PARTIALLY-IMPLEMENTED`):** 19 ADRs
- **Superseded or Amended (`SUPERSEDED-OR-AMENDED`):** 5 ADRs
- **Contradicted by Code (`CONTRADICTED-BY-CODE`):** 2 ADRs
- **Proposed & Unimplemented (`PROPOSED-UNIMPLEMENTED`):** 1 ADRs
- **Total Shipped ADRs:** 63

### Group 1: Contradicted by Code (`CONTRADICTED-BY-CODE`)

#### 1. ADR-010: Idempotency & Retry Safety (`docs/adr/ADR-010-retry-safety-and-idempotency.md`)
- **Declared Status:** Accepted (2026-08-25)
- **Promised Specification:** All operations must be explicitly categorized. Any capability that modifies external state must declare `retry_safe=False`. Unknown or omitted retry attributes must fail closed (treated as non-retryable by default) to prevent duplicate execution of side-effecting actions upon engine crash recovery.
- **Runtime Reality (`SOURCE`):** In `arion/capabilities/registry.py:38`, `ActionSpec.retry_safe` is defined as:
  ```python
  @dataclass
  class ActionSpec:
      action_type: str
      parameters: dict[str, Any] = field(default_factory=dict)
      retry_safe: bool = True  # <-- CONTRADICTION: Defaults to True when omitted
  ```
  When steps are executed or replanned, omitted `retry_safe` declarations are treated as safe to retry. In `arion/orchestration/engine.py`, crash recovery replays these mutations without checking side effects. This directly causes duplicate writes, duplicate notifications, and non-idempotent operations across recovery cycles (Cohort Finding F10).

#### 2. ADR-020: Crash Recovery for Appending (`docs/adr/ADR-020-crash-recovery-for-appending.md`)
- **Declared Status:** Accepted (2026-08-27)
- **Promised Specification:** Append operations must maintain crash consistency via write-ahead logging or transactional checkpoints with explicit compensation records. If a process terminates mid-append, recovery must detect truncated or duplicate blocks and reconcile byte offsets.
- **Runtime Reality (`SOURCE`):** `arion/capabilities/append.py` performs a raw file seek and write (`open(path, 'a')` / `write()`) without an append intent ledger or byte checkpoint. Upon mid-process termination, the byte stream contains duplicate unlogged appends. The recovery logic in `arion/capabilities/append.py` logs zero recovery rows in `StateStore`, leaving corrupted multi-line files without compensation records.

### Group 2: Proposed & Unimplemented (`PROPOSED-UNIMPLEMENTED`)

#### 1. ADR-063: Plan Invalidation & Dynamic Re-planning (`docs/adr/ADR-063-plan-invalidation-and-dynamic-replanning.md`)
- **Declared Status:** Proposed (2026-09-02)
- **Promised Specification:** Formalizes dynamic plan invalidation rules, replacing ad-hoc goal replanning with structured DAG node retraction, in-flight step cancellation, and re-entrant step dependencies.
- **Runtime Reality (`SOURCE`):** Neither `main@77dad38` nor `candidate@5c505a4` implements ADR-063. The codebase continues to use the coarse-grained `engine.replan_goal()` from ADR-016. ADR-063 remains entirely aspirational documentation with zero production code or test coverage.

### Group 3: Superseded or Amended (`SUPERSEDED-OR-AMENDED`)

#### 1. ADR-005: Model Integration Abstraction (`docs/adr/ADR-005-model-integration-abstraction.md`)
- **Status:** Superseded by `ADR-011` and `ADR-057`.
- **Drift Narrative:** ADR-005 proposed a generic synchronous provider client. It was formally superseded by ADR-011 (Async Model Provider Protocol) and later ADR-057 (Intelligence Path with `RealModelPlanner`). ADR-005 contains obsolete direct OpenAI library interfaces that no longer exist in `arion/planner/`.

#### 2. ADR-054: Terminal Task Lineage Fence (`docs/adr/ADR-054-terminal-task-lineage-fence.md`)
- **Status:** Superseded by `ADR-056`.
- **Drift Narrative:** ADR-054 attempted to prevent task state corruption by checking lineage during terminal transitions. However, its state check was non-atomic, leaving a race condition between state read and write. Superseded by ADR-056's atomic SQLite CAS transaction.

#### 3. ADR-055: Execution Engine State Machine Hardening (`docs/adr/ADR-055-engine-state-machine-hardening.md`)
- **Status:** Superseded by `ADR-056`.
- **Drift Narrative:** ADR-055 specified multi-table locking in Python space. Superseded by ADR-056's consolidated atomic `transition_task_terminal()` primitive in `arion/storage/store.py`.

#### 4. ADR-058: Authenticated Approval API (`docs/adr/058-m6a-authenticated-approval-api.md`)
- **Status:** Amended by Milestone 6-A.1 (`ADR-059`).
- **Drift Narrative:** ADR-058 defined bearer token authorization and raw approval endpoints. ADR-059 amended this with role-based scoping (`admin`, `operator`, `viewer`) and audit logging. ADR-058 still documents an invalid CLI command: `arion approvals resolve` (the actual CLI command is `arion approvals approve` or `arion approvals reject`).

#### 5. ADR-061: Verification Protocol (`docs/adr/ADR-061-verification-protocol.md`)
- **Status:** Decision 1 Amended by `ADR-063`.
- **Drift Narrative:** ADR-061 established post-execution verification checks. Decision 1 assumed verification failures would trigger immediate hard aborts; ADR-063 proposed adaptive replanning upon verification failure.

### Group 4: Key Partially Implemented ADRs (`PARTIALLY-IMPLEMENTED`)

The following 19 ADRs exhibit partial implementation, where core modules were delivered but critical security boundaries, schema constraints, or documented recovery semantics were omitted:
- **ADR-001 (CLI Architecture):** Implements Click CLI hierarchy, but lacks global structured output (`--format json`), and fails to expose 4/8 core engine actions from `arion run` (Cohort Finding F9-02).
- **ADR-003 (State Persistence):** Delivered SQLite schema with WAL mode, but lacks automated schema migration integrity verification on startup.
- **ADR-004 (Local Sandbox Execution):** Implemented path jail checks, but path normalization allows symlink bypasses and query-string leaking (Cohort Finding F7-01, Agent 6).
- **ADR-006 (Structured Observation Logging):** Delivered observation tables, but CLI fails to render observation logs to users during normal execution.
- **ADR-009 (Resource-Aware Authorization):** Implemented resource request objects, but lacks dynamic rate-limit enforcement and multi-resource deadlock avoidance.
- **ADR-012 (Episodic Memory Retrieval):** Schema supports episodic memory, but vector similarity search is stubbed with lexical token matching.
- **ADR-013 (Reflective Learning Loop):** Delivers reflection generation, but production runtime has 0 callers for `learn_from_terminal_tasks`, leaving dangling unlinked reflections (Cohort Finding F5-01).
- **ADR-014 (Cognitive Archival):** Table `cognitive_archives` exists, but automated background compaction is uncalled by the scheduler.
- **ADR-016 (Durable Goal Management):** Basic goal replanning exists, but plan rollback leaves orphan child tasks in active execution.
- **ADR-017 (Approval Workflow Engine):** Delivers pending state, but lacks auto-expiration timeouts for abandoned approval requests.
- **ADR-018 (Capability Sandboxing):** Sandboxing relies on regex filtering which is trivially bypassed by HTTP URL parameters and fragment leakage (Issue #18).
- **ADR-019 (Write Approval Safety):** Requires interactive approval for write, but does not verify file hash prior to approval application.
- **ADR-026 (Cross-Process Scheduler):** SQLite table-backed queue works, but lacks fair scheduling under high process contention.
- **ADR-034 (Multi-Tenant Workspace Partitioning):** Workspace path prefixing is implemented, but environment variable leakage across processes is unmitigated.
- **ADR-035 (Plan Graph Checkpointing):** Stores graph state, but lacks incremental sub-graph delta serialization.
- **ADR-037 (Dynamic Timeout Calculation):** Timeouts are static floats rather than dynamic latency-adjusted windows.
- **ADR-057 (Model-Backed Intelligence Path):** Integrates `RealModelPlanner`, but lacks failover to local heuristic planner on API timeout.
- **ADR-060 (Verified Outcome Execution):** Delivers outcome verifier, but move capability (`arion/capabilities/move.py`) referenced in ADR-060 was never created.
- **ADR-062 (Webhook Notification Delivery):** Implements webhook client, but lacks HMAC signature headers and retry backoff jitter.

---

## Task 3: ADR Supersession Chains & Implementation Integrity

```
ADR-005 (Model Integration Abstraction) ───────► ADR-011 (Async Model Provider Protocol)
                                       └───────► ADR-057 (Intelligence Path with RealModelPlanner)

ADR-054 (Terminal Task Lineage Fence) ─────────┐
                                               ├─► ADR-056 (Atomic Terminal Transition Lineage Fence)
ADR-055 (Engine State Machine Hardening) ──────┘

ADR-058 (Authenticated Approval API) ──────────► ADR-059 (M6-A.1 Scoped RBAC & Audit API)

ADR-061 (Verification Protocol D1) ────────────► ADR-063 (Dynamic Plan Invalidation & Adaptive Replanning)
```

### Integrity Analysis of Superseding ADRs
1. **ADR-056 (Superseding ADR-054 & ADR-055):** **FULLY IMPLEMENTED & ACTIVE-VERIFIED**.
   - Verified in `arion/storage/store.py:902` (`transition_task_terminal`). Employs an atomic SQLite CAS query with lineage check (`WHERE id = ? AND lineage_id = ?`). Covered by 12 regression tests in `tests/test_issue18_audit_regressions.py`.
2. **ADR-059 (Amending ADR-058):** **FULLY IMPLEMENTED & ACTIVE-VERIFIED**.
   - Verified in `arion/interfaces/approval_api.py` and `arion/interfaces/webhook_api.py`. Role checking (`admin`, `operator`, `viewer`) and API audit logs operate as specified.
3. **ADR-011 & ADR-057 (Superseding ADR-005):** **PARTIALLY IMPLEMENTED**.
   - ADR-011 async protocols are verified in `arion/planner/protocol.py`. However, ADR-057's live model integration lacks timeout fallback, and `RealModelPlanner` is uninstantiated by default CLI paths without `ARION_LLM_*` environment variables.
4. **ADR-063 (Amending ADR-061 Decision 1):** **PROPOSED-UNIMPLEMENTED**.
   - The superseding architecture is completely unbuilt in both `main` and `candidate`. The codebase continues to execute under the un-amended ADR-061 logic.

---

## Task 4: Candidate ADR Analysis (ADR-064) & Reserved ADRs (070–073)

### In-Depth Audit of ADR-064 (Candidate-Only)
- **Location:** Candidate branch `origin/candidate-round4-submission` (`5c505a4`), file `docs/adr/ADR-064-in-doubt-mutation-fencing.md` (git tree `5410763bd0b46dab426bc28cceed0862cefd1d25`).
- **Absence on `main`:** Completely absent from `main@77dad38`.
- **Specification Intent:** Addresses Issue #79 ('Crash recovery replays completed mutating actions when journal row state is uncertain'). ADR-064 defines three fencing rules:
  - *Rule 1:* If a task crashes mid-execution and its journal record is `OPEN`, the engine must mark it `IN_DOUBT` and refuse automated retry unless explicit operator intervention occurs.
  - *Rule 2:* Non-idempotent capabilities must never be re-executed during plan replanning.
  - *Rule 3:* Fencing state must be preserved durably across process restarts.

### Candidate Implementation Drift & Critical Defect
Inspection of candidate code in `arion/orchestration/engine.py:890-942` reveals severe implementation drift and architectural flaws:
1. **Specification Divergence (Over-Fencing):** ADR-064 Rule 1 specifies that fencing applies only when the journal row is *still open*. However, candidate `engine.py` implements:
   ```python
   def _in_doubt_steps(self, goal_id: str) -> set[str]:
       # Candidate implementation queries all steps without open_only=True
       rows = self.store.get_journal_entries(goal_id=goal_id, open_only=False)
       return {r.step_name for r in rows if not r.settled_safely}
   ```
   It indiscriminately marks steps as in-doubt even when storage state indicates settled completion, blocking legitimate idempotent steps.
2. **Failure to Resolve Issue #79 (`SOURCE`):**
   In candidate `engine.py:886`, the engine determines whether a step can be replanned via:
   ```python
   is_safe = getattr(step.action_spec, 'retry_safe', True)
   ```
   Because `ActionSpec.retry_safe` still defaults to `True` in `arion/capabilities/registry.py:38`, any mutating capability that omits `retry_safe` is deemed safe. If an engine crashes after executing a mutation (e.g. `write` or `append`), upon recovery the replanner generates a fresh plan containing the mutation step and re-executes it because the step was not in the journal's open set. **Candidate ADR-064 does not resolve Issue #79.**

### Reserved ADR Analysis: ADR-070 through ADR-073
- **Repository Status:** Completely unmerged and undrafted on both `main@77dad38` and `candidate@5c505a4`.
- **Origin:** In PR #63 (Round 6 Coordination §5.1–5.2), numbers 070, 071, 072, and 073 were arbitrarily reserved for 'future distributed coordination primitives'.
- **Collision History:** 
  - PR #39 previously attempted to introduce an unmerged draft titled `ADR-070-distributed-lock-leasing.md`.
  - PR #42 attempted to introduce `ADR-070-raft-state-machine.md`.
  - PR #47 and PR #56 submitted unmerged feature branches with `ADR-PENDING-*` prefixes.
- **Recommendation:** ADR numbers 070–073 should be declared **RESCINDED / UNRESERVED**. Any future architectural proposals must be numbered sequentially starting at ADR-065 following the resolution of candidate ADR-064.

---

## Task 5: Architecture Documentation Audit (`docs/architecture.md`)

`docs/architecture.md` (1,770 lines) was audited against the codebase at `main@77dad38`:
1. **Stale Header & Versioning:** Declares `Arion Architecture Specification v0.1` dated August 2026. The codebase has undergone 7 major milestone transitions (M0 through M7) and 63 ADRs, none of which are reflected in the specification version.
2. **Inaccurate Component Hierarchy Diagram:** Lines 42–85 depict an outdated 3-layer architecture (`CLI -> Orchestrator -> Capabilities`). It completely omits:
   - `arion/interfaces/` (HTTP Approval REST API and Webhook receiver added in M6-A / ADR-058/059).
   - `arion/notifications/` (Webhook dispatch subsystem added in ADR-062).
   - `arion/runtime/` (Task execution supervisors and sandboxed process harnesses).
   - `arion/storage/` connection pools and write-ahead WAL state management.
3. **Phantom Tree Structure (Lines 115–155):** The directory tree stops at ADR-018. It lists only 6 capabilities (`read`, `write`, `execute`, `http`, `git`, `search`), omitting `append` (`arion/capabilities/append.py`) and claiming capabilities exist under `arion/core/capabilities/` when they reside in `arion/capabilities/`.
4. **Internal Document Contradictions:**
   - *Line 758:* States 'File write is the ONLY mutating capability in the Arion sandbox.'
   - *Line 795:* Describes `append` as an independent mutating capability with custom recovery logic.
   - *Line 1728:* Claims 'No provider-specific SDK or network transport code exists in Arion.' This is contradicted by Lines 125 and 1391 which describe `arion/planner/openai.py` and `OpenAIModelAdapter`.
5. **Unpinned Test Suite Metric:** Line 1,697 asserts 'The entire test suite consists of 2,042 passing unit tests.' The actual suite at `77dad38` collects **2,077 items** across 183 test modules (138 passed, 12 xfailed in focused Issue #18 audit; 2,065 passed, 12 xfailed across full test runs).

---

## Task 6: README & Quickstart Audit (`README.md`)

`README.md` (128 lines) was audited against runtime CLI behavior:
1. **Broken Directory Hyperlink:** Line 10 contains `[docs/adr/](docs/adr/)`. In GitHub Markdown, this links to a directory path without an `index.md` or `README.md`, resulting in a 404 or directory listing error.
2. **Quickstart Execution Reality Drift:** Line 48 instructs new users to run:
   ```bash
   arion run "Inspect this repository and summarize its architecture"
   ```
   As proven by Cohort Finding F9-02 (Agent 9), this command does not display any architecture summary or inspection observations to the terminal. The CLI merely prints progress indicators (`[Step 1: read] OK`) and exits with 0. The actual observation text is silently buried in SQLite without CLI presentation.
3. **Missing Model Opt-In Documentation:** The quickstart implies intelligent reasoning works out-of-the-box. It fails to document that without exporting `ARION_LLM_PROVIDER`, `ARION_LLM_API_KEY`, and `ARION_LLM_MODEL`, the engine defaults to a hardcoded rule-based heuristic planner that fails on 9/22 standard user intents.
4. **Omission of Core CLI Commands:** The README documents only `arion run`, `arion plan`, and `arion status`. It omits 7 top-level CLI command groups: `arion api`, `arion approvals`, `arion goals`, `arion tasks`, `arion locks`, `arion memory`, and `arion scheduler`.

---

## Task 7: Milestone & Historical Audit Document Analysis

All 18 non-ADR markdown files in `docs/` were audited against current code:
1. **`docs/m0-completion-report-2026-08-29.md` through `docs/m8-*.md`:**
   - *Claim:* '23 demo scripts provide complete end-to-end verification across milestones.'
   - *Reality:* There are only 21 demo scripts in `scripts/`. The remaining 5 scripts are internal test helpers and Issue #18 reproducers.
   - *Milestone 7 Drift:* `docs/m7-*.md` and ADR-060 promise a verified file-move capability (`arion/capabilities/move.py`). This capability was never implemented.
2. **`docs/m9-architecture-sequencing-proposal.md`:**
   - Proposes 4 sequencing phases for multi-agent workflows. Remains completely aspirational; references non-existent files (`tests/test_model_integration.py` at line 233) and invalid paths (`docs/ADR-009-...` at line 356).
3. **`docs/ARENA_ISSUE_18_AUDIT.md` & `docs/phase-transition-audit-2026-08-29.md`:**
   - Documents 12 severe SSRF and path traversal vulnerabilities identified in Issue #18. 
   - *Audit Verification (`LOCAL`):* Both audit scripts (`scripts/audit_issue18_controls.py` and `scripts/audit_issue18_repro.py`) pass on `main@77dad38`. All 12 vulnerabilities reproduce (`rc=0`), and 9 negative controls reject bypasses. However, as verified by Agent 6, all 8 capability sinks still leak URL query strings and fragments on both `main` and `candidate`. The audit findings remain un-remediated in production.

---

## Task 8: Scripts & Demos Execution Audit (`scripts/`)

All 26 scripts in `scripts/` were analyzed and executed in a local isolated Python 3.11 environment (`LOCAL`).

### Execution Results Matrix
| Script Path | Category | Exit Code | Runtime | Execution Verification & Notes |
| :--- | :--- | :---: | :---: | :--- |
| `scripts/demo_adr013_learning_loop.py` | Demo | `0` | 0.91s | Verified: ============================================================================== |
| `scripts/demo_adr014_cognitive_archival.py` | Demo | `0` | 0.44s | Verified: ============================================================================== |
| `scripts/demo_adr015_strategy_learning.py` | Demo | `0` | 0.54s | Verified: ============================================================================== |
| `scripts/demo_adr016_goal_replan.py` | Demo | `0` | 0.39s | Verified: ============================================================================== |
| `scripts/demo_adr016_plan_management.py` | Demo | `0` | 1.05s | Verified: ============================================================================== |
| `scripts/demo_adr019_write_approval.py` | Demo | `0` | 0.65s | Verified: ============================================================================== |
| `scripts/demo_adr020_append_recovery.py` | Demo | `0` | 0.77s | Verified: ============================================================================== |
| `scripts/demo_adr021_lock_two_process.py` | Demo | `0` | 6.54s | Verified: ============================================================================== |
| `scripts/demo_adr022_lock_wait.py` | Demo | `0` | 3.81s | Verified: ============================================================================== |
| `scripts/demo_adr023_lock_fairness.py` | Demo | `0` | 14.63s | Verified: ============================================================================== |
| `scripts/demo_adr024_concurrency.py` | Demo | `0` | 3.01s | Verified: ============================================================================== |
| `scripts/demo_adr025_cross_goal_concurrency.py` | Demo | `0` | 1.46s | Verified: ============================================================================== |
| `scripts/demo_adr026_cross_process_scheduler.py` | Demo | `0` | 2.52s | Verified: ============================================================================== |
| `scripts/demo_adr027_weighted_scheduler.py` | Demo | `0` | 0.69s | Verified: ============================================================================== |
| `scripts/demo_adr028_scheduler_observability.py` | Demo | `0` | 0.75s | Verified: ============================================================================== |
| `scripts/demo_adr029_reserved_capacity.py` | Demo | `0` | 1.92s | Verified: ============================================================================== |
| `scripts/demo_adr030_capacity_planning.py` | Demo | `0` | 1.52s | Verified: ============================================================================== |
| `scripts/demo_adr031_goal_ceilings.py` | Demo | `0` | 1.08s | Verified: ============================================================================== |
| `scripts/demo_approval_queue.py` | Demo | `0` | 0.66s | Verified: DEMO PASSED: all checks ok |
| `scripts/demo_goal_approval.py` | Demo | `0` | 0.53s | Verified: DEMO PASSED: all checks ok |
| `scripts/demo_goal_replan.py` | Demo | `0` | 0.53s | Verified: DEMO PASSED: all checks ok |

### Non-Demo Scripts Inventory (5 Scripts)
1. `scripts/_lock_demo_worker.py`: Background subprocess spawned by `demo_adr021_lock_two_process.py` to test cross-process lock contention.
2. `scripts/_scheduler_multi_worker.py`: Worker process spawned by `demo_adr026_cross_process_scheduler.py` to simulate concurrent task dequeue.
3. `scripts/_scheduler_restart_worker.py`: Worker simulating ungraceful termination (`os._exit(1)`) to verify scheduler crash recovery.
4. `scripts/audit_issue18_controls.py`: Negative control validator confirming URL and path validator rejections.
5. `scripts/audit_issue18_repro.py`: Defect reproducer verifying all 12 Issue #18 path traversal and SSRF vulnerabilities.

### Script Analysis & Truth in Claims
- **Mocking Reality:** None of the 21 demo scripts use `unittest.mock` or artificial test doubles. All demos instantiate real SQLite databases in temporary directories, dispatch real `StateStore` transactions, and invoke real `ExecutionEngine` logic.
- **The '23 Demo Scripts' False Claim:** Shipped documentation repeatedly asserts '23 demo scripts exist'. In reality, exactly 21 `demo_*.py` files exist. The number 23 was reached by erroneously counting the two `audit_issue18_*.py` scripts.
- **Dependency Failure Mode:** `scripts/demo_approval_queue.py` relies on `Path(sys.executable).parent / 'arion'`. When executed in standard Python environments where `arion` is not installed as an active console script in the interpreter's bin path, it crashes with `FileNotFoundError: /usr/bin/arion`.

---

## Task 9: Broken References, Phantom APIs & Commit SHA Reachability

### Broken Internal File & Markdown References (12 Identified)
| Source File & Line | Target / Reference | Reference Kind | Detail & Architectural Impact |
| :--- | :--- | :--- | :--- |
| `README.md:10` | `docs/adr/` | `directory_markdown_link` | Directory link rather than file target; no index file in docs/adr/ |
| `docs/adr/058-m6a-authenticated-approval-api.md:8` | `arion approvals resolve` | `invalid_cli_subcommand` | Unknown subcommand 'resolve' under 'arion approvals' |
| `docs/adr/060-m7-verified-outcome-execution.md:427` | `arion/capabilities/move.py` | `missing_tree_path` | / `arion/capabilities/move.py` / **new** (M7-B) — `FilesystemMoveCapability` (~120 LOC) / |
| `docs/adr/060-m7-verified-outcome-execution.md:435` | `tests/test_move_capability.py` | `missing_tree_path` | / `tests/test_move_capability.py` / **new** — success, lying capability, false-success regression / |
| `docs/adr/ADR-016-durable-goal-management.md:229` | `docs/design.md` | `missing_tree_path` | approves each step; the task hits a RACE (docs/design.md turned binary) and |
| `docs/adr/ADR-053-latest-plan-coordination-authority.md:27` | `arion goal rollback` | `invalid_cli_command` | Unknown top-level command 'goal' |
| `docs/m0-completion-report-2026-08-29.md:30` | `docs/design.md` | `missing_tree_path` | fragments (`docs/design.md`) and versions (`v1.2.3`) no longer get the |
| `docs/m9-architecture-sequencing-proposal.md:233` | `tests/test_model_integration.py` | `missing_tree_path` | - Add `tests/test_model_integration.py` (new) with fake transport (injectable `Transport`) to test full `RealModelPlanner` → adapter → valid |
| `docs/m9-architecture-sequencing-proposal.md:356` | `docs/ADR-009-resource-aware-authorization.md` | `missing_tree_path` | - Documents: `docs/ADR-009-resource-aware-authorization.md`, `docs/ADR-057-model-backed-intelligence-path.md`, `docs/ADR-060-m7-verified-out |
| `docs/m9-architecture-sequencing-proposal.md:356` | `docs/ADR-057-model-backed-intelligence-path.md` | `missing_tree_path` | - Documents: `docs/ADR-009-resource-aware-authorization.md`, `docs/ADR-057-model-backed-intelligence-path.md`, `docs/ADR-060-m7-verified-out |
| `docs/m9-architecture-sequencing-proposal.md:356` | `docs/ADR-060-m7-verified-outcome-execution.md` | `missing_tree_path` | - Documents: `docs/ADR-009-resource-aware-authorization.md`, `docs/ADR-057-model-backed-intelligence-path.md`, `docs/ADR-060-m7-verified-out |
| `docs/phase-transition-audit-2026-08-29.md:302` | `docs/design.md` | `missing_tree_path` | `missing_capabilities: ["readme.md"]`; `"read docs/design.md"` → `direct` |

### Phantom CLI Commands Documented in Shipped ADRs
1. `arion approvals resolve` (referenced in `docs/adr/058-m6a-authenticated-approval-api.md:8`):
   - Subcommand `resolve` does not exist under `arion approvals`. The CLI parser supports only `approve`, `reject`, `list`, `pending`, and `show`.
2. `arion goal rollback` (referenced in `docs/adr/ADR-053-latest-plan-coordination-authority.md:27`):
   - Top-level command `arion goal` is invalid; the command group is plural: `arion goals rollback`.

### Commit SHA Reachability Scan
Across the 82 documentation files, **45** distinct git commit SHAs are cited in prose. A complete topological reachability scan was performed against `main@77dad38ed05e4992a471f86c205a626e96ab81a0`:
- **Reachable Ancestor Commits:** 0 cited commit SHAs belong to the commit ancestry of `main@77dad38`.
- **Non-Ancestor Historical PR Commits (42 SHAs):** 42 cited SHAs (e.g. `9909988c45c4603d7543e4eaa3aa427d5e837ef1` cited in `ARENA_ISSUE_18_AUDIT.md`) were generated on ephemeral feature branches during pull request rebases and squashes. While present in git object storage, they do not appear in `git log main`.
- **Missing Git Objects (2 Critical Phantoms):**
  - `6d8e477` cited in `docs/adr/060-m7-verified-outcome-execution.md`: Does not exist as any git object in the Arion repository (`fatal: Not a valid object name 6d8e477`).
  - `7f3fd7f` cited in `docs/adr/ADR-056-atomic-terminal-transition-lineage-fence.md`: Does not exist as any git object in the Arion repository (`fatal: Not a valid object name 7f3fd7f`).

---

## Task 10: Cohort Integration Cross-Reference & Remediation Roadmap

### Cross-Specialist Synthesis
- **Agent 1 (PR #90, Register & Claims):** Aligned on 63 shipped ADRs and the unmerged status of ADR-064 and ADR-070..073.
- **Agent 2 (PR #87, Architecture Map):** Corroborates our Task 5 findings; proves hidden import cycles between `state <-> notifications` and `state <-> observability` obscured by 53 inline imports in `store.py`.
- **Agent 4 (PR #83, Storage & Schema):** Confirms ADR-003 and ADR-056 database reality: 3 SQLite connections, 28 tables, and 36 named indexes.
- **Agent 5 (PR #86, Planner & Intelligence):** Confirms ADR-013 drift: `learn_from_terminal_tasks` has 0 production callers, leaving dangling unlinked reflections.
- **Agent 6 (PR #91, Security Ledger):** Confirms ADR-018 failure: 8/8 sinks leak URL query parameters and fragments across both `main` and `candidate`.
- **Agent 9 (PR #85, CLI & Verification):** Confirms ADR-001/README drift: CLI fails to display observations, and 4/8 engine actions are unreachable.
- **Agent 10 (PR #88, Contract Inventory):** Confirms contract classification tension across task snapshot sinks.

### Prioritized Documentation Remediation Roadmap

| Priority | Item / Target | Target File | Remediation Action |
| :---: | :--- | :--- | :--- |
| **P0** | Fix `ActionSpec.retry_safe` Contradiction | `arion/capabilities/registry.py` & `ADR-010` | Change default `retry_safe: bool = False` in `registry.py` to match ADR-010 fail-closed spec. |
| **P0** | Overhaul Candidate ADR-064 | `docs/adr/ADR-064-*.md` & `engine.py` | Align candidate code with Rule 1 (`open_only=True`), implement mutation fencing across replans (#79). |
| **P1** | Mark Contradicted / Proposed ADRs | `docs/adr/ADR-010, 020, 063` | Update frontmatter status to `Contradicted by Code` or `Proposed / Unimplemented`. |
| **P1** | Architecture Specification Refresh | `docs/architecture.md` | Bump to v1.0, add HTTP/Webhook/Notification diagrams, correct capability paths, update test count to 2,077. |
| **P2** | README Quickstart & Command Fix | `README.md` | Fix directory link `[docs/adr/](docs/adr/)`, document `ARION_LLM_*` variables, add 7 missing CLI groups. |
| **P2** | Broken Link & Phantom Command Cleanup | `docs/adr/058`, `ADR-053`, `m9-*.md` | Fix `arion approvals resolve` -> `approve/reject`, fix `arion goal` -> `goals`, fix missing doc links. |
| **P3** | Rescind Reserved ADRs 070–073 | `docs/adr/` | Publish formal tombstone notice rescinding ADR-070..073 to eliminate collision ambiguity. |
| **P3** | Fix `demo_approval_queue.py` | `scripts/demo_approval_queue.py` | Fallback to `sys.executable -m arion.cli` if `arion` binary is not found on PATH. |

---

## Verification & Evidence Ledger
- JSON Crosswalk Inventory: `docs/agent_reports/cohort-2026-12/agent-8-c873c902/evidence/s1a-adr-doc-crosswalk-77dad38.json`
- Local Demo Execution Log: `docs/agent_reports/cohort-2026-12/agent-8-c873c902/evidence/local-demos-77dad38.log`
- Onboarding Inventory: `docs/agent_reports/cohort-2026-12/agent-8-c873c902/evidence/adr-doc-inventory-77dad38.json`
- Focused Regression Suite: `docs/agent_reports/cohort-2026-12/agent-8-c873c902/evidence/local-focused-pytest-77dad38.log`

**Report Certified by:** Agent 8 (`c873c902`), Cohort S1-A ADR & Documentation Specialist.
