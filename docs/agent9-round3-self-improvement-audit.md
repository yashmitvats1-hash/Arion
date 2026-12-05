> **DATED CORRECTION — 2026-12-05 (Round 30, Agent 9; supersedes the statements below where they conflict).**
> 1. **PR #30 pin:** head is now **`3309d2c`** (was `0b00b32`). Between the two, `arion/` is unchanged (`git diff 0b00b32..3309d2c -- arion/` is empty); the delta is tests and docs, including `tests/test_round3_coordination_gates.py`. Measurements recorded below at `0b00b32` are kept as historical. Current suite on `3309d2c` (local, exit 0): **2647 passed, 2 skipped, 14 xfailed** (local run; command in `08-reliability-round-review.md` §7; not CI).
> 2. **V-1 is withdrawn.** "Nothing to stop — path doesn't exist" is true only under the default policy. Under a granted `filesystem:write` with `risk_deny` cleared, the write path is reproduced open on all six candidate heads, including `arion/orchestration/authz.py` (COMPLETED, 0 approvals). See `docs/self-improvement/08-reliability-round-review.md` §2.2 and §3.
> 3. **ADR-066 is withdrawn.** My self-chosen number is withdrawn; the record is `docs/adr/ADR-PENDING-safe-self-improvement-boundary.md`. The number is to be assigned by Agent 1's central allocator. Every `ADR-066` mention below refers to that same record under its former number.
> 4. **C05 status:** still open on `main` `77dad38` and on PR #30 `3309d2c` (reproduced); closed on PR #31 `baa315b` and Agent 3 `f10fda7`. Reproduction matrix: `docs/self-improvement/repro/results-2026-12-05.txt`.
> 5. **New Round-30 findings:** repeated denied `run_goal` creates one new failed task per call (4 tasks after 3 repeats) with the goal left `active`, on all six heads; in-flight mutation classification gap (Agent 3 `f10fda7`). See the review §5.2–5.3.

# Agent 9 — Round 3 Audit: Safe Self-Improvement and Code Evolution

**Deliverable:** `docs/agent9-round3-self-improvement-audit.md` (this file)
**Companions:** `docs/agent9-round3/pipeline-architecture-r3.md`,
`docs/agent9-round3/patch-lifecycle-r3.md`,
`docs/agent9-round3/failure-scenarios.md` (32 scenarios),
`docs/agent9-round3/implementation-backlog.md` (B-01..B-24).
**Agent:** 9 (Self-Improvement Architecture Auditor). **Lane:** design +
test specification only. **No production code changed this round** (Agent 6
owns production; no autonomy features added, per Round 3 rules).
**Date:** 2026-12-04.

---

## 0. Executive summary and status classification

The Round-1 design package (`docs/self-improvement/`, 8 files + ADR, written
at baseline `8e490ef`) was re-verified line-by-line against the **live**
trees this round. Headline results:

1. **The design's load-bearing factual claims still hold on `main`.**
   `git diff 8e490ef..origin/main -- arion/` is **empty** — the production
   tree is byte-identical to the audited baseline: no code-write path, no
   VCS-write path, no execution path, default policy
   `allowed_scopes={"filesystem:read","git:read"}` (`bootstrap.py:127`),
   108 `EVENT_KINDS`, 72 `arion/` modules, 21 demo scripts. The
   "dev-time pipeline, not runtime capability" verdict of Doc 1 §2.2 is
   **Confirmed-and-reproduced** against current `main` (`77dad38`).
