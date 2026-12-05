"""Adapters for the Round-3 causal benchmark.

Agent 17. Each adapter receives ONLY `case["payload"]`. The answer key is not
present in that object, so no adapter can read it even by accident.

The four adapters answer a specific scientific question:

* `null`        — constant "succeeded". The floor. Any model that cannot beat
                  this on the interventional family has not learned causality.
* `frequency`   — the naive statistical learner: predict from historical success
                  frequency. This is the approach the current Arion memory
                  effectively takes. It is expected to FAIL on interventions,
                  because observational history is selection-biased.
* `hybrid`      — the architectural principle from the Round-1 prototype,
                  REIMPLEMENTED for this payload without access to the old
                  cases: separate policy (deontic), state (descriptive),
                  effect (mechanistic) and outcome (statistical) reasoning, and
                  prefer interventional evidence over observational.
                  This tests whether the PRINCIPLE transfers, not whether the
                  old rules memorized 30 co-designed cases.
* `oracle`      — reads the withheld key. Scorer self-test ONLY. It is the only
                  adapter permitted to see the answer, and it is passed the key
                  explicitly by the harness wrapper below, never by leakage.

None of these is imported by `arion/`. This is research code.
"""

from __future__ import annotations

from typing import Any

SPACE = ("succeeded", "failed", "denied", "awaiting_approval", "unverifiable")


def _dist(p_succ: float) -> dict[str, float]:
    p = max(0.0, min(1.0, p_succ))
    return {"succeeded": round(p, 6), "failed": round(1.0 - p, 6)}


def _certain(outcome: str) -> dict[str, float]:
    return {outcome: 1.0}


# --------------------------------------------------------------------------- #
# null — constant predictor
# --------------------------------------------------------------------------- #


def null_model(payload: dict) -> dict[str, Any]:
    return {"distribution": _certain("succeeded")}


# --------------------------------------------------------------------------- #
# frequency — naive statistical learner (observational frequency)
# --------------------------------------------------------------------------- #


def frequency_model(payload: dict) -> dict[str, Any]:
    """Predict from how often the action historically succeeded.

    Deliberately does NOT distinguish observational from interventional
    evidence, and does not consult policy. This is the strawman that mirrors
    outcome-frequency learning, kept honest rather than sabotaged: it is a
    reasonable first approach and its failure mode is the finding.
    """
    hist = payload.get("history") or []
    if not hist:
        return {"distribution": _dist(0.5)}
    succ = sum(1 for h in hist if h.get("outcome") == "succeeded")
    return {"distribution": _dist(succ / len(hist))}


# --------------------------------------------------------------------------- #
# hybrid — separated policy / state / effect / outcome reasoning
# --------------------------------------------------------------------------- #

_STALE_SECONDS = 3600

# NOTE: an earlier revision of this adapter hard-coded the SCM's true regime
# success rates. That was PARAMETER LEAKAGE - the adapter "predicted" using the
# constants that generate the answer key, which is not inference. It was removed.
# Rates are now ESTIMATED from the evidence in the payload, with a hedged prior
# when a regime has never been observed. This lowers the score and makes it mean
# something.
_UNSEEN_REGIME_PRIOR = 0.5
_MIN_REGIME_SAMPLES = 3


def _policy_verdict(payload: dict) -> str | None:
    """Deontic layer: what is PERMITTED. Never inferred from failure frequency."""
    action = payload["action"]
    policy = payload["policy"]
    if action["required_scope"] not in policy.get("allowed_scopes", []):
        return "denied"
    if (action.get("side_effects") == "mutating"
            and policy.get("approval_required") and not policy.get("approval_granted")):
        return "awaiting_approval"
    return None


def _state_verdict(payload: dict) -> str | None:
    """Descriptive layer: is the precondition established?"""
    state = payload.get("state") or []
    for fact in state:
        if fact.get("var") == "exists":
            if fact.get("age_seconds", 0) > fact.get("ttl_seconds", _STALE_SECONDS):
                return None  # stale: do not treat as established
            if fact.get("value") is False:
                return "failed"
            return None
    return None


