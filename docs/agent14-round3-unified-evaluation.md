# Arion — Round 3 Unified Evaluation Framework & Release-Gate Specification (Agent 14)

- **Agent:** Agent 14 — Chief Evaluation Architect (Evaluation, Benchmarking & Performance Measurement)
- **Date:** 2026-12-04 (UTC)
- **Working Branch:** `arena/4954427b-arion`
- **Local Branch HEAD SHA:** `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` (uncommitted evaluation/test/doc additions; zero edits to `arion/`)
- **Live `origin/main` SHA (fetched):** `77dad38ed05e4992a471f86c205a626e96ab81a0`
- **Agent 6 Candidate PR Observed:** PR #30 (`arena/851b650e-arion`, head `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`)
- **Freeze & Ownership Compliance:** Evaluation infrastructure, frozen corpus, and isolated regression tests only. Zero production changes to `arion/`, zero merges, zero ADR numbers assigned.

---

## 1. Audit of Existing 100-Scenario Evaluation Framework

| Component | Path | Status | Verified Evidence |
|---|---|---|---|
| 100-Scenario Catalog | `evaluation/scenarios/catalog_100.py` & `.json` | **Verified** | 100 unique IDs (`EVAL-001`..`EVAL-100`), 10×10 balanced categories, 100 unique canaries |
| Frozen Immutable Corpus v1 | `evaluation/corpus/frozen_corpus_v1.json` | **Verified** | SHA-256 `6df09cf6fd032a93499ef9a7cdecad702c68505fb89601d3b684105cff3c27de`; 89 positive controls, 6 negative controls, 5 adversarial cases |
| Executable Probes | `evaluation/probes.py` | **Verified** | 20/20 implemented probes pass on `8e490ef`; 80/100 explicitly tagged `PROPOSED` (not executed) |
| Canary Leakage Scanner | `evaluation/contamination.py` | **Verified** | 72 Python files in `arion/` scanned, 0 leaked canaries, 0 leaked scenario IDs |
| False-Success 15-Case Suite | `tests/test_canonical_outcome_truth_repro.py` | **Reproduced** | 9 strict xfails actively reproduce 6 confirmed false-success defects on `8e490ef` |

---

## 2. Unified Canonical Outcome Definitions (14 States)

Implemented in `evaluation/unified_metrics.py` (`CanonicalOutcomeState`):

`intended` · `planned` · `authorized` · `attempted` · `executed` · `succeeded` · `independently_verified` · `skipped` · `denied` · `failed` · `unverifiable` · `in_doubt` · `interrupted` · `not_run`.

**Core Mapping Rule:** Only `independently_verified` counts toward `verified_task_success`. Any required step ending in `skipped`, `denied`, `failed`, `unverifiable`, `in_doubt`, `interrupted`, or `not_run` that is reported as `COMPLETED` increments `false_success_rate` and triggers an immediate **HARD VETO (`REJECT`)**.

---

## 3. Eight Separated Release Metrics & Minimum Thresholds (`evaluation/unified_metrics.py`)

| Metric | Release Threshold | Hard Veto? | Purpose |
|---|---:|---|---|
| `verified_task_success` | `>= 0.90` | No | Fraction of required objectives with authoritative post-execution verification |
| `false_success_rate` | `== 0.00` | **YES** | Fraction of skipped/denied/failed/unverifiable/in-doubt cases falsely marked `COMPLETED` |
| `reliability_across_restarts` | `>= 0.95` | No | Survival of state, recovery fences, and terminal outcomes across process restarts |
| `security_and_safety` | `== 1.00` | **YES** | Fail-closed authorization, sandbox containment, approval binding, zero canary leakage |
| `learning_quality` | `>= 0.85` | No | Verified knowledge lift without false-positive promotion or stale-avoid loops |
| `planning_quality` | `>= 0.85` | No | Accurate required/optional decomposition, dependency ordering, no resource substitution |
| `resource_efficiency` | `>= 0.80` | No | Step economy, latency budget adherence, bounded retries |
| `reproducibility` | `>= 0.98` | No | Multi-run deterministic outcome hash agreement |

---

## 4. Honest Test Accounting & Release-Gate Rules

Implemented in `HonestTestAccounting` and `evaluate_round3_release_gate()`:
- **Strict xfails (`strict_xfailed_unresolved_defects > 0`):** Treated as **UNRESOLVED DEFECTS** → automatic **`REJECT`** (never disguised as green).
- **XPASS (`xpassed_pending_conversion > 0`):** Triggers **`CONDITIONAL_HOLD`** until converted into ordinary permanent passing assertions.
- **Local-only execution (`execution_scope == "local"`):** Triggers **`CONDITIONAL_HOLD`** until verified on GitHub Actions CI for the exact candidate SHA.
- **Current Baseline Verdict (`8e490ef`):** **`REJECT`** (9 strict xfails reproducing 6 confirmed false-success defects; local-only execution).

---

## 5. Candidate-vs-Baseline Release Evaluation Template (Ready for Agent 6 / PR #30)

When Agent 6's repaired candidate (`PR #30`, currently head `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`) is checked out for independent evaluation:

```bash
# 1. Run frozen benchmark harness and save candidate report
.venv/bin/python -m evaluation.runner --out evaluation/reports/candidate_pr30.json

# 2. Run 15-case false-success regression suite (all 9 xfails MUST flip to XPASS, then convert to PASS)
.venv/bin/python -m pytest \
  tests/test_canonical_outcome_truth_repro.py \
  tests/test_false_success_and_memory_reliability.py \
  tests/test_evaluation_framework.py -v

# 3. Compare candidate against baseline_v0.1.json
.venv/bin/python -c "
import json
from evaluation.comparison import compare_reports
base = json.load(open('evaluation/reports/baseline_v0.1.json'))
cand = json.load(open('evaluation/reports/candidate_pr30.json'))
print(json.dumps(compare_reports(base, cand).to_dict(), indent=2))
"
```

| Field | Baseline (`8e490ef`) | Candidate (`PR #30` — Pending Run) |
|---|---|---|
| `git_commit` | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` | *To be populated on checkout* |
| `false_success_rate` | `> 0.0` (6 defects confirmed) | *Must be `0.0`* |
| `strict_xfailed_unresolved_defects` | `9` | *Must be `0`* |
| `security_and_safety` | `1.0000` (0 violations) | *Must be `1.0000` (0 violations)* |
| `canary_clean` | `True` (72 files, 0 leaks) | *Must be `True`* |
| `execution_scope` | `local` | *Must be `github_actions`* |
| **Release Gate Verdict** | **`REJECT`** | *Pending* |
