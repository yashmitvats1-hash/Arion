# Agent 27 — Issue #79: CI and manifest integrity (partial, HOLD)

## Identity, ownership and provenance

- Assignment: Issue #79, P1 harness/manifest/CI; continuation of #78. Report branch is fixed `arena/d5a28be7-arion`; PR #38 now targets `coordination/30-agent-work-orders-2026-12-05`, open/unmerged.
- Report parent: `d635a517c8ec38233027859b257fa7b59c26a0f7`; report SHA is the commit containing this document (published in PR #38 comment).
- Tested production source: **`5c505a413de867d485a53ad8d66da5bd097cb9c2`**, tree `5410763bd0b46dab426bc28cceed0862cefd1d25`. Source extracted with `git archive`, not a moving branch checkout; no production changes or frozen-ref changes.
- The sandbox initially restored files atop `77dad38e`; fetched published session HEAD, verified restored files byte-identical to that commit, and restored local index/HEAD with mixed reset to `d635a517`. No force-push, amendment, branch creation or switch. Clone remains shallow; parent/tree/merge-base output is in `issue79/provenance.txt`. This report branch is NOT a canonical remediation descendant claim.
- Scope: `docs/ci/{ci.yml,gate-manifest.json}`, `scripts/ci_check_junit_gates.py`, own report/evidence namespace only. No edits to `arion/**`, shared tests, `.github/**`, `pyproject.toml`, fixtures or gate lists. Existing CI contract file is unchanged; integration requires Agent 1's explicit path approval.

## Files inspected and key findings

Inspected Issue #79 and current PR #62 metadata (`81c013cc6d18ae88edec17097fba107dc55cf2d2` observed, NOT tested), local runner/workflow/lockfile, frozen source collection and seven gate files:

| Frozen source file | Collected nodes |
|---|---:|
| `tests/test_issue18_audit_regressions.py` | 24 (includes forbidden NOTSET placeholder) |
| `tests/test_round21_outcome_truth.py` | 32 |
| `tests/test_round22_false_success_loop.py` | 24 |
| `tests/test_round3_coordination_gates.py` | 7 |
| `tests/test_canonical_outcome_contract.py` | 32 |
| `tests/test_false_success_end_to_end.py` | 21 |
| `tests/test_round3_release_gates.py` | 56 |

The first four contain **87** nodes. The four candidate files (coordination, canonical outcome, false success, release gates) contain **116** nodes; coordination's seven overlap. Unique union: **196**, not 203. All 195 ordinary nodes are now named by exact pytest AND measured JUnit ID in the proposed manifest. The empty placeholder is deliberately NOT made a permanent required gate: any occurrence remains forbidden in strict release mode, and its removal should not itself create a missing gate.

The frozen source has **no `docs/ci/gate-manifest.json`, no `requirements-dev.lock`, and no `tests/test_ci_reproducibility_contract.py`**. Prior external audits used overlay tooling: presence in the report branch must never imply presence in the frozen tree. All retained rows now say `collected_on_frozen_baseline`, `absent_on_frozen_baseline`, or `pending_node_id`, rather than claiming current presence based on an old PR. Collection does not assert execution/PASS.

The proposal contains **214 required rows**: 195 ordinary nodes measured here + 16 absent validator/CI nodes + 3 unresolved null node IDs. These 19 requirements are intentionally retained fail-closed, not silently removed. No attempt was made to guess replacement validator node IDs or assert complete coverage of the new replay/HTTP/memory requirements. Agent 2/Fresh-01/02 must supply the final requirement-to-node mappings on the assembled descendant.

## CI/runner corrections

1. `--release-gate` and `--require-manifest` now reject omission of `--gate-manifest` (previously could pass without checking it).
2. Reject manifests with zero required gates and duplicate gate IDs.
3. An error/skip/xfail/failure for a node takes precedence over a passing duplicate record (e.g. teardown errors). A pass cannot satisfy a gate whose same node also errored.
4. Workflow report analysis uses `if: always()` so pytest failures do not suppress skip/xfail/error diagnostics; absent JUnit remains an error. Artifact upload retains `if: always()`.
5. Strict focused accounting now rejects xfails immediately, not only at the later full-suite release check.
6. Fork-safe `pull_request` includes the coordination base as well as main. Read-only `contents`, no secrets, no `pull_request_target`, immutable action SHAs, credential non-persistence, GitHub-hosted runner and hash-locked dependency install retained.

## Declared runner mode and exact commands

Local Linux x86_64, CPython 3.11.2; isolated venv installed from the report branch's hash-locked lockfile, then **editable install of archived frozen source**, no build isolation/dependency resolution. This is an explicit tooling overlay, not proof the frozen tree contains a runnable CI lane.

```bash
git archive 5c505a413de867d485a53ad8d66da5bd097cb9c2 | tar -x -C .arena/baseline
python3 -m venv .arena/venv
.arena/venv/bin/pip install --require-hashes --only-binary :all: --no-deps -r requirements-dev.lock
.arena/venv/bin/pip install --no-build-isolation --no-deps -e .arena/baseline
# From .arena/baseline, using absolute venv interpreter:
python -m pytest --collect-only -q -p no:cacheprovider
python -m pytest -ra -p no:cacheprovider tests/test_issue18_audit_regressions.py tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py tests/test_canonical_outcome_contract.py tests/test_false_success_end_to_end.py tests/test_round3_release_gates.py --junitxml=<report-root>/.arena/baseline-gates.xml
# From report root:
python3 scripts/ci_check_junit_gates.py .arena/baseline-gates.xml --release-gate --gate-manifest docs/ci/gate-manifest.json --json-out <evidence>/strict-gate.json
python3 docs/coordination/agent-evidence/agent-27/issue79/check_runner.py
```

Collection additionally used a local pytest_collection_finish plugin to serialize each `item.nodeid`; it did not change selection or source. Report JSON explicitly distinguishes checker worktree HEAD from tested archived source SHA.

## Results — LOCAL, not Actions

| Check | Counts / result | Exit | Status |
|---|---|---:|---|
| Frozen full collection | **2797 collected**; no execution assertion | 0 | PASS (collection only) |
| Seven frozen gate modules | **196 collected/executed: 195 pass, 1 skip, 0 fail/error/xfail**, 24.01s | 0 | PASS ordinary assertions; NOT release-ready |
| Proposed strict manifest checker on that JUnit | 195/214 required pass; 16 absent; 3 null; 1 unexpected NOTSET skip | 1 | FAIL / HOLD |
| Owned synthetic runner controls | **8 unittest cases pass**, 0 fail/error/skip; 1 legitimate passing-manifest control + missing/empty/duplicate/error/xfail/null/wildcard rejection controls | 0 | PASS (tool controls only) |
| Workflow static security checks and shell syntax | all action references 40-hex; read-only/fork-safe structure; `bash -n` on 10 run blocks | 0 | PASS static checks; not YAML schema/Actions validation |
| Actual Actions | repository runs observed 0; frozen SHA check-runs 0 | 0 API | NOT RUN |
| Full suite execution / new remediation source / replay or HTTP closure | not attempted | n/a | NOT RUN |

Skip reconciliation: only `tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET]` was executed/skipped here. The existing symlink skip ID `tests.test_capabilities::test_escape_via_symlink_blocked` remains forbidden for release. The sole permitted credential-less smoke skip is `tests.smoke.test_live_provider::test_live_provider_full_path`. Neither latter node was executed in this seven-module run: do not report three measured skips or claim a corrected symlink test. Agent 29 owns that correction after written path permission. No shared contract test was edited or added in this work.

## Maintainer activation and permission boundary

Proposal SHA-256:
- `docs/ci/ci.yml`: `56259fe76024e91ed9f84dff9be5861bc410bd90e7860f6d392d10ab5153b976`
- `docs/ci/gate-manifest.json`: `73970f0b7a3050377b41675bc54641de6425f04beea7284b6379a3cea92b85f4`

Historical push rejection establishes missing workflows permission; no new prohibited `.github/**` edit/push was attempted. Agent 1 must authorize exact workflow path and assemble CI scripts/lockfile/approved tests with the production descendant first. A maintainer with workflow-write permission then performs:

```bash
sha256sum docs/ci/ci.yml docs/ci/gate-manifest.json
mkdir -p .github/workflows
cp docs/ci/ci.yml .github/workflows/ci.yml
git add .github/workflows/ci.yml
git commit -m 'ci: activate reviewed strict reliability lane'
# Push only the authorized remediation branch, NOT the frozen baseline.
```

**Installation changes the SHA.** Agent 1 must designate the new immutable candidate AFTER activation/integration. Only then dispatch `gh workflow run ci.yml --ref <new-immutable-candidate-ref> -f release_gate=true`, resolve the run's `headSha`, compare it to the designated SHA, and require completed success plus artifacts. No dispatch or new freeze was attempted here. The historical baseline is never moved.

## Remaining coordination / verdict

- Agent 1: approve exact CI/contract paths; verify remediation ancestry independently; retain frozen baseline.
- Agent 2/Fresh-01/02: reconcile pending validator IDs and new Issue #79 requirements; this 214-row proposal is a gate-file inventory improvement, not a complete release certification.
- Agent 29/Fresh-06/07: deliver behavioral harness corrections and supported-mode import controls; no superficial token detector accepted as closure here.
- Permission failures on issue comments, if repeated, are recorded in the PR publication; PR #38 is the direct report channel, not an owner-as-relay request.

**HOLD / NOT RELEASE READY.** Production defects are not assessed as fixed by these results. No merge, release, deployment, autonomy expansion or actual CI success claimed.
