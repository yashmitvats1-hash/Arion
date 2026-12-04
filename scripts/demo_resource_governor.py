#!/usr/bin/env python3
"""ADR-PENDING demo: the Resource Governor under load (fully offline).

Shows the complete decision surface without any model, network, or
credentials (mission restrictions):

  A. easy read-only goal        -> LOCAL tier route, $0 marginal cost
  B. hard mutating/network plan -> cloud tier route with dollar reservation
  C. budget pressure            -> tier demotion + degradation ladder
  D. model budget exhausted     -> GRACEFUL deterministic degradation
  E. repeated experiment        -> refused by the experiment limiter
  F. local-only, no local model -> deterministic (never leaks to cloud)
  G. value/cost ranking         -> cheap high-value work runs first

Run:  .venv/bin/python scripts/demo_resource_governor_resource_governor.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from arion.resource import (  # noqa: E402
    Dimension,
    ModelCatalog,
    ModelProfile,
    ModelTier,
    PriceTable,
    ResourceBudget,
    ResourceGovernor,
    RoutingPolicy,
    SchedCandidate,
    SchedulingPolicy,
    rank_with_budget,
)


class Step:
    def __init__(self, capability: str, action: str):
        self.capability = capability
        self.action = action
        self.depends_on = []


def make_catalog(with_local: bool = True) -> ModelCatalog:
    cat = ModelCatalog()
    if with_local:
        cat.register(ModelProfile(ModelTier.LOCAL, "ollama:llama3.1-8b", "local"))
    cat.register(ModelProfile(ModelTier.SMALL, "mini-cloud", "cloud"))
    cat.register(ModelProfile(ModelTier.MEDIUM, "mid-cloud", "cloud"))
    cat.register(ModelProfile(ModelTier.LARGE, "frontier-cloud", "cloud"))
    return cat


EASY = "summarize this repository"
EASY_STEPS = [Step("filesystem.read", "read")] * 2
HARD = ("design and optimize the migration strategy, including rollback "
        "planning and stakeholder review scheduling")
HARD_STEPS = [Step("filesystem.write", "write")] * 2 + [Step("http.get", "get")]


def show(title: str, adm) -> None:
    route = adm.route
    tier = route.tier.value if route and route.tier else "deterministic"
    model = route.model if route and route.model else "DeterministicPlanner"
    res = ", ".join(f"{r.dimension.value}={r.amount:g}" for r in adm.reservations)
    print(f"{title}")
    print(f"  allowed={adm.allowed} reason={adm.reason} level={adm.level.label}")
    print(f"  route: tier={tier} model={model} placement={route.placement if route else None}")
    print(f"  difficulty={adm.difficulty_band}({adm.difficulty_score}) "
          f"estimate: ${adm.estimate.cost_usd:.4f} "
          f"{adm.estimate.tokens_in}tok-in/{adm.estimate.tokens_out}tok-out "
          f"{adm.estimate.model_calls} calls")
    print(f"  reservations: {res or '(none)'}")
    print(f"  reasons: {list(route.reasons) if route else []}")
    print()


def main() -> int:
    print("=" * 72)
    print("ADR-PENDING Resource Governor demo (offline, deterministic)")
    print("=" * 72)

    # A/B: healthy budgets, full routing power
    gov = ResourceGovernor(
        budgets=[ResourceBudget(scope="global", caps={
            Dimension.COST_USD: 1.0, Dimension.MODEL_CALLS: 100})],
        catalog=make_catalog(),
        prices=PriceTable.planning_snapshot(),
        experiment_config={"max_per_window": 2},
    )
    print("--- A. easy read-only goal ---")
    show("A", gov.admit(EASY, EASY_STEPS))
    print("--- B. hard mutating/network plan ---")
    show("B", gov.admit(HARD, HARD_STEPS))

    # C: spend into the cap -> pressure -> degradation + tier demotion
    print("--- C. budget pressure (simulate $0.90 of $1.00 spent) ---")
    gov.ledger("global").record(Dimension.COST_USD, 0.90)
    show("C", gov.admit(HARD, HARD_STEPS))

    # D: exhaust the model-call budget -> graceful deterministic degradation
    print("--- D. model budget exhausted -> graceful degradation ---")
    gov2 = ResourceGovernor(
        budgets=[ResourceBudget(scope="global", caps={
            Dimension.MODEL_CALLS: 2})],
        catalog=make_catalog(),
        prices=PriceTable.planning_snapshot(),
    )
    a1 = gov2.admit(EASY, EASY_STEPS)
    gov2.record_model_usage(a1, tokens_in=800, tokens_out=200, calls=2)
    show("D", gov2.admit(EASY, EASY_STEPS))
    print("  (the work still runs - on the deterministic planner, at $0)")
    print()

    # E: repeated identical experiment -> refused
    print("--- E. repeated experiment (same fingerprint, limit 2/window) ---")
    gov3 = ResourceGovernor(
        budgets=[ResourceBudget(scope="global", caps={
            Dimension.MODEL_CALLS: 100})],
        catalog=make_catalog(),
        prices=PriceTable.planning_snapshot(),
        experiment_config={"max_per_window": 2},
    )
    fp = "sha256:monitor-repo-digest"
    for i in range(3):
        adm = gov3.admit("monitor the repository and refresh the digest",
                         [Step("filesystem.read", "read")] * 3,
                         fingerprint=fp)
        print(f"  cycle {i + 1}: allowed={adm.allowed} reason={adm.reason}")
    print()

    # F: local-only constraint with no local model -> deterministic, never cloud
    print("--- F. local-only placement, no local model available ---")
    gov4 = ResourceGovernor(
        budgets=[ResourceBudget(scope="global", caps={
            Dimension.MODEL_CALLS: 100})],
        catalog=make_catalog(with_local=False),
        prices=PriceTable.planning_snapshot(),
        routing=RoutingPolicy(local_only=True),
    )
    show("F", gov4.admit(HARD, HARD_STEPS))

    # G: value/cost ranking
    print("--- G. value/cost scheduling (cheap high-value work first) ---")
    pool = [
        SchedCandidate("deep-audit", value=6.0, cost_usd=0.90, enqueued_at=0.0, weight=1),
        SchedCandidate("quick-summarize", value=3.0, cost_usd=0.02, enqueued_at=1.0, weight=2),
        SchedCandidate("big-refactor", value=8.0, cost_usd=2.50, enqueued_at=2.0, weight=1),
    ]
    admitted, deferred = rank_with_budget(
        pool, now=3.0, affordable=lambda c: c.cost_usd <= 0.50,
        policy=SchedulingPolicy(cost_alpha=0.5, aging_per_second=0.01))
    print("  priority order admitted:", [c.key for c in admitted])
    print("  deferred (over budget):  ", [c.key for c in deferred])
    print()

    print("--- governor status (bounded snapshot) ---")
    status = gov2.status()
    print(f"  admissions={status['admissions']} "
          f"degradation={status['degradation']['level']} "
          f"experiments={status['experiments']['denials']} denials "
          f"cache={status['planning_cache']['hit_rate'] if status['planning_cache'] else None}")
    print(f"  decisions tail: {[(d['tier'], d['allowed']) for d in status['decisions']][-5:]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
