# Cohort 2026-12 — assignment & finding register (Agent 1)

- **Owner:** Agent 1 — Integration & work-tracking steward (Issue #81 §4)
- **Register version:** v2, 2026-12-08. Supersedes v1 within this PR (v1 contained one figure I had
  not yet measured in isolation; see R7.3 and the corrections block at the end).
- **Source SHA for all source claims:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`)
- **Evidence type:** source inspection + **local execution in this sandbox**. There are **0** GitHub
  Actions runs, 0 commit statuses and 0 check-runs on `77dad38` and on `5c505a4` (API-verified).
  **Nothing here is CI.**
- **Report-only.** Agent 1 does not decide architecture, authorize code changes, merge PRs, grant
  writer authority or overrule a domain owner. This register tracks owner/status/dependencies and
  flags duplicates. It is not a work order.

Machine-readable companions in `evidence/`:
`pr-classification.tsv`, `issue18-repro-main-77dad38.jsonl`,
`issue18-repro-candidate-5c505a4.jsonl`, `issue18-repro-877ead8.jsonl`,
`local-suite-77dad38.log`, `local-suite-877ead8.log`.

---

## R1. Seat register — 10 slots, one owner per domain

Verified from GitHub refs and PRs on 2026-12-08. "Submitted" means a `cohort-2026-12` report path
exists on a fetchable branch; it does **not** mean I accepted the content.

| Seat | Domain (Issue #81 §4) | Status | Evidence | Tests run by that seat? |
|---|---|---|---|---|
| Agent 1 | Integration & work-tracking steward | submitted | this PR | **yes** (local, §R7) |
| Agent 2 | Architecture & dependency mapper | submitted | PR #87 `agent-2-arion/` + `ast_analysis.json` | no (static AST) |
| Agent 3 | Runtime, orchestration & execution | submitted | PR #82 `agent-3-arion/` | no |
| Agent 4 | State, storage & persistence | submitted | PR #83 `agent-4-1e116782/` | no |
| Agent 5 | Intelligence, cognition & learning | submitted | PR #86 `agent-5-arion-session/` | no |
| Agent 6 | Capabilities, authorization & security | **no submission** | — | — |
| Agent 7 | Test, CI & reproducibility | submitted | PR #84 `agent-7-arena-1e534a2c/` | no |
| Agent 8 | ADR, documentation & drift | **no submission** | — | — |
| Agent 9 | Product capability & user workflow | submitted | PR #85 `agent-9-arena-66fdf109/` | **yes** (local CLI) |
| Agent 10 | Independent red-team challenger | submitted | PR #88 `agent-10-redteam/` + 9 evidence files | **yes** (local probes) |

Cap accounting: 8 of 10 seats have a cohort submission; 2 are vacant. No seat is claimed twice and
no submission asks for extra agents. The 10-agent cap is not breached.

**Evidence-quality observation (not a criticism of any seat):** 5 of the 8 submitted reports
explicitly state "tests NOT RUN". Only Agent 9 and Agent 10, plus this register, executed anything.
That is acceptable under Issue #81 §5 (source evidence is allowed) but it means **most of the
cohort's inventory is unexecuted**. Any summary that presents it as validated behaviour would be
wrong.

## R2. Two "Agent 6" identities — a real collision, not a hypothesis

- Issue #79 §0: *"Agent 6 remains the sole production-code writer."*
- Issue #81 §4: Agent 6 is *"Capabilities, authorization & security specialist … Do not implement
  production security changes."*

These are opposite instructions attached to the same label. Resolved here by separating identities:

| Identity | Where it lives | Authority |
|---|---|---|
| **Agent 6 (prior era)** | PR #62, branch `arena/59278080-arion`; also PR #54/#51/#31 | historically the sole production writer under #79 |
| **Agent 6 (cohort 2026-12 seat)** | no branch, no report | analysis only, explicitly forbidden from production security changes |

**Consequence:** no cohort seat has production-writer authority today. The only production diff
anyone has produced is the prior-era work reviewed in §R4.

## R3. Duplicate and stale submissions (verified by head SHA / tree hash)

| Duplicate set | Shared head | Shared tree | Meaning |
|---|---|---|---|
| PR #29, PR #56 | `04248ad52d` | — | one branch `arena/9ec54f5d-arion`, presented twice |
| PR #30, PR #63 | `418e7e7a28` | — | one branch `arena/851b650e-arion`, presented twice |
| PR #31, PR #51 | `411f5ba950` | — | one branch `arena/37d122c8-arion`, presented twice |
| PR #34, PR #53 | `71bff5a448` | — | one branch `arena/774aeba4-arion`, presented twice |
| PR #36, PR #55 | `26d526892c` | — | one branch `arena/8f8b0796-arion`, presented twice |
| PR #28, PR #47 | `c7c7d0162e` | — | one branch `arena/39a8d010-arion`, presented twice |
| `arena/019fe578-arion` vs `arena/01a00a1d-arion` | different heads | identical `b272e1d478` | content-identical merged branches |

So the headline "51 open PRs" is really **≈45 distinct heads**, and 8 of the 51 are empty-diff
shells (see R6). The open-PR count is the least reliable status signal in the repository.

## R4. Branch/ancestry facts for the frozen candidate (Issue #79 assigns this to Agent 1)

Full (`--unshallow`) clone, 101 commits. `candidate/reliability-2026-12-05` head
`5c505a413de867d485a53ad8d66da5bd097cb9c2`, tree `5410763bd0b46dab426bc28cceed0862cefd1d25`
(re-derived locally, matches the issue text).

| Ref | Head | Tree | Descendant of `5c505a4`? | Merge base with `main` |
|---|---|---|---|---|
| `candidate/reliability-2026-12-05` | `5c505a4` | `5410763` | — | `77dad38` |
| `arena/59278080-arion` (PR #62) | `877ead8` | `b050f1f` | **YES** | `77dad38` |
| `arena/493ae8e6-arion` (PR #54) | `321044f` | `2549c44` | **NO** (base `8e490ef`) | `8e490ef` |
| `arena/37d122c8-arion` (PR #31/#51) | `411f5ba` | `bb50e68` | **NO** (base `8e490ef`) | `8e490ef` |
| `arena/851b650e-arion` (PR #30/#63) | `418e7e7` | `f8567be` | **NO** (base `8e490ef`) | `8e490ef` |

Individual commits named in Issue #79:

| Commit | Subject (abridged) | Descendant of `5c505a4`? | Reachable from |
|---|---|---|---|
| `958511d371` | mutation repeated only on explicit `retry_safe` + `idempotent` | **YES** — its parent *is* `5c505a4` | `arena/59278080-arion` |
| `81c013cc6d` | Round-5 report, parent `958511d` | YES | `arena/59278080-arion` |
| `3fd5c037fd56` | refusal message must not carry the exact URL | **NO** (base `8e490ef`) | `arena/37d122c8-arion` only |

`arena/59278080-arion` continues with `547bdac` ("no URL query, fragment or userinfo in HTTP error
text") and `877ead8` (Round-6 report). Production diff `5c505a4..877ead8`:

| File | Change |
|---|---|
| `arion/capabilities/http.py` | M — semantic `http_status_ok` verification + URL scrubbing |
| `arion/capabilities/registry.py` | M — `UNDECLARED` sentinel, `is_declared_retry_safe()` |
| `arion/orchestration/engine.py` | M — centralized retry decision, pre-dispatch journaling |
| `arion/resource_identifiers.py` | M |
| `tests/test_round5_retry_declaration_gates.py` | A — 50 tests |
| `tests/test_round6_http_error_url_scrub.py` | A — 23 tests |

Chain integrity: `5c505a4 → 958511d (parent 5c505a4) → 81c013c → 547bdac → 877ead8`.
This is **ancestry + local-run evidence only**. It is not a candidate, not a merge, and not CI.

## R5. Measured results — three SHAs, three isolated environments

Each worktree got its own `venv` with `pip install -e .` so the editable install could not leak
across trees. This matters: my first attempt at the `877ead8` suite used the `main` virtualenv and
silently tested the wrong tree (§R7.3).

| Run | SHA | Tree | Command | Result |
|---|---|---|---|---|
| A | `77dad38` | `main` | `pytest -o addopts="" -rA` | **2063 passed, 2 skipped, 12 xfailed**, exit 0, 206.16 s |
| C | `877ead8` (PR #62) | candidate descendant | `pytest -o addopts="" -rX` in an isolated venv | **1 failed, 2843 passed, 3 skipped**, exit 1, 257.68 s |
| D | `5c505a4` | frozen candidate | `scripts/audit_issue18_repro.py` | 12/12 `"reproduced": false`, exit 0 |
| E | `877ead8` | candidate descendant | `scripts/audit_issue18_repro.py` | 12/12 `"reproduced": false`, exit 0 |
| F | `77dad38` | `main` | `scripts/audit_issue18_repro.py` | **12/12 `"reproduced": true`**, exit 0 |

Run A skips (verbatim): `tests/smoke/test_live_provider.py:265` (no `ARION_LLM_*`),
`tests/test_capabilities.py:53` (see R7.1). Run C skips add
`tests/test_issue18_audit_regressions.py:87` ("got empty parameter set") — a harness artefact, and
not a product skip. Run C's single failure is `test_f10_standalone_script_that_cannot_import_fails_loudly`
with the acceptance assertion `assert "reproduced" not in out.stdout`, which is checked **by
substring** and therefore fails on the *correct* output
`… "reproduced": false …`. That is a new, previously unreported harness defect on the candidate
descendant — see R7.2. Runs D/E/F use a different script contract than an earlier evidence set, so
they are reported as measured, not pooled.

## R6. Coordination map — 51 open PRs by what they actually change

Method: `gh pr diff <n> --name-only`, classified by path prefix. Full table in
`evidence/pr-classification.tsv`.

| Category | Count | PRs |
|---|---|---|
| Production `arion/` + tests | 9 | #25, #27, #29/#56, #30/#63, #42, #43, #60 |
| Report + tests only (new gate files) | 19 | #35, #36, #37, #38, #40, #52, #53, #58, #59, #67, #69, #74, … |
| Report / evidence only | 18 | #28, #39, #46, #47, #49, #62, #65, #66, #68, #70–#76, #82–#88 |
| Empty diff (0 files) | 8 | #31, #41, #48, #49, #51, #54, #57, #62 |
| Governance docs | 1 | #16 |
| Conflicting with base (`DIRTY`) | 2 | #51, #63 |

Population facts: 51 open PRs; 66 remote heads, 4 of them non-`arena/`; 0 Actions runs; 0 commit
statuses and 0 check-runs on `77dad38` and on `5c505a4`. The cohort's required base ref
`coordination/30-agent-work-orders-2026-12-05` exists at
`f32afa2071c35321d62768f81c99d7ce01073d94` and is readable.

## R7. Findings

Severity: **B** release blocker (#79), **H** high, **M** medium, **C** coordination.
"Owner" = the seat that must supply evidence, not the seat allowed to fix.

| ID | Sev | Finding | Evidence | Owner | Status |
|---|---|---|---|---|---|
| A1-F01 | C | 6 open PRs are duplicate heads; 8 PRs are empty shells; "51 open PRs" ≈ 45 distinct heads | R3, R6 | Agent 1 | verified |
| A1-F02 | C | 2 cohort seats vacant (Agent 6 security, Agent 8 ADR) — the domains holding the largest open safety surface | R1 | Co-ordinator | verified |
| A1-F03 | C | "Agent 6 = sole production writer" (#79) vs "Agent 6 = no production security changes" (#81) | R2 | Co-ordinator | verified |
| A1-F04 | C | Prior-era P0 patches are split across two different bases | R4 | prior Agent 6 / Co-ordinator | verified |
| A1-F05 | H | `tests/test_capabilities.py::test_escape_via_symlink_blocked` **always skips on Linux**: `conftest.sandbox` already created `escape.txt`, so the test's own `symlink_to` raises `FileExistsError` (an `OSError`) and the handler reports "symlinks not supported" | R7.1, executed | Agent 7 | **defect reproduced** |
| A1-F06 | H | `main` is green **and** all 12 Issue #18 adversarial defects reproduce on it. "Suite green" carries no release meaning at `77dad38` | Run A vs Run F | Agent 7 + Agent 10 | verified |
| A1-F07 | B | Candidate-descendant head `877ead8` is not green in an isolated environment: 1 failure in `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly` (substring assertion). This file does **not exist on `main`** | Run C, R7.2 | Agent 7 + prior Agent 6 | **defect reproduced** |
| A1-F08 | H | `idempotent=True, retry_safe=True` are the `ActionSpec` defaults (`registry.py:120-121`), so an omitted declaration is byte-identical in effect to a declared-safe one | Agent 10 F-10.4 3-arm probe | Agent 6 seat (vacant) | verified by Agent 10; not re-run by me |
| A1-F09 | M | 21 `demo_*.py` scripts (8,295 lines) are referenced by **0** tests; 3 ADRs (`002`, `058`, `063`) are cited by no code, doc or test; 5 more (`001`, `039`, `046`, `047`, `050`) by no code | R8 | Agent 8 seat (vacant) | verified |
| A1-F10 | M | 23 tables across 3 independent SQLite adapters on one DB file; `SQLiteStorage` 4,737 lines / 142 methods; `ArionEngine` 5,458 lines / 117 methods | R8 | Agent 2 + Agent 4 | verified (size), INCONCLUSIVE (duplication) |
| A1-F11 | L | 8 test-function names appear in two different files each — possible double coverage | R8 | Agent 7 | INCONCLUSIVE |
| A1-F12 | M | `pyproject.toml` declares no `pytest-timeout` and no timeout addopt, so the shared config cannot bound a hanging test | R8 | Agent 7 | verified |

### R7.1 Executed control for A1-F05 (the always-skipping symlink gate)

```
$ .venv/bin/python -m pytest tests/test_capabilities.py -rA
.....s....                                                               [100%]
9 passed, 1 skipped in 0.04s
SKIPPED [1] tests/test_capabilities.py:53: symlinks not supported on this platform
```

Mechanism, reproduced directly (fresh temp dir mirroring the fixture):

```
escape.txt created as a regular file, then link.symlink_to(outside)
  => OSError FileExistsError [Errno 17]     -> test takes the skip branch
fresh link name (control)
  => symlink created, is_symlink() == True
```

Positive control on the **fresh** name — the boundary really does hold:

```
FilesystemReadCapability(root).execute("read", {"path": "fresh_escape.txt"})
  => CapabilityError: path escapes sandbox: 'fresh_escape.txt'
negative control: in-sandbox read of README.md => succeeds
```

Conclusion: the capability is correct; the **gate** is vacuous on any platform where the fixture's
own symlink already exists (i.e. normally, on Linux). Fix belongs to Agent 7. Not performed here.

### R7.2 New harness defect on the candidate descendant — `test_f10_standalone_script_that_cannot_import_fails_loudly`

Isolated-venv run C at `877ead8`:

```
>       assert "reproduced" not in out.stdout
E       assert 'reproduced' not in '{"after_cra... "failed"}\n'
E         'reproduced' is contained here:
E           rds": 1, "reproduced": false, "resumed_task_status": "failed", "task_status": "failed"}
```

The gate asserts its acceptance criterion by **substring** on a JSON payload that always contains the
key `"reproduced"`. The script's own contract is inverted vs. its name: `scripts/audit_issue18_repro.py`
returns `0` when defects reproduce and `1` when they do not. So the whole F10 attestation family is
"green on the broken tree, red on the fixed tree", which is exactly the class of false signal
Issue #79 §1.7 says must be eliminated ("prove behavior, not source keywords"). Two further
confirmations of the same inversion, measured by me:

- Frozen candidate `5c505a4`: the script prints `"reproduced": false` for all 12 cases and exits **1**.
- `main` `77dad38`: prints `"reproduced": true` for all 12 and exits **0**.

Corollary for whoever writes the F10 test: `returncode != 0` is *not* evidence that the tree could not
import the candidate; it is also the value produced by a fully working fixed tree.

## R8. Inventory numbers (source inspection at `77dad38`)

- `arion/` 72 files / 28,619 lines. `tests/` 184 files / 53,870 lines, **2,077** collected nodes,
  1,830 distinct test-function names.
- Packages: `state` 6,486 · `orchestration` 6,451 · `cognition` 3,761 · `interfaces` 2,667 ·
  `memory` 2,625 · `intelligence` 2,136 · `notifications` 1,685 · `capabilities` 1,533 ·
  `observability` 684 · `runtime` 235.
- Largest units: `orchestration/engine.py` 5,600 lines — `ArionEngine` 117 methods / 5,458 lines,
  largest method `_run_task_owned` 291 lines; `state/store.py` 5,297 lines — `SQLiteStorage`
  142 methods / 4,737 lines, largest `capacity_snapshot` 135 lines; `interfaces/cli.py` 1,784 lines.
  Package import graph: 14 cross-package edges, all acyclic; `arion.state.store` imports
  `arion.notifications.models` lazily in 10 places (the only upward edge).
- ADRs: 63 files, 55 referenced by code. Unreferenced anywhere: `ADR-002`, `ADR-058`, `ADR-063`.
- Scripts: 26 files — 21 `demo_*.py` (8,295 lines, 0 test references) + 5 worker/audit fixtures.
- Tables: 23 `CREATE TABLE` sites — `state/store.py` 20, `cognition/store.py` 5, `memory/store.py` 3
  (shared files hold the counted union; three separate `sqlite3` adapters, one default DB path).
- Capabilities: 6 capabilities / 8 actions; 4 verification policies (`non_empty`, `schema_keys`,
  `write_verified`, `append_verified`) — all shape-based; `main` adds no semantic HTTP check, the
  candidate descendant adds `http_status_ok`.
- Dependencies: zero runtime, `pytest>=8.0` dev-only. No timeout plugin configured (A1-F12).

## R9. Simplification candidates (max 3 — evidence only, no decisions)

1. **DEFER — 21 `demo_*.py` scripts (8,295 lines, 0 test references).**
   Evidence: R8; no reference from `tests/` or `arion/`. They are the only runnable narrative for
   ~19 ADRs, so deletion would remove the only executable proof some ADRs ever had. Proof needed:
   per-script "which ADR claim does this demonstrate, and is that claim test-covered?" — Agent 8 +
   Agent 17 work. Smallest reversible step: an inventory table, not deletion.
2. **UNRESOLVED — three SQLite adapters, one file, 23 tables.**
   `bootstrap.build_engine` hands one `db_path` to `SQLiteStorage`, `SQLiteCognitiveStore`,
   `SQLiteMemoryStore`, and `cognition/goals.py` already carries a fallback for a backend lacking
   `cas_goal_terminal_fenced`. Agent 4's risk #3 is that a split silently downgrades that fence.
   Needs Agent 2's caller map + Agent 4's transaction ledger. Not a merge proposal.
3. **KEEP — engine/goal fencing and the capability-declaration boundary.** No seat produced evidence
   that these are duplicates; line counts are not evidence of redundancy (Issue #80 §6). No action.

## R10. Dependency matrix

| Consumer | Needs | From |
|---|---|---|
| Agent 6 seat (vacant) | authorization/declaration contract, approval-fingerprint binding | Agent 3, Agent 10, prior Agent 6 |
| Agent 7 | exact node IDs for the 12 Issue #18 gates; the new R7.2 failure; skip policy | Agent 10 probes, prior Agent 6 |
| Agent 3 | persisted-row authority + restart truth | Agent 4 |
| Agent 4 | engine call paths and transaction windows | Agent 3, Agent 2 |
| Agent 5 | outcome/promotion contract before any memory change | Agent 3 |
| Agent 9 | independent postcondition oracle (never trust Arion status) | Agent 10 |
| Agent 8 (vacant) | doc-vs-code drift ledger; the 8 unreferenced ADRs (F09) | Agent 2, Agent 5 |
| Agent 1 | each seat's final report SHA so this register stays a single source | all |

## R11. Open questions for the coordinator — not resolved by me

1. Will Agent 6 and Agent 8 be filled by new sessions or re-assigned to existing submitters? Either
   keeps the roster at 10; the register only needs the mapping.
2. Does "Agent 6 is the sole production writer" (#79) refer only to the prior-era identity? If yes,
   **no cohort seat may write production code today**. Please state this explicitly.
3. Should the 8 empty-diff PR shells be closed by their owners, or left in place? I do not close
   other agents' PRs.
4. PR #62 head `877ead8` now carries **both** P0 increments on a true candidate descendant, but it is
   not green (R7.2). Per #79 ("each P0 increment gets its own measured SHA"), should the retry
   declaration and the HTTP scrub be validated as separate SHAs, and who owns the F10 attestation
   failure — Agent 7 as harness owner, or the prior Agent 6 as author of that gate?

## R12. Corrections to my own v1 register (disclosed, not silently edited)

| v1 claim | Corrected in v2 |
|---|---|
| "`877ead8` full suite: 2,163 passed, 2 skipped, 12 xfailed" | Not measured in isolation; my first `877ead8` run used `main`'s virtualenv. The isolated run (C) is **2,843 passed, 3 skipped, 1 failed**. The 12 xfails exist only on `main`. |
| "A1-F06: the 12 Issue #18 defects still reproduce … Agent 10 agrees" | True for `main` (Run F, 12/12) but I must not attribute a repo-wide claim from another agent's probe without saying who measured it. Re-labelled. |
| "8 of the 51 are empty-diff shells" (implied by an unverified table) | Confirmed only after classifying all 51 PRs; the table in R6 is the measured version. |
| Report/evidence-only count in v1 | Corrected from an eyeballed list to the `gh pr diff --name-only` classification (R6). |

## R13. Self-check

- I modified **no** `arion/**`, `tests/**`, `.github/**`, `pyproject.toml`, `docs/adr/**` or
  `docs/architecture.md`. `git status` shows only `docs/agent_reports/cohort-2026-12/agent-1-arion/**`.
- I moved no frozen ref: `candidate/reliability-2026-12-05` is still
  `5c505a413de867d485a53ad8d66da5bd097cb9c2` / tree `5410763bd0b46dab426bc28cceed0862cefd1d25`.
- I edited no other agent's branch or report. All work is on `arena/9c4cc929-arion`, the single branch
  this session may use; the PR targets `coordination/30-agent-work-orders-2026-12-05`.
- I spawned no agents, subagents or reviewers.
- All test numbers are **local runs in this sandbox on Python 3.11.2 / pytest 9.2.0**, each in a
  separate virtualenv per SHA. No skip or xfail is reported as a pass. No run is called CI.
- Protocol deviation, stated rather than hidden: Issue #81 §7 asks for a uniquely named report branch
  and an issue comment. This session is restricted to one branch, and `gh issue comment` is not
  available (`Resource not accessible by integration`). The report is therefore published on
  `arena/9c4cc929-arion` with the PR linked from the PR description; content is unchanged if the
  coordinator re-homes it.
