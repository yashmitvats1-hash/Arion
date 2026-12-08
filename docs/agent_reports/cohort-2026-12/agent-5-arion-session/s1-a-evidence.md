# Agent 5 S1-A evidence update — Issue #92

**Role:** Agent 5 — Intelligence, cognition & learning
**Evidence execution SHA:** `68904a374a6026463bf12c505074e528184b0b4b` (report-only child of the inspected source)
**Inspected source baseline:** `main@77dad38ed05e4992a471f86c205a626e96ab81a0`
**Evidence type:** SOURCE inspection + LOCAL pytest + LOCAL synthetic disposable probes. No CI was run.
**Release:** HOLD / NOT READY.
**Path ownership:** Agent 5 directory only. No production/test/schema/CI/ADR/architecture edits.

## Executive result

The suspected context-selection behavior is **CONFIRMED** on the inspected code: after episode relevance filters an unrelated episode out, a recent reflection associated with that unrelated episode is still included in the `RealModelPlanner`'s actual memory digest and provenance. It does not create deterministic guidance in the tested path, because guidance is built by iterating selected episodes and matching reflections by episode ID. A deterministic learning control with an unrelated episode/reflection still replanned from `read` to `list` and completed. This does not show how a live model would react to the irrelevant reflection; no live provider was called.

Two additional provenance/lifecycle concerns are confirmed by disposable local probes:

1. `ModelReflector` accepts a valid reflection whose returned `episode_id` differs from the input episode. The engine/store path can persist that mismatched association and link the current episode to that reflection ID without checking that both sides agree.
2. A failed reflection write can leave the episode linked to a reflection row that does not exist; subsequent `learn_from_terminal_tasks()` skips the episode because `reflection_id` is non-null. Catch-up also skips a valid `reflected` episode before completing belief derivation/consolidation. Catch-up is an explicit method; engine construction does not invoke it automatically.

These are evidence-backed findings for this source tree, not changes or a release decision. The local probes use synthetic values and temporary SQLite databases.

## 1. Planner selection, schemas, retry, and fallback

**Default path:** `bootstrap.build_engine` loads `ModelProviderConfig`; when no provider is configured, it selects `DeterministicPlanner` plus `DeterministicRouter(planner)`. An enabled configured provider selects a shared provider router and `RealModelPlanner`; a `ModelReflector` is optional and selected only when reflection is enabled. Explicit planner/router injection wins over environment selection. This is opt-in provider behavior, not evidence of model-backed defaults.

**Model failure behavior:** `RealModelPlanner.plan` calls `ModelRouter.plan_structured`, validates the returned `PlanSchema` using `PlanValidator`, and allows a bounded semantic retry (default two retries) only for malformed response, schema, and capability validation categories. Provider transport retries are in the provider adapter. Typed failure categories can enter deterministic fallback when enabled; unknown exceptions are wrapped and fail rather than silently falling back. `last_source` labels model versus deterministic/fallback output.

**Evidence:** source inspection of `arion/bootstrap.py::build_engine`, `arion/intelligence/config.py::ModelProviderConfig`, `model_planner.py::RealModelPlanner.plan`, `providers/openai_compat.py::OpenAICompatModelRouter`, and `plan_schema.py::PlanSchema`.

## 2. Model-proposable versus system-owned fields; full planning-to-execution path

Model/provider output is parsed into `PlanSchema`/`StructuredStep` (provider `plan_structured`), then `PlanValidator.validate` resolves the actual `ActionSpec` from `CapabilityRegistry`. A valid model plan may propose intent, capability, action, parameters, verification request and dependencies. `PlanSchema` rejects authority fields such as scope, actor, risk, permissions, retry safety and resource-boundary metadata. `PlanValidator` supplies `scope` from the registered action, validates parameters/resources, and normalizes verification against registry metadata. `ArionEngine._plan` persists the accepted plan; step execution obtains current capability/action metadata and calls the independent authorization policy before dispatch, followed by verification/checkpointing. The model does not create capabilities, actors, permissions, approval decisions, or resource boundaries.

**Behavioral controls in the local run:** `tests/test_plan_schema.py::test_scope_spoofing_rejected`, `tests/test_plan_validator.py::test_valid_plan_returns_steps_with_registry_authority`, `tests/test_planner_contract.py::test_model_proposed_unregistered_capability_never_executed`, plus `tests/test_memory_security.py::test_retrieval_context_never_enters_authorization_chain` (node IDs in `evidence/pytest-nodeids.txt`).

## 3. Terminal task → episode → reflection → beliefs/consolidation; restart and failure windows

