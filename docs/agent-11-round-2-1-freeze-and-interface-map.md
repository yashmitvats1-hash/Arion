# Agent-11 — Round 2.1 freeze compliance, interface map, and outcome-contract input

Date: 2026-12-04 (UTC) · Branch: `arena/9ec54f5d-arion` · PR: #29
Directive: "ARION — ROUND 2.1: CANONICAL OUTCOME TRUTH AND INTEGRATION FREEZE"
Agent-11 assignment (§6): *"Freeze further subsystem expansion and document
interfaces, overlap, assumptions, and integration dependencies."*

This round this branch adds **tests and documentation only — zero production
code changes** (freeze rule §1). The two commits already on the branch are
preserved untouched: `7c68303` (Agent-11 resource governor) and `8bdff5f`
(central integration review: false-success guards in `arion/memory/`, the
9-test regression gate, and the consolidated review report).

---

## A. Freeze compliance declaration

| Rule (§1) | Agent-11 status |
|---|---|
| Do not merge any branches | Complied — no merges; all six PRs remain OPEN |
| Do not add new autonomous subsystems | Complied — `arion/resource/` is frozen (no wiring, no new modules) |
| Do not independently redesign the orchestration engine | Complied — `engine.py` untouched by this branch in every commit |
| Do not introduce new ADR numbers | Complied — none assigned; the ADR-064 three-way collision is documented for the central registry (B-1) |
| Preserve all branches/tests/evidence/reports | Complied — nothing deleted or rewritten; a workspace rollback observed 2026-12-04 was recovered losslessly via `git fetch` + `reset --mixed` (worktree verified identical to `origin/arena/9ec54f5d-arion` @ `8bdff5f`) |
| No shared-production-code changes without an assigned task | Complied — this round: `tests/test_round21_outcome_contract.py` + this document only |

## B. Subsystem freeze declaration — `arion/resource/`

`arion/resource/` (10 modules, 2,930 LOC, pure logic: stdlib +
`arion.state.models` only, zero I/O) is **frozen** until the central
integration review completes. No engine wiring exists or will be added
without a separately assigned task and ADR. Frozen public surface (38
re-exports): `BudgetLedger`, `BudgetRegistry`, `ResourceBudget`,
`Dimension`, `Reservation`, `estimate_plan`, `estimate_from_history`,
`assess_difficulty`, `StepCostProfile`, `ModelTier`, `ModelCatalog`,
`RoutingPolicy`, `select_route`, `RetryGovernor`, `ExperimentLimiter`,
`BoundedTTLCache`, `plan_cache_key`, `DegradationController`,
`ResourceGovernor`, `Admission`, `priority`, `rank`, `monetize`,
`rank_with_budget`, plus the typed error family (`ResourceGovernorError`
and subclasses with `category`).

## C. Canonical outcome contract — resource-governor input (§2)

The directive's seven outcomes mapped onto what exists in code today, and
the new class the governor introduces when it is eventually wired:

