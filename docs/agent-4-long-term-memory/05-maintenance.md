# 05 — Compression, Contradiction Detection, Expiration & Obsolescence (Tasks 6–8)

**Scope:** keeping the memory store small enough to be useful, honest about
conflicts, and free of stale knowledge — without ever silently losing a fact
(P6/P11) or granting anything authority (P1). All three mechanisms are
deterministic reference paths with bounded batches, dry-run modes, and
hash-chained events; all are idempotent and crash-resumable (S3 doctrine).

---

## 1. Memory compression without losing critical facts (Task 6)

### 1.1 Principle: compress the *view*, never the *evidence*

v1 stores ~630 B/episode forever and never deletes (`01` §5); consolidation
merges lessons but leaves full rows intact (G9). v2 adds a **tiering +
payload-compression** scheme where the active view shrinks while every byte
remains recoverable by an operator:

| tier | entry condition | active view | full payload |
|---|---|---|---|
| **hot** | age ≤ 90 days (default) | full structured row | inline (as today) |
| **warm** | 90 days < age, consolidated or low-corroboration | bounded summary + structured core (ids, outcome, tags, failure categories, fingerprints, importance, status) | moved to `episode_payloads_archive` (zlib-compressed JSON, stdlib) |
| **archived** | age > 365 days OR operator flag | skeleton: ids, outcome, tags, summary_ref, fingerprints, status | in archive table |

```sql
CREATE TABLE IF NOT EXISTS episode_payloads_archive (
    episode_id  TEXT PRIMARY KEY,
    payload     BLOB NOT NULL,   -- zlib.compress(json of plan_summary/actions/resources/failures verbatim)
    tier        TEXT NOT NULL,
    moved_at    TEXT NOT NULL,
    checksum    TEXT NOT NULL    -- sha256 of the UNCOMPRESSED payload (integrity on restore)
);
```

**Reversibility is a hard requirement:** `arion memory decompress <episode_id>`
restores the full row after checksum verification; a checksum mismatch is a
hard error + `audit.chain.broken`-style event (never a silent partial
restore). Compression is therefore *lossless with a lossy view* — the mission's
"without losing critical facts" is satisfied two ways: (a) nothing is ever
truly lost, and (b) the summary itself obeys a fact-preservation contract.

### 1.2 Fact-preservation contract (what a summary MUST keep)

The compression summary is not free text; it is a structured object with
required fields. A summary missing any of these fails validation (P10) and the
episode is not tiered:

1. identifiers: `episode_id`, `task_id`, `goal_id`, timestamps;
2. `outcome` + importance + lifecycle/status;
3. capability/action set (names only);
4. **denials** (scope, resource_kind, resource_fingerprint — never exact values, S6);
5. **verification results** incl. `unverifiable` step indices (ADR-060 D9 —
   "executed ≠ achieved" must survive compression);
6. failure categories + first 200 chars of each error (full error text lives
   in the archive payload);
7. `summary_ref` → consolidation_id and/or claim_ids distilled from it;
8. correction/retraction links (P6).

Droppable from the active view (still in archive): param key lists beyond the
first 10 steps, repeated step-level detail, per-step attempt counters,
recovery sub-structure beyond the `resumed` flag.

### 1.3 Knowledge-first compression

The primary compression mechanism is **promotion, not deletion**: semantic
content that matters survives as claims (tiny, corroborated, typed) even when
its source episodes go warm. The consolidation worker (`04` §3) is the engine:
distill → promote → tier sources. A benchmark (`08` B7) verifies the property
that matters: *post-compression retrieval recall on the gold set does not
drop* — compression is allowed to shrink storage, never to shrink what the
system can recall or believe.

### 1.4 Governance

- Operator-invoked or periodic worker with `--dry-run` (v1 `prune` pattern);
- bounded batches (≤500 rows/pass);
- never tiers: rows with open contradictions, retracted rows, rows referenced
  as `superseded_by`/`summary_ref` targets of surviving knowledge, rows newer
  than the hot window;
- emits `compression.tiered` / `compression.decompressed` into `mem_events`
  (hash-chained) and a bounded `memory.compressed` observability event
  (counts only);
- `prune` (v1, operator-only, delete-rows) remains the *only* path that
  removes rows, and now refuses tombstone-referenced rows (`03` §4).

## 2. Contradiction detection & resolution (Task 7)

### 2.1 Why v1 fails here (G4, verified)

Belief dedup is exact `(category, statement)` text equality
(`idx_beliefs_active_identity`). Two active beliefs can assert
"http.get on host X is achievable" and "http.get on host X fails" with zero
overlap detection; both flow into `PlanningContext`; the planner gets
contradictory advice with no signal that anything is wrong.

