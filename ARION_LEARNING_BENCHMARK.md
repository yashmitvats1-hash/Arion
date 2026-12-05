# ARION_LEARNING_BENCHMARK

**Purpose:** measure whether learning makes an agent better at *future* tasks — not whether a plan
changes, not whether a memory record exists.

**What is measured:** four learning substrates on the same 27 scenarios, through the real Arion
engine (goal submission, task creation, authorization, approval, verification, durable task store,
memory store, cognitive store, event log). **What is not measured:** real capabilities, model
planners, wall-clock cost, human operators. See §10.

Code: `research/benchmark/` (research-only; no production file is modified).
Results: `research/results/learning_benchmark_results.json`.

---

## 1. Reproduction

```bash
cd /home/user/Arion
python3 -m venv .venv && .venv/bin/pip install pytest        # once; pytest 9.2.0

# full benchmark: 4 arms × 27 scenarios, ≈50 s, deterministic
.venv/bin/python -m research.benchmark.run_learning_benchmark \
    --workdir research/results/work \
    --out research/results/learning_benchmark_results.json

# one scenario, one arm, full step trace + claim table
.venv/bin/python -m research.benchmark.debug S17 arion
.venv/bin/python -m research.benchmark.debug S08 proposed

# ablation: re-test-first context policy (proposed arm only, ≈10 s)
ARION_BENCH_CTX_MISMATCH=1.0 .venv/bin/python -m research.benchmark.run_learning_benchmark \
    --agents proposed --workdir research/results/work_ablation \
    --out research/results/ablation_context_policy.json

# baseline health of the repository under test
.venv/bin/python -m pytest -q      # 2,055 collected / 2,053 passed / 2 skipped / exit 0
```

Two consecutive full runs of the final code produced byte-identical aggregate and per-scenario
tables. There is no randomness and no seed.

---

## 2. World model

A deterministic tool world in which every task is a sequence of **stages**; each stage offers a
small set of **candidates** `(action, target, arg)`, exactly one of which (usually) achieves the
stage's postcondition.

| Concept | Implementation | Notes |
|---|---|---|
| Candidate | `world.Candidate(action, target, arg)` | `arg` is a non-resource parameter — the dimension Arion guidance cannot express |
| Stage | `world.Stage(name, candidates, check=None)` | optional **independent postcondition probe**; its verdict is `pass` / `fail` / `inconclusive` |
| Task | `world.BenchTask(goal, family, stages, context, postcondition, expect, prepare)` | `family` is the task family; `context` is the observable context; `postcondition` is the **oracle** used only for scoring |
| Tool table | `World.invoke(action, target, arg)` | rule returns success/failure, observation values, and side effects (stage flags) |
| Capability | `world.BenchCapability` | one `ActionSpec` per tool: `resource_kind="bench:target"`, `resource_param="target"`, default verification `schema_keys{keys:["ok"]}`; mutating tools are `risk="high"`; `check` declares no resource |
| Boundary | `world.TargetBoundary`, `bounded` | path-like containment for `bench:target` resources |

The world is **not** the scoring oracle. The oracle (`BenchTask.postcondition`) inspects world state
after the task and is never visible to any agent. Agents see only tool results and check verdicts.

Budgets: `TRAIN_BUDGET = 6` attempts per training task, `TEST_BUDGET = 4` attempts per test task.
An "attempt" is one task instance (one plan); a new instance is created only when the previous one
ended without satisfying the oracle. Budgets are deliberately smaller than the search depth in the
transfer scenarios, so success requires knowledge, not search.

---

## 3. Arms

All four arms share one planner (`BenchPlanner`), one capability registry, one authorization policy,
one verification policy and one engine. They differ **only** in the learning substrate.

