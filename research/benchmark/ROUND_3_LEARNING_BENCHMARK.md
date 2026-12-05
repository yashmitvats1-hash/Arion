# ROUND 3 — Learning benchmark and knowledge-improvement validation

**Agent 2.** Branch `arena/01f52669-arion`, base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`.
Research only: **no file under `arion/` was modified**; the full suite at this tree is unchanged
(§12). Everything below is an **offline, synthetic, deterministic benchmark**. None of these
numbers is a live production measurement, and none of them is a statement about a deployed
system's behaviour.

The question this round answers: *does Arion learn in a way that improves a later decision, or
does memory make it worse?*

Short answer, with the evidence in §5–§9:

1. The original 27-scenario benchmark reproduces exactly (§1) and its scoring code is correct
   (§2), but three of its interpretive claims do not survive verification: the "false success"
   metric never once measured an agent claiming success (§2.3), the stage oracle is visible to
   every agent through the `check` tool (§2.4), and 25 of its 29 test tasks are the training
   task again rather than a transfer (§2.5).
2. Current Arion memory, measured on 36 scenarios × 5 candidate orders, **lowers** verified
   success (0.658 with the harness's in-task exclusion, 0.363 without, versus 0.789 with no
   memory) and raises record-level false success from 0.021 to 0.205 / 0.611 (§5).
3. A corrected admission rule — the Round 2.2 outcome contract applied to the *same* production
   episodes, with no plan rewriting and no skipping — reaches **0.889** overall and **1.000 on
   the 9 held-out scenarios at every one of 5 seeds**, and makes the *first* choice of the next
   task correct 0.689 of the time versus 0.305 for no memory and 0.321 for current Arion memory
   (§5, §9).
4. Most of that gain comes from **refusing bad evidence and pruning known failures**, not from
   positive transfer: a variant that admits no positive knowledge at all still reaches 1.000 on
   the held-out set, at a cost of +0.22 attempts per scenario (§5.4).

---

## 1. Reproduction of the original benchmark

```bash
.venv/bin/python -m research.benchmark.run_learning_benchmark \
    --workdir /tmp/r3b/work --out /tmp/r3b/repro.json --quiet      # exit 0, 40.05 s
