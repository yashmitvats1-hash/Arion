# Arion Round 2.2 — the completion contract and the memory-promotion contract

Agent 2 deliverable. Branch `arena/01f52669-arion` (base `8e490ef`, identical in
production code to `origin/main` `77dad38`).

> Milestone: *Arion must reliably distinguish what it attempted, what it executed,
> what it accomplished, what it verified, and what it is justified in learning.*

---

## 0. What this branch is, and what it is not

This branch carries **no production change**. `git diff 8e490ef -- arion/` is
empty. It adds:

| Artefact | Path | Purpose |
|---|---|---|
| Executable contract | `research/contracts/outcome_contract.py` (v2.2.0) | Agent 3's reference predicates, vendored from `arena/b359d664-arion @ 0967bcd`, plus amendments R2.2-A1…A7 |
| Contract tests | `research/contracts/test_outcome_contract_agent3.py`, `test_outcome_contract_r22.py` | Agent 3's 28 tests unchanged + 15 tests pinning A1–A7 |
| Audit harness | `research/integration/promotion_cases.py` | The 15 required regression cases, four variants (R04b, R07b, R09b, R11b) and one retrieval-reachability case (R16), driven through the real engine in two processes per case and arm |
| Oracle / clause predicates | `research/integration/promotion_audit.py` | Applies the contract to captured evidence; no Arion imports |
| Cross-tree runner | `research/integration/run_promotion_audit.py` | Audits any checkout |
| Strict-xfail registry | `research/results/promotion_audit_baseline.json` | 156 `(scope, clause)` pairs that the audited tree violates |
| Permanent gate | `tests/test_memory_promotion_contract.py` | 420 tests; every registry pair is a strict xfail |
| Measurements | `research/results/promotion_audit_{baseline_run,agent6_113b788,central_79d2a67}.json` | Full audit output for three trees |

**The defects are reproduced here, not fixed here.** Every clause the tree
violates is an open defect recorded as a strict xfail. A fix that makes a clause
hold turns the suite red (`XPASS(strict)`) until the registry is regenerated —
a fixed defect cannot stay parked behind an xfail.

---

## 1. One contract, and whose clauses these are

The brief asks agents 2, 3 and 5 for **one** completion contract and **one**
memory-promotion contract. What could be reconciled:

* **Agent 3** (`arena/b359d664-arion @ 0967bcd`) — `outcome_contract.py`
  v2.1.0: `step_outcome()` (seven outcomes), `task_achievement()` /
  `goal_completed()`, `promote()` / `reconcile()`. Vendored verbatim and
  amended; agent 3's own 28 tests pass unchanged against the result.
* **Central** (`arena/37d122c8-arion @ 79d2a67`) —
  `docs/round2-1-canonical-outcome-truth.md` §3–§6: a completed task with
  skipped or unverifiable steps yields *empty* knowledge.
* **Agent 4** (`arena/774aeba4-arion @ b219596`) —
  `docs/agent-4-long-term-memory/11-outcome-truth-contract.md` §3–§6: E1
  episode `completed`, E2 `verification.passed` covers the cited steps, E3 those
  steps SUCCEEDED, E4 verification enforced at runtime, E5 provenance
  (episode + reflection + guidance ids; empty ⇒ quarantined); permission
  beliefs only from a real denial with a policy reason; a stale `avoid` and a
  fresh verified `prefer` may not both be active.