**Normal path:** terminal execution branches call `ArionEngine._record_memory`. It records/reuses a task-keyed episode, emits an event, asks the configured reflector (deterministic fallback on failure), claims one reflection per episode, links it to the episode, derives beliefs through `CognitiveState.persist_belief`, consolidates, and advances episode lifecycle to `consolidated`. `SQLiteMemoryStore` backs episode identity by unique `task_id`, reflection identity by unique `episode_id`, and consolidation by a canonical source-set key. Belief active identity is `(category, statement)` with transactional version/supersession enforcement.

**Catch-up:** `learn_from_terminal_tasks(limit)` searches terminal task rows and is restart-safe when explicitly called. Repository search found no production call site for it outside its own method definition; tests call it explicitly. A synthetic restart probe confirmed that constructing an engine with a pre-existing terminal task leaves the episode absent until the explicit catch-up call (one task then learned). Therefore “restart catch-up” is implemented as an explicit callable recovery pass, not an automatically invoked startup step in this source tree.

**Confirmed failure windows:**

- Crash after terminal task persistence but before episode write: explicit catch-up can recover the missing episode.
- Episode written, no reflection link yet: explicit catch-up revisits it and can continue.
- Reflection write failure: `_record_memory` catches the store exception, then still attempts `link_reflection(episode_id, reflection_id)`. `link_reflection` updates the episode pointer without verifying the reflection row. Synthetic fault injection confirmed a dangling reflection pointer, zero reflection rows, and later catch-up returning 0 because the episode already has a non-null `reflection_id`.
- Crash after reflection has been linked but before belief derivation/consolidation: `learn_from_terminal_tasks` treats a non-null reflection ID as fully learned. A controlled `reflected`-lifecycle row with no belief/consolidation remained in that state after catch-up (return 0; zero beliefs/consolidations). This creates a partial-learning recovery gap distinct from task outcome correctness.

**Controls:** Existing `tests/test_learning_lifecycle.py`, `tests/test_learning_restart.py`, `tests/test_reflection_invariant.py`, `tests/test_belief_invariant.py`; new synthetic fault-injection evidence is in `evidence/probe_agent5.py` and output in `evidence/probe-output.json`. No code fix is proposed or authorized.

## 4. Unrelated reflection selection — positive and negative controls

**Method:** temporary SQLite database; one relevant repository-inspection episode with its linked reflection; one unrelated “pizza delivery” episode with a distinct `delivery` tag and a recent reflection containing a unique synthetic marker. Call `ArionEngine._build_planning_context` for “Inspect this repository”, then pass that actual context to `RealModelPlanner.plan` with a recording fake router. The fake router returns a valid, fixed structured plan; no live provider is contacted.

**Results (PASS for probe assertions):**

- Positive: relevant episode `ep-related` and its `ref-related` reflection are selected; related episode guidance is present.
- Negative: unrelated episode `ep-unrelated` is excluded from selected episodes.
- **Observed behavior under test:** unrelated `ref-unrelated` is still included in the digest given to the planner, its unique lesson is present, and its ID appears in `provenance.reflection_ids`.
- The deterministic guidance list contains only `ep-related`; the unrelated reflection does not become guidance in this case.

The controlled probe makes the #86 hypothesis a confirmed context-scope finding, but not a claim that a live model changed its plan. `tests/test_memory_context.py::test_retrieval_returns_only_relevant_bounded_memory` tests unrelated episode exclusion, not exclusion of recent unrelated reflections. See `evidence/probe-output.json`.

## 5. Provenance across episodes, reflections, beliefs, consolidation, guidance, strategy

- Episodes carry `episode_id`, `task_id`, `goal_id`, optional `reflection_id` and structured learning lifecycle. Reflections carry their own `episode_id`; store uniqueness is per reflection episode. The schema has no foreign-key declaration joining episode/reflection rows.
- `validate_reflection_dict` accepts optional `episode_id` from model output and prefers it over the `episode_id` argument supplied by `ModelReflector`; it validates non-empty string shape but does not require equality. `link_reflection` then writes a pointer by episode ID without checking the reflection row's own episode ID. A synthetic control confirmed `ep-actual.reflection_id == ref-mismatched`, while that reflection row says `episode_id == ep-foreign`.
- Beliefs validate allowed provenance keys and non-empty string-list shape, but the persistence funnel does not resolve those IDs against source tables. A synthetic belief with nonexistent episode/reflection/guidance IDs was accepted and stored. Provenance can therefore be syntactically valid but fabricated/dangling; exact source existence is not established by the `Belief` model.
- `DeterministicBeliefDeriver` derives procedural belief rows from each supplied reflection and records the reflection's own `episode_id`. It does not independently verify that the episode exists or that the reflection was linked to that episode. Its guidance-derived path does look up the selected episode and matches reflection by `episode_id`.
- `MemoryGuidance` carries episode/reflection IDs; `apply_guidance_to_steps` records those IDs in transformation decisions and step guidance. `StrategySelector` records provenance IDs for guidance/beliefs and outcome history, but strategy outcomes are keyed by `(goal_id, plan_version)` and should not be confused with episodic memory provenance.
- Consolidations carry immutable `source_episode_ids` and a canonical source-set key. By explicit ADR-014/ADR-013 policy, `SQLiteMemoryStore.prune` deletes episodes and their reflections but **never** deletes consolidations, preserving the source IDs in the permanent merged summary. A synthetic prune control removed two source episodes and retained the consolidation with both now-unresolvable IDs; this is intended archival provenance, not a live source row.
- Same-goal isolation is not the retrieval rule: episodic retrieval uses goal-token overlap or matching capability tags, not `goal_id`; this permits deliberate cross-goal transfer. The context includes episode IDs and selected episode text, so consumers should distinguish cross-goal similarity from same-goal evidence. Strategy outcome selection separately validates and context-matches outcome records.

