# Agent 23 — Crash/restart validation status

**Assignment:** Issue #45, Agent 23 — re-run W0–W9 and C08/F10 on the canonical reliability candidate.
**Status:** **BLOCKED / NOT RUN on canonical candidate.**
**Source/test commit exercised for baseline result:** `5202524c95f6ca4775fb0e0da85797897901a69b` (Agent 23 tests/report plus unchanged baseline implementation).
**Implementation baseline:** `77dad38ed05e4992a471f86c205a626e96ab81a0`.
**Current branch:** `arena/ef6bf8d5-arion` (Arena-fixed branch name; PR #35 targets the coordination branch).
**Report PR:** https://github.com/yashmitvats1-hash/Arion/pull/35
**Registry:** https://github.com/yashmitvats1-hash/Arion/issues/32
**Assignment:** https://github.com/yashmitvats1-hash/Arion/issues/45

## Round 4 update — Issue #61

Issue #61 supersedes the prior candidate-only follow-up: Agents must validate **one exact canonical SHA**, and Agent 6 is the only production writer. I read the full issue body and comments (none at time of check). It authorizes Agent 6 to create `candidate/reliability-2026-12-05` from PR #30 at `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`, rebase onto `main` at `77dad38ed05e4992a471f86c205a626e96ab81a0` using the specified `git rebase --onto` command, then have Agent 1 publish/confirm the exact SHA and integration record.

I checked `git ls-remote origin refs/heads/candidate/reliability-2026-12-05`; it returned no ref (empty output, exit 0). Issue #61 also states that no remote candidate branch exists. The candidate-specific same-SHA W0–W9/C08/F10 rerun therefore remains **BLOCKED / NOT RUN** until Agent 6 publishes the branch and Agent 1 confirms its exact SHA. The previously run PR #30/#31 interim checks below are not candidate acceptance evidence. I will not create or modify Agent 6's production branch.

The local branch is `arena/ef6bf8d5-arion`; PR #35 is open against `coordination/30-agent-work-orders-2026-12-05`. This report remains on the report PR, not the candidate branch.

## Blocker and scope

The prior Issue #45 follow-up required Agent 1 to publish the canonical integration branch and exact SHA before Agent 6 integrated compatible reliability changes, and explicitly prohibited merging PR #31 wholesale. Issue #61 now supersedes that handoff by authorizing Agent 6 to create the canonical candidate from PR #30@`97d94d2` and have Agent 1 confirm the resulting SHA. Issue #61's candidate branch was not yet published at the time of the live check; therefore no test run is represented as validation of the canonical candidate.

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

## Required validation after Agent 1 publishes the candidate

Once the canonical branch and immutable SHA are designated, Agent 23 will record that exact SHA and rerun:

1. W0–W9 persistence, dispatch, external-effect, settle, recovery, and repeated-restart windows, preserving expected/observed external marker state.
2. C08 through `run_task`, `run_tasks`, and `run_goal`, including repeated restart-separated resumes and durable task/goal/event outcome assertions.
3. F10 hard-crash cases: pre-effect dispatch fence, crash after a durable external marker but before capability return, and recovery-registry unavailable. Include two restarts and verify no duplicate marker.
4. Retry-safe/read-only re-dispatch separately from non-idempotent mutation fencing; no exactly-once external-effects claim.
5. Child-source integrity: record the imported Arion module path/fingerprint in the subprocess and assert the intended crash marker/exit code, with a positive control. A child import/setup failure is a failed test, never a non-reproduction.
6. The exact command lines, Python/pytest environment, all ordinary pass/skip/xfail/fail counts, and a bounded conclusion. Local execution will not be called CI; CI evidence must be an actual GitHub Actions run on the exact same SHA.

## Current disposition

**NOT RUN:** canonical-candidate W0–W9/C08/F10 validation.
**INTERIM:** latest fetched PR #30 and PR #31 heads were tested at the exact SHAs above; PR #30 C08 remains reproduced, and PR #31's tested focused paths pass.
**BLOCKER:** Agent 6 has not yet published `candidate/reliability-2026-12-05`, and Agent 1 has not confirmed its exact SHA per Issue #61.
**Next action:** after publication/confirmation, fetch that exact immutable SHA and run the acceptance matrix against it; publish an incremental report/evidence in this PR and retry updating Issue #32 directly.
**Safety boundary:** no exactly-once claim, no production edit, no merge/release verdict.

## Publication record

The required comment to Issue #32 was attempted twice through GitHub. Both attempts returned exact response `gh: Resource not accessible by integration (HTTP 403)` (`Resource not accessible by integration`, status 403). Following the registry fallback, the complete retry results were published in the [latest PR #35 conversation comment](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7433858579); the earlier status is in [comment 7433789031](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7433789031). This report and its evidence index are committed in the same open report PR.
