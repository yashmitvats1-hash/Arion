# CONTINUOUS_LEARNING_ARCHITECTURE

**Purpose:** a learning architecture for Arion in which *only validated knowledge may change
planning*, every other belief is a hypothesis to be tested, every experiment is budgeted, and the
loop cannot run without a trigger or a bound.

**Status of this document:** design specification, with a **reduced reference implementation that
has been measured** (`research/benchmark/knowledge.py`, results in `ARION_LEARNING_BENCHMARK.md`).
Sections marked **[measured]** describe behaviour that was executed; sections marked **[design]**
describe intended behaviour that has not been implemented or measured. No production code was
changed.

---

## 1. What problem this solves

From `ARION_LEARNING_AUDIT.md`, the existing loop fails in five specific ways:

1. A lesson is context-free, argument-blind and permanent (`memory/guidance.py:181-264`).
2. An unverified success becomes `prefer` guidance (`memory/lifecycle.py:108-120` is never read).
3. A task in which nothing ran can manufacture `prefer` guidance (§4.3 of the audit).
4. There is no contradiction detection; belief identity is an exact statement string.
5. Learning only starts from terminal tasks of submitted goals; nothing explores.

The architecture below replaces "episode → guidance" with
"**observation → claim → experiment → evidence → status → planning input**".

---

## 2. Design principles

| # | Principle | Consequence |
|---|---|---|
| P1 | **Knowledge never authorizes.** | The store can rank candidates and propose experiments. It cannot grant scope, approve, or bypass a boundary. Authorization stays in `arion/orchestration/authz.py` and `capabilities/registry.py`. |
| P2 | **Status gates use, not storage.** | Everything may be stored; only `supported`, `corroborated`, and `context_dependent` (condition satisfied) may change a plan. |
| P3 | **Evidence is append-only.** | Contradictions are never deleted; they change status. |
| P4 | **One claim per logical subject+predicate.** | Canonical keys make duplicate lessons impossible by construction, not by convention. |
| P5 | **A single success is a hypothesis.** | Two independent supporting experiments, no contradiction → `supported`. |
| P6 | **Unverified is not success.** | A tool that reports success with no independent check yields `unverified`, which is *less* trusted than an untested candidate when verification is known to be unavailable. |
| P7 | **Everything expires.** | Every claim has a TTL; an expired claim is unusable until re-validated. |
| P8 | **Bounded by construction.** | Every stage has a hard budget; the loop has a governor with a stop condition; idle time is a resource with a ceiling, not a mandate. |
| P9 | **Crash-safe learning.** | A write-ahead intent ledger is written before an experiment; replay after a crash is idempotent. |
| P10 | **Explainable.** | Every planning change names the claim key, status and evidence ids that caused it. |

---

## 3. Lifecycle

```
                         ┌──────────────────────────────────────────────┐
                         │                 TRIGGER                      │
                         │  task outcome · operator seed · world change │
                         │  · explicit "learn about X" · idle budget    │
                         └──────────────────────┬───────────────────────┘
                                                ▼
   ┌───────────┐   ┌──────────┐   ┌────────────┐   ┌────────────┐   ┌──────────┐
   │ 1 OBSERVE │──▶│ 2 GAP    │──▶│ 3 HYPOTH-  │──▶│ 4 EXPERIMENT│──▶│5 EVALUATE│
   │           │   │          │   │   ESIS     │   │  (budgeted)│   │          │
   └───────────┘   └──────────┘   └────────────┘   └────────────┘   └────┬─────┘
        ▲              │ no gap            │ deduped     │ no budget     │
        │              ▼                   ▼             ▼               │
        │           (stop)             (stop)         (stop)             │
        │                                                                   │
        │            ┌────────────┐   ┌────────────┐   ┌────────────┐       │
        └────────────│ 9 CONSOL-  │◀──│ 8 VALIDATE │◀──│ 7 RETEST   │◀──────┤
                     │   IDATE    │   │            │   │            │       │
                     └────────────┘   └────────────┘   └─────┬──────┘       │
                                                              │              ▼
                                                        ┌────────────┐   ┌──────────┐
                                                        │ 6 CORRECT  │◀──│ evidence │
                                                        │ (revise)   │   │  record  │
                                                        └────────────┘   └──────────┘
```

