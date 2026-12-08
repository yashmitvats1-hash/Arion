# Agent 5 onboarding — Intelligence, Cognition & Learning

**Role:** Agent 5 — Intelligence, Cognition & Learning specialist  
**Session label:** Arena Agent Mode session `c352386c`  
**Provider/model identity:** Not exposed to this session; I make no provider/model claim.  
**Inspected source:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (the current branch `HEAD`, and the inspected `main` snapshot).  
**Report status:** Source inspection complete; tests **NOT RUN**; no production, test, CI, ADR, or frozen-ref edits.

## 1. Project comprehension

Arion's stated objective is a dependable personal AI agent that can plan, execute, verify, remember, and learn safely. The inspected implementation is a Python 3.11+ agent-runtime vertical slice: a deterministic planner and routing path can drive the orchestration loop without a model; SQLite persists task, goal, memory, and cognitive records; optional model-backed planning/reflection are behind interfaces and strict structured-data validation. The engine and permission policy—not a model, memory, belief, strategy, or world-state record—remain responsible for execution and authorization.

This source does **not** demonstrate open-ended general autonomy, continuous self-directed learning, self-modification, or a self-sustaining AGI. The default planner is deliberately heuristic and narrow (`arion/intelligence/planner.py::DeterministicPlanner`); retrieval, reflection, belief derivation, progress evaluation, and strategy selection are predominantly deterministic. A configured provider can select `RealModelPlanner` and optionally `ModelReflector` (`arion/bootstrap.py::build_engine`), but provider-backed behavior is opt-in, not the default guarantee. The live provider path was not exercised here.

## 2. Release, refs, and governance

