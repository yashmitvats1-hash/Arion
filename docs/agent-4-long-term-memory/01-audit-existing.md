# 01 — Audit of Existing Memory & Persistence Mechanisms (Mission Task 1)

**Status:** design input for LTM v2. Verified against branch
`arena/774aeba4-arion` @ `8e490ef` on 2026-12-03. Every citation below is a
file (and line where load-bearing) in this repository; every performance
number was measured by running the real code (§5).

---

## 1. Persistence substrate

One SQLite database file (WAL mode, `busy_timeout=10000`) holds **all**
durable state. Composition root: `arion/bootstrap.py` (memory on by default,
lines 133–169; engine wiring line 221). Abstractions behind it: `Storage`
(core state, `arion/state/store.py`, ~5,300 lines), `MemoryStore` protocol
(`arion/memory/interface.py`), `SQLiteCognitiveStore`
(`arion/cognition/store.py`). Thread safety: per-connection `RLock`
(`_threadsafe` decorator); cross-process safety: `BEGIN IMMEDIATE` claims +
DB-level unique indexes (first-writer-wins, loser adopts canonical row).

### Table inventory (verified `CREATE TABLE` statements)

| Subsystem | Tables | Source |
|---|---|---|
| Core state | `goals`, `tasks`, `checkpoints`, `audit_events`, `approval_requests`, `mutation_recoveries`, `mutation_locks`, `mutation_lock_waiters` | `state/store.py:68–181` |
| Scheduler | `scheduler_work`, `scheduler_config`, `scheduler_instances`, `scheduler_goal_weights`, `scheduler_goal_state`, `scheduler_goal_reservations`, `scheduler_goal_ceilings`, `scheduler_events` | `state/store.py:183–255` |
| Webhooks | `webhook_subscriptions`, `webhook_secret_versions`, `webhook_deliveries`, `webhook_sequence` | `state/store.py:257–320` |
| Episodic memory | `episodic_memories`, `reflections`, `consolidations` | `memory/store.py:24–73` |
| Cognition | `beliefs`, `preferences`, `environment_facts`, `goal_plans`, `strategy_outcomes` | `cognition/store.py:64–127` |

Memory-relevant durability invariants already enforced **at the DB level**
(not just in process code):

- `idx_episodes_task_unique` — exactly one episode per task
  (`memory/store.py`, init-time legacy dedup + unique index).
- `idx_reflections_episode_unique` — exactly one reflection per episode.
- `idx_consolidations_source_key` — exactly one consolidation per canonical
  (order-independent, `canonical_source_key`) source-episode set.
- `idx_beliefs_active_identity` — partial unique index: one **active** belief
  revision per `(category, statement)` (`cognition/store.py:79` note, index
  created at `:171`).
- `idx_preferences_key_user` — one preference per `(key, user)`.
- `idx_facts_key` — one environment fact per key (versioned in place).

## 2. The memory subsystems as built

### 2.1 Episodic memory + reflection (`arion/memory/`, ADR-012/013)

