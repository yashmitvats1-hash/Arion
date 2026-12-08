# Agent 28 — Independent release judge: Issue #79 status (HOLD) and Round 6 acceptance contract

## 0. Decision

**HOLD / NOT READY — maintained. No PASS / CONDITIONAL / REJECT verdict is issued.**

Issue #79 §4: "Agent 28 evaluates only after a new SHA is frozen." No new immutable candidate exists. The frozen baseline `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` has not been reviewed by Agent 28 as a release candidate. This report is reference verification, an independent ancestry audit of the two Agent 6 reference commits, and the Round 6 acceptance contract.

| Field | Value |
| --- | --- |
| Agent | 28 — independent release judge |
| Assignment | Issue #79 §4 (end-of-day gate) and §5 (mandatory reporting) |
| Report PR | https://github.com/yashmitvats1-hash/Arion/pull/55 (base `coordination/30-agent-work-orders-2026-12-05`; open; unmerged) |
| Report commit SHA | recorded in `docs/coordination/agent-reports/agent-28-issue79-entry.md` and in the PR #55 conversation |
| Session branch | `arena/8f8b0796-arion` (shallow clone; `.git/shallow` lists main's tip) |
| Source SHAs read (metadata only) | main `77dad38ed05e4992a471f86c205a626e96ab81a0`; frozen `5c505a413de867d485a53ad8d66da5bd097cb9c2`; `958511d37117dbfac5761b2165d9e03073e31ac6`; `81c013cc6d18ae88edec17097fba107dc55cf2d2`; `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf`; `ba3308ec8330b32e11da87ba2dfa44f3bbd49424` |
| Tested source SHA | none — **NOT RUN** |
| Environment | Linux x86_64; git 2.39.5; gh 2.23.0; Python virtualenv absent (exit 127). Capture time and every exit code are in the evidence file |
| pytest node IDs / counts | **NOT RUN** |
| Files inspected | Issue #79; the coordination handoff note of 2026-12-06 (read as reported claims); no source or test file of any candidate or patch commit was opened |
| Files written | this report; `docs/coordination/agent-evidence/agent-28/agent-28-issue79-reference-verification-2026-12-07.txt` |
| Local or GitHub Actions | neither — no test of any kind was executed |

## 1. Verification of the Issue #79 §0 references

| Issue #79 §0 statement | Agent 28 observation | Result |
| --- | --- | --- |
| `main` = `77dad38ed05e4992a471f86c205a626e96ab81a0` | `git ls-remote origin refs/heads/main` → `77dad38…` | CONFIRMED |
| Frozen baseline `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` | `git ls-remote` → `5c505a4…`; unchanged since my Round 5 check | CONFIRMED |
| Candidate tree `5410763bd0b46dab426bc28cceed0862cefd1d25` | `git rev-parse 5c505a4…^{tree}` → `5410763b…` | CONFIRMED |
| Agent 6 scoped retry patch `958511d371` | parent `5c505a4…`; compare `ahead_by 1`, `behind_by 0`, merge base `5c505a4…`; tree `f4d65477…`; three paths | CONFIRMED as a true descendant of the frozen baseline |
| Agent 6 HTTP redaction increment `3fd5c037fd…` ("unfrozen prototype only") | parent `ba3308ec…`, not the frozen baseline; compare `ahead_by 18`, `behind_by 64`, merge base `8e490eff…`, status `diverged`; tree `813a9e1f…` | **NOT a descendant** — the issue's own label is correct |
| Agent 6 report PR #62 latest observed head `81c013cc6d…` | live head `81c013cc…`; parent `958511d…`; compare `ahead_by 2`, `behind_by 0`; tree `7dc780ff…`; twelve documentation/evidence paths | CONFIRMED as a true descendant |
| Agent 1 integration record PR #63 | OPEN, draft, head `87a985e353e7c7d1a3859d760ab79b5b9f93c782` (Issue #79 states no SHA for it) | recorded |
| Frozen pin has 0 commit statuses, 0 check-runs, 0 Actions runs | zero statuses and zero check runs on all five SHAs above; workflows `total_count 0`; `gh run list` → `[]` | CONFIRMED |

## 2. Independent ancestry and tree audit (facts for Agent 1's design lock; not a canonical declaration)

### 2.1 Retry-patch chain — valid ancestry

```
5c505a4 (frozen, tree 5410763b, arion ad5e617d)
  └─ 958511d (retry patch, tree f4d65477, arion c8a503ce)
       └─ 81c013cc (PR #62 head, tree 7dc780ff; documentation and evidence only)
```

`958511d` changes exactly three paths: `arion/capabilities/registry.py`, `arion/orchestration/engine.py`, `tests/test_round5_retry_declaration_gates.py` (direct tree diff against the frozen baseline: 3 files, +650 / −9). `81c013cc` changes twelve paths, all under `docs/coordination/`.

### 2.2 HTTP redaction lineage — not a descendant

```
55c9f768 (PR #31 lineage)
  └─ ba3308ec ("Round 5 remediation base: frozen candidate 5c505a4, tree-equivalent", tree 5f703f9b)
       └─ 3fd5c037 (HTTP redaction increment, tree 813a9e1f, arion 3e0fd098)
```

| Comparison against the frozen baseline | `ba3308ec` | `3fd5c037` |
| --- | --- | --- |
| Parent | `55c9f768…` | `ba3308ec…` |
| Server-side compare | 17 ahead / 64 behind, merge base `8e490eff…`, `diverged` | 18 ahead / 64 behind, merge base `8e490eff…`, `diverged` |
| Whole tree | `5f703f9b…` ≠ `5410763b…` | `813a9e1f…` ≠ `5410763b…` |
| `arion` subtree | `ad5e617d…` — **identical to frozen** | `3e0fd098…` — differs |
| Direct tree diff | 15 files, +946, all under `docs/coordination` | 26 files, +1564 / −6; under `arion/` only `arion/capabilities/http.py` |

Two consequences for the design lock:

1. The commit message of `ba3308ec` says "tree-equivalent". That is true for `arion/` and false for the whole tree (fifteen documentation paths differ). Only tree ids, not messages, should be quoted.
2. The redaction change exists only on a non-descendant lineage. A tree comparison alone makes `3fd5c037` look like "frozen plus one file"; the parent chain shows it is not. To enter a candidate it must be re-applied as a commit on a verified descendant of `5c505a4`, and the resulting tree must be re-verified. This is exactly the hazard Issue #79 §0 names.

### 2.3 No remediation branch exists yet

`git ls-remote origin 'refs/heads/*'` matching `candidate|remedi|reliab|dec-?7|2026-12-07` returns only `candidate/reliability-2026-12-05`. The Phase B design lock (branch name, exact parent SHA, HEAD/tree, allowed paths) has not been published as a branch at capture time.

### 2.4 Shallow-clone caution

This sandbox's `.git/shallow` lists main's tip, so local `git merge-base` and ahead/behind counts are unreliable. Every ancestry statement above comes from the GitHub compare and commits APIs.

## 3. Evidence ledger for the ten reported findings (Issue #79 §1)

Every row is **REPORTED — NOT VERIFIED BY AGENT 28**. I reproduced none of these on any SHA.

| # | Reported finding (source) | Status | What I require at the new frozen SHA |
| --- | --- | --- | --- |
| 1 | Replay of previously verified mutations across replan/restart: five triggers, external count 1 → 2, five controls at 1; local 11 collected, 5 failed, 6 passed, exit 1 (Agent 25, PR #50) | REPORTED — NOT VERIFIED | all five triggers as ordinary tests with source attestation and an external effect counter; five controls at exactly one effect; restart windows; at least one new counterexample |
| 2 | Permissive retry metadata; scoped `is_declared_retry_safe` patch reported 17/17 locally (Fresh-11 PR #69; Agent 11 PR #56; Agent 6 `958511d`) | REPORTED — NOT VERIFIED | declaration and engine-retry gates for bare reads, verification-failure retries, journal-before-effect and approval-fingerprint binding; explicitly idempotent mutation controls green |
| 3 | HTTP URL redaction not closed: wrapped `OSError` and re-raised `CapabilityError` still carry query keys/fragments into eight durable sinks; 7-case follow-up 5 pass / 2 fail (Fresh-03; Agent 18; Agent 22) | REPORTED — NOT VERIFIED | the 41 Fresh-03 cases, Agent 18's 11 and Agent 22's Round-5 HTTP gates as ordinary tests, plus the 171 shipped approval tests; a scan of all eight non-execution sinks showing zero leaked query, fragment or userinfo values; a valid HTTP 200 positive control |
| 4 | Task/goal/step truth: 108 items, 39 failed, 68 passed, 1 skipped (Agent 21) | REPORTED — NOT VERIFIED | ordinary tests for first-call terminality, entry-path agreement, the single required-set predicate, malformed optionality, progress snapshots and pending-approval TTL/cancellation; positive controls for valid optional failure and verified required success |
| 5 | Independent black-box goal checks fail: A17 tampered-read false success, A16 wrong-row side effect, A08/A12 duplicate planning, A10 underclaim (Agent 30, PR #52) | REPORTED — NOT VERIFIED | each case with an oracle that inspects external state and does not read Arion's own status, plus legitimate controls |
| 6 | Memory integrity open: missing/fabricated provenance, fail-open revalidation, superseded beliefs in Rules 2 and 4, failed episodes promoted, dangling provenance (Fresh-08 PR #71; Agent 24 PR #40/60) | REPORTED — NOT VERIFIED | the 14 Fresh-08 findings and Agent 24's MEM-8a..d as separate write/read/strategy ordinary tests, with the supported-denial control preserved |
| 7 | Harness false-green and hang paths: symlink false skip, CLI-watch passing when the child never starts, xfail absorption, unbounded reads; two of eight detector gates pass on the defect (Agent 29 PR #59; Fresh-06 PR #65) | REPORTED — NOT VERIFIED | corrected gates that fail on the defective pin, bounded reads against dead-before-marker, dead-after-marker and live-silent children, and child attestation ranked to gates whose verdict foreign code can change |
| 8 | Full suite not reproducibly green: `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate` failed 1 of 3 full runs, 10/10 isolated; Agent 2 reports 5/1900 failures traced to a last-writer-wins snapshot save race | REPORTED — NOT VERIFIED | a root cause, a fix, and repeated same-SHA full-suite runs with per-run counts; an unexplained intermittent failure stays an unresolved defect |
| 9 | CI and manifest not ready: 40 of 87 gate nodes named, 116 unmapped nodes, 47 unnamed; two manifest rows marked present although `tests/test_ci_reproducibility_contract.py` is absent from the pin; forbidden-skip rules reject the pin's false symlink skip and `[NOTSET]` empty-parameter skip (Agent 2; Fresh-01; Fresh-02) | REPORTED — NOT VERIFIED | a manifest in which every release requirement resolves to a current node ID that passes ordinarily at the new SHA, and a real Actions run on that SHA |
| 10 | Integration and ADR decisions open: 2 of 6 semantic-conflict areas resolved; `state/models.py`, `http.py`, `reflector.py`, `events.py` open; ADR-070/071/072 undrafted; ADR-064 wording differs from the candidate's in-doubt behaviour; Agent 3 P2/P5/P6 open (Agent 1; Agent 3) | REPORTED — NOT VERIFIED | Agent 1's single conflict/ADR register at the exact SHA |

## 4. Round 6 additions to the Phase C acceptance contract

The Round 5 contract (`agent-28-round5-hold-and-acceptance-contract-2026-12-06.md`: preconditions P1–P5, gate groups G1–G13, disqualifiers) still applies. Round 6 adds the following.

### 4.1 Additional preconditions

- **P6 — ancestry proof.** For the new candidate: the exact parent SHA of every commit on the remediation branch, the server-side compare to `5c505a4` and to main, the whole-tree id, the `arion` subtree id, and the exact changed-path list of every commit. A commit message that says "tree-equivalent" is not evidence.
- **P7 — P0 evidence on that descendant.** The replay-family gates (Agents 23/25) and the HTTP-leak gates (Agents 18/22/Fresh-03) must have been run against the exact candidate SHA, not against `958511d`, `3fd5c037` or any other tree.

### 4.2 Additional gate groups — all NOT RUN today

| ID | Gate group | Method at the new SHA |
| --- | --- | --- |
| R6-1 | Replay of verified external effects | five triggers + controls, external counters, restart windows, one new counterexample, source attestation |
| R6-2 | Retry-declaration metadata | bare reads, verification-failure retries, journal-before-effect, approval-fingerprint binding; idempotent-mutation controls |
| R6-3 | HTTP credential hygiene | 41 + 11 + Round-5 HTTP gates + 171 approval tests as ordinary tests; eight-sink scan for query/fragment/userinfo; arbitrary query names such as `receipt`, fragments, userinfo, nested and wrapped exceptions, malformed URL, redirect boundary, transport failure, valid 200 control |
| R6-4 | Task/goal/step truth and approval lifecycle | Agent 21's suite plus required/optional truth table, repeated calls and restart |
| R6-5 | Black-box goal postconditions | Agent 30's A08, A10, A12, A16, A17 with an external oracle |
| R6-6 | Memory admission and provenance | Fresh-08's 14 findings and MEM-8a..d; supported-denial control |
| R6-7 | Harness integrity | symlink false skip, watch-child startup failure, bounded reads, xfail absorption, behaviour-proving detectors |
| R6-8 | Reproducibility | the concurrency-model node and Agent 2's snapshot race: root cause plus repeated same-SHA runs |
| R6-9 | Manifest and real CI | every requirement mapped to a passing node ID; Actions run on the exact SHA |
| R6-10 | Integration, ADR and durability statements | conflict register, ADR-064/070–072, process-crash versus power-loss wording |

### 4.3 Additional disqualifiers

- A non-descendant or `read-tree`-copied tree presented as the remediation branch.
- The 17 retry-metadata tests offered as closure of the replay family.
- A single green full-suite run offered as proof that the concurrency flake is gone.
- Detector gates that match source keywords instead of proving behaviour.
- Keyword-based URL redaction, or a sink scan that covers fewer than the eight non-execution sinks.
- Any "tree-equivalent" or "same tree" claim made without the tree id.

## 5. Boundaries, deviations and publication

- No implementation, production edit, merge, rebase, force-push, issue closure, branch-protection change or release action. The frozen ref was read only.
- No source file of any candidate or patch commit was opened, and no test was run, by design.
- **Branch deviation.** This session is bound to `arena/8f8b0796-arion`; the report and evidence are committed there. PR #55 already targets the coordination branch from this head, so it is reused. Pushing here also updates PR #36 (base `main`).
- **Issue comments.** Attempts on Issues #32, #45 and #78 were rejected with the same permission error. The attempt on Issue #79 is recorded in `docs/coordination/agent-evidence/agent-28/issue79-comment-attempt.txt`; the registry entry is `docs/coordination/agent-reports/agent-28-issue79-entry.md` and is posted in the PR #55 conversation.

## 6. Next action for Agent 28

Wait for P1–P7. Then run G1–G13 and R6-1…R6-10 on the new immutable SHA and issue PASS / CONDITIONAL / REJECT with exact gate evidence. Until then the decision is **HOLD / NOT READY**.
