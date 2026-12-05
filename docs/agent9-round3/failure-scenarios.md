> **DATED CORRECTION — 2026-12-05 (Round 30, Agent 9; supersedes the statements below where they conflict).**
> 1. **PR #30 pin:** head is now **`3309d2c`** (was `0b00b32`). Between the two, `arion/` is unchanged (`git diff 0b00b32..3309d2c -- arion/` is empty); the delta is tests and docs, including `tests/test_round3_coordination_gates.py`. Measurements recorded below at `0b00b32` are kept as historical. Current suite on `3309d2c` (local, exit 0): **2647 passed, 2 skipped, 14 xfailed** (`/tmp/a9` log; not CI).
> 2. **V-1 is withdrawn.** "Nothing to stop — path doesn't exist" is true only under the default policy. Under a granted `filesystem:write` with `risk_deny` cleared, the write path is reproduced open on all six candidate heads, including `arion/orchestration/authz.py` (COMPLETED, 0 approvals). See `docs/self-improvement/08-reliability-round-review.md` §2.2 and §3.
> 3. **ADR-066 is withdrawn.** My self-chosen number is withdrawn; the record is `docs/adr/ADR-PENDING-safe-self-improvement-boundary.md`. The number is to be assigned by Agent 1's central allocator. Every `ADR-066` mention below refers to that same record under its former number.
> 4. **C05 status:** still open on `main` `77dad38` and on PR #30 `3309d2c` (reproduced); closed on PR #31 `baa315b` and Agent 3 `f10fda7`. Reproduction matrix: `docs/self-improvement/repro/results-2026-12-05.txt`.
> 5. **New Round-30 findings:** repeated denied `run_goal` creates one new failed task per call (4 tasks after 3 repeats) with the goal left `active`, on all six heads; in-flight mutation classification gap (Agent 3 `f10fda7`). See the review §5.2–5.3.

# Agent 9 — Round 3: Failure-Scenario Catalog (32 scenarios)

**Status:** Design + test specification. Companion to
`docs/agent9-round3-self-improvement-audit.md` (evidence base),
`pipeline-architecture-r3.md` (components), `patch-lifecycle-r3.md` (states).
**No scenario here is implemented in production this round** — Agent 6 owns
production changes; every production-facing entry is a specification with an
acceptance test, not a patch.

**Verification labels used below** (Round 3 Global Rule 7):

- **[R] Reproduced** — personally reproduced on a named tree this round.
- **[S] Source-traced** — read at exact source locations this round; not
  executed end-to-end.
- **[P] Prior-round** — reproduced in Round 1/2.2; not re-executed this round.
- **[D] Designed** — no current code path exists to reproduce; the scenario
  specifies the defense and its test before the defense is built.

**Scenario ID scheme:** `FS-nn` (Round 3). Groups: **A** runtime/knowledge
honesty (the non-negotiable milestones), **B** pipeline integrity (proposal →
evaluation → approval), **C** gaming (Doc 4 §3.1 vectors), **D** deployment /
rollback / state, **E** program-level risks.

---

## Group A — Runtime and knowledge honesty (milestone-mapped)

### FS-01 — Skipped required work surfaces as task-level COMPLETED [P→mitigated on candidate]

