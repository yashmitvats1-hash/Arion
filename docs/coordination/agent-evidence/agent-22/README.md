# Agent 22 Evidence Bundle — HTTP-Response Validator, Redirect Redaction (Round 5), Standalone Patch Artifacts & 58-Gate Ordinary Pytest Suite

- **Agent:** Agent 22 (`arena/c1c7c4b5-arion`, open PR [#57](https://github.com/yashmitvats1-hash/Arion/pull/57))
- **Reports:**
  - `docs/coordination/agent-reports/agent-22-verification-authority-http-validator.md` (Initial 30-Agent report, commit `8ad8db2e2b7a28933f4240872f0f0468d87d1e89`)
  - `docs/coordination/agent-reports/agent-22-issue45-http-verification-validator.md` (Issue #45 4-head matrix report, commits `beb7fdea944d` / `7fdb1b95e0a1`)
  - `docs/coordination/agent-reports/agent-22-round4-http-verification-patch-and-candidate-validation.md` (Issue #61 Round 4 standalone patches, 58-node manifest & PR #62 candidate lineage validation)
  - `docs/coordination/agent-reports/agent-22-round5-http-semantics-and-redirect-redaction.md` (Issue #78 Round 5: frozen-SHA validation, independent F03-07 redirect reproduction, 42 strict-xfail conversions)
- **Independent Candidate Gate Suite (`58` ordinary tests, `0` skips, `0` xfails):**
  - `tests/independent/agent-22/test_issue45_http_verification_validator.py`
  - Node-ID manifest: `docs/coordination/agent-evidence/agent-22/agent22-pytest-node-ids.json` & `agent22-pytest-node-ids.txt`
- **Round 6 modules (Issue #79 P0, frozen SHA `5c505a41…` / PR #62 head `81c013cc`):**
  - `tests/independent/agent-22/test_round6_http_secret_matrix.py` — 12 ordinary gates covering arbitrary query key `receipt`, fragments, userinfo, wrapped `OSError`, propagated `CapabilityError`, nested chains, malformed URL, both redirect branches, transport failure/retry event and a 200-OK control, plus an **eight-sink scanner** and a scanner self-test
  - Frozen: **5 passed / 7 failed**; PR #62 head `81c013cc`: **7/15**; proposal patch: **22/22**; combined tree: **80/80** + approval **171/171** + full suite **2874 passed / 0 failed / 3 skipped**
  - `round6-gate-matrix.json` + `round6_summarize.py` — per-case verdict and per-sink leak dicts
- **Round 5 modules (Issue #78, frozen SHA `5c505a41…`):**
  - `tests/independent/agent-22/test_round5_http_redirect_redaction.py` — 10 ordinary gates (`0` skips, `0` xfails) independently reproducing Fresh-03 F03-07 + positive control
  - `tests/test_agent22_http_verification_authority.py` / `tests/test_agent22_verification_contract.py` — all **42** `xfail(strict=True)` markers removed (Fresh-02 F-02-03); ordinary verdicts only
  - `round5-gate-matrix.json` — machine-readable counts/node IDs/failure messages; `round5_summarize.py` regenerates it from the JUnit XML
  - `round5-redirect-probe-5c505a41.json` + `round5_redirect_probe.py` — per-case sink lists with masked secrets
  - **Proposal patch (Agent 6 port artifact, not canonical):** `agent22-round5-redirect-redaction-5c505a41.patch` (frozen tree, 3 files +56/−10) and `agent22-round5-redirect-redaction-on-round4-5c505a41.patch` (same change reconciled on top of `agent22-minimal-twofile-candidate-e0905fd.patch`). Local proof on the combined tree: redirect `10/10`, combined `68/68`, audit `38/38`, shipped control `199/199`, full suite `2927 passed / 11 failed` (all 11 are Agent 22's own still-open contract gates) — **no shipped regression**
- **Standalone Patch Artifacts for Agent 6:**
  - `agent22-minimal-twofile-pr30-d03f4b0.patch` (`arion/capabilities/http.py` + `arion/orchestration/engine.py` against `PR #30 @ 97d94d2` / canonical base `d03f4b0`)
  - `agent22-minimal-twofile-candidate-e0905fd.patch` (`arion/capabilities/http.py` + `arion/orchestration/engine.py` adapted cleanly to Agent 6's PR #62 candidate `e0905fd` / `8959ba2`)
  - `agent22-optional-schema-outcomes-companion-e0905fd.patch` (optional `plan_schema.py` + `registry.py` + `outcomes.py` defense-in-depth hunks for `e0905fd`)
  - `generate_and_verify_agent22_patches.py` (deterministic lineage detector & patch applier)

## Exact Source SHAs Tested (`0` GitHub Actions Runs Exist — Local Sandbox Evidence Only)

| Target | Exact 40-char SHA | 38-Case Audit | 58-Gate Ordinary Pytest (`0` skips, `0` xfails) | Exit | Verdict |
| --- | --- | --- | --- | --- | --- |
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `3 PASS / 33 FP / 2 FN` | `24 passed, 34 failed` | `1` | `FAIL` |
| `PR #30` | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | `21 PASS / 17 FP / 0 FN` | `18 passed, 40 failed` | `1` | `FAIL` |
| `Canonical Base` (Appendix E Step 1) | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` | `21 PASS / 17 FP / 0 FN` | `18 passed, 40 failed` | `1` | `FAIL` (base) |
| `Agent 3` (PR #60) | `85ac43aa51b0c7ebdb06c231f6455580b858a141` | `20 PASS / 17 FP / 1 FN` | `26 passed, 32 failed` | `1` | `FAIL` (source) |
| `Agent 6 Candidate` (PR #62 lineage tip) | `e0905fdc2b150a281cc38bd8b23dd1671e330061` | **`32 PASS / 6 FP / 0 FN`** | **`40 passed, 18 failed`** | **`1`** | **`HOLD / FAIL` (Agent 22 patch not yet ported)** |
| *Ephemeral Proof (`d03f4b0` + 2-file)* | `d03f4b02d8dc` + `agent22-minimal-twofile-pr30-d03f4b0.patch` | `38 PASS / 0 FP / 0 FN` | `58 passed, 0 failed` | `0` | *Local patch proof only — NOT canonical pass* |
| *Ephemeral Proof (`e0905fd` + 2-file)* | `e0905fdc2b15` + `agent22-minimal-twofile-candidate-e0905fd.patch` | `38 PASS / 0 FP / 0 FN` | `58 passed, 0 failed` | `0` | *Local patch proof only — NOT canonical pass* |
| **Frozen validation SHA (Issue #78)** | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (`arion` tree `ad5e617d…`) | **`32 PASS / 6 FP / 0 FN`** | **`40 passed, 18 failed`** | **`1`** | **`FAIL / HOLD`** |
| Frozen SHA — Round 5 redirect gates | same SHA | — | **`2 passed, 8 failed`** (`0` skips, `0` xfails) | `1` | **`FAIL` (F03-07 reproduced)** |
| Frozen SHA — Agent 22 contract gates (xfail removed) | same SHA | — | **`57 passed, 19 failed`** (`0` xfails) | `1` | **`FAIL` (honest)** |
| Frozen SHA — shipped control (11 modules) | same SHA | — | **`199 passed, 0 failed`** | `0` | control green |
| *Proposal proof: frozen + Round 4 patch + redirect patch* | `5c505a41` + `agent22-round5-redirect-redaction-5c505a41.patch` | `38/38 PASS` | **`68 passed, 0 failed`** | `0` | *local satisfiability proof — NOT canonical* |

## Reproducer Commands

```bash
# 1. Apply Agent 22's standalone minimal two-file patch on Agent 6's candidate (`e0905fd` / `8959ba2`):
git apply --check docs/coordination/agent-evidence/agent-22/agent22-minimal-twofile-candidate-e0905fd.patch
git apply docs/coordination/agent-evidence/agent-22/agent22-minimal-twofile-candidate-e0905fd.patch

# 2. Run all 58 ordinary pytest gates with strict imported-source-path verification (0 skips, 0 xfails):
ARION_EXPECTED_SOURCE_ROOT="$(pwd)" .venv/bin/pytest -q tests/independent/agent-22/test_issue45_http_verification_validator.py

# 3. Run the standalone 38-case JSON audit against any checkout directory:
.venv/bin/python docs/coordination/agent-evidence/agent-22/run_issue45_http_verification_audit.py /path/to/checkout

# 4. Round 5 redirect redaction gates + per-case sink probe (frozen SHA `5c505a41…`):
ARION_EXPECTED_SOURCE_ROOT="$PWD" .venv/bin/pytest -q tests/independent/agent-22/test_round5_http_redirect_redaction.py
PYTHONPATH="$PWD" .venv/bin/python docs/coordination/agent-evidence/agent-22/round5_redirect_probe.py "$PWD"

# 5. Rebuild the machine-readable gate matrix from the recorded JUnit XML:
.venv/bin/python docs/coordination/agent-evidence/agent-22/round5_summarize.py docs/coordination/agent-evidence/agent-22
```
