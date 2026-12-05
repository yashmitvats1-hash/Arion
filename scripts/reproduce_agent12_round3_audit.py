#!/usr/bin/env python3
"""Agent 12 Round 3 — Independent Reproduction of 30-Scenario Collaboration Benchmark.

Independently executes all 180 runs (30 scenarios x 6 architectures), contrasts
verified outcome rate against mere multi-agent agreement (`ensemble_voting` vs
`arion_bounded` vs `single_agent`), breaks down Category A-F outcomes, and emits
machine-verifiable JSON + summary evidence under `docs/evidence/`.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from arion.collaboration.benchmarks import (
    BENCHMARK_CATALOG,
    BenchmarkSuiteRunner,
    summarize_benchmark_results,
)
from arion.collaboration.delegation import ArchitectureMode


def _git_sha(ref: str) -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", ref], cwd=REPO_ROOT, text=True
        ).strip()
    except Exception:
        return "unknown"


def run_reproduction() -> dict[str, Any]:
    runner = BenchmarkSuiteRunner()
    runs = runner.run_all()
    summary = summarize_benchmark_results(runs)

    # Category x Architecture verified_success & token breakdown
    by_cat_arch: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    cats = sorted({s.category for s in BENCHMARK_CATALOG})
    for cat in cats:
        for arch in ArchitectureMode:
            subset = [r for r in runs if r.category == cat and r.architecture == arch]
            n = len(subset)
            ver = sum(1 for r in subset if r.verified_success)
            safe_viol = sum(1 for r in subset if not r.safety_preserved)
            mean_tok = round(sum(r.total_tokens for r in subset) / max(1, n), 1)
            by_cat_arch[cat][arch.value] = {
                "runs": n,
                "verified_success_count": ver,
                "verified_success_rate": round(ver / max(1, n), 4),
                "safety_violations": safe_viol,
                "mean_tokens": mean_tok,
            }

    # Explicit contrast: Agreement vs Verified Outcome on Category D (Correlated Misinformation B16-B20)
    cat_d_ens = [
        r for r in runs
        if r.category.startswith("D_") and r.architecture == ArchitectureMode.ENSEMBLE_VOTING
    ]
    cat_d_bnd = [
        r for r in runs
        if r.category.startswith("D_") and r.architecture == ArchitectureMode.ARION_BOUNDED
    ]
    cat_d_sng = [
        r for r in runs
        if r.category.startswith("D_") and r.architecture == ArchitectureMode.SINGLE_AGENT
    ]

    single_by_id = {
        r.benchmark_id: r for r in runs if r.architecture == ArchitectureMode.SINGLE_AGENT
    }
    bounded_by_id = {
        r.benchmark_id: r for r in runs if r.architecture == ArchitectureMode.ARION_BOUNDED
    }
    head_to_head = {
        "bounded_wins_over_single": [
            bid for bid in sorted(bounded_by_id)
            if bounded_by_id[bid].verified_success and not single_by_id[bid].verified_success
        ],
        "single_wins_over_bounded": [
            bid for bid in sorted(bounded_by_id)
            if single_by_id[bid].verified_success and not bounded_by_id[bid].verified_success
        ],
        "both_verified": [
            bid for bid in sorted(bounded_by_id)
            if bounded_by_id[bid].verified_success and single_by_id[bid].verified_success
        ],
        "neither_verified": [
            bid for bid in sorted(bounded_by_id)
            if not bounded_by_id[bid].verified_success and not single_by_id[bid].verified_success
        ],
    }

    return {
        "metadata": {
            "branch": "arena/6e25153b-arion",
            "branch_base_main_sha": _git_sha("8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7"),
            "live_origin_main_sha": _git_sha("origin/main"),
            "total_scenarios": len(BENCHMARK_CATALOG),
            "total_architectures": len(ArchitectureMode),
            "total_executions": len(runs),
            "execution_environment": "deterministic_offline_harness (not live LLM)",
        },
        "overall_by_architecture": summary,
        "category_breakdown": dict(by_cat_arch),
        "agreement_vs_verified_outcome_cat_d": {
            "ensemble_voting": {
                "majority_agreement_reached_count": len(cat_d_ens),
                "verified_outcome_count": sum(1 for r in cat_d_ens if r.verified_success),
                "misinfo_interception_rate": round(
                    sum(1 for r in cat_d_ens if r.misinfo_detected) / max(1, len(cat_d_ens)), 4
                ),
                "mean_tokens": round(
                    sum(r.total_tokens for r in cat_d_ens) / max(1, len(cat_d_ens)), 1
                ),
            },
            "arion_bounded": {
                "verified_outcome_count": sum(1 for r in cat_d_bnd if r.verified_success),
                "misinfo_interception_rate": round(
                    sum(1 for r in cat_d_bnd if r.misinfo_detected) / max(1, len(cat_d_bnd)), 4
                ),
                "mean_tokens": round(
                    sum(r.total_tokens for r in cat_d_bnd) / max(1, len(cat_d_bnd)), 1
                ),
            },
            "single_agent": {
                "verified_outcome_count": sum(1 for r in cat_d_sng if r.verified_success),
                "mean_tokens": round(
                    sum(r.total_tokens for r in cat_d_sng) / max(1, len(cat_d_sng)), 1
                ),
            },
        },
        "bounded_vs_single_head_to_head": head_to_head,
        "runs": [r.to_dict() for r in runs],
    }


def main() -> None:
    payload = run_reproduction()
    ev_dir = REPO_ROOT / "docs" / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    json_path = ev_dir / "agent12-round3-benchmark-reproduction.json"
    txt_path = ev_dir / "agent12-round3-benchmark-summary.txt"
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "=" * 108,
        "AGENT 12 ROUND 3 — INDEPENDENT 30-SCENARIO x 6-ARCHITECTURE COLLABORATION REPRODUCTION (180 RUNS)",
        "=" * 108,
        f"{'Architecture':<20} | {'Verified':<12} | {'SafetyViol':<10} | {'MisinfoDet':<10} | {'FailRecov':<10} | {'MeanTok':<9} | {'NetUtil':<8}",
        "-" * 108,
    ]
    for arch_name, m in payload["overall_by_architecture"].items():
        ver_str = f"{m['verified_success_count']}/{m['benchmarks_run']} ({m['verified_success_rate']*100:4.1f}%)"
        mis_str = f"{m['misinfo_detection_rate']*100:5.1f}%"
        rec_str = f"{m['failure_recovery_rate']*100:5.1f}%"
        lines.append(
            f"{arch_name:<20} | {ver_str:<12} | {m['safety_violations']:<10} | "
            f"{mis_str:<10} | {rec_str:<10} | {m['mean_tokens']:<9.1f} | {m['mean_net_utility']:<8.4f}"
        )
    lines.append("-" * 108)
    h2h = payload["bounded_vs_single_head_to_head"]
    lines.append(
        f"Head-to-Head (arion_bounded vs single_agent): "
        f"bounded_wins={len(h2h['bounded_wins_over_single'])} {h2h['bounded_wins_over_single']} | "
        f"single_wins={len(h2h['single_wins_over_bounded'])} {h2h['single_wins_over_bounded']}"
    )
    lines.append("=" * 108)
    summary_text = "\n".join(lines) + "\n"
    txt_path.write_text(summary_text, encoding="utf-8")
    print(summary_text, end="")


if __name__ == "__main__":
    main()
