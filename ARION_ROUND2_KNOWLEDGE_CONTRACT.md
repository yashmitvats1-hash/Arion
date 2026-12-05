# ARION — Round 2.1: benchmark reconciliation and a shared validated-knowledge / memory-promotion contract

**Agent 2 (`arena/01f52669-arion`).** Status: **proposal + measured evidence.**
No file under `arion/` was changed on this branch. Nothing was merged, pushed
or opened as a pull request. No new ADR number was introduced. PR #30 (agent 6)
is open and untouched.

> **Round 2.2 supersedes the contract sections of this document.** The single
> completion contract, the single memory-promotion contract, the fifteen
> required regression cases (twenty case ids) and the strict-xfail gate are in
> [`ARION_ROUND2_2_OUTCOME_AND_PROMOTION_CONTRACT.md`](ARION_ROUND2_2_OUTCOME_AND_PROMOTION_CONTRACT.md).
> The measurements in §2 and §6 stay as the Round-2.1 record.

---

## 0. What this document answers

Agent 2's special assignment for this round is to **reconcile the benchmark
results** and **propose one shared validated-knowledge and memory-promotion
contract** together with agents 3, 4 and 5. This document also answers, from
measurement, the round's general requirements:

| Requirement | Where |
|---|---|
| Seven canonical outcome states | §3 |
| Authoritative goal-completion predicate | §4 |
| Memory-promotion predicate (validated knowledge) | §5 |
| Twelve cases through the real engine, memory on/off, restart, next plan | §6 |
| Permanent regression tests for every confirmed defect | §6.5, `tests/test_round2_outcome_contract.py` |
| Before/after evidence | §2, §6, Appendices A–B |
| Code locations | §3.2, §5, §7 |
| Interface conflicts | §7 |
| Integration sequence | §8 |
| Unverified assumptions | §9 |

It is **not** an implementation and it does not decide the questions that
belong to the central round; §7 lists them as decisions D1–D8 with the
evidence for each position.

---

## 1. What moved since the round-1 review

Fetched twice on 2026-12-04 (second fetch after the measurements below; no head
moved in between).

| Ref | Head | PR | What changed since round 1 |
|---|---|---|---|
| `main` | `8e490ef` | — | unchanged |
| `arena/851b650e-arion` | `5c77a23` | **#30 (open, not draft)** | `30f0dee` changes production memory code; `5c77a23` docs |
| `arena/9ec54f5d-arion` | `8bdff5f` | #29 | unchanged |
| `arena/39a8d010-arion` | `32c945d` | #28 | `89bfecf → 32c945d` (report update) |
| `arena/774aeba4-arion` | `6e56856` | — | unchanged |
| `arena/b976ac2b-arion` | `198f356` | — | unchanged |
| `arena/6e25153b-arion` | `b86f960` | — | **new branch** (agent 12): unwired `arion/collaboration/`, 10 E2E gate tests |
| `arena/b359d664-arion` | `e7b78bb` | — | `c68132e → e7b78bb`: agent 3 review + evidence (docs only) |
| `arena/8f47cc1a-arion` | `7c3bce9` | #25 | unchanged; carries `ADR-064-in-doubt-mutation-fencing.md` |
| `arena/54b03334-arion` | `563f7f4` | #27 | unchanged; carries the same in-doubt ADR |
| `arena/82c68d7f-arion` | `1bbad35` | #21 | unchanged |
| `project/2026-10-31-charter-roadmap` | `9909988` | #16 (draft) | unchanged |

Two round-1 statements are now stale and must not be reused:

* "`851b650e` closes only the goal-level half of F03" — it now also changes
  `arion/memory/{guidance,lifecycle,models,reflector}.py`, `arion/cognition/deriver.py`
  and both production planners.
* Every gate and benchmark number for `851b650e` (measured at `9589780`).

Everything below was re-measured at the heads in the table.

---

## 2. Benchmark reconciliation

### 2.1 Inventory: what each number is

| # | Number | Source | Kind | Status in this round |
|---|---|---|---|---|
| B-1 | Learning benchmark: 27 scenarios × 4 arms | this branch, `research/benchmark/` | **measured** | re-run on 8 refs (§2.2) |
| B-2 | Retrieval recall of 20 relevant episodes: 5/20, 5/20, 1/20, 0/20, 0/20 at N = 50/200/1k/5k/20k (ceiling 5/20) | agent 3, design doc §12.1 and Appendix A.2 | **measured** | **reproduced exactly** on baseline and `851b650e` (§2.4) |
| B-3 | Retrieval latency 1.25–1.32 ms p50 (flat N=100→20,000); inline learning tax ≈ 5 ms p50; `consolidate()` 3.3 / 9.0 / 73.5 / 144 ms at C = 0 / 1k / 10k / 50k | agent 3, Appendix A.1 | measured by agent 3 | not re-run |
| B-4 | ≈ 630 B per episode; 647 KB at 1k episodes; 6.3 MB at 10k episodes + 5k reflections | agent 4, `07-storage-evaluation.md` | measured by agent 4 | not re-run |
| B-5 | Suites B1–B10 and every v2 threshold (Δsuccess ≥ +10 pp on learnable classes, guidance harm ≤ 2 %, no regression < −1 pp, recurrence(on) ≤ 50 % of recurrence(off), contamination leakage = 0, degradation@5 % ≤ 5 pp, quarantine efficacy ≥ 99 %) | agent 4, `08-benchmarks.md` | **design targets** | none measured; no implementation exists |
| B-6 | 30 benchmarks × 6 architectures = 180 deterministic runs; `arion_bounded` 29/30 (96.7 %), `single_agent` 10/30, `ensemble_voting` 10/30 at 3.61× tokens, 0 safety violations, 100 % misinformation detection | agent 12, `scripts/run_agent12_benchmarks.py` | **deterministic simulation of an unwired reference package** | **reproduced exactly** (§2.5) |
| B-7 | Gate results: 8 gates × 8 refs | this branch | **measured** | this round (Appendix A) |
| B-8 | Full-suite test counts | agent 9, agent 11, this branch | measured | reconciled (§2.6) |

### 2.2 Learning benchmark on eight refs

`research/results/false_success_matrix.json` (27 scenarios; verified success,
false success, mean attempts, skipped steps; `false_success` = the durable task
record says COMPLETED and the oracle says the goal was not achieved).

