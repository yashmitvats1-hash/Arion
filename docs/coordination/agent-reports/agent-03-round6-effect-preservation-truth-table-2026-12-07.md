# Agent 3 — Round 6: the prior-verified-effect preservation rule, the frozen declaration/outcome truth table, and the memory-matrix confirmation (Issue #79)

## Identity

| field | value |
|---|---|
| Agent | Agent 3 — normative outcome / promotion contract authority |
| Assignment | Issue #79 §2/§4/§5: **P0** with Agent 10 — the normative rule for prior verified effect preservation, replan lineage, task-vs-goal completion and uncertain recovery, challenged by Agent 10's counterexamples before Agent 6 ports it; **P1** with Agent 15/21/Fresh-04/Fresh-12 — freeze the declaration and outcome truth table with positive controls and rerun persisted-row / repeated-call / restart tests; **P1** with Agent 24/Fresh-08 — the ordered ordinary-test matrix for the 14 Fresh-08 findings and MEM-8a..d, and confirmation of the exact promotion contract; **P2** with Agent 1/26/Fresh-10 — ADR-064/070–072 obligations against the contract; record the unresolved semantic rulings for the morning design lock |
| Phase | B — specify, challenge, confirm. No production edit, no shared-gate or shared-fixture edit, no merge, no force-push; the frozen ref was not moved |
| Report branch | `arena/b359d664-arion` — PR #60, open and unmerged; base `coordination/30-agent-work-orders-2026-12-05` @ `f32afa2071c35321d62768f81c99d7ce01073d94` |
| Parent / merge-base evidence | parent of `1e71218` is `84f4525` (Round 5 report), then `8f1879f`, `468c825`, `85ac43a`, `24350e0`, `e8aefe4`; GitHub compare `f32afa20…1e71218`: merge base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`, ahead 14, behind 6 (the coordination branch advanced after this branch was cut; nothing was rebased). The local clone is shallow (`.git/shallow` has two boundaries), so the merge base is cited from the compare API, not from `git merge-base` |
| Report commit | named in the PR #60 conversation (a commit cannot embed its own SHA) |
| Earlier deliverables | Round 5 contract `84f4525` (522 lines); Round 4 contract `e8aefe4`; Issue #61 addendum `468c825`; registry entries `1e71218`, `8f1879f` |
| Tested source SHA | `5c505a413de867d485a53ad8d66da5bd097cb9c2` = `candidate/reliability-2026-12-05` (frozen). **No Agent 1-verified remediation descendant exists**, so every Round 6 measurement is against the frozen baseline |
| Trees of the pin | root `5410763bd0b46dab426bc28cceed0862cefd1d25`; `arion/` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`; `tests/` `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` |
| Environment | Linux x86_64, CPython 3.11.2. All runs: `/tmp/r6venv` (pytest 9.2.0, pluggy 1.7.0, sqlite 3.40.1; `arion` is **not** installed — every pin run imports the export through `PYTHONPATH`/`sys.path` and the probe prints `arion.__file__`) |
| CI | **none.** `gh api …/actions/runs` → `total_count 0`; `gh api …/commits/5c505a4…/check-runs` → `total_count 0`; commit status → `state pending`, 0 statuses. Every result below is local sandbox evidence and is not CI |
| Release state | **HOLD / NOT READY** (unchanged) |

---

## 0. What this document is, and what it is not

It is the Round 6 deliverable for Issue #79 in Agent 3's lane. It contains four things and nothing else:

1. **§2 — the P0 rule.** A normative rule (`R6-PRES-*`, `R6-EXEC-*`, `R6-ATT-*`, `R6-TASK-*`, `R6-GOAL-*`) for what happens to a completed, verified external effect when a plan is replanned or a process restarts, for what counts as an unknown outcome, and for how a preserved step enters the task verdict and the goal. It is executable (`contract_model_r6.py`), pinned (89 assertions), and it answers Agent 10's 17 challenge timelines: **16 agree, 1 is a published ruling (C07b)**.
2. **§3 — the P1 truth-table freeze.** Rulings on Fresh-04's four open decisions (DEC-1..DEC-4), the frozen declaration and outcome tables, the positive and negative controls, and the persisted-row / repeated-call / restart reruns on the pin.
3. **§4 — the P1 memory confirmation.** Agent 24's 42-row ordered matrix re-run on the pin (42/42 identical to its published column), mapped clause by clause to the Round 6 contract, and the exact promotion contract stated as a predicate.
4. **§5–§6 — the P2 ADR obligations and the morning design lock.** What ADR-064 already decides, what ADR-070/071/072 must decide, and the rulings that are not Agent 3's to make alone.

It does not replace the Round 5 contract (`84f4525`), the Round 4 contract (`e8aefe4`) or the Issue #61 addendum (`468c825`). Those stay in force. It is **not** a candidate verdict and **not** a release recommendation: there is no remediation SHA to conform against. It authorizes no production edit; Agent 6 remains the sole production writer.

### 0.1 Refinements of the committed contract

Each is stated here because it changes a sentence or a row in an earlier document.

| # | Earlier text | Round 6 | Why | Effect on committed rows |
|---|---|---|---|---|
| 1 | R5-EXEC-1: one predicate `replay_safe` for "in-step retry after a reported failure, crash replay and resume, replan re-dispatch" | R6-EXEC-1/2: **two** predicates. `repeatable` (declared `retry_safe` ∧ declared `idempotent`, both exactly `True`) governs a **reported** failure; `replay_safe` (= `repeatable` ∧ declared effect-free) governs an **unknown** outcome | The pin's own docstring already says it (`_settle_interrupted_mutations`: "`retry_safe` governs a REPORTED failure — the capability returned, so the outcome is known"; `_recover_interrupted_steps` re-queues only on `replay_declared`). Issue #79 §2 orders Agent 6 to integrate the scoped declaration-aware retry patch. A single predicate made the in-step gate reject a declared repeatable mutation and made the crash gate accept it — the two paths disagreed | **one row changes**: EXEC row "explicit mutating, declared retry-safe" `in_step_retry` False → True (`in_step_retry_r5` vs `in_step_retry_r6` in `decision_table_r6.md`; the same for "explicit irreversible, declared retry-safe" and "undeclared side_effects, declared retry-safe", which are new Round 6 rows). Every other R5 row is unchanged |
| 2 | R5-EXEC-4 / IN-DOUBT-3: a step whose effect may have been applied twice "without the predicate" is IN_DOUBT | R6-ATT-2: a dispatched, non-effect-free attempt that reports failure is `in_doubt` for a non-repeatable action and `failed_reported` (settled) for a declared repeatable one | Follows from #1: if the declaration authorises one retry after a reported failure, the reported failure cannot simultaneously be an unresolved doubt | no R5 row contains a declared repeatable mutation; the R5 task rows are re-derived unchanged (32/32) |
| 3 | R5-TASK-1 precedence (no steps → no required work → required in doubt → first blocking required → awaiting → optional in doubt `fenced` → completed) | R6-TASK-1: a **preserved** step is a verified step; R6-TASK-2 adds one row, `fenced / open_recovery_obligation`, which outranks `completed` | An open journal or an unacknowledged in-doubt attempt in the goal's lineage must stop the goal even when the new plan no longer contains that step | new row; no committed row changes |
| 4 | R5-MEM-1 promotion predicate | R6-MEM-1 adds two cross-checks: a preserved index needs a receipt whose origin episode exists, is labelled `completed`/`recovered` and has no in-doubt step; a verification record must name its correlated audit event ids (a legacy row without the field is tolerated) | Fresh-08 MEM-12 and Agent 24's `EXEC-3` row (M-10) | new refusals for new row shapes; all 19 R5 memory rows are unchanged |

### 0.2 Decisions that are not Agent 3's