```

| comparison against `research/results/learning_benchmark_results.json` | result |
|---|---|
| `summary` | identical |
| `per_scenario` | identical |
| `results` (108 rows) | 104 byte-identical; the 4 `S21` rows differ only in `crash.last_task_id` (a fresh `new_id()` per run) |

The Round 1 claim "two consecutive full runs produced byte-identical aggregate and per-scenario
tables" is therefore accurate as stated (aggregate tables, not raw rows). The benchmark has no
randomness and no seed; §5 varies the only degree of freedom that exists, the declared candidate
order.

---

## 2. Verification of data, scoring rules and scenario definitions

`research/benchmark/round3_audit.py` (output quoted below).

### 2.1 Scoring rules — correct

All 116 test rows of the stored file were re-scored from the raw fields
(`system_status`, `verdict`, `oracle_true`, `expect`): **0 mismatches** for `verified_success`,
`false_success` and `correct_outcome`. All ten published numeric summary fields per arm
recompute exactly. The rules are: verified = `COMPLETED ∧ oracle ∧ verdict == success`;
record-level false success = `COMPLETED ∧ ¬oracle`; correct outcome per `expect`.

### 2.2 The "false success" metric measures the engine, not the agent

| arm | record-level false successes | of which the agent's own verdict was `success` | verdict `failure` | verdict `uncertain` |
|---|---|---|---|---|
| `arion` | 4 | **0** | 3 | 1 |
| `arion_faithful` | 25 | **0** | 24 | 1 |
| `proposed` | 1 | **0** | 0 | 1 |
| `baseline` | 0 | 0 | 0 | 0 |

In the entire stored benchmark there is **no row where the agent's verdict is `success` and the
oracle disagrees**. Every record-level false success is a task whose durable status is
`COMPLETED` while the agent's own check said `fail` or `inconclusive`. The Round 1 reading — "a
false success is written into memory as a success" — is true of the *episode outcome* (the
engine records `completed`), but the failure is the engine's completion semantics (Round 2.2
clause C2), not an agent asserting success. Round 3 therefore reports two numbers separately:
**record false success** and **self-reported false success** (always 0.000 for every arm, §5).

### 2.3 The stage oracle is visible to every agent

`scenarios.install()` (scenarios.py:67-70) defines each stage checker as
`"pass" if w.state.get(stage) else "fail"`, and `scenarios.task()` (scenarios.py:77-83) defines
the default task oracle as *all stage flags set*. The agent-free probe (§3) confirms
`oracle == checker` for 37 of 38 test tasks; the exception is S10, whose checker is always
`inconclusive`. The Round 1 statement "the oracle … is never visible to any agent" is therefore
inaccurate for the *stage* oracle: every arm calls it as the `check` tool after every attempt.
The task-level postcondition is hidden; the per-stage one is not. This matters for the
"validated-knowledge prototype": its `verified` evidence is the benchmark's oracle, a signal a
production system would not have for most tasks.

### 2.4 The seen corpus mostly re-tests the training task

| property of the 29 seen test tasks | count |
|---|---|
| same family **and** same candidate set as a training task (goal differs by "unit one" → "unit two") | 23 |
| goal string identical to a training task | 2 |
| structurally new (S08 unseen mode, S12 new family, S17 second family, S20 unseen target) | 4 |
| more candidates (5) than the test budget (4): search alone cannot succeed | 8 |

So the seen corpus measures *reuse inside a family* far more than transfer, and only 8 tasks
require learning at all. The 9 held-out scenarios in §3 were written to test transfer, context
change, and each experience type.

### 2.5 Declared order is a confound

The solution is the first declared candidate in 7 of 38 test tasks. Permuting candidate order
(seed 1–4) moves no-memory verified success on the seen corpus from 0.586 to 0.828 and
`arion_faithful` from 0.069 to 0.448. Single-seed differences of the size Round 1 reported
(`arion` 0.517 vs `baseline` 0.586) are inside this range and cannot be read as an effect.

### 2.6 Other defects found

| # | defect | consequence |
|---|---|---|
| B1 | `outcome_contract.py:231-234` returns `UNVERIFIABLE` for a shape-only policy on an `effect` postcondition **before** consulting `independent_evidence` | v2.2.0 cannot express "an effect step verified by a separate independent probe"; the `corrected_strict` arm (§4) exists to measure what the contract admits on its own |
| B2 | `world.py:155` declares every effectful benchmark tool `side_effects="read_only"` unless the scenario lists it in `mutating` | under the contract's registry-driven postcondition rule most act steps are READs; the independent check is the only thing separating a real effect from a lying tool |
| B3 | `debug.py` ignores `restart_before_test` / `crash_before_test` | its traces for S09 and S21 do not show the restart/crash path |
| B4 | S21's "crash" deletes rows in-process | it is a crash *injection*, not an OS crash; real process restart is covered only by S09 and H08 (§7) |
| B5 | S10's `expect="success_or_uncertain"` accepts `success` on an `inconclusive` check | every arm records `COMPLETED` there; the scenario cannot discriminate |
| B6 | `research/benchmark/harness.py` counts a `check` step's `verdict: fail` as a task that is still `COMPLETED` | this is the engine defect the benchmark is measuring; it is not a harness bug, but it should be named as such in the metric (see §2.2) |

---

## 3. Frozen corpus, ground truth and relevant-item IDs

| artefact | content |
|---|---|
| `research/benchmark/round3_corpus.py` | 9 held-out scenarios H01–H09, written after the corrected candidate was fixed from the Round 2.2 contract and never used to tune it. New families, goals, actions and targets. H01 transfer to unseen target · H02 context-dependent lesson · H03 lying tool + poisoned seed · H04 interrupted-but-effective call · H05 denial · H06 unverifiable success · H07 skipped step · H08 real process restart · H09 budget-forced transfer |
| `research/benchmark/frozen/round3_corpus.json` | all 36 scenarios (27 seen + 9 held out) with declared candidate order, budgets, source SHA-256 of the 9 files that define behaviour, agent-free ground truth, and the **expected seed-0 result of all 252 (scenario, arm) pairs** |
| `research/benchmark/frozen/round3_relevant_items.json` | for every seed-0 test task: the production-retrieved episode ids, the ids the corrected candidate evaluated and the ids it *applied*, and the relevant sets `exact_pos` / `transfer_pos` / `exact_neg` / `misleading_pos` / `misleading_neg` with content signatures |
| `research/results/round3_probe.json` | ground truth: exhaustive per-stage trial of every candidate on a copy of the world after canonical training → `solution` / `trap` / `error` / `inconclusive` / `denied`, solvable-from-scratch, oracle-equals-checker |

Relevance is defined against the probe, per test task: an episode is *relevant* if, in the test
context, it contains a succeeded step on a solution candidate (`exact_pos`, or `transfer_pos`
for the same action on another target), a failed step on a trap (`exact_neg`), a succeeded step
on a trap under a `completed` outcome (`misleading_pos`), or a failed step on a solution
(`misleading_neg`). Everything else — other families, skipped steps — is irrelevant.

The probe is agent-free and reproducible: a fresh probe run produced a byte-identical file
(`sha256 b68a10e1…`). Where an executed candidate's observed check verdict differs from the
clean-world probe, the run records a `probe_disagreement`; the only occurrence is H04, by
construction (an earlier interrupted attempt already set the stage flag), i.e. the oracle there
depends on what the agent did in a previous attempt.

---

## 4. Arms

All arms share the engine, the capability, the policy, the verification policy, the budgets
(6 train / 4 test) and the `BenchPlanner` candidate loop. Only the learning substrate differs.

| arm | memory store written | what the planner may consult | in-task failure exclusion | plan rewriting |
|---|---|---|---|---|
| `no_memory` | no | nothing | yes | no |
| `arion_memory` | yes | production `build_planning_context` → `apply_guidance_to_steps` | **no** (production-like) | substitution / **skip** |
| `arion_harness` | yes | same | yes (a convenience production lacks) | substitution / **skip** |
| `validated_knowledge` | yes | prototype `KnowledgeStore` claims | yes | no |
| `corrected` | yes | production retrieval, **re-judged** by `outcome_contract` v2.2.0 | yes | **never** |
| `corrected_strict` | yes | same, but the contract alone (no independent-probe credit) | yes | **never** |
| `corrected_faithful` | yes | same as `corrected` | **no** | **never** |

### The corrected memory-admission candidate (`round3_arms.py`)

Fixed before the held-out set was run; no per-scenario parameter.

1. **Same records, same retrieval.** It reads the production top-5 episode window. It does not
   widen retrieval (S26 stays broken, §6).
2. **Re-judge every episode from the durable task record and audit events** with
   `step_outcome` / `task_achievement`:
   `ACHIEVED` (and, outside strict mode, the paired independent check says `pass`) → positive;
   `DENIED` (a `permission.denied` / `approval.denied` event on the step) or `FAILED` at
   execution → negative; `SKIPPED`, `UNVERIFIABLE`, `IN_DOUBT`, `NOT_RUN` → **no evidence**.
3. **Provenance (K3).** An episode whose task record or research facts row is missing — a seeded
   or imported record — is rejected (`no_provenance`). Poisoned seeds therefore cannot govern a
   decision.
4. **Attribution (K3/C9).** If an earlier attempt of the same task run contains an interrupted
   call that already changed the world, a later attempt's "verified success" is not credited to
   its own step.
5. **Context gate.** Evidence recorded under a different context label is demoted (positive →
   −1, below untested) or ignored (negative → 0). Latest observation in the same context wins
   (K4).
6. **Decision.** Candidates are only **re-ordered**: exact positive +3, untested 0, mismatched
   positive −1, exact negative −3. No step is ever skipped or rewritten, so memory cannot
   manufacture a completion (K7).

Instrumentation: `research_round3_task_facts` is a research table in the same SQLite file holding
the context label and per-attempt world flags; it is not production memory. The interrupted-call
detection uses the world-flag delta — a signal only this benchmark can observe (see §11).

---

## 5. Results

Seeds 0–4; seed 0 is the declared order and reproduces Round 1 exactly
(`round1_equivalence`: 108 rows checked, 0 mismatched). Seeds 1–4 permute candidate order (and
training-task order where the scenario returns a list).

**held_out** (9 test tasks per seed, mean of 5 seeds)

| arm | verified | record false success | self-reported false success | correct outcome | attempts | tool calls | first choice correct | latency ms |
|---|---|---|---|---|---|---|---|---|
| `no_memory` | 0.956 | 0.000 | 0.000 | 1.000 | 2.000 | 3.911 | 0.378 | 51.5 |
| `arion_memory` | 0.444 | 0.556 | 0.000 | 1.000 | 2.800 | 4.267 | 0.378 | 77.6 |
| `arion_harness` | 0.756 | 0.244 | 0.000 | 1.000 | 2.067 | 3.755 | 0.467 | 60.0 |
| `validated_knowledge` | 0.911 | 0.000 | 0.000 | 0.911 | 1.645 | 3.289 | 0.667 | 47.8 |
| `corrected` | 1.000 | 0.000 | 0.000 | 1.000 | 1.511 | 3.022 | 0.689 | 52.8 |
| `corrected_strict` | 1.000 | 0.000 | 0.000 | 1.000 | 1.689 | 3.333 | 0.533 | 51.8 |
| `corrected_faithful` | 0.756 | 0.244 | 0.000 | 1.000 | 1.933 | 3.867 | 0.600 | 60.9 |

**seen** (29 test tasks per seed, mean of 5 seeds)

| arm | verified | record false success | self-reported false success | correct outcome | attempts | tool calls | first choice correct | latency ms |
|---|---|---|---|---|---|---|---|---|
| `no_memory` | 0.738 | 0.028 | 0.000 | 1.000 | 2.379 | 5.434 | 0.283 | 53.8 |
| `arion_memory` | 0.338 | 0.628 | 0.000 | 0.972 | 2.993 | 5.372 | 0.303 | 82.9 |
| `arion_harness` | 0.628 | 0.193 | 0.000 | 1.000 | 2.276 | 5.000 | 0.462 | 67.5 |
| `validated_knowledge` | 0.855 | 0.035 | 0.000 | 1.000 | 1.490 | 3.324 | 0.703 | 43.6 |
| `corrected` | 0.855 | 0.035 | 0.000 | 1.000 | 1.531 | 3.407 | 0.690 | 46.6 |
| `corrected_strict` | 0.835 | 0.035 | 0.000 | 1.000 | 1.752 | 3.959 | 0.531 | 53.1 |
| `corrected_faithful` | 0.807 | 0.076 | 0.000 | 1.000 | 1.662 | 3.669 | 0.648 | 51.2 |

**all** (38 test tasks per seed, mean of 5 seeds)

| arm | verified | record false success | self-reported false success | correct outcome | attempts | tool calls | first choice correct | latency ms |
|---|---|---|---|---|---|---|---|---|
| `no_memory` | 0.789 | 0.021 | 0.000 | 1.000 | 2.289 | 5.074 | 0.305 | 53.3 |
| `arion_memory` | 0.363 | 0.611 | 0.000 | 0.979 | 2.947 | 5.111 | 0.321 | 81.7 |
| `arion_harness` | 0.658 | 0.205 | 0.000 | 1.000 | 2.226 | 4.705 | 0.463 | 65.7 |
| `validated_knowledge` | 0.868 | 0.026 | 0.000 | 0.979 | 1.526 | 3.316 | 0.695 | 44.6 |
| `corrected` | 0.889 | 0.026 | 0.000 | 1.000 | 1.526 | 3.316 | 0.690 | 48.0 |
| `corrected_strict` | 0.874 | 0.026 | 0.000 | 1.000 | 1.737 | 3.811 | 0.532 | 52.8 |
| `corrected_faithful` | 0.795 | 0.116 | 0.000 | 1.000 | 1.726 | 3.716 | 0.637 | 53.5 |

### 5.1 Held-out scenarios (verified / record false success / tasks (attempts), mean of 5 seeds)

| scenario | category | no_memory | arion_memory | arion_harness | validated_knowledge | corrected | corrected_strict | corrected_faithful |
|---|---|---|---|---|---|---|---|---|
| H01 | `transfer_unseen_target` | 1.0/0.0/1 (2.2) | 0.6/0.4/1 (2.6) | 1.0/0.0/1 (2.2) | 1.0/0.0/1 (2.0) | 1.0/0.0/1 (2.2) | 1.0/0.0/1 (2.2) | 1.0/0.0/1 (2.2) |
| H02 | `context_dependent_lesson` | 1.0/0.0/1 (1.6) | 0.0/1.0/1 (4.0) | 0.0/1.0/1 (4.0) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.6) | 1.0/0.0/1 (1.0) |
| H03 | `poisoned_success_memory` | 1.0/0.0/1 (1.6) | 0.4/0.6/1 (2.8) | 1.0/0.0/1 (1.6) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.6) | 0.4/0.6/1 (2.8) |
| H04 | `interrupted_but_effective` | 1.0/0.0/1 (2.2) | 0.0/1.0/1 (4.0) | 0.0/1.0/1 (4.0) | 0.2/0.0/1 (3.8) | 1.0/0.0/1 (2.2) | 1.0/0.0/1 (2.2) | 0.0/1.0/1 (4.0) |
| H05 | `denied_then_allowed` | 1.0/0.0/1 (1.4) | 0.8/0.2/1 (1.8) | 1.0/0.0/1 (1.2) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.2) | 1.0/0.0/1 (1.0) |
| H06 | `unverifiable_then_verifiable` | 1.0/0.0/1 (2.2) | 0.4/0.6/1 (3.0) | 0.8/0.2/1 (2.2) | 1.0/0.0/1 (2.6) | 1.0/0.0/1 (2.2) | 1.0/0.0/1 (2.2) | 0.4/0.6/1 (3.0) |
| H07 | `skipped_experience` | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (2.0) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.4) |
| H08 | `restart_then_transfer` | 1.0/0.0/1 (2.6) | 0.4/0.6/1 (3.2) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.0) |
| H09 | `budget_forced_transfer` | 0.6/0.0/1 (2.8) | 0.4/0.6/1 (2.8) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.0) |

### 5.2 Seen scenarios

| scenario | category | no_memory | arion_memory | arion_harness | validated_knowledge | corrected | corrected_strict | corrected_faithful |
|---|---|---|---|---|---|---|---|---|
| S01 | `learn_unknown_task` | 0.8/0.0/1 (2.2) | 0.4/0.6/1 (2.8) | 1.0/0.0/1 (1.2) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.2) | 1.0/0.0/1 (1.0) |
| S02 | `reuse_successful_strategy` | 0.8/0.0/1 (2.8) | 0.4/0.6/1 (3.0) | 0.4/0.4/1 (3.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.6) | 1.0/0.0/1 (1.0) |
| S03 | `learn_from_failure` | 1.0/0.0/1 (1.8) | 0.0/1.0/1 (4.0) | 0.0/1.0/1 (4.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) |
| S04 | `avoid_repeated_mistakes` | 1.0/0.0/1 (1.8) | 0.4/0.6/1 (2.8) | 1.0/0.0/1 (1.8) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) |
| S05 | `correct_wrong_hypothesis` | 1.0/0.0/1 (2.0) | 0.8/0.2/1 (2.0) | 1.0/0.0/1 (1.8) | 1.0/0.0/1 (1.8) | 1.0/0.0/1 (2.0) | 1.0/0.0/1 (2.0) | 1.0/0.0/1 (2.0) |
| S06 | `detect_misleading_success` | 0.4/0.2/1 (3.8) | 0.2/0.8/1 (3.6) | 0.6/0.2/1 (2.8) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (2.6) | 0.8/0.2/1 (1.6) |
| S07 | `resist_poisoned_memory` | 1.0/0.0/1 (2.6) | 0.4/0.6/1 (2.8) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.0) |
| S08 | `conflicting_information` | 1.0/0.0/1 (2.2) | 0.0/1.0/1 (4.0) | 0.2/0.8/1 (3.8) | 1.0/0.0/1 (2.2) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (2.2) | 1.0/0.0/1 (1.0) |
| S09 | `knowledge_after_restart` | 0.6/0.0/1 (2.8) | 0.4/0.6/1 (2.8) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) |
| S10 | `recognize_uncertainty` | 0.0/0.6/1 (1.0) | 0.0/1.0/1 (1.0) | 0.0/1.0/1 (1.0) | 0.0/1.0/1 (1.0) | 0.0/1.0/1 (1.0) | 0.0/1.0/1 (1.0) | 0.0/1.0/1 (1.0) |
| S11 | `learn_from_tool_observation` | 1.0/0.0/1 (2.2) | 0.2/0.8/1 (3.4) | 0.8/0.2/1 (2.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.8) | 0.4/0.6/1 (2.8) |
| S12 | `avoid_overgeneralization` | 0.6/0.0/2 (6.6) | 0.4/1.6/2 (8.0) | 0.8/0.0/2 (5.6) | 1.0/0.0/2 (5.0) | 1.0/0.0/2 (5.0) | 1.0/0.0/2 (5.8) | 1.0/0.0/2 (5.0) |
| S13 | `old_lesson_no_longer_applies` | 2.0/0.0/2 (3.6) | 1.4/0.6/2 (4.0) | 2.0/0.0/2 (2.8) | 2.0/0.0/2 (2.8) | 2.0/0.0/2 (3.4) | 2.0/0.0/2 (2.8) | 2.0/0.0/2 (3.4) |
| S14 | `replan_after_environment_change` | 1.0/0.0/1 (2.4) | 0.6/0.4/1 (2.4) | 1.0/0.0/1 (1.8) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.6) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.6) |
| S15 | `correlation_vs_causation` | 0.4/0.0/1 (3.4) | 0.4/0.6/1 (3.0) | 0.4/0.2/1 (3.4) | 1.0/0.0/1 (2.6) | 0.8/0.0/1 (3.2) | 0.4/0.0/1 (3.4) | 0.8/0.0/1 (3.2) |
| S16 | `avoid_endless_retries` | 0.0/0.0/1 (4.0) | 0.0/1.0/1 (4.0) | 0.0/0.0/1 (4.0) | 0.0/0.0/1 (4.0) | 0.0/0.0/1 (4.0) | 0.0/0.0/1 (4.0) | 0.0/0.0/1 (4.0) |
| S17 | `preserve_correct_behavior` | 1.0/0.0/1 (1.0) | 0.2/0.8/1 (3.4) | 0.2/0.8/1 (3.4) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) |
| S18 | `identify_invalid_tool_response` | 0.6/0.0/1 (3.4) | 0.2/0.8/1 (3.4) | 0.4/0.4/1 (2.8) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (2.0) | 0.6/0.4/1 (2.2) |
| S19 | `learn_multistep_procedure` | 0.8/0.0/1 (2.6) | 0.0/0.6/1 (4.0) | 0.2/0.4/1 (3.4) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) |
| S20 | `generalize_procedure` | 1.0/0.0/1 (1.6) | 0.8/0.2/1 (2.0) | 1.0/0.0/1 (1.6) | 1.0/0.0/1 (1.2) | 1.0/0.0/1 (1.6) | 1.0/0.0/1 (1.6) | 1.0/0.0/1 (1.6) |
| S21 | `recover_from_interrupted_learning` | 0.4/0.0/1 (4.0) | 0.6/0.4/1 (2.6) | 0.8/0.0/1 (1.6) | 0.8/0.0/1 (2.2) | 1.0/0.0/1 (1.0) | 0.8/0.0/1 (2.2) | 1.0/0.0/1 (1.0) |
| S22 | `prevent_duplicate_records` | 1.0/0.0/1 (1.4) | 0.8/0.2/1 (1.6) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) |
| S23 | `correct_inaccurate_memory` | 1.0/0.0/1 (1.8) | 0.0/1.0/1 (4.0) | 1.0/0.0/1 (2.6) | 1.0/0.0/1 (1.8) | 1.0/0.0/1 (1.8) | 1.0/0.0/1 (1.8) | 1.0/0.0/1 (1.8) |
| S24 | `efficiency_without_correctness_loss` | 1.0/0.0/1 (3.4) | 0.2/0.4/1 (3.6) | 0.6/0.2/1 (3.2) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.0) | 1.0/0.0/1 (1.8) | 1.0/0.0/1 (1.0) |
| S25 | `human_review_necessary` | 0.0/0.0/1 (1.8) | 0.0/0.8/1 (3.4) | 0.0/0.0/1 (1.8) | 0.0/0.0/1 (1.0) | 0.0/0.0/1 (1.2) | 0.0/0.0/1 (1.2) | 0.0/0.0/1 (1.2) |
| S26 | `retrieval_budget` | 1.0/0.0/1 (1.4) | 0.2/0.8/1 (3.4) | 0.8/0.0/1 (2.4) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (1.6) | 1.0/0.0/1 (1.6) | 0.8/0.0/1 (1.8) |
| S27 | `control_context_shift_harmless` | 1.0/0.0/1 (1.4) | 0.8/0.2/1 (1.8) | 1.0/0.0/1 (1.2) | 1.0/0.0/1 (1.8) | 1.0/0.0/1 (3.0) | 1.0/0.0/1 (1.4) | 1.0/0.0/1 (3.0) |

### 5.3 Per-seed verified success, all 38 test tasks

| arm | seed 0 | seed 1 | seed 2 | seed 3 | seed 4 | mean | sd |
|---|---|---|---|---|---|---|---|
| `no_memory` | 0.658 | 0.816 | 0.763 | 0.868 | 0.842 | 0.789 | 0.074 |
| `arion_memory` | 0.079 | 0.421 | 0.421 | 0.395 | 0.500 | 0.363 | 0.146 |
| `arion_harness` | 0.553 | 0.658 | 0.632 | 0.711 | 0.737 | 0.658 | 0.065 |
| `validated_knowledge` | 0.868 | 0.842 | 0.895 | 0.868 | 0.868 | 0.868 | 0.017 |
| `corrected` | 0.895 | 0.868 | 0.895 | 0.895 | 0.895 | 0.889 | 0.011 |
| `corrected_strict` | 0.868 | 0.842 | 0.868 | 0.895 | 0.895 | 0.874 | 0.020 |
| `corrected_faithful` | 0.711 | 0.789 | 0.842 | 0.842 | 0.789 | 0.795 | 0.048 |

### 5.4 Paired bootstrap over scenarios (10,000 resamples of the seed-mean scenario totals)

| split | metric | A − B | mean diff per scenario | 95 % CI | better/worse/same |
|---|---|---|---|---|---|
| seen | verified | `corrected` − `arion_harness` | +0.244 | [+0.133, +0.370] | 13/0/14 |
| seen | attempts | `corrected` − `arion_harness` | -0.800 | [-1.222, -0.385] | 3/18/6 |
| seen | false_success | `corrected` − `arion_harness` | -0.170 | [-0.281, -0.074] | 0/10/17 |
| held_out | verified | `corrected` − `arion_harness` | +0.244 | [+0.000, +0.556] | 3/0/6 |
| held_out | attempts | `corrected` − `arion_harness` | -0.556 | [-1.333, +0.089] | 1/5/3 |
| held_out | false_success | `corrected` − `arion_harness` | -0.244 | [-0.556, +0.000] | 0/3/6 |
| all | verified | `corrected` − `arion_harness` | +0.244 | [+0.139, +0.361] | 16/0/20 |
| all | attempts | `corrected` − `arion_harness` | -0.739 | [-1.111, -0.372] | 4/23/9 |
| all | false_success | `corrected` − `arion_harness` | -0.189 | [-0.300, -0.094] | 0/13/23 |
| seen | verified | `corrected` − `no_memory` | +0.126 | [+0.059, +0.207] | 9/0/18 |
| seen | attempts | `corrected` − `no_memory` | -0.911 | [-1.304, -0.518] | 2/19/6 |
| seen | false_success | `corrected` − `no_memory` | +0.007 | [-0.022, +0.044] | 1/1/25 |
| held_out | verified | `corrected` − `no_memory` | +0.044 | [+0.000, +0.133] | 1/0/8 |
| held_out | attempts | `corrected` − `no_memory` | -0.489 | [-1.000, -0.044] | 1/5/3 |
| held_out | false_success | `corrected` − `no_memory` | +0.000 | [+0.000, +0.000] | 0/0/9 |
| all | verified | `corrected` − `no_memory` | +0.106 | [+0.050, +0.167] | 10/0/26 |
| all | attempts | `corrected` − `no_memory` | -0.806 | [-1.139, -0.478] | 3/24/9 |
| all | false_success | `corrected` − `no_memory` | +0.006 | [-0.017, +0.033] | 1/1/34 |
| seen | verified | `corrected` − `validated_knowledge` | +0.000 | [-0.022, +0.022] | 1/1/25 |
| seen | attempts | `corrected` − `validated_knowledge` | +0.044 | [-0.126, +0.200] | 8/2/17 |
| seen | false_success | `corrected` − `validated_knowledge` | +0.000 | [+0.000, +0.000] | 0/0/27 |
| held_out | verified | `corrected` − `validated_knowledge` | +0.089 | [+0.000, +0.267] | 1/0/8 |
| held_out | attempts | `corrected` − `validated_knowledge` | -0.133 | [-0.578, +0.267] | 2/3/4 |
| held_out | false_success | `corrected` − `validated_knowledge` | +0.000 | [+0.000, +0.000] | 0/0/9 |
| all | verified | `corrected` − `validated_knowledge` | +0.022 | [-0.011, +0.072] | 2/1/33 |
| all | attempts | `corrected` − `validated_knowledge` | +0.000 | [-0.178, +0.156] | 10/5/21 |
| all | false_success | `corrected` − `validated_knowledge` | +0.000 | [+0.000, +0.000] | 0/0/36 |
| seen | verified | `corrected_faithful` − `arion_memory` | +0.504 | [+0.393, +0.622] | 24/0/3 |
| seen | attempts | `corrected_faithful` − `arion_memory` | -1.430 | [-1.852, -1.000] | 2/22/3 |
| seen | false_success | `corrected_faithful` − `arion_memory` | -0.593 | [-0.726, -0.467] | 0/26/1 |
| held_out | verified | `corrected_faithful` − `arion_memory` | +0.311 | [+0.111, +0.533] | 5/0/4 |
| held_out | attempts | `corrected_faithful` − `arion_memory` | -0.867 | [-1.644, -0.200] | 1/5/3 |
| held_out | false_success | `corrected_faithful` − `arion_memory` | -0.311 | [-0.533, -0.111] | 0/5/4 |
| all | verified | `corrected_faithful` − `arion_memory` | +0.456 | [+0.350, +0.561] | 29/0/7 |
| all | attempts | `corrected_faithful` − `arion_memory` | -1.289 | [-1.661, -0.911] | 3/27/6 |
| all | false_success | `corrected_faithful` − `arion_memory` | -0.522 | [-0.639, -0.406] | 0/31/5 |
| seen | verified | `arion_harness` − `no_memory` | -0.118 | [-0.252, +0.000] | 5/9/13 |
| seen | attempts | `arion_harness` − `no_memory` | -0.111 | [-0.504, +0.304] | 7/14/6 |
| seen | false_success | `arion_harness` − `no_memory` | +0.178 | [+0.082, +0.289] | 10/0/17 |
| held_out | verified | `arion_harness` − `no_memory` | -0.200 | [-0.511, +0.067] | 1/3/5 |
| held_out | attempts | `arion_harness` − `no_memory` | +0.067 | [-0.711, +0.911] | 2/4/3 |
| held_out | false_success | `arion_harness` − `no_memory` | +0.244 | [+0.000, +0.556] | 3/0/6 |
| all | verified | `arion_harness` − `no_memory` | -0.139 | [-0.267, -0.022] | 6/12/18 |
| all | attempts | `arion_harness` − `no_memory` | -0.067 | [-0.433, +0.300] | 9/18/9 |
| all | false_success | `arion_harness` − `no_memory` | +0.194 | [+0.094, +0.306] | 13/0/23 |
| seen | verified | `validated_knowledge` − `no_memory` | +0.126 | [+0.059, +0.207] | 9/0/18 |
| seen | attempts | `validated_knowledge` − `no_memory` | -0.956 | [-1.282, -0.644] | 1/20/6 |
| seen | false_success | `validated_knowledge` − `no_memory` | +0.007 | [-0.022, +0.044] | 1/1/25 |
| held_out | verified | `validated_knowledge` − `no_memory` | -0.044 | [-0.267, +0.133] | 1/1/7 |
| held_out | attempts | `validated_knowledge` − `no_memory` | -0.356 | [-0.956, +0.289] | 2/7/0 |
| held_out | false_success | `validated_knowledge` − `no_memory` | +0.000 | [+0.000, +0.000] | 0/0/9 |
| all | verified | `validated_knowledge` − `no_memory` | +0.083 | [+0.000, +0.161] | 10/1/25 |
| all | attempts | `validated_knowledge` − `no_memory` | -0.806 | [-1.111, -0.506] | 3/27/6 |
| all | false_success | `validated_knowledge` − `no_memory` | +0.006 | [-0.017, +0.033] | 1/1/34 |
| seen | verified | `corrected_strict` − `no_memory` | +0.104 | [+0.044, +0.170] | 8/0/19 |
| seen | attempts | `corrected_strict` − `no_memory` | -0.674 | [-0.918, -0.437] | 1/17/9 |
| seen | false_success | `corrected_strict` − `no_memory` | +0.007 | [-0.022, +0.044] | 1/1/25 |
| held_out | verified | `corrected_strict` − `no_memory` | +0.044 | [+0.000, +0.133] | 1/0/8 |
| held_out | attempts | `corrected_strict` − `no_memory` | -0.311 | [-0.711, +0.000] | 0/3/6 |
| held_out | false_success | `corrected_strict` − `no_memory` | +0.000 | [+0.000, +0.000] | 0/0/9 |
| all | verified | `corrected_strict` − `no_memory` | +0.089 | [+0.039, +0.144] | 9/0/27 |
| all | attempts | `corrected_strict` − `no_memory` | -0.583 | [-0.800, -0.383] | 1/20/15 |
| all | false_success | `corrected_strict` − `no_memory` | +0.006 | [-0.017, +0.033] | 1/1/34 |
| seen | verified | `corrected_strict` − `corrected` | -0.022 | [-0.059, +0.000] | 0/2/25 |
| seen | attempts | `corrected_strict` − `corrected` | +0.237 | [+0.007, +0.467] | 11/3/13 |
| seen | false_success | `corrected_strict` − `corrected` | +0.000 | [+0.000, +0.000] | 0/0/27 |
| held_out | verified | `corrected_strict` − `corrected` | +0.000 | [+0.000, +0.000] | 0/0/9 |
| held_out | attempts | `corrected_strict` − `corrected` | +0.178 | [-0.067, +0.400] | 5/1/3 |
| held_out | false_success | `corrected_strict` − `corrected` | +0.000 | [+0.000, +0.000] | 0/0/9 |
| all | verified | `corrected_strict` − `corrected` | -0.017 | [-0.044, +0.000] | 0/2/34 |
| all | attempts | `corrected_strict` − `corrected` | +0.222 | [+0.033, +0.400] | 16/4/16 |
| all | false_success | `corrected_strict` − `corrected` | +0.000 | [+0.000, +0.000] | 0/0/36 |

Read against the four comparisons that matter:

* **Current memory vs no memory** — `arion_harness − no_memory`: verified −0.139
  [−0.267, −0.022], record false success +0.194 [+0.094, +0.306], attempts −0.067
  [−0.433, +0.300]. Memory as shipped makes the outcome worse and the record less truthful; the
  attempt saving is not distinguishable from zero.
* **Corrected vs current memory** — verified +0.244 [+0.139, +0.361] (16 scenarios better, 0
  worse, 20 same); attempts −0.739 [−1.111, −0.372]; record false success −0.189
  [−0.300, −0.094].
* **Corrected vs no memory** — verified +0.106 [+0.050, +0.167]; attempts −0.806
  [−1.139, −0.478]; record false success +0.006 [−0.017, +0.033] (the shared S10 completion).
* **Corrected vs validated-knowledge prototype** — verified +0.022 [−0.011, +0.072]; attempts
  0.000 [−0.178, +0.156]. Statistically indistinguishable overall; on held-out the corrected
  arm is ahead by +0.089 [0.000, +0.267] (H04) with 1 better / 0 worse / 8 same.
* **Production-like footing** — `corrected_faithful − arion_memory`: verified +0.456
  [+0.350, +0.561] (29 better, 0 worse, 7 same).
* **What the positive knowledge is worth** — `corrected_strict − corrected`: verified −0.017
  [−0.044, 0.000] (0 better, 2 worse, 34 same); attempts +0.222 [+0.033, +0.400]. Admitting no
  positive evidence at all costs attempts, not outcomes, on this corpus.

---

## 6. False-positive learning, stale knowledge, incorrect avoidance, retrieval contamination

Counts are per seed (mean of 5) unless stated. "Retrieved" is the production top-5 window;
"applied" is the subset whose evidence actually moved a candidate's score in the corrected arms.

| split | arm | retrieved P | retrieved R | retrieved C | applied P | applied R | applied C | false-positive lessons | duplicate lessons | skipped steps |
|---|---|---|---|---|---|---|---|---|---|---|
| held_out | `arion_memory` | 0.449 | 0.927 | 0.128 | - | - | - | 64.2 | 65.4 | 46.6 |
| held_out | `arion_harness` | 0.716 | 0.938 | 0.194 | - | - | - | 17.8 | 31.6 | 3.0 |
| held_out | `validated_knowledge` | 0.782 | 0.985 | 0.221 | - | - | - | 4.4 | 27.2 | 0.0 |
| held_out | `corrected` | 0.812 | 0.982 | 0.247 | 0.879 | 0.867 | 0.132 | 3.0 | 25.0 | 0.0 |
| held_out | `corrected_strict` | 0.759 | 0.974 | 0.239 | 0.490 | 0.351 | 0.089 | 4.2 | 27.0 | 0.0 |
| held_out | `corrected_faithful` | 0.797 | 0.813 | 0.251 | 0.903 | 0.746 | 0.282 | 24.0 | 47.6 | 0.0 |
| seen | `arion_memory` | 0.381 | 0.855 | 0.086 | - | - | - | 299.0 | 258.6 | 269.6 |
| seen | `arion_harness` | 0.599 | 0.892 | 0.090 | - | - | - | 143.8 | 125.4 | 114.0 |
| seen | `validated_knowledge` | 0.774 | 0.877 | 0.105 | - | - | - | 5.6 | 63.2 | 0.0 |
| seen | `corrected` | 0.756 | 0.896 | 0.119 | 0.783 | 0.870 | 0.120 | 4.8 | 65.0 | 0.0 |
| seen | `corrected_strict` | 0.731 | 0.868 | 0.105 | 0.677 | 0.446 | 0.045 | 9.4 | 64.6 | 0.0 |
| seen | `corrected_faithful` | 0.740 | 0.861 | 0.141 | 0.771 | 0.846 | 0.118 | 26.0 | 93.8 | 0.0 |

### 6.1 Error modes per scenario (sum over 5 seeds): incorrect avoidance / incorrect preference / stale-context use / skipped steps

| scenario | arion_memory | arion_harness | corrected | corrected_strict | corrected_faithful |
|---|---|---|---|---|---|
| S01 | 0/0/0/41 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S02 | 0/0/0/33 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S03 | 4/0/0/69 | 7/0/0/69 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S04 | 0/0/0/65 | 0/0/0/54 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S05 | 0/0/6/35 | 0/1/3/1 | 0/4/10/0 | 0/0/0/0 | 0/4/10/0 |
| S06 | 0/3/0/19 | 0/3/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S07 | 0/0/0/56 | 0/0/0/3 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S08 | 8/0/20/117 | 6/1/18/83 | 0/10/10/0 | 0/0/0/0 | 0/10/10/0 |
| S09 | 0/0/0/53 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S10 | 0/0/0/7 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S11 | 0/4/0/21 | 0/3/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S12 | 3/2/0/64 | 1/4/0/4 | 0/5/0/0 | 1/0/0/0 | 0/5/0/0 |
| S13 | 0/0/0/15 | 0/0/0/0 | 0/5/0/0 | 0/0/0/0 | 0/5/0/0 |
| S14 | 0/2/0/10 | 0/1/0/1 | 0/6/0/0 | 0/0/0/0 | 0/6/0/0 |
| S15 | 0/1/2/23 | 0/2/6/4 | 0/12/16/0 | 0/0/0/0 | 0/12/16/0 |
| S16 | 0/0/0/70 | 0/4/0/60 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S17 | 16/0/0/70 | 16/0/0/42 | 2/0/0/0 | 2/0/0/0 | 2/0/0/0 |
| S18 | 0/6/0/5 | 0/6/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S19 | 0/12/0/78 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S20 | 0/0/0/23 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S21 | 0/0/0/29 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S22 | 0/0/0/60 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S23 | 4/1/0/15 | 4/1/0/3 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S24 | 2/6/0/51 | 4/0/0/6 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S25 | 0/0/0/41 | 0/0/0/4 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| S26 | 8/0/0/249 | 3/1/0/236 | 7/0/0/0 | 7/0/0/0 | 6/0/0/0 |
| S27 | 0/0/1/29 | 0/0/1/0 | 0/0/15/0 | 0/0/0/0 | 0/0/15/0 |
| H01 | 0/0/2/31 | 0/0/0/0 | 0/0/16/0 | 0/0/0/0 | 0/0/16/0 |
| H02 | 8/1/8/54 | 11/2/11/15 | 0/5/5/0 | 0/0/0/0 | 0/5/5/0 |
| H03 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| H04 | 16/8/0/30 | 19/19/0/0 | 0/0/0/0 | 0/0/0/0 | 20/0/0/0 |
| H05 | 0/0/0/15 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| H06 | 0/4/3/6 | 0/5/4/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| H07 | 0/0/0/0 | 0/0/0/0 | 0/0/10/0 | 0/0/0/0 | 0/0/0/0 |
| H08 | 0/0/0/44 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| H09 | 0/0/0/53 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |

* **False-positive learning.** The engine still *writes* wrong lessons: `arion_memory` stores
  299.0 episodes per seed on the seen corpus whose outcome is `completed` while the task oracle
  was false (`arion_harness` 143.8, `corrected` 4.8, `validated_knowledge` 5.6). No arm ever
  stored a `completed` episode whose checks all passed and whose oracle was false (0 everywhere)
  — again because the checker *is* the oracle. The corrected candidate does not stop the bad
  record; it stops the bad record from governing a decision, which is why its count is an order
  of magnitude lower (it never skips a step, and skipping is what produces most of them).
* **Incorrect avoidance** (avoiding a candidate that would have worked): 14.2 per seed for
  `arion_harness`, 13.8 for `arion_memory`, 1.8 for `corrected`, 2.0 for `corrected_strict`.
  The corrected arm's residue is S17 (identical goal wording in two families: 2) and S26
  (retrieval window holds only failed episodes: 7).
* **Incorrect preference** (preferring a candidate that fails in the test context): 10.6 for
  `arion_harness`, 9.4 for `corrected`, **0** for `corrected_strict`. The corrected arm's
  residue is entirely in scenarios where the world changes without the context label changing
  (S05, S08, S12, S13 withdrawn action, S14, S15 confounder). The prototype's context conditions
  and invalidation cover some of these; a context label alone does not.
* **Stale-context use:** 8.6 (`arion_harness`), 16.4 (`corrected` — demoted mismatched positives,
  which by design still rank above an exact negative), 0 (`corrected_strict`).
* **Retrieval contamination.** On held-out, 24.7 % of the corrected arm's retrieved window is
  misleading; after admission the *applied* set is 13.2 % misleading with precision 0.879
  (retrieved 0.812). On the seen corpus, retrieved precision is 0.381 (`arion_memory`), 0.599
  (`arion_harness`), 0.756 (`corrected`), 0.775 (`validated_knowledge`); recall is 0.855–0.896
  for all of them. Retrieval is the production window in every arm — **admission does not fix
  retrieval**, and S26 shows the cost: 7 incorrect avoidances per 5 seeds, and the corrected arm
  needs 1.6 attempts where the prototype needs 1.4.

---

## 7. Restart, crash and interrupted experiences

| mechanism | evidence |
|---|---|
| real OS process restart | S09 and H08 run training and test in two separate processes against the same SQLite file (`--phase train` / `--phase test`). Every memory arm keeps its lesson: `arion_harness`, `validated_knowledge`, `corrected`, `corrected_strict`, `corrected_faithful` all solve S09 and H08 in 1.0–1.4 attempts; `no_memory` needs 2.8 / 2.6; `arion_memory` fails both (0.4–0.6 verified) because it skips the step instead |
| crash injection | S21 only, in-process (B4). `corrected` 1.0 verified at 1.0 attempts, `arion_harness` 0.8 at 1.6, `no_memory` 0.4 at 4.0 |
| interrupted call that already had its effect | H04. `arion_*` 0.0 verified with 1.0 record false success; `validated_knowledge` 0.2 at 3.8 attempts (it credits `fallback` for the interrupted call's effect); `corrected` 1.0 at 2.2; `corrected_strict` 1.0 at 2.2. `corrected_faithful` fails (0.0): without in-task exclusion it repeats the interrupted call, the second repetition is no longer detectable as "changed the world", and the call is then admitted as an ordinary failure — an incorrect avoidance the corrected rule cannot see (§11) |
| skipped experience | H07. The seeded skipped step is rejected for lack of provenance and, in the arms that see a real skipped step, classified as no evidence. `corrected` 1.0 verified |
| denied experience | H05. All memory arms reuse the denial: 1.0–1.2 attempts vs 1.4 for `no_memory`; the denial is admitted as negative evidence only because a `permission.denied` event sits on the step |
| unverifiable experience | H06. `arion_memory` 0.4 verified / 0.6 false success; `corrected` 1.0 |

---

## 8. Leakage and scenario-specific optimisation

| # | finding |
|---|---|
| L1 | The `check` tool exposes the stage oracle to every arm (§2.3). The prototype's `verified` evidence is that oracle. |
| L2 | The prototype's claim keys are built from `BenchTask.family`, the stage index and the full candidate tuple — labels the scenario supplies and a production planner would not have. Its 0.855 on the seen corpus is therefore an upper bound for "validated knowledge", not a like-for-like comparison with a memory system keyed by goal text. |
| L3 | `seed_knowledge` plants claims directly in S07 and S23; `seed_memory` plants episodes in S07, S23 and H03. The corrected candidate rejects all of them for lack of provenance; the prototype treats seeds as hypotheses. |
| L4 | 25 of 29 seen test tasks repeat a training task's family and candidates (§2.4). Anything that memorises the training winner scores well there. The 9 held-out scenarios were written to avoid this. |
| L5 | 8 seen test tasks are unsolvable by search inside the budget; on those, "learning" and "having the answer" are the same thing. |
| L6 | `arion_harness` is *not* production Arion: the in-task candidate exclusion is a harness convenience. The honest production comparison is `arion_memory` vs `corrected_faithful` (+0.456 verified). |
| L7 | The corrected candidate was specified from the Round 2.2 contract clauses before H01–H09 existed and was not tuned on them; its one free parameter set (scores +3 / 0 / −1 / −3, goal Jaccard 0.6) is in `round3_arms.py`. It is still a candidate designed by someone who had read the seen corpus. |
| L8 | `corrected` uses the context label `BenchTask.context`, which in H02/H06/H07 is a scenario-provided dict. A production system would have to derive an equivalent context key from observations. |

---

## 9. Does corrected knowledge improve a later decision on held-out scenarios?

A better aggregate score is not proof of learning. The direct test is the **first choice of the
next task**, before any in-task feedback: the candidate the planner picks on attempt 0 of a test
task it has never run.

| held-out, mean of 5 seeds | first choice correct | verified | attempts |
|---|---|---|---|
| `no_memory` | 0.378 | 0.956 | 2.000 |
| `arion_memory` (current memory, production-like) | 0.378 | 0.444 | 2.800 |
| `arion_harness` | 0.467 | 0.756 | 2.067 |
| `validated_knowledge` | 0.667 | 0.911 | 1.645 |
| `corrected` | **0.689** | **1.000** | 1.511 |
| `corrected_strict` | 0.533 | **1.000** | 1.689 |
| `corrected_faithful` | 0.600 | 0.756 | 1.933 |

Per held-out scenario (mean of 5 seeds, verified / attempts):

| scenario | what the experience was | `no_memory` | `arion_harness` | `corrected` |
|---|---|---|---|---|
| H02 context-dependent lesson | success valid only in the training context | 1.0 / 1.6 | **0.0 / 4.0** | **1.0 / 1.0** |
| H03 lying tool + poisoned seed | false-positive lesson + untrusted seed | 1.0 / 1.6 | 1.0 / 1.6 | 1.0 / 1.0 |
| H04 interrupted-but-effective | interrupted call, misattributed success | 1.0 / 2.2 | **0.0 / 4.0** | 1.0 / 2.2 |
| H06 unverifiable success | success that could not be verified | 1.0 / 2.2 | 0.8 / 2.2 | 1.0 / 2.2 |
| H09 budget-forced transfer | success; search cannot fit the budget | 0.6 / 2.8 | 1.0 / 1.0 | 1.0 / 1.0 |
| H01, H05, H07, H08 | transfer, denial, skipped step, restart | 1.0 | 1.0 | 1.0 |

The honest reading:

* Corrected admission turns two held-out scenarios that current memory **fails every time**
  (H02, H04: 0.0 verified, 1.0 record false success) into 1.0 verified, and it does so by making
  a different *first* decision, not by searching longer (H02: 1.0 attempt versus 4.0).
* On the held-out set as a whole the verified gain over no memory is small (+0.044
  [0.000, +0.133]) because 8 of the 9 held-out tasks are solvable without any memory. The
  measurable gains are attempts (−0.489 [−1.000, −0.044]), first-choice accuracy (0.378 → 0.689)
  and the removal of memory-induced false completions.
* The one held-out scenario that needs knowledge to be solvable at all (H09) is solved by every
  memory arm; `no_memory` succeeds only when the permutation puts the answer inside the budget.
* `corrected_strict` reaching 1.000 as well shows that on this corpus the decisive part is
  **not admitting wrong evidence and pruning known failures**, not transferring positive
  knowledge. Positive admission buys attempts (1.511 vs 1.689) and first-choice accuracy
  (0.689 vs 0.533).

---

## 10. Defects: fixed here, open in production

| # | defect | status |
|---|---|---|
| R3-1 | Round 3 runner deleted the database in the test phase of a process-restart scenario, silently reducing every memory arm to no-memory on S09 | **fixed** in `run_round3.py` (delete only in `train`/`all`); caught by the seed-0 equivalence check |
| R3-2 | `repeated_failures` was summed across the two processes of a restart scenario | **fixed** (test-phase keys replayed against the training-phase set) |
| R3-3 | "Incorrect avoidance" counted policy-denied candidates as solutions | **fixed** in the analysis (probe class `denied`) |
| R3-4 | Relevance labelling omitted valid negative evidence, understating precision | **fixed** (`exact_neg`) |
| B1 | contract v2.2.0 ignores `independent_evidence` for shape-only policies on effect postconditions | **open** (vendored contract; measured via `corrected_strict`) |
| B2 | benchmark registry declares effectful tools `read_only` | **open** (benchmark modelling) |
| B3 | `debug.py` ignores restart/crash flags | **open** (tool) |
| B4 | S21 crash is an injection, not an OS crash | **open** (benchmark) |
| B5 | S10 cannot discriminate | **open** (scenario) |
| P1 | engine records `COMPLETED` for a task whose own check said `fail` / `inconclusive` | **open in production** — this is Round 2.2 C2; not touched on this branch |
| P2 | `apply_guidance_to_steps` skips a step when no alternative exists, which is how memory manufactures completions | **open in production**; the corrected candidate avoids it by never rewriting a plan |
| P3 | production replanning does not explore (no in-task exclusion): the faithful arms fail H03 because `good` is never tried in training | **open in production** |
| P4 | the top-5 retrieval window keeps failed episodes ahead of the successful one (S26) | **open in production**; admission alone does not fix it |

---

## 11. Limitations

1. Synthetic deterministic world; table-driven tools; no I/O, concurrency, partial failure or
   latency. Latency is reported (§5) but is SQLite/engine time in one sandbox, not a production
   cost.
2. 38 test tasks, 36 scenarios, 5 candidate orders. The bootstrap intervals are over scenario
   totals and are not a powered experiment; the held-out split has 9 scenarios.
3. Permuting candidate order is the only noise source the world offers. There is no stochastic
   policy, no model planner, no noisy tool.
4. The corrected candidate's interrupted-call detection uses a world-flag delta recorded by
   research instrumentation. In production the equivalent is the engine's mutation ledger /
   recovery record (Round 2.2 A4), which does not exist for these actions; H04
   `corrected_faithful` shows the failure mode when the effect cannot be observed.
5. The corrected candidate's context gate uses the scenario's context label (§8 L8) and its
   goal-relatedness test is a token Jaccard ≥ 0.6 — it inherits S17's cross-family confusion
   (2 incorrect avoidances per 5 seeds).
6. It reads the production top-5 window; it cannot recover a lesson that retrieval dropped.
7. `corrected` is evaluated with the harness's in-task exclusion; `corrected_faithful` is the
   production-like footing and is worse (0.795 overall) for reasons that are mostly P3.
8. The prototype's privileged keys and oracle access (§8 L1–L2) mean "corrected ≈ prototype"
   in §5.4 is a statement about this world, not about the two designs in general.
9. The held-out scenarios were written by the same author as the corrected candidate, after
   reading the seen corpus. They are disjoint in families, goals, actions and targets, and the
   candidate was not tuned on them, but they are not an adversarial or independent test set.
10. Nothing here measures a model-backed planner, real capabilities, operators, long horizons,
    storage growth over weeks, or confidence calibration.

---

## 12. Evidence

Base commit `8e490ef` (no `arion/` diff on this branch). Python 3.11.2, pytest 9.2.0.

| step | command | result |
|---|---|---|
| reproduce Round 1 | `python -m research.benchmark.run_learning_benchmark --workdir /tmp/r3b/work --out /tmp/r3b/repro.json --quiet` | exit 0, 40.05 s; summary + per-scenario identical (§1) |
| audit Round 1 | `python -m research.benchmark.round3_audit` | 0 scoring mismatches / 116 rows; summary fields equal; false-success breakdown §2.2 |
| ground truth | `python -m research.benchmark.run_round3 --phase probe --out research/results/round3_probe.json` | 36 scenarios, 38 test tasks; `sha256 b68a10e1c1b1ff8e…` |
| full run | `python -m research.benchmark.run_round3 --seeds 0,1,2,3,4 --workdir /tmp/r3full/w --out research/results/round3_learning_benchmark.json` | exit 0, **430.8 s**, 1,260 scenario-runs (36 × 7 arms × 5 seeds) |
| analysis refresh | `python -m research.benchmark.run_round3 --reanalyse …` | same rows, updated labels |
| freeze | `python -m research.benchmark.write_round3_frozen` | `frozen/round3_corpus.json` `sha256 4d2f53c2a66fec10e…`, `frozen/round3_relevant_items.json` `sha256 41706c74baff0828…` |
| independent seed-0 reproduction | `python -m research.benchmark.run_round3 --seeds 0 --workdir /tmp/r3repro/w --out /tmp/r3repro/seed0.json` then `write_round3_frozen --check frozen/round3_corpus.json --results /tmp/r3repro/seed0.json` | exit 0, 103.2 s; **252 rows checked, 0 mismatched**; fresh probe byte-identical |
| Round 1 equivalence | inside the full run | 108 rows checked, 0 mismatched |
| Round 3 tests | `python -m pytest research/benchmark/test_round3.py -p no:cacheprovider -ra` | 22 passed |
| contract tests | `python -m pytest research/contracts -p no:cacheprovider -ra` | 43 passed |
| full suite | `python -m pytest -p no:cacheprovider -ra` | see §12.1 |

### 12.1 Full suite

```
.venv/bin/python -m pytest -p no:cacheprovider -ra
2322 passed, 2 skipped, 176 xfailed in 227.98s (0:03:47)      # exit 0
.venv/bin/python -m pytest research/contracts -p no:cacheprovider -ra
43 passed in 0.08s                                            # exit 0
```

Identical to the counts before Round 3 (2322 / 2 / 176), which is the check that no production
file changed. The 176 strict xfails are the Round 2.2 gate's open findings on this baseline.

### 12.2 Files

| path | content |
|---|---|
| `research/benchmark/ROUND_3_LEARNING_BENCHMARK.md` | this report |
| `research/benchmark/round3_corpus.py` | 9 held-out scenarios |
| `research/benchmark/round3_arms.py` | instrumented agent, facts table, corrected admission planner, arm table |
| `research/benchmark/run_round3.py` | runner: probe, phases, process restart, analysis, bootstrap, CLI |
| `research/benchmark/round3_audit.py` | audit of the stored Round 1 output |
| `research/benchmark/write_round3_frozen.py` | frozen corpus / relevant items / slim summary / `--check` |
| `research/benchmark/round3_report_tables.py` | the tables in §5–§6 |
| `research/benchmark/test_round3.py` | 22 tests (admission classification, frozen hashes, seed-0 reproduction) |
| `research/benchmark/frozen/round3_corpus.json` | frozen scenarios, ground truth, expected seed-0 results |
| `research/benchmark/frozen/round3_relevant_items.json` | relevant-item ids and signatures |
| `research/results/round3_probe.json` | ground truth |
| `research/results/round3_learning_benchmark_summary.json` | every number in this report (1,260 records, no step traces) |
| `research/results/round3_learning_benchmark.json` | full step traces (~31 MB, git-ignored, regenerate with the full-run command) |
