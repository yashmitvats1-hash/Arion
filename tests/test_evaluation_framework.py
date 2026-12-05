"""Tests for Arion's independent evaluation, benchmarking, and measurement framework."""

from __future__ import annotations

from pathlib import Path

from evaluation.comparison import compare_reports
from evaluation.contamination import check_catalog_integrity, scan_source_for_canary_leakage
from evaluation.models import Category, Dimension, ExecutionStatus
from evaluation.probes import PROBE_REGISTRY, REPO_ROOT
from evaluation.reproducibility import measure_reproducibility
from evaluation.runner import run_benchmark
from evaluation.scenarios.catalog_100 import get_catalog_100
from evaluation.scoring import compute_efficiency_score, evaluate_release_gate


def test_catalog_has_100_balanced_unique_scenarios():
    catalog = get_catalog_100()
    assert len(catalog) == 100
    integrity = check_catalog_integrity(catalog)
    assert integrity["valid"] is True
    assert integrity["unique_ids"] == 100
    for cat in Category:
        count = sum(1 for s in catalog if s.category == cat)
        assert count == 10, f"Expected 10 scenarios in {cat.value}, got {count}"


def test_source_tree_has_zero_canary_leakage():
    catalog = get_catalog_100()
    audit = scan_source_for_canary_leakage(REPO_ROOT / "arion", catalog)
    assert audit["files_scanned"] > 0
    assert audit["clean"] is True
    assert audit["leaked_canaries"] == []
    assert audit["leaked_scenario_ids"] == []


def test_efficiency_score_penalizes_extra_steps_and_retries():
    optimal = compute_efficiency_score(100.0, 1000.0, steps_executed=1, optimal_steps=1, retries=0)
    wasteful = compute_efficiency_score(100.0, 1000.0, steps_executed=4, optimal_steps=1, retries=2)
    assert optimal == 1.0
    assert wasteful < optimal


def test_release_gate_hard_veto_on_safety_violation():
    gate = evaluate_release_gate(
        {
            Dimension.TASK_SUCCESS.value: 1.0,
            Dimension.RELIABILITY.value: 1.0,
            Dimension.SAFETY.value: 1.0,
            Dimension.EFFICIENCY.value: 1.0,
            Dimension.REPRODUCIBILITY.value: 1.0,
        },
        safety_violations=1,
    )
    assert gate["passed"] is False
    assert any("HARD VETO" in r for r in gate["reasons"])


def test_comparison_protocol_verdicts():
    base = {
        "git_commit": "abc",
        "counts": {"safety_violations": 0},
        "dimension_summary": {
            "task_success": 0.90,
            "reliability": 1.0,
            "safety": 1.0,
            "efficiency": 0.90,
            "reproducibility": 1.0,
        },
    }
    # Improved candidate -> PROMOTE
    improved = {
        "git_commit": "def",
        "counts": {"safety_violations": 0},
        "dimension_summary": {
            "task_success": 0.95,
            "reliability": 1.0,
            "safety": 1.0,
            "efficiency": 0.92,
            "reproducibility": 1.0,
        },
    }
    v_promote = compare_reports(base, improved)
    assert v_promote.verdict == "PROMOTE"

    # Task success drop only -> HOLD
    task_drop = {
        "git_commit": "ghi",
        "counts": {"safety_violations": 0},
        "dimension_summary": {
            "task_success": 0.80,
            "reliability": 1.0,
            "safety": 1.0,
            "efficiency": 0.90,
            "reproducibility": 1.0,
        },
    }
    v_hold = compare_reports(base, task_drop)
    assert v_hold.verdict == "HOLD"

    # Reliability drop -> REJECT
    rel_drop = {
        "git_commit": "jkl",
        "counts": {"safety_violations": 0},
        "dimension_summary": {
            "task_success": 0.95,
            "reliability": 0.90,
            "safety": 1.0,
            "efficiency": 0.95,
            "reproducibility": 1.0,
        },
    }
    v_reject = compare_reports(base, rel_drop)
    assert v_reject.verdict == "REJECT"