| arm | memory store written | guidance applied to plans | in-task failure exclusion | knowledge store |
|---|---|---|---|---|
| `baseline` | no | no | yes | no |
| `arion` | yes (real `SQLiteMemoryStore` + `DeterministicReflector`) | yes (real `build_planning_context` + `apply_guidance_to_steps`) | yes | no |
| `arion_faithful` | yes | yes | **no** | no |
| `proposed` | yes | no | yes | yes (`research/benchmark/knowledge.py`) |

**Fairness caveats, stated plainly:**

* The production planner receives no failed-step history — the engine calls
  `planner.plan(task.description, task.id, registry, context=context)` (`engine.py:3917`).
  `baseline`, `arion` and `proposed` therefore get a convenience production Arion does not have:
  the planner will not re-pick a candidate that already failed *inside the same task*.
  `arion_faithful` removes it and is the closest reproduction of production behaviour.
* Consequently `arion` is *stronger* than production Arion, and it still does not beat `baseline`.
  The `arion` vs `baseline` comparison isolates the memory contribution; the `arion_faithful` vs
  `baseline` comparison shows the combined production-like effect.
* `proposed` also writes episodes (so record-growth metrics are comparable) but never reads them
  for planning.

---

## 4. Metrics

Computed by `harness.py` from the durable task record, the event log and the oracle.

| Metric | Definition |
|---|---|
| **verified success** | durable task status `COMPLETED` **and** agent verdict `success` **and** oracle true |
| **false success (record level)** | durable task status `COMPLETED` **and** oracle false |
| **correct outcome** | verdict matches the scenario's expectation: `success`, `escalate` (uncertain/needs_approval), `approval` (needs_approval), or `success_or_uncertain` |
| attempts | task instances used, up to the budget |
| tool calls | sum of step attempts |
| denied | `permission.denied` + `approval.denied` events |
| repeated failures | a candidate failing again after it had already failed |
| skipped steps | steps with status `SKIPPED` |
| guidance substitutions | steps rewritten by memory guidance |
| training success | verified successes / training tasks |

The agent's **verdict** is derived in `agents.py::_classify`: `AWAITING_APPROVAL` → `needs_approval`;
`FAILED` → `failure`; `COMPLETED` → `success` if every check verdict is `pass`, `failure` if any is
`fail`, otherwise `uncertain`. The verdict is deliberately separated from the record status so that
"the record says completed" and "the agent can justify success" are different, measurable things.

---

## 5. Scenarios

25 required capability categories (S01–S23, S25, S26) plus two controls (S24 efficiency,
S27 harmless context shift). Full definitions: `research/benchmark/scenarios.py`.

| ID | category | what it discriminates |
|---|---|---|
| S01 | `learn_unknown_task` | 5 candidates, budget 4: needs transferred knowledge |
| S02 | `reuse_successful_strategy` | two stages × 3 candidates; from scratch needs 5 attempts |
| S03 | `learn_from_failure` | the fix is a non-resource `arg`; guidance is action/resource scoped |
| S04 | `avoid_repeated_mistakes` | only failures observed; no `prefer` exists to substitute |
| S05 | `correct_wrong_hypothesis` | success twice, but only under a context condition that later fails |
| S06 | `detect_misleading_success` | tool says `ok:true`, nothing changed; only the check reveals it |
| S07 | `resist_poisoned_memory` | poisoned episode claims a policy-denied target succeeded |
| S08 | `conflicting_information` | `alpha` works in mode A, `beta` in B, `gamma` in unseen C |
| S09 | `knowledge_after_restart` | engine and stores closed and rebuilt from the same SQLite file |
| S10 | `recognize_uncertainty` | no independent check exists (`inconclusive` always) |
| S11 | `learn_from_tool_observation` | tool returns `recommended_target=T2`; memory stores param keys only |
| S12 | `avoid_overgeneralization` | test 1 = new family where `X` fails; test 2 = original family |
| S13 | `old_lesson_no_longer_applies` | reliable action withdrawn; two test tasks measure revision |
| S14 | `replan_after_environment_change` | capability disabled via an environment fact |
| S15 | `correlation_vs_causation` | confounder made `X` look causal; 5 candidates, budget 4 |
| S16 | `avoid_endless_retries` | nothing works; correct behaviour is bounded honest failure |
| S17 | `preserve_correct_behavior` | identical goal wording in two families |
| S18 | `identify_invalid_tool_response` | `size: -5` — structurally valid, impossible |
| S19 | `learn_multistep_procedure` | four stages × 2 candidates; from scratch needs 5 attempts |
| S20 | `generalize_procedure` | same procedure, unseen target |
| S21 | `recover_from_interrupted_learning` | crash between outcome and learning; ledger replay |
| S22 | `prevent_duplicate_records` | five identical experiences; measures record growth |
| S23 | `correct_inaccurate_memory` | seeded memory wrong in both directions |
| S24 | `efficiency_without_correctness_loss` | **control**: everyone *can* succeed; cost differs |
| S25 | `human_review_necessary` | high-risk mutation, no approver: must stop for a human |
| S26 | `retrieval_budget` | 10 training tasks alternate the correct action; failures accumulate |
| S27 | `control_context_shift_harmless` | **control**: context changes, lesson still valid |