Stage contract (each stage has one input, one output, one stop condition):

| # | Stage | Input | Output | Stop condition |
|---|---|---|---|---|
| 1 | **Observe** | task record + events + tool observations + world state | `Observation` records | none (always runs on a trigger) |
| 2 | **Gap** | observations + current claims | `Gap` (unknown / uncertain / expired / contradicted / unverifiable) | no gap, or gap value ≤ cost |
| 3 | **Hypothesis** | gap | `Claim(status=hypothesis)` | duplicate of an existing claim, or hypothesis budget exhausted |
| 4 | **Experiment** | hypothesis + candidates + budget | executed attempt with intent ledger row | budget exhausted, or no safe candidate |
| 5 | **Evaluate** | attempt result + independent check | `Evidence(kind, supports, source, context)` | check unavailable → `unverified` |
| 6 | **Correct** | evidence | status transition, condition, revision | — |
| 7 | **Retest** | contradicted / expired / context-changed claims | new evidence | retest budget; invalidated after 2 failed re-tests |
| 8 | **Validate** | claim + independent corroboration or re-derivation | `corroborated` or unchanged | no corroborator available |
| 9 | **Consolidate** | supported claims | compact summaries; storage GC of expired evidence | — |

The loop is **not** a `while True`. It is a single pass per trigger, and every pass is bounded by
the governor in §10.

---

## 4. Data structures

Implemented in `research/benchmark/knowledge.py` (research prototype) — reproduced here because
they are the normative shape for a production implementation.

```python
class Status(str, Enum):
    HYPOTHESIS         = "hypothesis"          # asserted, untested
    SUPPORTED          = "supported"           # >=2 independent supporting experiments
    CORROBORATED       = "corroborated"        # supported + independent non-self source
    CONTEXT_DEPENDENT  = "context_dependent"   # holds only under `condition`
    CONTRADICTED       = "contradicted"        # contradicting evidence, not yet re-tested
    INVALIDATED        = "invalidated"         # contradicted and re-tested >=2 times
    EXPIRED            = "expired"             # TTL elapsed; unusable until re-validated
    UNVERIFIED         = "unverified"          # tool said success, nothing confirmed it

USABLE   = {SUPPORTED, CORROBORATED}
NEGATIVE = {CONTRADICTED, INVALIDATED}

@dataclass
class Evidence:
    kind: str            # experiment | observation | seed | corroboration | unverified
    supports: bool
    source: str          # self | seed:<id> | tool:<action> | operator
    context: dict        # the context dimensions observed during the attempt
    tick: int
    detail: str = ""

@dataclass
class Claim:
    key: str             # canonical: kind|family|stage|action|target|arg  (one per subject+predicate)
    kind: str            # outcome | general | observation | requirement
    family: str
    subject: dict
    predicate: str       # e.g. "achieves_postcondition"
    value: Any
    evidence: list[Evidence]     # append-only, de-duplicated
    context: dict               # context of the most recent supporting evidence
    condition: dict             # for CONTEXT_DEPENDENT: the dimension that must hold
    created_tick: int
    updated_tick: int
    expires_tick: int | None    # TTL
    retests: int
    status: Status
    confidence: float
```

Canonical keys (`knowledge.py:128-142`) — the mechanism that makes duplicate lessons impossible:

```
outcome_key      = "outcome|<family>|<stage>|<action>|<target>|<arg>"
general_key      = "general|<family>|<stage>|<action>|<arg>"      # target-agnostic
observation_key  = "observation|<family>|<action>|<target>|<obs_key>"
requirement_key  = "requirement|<family>"
```

Write-ahead learning ledger (`research_learning_ledger`): `(task_id, family, context, stages, tick,
done)`. `record_intent` before the experiment, `mark_done` after the evidence is durable;
`pending_intents` drives replay after a crash; `forget_tick(t)` removes everything learned at a
tick, which is how the benchmark injects a crash.

