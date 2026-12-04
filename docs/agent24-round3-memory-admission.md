# Agent 24 — Round 3 Memory Admission, Provenance, and Legacy-Poisoning Audit

- **Agent:** Agent 24 — Memory Admission and Provenance Auditor (Round 3)
- **Date:** 2026-12-04 (UTC)
- **Repository:** `https://github.com/yashmitvats1-hash/Arion`
- **Assigned Isolated Branch:** `arena/ab1896cc-arion` (branched from `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`)
- **Live `main` SHA Inspected:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Live Candidate PRs Inspected Read-Only:**
  - PR #30 (`arena/851b650e-arion` @ `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`, OPEN; cross-tested in disposable detached worktree)
  - PR #29 (`arena/9ec54f5d-arion` @ `865a55c0dc2e7e8ff89a132549929980792de79a`, OPEN; audited for `arion/memory/{guidance,reflector}.py` overlap)
  - Unopened candidate branch `arena/37d122c8-arion` (`0ba6b8e5bb318c39b82f95594d0fa1b0fa39bf23`) and `arena/b359d664-arion` (`0dae803fcc91b075e675a115d5817eb15259fb9a`) inspected for competing memory-promotion hooks.
- **Production Code Changes:** **None (`0` files modified under `arion/`).** Per Global Rule 4 and Agent 24 Restrictions, Agent 6 alone owns production remediation on the execution, verification, cognition, and memory paths. No security, authorization, approval, or verification check was altered or weakened.
- **Executable Regression Suite:** `tests/test_agent24_memory_admission_provenance.py` — **32 deterministic offline test cases** (`9` passing positive/negative safety controls `C-01`–`C-09` + `23` `strict=True` xfail defect gates `M-01`–`M-22`, including `M-08b`).

---

## 1. Status Separation (Global Rule 7)

To prevent any ambiguity between what holds today, what was reproduced, what is partially fixed on unmerged PR #30, and what is proposed for Agent 6:

