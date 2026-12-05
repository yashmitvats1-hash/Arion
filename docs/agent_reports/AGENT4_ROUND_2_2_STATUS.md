# Agent-4 — Round 2.2: Fix/Reproduce/Close status, verification, contract alignment

**Date:** 2026-12-04 · **Agent:** 4 (long-term memory) · **Round:** 2.2
"fix, reproduce, and close the false-success loop"

## Status block

| Item | Value |
| --- | --- |
| Branch point | `main@8e490ef`; **main has since moved to `77dad38`** (PR #21 merged 2026-12-04T04:53:37Z) |
| Branch / HEAD | `arena/774aeba4-arion` @ `b219596` + this round's commit |
| Pushed / PR | pushed; **no PR for this branch; nothing merged by me** |
| Freeze compliance | **zero production-code changes** (`git diff 8e490ef..HEAD -- arion/` empty). Round 2.2 rules 1–3 respected: no new autonomy, no merges, no weakening of authorization/verification/safety. |
| My role this round | Agent 4 is **not** among the named role owners (6, 14, 15, 2/3/5, 17, 20) → I execute the **"all other agents"** duty (freeze feature expansion; map prototypes to the canonical contracts; retain/discard/defer) **plus** rule 5 (coordinate ONE canonical completion + memory-promotion contract — I own the existing proposal and amended it) **plus** my established role: independent verification of others' claims. |
| Roster note | PR #30's matrix commit self-labels its author "Agent 1" (`docs/agent_reports/evidence/round21-twelve-case-matrix.txt`). The numbered roster still cannot be resolved from the repository; verification targets are file/commit-level facts. |

---

## 0. State changes since round 2.1 (verified facts, exact commands in §3)

1. **PR #21 MERGED into main** (`77dad38`, +1228 lines / 7 files:
   `ARENA_ISSUE_18_AUDIT.md`, 3× `evidence/issue18-*`,
   `scripts/audit_issue18_{controls,repro}.py`,
   `tests/test_issue18_audit_regressions.py`). This happened **after**
   PR #30's review recommended against it ("#21 superseded — do not merge
   #21 after this branch", PR #30 review §3). The 7 merged files are
   **exactly** PR #30's replacement set (overlap verified with
   `comm -12` of `gh pr view 30 --json files` vs
   `git diff --name-only 8e490ef origin/main`) → whoever integrates #30
   next must resolve those 7 files deliberately. **Integration hazard,
   not a code defect.**
2. **PR #30 head moved** `5c77a23 → 113b788` ("Add Round 2.1 twelve-case
   outcome matrix (tests and docs only)"): +`tests/test_round21_outcome_truth.py`
   (1057 lines; 24 controls + 8 strict gates + 1 meta-gate), +`evidence/round21-twelve-case-matrix.txt`,
   review §9 (twelve-case verdict table), status-block update revealing the
   branch "was later opened as PR #30 **at the maintainer's request**".
