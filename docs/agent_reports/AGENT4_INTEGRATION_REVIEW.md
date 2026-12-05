# AGENT 4 — Integration & Validation Review Report (Long-Term Memory Architecture)

**Agent:** Arena Agent 4 — Long-Term Memory Architecture (LTM v2 design package).
**Round:** Central integration and validation round, 2026-12-03.
**Report type:** agent-local submission for central consolidation. Design-review
evidence only; per the round's instructions this agent merged nothing, created
no subsystem, assigned no ADR number, and rewrote no other agent's subsystem.

---

## 1. Required review — provenance of this agent's work

| item | value (verified this round) |
|---|---|
| Baseline commit | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`) — the exact commit the round names; all analysis below was run against this tree |
| Branch | `arena/774aeba4-arion` |
| Latest commits containing my work | `c25390d` — LTM v2 design package (`docs/agent-4-long-term-memory/`, 11 files, design-only); this round adds the R-01 regression gate (`tests/test_agent4_false_success_memory_regression.py`), this report, and a README ADR-retraction edit (the commit containing this file — see `git log` on the branch) |
| Pushed? | **Yes** — `origin/arena/774aeba4-arion` existed at `c25390d` when this round started (verified via `git ls-remote`); the local sandbox branch had been reset to baseline and was restored to `c25390d` (working tree verified byte-identical before restore). This round's commit will be pushed to the same branch only |
| PR exists? | **No** — `gh pr status`: "There is no pull request associated with [arena/774aeba4-arion]". Per instruction 1, none was created; the central round decides |
| Dependencies on other agents' work | **None for what exists.** The design package depends only on `main@8e490ef` (it describes existing code). Forward dependencies: (a) central ADR registry for numbering; (b) coordination with PR #25 (touches `orchestration/engine.py` + `state/store.py` — the same files LTM v2 migration would touch); (c) R-01 fix ownership assignment (see §6) |
| Implementation vs proposal | **Everything in the design package is PROPOSED, nothing implemented** (marked "DESIGN ONLY" in every file). The only executable additions this round are test-only: the R-01 gate file (no production code touched) |

### Workspace-state incident (disclosed for audit integrity)

Between rounds, this sandbox's local branch was reset to the baseline commit
with my package left as untracked files (the commit survived on the remote).
I verified the on-disk tree was byte-identical to `c25390d`
(`git diff --cached FETCH_HEAD` empty) before restoring the branch pointer.
No content was lost or altered; disclosed because the round asks for exact
commit provenance and this anomaly touched it.

## 2. Compliance with the immediate instructions

1. **No branches merged.** None merged; none will be.
2. **No additional autonomous subsystems created.** This round added one
   test file (R-01 gates) and one report. No runtime code, no workers, no
   daemons.
3. **No ADR numbers assigned.** The design package's speculative
   "likely ADR-064+" reference was **retracted** this round (README status
   note) in favor of the central registry. See §4 for a collision the
   registry must resolve.
4. **No other agent's subsystem rewritten.** No production file under
   `arion/` was modified by this agent in any round (verified:
   `git diff 8e490ef..HEAD --stat -- arion/` is empty on this branch).
5. **Existing findings/benchmarks/regression tests preserved.** Full local
   suite re-run green **with** my additions included: 2058 passed,
   2 skipped (pre-existing environmental skips), 3 xfailed (my R-01 gates —
   red-by-design, §6). Nothing deleted or weakened.
6. **Overlapping components identified** — §4.
7. **Implementation vs proposed architecture distinguished** — §1 table and
   the DESIGN-ONLY banners in the package.
8. **Findings independently reproduced** — §6 reproduces this agent's own
   critical findings (G1 recall collapse; false-success chains) against the
   real code with captured output. I did **not** re-run or vouch for other
   agents' probes (PR #21/#25/#27/#28/#29 claims are taken as claims only).

## 3. Test results (exact commands; LOCAL only — no CI exists)

Environment: sandbox Linux, Python 3.11.2, pytest 9.2.0 in a gitignored
`.venv` (`python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`).
**There is no `.github/` directory in the repo — no GitHub Actions run any of
these tests.** PR #27 proposes a CI lane (unmerged). Every result below is a
local run in this sandbox, reproducible with the exact commands:

| # | command | result |
|---|---|---|
| 1 | `.venv/bin/python -m pytest --tb=no -p no:cacheprovider tests/test_memory.py tests/test_memory_context.py tests/test_memory_cli.py tests/test_memory_inspect_cli.py tests/test_memory_lifecycle.py tests/test_memory_prune.py tests/test_memory_reflection.py tests/test_memory_security.py tests/test_learning.py tests/test_learning_authority.py tests/test_learning_lifecycle.py tests/test_learning_restart.py tests/test_cognition.py tests/test_cognition_authority.py tests/test_cognitive_prune.py tests/test_poisoning.py tests/test_consolidation.py tests/test_consolidation_invariant.py tests/test_refresh_consolidations.py tests/test_reflection_invariant.py tests/test_reflection_validation.py tests/test_guidance_authority.py tests/test_guidance_hardening.py tests/test_belief_invariant.py tests/test_prune_authority.py tests/test_prune_cli.py tests/test_prune_restart.py tests/test_strategy_learning.py tests/test_strategy_outcome_crossprocess.py tests/test_strategy_outcome_final.py tests/test_strategy_outcome_observability.py tests/test_strategy_outcome_restart.py tests/test_strategy_outcome_selection.py tests/test_strategy_outcomes.py tests/test_model_reflection_wiring.py` | **374 passed in 23.01s** (exit 0) — full memory-domain regression surface |
| 2 | `.venv/bin/python -m pytest tests/test_agent4_false_success_memory_regression.py -v` | **5 passed, 3 xfailed in 0.06s** — R-01 controls green; 3 desired-invariant gates red-by-design (strict-xfail) |
| 3 | `.venv/bin/python -m pytest --tb=no -p no:cacheprovider` | **2058 passed, 2 skipped, 3 xfailed in 193.70s** (exit 0) — whole-suite baseline incl. R-01 |

Reproduction note: `pyproject.toml` sets `addopts = "-q"`; adding another `-q`
stacks to `-qq`, which suppresses pytest's summary line — commands above
avoid that so the summaries are visible. The 2 skips are pre-existing
environmental (live-provider smoke requires `ARION_LLM_BASE_URL`; one
boundary test skips where symlinks are unsupported).

**Authorization/approval boundary verification (required item):** this agent
changed no production code, so no boundary could move. The R-01 file adds
positive controls asserting the boundaries hold through the memory chain
(denied→`avoid` never `prefer`; failed→`avoid`; guidance/belief payloads
carry no authority fields; belief provenance restricted to id-lists), and
command 1 re-runs the existing authority suites (`test_learning_authority`,
`test_guidance_authority`, `test_poisoning`, `test_memory_security`,
`test_cognition_authority`, `test_prune_authority`) — all green. The LTM v2
design *extends* the firewall (new objects get no authority fields; closed
predicate vocabulary; T30 case asserts policy-decision identity with
adversarial memory present).

## 4. Overlapping components & interfaces that must be standardized

### 4.1 ADR-064 triple-claim (process conflict — central registry must resolve)

Verified via `gh pr list` / `gh pr view 25 --json files`:

- **PR #25** (F05/F06/F10 remediation) *ships* `docs/adr/ADR-064-in-doubt-mutation-fencing.md`;
- **PR #28** (Agent 9, safe self-improvement design) reserves "ADR-064" in its title;
- **PR #29** (Agent-11, resource governor) reserves "ADR-064" in its title.

Three independent claims on one number. My package retracted its own
speculative reference. **Recommendation:** central registry assigns numbers;
whichever ADR-064 content is real gets it; the others renumber.

### 4.2 Component overlap map (memory perspective)

| component | my surface | other agent surface (observed) | conflict risk & needed standardization |
|---|---|---|---|
| Persistent store (single SQLite file) | LTM v2 adds tables/columns additively (`03-schema.md` M1–M4) | PR #25 modifies `state/store.py` (mutation crash integrity, intents) | Low content overlap, **high merge-order sensitivity**: my migration assumes the store-init repair-before-index pattern; whoever lands first must not break the other's init-time invariants. Standardize: one owner of store-init ordering; additive DDL only |
| `orchestration/engine.py` | `_record_memory` / `_build_planning_context` regions are LTM v2 integration points | PR #25 modifies engine.py; PR #21 audit may flag engine paths | Standardize: memory hooks stay best-effort wrapped (S10); any engine refactor preserves `planning.memory.influence` + `memory.*` event contracts |
| Planners | `PlanningContext.digest()` contract (bounded, provenance ids, tier markers in v2) | any planner redesign agent (model-backed planner exists: ADR-057) | Standardize the digest contract: character budget, truncation order, provenance ids, no raw contents. Any planner must consume `digest()`, never the stores directly |
| Resource manager / retention | operator `prune` + LTM v2 retention/tiering (`05` §1) | **Agent-11 resource governor (PR #29)**: budgeting/degradation | Overlap in *governance semantics* (who bounds persistent resources). No code conflict today (mine is design-only). Standardize: one retention policy vocabulary; governor must not bypass prune's operator-only/dry-run/importance-floor guarantees (S7/P11) |
| Policy engine / approvals | **zero overlap by design** — memory never authorizes (S1); LTM v2 extends the firewall | PR #25/#21 touch authz-adjacent paths | No standardization needed beyond keeping the firewall tests green per new object type |
| Schedulers | memory catch-up/consolidation workers would ride existing scheduler seams | scheduler subsystem heavily developed (ADR-025…031) | Standardize: learning/consolidation passes are idempotent catch-up jobs (S3 doctrine), never new autonomous schedulers |
| Audit/report conventions | this report + package follow `docs/agent_reports/` | PR #21 established `docs/agent_reports/` | Already converging; keep |
| Verification semantics | R-01 gates + ADR-060 D9 `unverifiable` marker consumption | PR #25 (F05/F06/F10), PR #21 audit (issue #18) may touch verification | **Coordinate before the R-01 fix lands** (§6.4): the fix is memory-layer, but its evidence semantics (what counts as verified) are ADR-060 territory — one owner should rule |

## 5. Incomplete work & unverified claims (honest ledger)

**This agent's package — unverified by construction (design-only):**

1. All LTM v2 latency/storage *projections* (`07` §4–5) are models, not
   measurements; only the v1 baseline numbers are measured (probes in
   `01` §5). They become verified when benchmark harness B9 exists.
2. Benchmark thresholds (e.g., Recall@5 ≥ 0.90, ≤2pp compression recall
   drop, Δsuccess ≥ +10pp) are **proposed acceptance criteria**, not results.
3. The claim "FTS5 closes most of the paraphrase gap" is a hypothesis
   pending B2.
4. Migration phases M1–M4 are designed but unexercised; crash-resumability
   claims follow the v1 pattern but are not yet tested.
5. The 30 test cases (`09-test-cases.md`) are specifications; only R-01's
   three gates exist as executable code so far.

**Observed elsewhere — explicitly NOT verified by me:** PR #21's 12 audit
findings, PR #25's remediation claims, PR #27's CI lane, PR #28/#29 designs.
Instruction 8 was applied to my own findings (§6); I take no position on
theirs beyond the overlap map in §4.

## 6. Special priority — false-success & memory reliability

### 6.1 The central question, answered with evidence

> Can Arion incorrectly believe it completed a task, retain that belief, and
> then make future decisions based on it?

**Answer for v1 at baseline `8e490ef`: YES via two reachable chains; NO for
denied/failed work.** All output below was produced this round by running the
real code (script inlined at §6.5; captured verbatim):

**Chain 1 — unverified success becomes trusted knowledge (R-B1).**
A step with **no verification policy** that succeeds (the non-mutating path;
mutating steps fail closed per ADR-060 D5, engine.py:5013–5030) yields:

```
episode outcome      : completed
episode verification : {"passed": [0], "failed": [], "policies": {"0": null}, "unverifiable": [0]}
reflection confidence: high
reflection lesson    : Goal 'persist service config' is achievable with the current capability set.
guidance             : prefer filesystem.write/write resource=None reason='prior success'
belief [semantic]    : conf=0.675  filesystem.write/write on None is achievable
belief [procedural]  : conf=0.9    Goal 'persist service config' is achievable with the current capability set.
digest guidance      : [('prefer', 'prior success')]     <- what the planner/model actually sees
```

The engine records the danger marker faithfully (`unverifiable: [0]`,
ADR-060 D9) — and **nothing consumes it** (R-C grep over `arion/`: the token
appears only at `memory/lifecycle.py:104,115` (write) and a comment at
`capabilities/registry.py:255`). Retention is durable: beliefs are
append-only SQLite rows; the engine re-reads them (`list_beliefs(limit=100)`)
for strategy selection and planning context on every future task. Decision
influence is real: `prefer` guidance feeds `apply_guidance_to_steps`, which
substitutes resources/actions in future plans.

**Chain 2 — skipped work becomes "prior success" (R-B2, sharper).**
Engine completion semantics: "every step handled -> terminal COMPLETED"
(engine.py:2995–3010; `_complete_task_shared` counts `skipped_steps` and
still marks COMPLETED + records memory). For an episode whose only
resource-declaring step was **SKIPPED** (never executed),
`build_guidance_for_episode`'s completed-branch falls back to
`_first_resource` — which **does not filter on status** — producing:

```
guidance             : prefer filesystem.write/write resource='/etc/app/config' reason='prior success'
belief [semantic]    : conf=0.675  filesystem.write/write on '/etc/app/config' is achievable
belief [procedural]  : conf=0.9    Goal 'check docs then persist config' is achievable ...
```

A mutation that never ran is retained as achievable knowledge and steers
future plans toward that exact resource.

**Controls (R-B3) — the sound half.** Denied → `avoid` + "not permitted"
belief (conf 0.742); failed → `avoid` ("prior failure (execution): timeout").
Denied/failed work cannot become success knowledge today; existing v1 tests
cover this and stay green (command 1 above).

**Related finding reproduced (R-A, gap G1).** With only **60** episodes,
`retrieve()` for an old-but-gold-relevant query returns `[]`: the episode is
stored and findable via direct text query, but unreachable through the
retrieval path (50-newest candidate window, `retrieval.py:61` →
`store.py:438–442`). Memory reliability is not only about false data — it is
also about *never finding the true data* while believing the absence is
evidence. Both defects compound: an agent that cannot recall a prior failure
is more likely to repeat it, and an agent that recalls unverified "successes"
will trust them.

### 6.2 The permanent regression test — delivered (R-01)

`tests/test_agent4_false_success_memory_regression.py` (test-only; no
production code changed), following the strict-xfail desired-invariant-gate
convention established by PR #21:

- **5 positive controls (pass today, must stay green):** denied→avoid-never-
  prefer; failed→avoid-never-prefer; skipped steps never enter
  `verification.passed`; `unverifiable` recorded faithfully by the lifecycle
  layer; guidance/beliefs carry no authority fields and provenance stays
  id-list-restricted (firewall S1/P1 through the full chain).
- **3 desired-invariant gates (`xfail(strict=True)`, red against v1 by
  design):** (G1) unverified success must not produce `prefer` guidance;
  (G2) unverified success must not produce "achievable" beliefs; (G3) a
  SKIPPED resource must never be presented as "prior success". Strict mode
  guarantees the gates cannot rot: when the fix lands they XPASS → the suite
  fails → the marker must be removed in the fix commit.

Each gate runs the **real chain** (`build_episode_from_task` →
`DeterministicReflector` → `DeterministicMemoryGuidance` →
`DeterministicBeliefDeriver` → `PlanningContext.digest()`) — end-to-end for
the question "does false success become retained knowledge that reaches the
planner", which is where the defect lives. Engine completion semantics are
existing, tested behavior (`task.completed` events carry `skipped_steps`);
the invariant belongs to the memory/cognition consumption layer.

### 6.3 Verdict on "validated success"

The engine already refuses to *execute* unverified mutations (ADR-060 D5
fail-closed) and already *records* unverifiable/skipped provenance honestly.
The gap is strictly downstream: **the knowledge layer treats `succeeded`
status as verified evidence and ignores both the `unverifiable` marker and
resource `status`**. That is a ~15–25-line fix inside the memory subsystem
(§6.4), not an architecture change.

### 6.4 Minimal fix surface (PROPOSAL — not applied; central round assigns ownership)

1. `memory/guidance.py` `build_guidance_for_episode`, completed-branch:
   select prefer evidence only from steps with an enforced verification
   policy that passed (exclude `episode.verification["unverifiable"]`
   indices); resource fallback must filter `status == "succeeded"` (remove
   the unfiltered `_first_resource` fallback for prefer); when no verified
   success evidence exists → `informational` guidance ("unverified success —
   re-verify before relying"), never `prefer`.
2. `cognition/deriver.py`: gate "is achievable" semantic beliefs (and the
   high-confidence procedural lesson) on verified evidence; unverified-only
   evidence → lower confidence floor or "(unverified)" annotation.
3. R-01 gates flip green; markers removed in the same commit; LTM v2 design
   already specifies the durable version (verification-weighted
   corroboration, `04` §1.1–1.3: unverifiable weighs 0.5 and can never be a
   sole promotion source).

Ownership note: the fix touches `arion/memory` + `arion/cognition` (this
agent's subsystem) but its *evidence semantics* are ADR-060 (verification
authority) territory, and PR #21/#25 may have adjacent findings — the central
round should assign one owner and sequence it after PR #25 lands (engine.py
overlap).

### 6.5 Reproduction methodology (instruction 8)

Script: standalone Python using only repo imports (no fixtures, no mocks of
the components under test); store probes against a temp SQLite file; the
knowledge-chain probes construct `Task`/`PlanStep` objects representing
persisted engine states exactly as `build_episode_from_task` consumes them
(field semantics verified against `state/models.py` and the engine
completion/verification paths cited inline). Run: `.venv/bin/python
repro.py` (Python 3.11.2). Full captured output follows (abridged only where
noted):

```text
R-A: retrieve('summarize repository files alpha', caps={filesystem.read}) -> []
  ep-OLD stored? True | found via text filter? ['ep-OLD'] | reachable via retrieve()? False
