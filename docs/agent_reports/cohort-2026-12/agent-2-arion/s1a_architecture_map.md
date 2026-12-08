# Agent 2 — S1-A Architecture & Dependency Mapping Report

**Identity:** Agent 2, Architecture & Dependency Mapper  
**Session:** Arena.ai Agent Mode (`arena/d94763fc-arion`)  
**Status:** Read-only static AST analysis & source code inspection; **tests NOT RUN**  
**Inspected source SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (HEAD of `main`)  
**PR:** [#87](https://github.com/yashmitvats1-hash/Arion/pull/87) targeting base `coordination/30-agent-work-orders-2026-12-05`  
**Deliverable:** Source-pinned package/dependency/ownership graph covering all 10 tasks in Issue #92 Section 3  

---

## 1. Package, Module, Class & Function Inventory (Task 1)

At `main@77dad38ed05e4992a471f86c205a626e96ab81a0`, the repository consists of:
- **10 packages** under `arion/` + root modules;
- **72 Python files**;
- **28,619 total lines of code** (`find arion -name "*.py" | xargs wc -l`);
- **176 classes** and **163 module-level functions**;
- **Zero runtime external dependencies** (`pyproject.toml` declares `dependencies = []`).

A full machine-readable inventory has been generated and saved to [`evidence/module_inventory.json`](evidence/module_inventory.json).

### Package Summary Table

| Package | Files | LOC | Classes | Functions | Docstring / Architectural Purpose |
|---|---|---|---|---|---|
| `arion.capabilities` | 9 | 1,533 | 20 | 9 | Self-describing system actions (`ActionSpec`), registry (`CapabilityRegistry`), sandbox containment (`filesystem`, `git`, `http`, `search`, `write`, `append`). Leaf package. |
| `arion.cognition` | 9 | 3,761 | 19 | 15 | Goal state machine (`GoalManager`), belief derivation (`DeterministicBeliefDeriver`), progress tracking, strategy selection, world monitoring. |
| `arion.intelligence` | 10 | 2,136 | 20 | 18 | Planning protocols (`Planner`, `ModelRouter`), deterministic & model planners, plan validation (`PlanValidator`), structured plan schema. |
| `arion.interfaces` | 5 | 2,667 | 9 | 20 | CLI (`cli.py`), HTTP Approval API (`approval_api.py`), HTTP Webhook Admin API (`webhook_api.py`), API authz helpers. |
| `arion.memory` | 11 | 2,625 | 17 | 30 | Episodic memory storage, reflections (`DeterministicReflector`, `ModelReflector`), retrieval, consolidation, bounded planning guidance. |
| `arion.notifications` | 8 | 1,685 | 17 | 26 | Webhook outbox sink (`WebhookOutboxSink`), delivery worker (`WebhookDeliveryWorker`), stdlib transport, signing/payload formatting. |
| `arion.observability` | 3 | 684 | 11 | 5 | Structured audit envelopes (`AuditEvent`), synchronous logger (`EventLogger`), error boundaries (`sensitive_error_boundary`), file/storage sinks. |
| `arion.orchestration` | 5 | 6,451 | 21 | 6 | Central execution runtime (`ArionEngine`), authorization policy seam (`ResourcePolicy`, `authz.py`), multi-resource resolution, in-memory step scheduler. |
| `arion.runtime` | 2 | 235 | 8 | 0 | Composition-root resource lifecycle (`ResourceLifecycle`, `Lifecycle`), health checking and ordered reverse-shutdown. |
| `arion.state` | 7 | 6,486 | 33 | 27 | Authoritative operational persistence (`SQLiteStorage`), models (`Task`, `Goal`, `PlanStep`), mutation locks, mutation recovery, approvals, scheduler work. |
| `arion/*` (Root) | 3 | 356 | 1 | 7 | `__init__.py`, `bootstrap.py` (composition root wiring), `resource_identifiers.py` (canonical resource identity). |
| **Total** | **72** | **28,619** | **176** | **163** | |

### Public Entry Points
1. **Console Script Entry Point:** `arion.interfaces.cli:main` registered via `pyproject.toml` (`[project.scripts] arion = "arion.interfaces.cli:main"`). Provides 14 command groups (`run`, `api`, `resume`, `status`, `tasks`, `events`, `capabilities`, `memory`, `cognition`, `goals`, `approvals`, `recovery`, `locks`, `scheduler`).
2. **HTTP Approval Server:** `arion.interfaces.approval_api:ApprovalAPIHandler` serving authenticated token-checked decisions on `/v1/approvals/...`.
3. **HTTP Webhook Admin API:** `arion.interfaces.webhook_api:WebhookAPIHandlerMixin` serving subscription management and secret rotation on `/v1/webhooks/...`.
4. **Library Factory:** `arion.bootstrap:build_engine` composition root assembling storage, capabilities, policy, planner, memory, cognition, outbox, and engine.

---

## 2. Static First-Party Import Graph & Cycles (Task 2)

A machine-readable import graph was generated and stored in [`evidence/import_graph.json`](evidence/import_graph.json).

### First-Party Import Graph (By Package)
```
capabilities    --> [resource_identifiers]
cognition       --> [memory, observability, state]
intelligence    --> [capabilities, memory, observability, state]
interfaces      --> [bootstrap, memory, notifications, observability, orchestration, state]
memory          --> [observability, resource_identifiers, state]
notifications   --> [observability, state]
observability   --> [resource_identifiers, state]
orchestration   --> [capabilities, cognition, intelligence, memory, observability, resource_identifiers, runtime, state]
runtime         --> [] (zero dependencies)
state           --> [notifications, observability]
bootstrap       --> [capabilities, cognition, intelligence, memory, notifications, observability, orchestration, runtime, state]
```

### Architectural Package Cycles
Static analysis reveals two bidirectional package-level circular dependencies:
1. `state` <--> `notifications` (`state` references `notifications.models` via outbox/delivery schemas; `notifications.outbox` references `state.models`).
2. `state` <--> `observability` (`state.store` references `observability.events`; `observability.events` references `state.models.Task`).
3. Transitive 3-way cycle: `state -> notifications -> observability -> state`.

### The Evasion Mechanism: 53 Dynamic In-Method Imports in `state/store.py`
These package cycles do not fail at startup because **`arion/state/store.py` defers 53 imports into method bodies**:
- `arion.notifications.models` is dynamically imported inside 14 distinct methods (lines 4469, 4591, 4637, 4779, 4830, 4864, 4890, 4970, 4998, 5032, 5057, 5148, 5160, 5191).
- `arion.observability.events` is dynamically imported inside 2 methods (lines 1038, 3182).
- `arion.state.approvals` is dynamically imported inside 5 methods (lines 1060, 1109, 1151, 1194, 5121).
- `arion.state.recovery` is dynamically imported inside 5 methods (lines 1309, 1350, 1452, 1482, 5227).
- `arion.state.locks` is dynamically imported inside 9 methods (lines 1538, 1638, 1698, 1816, 1922, 1936, 2011, 5241, 5257).

Similarly, `arion/orchestration/engine.py` contains **22 in-method dynamic imports** of memory, lock, strategy, and resource-set modules. While this avoids `ImportError` on initial import, it hides architectural layering violations and introduces runtime risk if an unexercised branch hits a missing or circular dependency.

### Apparently Unused Static Imports in Non-Init Modules
AST scanning identified 21 module-level imports that are never referenced in their defining file:
- `arion/capabilities/filesystem.py:15`: `import os`
- `arion/cognition/deriver.py:26`: `from arion.state.models import utcnow`
- `arion/cognition/state.py:23`: `from arion.memory.retrieval import MemoryRetriever`
- `arion/cognition/world_state.py:20`: `import json`
- `arion/cognition/world_state.py:21`: `from dataclasses import field`
- `arion/intelligence/plan_schema.py:30`: `from arion.intelligence.errors import PlanValidationError`
- `arion/intelligence/plan_validator.py:39`: `from arion.intelligence.plan_schema import StructuredStep`
- `arion/interfaces/approval_api.py:4`: `from http.server import ThreadingHTTPServer`
- `arion/interfaces/approval_api.py:9`: `from arion.interfaces.api_authz import APIConfigError`
- `arion/memory/consolidation.py:20`: `from dataclasses import dataclass, field`
- `arion/memory/guidance.py:37`: `import re`
- `arion/memory/guidance.py:38`: `from dataclasses import field`
- `arion/memory/lifecycle.py:17`: `from arion.memory.models import EPISODE_OUTCOMES`
- `arion/memory/model_reflector.py:29`: `from arion.state.models import utcnow`
- `arion/memory/models.py:20`: `from arion.state.models import new_id`
- `arion/memory/retrieval.py:19`: `from typing import Protocol`
- `arion/state/approvals.py:24`: `from arion.state.models import new_id`
- `arion/state/locks.py:36`: `from arion.state.models import new_id`
- `arion/state/recovery.py:30`: `from arion.state.models import new_id`
- `arion/state/scheduler_work.py:36`: `from dataclasses import asdict`
- `arion/state/store.py:14`: `from typing import Callable`

---

## 3. Bootstrap Composition Root Trace (`build_engine`) (Task 3)

The factory function `build_engine` in `arion/bootstrap.py` serves as the sole authoritative composition root.

```
build_engine(db_path, sandbox_root, ...)
  │
  ├── 1. Construct ResourceLifecycle (lifecycle)
  │      └── Owns orderly, reverse-order shutdown of registered stores and workers
  │
  ├── 2. Register Storage (state.storage)
  │      └── SQLiteStorage(db_path) -> Registered with lifecycle (OWNED)
  │
  ├── 3. Construct CapabilityRegistry
  │      ├── FilesystemReadCapability(sandbox_root)
  │      ├── FilesystemWriteCapability(sandbox_root)
  │      ├── FilesystemAppendCapability(sandbox_root)
  │      ├── FilesystemSearchCapability(sandbox_root)
  │      ├── GitLogCapability(sandbox_root)
  │      └── HttpGetCapability()
  │
  ├── 4. Construct EventLogger
  │      ├── Sink 1: SQLiteStorage (required=True)
  │      └── Sink 2: JsonlFileSink(jsonl_log) [optional, if configured] (required=False)
  │
  ├── 5. Wire Intelligence
  │      ├── ModelConfig -> build_router() if enabled -> OpenAICompatModelRouter
  │      ├── Planner: RealModelPlanner (if router) or DeterministicPlanner()
  │      └── Router: model_router or DeterministicRouter(planner)
  │
  ├── 6. Wire Authorization Policy
  │      └── ResourcePolicy(allowed_scopes={"filesystem:read", "git:read"},
  │                         boundaries={"filesystem:path": RelativePathBoundary()})
  │
  ├── 7. Wire Memory (if enabled, default True)
  │      ├── SQLiteMemoryStore(db_path) -> Registered with lifecycle (OWNED)
  │      └── Reflector: ModelReflector(model_router) or DeterministicReflector()
  │
  ├── 8. Wire Cognition (if enabled, default True)
  │      ├── SQLiteCognitiveStore(db_path) -> Registered with lifecycle (OWNED)
  │      ├── DeterministicBeliefDeriver()
  │      ├── CognitiveState(memory_store, cognitive_store, belief_deriver)
  │      ├── WorldStateMonitor(cognitive_store, sink=events)
  │      ├── StrategySelector()
  │      └── GoalManager(storage, cognitive_store, events, strategy_selector,
  │                      DeterministicProgressEvaluator(), world_monitor)
  │
  ├── 9. Wire Webhooks (if ARION_WEBHOOK_ENABLED)
  │      ├── WebhookOutboxSink(storage, webhook_config) -> EventLogger sink
  │      └── WebhookDeliveryWorker(storage, config, StdlibWebhookTransport) -> Registered (OWNED)
  │
  └── 10. Construct ArionEngine(..., lifecycle=lifecycle)
         └── Transfers lifecycle ownership to engine. Shutdown is reverse:
             Worker -> CognitiveStore -> MemoryStore -> Storage
```

### Key Ownership & Lifetime Invariants
1. **Explicit Ownership Transfer (ADR-032):** Resources instantiated by `build_engine` are explicitly registered with `ResourceLifecycle`. If any constructor fails in `build_engine`, the enclosing `try...except BaseException` calls `lifecycle.shutdown()`, preventing leaked database file handles.
2. **Borrowed vs. Owned Distinction:** When `ArionEngine` is constructed directly (e.g., in unit tests) without passing a `ResourceLifecycle`, injected dependencies are **borrowed**; `engine.shutdown()` will NOT close them, preserving caller control.
3. **Multi-Connection DB Anti-Pattern:** Notice that `SQLiteStorage`, `SQLiteMemoryStore`, and `SQLiteCognitiveStore` each establish their own distinct connection to the SAME `db_path`.

---

## 4. Clustering `ArionEngine` Methods (Task 4)

`ArionEngine` in `arion/orchestration/engine.py` spans **5,600 LOC** and contains **117 methods**. A complete catalog is preserved in [`evidence/engine_methods_cluster.json`](evidence/engine_methods_cluster.json).

### Method Clusters by Domain Responsibility

```
                                  ArionEngine (117 methods)
 ┌───────────────────────────────┬───────────────────────────────┬───────────────────────────────┐
 │                               │                               │                               │
 ▼                               ▼                               ▼                               ▼
Mutation Locks & Waiters       Goal Lifecycle & Leases        Task Execution & Steps          Approval Handling
(27 methods, 23.1%)            (20 methods, 17.1%)            (20 methods, 17.1%)             (11 methods, 9.4%)
- _lock_now                    - submit_goal                  - create_task                   - expire_stale_approvals
- _lock_sleep                  - run_goal / run_goals         - run_task / run_tasks          - resolve_approval
- _lock_owner                  - _run_goal_owned              - _run_task_owned               - _approval_request_is_expired
- _renew_mutation_lock         - _run_goals_owned             - _run_tasks_owned              - resolve_approval_request
- _start_lock_heartbeat        - _acquire_goal_run_lease      - _step_dispatchable            - _approval_mirror
- _stop_lock_heartbeat         - _release_goal_run_lease      - _admit_step                   - _apply_approval_status
- _lock_wait_cancelled         - _goal_run_allows_task        - _execute_step                 - _after_approval_commit
- _lock_canonical              - _goal_run_lease_current      - _checkpoint                   - _step_has_approved_record
- _lock_is_active              - _terminal_goal_status        - _plan / _plan_for_goal        - _handle_approval
- _acquire_mutation_lock       - _observe_goal_pause          - _step_deps_terminal           - _append_approval_record
- _cancel_waiters_for_task     - _consume_goal_pause          - _task_matches_latest_plan     - _approved_record_for
- _persist_lock_wait           - _fail_task_for_terminal_goal - _task_step_is_current
- reclaim_stale_locks          ... (8 more)                   ... (8 more)
... (14 more)

 ┌───────────────────────────────┬───────────────────────────────┬───────────────────────────────┐
 │                               │                               │                               │
 ▼                               ▼                               ▼                               ▼
Recovery & Checkpointing       Scheduling & Workers           Authorization & Fingerprint     Shutdown & Lifecycle
(6 methods, 5.1%)              (5 methods, 4.3%)              (6 methods, 5.1%)               (5 methods, 4.3%)
- _has_open_recovery           - _pending_queue_request       - _build_authz_request          - shutdown
- _reconcile_missing_recovery  - _queue_request_from_auth     - _resources_metadata           - close
- _fence_task_on_open_recovery - _complete_task_shared        - _authz_fingerprint_base       - __enter__ / __exit__
- _record_recovery_required    - _start_scheduler_heartbeat   - _authz_fingerprint            - health
- acknowledge_recovery         - _run_step_worker             - _legacy_authz_fingerprint
- _fence_task_for_superseded                                  - _extract_resource

 ┌───────────────────────────────┬───────────────────────────────┬───────────────────────────────┐
 │                               │                               │                               │
 ▼                               ▼                               ▼                               ▼
Execution & Retries            Memory & Learning              Verification                    Audit & Emitter
(3 methods, 2.6%)              (4 methods, 3.4%)              (2 methods, 1.7%)               (8 methods, 6.8%)
- _execute_with_retries        - _record_memory               - _normalize_step_verification  - _emit
- _execute_attempts            - _derive_beliefs              - _verify                       - _revalidate_before_mutation
- _revalidate_before_mutation  - _consolidate                                                 - _heartbeat_registration
                               - learn_from_terminal_tasks                                    ... (5 more)
```

### Delegation Findings
- **Lock Management Bloat:** 27 methods in `ArionEngine` manage low-level mutex logic (wait queues, exponential sleep, lease heartbeats, cancellation, and deadlock recovery). This belongs in a separate `AdvisoryLockCoordinator`.
- **Approval Duplication:** 11 methods in `ArionEngine` duplicate state transitions that exist in `ApprovalStore` and `arion/interfaces/approval_api.py`.
- **Direct Subsystem Infiltration:** Instead of orchestrating components via clean domain boundaries, `ArionEngine` directly reaches into internal SQLite tables, raw query dicts, and memory reflection pipelines.

---

## 5. Storage & Specialized Protocols vs. `SQLiteStorage` (Task 5)

`SQLiteStorage` in `arion/state/store.py` spans **5,297 LOC** and defines **142 methods**. A complete method map is saved in [`evidence/storage_methods_map.json`](evidence/storage_methods_map.json).

### Protocol Coverage Matrix

| Specialized Protocol | Defined In | Protocol Methods | Implemented in `SQLiteStorage`? | Callers |
|---|---|---:|---|---|
| `Storage` | `arion/state/store.py:321` | 16 | Yes (exact match) | `ArionEngine`, `GoalManager`, `cli.py` |
| `ApprovalStore` | `arion/state/approvals.py:100` | 8 | Yes (structural match) | `ArionEngine`, `approval_api.py`, `cli.py` |
| `MutationLockStore` | `arion/state/locks.py:175` | 15 | Yes (structural match) | `ArionEngine`, `cli.py` |
| `RecoveryStore` | `arion/state/recovery.py:75` | 6 | Yes (structural match) | `ArionEngine`, `cli.py` |
| `SchedulerRegistry` | `arion/state/scheduler_work.py:220` | 23 | Yes (structural match) | `ArionEngine`, `cli.py` |
| `CheckpointRetentionStore` | `arion/state/store.py:350` | 1 | Yes (exact match) | `ArionEngine` |
| `EventSink` | `arion/observability/events.py:120` | 1 | Yes (`append_event`) | `EventLogger` |
| **Non-Protocol Methods** | *None (Unbounded API)* | **46** | Defined directly on `SQLiteStorage` | `WebhookDeliveryWorker`, `webhook_api.py`, `cli.py` |

### The 46 Non-Protocol Methods on `SQLiteStorage`
`SQLiteStorage` exposes 46 public methods that have **zero abstract protocol definition**:
- **Webhook Administration & Outbox (14 methods):** `create_webhook_subscription`, `get_webhook_subscription`, `update_webhook_subscription`, `delete_webhook_subscription`, `list_webhook_subscriptions`, `rotate_webhook_secret`, `get_webhook_secret_version`, `list_webhook_secret_versions`, `enqueue_webhook_deliveries`, `claim_next_webhook_delivery`, `finalize_webhook_delivery`, `get_webhook_delivery`, `list_webhook_deliveries`, `count_retry_capable_deliveries_for_secret`.
- **Capacity Planning & Ceilings (18 methods):** `set_goal_ceiling`, `get_goal_ceiling`, `get_goal_ceiling_config`, `list_goal_ceilings`, `remove_goal_ceiling`, `set_goal_ceiling_enabled`, `set_goal_reservation`, `get_goal_reservation`, `get_goal_reservation_config`, `list_goal_reservations`, `remove_goal_reservation`, `set_goal_reservation_enabled`, `capacity_snapshot`, `explain_goal_eligibility`, etc.
- **Scheduler Event Log (4 methods):** `append_scheduler_event`, `list_scheduler_events`, etc.

### Architectural Assessment
`SQLiteStorage` violates the Interface Segregation Principle. Any consumer wishing to write tests against mock persistence must either mock 142 methods or use `SQLiteStorage` directly with a temporary file.

---

## 6. Cross-Boundary Data Flow: Cognition, Memory, Intelligence & Orchestration (Task 6)

```
                       ┌──────────────────────────────────────────────┐
                       │                ORCHESTRATION                 │
                       │                 (ArionEngine)                │
                       └───────┬──────────────┬──────────────┬────────┘
                               │              │              │
               Task / Context  │              │ Outcome      │ Goal Lifecycle
                     Payloads  │              │ Records      │ Delegation
                               ▼              ▼              ▼
                        ┌─────────────┐┌─────────────┐┌─────────────┐
                        │INTELLIGENCE ││   MEMORY    ││  COGNITION  │
                        └─────────────┘└─────────────┘└─────────────┘
```

### Data Flow Tracing
1. **Orchestration <--> Intelligence:**
   - **Engine -> Planner:** Passes `Goal` (from `state.models`) and `PlanningContext` (from `memory.models`).
   - **Planner -> Engine:** Returns `PlanSchema` (carrying a sequence of `StructuredStep`s).
   - **Boundary Invariant:** `PlanValidator` validates step dependencies, capability names, and schema version. Under ADR-062, action security scopes must be determined by the live `CapabilityRegistry` `ActionSpec`, never blindly trusted from the LLM planner.
2. **Orchestration <--> Memory:**
   - **Engine -> Reflector:** After step completion, engine packages the outcome into an `Episode` (`memory.models.Episode`) and invokes `reflector.reflect(episode)`.
   - **Reflector -> MemoryStore:** Produces a structured `Reflection` (`memory.models.Reflection`) stored in `episodic_memories` and `reflections` tables in `SQLiteMemoryStore`.
   - **Memory -> Engine (Guidance):** `DeterministicMemoryGuidance` evaluates historical reflections to generate `PlanTransformation` proposals.
   - **Hidden Authority Risk:** Memory is defined as strictly *informational* (ADR-012/013). However, `DeterministicMemoryGuidance` can reorder or inject plan steps, crossing the line from passive advice to active orchestration authority.
3. **Orchestration <--> Cognition:**
   - **Engine -> GoalManager:** `ArionEngine` delegates goal creation, progress evaluation, and strategy selection to `GoalManager` (`arion/cognition/goals.py`).
   - **Dual Store Interaction:** `GoalManager` holds references to both `SQLiteStorage` (table `goals`) and `SQLiteCognitiveStore` (table `goal_plans`).
   - **Belief Derivation:** `DeterministicBeliefDeriver` inspects completed episodes in memory to derive semantic and procedural beliefs (`Belief`) stored in `beliefs` table.
4. **Circular Authority in Goal Progress:**
   - `GoalManager.evaluate_progress()` determines goal progress and strategy recommendations.
   - However, `ArionEngine._terminal_goal_status()` also calculates goal completion based on task status.
   - When these two authorities disagree, the engine can enter conflicting state transitions (Issue #79 defect family 4).

---

## 7. Interface Mapping: CLI & APIs to Domain Functions (Task 7)

```
┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐
│     CLI (cli.py)        │  │Approval API (approval_api)│Webhook API (webhook_api)│
└────────────┬────────────┘  └────────────┬────────────┘  └────────────┬────────────┘
             │                            │                            │
             │ Direct Store Calls         │                            │
             │ (Bypassing Engine)         │                            │
             ├────────────────────────────┼────────────────────────────┤
             ▼                            ▼                            ▼
┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐
│       ArionEngine       │  │      SQLiteStorage      │  │     Webhook Worker      │
│ (submit_goal, run_task) │  │  (142 methods, 20 tbls) │  │  (Delivery Outbox Poll) │
└─────────────────────────┘  └─────────────────────────┘  └─────────────────────────┘
```

### Command Routing vs. Runtime Capabilities
Analysis of `arion/interfaces/cli.py` (1,784 LOC) reveals that CLI commands frequently **bypass the engine completely** to query or modify persistence directly:

| CLI Subcommand | Function in `cli.py` | Target Component | Method Called | Architectural Seam Assessment |
|---|---|---|---|---|
| `arion run` | `cmd_run` | `ArionEngine` | `run_prompt` / `run_task` | Valid: routes through orchestration. |
| `arion goals list` | `cmd_goals_list` | `SQLiteStorage` | `storage.list_goals()` | **Bypasses Engine & GoalManager**. |
| `arion tasks` | `cmd_tasks` | `SQLiteStorage` | `storage.list_tasks()` | **Bypasses Engine**. Directly queries SQL. |
| `arion approvals list`| `cmd_approvals_list`| `SQLiteStorage` | `storage.list_requests()`| **Bypasses Engine**. |
| `arion approvals approve` | `cmd_approvals_approve` | `ArionEngine` | `resolve_approval()` | Valid: engine reconciles approval and unpauses task. |
| `arion recovery list` | `cmd_recovery_list`| `SQLiteStorage` | `storage.list_recoveries()`| **Bypasses Engine**. |
| `arion recovery ack` | `cmd_recovery_ack` | `ArionEngine` | `acknowledge_recovery()` | Valid: updates engine recovery fence. |
| `arion locks list` | `cmd_locks_list` | `SQLiteStorage` | `storage.list_mutation_locks()`| **Bypasses Engine**. |
| `arion scheduler status` | `cmd_scheduler_status`| `SQLiteStorage` | `storage.list_work()` | **Bypasses in-memory scheduler**. |

### Webhook API Isolation
`arion/interfaces/webhook_api.py` does not reference or inject `ArionEngine` anywhere. It interacts 100% directly with `SQLiteStorage` for subscriptions, secret keys, and delivery logs.

---

## 8. Duplicated Authority Audit (Task 8)

Static analysis identified six major areas where multiple components make competing decisions on the same state:

### 1. Task & Goal Terminal Truth
- **Site A:** `arion/orchestration/engine.py:_terminal_goal_status` (lines 2066–2079) calculates goal status by aggregating step outcomes.
- **Site B:** `arion/orchestration/engine.py:_complete_task_shared` (lines 3638–3660) independently triggers goal terminal transitions on task completion.
- **Site C:** `arion/cognition/goals.py:GoalManager.evaluate_progress` (lines 310–380) calculates whether a goal is `COMPLETED`, `IN_PROGRESS`, or `BLOCKED`.
- **Site D:** `arion/state/store.py:SQLiteStorage.cas_goal_terminal_fenced` (lines 530–580) enforces terminal CAS fencing in SQL.

### 2. Retry Safety Evaluation
- **Site A:** `arion/capabilities/registry.py:ActionSpec.retry_safe` / `is_declared_retry_safe` declares static metadata.
- **Site B:** `arion/orchestration/engine.py:_execute_with_retries` (lines 4719–4820) checks both `spec.retry_safe` and `spec.idempotent`.
- **Site C:** `arion/orchestration/engine.py:_has_open_recovery` / `_record_recovery_required` gates retry execution based on whether a prior mutation began.

### 3. Resource Identity & Canonicalization
- **Site A:** `arion/resource_identifiers.py:canonical_resource` formats canonical `(kind, value)` pairs.
- **Site B:** `arion/orchestration/resource_set.py:canonical_identities` generates sorted, deduplicated canonical resource tuples.
- **Site C:** `arion/orchestration/engine.py:_lock_canonical` (lines 881–898) parses and normalizes canonical strings using its own split logic.

### 4. Approval Fingerprinting & Matching
- **Site A:** `arion/orchestration/engine.py:_authz_fingerprint` (lines 4667–4678) computes a SHA-256 fingerprint over params and resources.
- **Site B:** `arion/orchestration/engine.py:_legacy_authz_fingerprint` (lines 4679–4684) computes a fallback legacy fingerprint.
- **Site C:** `arion/orchestration/authz.py:ApprovalOutcome.fingerprint` generated during policy evaluation.
- **Site D:** `arion/state/store.py:SQLiteStorage.commit_approval_decision` checks the fingerprint stored in `approval_requests`.

### 5. Plan Currency & Task Fencing
- **Site A:** `arion/orchestration/engine.py:_fence_task_for_superseded_plan` (lines 2165–2200).
- **Site B:** `arion/orchestration/engine.py:_task_matches_latest_plan` / `_task_implements_latest_plan` (lines 2108–2160).
- **Site C:** `arion/state/store.py:claim_task_for_plan` (lines 620–650) enforces plan-version claim in database.

### 6. Dual Schedulers
- **Site A:** `arion/orchestration/scheduler.py:StepScheduler` (in-memory worker threads, `WorkItem`, `WorkStatus`).
- **Site B:** `arion/state/store.py` (`scheduler_work`, `scheduler_instances`, `scheduler_goal_weights`, `scheduler_goal_reservations`) maintaining durable cross-process leases.

---

## 9. Helper Reachability & Dead Code Audit (Task 9)

AST and cross-repository search audited apparently uncalled helpers:

| Symbol | Defined In | Calls in `arion/` | Calls in `tests/` | Status & Architectural Assessment |
|---|---|---:|---:|---|
| `is_within_sandbox` | `capabilities/filesystem.py:126` | 0 | 0 | **CONFIRMED DEAD CODE:** Capabilities use `Path.resolve().is_relative_to()` directly. This helper is completely uncalled. |
| `StepScheduler.cancel_all` | `orchestration/scheduler.py:155` | 0 | 0 | **CONFIRMED DEAD CODE:** Uncalled in runtime or tests. |
| `StepScheduler.workers_count` | `orchestration/scheduler.py:294` | 0 | 0 | **CONFIRMED DEAD CODE:** Uncalled in runtime or tests. |
| `list_webhook_secret_versions` | `state/store.py:4711` | 0 | 0 | **CONFIRMED DEAD CODE:** Admin query never wired to `webhook_api.py` or tested. |
| `AutoApproveHandler` | `orchestration/authz.py:238` | 0 | 1 | **TEST FIXTURE SEAM:** Only instantiated in `tests/test_approval.py`. Never used in production runtime. |
| `Reflector` (ABC) | `memory/reflector.py:22` | 0 | 0 | **UNREFERENCED PROTOCOL:** Defined as a `Protocol`, but implementations (`DeterministicReflector`, `ModelReflector`) duck-type it without subclassing. |
| `canonical_identities` | `orchestration/resource_set.py:88` | 0 | 11 | **UNWIRED SEAM:** Introduced in ADR-061 and thoroughly tested in `test_resource_views.py`, but `engine.py` was never updated to call it; `engine.py` retains its own private `_lock_canonical` method! |
| `unresolved_roles` | `orchestration/resource_set.py:104` | 0 | 2 | **UNWIRED SEAM:** Tested in `test_resource_views.py`, referenced in comments, but never invoked in `authz.py` runtime. |
| `BeliefPersistResult` | `cognition/store.py:46` | 3 (returns) | 0 | **IGNORED RETURN VALUE:** Returned by `persist_belief`, but callers discard the result object. |

---

## 10. Top 10 Structural Simplification Candidates (Task 10)

The following candidates are proposed for evaluation in Phase S1-B. **No implementation or code removal is performed during S1-A.**

### 1. Extract `AdvisoryLockCoordinator` from `ArionEngine`
- **Current:** `ArionEngine` has 27 methods managing advisory locks, SQL wait loops, heartbeats, and waiter queues.
- **Proposed:** Move lock coordination into `arion/orchestration/locks.py:AdvisoryLockCoordinator`. `ArionEngine` retains only high-level calls: `lock_coord.acquire(resource)` / `lock_coord.release(resource)`.
- **Callers:** `_run_task_owned`.
- **Protecting Tests:** `test_mutation_lock_engine.py`, `test_irreversible_mutation_locking.py`, `test_lock_waiting.py`.
- **Risks:** Concurrency regressions; must preserve exact lock lease renewal and heartbeat timing.
- **Smallest Reversible Step:** Draft class interface for `AdvisoryLockCoordinator` without changing runtime calls.

### 2. Decompose `SQLiteStorage` into Cohesive Domain Stores
- **Current:** `SQLiteStorage` is a 5,297-line monolith with 142 methods managing 20 tables.
- **Proposed:** Decompose into modular delegates (`TaskStore`, `ApprovalStore`, `MutationLockStore`, `RecoveryStore`, `SchedulerStore`, `WebhookStore`) sharing a single database connection.
- **Callers:** `ArionEngine`, `cli.py`, `WebhookDeliveryWorker`, `approval_api.py`.
- **Protecting Tests:** `test_persistence.py`, `test_mutation_lock_store.py`, `test_scheduler_leases.py`.
- **Risks:** Transaction rollback regressions across table operations.
- **Smallest Reversible Step:** Map transaction boundaries across all 20 tables to prove modular independence.

### 3. Unify Connection Management Across `state`, `cognition`, and `memory`
- **Current:** Three stores open 3 separate uncoordinated SQLite connections to the same database file.
- **Proposed:** Introduce a single `DatabaseManager` providing connection pooling and coordinated transaction boundaries.
- **Callers:** `bootstrap.build_engine`, all stores.
- **Protecting Tests:** `test_persistence_crash_consistency.py`, `test_concurrency_model.py`.
- **Risks:** SQLite WAL mode locking behavior across concurrent threads.
- **Smallest Reversible Step:** Prototype a shared connection factory in disposable tests.

### 4. Wire `canonical_identities` into `_lock_canonical`
- **Current:** `resource_set.py:canonical_identities` exists and is tested, but `engine.py` reimplements string parsing in `_lock_canonical`.
- **Proposed:** Replace `engine.py:_lock_canonical` with `canonical_identities`.
- **Callers:** `_acquire_mutation_lock`, `_renew_mutation_lock`.
- **Protecting Tests:** `test_resource_views.py`, `test_irreversible_mutation_locking.py`.
- **Risks:** String format mismatch between canonical representation and lock key.
- **Smallest Reversible Step:** Write an equivalence assertion test proving `canonical_identities` produces the exact key expected by `_lock_canonical`.

### 5. Unify Goal Terminal Authority in `GoalManager`
- **Current:** Terminal goal decisions are made independently by `engine._terminal_goal_status`, `engine._complete_task_shared`, and `GoalManager.evaluate_progress`.
- **Proposed:** Establish `GoalManager` as the single authority for goal progress and completion; `engine` executes steps and reports outcomes to `GoalManager`.
- **Callers:** `_complete_task_shared`, `_run_goal_owned`.
- **Protecting Tests:** `test_goal_transition_invariant.py`, `test_latest_plan_completion_authority.py`.
- **Risks:** Gated by Issue #79 P1 correctness work; must not proceed without Agent 3's outcome truth table.
- **Smallest Reversible Step:** Build a unified truth table comparing `engine` vs `GoalManager` verdicts.

### 6. Decouple `state` from `notifications` to Break Circular Package Cycles
- **Current:** `state/store.py` has 14 in-method dynamic imports of `notifications.models`.
- **Proposed:** Move webhook delivery tables and operations into a dedicated store in `arion/notifications/store.py`.
- **Callers:** `WebhookDeliveryWorker`, `WebhookOutboxSink`, `webhook_api.py`.
- **Protecting Tests:** `test_webhook_notifications.py`, `test_webhook_api.py`.
- **Risks:** Zero schema changes; purely module-level organization.
- **Smallest Reversible Step:** Extract webhook SQL queries into a standalone store module.

### 7. Extract `ApprovalWorkflowManager` from `ArionEngine`
- **Current:** 11 approval-related methods in `ArionEngine` handle request generation, fingerprinting, and status reconciliation.
- **Proposed:** Extract into an `ApprovalWorkflowManager` that coordinates with `ApprovalStore`.
- **Callers:** `_run_task_owned`, `resolve_approval`, CLI, ApprovalAPI.
- **Protecting Tests:** `test_approval.py`, `test_approval_api.py`, `test_goal_approval.py`.
- **Risks:** Must preserve ADR-063 approval fingerprinting contracts.
- **Smallest Reversible Step:** Define approval workflow transition matrix.

### 8. Prune Confirmed Unreferenced Dead Code
- **Current:** `is_within_sandbox`, `StepScheduler.cancel_all`, `StepScheduler.workers_count`, and `list_webhook_secret_versions` have zero references across `arion/` and `tests/`.
- **Proposed:** Remove or deprecate in Phase S1-C.
- **Callers:** None.
- **Protecting Tests:** None.
- **Risks:** Zero runtime risk.
- **Smallest Reversible Step:** Flag symbols with deprecation warnings in S1-B.

### 9. Harmonize Dual Schedulers
- **Current:** In-memory `StepScheduler` (`WorkItem`, `WorkStatus`) operates alongside durable `SchedulerRegistry` (`SchedulerWork`, `SchedulerWorkStatus`).
- **Proposed:** Clarify ownership: either `StepScheduler` is strictly an in-memory execution harness for durable work items, or obsolete in-memory structures are removed.
- **Callers:** `engine.py`, `cli.py:cmd_scheduler`.
- **Protecting Tests:** `test_scheduler_leases.py`, `test_multi_process_scheduler.py`.
- **Risks:** Multi-process concurrency and lease heartbeats.
- **Smallest Reversible Step:** Audit whether any production deployment uses `StepScheduler` without durable persistence.

### 10. Clean Up Unused Module-Level Imports
- **Current:** 21 unused imports identified across `capabilities`, `cognition`, `intelligence`, `interfaces`, `memory`, and `state`.
- **Proposed:** Remove unused imports in Phase S1-C.
- **Callers:** None.
- **Protecting Tests:** Full test suite.
- **Risks:** None.
- **Smallest Reversible Step:** Automated removal via `ruff check --select F401`.

---

## 11. Self-Check & Governance Adherence

1. **Production & Test Invariant:** Zero modifications have been made to production code (`arion/**`), test files (`tests/**`), CI workflows (`.github/**`), `pyproject.toml`, or ADRs (`docs/adr/**`).
2. **Immutable Refs:** Neither `main`, `candidate/reliability-2026-12-05`, nor `coordination/30-agent-work-orders-2026-12-05` have been moved, amended, rebased, or force-pushed.
3. **Execution Invariant:** No tests were executed during this investigation; all findings derive from static AST analysis, source code parsing, and Git history at commit `77dad38ed05e4992a471f86c205a626e96ab81a0`.
4. **Session Constraints:** All report deliverables are contained strictly within the role-owned directory `docs/agent_reports/cohort-2026-12/agent-2-arion/` on assigned branch `arena/d94763fc-arion`.
