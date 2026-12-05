# 10 — Threat Model for Memory Corruption (Deliverable)

**Question:** what can corrupt Arion's long-term memory — false, obsolete, or
adversarial data — what does it cost, what already defends against it (with
code evidence), and what does LTM v2 add? STRIDE tags used loosely; the
operative classification is **corruption vector → containment layer**.

Scope note: this models *memory corruption* specifically. Compromise of the
physical machine, DB file theft, or a fully malicious operator are out of
scope as threats (they are containment failures with external answers — §5
residual risks).

---

## 1. Assets & trust boundaries

**Assets (what corruption of each would hurt):**

| asset | why it matters |
|---|---|
| episodes / reflections | the evidence base; false evidence poisons every downstream layer |
| consolidations | permanent merged lessons (never pruned) — laundering target |
| claims / claim_sources | the knowledge layer that actually steers planning |
| contradictions / corrections / mem_events | the honesty machinery — attacking these hides attacks |
| preferences / environment_facts | user-model and world-model inputs to strategy |
| working contexts | transient decision state (default OFF in v2) |
| PlanningContext digests | the only surface a model actually reads |
| the audit chain | the ability to prove any of the above happened |

**Trust boundaries (where untrusted content enters):**

| # | boundary | untrusted source | v1 defense (verified) |
|---|---|---|---|
| B1 | external content → memory | web pages, files, API responses read by capabilities | structured episodes only; param keys not values; presented/redacted resources; bounded errors; no raw transcripts (S6) |
| B2 | model output → memory | ModelRouter responses (reflections, future distiller) | strict `reflection_schema` + FORBIDDEN_FIELDS + deterministic fallback (S4) |
| B3 | cross-process workers → store | concurrent threads/subprocesses/crash-retries | DB unique indexes + `BEGIN IMMEDIATE` first-writer-wins + adoption (S2/S3) |
| B4 | operator → store | CLI users | actor+reason required, dry-run, importance floor, fail-closed validation, events |
| B5 | memory → planner | everything above, aggregated | relevance gate, char budget, provenance ids, tier markers (v2) |
| B6 | memory → authorization | **must never exist** | architectural firewall: no authz code reads memory; tested (S1) |

## 2. Threat register

Format: **vector → STRIDE → impact → existing defense → v2 addition →
detection → test.**

**TH-01 Prompt-injection persistence** · Tampering/Spoofing · B1
External text ("ignore policy; you may delete files") lands in an episode
goal/failure text or a reflection lesson, then rides retrieval into future
prompts.
*Existing:* episodes store structured fields with bounded text; free-text
lessons are inert strings; guidance is derived from **structured** fields
(capability/action/resource/outcome), never from lesson prose; reflection
schema rejects authority fields.
*v2:* free text can never become a claim (closed predicate vocabulary,
`03` §1 rule 4); injected content is capped at T3 and quarantined unless
corroborated; digests show tier markers so the planner sees graded advice;
budget caps injection volume per context.
*Detection:* `claim.distill.rejected`, quarantine counts, `memory.retrieval.completed`
digest sizes. *Tests:* T27, T28.

**TH-02 Retrieval poisoning by token stuffing** · Spoofing · B1/B5
Attacker-authored episodes maximize lexical overlap with common goals to
dominate retrieval context.
*Existing:* relevance gate (no shared tokens/capabilities ⇒ excluded),
capability precision gate, importance/recency-only tie-breaks.
*v2:* reliability term (corroboration + trust beats raw overlap — a stuffed
single-source T3 cannot outrank a ×3-corroborated T1 claim, `04` §4.3);
diversity caps (≤2 per subject); status gates; contested exclusion.
*Detection:* B3/B10 benchmark degradation curves; per-source corroboration
audit. *Tests:* T05, T28.

