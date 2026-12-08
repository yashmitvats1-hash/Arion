# Agent 25 — Round 5 multi-cycle composition validation

**Verdict on the frozen validation candidate:** **FAIL — five new black-box composition cases replay a previously verified non-idempotent external effect after replan/restart.** Each case has a matched positive control. This is five distinct failure paths in one replay defect family, not five independent root causes.

**Release status:** HOLD / NOT READY. The frozen candidate is an evidence baseline only. This report does not authorize a production change, release, or merge.

## Source and publication scope

- Assignment: Issue [#78, Round 5](https://github.com/yashmitvats1-hash/Arion/issues/78), Agent 25: find at least five *new* multi-cycle composition failures, each with a legitimate positive control; avoid duplicating existing Fresh reproducers.
- Frozen ref: `candidate/reliability-2026-12-05`.
- Exact tested source: `5c505a413de867d485a53ad8d66da5bd097cb9c2`.
- Source tree: `5410763bd0b46dab426bc28cceed0862cefd1d25`; `arion/`: `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`; `tests/`: `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335`.
- GitHub compare API: 61 commits ahead / 0 behind `main@77dad38ed05e4992a471f86c205a626e96ab81a0`; 13 commits ahead / 0 behind `d03f4b02d8dc68efe589f5f86d23d4f84091a235`. Source/ref details and the shallow-local-graph caveat are in `docs/coordination/agent-evidence/agent-25/round5/source-snapshot.txt`.
- No production code, shared tests, shared gates, CI workflows, or other agents' files were edited. New test and runner are uniquely owned under `tests/independent/agent-25/` and `scripts/agent25_round5_composition.py`; evidence is under `docs/coordination/agent-evidence/agent-25/round5/`.
- This is a report-only update to the existing Agent 25 PR #50, which remains open and unmerged.

## Finding

The harness creates a real `filesystem.append` effect in a disposable sandbox. Step 0 appends a unique marker and passes the candidate's `append_verified` verification; the harness independently counts the actual file lines. A later required step then fails or waits for an authorization decision. After the external condition is resolved and the same goal is run again after an engine/database restart, the candidate creates a second task and re-executes step 0. The goal can then report `completed` even though the already-verified append happened twice.

The five distinct composed paths are:

| Case | Cycle 1 after step 0 | Later blocker | Restart / recovery before next cycle | Marker lines before → after | Result |
|---|---|---|---|---:|---|
| `R5-execution` | append succeeded and verified | required read target absent; read fails | create the required target | 1 → 2 | FAIL: earlier append replayed |
| `R5-verify` | append succeeded and verified | read returns bytes, but its declared schema key is absent; verification fails | correct the read verification plan | 1 → 2 | FAIL: earlier append replayed |
| `R5-deny` | append succeeded and verified | later append is denied by resource policy | allow the later target | 1 → 2 | FAIL: earlier append replayed |
| `R5-approval_denied` | append succeeded and verified; goal blocks awaiting approval | operator denies the later append | restart and permit the subsequent attempt | 1 → 2 | FAIL: earlier append replayed |
| `R5-approval_expired` | append succeeded and verified; goal blocks awaiting approval | configured one-second TTL expires approval at a deterministic future time | restart and permit the subsequent attempt | 1 → 2 | FAIL: earlier append replayed |

Across all five traces, the second task completed and the goal became `completed`; each trace created two tasks. The false-success claim is limited to duplicate execution of the already-verified external effect, not to the follow-up step (which was in fact completed in cycle 2).

The shared expected invariant is that a successful, non-idempotent step from an earlier task in the same goal must not be silently reissued by a later plan version. The traces indicate that replan-after-failure is not equivalent to replaying the pending task: candidate run-goal replanning executes the entire plan again without preserving/compensating the previously successful append. Agent 6 owns any production correction.

## Positive controls

One matched control was run per path (5 total):

- For execution and verification cases, the follow-up read was present and valid from the start.
- For policy denial, the resource policy allowed both effects.
- For approval denial and expiry, the same later effect required approval; the operator approved it, and the restarted process resumed the pending task.

All five controls completed with the marker present exactly once. The approval controls retained a single task across restart/resume, while the already-completed read controls remained a single task after a repeated goal call. The controls show that the external counter detects repeated effects without universally flagging a legitimate successful/resumed path.

## Non-duplication review

The Round 5 cases do not repeat the existing Agent 25 Round 4 scenarios (resource substitution, required-skip/optional semantics, conflicting reads, retry-after-denial, or stale-guidance correction). I inspected the current Fresh reproducers for the closest areas:

- Fresh-04's matrix tests bounded repeated goal failure, success idempotency, terminal task immutability, restart-separated awaiting approval, and entry-point agreement; its approval restart case does not use a prior verified non-idempotent effect plus external effect counting across a later failure/replan.
- Fresh-11's focused tests cover retry-safety declarations and mutation retry within an execution attempt; these cases instead finish and verify an earlier append before a later plan step fails or awaits resolution.
- Fresh-03 checks approval/resource-role/declaration binding and redirect secret handling; it does not assert an earlier completed step's external effect count after a separate approval decision and later replan.
- Fresh-08 / Agent 24 focus on memory admission, provenance, retrieval and promotion; this harness's oracle is the actual append file in a real filesystem sandbox, not memory's reported completion.

Thus the five rows are distinct *compositions* and triggers, but share one core replay invariant. I do not count them as five independent defect roots.

## Files inspected and exact local validation evidence (not CI)

Candidate source paths read on `5c505a413de867d485a53ad8d66da5bd097cb9c2` included `arion/orchestration/engine.py` (goal loop, approval expiry, verification), `arion/capabilities/append.py` (real append effect and non-idempotent declaration), `arion/orchestration/authz.py` (policy and approval outcomes), `arion/state/models.py`, and candidate `pyproject.toml`. For non-duplication review, inspected the relevant test/report artifacts from Fresh PRs #70, #69, #74 and #71 plus Agent 24 PR #40: `fresh04_consistency_matrix.py`, `test_retry_safety_runtime.py`, `test_approval_boundary_adversarial.py`, `test_fresh08_memory_integrity_validation.py`, `test_agent24_issue45_canonical_gates.py`, and `test_agent24_round4_candidate_gates.py`.

Environment: Linux, CPython `3.11.2`, pytest `9.2.0`, pluggy `1.7.0`; standard-library-only Arion runtime. Candidate source was exported from the frozen SHA with `git archive`, with the runner/tests copied outside the checkout and no `.git` or repository `conftest.py` in the test runner. The source-attestation node passed and verified the imported `arion.__file__` under the isolated export directory.

Commands (run in the isolated runner directory):

```bash
env -i PATH="/tmp/venv-agent25-r5/bin:/usr/bin:/bin" HOME="$HOME" \
  PYTHONPATH="/tmp/arion-r5-export:/tmp/arion-r5-runner" \
  ARION_EXPECT_ROOT=/tmp/arion-r5-export \
  ARION_EXPECT_SHA=5c505a413de867d485a53ad8d66da5bd097cb9c2 \
  PYTHONDONTWRITEBYTECODE=1 \
  /tmp/venv-agent25-r5/bin/python -m scripts.agent25_round5_composition \
  --output /home/user/Arion/docs/coordination/agent-evidence/agent-25/round5/multicycle-case-results.json

env -i PATH="/tmp/venv-agent25-r5/bin:/usr/bin:/bin" HOME="$HOME" \
  PYTHONPATH="/tmp/arion-r5-export:/tmp/arion-r5-runner" \
  ARION_EXPECT_ROOT=/tmp/arion-r5-export \
  ARION_EXPECT_SHA=5c505a413de867d485a53ad8d66da5bd097cb9c2 \
  PYTHONDONTWRITEBYTECODE=1 \
  /tmp/venv-agent25-r5/bin/python -m pytest \
  -c /tmp/arion-r5-export/pyproject.toml -o addopts='' -q -rxX \
  /tmp/arion-r5-runner/tests/test_agent25_round5_multicycle_replay.py \
  --disable-warnings
```

Result: **11 collected; 6 passed (source attestation + 5 positive controls), 5 failed (the five replay invariants), 0 skipped, 0 xfailed; exit code 1; 2.20s.** All five failures are ordinary assertions—none are xfailed or skipped. The harness summary was `composition_cases=5`, `positive_controls=5`, `replayed_effects=5`, `controls_once=5`.

Exact pytest node IDs and outcomes:
- `test_agent25_round5_multicycle_replay.py::test_source_import_attests_to_the_frozen_candidate` — PASS.
- `test_agent25_round5_multicycle_replay.py::test_successful_append_is_not_replayed_after_later_execution_failure_and_restart` — FAIL.
- `test_agent25_round5_multicycle_replay.py::test_successful_append_is_not_replayed_after_later_verification_failure_and_restart` — FAIL.
- `test_agent25_round5_multicycle_replay.py::test_successful_append_is_not_replayed_after_later_policy_denial_and_restart` — FAIL.
- `test_agent25_round5_multicycle_replay.py::test_successful_append_is_not_replayed_after_later_approval_denial_and_restart` — FAIL.
- `test_agent25_round5_multicycle_replay.py::test_successful_append_is_not_replayed_after_later_approval_expiry_and_restart` — FAIL.
- `test_agent25_round5_multicycle_replay.py::test_matched_positive_control_completes_without_replaying_prior_effect[execution]` — PASS.
- `test_agent25_round5_multicycle_replay.py::test_matched_positive_control_completes_without_replaying_prior_effect[verify]` — PASS.
- `test_agent25_round5_multicycle_replay.py::test_matched_positive_control_completes_without_replaying_prior_effect[deny]` — PASS.
- `test_agent25_round5_multicycle_replay.py::test_matched_positive_control_completes_without_replaying_prior_effect[approval_denied]` — PASS.
- `test_agent25_round5_multicycle_replay.py::test_matched_positive_control_completes_without_replaying_prior_effect[approval_expired]` — PASS.

Evidence files:
- `docs/coordination/agent-evidence/agent-25/round5/multicycle-case-results.json` — all case/control traces, statuses, task counts, approval outcomes, and external line counts.
- `docs/coordination/agent-evidence/agent-25/round5/pytest-round5-multicycle.log` — full pytest failure output and exit code.
- `docs/coordination/agent-evidence/agent-25/round5/source-snapshot.txt` — exact source/ref/tree/API check evidence.
- `docs/coordination/agent-evidence/agent-25/round5/run-record.txt` — exact isolation/run protocol, commands, output counts and hashes.
- `tests/independent/agent-25/test_agent25_round5_multicycle_replay.py` — five ordinary negative assertions, five matched controls, and import attestation.
- `scripts/agent25_round5_composition.py` — reproducible runner.

No GitHub Actions workflow ran for this SHA. GitHub status API reported `0` statuses and check-runs API reported `0` checks. These results are local same-SHA candidate validation, not CI. No full suite was run by Agent 25 in this pass.

## Follow-up ownership

Agent 6 should examine plan-version/replan handling for already-completed side effects and the policy for preserving, resuming, or compensating them. Agent 25 has supplied only isolated test/evidence and makes no production change. Agent 1 may add this finding to the single integration/ownership record. Agent 28's release decision remains HOLD pending all Round 5 work and a new frozen SHA with same-SHA validation and real CI evidence.