## 6. All influence routes and authorization negative controls

The planning context built in `ArionEngine._build_planning_context` can contain retrieved episodes/reflections/guidance, current environment facts, latest goal plan history, and advisory recovery records. The deterministic planner applies guidance transformations; the model planner receives a bounded digest. Goal strategy selection receives cognitive beliefs, environment, guidance, previous strategies and outcome history. `GoalManager` selects/persists an informational strategy that affects planning but not authorization. Cognitive preferences are persisted and surfaced in cognitive snapshots/CLI; source search found no runtime planner/strategy read path for preference rows in this inspected tree.

**Authorization remains independently enforced:** live policy/ActionSpec checks are later in the execution path. Local positive/negative controls passed, including memory cannot grant permission, guidance cannot alter authorization metadata, poisoned/superseded beliefs cannot authorize, preferences cannot authorize, and world state cannot authorize. Exact node IDs are in `evidence/pytest-nodeids.txt`.

## 7. Behavioral-learning tests and unrelated-memory outcome control

`tests/test_strategy_learning.py::test_repeated_failure_changes_execution_strategy` compares no-memory plan `[list, read]` with learned plan `[list, list]`, records an action-substitution provenance decision, then executes the same goal to `TaskStatus.COMPLETED` with successful steps. The test is an end-to-end behavioral-learning positive, but contains no unrelated-memory control.

The report-only local control reproduced that scenario with a separate unrelated episode/reflection. The unrelated episode was excluded; its recent reflection was present in context but not used to form deterministic guidance; the learned plan remained `[list, list]` and the goal completed with `[list, list]`. This is evidence for the deterministic path only. Because the unrelated reflection still enters model input, there is no equivalent claim for a live model-backed planner.

## 8. Operational goal/task state versus cognitive plan and strategy history

- Operational goal/task records, task snapshots/checkpoints, step outcomes and execution result are held by `SQLiteStorage` and consumed by `ArionEngine`/`GoalManager`.
- `GoalManager` is the domain authority for goal state, blockers, plan-version decisions and evaluation. It delegates immutable `goal_plans` version allocation to `SQLiteCognitiveStore.claim_goal_plan`, coordinating against operational task rows to avoid duplicate/replay plan versions. `record_plan_version` is the write funnel; `readopt_plan` adopts a historical plan through a new version. Engine execution creates/publishes the plan's task; goal evaluation uses current plan/task evidence and terminal completion/failure is plan-version fenced.
- `SQLiteCognitiveStore.strategy_outcomes` is informational history derived by GoalManager lifecycle funnels and repair logic, not the source of goal/task completion truth. A crash between plan insert and informational strategy outcome is addressed by `repair_strategy_outcomes`; evidence still comes from goal/plan rows.
- Applicable controls passed in the local selection: `test_goal_manager.py::test_replay_safety_no_duplicate_version`, latest-plan completion/coordination/execution tests, plan-version completion/failure fencing tests.

## 9. Retention/pruning and source removal

- `SQLiteMemoryStore.prune` is explicit/operator-invoked and bounded; it can delete episodes plus their reflections by age or episode cap, with optional importance protection on age-based pruning. It does not prune consolidations and touches no tasks/goals/cognition rows.
- `SQLiteCognitiveStore.prune_superseded_beliefs` only removes old superseded belief versions; active beliefs are never candidates. `prune_goal_plans` preserves at least the latest plan per goal and deletes matching strategy outcome rows for removed plan versions. These are separate retention policies and stores.
- No memory/context compaction or vector store is implemented. No source-row FK cascade connects belief provenance to episode/reflection rows. Thus episode pruning can leave retained belief provenance IDs unresolved; consolidation source IDs are intentionally retained after episode removal. This distinction should remain visible in provenance views; I found no runtime referential revalidation at retrieval in the inspected path.
- No records were pruned during the pytest run. The synthetic prune probe used only disposable IDs.

