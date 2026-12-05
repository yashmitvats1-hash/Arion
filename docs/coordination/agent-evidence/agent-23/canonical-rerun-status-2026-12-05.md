# Agent 23 evidence index — canonical rerun blocker

This evidence index accompanies `docs/coordination/agent-reports/agent-23-crash-recovery-2026-12-05.md`.

## SHA pins

- Prior Agent 23 test/report commit used for the baseline result: `5202524c95f6ca4775fb0e0da85797897901a69b`.
- Production implementation under local baseline test: `77dad38ed05e4992a471f86c205a626e96ab81a0`.
- Issue #45 listed PR #30: `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`.
- Issue #45 listed PR #31: `4346f1fa5223dbbed5c26e135fb01a17b38148c4`.
- **Canonical candidate SHA: NOT DESIGNATED.** Neither PR head is treated as canonical.

## Local baseline execution

Environment: Linux sandbox, Python 3.11.2, pytest 9.2.0, `.venv`.

```bash
.venv/bin/python -m pytest -q -rxX \
  tests/test_agent23_concurrent_crash_review.py \
  tests/test_crash_recovery_at_least_once.py \
  tests/test_agent23_recovery_registry_unavailable.py
```

Result at Agent 23 report/test commit `5202524c95f6ca4775fb0e0da85797897901a69b`, using implementation from baseline `77dad38ed05e4992a471f86c205a626e96ab81a0`: **2 passed, 3 strict xfailed**, exit 0. The xfails are both C08 entry paths and the replay-unsafe post-effect crash acceptance test. The xfails indicate reproduced baseline defects; they are not passes.

The previously run candidate-archive results are pinned and described in the main report. No current canonical-tree test command was executed because there is no designated candidate SHA. No CI run is claimed.

## GitHub publication fallback

Posting the required registry update to Issue #32 failed with exact response `gh: Resource not accessible by integration (HTTP 403)` (`Resource not accessible by integration`, status 403). The complete update was published instead in the [PR #35 conversation](https://github.com/yashmitvats1-hash/Arion/pull/35#issuecomment-7433789031), per the Issue #32 fallback protocol.