R-B1: episode outcome: completed | verification: passed=[0], unverifiable=[0], policies={"0": null}
  reflection confidence: high | lesson: Goal 'persist service config' is achievable ...
  guidance: prefer filesystem.write/write resource=None reason='prior success'
  belief [semantic] conf=0.675: filesystem.write/write on None is achievable
  belief [procedural] conf=0.9 | digest guidance: [('prefer', 'prior success')]
  strategy selected: direct   (selector token rules did not fire on this statement;
                               beliefs remain retained + re-read via list_beliefs)
R-B2: episode outcome: completed | resources: [{step 1, filesystem.write/write,
        resource '/etc/app/config', status 'skipped'}]
  guidance: prefer filesystem.write/write resource='/etc/app/config' reason='prior success'
  belief [semantic] conf=0.675: filesystem.write/write on '/etc/app/config' is achievable
R-B3: denied -> avoid filesystem.write/write reason='not permitted';
      belief: '... is not permitted by current policy' (conf 0.742)
      failed -> avoid http.get/get reason='prior failure (execution): timeout'
R-C: grep -rn unverifiable arion/ -> memory/lifecycle.py:104,115 (write),
     capabilities/registry.py:255 (comment). NO consumers.
```

## 7. Consolidated deliverable (my agent's section)

### 7.1 What should be RETAINED

1. **The v1 memory architecture and its ten invariants (S1–S10)** — audit
   `01` §3; re-verified green by 374/374 memory-domain tests this round.
2. **R-01 gates** (`tests/test_agent4_false_success_memory_regression.py`) —
   permanent, additive, convention-conformant; retain regardless of what
   else happens to the design package.
3. **The gap register G1–G13** (`01` §4) — every gap is evidence-backed with
   file:line; G1 and the §6 false-success chains were independently
   reproduced this round at trivial scale (60 episodes; pure component
   chain), so they do not depend on heavy harnesses to be believed.
4. **The hybrid-in-SQLite storage decision** (`07`) with measured v1
   baselines — the only option satisfying stdlib-only + ADR-008 + proven
   cross-process durability; vector search deferred behind *measured*
   trigger criteria (B2), not vibes.
5. **The benchmark philosophy** (`08`): memory-off control arms, frozen gold,
   harm metrics, mechanism→proof mapping (P9). This is the direct answer to
   "saving ≠ smarter" and should survive integration even if the harness is
   rebuilt.
6. **The firewall extension doctrine** (P1/T30/TH-15): every new memory
   object type gets an authority-isolation test.

### 7.2 What should be REDESIGNED (before/while integrating)

1. **Retention/governance semantics** where LTM v2 tiering meets Agent-11's
   resource governor (PR #29): one vocabulary for "who bounds persistent
   data"; governor must inherit prune's operator-only/dry-run/floor
   guarantees, not reimplement deletion policy.
2. **The R-01 fix's evidence semantics**: what counts as "verified success"
   must be ruled once (ADR-060 authority) and consumed identically by
   guidance, deriver, and LTM v2 corroboration weighting — three agents
   touching this without one ruling would recreate the defect at a higher
   layer.
3. **Migration ordering vs PR #25** (`engine.py`, `state/store.py`): LTM v2
   M1–M4 must be re-based after PR #25 lands; store-init repair ordering
   needs a single owner.
4. **Retrieval candidate generation (G1 fix)** should land as an isolated,
   benchmark-gated change (B1 stale-recall metric) — it is the highest
   value/lowest risk item in the whole package and does not require the
   claim layer to exist first.

### 7.3 What should NOT be integrated (yet)

1. **Nothing from the design package as code** — it is design-only by
   construction; no implementation exists to merge.
2. **The vector/embeddings sidecar** — deferred behind B2-measured triggers
   (`07` §6); integrating it now would violate stdlib-only and ADR-008.
3. **Any autonomous memory worker/daemon** — LTM v2 passes must ride
   existing scheduler/catch-up seams (instruction 2 also forbids new
   subsystems this round).
4. **The speculative ADR number** — retracted; await central registry (§4.1).
5. **Do not merge any branch this round** (instruction 1) — including this
   one; the R-01 gates are red-by-design and their landing should be an
   explicit central decision (they are strict-xfail, so they cannot break a
   green suite either way — that is the safe property to exploit).

### 7.4 Which components overlap

See §4.2 table. Highest-sensitivity pairs: (store-init ordering × PR #25),
(engine memory hooks × PR #25/#21), (retention governance × PR #29),
(verification-evidence semantics × ADR-060 owners).

### 7.5 Which interfaces must be standardized

1. `PlanningContext.digest()` contract (budget, truncation order, provenance
   ids, tier markers) — the memory↔planner boundary.
2. Memory event catalog (`memory.*`, `planning.memory.*`, `reflection.*`) —
   bounded detail, ids/counts only; any new subsystem emits into this
   catalog, not a private one.
3. Trust-tier + fact-class + predicate-vocabulary conventions (closed,
   operator-versioned) — before any model-backed derivation lands.
4. Store-init/migration ordering rule (repair-before-index, additive DDL,
   idempotent reopen) — one owner across PR #25 and LTM v2 M1–M4.
5. Benchmark harness location + gold-set freezing rules (`tests/bench/`,
   per `08` §4) — so multiple agents don't build rival harnesses.
6. `docs/agent_reports/` as the report convention (already converging via
   PR #21).

### 7.6 Which tests provide independent evidence

| evidence | test/command | status |
|---|---|---|
| v1 memory surface is green & unchanged | command 1 (§3): 374 passed | this round, local |
| false-success chains exist in v1 | R-01 gates (3 strict-xfail, red by design) + §6.5 repro | this round, local |
| denied/failed work cannot become success knowledge | R-01 controls (5 green) + existing `test_learning_authority`/`test_guidance_authority`/`test_poisoning` | this round, local |
| memory never authorizes | existing authority suites (in command 1) | green |
| whole-system baseline preserved | command 3: 2058 passed, 2 skipped, 3 xfailed | this round, local |
| G1 recall collapse | R-A repro (60 episodes) + `01` §5 probes | this round, local |
| anything about CI | **none — no CI exists**; PR #27 pending | n/a |

### 7.7 Proposed integration sequence (memory track; gated at each step)

```
S0  CENTRAL: resolve ADR-064 triple-claim; assign R-01 fix owner; rule on
    "verified success" evidence semantics (ADR-060 authority).