**[design]** Production additions: `ExperimentPlan`, `Gap`, `BudgetLedger`, and a `claim_events`
audit table so that every status transition is an event, not a silent UPDATE.

---

## 5. Interfaces

```python
class Observer(Protocol):
    def observe(self, task: Task, events: list[AuditEvent]) -> list[Observation]: ...

class GapDetector(Protocol):
    def gaps(self, observations: list[Observation], store: KnowledgeStore) -> list[Gap]: ...

class HypothesisGenerator(Protocol):
    def propose(self, gap: Gap, store: KnowledgeStore) -> Claim | None: ...

class ExperimentPlanner(Protocol):
    def plan(self, claim: Claim, candidates: list[Candidate],
             budget: Budget) -> ExperimentPlan | None: ...

class Evaluator(Protocol):
    def evaluate(self, plan: ExperimentPlan, result: AttemptResult) -> Evidence: ...

class KnowledgeStore(Protocol):
    def get(self, key: str) -> Claim | None: ...
    def usable(self, claim: Claim, ctx: dict, tick: int) -> bool: ...
    def record_outcome(self, family, stage, candidate, *, supports, kind, source,
                       context, tick, detail) -> Claim: ...
    def choose(self, family, stage, candidates, ctx, tick) -> Candidate | None: ...
    def record_intent(self, task_id, family, context, stages, tick) -> None: ...
    def mark_done(self, task_id: str) -> None: ...
    def pending_intents(self) -> list[dict]: ...

class Consolidator(Protocol):
    def consolidate(self, store: KnowledgeStore, tick: int) -> list[ConsolidationRecord]: ...
```

Integration seams in Arion (proposed, not implemented):

| Stage | Existing seam | Proposed addition |
|---|---|---|
| Observe | `memory/lifecycle.py:51` `build_episode_from_task` | keep the episode as the *raw* record; add `Observation` extraction that reads `verification.unverifiable` |
| Gap | — | new `arion/learning/gaps.py` |
| Hypothesis | `memory/reflector.py` | reflector output becomes `hypothesis` claims, never guidance |
| Experiment | `engine._plan` (`engine.py:3907`) | candidate ranking via `KnowledgeStore.choose`; experiment plan is a normal task with a budget |
| Evaluate | `engine._verify` (`_normalize_step_verification`, `registry.resolve_verification_policy`) | evidence `kind` derived from the verification policy actually applied |
| Correct / Retest | — | `arion/learning/store.py` (`persist_claim`, transactional like `cognition/store.py:233`) |
| Validate | — | independent corroboration source registry |
| Consolidate | `memory/consolidation.py:98` | summarise claims, not lesson strings |
| Planning input | `memory/guidance.py:303` `apply_guidance_to_steps` | a second, *claim-backed* transform; `MemoryGuidance` entries derived only from USABLE claims |

---

## 6. Stage specifications

### 6.1 Observe

Collect, per attempt: candidate (action, target, **argument**), result status, error text,
observation values, the verification policy that was applied, the independent check verdict, and
the context dimensions that were observable at the time.

Rules:
* An observation with no independent check is recorded with `kind="unverified"`, never as support.
* Arguments are part of the candidate identity (this is what S03 showed Arion cannot express).
* Context is recorded from the *world*, not from the goal text.

### 6.2 Gap

A gap is one of:

| Gap type | Detection | Typical action |
|---|---|---|
| `unknown` | a stage has candidates with no claim | explore |
| `uncertain` | a claim is `hypothesis` | repeat experiment |
| `contradicted` | a claim is `contradicted` | re-test once |
| `expired` | TTL elapsed | re-validate |
| `context_changed` | usable claim whose recorded context no longer matches | re-test or explore (§11) |
| `unverifiable` | a claim is `unverified` and a check exists but was inconclusive | repair verification, do not trust |
| `implausible` | an observation violates a plausibility rule | quarantine the tool response |

Gap selection is prioritised (§9); a gap with expected value below its cost is dropped.

### 6.3 Hypothesis

* One claim per canonical key. If the key exists, the hypothesis is *not* duplicated; the gap is
  re-classified (e.g. `uncertain` instead of `unknown`).
