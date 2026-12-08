# 04 — Knowledge Pipeline & Retrieval (Tasks 4–5; Deliverable: Retrieval and Consolidation Pseudocode)

**Scope:** how experiences become reusable knowledge (capture → reflect →
distill → corroborate → promote → apply → verify), and how retrieval scores
candidates on **relevance, recency, reliability, and task context** (mission
task 5, fixes G1/G8/G13). All pseudocode is deterministic-reference style,
Python-shaped, stdlib-only, and maps 1:1 onto the schema in `03`.

---

## 1. The experience → knowledge pipeline

```
 terminal task
     │  build_episode_from_task (v1, unchanged: idempotent, private, validated)
     ▼
 EPISODE (lifecycle=recorded)
     │  reflect: DeterministicReflector | ModelReflector+schema validation (v1)
     ▼
 REFLECTION (lifecycle=reflected)
     │  DISTILL (new, deterministic): structured observations -> candidate claims
     │  CORROBORATE (new): independent-source counting at storage level
     ▼
 CLAIM: quarantined ──promotion criteria──► active
     │                                        │
     │ single-source T3 stays quarantined     │ retrieved, guided, applied
     ▼                                        ▼
 (evidence retained, never deleted)     PLAN CHANGE (v1 guidance mechanics)
                                             │
                                             ▼
                                    OUTCOME FEEDBACK (new): confirm /
                                    contradict / revalidate consulted claims
```

### 1.1 Distillation (deterministic reference path)

Free text (lessons, recommendations) stays **evidence** on episodes and
reflections. Only structured, vocabulary-mapped observations become claims —
this is what makes corroboration, contradiction detection, and TTLs possible
at all (and what keeps a malicious "lesson" from mutating into durable
knowledge with a false predicate).

```python
# arion/memory/distill.py (new module; deterministic reference implementation)

DENIAL, FAIL, SUCCESS, APPROVAL = "denied_on", "fails_with", "succeeds_with", "requires_approval_for"

def distill(episodes: list[Episode], reflections: list[Reflection]) -> list[CandidateClaim]:
    out = []
    for ep in episodes:
        refl = by_id(reflections, ep.reflection_id)          # may be None
        for obs in extract_observations(ep):                 # pure rules over structured fields:
            #  ep.authorization.denials          -> denied_on(cap.action@fp, resource_display)
            #  ep.failures[].category            -> fails_with(cap.action@fp, category)
            #  verification.passed steps         -> succeeds_with(cap.action@fp, approach)
            #  ep.authorization.approvals_required -> requires_approval_for(cap.action, resource_kind)
            if obs is None:
                continue
            vocab_entry = PREDICATE_VOCAB.get(obs.predicate)
            if vocab_entry is None:
                continue                      # closed vocabulary: unmappable => evidence only, never a claim
            subject = canonical_subject(obs)  # capability.action@resource_fingerprint | user | goal:<sig>
            if not subject_ok(subject):
                reject_and_event(obs, "non-canonical subject")   # fail closed (P10)
                continue
            weight = CORROBORATION_WEIGHT[ep.verification_weight(obs)]
            #   verification.passed   -> 1.0   (observed outcome, verified)
            #   verification.unverifiable (ADR-060 D9) -> 0.5 (executed != achieved)
            #   denial/approval obs   -> 1.0   (policy decisions are authoritative observations)
            out.append(CandidateClaim(
                kind=obs.kind, subject=subject, predicate=obs.predicate, object=obs.object,
                fact_class=vocab_entry.fact_class_default,
                confidence=map_confidence(refl, ep),        # v1 _CONFIDENCE_MAP semantics, unchanged
                source="deterministic", trust_tier=TIER_1,  # deterministic derivation from verified episode
                corroboration_weight=weight,
                evidence=[ep.episode_id] + ([refl.reflection_id] if refl else []),
                statement=render(obs),                      # bounded <=600, rendered "S p O"
            ))
    return out
```

Model-backed distillation (future, optional): produces the same
`CandidateClaim` shape, must pass a `claim_schema.validate` with the
reflection-style `FORBIDDEN_FIELDS` doctrine, lands at `trust_tier=TIER_2`,
and falls back to the deterministic distiller on any validation failure
(exactly the `ModelReflector` pattern, ADR-013 §1).

### 1.2 Corroboration & promotion (storage-enforced)

