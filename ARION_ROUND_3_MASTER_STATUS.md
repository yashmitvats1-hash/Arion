# ARION — Round 3 master status (Phase 1 audit)

Maintained by the Agent 6 role on branch `arena/37d122c8-arion`.
Snapshot taken 2026-12-03 from this sandbox. Everything below is either read
from `git`/`gh` in this sandbox or produced by a local `pytest` run; **no
GitHub Actions workflow exists in this repository**, so nothing here is a CI
result.

```
origin/main                     77dad38ed05e4992a471f86c205a626e96ab81a0
this branch (pushed)            29500e05bc0e5ecad579deb6fb106bd2043e12bf
open PRs                        30, 29, 28, 27, 25, 16
workflow runs                   none (gh run list returns nothing)
```

## 1. Candidate: Agent 6 reliability work

| Item | Value |
| --- | --- |
| Branch | `arena/37d122c8-arion` |
| Tip | `29500e0` (fast-forward push from `0ba6b8e`) |
| Commits this round | `6e4e50c` adopt main's #18 audit assets, `5374eb9` R22-C08, `98a75d9` R21-C11, `29500e0` report |
| Local suite at this tree | `2259 passed, 2 skipped, 9 xfailed` in 224.55s, exit 0 |
| Report | `docs/agent6-round3-implementation-report.md` |
| Independent review | **not done** |
| CI at this exact SHA | **does not exist** |

Status: **candidate only.** It may not be declared PASS by any agent until the
exact SHA is independently reviewed and passes CI.

## 2. Branch ownership (evidence-based)

| Path family | Owner | Evidence |
| --- | --- | --- |
| `arion/orchestration/engine.py`, `arion/state/{outcome,models}.py`, `arion/observability/events.py`, `arion/memory/{guidance,lifecycle,reflector}.py`, `arion/cognition/{progress,deriver}.py`, `arion/capabilities/http.py` | **Agent 6** (this branch) | round 2.1/2.2 + round-3 commits here; PR #30 and PR #29 also edit these files, which is the conflict in §4 |
| `arion/resource/**`, `scripts/benchmark_agent11_resources.py` | Agent 11 (PR #29) | PR #29 file list |
| `.github/workflows/**` CI lane | Agent 27 (PR #27) | PR #27 title/file list |
| `arion/capabilities/{git,write,append}.py` containment fixes | contested: PR #25 and PR #30 both change them | `gh pr diff` file lists |
| ADR numbers | central registry — **no agent may allocate** | standing round-3 rule; ADR-064 is already claimed four ways |

## 3. Integration plan (proposed, not executed)

1. **Land the small, tested reliability candidate first.** `29500e0` is 16
   files / ~2 000 lines against `0ba6b8e`, all covered by local tests, and it
   does not touch `arion/resource/` or `.github/workflows/`.
2. **Then run Agent 27's CI lane (PR #27) on the merged main** so the exact SHA
   has machine evidence before any release-gate claim.
3. **Rebase PR #29 onto that main and drop its memory edits.** PR #29 currently
   rewrites `arion/memory/guidance.py` and `arion/memory/reflector.py` with an
   older, weaker guard (`if entry is None and not succeeded: return None`).
   After this branch the canonical gate is stricter (episode outcome,
   `passed`, `unverifiable`, `skipped_required`, legacy revalidation), so
   keeping both would silently regress the promotion contract. Agent 11 keeps
   `arion/resource/**`; the memory hunks are Agent 6 territory.
4. **Reconcile PR #30 against this candidate rather than merging it wholesale.**
   PR #30 implements a mutation-intent journal (`arion/state/intents.py`,
   `_journal_steps`, `_fence_task_on_in_doubt_mutation`,
   `_fail_in_doubt_without_recovery`, ADR-064 "in-doubt mutation fencing") over
   94 files and currently conflicts with `main`. Its design is deeper than this
   branch's durable-dispatch record for the same problem (issue #18 F10). A
   human/coordinator decision is required on which design is canonical; Agent 6
   will not rewrite another agent's subsystem, and will not merge it.
5. **PR #25 (F05/F06/F10 containment)** covers overlapping ground for F10 and
   also conflicts. Same rule: pick one canonical implementation.
6. **PD #16 (project charter)** is documentation only and orthogonal.

## 4. Blocker table / conflicts

| ID | Conflict | Evidence | Consequence |
| --- | --- | --- | --- |
| B-1 | PR #30 edits 7 of the same reliability files as this branch (`engine.py`, `models.py`, `guidance.py`, `http.py`, `registry.py`, `events.py`, `progress.py`) | `gh pr diff 30` file list | cannot both land unmodified; second one must rebase and re-run the full matrix |
| B-2 | PR #30 is `CONFLICTING` with `main` (94 files, 48 commits, +18 326/−168) | `gh pr view 30 --json mergeable` | merge not possible today |
| B-3 | PR #29 edits `arion/memory/guidance.py` + `reflector.py` with a pre-2.2 guard | `gh pr diff 29` hunk at `guidance.py:241` | landing it would regress the round-2.2 promotion contract |
| B-4 | PR #29 carries a duplicate `tests/test_false_success_regression.py` | `gh pr diff 29 --name-only` | test-file collision with `main`'s version |
| B-5 | ADR-064 is claimed by ≥4 documents (PR #30's "in-doubt mutation fencing", PR #29's "resource governor", PR #28's design package, and an earlier claimant) | ADR filenames in each PR | numbering must be resolved centrally before any ADR is cited as normative |
| B-6 | PR #25 and PR #27 are `CONFLICTING` with `main` | `gh pr view` | CI lane and containment fixes cannot be evaluated on current main |
| B-7 | No CI workflow on `main`; `gh run list` is empty | no `.github/workflows` in `77dad38` | every "pass" in this round is local evidence only |

## 5. Claim status vocabulary used here

* **Reproduced** — a deterministic probe fails on the named baseline SHA.
* **Fixed + regression-tested** — the probe passes at the named SHA and a test
  in the suite would fail if the fix were reverted.
* **Verified (unchanged)** — behaviour already correct on the baseline, pinned
  by an existing test.
* **Proposed, not implemented** — design text only.
* **Blocked** — needs a decision this role cannot take.

Nothing in this document is a release-gate declaration. Round-3 rule: no agent
may declare PASS before Agent 6's candidate is independently reviewed and the
exact SHA passes CI.
