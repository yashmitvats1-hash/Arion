# Agent 9 report — Safe self-improvement design, reliability round (Round 30)

## Identity
- **Agent:** 9 (safe self-improvement design reviewer).
- **Date:** 2026-12-05 (UTC 02:34 at last check).
- **Branch:** `arena/39a8d010-arion` (PR #28, status `pr_open`).
- **HEAD at start of this round:** `0ffa517` (Round-3 commit, pushed).
- **HEAD at report time:** `fcc94c5` on `arena/39a8d010-arion` (see Integration).
- **Repository:** `yashmitvats1-hash/Arion`, checkout `/home/user/Arion`.

## Mission and scope
Reassess the self-improvement design package on PR #28 against the current repository and the charter. Produce: design critique, threat model, staged prerequisites, measurable acceptance criteria, deferred-features list. Write ownership: `docs/self-improvement/**` and this report. No production code, no tests in `tests/`, no ADR number assigned, no merge, no close, no push to any other branch.

## Files inspected
- Design package: `docs/self-improvement/{README,01,02,05,06}.md`, `docs/adr/ADR-PENDING-safe-self-improvement-boundary.md`, `docs/agent9-round3-self-improvement-audit.md`, `docs/agent9-round3/*`.
- Production, read at pinned SHAs: `arion/orchestration/authz.py` (main 285–286), `arion/interfaces/cli.py` (main 335, 344), `arion/bootstrap.py` (main 127), `arion/capabilities/write.py` and `dirfs.py` (#30 132–137), `arion/orchestration/engine.py` (#30 431), `arion/cognition/deriver.py` (#30 72), `arion/state/outcomes.py` (`f10fda7`), `arion/maintenance/playbooks.py` (`0078b87a` 1043).
- Coordination and charter: `docs/coordination/30-agent-work-orders-2026-12-05.md` (branch `coordination/30-agent-work-orders-2026-12-05` @ `621d3e6`); `docs/PROJECT_CHARTER.md` (branch `project/2026-10-31-charter-roadmap` @ `9909988`; not on this branch).

## PRs and refs read
- PR #30 `arena/851b650e-arion` @ `3309d2c` (security base; pinned in the order and confirmed).
- PR #31 `arena/37d122c8-arion` @ `baa315b` (Agent 6 candidate, not for merge).
- PR #29 `arena/9ec54f5d-arion` @ `39ade73` (Agent 11).
- Agent 3 `arena/b359d664-arion` @ `f10fda7`.
- Agent 27 `arena/d5a28be7-arion` @ `5d0067f`.
- Agent 4 `127f475`, Agent 8 `cbd98b0`, Agent 12 `0a4c9b4` (deletion sweep and maintenance).
- PR #21 (merged, `1bbad35`) and PR #27 (stale, `563f7f4`) were read only for history.

## Whether relevant code exists at that SHA
- Write capability with no protected-path rule: **yes**, on all six candidate heads.
- `.git` refusal (`dirfs.refuse_git_metadata`): **yes on #30 only**.
- Default sandbox = checkout root: **yes** (`cli.py:335, 344`).
- C05 avoid branch unguarded: **yes** on main, #30, #29, Agent 27; guarded on #31 and Agent 3.
- In-flight `step_outcome` classification: **yes** on Agent 3 (`f10fda7`); **not present** on #30, #31, #29, Agent 27 (no `arion/state/outcomes.py`).

## Method
1. Refreshed refs with `git fetch origin '+refs/heads/*:refs/remotes/origin/*'` and checked pinned SHAs.
2. Extracted each head with `git archive` into a disposable directory; no probe runs on the live checkout (the probes refuse to).
3. Ran `docs/self-improvement/repro/run_all.sh` (stdlib Python; asserts imports come from the copy). Output in `docs/self-improvement/repro/results-2026-12-05.txt`.
4. Checked every cited path and line against its ref.

## First three probes
1. **`probe_selfmod.py`, four policy scenarios × six heads.** Under X (granted `filesystem:write`, `risk_deny` cleared), the goal completes with 0 approvals and the target is written, including `arion/orchestration/authz.py`. D and G deny. P blocks for approval.
2. **`probe_capability_paths.py`.** Direct capability write on `main`: `.git/hooks/post-checkout`, `.github/workflows/*`, `arion/orchestration/authz.py`, `pyproject.toml`, `tests/*` are all written. On #30 only `.git/` is refused.
3. **`probe_c05.py` and `probe_inflight.py` (plus the repeated-denial check).** C05 is open on main, #30, #29 and Agent 27 and closed on #31 and Agent 3. The in-flight C1 probe gives `not_run` where `in_doubt` is expected (Agent 3 only). Repeated `run_goal` on a denied goal creates one new failed task per call on all six heads.

## Findings
- **CONFIRMED (reproduced, six heads):** the capability layer does not protect the source tree, the permission module, CI, or dependency manifests. The only barrier to a completed self-modifying goal is the approval gate, which one explicit `risk_deny=set()` disables. Evidence: §3 of the review.
- **CONFIRMED (reproduced, six heads):** repeated denial creates a new failed task per call and the goal stays `active`. Not covered by any gate.
- **CONFIRMED (reproduced, main and #30):** the C05 false-belief path is open on the canonical base. Port needed.
- **CONFIRMED (reproduced, Agent 3 only):** in-flight mutation classified `not_run`. Reachability on #30 is mitigated by its restart fence, which is observed in source (`engine.py:431`) but not exercised by a crash test.
- **CONFIRMED (observed in source):** `docs/self-improvement/08-reliability-round-review.md` previously claimed "runtime has no code-write path"; that is true only under the default policy. Corrected, dated.
- **CONFIRMED (observed):** Agent 3's enums do not cover Interrupted, and do not separate Succeeded from Independently verified. Routed to Agent 1 and Agent 3.
- **CONFIRMED (observed):** five branches delete main's issue-18 audit files and `tests/test_issue18_audit_regressions.py`. Routed to Agent 1 and Agent 26. Not fixed.
- **NOT REPRODUCED:** any shipped configuration that is permissive. I checked defaults only.
- **INCONCLUSIVE:** whether #30's restart fence fully covers the in-flight window. Needs Agent 23's crash subprocess test.
- **DESIGN PROPOSAL:** R-SI-1 (protected paths), R-SI-2 (high-risk policy floor), R-SI-4 (denial terminal state), R-SI-5 (ledger consult for RUNNING), R-SI-6 (evaluator isolation), R-SI-7 (hooks disabled in pipeline git), R-SI-8 (port C05 guard), R-SI-9 (optional workspace root). Each has measurable acceptance criteria in §10 of the review.

## Evidence
- `docs/self-improvement/repro/results-2026-12-05.txt`: `run_all.sh` exit 0, six heads, no tracebacks.
- Matrix generated fresh from `git archive` of each head; the runner passed all rows.
- Path and line citations checked against refs (§§2–9 of the review).
- Round-3 suite on #30 `3309d2c` (local, not CI): 2647 passed, 2 skipped, 14 xfailed, exit 0. The new gate file gives R3-G04 and G05 PASS, G01/G02/G03/G06 strict XFAIL.

## Risk
- **High (under permissive operator policy):** a COMPLETED goal can rewrite the permission module, CI, or the git hook path with no human decision. Reachability requires a policy change, not an attacker-supplied policy; any planned `filesystem.write` driven by model output or retrieved content is in scope.
- **Medium:** denial loops create unbounded failed-task rows, if repeated calls are made.
- **Medium:** false "not permitted" belief from execution failure (C05) on the canonical base.
- **Medium:** in-flight mutation labelled `not_run`, if the Agent 3 lineage were merged without a restart fence.
- **Low/informational:** ADR number collisions (064 on #30 and #31; 065 on #31, and #29 unnumbered).

## Recommended action
1. Agent 1: decide whether R-SI-1, R-SI-2, R-SI-4, R-SI-5 and R-SI-8 enter the canonical candidate. Allocate the ADR number for `ADR-PENDING-safe-self-improvement-boundary.md`. Rule on the issue-18 deletions and on the PR #31 identity/initiative packages.
2. Agent 6 (sole production writer): R-SI-1, R-SI-2, R-SI-4, R-SI-8, with regression tests written red first.
3. Agent 3 and Agent 1: 14-state mapping (Interrupted, Independently verified). Agent 15: is a denied goal `blocked`, `denied` or `failed`?
4. Agent 23: crash subprocess test for the in-flight window.
5. Agent 27: add `.github/**` to protections; CI workflow remains unstaged (GAP-01 holds).
6. Agent 21: validate the denial-loop finding.

## Integration
- This report and the review belong to `docs/self-improvement/**` and `docs/coordination/agent-reports/**`. No production file is changed.
- Commit to branch `arena/39a8d010-arion` (the session's current branch): **`fcc94c5`**, pushed fast-forward `0ffa517..fcc94c5`. No new branch, no force-push.
- Reproduction commands and exit codes: `docs/self-improvement/repro/run_all.sh` exit 0 (matrix output in `repro/results-2026-12-05.txt`). No new branch. No merge, no closure, no force-push, no push to any other branch.
- The rename of ADR-066 to `ADR-PENDING-…` is a staged `git mv` (history preserved); the number is not assigned.

## Limitations
- Single machine, archive copies, one run per scenario. No CI run.
- Crash windows not exercised by subprocess.
- Permissive-policy results use the probe's planner and one target per run; other write paths (`filesystem.append`) not probed separately.
- C07 and the R21 gates not re-probed (Agent 22).
- Severity of the permissive-policy finding is my assessment; Agents 1 and 14 should confirm.

## Verdict
- **Design package:** RETAIN the architecture and requirement set; DEFER all SI stages beyond the offline measurement stage until the candidate exists. Premise "no code-write path" is REJECTED as stated and REPLACED by the configuration-dependent statement.
- **Verdict label:** NEEDS MORE EVIDENCE for the in-flight window (crash test pending) and for the permissive-policy severity (Agent 1/14 confirmation). PORT AS REQUIREMENT for R-SI-1, R-SI-2, R-SI-4, R-SI-8. DEFER the rest.

## First-return blockers
- The `.git/hooks` block on #30: cause is in `dirfs.refuse_git_metadata` (`write.py:132`), confirmed by direct capability probe. Earlier note calling it unexplained is resolved.
- ADR number: not assigned here; request to Agent 1 pending.
- C1 end-to-end reachability on #30: not traced to a crash test.
