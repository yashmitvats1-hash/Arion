# 03 — Unified Memory Schema (Task 3; Deliverable: Database/Schema Proposal)

**Status:** design proposal. Additive-only migrations on the existing single
SQLite file (WAL, stdlib `sqlite3` 3.40.1 — FTS5 and json1 verified available,
`01` §5). Follows the repository's established migration style:
`executescript` + `PRAGMA table_info` checks + repair-before-index +
idempotent reopen (as in `memory/store.py` init and `cognition/store.py`).
No new dependencies, no ORM, no migration framework, no background daemon.

---

## 1. Design rules for the schema

1. **Additive only.** No v1 column changes meaning; new columns get defaults
   that preserve current behavior. v1 tables keep working untouched if v2 is
   never enabled (feature-flagged store upgrade).
2. **Same DB file, same invariants style.** Every durability invariant is
   enforced by a DB-level unique index + first-writer-wins claim inside
   `BEGIN IMMEDIATE` (the pattern already proven for episodes/reflections/
   consolidations/beliefs).
3. **Status, never DELETE** (P11). Knowledge objects carry lifecycle `status`;
   rows leave only through operator `prune`.
4. **Closed vocabulary for predicates.** Models may *propose* statements; only
   the operator-versioned predicate vocabulary defines what a claim can be.
   Unknown/unmappable content stays bounded free-text evidence on the source
   object — it never becomes a claim (§3). This is the structural anti-corruption
   property against predicate-space poisoning.
5. **Provenance is a graph, not a string.** `claim_sources` edges replace
   untyped JSON id-blobs for new writes (v1's `provenance` dict is retained and
   backfilled, P3).
6. **Events are hash-chained.** Every memory mutation writes an append-only
   `mem_events` row with `prev_hash`/`row_hash` (fixes G12 tamper-evidence).
7. **Bounded everywhere.** All text columns capped at write (mirrors v1 caps:
   statement ≤600, reason ≤500, note ≤300); JSON columns validated.

## 2. New tables (LTM v2 core)

### 2.1 `mem_claims` — the unified knowledge store

Subsumes semantic + procedural + preference + (derived) environment knowledge
as typed, corroborated, lifecycle-managed claims.

```sql
CREATE TABLE IF NOT EXISTS mem_claims (
    claim_id           TEXT PRIMARY KEY,
    kind               TEXT NOT NULL,   -- semantic | procedural | preference | environment
    subject            TEXT NOT NULL,   -- canonical entity key (see §3.2), bounded 200
    predicate          TEXT NOT NULL,   -- closed vocabulary (see §3.1), bounded 64
    object             TEXT NOT NULL,   -- value/target, bounded 400
    statement          TEXT NOT NULL,   -- canonical rendering "subject predicate object", ≤600
    fact_class         TEXT NOT NULL,   -- stable | slow | fast | ephemeral (see 05 §3)
    confidence         REAL NOT NULL,   -- 0..1 (derived; write-validated)
    reliability        REAL NOT NULL DEFAULT 0.5,  -- derived score, recomputed on mutation
    corroboration      INTEGER NOT NULL DEFAULT 1, -- count of INDEPENDENT sources
    trust_tier         INTEGER NOT NULL,           -- 0..3, lowest tier of any source edge
    status             TEXT NOT NULL,   -- candidate | quarantined | active | superseded | retracted | expired
    superseded_by      TEXT,            -- claim_id that replaced this one (audit; P6)
    retraction_reason  TEXT,            -- bounded 500, required when retracted
    expires_at         TEXT,            -- last_confirmed_at + TTL(fact_class); NULL = never
    last_confirmed_at  TEXT,
    last_revalidated_at TEXT,
    provenance         TEXT NOT NULL,   -- JSON id-list (v1-compatible shape; edges in claim_sources)
    source             TEXT NOT NULL,   -- deterministic | model | operator | external
    version            INTEGER NOT NULL DEFAULT 1,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL,
    CHECK (kind IN ('semantic','procedural','preference','environment')),
    CHECK (fact_class IN ('stable','slow','fast','ephemeral')),
    CHECK (status IN ('candidate','quarantined','active','superseded','retracted','expired')),
    CHECK (trust_tier BETWEEN 0 AND 3),
    CHECK (confidence BETWEEN 0.0 AND 1.0),
    CHECK (reliability BETWEEN 0.0 AND 1.0),
    CHECK (corroboration >= 1),
    CHECK (version >= 1)
);
-- One ACTIVE claim per logical identity (mirrors idx_beliefs_active_identity):
CREATE UNIQUE INDEX IF NOT EXISTS idx_claims_active_identity
    ON mem_claims(kind, subject, predicate, object)
    WHERE status = 'active';
CREATE INDEX IF NOT EXISTS idx_claims_subject   ON mem_claims(subject, predicate);
CREATE INDEX IF NOT EXISTS idx_claims_status    ON mem_claims(status);
CREATE INDEX IF NOT EXISTS idx_claims_expires   ON mem_claims(expires_at);
CREATE INDEX IF NOT EXISTS idx_claims_confirmed ON mem_claims(last_confirmed_at);
```

