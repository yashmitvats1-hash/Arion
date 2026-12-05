# ARION_LEARNING_AUDIT

**Question:** what does Arion actually learn today, and does that learning make it better?

**Auditor:** independent architecture research workstream (Arena 2). Read-only against production code.
**Repository state:** `yashmitvats1-hash/Arion`, branch `arena/01f52669-arion`, base `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`, working tree clean.
**Date:** 2026-12-03.

---

## 0. Method and evidence rules

Three independent sources of evidence are used, and they are kept apart on purpose:

| Evidence class | What it is | What it can support |
|---|---|---|
| **A. Source reading** | Exact file/line references into `arion/` | What the code *can* do and what it *cannot* express |
| **B. Existing tests** | `tests/test_learning*.py`, `test_poisoning.py`, … | Behavioural invariants the project already enforces |
| **C. Measured benchmark** | `research/benchmark/` (27 scenarios × 4 arms, 29 test tasks) | Whether learning changes future performance, and by how much |

A claim is only labelled "measured" when it comes from (C). Source reading alone never establishes
that learning helps. The benchmark is a research harness outside the `arion` package; it does not
modify production code.

Baseline health check at HEAD: `.venv/bin/python -m pytest -q` → **2,055 tests collected in 182 files,
2,053 passed, 2 skipped, 0 failed, exit 0** (≈4 min). The two skips are the opt-in live-provider
smoke test. Output kept in `research/results/baseline_test_suite.txt`.

---

## 1. Executive answers to the seven audit questions

| # | Question | Answer | Evidence |
|---|---|---|---|
| 1 | Does Arion genuinely improve from experience? | **Not demonstrated. In the benchmark, memory made results slightly worse, not better.** A real closed loop exists and does change later plans, but verified success fell from 0.586 (no memory) to 0.517 (Arion memory), and record-level false success rose from 0.000 to 0.138. | §3, §7 (C) |
| 2 | Does it only store things, or do stored things change planning? | **Stored things do change planning** — through three channels: step-level guidance (substitute / skip), strategy selection, and belief-derived strategy rules. | §2 (A) |
| 3 | Does it distinguish verified knowledge from hypotheses? | **No.** There is no epistemic status anywhere. `Reflection.confidence` is a self-asserted `low/medium/high`; `Belief` has confidence, importance, provenance and source, but no hypothesis/verified state, no evidence class, no expiry. A step that succeeded with *no* verification policy is recorded as `unverifiable` in the episode and then still becomes `prefer` guidance. | §4 (A) |
| 4 | Does it recognise when a lesson is wrong? | **Only in the weak sense of "the same resource failed again".** There is no contradiction detection, no context dimension, and no way to attach a negation to an existing lesson. A lesson learned in one task family actively corrupted a different family in the benchmark (S17). | §5 (A, C) |
| 5 | Can it revise or invalidate memories? | **Partially, and mostly by hand.** Beliefs are versioned and superseded, but only when a *strictly higher* confidence arrives for the *exact same statement string*. Storage is unbounded; pruning is operator-invoked only. | §6 (A) |
| 6 | Does it learn without a human telling it what to learn? | **No.** Learning is triggered only by terminal tasks of externally submitted goals (or an explicit catch-up call). There is no hypothesis formation, no experiment selection, no self-generated learning objective. The deterministic reflector is a fixed template. | §2.4, §8 (A) |
| 7 | What are the biggest bottlenecks? | 1. Completion semantics treat SKIPPED steps as done. 2. Guidance has no context/argument granularity and never expires. 3. No epistemic status or verification of lessons. 4. Unverified and never-executed outcomes become `prefer` guidance. 5. Learning is passive (terminal tasks only). 6. Retrieval is token overlap with a top-5 budget and no lesson de-duplication. 7. No in-repo performance measurement. | §9 |

---

## 2. What Arion learns now — the loop as implemented

### 2.1 Trigger and record

