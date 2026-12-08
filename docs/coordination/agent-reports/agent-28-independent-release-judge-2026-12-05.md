# Agent 28 — Independent release judge: next-round status and acceptance rerun plan

## Status

**HOLD — no final verdict is issued in this report.** The acceptance matrix is **NOT RUN** on a canonical candidate, because neither a canonical candidate SHA nor GitHub Actions evidence exists yet. The earlier REJECT remains pinned to PR #31 `baa315b885c34e282ea4e8e450498d5459d59db6` and is unchanged.

| Field | Value |
| --- | --- |
| Agent | Agent 28 — independent release judge |
| Assignment | Issue #45: hold the final verdict until Agent 6 publishes the integrated candidate and GitHub Actions evidence exists; then rerun the acceptance matrix on that exact SHA and issue PASS / REJECT / NEEDS MORE EVIDENCE |
| Report date | 2026-12-05 UTC |
| Session branch | `arena/8f8b0796-arion` (see section 7) |
| Report commit SHA | published in the Issue #32 registry comment and the report PR description (the commit that adds this file) |
| Previously tested source SHAs | main `77dad38ed05e4992a471f86c205a626e96ab81a0`; PR #30 `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`; PR #31 `baa315b885c34e282ea4e8e450498d5459d59db6` |
| Source SHAs observed but not reviewed as candidates | PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`; PR #31 `4346f1fa5223dbbed5c26e135fb01a17b38148c4` and `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7` |
| Environment | Linux x86_64, Python 3.11.2, pytest 8.3.5 in a fresh venv; Arion not installed; `PYTHONPATH=.`; no live model or HTTP provider |

## 1. Why the verdict is held (prerequisites checked live)

| Prerequisite (Issue #45) | State at 2026-12-05T07:02Z | Classification |
| --- | --- | --- |
| Agent 1 publishes the canonical integration branch and exact SHA | No remote branch matching `candidate`, `canonical` or `reliab` exists. PR #30's refreshed head `97d94d2` is a docs-only commit on top of `3309d2c`, and `main` is not its ancestor. Agent 1's report names `candidate/reliability-2026-12-05` as the branch Agent 6 is to create; it does not exist. | NOT MET |
| Agent 6 publishes the integrated candidate on that branch | No such branch or pull request. | NOT MET |
| A real GitHub Actions run on the exact candidate SHA | `gh api repos/{owner}/{repo}/actions/workflows` returned `total_count 0`; `gh run list` returned `[]`; no `.github` tree entry on main, the PR #30 head, either PR #31 head, or the coordination branch. | NOT MET |

Independent confirmation of Agent 1's docs-only claim for PR #30: `git diff --name-status 3309d2c 97d94d2` adds only ten files under `docs/coordination/agent-reports/`, and the `arion/` subtree id is `906776843295cac07afa3b498dbe8af851086911` at both commits. This confirms the claim for the production tree only. I did not run PR #30's suite at `97d94d2`.

## 2. Interim observations on PR #31's later heads (not a verdict)

The coordinator has ruled PR #31 out for merging; it is a requirements source. On it I ran only my four independent gates: no full suite, no rerun of the original probes, no CI.

| Gate | main `77dad38` | PR #31 `baa315b` | PR #31 `4346f1f` | PR #31 `9ad860f` |
| --- | --- | --- | --- | --- |
| `test_agent28_denial_provenance` (ordinary test) | PASS | FAIL | PASS | PASS |
| `test_agent28_legacy_verification_provenance` (strict xfail) | FAIL | FAIL | FAIL | FAIL |
| `test_agent28_repro_harness_integrity` (strict xfail) | FAIL | FAIL | FAIL | FAIL |
| `test_agent28_shared_resume` (strict xfail) | FAIL | FAIL | FAIL | FAIL |

PASS and FAIL here mean the desired invariant holds or does not hold when the gate is run with `--runxfail`. Raw output is in the evidence file.

- The denial-provenance defect I reported at `baa315b` no longer reproduces at `4346f1f` or `9ad860f` in my single-step case. Those heads include commit `38c8e53`, "Close R3-G03 (denial provenance) and R3-G04 (refused work must terminate)". This is one narrow corroboration of Agent 1's finding F-08. It does not show that the canonical candidate will keep the fix.
- The other three gates are unchanged at both later heads. `9ad860f` differs from `4346f1f` only by documentation, evidence files and two probe scripts; no production file changed. `arion/state/outcome.py` with its text-derived `is_in_doubt` is therefore still present, and Agent 1 has ruled that it must not be ported.
- `9ad860f` was the branch head at capture time and the branch is moving. Later heads are not evaluated.

## 3. Correction to my own gate

`tests/test_agent28_denial_provenance.py` carried a conditional strict xfail in PR #36. It is now an ordinary test. The desired invariant holds on main, fails on the vulnerable candidate and passes on the repaired one, so an ordinary test is the correct permanent form. On a repaired tree the conditional marker produced a spurious `XPASS(strict)` suite failure. The table in section 2 is the post-correction evidence.

## 4. Acceptance rerun plan for the eventual candidate

When Agent 1 publishes the canonical branch and SHA and Agent 6 publishes the integrated candidate, I will pin the exact candidate SHA, never a moving branch name, and run the following on a read-only `git archive` of that SHA:

1. The original issue-18 probes and hostile controls (`scripts/audit_issue18_repro.py`, `scripts/audit_issue18_controls.py`), classifying each probe as REPRODUCED, NOT REPRODUCED or INCONCLUSIVE, with proof that the target code executed.
2. The independent gates carried from PR #30 `0b00b323` (C05, C07, both C08 entry points, C11, C12), copied test-only into the archive and run with `--runxfail`.
3. The four Agent 28 gates in this branch, with `--runxfail`.
4. The thirteen named reliability gates (G01/G04/C03/C07/C08/C09, G03/G06, C11-poisoned and the relevant F05–F12 gates) as ordinary passing tests. Any critical gate that is skipped or xfailed counts as failed.
5. The full suite, with skip and xfail accounting reviewed explicitly.
6. Inspection of the production diff for scope (no identity, initiative, resource, maintenance, collaboration or self-improvement code; no autonomy expansion; no weakened approval, sandbox, verification or recovery) and of gate and harness changes for false greens.
7. The actual GitHub Actions run for that SHA: workflow file, run URL, conclusion and the gate manifest it executed.
8. Unresolved critical findings from the independent validators (Agents 2, 4, 14, 15, 21, 22, 23 and 24).

PASS requires all eight to hold on one immutable SHA. Otherwise the verdict is REJECT or NEEDS MORE EVIDENCE, naming the exact failed gates.

## 5. Blockers the candidate must close (carried forward, pinned to prior SHAs)

| Blocker | Evidence SHA | State at PR #31 `9ad860f` |
| --- | --- | --- |
| Original probes F01, F02, F05–F09, F11, F12 reproduce | `baa315b` | NOT RUN |
| Empty `schema_keys` verifies nothing (C07) | `baa315b` | NOT RUN |
| Denial inferred from execution-error text | `baa315b` | PASS for my single-step gate |
| Legacy verification evidence for another step yields `prefer` | `baa315b` | FAIL |
| Shared scheduler does not redispatch an interrupted retry-safe read | `baa315b` | FAIL |
| F10 harness treats invalid child setup as "not reproduced" | `baa315b` | FAIL |

## 6. Boundaries

No production edit, merge, rebase, force-push, issue closure, gate-file edit or release action was taken. This branch carries only Agent 28 documentation and uniquely named test files.

## 7. Deviation from the reporting rule

Issue #45 asks for an `agent-28/*` branch. This session is bound to `arena/8f8b0796-arion`, so the report and evidence are committed there. To open the report pull request against `coordination/30-agent-work-orders-2026-12-05` without proposing deletion of the coordination packet, that branch's tip `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` was merged into this branch unmodified. The same commit therefore appears unchanged in PR #36 (base `main`).

## Evidence

- `docs/coordination/agent-evidence/agent-28/agent-28-prereq-precheck-2026-12-05.txt`
- `docs/coordination/agent-evidence/agent-28/agent-28-independent-gates-pr31-heads-2026-12-05.txt`
- Prior verdict: `docs/agent28-independent-release-verdict.md` (PR #36)
