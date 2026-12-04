# Agent 4 — Round 3: Long-Term Memory and Persistence Architecture

**Date:** 2026-12-04 · **Agent:** 4 (memory systems architect) · **Round:** 3
**Companion documents:** `docs/agent-4-long-term-memory/11-outcome-truth-contract.md`
(the canonical outcome/promotion contract this architecture implements),
`docs/agent_reports/AGENT4_ROUND_2_2_STATUS.md` (round-2.2 verification record).

## 0. Status block

| Item | Value |
| --- | --- |
| Branch / HEAD | `arena/774aeba4-arion` @ `6a89076` + this round's commit |
| Production baseline | `8e490ef` — **verified still current**: `git diff 8e490ef origin/main -- arion/` is EMPTY at `main@77dad38` (PR #21 merge was docs/scripts/tests only) |
| Candidate verified this round | PR #30 head `0b00b32` ("Round 2.2: fifteen-case false-success matrix…"); production delta unchanged since `30f0dee` (new commits `113b788`, `0b00b32` are tests/docs only) |
| Freeze compliance | **zero production-code changes** by me (`git diff 8e490ef..HEAD -- arion/` empty). Deliverable is documentation + test-only files, per round-3 rule 4 and my assignment restrictions |
| Environment | Python 3.11.2, pytest 9.2.0, local sandbox, no CI exists yet (PR #27 stale; Agent 27 owns CI) |
| Merged/closed anything | **No.** No PRs merged, no issues closed, no gates marked complete (rule 5) |

### 0.1 Personal inspection log (global rule 2 — what I personally did this round)

Live-repository facts (commands run 2026-12-04): `git fetch origin --prune`;
`git rev-parse HEAD origin/main`; `gh pr list --state all`; `gh issue list
--state open`; `gh pr view 30`; `git fetch origin pull/30/head`;
`git diff 8e490ef refs/remotes/pr/30 -- arion/memory/lifecycle.py
arion/memory/models.py arion/cognition/deriver.py`.

Code personally read at baseline `8e490ef` (== current production):
`arion/memory/{models,lifecycle,reflector,guidance,retrieval,store,consolidation}.py`,
`arion/cognition/{deriver,store,state,models,strategy}.py`,
`arion/state/{models,store}.py` (schema region),
`arion/orchestration/engine.py` (`_record_memory` 5294, `_build_planning_context`
5154, `learn_from_terminal_tasks` 5453, `_derive_beliefs` 5502, `_consolidate`
5554, resume/plan region 2700–2960), `arion/bootstrap.py` (build_engine 55;
stores 71/138/166), PR #30's `tests/test_round22_false_success_loop.py` (head
120 lines) and `docs/agent_reports/evidence/round22-in-flight-step-false-success.txt` (full).

Tests personally executed this round (exact results in §4 and §10):
- baseline: `tests/test_agent4_round3_memory_corruption.py` → `4 passed,
  6 xfailed in 0.32s`; `--runxfail` → all 6 gates fail for the documented
  reasons (transcripts in §4).
- PR #30 head `0b00b32` (fresh clone `/tmp/pr30r3`, own venv,
  `arion.__file__` asserted): their `test_round21_outcome_truth.py` → `24
  passed, 8 xfailed in 4.15s`; their `test_round22_false_success_loop.py` →
  `22 passed, 2 xfailed in 4.37s` (both match their claims); my
  `test_agent4_round3_memory_corruption.py` → `4 passed, 6 xfailed in 0.24s`
  (all 6 new gates still red on the candidate); my
  `test_agent4_round22_outcome_semantics.py` → `2 passed, 4 xfailed, 2
  XPASS(strict)` (knowledge-path fix still verified through natural flows).

Not tested / not re-run this round (rule 7 honesty): model-reflector paths
(no provider configured), true multi-process WAL contention, 10K/100K-episode
scale (specified in §9.3 only), Agent 6's future fix (does not exist yet —
no round-3 production branch was visible at inspection time).

---

## 1. Mission and scope

Make Arion's memory dependable over long periods: after failures, restarts,
contradictory evidence, and policy changes. This document delivers the twelve
required work items as follows:

| Mission item | Section |
| --- | --- |
| 1. Audit every important memory object and lifecycle | §2 |
| 2. Trace episode → guidance/reflections/beliefs/planning inputs | §3 |
| 3. Examine legacy episodes pre-dating stronger verification | §5 |
| 4. Migration strategy for historical false successes | §6 |
| 5. Explicit supersession/correction relationships | §7.2–7.4 |
| 6. Historical failures preserved when corrected | §7.5 |
| 7. Authoritative/provisional/stale/contested/invalid taxonomy | §7.1 |
| 8. SQLite persistence, restart, transactions, schema migration | §8 |
| 9. Retrieval patterns selecting stale/contradictory evidence | §3.4, §9.1 |
| 10. Scalable growth without losing evidence quality | §9.2 |
| 11. Retrieval benchmark at 10K/100K episodes | §9.3 |
| 12. Concrete migration and testing plan | §10, §11 |

Deliverable mapping: lifecycle diagram §2.2 · correction/supersession spec §7
· legacy migration plan §6 · SQLite migration recommendations §8.4 · 30 memory
corruption/recovery test cases §10 (10 executable today, 20 specified with
exact setup/expectation).

**Restrictions honored:** no production memory code edited; no duplication of
Agent 6's implementation (my artifacts pin invariants and specify fixes; the
fixes are Agent 6's by round-3 rule 4).

---

## 2. Memory object inventory and lifecycles

### 2.1 Object inventory (baseline `8e490ef`, verified line numbers)

