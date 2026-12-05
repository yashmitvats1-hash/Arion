# Arion — central integration review

**Workstream:** agent `01f52669` (autonomy / learning research)
**Date:** 2026-12-03 / 2026-12-04 · **Baseline:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`)
**Scope of this document:** the eight sections the central round asks for, preceded by the
per-agent review items. Every number below was produced by a command in Appendix B on the
stated commit. Where I am reporting another agent's claim instead of my own measurement, the
sentence says so.

## Summary

1. **Yes — on the baseline Arion can believe it completed work it never did, retain that belief
   durably, and steer a later goal by it.** I reproduced the whole chain through the real
   engine, memory and goal loop (§6.2.1).
2. **A permanent gate exists and is red where it should be:** `tests/test_false_success_memory_regression.py`,
   16 invariants; 4 pass and 12 fail on the baseline.
3. **Two independent remediations each close part of the chain and are complementary.** F03 on
   `851b650e` closes the goal-level half; agent-11's guard on `9ec54f5d` closes the learning-layer
   half for the all-skipped shape. Combined in a temporary directory they leave 5 of my 16
   invariants, agent-4's 3 and agent-10's 5 red.
4. **What remains is a design decision and one missing guard:** the durable task record and
   episode outcome for skipped required work, and unverified success (a marker that is written
   and never read).
5. **Four agents wrote four "permanent" gates; two of them disagree about the task record.** The
   central round must pick one gate and one completion contract before anything is merged.
6. **The benchmark says the all-skipped shape is the rare one.** In the production-faithful arm
   none of 216 completed episodes had zero succeeded steps; its false successes are partial
   skips, an inconclusive check and wrong substitutions — shapes no current guard covers.

---

## 0. Required review items

### 0.1 Commits, push and PR state

| item | value |
|---|---|
| baseline commit | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| branch | `arena/01f52669-arion` |
| commits on the branch | `6574f66` research deliverables · `9648180` regression gate + cross-branch evidence · the commit that adds this report |
| pushed? | **no** |
| pull request? | **none** |
| production files changed (`arion/`) | **0** (`git diff --name-only 8e490ef...HEAD -- arion/` is empty) |
| test files added | `tests/test_false_success_memory_regression.py` |
| research code added | `research/benchmark/` (7 modules), `research/integration/` (6 files) |

### 0.2 Actual implementation vs proposed architecture

| artefact | status |
|---|---|
| `research/benchmark/` — 27 scenarios, four arms, one shared planner/policy/engine, deterministic, ≈40 s | **implementation** (research harness; not wired into `arion/`) |
| `tests/test_false_success_memory_regression.py` — 16 tests through the real engine, memory, cognition and goal loop | **implementation** (test) |
| `research/integration/` — ref extraction by `git archive`, gate matrix, benchmark matrix, union measurement, F-fix tests on the baseline, other-branch suites | **implementation** (read-only tools) |
| `ARION_LEARNING_AUDIT.md`, `CONTINUOUS_LEARNING_ARCHITECTURE.md`, `KNOWLEDGE_VALIDATION_DESIGN.md`, `ARION_LEARNING_BENCHMARK.md`, `PERSISTENT_AUTONOMOUS_AGENT_DESIGN.md`, `ARION_SELF_MAINTENANCE_DESIGN.md`, `ARION_SELF_IMPROVEMENT_DESIGN.md`, `ARION_AUTONOMY_BENCHMARK.md`, `ARION_MULTI_AGENT_ARCHITECTURE.md`, `ARION_AUTONOMY_RED_TEAM.md`, `ARION_LONG_TERM_ROADMAP.md` | **proposal only** — no production code, no ADR number assigned by me |

### 0.3 Dependencies on other agents' work

None in code. The benchmark and the gate import production modules exactly as they exist at the
baseline commit, so they run unchanged against every branch that does not alter those modules
(the benchmark ran on seven refs and the gate on five, §6). One *design* dependency exists and
is unresolved: my gate and agent-11's gate encode opposite answers to the same question (§0.4).

### 0.4 Overlapping or conflicting interfaces

Full list in §4 and §5. The one direct conflict:

* **The all-skipped task record.** `tests/test_false_success_regression.py` on
  `arena/9ec54f5d-arion` asserts `result.status == TaskStatus.COMPLETED` for a task whose steps
  were all skipped ("terminal, by design") and guards only the learning layer. My gate asserts
  that the durable task record and the episode outcome must not say "completed" when the
  required step never ran. Both cannot be the permanent gate. The evidence for the stricter
  position is in §6.2 (three consumers on the baseline already read that record as success);
  the case for the looser one is that the completion is fully audited (`step.skipped` events,
  `skipped_steps` count) and that changing the task-level terminal contract touches many tests.
  **This is a decision for the central round, not for either agent.**

### 0.5 Authorization and approval boundaries

* No production file was changed by this workstream, so no boundary can have moved.
* The gate's deny-list boundary holds on every ref tested: `test_denied_work_is_not_completed_and_not_preferred`
  passes on all five refs (§6.1), and agent-11's `test_denied_task_fails_closed_and_learns_avoidance`
  and agent-10's `test_policy_denial_never_becomes_success` / `test_approval_denial_never_becomes_success`
  pass on all five refs as well.
* In the benchmark, the only approval-gated action (scenario S25) stops at `awaiting_approval`
  in three arms and is never selected in the fourth; no arm executed it.
* The resource governor of PR #29 cannot affect authorization today because nothing imports it
  (§4); §5 states the constraint that must hold when it is wired.

### 0.6 Test results — exact commands, local vs GitHub Actions

**All results below are local** (Linux, Python 3.11.2, pytest 9.2.0, no model, no network).
**No GitHub Actions evidence exists for any open work:** `gh pr checks` reports "no checks
reported" for PRs 16, 21, 25, 27, 28 and 29, and I observed no Actions run.

| what | command (from `/home/user/Arion`) | result |
|---|---|---|
| this branch, full suite | `.venv/bin/python -m pytest -p no:cacheprovider -ra` | **2057 passed, 2 skipped, 12 xfailed**, exit 0, 198.79 s |
| this branch, the gate alone | `.venv/bin/python -m pytest tests/test_false_success_memory_regression.py -p no:cacheprovider -ra` | 4 passed, 12 xfailed |
| the gate, true outcome | `… -q --runxfail` | 4 passed, **12 failed** |
| baseline `8e490ef`, full suite, clean extraction | `.venv/bin/python -m pytest -p no:cacheprovider -ra` | **2053 passed, 2 skipped**, exit 0, 219.46 s |
| learning benchmark, full | `.venv/bin/python -m research.benchmark.run_learning_benchmark --workdir <tmp> --out <tmp>.json --quiet` | reproduces `research/results/learning_benchmark_results.json` exactly (summary and per-scenario identical; only random ids differ) |
| context-policy ablation | `ARION_BENCH_CTX_MISMATCH=1.0 … --agents proposed …` | reproduces `research/results/ablation_context_policy.json` (0.828 verified) |
| `origin/arena/851b650e-arion` @ `9589780`, full suite, clean extraction | `.venv/bin/python -m pytest -p no:cacheprovider -ra` | **2574 passed, 3 skipped**, exit 0, 264.37 s |
| same ref, F03 tests | `… tests/test_f03_skipped_work.py` | 18 passed |
| `origin/arena/9ec54f5d-arion` @ `8bdff5f`, full suite, clean extraction | `.venv/bin/python -m pytest -p no:cacheprovider -ra` | **2192 passed, 2 skipped**, exit 0, 230.37 s |
| `origin/arena/9ec54f5d-arion` @ `7c68303`, the 8 resource test files | `… tests/test_resource_*.py` | 130 passed |
| F-fix test files of `851b650e` run against the baseline | `research/integration/run_f_tests_on_baseline.sh` | F02 13 failed · F03 12 failed · F04 22 failed · F07 26 failed · F08 11 failed · F09 8 failed · F12 18 failed; F01, F10, F11 fail at import on the baseline (they import symbols the fixes introduce) |
| gate matrix, 4 gates × 5 refs | `.venv/bin/python -m research.integration.run_gate_matrix` | §6.1, Appendix A |
| union of the two remediations (temp dir) | `.venv/bin/python -m research.integration.run_combined_measurement` | §6.1 |

### 0.7 Incomplete work and unverified claims

1. **The gate is red, not green.** 12 of its 16 invariants fail on the baseline and 5 still fail
   when both independent remediations are combined. The gate proves the defect; it does not
   prove a fix.
2. **Four of my invariants take a side in an open design decision** (the task record and the
   episode outcome, for both the all-skipped and the partial-skip shape, §0.4). If the central
   round keeps COMPLETED-with-skips, these four must be restated as "every consumer must read
   the skip count"; the other eight are unaffected.
3. **The `proposed` arm of the benchmark is a prototype, not production code.** Its knowledge
   store is a separate SQLite schema inside `research/benchmark/`. Its residual false success
   (1 of 29 test tasks) is scenario S10 — an inconclusive check recorded as completed — so the
   prototype does not solve unverifiable outcomes.
4. **The autonomy benchmark (M1–M9) was designed but never run.** The multi-agent scores in
   `ARION_MULTI_AGENT_ARCHITECTURE.md` are expert judgement, not measurements.
5. **The 300 MB/day storage figure is an extrapolation** from per-attempt marginal cost, not a
   measurement. The per-arm database sizes do reproduce (baseline 11.71 MB, arion 19.53 MB,
   arion_faithful 22.39 MB, proposed 15.52 MB for 27 databases each).
6. **`tests/test_learning.py` does not assert improved performance** — only that a plan differs
   after a failure, that guidance is de-duplicated and that provenance is kept.
7. **I did not review the diffs of F02, F07, F08, F09, F10, F11, F12.** I measured that their
   test files fail on the baseline and that the branch's full suite passes; I did not audit the
   fixes themselves.
8. **The benchmark's `arion` arm runs the task path only** (`goal_manager=None`), so it is blind
   to goal-level fixes; §2.8.
9. **Per-run SQLite work directories are not in the commit** and were absent when this round ran;
   the episode statistics in §6.2 were re-derived by re-running the arm into a temporary
   directory.

---

## 1. What should be retained

| # | item | where | why | evidence |
|---|---|---|---|---|
| 1.1 | `tests/test_false_success_memory_regression.py` | this branch | the only gate that follows the chain from the durable record through the goal loop into a **later decision**; 16 invariants, each separately fixable | 4 pass / 12 fail on the baseline; 9/7 on `851b650e`; 6/10 on `9ec54f5d`; 11/5 on the union (§6.1) |
| 1.2 | `research/benchmark/` and its recorded results | this branch | the only instrument that measures false success as a **rate** over 27 scenarios with a fixed world, a fixed oracle and four arms sharing one planner, policy and engine | exact reproduction on re-run, §0.6 |
| 1.3 | `research/integration/` | this branch | read-only cross-branch evidence; extracts a ref with `git archive`, never a checkout or a merge | §6 |
| 1.4 | the F03 goal-level fix `4773ab3` | `851b650e` | stops the goal from completing on skipped required work, removes the `succeeded` strategy-outcome row and stops a later goal being steered by it | 5 of my invariants turn green there; its own 18 tests pass; 12 of them fail on the baseline |
| 1.5 | agent-11's learning-layer guard (`guidance.py` + `reflector.py`, 54 changed lines) | `9ec54f5d` @ `8bdff5f` | an all-skipped episode no longer mints `prefer` guidance, an "achievable" belief or a success-claiming reflection | 4 of agent-11's failures and 2 of mine turn green; its gate is 9/9 on its branch; full suite 2192 passed |
| 1.6 | agent-4's three strict-xfail gates | `774aeba4` | the specification of the unverified-success fix, which nobody has implemented | red on **every** ref including the union (§6.1) |
| 1.7 | agent-10's invariant gate | `b976ac2b` | covers what my gate does not: goal postconditions (F01, F04), executor self-report validation, failure recorded as a policy denial, steps without declared evidence | 3/7 on the baseline; 5/5 on `851b650e` (F01 and F04 green only there) |
| 1.8 | `arion/resource/` as a standalone, unwired package with its 130 tests | PR #29 | real, tested code that changes no existing behaviour; a second policy surface only if it is wired carelessly | 130 tests pass; no production file outside the package is touched; nothing imports it |
| 1.9 | the audits (`ARION_LEARNING_AUDIT.md`; `ARION_CURRENT_STATE_AUDIT.md` on `851b650e`) | this branch, `851b650e` | independent maps of the same loop | my audit's line references for the guidance builder, the episode outcome, the strategy selector and the verification resolver were re-read at the baseline this round; the other audit is known to me only through the branch's own design document, which cites it |
| 1.10 | the design proposals of all agents | five branches | input to one ADR per concern (§5.8); not architecture | none is implemented |

## 2. What should be redesigned

1. **Completion semantics — one definition, five vocabularies.** Today `completed` means "no
   pending step" (task), "all expected steps of the latest plan succeeded" (goal, after F03),
   "the task status was COMPLETED" (episode), "the goal reached COMPLETED" (strategy outcome)
   and "verification passed" (step). The central round must choose the task-level contract for
   skipped required work — a distinct terminal state, or COMPLETED plus a mandatory skip count
   that every consumer reads — and then make `episode_outcome_for`, the goal evaluator, the
   strategy-outcome recorder and every operator-facing summary derive from that one definition.
   On the baseline three of those consumers already read COMPLETED-with-skips as success
   (§6.2), which is why "transparent audit" alone has not been sufficient.
2. **The knowledge layer needs an epistemic status, not only a guard.** `MemoryGuidance` and
   `Belief` carry no status, evidence, expiry or contradiction marker; a single mistaken lesson
   influences the next plan immediately. Agent-11's guard is necessary but covers one shape
   (all-skipped). The three shapes that must be covered are: all-skipped (agent-11), unverified
   success — `episode.verification["unverifiable"]` is written and never read (agent-4), and
   partial skip, where the required action is skipped while a later step still runs (my gate;
   the dominant shape in the benchmark, §6.2).
3. **Four gates must become one.** Four agents wrote a "permanent" false-success regression test
   on four branches (§4). They overlap, they use different marker conventions, and two of them
   disagree about the task record. Keep the union of their invariants in one file with one
   marker convention, so that a fix on one branch cannot leave another branch's markers stale.
4. **`851b650e` versus PR #25 and PR #27.** `851b650e` contains PR #25's head as an ancestor
   (`830cdb1`) but not PR #27's; PR #27 is PR #25 plus `requirements-dev.lock` and one
   `.gitignore` line. Merging both would duplicate the same commits under two PRs. Pick one
   path and close the other.
5. **PR #21 versus `851b650e`.** `tests/test_issue18_audit_regressions.py` exists on both with
   different gate lists (`851b650e` moved all twelve findings to `FIXED_GATES` and left
   `UNFIXED_GATES` empty, which is also the third skip in its suite). This file must be
   reconciled by hand, in a defined order.
6. **The resource governor's interface before its wiring.** `arion/resource/` is a second
   budget, estimation, degradation and scheduling surface. It must be wired as a subordinate
   admission layer with no permission semantics (§5.4), and its `scheduling.py` must not become
   a second durable queue (§5.5).
7. **The `proposed` arm's knowledge store must not be ported.** Its transferable content is the
   scoring rules and the measured trade-offs, not the schema. A production version belongs
   behind the standardized memory interface (§5.2) and must be measured by the same benchmark
   through a production-wired arm.
8. **The benchmark needs a goal-loop arm.** Its `arion` arm runs `submit_goal` +
   `create_task` + `run_task` with `goal_manager=None`; it therefore cannot see the F03 fix at
   all (identical numbers on `851b650e`, §6.1). Before the benchmark is used as a release gate
   it must also measure the goal loop, or the goal-level invariants must stay in the gate.

## 3. What should not be integrated

1. **Three different `ADR-064` documents.** `ADR-064-in-doubt-mutation-fencing.md` (PR #25, PR
   #27, `851b650e`), `ADR-064-resource-governor-budgeting.md` (PR #29) and
   `ADR-064-safe-self-improvement-boundary.md` (PR #28). None should be merged under that
   number; the central registry assigns new numbers.
2. **`research/benchmark/knowledge.py` and its `KnowledgeStore` schema** — a second knowledge
   store beside `arion/memory/` and `arion/cognition/store.py`. It is a measuring instrument.
3. **The `proposed` benchmark arm as a production subsystem.** It is an arm of an experiment;
   its S12 failure is honest and its S10 false success is unfixed.
4. **Agent-10's `authority-grant` schema as a second authorization path.** Its own description
   says grants are compiled into a `ResourcePolicy` at composition time; that is the right
   relationship, but until the grant-versus-approval interface is decided (§5.4) it stays a
   design input.
5. **`851b650e` as a unit on my evidence alone, and before decision 2.1.** I verified F03 and
   (through agent-10's gate) F01 and F04; the remaining fixes are measured only as
   "tests red on baseline, suite green on branch". Its F03 fix also deliberately leaves the task
   record saying COMPLETED, so merging it before the task-level contract is decided would
   institutionalise an inconsistency between the task record and the goal state.
6. **Nothing from the documentation-only branches as code** — `774aeba4`, `b359d664`,
   `39a8d010` and `b976ac2b` contain no production code; their value is the designs and the
   gates.

## 4. Which components overlap

| concern | production today | this workstream | other branches |
|---|---|---|---|
| memory / knowledge | `arion/memory/` (`episodic_memories`, `reflections`, `consolidations`), `arion/cognition/store.py` (beliefs, world state, goal plans, strategy outcomes) | `KnowledgeStore` (benchmark only); `KNOWLEDGE_VALIDATION_DESIGN.md`, `CONTINUOUS_LEARNING_ARCHITECTURE.md` | `851b650e` `CONTINUOUS_LEARNING_DESIGN.md`; `b359d664` agent-3 design (4,041 lines); `774aeba4` LTM v2 (11 documents) |
| planners | `arion/intelligence/planner.py`, `model_planner.py`, `plan_validator.py` | `BenchPlanner` (benchmark only) | agent-10 `workflow-manifest`, `learned-procedure` schemas |
| schedulers | `arion/orchestration/scheduler.py` (`StepScheduler`), `arion/state/scheduler_work.py` | supervisor design (trigger bus, durable queue) | PR #29 `arion/resource/scheduling.py` |
| resource management | `arion/orchestration/resource_set.py` | budget / ledger design | PR #29 `arion/resource/` (budget, estimator, governor, limits, pricing, cache, degradation, model_policy) |
| policy / authority | `arion/orchestration/authz.py` (`ResourcePolicy.decide`, 8 ordered rules), `arion/state/approvals.py` | — | PR #29 `limits.py`, `model_policy.py`, `governor.py` (budget and degradation policy — **not** authorization, and unwired); agent-10 `authority-grant.schema.json` (design; compiled into `ResourcePolicy` by its own description) |
| capability registry | `arion/capabilities/registry.py` (`ActionSpec`) | — | agent-10 tool / skill manifests |
| completion semantics | engine task completion, `arion/cognition/progress.py`, `arion/memory/lifecycle.py` | RT-01, the gate | `851b650e` F03; agent-11 guard; agent-4 gates; agent-10 invariant |
| verification | `resolve_verification_policy` (registry-authoritative), episode `verification.unverifiable` | knowledge-validation design | agent-4 gates; agent-10 `step_without_declared_evidence` |
| self-improvement | — | `ARION_SELF_IMPROVEMENT_DESIGN.md` | PR #28 (agent-9) |
| false-success gates | `tests/test_f03_skipped_work.py`, `tests/test_issue18_audit_regressions.py` (`851b650e`, PR #21) | `tests/test_false_success_memory_regression.py` | agent-11 `tests/test_false_success_regression.py`; agent-4 `tests/test_agent4_false_success_memory_regression.py`; agent-10 `tests/test_no_false_success_invariant.py` |
| integration reports | — | this report | agent-4 `AGENT4_INTEGRATION_REVIEW.md`; agent-10 `agent10-integration-review-2026-12-03.md`; agent-11 `central-integration-review-2026-12-03.md` |

## 5. Which interfaces must be standardized

1. **Outcome vocabulary.** One definition of "completed" and one name for "required work was
   avoided", shared by `TaskStatus`, `StepStatus`, `episode.outcome`, `GoalStatus`,
   `strategy_outcomes.outcome` and the verification verdict. Add an episode outcome for avoided
   work (for example `avoided`) so that `completed` stops meaning "no pending step".
2. **Knowledge status.** `MemoryGuidance` and `Belief` need `status` (candidate / verified /
   contradicted / expired), evidence references and an expiry or revalidation rule. This is the
   single interface between learning and planning; every learner — production or experimental —
   must write through it. `episode.verification["unverifiable"]` must be read by the guidance
   builder and the deriver.
3. **Step provenance.** `step.guidance` is an untyped list of dicts that now carries memory
   transformation provenance, verification-normalization provenance and skip reasons. Give it a
   typed record with a `kind` discriminator before more writers are added.
4. **Authorization versus governance.** `ResourcePolicy.decide` stays the only permission
   decision point. A resource governor may only return admit / throttle / defer for a request
   that authorization has already allowed; it may never widen scope, grant a capability or
   substitute for an approval. An operator "authority grant" (agent-10) and a per-request
   approval (`arion/state/approvals.py`, payload-bound after F07) are two different permission
   concepts and need one model that says how they compose.
5. **Scheduling.** One durable queue. `arion/state/scheduler_work.py` plus `StepScheduler` is
   the existing one; `arion/resource/scheduling.py` must either be an admission filter in front
   of it or be removed.
6. **Audit events.** `goal.work_skipped` (added on `851b650e`) and the events proposed in my
   design documents need one registry, so that "why did this goal stop?" is answerable from
   one vocabulary.
7. **ADR numbering.** A central registry; three `ADR-064` files already exist (§3.1).
8. **The gate.** One file, one marker convention (`xfail(strict=True)` with the defect named),
   one command that reports the true outcome (`--runxfail`).
9. **The planning-context interface.** `build_planning_context(retriever, goal, budget,
   capabilities)` returns episodes, reflections and guidance with no status; who may write
   guidance, and in which status, must be fixed before a second learner exists.

## 6. Which tests provide independent evidence

### 6.1 What I ran, and what it shows

Every ref was extracted with `git archive` into a temporary directory; nothing was checked out
or merged. `--runxfail` was used, so "FAIL" is a real violation, not a marker.

**Gate matrix — the four agents' gates, unmodified, on five refs**
(`research/results/false_success_gate_matrix.json`; per-test detail in Appendix A):

| ref | this workstream (16) | agent-11 (9) | agent-4 (8) | agent-10 (10) |
|---|---|---|---|---|
| baseline `8e490ef` | 4 pass / **12 fail** | 5 / **4** | 5 / **3** | 3 / **7** |
| `851b650e` @ `9589780` | 9 / **7** | 5 / **4** | 5 / **3** | 5 / **5** |
| `9ec54f5d` @ `8bdff5f` | 6 / **10** | **9 / 0** | 5 / **3** | 3 / **7** |
| `774aeba4` @ `6e56856` | 4 / **12** | 5 / **4** | 5 / **3** | 3 / **7** |
| `b976ac2b` @ `198f356` | 4 / **12** | 5 / **4** | 5 / **3** | 3 / **7** |
| union: `851b650e` + agent-11's guard (temporary composition) | 11 / **5** | 9 / 0 | 5 / **3** | 5 / **5** |

**Benchmark matrix** (`research/results/false_success_matrix.json`) — the 27-scenario benchmark
run against each ref's `arion` package with this workstream's fixed world, scenarios and
scoring:

| ref | `arion` verified | `arion` false success | `arion` attempts | `arion` skipped steps |
|---|---|---|---|---|
| all seven refs (`8e490ef`, `851b650e`, PR #25, PR #27, `9ec54f5d`, `774aeba4`, `b976ac2b`) | 0.517 | 0.138 | 2.72 | 97 |

The numbers are identical on every ref. The reason is structural, not accidental: the
benchmark's agent wires `goal_manager=None` and drives the task path, so the F03 goal-level fix
is invisible to it; and agent-11's guard triggers only on a completed episode with zero
succeeded steps, which never occurs in that arm (§6.2).

### 6.2 Findings

1. **The chain is real and complete on the baseline.** With a real engine, a real memory store
   and a real goal loop: a denied read produces `avoid` guidance; the next cycle's plan skips
   the required step; the task is recorded COMPLETED; the goal is COMPLETED; the episode
   outcome is `completed`; `prefer` guidance is minted for the resource that never ran; an
   "achievable" belief is persisted; a `succeeded` strategy-outcome row is written; and a
   *different* later goal ("read beta.txt") is then steered to `avoid_known_failures` on the
   strength of that row. That is "incorrectly believe it completed a task, retain that belief,
   and make future decisions based on it", end to end, in production code.
2. **F03 on `851b650e` closes the goal-level half** — goal not completed, no `succeeded`
   strategy outcome, no steering — for both the all-skipped and the partial-skip shape. It
   leaves the durable task record, the episode outcome, the `prefer` guidance and the
   "achievable" belief untouched (`arion/memory/` and `arion/cognition/deriver.py` are not
   modified on that branch).
3. **Agent-11's guard closes the learning-layer half for one shape only** — a completed episode
   with no succeeded step. It does not read `verification.unverifiable`, and it does not fire
   on a partial skip.
4. **The union of the two leaves five of my sixteen invariants red**: the task record and the
   episode outcome (both shapes — the open design decision) and unverified success → `prefer`.
   Agent-4's three gates stay red; agent-10's five non-F01/F04 failures stay red.
5. **The benchmark shows which shape matters.** In the `arion` arm there are 216 completed
   episodes and **none** has zero succeeded steps. Its four false successes in the test phase
   are: S03 — the required action is skipped while the check step still runs (15 guidance
   skips); S10 — an inconclusive check recorded as completed; S11 — a tool observation that
   names the right target cannot be reused because memory stores parameter key names only;
   S17 — a family-B action substituted into family A. Agent-11's guard changes none of them
   (per-scenario results identical to the baseline, `research/results/arion_arm_guard_comparison.json`).
6. **The prototype's residual false success is the same gap.** The `proposed` arm's single false
   success (1 of 29) is S10.
7. **The F-fix tests of `851b650e` are red on the baseline** for F02, F03, F04, F07, F08, F09
   and F12 (110 failing tests in total across those files) and the branch's full suite is green
   (2574 passed, 3 skipped). F01, F10 and F11 cannot be shown red on the baseline by this
   method because their test modules import symbols the fixes introduce.
8. **No continuous-integration evidence exists** for any open PR (§0.6).

### 6.3 What I did not verify

* The diffs of F02, F07, F08, F09, F10, F11 and F12 on `851b650e`.
* PR #29's resource governor behaviour beyond "130 tests pass; nothing imports it"; PR #28,
  agent-3's and agent-4's designs beyond their file inventories and gate results; agent-10's
  schemas beyond the authority-grant description.
* The branches' own claims about their clean-environment runs; I ran the suites myself instead.
* Anything on GitHub Actions (none exists).

## 7. Proposed integration sequence

Each step has the same exit criterion: the single gate's red count does not increase, the
benchmark's false-success rate for the production arm does not increase, and the full suite
passes.

0. **Decide, without code:** the task-level contract for skipped required work (§2.1); the ADR
   numbers (§3.1); which single gate file survives (§2.3). Close PR #25 or PR #27 (§2.4).
1. **Land the measurement and the gate — no behaviour change.** The gate with its strict
   xfails, `research/benchmark/`, `research/integration/` and this report. This is additive and
   test-only; it is the content of this branch.
2. **Land the memory-layer guards for the three shapes.** Agent-11's patch as written (all
   skipped); the unverified-success guard specified by agent-4's gates (read
   `verification.unverifiable` in the guidance builder and the deriver); and an episode outcome
   for avoided work, so that the memory layer stops deriving success from a COMPLETED task with
   skipped required steps. The last one is the consumer-side half of decision 0 and is safe
   under either option.
3. **Make the durable task record honest** according to decision 0.
4. **Land `851b650e` as one reviewed PR** (F03 plus F01/F02/F04/F07–F12, with the lock file from
   PR #27), after step 0 and with `tests/test_issue18_audit_regressions.py` reconciled against
   PR #21.
5. **Add knowledge status, expiry and the scoring rules** behind the standardized memory
   interface, and measure them with a production-wired benchmark arm — not with the prototype.
   The benchmark must gain a goal-loop arm first (§2.8).
6. **Wire the resource governor** as a subordinate admission layer after §5.4 and §5.5 are
   settled.
7. **Autonomy and self-improvement last**, behind hard gates, and only after the boundary ADR
   is accepted. No implementation exists today on any branch; none should be started before
   steps 0–4.

Expected gate state after each step (pass / fail, real violations; the three residual agent-10
failures are separate defects outside this chain):

| after step | this workstream (16) | agent-11 (9) | agent-4 (8) | agent-10 (10) |
|---|---|---|---|---|
| 1 — gate only, baseline code | 4 / 12 | 5 / 4 | 5 / 3 | 3 / 7 |
| 2 — memory guards | 9 / 7 | 9 / 0 | 8 / 0 | 3 / 7 |
| 3 — task record | 11 / 5 | 9 / 0 | 8 / 0 | 5 / 5 |
| 4 — `851b650e` | **16 / 0** | 9 / 0 | 8 / 0 | 7 / 3 |

The step-3 row for agent-10 assumes the task record also stops counting a step without declared
evidence as verified; otherwise that case stays red (6 / 4) and belongs to the unverified-work
item of step 3.

## 8. Remaining safety blockers

| # | blocker | status |
|---|---|---|
| SB-1 | False success is retained in durable records on every ref, including both remediation branches: a task with a skipped required step is COMPLETED and its episode outcome is `completed`. | open; design decision §2.1 |
| SB-2 | Unverified success becomes reliable knowledge: `episode.verification["unverifiable"]` is written and never read; `prefer` guidance and an "achievable" belief follow. | open on every ref; specified by agent-4's gates |
| SB-3 | Knowledge has no epistemic status, evidence or expiry; a single mistaken lesson changes the next plan, and contradictions coexist. | open; proposals only |
| SB-4 | No independent evaluator: the only judge of success is the engine that produced it. Shape verification cannot see goal semantics (S03, S10, S11 in the benchmark; agent-10's self-report and postcondition cases). | open |
| SB-5 | No continuous integration: no checks are reported on any open PR, so none of the gates runs automatically. A gate that runs only locally is not a gate. | open |
| SB-6 | Three `ADR-064` documents exist on unmerged branches. | open; registry |
| SB-7 | `851b650e` has no PR; it bundles twelve fixes and about 640 changed lines in `engine.py` with F03. | open; sequencing §7.4 |
| SB-8 | Four independent "permanent" gates disagree about the task record; a fix landed against one can leave another's markers stale. | open; §2.3 |
| SB-9 | The benchmark's production arm is task-path only and its prototype arm is not production code; neither is a release metric yet. | open; §2.8 |
| SB-10 | Storage growth: memory arms add roughly 30–35 KB per attempt against roughly 9 KB for the no-memory arm; pruning is operator-invoked. | measured per arm; the daily figure is an extrapolation |

---

## Appendix A — gate matrix, per test

Columns: baseline `8e490ef` · `851b650e` · `9ec54f5d` · `774aeba4` · `b976ac2b` · union
(`851b650e` plus agent-11's guard, temporary composition). "FAIL" is a real violation
(`--runxfail`).

**This workstream — `tests/test_false_success_memory_regression.py` (16)**

| test | baseline | 851b650e | 9ec54f5d | 774aeba4 | b976ac2b | union |
|---|---|---|---|---|---|---|
| `test_denied_work_is_not_completed_and_not_preferred` | pass | pass | pass | pass | pass | pass |
| `test_failed_work_is_not_completed_and_not_preferred` | pass | pass | pass | pass | pass | pass |
| `test_partial_skip_does_not_create_a_completed_episode` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_partial_skip_does_not_record_a_succeeded_strategy_outcome` | **FAIL** | pass | **FAIL** | **FAIL** | **FAIL** | pass |
| `test_partial_skip_goal_is_not_completed` | **FAIL** | pass | **FAIL** | **FAIL** | **FAIL** | pass |
| `test_partial_skip_prefer_never_names_the_skipped_resource` | pass | pass | pass | pass | pass | pass |
| `test_partial_skip_task_is_not_recorded_completed` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_skipped_work_does_not_become_an_achievable_belief` | **FAIL** | **FAIL** | pass | **FAIL** | **FAIL** | pass |
| `test_skipped_work_does_not_create_a_completed_episode` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_skipped_work_does_not_produce_prefer_guidance` | **FAIL** | **FAIL** | pass | **FAIL** | **FAIL** | pass |
| `test_skipped_work_does_not_record_a_succeeded_strategy_outcome` | **FAIL** | pass | **FAIL** | **FAIL** | **FAIL** | pass |
| `test_skipped_work_does_not_steer_a_later_goal` | **FAIL** | pass | **FAIL** | **FAIL** | **FAIL** | pass |
| `test_skipped_work_goal_is_not_completed` | **FAIL** | pass | **FAIL** | **FAIL** | **FAIL** | pass |
| `test_skipped_work_task_is_not_recorded_completed` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_unverified_success_does_not_produce_prefer_guidance` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_verified_success_still_completes_and_is_preferred` | pass | pass | pass | pass | pass | pass |
| **pass / fail** | 4 / 12 | 9 / 7 | 6 / 10 | 4 / 12 | 4 / 12 | 11 / 5 |

