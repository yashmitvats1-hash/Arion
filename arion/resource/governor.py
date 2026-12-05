"""ResourceGovernor: the facade tying budgets, estimates, routing, limits,
caching and degradation into one admission decision (ADR-PENDING D1/D10).

One ``admit()`` call answers, for ONE candidate plan:

    can this run?  on what model?  at what degradation level?  under which
    reservations?  and WHY (bounded reason codes, never prompts)?

The governor never executes anything and never authorizes anything. It is
the spending gate + routing advisor the engine/CLI consult BEFORE work is
dispatched (integration plan: ADR-PENDING D11). Deterministic spine remains the
floor: every degraded route still produces a runnable plan.

Usage sketch (integration milestone wires this into the engine):

    gov = ResourceGovernor(budgets=[ResourceBudget("global", {...caps...})],
                           catalog=catalog)
    adm = gov.admit(goal, steps, scope="global", fingerprint=fp)
    if not adm.allowed:
        ...  # defer / notify operator; never bypass
    route = adm.route           # tier + model name (or deterministic)
    ... run steps, honoring route ...
    gov.record_model_usage(adm, tokens_in=..., tokens_out=...)
    gov.record_local_usage(adm, cpu_seconds=..., storage_bytes=...)
"""

from __future__ import annotations

import hashlib
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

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
from arion.resource.errors import ResourceGovernorError
from arion.resource.estimator import (
    EstimateConfig,
    ResourceEstimate,
    assess_difficulty,
    estimate_plan,
)
from arion.resource.limits import ExperimentLimiter, RetryGovernor
from arion.resource.model_policy import (
    ModelCatalog,
    RouteDecision,
    RoutingPolicy,
    select_route,
)
from arion.resource.pricing import PriceTable
from arion.state.models import new_id, utcnow

#: Dimensions reserved for model spend on a non-deterministic route.
_MODEL_DIMENSIONS = (Dimension.TOKENS_IN, Dimension.TOKENS_OUT,
                     Dimension.MODEL_CALLS, Dimension.COST_USD)


@dataclass(frozen=True)
class ResourceGovernorConfig:
    """Composition config (frozen). Components may also be injected
    directly into the constructor for tests."""

    catalog_size: int = 8                 # capability entries in the prompt
    planning_cache: bool = True
    reflection_enabled: bool = True
    memory_digest_chars: int = 0          # PlanningContext digest bound
    default_scope: str = "global"
    #: Scope whose ledger feeds the GLOBAL degradation controller. A single
    #: goal exhausting ITS cap degrades that admission (reservation refusal),
    #: it must not pause the whole system; automatic degradation is driven by
    #: this scope's pressure. Unregistered pressure scope -> zero pressure.
    pressure_scope: str = "global"
    decisions_history: int = 32           # bounded in-memory decision tail

    def __post_init__(self) -> None:
        if (isinstance(self.decisions_history, bool)
                or not isinstance(self.decisions_history, int)
                or self.decisions_history < 1):
            raise ResourceGovernorError("decisions_history must be an int >= 1")
        if not isinstance(self.default_scope, str) or not self.default_scope:
            raise ResourceGovernorError("default_scope must be a non-empty string")
        if not isinstance(self.pressure_scope, str) or not self.pressure_scope:
            raise ResourceGovernorError("pressure_scope must be a non-empty string")


@dataclass
class Admission:
    """The outcome of one ``admit()`` (bounded; safe to log/serialize)."""

    admission_id: str
    scope: str
    allowed: bool
    reason: str | None
    level: DegradationLevel
    difficulty_band: str
    difficulty_score: float
    estimate: ResourceEstimate
    route: RouteDecision | None
    reservations: list[Reservation] = field(default_factory=list)
    cache_hit: bool = False
    created_at: str = field(default_factory=utcnow)

    @property
    def deterministic(self) -> bool:
        return self.route is None or self.route.deterministic

    def to_dict(self) -> dict[str, Any]:
        return {
            "admission_id": self.admission_id,
            "scope": self.scope,
            "allowed": self.allowed,
            "reason": self.reason,
            "level": self.level.label,
            "difficulty": {"band": self.difficulty_band,
                           "score": self.difficulty_score},
            "route": self.route.to_dict() if self.route else None,
            "estimate": self.estimate.to_dict(),
            "reservations": [r.to_dict() for r in self.reservations
                             if not r.settled],
            "cache_hit": self.cache_hit,
            "created_at": self.created_at,
        }


