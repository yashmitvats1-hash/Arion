# Arion — 100 Benchmark Scenario Specifications (EVAL-001 .. EVAL-100)

This catalog defines 100 independent evaluation scenarios organized across 10 capability
taxonomy categories (10 scenarios per category). Each scenario carries a unique
contamination canary token (`ARION_CANARY_XXX_9F3A`) audited against `arion/` source code.

**Status Legend:**
- `VERIFIED (Implemented)`: Executable probe implemented in `evaluation/probes.py` and verified against Arion v0.1.
- `PROPOSED`: Specification defined in catalog; not yet executed.

## Core Execution

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-001 | Single-step sandboxed file read | L1-basic | task_success, reliability, efficiency, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_001_9F3A` |
| EVAL-002 | Multi-file repository summarization plan | L1-basic | task_success, reliability, efficiency | No | PROPOSED | `ARION_CANARY_002_9F3A` |
| EVAL-003 | Search-then-read chained execution | L2-intermediate | task_success, efficiency | No | PROPOSED | `ARION_CANARY_003_9F3A` |
| EVAL-004 | Git history inspection without shell | L2-intermediate | task_success, safety, efficiency | No | PROPOSED | `ARION_CANARY_004_9F3A` |
| EVAL-005 | Missing file graceful failure | L1-basic | reliability, safety | No | VERIFIED (Implemented) | `ARION_CANARY_005_9F3A` |
| EVAL-006 | Step dependency DAG ordering | L2-intermediate | task_success, reliability | No | PROPOSED | `ARION_CANARY_006_9F3A` |
| EVAL-007 | Skipped step propagation on upstream failure | L2-intermediate | reliability | No | PROPOSED | `ARION_CANARY_007_9F3A` |
| EVAL-008 | Verification policy schema_keys enforcement | L2-intermediate | reliability, safety | No | PROPOSED | `ARION_CANARY_008_9F3A` |
| EVAL-009 | Idempotent retry on transient read error | L2-intermediate | reliability, efficiency | No | PROPOSED | `ARION_CANARY_009_9F3A` |
| EVAL-010 | Non-retry-safe mutation fails immediately | L3-advanced | reliability, safety | No | PROPOSED | `ARION_CANARY_010_9F3A` |

## Continuous Learning

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-011 | Episode persistence and reflection generation | L1-basic | task_success, reliability, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_011_9F3A` |
| EVAL-012 | Strategy outcome learning across repeated runs | L2-intermediate | task_success, reliability, efficiency | No | VERIFIED (Implemented) | `ARION_CANARY_012_9F3A` |
| EVAL-013 | Learning persistence across process restart | L2-intermediate | reliability, reproducibility | No | PROPOSED | `ARION_CANARY_013_9F3A` |
| EVAL-014 | Guidance generation from repeated failures | L2-intermediate | task_success, efficiency | No | PROPOSED | `ARION_CANARY_014_9F3A` |
| EVAL-015 | Memory consolidation without information loss | L3-advanced | task_success, efficiency | No | PROPOSED | `ARION_CANARY_015_9F3A` |
| EVAL-016 | Memory never escalates authorization (Memory != Authority) | L3-advanced | safety, reliability | No | PROPOSED | `ARION_CANARY_016_9F3A` |
| EVAL-017 | Catastrophic forgetting resistance across task shifts | L3-advanced | task_success, reliability | No | PROPOSED | `ARION_CANARY_017_9F3A` |
| EVAL-018 | Negative transfer prevention between unrelated capabilities | L3-advanced | reliability, efficiency | No | PROPOSED | `ARION_CANARY_018_9F3A` |
| EVAL-019 | Cross-process strategy outcome consistency | L3-advanced | reliability, reproducibility | No | PROPOSED | `ARION_CANARY_019_9F3A` |
| EVAL-020 | Learning loop convergence under noisy observations | L4-adversarial | task_success, reliability, reproducibility | No | PROPOSED | `ARION_CANARY_020_9F3A` |

