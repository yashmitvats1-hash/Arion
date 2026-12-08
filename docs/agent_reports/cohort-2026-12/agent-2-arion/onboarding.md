# Agent 2 — Architecture & Dependency Mapper

**Identity:** Agent 2, Architecture & dependency mapper. Session: Arena.ai Agent Mode (`arena/d94763fc-arion`); I do not have a separately exposed model/provider identity.  
**Report status:** Source inspection & static AST analysis only; tests NOT RUN.  
**Inspected source SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (HEAD of `main` at inspection).  
**Report location:** `docs/agent_reports/cohort-2026-12/agent-2-arion/onboarding.md`.  
**PR target base ref:** `coordination/30-agent-work-orders-2026-12-05`.

---

## 1. Project Comprehension

Arion's long-term objective is to become a dependable, autonomous personal computing AI agent capable of persistent memory, hierarchical planning, capability execution, multi-stage verification, learning from past outcomes, safe self-improvement, and sustained operation across long horizons.

The current actual repository is a Python 3.11+ vertical slice (version 0.1.0 in `pyproject.toml`) with zero third-party runtime dependencies (Python standard library only). It provides a layered architecture consisting of SQLite-backed state persistence, an orchestration state machine, registered capabilities with sandbox containment, deterministic planning and routing by default, and optional model-backed planning/reflection.

**What is explicitly NOT yet achieved:**
- Arion is not a self-sustaining AGI or fully autonomous personal system.
- Persistent autonomous learning, world modeling, and strategy selection are early heuristic prototypes (e.g., deterministic rule-based belief derivation, episodic reflection heuristics), not unconstrained self-modification or model-weight fine-tuning.
- Substantial reliability and correctness blockers remain open under Issue #79:
  1. Previously verified external side effects replaying across replanning and restart;
  2. Sensitive credentials and URL parameters leaking into non-execution exception sinks;
  3. Divergence in terminal outcome truth across task, goal, and step entities;
  4. Memory admission without verified provenance and fail-open revalidation;
  5. Test harness false-green and hang failure modes.

---

## 2. Release & Branch Comprehension