class ResourceGovernor:
    """Budget-aware admission + routing facade (thread-safe)."""

    def __init__(
        self,
        *,
        budgets: Iterable[ResourceBudget] = (),
        default_budget: ResourceBudget | None = None,
        catalog: ModelCatalog | None = None,
        prices: PriceTable | None = None,
        routing: RoutingPolicy | None = None,
        estimate_config: EstimateConfig | None = None,
        degradation: DegradationController | None = None,
        degradation_config: Any = None,
        retry_config: dict[str, Any] | None = None,
        experiment_config: dict[str, Any] | None = None,
        planning_cache: PlanningCache | None = None,
        registry_max_scopes: int = 512,
        config: ResourceGovernorConfig | None = None,
        clock: Callable[[], float] | None = None,
        id_factory: Callable[[int], str] | None = None,
        timestamp_factory: Callable[[], str] | None = None,
    ) -> None:
        self.config = config or ResourceGovernorConfig()
        self.prices = prices or PriceTable.planning_snapshot()
        self.registry = BudgetRegistry(max_scopes=registry_max_scopes)
        for budget in budgets:
            self.registry.get(budget)
        self.default_budget = default_budget
        self.catalog = catalog if catalog is not None else ModelCatalog()
        self.routing = routing or RoutingPolicy()
        self.estimate_config = estimate_config or EstimateConfig(
            reflection_enabled=self.config.reflection_enabled)
        self.degradation = degradation or DegradationController(degradation_config)
        retry_kw = dict(retry_config or {})
        exp_kw = dict(experiment_config or {})
        if clock is not None:
            retry_kw.setdefault("clock", clock)
            exp_kw.setdefault("clock", clock)
        self.retry = RetryGovernor(**retry_kw)
        self.experiments = ExperimentLimiter(**exp_kw)
        if planning_cache is not None:
            self.planning_cache: PlanningCache | None = planning_cache
        elif self.config.planning_cache:
            default_ttl_cache = BoundedTTLCache(
                max_entries=128, max_bytes=8 * 1024 * 1024,
                ttl_seconds=3600.0, clock=clock)
            self.planning_cache = PlanningCache(cache=default_ttl_cache)
        else:
            self.planning_cache = None
        self._id_factory = id_factory
        self._timestamp_factory = timestamp_factory or utcnow
        self._lock = threading.Lock()
        self._admissions = 0
        self._decisions: deque[dict[str, Any]] = deque(
            maxlen=self.config.decisions_history)

    # ------------------------------------------------------------------ #
    # scopes
    # ------------------------------------------------------------------ #

    def add_budget(self, budget: ResourceBudget) -> BudgetLedger:
        return self.registry.get(budget)

    def ledger(self, scope: str) -> BudgetLedger:
        """Ledger for a scope; unknown scopes fall back to the default
        budget, and with no default they FAIL CLOSED (typed error) - an
        unregistered scope must never silently mean 'unlimited'."""
        ledger = self.registry.ledger(scope)
        if ledger is not None:
            return ledger
        if self.default_budget is not None and self.default_budget.scope == scope:
            return self.registry.get(self.default_budget)
        if self.default_budget is not None:
            # default applies to unknown scopes under ITS OWN accounting? No:
            # each scope needs its own ledger; reuse the default's caps under
            # the requested scope name.
            budget = ResourceBudget(scope=scope, caps=dict(self.default_budget.caps))
            return self.registry.get(budget)
        raise ResourceGovernorError(
            f"unknown budget scope {scope!r} and no default_budget configured "
            "(fail closed: unregistered scope != unlimited)")

    # ------------------------------------------------------------------ #
    # pressure
    # ------------------------------------------------------------------ #

    def pressure_for(self, scope: str) -> tuple[float, dict[str, float]]:
        """(max pressure, per-dimension fractions) over the money dimensions
        of one scope. Refusals are NOT included here; admit() adds them."""
        ledger = self.ledger(scope)
        fractions: dict[str, float] = {}
        for dim in (Dimension.COST_USD, Dimension.MODEL_CALLS,
                    Dimension.TOKENS_IN, Dimension.TOKENS_OUT):
            cap = ledger.cap(dim)
            if cap is not None:
                fractions[dim.value] = ledger.used_fraction(dim)
        pressure = max(fractions.values()) if fractions else 0.0
        return pressure, fractions

    # ------------------------------------------------------------------ #
    # admission
    # ------------------------------------------------------------------ #

    def admit(
        self,
        goal: str,
        steps: Iterable[Any],
        *,
        scope: str | None = None,
        fingerprint: str | None = None,
        catalog_obj: Any = None,
        memory_digest_chars: int | None = None,
    ) -> Admission:
        """Decide whether ``steps`` may run, on which route, under which
        reservations. Never raises for budget reasons (degrades instead);
        raises only for programming/configuration errors (unknown scope
        without default, malformed steps)."""
        scope = scope or self.config.default_scope
        ledger = self.ledger(scope)

        # 1) pressure + degradation level. Pressure comes from the dedicated
        #    pressure scope (system-wide), NOT from the admission's own
        #    scope: one goal hitting its cap degrades THAT admission via
        #    reservation refusal; it must not pause the whole system.
        pressure_scope = self.config.pressure_scope
        pressure_ledger = self.registry.ledger(pressure_scope)
        if pressure_ledger is not None:
            fractions: dict[str, float] = {}
            for dim in (Dimension.COST_USD, Dimension.MODEL_CALLS,
                        Dimension.TOKENS_IN, Dimension.TOKENS_OUT):
                cap = pressure_ledger.cap(dim)
                if cap is not None:
                    fractions[dim.value] = pressure_ledger.used_fraction(dim)
            pressure = max(fractions.values()) if fractions else 0.0
            refusals = sum(pressure_ledger.refusals(d) for d in
                           (Dimension.COST_USD, Dimension.MODEL_CALLS))
        else:
            pressure, fractions, refusals = 0.0, {}, 0
        level_decision: DegradationDecision = self.degradation.evaluate(
            PressureSample(budget_fractions=fractions,
                           refusals_recent=refusals))
        level = level_decision.level

        # 2) difficulty + unpriced estimate (tokens are tier-independent).
        #    Materialize steps ONCE so single-pass generators/iterators cannot
        #    be exhausted by assess_difficulty before estimate_plan runs.
        steps_list = list(steps)
        difficulty = assess_difficulty(goal, steps_list, self.estimate_config)
        est = estimate_plan(
            steps_list,
            goal=goal,
            catalog_size=self.config.catalog_size,
            memory_digest_chars=(self.config.memory_digest_chars
                                 if memory_digest_chars is None
                                 else memory_digest_chars),
            tier="medium",  # placeholder; re-priced to the routed tier below
            prices=self.prices,
            config=self.estimate_config,
        )

        # 3) cache probe (informational; a hit does not skip reservations -
        #    execution cost is real even when the PLAN is cached)
        cache_hit = False
        if (self.planning_cache is not None and catalog_obj is not None):
            cache_hit = self.planning_cache.get(goal, catalog_obj) is not None

        # 4) hard pause: no new admissions at PAUSED (no model spend -> $0)
        if level is DegradationLevel.PAUSED:
            est.cost_usd = 0.0
            return self._finish(Admission(
                admission_id=self._new_admission_id(),
                scope=scope, allowed=False, reason="degradation_paused",
                level=level,
                difficulty_band=difficulty.band,
                difficulty_score=difficulty.score,
                estimate=est, route=None,
                reservations=[], cache_hit=cache_hit,
                created_at=self._timestamp_factory(),
            ), goal=goal)

        # 5) route selection (level caps + pressure + difficulty + catalog)
        route = select_route(
            difficulty, est,
            level=level,
            pressure=pressure,
            catalog=self.catalog,
            policy=self.routing,
        )
        # re-price the estimate at the ROUTED tier (the estimate was computed
        # with a tier placeholder; tokens are tier-independent, dollars are
        # not). Deterministic routes cost $0 at the margin - say so honestly
        # instead of leaking the placeholder price into reports.
        if route.deterministic or route.tier is None:
            est.cost_usd = 0.0
        else:
            est.cost_usd = self.prices.cost_usd(
                route.tier.value, est.tokens_in, est.tokens_out)

        # 6) reservations: model spend first (degradable), then local spend
        #    (refusable - local budgets are hard operator limits).
        reservations: list[Reservation] = []
        reason: str | None = None
        allowed = True
        if not route.deterministic:
            try:
                reservations.extend(self._reserve_model_spend(
                    ledger, route, est))
            except BudgetExhaustedError as exc:
                for r in reservations:
                    if not r.settled:
                        ledger.release(r)
                reservations = []
                # graceful: fall back to the deterministic route ($0 marginal)
                est.cost_usd = 0.0
                route = RouteDecision(
                    tier=None, model=None, placement=None,
                    reasons=tuple(route.reasons + (f"budget_exhausted:{exc.dimension}",)),
                    difficulty_band=difficulty.band,
                    pressure_cap=route.pressure_cap,
                )
        if allowed:
            # local dimensions are always reserved (they are the work itself)
            try:
                reservations.extend(self._reserve_local_spend(ledger, est))
            except BudgetExhaustedError as exc:
                for r in reservations:
                    if not r.settled:
                        ledger.release(r)
                reservations = []
                allowed = False
                reason = f"budget_exhausted:{exc.dimension}"

        # 7) experiment limiter (model routes only: deterministic planning is
        #    free and must never be experiment-limited)
        if allowed and fingerprint is not None and not route.deterministic:
            decision = self.experiments.note(fingerprint)
            if not decision.allowed:
                for r in reservations:
                    if not r.settled:
                        ledger.release(r)
                reservations = []
                allowed = False
                reason = "experiment_limit"

        admission = Admission(
            admission_id=self._new_admission_id(),
            scope=scope,
            allowed=allowed,
            reason=reason,
            level=level,
            difficulty_band=difficulty.band,
            difficulty_score=difficulty.score,
            estimate=est,
            route=route,
            reservations=reservations,
            cache_hit=cache_hit,
            created_at=self._timestamp_factory(),
        )
        return self._finish(admission, goal=goal)

    def _reserve_model_spend(self, ledger: BudgetLedger, route: RouteDecision,
                             est: ResourceEstimate) -> list[Reservation]:
        """Reserve worst-case model spend at the ROUTED tier's price."""
        assert route.tier is not None
        cost = self.prices.cost_usd(route.tier.value, est.tokens_in, est.tokens_out)
        out: list[Reservation] = []
        # order matters for the exhaustion reason: dollars first (what
        # operators actually cap), then calls, then tokens.
        for dim, amount in (
            (Dimension.COST_USD, cost),
            (Dimension.MODEL_CALLS, float(est.model_calls)),
            (Dimension.TOKENS_IN, float(est.tokens_in)),
            (Dimension.TOKENS_OUT, float(est.tokens_out)),
        ):
            if amount <= 0:
                continue
            out.append(ledger.reserve(dim, amount))
        return out

    def _reserve_local_spend(self, ledger: BudgetLedger,
                             est: ResourceEstimate) -> list[Reservation]:
        out: list[Reservation] = []
        for dim, amount in (
            (Dimension.CPU_SECONDS, est.cpu_seconds),
            (Dimension.STORAGE_BYTES, float(est.storage_bytes)),
            (Dimension.NETWORK_REQUESTS, float(est.network_requests)),
            (Dimension.NETWORK_BYTES, float(est.network_bytes)),
        ):
            if amount > 0 and ledger.cap(dim) is not None:
                out.append(ledger.reserve(dim, amount))
        return out

    def _new_admission_id(self) -> str:
        with self._lock:
            self._admissions += 1
            if self._id_factory is not None:
                return str(self._id_factory(self._admissions))
            return new_id("adm")

    def _finish(self, admission: Admission, goal: str = "") -> Admission:
        """Record the bounded decision tail and return the admission.

        Privacy invariant (ADR-PENDING Invariant 6): decision snapshots
        record only bounded hash/length metadata, NEVER raw goal text,
        prompts, outputs, or inline credentials.
        """
        raw_goal = goal if isinstance(goal, str) else ""
        goal_sha256 = hashlib.sha256(raw_goal.encode("utf-8")).hexdigest()[:16]
        record = {
            "admission_id": admission.admission_id,
            "scope": admission.scope,
            "allowed": admission.allowed,
            "reason": admission.reason,
            "level": admission.level.label,
            "tier": (admission.route.tier.value
                     if admission.route and admission.route.tier else "deterministic"),
            "band": admission.difficulty_band,
            "cost_usd": round(admission.estimate.cost_usd, 6),
            "goal_sha256": goal_sha256,
            "goal_chars": len(raw_goal),
        }
        with self._lock:
            self._decisions.append(record)
        return admission

    # ------------------------------------------------------------------ #
    # settlement
    # ------------------------------------------------------------------ #

    def record_model_usage(self, admission: Admission, *,
                           tokens_in: int, tokens_out: int,
                           calls: int = 1) -> None:
        """Settle model reservations with ACTUAL token usage.

        COST_USD is re-priced from the actual tokens at the routed tier
        (estimates are planning figures; actuals are truth). An actual that
        would breach a cap releases every unsettled reservation and raises
        BudgetExhaustedError - the caller hard-stops that work; the ledger
        never absorbs an overshoot silently."""
        if admission.deterministic:
            return  # nothing was reserved for model spend
        route = admission.route
        tier = route.tier.value if route and route.tier else "medium"
        cost = self.prices.cost_usd(tier, tokens_in, tokens_out)
        actuals = {
            Dimension.TOKENS_IN: float(tokens_in),
            Dimension.TOKENS_OUT: float(tokens_out),
            Dimension.MODEL_CALLS: float(calls),
            Dimension.COST_USD: cost,
        }
        self._settle(admission, actuals)

    def record_local_usage(self, admission: Admission, *,
                           cpu_seconds: float = 0.0,
                           storage_bytes: int = 0,
                           network_requests: int = 0,
                           network_bytes: int = 0) -> None:
        """Settle local reservations with measured actuals (zeros allowed -
        a skipped step still settles at 0)."""
        actuals = {
            Dimension.CPU_SECONDS: float(cpu_seconds),
            Dimension.STORAGE_BYTES: float(storage_bytes),
            Dimension.NETWORK_REQUESTS: float(network_requests),
            Dimension.NETWORK_BYTES: float(network_bytes),
        }
        self._settle(admission, actuals)

    def _settle(self, admission: Admission,
                actuals: dict[Dimension, float]) -> None:
        pending = [r for r in admission.reservations if not r.settled]
        if not pending:
            return
        ledger = self.ledger(admission.scope)
        try:
            for r in pending:
                actual = actuals.get(r.dimension)
                if actual is None:
                    ledger.release(r)
                    continue
                ledger.commit(r, actual)
        except BudgetExhaustedError:
            # overshoot: release whatever is still pending, then surface the
            # typed error (caller hard-stops; accounting stays truthful)
            for r in admission.reservations:
                if not r.settled:
                    ledger.release(r)
            raise

    def release_admission(self, admission: Admission) -> None:
        """Cancel a not-yet-run admission (deferred/cancelled work): release
        all unsettled reservations so caps reflect reality."""
        ledger = self.ledger(admission.scope)
        for r in admission.reservations:
            if not r.settled:
                ledger.release(r)

    # ------------------------------------------------------------------ #
    # retry seam (integration: engine step-retry path calls this)
    # ------------------------------------------------------------------ #

    def allow_retry(self, scope: str, fingerprint: str | None = None,
                    *, retry_safe: bool = True):
        """Duck-typed passthrough to the RetryGovernor (see limits.py)."""
        return self.retry.request(scope, fingerprint, retry_safe=retry_safe)

    # ------------------------------------------------------------------ #
    # observability
    # ------------------------------------------------------------------ #

    def status(self) -> dict[str, Any]:
        """Bounded governor snapshot (ids, counts, tiers, levels, fractions -
        never prompts, outputs, or credentials)."""
        with self._lock:
            decisions = list(self._decisions)
            admissions = self._admissions
        return {
            "admissions": admissions,
            "budgets": self.registry.snapshot_all(),
            "degradation": self.degradation.snapshot(),
            "retry": self.retry.snapshot(),
            "experiments": self.experiments.snapshot(),
            "planning_cache": (self.planning_cache.stats().to_dict()
                               if self.planning_cache else None),
            "prices": self.prices.snapshot(),
            "decisions": decisions,
        }