- Release decision remains **HOLD / NOT READY** per Issues #79 and #80.
- `main`: `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- Frozen baseline `candidate/reliability-2026-12-05`: `5c505a413de867d485a53ad8d66da5bd097cb9c2` (confirmed by remote ref lookup).
- Frozen candidate tree: `5410763bd0b46dab426bc28cceed0862cefd1d25`.
- These frozen refs must not be moved, amended, or force-pushed. This report does not modify them.
- Issue #79 keeps reliability remediation open: replayed effects/retry declarations, HTTP error redaction, task/goal truth, memory provenance, harness/CI integrity, reproducibility, and related integration decisions remain release concerns. The issue's cited candidate findings are historical evidence; I did not independently reproduce them on this inspected SHA.
- Issue #80 starts read-only S1-A inventory while preserving the separate #79 reliability work. It does not authorize production refactors, test weakening/deletion, ADR rewrites, merges, or feature expansion.
- Issue #81 defines the ten-role cohort and this Agent 5 boundary. I will not assume any former Agent 6 writer authority or make production changes. The #79 work order's former Agent 5 durability item needs coordinator mapping to this cohort identity; it does not silently expand this role or authorize a patch.

## 3. Domain map (source inspection at the exact SHA above)

### Intelligence and model boundary

- `arion/intelligence/planner.py`: `Planner`, `DeterministicPlanner`, and `planner_requirements`; deterministic goal heuristics and optional informational memory-guidance application.
- `arion/intelligence/model_planner.py`: `RealModelPlanner`; structured model plan request, `PlanValidator`, bounded semantic retries, typed-error fallback, and source provenance (`last_source`).
- `arion/intelligence/plan_schema.py` and `plan_validator.py`: `PlanSchema`/`StructuredStep` parsing and validation; registry-backed capability/action/resource/verification metadata is used rather than model-supplied authority.
- `arion/intelligence/router.py`, `config.py`, and `providers/openai_compat.py`: router protocol, provider config, and OpenAI-compatible transport adapter.
- Call path: `bootstrap.build_engine` selects deterministic or configured model components; `ArionEngine._plan` builds context and calls `planner.plan`; orchestration later runs its independent authorization/execution path.

### Cognition and long-horizon goals

- `arion/cognition/goals.py`: `GoalManager` owns durable goal transitions, blockers, plan versions/readoption, evaluation, pending-task selection, and strategy outcomes.
- `arion/cognition/progress.py`: `DeterministicProgressEvaluator` evaluates goal/task/plan evidence; `canonical_exact_task` selects a canonical task for an exact plan version.
- `arion/cognition/store.py`: `SQLiteCognitiveStore` persists beliefs, preferences, environment facts, goal plans, and strategy outcomes; `persist_belief` is the belief revision claim path.
- `arion/cognition/state.py` / `deriver.py`: `CognitiveState` facade and deterministic belief derivation from episodes/reflections/guidance.
- `arion/cognition/strategy.py`: `StrategySelector` uses goal/belief/environment/guidance/outcome inputs; informational influence only.
- `arion/cognition/world_state.py`: `WorldStateMonitor` observes versioned environment facts and reports changes/staleness.
- Integration: `ArionEngine.run_goal`/goal orchestration delegates durable goal decisions to `GoalManager`; the engine remains the execution loop. `bootstrap.build_engine` opens the cognitive store and wires the goal, strategy, and world-state components.

### Memory and learning

- `arion/memory/models.py`: structured `Episode`, `Reflection`, and bounded `PlanningContext`.
- `store.py` / `interface.py`: `SQLiteMemoryStore` and its memory protocol; separate from the cognitive-store API though sharing the SQLite database path through bootstrap.
- `lifecycle.py`: `build_episode_from_task`; `reflector.py` and `model_reflector.py`: deterministic and validated model-backed reflection.
- `retrieval.py`: `MemoryRetriever` and `build_planning_context`; `guidance.py`: deterministic memory-derived guidance and plan transformation.
- `consolidation.py`: deterministic memory consolidation. Engine hooks `_record_memory`, `learn_from_terminal_tasks`, `_derive_beliefs`, and `_consolidate` run best-effort so memory failures do not change task outcome.

### Relevant tests (mapped, not executed)

- Planner and trust boundary: `tests/test_model_backed_planner.py::test_model_backed_planner_drives_same_loop`; `tests/test_plan_schema.py::test_scope_spoofing_rejected`; `tests/test_plan_validator.py::test_valid_plan_returns_steps_with_registry_authority`; `tests/test_planner_contract.py::test_model_proposed_unregistered_capability_never_executed`.
- Memory relevance/lifecycle: `tests/test_memory_context.py::test_retrieval_returns_only_relevant_bounded_memory`; `tests/test_memory_context.py::test_goal_retrieve_context_planner_without_external_model`; `tests/test_memory_lifecycle.py::test_restart_preserves_episodes_and_reflections`; `tests/test_reflection_invariant.py::test_one_episode_exactly_one_reflection_and_idempotent_replays`.
- Memory authority/provenance: `tests/test_memory_security.py::test_retrieval_context_never_enters_authorization_chain`; `tests/test_guidance_authority.py::test_guidance_cannot_alter_authorization_metadata`; `tests/test_belief_invariant.py::test_engine_path_higher_confidence_revision_supersedes`; `tests/test_cognition_authority.py::test_superseded_belief_cannot_authorize`.
- Goal lineage and long-horizon learning: `tests/test_goal_manager.py::test_replay_safety_no_duplicate_version`; `tests/test_latest_plan_completion_authority.py::test_newer_plan_without_task_cannot_complete_from_old_success`; `tests/test_plan_version_completion_fencing.py::test_stale_plan_version_cannot_complete_goal`; `tests/test_strategy_learning.py::test_repeated_failure_changes_execution_strategy`.

### Applicable ADRs and why

- ADR-005 and ADR-011: planner/router abstraction and the model-proposes/system-validates boundary.
- ADR-012 and ADR-013: episodic memory, reflection, bounded retrieval, learning/guidance, provenance, and the memory-is-not-authority invariant.
- ADR-014 and ADR-015: cognitive beliefs/world state and strategy selection, including provenance and advisory-only constraints.
- ADR-016 and ADR-017: goal lifecycle/plan version authority and approval/blocked-goal semantics.
- ADR-048, ADR-053, and ADR-054: latest-plan completion/coordination and plan-version fencing. These are relevant because goal lifecycle correctness depends on which plan/task is authoritative, not merely on cognitive advice.
- ADR-057: opt-in model-backed planning/reflection, provider behavior, validation, fallback, and source provenance. I did not read unrelated ADRs wholesale.

## 4. Three domain risks (evidence and confidence)

1. **Retrieved-context provenance/relevance needs a negative-control audit — medium confidence.** `MemoryRetriever.retrieve` gates episodes by goal overlap or matching requested capability (`arion/memory/retrieval.py::MemoryRetriever.retrieve`). However, `build_planning_context` subsequently appends recent reflections not already linked to selected episodes (`retrieval.py::build_planning_context`, lines 120–135); the entire context digest is passed to the model planner (`model_planner.py::RealModelPlanner.plan`). Guidance generation loops over selected episodes, so this observation does not establish that an unrelated reflection changes a plan, but it does establish that such a reflection can enter the context supplied to a model. Verify whether the intended scope is linked/relevant reflections only, with a positive related-reflection control and an unrelated recent reflection negative control. No reproducer or test run was performed.
2. **Learning claims are advisory but can influence future proposals — medium confidence.** Reflection schema validation rejects malformed/authority-bearing fields (`reflection_schema.py`; ADR-013), and permission remains independent (`PlanValidator`, orchestration, ADR-009). Nevertheless, well-formed model-authored `lesson`/`recommendation` text is stored and can flow into derived beliefs/guidance and later planning (`ModelReflector.reflect`, `DeterministicBeliefDeriver`, `DeterministicMemoryGuidance`). Format/provenance checks alone do not establish truth or polarity. Issue #79 separately cites memory provenance/promotion concerns on the frozen candidate; those are not claimed as reproduced on this SHA. Reconcile those findings against this exact source and retain positive/negative controls before using “learning” as a demonstrated reliability claim.
3. **Goal/plan authority is safety-critical and layered — high confidence that the surface is complex; defect status on this SHA is inconclusive.** `GoalManager` owns durable goal and plan state, while `ArionEngine` coordinates execution and calls into it; `SQLiteCognitiveStore` stores cognitive plan/outcome records, and separate state storage owns task rows. ADR-048/053/054 and the latest-plan tests show that historical outcomes, canonical tasks, and current plan lineage require explicit fences. Issue #79 reports unresolved task/goal truth and black-box failures, but I did not rerun those tests here. Treat any proposed simplification as requiring exact persisted-row/restart/race evidence, not a class-count or line-count argument.

## 5. Simplification hypotheses (not deletion decisions; max 3)

1. **KEEP — model and deterministic planners behind the strict plan boundary.** Evidence: `RealModelPlanner.plan` parses/validates structured plans through `PlanValidator`; registry metadata supplies authority-bearing fields; `ArionEngine._plan` then routes into the normal loop. Callers include bootstrap and engine. Tests include `test_model_backed_planner_drives_same_loop`, the plan schema spoofing controls, and unregistered-capability negative control above. Collapsing the schema/validator or combining model proposal with authorization would weaken an independent safety boundary. Further proof: same-SHA normal and adversarial plan coverage, including default deterministic operation and model fallback; no tests run in this report.
2. **DEFER — broad enablement or expansion of model-backed planning/reflection.** The path is implemented behind `RealModelPlanner`, provider router, and optional `ModelReflector`; bootstrap uses deterministic defaults unless configuration enables the provider. Relevant callers/tests: `bootstrap.build_engine`, `RealModelPlanner.plan`, `ModelReflector.reflect`, `tests/test_model_backed_planner.py`, `tests/test_reflection_validation.py`, and gated `tests/smoke/test_live_provider.py`. No live provider test was run, and a configured path is not evidence of a dependable general reasoning capability. Keep the seam and defer wider capability claims until provider-backed acceptance and failure/fallback controls are measured on one SHA.
3. **UNRESOLVED — reconcile the reflection selection rule with the context provenance contract.** Before: relevant episodes are selected, then linked and recent reflections are combined; the digest and provenance include all selected reflections. Possible after (only if tests confirm intended semantics): select reflections by the chosen episodes/goal relevance, preserving boundedness and positive relevant-memory influence. Caller: `_build_planning_context` → `build_planning_context` → planner context; guidance itself is derived only for selected episodes. Safety/privacy impact: memory cannot authorize actions, but unrelated lessons entering a model context can contaminate advice or expose irrelevant stored information. Protect with related-reflection positive control, unrelated-recent-reflection negative control, stable digest/provenance checks, and a confirmation that strategy/guidance remains behaviorally covered. No change is recommended before that evidence.

## 6. Boundaries, dependencies, and next bounded task

I will not edit production code, tests, CI, ADRs, shared architecture documents, or frozen refs during onboarding/S1-A. Persistence schema and transaction questions belong with Agent 4; test harness/gate validity with Agent 7; authorization invariants with Agent 6; broader cross-domain inventory with Agent 1. This domain overlaps orchestration at the planner/memory/goal interfaces, but I will not take ownership of the engine or state-store refactor.

**Next bounded task proposed:** perform a same-SHA, read-only provenance trace for one relevant and one unrelated episode/reflection through `build_planning_context`, model planner digest, guidance, and belief derivation; inspect existing negative/positive controls and report any mismatch to the assigned owners. Acceptance: exact call/data trace; identified IDs and fields only (no personal/secret data); one positive and one negative control; explicitly state whether behavior is source-inspected or test-executed; no code edits. If execution becomes authorized later, first obtain an explicit path-level task from the coordinator.

## 7. Self-check and reproducibility record

- Source evidence: local source inspection at `77dad38ed05e4992a471f86c205a626e96ab81a0` only.
- Environment: Arena sandbox checkout; Python tests were **NOT RUN**; no command/runtime/pass/fail/skip counts or Actions results are claimed.
- Git state before report: branch `arena/c352386c-arion`; source checkout is shallow (`git rev-parse --is-shallow-repository` returned `true`). The frozen baseline and coordination target refs were readable via `origin` lookup. No ancestry/merge-base claim is made for the frozen refs.
- This report is the only intended change. I have not modified production code, tests, CI, ADRs, architecture documentation, or frozen refs. No agents/reviewers were spawned.
