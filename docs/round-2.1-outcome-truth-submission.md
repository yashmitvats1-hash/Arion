# Round 2.1 Submission — Canonical Outcome Truth (Agent 17)

**Baseline:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
**Branch:** `arena/640c8b53-arion` (active; HEAD at baseline, work uncommitted, not pushed, no PR)
**Date:** 2026-12-03

| deliverable | artifact |
|---|---|
| 1. canonical state/outcome definitions | [`docs/outcome-truth-contract.md`](outcome-truth-contract.md) §2 |
| 2. goal-completion predicate | §3 + `completion_verdict()` |
| 3. knowledge-promotion predicate | §4 + `promotion_verdict()` |
| 4. reproducible regression tests | [`tests/test_outcome_truth_contract.py`](../tests/test_outcome_truth_contract.py) |
| 5. before-and-after evidence | [`docs/evidence/outcome-truth-before-after.txt`](evidence/outcome-truth-before-after.txt) |
| 6. code locations requiring correction | contract §5 (L1–L13) |
| 7. interface conflicts | contract §6, audited against **latest** heads |
| 8. integration sequence | contract §7 |
| 9. unverified assumptions | contract §8 (nine stated) |

Executable spec: [`tests/outcome_contract_reference.py`](../tests/outcome_contract_reference.py)
Probes: `scripts/audit_outcome_truth_matrix.py`, `scripts/audit_belief_dynamics.py`
Evidence: `docs/evidence/outcome-truth-matrix.json`, `docs/evidence/belief-dynamics.json`

## Freeze compliance

```
git diff --name-only -- arion/     → 0 files
git rev-parse HEAD                → 8e490ef (unchanged)
```

No production code modified. No branch merged. No ADR number claimed. No new
subsystem. The reference predicate lives in `tests/` and is imported only by
tests. The world model was **not** expanded, per my assignment.

## Test results — all LOCAL (no CI exists)

| command | result | exit |
|---|---|---|
| `.venv/bin/python -m pytest -o addopts="" -q` | **2127 passed, 2 skipped, 30 xfailed**, 217.66 s | 0 |
| `... tests/test_outcome_truth_contract.py -o addopts="" -q` | **27 passed, 22 xfailed**, 2.95 s | 0 |
| `... tests/test_outcome_truth_contract.py -o addopts="" -q --runxfail` | 22 failed, 27 passed — all on real assertions | 0* |
| `... test_step_skipped.py test_false_success_knowledge_chain.py test_outcome_truth_contract.py` | **38 passed, 30 xfailed** — coexistence proven | 0 |

\* diagnostic run, not a gate run.

**GitHub Actions: still none.** `gh api repos/.../actions/workflows` →
`total_count: 0`. See the correction below on why.

## The twelve cases, through the real engine, memory on and off

`contract` = what the proposed predicate concludes; `diverge` = production
claims success where the contract says the outcome was not established.

| case | prod task | prod "achievable" | contract achievement | diverge |
|---|---|---|---|---|
| 01 all required skipped | completed | true | unachieved | **yes** |
| 02 some required skipped | completed | true | partial | **yes** |
| 03 optional skipped, required OK | completed | true | achieved | no ✓ |
| 04 authorization denied | failed | false | unachieved | no ✓ |
| 05 capability fails | failed | false | unachieved | no ✓ |
| 06 HTTP 500, valid shape | completed | true | unachieved | **yes** |
| 07 unverifiable | completed | true | unachieved | **yes** |
| 08 interrupted before execution | created | false | unachieved | no ✓ |
| 09 in-doubt mutation | completed | true | unknown | **yes** |
| 10 conflicting observations | completed | true | achieved | no ✓ |
| 11 false guidance pre-exists | failed | **true** | unachieved | **yes** |
| 12 later success validates | completed | true | achieved | no ✓ |

With **memory disabled** no beliefs are produced in any case (control asserts
this), but the false **COMPLETED** status persists in 01/02/06/07/09 — so the
completion defect is independent of the memory defect and needs both fixes.

Cases 03, 04, 05, 08, 10, 12 are agreements: the contract does **not** over-block.
Case 03 is the important one — an optional skip still completes.

## My assignment: how observations become beliefs

### Finding 1 — ordinary failures mint permission beliefs

`cognition/deriver.py:73` maps **all** `avoid` guidance to
`"... is not permitted by current policy"`. But `memory/guidance.py` emits
`avoid` for genuine denials **and** for ordinary failures. The deriver's own
docstring claims it distinguishes them; the code does not.

| cause | genuine denial event | permission belief | correct |
|---|---|---|---|
| missing file | no | **yes** | **NO** |
| network timeout | no | **yes** | **NO** |
| malformed result | no | no | yes |
| genuine policy denial | yes | yes | yes |

Also: `memory/lifecycle.py:22` defines `_DENY_MARKERS` and **never uses it** —
dead string-matching code that should be deleted, not revived.

### Finding 2 — false knowledge measurably removes a capability

