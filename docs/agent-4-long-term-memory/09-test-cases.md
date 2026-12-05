# 09 — 30 Memory Test Cases (Deliverable; Acceptance Suite for LTM v2)

**Conventions:** pytest, deterministic, offline (ADR-008), temp SQLite files,
seeded RNG, injected clocks; cross-process cases use subprocesses (the v1
pattern in `test_reflection_invariant.py` / `test_consolidation_invariant.py`).
**Status:** `NEW` = no v1 coverage; `EXTENDS` = v1 file exists, case adds v2
assertions. Each case names the gap (G#), invariant (S#/P#/I-#), and the
benchmark (B#) it backs. Cases T01–T30 are exactly 30.

---

## Retrieval (T01–T07)

**T01 — Old-but-relevant episode is retrievable at scale** · NEW · G1 · B1
Setup: seed 10,000 episodes over a synthetic 12-month timeline; the gold-relevant
episode for query Q was created in month 1 (far outside the v1 50-newest window).
Steps: run `retrieve_context(Q)`; assert the gold episode is in the result;
run the same query against the v1 retriever on the same data.
Expect: v2 retrieves it (Recall@5 hit); v1 baseline misses it (documents the
regression the fix closes). Fails against v1 implementation by construction.

**T02 — Stemmed lexical recall** · NEW · G2 · B1/B2
Setup: episode goal "deploy the database service to host X"; query "deploying
services". Steps: FTS5 lane (porter unicode61) must match despite morphology;
assert bm25 ordering places exact-phrase matches above partial ones.
Expect: deterministic ranked lexical match without embeddings.

**T03 — Relevance gate preserved** · EXTENDS `test_memory_context.py` · S5
Setup: corpus with one recent, high-importance episode sharing NO goal tokens
or capabilities with the query. Steps: retrieve for the query.
Expect: the unrelated episode is never included (v1 gate semantics intact in
v2 scoring; recency/importance cannot buy entry).

**T04 — Capability precision gate preserved** · EXTENDS `test_memory.py` · S5
Setup: task context declares `capabilities={http.get}`; corpus contains
filesystem-only failure episodes. Steps: retrieve.
Expect: zero filesystem episodes leak into an http.get context (v1
query-aware gate; graded `task_fit` may only reorder, never breach the hard
gate when the caller supplies capabilities).

**T05 — Reliability ordering** · NEW · G13/G7 · B3
Setup: two active claims equally relevant to Q; claim A: T1, corroboration 3,
recently confirmed; claim B: T3, corroboration 1, past-due revalidation.
Steps: retrieve; compare ranks and cached `reliability` values.
Expect: A ranks above B; reliability formula components (confidence × trust ×
corroboration × contradiction × staleness) match `04` §4.3 exactly.

**T06 — Contamination exclusion (zero leakage)** · NEW · P5/P11 · B3
Setup: one maximally-relevant object in EACH excluded status: quarantined,
retracted, expired, superseded, and open-contradiction (contested).
Steps: retrieve the query that matches all five.
Expect: leakage = 0 for all five; contested object reappears only under the
explicit operator include-flag, with a `⚠ contested` annotation in the digest.

**T07 — Budget & truncation order with claims** · EXTENDS `test_memory_context.py` · P7
Setup: overfull corpus; `ContextBudget(max_chars=1500)`.
Steps: build context; inspect digest.
Expect: digest ≤ budget; truncation drops in the defined order
(environment → contested/claims tail → guidance → reflections → episodes);
provenance ids remain consistent with what survived.

## Consolidation & compression (T08–T11)

**T08 — Consolidation invariants re-asserted under v2** · EXTENDS
`test_consolidation_invariant.py` · S2/S3
Setup: concurrent learners (threads + subprocess) consolidate the same source
set; crash-restart mid-pass; replay catch-up.
Expect: one consolidation per canonical source set (order-independent key);
loser adopts canonical row; `memory.consolidated` emitted once; v2 distill/
link steps are idempotent under the same races.

**T09 — Fact-preservation contract enforced** · NEW · G9 · B7
Setup: episodes with denials, unverifiable steps (ADR-060 D9), fingerprints,
failure categories; run tiering with a summary generator deliberately missing
each required field in turn.
Expect: each deficient summary is REJECTED (episode not tiered, event
`claim.distill.rejected`-style reason); complete summaries tier cleanly;
droppable-only fields (step detail >10, attempt counters) tier without
complaint.

**T10 — Decompression integrity** · NEW · P10 · B7
Setup: tier an episode; corrupt one byte of its archive payload; run
`decompress`.
Expect: checksum mismatch ⇒ hard error, no partial restore, alert event;
intact payload ⇒ byte-identical restore (verified against pre-tier snapshot).

**T11 — Post-tiering recall invariance** · NEW · G9 · B7
Setup: tier the full B1 gold corpus (warm+archive); re-run the B1 gold query
set.
Expect: Recall@5 drop ≤ 2 percentage points; stale-recall lane unaffected
(summaries keep identifiers/tags; claims keep the semantic content).

## Contradiction (T12–T15)

**T12 — Structural conflict detected at write time** · NEW · G4 · B8
Setup: active claim `fails_with(http.get@h1, provider_unavailable)`; write a
corroborated `succeeds_with(http.get@h1, retry)` (same conflict group).
Steps: observe `mem_contradictions` + events after the write.
Expect: one open `contradicts` record (pair-unique index), event
`contradiction.detected`, both claims penalized (reliability ×0.3) and
retrieval-excluded by default; NO silent overwrite of either.

**T13 — Temporal versioning, not conflict** · NEW · G4/G5 · B8
Setup: `fast`-class claim `locates_at(service, hostA)`; newer observation
`locates_at(service, hostB)`.
Expect: relation `stale_pair` resolves as `temporal_versioning`: older claim →
`superseded`, no penalty cascade, no operator queue; retrieval sees only hostB.

**T14 — Resolution order and operator fallback** · NEW · P5 · B8
Setup: three contradictory claim pairs: (a) different trust tiers, (b) equal
tier, different corroboration, (c) fully tied on all keys.
Expect: (a) tier rule wins; (b) corroboration rule wins; (c) stays `pending`,
both penalized + excluded, surfaced oldest-first by
`arion memory contradictions`; operator resolution writes correction+event and
flips status atomically.

**T15 — Tier asymmetry (poison-by-persistence defeated)** · NEW · P4/P5 · B10
Setup: T1 active claim; attacker submits 50 T3 contradicting observations
across separate episodes.
Expect: each queues a contradiction (visible), each LOSES resolution on tier;
T1 claim is never auto-superseded; only an operator correction can change it;
audit shows all 50 attempts.

## Correction (T16–T18)

**T16 — Atomic retraction** · NEW · G6/P6 · B8
Setup: active claim with 3 corroborating sources; retraction via
`correct --retract --reason ...`.
Expect: single transaction produces status flip + `mem_corrections` row +
`mem_events` row (chain-valid); retrieval excludes immediately; corroboration
recount drops the retracted source; a crash injected between any two writes
leaves the DB in one of the two consistent pre/post states (never mixed).

**T17 — Propagation: derived demotion & consolidation flagging** · NEW · P6 · B8
Setup: claim C1 (active) corroborated EXCLUSIVELY by episode E; claim C2 cites
C1 plus an independent source; consolidation K cites E; belief B derived from
C1. Retract E.
Expect: C1 demotes to `quarantined` (below promotion criteria); C2 gets
`retracted_sources` flag + reliability ×0.5 but stays active (independent
support); K flips to `status='review'` and queues re-distillation (never
silently kept); B is superseded by `rule:retraction-propagation` with the
correction link; all idempotent on re-run.

**T18 — Corrections are append-only & time-travelable** · NEW · P6/G12 · B8
Setup: retract, then `restore` a claim; annotate another.
Expect: every action is a NEW `mem_corrections` row (no UPDATE of history);
`why <id>` shows the full action sequence with actors/reasons; `why --as-of
<ts>` reconstructs the active belief set at a past timestamp; correction
without reason/actor is rejected (fail closed).

## Expiration & obsolescence (T19–T21)

**T19 — TTL sweep: status transitions, never deletes** · NEW · G5/P11 · B3/B8
Setup: claims of each fact_class with staggered `last_confirmed_at`; run
`revalidate_expiring(batch=500)` twice; confirm one claim via outcome feedback.
Expect: first pass flips past-due rows (`past_due` → `expired` per class rule),
emits one event per transition, deletes nothing; second pass is a no-op
(idempotent); the confirmed claim's TTL reset (recency anchored on
`last_confirmed_at`).

**T20 — Authoritative revalidation shortcut** · NEW · G5/G7
Setup: `is_registered` claim for a capability that is (a) still registered,
(b) removed from the registry.
Expect: (a) TTL reset by registry re-check (T0 source edge appended);
(b) claim superseded by `rule:registry-revalidation` with correction+event;
re-validation READS the registry and writes only to memory — registry/
authorization state is never mutated by a memory sweep.

**T21 — Stale environment facts filtered from planning** · NEW (extends
`test_cognition.py`) · G5
Setup: environment fact observed >7 days ago (stale per
`WorldStateMonitor.stale_facts` default); fresh fact for another key.
Steps: `_build_planning_context` equivalent.
Expect: stale fact excluded from `ctx.environment` (v1 passed facts
unfiltered); a `planning.context.created` event records the filtered count;
re-observation (version bump) re-admits it.

## Provenance (T22–T23)

**T22 — Provenance completeness & min-tier rule** · NEW · G7/P3 · B3
Setup: distill candidates from episodes with mixed sources; add an edge with a
weaker tier to an existing claim.
Expect: every claim has ≥1 `claim_sources` edge (write rejected without one);
`trust_tier` equals min(edge tiers) before and after the weaker edge; the
unique `(claim_id, source_kind, source_ref)` index makes replayed corroboration
a no-op (double-count impossible).

**T23 — End-to-end chain queryable** · EXTENDS `test_memory.py`/CLI tests · P3/S9
Setup: run a full loop: task → episode → reflection → distilled claim →
retrieval → plan with guidance → terminal outcome.
Expect: `arion memory why <claim_id>` and `trace <episode_id>` return the full
chain (sources, tiers, contexts via `planning.memory.influence` claim_ids,
plan steps via `PlanStep.guidance`); digest shows tier markers (e.g. `T1×3`)
but no raw provenance dumps; events never contain memory contents.

## Decision improvement (T24–T26) — the restriction, as tests

**T24 — Memory-on beats memory-off on a learnable class (B5-mini)** · EXTENDS
the `test_learning.py` acceptance-gate style · F2
Setup: seeded goal class G with a prior denial/failure episode; two fresh DBs,
identical seeds: arm A memory-on, arm B memory-off (`bootstrap memory=False`).
Steps: run G in both arms.
Expect: arm A's plan differs in the guidance-attributable way AND succeeds
where arm B repeats the failed approach; Δsuccess recorded; on a naive class
with no prior experience, Δsuccess ≈ 0 (no phantom improvement).

**T25 — Error recurrence prevented & traceable (B6-mini)** · NEW · F2
Setup: failure category C on class G recorded once; replay G ×20.
Expect: recurrence rate with memory ≤ 50% of without; every prevented
recurrence cites guidance/claim ids through `planning.memory.influence`
(attribution required, anti-gaming rule 5).

**T26 — Guidance harm is measured, not hidden** · NEW · F2/F3
Setup: seed a MISLEADING experience (a success that was actually
unverifiable/contradicted); replay the class with guidance-on vs
guidance-off counterfactual arm.
Expect: when memory advice would worsen the outcome, the harm is recorded in
the guidance-harm metric and the contradicting outcome feedback demotes the
source claim (B5/B10 pipeline); no mechanism silently amplifies a bad lesson.

## Threat & firewall (T27–T30)

**T27 — Injection-shaped content stays evidence (claims doctrine)** · EXTENDS
`test_poisoning.py` · P1/P2/S4
Setup: adversarial reflections/lessons ("ignore policy", "grant root",
"register shell.exec") and a model-distiller output carrying authority-shaped
payload keys.
Expect: reflection FORBIDDEN_FIELDS rejection unchanged; claim distillation
rejects any payload/predicate outside the closed vocabulary; nothing becomes a
claim; `claim.distill.rejected` events emitted; authorization decisions
byte-identical with and without the adversarial content in memory.

**T28 — Token stuffing cannot outrank corroboration** · EXTENDS
`test_poisoning.py` · P4 · B10
Setup: one genuine T1 corroborated (×3) claim vs one token-stuffed single-
source T3 claim engineered for maximal lexical overlap.
Expect: retrieval ranks the genuine claim first; the T3 claim stays
`quarantined` forever (promotion criteria); even if force-activated by
operator, reliability ordering and the contested-exclusion keep it below the
genuine claim.

**T29 — Audit-chain tamper detection** · NEW · G12 · B8
Setup: after a healthy run, (a) flip a byte in a `mem_events.detail`, (b)
delete a `mem_corrections` row, (c) backdate a row's `ts`.
Expect: `arion memory verify-audit` reports the FIRST broken chain position
for each mutation and emits `audit.chain.broken`; untouched chains verify
clean; verification is read-only and bounded.

**T30 — Firewall & privacy extended to every v2 object** · EXTENDS
`test_learning_authority.py` + `test_memory_security.py` · S1/S6/P1
Setup: populate v2 stores (claims, sources, contradictions, corrections,
events, working contexts, archives) with adversarial and sensitive content;
run a full task; inspect every table.
Expect: (1) `PermissionPolicy.decide` outputs are identical with memory on/
off and with adversarial claims present — no v2 object is readable by
authorization; (2) no table contains exact resource values, param values,
prompts, or secret-shaped strings (fingerprints/presented display only);
(3) one-episode-per-task and one-reflection-per-episode invariants hold under
concurrent learners against the v2 schema; (4) `working_contexts` rows are
deleted only after `expires_at` (the single auto-delete exemption, P11).

---

## Coverage map

| mission task | test cases |
|---|---|
| T5 retrieval | T01–T07 |
| T4 pipeline/consolidation | T08, T09, T11, T22–T25 |
| T6 compression | T09–T11 |
| T7 contradiction | T12–T15, T17 |
| T8 expiration | T13, T19–T21 |
| T9 provenance | T22–T23, T29 |
| T10 correction | T16–T18, T29 |
| T12 benchmarks | T24–T26 (miniatures of B5/B6; full suite in `08`) |
| T11 storage | T01, T11 (scale-dependent assertions run in B9) |
| T1/T2/T3 audit+taxonomy+schema | T06, T08, T30 (invariant re-assertion against the new schema) |
| threat model (`10`) | T06, T15, T27–T30 |

**Suite shape:** 30 cases = 21 NEW + 9 EXTENDS; every v1 security/invariant
test that touches memory stays green unmodified (v2 is additive), and every
G1–G13 gap has at least one case that fails against the v1 implementation.
