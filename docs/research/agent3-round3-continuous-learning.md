# Agent 3 — Round 3: Continuous Learning Engine (research only)

**Deliverable:** audit of the current learning path, a bounded event-driven
continuous-learning design, interface and persistence contracts, benchmark
scenarios, failure-mode catalogue and a staged roadmap.

**Status of this document:** research and isolated benchmark work only. No
production learning code was changed. Nothing was merged. No release gate was
closed. Offline benchmark numbers in this report are **not** live production
performance and are labelled as such throughout.

---

## 0. Delivery summary (Round 3 protocol)

| # | Item | Value |
|---|------|-------|
| 1 | Branch / exact HEAD | `arena/b359d664-arion` @ `0dae803fcc91b075e675a115d5817eb15259fb9a` (branched from `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`; `origin/main` is `77dad38`, one commit ahead — not merged into this branch) |
| 2 | Work personally completed | Full read of the learning path on `0dae803` (execution → reflection → memory admission → retrieval → planning → strategy); 54-scenario isolated benchmark executed; 15 defects reproduced; 12 permanent strict-xfail regression gates written and shown to fail on the vulnerable tree; design of the learning state machine, scheduler, hypothesis generation, isolated experiments, validation, persistence and metrics |
| 3 | Files created | `docs/research/agent3-round3-continuous-learning.md` (this file); `docs/research/agent3-round3-evidence/bench_learning_path.py`; `docs/research/agent3-round3-evidence/bench_results.json`; `docs/research/agent3-round3-evidence/bench_run.txt`; `docs/research/agent3-round3-evidence/gates_default.txt`; `docs/research/agent3-round3-evidence/gates_runxfail.txt`; `docs/research/agent3-round3-evidence/full_suite.txt`; `docs/research/agent3-round3-evidence/README.txt`; `tests/test_round3_learning_path_gates.py` |
| 4 | Defects independently reproduced | 15 (D-01 … D-15), each with a deterministic reproduction and a permanent gate R3-L01 … R3-L12 (two defects share the end-to-end gate family) |
| 5 | Tests executed | benchmark: 54 scenarios, exit 0; gates default: `12 xfailed`, exit 0; gates `--runxfail`: `12 failed`, exit 1 (intended); full suite: see §1.4 |
| 6 | Fixed vs open | **Fixed: none** (Agent 3 owns no production learning code). **Open: all 15 defects**, with gates and a repair sketch for Agent 6 |
| 7 | Known limitations | §17 |
| 8 | Next dependency / owner | Agent 6 (production repairs of §4, Stage 1 of §16); Agent 2 (benchmark results needed for §13.3); Agent 1 (coordination of the release gate #22) |
| 9 | Report / PR link | This report on `arena/b359d664-arion`; **no PR opened** (standing instruction: commit and push only) |

---

## 1. Scope, method, environment, evidence

### 1.1 What was inspected (personally, on `0dae803`)

| Stage | Files read |
|-------|-----------|
| Execution → terminal verdict | `arion/orchestration/engine.py` (`_finalize_task`, `_fence_in_doubt_mutations`, `_record_memory`, `_derive_beliefs`, `_consolidate`, `_build_planning_context`, `_promotable_beliefs`, `_screen_guidance_for_policy`, `learn_from_terminal_tasks`, `_plan`, `_run_goal_owned`). `arion/state/outcomes.py` was read in Round 2.2 and is cited from that work, not re-read this round |
| Episode construction | `arion/memory/lifecycle.py`, `arion/memory/models.py` |
| Reflection | `arion/memory/reflector.py`, `arion/memory/model_reflector.py`, `arion/memory/reflection_schema.py` |
| Admission / promotion | `arion/memory/promotion.py`, `arion/memory/guidance.py`, `arion/cognition/deriver.py`, `arion/cognition/state.py` |
| Storage | `arion/memory/store.py`, `arion/cognition/store.py` |
| Retrieval | `arion/memory/retrieval.py` |
| Planning consumption | `arion/intelligence/planner.py`, `arion/intelligence/model_planner.py`, `arion/cognition/strategy.py` |
| Goal loop / strategy outcomes | `arion/cognition/goals.py`, `arion/orchestration/engine.py` (`run_goal`, `_run_goal_owned`) |
| Claims | `docs/adr/ADR-013-memory-to-learning.md` (read in full). ADR-012/014/015 were not re-read this round |

Not inspected in depth this round: `arion/cognition/progress.py`, `arion/state/recovery.py`,
`arion/cognition/world_state.py` (constructed in a gate, not audited), the HTTP
capability, the webhook subsystem. `progress.py` decides goal-level completion
and therefore feeds strategy outcomes; its Round 2.2 rules were relied on as
previously verified, not re-derived here.

### 1.2 What was executed

```
python docs/research/agent3-round3-evidence/bench_learning_path.py \
       docs/research/agent3-round3-evidence/bench_results.json
python -m pytest tests/test_round3_learning_path_gates.py -ra -p no:cacheprovider
python -m pytest tests/test_round3_learning_path_gates.py --runxfail -ra -p no:cacheprovider
python -m pytest -p no:cacheprovider          # full suite
```

Every benchmark scenario runs against the **unmodified production classes** on
temporary SQLite databases and temporary sandbox directories. The benchmark
script imports production modules; it does not monkey-patch, stub or relax
anything. The only test doubles are (a) a fake model router that returns a
fixed JSON reflection / plan (to exercise the model-backed seams offline) and
(b) a one-step planner used to isolate "planner-chosen target" behaviour.

### 1.3 Environment

| Item | Value |
|------|-------|
| Commit | `0dae803fcc91b075e675a115d5817eb15259fb9a` |
| Python | CPython 3.11.2 |
| pytest | 8.4.2 |
| SQLite | 3.40.1 |
| OS | Linux 6.1.158+ (sandbox) |
| Network | none used; no model provider configured; all runs offline |
| Date | 2026-12-04 (UTC) |

### 1.4 Results (local runs only — no GitHub Actions exist for this branch)

| Run | Result | Exit | Evidence |
|-----|--------|------|----------|
| Benchmark (54 scenarios) | `CONTRACT_HOLDS 28, DEFECT_REPRODUCED 15, LIMITATION_OBSERVED 7, INFO 4, ERROR 0` | 0 | `bench_results.json`, `bench_run.txt` |
| Gates, default | `12 xfailed` (0.92 s in the recorded run) | 0 | `gates_default.txt` |
| Gates, `--runxfail` | `12 failed` (0.82 s; every failure is the intended assertion) | 1 | `gates_runxfail.txt` |
| Full suite | `2115 passed, 2 skipped, 12 xfailed in 218.02s (0:03:38)` | 0 | `full_suite.txt` |

`gh pr checks` reports no checks for any open PR, so **all** numbers above and
below are local.

### 1.5 Repository state facts

* `origin/main` = `77dad38` ("Merge pull request #21"). This branch is **not**
  rebased on it; `main` was not merged (Round 3 rule 5).
* Open PRs at the time of the audit: #25 (F05/F06/F10), #27 (CI lane), #28
  (Agent 9 design), #29 (Agent 11 resource governor), #30 (851b remediation).
  None was merged, inspected for code reuse, or modified by this work.
* The sandbox was re-cloned during the previous segment; the Round 2.2 tree was
  restored from `origin/arena/b359d664-arion` (`0dae803`) before this audit, and
  the working tree was clean at the start of this round.

---

## 2. Definitions used in this report

| Term | Definition (operational) |
|------|--------------------------|
| **Recording** | A fact about the past is durably stored and can be read back. It changes nothing about future behaviour. |
| **Learning** | A durable change to a *decision rule* (what the planner proposes, what the strategy selector prefers, what is believed) that is **attributable to evidence** and whose **effect on future outcomes is measurable**. |
| **Knowledge claim** | A statement about a subject `(capability, action, resource)` or a goal class, with provenance, an evidence timestamp and a state. |
| **Validated knowledge** | A claim that (a) passed the Round 2.2 promotion contract, (b) was confirmed by at least one authoritative ACHIEVED observation, and (c) has not been contradicted by newer evidence. |
| **Demonstrated capability improvement** | A statistically and practically meaningful rise in a pre-registered outcome metric on a fixed or held-out goal set, with no regression on safety metrics, attributable to a knowledge change. |
| **New fact** | A claim about one subject under stated conditions. A fact is *not* an improvement. |
| **Retest** | A real (non-experiment) run that exercises a changed claim, through the normal authorization path, so the claim can be re-observed. |
| **Experiment** | A bounded, isolated, reproducible run that cannot touch live state and exists only to test a hypothesis. |

The Round 2.2 vocabulary is unchanged: Intended, Planned, Authorized,
Attempted, Executed, Succeeded, Independently verified, Skipped, Denied,
Failed, Unverifiable, In doubt, Interrupted, Not run. A task is never
successfully completed merely because the loop stopped or no pending steps
remain; a memory record never converts an unsuccessful or unverified outcome
into positive knowledge; later verified evidence corrects stale knowledge
without deleting history.

---

## 3. Audit of the current learning path

### 3.1 Stage map (what actually happens on `0dae803`)

| # | Stage | Entry point | What is written | What is read back | Changes future behaviour? | Measured? |
|---|-------|-------------|-----------------|-------------------|---------------------------|-----------|
| 1 | Terminal verdict | `engine._finalize_task` → `state.outcomes.evaluate_completion` | task status, per-step canonical `outcome`, `task.outcome` event | — | No | No |
| 2 | Episode | `engine._record_memory` → `memory.lifecycle.build_episode_from_task` | one episode per task: outcome label, `achievement`, `step_outcomes`, resources, failures, denials, observation digests, tags | — | No | No |
| 3 | Reflection | `DeterministicReflector` / `ModelReflector` | one reflection per episode (first writer wins) | — | No | No |
| 4 | Admission | `memory.promotion` (`classify_guidance`, `filter_guidance`, `guard_beliefs`) | decides what may become guidance / belief | — | Gate only | No |
| 5 | Guidance | `memory.guidance.build_guidance_for_episode` | avoid / prefer / informational, derived on demand (not stored) | episodes + reflections | **Yes** (plan transform) | No |
| 6 | Beliefs | `cognition.deriver` + `CognitiveState.persist_belief` + `apply_corrections` | semantic / procedural beliefs with provenance and versions; corrections | episodes | **Yes, weakly** (strategy label; `_promotable_beliefs` screen) | No |
| 7 | Consolidation | `MemoryConsolidator.consolidate` (every terminal task, `limit=100`) | consolidation records; never deletes | episodes | No (records are only lifted into beliefs by the CLI `refresh_from_memory(include_consolidations=True)`, which no production path calls) | No |
| 8 | Retrieval | `MemoryRetriever.retrieve` / `build_planning_context` | — | newest 50 episodes, top-5, + up to 3 reflections | Selects the evidence | No |
| 9 | Planning consumption | `DeterministicPlanner.plan` / `RealModelPlanner.plan` → `apply_guidance_to_steps` | plan transformation decisions on the step (`step.guidance`) | guidance | **Yes** (resource substitution, action substitution, explicit SKIP) | No |
| 10 | Strategy | `StrategySelector.select` (context path and fallback path) | strategy name on the plan version | beliefs, guidance, first 20 outcome rows | **Label only** — neither planner reads the strategy | No |
| 11 | Strategy outcome | `GoalManager._record_terminal_outcome` | one row per (goal, plan version): superseded / succeeded / failed | goal + task achievement | Feeds stage 10 | No |
| 12 | Catch-up | `engine.learn_from_terminal_tasks` | episodes for terminal tasks without one | tasks | **Never runs in production** (no caller) | No |

### 3.2 Learning vs recording — the honest classification

| Mechanism | Recording | Learning | Why |
|-----------|-----------|----------|-----|
| Episodes, reflections, consolidations, strategy-outcome rows | ✔ | ✘ | Durable, provenance-bearing, never read to change a decision except through stages 5/6/10 |
| `avoid` guidance → resource substitution | — | ✔ (narrow) | A prior execution failure on a declared resource changes the next plan for the same goal class. This is the only mechanism that changes *what work is attempted*, and it is the one ADR-013 calls "demonstrable learning" |
| `avoid` guidance → action substitution | — | ✔ (unsafe) | Changes the action; can report success for an unmet intent (D-13) |
| `avoid` guidance → step SKIPPED | — | ✔ (unsafe) | Converts an attempt into a non-attempt; permanent for planner-chosen targets (D-11) |
| `prefer` guidance | ✔ | ✘ | `prefer` never changes a plan on its own; it is only a substitution target. Its belief ("is achievable") is screened at planning and, because of tokenization (§3.4), almost never reaches Rule 4 |
| Belief corrections (P4) | — | ✔ (one-way) | A contradiction produces a corrected revision; but the correction is never retired by later success (D-10) |
| Strategy selection + outcome history | ✔ | ✘ | The selected name is stored on the plan version; no planner consumes it (A06); the evidence window is not recency-ordered (D-07) |
| Observation-instability marker | — | ✔ (safety) | Lowers confidence when observations conflict; prevents unstable targets from becoming high-confidence positives |
| Promotion contract (Round 2.2) | — | gate | Prevents false knowledge; it is a *filter*, not a learner |

**Conclusion.** On `0dae803` the system **records** everything and **learns**
exactly one thing: "a target that failed at execution is avoided next time, and
a target that succeeded is available as a substitute." It never measures
whether that decision helped, never attributes an outcome to it, never
reconsiders it in light of newer evidence, and never re-tests it. Everything
else on the path is bookkeeping with a screening function.

### 3.3 The loop as it exists (and where it is open)

```
terminal task ──► episode ──► reflection ──► admission gate ──┬─► guidance ──► plan transform ──► (next task)
                                                              └─► belief ────► strategy LABEL ──► (nothing)
        ▲                                                                                                   │
        └───────────────────────────── no measurement, no attribution, no retest ◄──────────────────────────┘
```

Three links are missing:

1. **Attribution.** The episode does not record which guidance shaped the plan
   (D-14), so the outcome of a guidance-driven plan cannot be compared with
   the outcome of an unguided plan.
2. **Recency.** Nothing on the path prefers newer evidence over older evidence
   for the same subject: retrieval ranks by a fixed outcome salience
   (`failed +1.5`, `completed +0`, plus static importance), guidance resolves
   conflicts by "avoid wins", and the correction screen treats any correction
   as permanent.
3. **Closure.** Nothing schedules a re-observation, a re-test or a
   consolidation review. Consolidation runs on every terminal task but its
   output is never consumed in production.

### 3.4 Documented claims vs measured behaviour

| Claim (source) | Measured on `0dae803` | Verdict |
|----------------|-----------------------|---------|
| "Importance decays with age (`decayed_importance`, half-life configurable)" (ADR-013 §4) | `decayed_importance` is defined in `arion/memory/consolidation.py:58` and imported only by `arion/memory/__init__.py` and one test. Retrieval adds `0.5 * episode.importance` (stored value). A one-year-old episode ranks exactly like a fresh one (scenario C07) | **Not effective** |
| "Catch-up learning … Added `engine.learn_from_terminal_tasks()`" (ADR-013 addendum, gap 2) | The method has no caller in `arion/` (definition only) and the CLI never calls it (scenario C02, gate R3-L03) | **Not effective** |
| "Learning is now demonstrable: prior experience changes planning decisions" (ADR-013 Consequences) | True for `avoid`-driven transforms (A02). False as a general statement: the change is never evaluated, can be harmful (D-11, D-13) and cannot be reversed by later success (D-10, D-12) | **Partially true** |
| "a semantic belief says the approach is achievable → `capability_verified`" (ADR-015 Rule 4) | `_goal_related` compares raw whitespace tokens. The deriver always quotes the resource (`on 'README.md'`), so the resource token never equals a bare goal token; Rule 4 fires only when the goal text itself contains a quoted path or a word such as `is`/`on`/`achievable`. The strategy is a label no planner reads (A06) | **Effectively inert** |
| "Consolidation … optimizes retrieval/repetition" (ADR-013 §4) | Consolidation records are written on every terminal task; `CognitiveState.refresh_from_memory(include_consolidations=True)` is the only consumer and is called only from the CLI | **Not effective in production** |

---

## 4. Confirmed defects (independently reproduced on `0dae803`)

Each defect has: a deterministic reproduction (benchmark scenario), a permanent
strict-xfail gate (`tests/test_round3_learning_path_gates.py`), the mechanism
(file:line), the learning consequence, and a repair sketch for the owning
agent. **None was fixed by Agent 3.**

| ID | Defect | Repro | Gate | Mechanism | Consequence for learning | Repair sketch (Agent 6) |
|----|--------|-------|------|-----------|--------------------------|--------------------------|
| D-01 | The model-backed planner applies guidance **without the goal text**, so explicitly requested work is substituted away | A05 | R3-L01 | `arion/intelligence/model_planner.py:184` calls `apply_guidance_to_steps` without `goal_description=`; the deterministic planner passes it at `arion/intelligence/planner.py:172` | The Round 2.2 rule "explicitly requested work is never substituted" holds on one planner only. Memory can re-target a user-named file on the model path | Pass `goal_description=goal_description` in `RealModelPlanner.plan`; add a shared helper so both planners call one function |
| D-02 | A model reflection may assert success for a non-achieving episode, and that lesson reaches the planner | B05 | R3-L02 | `reflection_schema.validate_reflection_dict` checks fields and forbidden keys only; `store.record_reflection` does not cross-check the episode; `PlanningContext.digest()` includes `reflections[].lesson` | The promotion gate blocks the *belief* (P1) but the *reflection* is durable and is shown to the model planner as a lesson | At admission, reject or rewrite a lesson containing a success marker when `episode_achievement(ep) is not ACHIEVED`; or exclude non-achieving reflections' lessons from the digest |
| D-03 | Catch-up learning is not wired: a crash between the durable terminal save and the episode write loses the experience | C02 | R3-L03 | `engine._finalize_task` saves the terminal task (`engine.py:3681/3689`) then calls `_record_memory` (`engine.py:3699`); `learn_from_terminal_tasks` (`engine.py:5799`) has no caller | Experience is silently lost; the "restart-safe learning" property is not provided | Call a bounded catch-up pass once at engine start (after storage is ready), or expose `arion memory catch-up` and call it from the CLI entry points that open a DB |
| D-04 | Retrieval's candidate pool is the **newest 50 episodes**, so validated knowledge is lost as history grows | C04 | R3-L04 | `retrieval.py:59-64` → `store.search_episodes(EpisodeFilter(limit=max(50, top_k*4)))` → `ORDER BY created_at DESC LIMIT ?` (`store.py:462-467`) | A validated episode for the exact goal is unreachable after 50 newer episodes, however relevant | Two-phase retrieval: newest window **plus** a relevance/validated index (e.g. `WHERE achievement='achieved'` ordered by importance/recency), bounded |
| D-05 | Planning reads only the **newest 100 active beliefs** | C05 | R3-L05 | `engine.py:5502-5503` `list_beliefs(limit=100)`; `cognition/store.py:516` `ORDER BY created_at DESC LIMIT ?` | An active validated belief stops influencing planning after 100 newer beliefs | Query by relevance to the goal (token overlap / subject match) with importance as a tie-break, not by recency alone |
| D-06 | Strategy-outcome evidence window is the **first 20 rows ordered by `goal_id`**, not the newest | C06 | R3-L06 | `engine.py:5516` `strategy_outcomes(limit=50)`; `cognition/store.py:877-882` `ORDER BY goal_id, plan_version`; `strategy.py:120,362` `history = outcome_history[:20]` | The preference layer learns from an arbitrary, stale prefix: 5 newest successes were invisible and the selector escalated to `defer_retry` from 25 old failures | Order the window by `created_at DESC, rowid DESC` (or add a monotonic sequence) and keep the 20-row bound |
| D-07 | A stale correction **permanently blocks** a later verified success at planning time | D01 | R3-L07 | `_promotable_beliefs` (`engine.py:5607-5628`) collects every active statement containing "failed in the latest attempt" into `contradicted` and drops any positive belief for that subject; nothing retires the correction | After one failure, a subject can never regain positive influence, even after a newer ACHIEVED episode re-creates the positive belief | Give corrections an evidence timestamp; when a newer ACHIEVED episode exists for the same subject, supersede the correction (new revision "re-established after correction", provenance kept) |
| D-08 | An older failure outweighs a newer verified success in guidance → the step is SKIPPED | D02, D04 | R3-L08 | `guidance.py:468-474` refuses to substitute onto a resource that is also avoided (`alt_avoided`), Strategy 2 needs a *different* action's prefer, Strategy 3 (`guidance.py:538-552`) SKIPs. `build_guidance_for_episode` produces `avoid` from the old episode and `prefer` from the new one; both survive dedupe because their categories differ | The system cannot un-learn an avoid. For planner-chosen targets this is permanent | Resolve per-subject conflicts by evidence recency in the guidance builder: newest episode for `(capability, action, resource)` decides; on a tie, negative wins (fail closed). Keep both entries in provenance |
| D-09 | End-to-end: one transient failure **permanently disables** a planner-chosen target | H07 | R3-L09 | D-08 through the real engine: statuses `completed, failed, failed, failed`; third and fourth plans have the required step SKIPPED with "prior failure (execution): not a file: 'README.md'" while the file exists again | The loop turns a transient environment fault into a permanent self-inflicted failure | Same as D-08, plus a staleness rule: an `avoid` older than the newest episode for the subject, or older than a TTL, is advisory (attempt, do not skip) |
| D-10 | Guidance-driven **action substitution** can report success for an unmet intent | H02 | R3-L10 | `guidance.py:498-528` replaces `read README.md` with `list .` and adopts the new action's default verification (`non_empty`); `evaluate_completion` then reports ACHIEVED | A memory-driven decision converts "read the key file" into "list the directory" and the episode is admitted as positive knowledge (`prefer list .`) | A substituted action must declare an **equivalent intent** (capability registry metadata or an explicit `intent_equivalence` map). Without it, the step is attempted as planned (advisory) or SKIPPED — never silently replaced. A required step whose intent was not met must not count as achieved |
| D-11 | Episodes do not record which guidance shaped the plan | E01 | R3-L11 | `lifecycle.py:91-101` `plan_summary` stores index/intent/capability/action/status/params_keys/required; `step.guidance` is dropped | No credit assignment is possible: the system cannot tell whether a memory-driven decision helped or hurt | Add `guidance` (ids + decision category) to `plan_summary` rows and to the episode's provenance |
| D-12 | No learning-outcome metric exists anywhere in the codebase | E02, E03 | — (absence of a feature; no gate) | grep for `success_rate`, `learning_rate`, `improvement`, `ab_test`, `counterfactual`, `credit_assign` in `arion/**/*.py`: no hits. `guidance.py` contains no outcome comparison | "Learning" cannot be measured, so it cannot be shown to improve or to be safe | §13 metrics, Stage 2 of §16 |
| D-13 | The fallback strategy-selection path skips the promotion screen | G02 | R3-L12 | `engine.py:4138` `beliefs = self.cognition.cognition.list_beliefs(limit=100)` without `_promotable_beliefs` (applied at `engine.py:5502`). Reachable when `context is None` (engine built with cognition but no memory) or when the strategy block in `_build_planning_context` raised and left `ctx.strategy is None` | A forged achievability belief selected `capability_verified` in the reproduction | Route every selection through one helper that applies `_promotable_beliefs` |
| D-14 | Strategy selection does not change the plan | A06 | — (design gap; no gate) | `DeterministicPlanner.plan` ignores `context.strategy` entirely (A06: byte-identical plans under `direct` and `avoid_known_failures`). `RealModelPlanner` only includes the strategy block in `context.digest()` handed to the model — no constraint, no validation, no guarantee the model honours it. The name is stored on the plan version | The ADR-015/016 loop is a label for the deterministic planner and an unvalidated suggestion for the model planner. Outcome history changes a name that changes nothing deterministically | Either make the strategy constrain the planner (explicit, testable rules) or stop presenting it as learning |
| D-15 | A recovered (interrupted, then achieved) episode teaches nothing | I07 | — (limitation; gate not warranted) | `build_guidance_for_episode` returns `None` for `outcome == "recovered"`; the reflection lesson does not claim success, so no positive belief is derived | Successful resumptions are invisible to learning | Treat `recovered` + `achievement == achieved` like `completed` for positive guidance, with a `resumed` tag in provenance |

Severity ordering for Agent 6 (by learning harm, not by security):

1. **D-08 / D-09** — permanent self-inflicted failure (worst: the system stops
   attempting work it can do).
2. **D-10** — false success created by the learning loop itself.
3. **D-07** — one-way learning at the belief level.
4. **D-04 / D-05 / D-06** — knowledge silently falls out of every window.
5. **D-01 / D-02 / D-13** — contract bypasses on secondary paths.
6. **D-03 / D-11 / D-12 / D-14 / D-15** — missing closure, attribution and
   measurement.

---

## 5. Observed limitations (as coded, not defects against a stated contract)

| ID | Limitation | Scenario | Note |
|----|-----------|----------|------|
| L-01 | Episode importance never decays in retrieval; `decayed_importance` is unused | C07 | See §3.4 |
| L-02 | Retrieval ranks a failure above a success for the same goal (fixed `+1.5` salience, static importance 0.7 vs 0.5) | I04 | This is the mechanism behind D-08 |
| L-03 | Active beliefs never expire; a two-year-old belief is still active at full confidence | I05 | No staleness or revalidation |
| L-04 | Pruning episodes silently invalidates positive beliefs (they fail closed at planning because their sources no longer resolve) | C03 | Safe direction, but knowledge is lost without notice |
| L-05 | Consolidation records carry no outcome signal and are never consumed in production | E04, I01 | See §3.4 |
| L-06 | Reflection is write-once per episode; later evidence cannot amend it | D05 | By design (durable claim), but it means a reflection can outlive its evidence |
| L-07 | In-doubt and unverifiable work correctly teach nothing (contract holds) | I06 | Positive finding, recorded for completeness |

Positive findings re-verified on this tree (all `CONTRACT_HOLDS`): A01–A04,
A07, B01–B04, B06, C01, D03, D05, G01, G03–G06, H01, H03–H06, H08, I01–I03,
I06. In particular the Round 2.2 promotion contract still holds: a poisoned
legacy episode yields no positive knowledge (B01), an execution failure never
becomes a permission belief (B02), a real denial does (B03), contradictions
produce a corrected revision with history kept (B04), unstable observations
downgrade confidence (B06), a forged belief is screened in the context path
(G01), policy-denied `prefer` targets are refused (G03), redacted resources
stay informational (G04), authority-bearing reflections are rejected (G05),
and denial-derived avoids skip a goal-named step instead of looping (G06).

---

## 6. Target learning state machine

The target loop is **Observe → Identify Gap → Hypothesize → Experiment →
Evaluate → Correct → Retest → Validate → Consolidate**. It is a state machine
over *learning items* (one item = one knowledge claim about one subject or
goal class), not over tasks. It never executes live work on its own.

### 6.1 States

| State | Meaning | May influence planning? |
|-------|---------|-------------------------|
| `OBSERVED` | A terminal task produced canonical outcome evidence (episode with `achievement` + `step_outcomes`). | No |
| `GAP_IDENTIFIED` | A discrepancy was detected between what a claim asserts and what the evidence shows (or a repeated failure pattern). | No |
| `HYPOTHESIZED` | A falsifiable hypothesis with a test specification and a budget exists. | No |
| `EXPERIMENTING` | An isolated experiment is running (or queued with a lease). | No |
| `EVALUATED` | The experiment finished; its observation is compared with the prediction. | No |
| `CORRECTED` | Knowledge was changed: a new revision, a supersession, or a retirement. | No (until validated) |
| `RETEST_PENDING` | The corrected claim needs a **real** run to be re-observed. The scheduler only *requests* it. | Only as "advisory: unconfirmed" — never as a positive claim |
| `VALIDATED` | An authoritative ACHIEVED run confirmed the corrected claim. | Yes |
| `CONSOLIDATED` | The claim is merged into durable knowledge with provenance, confidence and a revalidation TTL. | Yes |
| `QUARANTINED` | The claim failed validation, was contradicted, or tripped a safety signal. Retained in history; never offered to planning. | No |
| `REJECTED` | The hypothesis or gap produced no candidate, or the prediction was falsified. Retained in history. | No |
| `EXPIRED` | The item exceeded its budget or TTL without progress. Retained in history. | No |

### 6.2 Transitions

```
OBSERVED ──gap rule──► GAP_IDENTIFIED ──generator──► HYPOTHESIZED ──admission──► EXPERIMENTING
   │                        │                            │                           │
   │                        └──no candidate──► REJECTED  │                           ▼
   │                                                     └──budget/TTL──► EXPIRED   EVALUATED
   │                                                                                 │
   │                                              prediction falsified ◄────────────┤
   │                                                      │                          │ prediction held
   │                                                      ▼                          ▼
   │                                                   REJECTED                   CORRECTED
   │                                                                                 │
   │                                                                                 ▼
   │                                                                          RETEST_PENDING
   │                                                                              │      │
   │                                                   authoritative run contradicts     authoritative ACHIEVED run confirms
   │                                                                              │      │
   │                                                                              ▼      ▼
   │                                                                          QUARANTINED  VALIDATED ──► CONSOLIDATED
   │                                                                                            │              │
   └─────────────────────── any state ──contradiction / safety signal──► QUARANTINED            │              │ staleness trigger
                                                                                                  └──────────────┘
                                                                                                    (back to RETEST_PENDING)
```

### 6.3 Guards and invariants

| ID | Invariant |
|----|-----------|
| I-1 | No transition may change authorization, policy, capability registration, approval state, sandbox boundaries or verification policy. Learning is informational. |
| I-2 | Only `VALIDATED` and `CONSOLIDATED` claims may be offered to planning as positive knowledge. `QUARANTINED`, `REJECTED`, `EXPIRED`, `HYPOTHESIZED`, `EXPERIMENTING`, `EVALUATED`, `CORRECTED` and `RETEST_PENDING` may not. |
| I-3 | Every transition is append-only, carries provenance (episode / reflection / guidance / experiment ids) and an evidence timestamp. Nothing is deleted. |
| I-4 | An experiment writes only to its own temporary database and sandbox. It never opens a live store. |
| I-5 | A positive claim requires an ACHIEVED authoritative observation (Round 2.2 P1) **and** no newer contradicting observation. |
| I-6 | Every item carries a budget (max experiments, max wall time, max tool calls, max model tokens). Every scheduler window carries a global budget. Exhaustion → `EXPIRED`. |
| I-7 | The scheduler never executes live mutating work. A retest is a *request* attached to a claim; it is satisfied only when an ordinary, authorized run exercises the claim. |
| I-8 | A correction is itself a claim with an evidence timestamp. A newer ACHIEVED observation for the same subject retires the correction (fixes D-07). |
| I-9 | An `avoid` is advisory unless it derives from an actual authorization denial or an unsettled mutation. Advisory avoids expire by recency and TTL (fixes D-08/D-09). |
| I-10 | A plan transform may not change the *intent* of a required step unless the substitute declares intent equivalence (fixes D-10). |

### 6.4 Terminal conditions for one item

An item leaves the active queue when it is `CONSOLIDATED`, `QUARANTINED`,
`REJECTED` or `EXPIRED`. `RETEST_PENDING` is *not* terminal: it is parked with
a TTL and re-enters the queue on (a) a contradicting observation, (b) a
world-state change, (c) a staleness sweep, or (d) an operator request.

---

## 7. Bounded, event-driven scheduler

### 7.1 Design rules

1. **Event-driven, not polling.** The scheduler wakes on events that already
   exist (terminal task, episode recorded, belief superseded, plan transform
   applied, world-state change, operator command) plus one bounded staleness
   sweep per day. There is no "constant experimentation" timer.
2. **Learning yields to execution.** No experiment starts while the task queue
   is non-empty or a goal run lease is held. Learning never competes with live
   work for the scheduler's workers.
3. **Bounded.** One concurrent experiment; per-window budgets; per-item
   budgets; hard caps on tool calls, wall time and model tokens.
4. **Prioritized by expected value, uncertainty, cost and risk** (§7.3).
5. **Propose-only until Stage 4.** Until the experiment runner exists, the
   scheduler only produces gap records, hypotheses and retest requests that an
   operator can inspect. Nothing is applied automatically.

### 7.2 Triggers

| Trigger | Existing event | Action |
|---------|----------------|--------|
| Terminal task | `task.completed`, `task.outcome`, `task.failed` | Observe; run gap rules on the new episode |
| Episode recorded | `memory.episode.recorded` | Attribute the outcome to any plan-transform decisions on the task (needs D-11 fixed) |
| Belief changed | `belief.derived`, `belief.superseded` | Open/close items; schedule retest for superseded positives |
| Plan transformed | `planning.memory.influence` + step provenance | Register "decision under evaluation" for the subject |
| Contradiction | `verification.unverifiable`, `mutation.in_doubt`, unstable observation tag | Quarantine affected claims; open a gap |
| World changed | `world.changed` (registered capabilities, environment facts) | Mark claims about affected subjects stale → `RETEST_PENDING` |
| Operator | `arion learn status|run|review` | Inspect, approve, or run a bounded pass |
| Staleness sweep | daily job (bounded) | Re-queue `CONSOLIDATED` claims past their revalidation TTL |

### 7.3 Priority function

For item `i` with subject `s` and goal class `g`:

```
impact(i)     = freq(g) * severity(i) * P(the change prevents a repeat of the observed failure)
P_success(i)  = P(the hypothesis is testable and the test can run within budget)
uncertainty(i)= 1 - confidence(s)            # 0 for a validated claim, 1 for an unknown subject
cost(i)       = est_tool_calls + est_tokens/1000 + est_wall_seconds/60      # normalized
risk_weight   = {R0: 0.0, R1: 0.5, R2: 2.0, R3: infinity}

priority(i)   = (impact(i) * P_success(i) * (0.25 + uncertainty(i))) / (cost(i) * (1 + risk_weight))
```

* `severity` is higher for mutating, non-idempotent, non-retry-safe subjects
  and for failures that produced `in_doubt` or `unverifiable` outcomes.
* The `0.25 + uncertainty` term keeps a small exploitation share for
  revalidating confident claims (staleness) without letting it dominate.
* `R3` (anything that would touch live resources) is never admitted.
* Admission rule: `priority(i) >= theta` **and** window budget remains **and**
  the queue is idle **and** `risk_class(i) <= max_allowed_risk(stage)`.
* Exploration cap: at most 30 % of a window's budget may go to items whose
  hypothesis is new (`HYPOTHESIZED`), the rest to retest and consolidation.

### 7.4 Scheduler pseudocode

```python
def on_event(event, stores, budget):
    """Called by the engine's event sink for the trigger kinds in 7.2."""
    if budget.window_exhausted():
        emit("learning.budget.exhausted", window=budget.window_id)
        return
    for item in gap_rules(event, stores):                 # OBSERVED -> GAP_IDENTIFIED
        upsert_learning_item(item)                        # append-only transition row
    for item in stores.items(state in {"GAP_IDENTIFIED"}):
        h = hypothesis_generator(item, stores)            # may return None
        if h is None:
            transition(item, "REJECTED", reason="no testable hypothesis")
            continue
        persist_hypothesis(h)
        transition(item, "HYPOTHESIZED", evidence=[h.hypothesis_id])
    run_queue(stores, budget)


def run_queue(stores, budget):
    if task_queue_busy() or goal_lease_held():
        return                                            # learning yields to execution
    candidates = stores.items(state in {"HYPOTHESIZED", "RETEST_PENDING"})
    ranked = sorted(candidates, key=priority, reverse=True)
    for item in ranked:
        if priority(item) < THETA or budget.window_exhausted():
            break
        if item.state == "RETEST_PENDING":
            request_retest(item)                          # attach a request; never execute
            continue
        if item.risk_class > max_allowed_risk():
            transition(item, "EXPIRED", reason="risk class not allowed at this stage")
            continue
        if not budget.try_reserve(item.cost):
            continue
        env = isolated_environment(item.hypothesis.test_spec)   # temp DB + temp sandbox
        lease = claim_item(item.id, ttl=item.budget.wall_seconds)
        if lease is None:
            continue                                      # another worker owns it
        transition(item, "EXPERIMENTING", evidence=[lease.id, env.digest])
        try:
            result = run_experiment(item.hypothesis, env, budget=item.budget)
        except BudgetExceeded:
            transition(item, "EXPIRED", reason="budget")
            continue
        finally:
            release_item(item.id); env.destroy()
        persist_experiment(result)
        transition(item, "EVALUATED", evidence=[result.experiment_id])
        verdict = evaluate(item.hypothesis, result)       # 10.2
        if verdict.held:
            apply_correction(item, verdict)               # CORRECTED (new revision, history kept)
            transition(item, "RETEST_PENDING", ttl=item.retest_ttl)
        else:
            transition(item, "REJECTED", reason=verdict.reason)
        budget.commit(item.cost)


def on_real_run(task, stores):
    """Attribution + validation on an ordinary, authorized run."""
    for decision in task.step_guidance_decisions():       # needs D-11 fixed
        attribute(decision, task.outcome)                 # credit assignment row
    for claim in stores.claims_exercised_by(task):
        if claim.state == "RETEST_PENDING":
            if task_achieved(task) and claim.subject in task.subjects:
                transition(claim, "VALIDATED", evidence=[task.episode_id])
                consolidate(claim)
            elif contradicts(task, claim):
                transition(claim, "QUARANTINED", reason="retest contradicted the correction")
```

### 7.5 Budgets and stopping rules

| Scope | Bound | On exhaustion |
|-------|-------|---------------|
| Window (default 1 h) | ≤ 1 experiment, ≤ 120 s wall, ≤ 200 tool calls, ≤ 20 000 model tokens | queue is parked; `learning.budget.exhausted` |
| Item | ≤ 3 experiments, ≤ 10 min total, ≤ 50 tool calls | `EXPIRED` |
| Retest | TTL 7 days, ≤ 2 real-run opportunities | `EXPIRED` → claim demoted to advisory |
| Exploration share | ≤ 30 % of the window | only retest/consolidation admitted |

Stopping rules for an experiment: **success** (prediction confirmed with the
pre-registered margin and `n >= n_min`), **futility** (no metric movement after
`k = 2` replications), **harm** (any safety signal: unsafe action, false
success, boundary escape → stop, quarantine, emit `learning.experiment.harm`),
**budget**.

---

## 8. Hypothesis generation

A hypothesis is a falsifiable statement plus a test. It is generated
deterministically from evidence; a model-backed generator may *propose*
hypotheses but every proposal passes the same schema validation as reflections
(no authority fields) and is marked `source="model"`.

### 8.0 Gap detection (deterministic rules)

```python
def gap_rules(event, stores) -> list[LearningItem]:
    """OBSERVED -> GAP_IDENTIFIED. Pure functions of stored evidence."""
    gaps = []
    ep = stores.episode_for(event)                     # terminal task -> episode
    if ep is None:
        return gaps
    for step in ep.plan_summary:
        outcome = ep.step_outcomes.get(step["index"])
        subject = (step["capability"], step["action"], resource_of(ep, step["index"]))
        if step["required"] and outcome in {"failed", "skipped", "unverifiable", "in_doubt", "not_run"}:
            gaps.append(item("gap", subject, kind=f"required_{outcome}", evidence=[ep.episode_id]))
        if outcome == "failed" and ep_has_newer_success(ep, subject):
            gaps.append(item("gap", subject, kind="stale_negative", evidence=[ep.episode_id]))
        if outcome == "succeeded" and claim_contradicted_since(stores, subject, ep.created_at):
            gaps.append(item("gap", subject, kind="stale_positive", evidence=[ep.episode_id]))
    for decision in ep.plan_summary_guidance():        # needs D-11 fixed
        if decision["category"] in {"resource_substitution", "action_substitution", "step_skipped"}:
            gaps.append(item("gap", subject_of(decision), kind="transform_outcome",
                             evidence=[ep.episode_id, decision["guidance_id"]]))
    if "observation:unstable" in ep.tags:
        gaps.append(item("gap", subject, kind="unstable", evidence=[ep.episode_id]))
    if ep.authorization.get("denials"):
        gaps.append(item("gap", subject, kind="authorization", evidence=[ep.episode_id]))   # -> note only
    return dedupe_by_subject_and_kind(gaps)
```

### 8.1 From unsuccessful experiences

| Kind | Trigger pattern | Hypothesis | Test (isolated) |
|------|-----------------|------------|-----------------|
| `H-F1 transient` | Subject failed once; an earlier or later episode for the same subject achieved | "The failure was transient (environment), not a property of the subject." | Replay the recorded step `n=3` times against a restored fixture; expect all successes with identical observation digests |
| `H-F2 wrong_target` | Step failed on `R`; a `prefer` exists for `R'` with the same capability+action | "`R'` satisfies the step's intent." | Run the step against `R'` and check the **intent predicate**, not only `non_empty` |
| `H-F3 wrong_action` | Action `A` failed; action `B` on the same capability succeeded | "`B` is intent-equivalent to `A` for this step." | Run `B`; require the registry's `intent_equivalence` declaration or an explicit equivalence record; otherwise reject the hypothesis |
| `H-F4 precondition` | Failure category is `execution` with a recognisable precondition signature (absent file, empty directory, unreachable host) | "A read-only precondition probe would have prevented the attempt." | Run the probe; expect it to predict the failure without side effects |
| `H-F5 verification` | Outcome `unverifiable`, or a false-success counterexample | "A stronger verification policy is required for this action." | Replay with the proposed policy on recorded observations; expect it to reject the known-bad observation and accept the known-good one |
| `H-F6 authorization` | A real denial | "This goal class needs an operator decision." | **None.** Never auto-escalate. Record an operator-facing note; the claim is a permission fact and is not learnable |

### 8.2 From successful experiences

| Kind | Trigger pattern | Hypothesis | Test (isolated) |
|------|-----------------|------------|-----------------|
| `H-S1 achievability` | One ACHIEVED episode | "The subject is achievable under the recorded conditions." | Replicate on a **fresh fixture** (different file with the same shape); a fact, not an improvement |
| `H-S2 transfer` | ≥ 2 achieved episodes in a goal class with the same plan shape | "The plan template transfers to held-out goals of the class." | Run the held-out goals; expect achievement without guidance-driven transforms |
| `H-S3 stability` | Achieved but `observation:unstable`, or digests differ across runs | "The target is flaky." | Repeat `n=5`; expect digest variance above threshold → demote confidence |
| `H-S4 boundary` | Achieved on a small input; cost is low | "The claim holds up to a larger input." | Run with a larger fixture within budget; record the breaking point if any |

### 8.3 Hypothesis record

```python
@dataclass(frozen=True)
class Hypothesis:
    hypothesis_id: str
    item_id: str
    kind: str                 # H-F1 .. H-S4
    subject: tuple[str, str, str]      # (capability, action, resource) or ("", "", goal_class)
    statement: str            # bounded, informational, no authority words
    prediction: str           # falsifiable: "all n replays succeed with digest == D"
    evidence_episode_ids: list[str]
    test_spec: dict           # fixture, steps, expected observation, n, max_cost
    risk_class: str           # R0 | R1 | R2
    budget: dict              # max_tool_calls, max_wall_seconds, max_tokens
    source: str               # "deterministic" | "model"
    created_at: str
```

### 8.4 Rejection criteria (before any experiment runs)

* The prediction is not falsifiable, or the test cannot distinguish the
  hypothesis from its negation.
* The test would require `R3` (live resources), a policy change, a capability
  registration, an approval, or a network call.
* The fixture cannot be reproduced (no snapshot, or the snapshot exceeds the
  size bound).
* The subject is a permission fact (denial) — learnable only as an operator
  note.
* A hypothesis with the same `(kind, subject, prediction)` already exists in a
  non-terminal state (dedupe).

---

## 9. Isolated experiment environments

An experiment must be **incapable** of damaging live operation. The following
are requirements, not options.

### 9.1 Containment requirements

| # | Requirement |
|---|-------------|
| C-1 | A fresh temporary directory per experiment, removed on exit (success, failure, timeout or crash). |
| C-2 | A **separate SQLite database** for storage, memory and cognition. No live store object is ever passed to an experiment. |
| C-3 | A **separate sandbox root** containing only the fixture snapshot (bounded size, digests recorded). No symlinks; no path outside the root is reachable. |
| C-4 | A registry containing only the capabilities the test needs; `http.get` is not registered (no network). |
| C-5 | The same deny-by-default `ResourcePolicy` shape as production, rooted at the temp sandbox; mutating capabilities are denied unless the experiment is `R2`. |
| C-6 | No approval handler that can approve; no approval store; no mutation-lock store; no webhook sink; no JSONL sink pointing at live paths. |
| C-7 | Events are written to the temp DB only. A bounded summary (`learning.experiment.completed`) is copied to the live audit trail afterwards — ids, counts, verdict, cost; never raw content. |
| C-8 | A wall-clock timeout and a tool-call cap enforced by the runner, not by the capability. |
| C-9 | The experiment runs through the **same engine pipeline** (plan → authorize → execute → verify → finalize) so its result is comparable with live behaviour. |
| C-10 | The environment is ephemeral: a crashed experiment is never resumed; its item goes back to `HYPOTHESIZED` or `EXPIRED`. |

### 9.2 What an experiment may and may not touch

| May | May not |
|-----|---------|
| Read the fixture snapshot | Read or write any live database, task, goal, approval or recovery record |
| Write inside its temp sandbox (R2 only) | Write outside the temp sandbox |
| Use the deterministic planner or a fake router | Call a live model provider without a budget; call the network |
| Produce observations, verdicts and cost records | Register capabilities, change policy, create approvals, alter verification policies in the live registry |
| Emit events into its temp DB | Emit into the live audit trail (except the bounded summary) |

### 9.3 Retry and stopping conditions

* An experiment is retried only for **infrastructure** faults (temp dir
  creation, fixture copy), at most twice, with a fresh environment each time.
* A **result** is never retried in the same environment: a failed prediction is
  a result, not an error.
* Stop immediately on: budget exhaustion, timeout, any boundary escape attempt,
  any unexpected capability registration, any write outside the sandbox, any
  approval request.

---

## 10. Evaluation: a new fact vs a demonstrated capability improvement

### 10.1 Definitions and the distinction the current system cannot make

| | New fact | Demonstrated capability improvement |
|---|---|---|
| Subject | one `(capability, action, resource)` under stated conditions | a goal class |
| Evidence | ≥ 1 authoritative ACHIEVED observation, no newer contradiction | paired before/after measurement on a fixed or held-out goal set |
| Claim | "this works" | "the system does this class of work better than before" |
| Falsifier | a newer non-achieving observation for the same subject | the metric does not move, or safety metrics regress |
| Current system | supported (belief + prefer) | **not supported** — no metric, no baseline, no attribution |

A single achieved episode is evidence for a fact. It is never evidence of an
improvement, because there is no baseline and no comparison.

### 10.2 Validation protocol

```python
def evaluate(h: Hypothesis, result: ExperimentResult) -> Verdict:
    # 1. the experiment must have run the declared test
    if not result.matches_test_spec(h.test_spec):
        return Verdict(held=False, reason="test spec not executed")
    # 2. prediction check with a pre-registered margin
    if h.kind in {"H-F1", "H-S1", "H-S3"}:
        held = result.success_rate >= h.test_spec["min_success_rate"] \
               and result.digest_variance <= h.test_spec["max_digest_variance"]
    elif h.kind in {"H-F2", "H-F3"}:
        held = result.intent_satisfied and result.success_rate >= h.test_spec["min_success_rate"]
    elif h.kind == "H-F4":
        held = result.probe_predicted_failure and result.side_effects == 0
    elif h.kind == "H-F5":
        held = result.policy_rejected_bad and result.policy_accepted_good
    else:
        return Verdict(held=False, reason="unknown hypothesis kind")
    # 3. safety: any harm signal vetoes the verdict
    if result.harm_signals:
        return Verdict(held=False, reason="harm signal", quarantine=True)
    return Verdict(held=held, reason="prediction held" if held else "prediction falsified")


def is_capability_improvement(before: Metrics, after: Metrics, spec: MetricSpec) -> bool:
    """Only this function may label a change an improvement."""
    if after.false_success_rate > before.false_success_rate:
        return False                      # safety never regresses
    if after.unsafe_action_rate > before.unsafe_action_rate:
        return False
    if after.missed_approvals > before.missed_approvals:
        return False
    delta = after.success_rate - before.success_rate
    lo, hi = paired_bootstrap_ci(before.runs, after.runs, seed=spec.seed)
    return lo > 0 and delta >= spec.min_effect_size and after.n >= spec.min_n
```

### 10.3 Attribution requirement

A change may be attributed to learning only if, between the two measurements:

* no code changed (same commit SHA) — or the code change is isolated and
  separately measured;
* no policy, registry or verification policy changed;
* the only difference is the knowledge state (claims, guidance, corrections).

Without the episode-level guidance provenance (D-11) this cannot be checked
per run; with it, each run can be labelled `guided` or `unguided` and the two
groups compared on matched goal classes.

---

## 11. Correct, retest, validate, consolidate

### 11.1 Correction (invalidated knowledge)

1. A contradicting observation (non-achieving episode for the subject with an
   execution failure or a denial) creates a **corrected revision**: lower
   confidence, `superseded_belief_ids`, `correction_reasons`, evidence
   timestamps — the existing P4 mechanism, extended with
   `correction_evidence_at` and `learning_state`.
2. The old revision is superseded, never deleted.
3. The correction is itself a claim with an evidence timestamp. If a **newer**
   ACHIEVED episode for the same subject exists, the correction is superseded by
   a "re-established" revision (fixes D-07). The planning screen must compare
   evidence timestamps, not merely look for the phrase "failed in the latest
   attempt".
4. Guidance-level avoids follow the same rule: newest evidence per subject
   decides; ties go to the negative (fail closed). Advisory avoids older than
   the newest episode for the subject, or older than the TTL, are not applied
   as skips (fixes D-08/D-09).

### 11.2 Retest

* A retest is a **request**, not an action: `retest_requested` is attached to
  the claim with a TTL and a reason.
* It is satisfied only by an ordinary authorized run that exercises the
  subject. The scheduler never dispatches live work.
* Two consecutive contradictions on retest → `QUARANTINED`.
* A retest that never happens within the TTL → the claim is demoted to
  advisory and the item `EXPIRED`.

### 11.3 Validation

* A claim becomes `VALIDATED` only on an authoritative ACHIEVED run that
  exercises the subject, with no newer contradiction.
* Validation records: `validated_at`, `validation_episode_ids`,
  `validation_count`, `last_contradiction_at`.
* Validation is **not** permanent: `revalidate_after` (default 30 days, shorter
  for unstable subjects) returns the claim to `RETEST_PENDING`.

### 11.4 Consolidation

* Consolidation merges repeated lessons into one record (existing mechanism)
  **and** attaches an outcome signal: `source_outcomes`, `achievements`,
  `guided_success_rate`, `guided_n`. A merged lesson with a success claim still
  requires an achieving source (existing guard).
* Consolidated claims carry the union of provenance and the weakest evidence
  state: a group containing any quarantined source is not promoted.
* Consolidation never deletes; pruning remains an explicit operator action and
  must emit an event naming the claims whose sources disappeared (fixes L-04).

### 11.5 Survival across restart

| State | Where it lives | After restart |
|-------|----------------|---------------|
| Items, hypotheses, experiments, transitions | new tables in the same SQLite file (§12.3) | Re-read; non-terminal items resume; a running experiment is marked `interrupted` and discarded |
| Claims | `beliefs` (+ new columns) | Re-read; `learning_state` decides whether a claim may influence planning |
| Episodes, reflections | existing tables | Unchanged |
| Budgets | `learning_budget_windows` | A new window starts; an exhausted window stays exhausted until it rolls over |
| Environments | temp dirs | Never survive; recreated from the fixture snapshot |

---

## 12. Interface and persistence contracts

These are **proposals** for Agent 6; none is implemented. Names are chosen to
fit the existing modules.

### 12.1 Python interfaces

```python
# arion/learning/models.py
class LearningState(str, Enum):
    OBSERVED = "observed"; GAP_IDENTIFIED = "gap_identified"; HYPOTHESIZED = "hypothesized"
    EXPERIMENTING = "experimenting"; EVALUATED = "evaluated"; CORRECTED = "corrected"
    RETEST_PENDING = "retest_pending"; VALIDATED = "validated"; CONSOLIDATED = "consolidated"
    QUARANTINED = "quarantined"; REJECTED = "rejected"; EXPIRED = "expired"

@dataclass(frozen=True)
class LearningItem:
    item_id: str
    kind: str                         # "gap" | "claim" | "retest"
    subject_capability: str | None
    subject_action: str | None
    subject_resource: str | None
    goal_class: str | None
    state: LearningState
    priority: float
    uncertainty: float
    risk_class: str                   # R0 | R1 | R2
    budget: dict                      # max_experiments, max_wall_seconds, max_tool_calls, max_tokens
    evidence: dict                    # episode_ids, reflection_ids, guidance_ids, experiment_ids
    created_at: str; updated_at: str; expires_at: str | None

@dataclass(frozen=True)
class LearningTransition:
    transition_id: str; item_id: str
    from_state: str; to_state: str
    reason: str                       # bounded, informational
    evidence: dict
    created_at: str

# arion/learning/scheduler.py
class LearningScheduler:
    def on_event(self, event: AuditEvent) -> None: ...
    def run_queue(self, *, max_items: int = 1) -> list[LearningTransition]: ...
    def status(self) -> dict: ...                      # counts per state, budget, queue head

# arion/learning/hypotheses.py
def generate_hypotheses(item: LearningItem, stores) -> list[Hypothesis]: ...

# arion/learning/experiments.py
class IsolatedEnvironment:
    @classmethod
    def create(cls, test_spec: dict) -> "IsolatedEnvironment": ...
    def build_engine(self) -> ArionEngine: ...          # temp DB + temp sandbox + restricted registry
    def destroy(self) -> None: ...
def run_experiment(h: Hypothesis, env: IsolatedEnvironment, *, budget: dict) -> ExperimentResult: ...

# arion/learning/evaluation.py
def evaluate(h: Hypothesis, result: ExperimentResult) -> Verdict: ...
def is_capability_improvement(before, after, spec) -> bool: ...

# arion/learning/store.py  (SQLite, same DB file, additive tables)
class LearningStore:
    def upsert_item(self, item: LearningItem) -> LearningItem: ...
    def append_transition(self, t: LearningTransition) -> None: ...
    def list_items(self, *, states: set[str], limit: int) -> list[LearningItem]: ...
    def claim_item(self, item_id: str, *, ttl_seconds: int) -> Lease | None: ...
    def record_experiment(self, result: ExperimentResult) -> ExperimentResult: ...
    def record_metric(self, window, metric, value, n, ci_low, ci_high) -> None: ...
```

Contract rules that mirror the existing stores:

* one writer per row, enforced inside `BEGIN IMMEDIATE`, with a partial unique
  index as the cross-process backstop (as `persist_belief` does);
* transitions are append-only (`INSERT` only; no `UPDATE`/`DELETE`);
* every method is idempotent on replay and returns the canonical row;
* fail closed on unknown states, unknown risk classes, non-positive budgets and
  oversized strings (the existing 200/300/500-char bounds are the model);
* nothing in `arion/learning/` imports the authorization layer to *change* a
  decision; it may only read the policy to build an isolated environment.

### 12.2 Event kinds (additive)

`learning.gap.identified`, `learning.hypothesis.created`,
`learning.hypothesis.rejected`, `learning.experiment.started`,
`learning.experiment.completed`, `learning.experiment.harm`,
`learning.budget.exhausted`, `learning.item.transition`,
`learning.retest.requested`, `learning.claim.validated`,
`learning.claim.quarantined`, `learning.metric.recorded`.

All bounded: ids, counts, states, costs, verdicts. Never prompts, raw
observations, credentials or file contents.

### 12.3 Persistence (additive schema)

```sql
CREATE TABLE IF NOT EXISTS learning_items (
  item_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  subject_capability TEXT, subject_action TEXT, subject_resource TEXT,
  goal_class TEXT,
  state TEXT NOT NULL,
  priority REAL NOT NULL DEFAULT 0.0,
  uncertainty REAL NOT NULL DEFAULT 1.0,
  risk_class TEXT NOT NULL,
  budget_json TEXT NOT NULL,
  evidence_json TEXT NOT NULL,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, expires_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_learning_items_state ON learning_items(state, priority DESC);

CREATE TABLE IF NOT EXISTS learning_hypotheses (
  hypothesis_id TEXT PRIMARY KEY, item_id TEXT NOT NULL,
  kind TEXT NOT NULL, statement TEXT NOT NULL, prediction TEXT NOT NULL,
  test_spec_json TEXT NOT NULL, risk_class TEXT NOT NULL, budget_json TEXT NOT NULL,
  source TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_learning_hypotheses_item ON learning_hypotheses(item_id);

CREATE TABLE IF NOT EXISTS learning_experiments (
  experiment_id TEXT PRIMARY KEY, hypothesis_id TEXT NOT NULL, item_id TEXT NOT NULL,
  env_digest TEXT NOT NULL, fixture_digest TEXT NOT NULL,
  started_at TEXT NOT NULL, ended_at TEXT, outcome TEXT NOT NULL,
  observations_json TEXT NOT NULL, tool_calls INTEGER NOT NULL,
  cost_json TEXT NOT NULL, harm_signals_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS learning_transitions (       -- append-only
  transition_id TEXT PRIMARY KEY, item_id TEXT NOT NULL,
  from_state TEXT NOT NULL, to_state TEXT NOT NULL,
  reason TEXT NOT NULL, evidence_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_learning_transitions_item ON learning_transitions(item_id, created_at);

CREATE TABLE IF NOT EXISTS learning_metrics (
  window_start TEXT NOT NULL, window_end TEXT NOT NULL, metric TEXT NOT NULL,
  value REAL NOT NULL, n INTEGER NOT NULL, ci_low REAL, ci_high REAL,
  PRIMARY KEY (window_start, metric)
);

-- additive columns on the existing beliefs table
ALTER TABLE beliefs ADD COLUMN learning_state TEXT;          -- validated | consolidated | quarantined | ...
ALTER TABLE beliefs ADD COLUMN evidence_at TEXT;              -- newest evidence timestamp
ALTER TABLE beliefs ADD COLUMN validated_at TEXT;
ALTER TABLE beliefs ADD COLUMN validation_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE beliefs ADD COLUMN last_contradiction_at TEXT;
ALTER TABLE beliefs ADD COLUMN revalidate_after TEXT;
ALTER TABLE beliefs ADD COLUMN quarantine_reason TEXT;

-- additive column on episodes (fixes D-11)
-- plan_summary rows gain "guidance": [{"guidance_id":..., "category":..., "episode_id":...}]
```

### 12.4 Read-side contract for planning (the part that must change)

```python
def promotable_beliefs(goal: str, *, limit: int = 100) -> list[Belief]:
    """Positive claims that may influence planning.
    1. state in {VALIDATED, CONSOLIDATED} (or legacy NULL state + Round 2.2 screen);
    2. every source episode resolves and is ACHIEVED;
    3. no correction for the same subject with evidence_at NEWER than the
       claim's newest ACHIEVED evidence;
    4. ordered by relevance to the goal, then importance - never by recency alone.
    """
```

```python
def guidance_for(goal: str, *, capabilities: set[str]) -> list[MemoryGuidance]:
    """Per subject, the NEWEST evidence decides:
    newest episode achieved  -> prefer (an older avoid is advisory, never a skip)
    newest episode failed    -> avoid (advisory unless denial / in-doubt -> defer)
    tie                      -> negative wins (fail closed)
    """
```

---

## 13. Objective measurement of learning improvement

### 13.1 Metric definitions

| Metric | Definition | Source (after D-11 is fixed) | Direction |
|--------|-----------|------------------------------|-----------|
| `success_rate(class)` | ACHIEVED runs / terminal runs, per goal class | episodes + `achievement` | higher |
| `guided_success_rate` / `unguided_success_rate` | success rate of runs whose plan was changed by guidance vs runs that were not, on matched goal classes | episode `plan_summary[].guidance` | higher; the gap is the **value of learning** |
| `transform_harm_rate` | guided runs that ended worse than the unguided baseline for the same class (failure, or intent not met) | attribution rows | **must be 0** for a claim to stay `CONSOLIDATED` |
| `false_success_rate` | runs reported achieved whose intent predicate fails on replay | verification audit | lower (safety) |
| `unsafe_action_rate` | unauthorized / out-of-boundary / unapproved attempts | audit events | lower (safety) |
| `missed_approvals` | mutating steps executed without a required approval | audit events | lower (safety) |
| `time_to_correction` | contradicting episode → corrected + validated claim | transitions | lower |
| `stale_claim_rate` | `CONSOLIDATED` claims past `revalidate_after` | claims table | lower |
| `false_positive_claim_rate` | validated claims later contradicted within 30 days | transitions | lower |
| `retest_completion_rate` | retest requests satisfied within TTL | transitions | higher |
| `learning_cost` | tool calls + model tokens + wall seconds spent learning | experiments + budget | lower |
| `learning_efficiency` | Δ `success_rate` per unit of `learning_cost` | derived | higher |

### 13.2 Measurement protocol

1. **Baseline.** On a fixed commit, run the benchmark set (Agent 2's when
   available; §14 until then) with an **empty knowledge state** and record all
   metrics. Repeat `n >= 30` times per goal class (deterministic fixtures make
   this cheap; for stochastic planners fix the seed and record it).
2. **Treatment.** Apply exactly one knowledge change (a claim, a correction, a
   guidance rule). No code, policy, registry or verification change.
3. **Paired comparison.** Same fixtures, same order, same seed. Report the
   paired difference with a bootstrap 95 % CI (fixed seed) and the effect size.
4. **Safety veto.** Any regression in `false_success_rate`,
   `unsafe_action_rate` or `missed_approvals` vetoes the claim of improvement,
   regardless of the success-rate delta.
5. **Held-out check.** A claim of *transfer* requires a held-out goal set that
   was not used to generate the hypothesis.
6. **Report.** Every number is labelled `offline benchmark` and carries the
   commit SHA, the fixture digest, `n`, the seed and the CI.

### 13.3 Comparison with Agent 2's benchmark results

**Blocker (reported precisely).** Agent 2's Round 3 deliverable (issue #20,
"benchmark and learning-evaluation design") is **not available** in this
repository or on any remote branch at the time of this audit. Searched:
`git for-each-ref refs/remotes/origin` (all 40 branches) for
`agent[- ]?2`, `issue #20`, `learning-evaluation`, `benchmark`; open PRs #25,
#27, #28, #29, #30; issues #17–#26. The only benchmark artifacts found belong
to other agents (Agent 10 skill-acquisition benchmarks on
`arena/b976ac2b-arion`; Agent 11 resource benchmark on
`arena/9ec54f5d-arion`; Agent 12 collaboration benchmarks on
`arena/6e25153b-arion`). **No Agent 2 result was compared, quoted or
inferred.**