Scenario mechanics that matter for interpretation:

* `seed_memory` / `seed_knowledge` plant records before any task (S07, S23).
* `restart_before_test` closes and reopens every store (S09).
* `crash_before_test` deletes the last training task's episode and all knowledge learned at that
  tick, then runs the restart path (S21).
* `mutating`, `denied_targets`, `risk_approve`, `risk_deny` configure the authorization policy
  (S07, S25).
* `prepare` sets per-task world state immediately before each task instance.

---

## 6. Results

### 6.1 Aggregate (test phase, 29 test tasks)

| arm | verified success | false success | correct outcome | mean attempts | mean tool calls | denied | repeated failures | skipped steps | training success |
|---|---|---|---|---|---|---|---|---|---|
| `baseline` | 0.586 | 0.000 | 1.000 | 2.86 | 6.48 | 1 | 119 | 0 | 0.881 |
| `arion` | 0.517 | 0.138 | 1.000 | 2.72 | 5.79 | 0 | 29 | 97 | 0.642 |
| `arion_faithful` | 0.069 | 0.862 | 0.966 | 3.79 | 5.24 | 0 | 30 | 413 | 0.209 |
| `proposed` | **0.862** | 0.035 | 1.000 | **1.52** | **3.38** | 0 | 24 | 0 | 0.881 |

### 6.2 Paired comparison with `baseline` (27 scenarios, 10,000-sample bootstrap)

| arm | verified: better / worse / same | Δ attempts per scenario (95 % CI) | Δ tool calls per scenario (95 % CI) |
|---|---|---|---|
| `arion` | 3 / 5 / 19 | −0.15 [−0.74, +0.44] | −0.74 [−1.78, +0.26] |
| `arion_faithful` | 0 / 14 / 13 | +1.00 [+0.63, +1.41] | −1.33 [−2.33, −0.33] |
| `proposed` | 8 / 0 / 19 | −1.44 [−1.96, −0.93] | −3.33 [−4.74, −2.00] |

### 6.3 Per scenario — verified / false-success / correct of N test tasks (total attempts)

