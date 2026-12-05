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
