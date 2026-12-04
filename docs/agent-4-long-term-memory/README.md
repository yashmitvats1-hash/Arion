# AGENT 4 — Long-Term Memory Architecture (LTM v2 Design Package)

**Status: DESIGN ONLY.** No source, test, or schema change accompanies this
package (same convention as `docs/m9b.3-l1-a1-design-note.md`). Nothing here
is implemented. If adopted, the normative artifact would be a new ADR plus an
implementation milestone — **ADR numbering is deferred to the central ADR
registry** per integration-round instruction 3 (2026-12-03). Note for that
registry: ADR-064 is currently claimed by three open PRs (#25 ships
`docs/adr/ADR-064-in-doubt-mutation-fencing.md`; #28 and #29 both reserve the
number in their titles) — a collision the registry must resolve. This package
retracts its earlier speculative "ADR-064+" reference.

**Branch:** `arena/774aeba4-arion` @ `8e490ef` (from `main`).
**Date:** 2026-12-03.
**Method:** every claim about the existing system below was verified against
the code on this branch (file/line references given), and every performance
number was **measured** by running probes against the real
`SQLiteMemoryStore` on this machine (probe methodology and raw results in
[`01-audit-existing.md`](01-audit-existing.md) §5 and
[`07-storage-evaluation.md`](07-storage-evaluation.md) §2). Nothing is
assumed.

## Mission

Design a memory system that lets Arion accumulate reliable knowledge, preserve
useful experience, recall relevant information, and improve future decisions
**without becoming corrupted by false or obsolete data**.

Governing restriction (from the mission): *saving information does not make
Arion smarter. Measure actual future performance improvements.* Every design
decision here must be falsifiable by the benchmark suite in
[`08-benchmarks.md`](08-benchmarks.md); the suite includes a memory-off
control arm so "memory helps" is an empirical claim, never a assumption.

## What exists today (short version)

Arion already has a surprisingly complete LTM v1: structured episodic memory
with idempotent learning, deterministic reflection, guidance that changes
plans, versioned beliefs with provenance, consolidation, operator pruning,
strong privacy rules, and a hard authority firewall ("memory is advice, never
permission"). The audit in [`01-audit-existing.md`](01-audit-existing.md)
catalogues all of it and registers **13 evidence-backed gaps (G1–G13)** —
the most consequential being that retrieval can only ever see the **50 most
recent episodes** (recall collapses as the store grows), there is **no
contradiction detection**, **no correction/retraction path**, **no belief
expiration**, and **no quantitative benchmark** of whether memory actually
improves decisions.

LTM v2 (this package) keeps every v1 invariant and adds the missing layers:
a typed semantic-claim store, FTS5-backed candidate generation, trust-tiered
provenance, corroboration-based promotion, contradiction resolution,
append-only corrections, fact-class TTLs, compression tiering, and a benchmark
harness.

## Package map

| File | Mission task(s) | Deliverable(s) |
|---|---|---|
| [`01-audit-existing.md`](01-audit-existing.md) | T1 audit; supports all | gap register G1–G13 with code evidence + measured performance |
| [`02-taxonomy-architecture.md`](02-taxonomy-architecture.md) | T2 memory-type distinctions; T3 unified design | **Memory architecture** (target diagram, principles, component map) |
| [`03-schema.md`](03-schema.md) | T3 unified memory schema | **Database/schema proposal** (full DDL, identity rules, migration) |
| [`04-pipeline-retrieval.md`](04-pipeline-retrieval.md) | T4 experience→knowledge; T5 retrieval | **Retrieval and consolidation pseudocode** |
| [`05-maintenance.md`](05-maintenance.md) | T6 compression; T7 contradiction; T8 expiration | compression tiers, contradiction resolver, TTL/revalidation policy |
| [`06-provenance-correction.md`](06-provenance-correction.md) | T9 provenance; T10 correction | trust-tier provenance model + append-only correction mechanism |
| [`07-storage-evaluation.md`](07-storage-evaluation.md) | T11 vector vs structured vs graph vs hybrid | evaluation matrix + **storage and latency estimates** (measured + projected) |
| [`08-benchmarks.md`](08-benchmarks.md) | T12 memory benchmarks | benchmark suite B1–B10, metrics, gates, anti-assumption protocol |
| [`09-test-cases.md`](09-test-cases.md) | supports all | **30 memory test cases** (T01–T30) — the acceptance suite for LTM v2 |
| [`10-threat-model.md`](10-threat-model.md) | supports all | **Threat model for memory corruption** (15 threats, mitigations, detection) |
| [`11-outcome-truth-contract.md`](11-outcome-truth-contract.md) | round 2.1 | **Canonical outcome-truth contract** (PROPOSED): step/task/episode outcome vocabulary, goal-completion predicate, knowledge-promotion predicate, shared validated-knowledge contract for the Agents 2/3/4/5 learning group |

## Reading order

1. `01` — what Arion has and where it breaks (evidence first).
2. `02` — the target architecture and why each piece exists.
3. `03` → `06` — the mechanics (schema, pipeline, maintenance, provenance).
4. `07` — where to run it and what it costs.
5. `08` → `09` — how we prove it works and don't regress.
6. `10` — how it stays uncorrupted.
7. `11` — the round-2.1 canonical definition of success (read first once a fix lands; it is the contract every learning workstream amends).

## Non-goals (unchanged from v1 scope decisions)

- Raw transcript storage, voice/GUI/browser memory, multi-agent shared memory.
- Vector/embedding retrieval **now** (deferred behind explicit trigger
  criteria in `07` §6 — stdlib-only policy and ADR-008 determinism argue
  against it at current corpus sizes).
- Memory as an authorization input (permanently out; ADR-009/012/013 firewall
  is extended, not relaxed, by v2).
- Autonomous self-deletion: memory is never deleted except by the existing
  operator-invoked, dry-runnable, importance-floored `prune` seam, or by
  status transitions (expired/retracted/quarantined) that preserve rows.

## Integration round addendum (2026-12-03)

Per the central integration-and-validation round, this package now also has:

- **Consolidated review report:** `docs/agent_reports/AGENT4_INTEGRATION_REVIEW.md`
  (baseline/branch/push/PR status, overlap map, independent reproductions,
  retain/redesign/discard recommendations, integration sequence, safety
  blockers).
- **R-01 permanent regression gate:** `tests/test_agent4_false_success_memory_regression.py`
  — the end-to-end proof obligation for the round's special priority (false
  success must not become validated success or reliable knowledge). 5 positive
  controls (green against v1) + 3 strict-xfail desired-invariant gates (red
  against v1 by design; PR #21 convention). No production code changed.
- **ADR numbering retracted** pending the central registry (see status note
  above).

## Round 2.1 addendum (2026-12-04): canonical outcome truth

- **Contract proposed:** [`11-outcome-truth-contract.md`](11-outcome-truth-contract.md)
  — one canonical outcome vocabulary (7 step states incl. UNVERIFIABLE/
  IN_DOUBT; required-vs-optional skips), the authoritative goal-completion
  predicate (P1–P5), the knowledge-promotion predicate (E1–E5 + permission-
  belief firewall + contradiction/correction rules), and the shared
  validated-knowledge contract reconciling the Agents 2/3/4/5 learning
  workstreams. PROPOSED only — no ADR number, no production code.
- **12-case reproduction:** every central failure case reproduced through
  the real engine + memory pipeline (memory ON/OFF, restart arms); permanent
  tree-agnostic harness `scripts/agent4_round21_outcome_truth_repro.py`;
  gates `tests/test_agent4_outcome_truth_regression.py` (6 controls + 8
  strict-xfail); report `docs/agent_reports/AGENT4_ROUND_2_1_OUTCOME_TRUTH.md`;
  verbatim transcripts under `docs/agent_reports/evidence/agent4-r21-*`.
- **Independent verification of PR #30** (the in-flight remediation
  candidate): 5 gates XPASS on its head (skipped/unverified work no longer
  becomes knowledge; HTTP status fixed), its clean-tree suite matches its
  claimed counts (2602 passed / 3 skipped), and `authz.py`/`approvals.py`
  are byte-identical to baseline. Six invariants remain open there and are
  pinned red-by-design by my gates (task-level completion truth, deriver
  conflation, contradiction coexistence, stale avoid, baseless provenance,
  required/optional schema gap).

