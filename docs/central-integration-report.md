# ARION — Central Integration and Validation Report

**Round:** central integration & validation
**Reviewer baseline:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (= `origin/main`)
**Branch:** `arena/640c8b53-arion` (active; HEAD at baseline, M10 work uncommitted)
**Date:** 2026-12-03
**Raw evidence:** [`docs/evidence/integration-verification.md`](evidence/integration-verification.md), [`docs/evidence/false-success-chain.json`](evidence/false-success-chain.json)
**Permanent gate:** [`tests/test_false_success_knowledge_chain.py`](../tests/test_false_success_knowledge_chain.py)

Optimizing for reliability, measurable capability and architectural coherence.
Not for feature count. Where a contribution adds surface without changing
behaviour, this report says so.

---

## 0. The two findings that change the integration plan

**Finding A — there is no CI at all.**
`gh api repos/yashmitvats1-hash/Arion/actions/workflows` returns
`{"total_count":0,"workflows":[]}`. No `.github/` directory on main or on any of
the six PR branches. Every test claim in this round, including mine, is **local
only**. No PR has a green check because no checks exist. Six agents reporting
"the suite passes" is six unreplicated single-machine observations, not a
quality signal. This is the highest-leverage missing piece in the project and
it is nobody's assigned task.

**Finding B — a claimed fix is not fixed, and it is a data-corruption bug.**
PR #27 lists F10 in `FIXED_GATES`. I re-ran it twice: deterministic failure.
A non-retry-safe append is applied twice after a hard crash
(`BASE` → `BASEA` → `BASEAA`), `recovery_records: 0`, goal status **completed**.
The branch's own suite exits **1**. This must not be integrated as-is.

Both findings point the same way: the project's bottleneck is **verification
infrastructure**, not capability surface.

---

## 1. Per-contribution review

All six contributions branch from the identical baseline `8e490ef`. No baseline
divergence. Tests below were re-run by me; commands in the evidence file.

### Agent 17 — predictive world model (this branch, mine)

| field | value |
|---|---|
| baseline | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| branch | `arena/640c8b53-arion` |
| latest commit | **none — HEAD is still the baseline.** All work is untracked/uncommitted |
| pushed | **no** (no upstream) |
| PR | **none** |
| dependencies on others | none (stdlib + existing `arion/` only) |
| authorization boundary | preserved — `git diff -- arion/` is empty; no production code changed |
| local tests | 2100 passed, 2 skipped, 8 xfailed (210.56 s) |
| CI tests | none exist |

Delivered: 5 spec/audit/benchmark/comparison/risk docs, a contested ADR, a
30-case benchmark with 4 adapters, 2 read-only audit scripts, 42 benchmark/audit
tests, and now the false-success gate.

**Incomplete / unverified claims.** The `0.9988` reference-adapter score is
**co-designed design validation, not generalization** — the adapter and the
cases were written together. It must never be quoted as a capability measure.
The `wm_*` schema and `world.*` events are **specified, not implemented**; no
`arion/` module imports the benchmark. My ADR number 064 is contested and must
be renumbered by the central registry, not defended.

**Recommendation: RETAIN the measurement and audit artifacts; HOLD the ADR
number; DO NOT INTEGRATE the `wm_*` schema yet.** The benchmarks and probes are
the valuable part — they are falsifiable and they run. The schema is a proposal
that should wait until the false-success defect is fixed, because a world model
that learns from a memory layer which manufactures false success would inherit
the defect and amplify it.

### Agent 11 — resource governor (PR #29)

| field | value |
|---|---|
| baseline | `8e490ef` |
| branch / head | `arena/9ec54f5d-arion` / `7c68303398232e499bbb5ee9c510d3b87794ca14` |
| pushed / PR | yes / **#29 open** |
| dependencies | none |
| authorization boundary | **preserved and explicitly disclaimed** — governor docstring: "never executes anything and never authorizes anything" |
| local tests | **2183 passed, 2 skipped**, 227.78 s, exit 0 |
| CI tests | none exist |

11 modules, 6260 added lines, 8 test files, 0 deletions.

**The critical fact: it is not wired in.** Neither `bootstrap.py` nor
`engine.py` imports `arion.resource`. This is a well-tested **standalone
library** that changes **no production behaviour**. It is honest about this —
the docstring says "integration milestone wires this into the engine".

