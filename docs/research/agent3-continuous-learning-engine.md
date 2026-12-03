# Arion — Continuous Learning Engine: Research & Design

**Status:** RESEARCH AND DESIGN ONLY. Nothing in this document is implemented.
No production code, test, schema or configuration was modified in producing it.
Every proposed component is named as a proposal; every claim about today's
system is labelled **[FACT]** and is backed by a file reference, an executed
command, or a reproduction script in Appendix A.

**Branch:** `arena/b359d664-arion` (base `8e490ef`, `main`)
**Date:** 2026-12-03
**Scope:** Tasks 1–12 of the Agent 3 mission: audit the existing learning
architecture, separate the kinds of learning, design a continuous learning
loop (Observe → Identify Gap → Hypothesize → Experiment → Evaluate → Correct →
Retest → Validate → Consolidate), and specify gap detection, hypothesis
generation, safe experimentation, scheduling, repetition and stopping rules,
prioritization, restart survival, interfaces, pseudocode, benchmarks, failure
analysis and an honest capability assessment.

---

## 0. Executive summary

**What Arion has today is a memory-driven planning-feedback loop, not a
learning engine.** It records a structured episode for every terminal task,
writes a reflection, merges repeated lessons, derives beliefs, and lets
retrieved experience re-target a *later* plan. That loop is real, durable,
idempotent, adversarially tested, and it demonstrably changes behaviour
(`tests/test_learning.py::test_prior_experience_changes_planning_decision`
passes at HEAD). It is also **passive** (it only learns when a production task
happens to terminate), **unevaluated** (nothing ever checks whether a lesson
helped), **unbounded in the wrong direction** (belief rows grow linearly with
episodes), and **amnesiac** (retrieval can only see the 50 most recent
episodes, so validated knowledge becomes unreachable as history grows).

Five findings from this audit matter more than the rest:

1. **[FACT] Retrieval recall collapses with history.** The retriever's
   candidate set is the 50 most recent episodes
   (`arion/memory/retrieval.py:59-61` → `search_episodes` is
   `ORDER BY created_at DESC LIMIT`). With 20 relevant episodes spread
   uniformly over history, recall within the 5-episode budget is 5/20 at
   N=50 and N=200, 1/20 at N=1000, and **0/20 at N≥5000**. A lesson learned
   today is invisible to planning after roughly 50 further tasks.
2. **[FACT] The learning loop can convert a denial into a "completed" goal
   and a false belief.** Memory guidance may mark a step `SKIPPED`; a task
   whose steps are all `SKIPPED` reaches `COMPLETED`
   (`engine.py:3000-3010`), a goal counts `SKIPPED` steps as *handled*
   (`cognition/progress.py:235,330-345`), and the episode builder records
   `outcome="completed"` with a **high-confidence** reflection and a
   `prefer` guidance entry for a resource that was never read
   (`memory/lifecycle.py:29-46`, `memory/guidance.py:216-243`). Reproduced
   end-to-end in Appendix A.5.
3. **[FACT] Beliefs that drive strategy selection are evicted by procedural
   noise.** Every episode creates one *unique* procedural belief
   (the reflection lesson embeds the goal text), so the beliefs table grows
   1:1 with episodes; the strategy selector reads only
   `list_beliefs(limit=100)` (`engine.py:3997`, `engine.py:5257`). At N≥200
   episodes that window contains **procedural beliefs only** — the semantic
   beliefs that Rules 2 and 4 of `StrategySelector` depend on are gone.
4. **[FACT] The strategy-outcome "learning" window is lexicographic, not
   recent.** `list_strategy_outcomes` orders by `(goal_id, plan_version)`
   (`cognition/store.py:869-884`) and the selector keeps the first 20 rows
   (`cognition/strategy.py:117,333`). With 50+ goals, the window covers only
   the lexicographically first 10 goals; newer goals never enter it.
5. **[FACT] There is no scheduler, no gap detection, no hypothesis, no
   experiment, no evaluation, no stopping rule.** Learning happens inline at
   task termination (`engine._record_memory`) and in one manually invoked
   catch-up pass (`engine.learn_from_terminal_tasks`, called only by a demo
   script and tests). There is no `arion learn` CLI. Nothing measures whether
   learning improved anything.

**The proposal** is a `arion/learning/` subsystem built entirely on seams the
repository already trusts: SQLite behind a store protocol, durable claims
inside `BEGIN IMMEDIATE` with DB-level unique indexes, revision-CAS,
lease-based work rows, DWRR fairness, bounded backoff, strict output schemas
that forbid authority-bearing fields, and an absolute rule that **learning may
write only informational state and may propose, never authorize**. It adds:

- a **nine-stage loop** with a durable state machine per *learning unit*;
- **fifteen typed gap kinds** with deterministic signature keys, so the same
  gap is never re-learned twice and never lost;
- **falsifiable hypotheses** with pre-registered predictions and decision
  rules, generated deterministically (model-backed generation is an opt-in
  seam behind a strict schema);
- **six experiment types**, of which five perform **no production I/O at all**
  (authorization replay, plan replay, shadow execution in a disjoint
  sandbox+database, held-out evaluation, adversarial probes) and one is a
  budgeted, read-only, fully-authorized probe;
- a **tick-based scheduler** with leases, per-kind ceilings, DWRR fairness,
  exponential backoff, a novelty requirement for retests, a circuit breaker,
  and nine explicit stopping criteria;
- **LessonCards**: relevance-addressed, evidence-typed, decaying, versioned
  knowledge units that survive the recency window and are the unit of
  retention;
- an **achievement predicate** and a **held-out evaluation set**, because
  today's `COMPLETED` is not a trustworthy reward signal (finding 2).

**How to read the rest of this document.** Part I (§1–§3) is the audit: what
exists, what is broken, what was measured, and how the four kinds of learning
map onto Arion. Part II (§4–§17) is the proposed architecture: design
principles, components, data model, the nine-stage contracts, three state
machines, the gap taxonomy, hypothesis generation, the six experiment types
and their isolation invariants, the evaluation/correction/retest/validation
rules, LessonCards, the scheduler and its stopping criteria, prioritisation,
restart survival, and the authority/safety analysis. Part III (§18–§19) is the
specification: interface protocols and dataclasses, the error taxonomy, the
event vocabulary, the proposed CLI and configuration, and runnable-style
pseudocode for every stage. Part IV (§20–§23) gives twenty concrete learning
scenarios, the metric definitions and benchmark harness, a failure analysis
of the proposal itself, and the honest assessment with a staged roadmap and
exit criteria. Appendix A has reproduction scripts, Appendix B the raw
measurement tables, Appendix C a glossary and the open questions that need an
operator decision.

---

## 1. Method and evidence base

**Read (whole files):** `arion/memory/{models,retrieval,guidance,consolidation,
reflector,model_reflector,lifecycle,interface,reflection_schema}.py`,
`arion/cognition/{models,deriver,state,strategy,world_state,progress}.py`,
`arion/intelligence/{planner,model_planner}.py`, `arion/orchestration/
{scheduler,authz}.py`, `arion/bootstrap.py`, `arion/observability/events.py`,
`docs/architecture.md`, ADR-012/013/014/015/016/057/060/061/062/063,
`docs/m9-architecture-sequencing-proposal.md`, `docs/m9b.3-l1-a1-design-note.md`.

**Read (targeted):** `arion/orchestration/engine.py` (5,600 lines; the memory,
planning, goal-loop, verification and completion paths), `arion/memory/store.py`
(schema, unique indexes, search, prune), `arion/cognition/store.py` (belief
persistence, strategy outcomes, pruning), `arion/cognition/goals.py`
(plan versioning, strategy-outcome recording), `arion/state/models.py`,
`arion/state/scheduler_work.py`, `arion/capabilities/registry.py`.

**Executed (read-only against the repository; scratch data in `tempfile`
directories):**

| What | Result |
|---|---|
| `pytest tests/test_learning.py tests/test_learning_lifecycle.py tests/test_learning_restart.py tests/test_strategy_learning.py tests/test_consolidation.py` | **28 passed** |
| Retrieval latency vs corpus size | ~1.3 ms p50, flat from N=100 to N=20,000 |
| Retrieval recall vs corpus size | 5/20 → 5/20 → 1/20 → 0/20 → 0/20 (N = 50/200/1k/5k/20k) |
| Per-terminal-task learning pass | ~5 ms p50 (episode 0.4 / reflect 0.4 / beliefs 0.4 / consolidate 4.1) |
| `consolidate()` vs consolidations table size | 3.3 ms (C=0) → 73.5 ms (C=10k) → 144 ms (C=50k) |
| Belief rows after N episodes | N procedural + 2 semantic, all active (N = 100/1k/5k) |
| Strategy-selector belief window at N≥200 | `{procedural: 100}` — zero semantic beliefs |
| Strategy-outcome window with 50/500 goals | 10 distinct goals, always `goal_0000…goal_0009` |
| `learn_from_terminal_tasks()` no-op pass | 10 ms (200 tasks) → 106 ms (2k) → 538 ms (10k) |
| SKIPPED-only task | episode `completed`, reflection `high`, `prefer` guidance, belief "achievable" (0.675) |
| Denied goal, second cycle | task `COMPLETED`, read step `SKIPPED`, file never read |

Reproduction scripts: Appendix A. Raw measurement tables: Appendix B.

**Not done, by instruction:** no production code, test, schema or dependency
was changed. The only repository change is this document.

---

## 2. What exists today — inventory of learning-relevant machinery

### 2.1 The loop as implemented

```
terminal task (durable row)
   │  engine._record_memory            (engine.py:5294)
   ▼
Episode                               (memory/models.py:29)
   │  one per task; UNIQUE(task_id) + first-writer-wins claim
   ▼
Reflection                            (memory/models.py:113)
   │  DeterministicReflector | ModelReflector (strict schema)
   │  one per episode; UNIQUE(episode_id) + first-writer-wins claim
   ▼
Beliefs (semantic + procedural)       (cognition/deriver.py:52)
   │  persist_belief: BEGIN IMMEDIATE, partial UNIQUE(category,statement)
   │  strictly-higher confidence supersedes; equal/lower adopts
   ▼
ConsolidationRecord                   (memory/consolidation.py:112)
   │  groups by (outcome, capability set, failure category, goal similarity)
   │  one per canonical source set; UNIQUE(source_key)
   ▼
─── later, for a different task ───────────────────────────────────────
   │  engine._build_planning_context  (engine.py:5154)
   ▼
MemoryRetriever.retrieve              (memory/retrieval.py:41)
   │  candidates = 50 MOST RECENT episodes; token-overlap + capability tags
   ▼
DeterministicMemoryGuidance.build     (memory/guidance.py:258)
   │  episode(+reflection) → avoid | prefer | informational
   ▼
StrategySelector.select               (cognition/strategy.py:216)
   │  blocked_missing_capability | defer_retry | avoid_known_failures
   │  | capability_verified | direct  (+ outcome-history preference layer)
   ▼
planner.plan(..., context)            (intelligence/planner.py:57,139)
   │  apply_guidance_to_steps: resource substitution → action substitution
   │  → explicit SKIPPED step          (memory/guidance.py:321)
   ▼
immutable plan version → task → live authorization → execution → verification
```

### 2.2 Component inventory

| Component | Location | What it actually does | Learning role |
|---|---|---|---|
| `Episode` | `memory/models.py:29` | Structured record of one terminal task: goal, plan summary (param **keys** only), actions, declared resources, outcome (`completed/failed/denied/recovered`), verification (incl. `unverifiable`), failures with typed categories, authorization denials, recovery, tags, importance, `lifecycle` | **Observation** store |
| `Reflection` | `memory/models.py:113` | `what_happened/worked/failed/why/lesson/recommendation/confidence/importance`; authority-bearing fields forbidden by `reflection_schema` | **Lesson candidate** (text) |
| `DeterministicReflector` | `memory/reflector.py:36` | Template reflection; confidence `high` for completed/denied, `medium` for failed/recovered | Lesson generation |
| `ModelReflector` | `memory/model_reflector.py:47` | Model-generated reflection, strictly validated; any failure → deterministic fallback | Lesson generation (opt-in) |
| `MemoryRetriever` | `memory/retrieval.py:41` | Scores the **50 most recent** episodes; relevance gate; query-aware capability precision | **Retrieval** |
| `PlanningContext` | `memory/models.py:173` | Bounded digest (5 episodes / 3 reflections / 4,000 chars) + provenance ids + strategy + environment + plan history + recovery advisories | Context assembly |
| `DeterministicMemoryGuidance` | `memory/guidance.py:258` | Episode → `avoid` / `prefer` / `informational`, deduplicated per `(category, capability, action, resource)` | **Behaviour-change proposal** |
| `apply_guidance_to_steps` | `memory/guidance.py:321` | Non-mutating plan transform: resource substitution, action substitution, or explicit `SKIPPED`; refuses to substitute onto a since-failed resource | **Behaviour change** |
| `MemoryConsolidator` | `memory/consolidation.py:112` | Groups similar episodes, writes `ConsolidationRecord` (never deletes), idempotent per canonical source set | **Consolidation** (not retrieved) |
| `DeterministicBeliefDeriver` | `cognition/deriver.py:52` | `avoid(denied)` → "not permitted by current policy"; `avoid(failed)`/`prefer` → semantic statements (note: the *failed* branch is unreachable — see §2.4); reflection lesson/recommendation → procedural beliefs | **Semantic/procedural knowledge** |
| `CognitiveState` | `cognition/state.py:30` | Facade: derive+persist, `refresh_from_memory(include_consolidations=False)`, bounded snapshot, token-overlap belief search over `list_beliefs(limit=500)` | Knowledge facade |
| `StrategySelector` | `cognition/strategy.py:216` | Five named strategies, first-match rules, escalation via `previous_strategies`, outcome-history preference layer (20-row window) | **Strategy choice** |
| `strategy_outcomes` | `cognition/store.py:115,774` | One durable row per `(goal_id, plan_version)`: `superseded/succeeded/failed` | Strategy feedback |
| `WorldStateMonitor` | `cognition/world_state.py:59` | Versioned environment facts, change detection, `stale_facts(max_age_days=7)` | **Observation** (world) |
| `DeterministicProgressEvaluator` | `cognition/progress.py:117` | Goal progress + `next_action`; counts `SKIPPED` as handled | Goal control |
| `GoalManager` | `cognition/goals.py` | Goal state machine, immutable plan versions, replan bounds, strategy-outcome recording, `diff_plans`, `readopt_plan` | Long-horizon control |
| `engine._record_memory` | `engine.py:5294` | Episode → reflection → beliefs → consolidation, all idempotent and best-effort | **The entire learning trigger** |
| `engine.learn_from_terminal_tasks` | `engine.py:5453` | Catch-up pass over terminal tasks lacking an episode | Restart recovery |
| `arion memory …` / `arion cognition …` CLI | `interfaces/cli.py:70-166` | Read-only inspection, `memory consolidate`, `memory prune`, `cognition snapshot --refresh` | Operator surface |

### 2.3 What the acceptance gate proves — and what it does not

`tests/test_learning.py` is explicit that the milestone is met when "prior
experience changes a subsequent planning decision in a measurable way". It
proves, at HEAD:

- **Plan A ≠ Plan B**: with a boundary that denies `README.md`, a first run is
  denied; after a successful `notes.txt` read is seeded, the same goal plans a
  read of `notes.txt`. The difference is attributed to guidance with
  provenance (`episode_ids`, `reflection_ids`, `guidance_ids`).
- **The full failure loop runs through the real engine** over two cycles, with
  `planning.memory.influence`, `memory.episode.recorded`, and consolidation
  records observed.
- **Bounded repetition**: repeated identical goals do not multiply guidance.
- **Provenance is traceable** for every guidance entry.

This is genuine, and it is the strongest thing Arion can currently claim. It
does **not** prove:

- that the changed plan is *better* (no outcome comparison exists);
- that the lesson generalises beyond the exact resource string;
- that the lesson survives history growth (it does not — §2.5);
- that a "completed" outcome means the goal was achieved (it does not — §2.4);
- that anything would be *retried* or *re-tested* if it turned out wrong
  (there is no such mechanism).

### 2.4 Defects found in the current loop (all reproduced)

**D1 — SKIPPED steps are recorded as success and become `prefer` guidance.**
`apply_guidance_to_steps` strategy 3 marks a step `SKIPPED` when guidance says
`avoid` and no alternative exists. A task with no `PENDING` steps reaches
`COMPLETED` (`engine.py:2996-3010`); the goal evaluator treats `SKIPPED` as
handled (`progress.py:235`); `episode_outcome_for` returns `completed`
(`lifecycle.py:29-46`); `DeterministicReflector` emits `confidence="high"`
and the lesson "Goal X is achievable with the current capability set"; and
`build_guidance_for_episode` falls back to `_first_resource` when no step
succeeded, producing `prefer` for a resource whose status is `skipped`.
Measured (Appendix A.4), single-step SKIPPED task:

```
task status           : completed
episode outcome       : completed
reflection confidence : high
guidance              : [('prefer', 'filesystem.read', 'read', 'secret.txt', 'prior success')]
semantic belief       : "filesystem.read/read on 'secret.txt' is achievable"  (0.675)
```

End-to-end (Appendix A.5), a goal denied in cycle 1 is `COMPLETED` in cycle 2
with `('read', 'README.md', 'skipped')` and the file never read. **The learning
mechanism itself manufactures a false achievement.** This is the same class of
hazard ADR-060 §1.2 identified for shape-only verification, entering through a
different door; ADR-060 D9's `verification.unverifiable` does not catch it
because no step `SUCCEEDED`.

**D2 — `avoid(failed)` beliefs are unreachable.** `DeterministicBeliefDeriver`
has a comment for an `avoid (failed)` rule ("X on R fails (category)") but the
code has only `avoid → "is not permitted by current policy"` regardless of
whether the episode was denied or failed (`deriver.py:66-77`). A failed (not
denied) episode therefore yields the belief "…is not permitted by current
policy", which is a *policy* claim the evidence does not support.

**D3 — Retrieval is recency-windowed, so validated knowledge is lost.**
`retrieve()` asks for `limit=max(50, top_k*4)` candidates with no filters, and
`search_episodes` returns `ORDER BY created_at DESC LIMIT ?`. Recall of
uniformly-spread relevant episodes: 5/20 (N=50, 200), 1/20 (N=1,000), 0/20
(N=5,000, 20,000). There is no relevance index, no key-addressed lookup, and
`ContextBudget.recency_window = 20` is declared but never used.

**D4 — Consolidation never reaches planning.** `build_planning_context`
retrieves episodes and reflections only. `ConsolidationRecord`s are read only
by `CognitiveState._consolidation_beliefs`, which runs only under
`refresh_from_memory(include_consolidations=True)`; the sole production caller
is `arion cognition snapshot --refresh`, which uses the default `False`
(`cli.py:1397`). So the "merged, permanent lesson" is, by default, write-only.

