# Agent 4 — Long-term memory and persistence architecture review (30-agent reliability operation)

## Identity

- **Agent:** 4 (long-term memory and persistence architecture reviewer)
- **Date/time:** 2026-12-05 (UTC)
- **Branch:** `arena/774aeba4-arion`
- **Exact HEAD SHA inspected:** `127f47533e9bbc7d9bf786baf57a70c1a5b27b1e`
- **Base SHA:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (production baseline; `origin/main` = `77dad38ed05e4992a471f86c205a626e96ab81a0`, production `arion/` byte-identical to base)
- **Coordination packet:** `origin/coordination/30-agent-work-orders-2026-12-05` @ `621d3e6eb074811f612563b715a684a7233fbea5`
- **Live-ref refresh (2026-12-05):** PR #30 head `3309d2cc4eb3da5e045891b411a125542179762c` and PR #31 head `baa315b885c34e282ea4e8e450498d5459d59db6` **match the pinned SHAs exactly — nothing moved since the work orders were issued.** PR #30's only new commit since my last inspection (`0b00b32`) is `3309d2c` (tests/docs only). PR #29 head is now `39ade73`, PR #28 `0ffa517`.

## Mission and scope

Review the long-term memory and persistence design package on `arena/774aeba4-arion` alongside current `arion/memory/**`, `arion/state/**`, SQLite stores, lifecycle, retrieval, consolidation and promotion code. Separate what already exists from design-only components. Evaluate provenance, retention, migration, schema evolution, cross-session consistency, correction/supersession, privacy, deletion and recovery. Identify which ideas are immediately relevant to poisoned historical episodes and which are unrelated to the current reliability gate. Do not add a new memory backend, vector database, RAG system or production subsystem. Avoid duplicating Agent 24's focused poisoning tests and Agent 5's SQLite crash audit; refer to their distinct scopes.

## Files inspected

**Design package (mine, on `arena/774aeba4-arion`):**
- `docs/agent-4-round3-memory-architecture.md` — round-3 deliverable: object inventory, lifecycle diagram, pipeline trace, legacy migration plan, correction/supersession spec, SQLite audit, retrieval analysis, 30 test cases (MC-01…MC-34)
- `docs/agent-4-long-term-memory/01–11` + README — LTM contract series; `11-outcome-truth-contract.md` is the canonical outcome/promotion contract
- `tests/test_agent4_round3_memory_corruption.py` — 4 controls + 6 strict-xfail gates (R3-M01…M06)
- `tests/test_agent4_round22_outcome_semantics.py`, `tests/test_agent4_outcome_truth_regression.py`, `tests/test_agent4_false_success_memory_regression.py` — prior gate suites
- `docs/agent_reports/evidence/agent4-r3-pr30-head-0b00b32-verify.txt` — cross-tree evidence log

**Production code (baseline `8e490ef` == `main@77dad38` for `arion/`):**
- `arion/memory/{models,lifecycle,reflector,guidance,retrieval,store,consolidation}.py`
- `arion/cognition/{deriver,store,state,models,strategy}.py`
- `arion/state/{models,store}.py` (schema region)
- `arion/orchestration/engine.py` (`_record_memory` 5294, `_build_planning_context` 5154, `learn_from_terminal_tasks` 5453, `_derive_beliefs` 5502, `_consolidate` 5554)
- `arion/bootstrap.py` (build_engine 55; stores 71/138/166)

**Candidates (diffs against `origin/main`):**
- PR #30 (`3309d2c`): `arion/memory/{lifecycle,guidance,models,reflector}.py`, `arion/cognition/deriver.py`, `arion/state/{intents,store}.py`
- PR #31 (`baa315b`, Agent 6): `arion/memory/{lifecycle,guidance,reflector}.py`, `arion/cognition/{deriver,models,progress,state}.py`, `arion/state/{models,outcome}.py` — including commit `98a75d9` (R21-C11 revalidation) and `5374eb9` (R22-C08 recovery)
- PR #29 (`39ade73`): `arion/memory/{guidance,reflector}.py` hunks only (partial false-success guards)
- PR #28 (`0ffa517`): no `arion/memory` or `arion/cognition` hunks

**Absence verified:** Agent 3's `arion/state/outcomes.py` and `arion/memory/promotion.py` exist on **no** visible branch (searched all remote heads 2026-12-05). The canonical contract is therefore not yet available as code; Agent 3's deliverable is pending.

## Method

