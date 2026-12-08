# Agent-11 — Round 2.2: canonical-contract mapping, #30 audit, keep/discard/defer

Date: 2026-12-04 (UTC) · Branch: `arena/9ec54f5d-arion` @ `2b20fc7` · PR: #29
Directive: "ARION — ROUND 2.2: FIX, REPRODUCE, AND CLOSE THE FALSE-SUCCESS LOOP"
Agent-11 role (§ role-specific work, "All other agents"): *freeze feature
expansion; map current prototypes to the canonical contracts; identify what
should be retained, discarded, or deferred.*

This round changes **documentation only** on this branch — no production
code, no test changes, no merges (rules 1–6 honored). A third workspace
rollback was observed and recovered losslessly (`git fetch` + `reset --mixed`;
worktree verified identical to `origin/arena/9ec54f5d-arion` before work
began; `.venv` recreated).

---

## 1. Landscape changes since Round 2.1

- **`main` moved**: `8e490ef` → `77dad38` (PR #21, the issue-18 audit, was
  merged). All Round-1/2.1 baselines in this repo's docs referred to
  `8e490ef`; treat `77dad38` as the current baseline for new audits.
- **PR #30 opened** (`arena/851b650e-arion` @ `113b788`, 91 files,
  +17,212/−168): "Remediate audit findings F01–F04, F07–F09, F11, F12 and
  close both false-success paths (issue #22)". It is explicitly **not a
  merge request** — it is the remediation candidate for independent review,
  and it is where the canonical completion/memory-promotion semantics for
  this round now concretely live. It contains the #25 stack (F05/F06/F10),
  the F03 skipped-work fix, the F04 HTTP-status fix, the Path-A/Path-B
  false-success fixes (commit `30f0dee`), its own Round-2.1 twelve-case
  matrix (24 pass + 8 strict-xfail gates registered in
  `ROUND21_UNFIXED_GATES`), and a consolidated integration review doc.
- **#30's PR body claims about #29 are stale**: "*#28, #29, #16 —
  untouched; zero file overlap*" is **incorrect as of `8bdff5f`**.
  Measured file-level overlap between `8e490ef..2b20fc7` (31 files) and
  `8e490ef..113b788` (91 files): **exactly two files** —
  `arion/memory/guidance.py` and `arion/memory/reflector.py`. See §3.

## 2. Independent validation of #30 (Agent-11 audit, all LOCAL)

Method: clean-venv git worktree at #30's exact head `113b788`
(`git fetch origin pull/30/head` + `worktree add --detach`), my Round-1
and Round-2.1 suites copied in as scratch files (never committed to any
branch), plus direct engine probes. Python 3.11.2, pytest 9.2.0, Linux
x86-64. No CI exists; `gh run list` remains empty.

### 2.1 Their headline claims reproduce

| Claim (PR #30 body) | My reproduction at `113b788` |
|---|---|
| Round-2.1 matrix: 24 passed, 8 xfailed (strict) | `tests/test_round21_outcome_truth.py` → 24 pass + 8 x ✓ |
| False-success invariant: 28 passed | `tests/test_false_success_memory_invariant.py` → 28 pass ✓ |
| F03 skipped-work suite (18), F04 HTTP-status suite (31) | both files → 18 pass, 31 pass ✓ |

### 2.2 My independent tripwires fire exactly as designed

- **D-2 (HTTP unsuccessful status → verified success)**: my Round-2.1
  strict-xfail marker `test_case06_http_unsuccessful_status_must_not_be_success`
  → **XPASS(strict)** at #30's head. The F04 fix is real and an independent
  marker detects it. This is the conversion signal Agent 14 needs.
- **D-1 (all-skipped task reports COMPLETED)**: my marker
  `test_case01_all_skipped_must_not_report_completion` → **still XFAIL** at
  #30's head. Confirmed by direct probe: an all-skipped run through
  `run_task` still yields `task.status == completed`. #30 deliberately
  fixes the *goal* and *knowledge* layers instead: the goal path durably
  BLOCKS with a `work_skipped` blocker (`engine.py:2378-2391`, asserted by
  their `test_f03_skipped_work.py` → `GoalStatus.BLOCKED`), and the episode
  is reclassified. **The directive's task-level sentence ("A task may only
  be marked successful when its required work has actually executed…") is
  therefore NOT yet satisfied at task-status level by #30** — consistent
  with #30's own open items #4/#8 and gate R21-C03. This must be stated
  plainly in any "defect closed" claim (acceptance criterion: report
  remaining limitations).

### 2.3 All-skipped through #30's canonical semantics (my probe)

```text
task.status      = completed          (task layer unchanged — see 2.2)
step statuses    = ['skipped']
episode.outcome  = failed             (reclassified; typed failure)
failures         = [(0, 'skipped_work', 'no safe alternative ...')]
guidance         = []                 (no prefer AND no avoid — clean)
reflection       = "Goal ... was not achieved: the task ended with
                   skipped_work work." (confidence medium)
beliefs          = [honest procedural lesson only — no "is achievable"]
goal path        = BLOCKED with work_skipped blocker (their f03 suite)
```

The knowledge layer is closed for this path: no positive guidance, no
achievable belief, honest reflection, durable goal block. This is **stronger
than my Round-1 guard** (which kept the episode outcome `completed` and
made only the reflection/guidance honest).

### 2.4 Over-blocking impact — concrete evidence for gates R21-C03/C12

A task with **one guidance-skipped step beside one genuinely executed and
verified step** (read `notes.txt`, `verification.passed=[1]`):

```text
task.status     = completed   (steps: skipped + succeeded)
episode.outcome = failed
guidance        = []          (NO prefer for the real success)
belief          = "Goal ... was not achieved: the task ended with
                   skipped_work work."
```

A real, verified success teaches **nothing positive** and the goal is
recorded as *not achieved* — because every step is currently required
(gate R21-C03: "there is no optional/required step distinction"). This is
the impact evidence for directive cases 3 and 12 ("a later genuine success
correctly updating the evidence without erasing historical failures") and
for Agent 15's red-team chains. It is a **registered open gate, not a new
defect** — but it means the current canonical candidate over-corrects
positive knowledge whenever any skip co-occurs.

### 2.5 My case-11 counterexample sharpens gate R21-C11

My Round-2.1 test `test_case11_legacy_zero_success_episode_cannot_mint_prefer`
(a legacy hand-built `completed` episode, all steps skipped,
`verification={}` — exactly the shape pre-fix engines wrote) **FAILS at
#30's head**: #30's completed-branch guard checks
`episode.verification["skipped"/"unverifiable"]`, and the remaining
`_first_resource` fallback then mints `prefer` for the never-executed
resource. #30 registers the general problem ("knowledge already in memory
is never re-validated", gate R21-C11) but its derivation-layer guard has
this hole for episodes without the new verification keys. **Smallest
canonical extension** (for the assigned implementer): in the completed
branch, require positive succeeded-evidence (e.g., my Round-1
`plan_summary` check, or drop the `_first_resource` fallback when no step
succeeded). Until then, legacy poisoned episodes still promote.

### 2.6 My Round-1 gate suite at #30's head: 6/9 pass, 3 fail on VOCABULARY

`tests/test_false_success_regression.py` at `113b788`: the denied,
verification-failed, verification-refused, partial-belief, and
fail-closed gates pass unchanged. Three fail **only because they encode my
Round-1 vocabulary**, not #30's canonical semantics:

| Gate | Why it fails at #30 | Conversion (Agent 14) |
|---|---|---|
| `test_all_skipped_never_mints_prefer_guidance` | asserts episode outcome `completed`; canonical reclassifies to `failed` | assert outcome ∈ {failed} and no prefer — the safety property is identical and STRONGER |
| `test_all_skipped_reflection_never_claims_success` | asserts my reflection wording ("no executed, verified work", confidence low) | assert wording-agnostic honesty: lesson does not claim achievement; no "reuse"-style recommendation; confidence not high |
| `test_partial_skip_prefer_names_only_the_executed_success` | canonical semantics currently yields NO prefer beside any skip (§2.4) | split: (a) honest-negative half passes now; (b) positive-knowledge half re-lands when C03 fixes required/optional |

**Rule 4 honored**: these are isolated-suite results, not proof of
system-wide correctness; #30's own full-suite evidence (2,637 collected,
2,626 pass, 3 skip, 8 strict-xfail, exit 0 at `113b788`) is their claim,
reproduced here only at the file level above.

## 3. Conflict and coordination matrix (input for Agent 20)

| Pair | State | Evidence |
|---|---|---|
| #30 vs `main`@`77dad38` | **CONFLICTING / DIRTY** | GitHub API. Cause: #21 merged into main *under* #30's base; #30 carries "fixed-gate versions" of #21's 7 files and its body says "Do not merge #21 after this branch" — but #21 merged anyway. #30 needs a conflict-resolution pass against current main before it can merge. |
| #29 (mine) vs `main` | MERGEABLE / CLEAN | GitHub API. My 31 files do not intersect main's new #21 files. |
| #29 vs #30 | **2-file overlap**: `arion/memory/guidance.py` (textual CONFLICT — verified by local merge-tree at fetched heads) and `arion/memory/reflector.py` (textual auto-merge; semantically complementary). Local git is a shallow clone (merge-tree refuses merge-commit ancestry), so GitHub-side pairwise status is unavailable; the file-level intersection above is the authoritative measure. |
| #30's claim "#29 untouched; zero file overlap" | **Incorrect as of `8bdff5f`** | measurement above |

Layer comparison of the two independent false-success fixes (needed to
resolve the overlap canonically — rule 5):

| Layer | #30 (`30f0dee`) | My `8bdff5f` | Assessment |
|---|---|---|---|
| Episode outcome derivation | COMPLETED-with-skipped/unverifiable → `failed` + typed categories | kept `completed`, made knowledge honest | **#30 stronger** — adopt as canonical |
| Guidance completed-branch guard | `verification` dict check (`skipped`/`unverifiable` keys); `_first_resource` fallback remains | plan_summary succeeded-evidence check; no fallback without success | **complementary** — #30 misses hand-built/legacy episodes (my case-11, §2.5); mine misses their unverifiable-bucket signal. Canonical fix = both checks |
| Reflector zero-execution honesty | new `not_executed` sub-branch under `failed` outcome; completed branch unchanged | completed branch rewritten for zero-execution honesty | **complementary** — mine still guards hand-built `completed` episodes that never pass through outcome reclassification |
| Goal layer | durable `work_skipped` blocker (goal path) | none | **#30 only** |
| Task status | unchanged (COMPLETED) | unchanged | both leave directive's task-level sentence open (their items #4/#8, gate C03) |

## 4. Canonical outcome-contract mapping (directive §"Required outcome semantics" ↔ #30 ↔ governor)

| Contract outcome | Where it lives in #30 @ `113b788` | Gap / note |
|---|---|---|
| SUCCEEDED | `StepStatus.SUCCEEDED` only after authoritative `_verify`; F04 makes HTTP status semantic; F02 adds goal-level coverage validation | gate C07: structural policies still accept error-shaped observations; `schema_keys` with no keys checks nothing |
| SKIPPED | `StepStatus.SKIPPED` + typed `skipped_work` failure + episode reclassification + durable goal `work_skipped` blocker | task status still COMPLETED; **no required/optional distinction** (gate C03) — every step is required today, so any skip over-blocks positive knowledge (§2.4) |
| DENIED | episode `denied` (denial events + FAILED task); guidance `avoid/defer` | belief layer still re-conflates denial with execution failure (gate C05 = my B-7) |
| FAILED | step/task FAILED + `avoid/alternative_action` guidance; recovery-required fence (ADR-020) | sound |
| UNVERIFIABLE | `verification.unverifiable` bucket; COMPLETED-with-unverifiable reclassified `failed` | no step-level status; guidance/belief consumers still don't read the bucket directly; C07 structural gap above |
| IN_DOUBT | #25's F10 durable mutation-intent journal + in-doubt fencing (contained in #30; `F10_CRASH_RECOVERY_VERIFICATION.md`; their matrix C09 passes incl. a real `os._exit` crash test) | adopt as canonical IN_DOUBT semantics |
| NOT_RUN | **still absent** | the only producer today is memory-guidance skipping. The governor's coordination refusals (budget/PAUSED/retry/experiment limits) need this class: never SUCCEEDED, never FAILED, never a guidance/belief source in either direction |

**Required vs optional**: #30 treats all steps as required (gate C03,
`PlanStep` has no field). The directive requires the distinction; it is a
schema + predicate change and belongs to the assigned engine-fix task, not
to this branch.

## 5. Keep / discard / defer — Agent-11 prototype and commits

### KEEP (frozen)

- **`arion/resource/` governor package** — unchanged, unwired, expansion
  frozen. Mapping to the canonical contract: governor refusals become the
  NOT_RUN class (§4); `Dimension.COST_USD`/`BudgetLedger` remains the
  first-mover cost-ledger interface (main still has no `cost_usd`);
  `BoundedTTLCache` stays a separate durability class from the memory
  store. The governor never grants, denies, or bypasses authorization
  (coordination ≠ authorization ≠ memory) and **never emits guidance or
  beliefs** — a budget exhaustion says nothing about whether the action
  would have worked, in either direction.
- **Round-1 report + central review + Round-2.1 doc/tests** — evidence
  trail; preserved per rule.

### REVISE (coordinate, do not unilateralize)

- **My Round-1 memory guards (`8bdff5f` hunks)**: #30's layers are the
  stronger canonical backbone (episode reclassification + goal blocker).
  Recommendation to the center: resolve the 2-file overlap by **adopting
  #30 as canonical and folding my two complementary extensions into it**
  as small patches: (a) succeeded-evidence requirement in the guidance
  completed-branch (closes the §2.5/C11 derivation hole), (b) reflector
  zero-execution honesty for hand-built/legacy `completed` episodes.
  My 9-test gate then gets **re-expressed in canonical vocabulary** — that
  conversion is Agent 14's assigned work and I have not done it
  unilaterally; §2.6 is the conversion list.
- If the center instead rules that #30 alone is canonical and my guard
  commits are redundant, the fallback is to **discard the `8bdff5f`
  memory hunks** (keeping the report + gate file) — but only after the §2.5
  extension lands, or legacy poisoned episodes keep promoting.

### DEFER

- **Governor engine wiring** — blocked on: C03 (required/optional schema),
  the NOT_RUN outcome class, task-level completion semantics (their open
  items #4/#8), ADR renumbering (my ADR-064 vs #30's ADR-064-in-doubt),
  and the events-retention owner (Round-1 blocker B-5).
- **Contradiction handling / avoid-lifting (gate C12)** — Agent 17's
  investigation; the governor's avoid-side interactions depend on it.

### DISCARD

- Nothing yet. The only discard candidate (my memory-guard hunks) is
  conditional on the §3 resolution above.

## 6. Handoffs

- **Agent 14** (validate fix, convert xfails): D-2 marker is conversion-
  ready (§2.2 XPASS evidence); D-1 marker must stay until the task-level
  fix lands; my three Round-1 gates need the §2.6 vocabulary conversion;
  #30's own `ROUND21_UNFIXED_GATES` (C03/C05/C07/C11/C12) follow the same
  convention as `UNFIXED_GATES` in `test_issue18_audit_regressions.py`.
- **Agent 15** (red-team): §2.4 partial-skip impact and §2.5 legacy
  counterexample are ready-made chain seeds; multi-cycle chains
  (fail→replan→skip→COMPLETED→blocked goal) should be run through the
  goal path (`run_goal`), where the `work_skipped` blocker lives — my
  probes used `run_task`, which bypasses it (call-path caveat, rule 4).
- **Agent 17**: C05 (deriver wording) = my Round-1 B-7; C12 (avoid never
  lifted) interacts with §2.4 — a skip-derived "not achieved" lesson
  currently out-weights real verified success in durable memory.
- **Agent 20** (audit vs current baseline): §3 matrix; note main moved to
  `77dad38` after #30's base; #30 must be re-resolved against it; verify
  call paths (`run_task` vs `run_goal` asymmetry above); #30's "#29 zero
  overlap" claim needs correcting in its body.

## 7. Remaining unverified assumptions

1. All #30 results here are LOCAL at `113b788`; no CI exists (unchanged
   from Round 2.1 blocker B-2).
2. My probes exercised `run_task`; the goal-path blocker semantics were
   verified only through #30's own f03 suite assertions.
3. The shallow clone prevents full-history merge computation locally;
   pairwise #29-vs-#30 status rests on file-level intersection + one
   successful merge-tree run, not GitHub's server verdict.
4. #30's full-suite numbers (2,637/2,626/3/8) are their claim; I reproduced
   only the file-level subsets in §2.1.
5. Governor overhead/cost figures remain simulated-pricing results
   (Round-2.1 assumptions H.3.1–H.3.4 stand).

## 8. Evidence appendix (all commands local)

```bash
# recovery after rollback #3
git fetch origin arena/9ec54f5d-arion && git reset --mixed origin/arena/9ec54f5d-arion

# #30 audit worktree (scratch; removed after the round)
git fetch origin pull/30/head
git worktree add --detach /tmp/wt30 FETCH_HEAD        # 113b788
cd /tmp/wt30 && python3 -m venv .venv && .venv/bin/pip install -q -e ".[dev]"
.venv/bin/python -m pytest tests/test_round21_outcome_truth.py -q          # 24 pass, 8 xfail
.venv/bin/python -m pytest tests/test_false_success_memory_invariant.py -q # 28 pass
.venv/bin/python -m pytest tests/test_f03_skipped_work.py tests/test_f04_http_status_verification.py -q  # 49 pass
# my suites copied in as scratch (never committed):
.venv/bin/python -m pytest tests/test_false_success_regression.py -q       # 6 pass, 3 fail (vocabulary, §2.6)
.venv/bin/python -m pytest tests/test_round21_outcome_contract.py -ra      # D-2 XPASS(strict), D-1 XFAIL, case-11 fail (§2.5)

# conflict measurements
git diff --name-only 8e490ef 2b20fc7 | sort   # my 31 files
git diff --name-only 8e490ef 113b788 | sort   # #30's 91 files  -> overlap: guidance.py, reflector.py
gh pr view 30 --json mergeable,mergeStateStatus   # CONFLICTING / DIRTY (vs main@77dad38)
gh pr view 29 --json mergeable,mergeStateStatus   # MERGEABLE / CLEAN
```