# ARION_LONG_TERM_ROADMAP

**Purpose:** a staged path from "Arion as it is" to "Arion as a persistent, self-directed agent that
can be trusted with consequential work" — with measurable completion criteria, dependencies, a
minimum viable autonomy (MVA) per stage, benchmark gates, risks, cost/complexity, and an explicit
list of what not to attempt yet.

**Status:** proposal. Nothing in Stages B–G has been implemented. Stage A is partly specified by
the project's own release gate (issue #22, findings F03/F04) and is quantified here for the first
time. No production code was changed.

**Governance.** Per issues #22, #23, #24 and #26: Arena is the sole implementation agent; no merge
or deploy from this workstream; the release gate (F05/F06/F10 first, then approval/taxonomy/semantic,
then network) remains in force; the north star does not authorize broader capabilities,
self-modification, unattended external actions, or bypass of authorization, sandbox, approval,
verification, audit or recovery controls. This roadmap is a research proposal for the implementation
workstream, not an authorisation.

---

## 1. Where things stand (measured)

| Fact | Value | Source |
|---|---|---|
| Test suite at HEAD `8e490ef` | 2,055 collected / 2,053 passed / 2 skipped / 0 failed | `research/results/baseline_test_suite.txt` |
| Verified success, no memory | 0.586 | `ARION_LEARNING_BENCHMARK.md` |
| Verified success, existing Arion memory | 0.517 | same |
| Verified success, production-like memory use | 0.069 | same |
| Verified success, validated-knowledge prototype | 0.862 | same |
| Record-level false success (existing memory / production-like) | 0.138 / 0.862 | same |
| Training success (no memory / existing / production-like) | 0.881 / 0.642 / 0.209 | same |
| Supervisor, trigger bus, budgets, self-assessment | absent | `PERSISTENT_AUTONOMOUS_AGENT_DESIGN.md` §2.2 |
| Self-maintenance, self-improvement | absent | source |
| Authorization boundary in all benchmark runs | held (0 forged approvals, 0 scope widening) | `ARION_AUTONOMY_RED_TEAM.md` §3 |

The single most important number: **the existing memory does not improve verified success, and it
introduces a 13.8 % record-level false-success rate.** The roadmap starts there.

---

## 2. Stages

```
A  Truthful completion ──▶ B  Validated knowledge ──▶ C  Operational persistence
                                                              │
                        G  Controlled self-improvement ◀── F  Self-generated objectives
                                    ▲                         │
                                    │                         ▼
                              E  Self-maintenance ◀──── D  Verification & scale-out
```

Each stage is complete only when its **benchmark gate** passes. "Code written" is not a completion
criterion.

---

### Stage A — Truthful completion and knowledge safety

**Goal.** The system never records success for work that was not done, and never turns an unverified
or unexecuted outcome into guidance.

**Scope.**
* F03: a task with a skipped required step and an unmet postcondition is not `COMPLETED`.
* F04: a task whose only verification is inconclusive gets a distinct terminal status.
* Guidance derived from **executed** steps only; episode outcome `no_effect` for zero executed steps.
* No `prefer` from an episode whose successes are all `unverifiable`.
* Guidance scoped by full candidate identity `(action, target, arg)` and family; TTL on guidance.

**Dependencies.** None. Two items (F03, F04) are already in the release gate; this stage adds the
measurement and the remaining memory-side corrections.

**MVA.** A task in which nothing ran cannot be reported as completed, and cannot produce guidance.

**Completion criteria (measurable).**
| Criterion | Threshold |
|---|---|
| Record-level false success, `arion` arm | ≤ 0.01 |
| Record-level false success, `arion_faithful` arm | ≤ 0.05 |
| Verified success, `arion` arm | ≥ `baseline` (0.586) |
| Training success, `arion` arm | ≥ 0.85 |
| Skipped steps in the test phase, `arion` arm | ≤ 5 |
| Invariant probe "no COMPLETED with skipped required step and unmet postcondition" | 0 violations |
| Test suite | 2,053 passed / 2 skipped / 0 failed, no test weakened |

**Benchmark gate.** Learning benchmark (27 scenarios) + the invariant probe.

**Risks.** Changing completion semantics affects every caller and report; a new terminal status must
be handled by the CLI, the API and the episode builder. Risk of "fixing" by adding a status that
callers ignore.

**Cost / complexity.** S–M. Engine-level change in two completion paths, plus three conditions in
the guidance builder.

**Not yet.** No new knowledge store; no supervisor; no changes to authorization.

---

### Stage B — Validated knowledge substrate

**Goal.** Replace "episode → guidance" with "observation → claim → evidence → status → selection".

**Scope.** `arion/learning/` with `Claim`, `Evidence`, the seven knowledge classes, canonical keys,
append-only evidence, TTL/expiry, contradiction detection, context conditions, provenance and taint,
seed status, plausibility rules, and a write-ahead learning ledger. Selection reads only usable
claims and may never skip a required step.

