# Arion — Central Integration and Validation Report

**Date:** 2026-12-04 · **Round:** Coordinated integration-review phase
**Author:** Agent 6/7 branch (`arena/37d122c8-arion`) — integration reviewer
**Instruction compliance:** No branches merged. No new autonomous subsystems.
No new ADR numbers assigned (see §4.1 collision). No other agent's subsystem
rewritten (false-success fix is a minimal knowledge-layer patch under the
special-priority mandate, §6). All findings preserved; no tests deleted.

> **Optimize for reliability, measurable capability, and architectural
> coherence — not feature count.**

---

## 0. Provenance (required review)

| Item | Value |
|---|---|
| **Baseline commit (this branch)** | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (merge of PR #15, `main` HEAD) |
| **Branch** | `arena/37d122c8-arion` (branched from `8e490ef`, `active`) |
| **Latest commit containing work** | `8e490ef` + uncommitted working-tree changes (no new commits; files saved automatically). `git rev-parse HEAD` = `8e490ef`. |
| **Pushed?** | **No.** Branch is local-only; `git ls-remote origin` shows no `arena/37d122c8-arion` ref. `git status -sb` = `## arena/37d122c8-arion` (no upstream). |
| **PR exists?** | **No.** `gh pr list --head arena/37d122c8-arion` returns empty. |
| **Dependencies on other agents** | **None.** Built solely on baseline `8e490ef` (`main`). No imports, no file reads, no interface assumptions from PR #29/#28/#25. Verified by `grep` (no `arion.resource` / `self-improvement` references in `arion/initiative/` or `arion/identity/`). |
| **Other open PRs reviewed (read-only)** | #29 Agent-11 resource governor (`arena/9ec54f5d-arion`, head `7c68303`, 25 files, +6260/−0); #28 Agent 9 self-improvement design (`arena/39a8d010-arion`, head `89bfecf`, 9 files, +2512/−0, docs-only); #25 F05/F06/F10 remediation (`arena/8f47cc1a-arion`, head `7c3bce9`, 39 files, +7308/−50). None merged, none checked out (read via `gh api` only). |
| **GitHub Actions / CI** | **None.** `gh pr checks 29/28/25` → "no checks reported". `gh api …/actions/workflows` → empty. All test evidence below is **local only** (Python 3.11, Linux sandbox). |

**Exact test commands (local):**
```bash
python3 -m pytest tests/test_false_success_regression.py -q
python3 -m pytest tests/test_authz.py tests/test_approval.py tests/test_approval_api.py tests/test_approval_queue.py tests/test_write_authorization.py tests/test_append_authorization.py tests/test_capability_boundary_transit.py -q
python3 -m pytest  # full suite
```
**Results:** false-success suite **6 passed**; authz/approval subset **passed**;
full suite **2181 passed, 2 skipped, 0 failed** (185 s). Baseline before this
round was 2175 passed; +6 = false-success regression tests. No pre-existing
test modified or deleted.

---

## 1. What should be retained

### 1.1 This branch (Agent 6/7) — retain as implemented

- **`arion/initiative/` (actual implementation, 133 tests).** Parent-goal
  rule, fingerprint dedup, deterministic ranking with explainable breakdown,
  L0–L3 autonomy with L4 disabled, bounded sessions. Coordination-only;
  authorization untouched. CLI wired and smoke-tested end-to-end
  (`run → propose → rank → promote`).
- **`arion/identity/` (actual implementation).** Manifest + hash chain +
  migrator + backup manager. No self-replication; restores preserve
  `instance_id`. CLI wired (`show/verify/boot/backup`).
- **False-success regression** (`tests/test_false_success_regression.py`,
  6 tests) + minimal knowledge-layer fix (§6). Permanent, end-to-end,
  offline. Retain unconditionally — it is the only suite that proves
  skipped/denied/failed/unverified cannot become reliable knowledge.
- **Additive event kinds** (`initiative.*`, `identity.*` in `EVENT_KINDS`).
  No existing kinds changed; contract tests still pass.
- **Specs** (`docs/agent6-*.md`, `docs/agent7-*.md`). Preserve as findings
  even if ADR numbers change (§4.1).

### 1.2 Baseline (`main` @ `8e490ef`) — retain unchanged

- Authorization spine (ADR-009/061/062): `PermissionPolicy` as sole
  authority, fail-closed boundaries, registry-authoritative verification
  (ADR-060), approval queue + fencing (ADR-018/019/038/044), mutation
  locks + FIFO (ADR-021/023), scheduler leases (ADR-026), goal/task CAS
  (ADR-040/054/056). All verified green in the full suite.
- Memory/cognition informational-only rule (ADR-012/013/014). The
  false-success fix *strengthens* it; it does not weaken it.
- `test_step_skipped_within_goal_plan` semantics (skipped = handled for
  coordination). Preserved deliberately — see §2.1.

### 1.3 Other agents — retain with conditions

- **PR #29 (Agent-11 resource governor): retain the library, not the
  integration.** `arion/resource/` is pure logic (zero I/O), 130 tests,
  governor overhead measured (~0.1 ms/admission). Retain as a *tested
  reference implementation* pending §7 sequencing. Do not integrate until
  ranking/budget interfaces are standardized (§5) and ADR renumbered (§4.1).
- **PR #28 (Agent 9 self-improvement): retain as design, not code.**
  9 markdown files, 2512 lines, zero source changes. Retain the pipeline
  + evaluation framework + rollback policy as *proposed architecture* for
  central review. Nothing to integrate until SI-0 (measurement foundation)
  is approved. Its T0 frozen-registry invariant is valuable and should be
  adopted centrally.
- **PR #25 (F05/F06/F10): retain the findings, hold the merge.**
  39 files, extensive adversarial tests, but **local-only evidence, no CI,
  9/12 issue-18 repros still reproduce** (per PR body). Retain the audit
  reports + regression tests as evidence; do not merge until independent
  CI reproduces the 2204-test claim and the 9 open repros are triaged.

---

## 2. What should be redesigned

### 2.1 Skipped-as-handled goal completion (progress semantics)

`DeterministicProgressEvaluator` Rule 8 treats `succeeded ∪ skipped` as
handled, so an all-skipped goal evaluates to `complete` with progress 1.0
(reproduced independently: 0 succeeded steps → `next_action=complete`).
Existing test `test_step_skipped_within_goal_plan` *requires* this.

**Redesign (not in this round):** distinguish *coordination completion*
("we decided not to do this work") from *achievement* ("we did this
work"). Options: (a) require `succeeded > 0` for `complete`, with
all-skipped → `paused` + human review; (b) keep `complete` but report
progress as `succeeded/plan_steps` (0.0 for all-skipped) with an explicit
`all_skipped` evidence flag. Either breaks the existing test and needs a
central ADR + test migration. **This round preserves the semantics** and
fixes only the knowledge layer (§6), so no existing test breaks.

### 2.2 Failed-episode belief conflation

`DeterministicBeliefDeriver` maps *every* `avoid` guidance to
"is not permitted by current policy" — including execution failures
(file-not-found becomes a policy belief). Reproduced: failed read of
`nonexistent.txt` → belief "is not permitted by current policy".
**Redesign:** split `avoid` into `avoid_denied` ("not permitted") vs
`avoid_failed` ("fails with category X"). Needs guidance schema change;
deferred to central design.

### 2.3 Dual ranking/budget systems (initiative vs resource governor)

Both rank work by value/cost and enforce budgets (§4.2). **Redesign:**
one `Ranking` interface (score + breakdown + reason codes) consumed by
both; one budget ledger with dimensions for tasks/mutations *and*
tokens/USD/CPU/storage. Initiative budgets (tasks/minutes/mutations/
cost/risk) and governor budgets (tokens/calls/USD/CPU/storage/network)
must compose (both must allow) rather than compete.

### 2.4 Schema migration coordination

This branch adds `Migrator` + `schema_migrations`; baseline uses
`CREATE TABLE IF NOT EXISTS` + ad-hoc repairs. PR #25 touches
`arion/state/store.py` durability. **Redesign:** central migration
registry owning *all* table creation (state + memory + cognition +
initiative + identity), with PR #25's SQLite durability contract
(`synchronous=FULL` read-back) as the baseline.

### 2.5 ADR numbering (see §4.1)

All four ADR-064s must be renumbered by the central registry. This
branch's `ADR-064/065` files should be treated as *provisional* and
renamed on merge; content is unaffected.

---

## 3. What should not be integrated

| Item | Reason |
|---|---|
| **Any ADR-064 as-numbered** | Four-way collision (§4.1). Merging any one blocks the others. Wait for central registry. |
| **Agent 9 code** | None exists (design-only). Do not scaffold `arion/self_improvement/` until SI-0 approved. |
| **Agent-11 engine/CLI wiring** | Explicitly deferred by PR #29 (D11). Integrating now would couple an unstandardized governor to the engine before §5 interfaces exist. |
| **PR #25 merge** | Local-only evidence, no CI, 9 open repros. Hold until CI reproduces claims. |
| **L4 autonomy (any agent)** | This branch disables L4 in code; Agent 9 caps at L4-docs-only; Agent-11 degrades to PAUSED, never self-approves. No L4 implementation without a new ADR + human re-authorization. |
| **Self-replication / self-merge** | No agent proposes it; Agent 9 explicitly forbids it (pipeline holds no push identity). Do not add. |
| **New autonomous subsystems** | Per central instruction. This round adds only a test + report + minimal knowledge fix. |
| **Progress-semantics change** | Would break `test_step_skipped_within_goal_plan`. Redesign centrally (§2.1), do not patch unilaterally. |

---

## 4. Which components overlap

### 4.1 ADR number collision (blocking)

| File | Branch | Content |
|---|---|---|
| `docs/adr/ADR-064-autonomous-initiative.md` | `arena/37d122c8-arion` (this branch) | Initiative (Agent 6) |
| `docs/adr/ADR-065-persistent-identity-continuity.md` | this branch | Identity (Agent 7) |
| `docs/adr/ADR-064-resource-governor-budgeting.md` | PR #29 Agent-11 | Resource governor |
| `docs/adr/ADR-064-safe-self-improvement-boundary.md` | PR #28 Agent 9 | Self-improvement |
| `docs/adr/ADR-064-in-doubt-mutation-fencing.md` | PR #25 | Mutation fencing (F10) |

**Four different ADR-064s + one ADR-065.** Git cannot merge them without
renaming. Central registry must assign unique numbers; this report
deliberately assigns none.

### 4.2 Component overlap matrix

| Component | Baseline (`main`) | This branch (6/7) | PR #29 (Agent-11) | PR #28 (Agent 9) | PR #25 (F05/F06/F10) |
|---|---|---|---|---|---|
| **Planners** | `DeterministicPlanner`, `RealModelPlanner`, `ModelRouter` | Reuses (no new planner) | `model_policy.py` adaptive routing (LOCAL/SMALL/MEDIUM/LARGE tiers) — **overlaps router** | Proposes code-change planners (design only) | Touches `engine.py` planning path |
| **Schedulers** | `StepScheduler`, `SchedulerWork` (ADR-024/025/026), weights/reservations/ceilings | `AutonomousSessionScheduler` (above execution) | `scheduling.py` value/cost ranking + aging — **overlaps initiative ranking** | Pipeline scheduler (design) | Touches `scheduler_restart` tests |
| **Memory** | `MemoryStore`, `CognitiveStore`, beliefs, guidance | Reuses; fixes reflector/guidance (§6) | `cache.py` planning cache (88% hit claim) — **overlaps retrieval** | Evaluation memory (design) | Touches checkpoint retention |
| **Resource managers** | Mutation locks, `ResourcePolicy`, `resource_set` | `SessionBudget` + risk ceilings | `budget.py` ledgers (tokens/USD/CPU/…) — **overlaps session budget** | Budgeted experiments (design) | Touches write/append temp safety |
| **Policy engines** | `PermissionPolicy` (sole authz) | `AutonomyPolicy` (coordination) | `ResourceGovernor.admit()` (spending gate) | Approval/rollback policy (design) | Touches approval expiry docs |
| **Persistent stores** | `SQLiteStorage`, `MemoryStore`, `CognitiveStore` | `InitiativeStore`, `IdentityStore` (same DB file) | Pure logic, **no store** (no overlap) | No store (docs) | Touches `store.py` durability |

**Key conflicts:**
- **Ranking:** `TaskRankingModel` (U/Ur/C/R/Cost + aging/repetition) vs
  `scheduling.py` value/cost + starvation aging. Same problem, two
  formulas, two breakdown formats.
- **Budgets:** `SessionBudget` (tasks/minutes/mutations/cost/risk) vs
  `BudgetLedger` (tokens/calls/USD/CPU/storage/network). Different
  dimensions, different refusal semantics (skip vs typed refusal).
- **Model routing:** `ModelRouter` (planner selection) vs `model_policy`
  (difficulty-banded tiers + pressure demotion). Both choose models.
- **Caching:** `MemoryRetriever` (relevance-gated) vs planning cache
  (fingerprint hits skip planning call). Cache must never skip
  validation/authz (PR #29 claims it doesn't; unverified here).

---

## 5. Which interfaces must be standardized

1. **Ranking interface:** `score(candidate) → (score, breakdown, reason)`.
   One breakdown schema (per-term contributions + weights + age/failures)
   shared by initiative and governor. Deterministic, offline, tested.
2. **Budget interface:** `reserve → commit(actual) → release` with typed
   refusal. Dimensions must include *both* initiative (tasks/mutations)
   and governor (tokens/USD/CPU/storage/network). Admission = AND of all
   budgets (never OR).
3. **Admission vs authorization:** `PermissionPolicy.decide()` is the
   *only* authorization authority. `AutonomyPolicy`, `ResourceGovernor`,
   and any future self-improvement gate are *coordination* (may refuse,
   never allow). Document in one place; enforce by test (guidance-
   authority pattern).
4. **Model routing:** one `ModelRouter` seam. Governor tiers must be
   *inputs* to the router, not a parallel router.
5. **Migration registry:** one owner for all `CREATE TABLE` + version
   ledger. Initiative/identity tables migrate through it; PR #25
   durability contract is the baseline.
6. **Event vocabulary:** `EVENT_KINDS` is closed. New kinds (initiative,
   identity, budget, self-improvement) must be added centrally with
   contract tests, never by branch-local edit alone.
7. **Autonomy levels:** L0–L4 vocabulary is now used by three agents
   (initiative, governor degradation, self-improvement trust levels).
   One central definition; L4 remains disabled everywhere without a new ADR.
8. **False-success invariants (§6):** reflector/guidance/belief contracts
   ("executed ≠ achieved", "skipped ≠ succeeded") must be standardized
   as the knowledge-layer interface for all future learners (including
   Agent-11 budgeted learning and Agent-9 evaluation).

---

## 6. Which tests provide independent evidence

### 6.1 False-success regression (this round, special priority)

**Question:** Can Arion incorrectly believe it completed a task, retain
that belief, and make future decisions based on it?

**Independent reproduction (this round, before fix):**
- All-skipped task → `COMPLETED`, episode `completed`, reflection
  "All planned steps succeeded…", guidance `prefer`, beliefs
  "is achievable" (0.675/0.9). **False.**
- Unverifiable succeeded step (`verification.unverifiable=[0]`) →
  `completed`, `prefer`, "is achievable". **False** (ADR-060 D9).
- Denied → `denied`/`avoid`/"not permitted". **Safe.**
- Failed → `failed`/`avoid`/honest failure. **Safe.**
- All-skipped goal → `next_action=complete`, progress 1.0 (0 succeeded).
  Coordination semantics (preserved); knowledge must not learn success.

**Permanent regression:** `tests/test_false_success_regression.py` (6 tests,
end-to-end engine → memory → reflection → guidance → beliefs):
skipped, partially-skipped, denied, failed, unverified, verified-control.
Before fix: 3 failed / 3 passed. After fix: **6 passed**.

**Minimal fix (knowledge layer only, no subsystem rewrite):**
- `arion/memory/reflector.py`: completed with skipped/unverifiable/zero-
  passed → honest "outcome uncertain" lesson, low/medium confidence.
- `arion/memory/guidance.py`: completed with zero verified steps or any
  unverifiable → return `None` (no `prefer`).
- Task/goal completion semantics, `episode_outcome_for`, and progress
  evaluator **unchanged** (existing tests preserved).

**Evidence commands:**
```bash
python3 -m pytest tests/test_false_success_regression.py -q  # 6 passed
python3 -m pytest tests/test_memory_reflection.py tests/test_learning.py tests/test_learning_authority.py tests/test_guidance_authority.py tests/test_step_skipped.py tests/test_replanning.py tests/test_progress_evaluator.py -q  # all passed
```

### 6.2 Authorization/approval boundary verification

- `grep` of `arion/initiative/` + `arion/identity/`: no `allowed_scopes`
  mutation, no `REQUIRE_APPROVAL` bypass, no boundary creation. Initiative
  promotion is gated by risk ceilings; execution still calls
  `engine.run_goal` → live `PermissionPolicy` + approval + lock.
- Authz/approval subset (7 files) **passed**; full suite **2181 passed**.
- Agent-11 (PR #29) claims "never authorizes, never executes" and "cache
  hit skips planning call, never validation/authz" — **unverified here**
  (branch not checked out). Must be verified by central CI before merge.
- Agent 9 (PR #28) claims T0 frozen registry + "agents can never approve"
  — **design-only, unverified by code** (no code to test).

### 6.3 Other independent evidence

| Claim | Evidence | Status |
|---|---|---|
| This branch: 2181 passed | Local `python3 -m pytest` (185 s) | ✅ Reproduced |
| PR #29: 2180 collected, exit 0 | PR body only, local, no CI | ⚠️ Unverified (not reproduced) |
| PR #28: 2055 collected, exit 0 | PR body only, docs-only diff | ⚠️ Unverified (trivially true: no code changed) |
| PR #25: 2204 passed | PR body only, local, no CI, 9 repros open | ⚠️ Unverified (not reproduced) |
| Baseline: 2042 passed | `docs/architecture.md` + local full suite | ✅ Reproduced (superset) |

---

## 7. Proposed integration sequence

**Do not merge in parallel. Sequence by risk (lowest first):**

1. **Central ADR registry (blocking).** Assign unique numbers to all
   ADR-064s + ADR-065. Rename files on each branch. No merges until done.
2. **False-success fix (this branch).** Merge `reflector.py` +
   `guidance.py` + `test_false_success_regression.py` first — smallest,
   highest-value, no interface changes. Independent of ADR numbers
   (no ADR file needed for the fix; reference this report).
3. **This branch initiative/identity (Agent 6/7).** Merge after (1).
   Interfaces are additive (new packages, new CLI, new events). No
   baseline files changed except `cli.py`/`events.py` (append-only).
4. **PR #25 F05/F06/F10 (security).** Merge after (1), *only* after CI
   reproduces the 2204-test claim and triages the 9 open repros. Security
   fixes outrank features, but unverified security fixes are not fixes.
5. **PR #29 resource governor.** Merge after (1) + §5 standardization
   (ranking/budget/router interfaces). Library first; engine wiring as a
   separate reviewed milestone (per PR #29 D11).
6. **PR #28 self-improvement.** No merge (design-only). Adopt T0 frozen
   registry + evaluation framework as central policy; revisit SI-0 only
   after (1)–(5) are stable.

**At each step:** full suite must stay green; no existing test deleted;
new interfaces need contract tests before wiring.

---

## 8. Remaining safety blockers

| # | Blocker | Severity | Owner |
|---|---|---|---|
| B1 | **ADR collision (4× ADR-064).** Cannot merge any branch safely. | 🔴 Blocking | Central registry |
| B2 | **No CI.** All PR evidence is local-only; PR #25/#29 claims unverified. | 🔴 Blocking for #25/#29 | Central (add Linux/Python 3.11 lane; PR #27 proposes one — review it) |
| B3 | **Skipped-as-handled goal completion** (§2.1). All-skipped goal → `complete`, progress 1.0. Knowledge fixed; coordination semantics still conflate "decided not to do" with "done". | 🟡 High (redesign needed) | Central ADR |
| B4 | **Failed→"not permitted" belief conflation** (§2.2). Execution failures become policy beliefs. | 🟡 Medium | Central design |
| B5 | **Dual ranking/budget/router interfaces** (§4.2). Two formulas, two ledgers, two routers. | 🟡 Medium (blocks #29 wiring) | Central (§5) |
| B6 | **PR #25: 9/12 issue-18 repros still reproduce.** Security posture unknown until triaged. | 🔴 Blocking for #25 | PR #25 owner + central review |
| B7 | **Hash chain without external anchor.** Detects accidental corruption, not deliberate tampering. | 🟢 Low (documented limitation) | Future work |
| B8 | **First-boot trust.** Fresh DB has no anchor; operator must back up immediately. | 🟢 Low (documented) | Operator runbook |

**No blocker prevents retaining this branch's work** (B1 blocks *merging*,
not *retaining*). B3/B4 are known limitations with regression tests
pinning the safe behavior (knowledge layer) and documenting the unsafe
coordination semantics for central redesign.

---

## Appendix A. Incomplete work and unverified claims (this branch)

- **Initiative daemon:** sessions are CLI-invoked; no background trigger
  (deliberate, per ADR-016 §6). Unverified: session behavior under
  long-running daemon (no daemon exists to test).
- **Model-proposal generation:** `origin=model_proposal` is validated but
  no model generator is wired (deterministic only). Unverified: model
  proposals passing validation.
- **Per-goal initiative weights:** not integrated with ADR-027 weights.
  Unverified: weight interaction.
- **Identity external anchor:** hash chain is self-contained; no
  operator-held anchor. Unverified: tamper-evidence against file-write
  attacker (documented limitation, not claimed).
- **Backup encryption:** operator-owned; Arion records hashes only.
  Unverified: backup confidentiality in deployment.
- **False-success progress:** all-skipped goal still `complete`/1.0
  (coordination). Knowledge is fixed; progress semantics deferred (§2.1).
  Unverified: whether operators find 1.0 progress for all-skipped
  confusing (no user study).

## Appendix B. Files changed in this round

- `tests/test_false_success_regression.py` (new, 6 tests)
- `arion/memory/reflector.py` (false-success guard, completed branch)
- `arion/memory/guidance.py` (false-success guard, completed branch)
- `docs/central-integration-validation-report.md` (this report, no ADR number)
- Prior Agent 6/7 files preserved unchanged (initiative, identity,
  specs, ADRs, CLI, events, README).

No branches merged. No new ADR numbers. No new subsystems.

---

# Round 2.1 — Canonical Outcome Truth (addendum)

**Baseline:** `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (unchanged)
**Branch:** `arena/37d122c8-arion` · **Freeze honoured:** no production code, no merges, no new ADR numbers, no new subsystems.
**Canonical contract:** `docs/round2-1-canonical-outcome-truth.md`
**Evidence:** `tests/test_canonical_outcome_round2_1.py` — 16 tests, 11 pass, 5 `xfail(strict=True)`

## R2.1.1 What round 2.1 adds to the answer

Round 1 closed the *knowledge* path (episode → guidance → belief). Round 2.1
re-ran the whole question through the real engine with a wider case set and
found the remaining holes are **upstream of memory**, in the outcome
classifier itself:

1. An all-skipped **goal** is scored `complete` at progress `1.0` (defect, B3).
2. An **HTTP 404** with a well-shaped body is scored `SUCCEEDED` (defect, new B9).
3. `PlanStep` has **no required/optional vocabulary** (defect, new B10) — the
   root cause of (1).
4. **Beliefs are not reconciled**: contradictory beliefs coexist, and a later
   validated success does not retire an earlier failure (defect, new B11).

Everything else held: denied, failed, interrupted, in-doubt, unverifiable, and
old-format all-skipped cases are all correct, in both memory modes, across
restart, and in subsequent planning.

## R2.1.2 Cross-branch audit (round 2.1, read-only)

The central question is being answered **independently five times over**, and
two branches have already patched the same two files.

| Branch | Ships | Touches `arion/` prod code? | Own false-success suite | Verdict |
|---|---|---|---|---|
| `arena/37d122c8-arion` (this) | guards + contract + 2 suites | **Yes** — `reflector.py`, `guidance.py` | `test_false_success_regression.py` (6, all pass) + `test_canonical_outcome_round2_1.py` (16, 5 pinned) | **Retain** — strongest guard (covers unverifiable, not just all-skipped) |
| `arena/9ec54f5d-arion` (PR #29) | resource governor + guards | **Yes** — same two files, different implementation | `test_false_success_regression.py` (9 tests) — **same filename, different content** | Retain the `arion/resource/` library; **discard its memory guards in favour of this branch's** (its guard misses ADR-060 D9 unverifiable steps) |
| `arena/6e25153b-arion` (Agent 12) | `arion/collaboration/` (8 modules, unwired) | Yes — new package only | `test_false_success_memory_reliability_e2e.py` (7 xfail) | Do not integrate yet (unwired, no engine/bootstrap hook) |
| `arena/774aeba4-arion` (Agent 4) | long-term-memory design docs | **No** | `test_agent4_false_success_memory_regression.py` (5 xfail) | Retain docs + test; no code to conflict |
| `arena/39a8d010-arion` (PR #28) | self-improvement design docs | **No** | `test_false_success_memory_e2e.py` (9 xfail) | Retain as design-only |
| `arena/b359d664-arion` (Agent 3) | research docs + reproduction scripts | **No** | evidence scripts (`docs/research/agent3-integration-evidence/`) | Retain as corroborating evidence |
| `arena/b976ac2b-arion` (Agent 10) | schemas + design docs | **No** | — | Design-only |
| `arena/8f47cc1a-arion` (PR #25) / `arena/851b650e-arion` (PR #27) | in-doubt fencing | Yes — `engine.py`, `state/` | — | **Near-duplicate pair** (see below) |

**Hard conflict found this round:** PR #29 and this branch both create
`tests/test_false_success_regression.py` **with different contents**, and both
independently patch `arion/memory/reflector.py` + `arion/memory/guidance.py`.
Whichever merges second will silently overwrite the other's guard. Resolution
is a central decision: adopt **one** implementation (recommend this branch's —
it guards `verification.unverifiable`, PR #29's guards only `all-skipped`),
and take PR #29 for `arion/resource/` alone.

**Second duplicate pair:** PR #25 (`7c3bce90`) and PR #27 (`563f7f4d`) carry a
**byte-identical** `arion/orchestration/engine.py` patch (md5 `459d2d32`); #27
adds `.gitignore` + `requirements-dev.lock` and drops 2 test files. They are one
change submitted twice. Keep one.

**PR #29 is still unwired:** `arion/resource/` is not referenced from
`bootstrap.py` or `engine.py`. It is a tested library, not an integrated
governor — treat its ADR-064 D11 "integration plan" as proposed, not done.

## R2.1.3 Updated blockers

| # | Blocker | Severity | Status |
|---|---|---|---|
| B1 | 4× ADR-064 collision (resource-governor, safe-self-improvement, in-doubt-mutation ×2) | 🔴 Blocking any merge | Unchanged; round 2.1 adds **no** fifth claim |
| B2 | No CI lane; all evidence local | 🔴 Blocking for #25/#29 | Unchanged |
| B3 | All-skipped goal → `complete`/1.0 | 🟡 High | **Now pinned** by `test_case01_all_skipped_goal_must_not_complete` (strict xfail) |
| B4 | Failed→"not permitted" belief conflation | 🟡 Medium | Unchanged |
| B5 | Dual ranking/budget/router interfaces | 🟡 Medium | Unchanged |
| B6 | PR #25: issue-18 repros still reproduce | 🔴 Blocking for #25 | Unchanged |
| B7/B8 | Hash chain w/o external anchor; first-boot trust | 🟢 Low | Unchanged |
| **B9** | **HTTP non-2xx passes `schema_keys` → step `SUCCEEDED`** | 🟡 High | **New, pinned** (`test_case06_…`) |
| **B10** | **No required/optional on `PlanStep`** (root cause of B3) | 🟡 High | **New, pinned** (`test_case03_…`) |
| **B11** | **Beliefs not reconciled; success doesn't supersede failure** | 🟡 Medium | **New, pinned** (Cases 10, 12) |
| **B12** | **Duplicate `test_false_success_regression.py` across PR #29 + this branch** | 🟡 Medium (merge hazard) | **New** — needs central dedup decision |

## R2.1.4 Exact commands (reproducible, local only)

```bash
# this round's suite (expect: 11 passed, 5 xfailed)
python3 -m pytest tests/test_canonical_outcome_round2_1.py -q

# round-1 guard suite (expect: 6 passed)
python3 -m pytest tests/test_false_success_regression.py -q

# full suite (expect: 2192 passed, 2 skipped, 5 xfailed)
python3 -m pytest
```

> Note: `pyproject.toml` already sets `addopts = "-q"`. Passing `-q` again makes
> it `-qq`, which **suppresses the summary line** — use plain `pytest` when you
> need the counts.

`xfail(strict=True)` means: if a defect is fixed without removing the marker,
the suite **fails** (`XPASS(strict)`). The record cannot drift silently.
GitHub Actions: **none exists** — every figure above is local Python 3.11.2.

## R2.1.5 Recommendation deltas

- **Retain:** round-1 guards; the new contract doc; the 16-test suite as the
  canonical regression gate for outcome truth.
- **Redesign (central ADR needed, none assigned here):** `PlanStep.required`;
  goal completion predicate; belief reconciliation pass; outcome-aware HTTP
  verification. Order: `required` first, because B3 and B11 both depend on it.
- **Do not integrate:** PR #29's memory guards (superseded); PR #25 **or** #27
  (not both); `arion/collaboration/` until it has an engine hook.
- **Do not merge any branch** until B1 (ADR renumbering) and B12 (test-file
  dedup) are resolved centrally.
