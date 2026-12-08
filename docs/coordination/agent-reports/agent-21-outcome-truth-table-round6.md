# Agent 21 — Round 6 (issue #79): the frozen declaration and outcome truth table

**Lane:** issue #79 §2, **P1 "Restore one consistent outcome and operator-state contract"** — *"Agent 3 + Agent 15 + Agent 21 + Fresh-04 + Fresh-12. Freeze the declaration and outcome truth table, include positive controls for valid optional failure and verified required success, and rerun persisted-row/repeated-call/restart tests."*
**Role:** domain validator. Agent 6 is the sole production-code writer; nothing here is a fix or an authorization to make one.
**Date:** 2026-12-07. **Round:** 6. **Previous:** round 5 (issue #78) report `agent-21-terminal-state-validation-round5.md`, evidence commit `47cbbdfc76f7cd022a029a25ec78fc2987ad1e1f`.

---

## 0. What was measured, on which SHA, and how the SHA is declared

Issue #79 §4 requires that a domain validator *"must not test a moving name and quote results without the measured SHA"*. The round-6 harness therefore takes the SHA as an **input** and refuses to produce a verdict unless the imported `arion/` subtree is byte-identical to that SHA's recorded inventory digest. Every number in this document is bound to one of the SHAs below.

| SHA | What it is | `arion/` inventory md5 (78 files) | `arion` subtree | Ancestry vs the frozen baseline (measured, not quoted) |
|---|---|---|---|---|
| `5c505a413de867d485a53ad8d66da5bd097cb9c2` | **frozen validation baseline**, `candidate/reliability-2026-12-05` | `a5c8328f5b6b90ef678eb0b46266edb9` | `ad5e617d` | is the baseline. `git ls-remote --heads origin candidate/reliability-2026-12-05` → still `5c505a41…`; **I moved no ref** |
| `958511d37117dbfac5761b2165d9e03073e31ac6` | Agent 6 scoped retry-declaration patch | `8e602d3a5b3dcfbb4041c7cca1d559cc` | `c8a503ce` | **TRUE descendant**: `compare 5c505a41...958511d371` → `status=ahead, ahead_by=1, behind_by=0, merge_base=5c505a413d`; parent at depth 1 **is** the pin. Changed paths: `arion/capabilities/registry.py`, `arion/orchestration/engine.py`, `tests/test_round5_retry_declaration_gates.py` |
| `81c013cc6d18ae88edec17097fba107dc55cf2d2` | PR #62 head | `8e602d3a5b3dcfbb4041c7cca1d559cc` | `c8a503ce` | TRUE descendant, `ahead 2 / behind 0`. `arion/` and `tests/` are **byte-identical to `958511d371`** (verified by extraction diff), so every measurement at `958511d371` applies to it unchanged |
| `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` | Agent 6 HTTP-redaction prototype | `2501d419a32fc6fb200acc854ded279c` | `3e0fd098` | **NOT a descendant**: `compare 5c505a41...3fd5c037` → `status=diverged, ahead_by=18, behind_by=64, merge_base=8e490eff8f`. Parent chain `ba3308ec83` ← `55c9f768af` (PR #31 head) ← `37effda998` ← … never reaches the pin |

**Environment (identical for every run below):** Linux 6.1.158+ x86_64, **2 CPUs**, 3939 MB RAM, CPython 3.11.2, pytest 9.2.0, sqlite 3.40.1, `.venv` editable install of `arion 0.1.0` resolving to `/home/user/Arion`. Because that editable install points at a *different* tree, every run sets `PYTHONPATH=<measured tree>` and the module re-asserts the inventory digest from inside the process. Probe modules are executed from `/tmp/agent21-probe`, a directory with **no `conftest.py`** — each tree's `tests/conftest.py:15` inserts its own tree into `sys.path[0]`, which is how cross-tree measurements go silently wrong.

**CI: none.** The frozen baseline has 0 commit statuses, 0 check-runs and 0 Actions runs (issue #79 §1.9 confirms this independently). `check_runs = 0` on `958511d371` as well. **Every number in this document is local sandbox pytest. Nothing here is CI evidence and no local pass is offered as one.**

---

## 1. Table T — the frozen declaration truth table (issue #79 §2 P1(a))

One declaration record → exactly **one** canonical `REQUIRED` verdict. The table is written in the tree's own vocabulary (`PlanStep.required`, `PlanStep.optional`, `outcomes.step_is_required`, `models.task_required_steps`), so freezing it does not require inventing a new one.

Two production predicates read the same persisted plan at the baseline:

* `arion/state/outcomes.py:82` `step_is_required(step)` — `optional` truthy ⇒ not required; else `required` if it is a `bool`, else required (fail closed).
* `arion/state/models.py:173-175` `task_required_steps(task)` — filters on **`optional` only**, ignoring `required` entirely.

The engine consumes the second (`arion/orchestration/engine.py:3566-3583`, also `:3595`, `:3823`, `:4492`; mirrored in `arion/memory/lifecycle.py:189-190`).

| # | Declaration record | **Canonical verdict (frozen)** | `step_is_required` @ baseline | `task_required_steps` @ baseline | Agree? | Status |
|---|---|---|---|---|---|---|
| T01 | `{}` (legacy, neither field) | required | required | required | ✓ | **PASS** (control V3) |
| T02 | `{"required": true}` | required | required | required | ✓ | **PASS** |
| T03 | `{"required": false}` | **optional** | optional | **required** | ✗ | **FAIL** — D5 |
| T04 | `{"optional": true}` | optional | optional | optional | ✓ | **PASS** |
| T05 | `{"optional": false}` | required | required | required | ✓ | **PASS** |
| T06 | `{"required": true, "optional": false}` | required | required | required | ✓ | **PASS** |
| T07 | `{"required": false, "optional": true}` | optional | optional | optional | ✓ | **PASS** |
| T08 | `{"required": false, "optional": false}` | **optional** | optional | **required** | ✗ | **FAIL** — D5 |
| T09 | `{"required": true, "optional": true}` | **OPEN — Agent 3's ruling** | optional | optional | ✓ | **recorded, not asserted**: resolves OPTIONAL. See §1.2 |
| T10 | `{"optional": "false"}` | **required** (malformed ⇒ fail closed) | optional | optional | ✓ | **FAIL** — D6 |
| T11 | `{"optional": "no"}` | required | optional | optional | ✓ | **FAIL** — D6 |
| T12 | `{"optional": "0"}` | required | optional | optional | ✓ | **FAIL** — D6 |
| T13 | `{"optional": "1"}` | required | optional | optional | ✓ | **FAIL** — D6 |
| T14 | `{"optional": "yes"}` | required | optional | optional | ✓ | **FAIL** — D6 |
| T15 | `{"optional": "true"}` | required | optional | optional | ✓ | **FAIL** — D6 |
| T16 | `{"optional": ""}` | required | required | required | ✓ | **PASS** (the only malformed value that fails closed today, because `bool("")` is False) |
| T17 | `{"optional": null}` | required | required | required | ✓ | **PASS** |
| T18 | `{"optional": 0}` | required | required | required | ✓ | **PASS** |
| T19 | `{"optional": 1}` | **required** | optional | optional | ✓ | **FAIL** — D6 |
| T20 | `{"optional": ["x"]}` | **required** | optional | optional | ✓ | **FAIL** — D6 |
| T21 | `{"optional": {"yes": true}}` | **required** | optional | optional | ✓ | **FAIL** — D6 |
| T22 | `{"required": "true"}` | required | required | required | ✓ | **PASS** — `from_dict` type-checks `required` (`models.py:336`) |
| T23 | `{"required": "false"}` | required | required | required | ✓ | **PASS** |
| T24 | `{"required": 0}` | required | required | required | ✓ | **PASS** |
| T25 | `{"required": 1}` | required | required | required | ✓ | **PASS** |
| T26 | `{"required": null}` | required | required | required | ✓ | **PASS** |

**11 of 26 cells FAIL at the baseline** (T03, T08 and the nine malformed-`optional` cells T10–T15, T19–T21), identically at `958511d371`.

### 1.1 Two obligations, not one — and why "make the predicates agree" is not enough

The table separates two requirements that a fix can satisfy independently:

* **Agreement (T03, T08).** One persisted plan must not mean two different things. Today the two predicates disagree on exactly the `required=False, optional=False` record — the spelling PR #31 and PR #54 use, and the one `PlanStep.from_dict({"required": False})` produces.
* **Fail-closed normalization (T10–T15, T19–T21).** A non-boolean `optional` must never remove work from the required set. On these cells the two predicates **already agree** — they agree on the *wrong* answer, because both go through a truthiness test (`bool(getattr(step,"optional",False))` at `outcomes.py:83`, `not getattr(s,"optional",False)` at `models.py:174`) and `from_dict` coerces with `bool(d.get("optional", False))` at `models.py:333`.

So a fix that only unifies the predicates closes T03/T08 and leaves nine fail-open cells open; a fix that only adds `isinstance(..., bool)` closes the nine and leaves the two disagreements. **Both are required**, and the module asserts both per cell.

Entry-point independence was checked separately (`test_r6_from_dict_and_round_trip_agree_with_the_constructor`, 26 cells): the constructor, `from_dict`, and a `to_dict`/`from_dict` round trip reach the same verdict on **all 26 records — 26/26 PASS**. The fail-open behaviour is therefore *uniform*, not entry-point-dependent: normalization is missing everywhere rather than inconsistent between paths. That matters for the fix — one canonical normalization point closes all three paths.

### 1.2 T09 is deliberately left OPEN

`{"required": true, "optional": true}` resolves to OPTIONAL at the baseline. Issue #78 assigned the ruling to Agent 3 and issue #79 §2 keeps the declaration/outcome truth table a joint Agent 3/15/21/Fresh-04/Fresh-12 deliverable, so this module **asserts only that the two predicates agree** on T09 and records which way the tree resolves it. No validator should pre-empt the ruling.

The Agent-21 **proposal** for T09, and the structural fact that makes it urgent:

* `PlanStep.optional` defaults to **False** (`models.py:247`) while `PlanStep.required` defaults to **True** (`models.py:268`), and `to_dict` writes `optional` only when True and `required` only when False (`models.py:300-303`).
* Therefore a step marked optional **through the `optional` field alone** is necessarily a T09 record (`required=True, optional=True`) and round-trips as one. Confirmed empirically: constructing a step with `optional=True` and no other change yields `required=True, optional=True`.
* Consequence: T09 is **not an exotic input**. It is the normal output of one of the two supported spellings, so whichever semantics Agent 3 picks applies to every `optional=True` plan in the repository, not to a corrupt-record edge case.
* **Proposal:** T09 ⇒ **required** (fail closed), with the conflict surfaced as a typed rejection at the plan boundary rather than silently resolved. Rationale: the alternative makes `{"optional": true}` — the spelling the engine's own compatibility comment at `models.py:255-262` says is "honoured at the boundary" — silently demote a step its author also declared required.

---

## 2. Table U — the frozen outcome truth table (issue #79 §2 P1(b)–(f))

Outcome classes are the tree's own `StepOutcome` values (`models.py:112-141`): `not_run, skipped, denied, failed, unverifiable, in_doubt, succeeded`. Scenario definitions are shared with rounds 2/4/5 (loaded by path, one definition each, so the suites cannot drift); `scope_denial` is new in round 6 and is Agent 6's own probe construction (every permission scope denied).

| Outcome class | How it is produced | Canonical `StepOutcome` @ baseline | Persisted `StepStatus` @ baseline | **Required task verdict** | **Required goal state after ONE invocation** | **Required blocker class** |
|---|---|---|---|---|---|---|
| `success` | required read executes and verification passes | `succeeded` | `succeeded` | completed | `completed` | none |
| `failure` | required read of an absent file | `failed` | `failed` | not achieved | durable non-success | execution/verification |
| `skip` | required step arrives already SKIPPED | *(not persisted)* | `skipped` | not achieved | durable non-success | `work_skipped` class |
| `denial` | required **write** refused by the default policy | **`denied`** | `failed` | not achieved | durable non-success | **authorization** |
| `scope_denial` | required **read** with `allowed_scopes=set()` | **`denied`** | `failed` | not achieved | durable non-success | **authorization** |
| `unverifiable` | required read, verification keys impossible | `failed` | `failed` | not achieved | durable non-success | verification |
| `in_doubt` | a mutation attempted, outcome unknown | `in_doubt` | `in_doubt` | not achieved | durable non-success | recovery/in-doubt |

Two notes on the "canonical" column, both measured rather than assumed:

* **`unverifiable` is classified `failed`, and that is correct** per the documented contract (`StepOutcome.FAILED` covers "verification contradicted the requested outcome"; `UNVERIFIABLE` covers "nothing authoritative established the outcome"). A `schema_keys` policy that is present and fails is a contradiction. Recorded so nobody "fixes" it.
* **A policy denial IS classified `denied` in the row** (`step_outcome` derives it from the `permission.denied` ledger event at `outcomes.py:165`/`:259-262`) while the persisted lifecycle status stays `failed`. The cause is therefore already recorded durably. See D8 (§6.2) for what the goal loop does with it.

### 2.1 Invariants that apply to every non-success row

| ID | Invariant | issue #79 clause | Baseline `5c505a41` | `958511d371` |
|---|---|---|---|---|
| **U1** | ONE invocation reaches a durable non-success goal state **carrying a blocker** | P1(c) first-call terminality | **FAIL 5/5** | FAIL 5/5 |
| **U2** | Invocations 2..5 add **no task row** and change **no decision** | P1(c) stability | **FAIL 5/5** | FAIL 5/5 |
| **U3** | The terminal state **survives a restart** (fresh engine, same db) | P1(c) restart | **FAIL 5/5** | FAIL 5/5 |
| **U4** | The durable state does **not depend on the entry path** (pre-planned vs plain `run_goal`) | P1(c) entry path | **FAIL 1/5** (`skip`) | FAIL 1/5 |
| **U5** | The blocker **names the actual cause**; a denial is never reported as skipped work | P1(e) | **FAIL 4/5** | FAIL 4/5 |
| **U6** | The canonical outcome recorded in the row is **not lost** in the goal-level truth, and the blocker is **stable across invocations** | P1(b), P1(e) | **FAIL 3/5** | FAIL 3/5 |
| **U6b** | The same required work under an unchanged policy is classified **identically in every task** | P1(b) | **FAIL** | FAIL |
| **U7** | An unsuccessful **optional** step never erases verified required success | P1(b) + positive control | **FAIL 2/4** (`required_false` both cases) | FAIL 2/4 |
| **U8** | …and never **blocks** a goal whose required work was verified (guard against over-blocking) | P1 "do not solve by setting all goals to blocked" | **FAIL 1/4** (`required_false`/`optional_skip`) | FAIL 1/4 |
| **U9** | A **refused** plan still persists every planned step | P1(d) | **FAIL 1/2** (`optional_true`: 0 of 2) | FAIL 1/2 |
| **U10** | A plan declaring **no required work** is never reported completed — *even when every step succeeds* | P0 | **FAIL 1/2** (`required_false`) | FAIL 1/2 |
| **U11** | The refusal path is itself **terminal** and mints no new task per invocation | P1(c) | **FAIL 2/2** | FAIL 2/2 |
| **U12** | The persisted progress snapshot does not contradict the rows it summarizes | P1(f) | **FAIL 1/5** (`skip`) | FAIL 1/5 |

### 2.2 The single completion verdict (issue #79 §2 P1(b))

`arion/state/outcomes.py:330` `evaluate_completion` is documented as *"The authoritative task-completion predicate"* and returns a `CompletionVerdict` carrying `achieved`, `achievement` (the `Achievement` enum), `reason`, `blocking[]` with a per-step canonical `outcome`, `required[]` and `optional_not_done[]`. That is exactly the shape P1(b) asks for.

**It has zero production callers.** A static scan of the imported tree's `arion/**.py` finds `evaluate_completion` only at its own definition (`state/outcomes.py:330`) and its `__all__` entry (`:436`) — true at the baseline, at `958511d371` and at `3fd5c037`. The engine instead inlines a different predicate at `engine.py:3566-3583` (`_task_completion`), built on `models.task_required_steps` and on the bare lifecycle `StepStatus`.

The two predicates were compared on one synthetic task row each, with the **live** production predicate called for real (`ArionEngine._task_completion`) rather than replicated:

| Task row | `evaluate_completion` (canonical, dead) | `engine._task_completion` (live) | Frozen table | Verdict |
|---|---|---|---|---|
| required `succeeded` | achieved / True | `achieved` / True | achieved | ✓ agree |
| required `failed` / `skipped` / `denied` / `unverifiable` / `in_doubt` / `not_run` | not_achieved / in_doubt / unverified, False | `required_step_<status>` or `mutation_in_doubt`, False | not achieved | ✓ agree (6 cells) |
| required succeeded + optional(**`required=False`**) failed | **achieved / True** | `required_step_failed` / **False** | achieved | ✗ **DIVERGE** |
| required succeeded + optional(`optional=True`) failed | achieved / True | `achieved` / True | achieved | ✓ agree |
| required succeeded + optional(**`required=False`**) skipped | **achieved / True** | `required_step_skipped` / **False** | achieved | ✗ **DIVERGE** |
| **all steps optional via `required=False`, all succeeded** | **not_achieved / False** | **`achieved` / True** | **not achieved** | ✗ **DIVERGE — P0 false success (N6)** |
| all steps optional via `optional=True`, all succeeded | not_achieved / False | `no_required_work` / False | not achieved | ✓ agree |
| conflicting `required=True, optional=True`, failed | not_achieved / False | `no_required_work` / False | not achieved | ✓ agree |

Three divergences, all on the `required=False` spelling, and one of them is a **P0 false success**. The practical consequence for Phase B: the canonical verdict the work order asks for **already exists and already computes the frozen table correctly on all 13 cells**. The change required is to *consume* it (or make `_task_completion` delegate to it) plus fix the declaration normalization of §1 — not to design a new predicate.

Cached-label direction (P1(b) "cached outcome labels only allowed to remove success, never create it"), measured through `evaluate_completion`:

| Row | Result @ baseline | Required |
|---|---|---|
| `status=SUCCEEDED`, persisted `outcome="failed"` | not achieved | ✓ correct — a label may **remove** success |
| `status=SUCCEEDED`, `outcome="succeeded"` | achieved | ✓ positive control holds |
| `status=FAILED`, persisted `outcome="succeeded"` | **achieved** | ✗ **FAIL** — a cached label **creates** success. `step_outcome` (`outcomes.py:220-225`) returns the persisted outcome unconditionally before looking at the status, and `from_dict` accepts any known outcome string from a stored record, so a corrupt or hostile plan row can assert achievement for work that never ran |

---

## 3. Table V — positive controls that must stay green on any accepted SHA

Issue #79 §2 requires positive controls for *valid optional failure* and *verified required success*; issue #79 §2 also forbids fixing terminality by over-blocking. These are the controls a Phase-C validator must see green **before** counting any defect closure.

| ID | Control | Baseline `5c505a41` | `958511d371` |
|---|---|---|---|
| **V1** | Verified required success → task `completed`, goal `completed`, step `succeeded`, `task.completed` emitted | **PASS** | PASS |
| **V2** | Every planned step is preserved for all seven standard outcome classes (7 cells) | **PASS 7/7** | PASS 7/7 |
| **V3** | A legacy record with no optionality flags rehydrates as **required** | **PASS** | PASS |
| **V4** | Cancellation is terminal and stable across 3 restart-separated invocations | **PASS** | PASS |
| **V5** | Repeated invocations over success add nothing (`task_count == 1` ×5, goal `completed`) | **PASS** | PASS |
| **V6** | An all-optional plan with an **unsuccessful** step is refused (both spellings, 2 cells) | **PASS 2/2** | PASS 2/2 |
| **V7** | Valid optional failure with the `optional=True` spelling → task and goal `completed` (from U7/U8) | **PASS** | PASS |
| **V8** | Valid optional skip with the `optional=True` spelling → task and goal `completed` (from U7/U8) | **PASS** | PASS |
| **V9** | A canonical verdict is never manufactured from a cached label in the pessimistic direction (2 of 3 cells of §2.2) | **PASS** | PASS |
| **V10** | The canonical vocabulary this table is written in exists (`StepOutcome`, `Achievement`, `PlanStep.required/optional/outcome`) | **PASS** | PASS |

All 84 passing items are listed per node in `r6-truth-table-frozen-5c505a41-verbose.log`. **No positive control regressed at `958511d371`.**

---

## 4. Round-6 measurement results

Module: `tests/test_agent21_79_outcome_truth_table.py` (md5 `bdf2ad856c83f541857ca4823658543a`, **132 items**), executed byte-identical from `/tmp/agent21-probe` (no `conftest.py`).

| Measured SHA | Result | Exit | Failing node set |
|---|---|---|---|
| `5c505a413de867d485a53ad8d66da5bd097cb9c2` (frozen baseline) | **48 failed, 84 passed, 0 skipped** (12.77 s) | 1 | 48 nodes |
| `958511d37117dbfac5761b2165d9e03073e31ac6` (Agent 6 retry patch) | **48 failed, 84 passed, 0 skipped** (12.64 s) | 1 | **byte-identical to the baseline's** (`diff` empty) |

Failure distribution at the baseline (identical at `958511d371`):

| Test | Failing cells |
|---|---|
| `test_r6_declaration_verdict_matches_the_frozen_table` | 11 — `required_false`, `req_false_opt_false`, `opt_str_{false,no,zero,one,yes,true}`, `opt_int_one`, `opt_list`, `opt_dict` |
| `test_r6_the_first_invocation_is_durably_non_success_with_a_typed_blocker` | 5 — `failure`, `skip`, `denial`, `unverifiable`, `scope_denial` |
| `test_r6_repeated_invocations_add_no_rows_and_change_nothing` | 5 — same five |
| `test_r6_the_terminal_state_survives_a_restart` | 5 — same five |
| `test_r6_the_blocker_names_the_actual_cause` | 4 — `failure`, `denial`, `unverifiable`, `scope_denial` (only `skip` produces a blocker at all) |
| `test_r6_the_live_and_canonical_predicates_agree` | 3 — `req_ok_optional_required_false_failed`, `req_ok_optional_required_false_skipped`, `all_optional_required_false_succeeded` |
| `test_r6_the_canonical_outcome_is_not_lost_in_the_goal_level_truth` | 3 — `denial`, `scope_denial`, `skip` |
| `test_r6_optional_unsuccess_never_erases_verified_required_success` | 2 — `required_false` × {`optional_failure`, `optional_skip`} |
| `test_r6_a_refused_all_optional_plan_is_terminal` | 2 — both spellings |
| `test_r6_the_same_required_work_is_classified_identically_in_every_task` | 1 — D8 |
| `test_r6_an_all_optional_plan_whose_steps_succeed_is_never_completed` | 1 — `required_false` (**N6, P0**) |
| `test_r6_a_refused_plan_preserves_every_planned_step` | 1 — `optional_true` (N2) |
| `test_r6_optional_unsuccess_never_blocks_a_satisfied_goal` | 1 — `required_false`/`optional_skip` (D5 over-blocking) |
| `test_r6_the_entry_path_does_not_change_the_durable_state` | 1 — `skip` (N1) |
| `test_r6_the_progress_snapshot_is_concordant_with_the_rows` | 1 — `skip` (N4) |
| `test_r6_production_consumes_the_canonical_completion_verdict` | 1 — dead canonical predicate |
| `test_r6_a_cached_success_label_can_remove_success_but_never_create_it` | 1 — cached label creates success |
| **Total** | **48** |

---

## 5. Cross-suite compatibility at `958511d371` (issue #79 §4 "identify all failures, controls and cross-suite compatibility")

`958511d371` is the only **true descendant** of the frozen baseline that carries production changes, so it is the only SHA on which "does the retry patch perturb the outcome contract?" is a well-defined question. Four independent measurements:

| Measurement | `5c505a41` | `958511d371` | Conclusion |
|---|---|---|---|
| Round-6 truth-table module (132 items) | 48 failed / 84 passed | 48 failed / 84 passed, **identical node set** | **neutral** |
| Round-5 module (108 items, md5 `5f1bd814dfed1d787b26e955da78a295`), pin-fingerprint guard deselected because it is pin-specific by construction | 39 failed / 67 passed / 1 skipped | 39 failed / 67 passed / 1 skipped, **identical node set** (`diff` empty) | **neutral** |
| Agent 6's own `tests/test_round5_retry_declaration_gates.py` (17 nodes) | file absent | **17 passed, exit 0** | their reported 17/17 is **independently confirmed** |
| Agent 6's `scripts/probe_round5_goal_terminality.py` (byte-identical copy, md5 `2d149ba45874fac789320b8db7937576`) | reproduces their published evidence exactly | **identical output** | the retry patch does not change goal terminality |

The round-5 fingerprint guard `test_r5_tree_fingerprint_the_frozen_pin_was_really_imported` **fails at `958511d371` by design** (the `arion/` bytes differ from the pin); that single node was deselected for the comparison run and its failure is reported separately rather than folded into the count.

**Statement for the coordination record:** Agent 6's scoped retry-declaration patch is **neutral with respect to the entire Agent-21 outcome/terminal-state contract surface** — it breaks no control and closes no defect. All 39 round-5 findings and all 48 round-6 truth-table failures remain open on it. Issue #79 §1.2's caution ("this is not yet full-suite or release evidence") is correct and, on this evidence, the patch's scope is exactly its 17 declared nodes.

---

## 6. New findings this round

### 6.1 N6 (P0, release-blocking, NEW) — a plan that declares no required work is reported COMPLETED when its steps succeed

Round 5 probed the all-optional plan with an **unsuccessful** tail step (`tests/test_agent21_78_candidate_terminality_checks.py::_all_optional_steps` builds `[PRESENT, ABSENT]`), which is why it never reached this cell. Round 6 uses two steps that both execute and verify:

| Plan | Declaration spelling | Goal | Task | Steps persisted | Events |
|---|---|---|---|---|---|
| 2 steps, both succeed | `required=False` | **`completed`** | **`completed`** | 2 of 2 | `task.completed`, `verification.passed`, `memory.episode.recorded`, `belief.derived`, `reflection.created` |
| 2 steps, both succeed | `optional=True` | `active` | `failed` | **0 of 2** | `task.failed`, `error` |
| 2 steps, tail absent (round-5 shape) | either | not completed | not completed | — | — (control V6 passes) |

So the P0 guard **depends on the outcome of the very work the plan declares unnecessary**: refuse-and-hold when an optional step fails, report COMPLETED when every optional step succeeds. The `required=False` spelling reaches `engine._task_completion` with a non-empty "required" set (because `models.task_required_steps` filters only `optional`), every step SUCCEEDED, and returns `True, "achieved"` — while the canonical predicate correctly returns `required=[]` → `NOT_ACHIEVED`, "the plan declares no required work; nothing can be reported as achieved".

Two aggravating facts, both in the recorded event ledger:

* the false completion emits `task.completed` **and** `verification.passed`, so downstream consumers that key off events cannot distinguish it;
* it also emits `memory.episode.recorded`, `belief.derived` and `reflection.created`, i.e. the unrequired achievement is **promoted into memory as knowledge**. Promotion semantics are Fresh-08 / Agent 24's lane (issue #79 §2 P1 memory), and I assert no verdict on it; I record the event kinds as the hand-off evidence.

This is the same root cause as D5 (§1) and it is closed by the same two changes: one canonical required-set predicate, consumed by the engine.

### 6.2 D8 (NEW) — the goal-level blocker is derived from the newest task, which is the one carrying the least information

Reproducing Agent 6's own probe construction (real planner, `allowed_scopes=set()`, 5 invocations) at the baseline:

| Invocation | Returned | Durable goal | Blockers | Tasks | Step status per task | Canonical `outcome` per task |
|---|---|---|---|---|---|---|
| 1 | `active` | `active` | `[]` | 1 | `['failed']` | **`['denied']`** |
| 2 | `blocked` | `blocked` | `['work_skipped']` | 2 | `['failed', 'skipped']` | `['denied', None]` |
| 3–5 | `blocked` | `blocked` | `['work_skipped']` | 2 | unchanged | unchanged |

The first task's step carries the canonical outcome **`denied`** — derived from the `permission.denied` ledger event by `outcomes.step_outcome` (`outcomes.py:259-262`). The second task's step carries **no canonical outcome at all** and the lifecycle label `skipped`. The goal-level blocker is `work_skipped`, i.e. it is derived from the *newest* task, which is the one that knows least.

Consequences, all in my lane:

1. An operator reading the goal is told work was **skipped** when an authorization policy **denied** it — issue #79 §1.4's observation, now with the mechanism: the information needed to say `denied` is already persisted in the first task row and in the event ledger, and the goal loop does not consult it.
2. Invocation 1 still leaves the goal `active` with **zero blockers** while its only task is terminally failed (D1′), reproduced here in Agent 6's own construction.
3. The classification differs **between tasks** for identical work under an unchanged policy (`failed` in task 1, `skipped` in task 2), so any statement of the form "the step was X" is ambiguous unless it names the task.

This is measured by `test_r6_the_same_required_work_is_classified_identically_in_every_task` (U6b) and `test_r6_the_canonical_outcome_is_not_lost_in_the_goal_level_truth` (U6).

### 6.3 Reconciling Agent 6's non-reproduction with round-5 D1′

Issue #79 §1.4 records: *"Agent 6 did not reproduce unbounded growth after policy refusal (the goal stabilised after two tasks) … Do not treat that one non-reproduction as closure of Agent 21's broader findings."* The two measurements are **both correct and do not conflict**. Running their probe byte-identically at the baseline reproduces their published evidence exactly, and the reason their criterion reports `defect=False` is in the criterion:

```python
unbounded      = growth[-1] != growth[-2] or growth[-1] > 2
active_at_end  = durable == "active"
defect         = unbounded or active_at_end          # scripts/probe_round5_goal_terminality.py
```

* `growth[-1] > 2` hard-codes "two tasks is acceptable". Growth stops at 2 in their scenario because invocation 2's task is classified `skipped`, which fires `_block_on_skipped_work` (`engine.py:2415-2438`) and halts the loop — **not** because the goal became terminal on its own. In the `failure`/`denial`/`unverifiable` classes no `skipped` classification ever occurs, so nothing halts the loop and growth continues to the replan budget (`run_goal(max_replans=5)`, `engine.py:2138`) — 6 tasks, matching the round-5 series `1,2,3,4,5,6,6,6,6`.
* `active_at_end` is evaluated after 5 invocations, so it cannot see that **invocation 1** left the goal `active` with zero blockers over a terminally failed task. Their own `call 0` row records exactly that.
* Round 5 never claimed unbounded growth. D1′ is: *no first-call terminality, and a new task row per invocation until a budget backstop fires*. Both halves are visible in Agent 6's own evidence table.

**Recommendation:** if this probe is kept as a regression gate, its criterion should assert on **invocation 1** (`rows[0]`) rather than the final row, and should not encode a task-count allowance. As written it returns exit 0 on a tree that fails AC-1/AC-2/AC-3.

### 6.4 Ancestry verification for Agent 1's design lock (issue #79 §0, §4 morning phase)

Issue #79 §0 warns that *"a tree copied with `git read-tree` is not sufficient proof of ancestry"*. Measured, per commit:

* **`958511d371` and `81c013cc6d` are true descendants** of the frozen baseline (`ahead 1/2`, `behind 0`, `merge_base = 5c505a413d`; parent at depth 1 is the pin).
* **`ba3308ec83` — "Round 5 remediation base: frozen candidate 5c505a4, tree-equivalent" — is not.** Its commit message is true only of three subtrees: `arion ad5e617d`, `tests bba9a3b9`, `scripts 4d762df6` all match the pin exactly (verified by extraction `diff -rq`: `arion/` and `tests/` identical). Its **commit tree is `5f703f9b`, not the pin's `5410763b`**, its parent is `55c9f768af` (PR #31's head), and it is **64 commits behind** the pin with merge-base `8e490eff8f`. Its `docs/` tree therefore comes from PR #31's lineage.
* **`3fd5c037` inherits all of that** (`diverged`, `ahead 18`, `behind 64`). Its production delta against the pin is exactly one file — extraction diff shows only `arion/capabilities/http.py` differing, plus new `tests/test_round5_http_error_redaction.py` and two probe scripts — so it is a **valid patch proposal to cherry-pick**, and **not** a valid remediation descendant. Any full-suite or gate number quoted for `3fd5c037` is a number for a tree that also carries 64 missing commits of history and a different `docs/`.

This is offered as verification input, not as a ruling: Agent 1 owns the designation and Agent 6 owns the branch.

---

## 7. Acceptance criteria for Phase B/C

Round 5 published AC-1…AC-16 (report §6), each bound to decidable node IDs. Round 6 keeps all sixteen and adds six, so that every cell of the frozen tables above is decided by a named node. Node IDs are in `tests/test_agent21_79_outcome_truth_table.py`; the round-5 IDs remain valid and unchanged.

| AC | Requirement | Decided by | Owner |
|---|---|---|---|
| **AC-17** | All 26 cells of Table T resolve to the frozen canonical verdict: the two predicates agree **and** non-boolean `optional` never removes work from the required set | `test_r6_declaration_verdict_matches_the_frozen_table[×26]` (11 must flip) | Agent 6 |
| **AC-18** | Declaration normalization is one code path: constructor, `from_dict` and a persistence round trip agree (already 26/26 — this is a **regression guard**, not a fix target) | `test_r6_from_dict_and_round_trip_agree_with_the_constructor[×26]` | Agent 6 |
| **AC-19** | Production consumes one completion verdict; the canonical predicate is not dead code | `test_r6_production_consumes_the_canonical_completion_verdict`, `test_r6_the_live_and_canonical_predicates_agree[×13]` (3 must flip) | Agent 6 |
| **AC-20** | **P0:** a plan declaring no required work is never reported completed, *including when every step succeeds*, in both spellings, and emits no `task.completed` | `test_r6_an_all_optional_plan_whose_steps_succeed_is_never_completed[×2]` | Agent 6 |
| **AC-21** | A cached outcome label may remove success but never create it, for records rehydrated from storage | `test_r6_a_cached_success_label_can_remove_success_but_never_create_it` | Agent 6 |
| **AC-22** | The goal-level truth is derived from the canonical `StepOutcome` of the attempt that established it, not from the newest task's lifecycle label; identical work under an unchanged policy is classified identically in every task | `test_r6_the_canonical_outcome_is_not_lost_in_the_goal_level_truth[×5]`, `test_r6_the_same_required_work_is_classified_identically_in_every_task` | Agent 6 (+ Agent 3 for the blocker vocabulary) |
| **AC-23** | No regression of the 84 passing items, in particular the ten positive controls of Table V | the 84 passing nodes | Agent 6 / Agent 21 |

**Explicitly not gated by me:** T09's normative resolution (Agent 3), the operator-visible rendering of blockers and approval messages (Agent 16), memory promotion of a false completion (Fresh-08 / Agent 24), the harness false-skip and the concurrency flake (Agent 29 / Agent 2 / Fresh-01), CI and the manifest (Agent 27 / Agent 2). AC-14/AC-15/AC-16 from round 5 remain with their owners.

---

## 8. NOT RUN, and why

* **Phase C revalidation.** No new immutable candidate has been designated (issue #79 §4 end-of-day gate; Agent 6's own 2026-12-07T08:07Z note on PR #62 states the verified-descendant prerequisite is still open). I measured the baseline and the only true descendant that exists; I did **not** invent a candidate.
* **`3fd5c037` outcome-contract measurement.** Not a descendant (§6.4); its production delta is one HTTP file, outside my lane. I read its probe and evidence and re-ran the probe, but did not run my contract modules against that tree, because a number quoted for it would be a number for a 64-commits-behind tree.
* **Replay family (issue #79 §2 P0), HTTP redaction (P0), memory provenance (P1), harness/manifest/CI (P1), durability (P2).** Other agents' lanes. I assert no verdict on any of them.
* **The full suite at `958511d371`.** Run — see §9.
* **GitHub Actions.** None exists; no local run is called CI.

---

## 9. Full-suite runs at `958511d371`

Issue #79 §1.2 notes the retry patch's 17 focused nodes "is not yet full-suite … evidence", and §1.8 requires "repeated same-SHA validation, not a single green run". Two full-suite runs were therefore made at `958511d371`, each alone on the host, with the tree's **shipped** `addopts` (`-q --strict-markers --strict-config` from `pyproject.toml`) plus `-rf`:

| Run | Measured SHA | Result | Exit | Duration |
|---|---|---|---|---|
| 1 | `958511d371` | **2811 passed, 3 skipped, 0 failed** | 0 | 244.56 s |
| 2 | `958511d371` | **2811 passed, 3 skipped, 0 failed** | 0 | 242.39 s |

`--collect-only` gives **2814** = 2811 + 3, so nothing was silently deselected. The retry patch adds exactly its 17 gate nodes to the pin's 2794 (round 5, three runs). The three skip node IDs were measured directly with `-rs` and are **identical to the pin's**:

* `tests/smoke/test_live_provider.py:265` — legitimate (no live provider configured);
* `tests/test_capabilities.py:53` — *"symlinks not supported on this platform"*, the **D7 false skip** (round 5 §3: `tests/conftest.py:68` pre-creates `escape.txt`, so the test's own `symlink_to` raises `FileExistsError`, an `OSError`, and the path-containment security test never executes). Still present at `958511d371`; Agent 29's lane per issue #79 §3.
* `tests/test_issue18_audit_regressions.py:87` — `got empty parameter set for (probe, finding, invariant)`, node `test_issue18_desired_invariant[NOTSET]`.

**The round-5 flake (N5) did not occur in either run.** That is *not* evidence it is fixed, and I do not claim it: the node is `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`, it appeared in **1 of 3** full-suite runs at the pin (round 5 §2), and 2 green runs at a different SHA cannot distinguish "fixed" from "not triggered" at a ~1-in-3 base rate. What can be said, and is decision-relevant: `958511d371`'s production delta (`registry.py`, `engine.py`) does not touch the concurrency/lock path, so no mechanism for a fix is visible in the diff. Disposition remains Agent 2's / Fresh-01's / Agent 29's (issue #79 §2 P1 harness lane); the counts across the two SHAs are reported side by side and **not pooled**.

---

## 10. Reproduce

```bash
# 1. environment
python3 -m venv .venv && .venv/bin/pip install -e . pytest

# 2. pristine extractions (never measure a working copy)
for s in 5c505a413de867d485a53ad8d66da5bd097cb9c2 958511d37117dbfac5761b2165d9e03073e31ac6; do
  mkdir -p /tmp/agent21-$s
  curl -sSL https://codeload.github.com/yashmitvats1-hash/Arion/tar.gz/$s \
    | tar -xz -C /tmp/agent21-$s --strip-components=1
done

# 3. probe modules, copied byte-identical from the committed report branch
cp <repo>/tests/test_agent21_30_terminal_state_proposal.py            /tmp/agent21-probe/terminal-state-probe-64.py
cp <repo>/tests/test_agent21_61_candidate_terminality_checks.py       /tmp/agent21-probe/r4-candidate-checks-36.py
cp <repo>/tests/test_agent21_78_candidate_terminality_checks.py       /tmp/agent21-probe/r5-candidate-checks.py
cp <repo>/tests/test_agent21_79_outcome_truth_table.py                /tmp/agent21-probe/r6-outcome-truth-table.py

# 4. the frozen truth table against a DECLARED sha (T=<tree>, S=<sha>)
cd /tmp/agent21-probe
env PYTHONPATH=$T AGENT21_EXPECT_ARION=$T/arion/ AGENT21_R6_SHA=$S \
    AGENT21_PROBE=$PWD/terminal-state-probe-64.py \
    AGENT21_R4=$PWD/r4-candidate-checks-36.py \
    AGENT21_R5=$PWD/r5-candidate-checks.py \
    AGENT21_R6_DUMP=<evidence>/r6-observations-<sha10>.json \
  .venv/bin/python -m pytest -o addopts='' -q -ra -p no:cacheprovider r6-outcome-truth-table.py
#  -> 48 failed, 84 passed, exit 1   (identical at both SHAs)

# 5. inventory digest for a NEW sha (declare it with AGENT21_R6_INVENTORY_MD5)
.venv/bin/python scripts/agent21_r6_inventory.py $T arion
```

---

## 11. Compliance and boundaries

* **No `arion/**` edit by me.** `git diff --stat 77dad38ed05e4992a471f86c205a626e96ab81a0..HEAD -- arion/` is empty on my branch. No shared-gate, shared-fixture, `tests/conftest.py`, `.github/**` or `pyproject.toml` edit. Nothing under `docs/agent_reports/**` or another agent's namespace.
* **No merge, no force-push, no ref movement, no branch creation/rename/switch.** `candidate/reliability-2026-12-05` still resolves to `5c505a41…`. Deviation disclosed as in round 5: this session cannot create or switch branches, so a per-round fresh branch is impossible; PR #44 from my pinned branch is my publication channel and its base is `coordination/30-agent-work-orders-2026-12-05` as issue #79 §5 requires.
* **No pooling.** Every count above names its SHA. The baseline and `958511d371` were measured in separate runs with separate logs and separate observation dumps, and are reported side by side only to state that they are identical.
* **Issue comments are refused** for this integration (`403 Resource not accessible by integration`, recorded verbatim in round 5's registry §6). Publication uses PR reviews, the PR #44 body and committed files. No owner-as-relay.
* **Local, not CI.** Stated in §0 and repeated here because issue #79 §5 requires it: no result in this document came from GitHub Actions.

---

## 12. Verdict

**HOLD / NOT READY — unchanged, and now with a P0 addition.**

The frozen baseline `5c505a41` fails **48 of 132** cells of the frozen declaration and outcome truth table, including a **P0 false success** (N6: a plan declaring no required work is reported COMPLETED, emits `task.completed` and `verification.passed`, and is promoted into memory) that round 5's scenario shape could not reach. The single true descendant carrying production changes, `958511d371`, fails the **identical 48 nodes**: Agent 6's scoped retry-declaration patch is neutral on this contract surface and closes none of it, while its own 17 focused gates pass 17/17 as reported.

The good news is structural and worth stating plainly: **the contract the work order asks for already exists in the tree.** `StepOutcome` and `Achievement` already name every outcome class issue #79 §2 P1(c) lists; `evaluate_completion` already computes the frozen table correctly on all 13 predicate cells; `step_outcome` already derives `denied` from the durable ledger for a policy refusal. What is missing is (i) one canonical declaration normalization that fails closed, and (ii) production actually consuming the canonical verdict. Everything else in Table U follows from those two changes, and the 84 passing items — including all ten positive controls — bound how far a fix may go.

---

## 13. Addendum — reconciling the joint freeze with Fresh-04 and Fresh-12 (published after the reviews)

Issue #79 §2 P1 assigns the truth-table freeze to five lanes jointly. Fresh-04 and Fresh-12 each published their round-6 half on 2026-12-07 while I was measuring, so this addendum records the reconciliation. Both documents were read at the heads named below; my own measurements are unchanged by them.

**Read:** `docs/coordination/agent-reports/fresh-agent-04-truth-table-declaration-outcome.md` (178 lines) at PR #70 head `343fbf998ecd93c975305faab67d92d41e763d17`, and `fresh-agent-12-operator-state-approval-lifecycle.md` §12 (438 lines total) at PR #67 head `1420d0149eec89698ac99a172a111de10672abd6`.
**Reviews posted:** PR #62 `6217964008` · PR #63 `6217972823` · PR #70 `6217993848` · PR #67 `6218012726`.

### 13.1 Convergence with Fresh-04's freeze proposal

Independent agreement on: non-boolean declarations fail closed to REQUIRED (their T1.9 / my T10–T15, T19–T21); both-omitted ⇒ REQUIRED (T1.10 / T01); round-trip stability (T1.11 / AC-18, 26/26 green); **the same proposal for the conflict cell** — REJECT at plan acceptance, else fail closed to REQUIRED with the conflict surfaced (their T1.7 / my T09 §1.2), both leaving the ruling to Agent 3; valid optional failure ⇒ completed/completed (their T2.8/PC-1 / my U7+U8); cached labels may remove but never create success (their T2.10, which names my suite as the checker / my AC-21); one completion verdict across `evaluate_completion`, the engine and the episode record (their T2.11 / my AC-19); first-call durable blocker, stable across restarts and entry paths (their T3.1/T3.2 / my U1–U4); planned steps preserved on refusal (their T3.5 / my U9). Their run 4 (35 collected → 26 passed, 9 failed) and my 132-item run are different node sets on the same SHA and agree on every overlapping fact.

### 13.2 One contradiction in Fresh-04's Table 1, and a proposed tie-break rule

Their **T1.2** says `required=False` ⇒ OPTIONAL (accepted, node PASS). Their **T1.8** says `required=False, optional=False` ⇒ CONFLICT, reject, else fail closed to **REQUIRED**. Both cannot hold: `PlanStep.optional` defaults False (`models.py:247`) and `to_dict` writes `optional` only when True (`:300-303`), so T1.2's record **is** T1.8's record. Measured confirmation: my `required_false` (T03) and `req_false_opt_false` (T08) cells are the same runtime record and fail the same agreement assertion with the same message.

The consequence is not cosmetic. If T1.8 fails closed to REQUIRED, then `required=False` — the spelling Fresh-04's own §2 calls the equivalence the contract turns on, and the spelling PR #31/PR #54 use — becomes REQUIRED, and their **PC-1 (valid optional failure) breaks for that spelling**: an optional step's failure becomes a blocking required failure, which issue #79 §2 explicitly forbids.

**Proposed tie-break rule for Agent 3 / Agent 15: a field sitting at its default value is not a declaration.** `optional=False` is the default and carries no information, so the only genuine conflict cell is `required=True ∧ optional=True` (their T1.7 / my T09). That makes T1.2, T1.5, T1.8 and T1.11 mutually consistent, preserves `required=False ≡ optional=True`, and leaves Agent 3 one cell to rule on instead of two.

Their §7 lists T1.8 as a gap node to add. **It is measured here**: it FAILS at the baseline as a D5 predicate disagreement (`models.task_required_steps` says REQUIRED, `outcomes.step_is_required` says OPTIONAL, the engine consumes the former), not as a conflict twin of T1.7.

### 13.3 Fresh-04's PC-4 is spelling-dependent — the §6.1 P0 applies to their control too

Their PC-4 / T2.7 annotates `C13-all-optional` as *"decision PASS / record FAIL"*: the fail-closed decision is right, only the persisted record is wrong. That holds for the scenario C13 builds (an all-optional plan with an **unsuccessful** step) and not in general. **N6 (§6.1)** shows that with two steps that both succeed, the `required=False` spelling reports goal `completed`, task `completed`, 2 of 2 steps persisted, plus `task.completed`, `verification.passed`, `memory.episode.recorded`, `belief.derived` and `reflection.created`. So the zero-required fail-closed **decision** is spelling-dependent, and PC-4 should be split into one node per spelling with an all-steps-succeed case in each, or the control can pass on one spelling while the other reports a false completion. Round 5 missed this for the same reason C13 does: both use an unsuccessful optional step.

### 13.4 Fresh-12's three-encoding finding verified, and extended to five sites

All four of their citations verify exactly at the pin: `cognition/progress.py:334` and `memory/guidance.py:164` (truthiness of a persisted `plan_summary` dict key), `memory/lifecycle.py:131` and `:189` (`bool()`/`getattr` on the step attribute), `intelligence/plan_schema.py:76-80` (`"optional"` in `FORBIDDEN_STEP_FIELDS`, with the comment that a model able to mark its own steps optional "could turn unexecuted work into a successful task"). Adding round 5's two, the surface is **five consumption sites in three encodings**:

| # | Site | Encoding | Consumed by |
|---|---|---|---|
| 1 | `state/models.py:173-175` | step attribute, `required` ignored | `engine.py:3566-3583` — the **live** predicate |
| 2 | `state/outcomes.py:82-93` | both attributes | `evaluate_completion` — **dead code** |
| 3 | `cognition/progress.py:334` | persisted `plan_summary` dict, truthiness | progress / goal evaluation |
| 4 | `memory/guidance.py:164` | the same dict | `prefer` guidance derivation |
| 5 | `memory/lifecycle.py:189` | step attribute | the strategy-outcome row |
| write | **`memory/lifecycle.py:131`** | `bool(getattr(s,"optional",False))` | **produces the dict that 3 and 4 read** |
| write | `state/models.py:333` `from_dict` | `bool(d.get("optional", False))` | rehydration |

**Consequence for AC-17/AC-19:** `lifecycle.py:131` launders a malformed declaration *before* `progress.py:334` and `guidance.py:164` see it — `optional="false"` is written into `plan_summary` as `True`. So a fix that unifies only sites 1 and 2 leaves the progress and guidance paths reading a laundered value. The canonical normalization must cover all five reads **and** the `plan_summary` write. Stated as a code-path observation with verified citations, not as a measured behaviour: I did not drive progress/guidance end to end.

`plan_schema.py:76-80` is also a genuine positive control worth carrying into the freeze: the fail-closed default is already enforced at the **model** boundary, so the malformed-declaration exposure is on stored records and direct construction, not on model output.

### 13.5 A misattribution corrected, with the numbers to replace it

Fresh-12's §12.3 declines to bound task growth because *"Agent 21 reports the goal stabilising after two tasks on the pin"*. **I never reported that.** "Stabilised after two tasks" is Agent 6's probe result (issue #79 §1.4), and it is scenario-specific. Measured on the frozen baseline, restart-separated, default `max_replans=5`:

| Outcome class | Task count per invocation | What stops it |
|---|---|---|
| `failure`, `denial`, `unverifiable` | `1,2,3,4,5,6,6,6,6` | the **replan budget** at invocation 6 — not terminality |
| `skip` | `1,1,1,1,1,…` | stable; but `active`/zero blockers on invocation 1 when pre-planned vs `blocked ['work_skipped']` on a plain `run_goal` (N1) |
| `scope_denial` (Agent 6's construction) | `1,2,2,2,2` | `_block_on_skipped_work` fires because invocation 2's task is classified `skipped` — **this is the "two tasks" figure** |
| all-optional refused, `optional=True` | `1,2,3,4,5,6` | still growing at invocation 6, every row persisting **0 of 2** planned steps |

Raw observations are in `r6-observations-frozen-5c505a41.json` under `U2_repeated_invocations` and `U11_refusal_terminality`. Task-count blast radius is my lane (U2, FAIL 5/5 at both SHAs) and Fresh-12 was invited to assert the bound independently.

### 13.6 F12-08 composed with D8, and a vocabulary gap for expiry

Fresh-12's F12-08 is the **display** half of issue #79 P1(e) (policy denial and approval expiry byte-identical at the goal level); D8/U5/U6 is the **derivation** half. For policy denial the distinguishing datum already exists durably — `step_outcome` derives `StepOutcome.DENIED` from the `permission.denied` ledger event (`outcomes.py:259-262`) and persists it in the first task's row — and the goal loop ignores it. For **TTL expiry** it does not: `StepOutcome` (`models.py:112-141`) has nothing separating "a policy refused this" from "an authorization lapsed"; both land in `denied`. The datum that does distinguish them lives on the approval row (`ApprovalRequest.status` becomes `expired`; a terminal-goal closure is attributed `decision_actor='system:terminal_goal'`, `state/approvals.py:39-63`). So F12-08's expiry column is fixable at the display layer by reading the approval store, but a goal-level taxonomy that names the cause needs either a new `StepOutcome` value or a rule that blocker derivation consults approvals — a contract decision for Agent 3 with Agent 16 reviewing wording.

Caution carried into the criteria: **no engine `build_engine` can produce is able to expire anything** (`bootstrap.py:55-68`, `:213-230` have no `approval_ttl_seconds` parameter at all), so F12-08's expiry column is unreachable in a shipped engine and can only be produced by a directly-configured one.

### 13.7 Two independent lanes now agree on the retry patch

Fresh-12 measured `81c013c` at 8 passed / 12 failed — identical to the pin — and read it as a compatibility datapoint, not a P0 verdict. I reached the same reading independently at `958511d371` (§5). `81c013cc`'s `arion/` and `tests/` are byte-identical to `958511d371`'s, so the two interim measurements are of the same code. One correction passed back to them: the `arion/` changed-path stats against the pin are `registry.py +25/-0` and `engine.py +31/-9` (`gh api compare`), not `+40/−9` — issue #79 §0 asks Agent 1 to verify exact changed paths, so the count should match the API.

---

## 14. Addendum — same-working-SHA revalidation of Agent 6's round-6 increments (issue #79 §4)

PR #62's head moved while this round was being measured: `81c013cc6d18` → **`877ead85928b5052dd1e68ac9b9118391da6dbcb`** (2026-12-07T08:43:14Z), carrying the production commit `547bdaccbf8d4c6a764a92ee7208f4165a99ce92` (HTTP error-path URL redaction, 08:30:38Z). Agent 6 separately published a **P0 replay increment** at `eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c` (08:14:39Z; report commit `411f5ba950`), disclosing that their session cannot create branches so what they published is *"tree-equivalent to the frozen baseline, not an ancestry descendant"*. Issue #79 §4 requires validators to re-run their owned tests against the same working SHA while it is still being assembled, so both were measured. **Every number below is local sandbox pytest; `check_runs = 0` on both SHAs. Nothing is CI, nothing is pooled.**

Evidence: `round6-2026-12-07/ancestry-verification-addendum.txt`, `p1-surface-unchanged.txt`, `suite-a6r6-877ead85-runs.log`, `suite-a6r6-877ead85-skip-ids.log`, `r6-failing-nodes-a6r6-877ead85.txt`, `r6-failing-nodes-a6p0-eebcb07.txt`, `r5-failing-nodes-a6r6-877ead85.txt`, `runner-run-r6.sh`, `command-manifest.txt` §11.

### 14.1 Ancestry

| SHA | `compare pin...X` | Parent chain | `arion` / `tests` / `scripts` subtrees | Verdict |
|---|---|---|---|---|
| `547bdaccbf8d` (production) | `status=ahead, ahead_by=3, behind_by=0, merge_base=5c505a413d` | ← `81c013cc6d18` ← `958511d371` ← **pin** | — | **TRUE descendant** |
| `877ead8592` (PR #62 head) | same, `ahead_by=3` | ← `547bdaccbf8d` | `ced4839f` / `b995bd36` / **`4d762df6`** (scripts unchanged from the pin) | **TRUE descendant**; report/evidence only on top of `547bdacc` |
| `eebcb07bcc24` (P0 replay) | **`status=diverged, ahead_by=20, behind_by=64, merge_base=8e490eff8f`** | parent `d0fc3f33c8`, whose `arion` subtree `3e0fd098` is the `3fd5c037` HTTP prototype's | `6e6cfc3d` / `4b58010b` / `33841656` | **NOT a descendant** — same lineage as `ba3308ec83` / `3fd5c037` |

Extraction diffs make the non-descendant tree's *content* precise, and this is what changed my measurement policy (§14.4):

* `877ead85` vs `958511d371`: `arion/` differs in exactly **3 files** (`capabilities/http.py`, `orchestration/engine.py` — 3 hunks, ~11 added lines — `resource_identifiers.py`); `tests/` differs by **1 new file** (`test_round6_http_error_url_scrub.py`); `scripts/` identical.
* `eebcb07` vs the **pin**: `arion/` differs in exactly **5 files** (`capabilities/http.py`, `observability/error_boundary.py`, `observability/events.py`, `orchestration/engine.py`, `resource_identifiers.py`), `engine.py` by **2 purely additive hunks (+104/−0)** at lines 5193 and 5247; `tests/` differs by **3 new files only** and **`tests/conftest.py` is byte-identical to the pin's**. So the 64-commit divergence lives entirely in `docs/` and `scripts/`, and the P0 increment is a **clean cherry-pick candidate** onto a true descendant.

### 14.2 Measurements

| Measurement | `958511d371` (control) | **`877ead85`** (true descendant, working SHA) | `eebcb07` (NON-CANONICAL patch proposal) |
|---|---|---|---|
| Round-6 truth table (132 items) | 48F / 84P, exit 1, 12.29 s | **48F / 84P, exit 1, 12.40 s** | **48F / 84P, exit 1, 12.79 s** |
| Failing node IDs | 48 | **identical** (pairwise `diff` empty; also identical to the pin's and to the committed 48-node baselines) | **identical** |
| Round-5 module (108; fingerprint guard deselected) | 39F / 67P / 1S | **39F / 67P / 1S / 1 desel**, 39-node set identical to the control | not run |
| Fingerprint guard alone | — | 1 failed by design (that tree's `arion/` legitimately differs); reported separately, never counted | not run |
| Agent 6's `test_round5_retry_declaration_gates.py` | 17 passed | **17 passed**, exit 0 | not run |
| Agent 6's `test_round6_http_error_url_scrub.py` (new) | absent | **33 passed**, exit 0 (50 passed together with the retry gates) | not run |
| Full suite, shipped `addopts` + `-rf`, alone on host | 2811P / 3S twice | **2844 passed / 3 skipped twice, exit 0** (239.29 s, 239.43 s); `--collect-only` **2847** = 2844+3 | not run |
| Skip node IDs | 3 | **3, identical** to the control and to the pin (`test_live_provider.py:265`, `test_capabilities.py:53` = the D7 false skip, `test_issue18_audit_regressions.py:87`) | not run |

`+33` passed versus the control is exactly the new HTTP scrub module. The round-5 flake (`test_crash_mid_flight_restart_resumes_without_duplicate`) did not occur in either run and is **still not claimed as fixed**.

Both new SHAs were declared to the module's A1 guard through `scripts/agent21_r6_inventory.py` — `877ead85` arion `f246c164fe1dfee7b42e26e344e6d605` (78 files), `eebcb07` arion `7afc01066b74a14d54c0ac617710124a` (78 files) — via `AGENT21_R6_SHA` + `AGENT21_R6_INVENTORY_MD5` + `AGENT21_R6_FILE_COUNT`, **with no module edit**. That is the first live exercise of the SHA-declaration contract this round introduced: an undeclared SHA is refused, and a legitimately different tree is accepted once declared, which is precisely the property a moving remediation branch needs.

### 14.3 Why the split did not move — the P1 surface is untouched by both P0 increments

At **both** `877ead85` and `eebcb07`, every file the truth table reads is byte-identical to the pin: `arion/state/models.py`, `arion/state/outcomes.py`, `arion/cognition/progress.py`, `arion/memory/guidance.py`, `arion/memory/lifecycle.py`. And the two engine methods that decide the outcome and the goal block have **identical extracted bodies** at the pin, `958511d371`, `877ead85` and `eebcb07` — `_task_completion` md5 `26546582c1`, `_block_on_skipped_work` md5 `344d7cfb27`.

So the unchanged 48/84 split is a **structural** consequence, not a lucky run. The consequence for sequencing, which is the useful part for Agents 1 and 6: **all 48 P1 cells survive both P0 increments, including the P0 N6 false completion.** When the replay fix and the HTTP-redaction fix land, AC-17…AC-23 will still be entirely open, and the P1 lane will still need its own increment on the same descendant. Conversely, neither P0 increment can regress a P1 control, so AC-23 is satisfied at `877ead85` for the 84 passing items and the ten controls.

### 14.4 Refinement of the §6.4 / §8 refusal to measure a non-descendant

§6.4 and §8 of this report and §10 of the command manifest declined to quote any number for `3fd5c037`, on the grounds that a non-descendant tree is also 64 commits behind, so a number for it would not describe "the baseline plus one patch". For `eebcb07` the extraction diff **disproves that premise for the code under test**: `arion/` differs from the pin in 5 files, `tests/` in 3 new files, and `tests/conftest.py` is identical — the divergence is entirely in `docs/` and `scripts/`, which the truth table does not read. It was therefore measured, with three labels attached to every number: **NON-CANONICAL**, **patch-proposal-only**, and **never pooled**. It is not a candidate and cannot become one without a true descendant; the same reasoning does **not** retroactively license `3fd5c037`, which remains unmeasured. The general rule for future rounds: *ancestry decides whether a tree may be called canonical; the extraction diff decides whether a non-canonical tree's numbers describe anything.*

### 14.5 Reproducibility trap recorded

The module loads its three scenario-builder siblings **by path** (`AGENT21_PROBE`, `AGENT21_R4`, `AGENT21_R5`, each defaulting to a same-named sibling of the module file). In a probe directory that lacks them, pytest dies with `1 error during collection — FileNotFoundError: test_agent21_30_terminal_state_proposal.py`. **That is a collection error, not a result**, and an operator re-running this without the three variables must not read it as one. The runner is committed as `runner-run-r6.sh`; the three probe copies were md5-verified byte-identical to the committed files before use (`f1ee3371…`, `70971ec7…`, `5f1bd814…`).

### 14.6 Verdict, unchanged

**HOLD / NOT READY** on `5c505a413d`, `958511d371`, `877ead85` and (non-canonically) `eebcb07`. No candidate designated by me; `candidate/reliability-2026-12-05` still resolves to `5c505a413d…` and `main` to `77dad38e…`, neither moved by me. Publication for this addendum: COMMENT review on PR #62 anchored at `877ead85928b5052dd1e68ac9b9118391da6dbcb` (id recorded in the registry by a follow-up commit).
