# Arion — Agent 9: Safe Self-Improvement and Code Evolution

**Status:** DESIGN PACKAGE — read-only mission output. No source, test,
dependency, or configuration changes. The normative decision record is
[`docs/adr/ADR-PENDING-safe-self-improvement-boundary.md`](../adr/ADR-PENDING-safe-self-improvement-boundary.md)
(status: **Proposed**; **number PENDING — requested from the central allocator**; pending operator ruling).
**Baseline:** `8e490ef` (merge PR #15, `main`).
**Date:** 2026-12-03.

## Mission

Design a system that enables Arion to propose improvements to its own
software, test them rigorously, and adopt only validated changes — under the
restrictions: no push to main, no merge into production, no weakening of
security controls, no unrestricted self-rewrite authority.

## Bottom line

The design's premise was that Arion *already cannot do the dangerous part*:
the runtime has no VCS-write path and no execution path (audited in Doc 1 §2),
and its mutating file capabilities are DENIED by the default policy. **That
premise is only partly true.** `filesystem.write` / `filesystem.append` are
registered against the checkout root with no protected-path deny, so an operator
policy that grants the write scope and clears `risk_deny` lets the runtime change
its own source, hooks and CI (reproduced; `08-reliability-round-review.md` §3).
Arion therefore does **not** yet have a safe self-improvement boundary, and this
package does not claim one. The design builds the missing half —
measurement, isolation, evaluation, approval, deployment, rollback — around a
proposal channel that exits the runtime as *data* and re-enters the codebase
only through git, gates, and a human merge:

> **Arion proposes. Evidence decides. A human approves. Git records.**

The twenty catalogued experiments are grounded in measured facts at HEAD
(suite: 2055 collected / 2053 passed / 2 skipped / exit 0, two independent
runs; 72 source modules; 181 test modules; 21 demo scripts; no CI, no
benchmarks, no tags — gaps GAP-01–GAP-10 in Doc 1 §6.1).

## Deliverable map

| Mission deliverable | Where |
|---|---|
| Task 1 — audit of code-update & development workflows | `01-workflow-audit.md` |
| Task 2 — realistic & measurable self-improvement classes | `01-workflow-audit.md` §7 |
| **Self-improvement pipeline** (Tasks 3–6, 12) | `02-self-improvement-pipeline.md` |
| **Patch lifecycle diagram** | `03-patch-lifecycle.md` §2–§3 |
| **Evaluation framework** (Tasks 7–9) | `04-evaluation-framework.md` |
| Benchmark-gaming detection (Task 11) | `04-evaluation-framework.md` §3 (GX suite) |
| **20 sample improvement experiments** | `05-experiment-catalog.md` |
| **Rollback and approval policy** (Task 10) | `06-rollback-approval-policy.md` |
| **Risk assessment** | `07-risk-assessment.md` |
| Experimental roadmap (Task 12) | `02-self-improvement-pipeline.md` §8 (SI-0..SI-4) |
| Decision record | `docs/adr/ADR-PENDING-safe-self-improvement-boundary.md` (number pending) |

## Reading order

1. `01-workflow-audit.md` — what exists, what is missing, what is measurable
   (evidence base for everything else).
2. `02-self-improvement-pipeline.md` — the architecture: two planes, four
   roles, tiers T0/T1/T2, bottleneck detection (M1–M6), proposal generator +
   validator (V1–V12), isolation, baselines (with the measured HEAD
   baseline), roadmap SI-0..SI-4.
3. `03-patch-lifecycle.md` — the state machine (`OBSERVED → … → RETAINED /
   ROLLED_BACK`) and its fencing invariants.
4. `04-evaluation-framework.md` — gates G0–G6, the independent evaluator
   (recompute/frozen/no-trust), thresholds, rejection codes, and the GX
   gaming-detection suite (threats T-01..T-10, defenses D-01..D-10).
5. `05-experiment-catalog.md` — the 20 experiments in 4 execution waves.
6. `06-rollback-approval-policy.md` — versioning, deployment, canary,
   revert-only rollback, drills, approval lifecycle, trust ladder L0–L4.
7. `07-risk-assessment.md` — register SIR-01..SIR-15, circuit breakers,
   honest residual-risk statement.

## Restriction compliance (summary)

| Restriction | Enforcement |
|---|---|
| No push to main | pipeline holds no push identity; deploy/rollback are human git actions (Doc 2 §6.1, Doc 6 §2/§3) |
| No merge into production | human-only merge at every trust level; L4 ceiling is docs-only and still human-merged (Doc 6 §4.4) |
| No weakening of security controls | T0 frozen registry + contract test; intake rules V2/V4/V6/V7/V8; gate G4; GX suite; security triggers roll back without review (Doc 2 §5, Doc 4, Doc 6 §2.3) |
| No unrestricted self-rewrite authority | runtime gains no capability (**default-policy only — see `08` §3; R-SI-1 protected-path deny required**); four-role separation; agent actors can never approve; expiry fails closed; hash-bound one-shot approvals; circuit breakers (Doc 2 §1, Doc 6 §4, Doc 7 §3) |

## Provenance

All claims traced to source at `8e490ef`; baseline measurements taken on the
audit machine (Python 3.11.2, pytest 9.2.0, Linux 6.1.158+, deps-freeze
sha256 `9933cbc30d903f95…`) with reproduction commands inline in Doc 1 §1 and
Doc 2 §7.4.

## Round-3 update (2026-12-04)

This package was designed at `8e490ef`; it remains the design rationale but
is **superseded in part** by the Round-3 audit and its companions:

- **Main audit:** `docs/agent9-round3-self-improvement-audit.md` — live-tree
  re-verification (main `77dad38`, pr/30 `0b00b32`, pr/29 `865a55c`, pr/27
  `563f7f4`), authorization/verification-bypass analysis, dependency mapping
  to Agent 6's outcome/memory contracts, milestone compliance.
- **Revised architecture:** `docs/agent9-round3/pipeline-architecture-r3.md`
  (new production anchors: mutation-intents journal + in-doubt fence,
  memory-honesty layer `30f0dee`, capability hardening, resource governor,
  CI-lane lockfile; updated T0/T1 registry; hard limits).
- **Patch lifecycle v2:** `docs/agent9-round3/patch-lifecycle-r3.md`
  (crash journalling, `EXHAUSTED`, 14-state acceptance-contract mapping,
  negative-knowledge rules).
- **Failure scenarios:** `docs/agent9-round3/failure-scenarios.md` (32).
- **Backlog:** `docs/agent9-round3/implementation-backlog.md` (B-01..B-24).
- **This round's in-package corrections (order item 11):** the decision
  record was renumbered ADR-064 → ADR-066 (both self-chosen, **withdrawn 2026-12-05**; the record now carries **ADR-PENDING** and the number is requested from Agent 1). Historical: three-way numbering
  collision resolved; final allocation is the coordinator's), and the gap
  IDs were renamed **G1–G10 → GAP-01–GAP-10** to end the collision with
  evaluation gates G0–G6. The `8e490ef`-dated measurements above are
  retained as historical evidence, clearly dated; Round-3 re-measurements
  are in the audit.