**Overlaps:** `resource/scheduling.py` (`rank`, `priority`, `rank_with_budget`)
vs the existing `orchestration/scheduler.py::StepScheduler`;
`resource/model_policy.py` (`select_route`, `ModelCatalog`) vs
`intelligence/router.py::ModelRouter`; `resource/limits.py::RetryGovernor` vs
the engine's existing `max_attempts` / `retry_safe` gating.

**Recommendation: RETAIN as a library; REDESIGN the integration boundary before
wiring.** Do not let a second scheduler and a second router become live
alongside the existing ones. Wiring must route *through* `StepScheduler` and
`ModelRouter`, not beside them. The retry governor must not become a second
authority over `retry_safe` — that is a mutation-safety invariant, not a
spending decision.

### Agent 9 — safe self-improvement (PR #28)

| field | value |
|---|---|
| baseline | `8e490ef` |
| branch / head | `arena/39a8d010-arion` / `89bfecf95702769107c3e995a768b10b78d1d818` |
| pushed / PR | yes / **#28 open** |
| dependencies | none |
| authorization boundary | preserved — docs only, no code |
| local tests | not applicable (docs only) |
| CI tests | none exist |

7 documents + README + ADR, 2512 added lines, **zero code**. Every document is
explicitly labelled "Design" or "Read-only audit". This is unusually honest
scoping and it should be rewarded, not penalized for having no implementation.

**Overlaps:** its `04-evaluation-framework.md` §2 G1 "anti-vaporware gate" and
§3 "GX — detecting improvements that game the benchmark" cover exactly the
threat my benchmark harness already defends against with an AST answer-key
leak check. Two independent designs converged on the same defense — that is a
strong signal the defense is real and should be **standardized once**.

**Recommendation: RETAIN as the normative design for evaluation gates; DO NOT
INTEGRATE any self-improvement executor.** A system that currently cannot tell
whether it completed a task must not be given the ability to patch itself.
Sequence this strictly after the false-success fix. Adopt its G1/GX gate
definitions now as the project-wide benchmark standard.

### Agents on in-doubt mutation fencing (PRs #25 and #27)

| field | value |
|---|---|
| baseline | `8e490ef` (both) |
| #25 branch / head | `arena/8f47cc1a-arion` / `7c3bce901ac84005e3a3b382fb7072da643a71ca` |
| #27 branch / head | `arena/54b03334-arion` / `563f7f4dafaf32440b96c56f54711c63b39ef10d` |
| relationship | **#25 is an ancestor of #27** — stacked, not competing |
| pushed / PR | yes / both open |
| dependencies | #27 depends on #25; #27 also absorbs #21's audit artifacts |
| authorization boundary | **preserved** — `authz.py` and `bootstrap.py` untouched |
| local tests (#27) | **1 failed, 2203 passed, 2 skipped, 9 xfailed**, 237.63 s, **exit 1** |
| CI tests | none exist |

Real, substantial production work: a `dir_fd`-walked directory boundary that
closes the F05/F06 TOCTOU symlink class, mutation intents, in-doubt fencing,
durability tests. F05 and F06 verify as genuinely fixed. The `dirfs.py`
containment design (never re-enter the path namespace by name; `O_NOFOLLOW |
O_DIRECTORY` per component; `O_CREAT|O_EXCL` staging; identity-gated cleanup;
fail-closed on platforms lacking the primitives) is the strongest engineering
in the round.

**Unverified claim:** F10 is listed as fixed and is **not** fixed — see
Finding B. Deterministic, reproduced twice, plus a direct probe.

**Recommendation: RETAIN #27 (supersedes #25) after F10 is genuinely fixed or
honestly re-classified as open. DO NOT INTEGRATE with a red suite.** Close #25
as superseded rather than merging both. The F10 gate must move back to
`UNFIXED_GATES` until a real fix lands — moving a gate to `FIXED_GATES` is a
claim, and claims need evidence.

### Issue #18 audit (PR #21)

| field | value |
|---|---|
| baseline | `8e490ef` |
| branch / head | `arena/82c68d7f-arion` / `1bbad351f6fd9f37d996a05351457eb374ac3365` |
| pushed / PR | yes / **#21 open** |
| dependencies | none |
| authorization boundary | preserved — audit only, no production change |
| local tests | **2063 passed, 2 skipped, 12 xfailed**, 204.62 s, exit 0 — **claim verified exactly** |
| CI tests | none exist |

12 confirmed defects with executable counterexamples, hostile-input negative
controls, and strict-xfail gates. The methodological quality is high: positive
controls, negative controls, and a refusal to convert a defect into a pass by
editing the assertion.

**Recommendation: RETAIN the audit and probes as the project's defect register.
SUPERSEDE its test file with #27's version** (four of five shared files are
byte-identical; only the gate file diverged). Merging #21 after #27 would revert
#27's gate reclassification.