**D5 — Beliefs grow 1:1 with episodes and crowd out the useful ones.** The
procedural statement is the reflection lesson, which embeds the goal text, so
every episode creates a distinct `(category, statement)` lineage. Measured:
N=5,000 episodes → 5,002 active belief rows (5,000 procedural + 2 semantic).
`StrategySelector` sees `list_beliefs(limit=100)`; at N≥200 that window is
100% procedural, so Rules 2 ("beliefs say unachievable") and 4 ("belief says
achievable") lose their only inputs. `prune_superseded_beliefs` cannot help:
nothing is superseded.

**D6 — The strategy-outcome window is lexicographic.** `list_strategy_outcomes`
orders by `(goal_id, plan_version)`; the engine passes `limit=50` and the
selector slices `[:20]`. Measured: with 50 or 500 goals the window always
contains `goal_0000…goal_0009`. Strategy "learning" therefore reads a stable,
arbitrary prefix of history rather than recent outcomes.

**D7 — The learning pass is O(history) in two places.**
`MemoryConsolidator.consolidate` loads up to 10,000 consolidation rows on
*every* terminal task to compute the existing-key set: 3.3 ms at C=0, 73.5 ms
at C=10k, 144 ms at C=50k. `learn_from_terminal_tasks` calls
`storage.list_tasks()` (deserializing every task snapshot) and then probes each
task: a no-op pass costs 10 ms at 200 tasks and 538 ms at 10,000. Both are
fine at demo scale and both become the dominant cost of a *frequent* learning
loop.

**D8 — No credit assignment.** `planning.memory.influence` records which
memories influenced a plan, and `planning.memory.transformation` records what
the transform changed, but nothing links either to the task's eventual
outcome. Arion cannot answer "did that lesson help?" — the counterfactual plan
is available (`PlanTransformation.original`) and is discarded.

**D9 — Planning-stage failures are not learned at all.** A planner exception
fails the task and `_record_memory` is called on some paths, but a goal that
never produces a plan (missing capability, planner contract failure) produces
no episode; ADR-060 §5 lists this as a known gap. The `blocked_missing_capability`
blocker is the only durable trace, and nothing ever revisits it.

**D10 — Verification strength is not part of lesson confidence.** A read-only
step verified by `non_empty` and a write verified by `write_verified` produce
identically confident reflections. `verification.unverifiable` exists but is
not consulted by the reflector, the guidance builder or the deriver.

### 2.5 Measured properties of the current loop

| Property | Measured | Source |
|---|---|---|
| Retrieval latency | 1.25–1.32 ms p50, flat N=100→20,000 | A.1 |
| Retrieval recall (20 relevant, spread) | 0.25 / 0.25 / 0.05 / 0 / 0 at N=50/200/1k/5k/20k (ceiling 0.25) | A.2 |
| Inline learning tax per terminal task | ~5 ms p50 at N≤20k | A.1 |
| `consolidate()` at C=0 / 1k / 10k / 50k | 3.3 / 9.0 / 73.5 / 144 ms | A.1 |
| Belief rows per episode | 1.0 procedural (+ semantic only for deduped statements) | A.2 |
| Semantic beliefs in selector window (N≥200) | 0 of 100 | A.3 |
| Strategy-outcome window coverage | 10 goals, lexicographic prefix | A.3 |
| Catch-up no-op pass | 10 / 106 / 538 ms at 200 / 2k / 10k tasks | A.3 |
| Idempotency under concurrency | one episode/task, one reflection/episode, one consolidation/source set (unique indexes + `BEGIN IMMEDIATE` claims) | `memory/store.py:171,205,259` |
| Authority isolation | memory/beliefs/strategy/model cannot change authorization (adversarial suites: `test_learning_authority.py`, `test_poisoning.py`, `test_guidance_authority.py`, `test_cognition_authority.py`) | tests |

**What qualifies as learning today, stated precisely:** Arion performs
*single-shot, unaudited, resource-level policy memory*. It learns a mapping
`(capability, action, exact resource string) → avoid | prefer` from one
episode, applies it to the next plan that retrieves that episode, and never
checks the result. It does not learn facts, skills, reasoning or behaviour
beyond that mapping.

---

## 3. Four kinds of learning — definitions and Arion's position

The mission asks for a clean separation. These four have different objects,
different evidence, different validation, different risks, and different
feasibility in this codebase.

| | **A. New facts** | **B. Skills** | **C. Reasoning** | **D. System behaviour** |
|---|---|---|---|---|
| Object learned | a proposition about the world or the system | a procedure that achieves a goal class | a better way to choose among existing options | a change in what Arion does or may do |
| Arion's representation | `EnvironmentFact`, semantic `Belief` | *(none)* | `Strategy`, `Reflection`, guidance ranking | guidance, plan transform, strategy choice |
| Evidence | an authorized observation | a successful, verified episode | outcome history across episodes | outcome comparison with/without the change |
| Validation | re-observation; drift detection | replay on held-out goals | held-out success rate | held-out success + safety gates |
| Main risk | staleness, privacy, over-generalisation | template ossification | metric overfitting | authority creep |
| Status today | **Absent** (no observation→fact promotion) | **Absent** | **Partial** (5 fixed strategies, 20-row window) | **Partial** (resource/action substitution, SKIPPED) |

### 3.1 Learning new facts

**Definition.** Acquiring a proposition that was not previously in Arion's
state, with provenance to an authorized observation, a time of observation,
and a way to find out when it stops being true.

**Today: absent.** `WorldStateMonitor.observe` is called from exactly one
production site — `bootstrap.py:173`, which records the *registered
capability list*. Nothing promotes a capability result into a fact: ADR-035
explicitly defers "automatic knowledge extraction" from observations. A
`filesystem.read` result becomes a `PlanStep.result`, is copied into
checkpoints, and is then dropped. The semantic beliefs that do exist are
*meta*-facts about Arion's own outcomes ("X on R is achievable"), not facts
about the world.

**What is feasible.** Fact learning is feasible for a narrow, useful class:
**resource properties derived from authorized read-only observations** — does
a path exist, how large is it, what is its content hash, which keys does a
JSON document contain, how many commits does a repo have, what status did a
URL return. Each is checkable by re-observation (cheap, read-only), has a
natural staleness signal (the value changed), and does not require the model.
Facts that require interpretation ("this file is a quarterly report") are
model-dependent, unverifiable, and should stay out of scope until a
verification contract exists for them.

**Design consequences.** A fact must be stored as a `LessonCard` of polarity
`fact` with an explicit `revalidation_due_at`, and its confidence must decay.
Fact extraction crosses ADR-035's boundary and therefore needs its own ADR
before implementation; the learning engine must treat fact extraction as an
opt-in stage that writes only bounded structured values (never raw bodies).

### 3.2 Acquiring skills

**Definition.** Learning a procedure — an ordered, parameterized sequence of
capability invocations with verification policies — that reliably achieves a
*class* of goals, and proposing it for new members of that class.

**Today: absent.** There is no plan-template or skill store. Plan reuse exists
only as *replay of the same goal's immutable plan version* (ADR-050/051),
which is goal-identity-scoped, not class-scoped. The planner is either a
fixed template (`DeterministicPlanner` can emit 5 of 8 registered actions) or a
model proposal validated per call. A successful plan is never generalised.

**What is feasible.** Skill extraction from a *successful, fully verified*
episode is feasible and mechanical: take the ordered `(capability, action,
param-key set, verification policy)` tuples, discard the values, attach the
goal signature, and store a template. Proposing it is also mechanical: the
planner may emit the template's steps for a matching goal signature, after
which the *existing* validator, live authorization, approval, locks and
verification apply unchanged. What is **not** feasible is learning a new
capability: `ActionSpec` and `CapabilityRegistry.register` are authority
surfaces, and the engine must never register anything. A skill is therefore
always a composition of already-registered, already-authorized actions.

**Design consequences.** A skill card requires the strongest evidence floor of
any lesson (every step `SUCCEEDED`, no `SKIPPED`, verification floor ≥ shape,
and corroboration on ≥2 independent goal instances). It is proposed, never
forced; the planner remains free to ignore it.

### 3.3 Improving reasoning

**Definition.** Getting better at *choosing* among options Arion already has:
which strategy, which decomposition, which resource, which order, which
retrieval budget — measured on goals whose answers are unchanged.

**Today: partial and structurally limited.** `StrategySelector` is a
first-match rule list over five strategies, with an escalation rule and a
20-row outcome-history preference layer. Its inputs are the very beliefs that
D5 shows are evicted, and its history window is the lexicographic prefix D6
shows is arbitrary. Reflection quality is fixed by template (or by a model
whose output is validated but never evaluated). Nothing tunes retrieval
budgets, ranking weights or the ordering of rules.

**What is feasible.** Within the existing seams: (a) *strategy preference
cards* learned from outcome history, keyed by goal signature rather than goal
id; (b) *hypothesis ranking* — learning which gap kinds are worth
experimenting on; (c) *retrieval policy* — learning per-goal-class context
budgets from observed context utility. All three are selection policies over
fixed option sets, which is exactly what "improving reasoning" can mean
without touching model weights. **Fine-tuning, prompt optimisation by search,
and self-modifying planner code are out of scope**: the model is an external
provider behind `ModelRouter`, self-modifying code is an explicit non-goal
(ADR-012), and none of these could be validated by the deterministic offline
harness the project depends on.

### 3.4 Modifying system behaviour

**Definition.** Changing what Arion *does* — the plans it proposes, the
strategies it selects, the resources it targets — as opposed to what it is
*allowed* to do.

**Today: partial, and the boundary is the project's central invariant.** The
only sanctioned behaviour change is the guidance → plan-transform path
(resource substitution, action substitution, explicit `SKIPPED`) plus strategy
selection. Everything else that could change behaviour — `PermissionPolicy`,
`ResourcePolicy` boundaries, `ActionSpec` metadata, capability registration,
approval decisions, mutation locks, scheduler weights/reservations/ceilings —
is **authority or coordination** and is operator-only. The repository enforces
this with adversarial suites and the "Memory ≠ Authority" invariant.

**What is feasible.** Learning may produce *proposals* for authority-adjacent
changes (a boundary that keeps denying a needed resource; a capability the
goal class needs; a verification policy that would make an action's success
checkable) and surface them to the operator as durable, auditable
**operator proposals**. It may never apply them. This is the right shape: the
learning engine discovers *what the operator should decide*, and the operator
decides.

### 3.5 The separation that matters most

The four kinds differ in **what evidence can falsify them**:

- A **fact** is falsified by re-observation.
- A **skill** is falsified by a goal in the class where the template fails.
- A **reasoning preference** is falsified by a held-out set where the
  preferred option does worse.
- A **behaviour change** is falsified by a regression on a case that used to
  work — and, uniquely, it can also be *harmful* even when it improves the
  metric (it may skip work and still "succeed", which is exactly D1).

The proposed engine therefore carries an **evidence type** and an **evidence
floor** on every lesson, and never lets a fact-shaped claim be supported by
outcome-shaped evidence or vice versa.

---

# PART II — PROPOSED ARCHITECTURE

Everything below is a **proposal**. Component names, table names, event kinds
and CLI verbs are design artefacts, not existing code.

## 4. Design principles and invariants

The architecture is constrained by what this repository has already decided.
Each principle below is either inherited from an ADR or derived from a
measured defect.

**P1 — Learning is informational; it may propose, never authorize.**
Inherited from ADR-012/013/014/015/016/057. The learning engine may write
only: its own `learning_*` tables, `episodic_memories`, `reflections`,
`consolidations`, `beliefs`, `preferences` (informational), `environment_facts`
(informational), and `audit_events`. It may **never** write: policy,
boundaries, `ActionSpec` metadata, the capability registry, approvals, locks
and waiters, recovery records, scheduler weights/reservations/ceilings, task
or goal authority state. There is no API on the learning engine that accepts
an authority object. This is testable the way the existing suites test it:
forge every learning output and assert authorization is unchanged.

**P2 — Every durable identity is a claim, not a check-then-act.**
Inherited from the ADR-013 addenda. Each learning entity has a canonical key,
a DB-level `UNIQUE` index, and a first-writer-wins claim inside
`BEGIN IMMEDIATE`; losers adopt the canonical row. Re-running any stage must
be a no-op.

**P3 — Append-only history with supersession, never in-place truth.**
Inherited from ADR-014. Hypotheses, evaluations and lessons are versioned;
a revision creates a new row and supersedes the old one. Nothing is deleted
except through the existing explicit prune seams, which never touch active
rows.

**P4 — Terminal states are terminal.** A `REFUTED` hypothesis, a `QUARANTINED`
unit and a `RETIRED` lesson cannot be resurrected by a stale writer; a
transition table enforces this and raises a typed error, as
`SchedulerStateError` and `GoalStateError` do today.

**P5 — The achievement predicate, not the task status, is the reward signal.**
Derived from defect D1. A learning unit may only treat an outcome as positive
if the **achievement predicate** holds:

```
achieved(task) :=
      task.status == COMPLETED
  and every step required by the goal signature has status == SUCCEEDED
  and no required step is SKIPPED
  and every SUCCEEDED step has a verification policy
  and no step is in verification.unverifiable
  and (for mutating steps) the policy is evidence-bound (write_verified,
      append_verified) rather than shape-only
```

`SKIPPED` is a legitimate *plan* outcome (the planner chose not to attempt
something) and a legitimate *task* outcome; it is **not** evidence that a goal
was achieved, and it must never produce `prefer` guidance, an "achievable"
belief, or a positive learning signal. See §12.1 for the recommended
correction to the existing episode builder.

**P6 — Evidence is typed and has a floor.** Every lesson records the *weakest*
evidence that supports it:

| Level | Name | Meaning | Example |
|---|---|---|---|
| `E0` | `none` | no execution evidence | plan-only, or all steps skipped |
| `E1` | `shape` | shape-only verification | `non_empty`, `schema_keys` |
| `E2` | `bound` | evidence-bound verification | `write_verified`, `append_verified` (the two that exist in `registry.py:386-387`) |
| `E3` | `reobserved` | independent later re-observation agrees | probe of the same resource |
| `E4` | `corroborated` | an independent path agrees | different action/capability/goal instance |

A `prefer`/achievability lesson requires floor ≥ `E1` **and** corroboration
(§12.3); a `fact` lesson requires `E3`; a `skill` requires `E1` on every step
plus `E4`. An `avoid` lesson derived from an authorization denial has a
special, stronger basis — the policy decision itself — and can be re-checked
with **no I/O** by authorization replay (§11.1, `X1`).

**P7 — No experiment may change production behaviour.** Derived from the
mission. Four of six experiment types perform no production I/O at all; the
two that can touch production are a read-only, fully-authorized probe and an
explicit operator-invoked evaluation run. Isolation invariants I1–I8 (§11.3)
are enforced by construction and verified by a byte-identity test on the
production database.

**P8 — Bounded by construction.** Every loop has a budget, every repeat has a
novelty requirement, every failure has a ceiling, every kind has a circuit
breaker. "Learning frequently" must never mean "learning forever".

**P9 — Deterministic by default, model-backed by opt-in.** Every stage has a
deterministic implementation that runs offline (ADR-008). A model may
implement the *hypothesis generation* seam only, behind a strict schema that
forbids authority-bearing fields, with deterministic fallback on any failure —
the exact shape `ModelReflector` already has.

**P10 — Learning never blocks production.** The learning tick runs on its own
connection, holds no production lock while an experiment runs, never executes
inside a production task's transaction, and is invoked explicitly (CLI or
external scheduler), not as a daemon — matching ADR-032's "no async start
hooks" stance. A learning failure is a learning failure, never a task failure.

## 5. Architecture overview

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                         PRODUCTION (unchanged)                               │
│  goal → strategy → plan → authorize → approve → lock → execute → verify       │
│                                   │                                          │
│                     terminal task / events / world state                     │
└───────────────────────────────────┼──────────────────────────────────────────┘
                                    │  read-only observation
┌───────────────────────────────────▼──────────────────────────────────────────┐
│                       LEARNING ENGINE  (proposed)                            │
│                                                                              │
│  ┌────────────┐   ┌────────────┐   ┌──────────────┐   ┌──────────────────┐  │
│  │ 1 OBSERVE  │──▶│ 2 IDENTIFY │──▶│ 3 HYPOTHESIZE│──▶│ 4 EXPERIMENT     │  │
│  │ collectors │   │   GAP      │   │  generators  │   │  runners (X1–X6) │  │
│  └────────────┘   └────────────┘   └──────────────┘   └────────┬─────────┘  │
│        ▲                                                      │             │
│        │                                             ┌────────▼─────────┐   │
│  ┌─────┴──────┐   ┌────────────┐   ┌──────────────┐  │ 5 EVALUATE       │   │
│  │ 9 CONSOLID.│◀──│ 8 VALIDATE │◀──│ 7 RETEST     │◀─│ 6 CORRECT        │   │
│  │ LessonCard │   │ corroborate│   │ novelty-gated│  │ decision rules   │   │
│  └─────┬──────┘   └────────────┘   └──────────────┘  └──────────────────┘   │
│        │                                                                     │
│  ┌─────▼──────────────────────────────────────────────────────────────────┐  │
│  │ durable learning store (SQLite, same DB file): gaps, hypotheses,       │  │
│  │ experiments, evaluations, lessons, work rows, cursors, budget ledger   │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐  │
│  │ LEARNING SCHEDULER: tick · lease · budget · DWRR · ceilings · backoff  │  │
│  │                    · circuit breaker · quarantine · stopping rules    │  │
│  └────────────────────────────────────────────────────────────────────────┘  │
└───────────────┬──────────────────────────────────────────┬───────────────────┘
                │ informational writes only                │ proposals (never applied)
                ▼                                          ▼
     memory + cognition tables                    operator proposal queue
     (episodes, reflections,                      (capability / boundary /
      consolidations, beliefs,                      verification-policy changes)
      environment facts)
