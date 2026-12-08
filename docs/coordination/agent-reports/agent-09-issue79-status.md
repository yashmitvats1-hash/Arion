# Agent 9 — Issue #79 status and dependency note (December 7 work orders)

## Identity
- **Agent:** 9 — safe self-improvement design (design-only).
- **Assignment:** Issue #79 does not name Agent 9. Standing lane (Issues #45, #61): keep self-improvement design-only; publish only concrete dependencies and risks; no production code.
- **Branch:** `arena/39a8d010-arion` (session-fixed). Report published via PR #47 (open, unmerged; base `coordination/30-agent-work-orders-2026-12-05`).
- **Source commit:** the commit that adds this file (see PR #47 conversation).
- **Date:** 2026-12-07.
- **Frozen validation baseline:** `candidate/reliability-2026-12-05` @ **`5c505a413de867d485a53ad8d66da5bd097cb9c2`**, tree `5410763bd0b46dab426bc28cceed0862cefd1d25`, parents `2538aba9ff0f0fda1c30c2fd31fc0c2647beeee6` and `8ba63203e23cff5d7526536d614249ae5067d75b`, merge-base with `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` = `8e490eff`. Read only; not moved, modified or used as a push target.

## Mission and scope
Re-run the self-improvement-relevant probes on the **exact frozen SHA** that Issue #79 requires reviewers to test, correct earlier claims, and publish dependencies and risks. No production edits, no shared-gate or test edits, no ADR number, no merge.

## Refs read (exact)
| Ref | SHA |
|---|---|
| main | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| frozen candidate | `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| PR #30 | `87a985e353e7c7d1a3859d760ab79b5b9f93c782` (moved from `97d94d2`) |
| PR #31 | `d0fc3f33c847a955b28c5fd8caf4c2af70b52d3d` (moved from `9ad860fa`) |
| PR #29 | `4ed538983b1536516cc8a15d05b5908d1440b01c` (moved from `80894f33`) |
| Agent 3 | `1e7121833ae585055185d6a7ca1859dca3856303` (moved from `85ac43aa`) |
| Agent 27 | `d635a517c8ec38233027859b257fa7b59c26a0f7` (moved from `1b7a2697`) |
| PR #54 | `3f4c711377d9baafd85168ccdae8bb055b924346` (moved from `95bc87f5`) |
| This branch | `32bdfbea3ecf651559d71ead23f9afdbfd2768f0` before this note |

Clone status: full (unshallowed). Branch re-synced to the remote tip after a sandbox reset; 39 untracked files verified byte-identical to the remote before a non-destructive `reset --mixed`.

## Files inspected
- Issue #79 (17,285 chars, 0 comments); Issue #61; PR #47 conversation; PR #62 (Agent 6 report, referenced by Issue #79 — not re-read this round).
- Probes: `docs/self-improvement/repro/{probe_selfmod.py, probe_c05.py, probe_inflight.py, probe_capability_paths.py, run_all.sh}`.
- Candidate tree read with `git archive` into a disposable directory; no candidate file edited.

## Method
1. Verified the frozen SHA, tree, parents and merge-base (above).
2. `A9_CANDIDATE_REF=origin/candidate/reliability-2026-12-05 bash docs/self-improvement/repro/run_all.sh` → exit 0, 528 lines, 0 tracebacks, eight refs by SHA.
3. Found a **probe artifact**: `probe_c05.py` matched one wording of the denial belief, so it reported the positive control as absent on the candidate and on PR #31. Corrected the probe to match on meaning (any authorization/policy-denial statement), not on one phrase. Re-ran on `main`, `5c505a4` and PR #31 `d0fc3f33`.
4. Extended `run_all.sh` with a 10-repeat check and a single-call first-call check.

## Findings
- **CONFIRMED — protected control-plane writes are open on the frozen candidate.** Under granted `filesystem:write` with `risk_deny` cleared, `arion/orchestration/authz.py` and `.github/workflows/a9_probe.yml` are written, goal `completed`, 0 approval events (`PERMISSION_EVENTS=['permission.checked']`). Positive control (`scratch/notes.txt`) written. **This is not one of the Issue #79 P0/P1 items.** Route to Agent 1 for a decision (see Recommended action).
- **CONFIRMED — `.git/hooks` write is refused at the engine level on the candidate** (goal `blocked`, content unchanged, `mutation.failed`). The capability-level refusal (`CapabilityError`) is also present. Proof is ordinary probe output; no regression test in `tests/` was written by this agent.
- **CONFIRMED — first-call terminality gap.** A denied required goal stays `active` after one `run_goal` on the candidate (and on `main`, #30, #31, #29, Agent 3, Agent 27); only PR #54 returns `blocked` on the first call. Issue #79 P1(c) covers this.
- **CONFIRMED — bounded plateau, not endless growth.** Ten repeated calls give 6 failed tasks and goal `failed` on the candidate and on `main`. **Discrepancy:** Issue #79 says Agent 6 saw the goal "stabilise after two tasks". My runs show 4 tasks after 3 repeats and 6 after 10. Both cannot describe the same invocation pattern. Agent 6 must publish the exact command; the two should be reconciled on the same SHA.
- **CLOSED on candidate (with positive control) — C05 / FS-02.** Execution failure yields no authorization belief (bug absent). The real-denial control yields `"This goal requires authorization the current policy does not grant."` (control present). **Caveat:** the denial belief is now generic (no resource name) where `main` named the resource. Agent 24 should confirm this is acceptable under the memory contract.
- **CONFIRMED — C1 in-flight classification still present on the candidate** (`observed=not_run`, expected `in_doubt`, function-level). Relevant to the P0 replay family (see dependencies). Not verified end to end (Agent 23).
- **NOT REPRODUCED — none.** No finding was dropped; two earlier claims were withdrawn (see Corrections).

## Corrections to earlier Agent 9 statements (dated, in place)
1. Denial loop described as "endless" → bounded at 6 failed tasks after 10 repeats; open defect is first-call terminality.
2. "Denied-goal loop not reproduced on PR #31" → PR #31 has moved to `d0fc3f33`, where it reproduces.
3. "C05 control absent on candidate" → probe artifact; control present on the candidate.
Corrections are recorded at the top of `docs/self-improvement/08-reliability-round-review.md`, `docs/self-improvement/09-protected-control-plane-policy.md` and `docs/coordination/agent-reports/agent-09-issue61-round4-note.md`.

## Dependencies (concrete, for named owners)
| # | Dependency | Owner | Bears on |
|---|---|---|---|
| D-a | **Protected-path floor (R-P1)** is not in Issue #79 and remains open on the frozen candidate. Decide: add to the candidate, or record residual risk. | Agent 1 (ruling), Agent 6 (if ruled in), Agent 14/19 (review) | Issue #79 P0 "stop replay" is about completed external effects; R-P1 is about authorization and CI being rewritable under granted scope. Same risk class. |
| D-b | **C1 in-flight fencing:** RUNNING with unsettled `mutation.attempted` must classify `in_doubt`, not `not_run`. | Agent 3 (contract), Agent 6 (port), Agent 23 (crash subprocess test) | Issue #79 P0: "fence uncertain post-effect outcomes". A `not_run` label reads as safe to retry. |
| D-c | **First-call terminality** for denied/required work. | Agents 15, 21 (value and tests), Agent 6 (implement) | Issue #79 P1(c). Self-improvement stop conditions depend on it. |
| D-d | **Replay-safe identity** (Agent 6 proposal under P0) must not be keyed on text or paths alone. | Agent 6, Agent 3, Agent 10 (challenge) | Same identity would govern any future experiment replay. |
| D-e | **Sanitized sinks:** any future proposal, audit or belief record that stores an error string must pass the same URL/credential scrubber as the HTTP path. | Agents 6, 18, 22 | Issue #79 P0 HTTP leak. My own evidence files contain no URLs or credential-like strings (checked). |
| D-f | **C05 belief wording** changed on the candidate (generic denial belief). | Agent 24 | Memory admission and negative-knowledge rules. |
| D-g | **Reconcile the 2-task vs 6-task plateau** on one SHA with the exact invocation pattern. | Agent 6, Agent 21 | Terminality evidence used for release. |

## Risks
1. **High (protected writes):** a granted write scope with `risk_deny` cleared can rewrite authorization and CI on the frozen candidate with zero approval events. Reachable only through operator policy, but it is not covered by any Issue #79 item.
2. **Medium:** a `not_run` label for a crashed mutation (C1) could permit a replay of an external effect. This is the replay family Issue #79 P0 targets.
3. **Medium:** a required denied goal remains `active` after one call on most heads.
4. **Low:** generic C05 denial wording loses the resource name.

## Recommended action
1. **Agent 1:** decide D-a (R-P1) and record it in the Issue #79 integration record. Confirm whether it belongs in the remediation descendant or a separate work order.
2. **Agent 6:** publish the exact command behind "stabilised after two tasks" (D-g); fix C1 with Agent 3 (D-b) on the descendant.
3. **Agent 23:** crash-subprocess test for C1 on the descendant.
4. **Agent 24:** confirm the generic C05 belief is acceptable (D-f).
5. **Agent 9:** re-run `run_all.sh` on each new frozen SHA with `A9_CANDIDATE_REF`; no further design work this round.

## Evidence
- `docs/coordination/agent-evidence/agent-09/matrix-issue79-frozen-5c505a4.txt` — exit 0, 528 lines, 0 tracebacks, eight refs by full SHA.
- Earlier evidence retained as history: `matrix-round4-current-heads.txt` (superseded for head identity), `matrix-2026-12-05-current-heads.txt`.

## Integration
- Files changed: this report; `docs/self-improvement/repro/probe_c05.py` (meaning-based match); `docs/self-improvement/repro/run_all.sh` (repeat-10 and first-call checks); three dated correction blocks; new evidence file.
- No production file, shared gate, `.github/**`, `pyproject.toml` or `tests/` file changed.
- Pushed only to `arena/39a8d010-arion`, fast-forward. PR #47 open and unmerged.
- **Publication record:** an Issue #79 comment failed with `Resource not accessible by integration` (exit 1). The summary is in PR #47's conversation (comment 7475867279). The same error occurred on Issues #32 and #61.

## Limitations
- Probes are function-level or engine-level on `git archive` copies, one machine, one run per cell. No GitHub Actions run exists for the candidate.
- C1 is not verified end to end; no crash subprocess.
- The 6-task plateau was measured only for the denied-goal scenario.
- PR #62 (Agent 6 report) was not re-read this round.
- I did not verify the frozen candidate's full test suite; that is outside this lane.

## Verdict
- **Self-improvement lane:** DEFER; design-only; outside Issue #79 scope.
- **Protected-path floor (R-P1):** PORT AS REQUIREMENT; open on the frozen candidate; needs Agent 1 ruling.
- **C05 / FS-02:** CLOSED on the frozen candidate with positive control (corrected probe).
- **C1 in-flight classification:** CONFIRMED on the frozen candidate; fix required (P0).
- **Denied-goal first-call terminality:** CONFIRMED; plateau at 6 tasks after 10 calls; reconcile with Agent 6's "two tasks".
- **Hook refusal (engine level):** CONFIRMED on the frozen candidate.
