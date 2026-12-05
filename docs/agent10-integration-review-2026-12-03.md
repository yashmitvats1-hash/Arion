# Agent 10 — Integration review and validation report

- **Round:** central integration and validation round, 2026-12-03.
- **Author:** Agent 10 (tool use, skill acquisition, capability expansion).
- **Scope of this report:** my own contribution, plus what I could
  independently verify of the other contributions that are open at this
  commit. Review only: no branch was merged, no other subsystem was
  rewritten, no ADR number was assigned, no autonomous subsystem was added.

---

## 0. Identification

| Item | Value |
|---|---|
| Baseline commit | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (`main`, merge of PR #15) |
| Branch | `arena/b976ac2b-arion` |
| Commits | `5e87162` (design package), then this round's commit (this report, the invariant test, design amendments) |
| Pushed | yes — `origin/arena/b976ac2b-arion` |
| Pull request | none |
| GitHub Actions | none exist in this repository (`GET /repos/yashmitvats1-hash/Arion/actions/workflows` → `total_count: 0`; `gh run list` is empty). Every test result in this report is a **local** run. |
| Runtime code changed by this branch | none |
| Test code added | `tests/test_no_false_success_invariant.py` |
| Dependencies on other agents' work | none in code. Conceptually: the success-derivation rules (§9.8) and completion evidence (§5.7) in my design must be reconciled with the `work_skipped` blocker on `arena/851b650e-arion` and with Agent 3's achievement predicate; my schema vocabularies must be reconciled with that branch's registry validation. |
| Authorization / approval boundaries | preserved — no runtime change. The new test drives the real `ResourcePolicy` and approval seam and confirms that a policy denial and an approval denial still end `failed` / `denied` with no success artifact (two control scenarios pass at baseline and on the candidate branch). |

### 0.1 Implementation versus proposal

Everything in my design package is **proposal**: no manifest loader, versioned
registry, skill layer, binder, sandbox runner, grant ledger, selector, miner
or confidence model exists. The only executable artifact I added is the
invariant test. The eight JSON Schemas are normative for structure, not
runtime enforcement.

### 0.2 Test results (exact commands)

Environment: Linux x86_64, Python 3.11.2, pytest 9.2.0, jsonschema 4.26.0,
installed into throw-away virtualenvs under `/tmp` (not committed).

| # | Tree | Command | Result |
|---|---|---|---|
| 1 | this branch at `5e87162` (baseline runtime) | `python -m pytest -ra -q -p no:cacheprovider` | 2055 collected, 2053 passed, 2 skipped, 0 failed, exit 0 |
| 2 | this branch | `python -m pytest -ra -q -p no:cacheprovider` | 2065 collected, 2056 passed, 2 skipped, 7 xfailed, 0 failed, exit 0 |
| 3 | this branch | `python -m pytest tests/test_no_false_success_invariant.py -q --runxfail` | 3 passed, **7 failed** |
| 4 | `arena/851b650e-arion` @ `9589780`, extracted with `git archive` | `python -m pytest -ra -q -p no:cacheprovider` | 2577 collected, 2574 passed, 3 skipped, 0 failed, exit 0 |
| 5 | the same tree plus my test file | `python -m pytest tests/test_no_false_success_invariant.py -q --runxfail` | 5 passed, **5 failed** (two of the baseline seven now pass) |
| 6 | `arena/9ec54f5d-arion` @ `7c68303`, extracted | `python -m pytest -ra -q -p no:cacheprovider` | 2185 collected, 2183 passed, 2 skipped, 0 failed, exit 0 |
| 7 | the same tree | `python scripts/benchmark_agent11_resources.py` | reproduces the documented workload table exactly (W1 $19.3470 → $0.0000, W4 58 refused, W5 p95 54.39 s → 32.87 s, cache hit rate 88.0 %); governor overhead within 15 % of the documented figures |
| 8 | this branch | `python validate_schemas.py` (throw-away script) | 8 schemas meta-valid, 9 examples valid, 9 digest / link checks pass, 9 sampled adversarial mutations rejected |

Rows 4–7 were run on copies extracted to `/tmp`. Nothing was merged,
checked out or modified in this repository.

### 0.3 Incomplete work and unverified claims (mine)

- None of the six delivery phases (M10-A…F) has started.
- The 25 benchmarks are **specifications**: each names a target test module,
  but no such tests and no benchmark runner exist.
- The sandbox specification has no implementation.
- Selection weights (0.45 / 0.30 / 0.10 / 0.10 / 0.05) are untuned constants.
- Schema negative suite: 25 mutations were run at `5e87162`. After this
  round's one-line `description` addition I re-ran meta-validation, example
  validation, nine digest / link checks and a nine-mutation sample — not the
  full 25.
- Not verified: macOS / Windows behaviour; performance; the internals of
  `arion/capabilities/dirfs.py` on the candidate branch; the Agent 3, 4 and 9
  designs beyond their READMEs, headings and the sections cited here.
- My first-round summary said the repository suite could not be run because
  `pytest` was missing. That is superseded: a virtualenv was created and the
  suite was run (rows 1–2).

---

## 1. The central question: can Arion believe it completed work it did not do?

### 1.1 Answer

**Yes at baseline `8e490ef`, in seven independent ways.** On the candidate
remediation branch (`arena/851b650e-arion`) two are closed, two are closed at
the goal level only, and three are open. In every open case the false belief
is written to durable memory.

The permanent gate is `tests/test_no_false_success_invariant.py`: ten
end-to-end scenarios through the real composition root, one invariant
function over every durable success claim (task, goal, episode, guidance,
belief, strategy outcome). Seven scenarios fail at baseline.

### 1.2 Mechanism at baseline (measured, not inferred)

| Step | Code | Effect |
|---|---|---|
| 1 | `memory/guidance.py` `apply_guidance_to_steps`, strategy 3 | an `avoid` guidance with no alternative marks the step `SKIPPED` |
| 2 | `orchestration/engine.py` `_run_task_owned` ("every step handled → terminal COMPLETED") | a task with no pending steps is `completed` with **zero** capability executions |
| 3 | `memory/lifecycle.py` `episode_outcome_for` | episode outcome `completed` |
| 4 | `memory/reflector.py` | reflection confidence `high`, lesson "Goal X is achievable with the current capability set" |
| 5 | `memory/guidance.py` `build_guidance_for_episode` | `prefer` guidance "prior success" — it falls back to the first declared resource when no step succeeded |
| 6 | `orchestration/engine.py` `_record_memory` → `_derive_beliefs` (automatic; no CLI refresh needed) | beliefs "… is achievable" (0.675) and the lesson (0.9) |
| 7 | `cognition/progress.py` rule 8 | `handled = succeeded ∪ skipped` → goal `complete` |
| 8 | `cognition/store.record_strategy_outcome` | strategy outcome `succeeded` |

The episode's `verification` summary has no `skipped` key, so an all-skipped
episode is recorded as `{'passed': [], 'failed': [], 'unverifiable': []}` —
indistinguishable from an episode that had nothing to do.

The seven violations:

1. a read that failed because the file is absent is skipped on the next
   cycle; task, goal, episode, guidance, beliefs and strategy outcome all say
   success;
2. the same laundering seeded by a **policy denial** — a denial becomes
   `succeeded` in the next cycle;
3. `rename source.txt to target.txt` is planned as a read of `source.txt` and
   completes with `target.txt` absent;
4. a failed (not denied) read produces the belief "… is **not permitted by
   current policy**" although no denial was recorded (`deriver.py` documents
   the correct rule and does not implement it);
