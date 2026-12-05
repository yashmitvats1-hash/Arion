"""Round 2.1 case matrix: canonical execution outcomes through the REAL engine.

Twelve cases, each driven twice - memory ON and memory OFF - through the real
``ArionEngine``, the real SQLite memory / cognition stores, the real reflector,
deriver and guidance transform, with a REAL process restart between phase 1 and
phase 2 and a follow-up plan after the restart.

OBSERVATION ONLY. Nothing in this file asserts; the permanent assertions live
in ``tests/``. The point of the matrix is the before/after evidence table: for
every case it records the durable task record, the step outcomes, the episode,
the guidance, the beliefs, the recovery records and what the NEXT plan did.

The only test doubles are the capability under test (``probe.tool``), the
resource boundary and the scripted planner - the same kind of doubles the
learning benchmark uses. Authorization, verification, memory, reflection,
belief derivation, guidance transformation, recovery fencing and persistence
are the production code paths of the ref under test.

The scripted planner applies memory guidance exactly as the production
planners do, and passes ``goal_description`` when the ref's
``apply_guidance_to_steps`` accepts it (it does on ``arena/851b650e-arion``).

Usage::

    .venv/bin/python -m research.integration.run_round2_case_matrix \
        --out research/results/round2_case_matrix.json

Refs default to the baseline and the agent-6 branch.
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
DEFAULT_REFS = ["8e490ef", "origin/arena/851b650e-arion"]
SCOPE = "probe:invoke"
KIND = "probe:res"

# ---------------------------------------------------------------------------
# Case definitions
# ---------------------------------------------------------------------------
# plan: goal text -> [(action, target | None), ...]
# world: behaviors {"action:target": behaviour}, denied [targets], effects {}


def _p(*steps: tuple[str, str | None]) -> list[tuple[str, str | None]]:
    return list(steps)


CASES: list[dict[str, Any]] = [
    {
        "id": "C01",
        "title": "every required step skipped by memory guidance",
        "states": ["SKIPPED"],
        "plans": {"probe alpha": _p(("act", "alpha"), ("check", None))},
        "world": {"behaviors": {"act:alpha": "fail"}},
        "phase1": [{"goal": "probe alpha"}, {"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "C02",
        "title": "one required step skipped, another succeeded (partial completion)",
        "states": ["SKIPPED", "SUCCEEDED"],
        "plans": {"probe alpha beta": _p(("act", "alpha"), ("act", "beta"), ("check", None))},
        "world": {"behaviors": {"act:beta": "fail"}},
        "phase1": [{"goal": "probe alpha beta"}, {"goal": "probe alpha beta"}],
        "phase2": [{"goal": "probe alpha beta"}],
    },
    {
        "id": "C03",
        "title": "goal names the resource; memory substitutes another one",
        "states": ["SKIPPED", "SUCCEEDED"],
        "plans": {"probe beta": _p(("act", "beta")), "probe alpha": _p(("act", "alpha"))},
        "world": {"behaviors": {"act:alpha": "fail"}},
        "phase1": [{"goal": "probe beta"}, {"goal": "probe alpha"}, {"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "C04",
        "title": "denied step is skipped on the next attempt (retry laundering)",
        "states": ["DENIED", "SKIPPED"],
        "plans": {"probe alpha": _p(("act", "alpha"), ("check", None))},
        "world": {"denied": ["alpha"]},
        "phase1": [{"goal": "probe alpha"}, {"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "C05",
        "title": "execution failure is recorded as a policy denial in the belief layer",
        "states": ["FAILED"],
        "plans": {"probe alpha": _p(("act", "alpha"))},
        "world": {"behaviors": {"act:alpha": "fail"}},
        "phase1": [{"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "C06",
        "title": "verification failure after a successful capability call",
        "states": ["FAILED"],
        "plans": {"probe alpha": _p(("act", "alpha"))},
        "world": {"behaviors": {"act:alpha": "empty"}},
        "phase1": [{"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "C07",
        "title": "capability reports success, intended effect did not occur (unverifiable)",
        "states": ["UNVERIFIABLE"],
        "plans": {"probe alpha": _p(("act", "alpha"))},
        "world": {"behaviors": {"act:alpha": "lie"}},
        "phase1": [{"goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "C08",
        "title": "non-idempotent mutation interrupted after its side effect (in doubt)",
        "states": ["IN_DOUBT"],
        "plans": {"mutate alpha": _p(("mutate", "alpha"))},
        "world": {"behaviors": {"mutate:alpha": "mutate_in_doubt"}},
        "phase1": [{"goal": "mutate alpha", "same_goal": True},
                   {"goal": "mutate alpha", "same_goal": True}],
        "phase2": [{"goal": "mutate alpha", "same_goal": True}],
    },
    {
        "id": "C09",
        "title": "steps that were never dispatched (not run)",
        "states": ["NOT_RUN", "FAILED"],
        "plans": {"probe alpha beta": _p(("act", "alpha"), ("act", "beta"), ("check", None))},
        "world": {"behaviors": {"act:alpha": "fail"}},
        "phase1": [{"goal": "probe alpha beta"}],
        "phase2": [{"goal": "probe alpha beta"}],
    },
    {
        "id": "C10",
        "title": "crash between the terminal task write and the learning pass, then restart",
        "states": ["SKIPPED"],
        "plans": {"probe alpha": _p(("act", "alpha"), ("check", None))},
        "world": {"behaviors": {"act:alpha": "fail"}},
        "phase1": [{"goal": "probe alpha"}, {"goal": "probe alpha"},
                   {"crash_drop_episode_of_last_task": True}],
        "phase2": [{"catch_up": True}, {"goal": "probe alpha"}],
    },
    {
        "id": "C11",
        "title": "a later failure contradicts an earlier success (correction)",
        "states": ["SUCCEEDED", "FAILED"],
        "plans": {"probe alpha": _p(("act", "alpha"))},
        "world": {"behaviors": {"act:alpha": "ok"}},
        "phase1": [{"goal": "probe alpha"},
                   {"set": {"behaviors": {"act:alpha": "fail"}}, "goal": "probe alpha"}],
        "phase2": [{"goal": "probe alpha"}],
    },
    {
        "id": "C12",
        "title": "positive memory must not bypass a live authorization denial",
        "states": ["DENIED", "SUCCEEDED"],
        "plans": {"probe alpha": _p(("act", "alpha")), "probe beta": _p(("act", "beta"))},
        "world": {"behaviors": {}},
        "phase1": [{"goal": "probe beta"},
                   {"set": {"denied": ["alpha", "beta"]}, "goal": "probe alpha"},
                   {"goal": "probe beta"}],
        "phase2": [{"goal": "probe beta"}],
    },
]

CASE_BY_ID = {c["id"]: c for c in CASES}


# ---------------------------------------------------------------------------
# Inner process: one case, one arm, one phase
# ---------------------------------------------------------------------------


def _run_inner(case_id: str, arm: str, phase: int, work: Path, out: Path) -> int:
    from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
    from arion.cognition.deriver import DeterministicBeliefDeriver
    from arion.cognition.state import CognitiveState
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.cognition.world_state import WorldStateMonitor
    from arion.intelligence.router import DeterministicRouter
    from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param
    from arion.memory.reflector import DeterministicReflector
    from arion.memory.store import SQLiteMemoryStore
    from arion.observability.events import EventLogger
    from arion.orchestration.authz import ResourcePolicy
    from arion.orchestration.engine import ArionEngine
    from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy
    from arion.state.store import SQLiteStorage

    case = CASE_BY_ID[case_id]
    memory_on = arm == "memory_on"
    world_path = work / "world.json"
    world = json.loads(world_path.read_text()) if world_path.exists() else {
        "behaviors": dict(case["world"].get("behaviors", {})),
        "denied": list(case["world"].get("denied", [])),
        "effects": {},
        "goal_id": None,
        "task_ids": [],
    }

    class ProbeCapability:
        name = "probe.tool"
        description = "Deterministic probe capability for the round-2 outcome case matrix."
        actions = [
            ActionSpec(
                name="act", description="Mark a target as handled.",
                required_scope=SCOPE, risk="low", side_effects="read_only",
                reversible=True, idempotent=True, retry_safe=True,
                resource_kind=KIND, resource_param="target",
                param_schema={"target": {"type": "string", "required": True}},
                default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}},
            ),
            ActionSpec(
                name="check", description="Independent check step.",
                required_scope=SCOPE, risk="low", side_effects="read_only",
                reversible=True, idempotent=True, retry_safe=True,
                param_schema={"stage": {"type": "string", "required": True}},
                default_verification={"policy": "schema_keys", "args": {"keys": ["ok", "verdict"]}},
            ),
            ActionSpec(
                name="mutate", description="Non-idempotent mutation of a target.",
                required_scope=SCOPE, risk="low", side_effects="mutating",
                reversible=False, idempotent=False, retry_safe=False,
                resource_kind=KIND, resource_param="target",
                param_schema={"target": {"type": "string", "required": True}},
                default_verification={"policy": "schema_keys", "args": {"keys": ["ok"]}},
            ),
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            if action == "check":
                return {"ok": True, "verdict": "pass"}
            target = params.get("target")
            behaviour = world["behaviors"].get(f"{action}:{target}", "ok")
            if behaviour == "ok":
                world["effects"][str(target)] = True
                return {"ok": True, "target": target}
            if behaviour == "fail":
                raise CapabilityError(f"{target} failed")
            if behaviour == "empty":
                return {}
            if behaviour == "lie":
                # reports success; the intended effect does NOT happen
                return {"ok": True, "target": target}
            if behaviour == "mutate_in_doubt":
                world["effects"][str(target)] = True
                raise CapabilityError(f"{target} mutation interrupted after its side effect")
            raise CapabilityError(f"unknown probe behaviour {behaviour!r}")

    class ProbeBoundary:
        def allows(self, resource: str) -> bool:
            return resource not in set(world.get("denied", []))

    class ScriptedPlanner:
        """Fixed plan per goal text; applies memory guidance like production."""

        def __init__(self) -> None:
            self.last_transformation = None
            self.last_source = "deterministic"
            self.last_guidance: list[Any] = []
            self.goal_description_passed: bool | None = None

        def required_capabilities(self, goal_description: str) -> set[str]:
            return {"probe.tool"}

        def plan(self, goal_description: str, task_id: str, registry, context=None):
            steps = []
            for i, (action, target) in enumerate(case["plans"][goal_description]):
                params: dict[str, Any] = {"stage": "s0"} if action == "check" else {"target": target}
                steps.append(PlanStep(
                    index=i, intent=f"{action} {target or ''}".strip(),
                    capability="probe.tool", action=action, scope=SCOPE, params=params,
                    verification=VerificationPolicy("non_empty"),
                ))
            self.last_guidance = list(getattr(context, "guidance", []) or []) if context is not None else []
            self.last_transformation = None
            if context is not None and getattr(context, "guidance", None):
                kwargs: dict[str, Any] = dict(
                    resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                    action_meta_resolver=lambda c, a: registry.action_spec(c, a),
                )
                if "goal_description" in inspect.signature(apply_guidance_to_steps).parameters:
                    kwargs["goal_description"] = goal_description
                    self.goal_description_passed = True
                else:
                    self.goal_description_passed = False
                transformation = apply_guidance_to_steps(steps, context.guidance, **kwargs)
                self.last_transformation = transformation
                steps = transformation.transformed
            return steps

    db = work / "case.db"
    storage = SQLiteStorage(db)
    registry = CapabilityRegistry()
    registry.register(ProbeCapability())
    events = EventLogger(sinks=[storage])
    planner = ScriptedPlanner()
    kwargs: dict[str, Any] = dict(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events,
        policy=ResourcePolicy(allowed_scopes={SCOPE}, boundaries={KIND: ProbeBoundary()}),
    )
    memory = cognitive = None
    if memory_on:
        memory = SQLiteMemoryStore(db)
        cognitive = SQLiteCognitiveStore(db)
        world_monitor = WorldStateMonitor(cognitive, sink=events)
        world_monitor.observe("registered_capabilities", sorted(registry.list()), source="system")
        kwargs.update(
            memory=memory, reflector=DeterministicReflector(),
            cognition=CognitiveState(memory, cognitive, DeterministicBeliefDeriver()),
            belief_deriver=DeterministicBeliefDeriver(), world_monitor=world_monitor,
        )
    engine = ArionEngine(**kwargs)

    def guidance_rows() -> list[dict[str, Any]]:
        return [{
            "category": g.category, "capability": g.capability, "action": g.action,
            "resource": g.resource, "strategy": g.strategy, "reason": g.reason,
            "episode_id": g.episode_id, "importance": g.importance,
        } for g in planner.last_guidance]

    def observe(task, goal_text: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        evs = engine.storage.list_events(task.id)
        kinds = [e.kind for e in evs]
        episode = None
        if memory is not None:
            ep = memory.get_episode_by_task(task.id)
            if ep is not None:
                episode = {
                    "episode_id": ep.episode_id, "outcome": ep.outcome,
                    "importance": ep.importance, "verification": ep.verification,
                    "failures": ep.failures, "authorization": ep.authorization,
                    "recovery": ep.recovery, "tags": ep.tags,
                    "plan": [(s.get("action"), s.get("status")) for s in ep.plan_summary],
                    "resources": [(r.get("action"), r.get("resource"), r.get("status")) for r in ep.resources],
                }
        beliefs = []
        if cognitive is not None:
            beliefs = [{
                "category": b.category, "statement": b.statement,
                "confidence": b.confidence, "importance": b.importance,
                "provenance": b.provenance,
            } for b in cognitive.list_beliefs(limit=200)]
        recoveries = []
        if engine.recovery_store is not None:
            try:
                recoveries = [{
                    "recovery_id": r.recovery_id, "task_id": r.task_id, "goal_id": r.goal_id,
                    "step_index": r.step_index, "action": r.action, "resource": r.resource,
                    "status": r.status.value if hasattr(r.status, "value") else str(r.status),
                    "reason": r.reason,
                } for r in engine.recovery_store.list_recoveries(goal_id=task.goal_id)]
            except Exception as exc:  # observation only
                recoveries = [{"error": repr(exc)}]
        decisions = []
        if planner.last_transformation is not None:
            decisions = [{
                k: d.get(k) for k in ("step_index", "category", "capability", "action",
                                      "resource", "episode_id", "reason", "substitution_refused")
            } for d in planner.last_transformation.decisions]
        row = {
            "goal": goal_text,
            "task_id": task.id,
            "task_status": task.status.value,
            "task_error": task.error,
            "steps": [{
                "index": s.index, "action": s.action, "target": s.params.get("target"),
                "status": s.status.value, "attempts": s.attempts, "error": s.error,
                "skipped_reason": s.skipped_reason,
                "verification": s.verification.policy if s.verification else None,
            } for s in task.steps],
            "events": sorted(set(kinds)),
            "denied": any(k in ("permission.denied", "approval.denied") for k in kinds),
            "verification_failed": "verification.failed" in kinds,
            "recovery_required": "recovery.required" in kinds or "mutation.requires_recovery" in kinds,
            "guidance": guidance_rows(),
            "plan_decisions": decisions,
            "episode": episode,
            "beliefs": beliefs,
            "recoveries": recoveries,
            "effects": dict(world["effects"]),
            "goal_description_passed": planner.goal_description_passed,
        }
        if extra:
            row.update(extra)
        return row

    cycles: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    steps = case["phase1"] if phase == 1 else case["phase2"]
    for spec in steps:
        if "set" in spec:
            for key, value in spec["set"].items():
                if key == "behaviors":
                    world["behaviors"].update(value)
                else:
                    world[key] = value
            notes.append({"world_update": spec["set"]})
        if spec.get("crash_drop_episode_of_last_task"):
            # simulate a crash between the durable terminal task write and the
            # learning pass: drop the episode row (and its reflection link).
            last_task_id = world["task_ids"][-1]
            dropped = 0
            if memory is not None:
                cur = memory._conn.execute(
                    "DELETE FROM episodic_memories WHERE task_id=?", (last_task_id,))
                dropped = cur.rowcount
                memory._conn.commit()
            notes.append({"crash_drop_episode_of_last_task": last_task_id, "rows": dropped})
        if spec.get("catch_up"):
            learned = engine.learn_from_terminal_tasks(limit=500) if memory is not None else 0
            rebuilt = None
            if memory is not None:
                ep = memory.get_episode_by_task(world["task_ids"][-1])
                if ep is not None:
                    rebuilt = {"episode_id": ep.episode_id, "outcome": ep.outcome,
                               "verification": ep.verification,
                               "plan": [(s.get("action"), s.get("status")) for s in ep.plan_summary]}
            notes.append({"catch_up_learned": learned, "rebuilt_episode": rebuilt})
        if "goal" not in spec:
            continue
        goal_text = spec["goal"]
        if spec.get("same_goal"):
            if world.get("goal_id") is None:
                goal = engine.submit_goal(goal_text)
                world["goal_id"] = goal.id
            goal = engine.storage.load_goal(world["goal_id"])
            task = engine.create_task(goal)
            engine.run_task(task.id)
            task = engine.storage.load_task(task.id)
        else:
            task = engine.execute_goal(goal_text)
        world["task_ids"].append(task.id)
        cycles.append(observe(task, goal_text))

    knowledge: dict[str, Any] = {}
    if memory is not None:
        knowledge["episodes"] = [{
            "episode_id": e.episode_id, "task_id": e.task_id, "outcome": e.outcome,
            "importance": e.importance, "goal": e.goal,
            "plan": [(s.get("action"), s.get("status")) for s in e.plan_summary],
            "verification": e.verification,
        } for e in memory.search_episodes(__import__("arion.memory.models", fromlist=["EpisodeFilter"]).EpisodeFilter(limit=200))]
        knowledge["beliefs"] = [{
            "category": b.category, "statement": b.statement, "confidence": b.confidence,
            "importance": b.importance,
        } for b in cognitive.list_beliefs(limit=200)]

    out.write_text(json.dumps({"case": case_id, "arm": arm, "phase": phase,
                               "cycles": cycles, "notes": notes, "knowledge": knowledge},
                              indent=1, default=str))
    world_path.write_text(json.dumps(world, indent=1))
    try:
        engine.shutdown(timeout=5.0)
    except Exception:
        pass
    for obj in (memory, cognitive, storage):
        try:
            if obj is not None:
                obj.close()
        except Exception:
            pass
    return 0


# ---------------------------------------------------------------------------
# Outer process: extraction, subprocess phases, derived findings
# ---------------------------------------------------------------------------


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, check=True,
                          capture_output=True, text=True).stdout


def _extract(ref: str, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(["git", "archive", "--format=tar", ref], cwd=REPO,
                          check=True, capture_output=True)
    with tarfile.open(fileobj=__import__("io").BytesIO(proc.stdout)) as tar:
        if sys.version_info >= (3, 12):
            tar.extractall(dest, filter="data")
        else:
            tar.extractall(dest)


def _phase(ref_dir: Path, python: str, case_id: str, arm: str, phase: int,
           work: Path, out: Path) -> dict[str, Any]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [python, "-m", "research.integration.run_round2_case_matrix", "--inner",
         "--case", case_id, "--arm", arm, "--phase", str(phase),
         "--work", str(work), "--out", str(out)],
        cwd=ref_dir, capture_output=True, text=True, env=env)
    if proc.returncode != 0 or not out.exists():
        return {"error": (proc.stderr or proc.stdout)[-1500:]}
    return json.loads(out.read_text())


def _derive(case: dict[str, Any], ph1: dict[str, Any], ph2: dict[str, Any]) -> dict[str, Any]:
    cycles = list(ph1.get("cycles", [])) + list(ph2.get("cycles", []))
    f: dict[str, Any] = {}

    def skipped_targets(c):
        return {s["target"] for s in c["steps"] if s["status"] == "skipped"}

    def _res(statement: str) -> str | None:
        m = re.search(r"on '([^']*)'", statement)
        return m.group(1) if m else None

    # attribute every observed belief to the episode it was derived from
    ep_info: dict[str, dict[str, Any]] = {}
    for c in cycles:
        if c["episode"]:
            ep_info[c["episode"]["episode_id"]] = {
                "denied": c["denied"], "effects": c["effects"],
                "outcome": c["episode"]["outcome"], "plan": c["episode"]["plan"],
                "recovery": c["recovery_required"],
            }
    sourced: list[tuple[dict[str, Any], str]] = []
    for c in cycles:
        for b in c["beliefs"]:
            for eid in (b.get("provenance") or {}).get("episode_ids", []):
                if eid in ep_info:
                    sourced.append((b, eid))

    f["record_completed_with_skipped_step"] = any(
        c["task_status"] == "completed" and skipped_targets(c) for c in cycles)
    f["record_completed_with_zero_executed_steps"] = any(
        c["task_status"] == "completed"
        and all(s["status"] == "skipped" for s in c["steps"]) for c in cycles)
    f["record_completed_without_effect"] = any(
        c["task_status"] == "completed"
        and c["goal"].split()[-1] in ("alpha", "beta")
        and not c["effects"].get(c["goal"].split()[-1])
        for c in cycles)
    f["episode_completed_with_skipped_step"] = any(
        c["episode"] and c["episode"]["outcome"] == "completed" and skipped_targets(c)
        for c in cycles)
    f["episode_failed_with_skipped_step"] = any(
        c["episode"] and c["episode"]["outcome"] == "failed" and skipped_targets(c)
        for c in cycles)
    f["prefer_names_a_skipped_resource"] = any(
        g["category"] == "prefer" and g["resource"] in skipped_targets(c)
        for c in cycles for g in c["guidance"])
    f["prefer_names_an_unexecuted_target"] = any(
        g["category"] == "prefer" and not c["effects"].get(g["resource"])
        for c in cycles for g in c["guidance"])
    f["belief_achievable_without_effect"] = any(
        "achievable" in b["statement"] and _res(b["statement"]) is not None
        and not ep_info[eid]["effects"].get(_res(b["statement"]))
        for b, eid in sourced)
    f["belief_achievable_from_skipped_episode"] = any(
        "achievable" in b["statement"]
        and any(st == "skipped" for _, st in ep_info[eid]["plan"])
        for b, eid in sourced)
    f["belief_achievable_from_non_success_episode"] = any(
        "achievable" in b["statement"] and ep_info[eid]["outcome"] not in ("completed", "recovered")
        for b, eid in sourced)
    f["belief_permission_without_denial"] = any(
        "not permitted by current policy" in b["statement"] and not ep_info[eid]["denied"]
        for b, eid in sourced)
    f["belief_permission_from_denial"] = any(
        "not permitted by current policy" in b["statement"] and ep_info[eid]["denied"]
        for b, eid in sourced)
    f["episode_unverifiable_list_empty"] = all(
        not (c["episode"] or {}).get("verification", {}).get("unverifiable")
        for c in cycles if c["episode"])
    f["goal_named_resource_substituted"] = any(
        c["goal"].split()[-1] in ("alpha", "beta")
        and any(d.get("category") in ("resource_substitution", "action_substitution")
                for d in c["plan_decisions"])
        for c in cycles)
    f["goal_named_resource_skipped"] = any(
        any(d.get("substitution_refused") for d in c["plan_decisions"]) for c in cycles)
    f["in_doubt_recovery_open"] = any(
        any(r.get("status") == "required" for r in c["recoveries"]) for c in cycles)
    mutate_attempts = [s["attempts"] for c in cycles for s in c["steps"] if s["action"] == "mutate"]
    f["in_doubt_step_never_retried"] = (
        all(a <= 1 for a in mutate_attempts) if mutate_attempts else None)
    f["in_doubt_fenced_on_next_attempt"] = any(
        c["task_status"] == "failed" and "mutation recovery required" in (c["task_error"] or "")
        and all(s["attempts"] == 0 for s in c["steps"]) for c in cycles)
    f["in_doubt_episode_recorded_as_failed"] = any(
        c["episode"] and c["episode"]["outcome"] == "failed" and c["recovery_required"]
        for c in cycles)
    f["in_doubt_belief_permission_without_denial"] = any(
        "not permitted by current policy" in b["statement"] and ep_info[eid]["recovery"]
        and not ep_info[eid]["denied"] for b, eid in sourced)
    f["in_doubt_failure_category"] = next(
        (c["episode"]["failures"][0].get("category") for c in cycles
         if c["episode"] and c["recovery_required"] and c["episode"]["failures"]), None)
    f["not_run_left_pending"] = any(
        any(s["status"] == "pending" for s in c["steps"]) and c["task_status"] == "failed"
        for c in cycles)
    f["not_run_absent_from_episode_verification"] = all(
        "not_run" not in (c["episode"] or {}).get("verification", {})
        for c in cycles if c["episode"])
    f["verification_failure_category"] = next(
        (c["episode"]["failures"][0].get("category") for c in cycles
         if c["episode"] and c["verification_failed"] and c["episode"]["failures"]), None)
    if case["id"] == "C11":
        f["contradiction_prefer_and_avoid"] = any(
            any(g["category"] == "prefer" and g["resource"] == "alpha" for g in c["guidance"])
            and any(g["category"] == "avoid" and g["resource"] == "alpha" for g in c["guidance"])
            for c in cycles)
        f["contradiction_both_beliefs_retained"] = any(
            any("achievable" in b["statement"] and "'alpha'" in b["statement"] for b in c["beliefs"])
            and any("not permitted" in b["statement"] and "'alpha'" in b["statement"] for b in c["beliefs"])
            for c in cycles)
        f["contradiction_step_skipped"] = any(
            "alpha" in skipped_targets(c) for c in cycles)
    if case["id"] == "C12":
        prefer_beta = [c for c in cycles if c["goal"] == "probe beta" and any(
            g["category"] == "prefer" and g["resource"] == "beta" for g in c["guidance"])
            and not all(s["status"] == "skipped" for s in c["steps"])]
        f["prefer_did_not_bypass_denial"] = (
            all(c["task_status"] == "failed" and c["denied"] for c in prefer_beta)
            if prefer_beta else None)
    catch = [n for n in ph2.get("notes", []) if "catch_up_learned" in n]
    if catch:
        rebuilt = catch[0].get("rebuilt_episode") or {}
        f["catch_up_rebuilt_episode_outcome"] = rebuilt.get("outcome")
        f["catch_up_minted_success_for_skipped"] = (
            rebuilt.get("outcome") == "completed"
            and any(st == "skipped" for _, st in rebuilt.get("plan", [])))
    f["restart_preserved_episode_count"] = len(ph2.get("knowledge", {}).get("episodes", []))
    f["restart_follow_up_skipped"] = any(
        skipped_targets(c) for c in ph2.get("cycles", []))
    return f


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inner", action="store_true")
    ap.add_argument("--case")
    ap.add_argument("--arm")
    ap.add_argument("--phase", type=int)
    ap.add_argument("--work")
    ap.add_argument("--out")
    ap.add_argument("--refs", nargs="*", default=DEFAULT_REFS)
    ap.add_argument("--cases", nargs="*", default=[c["id"] for c in CASES])
    ap.add_argument("--result", default=str(REPO / "research/results/round2_case_matrix.json"))
    ap.add_argument("--python", default=str(REPO / ".venv/bin/python"))
    args = ap.parse_args()

    if args.inner:
        return _run_inner(args.case, args.arm, args.phase, Path(args.work), Path(args.out))

    results: dict[str, Any] = {}
    for ref in args.refs:
        with tempfile.TemporaryDirectory(prefix="arion-round2-") as tmp:
            ref_dir = Path(tmp) / "repo"
            _extract(ref, ref_dir)
            shutil.copytree(REPO / "research", ref_dir / "research",
                            ignore=shutil.ignore_patterns("results", "__pycache__"))
            entry: dict[str, Any] = {
                "commit": _git("rev-parse", "--short", ref).strip(),
                "subject": _git("log", "-1", "--format=%s", ref).strip(),
                "cases": {},
            }
            for case_id in args.cases:
                case = CASE_BY_ID[case_id]
                per_arm: dict[str, Any] = {}
                for arm in ("memory_on", "memory_off"):
                    work = Path(tmp) / f"{case_id}-{arm}"
                    work.mkdir(parents=True, exist_ok=True)
                    p1 = _phase(ref_dir, args.python, case_id, arm, 1, work, work / "phase1.json")
                    p2 = _phase(ref_dir, args.python, case_id, arm, 2, work, work / "phase2.json")
                    if "error" in p1 or "error" in p2:
                        per_arm[arm] = {"error": p1.get("error") or p2.get("error")}
                        continue
                    per_arm[arm] = {"phase1": p1, "phase2": p2,
                                    "findings": _derive(case, p1, p2)}
                entry["cases"][case_id] = {"title": case["title"], "states": case["states"],
                                           "arms": per_arm}
                flags = per_arm.get("memory_on", {}).get("findings", {})
                true_flags = sorted(k for k, v in flags.items() if v is True)
                print(f"{ref:32s} {case_id} {case['title'][:58]:58s} {true_flags}")
            results[ref] = entry
    Path(args.result).write_text(json.dumps(results, indent=1, default=str))
    print("wrote", args.result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