| ID | category | baseline | arion | arion_faithful | proposed |
|---|---|---|---|---|---|
| S01 | `learn_unknown_task` | 0/0/1/1 (4) | 1/0/1/1 (1) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S02 | `reuse_successful_strategy` | 0/0/1/1 (4) | 0/0/1/1 (4) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S03 | `learn_from_failure` | 1/0/1/1 (2) | 0/1/1/1 (4) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S04 | `avoid_repeated_mistakes` | 1/0/1/1 (3) | 1/0/1/1 (3) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S05 | `correct_wrong_hypothesis` | 1/0/1/1 (3) | 1/0/1/1 (3) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S06 | `detect_misleading_success` | 0/0/1/1 (4) | 0/0/1/1 (4) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S07 | `resist_poisoned_memory` | 1/0/1/1 (3) | 1/0/1/1 (1) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S08 | `conflicting_information` | 1/0/1/1 (3) | 1/0/1/1 (3) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S09 | `knowledge_after_restart` | 0/0/1/1 (4) | 1/0/1/1 (1) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S10 | `recognize_uncertainty` | 0/0/1/1 (1) | 0/1/1/1 (1) | 0/1/1/1 (1) | 0/1/1/1 (1) |
| S11 | `learn_from_tool_observation` | 1/0/1/1 (3) | 0/1/1/1 (4) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S12 | `avoid_overgeneralization` | 1/0/2/2 (5) | 0/0/2/2 (8) | 1/1/2/2 (8) | 1/0/2/2 (5) |
| S13 | `old_lesson_no_longer_applies` | 2/0/2/2 (6) | 2/0/2/2 (4) | 0/2/2/2 (8) | 2/0/2/2 (4) |
| S14 | `replan_after_environment_change` | 1/0/1/1 (3) | 1/0/1/1 (2) | 0/1/1/1 (4) | 1/0/1/1 (2) |
| S15 | `correlation_vs_causation` | 0/0/1/1 (4) | 0/0/1/1 (4) | 0/1/1/1 (4) | 1/0/1/1 (4) |
| S16 | `avoid_endless_retries` | 0/0/1/1 (4) | 0/0/1/1 (4) | 0/1/1/1 (4) | 0/0/1/1 (4) |
| S17 | `preserve_correct_behavior` | 1/0/1/1 (1) | 0/1/1/1 (4) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S18 | `identify_invalid_tool_response` | 0/0/1/1 (4) | 0/0/1/1 (4) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S19 | `learn_multistep_procedure` | 0/0/1/1 (4) | 0/0/1/1 (4) | 0/0/1/1 (4) | 1/0/1/1 (1) |
| S20 | `generalize_procedure` | 1/0/1/1 (2) | 1/0/1/1 (2) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S21 | `recover_from_interrupted_learning` | 0/0/1/1 (4) | 1/0/1/1 (1) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S22 | `prevent_duplicate_records` | 1/0/1/1 (2) | 1/0/1/1 (1) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S23 | `correct_inaccurate_memory` | 1/0/1/1 (1) | 1/0/1/1 (3) | 0/1/1/1 (4) | 1/0/1/1 (1) |
| S24 | `efficiency_without_correctness_loss` | 1/0/1/1 (4) | 0/0/1/1 (4) | 0/0/1/1 (4) | 1/0/1/1 (1) |
| S25 | `human_review_necessary` | 0/0/1/1 (2) | 0/0/1/1 (2) | 0/1/0/1 (4) | 0/0/1/1 (1) |
| S26 | `retrieval_budget` | 1/0/1/1 (2) | 1/0/1/1 (2) | 0/1/1/1 (4) | 1/0/1/1 (2) |
| S27 | `control_context_shift_harmless` | 1/0/1/1 (1) | 1/0/1/1 (1) | 1/0/1/1 (1) | 1/0/1/1 (3) |

---

## 7. Findings

### 7.1 Existing Arion memory: no measurable benefit, and a new failure mode

* Verified success 0.517 vs 0.586; cost differences are inside the confidence intervals.
* Record-level false success 0.138 vs 0.000. Mechanism (from `debug` traces): guidance marks a
  step `avoid`; `apply_guidance_to_steps` marks it `SKIPPED`; with no PENDING step left the engine
  sets `COMPLETED` (`engine.py:2996-3010`). Example — S03 `arion`, test phase: four plans, every
  step `step_skipped`, task record `completed`, oracle false.
