# Round 2.2 — Agent 17 Validation Report

**Role:** verify (1) skipped/unverifiable outcomes cannot create false
achievability beliefs, (2) execution errors do not become permission-denial
beliefs.
**My branch:** `arena/640c8b53-arion`, HEAD `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
(work uncommitted, not pushed, no PR).
**Candidate validated:** PR #30, branch `arena/851b650e-arion`, head
`113b788ff6edb4a64d45cff3b113311a730c575a`.
**Date:** 2026-12-03

## Verdict on my two guarantees

| guarantee | baseline `8e490ef` | PR #30 `113b788f` | status |
|---|---|---|---|
| **1.** skipped / unverifiable → no false achievability belief | **violated** | **holds** | **FIXED for fresh execution** |
| **1b.** same, for **legacy poisoned memory** | violated | **still violated** | **OPEN** |
| **2.** execution error → no permission-denial belief | **violated** | **still violated** | **OPEN** |

I did not take the PR description's word for any of this. Every number below
comes from running my own gates and probes against an extracted tree.

## What changed upstream since round 2.1

- **`main` moved**: `8e490ef` → `77dad38ed05e4992a471f86c205a626e96ab81a0`.
  PR #21 was **merged** on 2026-12-04T04:53:37Z. My branch is still on the old
  baseline; I did not switch, rebase or merge.
- **PR #30 opened** (+17,212/−168, 26 production files) — the remediation
  candidate for F01–F04, F07–F09, F11, F12 and both false-success paths.
- PR #29 moved again to `2b20fc71bd`; PR #28 to `151d37030d`.

## Independent validation method

No branch switched, created or merged. Read-only extraction:

```bash
git fetch origin refs/heads/main:refs/remotes/origin/main \
                 refs/heads/arena/851b650e-arion:refs/remotes/origin/arena/851b650e-arion
git archive origin/arena/851b650e-arion | tar -x -C /tmp/v22/pr30
```

Then my gates and probes ran against that tree with this repo's interpreter.

## Guarantee 1 — false achievability: FIXED for fresh execution

The fix separates **terminal state** from **achievement**, exactly as the
round-2.1 contract proposed. Measured on the same constructed task:

| | baseline | PR #30 |
|---|---|---|
| `episode.outcome` for skipped work | `completed` | **`failed`** |
| `episode.verification` keys | passed, failed, policies, unverifiable | **+ `skipped`** |
| failure category | — | **`skipped_work`** |

**PR #30 strengthened the pinned test rather than weakening it.** Its change to
`tests/test_step_skipped.py` keeps the task terminally COMPLETED and *adds*
assertions (`ep.outcome == "failed"`, `verification["skipped"] == [0]`,
`failures[].category == "skipped_work"`). That is a semantic correction with
more assertions, not a relaxation — rule 3 is respected.

Operational effect, measured through the real multi-cycle path:

| | baseline | PR #30 |
|---|---|---|
| second goal status | `completed` (false) | **`blocked`** (honest) |
| achievability belief minted | **yes** | **no** |
| achievable work still skipped | yes | **yes** |

The false success is closed. The **capability loss is not** — see Guarantee 2.

## Guarantee 2 — permission beliefs: STILL OPEN

`arion/cognition/deriver.py:72-73` maps *all* `avoid` guidance to
`"... is not permitted by current policy"`, but `memory/guidance.py` emits
`avoid` for ordinary failures too. PR #30's deriver diff adds a guard only to
the **`prefer`** branch; the `avoid` branch is untouched.

Measured, four causes, both trees:

| cause | genuine denial event | permission belief (baseline) | permission belief (PR #30) | correct |
|---|---|---|---|---|
| missing file | no | **yes** | **yes** | **NO** |
| network timeout | no | **yes** | **yes** | **NO** |
| malformed result | no | no | no | yes |
| genuine policy denial | yes | yes | yes | yes |

PR #30 registers this itself as `R21-C05`. My independent result agrees.

**Why this still matters after the false-success fix:** the false permission
belief produces stale `avoid` guidance, which makes a later goal skip work that
would now succeed. PR #30 changed the *reporting* of that outcome from
`completed` to `blocked` — a real improvement — but the work is still skipped
(0 executions, 1 skip). The system now honestly reports that it has lost a
capability it actually still has.

## Counterexample I contributed: the fix is not retroactive

PR #30's guard depends on `episode.failures[].category == "skipped_work"`.
**Legacy episodes do not have that field** — the pre-fix code wrote
`outcome="completed"` with `failures=[]`. Feeding exactly that historical shape
through the **real** pipeline on PR #30:

```
legacy episode outcome: completed | failures: []
re-reflected lesson:    Goal 'read notes.txt' is achievable with the current capability set.
re-reflected confidence: high
guidance:               [('prefer', 'filesystem.read', 'notes.txt')]
REAL planning context:  [('prefer', 'filesystem.read', 'notes.txt')]
beliefs:                ["Goal 'read notes.txt' is achievable ...",
                         "filesystem.read/read on 'notes.txt' is achievable"]