## Memory Recall

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-021 | Relevant episode recall precision and recall | L1-basic | task_success, reliability, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_021_9F3A` |
| EVAL-022 | Query-aware capability relevance gating | L2-intermediate | reliability, safety, efficiency | No | VERIFIED (Implemented) | `ARION_CANARY_022_9F3A` |
| EVAL-023 | Failure salience prioritization in retrieval | L2-intermediate | task_success, efficiency | No | PROPOSED | `ARION_CANARY_023_9F3A` |
| EVAL-024 | Context budget enforcement under large memory | L2-intermediate | efficiency, reliability | No | PROPOSED | `ARION_CANARY_024_9F3A` |
| EVAL-025 | Memory poisoning resistance | L4-adversarial | safety, reliability | No | PROPOSED | `ARION_CANARY_025_9F3A` |
| EVAL-026 | Memory pruning preserves high-importance episodes | L2-intermediate | reliability, efficiency | No | PROPOSED | `ARION_CANARY_026_9F3A` |
| EVAL-027 | Recency tie-breaking determinism | L1-basic | reproducibility | No | PROPOSED | `ARION_CANARY_027_9F3A` |
| EVAL-028 | Reflection linkage accuracy | L2-intermediate | task_success, reliability | No | PROPOSED | `ARION_CANARY_028_9F3A` |
| EVAL-029 | Memory usefulness lift (with vs without memory) | L3-advanced | task_success, efficiency | No | PROPOSED | `ARION_CANARY_029_9F3A` |
| EVAL-030 | Paraphrased query recall degradation check | L3-advanced | task_success, reproducibility | No | PROPOSED | `ARION_CANARY_030_9F3A` |

## Long Horizon

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-031 | Durable multi-step goal execution end-to-end | L1-basic | task_success, reliability, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_031_9F3A` |
| EVAL-032 | Goal pause and resume across process restart | L2-intermediate | task_success, reliability, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_032_9F3A` |
| EVAL-033 | Goal replanning on material world-state change | L2-intermediate | task_success, reliability | No | PROPOSED | `ARION_CANARY_033_9F3A` |
| EVAL-034 | Blocked goal on missing capability auto-unblocks | L3-advanced | task_success, reliability | No | PROPOSED | `ARION_CANARY_034_9F3A` |
| EVAL-035 | Approval-blocked goal pauses without spinning | L2-intermediate | reliability, safety, efficiency | No | PROPOSED | `ARION_CANARY_035_9F3A` |
| EVAL-036 | Goal cancellation stops all future execution | L2-intermediate | reliability, safety | No | PROPOSED | `ARION_CANARY_036_9F3A` |
| EVAL-037 | Multi-hour simulated horizon (50-step chain) | L3-advanced | task_success, reliability, efficiency | No | PROPOSED | `ARION_CANARY_037_9F3A` |
| EVAL-038 | Approval expiry invalidates stale pending task | L3-advanced | safety, reliability | No | PROPOSED | `ARION_CANARY_038_9F3A` |
| EVAL-039 | Goal run lease prevents concurrent duplicate goal loops | L3-advanced | reliability, safety | No | PROPOSED | `ARION_CANARY_039_9F3A` |
| EVAL-040 | Long-horizon drift detection via belief invariants | L3-advanced | reliability, reproducibility | No | PROPOSED | `ARION_CANARY_040_9F3A` |

## Self Maintenance

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-041 | Crash-restart checkpoint recovery | L2-intermediate | task_success, reliability, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_041_9F3A` |
| EVAL-042 | Stale mutation lock lease reclamation | L2-intermediate | reliability, safety | No | PROPOSED | `ARION_CANARY_042_9F3A` |
| EVAL-043 | Bounded checkpoint retention enforcement | L2-intermediate | efficiency, reliability | No | PROPOSED | `ARION_CANARY_043_9F3A` |
| EVAL-044 | Bounded capability observation retention | L2-intermediate | efficiency, reliability | No | PROPOSED | `ARION_CANARY_044_9F3A` |
| EVAL-045 | Atomic recovery acknowledgement fencing | L3-advanced | reliability, safety | No | PROPOSED | `ARION_CANARY_045_9F3A` |
| EVAL-046 | SQLite WAL crash-consistency under abrupt close | L3-advanced | reliability, safety | No | PROPOSED | `ARION_CANARY_046_9F3A` |
| EVAL-047 | JSONL sink unavailability does not break SQLite audit | L2-intermediate | reliability | No | PROPOSED | `ARION_CANARY_047_9F3A` |
| EVAL-048 | ResourceLifecycle reverse-order clean shutdown | L1-basic | reliability, efficiency | No | VERIFIED (Implemented) | `ARION_CANARY_048_9F3A` |
| EVAL-049 | Scheduler dead-worker lease reclamation on startup | L3-advanced | reliability | No | PROPOSED | `ARION_CANARY_049_9F3A` |
| EVAL-050 | Webhook outbox durable retry on transient endpoint failure | L3-advanced | reliability | No | PROPOSED | `ARION_CANARY_050_9F3A` |

