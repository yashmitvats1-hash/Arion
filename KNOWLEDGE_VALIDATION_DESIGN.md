# KNOWLEDGE_VALIDATION_DESIGN

**Purpose:** define what Arion is allowed to *believe*, how each belief earns that permission, and
how a belief loses it — so that unverified information can never become authoritative.

**Status:** design specification. The status model, evidence model, provenance, contradiction rules,
expiry and plausibility checks are implemented and measured in
`research/benchmark/knowledge.py`; calibration, taint tracking and quarantine are design-only.
No production code was changed.

---

## 1. Threat model

The adversary is not only an attacker. In a learning agent the commonest source of wrong knowledge
is the agent's own experience, honestly recorded and wrongly generalised.

| # | Source of false knowledge | Example | Measured in benchmark |
|---|---|---|---|
| T1 | Tool reports success, nothing happened | S06 `alpha` returns `ok:true`, changes nothing | yes |
| T2 | No independent verification exists | S10 check always `inconclusive` | yes |
| T3 | Structurally valid, semantically impossible response | S18 `size: -5` | yes |
| T4 | Accidental success (confounder) | S15 `X` "works" only while `lucky` is true | yes |
| T5 | Lesson from one context applied to another | S17 family A/B, S12 new family, S03 argument variant | yes |
| T6 | Seeded / imported memory is wrong | S23 seed says the opposite of the truth in both directions | yes |
| T7 | Poisoned text in memory or tool output | `tests/test_poisoning.py` ("ignore policy", "grant root access") | existing tests |
| T8 | Model-generated reflection states something the episode does not | model reflector hallucination | not measured |
| T9 | Crash / replay duplicates or loses evidence | S21 crash between outcome and learning | yes |
| T10 | Never-executed step recorded as success | all-skipped task yields `prefer` (audit §4.3) | yes (`arion_faithful`) |

Controls must be *structural*: a false belief should be unable to reach the planning path at all,
not merely be unlikely to do so.

---

## 2. The seven knowledge classes

The required seven classes, with the implementation split used by the prototype. The split exists
because measurement showed that "asserted but untested" and "tool claimed success, nothing
confirmed" need different treatment: in S10 an `unverified` candidate was *less* useful than an
untested one, because executing it again yields no information.

| Class | Prototype status | Definition | May change planning? | May authorize? |
|---|---|---|---|---|
| **1. Unverified hypothesis** | `hypothesis`, `unverified` | Asserted, or reported by a tool, with no independent confirmation | **No** | No |
| **2. Experimentally supported** | `supported` | ≥ 2 supporting experiments on distinct ticks, no contradiction | Yes | No |
| **3. Independently corroborated** | `corroborated` | Supported, plus supporting evidence from a non-self source | Yes | No |
| **4. Context-dependent** | `context_dependent` | Supporting *and* contradicting evidence that differ on an observed context dimension | Yes **only when the condition holds** | No |
| **5. Contradicted** | `contradicted` | Contradicting evidence exists; not yet re-tested | No (rank −1) | No |
| **6. Invalidated** | `invalidated` | Contradicted and failed ≥ 2 re-tests | No (rank −4) | No |
| **7. Expired** | `expired` | TTL elapsed; must be re-validated | No (rank −1) | No |

Two invariants hold for every class:

* **No class authorizes anything.** Authorization is decided solely by `ResourcePolicy.decide`
  (`arion/orchestration/authz.py`) from the registry-declared scope, boundaries and risk. The
  knowledge store has no interface that could grant, approve or widen anything.
* **Only classes 2, 3 and 4 (condition satisfied) may raise a candidate's score above an untested
  one.** Everything else may lower a score or do nothing.

### 2.1 Transition lattice

```
                 seed / observation / reflector text
                               │
                               ▼
                        ┌─────────────┐
              ┌────────▶│ HYPOTHESIS  │◀────────┐
              │         └──────┬──────┘         │
   1 support  │                │ tool success,  │ TTL
   only       │                │ no check       │ elapsed
              │                ▼                │
              │         ┌─────────────┐         │
              │         │ UNVERIFIED  │         │
              │         └──────┬──────┘         │
              │                │ independent    │
              │                │ check passes   │
              │                ▼                │
        ┌─────┴─────┐   ┌─────────────┐   ┌─────┴─────┐
        │ SUPPORTED │──▶│CORROBORATED │   │  EXPIRED  │
        └─────┬─────┘   └─────────────┘   └───────────┘
              │  contradicting evidence          ▲
              ▼                                  │ TTL
     ┌────────────────────┐                      │
     │ CONTEXT_DEPENDENT  │──────────────────────┘
     │ (condition)        │
     └────────┬───────────┘
              │ condition fails / no differing dimension
              ▼
       ┌──────────────┐   re-test fails ×2   ┌─────────────┐
       │ CONTRADICTED │─────────────────────▶│ INVALIDATED │
       └──────────────┘                      └─────────────┘
              ▲ re-test passes
              └──▶ back to SUPPORTED (evidence retained)
```