| Contract outcome | Current code representation | Gap / note |
|---|---|---|
| SUCCEEDED | `StepStatus.SUCCEEDED` (`state/models.py:79-84`), set only after `_verify` passes (`engine.py:4937-4943`) | **D-2**: "verification" for `http.get` is shape-only (`schema_keys ["status","body"]`), so a 404 with a body is SUCCEEDED. Shape ≠ success. |
| SKIPPED | `StepStatus.SKIPPED` + `skipped_reason` + `step.skipped` events; satisfies dependencies (`engine.py:4108-4114`) | **No required/optional distinction exists** — `PlanStep` has no such field. A skipped *required* step and a skipped *optional* step are indistinguishable. D-1. |
| DENIED | Step `FAILED` + `permission.denied`/`approval.denied` events; episode outcome `"denied"` (`lifecycle.py:35-37`); guidance `avoid/defer` | Task/step level **conflates** denial with execution error (both `StepStatus.FAILED`); only the episode/event layer distinguishes them. The belief layer re-conflates them: every avoid-belief is worded "is not permitted by current policy" (`cognition/deriver.py:75-80`), including for plain execution failures (B-7). |
| FAILED | `StepStatus.FAILED` + `task.failed` + episode `"failed"` + `avoid/alternative_action` guidance | Sound. Non-retry-safe mutation failure adds durable recovery-required (`engine.py:4960-4999`, ADR-020). |
| UNVERIFIABLE | No step status. Episode-level `verification.unverifiable` bucket (`lifecycle.py:115-119`) for SUCCEEDED steps with no policy — defensively recorded but **unreachable through engine normalization** (ADR-060 D5 refuses or fail-closes every reachable path: mutation w/o policy → `verification.refused` before execution; unknown read policy → `_verify` else-branch → FAILED). | The bucket exists but no guidance/belief consumer consults it. If a future path ever produces it, promotion must treat it as non-success. |
| IN_DOUBT | No step status on `main`. Nearest: recovery-required rows + mutation-lock fencing (ADR-020/021). Full in-doubt journaling/fencing is the #25/#27 stack (F10: `ADR-064-in-doubt-mutation-fencing.md`, `test_mutation_crash_integrity.py`, `test_mutation_recovery_invariant.py`) — independently reproduced green (2,210 tests at `563f7f4`). | Contract outcome should be adopted from that stack, not re-invented here. |
| NOT_RUN | **Does not exist.** | Two sources produce "never ran": (a) prerequisites unmet / goal paused / superseded plan; (b) **future: governor refusal** (budget, PAUSED, retry/experiment limits). The governor's refusal is coordination, not failure and not authorization — it must map to a NOT_RUN-class outcome, never FAILED, never SUCCEEDED, and must **generate no guidance or belief in either direction** (a budget exhaustion says nothing about whether the action would have worked). This mapping is a hard precondition for any governor wiring. |

