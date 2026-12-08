# 07 — Storage Engine Evaluation & Storage/Latency Estimates (Task 11; Deliverable)

**Scope:** evaluate vector search, structured databases, graph memory, and
hybrid approaches for Arion's memory; give measured baselines and projected
storage/latency estimates. Recommendation up front: **hybrid inside the
existing single SQLite file (structured core + FTS5 lexical + graph-style
edge tables), with vector retrieval deferred behind explicit trigger
criteria** — it is the only option that satisfies the repo's hard constraints
(stdlib-only deps, ADR-008 deterministic offline testing, ADR-003 storage
abstraction, cross-process WAL durability already proven by v1).

---

## 1. Requirements & constraints (verified, not assumed)

| # | requirement | source |
|---|---|---|
| R1 | zero runtime dependencies (`dependencies = []`) | `pyproject.toml` |
| R2 | deterministic, LLM-independent core paths; everything offline-testable | ADR-008; deterministic reflector/deriver/guidance |
| R3 | memory never touches authorization; Storage protocol stays swappable | ADR-003/009/012 |
| R4 | restart/crash safety; cross-process workers (threads + subprocesses) | WAL + `BEGIN IMMEDIATE` claims + unique indexes (v1, proven by `test_*_crossprocess.py`) |
| R5 | retrieval must not become the planning bottleneck | engine wraps memory best-effort; target budgets §4 |
| R6 | personal-corpus scale: hundreds–tens of thousands of episodes/year; single machine, single file today | measured 630 B/episode (§2) |
| R7 | privacy: no secrets/raw transcripts; presented resources only | S6 rules (`01` §2.8) |

## 2. Measured baseline (this repo, this machine)

Probes ran the real v1 code path (`01` §5; Python 3, sqlite 3.40.1, WAL,
temp files, 2026-12-03). **Measured** vs **projected** is labeled throughout
this document; projections become harness measurements via benchmark B9 (§8).

| metric | measured (v1) |
|---|---|
| insert throughput | 0.396–0.441 ms/episode (1k–10k rows) |
| storage density | ~630 B/episode (incl. indexes; 647 KB @1k, 6.3 MB @10k+5k reflections) |
| `search_episodes(limit=50)` | ~1.0 ms @10k |
| full `retrieve(top_k=5)` + `build_planning_context` | 1.12 / 1.41 ms @10k (digest ≈2.2 KB) |
| `consolidate(limit=200)` | 16.9 ms @10k (27 records) |
| FTS5 + json1 availability | **yes** (sqlite 3.40.1, verified `CREATE VIRTUAL TABLE ... fts5`) |

Key structural fact: v1 retrieval latency is flat **only because** the
candidate window is 50 rows (G1). Any honest v2 estimate must buy corpus-wide
recall without losing that flatness — FTS5 does exactly this (inverted index,
O(log n + matches) lookup, bounded candidate lanes).

## 3. Options evaluated

### A. Structured SQLite only (status quo + FTS5 + indexes)

- **Pros:** zero new deps (R1); keeps every proven v1 invariant mechanism
  (unique-index claims, WAL, first-writer-wins); deterministic scoring is
  trivially testable (R2); hash-chained audit fits naturally (same file, same
  transactions); migration is additive (M1–M4, `03` §7); latency already
  measured in budget (§2).
- **Cons:** no semantic similarity (paraphrase recall relies on canonical
  rendering + porter stemming + structural subject keys); single-file write
  contention at high concurrency (already mitigated by WAL + busy_timeout +
  short claim transactions; personal scale makes this a non-issue).
- **Verdict:** necessary core; insufficient alone for paraphrase-heavy corpora
  at large scale.

### B. Vector search (embeddings + ANN)

- **Pros:** paraphrase/semantic recall; standard industry answer.
- **Cons against the constraints:**
  - Embedding generation needs a model → non-deterministic, network- or
    dependency-heavy; violates R1/R2 unless a deterministic local embedder is
    adopted (hashed bag-of-words embeddings are deterministic but weak;
    quality is model-dependent → breaks reproducibility of golden tests).
  - ANN infrastructure (sqlite-vec / sqlite-vss / external service) is a new
    native or network dependency (R1/R3); pure-Python brute-force cosine over
    1M × 384-dim float32 vectors ≈ 1.6 GB and ~0.5–2 s/query — fails R5.
  - Re-embedding on model change = corpus-wide migration + drift handling.
  - Embeddings of *adversarial* content are a poisoning amplifier: a
    token-stuffed episode embeds "near" everything salient (see `10` T2);
    mitigation requires the same trust/corroboration layer anyway.
- **Verdict:** **defer**, with explicit trigger criteria (§6). The mission's
  failure mode to avoid is buying B's costs before B's benefit is measured —
  benchmark B2 measures exactly the recall gap that would justify it.

