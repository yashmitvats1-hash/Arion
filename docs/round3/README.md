# ROUND 3 — Agent 15 evidence

Report: [`../agent15-round3-redteam-report.md`](../agent15-round3-redteam-report.md)
Suite: `tests/test_redteam_round3_agent15.py` · marker `rt3` · 58 tests, never xfail.

```bash
.venv/bin/python -m pytest -p no:cacheprovider -m rt3
```

| Tree | Result |
|---|---|
| baseline `8e490ef` | 30 failed, 28 passed |
| candidate PR #30 `0b00b32` | 21 failed, 37 passed |

9 closed, **0 regressions**, deterministic across 3 runs.
Candidate product suite: 2648 passed, 3 skipped, 10 xfailed, exit 0.
Focused security suites: 216 passed.

All results are **local**. No CI exists on `main` or the candidate.