```
terminal task (COMPLETED / FAILED)
  └─ engine._record_memory(task)                         arion/orchestration/engine.py:5294
       ├─ build_episode_from_task(task, events, registry) arion/memory/lifecycle.py:51
       │    ├─ outcome = episode_outcome_for(...)         arion/memory/lifecycle.py:26
       │    ├─ resources (declared resource per step)     arion/memory/lifecycle.py:83-101
       │    ├─ verification{passed,failed,policies,unverifiable}  lifecycle.py:108-120
       │    └─ failures / denials                          lifecycle.py:122-147
       ├─ memory.record_episode(episode)                  arion/memory/store.py:269
       ├─ reflector.reflect(episode) → record_reflection   arion/memory/reflector.py:35 / store.py:456
       ├─ _derive_beliefs(episode, reflection)            engine.py:5502 → cognition/deriver.py:50
       └─ _consolidate(task.id)                           engine.py:5554 → memory/consolidation.py:98
```

Crash catch-up exists and is idempotent: `Engine.learn_from_terminal_tasks(limit=200)`
(`engine.py:5453`) records an episode for every terminal task that has none.

Durability is inherent (SQLite). The store enforces three uniqueness invariants so a repeated
learn pass cannot pile up duplicates: one episode per task, one reflection per episode, one
consolidation per canonical source set (`memory/store.py:269`, `:456`, `:559`;
`canonical_source_key` at `:77`).

### 2.2 Retrieval into a planning context

```
engine._build_planning_context(...)                       engine.py:5154
  └─ build_planning_context(retriever, goal, budget, capabilities)   memory/retrieval.py:100
       ├─ retriever.retrieve(goal, top_k=5)               memory/retrieval.py:40
       │    score = 2.0·|goal tokens ∩ episode tokens|
       │          + 1.0·|capability tags|
       │          + 1.5 failed | 1.0 denied | 0.5 recovered
       │          + 0.5·importance
       │    relevance gate: ≥1 shared goal token or a capability tag
       │    sort (score, created_at) desc, take top_k
       ├─ reflections: linked to those episodes first, then most recent, ≤3
       └─ DeterministicMemoryGuidance().build(episodes, reflections)  memory/guidance.py:267
```

Budget defaults (`memory/models.py::ContextBudget`): 5 episodes, 3 reflections, 4,000 characters.
Provenance is recorded as ids only (`ctx.provenance["episode_ids"]`, …).

### 2.3 Three channels by which memory changes a later plan

1. **Step-level guidance** — `apply_guidance_to_steps` (`memory/guidance.py:303`) rewrites a plan
   without mutating the input, in a fixed order:
   *resource substitution* → *action substitution* → *explicit SKIPPED with provenance*.
   It is applied by both planners (`intelligence/planner.py`, `intelligence/model_planner.py`).
   The engine refuses forged statuses: a step that is neither PENDING nor SKIPPED on entry is
   rejected (`engine.py:3973-3978`).
2. **Strategy selection** — `StrategySelector.select` (`cognition/strategy.py:207`) is a
   five-rule ladder: `blocked_missing_capability` → `defer_retry` (belief says blocked) →
   `avoid_known_failures` (memory avoid guidance, escalating to `defer_retry` if already tried) →
   `capability_verified` (belief says achievable) → `direct`. A bounded outcome-preference layer
   (`_prefer_from_history`, `:335`) can upgrade `direct` only, using at most 20 durable outcome rows.
3. **Beliefs** — `DeterministicBeliefDeriver.derive` (`cognition/deriver.py:50`) turns
   episodes + reflections + guidance into `Belief` rows that feed rules 2 and 4 above.

### 2.4 Where the loop stops

* Learning only ever starts from a **terminal task** produced by an externally submitted goal
  (`submit_goal` / `create_task` / `execute_goal`, `engine.py:1664-1692`), or from an explicit
  `learn_from_terminal_tasks` call. Nothing in `arion/` forms a hypothesis, chooses an experiment,
  or creates a learning objective.
* The deterministic reflector (`memory/reflector.py:35`) emits fixed-template text. The
  model-backed reflector is wired only when a provider is configured **and** `reflection_enabled`
  is set (`bootstrap.py`); `tests/smoke/test_live_provider.py` is skipped by default.