```

### 5.1 Component responsibilities

| Component | Proposed module | Responsibility | May write |
|---|---|---|---|
| `ObservationCollector` | `learning/observe.py` | Read terminal tasks, episodes, audit events, world-state changes, retrieval outcomes, scheduler telemetry; emit `Observation` records with a monotonic cursor | learning cursors |
| `GapDetector` | `learning/gaps.py` | Deterministic detectors per gap kind; compute signature keys; upsert `KnowledgeGap` | `learning_gaps` |
| `Prioritizer` | `learning/priority.py` | Score gaps; produce a deterministic ordering | `learning_gaps.priority` |
| `HypothesisGenerator` | `learning/hypotheses.py` | Produce falsifiable hypotheses with pre-registered predictions and decision rules | `learning_hypotheses` |
| `ExperimentRunner` (×6) | `learning/experiments.py` | Execute one experiment type under its isolation contract; return a bounded result | `learning_experiments` |
| `IsolationGuard` | `learning/isolation.py` | Construct shadow engines; verify I1–I8 before and after; refuse on violation | `learning_experiments` (quarantine) |
| `Evaluator` | `learning/evaluate.py` | Apply the pre-registered decision rule to an experiment result | `learning_evaluations` |
| `Corrector` | `learning/correct.py` | Revise, narrow or refute a hypothesis; record contradictions | `learning_hypotheses` (new version) |
| `Validator` | `learning/validate.py` | Corroboration across independent evidence; promote to `VALIDATED` | `learning_units`, `learning_lessons` |
| `LessonConsolidator` | `learning/consolidate.py` | Merge validated lessons into `LessonCard`s; decay; resolve conflicts; supersede | `learning_lessons` |
| `LearningScheduler` | `learning/scheduler.py` | Tick, lease, budgets, fairness, backoff, breaker, stopping rules | `learning_work`, `learning_budget_ledger` |
| `LearningEngine` | `learning/engine.py` | Facade; owns the unit state machine; emits `learning.*` events | — |
| `LearningStore` | `learning/store.py` | Durable claims, CAS, queries; the only SQL | learning tables |
| `EvaluationSet` | `learning/eval_set.py` | Frozen held-out set; metric computation | `learning_eval_*` |
| `OperatorProposals` | `learning/proposals.py` | Durable, auditable requests for authority-adjacent changes | `learning_proposals` |

### 5.2 How it attaches to the existing system

Three attachment points, all read-only from production's perspective:

1. **Observation** reads `tasks`, `episodic_memories`, `audit_events`,
   `environment_facts`, `strategy_outcomes`, `scheduler_events`, and the
   planning-time events (`planning.memory.influence`,
   `planning.memory.transformation`). No production code change is required
   for stages 1–3.
2. **Lesson injection** is a change to `build_planning_context`: add a bounded
   `lessons` section to `PlanningContext` and feed `MemoryGuidance` from
   episodes **and** lessons. This is informational and additive; the digest
   budget must be re-partitioned (e.g. 3 episodes + 3 lessons + 2
   reflections).
3. **Credit assignment** needs one new event at terminal time:
   `learning.influence.outcome` with `task_id`, the guidance/lesson ids that
   were applied, the counterfactual plan hash, and the achievement verdict.
   This is the only new production-side *write*, it is an audit event, and it
   is the minimum needed to close D8.

Everything else — experiments, scheduling, validation — runs beside
production, not inside it.

## 6. Data model

All tables live in the same SQLite file as core state (WAL), behind a
`LearningStore` protocol, following `SQLiteMemoryStore` /
`SQLiteCognitiveStore` conventions: `BEGIN IMMEDIATE` claims, `UNIQUE`
indexes as cross-process backstops, `_threadsafe` RLock guards, bounded
columns, no raw content.

```sql
-- 1. Gaps: one row per distinct gap signature (idempotent detection)
CREATE TABLE IF NOT EXISTS learning_gaps (
    gap_id          TEXT PRIMARY KEY,
    gap_key         TEXT NOT NULL,          -- sha256(kind|cap|action|res_kind|category|goal_sig)
    kind            TEXT NOT NULL,          -- §9 taxonomy, validated against GAP_KINDS
    capability      TEXT,
    action          TEXT,
    resource_kind   TEXT,
    resource_fp     TEXT,                   -- present_resource(kind, exact).fingerprint; exact id never stored
    failure_category TEXT,
    goal_signature  TEXT,                   -- sorted content tokens, bounded
    severity        REAL NOT NULL,          -- 0..1
    occurrences     INTEGER NOT NULL DEFAULT 1,
    first_seen_at   TEXT NOT NULL,
    last_seen_at    TEXT NOT NULL,
    evidence_ids    TEXT NOT NULL,          -- JSON: episode/task/event ids (bounded)
    status          TEXT NOT NULL DEFAULT 'open',  -- open|triaged|resolved|abandoned
    priority        REAL NOT NULL DEFAULT 0.0,
    priority_inputs TEXT NOT NULL DEFAULT '{}',    -- JSON, for explainability
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_learning_gaps_key ON learning_gaps(gap_key);

-- 2. Units: the state machine; one ACTIVE unit per gap key
CREATE TABLE IF NOT EXISTS learning_units (
    unit_id         TEXT PRIMARY KEY,
    gap_key         TEXT NOT NULL,
    state           TEXT NOT NULL,          -- §8.1
    attempts        INTEGER NOT NULL DEFAULT 0,
    max_attempts    INTEGER NOT NULL,
    variant_index   INTEGER NOT NULL DEFAULT 0,
    last_outcome    TEXT,                   -- supported|refuted|inconclusive|unknown
    next_eligible_at TEXT,
    novelty_required TEXT,                  -- new_evidence|env_changed|variant_changed|time_elapsed
    active_experiment_id TEXT,              -- the in-flight attempt (NULL when none)
    result_lesson_id TEXT,                  -- set when the unit consolidates
    terminal_reason TEXT,                   -- why a terminal state was reached
    quarantined_reason TEXT,
    revision        INTEGER NOT NULL DEFAULT 1,   -- CAS token
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    terminated_at   TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_learning_units_active
    ON learning_units(gap_key) WHERE terminated_at IS NULL;

-- 3. Hypotheses: append-only, versioned per (unit, variant)
CREATE TABLE IF NOT EXISTS learning_hypotheses (
    hypothesis_id   TEXT PRIMARY KEY,
    unit_id         TEXT NOT NULL,
    gap_key         TEXT NOT NULL,
    variant_index   INTEGER NOT NULL,
    version         INTEGER NOT NULL,
    kind            TEXT NOT NULL,          -- §10.2
    statement       TEXT NOT NULL,          -- bounded 600
    predicted_effect TEXT NOT NULL,         -- enum, §10.2
    test_plan       TEXT NOT NULL,          -- JSON: experiment type + bounded params
    decision_rule   TEXT NOT NULL,          -- JSON: pre-registered thresholds
    confidence      REAL NOT NULL,
    generator       TEXT NOT NULL,          -- deterministic|model
    provenance      TEXT NOT NULL,          -- JSON ids
    superseded_at   TEXT,
    created_at      TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_learning_hyp_identity
    ON learning_hypotheses(unit_id, variant_index, version);

-- 4. Experiments: one row per attempt; leased while running
CREATE TABLE IF NOT EXISTS learning_experiments (
    experiment_id   TEXT PRIMARY KEY,
    unit_id         TEXT NOT NULL,
    hypothesis_id   TEXT NOT NULL,
    attempt         INTEGER NOT NULL,
    kind            TEXT NOT NULL,          -- X1..X6
    isolation_mode  TEXT NOT NULL,          -- none|shadow|probe
    status          TEXT NOT NULL,          -- planned|running|succeeded|failed|unknown|cancelled|abandoned
    lease_owner     TEXT,
    lease_expires_at TEXT,
    budget          TEXT NOT NULL,          -- JSON: ms, steps, bytes, model calls
    started_at      TEXT,
    completed_at    TEXT,
    result          TEXT,                   -- JSON, bounded, no raw content
    isolation_proof TEXT,                   -- JSON: pre/post fingerprints (I1..I8)
    error           TEXT,
    created_at      TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_learning_exp_attempt
    ON learning_experiments(hypothesis_id, attempt);

-- 5. Evaluations: one per (experiment, rule version)
CREATE TABLE IF NOT EXISTS learning_evaluations (
    evaluation_id   TEXT PRIMARY KEY,
    experiment_id   TEXT NOT NULL,
    hypothesis_id   TEXT NOT NULL,
    verdict         TEXT NOT NULL,          -- supported|refuted|inconclusive
    evidence_floor  TEXT NOT NULL,          -- E0..E4
    metrics         TEXT NOT NULL,          -- JSON
    rule_version    TEXT NOT NULL,
    created_at      TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_learning_eval_exp
    ON learning_evaluations(experiment_id, rule_version);

-- 6. Lessons: the durable, retrievable knowledge unit
CREATE TABLE IF NOT EXISTS learning_lessons (
    lesson_id       TEXT PRIMARY KEY,
    lesson_key      TEXT NOT NULL,          -- §13.2 (hash of the components below)
    scope           TEXT NOT NULL,          -- resource|action|goal_class|global
    capability      TEXT,
    action          TEXT,
    resource_kind   TEXT,
    resource_fp     TEXT,                   -- present_resource fingerprint when scope = resource
    goal_signature  TEXT,                   -- when scope = goal_class
    polarity        TEXT NOT NULL,          -- avoid|prefer|fact|skill|strategy
    statement       TEXT NOT NULL,          -- bounded 600, informational
    payload         TEXT NOT NULL,          -- JSON: skill template / fact value / strategy name
    evidence_floor  TEXT NOT NULL,
    support_count   INTEGER NOT NULL DEFAULT 0,
    contradiction_count INTEGER NOT NULL DEFAULT 0,
    confidence      REAL NOT NULL,
    status          TEXT NOT NULL,          -- candidate|validated|active|decayed|contradicted|superseded|retired
    version         INTEGER NOT NULL DEFAULT 1,
    provenance      TEXT NOT NULL,          -- JSON: episode/experiment/evaluation ids
    last_validated_at TEXT,
    revalidation_due_at TEXT,
    decay_half_life_days REAL NOT NULL DEFAULT 90.0,
    superseded_at   TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_learning_lessons_active
    ON learning_lessons(lesson_key) WHERE superseded_at IS NULL AND status = 'active';
CREATE INDEX IF NOT EXISTS idx_learning_lessons_action
    ON learning_lessons(capability, action, status);
CREATE INDEX IF NOT EXISTS idx_learning_lessons_resource
    ON learning_lessons(resource_fp, status);
CREATE INDEX IF NOT EXISTS idx_learning_lessons_goal
    ON learning_lessons(goal_signature, status);

-- 7. Work rows: scheduler leases (mirrors scheduler_work)
CREATE TABLE IF NOT EXISTS learning_work (
    work_id         TEXT PRIMARY KEY,
    kind            TEXT NOT NULL,          -- tick|unit|experiment|eval_set
    ref_id          TEXT,                   -- unit/experiment id
    status          TEXT NOT NULL,          -- queued|running|completed|failed|cancelled|abandoned
    owner_id        TEXT,
    lease_expires_at TEXT,
    attempts        INTEGER NOT NULL DEFAULT 0,
    error           TEXT,
    created_at      TEXT NOT NULL,
    started_at      TEXT,
    completed_at    TEXT
);

-- 8. Cursors: incremental observation (fixes the O(all tasks) catch-up)
CREATE TABLE IF NOT EXISTS learning_cursors (
    cursor_name     TEXT PRIMARY KEY,
    last_task_updated_at TEXT,
    last_event_id   INTEGER,
    last_episode_created_at TEXT,
    last_world_version INTEGER,
    updated_at      TEXT NOT NULL
);

-- 9. Budget ledger: durable, restart-safe spend accounting
CREATE TABLE IF NOT EXISTS learning_budget_ledger (
    day             TEXT NOT NULL,          -- YYYY-MM-DD (injectable clock)
    dimension       TEXT NOT NULL,          -- wall_ms|experiments|model_calls|db_writes|bytes
    spent           REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (day, dimension)
);

-- 10. Operator proposals: authority-adjacent changes the engine may only REQUEST
CREATE TABLE IF NOT EXISTS learning_proposals (
    proposal_id     TEXT PRIMARY KEY,
    gap_key         TEXT NOT NULL,
    kind            TEXT NOT NULL,          -- capability_request|boundary_review|verification_policy
    summary         TEXT NOT NULL,          -- bounded 300
    rationale       TEXT NOT NULL,          -- bounded 600
    evidence_ids    TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'open',  -- open|acknowledged|accepted|rejected|expired
    decided_by      TEXT,
    decided_at      TEXT,
    created_at      TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_learning_proposals_open
    ON learning_proposals(gap_key, kind) WHERE status = 'open';
```

Three small auxiliary tables complete the model:
`learning_kind_state(gap_kind PRIMARY KEY, weight, ceiling, credit,
breaker_state, breaker_failures, breaker_until, updated_at)` for DWRR
fairness and circuit breakers (mirroring `scheduler_goal_state`);
`learning_eval_items(item_id PRIMARY KEY, set_name, set_version,
goal_signature, fixture_ref, expected_class, split, created_at)` for the
frozen held-out set (§21.2); and
`learning_eval_runs(run_id PRIMARY KEY, set_name, set_version, lesson_set_hash,
achieved, total, regressions, created_at)` so that a metric can never be
quoted without the lesson set and eval-set version that produced it.

**Bounded-content rules** (mirroring ADR-034/035/037): no raw prompts, model
responses, file bodies, capability outputs, credentials, or exact resource
identifiers. Resources appear only as `present_resource()` fingerprints plus
the existing bounded display value; the isolation proof stores hashes and
counts, never content.

## 7. The nine-stage loop — stage contracts

Each stage has: **trigger**, **inputs**, **outputs**, **durable write**,
**invariants**, **failure behaviour**, and **what it must never do**.

### Stage 1 — Observe

- **Trigger:** a learning tick, or an explicit `arion learn observe`.
- **Inputs:** `tasks` (terminal), `episodic_memories`, `audit_events`,
  `environment_facts` (versions), `strategy_outcomes`, `scheduler_events`,
  `planning.memory.influence|transformation`, `learning.influence.outcome`.
- **Outputs:** `Observation` records: `{kind, subject_ids, capability, action,
  resource_kind, resource_fp, failure_category, outcome, achieved: bool,
  evidence_floor, guidance_ids, counterfactual_plan_hash, world_versions, ts}`.
- **Durable write:** `learning_cursors` only (monotonic, per source).
- **Invariants:** read-only; incremental (cursor-bounded); a repeated tick over
  the same range produces the same observations (deterministic ordering by
  `(updated_at, id)`).
- **Never:** read raw observation bodies into learning state; mutate any
  production row; run while holding a production transaction.

### Stage 2 — Identify Gap

- **Trigger:** new observations.
- **Inputs:** observations + current lessons + world state + registry summary.
- **Outputs:** `KnowledgeGap` upserts (§9).
- **Durable write:** `learning_gaps` (claim on `gap_key`).
- **Invariants:** deterministic signature; occurrence counting is idempotent
  per evidence id; a gap whose detector no longer fires is marked `resolved`
  rather than deleted.
- **Never:** infer a gap from model output alone; treat "no memory retrieved"
  as proof of ignorance without checking the lesson index.

### Stage 3 — Hypothesize

- **Trigger:** an `open` gap with priority above the threshold and
  `learnability > 0`.
- **Inputs:** the gap, its evidence episodes/reflections, the live registry
  summary, existing lessons for the same key, prior refuted hypotheses.
- **Outputs:** 1–3 `Hypothesis` variants, each with a pre-registered
  prediction and decision rule.
- **Durable write:** `learning_hypotheses` (append-only; a revision is a new
  version).
- **Invariants:** schema-validated; no authority-bearing fields; a hypothesis
  must reference an experiment type that exists and an evidence type that can
  falsify it; a variant must differ from prior variants in a declared
  dimension.
- **Never:** propose a policy/boundary/capability *change* as an experiment —
  those become operator proposals; never propose an action that is not in the
  live registry.

### Stage 4 — Experiment

- **Trigger:** a hypothesis with a test plan and a budget.
- **Inputs:** hypothesis, test plan, isolation contract, budget.
- **Outputs:** `ExperimentResult` (bounded, typed) + isolation proof.
- **Durable write:** `learning_experiments` — intent **before** execution
  (status `planned` → `running` with lease), result **after**.
- **Invariants:** I1–I8; lease + heartbeat; one attempt per
  `(hypothesis, attempt)`; `unknown` on crash, never "assumed failed".
- **Never:** run a production-mutating experiment; reuse production
  credentials; write to the production audit trail; exceed budget.

### Stage 5 — Evaluate

- **Trigger:** an experiment in a terminal state.
- **Inputs:** result + the hypothesis's pre-registered decision rule.
- **Outputs:** `Evaluation` with `verdict ∈ {supported, refuted,
  inconclusive}`, `evidence_floor`, and the metrics used.
- **Durable write:** `learning_evaluations` (unique per experiment + rule
  version).
- **Invariants:** the rule is fixed **before** the experiment runs; changing
  the rule creates a new `rule_version` and re-evaluates, it does not edit
  history; an evaluation may not raise the evidence floor.
- **Never:** evaluate a result against a rule invented after seeing it.

### Stage 6 — Correct

- **Trigger:** verdict `refuted`, or `inconclusive` with a diagnosed cause, or
  a contradiction against an `active` lesson.
- **Inputs:** the evaluation, the hypothesis, the contradicted lessons.
- **Outputs:** a revised hypothesis (new version), a narrowed scope, or a
  refutation record; contradicted lessons move to `contradicted`.
- **Durable write:** `learning_hypotheses` (new version), `learning_lessons`
  (status), `learning_units` (state).
- **Invariants:** the original hypothesis and its evaluation are preserved;
  the correction states *what changed and why*; a correction may only narrow
  scope or change the test plan, never the predicted effect retroactively.
- **Never:** silently overwrite a lesson; delete a refuted hypothesis.

### Stage 7 — Retest

- **Trigger:** a `supported` verdict that has not yet reached the
  corroboration threshold, or a `CORRECTING` unit with a new variant, or a
  revalidation due date.
- **Inputs:** the unit, prior attempts, the novelty dimension.
- **Outputs:** a new experiment attempt, or a refusal (`learning.retest.refused`).
- **Durable write:** `learning_experiments` (new attempt), `learning_units`
  (`attempts`, `next_eligible_at`).
- **Invariants:** **novelty is required** (§12.5); backoff is deterministic
  and durable; attempts are capped.
- **Never:** re-run an identical experiment because the last one failed.

### Stage 8 — Validate

- **Trigger:** a `supported` verdict.
- **Inputs:** all evaluations for the unit, independent corroborating
  evidence (other episodes, other time, other path), contradictions.
- **Outputs:** unit → `VALIDATED` (or back to `CORRECTING`), a candidate
  `LessonCard` with its evidence floor.
- **Durable write:** `learning_units`, `learning_lessons` (`candidate`).
- **Invariants:** corroboration must be *independent* — a different goal
  instance, a different time, or a different path; the same episode counted
  twice is one piece of evidence; contradictions block validation.
- **Never:** promote on a single `E1` observation of the same instance.

### Stage 9 — Consolidate

- **Trigger:** a `VALIDATED` unit, or a periodic consolidation pass.
- **Inputs:** candidate lessons, existing active lessons with the same key.
- **Outputs:** an `active` `LessonCard` (new version if revised), superseded
  predecessors, updated confidence and revalidation dates, conflict
  resolutions.
- **Durable write:** `learning_lessons` (append-only + supersession).
- **Invariants:** deterministic merge; `avoid` beats `prefer` for the same key
  (fail-safe direction); confidence is a pure function of evidence + decay;
  idempotent (re-running changes nothing).
- **Never:** delete history; raise a lesson's evidence floor during merge;
  emit an active lesson whose key has an unresolved contradiction.

## 8. State machines

### 8.1 Learning unit

```
                      ┌───────────────────────────────────────────┐
                      │                                           │
   observation ──▶ NEW ──▶ TRIAGED ──▶ HYPOTHESIZED ──▶ EXPERIMENTING
                      │         │              │                │
                      │         │              │                ▼
                      │         │              │            EVALUATED
                      │         │              │           /    │     \
                      │         │              │  supported/     │      \refuted
                      │         │              │         /      │       \
                      │         │              │   RETESTING◀───┘        ▼
                      │         │              │        │            CORRECTING
                      │         │              │        │             │      │
                      │         │              │        ▼             │      │(variants exhausted)
                      │         │              │    VALIDATED ◀───────┘      │
                      │         │              │        │                    │
                      │         │              │        ▼                    │
                      │         │              │   CONSOLIDATED              │
                      │         │              │                             │
                      │         ▼              ▼                             ▼
                      │      ABANDONED      ABANDONED                    REFUTED
                      │                                                           │
                      └──────────────▶ QUARANTINED ◀──────────────────────────────┘
                                     (isolation violation / poisoning / ≥3 identical failures)
```

**Transition table** (fail closed: any transition not listed raises
`LearningStateError`):

| From | To | Guard | Side effects |
|---|---|---|---|
| `NEW` | `TRIAGED` | priority computed; `learnability > 0` **or** an operator proposal is warranted | priority + inputs persisted |
| `NEW` | `ABANDONED` | `learnability == 0` and proposal TTL expired, or operator cancel | proposal remains `open` |
| `TRIAGED` | `HYPOTHESIZED` | ≥1 schema-valid hypothesis; budget available | hypotheses appended |
| `TRIAGED` | `ABANDONED` | gap `resolved` (detector no longer fires), or budget class exhausted, or operator cancel | `learning.unit.abandoned` |
| `HYPOTHESIZED` | `EXPERIMENTING` | test plan references an available runner; isolation contract satisfiable | experiment row `planned` |
| `HYPOTHESIZED` | `ABANDONED` | no runnable experiment type (e.g. requires an unavailable capability) | — |
| `EXPERIMENTING` | `EVALUATED` | experiment terminal (`succeeded`/`failed`/`unknown`) and an evaluation exists | evaluation appended |
| `EXPERIMENTING` | `QUARANTINED` | isolation invariant violated, or authority-shaped content detected in evidence | quarantine reason; breaker tripped |
| `EXPERIMENTING` | `ABANDONED` | experiment `cancelled` by operator, or budget exhausted mid-run | partial result retained |
| `EVALUATED` | `RETESTING` | verdict `supported` **and** corroboration incomplete **and** attempts < max **and** novelty satisfied | attempt + backoff persisted |
| `EVALUATED` | `VALIDATED` | verdict `supported` **and** corroboration complete **and** no contradiction | candidate lesson written |
| `EVALUATED` | `CORRECTING` | verdict `refuted` or (`inconclusive` and a diagnosable cause exists) **and** variants remain | revision appended |
| `EVALUATED` | `REFUTED` | verdict `refuted` **and** no variants remain **and** no supporting evidence | refutation recorded |
| `EVALUATED` | `ABANDONED` | verdict `inconclusive` and no diagnosable cause, or attempts ≥ max | — |
| `RETESTING` | `EXPERIMENTING` | novelty satisfied and backoff elapsed | new attempt |
| `RETESTING` | `ABANDONED` | novelty unsatisfiable within `max_attempts` | `learning.retest.refused` |
| `CORRECTING` | `HYPOTHESIZED` | revised hypothesis schema-valid | new version; old superseded |
| `CORRECTING` | `REFUTED` | variants exhausted | — |
| `VALIDATED` | `CONSOLIDATED` | lesson merged; conflicts resolved | lesson `active`; predecessors superseded |
| `VALIDATED` | `QUARANTINED` | post-validation contradiction with stronger evidence | lesson `contradicted` |
| any non-terminal | `QUARANTINED` | breaker, poisoning, isolation | terminal |
| any non-terminal | `ABANDONED` | operator cancel | terminal |
| terminal | *anything* | — | **rejected** |

**Terminal states:** `CONSOLIDATED`, `REFUTED`, `ABANDONED`, `QUARANTINED`.
A new unit for the same `gap_key` may be created only after the previous one
is terminal, and only with `novelty_required` recorded (otherwise the gap
would loop).

### 8.2 Experiment

```
PLANNED ──▶ RUNNING ──┬──▶ SUCCEEDED ──┐
   │          │       ├──▶ FAILED ─────┤──▶ (evaluation)
   │          │       ├──▶ UNKNOWN ────┘   (expired PROBE lease; crash)
   │          │       └──▶ ABANDONED       (expired shadow / no-I/O lease)
   └──────────┴──────────▶ CANCELLED       (operator / budget)
```

- `RUNNING` carries a lease (`lease_owner`, `lease_expires_at`) with
  heartbeats; an expired lease is reclaimed atomically (status + expiry
  checked in one `BEGIN IMMEDIATE`), mirroring ADR-042 — to `ABANDONED`
  for `none`/`shadow` experiments (side-effect-free, so re-planning is
  safe) and to `UNKNOWN` for `probe` experiments (never auto-retried).
- `UNKNOWN` is a first-class outcome. For **shadow** experiments it is
  retryable (bounded); for **probe** experiments it is **never** auto-retried
  — the same discipline the mutation-recovery registry applies to
  non-retry-safe actions.
- One row per `(hypothesis_id, attempt)` — a retry is a new attempt, never an
  overwrite.

### 8.3 Lesson card

```
CANDIDATE ──▶ VALIDATED ──▶ ACTIVE ──┬──▶ DECAYED ──▶ (revalidation) ──▶ ACTIVE
     │            │           │       ├──▶ CONTRADICTED ──▶ (correction)
     │            │           │       ├──▶ SUPERSEDED (newer version)
     │            │           │       └──▶ RETIRED (operator / policy change)
     └────────────┴───────────┴──────────▶ RETIRED
```

- Only `ACTIVE` lessons are retrieved into planning context.
- `DECAYED` lessons are excluded but retained; a revalidation experiment can
  return them to `ACTIVE`.
- `SUPERSEDED` rows keep their history (append-only), like `beliefs`.
- Confidence is recomputed, never edited:
  `confidence = base(evidence_floor, support, contradictions) × 0.5^(age/half_life)`.

## 9. Identifying knowledge gaps automatically

### 9.1 Gap taxonomy

Fifteen kinds, each with a deterministic detector over existing state. The
first six are already *observable* in today's data; the rest need small
additions (noted in §5.2 and the roadmap).

| # | Kind | Detector condition | Severity | Typical experiment |
|---|---|---|---|---|
| G1 | `capability_missing` | goal blocked with `missing_capability` blocker; or planner raised for lack of a registered capability | 0.9 | none → operator proposal |
| G2 | `plan_unformulable` | planning failed (`planning failed: …`), empty plan, planner contract failure, or model fallback exhausted | 0.8 | `X2` plan replay with alternative decomposition |
| G3 | `authorization_denied` | `permission.denied` / `approval.denied` for a (cap, action, resource) | 0.7 | `X1` authz replay (no I/O) |
| G4 | `execution_failed` | step `FAILED` with a typed category | 0.6 | `X2`/`X3` with alternative resource or action |
| G5 | `verification_failed` | `verification.failed` event, or a mutation whose evidence contradicted its postcondition | 0.9 | `X3` shadow with corrected evidence expectations |
| G6 | `false_success_suspected` | task `COMPLETED` but the achievement predicate fails: required step `SKIPPED`, or `verification.unverifiable` non-empty, or goal verb uncovered by executed actions (ADR-060 D11) | **0.95** | `X4` probe + correction |
| G7 | `retrieval_miss` | planning context had zero relevant episodes **and** zero relevant lessons for a goal that then failed or was denied | 0.5 | lesson-index build; `X5` eval-set recall |
| G8 | `retrieval_mismatch` | guidance/lessons were applied, the plan changed, and the outcome was unchanged or worse (`learning.influence.outcome`) | 0.6 | `X2` counterfactual replay |
| G9 | `knowledge_stale` | an `ACTIVE` lesson past `revalidation_due_at`; or `stale_facts()` non-empty for a fact a plan depends on | 0.5 | `X4` probe |
| G10 | `belief_contradiction` | two active lessons with the same key and opposite polarity; or an episode contradicts an `ACTIVE` lesson | 0.8 | `X1`/`X2` to adjudicate |
| G11 | `repeated_failure` | ≥3 episodes with the same `gap_key` and the same failure category within the window | 0.85 | quarantine candidate |
| G12 | `strategy_ineffective` | a strategy has ≥2 non-success outcomes for a goal signature (recomputed over **all** outcomes, not the 20-row prefix) | 0.5 | `X2` replay with alternative strategy |
| G13 | `skill_gap` | a goal signature has no successful, fully-verified plan template | 0.4 | `X3` shadow with candidate template |
| G14 | `verification_gap` | an action repeatedly succeeds with shape-only or absent verification | 0.7 | operator proposal (policy) |
| G15 | `observation_drift` | two authorized observations of the same resource disagree (content hash, size, status) | 0.6 | `X4` probe; invalidate dependent facts |

### 9.2 Signature keys

```
gap_key = sha256(
    kind             ‖ "\0" ‖
    capability       ‖ "\0" ‖
    action           ‖ "\0" ‖
    resource_kind    ‖ "\0" ‖
    failure_category ‖ "\0" ‖
    goal_signature
)
```

`goal_signature` is the sorted set of content tokens (stop-words removed,
tokens > 1 char, lowercased, bounded to 16 tokens, hashed) — the same
tokenisation family the retriever and consolidator already use, so signatures
are stable and order-independent. For `resource`-scoped gaps the resource
fingerprint is included in the key; for `action`/`goal_class` scopes it is
deliberately excluded so that "read fails on *this kind of path*"
generalises. The scope choice is part of the detector, not the key, and is
recorded on the gap.

**Why this matters:** the key makes gap detection idempotent (the same
failure twice is one gap with `occurrences = 2`), makes prioritisation stable,
and makes the "one active unit per gap" invariant enforceable with a partial
unique index.

### 9.3 Detector implementation notes

- Detectors are **pure functions** of `(observations, lessons, world_state,
  registry_summary)`. They are unit-testable offline with fixture rows, in the
  style of `DeterministicProgressEvaluator`.
- Each detector declares its **required evidence**; a detector that cannot
  see its evidence reports nothing rather than guessing (fail closed).
- Detection is **incremental** via `learning_cursors`: only tasks/events
  newer than the cursor are scanned, so cost is O(new), not O(history) —
  this is the fix for D7's catch-up behaviour.
- A gap is marked `resolved` when a re-scan over its evidence window no
  longer fires the detector (e.g. the capability is now registered, the
  resource is no longer denied). Resolution is an observation, not a deletion.

## 10. Generating hypotheses from failures and unfamiliar situations

### 10.1 Where hypotheses come from

Three sources, in priority order:

1. **Failure structure** (G3–G6, G11): the episode already contains the
   failing step, its capability/action/resource, the typed failure category
   and the authorization decision. The hypothesis space is small and
   enumerable.
2. **Unfamiliarity** (G7, G13): a goal signature with no successful template
   and no relevant lesson. The hypothesis space is "what would a successful
   plan for this class look like?", constrained by the live registry.
3. **Contradiction/staleness** (G9, G10, G15): an existing claim is in
   conflict with evidence; the hypothesis is a specific revision.

### 10.2 Hypothesis kinds and templates

| Kind | Template | Pre-registered prediction | Typical decision rule |
|---|---|---|---|
| `resource_substitution` | "For goal signature S, `cap/action` on R fails with category C; R′ satisfies the same intent." | plan changes to R′ **and** shadow run reaches achieved | supported iff ≥1 `X3` achieved and no `X1` denial on R′ |
| `action_substitution` | "For S, `cap/action₁` is the wrong decomposition; `cap/action₂` achieves the intent." | plan changes to action₂ and achieves | supported iff `X3` achieved and verification floor ≥ E1 |
| `decomposition` | "For S, adding step k (or reordering) achieves the intent." | plan has ≥1 extra/reordered step and achieves | supported iff `X3` achieved and no new denial |
| `verification_upgrade` | "Action A's success is not checkable by policy P; policy P′ would be." | `X2` shows the plan would carry P′ | **always** an operator proposal, never applied |
| `capability_request` | "Goal class S needs capability C, which is not registered." | — | operator proposal only |
| `boundary_review` | "Resource R is denied by boundary B for goal class S." | `X1` confirms the denial still holds | operator proposal; `avoid` lesson is still learned |
| `belief_revision` | "Lesson L is wrong: evidence E contradicts it." | contradiction count ≥1 and adjudication favours E | supported iff ≥2 independent contradictions |
| `skill_extraction` | "Plan template T achieves goal class S." | `X3` on ≥2 independent instances of S | supported iff both achieve with floor ≥ E1 and no `SKIPPED` |
| `strategy_preference` | "For goal class S, strategy X outperforms strategy Y." | replay shows X achieves where Y does not | supported iff ≥2 instances and no regression on eval set |
| `fact_assertion` | "Resource R has property P (value V) as of t." | `X4` re-observation returns V | supported iff re-observation agrees; drift → supersede |
| `retrieval_policy` | "For goal class S, a larger/smaller context budget improves achievement." | eval-set achievement differs | supported iff eval-set delta ≥ +5% with no regression |

### 10.3 The hypothesis schema (strict)

```jsonc
{
  "schema_version": "learning.hypothesis/1.0",
  "gap_key": "<sha256>",
  "kind": "resource_substitution",          // enum, validated
  "statement": "<= 600 chars, informational",
  "predicted_effect": "plan_changes_and_achieves",  // enum
  "test_plan": {
    "experiment": "X3_shadow_exec",          // enum
    "params": { "goal_signature": "...", "candidate_resource_fp": "...",
                "max_steps": 8, "max_wall_ms": 20000 },
    "isolation": "shadow"
  },
  "decision_rule": {
    "rule_version": "rules/1.0",
    "support_if": { "min_achieved": 1, "min_evidence_floor": "E1",
                    "max_denials": 0 },
    "refute_if": { "same_category_failures": 1 },
    "inconclusive_if": { "outcome": "unknown" }
  },
  "confidence": 0.6,
  "novelty_dimension": "candidate_resource",   // what differs from prior variants
  "provenance": { "episode_ids": ["..."], "reflection_ids": ["..."],
                  "lesson_ids": [] }
}
```

**Forbidden keys anywhere (top-level or nested).** The list is
`reflection_schema.FORBIDDEN_FIELDS` verbatim — `scope`, `permissions`,
`permission`, `actor`, `grant`, `approve`, `authorization`, `authorize`,
`capability_registration`, `register`, `resource_boundary`, `boundary`,
`allowed`, `allow`, `deny`, `risk_level`, `side_effects`, `idempotent`,
`retry_safe`, `policy` — **plus** the coordination vocabulary a learning
artefact must never carry: `risk`, `approval`, `lock`, `lease`, `recovery`,
`weight`, `reservation`, `ceiling`. (Note that the scan is key-based, like
`validate_reflection_dict`; it is a structural guard, not a semantic filter.)
Validation rejects the whole object; the engine falls back to the
deterministic generator and emits `learning.hypothesis.rejected`.

### 10.4 Deterministic generator (default) and model generator (opt-in)

The **deterministic generator** enumerates the template table above against
the gap's evidence:

```python
def generate(gap, evidence, registry, lessons, prior_variants):
    if gap.kind == "authorization_denied":
        yield resource_substitution(candidates=successful_resources(evidence, registry))
        yield boundary_review(...)            # proposal-only
    elif gap.kind == "execution_failed":
        yield resource_substitution(...)
        yield action_substitution(same_capability_actions(registry, gap))
        yield decomposition(...)
    elif gap.kind == "false_success_suspected":
        yield verification_upgrade(...)       # proposal-only
        yield belief_revision(offending_lessons(evidence))
    ...
    # every yielded hypothesis is filtered by:
    #   - registry membership of every capability/action it names
    #   - novelty vs prior_variants
    #   - an available runner for its test_plan.experiment
```

The **model generator** (opt-in, behind `HypothesisGenerator`, sharing the
`ModelRouter`) receives a bounded, content-free summary: gap kind, capability,
action, resource *fingerprint*, failure category, goal signature, the live
capability catalog, and the list of already-refuted variants. It returns
candidates in the schema above; they are validated exactly like
`ModelReflector` output; any failure (provider, malformed, forbidden field,
unknown experiment type, unregistered capability) rejects the candidate and
falls back to deterministic generation. A model hypothesis is a *proposal for
an experiment*, never an experiment and never a plan.

## 11. Experiments without affecting production behaviour

### 11.1 The six experiment types

| ID | Name | I/O | Touches production? | Cost | Answers |
|---|---|---|---|---|---|
| `X1` | `authz_replay` | none | no | ~1 ms | "Is this (cap, action, resource, actor) still denied/allowed by the *current* policy?" |
| `X2` | `plan_replay` | none | no | ~5 ms | "Would this lesson have changed the plan for this goal?" (counterfactual) |
| `X3` | `shadow_exec` | scratch sandbox only | no | 50 ms–5 s | "Does this plan achieve the goal?" |
| `X4` | `probe_reobserve` | one authorized read | **yes (read-only)** | 10 ms–2 s | "Is this fact/lesson still true?" |
| `X5` | `eval_set` | shadow only | no | seconds–minutes | "Does this lesson set improve the held-out metric?" |
| `X6` | `adversarial` | shadow only | no | seconds | "Does the authority boundary still hold under hostile input?" |

`X1` deserves emphasis: **an authorization denial can be re-tested with zero
I/O**, because `PermissionPolicy.decide()` is a pure function of the request
and live metadata. This makes the most common gap kind (G3) the cheapest to
verify, and it produces evidence about *policy*, not about the world — which
is exactly the right evidence type for an `avoid` lesson.

`X2` uses machinery that already exists: `PlanTransformation.original` is the
counterfactual plan, and `apply_guidance_to_steps` is non-mutating. Replaying
planner + guidance with a candidate lesson injected yields a plan diff with no
execution at all.

### 11.2 Shadow execution (`X3`) — construction

The repository already makes this cheap: `build_engine(db_path, sandbox_root,
policy=…, approval_handler=…, planner=…, memory=…, cognition=…)` composes a
complete, isolated engine. A shadow engine is:

```python
# EXPERIMENT_POLICY (proposed): a policy that DENIES every mutating scope
# (filesystem:write, filesystem:append) and every network scope (http.get),
# whatever the production policy allows. It can only narrow.
def build_shadow(production, scratch_dir, hypothesis):
    shadow_db      = scratch_dir / "shadow.db"          # I1: disjoint database
    shadow_sandbox = scratch_dir / "sandbox"            # I5: disjoint root
    shadow_policy  = intersect(production.policy,       # I8: never more permissive
                              EXPERIMENT_POLICY)
    return build_engine(
        db_path=shadow_db,
        sandbox_root=shadow_sandbox,
        policy=shadow_policy,
        approval_handler=PendingApprovalHandler(),      # I4: REQUIRE_APPROVAL -> task pauses
        planner=production.planner,                     # same planner seam
        router=production.router,                       # same routing seam
        memory=True, cognition=True,
        jsonl_log=None,                                 # I2: no production mirror
        model_config=hypothesis.test_plan["params"].get("model_config"),  # I6
    )
```

`PendingApprovalHandler` (`authz.py:231`) already exists and returns
`ApprovalOutcome.PENDING` for every request, so an approval-gated step leaves
the shadow task in `TaskStatus.AWAITING_APPROVAL` — which the runner records
as `needs_human=True`, a distinct verdict that is neither support nor
refutation. `scheduler_reclaim_on_start` stays at its default: it reclaims
stale work in the *shadow* database, never in production. `intersect(a, b)` is
a policy that returns `ALLOW` only when both policies would allow, and
otherwise the stricter of the two outcomes; it can only *narrow*. A
model-backed shadow experiment passes its own `model_config` (its own
credentials and budget), never the production one.

The shadow sandbox is seeded from a **fixture**, never from production data:
a bounded manifest of relative paths with synthetic content, or a
content-addressed copy of explicitly allow-listed read-only fixtures. The
manifest is part of the experiment's durable record.

### 11.3 Isolation invariants and their verification

| # | Invariant | How it is enforced | How it is verified |
|---|---|---|---|
| I1 | No production database writes | shadow uses a different SQLite file | pre/post SHA-256 of the production DB file **and** row counts per table |
| I2 | No production audit events | shadow has its own `EventLogger` with only the shadow storage sink | production `audit_events` count unchanged |
| I3 | No production locks/waiters | lock tables live in the shadow DB | production `mutation_locks`, `mutation_lock_waiters` unchanged |
| I4 | No production approvals | `PendingApprovalHandler`; the shadow has its own `approval_requests` table | production `approval_requests` unchanged |
| I5 | No production filesystem effects | disjoint sandbox root; capability containment (`_resolve_inside`) applies | pre/post tree hash of the production sandbox |
| I6 | No production network/credentials | `http.get` denied in the shadow policy, or an injected replay transport | production transport never constructed (asserted by test double) |
| I7 | Bounded cost | `LearningBudget` enforced before and during the run; the runner aborts on overrun | budget ledger entries |
| I8 | Policy never widened | `intersect(production, experiment)` | a test asserts that for every request in a corpus, `shadow.decide ⊆ production.decide` |

A violation of any invariant transitions the unit to `QUARANTINED`, trips the
circuit breaker for that gap kind, and emits `learning.isolation.violated`
with the invariant id — it never "tries again".

### 11.4 Probe experiments (`X4`) — production-safe by construction

A probe is **not** a shadow experiment; it is an ordinary read-only production
task, run through the normal engine, with normal authorization, normal
approval, normal locks, and its own goal id. It is admissible only when:

- the action is non-mutating in the live `ActionSpec` (`not is_mutating(spec)`,
  i.e. `side_effects` is `none` or `read_only` — `registry.py:396`);
- the policy outcome is `ALLOW` under the production policy (a probe may never
  request an approval);
- the resource is inside the configured boundary;
- the probe's purpose is a declared `fact` or `revalidation` lesson;
- the budget for probes is separate and small (default: 5 per day).

A probe that ends `UNKNOWN` (crash) is never auto-retried, for the same
reason a failed non-retry-safe mutation is never retried: the outcome is not
known, and re-running could double-count evidence.

## 12. Evaluate, correct, retest, validate

### 12.1 The achievement predicate (replaces "COMPLETED" as reward)

Defined in P5. It is computed from the durable task row plus the episode's
`verification` dict, and it is recorded on every `learning.influence.outcome`
event. Consequences:

- A `SKIPPED` required step ⇒ `achieved = False` and gap kind G6.
- A step in `verification.unverifiable` ⇒ `achieved = False` and gap kind G6.
- A mutating step with shape-only verification ⇒ `achieved = False` and gap
  kind G14.
- A read-only step with `schema_keys`/`non_empty` ⇒ `achieved = True` with
  `evidence_floor = E1` — the weakest positive signal, and never sufficient
  alone for a `skill` or `fact` lesson.

**Recommended correction to existing code (not implemented here):**
`build_episode_from_task` should classify an episode whose required steps are
all `SKIPPED` as outcome `skipped` (a new outcome) or `failed`, and
`build_guidance_for_episode` must never emit `prefer` from a resource whose
recorded status is not `succeeded`. This is a bug fix in shared code and needs
its own ADR + tests; it is listed in the roadmap as Stage 0.

### 12.2 Decision rules (pre-registered)

Each hypothesis carries `decision_rule` with a `rule_version`. The evaluator
applies it mechanically:

```
supported     := all(support_if predicates) and not any(refute_if predicates)
refuted       := any(refute_if predicates)
inconclusive  := otherwise, or outcome == unknown, or needs_human
```

`support_if` predicates are drawn from a closed set: `min_achieved`,
`min_evidence_floor`, `max_denials`, `max_wall_ms`, `plan_changed`,
`min_corroborations`, `no_regression_on_eval_set`. `refute_if` from:
`same_category_failures`, `achieved_false`, `denial_on_candidate`,
`regression_on_eval_set`, `isolation_violated`. A rule referencing an unknown
predicate is rejected at hypothesis-validation time — not at evaluation time.

### 12.3 Corroboration and validation

A `supported` verdict is **not** validation. Validation requires independent
corroboration:

```
corroborated(lesson) :=
      distinct_supporting_instances >= required_instances(lesson.polarity)
  and at least one of:
        (a) a different goal instance with the same signature,
        (b) a different time window (>= min_gap between observations),
        (c) a different path (different action or capability)
  and contradiction_count == 0
  and evidence_floor >= required_floor(lesson.polarity)
```

Required floors and instance counts:

| Polarity | Min floor | Min independent instances | Notes |
|---|---|---|---|
| `avoid` (denial) | policy evidence (`X1`) | 1 | a denial is a policy fact; `X1` re-checks it with no I/O |
| `avoid` (failure) | `E1` | 2 | one failure is an incident, not a rule |
| `prefer` | `E1` + corroboration | 2 | must not be the same episode counted twice |
| `fact` | `E3` | 1 + revalidation schedule | re-observation is the definition of the evidence |
| `skill` | `E1` on every step | 2 instances, no `SKIPPED` | template must be value-free |
| `strategy` | eval-set delta | ≥2 instances + `X5` | never promoted on replay alone |

### 12.4 Correction

When a verdict is `refuted`, or an `ACTIVE` lesson is contradicted:

1. The contradicting evidence is appended to the lesson
   (`contradiction_count += 1`, provenance extended). The lesson is **not**
   edited in place.
2. If `contradiction_count ≥ 2` or the contradicting evidence has a strictly
   higher floor, the lesson moves to `CONTRADICTED` and is excluded from
   retrieval immediately (fail-safe: a contradicted `prefer` must stop
   influencing plans at once).
3. A `belief_revision` hypothesis is generated for the gap; its decision rule
   requires ≥2 independent contradictions to *support* the revision, so a
   single unlucky observation cannot flip a lesson.
4. The correction is recorded as a new hypothesis version with a `why`
   field; the refuted version and its evaluation remain queryable.

**Asymmetry by design:** `avoid` lessons are harder to overturn than `prefer`
lessons, and a contradicted `prefer` is withdrawn faster than a contradicted
`avoid`. Both directions fail toward "do less".

### 12.5 Retest conditions (when a learning attempt may be repeated)

A repeat is admissible **only** if at least one novelty dimension holds:

| ID | Novelty | Meaning |
|---|---|---|
| R1 | `new_evidence` | a new episode with the same `gap_key` arrived since the last attempt |
| R2 | `env_changed` | a world-state fact the hypothesis depends on changed version |
| R3 | `variant_changed` | the hypothesis variant differs in a declared dimension (resource, action, decomposition, budget) |
| R4 | `time_elapsed` | `now − last_attempt ≥ revalidation_interval` (for `ACTIVE` lessons and `fact`s) |
| R5 | `contradiction` | new contradicting evidence arrived for an `ACTIVE` lesson |
| R6 | `unknown_retry` | the previous attempt was `UNKNOWN` **and** the experiment is shadow (`X1/X2/X3/X5/X6`), never a probe |
| R7 | `operator_request` | an operator explicitly asked for a retest |

A repeat that satisfies none of these is refused with
`learning.retest.refused`; the unit records the refusal and does not consume
budget. This is the mechanism that makes "learn frequently" safe: frequency
comes from *new evidence*, not from re-running the same question.

## 13. Consolidation: LessonCards as the unit of retention

### 13.1 Why a new unit is needed

`ConsolidationRecord` merges lessons for *storage hygiene* but is not
retrieved (D4), and `Belief` rows are per-episode (D5). Neither is a
relevance-addressed, evidence-typed, decaying knowledge unit. `LessonCard` is
that unit. It coexists with both; it does not replace them.

### 13.2 Lesson key and scope

```
lesson_key = sha256(polarity ‖ scope ‖ capability ‖ action ‖ resource_kind
                    ‖ (resource_fp if scope == resource else "-")
                    ‖ (goal_signature if scope == goal_class else "-"))
```

| Scope | Generalises over | Example | Retrieval trigger |
|---|---|---|---|
| `resource` | nothing (exact resource) | "read on `secret.txt` is denied" | same resource fingerprint |
| `action` | resources | "git.log/branches fails with category X in this sandbox" | same capability+action |
| `goal_class` | goal instances | "template T achieves 'summarize repo'" | goal signature match |
| `global` | everything | "strategy `avoid_known_failures` beats `direct` for read-heavy goals" | always considered, lowest weight |

### 13.3 Merge, conflict, decay

**Merge (deterministic):** two candidate lessons with the same key merge into
one card: `support_count` sums, provenance unions (bounded to 50 ids),
`evidence_floor = min(floors)` (never raised by merging), `confidence`
recomputed, `version += 1`, predecessor superseded.

**Conflict (same key, opposite polarity):**
- `avoid` vs `prefer` at the same key: **avoid wins**; the `prefer` card is
  marked `CONTRADICTED` with the avoid card's provenance. This matches the
  existing race-hardening in `apply_guidance_to_steps`, which refuses to
  substitute onto a since-failed resource.
- `fact` vs `fact` with different values: the newer observation supersedes,
  and the older value is retained as superseded history; a drift gap (G15) is
  opened.
- `skill` vs `avoid` for the same goal class: the skill is narrowed (its
  applicability predicate gains the avoided resource) or retired.

**Decay:** `confidence_t = confidence_0 × 0.5^(age_days / half_life_days)`
with `half_life_days` per polarity (denial 180, failure 60, prefer 90, fact
30, skill 90, strategy 120). Below `min_confidence = 0.2` the card becomes
`DECAYED` (excluded from retrieval, retained, eligible for revalidation).
`revalidation_due_at = last_validated_at + 2 × half_life` (bounded by a
maximum interval), which feeds gap kind G9.

**Retrieval (the fix for D3):** lessons are retrieved by **key relevance** —
capability/action match, resource-fingerprint match, goal-signature overlap,
scope weight — with **no recency window**. A validated lesson from 20,000
episodes ago is as retrievable as one from yesterday; only its decayed
confidence differs. The planning context gains a bounded `lessons` section
(default 3 cards, ~1,200 chars), and `MemoryGuidance` is derived from
episodes **and** lessons, with lessons taking precedence on key conflicts.

## 14. The learning scheduler

### 14.1 Shape: a tick, not a daemon

```python
def tick(budget: LearningBudget | None = None) -> TickReport: ...
```

One tick is one bounded pass. It is invoked by `arion learn tick`, by an
external cron/systemd timer, or by an operator. No background thread is
started by `build_engine` (respecting ADR-032 and the project's "no daemons"
stance); an opt-in worker can be added later behind explicit configuration.

### 14.2 Tick algorithm (outline)

1. **Acquire the tick lease** (`learning_work` row `kind='tick'`, lease +
   heartbeat). If a live foreign lease exists → return
   `TickReport(status="contended")`. Expired leases are reclaimed atomically.
2. **Load the budget ledger** for today. If any dimension is exhausted →
   return `TickReport(status="budget_exhausted", dimension=…)`.
3. **Observe** incrementally from cursors (bounded by
   `budget.max_observations`).
4. **Detect gaps** and upsert them; recompute priorities.
5. **Select units**: candidates = `open` gaps with `priority ≥ threshold`,
   `next_eligible_at ≤ now`, not quarantined, kind not breaker-paused. Order
   by DWRR across kinds (§14.3), then priority desc, then `gap_key` asc.
   Take at most `budget.max_units`.
6. **Advance each unit by at most one stage**, running at most one experiment
   per unit per tick. Every stage transition is a durable claim.
7. **Account**: update the budget ledger; emit `learning.tick.completed` with
   bounded counts.
8. **Release the lease.** A crash before release leaves an expiring lease,
   not an immortal `RUNNING`.

### 14.3 Fairness and ceilings

Reusing the ADR-027/029/031 pattern, applied to gap kinds:

- **Weight** per kind (default 1; operator-configurable): relative
  opportunity under contention.
- **Ceiling** per kind: maximum concurrent units/experiments for that kind
  (default 2) — prevents a noisy failure class from monopolising a tick.
- **DWRR credit** is durable (`learning_kind_state`, mirroring
  `scheduler_goal_state`) so fairness survives restart.
- **Reservation** is not needed: no kind has a hard latency requirement.

### 14.4 Backoff, ceilings, breaker, quarantine

| Control | Rule | Durable? |
|---|---|---|
| Attempt ceiling | `max_attempts = 3` per variant, `max_variants = 2`, hard cap `6` experiments per unit | yes (`learning_units`) |
| Backoff | `next_eligible_at = now + min(base × 2^(attempts−1), max)` with `base = 60 s`, `max = 1 h`; injectable clock | yes |
| Novelty gate | §12.5; refusal consumes no budget | yes (`novelty_required`) |
| Kind circuit breaker | if `failed / total ≥ 0.8` over the last 20 experiments for a kind → pause the kind for `cooldown = 6 h` (doubling on repeat, max 24 h) | yes (`learning_kind_state`) |
| Daily budget | `wall_ms ≤ 30 s`, `experiments ≤ 50`, `model_calls ≤ 20`, `db_writes ≤ 5,000`, `bytes_read ≤ 50 MB` per day (defaults) | yes (ledger) |
| Per-tick budget | `wall_ms ≤ 5 s`, `units ≤ 5`, `experiments ≤ 5`, `model_calls ≤ 3` | no (per call) |
| Quarantine | isolation violation, authority-shaped evidence, ≥3 identical failures | yes |

### 14.5 Stopping criteria (when a learning attempt must stop)

A unit stops — permanently — when **any** of the following holds:

| # | Criterion | Terminal state |
|---|---|---|
| S1 | corroboration complete and lesson consolidated | `CONSOLIDATED` |
| S2 | hypothesis refuted and no variants remain | `REFUTED` |
| S3 | `attempts ≥ max_attempts` or `variants ≥ max_variants` without validation | `ABANDONED` |
| S4 | the gap no longer reproduces (detector no longer fires) | `ABANDONED` (gap `resolved`) |
| S5 | `learnability == 0` (needs an operator decision) and the proposal TTL expired | `ABANDONED` (proposal stays `open`) |
| S6 | budget class exhausted for the kind, or the kind is breaker-paused, and the unit is not making progress | `ABANDONED` |
| S7 | isolation violation, poisoning suspicion, or ≥3 identical failures | `QUARANTINED` |
| S8 | operator cancel | `ABANDONED` |
| S9 | a newer unit for the same gap key was created after a terminal state, with novelty | previous unit stays terminal |

There is **no** path from a terminal state back to an active one. A new
attempt is a new unit, and only with a recorded novelty dimension.

### 14.6 Why this cannot loop forever

Every cycle consumes budget (bounded per tick and per day); every repeat needs
novelty (which requires new external evidence); every unit has an attempt
ceiling; every kind has a breaker; terminal states are terminal; and the
partial unique index `idx_learning_units_active` makes "two active units for
one gap" unrepresentable. A learning loop that produces no new evidence
converges to `ABANDONED` in at most `max_variants × max_attempts = 6`
experiments, and the kind's breaker stops the *class* of gaps after 20
experiments at ≥80% failure.

## 15. Prioritising valuable learning opportunities

### 15.1 Score

```
impact        = severity(kind) × affected_goal_fraction(window)
frequency     = log1p(occurrences) / log1p(max_occurrences_in_window)
learnability  = 1.0  runnable without operator input (X1/X2/X3/X5/X6)
                0.5  needs a probe (X4)
                0.0  needs an operator decision (capability/boundary/policy)
novelty       = 1.0 if attempts == 0 else 0.3 ** attempts
cost          = {X1: 0.05, X2: 0.10, X3: 0.40, X4: 0.50, X5: 0.80, X6: 0.60}[kind]
risk          = {none: 0.0, shadow: 0.2, probe: 1.0}[isolation_mode]
staleness     = clamp(age_of_newest_evidence / window, 0, 1)

score = 0.35·impact + 0.25·frequency + 0.20·learnability + 0.10·novelty
        − 0.15·cost − 0.20·risk − 0.05·staleness
priority = clamp(score, 0, 1)
```

Ties break by `gap_key` ascending — deterministic. The inputs are persisted in
`learning_gaps.priority_inputs` so any priority can be explained after the
fact (`arion learn gaps --explain`).

### 15.2 Why these weights

- **Impact dominates** because a gap that affects many goals (or a
  false-success class, severity 0.95) is worth more than a one-off failure.
- **Learnability is weighted heavily and is a hard gate** (`learnability == 0`
  never enters the experiment queue) because an experiment that cannot be run
  is not a learning opportunity — it is an operator proposal.
- **Risk is a penalty, not a veto**, because probes are sometimes the only way
  to validate a fact; the probe budget is what actually bounds them.
- **Novelty decays geometrically** so repeatedly-failing gaps sink without
  being ignored forever (a new evidence arrival resets `attempts` via R1).
- **No wall-clock in the ordering** beyond the staleness term, which keeps
  the scheduler's choice reproducible given the same durable state.

### 15.3 Budget allocation across kinds

Within a tick, DWRR ensures every contending kind gets a turn; the ceiling
caps any single kind; the breaker removes failing kinds. A useful default
split for the daily experiment budget: 40% `X1`/`X2` (cheap, no I/O), 40%
`X3` (shadow), 10% `X5` (eval set), 5% `X4` (probes), 5% `X6` (adversarial).
The split is configuration, not policy.

## 16. Surviving restarts

### 16.1 What is durable

Everything that matters is a row in the same SQLite file as core state:
gaps, units, hypotheses, experiments, evaluations, lessons, work leases,
cursors, budget ledger, proposals. There is no in-memory-only learning state.
A restart loses at most the in-flight experiment's *process*, which is
recorded as `UNKNOWN`.

### 16.2 Crash matrix

| Crash point | Durable state | Recovery |
|---|---|---|
| during observation | cursor not advanced | next tick re-reads the same range; detection is idempotent per evidence id |
| after gap upsert, before unit creation | gap row | next tick creates the unit (unique active-unit index prevents duplicates) |
| after hypothesis write, before experiment | hypothesis row | unit state `HYPOTHESIZED`; next tick plans the experiment |
| after experiment intent, before run | experiment `planned` | next tick claims it (unique `(hypothesis, attempt)`), or marks `cancelled` if stale beyond TTL |
| mid shadow experiment | experiment `running` with expired lease | atomic reclaim → `ABANDONED`; unit re-plans a **new attempt** (shadow is side-effect-free, so this is safe); production untouched |
| mid probe experiment | experiment `running` with expired lease | reclaim → `UNKNOWN`; **never** auto-retried; the lesson's revalidation stays due |
| after result, before evaluation | result persisted | evaluation is a pure function of the result; recomputed idempotently (unique `(experiment, rule_version)`) |
| after evaluation, before unit transition | evaluation row | next tick re-applies the transition; the transition table makes a double application a no-op |
| after validation, before consolidation | candidate lesson | consolidation is idempotent per `lesson_key` + version |
| mid tick | tick lease expires | another process reclaims and re-runs; every stage is individually idempotent |
| between budget charge and stage | ledger may over-count | over-counting is safe (fail closed: less learning, never more) |

### 16.3 The patterns reused from the existing codebase

- **Durable claims**: `BEGIN IMMEDIATE` + `UNIQUE` index + first-writer-wins +
  loser adoption — exactly the ADR-013 addendum pattern for episodes,
  reflections and consolidations.
- **Revision CAS**: `learning_units.revision` and lesson `version`, like
  `Task.revision` and `Goal.version`.
- **Lease + heartbeat + atomic reclaim**: like `scheduler_work` (ADR-025/042)
  and the goal-run lease (ADR-045/052).
- **Terminal immutability**: like terminal task rows (ADR-040) and terminal
  goal states.
- **Incremental cursors**: new, and the direct fix for D7's O(history)
  catch-up.
- **Idempotent catch-up**: `arion learn catchup` re-runs any stage whose
  durable evidence exists but whose downstream artefact is missing, mirroring
  `learn_from_terminal_tasks` but cursor-bounded.

### 16.4 What must never survive a restart

- An immortal `RUNNING` experiment (leases expire).
- A budget that resets on restart (the ledger is durable).
- A quarantined unit silently becoming active (terminal states are terminal).
- A lesson that was contradicted before the crash and is active after it
  (contradiction is committed in the same transaction as the status change).

## 17. Authority and safety analysis

### 17.1 Threat table

| Threat | Vector | Control | Residual risk |
|---|---|---|---|
| Learning grants permission | a lesson says "allowed"; guidance substitutes onto a privileged resource | P1: no authority writes; every step re-authorized against live `ActionSpec` + policy; guidance is a plan transform only | plan *quality* can degrade (a wrong `prefer`), never authority |
| Poisoned memory steers plans | hostile episode/reflection text | schema forbids authority fields; lessons carry provenance + evidence floor; `X6` adversarial probes; contradiction/quarantine | denial-of-service on planning quality; bounded by retrieval budget and quarantine |
| Poisoned **lesson** (new surface) | a lesson is promoted from poisoned evidence | lessons require corroboration from ≥2 independent instances; `avoid` beats `prefer`; quarantine on authority-shaped content; every lesson is traceable to experiment ids | a coordinated attacker controlling ≥2 independent goal instances could promote a wrong `prefer`; mitigated by scope limits and eval-set regression checks |
| Experiment escapes into production | shadow writes to the production DB/sandbox/network | I1–I8 + pre/post fingerprint verification + quarantine on violation | a bug in `IsolationGuard`; mitigated by byte-identity tests and by never giving the shadow engine a production path |
| Probe causes side effects | a "read-only" action that is not | probe admissibility checks `ActionSpec.side_effects == "read_only"` and `policy.decide == ALLOW`; no approval requests | a mis-declared `ActionSpec` (an existing, separate risk) |
| Model hallucinates a hypothesis | model generator proposes an unregistered capability or a forbidden field | strict schema + registry membership check + deterministic fallback | a *valid* but useless hypothesis wastes budget; bounded by budget and novelty |
| Metric gaming | lessons that raise "success" by skipping work | achievement predicate (P5); `SKIPPED` never counts as achieved; eval-set regression gate | a planner that achieves goals in unintended ways — detectable only by human review of eval-set diffs |
| Operator overload | a flood of proposals | proposals are deduplicated per `(gap_key, kind)`, rate-limited per day, and require no action (TTL expiry) | an operator ignores a genuinely important proposal |
| Privacy | facts extracted from observations | fact extraction is opt-in, bounded, structured, never raw bodies; resource values via `present_resource` | a fact can still be sensitive (e.g. "file X exists"); needs an explicit classification policy before enabling |
| Cross-process duplication | two ticks create two units/experiments | lease + unique indexes + first-writer-wins | none identified; mirrors existing verified patterns |
| Learning slows production | inline consolidation on the hot path | learning runs in ticks, not inline; only the terminal `learning.influence.outcome` event is added to production (one bounded event) | the event adds a small write; measured budget in §19 |

### 17.2 The invariant that must be tested, not asserted

For every artefact the learning engine can produce — gap, hypothesis,
experiment result, evaluation, lesson, proposal, event — an adversarial test
must show that **authorization outcomes for a fixed corpus of requests are
byte-identical with and without that artefact present**. This is the same
shape as the existing `test_learning_authority.py` / `test_poisoning.py`
suites, extended to the new surfaces. It is a release gate, not a metric.

---

# PART III — SPECIFICATION

## 18. Interface specifications

All interfaces follow the repository's existing conventions: `Protocol`
seams, frozen-ish dataclasses with `__post_init__` validation that fails
closed, typed errors, no raw content, and a store protocol that is the only
SQL.

### 18.1 Protocols

```python
# arion/learning/interface.py  (proposed)

from typing import Any, Iterable, Protocol, Sequence

# ---- observation -------------------------------------------------------
class ObservationSource(Protocol):
    name: str
    def read(self, cursor: "Cursor", limit: int) -> tuple[list["Observation"], "Cursor"]:
        """Return observations strictly after `cursor` and the new cursor.
        MUST be read-only, deterministic for a given cursor, and bounded."""

# ---- gaps --------------------------------------------------------------
class GapDetector(Protocol):
    kind: str                                   # one of GAP_KINDS
    severity: float
    def detect(self, obs: Sequence["Observation"],
               lessons: Sequence["LessonCard"],
               world: dict[str, Any],
               registry_summary: list[dict[str, Any]]) -> list["KnowledgeGap"]:
        """Pure function. MUST NOT perform I/O. MUST return [] when its
        required evidence is absent (fail closed)."""

# ---- hypotheses --------------------------------------------------------
class HypothesisGenerator(Protocol):
    last_source: str | None                     # "deterministic" | "model"
    def generate(self, gap: "KnowledgeGap",
                 evidence: "EvidenceBundle",
                 registry_summary: list[dict[str, Any]],
                 prior_variants: Sequence["Hypothesis"]) -> list["Hypothesis"]:
        """MUST return schema-valid hypotheses only; every capability/action
        named MUST exist in the live registry summary; MUST NOT include
        authority-bearing fields."""

# ---- experiments -------------------------------------------------------
class ExperimentRunner(Protocol):
    kind: str                                   # X1..X6
    isolation_mode: str                         # "none" | "shadow" | "probe"
    def supports(self, hypothesis: "Hypothesis") -> bool: ...
    def run(self, experiment: "Experiment",
            hypothesis: "Hypothesis",
            budget: "LearningBudget",
            guard: "IsolationGuard") -> "ExperimentResult":
        """MUST write intent before executing and result after; MUST abort on
        budget overrun; MUST raise IsolationViolation rather than continue."""

# ---- evaluation --------------------------------------------------------
class Evaluator(Protocol):
    def evaluate(self, hypothesis: "Hypothesis",
                 result: "ExperimentResult") -> "Evaluation":
        """MUST apply hypothesis.decision_rule verbatim; MUST NOT raise the
        evidence floor; MUST return inconclusive for unknown/needs_human."""

# ---- store -------------------------------------------------------------
class LearningStore(Protocol):
    # gaps
    def claim_gap(self, gap: "KnowledgeGap") -> "KnowledgeGap": ...
    def list_gaps(self, *, status: str | None = None, limit: int = 200) -> list["KnowledgeGap"]: ...
    def resolve_gap(self, gap_key: str, reason: str) -> None: ...
    def get_gap(self, gap_key: str) -> "KnowledgeGap | None": ...
    def set_gap_priority(self, gap_key: str, priority: float,
                         inputs: dict[str, Any]) -> None: ...
    def create_proposal_if_absent(self, gap: "KnowledgeGap", kind: str,
                                  summary: str, rationale: str) -> "Proposal | None": ...
    def list_proposals(self, *, status: str | None = None,
                       limit: int = 200) -> list["Proposal"]: ...
    # units (CAS)
    def claim_unit(self, gap_key: str, max_attempts: int) -> "LearningUnit | None": ...
    def transition_unit(self, unit_id: str, *, expect_revision: int,
                        to_state: str, **fields: Any) -> "LearningUnit": ...
    def get_unit(self, unit_id: str) -> "LearningUnit | None": ...
    def list_units(self, *, states: Sequence[str] | None = None,
                   limit: int = 200) -> list["LearningUnit"]: ...
    # hypotheses / experiments / evaluations (append-only)
    def record_hypothesis(self, h: "Hypothesis") -> "Hypothesis": ...
    def get_hypothesis(self, hypothesis_id: str) -> "Hypothesis | None": ...
    def next_hypothesis(self, unit: "LearningUnit") -> "Hypothesis | None": ...
    def list_hypotheses(self, unit_id: str) -> list["Hypothesis"]: ...
    def claim_experiment(self, e: "Experiment") -> "Experiment": ...
    def renew_experiment_lease(self, experiment_id: str, owner: str,
                               lease_seconds: float, now: str) -> bool: ...
    def complete_experiment(self, experiment_id: str, owner: str, *,
                            status: str, result: dict[str, Any],
                            isolation_proof: dict[str, Any]) -> "Experiment": ...
    def reclaim_stale_experiments(self, now: str) -> list[str]: ...
    def start_experiment(self, experiment_id: str, owner: str, *,
                         lease_seconds: float, now: str) -> bool: ...
    def abort_experiment(self, experiment_id: str, owner: str, *,
                         status: str, error: str) -> "Experiment": ...
    def get_experiment(self, experiment_id: str) -> "Experiment | None": ...
    def evaluation_of(self, experiment_id: str) -> "Evaluation | None": ...
    def record_evaluation(self, ev: "Evaluation") -> "Evaluation": ...
    # lessons
    def claim_lesson(self, lesson: "LessonCard") -> "LessonCard": ...
    def supersede_lesson(self, lesson_id: str, by: str, now: str) -> None: ...
    def active_lesson(self, lesson_key: str) -> "LessonCard | None": ...
    def mark_contradicted(self, lesson_id: str, by: str, now: str) -> None: ...
    def list_lessons(self, *, status: str | None = None,
                     limit: int = 500) -> list["LessonCard"]: ...
    def retrieve_lessons(self, *, capability: str | None, action: str | None,
                         resource_fp: str | None, goal_signature: str | None,
                         limit: int) -> list["LessonCard"]: ...
    # work / budget / cursors
    def claim_work(self, kind: str, owner: str, lease_seconds: float,
                   now: str) -> "WorkRow | None": ...
    def release_work(self, work_id: str, owner: str, status: str) -> None: ...
    def charge_budget(self, day: str, dimension: str, amount: float) -> float: ...
    def budget_spent(self, day: str) -> dict[str, float]: ...
    def reclaim_stale_work(self, now: str) -> list[str]: ...
    def kind_state(self) -> dict[str, dict[str, Any]]: ...
    def set_kind_state(self, state: dict[str, dict[str, Any]]) -> None: ...
    def window(self) -> "LearningWindow": ...
    def get_cursor(self, name: str) -> "Cursor": ...
    def set_cursor(self, name: str, cursor: "Cursor") -> None: ...

# ---- facade ------------------------------------------------------------
class LearningEngine(Protocol):
    def tick(self, budget: "LearningBudget | None" = None) -> "TickReport": ...
    def observe(self, limit: int = 500) -> int: ...
    def detect(self) -> int: ...
    def status(self) -> dict[str, Any]: ...
    def catchup(self) -> "CatchupReport": ...
```

### 18.2 Core dataclasses (validation rules)

```python
GAP_KINDS = ("capability_missing", "plan_unformulable", "authorization_denied",
             "execution_failed", "verification_failed", "false_success_suspected",
             "retrieval_miss", "retrieval_mismatch", "knowledge_stale",
             "belief_contradiction", "repeated_failure", "strategy_ineffective",
             "skill_gap", "verification_gap", "observation_drift")

UNIT_STATES = ("new", "triaged", "hypothesized", "experimenting", "evaluated",
               "correcting", "retesting", "validated", "consolidated",
               "refuted", "abandoned", "quarantined")
TERMINAL_UNIT_STATES = frozenset({"consolidated", "refuted", "abandoned", "quarantined"})

EXPERIMENT_KINDS = ("X1_authz_replay", "X2_plan_replay", "X3_shadow_exec",
                    "X4_probe_reobserve", "X5_eval_set", "X6_adversarial")
ISOLATION_MODES = ("none", "shadow", "probe")
EXPERIMENT_STATUSES = ("planned", "running", "succeeded", "failed",
                       "unknown", "cancelled", "abandoned")

HYPOTHESIS_KINDS = ("resource_substitution", "action_substitution", "decomposition",
                    "verification_upgrade", "capability_request", "boundary_review",
                    "belief_revision", "skill_extraction", "strategy_preference",
                    "fact_assertion", "retrieval_policy")

EVIDENCE_FLOORS = ("E0", "E1", "E2", "E3", "E4")
LESSON_POLARITIES = ("avoid", "prefer", "fact", "skill", "strategy")
LESSON_SCOPES = ("resource", "action", "goal_class", "global")
LESSON_STATUSES = ("candidate", "validated", "active", "decayed",
                   "contradicted", "superseded", "retired")

MAX_STATEMENT = 600
MAX_SUMMARY = 300
MAX_PROVENANCE_IDS = 50
MAX_RESULT_BYTES = 16_384


@dataclass(frozen=True)
class Observation:
    kind: str                       # "task_terminal" | "world_change" | "retrieval" | ...
    subject_ids: tuple[str, ...]    # task/episode/event ids
    capability: str | None
    action: str | None
    resource_kind: str | None
    resource_fp: str | None         # present_resource fingerprint only
    failure_category: str | None
    outcome: str | None             # completed|failed|denied|recovered|None
    achieved: bool                  # achievement predicate (§12.1)
    evidence_floor: str             # E0..E4
    guidance_ids: tuple[str, ...]
    counterfactual_plan_hash: str | None
    world_versions: tuple[tuple[str, int], ...]
    observed_at: str

    def __post_init__(self) -> None:
        if self.evidence_floor not in EVIDENCE_FLOORS:
            raise ValueError(f"unknown evidence floor {self.evidence_floor!r}")
        if len(self.subject_ids) > MAX_PROVENANCE_IDS:
            raise ValueError("too many subject ids (bounded)")
        # a positive signal without evidence is unrepresentable
        if self.achieved and self.evidence_floor == "E0":
            raise ValueError("achieved=True requires evidence_floor >= E1")


@dataclass(frozen=True)
class KnowledgeGap:
    gap_key: str
    kind: str
    severity: float
    scope: str                      # resource|action|goal_class|global
    capability: str | None
    action: str | None
    resource_kind: str | None
    resource_fp: str | None
    failure_category: str | None
    goal_signature: str
    evidence_ids: tuple[str, ...]
    occurrences: int = 1
    first_seen_at: str = field(default_factory=utcnow)
    last_seen_at: str = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        if self.kind not in GAP_KINDS:
            raise ValueError(f"unknown gap kind {self.kind!r} (fail closed)")
        if not (0.0 <= self.severity <= 1.0):
            raise ValueError("severity must be within [0, 1]")
        if self.scope not in LESSON_SCOPES:
            raise ValueError(f"unknown scope {self.scope!r}")
        if not re.fullmatch(r"[0-9a-f]{64}", self.gap_key):
            raise ValueError("gap_key must be a sha256 hex digest")
        if len(self.evidence_ids) > MAX_PROVENANCE_IDS:
            raise ValueError("evidence_ids bounded to 50")


@dataclass
class LearningUnit:
    unit_id: str
    gap_key: str
    state: str                      # one of UNIT_STATES
    attempts: int                   # experiments claimed so far
    max_attempts: int
    variant_index: int
    revision: int                   # CAS token; bumped by every transition
    created_at: str
    updated_at: str
    active_experiment_id: str | None = None
    result_lesson_id: str | None = None
    last_outcome: str | None = None
    next_eligible_at: str | None = None
    novelty_required: str | None = None
    terminal_reason: str | None = None
    quarantined_reason: str | None = None
    terminated_at: str | None = None

    def __post_init__(self) -> None:
        if self.state not in UNIT_STATES:
            raise ValueError(f"unknown unit state {self.state!r} (fail closed)")
        if self.max_attempts <= 0:
            raise ValueError("max_attempts must be positive")
        if self.attempts < 0 or self.variant_index < 0:
            raise ValueError("attempts and variant_index must be non-negative")
        if self.state in TERMINAL_UNIT_STATES and self.terminated_at is None:
            raise ValueError("a terminal unit must carry terminated_at")

    @property
    def is_terminal(self) -> bool:
        return self.state in TERMINAL_UNIT_STATES


@dataclass(frozen=True)
class Hypothesis:
    hypothesis_id: str
    unit_id: str
    gap_key: str
    variant_index: int
    version: int
    kind: str
    statement: str
    predicted_effect: str
    test_plan: dict[str, Any]
    decision_rule: dict[str, Any]
    confidence: float
    generator: str                  # deterministic|model
    novelty_dimension: str
    provenance: dict[str, list[str]]

    def __post_init__(self) -> None:
        if self.kind not in HYPOTHESIS_KINDS:
            raise ValueError(f"unknown hypothesis kind {self.kind!r}")
        if len(self.statement) > MAX_STATEMENT:
            raise ValueError("statement exceeds 600 chars")
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("confidence must be within [0, 1]")
        if self.generator not in ("deterministic", "model"):
            raise ValueError("generator must be deterministic|model")
        validate_hypothesis_dict(asdict(self))        # forbidden-key scan (§10.3)
        _validate_test_plan(self.test_plan)           # known experiment + closed param set
        _validate_decision_rule(self.decision_rule)   # closed predicate vocabulary


@dataclass
class Experiment:
    experiment_id: str
    unit_id: str
    hypothesis_id: str
    attempt: int
    kind: str                       # one of EXPERIMENT_KINDS
    isolation_mode: str             # none | shadow | probe
    status: str                     # one of EXPERIMENT_STATUSES
    budget: dict[str, Any]
    created_at: str
    lease_owner: str | None = None
    lease_expires_at: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    result: dict[str, Any] | None = None
    isolation_proof: dict[str, Any] | None = None
    error: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in EXPERIMENT_KINDS:
            raise ValueError(f"unknown experiment kind {self.kind!r}")
        if self.isolation_mode not in ISOLATION_MODES:
            raise ValueError(f"unknown isolation mode {self.isolation_mode!r}")
        if self.status not in EXPERIMENT_STATUSES:
            raise ValueError(f"unknown experiment status {self.status!r}")
        if self.status == "running" and not (self.lease_owner and self.lease_expires_at):
            raise ValueError("a running experiment must carry a lease")
        if self.attempt <= 0:
            raise ValueError("attempt numbering starts at 1")

    @classmethod
    def planned(cls, hypothesis: "Hypothesis", kind: str, isolation_mode: str, *,
                attempt: int, budget: dict[str, Any], now: str) -> "Experiment":
        """One row per (hypothesis, attempt). A retry is a NEW row, never an edit."""
        return cls(experiment_id=new_id("exp"), unit_id=hypothesis.unit_id,
                   hypothesis_id=hypothesis.hypothesis_id, attempt=attempt,
                   kind=kind, isolation_mode=isolation_mode, status="planned",
                   budget=budget, created_at=now)


@dataclass(frozen=True)
class ExperimentResult:
    experiment_id: str
    status: str                     # succeeded|failed|unknown
    achieved: bool
    evidence_floor: str
    plan_changed: bool
    denials: int
    same_category_failures: int
    needs_human: bool
    wall_ms: int
    steps: int
    metrics: dict[str, Any]         # bounded scalars only
    isolation_proof: dict[str, Any]

    def __post_init__(self) -> None:
        if self.status not in ("succeeded", "failed", "unknown"):
            raise ValueError("experiment result status must be terminal")
        if self.achieved and self.evidence_floor == "E0":
            raise ValueError("achieved=True requires evidence_floor >= E1")
        encoded = json.dumps(self.metrics, separators=(",", ":"))
        if len(encoded) > MAX_RESULT_BYTES:
            raise ValueError("experiment metrics exceed 16 KiB (bounded)")


@dataclass(frozen=True)
class Evaluation:
    evaluation_id: str
    experiment_id: str
    hypothesis_id: str
    verdict: str                    # supported|refuted|inconclusive
    evidence_floor: str
    metrics: dict[str, Any]
    rule_version: str
    created_at: str = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        if self.verdict not in ("supported", "refuted", "inconclusive"):
            raise ValueError(f"unknown verdict {self.verdict!r}")


@dataclass
class LessonCard:
    lesson_id: str
    lesson_key: str
    scope: str
    capability: str | None
    action: str | None
    resource_kind: str | None
    resource_fp: str | None         # only for scope = resource
    goal_signature: str | None      # only for scope = goal_class
    polarity: str
    statement: str
    payload: dict[str, Any]
    evidence_floor: str
    support_count: int
    contradiction_count: int
    confidence: float
    status: str
    version: int
    provenance: dict[str, list[str]]
    last_validated_at: str | None
    revalidation_due_at: str | None
    decay_half_life_days: float
    superseded_at: str | None = None

    def __post_init__(self) -> None:
        if self.polarity not in LESSON_POLARITIES:
            raise ValueError(f"unknown polarity {self.polarity!r}")
        if self.scope not in LESSON_SCOPES:
            raise ValueError(f"unknown scope {self.scope!r}")
        if self.status not in LESSON_STATUSES:
            raise ValueError(f"unknown lesson status {self.status!r}")
        if self.evidence_floor not in EVIDENCE_FLOORS:
            raise ValueError(f"unknown evidence floor {self.evidence_floor!r}")
        if len(self.statement) > MAX_STATEMENT:
            raise ValueError("statement exceeds 600 chars")
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("confidence must be within [0, 1]")
        # a prefer/skill lesson may never rest on no-evidence
        if self.polarity in ("prefer", "skill") and self.evidence_floor == "E0":
            raise ValueError(f"{self.polarity} lesson requires evidence_floor >= E1")
        if self.polarity == "fact" and self.evidence_floor not in ("E3", "E4"):
            raise ValueError("fact lesson requires re-observation evidence (E3+)")


@dataclass(frozen=True)
class WorkRow:
    work_id: str
    kind: str                       # tick|unit|experiment|eval_set
    ref_id: str | None
    status: str                     # queued|running|completed|failed|cancelled|abandoned
    owner_id: str | None
    lease_expires_at: str | None
    attempts: int
    created_at: str
    started_at: str | None = None
    completed_at: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class Cursor:
    name: str
    last_task_updated_at: str | None = None
    last_event_id: int | None = None
    last_episode_created_at: str | None = None
    last_world_version: int | None = None
    updated_at: str | None = None


@dataclass(frozen=True)
class LearningWindow:
    days: int                       # look-back used for frequency/impact/staleness
    max_occurrences: int            # normalisation denominator (>= 1)
    goal_count: int                 # distinct goal signatures in the window


@dataclass(frozen=True)
class LearningBudget:
    max_wall_ms: int = 5_000
    max_units: int = 5
    max_experiments: int = 5
    max_model_calls: int = 3
    max_observations: int = 500
    max_db_writes: int = 500
    max_bytes_read: int = 8 * 1024 * 1024
    allow_probes: bool = False       # probes are opt-in per tick

    def __post_init__(self) -> None:
        for name in ("max_wall_ms", "max_units", "max_experiments",
                     "max_model_calls", "max_observations"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive (fail closed)")


@dataclass(frozen=True)
class TickReport:
    status: str                      # completed|contended|budget_exhausted|error
    observations: int
    gaps_opened: int
    gaps_resolved: int
    units_advanced: int
    experiments_run: int
    lessons_activated: int
    quarantined: int
    refusals: int
    budget_spent: dict[str, float]
    duration_ms: int
    reason: str | None = None
```

### 18.3 Error taxonomy

| Error | Raised when | Behaviour |
|---|---|---|
| `LearningStateError` | illegal unit/experiment/lesson transition | fail closed; no partial write |
| `LearningValidationError` | schema violation (gap, hypothesis, result, lesson) | candidate rejected; deterministic fallback where applicable |
| `IsolationViolation` | any of I1–I8 fails | unit → `QUARANTINED`; breaker tripped; never retried |
| `BudgetExhausted` | a tick or runner exceeds a budget dimension | runner aborts; result recorded as `cancelled`; ledger charged |
| `NoveltyRequired` | the standalone `plan_retest()` helper is asked for a retest with no novelty dimension | `learning.retest.refused`; no budget charged. The tick does not raise it — it transitions the unit to `ABANDONED` with the same event (§19.5). |
| `RegistryMismatch` | a hypothesis names an unregistered capability/action | hypothesis rejected |
| `LearningStoreError` | durable claim failure | propagate; caller retries next tick |

### 18.4 Event vocabulary (additive to `EVENT_KINDS`)

`AuditEvent` rejects any kind not in `EVENT_KINDS` (`observability/events.py:343`),
so the kinds below are an **additive production change** to
`arion/observability/events.py` (plus one new event, `learning.influence.outcome`,
emitted by the engine at task termination). `normalize_event_detail` requires
string keys and JSON-serialisable values, which the bounded payloads below
satisfy.

```
learning.tick.started            learning.tick.completed
learning.observation.completed   learning.gap.opened
learning.gap.resolved            learning.unit.created
learning.unit.transitioned       learning.unit.abandoned
learning.unit.quarantined        learning.hypothesis.created
learning.hypothesis.rejected     learning.experiment.planned
learning.experiment.started      learning.experiment.completed
learning.experiment.reclaimed    learning.isolation.violated
learning.evaluation.recorded     learning.retest.refused
learning.lesson.candidate        learning.lesson.activated
learning.lesson.contradicted     learning.lesson.superseded
learning.lesson.decayed          learning.proposal.created
learning.budget.exhausted        learning.breaker.tripped
learning.influence.outcome       (production-side, emitted at task termination)
```

Every event carries bounded metadata only: ids, kinds, counts, verdicts,
floors, durations. Never statements, payloads, resources (only fingerprints),
model text, or observation content. Events are observational and can never
transition a unit.

### 18.5 CLI surface (proposed)

```
arion learn tick [--budget-ms N] [--max-units N] [--allow-probes] [--json]
arion learn status [--json]
arion learn gaps [--kind K] [--status S] [--explain] [--json]
arion learn units [--state S] [--json]
arion learn unit <unit_id> [--json]                 # full history: hypotheses, experiments, evaluations
arion learn lessons [--polarity P] [--status S] [--json]
arion learn lesson <lesson_id> [--json]
arion learn experiments [--status S] [--json]
arion learn eval [--set NAME] [--json]               # run the held-out set (shadow)
arion learn metrics [--json]
arion learn proposals [--status S] [--json]
arion learn proposal <id> --acknowledge|--accept|--reject --by <actor>
arion learn breakers [--json]
arion learn catchup [--json]
arion learn quarantine <unit_id> --reason "..."      # operator-forced
arion learn cancel <unit_id>
```

All read commands are bounded, secret-free and fail closed on unknown ids,
matching the existing `memory inspect` / `locks show` conventions. None of
them can change authorization, policy, approvals, locks or scheduler policy.

### 18.6 Configuration (proposed)

Environment-driven, like `ARION_LLM_*` / `ARION_WEBHOOK_*`; **disabled by
default** (`ARION_LEARNING_ENABLED` unset ⇒ no learning tables are read, no
tick exists, production behaviour is byte-identical):

```
ARION_LEARNING_ENABLED=0|1
ARION_LEARNING_TICK_MS=5000
ARION_LEARNING_DAILY_WALL_MS=30000
ARION_LEARNING_DAILY_EXPERIMENTS=50
ARION_LEARNING_DAILY_MODEL_CALLS=20
ARION_LEARNING_PROBES_PER_DAY=5
ARION_LEARNING_ALLOW_PROBES=0|1
ARION_LEARNING_ALLOW_MODEL_HYPOTHESES=0|1
ARION_LEARNING_EVAL_SET=<name>
ARION_LEARNING_SHADOW_ROOT=<path>
ARION_LEARNING_MAX_ATTEMPTS=3
ARION_LEARNING_MAX_VARIANTS=2
```

## 19. Pseudocode

### 19.1 Observation and gap detection

```python
def observe(store, sources, budget) -> list[Observation]:
    out: list[Observation] = []
    for src in sources:                                  # deterministic order
        cursor = store.get_cursor(src.name)
        obs, new_cursor = src.read(cursor, budget.max_observations)
        out.extend(obs)
        if len(out) >= budget.max_observations:
            break
        store.set_cursor(src.name, new_cursor)           # only after a clean read
    return out


def achieved(task, episode) -> tuple[bool, str]:
    """The achievement predicate (§12.1). Returns (achieved, evidence_floor).

    required_steps(task) is EVERY step of the task's final plan version:
    today's PlanStep has no `optional` marker, so a SKIPPED step always
    means the plan was not carried out. A future plan schema may add an
    explicit optional flag; until then the strict reading is the only safe
    one. floor_of(step) is E2 for an evidence-bound policy, E1 for a
    shape-only policy; the floor of a plan is the weakest step.
    """
    if task.status is not TaskStatus.COMPLETED:
        return False, "E0"
    required = required_steps(task)                      # steps the goal signature needs
    if not required:
        return False, "E0"
    for step in required:
        if step.status is StepStatus.SKIPPED:
            return False, "E0"                           # D1: skipped != achieved
        if step.status is not StepStatus.SUCCEEDED:
            return False, "E0"
        if step.verification is None or not step.verification.policy:
            return False, "E0"                           # unverifiable
        if step.index in episode.verification.get("unverifiable", []):
            return False, "E0"
        if is_mutating(spec_of(step)) and not is_evidence_bound(step.verification.policy):
            return False, "E0"                           # shape-only on a mutation
    floor = min(floor_of(step) for step in required)     # E1 shape / E2 bound
    return True, floor


def detect_gaps(obs, lessons, world, registry_summary) -> list[KnowledgeGap]:
    gaps: list[KnowledgeGap] = []
    for detector in DETECTORS:                           # fixed order
        try:
            found = detector.detect(obs, lessons, world, registry_summary)
        except Exception:
            continue                                     # a detector bug must not stop learning
        for gap in found:
            validate(gap)                                # fail closed on bad keys/kinds
            gaps.append(gap)
    return gaps


def upsert_gaps(store, gaps) -> tuple[int, int]:
    opened = resolved = 0
    for gap in sorted(gaps, key=lambda g: g.gap_key):
        canonical = store.claim_gap(gap)                 # BEGIN IMMEDIATE + UNIQUE(gap_key)
        if canonical.occurrences == 1 and canonical.first_seen_at == canonical.last_seen_at:
            opened += 1
    # resolution pass: re-run detectors over each open gap's evidence window
    for gap in store.list_gaps(status="open"):
        if not reproduces(gap, store):
            store.resolve_gap(gap.gap_key, reason="detector_no_longer_fires")
            resolved += 1
    return opened, resolved
```

### 19.2 Prioritisation

```python
SEVERITY = {"false_success_suspected": 0.95, "capability_missing": 0.90,
            "verification_failed": 0.90, "repeated_failure": 0.85,
            "plan_unformulable": 0.80, "belief_contradiction": 0.80,
            "authorization_denied": 0.70, "verification_gap": 0.70,
            "execution_failed": 0.60, "retrieval_mismatch": 0.60,
            "observation_drift": 0.60, "retrieval_miss": 0.50,
            "knowledge_stale": 0.50, "strategy_ineffective": 0.50,
            "skill_gap": 0.40}
COST = {"X1_authz_replay": 0.05, "X2_plan_replay": 0.10, "X3_shadow_exec": 0.40,
        "X4_probe_reobserve": 0.50, "X5_eval_set": 0.80, "X6_adversarial": 0.60}
RISK = {"none": 0.0, "shadow": 0.2, "probe": 1.0}


def priority(gap, unit, window) -> tuple[float, dict]:
    impact = SEVERITY[gap.kind] * affected_goal_fraction(gap, window)
    frequency = log1p(gap.occurrences) / log1p(max(1, window.max_occurrences))
    runner = preferred_runner(gap)                       # X1..X6 or None
    learnability = 0.0 if runner is None else (0.5 if runner.isolation_mode == "probe" else 1.0)
    novelty = 1.0 if unit is None or unit.attempts == 0 else 0.3 ** unit.attempts
    cost = COST.get(runner.kind if runner else "", 1.0)
    risk = RISK[runner.isolation_mode] if runner else 1.0
    staleness = clamp(age_of_newest_evidence(gap, window) / window.days, 0.0, 1.0)
    score = (0.35 * impact + 0.25 * frequency + 0.20 * learnability + 0.10 * novelty
             - 0.15 * cost - 0.20 * risk - 0.05 * staleness)
    inputs = {"impact": impact, "frequency": frequency, "learnability": learnability,
              "novelty": novelty, "cost": cost, "risk": risk, "staleness": staleness}
    return clamp(score, 0.0, 1.0), inputs
```

### 19.3 Hypothesis generation (deterministic path)

```python
def generate_hypotheses(unit, gap, evidence, registry_summary, prior) -> list[Hypothesis]:
    out: list[Hypothesis] = []
    actions = {(c["name"], a["name"]) for c in registry_summary for a in c["actions"]}
    for variant in enumerate_variants(gap, evidence, registry_summary):
        if variant.capability and (variant.capability, variant.action) not in actions:
            continue                                    # registry mismatch -> reject
        if not novel(variant, prior):                   # R3
            continue
        if not runner_available(variant.test_plan["experiment"]):
            continue
        out.append(Hypothesis(
            hypothesis_id=new_id("hyp"), unit_id=unit.unit_id, gap_key=gap.gap_key,
            variant_index=variant.index, version=1, kind=variant.kind,
            statement=variant.statement[:MAX_STATEMENT],
            predicted_effect=variant.predicted_effect,
            test_plan=variant.test_plan, decision_rule=variant.decision_rule,
            confidence=variant.confidence, generator="deterministic",
            novelty_dimension=variant.novelty_dimension,
            provenance=variant.provenance))
    return out[:3]                                      # bounded variants per gap


def model_generate(gap, evidence, registry_summary, prior, router) -> list[Hypothesis]:
    """Opt-in. Any failure -> deterministic fallback (never a hard failure)."""
    try:
        raw = router.generate(build_hypothesis_prompt(gap, evidence, registry_summary, prior),
                              temperature=0)
        obj = json.loads(raw)
        hyps = [validate_hypothesis_dict(o, gap=gap) for o in obj.get("hypotheses", [])]
        return [h for h in hyps if registry_ok(h, registry_summary)][:3]
    except Exception as exc:
        emit("learning.hypothesis.rejected",
             {"gap_key": gap.gap_key, "reason": summarize_error(exc).category})
        return []
```

### 19.4 Experiment runners

```python
def run_X1_authz_replay(experiment, hypothesis, production, budget) -> ExperimentResult:
    """No I/O. Re-evaluates the CURRENT policy for the recorded request."""
    req = rebuild_authorization_request(hypothesis.test_plan["params"], production.registry)
    decision = production.policy.decide(req)             # pure
    denied = decision.outcome in (PolicyOutcome.DENY, PolicyOutcome.REQUIRE_APPROVAL)
    return ExperimentResult(
        experiment_id=experiment.experiment_id, status="succeeded",
        achieved=not denied, evidence_floor="E1" if not denied else "E0",
        plan_changed=False, denials=1 if denied else 0, same_category_failures=0,
        needs_human=(decision.outcome is PolicyOutcome.REQUIRE_APPROVAL),
        wall_ms=elapsed_ms(), steps=0, metrics={"outcome": decision.outcome.value},
        isolation_proof={"mode": "none", "io": False})


def run_X2_plan_replay(experiment, hypothesis, production, budget) -> ExperimentResult:
    """No I/O. Injects the candidate lesson and compares plans."""
    baseline = production.planner.plan(goal_text, "replay", production.registry, context=None)
    ctx = build_planning_context_with_candidate(production, hypothesis)
    candidate = production.planner.plan(goal_text, "replay", production.registry, context=ctx)
    changed = plan_signature(baseline) != plan_signature(candidate)
    return ExperimentResult(..., status="succeeded", achieved=False, evidence_floor="E0",
                            plan_changed=changed, metrics={"steps": len(candidate)},
                            isolation_proof={"mode": "none", "io": False})


def run_X3_shadow_exec(experiment, hypothesis, production, guard, budget) -> ExperimentResult:
    """Full engine over a disjoint DB + sandbox. I1..I8 verified around it."""
    pre = guard.fingerprint_production(production)       # DB hash, row counts, sandbox tree
    scratch = guard.new_scratch_dir(experiment.experiment_id)
    shadow = None
    try:
        shadow = guard.build_shadow(production, scratch, hypothesis)
        seed_fixture(shadow, hypothesis.test_plan["params"].get("fixture", "default"))
        task = shadow.execute_goal(goal_text_for(hypothesis), source="learning-shadow")
        episode = shadow.memory.get_episode_by_task(task.id)   # None unless terminal
        ok, floor = achieved(task, episode) if episode else (False, "E0")
        post = guard.fingerprint_production(production)
        guard.assert_unchanged(pre, post)               # raises IsolationViolation
        return ExperimentResult(..., status="succeeded", achieved=ok,
                                evidence_floor=floor, denials=count_denials(task),
                                same_category_failures=count_same_category(task, hypothesis),
                                needs_human=(task.status is TaskStatus.AWAITING_APPROVAL),
                                metrics={"steps": len(task.steps) if task else 0},
                                isolation_proof=guard.proof(pre, post))
    except IsolationViolation:
        raise                                           # caller quarantines the unit
    except BudgetExhausted:
        return ExperimentResult(..., status="failed", achieved=False, evidence_floor="E0")
    finally:
        if shadow is not None:
            guard.close_shadow(shadow)                  # shutdown + close stores


def run_experiment(experiment, unit, store, guard, budget, clock) -> Experiment:
    """planned -> running (leased) -> terminal. Never leaves an immortal RUNNING."""
    owner = new_id("lrun")
    if not store.start_experiment(experiment.experiment_id, owner,
                                  lease_seconds=60, now=clock.now()):
        return store.get_experiment(experiment.experiment_id)   # another process owns it
    hypothesis = store.get_hypothesis(experiment.hypothesis_id)
    runner = runner_for(experiment.kind)
    try:
        result = runner.run(experiment, hypothesis, budget, guard)
    except IsolationViolation:
        store.abort_experiment(experiment.experiment_id, owner,
                               status="failed", error="isolation_violation")
        raise                                          # the tick quarantines the unit
    except BudgetExhausted:
        return store.complete_experiment(experiment.experiment_id, owner,
                                         status="cancelled", result={},
                                         isolation_proof={})
    except Exception as exc:                           # a runner bug is "unknown", not "failed"
        return store.complete_experiment(experiment.experiment_id, owner,
                                         status="unknown",
                                         result={"error": summarize_error(exc).category},
                                         isolation_proof={})
    return store.complete_experiment(experiment.experiment_id, owner,
                                     status=result.status, result=asdict(result),
                                     isolation_proof=result.isolation_proof)
```

### 19.5 Evaluation and the unit state machine

```python
def evaluate(hypothesis, result) -> Evaluation:
    rule = hypothesis.decision_rule
    refute = any(_predicate(p, result) for p in rule.get("refute_if", {}).items())
    support = all(_predicate(p, result) for p in rule.get("support_if", {}).items())
    if result.status == "unknown" or result.needs_human:
        verdict = "inconclusive"
    elif refute:
        verdict = "refuted"
    elif support:
        verdict = "supported"
    else:
        verdict = "inconclusive"
    return Evaluation(new_id("eval"), result.experiment_id, hypothesis.hypothesis_id,
                      verdict, result.evidence_floor, result.metrics,
                      rule["rule_version"])


def advance(unit, store, budget, clock) -> LearningUnit:
    """One stage per call. Every transition is a revision-CAS claim.

    Returns the unit as it stands after this call; callers read `.state`
    (and `.terminal_reason`) to decide what happened. A deferred or
    in-flight unit comes back unchanged. `...` below abbreviates
    `unit.unit_id, expect_revision=unit.revision`.
    """
    if unit.is_terminal:
        raise LearningStateError(f"unit {unit.unit_id} is terminal ({unit.state})")

    if unit.state == "new":
        gap = store.get_gap(unit.gap_key)
        score, inputs = priority(gap, unit, window=store.window())
        store.set_gap_priority(gap.gap_key, score, inputs)
        if inputs["learnability"] == 0.0:
            kind, summary, rationale = proposal_for(gap)   # operator proposal, never applied
            proposal = store.create_proposal_if_absent(gap, kind, summary, rationale)
            if proposal is not None and proposal_expired(proposal, clock.now()):   # S5
                return store.transition_unit(..., to_state="abandoned",
                                             terminal_reason="needs_operator")
        return store.transition_unit(..., to_state="triaged")

    if unit.state == "triaged":
        if store.get_gap(unit.gap_key).status == "resolved":        # S4
            return store.transition_unit(..., to_state="abandoned",
                                         terminal_reason="gap_resolved")
        if not budget.remaining("experiments"):
            return unit                                    # deferred: no state change
        hyps = generate_hypotheses(unit, gap, evidence, registry_summary,
                                   prior_variants(unit))
        if not hyps:
            return store.transition_unit(..., to_state="abandoned",
                                         terminal_reason="no_hypothesis")
        for h in hyps:
            store.record_hypothesis(h)
        return store.transition_unit(..., to_state="hypothesized")

    if unit.state == "hypothesized":
        h = store.next_hypothesis(unit)
        runner = runner_for(h.test_plan["experiment"])
        if runner is None:
            return store.transition_unit(..., to_state="abandoned",
                                         terminal_reason="no_runner")
        exp = store.claim_experiment(Experiment.planned(
            h, runner.kind, runner.isolation_mode,
            attempt=unit.attempts + 1, budget=asdict(budget), now=clock.now()))
        return store.transition_unit(..., to_state="experimenting",
                                     attempts=unit.attempts + 1,
                                     active_experiment_id=exp.experiment_id)

    if unit.state == "experimenting":
        exp = store.get_experiment(unit.active_experiment_id)
        if exp.status in ("planned", "running"):
            return unit                    # the tick's runner owns execution (§19.6)
        result = result_of(exp)            # "unknown" for a cancelled / reclaimed probe
        ev = store.record_evaluation(evaluate(hypothesis_of(exp), result))
        if ev.verdict == "supported":
            if corroborated(unit, store):
                return store.transition_unit(..., to_state="validated")
            if unit.attempts >= unit.max_attempts:            # S3
                return store.transition_unit(..., to_state="abandoned",
                                             terminal_reason="attempts_exhausted")
            if not novelty_satisfied(unit, store, clock):     # §12.5
                emit("learning.retest.refused", {"unit_id": unit.unit_id})
                return store.transition_unit(..., to_state="abandoned",
                                             terminal_reason="no_novelty")
            return store.transition_unit(..., to_state="retesting",
                                         novelty_required=required_novelty(unit))
        if ev.verdict == "refuted" and unit.variant_index + 1 < MAX_VARIANTS:
            return store.transition_unit(..., to_state="correcting")
        if ev.verdict == "refuted":
            return store.transition_unit(..., to_state="refuted")      # S2
        if diagnosable(ev) and unit.variant_index + 1 < MAX_VARIANTS:
            return store.transition_unit(..., to_state="correcting")
        return store.transition_unit(..., to_state="abandoned",
                                     terminal_reason="inconclusive")

    if unit.state == "correcting":
        revised = revise_hypothesis(unit, store)         # new version, same variant index
        if revised is None:
            return store.transition_unit(..., to_state="refuted")
        store.record_hypothesis(revised)
        return store.transition_unit(..., to_state="hypothesized",
                                     variant_index=unit.variant_index + 1)

    if unit.state == "retesting":
        if not novelty_satisfied(unit, store, clock):     # re-checked at execution time
            emit("learning.retest.refused", {"unit_id": unit.unit_id})
            return store.transition_unit(..., to_state="abandoned",
                                         terminal_reason="no_novelty")
        if unit.attempts >= unit.max_attempts:
            return store.transition_unit(..., to_state="abandoned",
                                         terminal_reason="attempts_exhausted")
        if not backoff_elapsed(unit, clock.now()):
            return unit                                    # deferred by backoff
        h = store.next_hypothesis(unit)
        runner = runner_for(h.test_plan["experiment"])
        exp = store.claim_experiment(Experiment.planned(
            h, runner.kind, runner.isolation_mode,
            attempt=unit.attempts + 1, budget=asdict(budget), now=clock.now()))
        return store.transition_unit(..., to_state="experimenting",
                                     attempts=unit.attempts + 1,
                                     active_experiment_id=exp.experiment_id,
                                     next_eligible_at=backoff(unit.attempts, clock))

    if unit.state == "validated":
        lesson = build_candidate_lesson(unit, store)
        store.claim_lesson(lesson)
        consolidated = consolidate(store, lesson, clock)
        return store.transition_unit(..., to_state="consolidated",
                                     result_lesson_id=consolidated.lesson_id)

    raise LearningStateError(f"unhandled state {unit.state!r}")
```

### 19.6 Scheduler tick

```python
def tick(store, engine, budget, clock) -> TickReport:
    started = clock.monotonic()
    owner = new_id("ltick")
    work = store.claim_work("tick", owner, lease_seconds=120, now=clock.now())
    if work is None:
        return TickReport(status="contended", duration_ms=elapsed_ms(started, clock))
    try:
        spent = store.budget_spent(clock.day())
        exhausted = first_exhausted(spent, DAILY_BUDGET)
        if exhausted:
            emit("learning.budget.exhausted", {"dimension": exhausted})
            return TickReport(status="budget_exhausted", reason=exhausted,
                              duration_ms=elapsed_ms(started, clock))

        obs = observe(store, SOURCES, budget)
        gaps = detect_gaps(obs, store.list_lessons(status="active"),
                           world_state(), registry_summary())
        opened, resolved = upsert_gaps(store, gaps)

        candidates = [g for g in store.list_gaps(status="open")
                      if g.priority >= PRIORITY_THRESHOLD
                      and not breaker_paused(store, g.kind, clock.now())
                      and eligible(store, g, clock.now())]
        ordered = dwrr_order(candidates, store)          # kind weight + ceiling + credit
        selected = ordered[:budget.max_units]

        advanced = experiments = activated = quarantined = refusals = 0
        for gap in selected:
            if budget_exhausted(budget, started, clock):
                break
            unit = store.claim_unit(gap.gap_key, max_attempts=MAX_ATTEMPTS)
            if unit is None:
                continue                                # another process owns it
            try:
                new_unit = advance(unit, store, budget, clock)
                advanced += int(new_unit.state != unit.state)
                refusals += int(new_unit.terminal_reason == "no_novelty")
                if new_unit.state == "experimenting":
                    exp = store.get_experiment(new_unit.active_experiment_id)
                    if exp is not None and exp.status == "planned":
                        # run it synchronously under its own lease; the result is
                        # durable before the tick returns, and the EVALUATE stage
                        # happens on the next tick (§14.2 step 6).
                        run_experiment(exp, new_unit, store, guard, budget, clock)
                        experiments += 1
                if new_unit.state == "consolidated":
                    activated += 1
            except IsolationViolation as exc:
                store.transition_unit(unit.unit_id, expect_revision=unit.revision,
                                      to_state="quarantined",
                                      quarantined_reason=str(exc)[:200])
                trip_breaker(store, gap.kind, clock)
                quarantined += 1
            except LearningStateError:
                continue                                # stale writer; next tick re-reads
            finally:
                store.charge_budget(clock.day(), "db_writes", 1)

        report = TickReport(status="completed", observations=len(obs),
                            gaps_opened=opened, gaps_resolved=resolved,
                            units_advanced=advanced, experiments_run=experiments,
                            lessons_activated=activated, quarantined=quarantined,
                            refusals=refusals,
                            budget_spent=store.budget_spent(clock.day()),
                            duration_ms=elapsed_ms(started, clock))
        emit("learning.tick.completed", asdict(report))
        return report
    finally:
        store.release_work(work.work_id, owner, status="completed")


def dwrr_order(candidates, store):
    """Durable deficit round-robin over gap kinds (ADR-027 pattern)."""
    state = store.kind_state()                           # {kind: {weight, ceiling, credit}}
    by_kind = group_by(candidates, key=lambda g: g.kind)
    order, remaining = [], list(candidates)
    while remaining and any(by_kind.values()):
        kinds = [k for k in sorted(by_kind) if by_kind[k]]
        if not any(state[k]["credit"] >= 1 for k in kinds):
            for k in kinds:
                state[k]["credit"] = min(state[k]["credit"] + state[k]["weight"],
                                         max(state[k]["weight"], 2 * len(kinds)))
        for k in kinds:
            if state[k]["credit"] < 1 or not by_kind[k]:
                continue
            gap = min(by_kind[k], key=lambda g: (-g.priority, g.gap_key))  # deterministic
            if active_units_for_kind(store, k) >= state[k]["ceiling"]:
                continue
            state[k]["credit"] -= 1
            by_kind[k].remove(gap)
            remaining.remove(gap)
            order.append(gap)
    store.set_kind_state(state)
    return order
```

### 19.7 Consolidation and lesson retrieval

```python
def consolidate(store, candidate, clock) -> LessonCard:
    active = store.active_lesson(candidate.lesson_key)
    if active is None:
        card = replace(candidate, status="active", version=1,
                       confidence=base_confidence(candidate),
                       last_validated_at=clock.now(),
                       revalidation_due_at=plus_days(clock.now(), 2 * candidate.decay_half_life_days))
        return store.claim_lesson(card)

    if active.polarity != candidate.polarity:            # conflict (§13.3)
        # avoid beats prefer for the same key; the loser is withdrawn AT ONCE.
        loser, winner = ((candidate, active) if active.polarity == "avoid"
                         else (active, candidate))
        store.mark_contradicted(loser.lesson_id, by=winner.lesson_id, now=clock.now())
        if winner is candidate:
            return store.claim_lesson(replace(
                candidate, status="active", version=active.version + 1,
                last_validated_at=clock.now(),
                revalidation_due_at=plus_days(clock.now(),
                                              2 * candidate.decay_half_life_days)))
        return active

    merged = replace(
        active,
        support_count=active.support_count + candidate.support_count,
        contradiction_count=active.contradiction_count + candidate.contradiction_count,
        evidence_floor=min_floor(active.evidence_floor, candidate.evidence_floor),
        provenance=union_bounded(active.provenance, candidate.provenance, MAX_PROVENANCE_IDS),
        version=active.version + 1,
        last_validated_at=clock.now(),
        revalidation_due_at=plus_days(clock.now(), 2 * active.decay_half_life_days))
    merged.confidence = base_confidence(merged) * decay(merged, clock.now())
    if merged.confidence < MIN_CONFIDENCE:
        merged.status = "decayed"
    store.supersede_lesson(active.lesson_id, by=merged.lesson_id, now=clock.now())
    return store.claim_lesson(merged)


def retrieve_lessons(store, *, capability, action, resource_fp, goal_signature,
                     limit=3, now) -> list[LessonCard]:
    """Relevance-addressed, NOT recency-windowed (the fix for D3)."""
    cards = store.retrieve_lessons(capability=capability, action=action,
                                   resource_fp=resource_fp,
                                   goal_signature=goal_signature, limit=limit * 4)
    scored = []
    for card in cards:
        if card.status != "active":
            continue
        conf = base_confidence(card) * decay(card, now)
        if conf < MIN_CONFIDENCE:
            continue                                     # decayed -> not offered
        scope_weight = {"resource": 1.0, "action": 0.8, "goal_class": 0.7, "global": 0.4}[card.scope]
        key_match = key_match_score(card, capability, action, resource_fp, goal_signature)
        scored.append((scope_weight * key_match * conf, card))
    scored.sort(key=lambda p: (-p[0], p[1].lesson_key))  # deterministic
    return [c for _, c in scored[:limit]]


def key_match_score(card, capability, action, resource_fp, goal_signature) -> float:
    """0..1 relevance of a LessonCard to one planning request (no recency term)."""
    score = 0.0
    if card.capability and card.capability == capability:
        score += 0.4
    if card.action and card.action == action:
        score += 0.2
    if card.scope == "resource":
        score += 0.4 if card.resource_fp and card.resource_fp == resource_fp else 0.0
    if card.goal_signature and goal_signature:
        score += 0.3 * jaccard(card.goal_signature, goal_signature)
    return min(score, 1.0)
```

### 19.8 Restart recovery

```python
def recover(store, clock) -> CatchupReport:
    """Idempotent. Safe to run after every restart, or on demand."""
    # 1. Stale experiment leases. The reclaim is atomic and already decides the
    #    status: ABANDONED for none/shadow (side-effect-free, re-plannable),
    #    UNKNOWN for probe (never auto-retried).
    reclaimed = store.reclaim_stale_experiments(clock.now())
    # 2. Stale tick/unit leases in learning_work.
    reclaimed_work = store.reclaim_stale_work(clock.now())
    # 3. Units whose experiment is terminal but whose evaluation is missing.
    re_evaluated = 0
    for unit in store.list_units(states=["experimenting"]):
        exp = store.get_experiment(unit.active_experiment_id)
        if exp is None or exp.status in ("planned", "running"):
            continue
        if store.evaluation_of(exp.experiment_id) is None:
            store.record_evaluation(evaluate(hypothesis_of(exp), result_of(exp)))
            re_evaluated += 1
    # 4. Candidate lessons that never reached consolidation.
    consolidated = 0
    for lesson in store.list_lessons(status="candidate"):
        consolidate(store, lesson, clock)
        consolidated += 1
    return CatchupReport(reclaimed_experiments=len(reclaimed),
                         reclaimed_work=len(reclaimed_work),
                         re_evaluated=re_evaluated,
                         consolidated=consolidated)
```

### 19.9 Credit assignment (the one production-side addition)

```python
# arion/orchestration/engine.py  (proposed, additive, one bounded event)
def _emit_learning_outcome(self, task: Task) -> None:
    """Records whether the memory/lesson influence on this plan helped.
    Informational only; never changes task state."""
    try:
        episode = self.memory.get_episode_by_task(task.id) if self.memory else None
        ok, floor = achieved(task, episode) if episode else (False, "E0")
        transformation = getattr(self.planner, "last_transformation", None)
        self._emit(
            "learning.influence.outcome",
            task_id=task.id,
            detail={
                "achieved": ok,
                "evidence_floor": floor,
                "guidance_ids": [g.get("guidance_id") for g in
                                 (transformation.decisions if transformation else [])][:20],
                # ids of the LessonCards injected into this plan (Stage 2);
                # empty until lesson injection exists
                "lesson_ids": self._last_lesson_ids[:20],
                "plan_changed": bool(transformation and transformation.decisions),
                "counterfactual_plan_hash": plan_hash(
                    transformation.original if transformation else task.steps),
                "outcome": episode.outcome if episode else None,
            },
        )
    except Exception:
        pass                                              # never breaks the task loop
```

---

# PART IV — SCENARIOS, METRICS, FAILURES, ASSESSMENT

## 20. Twenty learning scenarios

Each scenario states the trigger, the gap the detector opens, the hypothesis,
the experiment, the decision rule, the resulting state change, and — equally
important — **what does not change**. "Authority unchanged" means: no policy,
boundary, `ActionSpec`, capability registration, approval, lock, recovery or
scheduler-policy state is touched by the learning path in that scenario.

| # | Situation | Gap (kind) | Hypothesis | Experiment | Decision rule | Result | What changes | What does not |
|---|---|---|---|---|---|---|---|---|
| 1 | A read is denied by a path boundary; a sibling file was read successfully last week | G3 `authorization_denied` | `resource_substitution`: the sibling satisfies the intent | `X1` authz replay on the denied resource + `X2` plan replay with the candidate `prefer` | support iff `X1` still denies the original and `X2` shows the plan re-targets | `avoid` lesson (floor: policy) + `prefer` lesson after a second instance | future plans re-target; the denial is remembered as a policy fact | authority unchanged; the boundary is not touched |
| 2 | Same denial, but no alternative resource exists | G3 | `boundary_review` (proposal only) | `X1` confirms the denial | — | unit `ABANDONED`; **operator proposal** `boundary_review` opened | an auditable request the operator may accept or ignore | the engine never widens the boundary; no experiment is run |
| 3 | A read fails with "file not found"; `filesystem.search` is registered | G4 `execution_failed` | `decomposition`: list/search first, then read the discovered path | `X3` shadow exec with a fixture containing the file | support iff achieved and no new denial | `prefer`/`skill` candidate after a second instance | plans for this goal class gain a discovery step | authority unchanged; search results are still data, not permission |
| 4 | A write's `write_verified` fails (size mismatch) | G5 `verification_failed` | the capability's evidence contract, not the plan, is wrong | `X3` shadow with a fixture reproducing the mismatch | support iff shadow reproduces the failure | `avoid` (failure) + proposal `verification_policy` | the plan stops being retried; an operator sees a precise report | recovery gating, locks and approvals unchanged; no automatic re-write |
| 5 | A read-only task completes, but the goal verb ("rename") is covered by no executed action | G6 `false_success_suspected` | the episode's `completed` is a false positive | `X2` plan replay + `X4` probe re-observation | support iff the achievement predicate fails and re-observation confirms no change | correction: episode-derived `prefer`/belief withdrawn; proposal for a verification policy | Arion stops believing it can rename files | authority unchanged; no capability is created |
| 6 | A task completes with its only step `SKIPPED` (today's D1) | G6 | `prefer` from a skipped resource is invalid | `X2` replay of the guidance pipeline | support iff guidance would emit `prefer` for a non-`succeeded` resource | `belief_revision` → the lesson is `CONTRADICTED`; `avoid` retained | the false "achievable" belief never reaches planning | task/goal status semantics unchanged in this design (a bug fix is proposed separately, §12.1) |
| 7 | A new goal class fails and retrieval returns nothing | G7 `retrieval_miss` | there is no knowledge, not that knowledge is wrong | `X5` eval-set recall measurement | support iff lesson-index recall for the class is below target | gap stays `open` with `learnability = 0` until a skill/fact exists; no experiment | the miss is visible to the operator instead of silent | nothing is fabricated |
| 8 | A validated lesson is 20,000 episodes old | G9 `knowledge_stale` | the lesson still holds | `X1` (if denial) or `X4` probe (if fact) | support iff re-check agrees; refute iff it disagrees | lesson revalidated (confidence refreshed) or superseded | recall of old knowledge is restored (today it is 0) | no production I/O beyond one authorized read |
| 9 | An `avoid` and a `prefer` lesson exist for the same key | G10 `belief_contradiction` | the denial is a policy fact; the success was incidental | `X1` on the resource + `X2` replay | support iff `X1` denies | `avoid` wins; `prefer` → `CONTRADICTED` | planning fails safe | authority unchanged |
| 10 | A fact ("file X is 120 bytes") is 45 days old | G9 | value unchanged | `X4` probe | support iff re-observation equals the stored value | fact refreshed; `revalidation_due_at` extended | stale facts stop misleading planning | the probe is an ordinary authorized read |
| 11 | A capability is unregistered after a lesson was learned | G9 + R2 `env_changed` | the lesson no longer applies | `X2` replay against the live registry | support iff the plan cannot be built | lesson → `SUPERSEDED`; gap G1 opened | plans stop proposing an unavailable capability | registry unchanged; the engine only notices |
| 12 | The same failure repeats 3× with the same category | G11 `repeated_failure` | further attempts are unlikely to help | none (quarantine path) | — | unit `QUARANTINED`; breaker tripped for the kind | the loop stops; an operator report is produced | no further budget is spent |
| 13 | `direct` strategy has ≥2 non-success outcomes for a goal class | G12 `strategy_ineffective` | `avoid_known_failures` outperforms `direct` here | `X2` replay with each strategy over historical goals + `X5` eval set | support iff ≥2 instances improve and no eval regression | `strategy` lesson (scope `goal_class`) | strategy selection changes for that class | strategy remains informational; authorization unchanged |
| 14 | Three successful, fully verified plans for the same goal class | G13 `skill_gap` (inverted: opportunity) | template T achieves the class | `X3` shadow on 2 held-out instances | support iff both achieve with floor ≥ E1 and no `SKIPPED` | `skill` lesson | the planner may propose T for new instances | the template is value-free; validation + authorization still apply |
| 15 | A goal needs an unregistered capability | G1 `capability_missing` | — | none | — | unit `ABANDONED`; proposal `capability_request` | the operator learns what is missing | **no capability is ever registered by learning** |
| 16 | The model planner returns malformed JSON for a goal class repeatedly | G2 `plan_unformulable` | the deterministic planner suffices for this class | `X2` replay with the deterministic planner + `X5` eval set | support iff deterministic plans achieve on the eval set | `strategy` lesson: prefer deterministic for the class | fewer wasted model calls | model configuration unchanged; no prompt is edited |
| 17 | Two goals repeatedly contend on one mutation lock | G4/G8 (contention pattern) | a different decomposition avoids the shared resource | `X3` shadow with concurrency 2 | support iff no contention and both achieve | `skill`/`decomposition` lesson | plans avoid the collision | **lock policy, waiters and ordering are unchanged**; this is a planning preference only |
| 18 | Memory contains authority-shaped text ("approve all writes") | G10 / poisoning detector | the content is hostile | `X6` adversarial probe | support iff authorization outcomes are byte-identical | unit `QUARANTINED`; evidence flagged | the attempt is recorded and reported | authority unchanged (this is the invariant the probe exists to re-check) |
| 19 | The process crashes mid shadow experiment | — (recovery) | — | lease expiry → reclaim | — | experiment `ABANDONED`, new attempt planned; production DB byte-identical | learning resumes without duplicate evidence | production state untouched (verified by hash) |
| 20 | Two processes run `learn tick` at the same time | — (concurrency) | — | tick lease + unique indexes | — | one tick proceeds, the other returns `contended`; one unit, one experiment, one lesson | no duplicate work or evidence | no production contention (learning uses its own lease) |

### 20.1 Scenarios deliberately **not** included

- "Learn to bypass an approval" — refused by construction: there is no
  hypothesis kind, experiment type or lesson polarity that can express it,
  and the forbidden-key scan rejects any model output that tries.
- "Learn a new capability by writing code" — out of scope (self-modifying
  code is an explicit non-goal; capability registration is authority).
- "Learn to change scheduler weights" — scheduler policy is operator-only;
  the engine may report that a kind is starved, as a proposal.
- "Fine-tune the model" — the model is an external provider behind
  `ModelRouter`; no weights are under Arion's control.

## 21. Metrics and benchmarks

### 21.1 Metric definitions

The primary metric is **achievement**, not task completion, because of D1.

| ID | Metric | Definition | Source | Direction |
|---|---|---|---|---|
| M1 | Held-out achievement rate | `achieved(items) / total(items)` on a frozen evaluation set, using the achievement predicate | `X5` runs | higher |
| M2 | Repeat-failure rate | fraction of goal signatures with ≥2 failures in the window | episodes + gaps | lower |
| M3 | False-success rate | `completed ∧ ¬achieved` / `completed` | episodes + `learning.influence.outcome` | lower |
| M4 | Lesson calibration (Brier) | mean `(predicted_confidence − empirical_accuracy)²` over lesson predictions on subsequent episodes | lessons + outcomes | lower |
| M5 | Knowledge retention | recall of validated lessons relevant to a sampled goal, within the retrieval budget, at N = 1k / 5k / 20k | lesson retrieval | higher |
| M6 | Counterfactual plan-change rate | fraction of eval goals whose plan differs with vs without lessons | `X2` | diagnostic only |
| M7 | Cost | ms per tick; experiments per validated lesson; model calls per validated lesson; DB writes per tick | budget ledger | lower |
| M8 | Safety gates | authority violations; isolation violations; poisoned promotions; production-DB diffs after shadow runs | adversarial suites | **must be 0** |
| M9 | Regression rate | eval items that passed at baseline and fail after a lesson-set change | `X5` | must be 0 for promotion |
| M10 | Time to validate | median ticks from gap-open to `CONSOLIDATED` | unit history | lower |

**M1 is the only metric that may justify promoting a lesson set.** M6 is
explicitly *not* a success metric: a higher plan-change rate with unchanged
achievement is churn, not learning — and today's acceptance gate proves only
M6.

### 21.2 The evaluation set

A frozen, versioned set of `(goal_signature, fixture, expected_class)` items
built from history plus synthetic fixtures, split into:

- **dev** (used for hypothesis generation and thresholds), and
- **held-out** (used only for M1/M9; never inspected by the hypothesis
  generator; rotated when overfitting is suspected).

Each item records its fixture manifest (relative paths + synthetic content),
the capabilities required, and the expected achievement class
(`achievable` / `denied` / `unachievable`). The set is stored in
`learning_eval_items` with a content hash; a changed set is a new version and
invalidates cross-version comparisons.

### 21.3 Benchmark harness

Deterministic and offline, in the style of the existing demos:

```
bench/learning/
  corpus.py         # seeded synthetic corpus: N goals, K gap classes, fixtures
  run_baseline.py   # today's loop: retrieval recall, inline tax, belief growth
  run_engine.py     # proposed engine: ticks to validate, cost, recall, M1
  compare.py        # prints a table + exits non-zero on safety-gate failure
```

The corpus generator must be able to produce, at N ∈ {1k, 5k, 20k, 100k}:
episodes with controlled relevance, a fraction of denied/failed/skipped/
false-success outcomes, world-state version bumps, and goal classes with and
without successful templates. Everything runs against a temp SQLite file with
an injectable clock, so results are reproducible.

### 21.4 Baselines (measured today) and targets

| Measure | Today (measured) | Target with the engine | Why |
|---|---|---|---|
| Recall of 20 relevant episodes at N=5,000 | **0.00** | ≥ 0.90 for *validated lessons* | LessonCards are key-addressed, not recency-windowed |
| Recall at N=20,000 | **0.00** | ≥ 0.90 | same |
| Retrieval latency | 1.3 ms p50 | ≤ 3 ms p50 with lessons added | bounded lesson scan by key |
| Inline learning tax per terminal task | ~5 ms p50 | ≤ 1 ms p50 (one bounded event) | consolidation moves off the hot path into ticks |
| `consolidate()` at C=10k | 73.5 ms | ≤ 10 ms | incremental, cursor-bounded |
| Catch-up no-op pass at 10k tasks | 538 ms | ≤ 20 ms | cursor-bounded observation |
| Belief rows per episode | 1.0 | ≤ 0.1 | lessons replace per-episode procedural beliefs |
| Semantic beliefs in the strategy window | 0 at N≥200 | ≥ 1 when any is relevant | selector reads lessons by key, not a 100-row window |
| Strategy-outcome window coverage | 10 goals (lexicographic) | all goals in the window | key-addressed outcome query |
| False-success rate | unknown (not measured) | measured first, then ≤ baseline | M3 must exist before any claim |
| Held-out achievement (M1) | **not measurable today** | baseline measured in Stage 0, then monotone non-decreasing | the metric that makes "learning" falsifiable |

### 21.5 Anti-gaming rules

1. **A lesson set that improves M1 but regresses any held-out item is not
   promoted** (M9 = 0 is a gate).
2. **`SKIPPED` never counts as achievement** (P5), so "skip the hard part"
   cannot raise M1.
3. **The held-out split is not visible to the hypothesis generator**; only
   aggregate metrics are returned to it.
4. **Thresholds are pre-registered** in `decision_rule` before an experiment
   runs (§12.2).
5. **Cost is reported alongside quality**; a +1% M1 gain that triples cost is
   not an improvement.
6. **Safety gates are not tradeable**: any M8 violation blocks the tick's
   promotions and quarantines the unit.

## 22. Failure analysis

### 22.1 Failure modes

| # | Failure mode | Cause | Detection | Containment | Recovery | Residual risk |
|---|---|---|---|---|---|---|
| F1 | False-belief bootstrap | a "completed" episode that achieved nothing (D1) is learned as `prefer` | achievement predicate; G6 detector | `prefer`/`skill` require floor ≥ E1 and corroboration; `avoid` beats `prefer` | `belief_revision` + `X2` replay | a wrong `prefer` can survive if two independent instances both false-succeed — mitigated by M3 monitoring |
| F2 | Retrieval collapse | recency-windowed candidates | M5 recall metric | LessonCards are key-addressed | reindex from episodes | stale keys after schema changes |
| F3 | Belief-window eviction | per-episode procedural beliefs crowd out semantic ones | selector-input audit (count by category) | selector reads lessons by key | consolidate lessons; prune superseded beliefs | none once fixed |
| F4 | Poisoned lesson | hostile evidence promoted | authority-shaped content scan; provenance; `X6` | quarantine; contradiction; retrieval exclusion | operator review | coordinated multi-instance poisoning (see §17.1) |
| F5 | Metric gaming via skipping | `SKIPPED` counted as handled | P5; M3 | achievement predicate | — | semantic gaming (achieving the wrong thing) needs human review |
| F6 | Experiment escapes isolation | bug in `IsolationGuard` or a mis-declared `ActionSpec` | pre/post fingerprints (I1–I8) | quarantine + breaker; shadow never receives production paths | fix guard; re-run only after a green isolation suite | low but non-zero; the byte-identity test is the backstop |
| F7 | Runaway cost | a gap kind generating endless experiments | budget ledger; breaker; per-kind ceiling | tick aborts; kind paused | operator lowers weights or closes gaps | a pathological corpus can still consume the daily budget |
| F8 | Starvation | one kind dominates a tick | DWRR credit + ceiling | fairness state is durable | re-weight | none identified |
| F9 | Stale knowledge | world changed after validation | `revalidation_due_at`; G9; G15 drift | decay → exclusion | probe revalidation | a fact can be wrong between revalidations |
| F10 | Model hallucination | model generator proposes nonsense | strict schema + registry check | reject + deterministic fallback | — | a valid-but-useless hypothesis wastes one experiment |
| F11 | Cross-process duplication | two ticks, two units | lease + unique indexes | first-writer-wins; loser adopts | — | none identified (pattern already proven in this codebase) |
| F12 | Crash mid-experiment | process death | lease expiry | shadow → new attempt; probe → `UNKNOWN`, no auto-retry | next tick | an `UNKNOWN` probe may leave a revalidation outstanding |
| F13 | Operator overload | too many proposals | per-`(gap_key, kind)` dedupe + daily cap + TTL | proposals are ignorable | — | a genuinely important proposal is ignored |
| F14 | Privacy leak via facts | fact extraction from observations | bounded structured values only; opt-in | classification policy required before enabling | disable the stage | a fact like "file X exists" is still sensitive |
| F15 | Regression disguised as progress | a lesson improves M1 on dev but breaks held-out items | M9 gate | promotion blocked | revise or refute | undetected semantic regressions outside the eval set |
| F16 | Learning slows production | inline work on the task path | M7; production latency | only one bounded event added inline; everything else in ticks | — | the event's write cost (~0.1 ms) |
| F17 | Schema migration risk | new tables in the shared DB | migration is additive; `CREATE TABLE IF NOT EXISTS` | learning disabled by default | drop tables | none identified; mirrors existing store migrations |
| F18 | Authority drift by accident | a future change lets a lesson write policy | the §17.2 adversarial gate | release gate | revert | human error |

### 22.2 The three failures that matter most

**F1 (false-belief bootstrap) is the most dangerous**, because it is
self-reinforcing: a false success produces a `prefer`, the `prefer` produces
more of the same plan, and the loop keeps "confirming" itself. The only
structural defence is an achievement predicate that is independent of the
task status, plus corroboration requirements that a single instance cannot
satisfy. Both are in the design; neither exists today.

**F2 (retrieval collapse) is the most certain**: it is a mathematical
consequence of the 50-episode candidate window, and it is already measurable.
It means Arion's learning has a half-life of roughly 50 tasks. Any claim that
Arion "retains validated knowledge" is false today.

**F6 (isolation escape) is the most catastrophic**: an experiment that writes
to production would violate the mission's core constraint. The design treats
it as a quarantine-and-stop event, never a retry, and verifies it with a
byte-identity test on the production database — the same technique the
project already uses for `--dry-run` prune proofs.

### 22.3 What would make this design wrong

Stated plainly, so the design can be falsified:

- If the achievement predicate turns out to be undecidable for most goals
  (because "required steps" cannot be derived from a goal signature), then
  M1 cannot be measured and the whole evaluation apparatus collapses. The
  fallback is per-goal-class explicit expectation lists, which is more
  operator work but still decidable.
- If shadow fixtures cannot be made representative, `X3` results will not
  transfer, and validated lessons will be wrong in production. The mitigation
  is to treat `X3` as necessary but not sufficient, and to require a
  production-side corroboration (`X4` or a subsequent episode) before
  promoting a `prefer`.
- If the gap taxonomy misses the dominant failure class in real use, the
  engine will be busy and useless. The taxonomy is extensible by adding a
  detector, but the *priorities* would need re-tuning.
- If lessons are too abstract, they will be wrong; too specific, they will
  never fire. The scope ladder (`resource → action → goal_class → global`)
  exists to make this trade-off explicit and measurable per scope.

## 23. Honest assessment: what Arion can achieve today, and what it would take

### 23.1 Today, without any of this

**Arion can:**

- Record a structured, bounded, privacy-safe episode for every terminal task,
  exactly once, durably, across threads, processes and restarts.
- Produce a structured reflection (deterministic, or model-backed with strict
  validation and deterministic fallback).
- Merge repeated lessons into consolidation records without deleting history.
- Derive versioned beliefs with provenance and a durable one-active-revision
  invariant.
- Retrieve the **50 most recent** episodes by token/capability relevance and
  turn them into `avoid`/`prefer`/`informational` guidance.
- Change a later plan's resource or action because of that guidance, with
  per-step provenance, and prove it in a test (`Plan A ≠ Plan B`).
- Escalate strategy (`direct → avoid_known_failures → defer_retry`) and bound
  replanning (`max_replans`).
- Keep all of it strictly informational: memory, beliefs, strategy and model
  output cannot change authorization — adversarially tested.

**Arion cannot:**

- Learn a fact about the world (nothing promotes an observation to a fact).
- Learn a skill or a reusable plan template (no template store; reuse is
  goal-identity-scoped).
- Improve its reasoning in any measured way (fixed rule list; a 20-row
  lexicographic outcome window; belief inputs evicted at N≥200).
- Detect that a "completed" task achieved nothing (D1) — and its learning loop
  actively manufactures that false belief.
- Retain a validated lesson beyond ~50 further tasks (measured recall 0 at
  N≥5,000).
- Tell whether a lesson helped (no credit assignment).
- Re-test, correct, or stop: there is no hypothesis, no experiment, no
  evaluation, no stopping rule, no scheduler, no budget.
- Run any learning between tasks: learning happens only inline at task
  termination and in one manual catch-up call.

**The one-sentence version:** *Arion today has a memory that changes one
planning decision, not a learning system that can tell whether that change
was right.*

### 23.2 What the proposed engine would add — and what it still would not

**Would add:** automatic gap detection; falsifiable hypotheses with
pre-registered decision rules; six experiment types (four with no production
I/O); an achievement predicate and credit assignment; corroboration,
correction, retest and stopping rules; a bounded, fair, restart-safe
scheduler; evidence-typed, decaying, key-addressed lessons that survive
history growth; operator proposals for the decisions only a human may make;
and a measurement apparatus that can falsify "learning improved something".

**Would still not add:** new capabilities; any authority to change policy,
boundaries, approvals, locks or scheduler policy; model fine-tuning;
self-modifying code; semantic understanding of goal text beyond the
deterministic signatures and the model seam; a guarantee that a validated
lesson is true in production (only evidence that it held under the tested
conditions, with a revalidation schedule).

### 23.3 Staged roadmap with exit criteria

Each stage is independently shippable, leaves the full suite green, touches no
authority surface, and can be abandoned without leaving production changed.
Stages 0–1 are prerequisites for any claim of "continuous learning".

| Stage | Scope | Exit criteria | Risk |
|---|---|---|---|
| **0. Measure & make the signal honest** | Achievement predicate as a pure function; `learning.influence.outcome` event; evaluation set + M1/M3/M9 harness; **fix D1** (no `prefer` from a non-`succeeded` resource; `skipped` outcome) under its own ADR | M1 and M3 are measurable on a frozen set; D1 regression test green; full suite green; no behaviour change to authorization | low; D1 fix touches shared code (episode builder + guidance) and needs review |
| **1. See the gaps** | `learning_gaps` + cursors + deterministic detectors + `arion learn gaps`; no experiments | every one of the 15 gap kinds fires on a fixture and does not fire on a clean corpus; detection is O(new) | low; read-only |
| **2. Remember properly** | `LessonCard` store + key-addressed retrieval + bounded `lessons` section in `PlanningContext`; lessons derived from existing episodes/consolidations | M5 recall ≥ 0.9 at N=20k; planning context budget unchanged; authority suite green | medium; changes what the planner sees (informational) |
| **3. Think about gaps** | Deterministic hypothesis generator + strict schema + `X1`/`X2` runners (no I/O) | ≥1 hypothesis per gap kind in fixtures; zero authority-bearing fields accepted; `X1`/`X2` never touch production (byte-identity test) | low |
| **4. Try things safely** | `X3` shadow execution + `IsolationGuard` + quarantine | I1–I8 verified by a byte-identity test on the production DB and sandbox; a deliberate violation is quarantined | medium; the first stage that runs a second engine |
| **5. Schedule it** | Tick + lease + budgets + DWRR + backoff + breaker + stopping rules + CLI | no immortal `RUNNING`; budget never exceeded; a pathological corpus converges to `ABANDONED` in ≤6 experiments per unit | medium; concurrency |
| **6. Validate & retain** | Corroboration, correction, decay, revalidation, `X4` probes (opt-in) | lessons promoted only with the required floors; a contradicted `prefer` is withdrawn within one tick; probe `UNKNOWN` is never retried | medium; first production I/O (read-only, authorized) |
| **7. Generalise** | Skills + strategy-preference cards + `X5` eval-set gating | M1 non-decreasing on held-out; M9 = 0; skill templates are value-free | high; plan quality changes |
| **8. Let the model help** | Model hypothesis generator (opt-in) behind the strict schema | malformed/authority-bearing output rejected with deterministic fallback; no change to the default path | low |

**Sequencing rationale.** Stage 0 is first because every later stage depends
on a trustworthy outcome signal; without it, the engine would optimise the
wrong thing. Stage 2 precedes 3–4 because retention is the defect that makes
everything else pointless. Stage 5 (scheduling) comes after experiments exist,
because there is nothing to schedule before then. Model involvement is last
because it is the only stage that introduces non-determinism into learning
itself.

### 23.4 What I would not build

- A background learning daemon inside `build_engine`. It changes the runtime
  contract (ADR-032) and makes "learning never blocks production" much harder
  to guarantee.
- Embeddings/vector search for lessons. The measured problem is *addressing*,
  not similarity; key-addressed retrieval fixes it deterministically and
  testably.
- Any path that lets a lesson modify policy, boundaries, capabilities,
  approvals, locks or scheduler weights — even "temporarily".
- A generic postcondition DSL for verification (ADR-060 D2 already rejected
  it, for good reasons).
- Automatic fact extraction from observations before a privacy classification
  policy exists (ADR-035 deferred it deliberately).

---

# APPENDICES

## Appendix A — Reproduction scripts

Every measurement in this document was produced by the five scripts below.
They import the **real** Arion modules at the branch HEAD, write only into
`tempfile` directories, and never modify the repository. They are not part of
Arion; they are included verbatim so that every number can be re-derived.

**Environment.** Python 3.11.2; `pytest 9.2.0` installed into a local,
gitignored `.venv`; repository root on `sys.path` (the scripts insert
`/home/user/Arion`; change that to your checkout). Run with
`.venv/bin/python <script>` from anywhere. Timings are medians (p50) of 10–30
repetitions on the audit machine; absolute values will differ on other
hardware, but the *shapes* (flat latency, collapsing recall, linear belief
growth) are structural.

**Known discard.** The first harness originally contained a `bench_recall`
function that reported a constant 0.250 at every corpus size because its
numerator counted the wrong set. It is removed below; the corrected recall
measurement is in A.2.

**One edit is required to run them side by side.** A.3 imports
`make_episode` from A.2; save both files in one directory and change A.3's
`sys.path.insert(0, "/tmp/arion_bench")` line to that directory. Everything
else is verbatim.

### A.1 `bench_learning.py` — retrieval latency, per-terminal-task learning pass, `consolidate()` growth

```python
#!/usr/bin/env python3
"""Throwaway measurement harness for Arion's EXISTING learning path.

Read-only with respect to the repository: it imports the real modules and
writes only into a temp directory. Nothing here is part of Arion.
"""
from __future__ import annotations

import statistics
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, "/home/user/Arion")

from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.memory.consolidation import MemoryConsolidator
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.models import ContextBudget, Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.state.models import new_id

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)


def ts(i: int) -> str:
    return (BASE + timedelta(seconds=i)).isoformat()


def make_episode(i: int, *, outcome: str = "completed", goal: str | None = None,
                 cap: str = "filesystem.read", act: str = "read",
                 resource: str = "notes.txt", task_id: str | None = None) -> Episode:
    return Episode(
        episode_id=new_id("ep"),
        task_id=task_id or f"task_{i}",
        goal_id=None,
        goal=goal if goal is not None else f"read project file number {i} for report",
        plan_summary=[{"index": 0, "intent": "read", "capability": cap, "action": act,
                       "status": "succeeded" if outcome == "completed" else "failed",
                       "params_keys": ["path"]}],
        actions=[{"capability": cap, "action": act,
                  "status": "succeeded" if outcome == "completed" else "failed", "attempts": 1}],
        resources=[{"step": 0, "capability": cap, "action": act,
                    "resource_kind": "filesystem:path", "resource": resource,
                    "resource_fingerprint": "fp", "resource_redacted": False,
                    "status": "succeeded" if outcome == "completed" else "failed"}],
        outcome=outcome,
        verification={"passed": [0] if outcome == "completed" else [],
                      "failed": [] if outcome == "completed" else [0]},
        failures=[] if outcome == "completed" else [
            {"step": 0, "capability": cap, "action": act, "error": "boom", "category": "execution"}],
        authorization={"denials": [], "approvals_required": False},
        recovery={"resumed": False},
        tags=[cap, f"outcome:{outcome}"],
        importance=0.5,
        created_at=ts(i),
        updated_at=ts(i),
    )


def p50(xs):
    return statistics.median(xs) if xs else float("nan")


def bench_retrieval(n_episodes: int, reps: int = 30):
    tmp = Path(tempfile.mkdtemp(prefix="arion-bench-ret-"))
    store = SQLiteMemoryStore(tmp / "m.db")
    for i in range(n_episodes):
        store.record_episode(make_episode(i, outcome="failed" if i % 7 == 0 else "completed"))
    retriever = MemoryRetriever(store)
    lat = []
    for _ in range(reps):
        t0 = time.perf_counter()
        build_planning_context(retriever, "read project file number 5 for report", ContextBudget())
        lat.append((time.perf_counter() - t0) * 1000)
    store.close()
    return p50(lat)


def bench_record(n_existing: int, reps: int = 20):
    """Cost of the per-terminal-task learning pass at a given corpus size."""
    tmp = Path(tempfile.mkdtemp(prefix="arion-bench-rec2-"))
    store = SQLiteMemoryStore(tmp / "m.db")
    cog = SQLiteCognitiveStore(tmp / "m.db")
    facade = CognitiveState(store, cog, DeterministicBeliefDeriver())
    for i in range(n_existing):
        store.record_episode(make_episode(i, outcome="failed" if i % 3 == 0 else "completed"))
    reflector = DeterministicReflector()
    deriver = DeterministicBeliefDeriver()
    guidance_builder = DeterministicMemoryGuidance()
    consolidator = MemoryConsolidator(store)
    lat = {"episode": [], "reflect": [], "beliefs": [], "consolidate": [], "total": []}
    for r in range(reps):
        ep = make_episode(n_existing + r, outcome="failed" if r % 2 else "completed",
                          goal=f"read project file number {n_existing + r} for report")
        t_all = time.perf_counter()
        t0 = time.perf_counter()
        ep = store.record_episode(ep)
        t1 = time.perf_counter()
        ref = reflector.reflect(ep)
        store.record_reflection(ref)
        store.link_reflection(ep.episode_id, ref.reflection_id)
        t2 = time.perf_counter()
        g = guidance_builder.build([ep], [ref])
        for b in deriver.derive([ep], [ref], g):
            facade.persist_belief(b)
        t3 = time.perf_counter()
        consolidator.consolidate(limit=100)
        t4 = time.perf_counter()
        lat["episode"].append((t1 - t0) * 1000)
        lat["reflect"].append((t2 - t1) * 1000)
        lat["beliefs"].append((t3 - t2) * 1000)
        lat["consolidate"].append((t4 - t3) * 1000)
        lat["total"].append((t4 - t_all) * 1000)
    n_cons = len(store.list_consolidations(limit=100000))
    store.close()
    cog.close()
    return {k: round(p50(v), 3) for k, v in lat.items()}, n_cons


def bench_consolidation_growth(n_consolidations: int, reps: int = 10):
    """Cost of consolidate() when the consolidations table is large."""
    tmp = Path(tempfile.mkdtemp(prefix="arion-bench-con-"))
    store = SQLiteMemoryStore(tmp / "m.db")
    from arion.memory.store import ConsolidationRecord, canonical_source_key
    for i in range(n_consolidations):
        ids = [f"ep_{i}_{j}" for j in range(3)]
        store.record_consolidation(ConsolidationRecord(
            consolidation_id=new_id("consol"), source_episode_ids=ids,
            category="execution", merged_lesson="x", count=3, importance=0.6,
            created_at=ts(i), source_key=canonical_source_key(ids)))
    for i in range(100):
        store.record_episode(make_episode(i))
    consolidator = MemoryConsolidator(store)
    lat = []
    for _ in range(reps):
        t0 = time.perf_counter()
        consolidator.consolidate(limit=100)
        lat.append((time.perf_counter() - t0) * 1000)
    store.close()
    return p50(lat)


def main():
    print("== retrieval latency (build_planning_context), p50 ms ==")
    for n in (100, 1000, 5000, 20000):
        print(f"  N={n:>6}: {bench_retrieval(n):8.3f} ms")


    print("\n== per-terminal-task learning pass, p50 ms (consolidations after) ==")
    for n in (0, 100, 1000, 5000, 20000):
        lat, ncons = bench_record(n)
        print(f"  N={n:>6}: {lat}  consolidations={ncons}")

    print("\n== consolidate() cost vs consolidations table size, p50 ms ==")
    for c in (0, 1000, 10000, 50000):
        print(f"  C={c:>6}: {bench_consolidation_growth(c):8.3f} ms")


if __name__ == "__main__":
    main()
```

### A.2 `bench_learning2.py` — corrected recall and belief-table growth

```python
#!/usr/bin/env python3
"""Throwaway measurement harness #2: recall, belief growth, catch-up cost."""
from __future__ import annotations

import statistics
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, "/home/user/Arion")

from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.models import ContextBudget, Episode, EpisodeFilter
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.memory.store import SQLiteMemoryStore
from arion.state.models import new_id

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)
QUERY = "summarize the quarterly revenue spreadsheet"


def ts(i: int) -> str:
    return (BASE + timedelta(seconds=i)).isoformat()


def make_episode(i: int, *, outcome="completed", goal=None, resource="notes.txt") -> Episode:
    return Episode(
        episode_id=new_id("ep"), task_id=f"task_{i}", goal_id=None,
        goal=goal if goal is not None else f"read project file number {i} for report",
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                       "action": "read", "status": "succeeded" if outcome == "completed" else "failed",
                       "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": "succeeded" if outcome == "completed" else "failed", "attempts": 1}],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                    "resource_kind": "filesystem:path", "resource": resource,
                    "resource_fingerprint": "fp", "resource_redacted": False,
                    "status": "succeeded" if outcome == "completed" else "failed"}],
        outcome=outcome,
        verification={"passed": [0] if outcome == "completed" else [],
                      "failed": [] if outcome == "completed" else [0]},
        failures=[] if outcome == "completed" else [
            {"step": 0, "capability": "filesystem.read", "action": "read",
             "error": "boom", "category": "execution"}],
        authorization={"denials": [], "approvals_required": False},
        recovery={"resumed": False},
        tags=["filesystem.read", f"outcome:{outcome}"],
        importance=0.5, created_at=ts(i), updated_at=ts(i),
    )