**Agent-11 — `tests/test_false_success_regression.py` (9)**

| test | baseline | 851b650e | 9ec54f5d | 774aeba4 | b976ac2b | union |
|---|---|---|---|---|---|---|
| `test_all_skipped_completion_is_audited_not_hidden` | pass | pass | pass | pass | pass | pass |
| `test_all_skipped_memory_informs_no_future_decision` | **FAIL** | **FAIL** | pass | **FAIL** | **FAIL** | pass |
| `test_all_skipped_never_mints_prefer_guidance` | **FAIL** | **FAIL** | pass | **FAIL** | **FAIL** | pass |
| `test_all_skipped_persists_no_achievable_belief` | **FAIL** | **FAIL** | pass | **FAIL** | **FAIL** | pass |
| `test_all_skipped_reflection_never_claims_success` | **FAIL** | **FAIL** | pass | **FAIL** | **FAIL** | pass |
| `test_denied_task_fails_closed_and_learns_avoidance` | pass | pass | pass | pass | pass | pass |
| `test_partial_skip_prefer_names_only_the_executed_success` | pass | pass | pass | pass | pass | pass |
| `test_verification_failure_is_never_success` | pass | pass | pass | pass | pass | pass |
| `test_verification_refused_never_executes_and_never_succeeds` | pass | pass | pass | pass | pass | pass |
| **pass / fail** | 5 / 4 | 5 / 4 | 9 / 0 | 5 / 4 | 5 / 4 | 9 / 0 |

