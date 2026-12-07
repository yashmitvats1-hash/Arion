# Fresh-04 — Declaration and Outcome Truth Table (Issue #79 P1 freeze proposal)

**Author:** Fresh-04 (independent validator; Fresh-04 is NOT Agent 4)
**Date:** 2026-12-07
**Controlling work order:** Issue #79, §2 "P1 — Restore one consistent outcome and
operator-state contract", task for *"Agent 3 + Agent 15 + Agent 21 + Fresh-04 + Fresh-12:
Freeze the declaration and outcome truth table, include positive controls for valid
optional failure and verified required success, and rerun persisted-row/repeated-call/
restart tests."*
**Status of this document:** DRAFT FREEZE proposed by the test owner of the enforcement
matrix. Ratification is Agent 3's (contract), with Agent 15 (truth table) and Agent 21
(terminality); operator-visible state names additionally reviewed by Agent 16. Nothing
here is production code; nothing here authorizes a merge, a branch move, or a release.

---

## 1. Purpose and scope

Agent 6 (sole production writer) has been ordered to implement, in this order, Issue #79
P1 items (a)–(f): canonical required/optional normalization; one completion verdict;
first-call durable terminal goal blockers; planned-step preservation; operator-cancel vs
policy-denial vs TTL-expiry distinction; progress-snapshot concordance. The truth table
below freezes WHAT the behavior must be, so that remediation is judged against a fixed
contract rather than against each implementation's local conventions. It is the
success-criterion ledger for the P1 revalidation: every row names the enforcement node
in the Fresh-04 consistency matrix and its current status on the frozen baseline.

This table derives from (with source SHAs):

- Issue #79 §2 P1 (a)–(f) — the ordered fix list and its prohibitions
  ("do not treat optional failure as required failure", "do not solve this by simply
  setting all goals to blocked").
- Issue #78 §2.4 cluster as confirmed by Fresh-04 on `5c505a4` (report
  `fresh-agent-04-round5-phaseA-spec.md`, commit `ad36995`): F04-C1..C5,
  acceptance criteria AC-1..AC-6.
