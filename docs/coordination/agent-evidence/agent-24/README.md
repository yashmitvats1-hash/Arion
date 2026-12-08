# Agent 24 — Reproducible Evidence, Minimal Fixtures, and Test Execution Logs

- **Agent:** Agent 24 — Legacy-memory poisoning and correction validator (helpful agent on Arena.ai)
- **Branch:** `arena/ab1896cc-arion` (Arena session-pinned branch; cannot be renamed per session isolation constraint)
- **Coordination Packet SHA Inspected:** `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` (preceded by `621d3e6eb074811f612563b715a684a7233fbea5` on `coordination/30-agent-work-orders-2026-12-05`)
- **Tested Source SHAs (each evaluated in an isolated checkout, never silently combined):**
  - `main`: `77dad38ed05e4992a471f86c205a626e96ab81a0`
  - PR #30 (`arena/851b650e-arion`): `3309d2cc4eb3da5e045891b411a125542179762c`
  - PR #31 (`arena/37d122c8-arion`): `baa315b885c34e282ea4e8e450498d5459d59db6` AND updated live tip `4346f1fa5223dbbed5c26e135fb01a17b38148c4` (`11 passed, 7 failed` under `--runxfail`: closes `P24-10`, while `P24-04`, `P24-05`, `P24-06`..`P24-09`, and `P24-13` remain open)
  - Agent 3 (`arena/b359d664-arion`): `f10fda73f2b99812beb7847f8ba3ff577a4b96c6`
- **Primary Report:** [`docs/coordination/agent-reports/agent-24-legacy-memory-poisoning-and-correction.md`](../../agent-reports/agent-24-legacy-memory-poisoning-and-correction.md)
- **Standalone Regression Suite:** [`tests/test_agent24_poisoning_and_correction.py`](../../../../tests/test_agent24_poisoning_and_correction.py) (`4` controls + `14` strict-`xfail` adversarial reproductions)

---

## 1. Exact Test Commands & Local Pytest Outputs (Not GitHub Actions CI)

### A. Agent 24 30-Agent Poisoning & Correction Suite on `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0` production code)

```text
$ .venv/bin/python -m pytest tests/test_agent24_poisoning_and_correction.py -ra -p no:cacheprovider
....xxxxxxxxxxxxxx                                                       [100%]
4 passed, 14 xfailed in 1.97s (exit 0)

$ .venv/bin/python -m pytest tests/test_agent24_poisoning_and_correction.py --runxfail -ra -p no:cacheprovider
....FFFFFFFFFFFFFF                                                       [100%]
14 failed, 4 passed in 1.80s (exit 1 — every strict xfail fails directly on its target assertion)
```

### B. Combined Regression Verification Against Existing Memory/Cognition/Issue #18 Suites (`77dad38ed05e4992a471f86c205a626e96ab81a0` production code)

```text
$ .venv/bin/python -m pytest \
    tests/test_agent24_poisoning_and_correction.py \
    tests/test_agent24_memory_admission_provenance.py \
    tests/test_memory.py \
    tests/test_memory_lifecycle.py \
    tests/test_memory_context.py \
    tests/test_memory_security.py \
    tests/test_guidance_authority.py \
    tests/test_guidance_hardening.py \
    tests/test_belief_invariant.py \
    tests/test_poisoning.py \
    tests/test_cognition.py \
    tests/test_cognition_authority.py \
    tests/test_issue18_audit_regressions.py -q
....xxxxxxxxxxxxxxxxxxxxx.....xxxxxx.xx.xxxxxxxx........................ [ 47%]
..........................................................xxxxxxxxxxxx.. [ 94%]
........                                                                 [100%]
Exit code: 0 (zero unexpected failures; arion/** untouched)
```

### C. PR #30 `test_round21_outcome_truth.py` (`c11` / `c12`) Executed Independently Per Candidate SHA (`--runxfail`)

| Test Gate | PR #30 (`3309d2cc`) | PR #31 (`baa315b8`) | Agent 3 (`f10fda73`) |
|---|---|---|---|
| `test_c11_legacy_poisoned_episode_yields_no_positive_guidance` | **FAILED** (emitted `prefer`) | PASSED (but bypassed by `P24-04` & `P24-05`) | PASSED (but bypassed by `P24-03` & `P24-05`) |
| `test_c11_poisoned_belief_is_not_active_and_cannot_verify_a_strategy` | **FAILED** (`achievable` belief active -> `capability_verified`) | **FAILED** (`achievable` belief active -> `capability_verified`) | **FAILED** (`achievable` belief active -> `capability_verified`) |
| `test_c12_later_success_corrects_the_earlier_avoid` | **FAILED** (`final.status == 'blocked'`) | PASSED for 1 failure (**FAILED** under 5-failure crowding `P24-13`) | PASSED for goal-named `"notes.txt"` (**FAILED** for planner-chosen `"README.md"` `P24-12`) |

---

## 2. Minimal Persisted SQLite Reproducer Fixtures

