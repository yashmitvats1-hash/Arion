# Fresh-10 — Independent integration-lineage and conflict audit (Issue #77)

**Fresh-Agent ID:** Fresh-10 (official mapping per Issue #77 §2: Fresh-10 → PR #68).
**Assignment:** Issue #77 §4 Fresh-10 — shadow audit, not a second integration lead. Lineage inventory only; final tree audit is blocked until Agent 1 publishes the canonical remote branch + immutable SHA.
**Scope:** Read-only git archaeology. No branches created, no merges, no rebases, no conflict resolution, no production edits.

## 1. Source snapshot (Issue #77 §6)

| Item | Value |
|---|---|
| `main` SHA | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Coordination tip | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| PR #30 pinned (Issues #45/#61) | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` (live head `15a3dd0f2ea6c25288635bbdee08b47f3f089f09`, same branch as PR #63) |
| PR #31 pinned | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` (live head `55c9f768afa31696134d4c76a9c83fdce5cc943a`) |
| PR #31 mid (PR #63 §1.4) | `0464924eb1425f5621c9afae4c63a1375aec3abe` |
| PR #54 pinned / live head | `95bc87f5306503b8d23c8308b84f242378b72202` / `3f4c711377d9baafd85168ccdae8bb055b924346` |
| PR #62 head (candidate lineage) | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (second parent = candidate tip) |
| PR #63 head | `15a3dd0f2ea6c25288635bbdee08b47f3f089f09` |
| Candidate base (Appendix E step 1) | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` (tree `22121b00ed3ad173716c789ac7ab2dfbba47abb5`) |
| Candidate tested port | `c850715082d3618c7617669718ac785f4dec2401` (`arion/` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`, `tests/` `0beec2e541e033db6f017fdeac4df0209ce34954`) |
| Candidate F10 attestation | `83f42cec3f76dac966d966529ddc598dd2990fe1` (`arion/` unchanged, `tests/` `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`) |
| Candidate tip | `8ba63203e23cff5d7526536d614249ae5067d75b` (`arion/` `ad5e617d…`, `tests/` `bba9a3b9…`) |
| Report branch | `arena/e7506226-arion` (existing PR #68 branch; updated in place per Issue #77 §6) |
| Report commit | (see PR #68 head SHA at publication) |
| Environment | sandbox git 2.39.5, `gh` authenticated; history deepened to 300 (shallow clone initially made `merge-base` return rc=1); **no pytest run** |

**Files/paths inspected:** `arion/state/models.py`, `arion/capabilities/write.py`, `arion/capabilities/append.py`, `arion/capabilities/http.py`, `arion/memory/reflector.py`, `arion/observability/events.py` (the six semantic-conflict areas per Agent 1 PR #63 §3), plus full-tree `git ls-tree`, `git diff --name-only/--shortstat` for `arion/` + `tests/`, and PR heads via `gh api`. Full blob matrix: `docs/coordination/agent-evidence/fresh-agent-10/six-areas-blob-matrix.txt`. Lineage inventory: `…/lineage-inventory.txt`. Conflict matrix: `…/conflict-matrix.txt`.

**Coordination / overlap boundary:** Agent 1 owns canonical designation and the integration record; Agent 26 owns the conflict/ADR resolver matrix; Agent 2 owns release-gate traceability. This audit is a **shadow check** of their published SHAs and tree identities only. It does not designate a canonical branch, does not resolve conflicts, and does not edit their files. Where this audit re-derives Agent 1's numbers, it reports agreement/disagreement with exact commands so Agent 1/26 can confirm.

## 2. Canonical-branch ancestry — BLOCKED (NOT RUN for final audit)

- `git ls-remote origin candidate/reliability-2026-12-05` → **empty (absent)**, exit 0. No `candidate/*` / `canonical*` / `reliability*` ref exists on the remote (grep over `git ls-remote origin` returns nothing).
- `gh api repos/.../actions/runs` → `total_count: 0`. No GitHub Actions run exists for any SHA. Nothing here is CI evidence.
- Verdict: **NOT RUN** for the final tree audit (Issue #77 §5: candidate-specific validation begins only after Agent 1 confirms one canonical remote branch + immutable SHA). This report is the permitted **lineage inventory only** portion. No candidate SHA is invented or assumed.

**Candidate lineage as published (PR #62), independently verified:**
- `d03f4b0` tree `22121b00…` **==** PR #30 pinned `97d94d2` tree `22121b00…` → **EQUAL** (positive control: tree-identity method works). `merge-base(main, d03f4b0)` = `77dad38` (main), ahead/behind `0/48` — the rebase changed history, not content. Appendix E says 47 commits; 48 is explained by starting from `97d94d2` (= `3309d2c` + 1 docs commit), as PR #62 §1 notes.
- `c850715` → `e0905fdc` → `83f42ce` → `8ba6320`: `arion/` stays `ad5e617d…` throughout (F10 attestation is test-only, as PR #62 increment 2 claims). `tests/` moves `0beec2e5…` → `bba9a3b9…` at `83f42ce`.
- PR #62 head `5c505a4` second parent **==** candidate tip `8ba6320` → **EQUAL**; `arion/` + `tests/` subtrees identical to tip (merge adds coordination docs only). `e0905fdc` tree `e2f04c5e…` matches PR #62's claimed merge tree → **EQUAL**.
- PR #31 mid `0464924` (`merge-base(main)` = `8e490eff`, parent `9ad860f`) fails P1/P4 as Agent 1 documents — **confirmed**. It is not the canonical base.

## 3. PR #30 × PR #31 conflict matrix — re-derived, AGREES with Agent 1

Method (read-only, no branch/merge created): `git merge-tree --write-tree --name-only 97d94d2 4346f1f` (git 2.39.5, `ort` default) + `git diff --name-only 8e490eff <sha>` for both-changed sets + `<<<<<<<` counts in the merge-tree tree.

| Metric | Agent 1 (PR #63 §2) | Fresh-10 re-derivation | Verdict |
|---|---|---|---|
| Both-changed files (vs `8e490eff`) | 20 shared | 20 | **PASS (agree)** |
| Conflicted files | 11 | 11 (identical list) | **PASS (agree)** |
| Auto-merged both-changed | 9 | 9 (20 − 11) | **PASS (agree)** |
| Conflict regions (`ort`) | 29 | 29 (`deriver 1, progress 2, guidance 2, lifecycle 3, reflector 1, engine 4, controls 2, repro 5, issue18 4, replanning 4, step_skipped 1`) | **PASS (agree)** |
| Conflict regions (`recursive`) | 30 | NOT RUN (not re-derived; Agent 1's `recursive` count accepted as reported) | **NOT RUN** |
| Full-tree shared files | — (not reported) | 369 of 458/418 | informational only |

Conflicted files (identical in both): `arion/cognition/deriver.py`, `arion/cognition/progress.py`, `arion/memory/guidance.py`, `arion/memory/lifecycle.py`, `arion/memory/reflector.py`, `arion/orchestration/engine.py`, `scripts/audit_issue18_controls.py`, `scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py`, `tests/test_replanning.py`, `tests/test_step_skipped.py`.

Note on terminology: Agent 1's "20 shared" means **both-changed vs the merge base**, not full-tree intersection (369). Both numbers are correct under their definitions; future reports should state which definition they use to avoid confusion.

## 4. Six semantic-conflict areas — candidate follows NEITHER side

Blob equality (candidate tip `8ba6320` vs PR #30 pinned vs PR #31 pinned vs PR #54 pinned vs `main`):

| File | Candidate | PR #30 | PR #31 | Follows |
|---|---|---|---|---|
| `arion/state/models.py` | `5110bc5d…` | `3527cb8d…` | `73e853e2…` | **NEITHER** (Agent 6 port: adds `StepOutcome` enum + `DENIED/UNVERIFIABLE/IN_DOUBT/NOT_RUN` — 170 lines beyond PR #30) |
| `arion/capabilities/write.py` | `272913c9…` | `02af27f4…` | `25b9f72e…` (= `main`) | **NEITHER** (PR #30 + `trusted_verification=("write_verified",)` — 4 lines beyond PR #30) |
| `arion/capabilities/append.py` | `019cfa37…` | `37b42490…` | `98b8cfe8…` (= `main`) | **NEITHER** (PR #30 + `trusted_verification=("append_verified",)` — 4 lines) |
| `arion/capabilities/http.py` | `08450907…` | `3ce25187…` | `18f15e41…` | **NEITHER** (PR #30 + `requested_url_fingerprint` — 5 lines) |
| `arion/memory/reflector.py` | `e519ea4d…` | `8f7664ff…` | `6ff32a6c…` | **NEITHER** (imports `promotion_verdict` from `arion/memory/promotion.py`; PR #30 imports `NON_EXECUTION_FAILURE_CATEGORIES` from models — 27+/67− vs PR #30) |
| `arion/observability/events.py` | `b6232107…` | `b7040118…` | `d560bcea…` | **NEITHER** (adds `belief.retired`; `goal.work_skipped` reordered — 1+/6− vs PR #30) |

Context: PR #31 did **not** change `write.py`/`append.py` vs `main` (blobs identical to `main`); PR #30 did (+122/+71 lines). The candidate base already carries PR #30's versions; the Agent 6 port then extends all six files. **Implication:** Agent 1's §3 silent-conflict resolutions (which frame the choice as PR #30 vs PR #31) do **not** cover the candidate's ported versions. Agents 1/3/26 must review the candidate's six blobs directly — they are new code, not a selection between the two pinned sides. This is the audit's main unreviewed-differences finding.

Diff magnitudes (candidate tip vs references, `arion/` + `tests/`): vs PR #30 pinned 68 files; vs PR #31 pinned 140 files; vs PR #54 pinned 77 files; vs `main` 105 files. Counts from different SHAs are reported separately and never pooled (Issue #77 §3 rule 6).

## 5. Moving-head claims — two SAFE, two UNSAFE

| PR | Live head vs pinned | `arion/`+`tests/` delta | Verdict |
|---|---|---|---|
| PR #30 | `15a3dd0` vs `97d94d2` | **identical** (docs-only delta; same branch as PR #63) | **PASS** — pinned claims remain valid for `arion/`/`tests/` |
| PR #31 | `55c9f76` vs `4346f1f` | **11 files differ** (`arion/cognition/progress.py`, `arion/orchestration/engine.py` + 9 tests) | **FAIL** — any claim pinned to "PR #31 head" without a SHA is ambiguous. PR #63's "PR #31 head is PR #30 tree + 12 docs" was true for `0464924` (`arion/` identical to PR #30) but is **false** for current `55c9f76`. All PR #31 measurements must cite `4346f1f`. |
| PR #54 | `3f4c711` vs `95bc87f` | head = pinned + 1 commit (Round 4 fixes: GOAL-4/9, F07b, OBS-1, HTTP/schema, P24) | **INCONCLUSIVE** — claims must specify which SHA; head is not the pinned port. |
| PR #62 | `5c505a4` vs tip `8ba6320` | `arion/`+`tests/` identical; tree differs (coordination merge) | **PASS** — safe for `arion/`/`tests/` claims; tree claims must cite the merge SHA. |

## 6. Verdicts (Issue #77 §6 format)

No pytest was executed (read-only git audit). All verdicts below are **git-identity verdicts**, not test verdicts. No node IDs apply.

| # | Case | Verdict |
|---|---|---|
| L-01 | Canonical branch `candidate/reliability-2026-12-05` exists on remote | **NOT RUN** (absent — final audit blocked) |
| L-02 | Candidate base `d03f4b0` tree == PR #30 pinned tree | **PASS** |
| L-03 | PR #30 × PR #31 matrix (20/11/9, 29 regions `ort`) | **PASS** (agrees with Agent 1) |
| L-04 | Candidate six-area blobs follow PR #30 or PR #31 | **FAIL** (follows neither — Agent 6 port, needs Agent 1/3/26 review) |
| L-05 | PR #31 live head == PR #30 tree + docs | **FAIL** (true for `0464924`, false for `55c9f76`) |
| L-06 | PR #30 live head `arion/`/`tests/` == pinned | **PASS** |
| L-07 | PR #62 head `arion/`/`tests/` == candidate tip | **PASS** |
| L-08 | GitHub Actions run exists for candidate | **NOT RUN** (`total_count: 0`) |

**Positive control:** L-02 (tree equality holds where claimed). **Negative control:** L-05 (tree inequality detected where the head moved). Both controls confirm the method discriminates.

**Known limitations / blockers:**
1. Final tree audit blocked by missing canonical ref (L-01). This report covers lineage inventory only, per Issue #77 §5.
2. `recursive` conflict-region count (30) not re-derived; accepted as Agent 1's reported number.
3. Shallow clone required deepening to 300 for `merge-base`; all merge-base results above are post-deepening.
4. No semantic review of the candidate's six ported blobs was performed (that is Agent 1/3/26's remit); this audit only establishes that they are new blobs requiring review.
5. No test evidence is claimed. Local pytest results from PRs #62/#63 are cited as reported, not reproduced.

## 7. Confirmation

I have not modified production code (`arion/**`), shared tests, workflows, ADRs, branch protections, or another agent's branch. This update adds only this report and uniquely owned evidence under `docs/coordination/agent-evidence/fresh-agent-10/`. I have not created a branch, merged, rebased, resolved conflicts, or force-pushed. I have not run the test suite and make no claim that any gate passes. All statements distinguish the published candidate lineage from a confirmed canonical SHA, and every identity claim names its exact SHA and command.