```python
def promote_or_corroborate(cand: CandidateClaim) -> Outcome:
    with db.begin_immediate():                          # short claim transaction (v1 pattern)
        existing = find_active_claim(cand.kind, cand.subject, cand.predicate, cand.object)
        if existing is not None:
            inserted = try_insert_source(               # UNIQUE(claim_id, source_kind, source_ref)
                existing.claim_id, cand.evidence)      # => independence counted ONCE at DB level;
            if inserted:                               #    replays/crash retries cannot inflate corroboration
                existing.corroboration = count_distinct_sources(existing.claim_id,
                                                       weights=cand.corroboration_weight)
                existing.trust_tier  = min(existing.trust_tier, cand.trust_tier)   # weakest source governs
                existing.reliability = compute_reliability(existing)               # §4.3
                existing.last_confirmed_at = now(); existing.expires_at = ttl(existing)
                if existing.status == "quarantined" and promotion_criteria_met(existing):
                    existing.status = "active"
                    emit_mem_event("claim.promoted", existing)
            detect_contradictions_for(existing)         # (05 §2); never blocks the write
            return Outcome.ADOPTED                      # loser/concurrent path adopts canonical row
        row = ClaimRow(status="active" if promotion_criteria_met(cand) else "quarantined", ...)
        insert_claim(row); insert_sources(row, cand); emit_mem_event("claim." + row.status, row)
        return Outcome.CREATED

def promotion_criteria_met(c) -> bool:
    # P4: corrobate before promote. One T0/T1 source is enough (authoritative or
    # deterministic-from-verified-episode); anything model/external needs >=2
    # independent corroborations. T3 alone NEVER promotes - quarantined forever.
    return c.trust_tier <= TIER_1 or c.corroboration >= 2
```

`Outcome.ADOPTED/CREATED` mirrors v1 consolidation semantics so the periodic
worker stays idempotent and race-safe across threads/processes (S2/S3).

### 1.3 Outcome feedback (closing the loop — the "measure" half of learning)

```python
def apply_outcome_feedback(task: Task, terminal_episode: Episode):
    consulted = consulted_claim_ids(task.id)            # from planning.memory.influence audit rows
    for cid in consulted:
        claim = claims.get(cid)
        if claim is None: continue
        verdict = evaluate(claim, terminal_episode)     # pure function over structured fields:
        #  SUPPORTS    - episode outcome matches the claim's expectation
        #                (succeeds_with confirmed by verification.passed; denied_on confirmed
        #                 by a denial event; fails_with confirmed by same-category failure)
        #  CONTRADICTS - same (kind, subject) expectation violated by a VERIFIED outcome
        #                (succeeds_with but the step FAILED with the same category;
        #                 denied_on but the action was allowed and succeeded)
        #  NEUTRAL     - unrelated step/outcome; no write
        if verdict == SUPPORTS:
            confirm(claim, source=terminal_episode, weight=verification_weight(terminal_episode))
            #  corroboration += weight (DB-unique on source_ref => idempotent per episode)
            #  last_confirmed_at = now; expires_at reset; reliability recomputed
        elif verdict == CONTRADICTS:
            cand = candidate_claim_from(terminal_episode)          # what the world now says
            queue_contradiction(claim, cand, detected_by="outcome_feedback")   # (05 §2) resolver
        #  'unverifiable' corroborations (weight 0.5) can confirm but can never
        #  be the SOLE promotion source - executed != achieved (ADR-060 D9).
```

This is the mechanism that makes the mission restriction operational: a claim
is reinforced only by **verified outcomes**, and a claim that keeps losing
contradictions is demoted/superseded by rule — knowledge quality is a feedback
property, not a write-time assumption.

## 2. Candidate generation (fixes the G1 recall collapse)

v1: `search_episodes(limit=max(50, top_k*4))` → `ORDER BY created_at DESC` —
the 50 newest rows, full stop. v2 replaces the window with **indexed
generation over the whole corpus**, then preserves the v1 recency lane as a
small complement (recency still matters; it just no longer *is* the index):

```python
def generate_candidates(query: Query, task_ctx: TaskContext, limit: int = 200):
    # Lane 1 - lexical (FTS5, whole corpus, ranked by bm25):
    lex_claims = claims.fts_bm25(query.text, status="active", limit=limit)
    lex_eps    = memory.fts_bm25(query.text, status="active", limit=limit)   # goal+tags+failure_text
    # Lane 2 - structural (task context):
    struct_claims = claims.by_subjects(task_ctx.capability_subjects())       # cap.action@* subjects
    struct_eps    = memory.search(EpisodeFilter(capability=..., outcome=...))  # v1 filters, now indexed
    # Lane 3 - recency (bounded complement, v1 semantics preserved):
    recent_eps = memory.list_recent(limit=20)
    return dedupe(lex_claims + struct_claims + lex_eps + struct_eps + recent_eps)
```