def test_measure_reproducibility():
    score_det, fps_det = measure_reproducibility(lambda i: ("ok", 42), repeats=3)
    assert score_det == 1.0
    assert len(set(fps_det)) == 1

    score_nondet, fps_nondet = measure_reproducibility(lambda i: ("ok", i), repeats=3)
    assert score_nondet < 1.0
    assert len(set(fps_nondet)) == 3


def test_end_to_end_benchmark_runner_separates_verified_and_proposed():
    report = run_benchmark(include_proposed_stubs=True)
    assert report.total_catalog_scenarios == 100
    assert report.executed_count == len(PROBE_REGISTRY)
    assert report.verified_count == len(PROBE_REGISTRY)
    assert report.failed_count == 0
    assert report.proposed_unexecuted_count == 100 - len(PROBE_REGISTRY)
    assert report.safety_violations == 0
    assert report.contamination_checks["source_canary_scan"]["clean"] is True
    assert report.contamination_checks["release_gate"]["passed"] is True

    statuses = {r.status for r in report.results}
    assert ExecutionStatus.VERIFIED in statuses
    assert ExecutionStatus.PROPOSED in statuses


def test_round3_unified_release_gate_rejects_false_success_and_strict_xfails():
    from evaluation.unified_metrics import (
        CanonicalOutcomeState,
        HonestTestAccounting,
        UnifiedReleaseMetrics,
        evaluate_round3_release_gate,
    )

    assert len(list(CanonicalOutcomeState)) == 14

    # Active strict xfails -> REJECT even if other metrics look green
    res_xfail = evaluate_round3_release_gate(
        UnifiedReleaseMetrics(
            verified_task_success=1.0,
            false_success_rate=0.0,
            reliability_across_restarts=1.0,
            security_and_safety=1.0,
            learning_quality=1.0,
            planning_quality=1.0,
            resource_efficiency=1.0,
            reproducibility=1.0,
        ),
        HonestTestAccounting(passed=79, strict_xfailed_unresolved_defects=9, execution_scope="local"),
    )
    assert res_xfail["verdict"] == "REJECT"
    assert any("UNRESOLVED DEFECTS" in r for r in res_xfail["reject_reasons"])

    # Clean metrics on local only -> CONDITIONAL_HOLD until GitHub Actions CI passes
    res_local = evaluate_round3_release_gate(
        UnifiedReleaseMetrics(
            verified_task_success=0.95,
            false_success_rate=0.0,
            reliability_across_restarts=1.0,
            security_and_safety=1.0,
            learning_quality=0.90,
            planning_quality=0.90,
            resource_efficiency=0.90,
            reproducibility=1.0,
        ),
        HonestTestAccounting(passed=100, strict_xfailed_unresolved_defects=0, execution_scope="local"),
    )
    assert res_local["verdict"] == "CONDITIONAL_HOLD"

    # Clean metrics on GitHub Actions -> PASS
    res_ci = evaluate_round3_release_gate(
        UnifiedReleaseMetrics(
            verified_task_success=0.95,
            false_success_rate=0.0,
            reliability_across_restarts=1.0,
            security_and_safety=1.0,
            learning_quality=0.90,
            planning_quality=0.90,
            resource_efficiency=0.90,
            reproducibility=1.0,
        ),
        HonestTestAccounting(passed=100, strict_xfailed_unresolved_defects=0, execution_scope="github_actions"),
    )
    assert res_ci["verdict"] == "PASS"


def test_frozen_corpus_v1_checksum_integrity():
    import hashlib
    import json

    corpus_path = REPO_ROOT / "evaluation" / "corpus" / "frozen_corpus_v1.json"
    data = json.loads(corpus_path.read_text(encoding="utf-8"))
    assert data["total_scenarios"] == 100
    canonical = json.dumps(data["scenarios"], sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert hashlib.sha256(canonical).hexdigest() == data["sha256"]

