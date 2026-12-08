# Agent 17 evidence — Issue #45 round (2026-12-05)

Read-only research probes supporting
`docs/coordination/agent-reports/agent-17-m9b3-reliability-dependency-note.md`.
No production code. Each probe records `arion_imported_from` for provenance.

| file | what it establishes |
|---|---|
| `probe_role_coverage.py` | how many declared resource roles each reliability primitive covers |
| `role-coverage-main.json` | main `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| `role-coverage-pr30.json` | PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` |
| `role-coverage-pr31.json` | PR #31 `4346f1fa5223dbbed5c26e135fb01a17b38148c4` |
| `ref-and-tree-ids.txt` | live SHAs, tree-ID identity check, CI absence |
| `pr30-memory-gates.txt` | R21-C05 / R21-C11 strict xfails at the current PR #30 head |

Reproduce (from a tree root, with the repo venv):

```bash
PYTHONPATH=<tree> <venv>/bin/python probe_role_coverage.py
```

Prior-round evidence is preserved unchanged at
`docs/coordination/agent-reports/agent-17-evidence/`.

## Round 4 (Issue #61) additions

| file | what it establishes |
|---|---|
| `probe_f07b_architecture.py` | whether PR #30's F07 satisfies the stronger F07b requirement |
| `f07b-architecture-pr30.json` | PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` |
| `f07b-architecture-pr31.json` | PR #31 `0464924eb1425f5621c9afae4c63a1375aec3abe` |
| `role-coverage-round4-pr30.json` | prerequisite re-measure at PR #30 |
| `role-coverage-round4-pr31.json` | prerequisite re-measure at PR #31 (trees now identical) |
| `round4-refs-and-trees.txt` | live SHAs, candidate absence, PR31 realignment, malformed citation |
| `round4-pr30-memory-gates.txt` | R21-C05 / R21-C11 still open (12 passed, 5 xfailed) |

Result: `f07_alone_satisfies_f07b = false` — retarget rejection and legacy
fail-closed are met; operator role display and optional-step coverage are not.

## Round 5 (Issue #78) scope check

| file | what it establishes |
|---|---|
| `round5-scope-check-2026-12-06.txt` | frozen candidate/static review evidence, no test execution |
| `probe_round5_scope.py` | reproducible read-only Git-blob inventory and AST scope scan |
| `round5-scope-probe.json` | probe output pinned to main `77dad38…` and candidate `5c505a…` |
| `round5-issue78-registry-entry.md` | Issue #32 fallback registry record; complete response URL and exact known 403 |
| `docs/coordination/agent-reports/agent-17-round5-scope-check-issue78.md` | brief scope report: no expansion detected in checked surfaces; overall scope verdict INCONCLUSIVE |

The frozen candidate remains a validation baseline, not a release approval. No production
code or candidate ref was changed; CI and behavioral gates were NOT RUN by this scope review.

## Issue #79 (2026-12-07) intake

| file | what it establishes |
|---|---|
| `issue79-intake-2026-12-07.txt` | refreshed frozen refs, PR #62/#63 state, latest coordination blocker, no tests |
| `issue79-registry-entry.md` | Issue #32 fallback with response URL and exact known 403 |
| `docs/coordination/agent-reports/agent-17-issue79-intake-2026-12-07.md` | Agent 17 has no Issue #79 lane; remains report-only pending explicit assignment |
