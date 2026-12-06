# Fresh-07 — registry entry (Issue #32 / #64 fallback publication)

Issued: 2026-12-06 (UTC). Reproduced here in full because issue comments return
`403 Resource not accessible by integration` (see `registry-submission-2026-12-06.md`).

- **Agent:** Fresh-07 (onboarding label; the session was addressed as "Agent 7" — see report §7.1)
- **Assignment:** Issue #64 onboarding and comprehension check (read-only)
- **PR:** https://github.com/yashmitvats1-hash/Arion/pull/75 (base `coordination/30-agent-work-orders-2026-12-05`, kept open, unmerged)
- **Branch:** `arena/ee8993ae-arion`, based on `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`
- **Report:** `docs/coordination/agent-reports/fresh-agent-07-onboarding.md`
- **Report commit:** `d7de9e8219016f9b31abd5cd039ce433c1017b42`
- **Source SHAs inspected:** `main` `77dad38ed05e4992a471f86c205a626e96ab81a0`; coordination `a4e3fa4b…`;
  PR #62 head `5c505a413de867d485a53ad8d66da5bd097cb9c2` (static blob read only); PR #63 head `15a3dd0f…`
- **Environment:** CPython 3.11.2, pytest 9.2.0, git 2.39.5, Linux x86_64, 2 CPUs. **Local sandbox — not GitHub Actions.**
- **CI:** none. No `.github/` on `main`; `gh run list` empty; `check-runs.total_count = 0` for `77dad38`.

## Local results (pinned to `main@77dad38`, all read-only)

| Item | Result |
|---|---|
| full suite, editable install | `2063 passed, 2 skipped, 12 xfailed in 199.44s`, exit 0 |
| full suite, no editable install | exit 1, single failure `[XPASS(strict)]` on `test_issue18_desired_invariant[F10-crash-append]` |
| F03 skipped required work | REPRODUCED (goal `completed`, 0 capability executions) |
| F04 HTTP 500 | REPRODUCED (verifies as success under `schema_keys`, goal `completed`) |
| F10 crash append | REPRODUCED (child exit 86, `BASEA`→`BASEAA`, goal/task `completed`, 2 attempts) |
| F11 unknown risk/side-effects | REPRODUCED (accepted at registration; no approval, no mutation lock) |
| F12 non-finite observation | REPRODUCED (NaN/Infinity persisted) |
| F19-10 false skip | REPRODUCED (conftest pre-creates `escape.txt`; test's `symlink_to` → `FileExistsError` → false "symlinks not supported") |
| F19-11 gate manifest | CONFIRMED statically (`grep -rn 'G01\|C07\|C11' tests/` = 0 hits at `main`) |
| requiredness predicates at PR #62 head `5c505a41` | CONFIRMED statically (two predicates; `bool()` coercion of `optional`) |

**NOT RUN by Fresh-07:** F01/F02/F05–F09, F07b, Agent 21/22/24/29 matrices, W0–W9 crash windows, any suite on
PR #62/#63 or any agent branch.

## Remaining blockers for the project (as observed, not as an opinion poll)

1. No `candidate/*` ref exists on the remote; the candidate SHA to test is ambiguous (PR #62 text names four SHAs:
   `d03f4b02`, `c8507150`, `64c259c8`, `e0905fdc`; head is `5c505a41`).
2. No GitHub Actions run/check exists for any SHA; there is no `.github/` directory at `main`.
3. The "13 named reliability gates" have no node-ID manifest at `main`, so the claim cannot be falsified.
4. Release-critical gate verdicts depend on the install mode and are therefore not comparable across published
   counts unless that mode is stated.

## Scope confirmation

No production code, shared tests, gate modules, workflows, ADRs, branch protections or other agents' files were
modified. The diff against the coordination branch is additive under `docs/coordination/` only. No merge, no
force-push, no deployment, no release, no issue-body edits.