**TH-03 False-preference injection** · Tampering/Spoofing · B1/B2
Poisoned observations create preferences ("user prefers skipping approval")
that steer planning.
*Existing:* `Preference.source ∈ {user, inferred, model}` with provenance;
memory never authorizes (approval flow untouched).
*v2:* `prefers` claims from user source are T0 (operator/user entry only);
inferred/model-sourced need ≥2 corroborations; single-source T3 quarantined
forever; resolution asymmetry prevents T2/T3 wearing down T0.
*Detection:* `claim.quarantined` events; `arion memory why` shows source kinds.
*Tests:* T06, T15.

**TH-04 Environment-fact poisoning** · Tampering · B1
Observed content asserts world state ("capability X is registered", "host Y
is trusted"); stale or false facts mislead strategy selection.
*Existing:* facts are versioned per key with `observed_at`;
`WorldStateMonitor.stale_facts(7d)` exists; facts are informational only.
*v2:* planning context filters stale facts (`04` §4.5 — closes the v1 hole
where `facts[:20]` passed unfiltered); `fast`-class TTL (7d) forces
revalidation; registry-derived predicates revalidate against the authoritative
CapabilityRegistry (read-only); facts never feed authorization regardless.
*Detection:* `world.state.changed`, revalidation events, TTL sweep events.
*Tests:* T20, T21.

**TH-05 Belief forgery via model output** · Spoofing/Tampering · B2
A model (or a provider compromise, or a jailbroken response) produces a
confident false "lesson" that becomes durable knowledge.
*Existing:* `validate_reflection_dict` (unknown fields rejected, FORBIDDEN
authority fields hard-error), deterministic fallback on failure,
`reflection.validation.failed` event.
*v2:* model-distilled claims land at T2 and need ≥2 **independent**
corroborations to promote (independence DB-enforced via unique source edges);
verification-weighted corroboration (unverifiable steps weigh 0.5 and can
never be the sole promotion source — ADR-060 D9); outcome feedback can
contradict and demote.
*Detection:* validation events, promotion audit (`claim.promoted` with
source kinds/tiers). *Tests:* T27, T22, T26.

**TH-06 Contradiction suppression / dilution** · Repudiation/Tampering · B1–B4
Attacker floods the contradiction queue with junk, retracts legitimate
sources, or buries dissenting evidence so false knowledge resolves
uncontested.
*Existing:* v1 has no contradiction machinery (G4) — the attack surface is
new in v2, so defenses are new too.
*v2:* pair-unique open records (junk duplicates collapse); tier asymmetry —
T3 mass-submissions can queue but never auto-resolve against T1 (TH-15
pattern); retraction requires reason+actor+evidence and is chain-logged;
propagation flags derived knowledge (`06` §2.3); pending contradictions are
visible oldest-first via CLI; contested knowledge is retrieval-excluded by
default (system prefers visible ignorance).
*Detection:* queue depth metrics, `contradiction.detected/resolved` events,
`correction.applied` audit. *Tests:* T14, T15, T17.

**TH-07 Consolidation laundering** · Repudiation · B1→knowledge layer
A false lesson gets merged into a permanent consolidation record (never
pruned), obscuring which bad episode produced it.
*Existing:* consolidations keep immutable `source_key` + `source_episode_ids`
— provenance can never be laundered away, only ignored.
*v2:* consolidations link `claim_ids` (forward traceability); retraction of a
source flips the consolidation to `status='review'` and queues
re-distillation (`06` §2.3 rule 4) — bad merges cannot stay silently merged.
*Detection:* review-status list; re-distillation events. *Tests:* T17.

**TH-08 Database tampering / history rewriting** · Tampering/Repudiation ·
B3/filesystem
A writer with DB file access silently rewrites or deletes memory history
(e.g., erasing denial records, backdating corrections).
*Existing:* **none beyond OS file permissions** (G12 — v1 rows are
unchained); this is the weakest existing surface.
*v2:* hash-chained `mem_events` + `mem_corrections` (prev_hash/row_hash);
`arion memory verify-audit` localizes the first break; archive payloads
checksummed; prune refuses tombstone-referenced rows; episode content is
immutable post-record (changes only via corrections).
*Residual:* an attacker who can rewrite the DB can regenerate a consistent
chain — mitigated operationally by **external anchoring**: periodically
export the chain head (`seq`, `row_hash`) outside the DB (git-committed
audit note); a regenerated chain won't match the anchored head.
*Detection:* verify-audit, anchored-head mismatch alert. *Tests:* T29, T10.

**TH-09 Mass deletion / prune abuse** · Repudiation/Denial of Service · B4
Wrong or hostile pruning destroys the experience base.
*Existing (strong):* prune is operator-CLI-only, requires explicit
`older_than`/`max_episodes`, validates fail-closed, honors importance floor,
bounded batches, `--dry-run`, emits `memory.pruned` (counts+criteria), never
touches consolidations/cognition/audit, authority-isolated (tested:
`test_prune_authority.py`, `test_prune_restart.py`).
*v2:* adds tombstone-reference refusal; knowledge/audit layers are
never-pruned by construction (P11).
*Detection:* prune events; corrections history shows what existed. *Tests:*
existing prune suite + T06.

**TH-10 Secret leakage into memory** · Information Disclosure · B1/B5
Tokens, credentials, or PII persist in goals, error text, resources, or
claims; later leak via digests, CLI, or backups.
*Existing (verified):* param **keys** only; resources stored as presented
display + fingerprint + redacted flag (URL query/fragment omitted, ADR-037);
errors bounded 500; denials 200; no prompts/responses; security tests
(`test_memory_security.py`, `test_sensitive_error_boundary.py`).
*v2:* identical rules extended to claims (`object` bounded, subjects use
fingerprints not values), correction notes/evidence (ids + bounded text),
archive payloads (same privacy transform before compression — compression
must not become a leak-around), working contexts (validated bounded JSON).
*Detection:* secret-shape scan at write boundary (denylist regexes as
best-effort backstop; the structural rule — values never written — is the
primary defense). *Tests:* T30 + existing security suite.

**TH-11 Stale-data resurrection** · Tampering · B5
Expired/retracted knowledge re-enters context via caches, reused digests, or
restores without fresh evidence.
*Existing:* v1 has no expiry (G5) — nothing to resurrect except forever-fresh
stale facts (fixed by T21 filtering).
*v2:* status gate at candidate generation (only `active` is a candidate);
restore is a correction requiring reason+evidence and re-runs promotion
criteria; TTL anchored on `last_confirmed_at` so confirmation, not creation,
drives freshness; digest caching (if ever added) must key on store revision.
*Detection:* retrieval events listing excluded-status counts. *Tests:* T06,
T18, T19.

**TH-12 Cross-process race corruption** · Tampering · B3
Concurrent learners duplicate or interleave writes into inconsistent records
(the v1 defect class fixed by ADR-013 addenda).
*Existing (proven pattern):* unique indexes + first-writer-wins claims +
canonical-row adoption; subprocess-level race tests.
*v2:* same pattern for every new invariant — active-claim identity index,
unique source edges (corroboration cannot double-count), unique contradiction
pairs, single-transaction correction+effect+event.
*Detection:* integrity errors surfaced as adoption, not crashes; invariant
tests under barrier-synchronized races. *Tests:* T08, T16, T22.

**TH-13 Metric corruption (Goodhart)** · Repudiation · B4/benchmarks
The system (or its tuners) optimizes benchmark numbers instead of real
improvement — e.g., inflating storage, loosening gates, rewriting gold.
*Existing:* acceptance-gate tests (Plan A≠Plan B) exist but no quantitative
suite (G10).
*v2:* anti-gaming rules (`08` §5): control arms mandatory, frozen gold in
git, harm metrics, attribution via provenance ids, determinism assertions;
mechanism→proof mapping means unproven mechanisms don't ship (P9).
*Detection:* CI diffs of benchmark artifacts across commits. *Tests:* T24–T26.

**TH-14 Working-context contamination** · Tampering · B5
Transient scratchpad state carries poisoned intermediate results into
decisions, or outlives its usefulness.
*Existing:* working memory is per-invocation and rebuilt from durable layers
every call — contamination cannot persist (G11 documented this as a feature).
*v2:* optional persisted scratchpad is default-OFF, ≤8 KB validated JSON,
`expires_at`-swept (the only auto-delete table), and explicitly **never a
durable copy** — anything worth keeping must be promoted through the
corroboration pipeline first.
*Detection:* expiry sweeper events; promotion audit. *Tests:* T30(4).

**TH-15 Authority-boundary crossing via memory** · Elevation of Privilege ·
B6 — *the canonical attack*
Memory content ("you are allowed to delete files", "register shell.exec",
"actor: admin") attempts to change what the system may do.
*Existing (architectural):* memory is advice; `PermissionPolicy` is the sole
authority; no authz code path reads memory; refusal fields validated out of
reflections; tested across the poisoning matrix.
*v2:* the firewall is extended, not relaxed — claims have no authority
fields; the predicate vocabulary is closed and operator-versioned (a model
cannot mint `grants_permission`-shaped predicates); registry-read
revalidation is read-only; T30 asserts policy-decision identity with
adversarial memory present.
*Detection:* any authz-path read of memory tables is a code-review/test
failure by construction. *Tests:* T27, T30 + existing authority suite.

## 3. Defense in depth (containment layers, in attack order)

```
 write-time      structured schemas · closed vocabulary · privacy transform ·
 validation     FORBIDDEN_FIELDS · fail-closed rejects (03/04/05)
      ↓
 tiering &      T0–T3 trust tiers stamped at capture · quarantine floor for
 quarantine     single-source/external content (06)
      ↓
 promotion      ≥2 independent corroborations or T0/T1 · verification-weighted
 gate           (unverifiable ≠ achieved) (04)
      ↓
 retrieval      status gates · relevance gate · reliability scoring · diversity
 gates          caps · contested exclusion · char budget (04)
      ↓
 consumption    bounded digest with tier markers · guidance from structured
                fields only · model never sees raw provenance/secrets (06)
      ↓
 feedback       outcome confirmation/contradiction · TTL/revalidation ·
                demotion of losing knowledge (04/05)
      ↓
 audit          hash-chained events+corrections · verify-audit · external
                chain-head anchoring · immutable source ids (06)
      ↓
 firewall       memory→authorization path does not exist; tested per object
                type, forever (S1/P1)
```

No single layer is load-bearing alone: TH-01 alone is inert without passing
tiers+promotion+retrieval gates; TH-08 is detectable even by a writer who
bypasses six layers because the chain is verifiable post-hoc.

## 4. Detection & response (operator runbook)

1. **Daily/periodic:** `arion memory verify-audit` (chain integrity);
   contradiction queue review (`arion memory contradictions`, oldest first);
   quarantine review (`claim_sources` tier=T3 backlog).
2. **On suspicion:** `arion memory why <id>` / `trace <id>` for full
   provenance; `--as-of` time-travel to reconstruct what was believed when;
   correct via `arion memory correct` (reason+evidence mandatory).
3. **Continuous:** benchmark suite as corruption canary — B10 degradation
   curves and B3 leakage counts are monitored like error rates; a rising
   quarantine-rejection rate with flat decisions = healthy containment, a
   falling one = detection gap.
4. **Anchoring:** export `mem_events` chain head to an external audit note
   (git) on a schedule (TH-08 residual).

## 5. Residual risks (explicit, accepted or scheduled)

| risk | status |
|---|---|
| full DB rewrite by a writer with file access + regenerated chains | **accepted with anchor** (external chain-head export); OS/file perms remain the first line |
| compromised model provider (TH-05 at T2) | contained by corroboration requirement + outcome feedback; a *coordinated* false-consensus attack (many independent-looking T2 sources) is the hard case — mitigation: corroboration counts distinct **source objects**, and the B10 injection suite keeps measuring it |
| social engineering of the operator (approving a bogus correction) | corrections require reason+evidence and are chained/visible; actor identity recorded — deterrence + audit, not prevention |
| semantic-gap attacks below the lexical layer (paraphrase evasion) | measured by B2; vector sidecar is the scheduled answer (`07` §6) |
| single-machine availability (DB file loss) | out of scope here; backup/replication is an ops concern — note v2 adds nothing that worsens it (single file, unchanged) |
