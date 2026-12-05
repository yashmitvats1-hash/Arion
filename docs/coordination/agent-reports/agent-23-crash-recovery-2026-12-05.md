# Agent 23 — Crash/restart validation status

**Assignment:** Issue #45, Agent 23 — re-run W0–W9 and C08/F10 on the canonical reliability candidate.
**Status:** **BLOCKED / NOT RUN on canonical candidate.**
**Source/test commit exercised for baseline result:** `5202524c95f6ca4775fb0e0da85797897901a69b` (Agent 23 tests/report plus unchanged baseline implementation).
**Implementation baseline:** `77dad38ed05e4992a471f86c205a626e96ab81a0`.
**Current branch:** `arena/ef6bf8d5-arion` (Arena-fixed branch name; PR #35 targets the coordination branch).
**Report PR:** https://github.com/yashmitvats1-hash/Arion/pull/35
**Registry:** https://github.com/yashmitvats1-hash/Arion/issues/32
**Assignment:** https://github.com/yashmitvats1-hash/Arion/issues/45

## Blocker and scope

Issue #45 requires Agent 1 to publish the canonical integration branch and exact SHA before Agent 6 integrates compatible reliability changes. The assignment explicitly says not to merge PR #31 wholesale. At the time of this report, Issue #45 identifies the latest PR #30 and #31 heads but still names Agent 1's designation as the next immediate action; it does **not** designate a canonical branch/SHA. Therefore no test run is represented as validation of the canonical candidate.

Issue #45 lists PR #30 at `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` and PR #31 at `4346f1fa5223dbbed5c26e135fb01a17b38148c4`. The issue says PR #30's production/tests trees are byte-identical to `3309d2cc4eb3da5e045891b411a125542179762c` with documentation-only changes, but Agent 23 has not independently verified those latest tree identities in this round. Neither PR head is the designated canonical candidate. Do not infer canonical validation from the earlier local results below.

No production files were changed. No merge, rebase, or candidate transplant was performed. This report PR is left open and targets `coordination/30-agent-work-orders-2026-12-05`. The platform fixes the active branch name, so it cannot be renamed to the requested `agent-23/...` pattern; this unique Agent 23 report path and PR remain on the assigned active branch.

## Prior independent results — context only, not current-candidate evidence

These results are preserved from the preceding review and are pinned only to the listed trees:

- Baseline implementation at `77dad38ed05e4992a471f86c205a626e96ab81a0`, exercised from Agent 23 report/test commit `5202524c95f6ca4775fb0e0da85797897901a69b`: local focused tests yielded **2 passed, 3 expected xfailed**. The two C08 paths and post-effect hard-crash replay acceptance remain strict xfails on baseline. A strict xfail is an unresolved defect, not a pass.
- Earlier refreshed PR #30 candidate `3309d2cc4eb3da5e045891b411a125542179762c`: crash-focused local suite **56 passed, 2 xfailed**; forced C08 **2 failures**; the updated hard-crash acceptance passed under `--runxfail`. This does not establish a run on `97d94d2` or on a canonical branch.
- Earlier PR #31 candidate `baa315b885c34e282ea4e8e450498d5459d59db6`: focused crash/recovery suite **46 passed**; revised independent C08 reproducer **3 passed** under `--runxfail`; hard-crash acceptance **1 passed** under `--runxfail`. This does not establish a run on `4346f1f` or on a canonical branch.

The original detailed W0–W9 matrix and 25+ case inventory are in [`docs/agent_reports/AGENT_23_ROUND3_CRASH_RECOVERY.md`](../../agent_reports/AGENT_23_ROUND3_CRASH_RECOVERY.md). The reusable subprocess tests are `tests/test_agent23_concurrent_crash_review.py`, `tests/test_crash_recovery_at_least_once.py`, and `tests/test_agent23_recovery_registry_unavailable.py`.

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
**BLOCKER:** Agent 1's canonical branch and exact SHA are not yet designated in Issue #45.
**Next action:** upon designation, refresh the repository and run the acceptance matrix against that exact SHA; publish an incremental report and evidence in this Agent 23 PR and update Issue #32 directly.
**Safety boundary:** no exactly-once claim, no production edit, no merge/release verdict.

## Publication record

The required comment to Issue #32 was attempted through GitHub but rejected with exact response `gh: Resource not accessible by integration (HTTP 403)` (`Resource not accessible by integration`, status 403). Following the registry fallback, the complete update was published in the [PR #35 conversation](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7433789031). This report and its evidence index are committed in the same open report PR.