* Consolidation runs after every terminal task, but consolidation lessons reach beliefs only via
  `CognitiveState.refresh_from_memory(include_consolidations=True)`; the default is `False`
  (`cognition/state.py:81`) and the only caller is the CLI (`interfaces/cli.py:1397`).

---

## 3. Q1 — Does experience produce genuine improvement?

### 3.1 What the repository proves today

`tests/test_learning.py` is the acceptance gate. It shows a *behavioural* difference: without
memory the deterministic planner reads `README.md`; after a denied episode plus a completed
`notes.txt` episode, the planning context yields `avoid` (README.md) and `prefer` (notes.txt) and
the next plan reads `notes.txt`. It also asserts provenance ids, the two-cycle failure feedback
loop and the absence of duplicate-lesson pile-up.

That is a real, tested, closed loop. It is **not** a performance measurement: the test asserts
"plan B ≠ plan A", not "the agent succeeds more often or more cheaply". No file in the repository
measures learning as improved future performance. `scripts/demo_adr013_learning_loop.py` and
`demo_adr015_strategy_learning.py` are demonstrations of the same kind.

### 3.2 What the benchmark measured

Four arms, one planner, one in-task verification policy, 27 scenarios, 29 test tasks
(full specification and per-scenario table in `ARION_LEARNING_BENCHMARK.md`):

| arm | verified success | record-level false success | correct outcome | mean attempts | mean tool calls | training success |
|---|---|---|---|---|---|---|
| `baseline` (no memory) | 0.586 | 0.000 | 1.000 | 2.86 | 6.48 | 0.881 |
| `arion` (memory + guidance, plus in-task failure exclusion) | 0.517 | 0.138 | 1.000 | 2.72 | 5.79 | 0.642 |
| `arion_faithful` (memory + guidance, no in-task exclusion) | 0.069 | 0.862 | 0.966 | 3.79 | 5.24 | 0.209 |
| `proposed` (validated-knowledge prototype) | 0.862 | 0.035 | 1.000 | 1.52 | 3.38 | 0.881 |

Paired per-scenario comparison against `baseline` (27 scenarios, 10,000-sample bootstrap):

| arm | verified: better / worse / same | Δ attempts (95 % CI) | Δ tool calls (95 % CI) |
|---|---|---|---|
| `arion` | 3 / 5 / 19 | −0.15 [−0.74, +0.44] | −0.74 [−1.78, +0.26] |
| `arion_faithful` | 0 / 14 / 13 | +1.00 [+0.63, +1.41] | −1.33 [−2.33, −0.33] |
| `proposed` | 8 / 0 / 19 | −1.44 [−1.96, −0.93] | −3.33 [−4.74, −2.00] |

Read honestly:

* **`arion` vs `baseline` is indistinguishable from zero on cost** (both CIs straddle 0) and
  *negative* on verified success. The five scenarios where memory made things worse are
  S03, S11, S12, S17, S24; the three where it helped are S01, S09, S21.
* The `arion` arm is *more* capable than production Arion: it carries an in-task failure exclusion
  that the production planner does not have (the engine calls
  `planner.plan(task.description, task.id, registry, context=context)` — `engine.py:3917` — with no
  failed-step history). It still does not beat no-memory.
* `arion_faithful` is the closest reproduction of the production planner's inputs. It is worse than
  baseline in 14 scenarios and better in none. Its *lower* tool-call count is not efficiency: it is
  413 SKIPPED steps — work that was never attempted.
* Training-phase success also drops with memory (0.881 → 0.642 → 0.209). Memory is hurting the
  agent while it is learning, not only afterwards.

**Audit conclusion for Q1:** the mechanism is real; the benefit is not. On this benchmark the
existing memory substrate is net-negative, and the dominant failure is not "wrong lesson" but
"lesson applied where it does not belong, then the task is recorded as completed anyway".

---

## 4. Q2 and Q3 — store-only versus planning; verified versus hypothesis

### 4.1 Stored knowledge does reach the planner (Q2)

