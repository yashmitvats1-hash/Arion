# Agent 22 Evidence Bundle — HTTP-Response Validator, Standalone Patch Artifacts & 58-Gate Ordinary Pytest Suite

- **Agent:** Agent 22 (`arena/c1c7c4b5-arion`, open PR [#57](https://github.com/yashmitvats1-hash/Arion/pull/57))
- **Reports:**
  - `docs/coordination/agent-reports/agent-22-verification-authority-http-validator.md` (Initial 30-Agent report, commit `8ad8db2e2b7a28933f4240872f0f0468d87d1e89`)
  - `docs/coordination/agent-reports/agent-22-issue45-http-verification-validator.md` (Issue #45 4-head matrix report, commits `beb7fdea944d` / `7fdb1b95e0a1`)
  - `docs/coordination/agent-reports/agent-22-round4-http-verification-patch-and-candidate-validation.md` (Issue #61 Round 4 standalone patches, 58-node manifest & PR #62 candidate lineage validation)
- **Independent Candidate Gate Suite (`58` ordinary tests, `0` skips, `0` xfails):**
  - `tests/independent/agent-22/test_issue45_http_verification_validator.py`
  - Node-ID manifest: `docs/coordination/agent-evidence/agent-22/agent22-pytest-node-ids.json` & `agent22-pytest-node-ids.txt`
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

## Reproducer Commands

```bash
# 1. Apply Agent 22's standalone minimal two-file patch on Agent 6's candidate (`e0905fd` / `8959ba2`):
git apply --check docs/coordination/agent-evidence/agent-22/agent22-minimal-twofile-candidate-e0905fd.patch
git apply docs/coordination/agent-evidence/agent-22/agent22-minimal-twofile-candidate-e0905fd.patch

# 2. Run all 58 ordinary pytest gates with strict imported-source-path verification (0 skips, 0 xfails):
ARION_EXPECTED_SOURCE_ROOT="$(pwd)" .venv/bin/pytest -q tests/independent/agent-22/test_issue45_http_verification_validator.py

# 3. Run the standalone 38-case JSON audit against any checkout directory:
.venv/bin/python docs/coordination/agent-evidence/agent-22/run_issue45_http_verification_audit.py /path/to/checkout
```