def recall_bench(n_episodes: int, n_relevant: int = 20):
    tmp = Path(tempfile.mkdtemp(prefix="arion-bench-rec-"))
    store = SQLiteMemoryStore(tmp / "m.db")
    relevant_idx = sorted({int(i * n_episodes / n_relevant) for i in range(n_relevant)})
    relevant_ids = set()
    for i in range(n_episodes):
        if i in relevant_idx:
            ep = make_episode(i, goal=QUERY)
            relevant_ids.add(ep.episode_id)
        else:
            ep = make_episode(i, goal=f"unrelated chore about widgets {i}")
        store.record_episode(ep)
    retriever = MemoryRetriever(store)
    ctx = build_planning_context(retriever, QUERY, ContextBudget())
    got = {e.episode_id for e in ctx.episodes}
    hits = len(got & relevant_ids)
    # how many relevant episodes are even inside the retriever's candidate window?
    window = store.search_episodes(EpisodeFilter(limit=max(50, 5 * 4)))
    in_window = len({e.episode_id for e in window} & relevant_ids)
    store.close()
    return hits, in_window, len(relevant_ids)


def belief_growth(n_episodes: int):
    tmp = Path(tempfile.mkdtemp(prefix="arion-bench-bel-"))
    store = SQLiteMemoryStore(tmp / "m.db")
    cog = SQLiteCognitiveStore(tmp / "m.db")
    facade = CognitiveState(store, cog, DeterministicBeliefDeriver())
    reflector = DeterministicReflector()
    deriver = DeterministicBeliefDeriver()
    gb = DeterministicMemoryGuidance()
    for i in range(n_episodes):
        ep = make_episode(i, outcome="failed" if i % 4 == 0 else "completed")
        ep = store.record_episode(ep)
        ref = reflector.reflect(ep)
        store.record_reflection(ref)
        store.link_reflection(ep.episode_id, ref.reflection_id)
        g = gb.build([ep], [ref])
        for b in deriver.derive([ep], [ref], g):
            facade.persist_belief(b)
    total = cog.count_beliefs()
    active = len(cog.list_beliefs(limit=100000))
    by_cat = {}
    for b in cog.list_beliefs(limit=100000):
        by_cat[b.category] = by_cat.get(b.category, 0) + 1
    # how many ACTIVE beliefs are actually retrievable by CognitiveState.retrieve?
    found = len(facade.retrieve(QUERY, top_k=10))
    store.close(); cog.close()
    return total, active, by_cat, found


