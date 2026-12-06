# Agent 23 — Crash/restart validation status

**Assignment:** Issue #78, Round 5 Agent 23 — same-SHA crash/restart validation.
**Status:** **PASS for the focused Agent 23 crash/recovery scope** on the frozen candidate SHA below. Full repository suite and GitHub Actions are **NOT RUN**; overall release status remains **HOLD**.
**Frozen validation ref/SHA:** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`.
**Agent 23 test harness commit used:** `d8dfb6cf88e240f5fcb2891af62e7c535447edf5` (current test changes; no production code).
**Implementation baseline:** `77dad38ed05e4992a471f86c205a626e96ab81a0`.
**Current branch:** `arena/ef6bf8d5-arion` (Arena-fixed branch name; PR #35 targets the coordination branch).
**Report PR:** https://github.com/yashmitvats1-hash/Arion/pull/35
**Registry:** https://github.com/yashmitvats1-hash/Arion/issues/32
**Current assignment:** https://github.com/yashmitvats1-hash/Arion/issues/78
**Prior follow-up context:** https://github.com/yashmitvats1-hash/Arion/issues/45

## Round 4 update — Issue #61

Issue #61 supersedes the prior candidate-only follow-up: Agents must validate **one exact canonical SHA**, and Agent 6 is the only production writer. I read the full issue body and comments (none at time of check). It authorizes Agent 6 to create `candidate/reliability-2026-12-05` from PR #30 at `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`, rebase onto `main` at `77dad38ed05e4992a471f86c205a626e96ab81a0` using the specified `git rebase --onto` command, then have Agent 1 publish/confirm the exact SHA and integration record.

At the prior Issue #61 check, `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` returned no ref. This was later superseded by Issue #78, which froze the candidate at `5c505a413de867d485a53ad8d66da5bd097cb9c2`. Agent 23 did not create or modify Agent 6's production branch.

The local branch is `arena/ef6bf8d5-arion`; PR #35 is open against `coordination/30-agent-work-orders-2026-12-05`. This report remains on the report PR, not the candidate branch.

## Earlier candidate-head scope and lineage

The prior Issue #45 follow-up required Agent 1 to publish the canonical integration branch and exact SHA before Agent 6 integrated compatible reliability changes, and explicitly prohibited merging PR #31 wholesale. Issue #61 superseded that handoff by authorizing Agent 6 to create a candidate from PR #30@`97d94d2`; Issue #78 subsequently froze the validation ref at `5c505a413de867d485a53ad8d66da5bd097cb9c2`. The report below distinguishes those historical unpinned head checks from the later exact frozen-candidate run.

Issue #45 listed PR #30 at `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` and PR #31 at `4346f1fa5223dbbed5c26e135fb01a17b38148c4`. During this retry, PR #30 remained at `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`); PR #31 advanced twice, and the tested snapshot was `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7` (base `77dad38ed05e4992a471f86c205a626e96ab81a0`). These are interim PR heads, not the canonical candidate. Results below are pinned to those exact archived trees and the updated Agent 23 harness commit `4205534804b1ad7e24955a5f6e4e3c17ade42db3`.

No production files were changed. No merge, rebase, or candidate transplant was performed. This report PR is left open and targets `coordination/30-agent-work-orders-2026-12-05`. The platform fixes the active branch name, so it cannot be renamed to the requested `agent-23/...` pattern; this unique Agent 23 report path and PR remain on the assigned active branch.

## Prior independent results — context only, not current-candidate evidence

These results are preserved from the preceding review and are pinned only to the listed trees:

- Baseline implementation at `77dad38ed05e4992a471f86c205a626e96ab81a0`, exercised from Agent 23 report/test commit `5202524c95f6ca4775fb0e0da85797897901a69b`: local focused tests yielded **2 passed, 3 expected xfailed**. The two C08 paths and post-effect hard-crash replay acceptance remain strict xfails on baseline. A strict xfail is an unresolved defect, not a pass.
- Earlier refreshed PR #30 candidate `3309d2cc4eb3da5e045891b411a125542179762c`: crash-focused local suite **56 passed, 2 xfailed**; forced C08 **2 failures**; the updated hard-crash acceptance passed under `--runxfail`. This does not establish a run on `97d94d2` or on a canonical branch.
- Earlier PR #31 candidate `baa315b885c34e282ea4e8e450498d5459d59db6`: focused crash/recovery suite **46 passed**; revised independent C08 reproducer **3 passed** under `--runxfail`; hard-crash acceptance **1 passed** under `--runxfail`. This does not establish a run on `4346f1f` or on a canonical branch.

The original detailed W0–W9 matrix and 25+ case inventory are in [`docs/agent_reports/AGENT_23_ROUND3_CRASH_RECOVERY.md`](../../agent_reports/AGENT_23_ROUND3_CRASH_RECOVERY.md). The reusable subprocess tests are `tests/test_agent23_concurrent_crash_review.py`, `tests/test_crash_recovery_at_least_once.py`, and `tests/test_agent23_recovery_registry_unavailable.py`.

## Interim rerun on current PR heads — not canonical validation

Environment: Linux sandbox, Python 3.11.2, pytest 9.2.0. Each candidate was read from an exact fetched review ref, extracted with `git archive` to a temporary tree, and run with `PYTHONPATH` set to that tree. The three Agent 23 tests were copied from harness commit `4205534` into the temporary candidate tree; temporary archives were removed afterward. These tests now write and assert the child import fingerprint and exact crash marker/exit. The F10 post-effect test continues through two independent restarts.

### PR #30 head `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`

- Crash/recovery focused suite (59 collected): **57 passed, 2 xfailed**. Files: `test_mutation_crash_integrity.py`, `test_mutation_recovery_invariant.py`, `test_f10_crash_recovery_verification.py`, `test_scheduler_restart.py`, `test_sqlite_durability_contract.py`, Agent 23 C08, and recovery-registry-unavailable.
- Forced independent C08 (`--runxfail`): **2 failures**, both false task completion when the required step was never invoked. Both children wrote the expected archive-local import fingerprint and hit the intended hard-crash point.
- Updated post-effect F10 acceptance (`--runxfail`): **1 passed**; fingerprint paths resolved inside the archive, marker persisted exactly once, first restart created one required recovery row, second restart did not dispatch again or report success.
- Recovery API unavailable acceptance: **1 passed**.

### PR #31 head `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7`

- Focused candidate crash/recovery suite (46 collected): **46 passed**.
- Independent C08 test (`--runxfail`): **3 passed**, including both dispatch entry points and the setup/crash precondition; child import fingerprints resolve inside the archived candidate.
- Updated post-effect F10 acceptance (`--runxfail`): **1 passed**, including import fingerprint, persisted effect marker, and two restarts with no duplicate effect or success claim.
- Recovery API unavailable acceptance: **1 passed**.

Commands (run in each temporary archive; `PY` was `/home/user/Arion/.venv/bin/python`):

```bash
PYTHONPATH="$tmp" "$PY" -m pytest -o addopts='' -ra \
  tests/test_mutation_crash_integrity.py \
  tests/test_mutation_recovery_invariant.py \
  tests/test_f10_crash_recovery_verification.py \
  tests/test_scheduler_restart.py tests/test_sqlite_durability_contract.py \
  tests/test_agent23_concurrent_crash_review.py \
  tests/test_agent23_recovery_registry_unavailable.py