Notes:

- **Identity vs contradiction.** The unique index guarantees one *active*
  claim per `(kind, subject, predicate, object)`. A contradiction is two
  active claims sharing `(kind, subject)` with **conflicting objects** under
  the predicate semantics of §3.1 — the resolver (`05` §2) finds those; the
  index never blocks them (different objects ⇒ different index keys), which is
  exactly why contradiction detection must exist as a separate mechanism.
- **`trust_tier` = min tier over source edges** — a claim is only as trusted
  as its weakest source; an edge added later can only lower it (recompute).
- **`reliability`** is a derived, cached score (formula in `04` §4) recomputed
  on every mutation and by the periodic pass; retrieval reads it, never
  recomputes per query.
- **Versioning**: superseding writes a NEW row (version+1) and sets
  `superseded_at`-equivalent via `status`/`superseded_by` on the old row —
  append-only, same as `Belief` versioning (S7).

### 2.2 `claim_sources` — provenance edges (P3, task 9)

```sql
CREATE TABLE IF NOT EXISTS claim_sources (
    source_id    TEXT PRIMARY KEY,
    claim_id     TEXT NOT NULL REFERENCES mem_claims(claim_id),
    source_kind  TEXT NOT NULL,  -- episode | reflection | guidance | consolidation
                                 -- | observation | operator | model
    source_ref   TEXT NOT NULL,  -- the source object's id
    trust_tier   INTEGER NOT NULL CHECK (trust_tier BETWEEN 0 AND 3),
    extracted_at TEXT NOT NULL,
    note         TEXT,           -- bounded 300, optional
    -- corroboration independence: the same source object can corroborate a
    -- claim exactly once; double-counting is a DB error, not a code bug:
    UNIQUE (claim_id, source_kind, source_ref)
);
CREATE INDEX IF NOT EXISTS idx_claim_sources_claim ON claim_sources(claim_id);
CREATE INDEX IF NOT EXISTS idx_claim_sources_ref   ON claim_sources(source_ref);
```

Trust tiers (full model in `06` §1): **T0** operator/system-authoritative ·
**T1** deterministic derivation from a verified episode · **T2** model-derived,
schema-validated · **T3** external/unverified observation (e.g., content read
from a web page or file by a capability).

### 2.3 `mem_contradictions` — first-class conflicts (task 7)

```sql
CREATE TABLE IF NOT EXISTS mem_contradictions (
    contradiction_id TEXT PRIMARY KEY,
    claim_a          TEXT NOT NULL,
    claim_b          TEXT NOT NULL,
    relation         TEXT NOT NULL,  -- contradicts | supersedes | duplicate | stale_pair
    detected_at      TEXT NOT NULL,
    detected_by      TEXT NOT NULL,  -- write_path | outcome_feedback | consolidation | revalidation | operator
    resolution       TEXT NOT NULL DEFAULT 'pending',
                 -- pending | tier_wins | newer_wins | temporal_versioning | operator | dismissed
    resolution_note  TEXT,           -- bounded 500
    resolved_at      TEXT,
    status           TEXT NOT NULL DEFAULT 'open'  -- open | resolved | dismissed
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_contradictions_pair
    ON mem_contradictions(claim_a, claim_b);
CREATE INDEX IF NOT EXISTS idx_contradictions_status ON mem_contradictions(status);
```