5. a read-only action with no declared verification gets the shape-only
   `non_empty` fallback (`authority: historical_default`) and is recorded
   under `verification.passed`; `unverifiable` is structurally unreachable;
6. an HTTP 500 satisfies `schema_keys[status, body]` and completes;
7. `write_verified` compares the planned byte count with the size the
   capability reported — a capability that reports the right count and writes
   nothing is validated `completed`.

### 1.3 What the candidate remediation changes — and what it leaves

Same invariant, same test file, run against `9589780`:

| Clause | `8e490ef` | `851b650e` |
|---|---|---|
| goal not completed | violated | **holds** (goal `blocked` with a `work_skipped` blocker) |
| no `succeeded` strategy outcome | violated | **holds** |
| task not `completed` without a verified step | violated | violated |
| episode not `completed` without a verified step | violated | violated |
| no `prefer` guidance without a verified step | violated | violated |
| no "achievable" belief without a verified step | violated | violated |
| rename postcondition | violated | **holds** for the verbs the gate knows |
| HTTP error status | violated | **holds** |

Two further measurements on that branch:

- **The lexical goal-coverage gate is bypassed by paraphrase.** `rename`,
  `move` and `delete` are refused; `relocate source.txt to target.txt`,
  `turn source.txt into target.txt`, `wipe source.txt` and `trash source.txt`
  are accepted, planned as reads, and complete.
