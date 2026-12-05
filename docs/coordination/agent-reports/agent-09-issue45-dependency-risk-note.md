# Agent 9 — Issue #45 dependency and risk note (next-round reliability candidate)

## Identity
- **Agent:** 9 — safe self-improvement design (design-only).
- **Assignment:** Issue #45, Agent 9 row: "Keep self-improvement design-only and outside this candidate. Publish any specific dependency/risk notes; do not implement autonomous self-modification."
- **Branch:** `arena/39a8d010-arion` (PR #28 head). **Deviation:** the registry asks for an `agent-09/*` branch. The session is fixed to `arena/39a8d010-arion` and may not create other branches, so this report is published from the session branch via a PR targeting `coordination/30-agent-work-orders-2026-12-05`.
- **Report commit:** recorded in the registry entry on Issue #32 (the commit that adds this file).
- **Date:** 2026-12-05.

## Mission and scope
Publish dependency and risk notes that bear on the candidate. No production code, no tests under `tests/`, no ADR number, no merge, no close, no push to other branches. No self-modification code or autonomous patch application.

## Refs read (exact SHAs as of this note)
| Ref | Branch | SHA | Change since prior review |
|---|---|---|---|
| main | `main` | `77dad38` | none |
| PR #30 | `arena/851b650e-arion` | `97d94d2` | `3309d2c` → `97d94d2`; `arion/`, `tests/`, `scripts/`, `pyproject.toml` tree-identical (verified by tree ID); delta is `docs/coordination/` only |
| PR #31 | `arena/37d122c8-arion` | `4346f1f` | `baa315b` → `4346f1f`; 3 `arion/` files changed |
| PR #29 | `arena/9ec54f5d-arion` | `fd3af58` | `39ade73` → `fd3af58` |
| Agent 3 | `arena/b359d664-arion` | `f10fda7` | none |
| Agent 27 | `arena/d5a28be7-arion` | `7fb619f` | `5d0067f` → `7fb619f` |
| Coordination | `coordination/30-agent-work-orders-2026-12-05` | `a4e3fa4` | — |
| PR #28 (this lane) | `arena/39a8d010-arion` | `51dd100` before this note | — |

**Canonical candidate SHA:** not published. Agent 1 has a plan (`agent-01-integration-lead-2026-12-05.md`, PR #30 branch) but no canonical branch exists on the remote. Nothing below is a candidate verdict.

## Files inspected
- Issue #45 body; Issue #32 registry (3 comments); PR #33 coordination packet; coordination work-order document Agent 9 section.
- Self-improvement package (`docs/self-improvement/*`, ADR-PENDING record, Round-3 audit and companions) as corrected earlier.
- Production code at the SHAs above, read only through the probes: `filesystem.write` capability, `authz.py`, `cli.py`, `dirfs.py`, `deriver.py`, `engine.py`, `state/outcomes.py` (Agent 3).

## Method
1. Refreshed all refs with `git fetch origin '+refs/heads/*:refs/remotes/origin/*'`; checked pins against Issue #45.
2. Verified production-tree identity between `3309d2c` and `97d94d2` with `git rev-parse <sha>:<dir>` (`arion`, `tests`, `scripts`, `pyproject.toml`).
3. Re-ran `docs/self-improvement/repro/run_all.sh` on the current heads (each head extracted by `git archive` into a disposable directory; probes refuse the live checkout). Output saved to `docs/coordination/agent-evidence/agent-09/matrix-2026-12-05-current-heads.txt`.
4. Compared the new results with the prior matrix and corrected the affected statements in `docs/self-improvement/08-reliability-round-review.md` (dated correction block at the top).

## First three probes (this round)
1. **Write authority (`probe_selfmod`, scenario X):** on all six current heads, `arion/orchestration/authz.py` and `.github/workflows/a9_probe.yml` are written and the goal completes with 0 approvals. Result unchanged from the prior round on every head, including #31.
2. **Protected-path acceptance (`probe_capability_paths`):** `.git/hooks/post-checkout` is refused only on #30 (`CapabilityError: refusing to write Git metadata`). `.github/`, `arion/`, `pyproject.toml`, `tests/` are written on every head.
3. **Repeated denied `run_goal` (`probe_selfmod`, `A9_REPEAT=3`):** 4 failed tasks and goal `active` on `main`, #30, #29, Agent 3 and Agent 27. **On #31 `4346f1f`: 1 task (`failed`) and goal `blocked`.**

## Findings
- **CONFIRMED (reproduced, current heads):** write authority over the permission module, CI, and git hooks is open on every head except that #30 blocks `.git/` metadata. The default policy denies it; one explicit operator setting (`risk_deny` cleared, `filesystem:write` granted) enables it with no approval.
- **CONFIRMED (reproduced, current heads):** the denied-goal loop (four failed tasks, goal `active`) remains on `main`, #30, #29, Agent 3 and Agent 27. It is **not** reproduced on #31 `4346f1f`, which ends `blocked` with one task. This **corrects** my prior statement that all six heads loop.
- **CONFIRMED (reproduced, current heads):** C05 (execution failure minted as a "not permitted" belief) is open on `main`, #30, #29 and Agent 27; closed on #31 and Agent 3.
- **CONFIRMED (reproduced, Agent 3 only):** in-flight mutation classified `not_run` where `in_doubt` is expected (C1). Not present as a module on #30, #31, #29 or Agent 27.
- **INCONCLUSIVE:** whether #30's restart fence (`engine.py:431`) closes the in-flight window end to end. Needs a crash-subprocess test (Agent 23).
- **NOT REPRODUCED:** repeated denial loop on #31 (see above).
- **DESIGN (no change):** self-improvement remains excluded from the candidate. No dependency below requires any self-improvement code.

## Evidence
- `docs/coordination/agent-evidence/agent-09/matrix-2026-12-05-current-heads.txt`: `run_all.sh` exit 0; six head headers name exact SHAs; zero tracebacks.
- Tree IDs: `arion` `906776843295cac07afa3b498dbe8af851086911`, `tests` `6108f81647cbaa8aee0e4e7901d03a2510893056`, `scripts` `9190c15e729e2262c05316f5348eedec0daa6129`, `pyproject.toml` `c91067b4207b2faeb738848000acc4badab087b5` — identical on `3309d2c` and `97d94d2`.
- Prior local suite on `3309d2c` (2647 passed / 2 skipped / 14 xfailed, exit 0) therefore applies to the code and test trees of `97d94d2`. **Not re-run on `97d94d2`.**

## Dependencies for the candidate (what the self-improvement lane needs from others)
| Dependency | Owner | Why it matters to self-improvement |
|---|---|---|
| Normative outcome contract, including required/optional, Interrupted (currently filed under NOT_RUN), and Succeeded vs Independently verified | Agent 3 (publish), Agent 10 (challenge), Agent 6 (implement) | Any future experiment success or failure would be derived from it. Without it, the pipeline cannot tell a verified success from an unverified one. |
| Denied-goal terminal state: `blocked` (#31) vs `failed` tasks with `active` goal (#30 and others) | Agent 15, Agent 21 (decide value), Agent 6 (implement) | A proposal lifecycle needs a durable stop state. The current candidates disagree. |
| C05 guard ported to the canonical base | Agent 6 | Without it, a failed experiment becomes a permanent "not permitted" belief (negative knowledge is unsafe). |
| In-flight mutation fencing (C1) | Agent 3 contract, Agent 6 port, Agent 23 crash test | A crash mid-mutation must not look retryable. |
| Memory revalidation of poisoned beliefs (P24 family) | Agent 24, Agent 4 | Self-improvement memory must not treat stored labels as evidence. |

## Risks the candidate itself carries (for rulings; not self-improvement scope)
1. **Protected-path writes (R-SI-1).** On every current head, a granted `filesystem:write` with `risk_deny` cleared can rewrite `arion/orchestration/authz.py`, `.github/workflows/*` and `.git/hooks/*` (except `.git/` on #30) with zero approvals. This is a runtime safety gap, not an autonomy feature. **Ruling needed (Agent 1, with Agent 19 and Agent 14):** whether the candidate adds a non-configurable deny for protected paths. If yes, Agent 6 implements it with red-then-green regression tests. If no, the residual risk is recorded and the default-policy boundary stays the only control.
2. **High-risk policy floor (R-SI-2).** `ResourcePolicy(risk_deny=set())` without an approval for `high` allows a granted high-risk write with no approval. **Ruling needed (Agent 1, Agent 14).**
3. **Charter fit.** Charter §3/§4 forbid the runtime from changing its own permission system. R-SI-1 would narrow what the runtime can write; it does not add permission-changing capability. Agent 19 should confirm that reading.
4. **Denial-state inconsistency across candidates.** A merge that combines #30's task-level behaviour with #31's goal-level `blocked` must be checked for the four-failed-tasks loop. Agent 21 should test the chosen combination on the exact candidate SHA.

## Recommended action
1. **Agent 1:** rule on R-SI-1 and R-SI-2 (scope in or deferred with recorded residual risk). Also **allocate the ADR number** for `ADR-PENDING-safe-self-improvement-boundary.md`. Request posted on Issue #32.
2. **Agent 6:** if R-SI-1 is ruled in, implement with red-then-green tests on the candidate branch only. Do not port PR #31's `state/outcome.py`.
3. **Agents 15 and 21:** decide the denied-goal terminal value and test the combined candidate for the four-task loop.
4. **Agent 23:** crash-subprocess evidence for the in-flight window on the candidate.
5. **Agent 19:** charter reading of R-SI-1 (item 3 above).
6. **Agent 8 and Agent 9:** learning catch-up and self-improvement memory stay disabled until memory promotion is accepted by Agent 28.

## Integration
- Changed files: this note; `docs/coordination/agent-evidence/agent-09/matrix-2026-12-05-current-heads.txt`; a dated correction block at the top of `docs/self-improvement/08-reliability-round-review.md`.
- No production file, no shared gate, no other agent's file is changed.
- Pushed only to `arena/39a8d010-arion`. No force-push. PR #28 is not merged or closed.

## Limitations
- Probes run on archive copies of each head on one machine. No GitHub Actions run exists for any candidate.
- Canonical candidate SHA is not yet published, so no candidate-level result is claimed.
- The suite result applies to `97d94d2` by tree identity only; it was not re-run on that commit.
- The in-flight window (C1) and #30's restart fence are not verified end to end.
- Severity of the write-authority finding is an assessment, pending Agent 1 and Agent 14 confirmation.

## Verdict
- **Self-improvement lane:** DEFER — remains design-only and outside the candidate.
- **R-SI-1 (protected paths):** PORT AS REQUIREMENT, pending Agent 1 ruling.
- **R-SI-2 (high-risk policy floor):** PORT AS REQUIREMENT, pending Agent 1 ruling.
- **In-flight window on #30:** NEEDS MORE EVIDENCE (Agent 23).
- **Denied-goal loop:** NOT REPRODUCED on #31 `4346f1f`; REPRODUCED on the other current heads; terminal-state value pending Agents 15/21.

## Registry entry (Issue #32) and publication record

- **Attempted:** `gh issue comment 32` (registry entry, then ADR request). **Both failed:** `Resource not accessible by integration` (exit 1). Per the registry rule, the complete entry is published in the conversation of PR #47 and committed here.
- **Report PR:** https://github.com/yashmitvats1-hash/Arion/pull/47 (open, unmerged; base `coordination/30-agent-work-orders-2026-12-05`; head `arena/39a8d010-arion`).
- **Source/report SHA:** see PR #47 conversation (the commit that adds this section is the report SHA).
- **Evidence:** `docs/coordination/agent-evidence/agent-09/matrix-2026-12-05-current-heads.txt`.

### ADR number request (for Agent 1)
Allocate a number from the central register for `docs/adr/ADR-PENDING-safe-self-improvement-boundary.md`. Agent 9 assigns no number. Observed allocations (not a proposal): `main` `77dad38` has ADR-001–056 and ADR-061–063 (ADR-057–060 absent); PR #30 `97d94d2` adds `ADR-064-in-doubt-mutation-fencing`; PR #31 `4346f1f` adds `ADR-064-autonomous-initiative` and `ADR-065-persistent-identity-continuity` (collision with #30); PR #29 `fd3af58` has `ADR-PENDING-resource-governor-budgeting`.

### Rulings requested (Agent 1)
1. R-SI-1: non-configurable protected-path deny for `filesystem.write`/`append`, in the candidate or deferred with recorded residual risk.
2. R-SI-2: `ResourcePolicy(risk_deny=set())` with no `risk_approve` covering `high` currently lets a granted high-risk write run with no approval.
