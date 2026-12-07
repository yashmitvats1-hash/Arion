# Agent 23 evidence index — Round 5 frozen-candidate validation

This evidence index accompanies `docs/coordination/agent-reports/agent-23-crash-recovery-2026-12-05.md`.

## Round 4 live candidate check — Issue #61

- Issue #61: https://github.com/yashmitvats1-hash/Arion/issues/61; state open, zero comments at check.
- Issue #61 instructs Agent 6 to create `candidate/reliability-2026-12-05` from PR #30@`97d94d2` and rebase onto main@`77dad38`; Agent 1 must confirm the resulting exact SHA.
- Command: `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` → empty output, exit 0; no remote canonical branch found.
- At that historical check, same-SHA candidate validation was **NOT RUN / BLOCKED**. Issue #78 later froze the branch at the SHA recorded below; Agent 23 did not create or modify it.

## SHA pins

- Prior Agent 23 test/report commit used for the baseline result: `5202524c95f6ca4775fb0e0da85797897901a69b`.
- Production implementation under local baseline test: `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- Issue #45 initially listed PR #30: `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`.
- Issue #45 initially listed PR #31: `4346f1fa5223dbbed5c26e135fb01a17b38148c4`.
- PR #30 exact head tested in this retry: `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`).
- PR #31 exact head tested in this retry: `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7` (base `77dad38ed05e4992a471f86c205a626e96ab81a0`).
- Round 5 frozen candidate ref/SHA: `candidate/reliability-2026-12-05` / `5c505a413de867d485a53ad8d66da5bd097cb9c2` (Issue #78).
- GitHub Compare API `77dad38...5c505a4`: `ahead_by=61`, `behind_by=0`, `status=ahead`; remote ref remained at the frozen SHA after tests.
- Round 5 Agent 23 test harness: `d8dfb6cf88e240f5fcb2891af62e7c535447edf5`; ordinary C08/F10 acceptance gates, actual child import fingerprints, and two-restart F10 check.

## Local baseline execution

Environment: Linux sandbox, Python 3.11.2, pytest 9.2.0, `.venv`.

```bash
.venv/bin/python -m pytest -q -rxX \
  tests/test_agent23_concurrent_crash_review.py \
  tests/test_crash_recovery_at_least_once.py \
  tests/test_agent23_recovery_registry_unavailable.py
```

Result at Agent 23 report/test commit `5202524c95f6ca4775fb0e0da85797897901a69b`, using implementation from baseline `77dad38ed05e4992a471f86c205a626e96ab81a0`: **2 passed, 3 strict xfailed**, exit 0. The xfails are both C08 entry paths and the replay-unsafe post-effect crash acceptance test. The xfails indicate reproduced baseline defects; they are not passes.

## Interim current-PR-head runs (not canonical)

Environment: Linux, Python 3.11.2, pytest 9.2.0. Candidate refs were fetched from `refs/pull/{30,31}/head`, archived to temporary directories, and Agent 23 tests copied from commit `4205534`. `PYTHONPATH` pointed to each archive.

- PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`: 59 focused tests **57 passed, 2 xfailed**; forcing C08 yielded **2 failures**; post-effect F10 with import fingerprint and two restarts **1 passed**; recovery API unavailable **1 passed**.
- PR #31 `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7`: focused suite **46 passed**; independent C08 forced contract **3 passed**; post-effect F10 with import fingerprint and two restarts **1 passed**; recovery API unavailable **1 passed**.

Exact invocations and interpretation are in the main report. These are archived PR-head checks only. No current canonical-tree test command was executed because Agent 1 has not designated a canonical SHA. No CI run is claimed.

## Round 5 frozen candidate — exact same-SHA run

Source `candidate/reliability-2026-12-05` was verified at `5c505a413de867d485a53ad8d66da5bd097cb9c2`. Candidate was archived read-only; Agent 23 harness commit `d8dfb6cf88e240f5fcb2891af62e7c535447edf5` was copied in. Python 3.11.2, pytest 9.2.0, Linux sandbox, `PYTHONPATH` pointed to the archive.

- 160 focused W0–W9/crash-recovery/persistence nodes: **160 passed**, 0 failed/skipped/xfail.
- Independent C08: **3 ordinary tests passed** (precondition + `run_task` + `run_tasks`) with imported module fingerprints inside the archive.
- F10 post-effect hard crash: **1 ordinary test passed**, exit marker after fsynced effect, import fingerprint, no blind replay across two independent restarts.
- Recovery-registry unavailable: **1 ordinary test passed**.
- All collected pytest node IDs: [`round5-nodeids-5c505a4.md`](round5-nodeids-5c505a4.md).

There is no full-repository-suite or GitHub Actions result for this SHA; overall release status remains HOLD. GitHub status API returned `state=pending,total_count=0`; check-runs API returned `total_count=0`. The first C08 probe expected the older `step.recovered` event shape; candidate emits step-correlated `task.recovered`. The harness was corrected to accept either explicit correlated retry event schema and all three C08 cases then passed as ordinary tests.

## GitHub publication fallback

Posting the earlier registry update to Issue #32 was attempted twice and failed with exact response `gh: Resource not accessible by integration (HTTP 403)` (status 403). The Round 5 update to Issue #78 returned the same exact 403. Following the assignment fallback, the complete Round 5 response was published in the [PR #35 conversation](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7455499092); prior Round 4 updates are in [comment 7433858579](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7433858579) and [comment 7433789031](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7433789031).