Complexity: FTS5 lookup is O(log n + matches) via the b-tree/inverted index;
the candidate set is capped at `limit` per lane, so scoring cost is **flat in
corpus size** — unlike v1, without trading recall for latency. Measured
baseline for the v1 path: ~1.1 ms at 10k episodes with a 50-row window (`01`
§5); the v2 budget target is p50 ≤ 5 ms / p99 ≤ 25 ms end-to-end retrieval at
100k episodes (`07` §4).

## 3. Consolidation (v2 batch worker)

Extends v1 `MemoryConsolidator` — grouping rules, canonical source identity,
first-writer-wins claims, never-delete semantics all unchanged. Added:
downstream claim distillation, TTL sweep, and compression tiering (hook only;
policy in `05`).

```python
def consolidate(limit: int = 200) -> Report:
    episodes = store.list_recent(limit=limit)            # or lifecycle catch-up queue (S3)
    groups = find_consolidation_candidates(episodes, min_similar=2)   # v1 rules unchanged
    report = Report()
    for group in groups:
        key = canonical_source_key(group)                # v1 order-independent identity
        if key in existing_source_keys():                # v1 idempotency
            continue
        record = merge_consolidation_record(group)       # v1: merged lesson <=800 chars, dedup
        canonical = store.record_consolidation(record)   # v1 transactional claim; loser adopts
        if canonical.created_by_this_pass:
            cands = distill(group, reflections_of(group))            # §1.1
            for c in cands:
                outcome = promote_or_corroborate(c)                  # §1.2
                report.count(outcome)
            store.link_claim_ids(canonical, promoted_ids)            # consolidations.claim_ids
            emit("memory.consolidated", ...)                         # v1 event, now + claim counts
    revalidate_expiring(batch=500)                # TTL sweep (05 §3): expired -> status flip
    tier_compress(dry_run=operator_flag)          # compression tiers (05 §1), bounded batches
    return report
```

## 4. Retrieval scoring (mission task 5: relevance · recency · reliability · task context)

### 4.1 Score

```python
W_RELEVANCE, W_RECENCY, W_RELIABILITY, W_FIT = 0.40, 0.20, 0.30, 0.10
GATE_MIN_RELEVANCE = 0.05          # normalized; below => never retrieved (v1 gate doctrine, kept)

def score(m: MemoryObject, q: Query, ctx: TaskContext) -> float:
    rel = relevance(m, q)                          # §4.2, normalized 0..1
    rec = math.exp(-age_days(m) / half_life(m))    # §4.3 recency
    rel_score = reliability(m)                     # §4.3 reliability (cached column)
    fit   = task_fit(m, ctx)                       # §4.4 task-context fit
    return W_RELEVANCE*rel + W_RECENCY*rec + W_RELIABILITY*rel_score + W_FIT*fit
```

Weights are deterministic constants, unit-tested, and benchmark-tuned (never
per-decision adaptive — adaptivity would make retrieval non-reproducible,
violating S8; tuning happens in `08` benchmarks, offline).

### 4.2 Relevance

```python
def relevance(m, q) -> float:
    if m.kind == "claim":
        base = bm25_normalized(claims_fts, q.text, m)          # porter-stemmed lexical match
        bonus = 0.0
        if m.subject in q.capability_subjects():  bonus += 0.3 # structural match on task capabilities
        if m.predicate in q.expected_predicates:  bonus += 0.2 # e.g. planning a mutation => fails_with/denied_on matter
        return min(1.0, base + bonus)
    else:  # episode (v1 token-overlap semantics, upgraded to indexed bm25 + v1 signals)
        overlap = v1_tokens(q.text) & v1_tokens(m.goal)        # keeps v1 scoring behavior for continuity
        caps    = cap_tags(m) & (q.capabilities or ALL)
        base    = 0.15*len(overlap) + 0.25*len(caps) + bm25_normalized(episodes_fts, q.text, m)
        return min(1.0, base)
```

**Gate:** `rel < GATE_MIN_RELEVANCE` ⇒ excluded, even if recent or
high-importance (v1 relevance-gate doctrine, S5/P7). **Status gate:** only
`status='active'` objects are candidates — quarantined, retracted, expired,
superseded rows are invisible to planning by construction (P5/P11). Claims
with an **open contradiction** are excluded by default (fail-safe: do not act
on knowledge known to be contested); an operator flag can include them with a
visible `⚠ contested` annotation instead.

### 4.3 Recency & reliability

