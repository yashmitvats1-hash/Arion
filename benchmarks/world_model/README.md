# Arion world-model benchmark suite (Agent 17 / M10)

Thirty causal-reasoning and outcome-prediction cases, a deterministic scorer,
and four adapters. **Research artifact — not part of the shipped runtime.**
Nothing under `arion/` imports this package (a test asserts it).

```bash
# score everything
.venv/bin/python benchmarks/world_model/harness.py --adapter all

# write the evidence files
.venv/bin/python benchmarks/world_model/harness.py --adapter all \
    --json benchmarks/world_model/results/report.json \
    --markdown benchmarks/world_model/results/report.md

# integrity + measured-gap + invariant tests
.venv/bin/python -m pytest tests/test_world_model_benchmarks.py -q
```

Stdlib only. No network, no model provider, no live filesystem, no wall clock.
Identical inputs always produce an identical report.

## Layout

| Path | Purpose |
|---|---|
| `cases.json` | the 30 cases, the answer contract, and the scenario conventions |
| `harness.py` | suite validation, per-query scorers, aggregation, calibration, CLI |
| `adapters/baseline_arion.py` | **the shipping runtime**, driven through real Arion components; adds no capability Arion lacks |
| `adapters/reference_v1.py` | the proposed design as a **non-shipping prototype** |
| `adapters/null_model.py` | constant optimistic predictor (the floor) |
| `adapters/oracle.py` | reads the answer key — a **scorer self-test**, never a model result |
| `results/` | generated, committed evidence (`report.json`, `report.md`) |

## Families (3 cases each)

`predict_outcome`, `predict_effect`, `rank_actions`, `attribute_cause`,
`counterfactual`, `intervention`, `detect_change`, `staleness`,
`belief_update`, `abstention`.

## Current measured result

| Adapter | Overall | Supported-only | Coverage | ECE |
|---|---|---|---|---|
| `baseline` (Arion today) | 0.265 | 0.441 | 60% | 0.391 |
| `null` (constant) | 0.426 | 0.426 | 100% | 0.300 |
| `reference` (proposed) | 0.999 | 0.999 | 100% | 0.067 |
| `oracle` (self-test) | 1.000 | 1.000 | 100% | 0.000 |

**Read the caveat with the number.** The reference prototype and the cases were
co-designed, so 0.999 is a design-validation result, not a generalization
measurement. Calibration rests on only four probabilistic answers. See
[`docs/m10-world-model-benchmarks.md`](../../docs/m10-world-model-benchmarks.md)
§6 for the full threats-to-validity list and the held-out extension protocol.

## Adding a case

1. Append to `cases.json` with a unique `WM-NN` id, `family == query`, a
   `scenario`, an `expected`, a `rationale` and a `naive_answer`.
2. Keep the family count at three, or update `validate_suite` and the tests
   deliberately — the shape check is intentional.
3. Re-run the harness and commit the regenerated `results/`.
4. If the case exposes a new defect in the shipping runtime, add a
   `test_baseline_gap_*` test naming the defect and the phase that fixes it.

## Writing a new adapter

Implement `answer(case) -> dict` and register it in `harness.get_adapters()`.
Return `{"unsupported": True, "reason": ...}` where the system has no seam —
unsupported is reported separately from wrong. **Never read `case["expected"]`**;
an AST test enforces this for every adapter except the oracle.
