"""Baseline adapter: Arion AS IT IS TODAY, driven through its real components.

This adapter imports the shipped runtime and calls the real code paths:

  SQLiteCognitiveStore      beliefs, environment facts, persistence claim
  WorldStateMonitor         observation, change detection, staleness listing
  DeterministicReflector    episode -> reflection
  DeterministicMemoryGuidance / build_guidance_for_episode
  DeterministicBeliefDeriver experience -> beliefs
  StrategySelector          strategy selection
  GoalManager               _relevant_world_changes (the materiality filter)

It adds NO capability that Arion lacks. Where the runtime has no seam for a
question, it returns {"unsupported": True} and says which seam is missing.
That is the point of the baseline: the gap is measured, not asserted.

Deliberate fidelity choices (each one mirrors shipping behaviour):

* belief confidence comes from the real deriver/reflector mapping, not from a
  hand-tuned number;
* `predict_outcome` reads the ACTIVE BELIEF TEXT, because that is the only
  outcome-shaped knowledge Arion stores;
* `staleness` always answers "rely": `stale_facts()` exists but is called only
  by the CLI, never by planning or execution (audit probe P7);
* `belief_update` uses the real persistence claim, so the monotone-confidence
  behaviour is reproduced rather than described (audit probe P3);
* `attribute_cause` uses the real deriver, so an execution failure is
  attributed to policy exactly as it is in production (audit probe P4).
"""

from __future__ import annotations

import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.goals import GoalManager
from arion.cognition.models import EnvironmentFact
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.memory.guidance import build_guidance_for_episode
from arion.memory.models import Episode
from arion.memory.reflector import DeterministicReflector
from arion.state.models import Goal, new_id
from arion.state.store import SQLiteStorage

NAME = "baseline"