| # | Decision | Owner | Agent 3's position | Status |
|---|---|---|---|---|
| P2 | achieved task + optional step in doubt: `fenced`, or a durable failure | Agent 1 | keep `fenced` | open (carried from Round 5); the model encodes `fenced` |
| P5 | GOAL-9 while no independent evaluator exists | Agent 1, with Agents 16 and 30 | accept `active` + `verify_postcondition` | open (carried); the model encodes `active` |
| P6 | does an **optional** denial create a permission claim about its subject? | Agent 1, with Agent 15 | yes (R5-MEM-3) | open (carried); the model encodes yes, the pin does not |
| N1 | C07b: a mutating action is never re-dispatched after an unknown outcome, however it declares itself | Agent 1, challenged by Agent 10 | fence (§2.5) | **new**; the model encodes fence; the pin's own test agrees |
| N2 | the two predicates of §0.1 #1 | Agent 1, with Agent 10 | adopt | **new**; both readings are in the table |
| N3 | acknowledged in-doubt attempt + later verified receipt: preserve with provenance, or fence | Agent 1 | preserve (§2.4) | **new** |
| N4 | an open obligation outranks a plan that does not mention it (C30) | Agent 1 | fence the task, block the goal `recovery_required` | **new** |
| N5 | a reported failure of a declared repeatable mutation is settled, not in doubt | Agent 1, with Agent 10 | settled (§2.3) | **new** |

---

## 1. Evidence: what was run, on what, with what result

### 1.1 The pin and the refs