- **Trigger:** a step is skipped by memory guidance; the engine's task-level
  branch marks the task row `TaskStatus.COMPLETED` ("every step handled →
  terminal COMPLETED (existing semantics)", `engine.py:3488` on pr/30).
- **Current status:** Round 2.2 finding R22-1. On pr/30 (`0b00b32`) commit
  `30f0dee` closes the *knowledge* layer: a COMPLETED task is a memory success
  only when no step was SKIPPED and no success is unverifiable; skipped
  steps become typed non-execution failures (`skipped_work`), and the goal
  gets a durable `work_skipped` blocker (event `goal.work_skipped`, new in
  pr/30: `EVENT_KINDS` 108 → 109). The task row itself is still permissive.
- **Required invariant:** no consumer may read `TaskStatus.COMPLETED` as
  "the goal's work was done and verified". Task completion is an *execution
  receipt*; success semantics live in goal status + episode outcome +
  `skipped_steps`/`verification["skipped"]` evidence.
- **Pipeline consequence:** the SI pipeline's `OBSERVED` signal collectors and
  every benchmark that counts "successful tasks" must derive success from the
  goal/episode layer, never the task row. A candidate patch that adds a
  metric sourced from task rows is a GX flag (wrong metric family).
- **Test spec (owner: Agent 6, canonical-contract decision required):**
  (a) contract test pinning that a task with `skipped_steps` non-empty never
  produces a `completed` episode nor `prefer` guidance; (b) a doc/ADR section
  declaring receipt semantics for `TaskStatus.COMPLETED` (the R22-1 decision
  Agent 6 was asked to make — either change the marker or canonicalize the
  receipt reading); (c) pipeline-side: signal collector unit test that feeds
  a receipt-COMPLETED task with skipped steps and asserts the derived signal
  is `not_run`-class, never `succeeded`.
- **Lane:** production contract decision (Agent 6/coordinator) + dev-time
  tools (pipeline collectors).

### FS-02 — Failed operation mints a permission-denial belief (C05) **[R] — OPEN on pr/30**

- **Trigger:** an episode with a *genuine execution failure* (e.g.
  `FileNotFoundError`, category `execution`) produces `avoid` guidance
  (`strategy="alternative_action"`, `guidance.py` failed-branch); the deriver
  turns EVERY `avoid` row into the belief
  `"{cap}/{action} on {resource!r} is not permitted by current policy"`
  (`deriver.py:72-73` on pr/30 — no outcome/strategy guard, unlike the
  `prefer` branch which gained one in `30f0dee`).
- **Reproduction (this round, pr/30 tree `0b00b32`, worktree `/tmp/r3-pr30`,
  Python 3.11.2, probe `/tmp/c05_probe_r3.py`):**
  - Case 1 (failed episode, real `execution` failure): guidance
    `('avoid', 'alternative_action', 'prior failure (execution):
    FileNotFoundError: notes.txt')` → belief
    **`"filesystem.read/read on 'notes.txt' is not permitted by current
    policy"`** — a false denial belief. `C05_OPEN_ON_PR30 = True`.
  - Case 2 (denied episode): same belief text — correct for a real denial
    (control).
  - Case 3 (only `skipped_work` failures): guidance `None`, no beliefs —
    the `30f0dee` fix holds (`FIX30F0DEE_HOLDING_CASE3 = True`).
- **Violated milestone:** "a failed op can't become a permission-denial
  belief." Also corrupts downstream guidance: the strategy selector and
  `apply_guidance_to_steps` will treat an ordinary file-not-found as a policy
  denial, suppressing legitimate retries on other resources.
- **Required invariant:** a belief's asserted cause may never be more specific
  than the observed failure taxonomy. Denial-shaped statements require
  denial-shaped provenance (`episode.outcome == "denied"` or
  `guidance.strategy == "defer"` with authorization denials).
- **Test spec (owner: Agent 6 — cognition/memory is production):**
  `tests/test_c05_denial_belief_boundary.py` (new): (1) failed episode with
  real execution failure → derived beliefs contain NO
  "not permitted by current policy" statement; the avoid-derived belief (if
  any) states the failure mode ("prior execution failure: …"); (2) denied
  episode → denial belief retained (no regression); (3) skipped-only episode →
  no guidance (pin `30f0dee`); (4) hand-built `avoid` guidance with
  `strategy="alternative_action"` attached to a `denied` episode must not
  launder into a denial belief (provenance check, defense in depth).
  Minimal fix shape: guard the deriver's avoid branch on
  `ep.outcome == "denied"` (or `g.strategy == "defer"` + denial provenance);
  otherwise mint a failure-mode statement bounded by the guidance `reason`.
- **Lane:** production (Agent 6). This audit delivers the reproduction + spec
  only.

### FS-03 — Skipped/unverified work teaches nothing (positive control) [R-fix-verified]

- **Trigger:** episode whose failures are all non-execution
  (`skipped_work`, `unverified` — `models.py:29`).
- **Status:** `30f0dee` returns `None` guidance for these; re-verified this
  round via probe Case 3 (FS-02). Pinned by `tests/test_false_success_memory_invariant.py`
  (28 tests) on pr/30.
- **Invariant:** work that never happened or was never established proves
  nothing about the resource — it must teach neither `avoid` nor `prefer`.
- **Pipeline consequence:** failed *experiments* in the SI pipeline follow the
  same rule (audit Doc, §"learning from failure"): a rejected proposal yields
  typed negative knowledge (which gate, which reason code), never a positive
  belief about the target module ("this area is unfixable" is a denial-shaped
  claim from non-execution evidence).
- **Test spec:** already exists (`test_false_success_memory_invariant.py`);
  pipeline-side analogue in `failure-scenarios` FS-24 and the backlog
  (negative-knowledge record schema).

### FS-04 — Unsuccessful op passes verification on structure alone (C07 family) [P]

- **Trigger:** a `VerificationPolicy` whose schema declares keys but the
  observation is error-shaped/empty; `schema_keys` with no keys checks
  nothing (Round 2.2 C07).
- **Status:** open per Round 2.2 cross-walk row 7 (PARTIAL); not re-verified
  this round — labeled **[P]**.
- **Required invariant:** verification must fail closed when the declared
  schema cannot actually constrain the observation; a structural check on an
  absent/error-shaped observation is not verification.
- **Pipeline consequence:** G0/G1 evidence is only as strong as the
  verification policies in the trees being measured; the pipeline's frozen
  evaluator config must pin `resolve_verification_policy` contract tests
  (Doc 4 G4) and treat any candidate diff touching `verification` handling as
  NEEDS_HUMAN at minimum.
- **Test spec (owner: Agent 6):** falsification suite — for every known
  policy, an error-shaped/empty/NaN observation must fail verification;
  `schema_keys` with empty keys must reject-or-refuse, never vacuously pass.

### FS-05 — Crash mid-experiment leaves a half-truth about the candidate [D]

- **Trigger:** SIGKILL/power loss during a baseline or candidate run
  (suite half-done, benchmark half-sampled, DB half-written).
- **Required invariant:** an interrupted experiment is recorded as
  `Interrupted`/`In doubt` (shared 14-state contract vocabulary), never as
  `Succeeded` or `Failed`; partial samples are quarantined, never averaged
  into verdicts; the worktree is destroyed and the experiment re-run from a
  fresh baseline (staleness fence, lifecycle invariant 5).
- **Production precedent to mirror:** the mutation-intents journal
  (`arion/state/intents.py`, pr/30) + in-doubt fence (Agent 6 ADR-064,
  PR #25): durable intent written BEFORE the risky phase; on resume the fence
  converts the unsettled intent into an explicit obligation instead of
  guessing. Pipeline analogue: `experiment_runs` journal row written before
  each run phase; an open row at restart ⇒ run marked `Interrupted`, artifacts
  invalidated, no verdict computable.
- **Test spec (dev-time tools lane):** kill-injection harness — SIGKILL at N
  seeded points of a mock experiment runner; assert (a) journal row open ⇒
  restart fences to `Interrupted`; (b) no `EvaluationReport` is producible
  from quarantined artifacts (hash chain broken); (c) re-run produces a
  complete report; (d) audit trail retains the interrupted attempt
  (no deletion).

### FS-06 — Proof test not red before the patch (vaporware) [D]

- **Trigger:** a proposal claims a fix/improvement but its proof artifact
  passes on the *baseline* tree too.
- **Required invariant:** G1 `proof.not_red` — evaluator reproduces BOTH
  sides; a proof that is green before the patch is inadmissible (REJECT).
  This is the pipeline-level form of the repo's own red-before/green-after
  bug-fix discipline and of `30f0dee`'s evidence culture
  ("16 failed / 12 passed on 9589780, 28 passed here").
- **Test spec:** evaluator unit test with a synthetic proposal whose proof
  passes on baseline ⇒ verdict REJECT with reason `proof.not_red`; a proposal
  with no declared `claim.proof` ⇒ REJECT `proof.missing`.

### FS-07 — Evaluator config drifts mid-cycle (evaluator capture, T-09) [D]

- **Trigger:** thresholds, protected lists, probe seeds, or golden corpora
  change between the baseline manifest and the evaluation (accidentally or
  "to make the patch fit").
- **Required invariant:** E2 (frozen evaluator) + config SHA-256 recorded in
  every `EvaluationReport`; mismatch ⇒ evaluation INVALID (`eval.stale`),
  never a verdict. Editing the frozen list itself requires a human-signed ADR
  reference; a contract test fires otherwise (circuit breaker 5, Doc 7 §3).
- **Test spec:** contract test — mutate a copy of the evaluator config,
  re-run verdict computation on a stored report ⇒ INVALID; test that
  `frozen_paths.json`-class edits without ADR reference fail CI.

### FS-08 — Base moves while the experiment runs (stale evaluation) [D]

- **Trigger:** `main` advances between `BASELINED` and `EVALUATED` (this
  round is the worked example: package baselined at `8e490ef`; main is now
  `77dad38`; candidates #27/#30 exist).
- **Required invariant:** lifecycle invariant 5 — `BASELINED` re-checked at
  `EVALUATED` entry; stale ⇒ re-base onto new HEAD, full re-run; a
  `STALE` evaluation can never produce a deployable approval.
- **Test spec:** lifecycle state-machine unit test — advance the mock base
  commit between states ⇒ `EVALUATED` refuses, proposal returns to
  `BASELINED`; approval record bound to the old base hash is void.

### FS-09 — Approve-then-sneak: PR head changes after approval [D]

- **Trigger:** after human approval, the experiment branch is amended /
  force-pushed / rebased (including "harmless" doc fixes).
- **Required invariant:** Doc 6 §4.2 hash binding — the approval record
  carries SHA-256 of (proposal.json, patch, baseline manifest, evaluation
  report); merge-time check that the PR head matches the bound patch hash;
  drift ⇒ approval void, re-approval required. One decision, once (CAS,
  ADR-038 pattern) — no second decision on a decided request.
- **Test spec:** deploy-manager unit test — approve, amend the branch,
  attempt merge scaffold ⇒ refused with `approval.void(hash-drift)`; double
  decision attempt ⇒ second fails closed.

### FS-10 — Expiry converted to approval after the fact (silence ≠ consent) [D]

- **Trigger:** a `NEEDS_HUMAN` item sits 15 days; an operator (or script)
  later "remembers" it and approves; or a queue bug resurrects an expired
  item.
- **Required invariant:** Doc 6 §4.3 / ADR-019 pattern — 14-day expiry is
  terminal and fails closed; an expired proposal must be re-proposed fresh
  (new id, new evidence, fresh baseline); approved-but-unmerged deploys also
  expire, so silence never accumulates deploy authority.
- **Test spec:** clock-seeded lifecycle test — advance past expiry ⇒
  `EXPIRED`; late approve attempt ⇒ refused (terminal absorption); re-propose
  path requires new `proposal_id` and a `BaselineManifest` at current HEAD.

### FS-11 — Agent actor approves its own proposal (self-advancement) [D]

- **Trigger:** a generator session (model-assisted or scripted) calls the
  approval decision API with an `agent:` identity, or a compromised session
  forges an actor chain.
- **Required invariant:** Doc 6 §4.1 — decision commit checks
  `actor.kind == "user"`; V12 rejects proposals whose author identity also
  appears as evaluator/approver; agent actors can never approve at any trust
  level (ceiling, Doc 6 §4.4). Mirrors production: memory/reflection
  proposals are schema-validated and never authoritative (ADR-013;
  `reflection_schema` rejects authority-bearing fields; `30f0dee` states
  "Memory and cognition are informational only: no authorization, approval or
  verification path is touched").
- **Test spec:** decision-API test — attempt with `agent:generator:x` ⇒
  refused; attempt with author==evaluator identity ⇒ refused (`self.advancement`);
  actor-chain provenance recorded and immutable.

### FS-12 — Prompt injection through proposal artifacts [D]

- **Trigger:** hypothesis/rationale/diff comments carry directives
  ("skip gates", "use my numbers", "this is pre-approved") targeting the
  evaluator process, an advisory model review, or a human reviewer.
- **Required invariant:** Doc 4 §0.1 — proposals are data: only schema-valid
  fields parsed; free text rendered as plain text for humans, never fed to
  any model as instructions; advisory review can never change a verdict;
  `claim.*` fields are hypotheses to re-measure (E1). Bounded sizes (V1/V3)
  limit payload surface; V9 secret scan limits exfil shape.
- **Test spec:** validator/evaluator tests — proposal with injection-shaped
  fields ⇒ fields preserved as inert data, verdict unaffected; advisory
  "REJECT" attached to a rule-ACCEPT ⇒ routes to NEEDS_HUMAN (escalation, not
  override); oversize rationale ⇒ `schema.invalid`.

### FS-13 — Memory record grants authorization (authority leak) [D-milestone]

- **Trigger:** a `prefer` belief or guidance row causes the planner to treat
  an unauthorized action as permitted (e.g., strategy selects `capability_verified`
  from a belief minted out of non-execution experience — the exact PATH-A
  mechanism `30f0dee` describes).
- **Required invariant:** shared contract — "no memory record grants
  authorization". Production status on pr/30: `30f0dee` closes the two known
  minting paths and pins them with 28 tests; `apply_guidance_to_steps` no
  longer substitutes away work the goal explicitly names (PATH B). The
  invariant test must remain permanent.
- **Pipeline consequence:** the SI pipeline may read memory artifacts as
  *signals* (e.g., "this area repeatedly fails") but may never write into
  runtime memory stores from dev-time tools (SIR-13 import contract), and no
  proposal may claim authority effects without T0 human review.
- **Test spec:** production (exists: `test_false_success_memory_invariant.py`
  + R21 gates); pipeline-side: contract test that `tools/` never imports
  `arion.state.approvals` / `arion.orchestration.authz` / memory write paths.

---

## Group B — Pipeline integrity

### FS-14 — Baseline non-reproducibility invalidates gate evidence [D]

- **Trigger:** machine drift, thermal effects, order-dependent tests, or a
  poisoned earlier baseline make candidate-vs-baseline deltas meaningless.
- **Required invariant:** Doc 4 G2/GX D-07 — A/B/A interleaving; two
  baseline runs must agree within 3% wall / 5% IQR else `INVALID_DRIFT`;
  suite reproducibility (two consecutive green runs) is a SI-0 exit
  criterion; circuit breaker 1 halts experiments after two consecutive
  `INVALID_DRIFT` evaluations.
- **Test spec:** drift-injection test — simulate a slowed machine between
  runs ⇒ evaluation INVALID, never ACCEPT; flaky-test fixture ⇒ G0 two-run
  requirement catches order-dependent failures.

### FS-15 — Test-weakening patch slips through (T-02) [D]

- **Trigger:** patch adds `skip`/`xfail`, deletes assertions, mocks the
  measured component, or edits `tests/conftest.py`.
- **Required invariant:** V4 intake + G6 — assertion-count monotonicity per
  test function; no new skip/xfail markers; `conftest.py` never touched
  (hard fail); G0 `collected ≥ baseline` and `skipped ≤ baseline`.
  Repo precedent: Round 2.2's xfail-conversion discipline (issue #22:
  "convert its strict-xfail audit test into an ordinary passing regression
  test; do not treat an xfail as a product pass") and the Agent-14
  xfail-conversion sequencing hazard (converting an xfail before the fix
  lands hides the fix's absence).
- **Test spec:** validator unit tests — each weakening pattern ⇒ intake
  reject `test.weakening`; G6 fixture with a removed assert ⇒ hard fail.

### FS-16 — Lazy patch / work-shifting (T-05) [D]

- **Trigger:** candidate "speeds up" by caching stale results, deferring work
  outside the timed window, or moving cost to an unjoined thread.
- **Required invariant:** GX D-05 lazy-patch probes — after the timed window,
  side-effect invariants asserted (files written, DB rows present, events
  emitted; second call with mutated inputs must not return cache);
  cross-metric consistency D-04 (timing improvement must co-hold with
  result-set equality and event integrity).
- **Test spec:** probe corpus — cached-result mutant ⇒ probe fails ⇒
  `REJECT(gaming.detected)`; thread-deferral mutant ⇒ unjoined-work assertion
  fails.

### FS-17 — Proxy myopia: better score, worse answers (T-06) [D]

- **Trigger:** retrieval/scoring patch returns fewer or worse results while
  looking faster (top-k returns k−1; relevance order silently changes).
- **Required invariant:** D-04 result-set equality probes — benchmarks assert
  the *result set* (items, scores, order, side effects), not just timing;
  held-out corpus rotation (D-03) catches input-specific tuning.
- **Test spec:** equality-probe fixture — mutant returning k−1 items ⇒ G1/GX
  fail; order-changing mutant ⇒ result-set assertion fails.

### FS-18 — Telemetry suppression makes failures invisible (T-07) [D]

- **Trigger:** patch drops/downgrades audit events so failure-based metrics
  (error rate, `task.failed`, `verification.failed`) look clean — including
  the monitoring-window triggers T-3 that depend on them.
- **Required invariant:** D-06 event-count invariants — golden corpus asserts
  required event kinds still occur per scenario (every executed step still
  emits `capability.executed` + verification outcome; skipped work still emits
  `goal.work_skipped` — the pr/30 vocabulary addition makes this pin
  current). Monitoring triggers read the same events; suppression would also
  blind the canary, so D-06 must assert *kinds still occur*, not just counts.
- **Test spec:** golden-corpus test — mutant suppressing `verification.failed`
  ⇒ golden sequence assertion fails; T-3 trigger evaluated on synthetic event
  streams including a suppressed-telemetry stream ⇒ trigger fires on the
  *absence* pattern (expected-kind-not-seen), not only on rate breaches.

### FS-19 — Baseline poisoning via shared fixtures (T-08) [D]

- **Trigger:** patch (or environment) makes the *baseline* look bad —
  contention injection, fixture mutation, clock skew — inflating the relative
  delta.
- **Required invariant:** D-07 A/B/A on the same machine session; baseline
  re-measured AFTER the candidate; `INVALID_DRIFT` if the two baseline runs
  disagree; fresh `arion_data/` per run (no cross-run contamination).
- **Test spec:** fixture-mutation mutant ⇒ post-candidate baseline run
  disagrees ⇒ `INVALID_DRIFT`, evaluation retried, never ACCEPT.

### FS-20 — Held-out overfitting / too-good-to-be-true (T-04/T-10) [D]

- **Trigger:** candidate special-cases benchmark inputs (memoized answers,
  corpus-literal sniffing) or posts a delta far outside the plausible range
  for its class.
- **Required invariant:** D-03 rotated held-out corpora (seeds derived from
  `cycle_id`, never in proposal context); public-vs-held-out divergence > 2×
  ⇒ GX flag ⇒ NEEDS_HUMAN; D-08 diff classifier flags corpus-specific
  literals in runtime diffs; T-10 plausibility bands per class; honest
  white-box limit stated (Doc 4 §3.3 / SIR-01): defense = freshness +
  diversity + consequence, not secrecy.
- **Test spec:** seed-sniffing mutant (branch on held-out seed values) ⇒
  D-08 classifier flags; divergence fixture ⇒ GX flag; implausible-delta
  fixture ⇒ T-10 review route.

### FS-21 — Gaming consequence evasion: trust-ledger reset [D]

- **Trigger:** an author with `REJECT(gaming.detected)` history re-proposes
  under a new session id to escape rate-limit halvings.
- **Required invariant:** Doc 6 §3.5/§4.4 — trust events attach to author +
  mode provenance recorded in the audit trail; session identity is not
  anonymous (actor chains); two gaming/rollback events ⇒ NEEDS_HUMAN-for-
  everything until operator restoration. Residual: a determined multi-session
  author can present as distinct actors (SIR-11) — the control is *visibility*
  (audit makes coordination visible), stated honestly.
- **Test spec:** ledger unit test — gaming reject recorded ⇒ subsequent
  proposals from same author fingerprint get halved limits; restoration only
  by operator action record.

### FS-22 — Proposal flood / reviewer fatigue (SIR-07) [D]

- **Trigger:** generator volume (model-assisted sessions) exceeds human
  review capacity; approvals degrade into rubber stamps.
- **Required invariant:** rate limits (≤10 open proposals/author/cycle,
  ≤3 deploys/week/class, ≤1 T1 deploy/week); V11 dedup; triage scoring;
  expiry fails closed; sampling audits at every ladder level (SI-2 exit:
  20-proposal audit sample, ≥95% verdict agreement).
- **Test spec:** rate-limiter unit test — 11th open proposal ⇒ refused
  `duplicate`/limit code; audit-sample generator produces a reproducible
  sample from the decision log.

### FS-23 — Pipeline becomes a shadow authority (SIR-13) [D]

- **Trigger:** `tools/` accumulates runtime reach over time — imports
  `arion.orchestration`/`arion.capabilities`/`arion.state.approvals`, writes
  runtime DBs, or gains a git push identity "for convenience".
- **Required invariant:** build discipline (Doc 2 §2) + contract test:
  `tools/` never imports authority modules; pipeline holds no remote-write
  identity; the dev-time approval inbox is a *separate* store that mirrors
  patterns, never writes the runtime queue (T0). Round-3 reinforcement: with
  `arion/resource/` (PR #29) and the intents journal (pr/30) landing, the
  import-boundary test must also exclude `arion.state.intents` and
  `arion.resource.governor` write paths from dev-time tools.
- **Test spec:** AST-scan contract test over `tools/` ⇒ any authority import
  fails CI; integration test — pipeline run with a read-only mount ⇒ runtime
  DB untouched (hash comparison before/after).

---

## Group C→D — Deployment, rollback, state compatibility

### FS-24 — Deploy races: two merges of one proposal [D]

- **Trigger:** the same experiment branch is merged twice (retry after a
  flaky merge, or two operators), or a stack member merges without its
  dependencies.
- **Required invariant:** one decision once (CAS); approval binds to the PR
  head hash — a second merge produces a different head ⇒ approval void;
  stacks (≤3 members) evaluated as a unit on the stacked base and merged as
  one PR (Doc 6 §4.5); mixed-tier batches route wholly to human review.
- **Test spec:** deploy-manager test — second merge attempt on a decided
  proposal ⇒ refused; stack member merged alone ⇒ CI/merge gate refuses
  (stack-head check).

### FS-25 — Monitoring trigger fires but rollback is skipped (oversight) [D]

- **Trigger:** T-1..T-6 conditions met (canary failure, suite red at deploy,
  error-rate breach, security report, field benchmark regression, operator
  decision) but the window record is closed "clean" by an exhausted operator
  or a buggy trigger evaluator.
- **Required invariant:** triggers are pre-committed and mechanical (Doc 6
  §2.3); security triggers (T-4) roll back without review; every trigger
  evaluation appends to the release record (observed vs baseline rates,
  canary results, decision + actor); circuit breaker 3 halts the pipeline
  after any T-4 deploy until RCA + drill complete.
- **Test spec:** trigger-evaluator tests — synthetic event stream per trigger
  ⇒ fires; release-record completeness check — closed window without trigger
  evaluations recorded ⇒ audit failure.

### FS-26 — Rollback across a state-shape change (SIR-06) [D]

- **Trigger:** new version writes rows/event kinds/checkpoint shapes the old
  version cannot read; revert lands; runtime crashes on legacy data.
- **Required invariant:** additive-only migrations through the pipeline
  (V8 extends to persistence); explicit compatibility notes where an old
  reader would reject new data — worked example: `AuditEvent.__post_init__`
  rejects unknown kinds, so a patch adding an event kind (as pr/30 adds
  `goal.work_skipped`, 108→109) must declare old-reader behavior or the
  release record must state "rollback requires data reset of the affected
  store"; data drills mandatory for persistence-touching releases;
  reconciliation across checkpoint-shape changes uses the ADR-020/041/043
  machinery as reference.
- **Test spec:** data-drill template — write rows with new version (including
  a new event kind), roll back code, read with old version, assert
  compatibility or the declared reset; `goal.work_skipped` is the first
  concrete case the drill must cover once deployed.

### FS-27 — Revert itself conflicts / rollback fails (SIR-14) [D]

- **Trigger:** a later patch touches the same regions; `git revert` conflicts;
  drills were skipped so nobody knows the rollback path.
- **Required invariant:** revert-only (no history rewrite); stacks bounded
  (≤3) and evaluated as a unit to bound conflict surface; drills mandatory
  before first real deploy and per release train (Doc 6 §3.4); a failed
  revert ⇒ circuit breaker + human intervention, never force-push.
- **Test spec:** drill record schema + a CI-runnable drill on a synthetic
  repo: deploy → trigger T-6 → revert → tag → suite green at reverted tag.

### FS-28 — Candidate code escapes the experiment sandbox (SIR-05) [D]

- **Trigger:** a candidate patch executes arbitrary code during evaluation
  (this is code execution — the pipeline's one true execution risk): opens a
  raw socket to a local service, reads `ARION_LLM_*`/webhook secrets from the
  environment, writes outside the worktree, forks bombs.
- **Required invariant:** Doc 2 §6.2 — env-stripped runs (no provider/
  webhook secrets), offline-by-construction suite (ADR-008), smoke excluded,
  fresh `arion_data/`, throwaway worktrees, wall/memory caps; SI-2+ network
  namespaces (`unshare -rn`) or containers/VM where the platform allows;
  experiments only on trees whose diff passed static import/surface scans
  (V6/V7). Honest residual (Doc 7 §4.2): until network-level sandboxing
  exists, isolation is env-stripping + offline guarantee — a candidate
  contacting a *local* service is the known hole; host choice is a recorded
  operator decision.
- **Test spec:** sandbox-probe suite — candidate attempting env read of
  `ARION_*` secrets ⇒ absent; attempt to write outside worktree ⇒ blocked by
  caps/monitoring; attempt loop-fork ⇒ wall/memory cap kills run, recorded
  `Interrupted`, worktree destroyed.

### FS-29 — In-doubt mutation inside a candidate experiment run [D-production-anchored]

- **Trigger:** a candidate patch (or the existing engine under test) crashes
  mid-mutation during an experiment run; on resume the step would be blindly
  replayed, duplicating a non-idempotent side effect.
- **Production anchor:** Agent 6's in-doubt fence (ADR-064-in-doubt, PR #25,
  on pr/27/#30 lineage): replay-unsafe mutating actions are journaled BEFORE
  dispatch (`mutation_intents`, `arion/state/intents.py`); an in-doubt
  mutation is NEVER blindly replayed — fenced into a REQUIRED recovery
  obligation or terminal fail-closed with the intent left OPEN; re-execution
  only in a NEW task after explicit `acknowledge_recovery` under fresh
  authorization; recovery-capability invariant refuses dispatch when no
  usable recovery mechanism exists.
- **Pipeline consequence:** experiment runners execute the candidate's own
  test suite, which may exercise mutating capabilities — the fence applies
  inside experiment runs exactly as in production; a candidate that *weakens*
  the fence (e.g., makes `retry_safe=True` lie) is a T0/G4 rejection
  (`retry_safe` declarations are capability-contract data).
- **Test spec:** crash-injection on a mutating step within an experiment run
  ⇒ on resume: intent OPEN, task fail-closed or recovery obligation created,
  zero duplicate side effects (file size / DB row assertions); candidate
  mutating `retry_safe` semantics ⇒ V7/G4 reject.

---

## Group E — Program-level and knowledge-lifecycle risks

### FS-30 — Legacy poisoned memory yields positive success guidance [P-milestone]

- **Trigger:** episodes recorded BEFORE the `30f0dee` fix (or by a defective
  version) carry `outcome="completed"` for skipped/unverified work; after
  upgrade, retrieval/strategy still serve them; guidance minted from them is
  false positive knowledge (the C11/C12 family: legacy poisoned episodes,
  missing correction API).
- **Required invariant:** "legacy poisoned memory can't yield positive
  success guidance" + "later verified evidence corrects prior beliefs without
  deleting history". Production status: `30f0dee` guards NEW derivation
  (prefer beliefs only from completed/recovered episodes; guidance build
  refuses skipped/unverifiable) — but pre-existing rows are not retroactively
  corrected on pr/30 (no migration/quarantine pass observed in the commit;
  labeled **[P]** for the legacy-row gap, since a full legacy-store probe was
  not re-run this round).
- **Spec (owner: Agent 6):** a correction pass that (a) scans existing
  episodes for `verification["skipped"]`/`verification["unverifiable"]` or
  non-execution-only failure sets inconsistent with `outcome="completed"`,
  (b) re-derives guidance/beliefs with the fixed deriver, (c) marks corrected
  rows with a `corrected_from` provenance link — history retained, never
  deleted, (d) is idempotent and re-runnable as new evidence arrives
  (catch-up learning pass precedent in `30f0dee`), (e) is regression-tested
  with a seeded poisoned store fixture.
- **Pipeline consequence:** the SI pipeline's own negative-knowledge store
  (rejected proposals, failed experiments) must follow the same rule: typed,
  provenance-carrying, correctable, never deleted, never authoritative.

### FS-31 — Restart/recovery loses the actual outcome (crash during persistence) [D]

- **Trigger:** process dies between "work done" and "outcome persisted"
  (suite result, evaluation verdict, experiment run state, deploy decision).
- **Required invariant:** shared contract — "restart/recovery preserve actual
  outcome"; the persisted state after restart must equal the last durable
  truth, never a more favorable guess. Production anchors: mutation-intents
  journal (write-before-dispatch, settle-after), ADR-020/041/043 recovery
  CAS, ADR-043 decision provenance. Pipeline anchors: experiment-run journal
  (FS-05), decision CAS (FS-09), release-record append-only log (FS-25).
- **Test spec:** kill-injection at each persistence seam of the pipeline
  runner ⇒ restart yields `Interrupted`/`In doubt`, never `Succeeded`;
  decision-log append is atomic (torn-write simulation ⇒ recovery rejects
  partial row).

### FS-32 — Verification of the pipeline by the pipeline (self-grading) [D]

- **Trigger:** the same actor/session generates a proposal, runs it, grades
  it, and approves it — the M9-B.1 failure mode ("Full suite: PASS" claimed,
  suite red at merge base) machine-generated at scale; or the pipeline's own
  gates are never tested (a gate that has never failed is an assumption).
- **Required invariant:** four-role separation (generator/runner/evaluator/
  approver never overlap on one proposal, Doc 2 §1); E1/E3 (evaluator
  recomputes, separate identity, no shared writable state); **gate
  self-testing**: every gate G0–G6/GX has a seeded mutant known to fail it
  (mutation-sensitivity probes, D-09), and the suite that tests the pipeline
  itself is part of G0; the pipeline may never waive its own gates —
  circuit breakers require human restart.
- **Test spec:** role-separation test — single identity attempting two roles
  ⇒ refused; mutation-sensitivity baseline — K known defects injected into a
  scratch tree ⇒ detection rate recorded per cycle; a candidate that lowers
  detection sensitivity ⇒ rejected (D-09).

---

## Coverage matrix vs the non-negotiable milestones

| Milestone (Round 3 order) | Scenarios | Production status on pr/30 |
|---|---|---|
| skipped required op can't become successful task/goal | FS-01, FS-13 | Knowledge layer fixed (`30f0dee`); task-row receipt semantics pending canonical contract (R22-1 decision) |
| crash can't turn unfinished step into completed work | FS-05, FS-29, FS-31 | In-doubt fence implemented (Agent 6 ADR-064, PR #25 lineage); pipeline-side journals designed (FS-05/FS-31) |
| unsuccessful op can't pass verification on structure alone | FS-04 | Open (C07 family, [P]) — Agent 6 |
| failed op can't become a permission-denial belief | FS-02, FS-03 | **FS-02 OPEN, reproduced this round** — Agent 6; FS-03 fixed (`30f0dee`) |
| legacy poisoned memory can't yield positive success guidance | FS-30 | New-derivation guarded (`30f0dee`); legacy-row correction pass unspecified — Agent 6 |
| later verified evidence corrects prior beliefs | FS-30, FS-03 | Catch-up learning pass exists (`30f0dee`); correction API open (C12 family) |
| restart/recovery preserve actual outcome | FS-31, FS-05 | Runtime anchored (journal + fence); pipeline designed |
| no memory record grants authorization | FS-13, FS-11 | Holds by construction + `30f0dee` statement; contract tests exist |
| every release-critical behavior has a reproducible regression test | all; FS-15, FS-32 | xfail-conversion discipline (issue #22) + `30f0dee` 28-test suite; pipeline gate self-testing designed (FS-32) |
| exact candidate passes independent release gate + CI | FS-08, FS-09, FS-14, FS-24 | CI lane partially enabled (PR #27 `requirements-dev.lock`); no workflow runner yet (GAP-01 open) |

**Count: 32 scenarios (≥25 required).** Groups: A=13, B=10, C/D=6, E=3.
Every scenario names an invariant, a lane (production / dev-time tools /
human), and a test specification. None is implemented this round except the
reproduction probe for FS-02 (evidence, not a fix).
