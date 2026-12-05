# 06 — Provenance Tracking & Correction with Audit History (Tasks 9–10)

**Scope:** every stored claim can answer *where it came from, how much it is
trusted, when it was last confirmed, and what changed it* — and any memory can
be corrected **without erasing the record that it was ever believed**. v1
already carries ID-level provenance (`PlanningContext.provenance`,
`planning.memory.influence`, `Belief.provenance`, `PlanStep.guidance`); v2
upgrades it from "an ids-in-a-dict" to a graded, queryable, tamper-evident
provenance graph with a correction mechanism on top (fixes G6/G7/G12).

---

## 1. Provenance model (Task 9)

### 1.1 Trust tiers

| tier | name | assigned to | examples | promotion power |
|---|---|---|---|---|
| **T0** | authoritative | operator actions, registry-derived facts, policy *observations* recorded as evidence | `is_registered` revalidated against CapabilityRegistry; operator-entered preference (`source='user'`); operator correction | promotes alone |
| **T1** | deterministic-derived | deterministic distillation from a verified episode (`04` §1.1) | `denied_on` from a real denial event; `fails_with` from a verified failure category | promotes alone |
| **T2** | model-derived, validated | ModelReflector output and any model-distilled claim passing schema + FORBIDDEN_FIELDS validation | a lesson generalized by the model planner's reflector | needs ≥2 corroborations |
| **T3** | external, unverified | capability observations of outside content | "the web page says X", file contents, third-party API responses | **never promotes alone** (quarantine floor) |

Tier rules (all storage-enforced or write-validated):

1. `claim.trust_tier = min(trust_tier of its source edges)` — the weakest
   source governs; adding an edge can only lower a claim's tier (recompute).
2. Tier ordering is monotone in resolution: a T2 source can never automatically
   supersede a T1 claim (`05` §2.3 asymmetry rule).
3. Tier is stamped **at capture time** by the component that produced the
   observation — never inferred later from content (content-sniffing for
   trust would be gameable).
4. The tier vocabulary is closed: a new source kind requires a code change +
   test, not a config string from model output.

### 1.2 The provenance graph

```
 external content / user / registry          (T3 / T0 sources)
        │ observation (source_kind=observation, task+step refs kept)
        ▼
 EPISODE ──(linked)──► REFLECTION ──(distilled)──► CLAIM ◄──corroborates── CLAIM'
   │ T1/T2/T3 edges in claim_sources              │  T0..T3, min-governed
   │ (episode rows carry their own source marker: │
   │  engine/deterministic vs model reflector)    ▼
   │                                    PlanningContext.provenance.claim_ids
   ▼                                             │
 guidance (episode_id, reflection_id,            ▼
   claim provenance) ────────────────► PlanStep.guidance (v1, unchanged)
                                               │
                                               ▼
                              planning.memory.influence audit (ids, counts,
                              guidance categories — never contents; ADR-033)
```

Every hop is an id-reference, so the full chain *web page → observation →
episode → reflection → claim → context → plan step → outcome* is answerable
by query, and every hop is bounded (ids/counts in events and digests).

### 1.3 Provenance completeness matrix (required per object)

| object | required provenance | enforced by |
|---|---|---|
| Episode | task_id (+ goal_id), source marker (engine path), resource fingerprints | v1 `build_episode_from_task` (unchanged) |
| Reflection | episode_id (1:1), reflector source marker (`last_source`) | v1 invariant + `reflection.created` event |
| Consolidation | immutable `source_key` + source_episode_ids | v1 DB unique index (unchanged) |
| Claim | ≥1 `claim_sources` edge; trust_tier = min(edge tiers); provenance JSON | `03` §2.1–2.2; write validation (P10) |
| Guidance | episode_id + reflection_id (v1) + claim_ids (v2) | `MemoryGuidance` fields (extended) |
| PlanningContext | provenance dict incl. `claim_ids` | v2 `retrieve_context` (`04` §4.5) |
| PlanStep | `PlanStep.guidance` provenance (v1, unchanged) | ADR-014 §5 mechanics |
| Correction | actor, reason (required), evidence refs, prev_hash | `mem_corrections` schema (`03` §2.4) |
| mem_events | prev_hash/row_hash chain | `03` §2.5; `verify-audit` verb |

### 1.4 Provenance queries (new CLI, read-only)

```
arion memory why <claim_id>        # sources+tiers, corroboration history,
                                   # contradiction history, correction history,
                                   # TTL state, derived-by list
arion memory trace <episode_id>    # episode -> reflection -> claims -> contexts
                                   # (via planning.memory.influence) -> plans
arion memory verify-audit          # recompute mem_events + mem_corrections
                                   # hash chains; report first break
```

All bounded (default page sizes), JSON-output capable, never expose exact
resource values (fingerprints/display only — S6).

### 1.5 Digest-level visibility

`PlanningContext.digest()` may show a claim's **tier and corroboration count**
(e.g. `"reliability": "T1×3"`) but never raw provenance dumps: the model sees
graded advice, the audit sees the graph. Budget machinery unchanged (P7).

## 2. Correction mechanism (Task 10)

### 2.1 Operations

| action | effect | audit trail |
|---|---|---|
| `retract` | target `status='retracted'` + `retraction_reason`; excluded from retrieval/corroboration immediately (same transaction) | correction row + event + loser links |
| `supersede` | old row `status='superseded'`, `superseded_by=<new>`; new row inserted | both rows + correction + event |
| `annotate` | appends a bounded note to the object's provenance JSON; **never changes content fields** | correction + event |
| `reclassify` | changes `fact_class`/`trust_tier`-eligible metadata (e.g. operator marks a T3 claim as user-confirmed ⇒ re-tier with a T0 edge) | correction + event |
| `restore` | reverses a previous retract/expire via a NEW correction row (history never rewritten) | correction + event |