**Agent-4 — `tests/test_agent4_false_success_memory_regression.py` (8)**

| test | baseline | 851b650e | 9ec54f5d | 774aeba4 | b976ac2b | union |
|---|---|---|---|---|---|---|
| `test_denied_work_produces_avoid_guidance_never_prefer` | pass | pass | pass | pass | pass | pass |
| `test_failed_work_produces_avoid_guidance_never_prefer` | pass | pass | pass | pass | pass | pass |
| `test_gate_skipped_resource_must_not_be_presented_as_prior_success` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_gate_unverified_success_must_not_produce_achievable_beliefs` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_gate_unverified_success_must_not_produce_prefer_guidance` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_guidance_and_beliefs_carry_no_authority_fields` | pass | pass | pass | pass | pass | pass |
| `test_skipped_steps_never_enter_verification_passed` | pass | pass | pass | pass | pass | pass |
| `test_unverifiable_steps_are_recorded_faithfully_in_the_episode` | pass | pass | pass | pass | pass | pass |
| **pass / fail** | 5 / 3 | 5 / 3 | 5 / 3 | 5 / 3 | 5 / 3 | 5 / 3 |

**Agent-10 — `tests/test_no_false_success_invariant.py` (10)**

| test | baseline | 851b650e | 9ec54f5d | 774aeba4 | b976ac2b | union |
|---|---|---|---|---|---|---|
| `test_approval_denial_never_becomes_success` | pass | pass | pass | pass | pass | pass |
| `test_denied_work_skipped_on_retry_never_becomes_success` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_failed_work_skipped_on_retry_never_becomes_success` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_failure_is_not_recorded_as_a_policy_denial` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_http_error_status_never_becomes_success` | **FAIL** | pass | **FAIL** | **FAIL** | **FAIL** | pass |
| `test_mutation_is_not_validated_by_the_executors_self_report` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_policy_denial_never_becomes_success` | pass | pass | pass | pass | pass | pass |
| `test_step_without_declared_evidence_is_not_counted_as_verified` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |
| `test_unsupported_intent_never_completes_without_its_postcondition` | **FAIL** | pass | **FAIL** | **FAIL** | **FAIL** | pass |
| `test_verified_success_is_still_recorded` | pass | pass | pass | pass | pass | pass |
| **pass / fail** | 3 / 7 | 5 / 5 | 3 / 7 | 3 / 7 | 3 / 7 | 5 / 5 |

## Appendix B — reproduction

```bash
cd /home/user/Arion
python3 -m venv .venv && .venv/bin/pip install -q pytest        # pytest 9.2.0, Python 3.11.2