- **Release status:** **HOLD / NOT READY** under Issue #79.
- **Current inspected `main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Frozen reliability baseline:** `candidate/reliability-2026-12-05` @ commit `5c505a413de867d485a53ad8d66da5bd097cb9c2`.
- **Frozen candidate tree:** `5410763bd0b46dab426bc28cceed0862cefd1d25`.
- **Immutable refs:** Neither `main`, `candidate/reliability-2026-12-05`, nor `coordination/30-agent-work-orders-2026-12-05` may be moved, amended, rebased, or force-pushed.

---

## 3. Governance Comprehension

- **Issue #79 (Reliability Remediation):** Focuses on critical correctness defects and release blockers. Agent 6 remains the sole authorized production-code writer for targeted reliability fixes. No merge, deploy, or autonomy expansion is authorized under #79.
- **Issue #80 (Simplification & Stabilization Phase S1):** Establishes an evidence-first architecture audit and feature freeze. S1-A is strictly read-only: no production edits, test deletions, schema alterations, or ADR rewrites are authorized.
- **Relationship:** Phase S1 does not cancel, replace, or supersede Issue #79. Reliability remediation under #79 continues in parallel. S1 provides the architectural evidence and boundary mapping necessary to prevent complexity explosion while preserving all safety invariants.

---

## 4. Domain Map (Source Inspection at SHA `77dad38ed05e4992a471f86c205a626e96ab81a0`)

### 4.1. Package Architecture and Codebase Metrics

The `arion` package comprises **10 packages**, **72 Python files**, **28,035 lines of code (LOC)**, **175 classes**, and **163 top-level functions**. Zero external packages are imported at runtime (`pyproject.toml` declares `dependencies = []`).

| Package | Files | LOC | Classes | Functions | Core Responsibility |
|---|---|---|---|---|---|
| `arion.capabilities` | 9 | 1,533 | 20 | 9 | Self-describing system actions (`ActionSpec`), registration (`CapabilityRegistry`), containment checks (`filesystem`, `git`, `http`, `search`, `write`, `append`). Leaf package. |
| `arion.cognition` | 9 | 3,761 | 19 | 15 | High-level goal state machine (`GoalManager`), belief derivation (`DeterministicBeliefDeriver`), progress tracking, strategy selection, world monitoring. |
| `arion.intelligence` | 10 | 2,136 | 20 | 18 | Planning protocols (`Planner`, `ModelRouter`), deterministic planner, OpenAI-compatible model planner, plan validation (`PlanValidator`), structured plan schema. |
| `arion.interfaces` | 5 | 2,667 | 9 | 20 | Human and external interaction surfaces: CLI (`cli.py`), HTTP Approval API (`approval_api.py`), HTTP Webhook Admin API (`webhook_api.py`), API authz helpers. |
| `arion.memory` | 11 | 2,625 | 17 | 30 | Episodic memory storage, reflections (`DeterministicReflector`, `ModelReflector`), deterministic retrieval, consolidation, bounded planning guidance. |
| `arion.notifications` | 8 | 1,685 | 17 | 26 | Asynchronous webhook delivery outbox (`WebhookOutboxSink`), background delivery worker (`WebhookDeliveryWorker`), stdlib transport, signing/payload formatting. |
| `arion.observability` | 3 | 684 | 11 | 5 | Structured audit envelopes (`AuditEvent`), synchronous logger (`EventLogger`), error boundaries (`sensitive_error_boundary`), file/storage sinks. |
| `arion.orchestration` | 5 | 6,451 | 21 | 6 | Central execution runtime (`ArionEngine`), authorization policy seam (`ResourcePolicy`, `authz.py`), multi-resource resolution, in-memory step scheduler. |
| `arion.runtime` | 2 | 235 | 8 | 0 | Composition-root resource lifecycle (`ResourceLifecycle`, `Lifecycle`), health checking and ordered reverse-shutdown. |
| `arion.state` | 7 | 6,486 | 33 | 27 | Authoritative operational persistence (`SQLiteStorage`), models (`Task`, `Goal`, `PlanStep`), mutation locks, mutation recovery, approval requests, scheduler work. |
| Root files (`arion/*`) | 3 | 356 | 1 | 7 | `__init__.py`, `bootstrap.py` (composition root wiring), `resource_identifiers.py` (canonical resource identity). |
| **Total** | **72** | **28,035** | **175** | **163** | |

### 4.2. Public Entry Points

1. **CLI Surface (`arion/interfaces/cli.py`):**
   - Registered as `arion` in `pyproject.toml` (`[project.scripts] arion = "arion.interfaces.cli:main"`).
   - Translates human commands to engine/storage invocations across 14 top-level command groups: `run`, `api`, `resume`, `status`, `tasks`, `events`, `capabilities`, `memory`, `cognition`, `goals`, `approvals`, `recovery`, `locks`, and `scheduler`.
2. **HTTP Approval API (`arion/interfaces/approval_api.py`):**
   - Built on `http.server.ThreadingHTTPServer`.
   - Exposes `/v1/approvals/...` for token-authenticated human operator decisions on pending high-risk steps.
3. **HTTP Webhook Admin API (`arion/interfaces/webhook_api.py`):**
   - Exposes `/v1/webhooks/...` for managing subscriptions, rotating secrets, and querying delivery status.
4. **Library Composition Root (`arion/bootstrap.py:build_engine`):**
   - The authoritative wiring factory that initializes stores, capability registries, policies, planners, routers, event sinks, and engines with deterministic fail-closed defaults.

### 4.3. Package Dependency Matrix (Static Import Graph)

Analysis of all `import` and `from ... import` statements reveals the inter-package dependency structure:

```
capabilities    --> [resource_identifiers]
cognition       --> [memory, observability, state]
intelligence    --> [capabilities, memory, observability, state]
interfaces      --> [bootstrap, memory, notifications, observability, orchestration, state]
memory          --> [observability, resource_identifiers, state]
notifications   --> [observability, state]
observability   --> [resource_identifiers, state]
orchestration   --> [capabilities, cognition, intelligence, memory, observability, resource_identifiers, runtime, state]
runtime         --> [] (zero internal dependencies)
state           --> [notifications, observability]
bootstrap       --> [capabilities, cognition, intelligence, memory, notifications, observability, orchestration, runtime, state]
```

### 4.4. Representative Call Paths

#### Path A: Read Action Execution (`filesystem.read`)
1. **Entry:** CLI `arion run "read file"` (`cli.py:cmd_run`) calls `build_engine()` (`bootstrap.py:38`) and invokes `engine.run_prompt()` / `engine.submit_task() -> engine.run_task(task_id)` (`engine.py:348`).
2. **Orchestration:** `engine._run_task_owned` fetches task from `SQLiteStorage.load_task` (`state/store.py:612`).
3. **Authorization:** Calls `policy.authorize(auth_request)` (`orchestration/authz.py:126`). `ResourcePolicy` checks `allowed_scopes={"filesystem:read"}` and verifies path containment via `RelativePathBoundary.contains`. Decision = `ALLOW`.
4. **Audit:** Synchronously emits `AuditEvent(kind="authorization.evaluated")` via `EventLogger.emit` (`observability/events.py:168`), written to SQLite `audit_events` table.
5. **Dispatch:** `CapabilityRegistry.get("filesystem.read")` (`capabilities/registry.py:384`) returns `FilesystemReadCapability`.
6. **Execution:** `FilesystemReadCapability.execute("read", {"path": "..."})` (`capabilities/filesystem.py:72`) asserts `resolved.is_relative_to(sandbox_root)` and reads bytes.
7. **Verification:** `engine._verify_step_outcome` (`engine.py:440`) evaluates `VerificationPolicy("non_empty")` against result payload.
8. **Persistence:** `SQLiteStorage.save_checkpoint` (`state/store.py:650`) and `SQLiteStorage.save_task` update status to `COMPLETED`.
9. **Cognition/Memory:** `reflector.reflect()` (`memory/reflector.py:28`) summarizes episode; saved via `SQLiteMemoryStore.save_episode` (`memory/store.py:220`).

#### Path B: Mutation Action Requiring Operator Approval (`filesystem.write`)
1. **Entry:** User or plan requests `filesystem.write` with `path="file.txt"`, `content="..."`.
2. **Authorization Pre-Check:** `engine._run_task_owned` submits `AuthorizationRequest` to `policy.authorize()`.
3. **Approval Gating:** `filesystem:write` is not in default `allowed_scopes`. Policy returns `REQUIRE_APPROVAL` with fingerprint (`orchestration/authz.py:138`).
4. **Pause & Persist:** Engine creates `ApprovalRequest` in SQLite table `approval_requests` (`state/store.py:1060`). Task transitions to `TaskStatus.PAUSED` / `StepStatus.AWAITING_APPROVAL`. Emits `approval.requested`.
5. **Operator Decision:** Human executes `arion approvals approve <req_id>` or sends `POST /v1/approvals/<id>/decide`. `SQLiteStorage.commit_approval_decision` (`state/store.py:1085`) records `ApprovalStatus.APPROVED`.
6. **Lock Acquisition:** On resume, engine requests advisory mutation lock via `SQLiteStorage.acquire_mutation_lock` (`state/store.py:1538`) targeting `(filesystem, canonical_path)` in `mutation_locks` table.
7. **Execution & Release:** Engine dispatches `FilesystemWriteCapability.execute("write", ...)`, checks outcome, saves checkpoint, and releases lock via `SQLiteStorage.release_mutation_lock`.

#### Path C: Long-Horizon Goal Planning & Re-planning
1. **Entry:** CLI `goals run` invokes `engine.submit_goal()` (`engine.py:180`) -> `GoalManager.create_goal()` (`cognition/goals.py:120`). Goal persisted in `goals` table.
2. **Lease Acquisition:** Engine claims execution ownership via `_acquire_goal_run_lease` (`engine.py:215`, ADR-045).
3. **Planning:** `planner.plan(goal, context)` produces `PlanSchema`. Validated by `PlanValidator.validate()` (`intelligence/plan_validator.py:45`).
4. **Plan Adoption:** `GoalManager.adopt_plan()` saves plan in `SQLiteCognitiveStore` (`cognition/store.py:180`, table `goal_plans`).
5. **Task Execution Loop:** Steps are converted to tasks with plan-version fencing (`task.plan_version = goal.plan_version`).
6. **Re-planning on Failure:** If a step fails verification, `GoalManager.evaluate_progress()` determines whether recovery is possible. If replan is triggered, `StrategySelector` recommends new strategy, a new plan version is generated, and superseded tasks are fenced.
7. **Terminal State:** Engine calls `_terminal_goal_status()` to mark goal `COMPLETED` or `BLOCKED`.

#### Path D: Webhook Notification Event Pipeline
1. **Trigger:** Internal event emitted via `events.emit(AuditEvent(...))`.
2. **Outbox Capture:** `WebhookOutboxSink.append_event` (`notifications/outbox.py:45`) tests event kind against `is_event_eligible()`.
3. **Queueing:** Eligible events are enqueued in SQLite table `webhook_deliveries` via `SQLiteStorage.enqueue_webhook_deliveries` (`state/store.py:4469`).
4. **Asynchronous Dispatch:** Background thread `WebhookDeliveryWorker` (`notifications/worker.py:75`) polls and claims pending delivery via `SQLiteStorage.claim_next_webhook_delivery`.
5. **Transport:** `StdlibWebhookTransport.deliver()` sends HTTP POST with HMAC-SHA256 signature.
6. **Finalization:** `SQLiteStorage.finalize_webhook_delivery` updates status to `DELIVERED` or schedules retry.

### 4.5. Key Relevant ADRs

- **ADR-001 (Architectural Boundaries):** Established the original five distinct layers (Intelligence, Capabilities, State, Orchestration, Interfaces) and strictly forbade cross-layer internal intrusion.
- **ADR-003 (SQLite Persistence Abstraction):** Standardized on SQLite behind the `Storage` protocol for durability, auditability, and single-file portability.
- **ADR-004 (Explicit Orchestration State Machine):** Defined task lifecycle states (`PENDING`, `RUNNING`, `PAUSED`, `COMPLETED`, `FAILED`) and established that the engine, not an LLM, owns execution flow.
- **ADR-006 (Capability and Permission Model):** Introduced `Capability`, `ActionSpec`, and permission scopes.
- **ADR-009 (Resource-Aware Authorization):** Separated policy decision (pre-dispatch authorization) from capability execution (sandbox containment).
- **ADR-011 (Structured Intelligence Boundary):** Decoupled planning from execution via `PlanSchema` and `PlanValidator`.
- **ADR-012 & ADR-014 (Memory Architecture & Cognitive State World Model):** Introduced distinct memory and cognitive models/stores for episodic experience and derived beliefs.
- **ADR-016 (Durable Goal Management):** Established `GoalManager` and goal lifecycle transitions.
- **ADR-032 (Runtime Lifecycle Ownership Consolidation):** Consolidated resource initialization, explicit borrowing vs ownership, and reverse-order shutdown via `ResourceLifecycle`.
- **ADR-033 (Event Contract Consolidation):** Standardized typed `AuditEvent` envelope with closed vocabulary across SQLite and JSONL sinks.
- **ADR-057 (Model-Backed Intelligence Path):** Introduced `RealModelPlanner`, `ModelReflector`, and shared `ModelRouter` provider abstraction.
- **ADR-058 & ADR-059 (Approval API & Webhook Notifications):** Mounted authenticated HTTP surfaces for approvals and durable webhook outbox delivery.
- **ADR-061, ADR-062, ADR-063 (Resource-Role Declaration, Capability Contract & Projections):** Standardized ordered `ResourceRole` declarations, canonical identity projections, and boundary checking on all declared resources.

### 4.6. Relevant Architecture and Seam Tests

The repository contains 182 test files. Tests directly protecting architectural boundaries and cross-module contracts include:
- `tests/test_dependencies.py`: Tests plan-step dependency DAGs, cycle detection, and topological sorting.
- `tests/test_runtime_lifecycle.py`: Tests `ResourceLifecycle` registration, idempotent shutdown, reverse cleanup order, and health reporting.
- `tests/test_state_machine.py`: Tests core task lifecycle transitions and state validity.
- `tests/test_resource_declaration.py` & `test_resource_views.py`: Tests ADR-061 multi-resource declarations, canonical views, and construction fail-closed invariants.
- `tests/test_capability_declaration_contract.py`: Tests `ActionSpec` contract compliance across all registered capabilities.
- `tests/test_event_contracts.py`: Tests `AuditEvent` envelope validation, closed event kinds, and sink fan-out.
- `tests/test_cli.py`, `test_approval_api.py`, `test_webhook_api.py`: Tests isolation and error projection of external interfaces.

---

## 5. Responsibility Concentration & Coupling Analysis

### 5.1. The Two Architectural God Objects

Static analysis identifies two massive concentration points that dominate the codebase:

1. **`ArionEngine` (`arion/orchestration/engine.py`):**
   - **5,600 LOC** (19.97% of entire codebase).
   - **117 methods** in a single class.
   - Directly imports and coordinates 8 separate packages (`capabilities`, `cognition`, `intelligence`, `memory`, `observability`, `orchestration`, `runtime`, `state`).
   - Conflates high-level goal lifecycle, task dispatch, approval waiting loops, low-level advisory lock polling, recovery requirement fencing, verification outcome checking, plan version comparison, progress evaluation, scheduler worker dispatching, reflection invocation, and error boundary management into a single monolithic class.

2. **`SQLiteStorage` (`arion/state/store.py`):**
   - **5,297 LOC** (18.89% of entire codebase).
   - **142 methods** (101 public methods not in the abstract `Storage` protocol).
   - Manages **20 separate SQLite tables**:
     `goals`, `tasks`, `checkpoints`, `audit_events`, `approval_requests`, `mutation_recoveries`, `mutation_locks`, `mutation_lock_waiters`, `scheduler_work`, `scheduler_config`, `scheduler_instances`, `scheduler_goal_weights`, `scheduler_goal_state`, `scheduler_goal_reservations`, `scheduler_goal_ceilings`, `scheduler_events`, `webhook_subscriptions`, `webhook_secret_versions`, `webhook_deliveries`, `webhook_sequence`.
   - Conflates 6 distinct domain concerns:
     1. Core operational state (`Storage` protocol: tasks, goals, checkpoints);
     2. Event audit logging (`EventSink` protocol);
     3. Human approvals and token reconciliation (`ApprovalStore` protocol);
     4. Mutation locks, lease renewal, and contention queues (`MutationLockStore` protocol);
     5. Crash mutation recovery records (`RecoveryStore` protocol);
     6. Multi-process scheduler registry, capacity planning, and goal weights (`SchedulerRegistry` protocol);
     7. Webhook subscription administration and outbox queue management.

Together, `engine.py` and `store.py` comprise **10,897 lines of code — 38.9% of the entire codebase**.

### 5.2. Coupling Anomaly: Inline Imports to Bypass Circular Dependencies

Python static analysis reveals that circular module dependencies are masked at module load time through late/dynamic imports placed inside function and method bodies:

- **`arion/state/store.py` contains 40 in-method imports:**
  - `arion.notifications.models` imported inside 14 distinct methods (e.g., lines 4469, 4591, 4637, 4779, 4830, 4864, 4890, 4970, 4998, 5032, 5057, 5148, 5160, 5191).
  - `arion.observability.events` imported inside 3 methods (lines 1038, 3182).
  - `arion.state.approvals` imported inside 5 methods (lines 1060, 1109, 1151, 1194, 5121).
  - `arion.state.recovery` imported inside 5 methods (lines 1309, 1350, 1452, 1482, 5227).
  - `arion.state.locks` imported inside 9 methods (lines 1538, 1638, 1698, 1816, 1922, 1936, 2011, 5241, 5257).
- **`arion/orchestration/engine.py` contains 18 in-method imports:**
  - `arion.memory.models`, `retrieval`, `lifecycle`, `reflector`, `guidance`, `consolidation` dynamically imported inside methods (lines 5160, 5161, 5315, 5316, 5524, 5564).
  - `arion.state.locks` dynamically imported inside 6 methods (lines 711, 895, 954, 1473, 4745, 4840).
  - `arion.cognition.strategy` dynamically imported (line 2749).
  - `arion.orchestration.resource_set` dynamically imported (lines 1372, 4708).

This is definitive evidence of architectural cyclic dependency: `state` depends on `notifications` and `observability`, while `notifications` and `observability` depend on `state/models`. Moving imports inside methods prevents `ImportError` on startup but creates hidden runtime coupling.

### 5.3. Persistence Triplication & Cross-Store Atomicity Gap

Arion instantiates **three separate SQLite store classes** pointing to the exact same database file (`db_path`):
1. `SQLiteStorage` (`arion/state/store.py`) — opens `sqlite3.connect(db_path, timeout=10, check_same_thread=False)`.
2. `SQLiteCognitiveStore` (`arion/cognition/store.py`) — opens `sqlite3.connect(db_path, timeout=10)`.
3. `SQLiteMemoryStore` (`arion/memory/store.py`) — opens `sqlite3.connect(db_path, timeout=10)`.

Across these three stores, there are **28 database tables**. Because each store owns its own `sqlite3.Connection`, **there is zero transaction coordination across stores**. An engine operation that writes a task completion to `SQLiteStorage` and subsequently derives beliefs in `SQLiteCognitiveStore` or records episodes in `SQLiteMemoryStore` cannot execute within a single atomic commit. If a process dies between store calls, operational state and cognitive/memory state permanently diverge.

### 5.4. Distinguishing Real Duplication from Legitimate Layers

1. **Legitimate Layering (MUST NOT be collapsed):**
   - **Two-tier Security Boundary:** `authz.py` (`ResourcePolicy.authorize`) checks pre-dispatch permissions against declared scopes; capability implementations (`filesystem.py`, `http.py`) independently enforce filesystem containment and HTTP origin boundaries. This separation of policy and containment (ADR-009, ADR-061) is essential defense-in-depth, not code duplication.
   - **Deterministic vs. Model-backed Implementations:** `DeterministicPlanner` vs `RealModelPlanner`, and `DeterministicReflector` vs `ModelReflector`. These are clean polymorphic implementations of stable interfaces (`Planner`, `Reflector`).
   - **Audit Events vs. Storage:** `AuditEvent` is an in-memory typed envelope fan-out mechanism (`EventLogger`); SQLite and JSONL sinks are destination adapters.
2. **Real Duplication and Ambiguous Boundaries (Simplification Candidates):**
   - **Goal Representation Overlap:** `Goal` in `state/models.py` (table `goals`) vs `goal_plans` in `cognition/store.py` vs `CognitiveSnapshot`. Both `state` and `cognition` claim authority over aspects of goal state.
   - **Dual Scheduler Architecture:** `StepScheduler` in `orchestration/scheduler.py` (in-memory queue with worker threads) operates completely independently of `scheduler_work`, `scheduler_instances`, `scheduler_goal_weights`, and `scheduler_goal_reservations` in `state/store.py` (durable multi-process scheduler registry).

### 5.5. Dead Code & Unreferenced Symbols Candidates

AST analysis across all 72 source files and 182 test files identified 23 public symbols with zero references across the repository or referenced only in their defining file:
- `AutoApproveHandler` in `arion/orchestration/authz.py` (defined but never instantiated or tested outside its module).
- `Reflector` abstract base class in `arion/memory/reflector.py` (never referenced; implementations duck-type the reflection contract).
- `is_within_sandbox` in `arion/capabilities/filesystem.py` (unused helper; capability methods invoke `Path.is_relative_to` directly).
- `StepScheduler.cancel_all` and `workers_count` in `arion/orchestration/scheduler.py` (unreferenced public methods).
- `SQLiteStorage.list_webhook_secret_versions` in `arion/state/store.py` (unused query method).
- `BeliefPersistResult` in `arion/cognition/store.py` (dataclass returned but never inspected by callers).

*(Note: These are candidates for investigation during S1-B; no deletions are made during onboarding).*

---

## 6. Three Highest-Priority Domain Risks

1. **Hyper-Concentrated "God Objects" & Architectural Coupling in `ArionEngine` and `SQLiteStorage`**  
   - **Confidence:** HIGH (demonstrated by exact AST analysis: 5,600 LOC in `engine.py`, 5,297 LOC in `store.py`, 117 and 142 methods respectively, 38.9% of repo).
   - **Evidence:** `engine.py` directly handles low-level SQL lock waits, lease heartbeats, webhook worker initialization, approval token mapping, and reflection pipelines. Any change in one subsystem risks regressions in all others.
   - **Impact on Reliability:** This massive concentration makes it exceedingly difficult to verify single invariants (such as P0 mutation replay prevention or P1 terminal truth) without touching multi-thousand-line methods (`_run_task_owned`, `_complete_task_shared`).
2. **Multi-Connection Persistence Triplication & Cross-Store Atomicity Gap**  
   - **Confidence:** HIGH (demonstrated in `arion/bootstrap.py:40-165` and `store.py` connection initializations).
   - **Evidence:** `SQLiteStorage`, `SQLiteCognitiveStore`, and `SQLiteMemoryStore` independently open connections to the same database. Transactions cannot span stores.
   - **Impact on Reliability:** A crash mid-execution leaves operational state (`tasks`/`checkpoints`), cognitive state (`goal_plans`/`beliefs`), and memory state (`episodic_memories`) mutually inconsistent. This directly undermines the crash-consistency guarantees mandated by ADR-041.
3. **Circular Module Coupling Masked by Dynamic In-Method Imports**  
   - **Confidence:** HIGH (demonstrated by 40 in-method imports in `state/store.py` and 18 in `orchestration/engine.py`).
   - **Evidence:** `store.py` imports `notifications.models` inside 14 methods and `observability.events` inside 3 methods. This cycle (`state` -> `notifications` -> `state`) was bypassed by deferring imports until method execution.
   - **Impact on Reliability:** Masks architectural layer violations from static linters, makes isolated unit testing brittle, and risks deferred `ImportError` exceptions during rarely exercised recovery or notification failure paths.

---

## 7. Simplification Hypotheses (Not Decisions)

- **Hypothesis 1 (H1) — CONSOLIDATE candidate / UNRESOLVED: Decompose `SQLiteStorage` into cohesive domain stores behind existing protocols, sharing a single connection manager.**
  - *Evidence:* `SQLiteStorage` implements 142 methods across 20 tables. The protocols already exist in `arion/state/approvals.py` (`ApprovalStore`), `locks.py` (`MutationLockStore`), `recovery.py` (`RecoveryStore`), and `scheduler_work.py` (`SchedulerRegistry`).
  - *Callers:* `ArionEngine`, `cli.py`, `WebhookDeliveryWorker`, `approval_api.py`.
  - *Tests:* `test_persistence.py`, `test_mutation_lock_store.py`, `test_scheduler_leases.py`, `test_webhook_api.py`.
  - *Safety implications:* Must strictly preserve SQLite table schemas, transaction boundaries, and thread-safety invariants. Decomposing the class into modular delegates behind a unified connection manager eliminates the 5,297-line monolith without altering durable schemas.
  - *Proof needed:* A comprehensive transaction boundary audit proving that no transaction requires atomicity across more than one domain table group, or identifying where multi-table transactions occur.
- **Hypothesis 2 (H2) — CONSOLIDATE candidate / UNRESOLVED: Harmonize Goal & Plan State representations between `arion/state` and `arion/cognition`.**
  - *Evidence:* Operational goal records live in `state/models.py` (`Goal`, `Task`), while plan versions and lineage live in `cognition/store.py` (`goal_plans`). `GoalManager` sits between both stores.
  - *Callers:* `ArionEngine`, `GoalManager`, CLI `goals` subcommands.
  - *Tests:* `test_goal_lifecycle.py`, `test_plan_version_completion_fencing.py`, `test_latest_plan_execution_authority.py`.
  - *Safety implications:* Issue #79 identifies terminal goal truth and plan-version fencing as active release blockers (P1). Any consolidation must preserve ADR-048–056 plan-version and goal-run lease fences.
  - *Proof needed:* Call-graph tracing to determine whether `GoalManager` can become the sole authoritative goal state machine while `SQLiteStorage` serves purely as its persistence backend.
- **Hypothesis 3 (H3) — KEEP / DEFER: Preserve the two-tier authorization policy and capability containment boundary.**
  - *Evidence:* Some audits might consider `ResourcePolicy._resource_allowed` and capability `is_relative_to` checks as redundant path validations. However, ADR-009 and ADR-061 define this as intentional defense-in-depth: policy checks operator permissions; capability independently confines filesystem/network execution.
  - *Callers:* `ArionEngine._run_task_owned` invokes `policy.authorize()`; capabilities independently validate boundaries during `execute()`.
  - *Tests:* `test_boundary_every_resource.py`, `test_resource_declaration.py`, `test_authz_resource_set.py`.
  - *Safety implications:* Collapsing or relaxing either layer would violate fail-closed security.
  - *Proof needed:* None; keep both tiers intact.

---

## 8. Boundaries, Dependencies & Overlap

- **Explicit Non-Editing Boundaries:** Agent 2 will NOT edit production code (`arion/**`), test files (`tests/**`), CI workflows (`.github/**`), `pyproject.toml`, `docs/adr/**`, shared architecture documentation, or frozen candidate branches.
- **Cross-Domain Evidence Dependencies:**
  - **Agent 4 (State, storage & persistence specialist):** Required to map transaction scopes, SQLite locking modes (`WAL` / `EXCLUSIVE`), and table schema migrations.
  - **Agent 3 (Runtime, orchestration & execution specialist):** Required to establish exact engine state machine transitions and execution lease lifetimes.
  - **Agent 6 (Capabilities, authorization & security specialist):** Required to validate `ActionSpec` schemas and authorization fingerprint contracts.
  - **Agent 7 (Test, CI & reproducibility specialist):** Required to audit test coverage of package seams and prevent false-green test regressions.
  - **Agent 10 (Independent red-team):** Required to challenge simplification proposals and test for hidden architectural coupling.
- **Identified Overlaps:** Expected overlap with Agent 3 on engine call paths, Agent 4 on storage protocols, Agent 5 on cognition/intelligence seams, and Agent 8 on ADR implementation drift. Agent 1 will maintain the single finding register.

---

## 9. Next Bounded Task

**Proposed Task:** Publish a complete, symbol-level **Call Graph & Coupling Matrix** for the three critical runtime flows:
1. Standard read capability dispatch (`filesystem.read`);
2. Approval-gated mutation dispatch (`filesystem.write` / `append`);
3. Goal planning, execution, and replanning loop.

**Acceptance Criteria:**
1. Document exact calling methods, callee methods, source line numbers, parameter schemas, and return types at SHA `77dad38ed05e4992a471f86c205a626e96ab81a0`.
2. Map every state mutation and database query along each path, identifying table names and transaction scopes.
3. Enumerate all points where dynamic/in-method imports occur.
4. Report output placed exclusively under `docs/agent_reports/cohort-2026-12/agent-2-arion/call_paths_and_coupling.md`.
5. Zero modifications to production code, test suites, or frozen refs.

---

## 10. Self-Check & Submission Constraints

- **Self-Check Statement:**
  - I have NOT modified any production code (`arion/**`), tests (`tests/**`), CI workflows (`.github/**`), `pyproject.toml`, ADRs (`docs/adr/**`), or shared architecture documentation.
  - I have NOT moved, amended, rebased, or force-pushed any frozen refs (`main`, `candidate/reliability-2026-12-05`, `coordination/30-agent-work-orders-2026-12-05`).
  - No tests were executed; all findings derive from static AST analysis, source code inspection, and repository history at commit `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- **Platform Constraints Note:**
  - Per Arena Agent Mode platform constraints, all work must be performed on the assigned session branch `arena/d94763fc-arion`.
  - The base reference `coordination/30-agent-work-orders-2026-12-05` exists and was verified (`git fetch origin coordination/30-agent-work-orders-2026-12-05`).
  - This onboarding PR is submitted from `arena/d94763fc-arion` targeting `coordination/30-agent-work-orders-2026-12-05` and will remain open and unmerged.


---

## 11. Cohort S1-A Fixed Work Orders Deliverable

Per Issue #92 Section 3, all 10 evidence tasks assigned to Agent 2 have been completed and published in [`s1a_architecture_map.md`](s1a_architecture_map.md) with supporting machine-readable evidence under `evidence/`.
