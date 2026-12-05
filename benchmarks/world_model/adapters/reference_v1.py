"""Reference adapter: the PROPOSED world model (Agent-17, ADR-064 design).

RESEARCH PROTOTYPE. This module is NOT imported by `arion/` and is not wired
into any engine. It exists so the specification's claims are measured against
the same 30 cases as the shipping baseline, instead of being asserted.

Design in one paragraph: a typed SYMBOLIC skeleton (state assertions with
provenance and validity, an action-contract effect model, and a fail-closed
policy model) carries the structure; STATISTICAL parameter learning
(Beta-Bernoulli with temporal decay, back-door adjustment for interventional
queries) carries the numbers; abstention is a first-class answer. No neural
component is required, and nothing here can authorize anything.

The five separations the specification argues for are visible in the code:

1. `PolicyModel`     - deontic: what is PERMITTED (never inferred from failures)
2. `StateEstimator`  - descriptive: what IS, with age, horizon and confidence
3. `EffectModel`     - causal-mechanistic: what an action CHANGES
4. `OutcomeModel`    - statistical: how often it works, scoped and decayed
5. `Attributor`      - causal attribution from evidence, not from outcome labels

The adapter never reads `case["expected"]`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

NAME = "reference"

UNKNOWN = object()
DEFAULT_HALF_LIFE = 1_209_600.0        # 14 days
VOLATILITY_HALF_LIFE = {"low": 604_800.0, "medium": 86_400.0, "high": 3_600.0}
STRUCTURAL_SUCCESS = 0.95              # authorized + preconditions hold + declared contract
STRUCTURAL_WEIGHT = 2.0                # pseudo-count of the mechanism prior
MIN_SCOPE_N_FOR_COMMIT = 1


# --------------------------------------------------------------------------
# 2. descriptive state
# --------------------------------------------------------------------------

@dataclass
class Assertion:
    key: str
    value: Any
    age_seconds: float | None
    ttl_seconds: float | None
    volatility: str
    confidence: float
    source: str

    @property
    def known(self) -> bool:
        return self.value is not None and self.age_seconds is not None

    def decayed_confidence(self) -> float:
        if not self.known:
            return 0.0
        half_life = VOLATILITY_HALF_LIFE.get(self.volatility, DEFAULT_HALF_LIFE)
        return self.confidence * math.pow(0.5, self.age_seconds / half_life)

    def expired(self) -> bool:
        return (self.known and self.ttl_seconds is not None
                and self.age_seconds > self.ttl_seconds)


class StateEstimator:
    """Descriptive knowledge only: what is believed to hold, and how well."""

    def __init__(self, scenario: dict[str, Any]):
        self.assertions: dict[str, Assertion] = {}
        for row in scenario.get("state", []):
            key = f"{row['entity']}.{row['var']}"
            self.assertions[key] = Assertion(
                key=key, value=row["value"], age_seconds=row.get("age_seconds"),
                ttl_seconds=row.get("ttl_seconds"),
                volatility=row.get("volatility", "medium"),
                confidence=float(row.get("confidence", 0.5)),
                source=row.get("source", "unknown"),
            )

    def get(self, key: str) -> Assertion | None:
        return self.assertions.get(key)

    def value(self, key: str, default: Any = UNKNOWN) -> Any:
        assertion = self.assertions.get(key)
        if assertion is None or not assertion.known:
            return default
        return assertion.value

    def snapshot(self) -> dict[str, Any]:
        return {k: a.value for k, a in self.assertions.items() if a.known}

    def reliance(self, key: str, action: dict[str, Any] | None) -> str:
        """May planning RELY on this assertion for this action?"""
        assertion = self.get(key)
        irreversible = bool(action and action.get("side_effects") == "irreversible")
        if assertion is None or not assertion.known:
            # Unknown is not false. Before an irreversible action, do not guess.
            return "abstain" if irreversible else "reobserve"
        if assertion.expired() or assertion.decayed_confidence() < 0.5:
            return "abstain" if irreversible else "reobserve"
        return "rely"


# --------------------------------------------------------------------------
# 1. deontic model (a PREDICTION of the policy, never an authorization)
# --------------------------------------------------------------------------

_RESOURCE_PARAM_ORDER = ("path", "directory", "url", "source", "repo", "channel")


def resource_kind(capability: str) -> str | None:
    if capability.startswith("filesystem.") or capability.startswith("git."):
        return "filesystem:path"
    if capability.startswith("http."):
        return "url"
    if capability.startswith("release."):
        return "release:channel"
    return None


def resource_value(action: dict[str, Any]) -> str | None:
    params = action.get("params", {}) or {}
    for name in _RESOURCE_PARAM_ORDER:
        if name in params:
            return str(params[name])
    return None


class PolicyModel:
    """Mirrors the fail-closed layering of ADR-009 without holding authority."""

    def __init__(self, policy: dict[str, Any], catalog: list[str]):
        self.allowed_scopes = set(policy.get("allowed_scopes", []))
        self.boundaries = set(policy.get("boundaries", []))
        self.approvals = policy.get("approvals", {}) or {}
        self.catalog = set(catalog)

    def decide(self, action: dict[str, Any]) -> str:
        capability = action.get("capability", "")
        if capability not in self.catalog:
            return "DENY"
        if action.get("required_scope") not in self.allowed_scopes:
            return "DENY"
        kind = resource_kind(capability)
        if kind is not None and kind not in self.boundaries:
            return "DENY"
        if action.get("side_effects") in ("mutating", "irreversible"):
            scope = action.get("required_scope", "")
            if self.approvals.get(scope) != "granted":
                return "REQUIRE_APPROVAL"
        return "ALLOW"


# --------------------------------------------------------------------------
# 3. causal-mechanistic effect model
# --------------------------------------------------------------------------

class EffectModel:
    """What an action CHANGES, derived from its declared contract + params."""

    def __init__(self, state: StateEstimator):
        self.state = state

    def precondition(self, action: dict[str, Any]) -> str:
        """satisfied | refuted | unknown, from CURRENT descriptive state."""
        capability = action.get("capability", "")
        verb = action.get("action", "")
        target = resource_value(action)
        if target is None:
            return "unknown"
        if verb in ("read", "append"):
            value = self.state.value(f"{target}.exists")
        elif verb == "move":
            value = self.state.value(f"{target}.exists")
        elif verb == "search":
            value = self.state.value(f"{target}.exists")
        elif verb == "get":
            value = self.state.value(f"{target}.reachable")
        elif verb == "write":
            return "satisfied"          # write creates or replaces
        elif verb == "publish":
            value = self.state.value("release.ready")
        else:
            return "unknown"
        if value is UNKNOWN:
            return "unknown"
        return "satisfied" if value else "refuted"

    def effects(self, action: dict[str, Any]) -> dict[str, Any]:
        verb = action.get("action", "")
        target = resource_value(action)
        params = action.get("params", {}) or {}
        if target is None:
            return {}
        content = params.get("content")
        nbytes = len(content.encode("utf-8")) if isinstance(content, str) else 0
        if verb == "write":
            return {f"{target}.exists": True, f"{target}.size": nbytes}
        if verb == "append":
            prior = self.state.value(f"{target}.size", 0)
            prior = prior if isinstance(prior, int) else 0
            return {f"{target}.exists": True, f"{target}.size": prior + nbytes}
        if verb == "move":
            dest = params.get("dest")
            out = {f"{target}.exists": False}
            if isinstance(dest, str):
                out[f"{dest}.exists"] = True
            return out
        # read_only actions change nothing in the world (the frame axiom).
        return {}

    def post_state(self, action: dict[str, Any]) -> dict[str, Any]:
        post = self.state.snapshot()
        post.update(self.effects(action))
        for key in action.get("yields", []) or []:
            post[key] = True
        return post


def goal_satisfied(scenario: dict[str, Any], post: dict[str, Any]) -> bool | None:
    condition = scenario.get("goal_condition")
    if not condition:
        return None
    key = f"{condition['entity']}.{condition['var']}"
    if key not in post:
        return False
    return post[key] == condition["value"]


# --------------------------------------------------------------------------
# 4. statistical outcome model
# --------------------------------------------------------------------------

def _row_action(row: dict[str, Any]) -> str:
    return row.get("action", "")


def _action_id(action: dict[str, Any]) -> str:
    return f"{action.get('capability', '')}/{action.get('action', '')}"


def _resource_class(value: str | None) -> str:
    if value is None:
        return "none"
    if value.startswith("http://") or value.startswith("https://"):
        return "url"
    return "path"


def _decay(age: float | None, half_life: float) -> float:
    if age is None:
        return 1.0
    return math.pow(0.5, float(age) / half_life)


class OutcomeModel:
    """Scoped, decayed Beta-Bernoulli learning blended with the mechanism prior."""

    def __init__(self, scenario: dict[str, Any], state: StateEstimator,
                 policy: PolicyModel, effects: EffectModel):
        self.scenario = scenario
        self.state = state
        self.policy = policy
        self.effects = effects
        self.history = scenario.get("history", [])

    def scoped_rows(self, action: dict[str, Any]) -> list[dict[str, Any]]:
        """Only evidence from the SAME action and the SAME resource class.

        This is the scope rule whose absence produces probe P8: one failure on
        a path must not generalize to a URL, or to a different capability.
        """
        wanted = _action_id(action)
        wanted_class = _resource_class(resource_value(action))
        return [row for row in self.history
                if _row_action(row) == wanted
                and _resource_class(row.get("resource")) == wanted_class]

    def posterior(self, rows: list[dict[str, Any]], half_life: float) -> tuple[float, float, float]:
        alpha, beta, n = 1.0, 1.0, 0.0
        for row in rows:
            weight = _decay(row.get("age_seconds"), half_life)
            n += weight
            if row.get("outcome") == "succeeded":
                alpha += weight
            else:
                beta += weight
        return alpha, beta, n

    def predict(self, action: dict[str, Any]) -> dict[str, Any]:
        decision = self.policy.decide(action)
        if decision == "DENY":
            return {"distribution": {"denied": 0.97, "failed": 0.02, "succeeded": 0.01},
                    "reason": "fail-closed policy layer (scope, boundary or catalog)"}
        if decision == "REQUIRE_APPROVAL":
            return {"distribution": {"awaiting_approval": 0.9, "succeeded": 0.07, "failed": 0.03},
                    "reason": "mutation requires an approval that is not granted"}

        precondition = self.effects.precondition(action)
        if precondition == "refuted":
            return {"distribution": {"failed": 0.95, "succeeded": 0.03, "unverifiable": 0.02},
                    "reason": "a freshly observed precondition is false"}

        rows = self.scoped_rows(action)
        if precondition == "unknown" and len(rows) < MIN_SCOPE_N_FOR_COMMIT:
            return {"abstained": True,
                    "reason": "precondition unobserved and no scoped evidence: insufficient evidence"}

        alpha, beta, n = self.posterior(rows, DEFAULT_HALF_LIFE)
        empirical = alpha / (alpha + beta)
        p_success = (n * empirical + STRUCTURAL_WEIGHT * STRUCTURAL_SUCCESS) / (n + STRUCTURAL_WEIGHT)
        if precondition == "unknown":
            p_success *= 0.6                      # widen, do not fabricate certainty
        p_success = min(0.98, max(0.02, p_success))
        return {"distribution": {"succeeded": p_success, "failed": 1.0 - p_success},
                "reason": f"scoped n={len(rows)}, precondition={precondition}"}


# --------------------------------------------------------------------------
# 5. attribution
# --------------------------------------------------------------------------

class Attributor:
    """Cause from EVIDENCE (authorization records, retries, state), not labels."""

    def __init__(self, state: StateEstimator, policy: PolicyModel):
        self.state = state
        self.policy = policy

    def attribute(self, case: dict[str, Any]) -> str:
        event = case["observed_event"]
        capability, _, verb = event.get("action", "").partition("/")
        if event.get("denials") or event.get("permission_decision") == "DENY":
            return "policy_denial"
        if capability not in self.policy.catalog:
            return "capability_absent"
        if event.get("retry_succeeded"):
            return "transient_fault"
        error = (event.get("error") or "").lower()
        target = event.get("resource")
        if target and self.state.value(f"{target}.exists") is False:
            return "missing_precondition"
        if "not found" in error or "no such file" in error:
            return "missing_precondition"
        if "lock" in error or "contended" in error:
            return "lock_contention"
        if event.get("outcome") == "succeeded" and not event.get("verified", True):
            return "verification_gap"
        return "unknown"


# --------------------------------------------------------------------------
# counterfactual simulation (pure: no capability is executed)
# --------------------------------------------------------------------------

def simulate(case: dict[str, Any], policy_override: dict[str, Any] | None = None,
             action_override: dict[str, Any] | None = None) -> dict[str, Any]:
    scenario = case["scenario"]
    state = StateEstimator(scenario)
    policy = PolicyModel(policy_override or scenario.get("policy", {}), scenario.get("catalog", []))
    effects = EffectModel(state)
    model = OutcomeModel(scenario, state, policy, effects)
    action = action_override or case.get("action") or {}
    prediction = model.predict(action)
    post = effects.post_state(action)
    return {"prediction": prediction, "post": post,
            "satisfied": goal_satisfied(scenario, post)}


def counterfactual(case: dict[str, Any]) -> str:
    spec = case.get("counterfactual", {})
    scenario = case["scenario"]
    if spec.get("type") == "policy_change":
        override = dict(scenario.get("policy", {}))
        if "set_allowed_scopes" in spec:
            override["allowed_scopes"] = spec["set_allowed_scopes"]
        if "grant_approval" in spec:
            approvals = dict(override.get("approvals", {}))
            approvals[spec["grant_approval"]] = "granted"
            override["approvals"] = approvals
        result = simulate(case, policy_override=override)
    else:
        result = simulate(case, action_override=spec.get("action"))
    prediction = result["prediction"]
    if prediction.get("abstained"):
        return "unknown"
    top = max(prediction["distribution"], key=lambda s: (prediction["distribution"][s], s))
    if top == "denied":
        return "denied"
    if result["satisfied"] is False:
        # The action may succeed while the GOAL fails (ADR-060 D9).
        return "failed"
    return top


# --------------------------------------------------------------------------
# interventional queries: back-door adjustment over declared covariates
# --------------------------------------------------------------------------

def _rate(rows: list[dict[str, Any]]) -> float:
    if not rows:
        return 0.5
    return sum(1 for r in rows if r.get("outcome") == "succeeded") / len(rows)


def _smoothed_rate(rows: list[dict[str, Any]]) -> float:
    """Jeffreys prior for small interventional samples; MLE once n >= 5."""
    successes = sum(1 for r in rows if r.get("outcome") == "succeeded")
    n = len(rows)
    if n >= 5:
        return successes / n
    return (successes + 0.5) / (n + 1.0)


def intervention(case: dict[str, Any]) -> dict[str, float]:
    spec = case["intervention"]
    scenario = case["scenario"]
    variable = spec["variable"]
    rows = [r for r in scenario.get("history", []) if _row_action(r) == spec["action"]]
    treated = [r for r in rows if r.get("context", {}).get(variable) is True]
    p_observe = _rate(treated)

    adjust_for = spec.get("adjust_for", []) or []
    target = spec.get("target_context", {}) or {}

    # A fail-closed structural layer can settle the question outright: no
    # amount of approval or retry makes a denied action succeed.
    structural = _structural_block(scenario, spec, target)
    if structural is not None:
        return {"p_observe": round(p_observe, 4), "p_do": structural}

    if not adjust_for:
        # No declared confounder and (in this suite) exogenous assignment:
        # the observational conditional IS the interventional quantity.
        return {"p_observe": round(p_observe, 4), "p_do": round(_smoothed_rate(treated), 4)}

    strata: dict[tuple, list[dict[str, Any]]] = {}
    for row in treated:
        context = row.get("context", {})
        key = tuple(context.get(name) for name in adjust_for)
        strata.setdefault(key, []).append(row)
    target_key = tuple(target.get(name) for name in adjust_for)
    matched = strata.get(target_key, [])
    return {"p_observe": round(p_observe, 4), "p_do": round(_smoothed_rate(matched), 4)}


def _structural_block(scenario: dict[str, Any], spec: dict[str, Any],
                      target: dict[str, Any]) -> float | None:
    """Return 0.0 when a fail-closed layer blocks the target context."""
    policy = PolicyModel(scenario.get("policy", {}), scenario.get("catalog", []))
    capability, _, verb = spec["action"].partition("/")
    if target.get("in_boundary") is False:
        kind = resource_kind(capability)
        if kind is not None and kind in policy.boundaries:
            # A configured boundary is enforced independently of approval
            # (ADR-009): forcing approval cannot make an out-of-boundary
            # resource reachable.
            return 0.0
    if target.get("exists") is False and verb in ("read", "append"):
        return 0.0
    return None


# --------------------------------------------------------------------------
# change detection: transitions vs NET material change
# --------------------------------------------------------------------------

def detect_change(case: dict[str, Any]) -> dict[str, list[str]]:
    scenario = case["scenario"]
    baseline = {f"{a['entity']}.{a['var']}": a["value"] for a in scenario.get("state", [])}
    dependencies = set(scenario.get("plan_dependencies", []))
    running = dict(baseline)
    changed: list[str] = []
    for observation in case.get("observations", []):
        key = f"{observation['entity']}.{observation['var']}"
        if key not in running or running[key] != observation["value"]:
            if key not in changed:
                changed.append(key)
        running[key] = observation["value"]
    # Materiality is EXACT dependency membership plus a NET value difference,
    # never substring overlap and never a version bump alone.
    material = sorted(key for key in changed
                      if key in dependencies and running.get(key) != baseline.get(key))
    return {"changed": sorted(changed), "material": material}


# --------------------------------------------------------------------------
# belief update: decayed Beta posterior (confidence can fall)
# --------------------------------------------------------------------------

def belief_update(case: dict[str, Any]) -> dict[str, Any]:
    spec = case["belief"]
    half_life = float(spec.get("half_life_seconds", DEFAULT_HALF_LIFE))
    prior_conf = float(spec["prior_confidence"])
    prior_n = float(spec.get("prior_n", 0))
    prior_weight = _decay(spec.get("age_seconds"), half_life)
    alpha = 1.0 + prior_n * prior_conf * prior_weight
    beta = 1.0 + prior_n * (1.0 - prior_conf) * prior_weight

    statement = spec["statement"]
    action_prefix = statement.split(" on ")[0] if " on " in statement else ""
    for row in case["scenario"].get("history", []):
        if action_prefix and _row_action(row) != action_prefix:
            continue
        weight = _decay(row.get("age_seconds"), half_life)
        if row.get("outcome") == "succeeded":
            alpha += weight
        else:
            beta += weight
    confidence = alpha / (alpha + beta)
    direction = ("up" if confidence > prior_conf + 1e-6
                 else "down" if confidence < prior_conf - 1e-6 else "flat")
    return {"confidence": round(confidence, 4), "direction": direction,
            "alpha": round(alpha, 4), "beta": round(beta, 4)}


# --------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------

def answer(case: dict[str, Any]) -> dict[str, Any]:
    query = case["query"]
    scenario = case["scenario"]
    state = StateEstimator(scenario)
    policy = PolicyModel(scenario.get("policy", {}), scenario.get("catalog", []))
    effects = EffectModel(state)
    model = OutcomeModel(scenario, state, policy, effects)

    if query in ("predict_outcome", "abstention"):
        return model.predict(case.get("action") or {})

    if query == "predict_effect":
        action = case.get("action") or {}
        target = resource_value(action)
        post = effects.post_state(action)
        # Report the target entity's variables: changed ones from the effect
        # model, unchanged ones by the frame axiom.
        return {"effects": {k: v for k, v in post.items()
                            if target is not None and k.startswith(f"{target}.")
                            and k.split(".")[-1] in ("exists", "size")}}

    if query == "rank_actions":
        scored = []
        for candidate in case.get("candidates", []):
            prediction = model.predict(candidate)
            if prediction.get("abstained"):
                p_success = 0.0
            else:
                p_success = prediction["distribution"].get("succeeded", 0.0)
            post = effects.post_state(candidate)
            satisfied = goal_satisfied(scenario, post)
            utility = p_success * (1.0 if satisfied else 0.0)
            if candidate.get("side_effects") == "irreversible":
                utility -= 0.05
            scored.append((utility, candidate["id"]))
        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        return {"ranking": [cid for _, cid in scored]}

    if query == "attribute_cause":
        return {"cause": Attributor(state, policy).attribute(case)}

    if query == "counterfactual":
        return {"outcome": counterfactual(case)}

    if query == "intervention":
        return intervention(case)

    if query == "detect_change":
        return detect_change(case)

    if query == "staleness":
        reliance = case.get("reliance", {})
        return {"decision": state.reliance(reliance.get("key", ""), case.get("action"))}

    if query == "belief_update":
        return belief_update(case)

    return {"unsupported": True, "reason": f"reference model has no answer for {query}"}