```python
def half_life(m) -> float:   # days
    if m.kind == "episode":  return 30.0            # v1 decayed_importance semantics
    return {"stable": 3650.0, "slow": 365.0,        # stable: effectively never decays out;
            "fast": 7.0, "ephemeral": 0.042}[m.fact_class]   # fast aligns WorldStateMonitor staleness (7d)

def recency(m) -> float:
    anchor = m.last_confirmed_at or m.created_at    # confirmation refreshes recency (feedback loop)
    return math.exp(-age_days(anchor) / half_life(m))

def reliability(m) -> float:                        # cached on the row; recomputed on mutation
    if m.kind == "episode":
        return 1.0                                  # direct verified evidence; v1 importance handled separately
    trust  = {0: 1.0, 1: 0.9, 2: 0.7, 3: 0.5}[m.trust_tier]
    corr   = min(1.0, 0.6 + 0.2 * (m.corroboration - 1))     # 1 source: 0.6, 3+: 1.0
    contra = 0.3 if has_open_contradiction(m) else 1.0       # contested knowledge is discounted hard
    stale  = 0.5 if past_due_for_revalidation(m) else 1.0    # TTL overdue, not yet expired
    return round(m.confidence * trust * corr * contra * stale, 3)
```

Episode `importance` (outcome-weighted, v1) enters via `relevance`/ranking as
in v1; claim quality enters via `reliability`. The two never mix — evidence
strength and belief quality are different quantities (this separation is what
v1 lacked; G13).

### 4.4 Task-context fit

```python
def task_fit(m, ctx) -> float:
    f = 0.0
    if ctx.capabilities:                            # v1 precision-gate semantics, now a graded term
        f += 0.6 if subject_capability(m) in ctx.capabilities else 0.0
    if ctx.outcome_bias and m.outcome == ctx.outcome_bias: f += 0.2   # e.g. post-failure planning favors 'failed' evidence
    if ctx.resource_class and resource_class_of(m) == ctx.resource_class: f += 0.2
    return min(1.0, f) if (ctx.capabilities or ctx.outcome_bias or ctx.resource_class) else 0.5
```

The v1 hard capability gate (an `http.get` task never receives
`filesystem.read` memory unless the caller's capability set says otherwise)
is preserved as a **hard gate when the caller supplies capabilities**, and as
a graded term otherwise — documented behavior change, benchmarked (`08` B4).

### 4.5 Assemble

```python
def retrieve_context(query, ctx, budget: ContextBudget) -> PlanningContext:
    cands = generate_candidates(query, ctx, limit=200)
    scored = [(score(m, query, ctx), m) for m in cands if gates_pass(m, ctx)]
    scored.sort(key=lambda t: (t[0], t[1].anchor_ts), reverse=True)     # deterministic tie-break
    claims    = diversify(scored, kind="claim",    max_per_subject=2, top=budget.max_claims)    # new: 5
    episodes  = diversify(scored, kind="episode",  max_per_subject=2, top=budget.max_episodes)  # v1: 5
    reflections = linked_reflections(episodes) + recent_reflections(budget.max_reflections)     # v1
    guidance  = DeterministicMemoryGuidance().build(episodes, reflections, claims)              # v1 + claim sources
    env       = [f for f in world.facts(limit=50) if not world.is_stale(f)][:20]               # FIX G5: stale-filtered
    return PlanningContext(goal=query.text, claims=claims, episodes=episodes,
                           reflections=reflections, guidance=guidance, environment=env,
                           provenance=ids_of(claims, episodes, reflections, guidance),
                           budget=budget)
```

`PlanningContext.digest()` keeps the v1 character-budget machinery (bounded
truncation order, extended: contested/claims block drops before episodes) and
adds `provenance.claim_ids` so `planning.memory.influence` audits claim-level
influence too (task 9 chain: episode → reflection → claim → context → plan).

## 5. Latency & complexity summary

| stage | v1 | v2 target @100k | mechanism |
|---|---|---|---|
| candidate generation | O(50) scan, recall-limited | O(log n + k), corpus-wide | FTS5 + subject indexes |
| scoring | ~1.1 ms measured @10k | p50 ≤ 5 ms, p99 ≤ 25 ms | ≤600 candidates × O(1) score |
| consolidation pass | 17 ms @10k (limit 200) | ≤ 2 s @100k | bounded batches, unchanged algorithm + distill |
| TTL sweep | n/a | ≤ 500 rows/pass, periodic | indexed `expires_at` |
| write amplification | ~630 B/episode | +~250 B/episode amortized | claims/sources/events (`07` §5) |

Determinism: every function above is pure over stored data (no clock reads
inside scoring except `now()` injected by the caller; no set iteration order —
all sorts have total keys), keeping ADR-008 offline testability intact.
