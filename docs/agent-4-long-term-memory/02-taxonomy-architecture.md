# 02 — Memory Taxonomy & Unified LTM v2 Architecture (Tasks 2–3)

**Deliverable:** Memory architecture. Companion schema: [`03-schema.md`](03-schema.md).

---

## 1. The five memory types, distinguished

The mission asks for explicit distinctions between episodic, semantic,
procedural, working, and system memory. Arion already implements four of the
five implicitly (ADR-014's five-layer model); what is missing is (a) a precise
contract per type — write path, read path, lifetime, trust class, mutation
rules — and (b) an explicit name for the one layer that must **never** be
learned: system memory.

| Type | Question it answers | Content | Current store (verified) | LTM v2 store |
|---|---|---|---|---|
| **Working** | What am I doing *right now*? | The bounded context the planner/executor holds for one invocation: retrieved episodes, reflections, guidance, environment snapshot, plan history, strategy | `PlanningContext` built per planning call (`engine.py:_build_planning_context`), never persisted; task checkpoints for execution state | Same contract, made explicit: derived-on-demand, character-bounded, **never the sole copy of anything durable**; optional persisted scratchpad for long-horizon goals (`working_contexts`, `03` §5) |
| **Episodic** | What happened? | One structured record per terminal task: goal, plan shape, resources (presented), outcome, failures, denials, verification, recovery; plus the reflection (lesson) and consolidation (merged lessons) records | `episodic_memories`, `reflections`, `consolidations` (`memory/store.py`) | Unchanged core + **status/tier columns** (active → compressed → archived; retracted) so episodes can age without being deleted (G9) |
| **Semantic** | What is true? | Facts about the world, the user, and Arion's own environment, decoupled from any single episode: "host X rejects http.get", "user prefers short summaries", "capability Y is registered" | `beliefs` (category semantic/preference), `preferences`, `environment_facts`, `goal_plans` (`cognition/store.py`) | **`mem_claims`** — typed `(subject, predicate, object)` with fact_class, trust tier, corroboration count, status lifecycle, contradiction links (G4/G5/G7/G8) |
| **Procedural** | How do I accomplish things? | Reusable action knowledge: avoid/prefer guidance over (capability, action, resource), strategy selection history, how-to lessons with preconditions | `MemoryGuidance` (derived at retrieval), `strategy_outcomes`, procedural beliefs, `goal_plans` version history | Procedural **claims** (kind=procedural, precondition/postcondition fields) + strategy outcomes unchanged; guidance keeps deriving deterministically from claims+episodes |
| **System** | What am I allowed to do, and who am I? | Capability registry, ActionSpec metadata (scope/risk/retry-safety/resource kinds), PermissionPolicy, resource boundaries, approval state machine, configuration | **Code + git-versioned config only** (`capabilities/`, `orchestration/authz.py`, ADR-006/009/062) | **Unchanged and deliberately non-learned.** No learning path writes here; only operator config (git) does. This is the authority firewall (S1) made structural |

### 1.1 Why the distinctions matter operationally

Each type has a different **corruption profile**, so each gets different
defenses (full threat mapping in [`10-threat-model.md`](10-threat-model.md)):

- **Working memory** is transient: corruption risk is *contamination of the
  current decision* — defended by budgets, gates, provenance, and the fact
  that it is rebuilt from durable layers every invocation.
- **Episodic memory** is append-only evidence: corruption risk is *false or
  injected records* — defended by structured schemas, privacy rules at write,
  reflection validation, and idempotency (S2/S3/S4/S6).
- **Semantic memory** is derived belief: corruption risk is *wrong generalization,
  stale facts, uncorroborated leaps* — defended by corroboration-before-promotion,
  trust tiers, fact-class TTLs, contradiction detection (the four v2 additions).
- **Procedural memory** changes future behavior directly: corruption risk is
  *learned habits that degrade plans* — defended by outcome feedback (a
  guidance that keeps losing is demoted) and non-mutating transforms (S1).
- **System memory** must be uncorruptible by learning: enforced by
  construction — there is no code path from any memory table to the policy
  decision, and v2 adds tests that keep it that way for every new object
  (claims included).

### 1.2 Cross-cutting: archival memory

Not a sixth type but a **lifecycle state** of the others: rows that are
expired/retracted/quarantined/compressed/archived. Rule P11 (`02` §3):
archival is a *status transition*, never a `DELETE`, except through the
existing operator `prune` seam (dry-run, importance floor, bounded batches).

## 2. Target architecture (LTM v2)

```
            ┌──────────────────────────────────────────────────────────────┐
            │                    SYSTEM MEMORY (authoritative)             │
            │   PermissionPolicy · CapabilityRegistry · ActionSpec ·       │
            │   boundaries · config            — code + git, NEVER learned │
            └───────────────▲──────────────────────────────────────────────┘
                            │  read-only advice flows UP into planning;
                            │  nothing in the memory layers flows DOWN here
 execution / verification   │
        │                   │
        ▼                   │
 ┌─────────────┐   ┌────────┴─────────┐
 │ Senses:     │   │ WORKING MEMORY   │  built per invocation, bounded
 │ capability  │──►│ PlanningContext  │  (episodes+claims+guidance+env+
 │ observations│   │ (digest ≤ budget)│   strategy+plan history+recovery)
 │ events      │   └────────┬─────────┘
 └─────────────┘            │ retrieval: FTS5 candidates + 4-factor score
        │                   │ (relevance · recency · reliability · task-fit)
        ▼ write (idempotent,│ private, validated)
 ┌──────────────────────────┴─────────────────────────────────────┐
 │ EPISODIC LAYER   episodes ─ reflections ─ consolidations       │
 │      (what happened; structured evidence, append-only)         │
 └──────────────┬─────────────────────────────────────────────────┘
                │ CONSOLIDATION PIPELINE (periodic, deterministic):
                │   reflect → distill → corroborate → promote
                ▼
 ┌────────────────────────────────────────────────────────────────┐
 │ KNOWLEDGE LAYER  mem_claims (semantic/procedural/preference/   │
 │   environment) — typed predicates, fact_class, trust tier,     │
 │   corroboration count, status lifecycle                        │
 │                                                                │
 │   guardrails:  contradiction resolver ◄──► correction service  │
 │                (detect, queue, resolve)   (retract/supersede,  │
 │                compression worker          append-only audit)  │
 │                (tier, summarize, tombstone)                    │
 └──────────────┬─────────────────────────────────────────────────┘
                │ outcome feedback: verification + terminal episodes
                │ confirm / contradict / expire claims
                ▼
 ┌────────────────────────────────────────────────────────────────┐
 │ AUDIT & PROOF   mem_events (hash-chained) · planning.memory.   │
 │ influence · audit_events · benchmark harness (retrieval        │
 │ accuracy + decision improvement, memory-off control arm)       │
 └────────────────────────────────────────────────────────────────┘
```

### 2.1 Data flow, end to end

1. **Capture** — a task reaches a terminal state; `build_episode_from_task`
   produces one structured Episode (idempotent per task; privacy rules at
   write). Unchanged from v1.
2. **Reflect** — deterministic reflector (or validated model reflector)
   produces one Reflection per episode. Unchanged (S4).
3. **Distill** *(new)* — a deterministic distiller turns episodes+reflections
   into **candidate claims**: typed `(subject, predicate, object, fact_class,
   evidence_refs)`. Free-text lessons stay evidence on the episode/reflection;
   only structured statements become claims.
4. **Corroborate & promote** *(new)* — a candidate joins an existing claim
   when subject+predicate+object match (or contradicts — see step 6);
   corroboration counts **independent** sources; promotion to `active`
   requires ≥2 independent corroborations or one T0/T1-tier source;
   single-source T3 (external observation) stays `quarantined` forever unless
   corroborated. Unchanged-invariant: promotion writes are DB-claimed
   (first-writer-wins), so concurrent learners cannot double-count.
5. **Retrieve & apply** — retrieval (see `04`) scores claims and episodes on
   relevance × recency × reliability × task-fit; working memory assembles the
   bounded digest; guidance derives deterministically; the planner may change
   its plan; `planning.memory.influence` audits the IDs involved.
6. **Verify & contradict** *(new)* — every terminal outcome is checked
   against the claims it consulted: confirmed claims gain corroboration and
   `last_confirmed_at`; contradicted claims trigger the **contradiction
   resolver** (rule-based resolution or operator queue). Stale claims hit
   their fact-class TTL and are revalidated or expired.
7. **Compress & archive** *(new, periodic)* — old episodes are summarized
   into consolidations/claims and moved to a compressed tier (fact-preservation
   rules in `05` §1); operator `prune` remains the only row-deletion path.
8. **Correct** *(new, on demand)* — an operator (or a deterministic rule,
   e.g. verification failure) can retract/supersede any claim or episode;
   corrections are append-only, hash-chained, and propagate flags to
   everything derived from the corrected source (`06` §2).

### 2.2 What deliberately does NOT change

- The authority firewall (S1): no memory object — episode, reflection,
  guidance, belief, or claim — is readable by `PermissionPolicy`, and no v2
  object gains an authority field (the reflection `FORBIDDEN_FIELDS` pattern
  extends to claim distillation: a distilled claim with `scope`/`grant`/
  `policy`-shaped predicates is rejected at the schema boundary).
- Determinism (S8): every new mechanism ships with a deterministic reference
  implementation; model-backed variants (distiller, reflector) sit behind
  validation + trust tiers exactly like `ModelReflector` does today.
- Idempotency & crash recovery (S3): the consolidation pipeline is a
  restart-safe catch-up pass over lifecycle states, mirroring
  `learn_from_terminal_tasks`.
- Single SQLite file, stdlib-only, WAL (G-solved in `07`).

## 3. Design principles

| # | Principle | Consequence |
|---|---|---|
| P1 | **Advice, never authority** | memory → planning only; policy reads nothing from memory; enforced by tests per new object type |
| P2 | **Structure over transcript** | typed claims; free text is bounded evidence, never executable content |
| P3 | **Provenance is mandatory** | no claim without ≥1 source edge; no guidance without episode provenance; "why believed?" is a query, not archaeology |
| P4 | **Corroborate before promote** | single unverified source ⇒ quarantined; independence counted at storage level |
| P5 | **Contradictions are first-class** | detected on write and on feedback; resolved by tier→recency→operator rules; never silently overwritten |
| P6 | **Corrections are append-only** | retract/supersede preserve every prior version; hash-chained audit; derived objects get `derived_from_retracted` flags |
| P7 | **Bounded consumption** | every model-visible surface has a character budget + defined truncation order (extends `ContextBudget`/`digest()`) |
| P8 | **Deterministic by default** | reference paths offline-testable (ADR-008); model paths validated, tiered, fallback-able |
| P9 | **Measure, don't assume** | every mechanism ships with a benchmark and a memory-off control arm (`08`); a feature with no measurable decision improvement is a bug |
| P10 | **Fail closed on malformed data** | schema validation at every write boundary; invalid ⇒ rejected + event, never stored leniently |
| P11 | **Deletion is a status, not a DELETE** | expire/retract/quarantine/archive are transitions; rows leave only via operator `prune` |
| P12 | **Privacy at write time** | keys-not-values, presented resources, bounded errors, no prompts/responses/secrets — extended verbatim to claims and corrections |

## 4. Component map

| Component | Status | Responsibility | Doc |
|---|---|---|---|
| `MemoryStore` (episodes/reflections/consolidations) | exists, extended | episodic capture, invariants, prune | `01` §2.1 |
| `MemoryRetriever` / `build_planning_context` | exists, **rewritten candidate generation + scoring** | retrieval, budgets, provenance | `04` |
| `MemoryGuidance` / `apply_guidance_to_steps` | exists, source extended to claims | procedural influence on plans | `01` §2.3 |
| `MemoryConsolidator` | exists, extended | lesson merging; v2 adds claim distillation downstream | `04` §3 |
| `CognitiveState` / `SQLiteCognitiveStore` / `DeterministicBeliefDeriver` | exists, **superseded at the write path by the claim store** (kept as legacy read path until migration completes) | beliefs, preferences, environment facts | `03` §7 |
| `WorldStateMonitor` | exists, **consumed with staleness filtering** | environment change/staleness | `05` §3 |
| **`ClaimStore` + `mem_claims`** | **new** | typed semantic/procedural knowledge, lifecycle, corroboration | `03` §2 |
| **`ContradictionResolver`** | **new** | detect/queue/resolve conflicts | `05` §2 |
| **`CorrectionService` + `mem_events` hash chain** | **new** | retract/supersede/annotate, tamper-evidence | `06` |
| **`CompressionWorker`** | **new** | tiering, fact-preserving summarization | `05` §1 |
| **`MemoryBench` harness** | **new** | retrieval-accuracy + decision-improvement benchmarks | `08` |
| Authority layer, scheduler, execution, audit_events | untouched | — | — |

## 5. Object lifecycles (state machines)

**Claim** (knowledge-layer object):

```
            ┌────────────┐  ≥2 independent corroborations
 candidate ►│ quarantined│  or 1× T0/T1 source
            └─────┬──────┘──────────────┐
                  │ corroborated        │ operator retraction
                  ▼                     ▼
             ┌─────────┐   supersede   ┌────────────┐
             │ active  │──────────────►│ superseded │   (history kept)
             └──┬───┬──┘               └────────────┘
   TTL/revalid. │   │ contradiction lost
                ▼   ▼
          ┌─────────┐  ┌─────────────┐
          │ expired │  │ retracted   │  (excluded from retrieval,
          └─────────┘  └─────────────┘   rows retained, P11)
   orthogonal: compression tier ∈ {hot, warm, archived} (episodes only)
```

**Episode** (episodic-layer object): v1 lifecycle `recorded → reflected →
consolidated` is unchanged; v2 adds terminal tiers `compressed → archived`
(status flips + summary pointers; the row itself leaves only via operator
`prune`) and a `retracted` status for corrected episodes.

**Working context**: created per invocation, consumed once, never durable
(unless the optional `working_contexts` scratchpad is enabled for a goal, in
which case it carries `expires_at` and is disposable — P11 applies to
durable knowledge only).