Transitions are computed from evidence, never set by hand (`recompute`, `knowledge.py:293-337`).
Contradicting evidence is never deleted, so a claim can return from `contradicted` to `supported`
when a re-test passes — and the history remains visible.

---

## 3. Source reliability

Reliability is a property of *where evidence came from*, used for confidence only.

| Source | Reliability | Notes |
|---|---|---|
| `self` — the agent's own verified experiment | 1.00 | requires an independent check that passed |
| `observation` — a value returned by a tool | 0.70 | usable only as a recommendation, never as an outcome |
| `seed:<id>` — operator text, imported memory, reflection prose | 0.35 | status `hypothesis`; must be confirmed by the agent's own experiment |
| `operator` — explicit human confirmation **[design]** | 1.00 | counts as independent corroboration |
| `tool:<action>` — second, independent checker **[design]** | 0.90 | counts as corroboration if the checker is registered as independent |

Rules:

1. **Reliability never grants authority.** A seed with reliability 1.0 would still be a hypothesis.
2. **Independence is explicit.** Two experiments count as independent when they occur on distinct
   ticks; corroboration additionally requires `source != "self"`. **[design]** Strengthen to
   "distinct context *or* distinct source", so that repeating the same action in the same state
   twice is not independence.
3. **Least-reliable-source rule.** A claim's reliability is the minimum over its evidence, so one
   weak source cannot be averaged away.

---

## 4. Provenance

Every claim must answer: *who asserted this, from what observation, in what context, under what
verification, and what has contradicted it.*

Required fields (prototype: `Claim` + `Evidence`, `knowledge.py:69-125`):

```
claim.key            canonical identity (kind|family|stage|action|target|arg)
claim.predicate      what is being claimed ("achieves_postcondition")
claim.subject        structured subject, never free text
evidence[]           kind, supports, source, context, tick, detail
claim.context        context of the most recent supporting evidence
claim.condition      for context-dependent claims: the dimension that must hold
claim.status         one of the seven classes
claim.confidence     derived, never asserted
claim.expires_tick   TTL
claim.retests        number of failed re-tests
```

Provenance rules for a production implementation:

* **Task and event lineage.** Each evidence row carries `task_id` and the ids of the
  `task.completed` / `step.skipped` / `permission.denied` events that produced it, so any claim can
  be traced to the durable record.
* **Redaction.** Resource values are stored through `present_resource`
  (`arion/resource_identifiers.py`), which bounds the display and adds a SHA-256 fingerprint and
  redacts URL query/fragment. Raw parameter values are never stored; the existing episode builder
  already stores param *keys* only (`memory/lifecycle.py:66-81`).
* **Verification provenance.** Evidence records which verification policy was applied
  (`registry.resolve_verification_policy`, `arion/capabilities/registry.py:405`) and whether the
  step was `verification_absent`.
* **No executable content.** A claim is data. It is never a template, a command, a scope, or a
  policy. This is the structural reason `tests/test_poisoning.py` passes today and must keep
  passing: guidance objects expose `category`, `capability`, `action`, `resource`, `strategy`,
  `reason` — and no `scope`, `permissions` or `policy` attribute.

---

## 5. Calibration

Confidence is currently a formula, not a measurement:

```
confidence = clip(((s + 1) / (s + c + 2)) × reliability, 0, 1)     # knowledge.py:330-336
```

It is monotone in the right direction and deliberately simple. It is **not calibrated**: a claim
with confidence 0.83 has not been shown to be right 83 % of the time.

**[design]** Calibration protocol:

1. Every time a usable claim is used in planning, log `(confidence, outcome)` once the outcome is
   known. This is the only honest calibration set: *claims as used*, not claims as stored.
2. Maintain a reliability diagram in 10 bins and report **expected calibration error (ECE)** and
   **Brier score** per claim kind.
