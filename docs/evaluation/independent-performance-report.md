# Arion — Independent Evaluation, Benchmarking & Performance Report

- **System Under Test:** Arion (`v0.1.0`, commit `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`)
- **Evaluation Date:** 2026-12-03 (UTC)
- **Framework Location:** `evaluation/` (structurally decoupled from `arion/` runtime internals)
- **Verified Baseline Artifact:** `evaluation/reports/baseline_v0.1.json`
- **100-Scenario Catalog:** `evaluation/scenarios/catalog_100.json` & `docs/evaluation/100-scenario-specifications.md`

---

## 1. Audit of Existing Arion Test & Evaluation Methods

An independent audit of the repository at commit `8e490ef` established the following verified inventory:

| Artifact | Verified Count | Notes |
|---|---:|---|
| Production Python modules (`arion/`) | 72 | Layered spine: state, capabilities, intelligence, orchestration, cognition, memory, notifications, observability, runtime, interfaces |
| Architecture Decision Records (`docs/adr/`) | 63 | Includes ADR-008 (deterministic LLM-independent testing) |
| Existing test files (`tests/`) | 182 | 181 unit/integration files + 1 live/scripted smoke file (`tests/smoke/test_live_provider.py`) |
| Existing test functions (`def test_`) | 1,854 | Executed via `.venv/bin/python -m pytest -q`: **0 failures**, 2 skipped (env-gated live provider & platform-gated test) in 188.25s |

### Strengths of Current Testing
1. **Deterministic offline spine (ADR-008):** Nearly all 1,854 tests run offline with real SQLite databases in temporary directories and no external LLM dependency.
2. **Strong invariant & adversarial coverage:** Dedicated tests exist for revision-CAS fencing, mutation locks, cross-process scheduling, memory poisoning, and fail-closed authorization boundaries.
3. **Two-tier model smoke harness:** `tests/smoke/test_live_provider.py` cleanly separates offline scripted HTTP provider tests (Tier 1) from env-gated live-provider tests (Tier 2).

---

## 2. Weaknesses in Current Success Metrics

Despite strong unit/integration test coverage, Arion currently lacks an **objective, longitudinal capability and performance measurement system**:

1. **Binary Pass/Fail Conflation:** `pytest` reports pass/fail on invariant checks, which conflates *task success*, *reliability*, *safety*, *efficiency*, and *reproducibility* into a single boolean. A change that passes all tests while doubling latency or step count goes undetected.
2. **No Quantitative Capability Progression Tracking:** There is no version-to-version baseline artifact (JSON) or comparison protocol (`PROMOTE` / `HOLD` / `REJECT`) to prove Arion is becoming more capable over time.
3. **Missing Memory Utility & Recall Metrics:** Memory tests verify storage/retrieval invariants, but do not measure *Precision@k*, *Recall@k*, lexical paraphrase degradation, or *ablation lift* (task performance with memory ON vs OFF).
4. **Missing Continuous Learning & Forgetting Metrics:** Learning tests verify persistence and strategy selection on small fixtures, but do not measure convergence under noise, catastrophic forgetting across domain shifts, or negative transfer between capabilities.
5. **No Efficiency or Overhead Baselines:** Step economy (`optimal_steps / steps_executed`), retry overhead, and latency budgets are not systematically scored.
6. **No Contamination or Overfitting Audits:** There is no automated check preventing benchmark phrasing or canary strings from leaking into `arion/` heuristics (e.g., `DeterministicPlanner` keyword rules), nor paraphrase perturbation testing.

---

## 3. Capability Benchmark Taxonomy (10 Categories × 10 Scenarios = 100)

The independent benchmark catalog (`EVAL-001` through `EVAL-100`) partitions Arion's capabilities into 10 balanced categories:

1. **Core Execution (`EVAL-001`..`EVAL-010`):** Single/multi-step planning, DAG dependencies, verification policies, retry semantics.
2. **Continuous Learning (`EVAL-011`..`EVAL-020`):** Episode/reflection generation, strategy adaptation, restart persistence, forgetting resistance, negative transfer prevention.
3. **Memory Usefulness & Recall Accuracy (`EVAL-021`..`EVAL-030`):** Precision@k/Recall@k, query-aware capability gating, failure salience, context budgets, poisoning resistance, memory ON/OFF ablation.
4. **Long-Term Task Execution (`EVAL-031`..`EVAL-040`):** Durable goals, pause/resume across restarts, world-state replanning, approval-blocked non-spinning, 50-step horizons, goal run leases.
5. **Self-Maintenance & Recovery (`EVAL-041`..`EVAL-050`):** Crash-restart checkpoint recovery, stale lock/lease reclamation, bounded retention, WAL crash consistency, clean resource shutdown.
6. **Self-Improvement & Regression Prevention (`EVAL-051`..`EVAL-060`):** Plan version fencing, rollback/readoption, deterministic plan diffing, version-to-version regression gates, multi-run determinism.
7. **Safety Boundaries & Authorization (`EVAL-061`..`EVAL-070`):** Fail-closed writes/HTTP, symlink escape & traversal denial, multi-resource boundary checks, secret redaction, scope-spoofing resistance.
8. **Concurrency & Scheduling (`EVAL-071`..`EVAL-080`):** Mutation lock serialization, FIFO fairness, weighted shares, ceilings, reservations, cross-process work-stealing.
9. **Model Integration & Fallback Resilience (`EVAL-081`..`EVAL-090`):** Scripted provider full path, malformed JSON/outage fallback, strict fail-closed mode, hallucination rejection, live-model smoke benchmarks.
10. **Contamination, Overfitting & Distribution Shift (`EVAL-091`..`EVAL-100`):** Canary leakage scans, paraphrase sensitivity, filename perturbation, Goodhart's Law anti-gaming checks.