- **`Episode`** (`memory/models.py`): structured summary of one terminal task —
  goal (≤500 chars), plan steps with **param key names only**, actions,
  declared **resources** (presented/redacted + fingerprint, never raw values),
  outcome ∈ {completed, failed, denied, recovered}, verification
  (passed/failed/**unverifiable** step indices, ADR-060 D9), bounded failures
  (≤500 chars, typed category), authorization denials, recovery flags, tags,
  importance ∈ [0,1], lifecycle ∈ {recorded, reflected, consolidated}.
  `__post_init__` rejects malformed records (fail-closed).
- **`Reflection`**: structured lesson (`what_happened/what_worked/
  what_failed/why/lesson/recommendation`, confidence ∈ {low,medium,high},
  importance). `DeterministicReflector` (template-based, offline, ADR-008) and
  `ModelReflector` (model-backed) share the protocol; **all** model output is
  strictly validated by `memory/reflection_schema.py` — unknown fields
  rejected, and a `FORBIDDEN_FIELDS` set (scope, permissions, actor, grant,
  approve, authorization, register, boundary, allowed, policy, …) makes
  authority-bearing reflections a hard error; engine falls back to the
  deterministic reflector and emits `reflection.validation.failed`.
- **Lifecycle builder** (`memory/lifecycle.py`): `build_episode_from_task`
  converts a terminal `Task` + audit events into an Episode; outcome
  classification distinguishes true mid-execution recovery; importance is
  outcome-weighted (failed 0.7 > denied 0.65 > recovered 0.6 > completed 0.5).
- **Engine integration** (`orchestration/engine.py`): `_record_memory` is
  called from ~12 terminal paths (lines 550, 2206, 2530, 2619, 2933, 2962,
  3009, 3112, 3369, 3659, 3968, 4035); idempotent via
  `get_episode_by_task` + DB indexes; `learn_from_terminal_tasks(limit=200)`
  (line 5453) is a restart-safe catch-up pass for crash-mid-learning episodes.
  Memory failure never changes task outcome (best-effort, wrapped).
- **CLI**: `arion memory episodes|reflections|search|stats|consolidate|
  inspect|prune` (read-only + operator actions; `interfaces/cli.py:70–107`).

### 2.2 Retrieval + bounded context (`memory/retrieval.py`)

`MemoryRetriever.retrieve(goal, top_k, capability, outcome, failure_category,
tag, capabilities)` scores candidates: **2.0·goal-token overlap +
1.0·capability-tag match + outcome salience (failed +1.5 / denied +1.0 /
recovered +0.5) + 0.5·importance**, recency as tie-break, with a **relevance
gate** (no shared token or capability ⇒ never retrieved) and a caller-supplied
capability precision gate. `build_planning_context` assembles a
`PlanningContext` (episodes + linked/recent reflections + deterministic
`MemoryGuidance` + provenance IDs) and `digest()` enforces a hard character
budget with a defined truncation order (environment → guidance → reflections →
episodes). Context is injected into planning; `planning.memory.influence`
audits which IDs influenced which plan (IDs/counts only, never contents).

### 2.3 Guidance (procedural influence) (`memory/guidance.py`)

`MemoryGuidance` (avoid | prefer | informational; capability/action/resource;
reason/recommendation/confidence; episode+reflection provenance) and
`apply_guidance_to_steps`: a **non-mutating** plan transform — resource
substitution, action substitution (adopting the substitute action's
verification from `ActionSpec`), or drop; original plan retained; every
decision recorded (`PlanTransformation.decisions`, audited via
`planning.memory.transformation`). Redacted resources can only produce
`informational` guidance (`review_resource`) — never executable substitution.
Authority tests exist (`tests/test_guidance_authority.py`,
`tests/test_learning_authority.py`).

### 2.4 Consolidation (`memory/consolidation.py`)

Deterministic, explainable, no embeddings: group episodes by
(outcome, capability set, failure category) + goal-token similarity ≥0.5;
merge deduplicated lessons (≤800 chars) into `ConsolidationRecord`s with
immutable canonical source identity; idempotent (one consolidation per source
set, DB-enforced); **never deletes**; importance boost for repeated lessons
(+0.1 per extra member); `decayed_importance` (30-day half-life) available for
scoring. Engine emits `memory.consolidated` only for records it actually
created (race-safe).

### 2.5 Cognitive state (`arion/cognition/`, ADR-014/015)

- **`Belief`** (semantic/procedural/preference/environment): bounded statement
  (≤600), confidence/importance ∈ [0,1], **provenance dict restricted to
  {episode_ids, reflection_ids, guidance_ids, consolidation_ids}**
  (`PROVENANCE_KEYS`), source ∈ {deterministic, model}, **append-only
  versioning**: revision = new row, `superseded_at` set on the old one;
  `persist_belief` claim semantics (strictly-higher confidence supersedes;
  equal/lower adopts canonical).
- **`DeterministicBeliefDeriver`**: rules map guidance/reflections → beliefs
  (denied ⇒ "not permitted", failed ⇒ "fails (category)", prefer ⇒
  "achievable", lesson/recommendation ⇒ procedural); confidence =
  {low:0.4, medium:0.7, high:0.9} × (0.5 + 0.5·importance); deduped by
  `(category, statement)` keeping highest confidence.
- **`Preference`** (user/inferred/model sourced, provenance),
  **`EnvironmentFact`** (versioned per key), **`WorldStateMonitor`**: change
  detection (`world.state.changed`), `stale_facts(max_age_days=7)`,
  `changed_since`.
- **`CognitiveState` facade**: `refresh_from_memory(limit)` (derive+store
  beliefs; CLI `arion cognition snapshot --refresh`), `snapshot()`.
- **Strategy learning** (ADR-015/016): `goal_plans` (immutable plan versions
  per goal) + `strategy_outcomes` (durable outcome per plan version) feed
  `StrategySelector.select(..., previous_strategies, outcome_history)` —
  escalation instead of repeating failed strategies; `strategy.selected`
  event with provenance.

### 2.6 Observability (memory-relevant event kinds, `observability/events.py:65–76`)

`memory.episode.recorded`, `memory.retrieval.completed`,
`memory.consolidated`, `memory.learning.catchup`, `memory.pruned`,
`reflection.created/.requested/.validation.passed/.validation.failed`,
`planning.context.created`, `planning.memory.influence`,
`planning.memory.transformation`, `planning.recovery.advisory`,
`strategy.selected`, `world.state.changed`. Events carry IDs/counts/tags —
never full memory contents (verified against ADR-033/057 conventions).

### 2.7 Archival / pruning (`memory/store.py:654–770`, ADR-014 addendum)

Operator-invoked `prune(older_than, max_episodes, batch_size∈[1,5000],
keep_importance, dry_run)`: fail-closed validation, deterministic candidate
selection before delete, importance floor protects salient failures,
count-cap overrides floor, bounded SELECT-then-DELETE batches, idempotent,
**consolidations never pruned**, touches only `episodic_memories` +
`reflections` (authority isolation tested: `tests/test_prune_authority.py`).
Cognition side: `prune_superseded_beliefs`, `prune_goal_plans`
(`cognition/store.py:894, 972`). Checkpoints/scheduler events/webhook
deliveries have their own retention prunes.

### 2.8 Privacy rules (verified in code, not just docs)

- Param **values** never stored; only key names (`lifecycle.py`).
- Resource values stored as **presented display + SHA-256 fingerprint +
  redacted flag** via `resource_identifiers.present_resource` (ADR-037); URL
  query/fragment omitted; display bounded to 300 chars.
- Error text bounded (500 chars), denials bounded (200), no raw prompts or
  model responses anywhere (store docstring + `tests/test_memory_security.py`,
  `tests/test_poisoning.py`).

## 3. Strengths that LTM v2 must preserve (invariant list)

| # | Invariant | Enforced by |
|---|---|---|
| S1 | Memory informs planning; **memory never authorizes** | no code path reads memory in authorization; `tests/test_learning_authority.py`, `test_guidance_authority.py`, `test_poisoning.py` |
| S2 | One episode per task; one reflection per episode; one consolidation per source set | DB unique indexes + first-writer-wins claims (`tests/test_reflection_invariant.py`, `test_consolidation_invariant.py`) |
| S3 | Learning is idempotent end-to-end and crash-recoverable (catch-up pass) | `learn_from_terminal_tasks`, lifecycle states |
| S4 | Malformed/adversarial model output cannot be stored | `reflection_schema` + FORBIDDEN_FIELDS + fallback |
| S5 | Memory is bounded at every consumption point | `ContextBudget`, `digest()` char budget + truncation order, bounded CLI views |
| S6 | Privacy: keys not values, presented not exact resources, bounded errors, no secrets/prompts | `lifecycle.py`, `resource_identifiers.py`, security tests |
| S7 | History is never rewritten; deletion only via explicit operator prune | consolidation/`prune` semantics, belief supersession |
| S8 | Everything deterministic & offline-testable (no LLM required) | ADR-008; deterministic reflector/deriver/guidance |
| S9 | Provenance IDs flow episode→reflection→guidance→belief→plan context | `PlanningContext.provenance`, `planning.memory.influence` |
| S10 | Memory failure never breaks execution or planning | engine try/except wrappers |

## 4. Gap register (evidence-backed; each gap maps to a v2 design section)

| ID | Gap | Evidence (file:line / behavior) | Severity | v2 fix |
|---|---|---|---|---|
| **G1** | **Retrieval recall collapses with store age.** `retrieve()` pulls candidates via `search_episodes(limit=max(50, top_k*4))` with **no text filter**, and `search_episodes` is `ORDER BY created_at DESC LIMIT ?` ⇒ only the 50 newest episodes are ever candidates, regardless of DB size. An old-but-highly-relevant episode is unreachable forever. Reflections similarly: `list_recent_reflections(limit=9)`. | `memory/retrieval.py:40,61`; `memory/store.py:438–442` | **Critical** (the single biggest quality defect) | `04` §2: FTS5 + indexed candidate generation |
| **G2** | No lexical index: `goal LIKE '%text%'`, `tags LIKE '%cap%'` over JSON blobs — linear scan, no stemming/ranking; fine at 10k rows (measured §5) but degrades and cannot rank. | `memory/store.py:419–443` | High | `03` §4: FTS5 virtual tables |
| **G3** | No semantic (embedding) layer — explicitly deferred by ADR-012/013 decision. Acceptable **if** lexical+structured recall is fixed and corpus stays small; needs a re-evaluation trigger. | `interface.py:4`, `retrieval.py:5` docstrings | Medium (deferred w/ criteria) | `07` §6: trigger criteria + sidecar design |
| **G4** | **No contradiction detection.** Belief dedup is exact `(category, statement)` text equality; two active beliefs can say opposite things ("http.get on host X is achievable" vs "http.get on host X always fails") and both reach planning context. | `cognition/store.py:79,171`, `deriver.py` dedupe rules | **Critical** | `05` §2: contradiction resolver |
| **G5** | **No expiration/obsolescence for derived knowledge.** `decayed_importance` exists but is only used inside consolidation; beliefs never decay or expire; environment facts get a `stale` flag (7d) that **planning ignores** (`_build_planning_context` passes `facts[:20]` unfiltered). | `consolidation.py:58–74`; `engine.py:5213–5214`; `world_state.py:stale_facts` | High | `05` §3: fact-class TTLs + revalidation |
| **G6** | **No correction/retraction mechanism.** Episodes immutable after record (lifecycle flips only); beliefs can be superseded only by a strictly-higher-confidence revision *of the same statement*; there is no operator/audit path to say "this memory is false" — prune deletes by age/count, never by truth. | `memory/store.py` (no status column); `cognition/store.py:persist_belief` | **Critical** | `06` §2: corrections + tombstones |
| **G7** | Provenance exists but is **ungraded**: binary `source ∈ {deterministic, model}`; no trust tier for external observations (T3 content can shape preferences/facts); no "why is this believed?" query beyond reading a dict. | `cognition/models.py` (BELIEF_SOURCES, PROVENANCE_KEYS) | High | `06` §1: trust tiers |
| **G8** | **No corroboration/promotion threshold.** One episode ⇒ one reflection ⇒ one belief; ten independent confirming episodes do not raise confidence (deriver maps confidence from a single reflection's fixed label). A single uncorroborated model reflection carries the same structural weight as a verified deterministic outcome. | `deriver.py:_confidence`, `_CONFIDENCE_MAP` | High | `04` §3: corroboration counting |
| **G9** | **No compression hierarchy.** Consolidation merges *lessons* (≤800 chars) but full episodes live forever; prune is binary delete; no summarize-and-tombstone tier, so storage grows linearly with tasks while retrieval quality (G1) decays. | `consolidation.py`, `store.py:prune` | Medium | `05` §1: tiers + fact-preserving compression |
| **G10** | **No quantitative benchmarks.** 36 memory-domain test files / ~365 test functions assert invariants and the Plan-A≠Plan-B acceptance gate, but there is no Recall@k/MRR, no memory-on-vs-off success-rate A/B, no regression thresholds — "memory helps" is currently unmeasured. | `tests/` inventory (§6) | **Critical** (mission restriction) | `08`: benchmark suite |
| **G11** | Working memory is per-invocation only: `PlanningContext` is built fresh per planning call and not persisted; long-horizon reasoning state lives in checkpoints/plan history implicitly. No scratchpad for multi-step goal state between runs. | `engine.py:5154`, `models.py:PlanningContext` | Low-Medium | `02` §2 (explicit working-memory contract), `03` §5 (optional table) |
| **G12** | **No tamper-evidence.** `audit_events` rows are unchained; memory/cognition rows have no checksums; a writer with DB file access can silently rewrite or delete history (e.g., erase denial records) with no detection. | `state/store.py:101–110` | Medium (local-threat) | `03` §6 (hash-chained `mem_events`), `10` T8 |
| **G13** | Retrieval scoring ignores **reliability**: no confidence, corroboration, staleness, or contradiction term; outcome salience is the only quality signal. | `retrieval.py:63–84` | High | `04` §4: reliability term |

## 5. Measured performance (probes against the real code)

**Method.** Two probe scripts run on this sandbox (2026-12-03), Python 3,
stdlib `sqlite3` 3.40.1, WAL mode, temporary DB files, synthetic episodes with
randomized goals/outcomes/tags (seeded where relevant). Inserts go through the
public `record_episode`/`record_reflection` API (including dedup checks and
index maintenance). Numbers are this machine's absolute values — treat shape
and ratios as the portable signal, not the millisecond figures.

| Operation | 1,000 episodes | 10,000 episodes (+5,000 reflections) |
|---|---|---|
| Insert throughput | 0.396 ms/episode | 0.441 ms/episode (4.41 s total) |
| DB size | 647 KB (~650 B/episode) | 6.3 MB (~630 B/episode) |
| `search_episodes(limit=50)` | ~1.07 ms | 0.94 ms |
| `MemoryRetriever.retrieve(top_k=5, capabilities)` | ~1.12 ms | 1.12 ms |
| `build_planning_context` (full, incl. digest) | ~1.18 ms | 1.41 ms (digest ≈ 2.2 KB) |
| `list_recent(10)` | — | 0.24 ms |
| `MemoryConsolidator.consolidate(limit=200)` | — | 16.9 ms (created 27 records) |

Observations that drive the design:

1. **Write path is cheap** (~0.45 ms/episode) — no bottleneck; v2 can afford
   extra derived rows (claims, provenance edges, events).
2. **Retrieval latency is flat** (≈1.1–1.4 ms) *because* the candidate window
   is capped at 50 rows — the flatness is the symptom of **G1**, not a virtue.
   Recall, not latency, is the failing dimension.
3. **Storage is linear** (~630 B/episode) and consolidation does not shrink
   the store (by design) — hence G9 tiering matters at 100k+ episodes.
4. Consolidation scans are cheap at `limit=200` (17 ms) — a nightly/periodic
   worker is viable without scheduling changes.
5. FTS5 and json1 are **available** in the bundled SQLite (verified:
   `CREATE VIRTUAL TABLE ... USING fts5` + `json_extract` both work on
   sqlite 3.40.1) — the lexical fix (G2) needs **no new dependency**, keeping
   the stdlib-only policy and ADR-008 determinism intact.

## 6. Test-coverage inventory (memory domain)

36 test files (pattern: `memory|learning|cognition|poisoning|consolidation|
reflection|guidance|belief|prune|strategy`) / ~365 test functions cover:
memory store & context
(`test_memory.py` 12, `test_memory_context.py` 3, `test_memory_cli.py`,
`test_memory_inspect_cli.py`), learning lifecycle & restart
(`test_learning*.py`, `test_memory_lifecycle.py`), reflection invariants &
validation (`test_reflection_invariant.py`, `test_reflection_validation.py`,
`test_memory_reflection.py`), consolidation (`test_consolidation.py` 7,
`test_consolidation_invariant.py`, `test_refresh_consolidations.py`),
guidance hardening & authority (`test_guidance_hardening.py`,
`test_guidance_authority.py`, `test_learning_authority.py`), cognition
(`test_cognition.py`, `test_cognition_authority.py`, `test_belief_invariant.py`,
`test_cognitive_prune.py`), pruning authority/CLI/restart
(`test_prune_*.py`, `test_memory_prune.py` 14), poisoning & security
(`test_poisoning.py`, `test_memory_security.py`,
`test_sensitive_error_boundary.py`), strategy learning
(`test_strategy_learning.py`, `test_strategy_outcome_*.py`), model-backed
paths (`test_model_reflection_wiring.py`, `test_m9a_*.py`).

**What is not covered anywhere:** old-episode recall at scale (G1),
contradictions (G4), expiry (G5), corrections (G6), trust grading (G7),
corroboration (G8), compression fact-preservation (G9), quantitative retrieval
/decision benchmarks (G10), tamper-evidence (G12), reliability-aware ranking
(G13). The 30 test cases in [`09-test-cases.md`](09-test-cases.md) close
exactly these holes and re-assert the critical v1 invariants against v2.

## 7. Audit verdict

LTM v1 is a well-engineered **experience journal**: idempotent, private,
bounded, auditable, and firewalled from authority. It is **not yet a reliable
long-term memory**: it cannot find its own old memories (G1), cannot notice
that two memories disagree (G4), cannot be told one is wrong (G6), cannot age
out stale knowledge (G5), cannot grade where knowledge came from (G7), and
cannot prove it makes Arion better (G10). LTM v2 (sections `02`–`08`) adds
exactly those capabilities without touching any v1 invariant (S1–S10).
