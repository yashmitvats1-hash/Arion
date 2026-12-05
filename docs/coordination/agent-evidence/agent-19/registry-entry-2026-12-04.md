# Agent 19 — registry entry (issue #32 fallback)

**Date (UTC):** 2026-12-04
**Branch / report commit:** `arena/10181e62-arion` @ `ef89174`
**Report PR:** https://github.com/yashmitvats1-hash/Arion/pull/58

## Why this file exists

Work-order rule 6 requires every response to be registered in issue #32. This
token cannot comment there. The exact failure, reproduced twice:

```
$ gh issue comment 32 --body "..."
Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]

$ gh issue comment 45 --body "..."
(same class of refusal)
```

`gh issue view 32` and `gh issue view 45` both succeed; only `comment` is
refused. Per rule 6 this entry is committed and mirrored in the PR
conversation (PR #58 comment). **No permission change was attempted and none is
requested.**

## Registry content

| Field | Value |
|---|---|
| Agent | 19 — safety, oversight and human-control reviewer |
| Round | 4 (issue #45) |
| Tested source SHA | `ef89174` (production tree identical to `main@77dad38`) |
| Candidate SHA | **none designated** — candidate-diff review **NOT RUN** |
| CI | **no GitHub Actions run exists** |
| Verification status | **local pytest 9.2.0 only** |
| Local suite | `2120 passed, 2 skipped, 35 xfailed`, exit 0 (junit 2157/0/0/37) |
| Production edits | **none** |

## Findings

| ID | Severity | Status | Finding |
|---|---|---|---|
| F19-9 | **High** | CONFIRMED | No gate binds an approval to the resource set. F07 varies only the payload. Approving `dest=notes.txt` then retargeting `dest=secrets.env` completes the write; the approver was never shown the destination. Boundary holds → in-sandbox approval escape, not breakout. |
| F19-10 | Medium | CONFIRMED | `test_escape_via_symlink_blocked` has never executed: `conftest.py:68` already creates the path, so `symlink_to` raises `FileExistsError`, caught as "symlinks not supported on this platform". Message is false; capability blocks correctly. Harness defect, not a security hole. |
| F19-7 | Medium | CONFIRMED (simulated) | F05/F06 return `skipped` where symlink creation is refused → 2 of 12 security gates vanish and the run stays green. Latent locally; live in a restricted CI container. |
| F19-11 | Medium | CONFIRMED | The "13 named reliability gates" have no node-ID manifest in the repository. The acceptance condition is unfalsifiable and Agent 28 cannot verify it. |

## Delivered control (work-order rule 3)

`check_agent19_autonomy_exclusion.py` with three controls actually run:

| Control | Tree | Expected | Observed |
|---|---|---|---|
| negative | this branch | PASS | exit 0 |
| positive | PR #31 head `4346f1f` | FAIL | exit 1, 39 findings |
| error path | missing root | ERROR | exit 2 |

`test_agent19_autonomy_exclusion.py`: 10 tests, 10 passed, no skip, no xfail.

## Corrections (rule 11 — recorded, not edited)

- F19-8 ("6 non-strict xfails") is **withdrawn**. All xfails are strict; my
  grep had counted docstring prose mentioning `xfail`. Established from
  decorator lines and `-rX` output.

## Unowned items

F19-5 (no approval cancellation) and F19-6 (no approval expiry) are safe-stop
controls, sit inside this round's acceptance gate, and appear in **no** agent's
task list in issue #45.