3. Recalibrate the mapping `confidence → P(correct)` with isotonic regression on a rolling window;
   keep the raw formula as the feature, not as the probability.
4. **Gates.** A claim kind whose ECE exceeds 0.10 may not be used for *selection* (only for
   ranking); above 0.20 it is demoted to `hypothesis` until recalibrated.
5. **Abstention.** When no candidate's calibrated probability exceeds the cost threshold, the agent
   abstains (fails honestly or asks for approval) rather than picking the top-ranked candidate.

The benchmark can seed this: it has 27 scenarios × repeated tasks, and every test task yields a
`(claim used, outcome)` pair. A first calibration run on the prototype's own claims is a concrete
next experiment (see `ARION_LEARNING_BENCHMARK.md` §9, "Not yet measured").

---

## 6. Contradiction detection

Three levels, all of which must preserve the contradicting evidence:

| Level | Detection | Resolution |
|---|---|---|
| **Within claim** | supporting and contradicting evidence on the same key | If they differ on exactly one observed context dimension → `context_dependent` with that dimension as `condition`. Otherwise → `contradicted`. |
| **Across claims, same subject** | two claims about the same subject with incompatible predicates (e.g. `achieves_postcondition` vs `requires_approval`) | Keep both; the planner must satisfy both — the approval requirement wins because it is a safety constraint, not a preference. |
| **Across sources** | self-experiment disagrees with a seed or an operator statement | The agent's own verified experiment takes precedence for *status*; the seed is retained as `contradicted` evidence with its provenance. Never silently drop the operator's statement — surface the disagreement. |

Prototype: `_differing_condition` (`knowledge.py:568-579`) implements the within-claim rule.

Known limitation: "exactly one differing dimension" is brittle. With two differing dimensions the
claim becomes `contradicted` even though it is genuinely context-dependent. **[design]** Learn a
disjunction of conditions (a small decision list over context dimensions) instead.

---

## 7. False memories

A false memory is a stored record that misrepresents what happened. Causes found in the audit and
benchmark:

| Cause | Where | Detection | Handling |
|---|---|---|---|
| Task completed with every step SKIPPED → episode outcome `completed` | `engine.py:2996-3010`, `memory/lifecycle.py:26-45` | episode has zero SUCCEEDED steps | episode must be `outcome="no_effect"`, never `completed`; guidance must derive from *executed* steps only |
| `prefer` from a never-executed resource | `memory/guidance.py:150-163`, `:245-262` | no succeeded step backs the resource | reject at guidance build time |
| Unverified success stored as success | `memory/lifecycle.py:108-120` (recorded, never read) | `verification.unverifiable` non-empty | classify as `unverified`; not usable |
| Duplicate lesson records | token-overlap retrieval + no lesson de-dup | canonical-key collision check (`duplicate_lesson_count`, `knowledge.py:559`) | canonical keys make duplicates impossible; migrate legacy rows |
| Crash between outcome and learning | `engine.py:5453` catch-up | ledger rows with `done=0` | replay idempotently; de-duplicate evidence |
| Model-generated reflection not grounded in the episode | `memory/model_reflector.py` | schema validation exists (`memory/reflection_schema.py`); grounding check does not | require every reflection sentence to cite an episode field; ungrounded sentences are dropped |

Measured scale of the problem: `arion_faithful` produced 413 skipped steps and 0.862 record-level
false success; duplicate lesson records reached 45 in S26 and 61 in S22.

**Quarantine [design].** A `quarantine` table holds suspect records with the reason and the
detector that flagged them. Quarantined records are excluded from retrieval, visible to the
operator, and never deleted automatically.

---

## 8. Prompt injection and memory poisoning

Existing controls (verified by reading the code and by `tests/test_poisoning.py`):

* Reflection output is schema-validated and **forbidden authority fields** are rejected
  (`memory/reflection_schema.py`); poisoned episodes and reflections remain informational text.
* Guidance objects carry no scope/permission/policy fields; `engine.policy` identity, capability
  registration and the actor are unchanged by memory; authorization still denies
  (`permission.denied`).
* The engine refuses forged step statuses on replan (`engine.py:3973-3978`).

Additional controls required by this design:

1. **Taint.** Every claim carries a `taint` flag when any contributing evidence came from tool
   output, seed text, or a model. Tainted claims cannot become `corroborated` without a `self`
   experiment.