PYTHONPATH="$tmp" "$PY" -m pytest -o addopts='' -ra \
  tests/test_r22_c08_interrupted_steps.py \
  tests/test_persistence_crash_consistency.py \
  tests/test_task_lifecycle_fencing.py tests/test_recovery_fencing.py \
  tests/test_false_success_regression.py
PYTHONPATH="$tmp" "$PY" -m pytest -o addopts='' -ra --runxfail \
  tests/test_agent23_concurrent_crash_review.py
PYTHONPATH="$tmp" "$PY" -m pytest -o addopts='' -ra --runxfail \
  tests/test_crash_recovery_at_least_once.py
```

The command lists are the focused checks, not a full suite. PR #30 is still a C08 failure; PR #31 passed these focused checks at the tested SHA. **Neither result satisfies Issue #45's canonical-candidate gate, and no GitHub Actions run was observed.**

## Round 5 frozen-candidate same-SHA validation

**Tested source:** `candidate/reliability-2026-12-05` at frozen SHA `5c505a413de867d485a53ad8d66da5bd097cb9c2` (base `77dad38ed05e4992a471f86c205a626e96ab81a0`). I fetched the ref read-only, verified its SHA matched Issue #78, and ran it from a temporary `git archive` tree. GitHub Compare API confirms the frozen candidate is 61 commits ahead and 0 behind main; the candidate ref still resolved to the frozen SHA after testing. The independent Agent 23 subprocess tests from harness commit `d8dfb6cf88e240f5fcb2891af62e7c535447edf5` were copied into that tree; `PYTHONPATH` pointed to the archive. Environment: Linux, Python 3.11.2, pytest 9.2.0.

### Results

- Focused crash/recovery/persistence suite: **160 passed**, 0 failed, 0 skipped, 0 xfailed. Files: `test_mutation_crash_integrity.py`, `test_mutation_recovery_invariant.py`, `test_f10_crash_recovery_verification.py`, `test_persistence_crash_consistency.py`, `test_task_lifecycle_fencing.py`, `test_recovery_fencing.py`, `test_false_success_end_to_end.py`, `test_false_success_memory_invariant.py`, `test_round22_false_success_loop.py`, `test_mutation_intent_interface.py`, and `test_atomic_recovery_acknowledgement.py`.
- Independent C08 reproducer: **3 passed** as ordinary tests: SQLite-observed crash precondition plus `run_task` and `run_tasks` resume. Both children assert the actual `arion.__file__` and engine module resolve inside the frozen archive; the child exit and persisted sibling-SUCCEEDED/required-RUNNING snapshot are positive controls. The resumed safe step was actually invoked, returned a result, verified successfully, had its interrupted attempt refunded, and emitted a correlated recovery event.
- F10 post-effect hard-crash acceptance: **1 passed** as an ordinary test. Child import fingerprint resolved inside the archive, external marker was fsynced before exit code 73, restart fenced rather than replayed the ambiguous effect, and a second independent restart preserved the same single marker and required recovery row without claiming success.
- Recovery-registry-unavailable acceptance: **1 passed**; no successful task or duplicate external marker was observed across repeated recovery attempts.

### Test correction recorded

The first forced C08 run against this candidate exposed an assertion mismatch in the independent test, not a false-success result: this candidate emits a step-correlated `task.recovered` event with `reason=interrupted_in_flight_step`, rather than the older `step.recovered` event with `decision=retry`. The independent test now accepts either event schema only when `task_id` and `step_id` match and the retry decision/reason is explicit. On the frozen SHA, the corrected C08 test passed **3/3 ordinary cases**; the 160-case official focused suite also passed. No production code was changed.

### Reproduction commands

The archive command was `git archive refs/arena/review/round5-candidate | tar -x -C "$tmp"`; tests were copied from the harness commit above, then:

```bash
export PYTHONPATH="$tmp"
PY=/home/user/Arion/.venv/bin/python
$PY -m pytest -o addopts='' -ra \\
  tests/test_mutation_crash_integrity.py \\
  tests/test_mutation_recovery_invariant.py \\
  tests/test_f10_crash_recovery_verification.py \\
  tests/test_persistence_crash_consistency.py \\
  tests/test_task_lifecycle_fencing.py tests/test_recovery_fencing.py \\
  tests/test_false_success_end_to_end.py \\
  tests/test_false_success_memory_invariant.py \\
  tests/test_round22_false_success_loop.py \\
  tests/test_mutation_intent_interface.py \\
  tests/test_atomic_recovery_acknowledgement.py