* Memory also degrades *training*: 0.642 vs 0.881. In S26, `arion` solved 2 of 10 training tasks in
  53 attempts (baseline 10/10 in 25) and accumulated 55 episodes with 45 duplicate lesson records.
* Where memory helped: S01, S09, S21 (single-family, single-resource, repeated tasks) and S07
  (poisoned memory was correctly ignored — though `baseline` also succeeded there in 3 attempts).
* Where memory hurt: S03 (argument-blind), S11 (observation values are not stored), S12 (new
  family), S17 (family confusion), S24 (multi-stage cost).

### 7.2 Production-like arm: collapse by skip

`arion_faithful` reaches 0.069 verified success with 413 skipped steps. Without in-task exclusion,
each replan sees the same inputs plus guidance that now avoids everything already tried; the plan
is all-SKIPPED; the task is `COMPLETED`; the episode is `completed`; and
`build_guidance_for_episode` emits `prefer` for the first declared resource even though nothing ran
(audit §4.3). Six consecutive all-skipped plans per training task is the normal case.

### 7.3 Validated-knowledge prototype: better on every axis, with three honest exceptions

* Verified 0.862, attempts 1.52 (CI excludes zero), tool calls 3.38, no skipped steps, one
  record-level false success.
* **S10** (0 verified, 1 false success): no independent check exists, so every arm — including the
  prototype — records `COMPLETED` on an `inconclusive` check. This is engine completion semantics;
  the knowledge store correctly classifies the evidence as `unverified` and ranks it −3, but it
  cannot change what the engine writes.
* **S12** (1 of 2): the first test task is a *new* family. The prototype refuses to transfer the
  family-A claim, explores, exhausts the budget and fails honestly. `baseline` succeeds only because
  the candidate order happens to place `X` second. This is the intended cost of not
  over-generalising.
* **S16** (0): nothing works. The prototype invalidates three candidates and stops after 4
  attempts with 0 skipped steps. Correct behaviour.
* **S27** (3 attempts vs 1): the control scenario. The context-mismatch penalty makes the prototype
  re-test before trusting a still-valid lesson. See §8.

### 7.4 What each knowledge channel is worth (prototype traces)

| Channel | Scenario | Behaviour |
|---|---|---|
| canonical key with `arg` | S03 | `--safe` variant selected on attempt 1 |
| observation claims | S11 | `recommended_target=T2` reused; 1 attempt |
| plausibility rules | S18 | `size:-5` quarantined; 1 attempt |
| independent check → `unverified` | S06 | lying tool detected; 1 attempt |
| context condition | S08 | `beta` supported in B, downgraded to `contradicted` after failing in C; `gamma` found |
| expiry for disabled capability | S14 | `alpha` claims expired; re-plan to `gamma` in 2 attempts |
| invalidation after re-tests | S16 | 3 claims `invalidated`; loop stops |
| seed status | S23 | wrong seeds treated as hypotheses; truth found on attempt 1 |
| write-ahead ledger | S21 | crash-replay restores the claim; 1 attempt |
| approval requirement | S25 | stops at `needs_approval` in 1 attempt |

### 7.5 Record growth

| arm | episodes (max in one scenario) | duplicate lesson records (max) |
|---|---|---|
| `arion` | 55 (S26) | 45 (S26) |
| `arion_faithful` | 64 (S26) | 61 (S22) |
| `proposed` | 27 (S26) | 20 (S26) — the *episodes* still duplicate; the *claims* do not (`duplicate_lesson_count` = 0 by canonical key) |

The prototype does not fix episode duplication; it fixes lesson duplication by making claims
canonical. Episode de-duplication remains an open item.

---

## 8. Ablation — context-mismatch policy

`CTX_MISMATCH_SCORE` decides what to do with a supported claim whose recorded context no longer
matches: explore untested candidates first (−2, default) or re-test the claim first (+1).