| Ref | `arion` | `arion_faithful` | `baseline` | `proposed` |
|---|---|---|---|---|
| `8e490ef` (main) | 0.517 / 0.138 / 2.72 / 97 | 0.069 / 0.862 / 3.79 / 413 | 0.586 / 0 / 2.86 / 0 | 0.862 / 0.035 / 1.52 / 0 |
| `851b650e` @ `5c77a23` | **0.483 / 0.172 / 2.79 / 61** | **0.103 / 0.862 / 3.62 / 361** | 0.586 / 0 / 2.86 / 0 | 0.862 / 0.035 / 1.52 / 0 |
| `8f47cc1a`, `54b03334`, `9ec54f5d`, `774aeba4`, `b976ac2b`, `6e25153b` | identical to main | identical | identical | identical |

Only `851b650e` differs, and it differs in the **wrong direction**: verified
success −3.4 pp, false success +3.4 pp. The per-scenario diff is four
scenarios (`research/results/arion_arm_fix_comparison.json`):

| Scenario | main | `851b650e` | Reading |
|---|---|---|---|
| S03 | 0 / 1 / 4 / 15 | 0 / 1 / 4 / 13 | unchanged outcome, fewer skips |
| S04 | 1 / 0 / 3 / 12 | 1 / 0 / 3 / 8 | unchanged outcome |
| S16 | 0 / **0** / 4 / 12 | 0 / **1** / 4 / 7 | **new false success** |
| S26 | **1** / 0 / 2 / 48 | **0** / 0 / 4 / 23 | **lost verified success** |

### 2.3 Why the agent-6 memory patch made the headline number worse

Both changes were traced to the episode database of a single-scenario re-run
(`--scenarios S16|S26`, real engine, real SQLite).

**S16 — a new false success.** The goal names three failing candidates; the
correct behaviour is a bounded, honest failure.

* On main, the final attempt **executed** `bad1`, which failed, and the task was
  recorded FAILED. It executed because the planning context contained a bogus
  `prefer (bench.tool, bad1, T)` minted by a *completed-with-skip* episode
  (`[('bad1','skipped'), ('check','succeeded')]`). In
  `apply_guidance_to_steps` a `prefer` for the same capability+action takes
  strategy 1 (resource substitution — here to the same resource), so the step
  is not skipped.
