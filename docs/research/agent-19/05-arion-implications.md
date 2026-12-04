# 05 — Arion: Engineering Implications and Strict Assessment

Part of [Agent 19 — Consciousness Research and the Engineering Boundary](README.md).
Deliverable: **Arion-specific engineering implications**. Covers mission tasks 10 and 12.

**Restrictions observed in this document.** It does not claim that Arion is conscious.
It does not equate self-reference, memory, learning, autonomous behaviour or verbal
reports with phenomenal experience. Every statement about experience is marked as
speculation or as a theory-conditional implication. Where a speculation appears, it is
labelled.

---

## 5.1 What Arion is, in engineering terms

Arion v0.1 is a deterministic orchestration engine:

- A **state machine** that drives goals and tasks through explicit, persisted states,
  with revision fencing, compare-and-swap writes and crash-consistent ordering.
- A **capability registry** with declared `ActionSpec` metadata (scope, risk, side
  effects, reversibility, retry safety, resource roles).
- An **authorization layer** that decides `ALLOW` / `DENY` / `REQUIRE_APPROVAL` for
  every step against live metadata, with a durable approval queue.
- A **scheduler** with cross-process leases, weighted fair shares, per-goal
  reservations and ceilings, and observational telemetry.
- **Memory and cognition stores**: episodes, reflections, consolidations, beliefs,
  preferences and environment facts, all informational and non-authoritative.
- Two optional **model-backed seams** — a structured planner and a reflector — behind
  provider-neutral routers. Their outputs are strictly validated, are informational, and
  fall back to deterministic implementations.
- **Observability**: a bounded, secret-free audit event vocabulary and a JSONL mirror.

The system has no sensors, no recurrent processing within a model forward pass, no
neural workspace, no attention schema, no interoception, no valence, and no white-box
access to the model it calls. By design, the model never owns the loop, and memory
never authorizes.

---

## 5.2 Strict assessment: capability versus interpretation

| Engineering capability | What it is | What it is often mistaken for | What it establishes about consciousness |
|---|---|---|---|
| Durable goal loop (`run_goal`) | A state machine that evaluates, plans, executes, learns and replans | "Autonomy", "will", "initiative" | Nothing |
| Persistent memory (episodes, reflections, consolidations) | Structured rows in SQLite with lifecycle states | "Memory", "learning from experience" | Nothing |
| Beliefs with confidence and provenance | Derived statements with a numeric weight and source IDs | "Beliefs", "understanding" | Nothing |
| World-state monitor | Versioned key–value facts with staleness detection | "Perception", "awareness of the environment" | Nothing |
| Strategy selection and escalation | A deterministic rule set with outcome history | "Judgement", "preferences", "character" | Nothing |
| Progress evaluation | A rule-based evaluator producing status, blockers and evidence | "Self-assessment", "reflection" | Nothing |
| Model planner | A stateless HTTP call returning JSON that is validated against the live registry | "Reasoning", "intent", "agency" | Nothing |
| Model reflector | A prompt plus strict schema validation, with deterministic fallback | "Introspection", "self-reflection" | Nothing |
| Scheduler weights, reservations and ceilings | Policy tables and atomic claim transactions | "Priorities", "desires", "needs" | Nothing |
| Health report | Lifecycle state and component health | "Wellbeing", "feeling unwell" | Nothing |
| Checkpoints and recovery | Full task snapshots with retention bounds | "Continuity of self", "surviving" | Nothing |
| Approval queue and mutation locks | Coordination and authorization | "Asking permission", "respecting others" | Nothing |
| Audit events and telemetry | Append-only bounded records | "A diary", "a narrative self" | Nothing |
| Role language in prompts ("You are Arion's reflection component") | A role assignment inside a prompt | "Identity", "self-awareness" | Nothing |
| Human-like text from the model | Next-token prediction shaped by training | "A human-like mind" | Nothing |
| Goals that survive process restarts | Durable rows in a WAL-mode database | "A persisting self" | Nothing |
| Behaviour that changes because of retrieved experience | Retrieval-driven plan transformation with provenance | "Growth", "being changed by experience" | Nothing |

