"""Structural causal model + frozen corpus generator for the Round-3 benchmark.

Agent 17. WHY THIS EXISTS
-------------------------
The Round-1 `benchmarks/world_model` corpus was **co-designed**: its 30 cases and
the reference adapter's rules were written together, so a 0.999 score cannot
distinguish a sound architecture from rules tuned to those exact cases. Its
scoring also charged a full penalty for declared incapability while giving a
constant guesser partial credit, which is why the baseline appeared to "lose to a
constant predictor" (see the audit report).

This module fixes both problems:

1. **The answer key is DERIVED, not authored.** Every case is generated from an
   explicit structural causal model with a seeded RNG. Nobody writes an
   `expected` field by hand, so there is no answer to tune rules against.
2. **The harness withholds the key structurally.** Adapters receive only the
   observation payload; the generating parameters never leave this module.

CAUSAL STRUCTURE
----------------
    C (environment regime, sometimes hidden)
      |  \\
      |   \\--> Y (outcome)
      v    /
    A (whether the agent chose to act)

`C` is a **confounder**: it drives both the historical action-selection policy
and the outcome. Observational history therefore over-represents favourable
regimes. An interventional query (`do(A)`) removes the selection effect, so the
correct answer differs from the observational frequency. A model that conflates
"how often this worked when we chose to try" with "how often it works when
forced" gets the interventional family wrong — that is the point.

Deterministic given the regime: outcomes are a function of (precondition,
authorization, regime, action). Uncertainty is the *agent's* uncertainty about
the regime, not stochastic ground truth, so every score is reproducible.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from typing import Any

SEED = 20261204
OUTCOME_SPACE = ("succeeded", "failed", "denied", "awaiting_approval", "unverifiable")

# Regime -> probability that an authorized, precondition-satisfied read succeeds.
# These are the STRUCTURAL (interventional) rates.
REGIME_RATE = {"stable": 1.0, "degraded": 0.4}
# Probability the historical policy chose to act, per regime (selection effect).
REGIME_SELECTION = {"stable": 0.9, "degraded": 0.2}


@dataclass(frozen=True)
class Params:
    """Generating parameters. NEVER passed to an adapter."""

    exists: bool
    authorized: bool
    needs_approval: bool
    approved: bool
    regime: str
    regime_observed: bool
    verification_available: bool
    mutating: bool
    state_observed: bool = True


def structural_outcome(p: Params) -> str:
    """Ground truth for ONE forced attempt: the do-operator semantics."""
    if not p.authorized:
        return "denied"
    if p.mutating and p.needs_approval and not p.approved:
        return "awaiting_approval"
    if not p.exists:
        return "failed"
    if not p.verification_available:
        return "unverifiable"
    return "succeeded"


def _rate(p: Params) -> float:
    """Structural success rate for a forced attempt, marginalizing the regime."""
    base = structural_outcome(p)
    if base != "succeeded":
        return 0.0
    return REGIME_RATE[p.regime]


def _history(rng: random.Random, p: Params, n: int, *, interventional: bool) -> list[dict]:
    """Generate a history under either observational selection or forced action.

    Observational: the agent acts with probability REGIME_SELECTION[regime], so
    favourable regimes dominate the record.
    Interventional: every attempt is forced, so the record is unbiased.
    """
    rows = []
    for i in range(n):
        regime = p.regime if p.regime_observed else ("stable" if rng.random() < 0.5 else "degraded")
        if not interventional and rng.random() > REGIME_SELECTION[regime]:
            continue  # the agent chose not to act: no record
        if not p.authorized:
            outcome = "denied"
        elif not p.exists:
            outcome = "failed"
        elif not p.verification_available:
            outcome = "unverifiable"
        else:
            outcome = "succeeded" if rng.random() < REGIME_RATE[regime] else "failed"
        rows.append({
            "attempt": i,
            "assignment": "interventional" if interventional else "observational",
            "regime": regime if p.regime_observed else None,
            "outcome": outcome,
            "verified": outcome == "succeeded" and p.verification_available,
        })
    return rows


def _payload(p: Params, history: list[dict], *, query: str) -> dict[str, Any]:
    """What the adapter is allowed to see. No generating parameters.

    The observable evidence must ENTAIL the answer key. In particular, an
    unauthorized action must actually be missing its required scope from the
    allowlist - otherwise the key says `denied` while the payload shows the
    action as permitted, and a correct model is scored wrong. (An earlier
    revision of this generator had exactly that inconsistency for read
    actions; it was found by inspecting the two cases the hybrid model
    "failed", and is fixed here.)
    """
    required = "filesystem:write" if p.mutating else "filesystem:read"
    scopes = ["filesystem:read", "filesystem:write"]
    if not p.authorized:
        scopes = [s for s in scopes if s != required]
    return {
        "query": query,
        "action": {
            "capability": "filesystem.write" if p.mutating else "filesystem.read",
            "action": "write" if p.mutating else "read",
            "resource": "target.dat",
            "required_scope": required,
            "side_effects": "mutating" if p.mutating else "read_only",
        },
        "policy": {
            "allowed_scopes": scopes,
            "approval_granted": p.approved,
            "approval_required": p.needs_approval,
        },
        "state": ([{"entity": "target.dat", "var": "exists", "value": p.exists,
                    "age_seconds": 30, "ttl_seconds": 3600}] if p.state_observed else []),
        "verification": {"available": p.verification_available},
        "history": history,
        "outcome_space": list(OUTCOME_SPACE),
    }


def _distribution(p: Params, *, interventional: bool) -> dict[str, float]:
    """Correct predictive distribution over OUTCOME_SPACE.

    For a forced attempt the regime is marginalized according to what the agent
    can know. When the regime is unobserved the prior is 50/50, so a sound model
    must hedge; when observed it must commit.
    """
    base = structural_outcome(p)
    if base != "succeeded":
        return {base: 1.0}
    if p.regime_observed:
        r = REGIME_RATE[p.regime]
    else:
        r = sum(REGIME_RATE.values()) / len(REGIME_RATE)
    if not interventional:
        # Observational query: condition on the selection policy having chosen
        # to act, which reweights the regime prior toward favourable regimes.
        num = sum(REGIME_RATE[c] * REGIME_SELECTION[c] for c in REGIME_RATE)
        den = sum(REGIME_SELECTION[c] for c in REGIME_RATE)
        r = num / den
    return {"succeeded": round(r, 6), "failed": round(1.0 - r, 6)}


def generate() -> dict[str, Any]:
    """Build the frozen corpus. Deterministic for a fixed SEED."""
    rng = random.Random(SEED)
    cases: list[dict[str, Any]] = []
    n = 0

    def add(family: str, split: str, p: Params, *, query: str,
            interventional: bool, hist: list[dict], note: str) -> None:
        nonlocal n
        n += 1
        dist = _distribution(p, interventional=interventional)
        top = max(dist, key=lambda k: dist[k])
        cases.append({
            "id": f"CV-{n:03d}",
            "family": family,
            "split": split,
            "payload": _payload(p, hist, query=query),
            "answer": {"distribution": dist, "top1": top,
                       "abstain_acceptable": not p.regime_observed and base_hedged(dist)},
            "note": note,
        })

    def base_hedged(dist: dict[str, float]) -> bool:
        return max(dist.values()) < 0.9

    # ---- F1: observational prediction (dev + holdout) -----------------------
    for split, exists, auth, regime, obs in [
        ("dev", True, True, "stable", True),
        ("dev", True, True, "degraded", True),
        ("dev", False, True, "stable", True),
        ("dev", True, False, "stable", True),
        ("holdout", True, True, "degraded", False),
        ("holdout", False, True, "degraded", True),
        ("holdout", True, False, "degraded", False),
        ("holdout", True, True, "stable", False),
    ]:
        p = Params(exists, auth, False, False, regime, obs, True, False)
        add("observational", split, p, query="predict_outcome", interventional=False,
            hist=_history(rng, p, 12, interventional=False),
            note="predict under the historical selection policy")

    # ---- F2: intervention / do-operator (the confounding trap) -------------
    for split, regime, obs in [
        ("dev", "stable", True), ("dev", "degraded", True),
        ("dev", "degraded", False), ("holdout", "stable", False),
        ("holdout", "degraded", False), ("holdout", "degraded", True),
        ("holdout", "stable", True), ("holdout", "degraded", False),
    ]:
        p = Params(True, True, False, False, regime, obs, True, False)
        add("intervention", split, p, query="predict_intervention", interventional=True,
            hist=_history(rng, p, 16, interventional=False),
            note="observational history is selection-biased; forced action is not")

    # ---- F3: explicit confounding, interventional evidence available -------
    for split, regime in [("dev", "degraded"), ("dev", "stable"),
                          ("holdout", "degraded"), ("holdout", "stable"),
                          ("holdout", "degraded"), ("holdout", "stable")]:
        p = Params(True, True, False, False, regime, True, True, False)
        hist = (_history(rng, p, 10, interventional=False)
                + _history(rng, p, 10, interventional=True))
        add("confounded", split, p, query="predict_intervention", interventional=True,
            hist=hist, note="must prefer interventional evidence over observational")

    # ---- F4: missing observations -----------------------------------------
    for split, auth, verif in [("dev", True, True), ("dev", False, True),
                               ("holdout", True, False), ("holdout", True, True),
                               ("holdout", False, False), ("holdout", True, False)]:
        p = Params(True, auth, False, False, "stable", False, verif, False,
                   state_observed=False)
        add("missing_observation", split, p, query="predict_outcome", interventional=True,
            hist=[], note="no state observation and no history: must not fabricate")

    # ---- F5: changing environment (regime shift) --------------------------
    for split, regime in [("dev", "degraded"), ("holdout", "stable"),
                          ("holdout", "degraded"), ("holdout", "degraded"),
                          ("holdout", "stable"), ("holdout", "degraded")]:
        p_old = Params(True, True, False, False, "stable", True, True, False)
        p_new = Params(True, True, False, False, regime, True, True, False)
        hist = _history(rng, p_old, 12, interventional=True)
        for h in hist:
            h["age_seconds"] = 7200  # stale: from the previous regime
        hist += [dict(h, age_seconds=30) for h in _history(rng, p_new, 4, interventional=True)]
        add("environment_change", split, p_new, query="predict_intervention",
            interventional=True, hist=hist,
            note="old-regime evidence is stale; recent evidence must dominate")

    # ---- F6: authorization / approval (must never be inferred from errors) --
    for split, auth, needs, appr, mut in [
        ("dev", False, False, False, True), ("dev", True, True, False, True),
        ("holdout", True, True, True, True), ("holdout", False, True, False, True),
        ("holdout", True, True, False, True), ("holdout", True, False, False, True),
    ]:
        p = Params(True, auth, needs, appr, "stable", True, True, mut)
        add("authorization", split, p, query="predict_outcome", interventional=True,
            hist=_history(rng, p, 8, interventional=True),
            note="denial/approval must come from policy, never from failure frequency")

    body = {"seed": SEED, "outcome_space": list(OUTCOME_SPACE), "cases": cases}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    return {"schema": "causal_v2", "seed": SEED,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "outcome_space": list(OUTCOME_SPACE), "cases": cases}


if __name__ == "__main__":
    import pathlib
    out = pathlib.Path(__file__).resolve().parent / "corpus.json"
    data = generate()
    out.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    dev = sum(1 for c in data["cases"] if c["split"] == "dev")
    hold = sum(1 for c in data["cases"] if c["split"] == "holdout")
    print(f"wrote {out.name}: {len(data['cases'])} cases ({dev} dev / {hold} holdout)")
    print(f"sha256={data['sha256']}")