1. Fetched all live refs (`git fetch origin --prune`, `pull/30/head`, `pull/31/head`, `pull/29/head`, `pull/28/head`); recorded exact SHAs above; confirmed pinned SHAs match.
2. Searched every remote branch for `outcomes.py`/`promotion.py` (none found).
3. Read PR #31's memory diffs commit-by-commit (`98a75d9`, `5374eb9`, lifecycle/deriver/guidance diffs) and PR #29's memory hunks.
4. Executed my gate suites on three trees with pinned SHAs and per-tree venvs (`arion.__file__` asserted):
   - baseline `8e490ef` (local): `tests/test_agent4_round3_memory_corruption.py` → `4 passed, 6 xfailed`; `--runxfail` → `6 failed, 4 passed` (all 6 gates fail for documented reasons).
   - PR #30 head `0b00b32` (prior round, evidence file preserved): `4 passed, 6 xfailed`.
   - PR #31 head `baa315b` (fresh clone `/tmp/pr31`, own venv): `4 passed, 3 xfailed, 3 XPASS(strict)` — R3-M01/M02/M03 fixed; R3-M04/M05/M06 still red. My round-2.2 file on PR #31: `2 passed, 1 xfailed, 5 XPASS(strict)`.
5. During step 4, my R3-M02 gate's helper (`"achievable" in statement`) over-fired on PR #31's cautionary procedural belief ("do not treat as proven achievable"). I tightened the helper to the positive-claim form (semantic belief ending in "is achievable" — the exact form strategy rule 4 consumes). Re-verified: baseline still `4 passed, 6 xfailed` (no weakening of baseline detection); PR #31 now correctly XPASSes M02. The change is documented in the test file and here; it is a precision fix, not a weakening (see Evidence).
6. Second pass (2026-12-05): added gate R3-M07 (cross-batch correction) to close the INCONCLUSIVE item. Baseline: `4 passed, 7 xfailed` (`--runxfail`: `7 failed, 4 passed`). PR #31: `4 passed, 4 xfailed, 3 XPASS(strict)` — R3-M07 still red with identical assertion text on both trees (F7).

