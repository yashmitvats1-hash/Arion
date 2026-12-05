# Round 2.2 — closing the false-success loop

Branch `arena/59278080-arion`, base `main` = `8e490ef`. This round implements the
canonical outcome contract written in [`canonical-outcome-truth.md`](canonical-outcome-truth.md),
reproduces the defects it targets on the pristine base, and shows them gone on the fixed tree.

## 1. What was wrong

On `main`, a step counted as success whenever the capability returned something
(`non_empty` / `schema_keys`) or whenever it was skipped by memory guidance. A task
completed when every step was "handled", and that completion was promoted into
positive knowledge (a `completed` episode, a high-confidence reflection, `prefer`
guidance, an "achievable" belief). The reproduction harness
(`scripts/repro_chains.py`, 15 cases / 25 observations) violates the contract in
**22 of 25** observations on `8e490ef` (`results/repro_before.json`).

## 2. What the fix does

### 2.1 One outcome per step (`arion/state/models.py`)

New terminal statuses next to `SUCCEEDED / FAILED / SKIPPED`:

| status | meaning |
|---|---|
| `DENIED` | authorization refused (policy, boundary, risk, human) — a decision, not an error |
| `UNVERIFIABLE` | executed, but nothing authoritative established the requested outcome |
| `IN_DOUBT` | a non-retry-safe mutation was attempted and its outcome is not durably settled |
| `NOT_RUN` | never dispatched (unsatisfied prerequisite, or the task stopped first) |

`PlanStep.optional` marks a step the plan does not require. `task_achieved(task)` is the
single completion predicate (P1 every required step `SUCCEEDED`; P2 no step `IN_DOUBT`),
shared by the engine and the memory layer.

### 2.2 Evidence, not reports (`arion/orchestration/engine.py`)

* **Mutations** — the executor's own report is never evidence. The engine reads the planned
  bytes back from the requested path inside the capability's sandbox root. When the effect
  is not bytes at a filesystem path, it asks the capability for a *separate*, read-only
  post-state observation through the optional `observe_effect(action, params) -> bool | None`
  hook. No observation → `UNVERIFIABLE`.
* **Reads** — a filesystem read or listing is verified against bytes the engine reads back
  itself (content, size, directory entries). HTTP is authoritative on a 2xx status plus the
  declared schema. Anything else needs a separate re-observation through the optional
  `observe_read(action, params, reported) -> bool | None` hook (`git`, `search` implement
  it). Identity alone — the observation naming the requested resource — is necessary but
  never sufficient.
* **No declared evidence** — a step that declares no verification anywhere resolves to
  `NO_EVIDENCE_POLICY` (not the historical `non_empty`), and `PlanStep.to_dict()` keeps an
  absent policy absent across a save/load roundtrip.

### 2.3 Completion and knowledge

* A required step that is not `SUCCEEDED` fails the task with a canonical reason
  (`required_step_<status>`, `mutation_in_doubt`); a skip never satisfies a required
  dependent; an open `mutation.requires_recovery` record fences the task.
* A goal is `COMPLETED` only when its latest plan version has an achieved task.
* One promotion contract (`arion/memory/promotion.py`, K1–K4) gates `prefer` guidance,
  "achievable" beliefs and success reflections; denials mint only permission beliefs;
  execution failures mint only "fails (<category>)" beliefs; skipped / unverifiable /
  in-doubt / not-run outcomes mint nothing about the resource. An `avoid` learned from a
  failure is retired when newer evidence contradicts it.
* Memory never skips or substitutes a required step whose resource the goal text names.

## 3. Results on the fixed tree

| check | command | result |
|---|---|---|
| full suite | `pytest -q` | **2099 passed, 2 skipped, 8 xfailed, 0 failed** (base: 2053 passed, 2 skipped) |
| canonical gate | `pytest tests/test_canonical_outcome_contract.py --runxfail -q` | **32 passed** (base: 19 failed, 10 passed) |
| Round 1 gate, normal | `pytest tests/test_false_success_end_to_end.py -q` | 13 passed, 8 xfailed (base: 1 passed, 20 xfailed) |
| Round 1 gate, gate mode | `… --runxfail` | 13 passed, 8 failed (base: 1 passed, 20 failed) |
| reproduction, base `8e490ef` | `scripts/repro_chains.py … --label before` | **22 of 25 violate** |
| reproduction, fixed tree | `scripts/repro_chains.py … --label after` | **0 of 25 violate** |

The 8 xfails are Round 1 clauses outside this round's contract and still open: three about
goal adequacy (a plan that does not implement the goal completes it) and five about
boundaries (non-finite observations, off-policy redirect hops, declarations outside the
closed vocabulary, unbounded provider reads, approval not bound to one payload).

## 4. Legacy tests changed, and why

* **Test doubles now provide evidence.** A double that reported success without reading or
  writing anything now really reads the file, or exposes an explicit observation hook
  (`observe_read` / `observe_effect`). Without evidence the engine is required to answer
  `UNVERIFIABLE`.
* **Expectations moved to the canonical vocabulary**: `DENIED` instead of `FAILED` for a
  refusal; `NOT_RUN` instead of `FAILED` / `PENDING` for a step that never ran; `IN_DOUBT`
  instead of `FAILED` for an unsettled non-retry-safe mutation; `unverifiable` instead of
  `non_empty` for a read with no declared evidence.
* **Skip-as-success removed**: `tests/test_step_skipped.py` and `tests/test_replanning.py`
  now assert that a skipped required step fails the task and leaves the goal `ACTIVE`; a
  new test covers the optional case (an optional skip blocks nothing).
* **In-doubt is not replayed**: `tests/test_checkpoint_retention.py` now asserts that a
  mutation interrupted by a crash is fenced as `IN_DOUBT` and never repeated.

## 5. Limitations and risks

* **Delegated observation is weaker than the engine's own read-back.** `observe_read` /
  `observe_effect` are second calls into the capability's own code. They refute a one-off
  or replayed fabrication and make "no observation" the fail-closed default, but a
  capability that lies consistently still passes. Only the engine's read-back of filesystem
  bytes is independent of the capability.
* **Non-filesystem, non-HTTP reads** (`git`, `search`, custom) are authoritative only
  through that hook.
* **Scheduler-owned runs** that stop early can leave later steps `PENDING` rather than
  `NOT_RUN`.
* **Gate-side adjustments** made earlier in this round remain: `c01` / `c02` goals no
  longer name resources, `c03` seeds a prior failure, `c10`'s flaky read really reads the
  file, and `c11` / `c12` assert `achieved` explicitly.
* **Decisions D1–D5** of the Round 2.1 report were implemented as documented there; they
  have not been confirmed by the user.
* `HISTORICAL_DEFAULT_POLICY` is no longer returned by `resolve_verification_policy`; it is
  kept only as the rehydration fallback for a step whose policy was absent.

## 6. Files

* `scripts/repro_chains.py` — 15-case reproduction harness (one process per case).
* `results/repro_before.json`, `results/repro_before.log` — pristine `8e490ef`.
* `results/repro_after.json`, `results/repro_after.log` — fixed tree.
* `../canonical-outcome-truth.md` — the contract this round implements.
