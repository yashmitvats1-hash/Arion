# Agent 8 — Issue #32 / #45 / #61 Direct-Publication Registry Entry

*Committed to repository and published on [PR #43](https://github.com/yashmitvats1-hash/Arion/pull/43) per Issue #45 Rule 6 because `POST /repos/yashmitvats1-hash/Arion/issues/32/comments` returns `HTTP 403: Resource not accessible by integration` (`issues: write` not granted to the sandbox GitHub App installation token).*

- **Agent**: Agent 8 — Maintenance Subsystem Reviewer (`arion/maintenance/**`)
- **Report PR**: https://github.com/yashmitvats1-hash/Arion/pull/43 (targeting `coordination/30-agent-work-orders-2026-12-05`, open, unmerged)
- **Branch**: `arena/0078b87a-arion` (Arena session branch name is fixed by the platform)
- **Tested Maintenance Source SHA**: `cbd98b0d6bf468aad98f12d0d32cc2e1a55d6420` (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
- **Issue #61 (Round 4) Validated Candidate Refs** (see §"Issue #61 (Round 4)" below):
  - Canonical base `d03f4b02d8dc68efe589f5f86d23d4f84091a235`
  - Canonical candidate `c850715082d3618c7617669718ac785f4dec2401`
  - PR #62 head `8959ba233e3599e70ecf3f85a27967a2dc8a36ce`, candidate lineage tip `e0905fdc2b150a281cc38bd8b23dd1671e330061`
  - Agent 3 contract ref (PR #60) `85ac43aa51b0c7ebdb06c231f6455580b858a141`
- **Refreshed Remote SHAs Inspected (Issue #45)**:
  - `origin/main`: `77dad38ed05e4992a471f86c205a626e96ab81a0`
  - PR #30 (`origin/arena/851b650e-arion`): `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` (Agent 1 canonical integration plan; `arion/` tree `906776843295cac07afa3b498dbe8af851086911` byte-identical to `3309d2cc4eb3da5e045891b411a125542179762c`)
  - PR #31 (`origin/arena/37d122c8-arion`): `4346f1fa5223dbbed5c26e135fb01a17b38148c4`
  - PR #29 (`origin/arena/9ec54f5d-arion`): `fd3af58206869c1648d871aaacb11a41eef462af`
  - PR #28 (`origin/arena/39a8d010-arion`): `51dd100cc6d0b73676b40f30996f007c34d017d0`
  - `origin/coordination/30-agent-work-orders-2026-12-05`: `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`
- **Primary Report File**: `docs/coordination/agent-reports/agent-08-maintenance-review.md`
- **Evidence Files (`docs/coordination/agent-evidence/agent-08/`)**:
  - `probe_maintenance_review.py`
  - `probe_output.json`
  - `pytest_results.txt`
  - `merge_tree_hooks.txt`
  - `post_reliability_backlog_patches.diff`
  - `round4_same_sha_validation.txt` (Issue #61 same-SHA evidence: commands + captured output)
  - `issue32_registry_entry.md`

## Issue #45 Deliverables Completed (No Production Changes)

1. **Candidate Exclusion Confirmed**: `arion/maintenance/**` remains strictly outside the canonical reliability candidate (`candidate/reliability-2026-12-05`). Zero production files were touched after `cbd98b0`.
2. **`PB-LEARNING-CATCHUP` Disabled Confirmation (`M-F4`)**:
   - `PB-LEARNING-CATCHUP` (`arion/maintenance/playbooks.py:613-664`, `RepairTier.POLICY`) is disabled by default (`MaintenancePolicy.enabled=False`, `conditional_playbooks=frozenset()`) and rejected if placed in `auto_playbooks`.
   - Confirmed it must remain disabled until Agent 3's normative outcome/promotion contract (`ADR-070` / `ADR-071`) and Agent 6's `R21-C11` legacy-memory quarantine pass Agent 24's `P24-01..P24-14` suite and Agent 28's release gate.
3. **Post-Reliability Backlog Published (`MB-01`..`MB-05` for `M-F2`/`M-F3`/`M-F5`/`M-F6`/`ADR-073`)**:
   - `MB-01` (`M-F2`, `arion/maintenance/supervisor.py:354-366`): Auto-invoke `self._executor.reconcile(now=current)` at the start of `MaintenanceSupervisor.run(repair=True)`.
   - `MB-02` (`M-F3`, `arion/maintenance/executor.py:354-358`): Remove `and r.state is RepairState.APPLYING` from Guard 4 so unreconciled `RepairState.APPLIED` repairs also block single-flight execution.
   - `MB-03` (`M-F5`, `arion/maintenance/store.py:1091-1116`): Preserve existing `window_start` on within-window charges (`used < limit`) and record `(scope, now, 1)` instead of `(scope, 0)` on expired-window rollover in `consume_budgets()`.
   - `MB-04` (`M-F4`, `arion/maintenance/playbooks.py:613-664`): Gate `PB-LEARNING-CATCHUP` on `arion.memory.promotion` post-gate acceptance.
   - `MB-05` (`M-F6`, `arion/interfaces/cli.py`, `docs/agent-8-self-maintenance-and-diagnostics.md`): Extract `arion/maintenance/cli.py` (`register_maintenance_cli` / `run_maintenance_cli`), omit `arion/state/store.py` diff, and assign **`ADR-073`** (first free number in Agent 1's Appendix C register on `97d94d2`).

## Issue #61 (Round 4) Same-SHA Deliverables (No Production Changes)

1. **Exclusion re-verified on the exact candidate SHA, not on a snapshot**: `arion/maintenance/**` → `0` files on both `d03f4b02d8dc68efe589f5f86d23d4f84091a235` and `c850715082d3618c7617669718ac785f4dec2401`; same for `arion/identity/`, `arion/initiative/`, `arion/resource/`, `arion/collaboration/`. `arion/` on both refs is exactly the 10 core packages.
2. **Same-SHA merge compatibility measured**: `git merge-tree 8e490ef cbd98b0 c850715` → exit `0`, `0` conflict markers, three "changed in both" files (`arion/interfaces/cli.py`, `arion/observability/events.py`, `arion/state/store.py`).
3. **New finding — whole-file hook application is unsafe (constrains `MB-05`)**: candidate→Agent 8 diff on `events.py` is `+27 / -2` (would delete `goal.work_skipped` and `belief.retired`); `_STEP_MARKS` is absent on `cbd98b0` (would regress the candidate's total CLI status-mark map); `arion/state/store.py` on `cbd98b0` is `5325` lines vs candidate `5487` (162 lines behind). Only the `+27` additive event kinds are ever eligible, as a patch on the gated candidate.
4. **`PB-LEARNING-CATCHUP` disabled confirmed at both ends**: on `cbd98b0` via `MaintenancePolicy.enabled=False` + empty `conditional_playbooks` (`policy.py:154,156,255-270`); on `c850715` because `arion/maintenance/**` does not exist there and `learn_from_terminal_tasks` has exactly one caller, `scripts/demo_adr013_learning_loop.py:334` — no autonomous invocation in `engine.py`, scheduler, or CLI.
5. **Backlog unchanged**: `MB-01`..`MB-05` remain proposals; this round only adds the `MB-05` whole-file hazard and the `MB-04` both-ends confirmation. **`DEFER` verdict stands.**

## Local Test Commands & Results (Not GitHub Actions CI)

```bash
.venv/bin/python -m pytest -v tests/test_agent8_round3_maintenance_audit.py tests/test_maintenance_*.py tests/test_cli.py
# -> PASS: 190 passed in 9.49s (exit_code: 0) [32 MF-01..MF-32 scenarios + 153 maintenance tests + 5 CLI tests]

.venv/bin/python docs/coordination/agent-evidence/agent-08/probe_maintenance_review.py
# -> PASS: exit_code: 0 (reproduces M-F2, M-F3, M-F5 and verifies M-F1 fix + 31-playbook catalog boundaries)
```

## Verdict
- **`DEFER`** integration of `arion/maintenance/**` until the canonical reliability candidate passes Agent 28's release gate.
- **`RETAIN`** the isolated `arion/maintenance/**` package and its 185-test suite on `arena/0078b87a-arion` for post-gate integration once `MB-01`..`MB-05` are applied.
