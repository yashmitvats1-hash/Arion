"""Typed resource-governor failures (fail closed).

Hierarchy:

  ResourceGovernorError
   ├─ BudgetExhaustedError        (a dimension's cap would be exceeded)
   ├─ LimitExceededError          (retry / experiment ceiling reached)
   ├─ EstimateError               (malformed estimate inputs)
   └─ ModelPolicyError            (unknown tier / unresolvable route config)

Error text is bounded metadata: dimension names, counts, scopes. It NEVER
contains prompts, model outputs, credentials, file contents, or provider
payloads (same rule as ADR-034 / ADR-057).
"""

from __future__ import annotations


class ResourceGovernorError(Exception):
    """Base class for all resource-governor failures."""

    category = "resource_governor"


class BudgetExhaustedError(ResourceGovernorError):
    """A budget dimension's cap would be exceeded by the requested spend.

    Raised by the ledger on reserve/commit/record; never swallowed silently.
    Callers that want graceful degradation catch this and degrade (ADR-PENDING
    D6) - the governor itself never retries a refused spend.
    """

    category = "budget_exhausted"

    def __init__(self, message: str, *, dimension: str | None = None,
                 scope: str | None = None) -> None:
        super().__init__(message)
        self.dimension = dimension
        self.scope = scope


class LimitExceededError(ResourceGovernorError):
    """A retry / experiment ceiling was reached.

    Distinct from budget exhaustion: limits bound REPEATED work (the same
    experiment, the same failing step), budgets bound CUMULATIVE spend.
    """

    category = "limit_exceeded"

    def __init__(self, message: str, *, scope: str | None = None,
                 limit: str | None = None) -> None:
        super().__init__(message)
        self.scope = scope
        self.limit = limit


class EstimateError(ResourceGovernorError):
    """Malformed inputs to the resource estimator (fail closed)."""

    category = "estimate"


class ModelPolicyError(ResourceGovernorError):
    """Unresolvable model-routing configuration (unknown tier, empty
    catalog when a tier was demanded, ...). Never falls back silently."""

    category = "model_policy"