| Object | Definition | Durable storage | Written by | Read by | Mutability |
| --- | --- | --- | --- | --- | --- |
| `Episode` | `memory/models.py:31` — goal, plan_summary (per-step status), actions, resources, outcome, verification, failures, authorization, recovery, tags, importance, reflection_id, lifecycle | `episodic_memories` (memory/store.py:25, WAL) | engine `_record_memory` (engine.py:5294) via `build_episode_from_task` (lifecycle.py:51); catch-up `learn_from_terminal_tasks` (engine.py:5453) | retrieval, guidance, deriver, `get_episode_by_task` (store.py:395) | insert-once per task (unique task_id claim, store.py:269 `BEGIN IMMEDIATE`); content refreshed in place ONLY until a reflection link exists; lifecycle advanced via `set_episode_lifecycle` (store.py:406) |
| `Reflection` | `memory/models.py:110` — what_happened/worked/failed, why, lesson, recommendation, confidence{low,med,high} | `reflections` (store.py:49) | reflector (deterministic or model, engine.py:5371–5410 fallback chain) | guidance build, planning context, deriver (procedural beliefs) | one per episode, durable first-writer claim (store.py:456); same-id re-record refreshes content |
| `ConsolidationRecord` | `memory/store.py:92` — canonical `source_key`, source_episode_ids, merged_lesson, count | `consolidations` (store.py:64) | `_consolidate` (engine.py:5554) via `MemoryConsolidator` (consolidation.py:98) | optional belief lifting (`CognitiveState.refresh_from_memory(include_consolidations=True)`, state.py:83) | insert-once per canonical source set (claim store.py:291); never deletes |
| `MemoryGuidance` | `memory/guidance.py:49` — avoid/prefer/informational + capability/action/resource + strategy + provenance ids | **not stored** — derived per planning cycle | `DeterministicMemoryGuidance.build` (guidance.py:270) from retrieved episodes+reflections | planner (via `apply_guidance_to_steps`), strategy selector, deriver | ephemeral; provenance recorded in `planning.memory.influence` audit event (engine.py:5192) |
| `PlanningContext` | episodes + reflections + guidance + provenance + budget + env facts + plan history + recovery advisory | **not stored** | `build_planning_context` (retrieval.py:100) via engine `_build_planning_context` (engine.py:5154) | planner; model digest | ephemeral, bounded (`ContextBudget`) |
| `Belief` | `cognition/models.py` — category, statement, confidence, importance, provenance{episode_ids,reflection_ids,guidance_ids}, source, version, superseded_at | `beliefs` (cognition/store.py:64, WAL) | ONE funnel: `SQLiteCognitiveStore.persist_belief` (store.py:233) via `CognitiveState.persist_belief` (state.py:52) ← engine `_derive_beliefs` (engine.py:5502), CLI refresh (interfaces/cli.py:1397) | `StrategySelector` rules (strategy.py:252 defer_retry, :297 capability_verified), planning context | append-only + versioned; superseded rows retained; partial UNIQUE index `idx_beliefs_active_identity` on (category, statement) WHERE superseded_at IS NULL (store.py:171) |
| `Preference` / `EnvironmentFact` | user prefs; observed world facts | `preferences`, `environment_facts` (cognition/store.py:83/94) | preference API; world monitor | strategy selector, planning context | keyed unique; versioned facts |
| `GoalPlan` / `StrategyOutcome` | immutable plan versions; strategy outcome history | `goal_plans`, `strategy_outcomes` (cognition/store.py:105/115) | goal manager; engine | replanning, planning context history | insert-only, UNIQUE(goal_id, plan_version) |
| Task/step state + `AuditEvent` | the RAW EVIDENCE memory is built from | state store (state/store.py:68–199): goals, tasks, checkpoints, audit_events, approvals, mutation_recoveries, locks, waiters, scheduler_work | engine lifecycle | `build_episode_from_task` (events), `learn_from_terminal_tasks` (terminal tasks) | durable CAS (revision token), WAL |

**Topology fact (verified):** all three SQLite stores open the SAME db file
through three separate connections (`bootstrap.py:71` state, `:138` memory,
`:166` cognition; each `PRAGMA journal_mode=WAL`, `busy_timeout=10000`).
Cross-store writes are therefore **not** in one transaction — coherence relies
on the retryable learning lifecycle + idempotent claims + catch-up (§8.2).

### 2.2 Memory lifecycle diagram (verified against code)

```
                         ┌────────────────────────────────────────────────────┐
                         │                  STATE STORE (evidence)             │
                         │  tasks(steps: pending|running|succeeded|failed|     │
                         │  skipped) · audit_events · checkpoints · recoveries  │
                         └───────┬────────────────────────────────┬───────────┘
                                 │ task terminal                  │ restart / crash
                                 ▼                                ▼
                   engine._record_memory (5294)          learn_from_terminal_tasks (5453)
                   [best-effort: memory failure never        catch-up: terminal tasks
                    changes task outcome; idempotent]         lacking episode/reflection
                                 │                                   │
                                 ▼                                   │
              build_episode_from_task (lifecycle.py:51)              │
              episode_outcome_for (26): reads ONLY task.status       │
              + denial events + resume events ── NOT step states ────┤  ◄── DEFECT surface
                                 │                                   │      (R3-M01/M02, §4)
                                 ▼                                   │
              episodic_memories row  lifecycle='recorded'  ◄──────────┘
                                 │  (retryable state: crash mid-learning resumes here)
                                 ▼
              reflector (deterministic; model fallback chain)  ── trusts episode.outcome
                                 ▼
              reflections row (one per episode, durable claim)  lifecycle='reflected'
                                 ▼
              _derive_beliefs (5502): guidance → deriver → persist_belief funnel
                                 ▼
              beliefs rows (versioned, append-only, provenance-tagged)
                                 ▼
              _consolidate (5554) → consolidations (never deletes)  lifecycle='consolidated'

 RETRIEVAL (every planning cycle):
   _build_planning_context (5154) [try/except → None SILENTLY on any error]
     → MemoryRetriever.retrieve (retrieval.py:40): relevance gate + scoring
     → build_planning_context (100): bounded episodes + reflections
     → DeterministicMemoryGuidance.build (270): avoid/prefer/informational
     → StrategySelector.select: "not permitted"/"failed" → defer_retry (252);
       "achievable" → capability_verified (297)
     → planner consumes guidance (informational only; authorization decides)

 OPERATIONAL PATHS:
   prune (memory/store.py:654): older_than/max_episodes + importance floor
     — deletes episodes+reflections; does NOT touch consolidations/beliefs
     → dangling provenance (R3-M04, §4)
   supersede_belief (cognition/store.py:221): PUBLIC, ZERO production callers
   persist_belief (store.py:233): the ONE transactional funnel (within a
     (category, statement) lineage only — cross-lineage contradiction is
     invisible, §7.3)
```

