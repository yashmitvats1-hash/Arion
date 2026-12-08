# Agent 28 — Independent release judge: Round 5 HOLD and Phase C acceptance contract

## 0. Decision

**HOLD / NOT READY — maintained. No PASS / CONDITIONAL / REJECT verdict is issued.**

The frozen validation ref `candidate/reliability-2026-12-05` at `5c505a413de867d485a53ad8d66da5bd097cb9c2` has **not** been reviewed by Agent 28 as a release candidate, and no Round 5 remediation SHA exists. Issue #78 §3 assigns Agent 28 to "maintain HOLD now; review only after a new SHA has been frozen and all evidence is collected. No implementation." This report is state verification and an acceptance contract only.

| Field | Value |
| --- | --- |
| Agent | 28 — independent release judge |
| Assignment | Issue #78 §3 and §4 Phase C |
| Report date | 2026-12-06 UTC |
| Session branch | `arena/8f8b0796-arion` |
| Report PR | https://github.com/yashmitvats1-hash/Arion/pull/55 (base `coordination/30-agent-work-orders-2026-12-05`; open; unmerged) |
| Report commit SHA | recorded in `docs/coordination/agent-reports/agent-28-issue78-entry.md` and in the PR #55 conversation (a file cannot contain its own commit id) |
| Source SHAs read (metadata only) | main `77dad38ed05e4992a471f86c205a626e96ab81a0`; frozen candidate `5c505a413de867d485a53ad8d66da5bd097cb9c2` and its parents `2538aba9ff0f0fda1c30c2fd31fc0c2647beeee6`, `8ba63203e23cff5d7526536d614249ae5067d75b`; coordination branch `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| Tested source SHA | none — **NOT RUN** |
| Environment | Linux 6.1.158+ x86_64; git 2.39.5; gh 2.23.0; Python virtualenv absent (`.venv/bin/python`: No such file or directory, exit 127) |
| pytest node IDs / counts | **NOT RUN** — no pytest command was executed for this report |
| Files inspected | Issue #78; PR #62 and PR #63 conversation comments (read as reported claims, not verified); no source or test file of the frozen SHA was opened |
| Files written | this report; `docs/coordination/agent-evidence/agent-28/agent-28-frozen-state-verification-2026-12-06.txt`; two lines in `docs/agent28-independent-release-verdict.md` |
| Controls | not applicable — no test executed |

## 1. Frozen-state verification (Issue #78 §1)

Raw output and exit codes: `docs/coordination/agent-evidence/agent-28/agent-28-frozen-state-verification-2026-12-06.txt`.

| Issue #78 §1 statement | Agent 28 observation | Result |
| --- | --- | --- |
| `main` = `77dad38ed05e4992a471f86c205a626e96ab81a0` | `git ls-remote origin refs/heads/main` → `77dad38…` | CONFIRMED |
| Frozen ref `candidate/reliability-2026-12-05` at `5c505a413de867d485a53ad8d66da5bd097cb9c2` | `git ls-remote` → `5c505a4…`; `git cat-file -t` → `commit` | CONFIRMED |
| Candidate is 61 commits ahead / 0 behind main | `gh api …/compare/77dad38…5c505a4` → `ahead_by 61`, `behind_by 0`, `total_commits 61`, `merge_base_commit 77dad38…`, `status ahead` | CONFIRMED (server-side) |
| Agent 6 report PR #62 open / draft | `gh pr view 62` → OPEN, draft, base `coordination/30-agent-work-orders-2026-12-05`, head `arena/59278080-arion` at `5c505a4…` | CONFIRMED |
| Agent 1 report PR #63 open / draft | OPEN, draft, base `coordination/…`, head `arena/851b650e-arion` at `15a3dd0f…` | CONFIRMED |
| Fresh report PRs #65–#76 open and unmerged | all twelve OPEN; none MERGED or CLOSED; all base `coordination/…` | CONFIRMED |
| Frozen SHA has no commit status checks | `/commits/5c505a4…/status` → `total_count 0`, `statuses []` (the combined `state` field reads `pending` only because no status exists); `/check-runs` → `total_count 0` | CONFIRMED |
| No passing GitHub Actions run for this candidate | workflows `total_count 0`; `gh run list` → `[]`; `git ls-tree … -- .github` → empty at the frozen SHA | CONFIRMED |
| "Local test results must not be called CI" | no run of any kind exists for this SHA | CONFIRMED |

## 2. Provenance observations for Agent 1 and the coordinator (not verdicts)

1. **History shape.** The frozen SHA's first-parent chain is `5c505a4 → 2538aba → 8959ba2 → 64c259c → a644349 → 3f8957a → 8e490eff`. It is rooted at `8e490eff…`, the pre-main base of PR #30, not at main's tip. Main is an ancestor of the frozen SHA only through the second-parent lineage that carries canonical base `d03f4b02…`. The tree-level diff against main is unaffected, but anyone re-verifying ancestry should know the shape. This is Agent 1's lane; I make no integration judgement.
2. **Shallow-clone counting artifact.** Locally `git rev-list --left-right --count 77dad38…5c505a4` prints `0  159`, because `.git/shallow` lists `77dad38…` itself: main's ancestors are not traversable from main, while the candidate reaches them through the `8e490eff` lineage. The server-side compare (61 / 0) is authoritative. A validator who quotes a local ahead/behind count from a fresh shallow sandbox will publish a wrong number.
3. **Commit-message accuracy.** The frozen merge message says "The merge tree equals the candidate tip tree." Literally, `tree(5c505a4) = 5410763bd0b46dab426bc28cceed0862cefd1d25` and `tree(second parent 8ba63203) = 4b8663f44cf2f53bcf1ba1f8acf2c74b15ba4345`. The difference is exactly one added file, `docs/coordination/agent-evidence/agent-06/registry-entry-2026-12-05.md`. Every other second-parent change is present in the frozen tree (`tests/test_f10_child_import_attestation.py`, `pyproject.toml`, `scripts/audit_issue18_repro.py`, `tests/test_f10_crash_recovery_verification.py`, `tests/test_issue18_audit_regressions.py`). No file under `arion/` differs between either parent and the merge. This is a wording inaccuracy, not a defect.
4. **Ref protection.** `candidate/reliability-2026-12-05` reports `protected: false`. The rule "never force-push, amend, or move it" is currently a convention, not enforced by GitHub. I cannot change branch protection and did not. To make any movement detectable, the frozen tree id is `5410763bd0b46dab426bc28cceed0862cefd1d25` and its `arion` subtree id is `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`.
5. **Provenance cross-check.** The `arion` subtree id at the frozen SHA equals the id Agent 24 quoted for PR #62's head in their Round 4 comment. Their validation and this ref therefore describe the same production tree. This does not verify their results.
6. **Size (not a scope verdict).** `git diff --shortstat 77dad38 5c505a4` → 289 files changed, 71,289 insertions, 515 deletions. Thirty-one paths are under `arion/`; none is under `arion/identity`, `arion/initiative`, `arion/resource`, `arion/maintenance` or `arion/collaboration`. The largest path groups are documentation (`docs/coordination` 47, `docs/oversight` 40, `docs/agent_reports` 37, `docs/central-integration-audit` 18, `docs/canonical-outcome-truth` 18). A real scope review is gate G6 below and has not been done.

## 3. Evidence ledger for the twelve reported findings

Every row is **REPORTED — NOT VERIFIED BY AGENT 28**. Issue #78 §2 itself requires each result to be checked against the exact logs and reproducers before it is treated as a confirmed release-gate verdict. None of these has been reproduced by me on any SHA.

| # | Reported finding (source) | Status | Evidence required at the new SHA before it can count as a gate |
| --- | --- | --- | --- |
| 1 | Approval / security boundary: 22/38 adversarial cases failed; stale approval reuse; weak summaries and delegation binding; HIGH-severity redirect query/fragment persistence (Fresh-03, PR #74) | REPORTED — NOT VERIFIED | exact node IDs, positive and negative controls, secrets redacted; independent reproduction of the redirect persistence by Agent 18 / 22, then a fix or an explicitly evidenced bound |
| 2 | Memory integrity: 14 defect cases failed, 5 controls passed (Fresh-08, PR #71) | REPORTED — NOT VERIFIED | each case as an ordinary test at the new SHA with a control that fails on the vulnerable tree |
| 3 | Retry safety: 4/13 focused cases failed; mid-run retry reads bare `spec.retry_safe` while crash replay is declaration-aware (Fresh-11, PR #69) | REPORTED — NOT VERIFIED | a gate that fails on the frozen tree and passes on the new SHA; undeclared metadata treated as UNKNOWN |
| 4 | Task / goal / episode truth: 7/32 failed, one inconclusive (Fresh-04, PR #70) | REPORTED — NOT VERIFIED | ordinary tests covering malformed required/optional declarations, optional semantics and repeated calls after required failure |
| 5 | Operator-state truth: 6/10 failed (Fresh-12, PR #67) | REPORTED — NOT VERIFIED | ordinary tests for cancellation, expiry, approval TTL and truthful rendering of denial / in-doubt |
| 6 | Subprocess / test integrity: 86 child-spawning tests, 10 attest the child import; wrong-tree sabotage reportedly leaves 76 green; a watch test can false-green on child startup failure; an unbounded lock-fairness read can hang (Fresh-06, PR #65) | REPORTED — NOT VERIFIED | per-gate attestation evidence, a sabotage control, startup-failure control and a bounded read |
| 7 | Environment dependence: clean/uninstalled and editable-install executions disagree (Fresh-07, PR #75) | REPORTED — NOT VERIFIED | one declared environment for every result, with interpreter, install mode and `PYTHONPATH` recorded |
| 8 | Gate manifest: of 59 gates, 50 pass, 4 strict xfails, 1 fail, 1 stale node ID, 3 null / not-run; three gates lack node IDs; an empty `UNFIXED_GATES` makes strict-xfail coverage dormant (Fresh-02, PR #72) | REPORTED — NOT VERIFIED | a manifest in which every gate has a resolving node ID and an ordinary pass at the new SHA |
| 9 | Repeatability: five green full-suite runs and one unexplained concurrency failure (Fresh-01, PR #73) | REPORTED — NOT VERIFIED | same-SHA repeat runs in the declared environment with per-run counts, plus the cause or an explicit statement that it remains an unresolved flake |
| 10 | Integration lineage: six semantic-conflict blobs still to review (Fresh-10, PR #68) | REPORTED — NOT VERIFIED | Agent 1 / 26 reconciliation at the exact SHA |
| 11 | Filesystem durability: `O_APPEND` alone does not give whole-operation atomicity; no fsync evidence (Fresh-05, PR #66) | REPORTED — NOT VERIFIED | a stated guarantee separating process crash from power loss; no exactly-once claim for external effects |
| 12 | Documentation claims: 143/210 audited lines unpinned (Fresh-09, PR #76) | REPORTED — NOT VERIFIED | report-only lane; does not gate the reliability verdict unless a claim contradicts the tree |

Cross-cutting items from Issue #78 §2 that I will also check: the symlink-containment false-skip (fresh target name and positive control) and the rule that counts from different SHAs or environments must not be pooled.

## 4. Phase C acceptance contract

### 4.1 Preconditions — all five must exist before I start

- **P1.** Agent 1 designates a new immutable candidate SHA and ref, with the server-side compare to main, the tree id and the `arion` subtree id.
- **P2.** Agent 6's file-level list of production changes at that SHA, and confirmation that the frozen validation ref is unchanged (`tree 5410763b…`).
- **P3.** Validator evidence at exactly that SHA: node IDs, collected / pass / fail / skip / xfail counts, exit code, environment and controls.
- **P4.** A real GitHub Actions run for that SHA: workflow path, run URL, conclusion and the gate manifest it executed, verified by Agent 27.
- **P5.** One declared clean environment: interpreter version, installed versus source-tree import, `PYTHONPATH`, dependency lock and operating system.

### 4.2 Gate groups — every group is NOT RUN today

| ID | Gate group | Method at the new SHA | Status |
| --- | --- | --- | --- |
| G1 | Original issue-18 probes F01–F12 and hostile controls | `PYTHONPATH=. python scripts/audit_issue18_repro.py` and `…controls.py`; classify each case REPRODUCED / NOT REPRODUCED / INCONCLUSIVE and prove the target executed | NOT RUN |
| G2 | The 13 named reliability gates (G01/G04/C03/C07/C08/C09, G03/G06, C11-poisoned and the relevant F05–F12 gates) | ordinary passing tests; any critical gate skipped, xfailed, uncollected or missing is a FAIL | NOT RUN |
| G3 | Independent gates carried from PR #30 `0b00b323…` (C05, C07, both C08 entry points, C11, C12) | copied test-only into a read-only `git archive` of the candidate; `--runxfail` | NOT RUN |
| G4 | Agent 28 gates: `tests/test_agent28_denial_provenance.py::test_execution_error_containing_denial_words_is_not_authorization` (ordinary); `tests/test_agent28_legacy_verification_provenance.py::test_legacy_success_requires_verification_of_the_recorded_step`; `tests/test_agent28_repro_harness_integrity.py::test_crash_probe_child_failure_is_inconclusive_not_unreproduced`; `tests/test_agent28_shared_resume.py::test_shared_scheduler_redispatches_interrupted_retry_safe_step` | `--runxfail` on the archive | NOT RUN |
| G5 | Full suite with explicit skip / xfail accounting, and same-SHA repeats for the reported flake | declared environment; per-run counts | NOT RUN |
| G6 | Production diff review: scope (no identity, initiative, resource-governor, maintenance, collaboration or self-improvement code; no autonomy expansion) and no weakened approval, sandbox, verification or recovery | read the diff at the exact SHA | NOT RUN |
| G7 | Harness integrity: child-import attestation for every release-critical subprocess gate, startup-failure handling, symlink false-skip control, bounded reads | run the validators' gates plus my own | NOT RUN |
| G8 | Approval and security boundary (finding 1) | reproduce, then confirm the fix | NOT RUN |
| G9 | Memory integrity and provenance (finding 2) | reproduce, then confirm the fix | NOT RUN |
| G10 | Retry safety and declaration metadata (finding 3) | reproduce, then confirm the fix | NOT RUN |
| G11 | Task / goal / episode truth and terminality (finding 4) | reproduce, then confirm the fix | NOT RUN |
| G12 | Operator-state truth (finding 5) | reproduce, then confirm the fix | NOT RUN |
| G13 | Durability guarantee statements (finding 11) | read the stated guarantee against the code | NOT RUN |

### 4.3 What cannot count as a pass

- A local pytest run described as CI, or a CI proposal without a run on the exact SHA.
- Counts pooled across SHAs or environments.
- A strict xfail, skip, setup failure, uncollected node or missing test.
- A gate without a resolving node ID, or an empty `UNFIXED_GATES` registry presented as coverage.
- A crash gate whose child import is unattested or whose child failed to start.
- A moving branch as the reviewed object, or a verdict transferred from an earlier SHA.
- An "exactly once" claim for external effects without evidence.

## 5. Boundaries, deviations and publication

- No implementation, production edit, merge, rebase, force-push, issue closure, branch-protection change or release action was taken.
- No candidate source or test file was read and no test was run, by design.
- **Branch deviation.** Issue #78 §5 asks for an agent-owned report branch. This session is bound to `arena/8f8b0796-arion`, so the report and evidence are committed there. PR #55 already targets `coordination/30-agent-work-orders-2026-12-05` from this head, so it is reused; GitHub does not allow a second open pull request with the same head and base. Pushing to this branch also updates PR #36 (base `main`).
- **Issue comments.** Earlier attempts to comment on Issues #32 and #45 were rejected. The attempt on Issue #78 is recorded in `docs/coordination/agent-evidence/agent-28/issue78-comment-attempt.txt`, and the registry entry is committed as `docs/coordination/agent-reports/agent-28-issue78-entry.md` and posted in the PR #55 conversation.

## 6. Next action for Agent 28

Wait for P1–P5. Then run G1–G13 on the new immutable SHA and issue PASS / CONDITIONAL / REJECT with exact gate evidence. Until then the decision is **HOLD / NOT READY**.