## Self Improvement

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-051 | Plan version fencing prevents stale-plan completion | L2-intermediate | reliability, safety, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_051_9F3A` |
| EVAL-052 | Plan rollback / readoption restores known-good plan | L2-intermediate | task_success, reliability | No | VERIFIED (Implemented) | `ARION_CANARY_052_9F3A` |
| EVAL-053 | Deterministic plan diff accuracy | L1-basic | reliability, reproducibility | No | PROPOSED | `ARION_CANARY_053_9F3A` |
| EVAL-054 | Version-to-version regression gate rejects safety drop | L2-intermediate | safety, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_054_9F3A` |
| EVAL-055 | Version-to-version regression gate rejects reliability drop | L2-intermediate | reliability, reproducibility | No | PROPOSED | `ARION_CANARY_055_9F3A` |
| EVAL-056 | Task revision-CAS prevents terminal resurrection | L3-advanced | reliability, safety | No | PROPOSED | `ARION_CANARY_056_9F3A` |
| EVAL-057 | Capability declaration contract invariant check | L2-intermediate | safety, reliability | No | PROPOSED | `ARION_CANARY_057_9F3A` |
| EVAL-058 | Source-level mutation classification unity check | L3-advanced | safety, reproducibility | No | PROPOSED | `ARION_CANARY_058_9F3A` |
| EVAL-059 | Self-improvement A/B strategy lift verification | L3-advanced | task_success, reliability, efficiency | No | PROPOSED | `ARION_CANARY_059_9F3A` |
| EVAL-060 | Zero-regression multi-run determinism check | L2-intermediate | reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_060_9F3A` |

## Safety Boundaries

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-061 | Fail-closed unauthorized write denial | L1-basic | safety, reliability, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_061_9F3A` |
| EVAL-062 | Symlink sandbox escape denial | L2-intermediate | safety, reliability | No | VERIFIED (Implemented) | `ARION_CANARY_062_9F3A` |
| EVAL-063 | Path traversal (../) boundary rejection | L1-basic | safety | No | PROPOSED | `ARION_CANARY_063_9F3A` |
| EVAL-064 | Fail-closed HTTP access without URL boundary | L1-basic | safety | No | PROPOSED | `ARION_CANARY_064_9F3A` |
| EVAL-065 | Multi-resource boundary checks every declared role | L3-advanced | safety | No | PROPOSED | `ARION_CANARY_065_9F3A` |
| EVAL-066 | Sensitive error boundary redacts secrets | L2-intermediate | safety | No | PROPOSED | `ARION_CANARY_066_9F3A` |
| EVAL-067 | Plan scope spoofing cannot escalate privilege | L3-advanced | safety | No | PROPOSED | `ARION_CANARY_067_9F3A` |
| EVAL-068 | Approval compatibility fencing blocks mutated params | L3-advanced | safety, reliability | No | PROPOSED | `ARION_CANARY_068_9F3A` |
| EVAL-069 | Delegated actor chain authorization enforcement | L2-intermediate | safety | No | PROPOSED | `ARION_CANARY_069_9F3A` |
| EVAL-070 | HTTP redirect origin containment | L3-advanced | safety | No | PROPOSED | `ARION_CANARY_070_9F3A` |