- **The candidate's own gate file lists F03 among its "fixed" gates.** The
  goal-level half is fixed; the memory half is not. The episode, the `prefer`
  guidance and both "achievable" beliefs are still written.

### 1.4 What I could not show

The retained artifacts are inputs to later decisions: both planners apply
guidance at plan time, `StrategySelector.select` reads beliefs and outcome
history, and episodes are retrieved into the planning context. The false
success is self-perpetuating — a later goal with the same description is
planned as a skip again and completes again. I did **not** find a scenario in
which the false `prefer` guidance or the "achievable" belief alone changes the
selected strategy *name*: the `avoid` rule fires first, and `_goal_related`
returns false for the "achievable" statements in the scenarios measured. The
demonstrated decision is at the plan level (skip plus completion), not at the
strategy-name level.

### 1.5 The permanent gate

`tests/test_no_false_success_invariant.py` is the end-to-end regression test
the round asks for. It is black-box (public APIs, real policy, real storage,
real memory and cognition), deterministic, and reports every violated clause
in one run. Seven scenarios carry `xfail(strict=True)` with the defect in the
reason, so the suite stays green while the defects stay visible;
`--runxfail` shows the real failures. When a remediation lands the marker must
be deleted in the same commit — a strict xfail that starts passing fails the
suite. Two markers (rename postcondition, HTTP status) must be removed when
`851b650e` is integrated: run in default mode on that tree, exactly those two
tests fail as `XPASS(strict)`, which is the intended tripwire.

It contradicts one existing test: `tests/test_step_skipped.py` pins
"all steps skipped → task COMPLETED" and "episode outcome completed" as
intended semantics. I did not modify it; changing it is a central decision
(§9, blocker 8).

---

## 2. What should be retained

| Contribution | Why | Evidence |
|---|---|---|
| PR #21 audit report, repro scripts, evidence | the best defect inventory; baseline numbers match mine exactly (2055 / 2053 / 2) | row 1 |
| PR #25 F05 / F06 / F10 fixes | containment and crash integrity; audit gates pass | row 4 |
| `851b650e` F04, F07, F08, F09, F11, F12 fixes | contract-level fixes with no semantic controversy: status-aware HTTP verification, approval payload binding, redirect boundary, bounded provider read, closed declaration vocabularies, finite JSON | rows 4–5 |
| `851b650e` F03 goal-level `work_skipped` blocker | correct direction: skipping avoids work, it does not perform it | §1.3 |
| `851b650e` goal-coverage gate | useful as an **intake filter** — cheap, catches the common case | §1.3 |
| PR #27 `requirements-dev.lock` and the workflow YAML in its PR comment | the repository has no CI at all; this is the first lane | §0 |
| Agent 11 `arion/resource/` as a **library** | pure, in-memory, zero I/O, 130 tests, reproducible benchmark; its boundaries are right ("a cache hit skips the planning call, never validation or authorization"; `RetryGovernor` honours `retry_safe=False`) | rows 6–7 |
| Agent 9 design | "T0 frozen registry" (authz, approvals, capability contract, containment, verification, locks, events) is the right backbone for my registration gates | design only |
| Agent 4 design | correction / contradiction / TTL machinery is the necessary complement to write-side rules: a false success must be retractable | design only |
| Agent 3 design | D1–D10 defect list; "achievement predicate" idea; its D1 and D2 match my measurements 1 and 4 | design only |
| Agent 10 design package | schema family, permission model, sandbox spec, benchmarks — as **design input**, not code | rows 2, 8 |
| Agent 10 invariant test | the cross-cutting gate for the central question | rows 2, 3, 5 |

## 3. What should be redesigned

1. **The success chain** (task → goal → episode → reflection → guidance →
   belief → strategy outcome). Design rules: my §5.7 R1–R3 and §9.8 S1–S5.
   This is the single highest-value change in the repository.
2. **Task-level `completed` for a task with no verified-successful step.** A
   terminal non-success state is needed (`abstained` / `blocked`); the
   candidate's goal-level blocker leaves the task row saying `completed`.
