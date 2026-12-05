# Agent 1 — Integration lead: canonical branch plan, conflict and ADR register, port sequence

## Identity

| Field | Value |
| --- | --- |
| Agent | Agent 1 — integration lead and canonical decision owner (Arena agent session) |
| Date / time | 2026-12-05, 02:23–02:50 UTC (live fetch 02:23:25Z) |
| Branch | `arena/851b650e-arion` (PR #30) |
| HEAD inspected | `3309d2cc4eb3da5e045891b411a125542179762c` |
| Branch base | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`; `origin/main` = `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| Environment | Linux, git 2.39.5, Python 3.11.2, pytest 9.2.0 in a pytest-only virtualenv (`arion` **not** installed); `gh` App token (read PRs/issues, comment; no `workflows` permission) |
| Evidence | `docs/coordination/agent-reports/evidence/agent-01-*` (this directory) |

This report is the Agent 1 deliverable for the 30-agent reliability operation
(`docs/coordination/30-agent-work-orders-2026-12-05.md` at `621d3e6`). It is coordinator
integration documentation only. No production file, gate module or audit harness was edited.
Nothing was merged, closed, force-pushed or released.

## Mission and scope

Inspect current main, PRs #30 and #31, Agent 3's contract branch, Agent 6's recovery branch,
PR #29, PR #28 and Agent 27's CI branch; refresh every SHA; define the canonical branch topology
and the exact integration order; prepare the canonical branch plan based on PR #30 rebased onto
current main while preserving main's versions of the three issue-18 audit assets; specify how
Agent 3's `outcomes.py` / `promotion.py` semantics combine with Agent 6's durable dispatch record,
`step.recovered` event and legacy revalidation without importing competing outcome classifiers;
keep identity, initiative, resource, maintenance, collaboration and self-improvement packages out
of the candidate; allocate ADR numbers centrally; publish an ordered change plan with dependencies,
rollback points, exact acceptance tests and owners; coordinate with Agent 26 and Agent 6.

## Files inspected

**Pinned snapshot and live metadata**

- `docs/coordination/30-agent-work-orders-2026-12-05.md` at `621d3e6` — all 378 lines, including
  the Agent 1, 3, 6, 26, 27, 28, 29, 30 prompts and the 15 acceptance conditions.
- `gh pr list` (7 open PRs) and `gh issue list` (8 open issues, titles only); `gh run list` (none).
- Every remote head: `git for-each-ref refs/remotes/origin` (34 heads + `pr16…pr31`).

**Code and tests read at the exact SHA named**

| SHA | What was read |
| --- | --- |
| `3309d2c` (PR #30) | `arion/capabilities/registry.py` (`ActionSpec`, `validate_action_declaration`, `is_mutating`, `resolve_verification_policy`), `arion/orchestration/engine.py` (`_verify`, `_execute_with_retries`, `_fence_task_on_open_recovery`, `_record_recovery_required`, `work_skipped` blocking), `arion/memory/guidance.py` and `arion/memory/lifecycle.py` (the `30f0dee` memory fix), `arion/intelligence/plan_schema.py` (`validate_verification_spec`), the three gate modules `tests/test_round21_outcome_truth.py`, `tests/test_round22_false_success_loop.py`, `tests/test_round3_coordination_gates.py` (registries, meta-tests, C06/C07/C11/C12, G01–G06), `tests/test_issue18_audit_regressions.py`, `scripts/audit_issue18_controls.py`, `scripts/audit_issue18_repro.py` |
| `77dad38` (main) | the three issue-18 assets, `docs/adr/` (63 files, ADR-001…ADR-063) |
| `f10fda7` (Agent 3) | `arion/state/outcomes.py` (416 lines, complete), `arion/memory/promotion.py` (507 lines, complete), `arion/state/models.py` (`StepOutcome`, `Achievement`, `PlanStep.required`, `PlanStep.outcome`), `arion/memory/lifecycle.py` (`episode_outcome_for`, `build_episode_from_task`), `arion/orchestration/engine.py` (verification classification, task finalization, episode recording), `arion/capabilities/{registry,write,append}.py`, `arion/observability/events.py`, `arion/cognition/{goals,state}.py` |
| `baa315b` (PR #31) | `arion/orchestration/engine.py` round-3 hunks (`_recover_interrupted_steps`, durable dispatch record), `arion/memory/guidance.py` (`has_positive_success_evidence`), `arion/observability/events.py` (`step.recovered`), `arion/state/outcome.py` (`is_in_doubt`, denial markers), `docs/agent6-round3-implementation-report.md`, `tests/test_r22_c08_interrupted_steps.py`, `tests/test_memory_legacy_revalidation.py` |
| `5d0067f` (Agent 27) | `docs/ci/ci.yml`, `docs/agent27-round3-ci-audit.md` (headings), changed-file list |
| `0ffa517`, `39ade73`, `0a4c9b4` | ADR headers and numbering notes; changed-file lists |
| Round 3 (this branch) | `docs/agent_reports/ARION_ROUND_3_{INTEGRATION_PLAN,MASTER_STATUS,BLOCKERS,BRANCH_OWNERSHIP,SUBMISSION_VERDICTS}.md`, `docs/agent_reports/evidence/round3-pr30-tests-on-candidates.txt` |

## Method

1. `git fetch origin --prune` + `'+refs/heads/*:refs/remotes/origin/*'` + `refs/pull/{16,21,25,27,28,29,30,31}/head`.
2. `git rev-parse --is-shallow-repository` → **true**; `git fetch --unshallow origin` (a shallow clone makes
   `git merge-base` and `git merge-tree` fail with *refusing to merge unrelated histories*).
3. Branch DAG: `git merge-base`, `git rev-list --left-right --count`, `git diff --name-only` per head
   (`evidence/agent-01-generate-dag.py` → `agent-01-branch-dag-2026-12-05.txt`).
4. Conflict matrix: `git merge-tree --write-tree --name-only` for all 153 pairs of 18 heads, plus the
   set of paths changed on both sides (`agent-01-conflict-matrix-2026-12-05.txt`).
5. Rebase dry run in a **throwaway shared clone** under `/tmp`, detached HEAD, no branch created
   (`agent-01-rebase-simulation-2026-12-05.txt`).
6. Audit-asset delta: `git diff 77dad38 3309d2c -- <3 files>` and per-commit `--numstat`
   (`agent-01-audit-asset-deltas-2026-12-05.diff`).
7. Gate diagnostics: `git archive` trees for `f10fda7` and `3309d2c`; PR #30's three gate modules copied
   into the a3 tree; `python -m pytest -q --runxfail -ra` in a pytest-only venv
   (`agent-01-a3r3-gate-diagnostics-2026-12-05.txt`, control `agent-01-pr30-gate-control-2026-12-05.txt`).
8. False-green reproduction with a positive control (`agent-01-f10-false-green-repro-2026-12-05.txt`).
9. ADR audit: `git ls-tree -r docs/adr`, per-head `git diff --name-status 77dad38..<head> -- docs/adr`,
   `git grep -o 'ADR-0(6[4-9]|70)…\.md'` across every head.

## Findings

### F-01 — CONFIRMED: PR #30 rebased onto main is conflict-free and tree-identical

`git rebase --onto 77dad38 8e490ef 3309d2c` (merge backend) completes with **no conflict and no manual
resolution**. Commit `d812726` (the issue-18 import) is dropped as *patch contents already upstream*;
47 commits are replayed; the resulting tree is `8ceab15f01fc39c1e3184af5830d14c446735d48`, **identical**
to `tree(3309d2c)`; `arion/` is `906776843295cac07afa3b498dbe8af851086911` on both.

The three "conflicting audit assets" are a property of a **merge** (`git merge-tree 77dad38 3309d2c`
reports three add/add conflicts because both sides added the files relative to `8e490ef`). The import
commit's content is byte-identical to PR #21's for all seven issue-18 files, so after the rebase every
later hunk applies as an ordinary modification of **main's canonical version**. No delta has to be
re-applied by hand.

*Evidence:* `agent-01-rebase-simulation-2026-12-05.txt`.

### F-02 — CONFIRMED: the audit-asset deltas are twelve post-fix tolerance hunks in three files

`git diff 77dad38 3309d2c` on the three assets is +8/−0, +48/−23 and +34/−6:

| File | Delta | Commits | Why it exists |
| --- | --- | --- | --- |
| `scripts/audit_issue18_controls.py` | +8 | `52c14a2` (F12) | adds the `tool_output_non_finite` hostile control and registers it |
| `scripts/audit_issue18_repro.py` | +48/−23 | `eb00517` (F07), `e598888` (F08), `81ffe06` (F11), `52c14a2` (F12) | after each fix the probe must tolerate "no result / no file / registration refused" instead of raising |
| `tests/test_issue18_audit_regressions.py` | +34/−6 | `3122728`, `c1d2365`, `0bcad88`, `44e271a`…`52c14a2`, `8e4fb5e` | splits `DEFECT_GATES` into `FIXED_GATES` (ordinary tests) and `UNFIXED_GATES` (strict xfail, now empty) |

All are test-harness changes required by the twelve ordinary `FIXED_GATES`; none touches production.
The rebase applies them automatically. The only hand edit these assets still need is F-03.

*Evidence:* `agent-01-audit-asset-deltas-2026-12-05.diff`.

### F-03 — CONFIRMED: main's `crash_append_duplicate` probe has a false green; reproduced with a control

`scripts/audit_issue18_repro.py::crash_append_duplicate` decides "the crash did not happen" from
`child.returncode != 86 or not crash-signal.txt`. A child that dies **before** the crash marker — here
`ModuleNotFoundError: No module named 'arion'`, because the child is a fresh interpreter whose
`sys.path[0]` is `scripts/` — yields `{"reproduced": false, "child_returncode": 1}`, so
`test_issue18_fixed_invariant[F10-crash-append]` **passes for the wrong reason**. Control with
`PYTHONPATH` set: `child_returncode: 86`, `after_crash: "BASEA"`, `after_restart: "BASEA"`,
`append_attempts_total: 1`, `recovery_records: 1` — the real path, and the fix holds.

This is main's canonical asset (identical blob on `77dad38` and `3309d2c`). Agent 6's branch carries an
11-line fix (explicit `PYTHONPATH` for the child). It is a proof-of-execution fix for acceptance
condition 11 and belongs on the candidate. It does **not** affect Round-3 numbers: the full-suite run used
an editable install and the cross-tree runs set `PYTHONPATH=<tree>`.

*Evidence:* `agent-01-f10-false-green-repro-2026-12-05.txt`, `agent-01-probe-f10-crash-append.py`.

### F-04 — CONFIRMED: the semantic reference holds 10 of 13 gate ids and regresses 10 ordinary tests

Fresh run of PR #30's three gate modules on `f10fda7` (`--runxfail`): **14 failed, 49 passed**.

| Class | Tests | Cause |
| --- | --- | --- |
| Strict-xfail instances still open | `c07_structural_verification…` ×3, `c11_poisoned_belief…` | see F-05, F-06 |
| Ordinary tests broken by the reference | `c01_all_required_steps_skipped_memory_on/off`, `c02_some_required_steps_skipped_blocks[True/False]`, `c05_failure_then_replanning_skips_and_blocks[True]`, `c15_multi_cycle_failure_skip_never_completes[True]`, `c14_restart_after_a_skip_stays_blocked`, `test_g04_…` | goal stays `active` (`reason='replan_task_failed'`) instead of a durable non-success state |
| Ordinary tests broken by the reference | `c06_http_500_valid_body_proposer_policy_is_overridden[True/False]` | the old registry honours the plan's `non_empty` over the capability's semantic `http_status_ok` default |

Control: the same modules on `3309d2c` fail exactly the 14 strict-xfail instances and nothing else.

*Evidence:* `agent-01-a3r3-gate-diagnostics-2026-12-05.txt`, `agent-01-pr30-gate-control-2026-12-05.txt`.

### F-05 — CONFIRMED: R21-C07 needs two rules that neither reference contains

The three R21-C07 tests use `ErrorShaped` (a **non-http** capability returning
`{"error": "upstream: not found", "status": 404}`, `side_effects="read_only"`) under `non_empty`, or
`schema_keys` with **no keys**. On `f10fda7` the goal completes in all three because
`upstream_error()` is restricted to `step.capability == "http.get"` and an empty `keys` list passes
(`missing == []`). Required rules:

1. an integer `status` outside 200–299 in the observation overrides a structural pass for **any**
   capability (generalise `upstream_error`);
2. `schema_keys` with a missing or empty `keys` list verifies nothing → fail closed (the plan schema
   `validate_verification_spec` currently accepts `keys: []`).

Blast radius inside the PR #30 suite: only two probe capabilities return a `status` key
(`FakeHttp`, `ErrorShaped`); production results carry `status` only for `http.get`.

### F-06 — CONFIRMED: R21-C11-poisoned needs the promotion guard at the belief write and read boundary

`guard_beliefs` runs only at derivation. A belief persisted directly through
`engine.cognition.persist_belief(...)` stays active in `cognition.snapshot()` and can select the
`capability_verified` strategy (reproduced on `f10fda7`). The guard must also run on **write**
(`persist_belief`) and on **read** (snapshot / strategy selection), quarantining rather than deleting.

### F-07 — CONFIRMED: both references trust a stored label that a poisoned episode can carry

- Agent 3's `episode_achievement()` returns a stored `episode.achievement` verbatim.
- Agent 6's `has_positive_success_evidence()` returns `True` for any episode with
  `verification["outcome"]` or `verification["skipped_required"]`.

A poisoned or ambiguous episode carrying a canonical-looking label therefore yields positive guidance
(acceptance condition 7). The canonical rule re-derives achievement from the episode's own plan rows
for **every** episode; a stored label is corroborating evidence only (rule C-13). Agent 6's test
`test_canonical_episode_is_still_trusted_after_recording_gate` encodes the opposite requirement and
must not be ported as written.

### F-08 — CONFIRMED: two text-derived classifiers must not be ported

`arion/state/outcome.py` on `baa315b` infers `DENIED` and `IN_DOUBT` from marker substrings of the
error text (`_DENY_MARKERS`, `IN_DOUBT_MARKERS`, `is_in_doubt(error)`), and
`_recover_interrupted_steps` uses `is_in_doubt(st.error)` to decide terminality. In the candidate
`DENIED` comes only from a step-correlated denial event and `IN_DOUBT` only from the persisted
`PlanStep.outcome` / ledger / recovery record (rules C-6, C-7).

### F-09 — CONFIRMED: "undeclared" is indistinguishable from "declared safe" in `ActionSpec`

`ActionSpec` defaults are `side_effects="read_only"`, `reversible=True`, `idempotent=True`,
`retry_safe=True` on main, PR #30 and Agent 3's branch. PR #30's F11 validator refuses values outside
the closed taxonomy but cannot see an omission. This is the root cause of the R3-G06 replay on
`baa315b`: the gate's probe declares `side_effects="read_only"` and omits the two booleans.
Decision D-12.

### F-10 — CONFIRMED: PR #30's F04 is not an "`ok is False`" rule

No `ok` flag exists anywhere in `arion/` at `3309d2c` (`git grep -E 'get\("ok"\)|"ok" is False|ok is False'`
returns nothing). PR #30's F04 is the `http_status_ok` policy (min/max args) plus
`resolve_verification_policy`'s rule that a semantic registry default outranks the proposer
(`authority="registry"`, a `verification_normalized` guidance entry). Round-3 rule 2 and §2.4.1 are
wrong; see Appendix G.

### F-11 — CONFIRMED: conflict register recomputed; Agent 6's shared-file count is low

`3309d2c × baa315b`: 11 conflicts (6 production: `cognition/deriver.py`, `cognition/progress.py`,
`memory/guidance.py`, `memory/lifecycle.py`, `memory/reflector.py`, `orchestration/engine.py`; 3 audit
assets; `tests/test_replanning.py`, `tests/test_step_skipped.py`) and 19 shared paths, of which 8
auto-merge — including three production files that are semantic-conflict candidates:
`capabilities/http.py`, `observability/events.py`, `state/models.py`. Nine production files are shared
in total, not eight. All other Round-3 pairs reproduce exactly (`3309d2c × f10fda7` 12,
`3309d2c × 1b1f691` 12, `f10fda7 × 1b1f691` 14, `baa315b × 1b1f691` 10, `baa315b × f10fda7` 9,
`77dad38 × 3309d2c` 3, `77dad38 × baa315b` 2, `baa315b × 39ade73` 3, `3309d2c × 39ade73` 1,
`baa315b × cbd98b0` 2). New: `3309d2c × cbd98b0` has 0 textual conflicts but auto-merges
`observability/events.py` and `state/store.py` (future hazard for Agent 8's package).

*Evidence:* `agent-01-conflict-matrix-2026-12-05.txt`.

### F-12 — CONFIRMED: ADR register; stale file-name references on six branches

Main ends at ADR-063. 064 is claimed by PR #30 (`ADR-064-in-doubt-mutation-fencing.md`, Approved and
implemented) and by PR #31 (`ADR-064-autonomous-initiative.md`); 065 by PR #31
(`ADR-065-persistent-identity-continuity.md`); 066 by PR #28; PR #29 is `ADR-PENDING-…`; Agent 12 is
`DRAFT-…`. The names `ADR-064-resource-governor-budgeting.md` and
`ADR-064-safe-self-improvement-boundary.md` are referenced on `baa315b` (2), `0ffa517` (4),
`f10fda7` (4), `1b1f691` (4), `fcaae32` (9) and `0a4c9b4` (1) although **no such files exist**.
Allocation and the exact edits are in Appendix C.

### F-13 — CONFIRMED: environment — the sandbox was re-provisioned and was shallow

The working copy arrived as a fresh shallow clone with the local branch pointer at the base
`8e490ef` and the Round-3 tree present only as uncommitted changes (37 modified, 46 untracked). Every
on-disk file was verified byte-identical to `3309d2c` (no extra file, no missing file), and the pointer
was fast-forwarded with `git reset --mixed 3309d2c` (working tree untouched). **Every agent should run
`git rev-parse HEAD`, `git status --porcelain` and `git rev-parse --is-shallow-repository` before
trusting local state.** Also note `git diff <commit>` reports files that exist in the commit but are
untracked in the index as deletions; compare with `git hash-object` instead.

### F-14 — CONFIRMED: no CI exists and the App token cannot create a workflow

`gh run list` is empty; `.github/workflows/` is absent on every head; Agent 27's report documents the
push blocker for `.github/workflows/ci.yml`. Acceptance condition 13 therefore needs one maintainer
action (Appendix E, step 9).

### F-15 — CONFIRMED: Agent 19's branch moved

`arena/10181e62-arion` advanced `3b7fb57 → fcaae32` (17 files: `docs/research/agent-19/round-3/**` and
`tests/test_consciousness_claim_hygiene.py`). It is based on main and conflicts with nothing except
the three audit assets through PR #30. It is outside the reliability candidate.

### F-16 — INCONCLUSIVE: blast radius of tri-state execution-semantics declarations (D-12)

Not measured. Changing `retry_safe` / `idempotent` / `side_effects` defaults from permissive values to
"undeclared" will change behaviour for any fixture that relied on them (no automatic retry; an
undeclared `side_effects` is contained as a mutation and then needs an effect policy). All eight
production `ActionSpec`s and every probe in the three gate modules declare `side_effects` explicitly;
test fixtures elsewhere were not enumerated. Agent 6 must measure before choosing option A or B.

### F-17 — DESIGN PROPOSAL: the combination rules (D-10) and the ordered plan (Appendix E)

### F-18 — NOT REPRODUCED: nothing in this report relies on another agent's conclusion that I did not re-check

Agent 6's false-green finding was re-reproduced (F-03); Agent 6's shared-file count was re-counted
(F-11); Agent 3's gate results were re-run (F-04). Agent 6's claim "R21-C07 … Verified" is true only
for the unknown-policy case (R22-C07); the R21-C07 structural gate is open on `baa315b` as on every
measured tree.

## Evidence

| File | Content |
| --- | --- |
| `evidence/agent-01-branch-dag-2026-12-05.txt` | 18 heads: SHA, date, merge-base and ahead/behind vs main and vs PR #30, changed-file counts, production file list |
| `evidence/agent-01-conflict-matrix-2026-12-05.txt` | 153 pairs: merge-base, conflict list, shared paths, auto-merged shared paths |
| `evidence/agent-01-rebase-simulation-2026-12-05.txt` | the dry-run rebase, tree and subtree OIDs, asset blob ids |
| `evidence/agent-01-audit-asset-deltas-2026-12-05.diff` | main → PR #30 diff of the three issue-18 assets |
| `evidence/agent-01-f10-false-green-repro-2026-12-05.txt` | false green (A) and positive control (B) |
| `evidence/agent-01-a3r3-gate-diagnostics-2026-12-05.txt` | three gate modules on `f10fda7`, full output |
| `evidence/agent-01-pr30-gate-control-2026-12-05.txt` | the same modules on `3309d2c` (control) |
| `evidence/agent-01-generate-dag.py` | generator for the DAG and conflict matrix (read-only git) |

Evidence levels used in this report: *observed in code* (F-08, F-09, F-10), *reproduced with a control*
(F-03), *ordinary regression pass/fail on a named tree* (F-04, F-05, F-06), *read-only git simulation*
(F-01, F-02, F-11), *live GitHub metadata* (F-14, F-15). Nothing here is a CI result or an independent
review of a candidate; no candidate SHA exists yet.

## Risk

| # | Risk | Severity | Preconditions / reachability | Mitigation |
| --- | --- | --- | --- | --- |
| R-1 | A wholesale port of Agent 3's branch is used instead of a hunk-level port | High | would drop 105 of PR #30's passing regressions and regress 10 ordinary gate tests (F-04) | port by file/hunk onto the rebased PR #30; never merge `f10fda7`; acceptance requires "no ordinary test in the three modules regresses" |
| R-2 | The tri-state declaration change breaks existing protections or tests | Medium–High | any fixture relying on permissive defaults (F-16) | measure first; a test may only be changed by adding the declaration its author intended, never by weakening an assertion; fallback option B in D-12 |
| R-3 | A poisoned episode with a canonical-looking label yields positive guidance | High | F-07; any store containing forged or ambiguous rows | rule C-13 (re-derive always) + Agent 24's matrix |
| R-4 | A directly persisted poisoned belief stays active | High | F-06 | rule C-14 (guard on write and read, quarantine not delete) |
| R-5 | Text-derived denial / in-doubt inference re-enters through the recovery port | High | F-08 | rules C-6, C-7; `arion/state/outcome.py` is not ported |
| R-6 | The candidate is judged by a green native suite | High | the packet forbids it | acceptance is the gate matrix + designated suites + real CI + Agent 28; Agent 1 does not merge on a green suite |
| R-7 | PR #30's head moves while other agents pin `3309d2c` | Low | this report's docs-only commits | D-16: publish the new SHA with proof that the production subtree is unchanged |
| R-8 | Shallow or re-provisioned sandboxes produce false "unrelated histories" readings | Medium | F-13 | check `is-shallow-repository`; fetch `--unshallow` |
| R-9 | The maintainer action for the workflow is delayed | Medium | F-14 | condition 13 stays open until a real run on the exact SHA |

## Recommended action

Execute Appendix E in order. The immediate asks are:

1. **Agent 6** — create `candidate/reliability-2026-12-05` from the head of `arena/851b650e-arion` and
   run `git rebase --onto origin/main 8e490ef` (step 1). Then implement D-10 rules C-1…C-17 in the
   order of steps 3–6, with D-12 measured before it is chosen.
2. **Agent 3** — review the ported `arion/state/outcomes.py` and `arion/memory/promotion.py` against
   rules C-1…C-16 and confirm the two additions (C-4, C-5) and the two strengthenings (C-13, C-14) do
   not change the vocabulary.
3. **Agent 26** — reconcile its conflict matrix with `evidence/agent-01-conflict-matrix-2026-12-05.txt`;
   the corrections it should incorporate are F-11 and Appendix C.
4. **Agent 29** — specify the proof-of-execution contract for `crash_append_duplicate` and the F11 probe
   (the broad `except Exception` around `registry.register` in `declaration_taxonomy_fail_open` is the
   same false-green pattern: narrow it to the declaration refusal type).
5. **Agent 27** — prepare the CI lane for a clean merge into the candidate (step 8) and the exact
   maintainer instruction (step 9).
6. **Agents 21–25, 30** — write isolated suites under `tests/independent/agent-NN/` (D-14).

## Integration

### Canonical branch topology

```
main 77dad38 ───────────────────────────────────────────────────────────┐  (only merge target; owner decision required)
 ├─ PR #30  arena/851b650e-arion  3309d2c   review candidate + canonical BASE (49 ahead / 3 behind)
 │    └─ candidate/reliability-2026-12-05   = PR #30 rebased onto main (Agent 6; the ONE candidate)
 ├─ PR #31  arena/37d122c8-arion  baa315b   REQUIREMENTS SOURCE ONLY (dispatch record, step.recovered,
 │                                          legacy revalidation, crash-child fix); never merged
 ├─ Agent 3 arena/b359d664-arion  f10fda7   SEMANTIC REFERENCE ONLY (outcomes.py, promotion.py); never merged
 ├─ Agent 27 arena/d5a28be7-arion 5d0067f   CI lane (clean merge into the candidate, step 8)
 ├─ PR #29  arena/9ec54f5d-arion  39ade73   DEFER (arion/resource/**; memory hunks; duplicate test file)
 ├─ PR #28  arena/39a8d010-arion  0ffa517   DEFER (self-improvement design; docs + 2 tests)
 ├─ Agent 8 arena/0078b87a-arion  cbd98b0   DEFER (arion/maintenance/**; future events.py/store.py hazard)
 ├─ Agent 12 arena/6e25153b-arion 0a4c9b4   DEFER (arion/collaboration/**)
 ├─ Agent 10 arena/b976ac2b-arion 1b1f691   DEFER as production source (competing model-level contract)
 ├─ Agent 4 / 22 / 24 / 19                   research and validation; docs + tests; not part of the candidate
 ├─ PR #25  7c3bce9   SUPERSEDED BY CONTAINMENT in PR #30 (0 ahead / 26 behind); do not merge, do not close
 ├─ PR #27  563f7f4   SUPERSEDED by Agent 27's lane; do not merge, do not close
 └─ PR #16  9909988   unrelated charter draft; leave
```

### Exact sequence for the rebased base and the Agent 6 port

See Appendix E. The base step is:

```
git switch -c candidate/reliability-2026-12-05 <PR #30 head>
git rebase --onto origin/main 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7
# acceptance: no conflict; 47 commits on top of main;
#   git diff --stat 3309d2c..HEAD -- . ':(exclude)docs/coordination'   -> empty
#   git rev-parse HEAD:arion  -> 906776843295cac07afa3b498dbe8af851086911
```

### Combination rules (decision D-10)

| # | Rule | Source | Serves |
| --- | --- | --- | --- |
| C-1 | One classifier: the candidate imports `arion.state.outcomes` (steps/tasks) and `arion.memory.promotion` (memory) and nothing else that classifies outcomes. `arion/state/outcome.py` and Agent 10's model-level fields are not ported. `StepStatus` stays the lifecycle label; `StepOutcome` is the evidence-derived axis; `Achievement` is the task verdict. | D-1 | all |
| C-2 | `StepOutcome` ∈ {NOT_RUN, SKIPPED, DENIED, FAILED, UNVERIFIABLE, IN_DOUBT, SUCCEEDED}; `Achievement` ∈ {ACHIEVED, PARTIAL, NOT_ACHIEVED, UNVERIFIED, IN_DOUBT}. | a3 | — |
| C-3 | A step is SUCCEEDED only if it executed on the current attempt and an authoritative verification passed: policy ∈ known policies; a mutating action needs the policy in the capability's `trusted_verification`; authority ∈ {explicit, registry} (`historical_default` is not authoritative). Unknown policy → UNVERIFIABLE; `passed=False` → FAILED. `write.py` declares `("write_verified",)`, `append.py` declares `("append_verified",)`. | a3 | C07, F04 |
| C-4 | Body shape never overrides an unsuccessful status: an integer `status` outside 200–299 in the observation makes the outcome FAILED under any policy, for **any** capability. PR #30's registry precedence is retained: a semantic registry default (`http_status_ok`) cannot be weakened or replaced by a plan, and the `verification_normalized` provenance entry is kept. | PR #30 F04 + new | R21-C07, R22-C06 |
| C-5 | A structural policy that checks nothing is malformed and fails closed: `schema_keys` with a missing or empty `keys` list → UNVERIFIABLE in `_verify`, and the plan schema refuses it. | new | R21-C07 |
| C-6 | DENIED only from a step-correlated `permission.denied` / `approval.denied` event (`event.step_id == f"step_{index}"`). Never from error text, provider text, HTTP status, or a requested-but-unresolved approval. | a3 | G03, G05, C05 |
| C-7 | IN_DOUBT only from durable evidence: an unsettled non-retry-safe `mutation.attempted`; a RUNNING step after restart whose action is not explicitly replay-safe; or a recovery record. It is persisted as `PlanStep.outcome = "in_doubt"` at the deciding site. No text marker is ported. | a3 + a6 | R22-C08, G06 |
| C-8 | An interrupted step is re-dispatched only when the spec **explicitly** declares `retry_safe is True`, `idempotent is True`, `side_effects ∈ {none, read_only}`; undeclared is unknown and fenced (D-12). Before invoking a capability that is not explicitly replay-safe, the engine persists the dispatch record (step RUNNING, attempt counted) and refuses to execute if it cannot. On restart `_recover_interrupted_steps` resolves every RUNNING step: replay-safe → PENDING with the attempt refunded and a `step.recovered` event `decision="retry"`; otherwise → durable failure, `outcome="in_doubt"`, `step.recovered` `decision="in_doubt"` and `_record_recovery_required`. Recovery never executes, authorizes or completes anything. | a6 + D-6 + D-12 | R22-C08, G06, condition 3/4 |
| C-9 | A task is COMPLETED only when `evaluate_completion(task, events, registry).achieved` is true: every required step SUCCEEDED; a plan with no required step cannot be achieved; optional steps may be anything and are reported as `optional_not_done`. The verdict is persisted per step and emitted once as `task.outcome`. | a3 | G01, C03 |
| C-10 | Optionality is explicit and fail-closed: `PlanStep.required: bool = True`; `step_is_required` honours an external planner's `optional=True` at the boundary; a legacy row without the field is required. | D-4, a3 | C03 |
| C-11 | Goal level: a task that is not ACHIEVED never completes the goal. Skipped required work keeps PR #30's F03 durable `work_skipped` blocker; any other non-achieved terminal verdict puts the goal into a durable non-success state (BLOCKED/FAILED) carrying the verdict, and a later `run_goal` creates no new task. | PR #30 F03 + a3 | G04, C01, C02, R22-C05/C14/C15 |
| C-12 | A step that never executed (NOT_RUN) yields no claim of any polarity about its capability. | a3 | G02 |
| C-13 | Memory promotion re-derives achievement from the episode's own recorded plan for **every** episode. A stored `achievement` label is corroborating evidence only; an episode is ACHIEVED only if its recorded required rows and step outcomes are all SUCCEEDED and it carries verification evidence. Anything ambiguous is not positive. `Episode.outcome` stays the legacy label (`failed` for any non-achieved task, `denied` only with a denial event); `Episode.achievement` carries the verdict. | a3 + new | C11-legacy, R22-C07, condition 7 |
| C-14 | `guard_beliefs` is the single boundary for positive and permission beliefs and runs at derivation, at `persist_belief` (write) and at snapshot / strategy selection (read). A belief that fails the guard is quarantined (kept in history, marked superseded/inactive), never deleted. A permission belief requires an authorization decision; an execution failure is an execution fact. | a3 + new | C05, C11-poisoned, G03, conditions 6–8 |
| C-15 | Agent 6's `has_positive_success_evidence` is ported as the **legacy-row revalidation input** to C-13. Its "canonical episodes are trusted" short-circuit is removed; `test_canonical_episode_is_still_trusted_after_recording_gate` is replaced by the opposite requirement for a poisoned canonical row. | a6 (corrected) | C11 |
| C-16 | A later verified success corrects the active view without deleting history: `corrections_for` / `contradiction_for` add a new revision with its own provenance; the superseded belief stays. | a3 | C12, condition 8 |
| C-17 | Audit events: add `verification.unverifiable`, `mutation.in_doubt`, `task.outcome`, `planning.guidance.refused`, `belief.superseded` (a3) and `step.recovered` (a6) to `EVENT_KINDS`. Gates assert semantics, not event names (D-2). | a3 + a6 | — |

### Owner-by-path table

See Appendix D.

## Limitations

- No candidate SHA exists; nothing in this report is a statement about a candidate, a CI run or a release.
- Agent 3's and Agent 6's branches were read at their current tips only; no attempt was made to port code.
- The blast radius of D-12 was not measured (F-16).
- The Round-3 "13 regression files" set names only 12 files in its evidence; the 13th is unknown (Appendix G-10).
- GitHub issue bodies were not read (titles only); the workflow-permission blocker is taken from Agent 27's report and from the absence of `.github/workflows/` on every head, not re-attempted.
- PR titles, branch protections and repository permissions were not touched.
- Other agents' reports may change conclusions; the assumptions are stated per finding.

## Verdict

| Item | Verdict |
| --- | --- |
| PR #30 rebased onto main as the canonical base (F-01, F-02) | **RETAIN** — conflict-free, tree-identical; use it as step 1 |
| Agent 3's `outcomes.py` / `promotion.py` as the semantic reference (F-04…F-07) | **PORT PATCH** — by file/hunk, with C-4, C-5, C-13, C-14 added; never as a branch |
| Agent 6's durable dispatch record, `step.recovered`, legacy revalidation, crash-child fix (F-03, F-08) | **PORT AS REQUIREMENT** — text-derived classifiers and `state/outcome.py` excluded |
| `arion/state/outcome.py`, Agent 10's model-level contract, PR #29's memory hunks and duplicate test file | **REJECT** for the candidate |
| Identity, initiative, resource, maintenance, collaboration, self-improvement packages | **DEFER** |
| Tri-state execution-semantics declarations (D-12) | **NEEDS MORE EVIDENCE** — measure the blast radius, then option A (fallback B) |
| Gate conversion to ordinary tests (D-11) | **PORT AS REQUIREMENT** — one commit per gate id, no assertion changes |
| CI lane and workflow file (F-14) | **DEFER** to the maintainer action; no CI claim before a real run |
| Merge or release | **DEFER** — requires the owner's explicit authorization (D-3) |

---

# Appendix A — Branch and commit DAG (2026-12-05)

Full detail: `evidence/agent-01-branch-dag-2026-12-05.txt`.

| Name | Head | Date | mb(main) | main ↔ head (ahead/behind) | mb(PR #30) | PR #30 ↔ head | files | `arion/` | tests | docs | other | Branch |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| main | `77dad38e` | 12-04 | `77dad38e` | 0 / 0 | `8e490eff` | 3 / 49 | 0 | 0 | 0 | 0 | 0 | `origin/main` |
| PR30 | `3309d2cc` | 12-04 | `8e490eff` | 49 / 3 | `3309d2cc` | 0 / 0 | 123 | 26 | 43 | 46 | 8 | `origin/arena/851b650e-arion` |
| PR31 | `baa315b8` | 12-04 | `8e490eff` | 7 / 3 | `8e490eff` | 7 / 49 | 69 | 28 | 21 | 15 | 5 | `origin/arena/37d122c8-arion` |
| a3 | `f10fda73` | 12-04 | `8e490eff` | 6 / 3 | `8e490eff` | 6 / 49 | 127 | 19 | 26 | 80 | 2 | `origin/arena/b359d664-arion` |
| a10 | `1b1f6913` | 12-04 | `8e490eff` | 6 / 3 | `8e490eff` | 6 / 49 | 57 | 15 | 17 | 25 | 0 | `origin/arena/b976ac2b-arion` |
| PR29 | `39ade732` | 12-04 | `8e490eff` | 7 / 3 | `8e490eff` | 7 / 49 | 34 | 13 | 11 | 8 | 2 | `origin/arena/9ec54f5d-arion` |
| PR28 | `0ffa5179` | 12-04 | `77dad38e` | 8 / 0 | `8e490eff` | 11 / 49 | 19 | 0 | 2 | 17 | 0 | `origin/arena/39a8d010-arion` |
| a27 | `5d0067f5` | 12-04 | `77dad38e` | 1 / 0 | `8e490eff` | 4 / 49 | 9 | 0 | 1 | 3 | 5 | `origin/arena/d5a28be7-arion` |
| a8 | `cbd98b0d` | 12-04 | `8e490eff` | 1 / 3 | `8e490eff` | 1 / 49 | 28 | 17 | 8 | 3 | 0 | `origin/arena/0078b87a-arion` |
| a12 | `0a4c9b42` | 12-04 | `8e490eff` | 5 / 3 | `8e490eff` | 5 / 49 | 27 | 9 | 5 | 10 | 3 | `origin/arena/6e25153b-arion` |
| a4 | `127f4753` | 12-04 | `8e490eff` | 5 / 3 | `8e490eff` | 5 / 49 | 26 | 0 | 4 | 21 | 1 | `origin/arena/774aeba4-arion` |
| a22 | `5a2714b6` | 12-04 | `77dad38e` | 2 / 0 | `8e490eff` | 5 / 49 | 7 | 0 | 1 | 5 | 1 | `origin/arena/c1c7c4b5-arion` |
| a24 | `82b66737` | 12-04 | `77dad38e` | 2 / 0 | `8e490eff` | 5 / 49 | 3 | 0 | 1 | 2 | 0 | `origin/arena/ab1896cc-arion` |
| a19 | `fcaae323` | 12-04 | `77dad38e` | 3 / 0 | `8e490eff` | 6 / 49 | 57 | 0 | 2 | 55 | 0 | `origin/arena/10181e62-arion` |
| coord | `621d3e6e` | 12-05 | `77dad38e` | 1 / 0 | `8e490eff` | 4 / 49 | 1 | 0 | 0 | 1 | 0 | `origin/coordination/30-agent-work-orders-2026-12-05` |
| PR25 | `7c3bce90` | 11-13 | `8e490eff` | 23 / 3 | `7c3bce90` | 0 / 26 | 39 | 9 | 19 | 9 | 2 | `origin/arena/8f47cc1a-arion` |
| PR27 | `563f7f4d` | 11-13 | `8e490eff` | 24 / 3 | `7c3bce90` | 1 / 26 | 41 | 9 | 19 | 9 | 4 | `origin/arena/54b03334-arion` |
| PR16 | `9909988c` | 10-31 | `8e490eff` | 4 / 3 | `8e490eff` | 4 / 49 | 4 | 0 | 0 | 3 | 1 | `origin/project/2026-10-31-charter-roadmap` |

Full SHAs: main `77dad38ed05e4992a471f86c205a626e96ab81a0`; PR #30
`3309d2cc4eb3da5e045891b411a125542179762c`; PR #31
`baa315b885c34e282ea4e8e450498d5459d59db6`; a3 `f10fda73f2b99812beb7847f8ba3ff577a4b96c6`;
a10 `1b1f69132bab1e97c041af22a7e88120a153a0ea`; PR #29 `39ade732dfe3bc19b5dd3a538078ff7435a758a9`;
PR #28 `0ffa517903e8a66198aaf5573c4c0c0cbcc36963`; a27 `5d0067f5b0ab54bf058082c918a5c8a0c95f5e5f`;
a8 `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420`; a12 `0a4c9b42e16c496305424dbbc8a4417201f1d808`;
a4 `127f47533e9bbc7d9bf786baf57a70c1a5b27b1e`; a22 `5a2714b6a62e4db4fd3076ed108719086449b555`;
a24 `82b667379ae75c8162dfb04823290139f883c114`; a19 `fcaae32320cf3b405c87320e3aca0678f9640e7b`;
coord `621d3e6eb074811f612563b715a684a7233fbea5`; PR #25 `7c3bce901ac84005e3a3b382fb7072da643a71ca`;
PR #27 `563f7f4dafaf32440b96c56f54711c63b39ef10d`; PR #16 `9909988c45c4603d7543e4eaa3aa427d5e837ef1`.

PR #30 first-parent chain (49 commits, `8e490ef..3309d2c`): `830cdb1` (merge of PR #25) → `ff9e449` →
`841ee70` → `bda4de4` → `b9ff6c0` → `fd23609` → `795894b` → `44e271a` (F01) → `5e8203d` (F02) →
`4773ab3` (F03) → `ac742fd` → `c8af969` (F04) → `eb00517` (F07) → `e598888` (F08) → `cc32f4c` (F09) →
`81ffe06` (F11) → `52c14a2` (F12) → `8fa9ca2` → `8e4fb5e` → `c4619b1` → `9589780` → `30f0dee` →
`5c77a23` → `113b788` → `0b00b32` → `3309d2c`. PR #25 side (24 commits): `d812726` … `7c3bce9`.
After the rebase the chain is 47 commits on `77dad38` (`d812726` dropped, merge flattened).

# Appendix B — Conflict register (recomputed 2026-12-05)

Full detail: `evidence/agent-01-conflict-matrix-2026-12-05.txt`.

| Pair | mb | Conflicts | Shared | Auto-merged shared | Production conflicts |
| --- | --- | --- | --- | --- | --- |
| PR30 × a3 | `8e490ef` | 12 | 18 | 6 | `capabilities/registry.py`, `cognition/deriver.py`, `cognition/progress.py`, `intelligence/planner.py`, `memory/guidance.py`, `memory/lifecycle.py`, `memory/reflector.py`, `orchestration/engine.py` |
| PR30 × PR31 | `8e490ef` | 11 | 19 | 8 | `cognition/deriver.py`, `cognition/progress.py`, `memory/guidance.py`, `memory/lifecycle.py`, `memory/reflector.py`, `orchestration/engine.py` |
| PR30 × a10 | `8e490ef` | 12 | 17 | 5 | 9 |
| PR31 × a3 | `8e490ef` | 9 | 13 | 4 | 7 |
| PR31 × a10 | `8e490ef` | 10 | 14 | 4 | 8 |
| a3 × a10 | `8e490ef` | 14 | 17 | 3 | 10 |
| main × PR30 | `8e490ef` | 3 | 7 | 4 | 0 (the three audit assets) |
| main × PR31 | `8e490ef` | 2 | 7 | 5 | 0 (`audit_issue18_repro.py`, `test_issue18_audit_regressions.py`) |
| PR31 × PR29 | `8e490ef` | 3 | 3 | 0 | `memory/guidance.py`, `memory/reflector.py` (+ duplicate `tests/test_false_success_regression.py`) |
| PR30 × PR29 | `8e490ef` | 1 | 2 | 1 | `memory/guidance.py` (auto: `memory/reflector.py`) |
| PR31 × a8 | `8e490ef` | 2 | 2 | 0 | `interfaces/cli.py`, `observability/events.py` |
| PR30 × a8 | `8e490ef` | 0 | 2 | 2 | none textually; auto-merged `observability/events.py`, `state/store.py` |
| PR30 × a27 / PR28 / a22 / a24 / a19 | `8e490ef` | 3 | 7 | 4 | 0 (the three audit assets, via main) |
| PR30 × a12 / a4 / PR16 / PR25 / PR27 | — | 0 | 0 | 0 | none |

Semantic-conflict candidates (auto-merged, must be reviewed by hand): PR30 × PR31 —
`arion/capabilities/http.py`, `arion/observability/events.py`, `arion/state/models.py`,
`tests/test_checkpoint_retention.py`; PR30 × a3 — `arion/capabilities/append.py`,
`arion/capabilities/write.py`, `arion/memory/models.py`, `arion/observability/events.py`,
`arion/state/models.py`, `tests/test_verification_authority.py`.

File-by-file resolution for the candidate:

| Path | Use | Reason |
| --- | --- | --- |
| the three issue-18 assets | main's version **plus** PR #30's twelve deltas (automatic in the rebase) **plus** the crash-child proof-of-execution fix (hand edit, D-13) | F-01, F-02, F-03 |
| `arion/state/outcomes.py`, `arion/memory/promotion.py` | port from `f10fda7`, amended by C-4, C-5, C-13, C-14 | D-1, D-10 |
| `arion/orchestration/engine.py` | PR #30's file as the base; add a3's classification/finalization and a6's recovery; keep F03 blocker, F04 normalization, `_record_recovery_required`, `_fence_task_on_open_recovery` | F-04, F-08 |
| `arion/state/outcome.py` | not ported | C-1 |
| `arion/identity/**`, `arion/initiative/**` | not ported | packet |
| `arion/memory/guidance.py`, `reflector.py`, `lifecycle.py` | PR #30's `30f0dee` protections as the base; a3's promotion hooks; a6's legacy revalidation as input to C-13; PR #29's hunks excluded | C-13…C-15 |
| `tests/test_false_success_regression.py` (PR #29 and PR #31) | not ported; the candidate keeps `tests/test_false_success_memory_invariant.py` | packet |

# Appendix C — ADR register and allocation (decision D-5, completed 2026-12-05)

Main ends at ADR-063 (`docs/adr`, 63 files). Central allocation:

| No. | Title | Owner | Branch | Status | In candidate |
| --- | --- | --- | --- | --- | --- |
| 064 | In-doubt replay-unsafe mutation fencing | Agent 1 (PR #30) | `arena/851b650e-arion` | Approved, implemented | **yes** |
| 065 | Resource governor: budgeting, estimation, adaptive model routing, graceful degradation | Agent 11 | PR #29 | Proposed, implementation landed | no |
| 066 | Safe self-improvement boundary | Agent 9 | PR #28 | Proposed, design only | no |
| 067 | Autonomous task discovery and initiative | Agent 6 | PR #31 | renumbered from 064 | no |
| 068 | Persistent identity and continuity | Agent 6 | PR #31 | renumbered from 065 | no |
| 069 | Risk-gated multi-agent collaboration and epistemic isolation | Agent 12 | `arena/6e25153b-arion` | Draft | no |
| 070 | Canonical step outcome and task achievement contract (D-10 C-1…C-12) | Agent 6 (review Agent 3) | candidate | reserved | yes |
| 071 | Memory promotion and belief quarantine boundary (D-10 C-13…C-16) | Agent 6 (review Agent 3, Agent 24) | candidate | reserved | yes |
| 072 | Explicit execution-semantics declarations for crash replay (D-12) | Agent 6 (review Agent 5, Agent 23) | candidate | reserved | yes |
| 073+ | free | | | | |

Rationale: 064 stays with the implemented record; 065 goes to the landed implementation and 066 to
the design-only record, which is the allocation PR #28's own header recommended; Agent 6's two
records move to 067/068 as Round-3 D-5 already decided; 069 closes the last pending number.

Corrections each owner makes on **its own** branch (dated, no history rewrite):

| Branch | Edit |
| --- | --- |
| PR #31 (`baa315b`) | rename `docs/adr/ADR-064-autonomous-initiative.md` → `ADR-067-autonomous-initiative.md`, `ADR-065-persistent-identity-continuity.md` → `ADR-068-persistent-identity-continuity.md`; update the in-file headers and every reference in `docs/agent6-round3-implementation-report.md`, `ARION_ROUND_3_MASTER_STATUS.md` and tests; replace the two stale names `ADR-064-resource-governor-budgeting.md` → `ADR-065-…`, `ADR-064-safe-self-improvement-boundary.md` → `ADR-066-…` |
| PR #29 (`39ade73`) | rename `ADR-PENDING-resource-governor-budgeting.md` → `ADR-065-resource-governor-budgeting.md`; mechanical replacement of "ADR-PENDING Dx" in `arion/resource/`, `tests/test_resource_*`, `docs/`, `scripts/` as its own numbering note prescribes |
| PR #28 (`0ffa517`) | update the numbering note to the final allocation; replace its two stale `ADR-064-resource-governor-budgeting.md` and two stale `ADR-064-safe-self-improvement-boundary.md` references; the PR **title** still says "ADR-064" (Round-3 B-20) and can only be changed by its author or the owner |
| a3 (`f10fda7`), a10 (`1b1f691`) | replace two stale governor and two stale self-improvement file names in their docs |
| a19 (`fcaae32`) | replace 4 + 5 stale names; add a dated note that PR #31's records are now 067/068 |
| a12 (`0a4c9b4`) | rename `DRAFT-bounded-multi-agent-collaboration.md` → `ADR-069-risk-gated-multi-agent-collaboration.md` and set the header |
| PR #30 (`3309d2c`) | no ADR file changes; this appendix is the dated correction for the descriptive references in the Round-3 reports |

# Appendix D — Owner-by-path table

| Path family | Owner (writes) | Reviewer / approver | Notes |
| --- | --- | --- | --- |
| `arion/orchestration/engine.py`, `arion/state/{models,outcomes,store}.py`, `arion/capabilities/**`, `arion/cognition/**`, `arion/memory/**`, `arion/observability/events.py`, `arion/intelligence/**` | **Agent 6** (sole production writer) | Agent 3 (semantics of `outcomes.py`, `promotion.py` and their call sites); Agent 5 (persistence); Agent 1 (path assignment) | nothing else writes production code for the candidate |
| `tests/test_round21_outcome_truth.py`, `tests/test_round22_false_success_loop.py`, `tests/test_round3_coordination_gates.py` | Agent 6, **only** under D-11 | Agent 1 | frozen measurement instruments; marker and registry removal plus a dated docstring note; no assertion change without a new decision |
| `tests/test_issue18_audit_regressions.py`, `scripts/audit_issue18_controls.py`, `scripts/audit_issue18_repro.py` | Agent 6, **only** under D-13 | Agent 29 (specifies), Agent 1 (approves) | shared audit harness |
| new candidate regression tests (`tests/test_*` with new unique names) | Agent 6 | Agent 1 | must not duplicate `tests/test_false_success_regression.py` |
| `tests/independent/agent-NN/**` | Agents 21–25, 29, 30 | Agent 1 | isolated validator suites; integrated into the candidate by Agent 6 after approval (D-14) |
| `docs/ci/**`, `scripts/ci_*.py`, `requirements-dev.lock`, `.gitignore` | Agent 27 | Agent 1 | merged into the candidate in step 8 |
| `.github/workflows/ci.yml` | repository maintainer | Agent 27 verifies byte equality with `docs/ci/ci.yml` | App token cannot create it |
| `docs/adr/**` | number: Agent 1; content: the decision owner in Appendix C | Agent 1 | |
| `docs/coordination/agent-reports/agent-01-*` | Agent 1 | — | this report and its evidence |
| `docs/agent_reports/**` | nobody this round | — | Round 1–3 historical record; corrections are dated additions under `docs/coordination/agent-reports/` |
| `arion/identity/**`, `arion/initiative/**` | Agent 6 / Agent 7 (deferred) | — | out of the candidate |
| `arion/resource/**` | Agent 11 (deferred) | — | out of the candidate |
| `arion/maintenance/**` | Agent 8 (deferred) | — | out; future `events.py` / `store.py` hazard (F-11) |
| `arion/collaboration/**` | Agent 12 (deferred) | — | out |
| `docs/research/**`, `docs/agent*-round*-*.md`, `tests/test_consciousness_claim_hygiene.py` | their authors | — | out |

# Appendix E — Ordered change plan

| # | Work | Owner (do / review) | Depends on | Acceptance (exact) | Rollback point |
| --- | --- | --- | --- | --- | --- |
| 0 | Pin SHAs; publish this plan; freeze the gate modules and `docs/agent_reports/**` | Agent 1 | — | this report on `arena/851b650e-arion` | n/a |
| 1 | Create `candidate/reliability-2026-12-05` from the PR #30 head; `git rebase --onto origin/main 8e490ef` | Agent 6 / Agent 1 | 0 | no conflict; 47 commits on main; `git diff --stat 3309d2c..HEAD -- . ':(exclude)docs/coordination'` empty; `git rev-parse HEAD:arion` = `906776843295cac07afa3b498dbe8af851086911`; full suite on the new SHA: 2651 passed, 3 skipped, 14 xfailed, exit 0; the three gate modules fail exactly the 14 xfail instances | delete the unpublished candidate branch |
| 2 | Audit-harness proof-of-execution: crash-child `PYTHONPATH`; narrow the F11 probe's `except Exception` to the declaration refusal type | Agent 29 (specifies) / Agent 6 (applies) / Agent 1 (D-13) | 1 | `tests/test_issue18_audit_regressions.py`: 23 passed, 1 skipped with `PYTHONPATH` unset in a pytest-only venv; `crash_append_duplicate` reports `child_returncode: 86` both under pytest and standalone; F11 probe still passes with the narrowed `except` | revert the two harness commits |
| 3 | Port the outcome vocabulary and classification: `state/models.py` (`StepOutcome`, `Achievement`, `PlanStep.required`, `PlanStep.outcome`), `state/outcomes.py`, `capabilities/registry.py` (`trusted_verification`, taxonomy constants), `capabilities/{write,append}.py`, `orchestration/engine.py` (`_verify`, finalization, `task.outcome`), `observability/events.py` | Agent 6 / Agent 3 | 1 | with `--runxfail`: `test_g01_…`, `test_c03_optional_step_skipped…` pass; **no ordinary test in the three modules regresses**; the twelve named F-fix regression files keep their outcome | revert to the step-2 SHA |
| 4 | Port the promotion contract and the belief guard: `memory/promotion.py`, `memory/{lifecycle,guidance,reflector,models,store}.py`, `cognition/{deriver,state,goals,progress}.py`; guard at write and read (C-14); re-derive always (C-13) | Agent 6 / Agent 3, Agent 24 | 3 | with `--runxfail`: `test_g02_…`, `test_g03_…`, `test_g05_…`, `test_c05_permission_belief…`, `test_c11_legacy_poisoned…`, `test_c11_poisoned_belief…`, `test_c12_later_success_corrects…` pass; `test_c07_unknown_verification_policy_fails_closed` and `test_c12_later_genuine_success…` stay green | revert to the step-3 SHA |
| 5 | Port the recovery requirements: dispatch record before a non-explicitly-replay-safe call, `_recover_interrupted_steps`, `step.recovered`, recovery record; implement D-12 | Agent 6 / Agent 5, Agent 23 | 3 | with `--runxfail`: `test_c08_concurrent_crash_in_flight_step_is_not_success[run_task/run_tasks]`, `test_g06_…` pass; the eight `tests/test_r22_c08_interrupted_steps.py` cases adapted to explicit declarations pass; repeated-restart scenario keeps one terminal outcome | revert to the step-4 SHA |
| 6 | Close the two remaining rules: status override for any capability (C-4) and empty `schema_keys` fails closed (C-5) | Agent 6 / Agent 3, Agent 22 | 3 | with `--runxfail`: the three R21-C07 tests pass; `test_c06_error_status_is_not_success`, `test_c06_success_status_is_still_success`, `test_c06_http_500_valid_body_proposer_policy_is_overridden` stay green | revert to the step-5 SHA |
| 7 | Convert every closed gate to an ordinary test (D-11), one commit per gate id | Agent 6 / Agent 1 | 4, 5, 6 | full suite on the candidate: zero xfail in the three gate modules; all 14 former gate instances pass as ordinary tests; the three registry meta-tests pass | revert the conversion commits |
| 8 | Integrate Agent 27's CI lane (clean merge of the `arena/d5a28be7-arion` content) | Agent 27 / Agent 6 | 1 (parallel) | `tests/test_ci_reproducibility_contract.py` passes; `scripts/ci_run_focused_suites.py` runs the designated suites | revert the merge commit |
| 9 | Maintainer adds `.github/workflows/ci.yml` (content of `docs/ci/ci.yml`); a real run on the exact candidate SHA | maintainer / Agent 27 | 8 | a green Actions run whose `git rev-parse HEAD` equals the pinned candidate SHA; no `\|\| true`, no `continue-on-error` on test steps | maintainer removes the file |
| 10 | Independent validation on the pinned SHA | Agents 21–25, 29, 30 | 7, 9 | their reports with reproduced counterexamples; the designated suites pass | n/a |
| 11 | Independent release judgement | Agent 28 | 10 | PASS / CONDITIONAL / REJECT on the pinned SHA | n/a |
| 12 | Final integration map, residual-risk ledger, merge recommendation | Agent 1 | 11 | published; **no merge** | n/a |

Steps 5 and 6 may be developed in parallel with step 4 and land as separate commits after it.

**Designated gate suites (D-14).** (1) the three gate modules; (2) `tests/test_issue18_audit_regressions.py`,
`scripts/audit_issue18_controls.py` (every control), `scripts/audit_issue18_repro.py` (every case);
(3) PR #30's F-fix regression files `tests/test_f01_unsupported_intents.py`, `test_f02_goal_plan_coverage.py`,
`test_f03_skipped_work.py`, `test_f04_http_status_verification.py`, `test_f07_approval_payload_binding.py`,
`test_f08_redirect_policy_boundary.py`, `test_f09_provider_bounded_read.py`,
`test_f10_crash_recovery_verification.py`, `test_f11_closed_declaration_taxonomy.py`,
`test_f12_finite_observation_contract.py`, `test_false_success_memory_invariant.py` and
`test_issue18_audit_regressions.py` (360 tests collected at `3309d2c`: 359 passed, 1 skipped, exit 0);
(4) Agent 6's candidate tests; (5) `tests/independent/agent-NN/**`; (6) `tests/test_ci_reproducibility_contract.py`.

# Appendix F — Decision log

| Id | Date | Decision | Status |
| --- | --- | --- | --- |
| D-1 | 2026-12-04 | The canonical contract is PR #30's base plus Agent 3's `outcomes.py` / `promotion.py`; Agent 6's `state/outcome.py` and Agent 10's model-level contract are retired as implementations. | carried, **amended by D-1a** |
| D-1a | 2026-12-05 | The reference is not sufficient by itself: it leaves R21-C07 and R21-C11-poisoned open and regresses ten ordinary tests unless PR #30's F03 blocker and F04 registry precedence are retained. Rules C-4, C-5, C-13, C-14 are added. The "`ok is False`" wording in Round-3 rule 2 is withdrawn (F-10). | binding |
| D-2 | 2026-12-04 | Gates assert semantics, never wording, event-kind names or bare substrings. | carried |
| D-3 | 2026-12-04 | No merge, close, force-push, branch-protection or permission change without a separate owner decision. | carried |
| D-4 | 2026-12-04 | `PlanStep.required: bool = True`; legacy rows read through a compatibility accessor. | carried |
| D-5 | 2026-12-04 → 2026-12-05 | ADR numbers are allocated centrally. Allocation completed in Appendix C (064–072). | completed |
| D-6 | 2026-12-04 | An interrupted step is replayed only on an explicit `retry_safe ∧ idempotent ∧ side_effects ∈ {none, read_only}` declaration. | carried, mechanism in D-12 |
| D-7 | 2026-12-05 | The packet asks for a new isolated branch, but this session is pinned to `arena/851b650e-arion`. Agent 1's coordination documents are written only under `docs/coordination/agent-reports/agent-01-*` on that branch; no production file, gate module, audit harness or `docs/agent_reports/**` file is touched. | binding |
| D-8 | 2026-12-05 | The canonical base is PR #30 rebased onto `77dad38`. It is conflict-free and tree-identical (F-01). The three issue-18 assets are main's canonical versions plus PR #30's twelve deltas, applied by the rebase; the crash-child proof-of-execution fix is the only hand edit (D-13). | binding |
| D-9 | 2026-12-05 | The candidate branch is `candidate/reliability-2026-12-05`, created and owned by Agent 6. PR #30 stays a review candidate and the canonical base; it is not merged. PR #31 and Agent 3's branch are sources, never merged. | binding |
| D-10 | 2026-12-05 | The combination rules C-1…C-17 are normative for the port. | binding |
| D-11 | 2026-12-05 | Gate conversion: when a gate's tests pass with `--runxfail` on the candidate SHA, Agent 6 removes that test's `@pytest.mark.xfail` decorator and its id from `ROUND21_UNFIXED_GATES` / `ROUND22_UNFIXED_GATES` / `ROUND3_UNFIXED_GATES`, one commit per gate id, with a dated note in the module docstring. The registry meta-tests stay. No assertion may be changed without a new decision. | binding |
| D-12 | 2026-12-05 | Explicit execution-semantics declarations. **Option A (recommended):** `retry_safe`, `idempotent` and `side_effects` default to "undeclared"; the F11 validator accepts undeclared as unknown and keeps refusing every other invalid value; `is_mutating` already treats a value outside the taxonomy as mutating; every truthiness consumer reads undeclared as false. First dispatch is unaffected. **Option B (fallback):** keep the defaults and add an explicit opt-in field used only by crash replay. **Option C (rejected):** refuse registration of an undeclared spec — R3-G06's probe must stay registerable and dispatchable once. Agent 6 measures the blast radius (F-16) before choosing; a test may only be changed by adding the declaration its author intended. | open, measurement required |
| D-13 | 2026-12-05 | Shared audit-harness edits on the candidate are assigned to Agent 6 after Agent 29 specifies them and Agent 1 approves: (a) the crash-child `PYTHONPATH` fix; (b) narrowing the F11 probe's `except Exception`. | binding |
| D-14 | 2026-12-05 | Independent validators write isolated suites under `tests/independent/agent-NN/`; Agent 6 integrates them into the candidate after Agent 1's approval. The designated gate suites are listed in Appendix E. | binding |
| D-15 | 2026-12-05 | The CI lane is integrated in step 8 and the workflow file is added by the maintainer in step 9. No CI claim before a real run on the exact candidate SHA. | binding |
| D-16 | 2026-12-05 | This report is committed to PR #30's branch, so PR #30's head moves by docs-only commits. The production subtree is unchanged: verify with `git rev-parse <old>:arion` = `git rev-parse <new>:arion`. Agents pinned to `3309d2c` may keep using it for production measurements. | binding |

# Appendix G — Stale statements corrected (dated 2026-12-05)

| # | Stale statement | Correction | Evidence |
| --- | --- | --- | --- |
| G-1 | Round-3 plan, R3-CANON rule 2 and §2.4.1: "A capability-declared `ok is False` fails closed before any shape check" | No `ok` flag exists in `arion/` at `3309d2c`. PR #30's F04 is `http_status_ok` plus registry semantic-default precedence. Canonical rule: C-4. | F-10 |
| G-2 | Round-3 plan, port step 0: "Rebase PR #30 onto main. Three conflicts, all audit assets … re-applied on top" | A rebase has no conflicts and yields an identical tree; the three conflicts belong to a merge. | F-01 |
| G-3 | Round-3 plan, port step 6: "Predicted: 12 of 13 gates hold (only R21-C11-poisoned open)" | With the references as they are the combination holds 11 of 13 (R21-C07 and R21-C11-poisoned open), and only if PR #30's F03 blocker and F04 precedence are retained. 13 of 13 needs C-4/C-5 and C-14. | F-04, F-05, F-06 |
| G-4 | Agent 6 report §5: "Competing completion contract on arena/851b650e-arion (8 shared files)" | Nine production files are shared; six conflict; three auto-merge and are semantic-conflict candidates. | F-11 |
| G-5 | Agent 6 report §5: "R21-C07 HTTP status authoritative / unknown policy fails closed — Verified" | True for the unknown-policy case (R22-C07). The R21-C07 structural gate is open on `baa315b` and on every measured tree. | F-05, gate matrix |
| G-6 | Agent 6 report §5: "ADR-064 four-way collision" | After PR #29's and PR #28's renumbering, 064 is claimed by two documents. Allocated in Appendix C. | F-12 |
| G-7 | PR #28's title says "ADR-064" while its file is `ADR-066-…` (Round-3 B-20) | Still open; only the PR author or the repository owner may retitle it. | `gh pr list` |
| G-8 | Round-3 master status lists Agent 19 at `3b7fb57` | Moved to `fcaae32`. | F-15 |
| G-9 | Agent 6's master status cites tip `29500e0` | The branch tip is `baa315b`. | live fetch |
| G-10 | Round-3 evidence: "13 test files … 367 passed, 1 skipped" | The evidence names 12 files; the 13th is not named anywhere. The 12 named files collect 360 tests at `3309d2c` and pass with one skip. | fresh run |
| G-11 | Round-3 plan §2.3 lists "the permissive `ActionSpec` defaults" among Agent 6's retired items | The permissive defaults are in the base (main, PR #30, Agent 3). They must be changed in the candidate under D-12. | F-09 |
| G-12 | `tests/test_round3_coordination_gates.py` docstring table lists `PR#30 0b00b32` | The PR #30 row was re-measured at `3309d2c` with the same result (14 failures, all xfail instances). A dated note is added at gate-conversion time. | control run |