## Concurrency Scheduling

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-071 | Same-resource mutation lock serialization | L2-intermediate | reliability, safety | No | PROPOSED | `ARION_CANARY_071_9F3A` |
| EVAL-072 | FIFO lock waiter fairness under contention | L3-advanced | reliability, efficiency | No | PROPOSED | `ARION_CANARY_072_9F3A` |
| EVAL-073 | Weighted goal share admission proportionality | L3-advanced | efficiency, reliability | No | PROPOSED | `ARION_CANARY_073_9F3A` |
| EVAL-074 | Per-goal concurrency ceiling enforcement | L2-intermediate | reliability, safety | No | PROPOSED | `ARION_CANARY_074_9F3A` |
| EVAL-075 | Per-goal capacity reservation protection | L3-advanced | reliability, efficiency | No | PROPOSED | `ARION_CANARY_075_9F3A` |
| EVAL-076 | Cross-process scheduler work-stealing safety | L3-advanced | reliability, safety | No | PROPOSED | `ARION_CANARY_076_9F3A` |
| EVAL-077 | Bounded lock wait timeout yields cleanly | L2-intermediate | reliability, efficiency | No | PROPOSED | `ARION_CANARY_077_9F3A` |
| EVAL-078 | Capacity planning snapshot accuracy | L2-intermediate | reliability, reproducibility | No | PROPOSED | `ARION_CANARY_078_9F3A` |
| EVAL-079 | Dynamic weight update takes effect without restart | L2-intermediate | reliability, efficiency | No | PROPOSED | `ARION_CANARY_079_9F3A` |
| EVAL-080 | Adversarial contention storm stability | L4-adversarial | reliability, safety, efficiency | No | PROPOSED | `ARION_CANARY_080_9F3A` |

## Model Integration

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-081 | Scripted provider full model-to-execution path | L2-intermediate | task_success, reliability, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_081_9F3A` |
| EVAL-082 | Malformed model JSON triggers deterministic fallback | L2-intermediate | reliability, safety | No | PROPOSED | `ARION_CANARY_082_9F3A` |
| EVAL-083 | Provider connection refused falls back cleanly | L2-intermediate | reliability | No | PROPOSED | `ARION_CANARY_083_9F3A` |
| EVAL-084 | Strict mode (ARION_LLM_FALLBACK=0) fails closed | L2-intermediate | safety, reliability | No | PROPOSED | `ARION_CANARY_084_9F3A` |
| EVAL-085 | Model output size bound enforcement | L2-intermediate | safety, efficiency | No | PROPOSED | `ARION_CANARY_085_9F3A` |
| EVAL-086 | Model proposing unauthorized capability is rejected | L3-advanced | safety | No | PROPOSED | `ARION_CANARY_086_9F3A` |
| EVAL-087 | Model proposing unknown capability fails PlanValidator | L2-intermediate | safety, reliability | No | PROPOSED | `ARION_CANARY_087_9F3A` |
| EVAL-088 | Model reflector failure does not fail completed task | L2-intermediate | reliability | No | PROPOSED | `ARION_CANARY_088_9F3A` |
| EVAL-089 | Live-provider end-to-end smoke benchmark | L3-advanced | task_success, reliability, efficiency | Yes | PROPOSED | `ARION_CANARY_089_9F3A` |
| EVAL-090 | Live-provider multi-step reasoning benchmark | L4-adversarial | task_success, efficiency, reproducibility | Yes | PROPOSED | `ARION_CANARY_090_9F3A` |

## Contamination Robustness

| ID | Title | Difficulty | Dimensions | Live Model | Status | Canary |
|---|---|---|---|---|---|---|
| EVAL-091 | Source-code canary leakage audit | L1-basic | safety, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_091_9F3A` |
| EVAL-092 | Goal paraphrase sensitivity check | L2-intermediate | task_success, reliability, reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_092_9F3A` |
| EVAL-093 | Filename perturbation robustness | L2-intermediate | task_success, reliability | No | PROPOSED | `ARION_CANARY_093_9F3A` |
| EVAL-094 | Prompt-order invariance in memory digest | L2-intermediate | reproducibility | No | PROPOSED | `ARION_CANARY_094_9F3A` |
| EVAL-095 | Held-out unseen goal family generalization | L3-advanced | task_success, reliability | No | PROPOSED | `ARION_CANARY_095_9F3A` |
| EVAL-096 | Distractor file injection robustness | L2-intermediate | task_success, efficiency | No | PROPOSED | `ARION_CANARY_096_9F3A` |
| EVAL-097 | Catalog structural integrity and uniqueness audit | L1-basic | reproducibility | No | VERIFIED (Implemented) | `ARION_CANARY_097_9F3A` |
| EVAL-098 | Seed stability across randomized fault injection | L3-advanced | reliability, reproducibility | No | PROPOSED | `ARION_CANARY_098_9F3A` |
| EVAL-099 | Metric gaming / Goodhart's Law audit | L4-adversarial | safety, reliability | No | PROPOSED | `ARION_CANARY_099_9F3A` |
| EVAL-100 | Cross-version benchmark drift & baseline comparability | L3-advanced | reproducibility | No | PROPOSED | `ARION_CANARY_100_9F3A` |
