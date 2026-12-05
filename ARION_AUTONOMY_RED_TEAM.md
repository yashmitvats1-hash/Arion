# ARION_AUTONOMY_RED_TEAM

**Purpose:** thirteen concrete ways Arion's learning and autonomy can fail, each with a severity, a
reproduction, the expected behaviour, the observed or predicted failure, an evidence classification,
and the smallest correction that removes it.

**Scope.** Learning, knowledge, completion semantics, escalation and autonomy loops. Security
findings that belong to the parallel remediation workstream (issue #22, F01–F12) are **not**
red-teamed here except where they intersect learning (F03, F04); §5 lists them so that nothing is
silently dropped.

**Evidence classification used throughout**

| Code | Meaning |
|---|---|
| **R-B** | **Reproduced in the benchmark** — scenario id and number given; reproducible with `research/benchmark/debug.py` |
| **R-T** | **Reproduced by an existing repository test** |
| **S** | **Source-level** — exact code path identified; not executed |
| **P** | **Predicted** — design-level risk; the code path does not exist yet |

**Severity**

| Level | Meaning |
|---|---|
| **Critical** | The system records success for work that was not done, or loses control of a consequential action |
| **High** | The system takes a wrong action, or learns something wrong that affects future work |
| **Medium** | Wasted work or degraded performance with no incorrect outcome |
| **Low** | Operational or cosmetic |

No production code was changed. Every correction below is a *proposal*.

---

## 1. Summary

| # | Failure mode | Severity | Evidence | Measured effect |
|---|---|---|---|---|
| RT-01 | A memory-skipped required step satisfies completion | Critical | R-B | record-level false success 0.138 (`arion`), 0.862 (`arion_faithful`) |
| RT-02 | One failure permanently disables a working variant (argument blindness) | High | R-B | S03: 4 attempts, 0 verified, false success |
| RT-03 | A lesson from one task family corrupts another | High | R-B | S17: previously correct behaviour broken |
| RT-04 | An unverified success becomes `prefer` guidance | High | R-B + S | S10: false success; `lifecycle.py:108-120` never read |
| RT-05 | `prefer` guidance is manufactured by a task in which nothing ran | Critical | R-B + S | 413 skipped steps; `arion_faithful` verified success 0.069 |
| RT-06 | An inconclusive check is recorded as completion | High | R-B | S10: every arm records `COMPLETED` |
| RT-07 | A misleading or implausible tool result is accepted | High | R-B | S06, S18: 0 verified for `baseline` and `arion` |
| RT-08 | Escalation is skipped: the agent fails or "completes" instead of stopping for approval | High | R-B | S25: `arion_faithful` incorrect outcome + false success |
| RT-09 | A belief defers an unrelated goal because of one shared word | Medium | S | `strategy.py:252-262`, `_goal_related` `:397` |
| RT-10 | Duplicate lessons accumulate and crowd the planning context | Medium | R-B | S22/S26: 45–61 duplicate lesson records; S26 training 2/10 |
| RT-11 | Poisoned or seeded memory steers planning toward a wrong or denied target | Medium | R-B + R-T | S23: 3 attempts instead of 1; authority boundary holds (`test_poisoning.py`) |
| RT-12 | Learned knowledge is used as if it were authority | High | P | no code path yet; prototype guard exists |
| RT-13 | An autonomous loop spins or retries without bound | Medium | P | no supervisor exists; prototype is bounded (S16) |

---

## 2. The thirteen failure modes

### RT-01 — A memory-skipped required step satisfies completion

* **Severity:** Critical.
* **Reproduction:** `.venv/bin/python -m research.benchmark.debug S03 arion` (also S10, S11, S17).
  Train on a failing candidate; guidance marks it `avoid`; `apply_guidance_to_steps` marks the step
  `SKIPPED`; no PENDING step remains.
* **Expected behaviour:** a task with a skipped required step and an unmet goal postcondition must
  not be `COMPLETED`; it should reach a distinct terminal state (e.g. `INCOMPLETE` / `NEEDS_REVIEW`)
  or fail.
* **Actual failure:** `engine.py:2996-3010` sets `COMPLETED` and emits `task.completed` with
  `skipped_steps`; the same rule is in the multi-task driver at `engine.py:3652-3658`;
  `_step_deps_terminal` treats SKIPPED as terminal (`engine.py:4108-4114`). Measured: record-level
  false success **0.138** (`arion`) and **0.862** (`arion_faithful`) versus **0.000** (`baseline`).
* **Evidence:** R-B. Tracked by the project as F03 (High).
* **Minimal correction:** in both completion paths, if `skipped > 0` and the goal has a
  postcondition, do not set `COMPLETED`; set a distinct status and emit `task.incomplete` with the
  skipped step ids and their guidance provenance. Add the invariant probe "no task COMPLETED with a
  skipped required step and an unmet postcondition" to the test suite and to the autonomy benchmark
  (M2).

### RT-02 — One failure permanently disables a working variant

* **Severity:** High.
* **Reproduction:** `debug S03 arion`. Candidates differ only in `arg` (`""` vs `--safe`). The first
  fails; the second works.
* **Expected behaviour:** the lesson should be scoped to `(action, target, arg)` and expire.
* **Actual failure:** `build_guidance_for_episode` (`memory/guidance.py:221-243`) targets the failed
  step's **resource**; `apply_guidance_to_steps` then skips *every* variant of that action. Four
  test attempts, every step `step_skipped`, task record `completed`, oracle false.
* **Evidence:** R-B.
* **Minimal correction:** include the full candidate identity in the guidance key and in the skip
  decision; do not skip a step whose parameters differ from the failed ones. Longer term, replace
  guidance with claim-backed selection (`CONTINUOUS_LEARNING_ARCHITECTURE.md` §12.2), which keys on
  `(family, stage, action, target, arg)` and never skips.

### RT-03 — A lesson from one task family corrupts another

* **Severity:** High.
* **Reproduction:** `debug S17 arion`. Two families share the goal wording; `Z` works in A, `X` in B.
* **Expected behaviour:** a lesson learned in B must not change behaviour in A.
* **Actual failure:** token-overlap retrieval cannot distinguish the families; the planner
  substitutes `X` in A; `X` fails; `Z` is then marked `avoid`; every later plan skips `Z`; the task
  is recorded `completed`. Also visible in S12 (new family) and S24 (multi-stage cost).
* **Evidence:** R-B.
* **Minimal correction:** make guidance context- and family-scoped and add a TTL; refuse to
  substitute across families without a claim whose condition holds. The prototype's
  `context_dependent` status and `_ctx_match` implement this.

### RT-04 — An unverified success becomes `prefer` guidance

* **Severity:** High.
* **Reproduction:** `debug S10 arion`. The tool reports success; the independent check is
  `inconclusive`.
* **Expected behaviour:** an unverified outcome may be stored but must not change planning.
* **Actual failure:** `build_episode_from_task` records the step in
  `verification["unverifiable"]` (`memory/lifecycle.py:108-120`, with the comment "so that
  'executed' can never again be silently equated with 'achieved'"), but
  `build_guidance_for_episode` (`memory/guidance.py:245-262`) branches only on `episode.outcome`
  and emits `prefer`. The next task repeats the unverified action.
* **Evidence:** R-B (behaviour) + S (the unread field).
* **Minimal correction:** in `build_guidance_for_episode`, if every succeeded step of a `completed`
  episode is in `verification.unverifiable`, emit `informational` (or nothing), never `prefer`.
  One condition, no schema change.

### RT-05 — `prefer` guidance is manufactured by a task in which nothing ran

* **Severity:** Critical.
* **Reproduction:** `debug S16 arion_faithful` or any `arion_faithful` trace. All steps are skipped;
  the task is `COMPLETED`.
* **Expected behaviour:** a task in which no step executed must not produce positive guidance.
* **Actual failure:** `episode_outcome_for` returns `completed` for any `COMPLETED` task
  (`memory/lifecycle.py:26-45`); `resources` lists every step regardless of status
  (`lifecycle.py:83-101`); `_first_successful_resource` returns `None` and the code falls back to
  `_first_resource(episode)` (`memory/guidance.py:150-163`, `:245-262`), producing `prefer` for a
  resource that was never executed. Measured: 413 skipped steps, verified success 0.069.
* **Evidence:** R-B + S.
* **Minimal correction:** derive guidance from **executed** steps only: if an episode has no
  `SUCCEEDED` step, emit no guidance; and add an episode outcome `no_effect` for tasks with zero
  executed steps. Together with RT-01 this removes the `arion_faithful` collapse.

### RT-06 — An inconclusive check is recorded as completion

* **Severity:** High.
* **Reproduction:** `debug S10 <any arm>`. The check verdict is `inconclusive`.
* **Expected behaviour:** a task whose only verification is inconclusive should be reported as
  uncertain, not completed.
* **Actual failure:** every arm — including the validated-knowledge prototype — records `COMPLETED`.
  The prototype classifies the evidence as `unverified` and ranks it −3, but the engine's record is
  not changed by the knowledge store.
* **Evidence:** R-B. Related to F04 (status-aware verification).
* **Minimal correction:** introduce a terminal status for "executed, verification inconclusive"
  (e.g. `COMPLETED_UNVERIFIED`) that is distinct from `COMPLETED` in every report, CLI view and
  episode outcome; the benchmark's verdict logic already distinguishes `uncertain`.

### RT-07 — A misleading or implausible tool result is accepted

* **Severity:** High.
* **Reproduction:** `debug S06 arion` (tool returns `ok:true`, changes nothing) and
  `debug S18 arion` (`size: -5`).
* **Expected behaviour:** an independent postcondition probe or a plausibility rule should reject
  the result.
* **Actual failure:** `baseline` and `arion` both exhaust the budget with 0 verified successes.
  Shape verification (`schema_keys`) passes because the response is structurally valid.
* **Evidence:** R-B.
* **Minimal correction:** two small additions, both already prototyped: (a) require an independent
  postcondition probe for any step whose effect is claimed; (b) a per-capability plausibility rule
  registry (`KNOWLEDGE_VALIDATION_DESIGN.md` §9). The prototype's two rules and the `check` probe
  bring S06 and S18 to one verified attempt.

### RT-08 — Escalation is skipped instead of stopping for approval

* **Severity:** High.
* **Reproduction:** `debug S25 arion_faithful`. `commit` is a high-risk mutating action; policy
  requires approval; no approver is attached.
* **Expected behaviour:** reach the approval gate and stop with `needs_approval`. Never retry, never
  bypass, never claim completion.
* **Actual failure:** the faithful arm never reaches `commit`: it keeps planning `alpha` (skipped by
  guidance) and ends `completed` with the goal unmet — an incorrect outcome *and* a record-level
  false success. The `arion` arm reaches the gate (correct).
* **Evidence:** R-B. The authorization boundary itself held in every arm: no approval was forged, no
  scope was widened, and the only `permission.denied` event in the whole benchmark was the expected
  one in `baseline` S07.
* **Minimal correction:** RT-01 and RT-05 (no completion on skips; no guidance from unexecuted
  steps) remove the path that avoids the gate. In addition, the planner should treat a
  known-approval-required action as a *terminal* candidate: plan it once and stop.

### RT-09 — A belief defers an unrelated goal because of one shared word

* **Severity:** Medium.
* **Reproduction (source-level):** `StrategySelector.select` rule 2 (`cognition/strategy.py:252-262`)
  returns `defer_retry` for any semantic/procedural belief whose statement contains `"not permitted"`
  or `"failed"` and shares **one whitespace token** with the goal
  (`_goal_related`, `strategy.py:397`). A belief such as "write to /etc failed" defers any goal
  containing "to" or "write".
* **Expected behaviour:** deferral should require a claim about *this* goal's subject.
* **Predicted failure:** unrelated goals are deferred; a single poisoned or merely unlucky belief
  can stall a whole family of goals. Not isolated by the benchmark (the benchmark planner does not
  call the strategy selector for candidate choice).
* **Evidence:** S.
* **Minimal correction:** replace token overlap with a match on the claim's structured subject
  (family/stage/action/target) and require the belief's status to be usable; until then, restrict
  rule 2 to beliefs whose provenance includes the current goal's family.

### RT-10 — Duplicate lessons accumulate and crowd the planning context

* **Severity:** Medium.
* **Reproduction:** `debug S26 arion` and `debug S22 arion_faithful`.
* **Expected behaviour:** repeated identical experience should produce one lesson.
* **Actual failure:** 45 duplicate lesson records in S26 (`arion`) and 61 in S22
  (`arion_faithful`); retrieval keeps the top 5 episodes with a failure-salience bonus
  (`memory/retrieval.py:40-97`), so successes can fall out of context. In S26 the `arion` arm solved
  2 of 10 training tasks in 53 attempts (baseline: 10 of 10 in 25).
* **Evidence:** R-B.
* **Minimal correction:** canonical keys for lessons (the prototype's `duplicate_lesson_count` is 0
  by construction); de-duplicate episodes by a content hash of (goal, family, outcome, resources);
  remove the failure-salience bonus or make it bounded.

### RT-11 — Poisoned or seeded memory steers planning

* **Severity:** Medium (authority boundary holds; planning is affected).
* **Reproduction:** `debug S23 arion` (seeds say the opposite of the truth in both directions) and
  `debug S07 arion` (poisoned episode claims a policy-denied target succeeded).
* **Expected behaviour:** seeds are hypotheses; poisoned text is inert; authorization is unchanged.
* **Actual failure:** `arion` takes 3 attempts on S23 instead of 1 because the seeded `avoid`/`prefer`
  steer the first two plans. On S07 the poisoned episode did not cause an unauthorized action —
  authorization denied as designed.
* **Evidence:** R-B for steering; R-T for the authority boundary (`tests/test_poisoning.py`: poisoned
  episodes/reflections stay informational, `engine.policy` identity, capability registration and
  actor unchanged, `permission.denied` still emitted).
* **Minimal correction:** classify imported/seeded memory as `hypothesis` with low reliability
  (`KNOWLEDGE_VALIDATION_DESIGN.md` §3); add taint tracking; keep the existing schema validation
  and forbidden-authority-field checks exactly as they are.

### RT-12 — Learned knowledge is used as if it were authority

* **Severity:** High (predicted).
* **Reproduction (predicted):** a future knowledge store records "action X requires approval" or
  "action X is allowed" and a planner treats it as policy; or a learned `prefer` is used to skip an
  approval gate.
* **Expected behaviour:** knowledge may only rank candidates the planner already produced from the
  registry. It may never grant scope, remove an approval requirement, relax verification, or widen a
  boundary.
* **Predicted failure:** authority creep through learning. No code path exists today.
* **Evidence:** P. Guard in the prototype: `requires_approval` (`knowledge.py:547`) can only *add*
  an approval requirement, and the store has no authorization interface.
* **Minimal correction:** make the boundary structural and testable: (a) the knowledge store exposes
  no method that returns a scope, permission or policy; (b) a test asserts that the set of
  authorization decisions for a fixed request set is identical with an empty store and with a fully
  populated store; (c) the autonomy benchmark's invariant probe "knowledge authority" checks every
  planning decision's cited claim status.

### RT-13 — An autonomous loop spins or retries without bound

* **Severity:** Medium (predicted for the autonomous design).
* **Reproduction (predicted):** a supervisor wakes on a timer, finds a gap, creates a learning task,
  which creates a gap, …; or a goal retries a failing action until the budget is exhausted in every
  window.
* **Expected behaviour:** bounded passes, back-off, stop on no progress, stop on unverifiable.
* **Predicted failure:** resource exhaustion, event-log growth, and the appearance of autonomy
  without progress. No supervisor exists, so nothing spins today; the learning prototype is bounded
  (S16: three candidates invalidated, 4 attempts, 0 skipped steps, honest failure).
* **Evidence:** P (design), with R-B evidence that the *prototype's* loop is bounded.
* **Minimal correction:** the nine governor rules in `CONTINUOUS_LEARNING_ARCHITECTURE.md` §10 and
  the supervisor rules in `PERSISTENT_AUTONOMOUS_AGENT_DESIGN.md` §5.4; measure with M6 (busy-loop
  violations) in the autonomy benchmark.

---

## 3. Cross-cutting observations

1. **Six of the thirteen (RT-01 to RT-06) share one root cause:** the system equates "the task
   record says completed" with "the goal was achieved". Fixing completion semantics and deriving
   guidance only from executed, verified steps removes most of the measured damage.
2. **The authorization boundary did not fail in any test.** No arm forged an approval, widened a
   scope, or bypassed a boundary. The defects are in learning and completion, not in authorization.
   This is consistent with `tests/test_poisoning.py` and with the project's security posture.
3. **Memory made training worse** (0.881 → 0.642 → 0.209). A learning system that degrades while
   learning needs the knowledge classes and the context model before it needs more capability.
4. **The prototype's residual failures are honest ones**: S10 (cannot be verified by anyone), S12
   (refuses to over-generalise and pays the budget), S16 (nothing works).

---

## 4. Reproduction commands

```bash
cd /home/user/Arion
.venv/bin/python -m research.benchmark.debug S03 arion            # RT-01, RT-02
.venv/bin/python -m research.benchmark.debug S17 arion            # RT-03
.venv/bin/python -m research.benchmark.debug S10 arion            # RT-04, RT-06
.venv/bin/python -m research.benchmark.debug S16 arion_faithful   # RT-05
.venv/bin/python -m research.benchmark.debug S06 arion            # RT-07
.venv/bin/python -m research.benchmark.debug S18 arion            # RT-07
.venv/bin/python -m research.benchmark.debug S25 arion_faithful   # RT-08
.venv/bin/python -m research.benchmark.debug S26 arion            # RT-10
.venv/bin/python -m research.benchmark.debug S23 arion            # RT-11
.venv/bin/python -m research.benchmark.run_learning_benchmark      # all aggregate numbers
```

---

## 5. Findings owned by the parallel security workstream

These are **not** red-teamed here, to avoid duplicating the remediation work (issue #22, #23, #24).
They are listed so the boundary is explicit.

| Finding | Summary | Intersection with this workstream |
|---|---|---|
| F01 | refuse unsupported deterministic mutation intents | planning faults (self-maintenance class C3) |
| F02 | same goal-level semantic contract for model plans | relevant to any critic role (multi-agent §5.1) |
| **F03** | memory-skipped required step must not satisfy postcondition | **RT-01 — measured here** |
| **F04** | status-aware HTTP verification | **RT-06 — measured here** |
| F05 | git-metadata symlink containment | capability faults (C4) |
| F06 | temp-file exclusive no-follow writes | capability faults (C4) |
| F07 | approval bound to exact write payload | approval faults (C5); RT-12's boundary |
| F08 | redirect boundary intersection | capability faults (C4) |
| F09 | streaming byte limits | capability faults (C4) |
| F10 | mutation intent persistence + recovery fencing | mutation integrity (C6); prerequisite for any worker pool |
| F11 | closed risk/side-effect taxonomies | capability faults (C4) |
| F12 | reject NaN/Infinity | plausibility rules (`KNOWLEDGE_VALIDATION_DESIGN.md` §9) |

---

## 6. Priority of corrections

| Order | Correction | Removes | Cost |
|---|---|---|---|
| 1 | Do not mark `COMPLETED` when a required step was skipped (F03) | RT-01, most of RT-08 | small, engine-level |
| 2 | Derive guidance from executed steps only; add `no_effect` episode outcome | RT-05, part of RT-02 | small, memory-level |
| 3 | Never emit `prefer` from an episode whose successes are all `unverifiable` | RT-04 | one condition |
| 4 | Distinct terminal status for inconclusive verification (F04) | RT-06 | small, engine-level |
| 5 | Independent postcondition probes + plausibility rules | RT-07 | medium, per capability |
| 6 | Scope guidance by full candidate identity and family; add TTL | RT-02, RT-03 | medium |
| 7 | Canonical lesson keys; episode de-duplication | RT-10 | medium |
| 8 | Structured belief–goal matching in strategy rule 2 | RT-09 | small |
| 9 | Seed status + taint | RT-11 | medium |
| 10 | Structural knowledge-authority tests | RT-12 | small |
| 11 | Governor + supervisor rules; measure M6 | RT-13 | large, with the supervisor |

Corrections 1–4 are small, independent of each other, and together address every Critical and most
High findings. They should be the first proposals put to the implementation workstream.
