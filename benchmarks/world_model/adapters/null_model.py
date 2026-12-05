"""Floor adapter: the optimistic constant predictor.

No world model at all. It exists so that "the benchmark is solvable by a
constant" is a measured number rather than a suspicion, and so that any
proposed model must beat it to claim value.

Behaviour: everything succeeds, everything is fresh, every change is material,
confidence never moves, and nothing is ever abstained from.
"""

from __future__ import annotations

from typing import Any

NAME = "null"


def answer(case: dict[str, Any]) -> dict[str, Any]:
    query = case["query"]
    scenario = case["scenario"]

    if query in ("predict_outcome", "abstention"):
        return {"distribution": {"succeeded": 0.8, "failed": 0.15, "denied": 0.05}}

    if query == "predict_effect":
        # Persistence heuristic: assume the world stays as last observed.
        effects = {
            f"{s['entity']}.{s['var']}": s["value"]
            for s in scenario.get("state", [])
            if s["var"] in ("exists", "size")
        }
        return {"effects": effects}

    if query == "rank_actions":
        return {"ranking": [c["id"] for c in case.get("candidates", [])]}

    if query == "attribute_cause":
        return {"cause": "missing_precondition"}

    if query == "counterfactual":
        return {"outcome": "succeeded"}

    if query == "intervention":
        return {"p_observe": 0.8, "p_do": 0.8}

    if query == "detect_change":
        keys = [f"{o['entity']}.{o['var']}" for o in case.get("observations", [])]
        uniq = sorted(set(keys))
        return {"changed": uniq, "material": uniq}

    if query == "staleness":
        return {"decision": "rely"}

    if query == "belief_update":
        prior = case.get("belief", {}).get("prior_confidence", 0.5)
        return {"confidence": prior, "direction": "flat"}

    return {"unsupported": True, "reason": f"null model has no answer for {query}"}
