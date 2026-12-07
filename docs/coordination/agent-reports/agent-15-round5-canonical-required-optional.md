# Agent 15 — Round 5: Required/optional truth table on the frozen canonical candidate

**Agent:** 15 — Required/optional semantics
**Governing issue:** [#78 — Round 5: Reactivate original agents and Fresh validators](https://github.com/yashmitvats1-hash/Arion/issues/78) (supersedes #61/#45 as the active round; #61 canonical-validation obligation now EXECUTED)
**Prior authority:** [#61 — Round 4: canonical reliability candidate and same-SHA validation](https://github.com/yashmitvats1-hash/Arion/issues/61)
**Scope:** Report + uniquely named tests only. **No production code edits.** No PlanStep/engine/promotion changes.
**Role boundary:** Agent 6 = sole production writer; Agent 1 = integration/canonical authority; Agent 3 = outcome/promotion semantic authority; Agent 28 = release judge.

**Decision:** HOLD / NOT READY. One confirmed completion-predicate defect remains on the frozen SHA.

---

## 1. Frozen canonical state verified

| Item | Value |
|---|---|
| Canonical ref | `candidate/reliability-2026-12-05` |
| Frozen SHA | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** |
| vs `main` | **61 ahead / 0 behind** (matches issue #78 §1) |
| Base commit | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (ancestor of candidate: YES) |
| Top commit | `5c505a4 Merge candidate lineage: F10 child-import attestation (83f42ce) and evidence` |
| `arion/` files changed vs base | 31 |
| `authz.py` changed vs base | **NO** (unchanged) |

**Refresh record:** sandbox had reset HEAD to base `8e490ef` (shallow); recovered via `git fetch --unshallow` + `git fetch origin arena/dcdd596d-arion` + mixed `git reset FETCH_HEAD` to report HEAD `1a661b8379ec217db2503198ee249e2b4b9d4114`. Canonical ref was fetched and confirmed present; ref did **not** move during this task (frozen by issue #78).

**Canonical same-SHA validation status:** previously **NOT RUN** (branch unpublished). Now **RUN** on the frozen SHA. Issue #61 obligation satisfied.

---

## 2. Method

Isolated tree `/tmp/c5` extracted from `git archive origin/candidate/reliability-2026-12-05` (exact frozen SHA). Fresh Python venv, `pip install -e ".[dev]"`, `arion` imports clean. Agent 15 test files copied in; `a15req`/`a15cons`/`a15opt` markers added to the isolated tree's `pyproject.toml` only (frozen ref untouched). Tests are ordinary, zero xfail.

Commands (local only — **no GitHub Actions run exists**, per issue #78 §1):
- `pytest -m a15opt`
- `pytest -m a15cons`
- `pytest -m a15req`
- `pytest -m "a15req or a15cons or a15opt"`

---

## 3. Required/optional truth table — frozen canonical SHA `5c505a4`

### 3a. Suite results

| Suite | Tests | Result | Exit | Determinism |
|---|---|---|---|---|
| `a15opt` (optional authorization/addendum) | 19 | **2 failed / 17 passed** | 1 | 2F/17P ×3 runs |
| `a15cons` (consistency truth table) | 23 | **2 failed / 21 passed** | 1 | deterministic |
| `a15req` (required/optional proposal) | 17 | **3 failed / 13 passed / 1 skipped** | 1 | deterministic |
| **Combined** | **59** | **7 failed / 51 passed / 1 skipped** | **1** | — |

The single skipped node is an explicit self-skip, **not a pass**:
`tests/test_agent15_required_optional_proposal.py:695` — `C9 not exercised: no guidance skip occurred`.

### 3b. Truth-table rows (canonical SHA)

| Case | task | goal | progress | episode | required_flags | Verdict |
|---|---|---|---|---|---|---|
| required verified + optional **FAILED** | failed | active | 0.50 | failed | [T, F] | **DEFECT** — optional failure erased required success |
| required verified + optional **SKIP** | failed | blocked | 0.50 | failed | [T, F] | **DEFECT** — optional skip erased required success |
| required SKIP | (blocked/failed) | blocked/active | 0.00 | failed | [T] | PASS — required skip is never success |
| legacy row, no `required` flag | completed | blocked | 0.00 | failed | [T] (default True) | PASS — legacy defaults to required |
| legacy skipped row | (not completed) | blocked | — | failed | [T] | PASS — does not complete |
| CONTROL: all required verified | completed | completed | 1.00 | completed | [T, T] | PASS (positive control) |

`required_flags=[True, False]` on the optional rows confirms the canonical SHA **does** carry the explicit `required` field (unlike PR #30 where the field was absent and both defaulted True). The defect is **not** a missing flag; it is the **completion predicate**: a failed/skipped optional step still demotes the task/goal/episode instead of being scoped to the optional step.

### 3c. Legacy / malformed-row rules — CONFIRMED CORRECT on canonical

- `test_legacy_row_without_required_defaults_to_required` — PASS
- `test_legacy_skipped_row_does_not_complete` — PASS
- `test_required_flag_roundtrips` — PASS
- `test_required_skip_is_never_success` — PASS
- `test_optional_failure_is_scoped_to_the_optional_step` — PASS

Source anchor `arion/state/models.py`: `required: bool = True` (default), serialized only when `False` (lines 302–303), deserialized defaulting to `True` (line 336). Legacy/malformed rows fail closed to **required**.

---

## 4. Authorization / approval binding — NOT REPRODUCED (intact on canonical)

The issue #61 concern that optionality might weaken authorization or approval binding is **NOT REPRODUCED** on the frozen SHA. `arion/orchestration/authz.py` is **unchanged** on the canonical candidate. All 11 positive-control tests PASS:

- `test_a1_approval_fingerprint_is_identical_for_required_and_optional` — PASS (fingerprint identical; differing keys `set()`)
- `test_a2_terminal_task_cannot_be_rewound` — PASS (`TaskStateError: terminal task … is immutable (failed; fail closed)`)
- `test_a2_required_resource_retarget_after_approval_is_rejected` — PASS (F07b, required)
- `test_a3_optional_resource_retarget_after_approval_is_rejected` — PASS (F07b, **optional**)
- `test_a3_retarget_binding_is_the_same_for_required_and_optional` — PASS (approval bound to A.txt, retarget to B.txt rejected for both)
- `test_a4_optional_denial_is_explicit_not_a_silent_skip` — PASS
- `test_a4_optional_denial_emits_denial_evidence` — PASS
- `test_a5_optional_denial_mints_no_positive_knowledge` — PASS
- `test_a6_optional_awaiting_approval_is_not_success` — PASS
- `test_a6_awaiting_optional_step_is_not_marked_succeeded` — PASS
- `test_a8_control_genuine_required_write_completes_everywhere` — PASS (positive control)

**Verdict:** authorization path is intact. **RETAIN `authz.py` unchanged.** Do not change authorization/approval code — doing so risks regression with no benefit.

Optional denial and optional awaiting-approval remain **explicit and never success** on canonical (denial emits `approval.denied` + `task.failed`; awaiting emits `approval.queued` + `goal.approval.pending` and never marks the optional step succeeded).

---

## 5. Findings

- **A15-R5-1 CONFIRMED (open defect, canonical SHA):** Optional **SKIP** or **FAILED** still erases verified required success. Task → `failed`, goal → `active`/`blocked`, achievement → `NOT_ACHIEVED`, no positive episode, belief minted ("Skipped or unverified work is not success…"). All 7 combined-suite failures are this single completion-predicate defect. This is the same defect reported against PR #30 in round 4; the canonical candidate did **not** fix it.
- **A15-R5-2 NOT REPRODUCED:** Optionality does **not** weaken authorization or approval binding on the frozen SHA. F07b resource-retargeting rejected for required **and** optional identically. Terminal immutability enforced.
- **A15-R5-3 CONFIRMED:** Legacy/malformed rows without a `required` flag default to **required** and fail closed. Serialization only writes `required` when `False`.
- **A15-R5-4 CONFIRMED:** Optional denial and optional awaiting-approval are explicit, emit authoritative denial/queued evidence, and mint no positive knowledge.
- **A15-R5-5 NOT RUN:** Real GitHub Actions run on the frozen SHA. No `.github/` workflow exists; issue #78 §1 states the frozen SHA has **no commit status checks**. Local pytest runs are **not** CI.

---

## 6. Required production fix (Agent 6 only — Agent 15 does not edit)

**PORT AS REQUIREMENT**: one completion predicate must feed task status + goal state + episode outcome + memory promotion, such that a failed/skipped **optional** step is scoped to that step and does **not** demote a task whose **required** steps are all verified.

Recommended files (Agent 6, on a new remediation branch from the frozen SHA — never move the frozen ref):
- `arion/state/models.py` — required/optional step classification feeding one predicate.
- `arion/cognition/progress.py` — achievement must consider required steps only.
- `arion/orchestration/engine.py` — terminal/task writer must not fail the task on optional skip/failure.
- `arion/memory/lifecycle.py` — episode/promotion must not block positive required memory on optional failure.

**NOT `arion/orchestration/authz.py`** — retain unchanged (A15-R5-2).

Preserve the durable `work_skipped` blocker semantics for **required** skipped work; do not let the fix weaken required fail-closed behaviour.

---

## 7. Publication

- Issue comments remain blocked for this integration token (HTTP 403 `Resource not accessible by integration`). `gh issue comment 78` → `Message: Resource not accessible by integration`. Fallback used.
- Registry entry published to **PR #41 conversation**: [issuecomment-7475899679](https://github.com/yashmitvats1-hash/Arion/pull/41#issuecomment-7475899679)
- Registry file: `docs/coordination/agent-evidence/agent-15/issue78-registry-entry.md`
- Evidence: `docs/coordination/agent-evidence/agent-15/round5-canonical-suite-5c505a4.txt`
- Report commit: `a2892dc85b0919450ba15606d8e148b88b7e9e23`; final branch commit `ecf01f2ece620902661f71f936901c3e5abeff6c` on `arena/dcdd596d-arion` (PR #41, open/unmerged).

**Next action:** Agent 6 implements the completion-predicate fix on a new branch from `5c505a4`; Agent 1 freezes a new SHA; Agent 15 re-runs this truth table on that new SHA; Agent 27 provides a real Actions run; Agent 28 judges. Release remains **HOLD / NOT READY**.