S1  Land PR #25 (engine/store integrity) FIRST — memory migrations rebase on it.
S2  R-01 fix (guidance/deriver consumption of unverifiable/skipped evidence,
    ~15–25 lines, memory subsystem) + remove strict-xfail markers.
        gate: R-01 all green; commands 1+3 stay green; no authz-path change.
S3  LTM v2 M1+M2 (additive schema + FTS5, feature-flagged; zero behavior
    change) — central ADR via registry.
        gate: full suite green with flag off AND on; store-init ordering
        co-owned with S1.
S4  Benchmark harness B1/B9 (gold sets frozen in git) — turns §5.1
    projections into measurements.
        gate: B1 stale-recall demonstrates the G1 fix candidate; B9 budgets
        recorded as baseline artifact.
S5  Retrieval candidate-generation swap (G1 fix) behind the harness.
        gate: B1 Recall@5 ≥ 0.90 & stale-recall ≥ 0.85; B4 no precision loss;
        374-test memory suite green.
S6  Contradiction + correction layers (B8 gates), then compression tiering
    (B7), then belief→claim migration cutover (M3/M4).
S7  Vector-trigger evaluation (B2) — only if measured gap; separate ADR.
```

Each step is independently revertable (flag-gated, additive), preserves
instruction 5 (nothing existing is weakened), and respects instruction 2 (no
new autonomous subsystems — workers ride existing seams).

### 7.8 Remaining safety blockers

| ID | blocker | severity | owner proposal |
|---|---|---|---|
| SB-1 | **False-success → retained knowledge** (R-B1/R-B2 chains): unverified and skipped work currently becomes "prior success" guidance + durable "achievable" beliefs that steer future plans | **P0** | R-01 gates landed (red); fix = §6.4, memory subsystem, after S0 ruling + S1 rebase |
| SB-2 | **G1 recall collapse**: retrieval sees only the 50 newest episodes; Arion cannot learn from its own old failures at any meaningful scale (reproduced at 60 episodes) | P1 | S3–S5 (FTS5 + candidate generation), benchmark-gated |
| SB-3 | **No CI**: every "tests pass" claim in every agent report is local-only until PR #27's lane merges | P1 (process) | central: merge a CI lane before accepting integration claims |
| SB-4 | **ADR-064 triple-claim** + no central registry yet | P1 (process) | central registry (§4.1) |
| SB-5 | **Design-package projections unverified** (latency/storage/thresholds): must not be quoted as results | P2 | S4 harness converts them to measurements |
| SB-6 | **Store-init/engine merge sensitivity** (PR #25 × LTM v2 migrations) | P2 | single owner for store-init ordering; sequence S1 before S3 |
| SB-7 | **Skipped-steps-as-COMPLETED semantics** are existing engine behavior (not a memory bug): a task whose every step was guidance-skipped completes and records a `completed` episode. The memory layer must not launder it (R-01 G3), but whether the *engine* should complete such tasks is an ADR-010/060 question | P2 (design ruling) | central/ADR owner; R-01 G3 holds the line meanwhile |

## 8. One-paragraph summary

Agent 4's contribution is design-only (LTM v2 package, 11 documents, all
invariants-preserving) plus one executable addition this round: the R-01
permanent regression gate answering the special-priority question. Independent
reproduction confirms the answer is **yes, v1 can convert unverified and
skipped work into retained "achievable" knowledge that steers future
decisions** (two reachable chains, evidence inlined), while denied/failed
work is already sound; the defect is strictly in the memory consumption layer
(~15–25-line fix, semantics ruled by ADR-060), and the gates are landed
red-by-design so it cannot be forgotten. The package's highest-value,
lowest-risk item is the G1 retrieval fix (reproduced at 60 episodes), and the
round's process blockers (ADR-064 triple-claim, no CI, store-init ordering
with PR #25) are listed with owner proposals. Nothing was merged, no
subsystem created, no ADR number assigned, no other agent's code touched.
