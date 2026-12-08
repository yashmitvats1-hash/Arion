# Agent 3 — Outcome and memory-promotion contract (normative reference for the port)

## Identity

| Field | Value |
| --- | --- |
| Agent | 3 — outcome and memory-promotion contract authority |
| Date/time | 2026-12-05 (sandbox clock; work orders dated 2026-12-05) |
| Branch | `arena/b359d664-arion` |
| HEAD | `e8aefe4` (Addendum 2, the normative document and the model / conformance evidence; its parent `4cda5d0` is this report's first commit; the contract code is at the ancestor `0dae803` and is unchanged by this round) — this line is committed on top of `e8aefe4` as a child commit |
| Normative document | `docs/coordination/agent-reports/agent-03-normative-contract-decision-table-2026-12-05.md` — supersedes §1–11 of this report wherever the two differ (Addendum 2) |
| Base | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main` at branch creation) |
| Work order | `docs/coordination/30-agent-work-orders-2026-12-05.md` @ `621d3e6` (read with `git show`; not in this tree) |
| Environment | CPython 3.11.2, pytest 8.4.2, Linux sandbox; `.venv` recreated this round |
| CI | `gh run list` is empty; PR #30 and PR #31 have `statusCheckRollup: []`. **No CI evidence exists for any SHA in this report.** |
| Write ownership | report / patch proposal only. No production file, no shared gate, no `docs/agent_reports/**`, no competing branch. |

### Live refresh (fetched 2026-12-05, after the first synchronized return)

| Ref | Pinned by the work order | Live now | Moved? |
| --- | --- | --- | --- |
| `origin/main` | `77dad38` | `77dad38` | no |
| PR #30 `origin/arena/851b650e-arion` | `3309d2c` | **`97d94d2`** | **yes** — one commit, `docs/coordination/agent-reports/agent-01-*` only (`git diff --name-only 3309d2c 97d94d2` lists no `arion/`, `tests/` or `scripts/` file); production and tests are byte-identical to `3309d2c` |
| PR #31 `origin/arena/37d122c8-arion` | `baa315b` | **`4346f1f`** | **yes** — `38c8e53` (code: closes R3-G03 and R3-G04), `5c01e94` (Agent 6 report), `4346f1f` (Agent 6 response; docs only) |
| PR #29 | `39ade73` | `39ade73` | no |
| PR #28 | `0ffa517` | `51dd100` | yes (docs package; not inspected) |
| PR #33 | — | `a4e3fa4` | new (coordination docs) |
| `origin/arena/b976ac2b-arion` (Agent 10) | `1b1f691` | `2a1a950` | yes (not inspected) |
| `origin/arena/d5a28be7-arion` (Agent 27 CI) | `5d0067f` | `38da73e` | yes (not inspected) |
| `origin/arena/f7f9c14c-arion` | — | `e8e918c` | new (not inspected) |
| `origin/arena/c30ecd6a-arion`, `origin/arena/dcdd596d-arion`, `origin/arena/ef6bf8d5-arion` | — | `6295643`, `fc22c36`, `5202524` | new — Agent 18, Agent 15 and Agent 23 reports (not inspected) |

Two corrections to statements made elsewhere, recorded here rather than rewritten:

1. **PR #31 moved twice while this report was being written, and the first move changes two findings.** Every PR #31 measurement in this report is labelled with its head. Denial findings measured on `baa315b` are *not reproduced* on `5c01e94`; Agent 6 deleted the text heuristic at `38c8e53`. The second move (`4346f1f`) is documentation only and the probe table is byte-identical to `5c01e94`. The probe was re-run against all three heads with PR #30 pinned to `3309d2c` (`agent-03-evidence/contract_probe_baa315b.txt`, `contract_probe_5c01e94.txt`, `contract_probe_4346f1f.txt`).
2. **PR #30's "live head" as quoted by Agent 1's plan and Agent 6's report (`0b00b32`) is the parent of the pinned head `3309d2c`.** The single commit between them (`3309d2c`, "Round 3: six coordination gates, harness fixes, status package") touches only `tests/`, `docs/` and `scripts/` (`git diff --name-only 0b00b32 3309d2c` lists no `arion/` file). Production-code statements about PR #30 therefore hold for both SHAs; this report cites `3309d2c` throughout.

### Second refresh (fetched 2026-12-05, after Agent 10's challenge)

| Ref | Earlier in this report | Live now | Note |
| --- | --- | --- | --- |
| `origin/main` | `77dad38` | `77dad38` | no |
| PR #30 `origin/arena/851b650e-arion` | `97d94d2` | `97d94d2` | no |
| PR #31 `origin/arena/37d122c8-arion` | `4346f1f` | `4346f1f` | no |
| `origin/arena/b976ac2b-arion` (Agent 10) | `2a1a950` | **`bdf47f1`** | **inspected** — the challenge to this contract (PR #48) |
| `origin/arena/774aeba4-arion` (Agent 4) | `3b05522` | **`8625b6d`** | **inspected** — round-4 canonical memory probes (PR #53) |
| `origin/arena/c30ecd6a-arion` (Agent 18) | `6295643` | `6295643` | no |
| `origin/arena/dcdd596d-arion` (Agent 15) | `fc22c36` | **`11440a4`** | moved; not inspected |
| `origin/arena/ef6bf8d5-arion` (Agent 23) | `5202524` | **`0534968`** | moved; not inspected |
| `origin/arena/9ec54f5d-arion` (PR #29) | `39ade73` | **`fd3af58`** | moved; not inspected |
| `origin/arena/d5a28be7-arion` (Agent 27) | `38da73e` | **`7fb619f`** | moved; not inspected |
| `origin/arena/f7f9c14c-arion` (Agent 26) | `e8e918c` | **`49b86a9`** | moved; not inspected |
| `origin/coordination/30-agent-work-orders-2026-12-05` | `a4e3fa4` | `a4e3fa4` | no |

## Addendum — 2026-12-05, after Issue #45

Issue #45 ("Next-round canonical reliability assignments") was published while this report was being finished. It changes four things in this contract; the implementation-independent restatement is `docs/coordination/agent-reports/agent-03-normative-contract-decision-table-2026-12-05.md`, which supersedes this report wherever the two differ.

| Change | Issue #45 / Agent 1 | Effect on this report |
| --- | --- | --- |
| The status guard is no longer `http.get`-only | "Verification": HTTP errors and error-shaped observations must fail closed for any capability; Agent 1's rule C-4 | V-AUTH-2b is generalised from `http.get` to **any** capability (F-08, I-1 and the pseudo-diff change accordingly) |
| A structural policy that checks nothing fails closed | Agent 1's rule C-5 (`schema_keys` with missing/empty `keys`) | new V-AUTH-1b; not present in this report |
| Stored labels are never inputs to achievement | "Memory": derive from the episode's own executed, verified required steps, not stored labels; Agent 1's C-13 | MEM-1 is strengthened: the `achievement` / `outcome` / `verification.outcome` labels are never read; this report's "may only make the result more conservative" is withdrawn |
| The promotion guard runs at write, read and strategy selection, and correction is evaluated over the complete per-subject history | "Memory": quarantine at write/read/strategy-selection boundaries; correction across batches, restarts and beyond a small retrieval window; Agent 1's C-14, C-16 | MEM-5 is extended (per-subject latest index, no resource fallback) and a new MEM-8 quarantine rule is added |

Everything else in this report stands. PR #30's refreshed head `97d94d2` and PR #31's refreshed head `4346f1f` differ from `3309d2c` and `5c01e94` only under `docs/coordination/`, so no measurement here changes.

## Addendum 2 — 2026-12-05, after Agent 10's challenge (PR #48)

Agent 10's challenge (`arena/b976ac2b-arion` @ `bdf47f1`, `docs/coordination/agent-reports/agent-10-alternate-contract-challenge-2026-12-05.md`) tested the implementation at `f10fda7` because no normative document existed in the repository when it was written. That premise is answered by `docs/coordination/agent-reports/agent-03-normative-contract-decision-table-2026-12-05.md`, which is normative and supersedes §1–11 of this report wherever the two differ.

Agent 10's C1 is a counterexample to this report's V-AUTH-5 ("a persisted `step.outcome` written by the engine is read first and is not re-derived"). That rule was inconsistent with the Issue #45 addendum's own MEM-1 strengthening ("stored labels are never inputs"). It is withdrawn.

| # | Change | Source | Effect on this report |
| --- | --- | --- | --- |
| D-1 | A persisted `PlanStep.outcome` is a cache that may only take away: it can lower a SUCCEEDED derivation to UNVERIFIABLE or to the IN_DOUBT floor; it can never raise a non-success and never assert a specific failure, denial or skip fact | Agent 10 C1 (critical); Issue #45 "not stored labels"; Agent 1 C-13 | V-AUTH-5 is replaced. The proposal test `v_auth_5_persisted_outcome_wins_over_rederivation` is withdrawn; `test_persisted_label_may_only_take_away` in `agent-evidence/agent-03/test_contract_model.py` replaces it |
| D-2 | SUCCEEDED requires an execution record: an attempt (`attempts >= 1` or a correlated event), a non-null result, and a step- and attempt-correlated `verification.passed` / `verification.failed` | Agent 10 C2; Issue #45 "Task truth" | new EXEC-1…5; the S-OUT procedure gains two rows |
| D-3 | V-AUTH-3 follows Agent 1's C-3 literally (policy in `ActionSpec.trusted_verification`) | Agent 1 C-3 (binding) | this report's "or the policy of `ActionSpec.default_verification`" becomes V-AUTH-3b, **not adopted**; F-13's strictness concern is closed by rule choice, its test impact is still unmeasured |
| D-4 | Two verified observations of one subject that disagree make the subject UNVERIFIABLE | Agent 10 C5 | new OBS-1…4 |
| D-5 | A goal is never completed because a task completed; the goal layer supplies an independent postcondition verdict whose default is `unknown` | Agent 10 C4; Issue #45 "task and goal truth agree" | new GOAL-9; GOAL-1 gains a condition |
| D-6 | The active view keeps two slots per subject (achievability, permission) and one effective claim; inconclusive newest evidence suspends the claim | Agent 4 R4-P01; Agent 10 recommendation 4 | MEM-5 gains 5a…5e |
| D-7 | The re-dispatch fence never depends on the capability still being registered | Agent 10 C7; Issue #45 "Recovery-registry failure must fail closed" | new DISPATCH-3, DISPATCH-4 |
| D-8 | A later `run_goal` starts no task after a non-achieved verdict; the replan budget is in-loop and persisted | Agent 1 C-11; Issue #45 | GOAL-6 strengthened; new GOAL-10 |
| D-9 | An unsettled ledger entry cannot make an explicitly replay-safe action in doubt | Agent 1 C-7 | IN-DOUBT-3 scoped to non-replay-safe work |

**The reference implementation at `0dae803` is not the semantic reference.** The conformance run in `agent-evidence/agent-03/conformance_reference.txt` measures 18 step-level gaps, 13 task-verdict rows, 6 verdict-aggregation rows, 1 fence gap and 4 memory gaps against the contract, plus 3 cases the reference has no input for. "PORT PATCH" in the Verdict means "port the module and close these gaps", not "port the behaviour".

### C-1…C-17 mapping (Agent 1's D-10)

| Rule | Clause in the normative document | Status |
| --- | --- | --- |
| C-1 one classifier | §1 Vocabulary | confirmed |
| C-2 vocabulary | §1 Vocabulary | confirmed, unchanged |
| C-3 authoritative verification | V-AUTH-1…4, EXEC-1…3 | confirmed; strengthened by EXEC; V-AUTH-3 follows C-3 (D-3) |
| C-4 status guard for any capability | V-AUTH-2b | confirmed |
| C-5 `schema_keys` that checks nothing | V-AUTH-1b | confirmed |
| C-6 denial only from events | DENY-1…3 | confirmed |
| C-7 in-doubt only from durable evidence | IN-DOUBT-1…3, RECOVER-2 | confirmed (D-9) |
| C-8 explicit replay declaration, dispatch record, `step.recovered` | DISPATCH-1, DISPATCH-2, RECOVER-1 | confirmed |
| C-9 COMPLETED only when achieved | TASK-2, TASK-7, TASK-8 | confirmed |
| C-10 `required` fail-closed | R-REQ-1…4 | confirmed |
| C-11 goal never completes on a non-achieved task; no new task later | GOAL-1, GOAL-6, GOAL-10 | confirmed (D-8) |
| C-12 NOT_RUN yields no claim | MEM-3, MEM-9 | confirmed |
| C-13 re-derive always; labels never authority | MEM-1, V-AUTH-5 | confirmed; extended to the step level (D-1) |
| C-14 guard at derivation, write and read; quarantine | MEM-8 | confirmed |
| C-15 legacy revalidation as input only | MEM-11 | confirmed |
| C-16 later success adds a revision; superseded belief kept | MEM-5c, MEM-5e | confirmed |
| C-17 new `EVENT_KINDS` | §13 EVT | confirmed |

### Vocabulary confirmation (Agent 1's question)

Agent 1 asked whether the C-4 / C-5 additions and the C-13 / C-14 strengthenings change the vocabulary. **They do not.** `StepOutcome` keeps its seven values, `Achievement` its five, `Episode.outcome` its four. D-1…D-9 add facts and clauses only; D-3 narrows one rule and D-1 reverses one rule, and neither touches the vocabulary.

## Mission and scope

Produce the exact, minimal, implementation-ready contract and patch guidance Agent 6 can port onto PR #30's base: `StepOutcome` and `Achievement`; the precise success predicate; how required/optional legacy rows are read; when denial is authoritative; how unknown verification policies behave; how interrupted steps become in-doubt; how task and goal terminal states differ; how memory derives evidence from the episode's own plan; how a later verified result supersedes an earlier avoid without erasing history. Reconcile PR #30's capability-declared `ok=False` rule and its `work_skipped` goal blocker. Identify every incompatible hunk in Agent 3's own implementation and propose the smallest semantic translation. Give exact test cases and edge cases. No competing production branch; no test rewrites to fit Agent 3's naming.

## Files inspected

**Agent 3's reference (this tree, `0dae803`, unchanged)**

- `arion/state/outcomes.py` (416 lines) — `SHAPE/EFFECT/OUTCOME/KNOWN_VERIFICATION_POLICIES` 48–53, `AUTHORITATIVE_AUTHORITIES` 58, `_MUTATION_SETTLED_KINDS` 61–66, `_DENIAL_KINDS` 67, `step_is_required` 70, `step_is_accomplished` 84, `upstream_error` 101, `classify_verification` 114, `step_was_denied` 153, `step_mutation_unsettled` 164, `step_mutation_attempted` 185, `step_outcome` 196, `step_outcomes` 252, `CompletionVerdict` 264, `evaluate_completion` 303, `unsettled_mutations` 365.
- `arion/memory/promotion.py` (507 lines) — `episode_achievement` 80, `episode_has_authorization_denial` 124, `episode_has_execution_failure` 153, `lesson_claims_success` 157, `PromotionDecision` 165, `classify_guidance` 186, `filter_guidance` 223, `guard_beliefs` 268, `contradiction_for` 337, `corrections_for` 415.
- `arion/orchestration/engine.py` — `_finalize_task` 3652, `_fence_in_doubt_mutations` 3702, `_complete_task_shared` 3773, `_execute_step` 4457, `_execute_with_retries` 4866 (terminal sites 5022–5183), `_normalize_step_verification` 5192, `_verify` 5268, `_promotable_beliefs` 5589, `_record_memory` 5631.
- `arion/memory/lifecycle.py` — `build_episode_from_task` 72 (`plan_summary` 91–103, `verification` 137–157, `failures` 159–168, `authorization` 181–198, `achievement`/`step_outcomes` 231–234), `_category_for` 308.
- `arion/memory/guidance.py` — `_is_execution_failure` 181, `build_guidance_for_episode` 202 (failed branch 237–274, completed branch 276+), `DeterministicMemoryGuidance.build` 313 (no subject reconciliation).
- `arion/cognition/progress.py` — `latest_required_unmet` 282–293, Rule 8 at 405, Rule 9 at 419.
- `arion/state/models.py` — `StepOutcome` 87–117, `STEP_OUTCOMES` 119, `Achievement` 122–129, `PlanStep.required`/`outcome` 178–179, `to_dict` 201 (`required` written unconditionally) / 210 (`outcome`), `from_dict` 214 / 242–243 (fail-closed reader).
- `arion/capabilities/registry.py` — `ActionSpec.trusted_verification` 135.
- `tests/test_round2_outcome_truth.py`, `tests/test_round3_learning_path_gates.py` (R3-L07 307, R3-L08 342), `docs/research/agent3-round3-continuous-learning.md`.

**PR #30 `3309d2c` (read with `git show`; engine copied to `/tmp/pr30_engine.py`)**

- `arion/orchestration/engine.py` (6229 lines) — `_record_recovery_required` 490, `_persist_mutation_intent` 729, `_fence_task_on_in_doubt_mutation` 929, `_run_goal_owned` `skipped_work` 2191, `_clear_stale_blockers` 2358, `_block_on_skipped_work` 2378, sequential completion 3487–3500, sequential failure 3588–3603, shared failure 3850–3863, `_complete_task_shared` 4128–4150, shared `skipped_work` 4232, `_run_step_worker` 4687, `_execute_step` 4823 (normalization call 4866), `_execute_with_retries` 5263 (RUNNING 5403, journal 5404–5413), `_normalize_step_verification` 5612, `_verify` 5682 (unknown-policy else-branch 5745–5747), `_record_memory` 5923, `learn_from_terminal_tasks` 6082, `_derive_beliefs` 6131.
- `arion/capabilities/registry.py` — `ActionSpec` 82 (defaults 130–133), `KNOWN_VERIFICATION_POLICIES` 463, `SEMANTIC_VERIFICATION_POLICIES` 476, `HISTORICAL_DEFAULT_POLICY` 485, `is_mutating` 488, `VerificationResolutionError` 502, `resolve_verification_policy` 506.
- `arion/cognition/progress.py` — `expected_indices` 182/210–217, `latest_succeeded`/`latest_skipped` 268–275, `skipped_only` 284–287 (over **every** expected index; no `required` notion), `latest_failed` 418–422, Rule 4 348, Rule 8 424–438, Rule 9 440–446, Rule 9b 448–481, Rule 10 483.
- `arion/capabilities/http.py` 271–280 (result carries no `ok`), `arion/observability/events.py` (no `task.outcome`, no `step.recovered`), `arion/state/models.py` (no `required`, no `outcome`).
- `tests/test_verification_authority.py`, `tests/test_verification_engine_authority.py`, `tests/test_round3_coordination_gates.py` (R3-G01…G06), `tests/test_round22_false_success_loop.py` (c06), `docs/agent_reports/ARION_ROUND_3_INTEGRATION_PLAN.md` (D-1, R3-CANON 1–10, §2.4, §3).

**PR #31 `baa315b` and `5c01e94`**

- `arion/state/outcome.py` — `baa315b`: `DENIAL_MARKERS` 46–54, `IN_DOUBT_MARKERS` 59–62, `is_denial` 99, `step_outcome` 114, `task_outcome` 145, `verification_status` 220. `5c01e94`: `AUTHORITATIVE_DENIAL_KINDS` 47–51, `IN_DOUBT_MARKERS` 55–59, `denial_evidence` 98, `step_outcome(step, *, denied=False)` 140, `task_outcome(task, *, denial_steps=None)` 193 (precedence table 197–213), `unsatisfied_required` 245, `describe_unsatisfied` 255, `verification_status` 270; `is_denial` and `DENIAL_MARKERS` deleted.
- `arion/state/models.py` 115 (`required: bool = True`), 150–151 (serialized only when optional), 178 (`required=bool(d.get("required", True))`).
- `arion/orchestration/engine.py` at `5c01e94`: `_recover_interrupted_steps` 427–520 (`retryable` 463–467), `_block_on_refused_required_work` 2066, durable dispatch record 5122–5130, `_verify` 5370 (`declared = result.get("ok")` 5379).
- `arion/capabilities/http.py` 262–271 (`"ok": successful_status`).
- `arion/memory/guidance.py` — `has_positive_success_evidence` 187, legacy gate 308, `_reconcile_guidance_subjects` 387.
- `arion/memory/lifecycle.py` at `5c01e94`: `episode_outcome_for` 35, canonical `verification` keys 160–176, `not_executed` failures 189–205, `_denied` 264, `_category_for` 271.
- `tests/test_memory_legacy_revalidation.py`, `tests/test_r3_g03_denial_provenance.py`, `tests/test_r3_g04_goal_terminal_on_refused_work.py` (new at `5c01e94`), `docs/coordination/agent-reports/agent-06-reliability-implementation.md`.

**Agent 10's challenge (`arena/b976ac2b-arion` @ `bdf47f1`, read with `git show`)**

- `docs/coordination/agent-reports/agent-10-alternate-contract-challenge-2026-12-05.md` (376 lines) — C1…C9, the 27-row truth table (PASS 15 / FAIL 12), recommendations 1–7.
- `docs/coordination/agent-reports/agent-10-outcome-contract-challenge.md`, `agent-10-return-2026-12-05.md`; evidence `docs/coordination/agent-evidence/agent-10/round2/` (`build_truth_table.py`, `truth-table.json`, `probe_a3_contract.py`, `probe_a3_stale_labels.py`).

**Agent 4's round-4 report (`arena/774aeba4-arion` @ `8625b6d`)**

- `docs/coordination/agent-reports/agent-04-round4-canonical-probes.md` — R4-P01 / R4-P02: "achievable" and "not permitted by current policy" for one subject are both active on the canonical SHA; the fix surface is subject-keyed persistence. This is the evidence for MEM-5a/5b.

**This round's evidence (`docs/coordination/agent-evidence/agent-03/`)**

- `contract_model.py` (implementation-independent model), `test_contract_model.py` (27 tests), `conformance_reference.py` / `conformance_reference.txt`, `decision_table.md` / `decision_table.json`.

## Method

1. **Static reading at pinned SHAs.** `git show <ref>:<path>` for every file above; line numbers in this report are for the SHA named in the same sentence. No file from another branch was copied into the tree.
2. **Attribution checks.** `git grep -n -E "['\"]ok['\"]" origin/arena/851b650e-arion -- 'arion/**'` (7 hits, none a result key) and the same grep on `origin/arena/37d122c8-arion` (`engine.py:5379` at `5c01e94`, `http.py:269`).
3. **Side-by-side probe** — `docs/coordination/agent-reports/agent-03-evidence/contract_probe.py`. It loads three implementations in one process: Agent 3's modules from this tree, PR #31's `arion/state/outcome.py` + `arion/memory/guidance.py` + its own `PlanStep` (executed from `git show` in an isolated namespace), and PR #30's `resolve_verification_policy` + policy sets (extracted with `ast`). 55 cases in six groups (A denial, B policy resolution, C verification authority, D required/optional and task verdict, E interrupted steps, F memory). Every group carries positive controls that are asserted, so a run that failed to execute the target code cannot look like a pass. Run for both PR #31 heads; exit 0 both times.
4. **Executable acceptance spec** — `docs/coordination/agent-reports/agent-03-evidence/test_proposal_outcome_contract.py` (50 tests after Addendum 2, not under `tests/`, not collected by the suite). Written against the contract API, so it fails on every current tree by design.
5. **No engine-level port was attempted.** Agent 3 is not the implementation owner; the engine-level scenarios are specified in "Test requirements" and mapped to the existing gates rather than coded against PR #30's harness.
6. **Executable contract model and conformance run (Addendum 2).** `agent-evidence/agent-03/contract_model.py` states the contract as facts → decisions with no `arion` import; `test_contract_model.py` pins it (27 tests); `conformance_reference.py` expresses the same facts against the reference implementation at `0dae803` and reports every gap. This is how the normative document's tables were produced and how Agent 10's challenge was answered.

## Findings

### F-01 — CONFIRMED: PR #30 has no capability-declared `ok=False` rule; the pinned statement misattributes it

The work order asks to "reconcile PR #30's rule that capability-declared `ok=False` overrides body-shape checks". At `3309d2c` PR #30 contains no result key `ok` anywhere in `arion/**`; `_verify` (5682–5752) evaluates only the five known policies and has no declared-failure branch, and `http.get` returns `status`/`headers`/`body` without `ok` (`http.py` 271–280). The rule exists on PR #31 (`engine.py:5379` at `5c01e94` — `5296` at `baa315b` — `declared = result.get("ok")` → `if declared is False: … return False`; `http.py:262–271`).

PR #30's actual F04 mechanism is different and complementary: **registry authority over the proposer**. `resolve_verification_policy` (registry 506–579) returns the registry's semantic default (`write_verified`, `append_verified`, `http_status_ok`) in preference to whatever the plan proposed, for read-only actions too (probe B6: proposer `non_empty` + registry `http_status_ok` → `http_status_ok/registry`; B7: mutation → `write_verified/registry`); a mutating action with no default and a missing or unknown policy is refused before execution (B4, B5: `VerificationResolutionError`); a read-only unknown policy is left in place for `_verify` to fail (B3: `nonsense_policy/explicit`).

The contract needs **both** guards, in a defined order. Agent 1's integration plan §2.4.1 describes the port as keeping "PR #30's F04 rule (capability-declared `ok is False` fails closed first)" — that sentence names PR #31's mechanism, not PR #30's. The port step must not be written as "keep PR #30's check"; it must be "keep PR #30's registry authority **and** add PR #31's declared-failure check".

### F-02 — CONFIRMED: PR #30's task completion predicate is a lifecycle rule, and its goal predicate is a different one

- Task: the sequential driver marks a task COMPLETED when **no step is PENDING** (3487–3500: "every step handled -> terminal COMPLETED (existing semantics)"), counting SKIPPED steps as handled and emitting `task.completed` with `skipped_steps`. A step failure fails the task first (3588–3603; shared 3850–3863), so the effective predicate is "no FAILED step and no PENDING step" over `StepStatus`, with no notion of required/optional and no notion of verification authority. `_complete_task_shared` (4128–4150) is the same rule.
- Goal: `progress.py` Rule 8 (424–438) requires every expected index of the latest plan to be lifecycle-`SUCCEEDED` and no latest failure; Rule 9b (448–481) turns skipped-only required work into a durable `work_skipped` blocker, which `_block_on_skipped_work` (engine 2378) writes as goal BLOCKED.

This is the split the contract must make explicit: a task row is a coordination record; achievement is a separate, evidence-derived verdict. R3-G01 (`tests/test_round3_coordination_gates.py` 120–150) asserts `task.status != COMPLETED` and no `task.completed` event for a skipped required step.

### F-03 — CONFIRMED: making the task non-COMPLETED (R3-G01) breaks PR #30's `work_skipped` path (R3-G04) unless the evaluator's ordering changes

After the port, a task whose required step was skipped is FAILED, not COMPLETED. In PR #30's evaluator `latest_failed` (418–422) is non-empty for that task, so Rule 9 (440–446) returns `replan` and Rule 9b — guarded by `skipped_only and not latest_failed` — is unreachable. The goal stays ACTIVE and every later `run_goal` mints another failed task and episode, which is exactly the livelock R3-G04 forbids (gate 253–286: durable non-success state and no further task). Agent 6's report (F8) records the same seam from the other side: PR #31 `5c01e94` uses two new blockers (`authorization_denied`, `required_work_not_executed`) instead of `work_skipped`.

The smallest translation is in "GOAL" below: keep PR #30's blocker vocabulary, compute skipped-only and executed-failure from **canonical outcomes** rather than from the task's FAILED status, and evaluate the skipped rule before the replan rule.

### F-04 — CONFIRMED on `baa315b` / NOT REPRODUCED on `5c01e94`: PR #31's denial inference from error text

At `baa315b`, `is_denial` matched seven substrings of `step.error` (`outcome.py` 46–54). Probe A1: a FAILED step whose error is `remote service: operation not permitted by upstream provider`, with no denial event, is `denied` on `baa315b` and `failed` on the reference. A2: a FAILED step with a real `permission.denied` event and no error text is `failed` on `baa315b` and `denied` on the reference — the heuristic misses true denials as well as inventing them.

A3 is the cross-tree hazard: PR #30's own policy refusal text ends with "(ADR-060 D5, **fail closed**)" (`VerificationResolutionError`, registry 575–579; written to `step.error` at engine 5638), and `fail closed` is one of `baa315b`'s markers — so on a tree carrying both, a mutation refused for having no usable policy would be classified DENIED and could mint a permission belief. At `5c01e94` Agent 6 deleted the heuristic and replaced it with step-correlated `denial_evidence(events, step_index=…)` over `permission.denied`, `approval.denied`, `goal.approval.denied`; A1/A2/A3 then agree with the reference. The contract adopts the event rule; the text rule is REJECTED in all forms.

### F-05 — CONFIRMED on both PR #31 heads: `required` is read fail-open for non-boolean legacy rows

PR #31 reads `required=bool(d.get("required", True))` (`models.py:178` at `5c01e94`, `:179` at `baa315b`). Probe D1: a row with `required: null` or `required: 0` is **optional** on PR #31 and **required** on the reference; `absent` and `"false"` are required on both. An optional required step cannot block completion, so a skipped or failed step stops preventing a false success. `5c01e94` did not change `models.py`. The reference's reader (`required if isinstance(required, bool) else True`) is the contract.

### F-06 — CONFIRMED: neither tree implements "interrupted step → in-doubt" as an evidence rule

Probe E1: a step left durably RUNNING by a crash, with no ledger entry, is `not_run` on both the reference and PR #31. E2: after PR #31's recovery terminalized it (`step.recovered`, `decision=in_doubt`) with the error text cleared, both trees say `failed`. E3: with only PR #31's error text and no event, PR #31 says `in_doubt` and the reference says `failed`. So PR #31 gets the right answer from prose, the reference gets the wrong answer from the absence of a rule, and neither is evidence-based. Agent 1's canon rule 4 requires IN_DOUBT for an interrupted step whose spec does not explicitly declare replay-safe semantics.

### F-07 — CONFIRMED: Agent 3's reference contradicts its own terminal sites on open recovery obligations

The reference's derivation path treats `mutation.requires_recovery` and `mutation.in_doubt` as *settling* ledger kinds (`outcomes.py` 61–66), so `step_mutation_unsettled` is False for PR #30's real sequence `mutation.attempted → mutation.failed → mutation.requires_recovery` and the step derives FAILED (probe E4b). The reference's own engine writes `step.outcome = IN_DOUBT` for exactly that situation (engine 5144–5150 `uncertain_mutation`, 5061–5067 unexpected capability error, 5021–5023 lock ownership lost). The persisted outcome hides the inconsistency on live rows and exposes it on legacy rows. PR #31's text rule returns `in_doubt` (E4b) — right answer, wrong authority.

### F-08 — CONFIRMED: the reference has no capability-declared failure rule outside `http.get`

`upstream_error` (`outcomes.py` 101) is keyed on `step.capability == "http.get"` and on `result["status"]`. Probe C6: a SUCCEEDED row with `result = {"ok": False, "status": 500, …}` under `non_empty` is `failed` for `http.get` and `succeeded` for any other capability. PR #31's classifier has no `ok` rule at all (its engine does, at 5379 on `5c01e94`). The contract needs one generic rule (`ok`) plus the HTTP status guard only as a legacy-row fallback.

### F-09 — CONFIRMED: a step refused before execution is classified FAILED and can become a negative capability claim

Probe E5: a FAILED step with no `capability.executed` / `mutation.attempted` event derives `failed`, although nothing ran. Probe F10: a legacy-shaped episode whose only failure is PR #30's pre-execution refusal text, category `execution`, produces an `avoid` guidance on both trees and `allow_negative_observation = True` on the reference. F11: once the canonical outcome is `not_run` and the category is `not_executed`, both trees emit no guidance — but the reference's `classify_guidance` still answers `allow_negative_observation = True`, so a caller that trusts the promotion API rather than the guidance builder would publish a negative claim about a capability that never executed. This is the same shape as R3-G02 ("a step that never ran yields no claim about its capability") applied to a path the gate does not cover.

### F-10 — CONFIRMED: the reference's legacy-episode rule is looser than PR #31's and trusts the stored label

Probe F3: a legacy `completed` episode whose plan rows all say `succeeded` but whose `verification` block has no `passed` list is ACHIEVED on the reference and not positive on PR #31. F4: a contradictory row (`passed=[0]`, `failed=[0]`, status `succeeded`) is ACHIEVED on the reference, because `episode_achievement` consults `episode.failures` but not `verification["failed"]`. Proposal test `test_mem_3_stored_label_cannot_override_recorded_outcomes`: a canonical episode with `achievement="achieved"` and `step_outcomes=["0:unverifiable"]` is ACHIEVED, because the stored verdict is returned before re-derivation. Canon rule 9 requires promotion to re-derive from the episode's own recorded plan.

### F-11 — CONFIRMED: PR #31's standalone legacy predicate trusts canonical labels

`has_positive_success_evidence` (`guidance.py` 187–219) returns `True` immediately when `verification` contains `outcome` or `skipped_required`. Probe F6: a canonical episode in Agent 3's shape (no such keys) whose steps are all lifecycle-`succeeded` but whose canonical outcome is `unverifiable` is revalidated as **positive** by the legacy branch. F7: a PR #31-shaped episode with `verification.outcome="succeeded"` and `skipped_required=[1]` is positive by the predicate and only refused later by `build_guidance_for_episode`. A predicate that is not the authority is a laundering path; the contract makes the re-derived verdict the single authority.

### F-12 — CONFIRMED: supersession of an earlier avoid exists only on PR #31; the belief-level screen is not recency-aware

Probe F8: older failed + newer verified success for the same subject yields `['avoid', 'prefer']` on the reference and `['prefer']` on PR #31 (`_reconcile_guidance_subjects`, `guidance.py` 387–422: newest `episode.created_at` wins, tie → `prefer`, superseded entries dropped from the active list only). F9 (positive control): older success + newer failure yields `['avoid']` on PR #31. At belief level, the reference's `_promotable_beliefs` (engine 5589–5629) screens out any positive belief whose subject has an active correction containing the phrase "failed in the latest attempt", regardless of which episode is newer — the defect pinned by R3-L07 (`tests/test_round3_learning_path_gates.py` 307–339).

### F-13 — CONFIRMED (code) / INCONCLUSIVE (test impact): `trusted_verification` as implemented is stricter than PR #30's authority model

The reference requires, for a mutation, that the policy appear in `ActionSpec.trusted_verification` (`classify_verification` 126–138). Probe C1: a mutation verified by a **registry-declared** `non_empty` default is `unverifiable` on the reference and `succeeded` on PR #31. PR #30's D4 principle is "the registry OUTRANKS the proposer for mutations" (`tests/test_verification_authority.py:75`), and three PR #30 tests declare a mutating probe capability whose registry default is shape-only `non_empty` and assert a completed task or goal in the same test: `tests/test_goal_run_lease.py:43` (asserts `GoalStatus.COMPLETED` at 184 and `tasks[0].status.value == "completed"` at 188), `tests/test_f10_crash_recovery_verification.py:97` (`test_w0_crash_before_the_journal_row_replays_exactly_once`, asserts `completed` at 493), `tests/test_mutation_crash_integrity.py:127` (`test_retry_safe_mutation_replays_after_crash`, asserts `completed` at 425). Under the reference rule those steps become UNVERIFIABLE, the tasks FAILED and the assertions fail. (`tests/test_round21_outcome_truth.py:428` and `:506` also declare `non_empty` defaults, but they are a denial probe and a read-only raising probe and are unaffected.) At least these three tests are predicted to flip; the total across the tree is unmeasured.

The principled and compatible rule is **author-declared, not plan-proposed**: the registry default (authority `registry`) is the author's declaration and is authoritative; a plan-proposed policy (authority `explicit`) for a mutation is authoritative only if the author listed it in `trusted_verification`. Probe C2/C3 show the reference already refuses the plan-proposed case; C4 shows the opt-in works. See V-AUTH-3.

### F-14 — CONFIRMED: the two contract event kinds are registered on no common tree

`task.outcome` exists only on Agent 3's tree; `step.recovered` only on PR #31 (`events.py:79` at `5c01e94`); neither is on PR #30 or main. `goal.work_skipped` exists on PR #30 and not on PR #31. Test proposal `test_evt_1` pins both.

### F-15 — CONFIRMED: permissive `ActionSpec` defaults make "explicitly replay-safe" unreachable on every tree

`ActionSpec` defaults are `side_effects="read_only"`, `idempotent=True`, `retry_safe=True` on main (registry 118–121), PR #30 (130–133), PR #31 (118–121) and the reference. PR #31's `_recover_interrupted_steps` (engine 463–467 at `5c01e94`) re-dispatches on `retry_safe ∧ idempotent ∧ side_effects ∈ {none, read_only}` and therefore treats an author who declared nothing as if they had declared the action replay-safe — the defect R3-G06 pins (`tests/test_round3_coordination_gates.py` 428–478: an undeclared, non-idempotent effect applied twice after a crash). PR #30's durable records are keyed on `mutating and not spec.retry_safe` (journal condition at 5404; nothing for a read-only-declared action), so the G06 shape leaves no durable trace at all on PR #30. The reference never re-dispatches a non-PENDING step, which is why it holds G06 — but by accident of the scheduler, not by a declaration rule.

### F-16 — DESIGN PROPOSAL: optional in-doubt work does not change the task verdict but does fence the goal

PR #31's `task_outcome` (`5c01e94` lines 215–217) returns IN_DOUBT if *any* step, required or optional, is in doubt ("the WORLD uncertain, not just the plan"), but it reads only `step.error` text, so an optional unsettled mutation with no in-doubt wording is invisible to it. The reference and canon rule 5 let an optional step be anything. Probe D8: required SUCCEEDED + optional mutation attempted and unsettled (crash) → reference `achieved`, with `unsettled_mutations` fencing the optional step (fenced=1); PR #31 column `n/a (no ledger input)`. Proposal: keep the verdict over required work, report `optional_in_doubt`, keep the engine fence and the open recovery obligation, and let the recovery obligation block **goal** completion (GOAL-1). This keeps the world-uncertainty concern without letting an optional step decide the task verdict.

### F-17 — DESIGN PROPOSAL: an expired approval is not a denial

`goal.approval.expired` / `approval.expired` are emitted by PR #31 (engine 2727) and are not in its `AUTHORITATIVE_DENIAL_KINDS`. A permission claim requires an actual refusal decision; an approval that timed out is "never authorized", so the step is NOT_RUN, the task is non-success, and the goal may replan (a new approval request can succeed). Recorded so the port does not silently widen DENIED.

### F-18 — INCONCLUSIVE: how many PR #30 regression tests change under the ported contract

Agent 1's plan predicts 12 of 13 gates holding after the port and lists PR #30's 367-test regression set as the acceptance suite. Agent 3 cannot measure the ported tree. The static risks are: (a) F-13's author-declared rule, if implemented as the reference's `trusted_verification` rule instead; (b) the new `not_run` classification for pre-execution refusals (F-09), which changes failure categories in episodes and can change derived beliefs in tests that assert on them; (c) `TaskStatus.COMPLETED` becoming an achievement claim (F-02), which changes any test that asserts COMPLETED for a task with a skipped, unverifiable or in-doubt required step. Each is a deliberate semantic change, not a regression, but each needs a measured before/after on the ported head.

## Normative contract

Rule ids are referenced by the test proposal and the port map.

### 1. Vocabulary

`StepOutcome ∈ {SUCCEEDED, FAILED, SKIPPED, NOT_RUN, DENIED, UNVERIFIABLE, IN_DOUBT}`; `Achievement ∈ {ACHIEVED, PARTIAL, NOT_ACHIEVED, UNVERIFIED, IN_DOUBT}`. `StepStatus` and `TaskStatus` stay lifecycle/coordination labels. There is exactly one classifier module (`arion/state/outcomes.py`); no second module may define these enums.

### 2. V-AUTH — when a step is SUCCEEDED

All of the following hold:

1. **V-AUTH-1 — Known policy.** `policy ∈ {non_empty, schema_keys, write_verified, append_verified, http_status_ok}`. Unknown → cannot be SUCCEEDED (see POL).
2. **V-AUTH-2 — No declared failure.** `result` has no `ok` key, or `ok is True`. `ok is False` → **FAILED** before any shape check, for every capability. Any other `ok` value (`None`, `0`, `""`, `"false"`, …) is malformed evidence → **UNVERIFIABLE**. **V-AUTH-2b (legacy HTTP guard):** an `http.get` row whose result has an integer status outside 200–299 and no `ok` key → **FAILED**.
3. **V-AUTH-3 — Author-declared for mutations.** If `is_mutating(spec)`, the policy is listed in `ActionSpec.trusted_verification` **or** is the policy of `ActionSpec.default_verification` (the registry's own declaration; `resolve_verification_policy` reports the same fact as `authority == "registry"`). A plan-proposed policy for a mutation the author never declared → **UNVERIFIABLE**. Read-only actions are not subject to this clause. Check the spec directly: PR #30 appends its `verification_normalized` provenance entry only when the applied policy differs from the requested one (engine 5661–5672), so "same as the registry default" leaves no entry to read.
4. **V-AUTH-4 — Authoritative resolution.** The policy's authority is `explicit` or `registry`. `historical_default` (the engine's fallback for a plan that carried no verification) → **UNVERIFIABLE**.
5. **V-AUTH-5 — Executed on the current attempt; a persisted outcome is read first.** `SUCCEEDED` is written only after `capability.execute` returned and verification ran on this attempt's result (PR #30 engine 5549). The last attempt decides; earlier attempts remain in the ledger. A persisted `step.outcome` written by the engine is read first and is not re-derived (proposal test `v_auth_5_persisted_outcome_wins_over_rederivation`).

Evaluation order for a row with no persisted outcome: V-AUTH-2 → V-AUTH-2b → V-AUTH-1 → V-AUTH-4 → V-AUTH-3. The rule ids match the `v_auth_*` ids of the acceptance spec.

### 3. S-OUT — step outcome decision procedure (derivation path)

```
PENDING                                             -> NOT_RUN
RUNNING (only at a terminal boundary / after crash)
    spec explicitly replay-safe (DISPATCH-2)        -> NOT_RUN  (re-dispatchable)
    otherwise                                       -> IN_DOUBT
SKIPPED                                             -> SKIPPED
SUCCEEDED                                           -> V-AUTH  (SUCCEEDED | UNVERIFIABLE | FAILED)
FAILED
    denial event correlated to this step (DENY-1)   -> DENIED
    last mutation ledger entry for this step is
      mutation.attempted | mutation.requires_recovery
      | mutation.in_doubt                          -> IN_DOUBT
    step.recovered with detail.decision == in_doubt -> IN_DOUBT
    no execution evidence for this step
      (capability.executed, observation.recorded,
       mutation.*, verification.passed/failed,
       attempts > 0, result is not None)           -> NOT_RUN
    otherwise                                       -> FAILED
```

A caller that cannot supply the ledger gets status-only classification; it may never be used by the memory layer, and its verdict detail must say `evidence: "status_only"`.

### 4. R-REQ — required / optional and legacy rows

- `PlanStep.required: bool = True`; `PlanStep.outcome: str | None = None`.
- **Write** `required` only when it is `False` (PR #31 `models.py` 150–151) so existing required-step snapshots stay byte-identical; **read** with `required = d.get("required", True); required if isinstance(required, bool) else True` (never `bool(...)`). Absent, `null`, `0`, `"false"` are all REQUIRED.
- An external planner's `optional=True` is honoured at the boundary and canonicalized to `required=False` on ingest.
- `PlanStep.outcome` is dropped on read when it is not a known label; it is then derived.
- The goal's plan record must carry `required` per step (`plan_summary` rows come from `step.to_dict()`); absent means required.
- `step_is_required` is the single accessor; nothing else reads `.required`.

### 5. DENY — denial authority

- **DENY-1** DENIED only from an audit event of kind `permission.denied`, `approval.denied`, or `goal.approval.denied` correlated to that step (`event.step_id == "step_<i>"` or `detail["step_index"] == i`).
- **DENY-2** Error text is never evidence, in either direction: an upstream error containing "not permitted" is FAILED; a real denial with no error text is DENIED.
- **DENY-3** A denial for step *i* never classifies step *j*.
- **DENY-4** Expired approvals (`approval.expired`, `goal.approval.expired`) are NOT_RUN/FAILED, never DENIED (F-17).
- **DENY-5** The episode label is `denied` only when the task verdict's blocking reason is a denial; a denial recorded on a step that is not why the task failed does not relabel the episode (PR #31 `5c01e94` `episode_outcome_for`).

### 6. POL — unknown verification policy

| Situation | Live engine | Persisted row |
| --- | --- | --- |
| read-only, unknown policy | resolver leaves it; `_verify` else-branch → FAILED after execution | SUCCEEDED row with unknown policy → UNVERIFIABLE |
| mutating, unknown policy, no registry default | refused before execution (`verification.refused`); outcome **NOT_RUN**; failure category `not_executed` | — |
| mutating, no policy, no registry default | same | — |
| plan carried no verification, read-only | `historical_default` → executes, outcome UNVERIFIABLE | UNVERIFIABLE |

### 7. DISPATCH / IN-DOUBT — interrupted steps

- **DISPATCH-1 (durable dispatch record).** Before `capability.execute`, persist the task row with `step.status = RUNNING` for every action that is not explicitly replay-safe. If the save fails, do not execute. Mechanism: PR #31 engine 5122–5130 at `5c01e94`, with the predicate below in place of `not spec.retry_safe`.
- **DISPATCH-2 (explicit declaration).** `explicitly_replay_safe(spec) = declared ∧ retry_safe ∧ idempotent ∧ side_effects ∈ {none, read_only}`. `declared` is a new `ActionSpec` flag set only when the author passed all three; implement with sentinel defaults so the normalized values every existing reader sees do not change (see pseudo-diff). Undeclared is unknown, and unknown is fenced.
- **RECOVER-1.** On resume, `_recover_interrupted_steps` (PR #31 engine 427–520) resolves every durably RUNNING step: explicitly replay-safe → PENDING, attempt refunded, `step.recovered(decision=retry)`; anything else, including an unknown capability → FAILED, `step.recovered(decision=in_doubt)`, recovery record. The recovery pass executes nothing and never advances a task to success.
- **IN-DOUBT-1** RUNNING at a terminal boundary, not explicitly replay-safe → IN_DOUBT.
- **IN-DOUBT-2** RUNNING, explicitly replay-safe → NOT_RUN until it runs again.
- **IN-DOUBT-3** The re-dispatch fence reads the **union** of: open mutation-intent journal rows (PR #30 engine 929), ledger `mutation.attempted` with no settlement, `mutation.requires_recovery`, `mutation.in_doubt`, `step.recovered(in_doubt)`.
- **IN-DOUBT-4** An in-doubt step yields no memory claim of either polarity (MEM-3).

### 8. TASK — task verdict and task terminal states

- **TASK-1** A plan with no required step is NOT_ACHIEVED ("nothing was required" is not evidence of accomplishment).
- **TASK-2** `Achievement` is computed over REQUIRED steps only: ACHIEVED iff every required step is SUCCEEDED.
- **TASK-3** A skipped, failed, denied, unverified, not-run or in-doubt REQUIRED step is never ACHIEVED, whatever the optional steps did.
- **TASK-4** Precedence when not achieved: any required IN_DOUBT → IN_DOUBT; else any required UNVERIFIABLE → UNVERIFIED; else any **required** step SUCCEEDED → PARTIAL; else NOT_ACHIEVED. An optional success never lifts NOT_ACHIEVED to PARTIAL (the reference computes this over `outcomes.values()`; see I-12).
- **TASK-5** Optional steps never change the verdict; they are listed in `optional_not_done`. An optional IN_DOUBT step is additionally listed in `optional_in_doubt` and keeps its fence and recovery obligation (F-16).
- **TASK-6** Exactly one `task.outcome` event per task carries `CompletionVerdict.to_detail()` (`achievement`, `achieved`, `reason`, `required_steps`, `outcomes`, `blocking_steps`, `optional_not_done`, `optional_in_doubt`); `task.completed` / `task.failed` carry the same detail. Gates assert the semantics of the detail, never its wording.
- **TASK-7** One predicate site: `evaluate_completion(task, events, registry)` called from `_finalize_task`; every completion path routes through it (PR #30: 3487–3500, 4128–4150), and every failure path persists `step.outcome` for every step before `_record_memory`.
- **TASK-8** `TaskStatus.COMPLETED` ⟺ ACHIEVED. Every other terminal verdict is `TaskStatus.FAILED` with `task.error = "task not achieved: <reason>"`.

### 9. GOAL — goal terminal states

- **GOAL-1 (completion).** A goal is COMPLETED only when every required expected index of the latest plan version has canonical outcome SUCCEEDED in the authoritative task set, no required step has an executed failure, and no recovery obligation is open.
- **GOAL-2 (skipped required work).** If any required index has outcome SKIPPED and never SUCCEEDED, `next_action = skipped_work` and the goal becomes durably BLOCKED with PR #30's `work_skipped` blocker — **regardless of the task row being FAILED**. This requires moving PR #30's Rule 9b above Rule 9 and computing its guard from outcomes: `skipped_only and not latest_executed_failure`.
- **GOAL-3 (replan).** Replan is permitted only when an executed-and-unsuccessful required step exists (FAILED or UNVERIFIABLE) and no required step is skipped-only and nothing is in doubt.
- **GOAL-4 (authorization-denied required work).** A required step refused by an authorization decision puts the goal into a durable BLOCKED state with an `authorization_denied` blocker (PR #31 `5c01e94` `_block_on_refused_required_work`): replanning cannot conjure authorization. Keep `work_skipped` and `authorization_denied` as distinct blocker keys; do not merge them (Agent 6's F8 asks Agent 1 to choose — this is Agent 3's recommendation).
- **GOAL-5 (in doubt).** No replan while a recovery obligation is open (PR #30 `_block_on_open_recovery`).
- **GOAL-6 (no livelock).** A later `run_goal` on a durably blocked goal creates no task (R3-G04).
- **GOAL-7** Expired approvals are not blockers; replan is allowed.
- **GOAL-8** The evaluator reads persisted `step.outcome` only, through the legacy accessor (status SUCCEEDED → SUCCEEDED; otherwise by status). It never calls the registry or the ledger.

### 10. MEM — memory promotion

- **MEM-1 (re-derive).** `episode_achievement(episode)` recomputes the TASK verdict from the episode's own record: `plan_summary[].required` plus per-step outcomes from `step_outcomes` / `verification.outcomes`. A stored `achievement` label may only make the result more conservative; it can never produce ACHIEVED when re-derivation does not. A disagreement is recorded as `legacy_revalidation` evidence on the decision.
- **MEM-2 (legacy rows).** A row without canonical keys is positive evidence only if ALL hold: plan non-empty; every required row's status is `succeeded`; `verification.passed` is non-empty and contains every required index; `verification.failed`, `verification.unverifiable`, `episode.failures` and `authorization.denials` are all empty; no unknown status string. Otherwise UNVERIFIED (never ACHIEVED).
- **MEM-3 (no execution evidence, no claim).** Guidance `avoid`, negative beliefs and permission beliefs require a step whose canonical outcome is FAILED (executed, did not achieve) or a denial decision. SKIPPED, NOT_RUN, UNVERIFIABLE and IN_DOUBT produce none. The engine records `category="not_executed"` for such failures; `classify_guidance.allow_negative_observation` is False when every recorded failure is `not_executed` or in-doubt.
- **MEM-4 (permission).** A "not permitted" belief requires a denial decision (DENY-1). An approval that was requested, an execution failure, an unreachable target, a skip or an in-doubt mutation is an execution fact.
- **MEM-5 (supersession without erasure).** At most one ACTIVE guidance claim per subject `capability/action|resource`; the newest `episode.created_at` wins, tie → verified `prefer`; the superseded entry leaves the active list only, and the episode, its reflection and its outcome stay (PR #31 `guidance.py` 387–422). At belief level a correction screens a positive belief only while the correction's newest source episode is at least as recent as the positive belief's newest source episode; `_promotable_beliefs` must compare timestamps instead of matching the phrase "failed in the latest attempt" (fixes R3-L07).
- **MEM-6 (positive).** Positive guidance and achievability beliefs require an ACHIEVED episode.
- **MEM-7 (provenance).** Every promoted belief records `outcomes`, `achievements`, `verification_status`, `denial_episode_ids`; existing provenance keys are extended, never rewritten.

### 11. EVT — audit events

`task.outcome` and `step.recovered` are added to the closed `EVENT_KINDS` tuple before anything emits them. `goal.work_skipped` (PR #30) and `goal.blocked` (PR #31) both stay.

## File / function port map

| Target (on PR #30's base) | Take from | What | Notes |
| --- | --- | --- | --- |
| `arion/state/models.py` | Agent 3 `0dae803` | `StepOutcome`, `Achievement`, `STEP_OUTCOMES`; `PlanStep.required`, `PlanStep.outcome` | write `required` only when False (R-REQ); read fail-closed |
| `arion/state/outcomes.py` | Agent 3 `0dae803` + this report | whole module with the nine translations I-1…I-8 and I-12 | do **not** port `arion/state/outcome.py` |
| `arion/capabilities/registry.py` | Agent 3 + this report | `ActionSpec.trusted_verification`; `declared` flag (DISPATCH-2) | keep PR #30's `resolve_verification_policy`, `KNOWN/SEMANTIC` sets, `is_mutating` unchanged |
| `arion/orchestration/engine.py` `_verify` 5682 | PR #31 5379–5390 | `ok` declared-failure check **before** the policy dispatch | `ok is False` → FAILED; other non-`True` → UNVERIFIABLE |
| `engine.py` `_execute_step` / `_execute_with_retries` | Agent 3 5022–5183 + PR #31 5122–5130 | persist `step.outcome` at every terminal site; durable dispatch record | outcome written before `_record_memory` |
| `engine.py` completion 3487–3500, shared 4128–4150 | Agent 3 `_finalize_task` 3652 | single `evaluate_completion` site; COMPLETED ⟺ ACHIEVED | emits `task.outcome` |
| `engine.py` failure paths 3588–3603, 3850–3863 | Agent 3 | persist outcomes + `task.outcome` | verdict still computed once |
| `engine.py` `_fence_task_on_in_doubt_mutation` 929 | Agent 3 `_fence_in_doubt_mutations` 3702 | union fence (IN-DOUBT-3) | keep PR #30's journal as one input |
| `engine.py` resume | PR #31 `_recover_interrupted_steps` 427–520 | as-is, with DISPATCH-2 in place of permissive defaults | add `step.recovered` to `EVENT_KINDS` |
| `engine.py` `_record_memory` 5923 / `_derive_beliefs` 6131 | Agent 3 | route episode build and belief derivation through `promotion.py` | keep PR #30's idempotent episode/reflection claims |
| `engine.py` `_promotable_beliefs` (new) | Agent 3 5589 + MEM-5 | recency-aware contradiction screen | fixes R3-L07 |
| `arion/cognition/progress.py` | PR #30 + GOAL-2/3 | Rule 8/9/9b over canonical outcomes; 9b before 9 | keeps `work_skipped` vocabulary |
| `arion/memory/lifecycle.py` | Agent 3 + PR #31 160–205 | canonical `verification` keys, `achievement`, `step_outcomes`, `not_executed` category | `episode.outcome` label never outranks the verdict |
| `arion/memory/promotion.py` | Agent 3 + MEM-1…7 | whole module with I-9 | single promotion authority |
| `arion/memory/guidance.py` | PR #31 387–422 + Agent 3 181–199 | `_reconcile_guidance_subjects`; `_is_execution_failure` reads canonical outcome and `not_executed` | do not port PR #31's `has_positive_success_evidence` as an authority |
| `arion/observability/events.py` | — | add `task.outcome`, `step.recovered` | one line each |

## Minimal pseudo-diff

```diff
--- a/arion/state/outcomes.py        (Agent 3 reference, 0dae803)
+++ b/arion/state/outcomes.py        (ported)
@@ constants
-_MUTATION_SETTLED_KINDS = {"mutation.succeeded", "mutation.failed",
-                            "mutation.requires_recovery", "mutation.in_doubt"}
+_MUTATION_SETTLED_KINDS   = {"mutation.succeeded", "mutation.failed"}
+_MUTATION_UNCERTAIN_KINDS = {"mutation.requires_recovery", "mutation.in_doubt"}
+_RECOVERED_KIND = "step.recovered"
@@ new
+def declared_failure(step) -> StepOutcome | None:
+    """V-AUTH-2. `ok is False` -> FAILED; any other non-True `ok` -> UNVERIFIABLE."""
+    result = step.result or {}
+    if "ok" not in result:
+        return None
+    if result["ok"] is False:
+        return StepOutcome.FAILED
+    return None if result["ok"] is True else StepOutcome.UNVERIFIABLE
+
+def explicitly_replay_safe(spec) -> bool:          # DISPATCH-2
+    return bool(getattr(spec, "execution_semantics_declared", False)
+                and spec.retry_safe and spec.idempotent
+                and spec.side_effects in ("none", "read_only"))
+
+_EXECUTION_EVIDENCE_KINDS = frozenset({
+    "capability.executed", "observation.recorded",
+    "mutation.attempted", "mutation.succeeded", "mutation.failed",
+    "mutation.requires_recovery", "mutation.in_doubt",
+    "verification.passed", "verification.failed"})
+
+def step_executed(events, index, step) -> bool:     # S-OUT
+    if step.attempts > 0 or step.result is not None:   # durable evidence of a dispatch
+        return True
+    wanted = _step_id(index)
+    return any(_kind(e) in _EXECUTION_EVIDENCE_KINDS
+               and getattr(e, "step_id", None) == wanted for e in events or ())
+
+def registry_default_policy(spec) -> str | None:    # V-AUTH-3
+    dv = getattr(spec, "default_verification", None)
+    return dv.get("policy") if isinstance(dv, dict) else None
+
+def step_recovered_in_doubt(events, index) -> bool:
+    return any(_kind(e) == _RECOVERED_KIND
+               and getattr(e, "step_id", None) == _step_id(index)
+               and _detail(e).get("decision") == "in_doubt" for e in events or ())
+
+def resolution_authority(step) -> str:              # V-AUTH-4, I-7
+    for g in reversed(getattr(step, "guidance", None) or ()):
+        if isinstance(g, dict) and g.get("kind") == "verification_normalized":
+            return str(g.get("authority") or "explicit")
+    return "historical_default" if getattr(step, "verification_absent", False) else "explicit"
@@ step_outcome
-    if status in (PENDING, RUNNING):
-        return NOT_RUN
+    if status == PENDING:
+        return NOT_RUN
+    if status == RUNNING:
+        return NOT_RUN if explicitly_replay_safe(spec) else IN_DOUBT
@@ SUCCEEDED branch
-        if step_mutation_unsettled(events, step.index): return IN_DOUBT
-        if upstream_error(step):                      return FAILED
-        return classify_verification(policy, True, mutating=mutating,
-                                     authority="explicit", trusted=trusted)
+        if step_mutation_unsettled(events, step.index): return IN_DOUBT
+        declared = declared_failure(step)
+        if declared is not None:                      return declared
+        if upstream_error(step):                      return FAILED   # legacy http guard
+        author_declared = policy in trusted or policy == registry_default_policy(spec)
+        if mutating and not author_declared:           return UNVERIFIABLE   # V-AUTH-3
+        return classify_verification(policy, True, mutating=mutating,
+                                     authority=resolution_authority(step), trusted=trusted)
@@ FAILED branch
     if step_was_denied(events, step.index):           return DENIED
     if step_mutation_unsettled(events, step.index):   return IN_DOUBT
+    if step_recovered_in_doubt(events, step.index):   return IN_DOUBT
+    if events is not None and not step_executed(events, step.index, step): return NOT_RUN
     return FAILED
@@ classify_verification  (unchanged: it keeps the `trusted` + `authority` checks;
@@  the author-declared rule V-AUTH-3 is applied in `step_outcome` above)
@@ step_mutation_unsettled
-    return last == "mutation.attempted"
+    return last == "mutation.attempted" or last in _MUTATION_UNCERTAIN_KINDS
@@ evaluate_completion  (TASK-4, I-12)
-    elif any(o is StepOutcome.SUCCEEDED for o in outcomes.values()):
+    elif any(o is StepOutcome.SUCCEEDED for o in required_outcomes):

--- a/arion/state/models.py
@@ PlanStep.to_dict   (R-REQ)
         d = {
             ...
-            "required": bool(self.required),
         }
+        if self.required is False:      # only when OPTIONAL: required-step snapshots stay byte-identical
+            d["required"] = False
@@ PlanStep.from_dict   (already fail closed at 242-243; never bool())

--- a/arion/capabilities/registry.py
+_UNDECLARED = object()
 class ActionSpec:
-    side_effects: str = "read_only"
-    idempotent: bool = True
-    retry_safe: bool = True
+    side_effects: str | object = _UNDECLARED
+    idempotent: bool | object = _UNDECLARED
+    retry_safe: bool | object = _UNDECLARED
+    trusted_verification: tuple[str, ...] = ()
+    def __post_init__(self):
+        self.execution_semantics_declared = not (
+            self.side_effects is _UNDECLARED or self.idempotent is _UNDECLARED
+            or self.retry_safe is _UNDECLARED)
+        # normalize to today's values so every existing reader is unchanged
+        self.side_effects = "read_only" if self.side_effects is _UNDECLARED else self.side_effects
+        self.idempotent   = True if self.idempotent is _UNDECLARED else self.idempotent
+        self.retry_safe   = True if self.retry_safe is _UNDECLARED else self.retry_safe

--- a/arion/orchestration/engine.py
@@ _verify (before the policy dispatch)   # PR #30 5682 / PR #31 5379
+        declared = result.get("ok", True)
+        if declared is False:                       # V-AUTH-2: contradicted
+            self._emit("verification.failed", ..., detail={"reason": "capability reported failure"})
+            return False
+        if declared is not True:                    # V-AUTH-2: malformed self-report
+            step.outcome = StepOutcome.UNVERIFIABLE.value
+            self._emit("verification.failed", ..., detail={"reason": "malformed capability self-report"})
+            return False      # the terminal site must not overwrite the pre-set outcome
@@ completion sites 3487-3500 and 4128-4150
-        task.status = TaskStatus.COMPLETED; ...; self._emit("task.completed", ...)
+        self._finalize_task(task, goal_run_claim=goal_run_claim)   # TASK-7/TASK-8
@@ _execute_with_retries (before capability.execute)   # PR #30 5403-5413 / PR #31 5122-5130
         step.status = StepStatus.RUNNING
-        if mutating and not spec.retry_safe:
+        if mutating and not explicitly_replay_safe(spec):
             self._persist_mutation_intent(task, step, spec)     # keep PR #30's journal
+        if not explicitly_replay_safe(spec):
+            self.storage.save_task(task)                         # DISPATCH-1; do not execute if this raises
@@ resume
+        if self._recover_interrupted_steps(task):  # RECOVER-1, PR #31 427-520
+            return ...

--- a/arion/cognition/progress.py
-        if complete_indices and not latest_failed:
+        if required_complete and not latest_executed_failure:
             return ProgressResult(..., next_action="complete")
-        if latest_failed:  -> replan
-        if skipped_only and not latest_failed: -> skipped_work
+        if skipped_only and not latest_executed_failure:      # GOAL-2: before replan
+            return ProgressResult(..., next_action="skipped_work")
+        if latest_executed_failure:                            # GOAL-3
+            return ProgressResult(..., next_action="replan")
+# required_complete        = every REQUIRED expected index has persisted outcome SUCCEEDED
+# latest_executed_failure  = a required step of the authoritative set with outcome FAILED or UNVERIFIABLE
+# skipped_only             = a REQUIRED expected index with outcome SKIPPED and never SUCCEEDED

--- a/arion/memory/promotion.py
@@ episode_achievement
-    stored = getattr(episode, "achievement", None)       # trusted first
-    if isinstance(stored, str): return Achievement(stored)
+    derived = _rederive_from_plan(episode)                # MEM-1
+    stored  = getattr(episode, "achievement", None)
+    if isinstance(stored, str) and Achievement(stored) is not ACHIEVED:
+        return Achievement(stored) if derived is ACHIEVED else derived   # conservative
+    return derived
@@ legacy branch (MEM-2)
+    if not _legacy_positive(episode): return Achievement.UNVERIFIED
@@ classify_guidance (MEM-3)
-        allow_negative_observation=failed or denied,
+        allow_negative_observation=(failed and _has_executed_failure(episode)) or denied,
```

## Incompatible hunks in Agent 3's implementation, and the smallest translation

| Id | Hunk (reference `0dae803`) | Why incompatible | Smallest translation |
| --- | --- | --- | --- |
| I-1 | `upstream_error` 101–111 keyed on `http.get` | no generic declared-failure rule (F-08) | add `declared_failure` (V-AUTH-2); keep `upstream_error` as the legacy-row guard only |
| I-2 | `classify_verification` 126–138 requires `trusted_verification` for every mutation | flips PR #30 tests whose mutating probes declare a shape-only registry default (F-13) | treat `policy == registry_default_policy(spec)` as the author's declaration; keep `trusted_verification` for plan-proposed policies |
| I-3 | `_MUTATION_SETTLED_KINDS` 61–66 | open recovery obligation derives FAILED (F-07) | split into settled / uncertain sets |
| I-4 | no `step.recovered` rule | PR #31's recovery evidence is invisible (F-06) | `step_recovered_in_doubt` (S-OUT) |
| I-5 | RUNNING → NOT_RUN unconditionally (196–221) | canon rule 4 (F-06) | RUNNING + not explicitly replay-safe → IN_DOUBT |
| I-6 | FAILED without execution evidence → FAILED | pre-execution refusal becomes a negative capability claim (F-09) | `step_executed(events, index, step)` check → NOT_RUN; `attempts > 0` or a stored `result` count as evidence, so real legacy failures stay FAILED |
| I-7 | authority hard-coded `"explicit"` (236–239) | PR #30 records the real authority in `step.guidance`; `historical_default` must not be authoritative | `resolution_authority(step)` reads the last `verification_normalized` entry |
| I-8 | `unsettled_mutations` 365–398 needs a registry spec and `not spec.retry_safe` | permissive defaults make the fence miss undeclared effects (F-15) | use `explicitly_replay_safe`; include RUNNING steps with a dispatch record |
| I-9 | `episode_achievement` 80–121, `classify_guidance` 186–217 | trusts stored label; legacy rule looser than MEM-2; negative observation allowed for `not_executed` (F-09, F-10) | MEM-1/2/3 above |
| I-10 | `guidance.py` `DeterministicMemoryGuidance.build` 313–338 | no supersession (F-12) | port PR #31 `_reconcile_guidance_subjects` 387–422 |
| I-11 | `engine._promotable_beliefs` 5589–5629 | phrase-based, not recency-aware (F-12) | MEM-5 |
| I-12 | `evaluate_completion` 344 (`any(o is SUCCEEDED for o in outcomes.values())`) | an optional success lifts NOT_ACHIEVED to PARTIAL, contradicting TASK-5 | use `required_outcomes` for the PARTIAL test |

## PR #31 hunk classification

| Hunk | Head | Classification |
| --- | --- | --- |
| `outcome.py` as a module (enums, `task_outcome`, `verification_status`) | both | **REJECT as implementation** — second classifier; `TaskOutcome` vocabulary has no PARTIAL and its precedence differs (D11, D12); "no required steps + all succeeded → SUCCEEDED" contradicts TASK-1 (D5) |
| `DENIAL_MARKERS` / `is_denial` | `baa315b` | **REJECT** (F-04) — deleted by Agent 6 at `5c01e94` |
| `AUTHORITATIVE_DENIAL_KINDS` / `denial_evidence` | `5c01e94` | **COMPATIBLE** — adopt as DENY-1 (adds `goal.approval.denied`, step-correlated) |
| `IN_DOUBT_MARKERS` / `is_in_doubt` | both | **REJECT as authority** — text-only (E3); keep the wording as a human-readable mirror |
| `has_verification` | both | **COMPATIBLE as a necessary condition only** — insufficient for SUCCEEDED (B1, C1–C5) |
| `step_outcome(step)` | both | **COMPETING** — no ledger, no authority, no `ok`, RUNNING → NOT_RUN (B1, C6, E1) |
| `required_steps` / `optional_steps` | both | **COMPATIBLE** with `PlanStep.required`; the model's reader is not (F-05) |
| `task_outcome` precedence | both | **INCOMPATIBLE** with TASK-4/TASK-5 (D8, D11, D12) |
| `unsatisfied_required`, `describe_unsatisfied` | both | **COMPATIBLE as thin wrappers** over `CompletionVerdict.blocking` |
| `models.py` `required` reader | both | **INCOMPATIBLE** (F-05) — use the reference reader; keep PR #31's write-only-when-False |
| durable dispatch record (engine 5122–5130 at `5c01e94`) | both | **PORT AS REQUIREMENT** with DISPATCH-2 (F-15) |
| `step.recovered` + `_recover_interrupted_steps` 427–520 | both | **PORT AS REQUIREMENT** with DISPATCH-2; event kind must be registered (F-14) |
| `_block_on_refused_required_work` | `5c01e94` | **PORT AS REQUIREMENT** for GOAL-4; keep PR #30's `work_skipped` for GOAL-2 |
| `ok is False` in `_verify` 5379 + `http.py` `ok` | both | **PORT AS REQUIREMENT** (V-AUTH-2); this is the rule the work order attributes to PR #30 (F-01) |
| `has_positive_success_evidence` | both | **REJECT as authority** (F-11); its legacy *rule* is the basis of MEM-2 |
| `_reconcile_guidance_subjects` | both | **PORT AS REQUIREMENT** (MEM-5) |
| `not_executed` failure category (lifecycle 189–205 at `5c01e94`) | both | **PORT AS REQUIREMENT** (MEM-3), widened to refusals and interruptions |
| `episode_outcome_for` denial relabelling | `5c01e94` | **COMPATIBLE** (DENY-5) |
| identity / initiative packages | both | out of scope |

## Legacy-row compatibility rules (consolidated)

1. Step rows: `required` absent / non-boolean → REQUIRED. `outcome` unknown → derived. `verification` absent → `historical_default` authority → UNVERIFIABLE.
2. Plan records: `plan_summary` rows without `required` → REQUIRED; the goal evaluator applies the same accessor.
3. Task rows: no persisted `step.outcome` → derive from status + ledger with S-OUT; the derivation never mints SUCCEEDED without V-AUTH. A legacy FAILED row with `attempts ≥ 1` or a stored `result` has execution evidence and stays FAILED; one with neither and no ledger entry becomes NOT_RUN.
4. Episodes without canonical keys → MEM-2. Episodes with canonical keys → MEM-1 re-derivation; a stored label may only be more conservative.
5. Beliefs whose source episodes cannot be resolved: positive claims are dropped; negative claims are kept (they cannot be disproved here and are informational only).
6. No migration is required: every rule above is a read-time accessor. `PlanStep.to_dict()` writes `required` only when False so existing snapshots stay byte-identical.

## Test requirements

**Unit (executable spec, 50 tests after Addendum 2, `agent-03-evidence/test_proposal_outcome_contract.py`)** — V-AUTH 1–5, EXEC 1, DENY 1–3, S-OUT 1–3, IN-DOUBT 1–3, DISPATCH-3, R-REQ 1–4, TASK 1–6, MEM 1–8, EVT 1. On Agent 3's reference: **32 pass, 18 fail** (`agent-03-evidence/test_proposal_run.txt`). The 18 failures are the acceptance list for the port. Addendum 2 changed three rows: `v_auth_3` was inverted to follow Agent 1's C-3 and now passes; `v_auth_5_label_may_only_take_away` replaces the withdrawn `v_auth_5_persisted_outcome_wins_over_rederivation`; `exec_1_success_requires_an_execution_record` and `dispatch_3_fence_does_not_depend_on_the_registry` are new. The fixtures of the remaining success-path tests predate EXEC-1…3 and must be given an execution record when the port is written (see the file's docstring).

| Failing proposal test | Rule | Translation |
| --- | --- | --- |
| `v_auth_2_capability_declared_failure_fails_closed_for_any_capability` | V-AUTH-2 | I-1 |
| `v_auth_5_label_may_only_take_away` | V-AUTH-5 (Addendum 2, D-1) | new — the reference reads the label first |
| `exec_1_success_requires_an_execution_record` | EXEC-1…3 (Addendum 2, D-2) | new — the reference assumes `passed = True` |
| `dispatch_3_fence_does_not_depend_on_the_registry` | DISPATCH-3 (Addendum 2, D-7) | new — the reference skips a step with no `ActionSpec` |
| `v_auth_4_historical_default_authority_is_not_authoritative` | V-AUTH-4 | I-7 |
| `s_out_1_refused_before_execution_is_not_run` | S-OUT | I-6 |
| `s_out_2_open_recovery_obligation_is_in_doubt` | S-OUT | I-3 |
| `s_out_3_step_recovered_in_doubt_event_is_in_doubt` | S-OUT | I-4 |
| `in_doubt_1_running_after_crash_undeclared_is_in_doubt` | IN-DOUBT-1 | I-5 |
| `in_doubt_2_running_after_crash_explicit_replay_safe_is_not_run` | IN-DOUBT-2 | I-5 (DISPATCH-2) |
| `task_4_optional_success_does_not_create_partial` | TASK-4 | I-12 |
| `mem_1_legacy_row_without_passed_list_is_not_positive` | MEM-2 | I-9 |
| `mem_2_legacy_row_with_contradictory_failed_list_is_not_positive` | MEM-2 | I-9 |
| `mem_3_stored_label_cannot_override_recorded_outcomes` | MEM-1 | I-9 |
| `mem_5_no_execution_evidence_yields_no_negative_observation` | MEM-3 | I-9 |
| `mem_8_later_verified_success_supersedes_an_earlier_avoid` | MEM-5 | I-10 |
| `mem_8_newer_failure_supersedes_an_older_success` | MEM-5 | I-10 |
| `evt_1_contract_event_kinds_are_registered[step.recovered]` | EVT | I-4 / EVT |

I-11 (the recency-aware belief screen) has no unit test here; it is pinned by the existing strict gate R3-L07.

**Engine-level scenarios (Agent 6, on the ported head; each needs a positive control and proof the target path ran):**

| # | Scenario | Expected | Existing gate |
| --- | --- | --- | --- |
| E1 | plan = one required read step, skipped by the plan | task FAILED, no `task.completed`, one `task.outcome` with `achievement=not_achieved`; goal BLOCKED `work_skipped`; a second `run_goal` adds no task | R3-G01, R3-G04 |
| E2 | HTTP 500 with a valid JSON body, proposer `non_empty`, registry `http_status_ok` | step FAILED, task FAILED, no `prefer`/achievable belief | c06, R21-C07 |
| E3 | capability returns `{"ok": False, …}` under `non_empty`, non-HTTP capability | step FAILED | new (F-08) |
| E4 | custom mutating capability, no default, plan proposes `non_empty` | refused before execution (`verification.refused`), outcome NOT_RUN, failure category `not_executed`, no `avoid`, no belief | new (F-09) |
| E5 | upstream error containing "not permitted", no denial event | outcome FAILED, episode `failed`, no permission belief | R3-G03 |
| E6 | real `permission.denied` for the step, no error text | outcome DENIED, episode `denied`, permission belief allowed | R21-C05 |
| E7 | crash inside an undeclared-effect action after its effect; resume | effect applied exactly once; step IN_DOUBT via `step.recovered`; task FAILED; recovery record; no replan | R3-G06, R22-C08 |
| E8 | same crash, action explicitly `retry_safe ∧ idempotent ∧ read_only` | step returns to PENDING, runs again, outcome from the new attempt | R22-C08 |
| E9 | legacy step row `required: null` with a skipped step | task not COMPLETED | new (F-05) |
| E10 | plan with only optional steps, all succeeded | `not_achieved` | R21-C03 |
| E11 | older failed episode + newer verified success, same subject | active guidance `['prefer']`; both episodes retained | R21-C12, R3-L08 |
| E12 | positive belief from a newer achieved episode + stale correction | belief survives the planning screen | R3-L07 |
| E13 | legacy `completed` episode, all rows `succeeded`, no `passed` list | no `prefer` | R21-C11-legacy |

**Edge cases the port must not get wrong:** `ok` values other than booleans; `required` values `null`/`0`/`"false"`; unknown `outcome` labels; unknown policy on a persisted SUCCEEDED row; `historical_default` authority; a denial event on a different step; an optional in-doubt step; a task with zero required steps; two attempts with different observations (last attempt decides, both digests kept); an episode whose stored label disagrees with its recorded outcomes; a correction and a positive belief with equal timestamps (the positive belief is kept only if its evidence is at least as recent — ties go to the correction, which is the conservative direction).

## Evidence

| Artifact | Command | Result |
| --- | --- | --- |
| `agent-03-evidence/contract_probe.py` → `contract_probe_baa315b.txt` | `.venv/bin/python docs/coordination/agent-reports/agent-03-evidence/contract_probe.py baa315b 3309d2c` | 55 cases, all positive controls held, exit 0 |
| same → `contract_probe_5c01e94.txt` | `… contract_probe.py 5c01e94 3309d2c` | 55 cases, all positive controls held, exit 0 |
| same → `contract_probe_4346f1f.txt` | `… contract_probe.py 4346f1f 3309d2c` | 55 cases, all positive controls held, exit 0; table identical to `5c01e94` |
| `agent-03-evidence/test_proposal_outcome_contract.py` → `test_proposal_run.txt` | `.venv/bin/python -m pytest … -o addopts="" --tb=no -q -rf` | **18 failed, 32 passed** (50 tests), exit 1 (by design) — re-run after Addendum 2: `v_auth_3` now passes under C-3; `v_auth_5_label_may_only_take_away`, `exec_1_success_requires_an_execution_record` and `dispatch_3_fence_does_not_depend_on_the_registry` are new failures |
| `agent-evidence/agent-03/contract_model.py` → `decision_table.md`, `decision_table.json` | `.venv/bin/python docs/coordination/agent-evidence/agent-03/contract_model.py docs/coordination/agent-evidence/agent-03` | `rows: decision=112 step=11 bounded=12 postcondition=6 correction=9`, exit 0 |
| `agent-evidence/agent-03/test_contract_model.py` | `.venv/bin/python -m pytest … -p no:cacheprovider -o addopts="" -q` | **27 passed**, exit 0 |
| `agent-evidence/agent-03/conformance_reference.py` → `conformance_reference.txt` | `.venv/bin/python docs/coordination/agent-evidence/agent-03/conformance_reference.py` | exit 0; step 14/32 agree (18 gaps, 2 not expressible); task 99/112; fence 3/4; memory 2/6 agree (4 gaps, 1 not expressible) |

Selected probe rows (`contract column | ref 0dae803 | pr31 baa315b | pr31 5c01e94`):

| Case | Contract | ref | `baa315b` | `5c01e94` |
| --- | --- | --- | --- | --- |
| A1 error text "not permitted", no event | failed | failed | **denied** | failed |
| A2 `permission.denied` event, no text | denied | denied | **failed** | denied |
| A3 PR #30 refusal text ("fail closed") | not_run | **failed** | **denied** | **failed** |
| B1 persisted SUCCEEDED, unknown policy | unverifiable | unverifiable | **succeeded** | **succeeded** |
| B6/B7 PR #30 resolver (F04/D4) — PR #30 column: `http_status_ok/registry`, `write_verified/registry` | registry wins | — | — | — |
| C1 mutation, registry default `non_empty` | succeeded | **unverifiable** | succeeded | succeeded |
| C2 mutation, plan-proposed `non_empty` | unverifiable | unverifiable | **succeeded** | **succeeded** |
| C6 `ok: False`, non-HTTP capability | failed | **succeeded** | **succeeded** | **succeeded** |
| D1 `required: null` / `0` | required | True | **False** | **False** |
| D5 no required steps, all succeeded | not_achieved | not_achieved | **succeeded** | **succeeded** |
| D11 required SUCCEEDED + required FAILED | partial | partial | **failed** | **failed** |
| E1 RUNNING after crash, undeclared | in_doubt | **not_run** | **not_run** | **not_run** |
| E2 `step.recovered(in_doubt)`, no text | in_doubt | **failed** | **failed** | **failed** |
| E4b attempted→failed→requires_recovery | in_doubt | **failed** | in_doubt | in_doubt |
| F3 legacy, no `passed` list | unverified | **achieved** | False | False |
| F6 canonical, all statuses succeeded, outcome unverifiable | unverified | unverified | **True** | **True** |
| F8 older avoid + newer prefer | `['prefer']` | **`['avoid','prefer']`** | `['prefer']` | `['prefer']` |
| F10 pre-execution refusal, legacy episode | no guidance | **guidance=yes** | **guidance=yes** | **guidance=yes** |

## Risk

| Finding | Severity | Reachability | Impact |
| --- | --- | --- | --- |
| F-01 (misattributed `ok` rule) | medium | any port written from the integration plan's wording | the declared-failure guard is omitted or the wrong mechanism is "kept"; HTTP 4xx/5xx with a well-shaped body can verify as success on non-HTTP-semantic paths |
| F-02/F-03 (task vs goal predicate) | high | every task with a skipped, unverifiable or in-doubt required step | false COMPLETED, or — if fixed naively — the R3-G04 livelock |
| F-04 (text denial, `baa315b`) | high on that head, closed on `5c01e94` | any capability or transport controlling its error text | fabricated permission beliefs steer future plans away from permitted resources |
| F-05 (`required` fail-open) | high | any row with `required: null`/`0` (serializers that emit nulls, hand-written rows) | a required step stops blocking completion |
| F-06/F-07 (in-doubt evidence) | high | every crash inside a non-retry-safe or undeclared action | duplicate side effects, or a false FAILED that lets the goal replan and re-apply |
| F-08/F-09 (declared failure, pre-execution) | medium–high | any capability returning `ok: False`; any policy refusal | false success; negative capability claims from work that never ran |
| F-10/F-11 (legacy/canonical promotion) | high | every legacy database; every canonical episode with a conservative outcome | poisoned history laundered into `prefer` |
| F-12 (supersession) | medium | any subject with mixed history | a stale avoid permanently disables a working target (R3-L07/L08) |
| F-13 (`trusted_verification` strictness) | medium | PR #30 tests with mutating probes | avoidable regression count if the reference rule is ported verbatim |
| F-15 (permissive defaults) | high | every author who omits `retry_safe`/`idempotent`/`side_effects` | duplicate non-idempotent effects after a crash (R3-G06) |
| I-12 (optional success lifts NOT_ACHIEVED to PARTIAL) | low | a plan whose optional steps succeed while required work fails | an episode is labelled `partial` and reads as progress that never happened |

## Recommended action

Ordered for Agent 6 on the rebased PR #30 head; each step is independently measurable.

1. **Vocabulary and rows** — add `StepOutcome`, `Achievement`, `PlanStep.required/outcome` with the R-REQ reader/writer; register `task.outcome` and `step.recovered`. Acceptance: R-REQ tests, `test_evt_1`, no change to any other gate.
2. **Classifier** — land `arion/state/outcomes.py` with I-1…I-8 and I-12. Acceptance: the V-AUTH, S-OUT, IN-DOUBT, DENY and TASK tests in the proposal pass; probe columns for the reference become the contract column.
3. **Engine terminal sites** — one `_finalize_task`; persist `step.outcome`; emit `task.outcome`; add the `ok` guard to `_verify`; keep PR #30's resolver. Acceptance: R3-G01, R21-C07, c06.
4. **Dispatch and recovery** — DISPATCH-1/2, RECOVER-1, union fence. Acceptance: R3-G06, R22-C08 including the "applied exactly once" precondition.
5. **Goal rules** — GOAL-1…8 in `progress.py` and `_block_on_refused_required_work`. Acceptance: R3-G04 with R3-G01 both green; a second `run_goal` adds no task.
6. **Promotion** — `promotion.py` with I-9; lifecycle `not_executed`; guidance reconciliation; recency-aware belief screen. Acceptance: MEM tests, R3-G02, R3-G03, R3-G05, R21-C05, R21-C11-legacy, R21-C12, R3-L07, R3-L08.
7. **Re-measure** — the 13 gates, PR #30's regression set and the full suite on the ported head; publish the before/after for every test whose outcome changes and classify each change as intended semantics or regression (F-18).

Do **not** port `arion/state/outcome.py`; do not port any text-based denial or in-doubt inference; do not keep permissive replay defaults.

## Integration

**Files Agent 6 must touch (production):** `arion/state/models.py`, `arion/state/outcomes.py` (new), `arion/capabilities/registry.py`, `arion/orchestration/engine.py`, `arion/cognition/progress.py`, `arion/memory/lifecycle.py`, `arion/memory/promotion.py` (new), `arion/memory/guidance.py`, `arion/observability/events.py`. That is nine files. Agent 1's plan (R-1) estimated the whole port at about 1,900 lines across 19 production files; the other ten are PR #30's own files whose call sites change, so the two counts do not contradict each other.

**Compatibility concerns:**

- `ActionSpec` sentinel defaults (DISPATCH-2) keep every existing reader's value identical; only the new `execution_semantics_declared` flag is additive. `dataclasses.replace()` and dict round-trips must preserve the flag or default it to False (fail closed) — verify on the ported head.
- `PlanStep.to_dict()` writes `required` only when False, so stored snapshots and `_task_matches_latest_plan` comparisons are unaffected; `from_dict` must not use `bool()`.
- `TaskStatus.COMPLETED` becomes an achievement claim. Anything that treats COMPLETED as "handled" (catch-up learning, CLI summaries, reports) must read `task.outcome` detail or the verdict instead.
- `episode.outcome` label "completed" is emitted only for ACHIEVED; legacy consumers that count "completed" episodes will see fewer.
- Agent 6's `_block_on_refused_required_work` and PR #30's `_block_on_skipped_work` must both remain reachable; the goal loop must not call one from inside the other.

**Safe to port as-is:** Agent 3's `outcomes.py` and `promotion.py` *with* the translations I-1…I-12; PR #31's `denial_evidence`, durable dispatch record, `_recover_interrupted_steps`, `step.recovered`, `_reconcile_guidance_subjects`, `not_executed` category; PR #30's `resolve_verification_policy`, `_normalize_step_verification`, `_verify` policies, mutation-intent journal, `work_skipped` blocker.

**Not safe to port:** PR #31's `outcome.py` module and `TaskOutcome` vocabulary; `is_denial` (deleted upstream); `is_in_doubt` as authority; `bool(d.get("required", True))`; `has_positive_success_evidence` as a standalone authority; permissive replay defaults.

## Limitations

- No engine-level port was run; every statement about PR #30's engine and PR #31's engine is from reading the pinned sources plus the pure-function probe. No PR #30 or PR #31 test was executed in this sandbox.
- F-18 is unresolved: the number of PR #30 regression tests whose outcome changes under the contract is unmeasured.
- The probe executes PR #31's modules against Agent 3's `arion` package (models, Episode). Where PR #31's module imports a name that differs on its own tree, the probe uses this tree's definition; the PR #31 `PlanStep` is loaded from PR #31's own `models.py` so the `required` reader is measured faithfully.
- `goal.approval.denied` was verified to carry `detail["step_index"]` on PR #31 `5c01e94` (engine 2732, 2822); its behaviour on the ported base depends on the approval path being ported unchanged.
- PR #28, PR #33, Agent 15's, Agent 23's, Agent 26's, Agent 27's and PR #29's moved heads were not inspected; they are outside this contract's scope. Agent 10's `bdf47f1` and Agent 4's `8625b6d` were inspected for Addendum 2.
- The normative document's OBS-1 and GOAL-9 clauses need producers that no tree has yet (an observation-conflict detector and an independent goal-postcondition evaluator). Until they exist the clauses are specified but not exercised.
- No CI exists for any SHA; all evidence is local.

## Verdict

**SUPERSEDED IN PART** — §1–11 of this report are superseded by `agent-03-normative-contract-decision-table-2026-12-05.md` wherever the two differ (D-1…D-9 in Addendum 2). The port map, pseudo-diff, incompatible hunks, PR #31 hunk classification and legacy-row rules below remain the implementation-specific guidance and must be read together with the normative document.

**PORT AS REQUIREMENT** — the normative contract in this report (sections 1–11) and the PR #31 hunks classified "PORT AS REQUIREMENT": event-based `denial_evidence`, durable dispatch record, `_recover_interrupted_steps` + `step.recovered`, `ok is False` in `_verify`, `_reconcile_guidance_subjects`, `not_executed` category, and the `authorization_denied` goal blocker.

**PORT PATCH** — Agent 3's `arion/state/outcomes.py` and `arion/memory/promotion.py` with translations I-1…I-12; PR #30's `progress.py` Rules 8/9/9b re-ordered over canonical outcomes; `PlanStep` reader/writer per R-REQ.

**REJECT** — PR #31's `arion/state/outcome.py` as a module and its `TaskOutcome` vocabulary; text-derived denial (already deleted at `5c01e94`); text-derived in-doubt as authority; `bool(d.get("required", True))`; `has_positive_success_evidence` as a standalone authority; permissive `ActionSpec` replay defaults.

**NEEDS MORE EVIDENCE** — F-18 (regression-set delta on the ported head) and F-13's test impact if the reference's `trusted_verification` rule is preferred over V-AUTH-3.

**DEFER** — nothing in this contract; the identity/initiative packages and the moved docs/CI branches are out of scope.