**Required vs optional (§2).** The contract needs a per-step
`required: bool` (or an explicit optional marker) in `PlanStep`, persisted
and serialized, with completion counting only required steps. Today the
engine cannot express it; this is a schema change and therefore belongs to
the engine-fix task (Agent 6's assignment), not to this branch.

## D. Goal-completion predicate — current code vs directive (§3)

Current de facto predicate (`engine.py:2994-3010`): *no PENDING steps
remain → COMPLETED*, with FAILED steps short-circuiting to FAILED
(`engine.py:3102-3113`) and SKIPPED counting as satisfied. Per the
directive's six required considerations:

| Requirement | Present? | Evidence / gap |
|---|---|---|
| Required-step satisfaction | **No** | No required/optional concept (§C). D-1: all-skipped → COMPLETED. |
| Authoritative post-execution verification | **Partial** | ADR-060 normalization + refusal + `_verify` are authoritative for declared policies; but `http.get`'s default is shape-only (D-2) and `non_empty`/`schema_keys` are shape policies by design. |
| Optional-step handling | **No** | Indistinguishable from required (§C). |
| Partial completion | **Audit-only** | `task.completed` carries `skipped_steps` count; no distinct partial terminal state. |
| Recovery / in-doubt | **Partial on main** | Recovery-required fence (ADR-020) gates the goal; full at-most-once journaling is #25/#27 F10. |
| Evidence the outcome occurred | **No (D-2)** | A 404 body passes verification; "non-empty result" is explicitly not evidence per the directive. |

Agent-11 defers the smallest-safe-engine-correction recommendation to
**Agent 6** (assigned). Locations a fix must touch: `engine.py:2994-3010`
(completion predicate), `state/models.py:79-119` (StepStatus/PlanStep
schema), `memory/lifecycle.py:26-44` (episode outcome derivation), and the
two contract tests named in the xfail reasons (`tests/test_step_skipped.py::
test_all_steps_skipped_completes_with_audit` — old contract, preserved per
freeze — and this round's strict-xfail markers, which flip to loud XPASS
failures when the fix lands).

## E. Memory-promotion rule — current de facto rule and gaps (§4)

**Current rule (since `8bdff5f`):** an experience becomes positive,
reusable knowledge (`prefer` guidance → "is achievable" beliefs) **only**
when a step with `status == "succeeded"` exists in the episode
(`memory/guidance.py` completed branch, FALSE-SUCCESS GUARD). Failed,
skipped, denied, unexecuted, and verification-refused outcomes produce
avoid/defer/none — never prefer. Reflections for zero-execution
completions state "produced no executed, verified work" at confidence
`low` (`memory/reflector.py`).

**Provenance & evidence:** every guidance entry carries episode/reflection
ids; every belief carries provenance + source (`cognition/deriver.py`,
ADR-014 transactional belief funnel). Episodes record declared resources
(keys-only params), verification buckets, failures with category.

**Confidence calibration:** deriver maps reflection confidence
low/medium/high → 0.4/0.7/0.9, scaled by episode importance
(`deriver.py:28,46-47`). Zero-execution lessons are capped at `low`.

**Contradiction handling:** dedupe by `(category, statement)` keeping the
highest confidence. **No contradiction detection exists** — a later success
does not retract an earlier avoid, and conflicting observations are not
reconciled. This is Agent 17's assigned investigation; Agent-11 takes no
position beyond documenting it.

**Memory correction:** no invalidation/supersede API for episodes exists.
The derivation-layer guard *is* the correction path for the specific
Round-1 defect class: legacy zero-success "completed" episodes already in
durable memory no longer mint `prefer` (reproduction case 11 proves it).
**Truthfulness boundary (residual):** an episode row that *falsely claims*
a succeeded step would still promote — durable memory is only as truthful
as its writer; the promotion rule governs the engine's writers, not
adversarial or buggy direct store writes. Documented, not testable without
inventing a correction API (frozen).

## F. Reproduction matrix (directive §5) — all through the real engine + memory pipeline

Suite: `tests/test_round21_outcome_contract.py` (13 tests: 11 pass,
2 strict-xfail defect markers). Deterministic, offline (ADR-008).

| # | Case | Result | Test(s) | Memory on/off | Restart / later planning |
|---|---|---|---|---|---|
| 1 | All required steps skipped | **D-1 defect** (task COMPLETED) + knowledge leg honest | `case01_all_skipped_knowledge_leg_is_honest` (pass), `case01_all_skipped_must_not_report_completion` (xfail D-1) | on | — |
| 2 | Some required steps skipped | Gap: required/optional inexpressible (§C/§D); partial-skip knowledge honest (Round-1 gate test 6) | `test_false_success_regression.py::test_partial_skip_prefer_names_only_the_executed_success` | on | — |
| 3 | Optional skipped, required succeed | Desired behavior already holds | `case03_skip_beside_real_success_stays_honest` | on | — |
| 4 | Authorization denied | Fail-closed; denial ≠ execution error at episode layer | `case04_denied_fails_closed_memory_on/_off` | **on + off** | — |
| 5 | Capability execution fails | Fail-closed; no denial recorded; avoid-only | `case05_execution_failure_is_not_success_memory_on/_off` | **on + off** | — |
| 6 | HTTP valid shape, 404 status | **D-2 defect — NEW this round** | `case06_http_unsuccessful_status_must_not_be_success` (xfail D-2) | on | — |
| 7 | Verification unverifiable | Fail-closed on all reachable paths | `case07_unverifiable_read_fails_closed`; refusal path: `test_false_success_regression.py::test_verification_refused_never_executes_and_never_succeeds` | on | — |
| 8 | Interrupted before execution | Honest resume, exactly-once execution | `case08_restart_before_execution_completes_honest/_memory_off` | **on + off** | **restart** |
| 9 | Mutation in-doubt after crash | Owned by #25/#27 stack (F10); reproduced green at `563f7f4` (2,210 tests) — dependency-mapped, not re-implemented here | their `test_mutation_crash_integrity.py`, `test_mutation_recovery_invariant.py`, `test_recovery_ack_fresh_authorization.py` | their suites | their suites |
| 10 | Conflicting observations | Agent 17 assignment (§E contradiction handling) | — | — | — |
| 11 | False guidance already in memory | Derivation layer rejects legacy zero-success episodes | `case11_legacy_zero_success_episode_cannot_mint_prefer` | on | **later planning** (`build_planning_context`) |
| 12 | Later genuine success validates | Honest negative knowledge survives; positive promotion from real success reaches later planning | `case12_later_true_success_validates_objective` | on | **later planning** |

Round-1 gate re-verified this round: `tests/test_false_success_regression.py`
9/9 pass (unchanged).

## G. Confirmed defects this round (with exact correction locations)

**D-1 — zero-execution work reports COMPLETED** (carried from Round 1,
now formally marked). Location: `orchestration/engine.py:3002-3003`.
Owner: engine-fix task (Agent 6 recommendation + central assignment).
Tripwire: strict-xfail `case01_all_skipped_must_not_report_completion`;
fix PR must reconcile `tests/test_step_skipped.py::test_all_steps_skipped_completes_with_audit`.

**D-2 — HTTP unsuccessful status becomes verified success** (NEW).
`capabilities/http.py:251-261` returns any status as a normal observation;
`capabilities/http.py:208` default verification is `schema_keys
["status","body"]` — key presence is shape, not success. Before-evidence
(captured 2026-12-04, real engine, fake transport, no network):

```text
request: GET https://allowed.example/missing.json -> 404 {"error": "not found"}
task.status          = completed
step.status          = succeeded
verification events  = ['verification.passed']
episode.outcome      = completed
reflection.lesson    = Goal '...' is achievable with the current capability set.
PREFER               = prefer https://allowed.example/missing.json 'prior success'
achievable beliefs   = ["Goal '...' is achievable ...",
                        "http.get/get on '...missing.json' is achievable"]
```

This chain is **not** covered by the Round-1 guards: the step genuinely
executed; the lie is in what "success" means for HTTP. Smallest safe
correction (for the assigned implementer; NOT applied here per freeze):
capability layer — after the redirect loop, raise `CapabilityError` for
`resp.status >= 400` (fail-closed, keeps the observation contract), or add
a first-class `status_2xx` verification policy and make it the registry
default for `http.get`. No overlap with the #25/#27 stack (their manifests
do not touch `http.py`) or with this branch. Tripwire: strict-xfail
`case06_http_unsuccessful_status_must_not_be_success`.

