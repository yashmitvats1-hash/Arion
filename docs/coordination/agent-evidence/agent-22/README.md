# Agent 22 Evidence Bundle — HTTP-Response Validator & Verification Authority

- **Agent:** Agent 22 (`arena/c1c7c4b5-arion`)
- **Reports:**
  - `docs/coordination/agent-reports/agent-22-verification-authority-http-validator.md` (30-Agent Work Order report, commit `8ad8db2e2b7a28933f4240872f0f0468d87d1e89`)
  - `docs/coordination/agent-reports/agent-22-issue45-http-verification-validator.md` (Issue #45 follow-up report across refreshed live heads + contract counterexamples)
- **Independent Candidate Gate Suite (Decision D-14):**
  - `tests/independent/agent-22/test_issue45_http_verification_validator.py` (`38` gates; run with `ARION_CANDIDATE_GATE=1 pytest -q tests/independent/agent-22/test_issue45_http_verification_validator.py` on the canonical candidate)

## Exact Source SHAs Tested

| Target | Exact 40-char SHA | Summary (`38` Issue #45 cases) |
| --- | --- | --- |
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `PASS: 3, FAIL_FALSE_POSITIVE: 33, FAIL_FALSE_NEGATIVE: 2, NOT_RUN: 0` |
| `PR #30` (`arena/851b650e-arion`) | `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | `PASS: 21, FAIL_FALSE_POSITIVE: 17, FAIL_FALSE_NEGATIVE: 0, NOT_RUN: 0` |
| `PR #31` (`arena/37d122c8-arion`) | `4346f1fa5223dbbed5c26e135fb01a17b38148c4` | `PASS: 14, FAIL_FALSE_POSITIVE: 22, FAIL_FALSE_NEGATIVE: 2, NOT_RUN: 0` |
| `Agent 3` (`arena/b359d664-arion`) | `4cda5d009cc8cdde3cf76f5987d344522e67847b` | `PASS: 20, FAIL_FALSE_POSITIVE: 17, FAIL_FALSE_NEGATIVE: 1, NOT_RUN: 0` |
| `candidate/reliability-2026-12-05` | *(branch not yet published on remote)* | `NOT_RUN` |

## Reproducer Commands

```bash
# Run 38-case Issue #45 JSON audit against any checkout directory:
.venv/bin/python docs/coordination/agent-evidence/agent-22/run_issue45_http_verification_audit.py /path/to/checkout

# Run isolated pytest validator on main (3 passed, 35 strict xfailed):
.venv/bin/pytest -q tests/independent/agent-22/test_issue45_http_verification_validator.py

# Run strict candidate acceptance gate (0 xfails permitted; must pass 38/38):
ARION_CANDIDATE_GATE=1 .venv/bin/pytest -q tests/independent/agent-22/test_issue45_http_verification_validator.py
```
