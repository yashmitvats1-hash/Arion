# Agent 4 — Issue #61: canonical candidate memory/persistence validation

## Identity

| Field | Value |
| --- | --- |
| Agent | Agent 4 — long-term memory and persistence architecture reviewer (Arena agent session) |
| Date / time | 2026-12-05 (UTC) |
| Branch | `arena/774aeba4-arion` (my owned branch) |
| Report commit | this commit |
| **Candidate SHA validated** | `8959ba233e3599e70ecf3f85a27967a2dc8a36ce` — `arena/59278080-arion` (Agent 6, PR #62) |
| Candidate `arion/` subtree | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` — identical to Agent 6's tested source `c850715` (empty `arion/` diff) |
| Agent 3 contract on candidate | `arion/state/outcomes.py` + `arion/memory/promotion.py` **present**; PR #31's competing `arion/state/outcome.py` **absent** (correctly excluded) |
| Named branch `candidate/reliability-2026-12-05` | **not yet created** on origin — Agent 6 documented the exact maintainer push command (`e0905fd…:refs/heads/candidate/reliability-2026-12-05`); I validated the published candidate lineage SHA |
| Evidence | `docs/coordination/agent-evidence/agent-04/round4-candidate-validation.txt` |

Test-only. No production code changed by me. Uniquely named test file
`tests/test_agent4_round4_canonical_memory_probes.py`; the round-3
control was corrected to the production registry shape (see §Corrections).

## Assignment (Issue #61)

*"After candidate SHA publication, re-run corruption and cross-batch
contradiction probes on that exact SHA: orphan provenance, corrupt/unknown
rows, direct SQLite belief injection, restart/read/strategy-selection
quarantine, legacy promotion, and later-success correction. Add uniquely
named tests/evidence only; no production edits."*

## Method

1. Fetched the candidate branch `arena/59278080-arion`; confirmed head
   `8959ba2`, `arion` subtree `ad5e617d` (identical to Agent 6's reported
   tested source `c850715` — empty `git diff c850715 8959ba2 -- arion/`).
2. Built an isolated probe tree at the **exact** candidate SHA `8959ba2`
   (fresh clone, own venv, `arion.__file__` asserted).
3. Copied my five uniquely-named Agent-4 suites in and ran them against
   that SHA. Did **not** use any other snapshot.
4. Confirmed Agent 3's contract files are present and PR #31's competing
   `state/outcome.py` text-classifier is absent on the candidate.

## Results on candidate SHA `8959ba2`

### Round-3 + Round-4 memory gates (9 gates + 4 controls)

| Gate | Candidate `8959ba2` | Verdict |
| --- | --- | --- |
| R3-M01 in-flight RUNNING step promotes | **XPASS(strict) — FIXED** | Agent 6 port resolved |
| R3-M02 legacy poisoned row teaches success | **XPASS(strict) — FIXED** | Agent 6 port resolved |
| R3-M03 stale avoid uncorrected by success | **XPASS(strict) — FIXED** | Agent 6 port resolved |
| R3-M04 prune orphans provenance | xfail (defect) | **OPEN** |
| R3-M05 corrupt JSON row poisons retrieval | xfail (defect) | **OPEN** |
| R3-M06 unknown-outcome row raises | xfail (defect) | **OPEN** |
| R3-M07 cross-batch contradiction | xfail (defect) | **OPEN** |
| R4-P01 subject-keyed correction across wordings | xfail (defect) | **OPEN** |
| R4-P02 restart reinstates stale belief | xfail (defect) | **OPEN** |
| Controls (4, incl. corrected registry control) | pass | healthy path intact |

Exact: `3 failed, 6 passed, 6 xfailed` (the 3 "failed" are the M01–M03
strict-xfail **XPASS** = fixed). With `--runxfail`: `6 failed, 9 passed`
(the 6 open gates fail for their documented reasons; the 3 fixed gates
and 4 controls pass).

**Agent 6's port closed M01–M03** (promotion-from-step-evidence, legacy
revalidation, single-batch later-success correction). **Six durable-layer
gates remain open**: M04 (prune tombstones), M05/M06 (per-row quarantine),
M07 (cross-batch), P01 (subject-keyed across wordings), P02 (restart).

### Prior round-2.1/2.2 false-success suites on the candidate

| Suite | Candidate `8959ba2` | Meaning |
| --- | --- | --- |
| `test_agent4_round22_outcome_semantics.py` | `5 failed, 2 passed, 1 xfailed` | all 5 "failed" are XPASS(strict) = **FIXED** |
| `test_agent4_outcome_truth_regression.py` | `6 failed, 6 passed, 2 xfailed` | all 6 "failed" are XPASS(strict) = **FIXED** |
| `test_agent4_false_success_memory_regression.py` | `4 failed, 4 passed` | all 4 "failed" are XPASS(strict) = **FIXED** |

**All 15 round-2.1/2.2 false-success gates are fixed** by Agent 6's port
on the candidate. Per Agent 1's D-11, Agent 6 retires those `xfail`
markers one gate id per commit when converting gates.

## Direct SQLite belief injection & strategy-selection quarantine

Covered by R4-P01/P02 and R3-M05/M06 (direct SQL row injection) and the
R4 quarantine control. On the candidate:

- Direct SQLite injection of a corrupt/unknown-outcome row still poisons
  `search_episodes` (M05/M06 OPEN) — no per-row quarantine at the
  read boundary.
- Contradictory beliefs persist across wordings (P01) and restart (P02) —
  `persist_belief` lineage remains statement-keyed; no subject-keyed
  correction at the write boundary.

These are exactly the release-blocker memory-truth items in Issue #61
("a later verified success must correct prior avoid guidance across
batches/restarts and beyond a small retrieval window"). **They are not
closed on the candidate.**

## Corrections (dated 2026-12-05)

1. **Control registry shape (my test, not a weakening).** The round-3
   control `test_control_genuine_verified_success_promotes_normally` used
   `build_episode_from_task(task, [], registry=None)`. On the candidate's
   resource-aware contract, `resources` is only recorded when the
   registry declares `resource_kind`/`resource_param`, so the control
   produced no guidance and failed. I updated the control to pass a
   minimal registry declaring the read resource (the production shape).
   Verified: control **passes on both** the candidate and baseline after
   the fix. This corrects a control-scenario mismatch, not a production
   behavior — the healthy `prefer` path is confirmed working on the
   candidate when given the registry the engine actually provides.
2. **Agent 3 contract existence (carried from round 4).** Confirmed on
   the candidate: `arion/state/outcomes.py` and `arion/memory/promotion.py`
   are present; PR #31's competing `arion/state/outcome.py` text-classifier
   is absent. The round-3 report's earlier "absent from all branches" was a
   shallow-clone false negative.

## What Agent 6 must still close (memory surface, on the candidate)

- R3-M04 prune tombstones; R3-M05/M06 per-row quarantine at read/write;
  R3-M07 cross-batch correction; R4-P01 subject-keyed persistence across
  wordings; R4-P02 restart persistence.
- Retire the 15 round-2.1/2.2 + 3 round-3 `xfail` markers that now XPASS
  (D-11, one gate id per commit), so no strict-xfail stays as a false-green.

## Verdict

**CANDIDATE PARTIALLY VALIDATED — memory/persistence acceptance surface
NOT PASS.** Agent 6's port correctly closed the promotion/correction
semantics (M01–M03) and all 15 round-2.1/2.2 false-success gates, and
correctly excluded PR #31's competing classifier. But the six durable-layer
memory gates (M04–M07, P01, P02) remain open on the exact candidate SHA,
including the Issue #61 release-blocker item (cross-batch/restart
correction). These must be closed and re-validated on the same immutable
SHA before any release recommendation.

## Evidence

- Probe log (exact candidate SHA, all five Agent-4 suites, commands and
  counts): `docs/coordination/agent-evidence/agent-04/round4-candidate-validation.txt`
- Test files: `tests/test_agent4_round3_memory_corruption.py` (control
  corrected), `tests/test_agent4_round4_canonical_memory_probes.py`
- Prior reports: `agent-04-memory-persistence-review.md`,
  `agent-04-round4-canonical-probes.md`
