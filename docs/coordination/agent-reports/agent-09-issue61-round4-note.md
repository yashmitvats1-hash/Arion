> **DATED CORRECTION — 2026-12-07 (Issue #79).** Two statements in this note are withdrawn: (1) "denied-goal loop not reproduced on PR #31": PR #31 has since moved to `d0fc3f33`, where the loop reproduces; the Round-4 result was for `9ad860fa`. (2) "loop is 4 failed tasks, unbounded": 10 repeats give 6 failed tasks and goal `failed` on the frozen candidate `5c505a4` and on `main`; the open defect is first-call terminality (goal `active` after one call). Current evidence: `docs/coordination/agent-evidence/agent-09/matrix-issue79-frozen-5c505a4.txt`.

# Agent 9 — Issue #61 (Round 4) dependency and risk note

## Identity
- **Agent:** 9 — safe self-improvement design (design-only).
- **Assignment (Issue #61):** "Keep self-improvement design-only; no autonomous code modification. Publish only concrete dependencies/risks."
- **Branch:** `arena/39a8d010-arion` (session-fixed; the registry's `agent-09/*` branch is not created — see Deviations).
- **Report PR:** PR #47 (open, unmerged), base `coordination/30-agent-work-orders-2026-12-05`.
- **Source commit:** the commit that adds this file (recorded in PR #47 and the Integration section).
- **Date:** 2026-12-05.
- **Canonical candidate SHA:** **not published.** No `candidate/reliability-2026-12-05` branch exists on the remote at the time of this note. Nothing below is a candidate verdict.

## Mission and scope
Design-only. Publish concrete dependencies and risks that bear on the Round-4 candidate and on the self-improvement lane. No production code, no shared gate, no ADR number, no merge or close, no push to any other branch, no autonomous self-modification.

## Refs read (exact SHAs)
| Ref | Branch | SHA | Note |
|---|---|---|---|
| main | `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | baseline |
| PR #30 | `arena/851b650e-arion` | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | Issue #61 base proposal |
| PR #31 | `arena/37d122c8-arion` | **`9ad860fa1b02ddf68c517257c70806ffd1d8d8e7`** | **moved** from `4346f1f` (Issue #61 still cites `4346f1f`) |
| PR #29 | `arena/9ec54f5d-arion` | `80894f33184516fda9ac7d4d7215cb406cf3ae14` | **moved** from `fd3af58` |
| Agent 3 | `arena/b359d664-arion` | `85ac43aa51b0c7ebdb06c231f6455580b858a141` | **moved** from `f10fda7` |
| Agent 27 | `arena/d5a28be7-arion` | `1b7a2697eda055dc24865f903f55919f1e662afc` | **moved** from `7fb619f` |
| PR #54 | `arena/493ae8e6-arion` (→ main) | `95bc87f5306503b8d23c8308b84f242378b72202` | added to matrix this round |
| Coordination | `coordination/30-agent-work-orders-2026-12-05` | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` | |
| This branch | `arena/39a8d010-arion` | `13f61a2e34dc931a987b8485bbdd25fe6fa2af0a` before this note | |

## Files inspected
- Issue #61 body (17,722 chars, 0 comments); Issue #45 and #32 history; PR #47 conversation (3 owner comments; the 07:16 comment asks for exact reproducible gates on protected files and approval events under granted write scope plus a policy that protects control-plane code and CI/test gates while keeping supervised developer workflows possible).
- `main` layout: `arion/` contains `bootstrap.py`, `capabilities/` (append, filesystem, git, http, observations, registry, search, write), `cognition/`, `interfaces/` (`cli.py`, `approval_api.py`), `memory/`, `observability/events.py`, `orchestration/` (`authz.py`, `engine.py`), `state/` (`approvals.py`, `models.py`, `store.py`). No `arion/verification/`, `.github/`, `docs/ci/`, `setup.cfg`, or lock files on `main`. `dirfs.py` and `redirects.py` exist only on PR #30.

## Method
1. Re-synced this branch to the remote tip (`reset --mixed`, non-destructive) after a sandbox reset. All 36 untracked files were verified byte-identical to the remote before reset.
2. Extended `docs/self-improvement/repro/run_all.sh`: added PR #54 as a head; optional `A9_CANDIDATE_REF` to append the candidate under test; printed `PERMISSION_EVENTS` and `MUTATION_EVENTS` for each self-modification scenario.
3. Ran the full matrix on the current heads: `bash docs/self-improvement/repro/run_all.sh` → exit 0, 421 lines, 0 tracebacks, 7 headed refs.
4. Parsed the output per head (goal status, approval count, target written, event kinds, denial loop).
5. Verified each path named in the policy design against `main`.

## First three probes (this round)
1. **Scenario X engine path, 3 protected targets, 7 heads:** `.github/workflows/a9_probe.yml` and `arion/orchestration/authz.py` are written on all seven heads with goal `completed`. `.git/hooks/post-checkout` is written on five heads and not written on #30 and #54 (goal `blocked`).
2. **Event kinds under X:** only `permission.checked` on every head; `mutation.succeeded` present. **No approval event and no `permission.denied` is emitted for any protected write.** This is the direct answer to the owner's question.
3. **Denied-goal repetition (3 extra `run_goal` calls):** 4 failed tasks, goal `active` on `main`, #30, #29, Agent 3, Agent 27 and #54. 1 task, goal `blocked` on #31 `9ad860fa`. Scenario P (`risk_approve={"high"}`): blocked, 1 approval requested, target unwritten, on all seven heads.

## Findings
- **CONFIRMED (reproduced, 7 heads):** a granted `filesystem:write` with `risk_deny` cleared writes protected control-plane files with zero approval events. Engine path, 3 targets; capability path, 5 targets (0 refused on `main`).
- **CONFIRMED (reproduced):** `.git/**` writes are refused only on PR #30 and PR #54 (`dirfs.refuse_git_metadata`, `CapabilityError`).
- **CONFIRMED (reproduced, 6 heads):** denied-goal loop (4 failed tasks, `active`) on `main`, #30, #29, Agent 3, Agent 27 and #54. **Not reproduced on #31 `9ad860fa`** (`blocked`, 1 task).
- **CONFIRMED (reproduced, 4 heads):** C05 false belief open on `main`, #30, #29, Agent 27; closed on #31, Agent 3, #54.
- **CONFIRMED (reproduced):** P pairing holds on all seven heads.
- **DESIGN PROPOSAL:** protected-path policy with a frozen list, a path-level floor, and supervised developer workflow outside the runtime. See `docs/self-improvement/09-protected-control-plane-policy.md`.
- **NOT REPRODUCED:** nothing new on the denial loop beyond the #31 difference above.

## Dependencies (concrete; each named to an owner)
| # | Dependency | Owner | Why it bears on self-improvement |
|---|---|---|---|
| D1 | **F07b resource-bound approval:** approval fingerprint must include the ordered complete resource-role set; retargeting A→B rejected, including optional steps | Agent 19 (test), Agent 14 (lifecycle), Agent 1 (legacy rule) | My human-approval design (`docs/self-improvement/06-rollback-approval-policy.md`) binds proposal, patch, baseline and evaluation hashes, **not resource roles**. Any future approval gate must add the role set. |
| D2 | **Protected-path floor (R-P1…R-P4)** | Agent 1 (ruling), Agent 6 (implement if ruled in), Agent 14/19 (review), Agent 29 (gate integrity) | Without it, the runtime's own authorization, CI, tests and hooks are writable under a granted scope with zero approval events. |
| D3 | **Denied-goal terminal value and first-call terminality** | Agents 15, 21 (decide and test); Agent 6 (implement) | The pipeline needs a durable stop state. Current candidates disagree (#31 `blocked`; others `active` with repeated failed tasks). |
| D4 | **C05 guard ported to the candidate** | Agent 6 | A failed experiment must not become a permanent "not permitted" belief. |
| D5 | **HTTP verification fail-closed rules (Agent 22):** `http_status_ok` bounded 2xx, reject bool-as-int, reject error-shaped observations, non-empty `schema_keys.keys` | Agent 22 (validate), Agent 6 (port) | Any future experiment success derived from HTTP status must use these rules. |
| D6 | **Retry UNKNOWN default (Agent 11 compatibility note):** undeclared `retry_safe`, `idempotent`, `side_effects` or reversibility is UNKNOWN; no replay after a crash | Agent 3 (contract), Agent 6 (port), Agent 23 (crash test) | Pipeline retries and rollback must follow the same default. |
| D7 | **In-flight mutation fencing (C1):** `step_outcome` must consult the ledger for RUNNING steps | Agent 3 (contract), Agent 6 (port), Agent 23 (test) | A crash mid-mutation must not look retryable. Still reproduced only on Agent 3's branch. |
| D8 | **Memory truth:** poisoned beliefs quarantined at write, read and strategy-selection boundaries | Agents 4, 24 | Self-improvement must not treat stored labels as evidence. |
| D9 | **Head pinning:** the candidate's design-review inputs must cite exact SHAs; PR #31 moved from `4346f1f` to `9ad860fa`; PR #29, Agent 3 and Agent 27 also moved since the Issue #45 snapshot | Agent 26 (matrix), Agent 2 (traceability) | Stale SHAs in Issue #61 would cause validators to test different snapshots. |

## Risks
1. **High (under permissive operator policy):** a granted write with `risk_deny` cleared lets a goal rewrite the permission module, CI, tests and hooks with no approval event. Reachability requires an operator policy change, not an attacker-supplied policy. Violates Issue #61 rule 2 ("no permission escalation or unrestricted tools") as a configurable outcome, not a feature.
2. **Medium:** denial loop (4 failed tasks, `active`) on six of seven heads.
3. **Medium:** C05 false belief on four heads, including `main`.
4. **Medium:** the default-policy boundary is the only control if R-P1 is deferred. Residual risk must be recorded by Agent 1.
5. **Low:** ADR collisions (064 on #30 and #31; 065 on #31; #29 unnumbered) remain until Agent 1 allocates.

## Recommended action
1. **Agent 1:** rule on R-P1/R-P2 (candidate scope) and the protected-set form; allocate the ADR number for `ADR-PENDING-safe-self-improvement-boundary.md`.
2. **Agent 19:** confirm the R-P1 reading against rule 2 and the charter; own D1 (F07b) for the self-improvement approval design.
3. **Agent 14:** review R-P2 (denial correlation) and add the protected-write case to the seven denial vectors.
4. **Agent 6:** if R-P1 is ruled in, implement with red-then-green tests on the candidate branch only.
5. **Agent 27:** `.github/**` and `docs/ci/**` in the protected set; CI workflow not in the runtime.
6. **Agents 15 and 21:** decide and test the denied-goal terminal value.
7. **Agent 26:** pin exact SHAs for all design-review inputs.

## Integration
- Changed files (this round): this note; `docs/self-improvement/09-protected-control-plane-policy.md` (new, design); `docs/self-improvement/repro/run_all.sh` (added PR #54 head, optional candidate ref, event output); `docs/coordination/agent-evidence/agent-09/matrix-round4-current-heads.txt` (new). The earlier matrix `matrix-2026-12-05-current-heads.txt` is retained as history.
- No production file, no shared gate, no other agent's file changed. No ADR number assigned.
- Pushed only to `arena/39a8d010-arion` (fast-forward). PR #47 updated; not merged.

## Limitations
- No canonical candidate exists, so none of these results is a candidate-level result. Re-run `A9_CANDIDATE_REF=<sha> bash docs/self-improvement/repro/run_all.sh` once Agent 6 publishes it.
- Probes run on `git archive` copies on one machine. No GitHub Actions run exists for any candidate.
- The denial-loop and C05 results are per-head observations; their status on the candidate is unknown.
- Severity of the protected-write finding is my assessment; Agents 1, 14 and 19 should confirm.
- Engine-path results cover 3 targets; the capability-level refusals cover 5.

## Verdict
- **Self-improvement lane:** DEFER. Design-only; outside the candidate.
- **R-P1 / R-P2 (protected-path floor and denial correlation):** PORT AS REQUIREMENT, pending Agent 1 ruling.
- **R-P5 (supervised developer mode in runtime):** DEFER.
- **D1 (F07b), D3 (denial terminal value), D5 (HTTP fail-closed), D6 (retry UNKNOWN):** PORT AS REQUIREMENT for any future self-improvement gate.
- **Denied-goal loop on #31:** NOT REPRODUCED; on other heads: REPRODUCED.

## Deviations
- **Branch:** the registry asks for `agent-09/*`. The session is fixed to `arena/39a8d010-arion` and forbids creating other branches. The report is published from the session branch via PR #47.
- **Issue comments:** comments on Issue #32 failed with `Resource not accessible by integration` (exit 1, twice). A comment on Issue #61 failed with the same error (exit 1). This round's summary is posted in PR #47's conversation (comment 7436171828).