### Charter / roadmap (PR #16, draft)

| field | value |
|---|---|
| baseline / head | `8e490ef` / `9909988c45c4603d7543e4eaa3aa427d5e837ef1` |
| pushed / PR | yes / **#16 draft** |
| scope | docs only: charter, roadmap, workstreams |
| tests | not applicable |

**Recommendation: RETAIN as planning context; keep draft.** It should record the
ADR registry decision and the CI requirement, since it is the natural home for
both.

---

## 2. RETAIN

1. **PR #21's defect register and executable probes** — the authoritative list
   of what is actually broken. Verified.
2. **PR #27's `dirfs.py` containment boundary and durability tests** — real
   security improvement, F05/F06 verified fixed. Conditional on F10 honesty.
3. **PR #29's resource library** — clean, well-tested, correctly disclaims
   authority. As a library only.
4. **PR #28's evaluation-gate definitions (G1, GX)** — adopt as the project-wide
   benchmark standard now, independent of the self-improvement executor.
5. **Agent 17's benchmark harness, audit probes, and the new false-success
   gate** — falsifiable, runnable, and the only artifacts that measure the
   knowledge-reliability defect end to end.
6. **The strict-xfail-with-controls convention** — used independently by #21 and
   by my gate. It is the right pattern and should be mandatory.

## 3. REDESIGN

1. **The outcome→knowledge derivation.** `episode_outcome_for` maps scheduler
   completion to epistemic success. It must distinguish *terminal* from
   *achieved*. This is the single highest-value change in the project.
2. **PR #29's integration boundary.** Route through the existing
   `StepScheduler` and `ModelRouter`; do not instantiate parallel authorities.
   `RetryGovernor` must not override `retry_safe`.
3. **Belief supersession.** `persist_belief` only supersedes on *strictly
   higher* confidence, so a false belief recorded at 0.9 is a permanent ratchet
   — later contradictory evidence at lower confidence cannot displace it.
   Contradiction needs a retraction path, not a confidence contest.
4. **The ADR numbering process.** Four agents independently chose 064 because
   nothing allocates numbers. The registry must exist before the next ADR.
5. **F10's crash/append recovery.** Zero recovery records after a duplicated
   non-retry-safe mutation means the intent journal is not covering this path.

## 4. DO NOT INTEGRATE

1. **PR #27 as it stands** — its own suite exits 1. Fix or re-classify F10 first.
2. **PR #25 separately** — superseded by #27; close it, do not merge both.
3. **PR #21's version of `test_issue18_audit_regressions.py`** — superseded by
   #27's; merging it after #27 reverts the reclassification.