* Seeded knowledge (operator text, imported memory, tool prose) enters as `kind="seed"`,
  `source="seed:<id>"`, status `hypothesis`, reliability 0.35 — it can be tested, never used.
* A hypothesis never changes planning. **[measured]** `choose` scores an own single-experiment
  hypothesis and a seed hypothesis at 0.

### 6.4 Experiment planning

An experiment is an ordinary, authorized, verified task step. The planner:

1. Enumerates candidates from the capability registry and the plan schema — never from memory text.
2. Ranks them with `choose` (§8).
3. Excludes candidates that are disabled in the current world state (planning-context facts).
4. Attaches an independent postcondition probe where one exists.
5. Writes the intent ledger row **before** execution.
6. Stops when the budget for the pass is exhausted.

Experiment safety inherits every existing control: live authorization, approval, durable mutation
lock, verification, recovery fencing. An experiment is not a special path.

### 6.5 Evaluate

```
check verdict   tool status      evidence kind     supports
-------------   ------------     -------------     --------
pass            succeeded        experiment        True
fail            any              experiment        False
inconclusive    succeeded        unverified        False (no information)
absent          succeeded        unverified        False (no information)
absent          failed           experiment        False
```

`unverified` evidence never raises confidence and never makes a claim usable. This is the direct
fix for audit bottleneck 3.

### 6.6 Correct (status transition)

**[measured]** `recompute` (`knowledge.py:293-337`):

```
seed only                          -> HYPOTHESIS
supports and contras               -> CONTEXT_DEPENDENT if a differing context dimension exists
                                      else CONTRADICTED
contras only, retests >= 2         -> INVALIDATED
contras only                       -> CONTRADICTED
supports, distinct ticks >= 2      -> CORROBORATED if an independent non-self corroboration exists
                                      else SUPPORTED
supports, one tick                 -> HYPOTHESIS
unverified only                    -> UNVERIFIED
tick > expires_tick                -> EXPIRED (overrides)
```

Revision is therefore *evidence-driven*, and the identity is the canonical key — not a sentence.

### 6.7 Retest

* A `contradicted` claim is re-tested at most twice; each fresh failure increments `retests`; at
  `retests >= 2` it becomes `invalidated` and is ranked last.
* An `expired` claim is re-validated by one fresh experiment.
* A `context_changed` claim is re-tested under the new context before it is trusted again (§11).
* Retest is budgeted like any other experiment.

### 6.8 Validate

Two forms:
* **Independent corroboration** — evidence from a source other than `self` (a second checker, an
  operator confirmation, a different tool). Raises `supported` to `corroborated`.
* **Re-derivation** — the claim's predicate is re-evaluated against a fresh observation of the
  world state rather than against the tool's own report.

Validation is what distinguishes "the tool said so" from "the outcome is so". It is the stage the
current Arion lacks entirely.

### 6.9 Consolidate

* Merge `supported`/`corroborated` claims into compact, target-agnostic generalisations
  (`general_key`) — **[measured]** `_refresh_general` (`knowledge.py:370`).
* Garbage-collect evidence older than the retention window **only** for claims that are
  `invalidated` or `expired`; never delete contradicting evidence of a live claim.
* Consolidation output is itself a claim with provenance; it does not bypass status rules.

---

## 7. Confidence

**[measured]** (`knowledge.py:330-336`):

```
confidence = clip( ((s + 1) / (s + c + 2)) * reliability , 0, 1 )      s = supports, c = contras
reliability = min over evidence of SOURCE_RELIABILITY[source]          self 1.0, observation 0.7, seed 0.35
no evidence  -> confidence - 0.2
```

This is a Laplace-smoothed success ratio scaled by the least reliable source that contributed.
It is deliberately simple and monotone. **[design]** Replace it with a calibrated estimator once
reliability diagrams exist (see `KNOWLEDGE_VALIDATION_DESIGN.md` §6): the current formula is not
calibrated, and its only guarantee is that more independent support raises it and any
contradiction lowers it.

Confidence never overrides status: a `hypothesis` with confidence 0.9 is still not usable.

---

## 8. Candidate generation and ranking