## H. Interface, overlap, assumption, and dependency map (Agent-11 assignment)

### H.1 `arion/resource/` interfaces (frozen)

- **Inbound (future wiring points, none live):** `ResourceGovernor.admit()`
  at plan/step admission; `record_model_usage/record_local_usage` after
  provider calls; `allow_retry` at retry decisions; `status()` for CLI/
  observability. All must preserve: coordination ≠ authorization ≠ memory.
- **Outbound dependencies:** `arion.state.models` only (ids/timestamps).
  No storage, no network, no engine imports.
- **Cost-feed dependency (real pricing):** `providers/openai_compat.py:282-285`
  parses provider usage tokens and discards them — the natural feed into
  `Dimension.COST_USD` ledgers. `main` has no `cost_usd` anywhere
  (re-verified `git grep cost_usd origin/main` → no match).

### H.2 Overlaps (name/collision map, unchanged from Round 1 §3.4)

Three "schedulers" (`orchestration/scheduler.py` dispatch,
`state/scheduler_work.py` durable leases, `resource/scheduling.py`
value-vs-cost ranking); two "resource" meanings (action targets vs compute
budgets); three "policy" kinds (authz / routing / degradation); plan cache
vs memory store (different durability classes). Standardization list:
Round-1 report §3.5.

### H.3 Assumptions (unverified — directive §7.9)