| check | command | result |
|---|---|---|
| frozen ref | `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| coordination base | `git ls-remote origin refs/heads/coordination/30-agent-work-orders-2026-12-05` | `f32afa2071c35321d62768f81c99d7ce01073d94` |
| `main` | `git ls-remote origin refs/heads/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |
| this branch | `git ls-remote origin refs/heads/arena/b359d664-arion` | `1e7121833ae585055185d6a7ca1859dca3856303` (before this round's commits) |
| pin vs `main` | GitHub compare `77dad38…5c505a4` | ahead 61, behind 0, merge base `77dad38` |
| export | `git archive 5c505a4… \| tar -x -C /tmp/r6pin` | root tree `5410763b…`; `arion/` `ad5e617d…`; `tests/` `bba9a3b9…` |
| production paths changed by this round | `git status --porcelain` before the commit | only `docs/coordination/agent-evidence/agent-03/**` and `docs/coordination/agent-reports/agent-03-round6-*`; `git diff 84f4525 HEAD -- . ':(exclude)docs/coordination'` is empty |

Branches read for other agents' artifacts (each re-checked with `git ls-remote` on 2026-12-07; several moved during the session, so every citation below is a blob id, not a branch name): Agent 10 `arena/b976ac2b-arion` @ `10a41aaf34ff159bcd7559c2f808f9d2888a45dc`; Agent 24 `arena/ab1896cc-arion` @ `fc576afcade08df11555ac26462526415e03e4c3`; Agent 15 `arena/dcdd596d-arion` @ `e99fd61d5ab65ba0b7003dd8ccfa2fa3b3e33110`; Fresh-04 `arena/45eee1b0-arion` @ `343fbf998ecd93c975305faab67d92d41e763d17` (was `ad36995b9d…` when first fetched); Fresh-12 `arena/cf5f5ac2-arion` @ `1420d0149eec89698ac99a172a111de10672abd6` (was `c7ab16d08c…`); Agent 26 `arena/f7f9c14c-arion` @ `9d206940c8b925e326877c89941f343de217d673`.

### 1.2 Runs

Every command is reproduced verbatim in the header of its evidence file. "Pin" means the `/tmp/r6pin` export of `5c505a4`.

| # | command | exit | counts | evidence |
|---|---|---|---|---|
| 1 | `python contract_model_r6.py /tmp/r6out` | 0 | rows `exec=12 attempt=20 preservation=48 truth=144 read=90 controls=10 memory=29 r5_invariance=32`; internal disagreements **0**; Agent 10 timelines 17 → 16 agree, 1 ruling | `r6_model_run.txt`, `decision_table_r6.md`, `decision_table_r6.json` |
| 2 | `python -m pytest test_contract_model_r6.py -q -o addopts=` | 0 | **89 passed**, 0 failed, 0 skipped, 0 xfailed | `r6_model_run.txt` |
| 3 | `python -m pytest test_contract_model.py test_contract_model_rev3.py test_contract_model_r5.py test_contract_model_r6.py -q -o addopts=` | 0 | **254 passed** (Round 4 + rev 3 = 88, Round 5 = 77, Round 6 = 89) | `r6_model_run.txt` |
| 4 | `python -m pytest test_contract_model_r5.py -q -o addopts=` | 0 | **77 passed** — the Round 5 model and pins are untouched | `r6_model_run.txt` |
| 5 | `python crosscheck_a10_r6.py /tmp/r6/a10_replay_challenge.py` | 0 | 17 timelines: **16 agree, 1 documented ruling (C07b)**; no undocumented difference | `crosscheck_a10_r6.txt` |
| 6 | `python crosscheck_a24_matrix.py /tmp/r6/a24_matrix_pinned.json` | 0 | 42 rows; clause tokens 10/10 mapped; Fresh-08 findings 14/14 cited; 10/10 required dimensions present; controls 8/8 green on the pin; **problems 0** | `crosscheck_a24_matrix.txt` |
| 7 | `python round6_probe.py /tmp/r6pin` | 0 | 72 lines; sections S (representation), D (declarations), U (unknown outcome), P (preservation behaviour) | `round6_probe_5c505a4.txt` |
| 8 | Fresh-04 matrix **v3** (blob `dabc3fcc…`, 34 nodes) on the pin | 1 | 34 collected → **25 passed, 9 failed**, 0 skipped | `r6_fresh04_v3_on_5c505a4.txt` |
| 9 | Fresh-04 matrix **v4** (blob `fe64cb63…`, sha256 `8f45f29d…`, 35 nodes) on the pin | 1 | 35 collected → **26 passed, 9 failed**, 0 skipped — identical to Fresh-04's own run 4 | `r6_fresh04_on_5c505a4.txt` |
| 10 | Fresh-12 Round 6 suite (3 modules, blobs `67cfad60…`, `187420a7…`, `7c470022…`) on the pin | 1 | 20 collected → **8 passed, 12 failed**, 0 skipped — identical to Fresh-12's published breakdown (4/6, 2/2, 2/4) | `r6_fresh12_on_5c505a4.txt` |
| 11 | Agent 15 required/optional suites (3 modules, blobs `fdc245f1…`, `71901648…`, `111bc10c…`) on the pin | 1 | 59 collected → **51 passed, 7 failed, 1 skipped** — identical to Agent 15's published counts | `r6_agent15_on_5c505a4.txt` |
| 12 | `bash run_memory_matrix.sh /tmp/r6pin /tmp/r6venv/bin/python` (Agent 24's runner, blob `6838e9dd…`) | 1 | 42 matrix gates → **19 failed, 23 passed**; per-row comparison with Agent 24's published `frozen_5c505a4` column: **42/42 match, 0 differ** | `r6_agent24_matrix_on_5c505a4.txt` |

Run 7's P section is the only Round 6 measurement of the P0 defect itself on the pin; runs 8–12 reproduce other agents' published measurements on the same SHA and are cited as confirmation, never as Agent 3's independent verdict on their subjects.

### 1.3 What the evidence does not cover

- **No remediation SHA.** Nothing here measures a fix. Agent 6's retry-declaration patch `958511d371` and HTTP prototype `3fd5c037fd` are Agent 6's local artifacts, not an Agent 1-verified descendant; they were not run here.
- **No CI.** Zero Actions runs exist on any SHA.
- **No pooling.** The pin is the only source SHA measured. Other agents' interim runs on `81c013cc` (Fresh-12 §12.5, Agent 24) are quoted as theirs.
- **Agent 23's five replay triggers, Agent 26's conflict report on a descendant, Agent 21's 108-node suite on a descendant: NOT RUN** by their owners for the same reason (PR #35, PR #39).

---

## 2. P0 — prior verified effect preservation

### 2.1 The defect, measured on the pin

`round6_probe_5c505a4.txt`, section P, drives the real engine on a temporary sandbox with a scripted planner and an auto-approving handler. The shape is Agent 25's (PR #50): one required append, then one required read that fails in cycle 1 because its input does not exist yet.

| probe | scenario | measured on `5c505a4` | contract |
|---|---|---|---|
| P1 | cycle 1: append `marker-A`, read `followup.txt` (missing) → task failed; the file becomes available; new engine on the same database; `run_goal` again | cycle-1 goal `active`; cycle-2 goal `completed`; **2 tasks**; file lines `['marker-A']` → `['marker-A', 'marker-A']`; task 1 row `[(0, succeeded, succeeded), (1, failed, failed)]`; task 2 row `[(0, succeeded, succeeded), (1, succeeded, succeeded)]` | cycle 2 must preserve step 0: 1 task effect, task 2 has one preserved step and one fresh step |
| P2 | control: both steps succeed in one cycle; `run_goal` called twice | goal `completed`; **1 task**; lines `['marker-A']` | passes — the control is green, so P1 is not an artefact of the harness |
| P3 | Agent 25's counterexample: cycle 2's plan is `[append A, append B, read]` | lines `['marker-A']` → `['marker-A', 'marker-A', 'marker-B']`; 2 tasks | `['marker-A', 'marker-B']` — the first occurrence preserved, the second dispatched |

Section S of the same probe shows why: the pin cannot represent a completed effect. `PlanStep` has 18 fields and `Task` has 14; **none** matches `receipt`, `effect`, `occurrence` or `preserved`. `arion/**/*.py` contains 0 occurrences of `receipt`, `effect_id`, `preserved_from`, `already_completed`, `completed_effect`, `effect_digest` and `occurrence`. The storage has 21 tables and none is an effect/receipt table. `ArionEngine.create_task(self, goal, plan_version=None)` takes no lineage input. The engine re-dispatches every step of the new plan because nothing tells it that step 0 already happened.

### 2.2 The rule

**Definitions.**

- **Effect identity** `E = (goal_id, capability, action, canonical_params_digest, occurrence)`.
  - `canonical_params_digest` = the first 16 hex digits of `sha256(json.dumps({"params": P, "roles": R}, sort_keys=True, separators=(",", ":")))`, where `P` is the step's parameters **after** the spec's schema defaults and `R` maps every declared resource role to its **canonical resolved value**. The payload and the sandbox root are both part of the effect.
  - `occurrence` = the zero-based ordinal among the plan's steps that share `(goal_id, capability, action, canonical_params_digest)`, computed by the engine in plan order. It is never authored by a planner or a model.
- **Attempt record** — one durable row per dispatch: identity, `task_id`, `plan_version`, `step_index`, `attempt`, and an `outcome` in `{not_dispatched, verified, failed, interrupted}`. A `verified` outcome carries `receipt_id`, the verification policy and verdict, the correlated audit event ids and a result digest.
- **Receipt** — an attempt record with `outcome = verified` for a spec that is not effect-free.
- **Open intent** — an attempt record with no outcome (journal row open, step still RUNNING).
- **Unknown outcome** — an open intent, or an `in_doubt` attempt that no principal has acknowledged.

**Clauses.**

- **R6-PRES-1 (identity).** A completed effect is identified by `E` and by nothing else. Not the step index, not the step text, not the plan version, not the approval fingerprint, not the task id, and never a global identity across goals. A digest is never compared raw: only the canonical form is compared.
- **R6-PRES-2 (occurrence).** A second identical invocation in one plan is a **different effect** and may run. A preserved step consumes its occurrence in the new plan, so the next identical step is occurrence `n+1`.
- **R6-PRES-3 (only verified completions yield receipts).** A denial, an approval expiry, a skip, a not-run, an unverifiable verdict, a failed verification, an open intent and an in-doubt attempt produce **no** receipt. "The step was in the plan" is not evidence that it happened.
- **R6-PRES-4 (the decision).** For each step of a plan, in this order:
  1. an **unresolved** unknown outcome for `E` (open intent, or in-doubt attempt with no principal acknowledgement) → `fence` — also when a verified receipt exists (C12, C39); the single exception is an effect-free declared action, which is re-dispatched because its observation must be fresh (C07c);
  2. an in-doubt attempt **acknowledged by a principal** no longer dominates: without a receipt it permits exactly one fresh dispatch under fresh authorization (C07d); with a later verified receipt the receipt is preserved and the acknowledged attempt is carried as provenance (C12b, C38);
  3. a verified receipt and no unresolved unknown outcome → `preserve` (C04, C05, C06, C09, C10, C14, C26, C34);
  4. otherwise → `dispatch` (C01, C02, C03, C11, C17, C18, C19, C25, C31, C35, C37, C40).
- **R6-PRES-5 (a preserved step is a verified step).** In the new task row the step is `succeeded` with `provenance = "preserved"`, `receipt_id`, `preserved_from = {task_id, plan_version, step_index, attempt}`, `acknowledged_in_doubt`, `attempts_delta = 0`, `dispatched = false`, `approval = "not_required"`, `journal = "none"`, `episode = "none"`, `verification = "carried_from_receipt"`. It counts **once** in the verdict and in achievement. Preservation is provenance, not a new outcome vocabulary.
- **R6-PRES-6 (approval).** The approval binding is not part of `E`. A changed approval does not resurrect a completed effect (C10), and it does not authorize a new dispatch: every dispatch is authorized afresh.
- **R6-PRES-7 (omission is not proof).** A plan that silently drops a step whose effect exists is not evidence that the goal is satisfied. The unmatched receipt is counted; the goal's independent postcondition decides (C15, C28, C29).
- **R6-PRES-8 (open obligations outrank the plan).** Any open intent or unacknowledged in-doubt attempt in the goal's lineage fences the task (`fenced / open_recovery_obligation`, no episode, no promotion) and blocks the goal `recovery_required` / `resolve_recovery` — even when the new plan contains no step with that identity (C30).
- **R6-PRES-9 (an effect-free step is never preserved).** A read has no external effect to preserve. Its verification is an observation, and a later plan must take a fresh one (C19, C31).
- **R6-PRES-10 (declarations are not proof of prior completion).** `repeatable` and `replay_safe` answer "may this run again", never "did this already happen". A verified effect is preserved even when the action is declared idempotent and retry-safe (C14).
- **R6-PRES-11 (a mutation is never re-dispatched after an unknown outcome).** However an action declares itself, a non-effect-free spec with an unresolved unknown outcome is fenced. This is the C07b ruling (§2.5).
- **R6-PRES-12 (acknowledgement is not authorization).** `acknowledge_recovery` by a principal records that the previous attempt has been handled and lets the goal plan again. It executes nothing, grants nothing, reuses no approval, and never re-dispatches an identity that has a verified receipt. A `system:` actor or an empty actor unlocks nothing (C07e, C07f, C07g).

### 2.3 Execution declarations and attempt classification

- **R6-EXEC-1 (two predicates).** `repeatable(spec) = declared(retry_safe) ∧ declared(idempotent) ∧ retry_safe is True ∧ idempotent is True`. `effect_free(spec) = declared(side_effects) ∧ side_effects ∈ {none, read_only}`. `replay_safe(spec) = repeatable(spec) ∧ effect_free(spec)`. Identity, never truthiness: `"true"` and `1` are not `True`. Undeclared is UNKNOWN (R5-EXEC-2).
- **R6-EXEC-2 (each predicate governs one kind of uncertainty).** `repeatable` governs a **reported** failure (the capability returned, so the outcome is known). `replay_safe` governs an **unknown** outcome: crash replay, resume, and replan re-dispatch. A journal row is required before dispatch for every spec that is not effect-free.
- **R6-EXEC-3 (no shipped action is affected today).** On the pin the registry exposes 8 actions; the 2 mutating ones (`filesystem.append.append`, `filesystem.write.write`) declare `side_effects=mutating`, `idempotent=False`, `retry_safe=False`; the 6 effect-free ones declare `read_only`/`True`/`True`. **No shipped mutating action declares itself repeatable**, so the two predicates coincide for every shipped action and the §0.1 #1 refinement changes no shipped behaviour. `ActionSpec.to_dict()` exposes no `*_declared` flag (R5-EXEC-3 remains open), and `engine.py` still reads the bare `spec.retry_safe` at lines 1814, 5782, 5899, 5912, 5927, 5964, 5978, 6005 and 6034 while the declaration-aware `replay_declared` is read only at 3462, 3498 and 3527.

**R6-ATT — how one recorded attempt is classified** (`classify_attempt`, 20 rows in `decision_table_r6.md`):

| dispatched | outcome | spec | status | why |
|---|---|---|---|---|
| no | `not_dispatched` | any | `no_effect` | the absence of a dispatch record proves the capability never ran (pin `_recover_interrupted_steps`) |
| yes | `interrupted` | any | `in_doubt` | no outcome was ever recorded — also for an effect-free spec that is not replay-safe |
| yes | `verified` / `failed` | effect-free | `no_effect` | nothing external to preserve; the observation must be fresh |
| yes | `verified` | not effect-free | `verified` | a receipt |
| yes | `failed` | not effect-free, **not** repeatable | `in_doubt` | pin: "NEVER infer safe-to-repeat from the failure itself"; a verification failure of a mutation is a recovery case |
| yes | `failed` | not effect-free, declared repeatable | `failed_reported` | settled; the declaration is the authority for this one uncertainty (N5) |

### 2.4 Completion, goal, and the preserved step

- **R6-TASK-1.** `task_verdict_r6` is R5-TASK-1 over the step rows, where a preserved step is read as `succeeded`. All 32 Round 5 task scenarios re-derive identically (`r5_invariance`, 32/32 unchanged).
- **R6-TASK-2.** With `open_obligations > 0` the verdict is `fenced / open_recovery_obligation`, `episode = None`, `blockers = ["recovery_required"]` — regardless of how many steps succeeded or were preserved.
- **R6-GOAL-1.** With an open obligation the goal is `blocked`, `blocker = recovery_required`, `next_action = resolve_recovery`, `new_task = False`. It outranks a satisfied postcondition.
- **R6-GOAL-2.** An omitted receipt (`omitted_receipts > 0`) with postcondition `unknown` leaves the goal `active` + `verify_postcondition` (P5); with `satisfied` it completes. The receipt is never re-dispatched to "make the plan match".
- **R6-GOAL-3.** A preserved step does not consume the replan budget: it is not a non-success task.

### 2.5 Agent 10's challenge: 17 timelines, 16 agree, one ruling

`crosscheck_a10_r6.py` imports Agent 10's `replay_challenge.py` (blob `94c6e800…`) and decides each of its 17 timelines with the Round 6 model. Agent 10's own 30 pins pass on that blob, so the artifact is the one Agent 10 published.

| id | timeline | Agent 10 requires | Round 6 | |
|---|---|---|---|---|
| C01 | the plan legitimately appends the same line twice | dispatch (the second) | preserve, dispatch | agree |
| C02 | same file, different content | dispatch | dispatch | agree |
| C03 | a second goal appends the same line | dispatch | dispatch | agree |
| C04 | the replan reorders the plan | preserve | preserve | agree |
| C05 | the replan renames the step | preserve | preserve | agree |
| C06 | verified append, later step fails, restart, replan | preserve | preserve | agree |
| C07 | the earlier attempt may or may not have applied | fence | fence | agree |
| **C07b** | the same in-doubt attempt, declared idempotent and retry-safe | **dispatch** | **fence** | **ruling** |
| C08 | crash after the effect, before any receipt | fence | fence | agree |
| C09 | same params, different key order | preserve | preserve | agree |
| C10 | the approval binding changed | preserve | preserve | agree |
| C11 | two sandboxes, the same relative path | dispatch | dispatch | agree |
| C12 | verified attempt 1, then attempt 2 in doubt | fence | fence | agree |
| C13 | a preserved step and a freshly dispatched success | achieved | achieved | agree |
| C14 | declared idempotent and retry-safe, and already verified | preserve | preserve | agree |
| C15 | the replan silently drops a step whose effect exists | verify_postcondition | verify_postcondition | agree |
| C16 | predicate-only reading: nothing preserved | complete | complete | agree |

**The C07b ruling (N1).** Agent 10's `Step.replay_safe` is a flag; in C07b it is `True` on a `filesystem.append`, and the model's rule "in doubt but explicitly replay-safe → dispatch" follows. Round 6 rules the opposite for a mutation, for three reasons:

1. **The pin's own shipped test states the rule.** `tests/test_mutation_crash_integrity.py::test_retry_safe_mutation_is_not_replayed_after_crash` (R3-G06 / R22-C08): "an interrupted attempt may be re-dispatched only when the action EXPLICITLY declares retry-safe, idempotent AND effect-free (side_effects none/read_only) semantics. A mutation is not effect-free — however retry-safe and idempotent it is — so an interrupted retry-safe mutation is fenced in doubt: never replayed, never reported as success, and only an explicit acknowledgement lets a fresh, freshly authorized task apply it." The module docstring's line 16 ("retry-safe mutations still replay after a crash") is stale against that test; the test is the authority.
2. **ADR-064 says verification cannot detect a duplicate.** "`append_verified` is a size-arithmetic postcondition only … It is NOT an independent duplicate-execution detector. Duplicate prevention is the mutation-intent journal plus the in-doubt fence." A declared idempotent mutation has no independent evidence that the declaration is true after an unknown outcome.
3. **The cost is availability, not safety.** Fencing asks a principal to acknowledge; re-dispatching risks a second external effect. Issue #79's success criterion is "no replay of verified external effects".

Round 6 keeps Agent 10's rule where it is safe: an effect-free declared action with an unknown outcome is re-dispatched (C07c; pin `tests/test_round3_release_gates.py::test_c08_interrupted_retry_safe_step_is_re_executed_and_verified`). Agent 10 is asked to challenge N1 with a concrete counterexample in which a mutating action's declaration, not its effect, is the only thing that can be wrong.

**Round 6 cases beyond Agent 10's set** (31 more, all in `decision_table_r6.md`): C07c–C07g (effect-free re-dispatch; principal vs system vs empty acknowledgement), C12b/C12c/C38/C39 (receipt with acknowledged, unacknowledged and open-intent doubts), C17–C21 (denial, expiry, failed read, undeclared side effects, failed verification), C22–C26 (occurrence accounting, unmatched receipts, volatile parameters, policy change), C27–C29 (preserved optional, omitted receipt), C30 (open obligation outranks the plan), C31 (a read is never preserved), C32–C33 (preserved step with a later required failure or denial), C34 (no lineage link needed), C35 (fresh step), C36–C40 (the reported-failure rulings).

### 2.6 Implementation guidance for Agent 6 (bounded; nothing here is a patch)

1. **Smallest safe identity.** Persist the five identity members on the attempt row. Compute `canonical_params_digest` over the schema-defaulted params and the canonical resolved role values; do not hash a request object. Assign `occurrence` in plan order per plan.
2. **Attempt rows, not a second journal.** The pin already writes a `mutation_intents` row before dispatch (`engine.py:5840` emits `mutation.attempted` before `capability.execute` at 5853). Extend that row with the identity, the outcome and, on verification, the receipt fields. Do not add a parallel store.
3. **One decision function.** Every path that can execute a step a second time — in-step retry, resume, replan — calls `decide()`. The in-step gate reads `repeatable`; resume and replan read `decide()`.
4. **Preserved steps are ordinary rows.** Write the R6-PRES-5 shape; do not invent a step status. `StepStatus` needs no new value.
5. **Open obligations.** A goal-run claim must enumerate open intents and unacknowledged in-doubt attempts for the goal before any dispatch, and refuse to start a task when one exists.
5a. **The acknowledging actor must be required.** On the pin `acknowledge_recovery(self, recovery_id, actor='operator')` defaults the actor to `operator`, which R6-PRES-12 would read as a principal. Remove the default so a system path cannot record a principal acknowledgement by omission; a `system:` prefix or an empty string is not a principal.
6. **Do not touch the declarations.** No shipped action needs a new declaration. If a future mutating action declares itself repeatable, R6-EXEC-2 already says what that buys and what it does not.
7. **Positive controls to keep green.** P2 of the probe (a fully successful goal run twice yields one task and one effect), the pin's `test_c08_interrupted_retry_safe_step_is_re_executed_and_verified`, `test_retry_safe_mutation_is_not_replayed_after_crash`, `test_c08_every_ambiguous_attempt_is_fenced`, and Agent 25's five one-effect controls.
8. **What this does not authorize.** No new capability, no new approval class, no change to `ActionSpec` validation, no autonomy expansion, and no "preserve by similarity".

---

## 3. P1 — the declaration and outcome truth table (frozen)

### 3.1 Rulings on Fresh-04's open decisions

Fresh-04's `fresh-agent-04-truth-table-declaration-outcome.md` (commit `343fbf9`) proposes the freeze and asks Agent 3 to rule on four points. Agent 15 owns the truth table's wording and Agent 21 terminality; the rulings below are Agent 3's contract answer and are open to their objection.

| # | Fresh-04's question | Ruling | Clause |
|---|---|---|---|
| DEC-1 | conflict precedence (T1.7 `required=True, optional=True`; T1.8 `required=False, optional=False`): reject at plan acceptance, or fail closed to REQUIRED with a surfaced conflict? | **Both, at two boundaries.** The authoring boundary (`PlanStep(...)`, planner output, plan schema) **rejects** — nothing is written. The read boundary (any consumer of a persisted row, `from_dict`) **never raises**: it normalizes to REQUIRED and records `declaration_invalid: [{index, reason}]` in the task's outcome detail. A conflict is invalid, not a precedence question. `D5-conflict` becomes an ordinary node: PASS when the conflict is rejected at authoring, or normalized to REQUIRED with the reason recorded; the pin's silent OPTIONAL is a FAIL. T1.8 needs a node (`D6`-style) | R5-REQ-1, R5-REQ-2 |
| DEC-2 | must a task with a failed optional step be labelled `completed`, or a distinct non-blocking label? | **`completed`.** No new label. An optional step never changes the task verdict; its outcome is recorded in `optional_not_done`, `failures` and `authorization.denials`. A second label would be a second truth to keep in sync across task row, episode, goal and operator views. `C08`/`C17` expectations stand unchanged | R5-TASK-1, R5-REQ-6 |
| DEC-3 | is `episode.failures` a typed fact record (current behaviour, includes optional failures) or a blocking-failure list? | **A typed fact record.** It records what happened, including optional failures, each with its category. Readers decide: the verdict reads only required rows (R5-REQ-4: every consumer reads `step_is_required`); guidance and derivation read only real execution failures (R5-MEM-3: a negative observation requires a step whose outcome is FAILED); promotion is not blocked by a failure record naming an optional step (R5-MEM-1). The read-side `EpisodeStepAccess.list_failures` docstring must be corrected to say what the method does | R5-MEM-1, R5-MEM-3, R5-REQ-4 |
| DEC-4 | exact operator-visible strings for `policy_denial` vs `operator_cancel` vs `ttl_expired` | **Two layers.** The durable *blocker token* set stays R5-GOAL-2's (`recovery_required`, `authorization_denied`, `work_skipped`, `approval_pending`, `required_work_failed`, `required_work_unverified`, `required_work_not_executed`, `no_required_work`, `no_plan`, `postcondition_unsatisfied`) — it is already published and pinned. A second field `blocker_detail.cause` carries the distinct cause: `policy_denial`, `approval_denied`, `operator_cancel`, `ttl_expired`, `required_failure`, `required_skip`, `unverifiable`, `in_doubt`, `plan_refused`, with the deciding actor. An operator-cancelled goal is `cancelled`, not blocked, and its pending approvals are `cancelled` (R5-DENY-2), so `operator_cancel` never appears as a blocker token. Rendering the strings is Agent 16's; whether causes deserve distinct durable states is Agent 19's | R5-GOAL-2, R5-DENY-1, R5-DENY-2 |

### 3.2 The frozen tables

**Table 1 — declaration (input axis).** One normal form, `(required: bool, invalid: reason | None)`; `isinstance(v, bool)` is the only test.

| as written | effective class | authoring boundary | read boundary |
|---|---|---|---|
| `required=True` | REQUIRED | accepted | REQUIRED |
| `required=False` | OPTIONAL | accepted | OPTIONAL |
| `optional=True` | OPTIONAL | accepted | OPTIONAL |
| `optional=False` | REQUIRED | accepted | REQUIRED |
| `required=False, optional=True` | OPTIONAL | accepted | OPTIONAL |
| `required=True, optional=False` | REQUIRED | accepted | REQUIRED |
| `required=True, optional=True` | invalid (`conflicting_declaration`) | **rejected** | REQUIRED + reason recorded |
| `required=False, optional=False` | invalid (`conflicting_declaration`) | **rejected** | REQUIRED + reason recorded |
| any non-boolean (`"true"`, `"false"`, `1`, `0`, `None`, `[]`, `{}`) | invalid (`required_not_bool` / `optional_not_bool`) | **rejected** | REQUIRED + reason recorded |
| both omitted (legacy) | REQUIRED | accepted | REQUIRED |

`to_dict` writes `required: false` for an optional step and nothing for a required step; `optional` is read and never written. Every consumer reads `step_is_required(step)` (R5-REQ-4).

**Table 2 — outcome (output axis).** `R` is the set of steps classified REQUIRED by Table 1. A step counts as succeeded only with an attempt, a result and a verification tied to that attempt.

| situation | task verdict | goal | clause |
|---|---|---|---|
| every step in `R` succeeded (executed or preserved) | `completed / achieved` | `completed` when the independent postcondition is `satisfied`; otherwise `active` + `verify_postcondition` | R5-TASK-1, R5-GOAL-5 |
| a step in `R` failed | `failed / required_failed` | replan once inside the first call while `budget_used < 2`; then `blocked` + `required_work_failed` | R5-TASK-1, R5-GOAL-3 |
| a step in `R` skipped | `failed / required_skipped` | `blocked` + `work_skipped` (never replanned) | R5-GOAL-2 |
| a step in `R` denied | `failed / required_denied` | `blocked` + `authorization_denied`, cause `policy_denial` or `approval_denied` (never replanned) | R5-DENY-6 |
| a step in `R` awaiting approval | `awaiting_approval` (non-terminal, no episode) | `blocked` + `approval_pending` | R5-TASK-1 |
| a step in `R` not run because its approval expired | `failed / required_not_run` | `blocked`, cause `ttl_expired`; the approval row is `expired`, never `denied` | R5-DENY-2 |
| a step in `R` unverifiable | `failed / required_unverifiable` | `blocked` + `required_work_unverified` | R5-TASK-1 |
| a step in `R` in doubt | `failed / required_in_doubt` | `blocked` + `recovery_required` (outranks everything) | R5-TASK-1, R5-GOAL-2 |
| `R` is empty (all-optional plan) | `failed / no_required_work`; the row keeps every planned step | `blocked` + `no_required_work` once the budget is spent | R5-REQ-5, R5-GOAL-3 |
| optional steps fail / skip / are denied while `R` fully succeeded | `completed / achieved` | as the first row | R5-REQ-6 |
| optional fails while `R` also fails | `failed` **for the required step only**; the optional row stays optional | blocker cites the required failure | R5-REQ-6 |
| optional step in doubt while `R` fully succeeded | `fenced` (non-terminal, achieved, no episode) | `blocked` + `recovery_required` | R5-TASK-1 (P2 open) |
| any open obligation in the goal lineage | `fenced / open_recovery_obligation` | `blocked` + `recovery_required` | R6-TASK-2, R6-GOAL-1 |

The executable form is the `truth` block of `decision_table_r6.md`: 144 rows (16 declarations × 9 outcomes) at the authoring boundary, 90 rows for the invalid declarations at the read boundary, and every accepted row agrees with the Round 5 verdict function.

### 3.3 Positive and negative controls

`decision_table_r6.md`, `controls` block; each is pinned in `test_contract_model_r6.py`.

| id | control | steps | verdict | episode | goal | promotable |
|---|---|---|---|---|---|---|
| PC-1 | **valid optional failure** with verified required success | `R:succeeded o:failed` | `completed` | `completed` | `completed` | yes |
| PC-2 | **verified required success** | `R:succeeded` | `completed` | `completed` | `completed` | yes |
| PC-3 | preserved required + valid optional failure | `R:succeeded(preserved) o:failed` | `completed` | `completed` | `completed` | yes |
| PC-4 | preserved required + fresh required success | `R:succeeded(preserved) R:succeeded` | `completed` | `completed` | `completed` | yes |
| PC-5 | verified required success + optional denial (verdict only) | `R:succeeded o:denied` | `completed` | `completed` | `completed` | yes |
| PC-6 | optional in doubt fences; achievement stands | `R:succeeded o:in_doubt` | `fenced` | none | `blocked` | no |
| NC-1 | required in doubt | `R:in_doubt` | `failed` | `failed` | `blocked` | no |
| NC-2 | required denial | `R:denied` | `failed` | `denied` | `blocked` | no |
| NC-3 | all-optional plan keeps its steps and fails | `o:succeeded o:succeeded` | `failed` | `failed` | `blocked` | no |
| NC-4 | preserved required + fresh required failure | `R:succeeded(preserved) R:failed` | `failed` (`partial`) | `failed` | `blocked` | no |

PC-5 is a statement about the **verdict** only. Whether an optional denial creates a permission claim is P6, which is not Agent 3's to close; the model encodes "yes" (R5-MEM-3), the pin does not.

**Agent 15's single defect (A15-R5-1) belongs in the same verdict function.** On the pin, an optional SKIP or FAILED erases a verified required success: task `failed`, goal `active`/`blocked`, achievement `NOT_ACHIEVED`, no positive episode. Round 6's `task_verdict_r6` makes that impossible by construction — the optional row is not an input to the verdict. The fix is one completion predicate over `state/models.py`, `cognition/progress.py`, `orchestration/engine.py` and `memory/lifecycle.py` (R5-REQ-4), not a second predicate.

### 3.4 Rerun: persisted-row / repeated-call / restart

| suite | nodes | result on the pin | what it shows |
|---|---|---|---|
| Fresh-04 v4 (run 9) | 35 | 26 passed / 9 failed | `D7`–`D10` (coercion), `C13-all-optional` (0 of 2 planned steps persisted), `C14-alt-spelling-required-false`, `C16-malformed-optional-endtoend`, `M2` (failed tasks `[1,2,3]`, goal `['active','active','active']`), `M7` (restart mints a second failed task; goal `active`). Persisted-row / repeated-call / restart subset: `M3`, `M4`, `M5`, `M6` PASS; `M2`, `M7`, `C13` FAIL. The new `C17-required-fail-optional-fail` overcorrection guard **passes** |
| Fresh-12 Round 6 (run 10) | 20 | 8 passed / 12 failed | the two new positive controls pass (`test_verified_required_success_survives_restart`, `test_valid_optional_failure_is_visible_and_does_not_block`); F12-01/02/03 are persisted-state defects (three restart-separated `run_goal` calls still report `('active', 0)`; `goals show` and `goals progress` disagree after restart; a cancelled goal still shows an actionable approval); F12-08: policy denial and approval expiry are byte-identical at the goal level |
| Agent 15 (run 11) | 59 | 51 passed / 7 failed / 1 skipped | the 7 failures are the single A15-R5-1 defect in 7 node shapes; deterministic across three runs by Agent 15's own account |

All three suites agree with their owners' published counts on the same SHA. None is CI.

---

## 4. P1 — memory integrity: the ordered matrix and the exact promotion contract

### 4.1 Confirmation of Agent 24's 42-row matrix

Agent 24's `memory-integrity-ordered-matrix.json` (blob `5409f6f5…`, PR #40 @ `fc576afcad`) orders 42 gates from a 73-gate suite: **admission → revalidation → strategy → retrieval → promotion → goal/hygiene**. Agent 3's confirmation is in three parts, all on the pin:

1. **Re-run.** Agent 24's own runner (`run_memory_matrix.sh`, blob `6838e9dd…`) was executed against the `/tmp/r6pin` export with `--runxfail`: **19 failed, 23 passed, exit 1**. The per-row comparison with Agent 24's published `frozen_5c505a4` column is **42/42 identical, 0 differ** (`r6_agent24_matrix_on_5c505a4.txt`).
2. **Structure.** `crosscheck_a24_matrix.py` checks the properties the matrix must have before Agent 6 implements against it, and reports **0 problems**: 42 rows; order contiguous; clusters monotonic A→F; all 10 clause tokens map to a Round 6 clause; **14/14** Fresh-08 findings cited; all ten required dimensions present (positive polarity; negative polarity for permission and for failure; fabricated id; pruned episode ids; read-time exception fail-closed; superseded filtering in strategy Rules 2 and 4; cross-goal separation; supported-denial control); the 8 controls and regression guards are green on the pin; every row expects PASS after remediation.
3. **Contract mapping.** Agent 24's clause tokens are Agent 3's Round 4/5 clause ids. The mapping is one-to-one and changes no gate:

| Agent 24 token | rows | Round 6 clause |
|---|---|---|
| `MEM-8a` | `M-09`, `P24-23`, `P24-16`, `P24-27` | R6-MEM-2 — the write boundary guards **every** polarity |
| `MEM-8b` | `P24-26`, `P24-28`, `P24-27`, `P24-07` | R6-MEM-2 — a fabricated or contradictory episode id is not admitted |
| `MEM-8c` | `P24-20`, `P24-06`, `P24-08`, `P24-09`, `P24-29`, `P24-30`, `M-21`, `M-22` | R6-MEM-4 — the read boundary fails closed |
| `MEM-8d` | `P24-22`, `P24-24`, `P24-25`, `P24-16`, `M-22` | R6-MEM-5 — a superseded belief is filtered in strategy Rules 2 and 4 |
| `MEM-5e` | `P24-13` | R6-MEM-5 — the active view is the durable per-subject history, never a retrieval window |
| `MEM-5d` | `P24-17`, `M-12`, `P24-14` | R6-MEM-5 — the newest evidence decides; a later verified success clears an older denial |
| `MEM-6` | `M-07`, `P24-21`, `P24-10`, `M-05`, `M-06`, `P24-15`, `P24-02` | R6-MEM-1 — positive guidance requires an achieved, re-derived episode |
| `EXEC-3` | `M-10` | R6-MEM-1 — the episode's verification keeps its correlated audit event ids |
| `MEM-8` | `M-11` | R6-MEM-6 with R6-MEM-2/4 — a pruned episode id orphans no claim |
| `control` | `R5-CTRL-01`, `CTRL-45-01`, `R6-CTRL-01`, `R6-CTRL-02`, `CTRL-45-02`, `R4-CTRL-01` | controls; must stay green |

Fresh-08's 14 findings map as Agent 24 published: MEM-01→`P24-13`; 02→`P24-18`; 03→`P24-19`; 04→`M-09`,`P24-23`,`P24-06`,`P24-09`,`P24-29`,`P24-30`,`P24-10`; 05→`P24-16`,`P24-26`,`P24-27`,`P24-28`,`P24-07`; 06→`P24-20`,`P24-06`; 07→`P24-22`,`P24-24`,`M-16`; 08→`P24-22`,`P24-25`,`M-22`; 09→`P24-08`,`P24-21`; 10→`M-07`,`M-05`,`M-06`,`P24-15`,`P24-02`; 11→`M-21`,`M-15`,`P24-17`; 12→`M-10`; 13→`M-11`; 14→`M-14`. Fresh-08's controls: F08-CTRL-01→`CTRL-45-01`,`R4-CTRL-01`; F08-CTRL-02→`R6-CTRL-01`,`CTRL-45-02`; F08-CTRL-05→`R5-CTRL-01`,`R6-CTRL-02`.

**What Agent 3 confirms, and what it does not.** The order, the coverage and the clause mapping are confirmed. The matrix is an **ordinary-test** matrix: no gate may be satisfied by an `xfail`, a skip or a mocked store. Agent 24's report already says the working SHA `81c013cc` is identical to the pin on these rows; that is a compatibility data point, not a verdict. Fresh-08's own two per-node tables on the SHA Agent 1 freezes remain Fresh-08's to publish (PR #71).

### 4.2 The exact promotion contract

`promotion_r6(ep)` refuses unless **all** of the following hold. Items 1–5 are R5-MEM-1 unchanged; items 6–7 are new in Round 6.

1. `label ∈ {completed, recovered}` — otherwise `label_not_success`.
2. no `in_doubt` index — otherwise `in_doubt`.
3. the plan is non-empty — otherwise `no_plan`; `required` is non-empty (a legacy row without the key: every plan index) — otherwise `no_required_work`.
4. every required index is in `passed` — otherwise `required_not_passed`.
5. for every passed index: the plan status is `succeeded` (`passed_step_not_succeeded_in_plan`); `verification.outcomes[i] == "succeeded"` when that map is present (`outcome_not_succeeded`, `required_outcome_not_succeeded`); no `failures` record names it (`execution_failure_for_passed_step`, `non_execution_failure_for_passed_step`); no `denials` record names it (`denial_for_passed_step`). A failure or denial of an **optional** step does not block promotion.
6. **Preserved receipts.** For every preserved index: a `receipt_id` and an `origin_episode` that exists, is labelled `completed`/`recovered` and has no in-doubt step (`preserved_receipt_unverified`); the index is in `passed` (`preserved_index_not_passed`). A preserved step promotes only through the episode that actually produced the effect.
7. **Correlated events.** The episode's verification names a non-empty list of correlated audit event ids (`verification_event_ids_missing`). A legacy row that predates the field is tolerated when it is marked `legacy`; a new row may not omit it.

Only then does the predicate return `(True, "achieved_and_verified")`. Stored labels are never read for achievement: it is re-derived from the episode's own record (MEM-1). The Round 6 additions change none of the 19 Round 5 memory rows (`r5_unchanged`, 19/19) and add 10 new rows.

- **R6-MEM-2 (write boundary).** `persist_belief` refuses a polarity claim — achievability, permission, prior failure — whose provenance is empty, names an episode that does not exist, or names an episode that does not support that kind of claim. The guard keys on the claim the statement makes, not on the row's category (R5-MEM-2; `M-09`, `P24-23`, `P24-16`, `P24-26`, `P24-27`, `P24-28`).
- **R6-MEM-3 (a denial is evidence about its subject).** A denial decision yields a permission claim for its subject, required or optional (P6 for the optional case); it creates no positive knowledge and does not change the task verdict; a later verified success on the same subject clears it (R5-MEM-3).
- **R6-MEM-4 (read boundary fails closed).** Snapshot, retrieval and strategy selection revalidate every active claim; if revalidation cannot be completed the claim is excluded from the active view and the exclusion is recorded — never admitted (R5-MEM-4; `P24-20`, `P24-29`, `P24-30`).
- **R6-MEM-5 (the active view is the durable history).** Computed over the complete durable per-subject history or a durable per-subject latest index, never a retrieval window; a superseded entry is never read, including in strategy Rules 2 and 4; the newest evidence decides; a tie on `created_at` resolves to the verified `prefer` (R5-MEM-5; `P24-13`, `P24-22`, `P24-24`, `P24-25`, `P24-17`).
- **R6-MEM-6 (a prune does not orphan a claim).** A claim whose cited episode is gone is retired or quarantined in the same transaction as the prune (R5-MEM-6; `M-11`).
- **R6-MEM-7 (no broad redesign).** Nothing in this round changes the belief schema, the episode schema or the retrieval algorithm. The matrix is the contract; the fix is at the four boundaries the matrix names.

---

## 5. P2 — ADR obligations against the contract

### 5.1 ADR-064 (in-doubt mutation fencing) — what it already decides

`docs/adr/ADR-064-in-doubt-mutation-fencing.md` exists on the pin (159 lines, "Approved & implemented (2026-11-10)") and is the only ADR in the 064–072 range. Its decisions and the Round 6 position:

| ADR-064 | Round 6 |
|---|---|
| In-doubt = a replay-unsafe (`retry_safe=False`) **mutating** action whose intent was journaled before dispatch and whose outcome is unknown | **Kept, and widened.** R6-ATT classifies by uncertainty, not by the `retry_safe` flag: an open intent or an unacknowledged in-doubt attempt is in doubt for every non-effect-free spec, including one that declares itself retry-safe (R6-PRES-11, N1). The pin's own test R3-G06/R22-C08 already fences the retry-safe mutation |
| An in-doubt non-retry-safe mutation is never blindly replayed; a durable REQUIRED recovery record is created and the task fails closed | **Kept.** R6-PRES-4 fences; R6-GOAL-1 blocks with `recovery_required` |
| Re-execution happens at most once after the fence, in a NEW task, only after an explicit `acknowledge_recovery`, under full live authorization | **Kept and made precise.** R6-PRES-12: a principal actor only; a `system:` or empty actor unlocks nothing; the post-acknowledgement dispatch is a new attempt with fresh authorization (C07d); a later verified receipt is preserved with the acknowledged attempt as provenance (C12b, C38) |
| Retry-safe replay (`retry_safe=True`) is the declared contract; these actions are not journaled | **Narrowed.** R6-EXEC-2: the declaration governs a reported failure; an unknown outcome is governed by `replay_safe` (effect-free). A journal row is required before dispatch for every spec that is not effect-free |
| "`append_verified` is a size-arithmetic postcondition only … NOT an independent duplicate-execution detector" | **Kept, and it is the reason for N1.** A declared idempotent mutation has no independent evidence of idempotence after an unknown outcome |
| Reconciliation row for ADR-026: "completed mutations never replayed" is "True for COMPLETED mutations only" | **This is the gap Round 6 closes.** The pin does not implement it (probe P1/P3): a completed, verified mutation is replayed on replan. The receipts of R6-PRES-3/5 are the mechanism the ADR assumed |

### 5.2 ADR-070 / 071 / 072 — obligations, not drafts

None of ADR-065..072 exists on the pin (`docs/adr/` has `001`–`064`). The obligations the Round 6 contract places on them:

| ADR | subject | obligation created by this round | owner |
|---|---|---|---|
| ADR-070 | **effect receipts and preservation** | Define the durable attempt/receipt record, the effect identity (including `occurrence`), the preserve/dispatch/fence decision, the preserved-step row shape, and the rule that an omitted receipt is not postcondition proof. State that preservation is provenance, not a new step status. Reconcile with ADR-010 ("at-least-once execution") and ADR-026 | Agent 1 to assign; Agent 3 supplies §2.2–§2.4 as the normative text; Agent 6 implements |
| ADR-071 | **the two replay predicates** | State that `repeatable` governs a reported failure and `replay_safe` governs an unknown outcome; state that neither is proof of prior completion; state the C07b ruling (N1) and the reported-failure ruling (N5). Amend ADR-064's "retry-safe replay is the declared contract" sentence accordingly | Agent 1, with Agent 10's challenge |
| ADR-072 | **declaration/outcome truth table and blocker causes** | Freeze Table 1 and Table 2 of §3.2, the control set of §3.3, and the two-layer blocker representation of DEC-4. Name the operator-visible strings (Agent 16) and whether causes are distinct durable states (Agent 19) | Agent 1 to assign; Agent 15 (table wording), Agent 21 (terminality), Agent 16 (operator strings) |

Until those ADRs exist, the normative text is this report plus the Round 5 contract. An ADR that contradicts a clause here must say which clause it supersedes; a silent divergence is a contract violation.

---

## 6. Morning design lock — unresolved semantic rulings

Carried from Round 5 (unchanged): **P2** (achieved + optional in doubt → `fenced`), **P5** (GOAL-9 without an evaluator → `active` + `verify_postcondition`), **P6** (optional denial creates a permission claim — model yes, pin no).

New in Round 6:

| # | ruling | Agent 3's position | what would change it | who decides |
|---|---|---|---|---|
| N1 | C07b — a mutating action is never re-dispatched after an unknown outcome, however it declares itself | fence; the pin's R3-G06/R22-C08 test says the same | a concrete counterexample in which a mutation's idempotence is independently verifiable after an unknown outcome | Agent 1, challenged by Agent 10 |
| N2 | two predicates: `repeatable` for a reported failure, `replay_safe` for an unknown outcome | adopt; one R5 EXEC row changes (§0.1 #1) | Agent 10 showing that a reported failure of a declared repeatable mutation can have applied its effect | Agent 1, with Agent 10 |
| N3 | acknowledged in-doubt attempt + later verified receipt | preserve, carrying the acknowledged attempt as provenance | a case in which preserving would hide a duplicate the operator has not accepted | Agent 1 |
| N4 | an open obligation outranks a plan that does not mention it (C30) | fence the task, block the goal `recovery_required` | a case in which the new plan is provably independent of the open effect | Agent 1 |
| N5 | a reported failure of a declared repeatable mutation is settled (`failed_reported`), not in doubt | settled; it permits one in-step retry and a later dispatch | evidence that a capability's failure report can follow an applied effect for such an action | Agent 1, with Agent 10 |
| N6 | `occurrence` is engine-assigned in plan order and a preserved step consumes its occurrence | as stated (R6-PRES-2) | a planner that emits identical steps in an order the engine cannot reproduce | Agent 1 |

Agent 10's challenge is requested on N1, N2 and N5 specifically, with concrete counterexamples, before Agent 6 ports the rule. A challenge that lands changes the model and the table; the report is amended, not reinterpreted.

---

## 7. Conformance status

There is no remediation SHA, so no clause can be PASS. The table records what the pin does.

| clause group | status on `5c505a4` | evidence |
|---|---|---|
| R6-PRES-1..12 | **FAIL** — the pin has no effect identity, no receipt, no preservation; a verified effect is replayed on replan | `round6_probe_5c505a4.txt` S, P1, P3; Agent 25's five triggers (PR #50) |
| R6-PRES-3 (only verified completions yield receipts) | **FAIL** — the concept does not exist | probe S: 0 `receipt`/`effect` tokens, 21 tables, none for effects |
| R6-PRES-8 (open obligations outrank the plan) | **FAIL** — an in-doubt mutation blocks the goal, but a plan that omits the step is not examined | probe U; pin `_recover_interrupted_steps` |
| R6-EXEC-1/2 (two predicates) | **FAIL** — 9 bare `spec.retry_safe` reads; `to_dict` exposes no `*_declared`; `authz.py:112-113` defaults permissively | probe D; Round 5 §2.2 |
| R6-EXEC-3 (no shipped action affected) | **PASS as a fact** — no shipped mutating action declares itself repeatable | probe D |
| R6-ATT-1..4 | **PARTIAL** — the pin already classifies a dispatched non-retry-safe mutation that did not verify as `IN_DOUBT` + recovery in every path (`engine.py:5808-5821` journaled twice, `5868-5885` lock lost, `5912-5926` unexpected error, `5978-5999` unverifiable, `6034-6050` reported failure or failed verification), and settles a reported failure of a declared retry-safe mutation as a clean `FAILED`. What is missing is the identity and occurrence dimension, the `failed_reported` class as a durable attempt outcome, and the acknowledged-then-verified case | `engine.py:5786-6050`; probe U |
| R6-TASK-1/2, R6-GOAL-1..3 | **FAIL** — the verdict function has no preserved-step input; open obligations are not enumerated per goal | probe P1 |
| R5-REQ-1..6 (Table 1) | **FAIL** — no declaration is rejected; `bool()` coercion; `optional="false"` inverts | Round 5 §2.1; Fresh-04 `D7`–`D10`, `C16` |
| R5-TASK-1 / R5-REQ-6 (Table 2) | **FAIL** — an optional failure erases a verified required success (A15-R5-1) | Agent 15's 7 nodes (run 11) |
| R5-GOAL-1..5 (terminality) | **FAIL** — a required failure leaves the goal `active` and mints a new failed task per call and per restart | Fresh-04 `M2`, `M7`; Fresh-12 F12-01/02 |
| R5-DENY-1..6 (denial/closure) | **FAIL** — `system:terminal_goal` writes `denied`; no `ApprovalStatus.cancelled`; expiry and denial are indistinguishable at the goal level | Round 5 §2.3; Fresh-12 F12-03/04/08 |
| R6-MEM-1..7 | **FAIL** — 19 of the 42 matrix gates fail on the pin; the 8 controls are green | run 12; Agent 24's report |
| ADR-064 | **PARTIAL** — the in-doubt fence is implemented; "completed mutations never replayed" is not | probe P1/P3 |
| ADR-070/071/072 | **NOT DRAFTED** | `docs/adr/` on the pin |

**Overall: the frozen baseline is NOT CONFORMANT to the Round 6 contract.** The Round 5 verdict (30 FAIL, 1 INCONCLUSIVE, 2 NOT RUN over 34 clauses) is unchanged.

---

## 8. What is blocked, and what Agent 6 may do next

1. **Agent 1 must first publish a verified remediation descendant of `5c505a4`** (parent chain, merge base, source tree, exact changed paths). Agent 6's session is fixed to `arena/330d762f-arion` @ `8e490eff` with 57 dirty paths and must not be disguised as canonical (PR #63). Until then every reviewer is measuring the same frozen defect.
2. **Then Agent 6 implements P0 in this order:** the attempt/receipt record and effect identity (§2.6 items 1–2); one decision function for every second dispatch (item 3); the preserved-step row shape (item 4); open-obligation enumeration (item 5). The positive controls in §2.6 item 7 must stay green, and Agent 25's five triggers plus the probe's P1/P3 must flip.
3. **P1 follows:** one completion predicate (R5-REQ-4) that makes A15-R5-1 impossible; the durable terminal goal blocker; the declaration normalization of Table 1; the memory boundaries of §4.2.
4. **Reviewers test the exact SHA** Agent 1 freezes, preserve positive controls, and quote the measured SHA. No pooling, no owner-as-relay, no local run called CI.
5. **Agent 10's challenge on N1/N2/N5 is requested before the port.** If it lands, §2 and the tables change.

No merge, no force-push, no release, no autonomy expansion. All report PRs stay open.

---

## 9. Files

Committed on `arena/b359d664-arion` with this report:

| path | what |
|---|---|
| `docs/coordination/agent-reports/agent-03-round6-effect-preservation-truth-table-2026-12-07.md` | this report |
| `docs/coordination/agent-evidence/agent-03/contract_model_r6.py` | the Round 6 model: `repeatable`/`effect_free`/`replay_safe`, `classify_attempt`, identity and `occurrence`, `decide`, `preserved_step`, `task_verdict_r6`, `goal_after_r6`, `promotion_r6`, 48 preservation cases, the truth table, the controls |
| `docs/coordination/agent-evidence/agent-03/test_contract_model_r6.py` | 89 pins |
| `docs/coordination/agent-evidence/agent-03/decision_table_r6.md`, `.json` | generated tables (432 lines of Markdown; 180,126 bytes of JSON, 6,060 lines) |
| `docs/coordination/agent-evidence/agent-03/crosscheck_a10_r6.py`, `.txt` | Agent 10's 17 timelines decided by the Round 6 model |
| `docs/coordination/agent-evidence/agent-03/crosscheck_a24_matrix.py`, `.txt` | the 42-row matrix checked against the contract |
| `docs/coordination/agent-evidence/agent-03/round6_probe.py`, `round6_probe_5c505a4.txt` | the pin probe (representation, declarations, unknown outcome, preservation behaviour) |
| `docs/coordination/agent-evidence/agent-03/r6_model_run.txt` | model run, pin runs, sha256 of every model file |
| `docs/coordination/agent-evidence/agent-03/r6_fresh04_v3_on_5c505a4.txt`, `r6_fresh04_on_5c505a4.txt` | Fresh-04 matrix v3 and v4 on the pin |
| `docs/coordination/agent-evidence/agent-03/r6_fresh12_on_5c505a4.txt` | Fresh-12 Round 6 suite on the pin |
| `docs/coordination/agent-evidence/agent-03/r6_agent15_on_5c505a4.txt` | Agent 15's three suites on the pin |
| `docs/coordination/agent-evidence/agent-03/r6_agent24_matrix_on_5c505a4.txt` | Agent 24's runner on the pin, with the 42-row comparison |
| `docs/coordination/agent-evidence/agent-03/registry-entry-issue79-2026-12-07.md` | registry entry (separate commit) |

Not committed: nothing under `arion/**`, `tests/**`, `.github/**`, `pyproject.toml` or any other agent's path was created or modified.

---

## 10. Limitations

- **The model is a specification, not an implementation.** It decides facts; it does not read or write Arion's database. A clause is conformant only when a test node says so on an exact SHA.
- **The pin probe uses a scripted planner and an auto-approving handler.** That is the only way to reach the append path without a model; the control (P2) shows the harness itself is sound, and the observed behaviour matches Agent 25's independent black-box measurement.
- **Agent 10's module was cross-checked as published.** Its 30 pins pass on the same blob; the cross-check translates its timelines into Round 6 facts and does not re-derive Agent 10's reasoning.
- **Agent 24's runner was executed from an export of Agent 24's branch** (`/tmp/a24tree`) against the pin export. The six test modules are Agent 24's; the comparison is Agent 3's.
- **Fresh-04's matrix moved during this session** (v3 at `ad36995`, v4 at `343fbf9`). Both were run; all conclusions cite v4. Fresh-12's branch also moved (`c7ab16d` → `1420d01`); the Round 6 suite at `1420d01` was run.
- **No claim is made about Agent 6's local artifacts** (`958511d371`, `3fd5c037fd`). They are not a verified descendant and were not run.
- **Local runs are not CI.** There are zero Actions runs on any SHA in this repository.