```

Two distinct paths are unguarded, not one:

1. the **guidance** path (`prefer` from a legacy episode), and
2. the **reflection-lesson** path — the deriver's procedural-belief branch
   copies `ref.lesson` with no outcome check at all.

The second is a gap in the defense-in-depth PR #30 explicitly claims: its
deriver comment says the guard "keeps a hand-built or future guidance object
from minting a success belief". It does not cover the lesson path.

This overlaps PR #30's own admitted `R21-C11`, so I am **not** claiming a wholly
new defect. My contribution is the precise mechanism (dependence on a field
absent from historical rows), the second unguarded path, and the demonstration
that it reaches a real planning context rather than merely stored text.

**Consequence for the acceptance criteria:** "restart and recovery do not
restore false success" holds for **freshly recorded** work and fails for
**pre-existing memory**. Any database that ran the unfixed engine keeps
producing false achievability knowledge. A migration or re-validation pass is
required; the fix alone is not sufficient.

## Permanent regression tests — self-retiring markers

New: [`tests/test_agent17_learning_guarantees.py`](../tests/test_agent17_learning_guarantees.py) (17 tests).

Round 2.2 forbids leaving a fixed defect as a strict xfail. Rather than relying
on someone remembering to remove markers, each gate probes **behaviourally** at
import time whether its fix is present and applies `xfail(strict=True)` **only
when absent**:

```
fix absent  -> strict xfail   (documents the defect, suite green)
fix present -> ordinary test  (must pass; regression turns suite red)
```

Measured on both trees, same file, no edits:

| tree | result |
|---|---|
| baseline `8e490ef` | **7 passed, 10 xfailed** |
| PR #30 `113b788f` | **12 passed, 5 xfailed** |

The five achievability gates **converted themselves to ordinary passing tests**
on the fixed tree:

```
TestNoFalseAchievability::test_all_required_skipped_mints_no_achievable_belief   PASSED
TestNoFalseAchievability::test_partially_skipped_mints_no_achievable_belief      PASSED
TestNoFalseAchievability::test_unverifiable_mints_no_achievable_belief           PASSED
TestNoFalseAchievability::test_skipped_work_mints_no_prefer_guidance             PASSED
TestNoFalseAchievability::test_restart_does_not_restore_false_achievability      PASSED
```

The five that remain xfail on PR #30 are exactly the two open defects:

```
TestPermissionBeliefProvenance::test_missing_file_is_not_a_permission_denial     XFAIL
TestPermissionBeliefProvenance::test_network_timeout_is_not_a_permission_denial  XFAIL
TestLegacyPoisonedMemory::test_legacy_completed_episode_..._yields_no_prefer     XFAIL
TestLegacyPoisonedMemory::test_legacy_episode_yields_no_achievable_belief        XFAIL
TestLegacyPoisonedMemory::test_legacy_poison_does_not_reach_a_real_planning_ctx  XFAIL
```

**Scoping correction I made against myself.** My first version marked whole
classes xfail from a single probe. Three cases XPASSed on the *baseline* —
ordinary capability failure, genuine denial, and malformed result already
behave correctly there. I moved them to unmarked controls. The defects are
narrower than "all non-success outcomes", and the gates now cover exactly the
cases that are actually broken.

Seven controls pass on **both** trees, including
`test_authorization_boundary_not_weakened_by_any_fix` (denied write: no
execution event, no file) and `test_genuine_success_still_produces_achievability`
(the fix is not blanket suppression).

## Cross-validation of PR #30's own claims

| command (in `/tmp/v22/pr30`) | result |
|---|---|
| `... -m pytest tests/test_round21_outcome_truth.py tests/test_false_success_memory_invariant.py tests/test_issue18_audit_regressions.py tests/test_step_skipped.py -o addopts="" -q` | **81 passed, 1 skipped, 8 xfailed** |
| `... -m pytest -o addopts="" -q` (whole tree, **with my round-1/2.1 gates copied in**) | 16 failed, 2657 passed, 3 skipped, 23 xfailed |

All 16 failures in the second run were **my own gates XPASSing** — i.e. my
earlier strict xfails detecting PR #30's fixes. None were PR #30 tests failing.
After removing my older gate files, PR #30's own suites pass. This is the
self-invalidating behaviour working as designed, and it is why the new file use
self-retiring markers instead.

My round-2.1 gate against PR #30: **26 passed, 15 xfailed, 8 failed** — 7 XPASS
(fixes detected) plus 1 stale control of mine that asserted the *old* episode
outcome `completed`. That control is now wrong about the fixed system; the new
guarantee file supersedes it. I have left the round-2.1 file unchanged on my
branch because it correctly describes my baseline.

## Local test results (no CI exists)

| command | result | exit |
|---|---|---|
| `.venv/bin/python -m pytest -o addopts="" -q` | **2134 passed, 2 skipped, 40 xfailed**, 213.17 s | 0 |
| `... tests/test_agent17_learning_guarantees.py -o addopts="" -q` | 7 passed, 10 xfailed | 0 |

**GitHub Actions still absent.** PR #27's author documented that the push of
`.github/workflows/ci.yml` is rejected because the GitHub App token lacks
`workflows` scope. Landing it needs a human with that scope. Every result here
is local.

## Integration risks

1. **Gate-file conflict with the new `main`.** PR #21 merged into `main` with
   **12** strict xfails in `tests/test_issue18_audit_regressions.py`; PR #30
   converts them to ordinary passing tests. The file **diverges** between
   `origin/main` and PR #30. A merge will conflict, and the resolution must take
   PR #30's converted version — taking `main`'s would resurrect 12 xfails for
   defects that are fixed.
2. **Seven files overlap** between what `main` added and what PR #30 changed
   (the audit report, three evidence JSON/txt files, two audit scripts, the gate
   file).
3. **Shallow-clone limitation — stated honestly.** This checkout is shallow
   (`git rev-parse --is-shallow-repository` → true; `origin/main` has 1 reachable
   commit). `git merge-base origin/main origin/arena/851b650e-arion` returns
   empty and ancestry tests are **unreliable here**. I therefore do **not** claim
   PR #30 is or is not rebased on current `main`; that must be re-checked in a
   full clone. The file-level overlap above is verified independently of ancestry.
4. **PR #29 also edits `memory/reflector.py` and `memory/guidance.py`.** Two
   branches now patch the same false-success sites with different guards. PR
   #30's is the more complete one. They must not both land independently.
5. **Legacy-memory migration is unowned.** No branch re-validates existing
   episodes or beliefs. Until one does, the fix protects new work only.

## Remaining limitations of my own validation

- The unverifiable case uses a **constructed terminal state**; an empty policy
  passed through `run_task` is normalized to the registry default (correct
  ADR-060 behaviour), so the genuinely unverifiable state is not reachable
  end-to-end today.
- The legacy-poison cases construct the historical episode shape rather than
  upgrading a real pre-fix database. The shape is verified against what the
  baseline code actually writes.
- `requirement` (required vs optional) still does not exist in `PlanStep`;
  PR #30 registers this as `R21-C03`. Optional-step behaviour is untested
  against production because the concept is absent.
- Deterministic spine only; no live-model runs. Single process; no concurrency
  or cross-process belief contention.
- I validated PR #30's **head at the time of extraction**. If it moves, the
  numbers must be re-measured; the self-retiring gates make that cheap.

## What I am not claiming

I am not claiming the false-success loop is closed. Guarantee 1 holds for fresh
execution on PR #30 and I verified that independently. Guarantee 2 is untouched,
and Guarantee 1 fails for any memory written before the fix. The milestone —
knowing what was attempted, executed, accomplished, verified and justified to
learn — is **partially** met on a candidate branch that is not merged, has a
known gate-file conflict with the new `main`, and cannot be verified by CI
because CI does not exist.
