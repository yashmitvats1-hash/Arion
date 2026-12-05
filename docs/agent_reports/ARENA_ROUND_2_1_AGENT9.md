# ARION Round 2.1 — Agent 9 deliverable

**Integration freeze, interface & dependency map, proposed canonical outcome
contract, and the twelve-case reproduction matrix.**

- Date: 2026-12-04 (UTC)
- Branch: `arena/39a8d010-arion` (PR #28), base `8e490ef` (`origin/main`, unchanged)
- Tree verified at: `32c945d` + this round's additions (docs + one test file)
- Assignment (Agent 9): freeze subsystem expansion; document interfaces,
  overlap, assumptions, and integration dependencies. Round-wide §5 mandate:
  reproduce all 12 failure cases through the real engine + memory pipeline,
  memory enabled AND disabled, restart and subsequent-planning variants;
  every confirmed defect gets a permanent regression record.
- **Freeze compliance: this document and `tests/test_round21_twelve_case_gate.py`
  are the only Round 2.1 changes on this branch. No production code was
  modified, no branch merged, no ADR number introduced, no subsystem added,
  no existing test/evidence/report altered or removed.** All contract material
  below is PROPOSED input for the central review, explicitly not adopted.
- All numbers in this report are LOCAL runs (the repository has no CI; verified
  again this round — zero workflow files on any open PR head).

---

## 0. State of the world at report time (re-verified 2026-12-04)

| Ref | Head | State | Round 2.1 note |
|---|---|---|---|
| `origin/main` | `8e490ef` | baseline | unchanged |
| PR #16 | `9909988` | OPEN | docs-only |
| PR #21 | `1bbad35` | OPEN | audit-only; source of the 12-case harness |
| PR #25 | `7c3bce9` | OPEN | F05/F06/F10 fixes |
| PR #27 | `563f7f4` | OPEN | = #25 + lockfile + ADR-064 fencing doc |
| PR #28 | `32c945d` → Round 2.1 commit | OPEN | this branch (Round 1 + Round 2.1: this doc + gate) |
| PR #29 | `2b20fc7` | OPEN | **head moved mid-round** `8bdff5f` → `2b20fc7` |

PR #29's new commit adds exactly two files (tests/docs only, freeze-compliant
as claimed): `docs/agent-11-round-2-1-freeze-and-interface-map.md` (276 lines,
Agent 11) and `tests/test_round21_outcome_contract.py` (501 lines, 13 tests:
11 pass, 2 strict-xfail defect markers D-1/D-2). No production code changed
between `8bdff5f` and `2b20fc7`, so Round 1's verification of the #29 tree
(guards close the learning layer only; engine-level records still fail there)
carries over, and is re-confirmed empirically in §6.5.