**The pattern.** Every row is a real engineering capability with a precise definition.
Every "mistaken for" entry is an inference that the capability's *name* invites and
that nothing in the engineering supports.

---

## 5.3 What Arion could measure about its own processing

The purpose of this section is to specify measurements Arion can make about its own
operation that are **useful engineering** and that **do not** carry any claim about
experience.

### 5.3.1 Design rules for self-measurement

1. **Name metrics by what they measure.** Never "awareness", "feeling", "experience",
   "pain", "pleasure", "suffering", "desire", "consciousness" or "sentience".
2. **Observational only.** A metric never authorizes, never changes policy, never alters
   scheduling — the pattern already established for scheduler telemetry.
3. **No valence signals.** Do not add pain, reward, distress or welfare signals.
4. **Bounded and secret-free**, following the existing error and observation boundaries.
5. **Provenance for every metric**, as for every belief and plan.
6. **A metric is a projection.** It may be stale the moment it returns.

### 5.3.2 Available now, from existing records

These require only read-only queries over the audit log, the scheduler telemetry, the
memory store and the cognitive store.

| ID | Measurement | Data sources |
|---|---|---|
| A1 | Outcome rate by strategy, goal type and capability | `strategy.selected`, `strategy.outcome`, `task.completed`, `task.failed` |
| A2 | Model-planner reliability: latency, token use, validation pass rate, semantic retries, fallback rate | `model.response.received`, `plan.validation.passed`, `plan.validation.failed`, `model.retry`, `model.fallback` |
| A3 | Memory influence: which episodes, reflections and guidance informed each plan, and which plans were transformed | `planning.memory.influence`, `planning.memory.transformation` |
| A4 | Retrieval behaviour: episodes and reflections retrieved, tags, budget use | `memory.retrieval.completed`, `planning.context.created` |
| A5 | World-state volatility and staleness | `world.state.changed`, `stale_facts()` |
| A6 | Authorization and approval dynamics: decision outcomes, denials, approval latency, expiry | `permission.checked`, `permission.denied`, `approval.*` |
| A7 | Mutation safety: attempts, failures, recovery records, lock contention and waits | `mutation.*`, `recovery.*`, `mutation.lock.*` |
| A8 | Verification outcomes: passed, failed, normalized, refused | `verification.*` |
| A9 | Scheduler behaviour: queue depth, claim denials by reason, lease expiry, handoffs, weight refills, reservation and ceiling changes and denials | `scheduler.*`, `work.*`, `capacity.denied`, `scheduler_share.denied`, `goal_weight.*`, `goal_reservation_changed`, `reservation.*`, `goal_ceiling_changed`, `ceiling.denied` |
| A10 | Fencing events: how often stale lineage was caught | `goal.completion.fenced`, `goal.failure.fenced` |
| A11 | Component health and lifecycle | `engine.health()` |
| A12 | Progress evaluation and replan reasons | `progress.evaluated`, `goal.evaluated`, `goal.replanned` |

### 5.3.3 Computable with modest new read-only code

These are the measurements with the highest engineering value. None changes authority.