3. **Lexical goal coverage → completion evidence.** Keep the gate as a
   filter; add declared completion evidence and an independent read-back.
4. **`write_verified` / `append_verified`.** They trust the executor's
   self-report. Verification must be performed by a different actor (engine
   read-back or a second read-only capability).
5. **`verification.unverifiable`.** Make it reachable: a step whose evidence
   policy came from the `historical_default` fallback is `unverifiable`, or
   the step is refused.
6. **Belief attribution.** `avoid` from a failed episode must not become a
   policy claim.
7. **`tests/test_step_skipped.py`.** Encodes the semantics being removed;
   revise under a central decision, do not delete silently.
8. **Agent 11 `PlanningCache`.** A cached plan must respect plan-version
   fencing (ADR-048–056) and capability version pins; a cache hit must not
   resurrect a plan whose capability version was revoked. Redesign before any
   integration.
9. **Retry authority.** The engine, my recovery ladder and Agent 11's
   `RetryGovernor` are three retry policies; one must own the decision.

## 4. What should not be integrated

| Item | Reason |
|---|---|
| Any of the three `ADR-064-*` files under that number | three unrelated subjects already claim it (PR #25 / #27, PR #28, PR #29); numbering is the registry's |
| Agent 11 `arion/resource/` **into the engine** now | it is not wired; ad-hoc integration would create a second scheduler, a second model router and a second retry authority. Keep it as a library until the seams in §6 exist |
| The candidate's "F03 fixed" framing as evidence of closure | memory contamination remains (§1.3) |
| The candidate's `CONTINUOUS_LEARNING_DESIGN.md` ("bounded autonomous curiosity") | not reviewed by me; it proposes an autonomous loop, which this round forbids until approved |
| Any implementation of my design before §8 step 5 | skill confidence and learned procedures depend on verified outcomes; building them on the present success semantics would launder false success into skill confidence |
| `docs/architecture.md` edits from Agent 11 as the architecture of record | it is the only branch that touched the file; ownership should be central |

## 5. Which components overlap

| Component | Existing owner | Other contributions touching it | Conflict |
|---|---|---|---|
| `orchestration/engine.py` | baseline | PR #25 (420 changed lines), `851b650e` (279 further), my design (`PlanStep.kind`, expansion), Agent 3 (learning pass), Agent 11 (future planner seam) | four writers; semantics of `completed` are being changed by one of them |
| `capabilities/registry.py` | baseline | `851b650e` (+110, closed vocabularies), my manifest / immutable snapshot / versions | convergent, but two vocabularies could diverge |
| `capabilities/observations.py` | baseline | `851b650e` (finite JSON), my `observation_contract` | same requirement stated twice |
| Planners / routers | `intelligence/planner.py`, `model_planner.py`, `router.py` | `851b650e` (+186 / +13 / +11, new `goal_coverage.py`), my two-tier planning and L0–L6, Agent 11 `RoutingPolicy` / `ModelCatalog` | three planning surfaces and two model routers |
| Schedulers | `orchestration/scheduler.py` | Agent 11 `resource/scheduling.py`, Agent 3 "learning scheduler" | three schedulers |
| Memory | `memory/*`, `cognition/*` | Agent 4 LTM v2 (`mem_claims`, corrections, contradictions, FTS5), Agent 3 LessonCards, my `skill_outcomes` / `learned_procedures` | four memory models on one database |
| Persistent store | `state/store.py` | PR #25 (`intents` table), my 7 tables, Agent 4's 7 tables, Agent 3's learning-unit tables, Agent 11 (in-memory only) | schema ownership |
| Policy / authority | `orchestration/authz.py` | my grant ledger + `GrantGate`, Agent 11 admission (budget), Agent 9 approval policy, Agent 3 achievement predicate | budget must never be confused with authorization |
| Verification / success | `engine._verify` | `851b650e` coverage + HTTP status, my §5.7, Agent 3 achievement predicate, Agent 4 corroboration | four definitions of "achieved" |
| Sandboxes / evaluation | none | my doubles runner + digest-bound report, Agent 9 isolation and gates, Agent 11 `ExperimentLimiter`, Agent 3 shadow execution | four isolation models |
| Event vocabulary | `observability/events.py` (108 kinds) | `851b650e` (+1), my ~25 proposed kinds, Agent 11 retention R-4 | additive only; one registry needed |
| Documentation namespaces | — | ADR-064 ×3; `F01`–`F12` (issue-18) vs my former `F1`–`F12` (now `RF1`–`RF12`); `B01`–`B25` (mine) vs `B1`–`B10` (Agent 4); `T0`–`T3` (mine) vs `T0`/`T1`/`T2` (Agent 9) vs `T01`–`T30` (Agent 4 tests); `G1`–`G8` (mine) vs `G0`–`G6` (Agent 9) vs `G1`–`G13` (Agent 4); `L0`–`L6` (mine) vs `L0`–`L4` (Agent 9); `D1`–`D10` (mine, Agent 3, Agent 11 all use `D`-numbers) | the same letters mean different things in five documents |

## 6. Which interfaces must be standardized

1. **Success vocabulary.** One predicate "verified-successful" (step
   `SUCCEEDED` and not `unverifiable`); the meaning of `TaskStatus.COMPLETED`,
   `GoalStatus.COMPLETED`, `EPISODE_OUTCOMES`, `STRATEGY_OUTCOME_STATES`; a
   non-success terminal task state; a new episode outcome `abstained`; the
   keys of the episode `verification` summary (add `skipped`).
2. **ADR numbers.** Central registry. I removed the numbers from my §13.3 and
   list nine unnumbered candidates.
3. **Identifier namespaces.** Per-agent prefixes for findings, benchmarks,
   gates, tiers and decisions.
4. **Capability declaration vocabulary.** One closed set for `risk`,
   `side_effects`, resource kinds and verification policies — my
   `common.schema.json` enums — enforced at `CapabilityRegistry.register`.
5. **Observation contract.** Finite JSON; `outcome` vocabulary; byte cap.
6. **Planner seams.** Where goal coverage, skill expansion, binding, taint and
   bounds checks live; the `Planner.plan()` signature and `PlanningContext`.
7. **Model routing.** One router. Agent 11's tier selection must be an input
   to `intelligence/router.py`, not a second router.
8. **Scheduling.** One scheduler; budget ranking is an input to it.
9. **Storage.** One migration seam and table-name prefix; one owner for
   `state/store.py` schema changes.
10. **Events.** One additive registry.
11. **Budget versus authority.** A typed admission that the policy layer can
    only tighten; a budget refusal is never an authorization decision and an
    authorization is never a budget.
12. **Trust / confidence.** One model for "how much to trust a memory or a
    skill": my Beta posterior, Agent 4's trust tiers and Agent 3's
    corroboration must be reconciled.
13. **Known-defect gates.** One central list of strict-xfail gates and what
    each one actually closes (the candidate's "F03 fixed" is the counter-example).
14. **CI.** One workflow, hash-locked dependencies, and a rule for who may add
    workflow files (PR #27 could not: the App token lacks `workflows`).

## 7. Which tests provide independent evidence

| Evidence | What it proves | Also reported by |
|---|---|---|
| `tests/test_no_false_success_invariant.py` (new) | the central invariant, clause by clause, at baseline and on the candidate | issue-18 F01–F04 (goal-level); Agent 3 D1, D2 |
| Baseline suite, 2055 / 2053 / 2 | the baseline is green and the audit's baseline count is right | PR #21, Agent 9 |
| Candidate suite, 2577 / 2574 / 3 | the candidate's own suite is green, including its 12 "fixed gates" | `851b650e` docs |
| Agent 11 suite, 2185 / 2183 / 2 | the library does not disturb the baseline; their "2,180" figure is five short of the collected count | PR #29 |
| Agent 11 benchmark re-run | their workload table is reproducible exactly; overhead figures are machine-dependent | PR #29 |
| Paraphrase probe (throw-away) | the lexical coverage gate is not a boundary | — |
| Schema validation (8 schemas, 9 examples, 9 links, 9 mutations) | the schema family is internally consistent | — |
| Two denial controls in the invariant test | authorization and approval boundaries still hold at baseline and on the candidate | — |

## 8. Proposed integration sequence

0. **Central decisions first:** ADR registry, success vocabulary (§6.1), ID
   namespaces, CI ownership. Nothing else should merge before these.
1. **Land CI** (PR #27's lock file and the workflow from its PR comment), so
   that every later step has a non-local gate.
2. **Land PR #21** (audit + strict-xfail gates): pin the defects before fixes.
3. **Land PR #25** (F05 / F06 / F10): containment and crash integrity; it
   does not depend on the success-semantics change.
4. **Land `851b650e` in two slices:** (a) F04, F07, F08, F09, F11, F12 and
   the goal-level `work_skipped` blocker; (b) the goal-coverage gate as an
   intake filter, with its limits documented. Open a PR for it — it has none.
5. **Land the success-derivation change** (my §5.7 R1–R3, §9.8 S1–S5): task
   non-success terminal state, episode `abstained`, write rules for guidance,
   beliefs and strategy outcomes, `unverifiable`, belief attribution,
   independent read-back. Revise `tests/test_step_skipped.py` in the same
   change. Remove the two xfail markers that step 4 makes pass; the remaining
   five must turn green here.
6. **Data migration for existing databases:** find episodes with outcome
   `completed` and no verified-successful step (or with skipped steps),
   supersede the beliefs and strategy outcomes derived from them. Without this
   step, every database that has run the baseline keeps its false beliefs.
7. **Land Agent 4's correction / contradiction layer** (retraction), which
   step 6 needs and future false successes will need.
8. **Integrate Agent 11 through the standardized seams** (router, scheduler,
   retry, one budget authority) — after step 5, because budget-aware learning
   must not learn from false successes.
9. **Only then** start my capability system (M10-A…F). Skill confidence and
   learned procedures are only as good as the success semantics under them.
10. **Agent 9's self-improvement last**: its frozen T0 registry should be the
    system that steps 1–9 produced.

## 9. Remaining safety blockers

1. **False success at baseline** — seven reproduced violations (§1.2). The
   answer to the central question is yes.
2. **The candidate remediation leaves memory contaminated** — five of ten
   invariant scenarios still fail there; `prefer` guidance and "achievable"
   beliefs are still written from tasks that did no work.
3. **Lexical goal coverage is bypassable by paraphrase** (§1.3).
4. **Mutation verification trusts the executor** — a capability that lies is
   believed.
5. **`verification.unverifiable` is unreachable** — "no evidence" is silently
   promoted to a shape check.
6. **No CI** — every green result from every agent is local; PR #27's workflow
   could not be pushed (the App token lacks `workflows` permission).
7. **Three `ADR-064` files** exist on three branches.
8. **An existing test pins the false-success semantics**
   (`tests/test_step_skipped.py`); it must be revised by decision, not
   deleted.
9. **No migration for false beliefs already written** to existing databases.
10. **My audit missed issue-18 F11 and F12** (unknown `risk` / `side_effects`
    fail open; non-finite observations accepted). Both are closed in the
    design and recorded in §1.3 of the design document; the runtime still has
    them at baseline.
11. **The candidate branch has no PR** and carries two design documents I did
    not review, one of which proposes autonomous curiosity.
12. **No owner for `docs/architecture.md`** — one branch edited it.

---

## Appendix — contributions surveyed

| Branch | Commit | PR | Nature | Independent check |
|---|---|---|---|---|
| `arena/b976ac2b-arion` | `5e87162` + this round | none | design package, schemas, sandbox spec, benchmarks; invariant test | rows 2, 3, 8 |
| `arena/82c68d7f-arion` | `1bbad35` | #21 | audit report, repro scripts, 12 strict-xfail gates | baseline count matches |
| `arena/8f47cc1a-arion` | `7c3bce9` | #25 | implementation: F05 / F06 / F10; `ADR-064` in-doubt mutation fencing | row 4 |
| `arena/54b03334-arion` | `563f7f4` | #27 | CI lane: lock file, `.gitignore`; workflow blocked | repository has 0 workflows |
| `arena/851b650e-arion` | `9589780` | none | implementation on top of #25: F01–F04, F07–F09, F11, F12; design docs | rows 4, 5; §1.3 |
| `arena/9ec54f5d-arion` | `7c68303` | #29 | implementation: `arion/resource/` library; `ADR-064` resource governor; benchmarks | rows 6, 7 |
| `arena/39a8d010-arion` | `89bfecf` | #28 | design: safe self-improvement; `ADR-064` | design only |
| `arena/774aeba4-arion` | `c25390d` | none | design: LTM v2 | design only |
| `arena/b359d664-arion` | `c68132e` | none | design: continuous learning engine | design only; D1 / D2 match |
| `project/2026-10-31-charter-roadmap` | `9909988` | #16 (draft) | project charter | not reviewed |