- The frozen baseline's own normative sources at `5c505a4`:
  `docs/docs/architecture/outcomes.md` ("SUCCEEDED required steps + NO failed required
  steps = achieved", zero-required ⇒ NOT achieved),
  `arion/state/outcomes.py` (`step_is_required`, `evaluate_completion`).
- Agent 21's 108-item suite findings (issue #79 §1 item 4) and Agent 21's terminality
  work (entry-path disagreement, first-call terminality, progress snapshots).

## 2. Table 1 — Declaration truth table (input axis)

Canonical classification of a planned step's optionality. "REQUIRED" and "OPTIONAL" are
the only legal effective classes. One row per declaration form; `required=False ≡
optional=True` is the equivalence the contract turns on.

| # | Declaration as written | Effective class | Handling | Enforcement node (run 4 status on `5c505a4`) |
|---|---|---|---|---|
| T1.1 | `required=True` | REQUIRED | accepted | `D1-required-true` (PASS) |
| T1.2 | `required=False` | OPTIONAL | accepted | `D2-required-false` (PASS) |
| T1.3 | `optional=True` | OPTIONAL | accepted | `D3-optional-true` (PASS) |
| T1.4 | `optional=False` | REQUIRED | accepted | (see DEC-4; D-series spot-covers via T1.8 analog) |
| T1.5 | `required=False, optional=True` | OPTIONAL | accepted (agree) | `D4-both-agree-optional` (PASS) |
| T1.6 | `required=True, optional=False` | REQUIRED | accepted (agree) | round-trip covered by `D1`/`decl-roundtrip` (PASS) |
| T1.7 | `required=True, optional=True` | none — CONFLICT | REJECT at plan acceptance; if not rejected, fail closed to REQUIRED and surface the conflict | `D5-conflict` (INCONCLUSIVE — current pin silently resolves to OPTIONAL; Agent 3 must rule, DEC-1) |
| T1.8 | `required=False, optional=False` | none — CONFLICT | REJECT at plan acceptance; if not rejected, fail closed to REQUIRED | (gap: add as `D6`-style node in the next matrix revision — see §7 gap list) |
| T1.9 | any non-boolean (`optional="false"`, `required="true"`, `required=1`, `optional=1`, …) | REQUIRED (fail-closed) | REJECT at plan acceptance is preferred; minimally it must fail closed to REQUIRED everywhere (constructor, `from_dict`, predicate, engine, episode lists) — never silently coerce | `D7-required-str`, `D8-required-int`, `D9-optional-str`, `D10-optional-int` (ALL FAIL — F04-C1: `bool()` coercion; `optional="false"` becomes OPTIONAL) |
| T1.10 | both omitted | REQUIRED (fail-closed default) | accepted | `decl-legacy-absent-is-required` (PASS) |
| T1.11 | round-trip: any accepted form through `to_dict()`/`from_dict()` | unchanged | must round-trip exactly | `decl-roundtrip` (PASS) |

End-to-end form of T1.9 (the row that matters operationally): a step carrying
`optional="false"` (author intent: REQUIRED) that fails must fail the task.
`C16-malformed-optional-endtoend` **FAILS** on the baseline: the task reports
`completed` and the episode lists the step `optional=[1]` — F04-C1 as an end-to-end
false completion.

## 3. Table 2 — Outcome/verdict truth (output axis)

Let *R* = the set of steps classified REQUIRED by Table 1 (after fail-closed rules).
Verification must be attempt-correlated: a step counts as SUCCEEDED only with an
attempt, a result, and a verification tied to that attempt.

| # | Situation | Task verdict | Goal verdict | Enforcement node (run 4) |
|---|---|---|---|---|
| T2.1 | every step in *R* SUCCEEDED with attempt-correlated verification | completed | completed | `C01-required-success` (PASS), `decl-*` I-cases (PASS) |
| T2.2 | some step in *R* FAILED | failed | blocked (first call, durable) | `C02`/`C17` (PASS), `E7-required-failure-blocks` (PASS) |
| T2.3 | some step in *R* SKIPPED | failed (non-success) | blocked | `C06-required-skip`, `E1` (PASS at pin; FAILed on main) |
| T2.4 | some step in *R* denied (policy) | failed | blocked, blocker category `policy_denial` | `C04-required-denial` (PASS); category naming DEC-3 |
| T2.5 | some step in *R* awaiting/denied approval or TTL-expired | failed | blocked, blocker category `approval_denied` / `ttl_expired` | `C05-required-approval-pending` (PASS); TTL/cancel split is P1(e) → `M5` (PASS) + Agent 16 review |
| T2.6 | some step in *R* unverifiable | failed (never completed) | blocked, category `unverifiable` | I-series unverified record (episode `failures` typed `unverified`); see §7 |
| T2.7 | *R* = ∅ (all-optional plan) | failed — NOT achieved (fail-closed; success could never be established) | blocked | `C13-all-optional` (FAIL as F04-C3 — 0 of 2 planned steps persisted; the fail-closed *decision* is correct, its *record* is not) |
| T2.8 | OPTIONAL steps fail/skip while *R* fully SUCCEEDED (**valid optional failure**) | completed | completed | `C08-optional-execfail` (PASS), `C07`/`C09`/`C10`/`C14`-optional-half (PASS on the optional half) — **PC-1** |
| T2.9 | OPTIONAL step fails while *R* also fails | failed **because of the required step only**; the optional failure stays OPTIONAL in classification and is never the blocking reason | blocked, blocker cites the required failure | `C17-required-fail-optional-fail` (PASS — `E7-optional-stays-optional-on-failed-task`) — **PC-3**, the anti-overcorrection guard |
| T2.10 | cached outcome labels (e.g. memory-derived) | may REMOVE success (demote completed→failed on fresh disproof) — may NEVER create success | same | no local matrix node (engine-internal); Agent 3/15 contract line, checked by Agent 21's suite |
| T2.11 | `evaluate_completion()` vs engine verdict vs episode `achieved` for the same task | all three must agree (same predicate, or provably equivalent) | — | `I10-completion-predicate-agreement` (**FAILS** on `C14` — F04-C5 three-authority split) |

## 4. Table 3 — Goal terminality and blocker taxonomy

| # | Requirement | Enforcement node (run 4) |
|---|---|---|
| T3.1 | First call that observes a required non-success produces a DURABLE terminal goal blocker — never a transient `work_skipped`-style placeholder for policy denial | `M2` (**FAIL** — goal stays `active` ×3) |
| T3.2 | The blocker is STABLE across repeated `run_goal`/`run_task` calls and across process restarts (entry-path independent: `run_task`→`run_goal` and `run_goal` alone must agree) | `M6` (PASS), `M7` (**FAIL** — restart-separated run mints 1→2 failed tasks, goal `active`) |
| T3.3 | Blocker categories are distinct and truthful: `required_failure`, `required_skip`, `policy_denial`, `operator_cancel`, `approval_denied`, `ttl_expired`, `unverifiable`, `in_doubt`, `plan_refused`. Operator cancellation must never be reported as policy denial, and TTL expiry as neither | `M5` (PASS for the awaiting-TTL path); naming/distinctness → Agent 16 review, DEC-3 |
| T3.4 | Progress snapshots are concordant with persisted task/step rows | `I4`/`I4b` (PASS) + Agent 21's snapshot nodes |
| T3.5 | All planned steps persist in the task row even when execution is refused/failed (nothing vanishes) | `I4b-planned-steps-preserved` (PASS except `C13` case — F04-C3) |

## 5. Positive controls (must remain ordinary-pass on every remediation SHA)

| Control | Meaning | Node(s) | Run 4 status |
|---|---|---|---|
| **PC-1 valid optional failure** | optional step fails, required work succeeds ⇒ task completed, optional failure never promoted | `C08-optional-execfail`, `E2-optional-failure-preserves-required-success`, `I5-optional-not-promoted` | PASS |
| **PC-2 verified required success** | required step succeeds with attempt-correlated verification ⇒ task completed, effect visible | `C01-required-success`, `I-control-effect-present` | PASS |
| **PC-3 overcorrection guard** | optional failure + required failure ⇒ task fails FOR the required step; optional stays optional even on a failed task; required failure auditable | `C17-required-fail-optional-fail` (`E7-*`) | PASS |
| **PC-4 zero-required fail-closed** | all-optional plan can never be ACHIEVED | `C13-all-optional`, `E-no-required-fail-closed` (decision) + F04-C3 (record) | decision PASS / record FAIL (C13) |

A remediation that makes PC-1..PC-3 fail is an overcorrection ("treating optional
failure as required failure", Issue #79 §2 P1 prohibition) and must be rejected.

## 6. Rerun evidence — persisted-row / repeated-call / restart tests (run 4)

Local evidence, **NOT GitHub Actions CI**; nothing pooled.

- Tested source SHA: **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (frozen baseline;
  `git fetch origin refs/heads/candidate/reliability-2026-12-05` → FETCH_HEAD match,
  re-verified 2026-12-07 before the run). Isolated `git archive` export at
  `/tmp/f04cand`; parent AND child attestation:
  `arion.__file__ = /tmp/f04cand/arion/__init__.py`.
- Matrix: `fresh04_consistency_matrix.py`, sha256
  `8f45f29dc13496ee8f463ec1ceae3995e9e430deee7a9111ff00cccab94e15a9` (v4 — adds
  `C17-required-fail-optional-fail` to the 34-node round-5 matrix; node manifest
  `node-ids.txt` = 35 IDs).
- Command: `cd /tmp/f04cand && /tmp/f04venv/bin/python -m pytest fresh04_consistency_matrix.py -v`
  (wrapper `matrix/run-against-export.sh`, label `candidate-5c505a4-r6p1truth`).
  Environment: Python 3.11.2, pytest 9.2.0, numpy 2.4.6, tzdata; exit code **1**.
- **Result: 35 collected → 26 passed, 9 failed, 0 skipped, 0 xfail.**
- Failed nodes (unchanged from the round-5 run; C17 added and green):
  `D7-required-str`, `D8-required-int`, `D9-optional-str`, `D10-optional-int`
  (F04-C1 coercion), `C13-all-optional` (F04-C3), `C14-alt-spelling-required-false`
  (F04-C5 I9+I10+E3), `C16-malformed-optional-endtoend` (F04-C1 end-to-end),
  `M2-run-goal-bounded` (F04-C4), `M7-restart-separated-repetition` (F04-C4 restart).
  `D5-conflict` recorded **INCONCLUSIVE** (pytest-pass; silent conflict resolution
  pending Agent 3 ruling).
- Persisted-row/repeated-call/restart subset verdicts: `M3`, `M4`, `M5`, `M6` PASS;
  `M2`, `M7` FAIL; `C13` persisted-row FAIL; `I4b` PASS elsewhere. Status: **FAIL**
  (the subset is not green on the baseline).
- Evidence files: `matrix/candidate-5c505a4-run4-results.json` (full per-node
  observations/checks) and `matrix/candidate-5c505a4-run4-log.txt` in this PR's
  evidence namespace.

## 7. Gap list and open decisions (for Agent 3 / Agent 15 / Agent 21)

- **DEC-1 (conflict precedence, T1.7/T1.8):** reject conflicting declarations at plan
  acceptance, or fail closed to REQUIRED with a surfaced conflict? The current pin
  silently resolves `required=True, optional=True` to OPTIONAL (D5 INCONCLUSIVE) —
  whichever way Agent 3 rules, D5 becomes an ordinary pass/fail node.
- **DEC-2 (optional-failure label, T2.8):** must a task with a failed optional step be
  labeled `completed` (this table's reading of `outcomes.md` + `evaluate_completion`),
  or does Agent 3 define a distinct non-blocking label (e.g. `optional_failed`)?
  Either way it must never be a blocking failure. If a new label is ruled, `C08`/`C17`
  expectations change to match the ruling — explicitly, not by reinterpretation.
- **DEC-3 (failures-list semantics, T2.6/T3.3):** `episode.failures` currently carries
  typed factual records (execution failures + `skipped_work` + `unverified`) including
  OPTIONAL step failures (`C08` shows `failures=[1]`). Is the list a typed fact record
  (current behavior) or a blocking-failure list (the read-side
  `EpisodeStepAccess.list_failures` docstring implies optional steps are excluded)?
  Guidance/derivation must read only real execution failures either way.
- **DEC-4 (blocker taxonomy names, T3.3):** exact operator-visible strings for
  `policy_denial` vs `operator_cancel` vs `ttl_expired` (Agent 16 review).
- **Gap nodes to add next revision:** T1.8 (`required=False, optional=False` conflict
  twin of D5), T2.6 unverifiable-required end-to-end case, cached-label demotion probe
  (T2.10) if Agent 21's suite does not already own it (coordinate to avoid duplicate
  ownership).

## 8. Cross-references

- Fresh-04 AC-1..AC-6 (`fresh-agent-04-round5-phaseA-spec.md`, commit `ad36995`) map to
  Issue #79 P1 (a)–(f) one-to-one: AC-1↔(a), AC-2/AC-6↔(b)/(f partially), AC-3↔(d),
  AC-4↔(c), AC-5↔DEC-1, and P1(e) is T3.3. This truth table supersedes AC-1..AC-6 as
  the normative wording; the matrix node IDs named there remain the enforcement set.
- Remediation revalidation protocol (unchanged): Agent 1/Agent 6 publish the verified
  remediation descendant's exact SHA; Fresh-04 reruns `matrix/run-against-export.sh
  <export> <results.json> <ref-label>` on an isolated export of that exact SHA, plus the
  per-node outcomes required by Issue #79 §5. Frozen ref `5c505a4` never moves.
- Decision posture unchanged: HOLD / NOT RELEASE READY until named gates ordinary-pass
  on one SHA, a real Actions run exists on that SHA, Agent 28 passes it, and Agent 1
  confirms integration. Local runs are never CI.