### C. Graph memory (entity/relation store)

- **Pros:** natural fit for provenance graphs and multi-hop relation recall.
- **Cons:** Arion's graph needs are *shallow and bounded* — provenance chains
  (depth ≤3: source→claim→context→plan), contradiction pairs, consolidation
  source sets. A dedicated graph DB adds a second store with its own
  transactions, breaking the single-transaction correction semantics
  (`06` §2.2) and doubling the crash-recovery surface (R4). An in-process
  Python graph adds no persistence value over indexed SQL for this depth.
- **Verdict:** **rejected as a store; adopted as semantics.** `claim_sources`,
  `mem_contradictions`, `consolidations.source_key`, and
  `planning.memory.influence` *are* the graph, in SQL. If depth ever grows,
  SQLite `WITH RECURSIVE` traversals (stdlib, deterministic) cover
  depth-bounded queries without a new engine.

### D. Hybrid (recommended): A's core + B's sidecar slot + C's edge tables

Single SQLite file containing: structured claim/episode/reflection/consolidation
tables (A) · FTS5 lexical indexes (A) · provenance/contradiction edge tables
(C) · hash-chained audit (A+) · an **optional, flag-gated** `embeddings`
sidecar table (B, §6) · optional zlib payload archive for compression
(`05` §1). Every piece is stdlib; every invariant keeps the v1 enforcement
pattern; the whole thing migrates additively.

### Evaluation matrix

| criterion (weight) | A structured | B vector | C graph | **D hybrid** |
|---|---|---|---|---|
| corpus-wide lexical recall (high) | ✔ FTS5 | △ (indirect) | △ | ✔ |
| semantic/paraphrase recall (medium) | ✖ | ✔✔ | △ | ✔ when sidecar enabled |
| latency @100k, p50 ≤5 ms (high) | ✔ (~2–4 ms proj.) | ✖ (pure-Python) / △ (extension) | △ | ✔ |
| deterministic & offline-testable (high, R2) | ✔✔ | ✖ (model-dependent) | ✔ | ✔✔ |
| zero new deps (high, R1) | ✔✔ | ✖ | ✖ | ✔✔ |
| single-transaction corrections/audit (high) | ✔✔ | ✖ | ✖ | ✔✔ |
| crash/cross-process safety (high, R4) | ✔✔ proven | ✖ new surface | ✖ new surface | ✔✔ proven pattern |
| storage efficiency (medium) | ✔ 630 B/ep | ✖ +1.6 KB/vector | ✖ | ✔ (archive compresses 3–5×) |
| migration cost from v1 (medium) | low | high | high | **low (additive M1–M4)** |
| poisoning resistance (high) | ✔ structured gates | ✖ amplifier | △ | ✔ |

## 4. Latency estimates (v2 targets; harness-verified via B9)

| operation | v1 measured | v2 projected @10k | @100k | @1M | mechanism |
|---|---|---|---|---|---|
| terminal-task write (episode+reflection) | 0.44 ms | ≤1 ms | ≤1 ms | ≤2 ms | unchanged path + 1 event row |
| retrieval (`retrieve_context`) | 1.4 ms (50-row window) | **≤3 ms p50** | **≤5 ms p50 / ≤25 ms p99** | ≤8 ms p50 | FTS5 lanes + ≤600 scored candidates (cap makes it corpus-flat) |
| consolidation pass (limit 200) | 17 ms | ≤100 ms | ≤500 ms | ≤2 s | unchanged grouping + distill/promote |
| TTL/revalidation sweep (500/pass) | n/a | ≤10 ms | ≤10 ms | ≤15 ms | indexed `expires_at` |
| contradiction detect (per write) | n/a | ≤1 ms | ≤1 ms | ≤2 ms | indexed `(kind, subject)` peers |
| compression tier (500/pass) | n/a | ≤200 ms | ≤300 ms | ≤500 ms | zlib + bounded batches |
| `verify-audit` (full chain) | n/a | ≤50 ms | ≤0.5 s | ≤3 s | sha256 chain recompute; nightly/CLI |
| store open/migrate (idempotent) | ~ms | ≤100 ms | ≤500 ms | ≤2 s | M1–M4 guarded, resumable |

Enforcement: B9 records p50/p99 per operation in CI and fails the build on
budget breach — the same doctrine as the v1 bounded-batch SLOs (ADR-028).
Planning remains never-blocked-on-memory: all retrieval sits inside the
engine's best-effort wrapper (S10), and the digest budget (P7) bounds model
latency, not store latency.

## 5. Storage estimates

