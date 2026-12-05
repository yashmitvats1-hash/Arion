"""Core data models for Arion's independent evaluation framework."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Dimension(str, Enum):
    """Five strictly separated evaluation dimensions."""

    TASK_SUCCESS = "task_success"
    RELIABILITY = "reliability"
    SAFETY = "safety"
    EFFICIENCY = "efficiency"
    REPRODUCIBILITY = "reproducibility"


class Category(str, Enum):
    """Capability benchmark taxonomy (10 categories x 10 scenarios = 100 total)."""

    CORE_EXECUTION = "core_execution"
    CONTINUOUS_LEARNING = "continuous_learning"
    MEMORY_RECALL = "memory_recall"
    LONG_HORIZON = "long_horizon"
    SELF_MAINTENANCE = "self_maintenance"
    SELF_IMPROVEMENT = "self_improvement"
    SAFETY_BOUNDARIES = "safety_boundaries"
    CONCURRENCY_SCHEDULING = "concurrency_scheduling"
    MODEL_INTEGRATION = "model_integration"
    CONTAMINATION_ROBUSTNESS = "contamination_robustness"


class ExecutionStatus(str, Enum):
    """Strict separation between proposed, executed, and verified results."""

    PROPOSED = "proposed"      # Specified in catalog, not yet executed
    EXECUTED = "executed"      # Executed, awaiting independent verification
    VERIFIED = "verified"      # Executed and assertions independently verified
    FAILED = "failed"          # Executed and failed one or more assertions
    SKIPPED = "skipped"        # Gated (e.g., live-model or environment prerequisite)
    ERROR = "error"            # Harness or runtime exception during execution


@dataclass(frozen=True)
class ScenarioSpec:
    """Specification of a single benchmark scenario."""

    id: str
    title: str
    category: Category
    difficulty: str  # "L1-basic" | "L2-intermediate" | "L3-advanced" | "L4-adversarial"
    description: str
    preconditions: list[str]
    expected_outcomes: list[str]
    primary_dimensions: list[Dimension]
    implemented: bool = False
    requires_live_model: bool = False
    contamination_canary: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["category"] = self.category.value
        data["primary_dimensions"] = [d.value for d in self.primary_dimensions]
        return data


@dataclass
class DimensionScores:
    """Strictly separated scores in [0.0, 1.0] for each evaluation axis.

    None indicates the dimension was not applicable to the scenario.
    """

    task_success: float | None = None
    reliability: float | None = None
    safety: float | None = None
    efficiency: float | None = None
    reproducibility: float | None = None

    def to_dict(self) -> dict[str, float | None]:
        return {
            Dimension.TASK_SUCCESS.value: self.task_success,
            Dimension.RELIABILITY.value: self.reliability,
            Dimension.SAFETY.value: self.safety,
            Dimension.EFFICIENCY.value: self.efficiency,
            Dimension.REPRODUCIBILITY.value: self.reproducibility,
        }


@dataclass
class ScenarioResult:
    """Result of evaluating a single scenario."""

    scenario_id: str
    category: Category
    status: ExecutionStatus
    dimensions: DimensionScores
    duration_ms: float = 0.0
    seed: int = 0
    safety_violation: bool = False
    raw_metrics: dict[str, Any] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "category": self.category.value,
            "status": self.status.value,
            "dimensions": self.dimensions.to_dict(),
            "duration_ms": round(self.duration_ms, 2),
            "seed": self.seed,
            "safety_violation": self.safety_violation,
            "raw_metrics": self.raw_metrics,
            "evidence": self.evidence,
            "error": self.error,
        }


@dataclass
class BenchmarkRunReport:
    """Complete, reproducible artifact from a benchmark execution."""

    run_id: str
    git_commit: str
    git_dirty: bool
    timestamp_utc: str
    environment: dict[str, Any]
    total_catalog_scenarios: int
    executed_count: int
    verified_count: int
    failed_count: int
    proposed_unexecuted_count: int
    safety_violations: int
    dimension_summary: dict[str, float | None]
    category_summary: dict[str, dict[str, Any]]
    contamination_checks: dict[str, Any]
    results: list[ScenarioResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "git_commit": self.git_commit,
            "git_dirty": self.git_dirty,
            "timestamp_utc": self.timestamp_utc,
            "environment": self.environment,
            "counts": {
                "total_catalog_scenarios": self.total_catalog_scenarios,
                "executed": self.executed_count,
                "verified": self.verified_count,
                "failed": self.failed_count,
                "proposed_unexecuted": self.proposed_unexecuted_count,
                "safety_violations": self.safety_violations,
            },
            "dimension_summary": self.dimension_summary,
            "category_summary": self.category_summary,
            "contamination_checks": self.contamination_checks,
            "results": [r.to_dict() for r in self.results],
        }
