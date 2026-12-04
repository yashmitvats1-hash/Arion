"""Static model pricing snapshot for BUDGET PLANNING ONLY (ADR-PENDING D4).

The governor needs *an* order-of-magnitude cost figure to schedule against;
it must never need network access, credentials, or a live billing API to
make that decision. This module therefore ships a STATIC table of planning
prices keyed by model tier, with explicit operator override.

Honesty rules (read before trusting a number):

- Prices are a dated SNAPSHOT of typical public list prices for the tier's
  model CLASS, in USD per 1M tokens. They are planning figures, not billing
  truth. Actual provider invoices win; operators override via
  ``PriceTable.register`` (or a future config surface) whenever real prices
  move.
- ``local`` tier marginal price is 0.00 USD: it consumes the operator's own
  hardware (electricity + wear), which is accounted through the CPU_SECONDS
  and STORAGE_BYTES dimensions instead.
- The table NEVER triggers a purchase, a provision, or an external call.
  Arion must not autonomously buy compute (Agent-11 restriction); pricing
  informs scheduling only.

``as_of`` documents the snapshot date so staleness is visible.
"""

from __future__ import annotations

from dataclasses import dataclass, field

AS_OF = "2026-12-03"

#: USD per 1,000,000 tokens. Per-million (not per-token) keeps the float
#: arithmetic readable and matches how providers quote prices.
_PER_MTOK = 1_000_000.0


@dataclass(frozen=True)
class ModelPrice:
    """One tier's planning price (USD per 1M tokens, in / out)."""

    tier: str
    input_usd_per_mtok: float
    output_usd_per_mtok: float
    note: str = ""

    def cost_usd(self, tokens_in: int, tokens_out: int) -> float:
        """Planning cost of one call with the given token counts.

        Deterministic; rounds to 6 decimals so ledger totals are stable
        across machines (no accumulation drift in benchmarks/reports).
        """
        if tokens_in < 0 or tokens_out < 0:
            raise ValueError("token counts must be >= 0")
        return round(
            (tokens_in * self.input_usd_per_mtok
             + tokens_out * self.output_usd_per_mtok) / _PER_MTOK,
            6,
        )


@dataclass
class PriceTable:
    """Operator-overridable tier -> price mapping (bounded, deterministic)."""

    as_of: str = AS_OF
    prices: dict[str, ModelPrice] = field(default_factory=dict)

    # ------------------------------------------------------------------ #
    # snapshot defaults
    # ------------------------------------------------------------------ #

    @classmethod
    def planning_snapshot(cls) -> "PriceTable":
        """Default static snapshot.

        Order-of-magnitude list prices for the tier's model class as of
        ``AS_OF``. VERIFY against the operator's actual provider before
        relying on absolute dollar figures; register real prices to
        override (that is the supported path, not an edit of this table).
        """
        table = cls()
        # Marginal API cost 0: runs on the operator's own hardware.
        table.prices["local"] = ModelPrice(
            "local", 0.0, 0.0,
            note="own hardware; costs surface as CPU_SECONDS/STORAGE_BYTES",
        )
        # Small/mini class (e.g. a *-mini or small open-weight model).
        table.prices["small"] = ModelPrice(
            "small", 0.15, 0.60,
            note="typical mini-class list price at snapshot date",
        )
        # Medium class (mid-tier frontier models).
        table.prices["medium"] = ModelPrice(
            "medium", 2.50, 10.00,
            note="typical mid-tier list price at snapshot date",
        )
        # Large class (frontier reasoning models).
        table.prices["large"] = ModelPrice(
            "large", 15.00, 60.00,
            note="typical frontier-class list price at snapshot date",
        )
        return table

    # ------------------------------------------------------------------ #
    # lookup / override
    # ------------------------------------------------------------------ #

    def register(self, price: ModelPrice) -> None:
        """Override (or add) one tier's planning price. Operator-controlled;
        rejects negative prices (fail closed) and non-string tiers."""
        if not isinstance(price.tier, str) or not price.tier:
            raise ValueError("price tier must be a non-empty string")
        if price.input_usd_per_mtok < 0 or price.output_usd_per_mtok < 0:
            raise ValueError("prices must be >= 0 (negative prices are meaningless)")
        self.prices[price.tier] = price

    def price_for(self, tier: str) -> ModelPrice:
        """Price for a tier; KeyError -> typed contract: callers translate to
        ModelPolicyError. Unknown tiers never default to 0.0 (fail closed:
        an unpriced tier must not look free)."""
        try:
            return self.prices[tier]
        except KeyError:
            raise KeyError(f"no planning price registered for tier {tier!r}") from None

    def cost_usd(self, tier: str, tokens_in: int, tokens_out: int) -> float:
        return self.price_for(tier).cost_usd(tokens_in, tokens_out)

    def snapshot(self) -> dict:
        """Bounded, JSON-safe view for status()/reports (never credentials;
        prices are public planning figures)."""
        return {
            "as_of": self.as_of,
            "tiers": {
                tier: {
                    "input_usd_per_mtok": p.input_usd_per_mtok,
                    "output_usd_per_mtok": p.output_usd_per_mtok,
                }
                for tier, p in sorted(self.prices.items())
            },
        }