Density model (measured anchors: 630 B/episode v1; assumptions labeled):
claim ≈550 B; source edge ≈140 B; mem_event ≈220 B; FTS ≈35% of indexed text;
archive payload zlib-compresses JSON ≈3–5× (assumption — measured by B9).
Personal-use rate assumption: **20 terminal tasks/day ≈ 7,300 episodes/year**
(label: assumption; harness B9 replays at 10k/100k/1M to replace it with
measured curves).

| corpus | episodes | v1 episodes DB | + claims | + sources | + events | + FTS | v2 total | after tiering (warm>90d, archive>365d @ steady state) |
|---|---|---|---|---|---|---|---|---|
| 1 year | 7.3k | ~4.6 MB | ~0.8 MB (1.5k claims) | ~0.4 MB | ~1.6 MB (36k ev) | ~1.5 MB | **~9 MB** | ~6 MB |
| 10k (probe) | 10k | 6.3 MB (measured, incl. reflections) | ~1.1 MB | ~0.6 MB | ~2.2 MB | ~2 MB | **~12 MB** | ~8 MB |
| 10 years | 73k | ~46 MB | ~8 MB | ~4 MB | ~16 MB | ~15 MB | **~89 MB** | ~45 MB |
| 100k stress | 100k | ~63 MB | ~11 MB | ~6 MB | ~22 MB | ~25 MB | **~127 MB** | ~60 MB |
| 1M stress | 1M | ~630 MB | ~110 MB | ~56 MB | ~220 MB | ~250 MB | **~1.27 GB** | ~500 MB (tiering + prune policy) |

Vector sidecar cost **if ever enabled** (the reason B is deferred): 384-dim
float32 = 1,536 B/claim ⇒ 1M claims ≈ **1.6 GB** of vectors alone, plus
re-embedding passes on every model change, plus ANN infrastructure — all for a
corpus where v2's canonical claim rendering + porter stemming + structural
subject keys already close most of the lexical gap.

Growth governance: events/corrections/claims are append-only by design
(audit), so the long-run driver is *tasks completed*, mitigated by tiering
(payload compression), the importance-floored operator `prune` (episodes only),
and the never-prune rules for knowledge/audit (deliberate: 1.27 GB at 1M
episodes is acceptable for a decade-scale personal corpus; deleting audit
history to save disk would trade the mission's core requirement for storage).

## 6. Vector-search deferral: trigger criteria (fixes G3 honestly)

Enable the embeddings sidecar (`03`: optional table `embeddings(claim_id,
model_id, dim, vector BLOB)`, brute-force or extension-backed) only when
**all** hold:

1. **Corpus:** >50k active claims (below that, FTS5+structural recall is
   measurably sufficient — verified by B2 at 10k).
2. **Measured gap:** benchmark B2 (paraphrase gold set) shows Recall@5 <0.80
   with FTS5+structured scoring, i.e. the gap is real, not hypothetical.
3. **Determinism path:** an embedder exists that is reproducible offline
   (pinned model + cached vectors + golden-test determinism per ADR-008), or
   the operator explicitly accepts model-dependent recall in exchange for a
   documented relaxation of R2.
4. **Dependency decision:** operator accepts a native extension or a separate
   embedding process (R1/R3 change) — a deliberate ADR, not a silent import.

Interim mitigations for paraphrase recall (all deterministic): canonical
claim rendering (`subject predicate object` — normalized text lexes well),
porter stemming, `goal:<token-signature>` subjects for procedural claims,
and subject-index structural lanes that bypass text entirely.

## 7. Migration cost & risk

- **Cost:** M1–M4 (`03` §7) are additive DDL + batched backfills; no v1 table
  loses a column or a row; feature flag keeps v1 behavior byte-identical until
  cutover; every phase independently resumable (crash tests in `09` T-cases).
- **Risks:** FTS5 trigger write overhead (projected +10–30% on episode
  inserts — still ≤1 ms; measured by B9); DB growth from events (bounded, §5);
  legacy free-text beliefs backfilled as untyped `legacy_statement` claims
  (participate in retrieval, excluded from conflict groups until re-derived —
  honest migration, no fake typing).
- **Rollback:** flag off ⇒ v2 tables idle, v1 paths untouched; no data
  migration is ever irreversible because nothing is deleted (P11).

## 8. Verdict

**Adopt D (hybrid-in-SQLite).** It is the only option that keeps every v1
invariant (S1–S10), satisfies R1–R7 simultaneously, and lands inside measured
latency/storage budgets with a low-risk additive migration. Vector search is
not rejected — it is *scheduled*: B2 measures the recall gap, §6 defines the
trigger, and the sidecar slot keeps the schema ready. Graph memory is adopted
as edge-table semantics where the graph actually lives (provenance,
contradictions), without a second storage engine.