Resolution rules (`05` §2): tier first (lower tier number wins), then recency
of `last_confirmed_at`, then operator queue. Temporal fact classes resolve as
`temporal_versioning` (old claim → `superseded`, **not** a conflict).

### 2.4 `mem_corrections` — append-only correction log (task 10)

```sql
CREATE TABLE IF NOT EXISTS mem_corrections (
    correction_id TEXT PRIMARY KEY,
    target_kind   TEXT NOT NULL,  -- claim | episode | reflection | guidance | belief | consolidation
    target_id     TEXT NOT NULL,
    action        TEXT NOT NULL,  -- retract | supersede | annotate | reclassify | restore
    reason        TEXT NOT NULL,  -- REQUIRED, bounded 500 (no silent corrections)
    actor         TEXT NOT NULL,  -- operator:<id> | rule:<name> | system
    evidence      TEXT NOT NULL,  -- JSON: source refs justifying the correction
    created_at    TEXT NOT NULL,
    prev_hash     TEXT NOT NULL   -- hash chain over mem_corrections (see 2.5)
);
CREATE INDEX IF NOT EXISTS idx_corrections_target ON mem_corrections(target_kind, target_id);
```

### 2.5 `mem_events` — hash-chained memory audit (task 9/10, fixes G12)

```sql
CREATE TABLE IF NOT EXISTS mem_events (
    seq       INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id  TEXT NOT NULL UNIQUE,
    ts        TEXT NOT NULL,
    kind      TEXT NOT NULL,   -- claim.promoted | claim.quarantined | claim.superseded |
                               -- claim.retracted | claim.expired | claim.reconfirmed |
                               -- contradiction.detected | contradiction.resolved |
                               -- correction.applied | compression.tiered |
                               -- memory.pruned | audit.chain.broken | ...
    target    TEXT,            -- object id(s), bounded
    detail    TEXT NOT NULL,   -- JSON: ids/counts ONLY, never contents (ADR-033 convention)
    actor     TEXT NOT NULL,
    prev_hash TEXT NOT NULL,   -- row_hash of the previous mem_events row ('0'*64 for the first)
    row_hash  TEXT NOT NULL    -- sha256(seq ‖ event_id ‖ ts ‖ kind ‖ target ‖ detail ‖ actor ‖ prev_hash)
);
```

`arion memory verify-audit` (new CLI verb) recomputes the chain and reports
the first break; a break emits `audit.chain.broken` into the regular
`audit_events` table (which itself remains append-only, unchained, unchanged).
The chain covers memory mutations only — core state auditing is untouched.

### 2.6 FTS5 lexical indexes (fixes G1/G2)

```sql
CREATE VIRTUAL TABLE IF NOT EXISTS episodes_fts USING fts5(
    goal, tags, failure_text,
    content='episodic_memories', content_rowid='rowid',
    tokenize='porter unicode61'
);
-- keep-in-sync triggers (AFTER INSERT / UPDATE / DELETE on episodic_memories)
CREATE VIRTUAL TABLE IF NOT EXISTS claims_fts USING fts5(
    statement, subject, predicate, object,
    content='mem_claims', content_rowid='rowid',
    tokenize='porter unicode61'
);
-- same trigger pattern
```

`failure_text` is a materialized, bounded concatenation of failure categories +
error snippets (already capped at 500 chars/entry in v1). FTS5 `bm25()` gives
ranked lexical relevance over the **whole corpus**, replacing the
50-newest-rows candidate window (G1). External-content tables + triggers are
the standard SQLite pattern; rebuild is a single bounded
`INSERT INTO episodes_fts(episodes_fts) VALUES('rebuild')` (operator verb,
batched).

### 2.7 `working_contexts` — optional persisted working memory (G11)