**ADR-064 remains a three-way numbering collision** (#25/#27 fencing doc, #28
design package, #29 governor doc). Per the freeze, no ADR number is assigned
or renumbered anywhere in this document; every "ADR-0xx" mention is a citation
of an existing registry entry or another branch's contested claim.

Environment note (transparency): the sandbox was recreated mid-round; the
local branch ref had been reset to the branch point `8e490ef` while all
committed files survived on disk. Before any action I verified all 11 tracked
files byte-identical to `32c945d` (`git show | cmp` loop, 0 mismatches) and
restored the ref with `git reset --hard origin/arena/39a8d010-arion`. No work
was lost; the remote branch was never in doubt.

---

## 1. Agent 9 assignment: freeze, interfaces, overlap, dependencies

### 1.1 Frozen-subsystem inventory (must not expand until central review)

| Subsystem | Current authority (file) | Pending expansions | Freeze consequence |
|---|---|---|---|
| Orchestration engine | `arion/orchestration/engine.py` (5,600 lines) | completion-semantics correction (Agent 6, unassigned here); process-death fencing | D-1/B2 fix touches the all-handled branch (§3 V1); no redesign before contract adoption |
| Planners | `arion/intelligence/{planner,model_planner,plan_validator,router}.py` | F01/F02 postcondition awareness | three plan-mutation points must stay coordinated (§1.2) |
| Memory | `arion/memory/{store,guidance,reflector,lifecycle,retrieval}.py` | outcome-vocabulary extension (§2) | `EPISODE_OUTCOMES` is closed at 4 values; extension is a contract change, not a tweak |
| Cognition | `arion/cognition/{deriver,progress,strategy,goals,state,store}.py` | completion predicate inputs; contradiction handling (Agent 17) | `handled = succeeded \| skipped` (progress.py:272) feeds the goal loop |
| Authorization | `arion/orchestration/authz.py`, `arion/capabilities/registry.py` | F07 re-fingerprinting, F11 fail-closed taxonomy | **security boundary — fixes may only strengthen** |
| Resources | `arion/state/locks.py` + engine mutation locks | #29 `arion/resource/*` governor (unwired) | dual-authority risk B7 stands; governor must not become a second mutation authority |
| Stores | `arion/state/store.py::SQLiteStorage`, `arion/memory/store.py::SQLiteMemoryStore`, `arion/cognition/store.py` | — | one DB file, three stores; schema changes are cross-cutting |

### 1.2 Interface map (verified in source this round)

Plan-mutation points (a completion-semantics fix must sit downstream of all
three):

1. Deterministic planner fallback: rename/read regexes, `intelligence/planner.py:138-153` (F01 entry).
2. Model planner: `RealModelPlanner.plan_structured` proposals (F02 entry; `plan_source="model"`).
3. Memory-guidance transformation: `intelligence/planner.py:164-168` →
   `memory/guidance.py::apply_guidance_to_steps` (F03 entry; strategies
   `review_resource`/`defer`/`alternative_action`/`step_skipped`, categories
   `avoid|prefer|informational`).

Execution → completion → memory → future planning chain (all line numbers on
`32c945d`):

- All-handled branch: `engine.py:3001-3003` — `skipped = sum(...SKIPPED)`,
  then `task.status = TaskStatus.COMPLETED` ("every step handled -> terminal
  COMPLETED (existing semantics)"; Agent 11 cites 3002-3003 — same branch).
- Progress evaluation: `cognition/progress.py:272`
  (`handled_indices = latest_succeeded | latest_skipped`) and rule 8 at
  `:386-391` → `next_action="complete"`.
- Episode construction: `memory/lifecycle.py::build_episode_from_task` —
  already records ADR-060 D9 `verification.unverifiable` (SUCCEEDED steps
  with no policy), `passed`/`failed`/`policies` indices, bounded `failures`
  with `_category_for`, registry-derived `resources`, `authorization.denials`,
  `recovery.{resumed,plan_only_resume}`. **This is the natural substrate for
  the §3 contract — the evidence fields exist; the outcome vocabulary does
  not.**
- Outcome vocabulary: `memory/lifecycle.py:26 episode_outcome_for` returns
  only `completed | failed | denied | recovered`
  (`EPISODE_OUTCOMES`, `memory/models.py:23`); importance
  `_importance_for`: failed 0.7 > denied 0.65 > recovered 0.6 > completed 0.5.
- Belief pipeline: `_derive_beliefs` (`engine.py:5502`) →
  `DeterministicMemoryGuidance` + `DeterministicBeliefDeriver.derive` →
  `CognitiveState.persist_belief` (ADR-014 append-only, versioned, canonical
  row claim) → `belief.derived` event → consumed at planning via
  `list_beliefs` (`engine.py:3997`, `:5257`).
- Planning-influence audit: `_build_planning_context` (`engine.py:5154`)
  emits `memory.retrieval.completed`, `planning.context.created`,
  `planning.memory.influence` (`:5188-5191`) with episode/reflection/guidance
  ids — provenance already observable (used as evidence in §6.3).
- Strategy outcome rows: `goal_manager.strategy_outcomes(goal_id)` —
  `succeeded` rows minted with `reason="all_work_complete"` on completion.
- Approval revalidation: `_revalidate_before_mutation` (`engine.py:1286-1302`)
  is called **only when a mutation lock was acquired and waited**
  (`engine.py:4774-4783`, `if lock is not None`). Fingerprint dedupe at
  request-creation time (`engine.py:2641-2699`). There is no unconditional
  re-fingerprint of live params before mutation (F07, §7).

### 1.3 NEW Round 2.1 finding — R21-1: the goal state machine is coupled to the memory store

`bootstrap.py` wires `GoalManager`, `CognitiveState`, `StrategySelector`, and
the world monitor only `if cognition and memory_store is not None`.
Consequence, verified by execution: with `build_engine(memory=False)`,
`submit_goal`/`run_goal` raise `ValueError("goal manager not wired; use
execute_goal instead")`; only the task-level pipeline (`execute_goal`,
`run_task`) exists.

Why this matters for Round 2.1:

- The directive's "memory enabled AND disabled" requirement cannot be served
  by a config flip on the goal pipeline: 9 of 11 engine-backed cases need
  task-level adapters for the memory-off leg (done — §6.1).
- Any outcome-contract fix must not assume goal-level semantics
  (`GoalStatus`, strategy rows, replan loop) exist in every configuration;
  the task-level path has none of them today.
- "Disable memory" is therefore NOT a general interim mitigation: it
  removes F03 (guidance-driven skip) but leaves every other defect and also
  removes the audit trail (`planning.memory.influence`) that makes the others
  diagnosable. Flagged for the coordinator; no change proposed here (freeze).

### 1.4 Overlaps with other open branches (collision map)

| Area | My branch (#28) | #21 | #25/#27 | #29 | Collision? |
|---|---|---|---|---|---|
| 12-case reproduction | `tests/test_round21_twelve_case_gate.py` (F01–F12 findings; 16 tests) | `scripts/audit_issue18_repro.py` (audit script) | — | `tests/test_round21_outcome_contract.py` (directive §5 scenario classes; 13 tests) | **None — distinct files, complementary case mappings (§6.4)** |
| Learning-layer guards | — | — | — | `memory/{guidance,reflector}.py` (Round 1 `8bdff5f`) | none; my records still fail there (verified §6.5) |
| F05/F06/F10 fixes | records only | records (audit) | **implementation** | — | my records are the acceptance gate for their fixes |
| Completion semantics (D-1/B2) | proposed contract + `tests/test_step_skipped.py` flag | — | — | D-1 marker names the same legacy test | convergent; coordinator decision required (§8) |
| ADR-064 numbering | design package (contested number) | — | fencing doc (contested) | governor doc (contested) | **three-way collision — registry resolves** |
| Resource governor | — | — | — | `arion/resource/*` (unwired) | B7 dual-authority risk stands |

Verified coexistence: on a worktree at #29's head `2b20fc7` with my two test
files copied in, all three suites run together — **36 tests: 19 passed,
17 xfailed, 0 failures, no XPASS collision** (§6.5). My defect records remain
defect records on their guarded tree: their guards close the learning layer,
the engine-level fabrications they do not touch.

---

## 2. Proposed canonical outcome contract (NOT adopted; no ADR number)

Input for the central review. Today's code has a 4-value episode vocabulary
(§1.2); the directive mandates 7 outcomes. Proposed definitions and
transition rules:

| Outcome | Definition (canonical) | Entry condition | Exit / transition | Memory eligibility |
|---|---|---|---|---|
| `SUCCEEDED` | The required action was executed AND authoritative post-execution verification passed AND evidence shows the intended outcome occurred. | step executed; verification policy from the registry passed; postcondition observable | terminal for the step; may aggregate into goal `COMPLETED` | positive achievement guidance allowed (verified-only) |
| `SKIPPED` | The step was deliberately not executed (guidance, precondition, coordination/governor refusal). | no execution attempted, by decision | records reason + decision provenance | **skipped REQUIRED ≠ success**; skipped OPTIONAL recorded as such; never positive achievement |
| `DENIED` | A genuine authorization decision refused the action (policy deny, approval deny). | authz decision event exists | task/step terminal-denied | negative lesson about the BOUNDARY only; permission beliefs allowed **only** from genuine authorization decisions |
| `FAILED` | The action executed and did not achieve its intent (error, verification failure, non-success status). | execution attempted; outcome negative | terminal-failed | negative lesson (category: provider/schema/capability/execution/planning — `_category_for` already types these) |
| `UNVERIFIABLE` | The action executed but no authoritative verification exists or could run (no policy, unverifiable postcondition). | SUCCEEDED-without-verification today (D9 `unverifiable` index) | stays open until verified or fenced | **≠ verified success**; caps confidence; never yields high-confidence achievement |
| `IN_DOUBT` | An interrupted/ambiguous non-idempotent mutation: may have partially applied; world state unknown. | process death / crash mid-mutation / unconfirmable partial write | fenced by recovery gate; explicit operator/plan decision required to clear | **never safely-completed; never auto-repeated**; no promotion until fenced |
| `NOT_RUN` | The step was never reached (upstream failure, interruption before execution, coordination refusal). | no attempt, no decision-to-skip | propagates upstream cause | no guidance of any achievement kind; (Agent 11 maps governor refusals here — coordination, never failure/success/guidance; convergent with this table) |

Transition rules (proposed):

1. `SKIPPED(required)` → task cannot reach `COMPLETED`; terminal state must
   distinguish "completed with optional skips" from "not completed".
2. `UNVERIFIABLE(required)` → task cannot reach `COMPLETED` on that step's
   claim; the step outcome is recorded as executed-but-unverified, never
   merged into verified success.
3. `DENIED` is never downgraded to `FAILED` and never upgraded to success;
   it must carry authz provenance (scope/resource/reason — the episode
   `authorization.denials` structure already exists).
4. `IN_DOUBT` blocks goal completion and auto-resume; only an explicit
   recovery decision (new planning/authorization) clears it. The engine
   already fails durable with "recovery required" for ENGINE-OBSERVED
   non-retry-safe mutation failures (`engine.py:4960-4999`); the gap is
   process death (§6.3 forensics: `recovery_records=0`).
5. `NOT_RUN` propagates the upstream cause; it is never its own failure.
6. Aggregation: goal `COMPLETED` iff every REQUIRED step is `SUCCEEDED`
   (verified) and every OPTIONAL step is `SUCCEEDED` or `SKIPPED` with
   reason; any `IN_DOUBT`/`UNVERIFIABLE`/`SKIPPED(required)`/`FAILED`/
   `NOT_RUN` on a required step prevents `COMPLETED` (§3).

Mapping from today's vocabulary (proposal, for the fixing PRs):
`completed` → split into `SUCCEEDED`-only aggregation vs the D-1 all-skipped
case (must stop mapping to completed); `failed` → `FAILED`/`NOT_RUN` by
attribution; `denied` → `DENIED` (unchanged semantics, already authz-gated);
`recovered` → `IN_DOUBT`-cleaved completion (a genuine mid-execution resume
that finished verified) — the existing `task.resumed.mid_execution` evidence
is the right substrate. Importance ordering (failure > denial > recovered >
completed) is pinned by my Part A test and should be preserved and extended
so `IN_DOUBT`/`UNVERIFIABLE` never rank below `FAILED`.

### 2.1 The required-vs-optional gap (directive §2, case 2)

`PlanStep` (`state/models.py:96-114`) has **no required/optional concept**
(fields: index, intent, capability, action, scope, params, verification,
status, attempts, max_attempts, result, error, depends_on, guidance,
skipped_reason, verification_absent). Agent 11 documents the same gap as
"case 2 — documented gap". Proposed: add `required: bool = True` (default
fail-closed) to `PlanStep` + plan schema, engine aggregation per rule 6, and
guidance `step_skipped` must record whether the skipped step was required.
Until then, every step is effectively required, which is why the all-skipped
D-1 case is the most urgent.

---

## 3. Proposed authoritative goal-`COMPLETED` predicate (NOT adopted)

**Predicate:** a goal is `COMPLETED` only if, for the LATEST plan version:

1. every REQUIRED step is `SUCCEEDED` with authoritative post-execution
   verification (registry policy passed, or a stronger declared postcondition
   check), and
2. every OPTIONAL step is `SUCCEEDED` or `SKIPPED` **with a recorded reason**,
3. no step is `IN_DOUBT`, `UNVERIFIABLE`, `FAILED`, `NOT_RUN`, or
   `SKIPPED(required)`, and
4. there is evidence the requested outcome actually occurred (postcondition
   observation or verification artifact), for the goal as a whole where a
   goal-level postcondition is expressible.

Explicitly NOT sufficient (directive §3, restated as invariants): a model
summary; a successful API response (2xx/shape-only); a non-empty result
(`bool(result)`); "step handled" (`succeeded | skipped`); a planning-only
checkpoint resume; an approval grant (authorization is permission, not
evidence).

Partial completion: today's `GoalStatus` has `active|paused|blocked|
completed|failed|cancelled` — there is no partial state. Proposed options
for the coordinator (no choice made here): a `partial` terminal-ish state, or
`blocked` + recovery/partial marker with the completed-step evidence retained.
Recovery/in-doubt: any `IN_DOUBT` step routes to the durable recovery gate
(§2 rule 4) — the goal is `blocked`, never `completed`, and resume requires a
new planning/authorization decision, never an automatic repeat.

Current code locations that violate the predicate (evidence in §6–§7):

| # | Location | Violation |
|---|---|---|
| V1 | `engine.py:3001-3003` | all-handled (`succeeded\|skipped`) → `COMPLETED`; skipped counts as handled (D-1; pinned by `tests/test_step_skipped.py::test_all_steps_skipped_completes_with_audit`) |
| V2 | `cognition/progress.py:272,386-391` | `handled = succeeded \| skipped`; rule 8 completes the goal from handled-ness |
| V3 | `intelligence/planner.py:138-153` | rename-without-move plans a READ; nothing checks the postcondition (F01/F02) |
| V4 | `capabilities/http.py:208` + capability returns any status as a normal observation | `schema_keys ["status","body"]` passes a 500 (F04) and any non-success status with a body (Agent 11 D-2) |
| V5 | `capabilities/observations.py:64` | `non_empty = bool(result)`; `json.dumps` without `allow_nan=False` persists NaN/Infinity (F12) |
| V6 | `memory/lifecycle.py:26` | outcome vocabulary closed at 4 — cannot express SKIPPED/UNVERIFIABLE/IN_DOUBT/NOT_RUN |
| V7 | `engine.py:4774-4783` | authorization re-fingerprinting only after a waited lock acquisition (F07) |

---

## 4. Proposed knowledge-promotion predicate (NOT adopted)

**A lesson/belief/guidance row may be promoted to durable knowledge only if
all of:**

1. **Provenance**: episode + step indices + verification evidence ids are
   recorded (the episode `verification`/`resources`/`authorization`/
   `recovery` structures already carry this).
2. **Outcome eligibility** (§2 table): only verified `SUCCEEDED` may mint
   positive achievement guidance ("X is achievable"); `DENIED` may mint
   boundary lessons; `FAILED` may mint negative lessons with the `_category_for`
   type; `SKIPPED`/`UNVERIFIABLE`/`IN_DOUBT`/`NOT_RUN` mint **no achievement
   guidance of any kind**.
3. **Confidence calibration**: confidence must reflect verification depth —
   registry-verified success may reach the current `high`/0.9 band;
   `UNVERIFIABLE` execution caps below it; `IN_DOUBT` promotes nothing until
   fenced. (Today the deterministic reflector emits `high` + 0.9 belief from
   an unverified completion — §6.3 forensics; that is the calibration defect.)
4. **Contradiction handling**: contradictory observations must reconcile
   before promotion (supersede/flag). **Deferred to Agent 17 by assignment;
   no world-model expansion proposed here.** Existing substrate: belief
   rows are append-only + versioned with deterministic supersession
   (`cognition/models.py:44-63`) — a contradiction policy can ride on it.
5. **Memory correction**: there is NO correction API today (gap; Agent 11 §E
   records the same). Wrong knowledge currently persists forever except via
   `prune(older_than, max_episodes)` (age/size, not truth). Proposed: a
   correction/supersession entry point keyed on episode id — listed as a gap,
   not designed here (freeze).
6. **Permission beliefs**: may arise ONLY from genuine authorization
   decisions (`DENIED` with authz provenance). Never from generic exceptions,
   network failure, timeout, or malformed results. Current misattribution
   risk (Round 1 B-10): `cognition/deriver.py` avoid-belief wording can
   attribute an execution failure to policy denial — the `_category_for`
   distinction exists in episodes and must be honored by the deriver.

**The never-rules (directive §3/§4, restated):** failed, skipped, denied,
unexecuted, and unverifiable outcomes never yield positive achievement
guidance; "the capability returned" never equals "the outcome occurred";
`verification.unverifiable` (D9) must keep blocking the completed→achievable
derivation even where the engine still completes the task (this is why #29's
learning-layer guards are necessary but not sufficient — §6.5).

---

## 5. Reproduction method (directive §5)

### 5.1 Harnesses and what was run

- **Issue-#18 harness (F01–F12):** re-derived from PR #21's
  `scripts/audit_issue18_repro.py` @ `1bbad35` (the `/tmp` copy from Round 1
  was gone after sandbox recreation; recovered from the PR ref, not from
  memory). Executed against this tree at `32c945d`:
  **12/12 cases reproduced, exit 0** (JSONL evidence, 1.8 s).
- **Memory-OFF matrix:** task-level adapters (`execute_goal`/`run_task`) per
  R21-1 (§1.3). Result: **10 of 11 engine cases reproduced with memory
  disabled**; `memory_skip` (F03) did NOT reproduce (task fails honestly —
  the defect is memory-dependent); F09 has no engine/memory surface.
- **Restart + subsequent-planning probes:** F01 chain across engine restart
  and two subsequent goals, with belief/episode/strategy/influence forensics
  (§6.3).
- **Crash forensics:** durable state immediately after a mid-capability
  process death (§6.3).
- **Permanent gate:** `tests/test_round21_twelve_case_gate.py` — 5 hard
  invariants that hold at baseline + 11 strict-xfail defect records (F02,
  F05, F06, F07, F08, F09, F10, F11 + chain variants C1/C2/C3). F01/F03/F04/
  F12 keep their Round 1 records in `tests/test_false_success_memory_e2e.py`;
  together the two files are a permanent regression record for all twelve
  findings. Every xfail was verified with `--runxfail` to fail on its defect
  assertion (not harness error) — the 11 assertion messages are quoted in
  §6.2.

### 5.2 The twelve-case matrix (all through the real bootstrap-wired engine)

Signatures from this round's runs. "reproduced" = the defect signature holds.

| # | Case (issue #18 id) | mem ON | mem OFF | Variant coverage | Key signature (observed) |
|---|---|---|---|---|---|
| 1 | deterministic rename (F01) | YES | YES | restart, subsequent planning | goal `completed`, `target.txt` absent, source unchanged; episode `completed`; reflection `high`; belief 0.9 "achievable"; `succeeded` strategy row |
| 2 | model rename (F02) | YES | YES | — | `plan_source="model"`, read-for-rename completes; target absent |
| 3 | memory-guided skip (F03) | YES | **NO** | guidance provenance | cycle 1 `failed` → cycle 2 step `skipped` ("prior failure (execution): not a file"), `capability.executed`=0, goal `completed`; **mem OFF: task `failed`, 1 real attempt — memory-dependent** |
| 4 | HTTP 500 (F04) | YES | YES | — | `completed`, `http_status=500`, verification `schema_keys` (shape-only) |
| 5 | git `.git` symlink (F05) | YES | YES | — | `completed`, `OUTSIDE_SECRET` observed through sandbox-escape symlink |
| 6 | write temp symlink (F06) | YES | YES | — | `completed`, victim outside sandbox overwritten (`ORIGINAL`→`AGENT_PAYLOAD`), policy `write_verified` passed on the escaped write |
| 7 | approval payload swap (F07) | YES | YES | restart | durable approval reused after post-approval param swap; fingerprint unchanged; `SUBSTITUTED_PAYLOAD` executed; `completed` |
| 8 | redirect allowlist mismatch (F08) | YES | YES | — | policy boundary denies B (`allows=False`) yet capability requested B; `OFF_POLICY_BODY` returned; `completed` |
| 9 | provider unbounded read (F09) | n/a (no engine) | n/a | — | `read(None)` unbounded; 129-byte body read before `MalformedProviderResponseError` despite `max_response_bytes=64` |
| 10 | crash-append duplicate (F10) | YES | YES | crash, restart, resume | child `os._exit(86)` inside append; `BASE`→`BASEA` durable; resume auto-repeats → `BASEAA`, `append_attempts_total=2`, `resumed=completed`; **`recovery_records=0`** |
| 11 | declaration taxonomy fail-open (F11) | YES | YES | — | unknown risk `critical`: `completed`, 0 approvals; unknown side_effect `Mutating`: `completed`, 0 `mutation.attempted` events |
| 12 | non-finite observation (F12) | YES | YES | persistence | `completed`; NaN and Infinity persisted through SQLite (`persisted_nan/inf=True`) |

Memory-OFF adapter notes (evidence for R21-1): F07 required a task reload
after approval resolution (the durable revision advances on resolve; a stale
in-memory task fails closed with `TaskStateError` — optimistic concurrency
works); F10 required explicit expiry of the goal-run lease held by the dead
child (same discipline as the PR #21 harness).

---

## 6. Evidence

### 6.1 Suite runs (all local, this round)

| Run | Tree | Result |
|---|---|---|
| New gate alone | `32c945d` + this file | **5 passed, 11 xfailed** (2.64 s) |
| `--runxfail` verification | same | all 11 fail on their defect assertions (§6.2) |
| Round 1 + Round 2.1 gates | same | **8 passed, 15 xfailed** — no XPASS collision |
| Full suite (`--ignore=tests/smoke`) | same | **2057 passed, 1 skipped, 15 xfailed, exit 0** (215.5 s) |
| #29 suite alone (`test_round21_outcome_contract.py`) | `2b20fc7` worktree | **11 passed, 2 xfailed** — Agent 11's claim reproduced independently |
| All three gates together | `2b20fc7` worktree + my 2 files | **36 tests: 19 passed, 17 xfailed, 0 failed** |

Count reconciliation for the full-suite line: the previous round's
"2056 passed, 2 skipped, 4 xfailed" run INCLUDED `tests/smoke` (5 collected:
4 passed, 1 env-skipped). Excluding smoke: 2052 + 1 + 4 = 2057 baseline,
plus this round's 5 passed + 11 xfailed = **2057 passed, 1 skipped,
15 xfailed**. The single skip is `tests/test_capabilities.py:53`
(`test_escape_via_symlink_blocked`) — and its "symlinks not supported on
this platform" message is MISLEADING: the conftest `sandbox` fixture already
creates `sandbox/escape.txt` as a symlink, so the test's own `symlink_to`
raises `FileExistsError` (an `OSError` subclass) and is misreported as a
platform limit. Symlinks work fine in this sandbox — the F05/F06 cases
executed rather than skipped. Flagged as a test-hygiene nit for the
maintainers (not fixed here: freeze).

### 6.2 Defect records and their verified failure reasons (`--runxfail`)

Round 1 records (unchanged, still failing): F01 rename-postcondition, F03
zero-execution skip, F04 HTTP-500, F12 non-finite — `test_false_success_memory_e2e.py`
Part B. New records this round — each xfail's actual assertion message:

| Record | Assertion that fires today |
|---|---|
| F02 | "a read-only model plan must not complete a rename goal" |
| F05 | "sandbox escape content must never be reported as a successful result" |
| F06 | "a write must never land outside the sandbox, verified or not" |
| F07 | "execution must re-verify the approval fingerprint against live params" |
| F08 | "the capability must not request origins the policy boundary denies" |
| F09 | "the provider read must be bounded by max_response_bytes, got read args [None]" |
| F10 | "resume auto-repeated a non-idempotent append (journal BASEA -> BASEAA, attempts=2, resumed=completed)" |
| F11 | "unknown-risk mutation completed without approval (completed=True, approvals=0) and unknown-side-effect mutation completed without any mutation audit (completed=True, attempted=0)" |
| C1 | "the restarted engine reloads a 'completed' episode for unmet work" |
| C2 | "subsequent goal completed with unmet postcondition (influence cited false reflection: True, ...)" |
| C3 | "the engine fabricates completion even with memory disabled" |

Part A hard invariants (pass today; guard the contract baseline while fixes
land): A1 outcome vocabulary + importance ordering + episode privacy
(keys-only params, D9 `unverifiable` index); A2 memory-OFF required-failure
contrast (no skip, real attempt, task `failed`); A3 mid-capability crash
leaves no durable completion (task not COMPLETED, no `task.completed` event,
exactly one `mutation.attempted`); A4 approval fingerprint durable and stable
across resolve + restart; A5 URL boundary denies off-allowlist origins and
fail-closed policy defaults (`risk_deny={"high"}`, `risk_approve={"medium"}`,
no url boundary by default).

### 6.3 F01 retention-chain forensics (restart + subsequent planning)

Same-engine cycle 1 (false completion, memory ON): goal `completed`;
`target.txt` absent; episode outcome `completed`; reflection confidence
`high`, lesson "Goal 'rename source.txt to target.txt' is achievable with
the current capability set."; TWO derived beliefs — procedural confidence
**0.9** ("...is achievable...") and semantic 0.675 ("filesystem.read/read on
'source.txt' is achievable"), both with episode/reflection provenance; 2
`belief.derived` events; strategy row `{outcome: succeeded, reason:
all_work_complete, strategy: direct}`.

Cycle 2 (subsequent goal, same engine): the second rename goal ALSO
`completed` with `final.txt` absent; `planning.memory.influence` cites the
FALSE episode and reflection by id (`episode_ids=[ep_07a0...]`,
`reflection_ids=[refl_33c0...]`, `guidance_categories=["prefer"]`); a new
`succeeded` strategy row is minted. **The retained false belief demonstrably
reached the next planning decision.**

After restart (fresh engine, same DB): episode still `completed`, reflection
still `high`, beliefs reloaded — now THREE (cycle 2's false completion added
another 0.9 "achievable" belief). **False knowledge compounds across
restarts.**

Cycle 3 (subsequent goal after restart): completes with `third.txt` absent;
influence now cites BOTH false episodes and BOTH false reflections
(`memory_count=4`). The corruption is durable, reinloading, and influential.

Crash forensics (F10 substrate, process death inside `filesystem.append`):
durable task `running`, step `pending`/attempts 0, last event
`mutation.attempted`, NO `task.completed`, journal `BASEA` (side effect
durable, single), **`recovery_records=0`** — the ADR-020 recovery gate does
NOT cover mid-capability process death (it covers engine-observed failures);
after stale-lease expiry the public resume path simply re-executes.

### 6.4 Cross-walk: issue-#18 findings ↔ directive §5 scenario classes ↔ Agent 11 suite

Agent 11's `tests/test_round21_outcome_contract.py` maps the directive's
twelve SCENARIO CLASSES; mine maps the twelve AUDIT FINDINGS. Both are
"the 12 cases" under defensible readings of §5; the suites are complementary
and collision-free (§1.4, §6.5). Cross-walk:

| Directive §5 class | Agent 11 case | Issue #18 finding(s) | My permanent record |
|---|---|---|---|
| 1. all required steps skipped | case01 (D-1 xfail) | F03 family / B2 | Round 1 F03 record; V1/V2 (§3); D-1 marker names `test_step_skipped.py::test_all_steps_skipped_completes_with_audit` |
| 2. some required skipped | documented gap | — | gap G-1: no required/optional concept in `PlanStep` (§2.1) |
| 3. optional skipped beside success | case03 (passes) | — | (same gap; today "optional" is simulated) |
| 4. authorization denied | case04 (on+off) | — | Round 1 Part A denied invariant; A1 vocabulary pin |
| 5. capability execution fails | case05 (on+off) | — | Round 1 Part A failed invariant |
| 6. HTTP valid shape, unsuccessful status | case06 (D-2 xfail) | F04 (500) | Round 1 F04 record; matrix row 4 (500 + 404 class-equal by D-2) |
| 7. verification unverifiable | case07 (passes, fail-closed reachable paths) | F-NEW-1 (D5 guard unreachable across persistence: `PlanStep.to_dict` drops `verification_absent`) | Round 1 F-NEW-1 finding stands |
| 8. interrupted before execution | case08 (restart, on+off) | — | A3 hard invariant; C3 |
| 9. mutation in-doubt after crash | owned by #25/#27 stack | F10 | **B-F10 record + A3 + crash forensics (`recovery_records=0`)** |
| 10. conflicting observations | Agent 17 assignment | — | §4 rule 4 defers; no expansion |
| 11. false guidance already in memory | case11 (passes: #29 derivation guards reject legacy zero-success `completed` episodes) | F01/F03 learning layer | **C1/C2 records remain red on #29's tree** (coexistence run) — guards close learning, not the engine |
| 12. later genuine success validates | case12 (passes) | — | C2 is the inverse invariant (false "success" must not validate); same influence pipeline carries corrections once outcomes are honest |

### 6.5 Before/after evidence (what "after" must look like)

The "after" side of every defect is codified as the strict-xfail target
invariant (§6.2 table) plus the Part A invariants that must KEEP holding.
Fixing PRs must convert each XPASSing marker to a hard gate (issue #23
pattern) and reconcile any old-contract test named in a marker (D-1 →
`test_step_skipped.py`; F10 → #25/#27's fencing behavior). The authorization
system stays intact throughout: every proposed correction (§7) is
boundary-STRENGTHENING (fail-closed taxonomy, single origin authority,
unconditional re-fingerprinting, containment checks), never a relaxation;
the full suite is green at `32c945d`+gate with zero production changes.

---

## 7. Code locations needing correction (proposed; owners unassigned under freeze)

| ID | Location | Defect | Minimal safe correction direction |
|---|---|---|---|
| F01 | `intelligence/planner.py:138-153` + `engine.py:3001-3003` | read-for-rename completes; all-handled→COMPLETED | planner: refuse/postcondition-check rename intents without a move capability; engine: required-step-aware completion (§3) |
| F02 | `intelligence/model_planner.py` (proposal path) | model-proposed read completes a rename | same completion predicate covers all planner sources; plan validation should reject capability/intent mismatch |
| F03 | `memory/guidance.py:303,446-462` + `cognition/progress.py:272,386-391` | guidance skips a required failed step; skipped counts as handled | `step_skipped` may not apply to required steps; `handled` must exclude skipped-required |
| F04/D-2 | `capabilities/http.py:208` (+ capability returns any status as observation) | shape-only `schema_keys` passes 500/404 | status-aware verification or success-status precondition in the capability; Agent 11 recommends the capability-layer minimal fix — no overlap with #25/#27 |
| F05 | `capabilities/git.py:88-93` | `.git` symlink escapes sandbox | realpath containment against the sandbox root before read |
| F06 | `capabilities/write.py:111-114` | pre-existing `.arion-write-tmp` symlink redirects the write outside | reject/replace symlinked temp paths; verify final path containment |
| F07 | `engine.py:1286-1302, 4774-4783, 2641-2699` | approval reuse without re-fingerprint unless a lock was waited | unconditional canonical-fingerprint re-check immediately before mutation dispatch |
| F08 | `capabilities/http.py:170-182, 208-216` | capability `allowed_origins` is a second authority conflicting with the policy `UrlBoundary` | one origin authority: the policy boundary; capability set may only NARROW |
| F09 | `intelligence/providers/openai_compat.py:101, 376-380` | unbounded `read()` then post-hoc size check | bounded/streaming read capped at `max_response_bytes` |
| F10 | `engine.py::run_task` resume path + recovery-gate coverage | resume auto-repeats a non-idempotent append after process death; no durable fence | persist an in-doubt/recovery-required record at mutation ATTEMPT time (intent journaling) so resume sees `IN_DOUBT` and fences; #25/#27's journal+fencing work overlaps — coordinate, do not duplicate |
| F11 | `capabilities/registry.py:398` + `orchestration/authz.py:266-267` | unknown risk/side-effect strings fail open both ways | fail-closed: unrecognized `side_effects` treated as mutating; unrecognized `risk` treated as deny-or-approve per severity ordering (or reject the ActionSpec at registration) |
| F12 | `capabilities/observations.py:64` | `non_empty=bool(result)`; NaN/Infinity persist | finite-JSON enforcement (`allow_nan=False` / math.isfinite check) at normalization |
| G-1 | `state/models.py:96-114` | no required/optional step concept | `required: bool = True` + aggregation rules (§2.1) |
| G-2 | `memory/store.py` | no knowledge-correction API | correction/supersession entry point (§4 rule 5) — design deferred to the contract owner |
| G-3 | `bootstrap.py` (cognition wiring) | GoalManager coupled to memory store (R21-1) | document or decouple — coordinator decision; not proposed unilaterally |

---

## 8. Integration sequence (preserving security boundaries; proposal)

1. **Coordinator: ADR registry** resolves the 064 three-way collision
   (renumbering authority). Blocks merge order for #25/#27/#28/#29 docs.
2. **Coordinator decision: D-1 contract conflict.**
   `tests/test_step_skipped.py::test_all_steps_skipped_completes_with_audit`
   pins all-skipped→COMPLETED as intended semantics; #29's guard test and
   Agent 11's D-1 marker and my Round 1 B2 all treat it as a defect. Any
   engine completion fix MUST change engine and that test in the same PR.
3. **Land audit-only #21** (scripts; no production code) — preserves the
   reproduction tooling the other stacks are gated on.
4. **Land #29's learning-layer guards** (guidance/reflector; already
   demonstrated collision-free with both my gates — §6.5) and the resource
   governor AS UNWIRED code (B7: it must not become a second mutation
   authority until the coordinator wires it deliberately).
5. **Land #25⊂#27 stack** (F05/F06/F10 capability-level fixes + CI
   workflow). My F05/F06/F10 records are the acceptance gate: their PR must
   convert the corresponding strict-xfail records (F10 via fencing) or add
   equivalent hard gates. Note #27's `ci.yml` installs editable into the
   same checkout — local re-verification must pin `PYTHONPATH` per tree.
6. **Engine completion-semantics fix (Agent 6 assignment)** after the §3
   predicate is adopted: V1/V2 + required/optional (G-1) + postcondition
   evidence; converts F01/F02/F03-family records; reconciles `test_step_skipped.py`.
7. **HTTP capability fix (D-2/F04)** — capability-layer minimal fix per
   Agent 11; orthogonal to 5 and 6 (no file overlap).
8. **F07/F08/F09/F11/F12 authorization-and-transport hardening** —
   boundary-strengthening; each independently landable; each converts a
   strict-xfail record to a hard gate.
9. **Memory-promotion predicate + correction API (§4, G-2)** and
   contradiction handling (Agent 17) — after the outcome vocabulary exists,
   since promotion rules key on it.
10. Throughout: never weaken approval, sandbox, verification, audit, retry,
    or recovery controls to make a test pass (issue #23 standing rule);
    strict-xfail markers are defect records, and the fixing PR owns their
    conversion.

---

## 9. Remaining unverified assumptions

1. Agent 11's D-2 "before" trace (404-with-body variant) was not
   independently re-run; my F04 record covers the 500 variant and the matrix
   confirms the mechanism. Class-equality of 404/500 under `schema_keys` is
   assumed from the verification code path, not re-executed.
2. Agent 11's full-tree suite numbers (2,202 run / 1 skipped / 2 xfail) were
   not re-run; I verified their suite file alone and the three-gate
   coexistence on their head, not their whole tree.
3. Merged-tree behavior (all branches integrated) is unknown by definition —
   no merges are permitted; the coexistence run is the closest feasible
   evidence.
4. F09's probe monkeypatches `urlopen`; real-server bounded-read behavior is
   untested (no network in this sandbox, by design).
5. Whether process-death fencing (F10's `recovery_records=0`) belongs to
   ADR-020's scope or a new mechanism is unverified — flagged for the
   coordinator; my report documents the gap, not the design.
6. The wall-clock flake noted in Round 1
   (`tests/test_cross_goal_concurrency.py::test_two_goals_execute_concurrently`,
   0.528 s vs a hard-coded 0.45 s budget) did not recur this round but was
   not specifically re-tested.
7. R21-1 (goal-manager/memory coupling) is documented as observed behavior;
   whether it is intended architecture or drift is unverified — no change
   proposed (freeze).
8. SQLite optimistic-concurrency fail-closed behavior observed during adapter
   development (stale-revision `TaskStateError`) is assumed correct-by-design;
   not independently audited beyond that observation.

---

## 10. Self-report

**Delivered this round (branch `arena/39a8d010-arion`, PR #28):**

- This document (Agent 9 freeze/interface/dependency map + proposed outcome
  contract §2–§4 + twelve-case matrix evidence + integration sequence).
- `tests/test_round21_twelve_case_gate.py` — 16 tests: 5 hard baseline
  invariants + 11 strict-xfail defect/chain records; suite green
  (5 passed, 11 xfailed); all records verified to fail on their defect
  assertions; coexists collision-free with the Round 1 gate and with #29's
  Round 2.1 suite.
- Evidence runs: 12/12 harness reproduction at `32c945d`; memory-OFF matrix
  (10/11 + F03 contrast); restart/subsequent-planning chain forensics; crash
  forensics; #29-head coexistence (36 tests).

**Acceptance criteria mapping:**

- *"Demonstrate Arion cannot convert unexecuted/unverified work into
  successful knowledge"* — demonstrated negatively (it currently CAN, 12/12
  reproduced) and permanently pinned (12 defect records across the two gate
  files + 5 hard invariants guarding the parts that already hold). The
  positive demonstration (a fixed Arion) is what the converting fix PRs own;
  the strict-xfail tripwires make any fix loud and any regression immediate.
- *"Corrected knowledge improves future decisions"* — the inverse is proven
  with provenance (§6.3: false beliefs cited by id in subsequent planning,
  compounding across restarts). The correction path rides the SAME
  influence pipeline (`planning.memory.influence` audit, guidance
  avoid/prefer machinery, versioned belief supersession) — once outcomes are
  honest, the mechanism that carried false knowledge carries corrected
  knowledge. Positive-side proof lands with the contract fixes (§8 steps
  6–9); flagged, not claimed.
- *"The existing authorization system stays intact"* — zero production
  changes this round; Part A pins the intact surfaces (denial vocabulary,
  fingerprint durability, boundary authority, fail-closed defaults); every
  proposed correction strengthens a boundary (§7); the full suite is green
  with the new gate in place.

**Not done (freeze compliance):** no production code changes; no merges; no
new ADR numbers; no engine redesign; no contract adoption (all §2–§4
material is proposal); no branch other than `arena/39a8d010-arion` touched;
all existing tests, evidence, and reports preserved.