### 2.2 Detection (deterministic rules, four triggers)

Triggers: **write path** (corroboration/insert), **outcome feedback**
(`04` §1.3), **consolidation sweep**, **revalidation sweep**, plus operator.

```python
def detect_contradictions_for(claim) -> list[Contradiction]:
    out = []
    peers = claims.find_active(kind=claim.kind, subject=claim.subject)
    for p in peers:
        if p.claim_id == claim.claim_id:
            continue
        if is_duplicate(claim, p):                      # normalized statement equality
            out.append(rel="duplicate")                 # merge candidate, not a truth conflict
        elif shares_conflict_group(claim.predicate, p.predicate) \
                and functional(claim.predicate) and functional(p.predicate) \
                and claim.object != p.object:
            if claim.fact_class in ("fast", "ephemeral") or p.fact_class in ("fast", "ephemeral"):
                out.append(rel="stale_pair")            # temporal versioning, §2.4 rule T
            else:
                out.append(rel="contradicts")
        elif paired_negation(claim, p):                 # succeeds_with(S,O) vs fails_with(S,O)
                                                         # same resource fingerprint => same conflict group
            out.append(rel="contradicts")
        elif past_ttl(p) and is_newer(claim, p):
            out.append(rel="stale_pair")
    for c in out:
        queue_once(c)                                   # UNIQUE(claim_a, claim_b) at DB level
        emit_mem_event("contradiction.detected", c)     # ids only
    return out
```

Note what detection does **not** do: it never compares free-text lessons for
"semantic opposition" (that would need a model, would be non-deterministic,
and would be gameable). Typed predicates are precisely what make contradiction
detection sound and offline-testable — the payoff of the closed vocabulary
(`03` §3.1). Model-assisted analysis of an *open* contradiction queue is
allowed as an advisory suggestion at T2; it can never resolve anything.

### 2.3 Resolution rules (ordered, deterministic)

```python
def resolve(c: Contradiction):
    a, b = c.claim_a, c.claim_b
    if c.relation == "duplicate":
        winner, loser = higher_corroboration(a, b)      # tie => newer last_confirmed_at
        supersede(loser, by=winner, note="duplicate merge")     # append-only; loser row kept
        return resolved("newer_wins")
    if c.relation == "stale_pair":
        expire_or_supersede(the_older(one_of(a, b)))    # temporal versioning, NO penalty, NO conflict
        return resolved("temporal_versioning")
    # genuine contradiction: tier -> corroboration -> recency -> confidence
    for key in (trust_tier, corroboration, last_confirmed_at, confidence):
        if getattr(a, key) != getattr(b, key):
            winner, loser = (a, b) if better(a, key, b) else (b, a)
            supersede(loser, by=winner, note=f"resolved by {key}")
            return resolved(f"{'tier' if key=='trust_tier' else key}_wins")
    queue_for_operator(a, b)                            # both stay active BUT penalized:
    return pending()                                    # reliability ×0.3 via has_open_contradiction (04 §4.3)
```

Guarantees:

- **Never silently overwritten** (P5/P6): the loser row survives with
  `status='superseded'` + `superseded_by`; every resolution writes a
  `mem_corrections` row (actor, reason, evidence) and a `mem_events` chain
  entry.
- **Contested knowledge is discounted, not amplified**: while a contradiction
  is `pending`, both claims carry `reliability × 0.3` and are excluded from
  retrieval by default (`04` §4.2) — the system prefers ignorance over a
  coin-flip, and says so (`⚠ contested` only under an explicit operator flag).
- **Operator path:** `arion memory contradictions` (list open),
  `... resolve <id> --winner <claim_id> --reason "..."` (writes correction +
  event; reason required, fail-closed).
- **Asymmetry rule:** a T0/T1 claim can only be superseded by another T0/T1
  claim or an explicit operator correction — model-derived (T2) or external
  (T3) evidence can *queue* a contradiction against authoritative knowledge
  but can never win resolution automatically. (Stops "poison by persistence":
  an attacker cannot wear down a verified fact by submitting many weak
  contradicting observations — each queues, each loses on tier, each is
  visible in the audit.)

### 2.4 Detection coverage vs. corruption vectors

