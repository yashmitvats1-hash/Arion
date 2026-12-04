# ARION — Round 3 blockers

| Field | Value |
| --- | --- |
| Author | Agent 1 — Arena lead implementer and delivery coordinator |
| Date | 2026-12-04 |
| Evidence | `ARION_ROUND_3_MASTER_STATUS.md`, `evidence/round3-gate-matrix.txt`, `evidence/round3-pr30-tests-on-candidates.txt`, `evidence/round3-conflict-matrix.txt` |

Severity: **Critical** — a false success or a false authorization can reach a
user-visible outcome. **High** — a contract divergence that blocks integration
or would lose a security fix. **Medium** — an evidence or audit gap.
**Low** — hygiene.

## A. Outcome contract

| ID | Sev | Blocker | Evidence | Owner | Acceptance criteria | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-01 | Critical | No tree passes the outcome-contract gates, and three incompatible contracts exist. | Gate matrix: best tree holds 10 of 13; `ARION_ROUND_3_INTEGRATION_PLAN.md` §1 | Agent 6 implements; Agent 3 reviews semantics; Agent 1 re-measures | One classification module on the canonical head; 12 of 13 gates hold; no second module classifies outcomes | Open; decision D-1 taken, port not started |
| B-02 | Critical | **R3-G06.** An interrupted step is replayed on defaulted semantics (a6r3: effect applied twice, task completed) or the task is reported completed while the step is durably `running` (main, PR #30, a11, a12, a4, a8, a9, a22, a24, a27, a19). | `probe_g06.py`; gate matrix | Agent 6 | R3-G06 holds: effect applied exactly once, capability not called again, task not completed, recovery record written | Open |
| B-03 | Critical | **R3-G03.** An upstream error whose text says "not permitted" becomes an authorization denial (a6 and a6r3: episode `denied`, `denied: [0]`, `defer` guidance) or a permission belief (main, PR #30, a11, a12, a4, a8, a9, a22, a24, a27, a19). | `probe_g01_g03.py`; gate matrix | Agent 6 | R3-G03 holds: no denial outcome, event, episode, guidance or belief without a `permission.denied` / `approval.denied` event | Open |
| B-04 | High | **R3-G04.** Skipped required work leaves the goal `active`; every `run_goal` re-plans, re-skips and records another failed task and episode (a6, a6r3, a3, a3r3, a10, a10r3: six calls → six tasks). | gate matrix; `probe_loop.py` | Agent 6 | Goal reaches {blocked, failed, cancelled}; a later `run_goal` adds no task | Open on six heads; PR #30 already satisfies it |
| B-05 | High | **R3-G01.** A task whose only required step was skipped is durably COMPLETED and emits `task.completed` (main, PR #30, a11, a12, a4, a8, a9, a22, a24, a27, a19). | gate matrix | Agent 6 | R3-G01 holds | Open |
| B-06 | High | **R3-G02.** A belief or guidance is derived about a capability that never executed (main, PR #30, a11, a12, a4, a8, a9, a22, a24, a27, a19: "is achievable"; a6: "fails (execution)"). | gate matrix | Agent 6 | R3-G02 holds; a re-execution carries a real result and `verification.passed` | Open |
| B-07 | High | **R3-G05.** a10/a10r3 list steps under `episode.verification["denied"]` without any denial event. | gate matrix | Agent 10 (retired contract); Agent 6 for the port | R3-G05 holds on the canonical head | Open on a10, a10r3 only |
| B-08 | High | Making any candidate the base would drop 105–128 of PR #30's passing security regressions and make 138–161 more uncollectable (`arion.state.intents`, `unsupported_intent`, `RISK_LEVELS` missing). | `evidence/round3-pr30-tests-on-candidates.txt` | Agent 1 (D-1) | The 367-test regression set stays green through the port | Resolved by decision; must be re-checked after the port |
| B-09 | Medium | **R21-C07.** Structural verification is accepted as outcome verification on every tree except a6, a3 and a10. | gate matrix | Agent 6 | R21-C07 holds on the canonical head (a3's `classify_verification` is the candidate) | Open |
| B-10 | Medium | **R21-C11-poisoned.** A poisoned belief stays active on every tree. | gate matrix | Agent 6 with a design decision by the coordinator | R21-C11-poisoned holds | Open everywhere; no candidate implementation |
| B-23 | High | `http_status_ok` is not an accepted verification policy on `main`, a6, a6r3 and a10, so a **successful** HTTP 200 fetch fails verification (task `failed`, step error "verification failed"). The F04 fix on a6r3 removed a false positive and introduced a false negative. | `probe_c06_success.py`; `c06_success_status_is_still_success` | Agent 6 | A 200 with the declared `http_status_ok` policy completes the task; a 500 does not | Open on four heads; PR #30 and a3r3 satisfy it |

## B. Integration and repository state

| ID | Sev | Blocker | Evidence | Owner | Acceptance criteria | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-11 | High | PR #30 and PR #31 are based on `8e490ef`, three commits behind `main`, both `CONFLICTING`; they conflict with each other in 11 files (6 production). | `evidence/round3-conflict-matrix.txt` | Agent 1 and Agent 6 | Canonical base rebased onto `main`; `git merge-tree` clean against `main` | Open |
| B-12 | High | The three issue-18 audit assets are modified by six branches (PR #30, PR #31, a22r3, a27, a19, a24), so each conflicts with `main` and with the others. | conflict matrix | Agent 1 with the reliability owner | One version on the canonical base; every branch rebased | Open |
| B-13 | Medium | PR #29 carries two memory hunks (`arion/memory/guidance.py`, `reflector.py`) that belong to the reliability family and conflict with every contract tree, plus a `tests/test_false_success_regression.py` that collides with PR #31's. | conflict matrix; `git ls-tree` | Agent 11 | Hunks and duplicate test dropped from PR #29 | Open |
| B-14 | Medium | `arion/interfaces/cli.py` is changed by both a6r3 (initiative CLI) and a8 (maintenance CLI). | conflict matrix | Agent 6 and Agent 8 | One owner for CLI wiring; a8's commands registered through one documented entry point | Open |
| B-15 | Medium | ADR-064 is claimed by two different documents: PR #30's `ADR-064-in-doubt-mutation-fencing.md` and PR #31's `ADR-064-autonomous-initiative.md`. | `git ls-tree` of both heads | Agent 1 allocates; Agent 6 renumbers | PR #31's ADRs become ADR-067 and ADR-068; no two ADR files share a number | Decision D-5 taken; renumbering not done |
| B-16 | Medium | a6r3's `arion/identity/**` and `arion/initiative/**` (15 files) and a8's `arion/maintenance/**` (14 files) have no pull request and no independent review. | branch register | Agent 6; Agent 8 | A PR per subsystem and a review that reproduces its claims | Open |

## C. Evidence and tooling

| ID | Sev | Blocker | Evidence | Owner | Acceptance criteria | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-17 | Medium | No CI exists. `.github/` is absent on every branch; `gh run list` is empty; the sandbox App token cannot push a workflow file. | `gh` output; Agent 27's audit | Agent 27; a human with `workflows` permission | A real GitHub Actions run on the exact SHA of the canonical head | Blocked on permission |
| B-18 | Medium | The gate harness contained false greens: R21-C03 died with `TypeError` on every tree (a strict xfail counts that as an expected failure); R3-G06 could not start on four trees; R21-C09 asserted wording; `c07_unknown…` asserted an event kind; `c10_conflicting…` flagged a negated phrase. | gate matrix, §3.3 | Agent 1 | Every gate failure is an assertion failure; a gate never passes for a harness reason | **Fixed this round**; verified: 0 non-assertion errors on 20 trees |
| B-19 | Medium | Agent 6's audit harness reported "did not reproduce" because the crash child had no `PYTHONPATH`; a strict xfail XPASSed for the wrong reason. Agent 6 disclosed and fixed it. | Agent 6 report §3 | Agent 6 | On the canonical base the harness reproduces the defect on the pre-fix SHA and reports "did not reproduce" only after a real run | Fixed on a6r3; must be re-verified after the port |
| B-20 | Low | PR #28's title says "ADR-064" while its file is `ADR-066-safe-self-improvement-boundary.md`. | PR #28 title; `git ls-tree 0ffa517` | Agent 9 | Title corrected | Open |
| B-21 | Low | PR #29's ADR is `ADR-PENDING-resource-governor-budgeting.md`. | `git ls-tree 39ade73` | Agent 11; Agent 1 allocates | A number is allocated after the canonical base exists | Open |
| B-22 | Low | Agent 19's "main invariants: 9 passed, 11 strict xfailed" has not been re-verified against the gate matrix, where `main` fails 12 of 13 gates. | gate matrix | Agent 19 | The statement is re-run or withdrawn | Open |

## D. What is explicitly not blocked

- PR #16 (charter and roadmap) is docs-only, mergeable and orthogonal to the
  contract.
- `arion/collaboration/**` (Agent 12) is conflict-free with every contract
  tree and does not touch the outcome contract.
- The gate modules and the evidence in `docs/agent_reports/` are current as of
  this snapshot; they are not a release gate.