**[measured]** `choose` (`knowledge.py:484-545`). Scores are additive; ties keep declared order.

| score | condition |
|---|---|
| +4 | specific claim is `supported`/`corroborated` and its recorded context matches now |
| +4 | specific claim is `context_dependent` and its condition holds now |
| +3 | target-agnostic generalisation is usable (and context matches) |
| +2 | a usable tool-observation claim recommends this target |
| 0 | no claim (untested), or own single-experiment / seed hypothesis |
| −1 | `contradicted`, not yet re-tested |
| −1 | `expired` |
| −1 | usable generalisation whose context no longer matches |
| −2 | supported claim whose recorded context no longer matches (research knob `CTX_MISMATCH_SCORE`) |
| −2 | `context_dependent` whose condition does not hold |
| −3 | `unverified` |
| −3 | contradicted generalisation, or implausible observation |
| −4 | `contradicted` after re-test, or `invalidated` |

Two properties matter more than the exact numbers:

* **Only usable knowledge can raise a score above an untested candidate.** Everything else can at
  most push a candidate down, and a negative score never *authorizes* anything.
* **Negative knowledge is not "forbidden".** A −4 candidate can still be executed if the budget
  allows and nothing better exists; it is simply last. This is what prevents the "skip everything
  and declare completion" failure of the existing guidance.

---

## 9. Prioritisation

Each gap gets a value and a cost; the loop processes gaps in value/cost order until the pass budget
is exhausted.

```
value(gap) = w_type(type)                      # unknown 1.0, uncertain 0.8, expired 0.7,
                                               # contradicted 0.6, context_changed 0.5,
                                               # unverifiable 0.9, implausible 1.0
          ×  P(claim changes a future plan)    # how often this family recurs
          ×  cost_of_being_wrong               # risk of the action the claim would influence
cost(gap)  = expected attempts × per-attempt cost + risk surcharge for mutating experiments
```

Hard rules:
* Mutating experiments carry a risk surcharge and can be excluded entirely by policy.
* A gap whose `value/cost` is below a floor is dropped, not queued. There is no unbounded queue.
* Repeated low-value gaps for the same family raise the floor for that family (back-off).

---

## 10. Bounded retry and the anti-busy-loop governor

The loop must never become a busy loop. Nine hard rules:

1. **Triggered passes only.** A learning pass runs on a trigger (task outcome, world change,
   operator request, or an idle-time tick). There is no polling loop.
