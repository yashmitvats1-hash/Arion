# Fresh-04 — Goal/task/episode/event consistency matrix: scope, approach and design

**Assignment:** Issue #77 §4 Fresh-04 (comment on PR #70) — "Create a uniquely owned black-box test matrix for
required/optional declarations (true, false, absent legacy flag, malformed/conflicting values) across success,
failure, skip, denial, approval-pending and unverifiable outcomes. Exercise run_task/run_goal, repeated calls and
restart-separated calls. Check task row, completion events, goal blockers, episode required/optional lists and
memory promotion. Coordinate with Agents 21/3/30. No production edits or shared predicate changes."

**Status of this increment:** design + implementation + **baseline (non-canonical) execution**. Candidate-specific
validation is **BLOCKED**: `candidate/reliability-2026-12-05` (or any canonical ref) is not published — re-checked
2026-12-06 (61 remote heads, no `candidate|reliability` match; PR #63 head unchanged `15a3dd0f`). Per Issue #77 §5
this interim note is published and the specification portion continues.

## 1. Overlap boundary (coordination note)

| Existing owner | Their surface | My boundary — what I do NOT do |
|---|---|---|
| Agent 21 (terminality) | 64-probe matrix + 36 focused round-4 checks on run_task/run_tasks/run_goal terminal states, first-call terminality, cross-store agreement | I do not reproduce the 64-probe matrix or claim terminal-state ownership. My M-series only checks *bounded repetition* (no task-minting growth) as one axis of my own matrix, uniquely named. |
| Agent 15 (required/optional semantics) | Truth-table reruns for required success + optional failure etc. | I do not re-run their truth table. My matrix adds what they don't cover: **malformed/conflicting declaration values** at the construction + persistence boundary, **restart-separated** repetitions, **memory-promotion** per combination, and a machine-readable case registry. |
| Agent 3 (normative contract) | Decision tables D-1..D-9 (authority) | I never define new semantics. Where a verdict depends on Agent 3's tables (optional+denial, optional+approval-pending, conflict precedence), my cases assert only *internal consistency + explicit representation* and record CONFORMS/DIVERGES against my reading, flagged for Agent 3 review. |
| Agent 30 (external-state oracle) | Goal postconditions judged from real external state | My checks read Arion's stores (task row, events, goal, episode, memory) — the *cross-store* consistency axis. I do not build an external-state oracle. |

Deliverables live entirely under `docs/coordination/agent-evidence/fresh-agent-04/matrix/` (isolated; not added to
the shared `tests/` tree, per Issue #77 §6 "report/evidence paths" for PR updates). If the coordinator wants these
collected by the shared suite later, they can be moved to `tests/independent/fresh-04/` on request.

## 2. Matrix design

Two axes, one case registry (`fresh04_consistency_matrix.py::CASES`), one runner, machine-readable JSON results.

### Axis A — declaration form (how a step announces its optionality)

| ID | Declaration | Normative expectation (source) |
|---|---|---|
| D1 | `required=True` | accepted; required (default) |
| D2 | `required=False` | optional (spelling A) |
| D3 | `optional=True` | optional (spelling B) — **equivalent to D2** (coordinator directive 2026-12-05) |
| D4 | `required=False, optional=True` | optional (agreeing spellings) |
| D5 | `required=True, optional=True` | **conflict** — must be rejected, or one documented precedence applied *consistently* across engine predicate, episode lists and memory (Agent 3 to decide; silent mixed handling = finding) |
| D6 | neither field (absent legacy flag) | **required** (Issue #45: "Legacy records with no required flag default to required") |
| D7 | `required="true"` (str) | strict reject (coordinator: "strictly reject non-boolean values") |
| D8 | `required=1` (int) | strict reject |
| D9 | `optional="false"` (str) | strict reject |
| D10 | `optional=1` (int) | strict reject |
| D11 | `to_dict`/`from_dict` roundtrip | optional semantics survive; absent stays legacy-required |
| D12 | spelling equivalence end-to-end | D2 and D3 produce identical task/episode/memory results for identical scenarios |

### Axis B — outcome of a designated step (paired with one always-succeeding required step)

| ID | Outcome driver (black-box) | Expected (normative) |
|---|---|---|
| O1 success | `filesystem.read` existing file, `schema_keys[content]` | task COMPLETED (control) |
| O2 exec failure | read missing file | required: task FAILED; optional: task COMPLETED, step represented as failed |
| O3 verification failure | read ok, `schema_keys[__nope__]` | as O2 (verification.failed events preserved) |
| O4 skip | pre-skipped step + `skipped_reason` (guidance-shaped) | required: **non-success** (Issue #45 "required skipped work must reach an immediate durable non-success goal state"); optional: COMPLETED, not-done represented |
| O5 denial | `filesystem:write` under read-only policy | required: task FAILED + `permission.denied` correlated to the step + episode "denied"; optional: denial explicit, action never executed, required success not erased |
| O6 approval-pending | write under `risk_approve={"high"}` + `PendingApprovalHandler` | task AWAITING_APPROVAL; goal BLOCKED(`approval_pending`); repeat idempotent; no episode for non-terminal |
| O7 unverifiable | `exists` policy on error-shaped observation (probe-verified driver) | required: non-success; classification recorded (baseline classifies as exec failure — recorded, not asserted away) |

### Axis C — execution mode

- M1 `run_task` path (`execute_goal` submit→create→run)
- M2 `run_goal` long-horizon path (blockers, replans)
- M3 repeated calls after terminal (bounded: **no growth in failed-task count**; success repeat idempotent)
- M4 re-run of a terminal task (ADR-040: no resurrection)
- M5 restart-separated (close engine, reopen same SQLite, resume/repeat; no duplicate `approval.requested`)
- M6 run_task vs run_goal verdict agreement for the same scenario

### Invariants checked per case

**I-series (hard consistency, whatever the tree's verdict policy):**
I1 task COMPLETED ⇔ every required step SUCCEEDED · I2 terminal event agrees with task row · I3 episode outcome
agrees with task status (completed/failed/denied; absent for non-terminal) · I4 episode step records agree with
task step statuses; not-done optional work is represented, never promoted · I5 memory never records achievability
for an unexecuted/failed step · I6 denial ⇒ effect did not happen (negative control) + legitimate op succeeds
(positive control) · I7 repeated calls are bounded/idempotent (no task-minting growth) · I8 restart preserves
status and does not duplicate coordination events.

**E-series (normative expectations from Issues #45/#61 + coordinator directives; divergence = finding):**
E1 required skip ⇒ non-success · E2 optional failure/skip does not erase verified required success · E3 optional
declarations D2≡D3 · E4 malformed values strictly rejected · E5 repeated invocations do not manufacture new
failed tasks · E6 optional denied/approval-pending explicitly represented (verdict deferred to Agent 3 tables
where ambiguous — recorded as CONFORMS / DIVERGES-REVIEW).

## 3. Baseline (non-canonical) execution — what the driver probe already shows on `main@77dad38`

Source: `baseline-seam-probe-2026-12-06.txt` (this directory). Verdicts below are **baseline / interim /
non-canonical** (Issue #77 rule 5) and are local evidence, **not CI**.

- D6 surface: `PlanStep` on main **rejects** `required=`/`optional=` kwargs entirely (TypeError) — the tree cannot
  express optionality at all; every step is legacy-required. D1–D5, D7–D12 and all optional cases (C07–C15) are
  therefore NOT RUN at baseline (surface absent), and "episode required/optional lists" do not exist in the
  episode model (list-surface check is NOT APPLICABLE, recorded).
- O1–O3/O5/O6 drivers verified behave as designed (task/episode/events agree; denial carries `permission.denied`;
  approval-pending blocks with a structured `approval_pending` blocker incl. resource fingerprint, repeat
  idempotent — positive control passes).
- **E1 divergence reproduced at baseline (finding):** a guidance-skipped step (which legacy-declares required)
  does **not** block completion — task=COMPLETED, episode=completed with `plan_summary` statuses
  `[succeeded, skipped]`.
- **E5 divergence reproduced at baseline (finding):** repeated `run_goal` after a required failure mints a **new
  failed task per call** (`[failed]` → `[failed, failed]`) and the goal stays `active` with **no blocker**.
- I3 agreement (the historical `task=failed` / `episode=completed` contradiction) is **NOT REPRODUCED** at
  baseline: task row and episode agree in all probe cases.

Full per-case verdicts: run the matrix (`run.sh` in this directory) → `baseline-main-77dad38-results.json`.

## 4. Later increments (dated notes; sections 1–3 are the original design record)

- **2026-12-06, candidate validation (Issue #77):** the block above is stale — the pin
  `5c505a413de8…` was published and validated; 32-node matrix (sha256 `39df6167…`),
  run label `candidate-5c505a4`: 24 PASS · 1 INCONCLUSIVE (D5) · 7 FAIL. Report:
  `fresh-agent-04-candidate-validation-5c505a4.md` (commit `62bcd2e`).
- **2026-12-06, Round 5 Phase A (Issue #78):** matrix v3 (34 nodes, sha256 `5e22f796…`)
  adds I9 (episode-list contract), I10 (completion-predicate agreement),
  C16 (end-to-end false completion via `optional="false"`) and M7 (restart-separated
  repetition). Run label `candidate-5c505a4-r5phaseA`: 25 PASS · 9 FAIL. Spec report:
  `fresh-agent-04-round5-phaseA-spec.md` (commit `ad36995`, AC-1..AC-6).
- **2026-12-07, Issue #79 P1 truth-table freeze:** matrix v4 (35 nodes, sha256
  `8f45f29dc13496ee8f463ec1ceae3995e9e430deee7a9111ff00cccab94e15a9`) adds
  `C17-required-fail-optional-fail` (PC-3 overcorrection guard: optional failure + required
  failure ⇒ fails for the required step, optional stays optional). Run label
  `candidate-5c505a4-r6p1truth` on frozen `5c505a4`: 26 PASS · 9 FAIL · D5 INCONCLUSIVE.
  Normative artifact: `fresh-agent-04-truth-table-declaration-outcome.md`
  (Tables 1–3 + positive controls PC-1..PC-4; ratification pending Agents 3/15/21).
  Positive controls: PC-1 valid optional failure = `C08`; PC-2 verified required success
  = `C01`; PC-4 zero-required fail-closed decision = `C13` (its record fails as F04-C3).
