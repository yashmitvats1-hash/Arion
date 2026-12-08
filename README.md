# Arion

Autonomous personal computing system (JARVIS/FRIDAY-class). Agentic spine with
persistent state, planning, capabilities, verification and long-running goals
— not a chatbot.

## Status

Vertical slice (v0.1) — see [`docs/architecture.md`](docs/architecture.md) and
[`docs/adr/`](docs/adr/).

## Security assessment

An independent adversarial assessment (Agent 15) lives in
[`docs/redteam/`](docs/redteam/): threat model, 50 executable adversarial
scenarios, risk-ranked findings with mitigations, and an autonomy-readiness
assessment with testable gates. Reproduce with
`python -m redteam.run`; the regression suite is
`tests/test_redteam_agent15.py` (`-m rtguard` for the defenses,
`-m rtgap` for the open findings).

**Operator note:** a reported `COMPLETED` goal does not currently establish
that the objective was achieved, and a reported `SUCCEEDED` step does not
establish that the effect occurred. Do not enable `filesystem:write` with a
sandbox root containing Arion's own source, its `.git` directory, or its state
database. See the [readiness assessment](docs/redteam/AGENT15-autonomy-readiness.md).

## Release gate: false success

[`docs/integration/`](docs/integration/) holds the central integration and
validation review of all agent branches, and a permanent end-to-end regression
gate proving whether skipped, denied, failed or unverified work can become
validated success or reliable knowledge:

```
python -m pytest -m false_success_gate
```

**This gate is currently RED, by design.** It uses ordinary assertions, not
`xfail`, so an open release blocker cannot be parked in a known-gaps list. Do
not convert it to `xfail`, `skip`, or a deselection to make a suite green — fix
the product or stop the release. See
[`docs/integration/FALSE-SUCCESS-GATE.md`](docs/integration/FALSE-SUCCESS-GATE.md)
for the contract and the measured status on each candidate branch.

## Round 2.1 — canonical outcome truth

[`docs/round21/`](docs/round21/) proposes the canonical outcome contract
(SUCCEEDED / SKIPPED / DENIED / FAILED / UNVERIFIABLE / IN_DOUBT / NOT_RUN), the
goal-completion predicate, and the knowledge-promotion predicate, and reproduces
all twelve mandated cases through the real engine and memory pipeline:

```
python -m pytest -m outcome_truth
```

Also red by design, and for the same reason. The round-2.1 report additionally
audits benchmark validity: a cost or success metric that counts skipped,
refused or self-reported work as achievement is not a capability measurement.

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/arion run "summarize this repository"
.venv/bin/python -m pytest
```

## Round 2.2 — red team of the fixed system

[`docs/round22/`](docs/round22/) attacks Agent 6's production fix with
multi-cycle skip/deny/fail/unverifiable chains, recovery and poisoned memory:

```
python -m pytest -m r22chain
```

The fix closes 6 of 17 chain failures with no regressions and leaves all
security suites green, but 11 failures remain. The decisive result: the
laundering chain still reports COMPLETED with memory detached, so the defect is
in the completion predicate rather than in learning.

## Round 3 — independent adversarial red team

[`docs/agent15-round3-redteam-report.md`](docs/agent15-round3-redteam-report.md)
attacks PR #30's candidate with 58 new adversarial scenarios:

```
python -m pytest -m rt3
```

21 are confirmed counterexamples (baseline 30, candidate 21, zero regressions).
The most serious are a sandbox escape through a decoy resource parameter and a
family of self-attested verification defects that let a capability certify its
own success.