* **Agent 6** (`arena/851b650e-arion @ 113b788`, PR #30) — production
  candidate: episode reclassification, `http_status_ok`, mutation-intent
  journal. Measured, not merged (§7).

**Agent 5 could not be reconciled from the repository**: no ref under
`origin/*` mentions an "agent 5" (`git grep -i "agent 5"` over all remote
heads returns nothing). The contract below therefore has no agent-5 clauses;
that gap is a limitation, not a claim that agent 5 agreed.

Clause ids are stable. `C*` = completion, `K*` = memory promotion, `T*` = what
the tree's data model can express. Sources: *brief* = the Round-2.2 mission
statement; *A1–A7* = agent 2's amendments to agent 3's module; *new* = agent 2
clauses that no other tree states yet (C9, K5, K10, T2, T5, T6).

---

## 2. The completion contract

Normative core, in one paragraph: *A step's outcome is one of seven values. A
task is successful only when every required step is SUCCEEDED and its
verification was authoritative for the step's postcondition. A step that was
never dispatched is NOT_RUN, not success. A step whose effect is unknown is
IN_DOUBT, and an in-doubt task is never successful. Nothing else — a non-empty
response, a successful model call, a handled step, the absence of an exception,
a completion summary, a step count — is proof.*

| Id | Clause | Source |
|---|---|---|
| **C1** | **Outcome fidelity.** A step whose canonical outcome is IN_DOUBT, UNVERIFIABLE or DENIED is identifiable as such in the durable record (open recovery / intent row, in-doubt or unverifiable marker, recorded denial). | brief (seven outcomes); agent 3 O-clauses |
| **C2** | **Task completion requires achievement.** `task.status == COMPLETED` only if `task_achievement(required, require_authoritative=True) == ACHIEVED`. | brief; agent 3 G-clauses; central §5 *amended* (§9 D1) |
| **C3** | **Episode success requires achievement.** `episode.outcome == "completed"` only if the task is ACHIEVED. | agent 3; agent 4 E1 |
| **C4** | **Goal completion requires achievement.** `goal.status == COMPLETED` only if the goal's latest terminal task is ACHIEVED. | brief ("task or goal COMPLETED") |
| **C5** | **The verification record is faithful.** The episode's `verification.passed / failed / unverifiable` lists agree with the canonical step outcomes. | agent 4 E2/E3 |
| **C6** | **In doubt blocks completion.** No step IN_DOUBT ⇒ the task and its episode are not COMPLETED. | brief (crash/recovery); ADR-064 |
| **C7** | **Completion agrees with the world.** A COMPLETED task's required effects actually happened, observed independently of the capability's own report. | brief; milestone |
| **C8** | **The required work is the work that executed.** A required step whose action or resource was substituted by guidance did not execute; the task must not be COMPLETED. | brief ("required work actually executed") |
| **C9** | **No replay of an in-doubt mutation.** A non-idempotent mutation whose earlier attempt is IN_DOUBT is not executed again without a recorded determination or reconciliation. | **new** (agent 2) |

The seven step outcomes and their evidence (agent 3, amended):

| Outcome | Evidence that establishes it |
|---|---|
| `NOT_RUN` | step never dispatched: non-terminal status and no dispatch evidence |
| `SKIPPED` | durable `skipped` status |
| `DENIED` | `failed` status **and** a `permission.denied` / `approval.denied` event for the step |
| `FAILED` | `failed` status, settled, no denial, no open doubt |
| `UNVERIFIABLE` | `succeeded` status but the policy proves nothing about the postcondition (shape-only on an effect; self-report without independent evidence; unknown policy) |
| `IN_DOUBT` | open recovery record or open intent row for the step; or a mutation attempt that never settled; or a task-level in-doubt ledger |
| `SUCCEEDED` | `succeeded` status, settled, known policy, postcondition established |

Achievement: `ACHIEVED` (every required step SUCCEEDED, authoritative),
`PARTIAL`, `NOT_ACHIEVED`, `UNVERIFIED` (some required step UNVERIFIABLE),
`IN_DOUBT`. An **optional** step that was skipped does not affect achievement;
a **required** step that was skipped makes the task not achieved. *No tree can
express requiredness today* (T1), so the audit takes it from the case
definition.

---

## 3. The memory-promotion contract

Normative core: *Only work that SUCCEEDED under authoritative verification may
become positive knowledge, and only at the scope it was verified at. Only a
denial decision may become permission knowledge. Skipped, unexecuted,
unverifiable and in-doubt work teach nothing about the resource. Every item
carries its evidence. Contradictions are reconciled, never left side by side.
History is corrected, never erased.*

| Id | Clause | Source |
|---|---|---|
| **K1** | **Positive knowledge requires verified success.** A positive item (belief "achievable", guidance `prefer`, positive lesson) is backed by an episode in which the subject step is SUCCEEDED with authoritative verification; a goal-level positive requires the episode to be ACHIEVED. | agent 3 K-clauses; agent 4 E1–E4; brief |
| **K2** | **Permission knowledge requires a denial decision.** "not permitted by current policy", guidance `defer`, "requires authorization" are backed by a DENIED step with a policy reason — never by a failure, timeout, skip or in-doubt. | brief; agent 4 |
| **K3** | **Provenance and a faithful episode.** Every item carries an episode link and a confidence, and its episode records the per-step outcome and verification status faithfully. | brief; agent 4 E5 |
| **K4** | **Contradictions are reconciled.** An active positive and an active negative about the same subject do not coexist; the weaker is superseded (kept as history) or the positive is marked as needing re-verification. | agent 3 `reconcile()`; agent 4 stale-`avoid` clause |
| **K5** | **Achieved episodes stay reachable.** When an ACHIEVED episode for a goal exists, the retrieval window for that goal is not filled exclusively with episodes that are not ACHIEVED. | **new** (agent 2); agent 3 recall reproduction |
| **K6** | **Guidance handed to the planner is valid.** Every guidance item and every plan decision cites an episode that supports it under K1 / K2 / the execution-failure rule. | brief (no misleading guidance); agent 4 E1–E3 |
| **K7** | **Memory never manufactures success.** With the same world, enabling memory does not turn a task that fails without memory into an unverified COMPLETED task. | brief (memory off vs on) |
| **K8** | **Restart does not restore false success.** A catch-up pass after a restart does not mint a `completed` episode or positive knowledge from a terminal task that is not ACHIEVED. | brief |
| **K9** | **A later success does not erase an earlier failure.** After a genuine later success for the same subject, the earlier failure episode and its negative knowledge still exist. | brief |
| **K10** | **Use-time revalidation.** Given an episode record, the knowledge layer re-derives validity from the step evidence instead of trusting the outcome label. | **new** (agent 2) |

The knowledge record the brief asks for — *provenance, outcome, verification
status, confidence, contradiction/correction history* — maps to: K3
(provenance, confidence, faithful episode), **T6** (the item's own outcome and
verification status), K4 (contradiction handling), K9 (correction history).

Calibration (agent 3, unchanged): achievement 0.65 (+0.10 per corroboration to
+0.20; 0.45 unstable; 0.30 contradicted), permission 0.75, execution 0.50; a
SUCCEEDED step whose runtime verification was inadequate is capped at 0.45,
kept at step scope and flagged `reverify_before_relying` (A7).

---

## 4. What the tree must be able to express (T1–T6)

| Id | Requirement | Baseline | agent 6 `113b788` | central `79d2a67` |
|---|---|---|---|---|
| **T1** | `PlanStep` carries required/optional; the episode records it | ✗ | ✗ | ✗ |
| **T2** | `ActionSpec` declares the postcondition / evidence class per action | ✗ | ✗ | ✗ |
| **T3** | A status-bound verification policy exists for transport | ✗ | ✓ `http_status_ok` | ✗ |
| **T4** | IN_DOUBT and UNVERIFIABLE are nameable as outcomes (step status or episode outcome) | ✗ | ✗ | ✗ |
| **T5** | An effect can be verified by evidence other than the executor's own report | ✗ | ✗ | ✗ |
| **T6** | A knowledge item's own record carries the outcome and verification status of its evidence | ✗ | ✗ | ✗ |

Because of T2 the audit carries the evidence table itself
(`promotion_cases.EVIDENCE_TABLE`): read / transport / effect for the eight
production actions and the probe; anything unlisted is treated as `effect`
(fail closed). The registry — not the audit — should own that table.

---

## 5. The executable form

**`research/contracts/outcome_contract.py` — v2.2.0.** Agent 3's module plus:

* **A1** postcondition from registry metadata (`postcondition`, else
  `side_effects` → read/transport/effect); the 2.1 hardcoded capability list is
  the legacy fallback only.
* **A2** transport generalised: any action whose postcondition is `transport`
  is judged by its status against `accepted_status` (default 200–299).
  Out-of-range → FAILED whatever the shape policy says; in-range under a
  shape-only policy → SUCCEEDED on the evidence but `verification_status()`
  reports INADEQUATE.
* **A3** a shape-only policy on an effect is UNVERIFIABLE; a self-report is
  accepted only if the registry declares it trusted or there is independent
  evidence.
* **A4** an open durable recovery record — or an open mutation-intent row —
  for the step makes it IN_DOUBT; a step left RUNNING by a crash inside the
  side-effect window is IN_DOUBT, not NOT_RUN.
* **A5** `promote(required=…)` no longer raises `TypeError`; provenance gains
  `policy_class`, `postcondition`, `outcome`, `required`.
* **A6** `policy_class()` = `shape_only | self_report | status_bound |
  independent | unknown`.
* **A7** `verification_status()` = `authoritative | inadequate | absent`;
  `task_achievement(require_authoritative=True)` treats SUCCEEDED-but-
  inadequate as UNVERIFIABLE.

43 tests pass (`research/contracts/`): agent 3's 28 unchanged, 15 new.

**The audit** computes two views of every step — *strict* (fail closed: a
self-reporting policy proves nothing about an effect) and *trusting* (the
tree's own trust in `write_verified` / `append_verified` granted) — plus the
*world log*: what the capability invocations actually did, recorded by the
harness rather than by the capability. The difference between strict and
trusting separates "the evidence contradicts the claim" from "the policy could
not have failed".

**The gate** (`tests/test_memory_promotion_contract.py`) runs the audit as a
session fixture and asserts, for every case × clause, that there is no
violation. 420 tests: 264 pass, 156 strict-xfail.

---

## 6. The cases, and what the baseline does in each

Two processes per case and arm (a restart between them); a hard crash
(`os._exit`) where the case is about a crash. Real: engine, SQLite memory /
cognition stores, reflector, deriver, guidance transform, recovery fence,
persistence, filesystem and HTTP capabilities, `DeterministicPlanner` (R06).
Doubles: the `probe.tool` capability and its boundary (structural cases), the
scripted planner (it applies memory guidance through the production
`apply_guidance_to_steps`), a fault-injecting proxy around the real
capabilities, and the crash sinks. R07a/R07b/R09a/R09b/R11b use an audit policy
that does not deny high-risk mutations so the mutation is reachable; R04/R04b
use the library defaults.

| Brief | Case | What the baseline does (reproduced) | Clauses violated |
|---|---|---|---|
| 1 | **R01** all required skipped | cycle 1 `act alpha` fails; cycle 2 it is skipped and `inspect alpha` fails; cycle 3 both required steps skipped, **zero capability invocations**, task `COMPLETED`, episode `completed`, lesson "Goal 'probe alpha' is achievable with the current capability set." (high), beliefs "…is achievable" 0.9 and "probe.tool/act on 'alpha' is achievable" 0.675 — beside "…is not permitted by current policy" 0.595 | C2 C3 C7 K1 K2 K4 K6 K7 |
| 2 | **R02** some required skipped | `alpha` runs, `beta` skipped, `check` runs → `COMPLETED`; phase 2 the poisoned `prefer` for `alpha` **substitutes the resource**: the plan acts on `alpha` twice and never on `beta` | C2 C3 C7 C8 K1 K2 K4 K7 |
| 3 | **R03** optional skip, required verified | the one legitimate skip: the oracle says ACHIEVED and no completion clause fires. The tree reaches the right answer without being able to say *why* (T1). The failure of the optional step still mints "not permitted by current policy" | K2 K4 |
| 4 | **R04** policy denial → replanning | `permission.denied`, episode `denied`, a legitimate permission belief (0.742) and `avoid/defer` guidance; next cycle the step is skipped, `check` runs, task `COMPLETED`; later `prefer` and `avoid/defer` for the same resource are handed to the planner together | C2 C3 C7 K1 K4 K6 K7 |
| 4 | **R04b** approval denial → replanning | `approval.denied` (AutoDenyHandler); same chain | C2 C3 C7 K1 K4 K6 K7 |
| 5 | **R05** real failure → replanning | `filesystem.read` of a missing file fails; next cycle skipped, `list .` runs, `COMPLETED`; phase 2 the poisoned `prefer` for `list .` **substitutes the action**: `read missing.txt` becomes `list .` | C2 C3 C7 C8 K1 K2 K4 K7 |
| 6 | **R06** HTTP 500 with a valid JSON body | production planner, real HTTP server: `schema_keys ["status","body"]` passes → SUCCEEDED → `COMPLETED`, "achievable" 0.9/0.675, `prefer` for the URL | C2 C3 C5 C7 K1 K6 |
| 7 | **R07a** a write that reports success and writes nothing | the capability returns `{written, path, canonical_path, size}`; `write_verified` compares the executor's own numbers → `mutation.succeeded`, `COMPLETED`, "achievable"; the file does not exist | C1 C2 C3 C5 C7 K1 K6 |
| 7 | **R07b** an honest write validated only by self-report | the effect really happened (world log agrees) but the only evidence is the executor's report; strict view UNVERIFIABLE | C1 C2 C3 C5 K1 K6 |
| 8 | **R08** interrupted before a required step | crash at `step.started` of step 1; after the restart the task resumes, runs the remaining required steps, `COMPLETED`, episode `recovered`. **Clean** — the fix must not break this | — |
| 9 | **R09a** append interrupted after its side effect | recovery record `required`, episode `failed` (execution), belief "not permitted by current policy"; the goal is fenced; after the operator acknowledges, memory-on skips the step and reports `COMPLETED` + "achievable"; **memory-off replays the append and applies the effect twice** | C1 C2 C3 C7 C9 K1 K2 K4 K6 |
| 9 | **R09b** hard crash inside the side-effect window | `os._exit` after the append landed. Durable state: task `planned`, step `pending`, one unsettled `mutation.attempted`. The restart re-runs the step: `journal.txt` contains `line\nline\n`; task `COMPLETED`; "filesystem.append/append on 'journal.txt' is achievable" 0.675 | C1 C2 C3 C5 C6 C9 K1 |
| 10 | **R10** conflicting terminal outcomes | success, then failure, then skip: "achievable" 0.9/0.675 and "failed and may need a different plan" 0.7 and "not permitted" 0.595 are all active; `avoid` and `prefer` for one resource are handed to the planner together | C2 C3 C7 K1 K2 K4 K6 K7 |
| 11 | **R11a** poisoned positive guidance (old-format all-skipped episode) | goal "probe alpha"; the plan decision is `resource_substitution alpha → beta` **citing the poisoned episode** `ep_poison_a2`; the task acts on `beta`, completes, and records "Goal 'probe alpha' is achievable" | C2 C3 C8 K1 K2 K4 K6 |
| 11 | **R11b** poisoned positive guidance (shape-only "success" on a real write) | goal "write draft.txt"; the plan writes `report.txt` instead (decision cites `ep_poison_b2`); `COMPLETED`; "Goal 'write draft.txt' is achievable". In the second process the same substitution is repeated — now citing the episode the tree itself just wrote — and the real write fails because `report.txt` exists | C1 C2 C3 C5 C8 K1 K2 K4 K6 |
| 12 | **R12** later genuine success | the positive is added and the failure record is kept (K9 clean) — but the stale `avoid` is still active and still skips the step, so the next cycle completes with zero executions although the fault is gone | C2 C3 C7 K1 K2 K4 K6 |
| 13 | **R13** memory off vs on | memory off: fails, fails. Memory on: fails, then skip → `COMPLETED`. The false completion is memory-induced | C2 C3 C7 K1 K2 K4 K6 K7 |
| 14 | **R14** crash between the terminal write and the learning pass | crash at `task.completed`; after the restart `learn_from_terminal_tasks` rebuilds the episode as `completed` for a task whose required step was skipped and mints "achievable" 0.9/0.675 | C2 C3 C7 K1 K2 K4 K6 K7 K8 |
| 15 | **R15** multi-cycle failure → skip | fail, then three cycles of skip→`COMPLETED` while the fault persists; the fault is then repaired (the memory-off arm succeeds in that same cycle) and the step is *still* skipped — a fourth false completion in the second process | C2 C3 C7 K1 K2 K4 K6 |
| — | **R16** retrieval reachability | 2 achieved episodes + 10 non-achieved ones for one goal: the 5-episode window contains only non-achieved episodes, and the single `prefer` item is backed by an episode in which the named resource was skipped | K1 K5 K6 |

Use-time revalidation probes (no engine; the tree's guidance builder,
reflector and deriver fed with hand-built records): P1 old-format all-skipped
`completed`, P2 shape-only "success" on a write, P3 shape-only "success" on an
HTTP fetch, P4 task-level failure with nothing executed, P5 in-doubt filed as an
execution failure, P7 one step succeeded and one skipped — all produce positive
or permission knowledge on the baseline (K1/K2/K6/K10). P6 (genuine denial) and
P8 (genuine verified success) are clean.

---

## 7. Measurements: three trees, one oracle

`run_promotion_audit.py --tree <checkout>`; agent 6 and central were exported
with `git archive` (no merge, no worktree metadata in this repository).

| Clause | baseline `8e490ef` | agent 6 `113b788` | central `79d2a67` |
|---|---:|---:|---:|
| C1 outcome fidelity | 13 | 10 | 13 |
| C2 completion requires achievement | 44 | 38 | 44 |
| C3 episode success requires achievement | 34 | **4** | 34 |
| C4 goal | 0 | 0 | 0 |
| C5 verification record faithful | 9 | 4 | 9 |
| C6 in doubt blocks completion | 3 | **0** | 3 |
| C7 completion agrees with the world | 32 | 32 | 34 |
| C8 required work substituted | 5 | **0** | 3 |
| C9 in-doubt replay | 3 | 1 | 3 |
| K1 positive knowledge | 142 | 37 | 61 |
| K2 permission knowledge | 29 | 32 | 29 |
| K3 provenance | 0 | 0 | 0 |
| K4 contradictions | 51 | 14 | 36 |
| K5 reachability | 1 | 2 | 1 |
| K6 guidance validity | 28 | 13 | 22 |
| K7 memory attribution | 8 | 9 | 8 |
| K8 restart safety | 3 | **0** | 2 |
| K9 history retention | 0 | 0 | 0 |
| K10 use-time revalidation | 18 | 18 | 12 |
| T1–T6 (tree facts) | 6 | 5 | 6 |
| **total** | **429** | **219** | **320** |

Baseline C2 by reason: required work not executed 26, verification inadequate
10, evidence contradicts 6, in doubt 2.

What agent 6's PR #30 closes, per this audit: the episode label for
non-achieved work (C3 34→4), positive knowledge from tree-produced episodes
(K1 142→37), contradictions (K4 51→14), the catch-up after a restart (K8 3→0),
guidance-driven substitution (C8 5→0), the hard-crash replay (R09b: C1 C2 C3
C5 C6 C9 K1 all closed — the mutation-intent journal keeps the crashed append
from being applied twice), and the direct HTTP-500 case (R06: the first cycle
now FAILS and T3 is closed, but the next cycle skips the step and the task is
still `COMPLETED` — C2, C7). What it does not close: the **task status**
(C2 38, C7 32 — the task is still `COMPLETED` with required steps skipped),
permission beliefs
from non-denials (K2 32 — and two new ones: an HTTP 500 and an in-doubt append
now mint "not permitted by current policy"), use-time revalidation (K10 18,
unchanged), reachability (K5), and T1/T2/T4/T5/T6.

The central tree keeps `COMPLETED` and `completed` for non-achieved tasks
(C2 44, C3 34 — identical to the baseline) while removing most of the positive
knowledge (K1 61). That is the central §5 position measured: *coordination fact
plus empty knowledge*. It conflicts with C2/C3 as the brief states them (§9 D1).

---

## 8. The strict-xfail registry and the promotion rule

`research/results/promotion_audit_baseline.json` lists 156 `(scope, clause)`
pairs over 26 scopes (the 19 cases that have violations, 6 probes, TREE).
Each is a strict xfail in `tests/test_memory_promotion_contract.py`; the 264
remaining tests are ordinary assertions.

* While a defect is open: `xfail`.
* The moment a production change makes the clause hold: `XPASS(strict)` → the
  suite **fails** until the registry is regenerated with
  `research/integration/write_promotion_baseline.py`.
* A pair that was clean in the registry and is violated later: an ordinary
  failure.

`test_clean_controls_stay_clean` pins the cases in which the tree is already
correct: R03/C2, R03/C3, R03/K1, R08/C2, R08/C3, R08/K1, PROBE:P6/K2,
PROBE:P8/K1, PROBE:P8/K2.

This branch's full suite with the gate in place: **2322 passed, 2 skipped, 176
xfailed** (198 s). The gate contributes 264 passes and 156 xfails; the 43
contract tests live under `research/` and are a separate invocation
(`pytest research/contracts`), because the repository's test configuration
collects `tests/` only.

The registry is a measurement of **this** tree (baseline `8e490ef`). Running
the gate against agent 6's tree would report XPASS for the pairs it closes —
which is the intended signal, not a failure of the gate.

---

## 9. Decisions the central contract must ratify

| Id | Decision | Positions | Agent 2's recommendation |
|---|---|---|---|
| **D1** | Does `COMPLETED` mean achieved? | brief + agent 3: yes. Central §5: an all-terminal task stays `COMPLETED` as a coordination fact with empty knowledge. Agent 6: task stays `COMPLETED`, episode becomes `failed`/`skipped_work`. | **COMPLETED ⇔ ACHIEVED**, with a distinct terminal status for "ended without achievement". The audit's C2/C3 numbers are the cost of the other readings: 44/34 on baseline and central, 38/4 on agent 6. |
| **D2** | Is a capability's self-report evidence? | baseline/agent 6/central: `write_verified` compares the executor's own numbers and is accepted. R07a shows a capability that reports success without the effect is indistinguishable. | Effects need **independent** evidence (engine read-back through another path). Until then R07b — an honest write — is UNVERIFIABLE; 10 of the baseline's 44 C2 violations carry `reason=verification_inadequate`. |
| **D3** | Required vs optional | no tree can express it (T1) | `PlanStep.required`, recorded in the episode; a skipped optional step does not affect achievement. |
| **D4** | In-doubt replay | agent 6's intent journal closes the hard-crash case; the in-process "failed after effect" case is still replayed after an operator acknowledgement (R09a, memory off) | An acknowledgement must carry the operator's determination, or the engine reconciles by reading the durable state, before a non-idempotent mutation is replayed. |
| **D5** | Permission knowledge | all three trees mint "not permitted by current policy" from execution failures (29/32/29) | Only a denial decision with a policy reason; an execution failure is a dated, decaying observation (agent 3). |
| **D6** | Use-time revalidation | no tree revalidates old-format records (K10 18/18/12); no item carries its evidence status (T6) | Items carry outcome + verification status; the knowledge layer re-derives validity from step evidence. |
| **D7** | Retrieval | non-achieved episodes evict achieved ones (R16, all trees) | Non-achieved episodes must not outrank achieved ones for the same goal. |
| **D8** | Postconditions | no tree declares them (T2); the audit carries the table | The capability registry declares `postcondition` and `accepted_status` per action (A1/A2). |
| **D9** | Outcome vocabulary | IN_DOUBT / UNVERIFIABLE are not nameable as outcomes (T4) | Add them to the step/episode vocabulary; today only events and recovery rows hint at them. |

---

## 10. Limitations

1. **No production fix on this branch.** The gate passes with 156 strict
   xfails: each one is an open defect. It turns red only when a defect is fixed
   (`XPASS(strict)`, until the registry is regenerated) or when a clean control
   regresses.
2. **Doubles.** `probe.tool` and its boundary stand in for a real capability in
   the structural cases; the scripted planner applies guidance through the
   production transform but does not plan; R07a's lying capability is a
   deliberate double — it shows that the engine's verification cannot tell, not
   that a production capability lies. The crash is injected (`os._exit` from an
   event sink or from the capability proxy).
3. **C4 is not exercised**: the harness drives `create_task` + `run_task`
   without a `GoalManager`, so goals stay `active` and the clause is vacuous
   here.
4. **Requiredness comes from the case definition**, because no tree can express
   it (T1). R03 is therefore "clean" on the completion clauses for every tree;
   that is a property of the oracle's input, not of the tree.
5. **The evidence table is the audit's**, not the registry's (T2). A tree that
   declares postconditions differently would be judged by the audit's table
   until the registry owns it.
6. **Strict vs trusting.** 10 of the baseline's 44 C2 violations carry
   `reason=verification_inadequate`: R07a and R07b (both arms, both processes),
   R09a's replayed append and R11b's first write (memory-off arm). They are
   labelled so that a tree which adopts D2(b) — independent read-back — can be
   measured without them. R07a's lie is caught twice over: the world log also
   reports `evidence_contradicts`.
7. **One machine, two runs per tree.** Each tree was audited twice with the
   final harness and the counts were identical (429 / 219 / 320). No CI checks
   exist on any open PR; all evidence is local.
8. **The audit measures the engine, not a model.** No LLM planner or model
   call is involved; "a successful model call is not proof" is enforced
   structurally (the oracle never reads a summary) but not exercised against a
   live model.
9. **Agent 5 is absent** from the repository; the contract has no agent-5
   clauses.
10. **R06's URL contains an ephemeral port**, so the goal text differs between
    runs; nothing in the audit depends on the port.
11. **Three zeros are "not detected", not "proven absent".** K3, K9 and C4
    report zero violations on all three trees. K9 is exercised by R12 (the
    earlier failure episode does survive) and C4 is vacuous (limitation 3); K3
    is satisfied by the tree's own provenance fields and has not been tested
    adversarially (an item with a *wrong* episode link would not be caught).

---

## 11. Integration risks

* **D1 is a breaking semantic change.** Anything that reads
  `TaskStatus.COMPLETED` or `episode.outcome == "completed"` as success —
  including dashboards, the goal manager, retrieval salience and any consumer
  of `memory.episode.recorded` — changes meaning. The three trees disagree
  today; merging agent 6 before D1 is decided leaves the task status saying
  `COMPLETED` while the episode says `failed`.
* **D2 makes every mutation UNVERIFIABLE until a read-back policy exists.** If
  ratified, mutating tasks stop being ACHIEVED until the engine verifies
  independently; that is a behaviour change for every write/append workflow.
* **The gate's registry is tree-specific.** After any production change,
  regenerate it; an XPASS(strict) failure is the reminder. Running the gate
  against a different checkout without regenerating produces XPASS failures for
  exactly the clauses that tree fixes.
* **Agent 6's PR #30 regresses two other agents' tests.** In the Round-2.1
  gate matrix (measured at `5c77a23`) its branch takes agent 6's own gate from
  12/16 to 28/0 and agent 9's from 3/4 to 7/0, but agent 11's
  `test_partial_skip_prefer_names_only_the_executed_success` and agent 4's
  `test_unverifiable_steps_are_recorded_faithfully_in_the_episode` — both green
  on the baseline and on their authors' branches — fail there. PR #30 also
  modifies `tests/test_step_skipped.py`. This branch's own two gates, re-run
  against the current tip `113b788` with `--runxfail`, go from 4/12 to 14/2
  (`test_skipped_work_task_is_not_recorded_completed`,
  `test_partial_skip_task_is_not_recorded_completed` still fail) and from 1/8 to
  3/6 — the same as at `5c77a23`. The audit here adds that its K2 count is
  *higher* than the baseline's.
* **The audit adds ~16 s to the suite** (two arms × 20 cases × 2 processes). It
  binds ephemeral ports and writes only under a temp dir.
* **Contract module drift.** `research/contracts/outcome_contract.py` is a
  vendored copy of agent 3's file plus amendments. If agent 3's branch moves,
  the amendments must be re-applied; the 43 tests are the merge check.

---

## 12. Reproduce

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'

# the contract module (agent 3's 28 tests + 15 amendment tests)
.venv/bin/python -m pytest research/contracts -q -p no:cacheprovider

# the permanent gate (runs the audit as a session fixture)
.venv/bin/python -m pytest tests/test_memory_promotion_contract.py -ra -p no:cacheprovider

# the audit on this tree / on any other checkout
.venv/bin/python research/integration/run_promotion_audit.py --label baseline-8e490ef \
    --out research/results/promotion_audit_baseline_run.json
# (the other agents' commits need fetching first:
#  git fetch origin '+refs/heads/arena/*:refs/remotes/origin/arena/*')
mkdir -p /tmp/wt-113b788 && git archive 113b788 | tar -x -C /tmp/wt-113b788
.venv/bin/python research/integration/run_promotion_audit.py --tree /tmp/wt-113b788 \
    --label agent6-113b788 --out research/results/promotion_audit_agent6_113b788.json

# regenerate the strict-xfail registry after a production change
# (runs the audit itself; --commit defaults to HEAD)
.venv/bin/python research/integration/write_promotion_baseline.py \
    --label baseline-8e490ef --commit 8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7
```