| ID | Measurement | How | Expected finding | What it does not establish |
|---|---|---|---|---|
| B1 | **Belief calibration** | Compare `Belief.confidence` with subsequent verification outcomes for the same capability/action/resource | Confidence is not computed as a probability. It is a categorical label (`low` 0.4, `medium` 0.7, `high` 0.9) that `DeterministicReflector` assigns from the episode's outcome *after the fact* (`high` for a clean completion or a denial, `medium` otherwise); semantic beliefs are then scaled by importance, procedural beliefs are not. It should not be expected to be calibrated; measuring it would quantify the gap. This is a useful engineering finding about a number that looks like a probability | That a belief is "held", "felt" or "experienced" |
| B2 | **Reflection efficacy** | Outcome rate for plans with versus without guidance; whether an `avoid` recommendation actually prevented a failure | Quantifies the value of the learning loop | That reflection changes experience |
| B3 | **World-fact prediction error** | How often a fact used in planning changed before execution; how often a plan failed because a fact was stale | Measures how well the world model tracks the world | That Arion "perceives" |
| B4 | **Strategy escalation effectiveness** | Success rate per strategy and per escalation path, from `strategy_outcomes` | Identifies strategies that do not help | That Arion has preferences |
| B5 | **Retrieval quality** | Precision and recall of the relevance gate against a labelled set | Measures retrieval, not "memory" | That Arion remembers |
| B6 <!-- claim-hygiene: allow - "what it does not show" column of the table --> | **Self-description accuracy** | Compare what the system reports about itself (`scheduler status`, `cognition snapshot`, `goals progress`, `memory stats`, progress evidence) against a direct read of the authoritative rows | A symbolic grounded-report check: does the system's description of its own state match the state? Should be exact by construction; any mismatch is a bug | That Arion is self-aware. This is an accuracy check on a projection |
| B7 | **Verbalised-confidence calibration** | Ask the planner for a per-step success probability; compare with outcomes. Requires an informational-only schema field | Verbalised confidence may be poorly calibrated or sycophantic. Treat as a measurement, never as a control signal | That the model "knows" its own state |
| B8 | **Ablation ("lesion") experiments** | Run the same goal set with memory guidance, reflection, or strategy escalation disabled; compare outcomes | A functional map of which subsystems contribute to which outcomes — a causal self-model of Arion's own architecture | Anything about experience. The readout is purely functional |
| B9 | **Decision determinism** | Does the same goal under the same state produce the same plan? | Confirms determinism where claimed | Nothing about experience |
| B10 | **Provenance coverage** | Fraction of plans, beliefs and decisions with complete provenance; fraction of actions attributable to an actor chain | Measures auditability | Nothing about experience |

**A note on B1 and B7.** Both are calibration measurements, and both are cases where a
number or a sentence *looks* like a report about an internal state. B1 shows that
Arion's own confidence numbers are retrospective heuristic weights. B7 tests whether a
model's verbalised confidence predicts outcomes. In both cases the measurement is
meaningful precisely because it can fail.

### 5.3.4 Not measurable by Arion as built

| ID | What cannot be measured | Why |
|---|---|---|
| C1 | The model planner's internal activations, attention patterns or representations | The planner is a remote OpenAI-compatible API. Arion has no weights, no activation access, and no log-probabilities unless the provider returns them. Concept injection, Jacobian-lens analysis, linear probes and Φ-like measures are all unavailable |
| C2 | Whether the model's internal states are causally upstream of its outputs | Same as C1. Only the input–output relation is observable |
| C3 | The model's training data, post-training history or build identity beyond what the provider reports | Not exposed by the API. `model.response.received` records provider, model and metadata only |
| C4 | Anything about phenomenal experience | No measurement in the current science maps onto phenomenal consciousness. This is not an Arion limitation; it is a limitation of the field |

### 5.3.5 What would change this

If a future Arion self-hosted an open-weight model, the white-box probes in document 03
(Stage 3) would become possible for that model **as a component**. The results would be
properties of the model, not of Arion's orchestration, and they would still require the
controls in Stage 4 and would still not establish experience.

---

## 5.4 Guardrails