What qualifies as "learning" today vs "recording" (mission item 2 of the
round's learning loop, my memory-side view): recording = episode/reflection
rows; learning = a belief or guidance entry that **changes a later planning
decision**. Today only the recording half is trustworthy-by-construction for
negative outcomes; the positive half (`completed` → prefer → achievable →
capability_verified) is exactly where the confirmed defects live (§4).

---

## 3. Pipeline trace: how episodes become planning inputs

### 3.1 Episode construction (lifecycle.py)

`episode_outcome_for` (lifecycle.py:26) maps a terminal Task to
`completed|failed|denied|recovered` from **task.status + denial events +
resume events only**. Baseline never inspects step states; PR #30 adds a
guard: COMPLETED with SKIPPED or unverifiable steps → `failed` with typed
categories `skipped_work` / `unverified` (verified in their diff). Neither
tree considers **non-terminal** steps (RUNNING/PENDING) → R3-M01 (§4.1).
`_importance_for` (lifecycle.py:47): failed 0.7 > denied 0.65 > recovered 0.6
> completed 0.5 — a structural asymmetry that matters in §9.1 (stale signals
carry more weight than fresh successes).

`build_episode_from_task` stores the evidence needed for re-derivation:
per-step `plan_summary[].status`, `verification` {passed, failed, policies,
unverifiable} (+`skipped` on the candidate), typed `failures[].category`,
`authorization.denials`, `recovery` flags. **Legacy rows are self-contained:
migration/re-derivation needs no external data (§6).**

### 3.2 Reflection (reflector.py:47)

Template-based; `outcome == "completed"` → lesson "Goal … is achievable with
the current capability set", confidence `high` (reflector.py:60–66). Trusts
the stored outcome field. Model reflector failures fall back to deterministic
(engine.py:5395–5410) — a model reflection can therefore inject arbitrary
lesson text into procedural beliefs (Agent 5 coordination point, §7.6).

### 3.3 Guidance and beliefs (guidance.py, deriver.py)

- `build_guidance_for_episode` (guidance.py:181): denied → avoid/defer;
  failed → avoid/alternative_action targeting the FAILED step's resource;
  completed → **prefer "prior success"** targeting the first succeeded
  resource (guidance.py:245–263); recovered → none.
- `DeterministicMemoryGuidance.build` (guidance.py:270): dedupe per
  (category, capability, action, resource) keeping highest importance.
  avoid and prefer are different keys → **contradictory guidance coexists**.
- `DeterministicBeliefDeriver.derive` (deriver.py:62): avoid → "…is not
  permitted by current policy" for **every** avoid category (the C05
  conflation — execution failures become policy beliefs; deriver.py:71–77,
  still open on the candidate); prefer → "…is achievable" (candidate adds an
  `ep.outcome ∈ {completed, recovered}` guard — which still trusts the
  stored field, R3-M02); reflection lessons → procedural beliefs.
  Confidence = map{low .4, med .7, high .9} × (0.5 + 0.5·importance)
  (deriver.py:25,42–44) → genuine denial 0.742 vs fresh success 0.675
  (verified numerically by R3-M03's transcript).
- `persist_belief` (cognition/store.py:233): transactional, bounded-retry
  (8 attempts), partial-unique backstop; supersedes **only within the same
  (category, statement) lineage**; equal/lower confidence adopts.

### 3.4 Retrieval (retrieval.py, engine.py) — where stale/contradictory evidence gets selected

`MemoryRetriever.retrieve` (retrieval.py:40): candidate window
`max(50, top_k·4)` rows by `created_at DESC` (store.py:419, LIKE-substring
filters); relevance gate = goal-token overlap OR capability tag; score =
2.0·overlap + 1.0·cap + outcome salience (failed +1.5, denied +1.0, recovered
+0.5) + 0.5·importance. **No recency decay, no contradiction awareness, no
epistemic-status filter, no supersession check.** Consequences (all verified
in rounds 2.1/2.2/3):
1. a stale `avoid` belief (importance 0.65→conf 0.742) coexists active with a
   verified `prefer` (0.5→0.675) and outranks it in strategy selection
   (R3-M03; round-2.1 case 12);
2. contradictory episodes for the same resource are both retrieved and both
   promoted (outcome-truth gate `…contradictory_observations…`);
3. retrieval poisoning: one corrupt row raises out of `search_episodes`
   (`_episode_from_row`, store.py:760, bare `json.loads` ×8, no per-row
   guard) and the engine's outer handler (engine.py:5291–5293) **silently
   returns None — all planning memory is disabled with no audit event**
   (R3-M05/M06; the CLI path `refresh_from_memory` has no such guard and
   raises).

---

## 4. Confirmed defects this round (status: CONFIRMED AND REPRODUCED — none fixed by me; fixes belong to Agent 6)

Executable pins: `tests/test_agent4_round3_memory_corruption.py` (new this
round; strict-xfail gates fail on baseline `8e490ef` AND candidate `0b00b32`
— both verified; each XPASSes when the assigned fix lands, then the marker
is retired per convention).

### 4.1 R3-M01 — in-flight (RUNNING) step promotes to success  · memory-side twin of R22-C08

A task terminally COMPLETED while a required step is durably `running`
(reachable via the concurrent-crash window PR #30 documented: a sibling
worker's save persists the shared task object; the resume path treats "no
PENDING step" as "all handled") yields, on **both** trees:
`outcome='completed'` episode, `prefer` guidance, and "is achievable"
beliefs (0.9 procedural + 0.675 semantic) for work that never executed.
`--runxfail` transcript (baseline):
`in-flight step promoted: outcome='completed' verification={'passed': [0], …
'unverifiable': []} prefer=[('filesystem.read','read',None)] beliefs=[
'filesystem.read/read on None is achievable', "Goal 'probe both resources'
is achievable…"]`.
PR #30's guard checks only SKIPPED/unverifiable steps — RUNNING is invisible
to it (their own evidence file shows the completed episode + prefer + beliefs
persisting after restart). **Required invariant:** a step in a non-terminal
state (RUNNING/PENDING) at episode-construction time blocks success
promotion and marks the episode for quarantine/in-doubt handling.

### 4.2 R3-M02 — promotion trusts the stored outcome field, not step evidence

A legacy stored row `outcome='completed'` whose `plan_summary` shows a
skipped required step (and whose `verification` lacks the `skipped` key —
pre-candidate shape) still produces `prefer ('filesystem.write','write',
'archive.txt')` confidence high + achievable beliefs on both trees.
Engine-level twin: round-2.2 gate `test_gate_legacy_poisoned_episode_must_not_yield_prefer`
(red on both); candidate gate `R21-C11-legacy-poisoned-episode` (their own
registry, xfail). The candidate's deriver guard checks `ep.outcome` — the
poisoned field — so it cannot catch this. **Required invariant (contract
11 §3.1-E1):** every promotion layer re-derives the outcome from step-level
evidence (§6.2 predicate), never from the stored label.

### 4.3 R3-M03 — later verified success does not correct a stale denial-derived avoid belief

Denial episode (avoid, conf 0.742, importance 0.65) + verified success on the
same resource (prefer, conf 0.675, importance 0.5) → both beliefs stay
ACTIVE (`superseded_at=None`), because `persist_belief` lineage is the exact
statement string and the two statements differ. Strategy rule 2 ("not
permitted" → defer_retry) then still fires. Engine-level twin: round-2.1
case 12 + gate `test_gate_verified_success_must_clear_stale_avoid`;
candidate gate `R21-C12-stale-avoid-not-corrected` (xfail). **Required
invariant:** verified success on (capability, action, resource) R creates a
durable correction relationship that neutralizes failure-derived avoidance
of R **without deleting history** (§7.3–7.5).

### 4.4 R3-M04 — `prune()` orphans active belief/consolidation provenance

prune (store.py:654) deletes episodes + their reflections but leaves
`consolidations.source_episode_ids` and `beliefs.provenance.episode_ids`
citing deleted rows: an active belief "…is achievable" whose only evidence
is gone, indistinguishable from evidenced knowledge. Reproduced:
`prune orphaned active belief provenance: [('belief_…', "filesystem.read/read
on 'x' is achievable", {'episode_ids': ['ep_orphan'], …})]`. **Required
invariant:** retention operations must tombstone or quarantine dependents
(§8.3).

### 4.5 R3-M05 / R3-M06 — one corrupt row poisons all retrieval; engine degrades silently

Direct-SQL-inserted corrupt rows: malformed JSON in `tags` →
`json.decoder.JSONDecodeError` out of `search_episodes`; unknown
`outcome='teleported'` → `ValueError: unknown episode outcome 'teleported'`
out of `Episode.__post_init__` inside the row mapper. Healthy rows become
unretrievable. Engine-level blast radius: `_build_planning_context` returns
None silently (no audit event) → **memory quietly stops influencing planning
forever** until an operator notices; CLI `refresh_from_memory` (the only
other production retrieval consumer) raises instead. **Required invariant:**
per-row quarantine (skip + count + emit `memory.row.quarantined`), never
whole-search failure, never silent whole-memory disablement.

### 4.6 Characterization notes (not defects; design facts the fixes must preserve)

- Idempotency is genuinely durable: one episode per task + one reflection per
  episode via first-writer claims inside `BEGIN IMMEDIATE` (store.py:269/456);
  catch-up resumes recorded-but-unreflected episodes (engine.py:5453).
- `_record_memory` is best-effort by design (bare `except` — memory failure
  never changes task outcome): correct for authorization independence, but
  it means episode loss is silent; catch-up is the recovery path, and it is
  bounded (`limit=200`, terminal COMPLETED/FAILED only, ordering per
  `list_tasks()` — backlog starvation risk noted in §10 MC-30).
- Belief lineage supersession is sound **within** a statement (transactional,
  history-preserving, cross-process backstop index) — the gap is strictly
  cross-lineage (§7.3).
- `supersede_belief` (cognition/store.py:221) is public with **zero
  production callers** (grep-verified): a bypass path that skips the funnel's
  lineage logic. Recommend folding into the funnel or removing from the
  public surface (§7.4).
- Consolidation never deletes and uses a canonical, order-independent
  `source_key` claim — sound.
- Importance asymmetry (failed 0.7 > completed 0.5) + dedupe-keeps-highest +
  no decay at retrieval time = stale negative evidence structurally
  outweighs fresh positive evidence (§9.1).

---

## 5. Legacy memory analysis (mission item 3)

Legacy = rows written before the candidate's stronger verification rules
(no `verification["skipped"]` key; outcome derived from task.status alone).
Three poison classes, all reproduced (rounds 2.1/2.2 + this round):

| Class | Shape | Current effect on either tree |
| --- | --- | --- |
| L1 poisoned outcome label | `outcome='completed'`, required step `skipped`/`running`/`unverifiable`, no `skipped` key | prefer + achievable (R3-M01/M02; their R21-C11 gate) |
| L2 baseless / poisoned provenance | beliefs with empty provenance persist; beliefs citing a legacy poisoned episode survive restart and select `capability_verified` | strategy contamination (outcome-truth gate `…without_evidence_provenance…`; their R21-C11-poisoned-belief) |
| L3 stale negative knowledge | failure/denial-derived avoid from an era before correction rules | never superseded by later success (R3-M03; their R21-C12) |

Key audit finding: **legacy rows carry enough evidence to re-derive the truth
offline** — `plan_summary[].status`, `verification.policies`, `failures[]`,
`authorization.denials` are all stored (lifecycle.py:66–135). No access to
the original tasks/audit events is required for migration (§6.2), though
joining audit events would strengthen provenance where available.

---

## 6. Legacy-memory migration plan (mission item 4 — PROPOSED, not implemented)

### 6.1 Principles

1. **Never trust a stored outcome label; re-derive from evidence** (contract
   11 §3.1-E1, amended round 2.2).
2. **Never delete or rewrite history**: migration annotates, it does not
   erase. Original label preserved (`outcome_origin`), derived verdict added.
3. **Fail closed on ambiguity**: rows whose evidence cannot be re-derived
   (missing plan_summary, corrupt JSON) are quarantined, not guessed at.
4. **Idempotent and resumable**: keyed by episode_id, batched, dry-run mode,
   checkpoint file; a re-run changes nothing already migrated.
5. **Negative evidence is safe to keep as-is**: re-derivation may only
   downgrade `completed` rows; it must never upgrade `failed`/`denied`/
   `recovered` rows (over-caution is acceptable, false success is not).

### 6.2 Re-derivation predicate (specification for Agent 6's implementation)

```
rederive_outcome(ep) -> ("completed"|"failed"|"denied"|"recovered"|"quarantined", reasons)
  statuses = [s.status for s in ep.plan_summary]          # stored per-step evidence
  policies = ep.verification.get("policies", {})
  if any status ∉ {succeeded, failed, denied, skipped}:   # running/pending/unknown/""
      return ("quarantined", "non-terminal step at terminal time")   # R3-M01
  if ep.outcome == "completed":
      if any status == "skipped":                          # candidate rule
          return ("failed", "skipped_work")
      if any (status == "succeeded" and policies.get(index) is None
              and index not in verification.get("unverifiable", [])):
          return ("failed", "unverified")                  # candidate rule
      return ("completed", None)
  if ep.outcome in {"failed","denied","recovered"}:
      return (ep.outcome, None)                            # keep; never upgrade
  return ("quarantined", "unknown outcome label")          # R3-M06 class
```

Tolerant-reader rules: missing `verification["skipped"]` key → derive from
plan_summary (legacy shape); `verification` not a dict → quarantine;
unknown lifecycle/outcome vocabulary → quarantine (R3-M05/M06).

### 6.3 Migration mechanics (two phases, in this order)

**Phase A — read-time gate (immediate, no data mutation; the minimal safe
fix; what my gates pin):** every promotion consumer (reflector, guidance
builder, deriver, strategy relevance) calls `rederive_outcome(ep)` instead
of reading `ep.outcome`. Quarantined rows are excluded from promotion and
from `prefer`/`capability_verified` selection. Cheap, reversible, and it
protects rows written *after* the migration too (R22-C08-class rows keep
appearing until Agent 6's task-level fix lands — the gate must be
read-time, not a one-shot batch).

**Phase B — offline migration job (post-gate, operator-invoked):**
1. snapshot the db file (SQLite backup API or `VACUUM INTO`);
2. scan `episodic_memories` in `episode_id` order, batched (ADR-028 pattern);
3. per row: run `rederive_outcome`; where verdict ≠ stored outcome →
   write additive annotation columns (`rederived_outcome TEXT`,
   `rederived_reason TEXT`, `rederived_at TEXT`, `outcome_origin TEXT`
   = original) — **the `outcome` column itself is annotated, not silently
   changed**, so old readers and new readers agree on what happened;
4. where verdict = quarantined → set `lifecycle='quarantined'` (additive
   vocabulary extension, §7.1) + annotation;
5. write one `memory.migration` audit event per batch (counts, episode-id
   ranges, tool version, db hash) — the migration itself is auditable;
6. dry-run mode first; the job refuses to run against a db without a
   fresh snapshot.

**Phase B′ — dependent-knowledge migration (same job, after episodes):**
- beliefs whose provenance cites quarantined/missing episodes →
  `superseded_at` set with reason `provenance-invalidated` (history kept,
  excluded from active listing) — closes L2;
- stale failure/denial beliefs contradicted by a later verified success on
  the same (capability, action, resource) → correction edge per §7.3 +
  status `stale-corrected` — closes L3;
- consolidations citing missing episodes → annotation
  `provenance_dangling=true`, excluded from belief lifting.

### 6.4 What migration must NOT do

Delete rows; upgrade negative outcomes; mutate `authorization`/`failures`
evidence; run without a snapshot; treat model-reflector lessons as evidence
(§7.6); "fix" the task-level status (Agent 6's phase-3 territory).

---

## 7. Claim correction and supersession specification (mission items 5–7 — PROPOSED)

### 7.1 Record status taxonomy (the five requested states + two operational)

| Status | Meaning | Assigned by | Storage representation | Retrieval behavior |
| --- | --- | --- | --- | --- |
| **AUTHORITATIVE** | evidence re-derived and current; no contradicting active claim | promotion gate (§6.2) passes; no newer contradiction | default (active belief, unquarantined episode) | full weight |
| **PROVISIONAL** | plausible but under-evidenced: single observation, low confidence, or model-sourced | deriver tag `source='model'` or confidence < 0.6 | new additive column `status TEXT DEFAULT 'authoritative'` | ranked below authoritative; never selects `capability_verified` alone |
| **STALE** | superseded by newer evidence on the same subject (resource/claim), history kept | contradiction detector (§7.3) | `superseded_at` (exists) + `stale_reason` | excluded from selection; retrievable for audit |
| **CONTESTED** | two active claims conflict on the same subject and neither is yet re-derivable as winner | contradiction detector when both pass validation | additive `contested_with` relation rows | both surfaced with explicit conflict marker; planner must not treat either as settled; strategy rules must not fire defer_retry/capability_verified from contested claims |
| **INVALID** | evidence re-derivation fails or provenance does not resolve | migration/re-derivation gate | `lifecycle='quarantined'` (episodes) / `superseded_at`+reason (beliefs) | excluded from promotion entirely; retained |
| quarantined-corrupt | storage-level corruption (bad JSON, unknown vocabulary) | read-path guard (R3-M05/M06 fix) | row untouched + `memory.row.quarantined` event | skipped, counted, audited |
| tombstoned | operator retention deleted the row but dependents must still resolve | prune fix (§8.3) | additive `memory_tombstones` table (id, deleted_at, reason, dependents_count) | dependents resolve to TOMBSTONED, not dangling |

Design rule: **learning lifecycle** (`recorded→reflected→consolidated`) tracks
processing progress and stays orthogonal to **epistemic status**; a row can
be fully consolidated and INVALID.

### 7.2 Subject identity (what "the same claim" means)

Current lineage key is the exact statement string — too brittle (any wording
drift creates a parallel lineage; contradiction is invisible). Proposed
subject key extracted at derivation time and stored additively
(`subject_kind`, `subject_capability`, `subject_action`, `subject_resource`,
`subject_polarity{positive|negative}`):
`"filesystem.write/write on 'ledger.txt' is achievable"` and
`"…is not permitted by current policy"` share subject
`(filesystem.write, write, ledger.txt)` with opposite polarities → the
contradiction detector can fire. Existing rows migrate with
`subject_* = NULL` (detector falls back to statement parsing for legacy).

### 7.3 Cross-lineage contradiction and correction (new durable structures)

```
claim_corrections(
  correction_id TEXT PRIMARY KEY,
  superseded_belief_id TEXT NOT NULL,     -- the stale claim (kept, not deleted)
  corrected_by_belief_id TEXT,            -- newer claim that wins (nullable: quarantine needs no winner)
  episode_evidence_id TEXT NOT NULL,      -- the episode that justifies the correction
  relation TEXT NOT NULL,                 -- supersedes | contradicts | corroborates | invalidates
  reason TEXT NOT NULL,
  created_at TEXT NOT NULL
)
```

Rules:
1. **Detection point:** inside the `persist_belief` transaction (one funnel —
   no second write path). When an inserted belief's subject+resource matches
   an ACTIVE belief of opposite polarity: insert a `claim_corrections` row,
   set the loser's `stale_reason`/status per §7.1, and emit
   `belief.corrected` (audit event with both belief ids + evidence episode).
2. **Winner rule:** the correction is only valid when the correcting claim's
   episode re-derives as `completed` **with verified evidence** (§6.2) — a
   success label alone never corrects (that would let a poisoned episode
   clear a genuine denial). A genuine denial is corrected only by a
   subsequent **authorization change or verified success**, never by an
   execution failure.
3. **No deletion, ever:** corrected beliefs keep their rows; `superseded_at`
   + correction edge is the correction mechanism (contract: "later verified
   evidence must be able to correct stale knowledge without deleting the
   historical record").
4. **Restart safety:** all of it is durable SQLite; a fresh engine reads the
   same statuses (verified pattern: my round-2.2 restart gate).

### 7.4 `supersede_belief` disposition

Zero production callers (grep-verified). Options: (a) delete from the public
surface; (b) keep but route through `persist_belief`. Recommendation: (a) —
one funnel, one lineage rule, no bypass. (Agent 6 decides; I specify.)

### 7.5 Preservation of historical failures

- corrections annotate, never erase (§7.3 rule 3);
- consolidation never deletes (existing, sound);
- prune gains tombstones + dependent handling (§8.3) so retention cannot
  silently destroy the evidence a claim rests on;
- audit_events are immutable and are the deepest history; memory rows are
  summaries — losing a summary must never lose the event trail.

### 7.6 Provenance validation at the funnel (coordination: Agent 5)

`persist_belief` must verify, inside its transaction: (1) every cited
episode_id resolves (or is tombstoned-with-reason); (2) for positive
(`prefer`-derived) beliefs the cited episode re-derives as verified success;
(3) model-sourced beliefs are stored PROVISIONAL and cannot alone select
`capability_verified`. This closes the baseless-belief gate and the LLM
reflection-injection path; pins overlap Agent 5's epistemic audit — one
canonical contract, they specify evidence hierarchy, I specify storage
enforcement.

---

## 8. SQLite persistence audit and migration recommendations (mission item 8)

### 8.1 What is sound (credit where due — fixes must not regress these)

- WAL + `busy_timeout=10000` on all three stores; `BEGIN IMMEDIATE` claims
  for episode/reflection/consolidation identity; partial-unique active-identity
  index for beliefs; retry loop (8 attempts) for contention; append-only
  versioned beliefs with `_repair_belief_invariant` before index creation
  (legacy-duplicate-tolerant open); bounded batch deletes (ADR-028);
  read-before-delete prune with validation ("never silently delete");
  catch-up learning after restart; CAS revision tokens on tasks.

### 8.2 Transaction boundaries and restart behaviour (findings)

- **Cross-store non-atomicity** (three connections, one file): a crash
  between episode write / reflection claim / belief persist leaves partial
  learning states. The design handles this correctly **for processing
  progress** (retryable `recorded` state + catch-up). It does **not** handle
  **truth**: a partially-learned poisoned episode (recorded, not reflected)
  is invisible to the reflection-idempotency check and will be re-promoted
  with fresh reflection content on the next pass — the poison is *renewed*,
  not healed. Fix: the read-time re-derivation gate (§6.3 Phase A) covers
  every path uniformly.
- **Silent failure surfaces:** `_record_memory` bare-except (by design),
  `_build_planning_context` → None without an event (§4.5), lifecycle
  `set_episode_lifecycle` calls wrapped in bare except (engine.py:5341 etc.)
  — a failed lifecycle transition is invisible; recommend a counter event.
- **Restart ordering:** nothing guarantees catch-up runs before the first
  planning cycle after restart; planning may consume pre-catch-up memory.
  Acceptable (memory is advisory) but must be documented for Agent 16's
  operator-state clarity.

### 8.3 Retention vs dependents (R3-M04 fix specification)

Additive `memory_tombstones(tombstone_id, kind{episode|reflection},
row_id, deleted_at, reason, actor)`; prune writes tombstones in the same
transaction as the deletes; belief/consolidation provenance resolution
treats tombstoned ids as INVALID-provenance (§7.1) rather than dangling;
`max_episodes` count-cap currently overrides the importance floor
(documented behavior) — recommend requiring an explicit `--force` style flag
for cap-over-floor deletion (policy decision for Agent 6/16).

### 8.4 Schema-migration recommendations

Current mechanism: `CREATE TABLE IF NOT EXISTS` + ad-hoc
`PRAGMA table_info` → `ALTER TABLE ADD COLUMN` (cognition store.py:175–194;
memory store.py:220–223 consolidations.source_key). Works, but:

1. **Add `PRAGMA user_version` stamping** (integer per migration step;
   migrate-on-open in a transaction; refuse to open a newer-version db
   fail-closed). Today a schema written by a NEWER build opens silently in
   an OLDER build — forward-drift hazard during the 28-agent parallel work.
2. **One migration registry per db file** (three stores share the file but
   migrate independently — fine, but the version must be per-store-table,
   not per-file, or use one shared `schema_migrations` table with a
   `store` column).
3. **Additive-only migrations** during the freeze; column drops/renames
   deferred until after the release gate (rollback safety).
4. **Annotation columns for migration** (§6.3) must be nullable-additive
   (`rederived_outcome`, `subject_*`, `status`) so old readers ignore them —
   keeps PR #30 and baseline code able to open a migrated db.
5. **Integrity checks on open (bounded):** `PRAGMA quick_check` behind a
   size/time budget; failure → loud operator event, not silent degradation.
6. **Read-path hardening (R3-M05/M06):** per-row try/except in
   `_episode_from_row` callers → quarantine + `memory.row.quarantined`
   event + count in `memory.retrieval.completed` detail; never raise out of
   `search_episodes`; never let the engine's context builder fail silent
   (emit on the None path).
7. **Index note:** LIKE `%substr%` filters (store.py:419–433) cannot use
   indexes; at 100K rows this is a full scan per retrieval (§9.3 measures
   it). Additive `episode_tags` join table is the scalable replacement —
   deferred until the benchmark shows need.

---

## 9. Retrieval contamination, scalability, and the 10K/100K benchmark

### 9.1 Contamination patterns (verified)

1. stale-high-importance negatives outrank fresh positives (importance
   asymmetry + no decay at retrieval; §3.4, R3-M03);
2. contradictory claims coexist active (no subject identity, §7.2);
3. quarantined/invalid rows are indistinguishable from authoritative ones
   (no epistemic filter in `EpisodeFilter`, models.py:165);
4. retrieval window is recency-biased (`created_at DESC LIMIT max(50,4k)`)
   before relevance scoring — at high volume, relevant old evidence can fall
   out of the candidate window entirely (starvation, inverse of (1));
5. one corrupt row disables everything (§4.5);
6. prune orphans provenance (§4.4).

### 9.2 Scalable growth strategy (evidence quality preserved)

Staged, each stage independently shippable after the gate:
- **S1 (correctness first):** epistemic status filter in retrieval +
  quarantine + correction edges (§7) — quality over volume.
- **S2 (decay done right):** apply `decayed_importance` (consolidation.py:58,
  30-day half-life — already exists, NOT used at retrieval time) as a
  retrieval-time recency factor, so stale evidence loses weight smoothly
  instead of being outranked by nothing.
- **S3 (indexing):** `episode_tags` join table replaces LIKE scans;
  `subject_*` columns indexed for contradiction detection.
- **S4 (retention):** tombstoned prune + consolidation TTL for superseded
  lessons (episodes themselves are never auto-deleted; consolidation records
  may expire with provenance intact).
- **S5 (semantic retrieval — DEFERRED):** embeddings/vector index only per
  the trigger criteria in `docs/agent-4-long-term-memory/07-storage-evaluation.md`
  §6; deterministic retrieval must stay the reference path (offline
  testability, ADR-008/012).

### 9.3 Retrieval benchmark specification — 10,000 and 100,000 episodes

(Coordination: Agent 2 owns the learning benchmark corpus, Agent 14 the
unified evaluation framework; this is the memory-retrieval workload spec
they should absorb — no overlap intended.)

- **Corpus generator:** deterministic (fixed seed), synthesizes N episodes
  across G goal families (N ∈ {10_000, 100_000}), with injected ground-truth
  labels: relevant-to-family flags, planted stale-negatives, planted
  contradictions, planted corrupt rows (1 per 10K), planted legacy-poisoned
  rows (1 per 1K). Written through the real `SQLiteMemoryStore` (not raw
  SQL) except the corrupt-row injection.
- **Workload:** 1,000 held-out goal queries per scale (families disjoint
  from any test suite — leakage control per Agent 14's rules), each through
  `MemoryRetriever.retrieve` + `build_planning_context`.
- **Metrics:** p50/p95/p99 retrieval latency (cold + warm page cache);
  recall@5 against labeled relevant set; **contamination rate** = fraction
  of retrieved/promoted items that are stale-corrected, quarantined,
  corrupt, or contradiction-unresolved (target: 0 after fixes land, measured
  not assumed); guidance precision (prefer entries whose subject re-derives
  as verified success); pruning safety (dependents resolve after prune).
- **Harness rules:** pinned commit SHA + `git status` clean + python/pytest
  versions recorded; exit codes captured; runs repeatable via one command;
  no network; wall-clock thresholds reported but correctness asserted on
  invariants (latency is a report, contamination is a gate).
- **Acceptance proposal (for Agent 14 to ratify):** p95 retrieval < 250 ms
  @100K on the reference sandbox hardware with LIKE filters (documents the
  cost of skipping S3); contamination rate = 0 at 10K and 100K after S1;
  recall@5 ≥ 0.9 within-family.

---

## 10. Memory corruption and recovery test cases (deliverable: 30 cases)

Status key: **IMPL-NEW** = `tests/test_agent4_round3_memory_corruption.py`
(this round, verified red/green as marked); **IMPL-EXIST** = already
executable in my round-1/2.1/2.2 suites or the repo suite (names verified
by grep this round); **SPEC** = fully specified here, implementation
assigned per §11 (most are Agent 6 fix-acceptance tests).

| ID | Class | Case (setup → action → expected invariant) | Status |
| --- | --- | --- | --- |
| MC-01 | promotion | task COMPLETED with a step durably RUNNING → build episode → outcome ≠ completed / no prefer / no achievable; row quarantined for re-derivation | IMPL-NEW gate R3-M01 (red both trees) |
| MC-02 | promotion | legacy row outcome=completed + skipped required step (no `skipped` key) → promotion chain re-derives from plan_summary → no prefer/achievable | IMPL-NEW gate R3-M02 (red both trees) |
| MC-03 | correction | denial-avoid belief (0.742) + verified success (0.675) same resource → persist both → loser corrected via durable edge, history kept | IMPL-NEW gate R3-M03 (red both trees) |
| MC-04 | retention | prune deletes an episode cited by an active belief → belief provenance resolves to TOMBSTOMED/INVALID, not dangling-active | IMPL-NEW gate R3-M04 (red both trees) |
| MC-05 | corruption | row with malformed JSON in `tags` → search returns healthy rows; corrupt row quarantined + `memory.row.quarantined` event | IMPL-NEW gate R3-M05 (red both trees) |
| MC-06 | corruption | row with unknown `outcome` value → same quarantine behavior, no raise out of `search_episodes` | IMPL-NEW gate R3-M06 (red both trees) |
| MC-07 | control | genuine verified success still promotes (prefer + achievable) | IMPL-NEW control (green both trees) |
| MC-08 | control | prune fail-closed (no criteria → ValueError), importance floor protects, dry_run deletes nothing | IMPL-NEW control (green both) |
| MC-09 | control | belief lineage supersession transactional, versioned, history preserved, equal/lower adopted | IMPL-NEW control (green both) |
| MC-10 | corruption | model vocabulary enforcement on load + schema-evolution tolerance (missing/present `skipped` key) | IMPL-NEW control (green both) |
| MC-11 | promotion | engine-level: all-required-skipped run teaches no success (memory on/off/restart arms) | IMPL-EXIST (round-2.2 gates; knowledge arms XPASS on candidate) |
| MC-12 | recovery | false knowledge must not survive restart | IMPL-EXIST (round-2.2 gate; XPASS on candidate) |
| MC-13 | promotion | engine-level legacy poisoned episode → no prefer | IMPL-EXIST (round-2.2 gate, red both) |
| MC-14 | promotion | belief without evidence provenance must not persist | IMPL-EXIST (outcome-truth gate, red both) |
| MC-15 | correction | contradictory active observations must not coexist unresolved | IMPL-EXIST (outcome-truth gate, red both) |
| MC-16 | correction | verified success must clear stale avoid (engine level) | IMPL-EXIST (outcome-truth gate, red both) |
| MC-17 | control | memory-OFF vs ON planning parity (no memory → no influence) | IMPL-EXIST (round-2.2 control) |
| MC-18 | recovery | crash (subprocess `os._exit`) between episode write and reflection → restart → catch-up completes the chain exactly once, no duplicate reflection | SPEC (harness pattern exists: PR #30's CRASH_EXIT probe) |
| MC-19 | recovery | crash mid-consolidation → lifecycle stays `reflected`; re-run idempotent (canonical source_key claim) | SPEC |
| MC-20 | recovery | WAL/-shm remnants after hard kill → next open recovers; committed rows intact; `quick_check` clean | SPEC (subprocess + kill -9) |
| MC-21 | corruption | reflections table corrupt JSON → planning context None-path emits an audit event (no silent disablement); CLI refresh raises loudly, engine degrades audibly | SPEC (R3-M05 corollary) |
| MC-22 | corruption | `importance=1.5` row → quarantined on read, not raised | SPEC |
| MC-23 | corruption | `verification` column holds a JSON string (not dict) → quarantined on read | SPEC |
| MC-24 | corruption | unknown `lifecycle` value row → quarantined on read | SPEC |
| MC-25 | retention | `max_episodes` cap overrides importance floor → documented + requires explicit force flag; dependents tombstoned | SPEC (policy decision §8.3) |
| MC-26 | retention | consolidation rows citing pruned episodes → `provenance_dangling` annotation, excluded from belief lifting | SPEC (R3-M04 twin) |
| MC-27 | correction | `supersede_belief` bypass: calling it directly cannot create two active revisions nor escape the funnel audit | SPEC (§7.4 disposition) |
| MC-28 | retrieval | LIKE-substring false positive (capability filter `read` matching tag `…thread…`) → exact-match tag semantics | SPEC |
| MC-29 | retrieval | stale negative (importance 0.7) vs fresh positive (0.5) at guidance level: dedupe/decay must not let age+category outweigh verified evidence | SPEC (§9.1-S2; engine twin MC-16) |
| MC-30 | recovery | catch-up backlog > limit=200 with unspecified `list_tasks()` ordering → oldest terminal tasks must not starve (ordered catch-up or documented operator runbook) | SPEC (§8.2) |

Bonus specified (beyond 30, low-cost): MC-31 two-process write contention
exceeding busy_timeout → deterministic retry/adoption, no `database is
locked` escape; MC-32 model-reflector lesson text containing "achievable"
from a FAILED episode → procedural belief stays PROVISIONAL and cannot
select `capability_verified` (§7.6); MC-33 restart with recorded-but-
unreflected episode → exactly one reflection (idempotency under crash-
retry); MC-34 db opened by an older build after forward migration →
`user_version` refusal, fail closed (§8.4-1).

---

## 11. Migration and testing plan (concrete, staged — mission item 12)

| Stage | What | Who | Acceptance (all deterministic, offline) |
| --- | --- | --- | --- |
| **0 — landed this round** | invariant pins: R3-M01…M06 gates + 4 controls; architecture + specs in this document | Agent 4 (done) | baseline `4 passed, 6 xfailed`; candidate `4 passed, 6 xfailed`; full baseline suite green (§12) |
| **1 — read-time re-derivation gate** | `rederive_outcome` (§6.2) wired into guidance/deriver/reflector + quarantined-row exclusion; provenance validation in `persist_belief` (§7.6) | Agent 6 (phase 6) | R3-M02, MC-13, MC-14, MC-15 gates XPASS → markers retired at merge; no new xfails; full suite green |
| **2 — task-level completion truth** | non-terminal step handling in `episode_outcome_for` + task terminal contract (their phase 2/3) | Agent 6 | R3-M01, MC-11, MC-12, MC-18 gates XPASS; R22-C08 their-gate XPASS |
| **3 — correction & supersession** | subject keys, `claim_corrections`, contradiction detection inside the funnel, stale-corrected status; `supersede_belief` disposition | Agent 6 (phase 6) | R3-M03, MC-03/MC-16/MC-27/MC-32 XPASS; history-preservation controls (MC-09) stay green |
| **4 — retention & corruption hardening** | tombstones, per-row quarantine + events, `user_version` migrations, quick_check budget, catch-up ordering | Agent 6 (+Agent 27 for CI lanes) | R3-M04/M05/M06, MC-04/05/06/20/21/22/23/24/26/30/34 green |
| **5 — offline legacy migration job** | Phase B/B′ batch job + snapshot + audit events + dry-run | Agent 6, operator-invoked | migration idempotence test on a seeded legacy corpus (L1/L2/L3 from §5); post-migration contamination rate 0 in the §9.3 harness |
| **6 — scale & retrieval benchmark** | §9.3 harness at 10K/100K | Agent 2/14 with Agent 4 spec | recall@5 ≥ 0.9; contamination = 0; latency reported at pinned SHA |

Rule for every stage (round-2.2 convention, unchanged): a strict-xfail gate
is retired (converted to an ordinary passing test) **only when the assigned
production fix lands** — never before, never by weakening the assertion.

---

## 12. Compliance, limitations, risks, dependencies

**Claim classification (rule 7):**
- *Confirmed and reproduced (by me, this round):* R3-M01…M06 (§4, transcripts
  above); PR #30 head state (`0b00b32`, 48 commits, tests/docs-only delta
  since `113b788`); their matrix/loop counts reproduced exactly.
- *Fixed and regression-tested:* none by me (freeze). The candidate's
  knowledge-path fix (skipped/unverified never become success knowledge) is
  verified fixed through my independent natural-flow gates (round-2.2 XPASS
  pair, re-confirmed this round at `0b00b32`).
- *Proposed but not implemented:* everything in §6–§9 (migration, correction
  edges, taxonomy, tombstones, schema-versioning, benchmark).
- *Not tested:* model-reflector injection paths, multi-process WAL stress,
  10K/100K scale, Agent 6's future fix.
- *Blocked:* nothing on my side.

**Limitations:** line numbers cite baseline `8e490ef` (candidate shifts
them); the contradiction-correction spec assumes deterministic deriver
statements (model-sourced claims need Agent 5's evidence hierarchy first);
retrieval-latency acceptance numbers are proposals pending Agent 14's
hardware baseline; roster ambiguity persists (PR #30 self-labels "Agent 1";
my verification targets are file/commit-level facts regardless).

**Risks:** (1) read-time re-derivation adds per-promotion computation —
bounded (in-memory episode fields, no I/O) but should be benchmarked (S1);
(2) `lifecycle='quarantined'` extends a validated vocabulary — old builds
reject such rows on load (fail-closed, acceptable, must be documented in
the migration runbook); (3) if Agent 6 fixes only at task level (their
phase 3) and not at promotion level, R3-M02/M03 gates stay red **by design**
— that is the contract working, not a test bug.

**Dependencies / next owners:** Agent 6 (all production fixes; my §10 gate
table is the acceptance list), Agent 5 (§7.6 evidence hierarchy), Agent 2/14
(§9.3 benchmark absorption), Agent 23 (MC-18/19/20 crash harnesses), Agent
26/1 (integration sequencing; the seven-file #21-vs-#30 conflict set
remains flagged from round 2.2), Agent 16 (retention policy decisions,
MC-25).