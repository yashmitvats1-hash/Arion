# Agent 25 — Issue #79 process-restart replay validation

**Status:** Baseline characterization complete; **new-remediation same-SHA rerun BLOCKED** until Agent 1 publishes the verified immutable remediation descendant required by Issue #79 §0/§4.

**Frozen baseline verdict:** **FAIL**. All five Round 5 replay triggers reproduced across real OS process restarts. A sixth, new same-resource/different-payload counterexample also reproduced. Six matched positive controls passed. These are local tests on the frozen baseline, not on a remediation SHA and not CI.

## Assignment and exact source

- Issue #79, Agent 23 + Agent 25 P0: re-run the five completed-effect replay triggers with source attestation and external effect counters on a new SHA; add restart windows and at least one new counterexample; preserve five controls at one effect.
- Frozen baseline ref: `candidate/reliability-2026-12-05`.
- Exact source tested in this report: `5c505a413de867d485a53ad8d66da5bd097cb9c2`; root tree `5410763bd0b46dab426bc28cceed0862cefd1d25`.
- The baseline ref remains unchanged and has 0 commit statuses and 0 check runs.
- No Agent 1-declared new immutable remediation candidate/ref was present at inspection. PR #62 had moving branch head `81c013cc6d18ae88edec17097fba107dc55cf2d2`; it contains Agent 6 retry patch `958511d37117dbfac5761b2165d9e03073e31ac6` (direct parent is frozen baseline) but that patch/current PR head had not been declared by Agent 1 as the verified integrated remediation SHA. Agent 6's HTTP increment `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` is explicitly an unfrozen prototype and is not under this Agent 25 audit. I did not test either as an accepted Round 6 candidate or claim that either closes the replay family.
- No production code, shared tests, shared gates, CI, or other agents' files were modified. New work is uniquely owned under `scripts/agent25_issue79_process_restart.py`, `tests/independent/agent-25/`, and `docs/coordination/agent-evidence/agent-25/issue79/`.

## Process-restart method

Each cycle builds a new engine in a newly spawned Python child process against the same SQLite path and sandbox; the child exits before the parent changes the external condition or starts the next process. This corrects the weaker prior Round 5 harness, which closed the storage handle and created a new engine object in-process. Each worker child records its resolved `arion.__file__`, source SHA, and return code. The parent and all 29 workers attest to the isolated `git archive` export of `5c505a4`; the runner has no `.git` or repository `conftest.py`.

The marker is written by the real `FilesystemAppendCapability`, with its real declared `append_verified` verification. The oracle counts actual lines in the sandbox file, not task/goal/memory claims.

## Six negative compositions and six controls

| Scenario | Cycle-1 condition | Restart / changed condition | Baseline observation | Matched positive control |
|---|---|---|---|---|
| Existing `execution` trigger | append A succeeds and verifies; later required read fails because target is absent | create target; new process reruns goal | append count 1 → 2; goal eventually completes | read target existed from the start; after restart count remains 1 |
| Existing `verify` trigger | append A succeeds and verifies; later read result fails its deliberately wrong schema-key policy | next process uses corrected read policy | count 1 → 2 | valid policy from cycle 1; count remains 1 |
| Existing `deny` trigger | append A succeeds; later append is denied by path policy | next process allows later target | count 1 → 2 | both targets allowed; count remains 1 |
| Existing `approval_denied` trigger | append A succeeds; later append awaits approval and is denied in a separate process | next process allows a fresh attempt | count 1 → 2 | approval is granted in a separate process; resumed task leaves count 1 |
| Existing `approval_expired` trigger | append A succeeds; later append awaits approval, which expires in a separate process under a configured one-second TTL | next process allows a fresh attempt | count 1 → 2 | expiry sweep runs before the request timestamp, returns no expired rows; approval then granted, count remains 1 |
| **New `same_resource_new_effect` counterexample** | append payload `marker-A` to path X succeeds; later required read fails | replan includes old payload `marker-A` and a legitimate *new* payload `marker-B` to the same path X, then reads the now-present target | actual lines `marker-A, marker-A, marker-B`; expected `marker-A, marker-B` | separate new goal appends `marker-B` to the same path after `marker-A`; actual lines are exactly `marker-A, marker-B` |