2. **Per-pass attempt budget.** Default 6 attempts per pass (the benchmark's `TRAIN_BUDGET`).
3. **Per-gap cap.** At most 2 re-tests of the same claim per pass.
4. **Per-family back-off.** After a pass that yields no status change, the family is de-prioritised
   for a cool-down window.
5. **Global ceiling.** Learning attempts per wall-clock window are capped; idle-time acquisition
   cannot exceed a configured share of the budget.
6. **Stop on no progress.** If two consecutive passes produce no new evidence and no status change,
   the loop stops and reports "no learnable gap".
7. **Stop on unverifiable.** If a family's only evidence is `unverified` and no independent check
   exists, the loop stops exploring that family and reports a verification gap instead.
8. **No self-authorized escalation.** When the budget is exhausted, the loop ends. It never
   requests more scope, more approvals, or a different policy to continue.
9. **Every pass is auditable.** One ledger row per experiment, one event per status transition.

**[measured]** The benchmark runs each training task with a budget of 6 attempts and each test task
with 4; the `proposed` arm never exceeded them, and in S16 ("nothing works") it stopped after
invalidating three candidates instead of looping — 4 attempts, 0 skipped steps, honest failure.

---

## 11. Context mismatch: a measured trade-off, not a solved problem

When a usable claim's recorded context no longer matches, the agent must choose between re-testing
it and exploring untested candidates. The prototype exposes this as a knob
(`CTX_MISMATCH_SCORE`, `knowledge.py:44`).

**[measured]** Ablation on the 27-scenario benchmark (`research/results/ablation_context_policy.json`):

| policy | verified success | mean attempts | S15 (confounded lesson) | S27 (irrelevant context change) |
|---|---|---|---|---|
| explore first (−2, default) | 0.862 | 1.52 | success on attempt 4 | success on attempt 3 |
| re-test first (+1) | 0.828 | 1.52 | **fails** (budget exhausted) | success on attempt 1 |

The two policies cost the same on average, and they fail in opposite places. Neither is "correct":
the right policy depends on the relative cost of a false success and an attempt, and on whether the
changed dimension has ever been shown to matter.

**[design]** Learn per-dimension relevance: a context key is *relevant* when evidence exists that
outcomes differ across its values (within a claim, or across claims in the same stage). Penalise
only relevant keys. This should recover S27 without losing S15, but it is unmeasured and must be
benchmarked before adoption. The benchmark must also include a scenario where a relevant key is
*not yet* observed to matter, to check that the cautious default survives.

---

## 12. Pseudocode

### 12.1 One learning pass

```python
def learning_pass(trigger, store, world, budget, tick):
    observations = observe(trigger)                       # stage 1
    store.record_observations(observations)               # unverified stays unverified
    gaps = prioritise(detect_gaps(observations, store, tick), store, budget)   # stage 2
    if not gaps:
        return PassReport(reason="no learnable gap")      # governor rule 6

    for gap in gaps:
        if budget.exhausted():
            break                                         # governor rules 2, 5, 8
        claim = propose_hypothesis(gap, store)             # stage 3 (dedup by canonical key)
        if claim is None:
            continue
        while budget.allows(gap) and gap.retests < 2:      # governor rule 3
            plan = plan_experiment(claim, world, store, tick)   # stage 4
            if plan is None:
                break                                      # nothing safe to try
            store.record_intent(plan.task_id, plan.family, plan.context, plan.stages, tick)
            result = execute(plan)                          # full authorization/approval/verify path
            evidence = evaluate(plan, result)               # stage 5
            store.record_outcome(..., supports=evidence.supports, kind=evidence.kind,
                                 source=evidence.source, context=plan.context, tick=tick)
            store.mark_done(plan.task_id)
            correct_and_retest(store, claim, tick)          # stages 6, 7
            if status_changed(claim):
                break
        if not status_changed(claim):
            back_off(gap.family)                           # governor rule 4
    consolidate(store, tick)                               # stage 9
    return PassReport(...)
```

### 12.2 Planning with validated knowledge

```python
def plan_with_knowledge(goal, candidates_by_stage, store, ctx, tick):
    steps = []
    for stage, candidates in enumerate(candidates_by_stage):
        usable = [c for c in candidates if store.usable_claim_exists(stage, c, ctx, tick)]
        if len(usable) == 1:
            chosen = usable[0]                 # validated knowledge decides
            why = ("claim", store.key_for(stage, chosen), store.status_of(stage, chosen))
        else:
            chosen = store.choose(family, stage, candidates, ctx, tick)   # ranking, §8
            why = ("ranked", chosen.key)
        steps.append(make_step(stage, chosen, provenance=why))
    return steps        # never SKIPPED by knowledge; a step is only skipped by an explicit,
                        # authorized operator instruction
```

The last line is the most important difference from `apply_guidance_to_steps`: **knowledge may
re-order or select, but it may not silently delete a required step.** If no candidate is
acceptable, the plan fails honestly or asks for approval; it does not complete with skips.

### 12.3 Crash recovery

```python
def recover(store, world, tick):
    for row in store.pending_intents():          # ledger rows without done=1
        result = world.replay_or_inspect(row)    # read-only where replay is unsafe
        if result is not None:
            store.record_outcome_from(row, result, tick)
        store.mark_done(row.task_id)
```

**[measured]** The benchmark injects a crash by deleting everything learned at a tick
(`forget_tick`) plus the episode, then replays the ledger; results are in
`ARION_LEARNING_BENCHMARK.md` §7.

---

## 13. What the prototype implements, and what it does not

| Component | Prototype (`research/benchmark/knowledge.py`) | Production design |
|---|---|---|
| Claim model, 8 statuses, canonical keys | implemented | same |
| Append-only de-duplicated evidence | implemented | same + audit table |
| Status recomputation, context conditions | implemented | same |
| TTL expiry, disabled-capability expiry | implemented | same, with wall-clock + logical clocks |
| Confidence (Laplace × reliability) | implemented | calibrated estimator **[design]** |
| Candidate ranking | implemented | same + relevance-weighted context **[design]** |
| Write-ahead intent ledger + replay | implemented | same |
| Plausibility rules on observations | 2 rules | rule registry per capability **[design]** |
| Gap detection | implicit (ranking) | explicit `GapDetector` **[design]** |
| Hypothesis generation from text | seeded claims only | reflector → hypothesis **[design]** |
| Experiment planning as tasks | benchmark planner | engine integration **[design]** |
| Prioritisation / value-of-information | not implemented | §9 **[design]** |
| Governor (budgets, back-off, ceilings) | per-task budgets only | §10 **[design]** |
| Consolidation / GC | generalisation refresh | §6.9 **[design]** |
| Independent corroboration | evidence kind exists; no source registry | source registry **[design]** |

---

## 14. Measured effect of the prototype

Full numbers, per-scenario table and limits: `ARION_LEARNING_BENCHMARK.md`. Summary against the
existing memory on the same 27 scenarios:

| metric | no memory | existing Arion memory | validated-knowledge prototype |
|---|---|---|---|
| verified success | 0.586 | 0.517 | **0.862** |
| record-level false success | 0.000 | 0.138 | 0.035 |
| mean attempts per test task | 2.86 | 2.72 | **1.52** |
| mean tool calls per test task | 6.48 | 5.79 | **3.38** |
| skipped steps (test phase) | 0 | 97 | 0 |

The prototype's one remaining record-level false success is S10, where *no arm* can verify the
outcome; the defect is engine completion semantics, not the knowledge store. Its two non-successes
are S12 (a new task family where refusing to over-generalise costs the budget) and S16 (nothing
works).

**These numbers describe a synthetic deterministic world.** They show that the architecture's
rules are implementable and that they change measured behaviour; they do not show that the same
gains will appear on real filesystem or network tasks.

---

## 15. Failure modes of this architecture

| Failure | Mechanism | Mitigation |
|---|---|---|
| Exploration starves production work | learning budget too high | global ceiling + idle-only scheduling (§10) |
| Cautious re-testing wastes budget | blanket context penalty | relevance-weighted context (§11), measured before adoption |
| Claim explosion | many keys, weak evidence | canonical keys + TTL + GC of expired evidence |
| Correlated evidence counted as independent | same tool, same context, two ticks | "distinct tick" is the independence test; **[design]** require distinct context or source for `supported` |
| Poisoned seed becomes trusted | seed reliability too high | seed never usable; must be confirmed by the agent's own experiment |
| Silent authority creep | a "recommendation" starts to act like a permission | P1; the store has no authorization interface at all |
| Ledger replay double-counts | crash after evidence write but before `mark_done` | evidence de-duplication by `(kind, supports, source, context, tick)` **[measured]** |

---

## 16. Implementation plan (proposed; no production code changed)

| Step | Scope | Gate |
|---|---|---|
| L0 | `arion/learning/claims.py` — Claim/Evidence/Status + SQLite schema, transactional `persist_claim` modelled on `cognition/store.py:233` | unit tests for every status transition |
| L1 | Evidence extraction from terminal tasks; `unverified` classification; **no planning effect** | shadow-mode: claims written, never read |
| L2 | Read-only ranking in planning (`choose`), behind a flag; MemoryGuidance stays authoritative | benchmark verified success ≥ existing memory on all 27 scenarios |
| L3 | Replace `prefer`/`avoid` guidance with claim-backed selection; forbid knowledge-driven SKIPPED | false-success rate ≤ 0.01 on the benchmark; F03 fix landed |
| L4 | Gap detection + budgeted experiment passes + governor | 24-hour autonomy benchmark with zero busy-loop violations |
| L5 | Expiry, re-validation, consolidation, GC | storage growth bounded in the multi-day simulation |
| L6 | Independent corroboration sources | at least one non-self corroborator in production |

Each step is separately revertible; none of them touches authorization, approval, verification or
recovery controls.