3. **No new fix branch or PR** beyond #30 exists as of this check
   (`gh pr list --state all`: #16,#21(merged),#25,#27,#28,#29,#30). Agent
   6's round-2.2 "smallest production fix" is **not yet visible**; #30's
   `30f0dee` remains the only production-fix candidate — and it is *not*
   minimal (46 commits / 89 files: containment + F01–F12 + memory fixes).

## 1. Independent verification of PR #30's matrix commit (`113b788`)

**Their claim** (evidence file + review §9): `24 passed, 8 xfailed in 3.45s`.
**My reproduction** (fresh clone at `113b788`, fresh venv, Python 3.11.2,
pytest 9.2.0): `24 passed, 8 xfailed in 3.86s` — **claim verified**.

**Analysis of their 8 open gates** — consistent with my round-2.1 open
invariants, plus vectors my reproduction had not covered:

| Their gate | My round-2.1/2.2 counterpart | New information |
| --- | --- | --- |
| `R21-C03-optional-step` | case 3 schema fact; my `test_gate_optional_step_skipped_with_required_verified` | `PlanStep(optional=True)` → `TypeError`; they encode the field name `optional` (naming collision with my earlier `required: bool = True` proposal — reconciled in contract §1.1, recommendation: `optional: bool = False`) |
| `R21-C05-permission-belief-…` | my conflation gate (`deriver.py:71–77`) | identical finding, independently reproduced (their probe belief even reads "on None" — resource-less capabilities) |
| `R21-C07-structural-verification-…` ×3 | my case 6 (HTTP-specific) | **broader**: after their `http_status_ok` fix, an empty `schema_keys` key list checks nothing, and `non_empty` passes an error-shaped `{"error":…,"status":404}` — goal COMPLETED + prefer + achievable. Verification must establish the OUTCOME, not the shape |
| `R21-C11-legacy-poisoned-episode` | my case 11 (baseless belief) | **new vector**: an episode stored in PRE-FIX format (`outcome=completed`, required step `skipped`, no `verification["skipped"]` key) still yields `prefer` — the fix gates episodes built by the *current* lifecycle, not episodes already stored |
| `R21-C11-poisoned-belief` | my baseless-provenance gate | **refinement**: a poisoned belief whose provenance *cites the legacy episode* stays active and selects `capability_verified` strategies — an empty-provenance check does not catch it |
| `R21-C12-stale-avoid-not-corrected` | my case-12 gate | identical finding; their natural flow (fail → file appears → direct-task success → third goal) shows the stale avoid (0.7) outranks the verified prefer (0.5) → goal BLOCKED. Acceptance criterion 2 ("corrected knowledge improves future decisions") is **not yet met on their branch** |
| (their passing controls C09/C10) | my cases 8/9/10 | C09 uses a **real `os._exit(86)` child-process crash** after an irreversible side effect: applied exactly once, never repeated, REQUIRED recovery row gates the goal — deeper than my vocabulary+chain facts; C10 documents "last attempt decides" with an episode-level conflict-record gap |

**My round-2.2 gate file run against their head** (copied in, run, removed):
`2 passed, 2 XPASS(strict), 4 xfailed` — my knowledge gate and restart gate
**XPASS on their tree** (their fix verified through my *natural, unseeded*
flows); my task-level, denial-replan, optional-schema, and legacy-poison
gates stay red there — matching their own gate registry exactly.

## 2. My round-2.2 deliverables

### 2.1 `tests/test_agent4_round22_outcome_semantics.py` (new; 8 tests)

2 positive controls + 6 strict-xfail desired-invariant gates, preferring
**natural flows** (nothing seeded except the legacy-poison case, which is
by definition about pre-existing poisoned memory):

| Test | Round-2.2 case | Baseline | PR #30 head |
| --- | --- | --- | --- |
| `control_memory_off_natural_cycles_always_execute` | 13 | pass | pass |
| `control_later_verified_success_retains_failure_history` | 12 (history half) | pass | pass |
| `gate_natural_multi_cycle_skip_must_not_complete_task` | 1+5+15 | xfail (task COMPLETED with skipped steps, cycles 2 AND 3) | xfail (goal BLOCKED; task still COMPLETED) |
| `gate_natural_multi_cycle_skip_must_not_teach_success` | 15 (knowledge) | xfail (prefer + achievable 0.675/0.9) | **XPASS — fix verified** |
| `gate_false_knowledge_must_not_survive_restart` | 14 | xfail (false belief durable) | **XPASS — fix verified** |
| `gate_denial_followed_by_replanning_must_not_complete` | 4 | xfail (denial→skip→COMPLETED) | xfail (task-level) |
| `gate_optional_step_skipped_with_required_verified` | 3 | xfail (`TypeError: PlanStep … 'optional'`) | xfail (same) |
| `gate_legacy_poisoned_episode_must_not_yield_prefer` | 11 | xfail (prefer from stored outcome field) | xfail (their own gate agrees) |

Baseline run: **2 passed, 6 xfailed in 0.80s**; every gate verified
(`--runxfail`) to fail for its intended reason.

### 2.2 Fifteen-case coverage map (round-2.2 required regressions)

| # | Required case | Permanent coverage |
| --- | --- | --- |
| 1 | all required steps skipped | outcome-truth gates ×2; round-2.2 multi-cycle gate; R-01 gate 3 |
| 2 | some required steps skipped | outcome-truth `…partial_required_skip…` gate; repro case 2 |
| 3 | optional skip, all required verified | round-2.2 optional gate (schema + semantics); repro case 3 |
| 4 | denial then replanning | round-2.2 denial-replan gate; outcome-truth denial control |
| 5 | capability failure then replanning | round-2.2 multi-cycle gate (natural failure chain); conflation gate |
| 6 | HTTP 500 valid body | outcome-truth `…http_500…` gate (red on baseline; XPASS on #30) |
| 7 | unverifiable outcome | R-01 gates ×3; lifecycle unverifiable consumer |
| 8 | interrupted before required step | outcome-truth interruption control (restart arm) |
| 9 | crash/recovery IN_DOUBT | outcome-truth fence control + vocabulary facts; #30 C09 real-crash control (theirs) |
| 10 | conflicting terminal outcomes | outcome-truth contradiction gate; #30 C10 (theirs) |
| 11 | poisoned positive guidance | outcome-truth baseless-provenance gate; **round-2.2 legacy-poison gate**; #30 C11 ×2 (theirs) |
| 12 | later success updates evidence, history kept | **round-2.2 history control**; outcome-truth stale-avoid gate; #30 C12 ×3 (theirs) |
| 13 | memory disabled vs enabled | **round-2.2 memory-off control**; every repro case has an OFF arm |
| 14 | restart and recovery | outcome-truth interruption control; **round-2.2 restart-belief gate** |
| 15 | multi-cycle failure→skip | **round-2.2 natural multi-cycle gates ×2** (unseeded) |

### 2.3 Canonical contract coordination (rule 5)

Amendments to `docs/agent-4-long-term-memory/11-outcome-truth-contract.md`
(this round; proposal-only, still registry-pending, no ADR number):

1. **§1.1 optionality naming reconciled**: `optional: bool = False`
   recommended (additive for serialized rows, fail-closed default, and
   already encoded by PR #30's C03 gate) over my earlier
   `required: bool = True`; coordinator picks ONE — both gate suites flip
   green only when field + completion semantics land together.
2. **§2 insufficient-evidence list** now uses the round-2.2 exact wording
   (nonempty response; successful model call; handled step; lack of
   exception; completion summary) **plus** the C07 structural-verification
   variant (empty key list; error-shaped observation passing `non_empty`).
3. **§3.1-E1 amended — promotion re-derives outcome from evidence** (step
   statuses + verification + audit events), never trusts the stored
   outcome field; beliefs citing such an episode inherit the rule (closes
   the legacy-poison and provenance-bearing-poison vectors).
4. **§4 updated**: four-suite gate-overlap map (their invariant suite,
   their round-2.1 matrix, my three files, main's #21 audit gates) with an
   explicit retirement rule; plus the **#21-merged conflict hazard**
   (7-file overlap set) flagged for Agent 20 / the coordinator.
5. **§5 compliance map**: +4 rows (legacy re-derivation, natural
   multi-cycle, promotion fix status per tree, optional naming) and
   per-tree verification status.

### 2.4 Prototype mapping — retain / discard / defer ("all other agents" duty)

| Artifact | Disposition | Rationale |
| --- | --- | --- |
| LTM v2 package `01`–`10` (schema, pipeline, retrieval, maintenance, provenance, storage, benchmarks, 30 test cases, threat model) | **RETAIN as target architecture; DEFER implementation** | The v2 spine (claim lifecycle, corroboration, contradiction classes, hash-chained corrections, TTL, retrieval gates) is the long-term form of contract §3; implementing it before the v1 canonical contract lands would violate rule 5. `08-benchmarks.md` B-series is the acceptance measurement for criterion 2 |
| `11-outcome-truth-contract.md` | **RETAIN; AMENDED this round** | The shared contract both fix branches must conform to (§4 reconciliation table) |
| R-01 + outcome-truth + round-2.2 gate files | **RETAIN** | Permanent, tree-agnostic coverage of cases 1–15; retire markers only when assigned fixes land |
| `scripts/agent4_round21_outcome_truth_repro.py` | **RETAIN** | Tree-agnostic 12-case harness (`ARION_ROOT`); the re-verification tool for any future tree |
| Round-1 integration review + round-2.1 report | **RETAIN as evidence** | Provenance of the false-success verdict and the PR #30 verification |
| `required: bool = True` field proposal (superseded text) | **DISCARDED as a second name** | Reconciled to `optional: bool = False` recommendation (§1.1) — one canonical name |
| v2 vector retrieval / embedding index | **DEFER** (unchanged) | Trigger criteria in `07` §6 not met |
| Consciousness / north-star material (issue #26) | **OUT OF SCOPE** (rule 6) | Engineering progress reported separately; no coupling to outcome truth |

## 3. Exact commands and results

All runs: Python 3.11.2, pytest 9.2.0, local sandbox, no CI exists.

```
# baseline (my branch, b219596 + this round's test file)
.venv/bin/python -m pytest tests/test_agent4_round22_outcome_semantics.py -v -p no:cacheprovider
  -> 2 passed, 6 xfailed in 0.80s
.venv/bin/python -m pytest tests/test_agent4_round22_outcome_semantics.py --runxfail -p no:cacheprovider
  -> every gate fails for its intended reason (TypeError / assertion transcripts in §2.1)
.venv/bin/python -m pytest --tb=short -p no:cacheprovider          # full suite
  -> 2066 passed, 2 skipped, 17 xfailed in 215.31s   (exit 0; prior full run at
     b219596: 2064 passed, 2 skipped, 11 xfailed — delta = exactly the +2
     controls +6 gates of the new file; no regressions, no collection errors)

# PR #30 head 113b788 (fresh clone /tmp/pr30, fresh venv; my files copied in, run, removed)
.venv/bin/python -m pytest tests/test_round21_outcome_truth.py -ra -p no:cacheprovider
  -> 24 passed, 8 xfailed in 3.86s   (claim "24 passed, 8 xfailed" VERIFIED)
.venv/bin/python -m pytest tests/test_agent4_round22_outcome_semantics.py -v -p no:cacheprovider
  -> 2 passed, 2 XPASS(strict) failed, 4 xfailed  (2 XPASS = fixes verified)
.venv/bin/python -m pytest --tb=line -p no:cacheprovider           # full suite at 113b788
  -> 2626 passed, 3 skipped, 8 xfailed in 237.60s     (consistent with their
     round-2.1 claim "2602 passed, 3 skipped" at 5c77a23: +24 matrix tests
     pass, +8 strict gates xfail at 113b788; zero regressions)

# state facts
gh pr list --state all --limit 15                                   # no new fix PR
git log --oneline 8e490ef..origin/main                              # 77dad38 = #21 merge
gh api repos/…/compare/5c77a23...113b788                            # matrix commit: tests+docs only
comm -12 <(#21 files on main)> <(PR #30 files)                      # 7-file overlap set
git diff 8e490ef..HEAD -- arion/                                    # EMPTY (freeze compliance)
```

## 4. Round-2.2 acceptance criteria status

| Criterion | Status |
| --- | --- |
| Original false-success chains independently reproduced **before** the fix | **MET** — rounds 2.1+2.2: 12-case harness + natural multi-cycle (unseeded); verbatim transcripts committed under `docs/agent_reports/evidence/` |
| Production fix prevents them **without weakening authorization/verification** | **PARTIAL** — #30 prevents the knowledge path and goal-level false success (my 2 XPASS gates + their 24 controls); **task-level completion truth, conflation, legacy poison, optional schema, stale-avoid remain open** (my 4 red gates + their own 8-gate registry). Authorization intact: `authz.py`/`approvals.py` byte-identical (round-2.1 diff; #30's new commit is tests/docs-only) |
| Permanent regression tests cover direct **and multi-cycle** paths | **MET** — 3 gate files of mine (R-01, outcome-truth, round-2.2) + harness; direct and natural multi-cycle |
| Memory cannot promote invalid outcomes into positive knowledge | **BASELINE: NO** (gates red, reproduced). **#30: knowledge path YES** (gates XPASS); **legacy-poison vector NO** on both trees (contract §3.1-E1 amendment specifies the fix) |
| Restart and recovery do not restore false success | **#30: YES** (restart gate XPASS; C09 real-crash control). **Baseline: NO** (gate red). Recovery fencing direction verified round-2.1 case 9 |
| Relevant security/approval/verification/recovery tests pass | full suites: see §3 (baseline `SUITE_RESULT_BASELINE`; #30 head `SUITE_RESULT_PR30`) |
| Exact branch/commit/commands/results/limitations/risks reported | this report |

**Milestone check** — "Arion must reliably distinguish what it attempted,
what it executed, what it accomplished, what it verified, and what it is
justified in learning": the *definitions* now exist in one canonical
contract; the *implementation* closes attempted-vs-accomplished at the goal
and knowledge levels on PR #30's branch, and does **not** yet close it at
the task-status level, nor for legacy-stored knowledge, on any tree.

## 5. Remaining limitations

1. Agent 6's "smallest production fix" is not yet submitted; verification
   targets are PR #30's branch (large, not minimal) and the baseline.
2. Model-backed planner/reflector paths untested (no provider configured;
   #30 open item 5 — model reflections can claim success structurally).
3. On an integrated tree (post-#30), my 2 XPASSing gates must be retired
   per convention (Agent 14's instruction: "do not leave critical fixed
   defects as strict xfails") — documented here, **not** pre-retired on
   the baseline where the defects are still live.
4. My gates pin task-level completion truth, which PR #30 deliberately does
   not change (goal-level BLOCKED only) — if the coordinator decides the
   goal-level split is sufficient, those gates must be consciously
   re-scoped, not silently dropped.
5. Roster ambiguity persists (numbered agents vs "Agent 1" self-label).
6. Line numbers cite baseline `8e490ef`; #30 shifts them (prerequisites
   4114 → 4613, etc.).
7. This round did not re-run #30's pre-`113b788` full-suite claim beyond
   the numbers in §3 (the new commit is tests/docs-only; the matrix itself
   was re-run independently).

## 6. Integration risks (for Agent 20 / the coordinator)

1. **7-file conflict set**: #21 (merged, `77dad38`) vs #30 (replacement
   versions) — must be resolved deliberately at #30 integration.
2. **Four overlapping gate suites** (§2.3 item 4) — retirement/consolidation
   plan needed before merge; retirement only when fixes land.
3. **ADR-064 three-way collision** (unchanged): #25 fencing (implemented),
   #28 self-improvement, #29 governor; central registry pending.
4. **`apply_guidance_to_steps(…, goal_description=…)`** signature on #30 —
   every guidance-applying planner must pass the goal.
5. **Optionality field naming** (`optional` vs `required`) — one canonical
   choice required (§1.1 recommendation recorded).
6. **Branch-reset hazard**: this sandbox reset my local branch to
   `8e490ef` three times; recovery is `git fetch` + verify
   `git diff --cached origin/arena/774aeba4-arion` empty + `git reset
   --hard`. The remote branch is the source of truth.