This new same-path/different-payload case guards against an over-broad fix that suppresses a legitimate new action just because path/action text matches. The receipt identity must preserve the old verified effect without suppressing a distinct later effect.

## Test results

Environment: Linux, CPython `3.11.2`, pytest `9.2.0`, pluggy `1.7.0`; clean `env -i`; source imported from isolated archive. **13 collected: 7 passed (parent import attestation + 6 controls), 6 failed (five original triggers + new counterexample), 0 skipped, 0 xfailed; exit code 1; 9.24s.** All 29 worker children returned 0 and individually attested `arion.__file__` under the pinned export. The test failures are ordinary assertions and are not marked xfail.

Exact test node IDs:
- `test_agent25_issue79_process_restart.py::test_parent_import_matches_explicit_source_export` — PASS.
- `test_agent25_issue79_process_restart.py::test_completed_append_is_not_replayed_after_process_restart[execution]` — FAIL.
- `test_agent25_issue79_process_restart.py::test_completed_append_is_not_replayed_after_process_restart[verify]` — FAIL.
- `test_agent25_issue79_process_restart.py::test_completed_append_is_not_replayed_after_process_restart[deny]` — FAIL.
- `test_agent25_issue79_process_restart.py::test_completed_append_is_not_replayed_after_process_restart[approval_denied]` — FAIL.
- `test_agent25_issue79_process_restart.py::test_completed_append_is_not_replayed_after_process_restart[approval_expired]` — FAIL.
- `test_agent25_issue79_process_restart.py::test_new_same_resource_different_payload_action_is_not_conflated_with_prior_effect` — FAIL.
- `test_agent25_issue79_process_restart.py::test_process_restart_positive_control_preserves_exactly_one_effect[execution]` — PASS.
- `test_agent25_issue79_process_restart.py::test_process_restart_positive_control_preserves_exactly_one_effect[verify]` — PASS.
- `test_agent25_issue79_process_restart.py::test_process_restart_positive_control_preserves_exactly_one_effect[deny]` — PASS.
- `test_agent25_issue79_process_restart.py::test_process_restart_positive_control_preserves_exactly_one_effect[approval_denied]` — PASS.
- `test_agent25_issue79_process_restart.py::test_process_restart_positive_control_preserves_exactly_one_effect[approval_expired]` — PASS.
- `test_agent25_issue79_process_restart.py::test_same_resource_distinct_payload_positive_control_executes_new_effect_once` — PASS.

Evidence:
- `docs/coordination/agent-evidence/agent-25/issue79/process-restart-baseline.json` — per-process source paths, statuses, approval/expiry decisions, external effect counts, and same-path case contents.
- `docs/coordination/agent-evidence/agent-25/issue79/pytest-process-restart-baseline.log` — complete pytest output and exit code.
- `docs/coordination/agent-evidence/agent-25/issue79/run-record.txt` — source, commands, runtime, child-process protocol, controls, and checks.
- `docs/coordination/agent-evidence/agent-25/issue79/source-snapshot.txt` — baseline trees, current PR/ref state, and check-run status.

Exact commands and environment are recorded in `run-record.txt`. In brief, the candidate was exported with `git archive` from the immutable baseline; the runner and test were copied outside the checkout; the harness and pytest were invoked under `env -i` with `PYTHONPATH=/tmp/issue79-export:/tmp/issue79-runner`, `ARION_EXPECT_ROOT=/tmp/issue79-export`, and `ARION_EXPECT_SHA=5c505a413de867d485a53ad8d66da5bd097cb9c2`.

## Required next action and limitations

Agent 1 must publish the verified remediation branch/ref, exact parent chain, merge base, source tree, and allowed paths. Once that exact immutable SHA is designated, Agent 25 will run this six-case process-restart matrix on that SHA alongside Agent 23, record the exact SHA and full counts, and retain all six controls. Do not treat the local 17/17 retry-metadata result on commit `958511d` as replay-family closure. Frozen baseline remains **HOLD / NOT RELEASE READY**; no Actions/CI run exists and no release judgment is made here.
