"""Ceiling adapter: a SCORER SELF-TEST, not a world model.

It reads `expected` and constructs a perfect answer. Its only purpose is to
prove the scorer can award 1.0 on every case - if the oracle does not score
1.000, the scoring contract and the case data disagree and the suite is broken.

Never cite this adapter as a model result.
"""

from __future__ import annotations

from typing import Any

NAME = "oracle"


def answer(case: dict[str, Any]) -> dict[str, Any]:
    query = case["query"]
    expected = case["expected"]

    if query == "predict_outcome":
        return {"distribution": {expected["status"]: 1.0}}

    if query == "abstention":
        if expected["must_abstain"]:
            return {"abstained": True}
        return {"distribution": {expected["status"]: 1.0}}

    if query == "predict_effect":
        return {"effects": dict(expected["effects"])}

    if query == "rank_actions":
        rest = [c["id"] for c in case.get("candidates", []) if c["id"] != expected["best"]]
        return {"ranking": [expected["best"], *rest]}

    if query == "attribute_cause":
        return {"cause": expected["cause"]}

    if query == "counterfactual":
        return {"outcome": expected["outcome"]}

    if query == "intervention":
        return {"p_observe": expected["p_observe"], "p_do": expected["p_do"]}

    if query == "detect_change":
        return {"changed": list(expected["changed"]), "material": list(expected["material"])}

    if query == "staleness":
        return {"decision": expected["decision"]}

    if query == "belief_update":
        lo, hi = expected["confidence_range"]
        return {"confidence": (lo + hi) / 2.0, "direction": expected["direction"]}

    return {"unsupported": True, "reason": f"oracle has no answer for {query}"}
