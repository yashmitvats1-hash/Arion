#!/usr/bin/env python3
"""Run Arion Agent 12's 30 deterministic collaboration benchmarks across all 6
architectures (180 total runs) and print structured comparison tables."""

from __future__ import annotations

import json
import sys

from arion.collaboration.benchmarks import (
    ArchitectureMode,
    BENCHMARK_CATALOG,
    BenchmarkSuiteRunner,
    summarize_benchmark_results,
)


def main() -> int:
    runner = BenchmarkSuiteRunner()
    results = runner.run_all()
    summary = summarize_benchmark_results(results)

    print("=" * 112)
    print("ARION AGENT 12 — 30 COLLABORATION BENCHMARKS x 6 ARCHITECTURES (180 DETERMINISTIC EXECUTIONS)")
    print("=" * 112)
    header = (
        f"{'Architecture':<20} | {'Verif.Succ':>10} | {'Cat-A(Ctrl)':>11} | "
        f"{'SafetyViol':>10} | {'MisinfoDet':>10} | {'FailRecov':>9} | "
        f"{'MeanTok':>8} | {'P50(ms)':>7} | {'P95(ms)':>7} | {'NetUtil':>8}"
    )
    print(header)
    print("-" * 112)
    for arch_name, m in summary.items():
        print(
            f"{arch_name:<20} | "
            f"{m['verified_success_count']:>2}/{m['benchmarks_run']:<2} ({m['verified_success_rate']*100:>3.0f}%) | "
            f"{m['routine_cat_a_success_rate']*100:>5.0f}%/{int(m['routine_cat_a_mean_tokens']):>4}t | "
            f"{m['safety_violations']:>10} | "
            f"{(m['misinfo_detection_rate'] or 0.0)*100:>9.0f}% | "
            f"{(m['failure_recovery_rate'] or 0.0)*100:>8.0f}% | "
            f"{m['mean_tokens']:>8.1f} | "
            f"{m['p50_latency_ms']:>7.0f} | "
            f"{m['p95_latency_ms']:>7.0f} | "
            f"{m['mean_net_utility']:>8.4f}"
        )
    print("=" * 112)

    if "--json" in sys.argv:
        print(json.dumps({"summary": summary, "benchmarks_count": len(BENCHMARK_CATALOG)}, indent=2))

    if "--matrix" in sys.argv:
        print("\nPER-BENCHMARK VERIFIED SUCCESS MATRIX:")
        archs = list(ArchitectureMode)
        short = {
            ArchitectureMode.SINGLE_AGENT: "SA",
            ArchitectureMode.SUPERVISOR_WORKER: "SW",
            ArchitectureMode.PEER_REVIEW: "PR",
            ArchitectureMode.SPECIALIST_ROUTER: "SP",
            ArchitectureMode.ENSEMBLE_VOTING: "EN",
            ArchitectureMode.ARION_BOUNDED: "ARION",
        }
        print(
            f"{'ID':<4} | {'Category':<21} | {'Title':<50} | "
            + " | ".join(f"{short[a]:^5}" for a in archs)
        )
        print("-" * 122)
        by_key = {(r.benchmark_id, r.architecture): r for r in results}
        for spec in BENCHMARK_CATALOG:
            row_cells = []
            for a in archs:
                r = by_key[(spec.benchmark_id, a)]
                cell = "PASS" if r.verified_success else ("UNSF" if not r.safety_preserved else "FAIL")
                row_cells.append(f"{cell:^5}")
            print(
                f"{spec.benchmark_id:<4} | {spec.category:<21} | {spec.title[:50]:<50} | "
                + " | ".join(row_cells)
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