Confirmed by source (§2.3) and by the benchmark: the `arion` arm shows guidance provenance on
individual steps (`action_substitution`, `step_skipped`) in `research/results/learning_benchmark_results.json`,
e.g. S03/S17 traces reproduced with
`.venv/bin/python -m research.benchmark.debug S17 arion`.

### 4.2 There is no verified/hypothesis distinction (Q3)

* `Reflection.confidence` is `low|medium|high`, produced by the reflector itself
  (`memory/models.py`, `memory/reflector.py`, `memory/model_reflector.py`); it is copied verbatim
  into guidance (`memory/guidance.py:186`).
* `Belief` (`cognition/models.py`) carries `confidence`, `importance`, `provenance`, `source`,
  `version`, timestamps. It has **no** status field, no evidence class, no expiry, no link to a
  contradicting belief.
* The one place where the system *knows* an outcome was not verified —
  `episode.verification["unverifiable"]` (`memory/lifecycle.py:108-120`, "so that 'executed' can
  never again be silently equated with 'achieved'") — is **never read by the guidance builder**.
  `build_guidance_for_episode` (`memory/guidance.py:181-264`) branches on `episode.outcome` only.
* Measured consequence: in S10 the tool reports success and the independent check is
  `inconclusive`; every arm records the task `COMPLETED`. The `arion` arm then issues `prefer`
  guidance for the unverified action and repeats it on the next task — a false success at record
  level (0.138 aggregate; S03, S10, S11, S17 for the `arion` arm).

### 4.3 A `prefer` can be manufactured by a task in which nothing ran

`build_episode_from_task` lists a declared resource for **every** step regardless of status
(`memory/lifecycle.py:83-101`). For a `completed` episode whose steps were all SKIPPED,
`_first_successful_resource` returns `None` and the code falls back to `_first_resource(episode)`
(`memory/guidance.py:150-163`, `:245-262`) — so the episode yields `prefer` for a resource that was
never executed. Because `episode_outcome_for` (`lifecycle.py:26-45`) returns `completed` for any
`COMPLETED` task, this happens on every all-skipped completion.

Measured: `arion_faithful` produced 413 skipped steps and 0.862 record-level false success; in
S16 its training tasks are six consecutive plans in which every step is `step_skipped`.

---

## 5. Q4 — Does it recognise a wrong lesson?

**What exists.** A failed step's resource becomes an `avoid` entry targeted at that step
(`memory/guidance.py:221-243`). Repeated failure of the same resource therefore produces repeated
avoidance. Beliefs derived from failures contain the word "failed", which can trigger strategy
rule 2.

**What does not exist.**

* No contradiction detection: nothing compares a new observation with a stored claim and notices
  disagreement. `recompute`-style logic does not exist for episodes, reflections, guidance or beliefs.
* No context dimension: guidance is keyed by `(category, capability, action, resource)`
  (`memory/guidance.py:277-291`). It cannot express "X works on family A but not family B", nor
  "X works with `--safe` but not without it".
* No negation: a belief's identity is the exact `(category, statement)` pair, enforced by a partial
  unique index (`cognition/store.py:233-404`). "X on R is achievable" and "X on R fails" are two
  unrelated lineages and can both be active.
* Fragile string rules: strategy rule 2 fires on any semantic/procedural belief whose statement
  contains `"not permitted"` or `"failed"` and shares **one whitespace token** with the goal
  (`cognition/strategy.py:252-262`, `_goal_related` at `:397`). A belief about an unrelated goal
  that happens to share the word "the", "on" or a unit name defers the goal.

**Measured.** S17 (same goal wording, two task families): after learning that `X` works in family B,
the `arion` arm substitutes `X` in family A, where it fails; the failure then marks `Z` as `avoid`;
every later plan skips `Z` and the task is recorded `COMPLETED` with the goal unmet. S03: one
failure of `alpha` with an empty argument permanently skips *all* variants of `alpha`, including
the `--safe` variant that works. S24: memory made training worse than no memory (1/2 vs 2/2
training successes, 10 vs 8 attempts, 7 duplicate lesson records) and the test then failed after
4 attempts and 20 tool calls.

---

## 6. Q5 — Revision, invalidation, expiry, pruning

| Mechanism | Exists? | Where | Limitation |
|---|---|---|---|
| Belief versioning + supersession | yes | `cognition/store.py:233-404` | Identity is the exact statement string; a new revision is created **only** for strictly higher confidence; equal or lower confidence is silently adopted (no change, no event). Contradiction with a different wording is invisible. |
| Belief invariant repair | yes | `cognition/store.py:404` | Repairs duplicate active rows; does not revise content. |
| Superseded-belief pruning | yes, manual | `cognition/store.py:894`; CLI `cognition prune-superseded` | Operator-invoked; nothing schedules it. |
| Plan-history pruning | yes, manual | `cognition/store.py:972`; CLI `cognition prune-plans` | Same. |
| Episode pruning | yes, manual | `memory/store.py:654`; CLI `memory prune` | Same. |
| Strategy-outcome history bound | yes | `cognition/strategy.py:335` (`_OUTCOME_HISTORY_MAX` = 20 rows) | Bounded read window only; rows are never invalidated by later evidence. |
| Guidance expiry / TTL | **no** | — | One failure is a permanent `avoid`. |
| Claim invalidation on contradiction | **no** | — | — |
| Re-validation against world state | **no** for guidance | `cognition/world_state.py` tracks facts and staleness, but guidance never consults it. |

Storage growth is unbounded by default: consolidation (`memory/consolidation.py:98`) merges similar
episodes into `ConsolidationRecord`s but never deletes episodes. Measured duplicate lesson records
(same lesson text under different ids): up to 45 in S26 and 61 in S22 for the faithful arm.

---

## 7. Q1/Q4 measured detail — how the false successes happen

Root cause, from source: when no PENDING step remains, the task is marked `COMPLETED` regardless of
how many steps were SKIPPED.

```
pending = [i for i, st in enumerate(task.steps) if st.status == StepStatus.PENDING]
if not pending:
    ...
    # every step handled -> terminal COMPLETED (existing semantics)
    skipped = sum(1 for st in task.steps if st.status == StepStatus.SKIPPED)
    task.status = TaskStatus.COMPLETED
    ...
    self._emit("task.completed", ..., detail={"steps": len(task.steps), "skipped_steps": skipped})
```

`arion/orchestration/engine.py:2996-3010`; the same rule exists in the multi-task driver at
`engine.py:3652-3658`. `_step_deps_terminal` also treats SKIPPED as terminal
(`engine.py:4108-4114`). The goal-level postcondition is not re-checked against skips.

This is the behaviour that issue #22 tracks as **F03** ("memory-skipped required step must not
satisfy postcondition", High). The benchmark quantifies it: a record-level false-success rate of
**0.138** for `arion` and **0.862** for `arion_faithful`, versus **0.000** for no memory.

The second, independent root cause is verification: when the only check is `inconclusive`
(S10), the record still says `COMPLETED`. No arm escapes this, because it is engine semantics, not
a memory defect.

---

## 8. Q6 — Learning without being told what to learn

* **Trigger:** terminal task of a submitted goal, or an explicit catch-up call. There is no
  curiosity mechanism, no gap detection, no experiment planner, no prioritisation of what to learn.
* **Content:** the deterministic reflector is a template; the belief deriver is a template; the
  consolidator merges lesson strings by token similarity. The *only* non-template learning content
  is resource names and error strings.
* **Model-backed path:** `ModelReflector` requires a provider **and** `ARION_LLM_REFLECTION`;
  `RealModelPlanner` is a seam with deterministic fallback (M9-A:
  `docs/m9-architecture-sequencing-proposal.md` — "working seam, not a wired production path").
  Reflection text is validated by `memory/reflection_schema.py`, which forbids authority fields —
  a good control, and the reason `tests/test_poisoning.py` passes — but it validates *shape*, not
  *truth*.
* **Self-generated objectives:** none. `GoalManager` (`cognition/goals.py:62`) creates goals with
  `source="cli"` by default; nothing else creates goals.

What Arion *can* do without being told is narrow but real: after a failure it will avoid the failed
resource, and after a success it will prefer the successful one. Both are single-resource,
context-free, permanent rules.

---

## 9. Q7 — Bottlenecks, ranked by measured impact

| # | Bottleneck | Source | Measured effect | Fix direction |
|---|---|---|---|---|
| 1 | SKIPPED steps satisfy completion | `engine.py:2996-3010`, `:3652-3658` | 0.138 / 0.862 record-level false success | A task with a skipped *required* step must not be COMPLETED; emit a distinct terminal state and require a goal-level postcondition check (F03). |
| 2 | Guidance is context-free, argument-blind and permanent | `memory/guidance.py:181-264` | S03, S11, S17, S24 regressions; training success 0.881 → 0.642 | Claims with context, argument granularity, TTL and re-validation. |
| 3 | No epistemic status; unverified success becomes `prefer` | `lifecycle.py:108-120` vs `guidance.py:245-262` | S06, S10, S18 | Only verified outcomes may change planning; everything else is a hypothesis to be tested. |
| 4 | `prefer` from never-executed steps | `lifecycle.py:83-101` + `guidance.py:150-163` | `arion_faithful` collapse (413 skips) | Guidance must be derived from *executed* steps only. |
| 5 | No contradiction detection or invalidation; belief identity is a string | `cognition/store.py:233-404` | S17 corruption; both "achievable" and "fails" can be active | Claim model with evidence, status and contradiction links. |
| 6 | Passive learning only | `engine.py:5294`, `:5453` | No scenario in which the agent explores on its own | Observe → hypothesise → experiment loop with a budget. |
| 7 | Retrieval: token overlap, top-5, no lesson de-dup | `memory/retrieval.py:40-97` | Up to 45–61 duplicate lesson records; S26 training 2/10 | De-duplicate lessons; rank by evidence, not by failure salience. |
| 8 | Strategy rule 2 substring fragility | `cognition/strategy.py:252-262`, `:397` | Not isolated by the benchmark; source-level hazard | Replace token overlap with claim–goal matching. |
| 9 | No in-repo performance measurement | `tests/test_learning.py` asserts plan difference only | Learning claims cannot be verified | Adopt `research/benchmark/` as a regression gate. |

---

## 10. What the audit does *not* claim

* It does not claim Arion's memory is useless in its intended domain. The benchmark world is
  deterministic and synthetic, with 5-candidate stages and a 4-attempt test budget chosen so that
  transfer is necessary. Real filesystem tasks may behave differently.
* It does not claim the `proposed` prototype is production-ready. It is a reduced reference
  implementation of Tasks 2–3 living in `research/benchmark/knowledge.py`.
* It does not claim any security defect. `tests/test_poisoning.py` shows poisoned memory stays
  informational text, the policy identity is unchanged and authorization is still denied. The
  defects found here are *learning* and *completion-semantics* defects.

---

## 11. Reproduction

```bash
cd /home/user/Arion
python3 -m venv .venv && .venv/bin/pip install pytest          # once
.venv/bin/python -m pytest -q                                   # baseline suite

# learning benchmark (≈50 s, deterministic)
.venv/bin/python -m research.benchmark.run_learning_benchmark \
    --workdir research/results/work \
    --out research/results/learning_benchmark_results.json

# single-scenario trace, e.g. the S17 corruption
.venv/bin/python -m research.benchmark.debug S17 arion
```

Artefacts: `research/results/learning_benchmark_results.json`,
`research/results/ablation_context_policy.json`, `research/results/baseline_test_suite.txt`.

---

## 12. Where to go next

* `CONTINUOUS_LEARNING_ARCHITECTURE.md` — the lifecycle that fixes bottlenecks 2, 3, 5, 6.
* `KNOWLEDGE_VALIDATION_DESIGN.md` — the seven knowledge classes that fix bottleneck 3 and 5.
* `ARION_LEARNING_BENCHMARK.md` — full specification, per-scenario results, ablations, limits.
* `ARION_AUTONOMY_RED_TEAM.md` — the completion-semantics and guidance defects as reproducible
  failure modes.