Environment: Python 3.11.2, pytest 9.2.0, local sandbox. No CI exists (PR #27 stale since 2026-11-16; Agent 27's newer CI branch not visible by name). No production code edited by me (`git diff 8e490ef..HEAD -- arion/` empty).

## Findings

### CONFIRMED

**F1. PR #31 (Agent 6) fixes the three memory-promotion defects my gates pin — R3-M01, R3-M02, R3-M03 — by independent reproduction.** On `baa315b`: R3-M01 XPASS (RUNNING step → IN_DOUBT → episode `failed`, no prefer), R3-M02 XPASS (legacy `completed` row with skipped step → `has_positive_success_evidence` blocks prefer; reflector emits an explicit cautionary belief instead of success text), R3-M03 XPASS (subject-keyed reconciliation in deriver + `_reconcile_guidance_subjects` in guidance). My round-2.2 natural-flow gates: 5 of 6 XPASS on PR #31 (only the optional-step gate remains xfail, by design). This is the strongest evidence yet that the promotion-path defects are closable.

**F2. PR #31's `arion/state/outcome.py` infers DENIED from error-text markers — an R3-G03 violation that must not be ported.** `is_denial` matches `step.error` against `("not permitted", "fail closed", …)`. Any capability error containing those words is classified DENIED without a step-correlated `permission.denied`/`approval.denied` event. The work orders already prohibit importing this; I confirm the flaw independently (outcome.py:56–106). The memory fixes in PR #31 (F1) do not depend on this classifier — `episode_outcome_for`'s DENIED branch can be re-pointed at event evidence.

**F3. Retention and corruption hardening (R3-M04/M05/M06) is unaddressed on every tree.** `prune()` still orphans active belief/consolidation provenance; one corrupt-JSON or unknown-outcome row still raises out of `search_episodes` and silently disables all planning memory via the engine's bare-except. These are my round-3 spec items (§8.3–8.4 of the architecture doc) and remain Agent 6's open work. They are **not** in Agent 5's crash-audit scope (that is write-ordering/crash windows) nor Agent 24's poisoning scope (that is legacy-episode promotion) — they are retention/read-path integrity, squarely memory-architecture.

**F4. PR #29's memory hunks are partial and superseded; keep them out of the candidate.** The guidance guard (no prefer when zero steps succeeded) and reflector caution (zero-execution → low-confidence non-success lesson) are strictly weaker than PR #31's `has_positive_success_evidence` + cautionary-belief design. Porting them would create a third competing promotion rule.

**F5. The canonical outcome/promotion contract (Agent 3's `outcomes.py`/`promotion.py`) does not exist as code on any branch.** Every memory-design idea that depends on canonical semantics (subject identity, correction edges, epistemic status) is therefore **blocked on Agent 3's deliverable** — see the deferral recommendation. PR #31's `outcome.py` is a competing classifier, not the canonical contract.

**F6. What already exists and is sound (do not redesign):** first-writer claims for episode/reflection/consolidation identity (`BEGIN IMMEDIATE`); append-only versioned beliefs with transactional lineage supersession and partial-unique backstop; consolidation that never deletes; catch-up learning after restart; per-step evidence stored in episodes (sufficient for offline re-derivation); importance asymmetry (failed 0.7 > completed 0.5) that structurally favors negative evidence.

### NOT REPRODUCED

- None of my six R3 gates failed to reproduce on baseline (all 6 fail for documented reasons with `--runxfail`).
- PR #31's own `tests/test_memory_legacy_revalidation.py`: `7 passed` on `baa315b` — their claims match their code.

### INCONCLUSIVE

- Whether PR #31's subject-keyed deriver reconciliation survives **cross-batch** persistence (beliefs persisted in separate `derive()` calls with different statements still create parallel lineages in `persist_belief`, which remains statement-keyed). My R3-M03 gate exercises a single batch; the cross-batch case needs a dedicated test (proposed as MC-27/MC-32 in my round-3 spec). This is the main residual risk in F1's fix.
- Multi-process WAL contention and 10K/100K scale (specified, not run — same as round 3).

### DESIGN PROPOSAL (from my round-3 architecture doc; not implemented)

- **Immediately relevant to poisoned historical episodes:** read-time re-derivation gate (now partially implemented by PR #31 as `has_positive_success_evidence` — the semantics are right; the canonical-contract dependency is the remaining gap); offline annotation migration (snapshot + dry-run + audit events, never deletes, never upgrades negative outcomes); provenance validation inside `persist_belief`.
- **Relevant but contract-dependent:** subject identity keys, `claim_corrections` durable edge table, authoritative/provisional/stale/contested/invalid taxonomy — all require Agent 3's canonical semantics to define "verified success" and "authorization denial" authoritatively.
- **Unrelated to the current reliability gate (defer):** vector/semantic retrieval, new memory backends, RAG, consolidation TTLs, retrieval-time decay tuning, 10K/100K benchmark harness (Agent 2/14 own the benchmark; my spec is ready for them to absorb).

## Evidence

| Gate | Baseline `8e490ef` | PR #30 `0b00b32` | PR #31 `baa315b` |
| --- | --- | --- | --- |
| R3-M01 in-flight RUNNING step promotes | xfail (defect) | xfail (defect) | **XPASS — fixed** |
| R3-M02 legacy poisoned row teaches success | xfail (defect) | xfail (defect) | **XPASS — fixed** |
| R3-M03 stale avoid uncorrected by success | xfail (defect) | xfail (defect) | **XPASS — fixed** |
| R3-M04 prune orphans provenance | xfail (defect) | xfail (defect) | xfail (defect) |
| R3-M05 corrupt JSON row poisons retrieval | xfail (defect) | xfail (defect) | xfail (defect) |
| R3-M06 unknown-outcome row raises | xfail (defect) | xfail (defect) | xfail (defect) |
| R3-M07 cross-batch contradiction (added 2026-12-05) | xfail (defect) | — | xfail (defect) |
| Controls (4) | pass | pass | pass |
| Round-2.2 gates (6) | 2 pass / 4 xfail | 2 XPASS / 4 xfail | **5 XPASS / 1 xfail** |

Exact commands (per-tree venvs, `arion.__file__` asserted):
- `cd /tmp/pr31 && .venv/bin/python -m pytest tests/test_agent4_round3_memory_corruption.py -p no:cacheprovider` → `4 passed, 3 xfailed, 3 XPASS(strict) in 0.19s`
- `cd /tmp/pr31 && .venv/bin/python -m pytest tests/test_agent4_round22_outcome_semantics.py -p no:cacheprovider` → `2 passed, 1 xfailed, 5 XPASS(strict) in 0.84s`
- `cd /home/user/Arion && .venv/bin/python -m pytest tests/test_agent4_round3_memory_corruption.py -p no:cacheprovider` → `4 passed, 6 xfailed in 0.20s`; `--runxfail` → `6 failed, 4 passed in 0.19s`

**Helper-precision note (rule 6 compliance):** my `_achievable_beliefs` helper originally matched substring `"achievable"`. On PR #31 it caught the reflector's cautionary procedural belief ("…do not treat as proven achievable"), which is negative knowledge and category `procedural` (strategy rule 4 consumes semantic beliefs only, strategy.py:299). I tightened it to the positive-claim form (semantic, ending in "is achievable"). This is **not** a weakening: baseline emits the positive claim and still fails all 6 gates; the control (genuine success yields achievable belief) still passes on all three trees. The gate now tests the actual invariant ("no positive achievable knowledge").

## Risk

| # | Risk | Severity | Reachability | Preconditions |
| --- | --- | --- | --- | --- |
| R1 | PR #31's text-derived DENIED (`outcome.py` `_matches` on `step.error`) misclassifies execution errors as permission denials → false "not permitted" beliefs → defer_retry on legitimate work | **High** | Direct: any capability error containing "fail closed"/"not permitted" | Porting `outcome.py` as-is |
| R2 | Cross-batch belief contradiction (F1 residual): two `derive()` batches create parallel active lineages for one subject; `persist_belief` cannot see the contradiction | Medium | Requires two separate learning passes on one subject | Canonical candidate without subject-keyed persistence |
| R3 | Retention/corruption (R3-M04/M05/M06): prune orphans provenance; one corrupt row silently disables planning memory | Medium | Any prune run; any single corrupt row | Unaddressed on all trees |
| R4 | Canonical-contract vacuum: memory fixes land against PR #31's competing classifier, then must be re-pointed at Agent 3's contract (double churn, regression risk) | Medium | Certain if Agent 6 ports before Agent 3 publishes | Sequencing (Agent 1 owns) |

## Recommended action

1. **Port PR #31's memory semantics as requirements, not as code:** `has_positive_success_evidence` (read-time re-derivation), subject-keyed reconciliation (deriver + guidance), authorization-evidence gate for "not permitted", cautionary-belief pattern. Re-point the DENIED branch at step-correlated `permission.denied`/`approval.denied` events (R3-G03); **reject `outcome.py`'s text-marker inference**.
2. **Close the cross-batch gap (F7/R2):** subject-keyed persistence or a correction edge evaluated inside the `persist_belief` transaction. Gate R3-M07 pins it; single-batch reconciliation is necessary but not sufficient.
3. **Keep R3-M04/M05/M06 open** as Agent 6's retention/read-path work (tombstones, per-row quarantine + audit events, `user_version` stamping). Do not let the promotion fixes mask them.
4. **Do not port PR #29's memory hunks** (superseded, F4).
5. **Defer everything else** (taxonomy, correction edges, migration job, benchmark) until Agent 3's canonical contract exists — see Verdict.

## Integration

- **Files Agent 6 must touch (memory side):** `arion/memory/guidance.py` (revalidation gate + subject reconciliation), `arion/cognition/deriver.py` (subject keys, authorization-evidence gate, precedence), `arion/memory/reflector.py` (cautionary lesson pattern), `arion/memory/lifecycle.py` (episode outcome from canonical task outcome — re-point DENIED at events), `arion/cognition/store.py` (subject-keyed persistence — the R2 gap).
- **Compatibility:** PR #31's canonical episode keys (`verification["outcome"]`, `skipped_required`) are additive and backward-readable; legacy rows without them must keep the re-derivation path (my R3-M02 gate pins this). PR #30's `ok=False` verification authority and `work_skipped` goal blocker must be preserved (Agent 1/6 sequencing).
- **Safe to port:** the revalidation/correction semantics (F1). **Not safe to port:** `arion/state/outcome.py` text inference (R1), PR #29 memory hunks (F4), PR #31's identity/initiative subsystems (per work orders).
- **My gates are the acceptance list:** R3-M01/M02/M03 XPASS on the candidate; R3-M04/M05/M06 remain the open memory-architecture debt. Markers retire only when Agent 6's fixes land (round-2.2 convention).

## Limitations

- Agent 3's canonical contract does not exist yet (F5) — all contract-dependent design is necessarily proposal-only.
- No model-reflector injection testing (no provider configured); no multi-process WAL stress; no 10K/100K scale run (spec ready for Agent 2/14).
- Line numbers cite baseline `8e490ef`; PR #31 shifts them.
- Agent 27's newer CI branch not visible by name; no CI results exist for any head (rule 15: local pytest ≠ CI).
- My cross-tree runs used disposable clones (`/tmp/pr31`); the full baseline suite was last run in round 3 (`2070 passed, 2 skipped, 23 xfailed`, exit 0) and not re-run this round (only the gate files were executed).

## Verdict

**PORT AS REQUIREMENT** — PR #31's memory-promotion semantics (revalidation, subject reconciliation, authorization-evidence gating, cautionary beliefs) are the correct direction and are independently verified fixed (F1). They must be ported into the canonical candidate **with** the R3-G03 correction (event-based denial, never text-based) and **with** the cross-batch persistence test added.

**DEFER** — the full epistemic taxonomy, durable correction edges, offline migration job, tombstone retention, schema versioning, and retrieval benchmark until Agent 3's canonical outcome/promotion contract exists (F5). Building them now would bake in a competing classifier and guarantee rework.

**REJECT** — `arion/state/outcome.py`'s text-derived denial inference (R1) and PR #29's memory hunks (F4) as candidate inputs.

**RETAIN** — my gate suites (`test_agent4_round3_memory_corruption.py` et al.) as the permanent regression pins; R3-M04/M05/M06/M07 stay red until Agent 6 closes them.
