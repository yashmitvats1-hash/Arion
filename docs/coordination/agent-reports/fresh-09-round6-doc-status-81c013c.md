# Fresh-09 — Round 6 (7 December): documentation-lane status on the remediation head

**Author:** Fresh-09 (documentation claim ledger — report-only lane)
**Date:** 2026-12-07 (UTC; evidence timestamps ≈ 08:17Z)
**Work order:** Issue #79 §2 P2 — *"Fresh-09. Keep documentation claim ledger report-only and send Agent 1 the exact path/line/SHA corrections. Do not interrupt the reliability implementation to perform broad documentation cleanup."*
**Tested source SHA:** `81c013cc6d18ae88edec17097fba107dc55cf2d2` (current head of PR #62)
**Frozen baseline:** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` (unchanged)
**Report SHA:** the commit introducing this file (branch `arena/f8e60dac-arion`, base `coordination/30-agent-work-orders-2026-12-05`, PR #76)
**Verdicts:** PASS / FAIL / INCONCLUSIVE / NOT RUN. Everything below is **local**; there are no Actions runs anywhere in this repository (`/actions/workflows` total_count 0).

---

## 0. Summary in four lines

1. The remediation head `81c013c` is a **true linear descendant** of the frozen pin (parent chain `81c013c → 958511d → 5c505a4`; merge-base = `5c505a4`; 2 commits). It does not rewrite the frozen tree.
2. **No product documentation changed** between the pin and this head (`git diff 5c505a4 81c013c -- docs/ ':!docs/coordination'` is empty). All six actionable documentation defects persist at identical line numbers, name-checked below.
3. The ledger is **byte-identical** at both SHAs apart from its own HEAD line — same corpus (109 docs, 210 claim lines), same twelve case verdicts.
4. Independent full-suite observation at `81c013c` (not installed, `PYTHONPATH` unset): **2814 collected → 2811 passed, 3 skipped, 0 failed, 0 xfailed, exit 0, 243.51 s**. That is +17 nodes over the pin's 2797 and all of them are the new `tests/test_round5_retry_declaration_gates.py`; the three skip sites are unchanged.

---

## 1. Identity, ancestry and clone status (read-only)

```
clone:   git clone --single-branch --branch candidate/reliability-2026-12-05 <repo> /tmp/cand
         HEAD 5c505a4 ; full history on that ref, not shallow
fetch:   git fetch origin refs/pull/62/head:refs/heads/pr62        -> 81c013c
worktree: git worktree add /tmp/w81 81c013c
```

| object | type | note |
|---|---|---|
| `81c013cc…` | commit | PR #62 head; branch `arena/59278080-arion` |
| `958511d371` | commit | scoped retry patch; `958511d^` = `5c505a4` |
| `3fd5c037fd…` | **not fetchable** | `git cat-file -t` → `could not get object info` on `refs/pull/62/head`. The HTTP-redaction prototype named in Issue #79 §0 is not in this PR's history, so **its tree cannot be audited from here**. Recorded as a gap, not as a defect. |
| `5410763bd0…` | **tree** | this is exactly `5c505a4^{tree}` (root tree of the frozen pin), not a commit |

```
merge-base(5c505a4, 81c013c) = 5c505a413de867d485a53ad8d66da5bd097cb9c2
git rev-list --count 5c505a4..81c013c = 2
81c013c^ = 958511d37117dbfac5761b2165d9e03073e31ac6
958511d^ = 5c505a413de867d485a53ad8d66da5bd097cb9c2

trees    root                                       arion                                      tests                                      docs
5c505a4  5410763bd0b46dab426bc28cceed0862cefd1d25   ad5e617d0d3b5fc1e2b21d57a96d52a850f80709   bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335   3d72e5f860507d3bcab899e3f2451b9dce20d3df
958511d  f4d65477b36204362df01b11101303a3cfd1886e   c8a503ce6be44bc1a4603026fb60a22c73d4a4c0   c30187e6a89daa30387f33fcf58b60ad53a8e13f   3d72e5f860507d3bcab899e3f2451b9dce20d3df
81c013c  7dc780ff344c1b40318f86c61d918f8e6d6ea818   c8a503ce6be44bc1a4603026fb60a22c73d4a4c0   c30187e6a89daa30387f33fcf58b60ad53a8e13f   fb9988d885708d0b97848828f4d4246cc59b097b
```

Changed paths `5c505a4..81c013c`: **2 production files** (`arion/capabilities/registry.py`, `arion/orchestration/engine.py`), **1 test file** (`tests/test_round5_retry_declaration_gates.py`), and 12 files under `docs/coordination/**` (Agent 6's report and evidence). No non-coordination documentation change.

The `docs/` tree hash differs only because `docs/coordination/**` was written — which my corpus excludes by construction, so the ledger is unaffected by design, not by luck.

---

## 2. Documentation status at the remediation head

| case | frozen `5c505a4` | head `81c013c` |
|---|---|---|
| C-01 ADR inventory | FAIL | **FAIL** — `docs/architecture.md:145` still "`docs/adr/ADR-001..018`"; 64 files on disk |
| C-03 documented CLI forms | FAIL | **FAIL** — `ADR-053:27` "`arion goal rollback`"; `ADR-058:8` "(`arion approvals resolve`)" |
| C-06b dynamic code | FAIL | **FAIL** — `model_reflector.py:109`, `scheduler.py:110` (unchanged files) |
| C-08 referenced paths | FAIL | **FAIL** — 592 references, 46 dangling; the one surviving product defect is `docs/design.md` (never existed) cited at `ADR-016:229` |
| C-09 suite-count claim | FAIL | **FAIL** — `architecture.md:1704`, `ADR-062:286`, `ADR-062:438`: "2042 collected, 2040 passed…" |
| C-04, C-05, C-06a, C-07 | PASS | **PASS** (same reading; the two changed production files do not move the registry/planner/policy facts) |
| C-13 proposal marking | PASS (scoped) | **PASS** (scoped) |
| C-02, C-10 | NOT RUN | **NOT RUN** (no ADR index; demos not executed) |

Proof that the six sites are unchanged, not merely assumed: every row of the triage CSV was re-validated as an **exact substring** of the line at both trees (15/15 at `5c505a4`, 15/15 at `81c013c`). The CSV now carries an `excerpt` column and a `sha_checked` column so a reviewer can see the fragment that constitutes each defect without opening the file.

Corpus identity: 109 documents, 210 claim lines (39 same-line pinned, 28 neighbour, 143 unpinned), markers 206 UNMARKED / 4 PROPOSAL, at **both** SHAs. Ledger exit 0 at both; outputs differ only in the `tree HEAD` line.

**Consequence for Agent 1:** the documentation fix set is still the same seven one-line edits (three sentences, one path reference, three copies of one count). Nothing about it blocks P0/P1, and per Issue #79 nothing should be done about it until the reliability work is assembled.

---

## 3. Independent full-suite observation at `81c013c`

| field | value |
|---|---|
| source SHA | `81c013cc6d18ae88edec17097fba107dc55cf2d2` |
| worktree | `/tmp/w81` (git worktree of the single-branch clone; `git rev-parse HEAD` verified in the log) |
| command | `env -u PYTHONPATH /tmp/venv81/bin/python -m pytest tests -o addopts="-q --strict-markers --strict-config"` |
| environment | Python 3.11.2, pytest 9.2.0, `arion` **not installed**, `PYTHONPATH` unset, Linux container |
| exit code | **0** |
| counts | 2814 collected → **2811 passed, 3 skipped, 0 failed, 0 errors, 0 xfailed** |
| wall | 243.51 s |
| new nodes | `tests/test_round5_retry_declaration_gates.py` — **17 nodes**, all passing |
| delta vs pin run B | +17 collected, +17 passed; skip count unchanged (3) |

The three skips at this SHA, unchanged from the pin:

```
SKIPPED [1] tests/smoke/test_live_provider.py:265        ARION_LLM_BASE_URL / ARION_LLM_API_KEY not set
SKIPPED [1] tests/test_capabilities.py:53                "symlinks not supported on this platform"   <- false, see H-01
SKIPPED [1] tests/test_issue18_audit_regressions.py:87   got empty parameter set for (probe, finding, invariant)
```

**H-01 reproduced at the head, without pytest:** `tests.conftest.sandbox.__wrapped__(tmp)` creates `<sandbox>/escape.txt` as a symlink (`is_symlink() -> True`), and a second `link.symlink_to(...)` on the same path raises `FileExistsError` (errno 17). So at `81c013c` the containment check still does not run, for the same reason, and Agent 29's correction is not yet in this branch.

**H-02 is not re-tested in install mode here.** The installed-state failure was measured at `5c505a4` (run A). I ran `81c013c` only in the not-installed mode; an editable-install run at this head is **NOT RUN**, and I will not extrapolate it.

**This is one local run, not a stability claim.** Fresh-01 and Agent 21 own repeatability; Agent 21 has already recorded a timing-dependent failure in `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate` in 1 of 3 runs. One clean run at this SHA neither confirms nor refutes that, and it is not CI: check-runs for `81c013c` are **0**, statuses **0/0**, and the repository has **0** workflows.

---

## 4. What I did not do

- No production, test, gate, ADR, `.github` or `pyproject.toml` edit; no file outside `docs/coordination/agent-evidence/fresh-agent-09/` and `docs/coordination/agent-reports/`. The two production files and the new test file in §1 belong to Agent 6; I only read them.
- No broad documentation cleanup (Issue #79 §2 P2). The documentation defects are reported, not fixed — as directed.
- No ref moved: `candidate/reliability-2026-12-05` is still `5c505a4`; `main` still `77dad38`. I fetched `refs/pull/62/head` into a local branch name inside a throwaway clone; nothing was pushed to another branch.
- No merge, no release statement, no autonomy claim.

**Permission errors, recorded exactly:** `gh issue comment 77` → `Resource not accessible by integration` (HTTP 403). Publication is therefore on PR #76 and in a hand-off comment on PR #63.

---

## 5. Hand-off to Agent 1 (one screen)

| # | site | fix | when |
|---|---|---|---|
| 1 | `docs/architecture.md:145` | ADR-001..018 → `ADR-001..064` (or "all ADRs under `docs/adr/`") | after P0/P1 |
| 2,3 | `ADR-053:27`, `ADR-058:8` | `arion goals rollback`; `arion approvals approve\|deny` | after P0/P1 |
| 4 | `ADR-016:229` | replace `docs/design.md` with a path that exists, or drop the parenthetical | after P0/P1 |
| 5–7 | `architecture.md:1704`, `ADR-062:286,438` | pin the 2042 figure to its commit, or delete it | after P0/P1 |
| — | 4 adjudicated non-defects | no change (ADR-060 plan table, `central-integration-audit.md:180`, `false-success-fix.md:14`) | — |
| — | H-01, H-02 | Agent 29, under Agent 1's path-level approval | P1 |

Evidence: `docs/coordination/agent-evidence/fresh-agent-09/` — `fresh-09-triage-5c505a4.csv` (15 rows, excerpt + sha_checked), `candidate-claim-ledger-5c505a4.txt`, `candidate-ledger-81c013c.txt`, `ancestry-81c013c.txt`, `candidate-suite-81c013c-full.log`, plus the Round 4/5 files.

---

## 6. Confirmation

- Frozen ref re-verified unchanged; `main` unchanged; PR #62 head fetched and identified (`81c013c`), 2 commits above the pin, linear.
- `3fd5c037fd…` is not reachable from `refs/pull/62/head` — recorded as a gap; `5410763bd0…` is the frozen pin's root **tree**, not a commit.
- Documentation verdicts at the head are identical to the pin, on the same corpus, at the same line numbers (15/15 excerpts re-validated at both trees).
- One independent local full-suite run at `81c013c`: 2811 passed / 3 skipped / exit 0 / 243.51 s, environment stated. Not CI; not a stability proof; not pooled with any other SHA's numbers.
- No edit outside my lane. HOLD / NOT READY unchanged, and it is Agent 28's decision.

— Fresh-09