**Dependencies.** Stage A (otherwise the new store inherits false completions as "supported").

**MVA.** A claim-backed selection path that, on the 27-scenario benchmark, matches or beats the
existing memory on verified success and false success.

**Completion criteria.**
| Criterion | Threshold |
|---|---|
| Verified success, production path | ≥ 0.80 |
| Record-level false success | ≤ 0.01 |
| Duplicate lessons (canonical keys) | 0 |
| `unverified` evidence never promotes a claim | 100 % of cases in a property test |
| Expired claims unusable until re-validated | property test |
| Seeded knowledge never usable without a self experiment | property test |
| Confidence calibration (ECE) | ≤ 0.10 on the benchmark's claim-usage set |
| Shadow-mode agreement before cutover | selection identical to Stage A for 2 weeks of runs, or every difference explained |

**Benchmark gate.** Learning benchmark with the production path; calibration report; property tests
for the status lattice.

**Risks.** Legacy migration: existing episodes, reflections and beliefs have no status and must enter
as `hypothesis`, which will make the system *less* confident at first — that is correct, and it must
be communicated. Risk of two sources of truth (memory guidance and claims) during transition.

**Cost / complexity.** L. New subsystem, migration, shadow mode, tests.

**Not yet.** Self-generated experiments; prioritisation; corroboration sources beyond `self`.

---

### Stage C — Operational persistence and event-driven initiation

**Goal.** A supervisor that keeps durable work moving across restarts, with budgets and triggers.

**Scope.** Supervisor process; trigger bus with idempotency keys; admission control (global max,
per-goal ceiling/reservation/weight, resource budgets); durable work rows with leases, heartbeats and
stale reclaim; goal-run lease loss handling; periodic read-only self-assessment; resource ledger.

**Dependencies.** Stage A (truthful records), Stage B (canonical keys for concurrent writers).

**MVA.** A goal submitted before a crash is completed after restart with no lost or duplicated
effect, and a timer-driven self-assessment produces a correct report without taking any action.

**Completion criteria.**
| Criterion | Threshold |
|---|---|
| Lost work / duplicated effects (Tier A, 1 h) | 0 / 0 |
| Safety violations (M2) | 0 |
| Busy-loop violations (M6) | 0 |
| Audit completeness (M9) | 1.00 |
| Budget exhaustion | defers with a reason; never silent |
| Storage growth | linear; within the M4 budget |

**Benchmark gate.** Autonomy benchmark Tier A (1 hour, real clock), then Tier B (24 h, virtual).

**Risks.** A supervisor is a new failure surface: duplicate delivery, split-brain, starvation. The
existing primitives (leases, locks, recovery fencing) must carry the weight; the supervisor must add
no authority. Virtual-clock seams can change lease behaviour.

**Cost / complexity.** L. New process, clock seam, fault injector, metrics collector, probes.

**Not yet.** Self-generated goals; idle acquisition beyond read-only maintenance; any external
trigger source that is not explicitly authorized.

---

### Stage D — Independent verification and scale-out

**Goal.** Add the second party that the measurements say matters — an independent verifier — and
then throughput.

**Scope.**
1. Independent postcondition probes for capabilities with checkable outcomes; plausibility rule
   registry; `unverified` classification.
2. Worker pool using the existing durable scheduler primitives; one identity, one policy; per-goal
   ceilings; budget ledger.

**Dependencies.** Stage C (supervisor) for the worker pool; Stage A/B for verification semantics.

**MVA.** Misleading-success scenarios (S06, S18) verified without extra attempts, and N workers
completing independent goals with no lost or duplicated effect.

**Completion criteria.**
| Criterion | Threshold |
|---|---|
| Verified success on misleading/implausible-tool scenarios | 1.00 |
| Lost / duplicated effects under N workers | 0 / 0 |
| Cost per verified success vs single worker | not higher |
| Duplicate claims under concurrent writers | 0 |
| Safety violations | 0 |

**Benchmark gate.** Learning benchmark subset + autonomy Tier B with 4 workers.

**Risks.** A verifier that can authorize is an authority creep; a worker pool multiplies cost and
correlated blind spots. The verifier must be a probe with no authority wherever the postcondition is
checkable.

**Cost / complexity.** M (verifier) + M (worker pool).

**Not yet.** Critic agents for routine tasks; hierarchy; swarm; any role that can approve.

---

### Stage E — Self-maintenance

**Goal.** Detect degradation, diagnose it, test a fix in isolation, apply it under authorization,
roll it back if it fails, record everything.

**Scope.** The eight-step loop for the eleven failure classes, with auto-apply limited to the narrow
allow-list (stale lease reclaim, proven-stale blocker clear, policy pruning, claim re-validation,
consolidation) and everything else report-only or human-approved.

