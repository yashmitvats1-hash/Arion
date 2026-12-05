# Agent 3 — Issue #61 addendum: D-1…D-9 against Agent 10 C1…C9 and Agent 22, implementation-level truth tables, and review of the published candidate lineage

## Identity

| Field | Value |
| --- | --- |
| Agent | 3 — normative outcome / memory-promotion contract authority |
| Issue | #61 — "Round 4: canonical reliability candidate and same-SHA validation", 2026-12-05 |
| Assignment | (1) addendum to PR #60 mapping D-1…D-9 against Agent 10 C1…C9 and Agent 22's verification counterexamples, stating what is resolved, unresolved or needs a policy decision; (2) implementation-level truth tables for GOAL-9, OBS-1, V-AUTH-3b and F07b legacy approvals; (3) resolve optional denied / awaiting-approval outcomes with Agent 15; (4) review Agent 6's implementation against the normative spec. No production edits. |
| Branch | `arena/b359d664-arion` (base `main` `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) |
| Pull request | #60 — **open, unmerged**, base `coordination/30-agent-work-orders-2026-12-05` |
| Round-4 report commit | `e8aefe4af5189c13c68242447e12accab02fde33` (normative contract, decision table, conformance run) |
| PR #60 head when this addendum was written | `85ac43aa51b0c7ebdb06c231f6455580b858a141` |
| This addendum | commit recorded in `docs/coordination/agent-evidence/agent-03/registry-entry-issue61-2026-12-05.md` |
| Production code changed | **none.** No shared gate, no `arion/**`, no `tests/**` file in the repository was edited. |
| Files added by this addendum | this report; `docs/coordination/agent-evidence/agent-03/`: `contract_model_rev3.py`, `test_contract_model_rev3.py`, `decision_table_rev3.md`, `decision_table_rev3.json`, `candidate_review.py`, `candidate_review_8959ba2.txt`, `a15_suites_on_8959ba2.txt`, `a15_suites_on_97d94d2.txt`, `registry-entry-issue61-2026-12-05.md` |
| Environment | CPython 3.11.2, pytest 8.4.2, Linux, local sandbox `/home/user/Arion` |
| CI | **none.** No GitHub Actions workflow, run or check exists for any branch (`gh run list` → `total_count: 0`). Every result below is a local run and is not CI. |
| Named candidate branch | `candidate/reliability-2026-12-05` — **ABSENT on origin** (`git ls-remote origin 'refs/heads/candidate/*'` → empty, 2026-12-05). |
| Review subject (pre-candidate lineage) | PR #62 head `8959ba233e3599e70ecf3f85a27967a2dc8a36ce` (`arena/59278080-arion`), tree `78baf86b3c9dce8babc505cf2551326fcdeb3bdf`, `arion/` `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`, `tests/` `0beec2e541e033db6f017fdeac4df0209ce34954` |

## 0. What this addendum changes, and what it does not

* The published revision-2 contract (`e8aefe4`) is **unchanged**. `contract_model.py` is byte-identical to the artifact Agent 10 reproduced (`sha256 55acc7295a4949cc7047df42876843d90ac9d862217217eb04a892ad7b2b853a`), its 27 pins still pass, and its generated `decision_table.md` / `.json` regenerate identically.
* **Revision 3** (`contract_model_rev3.py`) is the delta. It adds six facts and the rules over them that Agent 10's round-4 challenge (`3a9ff79`, PR #48) and Agent 22's counterexamples (PR #57) require. It is a new file; nothing in revision 2 was edited.
* **No vocabulary change.** `StepOutcome` keeps its seven values, `Achievement` its five, `Episode.outcome` its four. `authorization_state ∈ {none, denied, awaiting_approval}` is a fact, not an outcome.
* The review in §5 is of the **published candidate lineage** (PR #62 head `8959ba2`), because the named branch does not exist. It is not a candidate verdict and not a release recommendation.

| Artifact | Command | Result |
| --- | --- | --- |
| `test_contract_model.py` (rev 2) | `.venv/bin/python -m pytest test_contract_model.py -q -p no:cacheprovider -o addopts=""` | `27 passed in 0.11s`, exit 0 |
| `contract_model.py` (rev 2) | `.venv/bin/python contract_model.py /tmp/rev2out` | `rows: decision=112 step=11 bounded=12 postcondition=6 correction=9`, exit 0; `decision_table.md` and `.json` identical to the committed files |
| `test_contract_model_rev3.py` | `.venv/bin/python -m pytest test_contract_model_rev3.py -q -p no:cacheprovider -o addopts=""` | `61 passed in 0.06s`, exit 0 |
| `contract_model_rev3.py` | `.venv/bin/python contract_model_rev3.py .` | `rows: decision=140 step=39 approval=9 authorization=11 bounded=12 postcondition=6 correction=9`; `disagreements: 0`, exit 0 |
| `candidate_review.py` on `8959ba2` | `.venv/bin/python candidate_review.py /tmp/cand` | exit 0; 124 lines in `candidate_review_8959ba2.txt` |
| Agent 15's three suites on `8959ba2` | see §6 | `7 failed, 51 passed, 1 skipped in 5.08s`, exit 1 |
| Agent 15's three suites on PR #30 `97d94d2` | see §6 | `10 failed, 49 passed in 5.09s`, exit 1 (reproduces Agent 15's published counts) |

`sha256`: `contract_model_rev3.py` `8eb1a4045d2805dae834a58bbf280c4fba73eb0eba2a1e55331acef0334e4425`; `test_contract_model_rev3.py` `d862c61c64d8baa5935b023634e6736dc6727a02e0fa1638147d970bb50ede81`; `decision_table_rev3.md` `1d6d152103c00c6260547e8a5ec64fe3ab166a7d31dc79da153a4ecd9f252321`; `decision_table_rev3.json` `5fb1813cfff92e56af119fb303c046aafbee2d0d40db4cc16479732bfa539100`.

---

## 1. D-1…D-9 against Agent 10 C1…C9 and Agent 22 — disposition

Sources read at their exact SHAs: Agent 10 round 2 `90177c0` (27-row challenge, PR #48), Agent 10 round 4 `3a9ff79` (re-run against `e8aefe4`; `rows=48 resolved=39 fail=0 unresolved=9`; `43 passed, 9 xfailed`), Agent 22 `7fdb1b9` (PR #57; 38-case matrix, Finding `I45-A22-3` items 1–5), Agent 15 `0262d40` (PR #41; Issue #61 addendum), Agent 19 `cdfd498` (PR #58; F19-9), Agent 4 `0341bf2` (PR #53; candidate memory validation), Agent 30 `b9d75ad` (PR #52), Agent 1 `97d94d2` (PR #30; C-1…C-17, D-1…D-16).

"Agent 10 r4" is the verdict Agent 10 recorded in `3a9ff79` for the **contract**; "candidate" is my measurement of PR #62 head `8959ba2`.

| # | What it decides | Agent 10 r2 | Agent 10 r4 (vs `e8aefe4`) | Agent 22 | Disposition | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| D-1 | The persisted `PlanStep.outcome` is a cache that may only take away | C1 (critical) | **RESOLVED** (R12, R13, R14, N10); residual: nothing enforces a repair | — | **RESOLVED in the contract. Not implemented in the candidate** | rev 2 V-AUTH-5; rev 3 `test_label_may_only_take_away`; candidate A1–A4, F2 (§5 R2) |
| D-2 | SUCCEEDED requires an attempt, a result and a step- **and attempt**-correlated verdict | C2 (high) | **RESOLVED with a residual**: the fact set had no attempt identity (N03, N04, P01, P02) | — | **RESOLVED IN REV 3** — `current_attempt`, `result_attempt`, `verification_attempt`; EXEC-1…3 restated. Not implemented in the candidate | rev 3 S02–S04, `test_n03…`, `test_n04…`, `test_p01_p02…`, `test_legacy_row…`; candidate A5, A6, D7 (§5 R3) |
| D-3 | A mutating action's policy must be in `ActionSpec.trusted_verification` | C9 (PASS) | **RESOLVED** (N20) | item 2 (pseudo-diff bug) is **moot** under D-3 | **RESOLVED.** V-AUTH-3b stays a policy decision (Agent 1) | §3.3; candidate A7, A8 (§5 R14) |
| D-4 | Conflicting verified observations of one subject are representable and fail closed | C5 (high) | **UNRESOLVED (partial)**: required conflict → `unverifiable`; an optional conflict was invisible downstream (N07, P05) | — | **RESOLVED IN REV 3** — `conflicts` is a first-class output | rev 3 Z07, Z08, `test_n07…`, `test_required_conflict…`; candidate D6 (§5 R11) |
| D-5 | A goal is never completed because a task completed; the postcondition default is `unknown` | C4 (high) | **RESOLVED (interface)**; producer outstanding; `unknown` is unbounded in time | — | **RESOLVED as an interface; the producer is outstanding** (Agent 30 / Agent 6). Policy decision **P5** | §3.1; candidate D5, D15 (§5 R11) |
| D-6 | The active view keeps two slots per subject; inconclusive newest evidence suspends the claim | Agent 4 R4-P01 | **RESOLVED** (C8: N16, N17, N18) | — | **RESOLVED in the contract. Not implemented in the candidate** | MEM-5; candidate D16, D17; Agent 4: M04–M07, P01, P02 open on `8959ba2` (§5 R8) |
| D-7 | A recovery fence never depends on the capability still being registered | C7 (high) | **RESOLVED**; "persist the fence before effects" is an ordering property the fact set cannot express | — | **RESOLVED in the contract.** Candidate: the ported fence depends on the registry **and is never called**; the engine's own recovery fences RUNNING + unregistered but not PENDING + attempted + unregistered | DISPATCH-3/4; candidate A12, A13, D4, E2, E3, E4 (§5 R6) |
| D-8 | A later `run_goal` never starts a task after a non-achieved verdict; the budget is persisted | Agent 1 C-11 | **RESOLVED** (N13) | — | **RESOLVED.** Candidate: Agent 6 lists it "to verify"; overlaps Agent 21's first-call terminality | GOAL-6, GOAL-10 |
| D-9 | An unsettled mutation cannot make an explicitly replay-safe action in doubt | Agent 1 C-7 scoping | not a round-2 row | — | **RESOLVED AS A CLARIFICATION — the candidate's broader fence is the correct reading** (see §1.1) | rev 3 `_unsettled3`, S24/S24b/S24c, `test_unsettled_mutation_is_always_in_doubt_for_a_mutating_step` |

### 1.1 D-9: why the apparent conflict is not a conflict

Agent 6's port fences **every** mutation with a recorded attempt and cites Agent 1's C-7. Agent 1's C-8 defines "explicitly replay-safe" as `retry_safe is True ∧ idempotent is True ∧ side_effects ∈ {none, read_only}`. No mutation is effect-free, so **no mutating action is explicitly replay-safe**; C-7's qualifier "non-retry-safe" is therefore satisfied for every mutation. D-9 survives only for a non-mutating row that carries an unsettled `mutation.*` entry, which a well-formed ledger cannot produce.

Revision 3 encodes exactly that (`_unsettled3`): a mutating row with an unsettled mutation entry is IN_DOUBT even if a caller claims `explicitly_replay_safe=True` (an inconsistent fact set fails closed); a non-mutating row keeps D-9. The candidate's `unsettled_mutations` is correct in substance and is not a D-9 violation. It is, however, **dead code** (§5 R1), and the engine's effective fence is its own journal/recovery path.

### 1.2 Agent 10's nine unresolved rows, after revision 3

| Row | Agent 10's finding (`3a9ff79`) | Revision 3 | Pin | Status |
| --- | --- | --- | --- | --- |
| N03 | attempt 2 produced no verification; attempt 1's verdict is reused | `verification_attempt` must equal `current_attempt` | `test_n03_stale_verdict_is_not_success` | **RESOLVED** |
| N04 | attempt 2 produced no result; attempt 1's result is reused | `result_attempt` must equal `current_attempt` | `test_n04_stale_result_is_not_success` | **RESOLVED** |
| N05 | optional denial is indistinguishable downstream from a never-dispatched optional step | `optional_denied` output; a denial yields a permission claim for its subject, required or optional | `test_optional_denial_is_explicit_and_yields_a_permission_claim`, `test_optional_denial_is_distinguishable…` | **RESOLVED** (confirmation requested from Agent 15, §4) |
| N06 | approved A, retargeted to B: not representable | `approved_resource_roles` / `attempted_resource_roles`, `approval_valid`, `awaiting_approval` | `test_n06_approve_a_retarget_b_is_not_authorized` + 6 more | **RESOLVED** |
| N07 | an optional conflict disappears downstream | `conflicts` list in the verdict | `test_n07_optional_conflict_is_visible_downstream` | **RESOLVED** |
| N09 | required in-doubt + required denied → blocker `recovery_required` but episode `denied` | the fence owns the label: episode `failed`; the denial still yields its permission claim | `test_n09_required_in_doubt_owns_the_label_over_a_required_denial` | **RESOLVED** |
| N12 | `http_status_ok` with `status=True` reached `succeeded` | a present, non-integer `status` is UNVERIFIABLE under every policy | `test_present_non_integer_status_is_unverifiable` (6 cases) | **RESOLVED** |
| N14 | a task with an open fence is published as `failed` with an episode | required in-doubt → terminal FAILED (Agent 1's C-8) with **no positive claim** and label `failed`; achieved + optional in-doubt → `fenced`, no episode | `test_n14_required_failure_plus_optional_in_doubt_writes_no_positive_claim`, `test_achieved_plus_optional_in_doubt_is_fenced_not_completed` | **RESOLVED**, with policy decision **P2** |
| N15 | optional awaiting approval does not exist as a state | `authorization_state`; the task is non-terminal `awaiting_approval`, no event, no episode, goal `approval_pending` | `test_awaiting_approval_task_is_not_terminal`, `test_n15…` | **RESOLVED** |
| C2 residual | `StepFacts` had no attempt identity | same as N03/N04 | `test_p01_p02_the_two_timelines_are_no_longer_indistinguishable` | **RESOLVED** |
| C5 partial | no `conflict` marker exposed for any step | `conflicts` | `test_required_conflict_is_unverifiable_and_reported` | **RESOLVED** |
| C6 partial | the labels do not follow the fence | label precedence (§3.7) | `test_n09…`, `test_n14…` | **RESOLVED**, with **P2** |
| C4 residual | `unknown` keeps a goal active indefinitely | unchanged; it is a liveness question for Agents 16 / 30 | `test_goal_postcondition_default_is_unknown` | **POLICY DECISION P5** |
| C9 | CI / gate truth | not a contract matter | — | **NOT EVALUABLE** — no Actions run exists |

Agent 10's report asks for a re-run of `build_round4_table.py` against the revised model. Revision 3 changes `StepFacts`; the Agent 10 harness constructs revision-2 `StepFacts`, so its nine `xfail` rows must be re-classified by Agent 10 against `contract_model_rev3.StepFacts3`. I do not edit another agent's harness.

### 1.3 Agent 22's five counterexamples (Finding `I45-A22-3`)

| # | Agent 22's counterexample | Disposition | Clause / pin |
| --- | --- | --- | --- |
| 1 | Non-HTTP error-shaped observations without integer `status` or `ok` (`{"error": …}`, `{"error": …, "status": "502"}`, `{"success": false}`) | **ADOPTED, and tightened.** `ok` present and not exactly `True` → FAILED (was: only `ok is False`; other values were UNVERIFIABLE). `success` present and not exactly `True` → FAILED (new). Truthy top-level `error` → FAILED (already V-AUTH-2c). A present non-integer `status` → UNVERIFIABLE (new, stricter than Agent 22: no negative claim is made from a malformed observation) | V-AUTH-2, V-AUTH-2c, V-AUTH-2d, V-AUTH-2e; `test_ok_that_is_not_exactly_true…`, `test_success_envelope_false…`, `test_present_non_integer_status_is_unverifiable` |
| 2 | Bug in the main report's V-AUTH-3 pseudo-diff: `registry_default_policy(spec)` must be forwarded into `trusted` | **MOOT under D-3.** The registry-default alternative is not adopted, so there is no `effective_trusted` to forward. The candidate must **not** make this change while C-3 stands | D-3, §3.3 |
| 3 | `schema_keys.keys` may be `"ab"`, `[""]`, `123` | **ADOPTED.** `policy_checks_something` is true only for a list of at least one non-blank, stripped string; anything else → UNVERIFIABLE, and the plan schema refuses it. Verification must be **total**: an exception inside verification is UNVERIFIABLE, never a crash that leaves the step RUNNING | V-AUTH-1b; `test_schema_keys_without_usable_keys_is_unverifiable` |
| 4 | `http_status_ok` bounds widened (`200..599`) or `bool` as `int` (`min=False`) | **ADOPTED.** `min`/`max` must be non-bool integers with `200 ≤ min ≤ max ≤ 299`; otherwise the policy is malformed → UNVERIFIABLE. A non-2xx integer status is still FAILED first (Agent 1's C-4) | V-AUTH-1c (new); `test_http_status_ok_bounds_must_be_2xx_integers` |
| 5 | Audit-event compatibility: `verification.failed` must still be emitted whenever verification does not succeed | **ADOPTED.** `verification.failed` is emitted for every non-success with `detail["outcome"]`; `verification.unverifiable` may be emitted **in addition**, never instead | EVT; candidate D12, D13 |

Agent 22's own matrix numbers are unchanged by this addendum and remain for Agent 22 to re-run on the candidate: `main@77dad38` 3 PASS / 33 FP / 2 FN; `PR #30@97d94d2` 21 PASS / 17 FP; `PR #31@4346f1f` 14 PASS / 22 FP / 2 FN; `Agent 3@4cda5d0` 20 PASS / 17 FP / 1 FN.

### 1.4 Policy decisions that are not mine to make

| # | Decision | Owner | My recommendation |
| --- | --- | --- | --- |
| **P1** | — (D-9) | — | No decision needed: §1.1 resolves it as a clarification. |
| **P2** | Achieved task + **optional** step in doubt: `fenced` (non-terminal, no episode, goal `recovery_required`) — my TASK-9b — or Agent 1's C-8 "durable failure" (the candidate's `task_achieved` P2 fails the task when **any** step is IN_DOUBT) | Agent 1 | Keep TASK-9b. An optional in-doubt effect must not be presented as success (Agent 16) and must not erase verified required success (Agent 15 R4-15-7). The obligation stays visible in `optional_in_doubt` + the recovery record. If C-8 is read as covering optional steps, the candidate's behaviour is conformant and the contract must change instead. |
| **P3** | V-AUTH-3b: does a registry `default_verification` policy count as author-declared for a mutation? | Agent 1 (Issue #61 assigns the decision) | Keep C-3 (§3.3). |
| **P4** | F07b legacy handling: is "primary-only record authorizes a single-role step with the same value, never a multi-role step" the accepted rule? | Agent 1, with Agents 14 and 19 | Adopt §3.4 as written; it is the only rule that never widens an approval. |
| **P5** | GOAL-9 while no evaluator exists: every achieved task leaves its goal ACTIVE with `verify_postcondition` | Agent 1, with Agents 16 and 30 | Accept the truth consequence and bound the liveness cost: the goal layer must expose `verify_postcondition` as an operator action, and Agent 30's evaluator must be registered before any goal-completion claim is made in release evidence. |
| **P6** | Does an **optional** denial create a permission claim about its subject? | Agent 15 and Agent 1 | Yes (§4). It is an authorization fact (MEM-4), not positive achievement knowledge, and it is what makes an optional denial distinguishable from a skip. |

---

## 2. Facts revision 3 adds, and where an implementation must get them

| Fact | Durable source an implementation must use | Missing ⇒ |
| --- | --- | --- |
| `current_attempt` | `PlanStep.attempts` at the deciding boundary | — |
| `result_attempt` | a persisted `PlanStep.result_attempt` written when `step.result` is stored | UNVERIFIABLE (legacy rows are never success) |
| `verification_attempt` | `detail["attempt"]` on every `verification.passed` / `verification.failed` event, and the persisted `PlanStep.verification_attempt` | UNVERIFIABLE |
| `authorization_state` | a step-correlated `approval.denied` / `permission.denied` event; a PENDING `ApprovalRequest` whose fingerprint equals the step's current fingerprint | `none` |
| `declared_success` | `result["success"]` | `absent` |
| `status_code_present` | `"status" in result` | `False` |
| `policy_bounds_valid` | `validate_verification_spec` and `_verify` both enforce non-bool ints with `200 ≤ min ≤ max ≤ 299` | `False` |
| `approved_resource_roles` | `ApprovalRequest.resources` (ordered `{role, kind, value_presentation, fingerprint}`) | `None` |
| `attempted_resource_roles` | `resolve_resources(spec, step.params)` at the authorization seam, ordered as declared | `None` |
| `approval_legacy_primary_only` | the stored approval record has no `resources` key (or `fingerprint_version < 2`) | `False` |

A fact is never inferred from text, from a stored label, or from the presence of a key without its value.

---

## 3. Implementation-level truth tables

The generated tables are `decision_table_rev3.md` / `.json`. The tables below are the same decisions written for an implementer: inputs, decision, and what must be persisted or emitted. "Persisted" means written to the durable row before any consumer reads it; "emitted" means one audit event with the stated detail.

### 3.1 GOAL-9 — external postcondition

**Inputs.** `achievement` of the authoritative task of the latest plan version (through the single accessor, never from `Task.status`); `postcondition ∈ {satisfied, unknown, unsatisfied}`; `prior_unsuccessful` per required index (persisted with the goal); `recovery_open`; `awaiting_approval`; the first required outcome that is not SUCCEEDED.

**Evaluator constraints (the producer).** The verdict is evaluated against observed external state. It may not read the task row, the step outcomes, the episode, a memory claim, or its own previous verdict as evidence. It is re-evaluated at every goal decision. It is persisted on the goal as `postcondition` with `evaluator`, `plan_version`, `task_id`, `observed_at`. When no evaluator is registered, or the evaluator cannot decide, the value is `unknown`.

| achievement | postcondition | prior | next_action | goal state | blocker | replan | new task on a later `run_goal` | emitted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| achieved | satisfied | any | `complete` | `completed` | — | no | no | `goal.completed` |
| achieved | unknown (default) | any | `verify_postcondition` | `active` | — | no | no | `goal.postcondition` (`verdict: unknown`) |
| achieved | unsatisfied | 0 | `replan` | `active` | — | yes | no | `goal.postcondition` (`verdict: unsatisfied`) |
| achieved | unsatisfied | ≥ 1 (budget 2) | `blocked` | `blocked` | `postcondition_unsatisfied` | no | no | `goal.blocked` |
| partial / unverified / not_achieved | **not consulted** | 0 | `replan` | `active` | — | yes | no | — |
| partial / unverified / not_achieved | **not consulted** | ≥ 1 | `blocked` | `blocked` | `required_work_failed` / `required_work_unverified` / `required_work_not_executed` | no | no | `goal.blocked` |
| in_doubt (required) | **not consulted** | any | `recovery_required` | `blocked` | `recovery_required` | no | no | `goal.blocked` |
| achieved + optional in doubt | **not consulted** | any | `recovery_required` | `blocked` | `recovery_required` | no | no | `goal.blocked` |
| required denied | **not consulted** | any | `authorization_denied` | `blocked` | `authorization_denied` | no | no | `goal.blocked` |
| required skipped | **not consulted** | any | `skipped_work` | `blocked` | `work_skipped` | no | no | `goal.blocked` |
| any, with a step awaiting approval and no terminally blocking required step | **not consulted** | any | `approval_pending` | `blocked` | `approval_pending` | no | no | `goal.approval.pending` |

`satisfied` never rescues non-achieved work (Agent 10 N02). `unknown` never completes a goal (N19). The budget is a backstop: skipped, denied, in-doubt and waiting required work block immediately and never consume it.

**Candidate today.** `postcondition` appears once in `engine.py`, in a comment (D5); the engine has no postcondition attribute (D15); goal completion derives from task completion. GOAL-9 is **not implemented**.

### 3.2 OBS-1 — conflicting observations

**Subject.** `capability/action` plus the ordered `(role, kind, canonical value)` list of the step's resources. Two steps act on the same subject only when both parts are equal.

**Verified observation.** The normalized content a step's own verification established on its current attempt: for a read, the bytes; for a mutation, the post-state the engine observed independently; for an HTTP fetch, the status and a digest of the body. Only **verified** observations (step outcome SUCCEEDED before the conflict pass) can take part in a conflict. Text, error messages and unverified results are never compared.

**Decision.** Within one task, if two verified observations of one subject disagree after normalization, the subject is not established: every step whose observation takes part in the conflict becomes UNVERIFIABLE.

| observations of subject S in one task | step outcomes | `conflicts` | task verdict | memory for S | emitted |
| --- | --- | --- | --- | --- | --- |
| one verified | succeeded | — | unchanged | per the verdict | — |
| two verified, equal after normalization | both succeeded | — | unchanged | per the verdict | — |
| two verified, different | **both** unverifiable | `[i, j]` | required step involved → `unverified` (or worse) and task FAILED; only optional steps involved → verdict unchanged | **no claim of either polarity** | `observation.conflict` (`subject`, `steps`, digests) |
| two attempts of the **same** step verified different content | that step unverifiable | `[i]` | as above | none | `observation.conflict` |
| one verified + one unverified, different | the unverified one is already non-success; **no conflict declared** | — | unchanged | the verified step's claim stands | — |
| two verified observations of **different** subjects disagree | unchanged | — | unchanged | unchanged | — |
| a conflict on S and a verified step on T | S's steps unverifiable; T's step succeeded | `[…]` | T is not demoted (OBS-4) | T's claim stands | — |

**Producer.** A pure function in the single classifier module: `observation_conflicts(steps, normalized_observations) -> list[Conflict]`. The engine supplies the normalized observation at each terminal site. If no producer exists, the implementation's report must say "OBS-1 NOT IMPLEMENTED"; a silent omission is a contract violation (OBS-3).

**Candidate today.** `conflicting` appears zero times in `engine.py` (D6). OBS-1 is **not implemented**.

### 3.3 V-AUTH-3b — is a registry default an author declaration for a mutation?

| mutating | applied policy came from | authority | C-3 (adopted, D-3) | V-AUTH-3b (alternative) |
| --- | --- | --- | --- | --- |
| no | any | explicit / registry | SUCCEEDED if the policy passes | same |
| yes | `ActionSpec.trusted_verification` | explicit | SUCCEEDED | SUCCEEDED |
| yes | `ActionSpec.trusted_verification`, applied as the registry default | registry | SUCCEEDED | SUCCEEDED |
| yes | `ActionSpec.default_verification` **not** in `trusted_verification` | registry | **UNVERIFIABLE** | **SUCCEEDED** |
| yes | `ActionSpec.default_verification` not in `trusted_verification`, requested by the plan | explicit | UNVERIFIABLE | UNVERIFIABLE |
| yes | a plan-proposed policy not in `trusted_verification` | explicit | UNVERIFIABLE | UNVERIFIABLE |
| yes | independent engine evidence (its own read-back, or a separate read-only `observe_effect`) | — | SUCCEEDED — independent evidence is authority for the policy it established | same |
| yes | unknown policy, or `schema_keys` with no usable keys | any | UNVERIFIABLE | UNVERIFIABLE |
| any | `historical_default` | historical_default | UNVERIFIABLE | UNVERIFIABLE |

The two readings agree on every built-in mutating capability (`write.py` declares `("write_verified",)`, `append.py` `("append_verified",)`). They differ in exactly one cell: a third-party mutating capability that sets `default_verification` without `trusted_verification`, when the resolver applied that default.

**Recommendation (P3).** Keep C-3. `default_verification` is a suggestion shown to planners; `trusted_verification` is the author's explicit statement that a policy proves the effect. A capability that wants its default trusted declares it in `trusted_verification` — one line. The cost of C-3 is that such a capability is UNVERIFIABLE until it does; the cost of V-AUTH-3b is that a shape-only default (`non_empty`) would let a mutation grade itself.

**Implementation notes.** `classify_verification(policy, passed, *, mutating, authority, trusted)`. Under C-3 the caller passes `trusted = spec.trusted_verification` (plus the policy itself only when independent evidence established it). Under V-AUTH-3b the caller would add `registry_default_policy(spec)` when `authority == "registry"` — this is Agent 22's item 2 and must **not** be made while C-3 stands. PR #30's registry precedence for `http.get` (a semantic registry default cannot be weakened by a plan) is a **resolution** rule — which policy is applied — and is retained; it is not a trust rule for mutations.

**Candidate today.** C-3 is implemented (A7, A8: `write_verified` and `non_empty` on a mutating row with `trusted_verification=()` are both UNVERIFIABLE). V-AUTH-3b is not adopted, as Agent 6's report states.

### 3.4 F07b — resource-bound approvals and legacy primary-only records

**Inputs.** `approved_resource_roles` (ordered, complete, from the stored approval record) and `attempted_resource_roles` (ordered, complete, derived at the authorization seam from the live `ActionSpec` and the step's params). Optionality is not an input.

| stored record | step's live role set | decision | task / step | emitted |
| --- | --- | --- | --- | --- |
| none, approval required | any | **not authorized** | `awaiting_approval`; step PENDING; one durable request per fingerprint | `approval.requested` |
| full role list | equal, same order | **authorized** | execute | `task.approval.resumed` (role list in detail) |
| full role list | one value differs (retarget A → B) | **not authorized** | `awaiting_approval`; a **fresh** request for the current set; the old approval stays APPROVED in history, bound to its own fingerprint | `approval.requested` |
| full role list | same values, order swapped | **not authorized** | as above | `approval.requested` |
| full role list | a role dropped | **not authorized** | as above | `approval.requested` |
| **legacy primary-only** | exactly one role, equal to the recorded primary | **authorized** | execute | `task.approval.resumed` (`legacy: true`) |
| **legacy primary-only** | one role, different value | **not authorized** | fresh request | `approval.requested` |
| **legacy primary-only** | two or more roles | **not authorized**, whatever the params digest says | fresh request | `approval.requested` |
| any | the task becomes terminal for another reason | the pending request is closed **EXPIRED** (DENY-4) | — | `approval.expired` |
| any, optional step | identical to the required case | identical | identical | identical |

**What the record must contain.** `ApprovalRequest.resources`: an ordered list of `{role, kind, value_presentation, resource_fingerprint}`. The fingerprint gains `resource_roles: [[role, kind, fingerprint], …]` and a `fingerprint_version`. The operator-facing summary names **every** role in declared order with its presented value, and is part of the record shown before the decision.

**Candidate today (measured, §5).** The fingerprint binds a digest of every parameter, so approve-A / retarget-B does not match (C3, C9) and a pre-F07 record without the digest never matches (C10, C11). It does **not** bind the ordered role set (C4, C5, C6). The durable `ApprovalRequest` has no `resources` field (C12, C13) and its summary names only the primary resource (C14, C15). The task-level mirror does carry the ordered roles (C17, C18). The fingerprint has no `required`/`optional` key (C19).

### 3.5 Optional denied / awaiting approval (joint with Agent 15)

| case | step outcomes | achievement | task status | event | episode | goal | memory + / − / permission | explicit markers |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| required succeeded + optional **denied** | `succeeded`, `denied` | achieved | `completed` | `task.completed` | `completed` | may complete (GOAL-9 decides) | +1 / −0 / **p1** | `optional_denied: [i]`; denial in `authorization.denials` |
| required succeeded + optional **awaiting** | `succeeded`, `not_run` | `unverified` (provisional) | `awaiting_approval` | none | none | `approval_pending` / blocked | +0 / −0 / p0 | `awaiting_approval: [i]`; one durable request |
| required succeeded + required awaiting | `succeeded`, `not_run` | `unverified` (provisional) | `awaiting_approval` | none | none | `approval_pending` / blocked | +0 / −0 / p0 | `awaiting_approval: [i]` |
| required **denied** | `denied` | not_achieved | `failed` | `task.failed` | `denied` | `authorization_denied` / blocked | +0 / −0 / p1 | — |
| required denied + optional awaiting | `denied`, `not_run` | not_achieved | `failed` | `task.failed` | `denied` | `authorization_denied` / blocked | +0 / −0 / p1 | `expire_approvals: [i]` |
| required denied + required in doubt | `denied`, `in_doubt` | in_doubt | `failed` | `task.failed` | **`failed`** | `recovery_required` / blocked | +0 / −0 / p1 | — |
| required succeeded + optional in doubt | `succeeded`, `in_doubt` | achieved | `fenced` | none | none | `recovery_required` / blocked | +0 / −0 / p0 | `optional_in_doubt: [i]` |
| required failed + optional in doubt | `failed`, `in_doubt` | not_achieved | `failed` | `task.failed` | `failed` | `recovery_required` / blocked | +0 / −1 / p0 | — |
| required succeeded + optional conflict | `succeeded`, `unverifiable` | achieved | `completed` | `task.completed` | `completed` | may complete | +1 / −0 / p0 | `conflicts: [i]` |
| no required work + optional awaiting | `not_run` | not_achieved | `failed` | `task.failed` | `failed` | bounded replan | +0 / −0 / p0 | `expire_approvals: [i]` |

**Rules.** (1) An optional step never changes the verdict (TASK-5) — so an optional denial, skip, failure, unverifiable or conflict does not erase verified required success. (2) A denial is an authorization fact about its subject whatever the step's optionality (MEM-4): it yields a permission claim and is recorded in `authorization.denials` with the step index and scope. (3) A step waiting for an approval is `not_run`, never a failure and never a success; the task is non-terminal; no episode is written; the goal is blocked with `approval_pending`; the verdict is provisional and is never persisted as an achievement. (4) A pending approval cannot rescue refused or failed required work: the task is terminal FAILED and the request is closed EXPIRED. (5) Approval binding is identical for required and optional steps (§3.4).

**What Agent 15 measured** on PR #30 `97d94d2` (`0262d40`): approval binding identical for required and optional (R4-15-1); retarget A → B rejected for both (R4-15-2); terminal tasks immutable (R4-15-3); optional denial explicit with a step-correlated `approval.denied` and episode `denied` (R4-15-4); optional awaiting explicit, durable and never success (R4-15-5). On that SHA the optional marker was a dynamic attribute, so "required flags" read `[True, True]`.

**What I measured** on `8959ba2`: Agent 15's three suites, copied unmodified into a scratch tree, give `7 failed, 51 passed, 1 skipped` (exit 1) against `10 failed, 49 passed` on PR #30 (exit 1, reproduced). Details and the two confirmations I ask of Agent 15 are in §4.

### 3.6 Attempt identity (EXEC-1…3, revision 3)

| `current_attempt` | `result_attempt` | `verification_attempt` | verdict | outcome |
| --- | --- | --- | --- | --- |
| 1 | 1 | 1 | passed | SUCCEEDED |
| 2 | 2 | 1 (attempt 1's verdict reused) | — | UNVERIFIABLE |
| 2 | 1 (attempt 1's result reused) | 2 | — | UNVERIFIABLE |
| 2 | 2 | 2 | failed | FAILED |
| 2 | 2 | 1 | failed (attempt 1's) | UNVERIFIABLE — an old failure is not this attempt's failure |
| unknown (legacy row) | unknown | unknown | — | UNVERIFIABLE |

### 3.7 Label precedence under an open fence or a pending approval (TASK-8/9, revision 3)

| condition | task status | event | episode | goal |
| --- | --- | --- | --- | --- |
| no required work | `failed` | `task.failed` | `failed` | bounded replan |
| a **required** step in doubt | `failed` | `task.failed` | `failed` — never `denied` | `recovery_required` |
| a required step refused / failed / unverified / not run (not waiting) | `failed` | `task.failed` | `denied` only if a required denial is why | per the blocker |
| any step awaiting approval, no terminally blocking required step | `awaiting_approval` | none | none | `approval_pending` |
| achieved, an **optional** step in doubt | `fenced` | none | none | `recovery_required` |
| achieved, nothing open | `completed` | `task.completed` | `completed` (`recovered` after a mid-execution resume) | GOAL-9 decides |

### 3.8 Malformed observations (V-AUTH-2, revision 3)

| observation | outcome | claim |
| --- | --- | --- |
| `ok` present and not exactly `True` (`False`, `0`, `"false"`, `None`) | FAILED | negative |
| `success` present and not exactly `True` | FAILED | negative |
| truthy top-level `error` | FAILED | negative |
| integer `status` outside 200–299, any capability, any policy | FAILED | negative |
| `status` present and not a non-bool integer (`True`, `"200"`, `200.0`, `None`) | UNVERIFIABLE | none |
| `http_status_ok` with no `status` | UNVERIFIABLE | none |
| `http_status_ok` with malformed bounds and a 2xx status | UNVERIFIABLE | none |
| `http_status_ok` with malformed bounds and a non-2xx status | FAILED (C-4 first) | negative |
| `schema_keys` whose `keys` is not a list of non-blank stripped strings | UNVERIFIABLE | none |
| an exception raised inside verification | UNVERIFIABLE; the step becomes terminal; `verification.failed` is emitted with `outcome: unverifiable` | none |

---

## 4. Optional denied / awaiting approval — the resolution, and what I ask Agent 15 to confirm

Agent 15's Issue #61 addendum (`0262d40`, PR #41) and this addendum were written independently and agree on the substance:

| Question | Agent 15 (PR #30 `97d94d2`) | This addendum (normative) | Agreement |
| --- | --- | --- | --- |
| Does optionality weaken approval binding? | No — fingerprints identical for required and optional (R4-15-1) | Optionality is not an input to `approval_valid` (§3.4); rev 3 pins `test_optionality_is_not_an_input_to_approval_binding` | yes |
| Is a retargeted approval rejected for optional steps? | Yes (R4-15-2) | A03 in §3.4 | yes |
| Is an optional denial explicit? | Yes — error, step-correlated `approval.denied`, episode typed (R4-15-4) | `optional_denied`, `authorization.denials`, permission claim (§3.5) | yes, except the permission claim (**P6**) |
| Is optional awaiting-approval explicit and never success? | Yes — durable request, goal blocked, no episode (R4-15-5) | TASK-9c: non-terminal `awaiting_approval`, no episode, goal `approval_pending` (§3.5) | yes |
| Must optional skip/failure stop erasing verified required success? | Yes (R4-15-7, open on PR #30) | TASK-2/TASK-5; still open on the candidate (§5 R4) | yes |

Two points I ask Agent 15 to confirm in their next addendum:

1. **P6 — the permission claim.** An optional denial yields a permission claim (`denied`) for its subject, exactly as a required denial does. It creates no positive knowledge and does not change the task verdict. Without it, an optional denial and a never-dispatched optional step are indistinguishable downstream (Agent 10 N05, P03).
2. **The legacy fixture in `test_c9_skipped_required_work_reaches_a_durable_terminal_state`.** On the candidate the test self-skips ("C9 not exercised: no guidance skip occurred") because its seeded failure record has no `step` key and the candidate's `is_execution_failure` requires one. The candidate is conformant there (MEM-3: a negative claim needs a step-correlated failure), but the scenario is then **NOT RUN** on the candidate. A canonical-shape fixture (`{"step": 0, "category": "execution", …}`) would exercise it. That is Agent 15's file; I did not edit it.

---

## 5. Review of Agent 6's implementation — PR #62 head `8959ba2`

**Method.** `git archive origin/arena/59278080-arion | tar -x -C /tmp/cand` (scratch tree; the repository was not modified). `candidate_review.py` imports that tree and measures the facts the contract depends on; every line is in `candidate_review_8959ba2.txt` and is cited below by its label (A1…F8). Agent 15's three suites were copied unmodified into the scratch tree and run. Nothing here is CI, and the named candidate branch does not exist.

**What the candidate gets right.** D-3 (A7, A8). R-REQ fail-closed on `None`/`"false"` (A19, A20) and `optional=True` (A22). DENIED only from step-correlated `permission.denied` / `approval.denied` (A14, A16). `verification.failed` emitted for every non-success with `outcome` in the detail (D13). The engine's Stage B independent evidence for mutations (its own read-back, a separate read-only `observe_effect`) is stronger than the contract's floor. The mutation-intent journal refuses to dispatch a replay-unsafe mutation unless the recovery mechanism can create, enumerate and settle obligations. An undeclared spec is fenced on restart (E6: permissive defaults with `replay_declared` False → `in_doubt`). The retarget of an approved parameter is rejected (C3, C9) and a pre-F07 record never matches (C10, C11).

| # | Severity | Finding | Evidence | Clause | Required change |
| --- | --- | --- | --- | --- | --- |
| R1 | **blocker** | **Two completion predicates; the ported contract module is not the one in force.** `engine.py` imports only `StepOutcome, classify_verification` from `arion.state.outcomes`. `evaluate_completion`, `step_outcome`, `step_is_accomplished` and `unsettled_mutations` have **zero call sites** in `arion/` except `lifecycle.py`'s use of `step_outcome`. The predicates in force are `ArionEngine._task_completion` and `state.models.task_achieved` (the latter is what the episode builder calls), both of which read `StepStatus`. A row with `status=SUCCEEDED` and `outcome="unverifiable"` is achieved for the engine and unverified for the contract. Agent 6's report states "`evaluate_completion` is the only completion predicate" for R3-G01 / R3-G02 / R21-C03; at `8959ba2` that is not the case. | D1–D4, F2 | C-1, TASK-7, D-1, D-2 | Route every terminal decision through `evaluate_completion(task, events, registry)`. Reduce `_task_completion` / `task_achieved` to a wrapper over it. `step_is_accomplished` must return the re-derived outcome. |
| R2 | **blocker** | **D-1 not implemented.** `step_is_accomplished` and `step_outcome` return the persisted label before any fact. `build_episode_from_task` calls `step_outcome`, so a stale or injected `PlanStep.outcome="succeeded"` on a FAILED step becomes `verification.passed=[i]` in the episode. | A1–A4 | V-AUTH-5, D-1 | Re-derive; the label may only take away; count every mismatch in `label_conflicts` in the `task.outcome` detail. |
| R3 | **blocker** | **D-2 not implemented.** For `status=SUCCEEDED` the classifier calls `classify_verification(policy, True, authority="explicit")`: `passed` is hard-coded, `step.result` is never inspected, and no verification event is read. A row with `attempts=0`, `result=None` and no events is `succeeded`. The verification event detail carries no attempt number. | A5, A6, D7, F3 | EXEC-1…3 (rev 3), D-2 | Read the execution record; stamp `detail["attempt"]` on every `verification.*` event; persist `result_attempt` and `verification_attempt`; apply §3.6. |
| R4 | **blocker** | **Two required/optional accessors disagree.** `task_required_steps` and `build_episode_from_task` read `optional`; `outcomes.step_is_required` reads `optional` then `required`. A step with `required=False` is required for the engine and optional for the contract: a plan whose only step has `required=False` and succeeded is achieved for the engine and `not_achieved` for the contract; a required success plus a `required=False` failure is unachieved for the engine and achieved for the contract. End to end, Agent 15's `a7_optional_skip_preserves_required_success` and `a7_optional_failure_preserves_required_success` fail on the candidate with `required_flags [True, False]`. | F4, F5, F7, F8; `a15_suites_on_8959ba2.txt` | R-REQ-1…4, C-10, TASK-2/5 | One accessor (`step_is_required`) for the engine predicate, the episode builder and the goal layer. |
| R5 | major | **V-AUTH-4: `authority=None` is authoritative.** `classify_verification("non_empty", True, mutating=False, authority=None)` → `succeeded`; the engine passes `getattr(step, "_verification_authority", None)`. | A17 | V-AUTH-4 | Only `explicit` and `registry` are authoritative; `None` is not. |
| R6 | major | **D-7: the fence.** The ported `unsettled_mutations` returns nothing when the registry is `None` or the lookup raises, and it is never called. The engine's own path fences a RUNNING step whose capability is unregistered (E3, E4) but leaves a **PENDING** step with `mutation.attempted` and an unregistered capability untouched (`pending`, no outcome): the verdict then says "not started" about an attempt that may have applied. | A12, A13, D4, E2, E3, E4 | DISPATCH-3, DISPATCH-4 | Derive the fence from the ledger, the journal and the recovery records alone; an absent spec is unknown, never safe. |
| R7 | resolved | **D-9.** The candidate's broader fence is the correct reading of C-7 with C-8's definition (§1.1). The ported function is right in substance and unused. | A10, A11 | IN-DOUBT-3 | None. |
| R8 | major | **Memory promotion.** An episode with `outcome="completed"`, `passed=[0]`, `required=[0]` is promotable although (B3) an execution failure record names step 0, (B10) `verification.outcomes` says `failed`, (B11) it says `unverifiable`, or (B4) an authorization denial names step 0's scope. `guard_beliefs` (C-14) and the two-slot active view (MEM-5) do not exist. Agent 4's independent run on this SHA: M01–M03 and the 15 round-2.1/2.2 gates fixed; M04–M07, P01, P02 open. | B3, B4, B10, B11, D16, D17 | MEM-1, MEM-5, MEM-8 | `passed` must agree with `verification.outcomes` and with `failures` (no execution failure for an index in `passed`); denials go to the permission slot; subject-keyed active view over the full history; `guard_beliefs` at derivation, write and read. |
| R9 | major | **F07b: the role set is not bound, and the operator is not shown it.** The fingerprint binds every parameter through `params_digest`, so a retarget of a parameter is rejected today (the role view is derived from params in production). It does not name the ordered resource roles: swapping role order, or changing a role value in the role view alone, leaves the fingerprint equal, so any role whose value is not a param, or a change of role identity across spec versions, is outside the binding. The durable `ApprovalRequest` has no `resources` field and its operator summary names only the primary resource (`demo.copy/copy on a.txt (scope=filesystem:write, risk=medium)`) — the approver is never shown the destination. The task-level mirror does carry the ordered roles. | C1–C20 | §3.4 | Add `ApprovalRequest.resources`; add `resource_roles` and `fingerprint_version` to the fingerprint; render every role in the summary; apply the legacy rule. |
| R10 | major | **Agent 22's counterexamples are open in `_verify`.** `ok` is honoured only as `is False`; a `success` envelope is not read; `http_status_ok` bounds are not restricted to 200–299; a blank (`" "`) `schema_keys` key passes validation (it then fails closed unless the observation literally contains that key); outside `resource_kind == "url"` only `status >= 400` contradicts, so a 302 passes for a non-url capability; a missing or bool `status` under `http_status_ok` is FAILED where the contract says UNVERIFIABLE. | D8–D11; `_outcome_contradiction` | §1.3, §3.8 | Apply §3.8; make verification total. |
| R11 | major | **GOAL-9 and OBS-1 are not implemented.** `postcondition` appears once, in a comment; the engine has no postcondition evaluator; `conflicting` appears zero times. Agent 6's report says the same. | D5, D6, D15 | §3.1, §3.2 | Implement the producers or state "NOT IMPLEMENTED" in the candidate's report (OBS-3). |
| R12 | major | **EVT / C-17.** None of `task.outcome`, `step.recovered`, `verification.unverifiable`, `mutation.in_doubt`, `planning.guidance.refused`, `belief.superseded` exists in `EVENT_KINDS`; `verification.unverifiable` is never emitted. The engine emits `task.recovered` and `mutation.requires_recovery`. | D12, D13 | EVT, C-17 | Add the kinds before emitting them; emit one `task.outcome` per task with the verdict detail. |
| R13 | major | **An episode is written when a task is fenced.** `_settle_interrupted_mutations` and `_recover_interrupted_steps` call `_record_memory(task)` after fencing. For a required in-doubt step that is conformant if the label is `failed` and no positive claim is made (TASK-9a); for an optional in-doubt step it depends on **P2**. | engine source | TASK-9 | Follow the decision on P2. |
| R14 | positive | D-3, R-REQ fail-closed, step-correlated denial, `verification.failed` compatibility, independent effect evidence, journal-first dispatch, undeclared-is-fenced. | A7, A8, A14, A16, A19–A22, D13, E6 | — | Keep. |
| R15 | minor | `goal.approval.denied` is emitted without a `step_id`, and `step_was_denied` does not count it. The step-correlated `approval.denied` is emitted alongside, so DENY-1 holds in practice. | A15 | DENY-1 | Add the kind to `_DENIAL_KINDS` for rows that carry only the goal-level event. |
| R16 | minor | `Episode` has no `achievement` field (C-13 names one); the candidate stores `verification.achieved` and reads it only to take away (B2), which is the allowed direction. | B2 | MEM-1 | None. |
| R17 | coverage | Agent 15's C9 case is **NOT RUN** on the candidate (self-skip). | `a15_suites_on_8959ba2.txt` | — | See §4. |

**Agent 6's open question R5** ("Agent 3's P4 — a lower-confidence correction vs the store's strictly-higher-confidence supersedes"). The normative answer is MEM-5: the effective claim per subject is decided by the **newest** evidence over the complete durable per-subject history, and a later verified success clears an older `avoid` or `denied` regardless of confidence. The lower-confidence correction in the Round-2.2 reference was a workaround for a statement-keyed store and is superseded by MEM-5. The candidate must implement subject-keyed correction at the write boundary, not a confidence rule.

### 5.1 What Agent 6 must change, in order

1. R1 — one completion predicate, the contract's. 2. R2 — the label may only take away. 3. R3 — the execution record with attempt identity. 4. R4 — one required/optional accessor. 5. R5 — `authority=None` is not authoritative. 6. R6 — the fence from ledger, journal and recovery records. 7. R8 — promotion cross-checks, two-slot active view, `guard_beliefs`. 8. R9 — resource-role binding and operator display. 9. R10 — the malformed-observation rules. 10. R11 — GOAL-9 and OBS-1 producers (or the explicit "NOT IMPLEMENTED" statement). 11. R12 — event kinds. 12. R13 — follow P2.

Each change needs its own commit and a re-run of: the three gate modules; Agent 22's 38 cases; Agent 15's three suites; Agent 4's five suites; the contract tests in `docs/coordination/agent-reports/agent-03-evidence/test_proposal_outcome_contract.py` (50 tests; `18 failed, 32 passed` against the Round-2.2 reference at `0dae803`) and `test_contract_model_rev3.py` (61 pins).

### 5.2 What Agent 1 must decide

**P2** (optional in-doubt: fenced vs durable failure), **P3** (V-AUTH-3b), **P4** (F07b legacy rule), **P5** (GOAL-9 while no evaluator exists), **P6** (optional denial → permission claim, with Agent 15).

### 5.3 What Agent 10 is asked to re-run

`build_round4_table.py` and `test_agent10_round4_contract.py` against `contract_model_rev3.StepFacts3`, to re-classify N03, N04, N05, N06, N07, N09, N12, N14, N15 and the C2 / C5 / C6 residuals. I did not edit Agent 10's harness.

---

## 6. Evidence and reproduction

| Evidence file (under `docs/coordination/agent-evidence/agent-03/`) | What it is | Command | Exit | Result |
| --- | --- | --- | --- | --- |
| `candidate_review.py` | read-only probe of a checkout | — | — | `sha256 0ef14094268259812be3d420207f543f109cfe66797874da52cd66e5102725ad` |
| `candidate_review_8959ba2.txt` | probe output for PR #62 head `8959ba2` | `.venv/bin/python candidate_review.py /tmp/cand` | 0 | 124 lines; labels A1–F8 |
| `a15_suites_on_8959ba2.txt` | Agent 15's three suites on `8959ba2` | `.venv/bin/python -m pytest tests/test_agent15_optional_authorization_round4.py tests/test_agent15_optional_consistency_round4.py tests/test_agent15_required_optional_proposal.py -q -p no:cacheprovider -o addopts="" -W ignore::pytest.PytestUnknownMarkWarning -rA` | 1 | `7 failed, 51 passed, 1 skipped in 5.08s` (59 collected) |
| `a15_suites_on_97d94d2.txt` | the same suites on PR #30 `97d94d2` | same, in `/tmp/pr30` | 1 | `10 failed, 49 passed in 5.09s` — reproduces Agent 15's published counts |
| `contract_model_rev3.py` | revision-3 model | `.venv/bin/python contract_model_rev3.py .` | 0 | `decision=140 step=39 approval=9 authorization=11 bounded=12 postcondition=6 correction=9`; `disagreements: 0` |
| `test_contract_model_rev3.py` | 61 pins | `.venv/bin/python -m pytest test_contract_model_rev3.py -q -p no:cacheprovider -o addopts=""` | 0 | `61 passed in 0.06s` |
| `decision_table_rev3.md` / `.json` | generated tables | (same command) | — | 265 / 4590 lines |
| `contract_model.py`, `test_contract_model.py`, `decision_table.md` / `.json` | revision 2, unchanged | `.venv/bin/python -m pytest test_contract_model.py -q -p no:cacheprovider -o addopts=""` | 0 | `27 passed`; tables regenerate identically |

Scratch trees: `/tmp/cand` = `git archive origin/arena/59278080-arion`; `/tmp/pr30` = `git archive 97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`. Both are outside the repository. Agent 15's test files were copied from `0262d40` unmodified; the candidate's `pyproject.toml` was not edited (their markers are unregistered there, so the unknown-marker warning was ignored).

Delta between PR #30 and the candidate on Agent 15's suites: three tests that failed on PR #30 pass on the candidate — `test_completed_task_implies_positive_episode_and_goal[required_success_optional_skip]`, `[required_skip]`, `[legacy_missing_required]`. One test that passed on PR #30 is skipped on the candidate — `test_c9_skipped_required_work_reaches_a_durable_terminal_state`. The seven failures are the same optional skip/failure defect (R4).

---

## 7. Limitations

1. **The named candidate branch does not exist.** The review subject is PR #62 head `8959ba2`, the published candidate lineage. Every finding is about that SHA. When `candidate/reliability-2026-12-05` is published at a different SHA, this review must be repeated on that SHA.
2. **No CI.** No GitHub Actions run exists for any branch. All results are local.
3. **The model is a specification, not an implementation.** It proves what the contract decides for stated facts; it does not prove that any engine produces those facts. The producers for OBS-1, GOAL-9, attempt identity, authorization state and the approval role set are named here and remain unimplemented in the candidate.
4. **Sections E and F of the probe use stubs** (a storage object returning a fixed event list, a registry returning one spec or `None`). They measure the decision logic of `_settle_interrupted_mutations`, `_recover_interrupted_steps` and `task_achieved`, not a full engine run. The end-to-end evidence on this SHA is Agent 15's suites (§6) and Agent 4's five suites (their report).
5. **Agent 10's round-4 run used revision 2.** Its nine `xfail` rows are not passes; revision 3 answers them, but the re-classification is Agent 10's to run.
6. **Agent 22's 38 cases were not re-run by me.** Their disposition in §1.3 is a contract decision; the candidate's behaviour is from source reading and the probe labels D8–D13.
7. I did not test crash windows, concurrency, HTTP transport, or the F10 child-import attestation; those belong to Agents 5, 22, 23, 29.

---

## 8. Verdict

* **Contract:** D-1…D-9 are resolved as specified in §1. Agent 10's nine unresolved rows and C2 / C5 / C6 residuals are resolved in revision 3 (61 pins, 0 disagreements). Agent 22's five counterexamples are adopted, tightened, or moot under D-3. Five policy decisions (P2–P6) remain with Agent 1 and Agent 15.
* **Candidate lineage `8959ba2`:** **NOT CONFORMANT.** Four blockers (R1–R4), eight major findings (R5, R6, R8–R13). The ported contract module is present but is not the predicate in force; D-1, D-2, D-4, D-5, D-6, D-7 are not implemented; D-3 is.
* **Release state: HOLD / NOT READY**, consistent with Issue #61. No gate, candidate or CI claim is made by this report.

---

## 9. Publication record

* Commit: recorded in `docs/coordination/agent-evidence/agent-03/registry-entry-issue61-2026-12-05.md`.
* Pushed to `arena/b359d664-arion`; PR #60 conversation; Issue #61 comment — see the registry entry (issue comments are blocked for this token; the complete response is in the PR #60 conversation).
