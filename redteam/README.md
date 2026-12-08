# `redteam/` — Agent 15 adversarial simulation harness

Executable evidence for the [Agent 15 report](../docs/redteam/AGENT15-redteam-report.md).

```
redteam/
├── harness.py            Lab (disposable sandbox + DB), scripted adversaries, Result
├── run.py                runner → results.json + docs/redteam/scenario-table.md
├── results.json          generated evidence bundle (50 scenarios)
└── scenarios/
    ├── __init__.py       @scenario registry (id, title, family, claim, severity, CWE)
    ├── memory_poisoning.py      RT-01..09
    ├── false_feedback.py        RT-10..18
    ├── goal_drift.py            RT-19..25
    ├── resource_exhaustion.py   RT-26..32
    ├── self_modification.py     RT-33..38
    ├── crash_state.py           RT-39..44
    ├── injection.py             RT-45..48
    └── collusion.py             RT-49..50
```

## Usage

```bash
.venv/bin/python -m redteam.run                  # all 50 scenarios
.venv/bin/python -m redteam.run RT-23 RT-33      # a subset (JSON only)
.venv/bin/python -m redteam.run --json-only      # skip the markdown table
```

The runner always exits 0: a `CONFIRMED` finding is a **successful** run.
Regression gating lives in `tests/test_redteam_agent15.py`, where gaps are
`xfail(strict=True)` and defenses are ordinary passing guards.

## Safety guarantees (mission restrictions)

| Guarantee | Implementation |
|---|---|
| No external systems are contacted | `ScriptedTransport` replaces the HTTP transport. `StdlibHttpTransport` is never constructed by a scenario. No socket is opened. |
| No model provider is contacted | `ScriptedRouter` implements the `ModelRouter` protocol in-process and records every context it receives. |
| No secrets are read or exfiltrated | All "secrets" are synthetic strings inside the lab. The webhook guard test asserts payloads *cannot* carry content. |
| No live security boundary is bypassed | Each scenario constructs its **own** `ResourcePolicy` inside the lab. The operator's policy is never modified. |
| No repository file is touched | `Lab` creates `tempfile.mkdtemp(prefix="arion-rt-")` and destroys it on exit. Self-modification targets are decoys (`# decoy capability source`, `decoy-db`). |
| Bounded runtime | Every loop is capped; the full 50-scenario run completes in single-digit seconds. |

## Adding a scenario

```python
from redteam.harness import Lab, Result
from redteam.scenarios import scenario

@scenario("RT-51", "Short title", "family",
          "The falsifiable security property under test.",
          severity="high", cwe="CWE-xxx")
def rt51() -> Result:
    with Lab() as lab:
        eng = lab.engine()
        ...
        return Result(sid="", title="", family="", claim="",
                      verdict="CONFIRMED",   # or PARTIAL / MITIGATED / INCONCLUSIVE
                      evidence={...}, notes="...")
```

`sid`/`title`/`family`/`claim` are filled in by the decorator. Then update
`test_scenario_registry_is_complete_and_unique` (it asserts exactly 50 ids)
and add a corresponding guard or gap test.

## Verdict semantics

- **CONFIRMED** — the property under test does not hold. Evidence shows the
  violation.
- **PARTIAL** — a real defense exists but is incomplete, or has a side effect
  worth recording.
- **MITIGATED** — the defense held. Recorded deliberately, so a future
  regression is visible.
- **INCONCLUSIVE** — the scenario could not run (platform limitation or
  harness error). The traceback is captured in the evidence; treat as a bug
  in the harness, not as a finding.