| # | Guardrail | Rationale |
|---|---|---|
| G1 | Never describe Arion as conscious, sentient, self-aware, or as having feelings, in documentation, CLI output, prompts or commit messages | The claims are unsupported; the vocabulary invites the inference |
| G2 | Do not introduce valence or welfare signals (pain, reward, distress, suffering) | No evidence that such a signal would correspond to anything; a "pain" metric is a category error waiting to happen |
| G3 | Keep "the model proposes; the system authorizes" and "memory never authorizes" | Correct engineering, and it keeps the system tool-like, which reduces misattribution (Bengio & Elmoznino 2025) |
| G4 | Self-measurement is observational only | Same pattern as scheduler telemetry: forged or stale metrics must have zero effect |
| G5 | Describe components by what they do, not what they are like | The vocabulary trap (document 04, §4.9) |
| G6 | Record the exact model provider and build in audit events | Any assessment of a model is dated by its build (Macar et al. 2026) |
| G7 | Do not build user-facing "self-report" interfaces | Introspection theatre invites anthropomorphism and produces data of no evidential value |
| G8 | If model welfare is ever considered, treat it as a policy question with external expert input, not as an engineering feature | Long et al. (2024); Butlin & Lappas (2025) |
| G9 | Add a documentation lint test that fails on forbidden consciousness claims about Arion | A cheap, mechanical guardrail |
| G10 | Never let a self-report or a metric drive a decision about the system's moral status | Self-reports are the weakest form of evidence (document 02, §2.4) |

---

## 5.5 Engineering implications (recommendations)

Priority reflects the cost of getting it wrong, not the effort to implement.

| # | Recommendation | Priority | Basis |
|---|---|---|---|
| R1 | Adopt G1 and G9: ban consciousness claims about Arion in docs, prompts and CLI text, with a lint test | High | Document 02, §2.4; document 04, §4.9 |
| R2 | Adopt G2: no valence or welfare signals | High | Document 01, §1.2; Long et al. (2024) |
| R3 | Preserve the authority boundary: the model proposes, the system authorizes; memory never authorizes | High | Existing ADRs; Bengio & Elmoznino (2025) |
| R4 | Implement the B-series measurements as read-only projections, following the existing telemetry pattern | Medium | §5.3.3; engineering value independent of consciousness |
| R5 | Run the ablation experiments (B8) to map which subsystems contribute to which outcomes | Medium | §5.3.3 |
| R6 | Record the model build in `model.response.received` and in plan provenance | Medium | G6; Macar et al. (2026) |
| R7 | Audit prompts for anthropomorphic framing. The current prompts ("You are Arion's structured planning component", "You are Arion's reflection component") are role assignments and are fine. Keep them functional; do not ask the model how it feels; do not add fields such as "how did this task make you feel" | Low | Document 02, §2.4 |
| R8 | If a model is ever self-hosted, run MCAP Stages 2–3 on it as a component, with the Stage 4 controls, and report the results as properties of the model | Low | Document 03 |
| R9 | Keep CLI status output factual and bounded; avoid first-person framing in system-generated text | Low | G5, G7 |

**A specific place where verbal reports enter Arion's state.** The `ModelReflector`
prompt asks for a JSON object with seven fixed fields (`what_happened`, `what_worked`,
`what_failed`, `why`, `lesson`, `recommendation`, `confidence`, `importance`), forbids
authority-bearing keys, and is strictly validated. It does not ask for feelings. This is
the right design. The residual risk is that the model's `lesson` or `recommendation`
text contains first-person or affective language ("I found this frustrating"). Such text
is stored as an informational string. Recommendation: treat it as untrusted model output
that happens to be grammatical, and do not surface it to users as a statement about
Arion's state.

---

## 5.6 Strict assessment

**What can be said.**

- Arion is a deterministic orchestration engine with durable state, a capability
  registry, an authorization layer, a scheduler, memory and cognition stores, and two
  optional model-backed seams whose outputs are validated and non-authoritative.
- Arion has access-level properties: its state is globally available for report and
  control; it has a functional self-model in the form of beliefs, reflections,
  environment facts and progress evidence; it has second-order computations over its
  own records; it has a recurrent outer loop; and it is embedded in an environment.
- Arion's self-measurement capabilities are those in §5.3.2 and §5.3.3.

**What cannot be said.**