Actors: `operator:<id>` (CLI, T0) or `rule:<name>` (deterministic rules —
registry revalidation failure, checksum mismatch, contradiction resolution,
retraction propagation). **Models can never be the actor of a correction**; a
model can only cause a contradiction to be *queued* (`05` §2), which an
operator or higher-tier rule must resolve. Reason is required on every
correction (fail-closed, v1 `prune` validation doctrine).

### 2.2 The correction transaction (atomic, append-only)

```python
def correct(target_kind, target_id, action, reason, actor, evidence):
    require_nonempty(reason)                      # fail closed
    with db.begin_immediate():
        prev = mem_corrections.last_hash()        # chain over corrections
        insert mem_corrections(correction_id, ..., actor=actor,
                               evidence=evidence, prev_hash=prev)
        apply_status_transition(target, action)   # same transaction as the log entry:
                                                  # a correction without its effect, or
                                                  # an effect without its log, is impossible
        insert mem_events(kind="correction.applied", target=target_id,
                          detail={ids, counts, action}, actor=actor,
                          prev_hash=mem_events.last_hash())
        propagate(target, action)                 # §2.3, same transaction where feasible,
                                                  # else queued with its own events (idempotent)
```

Hash chains (`prev_hash`/`row_hash`, `03` §2.4–2.5) make silent history
rewriting detectable: editing or deleting any past correction/event breaks
every subsequent hash, and `arion memory verify-audit` localizes the first
break (G12 fix; threat T8 in `10`).

### 2.3 Propagation rules (what happens downstream of a correction)

1. **Claim retracted ⇒ corroboration recount.** Every claim corroborated by
   the retracted source recomputes `corroboration` excluding it (DB-unique
   edges make the recount exact); claims that fall below promotion criteria
   demote to `quarantined` (never deleted — P11).
2. **Claim retracted ⇒ derived review.** Claims citing it get
   `provenance.retracted_sources += [id]`, `reliability ×0.5`, and a queued
   `stale_pair` review; they are NOT auto-retracted (derived knowledge may
   have independent support — the recount in rule 1 decides).
3. **Episode retracted ⇒ guidance silence.** Guidance derives from
   active-status sources only; the retrieval status gate (`04` §4.2) means a
   retracted episode silently stops producing guidance. Its denials/fingerprints
   remain visible in audit (erasure would itself be a corruption vector).
4. **Consolidation untouched, flagged.** Consolidation rows are immutable
   (v1); a retraction touching their sources sets
   `consolidations.status='review'` (new status value, additive) and queues
   re-distillation of the group. This is the *consolidation-laundering*
   defense: a bad lesson merged into a permanent record cannot stay merged
   silently (`10` T9).
5. **Legacy belief superseded by rule.** A v1 `Belief` whose provenance cites
   a retracted claim is superseded (`rule:retraction-propagation`) with the
   correction link in its new revision's provenance — belief history stays
   append-only exactly as v1 does it.
6. **Everything propagates idempotently.** Propagation is a queue processed
   by the periodic worker; re-running changes nothing (S3 doctrine).

### 2.4 Correction UX (operator surface)

```
arion memory correct claim clm_x --retract --reason "verified against registry: predicate false" \
              --evidence ep_a1b2 --evidence task_c3d4 [--json]
arion memory correct episode ep_x --annotate --reason "goal text contained a customer name; redacted display only"
arion memory correct claim clm_y --restore --reason "fresh confirmation obs_z supersedes expiry"
arion memory corrections [--target <id>] [--json]     # read-only history, bounded
```

Every verb is audit-logged with the operator identity from the existing CLI
actor convention; none can touch authorization state (P1 — corrections change
*what Arion believes*, never *what Arion may do*).

### 2.5 Why corrections preserve audit history (the mission requirement)

- No `UPDATE` of content columns on any historical row — only `status`,
  `superseded_by`, `retraction_reason`, and provenance-JSON appends.
- No `DELETE` except operator `prune` (which now refuses tombstone-referenced
  rows, `03` §4).
- The chain `mem_corrections.prev_hash` + `mem_events.row_hash` makes the
  *sequence* of beliefs tamper-evident: an auditor can verify that "belief B
  replaced belief A at time T by actor X for reason R" was not backdated or
  erased.
- Time-travel query: `arion memory why <id> --as-of <ts>` reconstructs the
  active belief set at any past timestamp from status transitions + events
  (read-only; bounded).

## 3. Invariants added by this document (for the test suite)

| # | invariant | test case |
|---|---|---|
| I-P1 | no claim exists with zero source edges | T22 |
| I-P2 | trust_tier equals min over edges; adding a weaker edge lowers it | T22 |
| I-P3 | retraction removes a claim from retrieval and from corroboration counts in the same transaction | T15 |
| I-P4 | every correction has reason+actor and a chain-valid correction+event pair | T16, T29 |
| I-P5 | tampering with any mem_events/mem_corrections row is detected by verify-audit | T29 |
| I-P6 | retracted-episode guidance production stops; audit visibility remains | T17 |
| I-P7 | consolidation of retracted sources is flagged for review, never silently kept | T17 |
| I-P8 | corrections never alter authorization decisions (firewall extended) | T30 |