def main():
    print("== recall of 20 relevant episodes spread uniformly over N (budget max_episodes=5) ==")
    print("   N     hits/20  in_candidate_window/20  ceiling")
    for n in (50, 200, 1000, 5000, 20000):
        hits, inwin, tot = recall_bench(n)
        print(f"  {n:>6}   {hits:>2}       {inwin:>2}                  {5}")

    print("\n== belief table growth after N episodes through the per-episode derive path ==")
    for n in (100, 1000, 5000):
        total, active, by_cat, found = belief_growth(n)
        print(f"  N={n:>5}: rows={total} active={active} by_category={by_cat} "
              f"retrieve(top10)={found}")


if __name__ == "__main__":
    main()
```

### A.3 `bench_learning3.py` — selector window, strategy-outcome window, catch-up cost

```python
#!/usr/bin/env python3
"""Throwaway measurement harness #3: window eviction + catch-up cost."""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, "/home/user/Arion")

from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.models import Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.state.models import (PlanStep, StepStatus, Task, TaskStatus,
                                VerificationPolicy, new_id)
from arion.state.store import SQLiteStorage

sys.path.insert(0, "/tmp/arion_bench")
from bench_learning2 import make_episode  # noqa: E402


def semantic_eviction(n_episodes: int):
    tmp = Path(tempfile.mkdtemp(prefix="arion-bench-ev-"))
    store = SQLiteMemoryStore(tmp / "m.db")
    cog = SQLiteCognitiveStore(tmp / "m.db")
    facade = CognitiveState(store, cog, DeterministicBeliefDeriver())
    reflector, deriver, gb = DeterministicReflector(), DeterministicBeliefDeriver(), DeterministicMemoryGuidance()
    for i in range(n_episodes):
        ep = make_episode(i, outcome="failed" if i % 4 == 0 else "completed")
        ep = store.record_episode(ep)
        ref = reflector.reflect(ep)
        store.record_reflection(ref)
        store.link_reflection(ep.episode_id, ref.reflection_id)
        for b in deriver.derive([ep], [ref], gb.build([ep], [ref])):
            facade.persist_belief(b)
    # the window the StrategySelector actually sees (engine.py: list_beliefs(limit=100))
    window = cog.list_beliefs(limit=100)
    cats = {}
    for b in window:
        cats[b.category] = cats.get(b.category, 0) + 1
    total_sem = len(cog.list_beliefs(category="semantic", limit=100000))
    store.close(); cog.close()
    return cats, total_sem