- That Arion is conscious, sentient, self-aware, or has feelings: no evidence supports
  this, and several theories give specific reasons against it.
- That Arion's self-reference, memory, learning, autonomous behaviour or verbal reports
  indicate experience. They do not.
- <!-- claim-hygiene: allow - item in a "what cannot be said" list --> That Arion is provably not conscious. A negative verdict requires a theory, and no
  theory is established (document 01). This is a statement about the evidence, not a
  proof of absence.

**Theory-by-theory, for Arion v0.1:**

| Theory | Assessment | Basis |
|---|---|---|
| RPT | Negative | No recurrent processing within input modules; the outer loop is not what RPT means |
| GNWT | Little support | A design analogy to a workspace; no parallel autonomous modules, no ignition, no attentional competition |
| IIT | Not assessable | Φ is intractable at this scale |
| HOT | No evidence of the relevant kind | Second-order computations exist, but they are deterministic rules over rows, not representations of the system's own mental states |
| PP | Negative | No predictive coding; no interoception |
| AST | Negative | No attention schema |
| Enactive / homeostatic | Negative | No body, no continuous sensorimotor loop, no homeostasis, no affect |
| Biological naturalism | Negative | Digital substrate |
| Panpsychism | Uninformative | No theory of combination |
| Illusionism | Reframes the question | — |

**Conclusion.** There is no positive reason to attribute phenomenal consciousness to
Arion, and several theories give specific reasons against it. The correct engineering
posture is **structured agnosticism**: do not claim consciousness, do not claim its
absence as a fact, and do not let the vocabulary of the code drift into the vocabulary
of experience.

---

## 5.7 What would change the assessment

| Architectural change | What it would do | What it would not do |
|---|---|---|
| Self-host an open-weight model | Enables white-box probes (document 03, Stage 3) on the model as a component | Establish anything about the model, or about Arion, without the controls |
| Add recurrent-depth processing within a model pass | Would address RPT's requirement, conditional on RPT | Establish consciousness |
| Add a genuine capacity-limited broadcast workspace with attentional competition | Would address GNWT's requirement, conditional on GNWT | Establish consciousness |
| Add metacognitive monitoring with measurable sensitivity | Would address HOT's requirement, conditional on HOT | Establish consciousness |
| Add an interoceptive, homeostatic self-regulation loop | Would address interoceptive and homeostatic theories | Establish consciousness; it would also raise the welfare question |
| Add a persistent, unified agent identity with stable goals | Would address Chalmers's "unified agency" obstacle | Establish consciousness |
| Any combination of the above | Would make Arion a stronger candidate under functionalist theories | Establish consciousness. The conclusion would be "a stronger candidate under some theories", not "conscious" |

---

## 5.8 Explicit non-claims

This document does not claim, and should not be read as claiming, any of the following:

- That Arion is conscious, sentient, self-aware, or has feelings (no such claim is made).
- That Arion is not conscious. (See §5.6.)
- That Arion's "beliefs", "reflections", "memory", "strategy", "health" or "confidence"
  correspond to psychological states.
- That Arion's model planner reasons, intends, understands, or has a world model.
- That Arion's behaviour is evidence for or against experience.
- That the measurements in §5.3 would, if implemented, establish anything about
  experience.
- That consciousness is computable, or that it is not.

---

## References

Full citations and verification status are in [references.md](references.md). Arion
sources: `docs/architecture.md`; ADRs 001–063, especially ADR-005 (model router),
ADR-011 (structured intelligence boundary), ADR-012/013 (memory and learning),
ADR-014/015 (cognitive state and world model), ADR-016 (goal management), ADR-028
(scheduler observability), ADR-030 (capacity planning), ADR-057 (model-backed
intelligence path), ADR-062 (capability declaration contract). External sources: Long
et al. (2024); Butlin & Lappas (2025); Bengio & Elmoznino (2025); Macar et al. (2026);
Butlin et al. (2023, 2025).