| vector | detected as | example |
|---|---|---|
| False generalization | contradicts (outcome feedback) | "succeeds_with(http.get@h1)" vs verified failure on same subject |
| Stale world knowledge | stale_pair → temporal_versioning | "locates_at(service, hostA)" after a migration observation |
| Duplicate drifted lessons | duplicate | two howto claims, same content, different ids |
| Poisoned single-source belief | quarantined (promotion gate) + contradiction vs T1 peer | T3 "denied_on" from a web page vs deterministic denial episode |
| Correction not propagated | contradiction.relation=duplicate/supersedes chain check on retraction (`06` §2) | belief derived from a retracted claim |

## 3. Expiration & obsolescence policies (Task 8)

Two distinct concepts, two distinct statuses:

- **Expired** — confirmation went stale; truth *unknown*. Status `expired`,
  set by TTL sweep. Excluded from retrieval; retained; restorable by operator
  after fresh evidence (a new corroboration flips it back to active and resets
  the TTL — feedback loop, `04` §1.3).
- **Superseded / obsolete** — known to be replaced (contradiction resolution,
  temporal versioning, retraction). Status `superseded`/`retracted`, always
  with an audit link. Excluded from retrieval; history queryable.

### 3.1 TTL policy (per fact class; defaults operator-versioned in config)

| fact_class | TTL from `last_confirmed_at` | revalidation behavior at expiry |
|---|---|---|
| `stable` | none | n/a — only contradictions/retraction age it |
| `slow` | 365 days | mark `past_due` (reliability ×0.5) for 30 days, then `expired` |
| `fast` | 7 days (aligns `WorldStateMonitor.stale_facts` default) | `past_due` 7 days, then `expired` |
| `ephemeral` | 1 hour | straight to `expired` |

**Authoritative revalidation shortcut:** for predicates with a live
authoritative source, revalidation re-queries the source instead of waiting
for evidence — `is_registered` is re-checked against the CapabilityRegistry
(read-only; this is memory *reading* system memory, never the reverse, and
cannot influence authorization). Registry-confirmed claims reset their TTL;
registry-denied ones are superseded by rule. This makes the most corruption-
sensitive semantic layer (capability existence) self-healing without any
evidence accumulation.

### 3.2 Event-driven obsolescence (beyond TTL)

1. **Outcome contradiction** → immediate resolver (`04` §1.3): a claim that
   loses to a verified outcome does not wait for its TTL.
2. **Environment change** → `WorldStateMonitor.observe` already versions facts
   and emits `world.state.changed`; v2 hooks it: claims whose subject is the
   changed fact key enter `stale_pair` detection against the new observation.
3. **Retraction propagation** → retracting a source claim expires/supersedes
   claims that cite it exclusively (`06` §2.3), with a `derived_from_retracted`
   flag on everything derived.
4. **Planning-time staleness filter** → `retrieve_context` excludes stale
   environment facts (`04` §4.5) — closes the v1 hole where `_build_planning_
   context` passed `facts[:20]` unfiltered (`01` G5).

### 3.3 Sweep mechanics

`revalidate_expiring(batch=500)`: indexed on `expires_at`, deterministic
order (oldest first), status transitions only (no deletes), one
`claim.expired` event per transition, idempotent (re-running flips nothing),
crash-safe (each row's transition is its own transaction + event). Runs inside
the periodic consolidation worker and as `arion memory revalidate --dry-run`.

### 3.4 What never expires

Consolidations (v1 rule), corrections, mem_events, operator preferences with
`source='user'` (T0 — user-stated preferences persist until the user changes
them; only *inferred* preferences get slow TTLs), and `stable`-class claims.
Expiration is a property of evidence decay, not of importance: a high-
importance claim still expires if unconfirmed — importance affects *ranking*,
never *validity* (keeping the two orthogonal is what makes reliability
scoring honest).

## 4. Failure modes & observability

| failure | behavior |
|---|---|
| worker crashes mid-sweep | next pass resumes (status transitions are idempotent; `lifecycle`-style catch-up doctrine) |
| archive payload checksum mismatch on restore | hard error, no partial restore, `mem_events` alert |
| contradiction queue backlog | operator CLI lists open items oldest-first; pending items are retrieval-excluded by default, so backlog degrades recall, never correctness |
| TTL config invalid | fail closed: sweep refuses to run, emits config error event (v1 `prune` validation doctrine) |
| distiller produces unmappable observation | evidence stays on episode/reflection; `claim.distill.rejected` event with reason (no silent drops) |

New observability events (bounded, ids/counts only): `claim.promoted`,
`claim.quarantined`, `claim.superseded`, `claim.retracted`, `claim.expired`,
`claim.reconfirmed`, `contradiction.detected`, `contradiction.resolved`,
`correction.applied`, `compression.tiered`, `compression.decompressed`,
`memory.migrated`, `memory.revalidated`.