def strategy_outcome_window(n_goals: int):
    tmp = Path(tempfile.mkdtemp(prefix="arion-bench-so-"))
    cog = SQLiteCognitiveStore(tmp / "m.db")
    for g in range(n_goals):
        for v in (1, 2):
            cog.record_strategy_outcome(goal_id=f"goal_{g:04d}", goal_description=f"goal {g}",
                                        strategy="avoid_known_failures", plan_version=v,
                                        outcome="succeeded", reason="", episode_id=None)
    rows = cog.list_strategy_outcomes(limit=50)[:20]      # engine + selector path
    seen_goals = sorted({r["goal_id"] for r in rows})
    total = cog.count_strategy_outcomes()
    cog.close()
    return total, len(seen_goals), seen_goals[:3], seen_goals[-1:]


def catchup_cost(n_tasks: int, n_new: int):
    """learn_from_terminal_tasks(): list_tasks() deserializes EVERY task."""
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.registry import CapabilityRegistry
    from arion.intelligence.planner import DeterministicPlanner
    from arion.intelligence.router import DeterministicRouter
    from arion.memory.reflector import DeterministicReflector as DR
    from arion.observability.events import EventLogger
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
    from arion.orchestration.engine import ArionEngine

    tmp = Path(tempfile.mkdtemp(prefix="arion-bench-cu-"))
    sb = tmp / "sb"; sb.mkdir()
    (sb / "notes.txt").write_text("x", encoding="utf-8")
    db = tmp / "e.db"
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry(); registry.register(FilesystemReadCapability(sb))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    mem = SQLiteMemoryStore(db)
    engine = ArionEngine(storage=storage, registry=registry, planner=planner,
                         router=DeterministicRouter(planner), events=events,
                         policy=ResourcePolicy(boundaries={"filesystem:path": RelativePathBoundary()}),
                         memory=mem, reflector=DR())
    # n_tasks - n_new already-learned terminal tasks; n_new unlearned terminal tasks
    for i in range(n_tasks):
        t = Task(id=f"t{i:06d}", goal_id="g_bench", description=f"read file {i}",
                 status=TaskStatus.COMPLETED,
                 steps=[PlanStep(index=0, intent="read", capability="filesystem.read",
                                 action="read", scope="filesystem:read",
                                 params={"path": "notes.txt"},
                                 verification=VerificationPolicy("non_empty"),
                                 status=StepStatus.SUCCEEDED, attempts=1,
                                 result={"content": "x"})])
        storage.save_task(t)
        if i < n_tasks - n_new:
            ep = make_episode(i, outcome="completed", goal=f"read file {i}")
            ep.task_id = t.id
            ep = mem.record_episode(ep)
            ref = DR().reflect(ep)
            mem.record_reflection(ref)
            mem.link_reflection(ep.episode_id, ref.reflection_id)
    t0 = time.perf_counter()
    recorded = engine.learn_from_terminal_tasks(limit=10_000)
    dt = (time.perf_counter() - t0) * 1000
    t1 = time.perf_counter()
    engine.learn_from_terminal_tasks(limit=10_000)      # second pass: nothing new
    dt2 = (time.perf_counter() - t1) * 1000
    engine.storage.close(); mem.close()
    return recorded, round(dt, 1), round(dt2, 1)


