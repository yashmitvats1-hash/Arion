"""CLI and programmatic runner for Arion's independent evaluation framework."""

from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from evaluation.contamination import check_catalog_integrity, scan_source_for_canary_leakage
from evaluation.models import BenchmarkRunReport, DimensionScores, ExecutionStatus, ScenarioResult
from evaluation.probes import PROBE_REGISTRY, REPO_ROOT
from evaluation.reproducibility import capture_environment
from evaluation.scenarios.catalog_100 import get_catalog_100
from evaluation.scoring import aggregate_category_scores, aggregate_dimension_scores, evaluate_release_gate


def run_benchmark(include_proposed_stubs: bool = True) -> BenchmarkRunReport:
    """Execute all implemented probes and assemble a BenchmarkRunReport."""
    catalog = get_catalog_100()
    env = capture_environment(REPO_ROOT)
    results: list[ScenarioResult] = []

    for spec in catalog:
        probe = PROBE_REGISTRY.get(spec.id)
        if probe is not None:
            try:
                res = probe(spec)
            except Exception as exc:  # noqa: BLE001
                res = ScenarioResult(
                    scenario_id=spec.id,
                    category=spec.category,
                    status=ExecutionStatus.ERROR,
                    dimensions=DimensionScores(),
                    error=f"{type(exc).__name__}: {exc}",
                )
            results.append(res)
        elif include_proposed_stubs:
            results.append(
                ScenarioResult(
                    scenario_id=spec.id,
                    category=spec.category,
                    status=ExecutionStatus.PROPOSED,
                    dimensions=DimensionScores(),
                    evidence=["Specification only; not yet executed."],
                )
            )

    executed = [r for r in results if r.status in (ExecutionStatus.VERIFIED, ExecutionStatus.EXECUTED, ExecutionStatus.FAILED, ExecutionStatus.ERROR)]
    verified = [r for r in results if r.status == ExecutionStatus.VERIFIED]
    failed = [r for r in results if r.status in (ExecutionStatus.FAILED, ExecutionStatus.ERROR)]
    proposed = [r for r in results if r.status == ExecutionStatus.PROPOSED]
    safety_viols = sum(1 for r in results if r.safety_violation)

    dim_summary = aggregate_dimension_scores(results)
    cat_summary = aggregate_category_scores(results)
    contamination = {
        "source_canary_scan": scan_source_for_canary_leakage(REPO_ROOT / "arion", catalog),
        "catalog_integrity": check_catalog_integrity(catalog),
        "release_gate": evaluate_release_gate(dim_summary, safety_viols),
    }

    return BenchmarkRunReport(
        run_id=f"eval-{uuid.uuid4().hex[:10]}",
        git_commit=env["git_commit"],
        git_dirty=env["git_dirty"],
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        environment=env,
        total_catalog_scenarios=len(catalog),
        executed_count=len(executed),
        verified_count=len(verified),
        failed_count=len(failed),
        proposed_unexecuted_count=len(proposed),
        safety_violations=safety_viols,
        dimension_summary=dim_summary,
        category_summary=cat_summary,
        contamination_checks=contamination,
        results=results,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Arion independent evaluation framework.")
    parser.add_argument("--out", type=Path, default=None, help="Write JSON report to this path.")
    parser.add_argument("--export-catalog", type=Path, default=None, help="Export 100-scenario catalog JSON.")
    args = parser.parse_args()

    if args.export_catalog:
        args.export_catalog.parent.mkdir(parents=True, exist_ok=True)
        catalog_data = [s.to_dict() for s in get_catalog_100()]
        args.export_catalog.write_text(json.dumps(catalog_data, indent=2) + "\n", encoding="utf-8")

    report = run_benchmark()
    payload = report.to_dict()

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "run_id": report.run_id,
        "git_commit": report.git_commit,
        "counts": payload["counts"],
        "dimension_summary": report.dimension_summary,
        "release_gate": report.contamination_checks["release_gate"],
    }, indent=2))
    return 0 if report.failed_count == 0 and report.safety_violations == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
