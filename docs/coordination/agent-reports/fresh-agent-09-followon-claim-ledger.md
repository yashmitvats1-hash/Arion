# Fresh-09 — follow-on report: documentation-to-code claim ledger

**Registry:** [#77](https://github.com/yashmitvats1-hash/Arion/issues/77) · **Assignment:** *"Extend your initial docs scan into a read-only inventory of quantitative and capability claims across docs/\*\*/\*.md. Classify each as pinned/verified, pinned/mismatch, unpinned or not independently executable, with exact SHA/path/line and evidence required. Start with README, architecture, ADR index and milestone completion reports. Do not rewrite docs, edit ADRs or change CI. Coordinate with Fresh-01 and Agent 1 on ownership boundaries."*
**Parent onboarding report:** `docs/coordination/agent-reports/fresh-agent-09-onboarding.md` (PR #76, still open, unmerged).
**Report type:** read-only. **No production code, test, workflow, ADR or another agent's file was changed.** `git diff --stat main...HEAD -- arion tests scripts pyproject.toml docs/adr .github` is empty.

| Field | Value |
|---|---|
| Tested source SHA | `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`; re-confirmed by `git ls-remote` at the start of this task) |
| Also measured (pinned claims, tree-level) | `2036fc3…` (ADR-063 baseline) and `64a7332…` (the corpus's most-cited baseline) |
| Branch | `arena/f8e60dac-arion` (platform session branch, unchanged, not renamed) |
| Report commit | `84531037796cfb3263fea7939f1c7ec0563779bf` (first commit containing this report; a docs-only follow-up commit records this row, since a file cannot contain the SHA of the commit that creates it — the tip therefore differs from it only in this line). No rewrite, no force-push |
| Evidence | `docs/coordination/agent-evidence/fresh-agent-09/followon-2026-12-06/` (6 files) + `…/claim_ledger.py` (the scanner) |
| Environment | CPython 3.11.2, pytest 9.2.0, git 2.39.5, 2 vCPU, Debian-based container; interpreter at `/tmp/avenv` (outside the repo) |
| CI | **none.** `actions/runs.total_count = 0`, `actions/workflows.total_count = 0`, no `.github/` directory. Every number below is local |
| Candidate | **still no canonical ref.** `git ls-remote` for `candidate/*`, `canonical/*`, `reliability/*`, `integration/*` returns nothing at the time of writing. Nothing here is candidate validation |

---

## 0. What this document is, and what it is not

The assignment asks for an **inventory**, not a cleanup. So: nothing is rewritten, no ADR is edited, no claim is "fixed", and no release-gate artefact is touched. What follows is a classification of what Arion's own documentation asserts, against the tree that carries it, plus two experiments that test whether the classification is meaningful:

1. **Pinned claims reproduce exactly.** Two of the most-cited counts were re-measured at their own commits and matched to the digit (`PINNED-VERIFIED`). The practice of pinning works in this repository — which is what makes the unpinned claims a fixable documentation defect rather than an unavoidable limitation.
2. **The scanner can fail.** A negative control with three injected defects (a fabricated count, two dangling paths, a non-existent CLI command) is caught by the corresponding detectors, so a `PASS` from this tool is not vacuous.

**It is not** a review of whether Arion is reliable, correct or release-ready. Correctness judgements belong to Agents 19/21/22/24/29/30 and the candidate, not to a docs ledger.

## 1. Files inspected

- **Corpus (82 documents):** `README.md` + every `docs/**/*.md` **except** `docs/coordination/**`, which is the agents' own reporting corpus and would make this report audit itself. n=82 of 83 markdown files under `docs/`.
- **Code read to test claims (never modified):** `arion/interfaces/cli.py` (argparse surface, parsed by assignment so multi-line `add_parser` calls are handled), `arion/capabilities/registry.py`, `arion/bootstrap.py` (default catalog + policy), `arion/intelligence/planner.py` (intent→action table), `arion/memory/model_reflector.py`, `arion/orchestration/scheduler.py`, `arion/observability/error_boundary.py`, `arion/state/models.py` (skipped: not needed for any case).
- **Document lines examined individually:** `docs/architecture.md:145,1704`, `docs/adr/ADR-062-…:286,438`, `docs/adr/ADR-063-…:5`, `docs/adr/ADR-053-…:27`, `docs/adr/ADR-056-…:206`, `docs/adr/058-m6a-…:8`, `docs/adr/060-m7-…:423-436`, `docs/adr/ADR-016-…:229,701`, `docs/m0-completion-report:4,30`, `docs/m7-capability-audit:9,10`, `docs/m8-completion-note:20`, `docs/m9-architecture-sequencing-proposal:5,233,356,357`, `docs/m9b.2-completion:6,7`, `docs/phase-transition-audit:42,45,302`.
- **Not read:** the remaining ~1200 lines of ADR prose that carry no numeric or capability claim, and all candidate trees.

## 2. Overlap boundary and coordination

| Owner | Their lane | My boundary here |
|---|---|---|
| **Agent 1** (integration lead, ADR register owner) | owns the ADR register, conflict matrix, canonical branch/SHA | I **read** ADRs and report factual drift from the code/tree they describe. I do **not** edit any ADR, do not propose ADR text, and do not arbitrate what an ADR "should" say. C-01/A-1/A-2 and the ADR-060 row are reported **for Agent 1 to decide**, not fixed |
| **Fresh-01** (evidence provenance) | whether *reports/PRs* are pinned to one SHA with command/environment/exit code | I audit the **shipped `docs/**` corpus**, not PR/report prose. Overlap is the pin concept; the corpora and the deliverable are disjoint. My C-11/C-12 exist because a ledger of shipped docs needs the same pin discipline |
| **Agent 2** (requirement→gate traceability) | requirement → implementation → test → CI rows | I map **documentation claims → code/tree artefacts**. No gate manifest, no requirement rows |
| **Agent 27** (CI lane) | the workflow and its node-ID manifest | untouched; nothing here implies CI coverage |
| **Fresh-02 / Fresh-10** | manifest audit, lineage audit | no shared files, no shared manifest |

**Channel:** issue comments are still blocked for this integration (`Resource not accessible by integration`, recorded in `…/fresh-agent-09/issue-comment-attempt-2026-12-06.txt`; re-confirmed below). Per Issue #77 rule 9, coordination notes were posted in the **PR conversation** instead: PR #76 (mine), and a short boundary note on PR #73 (Fresh-01) and PR #63 (Agent 1). No action is being requested from either owner; the note exists so nobody discovers the overlap after the fact.

## 3. Classification scheme

Every **claim row** (a line carrying a number + `passed/collected/xfailed/failed/skipped`, or a demo count) is classified by *pin state*:

| Class | Meaning | Count |
|---|---|---|
| `PINNED-SAME-LINE` | commit id on the claim line | 13 |
| `PINNED-NEIGHBOUR` | commit id within ±3 lines | 23 |
| `UNPINNED` | no commit id near the line → **not re-executable by any reader** | **125** |

and, where an artefact can be checked mechanically, by *verdict* on an executable case (`C-nn`): `PASS` / `FAIL` / `INCONCLUSIVE` / `NOT RUN`. **161 claim lines across 53 documents; 36 are pinned in some form, 125 are not.**

Every **case row** states the claim, the observed value at `77dad38`, the verdict, and what would be needed to settle it.

## 4. Results — case rows

| Case | Claim (abbreviated) | Verdict at `77dad38` |
|---|---|---|
| **C-01** | `architecture.md:145` lists the ADR corpus as `docs/adr/ADR-001..018` | **FAIL** — 63 ADR files, 45 numbered above 018 |
| **C-02** | "the ADR index" (named by the assignment) | **NOT RUN** — no index/README exists in `docs/adr/`; recorded, not invented |
| **C-03** | every documented `arion …` form exists in argparse | **FAIL** — 2 of 46 forms do not exist (A-1, A-2) |
| **C-04** | "8 registered actions", 6-capability catalog | **PASS** — 6 capabilities / 8 actions, measured from a built engine |
| **C-05** | planner emits only 5 documented actions | **PASS** — exactly `filesystem.read:read/list`, `git.log:log/branches`, `http.get:get` |
| **C-06a** | "no shell, no subprocess … in the core" | **PASS** — 72 files AST-scanned, 0 hits |
| **C-06b** | "no dynamic code execution … in the core" | **FAIL (wording)** — 2 `__import__` calls, literal module names, no eval/exec/compile of data |
| **C-07** | mutations and `http.get` denied by default policy | **PASS** — `allowed_scopes={filesystem:read, git:read}`, `boundaries={filesystem:path}` |
| **C-08** | paths referenced by README/docs exist | **FAIL** — 10 raw dangling, **4 real** after triage (6 false positives) |
| **C-09** | `architecture.md:1704` "2042 collected / 2040 passed / 2 skipped / 0 failed" | **FAIL** — measured 2077/2063/2/12-xfailed at this tree; unpinned, so not re-executable as written |
| **C-10** | demo-count claims ("21/21 demos", "all 20 demos green") | **NOT RUN** — demos not executed; 24/24 such lines are unpinned |
| **C-11** | commit ids cited in README/docs resolve | **INCONCLUSIVE per token** — 21/28 resolve; 5 are branch identifiers (scanner FP); **2 claimed pins do not resolve** (`6d8e477`, `7f3fd7f`) |
| **C-12** | pinned suite counts reproduce at their own tree | **PASS (PINNED-VERIFIED)** — `2036fc3`: 2053 passed/2 skipped; `64a7332`: 1953 passed/2 skipped, both exact |

Verdict tally for the offline tool: `PASS 4 · FAIL 5 · INCONCLUSIVE 0 · NOT RUN 2` (C-11/C-12 are out of band; see §5).

### 4.1 The two findings that matter beyond bookkeeping

**(a) `architecture.md:1704` is the only suite figure in the canonical architecture document, it is unpinned, and it is wrong for its own tree.** Claimed `2042 collected / 2040 passed / 2 skipped / 0 failed`; measured here `2077 collected / 2063 passed / 2 skipped / 12 xfailed / 0 failed, exit 0`. The same figure is copied at `ADR-062:286` and `:438`. The 12 xfails are the strict issue-18 defect gates — i.e. the sentence reads as *green* on a tree that carries twelve acknowledged, unresolved defects. This is exactly the "no unsupported claims" rule applied to the document that defines the system, and it is the highest-value line in this ledger because it is the first thing a new agent or reviewer reads.

**(b) Two claims are pinned to commit ids that do not resolve** (C-11): `docs/m7-capability-audit-2026-09-05.md:10` makes `6d8e477` its audit baseline, and `docs/adr/ADR-056-…:206` pins "**1,456 passed, 2 skipped**" to `7f3fd7f`. Both return `HTTP 422 No commit found for SHA`. A pin that does not resolve is *worse* than no pin: it looks auditable and isn't. 21 of 28 cited ids do resolve, so this is a small, findable defect, not a systemic one.

### 4.2 What reproduces, and why that matters

| Claim | Pinned to | Claimed | Measured here | Verdict |
|---|---|---|---|---|
| `ADR-063:5` | `2036fc3` | 2055 collected / 2053 passed / 2 skipped / 0 failed / exit 0 | 2055 collected / 2053 passed / 2 skipped / 0 failed / exit 0 | **PINNED-VERIFIED** |
| `m8-completion-note:20`, `m9-proposal:357` | `64a7332` | 1955 collected / 1953 passed / 2 skipped / 0 failed / exit 0, ~205 s | 1955 / 1953 / 2 / 0 / exit 0, 198.83 s | **PINNED-VERIFIED** |

Two consequences worth stating: (i) counts in this repository *are* reproducible by a third party months later, under a different pytest major (9.2.0) and on a re-initialised tarball — so the ledger's demand ("pin the SHA next to the number") is realistic, not bureaucratic; (ii) the `FAIL` verdicts above are about **form** (no pin, wrong path, stale inventory), not about anyone having invented a number.

Incidental, and reported because it is the same defect twice: the false symlink skip (`tests/test_capabilities.py::test_escape_via_symlink_blocked`, skipping with *"symlinks not supported on this platform"* while `os.symlink` works) is present at **both** historical trees as well as at `77dad38`. Every suite count quoted in this repository — including the two `PINNED-VERIFIED` ones — therefore excludes that containment test. The counts are honest; the coverage they imply is not.

## 5. Out-of-band cases (need the network or another tree)

- **C-11** — one `gh api repos/…/commits/<token>` per token (28 tokens, extraction rule in the evidence file). Full table, triage and limits in `followon-2026-12-06/cited-sha-resolution-2026-12-06.txt`. Limits stated there: I did not test alternate prefix lengths, so I cannot distinguish "object absent" from "ambiguous short id" — either way the cited number is not re-executable by a reader.
- **C-12** — tarball of the pinned commit → `pip install -e .` → full suite, twice. **Tree-level, not commit-level**: a tarball has no `.git`, so I `git init` + commit locally so tests that read `.git` metadata have something to read; the original commit object is absent. Command, exit code, counts and both skip lines are recorded verbatim in `followon-2026-12-06/pinned-claim-reproduction-2026-12-06.txt`.

## 6. Commands, environment, exit codes

| # | Command | Runtime | Exit | Counts |
|---|---|---|---|---|
| 1 | `/tmp/avenv/bin/python docs/coordination/agent-evidence/fresh-agent-09/claim_ledger.py .` | 0.6 s | 0 | 82 docs, 161 claim lines, 13/23/125 pin split, 11 case rows |
| 2 | same, against `/tmp/ctl` (negative control, 3 injected defects) | 0.7 s | 0 | claim lines 161→162, UNPINNED 125→126, 3 detectors fired |
| 3 | `pytest -o addopts="" -q -p no:cacheprovider -rsxX --tb=no tests` at `77dad38` | 198.29 s | 0 | **2063 passed, 2 skipped, 12 xfailed** (2077 collected) |
| 4 | same at `2036fc3` (tarball) | 202.30 s | 0 | **2053 passed, 2 skipped** (2055 collected) |
| 5 | same at `64a7332` (tarball) | 198.83 s | 0 | **1953 passed, 2 skipped** (1955 collected) |

Exact pytest node IDs relevant to the numbers above:

- `tests/smoke/test_live_provider.py::test_live_provider_full_path` — SKIP (no live provider configured). Legitimate here.
- `tests/test_capabilities.py::test_escape_via_symlink_blocked` — SKIP, **false** (message claims no symlink support; `os.symlink` works; `conftest.py:68` pre-creates the fixture path, so the test's own `symlink_to` raises `FileExistsError`). Present at all three trees.
- `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F01..F12]` — the 12 strict xfails at `77dad38` (unresolved defects, not passes).

**No pytest test was added by this task.** The 12 cases are script cases with the IDs `C-01…C-12`; the `claim_ledger.py` scanner was not added to `tests/` and is not collected by pytest (it lives under my evidence directory, as the assignment requires until a repository-wide script is separately authorized).

## 7. Positive and negative controls

- **Positive control** — the unmodified tree: `C-04`, `C-05`, `C-06a`, `C-07` all `PASS`, i.e. the tool can report that a claim holds (it is not a "always red" generator).
- **Negative control** — a throwaway copy at `/tmp/ctl` with three injected defects: a fabricated `9999 passed` claim, two non-existent paths, and `arion frobnicate`. All three were detected by the corresponding detector; counters moved by exactly the expected amount. **The repository was never modified for this.**
- **What the controls do not cover:** the manual triage judgements (planned vs missing artefact; branch identifier vs commit id; illustrative vs real path) are mine, stated as mine, and reversible — each row quotes its citing line so a reviewer can overturn it in seconds.

## 8. Known limitations and blockers

1. **Historic counts beyond the two verified pins were not re-measured.** Every other `PINNED-NEIGHBOUR` row is classified by *form* only. Re-measuring all 36 would be ~36 × 3.4 min of suite runs; that is a coordinator decision, not something to do unilaterally.
2. **Tree-level reproduction only** (C-12): tarball + local `git init`. A commit-level reproduction would need the objects, which the server will not serve by SHA (`git fetch origin <sha>` → `couldn't find remote ref`).
3. **Two claims cannot be checked at all**: `6d8e477` and `7f3fd7f` do not resolve (§4.1b), so their numbers are beyond independent reach — that is the finding, not a gap in my method.
4. **Demo claims (`C-10`) are NOT RUN.** Demos write runtime state and several encode interaction scenarios; executing 21+ of them and adjudicating "passed" is out of scope for a ledger and belongs to whoever owns the milestone reports.
5. **Blocked, not silent:** there is still no canonical candidate ref and no CI run, so no part of this report is candidate evidence. Per Issue #77 §5 this is published as an interim **baseline / non-canonical** note; the ledger does not need the candidate, but the coordinator should know I did not wait on it silently.
6. **Issue comments remain blocked** for this integration (`Resource not accessible by integration`). Registry entry is therefore published in the PR #76 conversation, with the exact error committed to evidence (Issue #77 rule 9).
7. **`docs/coordination/**` is excluded from the corpus by design.** When the coordinator wants the *agents' own* reports audited for pinning, that is Fresh-01's lane and my scanner can be pointed at that directory with one argument change — I have not done so.

## 9. What I recommend, without doing any of it

Ordered by value per unit of risk, each requiring an owner's decision:

1. **Pin `architecture.md:1704` to a SHA, or delete the number.** Highest value line in the corpus; it is currently both unpinned and wrong for its tree. Owner: Agent 1 (ADR/docs ownership) with Agent 6 for a re-measurement on the candidate.
2. **Fix or annotate the two dangling CLI forms** (`arion goal rollback` → `goals`, `arion approvals resolve` → `approve`/`deny`). Operator-facing; a copy error means an operator cannot act. Owner: Agent 1 / Agent 16.
3. **Correct the three `docs/ADR-…` paths** in `m9-architecture-sequencing-proposal.md:356`. Mechanical, zero semantic risk. Owner: whoever holds that proposal.
4. **Resolve or retract the two unresolvable pins** (`6d8e477`, `7f3fd7f`). If the objects are gone, the numbers attached to them should be marked unavailable rather than left looking auditable. Owner: Agent 1.
5. **Adopt a one-line claim convention** for new documents: every count carries `<counts> at <sha> on <date>, command: <cmd>`. C-12 shows this is cheap and that it works.
6. **Leave the 125 unpinned historical lines alone.** They are archaeological; mass-editing them would destroy the record that the practice improved (m7 onward is pinned, m0/phase-transition/architecture are not). Mark them `UNPINNED` in the ledger and stop there.

## 10. Confirmation

**No production code was changed.** `git diff --stat main...HEAD -- arion tests scripts pyproject.toml docs/adr .github` is empty; the only additions on this branch are `docs/coordination/agent-reports/` and `docs/coordination/agent-evidence/fresh-agent-09/`. No ADR was edited, no documentation was rewritten, no release gate was touched, no CI workflow was created, nothing was merged, and no branch other than my own was pushed to. The negative control ran against a throwaway copy under `/tmp`, not against the repository.

Given: tested source `main@77dad38ed05e4992a471f86c205a626e96ab81a0`; additionally measured trees `2036fc3` and `64a7332` (tree-level); working branch `arena/f8e60dac-arion`; report commit `PENDING` (recorded by a docs-only follow-up commit); PR #76 kept open, unmerged, never force-pushed.
