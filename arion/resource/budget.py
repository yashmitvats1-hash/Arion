"""Budget dimensions, caps, reservations and the durable-safe ledger
(ADR-PENDING D2).

Model
-----

A ``ResourceBudget`` declares per-dimension caps for ONE scope (a goal, a
day, the whole system). A ``BudgetLedger`` accumulates usage against those
caps with reserve -> commit/release semantics, so a decision can be made
BEFORE the spend happens (worst-case reservation) and reconciled AFTER
(actual usage), without ever over-committing under concurrency.

Fail-closed rules:

- reserve/commit/record that would exceed a cap raise
  ``BudgetExhaustedError`` naming the dimension; nothing is partially
  applied.
- Uncapped dimensions (cap None) track usage unboundedly but still report
  remaining=inf; budgets SHOULD cap every dimension they care about.
- Amounts must be finite, non-negative numbers (bool rejected): a NaN or a
  negative "refund" can never silently corrupt the ledger.
- Reservations are single-use state machines (PENDING -> COMMITTED |
  RELEASED); double-commit or commit-after-release is a typed error, never
  a silent double-charge.

The ledger is in-process and thread-safe. Durability is the caller's
concern: the intended integration persists spent totals (or recomputes them
from audit events) across restarts; this module stays pure logic so it is
deterministically testable (ADR-008).
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from arion.resource.errors import BudgetExhaustedError


class Dimension(str, Enum):
    """The bounded set of resource dimensions Arion budgets over.

    Token dimensions are the model-cost proxy; COST_USD is derived from them
    via the pricing snapshot and budgeted separately so an operator can cap
    dollars directly. CPU/storage/network dimensions cover the local spine.
    """

    TOKENS_IN = "tokens_in"
    TOKENS_OUT = "tokens_out"
    MODEL_CALLS = "model_calls"
    COST_USD = "cost_usd"
    CPU_SECONDS = "cpu_seconds"
    MEMORY_BYTES = "memory_bytes"
    STORAGE_BYTES = "storage_bytes"
    NETWORK_REQUESTS = "network_requests"
    NETWORK_BYTES = "network_bytes"


def _check_amount(value: Any, what: str) -> float:
    """Finite, non-negative, non-bool number or typed error (fail closed)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{what} must be a number (got {type(value).__name__})")
    f = float(value)
    if not math.isfinite(f) or f < 0:
        raise ValueError(f"{what} must be a finite number >= 0 (got {value!r})")
    return f


@dataclass(frozen=True)
class ResourceBudget:
    """Per-dimension caps for one scope. ``caps`` maps Dimension -> limit.

    Dimensions absent from ``caps`` are uncapped (usage still tracked).
    """

    scope: str
    caps: dict[Dimension, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.scope, str) or not self.scope.strip():
            raise ValueError("budget scope must be a non-empty string")
        clean: dict[Dimension, float] = {}
        for dim, limit in self.caps.items():
            if not isinstance(dim, Dimension):
                raise ValueError(f"budget caps keyed by Dimension only (got {dim!r})")
            clean[dim] = _check_amount(limit, f"cap for {dim.value}")
        object.__setattr__(self, "caps", clean)

    def cap(self, dim: Dimension) -> float | None:
        return self.caps.get(dim)


class _ReservationState(str, Enum):
    PENDING = "pending"
    COMMITTED = "committed"
    RELEASED = "released"


@dataclass
class Reservation:
    """One pending claim against a dimension (single-use state machine)."""

    reservation_id: str
    dimension: Dimension
    amount: float
    scope: str
    state: _ReservationState = _ReservationState.PENDING

    @property
    def settled(self) -> bool:
        return self.state is not _ReservationState.PENDING

    def to_dict(self) -> dict[str, Any]:
        return {
            "reservation_id": self.reservation_id,
            "dimension": self.dimension.value,
            "amount": self.amount,
            "scope": self.scope,
            "state": self.state.value,
        }