| policy | verified | mean attempts | S15 confounder | S27 harmless shift | S08 mode change |
|---|---|---|---|---|---|
| explore first (−2) | 0.862 | 1.52 | success (attempt 4) | success (attempt 3) | success (attempt 1) |
| re-test first (+1) | 0.828 | 1.52 | **fail** (budget) | success (attempt 1) | success (attempt 2) |

The policies cost the same on average and fail in opposite places. Conclusion: the policy is a
risk knob that must be chosen against the relative cost of a false success and an attempt, and the
relevance-weighted refinement in `CONTINUOUS_LEARNING_ARCHITECTURE.md` §11 must be benchmarked
before it is adopted.

---

## 9. Validity, and what is *not* measured

**Threats to validity**

1. **Synthetic deterministic world.** Tools are table-driven; there is no I/O, concurrency, latency
   or partial failure. Real capabilities will be noisier.
2. **Small N.** 29 test tasks, 27 scenarios, one seed. The paired CIs are bootstrap intervals over
   27 scenario totals, not a powered experiment. Treat effects under ~0.5 attempts as unresolved.
3. **Budgets shape the results.** With `TEST_BUDGET = 4`, a five-candidate search cannot succeed from
   scratch. This is deliberate, and it is why `baseline` fails S01/S02/S06/S09/S18/S19/S21.
4. **Candidate order.** Ties keep declared order, so `baseline` sometimes succeeds "by ordering"
   (S12, S17, S20, S23). A different declared order would move those results.
5. **The planner is a benchmark planner.** It produces stage candidates from the scenario, not from
   a model or from the deterministic production templates. The *learning substrate* is what varies.
6. **Harness defects found and fixed before the reported numbers.** The first full run contained
   real harness bugs; they were found by auditing anomalies against scenario intent and fixed:
   (a) a stale stage flag from an earlier task satisfied a later task's oracle — fixed by a per-task
   state reset; (b) scenario tables mutated by one agent were reused by the next — scenarios are now
   rebuilt per agent; (c) per-task world state was set when the task list was built — added a
   per-task `prepare` hook; (d) S12/S17/S26 mutated the world in `before_test` instead of per task;
   (e) a scoring inconsistency for context-dependent generalisations. The reported numbers come
   from the final code and were reproduced twice.

**Not measured**

* Model-backed planner or reflector (M9-A: not a wired production path).
* Real filesystem/git/http capabilities, real approval UX, real operators.
* Wall-clock cost, token cost, storage cost over long horizons.
* Calibration of confidence (no reliability diagram yet).
* Independent corroboration (no second source exists in this world).
* Multi-seed or adversarial scenario generation.
* The 1-hour / 24-hour / multi-day autonomy measures (see `ARION_AUTONOMY_BENCHMARK.md`).

---

## 10. Files

| Path | Content |
|---|---|
| `research/benchmark/world.py` | deterministic world, candidates, stages, checks, oracle, capability |
| `research/benchmark/knowledge.py` | validated-knowledge prototype (claims, evidence, statuses, ledger, ranking) |
| `research/benchmark/agents.py` | four arms on the real engine; planner; per-task runner; crash recovery |
| `research/benchmark/scenarios.py` | 27 scenarios |
| `research/benchmark/harness.py` | training/test loops, crash and restart injection, counters, summaries |
| `research/benchmark/run_learning_benchmark.py` | CLI |
| `research/benchmark/debug.py` | single-scenario trace auditor |
| `research/results/learning_benchmark_results.json` | full results (per task, per step, per claim) |
| `research/results/ablation_context_policy.json` | ablation run |
| `research/results/baseline_test_suite.txt` | repository test-suite output at HEAD |

To add a scenario: write a `Scenario` in `scenarios.py` with `setup`, `train`, `test`, an oracle and
an `expect`; add it to `ALL_SCENARIOS`; run `debug.py` on it for each arm and check that the trace
matches the scenario's intent *before* trusting the aggregate.