```sql
CREATE TABLE IF NOT EXISTS working_contexts (
    context_id TEXT PRIMARY KEY,
    goal_id    TEXT,
    task_id    TEXT,
    scratch    TEXT NOT NULL,   -- JSON, bounded ≤8 KB, validated at write
    expires_at TEXT NOT NULL,   -- disposable by definition; sweeper deletes EXPIRED rows only
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

The only table where automatic `DELETE` is legitimate: working memory is
transient by contract (P11 exempts it explicitly). Default OFF; enabled per
goal for long-horizon work. It never stores knowledge — anything worth keeping
must be promoted to claims/episodes first.

## 3. Controlled vocabularies

### 3.1 Predicate vocabulary (operator-versioned; closed set)

Each entry: `name, kind, functional (bool), conflict_group, fact_class_default,
object_shape`. Initial set (extensible only via operator config, never by a
model — §1 rule 4):

| predicate | kind | functional | conflict_group | meaning |
|---|---|---|---|---|
| `denied_on` | semantic | no | — | subject (capability.action) was denied on object (resource); **observation of policy behavior, informational only** |
| `fails_with` | semantic | yes | `outcome:<subject-key>` | subject fails on object with failure category |
| `succeeds_with` | semantic | yes | `outcome:<subject-key>` | subject succeeds on object via this approach |
| `requires_approval_for` | semantic | no | — | subject needs approval on object |
| `prefers` | preference | no | — | user prefers object (source: user/inferred/model) |
| `locates_at` | environment | yes | `location` | subject is located at object |
| `has_property` | environment | no | — | subject has property object (slow-changing) |
| `howto` | procedural | no | — | subject (goal class) is accomplished by object (bounded procedure text, ≤400) with precondition field on the claim's JSON payload |
| `is_registered` | semantic | yes | `registration` | capability/action exists in the registry (T0-derivable only) |

`conflict_group` semantics: two **active** claims on the same `(kind, subject)`
whose predicates share a non-empty conflict_group and whose functional
predicates assign different objects ⇒ contradiction candidate (`05` §2).
`succeeds_with` vs `fails_with` share `outcome:<subject-key>` ⇒ direct
contradiction on the same resource. Non-functional predicates (multiple
denial reasons, multiple how-tos) never contradict by object mismatch.

### 3.2 Subject canonicalization

Subjects are canonical keys, not free text: `capability.action` (e.g.
`http.get`), `capability.action@resource_fingerprint` (resource-aware, using
the existing `resource_fingerprint` — never the exact value, S6), `user`,
`goal:<token-signature>` (for procedural claims about goal classes), or a
registered fact key. Canonicalization happens in the distiller and is
deterministic + unit-tested; non-canonical subjects are rejected (fail closed,
P10).

### 3.3 Fact classes (drives TTL/decay, `05` §3)

| class | TTL (default) | examples | expiry behavior |
|---|---|---|---|
| `stable` | none (revalidate on contradiction only) | "filesystem.read is registered", user identity facts | never expires |
| `slow` | 365 days | preferences, capability behavior patterns | revalidate → else `expired` |
| `fast` | 7 days (aligns `WorldStateMonitor.stale_facts` default) | environment properties, host reachability | revalidate → else `expired` |
| `ephemeral` | 1 hour | transient working observations | `expired` without revalidation |

`expires_at = last_confirmed_at + TTL(class)`; confirmation (an outcome
feeding the claim, `04` §5) resets it. Expired claims are excluded from
retrieval but retained (P11); an operator can `restore` (correction action)
after re-evidence.

## 4. Additive changes to existing tables

```sql
ALTER TABLE episodic_memories ADD COLUMN status TEXT NOT NULL DEFAULT 'active';
    -- active | retracted | archived   (default preserves v1 behavior)
ALTER TABLE episodic_memories ADD COLUMN tier   TEXT NOT NULL DEFAULT 'hot';
    -- hot | warm | archived           (compression tiers, 05 §1)