1. Benchmark dollar figures use a **simulated** pricing model
   (`resource/pricing.py`, `AS_OF="2026-12-03"`); real-provider costs
   unmeasured (no live calls permitted).
2. Governor overhead figures (81–121 µs/admission) measured on a 2-vCPU
   sandbox; production hardware unverified.
3. Planning-cache hit rate (88.0%) assumes repeated-goal workloads;
   real-world goal diversity may be lower.
4. Pressure-scope input (`config.pressure_scope`) source semantics are
   caller-defined; no production telemetry source exists yet.
5. `events`-table retention: unowned (B-5); measured growth 425,984 B per
   goal cycle — any continuous-operation assumption must budget for it.
6. D-2's fix shape (raise vs new policy) is a design choice not yet made
   centrally; this document recommends but does not decide.
7. The `unverifiable` episode bucket has no consumer; its future contract
   is undefined.
8. Episode truthfulness beyond the engine's writers (fabricated rows) is
   an open boundary (§E).

### H.4 Integration dependencies & conflicts with other branches

- **#25/#27 stack:** no shared code files with this branch (they touch
  `engine.py`, `state/{store,intents}.py`, `capabilities/{append,dirfs,
  filesystem,git,search,write}.py`; this branch touches none of those).
  Shared surface: `docs/architecture.md` only via Round-1 docs (no
  conflict — they do not edit it). Their ADR-064 file collides in NUMBER
  with this branch's (B-1). Their F10 IN_DOUBT semantics are the
  dependency for §C's IN_DOUBT row.
- **#28 (design):** no code. Alignment notes owed before implementation:
  spend authority vs this branch's ledgers, and inheritance of the §E
  promotion rule. ADR-064 number collision.
- **#21:** subsumed by #25/#27 (Round-1 verification).
- **#16:** docs-only; no overlap.
- **This branch's Round-1 memory guards (`8bdff5f`):** no open PR touches
  `arion/memory/{guidance,reflector}.py` — no conflict expected; the
  cherry-pick candidate remains exactly those two files +
  `tests/test_false_success_regression.py` + the central report.

## I. Integration sequence (preserving security boundaries)

Unchanged from the Round-1 report §3.7 (governance → CI → safety fix →
additive subsystems → design), with two Round-2.1 amendments:

1. Step 0 human actions remain: land `.github/workflows/ci.yml` from #27's
   comment; central ADR registry renumbering.
2. **New:** assign the D-1 engine fix (Agent 6 recommendation feeds it)
   and the D-2 capability fix as small, separately-reviewed PRs *after*
   the freeze lifts; each is gated by its strict-xfail tripwire in
   `tests/test_round21_outcome_contract.py` (the marker fails loudly on
   XPASS, forcing reconciliation with the stale-contract tests named in
   each reason string).
3. The governor stays unwired until its own ADR (post-renumbering) defines
   the NOT_RUN outcome mapping (§C) and the events-retention owner (B-5)
   exists.

## J. Evidence appendix (all LOCAL — no CI exists; B-2)

```bash
# Round 2.1 reproduction suite: 13 tests, 11 pass, 2 strict-xfail (D-1, D-2)
.venv/bin/python -m pytest tests/test_round21_outcome_contract.py -q -ra
# Round-1 gate (unchanged): 9/9
.venv/bin/python -m pytest tests/test_false_success_regression.py -q
# Full suite at commit time: 2,202 run, 1 skipped, 2 xfail (the D-1/D-2
# defect markers), exit 0
.venv/bin/python -m pytest tests -q --ignore=tests/smoke
```

Environment: Linux x86-64, 2 vCPU, 3.85 GiB, Python 3.11.2, pytest 9.2.0,
venv recreated 2026-12-04 after workspace rollback.