## 10. KEEP / CONSOLIDATE / DEFER / REMOVE / UNRESOLVED

- **KEEP:** structured episode/reflection records, deterministic retrieval and bounded context, registry-validated plan proposals, explicit advisory-only learning boundary, durable task/episode/reflection/consolidation/belief identity claims, and latest-plan/goal authority fences. Existing tests exercise positive and negative authorization controls. Simplifying by collapsing these boundaries is not supported by evidence.
- **CONSOLIDATE (candidate, not approved):** define one strict provenance contract for reflection-to-episode identity and source resolution, then use it consistently at model validation, durable linking, belief derivation, and user-facing provenance. Concrete evidence: the wrong-episode reflection and fabricated belief probes above. Preserve cross-goal transfer where intentional; do not accidentally turn it into a same-goal-only filter.
- **UNRESOLVED:** recent reflection selection for model context. Evidence confirms unrelated reflections enter; tests only guard unrelated episodes. Minimal proof still needed: decide whether reflection relevance should be tied to selected episodes, then add positive/negative controls for both deterministic and model planner input without weakening useful cross-goal learning.
- **UNRESOLVED:** catch-up completion semantics. Current recovery handles missing episodes and recorded episodes but can skip partial linked-reflection state and dangling pointers. Confirm intended stage invariant and idempotent recovery behavior before proposing a change; do not rewrite data or schemas in S1-A.
- **DEFER:** claims of continual/autonomous learning, self-improvement, model-backed reliability, and larger model-driven cognition. The implementation is bounded deterministic learning plus opt-in model-backed proposals/reflections, not autonomous learning in the broad sense.
- **REMOVE:** none justified by this investigation. No subsystem was removed or modified.

## Local test/run provenance

- **Execution source SHA:** `68904a374a6026463bf12c505074e528184b0b4b` (report-only child of the inspected main commit; production/test source tree unchanged from `77dad38ed05e4992a471f86c205a626e96ab81a0`).
- **Environment:** Linux x86_64, Python 3.11.2, pytest 9.2.0 installed into ignored local `.venv`; no project dependency or config changed.
- **Command:**
  ```bash
  .venv/bin/python -m pytest -o addopts='' -q \
    tests/test_memory_context.py tests/test_memory_security.py tests/test_memory_lifecycle.py tests/test_reflection_invariant.py tests/test_reflection_validation.py tests/test_belief_invariant.py tests/test_cognition_authority.py tests/test_guidance_authority.py tests/test_strategy_learning.py tests/test_goal_manager.py tests/test_model_backed_planner.py tests/test_plan_schema.py tests/test_plan_validator.py tests/test_latest_plan_completion_authority.py tests/test_latest_plan_coordination_authority.py tests/test_plan_version_completion_fencing.py \
    tests/test_learning.py tests/test_learning_authority.py tests/test_learning_lifecycle.py tests/test_learning_restart.py tests/test_memory_prune.py tests/test_memory.py tests/test_cognition.py tests/test_model_reflection_wiring.py tests/test_strategy_outcome_crossprocess.py tests/test_strategy_outcome_final.py tests/test_strategy_outcome_observability.py tests/test_strategy_outcome_restart.py tests/test_strategy_outcome_selection.py tests/test_strategy_outcomes.py tests/test_latest_plan_execution_authority.py tests/test_plan_version_failure_fencing.py
  ```
  All 334 collected node IDs are recorded in `evidence/pytest-nodeids.txt`.
- **Result:** 334 collected, 334 passed, 0 failed, 0 errors, 0 skipped, 0 xfailed; exit 0; pytest runtime 18.51 s (wall clock approximately 19 s). This is LOCAL, not CI.
- One initial command referenced nonexistent `tests/test_latest_plan_failure_fencing.py`; pytest exited 4 before collection. It was corrected to the actual `tests/test_plan_version_failure_fencing.py`; the final command and result above are the valid run.
- **Synthetic probes:** `PYTHONPATH=. .venv/bin/python docs/agent_reports/cohort-2026-12/agent-5-arion-session/evidence/probe_agent5.py`; exit 0; all assertions passed; output in `evidence/probe-output.json`. Temporary DBs, test files, and sandbox contents were created under `tempfile.TemporaryDirectory` and removed at process exit. One earlier attempt without `PYTHONPATH=.` failed import; a first binary fixture was also corrected to use invalid UTF-8. These setup attempts produced no project/test result.
- No GitHub Actions/CI run is claimed. No real credentials or user data were used. No code, schema, test, CI, ADR, architecture, or frozen-ref changes were made.