ALTER TABLE episodic_memories ADD COLUMN summary_ref TEXT;   -- consolidation_id / claim ids after compression
ALTER TABLE episodic_memories ADD COLUMN compressed_at TEXT;
ALTER TABLE reflections    ADD COLUMN status TEXT NOT NULL DEFAULT 'active';
ALTER TABLE consolidations ADD COLUMN status TEXT NOT NULL DEFAULT 'active';
ALTER TABLE consolidations ADD COLUMN claim_ids TEXT;        -- JSON; claims distilled from this consolidation
-- environment_facts, preferences, beliefs, goal_plans, strategy_outcomes: UNCHANGED.
```

`prune` (v1) gains one rule: it refuses to delete rows whose `status` is
`retracted` or referenced as `superseded_by`/`summary_ref` by a surviving row
(tombstone integrity); everything else about prune is untouched (operator-only,
dry-run, importance floor, bounded batches, consolidations never pruned).

## 5. Write paths & transactional claims

All v2 mutations reuse the proven v1 pattern (short `BEGIN IMMEDIATE` claim,
first-writer-wins, loser adopts canonical row, computation outside the
transaction):

| operation | claim key | invariant |
|---|---|---|
| promote claim | `(kind, subject, predicate, object)` partial unique | one active claim per identity |
| add corroboration | `(claim_id, source_kind, source_ref)` unique | independence counted once |
| supersede | old row `status='superseded'` + new row insert, single transaction | history preserved |
| retract | single UPDATE of `status` + `mem_corrections` + `mem_events` insert, single transaction | correction and effect are atomic |
| contradiction detect | `(claim_a, claim_b)` unique | one open record per pair |
| resolve | UPDATE of resolution fields + event | append-only history via `mem_events` |

## 6. Retention & size classes

| object | retention | deletion path |
|---|---|---|
| episodes (hot/warm) | until tiered or pruned | operator `prune` only |
| episodes (archived tier) | row kept, payload replaced by bounded summary + `summary_ref` | never auto-deleted |
| reflections | with their episode | operator `prune` only |
| consolidations | forever (v1 rule) | never |
| claims | forever in all statuses | never (status only) |
| claim_sources | forever | never |
| mem_events / mem_corrections | forever (audit) | never |
| working_contexts | `expires_at` | automatic sweeper (transient by contract) |

Projected sizes at 100k episodes (~1 claim per 5 episodes, 2 sources each):
claims ≈ 20k × ~550 B ≈ 11 MB; sources ≈ 40k × ~140 B ≈ 6 MB; FTS ≈ 15–25 MB;
events ≈ 150k × ~220 B ≈ 33 MB → **~70 MB of v2 data beside ~63 MB of v1
episodes** (full model + projections in `07` §5).

## 7. Migration plan (additive, idempotent, restart-safe)

Mirrors the repository's repair-before-index migration style:

1. **Phase M1 (schema):** create v2 tables/columns (`IF NOT EXISTS` +
   `PRAGMA table_info` guards). v1 behavior byte-identical when the v2 flag
   is off.
2. **Phase M2 (FTS backfill):** batched backfill of `episodes_fts` from
   existing rows; rebuild verb available; bounded batches (ADR-028 pattern).
3. **Phase M3 (belief → claim backfill):** each active v1 belief becomes a
   claim with `predicate='legacy_statement'` (outside the typed vocabulary —
   deliberately untyped, so it participates in retrieval but in **no
   conflict_group**), `trust_tier` from `source` (deterministic→1, model→2),
   `corroboration=1`, `fact_class` inferred (preference→slow, environment→fast,
   else slow), `status='active'` (behavior preserved), `claim_sources` edges
   from the belief's provenance dict. Legacy claims are superseded organically
   as typed re-derivation corroborates equivalents; a deterministic
   `arion memory rederive` verb re-runs distillation over the episode corpus
   to accelerate this.
4. **Phase M4 (cutover):** `CognitiveState` write path routes to `ClaimStore`;
   `beliefs` becomes a legacy read path (kept for one milestone, then removed
   by a separate decision — never silently).
5. **Verification:** row-count reconciliation events (`memory.migrated`),
   idempotent reopen (re-running M1–M4 changes nothing), crash-between-phase
   tests (each phase is independently resumable — same doctrine as
   `learn_from_terminal_tasks`).

## 8. What this schema deliberately does NOT add

- No separate database, no network store (single file; evaluation in `07`).
- No embedding columns (deferred with trigger criteria, `07` §6).
- No authority fields anywhere: claim `subject/predicate/object/statement`
  are inert text; the distiller rejects any predicate outside the vocabulary;
  the reflection `FORBIDDEN_FIELDS` doctrine extends to claim payloads (a
  distilled claim whose payload carries `scope`/`grant`/`policy`-shaped keys
  is rejected, not stored).
- No automatic deletion of any v1-visible row.
- No schema change to core state, scheduler, or webhook tables.