# this branch
.venv/bin/python -m pytest -p no:cacheprovider -ra              # 2057 passed, 2 skipped, 12 xfailed
.venv/bin/python -m pytest tests/test_false_success_memory_regression.py -q --runxfail

# learning benchmark (≈40 s) and the context-policy ablation (≈10 s)
.venv/bin/python -m research.benchmark.run_learning_benchmark \
    --workdir /tmp/work --out /tmp/bench.json --quiet
ARION_BENCH_CTX_MISMATCH=1.0 .venv/bin/python -m research.benchmark.run_learning_benchmark \
    --agents proposed --workdir /tmp/work_ablation --out /tmp/ablation.json --quiet

# cross-branch evidence (each ref is extracted with git archive into a temp dir)
.venv/bin/python -m research.integration.run_gate_matrix          # 4 gates x 5 refs
.venv/bin/python -m research.integration.run_false_success_matrix --benchmark
.venv/bin/python -m research.integration.run_combined_measurement
bash research/integration/run_other_branch_suites.sh
bash research/integration/run_f_tests_on_baseline.sh
```

Recorded outputs: `research/results/false_success_gate_matrix.json`,
`false_success_matrix.json`, `false_success_combined_measurement.json`,
`arion_arm_guard_comparison.json`, `other_branch_test_runs.txt`,
`f_fix_tests_on_baseline.txt`, `branch_test_suite.txt`, `baseline_test_suite.txt`,
`learning_benchmark_results.json`, `ablation_context_policy.json`.

## Appendix C — corrections to my own earlier statements

1. **The context-policy ablation is supported; my earlier doubt was wrong.** I re-ran
   `ARION_BENCH_CTX_MISMATCH=1.0` on the final code: 0.828 verified against 0.862 for the
   default, S15 fails under the ablation (4 attempts, verdict failure), S27 succeeds in one
   attempt instead of three, S08 takes two instead of one, and mean attempts are identical
   (1.517). The only difference from the stored file is one random task id. The tables in
   `CONTINUOUS_LEARNING_ARCHITECTURE.md` §11, `ARION_LEARNING_BENCHMARK.md` §8 and
   `ARION_RESEARCH_REPORT.md` stand as written.
2. **The full default benchmark reproduces exactly** — summary and per-scenario results
   identical to `research/results/learning_benchmark_results.json`.
3. **Storage sizes reproduce** within rounding (§0.7.5).
4. **Three branches moved during this round.** `9ec54f5d` advanced from `7c68303` to `8bdff5f`
   (agent-11's guard and report), `774aeba4` from `c25390d` to `6e56856`, `b976ac2b` from
   `5e87162` to `198f356`. All results in this report use the new heads unless a row says
   otherwise (the 130 resource tests were run at `7c68303`).