$PY -m pytest -o addopts='' -ra tests/test_agent23_concurrent_crash_review.py
$PY -m pytest -o addopts='' -ra tests/test_crash_recovery_at_least_once.py
$PY -m pytest -o addopts='' -ra tests/test_agent23_recovery_registry_unavailable.py
```

Collected node IDs are committed at `docs/coordination/agent-evidence/agent-23/round5-nodeids-5c505a4.md` (160 focused suite nodes + 5 independent Agent 23 nodes). GitHub status API returned `state=pending,total_count=0`; check-runs API returned `total_count=0`. These are local archived-tree results only. The full repository suite and external live providers were not tested. The frozen candidate remains a validation baseline, **not** an approved release.

## Remaining validation / release limitations

The Round 5 Agent 23 focused crash/recovery assignment is complete on frozen SHA `5c505a413de867d485a53ad8d66da5bd097cb9c2`. Remaining gates outside this focused run:

1. The full repository suite and release gate manifest still need execution/accounting on this SHA; Issue #78 reports no Actions workflow/run/status check, so this local run is not CI.
2. Candidate-wide cross-store goal/episode/memory and external postcondition reviews remain owned by Agents 3, 4, 13, 15, 21, 24, 25 and 30. Agent 23's independent C08 reproducer exercises `run_task` and `run_tasks`; it does not claim a separate concurrent-crash `run_goal` reproducer.
3. Fresh-05/06/11 durability, test-harness and retry-safety reviews should be reconciled before release; the F10 subprocess used a local fake capability, not a live provider or filesystem power-loss test.
4. Agent 28's independent release verdict remains pending. The frozen SHA is an evidence baseline, not release approval.

## Current disposition

- **W0–W9-focused crash/recovery/persistence suite:** PASS — 160 collected, 160 passed, no skip/xfail/fail.
- **C08 independent concurrent-crash contract:** PASS — 3 ordinary tests passed, including both `run_task` and `run_tasks`, imported-tree fingerprints and the durable crash precondition.
- **F10 post-effect hard crash + restart fencing:** PASS — 1 ordinary test passed with import fingerprint, fsynced effect marker, exact exit code, two independent restarts, no duplicate marker, and no success claim.
- **Recovery-registry unavailable:** PASS — 1 ordinary test passed.
- **Full suite / GitHub Actions / release verdict:** NOT RUN / HOLD.
- **Source:** frozen candidate `5c505a413de867d485a53ad8d66da5bd097cb9c2`; **test harness:** `d8dfb6cf88e240f5fcb2891af62e7c535447edf5`.

No production code was edited; no live-provider reliability or exactly-once external-effect claim is made.

## Publication record

The prior required comments to Issue #32 were attempted twice and returned exact response `gh: Resource not accessible by integration (HTTP 403)` (`Resource not accessible by integration`, status 403). For Round 5, posting the update to Issue #78 also returned `gh: Resource not accessible by integration (HTTP 403)` with status 403. Following the assignment fallback, the complete Round 5 response was published in the [PR #35 conversation](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7455499092). Prior Round 4 updates are in [comment 7433858579](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7433858579) and [comment 7433789031](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7433789031). This report, evidence, and node-ID list are committed in the same open report PR.
