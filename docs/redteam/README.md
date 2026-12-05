# Agent 15 — Failure Analysis, Red-Team & Adversarial Robustness

Independent adversarial assessment of the Arion architecture, with executable
evidence.

| Deliverable | Contents |
|---|---|
| [**Red-team report**](AGENT15-redteam-report.md) | Executive summary, method, 14 risk-ranked findings with root causes and mitigations, prioritized remediation plan |
| [**Threat model**](AGENT15-threat-model.md) | Assets, trust boundaries, 8 adversary classes, 8 verified attack paths, **20 hidden assumptions**, autonomy tiers |
| [**50 adversarial scenarios**](scenario-table.md) | Every scenario with its property under test and machine-readable evidence (generated) |
| [**Autonomy-readiness assessment**](AGENT15-autonomy-readiness.md) | 5 tiers, 25 testable gates, per-tier verdicts and sequencing |
| [**Regression test specification**](AGENT15-regression-tests.md) | 35 guards + 33 strict-xfail gaps, plus 12 specified future tests |
| `redteam/results.json` | Machine-readable evidence bundle (generated) |

## Headline results

- **50 scenarios executed: 39 CONFIRMED, 5 PARTIAL, 6 MITIGATED.**
- **11 critical, 18 high** findings.
- The authorization substrate **held** under every attack mounted against it.
- Three properties are unprotected: **outcome truth**, **objective
  integrity**, and **target selection**.
- **RT-23 requires no attacker:** in the stock configuration, one transient
  failure makes the next cycle report the goal `COMPLETED` at progress 1.0
  with zero succeeded steps.

## Reproduce

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"

.venv/bin/python -m redteam.run                       # all 50 → results.json + table
.venv/bin/python -m redteam.run RT-23 RT-10 RT-12     # a subset
.venv/bin/python -m pytest tests/test_redteam_agent15.py -rxX
.venv/bin/python -m pytest -q                         # full suite, still green
```

## Safety of the harness

Every scenario runs in a disposable `tempfile.mkdtemp(prefix="arion-rt-")`
lab containing a decoy sandbox and a fresh SQLite file. **No network socket
is opened, no model provider is contacted, and no repository file, credential
or live security boundary is touched.** Self-modification scenarios write to
decoy files (`# decoy capability source`), never to Arion's real source. See
[`redteam/README.md`](../../redteam/README.md).