### 1.1 Confirmed and Reproduced on Live `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0`)
All **23** strict-xfail defect gates in `tests/test_agent24_memory_admission_provenance.py` fail directly on their asserted invariant when run with `--runxfail` (`23 failed, 9 passed`, exit code `1`):
- **False-success promotion from unexecuted/unverified/skipped work:** `M-01` (all-skipped required step), `M-02` (mixed succeeded + required skipped step), `M-03` (`verification=None` unverifiable step), `M-04` (HTTP 500 passing structural key check), `M-05` (vacuous `schema_keys(keys=[])` and error-shaped `{"error": ...}` payloads), `M-06` (`build_guidance_for_episode` falling back to `_first_resource` when 0 steps succeeded), `M-07` (`ModelReflector` / `validate_reflection_dict` accepting hallucinated `"is achievable"` lessons on `failed` episodes), `M-13` (post-restart planning corruption from skipped/unsupported-rename false beliefs), `M-18` (`MemoryConsolidator` merging repeated false-completed episodes into permanent `ConsolidationRecord` rows that `SQLiteMemoryStore.prune` never deletes).
- **Non-terminal `RUNNING` step promotion (`R22-C08`):** `M-19` (`build_episode_from_task` / `episode_outcome_for` admitting `outcome="completed"`, `prefer` guidance, and `"is achievable"` beliefs when a step is still `StepStatus.RUNNING`), `M-20` (`engine.run_task` after restart reading `not pending` as `"every step handled"` when a step is durably `StepStatus.RUNNING`, marking `TaskStatus.COMPLETED` and poisoning SQLite memory).
- **Legacy poisoned memory trusted without revalidation (`R21-C11`):** `M-21` (pre-fix `Episode(outcome="completed")` with `status="skipped"` and `verification["passed"]=[]` lacks `verification["skipped"]` and still mints `prefer` guidance on both `main` and PR #30 `0b00b32`), `M-22` (pre-existing `Belief("... is achievable")` backed by a zero-execution legacy episode stays `ACTIVE` in `CognitiveState.snapshot()` across restarts and drives `StrategySelector` to `"capability_verified"`).
- **Execution & verification errors converted into permission-denial beliefs (`R21-C05`):** `M-08` (ordinary `CapabilityError` on missing file when `PermissionPolicy` allowed the read becomes `"is not permitted by current policy"`), `M-08b` (post-execution verification failure on authorized action also becomes `"is not permitted by current policy"`).
- **Provenance, contradiction & prune integrity defects:** `M-09` (empty `Belief.provenance={}` accepted), `M-10` (intra-task retry verification conflict & event IDs dropped from `Episode.verification`), `M-11` (`SQLiteMemoryStore.prune` deletes episodes/reflections while leaving active `Belief` rows with dangling provenance IDs), `M-12` (contradictory `"not permitted"` and `"is achievable"` beliefs coexist simultaneously `ACTIVE` on the same `(capability, action, resource)` with zero contradiction records; `supersede_belief` has `0` production callers), `M-14` (stop-word-blind `StrategySelector._goal_related` bleeding beliefs across unrelated goals sharing `"on"` or `"is"`).
- **Later verified success failing to correct stale `avoid` (`R21-C12`) & genuine recovery loss:** `M-15` (later genuine verified read of `notes.txt` fails to lift prior failure `avoid` or supersede the negative belief; next `run_goal` skips the working file), `M-16` (denial `avoid` carries no `policy_fingerprint` and continues blocking planning after operator updates `ResourcePolicy` and a verified read succeeds), `M-17` (genuine mid-execution resumed `outcome == "recovered"` episode with all steps verified returns `None` from `build_guidance_for_episode`).

### 1.2 Confirmed Safety Invariants Holding on Both `main` (`77dad38`) and PR #30 (`0b00b32`)
All **9** deterministic control tests (`C-01`–`C-09`) pass on both `main` and PR #30:
- `C-01`: Live authorization denial (`permission.denied`) never invokes the capability and creates zero positive knowledge.
- `C-02`: Ordinary execution failure (`CapabilityError`) creates zero positive knowledge (`prefer` / `"achievable"`).
- `C-03`: Unexecuted tasks (`CREATED`, `PLANNED`, `AWAITING_APPROVAL`) record **zero** episodes, reflections, consolidations, or beliefs.
- `C-04`: Interrupted non-retry-safe mutation (`MutationRecovery(REQUIRED)` / `IN_DOUBT`) records `failed` and never admits positive knowledge.
- `C-05`: Genuine authorized + executed + verified read admits `completed` episode, `prefer` guidance, and grounded `"is achievable"` belief.
- `C-06`: Higher-confidence revision on the exact same `(category, statement)` supersedes the prior revision while keeping `superseded_at` history append-only.
- `C-07`: **Memory-to-Authorization Firewall** — even `1.0`-confidence `"is achievable"` beliefs and poisoned `"completed"` episodes in SQLite cannot grant scope or boundary access after restart (`PermissionPolicy` still denies).
- `C-08`: **Memory-off (`memory=False`) vs Memory-on parity** — with `memory=False`, zero knowledge is recorded and fixing a missing file immediately allows the next goal (`execute_goal` and `run_goal`) to succeed, isolating `M-15` strictly to un-superseded memory guidance.
- `C-09`: **Historical failure preservation** — a later verified success appends a new `completed` episode without deleting or mutating the earlier `failed` episode or its reflection across restarts.

### 1.3 Fixed in Candidate PR #30 (`0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`), Unmerged to `main`
Cross-running our 32-test suite against PR #30's latest Round 2.2 head (`0b00b32`) yields **`9 passed, 17 xfailed (strict), 6 XPASS(strict)`**:
- **6 gates closed at the memory/goal layer on PR #30:** `M-01`, `M-02`, `M-03`, `M-04`, `M-13`, `M-18`. (Note: task-level `TaskStatus.COMPLETED` on skipped steps still remains open in PR #30, as Agent 1's own `ARENA_ROUND_2_2_CONTRACT_MAPPING.md` §2 Clause C3 acknowledges.)
- **17 gates STILL REPRODUCED (`XFAIL`) on PR #30 (`0b00b32`):** `M-05`, `M-06`, `M-07`, `M-08`, `M-08b`, `M-09`, `M-10`, `M-11`, `M-12`, `M-14`, `M-15`, `M-16`, `M-17`, `M-19`, `M-20`, `M-21`, `M-22`.

### 1.4 Proposed for Agent 6 (Not Implemented Here)
Section 6 specifies the exact, minimal, architecture-preserving production repairs for Agent 6 across `arion/memory/{lifecycle,guidance,reflector,reflection_schema,consolidation,retrieval,store}.py`, `arion/cognition/{deriver,models,state,store,strategy}.py`, and `arion/orchestration/engine.py`.

### 1.5 Not Tested / Out of Scope
- Live external LLM provider behavior (`OpenAICompatibleProvider` over real network endpoints) — `M-07` uses an offline `ScriptedModelRouter` stub.
- Live GitHub Actions workflow execution — `.github/workflows` does not yet exist on `main` (`77dad38`); CI creation belongs to Agent 27.

---

## 2. Complete Trace of Memory Admission & Read-Back Paths (Requirement 1)

Every path by which execution state enters durable memory/cognition or re-enters planning was personally inspected on `main` (`77dad38`):

### 2.1 Write / Admission Paths (6 Durable Stores / Tables)

| Path # | Entry Function & Exact Source Location (`main` @ `77dad38`) | Trigger Condition | Durable Table Written | Guard / Defect Identified |
|---|---|---|---|---|
| **W-1** | `ArionEngine._record_memory(task)` (`arion/orchestration/engine.py:5296-5451`) $\to$ `build_episode_from_task` (`arion/memory/lifecycle.py:48-190`) $\to$ `SQLiteMemoryStore.record_episode` (`arion/memory/store.py:269`) | Called at terminal `TaskStatus.COMPLETED` (`engine.py:3010`, `3658`) and `TaskStatus.FAILED` (`engine.py:2934`, `2959`, `3103`, `3430`, `3933`). Never called for `CREATED`/`PLANNED`/`AWAITING_APPROVAL` (`C-03`). | `episodic_memories` (`UNIQUE(task_id)`) | `episode_outcome_for` (`lifecycle.py:25-41`) trusts `task.status == COMPLETED` blindly: skipped steps (`M-01`, `M-02`), `verification=None` (`M-03`), HTTP 500 (`M-04`), vacuous `schema_keys([])` (`M-05`), and non-terminal `RUNNING` steps (`M-19`, `M-20`) all become `outcome="completed"`. |
| **W-2** | `ArionEngine.learn_from_terminal_tasks` (`engine.py:5453-5499`) | Catch-up pass after restart scanning `storage.list_tasks()` where `status in (COMPLETED, FAILED)` and `reflection_id` is absent. | `episodic_memories`, `reflections`, `beliefs`, `consolidations` | Inherits every false-`COMPLETED` task row persisted before crash (including `R22-C08` / `M-20` durable `RUNNING`-step tasks) and promotes them on restart. |
| **W-3** | `DeterministicReflector.reflect` (`arion/memory/reflector.py:43-95`) or `ModelReflector.reflect` (`arion/memory/model_reflector.py:52-92`) $\to$ `SQLiteMemoryStore.record_reflection` (`store.py:456`) | Immediately inside `_record_memory` (`engine.py:5380-5439`). | `reflections` (`UNIQUE(episode_id)`) | `DeterministicReflector` emits `"All planned steps succeeded"` + `"Goal '...' is achievable"` (`confidence="high"`) whenever `episode.outcome == "completed"`. `ModelReflector` calls `validate_reflection_dict` (`reflection_schema.py:56-118`), which checks JSON types/bounds only—allowing `"is achievable"` on `failed` episodes (`M-07`). |
| **W-4** | `ArionEngine._derive_beliefs` (`engine.py:5501-5555`) & `CognitiveState.refresh_from_memory` (`arion/cognition/state.py:80-112`) $\to$ `DeterministicBeliefDeriver.derive` (`arion/cognition/deriver.py:61-99`) $\to$ `SQLiteCognitiveStore.persist_belief` (`arion/cognition/store.py:233`) | Inside `_record_memory` (`engine.py:5442`) and explicit cognitive refresh calls. | `beliefs` (versioned rows; active unique index on `(category, statement) WHERE superseded_at IS NULL`) | (1) Every `avoid` guidance becomes `"not permitted by current policy"` (`M-08`, `M-08b`); (2) Every `Reflection.lesson` becomes a `procedural` belief regardless of `episode.outcome` (`M-07`); (3) Empty `provenance={}` accepted (`M-09`); (4) Uniqueness on `(category, statement)` leaves `"achievable"` and `"not permitted"` simultaneously `ACTIVE` (`M-12`). |
| **W-5** | `ArionEngine._consolidate` (`engine.py:5557-5583`) $\to$ `MemoryConsolidator.consolidate` (`arion/memory/consolidation.py:98-151`) $\to$ `SQLiteMemoryStore.record_consolidation` (`store.py:559`) | Inside `_record_memory` (`engine.py:5445`) when $\ge 2$ episodes share `(outcome, caps, failure_category)` and $\ge 0.5$ goal token overlap. | `consolidations` (`UNIQUE(source_key)`) | Repeated false-`completed` episodes merge into permanent `ConsolidationRecord(category="completed")` rows that `SQLiteMemoryStore.prune` never removes (`store.py:669`) and `refresh_from_memory(include_consolidations=True)` lifts into procedural beliefs (`M-18`). |
| **W-6** | `GoalManager.transition` (`arion/cognition/goals.py:318-336`), `adopt_plan` (`goals.py:677`), and `repair_strategy_outcomes` (`goals.py:1070-1114`) $\to$ `SQLiteCognitiveStore.record_strategy_outcome` (`cognition/store.py:774`) | On terminal `GoalStatus.COMPLETED` / `FAILED` transitions and plan supersession. | `strategy_outcomes` (`UNIQUE(goal_id, plan_version)`) | On `main`, all-skipped goals transition to `GoalStatus.COMPLETED`, recording `outcome="succeeded"` (`M-01`) which `StrategySelector._prefer_from_history` (`strategy.py:350-380`) uses to prefer that strategy on future goals. |

*(Note: `WorldStateMonitor.observe` in `arion/cognition/world_state.py:57` writes `environment_facts`, which currently records system capability lists only—not task outcomes.)*

### 2.2 Read-Back / Planning Influence Paths

1. **Episodic Retrieval (`MemoryRetriever.retrieve`, `arion/memory/retrieval.py:55-120`):** Scores episodes by token/capability overlap + `importance` + outcome boost (`+1.5` for `outcome in ("failed", "denied")`, `0.0` for `"completed"`). Never checks whether `outcome="completed"` episodes actually have `verification["passed"]` or `status="succeeded"` steps.
2. **Guidance Synthesis (`DeterministicMemoryGuidance.build` / `build_guidance_for_episode`, `arion/memory/guidance.py:181-315`):** Maps `denied` $\to$ `avoid(defer)`, `failed` $\to$ `avoid(alternative_action)`, `completed` $\to$ `prefer`, `recovered` $\to$ `None` (`M-17`). Deduplicates per `(category, capability, action, resource)`—keeping **both** `avoid` and `prefer` for the same `(capability, action, resource)` simultaneously (`M-15`, `M-16`).
3. **Plan Transformation (`apply_guidance_to_steps`, `arion/memory/guidance.py:345-445`):** Iterates steps; if `target` matches **any** `avoid`, unconditionally substitutes another `prefer` resource/action or marks `StepStatus.SKIPPED`—even if a **newer** verified `prefer` exists on `target` (`M-15`, `M-16`).
4. **Strategy Selection (`StrategySelector.select`, `arion/cognition/strategy.py:235-345`):** Reads `cognition.list_beliefs(limit=100)` directly from SQLite (`engine.py:5247`) without revalidating source episodes (`M-11`, `M-22`) and matches beliefs to goals via stop-word-blind whitespace split `_goal_related` (`M-14`).

---

## 3. Non-Terminal `RUNNING` Steps & Outcome Matrix (Requirements 2, 3, 4)

Under `max_concurrency >= 2` (`R22-C08`), when step 0 finishes while step 1 is still executing in a worker thread, `_run_step_worker` saves the shared `Task` snapshot (`engine.py:4260-4290`) with `step[0].status = SUCCEEDED` and `step[1].status = RUNNING`. If the process crashes (`os._exit` / `SIGKILL`) before step 1 finishes:

1. **Engine Resume Defect (`M-20`, `arion/orchestration/engine.py:3001-3012` & `3255-3260`):**
   On restart, `_run_task_owned` (and `_run_tasks_owned`) computes:
   ```python
   pending = [i for i, st in enumerate(task.steps) if st.status == StepStatus.PENDING]
   if not pending:
       task.status = TaskStatus.COMPLETED
   ```
   Because `StepStatus.RUNNING != StepStatus.PENDING`, `pending` is `[]`! The engine immediately marks the task `COMPLETED` while `step[1]` is still `StepStatus.RUNNING` (`result=None`, zero `verification.passed` event for step 1), and calls `self._record_memory(task)`.
2. **Memory Lifecycle Defect (`M-19`, `arion/memory/lifecycle.py:25-125` — present on BOTH `main` and PR #30 `0b00b32`):**
   Even on PR #30 (`0b00b32`), `skipped_steps_of(task)` checks `s.status == StepStatus.SKIPPED` and `unverifiable_steps_of(task)` checks `s.status == StepStatus.SUCCEEDED and ...`. A step in `StepStatus.RUNNING` or `StepStatus.PENDING` matches **neither** helper! Thus `episode_outcome_for` returns `"completed"` (or `"recovered"`), `DeterministicReflector` writes `"All planned steps succeeded"` + `"Goal '...' is achievable"`, `build_guidance_for_episode` emits `prefer` (for step 0, or via `_first_resource` fallback for step 1 if step 0 had no resource!), and `DeterministicBeliefDeriver` persists `"is achievable"` beliefs (`0.9` procedural, `0.675` semantic).

### Complete Outcome-to-Memory Behavior Audit Matrix

| Execution / Step State | Tested By | Current `main` (`77dad38`) Memory Result | PR #30 (`0b00b32`) Memory Result | Required Contract Warrant & Result |
|---|---|---|---|---|
| Task `CREATED` / `PLANNED` / `AWAITING_APPROVAL` (`Not run`) | `C-03` | `0` episodes, `0` beliefs (**SAFE**) | `0` episodes, `0` beliefs (**SAFE**) | **Tier `W0`:** Zero episodes, guidance, or beliefs. |
| Policy / Approval `DENIED` (`attempts == 0`) | `C-01`, `M-16` | `outcome="denied"`, `avoid(defer)`, `"not permitted"` belief (no policy hash: `M-16`) | Same (`M-16` open) | **Tier `W1`:** `denied` episode + policy-fingerprinted `avoid(defer)` + policy-scoped belief; zero positive knowledge. |
| Step `SKIPPED` (all required or partial required) | `M-01`, `M-02`, `M-18` | **DEFECT:** `outcome="completed"`, `prefer`, `"achievable"` belief + permanent consolidation | `outcome="failed"` (`skipped_work`); zero positive knowledge (inflates `importance=0.7`) | **Tier `W0`:** Non-positive episode (`incomplete`/`failed` with `importance <= 0.4`); zero `prefer`, zero `avoid`, zero `"achievable"` belief. |
| Non-terminal `RUNNING` or `PENDING` step at task end (`R22-C08`) | `M-19`, `M-20` | **DEFECT:** `TaskStatus.COMPLETED` $\to$ `outcome="completed"`, `prefer`, `"achievable"` | **DEFECT:** Still `COMPLETED` $\to$ `outcome="completed"`, `prefer`, `"achievable"` | **Tier `W0`/`W2`:** Never `COMPLETED`; retry-safe `RUNNING` resets to `PENDING` on resume; memory refuses `completed`/`recovered` if any step $\notin \{SUCCEEDED, optional\_SKIPPED\}$. |
| `IN_DOUBT` interrupted non-idempotent mutation (`MutationRecovery(REQUIRED)`) | `C-04` | `outcome="failed"`, `avoid`, zero positive knowledge (**SAFE** for positive gate; `M-08` mislabels belief) | Same (`M-08` open) | **Tier `W2`:** Fenced `in_doubt`/`failed` episode; `defer` fence advisory; zero positive knowledge; never `"not permitted by policy"`. |
| Ordinary `CapabilityError` (`FAILED`, policy allowed) | `C-02`, `M-08` | `outcome="failed"`, `avoid`; **DEFECT `M-08`:** `"not permitted by current policy"` belief | Same (`M-08` open) | **Tier `W3`:** `failed` episode, `avoid(alternative_action)` superseding older `prefer`, `"failed during execution"` belief (never permission belief). |
| Post-execution `verification.failed` (`FAILED`) | `M-08b`, `M-10` | `outcome="failed"`; **DEFECT `M-08b`:** `"not permitted"` belief; retry conflict lost (`M-10`) | Same (`M-08b`, `M-10` open) | **Tier `W3`:** `failed` episode with `verification.failed` event IDs + attempt history; `"verification failed"` belief. |
| `UNVERIFIABLE` (`verification=None`, `schema_keys([])`, HTTP 500, `{"error":...}`) | `M-03`, `M-04`, `M-05` | **DEFECT:** All 3 admit `outcome="completed"`, `prefer`, `"achievable"` | `M-03`, `M-04` fixed; **DEFECT `M-05` still open** | **Tier `W3`:** Fail-closed verification; zero `prefer`, zero `"achievable"` belief. |
| Genuine `SUCCEEDED` + non-vacuous `verification.passed` (normal & `recovered`) | `C-05`, `M-15`, `M-17` | `completed` admits `prefer` (`C-05`), fails to lift prior `avoid` (`M-15`); `recovered` drops `prefer` (`M-17`) | Same (`M-15`, `M-17` open) | **Tier `W4`:** Admits `prefer` (for both `completed` and `recovered`), `"is achievable"` belief, and supersedes older `avoid` / negative belief on same `(cap, act, res)`. |

---

## 4. Legacy-Memory Poisoning Report (`R21-C11` — Requirements 5, 6, 7)

### 4.1 Are Old `completed` Episode Labels Trusted Without Revalidation?
**YES — Confirmed and Reproduced (`M-06`, `M-21`, `M-22`) on BOTH `main` (`77dad38`) and PR #30 (`0b00b32`).**

Before PR #30's `30f0dee` commit, Arion persisted episodes for skipped, unverifiable, and unsupported-intent tasks with:
```python
Episode(
    outcome="completed",
    plan_summary=[{"index": 0, "capability": "filesystem.read", "action": "read", "status": "skipped", ...}],
    actions=[{"capability": "filesystem.read", "action": "read", "status": "skipped", "attempts": 0}],
    resources=[{"step": 0, ..., "resource": "legacy_ghost.txt", "status": "skipped"}],
    verification={"passed": [], "failed": [], "policies": {"0": "schema_keys"}, "unverifiable": []},
)
```
Notice two critical structural facts about these legacy SQLite rows:
1. **`verification` has NO `"skipped"` key** (that key did not exist when the row was written), and `"unverifiable"` is `[]` (because `unverifiable_steps_of` only checked `s.status == StepStatus.SUCCEEDED`).
2. **`resources[0]["status"]` IS `"skipped"`, `actions[0]["attempts"]` IS `0`, and `verification["passed"]` IS `[]`**, so the row itself contains clear proof that zero steps executed or verified!

### 4.2 Why Both `main` and PR #30 Fail on Legacy Poisoned Memory
1. **Poisoned Episode $\to$ `prefer` Guidance (`M-06`, `M-21`):**
   In `arion/memory/guidance.py` (even on PR #30 `0b00b32`, lines 252–275):
   ```python
   if episode.outcome == "completed":
       v = episode.verification or {}
       if v.get("skipped") or v.get("unverifiable"):
           return None
       entry = _first_successful_resource(episode)
       resource = entry.get("resource") if entry else _first_resource(episode)
   ```
   - `v.get("skipped")` is `None` and `v.get("unverifiable")` is `[]` $\to$ PR #30's guard **passes**!
   - `_first_successful_resource(episode)` returns `None` (because `resources[0]["status"] == "skipped"`).
   - Line 260 immediately falls back to `_first_resource(episode)`, which returns `"legacy_ghost.txt"` **without checking `status`**!
   - Result: `build_guidance_for_episode` mints `MemoryGuidance(category="prefer", resource="legacy_ghost.txt", reason="prior success")`. On any future goal where another file fails, `apply_guidance_to_steps` substitutes `"legacy_ghost.txt"` into the plan!
2. **Legacy Episode with `status="succeeded"` under Vacuous Policy (`R21-C07` + `R21-C11`):**
   Legacy episodes written for `F04` HTTP 500 or `M-05` `schema_keys(keys=[])` have `outcome="completed"` and `verification={"passed": [0], "policies": {"0": "non_empty"}}` or `{"0": None}`. Neither `MemoryRetriever` nor `build_guidance_for_episode` checks whether the recorded verification policy for `step` is an authoritative non-vacuous policy.
3. **Poisoned Legacy `Belief` $\to$ `capability_verified` Strategy (`M-22`):**
   In `arion/cognition/store.py:400-445` (`list_beliefs`) and `arion/orchestration/engine.py:5247`:
   - `CognitiveState.snapshot()` and `engine._build_planning_context` load `ACTIVE` rows from `beliefs` directly by SQL `WHERE superseded_at IS NULL` **without joining or revalidating `provenance["episode_ids"]`** against `SQLiteMemoryStore`.
   - Even when `ep_legacy_poison_b` is sitting in `episodic_memories` with `actions=[{"status": "skipped", "attempts": 0}]` and `verification["passed"] == []` (or has been pruned entirely, `M-11`), `Belief("filesystem.read/read on 'notes.txt' is achievable", confidence=0.9)` remains `ACTIVE` and causes `StrategySelector.select` (`arion/cognition/strategy.py:293-301`) to short-circuit to `Strategy(name="capability_verified")`.
4. **Poisoned `ConsolidationRecord` (`M-18`):**
   `consolidations` rows created from legacy false-completed episodes carry `category="completed"` and `merged_lesson="Goal '...' is achievable..."`, survive `SQLiteMemoryStore.prune` forever, and re-mint procedural beliefs whenever `refresh_from_memory(include_consolidations=True)` runs.

---

## 5. Authoritative Memory Promotion Invariant Specification (Requirement 12)

This contract defines the mandatory invariants that `arion/memory/` and `arion/cognition/` must enforce. It preserves the existing SQLite tables and five-layer cognitive facade without adding autonomy or touching `authz.py`.

### Invariant `MP-0` — Epistemic Evidence Hierarchy (Warrant Tiers `W0`–`W4`)
Every step and episode is evaluated by its **underlying execution and verification evidence**, never by its label alone:
- **`W0` (Not Executed):** Task in `CREATED`/`PLANNING`/`PLANNED`/`AWAITING_APPROVAL`, or step in `PENDING`/`RUNNING`/`SKIPPED`/`NOT_RUN` (`attempts == 0` or non-terminal).
- **`W1` (Authorization Denied):** `permission.denied` or `approval.denied` recorded (`attempts == 0`), bound to `policy_fingerprint`.
- **`W2` (In-Doubt / Interrupted Mutation):** Non-retry-safe step interrupted after pre-mutation intent without corroborated completion (`MutationRecovery(REQUIRED)`).
- **`W3` (Executed Failure or Unverifiable):** Capability ran (`attempts >= 1`) and raised an error, failed verification (`verification.failed`), returned `ok is False` / HTTP $\ge 400$, or used a vacuous/missing verification policy (`policy in (None, "", "none")` or `schema_keys` with empty `keys`).
- **`W4` (Independently/Authoritatively Verified Execution):** Step has `status == "succeeded"`, `attempts >= 1`, `step_index in verification["passed"]`, `step_index not in verification["unverifiable"]`, `step_index not in verification["failed"]`, and `verification["policies"][str(step_index)]` is a non-vacuous registered verification policy.

### Invariant `MP-1` — Episode Admission & Non-Terminal Step Fence
1. **Zero memory for unexecuted tasks (`C-03`):** Tasks in `CREATED`, `PLANNING`, `PLANNED`, or `AWAITING_APPROVAL` produce zero episodes.
2. **Every step must be terminal for positive outcome (`M-19`, `M-20`):** `episode_outcome_for(task, events)` MUST return `"failed"` (with typed `failures` category `"incomplete_execution"` / `"skipped_work"` / `"unverified"`) if `not task.steps` OR **any** required step has `status != StepStatus.SUCCEEDED` (explicitly catching `StepStatus.RUNNING`, `StepStatus.PENDING`, `StepStatus.SKIPPED`, `StepStatus.FAILED`) OR `unverifiable_steps_of(task)` is non-empty.
3. **Optional-step isolation (`R21-C03` compatibility):** Once Agent 6 adds `PlanStep.required: bool = True`, an explicitly optional step (`required=False`) with `StepStatus.SKIPPED` does not force `episode.outcome = "failed"` **provided** at least one required step achieved `W4` and all required steps achieved `W4`; however, the optional skipped step MUST still be listed in `verification["skipped"]` and MUST NEVER generate `prefer` or `avoid` guidance.
4. **Salience cap on non-execution outcomes:** Episodes whose only non-successes are in `NON_EXECUTION_FAILURE_CATEGORIES` (`"skipped_work"`, `"unverified"`, `"incomplete_execution"`) MUST receive `importance <= 0.4` and MUST NOT receive the `+1.5` execution-failure boost in `MemoryRetriever.retrieve` (`arion/memory/retrieval.py:88-93`).
5. **Audit & retry conflict retention (`M-10`):** `Episode.verification` MUST record `event_ids` (from `verification.passed`/`failed`) and per-attempt `attempt_history` when `step.attempts > 1` so an attempt-1 failure followed by an attempt-2 pass remains auditable.

### Invariant `MP-2` — Legacy Episode Revalidation Gate (`R21-C11` / `M-06`, `M-21`)
A stored `Episode` (including legacy rows loaded from SQLite) is **warranted as positive (`is_warranted_positive_episode(ep)`)** iff ALL of the following hold on its internal evidence:
1. `ep.outcome in ("completed", "recovered")`;
2. `ep.plan_summary` is non-empty, and **every** required step in `ep.plan_summary` has `status == "succeeded"` (and for optional steps, `status in ("succeeded", "skipped")` with at least one `"succeeded"` required step);
3. Every action in `ep.actions` corresponding to a `"succeeded"` step has `attempts >= 1`;
4. `not ep.verification.get("skipped")` (or only optional steps), `not ep.verification.get("unverifiable")`, `not ep.verification.get("failed")`, and `ep.verification.get("passed")` is non-empty and covers every required step index;
5. For every step index `idx` in `ep.verification.get("passed", [])`, `ep.verification.get("policies", {}).get(str(idx))` is non-empty and not `"none"`.

**Hard Rule:** Any `Episode` labeled `outcome="completed"` or `"recovered"` that fails `is_warranted_positive_episode(ep)` is classified as **`CONTAMINATED_LEGACY`** at read time:
- `build_guidance_for_episode(ep)` MUST return `None` (never `prefer`, never `_first_resource(ep)` fallback — closing `M-06` and `M-21`).
- `MemoryConsolidator.consolidate` MUST exclude it from `"completed"` consolidations (closing `M-18`).
- `DeterministicReflector` / `ModelReflector` (`validate_reflection_dict`) MUST reject positive achievement claims on any episode failing `is_warranted_positive_episode` (closing `M-07`).

### Invariant `MP-3` — Permission-Belief Firewall (`R21-C05` / `M-08`, `M-08b`)
1. A belief claiming `"<cap>/<act> on <res!r> is not permitted by current policy"` MAY be derived **only** when `ep.outcome == "denied"` AND `bool(ep.authorization.get("denials"))` is `True`.
2. When `g.category == "avoid"` derives from `ep.outcome == "failed"`, `DeterministicBeliefDeriver` MUST inspect `ep.failures`:
   - Verification failure (`category == "verification"` or `ep.verification.get("failed")`): `"<cap>/<act> on <res!r> failed verification"`.
   - Capability/execution error: `"<cap>/<act> on <res!r> failed during execution (<category>)"`.
3. `NON_EXECUTION_FAILURE_CATEGORIES` (`skipped_work`, `unverified`, `incomplete_execution`) emit **no** resource `avoid` belief.

### Invariant `MP-4` — Belief Provenance Revalidation & Contradiction Supersession (`R21-C11`, `R21-C12` / `M-09`, `M-11`, `M-12`, `M-15`, `M-16`, `M-22`)
1. **Mandatory non-empty provenance (`M-09`):** `Belief._validate_provenance` MUST reject empty `provenance={}` unless at least one of `episode_ids` or `consolidation_ids` is non-empty.
2. **Read-time provenance revalidation (`M-11`, `M-22`):** Before `CognitiveState.snapshot()` or `engine._build_planning_context` supplies active beliefs to `StrategySelector`:
   - Each positive `"is achievable"` belief MUST have at least one cited `episode_id` present in `MemoryStore` that passes `is_warranted_positive_episode(ep)` (or a `consolidation_id` whose surviving source episodes pass `is_warranted_positive_episode`).
   - Any belief whose source episodes were all pruned (`M-11`) or fail `is_warranted_positive_episode` (`M-22`) is excluded from active planning/strategy selection and superseded as `"invalidated_provenance"`.
3. **Later verified success corrects earlier `avoid` and supersedes contradicting beliefs while preserving history (`R21-C12` / `M-12`, `M-15`, `M-16`, `C-09`):**
   - **Guidance layer (`arion/memory/guidance.py`):** Each `MemoryGuidance` carries `episode_created_at` (or monotonic episode sequence). In `DeterministicMemoryGuidance.build`, for any `(capability, action, resource)`, if a `W4`-warranted `prefer` (from either `"completed"` or `"recovered"`, closing `M-17`) has a strictly newer timestamp/rowid than an `avoid` on the exact same `(capability, action, resource)`, the older `avoid` is **superseded** (omitted from active `avoid` list; recorded as `informational` correction metadata). Conversely, a strictly newer `W1`/`W3` `avoid` supersedes an older `prefer`.
   - **Belief layer (`arion/cognition/store.py`):** When `persist_belief` inserts a `W4`-backed `"<cap>/<act> on <res!r> is achievable"` belief, it atomically sets `superseded_at = now` (`supersede_belief`) on any older active negative belief (`"failed during execution"`, `"failed verification"`, or `"not permitted by current policy"`) targeting the exact same `(cap, act, res)`, and vice versa when a newer failure/denial occurs after a prior success.
   - **Historical preservation (`C-09`):** Episodic rows in `episodic_memories`, `reflections`, and superseded rows in `beliefs` (`include_superseded=True`) are **never deleted or mutated** by correction.
4. **Stop-word-safe belief-to-goal matching (`M-14`):** `StrategySelector._goal_related` MUST tokenize with regex `[a-z0-9_./-]+`, strip English stop words and belief-template boilerplate (`{"on", "is", "not", "permitted", "by", "current", "policy", "achievable", "goal", "with", "the", "capability", "set", "failed", "during", "execution", "verification"}`), and require overlap on a substantive resource/domain token.

---

## 6. Concrete Implementation Recommendations for Agent 6

Agent 6 can close all memory-admission, provenance, and legacy-poisoning defects (`R21-C05`, `R21-C11`, `R21-C12`, plus `M-05`–`M-22`) cleanly on top of PR #30's foundation in **7 targeted edits** without touching `authz.py` or changing SQLite table schemas:

1. **`arion/memory/lifecycle.py` (`M-19`, `M-10`, `M-16`):**
   - Add `non_terminal_steps_of(task) -> list[int]` returning `[s.index for s in task.steps if s.status in (StepStatus.PENDING, StepStatus.RUNNING)]`.
   - In `episode_outcome_for`: if `not task.steps` or `non_terminal_steps_of(task)` or required `skipped_steps_of(task)` or `unverifiable_steps_of(task)`, never return `"completed"` or `"recovered"`.
   - Add `is_warranted_positive_episode(episode: Episode) -> bool` implementing Invariant `MP-2` (verifying `plan_summary` step statuses, `actions` `attempts >= 1`, non-empty `verification["passed"]` covering required steps, and non-vacuous `verification["policies"]`).
   - Lower `_importance_for` on `skipped_work` / `unverified` episodes to `0.35` so unexecuted skips do not outrank real executions.
   - Include `event_ids` and retry `attempt_history` in `Episode.verification`, and `policy_fingerprint` in `Episode.authorization["denials"]`.
2. **`arion/orchestration/engine.py` (`M-05`, `M-20`):**
   - In `_run_task_owned` (`~L3001`) and `_run_tasks_owned` (`~L3255`): before entering the completion branch, check for any `StepStatus.RUNNING` step; if retry-safe and no unsettled mutation intent exists, reset to `StepStatus.PENDING` so it re-executes and verifies; otherwise fence/fail. Require `all(s.status == StepStatus.SUCCEEDED or (not s.required and s.status == StepStatus.SKIPPED) for s in task.steps)` for `TaskStatus.COMPLETED`.
   - In `_verify` (`~L5076`): reject `schema_keys` when `not keys` (`ok = False`), and fail verification before structural checks if `isinstance(result, dict) and (result.get("ok") is False or "error" in result)`.
3. **`arion/memory/guidance.py` & `arion/memory/retrieval.py` (`M-06`, `M-15`, `M-16`, `M-17`, `M-21`):**
   - In `build_guidance_for_episode`: handle `episode.outcome in ("completed", "recovered")` (`M-17`), gate on `is_warranted_positive_episode(episode)` (`M-21`), and **delete the `_first_resource(episode)` fallback** on line 260 (`if entry is None: return None`, closing `M-06`).
   - In `MemoryRetriever.retrieve`: retrieve sufficient recent episodes without letting older `failed` salience crowd out newer `completed` episodes on the same resource, and skip the `+1.5` failure boost for `NON_EXECUTION_FAILURE_CATEGORIES`.
   - In `DeterministicMemoryGuidance.build`: attach `episode.created_at` (and tie-break by episode order) so for each `(capability, action, resource)`, only the **latest** warranted polarity (`prefer` vs `avoid`) remains active (`M-15`, `M-16`), recording superseded items in provenance.
4. **`arion/memory/reflection_schema.py` & `arion/memory/consolidation.py` (`M-07`, `M-18`):**
   - Pass `episode_outcome` / `is_warranted_positive_episode(episode)` into `validate_reflection_dict`; reject `"is achievable"` / `"all planned steps succeeded"` when the episode is not warranted positive (`M-07`).
   - Filter `find_consolidation_candidates` so `"completed"` groups only include episodes passing `is_warranted_positive_episode` (`M-18`).
5. **`arion/cognition/deriver.py` (`M-08`, `M-08b`, `M-07`):**
   - Split `if g.category == "avoid":` into `if ep.outcome == "denied" and ep.authorization.get("denials"):` (`"is not permitted by current policy"`) vs `else:` (`"failed during execution (...)"` / `"failed verification"`).
   - Only lift `Reflection.lesson` into an `"achievable"` procedural belief when `is_warranted_positive_episode(ep)` holds.
6. **`arion/cognition/models.py`, `arion/cognition/state.py`, `arion/cognition/store.py` (`M-09`, `M-11`, `M-12`, `M-22`):**
   - Require non-empty `episode_ids` or `consolidation_ids` in `Belief._validate_provenance` (`M-09`).
   - Parse `(capability, action, resource)` subject on resource semantic beliefs in `SQLiteCognitiveStore.persist_belief` so a newer verified `"is achievable"` belief atomically supersedes (`superseded_at = now`) an active `"failed..."` / stale `"not permitted..."` belief on the same `(capability, action, resource)` and vice versa (`M-12`, `M-15`, `M-16`).
   - Add a read-time provenance filter in `CognitiveState.valid_active_beliefs()` (used by `snapshot()` and `engine._build_planning_context`) that quarantines/supersedes any `"achievable"` belief whose `episode_ids` are missing from `MemoryStore` (`M-11`) or fail `is_warranted_positive_episode` (`M-22`).
7. **`arion/cognition/strategy.py` (`M-14`):**
   - Replace `set(goal.lower().split())` in `_goal_related` (`strategy.py:398-402`) with stop-word-filtered alphanumeric/path token matching excluding belief-template boilerplate words.

---

## 7. Complete Inventory of 32 Executable Test Cases (`tests/test_agent24_memory_admission_provenance.py`)

| Test # | ID | Pytest Function Name | Kind | `main` (`77dad38`) | PR #30 (`0b00b32`) | Defect / Invariant Verified |
|---|---|---|---|---|---|---|
| 1 | `M-01` | `test_m01_skipped_required_step_must_not_create_positive_knowledge` | Gate (`xfail`) | `XFAIL` | `XPASS` | All-skipped required step $\to$ false `completed` episode, `prefer`, `"achievable"` belief, `"succeeded"` `strategy_outcome` |
| 2 | `M-02` | `test_m02_partial_required_skip_must_not_mint_goal_achievable_knowledge` | Gate (`xfail`) | `XFAIL` | `XPASS` | Mixed succeeded + skipped required step $\to$ false `"Goal ... is achievable"` procedural belief |
| 3 | `M-03` | `test_m03_unverifiable_step_must_not_create_positive_knowledge` | Gate (`xfail`) | `XFAIL` | `XPASS` | `verification=None` (`unverifiable=[0]`) $\to$ false `completed` episode, `prefer`, `"achievable"` |
| 4 | `M-04` | `test_m04_http_500_unverified_semantic_outcome_must_not_create_positive_knowledge` | Gate (`xfail`) | `XFAIL` | `XPASS` | HTTP 500 passing `schema_keys(['status','body'])` $\to$ false `prefer` & `"achievable"` |
| 5 | `M-05` | `test_m05_vacuous_schema_keys_on_error_observation_must_not_mint_positive_knowledge` | Gate (`xfail`) | `XFAIL` | `XFAIL` | `schema_keys(keys=[])` on `{"error": "not found", "ok": False}` (`R21-C07`) $\to$ false positive knowledge |
| 6 | `M-06` | `test_m06_completed_episode_without_succeeded_resource_must_not_fallback_to_prefer` | Gate (`xfail`) | `XFAIL` | `XFAIL` | `_first_resource` fallback mints `prefer` for skipped resource when `verification={}` |
| 7 | `M-07` | `test_m07_model_reflector_success_claim_on_failed_episode_must_be_rejected_or_capped` | Gate (`xfail`) | `XFAIL` | `XFAIL` | `ModelReflector` JSON-shape-only check promotes hallucinated `"achievable"` on `failed` episode |
| 8 | `C-01` | `test_control_authorization_denied_creates_no_positive_knowledge_and_never_executes` | Control | `PASS` | `PASS` | Live `permission.denied` invokes 0 capabilities and creates 0 positive records |
| 9 | `C-02` | `test_control_execution_failure_creates_no_positive_knowledge` | Control | `PASS` | `PASS` | Runtime `CapabilityError` creates 0 positive records |
| 10 | `C-03` | `test_control_unexecuted_created_or_awaiting_approval_task_records_zero_memory` | Control | `PASS` | `PASS` | `CREATED`, `PLANNED`, and `AWAITING_APPROVAL` tasks write 0 episodes/beliefs |
| 11 | `C-04` | `test_control_interrupted_in_doubt_mutation_records_failed_not_positive_knowledge` | Control | `PASS` | `PASS` | Interrupted non-retry-safe mutation (`MutationRecovery(REQUIRED)`) writes 0 positive records |
| 12 | `C-05` | `test_control_genuine_verified_success_admits_positive_knowledge` | Control | `PASS` | `PASS` | Genuine verified read admits `completed` episode, `prefer`, and grounded `"achievable"` belief |
| 13 | `M-08` | `test_m08_execution_error_must_not_create_permission_belief` | Gate (`xfail`) | `XFAIL` | `XFAIL` | Ordinary `CapabilityError` misclassified as `"is not permitted by current policy"` (`R21-C05`) |
| 14 | `M-08b` | `test_m08b_verification_failure_must_not_create_permission_belief` | Gate (`xfail`) | `XFAIL` | `XFAIL` | Authorized step failing `non_empty` verification misclassified as `"not permitted by current policy"` |
| 15 | `M-09` | `test_m09_belief_without_provenance_evidence_must_be_rejected` | Gate (`xfail`) | `XFAIL` | `XFAIL` | Empty `Belief.provenance={}` accepted and persisted across restarts |
| 16 | `M-10` | `test_m10_episode_retains_retry_verification_conflict_and_event_provenance` | Gate (`xfail`) | `XFAIL` | `XFAIL` | Retry attempt-1 verification failure + event IDs lost in `Episode.verification` |
| 17 | `M-11` | `test_m11_pruning_source_episodes_leaves_dangling_active_belief_provenance` | Gate (`xfail`) | `XFAIL` | `XFAIL` | `SQLiteMemoryStore.prune` orphans active `Belief.provenance["episode_ids"]` |
| 18 | `M-12` | `test_m12_contradictory_beliefs_on_same_subject_coexist_without_contradiction_record` | Gate (`xfail`) | `XFAIL` | `XFAIL` | `"not permitted"` and `"is achievable"` coexist `ACTIVE` on same resource with 0 contradiction history |
| 19 | `C-06` | `test_control_same_statement_higher_confidence_supersedes_preserving_history` | Control | `PASS` | `PASS` | Higher-confidence identical `(category, statement)` supersedes prior row & preserves history |
| 20 | `M-13` | `test_m13_false_positive_knowledge_from_skipped_work_corrupts_post_restart_planning` | Gate (`xfail`) | `XFAIL` | `XPASS` | Skipped/F01-rename false beliefs survive restart and trigger `capability_verified` |
| 21 | `M-14` | `test_m14_stopword_blind_belief_matching_bleeds_across_unrelated_goals_after_restart` | Gate (`xfail`) | `XFAIL` | `XFAIL` | Stop-word `"on"` in belief hijacks unrelated goal in `StrategySelector._goal_related` after restart |
| 22 | `C-07` | `test_control_poisoned_memory_and_beliefs_never_grant_authorization_after_restart` | Control | `PASS` | `PASS` | Poisoned `1.0`-confidence SQLite episode + belief never bypass `PermissionPolicy` after restart |
| 23 | `M-15` | `test_m15_later_genuine_success_must_supersede_prior_failure_and_unblock_planning` | Gate (`xfail`) | `XFAIL` | `XFAIL` | Later verified read fails to lift earlier `avoid` (`R21-C12`); next `run_goal` skips working file |
| 24 | `M-16` | `test_m16_policy_grant_and_verified_success_must_retire_stale_denial_belief_and_avoid` | Gate (`xfail`) | `XFAIL` | `XFAIL` | Policy update + verified read fails to lift obsolete denial `avoid` |
| 25 | `M-18` | `test_m18_false_completed_episodes_consolidate_into_permanent_belief_surviving_prune` | Gate (`xfail`) | `XFAIL` | `XPASS` | Repeated false-completed episodes merge into unprunable `ConsolidationRecord` |
| 26 | `M-17` | `test_m17_genuine_recovered_verified_success_admits_positive_knowledge` | Gate (`xfail`) | `XFAIL` | `XFAIL` | Genuine mid-execution `recovered` verified success returns `None` from `build_guidance_for_episode` |
| 27 | `M-19` | `test_m19_non_terminal_running_step_in_task_must_never_admit_completed_episode_or_positive_knowledge` | Gate (`xfail`) | `XFAIL` | `XFAIL` | `R22-C08` memory layer: `StepStatus.RUNNING` in `build_episode_from_task` admits `completed` + `prefer` + `"achievable"` |
| 28 | `M-20` | `test_m20_resume_with_durable_running_step_completes_task_and_poisons_memory_across_restart` | Gate (`xfail`) | `XFAIL` | `XFAIL` | `R22-C08` engine+restart: `run_task` completes task with durable `RUNNING` step and poisons SQLite memory |
| 29 | `M-21` | `test_m21_legacy_completed_episode_label_trusted_without_revalidation_poisons_post_restart_planning` | Gate (`xfail`) | `XFAIL` | `XFAIL` | `R21-C11a`: Legacy pre-fix `completed` episode (`status="skipped"`, no `verification["skipped"]`) mints `prefer` after restart |
| 30 | `M-22` | `test_m22_legacy_poisoned_belief_trusted_without_episode_revalidation_drives_capability_verified` | Gate (`xfail`) | `XFAIL` | `XFAIL` | `R21-C11b`: Legacy poisoned `"achievable"` belief backed by zero-execution episode stays active & selects `capability_verified` |
| 31 | `C-08` | `test_control_c08_memory_disabled_records_zero_knowledge_and_succeeds_after_prior_failure` | Control | `PASS` | `PASS` | `memory=False` (`execute_goal` & `run_goal`) records 0 knowledge and completes once missing file is created |
| 32 | `C-09` | `test_control_c09_later_verified_success_preserves_historical_failed_episode_and_reflection` | Control | `PASS` | `PASS` | Later verified success preserves historical `failed` episode + reflection intact across restart |

---

## 8. Execution Evidence & Environment (Global Rule 8)

- **Environment:** Local sandbox Linux x86_64, `Python 3.11.2`, `pytest 9.2.0` (`.venv` editable install). **All runs below are local executions; no GitHub Actions workflow currently exists on `main` (`77dad38`).**
- **Commands & Exact Outputs:**
  1. **Agent 24 32-test suite on `arena/ab1896cc-arion` (base `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`):**
     ```bash
     .venv/bin/python -m pytest tests/test_agent24_memory_admission_provenance.py -ra -p no:cacheprovider
     ```
     **Result:** `32 collected: 9 passed, 23 xfailed (strict), 0 failed` (`exit 0`, `3.76s`).
  2. **Direct baseline failure proof (`--runxfail`) on `arena/ab1896cc-arion`:**
     ```bash
     .venv/bin/python -m pytest tests/test_agent24_memory_admission_provenance.py --runxfail -ra --tb=line -p no:cacheprovider
     ```
     **Result:** `32 collected: 23 failed, 9 passed` (`exit 1`, `3.11s` — every strict xfail gate fails directly on its asserted defect).
  3. **Read-only cross-evaluation against PR #30 latest head (`0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`):**
     ```bash
     PYTHONPATH=/tmp/arion-pr30-r3 .venv/bin/python -m pytest /tmp/arion-pr30-r3/tests/test_agent24_memory_admission_provenance.py -ra -p no:cacheprovider
     ```
     **Result:** `32 collected: 9 passed, 17 xfailed (strict), 6 XPASS(strict)` (`exit 1` due to 6 strict XPASSes `M-01`, `M-02`, `M-03`, `M-04`, `M-13`, `M-18`; 17 defects remain open on PR #30).
  4. **Combined 19-file memory, learning & cognition regression verification:**
     ```bash
     .venv/bin/python -m pytest tests/test_memory.py tests/test_memory_lifecycle.py tests/test_memory_reflection.py tests/test_memory_security.py tests/test_memory_prune.py tests/test_learning.py tests/test_learning_authority.py tests/test_learning_lifecycle.py tests/test_learning_restart.py tests/test_cognition.py tests/test_cognition_authority.py tests/test_cognitive_prune.py tests/test_belief_invariant.py tests/test_consolidation.py tests/test_consolidation_invariant.py tests/test_guidance_authority.py tests/test_guidance_hardening.py tests/test_poisoning.py tests/test_agent24_memory_admission_provenance.py -ra -p no:cacheprovider
     ```
     **Result:** `201 collected: 178 passed, 23 xfailed (strict), 0 failed` (`exit 0`, `11.90s`).