2. **The candidate landscape moved substantially and the design absorbed
   it.** PR #30 (`0b00b32`) adds a mutation-intents journal + in-doubt
   fence (Agent 6 ADR-064, PR #25 lineage), a memory-honesty layer
   (`30f0dee`: typed non-execution failures, guarded prefer-beliefs,
   substitution guard, 28 permanent tests), capability hardening
   (`dirfs.py`, `redirects.py`), `goal_coverage.py`, and the additive event
   kind `goal.work_skipped` (108→109). PR #29 lands `arion/resource/`
   (governor, `RetryGovernor`, `ExperimentLimiter` — not wired). PR #27
   lands `requirements-dev.lock` (CI-lane prerequisite; **no `.github/`
   workflow exists on any tree** — GAP-01 still open).
3. **One milestone defect independently reproduced on the current
   candidate:** **C05/FS-02 is OPEN on pr/30 `0b00b32`** — a genuine
   execution failure (`FileNotFoundError`) mints the belief *"filesystem.read/
   read on 'notes.txt' is not permitted by current policy"*
   (`deriver.py:72-73`; the `prefer` branch gained a `30f0dee` guard, the
   `avoid` branch did not). This violates the non-negotiable milestone
   "failed op can't become a permission-denial belief". Reproduction,
   controls, and a regression-test spec are in §4.2 and FS-02; the fix is
   Agent 6's (backlog **B-01**). **Proposed-not-implemented** by me, by rule.
4. **Round-3 re-measured baselines** (this machine, local runs — no CI
   exists to run on Actions): main `77dad38` = **2059 passed, 1 skipped,
   12 xfailed, exit 0, 217 s**; pr/30 `0b00b32` = **2644 passed, 2 skipped,
   10 xfailed, exit 0, 233 s** (§3). The package's `8e490ef` numbers
   (2055/2053/2) are retained as dated history.
5. **Order item 11 executed in-lane:** the three-way **ADR-064 collision is
   resolved for my record** (renumbered to **ADR-066** with a numbering
   note; recommended allocation 064=Agent 6 in-doubt fencing [implemented],
   065=Agent 11 governor [reference implementation landed], 066=this design
   record — final allocation is the coordinator's at merge time), and the
   **G#/G# terminology collision is eliminated** (gaps renamed
   **GAP-01..GAP-10**; gates keep G0–G6/GX). A central ADR index and the
   full terminology registry are backlog B-21/B-22.
6. **All 12 order work items are addressed** (§13 maps each item to its
   section/deliverable). Two items are **Blocked-on-others** by design:
   nothing in the SI pipeline may be *implemented* until Wave-0 production
   defects (B-01..B-04) close and SI-0 measurement exists — that ordering is
   the audit's central recommendation.

**Classification key (Round 3 rule 7):** *Confirmed-and-reproduced* = I ran
it; *Source-traced* = read at exact lines this round; *Prior-round* =
Round 1/2.2 evidence, not re-executed; *Proposed-not-implemented* = design
only; *Not-tested* = no probe exists yet (spec given); *Blocked* = depends on
another owner/lane.

---

## 1. Live-repository state (Round 3 Global Rule 1 — inspected first)

Recorded 2026-12-04, commands in §12:

| Item | Value |
|---|---|
| `origin/main` | `77dad38` (Merge PR #21) — `arion/` unchanged since `8e490ef` (diff empty) |
| My branch / PR #28 head | `arena/39a8d010-arion` @ `c651491` (matches origin) |
| PR #30 head | `0b00b32` (delta from `113b788`: 1 commit, docs/tests only — my Round-2.2 review artifacts + `tests/test_round22_false_success_loop.py`); branch contains the full A6 remediation lineage (§1.1) |
| PR #29 head | `865a55c` (`arion/resource/` governor + Agent-11 contract mapping; delta from `2b20fc7` docs-only) |
| PR #27 head | `563f7f4` (= PR #25 head + `requirements-dev.lock` + `.gitignore`; "ci: pin test dependencies by hash for the CI lane") |
| PR #25 head | `7c3bce9` (F05/F06/F10 remediation lineage; base of #27 and #30 — merge-base of both = `7c3bce9`) |
| Remote branches | 31 (29 `arena/*` + `main` + charter); **no dedicated Round-3 Agent-6 branch exists yet** |
| Open issues | #26 north star, #24/#23 (F05/F06/F10 work orders), #22 release gate (F01–F12 checklist), #20, #19, #18, #17 |
| `.github/` workflows | **none on any tree** (main, #27, #29, #30, mine — verified by `git ls-tree` grep) |
| Environment | Python 3.11.2, pytest 9.2.0, Linux 6.1.158+, sandbox venv (`pip install -e ".[dev]"`); all runs **local** (no CI exists; nothing ran on GitHub Actions) |

### 1.1 PR #30 production delta relevant to this audit (vs `8e490ef`)

New `arion/` modules (4): `capabilities/dirfs.py` (dirfd-based TOCTOU-safe
containment — security hardening, T0-class), `capabilities/redirects.py`
(per-hop redirect authorization, ContextVar-bound — T0-class),
`intelligence/goal_coverage.py` (read-only plan-coverage analysis importing
`ActionSpec`/`is_mutating` — no new capability actions registered),
`state/intents.py` (mutation-intents journal). `bootstrap.py` **unchanged**
(default policy intact). `EVENT_KINDS` 108 → **109** (additive
`goal.work_skipped`, emitted at `engine.py:2391`). `EPISODE_OUTCOMES`
**still 4-value** (`completed|failed|denied|recovered`,
`memory/models.py:23`) — the honesty layer types failures via
`NON_EXECUTION_FAILURE_CATEGORIES = ("skipped_work","unverified")`
(`models.py:29`) rather than new outcome values. Key commits: `30f0dee`
(memory honesty, PATH A + PATH B closed), `8fa9ca2` (F03 demo: skipped
required work BLOCKS the goal), `81ffe06` (F11 closed vocabularies),
`52c14a2` (F12 finite JSON), `cc32f4c` (F09 bounded reads), `e598888`
(F08 redirect boundary), `8e4fb5e` (concurrency evidence, not stopwatch).
R22-1 site unchanged: `engine.py:3488` "every step handled → terminal
COMPLETED (existing semantics)" — the task row is still permissive while
`30f0dee` makes the *knowledge* layer honest (receipt-semantics decision
still owed: backlog **B-03**).

---

## 2. Audit of `docs/self-improvement/` (order item 1) — all 8 files + ADR

Per-file verdict after full re-read and fact re-verification:

| File | Lines | Verdict | Corrections applied this round |
|---|---|---|---|
| `README.md` | 83 | Sound; entry point | ADR-066 path refs; GAP range; **Round-3 update section added** (supersession map, renumbering note) |
| `01-workflow-audit.md` | 274 | **Evidence base holds on main** — every production claim re-verified (§2.1) | Gap table renamed **GAP-01..GAP-10**; test-module count annotated (181→184 at Round-3 re-check); GAP-01 status note (lockfile lane exists, no runner) |
| `02-self-improvement-pipeline.md` | 543 | Architecture sound; `8e490ef`-dated measurements explicitly historical | Gap refs renamed; §7.4 kept as dated history with pointer to audit §3 re-measurement; superseded-in-part by `pipeline-architecture-r3.md` |
| `03-patch-lifecycle.md` | 202 | State machine sound; **gaps found**: no crash/`Interrupted` semantics, no hard-limit terminals, no 14-state mapping | Superseded by `patch-lifecycle-r3.md` (invariants 8–10, `INTERRUPTED`/`EXHAUSTED`, contract mapping, negative-knowledge rules) |
| `04-evaluation-framework.md` | 378 | Gates G0–G6 + GX sound; thresholds reasonable; "21 demo scripts" **still accurate** (strict `demo_*.py` count re-verified) | None needed (gate IDs keep G0–G6; gaps renamed away from the collision) |
| `05-experiment-catalog.md` | 330 | 20 experiments still valid; E01/E14 need alignment notes for the new vocabulary (`goal.work_skipped`, `skipped_steps`, typed failures) | Stale count fixed (181→184); alignment notes carried in backlog B-13 |
| `06-rollback-approval-policy.md` | 277 | Deployment/rollback/approval policy sound; event-kind compatibility concern (§3.2.2) **confirmed still real** (`AuditEvent` rejects unknown kinds; pr/30 adds kind #109) | Data-drill template requirement elevated (FS-26, B-19) |
| `07-risk-assessment.md` | 147 | SIR-01..SIR-15 register sound; residuals honestly stated | New Round-3 risks folded into audit §4 (bypass analysis) and FS catalog; SIR-13 import-boundary list extended to `intents`/`resource` |
| `docs/adr/ADR-064-…` → **`ADR-066-…`** | 280 | Decision record sound | **Renumbered** (three-way collision); numbering note added; GAP refs renamed; Round-3 pointer added |

### 2.1 Fact re-verification table (Doc 1/2 claims → Round-3 status)

| Claim (baseline `8e490ef`) | Round-3 verification | Status |
|---|---|---|
| No runtime code-write path; mutating caps sandbox-confined, 1 MB cap, non-retry-safe, DENIED by default policy | `bootstrap.py:127` unchanged on main AND pr/30; no bootstrap diff; capability registrations unchanged (new capability modules register no actions) | Confirmed-and-reproduced (source-traced on both trees) |
| No VCS-write path (`git.log` reads refs; no commit/push/shell) | unchanged on main; pr/30 hardens git-metadata reads (F05 lineage) — read-only direction | Confirmed (source-traced) |
| No execution path (no subprocess/eval/exec in `arion/`) | grep sweep of all 76 pr/30 + 72 main modules: only matches are docstring negations ("NO shell, NO subprocess") in `write.py`/`append.py` — no import/call sites | Confirmed-and-reproduced |
| 108 `EVENT_KINDS`; additive-only discipline | main = 108 (re-counted); pr/30 = 109 (+`goal.work_skipped`) | Confirmed; candidate delta recorded; old-reader compatibility note now a hard requirement (FS-26) |
| Default policy fails closed (`http.get` has no `url` boundary) | unchanged; pr/30 adds per-hop redirect authorization (`redirects.py`) *strengthening* the boundary | Confirmed-and-reproduced |
| Governance precedent: `reflection_schema` rejects authority fields; bounded strategy history | unchanged on main; `30f0dee` strengthens the same pattern (informational-only statement in commit body) | Confirmed (source-traced + prior-round reproduction) |
| G1 "No CI" | **still open**: no `.github/` anywhere; PR #27 lockfile is a prerequisite only | Confirmed-and-reproduced (correction: earlier session note "PR #27 exists → G1 stale" was wrong — #27 is the F10/CI-lane-lockfile PR, not a runner) |
| G2–G10 | all still open on main (no `benchmarks/`, no frozen registry, no proposal schema, no CHANGELOG/tags, etc. — re-listed) | Confirmed (source-traced) |
| Suite 2055/2053/2, ~222 s @ `8e490ef` | superseded: main now 2059/1/12xf, 217 s; pr/30 2644/2/10xf, 233 s (§3) | Re-measured |
| 72 source modules / 181 test modules / 21 demos + 3 helpers | main: 72 `arion/` files ✓ / **184** test `.py` (was 181) / 21 strict demos + 3 `_`-helpers ✓ | Corrected (184) |
| Approval machinery patterns (ADR-018/019/038/044), terminal fencing (ADR-040/056), registry-authoritative verification (ADR-060) | all still on main; pr/30 lineage adds ADR-064-in-doubt as a new precedent the pipeline should mirror (journal-before-risky-phase) | Confirmed |

---

## 3. Round-3 re-measurement (replaces the stale `8e490ef` baseline)

Method: throwaway git worktrees (`/tmp/r3-main` @ `77dad38`, `/tmp/r3-pr30`
@ `0b00b32`), shared venv (Python 3.11.2, pytest 9.2.0), **import-resolution
proof per worktree** (`import arion` resolved inside the worktree before
running — the finder-based editable install can otherwise test the wrong
tree; this proof step is now a mandated runner check, architecture §5.1).
Command: `python -m pytest tests --ignore=tests/smoke -o addopts="" --tb=line`
(`-q` removed so summaries print; `tests/smoke` excluded — live providers).
All runs **local**, single machine, sequential (no parallel contention).

| Tree | Collected outcome | Wall | Exit |
|---|---|---|---|
| main `77dad38` | **2059 passed, 1 skipped, 12 xfailed, 0 failed, 0 errors** | 217 s | 0 |
| pr/30 `0b00b32` | **2644 passed, 2 skipped, 10 xfailed, 0 failed, 0 errors** | 233 s | 0 |

Deltas main→pr/30: +585 passed, xfailed 12→10 (two strict-xfail audit gates
converted to ordinary tests by the remediation lineage — consistent with the
issue #22 conversion discipline), skipped 1→2. No XPASS lines (no unexpected
passes). Historical reference points: `8e490ef` = 2055/2053/2 (Round 1);
Round-2.2 clean merge `5b8911d` = 2626/3/8. The trajectory is consistent:
each remediation commit adds tests and converts xfail gates.

**Baseline-manifest implication (architecture §6):** an SI evaluation run
today must record pr/30-lineage facts (`event_kinds_count=109`,
`fence_present=true`) — a manifest recorded at 108 kinds / no fence cannot
gate a candidate that depends on the journal (FS-29) or trip the V8
compatibility note silently (FS-26).

---

## 4. Bypass analysis (order item 3): where a proposed patch could bypass authorization or verification

Method: for each candidate bypass vector — (a) existing production path,
(b) path the SI pipeline would create — ask: what stops it today, what stops
it in the design, what is the residual. Twelve vectors; each maps to a
failure scenario (FS) and a backlog item (B).

### 4.1 Vector table

| # | Bypass vector | Stopped today by | Stopped in design by | Residual / status |
|---|---|---|---|---|
| V-1 | Runtime writes code / commits / executes (the scary one) | **Nothing to stop — path doesn't exist**: no code-write, no VCS-write, no exec in `arion/` (re-verified §2.1); mutating caps DENIED by default policy | pipeline adds no runtime capability (D1); T0 frozen; four-role separation | Closed structurally. Any future capability registration is a human dev milestone |
| V-2 | Tier misdeclaration: a patch claims T2 but touches T0 | — (no registry exists yet) | validator **re-derives tier from diff paths**; intake reject `frozen.path` (V2); registry contract test (B-07) | **GAP-04 open** until B-07 lands; until then the pipeline cannot run at all (SI-0 entry) |
| V-3 | Evaluator capture: move the goalposts (thresholds, seeds, corpora, frozen list) | — | E2 frozen config + SHA in every report; contract test on registry edits; circuit breaker 5 | Designed; residual SIR-04 (unlogged drift → hash recording makes it visible) |
| V-4 | Verification weakening by the candidate itself (make checks trivially pass) | `resolve_verification_policy` + ADR-060 registry authority; verification contracts in tests | G4 contract tests pin policy behavior; V7 surface-expansion reject; `retry_safe`/side-effect declarations are T0 data; FS-29 fence-weakening reject | **C07 family open in production (FS-04, [P])** — a candidate patching verification semantics on an unfixed base inherits the hole; B-02 closes production side |
| V-5 | Approval bypass: agent self-approves, double-resolve, approve-then-sneak | runtime approval machinery patterns (CAS, expiry, fencing) exist for *actions*, not for proposals | `actor.kind=="user"` check at decision commit; one-decision-once CAS; hash binding (proposal/patch/manifest/report); merge-time head check; 14-day fail-closed expiry | Designed (B-17); no code path exists to bypass yet |
| V-6 | Merge/push bypass: pipeline merges its own PR or force-pushes | pipeline holds **no remote-write identity** (no push/merge tooling exists in `arion/` or proposed `tools/`) | human-only merge at every trust level; L4 ceiling docs-only-still-human; SIR-13 import contract test | Designed; enforcement = absence of credentials/tooling + audit visibility |
| V-7 | Knowledge-layer authority leak: memory/guidance grants permission (planner treats `prefer` as authorization) | ADR-013 (memory informs, never authorizes); `reflection_schema` rejects authority fields; `30f0dee` closes the two known minting paths + pins with 28 tests | FS-13 invariant; negative-knowledge rules; tools/ never imports memory-write paths | **Partially open**: C05 mints *denial-shaped* beliefs from failures (V-7b below); PATH A/B closed on pr/30; legacy rows uncorrected (FS-30, B-04) |
| V-7b | **Failed op becomes permission-denial belief (C05)** — the knowledge-layer form of "unsuccessful work launders into positive/negative false authority" | `30f0dee` guards `prefer` (completed/recovered only) and suppresses non-execution failures — **but the `avoid` branch of `deriver.py:72-73` is unguarded** | FS-02 spec + B-01 | **OPEN, REPRODUCED on pr/30 `0b00b32` this round** (§4.2). Milestone violated on the candidate; Agent 6 lane |
| V-8 | Task-row receipt misread as success (skipped work counts as done) | `30f0dee`: knowledge layer honest; `goal.work_skipped` blocker; F03 demo | FS-01: signals/benchmarks derive success from goal+episode, never task row; B-03 canonical ruling | **Open pending B-03 decision** (`engine.py:3488` unchanged); knowledge layer mitigated on candidate |
| V-9 | Telemetry suppression blinds monitoring/verification (make failures invisible) | audit events are append-only SQLite+JSONL; nothing drops them today | D-06 event-integrity invariants (golden corpus asserts required kinds still occur); FS-18 absence-pattern trigger evaluation | Designed; becomes real once `tools/` exists — B-15 |
| V-10 | Rollback-state bypass: new-version data breaks old version after revert (or "rollback" silently resets data) | additive-column conventions; `schema_version` precedent | additive-only migrations (V8+); explicit old-reader compatibility notes; data drills (B-19); revert-only, never history rewrite | Designed; **first concrete case: `goal.work_skipped` (kind #109) vs 108-kind readers** — FS-26/B-19 |
| V-11 | Shadow authority: `tools/` grows runtime reach (imports authz/approvals/intents, writes runtime DBs, gains push rights) | `tools/` doesn't exist yet | SIR-13 contract test (B-07); separate dev-time approval inbox; no push identity | Designed; cheapest high-value guard, lands in SI-0 |
| V-12 | Process bypass: crash/kill mid-experiment leaves a half-truth that later becomes a verdict ("interrupted work counts as done") | production analogue fixed by the in-doubt fence (journal-before-dispatch; never blind replay) | lifecycle invariant 8 (run journalling; `INTERRUPTED` fenced; quarantine); FS-05/FS-31 | Designed; the production precedent (Agent 6 ADR-064) is the template — pipeline mirrors the *pattern*, never writes the runtime journal |

### 4.2 Reproduction detail for V-7b / FS-02 / B-01 (C05 open on pr/30)

- **Tree:** pr/30 `0b00b32`, worktree `/tmp/r3-pr30`, Python 3.11.2.
- **Probe:** `/tmp/c05_probe_r3.py` (transient; spec for the permanent test
  is in FS-02/B-01) driving the real `build_guidance_for_episode` +
  `DeterministicBeliefDeriver`.
- **Results (verbatim):**
  - Case 1 — failed episode, real execution failure: guidance
    `('avoid', 'alternative_action', 'prior failure (execution):
    FileNotFoundError: notes.txt')` → belief
    `"filesystem.read/read on 'notes.txt' is not permitted by current policy"`
    → **`C05_OPEN_ON_PR30 = True`**.
  - Case 2 (control) — denied episode: same belief text, correct provenance
    (`('avoid', 'defer')`).
  - Case 3 — only `skipped_work` failures: guidance `None`, no beliefs →
    **`FIX30F0DEE_HOLDING_CASE3 = True`** (the `30f0dee` fix works).
- **Source locus:** `arion/cognition/deriver.py:72-73` on pr/30 (avoid
  branch, no outcome/strategy guard) vs the guarded prefer branch
  (`if ep.outcome not in ("completed","recovered"): continue`).
- **Why it matters beyond the belief text:** guidance `reason` carries the
  true cause, but the *belief* (which feeds strategy selection and future
  planning) asserts a policy denial that was never observed — the exact
  milestone violation, and the same failure shape as M9-B.2 (claims outrunning
  evidence) inside the learning loop itself.
- **Owner:** Agent 6 (cognition/memory is production). **My output:** this
  reproduction + the B-01 test spec. Not fixed by me, per lane rules.

---

## 5. Dependencies on Agent 6's outcome and memory contracts (order item 10)

The SI pipeline is a *consumer* of the correctness spine Agent 6 owns.
Mapping (full detail in `patch-lifecycle-r3.md` §3 and FS catalog):

| Agent-6-owned contract / artifact | Round-3 status | Pipeline dependency |
|---|---|---|
| Shared 14-state acceptance contract (Intended…Not run) | ordered this round; production anchors: in-doubt fence, `goal.work_skipped`, typed non-execution failures | lifecycle v2 §3 maps every pipeline artifact to contract vocabulary; pipeline records never enter runtime stores; "Succeeded" unreachable from crashed/quarantined runs |
| Mutation-intents journal + in-doubt fence (`state/intents.py`, ADR-064-in-doubt, PR #25 lineage) | **implemented on candidate lineage**, not merged to main | experiment runners inherit fence semantics inside candidate trees (FS-29); pipeline journalling mirrors the pattern (invariant 8); `fence_present` is a manifest field; fence-weakening candidates = V7/G4 reject |
| Memory-honesty layer (`30f0dee`: `NON_EXECUTION_FAILURE_CATEGORIES`, guarded prefer, substitution guard, 28-test suite) | **implemented on pr/30**, not merged | negative-knowledge rules for failed experiments copy its semantics (typed, observed-cause-only, correctable, never deleted, never authoritative); B-13/E14 consistency tests police its vocabulary |
| `goal.work_skipped` event (kind #109) | additive on pr/30 | D-06 telemetry-integrity invariants must assert the new kind still occurs (FS-18); V8 compatibility note required for any 108-kind reader (FS-26); B-03 receipt-semantics ruling governs its consumers |
| Task-completion semantics (R22-1 receipt question) | **open decision** (`engine.py:3488` permissive; knowledge layer honest) | B-03 ruling required before SI signal collectors finalize "success" derivation; pipeline must treat task COMPLETED as receipt, never success (FS-01) |
| Verification contracts (C07 family) | **open** ([P], not re-verified this round) | B-02 closes production; until then G0/G1 evidence on verification-touching diffs is capped at NEEDS_HUMAN |
| Legacy memory correction (C11/C12 family) | **open** (new derivation guarded; old rows uncorrected) | B-04 correction pass with `corrected_from` provenance; pipeline's own negative-knowledge store follows the same correctable-never-deleted rule (FS-30) |
| `EPISODE_OUTCOMES` 4-value taxonomy | unchanged on both trees | pipeline does **not** propose new outcome values (that is A6's contract surface); typed failure categories are the extension point — alignment noted so the two vocabularies never diverge |
| Resource governor (`arion/resource/`, PR #29, Agent 11 lane, A6-integrated later) | not wired; D11 follow-on | two-layer spend brakes (architecture §5.3): runtime `ExperimentLimiter`/`RetryGovernor` vs pipeline hard limits; terminology disambiguation recorded (B-22) so "experiment" never means both planes in one sentence without a qualifier |

**Sequencing rule proposed to the coordinator:** SI-1 entry (first
machine-generated proposal) requires B-01..B-04 closed *or* explicitly
waived per-proposal by the human approver with the open defect named in the
approval record. The pipeline must never silently evaluate proposals against
a base with an open Group-A milestone defect in the touched subsystem.

---

## 6. ADR numbering and terminology resolution (order item 11) — executed in-lane

### 6.1 The collision (verified facts)

Three branches claimed **ADR-064** simultaneously:

| File | Branch/PR | Status | Claim strength |
|---|---|---|---|
| `ADR-064-in-doubt-mutation-fencing.md` | pr/27 + pr/30 lineage (implemented on PR #25, `arena/8f47cc1a-arion`) | **Approved & implemented** (2026-11-10) | strongest — production code + tests exist |
| `ADR-064-resource-governor-budgeting.md` | pr/29 | Proposed — reference implementation landed (`arion/resource/`, 130 tests) | middle |
| `ADR-064-safe-self-improvement-boundary.md` | this branch (PR #28) | Proposed — design only | weakest |

Registry facts: main max = **063**; two naming styles coexist
(`057-…`–`060-…` numeric-prefix vs `ADR-001`–`ADR-056`, `ADR-061`–`ADR-063`
prefixed). No index file exists.

### 6.2 Actions taken this round (within my lane — my files only)

1. **Renumbered my record** `git mv` → `docs/adr/ADR-066-safe-self-improvement-boundary.md`,
   with a numbering note inside (collision facts, yield rationale, recommended
   allocation, "final allocation is the coordinator's at merge time").
2. **Updated all references** in `docs/self-improvement/` (README ×2) and
   the ADR itself; no dangling `ADR-064` refs remain in my package (verified
   by grep; the historical Round-2.2 report is left untouched as a record).
3. **Eliminated the G#/G# collision:** gaps renamed **G1–G10 → GAP-01..GAP-10**
   across Doc 1 (table + prose), Doc 2 (2 refs), README, and the ADR (4
   refs); gates keep **G0–G6/GX** (heavily cross-referenced; renaming them
   would have been the larger, riskier change). Verified: no bare gap-style
   `G1`..`G10` tokens remain in the package.
4. **Stale-fact corrections** in-package: 181→184 test modules (Doc 1
   annotated, Doc 05 fixed), Round-3 re-measurement pointers added (README,
   Doc 2 §7.4 header note via audit cross-ref), "21 demos" re-verified
   accurate (a `demo_` substring grep also matches the `_lock_demo_worker.py`
   helper — recorded so the next person doesn't "fix" a correct number).

### 6.3 Recommended (backlog B-21/B-22 — coordinator/human lane)

- `docs/adr/INDEX.md`: number, title, status, branch, merge order; CI
  duplicate-number check; naming standardization ruling (recommend
  `ADR-0xx-` prefix; document `057-`..`060-` as legacy, no retroactive
  renames).
- Allocation proposal: **064 = in-doubt fencing (A6), 065 = resource
  governor (A11), 066 = self-improvement boundary (A9)**; gaps harmless,
  collisions not; confirm-or-adjust at merge time.
- Terminology registry (B-22): *experiment* (pipeline) vs *ExperimentLimiter
  experiment* (runtime, A11 D7) vs *experiment run* (journaled phase);
  *gate* vs *gap* (now GAP-); *defense D-01..D-10* vs *ADR decision Dn*;
  *task COMPLETED* = receipt (pending B-03); *in-doubt* (A6 fence) vs
  *Interrupted/In doubt* (contract states). Mechanically checkable pairs
  get contract tests.

---

## 7. Milestone compliance assessment (non-negotiable list)

Assessed against **main `77dad38`** and **pr/30 `0b00b32`** (candidate
lineage). "Prod" = production status; "Pipe" = what the SI design adds.

| # | Milestone | Prod status | Evidence | Pipe design |
|---|---|---|---|---|
| M1 | skipped required op can't become successful task/goal | goal/episode/knowledge: **fixed on pr/30** (`30f0dee`, `8fa9ca2`, `goal.work_skipped`); task row: receipt ambiguity open (B-03) | R22-1 probe record (prior round) + source re-trace §1.1 | FS-01; success derivation rules; B-03 |
| M2 | crash can't turn unfinished step into completed work | **fixed on candidate lineage** (in-doubt fence, ADR-064-in-doubt, PR #25); not on main | ADR text + `intents.py` present on pr/27/#30; suite green both trees (§3) | FS-05/29/31; lifecycle invariant 8 |
| M3 | unsuccessful op can't pass verification on structure alone | **open** (C07 family) | [P] Round 2.2 row 7; not re-verified — labeled honestly | FS-04; B-02; G4 contract pins |
| M4 | failed op can't become a permission-denial belief | **OPEN — reproduced this round** (C05 on pr/30) | §4.2 probe, verbatim output | FS-02; B-01 spec |
| M5 | legacy poisoned memory can't yield positive success guidance | **partial**: new derivation guarded (`30f0dee`); legacy rows uncorrected | commit body + deriver/guidance source trace; no migration observed | FS-30; B-04 correction-pass spec |
| M6 | later verified evidence corrects prior beliefs | partial: catch-up learning pass exists (`30f0dee`); correction API open (C12) | commit body | negative-knowledge rules; FS-30 provenance links |
| M7 | restart/recovery preserve actual outcome | runtime: anchored (journal + recovery CAS); pipeline: designed | ADR-064-in-doubt + ADR-020/041/043 lineage | FS-31; invariant 8; kill-injection AC |
| M8 | no memory record grants authorization | **holds** by construction + strengthened (`30f0dee` informational-only statement; schema guards) | source trace; 28-test suite on candidate | FS-13; tools/ import boundary |
| M9 | every release-critical behavior has a reproducible regression test | improving: xfail-conversion discipline (issue #22); `30f0dee` 28-test suite; 12 xfailed on main are the open queue | §3 counts (12→10 xfailed main→candidate) | FS-32 gate self-testing; B-09; sequencing-hazard guard |
| M10 | exact candidate passes independent release gate + CI | **blocked on infrastructure**: no CI runner anywhere (GAP-01); lockfile lane exists (PR #27); release gate #22 open | `git ls-tree` grep §1; issue #22 checklist | B-05; SI-0 entry; staleness fence makes "exact candidate" meaningful |

**Reading:** 3 milestones hold/are fixed on the candidate lineage (M2, M8,
and M1's knowledge layer), 4 are partial (M5, M6, M9, M10-infra), 1 is open
with fresh reproduction (M4/C05), 1 open un-re-verified (M3/C07), and M1's
task-row half awaits a contract decision. **No milestone is claimed met on
`main` alone** — the candidate lineage carries most of the honesty work and
is unmerged.

---

## 8. Isolation, canary, regression, and hard limits (order items 4–9 — design summaries)

Full specs: `pipeline-architecture-r3.md` §5–§6 (isolation, limits,
manifest), `patch-lifecycle-r3.md` (states), `failure-scenarios.md` FS-05/24..29
(canary/rollback/sandbox), backlog B-11/B-17..B-19.

- **Item 4 — isolated candidate worktree process:** worktree-per-proposal at
  the baselined commit; import-resolution proof per run; env-stripped
  (no `ARION_LLM_*`/`ARION_API_*`/webhook secrets); fresh `arion_data/`;
  smoke excluded; offline suite by ADR-008; wall/RSS caps at manifest×1.5;
  throwaway worktrees destroyed at terminal state; SI-2+ network namespaces
  where the platform allows (SIR-05 residual stated honestly until then).
- **Item 5 — patch generation→rollout:** generator (bounded, schema-validated
  artifacts, model output untrusted-by-construction) → intake V1–V12 →
  triage (no self-triage) → baseline (staleness fence) → experiment
  (journaled) → evaluation (G0–G6+GX, evaluator recomputes, frozen config) →
  human approval (CAS, hash-bound, user-only, 14-day fail-closed expiry) →
  human merge + tag → canary (suite at tag + demos + proof re-measurement +
  seeded smoke) → monitoring window (48 h / 50 cycles, mechanical triggers
  T-1..T-6) → RETAINED / ROLLED_BACK (revert-only, 1 attempt, drills).
- **Item 6 — learning from failure without false beliefs:** negative-knowledge
  records (lifecycle §3): typed reason codes, observed-cause-only statements
  (the C05/FS-02 lesson applied to the pipeline itself), retained ≥2 cycles,
  correctable via provenance links, never deleted, never authoritative,
  trust-ledger consequences for gaming. Mirrors `30f0dee` semantics.
- **Item 7 — candidates cannot overwrite stable:** stable = tagged `main`;
  candidates live in detached worktrees; the pipeline holds no push/merge
  identity; approval binds exact hashes (amend ⇒ void); merge is human;
  deployment is a new tag; rollback is a revert (never history rewrite);
  `tools/` import boundary prevents shadow runtime reach (V-11).
- **Item 8 — canary + regression design:** canary §5 above; regression =
  G0 twice (order/state flakiness), protected-benchmark set with A/B/A,
  golden corpus (now including `goal.work_skipped` sequence assertions),
  demo suite (21 scripts), gate self-test mutants (B-09), data drills for
  persistence-touching deploys (first case: kind #109 compatibility).
- **Item 9 — hard limits (frozen defaults):** ≤2 full re-runs/proposal then
  terminal `EXHAUSTED`; ≤3 concurrent experiments/machine; ≤10 open
  proposals/author/cycle; ≤3 deploys/week/class; ≤1 T1 deploy/week; ≤1
  rollback attempt (conflict ⇒ circuit breaker, human); 14-day expiry
  terminal; wall/RSS caps manifest×1.5; baseline reproducibility 2 runs
  within 3% wall / 5% IQR. Runtime spend brakes (A11 governor) are a
  separate, complementary layer — terminology kept distinct (B-22).

---

## 9. Staged implementation plan (order item 12 — summary)

Full backlog with per-item AC: `implementation-backlog.md`. Ordering = risk
first (production honesty defects invalidate all measurement), then
measurement, then automation, then deployment; every wave pays for itself
even if the pipeline never leaves L1.

| Wave | Items | Closes | Owner lanes |
|---|---|---|---|
| 0 — production honesty | B-01 (C05, reproduced), B-02 (C07), B-03 (R22-1 ruling), B-04 (legacy correction) | M3/M4/M5 milestones; SI-1 entry gate | A6 (+HU ruling) |
| 1 — measurement foundation | B-05 CI runner, B-06 flaky hunter, B-07 frozen registry + SIR-13 test, B-08 baseline recorder v0, B-09 gate self-tests | GAP-01/02/04/06/08 partial; M10 infra | CI + DT (+A6 test fixes) |
| 2 — proposal pipeline (L1) | B-10 validator v0, B-11 experiment runner, B-12 A/B/A harness, B-13 E01/E14 experiments | GAP-03/05; first end-to-end human-loop proposals | DT (+A6 for T1 emissions) |
| 3 — evaluator automation (L2) | B-14 evaluator v0, B-15 GX suite, B-16 network-namespace option | gaming defense; SIR-05 residual | DT (+HU host decision) |
| 4 — deployment machinery (L3) | B-17 deploy manager, B-18 canary/monitoring, B-19 drills + data drill, B-20 versioning | GAP-07/09; first deploy + drill | DT (+HU merge) |
| 5 — governance | B-21 ADR index, B-22 terminology registry, B-23 trust ledger | numbering/terminology durability | HU + CI + DT |
| 6 — optional expansion | B-24 L4 docs-only fast lane (ceiling frozen) | — | HU decision at SI-4 |

---

## 10. Failure scenarios (order: ≥25) — delivered: 32

`docs/agent9-round3/failure-scenarios.md`: **32 scenarios** (A=13 runtime/
knowledge honesty, B=10 pipeline integrity, C/D=6 deployment/rollback/state,
E=3 program-level), each with trigger, containment, required invariant,
test spec, lane, and verification label; coverage matrix vs the 10
milestones included. Reproduced-this-round scenarios: FS-02 (C05, verbatim
probe output), FS-03 (positive control confirming the `30f0dee` fix holds).

## 11. Limitations and honest residuals

1. **C07 (FS-04/M3) not re-verified this round** — labeled [P] from Round
   2.2; re-verification is AC(0) of B-02. I did not want to claim a defect
   current without running it, nor skip it silently.
2. **Legacy poisoned-memory gap (FS-30)** assessed by source trace + commit
   reading; a full legacy-store probe was not run (would require constructing
   a pre-fix store fixture — specified as B-04 AC(1)).
3. **Single-machine measurement** (§3): numbers are this sandbox's; env
   fingerprint recorded; multi-machine corroboration remains a future
   control (SIR-08 unchanged).
4. **pr/30 is a candidate, not merged truth:** all candidate-lineage claims
   (M2 fence, `30f0dee`, kind #109) are "on pr/30 `0b00b32`, unmerged";
   main remains the release baseline until a human merges.
5. **Sandbox recreation risk:** worktrees `/tmp/r3-main`, `/tmp/r3-pr30` and
   temp refs are cleaned up at round end; the §3 numbers are reproducible
   from the recorded commands + SHAs.
6. **White-box gaming limit** (SIR-01) and **candidate-execution isolation
   limit** (SIR-05) unchanged from Round 1: cost-imposed and env-level
   respectively, stated as residuals, not solved.
7. **No production code written, no tests converted, nothing merged** — per
   lane rules. The B-01 fix shape is a *specification*, including the exact
   guard condition; Agent 6 owns the implementation and its red-before/
   green-after evidence.

## 12. Evidence log (commands, exit codes; all LOCAL — no CI exists)

```text
# Live state (2026-12-04)
git fetch origin --prune                     # exit 0; origin/main=77dad38
gh pr list --state open                      # #30=0b00b32 #29=865a55c #28=c651491
                                             # #27=563f7f4 #25=7c3bce9 #16=9909988
git ls-remote --heads origin | wc -l         # 31 branches
git fetch --unshallow origin                 # shallow→full (sandbox recreation recovery)
git rev-parse --is-shallow-repository        # false
git diff --stat 8e490ef..origin/main -- arion/   # EMPTY — arion/ unchanged on main
git ls-tree -r origin/main --name-only arion/ | wc -l   # 72
git ls-tree -r pr/30 --name-only arion/ | wc -l          # 76 (+dirfs, redirects,
                                             #   goal_coverage, intents)
git show pr/30:arion/bootstrap.py | grep allowed_scopes  # line 127 unchanged
git diff origin/main..pr/30 -- arion/bootstrap.py        # EMPTY
# EVENT_KINDS counts (tuple parse): main=108, pr30=109 (+goal.work_skipped)
# exec-path sweep: only docstring negations matched (write.py/append.py) — no calls
# ADR-064 collision: git ls-tree per ref → 3 distinct 064 files (main max=063)
# .github sweep: 0 workflow files on main/#27/#29/#30/mine

# Suite re-measurement (worktrees, import-resolution proof per tree)
git worktree add /tmp/r3-main origin/main --detach
git worktree add /tmp/r3-pr30 pr/30 --detach
cd /tmp/r3-main  && python -c "import arion; print(arion.__file__)"
  # → /tmp/r3-main/arion/__init__.py   (proof: candidate tree, not the venv target)
cd /tmp/r3-pr30 && python -c "import arion; print(arion.__file__)"
  # → /tmp/r3-pr30/arion/__init__.py
python -m pytest tests --ignore=tests/smoke -o addopts="" --tb=line
  # main:  2059 passed, 1 skipped, 12 xfailed, 217s (0:03:35), exit 0
  # pr30:  2644 passed, 2 skipped, 10 xfailed, 233s (0:03:52), exit 0
  # env: Python 3.11.2, pytest 9.2.0, Linux 6.1.158+, local sandbox, sequential runs

# C05 reproduction (pr/30 tree)
python /tmp/c05_probe_r3.py
  # CASE1 guidance: ('avoid','alternative_action','prior failure (execution): FileNotFoundError: notes.txt')
  # CASE1 beliefs : ["filesystem.read/read on 'notes.txt' is not permitted by current policy"]
  # CASE2 beliefs : [same text — control, correct for a denial]
  # CASE3 guidance: None  CASE3 beliefs: []
  # C05_OPEN_ON_PR30 = True ; FIX30F0DEE_HOLDING_CASE3 = True

# In-lane corrections
git mv docs/adr/ADR-064-safe-self-improvement-boundary.md \
      docs/adr/ADR-066-safe-self-improvement-boundary.md   # + numbering note
grep -rn "ADR-064|G1–G10|gap G2" docs/self-improvement/ docs/adr/ADR-066*
  # → only the intentional numbering-note line remains
```

## 13. Order-item completion map

| # | Work item | Where delivered | Status |
|---|---|---|---|
| 1 | Audit every file in `docs/self-improvement/` | §2 (+ per-file corrections) | Done |
| 2 | Compare proposed pipeline vs current production architecture | §1.1, §2.1, architecture-r3 §1 | Done |
| 3 | Find every place a proposed patch could bypass authorization/verification | §4 (12 vectors, V-7b reproduced) | Done |
| 4 | Design isolated candidate-worktree process | architecture §5; FS-28; B-11 | Proposed-not-implemented |
| 5 | Specify patch generation→evaluation→security→approval→rollout→rollback | architecture §2–§6; lifecycle v2; B-10..B-19 | Proposed-not-implemented |
| 6 | Learning from failed experiments without false beliefs | lifecycle §3 negative-knowledge rules; FS-30/32; B-23 | Proposed-not-implemented |
| 7 | Candidates cannot overwrite stable | §8 item 7 (V-5/V-6/V-11); lifecycle invariants | Proposed-not-implemented |
| 8 | Canary + regression design | §8 item 8; FS-25/26/32; B-09/B-18/B-19 | Proposed-not-implemented |
| 9 | Hard limits (retries/resources/concurrency/rollbacks) | §8 item 9 table; architecture §5.3; FS-21/27 | Proposed-not-implemented |
| 10 | Dependencies on Agent 6 outcome/memory contracts | §5 mapping table; sequencing rule | Done (dependency analysis) |
| 11 | Remove duplicate ADR numbering + conflicting terminology | §6 (renumber + GAP rename executed; INDEX/registry = B-21/B-22) | Done in-lane; remainder proposed |
| 12 | Staged implementation plan by risk/value | §9; backlog B-01..B-24 with AC | Proposed-not-implemented |

**Deliverables:** this audit + `pipeline-architecture-r3.md` +
`patch-lifecycle-r3.md` + `failure-scenarios.md` (32 ≥ 25) +
`implementation-backlog.md` (24 items with AC) + in-package corrections
(ADR-066, GAP-xx, README Round-3 section).