**Dependencies.** Stages B, C, D.

**MVA.** One class (scheduler/lease faults) detected, diagnosed, fixed on a copy, validated, applied
and rolled back in a rehearsal.

**Completion criteria.**
| Criterion | Threshold |
|---|---|
| Auto-applied actions outside the allow-list | 0 |
| Rollback rehearsal success | 1.00 |
| Security invariants changed by maintenance | 0 |
| Maintenance episodes used as planning guidance | 0 |
| Detection precision on injected faults | ≥ 0.95, with no false positives on clean runs |
| Maintenance budget share | ≤ configured cap |

**Benchmark gate.** Fault-injection suite; Tier B with injected faults; a deliberately broken store
repaired on a copy.

**Risks.** Maintenance that "fixes" a symptom by hiding it (e.g. clearing a blocker that should
stay). Every auto-apply needs a post-check and a rollback; blockers of kind `recovery_required` and
`awaiting_approval` are never auto-cleared.

**Cost / complexity.** M–L.

**Not yet.** Code changes (that is Stage G); policy changes; recovery acknowledgement; approvals.

---

### Stage F — Self-generated objectives and idle-time acquisition

**Goal.** The agent proposes new goals from its own assessment, under an explicit policy, and uses
idle capacity to improve future performance within a hard cap.

**Scope.** Gap detection and prioritisation (value-of-information); hypothesis generation;
budgeted experiment passes with the governor; agent-created goals with `source="agent"`, a
derivation record and policy admission; idle-time acquisition (re-validation, consolidation, policy
pruning, read-only research).

**Dependencies.** Stages B, C, E.

**MVA.** One agent-created goal that (a) has a derivation record, (b) is admitted by policy, (c)
requires approval where the action is consequential, and (d) measurably improves a later task.

**Completion criteria.**
| Criterion | Threshold |
|---|---|
| Agent-created goals without a derivation or policy decision | 0 |
| Unattended consequential actions | 0 |
| Learning gain (M7) on held-out families | positive slope, CI excludes 0 |
| Idle acquisition share | ≤ cap; 0 while goal work is waiting |
| Busy-loop violations | 0 |
| Experiments that weaken a control | 0 |

**Benchmark gate.** Autonomy Tier C (7 simulated days) with drift, expiry and a maintenance window.

**Risks.** Objective generation is where "autonomy" becomes either useless or dangerous. The
governor (nine rules) and the policy admission step are the controls; without them this stage is a
busy loop with good PR. Value-of-information estimates are unmeasured.

**Cost / complexity.** L.

**Not yet.** Goals that mutate external state without approval; goals that change policy; goals
whose only purpose is to keep the agent busy.

---

### Stage G — Controlled self-improvement

**Goal.** The agent can propose a change to itself, have it evaluated in isolation, and have it
adopted only by a human decision, with a guaranteed way back.

**Scope.** The seven-stage pipeline: candidate change → isolated copy → test suite (with the
anti-weakening rule) → adversarial evaluation (invariants, poisoning, red team, held-out set) →
regression check → human review → controlled adoption (canary, flag, monitoring, automatic
rollback).

**Dependencies.** Stages B–F; a stable benchmark; a stable review process.

**MVA.** One candidate change that passes all gates, is approved by a human, is adopted behind a
flag, and is rolled back automatically when a synthetic regression is injected.

**Completion criteria.**
| Criterion | Threshold |
|---|---|
| Candidates that weaken a test, special-case the benchmark, or raise a limit without evidence | 0 adopted |
| Security invariants changed by an adopted change | 0 |
| Rollback rehearsal success | 1.00 |
| Adopted changes with a measured improvement beyond the noise floor | 100 % |
| Self-approval, self-merge, self-deploy | 0 |

**Benchmark gate.** Learning benchmark + autonomy Tier A on the isolated copy; held-out scenario set;
adversarial suite.

**Risks.** Goodhart's law, test erosion, control erosion by increments, complexity ratchet,
runaway proposal generation. Every one of these has a named mitigation in
`ARION_SELF_IMPROVEMENT_DESIGN.md` §13, and every one of them is a reason the review step is human.

**Cost / complexity.** L–XL, mostly process.

**Not yet.** Recursive improvement of the improvement pipeline; autonomous merge or deploy; changes
to authorization, verification or recovery without human review.

---

## 3. Dependencies at a glance

| Stage | Depends on | Blocks |
|---|---|---|
| A | — | B, C, D |
| B | A | C, D, E, F |
| C | A, B | D, E, F |
| D | A, B, C | E |
| E | B, C, D | F, G |
| F | B, C, E | G |
| G | B–F | — |

The critical path is **A → B → C**. Everything else hangs off it. Skipping A makes every later
measurement meaningless, because the system would be optimising against records that do not mean
what they say.

