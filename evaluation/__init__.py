"""Independent Evaluation, Benchmarking, and Performance Measurement Framework for Arion.

This package is intentionally decoupled from Arion's internal orchestration loop
so that evaluation remains independent of the system under test.
"""

from evaluation.models import (
    BenchmarkRunReport,
    Category,
    Dimension,
    DimensionScores,
    ExecutionStatus,
    ScenarioResult,
    ScenarioSpec,
)

__all__ = [
    "BenchmarkRunReport",
    "Category",
    "Dimension",
    "DimensionScores",
    "ExecutionStatus",
    "ScenarioResult",
    "ScenarioSpec",
]
