# Central Integration and Validation Round — Consolidated Report

- **Author:** Agent 9 (Arena implementation agent, branch `arena/39a8d010-arion`)
- **Date:** 2026-12-03/04 (UTC)
- **Baseline:** `main` @ `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (merge of PR #15)
- **Mission constraints honored:** no branches merged; no new autonomous subsystems; no ADR
  numbers assigned (all ADR renumbering deferred to the central registry); no other agent's
  subsystem rewritten; all existing findings, benchmark outputs, and regression tests
  preserved; overlaps identified; actual implementation distinguished from proposed
  architecture; important findings independently reproduced rather than trusted.

---

## 0. Executive summary

Six PRs are outstanding (#16, #21, #25, #27, #28, #29). Independent local verification
(§6) establishes:

1. **The issue #18 audit (PR #21) is accurate.** I re-ran its 12-case repro harness
   against a clean checkout of the baseline: **all 12 findings reproduce** (`reproduced:
   true` for F01–F12), and its suite numbers match its own claims exactly (2063 passed /
   2 skipped / 12 xfailed).
2. **PR #25 (F05/F06/F10 fixes) is green and its F10 fix demonstrably works** — verified
   by full-suite run (2204 passed / 2 skipped / 9 xfailed) *and* by direct database
   forensics of a hard-crash scenario (§9.3): the mutation intent is journaled, settled to
   `recovery`, one recovery record is durable, the goal is fenced `blocked`, and the append
   is **not** replayed.
3. **PR #27 is not an independent implementation** — it is exactly PR #25 plus one CI
   commit (`.gitignore`, `requirements-dev.lock`; `git log pr/25..pr/27` = 1 commit). Its
   suite is identical to #25's (2204 passed). It must not be merged alongside #25.
4. **PR #29's head MOVED mid-round** (`7c68303` → `8bdff5f` "Central integration review:
   close the false-success chain + consolidated report"). The new commit adds the
   false-success **learning-layer guards** (`arion/memory/{guidance,reflector}.py`), a
   9-test regression file answering the same special-priority question independently, and
   a **525-line competing consolidated report** (`docs/central-integration-review-2026-12-03.md`).
   My verification across both heads: suite green at `7c68303` (2183 passed) and at
   `8bdff5f` (2192 passed / 2 skipped excluding my file); their regression file run against
   the **baseline** is 4 failed / 5 passed — the guard is necessary (baseline mints
   `prefer` guidance + a `high`-confidence "achievable" reflection for zero-execution
   work) and effective; coexistence of both regression gates on `8bdff5f` verified
   (12 passed / 4 xfailed — **no XPASS collision**, my engine-level Part B records stay
   red). Their report labels the false-success chain "resolved this round"; my evidence
   shows only the **learning layer** is closed — engine completion semantics, episode
   outcomes, and strategy-outcome rows still record false success (their own §1.6 defers
   that question to a future ADR). Two consolidated reports now exist (§4-C7, §9.7).
   The guards still overlap the existing mutation-lock/limit machinery, bundle
   issue-#22 F03 territory into a governor PR, and claim the contested ADR-064 number.
5. **No CI has ever run on any PR.** `gh pr checks` reports "no checks reported" for
   #21/#25/#27/#29; `main` has no `.github/workflows`. Every number in this report is a
   **local run**; there is no GitHub Actions evidence for or against any branch.
6. **The special-priority question is answered: YES** — Arion can incorrectly believe it
   completed a task, retain that belief durably, and make future decisions on it. Four
   independent paths were re-derived from source and re-executed end-to-end (§9). A
   permanent regression gate now exists on this branch
   (`tests/test_false_success_memory_e2e.py`: 3 hard invariants passing + 4 strict-xfail
   defect records that must flip in the fixing PRs).
7. **Verification-environment hazard discovered (and resolved):** probes that spawn
   subprocesses (`sys.executable scripts/...`) resolve `import arion` from the *editable
   install*, not the worktree under test. Run naively, this makes PR #25/#27's F10 gate
   **falsely red** (the crash child runs unfixed baseline code). With `PYTHONPATH` pinned
   to the worktree, the gate passes. This must be designed into #27's CI lane or it will
   produce false failures (§6.3, §8-B3).

**Bottom line:** retain #21's evidence artifacts, #16's charter docs, the #21⊂#25⊂#27
stack via **#27 as the single merge vehicle** (its workflow file must be landed by a human
with `workflows` scope first — §8-B3), and #29 *split* — its resource package after
interface standardization and ADR renumbering, its false-success memory guards as early
F03 learning-layer work under issue #22 (independently verified: §6.2 #10–#12, §9.6).
Two consolidated reports now exist (mine and #29's mid-round commit); their conclusions
converge strongly and are complementary (§4-C7, §9.7) — the coordinator should adopt one
as canonical. Block all merges on the rulings in §8 (ADR registry, completion-semantics
conflict, regression-file canon, #29 split).

---

## 1. What to retain

| Item | PR / path | Verdict | Independent evidence |
|---|---|---|---|
| Issue #18 audit report + evidence JSON | #21 `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md`, `evidence/` | **Retain** (canonical defect record) | All 12 findings reproduced locally (§6.2) |
| Audit repro + controls harness | #21 `scripts/audit_issue18_{repro,controls}.py` | **Retain** (executable counterexamples; reused by #25) | 12/12 `reproduced: true` on baseline |
| Strict-xfail regression gates (audit version) | #21 `tests/test_issue18_audit_regressions.py` | **Retain as historical**; #25's reworked version is the forward-looking one (§4, conflict C1) | #21 suite: 2063 passed / 12 xfailed, matching its claims |
| F05/F06/F10 fixes + 17 new test modules (2 existing modified) | #25 (harness import `d812726` + 22 fix commits to `7c3bce9`; 23 commits total) | **Retain via #27** (stack vehicle; close as subsumed — §7) | Full suite green with package pinning: 2204 passed / 2 skipped / 9 xfailed; F10 forensics (§9.3) |
| CI lane + dependency lock | #27 (commit `563f7f4`: `.gitignore`, `requirements-dev.lock`; workflow content only in a PR comment — no workflow file in the tree, verified) | **Retain #27 as the single merge vehicle for the #21⊂#25⊃ stack**; a human with `workflows` scope must land `ci.yml` from the PR comment before merging (§8-B3) | Suite identical to #25 (2204 passed); workflow uses same-checkout editable install → not affected by the §6.3 hazard |
| Resource governor package + false-success retention guard | #29 `arion/resource/*` + `arion/memory/{guidance,reflector}.py` guards + 9+8 test modules (head moved mid-round: `7c68303` → `8bdff5f`) | **Retain with conditions, split** (§2-R2, §4-C6): package green and additive; guards are issue-#22 F03 learning-layer territory — land as a standalone cherry-pick (converges with #29-report step 3), reconcile with the B2 doctrine ruling | Suites green at both heads (2183 @ `7c68303`; 2192 @ `8bdff5f`); their regression file vs baseline: **4 failed / 5 passed**; coexistence with my gate: 12 passed / 4 xfailed (§6.2 #8/#11/#12) |
| Charter / roadmap docs | #16 `docs/PROJECT_CHARTER.md`, `AGENT_WORKSTREAMS.md`, `ROADMAP.md`, README | **Retain**, reconcile with issue #23 operating model before merge (Arena = sole implementation agent; reviewers = recommendations/specs only) | Docs-only; no code to verify |
| Self-improvement design package | #28 `docs/self-improvement/` Docs 01–07 + README | **Retain as design only** (no code); ADR number pending central registry | Docs-only, zero code/test/dep changes (verified in PR file list) |
| This round's permanent regression gate | branch `arena/39a8d010-arion` `tests/test_false_success_memory_e2e.py` | **Retain** (special-priority deliverable, §9.4) | 3 passed hard invariants + 4 strict xfails, stable across repeated runs |

## 2. What to redesign

- **R1 — Completion semantics (engine + memory contract).** The engine treats "every step
  handled" (SKIPPED counts as handled) as `TaskStatus.COMPLETED`
  (`arion/orchestration/engine.py` completion branch, ~L2998-3010), `episode_outcome_for`
  returns `"completed"` regardless of skips, and the `unverifiable` list in
  `arion/memory/lifecycle.py` covers only SUCCEEDED steps — SKIPPED work is never
  classified unverified. `tests/test_step_skipped.py` currently *pins* all-skipped →
  COMPLETED as intended semantics. Redesign target: skipped-without-execution must not
  produce `completed` episodes, `achievable` reflections, or `succeeded` strategy-outcome
  rows. **This changes pinned semantics and therefore requires a coordinator ruling
  (§8-B2) — no fix PR may change it unilaterally** (issue #23 forbids touching F01–F04
  in the current package anyway).
- **R2 — Resource authority surface (#29).** `arion/resource/governor.py` + `limits.py`
  overlap the engine's existing mutation-lock/limit machinery (`engine.py` lock sites;
  `state/store.py` lock tables). Until one authority is designated (§5-I2), two governors
  can disagree about the same resource. Redesign: governor consults/delegates to the
  existing lock registry, or is explicitly fenced out of mutation locking.
- **R3 — Model-selection authority (#29 `model_policy.py` vs `intelligence/router.py`).**
  Two model-routing/policy surfaces exist; standardize on one decision point (§5-I3).
- **R4 — Planner verification contract.** The `verification_absent` provenance flag is
  never serialized (`PlanStep.to_dict`), so a step proposed in memory *without* a
  verification policy rehydrates as explicit `non_empty` and the ADR-060 D5 fail-closed
  guard silently does not engage for it (§9.5, new finding F-NEW-1). Unreachable via
  shipped planners today (all set verification explicitly), but the guard's trigger
  surface must be closed before custom/third-party planners are trusted.
- **R5 — CI lane design (#27).** The lane must run tests with the tree's own package
  pinned for subprocess-spawning tests (`PYTHONPATH` or non-editable install); otherwise
  the F10 crash probe's child process silently runs whatever package the venv's editable
  install points at (§6.3). The lane has also never executed (§8-B3).

## 3. What must not be integrated

- **M1 — PR #27 as a merge candidate alongside #25.** Duplicate lineage (#27 = #25 + CI
  commit). Merging both duplicates history and the divergent regression-test versions
  (§4-C1). Take #25's content + #27's two CI files in one reconciled branch.
- **M2 — Any ADR-064 document as numbered.** Three PRs claim ADR-064 (#25
  in-doubt-mutation-fencing, #28 safe-self-improvement-boundary, #29
  resource-governor-budgeting). None may be merged with that number until the central
  registry allocates; I assign no numbers and renumber nothing myself (§8-B1).
- **M3 — Any change that weakens approval/sandbox/verification/audit/retry/recovery
  controls to make a gate pass** (standing constraint, issue #23). Specifically: the F10
  gate must be satisfied by the journal/fence mechanism (verified working, §9.3), not by
  loosening the probe or the fence.
- **M4 — Unilateral completion-semantics changes** (R1/§8-B2): any PR that flips
  all-skipped → COMPLETED without the coordinator ruling would silently redefine pinned
  behavior in `tests/test_step_skipped.py`.
- **M5 — #29's benchmark/demo scripts as evidence of production readiness.** They were
  not run in this round (§10, incomplete work); the package's *test* evidence is green,
  its performance claims are unverified.

## 4. Which components overlap

**Cross-PR overlaps (merge-order conflicts):**

- **C1 — Audit artifacts, #21 vs #25/#27.** #25 imports #21's harness
  (`d812726 "audit: import issue #18 adversarial audit harness (PR #21, baseline
  8e490ef)"`) and reworks `tests/test_issue18_audit_regressions.py` (+28/−5 vs #21:
  FIXED_GATES run as hard-pass tests for fixed findings; UNFIXED_GATES stay strict
  xfail). #21 has 2 commits not in #25 (the original audit commits). **Canonical version
  decision required:** recommend #25's reworked file (forward-looking gates) with #21's
  report/evidence retained as the historical record.
- **C2 — #25 vs #27.** Same file set minus `.gitignore`/`requirements-dev.lock`; identical
  suite results (2204 passed). Not independent implementations.
- **C3 — ADR-064, three-way.** #25 (in-doubt mutation fencing), #28 (safe self-improvement
  boundary), #29 (resource governor/budgeting). Registry must allocate; at most one keeps
  064.
- **C4 — `docs/agent_reports/` directory.** Created independently by #21 and #25/#27
  (different filenames; no textual conflict, but the canonical location for agent reports
  should be declared once).
- **C5 — This round's e2e gate vs #21/#25 regression files.**
  `tests/test_false_success_memory_e2e.py` (my branch) is complementary, not duplicate:
  #21/#25 gates are per-finding probe checks; mine prove the cross-layer **retention
  chain** (task → episode → reflection → guidance/belief → strategy outcome → future
  decision) through the bootstrap-wired engine. Filenames differ; no git conflict. The
  fixing PRs for F01/F03/F04/F12 must convert *both* files' xfail markers (theirs and
  mine) — coordinated via issue #22.
- **C6 — Two independent end-to-end false-success gates, two completion-semantics
  positions.** #29 ships `tests/test_false_success_regression.py` (manually wired engine,
  9 tests) answering the same special-priority question as my
  `tests/test_false_success_memory_e2e.py` (bootstrap-wired engine, 7 tests). The files
  do not collide textually, and on #29's tree both can coexist (their 9 pass; my Part B
  still xfails because #29 does not change engine completion semantics). But they encode
  **opposite doctrine on the B2 question**: #29's docstring pins "an all-SKIPPED task
  does reach terminal COMPLETED — skipped steps are terminal BY DESIGN" and confines the
  fix to the learning layer, while my Part B F03 record demands the goal not be recorded
  as completed success with zero executions. The coordinator must rule (B2); until then,
  merging #29 codifies one side of the conflict into code, comments, and tests. Also
  note #29's guards bundle issue-#22 F03 learning-layer territory into a resource-governor
  PR — a scope conflict with the bounded-work-order model (issue #23), independent of the
  doctrine question.
- **C7 — Two consolidated integration reports, one round.** PR #29's mid-round commit
  `8bdff5f` added `docs/central-integration-review-2026-12-03.md` (525 lines, Agent 11)
  answering the same eight-judgment task as my
  `docs/agent_reports/ARENA_INTEGRATION_ROUND.md`. Conclusions **converge strongly**
  (stack structure #21⊂#25⊂#27 with #27 as merge vehicle; ADR-064 ×3 blocking; no CI
  anywhere — all evidence local; #16 early; #28 design-only retain; #29 retain+renumber;
  false-success YES with learning-layer guards; residual completion-semantics question
  deferred to a future ADR) and the reports are **complementary**: each contains findings
  the other lacks (§9.7 has the full comparison). The coordinator must designate one
  canonical report (or merge them); different file paths mean no git conflict. One
  labeling divergence: their B-3 calls the false-success chain "resolved this round";
  my Part B records remain red on their head — only the learning layer is closed
  (§9.6/§9.7).

**Intra-baseline overlaps (existing architecture, for the coordinator's overlap map):**

- **Planners:** `intelligence/{planner, model_planner, plan_validator, router}.py` —
  DeterministicPlanner + ModelPlanner + validator + router; #29 adds
  `resource/model_policy.py` (R3).
- **Schedulers:** engine dispatch loop + goal-run claims (`engine.py`), cross-process
  scheduler (ADR-025/026, `scheduler_*` tables), #29 `resource/scheduling.py`.
- **Memory:** `memory/{store, guidance, reflector, lifecycle}.py` +
  `cognition/{deriver, progress}.py` — the false-success retention chain runs through all
  seven (§9.2).
- **Resources:** engine mutation locks/limits + `state/store.py` lock tables vs #29
  `arion/resource/{governor, limits, budget}.py` (R2).
- **Policy:** `orchestration/authz.py` (ResourcePolicy, boundaries) vs
  `capabilities/registry.py` (declaration taxonomy, F11 fail-open) — one authorization
  authority, one declaration authority; F11 shows the declaration side fails open.
- **Stores:** `state/store.py` SQLiteStorage (tasks/events/journal) vs
  `memory/store.py` SQLiteMemoryStore (episodes/beliefs) — two stores, one DB path
  convention; the mutation-intent journal (§9.3) lives in the state store.

## 5. Which interfaces must be standardized

- **I1 — Mutation-intent journal contract** (introduced by #25):
  `record_mutation_intent` / `list_mutation_intents(open_only=)` / `get_mutation_intent` /
  `settle_mutation_intent(outcome, recovery_id)` + the `mutation_intents` table + the
  unreadable-journal-fails-closed rule. Any future recovery/replay subsystem must use this
  contract, not a parallel one.
- **I2 — Single mutation-lock/limit authority.** Designate either the engine's existing
  lock registry or #29's governor as authoritative for mutation locking; the other must
  delegate (§4-C/R2). Interface shape to standardize: acquire/release/wait, resource
  key = `(kind, resource)`, durable waiter rows.
- **I3 — Model-selection decision point.** One component decides provider/model per step
  (`intelligence/router.py` or #29 `model_policy.py`); the other consumes the decision.
- **I4 — Verification policy taxonomy.** `KNOWN_VERIFICATION_POLICIES`
  (`non_empty`, `schema_keys`, `write_verified`, `append_verified`) + registry-authoritative
  resolution (ADR-060 D4/D5) + the serialized `verification_absent` provenance (R4/F-NEW-1).
  F04 shows `schema_keys` is shape-only and must never certify semantic success (HTTP 500).
- **I5 — Observation normalization contract** (F12): `normalize_observation` must enforce
  finite-JSON (`allow_nan=False` class of guarantees) at the capability boundary, so
  non-finite tool output cannot persist through SQLite into memory/beliefs.
- **I6 — Completion/outcome semantics contract** (R1/§8-B2): what makes a task/goal
  `completed`; what makes an episode `completed` vs `unverified`; when SKIPPED steps
  count. One documented contract consumed by engine, `memory/lifecycle.py`,
  `cognition/progress.py`, `cognition/deriver.py`, and strategy outcomes.
- **I7 — Declaration taxonomy fail-closed rule** (F11): unknown `risk`/`side_effects`
  classes must not default to "no approval / no lock" (currently `capabilities/registry.py`
  fails open; reproduced locally).
- **I8 — ADR registry.** Number allocation only; every contested ADR-064 document
  renumbers per the registry's decision (M2).
- **I9 — Test-package pinning convention for subprocess-spawning tests** (R5): any test
  or script that spawns `sys.executable` must guarantee the child imports the tree under
  test.

## 6. Tests giving independent evidence

### 6.1 Environment

All runs below are **local** in the Arena sandbox: Python 3.11.2, pytest 9.2.0,
SQLite 3.40.1, Linux 6.1.158+, zero runtime deps. **GitHub Actions provided no evidence:
`gh pr checks {21,25,27,29}` → "no checks reported" for every PR; `main` has no
`.github/workflows`.** Worktree runs used `git worktree add --detach /tmp/prNN-wt pr/NN`
(refs fetched via `git fetch origin refs/pull/NN/head`), were removed afterwards, and ran
with `PYTHONPATH=/tmp/prNN-wt` (see §6.3 for why this is load-bearing).

### 6.2 Results table (exact commands, local runs only)

| # | Tree / ref | Command (from tree root unless noted) | Result |
|---|---|---|---|
| 1 | `main` @ `8e490ef` | `.venv/bin/python -m pytest` | 2053 passed, 2 skipped, exit 0 (two prior runs; ≈222 s) |
| 2 | this branch @ `89bfecf` + new e2e file | `.venv/bin/python -m pytest` | **2056 passed, 2 skipped, 4 xfailed, exit 0** (180.26 s) |
| 3 | this branch, e2e file only | `.venv/bin/python -m pytest tests/test_false_success_memory_e2e.py -v` | 3 passed, 4 xfailed (stable ×3 runs; `--runxfail` shows all 4 fail on the target invariant assertions) |
| 4 | `pr/21` @ `1bbad35` | `.venv/bin/python -m pytest` | 2063 passed, 2 skipped, 12 xfailed (185.68 s) — **matches the audit's own claimed numbers exactly** |
| 5 | baseline worktree, audit harness | `.venv/bin/python /tmp/pr21-repro.py` (fetched from PR #21 via `gh api`) | 12 JSON lines, **`reproduced: true` for all 12 cases** (F01–F12) |
| 6 | `pr/25` @ `7c3bce9` | `PYTHONPATH=/tmp/pr25-wt .venv/bin/python -m pytest` | **2204 passed, 2 skipped, 9 xfailed** (189.39 s) — green |
| 7 | `pr/27` @ `563f7f4` | `PYTHONPATH=/tmp/pr27-wt .venv/bin/python -m pytest` | 2204 passed, 2 skipped, 9 xfailed (189.05 s) — identical to #6 |
| 8 | `pr/29` @ `7c68303` (head **moved mid-round**; superseded by #11) | `PYTHONPATH=/tmp/pr29-wt .venv/bin/python -m pytest` | **2183 passed, 2 skipped** (177.09 s) — green |
| 9 | F10 forensics | `PYTHONPATH=/tmp/pr25-wt ... audit_issue18_repro.py --case crash_append_duplicate --workdir <persistent dir>` + SQLite inspection | `reproduced: false`; `BASEA`→`BASEA` (no duplicate); `append_attempts_total: 1`; goal `blocked`; task `failed`; `mutation_recoveries` = 1 row; `mutation_intents` = 1 row settled `recovery` → `recovery_d68ece952689` |
| 10 | `pr/29` regression file vs **baseline** | `git show pr/29:tests/test_false_success_regression.py` → run in baseline tree | **4 failed / 5 passed**: all four all-skipped retention tests fail at baseline (prefer guidance minted; high-confidence "achievable" reflection; achievable belief persisted; future planning influenced); the 5 denied/refused/failed invariants pass at baseline |
| 11 | `pr/29` @ `8bdff5f` (mid-round head) — full suite + gate coexistence | worktree at `8bdff5f`, my e2e file copied in, `PYTHONPATH` pinned, full `pytest` | **2195 passed, 2 skipped, 4 xfailed** (186.98 s) = their tree green (2192 passed / 2 skipped without my file) **+ my 3 Part A passing and my 4 Part B strict-xfails still failing → no XPASS collision; both gates coexist** |
| 12 | #27 CI-lane claim inspection | `git ls-tree -r pr/27 \| grep -ci workflows` → `0`; `gh pr view 27 --json comments` → 3 workflow-mentioning comments; workflow content read from the comment | **No workflow file exists in #27's tree**; the lane lives only in a PR comment (push blocked: token lacks `workflows` scope); the proposed `ci.yml` installs editable **into the same checkout** → subprocess probes resolve the tree under test → **not affected by the §6.3 hazard** |

### 6.2a Count reconciliation with the parallel report (#29's `docs/central-integration-review-2026-12-03.md`)

The other round's report cites systematically lower counts (main "2,050"; #27 "2,210";
#29 "2,180" / "2,189"). Its commands use `pytest tests -q --ignore=tests/smoke`;
`tests/smoke/test_live_provider.py` contains exactly **5 tests**, and every discrepancy
is precisely 5: main 2055−5=2050 ✓; #27 2215 collected−5=2210 ✓; #29@`7c68303`
2185−5=2180 ✓; #29@`8bdff5f` 2194−5=2189 ✓. The two independent verification efforts
therefore agree test-for-test; only the collection scope differs. Skip arithmetic also
reconciles exactly: the baseline's 2 skips are 1 in `tests/smoke/` (live-provider env
skip) + 1 non-smoke platform skip (`tests/test_capabilities.py`, symlinks) — so
post-smoke-exclusion runs show exactly "1 skipped", matching every one of their counts.
(The other 4 smoke tests ran and passed in my environment; the whole directory is
excluded by their `--ignore` flag.)

### 6.3 The subprocess-pinning hazard (independently discovered, affects CI design)

Run **without** `PYTHONPATH`, #25/#27's full suite reports **1 failed**:
`test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]`
(deterministic; `after_crash: BASEA`, `after_restart: BASEAA`, `recovery_records: 0`).
Root cause: the F10 probe spawns a crash child via
`[sys.executable, "<tree>/scripts/audit_issue18_repro.py", ...]`; the child's
`sys.path[0]` is the *scripts* directory, so `import arion` falls through to the venv's
editable install — i.e., the **baseline package without the fix**. The child then executes
the append with no journal (confirmed: no `mutation_intents` table in the produced DB),
and the fixed resume path correctly concludes "never dispatched" and replays. With the
package pinned (§6.2 #6/#9), the journal engages and the gate passes. **Consequences:**
(i) #25/#27 are green, not red; (ii) #27's CI lane must pin the package (R5/I9) or it
will reproduce this false failure for anyone with an editable install of another checkout;
(iii) any future re-verification of crash/recovery probes must state its package-resolution
method, or results are not comparable.

**Scope of the hazard after checking #27's proposed lane (§6.2 #12):** the workflow
content posted in #27's PR comment installs editable *into the same checkout*
(`pip install --editable . --no-deps` inside the CI workspace), so subprocess probes
resolve the tree under test — the proposed CI lane is **not** affected. The hazard bites
only when reusing a venv whose editable install points at a *different* checkout (exactly
my situation when verifying PR worktrees with my workspace venv). Both the #29 report's
reproduction method (fresh venv per checkout) and #27's proposed lane avoid it; local
re-verification workflows must still pin `PYTHONPATH` or build a per-tree venv.

### 6.4 Which tests give independent evidence for which claim

- **Audit findings F01–F12 are real:** §6.2 #5 (harness re-run on baseline, 12/12) +
  #4 (audit branch's own suite shape) + my e2e file's Part B (§6.2 #3) re-proving the
  four false-success findings through the full retention chain.
- **#25's fixes work (F05/F06/F10):** #25's own 17 new test modules pass in-suite (#6),
  plus my independent F10 DB forensics (#9). F05/F06 were verified only via #25's gates
  (not adversarially re-audited this round — §10).
- **#29 does not regress the baseline:** #8 (2183 passed = baseline 2053 + ~130 tests
  from its 9 new test modules, no failures).
- **#29's memory guards are necessary AND effective:** their
  `tests/test_false_success_regression.py` run against the **baseline** tree fails 4
  all-skipped retention tests and passes 5 invariant tests (#10); on #29's own head all 9
  pass (#8). This independently corroborates the §9 false-success chain from a second
  agent's implementation.
- **#29's performance/budget claims:** **no independent evidence** — benchmark script not
  run (§10).
- **Denied/failed/unverifiable work cannot become success (current behavior):** my e2e
  Part A (#3) — 3 hard invariants passing at baseline, including the authorization-denial
  chain and the ADR-060 D5 refusal chain.

## 7. Proposed integration sequence

For the coordinator; I merge nothing. Each step names its gate.

0. **Coordinator rulings first (blocking):** ADR registry allocates numbers for the three
   contested ADR-064 documents (§8-B1); completion-semantics ruling for skipped-step
   completion (§8-B2); canonical version of `tests/test_issue18_audit_regressions.py`
   (§4-C1 — recommend #25's reworked file, #21's report as historical record).
1. **PR #16 (charter docs)** — lowest risk, docs-only; reconcile with issue #23 operating
   model in-branch. Gate: docs review.
2. **PR #21 (audit artifacts)** — zero behavior change; establishes the canonical defect
   record + harness. Gate: review only (suite already verified #4). *Alternative:* if the
   coordinator prefers, #25 already imports the harness — then #21 merges as the report
   record and #25 keeps the import commit; either order works, but not both regression
   files as live gates (C1).
3. **Merge the #21⊂#25⊂#27 stack via #27** — after a human with `workflows` scope lands
   `ci.yml` from #27's PR comment (step 0), merge **#27** as the single vehicle (it
   contains all of #25 and #21's content plus `.gitignore` + `requirements-dev.lock`;
   verified: suite 2204 passed with package pinning, F10 forensics green). **Close #21
   and #25 as subsumed** — do not merge them individually (avoids rebase churn; converges
   with the #29 report's step 2). My earlier "reconciled branch from #25" proposal is
   superseded by this simpler path; the only addition required is making the landed
   workflow's package resolution explicit (§6.3/R5 — the proposed lane already installs
   editable into the same checkout, so it is safe as posted). Gate: CI lane green on
   GitHub (first real CI evidence) + full suite green locally with pinning.
4. **Issue #22 fix work orders (F01–F04, F07–F09, F11, F12)** — each fix PR converts its
   strict-xfail gates in #25's regression file **and** my e2e Part B records to hard
   tests, and must not touch completion semantics without ruling 0-B2. My e2e file is the
   permanent end-to-end gate for the false-success class (§9.4). Gate: suites green +
   xfail→pass conversions reviewed.
5. **PR #29 (resource governor + memory guards)** — split before merge **(converges with
   the #29 report's own step 3, which proposes the guard commit as a cherry-pick candidate
   that "should not wait behind #29")**: (a) the `arion/resource/*` package merges after
   I2/I3 interface standardization and ADR renumbering (M2), with the governor delegating
   to or fenced from the existing mutation-lock authority (R2) — note the governor is not
   wired into the engine (deliberate, per its report), which defers the dual-authority
   risk (B7) rather than resolving it; (b) the `8bdff5f` guard commit
   (`memory/{guidance,reflector}.py` + `tests/test_false_success_regression.py`) is
   issue-#22 F03 learning-layer territory — cherry-pick it as a standalone early merge
   (independently verified necessary: §6.2 #10; effective: §6.2 #11) **and** convert my
   Part B F03 reflection-leg record accordingly, without waiting for ruling 0-B2 on the
   engine-level completion semantics (C6). Gate: full suite green (shape of #11) +
   single-authority review for (a) + doctrine ruling before any engine-semantics change.
6. **PR #28 (design package)** — docs-only; merges whenever the registry assigns its ADR
   number. No code to gate.

Rationale: evidence and docs before behavior changes; behavior fixes before the new
subsystem; the subsystem last because it carries the most unresolved interface overlap.

## 8. Remaining safety blockers

- **B1 — ADR-064 three-way collision (blocking merges).** #25/#27, #28, #29 each carry an
  ADR-064 document. No merge of any of the three until the central registry allocates.
  I assign no numbers and renumber nothing.
- **B2 — Completion-semantics conflict (blocking F01–F04 remediation).**
  `tests/test_step_skipped.py` pins all-skipped → `TaskStatus.COMPLETED` with zero
  executions as intended semantics (per an earlier architecture directive); the #18 audit
  F03 and my §9 investigation show this is a false-success vector. The fix must change the
  engine **and** that test **and** `memory/lifecycle.py`'s unverifiable classification —
  a semantic change only the coordinator can authorize (issue #23 currently forbids the
  active fix package from touching F01–F04).
- **B3 — No CI anywhere; #27's lane exists only as a PR comment; human action required.**
  Zero GitHub Actions evidence exists for any PR (§6.1). Root cause, established
  independently and confirmed by the #29 report: #27's `.github/workflows/ci.yml` push was
  **rejected** (the sandbox GitHub App token lacks `workflows` scope; same via the Contents
  API), and the complete locally-validated workflow content lives only in a PR comment
  (§6.2 #12). `gh run list` is empty. A human/maintainer with `workflows` scope must land
  the file before any merge can claim CI verification. The proposed lane installs editable
  into the same checkout, so it is not affected by the §6.3 hazard — but any *local*
  re-verification workflow must pin `PYTHONPATH` or build a per-tree venv, or gates will
  fail spuriously or be "fixed" by weakening them (M3).
- **B4 — F11 declaration-taxonomy fail-open (open on every branch).** Unknown
  `risk`/`side_effects` classes complete without approval and without mutation locks
  (reproduced locally, §6.2 #5). Until I7 lands, no branch may be trusted with unattended
  execution of third-party-declared capabilities.
- **B5 — F12 non-finite observations persist (open on every branch).** NaN/Infinity flow
  through `non_empty` verification into SQLite and memory (reproduced; my e2e Part B
  records it). Violates I5.
- **B6 — False-success class F01–F04 open on every branch** (reproduced 4/4; §9). The
  permanent e2e gate exists but the defects do not; until issue #22 work orders land,
  "completed" remains an unreliable success signal — the audit's own verdict (charter
  Levels 1–3 unsatisfied) stands. **Partial mitigation shipped in #29:** its learning-layer
  guards stop the all-skipped case from minting `prefer` guidance / `achievable`
  reflections / durable beliefs (verified necessary and effective, §6.2 #10, §9.6), but
  engine completion semantics (F03), postcondition checks (F01/F02), status-aware HTTP
  verification (F04), and finite-JSON observations (F12) remain open on every branch.
- **B7 — Dual resource authority risk (#29).** Until R2/I2 designates one mutation-lock
  authority, #29's governor and the engine's locks can independently decide about the same
  resource (safety-relevant: locks are an approval-adjacent control).
- **B8 — `verification_absent` serialization gap (F-NEW-1, §9.5).** Defense-in-depth:
  the ADR-060 D5 fail-closed guard cannot engage for a step whose missing verification
  never crossed a persistence boundary. Unreachable via shipped planners; must close (R4)
  before custom planners or external plan JSON are trusted.
- **B9–B12 — Blockers reported by the parallel review (#29's consolidated report), not
  independently re-verified by me, recommended for adoption into the coordinator's union
  list (§9.7):** (B9) no cost/token accounting anywhere on `main` (`cost_usd` absent;
  provider usage tokens parsed then discarded) — continuous-operation spend unbounded and
  unmeasured until #29's ledger lands; (B10) the `events` table has no prune path —
  measured growth ≈425,984 bytes/goal cycle (~1 GB/day at 2,500 goals/day), no open PR
  owns retention; (B11) `cognition/deriver.py` words every avoid-belief as "not permitted
  by current policy", misattributing execution failures to policy denials (safe direction,
  honesty gap); (B12) `docs/m9-architecture-sequencing-proposal.md:50` claims M3 runtime/
  reflection wiring "NOT complete", contradicted by `bootstrap.py` and passing wiring
  tests (stale doc). My B1–B8 and their B-1–B-8 overlap on the ADR registry (their B-1 =
  my B1), no-CI (their B-2 = my B3), the stack merge-order hazard (their B-6 = my §7
  step 3), and the false-success question (their B-3 = my B6, with the labeling divergence
  analyzed in §9.6/§9.7).

## 9. Special priority: false success → retained belief → future decisions

### 9.1 Answer

**Yes.** Verified in source at baseline `8e490ef` and re-executed end-to-end this round
(§6.2 #3/#5). Four independent paths produce a false `completed` belief that is durably
retained and demonstrably steers future decisions. The audit's verdict is correct and my
investigation extends it: the retention is not incidental — it is the designed behavior of
the memory/cognition layers operating on an unreliable completion signal.

### 9.2 The retention chain (source-verified)

1. **False completion signal.** Engine completion branch: `pending` empty →
   `TaskStatus.COMPLETED`, emits `task.completed` with `skipped_steps`, then
   `_record_memory(task)` (engine.py ~L2998-3010). SKIPPED counts as handled; zero
   capability executions required.
2. **Episode.** `memory/lifecycle.py::episode_outcome_for` → `"completed"` regardless of
   skips; the `unverifiable` list covers only SUCCEEDED steps — SKIPPED is never
   classified unverified.
3. **Reflection.** `DeterministicReflector` records the false lesson (e.g.,
   "Goal ... is achievable") at confidence `high` (reproduced: `reflection_confidence:
   high` in §6.2 #5, case `deterministic_rename`).
4. **Beliefs.** `cognition/deriver.py` derives semantic beliefs ("`cap/action` on `R` is
   achievable") from completed episodes; `cognition/progress.py` rule 8 counts skipped as
   handled → `next_action="complete"`, reason `all_work_complete` (goal-level).
5. **Future decisions.** `build_guidance_for_episode` feeds `prefer`/`avoid` guidance
   into future planning contexts (`intelligence/planner.py` L160-172;
   `model_planner.py` L182); `goal_manager.strategy_outcomes` rows with outcome
   `succeeded` feed `strategy_selector.select(...)` for future strategy choice; derived
   beliefs feed the same selection (engine.py strategy-selection block).

**Four reproducing paths** (all `reproduced: true` in §6.2 #5; retention chain asserted in
my e2e Part B, §6.2 #3):

- **F01/F02 `deterministic_rename` / `model_rename`:** rename goal, no move capability →
  planner fallback reads the source; goal `completed`, target absent, reflection `high`
  confidence "achievable".
- **F03 `memory_skip`:** required read fails; next long-horizon cycle's guidance marks it
  SKIPPED; goal `completed` with **zero executions**; episode `completed`; task history
  `[failed, completed]`.
- **F04 `http_500`:** HTTP 500 passes `schema_keys ["status","body"]` shape-only
  verification; goal `completed` as a successful fetch.
- **F12 `observation_non_finite`:** NaN/Inf tool output passes `non_empty`; goal
  `completed`; non-finite values **persist through SQLite** (`persisted_nan/persisted_inf:
  true`) into the knowledge base.

### 9.3 Independent re-verification notes

I did not trust the audit's report: I fetched its harness from PR #21 (`gh api`, head
`1bbad35`), ran all 12 cases against a clean baseline worktree (12/12 reproduced), and
built my own end-to-end tests (§9.4) that re-derive the chain through the bootstrap-wired
engine rather than the audit's probes. For the F10 fix on #25 I went one layer deeper than
its test suite: direct SQLite forensics of a hard-crash run (§6.2 #9) shows the intended
mechanism working (journal row settled to `recovery`, recovery record durable, goal fenced
`blocked`, no replay) — and exposed the package-pinning hazard (§6.3) that made the same
gate falsely red without it.

### 9.4 Permanent regression gate (delivered)

`tests/test_false_success_memory_e2e.py` (this branch; test-only, no production change):

- **Part A — hard invariants that hold at baseline (3 ordinary passing tests):**
  denied work stays denied through the whole chain (policy DENY → task FAILED → episode
  `denied` → `avoid` guidance → no `achievable` belief → no `succeeded` outcome row →
  side effect never occurred); failed work stays failed; unverifiable mutations are
  refused before any side effect (`verification.refused`, no `capability.executed`, no
  `mutation.*` events). Any future regression fails the suite here first.
- **Part B — target invariants currently violated (4 `xfail(strict=True)` defect records):**
  F03 zero-execution skip completion; F01 rename postcondition unmet; F04 HTTP 500 as
  success; F12 non-finite completion + persistence. Per issue #23's operating pattern an
  xfail is a defect record, never a product pass: when a fix lands, the test XPASSes,
  strict mode reports a FAILURE, and the fixing PR must convert the marker to a hard gate.
- **Complementarity:** #21/#25's file gates per-finding probes; this file gates the
  cross-layer retention chain (task → episode → reflection → guidance → belief → strategy
  outcome → future decision) through the real engine + memory + cognition. Both must be
  converted by the fixing PRs (§4-C5).
- **Honest-trigger documentation:** the refusal test records, in its docstring, that its
  first version (step with no verification, constructed in memory) silently executed the
  mutation — leading to F-NEW-1 (§9.5) — and uses the serialization-surviving trigger
  (unknown policy), matching the existing engine-authority test.

### 9.5 New finding from this round (not an issue #18 finding)

**F-NEW-1 — `verification_absent` does not survive serialization.** The ADR-060 D5
fail-closed guard for mutating steps is keyed on the `verification_absent` provenance
flag, which only `PlanStep.from_dict` sets; `to_dict` writes the dataclass default
(`non_empty`) as if explicit and drops the flag (pinned by
`tests/test_verification_authority.py::test_verification_absent_is_not_serialized`).
Consequence: a mutating step whose verification is genuinely *missing* at proposal time
becomes explicit `non_empty` at every persistence boundary, and D5 honours `non_empty` —
shape-only verification for a mutation. Unreachable via shipped planners (all set
verification explicitly; PlanValidator normalizes), so severity is defense-in-depth, but
it must close (R4/I4) before custom planners or externally-authored plan JSON are trusted.
Evidence: discovered while building §9.4; probe recorded in the test docstring.

### 9.6 Independent convergence: PR #29 reached the same answer and shipped a partial guard

While verifying #29 for this round I discovered it is not only a resource governor: its
author ("Agent 11", central integration review, 2026-12-03) independently asked the same
special-priority question — their `tests/test_false_success_regression.py` docstring
quotes it verbatim — and shipped a **learning-layer retention guard**:

- `arion/memory/guidance.py`: a `completed` episode with **no succeeded step** no longer
  mints `prefer` guidance (returns `None`), so zero-execution work cannot become durable
  "prior success" knowledge.
- `arion/memory/reflector.py`: an all-skipped `completed` episode reflects
  "produced no executed, verified work" at confidence `low` with a
  "do not treat this as evidence of success" recommendation, instead of
  "Goal ... is achievable" at `high`.

**My independent verification of their guard** (§6.2 #10): running their 9-test regression
file against the baseline tree gives **4 failed / 5 passed** — the four all-skipped
retention tests fail exactly as my §9.2 chain predicts (baseline mints `prefer` guidance
for a resource that never executed, reflects `high`-confidence "achievable", persists the
belief, and lets it influence a future planning context), while the five denied/refused/
failed invariants pass (matching my Part A). On #29's own head all 9 pass (#8). Two
independent implementations therefore corroborate: the defect is real, and the guard
kills the learning layer of the all-skipped path.

**What the guard does NOT fix — empirically verified on their actual head** (`8bdff5f`,
not merely inferred from the diff; §6.2 #11): coexistence run of my e2e file + their
regression file on their tree = **12 passed, 4 xfailed** — all four of my Part B records
still fail there. Engine completion semantics are unchanged (all-skipped still reaches
`COMPLETED` and `task.completed`; `episode_outcome_for` still returns `"completed"`; the
`unverifiable` list still covers only SUCCEEDED steps; strategy-outcome rows still record
`succeeded`), plus F01/F02 (postcondition-blind completion), F04 (status-blind
verification), F12 (non-finite persistence) remain open. Their gate even pins the
residual behavior as intended (`test_all_skipped_completion_is_audited_not_hidden`:
"the designed contract still holds: terminal COMPLETED"). So their B-3 "resolved this
round" is accurate **for the learning layer only** — and their own §1.6 agrees, deferring
the task-level terminal-state question to a future ADR from the central registry. That
deferred question is exactly my B2/C6: their doctrine ("completed is by design; fix the
learning layer") is one side of the coordinator's ruling; my Part B records the stricter
invariant. Both positions are now documented, testable, and reconcilable: the guard can
merge early as F03 learning-layer work under issue #22 without prejudging B2 (converges
with their step-3 cherry-pick proposal, §7 step 5).

### 9.7 Comparison of the two consolidated reports (C7)

Two agents independently produced consolidated integration reports for this round:
**theirs** — `docs/central-integration-review-2026-12-03.md` (525 lines, in #29's
`8bdff5f`) — and **mine** — this document. Comparing them is itself integration evidence:

**Convergent conclusions (independent agreement, high confidence):**

| Question | Theirs | Mine |
|---|---|---|
| False-success answer on `main` | YES, same learning-layer chain | YES, same chain (§9.2) + 3 more paths |
| PR landscape | stack #21⊂#25⊂#27; merge #27 only; close #21/#25 as subsumed | same (§7 step 3) |
| ADR-064 | ×3 collision, registry must renumber, blocking | same (B1) |
| CI | exists nowhere; `gh run list` empty; workflow push blocked on token scope; all results local | same (B3), root cause + lane-safety verified (§6.2 #12) |
| #16 / #28 | merge early / retain as design + renumber | same |
| #29 guards | land early, cherry-pick candidate, don't wait for governor | same split (§7 step 5) |
| Completion-semantics residual | defer to future ADR (§1.6), non-blocking | B2 ruling required first (stricter invariant recorded) |
| Authorization model | no open PR violates it | same (§10 boundary verification) |

**Divergence (one, labeling only):** their B-3 marks the false-success chain "resolved
this round"; mine records it partially mitigated (learning layer closed, engine/episode/
strategy layers open — demonstrated by my 4 red Part B records on their head, §9.6).
Their §1.6 concedes the residual question, so the divergence is scope-of-claim, not fact.

**Complementary findings — theirs, not in mine (adopted as B9–B12 + §9.7 notes):** cost
accounting absent on `main` (`cost_usd` verified absent; provider usage tokens parsed then
discarded — B9); `events` table retention unowned, ~425,984 bytes/goal-cycle measured —
B10); deriver avoid-belief wording misattributes execution failures to policy (B11);
stale `m9-architecture-sequencing-proposal.md` claim (B12); "policy"/"scheduler"/
"resource" vocabulary collisions; plan-schema vs cache-schema versioning convention.
**Complementary findings — mine, not in theirs:** F-NEW-1 (`verification_absent`
serialization gap, §9.5); the subprocess package-pinning false-red hazard with a worked
demonstration (§6.3); F10 fix verification at the database level (§6.2 #9); the 12/12
baseline re-run of the audit harness (§6.2 #5 — their table cites their own engine probe,
not the full 12-case re-run); their regression file proven necessary against baseline
(4F/5P, §6.2 #10); gate-coexistence proof (no XPASS collision, §6.2 #11); the Part B
engine-level records for F01/F04/F12 that remain open on their head.

**Recommendation:** the coordinator should adopt the **union** of both reports as the
canonical record (or designate one and annex the other). No factual contradiction remains
unresolved beyond the B-3/B2 labeling scope, which the B2 ruling settles.

## 10. Self-report (required fields)

- **Exact baseline commit:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`, merge of
  PR #15). All local verification in §6.2 ran against this tree or worktrees of PR heads
  based on it.
- **Branch + latest commit containing my work:** branch `arena/39a8d010-arion`;
  design-package commit `89bfecf` (pushed; PR #28); this round adds three commits on top:
  the permanent regression gate (`tests/test_false_success_memory_e2e.py`, `0386604`),
  this report (`a6a2017`), and the report update absorbing PR #29's mid-round head move
  (this commit). Exact SHAs: see `git log origin/arena/39a8d010-arion`.
- **Pushed? PR exists?** Pushed to `origin/arena/39a8d010-arion`; PR **#28** is open
  (`pr_open`). Note for the coordinator: PR #28 was opened as design-only; this round's
  commits are additive (test + report, no production code) and separable if a docs-only
  PR is preferred.
- **Dependencies on other agents' work:** none of my artifacts require another branch to
  function. My e2e Part B *documents* issue #18 findings (F01/F03/F04/F12) as defect
  records and references PR #21/#25 artifacts, but imports nothing from them. **Live
  dependency note:** PR #29's head moved mid-round (`7c68303` → `8bdff5f`, pushed while
  this report was being written); my evidence covers both heads (§6.2 #8/#11), and
  #29's author separately produced a consolidated report (§4-C7, §9.7) whose conclusions
  I compared against mine. The §7 sequence assumes the coordinator's rulings
  (B1/B2/C1) before merges — process dependencies, not code dependencies.
- **Overlapping/conflicting interfaces:** C1 (regression-file versions #21 vs #25/#27),
  C3/M2 (ADR-064 ×3), C5 (my e2e gates vs theirs — complementary, both must convert),
  C6 (two e2e false-success gates with opposite B2 doctrine — coexistence verified, no
  XPASS collision), C7 (two consolidated reports — union recommended, §9.7),
  I1–I9 (§5), B7 (#29 governor vs engine locks), B2 (completion semantics vs
  `tests/test_step_skipped.py`).
- **Authorization/approval boundary preservation — verified:** this round changed no
  production code, policy, capability, or test of another agent. My e2e Part A *asserts*
  the boundaries hold (denial chain end-to-end; refusal precedes execution; no
  `mutation.*` events). The audit harness ran against disposable `tempfile`
  workdirs only. PR worktrees were read-only test runs and were removed; no branch was
  merged, rebased, or modified; no push to any branch but my own.
- **Test results, exact commands, local vs GitHub Actions:** §6.1–§6.2. **All results are
  local runs. GitHub Actions produced zero evidence for every PR** ("no checks reported";
  no workflows on `main`).
- **Incomplete work / unverified claims:**
  - #29's benchmark script (`scripts/benchmark_agent11_resources.py`) and demo were **not
    run**; its performance/budget claims are unverified (M5).
  - #25's F05/F06 fixes were verified only through its own test modules (green in-suite);
    I did not adversarially re-audit them beyond the F10 forensics.
  - #16's docs were not reconciled line-by-line with issue #23 (flagged in §1).
  - #29's `model_policy.py` vs `intelligence/router.py` overlap (R3/I3) was mapped, not
    deep-audited; #25/#27's and #29's ADR *content* was not reviewed beyond the number
    collision (M2).
  - The wall-clock flake flagged by the audit (`test_cross_goal_concurrency.py`, hard-coded
    <0.45 s threshold) was not re-exercised this round; both #25 and #29 suite runs passed
    it, but flake risk remains for slow CI runners.
  - F-NEW-1 (§9.5) is proven by construction (probe + code reading); I did not build a
    hostile custom planner beyond that probe.
  - #29's memory guards were verified by reading their diff and running their regression
    file against baseline (4F/5P) and their head (green); I did not adversarially probe
    their edge cases — e.g., partially-skipped episodes (some succeeded + some skipped
    steps) still reflect "achievable" at high confidence under their guard, which may or
    may not satisfy the B2 ruling.
- **Retain / redesign / discard recommendation (per PR):** #21 **retain**; #16 **retain**
  (reconcile docs); #28 **retain as design** (renumber per registry); #25 **retain** (fix
  lineage base); #27 **retain two CI files only, do not merge the branch** (fold into
  #25's lineage with pinning fix); #29 **split and retain** — resource package pending
  R2/R3 standardization + ADR renumber; memory guards + their regression file **retain as
  early F03 learning-layer work under issue #22** (independently verified necessary and
  effective, §9.6) but reconcile with the B2 doctrine ruling and re-issue as a bounded PR
  rather than merging inside the governor; this round's e2e gate **retain**.
  **Discard: nothing outright.**

---

### Addendum — reproduction commands for this report's key claims

```bash
# 1. Baseline suite (my branch, before this round's files)
git checkout 8e490ef && python -m pytest            # 2053 passed, 2 skipped

# 2. This round's gate
python -m pytest tests/test_false_success_memory_e2e.py -v
#    -> 3 passed, 4 xfailed (strict); --runxfail shows the 4 invariant failures

# 3. Audit harness, independent re-run (fetch from PR #21 head 1bbad35)
gh api repos/yashmitvats1-hash/Arion/contents/scripts/audit_issue18_repro.py?ref=1bbad35 \
  --jq .content | base64 -d > /tmp/pr21-repro.py
python /tmp/pr21-repro.py                            # 12 cases, all reproduced: true

# 4. PR branch suites (MANDATORY: pin the package for subprocess-spawning tests)
git fetch origin refs/pull/25/head:refs/remotes/pr/25
git worktree add --detach /tmp/pr25-wt pr/25
cd /tmp/pr25-wt && PYTHONPATH=/tmp/pr25-wt python -m pytest   # 2204 passed, 2 skipped, 9 xfailed
#    Without PYTHONPATH the F10 gate FAILS SPURIOUSLY (editable-install shadowing, §6.3).

# 5. F10 forensics (the fix working, at the database level)
PYTHONPATH=/tmp/pr25-wt python scripts/audit_issue18_repro.py \
  --case crash_append_duplicate --workdir /tmp/f10-diag2
#    -> reproduced: false; goal blocked; recovery_records: 1; mutation_intents settled 'recovery'
```