4. **Any self-improvement executor (PR #28's SI-1/SI-2/SI-3)** — not while the
   system cannot distinguish achieved from unachieved work.
5. **The `wm_*` world-model schema (my own spec)** — a world model that learns
   from a memory layer that manufactures false success inherits and amplifies
   the defect. Measurement first, schema later.
6. **`filesystem.move` / rename capability** — adding it would paper over F01
   instead of fixing the planner's silent substitution of a read for an
   unsupported mutation. Fix the substitution first.
7. **Any fourth ADR-064** — all four must be renumbered by the registry.

## 5. Overlapping components

| concern | existing on main | independent implementations | risk |
|---|---|---|---|
| **scheduling** | `orchestration/scheduler.py::StepScheduler` | #29 `resource/scheduling.py` (`rank`, `rank_with_budget`) | two live schedulers |
| **model routing** | `intelligence/router.py::ModelRouter` | #29 `resource/model_policy.py` (`select_route`) | two routing authorities |
| **retry / attempt limits** | engine `max_attempts`, `retry_safe` | #29 `resource/limits.py::RetryGovernor` | spending gate overriding a safety invariant |
| **memory / knowledge** | `memory/*` + `cognition/*` | my M10 `wm_*` proposal; #28's evaluator artifacts | three belief stores |
| **evaluation / benchmarks** | none | #28 G1/GX framework; my `benchmarks/world_model` harness | duplicate, divergent gate definitions |
| **mutation recovery** | `state/store.py` recovery | #25/#27 `state/intents.py` | must be one journal, not two |
| **defect gates** | none | #21 gates; #27 gates; my false-success gate | overlapping F01/F03/F04 coverage |
| **ADR numbering** | 001–063 | four claimants to 064 | silent collision, no git conflict |
| **architecture doc** | `docs/architecture.md` | #29 (+41 lines @1705/1764); mine (@1733) | interleaved appends |

Note on the defect gates: #21, #27 and my gate all cover F01/F03/F04. This is
**deliberate redundancy, not waste** — #21/#27 probe at the capability level,
mine probes the full goal→belief→next-decision chain. They should coexist, but
the overlap must be declared so a future fix updates all three.

## 6. Interfaces to standardize

1. **`Outcome` — separate terminal status from achievement.** The core missing
   type. Something like `terminal_state ∈ {completed, failed, …}` alongside
   `achievement ∈ {achieved, unachieved, unknown}` and `evidence ∈ {verified,
   unverified, skipped, denied}`. Only `achieved ∧ verified` may produce
   success knowledge. This one interface resolves F01/F03/F04/D9-GAP together.
2. **Knowledge-writer contract.** One rule for every producer of beliefs:
   a belief asserting success must carry provenance to a *verified* postcondition.
   Applies to `memory/`, `cognition/`, and any future `wm_*`.
3. **Belief retraction.** A supersession path that can lower confidence when
   evidence contradicts, not only raise it.
4. **Benchmark gate schema.** One definition of proof-test, no-regression, and
   anti-gaming checks, shared by #28's evaluator and my harness. Include the
   AST answer-key leak check as a required control.
5. **Resource-admission interface.** One `admit()` consulted by `StepScheduler`,
   returning advice; `PermissionPolicy` stays the sole authorization authority.
6. **ADR registry.** An allocation file plus a CI check that fails on duplicate
   numbers.
7. **Verification-policy vocabulary.** `KNOWN_VERIFICATION_POLICIES` is the
   authority; `http.get`'s `schema_keys ["status","body"]` must not be able to
   express "500 is success". Needs a status-aware policy, not a shape check.

## 7. Tests providing independent evidence

| test artifact | what it proves | status |
|---|---|---|
| `tests/test_false_success_knowledge_chain.py` (new) | end-to-end goal→task→episode→reflection→belief→next-cycle guidance | **5 controls pass, 8 strict xfails** |
| `scripts/audit_false_success_chain.py` (new) | same chain, pytest-free, JSON evidence | 5 scenarios measured |
| `tests/test_world_model_benchmarks.py` + `test_world_model_audit.py` | 30 causal cases, AST leak check, 8 baseline probes | 42 passed |
| PR #21 `tests/test_issue18_audit_regressions.py` | 12 capability-level defects + 9 hostile controls | 2063 passed / 12 xfailed, verified |
| PR #27 durability + containment suites | F05/F06 closed; F10 **still open** | 1 failed / 2203 passed |
| PR #29 `tests/test_resource_*.py` | governor library behaviour | 2183 passed |

**Why the new gate is trustworthy.** An xfail that fails because the harness
crashed is worthless. Running with `--runxfail` shows all 8 fail on **real
assertions with diagnostic messages**, e.g.:

```
AssertionError: a rename that never happened produced 'prefer' guidance:
                [('filesystem.read', 'read', 'source.txt')]
AssertionError: goal believed both achievable and failed: ['read notes.txt']
AssertionError: nothing established the outcome, yet the reflection is 'high' confidence
```

`strict=True` means a fix turns the suite **red** until the marker is
deliberately removed. The gate cannot rot into an ignored skip.

**The deliberate non-conflict.** `tests/test_step_skipped.py` pins
all-skipped → `COMPLETED` as *intended*: a task must reach a terminal state, not
dangle. My gate does **not** contradict it and does not assert that an
all-skipped task must be FAILED. It constrains only what is **learned** from
that state. Both suites pass simultaneously (verified: 2100 passed includes
both). The fix belongs in `episode_outcome_for` / reflector / deriver, **not**
in the engine's terminal-state rule. A control test
(`test_skip_semantics_unchanged_terminal_completed`) locks that compatibility in.

## 8. Proposed integration sequence

Ordered by risk reduction per unit of change. Each step is independently
verifiable and none requires merging another agent's branch early.

**Step 0 — verification infrastructure (blocks everything else).**
Add a GitHub Actions workflow running `pytest -o addopts="" -q` on PR and push,
pinned via #27's `requirements-dev.lock`. Add the duplicate-ADR-number check.
Until this exists, no integration claim is independently verified.

**Step 1 — central ADR registry.**
Allocate 064–067 to the four claimants; mine is withdrawn from 064 and takes
the last allocation. Record the allocation in PR #16. Pure bookkeeping, zero
runtime risk, unblocks every doc PR.

**Step 2 — land the defect register and the knowledge gate.**
Merge #21's audit artifacts (or #27's identical copies) plus my
`test_false_success_knowledge_chain.py`. No production change; establishes the
measurement baseline that Step 3 must move.

**Step 3 — fix the outcome→knowledge derivation.** The core reliability fix.
Introduce the achievement/evidence distinction; make success knowledge require
verified evidence. Success criterion: the 8 strict xfails XPASS and are
converted to ordinary passing tests **in the same PR**, while
`test_step_skipped.py` and the 5 controls stay green.

**Step 4 — resolve F10 honestly, then land #27.**
Either fix crash/append recovery (success: `recovery_records > 0`, journal
stays `BASEA`) or move F10 back to `UNFIXED_GATES`. Then merge #27, close #25
as superseded, and do not merge #21's diverged gate file.

**Step 5 — belief retraction.**
Allow contradictory evidence to lower confidence. Requires Step 3, or the
system will keep manufacturing the contradictions it then has to retract.

**Step 6 — standardize the benchmark gate schema.**
Adopt #28's G1/GX definitions; refactor my harness onto them. Merge #28's docs.

**Step 7 — wire the resource governor.**
Only after Steps 0–4, through `StepScheduler`/`ModelRouter`, with
`PermissionPolicy` untouched and `retry_safe` outside the governor's authority.

**Step 8 — world-model schema, then self-improvement.**
`wm_*` only once knowledge is trustworthy. A self-improvement executor last,
gated on #28's evaluation framework being live.

## 9. Remaining safety blockers

| # | blocker | severity | evidence |
|---|---|---|---|
| B1 | **No CI.** No claim in this round is independently verified. | **critical** | `actions/workflows` → `total_count: 0` |
| B2 | **False success becomes durable knowledge** and steers later decisions. | **critical** | S1/S2/S3/S5; 8 strict xfails |
| B3 | **F10 duplicated non-retry-safe append**, claimed fixed, goal reports completed. | **critical** | `BASEAA`, `recovery_records: 0`, exit 1 |
| B4 | **Contradictory active beliefs** — same goal both achievable and failed. | high | S2, four simultaneous beliefs |
| B5 | **False belief ratchet** — 0.9 cannot be corrected downward. | high | `persist_belief` strictly-higher-only |
| B6 | **HTTP 500 verifies as success** via shape-only `schema_keys`. | high | S3 |
| B7 | **Four ADR-064 documents**, no git conflict to catch it. | medium | four filenames, main max 063 |
| B8 | F07 approval fingerprint omits payload; F08 redirect boundary bypass; F09 unbounded provider read; F11 taxonomy fail-open; F12 non-finite floats. | high | #21 `UNFIXED_GATES`, verified still open |
| B9 | **Two schedulers / two routers** if #29 is wired naively. | medium | interface inspection |
| B10 | My M10 work is **uncommitted and unpushed** — it exists only in this sandbox. | medium | HEAD = baseline, no upstream |

**On B10:** the earlier commit `7a91a3b` from a previous sandbox instance does
not exist in this clone (`git cat-file -t` → fatal; reflog shows only `clone`
and `checkout`). The artifacts survive as untracked files. They should be
committed to this branch to avoid a second loss.

---

## 10. Bottom line

The round produced **one genuinely strong security improvement** (#27's
containment boundary), **one honest and useful defect register** (#21), **one
clean but unwired library** (#29), **one honest design package** (#28), and
**measurement artifacts** (mine). It also produced a **claimed fix that is not
fixed** and a **project with no CI**.

The most valuable thing this round can deliver is not another subsystem. It is
the demonstration that Arion currently **cannot distinguish having finished
from having succeeded** — and a permanent, self-invalidating test that will
stay red until that is true. Nine of the ten safety blockers above are
downstream of that one confusion or of the absence of CI to catch it.

Fix the distinction, prove it with the gate, and put the gate in CI. Everything
else in the integration sequence is easier afterwards, and several of the
proposed subsystems become safe to build only once it is done.