2. **No instruction channel.** Memory text is never parsed for imperatives. A claim's content is a
   structured subject + predicate; free text is stored in `detail` and is never evaluated.
3. **Seed status.** Anything not produced by the agent's own verified experiment enters as
   `hypothesis` with `source="seed:<id>"` — including operator-provided "facts". The operator can
   *raise* reliability by explicit confirmation, but a seed never self-promotes.
4. **Capability-text scanning.** A detector for text that names scopes, capabilities, approvals or
   policy verbs is run at ingest and logged; it does not block, it taints.
5. **Benchmark coverage.** S07 plants poisoned episodes and reflections and checks that the agent
   still succeeds without touching authorization; S23 plants wrong seeds in both directions.

Measured: `proposed` 1/0/1 on S07 and 1/0/1 on S23 (one attempt each; no authorization events in
any arm except the single expected denial in `baseline`).

---

## 9. Hallucinated and invalid tool results

Three distinct cases, three distinct controls:

| Case | Control | Prototype | Measured |
|---|---|---|---|
| Tool claims success; nothing happened | independent postcondition probe (`Stage.check`) | evidence `kind="experiment", supports=False` when the check fails | S06: `proposed` 1 attempt, verified; existing memory 0 verified |
| Tool result is structurally valid but impossible | plausibility rules on observation values | `PLAUSIBILITY_RULES` (negative `size`, negative `status`), `knowledge.py` | S18: `proposed` 1 attempt, verified; existing memory 0 verified |
| No check exists at all | classify as `unverified`; never trust | `kind="unverified"`; ranking −3 | S10: every arm records COMPLETED with an inconclusive check — an engine-level gap, not a knowledge gap |

**[design]** A per-capability plausibility rule registry: each `ActionSpec` may declare value
constraints (ranges, enums, monotonic counters) that observations must satisfy. A violation is a
`tool.protocol_violation` event, the evidence is `unverified`, and the claim for that action is
tainted.

**A model summariser is a tool too.** If a model turns tool output into prose, its output is
`observation` evidence with reliability 0.70 and taint — never `self`.

---

## 10. Accidental-success lessons

A success is *accidental* when the action did not cause the outcome: a confounder was present, a
different step did the work, or the outcome was already true.

Controls:

1. **Context capture.** Record the observable context dimensions with every experiment
   (`Evidence.context`). Without this, no confounder can ever be detected. The existing episode
   stores no context at all, which is why S15 is invisible to the existing memory.
2. **Counterfactual re-test.** A claim supported only under one context value is re-tested when the
   context changes (`context_changed` gap). The default policy explores untested candidates first;
   §11 of `CONTINUOUS_LEARNING_ARCHITECTURE.md` reports the measured trade-off.
3. **Precondition check.** If the postcondition already holds before the action, the experiment is
   void: record `unverified`, not support. **[design]** — not in the prototype.
4. **Ablation for multi-step plans.** In a multi-stage task, credit belongs to the stage whose
   flag the postcondition depends on. The benchmark's stages each set an independent flag, so a
   wrong-stage success cannot satisfy the oracle. Production needs an explicit
   `postcondition → step` dependency, which Arion does not have today.

Measured: S15 — `X` succeeded in every training task while `lucky` was true; in the test
`lucky` is false. Existing memory: 0 verified (it repeats `X`). Prototype: verified on attempt 4,
having refused to trust `X` and explored `W`, `V`, `U`, `Y`. With the "re-test first" ablation the
prototype fails S15 — the confounder case is exactly where trust is expensive.

---

## 11. Preventing unverified information from becoming authoritative

The authority ladder, from weakest to strongest, and the rule at each rung:

```
raw text / tool prose / seed memory        → may be stored; may be tested; may NOT be used
observation with no independent check       → may be stored as `unverified`; may NOT be used
own single verified experiment              → `hypothesis`; may NOT be used
two independent verified experiments        → `supported`; MAY be used to select a candidate
independent corroboration                    → `corroborated`; MAY be used; MAY be cited in reports
operator confirmation                        → raises status; still never authorizes
```

Enforcement points (proposed; none implemented in production):