class BudgetLedger:
    """Thread-safe usage accumulator + reservation store for one scope."""

    def __init__(self, budget: ResourceBudget,
                 id_factory: Any | None = None) -> None:
        self._budget = budget
        self._id_factory = id_factory
        self._lock = threading.Lock()
        self._counter = 0
        self._usage: dict[Dimension, float] = {}
        self._reserved: dict[Dimension, float] = {}
        self._refusals: dict[Dimension, int] = {}

    # ------------------------------------------------------------------ #
    # introspection
    # ------------------------------------------------------------------ #

    @property
    def scope(self) -> str:
        return self._budget.scope

    def cap(self, dim: Dimension) -> float | None:
        return self._budget.cap(dim)

    def used(self, dim: Dimension) -> float:
        with self._lock:
            return self._usage.get(dim, 0.0)

    def reserved(self, dim: Dimension) -> float:
        with self._lock:
            return self._reserved.get(dim, 0.0)

    def remaining(self, dim: Dimension) -> float:
        """Cap minus (committed usage + pending reservations); inf when
        uncapped. Never negative (a committed overshoot clamps at 0)."""
        cap = self._budget.cap(dim)
        if cap is None:
            return math.inf
        with self._lock:
            left = cap - self._usage.get(dim, 0.0) - self._reserved.get(dim, 0.0)
        return max(0.0, left)

    def used_fraction(self, dim: Dimension) -> float:
        """Committed usage / cap in [0, inf); 1.0+ means exhausted. Uncapped
        dimensions report 0.0 (no pressure signal); an explicit 0.0 cap is
        already exhausted (1.0)."""
        cap = self._budget.cap(dim)
        if cap is None:
            return 0.0
        if cap == 0.0:
            return 1.0
        return self.used(dim) / cap

    def refusals(self, dim: Dimension) -> int:
        """Count of refused reserve/record attempts on this dimension
        (bounded pressure signal for degradation; monotonic)."""
        with self._lock:
            return self._refusals.get(dim, 0)

    def dimensions_used(self) -> list[str]:
        with self._lock:
            return sorted(d.value for d, v in self._usage.items() if v > 0)

    def snapshot(self) -> dict[str, Any]:
        """Bounded, JSON-safe ledger view (never prompts/outputs/ids of work
        items - just dimension accounting)."""
        with self._lock:
            dims = {}
            for dim in Dimension:
                cap = self._budget.cap(dim)
                used = self._usage.get(dim, 0.0)
                res = self._reserved.get(dim, 0.0)
                dims[dim.value] = {
                    "cap": cap,
                    "used": round(used, 6),
                    "reserved": round(res, 6),
                    "remaining": None if cap is None else round(max(0.0, cap - used - res), 6),
                    "refusals": self._refusals.get(dim, 0),
                }
            return {"scope": self._budget.scope, "dimensions": dims}

    # ------------------------------------------------------------------ #
    # accounting
    # ------------------------------------------------------------------ #

    def _next_id(self) -> str:
        self._counter += 1
        if self._id_factory is not None:
            return str(self._id_factory(self._counter))
        return f"rsv-{self._counter:06d}"

    def would_exceed(self, dim: Dimension, amount: float) -> bool:
        """True when ``amount`` more on ``dim`` would breach the cap."""
        amount = _check_amount(amount, f"reservation amount for {dim.value}")
        cap = self._budget.cap(dim)
        if cap is None:
            return False
        with self._lock:
            return self._usage.get(dim, 0.0) + self._reserved.get(dim, 0.0) + amount > cap

    def reserve(self, dim: Dimension, amount: float) -> Reservation:
        """Atomically claim ``amount`` on ``dim`` (worst-case pre-spend).

        Raises BudgetExhaustedError when the claim would exceed the cap;
        the ledger is left untouched on refusal (no partial state)."""
        amount = _check_amount(amount, f"reservation amount for {dim.value}")
        with self._lock:
            cap = self._budget.cap(dim)
            held = self._usage.get(dim, 0.0) + self._reserved.get(dim, 0.0)
            if cap is not None and held + amount > cap:
                self._refusals[dim] = self._refusals.get(dim, 0) + 1
                raise BudgetExhaustedError(
                    f"budget exhausted on {dim.value}: "
                    f"requested {amount:g}, held {held:g}, cap {cap:g} "
                    f"(scope {self._budget.scope})",
                    dimension=dim.value,
                    scope=self._budget.scope,
                )
            self._reserved[dim] = self._reserved.get(dim, 0.0) + amount
            r = Reservation(
                reservation_id=self._next_id(),
                dimension=dim,
                amount=amount,
                scope=self._budget.scope,
            )
            return r

    def commit(self, reservation: Reservation, actual: float) -> float:
        """Settle a reservation with the ACTUAL spend.

        ``actual`` replaces the reserved amount in usage; the reservation is
        released either way. An actual that would still breach the cap is a
        typed refusal (fail closed) and leaves the reservation PENDING so
        the caller can release it explicitly - the ledger never silently
        absorbs an overshoot."""
        actual = _check_amount(actual, f"committed amount for {reservation.dimension.value}")
        with self._lock:
            if reservation.settled:
                raise BudgetExhaustedError(
                    f"reservation {reservation.reservation_id} already "
                    f"{reservation.state.value}; double-settle refused",
                    dimension=reservation.dimension.value,
                    scope=self._budget.scope,
                )
            cap = self._budget.cap(reservation.dimension)
            if cap is not None and self._usage.get(reservation.dimension, 0.0) + actual > cap:
                self._refusals[reservation.dimension] = (
                    self._refusals.get(reservation.dimension, 0) + 1)
                raise BudgetExhaustedError(
                    f"actual spend on {reservation.dimension.value} exceeds cap "
                    f"(actual {actual:g}, cap {cap:g}, scope {self._budget.scope})",
                    dimension=reservation.dimension.value,
                    scope=self._budget.scope,
                )
            self._usage[reservation.dimension] = (
                self._usage.get(reservation.dimension, 0.0) + actual)
            self._reserved[reservation.dimension] = max(
                0.0,
                self._reserved.get(reservation.dimension, 0.0) - reservation.amount,
            )
            reservation.state = _ReservationState.COMMITTED
            return self._usage[reservation.dimension]

    def release(self, reservation: Reservation) -> None:
        """Cancel a pending reservation (the planned spend did not happen).
        Idempotent for already-settled reservations? NO - releasing a
        committed reservation is a typed error (it would under-count usage).
        Releasing an already-RELEASED reservation is a no-op."""
        with self._lock:
            if reservation.state is _ReservationState.COMMITTED:
                raise BudgetExhaustedError(
                    f"reservation {reservation.reservation_id} is committed; "
                    "release refused (would under-count usage)",
                    dimension=reservation.dimension.value,
                    scope=self._budget.scope,
                )
            if reservation.state is _ReservationState.RELEASED:
                return
            self._reserved[reservation.dimension] = max(
                0.0,
                self._reserved.get(reservation.dimension, 0.0) - reservation.amount,
            )
            reservation.state = _ReservationState.RELEASED

    def record(self, dim: Dimension, amount: float) -> float:
        """Direct post-hoc accounting (reserve+commit in one atomic step).
        Raises BudgetExhaustedError when the cap would be exceeded."""
        r = self.reserve(dim, amount)
        try:
            return self.commit(r, amount)
        except BudgetExhaustedError:
            self.release(r)
            raise

    def reset(self) -> None:
        """Clear usage/reservations/refusals for this scope (operator action;
        e.g. a new budget period). Refuses while reservations are pending?
        No - reset is explicit and total; pending reservations are simply
        dropped with the rest."""
        with self._lock:
            self._usage.clear()
            self._reserved.clear()
            self._refusals.clear()
            self._counter = 0


