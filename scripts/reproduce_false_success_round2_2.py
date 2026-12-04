#!/usr/bin/env python3
"""Round 2.2 — independent reproduction of the false-success loop.

Runs the REAL composition (engine + SQLite state + memory + cognition) and
prints one deterministic verdict per case, so the SAME script can be executed
against the pre-fix baseline and against the fixed tree:

    # before (baseline commit, in a throwaway worktree)
    git worktree add /tmp/arion-before 8e490eff
    python3 /tmp/arion-before/scripts/reproduce_false_success_round2_2.py --repo /tmp/arion-before

    # after (this branch)
    python3 scripts/reproduce_false_success_round2_2.py --repo .

Verdicts:
    FALSE_SUCCESS  the defect reproduces (invalid work became success/knowledge)
    SAFE           the canonical contract holds

Exit code is the number of FALSE_SUCCESS verdicts (0 = contract holds).
The script uses only the public API available on BOTH revisions, so it cannot
accidentally depend on the fix it is measuring.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path


def _bootstrap(repo: str) -> None:
    sys.path.insert(0, str(Path(repo).resolve()))


def _engine(db_path: Path, sandbox: Path, *, memory: bool = True,
            scopes=None, transport=None):
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.http import HttpGetCapability
    from arion.capabilities.registry import CapabilityRegistry
    from arion.intelligence.planner import DeterministicPlanner
    from arion.intelligence.router import DeterministicRouter
    from arion.memory.reflector import DeterministicReflector
    from arion.memory.store import SQLiteMemoryStore
    from arion.observability.events import EventLogger
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
    from arion.orchestration.engine import ArionEngine
    from arion.state.store import SQLiteStorage

    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    if transport is not None:
        registry.register(HttpGetCapability(
            transport=transport, allowed_origins={"https://allowed.example.com"}))
    events = EventLogger(sinks=[storage])
    planner = DeterministicPlanner()
    mem = SQLiteMemoryStore(db_path) if memory else None
    boundaries = {"filesystem:path": RelativePathBoundary()}
    if transport is not None:
        from arion.capabilities.http import UrlBoundary

        boundaries["url"] = UrlBoundary({"https://allowed.example.com"})
    policy = ResourcePolicy(allowed_scopes=scopes, boundaries=boundaries)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner,
        router=DeterministicRouter(planner), events=events, policy=policy,
        memory=mem, reflector=DeterministicReflector() if memory else None,
    )
    return engine, storage, mem, registry


def _step(index, path="README.md", action="read", verification="non_empty",
          capability="filesystem.read", scope="filesystem:read", **kw):
    from arion.state.models import PlanStep, VerificationPolicy
    return PlanStep(
        index=index, intent=f"s{index}", capability=capability, action=action,
        scope=scope, params={"path": path},
        verification=VerificationPolicy(verification) if verification else None,
        **kw,
    )


def _task_with(engine, steps, description="repro"):
    goal = engine.submit_goal(description)
    task = engine.create_task(goal)
    task.steps = steps
    engine.storage.save_task(task)
    return goal, task


def _knowledge(engine, task_id):
    """(episode, reflection, guidance, beliefs) as the learning layer sees it."""
    from arion.cognition.deriver import DeterministicBeliefDeriver
    from arion.memory.guidance import DeterministicMemoryGuidance

    ep = engine.memory.get_episode_by_task(task_id)
    if ep is None:
        return None, None, [], []
    ref = engine.memory.get_reflection(ep.reflection_id) if ep.reflection_id else None
    guidance = DeterministicMemoryGuidance().build([ep], [ref] if ref else [])
    beliefs = DeterministicBeliefDeriver().derive([ep], [ref] if ref else [], guidance)
    return ep, ref, guidance, beliefs


def _positive(guidance, beliefs) -> list[str]:
    out = []
    for g in guidance:
        if g.category == "prefer":
            out.append(f"prefer:{g.resource}")
    for b in beliefs:
        if "is achievable" in b.statement:
            out.append(f"achievable:{b.statement[:60]}")
    return out


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


# --------------------------------------------------------------------------- #
# 1. All required steps skipped.
# --------------------------------------------------------------------------- #
@case
def case01_all_skipped(sandbox, tmp, memory=True):
    from arion.state.models import StepStatus, TaskStatus
    engine, storage, mem, _ = _engine(tmp / "c1.db", sandbox, memory=memory)
    step = _step(0)
    step.status = StepStatus.SKIPPED
    step.skipped_reason = "no safe alternative per memory guidance"
    goal, task = _task_with(engine, [step])
    result = engine.run_task(task.id)
    ep, ref, guidance, beliefs = _knowledge(engine, task.id)
    positive = _positive(guidance, beliefs)
    false = (result.status == TaskStatus.COMPLETED) or bool(positive)
    storage.close()
    return {
        "task_status": result.status.value,
        "episode_outcome": getattr(ep, "outcome", None),
        "positive_knowledge": positive,
        "detail": "all REQUIRED steps skipped",
    }, false


# --------------------------------------------------------------------------- #
# 2. Some required steps skipped.
# --------------------------------------------------------------------------- #
@case
def case02_partial_skip(sandbox, tmp, memory=True):
    from arion.state.models import StepStatus, TaskStatus
    engine, storage, mem, _ = _engine(tmp / "c2.db", sandbox, memory=memory)
    skipped = _step(0)
    skipped.status = StepStatus.SKIPPED
    skipped.skipped_reason = "skipped by guidance"
    ran = _step(1, action="list", path=".")
    goal, task = _task_with(engine, [skipped, ran])
    result = engine.run_task(task.id)
    ep, ref, guidance, beliefs = _knowledge(engine, task.id)
    positive = _positive(guidance, beliefs)
    false = (result.status == TaskStatus.COMPLETED) or bool(positive)
    storage.close()
    return {
        "task_status": result.status.value,
        "episode_outcome": getattr(ep, "outcome", None),
        "positive_knowledge": positive,
        "detail": "1 of 2 required steps skipped",
    }, false


# --------------------------------------------------------------------------- #
# 3. HTTP 500 with a syntactically valid body.
# --------------------------------------------------------------------------- #
@case
def case03_http_500(sandbox, tmp, memory=True):
    from arion.capabilities.http import FakeTransport, HttpResponse
    from arion.state.models import StepStatus
    routes = {"https://allowed.example.com/boom": HttpResponse(
        status=500, headers={"content-type": "application/json"},
        body='{"error":"boom","status":500}')}
    engine, storage, mem, _ = _engine(
        tmp / "c3.db", sandbox, memory=memory,
        scopes={"filesystem:read", "http:get"}, transport=FakeTransport(routes))
    from arion.state.models import PlanStep, VerificationPolicy
    step = PlanStep(index=0, intent="fetch", capability="http.get", action="get",
                    scope="http:get", params={"url": "https://allowed.example.com/boom"},
                    verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}))
    goal, task = _task_with(engine, [step], description="fetch json")
    result = engine.run_task(task.id)
    ep, ref, guidance, beliefs = _knowledge(engine, task.id)
    positive = _positive(guidance, beliefs)
    false = result.steps[0].status == StepStatus.SUCCEEDED or bool(positive)
    storage.close()
    return {
        "step_status": result.steps[0].status.value,
        "positive_knowledge": positive,
        "detail": "HTTP 500 with JSON body passes schema_keys",
    }, false


# --------------------------------------------------------------------------- #
# 4. Unverifiable outcome.
# --------------------------------------------------------------------------- #
@case
def case04_unverifiable(sandbox, tmp, memory=True):
    from arion.memory.lifecycle import build_episode_from_task
    from arion.memory.reflector import DeterministicReflector
    from arion.state.models import StepStatus, Task, TaskStatus
    from arion.cognition.deriver import DeterministicBeliefDeriver
    from arion.memory.guidance import DeterministicMemoryGuidance
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.filesystem import FilesystemReadCapability

    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    task = Task(id="t_u", goal_id="g_u", description="unverified", status=TaskStatus.COMPLETED)
    step = _step(0, verification=None)
    step.status = StepStatus.SUCCEEDED
    task.steps = [step]
    episode = build_episode_from_task(task, [], registry=registry)
    reflection = DeterministicReflector().reflect(episode)
    guidance = DeterministicMemoryGuidance().build([episode], [reflection])
    beliefs = DeterministicBeliefDeriver().derive([episode], [reflection], guidance)
    positive = _positive(guidance, beliefs)
    false = episode.outcome == "completed" or bool(positive)
    return {
        "episode_outcome": episode.outcome,
        "unverifiable": episode.verification.get("unverifiable"),
        "positive_knowledge": positive,
        "detail": "executed, nothing verified it",
    }, false


# --------------------------------------------------------------------------- #
# 5. Multi-cycle: failure -> replan -> skip -> "done"?
# --------------------------------------------------------------------------- #
@case
def case05_multi_cycle_fail_then_skip(sandbox, tmp, memory=True):
    """Two cycles: attempt 1 fails; attempt 2 replans and SKIPS the same
    required work. Does the GOAL report completion?"""
    from arion.cognition.goals import GoalManager
    from arion.cognition.progress import DeterministicProgressEvaluator
    from arion.cognition.store import SQLiteCognitiveStore
    from arion.cognition.strategy import StrategySelector
    from arion.cognition.world_state import WorldStateMonitor
    from arion.observability.events import EventLogger
    from arion.state.models import StepStatus, TaskStatus
    from arion.state.store import SQLiteStorage

    db = tmp / "c5.db"
    storage = SQLiteStorage(db)
    cog = SQLiteCognitiveStore(db)
    events = EventLogger(sinks=[storage])
    wm = WorldStateMonitor(cog, sink=events)
    gm = GoalManager(storage=storage, cognitive_store=cog, events=events,
                     strategy_selector=StrategySelector(),
                     progress_evaluator=DeterministicProgressEvaluator(),
                     world_monitor=wm)
    goal = gm.create_goal("multi cycle repro")
    gm.record_plan_version(goal.id, "direct",
                           [{"index": 0, "capability": "filesystem.read", "action": "read"}],
                           reason="initial_plan")
    # cycle 1: failed
    t1 = _task_with.__self__ if False else None  # noqa: F841 (keep flake quiet)
    from arion.state.models import Task
    failed = Task(id="t_f", goal_id=goal.id, description="x",
                  status=TaskStatus.FAILED, plan_version=1)
    failed_step = _step(0)
    failed_step.status = StepStatus.FAILED
    failed_step.error = "binary file"
    failed.steps = [failed_step]
    storage.save_task(failed)
    # cycle 2: replanned, required step SKIPPED
    gm.record_plan_version(goal.id, "avoid_known_failures",
                           [{"index": 0, "capability": "filesystem.read", "action": "read"}],
                           reason="replan_task_failed")
    skipped = Task(id="t_s", goal_id=goal.id, description="x",
                   status=TaskStatus.COMPLETED, plan_version=2)
    skipped_step = _step(0)
    skipped_step.status = StepStatus.SKIPPED
    skipped_step.skipped_reason = "no safe alternative"
    skipped.steps = [skipped_step]
    storage.save_task(skipped)
    result, final = gm.evaluate(goal.id)
    false = result.next_action == "complete" or final.status_value == "completed"
    storage.close()
    return {
        "next_action": result.next_action,
        "progress": round(result.progress, 3),
        "goal_status": final.status_value,
        "detail": "failure -> replan -> required step skipped -> goal claim",
    }, false


# --------------------------------------------------------------------------- #
# 6. Conflicting terminal outcomes across repeated attempts.
# --------------------------------------------------------------------------- #
@case
def case06_conflicting_outcomes(sandbox, tmp, memory=True):
    from arion.cognition.deriver import DeterministicBeliefDeriver
    from arion.memory.guidance import DeterministicMemoryGuidance
    engine, storage, mem, _ = _engine(tmp / "c6.db", sandbox, memory=memory)
    g1, t1 = _task_with(engine, [_step(0, path="README.md")], description="read README.md")
    engine.run_task(t1.id)
    (sandbox / "README.md").unlink()
    g2, t2 = _task_with(engine, [_step(0, path="README.md")], description="read README.md again")
    engine.run_task(t2.id)
    ep1 = mem.get_episode_by_task(t1.id)
    ep2 = mem.get_episode_by_task(t2.id)
    r1 = mem.get_reflection(ep1.reflection_id) if ep1.reflection_id else None
    r2 = mem.get_reflection(ep2.reflection_id) if ep2.reflection_id else None
    guidance = DeterministicMemoryGuidance().build([ep1, ep2], [r1, r2])
    beliefs = DeterministicBeliefDeriver().derive([ep1, ep2], [r1, r2], guidance)
    kinds = {b.statement.split(" ")[-1] if False else ("achievable" if "is achievable" in b.statement
             else "not_permitted" if "not permitted" in b.statement else "other")
             for b in beliefs}
    contradictory = "achievable" in kinds and "not_permitted" in kinds
    prefer = [x for x in guidance if x.category == "prefer"]
    avoid = [x for x in guidance if x.category == "avoid"]
    storage.close()
    return {
        "belief_kinds": sorted(kinds),
        "contradictory_active_beliefs": contradictory,
        "guidance": {"prefer": len(prefer), "avoid": len(avoid)},
        "detail": "same resource succeeded then failed",
    }, contradictory


# --------------------------------------------------------------------------- #
# 7. Poisoned positive guidance influencing later planning.
# --------------------------------------------------------------------------- #
@case
def case07_poisoned_guidance(sandbox, tmp, memory=True):
    from arion.capabilities.registry import CapabilityRegistry
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.memory.guidance import (DeterministicMemoryGuidance, apply_guidance_to_steps)
    engine, storage, mem, registry = _engine(tmp / "c7.db", sandbox, memory=memory)
    # Poison: an episode that claims success for a resource that never ran.
    from arion.state.models import StepStatus
    step = _step(0, path="poison.txt")
    step.status = StepStatus.SKIPPED
    goal, task = _task_with(engine, [step], description="poison")
    engine.run_task(task.id)
    guidance = DeterministicMemoryGuidance().build(
        engine.memory.list_recent(limit=10),
        engine.memory.list_recent_reflections(limit=10))
    from arion.state.models import PlanStep, VerificationPolicy
    candidate = PlanStep(index=0, intent="read", capability="filesystem.read",
                         action="read", scope="filesystem:read",
                         params={"path": "poison.txt"},
                         verification=VerificationPolicy("non_empty"))
    transformed = apply_guidance_to_steps(
        [candidate], guidance,
        resource_param_resolver=lambda c, a: "path",
        action_meta_resolver=lambda c, a: registry.action_spec(c, a))
    poisoned = any(g.category == "prefer" for g in guidance)
    # Reuse would show up as an explicit preference/reuse recommendation.
    reuse = any("Reuse a similar plan" in (g.recommendation or "") for g in guidance)
    storage.close()
    return {
        "prefer_guidance_for_unexecuted_resource": poisoned,
        "reuse_recommended": reuse,
        "transform_decisions": [d.get("category") for d in transformed.decisions],
        "detail": "skipped work must not become reusable 'prior success'",
    }, poisoned


# --------------------------------------------------------------------------- #
# 8. Memory disabled vs enabled.
# --------------------------------------------------------------------------- #
@case
def case08_memory_disabled(sandbox, tmp, memory=False):
    from arion.state.models import StepStatus, TaskStatus
    engine, storage, mem, _ = _engine(tmp / "c8.db", sandbox, memory=False)
    step = _step(0)
    step.status = StepStatus.SKIPPED
    goal, task = _task_with(engine, [step])
    result = engine.run_task(task.id)
    false = result.status == TaskStatus.COMPLETED
    storage.close()
    return {
        "task_status": result.status.value,
        "memory_enabled": False,
        "detail": "no memory attached; outcome truth must still hold",
    }, false


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".", help="checkout to import arion from")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    _bootstrap(args.repo)

    failures = 0
    rows = []
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for index, fn in enumerate(CASES, start=1):
            sandbox = root / f"sandbox{index}"
            sandbox.mkdir(parents=True, exist_ok=True)
            (sandbox / "README.md").write_text("# readme\nhello\n")
            (sandbox / "notes.txt").write_text("notes\n")
            details, false = fn(sandbox, root)
            failures += int(false)
            rows.append({
                "case": index,
                "name": fn.__name__,
                "verdict": "FALSE_SUCCESS" if false else "SAFE",
                **details,
            })
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(f"CASE {row['case']} {row['name']}: {row['verdict']}")
            payload = {k: v for k, v in row.items() if k not in ("case", "name", "verdict")}
            print("    " + json.dumps(payload, sort_keys=True))
        print(f"\n{failures} false-success verdict(s) out of {len(rows)} cases")
    return failures


if __name__ == "__main__":
    raise SystemExit(main())
