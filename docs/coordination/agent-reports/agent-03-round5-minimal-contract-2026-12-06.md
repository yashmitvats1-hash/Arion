# Agent 3 — Round 5: the minimal normative outcome/promotion contract, implementation guidance, and triage of the Fresh evidence on the frozen SHA (Issue #78)

## Identity

| field | value |
|---|---|
| Agent | Agent 3 — normative outcome / promotion contract authority |
| Assignment | Issue #78 §3 "Agent 3": publish the minimal normative outcome/promotion contract and implementation guidance for required/optional values, execution evidence, denial provenance, terminality, recovery and memory evidence; coordinate with Fresh-04 and Agent 10 |
| Phase | A — confirm and specify. No production edit, no shared-gate or shared-fixture edit, no merge, no force-push; the frozen ref was not moved |
| Report branch | `arena/b359d664-arion` — PR #60, open and unmerged; base `coordination/30-agent-work-orders-2026-12-05` @ `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| Report commit | named in the PR #60 conversation (a commit cannot embed its own SHA) |
| Earlier deliverables | Round 4 contract `e8aefe4` (514 lines); Issue #61 addendum `468c825` (390 lines); registry entry `8f1879f` |
| Tested source SHA | `5c505a413de867d485a53ad8d66da5bd097cb9c2` = `candidate/reliability-2026-12-05` (frozen) |
| Trees of the pin | root `5410763bd0b46dab426bc28cceed0862cefd1d25`; `arion/` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` (byte-identical to `8959ba2`, the tree Round 4 reviewed); `tests/` `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` |
| Environment | Linux x86_64, CPython 3.11.2. Pin runs: `/tmp/r5venv` (pytest 9.2.0, `pip install -e "/tmp/r5pin[dev]"`). Model runs: `/home/user/Arion/.venv` (pytest 8.4.2; `arion` not installed) |
| CI | **none.** `gh api …/commits/5c505a4…/check-runs` → `total_count 0`; commit status → `state pending`, `total_count 0`; `gh api …/actions/runs` → `total_count 0`. Every result below is local sandbox evidence and is not CI |
| Release state | **HOLD / NOT READY** (unchanged) |

---

## 0. What this document is, and what it is not

It is the Phase A deliverable for Issue #78: a **minimal** normative contract (34 clauses, `R5-*`) over the six subjects the issue names, implementation guidance for the sole production writer, and a row-by-row triage of every Fresh finding in Agent 3's lane **as measured on the frozen SHA**.

It does not replace the Round 4 contract (`e8aefe4`) or the Issue #61 addendum (`468c825`). Those stay in force, including the review of the candidate lineage in addendum §5 (R1–R17): the pin's `arion/` tree is the tree that review measured. This document adds what the Fresh evidence forces to be decided, and nothing else.

**Three refinements of the committed contract.** Each is stated here because it changes a sentence in an earlier document.

| # | Earlier text | Round 5 | Why | Effect on committed rows |
|---|---|---|---|---|
| 1 | R-REQ-1: "Absent, `null`, `0`, `"false"`, `[]`, `{}` and `1` are all REQUIRED. Never `bool(...)`." | R5-REQ-1/2: the same values normalize to REQUIRED **and carry a reason**; the authoring boundary rejects them | Fresh-04 D5/D7–D10: a silent coercion cannot be audited, and a conflict must not be resolved by a precedence rule | none — no committed row contains a malformed declaration |
| 2 | Addendum §3.5 rule 4: a pending approval on a terminally failed task "is closed EXPIRED" | R5-DENY-2/R5-TASK-3: it is closed **`cancelled`**; `expired` is reserved for TTL expiry | Fresh-12 F12-03/F12-04; DENY-4 already ties `approval.expired` to expiry. A closure caused by a terminal transition is not an expiry | none — the addendum's `expire_approvals` marker and the model's `cancel_approvals` are the same index list |
| 3 | Report row R12: a plan with no required step → goal `replan` / `active`; GOAL-10 bounds replans "per required index" | R5-GOAL-3: the no-required-work verdict is charged to the **goal-level** persisted budget and ends `blocked` with `no_required_work` | a plan with no required index has no key to charge, so R12 as written is unbounded | none at `budget_used = 1`; the durable state is the `budget_used = 2` row |

The executable form is `contract_model_r5.py`. A cross-check (`crosscheck_r4_r5.py`) re-derives **all 112 rows** of the Round 4 decision table §14.1 and the **10 rows** of addendum §3.5 with the Round 5 model: **0 mismatches**. The refinements change no committed row.

**Decisions that are not mine.**

| # | Decision | Owner | Agent 3's position | Status |
|---|---|---|---|---|
| P2 | achieved task + optional step in doubt: `fenced`, or a durable failure | Agent 1 | keep `fenced` (TASK-9b) | open; the model encodes `fenced` |
| P5 | GOAL-9 while no independent evaluator exists | Agent 1, with Agents 16 and 30 | accept `active` + `verify_postcondition`; no goal-completion claim in release evidence | open; the model encodes `active` |
| P6 | does an **optional** denial create a permission claim about its subject? | Agent 1, with Agent 15 | yes (R5-MEM-3) | open; the model encodes yes, the pin does not |
| — | V-AUTH-3b | Agent 1 | not adopted | decided (PR #63) |
| — | F07b legacy rule | Agent 1 | ordered role set in fingerprint and summary; a legacy primary-only record matches only a single-role action with equal `params_digest` | decided |
| — | F19-5 | Agent 1 | deferred | decided |
| — | F19-6 approval TTL default | Agent 1 | `None` | decided |

**What this document is not.** It is not a candidate verdict and not a release recommendation. No Round 5 remediation SHA exists (Agent 6 is blocked), so there is nothing to conform against except the frozen pin. It is not a substitute for the gates: a clause is conformant only when a test node says so on the exact SHA.

---

## 1. Evidence: what was run, on what, with what result

### 1.1 The pin

| check | command | result |
|---|---|---|
| frozen ref | `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| base | `git ls-remote origin refs/heads/coordination/30-agent-work-orders-2026-12-05` | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| `main` | `git ls-remote origin refs/heads/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| this branch | `git ls-remote origin refs/heads/arena/b359d664-arion` | `8f1879fba37b85b909993ef9e2c86afc38d10ffd` (before this round's commits) |
| export | `git archive 5c505a4… \| tar -x -C /tmp/r5pin` | root tree `5410763b…`; `arion/` `ad5e617d…`; `tests/` `bba9a3b9…`; no `.github/` in the export |

Blobs of the pin that this report cites: `state/models.py` `5110bc5d95757af752ce027821e19a72cd72c243`; `state/outcomes.py` `a2bf98a25a4c8791cd4bbe646ea9028df166b6ec`; `state/approvals.py` `c4bfe1d8c66313e218a1d4f5d75ae2d9523f9853`; `orchestration/engine.py` `cf14d09775b2ce7f26672a5e7f3f35495e54a9bc`; `orchestration/authz.py` `55c3f56dbbf103412228757ca7853a3e5b189183`; `capabilities/registry.py` `fcd022940e8697a2b1a6074c3729dd0e5b889f09`; `memory/lifecycle.py` `c17c9fdadb9949f0f52df1ce758c48cc419f5f49`; `memory/promotion.py` `d39afbfdc8df088b80c92a680063f0c9025f242d`; `memory/retrieval.py` `6d7dff1e2bdf831888085144ad40fd1da697451d`; `memory/store.py` `c1e93a0502573e1ef5ad9cf7640511f5cb4581a3`; `cognition/deriver.py` `ffec03f4c130b09fdd710f8b5d296f05e4c42012`; `cognition/state.py` `b4191360aedc55e43129d7ab4ada4904e20fbed8`; `cognition/store.py` `14a5431e415680b45e2752038e7c331240b6f848`; `cognition/strategy.py` `f46a6269c4513d0efaee133b0c1286183d51d361`; `cognition/goals.py` `90024da301e5a0365cafcce4db068cc791ec3bc3`; `bootstrap.py` `5ca749c002a738775a0912ac7cd4ce2201d5dc5c`.

### 1.2 Runs

| # | command (full text in the evidence header) | exit | counts | evidence |
|---|---|---|---|---|
| 1 | `.venv/bin/python candidate_review.py /tmp/r5pin` — the Round 4 probe, unchanged (`sha256 0ef14094…`) | 0 | 100 result lines; identical to the committed `candidate_review_8959ba2.txt` except the two lines that name the export directory (`/tmp/r5pin` vs `/tmp/cand`) | `candidate_review_5c505a4.txt` |
| 2 | Fresh-04 matrix, blob `a71ee2f77af2…`, `F04_EXPECTED_ROOT=/tmp/r5pin` | 1 | 32 collected → **25 passed, 7 failed, 0 skipped**, 3.24 s | `r5_fresh04_on_5c505a4.txt` |
| 3 | Fresh-08 module, blob `7224b77a6cc3…`, `PYTHONPATH=/tmp/r5pin ARION_EXPECT_ROOT=/tmp/r5pin` | 1 | 19 collected → **5 passed, 14 failed, 0 skipped**, 2.26 s | `r5_fresh08_on_5c505a4.txt` |
| 4 | Fresh-11, blobs `792473146359…`, `775c4ca8f07f…`, `-o addopts=""` | 1 | 13 collected → **9 passed, 4 failed, 0 skipped**, 0.53 s | `r5_fresh11_on_5c505a4.txt` |
| 5 | Fresh-12, blob `67cfad6063b0…` | 1 | 10 collected → **4 passed, 6 failed, 0 skipped**, 5.58 s | `r5_fresh12_on_5c505a4.txt` |
| 6 | Fresh-03, blob `312cccb0ecf4…`, `FRESH03_SOURCE_ROOT=/tmp/r5pin` | 1 | 38 collected → **16 passed, 22 failed, 0 skipped**, 5.50 s | `r5_fresh03_on_5c505a4.txt` |
| 7 | `/tmp/r5venv/bin/python round5_probe.py /tmp/r5pin` — Agent 3's Round 5 probe | 0 | N: 13 declarations; R: 6 specs; A: closure/expiry facts; T: 4 engine runs; M: 8 memory-boundary checks | `round5_probe_5c505a4.txt` |
| 8 | `python contract_model_r5.py .` | 0 | rows `declaration=32 replay=8 closure=8 task=32 goal=138 memory=19`; **disagreements 0** | `r5_model_run.txt`, `decision_table_r5.md`, `decision_table_r5.json` |
| 9 | `python crosscheck_r4_r5.py <Round 4 report at e8aefe4, blob b83f956b0089…>` | 0 | 112 rows of §14.1 + 10 rows of addendum §3.5 compared; **mismatches 0** | `r5_model_run.txt` |
| 10 | `python -m pytest test_contract_model.py test_contract_model_rev3.py test_contract_model_r5.py -q -p no:cacheprovider -o addopts=""` | 0 | **165 passed** (27 rev 2 + 61 rev 3 + 77 Round 5) in 0.12 s | `r5_model_run.txt` |

Run 2's "25 passed" includes `test_f04_decl_surface[D5-conflict]`, which Fresh-04 itself records as INCONCLUSIVE. A pytest pass is not a contract pass; §3.1 decides D5.

Every Fresh suite was copied unmodified from its own branch into the scratch export and removed afterwards. Nothing under `tests/`, no shared fixture and no shared gate was edited.

### 1.3 Not run — and therefore not counted

- **The full repository suite on the pin.** Fresh-01 (PR #73) and Fresh-11 (PR #69) report it; their numbers are theirs. Fresh-01: 2794 passed / 3 skipped in five runs and one unresolved `task.lock_wait` failure in a sixth. The three skips Fresh-11 classifies are in that full suite, not in the 13 Fresh-11 cases I ran (0 skips there).
- Fresh-02, Fresh-05, Fresh-06, Fresh-07, Fresh-09 and Fresh-10 suites — outside Agent 3's lane.
- Any GitHub Actions run. None exists for any SHA.
- Any Round 5 candidate. Agent 6 is blocked; the frozen pin is the only tree measured.
- Process-kill / crash replay (Agent 23's matrix).
- The pin's CLI for Fresh-12 F12-02 and F12-07: reproduced by suite re-run only, not independently re-probed.

---

## 2. The minimal normative contract (Round 5)

Vocabulary is unchanged from Round 4: `StepOutcome` keeps its seven values, `Achievement` its five, `Episode.outcome` its four. A fact is never inferred from text, from a stored label, or from the presence of a key without its value.

### 2.1 REQ — required and optional values

- **R5-REQ-1 (one normal form).** A step declaration normalizes to `(required: bool, invalid: reason | None)`:
  1. neither key → `(True, None)` — legacy rows are required;
  2. `required` is a bool, `optional` absent → `(required, None)`;
  3. `optional` is a bool, `required` absent → `(not optional, None)`;
  4. both are bools and differ → `(required, None)`;
  5. both are bools and are equal → `(True, "conflicting_declaration")`;
  6. either is not a bool → `(True, "required_not_bool" | "optional_not_bool")`.
  `isinstance(v, bool)` is the only test. `0`, `1`, `"true"`, `"false"`, `None`, `[]` and `{}` are not booleans. An invalid reason never demotes a step.
- **R5-REQ-2 (two boundaries).** The **authoring** boundary — `PlanStep(...)`, the planner's output, the plan schema — rejects an invalid declaration: nothing is written. The **read** boundary — any consumer of a persisted row, including `PlanStep.from_dict` — never raises: it normalizes per R5-REQ-1 and records the reason in the task's `task.outcome` detail under `declaration_invalid: [{index, reason}]`. A conflict is invalid, not a precedence question.
- **R5-REQ-3 (one persisted spelling).** `to_dict` writes `required: false` for an optional step and nothing for a required step. `optional` is read and never written. Legacy required rows stay byte-identical (R-REQ-2).
- **R5-REQ-4 (one accessor).** Every consumer — the completion predicate, the engine's required-step list, the episode's `verification.required` / `verification.optional`, the goal evaluator, promotion — reads `step_is_required(step)`. Reading `step.optional` or `step.required` outside that accessor is a contract violation.
- **R5-REQ-5 (the plan is never dropped).** An all-optional plan is NOT_ACHIEVED (TASK-1) and its task row keeps every planned step with its outcome. A planner may refuse to emit such a plan, but the refusal is a task whose row carries the plan, or a `planning.guidance.refused` event that names it — never a task row with zero steps.
- **R5-REQ-6 (optional is evidence, not a verdict).** An optional step never changes the task verdict (TASK-5). Its outcome is recorded in `optional_not_done`, `optional_in_doubt`, `failures` and `authorization.denials`. A denial of an optional step is a denial decision about its subject (R5-MEM-3; P6).

**Decides:** Fresh-04 F04-C1 (D7–D10), F04-C2 (C14), F04-C3 (C13), D5 and C15.

**The pin** (`round5_probe_5c505a4.txt`, section N; `outcomes.py:82-93`; `models.py:173-175, 300-303, 333-336`; `engine.py:3567-3586, 4824`; `lifecycle.py:189-190`):

| declaration | `step_is_required` | engine `task_required_steps` | episode `required` / `optional` | `to_dict` | contract |
|---|---|---|---|---|---|
| absent (legacy) | True | True | `[0,1]` / `[]` | `{}` | required — conforms |
| `required=True` | True | True | `[0,1]` / `[]` | `{}` | required — conforms |
| `required=False` | False | **True** | **`[0,1]` / `[]`** | `{"required": false}` | optional — **violates** R5-REQ-4 |
| `optional=True` | False | False | `[0]` / `[1]` | `{"optional": true}` | optional — verdict conforms, spelling violates R5-REQ-3 |
| `required=False, optional=True` | False | False | `[0]` / `[1]` | both keys | optional — two keys violate R5-REQ-3 |
| `required=True, optional=True` | **False** | False | `[0]` / `[1]` | `{"optional": true}` | invalid → required — **violates** R5-REQ-1/2 |
| `required=False, optional=False` | **False** | **True** | **`[0,1]` / `[]`** | `{"required": false}` | invalid → required — **violates** R5-REQ-1/2/4 |
| `required="true"` / `1` / `None` | True | True | `[0,1]` / `[]` | `{}` | invalid → required — the reason is lost on write |
| `optional="false"` | **False** | False | `[0]` / `[1]` | `{"optional": true}` | invalid → required — **semantic inversion** |
| `optional=1` | **False** | False | `[0]` / `[1]` | `{"optional": true}` | invalid → required — **violates** R5-REQ-1 |
| `optional=None` | True | True | `[0,1]` / `[]` | `{}` | invalid → required — the reason is lost on write |

No declaration is rejected anywhere: `PlanStep(...)` and `from_dict` accept all thirteen. `step_is_required` itself is correct for `required` (A19–A22 in `candidate_review_5c505a4.txt`); the defects are the `bool()` coercion of `optional` in front of it, the direct reads of `optional` by the engine and the episode builder, and `to_dict` erasing an invalid declaration.

**Guidance.** G-REQ-1: put `normalize_declaration` in `arion/state/models.py`; `PlanStep.__init__` raises `ValueError` on `invalid`; `from_dict` normalizes and sets `declaration_invalid`. G-REQ-2: `to_dict` writes only `required: false`. G-REQ-3: replace `getattr(s, "optional", False)` at `models.py:173-175`, `engine.py:3567-3586`, `engine.py:4824` and `lifecycle.py:189-190` with `step_is_required(s)`. G-REQ-4: attach the planned steps to the task row before the all-optional refusal at `engine.py:4824-4836`. G-REQ-5: `task.outcome` carries `declaration_invalid`.

### 2.2 EXEC — execution evidence and the replay predicate

- **R5-EXEC-1 (one replay predicate).** `replay_safe(spec) = retry_safe_declared ∧ idempotent_declared ∧ side_effects_declared ∧ retry_safe is True ∧ idempotent is True ∧ side_effects ∈ {none, read_only}` (DISPATCH-2). Every path that can execute an action a second time calls it: in-step retry after a reported failure, crash replay and resume, replan re-dispatch of an executed step. Identity, never truthiness: `retry_safe="false"` and `retry_safe=1` are not `True`.
- **R5-EXEC-2 (undeclared is unknown).** An omitted declaration is UNKNOWN. A resolved default may be stored for display and may never be read by a gate. A default in a request or record object (`AuthorizationRequest.idempotent`, `.retry_safe`) is not a declaration: a request built from an undeclared spec carries the declared flags, or the default is `False`.
- **R5-EXEC-3 (provenance is durable and visible).** The `*_declared` flags appear in `ActionSpec.to_dict()`, in `capabilities_summary()` and in the approval fingerprint. A change to the replay declaration invalidates a stored approval.
- **R5-EXEC-4 (a retry is an attempt; a duplicate effect is in doubt).** A retried step records a new attempt and the last attempt decides (V-AUTH-6). A step whose effect may have been applied twice without the predicate is IN_DOUBT (IN-DOUBT-3) — never FAILED and never SUCCEEDED.

**Decides:** Fresh-11 F11-1, F11-2b, F11-3, F11-5.

**The pin** (section R):

| spec | resolved `retry_safe` / `idempotent` / `side_effects` | declared flags | `replay_declared` | bare gate `not spec.retry_safe` | registry validation | contract `replay_safe` |
|---|---|---|---|---|---|---|
| all three omitted | True / True / `read_only` | F / F / F | False | **RETRY** | accepted | False |
| explicit permissive | True / True / `read_only` | T / T / T | True | RETRY | accepted | True |
| explicit mutating | False / False / `mutating` | T / T / T | False | no retry | accepted | False |
| `retry_safe="false"` | `"false"` / False / `mutating` | T / T / T | False | **RETRY** | **REFUSED** (`ActionDeclarationError`, ADR-062 D2) | False |
| `retry_safe=None` | None / False / `mutating` | T / T / T | False | no retry | **REFUSED** | False |
| `retry_safe` omitted, `side_effects=mutating` | **True** / True / `mutating` | F / F / T | False | **RETRY** | accepted | False |

The bare resolved value is read at `engine.py:1814` (into `AuthorizationRequest`), `5782`, `5899` (the in-step retry gate), `5912`, `5927`, `5964` (a second in-step retry gate), `5978`, `6005` and `6034`; the declaration-aware `replay_declared` is read only at `3462`, `3498` and `3527`. `registry.py:208-216` resolves UNDECLARED to `read_only` / `True`; `authz.py:112-113` defaults `idempotent=True, retry_safe=True`; `to_dict` exposes no `*_declared` flag.

Two things the pin gets right: registration refuses a non-bool `retry_safe` (F11-2 closed), and the shipped catalogue declares every field explicitly (`test_shipped_catalog_all_explicit_and_valid` passes). The defect is reachable for any spec that omits a declaration.

**Guidance.** G-EXEC-1: one `replay_safe(spec)` in `arion/capabilities/registry.py`; replace the nine bare reads. G-EXEC-2: `AuthorizationRequest` takes `retry_safe_declared` / `idempotent_declared`, or the defaults become `False`. G-EXEC-3: add the three flags to `to_dict()` and `capabilities_summary()`. G-EXEC-4: add them to `_authz_fingerprint_base` (with Agent 11).

### 2.3 DENY — denial provenance

- **R5-DENY-1 (a denial is a principal's decision).** DENIED requires a step-correlated event of kind `permission.denied`, `approval.denied` or `goal.approval.denied` whose deciding actor is a principal: an operator, or the policy engine (DENY-1 plus the actor).
- **R5-DENY-2 (a system closure is not a denial).** Closing a pending approval because the goal or the task is terminal, the plan was superseded, or the task is missing writes status **`cancelled`**, step outcome `not_run`, event `approval.cancelled` (plus `goal.approval.cancelled` when a goal exists), **no** episode denial and **no** permission belief. TTL expiry writes `expired`, step `not_run`, `approval.expired` (plus the goal event) — never `denied` (DENY-4). `ApprovalStatus` gains `cancelled`.
- **R5-DENY-3 (the closure happens at the transition).** The closure is written in the same transaction as the transition that causes it. A command issued against a closed row, or against a terminal goal, exits non-zero and changes nothing.
- **R5-DENY-4 (a decision is bound to the declaration it was made under).** An approval authorizes exactly the ordered resource-role set (F07b), the params digest, the verification policy, the replay declaration and the requester/delegate chain it was granted for. A change to any of them requires a fresh decision. `PlanStep.required` is not part of the binding.
- **R5-DENY-5 (a denial record carries no secrets).** Every durable sink that records a denial — step error, task error, audit detail, JSONL, scheduler rows, episode `authorization` and `failures`, reflections — carries the redacted presentation of every declared role. URL userinfo, query values and fragments never appear.
- **R5-DENY-6 (terminality of a denial).** A required denial is terminal for the task (TASK-3) and blocks the goal durably with `authorization_denied` (GOAL-4); it is never replanned and never consumes the replan budget. An optional denial is terminal for its step only.

**Decides:** Fresh-12 F12-03, F12-04, F12-05; Fresh-03 F03-01, F03-02, F03-03, F03-05, F03-07 and the legacy multi-role cases; Agent 3's observation A3-R5-03.

**The closure table** (`decision_table_r5.md`, 8 rows): `operator_approved` → row `approved`, step executes; `operator_denied` → row `denied`, step `denied`, episode denial, permission claim; `policy_denied` → no row, step `denied`, episode denial, permission claim; `terminal_goal`, `terminal_task`, `superseded_plan`, `missing_task` → row `cancelled`, step `not_run`, no episode denial, no permission claim; `expired` → row `expired`, step `not_run`, no episode denial.

**The pin** (sections A and T3):

- `ApprovalStatus` = `pending, approved, denied, expired` — no `cancelled`.
- `GoalManager.cancel` (`goals.py:345-346`) is a bare `transition(...)`; it never mentions approvals.
- A goal cancelled while an approval is pending keeps `blockers=['approval_pending']` and the row `pending`. A later `approve` raises `ApprovalError: approval … cannot revive a terminal goal` **and still writes** `status=denied`, `decision_actor=system:terminal_goal`; the task becomes `failed` with step `('failed','denied')`; events `approval.denied` and `goal.approval.denied` are emitted; the episode is `denied` with reason `approval rejected: terminal goal`; and the belief `filesystem.write/write on 'out.txt' is not permitted by current policy` is stored. One system closure produces four false statements.
- `_after_approval_commit` emits `approval.denied` for every target that is not APPROVED or EXPIRED; `_apply_approval_status` sets the step to FAILED + DENIED for any DENIED target.
- `_DENIAL_KINDS` (`outcomes.py:79`) is `{permission.denied, approval.denied}`: `step_was_denied` returns **False** for `goal.approval.denied` (probe A15).
- `bootstrap.py` never passes `approval_ttl_seconds`; `engine.approval_ttl_seconds` is `None`; `expire_stale_approvals()` returns `[]` (T4).

**Guidance.** G-DENY-1: add `ApprovalStatus.CANCELLED`; close a goal's pending approvals inside `GoalManager.cancel` and a task's inside the terminal-task path; emit `approval.cancelled`; a `system:` actor never writes `denied`; `_apply_approval_status` maps `cancelled` to step `not_run`. G-DENY-2: a command on a terminal goal exits non-zero before any write. G-DENY-3: `goal.approval.denied` joins `_DENIAL_KINDS` for principal actors only. G-DENY-4: wire `approval_ttl_seconds` through `bootstrap.py` with default `None` (Agent 1's F19-6). G-DENY-5: F07b + actor chain in the fingerprint (Agents 14/19). G-DENY-6: redact every role in every denial sink (Agents 18/22).

### 2.4 TASK — terminality

- **R5-TASK-1 (one verdict function).** `task_verdict(steps)` with this precedence: no steps → `failed / no_steps`; no required step → `failed / no_required_work`; a required step in doubt → `failed / required_in_doubt`; a required step in `{failed, denied, skipped, not_run, unverifiable}` → `failed / required_<first in plan order>`; any step awaiting → `awaiting_approval` (non-terminal, no episode); an optional step in doubt → `fenced` (non-terminal, achieved, no episode); otherwise `completed / achieved`. Optional steps never change the verdict. Achievement follows TASK-4: `in_doubt` > `unverified` > `partial` > `not_achieved`.
- **R5-TASK-2 (labels).** The episode label is `denied` only when a required denial is one of the reasons (DENY-5), and never when a required step is in doubt (N09: the fence owns the label). The task's `error` is `task not achieved: <reason>`.
- **R5-TASK-3 (a terminal task closes its approvals).** A terminal task closes every pending approval request it owns as `cancelled` (R5-DENY-2). A non-terminal task closes none.
- **R5-TASK-4 (the row is the plan).** The task row keeps every planned step and its outcome (R5-REQ-5).

32 rows: `decision_table_r5.md`, "Task verdict". Selected rows:

| steps | status | reason | achievement | episode | blockers | closes approvals |
|---|---|---|---|---|---|---|
| R:succeeded | `completed` | `achieved` | `achieved` | `completed` | — | — |
| R:failed | `failed` | `required_failed` | `not_achieved` | `failed` | — (replan) | — |
| R:denied | `failed` | `required_denied` | `not_achieved` | `denied` | `authorization_denied` | — |
| R:unverifiable | `failed` | `required_unverifiable` | `unverified` | `failed` | — (replan) | — |
| R:in_doubt | `failed` | `required_in_doubt` | `in_doubt` | `failed` | `recovery_required` | — |
| R:succeeded + o:denied | `completed` | `achieved` | `achieved` | `completed` | — | — |
| R:succeeded + o:in_doubt | `fenced` | `optional_in_doubt` | `achieved` | none | `recovery_required` | — |
| R:succeeded + o:awaiting | `awaiting_approval` | `awaiting_approval` | `unverified` | none | `approval_pending` | — |
| R:denied + o:awaiting | `failed` | `required_denied` | `not_achieved` | `denied` | `authorization_denied` | `[1]` |
| R:in_doubt + R:denied | `failed` | `required_in_doubt` | `in_doubt` | `failed` | `recovery_required`, `authorization_denied` | — |
| R:succeeded + R:failed | `failed` | `required_failed` | `partial` | `failed` | — (replan) | — |
| R:failed + R:unverifiable | `failed` | `required_failed` | `unverified` | `failed` | — (replan) | — |
| o:succeeded + o:succeeded | `failed` | `no_required_work` | `not_achieved` | `failed` | — (replan) | — |
| o:succeeded + o:in_doubt | `failed` | `no_required_work` | `not_achieved` | `failed` | `recovery_required` | — |

**The pin.** `_task_completion` (`engine.py:3567-3586`) and `task_achieved` (`models.py:196+`) read `StepStatus`, not `StepOutcome` — Round 4's blocker R1, unchanged. Probe A2: `step_is_accomplished(outcome=None, status=SUCCEEDED, attempts=0)` → `True`. A5/A6: a SUCCEEDED row with no attempt, no result or no verification event classifies as `succeeded`. A23: required failed + optional succeeded → `partial` (TASK-4 says an optional success never lifts NOT_ACHIEVED). A24: achieved + optional in doubt → achievement `achieved` (correct). The status is the open decision P2: addendum §1.4 records that the candidate's `task_achieved` fails the task when **any** step is IN_DOUBT, i.e. the pin takes the other side of P2; I did not re-probe it. Fresh-04 C14: an optional failure spelled `required=False` fails the task. Fresh-12 F12-07: `arion tasks` shows one `failed` token for denial, expiry and in-doubt alike.

**Guidance.** G-TASK-1: one verdict function over canonical outcomes; every completion and failure path routes through it; `TaskStatus.COMPLETED` ⟺ `achieved` (TASK-8). G-TASK-2: the episode label from the verdict, not from the task row. G-TASK-3: close pending approvals in the terminal path. G-TASK-4: represent `fenced` as a non-terminal state (a `running` row plus an open recovery record is acceptable; `completed` and `failed` are not).

### 2.5 GOAL — the durable goal state

- **R5-GOAL-1 (durable states).** After a terminal verdict the goal's durable state is one of: `completed` (achieved task and satisfied postcondition); `active` with a `next_action` (`replan` inside the first call while the budget remains, `verify_postcondition` when the postcondition is unknown); `blocked` with a blocker token. This contract does not use `GoalStatus.FAILED`: every durable non-success state is `blocked` with a token. An implementation that keeps `failed` must carry the same token and show it.
- **R5-GOAL-2 (blocker tokens).** `recovery_required` (any step in doubt; outranks everything), `authorization_denied` (a required denial), `work_skipped` (a required skip), `approval_pending` (a step awaiting), `required_work_failed` / `required_work_unverified` / `required_work_not_executed` (budget spent), `no_required_work` / `no_plan` (planning defect, budget spent), `postcondition_unsatisfied` (budget spent). The primary token follows that order; the full set is persisted.
- **R5-GOAL-3 (bounded replan).** `budget_used` counts chargeable outcomes since the goal's last success, including the one being processed: a non-success task, a plan with no required work, or a completed task whose postcondition is unsatisfied. Replan is permitted only inside the first call and only while `budget_used < 2`. The count is persisted with the goal; a restart may not reset it. Once spent, the goal is `blocked` with the token.
- **R5-GOAL-4 (a later call starts no task).** After a terminal verdict a later `run_goal` starts no task (GOAL-6). An `awaiting_approval` task is resumed, not re-created; a `fenced` task enters recovery. Neither mints a task.
- **R5-GOAL-5 (completion needs the postcondition).** A goal completes only when the task is achieved **and** the goal layer's independent postcondition verdict is `satisfied` (GOAL-9). `unknown` → `active` + `verify_postcondition` (P5). Completing a goal because its task completed is not conformant.

138 rows: `decision_table_r5.md`, "Goal state after the verdict". Selected rows:

| verdict | call | `budget_used` | postcondition | state | blocker | `next_action` | new task |
|---|---|---|---|---|---|---|---|
| R:failed | first | 1 | — | `active` | — | `replan` | yes |
| R:failed | first | 2 | — | `blocked` | `required_work_failed` | `blocked` | no |
| R:failed | later | 2 | — | `blocked` | `required_work_failed` | `blocked` | no |
| R:unverifiable | first | 2 | — | `blocked` | `required_work_unverified` | `blocked` | no |
| R:not_run | first | 2 | — | `blocked` | `required_work_not_executed` | `blocked` | no |
| R:denied | first | 1 | — | `blocked` | `authorization_denied` | `blocked` | no |
| R:skipped | first | 1 | — | `blocked` | `work_skipped` | `blocked` | no |
| R:in_doubt | first | 1 | — | `blocked` | `recovery_required` | `blocked` | no |
| R:succeeded | first | 1 | `satisfied` | `completed` | — | `complete` | no |
| R:succeeded | first | 1 | `unknown` | `active` | — | `verify_postcondition` | no |
| R:succeeded | first | 1 | `unsatisfied` | `active` | — | `replan` | yes |
| R:succeeded | first | 2 | `unsatisfied` | `blocked` | `postcondition_unsatisfied` | `blocked` | no |
| o:succeeded ×2 | first | 1 | — | `active` | — | `replan` | yes |
| o:succeeded ×2 | first | 2 | — | `blocked` | `no_required_work` | `blocked` | no |

**The pin** (sections T1–T3). After a required policy denial: task `failed`, step `(1,'failed','denied')`, event `permission.denied`, episode `denied`, effect absent, belief "not permitted" — all conformant — but the goal is `active` with `blockers=[]`, and three `run_goal` calls mint three failed tasks (`8a6a`, `806a`, `21f8`). After an optional denial the task completes and the **goal is `completed`** with no postcondition verdict. A cancelled goal keeps `blockers=['approval_pending']`.

**Guidance.** G-GOAL-1: after the verdict, set the durable state and blocker token; persist `budget_used`; a later call reads it and starts no task. G-GOAL-2: do not complete a goal on task completion; expose `verify_postcondition` as an operator action and register Agent 30's evaluator before any goal-completion claim.

### 2.6 RECOVER — recovery

- **R5-RECOVER-1 (recovery is not a verdict).** An in-doubt step is resolved by recovery, never by re-execution: recovery executes nothing and never advances a task to success (RECOVER-1). A required in-doubt step makes the task terminally `failed` with episode `failed` and no claim of either polarity (N14); an optional in-doubt step fences the task.
- **R5-RECOVER-2 (the fence does not depend on the registry).** DISPATCH-3/4 unchanged. `replay_safe` (R5-EXEC-1) is the only "may I run this again" answer; undeclared is fenced; a registry or journal read error fails closed.
- **R5-RECOVER-3 (recovery evidence is durable).** `step.recovered(decision=in_doubt)` is itself evidence of IN_DOUBT (RECOVER-2); the recovery record names the step, the attempt and the ledger entry.

**The pin.** Round 4 probe rows A10–A13 on the same `arion/` tree: the ported fence returns `[]` when the registry is `None` and when the spec lookup raises; the engine's own path fences RUNNING + unregistered but not PENDING + attempted + unregistered (addendum §5 R6). Round 5 did not re-probe recovery; Agent 23's crash matrix owns it.

### 2.7 MEM — memory evidence

- **R5-MEM-1 (promotion re-derives from the episode's own evidence).** `promotion_r5(ep)` refuses unless: the label is `completed` or `recovered`; no `in_doubt`; the plan is non-empty; `required` is non-empty (legacy: every plan index); every required index is in `passed`; and for every passed index the plan status is `succeeded`, `verification.outcomes[i] == "succeeded"` when that map is present, no `failures` record names the step, and no `denials` record names the step. A failure or denial of an **optional** step does not block promotion.
- **R5-MEM-2 (the write boundary guards the claim).** `persist_belief` refuses a polarity claim — achievability, permission, prior failure — whose provenance is empty, names an episode that does not exist, or names an episode that does not support that kind of claim (MEM-4, MEM-7, MEM-8). The guard keys on the claim the statement makes, not on the row's category.
- **R5-MEM-3 (a denial is evidence about its subject).** A denial decision yields a permission claim for its subject, required or optional (MEM-4, MEM-5a; P6 for the optional case). It creates no positive knowledge and does not change the task verdict. A later verified success on the same subject clears it (MEM-5c).
- **R5-MEM-4 (the read boundary fails closed).** Snapshot, retrieval and strategy selection revalidate every active claim. If revalidation cannot be completed, the claim is excluded from the active view and the exclusion is recorded — never admitted (MEM-8).
- **R5-MEM-5 (the active view is the durable history).** MEM-5e unchanged: computed over the complete durable per-subject history or a durable per-subject latest index, never a retrieval window; a superseded entry is never read.
- **R5-MEM-6 (a prune does not orphan a claim).** A claim whose cited episode is gone is retired or quarantined in the same transaction as the prune.

19 rows: `decision_table_r5.md`, "Memory promotion cross-checks". The refusals the pin lacks are `outcome_not_succeeded`, `execution_failure_for_passed_step`, `non_execution_failure_for_passed_step` and `denial_for_passed_step`.

**The pin** (`candidate_review_5c505a4.txt` section B; `round5_probe_5c505a4.txt` section M; `promotion.py:95-170`):

| probe | what it shows |
|---|---|
| B3 | label `completed`, `passed [0]`, `required [0]`, `failures` has step 0 → **promoted** |
| B4 | same with `authorization.denials` naming step 0 → **promoted** |
| B10 / B11 | `verification.outcomes` says step 0 `failed` / `unverifiable` → **promoted** |
| B12 | a `skipped_work` failure record for step 0 → **promoted** |
| B5 | `passed [0]` while the plan says `failed` → refused (K3 catches this one) |
| B0 | `guard_beliefs` absent; `active_view` absent |
| M1 / M2 | `persist_belief` accepts a polarity claim with `provenance={}` and a fabricated episode id |
| M3a | `revalidate_beliefs` when every episode lookup raises → 0 of 1 kept (fail-closed) |
| M3b | `CognitiveState.snapshot()` when `revalidate_beliefs` itself raises → 1 unsupported "is achievable" admitted (fail-open) |
| M4 | a failed episode plus a model lesson → procedural belief `filesystem.read/read on 'secret.txt' is achievable` |
| M5 | `strategy.py` never mentions `superseded_at` |
| M6 | `retrieval.py:87` adds a flat `score += 1.5` for failures; `:117` retrieves `top_k=budget.max_episodes` |
| M7 | `prune()` makes no belief or cognition write |
| M8 | `revalidate_beliefs` keeps a procedural achievability claim citing a missing episode (kept 1, retired 0) |
| T1 / T2 | a required denial stores "not permitted"; an **optional** denial stores nothing |

`state.py:48` says "Never raises: on any failure the claim is excluded, never admitted"; `state.py:50-54` returns `beliefs` unchanged on any exception. The docstring states the contract; the code does the opposite.

**Guidance.** G-MEM-1: add the three cross-checks to `episode_achieved`. G-MEM-2: `guard_beliefs` at derivation, at `persist_belief` and at snapshot / retrieve / strategy; key it on `belief_claim_kind(statement)`, not on `category`. G-MEM-3: `_revalidate` returns the empty active set (and records the failure) when `revalidate_beliefs` raises. G-MEM-4: derive the optional-denial permission claim once P6 is decided. G-MEM-5: strategy and retrieval read the durable active view; no flat failure salience. G-MEM-6: prune retires or quarantines claims whose episode is gone.

### 2.8 What this contract does not decide

Step classification (S-OUT, V-AUTH, OBS, EXEC-1…3) and the active-view correction (MEM-5, report §14.5) are unchanged from Round 4 and revision 3; the Round 5 model does not re-decide them. Approval-binding detail is Agent 14/19's; redaction is Agent 18/22's; durability is Agent 5/23's; GOAL-9's producer is Agent 30's.

---

## 3. Triage of every Fresh finding in Agent 3's lane on `5c505a4`

Classification: **REPRODUCED** — the same node failed in my re-run on the pin with the same count; **REPRODUCED (source)** — I read the pin and the behaviour is as described; **CONFIRMED CLOSED / DEFERRED** — the Fresh report's own status, confirmed here; **DECIDED** — Fresh recorded it as inconclusive and the contract now decides it; **CONTRADICTED** — the re-run disagrees with the report. A suite re-run is not an independent probe; where I did not write my own probe it says so.

### 3.1 Fresh-04 — `arena/45eee1b0-arion` @ `62bcd2eee30b18d4e6d10f731267ccc7edf4813c`

Reports: candidate validation, blob `69080cfec7c374d3bb5d909ca246ad638742256f`; follow-on (baseline `main`), blob `047113718e10892bb0a72ac63d13e6ecfbb36c4b`. Matrix blob `a71ee2f77af295ca6a30056175a03c7c803878b0`. Re-run: 32 collected, 25 passed, 7 failed, 0 skipped, exit 1.

| finding | node ID | re-run | classification | clause | pin |
|---|---|---|---|---|---|
| F04-C1 malformed declarations coerced | `test_f04_decl_surface[D7-required-str]`, `[D8-required-int]`, `[D9-optional-str]`, `[D10-optional-int]` | 4 failed | REPRODUCED; independently re-probed (N08–N13) | R5-REQ-1, R5-REQ-2 | FAIL |
| F04-C2 `required=False` ≡ `optional=True` not met end-to-end | `test_f04_outcome_case[C14-alt-spelling-required-false]` | failed | REPRODUCED; re-probed (N03: predicate False, engine True, episode `[0,1]`) | R5-REQ-3, R5-REQ-4 | FAIL |
| F04-C3 all-optional plan drops its steps | `test_f04_outcome_case[C13-all-optional]` | failed | REPRODUCED (suite; `engine.py:4824-4836`) | R5-REQ-5, R5-TASK-4 | FAIL |
| F04-C4 repeated `run_goal` mints failed tasks | `test_f04_M2_run_goal_bounded_repetition` | failed | REPRODUCED; re-probed (T1) | R5-GOAL-3, R5-GOAL-4 | FAIL |
| D5 conflict precedence | `test_f04_decl_surface[D5-conflict]` | pytest pass; Fresh-04 records INCONCLUSIVE | **DECIDED**: invalid at authoring, required at read | R5-REQ-1, R5-REQ-2 | FAIL (the pin resolves to optional) |
| C15 conflict failure | `test_f04_outcome_case[C15-conflict-failure]` | passed | recorded only; decided with D5 | R5-REQ-1 | FAIL (same defect) |
| C11 optional denial | `test_f04_outcome_case[C11-optional-denial]` | passed | REPRODUCED as PASS; the verdict conforms, the permission claim does not (T2) | R5-REQ-6, R5-MEM-3 | verdict PASS, memory FAIL (P6) |
| C12 optional approval | `test_f04_outcome_case[C12-optional-approval]` | passed | REPRODUCED as PASS; conforms (`awaiting_approval`, no episode) | R5-TASK-1 | PASS |
| C06 required skip | `test_f04_outcome_case[C06-required-skip]` | passed (FAIL at baseline) | REPRODUCED as PASS — an improvement over `main` | R5-TASK-1 | PASS (task); the goal blocker was not probed |

The baseline report's F04-B1 is closed at the pin (C06); F04-B2 persists as F04-C4.

### 3.2 Fresh-11 — `arena/5cbf3b71-arion` @ `e74875ce0c31ee186d20e6f46b1df84fd6671307`

Reports: canonical-pin rerun, blob `0478f3dfeb7dd34f7a047e4443e5ded7d525c582`; catalogue audit, blob `35e6ce76e14103bf852ff037da4c53013aac4a96`. Test blobs `792473146359…`, `775c4ca8f07f…`. Re-run: 13 collected, 9 passed, 4 failed, 0 skipped, exit 1.

| finding | node ID | re-run | classification | clause | pin |
|---|---|---|---|---|---|
| F11-1 omitted declarations resolve permissively | `test_minimal_actionspec_defaults_are_fail_closed` | failed | REPRODUCED; re-probed (R01, R06) | R5-EXEC-1, R5-EXEC-2 | FAIL |
| F11-2 malformed values refused at registration | `test_string_retry_safe_false_is_refused`, `test_none_retry_safe_is_refused` | passed | CONFIRMED CLOSED (R04, R05) | R5-EXEC-1 | PASS |
| F11-2b in-step retry reads the bare value | `test_omitted_retry_safe_on_mutation_causes_retry` | failed | REPRODUCED; re-probed (R06; `engine.py:5899`, `5964` vs `3498`) | R5-EXEC-1, R5-EXEC-4 | FAIL |
| F11-2b string variant | `test_string_retry_safe_false_causes_retry_of_mutation` | failed | REPRODUCED | R5-EXEC-1 | FAIL |
| F11-3 fingerprint insensitive to `retry_safe` | `test_authz_fingerprint_sensitive_to_retry_safe` | failed | REPRODUCED (suite; C1 fingerprint keys) | R5-EXEC-3, R5-DENY-4 | FAIL |
| F11-4 resource-catalogue fingerprint | — | `arion/resource/` is absent from the pin (directory listing) | CONFIRMED DEFERRED | — | not applicable |
| F11-5 `to_dict` omits `*_declared` | audit §E (no pytest node) | re-probed: `to_dict exposes *_declared: False` | REPRODUCED (source) | R5-EXEC-3 | FAIL |
| positive control | `test_shipped_catalog_all_explicit_and_valid` | passed | the shipped catalogue is fully declared | R5-EXEC-2 | PASS |

### 3.3 Fresh-12 — `arena/cf5f5ac2-arion` @ `6a82a29314b6c12c847d7534f559c25b92d6447e`

Report blob `a66a822514e509dd069c7d5edfd1ae42ebfc3bc1`; test blob `67cfad6063b0…`. Re-run: 10 collected, 4 passed, 6 failed, 0 skipped, exit 1.

| finding | node ID | re-run | classification | clause | pin |
|---|---|---|---|---|---|
| F12-01 policy-denied goal reported `active` | `test_denied_goal_is_not_reported_active` | failed | REPRODUCED; re-probed (T1) | R5-GOAL-1, R5-GOAL-2, R5-DENY-6 | FAIL |
| F12-02 `goals show` renders a stale evaluation | `test_goal_show_progress_matches_live_progress` | failed | REPRODUCED (suite re-run only) | operator view (Agent 16); R5-GOAL-1 | FAIL |
| F12-03 cancel leaves an actionable-looking approval | `test_cancelled_goal_exposes_no_actionable_approval` | failed | REPRODUCED; re-probed (T3) | R5-DENY-2, R5-DENY-3 | FAIL |
| F12-04 system closure indistinguishable from an operator denial | `test_terminal_goal_closure_is_distinguishable_from_operator_denial` | failed | REPRODUCED; re-probed (T3) | R5-DENY-1, R5-DENY-2, R5-DENY-3 | FAIL |
| F12-05 the shipped CLI can never expire an approval | `test_cli_engine_can_expire_stale_approvals` | failed | REPRODUCED; re-probed (A, T4) | R5-DENY-2 (expiry); Agent 1's F19-6 | FAIL |
| F12-06 no goal-level representation for five states | structural | re-probed: `GoalStatus` = `active, paused, blocked, completed, failed, cancelled` (`models.py:406-418`); `ApprovalStatus` = `pending, approved, denied, expired` | REPRODUCED (source) | R5-DENY-2 (`cancelled`), R5-GOAL-1, R5-GOAL-2 | FAIL |
| F12-07 `arion tasks` collapses every failure mode | `test_task_list_distinguishes_failure_modes` | failed | REPRODUCED (suite re-run only) | operator view (Agent 16); R5-TASK-2 | FAIL |

### 3.4 Fresh-03 — `arena/4d945d75-arion` @ `6d156c9a017a9abc3ee760bcb8a407562e4fa400`

Report blob `985e965d1ae1cdbffecf8b712de9f53ae764c248`; test blob `312cccb0ecf4…`. Re-run: 38 collected, 16 passed, 22 failed, 0 skipped, exit 1. Only the rows that touch denial provenance, approval binding or redaction are in Agent 3's lane; the rest are reproduced and routed.

| finding | node IDs | re-run | classification | clause | pin |
|---|---|---|---|---|---|
| F03-01 non-primary URL userinfo persists on denial | `test_f03_s04_…`, `test_f03_s06_…` (control `s05` passes) | 2 failed | REPRODUCED (suite) | R5-DENY-5 | FAIL |
| F03-02 post-approval weakening executes | `test_f03_v01_…`, `test_f03_v02_…`, `test_f03_v05_…` (control `v03` passes) | 3 failed | REPRODUCED (suite) | R5-DENY-4 | FAIL |
| F03-03 role drift reuses the approval | `test_f03_r01_…` … `r05`, `r07` (control `r06` passes) | 6 failed | REPRODUCED (suite; C4–C6) | R5-DENY-4 | FAIL |
| F03-04 summary truncation and delimiter spoofing | `test_f03_s01_…`, `s02`, `s03` | 3 failed | REPRODUCED (suite) | operator view — Agents 14/16/19 | FAIL (outside Agent 3's clauses) |
| F03-05 actor delegation unbound | `test_f03_v04_…` | failed | REPRODUCED (suite) | R5-DENY-4 | FAIL |
| F03-06 `PlanStep.required` excluded from the fingerprint | `test_f03_o01_…`, `test_f03_o02_…` | passed | REPRODUCED as PASS | R5-DENY-4 (not part of the binding) | PASS |
| F03-07 redirect error persists query and fragment | `test_f03_s07_…[s07a]`, `[s07b]`, `test_f03_s08_…` (control `s09` passes) | 3 failed | REPRODUCED (suite) | R5-DENY-5 | FAIL |
| legacy multi-role primary-only approvals execute | `test_f03_l04_…`, `l05`, `l06`, `l09` (controls `l01`, `l02`, `l07`, `l08` pass) | 4 failed | REPRODUCED (suite) | R5-DENY-4 (F07b) | FAIL |

### 3.5 Fresh-08 — `arena/a7c9d791-arion` @ `e916312db6ccd1358cf88d2032a74a8c0f2603cc`

Report blob `67d5f34dc5d2838e473b9532ffa1f45bb2519f39`; test blob `7224b77a6cc3…`. Re-run: 19 collected, 5 passed, 14 failed, 0 skipped, exit 1. All 14 failures are REPRODUCED; the 5 passes are Fresh-08's controls. Node prefix `test_fresh08_memory_integrity_validation.py::`.

| finding | node suffix | Agent 3 probe | clause | pin |
|---|---|---|---|---|
| MEM-01 … MEM-03 retrieval cap evicts a newer verified success | `test_f08_mem01_…`, `test_f08_mem02_…`, `test_f08_mem03_…` | M6 | R5-MEM-5 | FAIL |
| MEM-04 / MEM-05 write boundary accepts empty, fabricated or contradictory provenance | `test_f08_mem04_…`, `test_f08_mem05_…` | M1, M2 | R5-MEM-2 | FAIL |
| MEM-06 revalidation exception fails open | `test_f08_mem06_…` | M3a (inner: fail-closed), M3b (outer: fail-open) | R5-MEM-4 | FAIL |
| MEM-07 / MEM-08 strategy ignores `superseded_at` | `test_f08_mem07_…`, `test_f08_mem08_…` | M5 | R5-MEM-5 | FAIL |
| MEM-09 / MEM-10 a failed episode's model reflection becomes "achievable" | `test_f08_mem09_…`, `test_f08_mem10_…` | M4 | R5-MEM-2 | FAIL |
| MEM-11 a stale negative belief survives a verified success | `test_f08_mem11_…` | — | R5-MEM-5 | FAIL |
| MEM-12 verification loses correlated audit event ids | `test_f08_mem12_…` | — | R5-MEM-1 (provenance) | FAIL |
| MEM-13 pruning leaves dangling active provenance | `test_f08_mem13_…` | M7, M8 | R5-MEM-6 | FAIL |
| MEM-14 stop-word overlap bleeds a negative belief | `test_f08_mem14_…` | — | R5-MEM-5 | FAIL |

PR #54 (`3f4c7113`) is reported by Fresh-08 to fix 8 of the 14; its merge base is forbidden and it is not the candidate. Agent 3 did not re-run on it.

### 3.6 Agent 3's own observations on the pin

| # | observation | evidence | clause |
|---|---|---|---|
| A3-R5-01 | An **optional** denial leaves no permission claim (T1 stores one for a required denial, T2 stores none) | `round5_probe_5c505a4.txt` T1, T2 | R5-MEM-3 — P6 pending |
| A3-R5-02 | `state.py:48` states the fail-closed rule that `state.py:50-54` violates | section M; `cognition/state.py` | R5-MEM-4 |
| A3-R5-03 | `goal.approval.denied` is not a denial kind: `step_was_denied` returns `False` for it | `candidate_review_5c505a4.txt` A15; `outcomes.py:79` | R5-DENY-1 |
| A3-R5-04 | `to_dict` erases an invalid declaration, so a coercion cannot be audited after the fact | section N (N06, N08–N10) | R5-REQ-2, R5-REQ-3 |

### 3.7 Contradicted

**None in Agent 3's lane.** Every Fresh finding I re-ran failed exactly as reported, with the same node IDs and counts. Two Fresh statuses are confirmed rather than contradicted: Fresh-11 F11-2 (closed) and F11-4 (deferred). One Fresh-04 node that the report records as INCONCLUSIVE (D5) is now decided. I did not re-run the suites outside my lane, so I make no claim about them.

---

## 4. Conformance of the frozen SHA against the Round 5 contract

| clause | verdict | evidence |
|---|---|---|
| R5-REQ-1 | FAIL | N06–N13 |
| R5-REQ-2 | FAIL | N06 (conflict accepted, then erased by `to_dict`) |
| R5-REQ-3 | FAIL | N03–N06 |
| R5-REQ-4 | FAIL | N03, N07; `models.py:173-175`; `engine.py:3567-3586`; `lifecycle.py:189-190` |
| R5-REQ-5 | FAIL | Fresh-04 C13; `engine.py:4824-4836` |
| R5-REQ-6 | FAIL | C14 over-blocks; the episode's `required` list is wrong for `required=False` (N03) |
| R5-EXEC-1 | FAIL | R01, R04, R06; nine bare reads |
| R5-EXEC-2 | FAIL | R01, R06; `registry.py:208-216`; `authz.py:112-113` |
| R5-EXEC-3 | FAIL | `to_dict` exposes no `*_declared`; F11-3 |
| R5-EXEC-4 | FAIL | `engine.py:5912`, `5978`: `in_doubt = mutating and not spec.retry_safe` is False for an undeclared spec |
| R5-DENY-1 | FAIL | A15; T3 (a `system:` actor writes `denied`) |
| R5-DENY-2 | FAIL | T3 |
| R5-DENY-3 | FAIL | T3; `goals.py:345-346` |
| R5-DENY-4 | FAIL | C1–C6; Fresh-11 F11-3; Fresh-03 r01–r07, l04–l06, l09, v04 |
| R5-DENY-5 | FAIL | Fresh-03 s04, s06, s07a, s07b, s08 |
| R5-DENY-6 | FAIL | T1: the task part conforms, the goal stays `active` with no blocker |
| R5-TASK-1 | FAIL | A2, A5, A6, A23; `_task_completion` reads `StepStatus` |
| R5-TASK-2 | INCONCLUSIVE | the `denied` label conforms for a policy denial (T1); the required in-doubt label was not probed |
| R5-TASK-3 | FAIL | T3 |
| R5-TASK-4 | FAIL | C13 |
| R5-GOAL-1 | FAIL | T1 |
| R5-GOAL-2 | FAIL | T1 (no token); the `work_skipped` token was not probed |
| R5-GOAL-3 | FAIL | T1; Fresh-04 M2 |
| R5-GOAL-4 | FAIL | T1 (three tasks) |
| R5-GOAL-5 | FAIL | T2 (goal `completed` on task completion) |
| R5-RECOVER-1 | NOT RUN | Agent 23's matrix owns it |
| R5-RECOVER-2 | FAIL | A12, A13 (Round 4 probe on the same tree); addendum §5 R6 |
| R5-RECOVER-3 | NOT RUN | — |
| R5-MEM-1 | FAIL | B3, B4, B10, B11, B12 |
| R5-MEM-2 | FAIL | M1, M2, M4 |
| R5-MEM-3 | FAIL (optional case) | T2; the required case conforms (T1) — P6 pending |
| R5-MEM-4 | FAIL | M3b; `state.py:50-54` |
| R5-MEM-5 | FAIL | M5, M6; Fresh-08 MEM-01…03, 07, 08, 11, 14 |
| R5-MEM-6 | FAIL | M7, M8; Fresh-08 MEM-13 |

**Verdict: the frozen SHA `5c505a4` is NOT CONFORMANT to the Round 5 contract.** 30 clauses FAIL, 1 is INCONCLUSIVE, 2 are NOT RUN, 1 is FAIL only in its optional-denial half. This is the same conclusion as Round 4 (addendum §5), now measured against the minimal contract and the Fresh suites. There is no Round 5 candidate to judge, and no CI run exists for any SHA.

What the pin does get right, and should not be disturbed: registration refuses a non-bool `retry_safe`; the shipped catalogue is fully declared; a required skip now fails the task; the inner `revalidate_beliefs` fails closed on a lookup error; a required policy denial yields task `failed`, episode `denied`, no effect and a "not permitted" belief.

---

## 5. Implementation guidance for the production writer

Agent 6 is the sole production writer and is currently blocked. This is the specification for when that changes; I made no production edit. The order follows the coordinator's work order (PR #62 comments) and adds the Round 5 items. Each line names the clause, the pin location, the smallest change, and the node that must turn green.

| # | clause | pin location | smallest change | must turn green |
|---|---|---|---|---|
| G-1 | R5-REQ-1…4 (coordinator item 1) | `models.py:300-303, 333-336`; `outcomes.py:82-93`; `models.py:173-175`; `engine.py:3567-3586, 4824`; `lifecycle.py:189-190` | one `normalize_declaration`; constructor rejects, `from_dict` normalizes and flags; `to_dict` writes only `required: false`; every consumer calls `step_is_required` | Fresh-04 D5, D7–D10, C14, C15 |
| G-2 | R5-REQ-5, R5-TASK-4 | `engine.py:4824-4836` | attach the planned steps to the task row before refusing | Fresh-04 C13 |
| G-3 | R5-TASK-1/2 (coordinator item 2) | `engine.py:3567-3586`; `models.py:178-181, 196+` | one verdict function over `StepOutcome`; every completion and failure path routes through it | probe A1–A6, A23; Agent 15's suites |
| G-4 | R5-DENY-6, R5-GOAL-1…4 (coordinator item 2) | goal state after the verdict | durable `blocked` + token; persisted `budget_used`; a later call starts no task | Fresh-04 M2; Fresh-12 F12-01; Agent 21's probes |
| G-5 | R5-GOAL-5 (coordinator item 2) | goal completion | no completion on task completion; expose `verify_postcondition`; register Agent 30's evaluator | probe T2 |
| G-6 | R5-DENY-1…3 | `goals.py:345-346`; `_after_approval_commit`; `_apply_approval_status`; `outcomes.py:79` | `ApprovalStatus.CANCELLED`; close at the transition; `approval.cancelled`; a `system:` actor never writes `denied`; a command on a terminal goal writes nothing | Fresh-12 F12-03, F12-04; probe A15 |
| G-7 | R5-DENY-2 (expiry) | `bootstrap.py` | pass `approval_ttl_seconds` with default `None` (Agent 1's F19-6) | Fresh-12 F12-05 |
| G-8 | R5-EXEC-1/2/4 | `engine.py:1814, 5782, 5899, 5912, 5927, 5964, 5978, 6005, 6034`; `registry.py:208-216`; `authz.py:112-113` | one `replay_safe(spec)`; declared flags on the request, or defaults `False` | Fresh-11 `test_omitted_retry_safe_on_mutation_causes_retry`, `test_string_retry_safe_false_causes_retry_of_mutation`, `test_minimal_actionspec_defaults_are_fail_closed` |
| G-9 | R5-EXEC-3 | `registry.py` `to_dict` | expose `*_declared` in `to_dict()` and `capabilities_summary()` | Fresh-11 audit §E |
| G-10 | R5-DENY-4 (coordinator item 3, F07b) | fingerprint and summary | ordered role set; legacy primary-only only for a single-role action with equal `params_digest`; bind the actor chain and the replay declaration | Fresh-03 r01–r07, l04–l06, l09, v04; Fresh-11 `test_authz_fingerprint_sensitive_to_retry_safe` |
| G-11 | R5-DENY-5 (coordinator item 3, Agent 22) | every denial sink | redact every declared role; scrub URL userinfo, query and fragment | Fresh-03 s04, s06, s07a, s07b, s08 |
| G-12 | R5-MEM-1 (coordinator item 4) | `promotion.py:95-134` | cross-check `verification.outcomes`, `failures` and `authorization.denials` for every passed step | probe B3, B4, B10, B11, B12 |
| G-13 | R5-MEM-2/4/6 (coordinator item 4) | `cognition/store.py:233+`; `cognition/state.py:41-56`; `cognition/deriver.py:235-268`; `memory/store.py` `prune` | `guard_beliefs` at derivation, write and read; key it on the claim, not the category; `_revalidate` excludes on exception; prune retires or quarantines orphaned claims | Fresh-08 MEM-04…06, 09, 10, 13; probe M1, M2, M3b, M4, M7, M8 |
| G-14 | R5-MEM-5 (coordinator item 4) | `cognition/strategy.py`; `memory/retrieval.py:87, 117` | durable per-subject active view; no flat failure salience | Fresh-08 MEM-01…03, 07, 08, 11, 12, 14 |
| G-15 | R5-RECOVER-2 | the ported fence | derive the fence from the ledger, journal and recovery records alone | probe A12, A13; Agent 23's matrix |

The filesystem-durability question (coordinator item 5) is Agent 5's and Agent 23's; this contract says only that a durability claim needs its guarantee named, and that no clause here depends on one.

---

## 6. Coordination

- **Fresh-04** (PR #70): D5 and C15 are decided — assert rejection at construction and required-plus-flag at `from_dict`; C13 — assert that the task row keeps the plan; C11 — once P6 is decided, assert the permission claim. Keep the D7–D10 node IDs. These are edits to Fresh-04's own matrix; I did not make them.
- **Agent 10** (Issue #78): challenge `contract_model_r5.py` row by row against `decision_table_r5.json`. The five rows I most want attacked: `required=False, optional=False`; a plan with no required work whose postcondition is satisfied; a `superseded_plan` closure while the task is still running; a required denial together with a required in-doubt step; the optional-denial permission claim. A counterexample that breaks a row is worth more to me than a confirmation.
- **Agent 15**: confirm the 32 declaration rows and the `required=False` spelling as the one persisted form.
- **Agent 21**: run the terminality probes against the R5-TASK and R5-GOAL rows — `fenced`, `budget_used = 2`, and the later call.
- **Agents 14/19**: R5-DENY-4 is the binding principle; the approval contract is yours. **Agent 16**: the operator view must show the blocker token and `decision_actor`. **Agent 11**: R5-EXEC-1/3. **Agents 18/22**: R5-DENY-5. **Agent 24**: R5-MEM-1…6. **Agent 30**: the GOAL-9 producer.
- **Agent 1**: three decisions are needed — P2, P5, P6 — and acknowledgement of the three refinements in §0.
- **Agent 6**: blocked; no Round 5 candidate SHA exists. §5 is the specification, not a request to act now.

---

## 7. Limitations

1. Local sandbox evidence only. No GitHub Actions run exists for any SHA, and the pin has no commit status checks. Nothing here is CI.
2. The full repository suite on the pin was not run by Agent 3; Fresh-01's and Fresh-11's numbers are cited as theirs.
3. Fresh-12 F12-02 and F12-07, and every Fresh-03 case, are reproduced by suite re-run on the pin (same node IDs, same counts); I did not write independent probes for them.
4. R5-TASK-2 (the required in-doubt episode label) and the `work_skipped` goal token were not probed on the pin; they are marked INCONCLUSIVE or unprobed rather than passed.
5. The Round 5 model is a decision model, not an implementation. Its 77 pins hold the model's own decisions; they say nothing about any `arion/` tree. Conformance of an implementation is established only by the gates on an exact SHA.
6. The cross-check covers report §14.1 (112 rows, parsed) and addendum §3.5 (10 rows, transcribed by hand). §14.3 and §14.4 are encoded as the model's goal rows and were compared by reading; §14.5 (later-success correction) is not re-modelled in Round 5.
7. Lineage counts are tool-dependent (Fresh-04 and Fresh-11 report this). I cite tree and blob OIDs instead.
8. P2, P5 and P6 are open. If Agent 1 decides otherwise, the affected rows are named in §0 and no other row changes.

---

## 8. Evidence index

All under `docs/coordination/agent-evidence/agent-03/` on `arena/b359d664-arion`.

| file | sha256 | what |
|---|---|---|
| `round5_probe.py` | `c2ae250ffb6f3e4ad09b2467385c16459a9479350da14a327a58711e6592dadb` | the Round 5 pin probe (sections N, R, A, T, M) |
| `round5_probe_5c505a4.txt` | `388b522ed6c662e32661645ad291f67ef77c24a1b83cfe5d1c213384db7bb8a4` | its output on the pin, exit 0 |
| `candidate_review_5c505a4.txt` | `8583bb3f241f0a55da6678ef24d96ae54c7b439819e75a7ec0d94883940150d2` | Round 4 probe re-run on the pin, exit 0 |
| `r5_fresh04_on_5c505a4.txt` | `a2ee0fd6a42baf098d25c32e53c6994fde10f2942bcb8100919671b521c9f071` | Fresh-04 matrix, 25 passed / 7 failed |
| `r5_fresh08_on_5c505a4.txt` | `fe0f6a035067347f80627b5d7f07875d588c1bcdbf2639f2c3df12e2f09d8f07` | Fresh-08 module, 5 passed / 14 failed |
| `r5_fresh11_on_5c505a4.txt` | `9d99cdc6d7033f567d85e188b56bb27694a51eb57566852f18ffbba7f3f7c7d0` | Fresh-11, 9 passed / 4 failed |
| `r5_fresh12_on_5c505a4.txt` | `a620115ce978f6cf80a30fbbf5b8ca3ca8bf6529a7c00b0af07a33b5d9759c9b` | Fresh-12, 4 passed / 6 failed |
| `r5_fresh03_on_5c505a4.txt` | `8b76d94dd1b7b1c874557deb17f608b7fb20c26be766b3e09e519fa3a2921438` | Fresh-03, 16 passed / 22 failed |
| `contract_model_r5.py` | `4de834e6c00096bd7260607cbde35c7eb89369a6dfb5f8fe179332df56cbbb14` | the Round 5 contract model (pure functions) |
| `test_contract_model_r5.py` | `65a751a486d633a2e353aeb634b68fbe82aa798fe5fc85977be46990fb46fa77` | 77 pins |
| `crosscheck_r4_r5.py` | `a3a8f7bfefded20c5f937b65a69746b628a2e79a5377949a044d9f14b59be5d2` | Round 4 §14.1 and addendum §3.5 cross-check |
| `decision_table_r5.md` | `ecf8121b3ea84edaf189866d8199b648d5992279529471ba477f1ad62f7392c4` | 237 table rows |
| `decision_table_r5.json` | `192c8f7170eba64582eb9e5ca9ae8f2be5141c286b3311c0b72677dbf9a9d4c6` | the same rows, machine-readable |
| `r5_model_run.txt` | `604e1ba85fe31f0230b26a792ca2398a150bee42e9ea6b6bce9e18148d798004` | model run, cross-check and pytest output with exit codes |

---

## 9. Publication

- This report and the evidence above are committed on `arena/b359d664-arion` and published through PR #60 (open, unmerged, base `coordination/30-agent-work-orders-2026-12-05`).
- Issue comments are not available to this session's token (`gh issue comment` → `Resource not accessible by integration`, recorded in `registry-entry-issue61-2026-12-05.md`). The complete response is therefore in the PR #60 conversation, with a registry entry under `docs/coordination/agent-evidence/agent-03/`.
- No owner relay, no merge, no force-push, no branch movement, no deployment, no release. The frozen ref `candidate/reliability-2026-12-05` is unchanged at `5c505a413de867d485a53ad8d66da5bd097cb9c2`.
- **Current decision remains: HOLD / NOT READY.**