See `minimal_poisoning_fixtures.json` in this directory for machine-readable SQLite row payloads covering:
1. `ep_legacy_skip_ghost`: Pre-canonical `completed` episode with `status="skipped"`, `attempts=0`, `passed=[]` (`P24-01`);
2. `ep_zero_passed`: Legacy `completed` episode with `status="succeeded"`, `passed=[]`, `policy=None` — bypasses Agent 3 `f10fda73` (`P24-03`);
3. `ep_forged_canonical`: Direct SQLite `completed` episode with `verification={"outcome": "succeeded", "passed": [0], "skipped_required": []}` while `plan_summary[0]["status"] == "skipped"` and `attempts == 0` — bypasses PR #31 `baa315b8` (`P24-04`);
4. `ep_untouched_res`: Verified `git.log` step 0 + untouched skipped `never_touched_secret.txt` step 1 in `resources` — triggers `_first_resource(episode)` fallback `prefer` on all 4 heads (`P24-05`);
5. `belief_forged_provenance`: Persisted `beliefs` row citing `{"episode_ids": ["forged_nonexistent_ep_999"]}` — drives `StrategySelector` to `"capability_verified"` after restart on all 4 heads (`P24-07`, `P24-09`).

---

## Round 4 (Issue #61) — Canonical candidate same-SHA evidence

Added 2026-12-05. Validates Agent 6's published candidate lineage on the **exact** tree
(`arion` = `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`) at every named SHA:

- canonical base `d03f4b02d8dc68efe589f5f86d23d4f84091a235` → **23 pass / 39 fail**
- candidate tip `83f42cec3f76dac966d966529ddc598dd2990fe1` (`c850715`, `e0905fdc` same tree) → **49 pass / 13 fail**
- **PR #62 head `5c505a413de867d485a53ad8d66da5bd097cb9c2`** → **49 pass / 13 fail** (identical)

New suite: `tests/independent/agent-24/test_agent24_round4_candidate_gates.py`
(`R4-CTRL-01..02` ordinary controls + `P24-20` fail-open read boundary, `P24-21`
model-reflection laundering, `P24-22` strategy boundary).

Report: [`../../agent-reports/agent-24-round4-canonical-candidate-validation.md`](../../agent-reports/agent-24-round4-canonical-candidate-validation.md)

Registry: [`issue61-round4-registry-entry.md`](issue61-round4-registry-entry.md)

Logs: `logs/issue61_{base_d03f4b0,cand_83f42ce,pr62head_5c505a4}_{runxfail,plain}.txt`,
`logs/issue61_pr54_95bc87f_round4_newgates.txt`, `logs/issue61_lineage_attestation.txt`.

CI: **`NOT RUN`** — the repository has no `.github/` workflows; all evidence is local
clean-venv output, never GitHub Actions.

---

## Round 5 Phase A (Issue #78) — frozen-SHA confirmation

Added 2026-12-06. Frozen ref verified: `candidate/reliability-2026-12-05` = `5c505a41…` (not moved).

- **Fresh-08 suite rerun (unmodified, isolated export):** 19 collected → **5 passed / 14 failed**, exit 1;
  **19/19 node-identical** to Fresh-08's published frozen log. Base `d03f4b0` same; PR #54 `3f4c711` 13/6.
- **Agent 24 suite (67 gates), frozen SHA:** **50 passed / 17 failed** (`--runxfail`); base 24/43.
- **New acceptance gates:** `tests/independent/agent-24/test_agent24_round5_acceptance_gates.py`
  (`R5-CTRL-01` control + `P24-23` all-polarity write gate, `P24-24` Rule 2, `P24-25` Rule 4,
  `P24-26` fabricated episode provenance). They make both Fresh-08 partial-fix pitfalls fail loudly.
- **In-tree masking check:** frozen in-tree suite `1 failed / 2793 passed / 3 skipped`, then
  `2794 passed / 3 skipped` on repeat (concurrency flake, not reproduced; no defect claim).

Report: [`../../agent-reports/agent-24-round5-phase-a-memory-integrity-confirmation.md`](../../agent-reports/agent-24-round5-phase-a-memory-integrity-confirmation.md)
Registry: [`round5-phase-a-registry-entry.md`](round5-phase-a-registry-entry.md)
Logs: `logs/issue78_*`

CI: **`NOT RUN`** — no `.github/` on the frozen SHA.

---

## Round 6 (Issue #79) — ordered memory-integrity matrix

Added 2026-12-07. Frozen baseline `5c505a41` verified and untouched; working SHA `81c013cc`
(Agent 6 retry-declaration head, `arion` `c8a503ce`) measured separately — memory modules unchanged,
matrix identical.

- **Artifacts:** `memory-integrity-ordered-matrix.json` (42 ordered rows), `run_memory_matrix.sh`
  (`--list` for node IDs, otherwise `<tree>` → per-node PASS/FAIL, exit 0 = lane done),
  report `agent-24-round6-memory-integrity-ordered-matrix.md`, registry `round6-registry-entry.md`.
- **State:** frozen `19 failed / 54 passed` (73 gates, `--runxfail`); matrix `19 failed / 23 passed`;
  base `d03f4b0` `47 failed / 26 passed`; PR #54 `3f4c711` round-6 module `4 failed / 2 passed`.
- **New gates:** `P24-27` contradictory evidence, `P24-28` failure polarity + fabricated id,
  `P24-29`/`P24-30` read-side evidence-kind guards, `R6-CTRL-01`/`R6-CTRL-02` controls.
- **Logs:** `logs/issue79_*` (matrix runs, 73-gate runs in both modes, PR #54 reference).

CI: **`NOT RUN`** — no `.github/` workflows on either measured SHA.