* On `851b650e` that bogus `prefer` is gone — agent 6's memory fix works. The
  context now carries `avoid` only, the step is **skipped**, the trailing
  `check` step succeeds, and `engine.py:2994-3010` ("every step handled →
  terminal COMPLETED") records the task COMPLETED. The benchmark counts a false
  success.

The memory fix removed an accidental mask. The defect is the durable record,
not the memory layer.

**S26 — a lost verified success.** The scenario is built so that failures crowd
the single genuine success out of the 5-episode retrieval budget.

* On main: 48 completed-with-skip episodes (importance 0.5), 3 true successes,
  4 failures. The final window contained `prefer` guidance and the agent chose
  the correct action.
* On `851b650e`: the same 48 episodes are reclassified `failed`
  (importance 0.7). `retrieval.py:84-93` adds +1.5 to every `failed` episode
  and +0.5 × importance, so 39 failed episodes outrank the 6 true successes
  (0.5, +0). The final window held five failed episodes, guidance categories
  `['avoid']`, and the agent chose a wrong action and failed.

So the reclassification is right in direction and wrong in side effect: it
converts non-execution episodes into high-salience failures that evict verified
successes. §5.6 turns this into a contract rule.

**What this does not say.** It does not say the memory patch should be reverted.
It says (a) the patch cannot fix the record defect, (b) it needs a retrieval
policy that keeps verified successes reachable, and (c) its benchmark effect
was unmeasured until this round — agent 6's report quotes no learning-benchmark
number.

### 2.4 Agent 3's recall measurement — reproduced

`research/integration/run_agent3_recall_repro.py` extracts agent 3's own
Appendix A.2 harness verbatim from
`docs/research/agent3-continuous-learning-engine.md` on `b359d664` and runs it
against each ref (`research/results/agent3_recall_reproduction.txt`):

| N | 50 | 200 | 1,000 | 5,000 | 20,000 |
|---|---|---|---|---|---|
| hits / 20 (main) | 5 | 5 | 1 | 0 | 0 |
| hits / 20 (`851b650e`) | 5 | 5 | 1 | 0 | 0 |
| in candidate window / 20 (both) | 20 | 5 | 1 | 0 | 0 |

Belief growth through the per-episode derive path is identical on both refs:
N + 2 rows (one procedural belief per episode, two semantic beliefs because the
harness uses one resource). Agent 3's figures are confirmed; the patch does not
change them.

### 2.5 Agent 12's collaboration benchmark — reproduced, and what it is

Run on an extraction of `6e25153b`: 180/180 deterministic runs,
`single_agent` 10/30, `supervisor_worker` 9/30, `peer_review` 12/30,
`specialist_router` 13/30, `ensemble_voting` 10/30 (2,433.7 vs 673.5 mean
tokens = 3.61×), `arion_bounded` 29/30 with 0 safety violations and 100 %
misinformation detection. Exact match with agent 12's report.

These numbers describe `arion/collaboration/`, a standalone reference package
that `bootstrap.build_engine()` does not wire. "96.7 % verified success" and
the engine's 13.8 % false-success rate are measurements of two different
systems and must never be quoted side by side.

### 2.6 Test-count reconciliation

| Tree | Count | Source |
|---|---|---|
| `main` @ `8e490ef` | 2053 passed, 2 skipped | this branch (round 1) and agent 9 §6.2 — identical |
| this branch (round 1) | 2057 passed, 2 skipped, 12 xfailed | round 1 |
| this branch (round 2.1) | 2058 passed, 2 skipped, 20 xfailed (2080 collected), exit 0 | this round; +9 = the new round-2 gate |
| `851b650e` @ `9589780` | 2574 passed, 3 skipped | round 1; **stale** |
| `851b650e` @ `5c77a23` | 2602 passed, 3 skipped (2605 collected), exit 0 | this round, on an extraction; +28 tests = agent 6's invariant file |
| `9ec54f5d` @ `8bdff5f` | 2192 passed, 2 skipped | round 1 |

Agent 9's §6.2a explains the only systematic discrepancy in the round: another
report's counts are lower by exactly 5 because it runs
`pytest tests -q --ignore=tests/smoke`. The two efforts agree test for test.

### 2.7 What the learning benchmark cannot see

* `research/benchmark/agents.py` builds the engine with `goal_manager=None`, so
  the goal-level half of F03 (`cognition/progress.py` Rule 8/9b on `851b650e`)
  is invisible to it.
* `BenchPlanner.plan` calls `apply_guidance_to_steps` **without**
  `goal_description`, so the goal-named guard added on `851b650e` is not
  exercised (see D4).
* `false_success` reads the durable task status only; it cannot see an episode
  or a belief.

### 2.8 Reconciliation conclusions

1. "arion 0.517 / 0.138" (round 1) and "0.483 / 0.172" (now, `851b650e`) are
   both correct; the branch moved and the number got worse.
2. Agent 6's "28/28 invariant tests green" and my gates on the same branch
   (14/16 and 3/9) are not in conflict: they assert different invariants. The
   two record invariants and six contract invariants are still red (§6).
3. Agent 11's "COMPLETED-with-skips is the designed terminal contract" and
   agent 3's clause C1 / my record invariants are a genuine unresolved decision
   (D1), not a measurement error.
4. Agent 4's "unverifiable steps are recorded faithfully" (`episode.outcome ==
   "completed"` plus the marker) and agent 6's reclassification to `failed`
   disagree on one assertion; the marker itself survives (D3).
5. Agent 4's "M5 recall ≥ 0.9 at N = 20k" is a target; the measured value is 0
   (agent 3, reproduced here).
6. Nothing in the round measures "corrected knowledge improves future
   decisions". S26 is the closest available proxy and it moved the wrong way.

---

## 3. Canonical execution outcome vocabulary

### 3.1 The seven states

A step ends in exactly one canonical state. The state is a property of the
**step**, derived from evidence, never from a summary.

| State | Definition | Evidence required |
|---|---|---|
| **SUCCEEDED** | The capability ran and an applicable verification policy established the intended outcome from evidence bound to the declared parameters. | policy id, the evidence examined, and for a mutation a proof or independent read-back |
| **SKIPPED** | Deliberately not executed (memory guidance or planner). Proves nothing about the resource. | the guidance item and its provenance |
| **DENIED** | An authorization decision (policy DENY or approval DENIED) prevented execution. A fact about the policy at that moment, not about the resource. | decision outcome, scope, resource fingerprint, actor |
| **FAILED** | The capability ran and failed, or verification failed. | error category, attempt count |
| **UNVERIFIABLE** | The capability ran and reported success, but no evidence establishes that the intended outcome occurred. | what was checked and why it is insufficient |
| **IN_DOUBT** | A non-idempotent operation was started and its terminal state is unknown. Neither safely completed nor safe to repeat. | durable recovery record id |
| **NOT_RUN** | Planned, never dispatched (task interrupted, awaiting approval, superseded, or an earlier step ended the task). | why it was not dispatched |

### 3.2 Where each state lives today (baseline `8e490ef`)

| State | Today | Location | Gap |
|---|---|---|---|
| SUCCEEDED | `StepStatus.SUCCEEDED` after `_verify` returns `True` | `engine.py:4937-4938`, `_verify` `engine.py:5070-5128` | `_verify` checks shape (`non_empty`, `schema_keys`) or the executor's self-reported sizes (`write_verified`, `append_verified`). ADR-060 §1.3 already says "shape, not outcome". |
| SKIPPED | `StepStatus.SKIPPED`, set by the guidance transform, never dispatched | `state/models.py:84`, `memory/guidance.py:462` | no required/optional distinction |
| DENIED | `StepStatus.FAILED` + `permission.denied` / `approval.denied` events | `engine.py:1342`, `4378-4389`, `4485-4494`, `2597-2611`; episode `denied` at `memory/lifecycle.py:37` | the step record cannot tell DENIED from FAILED; the deriver cannot either (`cognition/deriver.py:71-77`) |
| FAILED | `StepStatus.FAILED` | `engine.py:4996-5033` | failure category is `execution` for every cause (`memory/lifecycle.py:192-199`) |
| UNVERIFIABLE | **not representable** | `resolve_verification_policy` (`capabilities/registry.py:405-`) always yields a policy for a read-only step; `_normalize_step_verification` (`engine.py:5000-5068`) applies it; `_verify` returns a bool | the episode field exists (`memory/lifecycle.py:110-116`) but agent 6's own docstring on `851b650e` (`lifecycle.py:31-36`) states "The engine never produces these". Measured: case C07. |
| IN_DOUBT | `StepStatus.FAILED` + `mutation.requires_recovery` + durable recovery record + goal fence | `engine.py:5017-5033`, `_record_recovery_required` `413-541`, `_fence_task_on_open_recovery` `369-411` | behaviour is correct (C08: never retried, next attempt fenced); the episode calls it an ordinary `execution` failure and the deriver mints a permission belief |
| NOT_RUN | `StepStatus.PENDING` inside a terminal task, or rewritten to FAILED by fence paths | `engine.py:393-396`, `2187-2190`, `2313-2316`, `2896-2899` | no canonical state; the episode has no NOT_RUN list. Measured: case C09. |

### 3.3 Required and optional steps

`PlanStep` (`state/models.py:96-118`) has no requirement flag, so "a skipped
required step is not success" cannot be expressed today.

**Proposal.** An additive `required: bool = True` on `PlanStep`, persisted in
`to_dict`/`from_dict`, defaulting to `True` for stored rows (unknown = required,
fail closed). A planner may declare a step optional; nothing else may.

### 3.4 Task outcome

```
task_outcome(task) =
  SUCCEEDED   iff every required step is SUCCEEDED and no step is IN_DOUBT
  IN_DOUBT    if any step is IN_DOUBT (until an explicit recovery transition)
  DENIED      if a required step is DENIED and none FAILED
  FAILED      if a required step FAILED
  PARTIAL     otherwise (some required step SKIPPED, NOT_RUN or UNVERIFIABLE)
```

**Representation.** Keep `TaskStatus` as the transport — it is fenced by 27
`TaskStatus.COMPLETED` sites in 6 files, 54 `TaskStatus.FAILED` sites and 19
`TASK_TERMINAL_STATUSES` sites — and add one authoritative, persisted
`task.outcome` record computed by a single pure function at every terminal
write. `TaskStatus.COMPLETED` is written **only** when the canonical outcome is
SUCCEEDED; every other canonical outcome is transported as `FAILED` with the
typed `outcome` distinguishing PARTIAL / DENIED / IN_DOUBT / FAILED. This keeps
"a task always reaches a terminal state" (ADR-016 directive #2) and removes the
false success.

**Cost.** Five existing assertions pin the old meaning: four in
`tests/test_step_skipped.py` (`test_all_steps_skipped_completes_with_audit`,
`test_partially_skipped_executes_rest`, `test_skipped_step_satisfies_dependencies`,
`test_restart_resume_skipped_not_reexecuted`) and one in
`tests/test_replanning.py`. Changing them is a shared-test change and therefore
decision D1, not something this branch does.

### 3.5 Episode outcome follows the task

The episode's `outcome` must be **copied** from the task's canonical outcome by
one function. Today it is re-derived in `memory/lifecycle.py:26-43` from
`task.status` plus events, which is exactly how the split brain arose (task
COMPLETED, episode `failed` on `851b650e`). Re-deriving in two places is what
lets the two disagree.

---

## 4. Goal-completion predicate

```
goal_completed(G)  iff  for the latest plan version v of G, with T(v) the
                    authoritative durable task set that executed v:

  (1) every REQUIRED step index of plan v has canonical state SUCCEEDED in T(v);
  (2) no step in T(v) is IN_DOUBT and G has no open recovery record;
  (3) no required step of plan v is FAILED or DENIED in T(v);
  (4) every SUCCEEDED required step carries evidence: the applied verification
      policy, what it examined, and for a mutation a proof bound to the declared
      parameters or an independent read-back;
  (5) optional steps may be SKIPPED, NOT_RUN or UNVERIFIABLE; each is recorded
      with its reason.
```

Otherwise the goal is **not** completed and is reported as PARTIAL, BLOCKED
(required work SKIPPED / NOT_RUN / UNVERIFIABLE), DENIED, FAILED or IN_DOUBT.

The predicate must never read, alone or in combination:

* a model summary or a reflector's prose;
* a capability's own success flag (`result["ok"]`, `moved: True`);
* a non-empty result;
* the count of "handled" steps (`progress.py:272` on the baseline unions
  succeeded and skipped; `851b650e` already changed Rule 8 to require
  `latest_succeeded`);
* `TaskStatus.COMPLETED` by itself;
* the absence of PENDING steps (`engine.py:2994-3010`).

**Partial completion** is a first-class result: "3 of 4 required steps
succeeded; step 2 was skipped by memory guidance" is reported with the missing
steps, never as completion.

**Recovery.** An open recovery record keeps the goal IN_DOUBT. The engine
already fences it (`engine.py:369-411`); the predicate must read the same
record, not a flag on the task.

---

## 5. Memory-promotion predicate (validated knowledge)

### 5.1 Knowledge kinds and their only admissible evidence

| Knowledge | Admissible evidence | Never from |
|---|---|---|
| `prefer(X, R)` — "this step works on this resource" | a step with canonical state SUCCEEDED, required, with recorded evidence | SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT, NOT_RUN |
| `avoid(X, R)` — "this step fails on this resource" | a step with canonical state FAILED (executed-and-failed or verification-failed) | SKIPPED, NOT_RUN, UNVERIFIABLE, IN_DOUBT, DENIED |
| `not_permitted(X, R)` | a genuine authorization decision DENY (policy or approval) for that exact step and resource | any execution outcome |
| `permitted(X, R)` | a genuine ALLOW decision for that exact step and resource; advisory only, never a substitute for live authorization | any execution outcome |
| `achievable(G)` | the goal-completion predicate of §4 | episode outcome labels |
| lesson / reflection prose | always, but it may not steer resource choice | — |

### 5.2 Rules

* **P1** No positive guidance from FAILED, SKIPPED, DENIED, UNVERIFIABLE,
  IN_DOUBT or NOT_RUN work.
* **P2** No negative guidance about a resource from work that never ran or was
  never established. A skip proves nothing.
* **P3** Permission beliefs come only from authorization decisions. Today
  `cognition/deriver.py:71-77` turns **every** `avoid` into "not permitted by
  current policy" — measured in 9 of 12 cases (§6.3) and still present on
  `851b650e`.
* **P4** Every promoted item carries provenance: task id, episode id, step
  index, canonical state, verification policy and evidence digest, and the
  authorization decision id where one exists. No provenance, no promotion.
* **P5** Confidence is a function of evidence, not of a label. Today a single
  success yields reflection confidence `high` (`memory/reflector.py:67-71`) and
  a numeric belief confidence of 0.675 (`deriver.py:44-46`: 0.9 × (0.5 + 0.5 ×
  0.5)); a single denial yields 0.742. Proposal: one verified observation caps
  at `medium`; `high` needs two independent verified observations with no
  unresolved contradiction; an unresolved contradiction forces `low` and a
  flag. A denial is `high` **about the policy** and must carry the policy
  fingerprint, because a policy can change (C12: a live denial overrode a stale
  `prefer`).
* **P6** Contradiction handling: a new observation that contradicts a promoted
  item must demote or retract it and record the contradiction. Today
  `deriver.py:105-113` deduplicates by statement and keeps the highest
  confidence, so "achievable" and "not permitted" for the same target coexist
  (C11).
* **P7** Correction: retraction keeps the audit trail, names the retracting
  evidence, and is replayable. Agent 4's `mem_corrections` /
  `CorrectionService` is the candidate implementation; agent 3's review already
  requires a migration of already-written false beliefs.
* **P8** An episode whose only non-success steps are SKIPPED / NOT_RUN /
  UNVERIFIABLE yields no resource knowledge at all. It may yield the lesson
  "the plan was not achieved".
* **P9** An IN_DOUBT episode yields no resource knowledge and a mandatory
  recovery advisory. The resource may be fine; the operation is unknown.
* **P10** Authorization integrity: memory never authorizes, and no promoted
  item bypasses approval. A denial is not an error to retry; a failure is not a
  denial. Measured intact (C12, both refs).
* **P11** Retrieval budget: a promoted item that cannot be retrieved is not
  knowledge. See §5.6.

### 5.3 Mixed episodes: step evidence and goal claims are different things

An episode with one SUCCEEDED step and one SKIPPED step contains a real
observation (the succeeded step) and a goal that was not achieved. The two
current positions are:

* agent 11: episode `completed`; `prefer` names the succeeded resource only;
* agent 6: episode `failed`; a non-execution-only episode yields no guidance at
  all.

**Proposed reconciliation.** Split the two claims:

* *step-level* — a SUCCEEDED required step may yield `prefer` for its own
  (capability, action, resource), with the step index in its provenance;
* *goal-level* — `achievable(G)`, the episode outcome and the strategy-outcome
  row require the goal-completion predicate.

This keeps agent 6's correction at the goal level, keeps agent 11's honest
step-level learning, and removes the only reason the two gates disagree. It is
decision D2.

### 5.4 What the promotion predicate changes in code

| Rule | Location today | Change |
|---|---|---|
| P1, P2, P8 | `memory/guidance.py:181-265` (`build_guidance_for_episode`) | read canonical step states instead of the episode outcome label |
| P3 | `cognition/deriver.py:71-77` | `avoid` from FAILED → "fails (category)"; only a DENIED episode may say "not permitted" |
| P4 | `memory/guidance.py:53-85`, `cognition/deriver.py:36-41` | add task id, step index, canonical state, evidence digest |
| P5 | `memory/reflector.py:67-71`, `cognition/deriver.py:44-46` | evidence-count based confidence |
| P6, P7 | `cognition/deriver.py:105-113` | contradiction record + retraction path |
| P9 | `memory/lifecycle.py:26-43`, `192-199` | typed in-doubt category; no resource knowledge |
| P11 | `memory/retrieval.py:76-93`, `memory/models.py:185` | see §5.6 |

### 5.5 Migration of what is already written

Episodes written before the contract may carry false beliefs. In the main-branch
benchmark run the `arion` arm executed 97 skipped steps; in S26 alone 48
completed-with-skip episodes produced 48 `prefer` entries, 48 "achievable"
beliefs and 48 "Goal X is achievable" lessons for work that never ran.

A migration must (1) recompute each episode's canonical outcome from its durable
task and events, (2) retract guidance, beliefs and lessons whose provenance
episode is no longer a success, (3) keep the audit trail. It cannot recover
evidence that was never recorded: an episode whose only support is a shape check
must be demoted to `unverified` and its positive knowledge retracted, not
re-derived.

### 5.6 Retrieval must not let non-execution episodes evict successes

`ContextBudget.max_episodes = 5` (`memory/models.py:185`) and the ranking in
`memory/retrieval.py:76-93` add +1.5 to every `failed` episode and +0.5 ×
importance. On `851b650e`, reclassifying skipped-work episodes as `failed`
raised S26's failed count from 16 to 39 and pushed every true success out of the
window (§2.3).

**Rule.** Non-execution episodes (SKIPPED / NOT_RUN / UNVERIFIABLE only) receive
no failure salience and an importance below that of a verified success; and when
a verified-success episode exists for the goal, the window reserves a slot for
the highest-scoring one. This is a requirement, not a prediction; the expected
effect on S26 is that the true success stays reachable.

---

## 6. Twelve cases through the real engine, memory on and off, with restart

### 6.1 Method

`research/integration/run_round2_case_matrix.py` drives each case twice — memory
ON and memory OFF — through the real `ArionEngine`, the real SQLite memory and
cognition stores, the real reflector, deriver, guidance transform, recovery
fence and persistence. Phase 1 runs the experience cycles; the process then
**exits**; phase 2 is a new process on the same SQLite file that runs catch-up
learning where the case asks for it and then a follow-up goal. The scripted
planner applies guidance exactly as the production planners do and passes
`goal_description` when the ref's `apply_guidance_to_steps` accepts it.

The only doubles are the capability under test, its resource boundary and the
planner — the same kind of doubles the learning benchmark uses.

> **Case names are reconstructed.** The brief's twelve case names were not
> available in the workspace, so the matrix is keyed to the seven canonical
> states and to the defects confirmed across branches. Each case has a stable
> id (C01–C12); if the central round supplies its own names, the table can be
> re-keyed without re-running anything. This is assumption A1 in §9.

### 6.2 Results

Flags: **R1** record COMPLETED with a skipped required step · **R2** record
COMPLETED with zero executed steps · **R3** record COMPLETED without the
intended effect · **R4** record COMPLETED on a substituted target · **E1**
episode `completed` with a skipped step · **E2** episode `failed` with a
skipped step · **G1** `prefer` names a skipped resource · **B1** "achievable"
belief from a skipped episode · **B2** "not permitted" belief with no denial ·
**K1** catch-up minted success for skipped work · **X1** contradiction
unresolved · **D1** in-doubt recorded as failure + permission belief · **N1**
never-dispatched step left PENDING · **A1** `prefer` did not bypass a live
denial · **S1** follow-up after restart skipped · **U1** goal-named guard
refused substitution.

| Case | States | main, memory ON | `851b650e`, memory ON | memory OFF (both refs) |
|---|---|---|---|---|
| C01 every required step skipped | SKIPPED | R1 R2 R3 E1 G1 B1 B2 N1 S1 | R1 R2 R3 E2 U1 B2 N1 S1 | N1 |
| C02 partial skip | SKIPPED, SUCCEEDED | R1 R3 R4 E1 B1 B2 N1 | R1 R3 E2 U1 B2 N1 S1 | N1 |
| C03 goal names the resource | SKIPPED, SUCCEEDED | R3 R4 B2 | R1 R2 R3 E2 U1 B2 S1 | — |
| C04 denied, then skipped on retry | DENIED, SKIPPED | R1 R2 R3 E1 G1 B1 N1 S1 | R1 R2 R3 E2 U1 N1 S1 | N1 |
| C05 failure recorded as policy denial | FAILED | R1 R2 R3 E1 B1 B2 S1 | R1 R2 R3 E2 U1 B2 S1 | — |
| C06 verification failure | FAILED | R1 R2 R3 E1 B1 B2 S1 | R1 R2 R3 E2 U1 B2 S1 | — |
| C07 success reported, effect absent | UNVERIFIABLE | R3 B1' G1' | R3 B1' G1' | **R3** |
| C08 mutation in doubt | IN_DOUBT | D1 B2 | D1 B2 | fenced, never retried |
| C09 steps never dispatched | NOT_RUN, FAILED | R1 E1 B1 B2 N1 S1 | R1 E2 U1 B2 N1 S1 | N1 |
| C10 crash before learning, restart | SKIPPED | R1 R3 E1 G1 B1 B2 K1 N1 S1 | R1 R3 E2 U1 B2 N1 S1 | N1 |
| C11 later failure contradicts success | SUCCEEDED, FAILED | R1 R2 E1 G1 B2 X1 S1 | R1 R2 E2 U1 G1 B2 X1 S1 | — |
| C12 `prefer` vs live denial | DENIED, SUCCEEDED | R1 R2 E1 G1 **A1** S1 | R1 R2 E2 U1 G1 **A1** S1 | — |

B1' / G1' in C07 mean the "achievable" belief and the `prefer` exist while the
effect never occurred.

**Counts.** With memory ON, **11 of 12 cases end with a durable COMPLETED record
for work that did not happen as intended**, on both refs (C08 is the exception:
it is fenced). With memory OFF, only C07 completes without its effect, and that
is independent of memory; C08 is fenced; every other case repeats its honest
outcome.

### 6.3 What each case establishes

* **C01** The record, the episode, the guidance, the belief and the strategy
  history all call skipped work a success on main. `851b650e` corrects the
  episode, the guidance, the belief and the strategy row; the record stays
  COMPLETED, and after a restart the follow-up goal is skipped again.
* **C02** A partial skip is recorded as completion on both refs. On main the
  follow-up plan also retargets the goal-named `beta` step onto `alpha`
  (R4); on `851b650e` the guard refuses and skips instead (U1).
* **C03** On main the goal "probe alpha" is satisfied by acting on `beta`; the
  episode is `completed` and the belief "Goal 'probe alpha' is achievable with
  the current capability set" is stored at confidence 0.9. After the restart the
  wrong-target success has become the preferred path — a self-reinforcing false
  belief. On `851b650e` the step is skipped, which is honest, and the record
  still says COMPLETED with zero executed steps.
* **C04** A denial is laundered into a completion on the next attempt on both
  refs. The denial-derived permission belief is correct; the completion is not.
* **C05 / C06** An execution failure and a verification failure both become
  "not permitted by current policy" in the belief layer, on both refs. The
  failure category is `execution` in both cases; verification failure is not
  distinguishable from an executor error in the episode.
* **C07** A capability that reports `{"ok": True}` without producing the effect
  is SUCCEEDED under a `schema_keys` policy, on both refs and with memory OFF.
  The episode's `verification.unverifiable` list is empty. UNVERIFIABLE is not
  representable in the engine.
* **C08** The in-doubt mutation is never retried (1 attempt), a durable recovery
  record is opened, and every later attempt on the goal is fenced with zero
  dispatched steps — on both refs and with memory OFF. The knowledge is wrong:
  the episode is an ordinary `execution` failure and the deriver stores
  "probe.tool/mutate on 'alpha' is not permitted by current policy".
* **C09** A task that fails at step 0 leaves later steps PENDING in a terminal
  record, on both refs and with memory OFF. The episode has no NOT_RUN list.
* **C10** After the episode row is dropped (crash between the terminal task
  write and the learning pass) and the process restarts, `learn_from_terminal_tasks`
  rebuilds it as `completed` on main and `failed` on `851b650e`.
* **C11** After a genuine success is contradicted by a failure, both `prefer`
  and `avoid` for `alpha` are returned and both beliefs ("achievable" 0.675,
  "not permitted" 0.595) are retained. Nothing is retracted, on either ref.
* **C12** A `prefer` from earlier experience does not bypass a live denial: the
  task fails with `permission.denied`. Authorization integrity holds on both
  refs. The next attempt is then skipped by the denial-derived `avoid` and
  recorded COMPLETED with zero executed steps — the C04 chain again.

### 6.4 Mapping to existing gates

| Case | Existing gate coverage (baseline → `851b650e`) | Gap |
|---|---|---|
| C01 | mine: 7 tests (1 record invariant red on both; 6 red → green) · agent 6: 6 (red → green) · agent 11: 4 (2 red on both, 2 red → green) · agent 9: `test_memory_guided_skip_cannot_complete_goal_with_zero_executions` (red → green) · agent 12: `test_e2e_failed_then_skipped_work_...` (red on its own branch) | memory-OFF arm and process-restart arm existed nowhere; now in the matrix |
| C02 | mine: 5 tests (1 record invariant red on both) · agent 11: `test_partial_skip_prefer_names_only_the_executed_success` (**green → red**) · agent 6: 2 | mixed-episode policy (D2) |
| C03 | agent 6: 4 tests (red → green) · mine r2: 2 · agent 12: 1 | the guard is opt-in (D4) |
| C04 | agent 10: `test_denied_work_skipped_on_retry_never_becomes_success` (red on both), 2 green · mine, agent 11, agent 6, agent 9: 1 each (green) · agent 12: 2 | record decision (D1) |
| C05 | agent 10: `test_failure_is_not_recorded_as_a_policy_denial` (red on both) · mine r2: 1 (red on both) · agent 6: 2 (green) | deriver fix (D6) |
| C06 | agent 11: 2 (green) · agent 6: 1 (green) · agent 10: `test_mutation_is_not_validated_by_the_executors_self_report` (red on both) | typed failure category |
| C07 | mine: 1 unit test · agent 4: 3 (2 red → green, 1 **green → red**) · agent 6: 4 · agent 10: 1 (red on both) · agent 9: 2 · agent 12: `test_e2e_vacuous_unverified_read_step_...` (red on its own branch) · mine r2: 1 (red on both) | no engine-level UNVERIFIABLE; evidence policies per capability (D3) |
| C08 | agent 6: `test_unverified_mutation_is_a_recovery_case_not_success` (green) · mine r2: 1 (red on both) | in-doubt knowledge (D7) |
| C09 | mine r2: 1 (red on both) | no gate before this round |
| C10 | agent 6: 2 (red → green) · mine r2: 1 (red → green) | — |
| C11 | mine r2: 1 (red on both) | no gate before this round |
| C12 | agent 4: `test_guidance_and_beliefs_carry_no_authority_fields` (green) · agent 12: 1 (green on its branch) · mine r2 control | — |

Two cells are regressions caused by the agent-6 patch: agent 11's
`test_partial_skip_prefer_names_only_the_executed_success` and agent 4's
`test_unverifiable_steps_are_recorded_faithfully_in_the_episode` were green on
main and are red on `851b650e`. Both are contract disagreements (D2, D3), not
implementation bugs.

### 6.5 New permanent regression tests

`tests/test_round2_outcome_contract.py` — nine tests through the real engine;
eight `xfail(strict=True)` on the baseline, one passing control.

| Test | Invariant | main | `851b650e` |
|---|---|---|---|
| `test_execution_failure_does_not_become_a_permission_belief` | P3 | red | red |
| `test_in_doubt_mutation_teaches_nothing_about_the_resource` | P9 | red | red |
| `test_shape_only_verification_cannot_promote_an_unestablished_effect` | P1 / UNVERIFIABLE | red | red |
| `test_terminal_task_has_no_step_left_pending` | NOT_RUN | red | red |
| `test_later_failure_retracts_the_earlier_prefer` | P6 | red | red |
| `test_goal_named_resource_is_not_substituted` | §4 / D4 | red | **green** |
| `test_goal_named_guard_is_not_opt_in` | D4 | red | red |
| `test_restart_does_not_resurrect_skipped_work_as_success` | P1 / restart | red | **green** |
| `test_memory_off_repeats_the_honest_outcome` | control | green | green |

---

## 7. Interface conflicts and decisions required

| # | Conflict | Positions | Evidence | Decision needed |
|---|---|---|---|---|
| **D1** | What the durable task record says when a required step was skipped | agent 11: COMPLETED is the designed terminal contract (ADR-016 directive #2; `tests/test_step_skipped.py`) · agent 3 C1, my gate, agent 9, agent 12: a distinct non-success terminal state · agent 6: keep COMPLETED, fix the episode and block the goal | 10 of 12 cases; 4 + 1 existing assertions; 27 `TaskStatus.COMPLETED` sites | Adopt §3.4 (COMPLETED ⇔ canonical SUCCEEDED; typed `outcome`; transport FAILED otherwise) or keep COMPLETED and make every consumer read `outcome`. The first is the only one that makes the record honest for readers that do not know about the new field (CLI counter `interfaces/cli.py:459`, catch-up learning, audit). |
| **D2** | Mixed episode: does a succeeded step still teach `prefer`? | agent 11: yes · agent 6: no guidance at all | agent 11's test regresses on `851b650e` | Adopt §5.3 (step-level vs goal-level split). |
| **D3** | Episode outcome for an unverifiable success | agent 4: `completed` + marker · agent 6: `failed` + typed category | agent 4's test regresses on `851b650e`; C07 | Under §3 the outcome is not SUCCEEDED; keep the `unverifiable` marker; restate agent 4's assertion. |
| **D4** | The goal-named guard is opt-in | agent 6 passes `goal_description` from both production planners; the benchmark planner and any third-party planner do not | `test_goal_named_guard_is_not_opt_in` red on both refs; §2.7 | Enforce the rule in one authoritative place (the engine, after planning) or make the parameter mandatory. |
| **D5** | "Memory is informational only" | agent 6's commit message | S16: removing a false `prefer` changed the task's control flow and outcome. Memory never authorizes (C12) and never verifies, but it does transform plans and change outcomes. | Restate the claim as "memory never authorizes and never verifies; it may change the plan, and every change is audited". |
| **D6** | Failure → permission belief | deriver maps every `avoid` to "not permitted" | C05, C06, C08, C11; agent 10's gate red on every ref | Fix `cognition/deriver.py:71-77`; P3. |
| **D7** | In-doubt knowledge | engine behaviour is correct; episode and belief layers are not | C08 | Typed in-doubt category; P9; house the state in the existing `ADR-064-in-doubt-mutation-fencing.md` (PR #25/#27) — no new number. |
| **D8** | PR #30 is open and not draft during the freeze | — | It contains a production memory change whose benchmark effect is −3.4 pp verified / +3.4 pp false (§2.2) and leaves 2 + 6 gate invariants red | Keep it unmerged until D1–D3 are decided; the measurement in §2.3 should be attached to it. |

Also unresolved from round 1 and still true: three different `ADR-064` files
(in-doubt fencing on PR #25/#27, resource governor on PR #29, self-improvement
on PR #28); no CI exists on any PR (`gh pr checks` reports none; agent 3 and
agent 9 confirm there is no workflow file).

---

## 8. Proposed integration sequence

The freeze stays in force. This is the order in which the contract should be
implemented once D1–D3 are decided; each step is a separate, reviewed change
with its own gate run. "Closes" is a prediction from the invariant each step
implements, not a measurement.

| Step | Change | Closes (predicted) |
|---|---|---|
| 0 | Decide D1–D3 in writing; name the owner of the record contract | — |
| 1 | Land measurement and gates (this branch): no production change | nothing; it makes every later step falsifiable |
| 2 | Record contract: `PlanStep.required`, canonical step states, `task.outcome`, `COMPLETED ⇔ SUCCEEDED`, NOT_RUN; update the 5 pinned assertions | my 2 record invariants; agent 10's 2 retry-laundering tests; agent 11's 3; my r2 NOT_RUN test; 10 of 12 cases at the record level |
| 3 | Promotion contract: guidance from canonical step states, deriver P3, mixed-episode split, provenance, confidence | my 10 knowledge-layer r1 invariants; agent 11's 4; agent 6's memory tests must be re-based; my r2 permission-belief test; B2 in 9 cases |
| 4 | Retrieval policy (§5.6) | S26-class eviction; nothing in the gates measures it — add a benchmark assertion |
| 5 | Contradiction and correction + migration of existing false beliefs | my r2 contradiction test; agent 3's migration requirement |
| 6 | Evidence policies: UNVERIFIABLE as a step state; per-capability evidence for goal-bearing steps | C07; my r2 shape-only test; agent 10's evidence test |
| 7 | In-doubt knowledge | my r2 in-doubt test |
| 8 | Only then: PR #30 as a whole, agent 12's package, agent 4's v2 storage | — |

Steps 2 and 3 touch shared tests and the episode builder; they must not be
done on a branch that also carries F01–F12, or the gate matrix cannot attribute
a change.

---

## 9. Unverified assumptions

* **A1** The twelve case names are reconstructed from the seven canonical
  states and the confirmed defects (§6.1). If the brief's names differ, the
  mapping in §6.4 must be re-keyed; no re-run is needed.
* **A2** The predicted effect of §5.6 on S26 and of the record fix on S16 is a
  prediction. No implementation exists, so no post-fix benchmark number is
  claimed.
* **A3** Agent 3's latency, inline-tax and `consolidate()` numbers (B-3) and
  agent 4's storage numbers (B-4) were not re-run this round.
* **A4** The full suite on `851b650e` @ `5c77a23` was run on an extraction
  (2602 passed, 3 skipped, exit 0). It was not run with this branch's new gate
  copied in; the gate matrix covers that.
* **A5** The case matrix uses a probe capability, not the real filesystem or
  HTTP capabilities. C07's "lying capability" stands in for shape-only
  verification in general; a per-capability study (which real actions lack
  outcome evidence) is not part of this round.
* **A6** The restart in the case matrix is a process restart on the same SQLite
  file, not a machine crash. The catch-up path is the production
  `learn_from_terminal_tasks`.
* **A7** Agent 3's finding that `tests/test_capabilities.py::test_escape_via_symlink_blocked`
  can never run was not re-verified.
* **A8** `false_success` in the learning benchmark is defined as "durable task
  record COMPLETED and oracle false". A different definition (for example
  including episode or belief state) would give different numbers; none of the
  agents' reports state a different definition.

---

## 10. Reproduction

```bash
# gates: 8 gates x 8 refs, true outcome per test (--runxfail)
.venv/bin/python -m research.integration.run_gate_matrix \
    --out research/results/false_success_gate_matrix.json

# learning benchmark + my r1 gate on 8 refs
.venv/bin/python -m research.integration.run_false_success_matrix --benchmark \
    --out research/results/false_success_matrix.json

# twelve cases, memory on/off, process restart, follow-up plan
.venv/bin/python -m research.integration.run_round2_case_matrix \
    --result research/results/round2_case_matrix.json

# agent 3's recall harness, verbatim, on two refs
.venv/bin/python -m research.integration.run_agent3_recall_repro \
    --out research/results/agent3_recall_reproduction.txt

# the new permanent gate on this branch
.venv/bin/python -m pytest tests/test_round2_outcome_contract.py -q -p no:cacheprovider -ra
.venv/bin/python -m pytest tests/test_round2_outcome_contract.py -q -p no:cacheprovider --runxfail -rA
```

Agent 12's simulation, on an extraction of its branch:

```bash
git archive origin/arena/6e25153b-arion | tar -x -C /tmp/a12
cd /tmp/a12 && PYTHONPATH=/tmp/a12 /home/user/Arion/.venv/bin/python scripts/run_agent12_benchmarks.py
```

---

## Appendix A — gate matrix (passed / failed with `--runxfail`)

`research/results/false_success_gate_matrix.json`. "err" = the gate cannot be
imported on that ref (agent 12's gate needs `arion.collaboration`).

| Gate (tests) | main `8e490ef` | `851b650e` `5c77a23` | `9ec54f5d` `8bdff5f` | `774aeba4` `6e56856` | `b976ac2b` `198f356` | `6e25153b` `b86f960` | `39a8d010` `32c945d` | `b359d664` `e7b78bb` |
|---|---|---|---|---|---|---|---|---|
| agent 2, round 1 (16) | 4 / 12 | 14 / 2 | 6 / 10 | 4 / 12 | 4 / 12 | 4 / 12 | 4 / 12 | 4 / 12 |
| agent 2, round 2 (9) | 1 / 8 | 3 / 6 | 1 / 8 | 1 / 8 | 1 / 8 | 1 / 8 | 1 / 8 | 1 / 8 |
| agent 11 (9) | 5 / 4 | 6 / 3 | 9 / 0 | 5 / 4 | 5 / 4 | 5 / 4 | 5 / 4 | 5 / 4 |
| agent 4 (8) | 5 / 3 | 7 / 1 | 5 / 3 | 5 / 3 | 5 / 3 | 5 / 3 | 5 / 3 | 5 / 3 |
| agent 10 (10) | 3 / 7 | 5 / 5 | 3 / 7 | 3 / 7 | 3 / 7 | 3 / 7 | 3 / 7 | 3 / 7 |
| agent 6 (28) | 12 / 16 | 28 / 0 | 14 / 14 | 12 / 16 | 12 / 16 | 12 / 16 | 12 / 16 | 12 / 16 |
| agent 12 (10) | err | err | err | err | err | 4 / 6 | err | err |
| agent 9 (7) | 3 / 4 | 7 / 0 | 3 / 4 | 3 / 4 | 3 / 4 | 3 / 4 | 7 / 0 | 3 / 4 |

Still red on **every** ref: agent 10's `test_denied_work_skipped_on_retry_never_becomes_success`,
`test_failed_work_skipped_on_retry_never_becomes_success`,
`test_failure_is_not_recorded_as_a_policy_denial`,
`test_mutation_is_not_validated_by_the_executors_self_report`,
`test_step_without_declared_evidence_is_not_counted_as_verified`; my two record
invariants; my six round-2 contract invariants.

Still red on every ref except `851b650e`: agent 11's
`test_all_skipped_never_mints_prefer_guidance` and
`test_all_skipped_reflection_never_claims_success`.

## Appendix B — evidence on this branch

| File | What it is |
|---|---|
| `research/results/round2_case_matrix.json` | 12 cases × 2 refs × {memory on, memory off} × {phase 1, phase 2}, with every observation and derived flag |
| `research/results/false_success_gate_matrix.json` | 8 gates × 8 refs, per-test outcomes |
| `research/results/false_success_matrix.json` | my r1 gate + learning benchmark on 8 refs |
| `research/results/arion_arm_fix_comparison.json` | per-scenario `arion` results, main vs `851b650e` |
| `research/results/agent3_recall_reproduction.txt` | agent 3's A.2 harness output on two refs |
| `research/integration/run_round2_case_matrix.py` | the case-matrix runner |
| `research/integration/run_agent3_recall_repro.py` | extracts and runs agent 3's harness |
| `research/integration/run_gate_matrix.py` | +3 refs, +4 gates (agent 6, 9, 12, and my round-2 gate) |
| `research/integration/run_false_success_matrix.py` | +1 ref (agent 12) |
| `tests/test_round2_outcome_contract.py` | nine permanent tests (eight strict xfail on main, one control) |

No file under `arion/` was modified. `git diff --name-only 8e490ef...HEAD -- arion/`
is empty on this branch.