### Round 2.2 addendum (2026-12-04)

- **Natural multi-cycle gate suite:** `tests/test_agent4_round22_outcome_semantics.py`
  (2 controls + 6 strict-xfail gates) — unseeded fail→skip chains, denial→
  replan, restart-persistence, optional-step schema, and the legacy-poisoned-
  episode vector; baseline `2 passed, 6 xfailed`, and run against PR #30
  head `113b788` the two knowledge-path gates **XPASS (fix verified)** while
  the four task-level ones stay red by design.
- **PR #30 head `113b788` independently re-verified:** its round-2.1 matrix
  claim reproduced exactly (`24 passed, 8 xfailed`), full suite
  `2626 passed, 3 skipped, 8 xfailed`; its new gates (C03 optional-field,
  C07 structural verification, C11 legacy poison + provenance-bearing
  poison, C12 stale avoid) corroborate my open invariants and add vectors.
- **Canonical contract amended** (proposal-only): optionality naming
  reconciled to `optional: bool = False` (matches #30's C03), E1 promotion
  re-derivation from evidence (closes the legacy-poison vector), #30's C07
  structural-verification variant added to insufficient-evidence, §4
  four-suite gate-overlap map + the #21-merged 7-file conflict hazard.
- **Integration-state change:** PR #21 **merged into main** (`77dad38`)
  after PR #30's review recommended against it — flagged for Agent 20 /
  coordinator. Production baseline unchanged (`8e490ef`): #21 was
  docs/scripts/tests only.
- Report: `docs/agent_reports/AGENT4_ROUND_2_2_STATUS.md`.

### Round 3 addendum (2026-12-04)

- **Round-3 architecture deliverable:** `docs/agent-4-round3-memory-architecture.md`
  — memory object inventory + lifecycle diagram, full promotion-pipeline
  trace with baseline line numbers, legacy migration plan (read-time
  re-derivation gate + offline annotation job), claim-correction/supersession
  spec (status taxonomy, subject identity, `claim_corrections`), SQLite
  persistence audit + migration recommendations, retrieval-contamination
  analysis, 10K/100K retrieval-benchmark spec, and 30 memory corruption /
  recovery test cases (MC-01…MC-34).
- **New executable pins:** `tests/test_agent4_round3_memory_corruption.py`
  (4 controls + 6 strict-xfail gates R3-M01…M06). Baseline `8e490ef`:
  `4 passed, 6 xfailed`; PR #30 head `0b00b32`: `4 passed, 6 xfailed` —
  all six defects confirmed on BOTH trees, including the memory-side twin
  of R22-C08 (in-flight RUNNING step promotes to success) and prune-provenance
  orphaning.
- Report continues in the architecture document §0.1/§12 (personal
  inspection log + claim classification per round-3 rule 7).