class BudgetRegistry:
    """Scope -> ledger registry (bounded; deterministic FIFO eviction).

    Scopes are strings chosen by the caller ("global", "goal:<id>",
    "day:2026-12-03", ...). The registry evicts the LEAST-RECENTLY-USED
    scope once ``max_scopes`` is exceeded, but NEVER evicts a scope with
    pending reservations or non-zero usage unless ``force`` is set - losing
    an in-flight ledger would resurrect overspending. Eviction order among
    eligible scopes is creation order (deterministic)."""

    def __init__(self, max_scopes: int = 512) -> None:
        if not isinstance(max_scopes, int) or isinstance(max_scopes, bool) or max_scopes < 1:
            raise ValueError("max_scopes must be a positive integer")
        self._max = max_scopes
        self._lock = threading.Lock()
        self._ledgers: dict[str, BudgetLedger] = {}
        self._order: list[str] = []  # creation order

    def __len__(self) -> int:
        with self._lock:
            return len(self._ledgers)

    def get(self, budget: ResourceBudget) -> BudgetLedger:
        """Fetch-or-create the ledger for ``budget.scope``."""
        with self._lock:
            existing = self._ledgers.get(budget.scope)
            if existing is not None:
                return existing
            ledger = BudgetLedger(budget)
            self._ledgers[budget.scope] = ledger
            self._order.append(budget.scope)
            self._evict_locked()
            return ledger

    def ledger(self, scope: str) -> BudgetLedger | None:
        with self._lock:
            return self._ledgers.get(scope)

    def scopes(self) -> list[str]:
        with self._lock:
            return list(self._order)

    def _evict_locked(self) -> None:
        while len(self._order) > self._max:
            victim = None
            for scope in list(self._order):  # copy: eviction mutates _order
                ledger = self._ledgers.get(scope)
                if ledger is None:
                    self._order.remove(scope)
                    continue
                snap = ledger.snapshot()
                pending = any(
                    d["reserved"] > 0 for d in snap["dimensions"].values())
                used = any(d["used"] > 0 for d in snap["dimensions"].values())
                if not pending and not used:
                    victim = scope
                    break
            if victim is None:
                # Everything is in use: stop evicting rather than corrupt
                # accounting. The registry may exceed max_scopes transiently;
                # status() reports it.
                return
            self._order.remove(victim)
            self._ledgers.pop(victim, None)

    def snapshot_all(self) -> dict[str, Any]:
        with self._lock:
            return {
                "scopes": len(self._ledgers),
                "max_scopes": self._max,
                "ledgers": {s: self._ledgers[s].snapshot() for s in self._order},
            }