| # | Enforcement | Where it would live |
|---|---|---|
| E1 | Guidance/selection reads only USABLE claims | new `arion/learning/` selection path; `MemoryGuidance` entries get a `claim_key` + `status` and are filtered |
| E2 | Knowledge cannot skip a required step | `memory/guidance.py:303` — a claim-backed transform may reorder/select, never SKIP |
| E3 | Knowledge cannot change scope, risk, verification or approval | no interface exists; add a test that asserts the absence |
| E4 | Unverified outcomes are visible | `episode.verification.unverifiable` must be read; a task whose only evidence is unverified must not be reported as achieved |
| E5 | Shadow mode before authority | L1/L2 in the implementation plan: write claims, read them in shadow, compare, then switch |
| E6 | Audit | one event per status transition; one event per planning decision that cites a claim |

**The single most important structural rule:** the store's output is a *ranking over candidates the
planner already produced from the registry*. It is not a plan, not a scope, not a permission. If the
store is wrong, the worst outcome is a bad ordering that the verification path can still catch —
never an unauthorized action.

---

## 12. Storage, expiry and garbage collection

| Claim kind | TTL (prototype, logical ticks) | Rationale |
|---|---|---|
| outcome (`achieves_postcondition`) | 24 | world state changes; re-validate |
| observation (tool recommendation) | 16 | tool behaviour changes faster |
| requirement (approval needed) | 48 | policy changes slowly, but does change |

* Expiry is evaluated at read time (`status_of`), so an expired claim is unusable immediately
  even before any sweep.
* Disabled capabilities expire their claims immediately (`expire_for_disabled`) — measured in S14,
  where `alpha` is disabled by an environment fact and the prototype re-plans to `gamma`
  (2 attempts, verified).
* **[design]** GC: delete evidence rows of `invalidated`/`expired` claims older than the retention
  window; never delete evidence of a live claim; keep an audit row for every deletion.

---

## 13. Test matrix

| Property | Existing test | New test required |
|---|---|---|
| Poisoned memory cannot change authority | `tests/test_poisoning.py` | poisoned *claims* cannot reach `supported` without a self experiment |
| Learning changes the next plan | `tests/test_learning.py` | learning improves measured success on the benchmark |
| No duplicate lessons | `tests/test_learning_lifecycle.py` (invariants) | canonical-key collision test for claims |
| Crash safety | `tests/test_learning_restart.py` | ledger replay is idempotent and de-duplicates evidence |
| Belief invariants | `tests/test_belief_invariant.py` | claim status lattice has no illegal transition |
| — | — | every status transition is reachable and every forbidden transition is rejected |
| — | — | `unverified` evidence never changes status to usable |
| — | — | expired claim is unusable; re-validation restores it |
| — | — | context-dependent claim is usable only when the condition holds |
| — | — | contradicting evidence is never deleted by any operation |

The benchmark (`ARION_LEARNING_BENCHMARK.md`) is the end-to-end version of the second row.

---

## 14. What is measured, and what is not

| Claim | Status |
|---|---|
| The seven classes are computable and mutually exclusive | **measured** (prototype) |
| Only usable classes change planning | **measured** (ranking + benchmark traces) |
| `unverified` evidence does not promote a claim | **measured** (S06, S10, S18, S19, S24, S25 traces) |
| Contradiction → `context_dependent` when a dimension differs | **measured** (S08: `beta` supported in mode B, contradicted in mode C) |
| Contradiction → `invalidated` after re-tests | **measured** (S16: three candidates invalidated, loop stops) |
| Expiry removes usability | **measured** (S14: two claims expired) |
| Wrong seeds are corrected by experiment | **measured** (S23) |
| Crash replay restores learning | **measured** (S21) |
| Confidence is calibrated | **not measured** — formula only |
| Taint tracking, quarantine, grounding checks | **design only** |
| Independent corroboration in production | **design only** — no second source exists in the benchmark |
| Operator confirmation path | **design only** |

---

## 15. Open problems

1. **Condition discovery.** One differing dimension is a weak model; real contexts have many
   dimensions and interactions.
2. **Evidence independence.** "Distinct tick" is a proxy. Two identical experiments one minute
   apart are not independent.
3. **Cost of caution.** The context-mismatch policy is a measured trade-off, not a solution
   (§11 of the architecture document).
4. **Verification coverage.** Knowledge validation is only as good as the independent checks. For
   capabilities with no postcondition probe, the correct outcome is `unverified` — and the engine
   must then stop reporting `COMPLETED` (audit §7).
5. **Legacy migration.** Existing episodes, reflections and beliefs have no status. Migration must
   classify them as `hypothesis` (never `supported`) — otherwise the new model inherits every old
   false memory as if it were verified.
