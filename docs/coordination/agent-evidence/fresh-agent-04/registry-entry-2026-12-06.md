# Fresh-04 — registry entry (Issue #64), 2026-12-06

- **Fresh-Agent ID:** Fresh-04 (see report §7.1 — label mapping unconfirmed)
- **Report:** `docs/coordination/agent-reports/fresh-agent-04-onboarding.md`
- **Report commit:** `3f7b60b645889e48448cdc44dad89feca7422577` (contains the report + `source-snapshot-2026-12-06.txt`)
- **Working branch:** `arena/45eee1b0-arion` (base `77dad38ed05e4992a471f86c205a626e96ab81a0`)
- **PR:** targeting `coordination/30-agent-work-orders-2026-12-05` @ `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`, report-only, kept open and unmerged
- **Tested/inspected source SHAs:** `main` `77dad38ed05e4992a471f86c205a626e96ab81a0`; PR #62 head `5c505a413de867d485a53ad8d66da5bd097cb9c2` (candidate lineage base `d03f4b02…` / tip `e0905fdc…`); PR #63 head `15a3dd0f2ea6c25288635bbdee08b47f3f089f09`; PRs #57/#58/#38/#59/#44/#40 heads as recorded in report §1
- **Commands / results:** `git rev-parse HEAD` = `77dad38…` (branch base); `git ls-remote --heads origin` = 54 heads, **no `candidate/reliability-2026-12-05` ref** (Issue #64 §3 re-check confirmed); `gh api actions/workflows` = **0**, `gh api actions/runs` = **0** (no CI exists — nothing here is GitHub Actions evidence). Full transcript: `docs/coordination/agent-evidence/fresh-agent-04/source-snapshot-2026-12-06.txt`
- **Unresolved blockers (project-level, not mine):** candidate ref absent; no CI workflow installable without maintainer action (Agent 27); HOLD / NOT READY maintained (Agent 6/28); the onboarding-specific blocker is only the Fresh-XX ID confirmation (report §7.1)
- **Issue #64 comment status:** BLOCKED — `gh issue comment 64` returned exit code 1 with the exact message `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` (2026-12-06). Per Issue #64 §5 / Issue #32 fallback, the complete registry entry is published in PR #70's conversation and committed here.
