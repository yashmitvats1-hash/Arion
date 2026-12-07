# Agent-20 — interface dependency map (2026-12-04)

Assignment: audit every integration finding against the latest candidate commits, not only the
original `main` baseline, and produce an interface dependency map.

**Method.** `scripts/interface_map.py` reads the local object store only (`git diff` / `git show`,
no checkout) and writes `results/interface_dependencies.json`: for each candidate ref, the files
changed against `main` `8e490ef`, the `arion.*` imports of every changed or added Python file, the
top-level definitions whose hunks changed, the overlap matrix, and the event-kind and schema deltas.
Gate numbers come from this round's runs (§1). Nothing was merged, committed or modified.

---

## 1. Candidate inventory (tips fetched 2026-12-04)

| label | ref | tip | PR | production code | tests added | full suite | Round 1 gate¹ | contract gate² |
|---|---|---|---|---|---|---|---|---|
| `main` | `main` | `8e490ef` | — | — | — | 2054 passed, 2 skipped, 20 xfailed³ | 20 F / 1 P | 19 F / 10 P |
| `pr21` | `arena/82c68d7f-arion` | `1bbad35` | #21 | none | `test_issue18_audit_regressions.py` | 2 failed, 2062 passed, 2 skipped, 11 xfailed⁴ | 20 / 1 | 19 / 10 |
| `pr25` | `arena/8f47cc1a-arion` | `7c3bce9` | #25 | 7 modified, 2 added | 17 | 2204 passed, 2 skipped, 9 xfailed | 19 / 2 | 17 / 12 |
| `pr27` | `arena/54b03334-arion` | `563f7f4` | #27 | = #25 | 17 | 2203 passed, 1 load flake, 2 skipped, 9 xfailed | 19 / 2 | 17 / 12 |
| `pr28` | `arena/39a8d010-arion` | `32c945d` | #28 | none | `test_false_success_memory_e2e.py` | **2056 passed, 2 skipped, 4 xfailed** | 20 / 1 | 19 / 10 |
| `pr29` | `arena/9ec54f5d-arion` | `8bdff5f` | #29 | 2 modified, 11 added (`arion/resource/`) | 9 | **2192 passed, 2 skipped** | 19 / 2⁵ | 19 / 10 |
| `pr30` | `arena/851b650e-arion` | `5c77a23` | **#30** | 22 modified, 4 added | 31 (+9 modified) | **2602 passed, 3 skipped** | **6 / 15** | 15 / 14 |
| `9589780` | `851b650e` before PR #30 | `9589780` | none | 16 modified, 4 added | 29 (+8 modified) | 2574 passed, 3 skipped | 10 / 11 | 15 / 14 |
| `agent3` | `arena/b359d664-arion` | `e7b78bb` | none | none | none | docs only (36 files) | n/a | n/a |
| `agent4` | `arena/774aeba4-arion` | `6e56856` | none | none | `test_agent4_false_success_memory_regression.py` | **2058 passed, 2 skipped, 3 xfailed** | 20 / 1 | 19 / 10 |
| `agent10` | `arena/b976ac2b-arion` | `198f356` | none | none | `test_no_false_success_invariant.py` | **2056 passed, 2 skipped, 7 xfailed** | 20 / 1 | 19 / 10 |
| `agent12` | `arena/6e25153b-arion` | `b86f960` | none | 8 added (`arion/collaboration/`) | 2 | **2070 passed, 2 skipped, 6 xfailed** | 20 / 1 | 19 / 10 |

¹ `pytest --runxfail tests/test_false_success_end_to_end.py` (21 tests). ² `pytest --runxfail
tests/test_canonical_outcome_contract.py` (29 tests). ³ with the Round 1 gate present (Round 1 run).
⁴ one failure is the F10 crash child that cannot import `arion` without `PYTHONPATH` (blocker B2),
one is a load flake. ⁵ normal mode: 1 passed, 19 xfailed, 1 strict-xpass (a baseline defect its
memory guards fix). Bold = measured this round; the others are Round 1 measurements at the same
tips (`git archive` extracts, `cd <tree> && python -m pytest -o addopts="" -q -ra`, Python 3.11.2,
pytest 9.2.0, 2 vCPU).

**Code-base fact.** `pr21`, `pr28`, `agent3`, `agent4` and `agent10` change **no production file**;
their `arion/` tree is byte-identical to `main`. `agent12` adds a new package and changes nothing
else. Only `pr25` (= `pr27`), `pr29`, `pr30` (= `9589780` + memory layer) change shared code.

