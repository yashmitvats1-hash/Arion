"""Resource Governor: budgeting, estimation, model routing and graceful
degradation for continuous, resource-aware operation (ADR-PENDING, Agent-11).

Design contract (mirrors ADR-024/026 authority rules):

- The governor is COORDINATION + BUDGETING, never authorization. It can
  refuse to SPEND (budget exhaustion, retry limits, degradation) and it can
  choose WHICH model does cognitive work, but it can never grant, deny or
  bypass a permission, an approval, or a mutation lock. Every admitted step
  still passes the engine's live authorization exactly as before.
- Pure logic, standard library only, no network, no credentials, no
  subprocesses. Prices are a STATIC, operator-overridable planning snapshot;
  the governor never buys, provisions or acquires anything.
- Deterministic test seams everywhere: injected clocks, injectable pricing,
  bounded metadata only (ids, counts, tiers, reasons - never prompts, model
  outputs, file contents, or secrets).
- Fail closed: unknown dimensions, malformed amounts, and unregistered
  capabilities are typed errors, never silent zero-cost defaults.
"""

from arion.resource.budget import (
    BudgetExhaustedError,
    BudgetLedger,
    BudgetRegistry,
    Dimension,
    Reservation,
    ResourceBudget,
)
from arion.resource.cache import BoundedTTLCache, PlanningCache
from arion.resource.degradation import (
    DegradationController,
    DegradationDecision,
    DegradationLevel,
    PressureSample,
)
from arion.resource.estimator import (
    EstimateConfig,
    ResourceEstimate,
    StepCostProfile,
    assess_difficulty,
    estimate_from_history,
    estimate_plan,
)
from arion.resource.governor import Admission, ResourceGovernor, ResourceGovernorConfig
from arion.resource.limits import ExperimentLimiter, RetryDecision, RetryGovernor
from arion.resource.model_policy import (
    ModelCatalog,
    ModelProfile,
    ModelTier,
    RouteDecision,
    RoutingPolicy,
    select_route,
)
from arion.resource.pricing import ModelPrice, PriceTable
from arion.resource.scheduling import (
    SchedCandidate,
    SchedulingPolicy,
    monetize,
    priority,
    rank,
    rank_with_budget,
)

__all__ = [
    "Admission",
    "BoundedTTLCache",
    "BudgetExhaustedError",
    "BudgetLedger",
    "BudgetRegistry",
    "DegradationController",
    "DegradationDecision",
    "DegradationLevel",
    "Dimension",
    "EstimateConfig",
    "ExperimentLimiter",
    "ModelCatalog",
    "ModelPrice",
    "ModelProfile",
    "ModelTier",
    "PriceTable",
    "PressureSample",
    "PlanningCache",
    "Reservation",
    "ResourceBudget",
    "ResourceEstimate",
    "ResourceGovernor",
    "ResourceGovernorConfig",
    "RetryDecision",
    "RetryGovernor",
    "RouteDecision",
    "RoutingPolicy",
    "SchedCandidate",
    "SchedulingPolicy",
    "StepCostProfile",
    "assess_difficulty",
    "estimate_from_history",
    "estimate_plan",
    "monetize",
    "priority",
    "rank",
    "rank_with_budget",
    "select_route",
]
