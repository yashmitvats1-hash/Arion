# Round 1 findings re-audited against the latest candidate commits

Round 1 (`docs/central-integration-audit.md`) judged every branch against `main` `8e490ef` and the
candidate tips of 2026-12-03. This annex re-checks those judgements against the tips fetched on
2026-12-04, as assigned to Agent 20.

## 0. What moved

| ref | Round 1 tip | tip 2026-12-04 | what changed |
|---|---|---|---|
| `arena/851b650e-arion` | `9589780` (no PR) | **`5c77a23` — PR #30** ("not a merge request") | `30f0dee` memory-layer fix (8 files) + `5c77a23` review documents, evidence and a 28-test gate of its own |
| `arena/6e25153b-arion` | — | `b86f960` (no PR) | new: Agent 12 bounded collaboration package (14 files, +7,084) |
| `arena/9ec54f5d-arion` (#29) | `7c683033` | `8bdff5f` | memory guards + consolidated review document |
| `arena/39a8d010-arion` (#28) | `89bfecf9` | `32c945d` | report update + 7-test e2e gate |
| `arena/774aeba4-arion` (Agent 4) | `c25390d` | `6e56856` | review document + 8-test gate |
| `arena/b359d664-arion` (Agent 3) | docs only (tip hash not recorded in Round 1) | `e7b78bb` | documents and evidence only |
| `arena/b976ac2b-arion` (Agent 10) | docs only (tip hash not recorded in Round 1) | `198f356` | review, schemas, 10-test gate |
| #21, #25, #27, `main` | `1bbad35`, `7c3bce9`, `563f7f4`, `8e490ef` | unchanged | — |

## 1. Issue-#22 findings F01–F12 on the latest tips

| # | defect | Round 1 (`9589780`) | PR #30 `5c77a23` now | evidence this round |
|---|---|---|---|---|
| F01 | an unsupported intent is completed by a read | fixed | fixed | Round 1 gate passes on PR #30 (15 of 21 in gate mode) |
| F02 | a model plan that cannot implement the goal is accepted | fixed at effect-family level | unchanged — resource level still open | probe2 `f02_wrong_resource` 1 violation (`goal_completed_without_reading_target`) |
| F03 | a memory-skipped step completes task and goal and poisons knowledge | **half fixed** | **knowledge half fixed, status half not** | contract `c01` (task COMPLETED, 3 clauses), `c02`, `c02` dependency, `c04` second cycle — all still COMPLETED at the task layer; memory-layer clauses no longer violated for required steps |
| F04 | an HTTP error status verifies as success | fixed | fixed | contract `c06` ×2 pass on `9589780` and PR #30; fail on the other nine trees |
| F05 | Git metadata read through a symlink | fixed (#25) | fixed | issue-18 harness 0 / 12 on PR #30 (symlink cases not runnable on this platform) |
| F06 | a write through a temp symlink escapes the sandbox | fixed (#25) | fixed | same |
| F07 | the approval fingerprint ignores the payload | fixed | fixed | Round 1 gate passes; probe `payload_swap` 0 |
| F08 | a redirect hop escapes the policy | fixed | fixed | probe2 `f08_redirect_hop` 0 |
| F09 | the provider transport reads unbounded | fixed | fixed | Round 1 gate passes |
| F10 | a crash replays a non-retry-safe append | fixed (#25 + `795894b`) | fixed | contract `c09` ×2 pass on `9589780`, #25, #27, PR #30; fail on `main`, #21, #28, #29, Agent 4, Agent 10, Agent 12 |
| F11 | an unknown risk / side-effect value fails open | fixed | fixed | probe2 `f11_taxonomy` 0 |
| F12 | a non-finite observation is persisted | fixed | fixed | Round 1 gate passes; probe `non_finite` 0 |

**Eleven of the twelve remain fixed on PR #30. F03 is still open at the status layer, and F02's
resource-level gap is unchanged.**

## 2. Round 1 verdict lines, re-checked

| Round 1 verdict | 2026-12-04 |
|---|---|
| retain the gates (#21) | unchanged; B2 still open |
| retain #25 — first code step | unchanged; with `9589780` and PR #30 it is the only line that passes `c09` |
| take #27's `.gitignore`; hold the lock until CI exists | unchanged |
| retain #28 as design input; renumber its ADR-064 | unchanged; its 7-test gate is green on PR #30 (7 / 7) and reports 4 strict-xpass in normal mode |
| do not integrate #29 as it stands | unchanged: `arion/resource/` is still unwired, and its memory guards conflict with the contract (C1, C2) |
| retain `851b650e` as the code base for the fixes, via reviewed PRs | it is now PR #30; retain the fix commits, **do not** adopt its memory-layer rule as the episode contract (C1) |
| F03 is only half fixed | still true, and now measured clause by clause |
| redesign §2.1–§2.3 (knowledge layer, verification defaults, resource-level coverage) | this round's §1–§3 is that redesign, in executable form |
| ignore the stale orphans | unchanged |

## 3. Safety blockers

| # | Round 1 blocker | status 2026-12-04 |
|---|---|---|
| B1 | F03 is not fixed where it matters; the issue-18 gate is too narrow | **open.** The knowledge half is fixed on PR #30; the task is still COMPLETED. The 29-test contract gate replaces the narrow gate. |
| B2 | PR #21's gate fails in a non-installed checkout | open (unchanged); this round's gates set `PYTHONPATH` for their crash children |
| B3 | no CI on any branch; the lock file references a workflow that does not exist | open (unchanged); PR #30's own audit also lists "no CI" as open |
| B4 | `851b650e` had no PR and no independent review; R4 accepted by the branch, not the owner; three ADR-064s conflict | **partly resolved**: it is PR #30 with a review document and a 28-test gate (28 / 28 on its tree). R4 sign-off and the ADR-064 numbering remain open. |
| B5 | "completed" does not mean "verified" | open on all 11 trees: `c07` no-evidence (7 clauses) and `c07` self-report (5 clauses) |
| B6 | approval expiry is never swept in production | open: `expire_stale_approvals` still has no caller outside tests and one demo script |
| B7 | retention collapse: beliefs and episodes are recency windows | open (not re-measured this round) |
| B8 | PR #29 must not be merged as "resource governance" while it is unwired | open (unchanged) |
| B9 | two full-suite tests are load-sensitive on 2 vCPU | open; the suites run this round were sequential and green |
| B10 | stale orphan branches and root-level documents | open (unchanged) |
| **B11** | *(new)* the engine has no optional-step concept and no UNVERIFIABLE or IN_DOUBT state | `c03`, `c03` memory-off, `c07` ×2, `c09` |
| **B12** | *(new)* a denial becomes a SKIPPED step on the next cycle, and any failure mints a permission belief | `c04`, `c05`, `c10`, `c12` |
| **B13** | *(new)* six branches carry six mutually incompatible false-success gates | dependency map C9 |

## 4. Measurements this round

| measurement | `main` | `9589780` | PR #30 | the other tips |
|---|---|---|---|---|
| Round 1 gate, gate mode | 20 F / 1 P | 10 F / 11 P | **6 F / 15 P** | #29 `8bdff5f` 19 F / 2 P; #28, Agent 4, Agent 10, Agent 12: 20 F / 1 P |
| contract gate, gate mode | 19 F / 10 P | 15 F / 14 P | 15 F / 14 P | #25, #27: 17 F / 12 P; #21, #28, #29, Agent 4, Agent 10, Agent 12: 19 F / 10 P |
| violated contract clauses | 92 | 78 | **40** | #29: 72; #25, #27: 89; the rest: 92 |
| issue-18 harness (PR #21) | 12 / 12 | 0 / 12 | 0 / 12, controls 10 / 10 rejected | not re-run (production code identical to `main`) |
| full suite | 2054 passed, 2 skipped, 20 xfailed (with the Round 1 gate) | 2574 passed, 3 skipped | 2602 passed, 3 skipped | #29: 2192 passed, 2 skipped · #28: 2056 passed, 2 skipped, 4 xfailed · Agent 4: 2058 passed, 2 skipped, 3 xfailed · Agent 10: **2056 passed, 2 skipped, 7 xfailed** · Agent 12: **2070 passed, 2 skipped, 6 xfailed** |

Artifacts: `docs/canonical-outcome-truth/results/contract_<tree>.json`,
`docs/central-integration-audit/results/{indep_pr30,indep2_pr30,audit_pr30}.json`,
`docs/central-integration-audit/results/audit_issue18_controls_pr30.txt`.