---

## 2. The seams — shared interfaces, who changes them, who depends on them

| # | seam | module / symbols | changed by | depended on by | this round's contract |
|---|---|---|---|---|---|
| 1 | step model | `state/models.py`: `PlanStep`, `StepStatus`, `VerificationPolicy` | PR #30 (policy vocabulary) | engine, scheduler, store, `intelligence/{planner,model_planner,plan_schema,plan_validator,goal_coverage}.py`, `collaboration/{delegation,benchmarks,protocol}.py` (Agent 12), every gate | + `optional`; canonical outcome is evidence, not the status flag |
| 2 | task / goal model | `TaskStatus`, `GoalStatus` | — | engine, `cognition/progress.py` (PR #30), `memory/lifecycle.py`, gates | COMPLETED ⇔ P1 ∧ P2; PARTIAL is decision D3 |
| 3 | episode contract | `memory/models.py` (`Episode`, `EPISODE_OUTCOMES`), `memory/lifecycle.py` (`episode_outcome_for`, `build_episode_from_task`) | PR #30 | engine, guidance, reflector, deriver; gates of #28, #29, Agent 4, Agent 10, Agent 12 | required/optional aware; `achieved` or new outcomes (D4) |
| 4 | guidance | `memory/guidance.py`: `build_guidance_for_episode`, `apply_guidance_to_steps`, `MemoryGuidance`, `registry_resource_param` | **PR #29 and PR #30** | engine `_derive_beliefs`, both planners, all gates | K1–K5; advice only |
| 5 | reflection | `memory/reflector.py`: `DeterministicReflector` | **PR #29 and PR #30** | engine `_record_memory`, gates | text from canonical outcomes |
| 6 | beliefs | `cognition/deriver.py`, `cognition/store.py` (active identity `(category, statement)`), `cognition/models.py` (`Belief`) | PR #30 (deriver) | engine, Agent 12 (`evidence.py` imports `Belief`), Agent 10's gate | supersession by subject + predicate |
| 7 | verification vocabulary | `capabilities/registry.py` (`ActionSpec`, `KNOWN_VERIFICATION_POLICIES`, `HISTORICAL_DEFAULT_POLICY`, `resolve_verification_policy`, `is_mutating`), engine `_verify` | PR #30 (`http_status_ok`, closed taxonomy) | planners, capabilities, Agent 12 (`ActionSpec`, `CapabilityRegistry`, `ResourceRole`, `is_mutating`), `tests/test_verification_authority.py` | absent / shape-only evidence → UNVERIFIABLE |
| 8 | **authorization** | `orchestration/authz.py`: `Actor`, `PermissionPolicy`, `ResourcePolicy`, `AuthorizationRequest`, `PolicyOutcome`, `RelativePathBoundary`, approval handlers | **none** | engine, Agent 12 (`delegation`, `verification`, `protocol`, `benchmarks`), all gates | unchanged — invariants I1–I3 |
| 9 | resource resolution | `orchestration/resource_set.py`: `resolve_resources`, `canonical_identities`, `unresolved_roles`, `primary_resource` | none | engine, Agent 12 `verification.py` | unchanged |
| 10 | plan validation | `intelligence/plan_validator.py` (`topo_sort_steps`), `plan_schema.py` | none (PR #30 adds `goal_coverage.py`) | planners, Agent 12 `delegation.py` | explicit verification per step (S5) |
| 11 | durable state | `state/store.py`, `state/intents.py`, `state/{locks,recovery,scheduler_work,approvals}.py` | PR #25 = #27 = #30 | engine, scheduler, tests | IN_DOUBT needs the intent journal |
| 12 | events | `observability/events.py` | PR #30 (+`goal.work_skipped`) | everything | additive only |
| 13 | engine | `orchestration/engine.py` | PR #25 = #27 = #30 | everything | completion predicate at both sites |

The authorization seam (8) is the only shared interface that **no** candidate modifies — the reason
the integration sequence of §8 in the main deliverable can promise that security boundaries are
preserved.

---

## 3. Per-candidate dependencies

| candidate | depends on (production interfaces) | provides | consumers today |
|---|---|---|---|
| **PR #21** | its gate drives `scripts/audit_issue18_repro.py` / `audit_issue18_controls.py`, which build engines through `arion.bootstrap` | the 12-case hostile-input harness + 10 controls | PR #25, #27, #30 carry copies of the scripts and the test |
| **PR #25** (= #27) | `capabilities.registry` (`ActionSpec`, `CapabilityError`), `capabilities.observations`, `state.models`, `state.locks`, `state.recovery`, `state.scheduler_work` | `capabilities/dirfs.py` (git-metadata containment helpers), `state/intents.py` (`MutationIntent`, `INTENT_*`, `OUTCOME_*`), table `mutation_intents` (+ index, + `recovery_id`), F05/F06/F10 fixes | #27 and 851b650e / PR #30 are strict descendants; nothing else |
| **PR #28** | its gate imports `bootstrap.build_engine`, `capabilities.http`, `capabilities.registry.ActionSpec`, `cognition.deriver.DeterministicBeliefDeriver`, `memory.guidance.build_guidance_for_episode`, `orchestration.authz`, `state.models` | docs (`docs/self-improvement/`, `ADR-064` draft) + a 7-test memory e2e gate | none |
| **PR #29** | `memory.models` (`Episode`, `Reflection`), `state.models` (`PlanStep`, `StepStatus`, `VerificationPolicy`, `new_id`) | memory guards (guidance `None` for a completed episode with no succeeded step; zero-execution reflection), `arion/resource/` (budget, cache, degradation, estimator, governor, limits, model policy, pricing, scheduling) | `arion/resource/` has **no production consumer** — only its own 8 tests and 2 scripts |
| **PR #30** | everything PR #25 depends on, plus `memory.{guidance,lifecycle,models,reflector}`, `cognition.{deriver,progress}`, `intelligence.{planner,model_planner,router,providers/openai_compat}`, `capabilities.{http,observations,registry}`, `observability.events`, `state.{models,store}` | `capabilities/redirects.py`, `intelligence/goal_coverage.py`, `http_status_ok`, closed risk/side-effect taxonomy, `NON_EXECUTION_FAILURE_CATEGORIES`, `skipped_steps_of` / `unverifiable_steps_of`, `_goal_names_resource`, `goal.work_skipped`, 31 new tests | its own tests; the gates of #28, #29, Agent 4, Agent 10, Agent 12 read the changed memory contract |
| **Agent 3** | — | 36 documents (review + evidence) | none |
| **Agent 4** | its gate imports `cognition.deriver`, `cognition.strategy`, `memory.{guidance,lifecycle,models,reflector}`, `observability.events`, `state.models` | LTM v2 design (7 documents) + an 8-test gate | none |
| **Agent 10** | its gate imports `bootstrap`, `capabilities.{http,registry}`, `memory.guidance`, `orchestration.authz`, `state.models` | capability-system design, 4 JSON schemas, a 10-test `assert_no_unfounded_success` gate | none |
| **Agent 12** | `capabilities.registry` (`ActionSpec`, `CapabilityRegistry`, `ResourceRole`, `is_mutating`), `capabilities.{append,filesystem,git,http,search}`, `orchestration.authz` (`Actor`, `PermissionPolicy`, `AuthorizationRequest`, `PolicyOutcome`, `RelativePathBoundary`, `ResourcePolicy`), `orchestration.resource_set` (`canonical_identities`, `resolve_resources`, `unresolved_roles`), `intelligence.plan_validator.topo_sort_steps`, `state.models` (`PlanStep`, `new_id`, `utcnow`), `cognition.models.Belief` | `arion/collaboration/`: AMP protocol, `EvidenceLedger`, `MemoryPromotionGate`, `StagingBlackboard`, `DeterministicAdversarialCritic`, `IndependentClaimVerifier`, `ConflictResolver`, `ComplexityRiskRouter`, `LeaseTable`, `CorrelatedMisinformationDetector`, benchmark suite | **no production consumer** (nothing outside the package imports it); its own 2 tests and `scripts/run_agent12_benchmarks.py` |

Agent 12's branch documents Phase 0 as "keep `build_engine()` default single-agent
(`ARION_COLLAB_MODE=off`)"; the flag exists only in the documents — there is no switch in the code,
and the package is simply not imported by the engine or the bootstrap.

---

## 4. Conflicts, with evidence

| # | conflict | evidence | resolution proposed |
|---|---|---|---|
| C1 | episode-outcome contract: PR #30 (`failed` for any skipped or unverifiable step) vs PR #29's and Agent 4's gates (pre-#30 expectations) vs the contract (required/optional aware) | PR #29 gate on `main` 4 F / 5 P → on PR #30 3 F / 6 P: `test_all_skipped_never_mints_prefer_guidance`, `test_all_skipped_reflection_never_claims_success`, `test_partial_skip_prefer_names_only_the_executed_success`; Agent 4 gate 3 F / 5 P → 1 F / 7 P: `test_unverifiable_steps_are_recorded_faithfully_in_the_episode` expects `completed`; contract `c03` fails on PR #30 because an optional skip blocks the goal and turns the episode into `failed` | decide D4, then update all three |
| C2 | `memory/guidance.py` and `memory/reflector.py` are edited by PR #29 **and** PR #30 | overlap matrix: both files owned by `{pr29, pr30}` | land the contract first; rebase one of them |
| C3 | three knowledge-promotion predicates: engine/deriver, Agent 12's `MemoryPromotionGate` / `EvidenceLedger` (`EvidenceTrustTier`, `PromotionDecision`, `GroundingStatus`), and §3 of the main deliverable | Agent 12's 10-test reliability gate fails to collect on `main` and on PR #30: `ModuleNotFoundError: arion.collaboration` | §3 is the contract; Agent 12's gate must consume canonical outcomes and never promote UNVERIFIABLE / IN_DOUBT |
| C4 | verification vocabulary: PR #30 adds `http_status_ok` and edits `tests/test_verification_authority.py`; the contract reclassifies `non_empty` / `schema_keys` / absent evidence as non-authoritative | Agent 10's gate stays red on every tree for "step without declared evidence counted as verified" and "mutation validated by executor self-report"; contract `c07` ×2 fail on all 11 trees | closed vocabulary + UNVERIFIABLE; one update of the verification-authority tests |
| C5 | `PlanStep` shape: the contract needs `optional`; PR #30's schema / validator / `goal_coverage` and Agent 12's `PlanStep` construction must accept it | dependency list §3 | add the field once, with a default, in `state/models.py` |
| C6 | event kinds: PR #30 adds `goal.work_skipped` (109 vs 108); the contract may add `step.outcome` / `task.partial` | `observability/events.py` diff | additive; one registry owner |
| C7 | schema: `mutation_intents` comes from PR #25 and is carried by #27 and #30; PR #29 adds no schema | `state/store.py` diff: `CREATE TABLE mutation_intents`, `CREATE INDEX idx_intents_status`, `ALTER TABLE … ADD COLUMN recovery_id` | land the journal before IN_DOUBT |
| C8 | five tips lack both the journal and `http_status_ok`: PR #28, #29, Agent 4, Agent 10, Agent 12 (all based on `main`) | contract matrix: `c06`, `c09` fail on those five, pass on `9589780` and PR #30 | they cannot be integration bases before #25 / 851b650e |
| C9 | six branches add false-success test files with different expectations; together on one tree they contradict | cross-gate matrix: PR #28's gate 4 F / 3 P on `main` → 7 P on PR #30 (4 strict-xpass in normal mode); Agent 10 7 F / 3 P → 5 F / 5 P; Agent 12 does not collect | one gate — `tests/test_canonical_outcome_contract.py`; the others are reconciled or retired |

---

## 5. Integration order derived from the graph

1. **PR #25** — root of the code line; provides `dirfs`, the intent journal, F05/F06/F10. Strict
   ancestor of #27 and 851b650e.
2. **851b650e fix commits** F01, F02, F04, F07–F09, F11, F12 — each depends on #25; reviewed
   individually (Round 1 §1.3).
3. **Contract steps S1–S6** (main deliverable §8) — must precede any freeze of the episode contract.
4. **PR #30's memory-layer commit `30f0dee`** — re-evaluate after S3: its episode rule is wrong for
   optional steps and its guidance guard still skips a goal-named required step.
5. **PR #29** — memory guards rebased onto the final memory contract; `arion/resource/` stays
   unwired until a consumer and a budget owner exist.
6. **PR #28, Agent 3, Agent 4, Agent 10** — documents and gates; merge after their gates are
   reconciled with the contract.
7. **Agent 12** — opt-in, off by default; its promotion gate must consume canonical outcomes.
8. **PR #27** — take the `.gitignore` line any time; hold `requirements-dev.lock` until CI exists
   (blocker B3).
9. **PR #21** — keep the harness as the hostile-input control suite, with the B2 fix.

---

## 6. Outside the graph

`arena/01a01a16-arion` and `arena/01a02e85-arion` (no merge base with `main`), the
`project/2026-10-31-charter-roadmap` branch, and root-level documents on candidate branches are
unchanged from Round 1 and are not part of this map.