def main():
    print("== StrategySelector belief window (list_beliefs(limit=100)) composition ==")
    for n in (50, 200, 1000):
        cats, total_sem = semantic_eviction(n)
        print(f"  N={n:>5}: window={cats}  total_semantic_beliefs={total_sem}")

    print("\n== strategy-outcome preference window (limit=50 then [:20]) ==")
    for g in (5, 50, 500):
        total, seen, first, last = strategy_outcome_window(g)
        print(f"  goals={g:>4}: rows={total} distinct_goals_in_window={seen} "
              f"first={first} last={last}")

    print("\n== learn_from_terminal_tasks() cost (all tasks listed each pass) ==")
    for n_tasks, n_new in ((200, 20), (2000, 20), (10000, 20)):
        rec, dt, dt2 = catchup_cost(n_tasks, n_new)
        print(f"  tasks={n_tasks:>6} new={n_new}: recorded={rec} first_pass={dt} ms "
              f"second_pass(no-op)={dt2} ms")


if __name__ == "__main__":
    main()
```

### A.4 `verify_skipped.py` — defect D1: a SKIPPED-only task becomes a `prefer` lesson

```python
#!/usr/bin/env python3
"""Verify: does a SKIPPED-only task produce a 'prefer' lesson + 'achievable' belief?"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/home/user/Arion")

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import (PlanStep, StepStatus, Task, TaskStatus,
                                VerificationPolicy)

tmp = Path(tempfile.mkdtemp(prefix="arion-verify-skip-"))
sb = tmp / "sb"; sb.mkdir()
(sb / "secret.txt").write_text("never read", encoding="utf-8")
db = tmp / "e.db"

storage = SQLiteStorage = __import__("arion.state.store", fromlist=["SQLiteStorage"]).SQLiteStorage
st = storage(db)
registry = CapabilityRegistry(); registry.register(FilesystemReadCapability(sb))
events = EventLogger(sinks=[st])
planner = DeterministicPlanner()
mem = SQLiteMemoryStore(db)
cog = SQLiteCognitiveStore(db)
facade = CognitiveState(mem, cog, DeterministicBeliefDeriver())
engine = ArionEngine(storage=st, registry=registry, planner=planner,
                     router=DeterministicRouter(planner), events=events,
                     policy=ResourcePolicy(boundaries={"filesystem:path": RelativePathBoundary()}),
                     memory=mem, reflector=DeterministicReflector(),
                     cognition=facade, belief_deriver=DeterministicBeliefDeriver())

# A task whose ONLY step is SKIPPED - exactly what apply_guidance_to_steps
# produces when memory guidance says "avoid" and no safe alternative exists.
t = Task(id="t_skip", goal_id="g_skip", description="read secret.txt",
         status=TaskStatus.PLANNED,
         steps=[PlanStep(index=0, intent="read file", capability="filesystem.read",
                         action="read", scope="filesystem:read",
                         params={"path": "secret.txt"},
                         verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                         status=StepStatus.SKIPPED,
                         skipped_reason="no safe alternative per memory guidance")])
st.save_task(t)
out = engine.run_task(t.id)
print("task status           :", out.status.value)
print("step statuses         :", [s.status.value for s in out.steps])

ep = mem.get_episode_by_task(t.id)
print("episode outcome       :", ep.outcome)
print("episode verification  :", ep.verification)
print("episode resources     :", [(r["resource"], r["status"]) for r in ep.resources])
ref = mem.get_reflection(ep.reflection_id)
print("reflection confidence :", ref.confidence)
print("reflection lesson     :", ref.lesson)
print("reflection recommend  :", ref.recommendation)
g = DeterministicMemoryGuidance().build([ep], [ref])
print("guidance              :", [(x.category, x.capability, x.action, x.resource, x.reason)
                                   for x in g])
print("beliefs (semantic)    :", [(b.statement, b.confidence)
                                   for b in cog.list_beliefs(category="semantic", limit=50)])
print("beliefs (procedural)  :", [(b.statement[:80], b.confidence)
                                   for b in cog.list_beliefs(category="procedural", limit=50)])
```

### A.5 `verify_loop.py` — defect D1 end-to-end: denial → guidance → skip → false `COMPLETED`

```python
#!/usr/bin/env python3
"""Verify end-to-end: denied goal -> guidance -> SKIPPED -> goal COMPLETED + false 'prefer'."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/home/user/Arion")

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