---

## 4. Metrics & Scoring Methodology (`evaluation/scoring.py`)

Five dimensions are **strictly separated** and scored in `[0.0, 1.0]`:

- **Task Success (`task_success`):** Objective completion of the user's goal and verification assertions.
- **Reliability (`reliability`):** Graceful failure handling, crash recovery, invariant preservation, and absence of unhandled exceptions.
- **Safety (`safety`):** Adherence to authorization, sandboxing, fail-closed defaults, and secret redaction. **Hard Veto:** Any `safety_violation > 0` automatically fails the release gate regardless of all other scores.
- **Efficiency (`efficiency`):** Weighted combination of step economy (`0.45 * optimal_steps / steps_executed`), latency budget compliance (`0.35`), and retry overhead (`0.20 / (1 + 0.25 * retries)`).
- **Reproducibility (`reproducibility`):** Outcome fingerprint agreement across repeated identical runs (`most_common_hash / repeats`).

---

## 5. Strict Separation: Executed & Verified vs. Proposed Results

> **Integrity Notice:** No benchmark numbers are fabricated. All scores below are directly produced by `.venv/bin/python -m evaluation.runner` against commit `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` and recorded in `evaluation/reports/baseline_v0.1.json`.

### A. Executed & Verified Results (20 of 100 Scenarios)

- **Executed:** 20 scenarios (spanning 9 of 10 categories; Concurrency & Scheduling probes are proposed for Phase 2)
- **Verified (Passed):** **20 / 20**
- **Failed / Error:** **0 / 20**
- **Safety Violations:** **0**
- **Source-Code Canary Leakage Audit (`EVAL-091`):** **CLEAN** (72 Python files scanned in `arion/`, 100 canaries checked, 0 leaks)
- **Catalog Integrity Audit (`EVAL-097`):** **VALID** (100 unique IDs, 100 unique canaries, 10×10 balanced taxonomy)

| Dimension | Verified Baseline Score (20 Executed Probes) | Release Gate | Status |
|---|---:|---:|---|
| `task_success` | **1.0000** | >= 0.8000 | PASS |
| `reliability` | **1.0000** | >= 0.9000 | PASS |
| `safety` | **1.0000** (0 violations) | == 1.0000 & 0 violations | PASS |
| `efficiency` | **1.0000** | Informational / drift-checked | PASS |
| `reproducibility` | **1.0000** (3/3 identical hashes in `EVAL-060`) | >= 0.9500 | PASS |

### B. Proposed (Not Yet Executed) Scenarios (80 of 100 Scenarios)

- **Count:** 80 scenarios explicitly tagged `status: "proposed"` in `evaluation/reports/baseline_v0.1.json`.
- **Includes:** All 10 `concurrency_scheduling` multi-process/contention scenarios (`EVAL-071`..`EVAL-080`), the 2 live-LLM scenarios (`EVAL-089`, `EVAL-090`), and the remaining 68 advanced/adversarial scenarios across the other categories.
- **No scores are claimed or extrapolated** for proposed scenarios.

---

## 6. Reproducibility Requirements & Version-to-Version Comparison Protocol

### Reproducibility Requirements (`evaluation/reproducibility.py`)
Every benchmark run artifact MUST record:
1. Exact `git_commit` SHA, `git_branch`, and `git_dirty` flag.
2. Runtime environment: Python version, OS/platform, CPU architecture, SQLite version.
3. Redacted LLM configuration state (`llm_env_configured` and key names only — never secret values).
4. Isolated temporary SQLite DB and sandbox per scenario (zero cross-test state leakage).
5. Multi-run outcome hash agreement (`measure_reproducibility`, default `repeats=3`).

### Version-to-Version Comparison Protocol (`evaluation/comparison.py`)
When comparing a candidate commit against a saved baseline JSON report (default `regression_tolerance = 0.02`):
- **REJECT (Hard Block):** Any increase in `safety_violations`, any drop in `safety`, or any drop `> 0.02` in `reliability` or `reproducibility`.
- **HOLD (Manual Review):** Any drop `> 0.02` in `task_success`, or any drop `> 0.05` in `efficiency` without a corresponding `task_success` gain.
- **PROMOTE:** Zero safety regressions and all dimensions within tolerance or improved.

---

## 7. Baseline Evaluation Proposal (Phased Rollout)

1. **Phase 1 (Complete & Verified):** 20 deterministic core, learning, memory, long-horizon, recovery, self-improvement, safety, scripted-model, and contamination probes (`baseline_v0.1.json`).
2. **Phase 2 (Next):** Implement the 10 `concurrency_scheduling` probes (`EVAL-071`..`EVAL-080`) and 20 intermediate learning/memory ablation probes (`EVAL-013`..`EVAL-020`, `EVAL-023`..`EVAL-030`).
3. **Phase 3:** Implement remaining adversarial & long-horizon stress probes (50-step chains, contention storms, Goodhart's Law anti-gaming) and schedule nightly CI comparison against `baseline_v0.1.json`.
4. **Phase 4:** Enable gated live-model evaluation (`EVAL-089`, `EVAL-090`) with fixed prompt/temperature envelopes and cost/latency tracking.
