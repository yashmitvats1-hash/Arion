# Agent 18 — Round 5 submission record (Issue #78 §5 / §3 rule 6)

| Field | Value |
|---|---|
| Agent | 18 — security red team |
| Session branch | `arena/c30ecd6a-arion` |
| Branch base | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Report commit SHA | `94e17f4` (report + evidence + proposed tests) |
| Report file | `docs/coordination/agent-reports/agent-18-round5-redteam.md` |
| Tested source SHA | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (frozen validation ref; never moved, never amended) |
| Baseline SHA | `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`) |
| PR | #46, target `coordination/30-agent-work-orders-2026-12-05`, **open, unmerged** |
| PR conversation | https://github.com/yashmitvats1-hash/Arion/pull/46#issuecomment-7455533220 |
| Release state | HOLD / NOT READY (unchanged; Agent 28 is the only release judge) |

## Publication attempts and exact results

| Target | Command | Result |
|---|---|---|
| PR #46 conversation | `gh pr comment 46 --body …` | **SUCCESS** — https://github.com/yashmitvats1-hash/Arion/pull/46#issuecomment-7455533220 |
| Issue #78 | `gh issue comment 78 --body …` | **FAILED (permission)** — `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` |
| Issue #32 | `gh issue comment 32 --body …` | **FAILED (permission)** — `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` |

Per Issue #78 §3 rule 6, the complete response was published in this PR's own conversation and this registry entry is committed in-repo; the owner is not asked to relay anything.

## Commands executed (all local, none is CI)

| Purpose | Command | Exit | Result |
|---|---|---|---|
| Reproducer on `5c505a41` | `PYTHONPATH=/tmp/a18-frozen python docs/coordination/agent-evidence/agent-18/agent18_redirect_leak_repro.py --expect-source /tmp/a18-frozen` | 1 | `SUMMARY: FAIL=6 (s07a, s07b, s08, s12, s10, s11)`; controls PASS |
| Proposed tests on `5c505a41` | `ARION_EXPECT_SOURCE=/tmp/a18-frozen PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/tmp/a18-frozen python -m pytest -q -p no:cacheprovider tests/independent/agent-18 -rA` | 1 | **6 failed / 5 passed** (node IDs in the log) |
| Shipped redirect suite | `pytest -q tests/test_f08_redirect_policy_boundary.py` | 0 | **14 passed** (suite-gap evidence) |
| Shipped symlink test | `pytest -q -rs tests/test_capabilities.py -k symlink` | 0 | **1 skipped** — false explanation (F19-10) |
| Comparison baseline | same reproducer with `PYTHONPATH=/tmp/a18-main` | 1 | `.git` append **succeeds**; identical 6 HTTP vectors fail |

## Harness hazard recorded (not evidence)

`tests/conftest.py` executes `sys.path.insert(0, <repo root of that conftest>)`. A first attempt ran the proposed module from
`/home/user/Arion/tests/independent/agent-18` while pointing `PYTHONPATH` at the frozen worktree; the conftest then imported
`arion` from `/home/user/Arion` instead. That run was **discarded**. Every recorded run now asserts
`arion.__file__` under `ARION_EXPECT_SOURCE` and prints the resolved `http.py`/`engine.py` paths.

## Files added by Agent 18 (no production, shared-test, fixture, gate, workflow or ADR change)

```
docs/coordination/agent-reports/agent-18-round5-redteam.md
docs/coordination/agent-evidence/agent-18/agent18_redirect_leak_repro.py
docs/coordination/agent-evidence/agent-18/agent18-redirect-leak-5c505a41.log
docs/coordination/agent-evidence/agent-18/agent18-pytest-proposal-5c505a41.log
docs/coordination/agent-evidence/agent-18/agent18-shipped-suite-5c505a41.log
docs/coordination/agent-evidence/agent-18/agent18-source-excerpt-5c505a41.log
docs/coordination/agent-evidence/agent-18/agent18-main-77dad38-comparison.log
docs/coordination/agent-evidence/agent-18/submission-record.md
tests/independent/agent-18/test_agent18_redirect_secret_persistence.py   (PROPOSAL, not wired into any gate)
.gitignore                                                               (ignores the local validation venv)
```

---

# Round 6 (Issue #79) submission record

| Field | Value |
|---|---|
| Report commit SHA | `9c9399c` |
| Report | `docs/coordination/agent-reports/agent-18-round6-http-gate.md` |
| Gate | `docs/coordination/agent-evidence/agent-18/agent18_r6_http_gate.py` |
| Proposed ordinary tests | `tests/independent/agent-18/test_agent18_redirect_secret_persistence.py` (15 nodes) |
| Tested SHAs | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (frozen) and `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` (Agent 6 unfrozen prototype, ancestor-verified) |
| Canonical remediation SHA | **none published → same-SHA verdict NOT RUN** |

## Publication attempts and exact results (Round 6)

| Target | Command | Result |
|---|---|---|
| PR #46 conversation | `gh pr comment 46` | **SUCCESS** — https://github.com/yashmitvats1-hash/Arion/pull/46#issuecomment-7475979983 |
| PR #62 conversation (Agent 6) | `gh pr comment 62` | **SUCCESS** — https://github.com/yashmitvats1-hash/Arion/pull/62#issuecomment-7475982547 (first attempt lost inline code spans to shell backtick substitution; re-posted and patched via `gh api -X PATCH`, so the published text is the intended one) |
| Issue #79 | `gh issue comment 79 -F …` | **FAILED (permission)** — `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` |

## Round 6 results (local, import-attested; not CI)

| Command | Tree | Exit | Result |
|---|---|---|---|
| `python agent18_r6_http_gate.py --expect-source <tree>` | `5c505a4` | 1 | `2 PASS / 9 FAIL`; 7 of 8 sinks dirty |
| same | `3fd5c03` | 1 | `9 PASS / 2 FAIL` (`s10`, `s16`) |
| `pytest tests/independent/agent-18` | `5c505a4` | 1 | `9 failed, 6 passed` |
| same | `3fd5c03` | 1 | `2 failed, 13 passed` |
| `pytest tests/test_round5_http_error_redaction.py tests/test_f08_redirect_policy_boundary.py` | `3fd5c03` | 0 | `21 passed` |
| `pytest tests -k approval` | `3fd5c03` | 0 | `162 passed, 2657 deselected` (not Fresh-03's 171-node set) |