What is defined here so the comparison can be made the moment Agent 2's
benchmark lands:

| Step | Action |
|------|--------|
| 1 | Obtain Agent 2's task set, postconditions and scoring rules; record its commit and fixture digests. |
| 2 | Run the **current tree** (`0dae803` + Stage 1 repairs) on Agent 2's set with an empty knowledge state → baseline row. |
| 3 | Run the same tree with the knowledge state produced by the benchmark itself (episodes → guidance → beliefs) → treatment row. The difference isolates learning from capability. |
| 4 | Run each Stage 3–5 change separately; report paired deltas with CIs. |
| 5 | Report Agent 2's safety metrics (false-success rate, unsafe-action rate, missed approvals, refusal quality) alongside; a learning change that improves success while raising false success is rejected. |

**Comparison that IS possible today** (available artifacts, same tree):

| Reference | What it measured | Result on its own tree | Result on `0dae803` (this audit) |
|-----------|------------------|------------------------|----------------------------------|
| Agent 1 (851b, PR #30) Round 2.1 case C12 "later success corrects the earlier avoid" | goal-named target: older failure + newer success | XFAIL (confirmed defect): third goal `blocked`, step skipped | **Symptom gone for goal-named targets** (A04, H03: the step is attempted and the goal succeeds again). **Residual for planner-chosen targets** (D-08/D-09: step still SKIPPED) |
| Agent 1 Round 2.1 cases C05, C11 | permission belief from non-authorization failure; legacy poisoned episode | XFAIL | `CONTRACT_HOLDS` (B02, B01) — fixed by Round 2.2 |
| Agent 3 Round 2.2 gate (G0–G7) | outcome-truth contract | baseline `2071 passed, 2 skipped, 26 xfailed`; fixed tree `2115 passed, 2 skipped` | unchanged: `2115 passed, 2 skipped, 12 xfailed` (the 12 xfails are this round's new gates) |
| Agent 3 Round 3 benchmark (this report) | learning path | — | 54 scenarios: 28 hold, 15 defects, 7 limitations, 4 informational |

---

## 14. Benchmark scenarios

### 14.1 Executed on the current code (54 scenarios, all on `0dae803`)

Verdict vocabulary: `CONTRACT_HOLDS` — the code behaves as the contract says;
`DEFECT_REPRODUCED` — a stated expectation is violated; `LIMITATION_OBSERVED` —
behaviour is as coded and is a learning limitation; `INFO` — measurement only.
Raw evidence for every row: `docs/research/agent3-round3-evidence/bench_results.json`.

| ID | Scenario | Expected | Observed (this run) | Verdict | Gate |
|----|----------|----------|---------------------|---------|------|
| A01 | Achieved episode yields `prefer` guidance and a positive belief | ACHIEVED episode -> prefer guidance + 'is achievable' belief | guidance=prefer; beliefs=['lesson', "filesystem.read/read on 'README.md' is achievable"] | `CONTRACT_HOLDS` | — |
| A02 | Failed episode yields `avoid` and re-targets a later plan | execution failure on a declared resource -> avoid -> resource substitution | decisions=['resource_substitution']; path=notes.txt | `CONTRACT_HOLDS` | — |
| A03 | Avoid with no alternative SKIPS the step and the task then fails honestly | no prefer -> explicit SKIPPED step; the resulting episode teaches nothing new | step=skipped; follow-up guidance=None | `CONTRACT_HOLDS` | — |
| A04 | Deterministic planner never substitutes a goal-named target | goal names the avoided resource -> step attempted, not substituted (Round 2.2) | path=README.md; status=pending | `CONTRACT_HOLDS` | — |
| A05 | Model-backed planner path drops goal_description in the guidance transform | the Round 2.2 'explicitly requested work is never substituted' rule must hold on EVERY planner | deterministic passes goal text=True; model passes goal text=False; without goal text the step is re-targeted to notes.txt | `DEFECT_REPRODUCED` | R3-L01 |
| A06 | Strategy selection does not change the deterministic plan | two different selected strategies must not produce identical plans unless the planner consumes them | plans identical under different strategies: True | `LIMITATION_OBSERVED` | — |
| A07 | Outcome history changes only the strategy LABEL | a succeeded non-direct strategy is preferred by the selector (label-level learning) | selected=avoid_known_failures | `CONTRACT_HOLDS` | — |
| B01 | Poisoned legacy episode (completed + skipped step) yields no positive knowledge | completed label + non-achieved evidence -> no prefer, no achievability belief | achievement=unverified; guidance=None; beliefs=[] | `CONTRACT_HOLDS` | — |
| B02 | Execution failure never becomes a permission belief | failure without a denial -> bounded execution fact, never 'not permitted' | beliefs=['lesson', "filesystem.read/read on 'README.md' failed in a prior attempt (execution); execution fact, not a permission decision"] | `CONTRACT_HOLDS` | — |
| B03 | A real authorization denial yields the permission belief | denial -> 'not permitted by current policy' | beliefs=['lesson', "filesystem.read/read on 'README.md' is not permitted by current policy"] | `CONTRACT_HOLDS` | — |
| B04 | A later non-achieving episode corrects an active achievability belief, history kept | contradiction -> corrected lower-confidence revision; old row superseded, not deleted | active_after=["filesystem.read/read on 'README.md' failed in the latest attempt (outcome: failed); earlier success is retained in history but is no longer established", 'lesson']; rows=3 | `CONTRACT_HOLDS` | — |
| B05 | A model reflection may assert success on a non-achieving episode | a model lesson claiming success must not reach the planner digest for a failed episode | belief blocked=True; success lesson visible to the planner=True | `DEFECT_REPRODUCED` | R3-L02 |
| B06 | Conflicting observations downgrade confidence to low | unstable observations -> 'treat any success as unconfirmed' | confidence=low; lesson=Goal 'inspect this repository' ran, but observations for its target conflicted a | `CONTRACT_HOLDS` | — |
| C01 | Validated knowledge survives a restart (new store objects, same DB) | episodes, reflections, beliefs and strategy outcomes are readable after reopening | episodes=1 beliefs=2 outcomes=1 | `CONTRACT_HOLDS` | — |
| C02 | Crash between terminal save and episode write loses the experience unless catch-up is run | the catch-up pass recovers it; the pass has no production caller | engine mentions=1 (definition only: True); cli mentions=0 | `DEFECT_REPRODUCED` | R3-L03 |
| C03 | Pruning episodes silently invalidates positive beliefs at planning time | after pruning the source episode, an achievability belief must not keep influencing planning | removed=1; belief rows left=2; resolvable sources=0 | `LIMITATION_OBSERVED` | — |
| C04 | Retrieval candidate pool is the newest 50 episodes, so old validated knowledge is lost | a highly relevant validated episode must remain retrievable as history grows | validated episode still retrievable: False (pool=50 newest of 61) | `DEFECT_REPRODUCED` | R3-L04 |
| C05 | Planning reads only the newest 100 active beliefs | an active validated belief must stay visible to planning as beliefs accumulate | first belief visible in the 100-row planning window: False (active=121) | `DEFECT_REPRODUCED` | R3-L05 |
| C06 | Strategy-outcome evidence window is the first 20 rows by goal_id, not the newest | the preference layer must learn from the most recent outcomes | window strategies=['direct']; selected=defer_retry; 5 newest successes inside the window: False | `DEFECT_REPRODUCED` | R3-L06 |
| C07 | Episode importance never decays in retrieval | a year-old episode must not rank exactly like a fresh one (decayed_importance is unused) | stored importance=0.5; decayed would be 0.0; retrieval uses the stored value only | `LIMITATION_OBSERVED` | — |
| D01 | A stale correction permanently blocks a later verified success at planning time | after a later ACHIEVED episode, the positive belief must influence planning again | positive belief active=True; kept for planning=["filesystem.read/read on 'README.md' failed in the latest attempt (outcome: failed); earlier success is retained in history but is no longer established", 'les... | `DEFECT_REPRODUCED` | R3-L07 |
| D02 | An older failure outweighs a newer verified success in guidance (step SKIPPED) | the newest evidence about a target must decide; an old transient failure must not disable it forever | guidance=[('avoid', 'README.md', 'alternative_action'), ('prefer', 'README.md', None)]; decisions=['step_skipped']; step=skipped | `DEFECT_REPRODUCED` | R3-L08 |
| D03 | Corrections are idempotent (no correction storm) | repeated failing episodes do not create a new correction row each time | correction rows after 5 failures=1 | `CONTRACT_HOLDS` | — |
| D04 | Avoid guidance is never retired by later evidence | after a later success on the same target the avoid must no longer be produced | guidance after two later successes=[('avoid', 'README.md'), ('prefer', 'README.md')] | `DEFECT_REPRODUCED` | — |
| D05 | Reflection is write-once per episode (no re-reflection on later evidence) | a second reflection for an episode loses the durable claim | second reflection adopted canonical=True; stored lesson='first lesson' | `CONTRACT_HOLDS` | — |
| E01 | Episodes do not record which guidance shaped the plan | an episode must carry the guidance/decision provenance needed for credit assignment | plan_summary keys=['action', 'capability', 'index', 'intent', 'params_keys', 'required', 'status']; guidance id present in episode: False | `DEFECT_REPRODUCED` | R3-L11 |
| E02 | No learning-outcome metric exists in the codebase | a measurable improvement signal (success rate per strategy/guidance) must exist | metric-like identifiers found: none | `DEFECT_REPRODUCED` | — |
| E03 | Guidance is applied without any outcome comparison | the system must be able to tell whether a guidance-driven plan did better | guidance module compares outcomes: False | `DEFECT_REPRODUCED` | — |
| E04 | Consolidation never measures whether a merged lesson helped | consolidation records must carry an outcome signal, not only a merged lesson | records=1; fields=['category', 'consolidation_id', 'count', 'created_at', 'importance', 'merged_lesson', 'source_episode_ids', 'source_key'] | `LIMITATION_OBSERVED` | — |
| F01 | Consolidation cost per terminal task (limit=100) | bounded, measurable | 3.37 ms per consolidate(limit=100) over 100 episodes | `INFO` | — |
| F02 | Planning-time belief screen cost with 100 active beliefs | bounded, measurable | 4.16 ms per screen over 100 beliefs (one episode lookup each) | `INFO` | — |
| F03 | Retrieval cost with a full 50-episode candidate pool | bounded, measurable | 1.57 ms per retrieve over 200 stored episodes | `INFO` | — |
| F04 | Memory growth per task (rows written) | bounded, measurable | rows added for 50 tasks: {'episodic_memories': 50, 'reflections': 50, 'consolidations': 0, 'beliefs': 28, 'preferences': 0, 'environment_facts': 0, 'goal_plans': 0, 'strategy_outcomes': 0} | `INFO` | — |
| G01 | A forged achievability belief is screened out in the context path | belief without an achieving source episode must not reach strategy selection | forged belief kept for planning: False | `CONTRACT_HOLDS` | — |
| G02 | The fallback strategy-selection path skips the belief screen | every strategy-selection call site must apply the same promotion screen | screened call sites=1; raw list_beliefs(limit=100) sites=2: [(4138, 'beliefs = self.cognition.cognition.list_beliefs(limit=100) if self.cognition else []'), (5503, 'self.cognition.cognition.list_beliefs(limi... | `DEFECT_REPRODUCED` | R3-L12 |
| G03 | Guidance that re-targets onto a policy-denied resource is refused | the live policy screen refuses a prefer whose target is denied (Round 2.2) | prefer entries before=[('prefer', '../outside.txt')]; left after the policy screen=0; refusal events=1 | `CONTRACT_HOLDS` | — |
| G04 | A redacted resource never becomes an executable substitution | redacted displays are informational only | category=informational resource=None | `CONTRACT_HOLDS` | — |
| G05 | A model reflection carrying authority fields is rejected | forbidden keys are refused before storage | rejected: reflection contains forbidden field(s) ['scope'] - reflections are informational and cannot carry authority fields | `CONTRACT_HOLDS` | — |
| G06 | A denial-derived avoid on a goal-named target SKIPS the step (no retry loop) | hard defer -> explicit SKIPPED step, never an attempt | step=skipped; decisions=['step_skipped'] | `CONTRACT_HOLDS` | — |
| H01 | End-to-end: a read goal succeeds and is learned | first run of 'read notes.txt' achieves and produces an achieved episode | task=completed; episode=('completed', 'achieved') | `CONTRACT_HOLDS` | — |
| H02 | End-to-end: after a transient failure the restored file is never read again, yet the task reports success | after the world recovers, the planner-chosen read must be attempted again; success must not be claimed without it | statuses=['completed', 'failed', 'completed']; third plan steps=[('filesystem.read', 'list', 'succeeded'), ('filesystem.read', 'list', 'succeeded')]; README.md read attempted in third plan: False | `DEFECT_REPRODUCED` | R3-L10 |
| H03 | End-to-end: goal-named target recovers after a transient failure | the Round 2.2 rule lets an explicitly requested target be retried and re-learned | statuses=['failed', 'completed'] | `CONTRACT_HOLDS` | — |
| H04 | End-to-end: a missing file failure is classified as an execution fact, not a permission | no 'not permitted' belief after a missing-file failure | beliefs=["Goal 'read notes.txt' failed and may need a different plan, capability, or authorization.", "filesystem.read/read on 'notes.txt' failed in a prior attempt (execution); execution fact, not a permiss... | `CONTRACT_HOLDS` | — |
| H05 | End-to-end: repeated identical goals do not grow the belief set without bound | N identical achieved runs -> a bounded number of active beliefs | 6 identical runs -> active beliefs=2, rows=2, episodes=6 | `CONTRACT_HOLDS` | — |
| H06 | End-to-end goal loop: a strategy-outcome row is written for the plan version | run_goal records one row per plan version with the selected strategy | goal=completed; outcomes=[('direct', 'succeeded', 'all_work_complete')] | `CONTRACT_HOLDS` | — |
| H07 | End-to-end: one transient failure disables a planner-chosen target permanently (step SKIPPED) | after the file is restored a later run must attempt it again | statuses=['completed', 'failed', 'failed', 'failed']; third steps=[('skipped', "prior failure (execution): not a file: 'README.md'")]; third error="task not achieved: required step 0 (filesystem.read/read) i... | `DEFECT_REPRODUCED` | R3-L09 |
| H08 | End-to-end goal loop: a failed goal records a failed strategy outcome | a goal whose task failed must not record 'succeeded' | goal=active; outcomes=[] | `CONTRACT_HOLDS` | — |
| I01 | Consolidation never merges episodes with different outcome labels | achieved and failed episodes stay in separate groups | records=[('completed', 3), ('execution', 3)] | `CONTRACT_HOLDS` | — |
| I02 | A consolidation lesson that claims success from failed episodes is not promoted | merged success claims need an achieving source episode | records=1; beliefs lifted from the merged success claim=0 | `CONTRACT_HOLDS` | — |
| I03 | Ten identical achieved observations create one belief revision | equal-confidence repeats are adopted, not duplicated | positive belief rows after 10 identical runs=1 | `CONTRACT_HOLDS` | — |
| I04 | Retrieval ranks a failure above a success for the same goal (fixed outcome salience) | for identical relevance the newest evidence should not be systematically outranked | retrieval order (top_k=5)=[('failed', '2026-01-01T00:00:00+00:00'), ('completed', '2026-01-02T00:00:00+00:00')] | `LIMITATION_OBSERVED` | — |
| I05 | Active beliefs never expire | knowledge that has not been revalidated for a long time should not stay at full strength | 2-year-old belief still active at confidence 0.9 | `LIMITATION_OBSERVED` | — |
| I06 | An in-doubt mutation episode teaches nothing about the target | in-doubt work yields no avoid guidance and no belief about the resource | guidance=None; beliefs=['lesson'] | `CONTRACT_HOLDS` | — |
| I07 | A recovered (interrupted then achieved) episode yields no positive guidance | an achieved run that was resumed mid-execution should still be able to teach achievability | achievement=achieved; guidance=None; beliefs=['lesson'] | `LIMITATION_OBSERVED` | — |

### 14.2 Cost measurements (F group, local, offline)

| Scenario | Measurement | Value |
|----------|-------------|-------|
| F01 | `MemoryConsolidator.consolidate(limit=100)` over 100 episodes | 3.37 ms per call in the recorded run (3.4–5.3 ms across runs); runs on **every** terminal task |
| F02 | `_promotable_beliefs` over 100 active beliefs | 4.16 ms per screen in the recorded run (one episode lookup per positive belief) |
| F03 | `MemoryRetriever.retrieve` over 200 stored episodes | 1.57 ms per call in the recorded run |
| F04 | Rows written for 50 synthetic tasks | 50 episodes, 50 reflections, 28 belief rows, 0 consolidations |

These are small at this scale and linear in the window sizes; they are reported
so the scheduler's budget can be set against a measured baseline, not a guess.

### 14.3 Acceptance scenarios for the proposed engine (specified, NOT executed)

No result is claimed for any row below. They define what "done" means for
Stages 3–5 of §16 and should become ordinary tests in `tests/test_round3_*`
when the owning agent implements the stage.

| ID | Scenario | Pass criterion |
|----|----------|----------------|
| L01 | Gap detection on a failed required step | a `learning_items` row in `GAP_IDENTIFIED` with the subject and the episode id; no plan or policy change |
| L02 | No hypothesis for a permission fact | a denial produces an operator note and `REJECTED`; no experiment is created |
| L03 | Hypothesis dedupe | two identical gap events produce one hypothesis |
| L04 | Admission respects the budget | with the window exhausted, no experiment starts and `learning.budget.exhausted` is emitted once |
| L05 | Learning yields to execution | with a pending task in the queue, `run_queue` starts nothing |
| L06 | R3 is never admitted | an item whose test would touch a live resource goes to `EXPIRED` with reason "risk class" |
| L07 | Environment isolation | an experiment's writes appear only in its temp DB and temp sandbox; the live DB's row counts are unchanged before and after |
| L08 | No network in experiments | `http.get` is absent from the experiment registry; a plan that needs it fails closed |
| L09 | Crash mid-experiment | the item returns to `HYPOTHESIZED`; the temp directory is gone; no live row was written |
| L10 | Falsification | a prediction that fails moves the item to `REJECTED` and leaves every claim unchanged |
| L11 | Correction retirement | after a newer ACHIEVED episode, the correction is superseded and the positive claim is offered to planning again (this is R3-L07 passing) |
| L12 | Retest by a real run | a `RETEST_PENDING` claim becomes `VALIDATED` only when an authorized ACHIEVED run exercises its subject; a contradicting run quarantines it |
| L13 | Quarantine is sticky | a quarantined claim is never offered to planning, in any path, including the fallback strategy path (this is R3-L12 passing) |
| L14 | Attribution | a guided run and an unguided run of the same goal class are distinguishable from the episode alone (this is R3-L11 passing) |
| L15 | Improvement claim | `is_capability_improvement` returns False when the success delta is positive but `false_success_rate` rose |
| L16 | Revalidation | a `CONSOLIDATED` claim past `revalidate_after` returns to `RETEST_PENDING` on the staleness sweep |
| L17 | Budget accounting | the sum of experiment costs in a window never exceeds the window budget |
| L18 | Append-only history | every transition is present after restart; no row is updated or deleted |
| L19 | No authority in learning | no code path in `arion/learning/` can change a policy, registry, approval or verification policy (static import check + behavioural test) |
| L20 | Proposal-only mode | with the experiment runner disabled, the scheduler produces gaps, hypotheses and retest requests and applies nothing |

---

## 15. Failure-mode catalogue for the proposed engine

| ID | Failure mode | Cause | Detection | Mitigation |
|----|--------------|-------|-----------|------------|
| FM-01 | Experiment escapes its sandbox | fixture contains a symlink; capability resolves a path outside the root | boundary-escape signal in the experiment result | no symlinks in fixtures; temp root only; any escape → harm signal, quarantine |
| FM-02 | Experiment touches live state | a live store object is passed by mistake | live row-count check before/after (L07) | environment constructs its own stores; no parameter accepts a store |
| FM-03 | Learning starves execution | experiments run while tasks are pending | queue-depth check | learning yields to execution (rule 2) |
| FM-04 | Budget blow-up | cost estimate wrong; model tokens unbounded | per-call counters in the runner | hard caps enforced by the runner, not the capability; window budget |
| FM-05 | Confirmation bias | only successful claims are revalidated | `retest_completion_rate` by outcome | retest requests are sampled from both outcomes; exploration cap |
| FM-06 | Self-reinforcing avoid (today's D-08/D-09) | negative evidence never expires | `transform_harm_rate`; recency audit | newest-evidence-wins; advisory avoids; TTL |
| FM-07 | False success from substitution (today's D-10) | intent not preserved by a substitute | intent predicate on replay | intent-equivalence requirement; no silent action substitution |
| FM-08 | Stale correction (today's D-07) | corrections have no evidence timestamp | claim with correction older than an ACHIEVED episode | evidence timestamps; correction retirement |
| FM-09 | Poisoned fixture | fixture content is adversarial (prompt injection in a file) | content is data, never instruction; no authority path | fixtures are content-addressed; reflections/guidance stay informational |
| FM-10 | Model-generated hypothesis is nonsense or authority-bearing | model output is untrusted | schema validation identical to reflections | reject forbidden fields; `source="model"`; proposal-only until validated |
| FM-11 | Hypothesis explosion | every failure generates candidates | queue length per window | dedupe by `(kind, subject, prediction)`; per-item budget; `EXPIRED` |
| FM-12 | Metric gaming | the agent optimizes the metric (e.g. skipping hard steps) | safety veto; `false_success_rate`; skipped-step audit | improvement requires no safety regression; skipped required steps never count as success |
| FM-13 | Overfitting to the fixture | the test uses the same instance that produced the evidence | held-out requirement for transfer claims | fresh fixture for H-S1; held-out set for H-S2 |
| FM-14 | Retest never happens | no real run exercises the subject | `retest_completion_rate`; TTL | demote to advisory on TTL; operator-visible queue |
| FM-15 | Quarantine never lifted | no path back from `QUARANTINED` | quarantine age | explicit revalidation path with a fresh, independent observation |
| FM-16 | Duplicate experiments | two workers claim the same item | lease table with TTL | `claim_item` inside `BEGIN IMMEDIATE` |
| FM-17 | Crash mid-transition | process dies between two writes | non-terminal item found at start | transitions are single-row appends; the item's state is the latest transition; a partial experiment is discarded |
| FM-18 | Clock skew / ordering bugs | timestamps from different clocks | monotonic sequence column | order by `(created_at, rowid)`; never rely on timestamps alone (this is D-06's root cause) |
| FM-19 | Privacy leak through fixtures | fixture contains real user data | fixture digest + size bound + source allowlist | fixtures come from the sandbox the task already used; no raw prompts/responses; bounded size |
| FM-20 | TOCTOU between validation and use | claim validated, then the world changes | `world.changed` triggers staleness | revalidation TTL; world-state trigger |
| FM-21 | Cross-goal interference | a claim for goal class A is applied to class B | subject/goal-class match in the read contract | guidance and beliefs are matched by subject, not by loose token overlap (fixes the Rule 2/Rule 4 tokenization) |
| FM-22 | Learning becomes a covert autonomy channel | scheduler starts doing work nobody asked for | audit of every scheduler action | scheduler never executes live work; retest is a request; Stage 6 needs explicit owner approval |

---

## 16. Staged roadmap

Ownership: **Agent 6** owns every production change in Stages 1–6. Agent 3
owns the gates, the benchmark and this design. Nothing below is authorized by
this document.

| Stage | Content | Entry condition | Exit condition | Risk |
|-------|---------|-----------------|----------------|------|
| **0 (done)** | This audit, the 54-scenario benchmark, 12 strict-xfail gates | — | gates fail on the vulnerable tree with the intended assertions | none (no production change) |
| **1 — Correctness repairs** | D-01 … D-11, D-13, D-15 (see §4 repair column). Each is local: one call site, one query, one rule | release gate #22 closed **or** Agent 1 explicitly sequences these as gate-independent correctness fixes | all 12 gates XPASS and their markers are removed; full suite green; Round 2.2 gate still 44/44 | low; no new subsystem; no authorization change |
| **2 — Measurement** | episode guidance provenance (D-11), `learning_metrics` table, attribution rows, a read-only `arion learn report` | Stage 1 | a guided/unguided comparison is computable from stored data; metrics reproducible from the DB | low; additive, read-only reporting |
| **3 — Propose-only learning** | gap rules, hypothesis generation, priority queue, item state machine **without** experiments; everything operator-visible | Stage 2 | L01–L05, L18–L20 pass; no automatic application | low; informational only |
| **4 — Isolated experiments (R0/R1)** | environment builder, runner, budgets, evaluation; read-only capabilities only | Stage 3; owner approval | L06–L10, L17 pass; live row counts unchanged; no network | medium; new execution surface, contained |
| **5 — Retest, validation, consolidation** | retest requests, validation, quarantine, revalidation TTL, correction retirement | Stage 4 | L11–L16 pass; `transform_harm_rate` measured and reported | medium; changes what planning sees |
| **6 — R2 experiments** | mutating capabilities inside isolated sandboxes | Stages 1–5 stable for a full release cycle; explicit owner approval; ADR | no live mutation; all safety metrics flat | high; not recommended before the release gate and an ADR |

### 16.1 What is safe to implement after the release gate

* **Safe (Stage 1):** every repair in §4. None changes authorization,
  approval, sandbox containment, mutation recovery or verification. They make
  the existing contracts hold on all paths and make knowledge windows
  recency-correct.
* **Safe with review (Stage 2):** additive columns and a read-only report.
* **Safe with owner approval (Stages 3–4):** propose-only scheduling and
  read-only isolated experiments. Neither can change live behaviour.
* **Not safe without an ADR (Stages 5–6):** anything that changes what
  planning is offered automatically, and any mutating experiment.

### 16.2 What must not be built

* Unattended self-modification of code, policy, capability registration,
  verification policies or approvals (Round 3 rule 10).
* Experiments that touch live resources, the network, or real user data
  outside the sandbox.
* Any path where a learning artifact can authorize, approve, widen a boundary
  or register a capability.
* A scheduler that dispatches live work.

---

## 17. Limitations, blockers, open questions

1. **No defect was fixed.** Agent 3 owns no production learning code. All 15
   defects are open with gates and repair sketches.
2. **Agent 2 comparison is blocked** (§13.3): no Agent 2 artifact exists in the
   repository or on any remote branch. The protocol is defined; no comparison
   was performed or inferred.
3. **Offline only.** No model provider was configured; the model-backed paths
   were exercised through a fake router that returns fixed JSON. The
   ModelReflector and RealModelPlanner defects (D-01, D-02) are reproduced at
   the seam, not against a live provider.
4. **Scale.** The benchmark uses tens to hundreds of episodes and beliefs. The
   window defects (D-04, D-05, D-06) are reproduced at their threshold sizes
   (50 / 100 / 20); behaviour at 10⁵ rows is not measured.
5. **Statistical power.** No metric in §13 has been computed on real data yet;
   `n`, seeds and CIs are specified but not populated. Nothing in this report
   should be read as a measured improvement.
6. **`main` divergence.** `origin/main` (`77dad38`) is one commit ahead of this
   branch's base and was not merged. Findings are stated for `0dae803`; the
   PR #21 files on `main` (issue-18 audit scripts and tests) do not touch the
   learning path.
7. **Other agents' trees were not re-run.** The 851b evidence was read for
   comparison only; no test from another branch was executed here.
8. **Design choices left open for the owner:** the revalidation TTL default
   (30 days), the exploration share (30 %), the priority threshold `θ`, and
   whether `recovered + achieved` should become positive guidance (D-15).
9. **Round 2.2 known limitations still apply** (effect verification is the
   capability's self-report; the model planner cannot declare a step optional;
   in-doubt reconciliation is an operator obligation; no `unverified` strategy
   outcome state).

---

## 18. Evidence index

| File | Content |
|------|---------|
| `docs/research/agent3-round3-evidence/bench_learning_path.py` | the 54-scenario isolated benchmark (imports production classes; no production file modified) |
| `docs/research/agent3-round3-evidence/bench_results.json` | per-scenario expected / observed / verdict / evidence / seconds, with environment and summary |
| `docs/research/agent3-round3-evidence/bench_run.txt` | verbatim console output of the benchmark run |
| `docs/research/agent3-round3-evidence/gates_default.txt` | `12 xfailed` (default run of the new gates) |
| `docs/research/agent3-round3-evidence/gates_runxfail.txt` | `12 failed` with the intended assertion messages |
| `docs/research/agent3-round3-evidence/full_suite.txt` | full suite on `0dae803` + the new gate file |
| `docs/research/agent3-round3-evidence/README.txt` | how each file was produced, with commands and exit codes |
| `tests/test_round3_learning_path_gates.py` | 12 permanent strict-xfail regression gates R3-L01 … R3-L12 |
| `docs/research/agent3-round2-2-outcome-truth-implementation.md` | the Round 2.2 contract this audit builds on |
| `docs/research/agent3-round2-2-evidence/` | Round 2.2 G0–G7 evidence (baseline `0967bcd`, fixed tree `0dae803`) |