This is the result I would put in front of the coordinator first:

1. `read pending.txt` fails — the file is absent.
2. Misclassified → belief "`filesystem.read/read on 'pending.txt' is not
   permitted by current policy`".
3. The file is created. The objective is now genuinely achievable.
4. A new goal skips the step because of the stale `avoid` guidance.
5. Task reports **COMPLETED** with **0 executions, 1 skip**.

Arion became permanently unable to read a file it once failed to read, and
reported success for doing nothing. The false belief did not just pollute a
table — it **deleted a working capability**.

### Finding 3 — contradictions persist; correction is impossible

After a genuine verified success on `late.txt`, four beliefs are active at once:
the goal is both "achievable" and "failed"; the action both "achievable" and
"not permitted". And `persist_belief` supersedes only on **strictly higher**
confidence: a false 0.9 belief survives contradicting evidence at 0.3
(`surviving_confidence: 0.9`, `correction_inserted: false`).

Together these three findings are the mechanism the directive describes:
attempted → believed accomplished → believed verified → learned wrong → acted
on wrongly.

## Integration audit against LATEST candidate heads

Two branches moved since round 1. I re-fetched and re-measured rather than
reusing round-1 conclusions.

| PR | round-1 head | round-2 head | moved |
|---|---|---|---|
| #29 | `7c68303` | **`8bdff5fdcc`** | **yes** |
| #28 | `89bfecf` | **`32c945dbd5`** | **yes** |
| #27 / #25 / #21 / #16 | — | unchanged | no |

### PR #29 now edits the memory layer — ownership and coverage conflict

Agent 11's resource-governor PR has added a "FALSE-SUCCESS GUARD" to
`arion/memory/reflector.py` and `arion/memory/guidance.py`. Those are L3/L4 —
the sites the directive assigns to **Agent 6**.

Measured with my gate against that head:

```
baseline    : 27 passed, 22 xfailed           (exit 0)
PR #29 head : 2 failed, 27 passed, 20 xfailed  (exit 1)
```

The two failures are `XPASS(strict)` — gates it genuinely fixed. **It fixes 2 of
22.** Its guard fires only when *no* step succeeded and some were skipped, so it
misses partial skips, HTTP 500, unverifiable, in-doubt, permission
misclassification, contradiction and the ratchet.

Recommendation: fold that guard into the assigned Agent-6 patch and extend it to
the full predicate. A partial guard shipped inside a resource-governor PR makes
the defect look addressed while 20 invariants still fail.

### Correction to my round-1 report: CI is blocked by a permission

I wrote that CI was "nobody's assigned task". That was wrong. PR #27's author
wrote `.github/workflows/ci.yml` and documented the rejection:

```
refusing to allow a GitHub App to create or update workflow
`.github/workflows/ci.yml` without `workflows` permission
```

The content is in that PR's description. **Landing it requires a human with
`workflows` scope.** No agent can resolve it, and none should ask for credentials
to work around it. Every number in this submission remains local until then.

## Smallest safe correction (for the assigned implementer)

**L1 + L2 + L3 + L4 together**, in the memory/cognition layer only:

- L1 `deriver.py:73` — permission belief only from a denial event;
- L2 `lifecycle.py:26` `episode_outcome_for` — derive from achievement, not terminal state;
- L3 `reflector.py:67` — "is achievable" only with verified required success;
- L4 `guidance.py:243` — `prefer` only from a SUCCEEDED required step.

This leaves the engine's terminal-state rule alone, so
`tests/test_step_skipped.py` stays green (proven: 38 passed together). It
converts most of the 22 gates without an engine redesign. L9–L11 (enum values,
`requirement` field, failure-indicator rule) are the durable structural fix and
should follow.

## Acceptance criteria — honest status

| criterion | status |
|---|---|
| Arion cannot convert unexecuted/unverified work into successful knowledge | **NOT MET.** 22 gates prove it currently can. The gate will demonstrate the fix when assigned. |
| Corrected knowledge improves future decisions | **INVERSE DEMONSTRATED.** Uncorrected knowledge provably degrades decisions (Finding 2). The correction rule is specified and unit-tested; it is not wired. |
| Existing authorization system remains intact | **MET.** `arion/` untouched; denied writes still produce no file, no execution, a `denied` episode and no success belief. |

I am not claiming the round's goal is achieved. Under the freeze I cannot modify
production code, so what I can deliver is an executable definition of success, a
permanent self-invalidating gate, and a measured demonstration of the cost of
the current definition. The system does not yet know the difference between
what it attempted, accomplished, verified and learned — and the 22 red gates are
the precise list of where that difference is missing.

## Note on preserving work

All round-1 and round-2 artifacts are **untracked** in this sandbox; HEAD is
still the baseline. The round-1 commit from an earlier sandbox instance does not
exist in this clone. Committing to this branch would protect against another
loss — I have not done so unprompted, and would want a go-ahead since the freeze
says to preserve existing work rather than change branch state.