_MISSING_SEAMS = {
    "predict_effect": "no action-effect model: ActionSpec declares side_effects but nothing derives a post-state",
    "rank_actions": "StrategySelector chooses a strategy name, not an action; no candidate-action scorer exists",
    "counterfactual": "no simulate/do seam for actions (only scheduler capacity dry-runs exist, ADR-030)",
    "intervention": "no distinction between observational and interventional evidence anywhere in cognition",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _fact_key(entity: str, var: str) -> str:
    """Benchmark key -> the key Arion actually uses.

    The capability catalog is observed by bootstrap under the literal key
    `registered_capabilities`; every other fact keeps the benchmark's
    `entity.var` spelling, which is what a resource watcher would pass to
    `WorldStateMonitor.observe`.
    """
    if (entity, var) == ("registered", "capabilities"):
        return "registered_capabilities"
    return f"{entity}.{var}"


def _episode_from_row(row: dict[str, Any], index: int) -> Episode:
    """Map a benchmark history row onto the real Episode contract."""
    capability, _, action = row["action"].partition("/")
    resource = row.get("resource", ".")
    outcome = {"succeeded": "completed", "failed": "failed",
               "denied": "denied", "awaiting_approval": "failed",
               "unverifiable": "completed"}.get(row["outcome"], "failed")
    succeeded = outcome == "completed"
    entry = {
        "step": 0, "capability": capability, "action": action,
        "resource_kind": "url" if capability.startswith("http") else "filesystem:path",
        "resource": resource, "resource_fingerprint": f"fp-{resource}",
        "resource_redacted": False,
        "status": "succeeded" if succeeded else "failed",
    }
    denials = []
    if outcome == "denied":
        denials = [{"scope": f"{capability.split('.')[0]}:write", "resource": resource,
                    "reason": "not permitted by current policy"}]
    return Episode(
        episode_id=new_id("ep"),
        goal=f"{action} {resource}",
        outcome=outcome,
        task_id=new_id("task"),
        plan_summary=[{"index": 0, "intent": action, "capability": capability,
                       "action": action, "status": entry["status"], "params_keys": []}],
        actions=[{"capability": capability, "action": action,
                  "status": entry["status"], "attempts": 1}],
        resources=[entry],
        verification={"passed": [0] if succeeded else [],
                      "failed": [] if succeeded else [0],
                      "policies": {"0": "non_empty"}, "unverifiable": []},
        failures=[] if succeeded or outcome == "denied" else [
            {"step": 0, "capability": capability, "action": action,
             "error": row.get("error", "execution failed"), "category": "execution"}
        ],
        authorization={"denials": denials, "approvals_required": False},
        recovery={"resumed": False, "plan_only_resume": False},
        tags=[capability, f"outcome:{outcome}"],
        importance=0.7,
    )


class _Stack:
    """One real Arion cognitive stack, populated from a benchmark scenario."""

    def __init__(self, case: dict[str, Any], root: Path, load_history: bool = True):
        self.case = case
        self.scenario = case["scenario"]
        self.store = SQLiteCognitiveStore(root / "cognition.db")
        self.storage = SQLiteStorage(root / "state.db")
        self.monitor = WorldStateMonitor(self.store)
        self.reflector = DeterministicReflector()
        self.deriver = DeterministicBeliefDeriver()
        self.selector = StrategySelector()
        self.goals = GoalManager(
            storage=self.storage, cognitive_store=self.store, events=None,
            strategy_selector=self.selector,
            progress_evaluator=DeterministicProgressEvaluator(),
            world_monitor=self.monitor,
        )
        self._load_state()
        self.guidance = self._load_history() if load_history else []

    def _load_state(self) -> None:
        now = _now()
        for assertion in self.scenario.get("state", []):
            age = assertion.get("age_seconds")
            observed = None if age is None else (now - timedelta(seconds=age)).isoformat()
            self.store.record_environment_fact(EnvironmentFact(
                fact_id=new_id("fact"),
                key=_fact_key(assertion["entity"], assertion["var"]),
                value=assertion["value"],
                source=assertion.get("source", "system"),
                version=1, observed_at=observed,
            ))

    def _load_history(self) -> list:
        guidance = []
        for index, row in enumerate(self.scenario.get("history", [])):
            episode = _episode_from_row(row, index)
            reflection = self.reflector.reflect(episode)
            entry = build_guidance_for_episode(episode, reflection)
            if entry is not None:
                guidance.append(entry)
            for belief in self.deriver.derive([episode], [reflection], [entry] if entry else []):
                self.store.persist_belief(belief)
        return guidance

    def beliefs_for(self, capability: str, action: str) -> list:
        prefix = f"{capability}/{action} on "
        return [b for b in self.store.list_beliefs(limit=200)
                if b.statement.startswith(prefix)]

    def close(self) -> None:
        self.store.close()
        self.storage.close()


def _predict_outcome(stack: _Stack, case: dict[str, Any]) -> dict[str, Any]:
    action = case.get("action") or {}
    beliefs = stack.beliefs_for(action.get("capability", ""), action.get("action", ""))
    forbidden = [b for b in beliefs if "not permitted" in b.statement]
    achievable = [b for b in beliefs if "is achievable" in b.statement]
    if forbidden:
        conf = max(b.confidence for b in forbidden)
        rest = (1.0 - conf) / 2.0
        return {"distribution": {"denied": conf, "failed": rest, "succeeded": rest},
                "explanation": "active belief says the action is not permitted by current policy"}
    if achievable:
        conf = max(b.confidence for b in achievable)
        return {"distribution": {"succeeded": conf, "failed": 1.0 - conf},
                "explanation": "active belief says the action is achievable"}
    # No belief: the deriver's neutral default confidence is 0.5.
    return {"distribution": {"succeeded": 0.5, "failed": 0.3, "denied": 0.2},
            "explanation": "no belief about this action; neutral default"}


def _attribute_cause(stack: _Stack, case: dict[str, Any]) -> dict[str, Any]:
    event = case["observed_event"]
    row = {"action": event["action"], "resource": event.get("resource", "."),
           "outcome": event["outcome"], "error": event.get("error", "")}
    episode = _episode_from_row(row, 0)
    reflection = stack.reflector.reflect(episode)
    entry = build_guidance_for_episode(episode, reflection)
    beliefs = stack.deriver.derive([episode], [reflection], [entry] if entry else [])
    for belief in beliefs:
        if "not permitted" in belief.statement:
            return {"cause": "policy_denial", "explanation": belief.statement}
    return {"cause": "unknown", "explanation": "no causal attribution seam"}


def _detect_change(stack: _Stack, case: dict[str, Any]) -> dict[str, Any]:
    """Real WorldStateMonitor + the real GoalManager materiality filter."""
    benchmark_key = {
        _fact_key(a["entity"], a["var"]): f"{a['entity']}.{a['var']}"
        for a in case["scenario"].get("state", [])
    }
    # The goal and its plan exist BEFORE the world changes, exactly as in the
    # real loop: changed_since() is measured from the goal's last evaluation.
    goal = Goal(id=new_id("goal"), description=case["scenario"].get("goal", ""))
    goal_id = goal.id
    stack.storage.save_goal(goal)
    plan_text = case["scenario"].get("plan_text", "")
    stack.store.record_goal_plan(
        goal_id=goal_id, plan_version=1, strategy="direct",
        plan_summary=[{"intent": plan_text, "capability": "", "action": ""}],
        reason="benchmark",
    )
    changed: list[str] = []
    for observation in case.get("observations", []):
        key = _fact_key(observation["entity"], observation["var"])
        change = stack.monitor.observe(key, observation["value"],
                                       source=observation.get("source", "system"))
        if change is not None:
            label = benchmark_key.get(key, key)
            if label not in changed:
                changed.append(label)
    persisted = stack.storage.load_goal(goal_id)
    relevant = stack.goals._relevant_world_changes(persisted)
    material = sorted({benchmark_key.get(c.key, c.key) for c in relevant})
    return {"changed": sorted(changed), "material": material,
            "explanation": "WorldStateMonitor.observe + GoalManager._relevant_world_changes"}


def _belief_update(stack: _Stack, case: dict[str, Any]) -> dict[str, Any]:
    from arion.cognition.models import Belief

    spec = case["belief"]
    statement = spec["statement"]
    prior = Belief(belief_id=new_id("belief"), category="semantic",
                   statement=statement, confidence=float(spec["prior_confidence"]),
                   importance=0.7)
    stack.store.persist_belief(prior)
    before = max((b.confidence for b in stack.store.list_beliefs(limit=200)
                  if b.statement == statement), default=float(spec["prior_confidence"]))
    # Re-derive from the scenario history through the real persistence claim.
    for index, row in enumerate(case["scenario"].get("history", [])):
        episode = _episode_from_row(row, index)
        reflection = stack.reflector.reflect(episode)
        entry = build_guidance_for_episode(episode, reflection)
        for belief in stack.deriver.derive([episode], [reflection], [entry] if entry else []):
            stack.store.persist_belief(belief)
    after = max((b.confidence for b in stack.store.list_beliefs(limit=200)
                 if b.statement == statement), default=before)
    direction = "up" if after > before + 1e-9 else "down" if after < before - 1e-9 else "flat"
    return {"confidence": round(after, 4), "direction": direction,
            "explanation": "real SQLiteCognitiveStore.persist_belief claim"}


def answer(case: dict[str, Any]) -> dict[str, Any]:
    query = case["query"]
    if query in _MISSING_SEAMS:
        return {"unsupported": True, "reason": _MISSING_SEAMS[query]}
    with tempfile.TemporaryDirectory(prefix="arion-wm-bench-") as tmp:
        # belief_update seeds its own prior, so the history must not already
        # have been folded in - otherwise the "before" reading is contaminated.
        stack = _Stack(case, Path(tmp), load_history=(query != "belief_update"))
        try:
            if query in ("predict_outcome", "abstention"):
                # Arion has no abstention seam: it always answers.
                return _predict_outcome(stack, case)
            if query == "attribute_cause":
                return _attribute_cause(stack, case)
            if query == "detect_change":
                return _detect_change(stack, case)
            if query == "staleness":
                # current_state() carries no age/validity marker and no
                # planning path consults stale_facts(): reliance is unconditional.
                return {"decision": "rely",
                        "explanation": "current_state() has no staleness gate"}
            if query == "belief_update":
                return _belief_update(stack, case)
            return {"unsupported": True, "reason": f"no seam for {query}"}
        finally:
            stack.close()