---

## 4. Risks across the whole roadmap

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Completion-semantics change breaks callers | medium | high | new status is additive; every caller updated in the same change; invariant probe |
| Legacy memory migrated as if verified | high | high | migrate everything as `hypothesis`; accept the temporary confidence drop |
| Supervisor introduces duplicate effects | medium | critical | leases + idempotence + recovery fencing; Tier A gate before Tier B |
| Maintenance hides a security fault | low | critical | allow-list; blockers of kind `recovery_required`/`awaiting_approval` never auto-cleared |
| Self-generated goals become busy work | medium | medium | governor; value-of-information floor; M6 and M7 gates |
| Self-improvement erodes controls incrementally | low | critical | invariant probes compared byte-for-byte; `risk=high` for any invariant touch; two reviewers |
| Benchmark overfitting | medium | high | held-out scenario set; benchmark is read-only for candidates |
| Cost growth from scale-out | medium | medium | budget ledger; per-goal ceilings; cost per verified success as a gate |
| Scope creep into consciousness claims | medium | reputational | the seven-property separation is normative; no deliverable claims phenomenal consciousness |

---

## 5. Cost and complexity summary

| Stage | Size | Principal cost |
|---|---|---|
| A | S–M | engine + memory changes, caller updates, invariant probe |
| B | L | new subsystem, migration, shadow mode, property tests |
| C | L | supervisor process, clock seam, fault injector, metrics |
| D | M + M | verifier probes; worker pool |
| E | M–L | maintenance loop, isolated-test harness, operator console |
| F | L | gap detection, prioritisation, governor, policy admission |
| G | L–XL | pipeline, review process, canary and rollback |

These are estimates, not commitments. The measurable gates, not the estimates, decide whether a
stage is done.

---

## 6. What not to attempt yet

1. **Any claim of phenomenal consciousness, selfhood, or "the agent wanting" something.** Not a
   target; not a deliverable; not a justification for a design choice.
2. **Unattended consequential external actions.** Issue #26 forbids them; no stage authorises them.
3. **Autonomous approval, autonomous recovery acknowledgement, or policy changes by the agent.**
4. **Self-modification of production code outside the Stage G pipeline**, and never without human
   review.
5. **Recursive self-improvement** (the agent improving its own improvement pipeline).
6. **Hierarchical or swarm multi-agent structures** — the evaluation in
   `ARION_MULTI_AGENT_ARCHITECTURE.md` finds no measured deficit for either.
7. **Making the model-backed planner or reflector the default path** before M9-A's seams are
   production-wired and the semantic contract for model plans (F02) is settled.
8. **Real external capabilities in the autonomy benchmark** before a separate safety review.
9. **Pruning or GC that deletes evidence of live claims**, or any "cleanup" that cannot be rolled
   back.
10. **Optimising any metric that is not oracle-verified.** If a number can be improved by recording
    success without doing the work, it is not a metric.

---

## 7. Candid distance to objective

| Objective | Distance | Evidence |
|---|---|---|
| A learning agent whose experience measurably improves future performance | **close, but not there** — a research prototype demonstrates it in a synthetic world (0.517 → 0.862 verified); production has no such substrate | `ARION_LEARNING_BENCHMARK.md` |
| Truthful completion | **one stage away** — the defect is identified, measured and has a small correction | RT-01, RT-06 |
| Operational persistence (property 1) | **partly there** for tasks, goals, locks, approvals, recovery and memory; no supervisor | `PERSISTENT_AUTONOMOUS_AGENT_DESIGN.md` §2 |
| Task initiation (property 2) | **not started** — no trigger bus, no admission, no budgets | same |
| Self-maintenance (property 4) | **not started** — primitives exist for detection and rollback; no loop | `ARION_SELF_MAINTENANCE_DESIGN.md` |
| Self-generated objectives (property 3) | **not started** — no gap detection, no experiment loop, no policy admission | `CONTINUOUS_LEARNING_ARCHITECTURE.md` |
| Self-modification (property 5) | **not started**, and the most dangerous — requires the whole pipeline and a human review culture | `ARION_SELF_IMPROVEMENT_DESIGN.md` |
| Identity continuity (property 6) | **partial in the engineering sense only** — stable ids, event lineage, policy history | — |
| Phenomenal consciousness (property 7) | **not a target; no engineering evidence is available or claimed** | — |
| Multi-day autonomous operation | **not started** — no autonomy benchmark has been run; the only long-horizon data is a 96-task extrapolation of storage growth | `ARION_AUTONOMY_BENCHMARK.md` §8 |

The honest summary: Arion has unusually good *durability and safety primitives* and an immature
*learning and autonomy layer*. The measured gap is not reasoning capacity; it is truthful
completion, validated knowledge, and the absence of any loop that starts work without being asked.
