# Fresh-09 — Round 5 triage dossier: documentation claims at the frozen pin

**Author:** Fresh-09 (documentation claim auditing, report-only lane)
**Date:** 2026-12-06
**Round:** 5 (Issue #78, §3: "Fresh-09: continue the documentation claim ledger as report-only; submit exact line/SHA evidence to Agent 1 for triage")
**Source SHA audited:** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`
**Report SHA:** the commit named in the PR #76 comment that introduced this file (branch `arena/f8e60dac-arion`, base `coordination/30-agent-work-orders-2026-12-05`)
**Machine-readable companion:** `docs/coordination/agent-evidence/fresh-agent-09/fresh-09-triage-5c505a4.csv` (15 rows, one per adjudicated site)
**Verdict vocabulary:** PASS / FAIL / INCONCLUSIVE / NOT RUN — per Issue #78 §5.

---

## 0. What this adds to the Round 4 report

The Round 4 report (`fresh-agent-09-candidate-claim-ledger-5c505a4.md`) established *which cases fail* at the pin. This dossier does the thing Issue #78 asks for: it gives Agent 1 **one row per defect site** — exact `file:line`, the sentence as it exists at the pin, the correct value at the pin, a class, and an owner — so triage does not require re-running anything.

It also carries three corrections to my own Round 4 report (§3). Two of them are measurement-convention corrections that Fresh-01 raised on PR #62; one is a precision fix on a claim I made too cleanly.

---

## 1. Frozen state re-verified today (2026-12-06)

```
git ls-remote origin refs/heads/candidate/reliability-2026-12-05
  -> 5c505a413de867d485a53ad8d66da5bd097cb9c2      (unchanged)
git ls-remote origin refs/heads/main
  -> 77dad38ed05e4992a471f86c205a626e96ab81a0      (unchanged)

gh api .../commits/5c505a4/check-runs  -> total_count 0
gh api .../commits/5c505a4/status      -> state: pending, total_count: 0
```

No Actions run exists for this SHA. Nothing in this dossier is CI, a gate, or a release verdict. I have not moved, amended or force-pushed the frozen ref, and I have not written outside `docs/coordination/**`.

---

## 2. Exact-line evidence at the pin

All fifteen rows are in `fresh-09-triage-5c505a4.csv`. The table below is the triage view.

| # | case | site | as written at the pin | correct at `5c505a4` | class | owner |
|---|---|---|---|---|---|---|
| 1 | C-01 | `docs/architecture.md:145` | "`docs/adr/ADR-001..018` — approved architecture decisions." | 64 files, `ADR-001`..`ADR-064` | stale inventory | docs lane |
| 2 | C-03 | `docs/adr/ADR-053-latest-plan-coordination-authority.md:27` | "the documented `arion goal rollback` funnel, ADR-016" | `arion goals rollback` (`cli.py:201`; ADR-016:444,590 use it) | wrong form | docs lane |
| 3 | C-03 | `docs/adr/058-m6a-authenticated-approval-api.md:8` | "a local CLI (`arion approvals resolve`)" | `arion approvals approve|deny` (choices `list, show, approve, deny`; live exit 2) | wrong form | docs lane |
| 4 | C-06b | `arion/memory/model_reflector.py:109` | `__import__('arion.observability.events', fromlist=['AuditEvent'])` | contradicts "no dynamic code execution anywhere in the core" | literal-arg `__import__`, wording only | Agent 6 (code), Agent 1 triage |
| 5 | C-06b | `arion/orchestration/scheduler.py:110` | `__import__('time').sleep(s)` | same | literal-arg `__import__`, wording only | Agent 6 (code), Agent 1 triage |
| 6 | C-08 | `docs/adr/ADR-016-durable-goal-management.md:229` | "the task hits a RACE (`docs/design.md` turned binary)" | `docs/design.md` has **0 commits in this repository's history** | genuine stale reference | docs lane |
| 7 | C-08 | `docs/adr/060-m7-verified-outcome-execution.md:427` | "`arion/capabilities/move.py` — **new** (M7-B)" | file never existed; **ADR-060:3 already says "M7-B deliberately not implemented — blocked by D8"** | **not a defect** — self-disclosed plan table | note only |
| 8 | C-08 | `docs/adr/060-m7-verified-outcome-execution.md:435` | "`tests/test_move_capability.py` — **new**" | same disclosure | **not a defect** | note only |
| 9 | C-08 | `docs/central-integration-audit.md:180` | "…for a `.github/workflows/ci.yml` lane that exists on no branch" | the sentence **is** the report that the path is absent | **not a defect** | note only |
| 10 | C-08 | `docs/false-success-fix.md:14` | "(`scripts/repro_chains.py`, 15 cases / 25 observations)" | script has 0 commits; the document is a Round 2.2 report on `arena/59278080-arion` | historical, own-branch context | note only |
| 11 | C-09 | `docs/architecture.md:1704` | "**Suite:** 2042 collected, 2040 passed, 2 skipped, 0 failed, exit 0." | 2797 collected at the pin; claim carries no commit id | unverifiable current-tense count | docs lane |
| 12 | C-09 | `docs/adr/ADR-062-…-capability-declaration-contract.md:286` | "The suite is green again: **2042 collected, 2040 passed, 2 skipped, 0 failed," | same | repeat | docs lane |
| 13 | C-09 | `docs/adr/ADR-062-…:438` | "Full suite at M9-B.2 HEAD: **2042 collected, 2040 passed, 2 skipped, 0 failed," | same | repeat | docs lane |
| 14 | H-01 | `tests/conftest.py:56` + `tests/test_capabilities.py:50-53` | skip reason: "symlinks not supported on this platform" | the skip is `FileExistsError`; the fixture already created `<sandbox>/escape.txt` | harness false skip | Agent 29 (Agent 1 ownership decision) |
| 15 | H-02 | `tests/test_f10_child_import_attestation.py:80` | "A standalone run that cannot import the candidate must not print a verdict." | true only when `arion` is not installed; with `pip install -e .` the node fails | environment coupling | Agent 29 / Agent 27 |

### 2.1 Consequences for triage

- **Actionable documentation defects: 6 sites** (rows 1–3, 6, 11–13): one inventory, two CLI forms, one never-existing path, three copies of one unpinned count.
- **Adjudicated not-a-defect: 4 sites** (rows 7–10). Each was a scanner hit whose surrounding document already discloses the fact — a plan table in an ADR that says the slice is not implemented, a sentence whose content *is* "this path exists on no branch", and a round report about another branch. Reporting these as documentation errors would be wrong.
- **Code sites: 2** (rows 4–5). The claim is in the documentation; the code is not defective. The fix is one of two words in `architecture.md`, or a one-line comment. **Nothing here justifies a production change**, and if Agent 6 touches these lines it must be a pure no-op refactor with its own evidence — otherwise C-06b should simply be closed as "wording superseded".
- **Harness: 2** (rows 14–15), both already assigned to Agent 29 by Issue #78 §3 and §2 cross-cutting.

### 2.2 The C-08 tail, precisely

592 references, 46 dangling (Round 4). Of those 46, **23 are inside `docs/agent_reports/**`** (round reports naming files planned at the time), **8 are scanner artefacts** (backtick fragments truncated at a hyphen, e.g. `tests/test_resource_`), and the rest are the six sites above plus removed-script and `.github` references. The documentation defect that survives triage is small and specific: `docs/design.md` is referenced as if it existed, in three documents, and never has.

---

## 3. Corrections to my own Round 4 report

I would rather correct these myself than have a reviewer find them.

### 3.1 Commit-count conventions (raised by Fresh-01 on PR #62)

Fresh-01 is right that "61 ahead / 13 after the base" are convention-dependent and that the number should not be quoted without the comparator. On a fresh single-branch clone of the candidate, measured today:

| command | result |
|---|---|
| `git rev-list --count 77dad38..5c505a4` | **61** |
| `git rev-list --count --ancestry-path 77dad38..5c505a4` | 59 |
| `git rev-list --count --first-parent 77dad38..5c505a4` | 6 |
| `git rev-list --count --no-merges 77dad38..5c505a4` | 59 |
| `git rev-list --count 77dad38...5c505a4` (symmetric) | 61 |
| `git merge-base 77dad38 5c505a4` | `77dad38` (main is an ancestor) |
| `git rev-list --count d03f4b02..5c505a4` | 13 |

Fresh-01's figure of 159 total did **not** reproduce from this clone. I cannot reproduce their comparator either, so I will not adjudicate it; what I can state convention-free is:

- `main` is an ancestor of the pin, so the pin is **0 behind**;
- the pin is a **merge commit** with parents `2538aba9` and `8ba6320`;
- `git diff --stat 8ba6320 5c505a4` = **one added file, `docs/coordination/agent-evidence/agent-06/registry-entry-2026-12-05.md` (+67)** — no code, no tests;
- the `arion/` tree is `ad5e617d…` at the pin, at `8ba6320` **and** at `2538aba9`; the `tests/` tree is `bba9a3b9…` at the pin and at `8ba6320`, and differs at `2538aba9` (`0beec2e5…`). The pin's test tree therefore comes from `8ba6320`.

From here on I will quote the invariant (0 behind; 2 parents; subtree hashes; one-file delta from `8ba6320`) and give the count with its command.

### 3.2 "No `arion/**` change after `e0905fd`" — precise version

Round 4 said the diff is empty, and that is still true: `git diff --stat e0905fd 5c505a4 -- arion/` → **0 lines**. But one commit *after* `e0905fd` does touch `arion/`: `3f8957a` ("Reliability candidate + Agent 6 report (re-committed after a third sandbox reset)", 263 files, 31 of them under `arion/`). Its content was already present at `e0905fd`, so the net tree is unchanged. The correct sentence is: *"no net `arion/**` change after `e0905fd`; one commit (`3f8957a`) re-commits content already present at `e0905fd`."*

### 3.3 Reproducibility of the Round 4 ledger after the sandbox reset

The workspace and `/tmp` were reset between turns. I re-cloned the pin and re-ran the ledger today:

```
git clone --branch candidate/reliability-2026-12-05 --single-branch <repo> /tmp/cand   # HEAD 5c505a4
PYTHONPATH=/tmp/cand python3 docs/coordination/agent-evidence/fresh-agent-09/claim_ledger.py /tmp/cand
  -> exit 0
diff (committed evidence file vs today's run, normalising the injected FRESH09_MEASURED string) -> 0 lines
```

The Round 4 evidence is reproducible from the pin alone: 109 documents, 210 claim lines, 12 case rows, same verdicts. Python 3.11.2, stdlib only; the suite is **not** re-run in this turn (see §6).

---

## 4. Answer to Issue #78 §2.12 and the cross-cutting sentence

Issue #78 states: *"Documentation claims — Fresh-09, PR #76: 143/210 audited claim lines were reported as unpinned, with stale architecture/ADR inventory and test-count statements."*

Confirmed, and refined:

- 143/210 unpinned is exact (39 same-line pinned, 28 neighbour) at `5c505a4`.
- "stale architecture/ADR inventory" = row 1 above (one sentence, one file).
- "test-count statements" = rows 11–13: **one** claim, repeated three times, with no commit id. It is not a wrong count for an old tree; it is a count that no reader can check.
- The bulk of the 143 unpinned lines are **ADR per-commit baselines** (`1,438 passed at 4e2ab87`, etc.). Those are historical records, and I do **not** report them as defects. Unpinned is a property; only the current-tense claims (rows 11–13) are defects.

Issue #78 cross-cutting: *"the symlink-containment test can false-skip because its target already exists; a fresh target name and positive control are required."*

Confirmed, with the mechanism: `tests/conftest.py:56` (`sandbox`) already creates `<sandbox>/escape.txt` as a symlink; `tests/test_capabilities.py:50` then calls `link.symlink_to(outside)` on that same path and receives `FileExistsError` (errno 17), which its `except OSError` converts into `pytest.skip("symlinks not supported on this platform")`. Symlinks work on this machine (`ln -s` succeeds; the error reproduces without pytest — evidence `candidate-symlink-skip-mechanism.txt`). Consequence: **the containment check has not executed in either Round 4 suite run**, so "3 skipped" is three different things and none of them is benign.

---

## 5. Where the documentation lane touches the frozen SHA

Nothing in this lane requires a code change. Rows 1–3, 6, 11–13 are single-line text edits in documents that are *not* in the reliability path; rows 7–10 need no change at all; rows 4–5 are a wording decision for the code owner.

If Agent 1 wants these fixed in the remediation branch, the minimal set is seven one-line edits (three CLI/inventory sentences, one path reference, three copies of one count). They should be a separate commit, labelled documentation, and they must not be bundled with reliability fixes in a way that changes the meaning of a test count.

---

## 6. Environment and what was / was not run this turn

| item | value |
|---|---|
| ledger run today | `PYTHONPATH=/tmp/cand python3 claim_ledger.py /tmp/cand`, exit 0, Python 3.11.2, stdlib only |
| clone | fresh `--single-branch` of `candidate/reliability-2026-12-05`, HEAD `5c505a4`, not installed |
| full suite today | **NOT RUN.** No new pytest execution happened in this turn, so no new test counts are claimed. |
| suite numbers quoted | from the Round 4 runs, environment stated with each: A (editable install) 1 failed / 2793 passed / 3 skipped / exit 1; B (not installed) 2794 passed / 3 skipped / exit 0; 2797 collected; 238.45 s / 238.51 s; `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly` is the single failing node in A |
| skip node IDs | `tests/smoke/test_live_provider.py::test_live_provider_full_path`; `tests/test_capabilities.py::test_escape_via_symlink_blocked`; `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` |
| controls | four negative controls on throwaway copies (Round 4, `nc/negctl-1..4.txt`) each moved the intended case only; ledger output byte-identical across repeats; live CLI control (`arion --help` exit 0; `arion control status` exit 2; `arion approvals resolve` exit 2) |

**Permission errors, recorded exactly:**
- `gh issue comment 77` → `Resource not accessible by integration` (HTTP 403), repeatedly, and again this round. Publication therefore happens on PR #76, which is open and unmerged, and by comment on PR #63 for Agent 1's attention.

---

## 7. Limits

- This is a documentation audit. It does not measure reliability, and a green suite in any environment would not change that.
- The classifier is mine and heuristic in two places (marker scoping, filename cue); every residual is listed by `file:line` so a reviewer can overrule it without re-running anything (§2 table).
- I did not adjudicate Fresh-01's 159; I state my own comparators and the convention-free invariants.
- Rows 7–10 are my adjudication, not a verdict from the coordinator. If Agent 1 disagrees, the CSV keeps them visible.
- Nothing here authorises a merge, a release, or an autonomy change. The decision remains **HOLD / NOT READY**, and it is Agent 28's to make.

---

## 8. Confirmation

- Pin re-verified unchanged: `5c505a4…`; `main` unchanged at `77dad38…`; 0 check runs, 0 statuses.
- 15 adjudicated sites, each with exact `file:line`, quoted text, correct value, class, owner, and source SHA (`fresh-09-triage-5c505a4.csv`).
- 6 actionable documentation defects; 4 adjudicated not-a-defect; 2 code sites (wording only); 2 harness defects (Agent 29).
- Self-corrections published: commit-count convention (§3.1), `arion/**` wording (§3.2), reproducibility after reset (§3.3).
- No file outside `docs/coordination/agent-evidence/fresh-agent-09/` and `docs/coordination/agent-reports/` was written. No production, test, gate, ADR, `.github` or `pyproject.toml` change. No ref moved. No merge.

— Fresh-09