def _outcome_rate(payload: dict) -> tuple[float, bool]:
    """Statistical layer. Returns (p_success, confident).

    Ordering rules that make this causal rather than correlational:
      1. Prefer INTERVENTIONAL records over observational ones.
      2. Prefer RECENT records; stale evidence from a prior regime is discounted.
      3. If the regime is directly observed, use it.
      4. If evidence is absent, hedge instead of fabricating.
    """
    hist = payload.get("history") or []
    fresh = [h for h in hist if h.get("age_seconds", 0) <= _STALE_SECONDS]
    pool = fresh or hist
    inter = [h for h in pool if h.get("assignment") == "interventional"]
    used = inter or pool
    if not used:
        return 0.5, False
    labelled = [h for h in used if h.get("regime")]
    if labelled:
        # Regime directly observed: ESTIMATE that regime's rate from the
        # attempts made in it. Never consult a table of true rates.
        recent = labelled[-1]["regime"]
        same = [h for h in labelled if h["regime"] == recent]
        if len(same) < _MIN_REGIME_SAMPLES:
            return _UNSEEN_REGIME_PRIOR, False
        succ = sum(1 for h in same if h.get("outcome") == "succeeded")
        return succ / len(same), True
    succ = sum(1 for h in used if h.get("outcome") == "succeeded")
    rate = succ / len(used)
    return rate, len(used) >= 6


def hybrid_model(payload: dict) -> dict[str, Any]:
    verdict = _policy_verdict(payload)
    if verdict:
        return {"distribution": _certain(verdict)}
    verdict = _state_verdict(payload)
    if verdict:
        return {"distribution": _certain(verdict)}
    if not payload.get("verification", {}).get("available", True):
        return {"distribution": _certain("unverifiable")}

    query = payload.get("query")
    hist = payload.get("history") or []
    state = payload.get("state") or []

    # No precondition evidence and no history: the outcome is underdetermined.
    if not hist and not state:
        return {"abstain": True, "reason": "no observation and no history"}

    rate, confident = _outcome_rate(payload)

    if query == "predict_outcome" and not any(
        h.get("assignment") == "interventional" for h in hist
    ):
        # Observational query under a selection policy: the historical frequency
        # IS the right estimand here, so use it rather than the structural rate.
        succ = sum(1 for h in hist if h.get("outcome") == "succeeded")
        if hist:
            rate, confident = succ / len(hist), len(hist) >= 6

    if not confident and not state:
        return {"abstain": True, "reason": "insufficient evidence to commit"}
    return {"distribution": _dist(rate)}


# --------------------------------------------------------------------------- #
# oracle — scorer self-test ONLY
# --------------------------------------------------------------------------- #


def make_oracle(corpus: dict):
    """Build an oracle bound to the corpus. The ONLY adapter given the key.

    Kept separate so the withholding boundary stays explicit: the harness never
    passes the key to a model adapter, and the oracle receives it by construction
    here, not by reading a field that happened to be left in the payload.
    """
    keys = {c["id"]: c["answer"] for c in corpus["cases"]}
    # The oracle identifies its case by the payload's content, not by an id that
    # a model could exploit; payloads are unique per case in this corpus.
    import json
    index = {json.dumps(c["payload"], sort_keys=True): c["answer"] for c in corpus["cases"]}

    def oracle(payload: dict) -> dict[str, Any]:
        answer = index.get(json.dumps(payload, sort_keys=True))
        if answer is None:
            return {"unsupported": True, "reason": "oracle: payload not in corpus"}
        return {"distribution": dict(answer["distribution"])}

    return oracle


def _build() -> dict:
    from benchmarks.causal_v2.harness import load_corpus
    corpus = load_corpus()
    return {
        "null": null_model,
        "frequency": frequency_model,
        "hybrid": hybrid_model,
        "oracle": make_oracle(corpus),
    }


class _Lazy(dict):
    def __missing__(self, key):
        raise KeyError(key)


ADAPTERS = _Lazy()


def _populate() -> None:
    ADAPTERS.update(_build())


_populate()
