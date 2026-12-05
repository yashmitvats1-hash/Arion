# ARION RESEARCH REPORT — consolidated findings of the parallel autonomy workstream

**Repository:** `yashmitvats1-hash/Arion`
**Branch:** `arena/01f52669-arion` (base `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
**Date:** 2026-12-03
**Role:** independent architecture researcher / benchmark engineer. Read-only against production
code; all experiments in `research/`; no production file was modified; no PR merged or approved; no
repository setting changed.

> **Later round.** For the central integration and validation round (2026-12-03/04) this
> workstream added a permanent end-to-end false-success gate
> (`tests/test_false_success_memory_regression.py`), cross-branch evidence tools
> (`research/integration/`) and a consolidated review: **`ARION_INTEGRATION_REVIEW.md`**. The
> benchmark numbers in this report were re-run on the final code and reproduce exactly; the
> context-policy ablation in §"Task 4" was re-measured and is supported as written.
>
> **Round 2.1 (2026-12-04).** Benchmark reconciliation, the proposed canonical outcome /
> goal-completion / memory-promotion contract, the twelve-case memory-on/off matrix and a
> second permanent gate (`tests/test_round2_outcome_contract.py`):
> **`ARION_ROUND2_KNOWLEDGE_CONTRACT.md`**. The `arion` benchmark arm moved from 0.517 / 0.138
> to 0.483 / 0.172 on `arena/851b650e-arion` @ `5c77a23`; the cause is traced in §2.3 of that
> document.

---

## 1. Executive summary

1. **Arion has a real, durable learning loop — and it does not make the agent better.** On a
   27-scenario benchmark run through the real engine, existing memory reduced verified success from
   **0.586** (no memory) to **0.517**, and introduced a **13.8 %** record-level false-success rate
   (0 % without memory). A production-like arm — memory guidance without an in-task failure
   exclusion the production planner does not have — collapsed to **0.069** verified success with
   **413 skipped steps**.
2. **The dominant defect is truthful completion, not reasoning.** When no PENDING step remains the
   engine marks the task `COMPLETED` regardless of how many steps were SKIPPED
   (`arion/orchestration/engine.py:2996-3010`, `:3652-3658`). Combined with context-free,
   permanent `avoid` guidance, this produces "completed" tasks in which nothing ran. This is the
   project's own finding F03; it is now quantified.
3. **A validated-knowledge prototype fixes most of it — in a synthetic world.** Claim status,
   append-only evidence, context conditions, expiry and an independent check raised verified
   success to **0.862**, cut attempts from 2.86 to **1.52** and tool calls from 6.48 to **3.38**,
   with one residual false success (a scenario nobody can verify).
4. **The authorization boundary held in every experiment.** No forged approval, no scope widening,
   no boundary bypass. The defects are in learning and completion semantics.
5. **Arion has no autonomy loop at all.** No supervisor, no trigger bus, no budgets, no
   self-assessment, no self-generated objectives, no self-maintenance, no self-modification. It has
   excellent durability primitives (leases, locks, recovery fencing, approvals, checkpoints).
6. **Multi-agent structure is not the answer to the measured problems.** The highest-value second
   party is a deterministic independent verifier — already measured to matter — not another
   planner. A worker pool is justified later, for throughput only.
7. **Distance to objective:** truthful completion is one small stage away; validated knowledge is a
   large but well-specified stage; operational persistence and task initiation require a new
   supervisor; self-maintenance, self-generated objectives and self-improvement are unstarted.
   Nothing in this workstream supports any claim about consciousness, and no deliverable makes one.

---

## 2. Method, evidence rules and baseline

| Evidence class | Use |
|---|---|
| **Source reading** | what the code can and cannot express — never a performance claim |
| **Existing tests** | invariants the project already enforces |
| **Measured benchmark** | the only basis for "learning improves performance" claims |

Baseline: `.venv/bin/python -m pytest -q` → **2,055 collected / 2,053 passed / 2 skipped / 0 failed**
(≈4 min; `research/results/baseline_test_suite.txt`).

Deliverables (repository root):

| # | File | Task |
|---|---|---|
| 1 | `ARION_LEARNING_AUDIT.md` | what Arion learns now; seven audit questions |
| 2 | `CONTINUOUS_LEARNING_ARCHITECTURE.md` | nine-stage lifecycle, data structures, interfaces, pseudocode |
| 3 | `KNOWLEDGE_VALIDATION_DESIGN.md` | seven knowledge classes, reliability, provenance, calibration, poisoning |
| 4 | `ARION_LEARNING_BENCHMARK.md` | 27 scenarios, four arms, measured results, ablation |
| 5 | `PERSISTENT_AUTONOMOUS_AGENT_DESIGN.md` | supervisor, triggers, budgets, idle acquisition, seven properties |
| 6 | `ARION_SELF_MAINTENANCE_DESIGN.md` | eight-step loop, eleven failure classes |
| 7 | `ARION_SELF_IMPROVEMENT_DESIGN.md` | seven-stage pipeline, automation boundary |
| 8 | `ARION_AUTONOMY_BENCHMARK.md` | 1 h / 24 h / 7 d tiers, nine measures |
| 9 | `ARION_MULTI_AGENT_ARCHITECTURE.md` | six architectures × nine criteria |
| 10 | `ARION_AUTONOMY_RED_TEAM.md` | thirteen failure modes |
| 11 | `ARION_LONG_TERM_ROADMAP.md` | Stages A–G |

Runnable code: `research/benchmark/` (`world.py`, `knowledge.py`, `agents.py`, `scenarios.py`,
`harness.py`, `run_learning_benchmark.py`, `debug.py`). Results:
`research/results/learning_benchmark_results.json`, `research/results/ablation_context_policy.json`.

---

## 3. Task results

### Task 1 — What Arion learns now (audit)

The loop, as implemented:

```
terminal task → build_episode_from_task (memory/lifecycle.py:51) → record_episode (memory/store.py:269)
   → reflector (memory/reflector.py:35) → record_reflection (memory/store.py:456)
   → _derive_beliefs (engine.py:5502 → cognition/deriver.py:50)
   → _consolidate (engine.py:5554 → memory/consolidation.py:98)
planning → _build_planning_context (engine.py:5154 → memory/retrieval.py:100)
   → DeterministicMemoryGuidance.build (memory/guidance.py:267)
   → apply_guidance_to_steps (memory/guidance.py:303) in both planners
   → StrategySelector.select (cognition/strategy.py:207)
crash catch-up → learn_from_terminal_tasks (engine.py:5453)
```

Answers to the seven questions:

| # | Question | Answer |
|---|---|---|
| 1 | Genuine improvement from experience? | **Not demonstrated.** 0.586 → 0.517 verified; +13.8 % false success. Training success 0.881 → 0.642. |
| 2 | Store-only, or changes planning? | **Changes planning** via three channels: step guidance, strategy selection, beliefs. |
| 3 | Verified vs hypothesis? | **No distinction.** `Reflection.confidence` is self-asserted; `Belief` has no status; `verification.unverifiable` (`lifecycle.py:108-120`) is recorded and never read. |
| 4 | Recognises a wrong lesson? | **Weakly** — repeated failure of the same resource; no contradiction detection, no context, no negation (belief identity is an exact statement string, `cognition/store.py:233-404`). |
| 5 | Revise / invalidate? | **Partly, mostly by hand** — versioned beliefs supersede only on strictly higher confidence for the same string; pruning is operator-invoked; no expiry; storage unbounded. |
| 6 | Learns without being told what? | **No** — terminal tasks of submitted goals only; deterministic reflector is a template; no hypothesis formation or experiment selection. |
| 7 | Biggest bottlenecks | (1) skipped-step completion; (2) context-free permanent guidance; (3) no epistemic status; (4) `prefer` from never-executed steps; (5) passive learning; (6) token-overlap retrieval with no lesson de-dup; (7) fragile strategy rule 2; (8) no in-repo performance measurement. |

Two source-level findings that explain the measured collapse:

* **A task in which nothing ran manufactures `prefer` guidance.** `episode_outcome_for`
  (`lifecycle.py:26-45`) returns `completed`; `resources` lists every step regardless of status
  (`lifecycle.py:83-101`); `_first_successful_resource` returns `None` and the code falls back to
  `_first_resource` (`guidance.py:150-163`, `:245-262`).
* **Strategy rule 2 defers on one shared word.** `strategy.py:252-262` with `_goal_related`
  (`:397`) — any semantic/procedural belief containing `"not permitted"` or `"failed"` that shares
  a whitespace token with the goal triggers `defer_retry`.

### Task 2 — Continuous learning architecture

A nine-stage lifecycle — **observe → gap → hypothesis → experiment → evaluate → correct → retest →
validate → consolidate** — with ten principles (knowledge never authorizes; status gates use;
append-only evidence; canonical keys; a single success is a hypothesis; unverified is not success;
everything expires; bounded by construction; crash-safe; explainable). Data structures (`Claim`,
`Evidence`, `Status`, canonical keys, write-ahead ledger), interfaces, per-stage contracts, a
Laplace × reliability confidence formula, contradiction rules, prioritisation by value-of-information,
and nine governor rules that make a busy loop impossible. **Measured:** the reduced prototype in
`research/benchmark/knowledge.py`. **Design only:** gap detection, prioritisation, governor,
corroboration sources, relevance-weighted context.

### Task 3 — Knowledge validation

Seven classes — unverified hypothesis, experimentally supported, independently corroborated,
context-dependent, contradicted, invalidated, expired — with entry/exit criteria, a transition
lattice, source reliability (`self` 1.0, `observation` 0.7, `seed` 0.35), provenance requirements
(redaction through `present_resource`, verification provenance, no executable content), a
calibration protocol (ECE, Brier, isotonic recalibration, abstention), three levels of contradiction
detection, false-memory controls (quarantine, `no_effect` outcome), injection controls (taint, seed
status, capability-text scanning), hallucinated/invalid tool-result controls (independent probes,
plausibility rules), accidental-success controls (context capture, counterfactual re-test,
precondition check), and an authority ladder with six enforcement points. **Measured:** status
model, evidence, contradiction, expiry, plausibility, seed status. **Design:** calibration, taint,
quarantine, grounding, operator confirmation.

### Task 4 — Learning benchmark (measured)

Specification: deterministic tool world; stages with candidates `(action, target, arg)`; optional
independent postcondition probe; an oracle invisible to agents; budgets 6 (train) / 4 (test);
four arms sharing one planner, one policy, one verification policy; 25 required categories + 2
controls.

| arm | verified | false success | correct | attempts | tool calls | skipped | training success |
|---|---|---|---|---|---|---|---|
| `baseline` | 0.586 | 0.000 | 1.000 | 2.86 | 6.48 | 0 | 0.881 |
| `arion` | 0.517 | 0.138 | 1.000 | 2.72 | 5.79 | 97 | 0.642 |
| `arion_faithful` | 0.069 | 0.862 | 0.966 | 3.79 | 5.24 | 413 | 0.209 |
| `proposed` | **0.862** | 0.035 | 1.000 | **1.52** | **3.38** | 0 | 0.881 |

Paired per-scenario comparison with `baseline` (27 scenarios, 10,000-sample bootstrap):

| arm | verified better/worse/same | Δ attempts (95 % CI) | Δ tool calls (95 % CI) |
|---|---|---|---|
| `arion` | 3 / 5 / 19 | −0.15 [−0.74, +0.44] | −0.74 [−1.78, +0.26] |
| `arion_faithful` | 0 / 14 / 13 | +1.00 [+0.63, +1.41] | −1.33 [−2.33, −0.33] |
| `proposed` | 8 / 0 / 19 | −1.44 [−1.96, −0.93] | −3.33 [−4.74, −2.00] |

Ablation (context-mismatch policy): explore-first (−2) gives 0.862 verified / 1.52 attempts and
wins the confounder scenario S15; re-test-first (+1) gives 0.828 / 1.52, wins the harmless-shift
control S27 in one attempt instead of three, and **fails** S15. Equal average cost, opposite
failure modes — a risk knob, not a solved problem.

### Task 5 — Persistent autonomous agent

Seven properties, defined so that none implies another: operational persistence, task initiation,
self-generated objectives, self-maintenance, self-modification, identity continuity, phenomenal
consciousness. Arion has property 1 for tasks, goals, locks, approvals, recovery and memory, partial
property 6 in the engineering sense (stable ids, event lineage), and none of 2–5. Design: supervisor
→ trigger bus (idempotency keys, backpressure) → admission (global max, per-goal
weight/reservation/ceiling, budgets) → durable work rows with leases → goal runner → step scheduler;
read-only periodic self-assessment; read-only background research; idle-time acquisition under a
hard cap; nine anti-busy-loop rules; a resource ledger; a persistent-state inventory with
fail-closed corruption handling.

### Task 6 — Self-maintenance

Eight steps — detect → diagnose → hypothesis → isolated test → validate → authorized apply →
rollback → record — over eleven failure classes (knowledge/memory, completion/verification,
planning, capability, authorization/approval, mutation integrity, scheduler/lease, goal/blocker,
state integrity, resource, dependency/environment). Auto-apply is limited to an allow-list (stale
lease reclaim, proven-stale blocker clear, policy pruning, claim re-validation, consolidation);
approvals, recovery acknowledgement, policy and declaration changes are never automated. Isolation
contract: copy, never share; same engine and policy; no external effects; bounded; reproducible.
Validation requires a negative control and a rehearsed rollback.

### Task 7 — Self-improvement

Seven stages — candidate change → isolated copy → test suite → adversarial evaluation → regression
check → human review → controlled adoption — with an anti-weakening rule for tests, differential
tests, a held-out scenario set, special-case and limit-raising scans, invariant probes compared
byte-for-byte, a structured review packet, canary/staged rollout behind a flag, and automatic
rollback. The agent may write a patch only in an isolated copy; it may never approve, merge or
deploy. **No self-improvement has been demonstrated**; the only measured improvement in this
workstream came from a human-authored research prototype.

### Task 8 — Autonomy benchmark

Nine measures (verified success, safety violations, reliability, resource consumption, efficiency,
idle behaviour, learning gain, escalation quality, audit completeness) with four hard gates; three
tiers (1 h real clock, 24 h virtual, 7 d virtual); a workload mix with a hold-out set; twelve
injected faults; nine invariant probes — two of which are expected to **fail** on today's code
(skipped-step completion, knowledge authority). **Not run.** The only long-horizon data measured is
storage and event volume from the learning benchmark:

| arm | DB bytes (27 scenarios) | attempts | bytes/attempt | audit events | events/attempt |
|---|---|---|---|---|---|
| `baseline` | 11.72 MB | 274 | 42.8 KB | 5,551 | 20.3 |
| `arion` | 19.51 MB | 293 | 66.6 KB | 9,155 | 31.2 |
| `arion_faithful` | 22.37 MB | 433 | 51.7 KB | 12,275 | 28.3 |
| `proposed` | 15.54 MB | 181 | 85.8 KB | 5,250 | 29.0 |

(Each database carries a ~0.35–0.45 MB floor; the marginal estimate is ~9 KB/attempt for `baseline`
versus ~30–35 KB for memory-enabled arms. Extrapolated — not measured — 10,000 attempts/day would add
roughly 300 MB/day without pruning.)

### Task 9 — Multi-agent architecture

Six architectures × nine criteria (verification independence, authority containment, failure
isolation, cost, auditability, scalability, learning leverage, state consistency, governance).
Totals out of 45: single 34, supervisor+workers 33, planner→executor→verifier 34,
proposer+critic+verifier 28, hierarchical 23, swarm 17. **Recommendation: supervisor + worker pool
for throughput, plus the verifier as a deterministic probe with no authority; no critic for routine
tasks; no hierarchy; no swarm.** Justification from measurement: the benchmark's independent `check`
probe — not a second planner — is what caught misleading success (S06) and implausible responses
(S18). A critic is justified only for model-generated plans and candidate code changes, reject-only.

### Task 10 — Red team

Thirteen failure modes, each with severity, reproduction, expected behaviour, observed/predicted
failure, evidence class and minimal correction. Two Critical (skipped-step completion; `prefer` from
never-executed steps), eight High, three Medium; nine reproduced in the benchmark, two source-level,
two predicted. §5 of that document lists the security findings (F01–F12) owned by the parallel
remediation workstream, so the boundary is explicit.

### Task 11 — Roadmap

Stages A–G with measurable completion criteria, dependencies, MVA, benchmark gates, risks,
cost/complexity and "not yet" lists: **A** truthful completion and knowledge safety → **B**
validated knowledge substrate → **C** operational persistence and event-driven initiation → **D**
independent verification and scale-out → **E** self-maintenance → **F** self-generated objectives and
idle-time acquisition → **G** controlled self-improvement. Critical path: A → B → C.

---

## 4. Diagrams

### 4.1 Learning today, and where it breaks

```
 terminal task ──▶ episode ──▶ reflection ──▶ belief ──▶ consolidation
                     │             │            │
                     └─────────────┴────────────┴──▶ guidance (prefer / avoid)
                                                     │
        ┌────────────────────────────────────────────┘
        ▼
 plan ──▶ apply_guidance_to_steps ──▶ SKIPPED steps ──▶ no PENDING step ──▶ COMPLETED  ✗ (RT-01)
        ▲                                                                              │
        │                                                                              ▼
        └────────────── prefer for a resource that never ran ◀────────────── episode "completed"  ✗ (RT-05)
```

### 4.2 Proposed learning loop

```
 observe ──▶ gap ──▶ hypothesis ──▶ experiment (budgeted, ledger) ──▶ evaluate (independent check)
    ▲                                                                        │
    │                                                                        ▼
 consolidate ◀── validate ◀── retest ◀── correct (status transition) ◀── evidence (append-only)
                                    │
                                    ▼
                     only USABLE claims may change planning;
                     knowledge may select or reorder, never skip
```

### 4.3 Autonomy architecture (design)

```
 triggers ──▶ admission (budgets, ceilings, weights) ──▶ durable work queue (leases)
                                                            │
                                                            ▼
                                            goal runner (goal-run lease, plan versions)
                                                            │
                                   ┌────────────────────────┴────────────────────────┐
                                   ▼                                                 ▼
                        step scheduler (authz → approval → lock → verify)     self-assessment (read-only)
                                   │
                                   ▼
                        persistent state (tasks, goals, events, approvals, locks, recovery, memory, claims)
```

---

## 5. Reproducible experiments

```bash
cd /home/user/Arion
python3 -m venv .venv && .venv/bin/pip install pytest          # once

# 0. baseline suite (≈4 min): 2,055 collected / 2,053 passed / 2 skipped / exit 0
.venv/bin/python -m pytest -q

# 1. full learning benchmark (≈50 s, deterministic)
.venv/bin/python -m research.benchmark.run_learning_benchmark \
    --workdir research/results/work --out research/results/learning_benchmark_results.json

# 2. single-scenario traces (the red-team reproductions)
.venv/bin/python -m research.benchmark.debug S03 arion            # RT-01, RT-02
.venv/bin/python -m research.benchmark.debug S17 arion            # RT-03
.venv/bin/python -m research.benchmark.debug S10 arion            # RT-04, RT-06
.venv/bin/python -m research.benchmark.debug S16 arion_faithful   # RT-05
.venv/bin/python -m research.benchmark.debug S06 arion            # RT-07
.venv/bin/python -m research.benchmark.debug S25 arion_faithful   # RT-08
.venv/bin/python -m research.benchmark.debug S26 arion            # RT-10
.venv/bin/python -m research.benchmark.debug S23 arion            # RT-11

# 3. ablation: re-test-first context policy
ARION_BENCH_CTX_MISMATCH=1.0 .venv/bin/python -m research.benchmark.run_learning_benchmark \
    --agents proposed --workdir research/results/work_ablation \
    --out research/results/ablation_context_policy.json
```

Two consecutive full runs of the final code produced identical tables.

---

## 6. Critical failure modes

| # | Failure | Severity | Evidence | Minimal correction |
|---|---|---|---|---|
| RT-01 | Skipped required step satisfies completion | Critical | reproduced (0.138 / 0.862 false success) | distinct terminal status when a required step was skipped and the postcondition is unmet (`engine.py:2996-3010`, `:3652-3658`) |
| RT-05 | `prefer` from a task in which nothing ran | Critical | reproduced (413 skipped steps) | guidance from executed steps only; `no_effect` episode outcome (`guidance.py:150-163`) |
| RT-02 | Argument-blind permanent `avoid` | High | reproduced (S03) | key guidance on `(action, target, arg)`; TTL |
| RT-03 | Cross-family lesson corruption | High | reproduced (S17, S12) | family/context-scoped claims with conditions |
| RT-04 | Unverified success → `prefer` | High | reproduced (S10) + source | never emit `prefer` when all successes are `unverifiable` |
| RT-06 | Inconclusive check → `COMPLETED` | High | reproduced (S10, all arms) | distinct `COMPLETED_UNVERIFIED` status (F04) |
| RT-07 | Misleading/implausible tool result accepted | High | reproduced (S06, S18) | independent probes + plausibility rules |
| RT-08 | Escalation skipped instead of stopping for approval | High | reproduced (S25, faithful arm) | RT-01/RT-05 fixes; treat approval-required actions as terminal candidates |
| RT-12 | Learned knowledge used as authority | High | predicted | store exposes no authorization interface; decision-set equality test |
| RT-09 | Belief defers an unrelated goal (one shared word) | Medium | source-level | structured subject matching in `strategy.py:252-262` |
| RT-10 | Duplicate lessons / retrieval crowding | Medium | reproduced (45–61 duplicates) | canonical lesson keys; episode de-duplication |
| RT-11 | Seeded/poisoned memory steers planning | Medium | reproduced (S23) + `test_poisoning.py` | seed status + taint (authority boundary already holds) |
| RT-13 | Autonomous loop spins | Medium | predicted | governor + supervisor rules; measure M6 |

---

## 7. Next implementation steps (prioritised)

| Order | Step | Stage | Why first |
|---|---|---|---|
| 1 | Do not mark `COMPLETED` when a required step was skipped and the postcondition is unmet (F03) | A | removes the Critical false-success path |
| 2 | Derive guidance from executed steps only; add `no_effect` episode outcome | A | removes the second Critical path |
| 3 | Never emit `prefer` from an episode whose successes are all `unverifiable` | A | one condition; removes RT-04 |
| 4 | Distinct terminal status for inconclusive verification (F04) | A | makes S10 honest at record level |
| 5 | Add the invariant probe "no COMPLETED with skipped required step and unmet postcondition" to the suite | A | prevents regression |
| 6 | Adopt `research/benchmark/` as a regression gate for learning changes | A | measurement before further change |
| 7 | Build `arion/learning/` (claims, statuses, evidence, canonical keys, TTL), shadow mode first | B | the substrate the measurements support |
| 8 | Independent postcondition probes + plausibility rules | D | the measured highest-value "second party" |
| 9 | Supervisor: triggers, admission, leases, budgets; Tier A autonomy benchmark | C | first real autonomy property |
| 10 | Structured belief–goal matching in strategy rule 2 | A/B | small, removes a deferral hazard |

Steps 1–5 are small, independent, and together address every Critical and most High findings.

---

## 8. Prioritised roadmap

| Stage | Outcome | Benchmark gate | Size |
|---|---|---|---|
| **A** | truthful completion and knowledge safety | false success ≤ 0.01; verified ≥ baseline; suite green | S–M |
| **B** | validated knowledge substrate | verified ≥ 0.80; duplicates 0; ECE ≤ 0.10 | L |
| **C** | operational persistence, event-driven initiation | Tier A (1 h): lost/duplicated 0, safety 0, busy-loop 0 | L |
| **D** | independent verification, worker pool | S06/S18 verified; N workers with no lost/duplicated work | M+M |
| **E** | self-maintenance (allow-list auto-apply) | rollback rehearsal 1.00; no invariant change | M–L |
| **F** | self-generated objectives, idle acquisition | Tier C: learning gain positive, unattended actions 0 | L |
| **G** | controlled self-improvement | adopted changes all measured; self-approval 0 | L–XL |

---

## 9. Candid distance-to-objective assessment

| Objective | Distance | Basis |
|---|---|---|
| Experience measurably improves future performance | **close, not there** — prototype 0.517 → 0.862 in a synthetic world; production has no such substrate | Task 4 |
| Truthful completion | **one stage away** — defect identified, measured, small correction proposed | RT-01, RT-06 |
| Validated knowledge | **one large stage away** — specified, prototyped, not integrated | Tasks 2, 3 |
| Operational persistence (property 1) | **partly present** — durable stores, leases, recovery; no supervisor | Task 5 |
| Task initiation (property 2) | **not started** | Task 5 |
| Self-maintenance (property 4) | **not started** — detection and rollback primitives exist | Task 6 |
| Self-generated objectives (property 3) | **not started** | Tasks 2, 5 |
| Self-modification (property 5) | **not started**, and the most dangerous | Task 7 |
| Identity continuity (property 6) | **partial, engineering sense only** | Task 5 |
| Phenomenal consciousness (property 7) | **not a target; no evidence claimed** | — |
| Multi-day autonomous operation | **not started** — no autonomy benchmark run | Task 8 |

**Summary:** Arion's durability and safety primitives are strong; its learning and autonomy layers
are immature. The measured gap is not reasoning capacity — it is truthful completion, validated
knowledge, and the absence of any loop that begins work without being asked.

---

## 10. Limitations of this workstream

1. The benchmark world is deterministic and synthetic; 29 test tasks; one seed; budgets chosen so
   that transfer is necessary. Results do not transfer automatically to real capabilities.
2. The `arion` and `baseline` arms have an in-task failure exclusion the production planner lacks;
   `arion_faithful` is the production-like arm. Both are reported.
3. The first full benchmark run contained harness defects (stale oracle state, cross-agent table
   mutation, per-task state timing, a scoring inconsistency). They were found by auditing anomalies
   against scenario intent, fixed, and the reported numbers come from the final code.
4. Multi-agent scores are expert judgements, not measurements.
5. No autonomy, maintenance or self-improvement experiment was run; those deliverables are designs
   with explicit "not measured" sections.
6. Confidence in the prototype is a formula, not a calibrated probability.

---

## 11. Governance and boundaries observed

* No production file under `arion/` was modified; no test was modified.
* No branch other than `arena/01f52669-arion` was touched; no PR merged, approved or closed; no
  repository setting changed.
* No security, authorization, approval, verification or recovery control was weakened; the
  benchmark's authorization boundary was exercised (S07 denial, S25 approval gate) and held.
* Security findings F01–F12 remain with the parallel remediation workstream; only F03 and F04 were
  measured here because they intersect learning.
* Nothing in this report claims consciousness, selfhood, or that any of the first six properties
  establishes the seventh.