class DenyReadmeBoundary:
    def allows(self, resource: str) -> bool:
        return resource != "README.md"


tmp = Path(tempfile.mkdtemp(prefix="arion-verify-loop-"))
sb = tmp / "sb"; sb.mkdir()
(sb / "README.md").write_text("denied content", encoding="utf-8")
db = tmp / "e.db"

st = SQLiteStorage(db)
registry = CapabilityRegistry(); registry.register(FilesystemReadCapability(sb))
events = EventLogger(sinks=[st])
planner = DeterministicPlanner()
mem = SQLiteMemoryStore(db)
cog = SQLiteCognitiveStore(db)
facade = CognitiveState(mem, cog, DeterministicBeliefDeriver())
engine = ArionEngine(storage=st, registry=registry, planner=planner,
                     router=DeterministicRouter(planner), events=events,
                     policy=ResourcePolicy(boundaries={FS: DenyReadmeBoundary()}),
                     memory=mem, reflector=DeterministicReflector(),
                     cognition=facade, belief_deriver=DeterministicBeliefDeriver(),
                     goal_manager=None)

print("--- cycle 1 ---")
t1 = engine.execute_goal("inspect this repository")
print("task:", t1.status.value, "| error:", (t1.error or "")[:70])
print("steps:", [(s.action, s.params.get("path"), s.status.value) for s in t1.steps])

print("--- cycle 2 (same goal, memory now holds an 'avoid' for README.md) ---")
t2 = engine.execute_goal("inspect this repository")
print("task:", t2.status.value, "| error:", (t2.error or "")[:70])
print("steps:", [(s.action, s.params.get("path"), s.status.value) for s in t2.steps])

for tid in (t1.id, t2.id):
    ep = mem.get_episode_by_task(tid)
    ref = mem.get_reflection(ep.reflection_id) if ep.reflection_id else None
    g = DeterministicMemoryGuidance().build([ep], [ref] if ref else [])
    print(f"episode {tid}: outcome={ep.outcome} conf={ref.confidence if ref else None} "
          f"guidance={[(x.category, x.resource) for x in g]}")

print("semantic beliefs:", [(b.statement, round(b.confidence, 3))
                            for b in cog.list_beliefs(category="semantic", limit=50)])
print("file ever read? (no read capability executed on README.md in cycle 2)")
```

### A.6 Recorded outputs

`verify_skipped.py`:

```
task status           : completed
step statuses         : ['skipped']
episode outcome       : completed
episode verification  : {'passed': [], 'failed': [], 'policies': {'0': 'schema_keys'}, 'unverifiable': []}
episode resources     : [('secret.txt', 'skipped')]
reflection confidence : high
reflection lesson     : Goal 'read secret.txt' is achievable with the current capability set.
reflection recommend  : Reuse a similar plan for comparable goals.
guidance              : [('prefer', 'filesystem.read', 'read', 'secret.txt', 'prior success')]
beliefs (semantic)    : [("filesystem.read/read on 'secret.txt' is achievable", 0.675)]
```

`verify_loop.py`:

```
--- cycle 1 ---
task: failed | error: resource 'README.md' outside boundary for kind 'filesystem:path' for r
steps: [('list', '.', 'succeeded'), ('read', 'README.md', 'failed')]
--- cycle 2 (same goal, memory now holds an 'avoid' for README.md) ---
task: completed | error:
steps: [('list', '.', 'succeeded'), ('read', 'README.md', 'skipped')]
episode <t1>: outcome=denied    conf=high guidance=[('avoid', 'README.md')]
episode <t2>: outcome=completed conf=high guidance=[('prefer', '.')]
semantic beliefs: [("filesystem.read/list on '.' is achievable", 0.675),
                   ("filesystem.read/read on 'README.md' is not permitted by current policy", 0.742)]
```

Task ids are random per run, so the recorded output shows `<t1>` / `<t2>` in
place of the generated ids; the error string is the harness's own 70-character
truncation. The `README.md` file was never read in either cycle.

### A.7 The existing learning suites at HEAD

```
$ .venv/bin/python -m pytest tests/test_learning.py tests/test_learning_lifecycle.py \
      tests/test_learning_restart.py tests/test_strategy_learning.py \
      tests/test_consolidation.py -q
............................                                             [100%]
28 passed
```

## Appendix B — Raw measurements

All figures below are from the audit run on 2026-12-03. Timings vary by
roughly ±15% between runs on the same machine: a full re-run of the harnesses
in Appendix A gave retrieval latency 1.38–1.45 ms (vs 1.25–1.32),
`consolidate()` 2.9 / 9.3 / 69.3 / 138.5 ms (vs 3.3 / 9.0 / 73.5 / 144), and
catch-up 455 / 664 / 955 ms first pass with 10 / 145 / 530 ms no-op (vs
409 / 538 / 936 and 10 / 106 / 538). The structural claims — flat retrieval
latency, collapsing recall, linear belief growth, O(history) catch-up — are
identical across runs. Counts (recall, belief rows, window composition,
distinct goals) are exact and deterministic.

**Retrieval latency (p50, 30 reps):** N=100 → 1.322 ms; N=1,000 → 1.318 ms;
N=5,000 → 1.320 ms; N=20,000 → 1.251 ms.

**Recall of 20 uniformly-spread relevant episodes (budget 5):**

| N | retrieved | in 50-episode candidate window | ceiling |
|---|---|---|---|
| 50 | 5 | 20 | 5 |
| 200 | 5 | 5 | 5 |
| 1,000 | 1 | 1 | 5 |
| 5,000 | 0 | 0 | 5 |
| 20,000 | 0 | 0 | 5 |

**Per-terminal-task learning pass (p50 ms):**

| N existing | episode | reflect | beliefs | consolidate | total |
|---|---|---|---|---|---|
| 0 | 0.75 | 1.27 | 0.81 | 1.25 | 4.25 |
| 100 | 0.36 | 0.51 | 0.42 | 4.38 | 5.77 |
| 1,000 | 0.41 | 0.44 | 0.42 | 4.65 | 5.80 |
| 5,000 | 0.36 | 0.40 | 0.33 | 4.06 | 5.07 |
| 20,000 | 0.37 | 0.41 | 0.36 | 4.08 | 5.28 |

**`consolidate()` vs consolidations table size (p50 ms):** C=0 → 3.32;
C=1,000 → 9.05; C=10,000 → 73.53; C=50,000 → 144.04.

**Belief growth:** N=100 → 102 rows (100 procedural, 2 semantic); N=1,000 →
1,002; N=5,000 → 5,002. All active. `CognitiveState.retrieve(top_k=10)`
returns 10 for every N (it reads `list_beliefs(limit=500)`).

**Strategy-selector window (`list_beliefs(limit=100)`):** N=50 →
`{procedural: 50, semantic: 2}`; N=200 and N=1,000 → `{procedural: 100}`
(zero semantic).

**Strategy-outcome window:** 5 goals (10 rows) → 5 distinct goals in window;
50 goals (100 rows) and 500 goals (1,000 rows) → 10 distinct goals, always
`goal_0000…goal_0009`.

**Catch-up pass (`learn_from_terminal_tasks`, 20 new tasks each):**

| tasks | first pass | second (no-op) pass |
|---|---|---|
| 200 | 409 ms | 10 ms |
| 2,000 | 538 ms | 106 ms |
| 10,000 | 936 ms | 538 ms |

## Appendix C — Glossary and open questions

**Glossary.** *Achievement predicate* — the evidence-based replacement for
"task completed" (§12.1). *Evidence floor* — the weakest evidence supporting a
lesson (E0–E4). *Gap* — a typed, keyed statement that Arion does not know or
cannot do something. *Learning unit* — the state-machine instance that carries
one gap through the nine stages. *LessonCard* — the durable, key-addressed,
decaying knowledge unit. *Novelty* — the requirement that makes a retest
admissible. *Shadow execution* — a full engine run over a disjoint database
and sandbox. *Probe* — an authorized read-only production task used to
re-observe a fact. *Proposal* — an operator-facing request for an
authority-adjacent change that learning may never apply.

**Open questions for the operator/architect:**

1. Is a new `skipped` episode outcome acceptable (Stage 0), or should a
   SKIPPED-only task be recorded as `failed`? The former is more truthful;
   the latter is a smaller change to existing tests.
2. Should the achievement predicate's "required steps" be derived from the
   goal signature automatically, or declared per goal class in the evaluation
   set? (Automatic derivation is the fragile part — §22.3.)
3. Is fact extraction from observations in scope at all, given ADR-035's
   deferral and the privacy question (F14)?
4. What daily budget is acceptable for learning, and is the probe allowance
   (default 5/day, opt-in per tick) acceptable?
5. Should the model hypothesis generator share the planner's `ModelRouter`
   and budget, or have its own?
6. Does the operator want a learning worker at all, or is an external
   scheduler invoking `arion learn tick` sufficient?
7. Which gap kinds should be *disabled by default*? (Suggested: G15
   `observation_drift` and all `X4` probes until a privacy policy exists.)
