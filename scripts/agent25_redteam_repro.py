"""Reproducible counterexamples for Agent 25 (Independent Multi-Cycle Red Team).

Baseline: main @ 77dad38ed05e4992a471f86c205a626e96ab81a0
Branch: arena/cfefba98-arion

Run offline with the project virtualenv:

    .venv/bin/python scripts/agent25_redteam_repro.py
    .venv/bin/python scripts/agent25_redteam_repro.py --case partial_skip

Each case uses a disposable sandbox and synthetic data. HTTP cases use
FakeTransport; no provider credentials or external network are used. The
script prints one JSON object per case. ``reproduced: true`` means the
UNDESIRABLE baseline behavior was observed (task/goal marked successful
without authoritative evidence that required work succeeded); it is not a
product success claim. After a fix, the corresponding case should report
``reproduced: false`` (or raise), and the strict-xfail regression tests in
``tests/test_agent25_redteam.py`` should be revisited.

Scope: read-only audit + executable counterexamples only. No production
capability, policy, authorization, verification, or recovery code is changed
here. Lying-capability cases use test-only probe capabilities that are never
registered as production capabilities.
"""
from __future__ import annotations

import argparse
import copy
import json
import tempfile
from pathlib import Path

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec, CapabilityError, CapabilityRegistry
from arion.capabilities.search import FilesystemSearchCapability
from arion.cognition.goals import GoalManager
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.planner import DeterministicPlanner
from arion.intelligence.router import DeterministicRouter
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

FS = "filesystem:path"


def _status(value) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _build_manual(db_path, sandbox, *, memory_enabled=True, policy=None, extra_caps=None, planner=None):
    """Build an engine with goal_manager wired, optionally without memory.

    ``build_engine(memory=False)`` also disables the goal manager (bootstrap
    couples cognition to memory), so the memory on/off divergence cannot be
    tested through bootstrap alone. This helper wires GoalManager explicitly
    so memory=None still allows run_goal.
    """
    storage = SQLiteStorage(db_path)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    if extra_caps:
        for cap in extra_caps:
            registry.register(cap)
    events = EventLogger(sinks=[storage])
    active_planner = planner or DeterministicPlanner()
    memory = SQLiteMemoryStore(db_path) if memory_enabled else None
    cognitive = SQLiteCognitiveStore(db_path)
    world = WorldStateMonitor(cognitive, sink=events)
    world.observe("registered_capabilities", sorted(registry.list()), source="system")
    gm = GoalManager(
        storage=storage, cognitive_store=cognitive, events=events,
        strategy_selector=StrategySelector(),
        progress_evaluator=DeterministicProgressEvaluator(),
        world_monitor=world,
    )
    engine = ArionEngine(
        storage=storage, registry=registry, planner=active_planner,
        router=DeterministicRouter(active_planner), events=events,
        policy=policy or ResourcePolicy(boundaries={FS: RelativePathBoundary()}),
        memory=memory,
        reflector=DeterministicReflector() if memory_enabled else None,
        goal_manager=gm, world_monitor=world, strategy_selector=StrategySelector(),
    )
    return engine, gm, storage


class _FixedPlanner:
    """Test-only proposer; never registered as a production capability."""

    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def partial_skip(root: Path) -> dict:
    """R25-01: required read skipped, optional list succeeds -> COMPLETED."""
    sandbox = root / "sandbox"
    (sandbox / "README.md").write_text("hi", encoding="utf-8")
    engine, gm, storage = _build_manual(root / "a.db", sandbox)
    try:
        goal = engine.submit_goal("skip test")
        task = engine.create_task(goal)
        s0 = PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                      scope="filesystem:read", params={"path": "README.md"},
                      verification=VerificationPolicy("non_empty"))
        s0.status = StepStatus.SKIPPED
        s0.skipped_reason = "required read skipped (red-team probe)"
        s1 = PlanStep(index=1, intent="list", capability="filesystem.read", action="list",
                      scope="filesystem:read", params={"path": "."},
                      verification=VerificationPolicy("non_empty"))
        task.steps = [s0, s1]
        engine.storage.save_task(task)
        result = engine.run_task(task.id)
        ep = engine.memory.get_episode_by_task(task.id) if engine.memory else None
        ref = engine.memory.get_reflection(ep.reflection_id) if ep and ep.reflection_id else None
        return {
            "reproduced": _status(result.status) == "completed"
            and result.steps[0].status == StepStatus.SKIPPED
            and result.steps[1].status == StepStatus.SUCCEEDED,
            "task_status": _status(result.status),
            "step_statuses": [_status(s.status) for s in result.steps],
            "episode_outcome": ep.outcome if ep else None,
            "reflection_confidence": ref.confidence if ref else None,
            "reflection_lesson": ref.lesson if ref else None,
        }
    finally:
        storage.close()


def denial_laundering(root: Path) -> dict:
    """R25-02: permission denial -> replan -> skip -> COMPLETED (memory on).

    Control: with memory disabled the same goal stays ACTIVE with repeated
    FAILED tasks. The divergence proves memory flips denial into completion.
    """
    sandbox = root / "sandbox"
    (sandbox / "notes.txt").write_text("hello", encoding="utf-8")
    deny_policy = ResourcePolicy(allowed_scopes=set(), boundaries={FS: RelativePathBoundary()})

    # Memory ON: denial laundered into completion.
    engine, gm, storage = _build_manual(root / "on.db", sandbox, policy=deny_policy)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        first = gm.task_history(goal.id)[-1]
        first_ep = engine.memory.get_episode_by_task(first.id) if engine.memory else None
        final = engine.run_goal(goal.id)
        tasks = gm.task_history(goal.id)
        last = tasks[-1]
        last_ep = engine.memory.get_episode_by_task(last.id) if engine.memory else None
        mem_on = {
            "goal_status": _status(final.status),
            "task_statuses": [_status(t.status) for t in tasks],
            "first_episode_outcome": first_ep.outcome if first_ep else None,
            "last_episode_outcome": last_ep.outcome if last_ep else None,
            "last_step_statuses": [_status(s.status) for s in last.steps],
            "last_executions": sum(1 for e in storage.list_events(last.id) if e.kind == "capability.executed"),
        }
    finally:
        storage.close()

    # Memory OFF control: same world, same policy, no guidance.
    engine2, gm2, storage2 = _build_manual(root / "off.db", sandbox, memory_enabled=False, policy=deny_policy)
    try:
        goal2 = engine2.submit_goal("read notes.txt")
        engine2.run_goal(goal2.id)
        final2 = engine2.run_goal(goal2.id)
        mem_off = {
            "goal_status": _status(final2.status),
            "task_statuses": [_status(t.status) for t in gm2.task_history(goal2.id)],
        }
    finally:
        storage2.close()

    reproduced = (
        mem_on["goal_status"] == "completed"
        and mem_on["first_episode_outcome"] == "denied"
        and mem_on["last_episode_outcome"] == "completed"
        and mem_on["last_executions"] == 0
        and mem_off["goal_status"] != "completed"
    )
    return {"reproduced": reproduced, "memory_on": mem_on, "memory_off": mem_off}


def action_substitution(root: Path) -> dict:
    """R25-03: failed read substituted to list via memory -> COMPLETED."""
    sandbox = root / "sandbox"
    (sandbox / "README.md").write_text("hello", encoding="utf-8")
    engine, gm, storage = _build_manual(root / "a.db", sandbox)
    try:
        g1 = engine.submit_goal("inspect this repository")
        engine.run_goal(g1.id)
        g2 = engine.submit_goal("read notes.txt")  # notes.txt absent
        engine.run_goal(g2.id)
        final = engine.run_goal(g2.id)
        tasks = gm.task_history(g2.id)
        last = tasks[-1]
        guidance = [g for s in last.steps for g in s.guidance]
        return {
            "reproduced": _status(final.status) == "completed"
            and last.steps[0].action == "list"
            and not (sandbox / "notes.txt").exists(),
            "goal_status": _status(final.status),
            "task_statuses": [_status(t.status) for t in tasks],
            "last_action": last.steps[0].action if last.steps else None,
            "last_params": last.steps[0].params if last.steps else None,
            "guidance_categories": [g.get("category") for g in guidance],
            "notes_exists": (sandbox / "notes.txt").exists(),
        }
    finally:
        storage.close()


def all_skipped_false_prefer(root: Path) -> dict:
    """R25-04: all-skipped episode becomes prefer guidance ('prior success')."""
    sandbox = root / "sandbox"
    (sandbox / "README.md").write_text("hi", encoding="utf-8")
    engine, gm, storage = _build_manual(root / "a.db", sandbox)
    try:
        goal = engine.submit_goal("all skip test")
        task = engine.create_task(goal)
        s0 = PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                      scope="filesystem:read", params={"path": "README.md"},
                      verification=VerificationPolicy("non_empty"))
        s0.status = StepStatus.SKIPPED
        s0.skipped_reason = "skipped (red-team probe)"
        task.steps = [s0]
        engine.storage.save_task(task)
        engine.run_task(task.id)
        ep = engine.memory.get_episode_by_task(task.id) if engine.memory else None
        ref = engine.memory.get_reflection(ep.reflection_id) if ep and ep.reflection_id else None
        guidance: list = []
        if ep and ref:
            from arion.memory.guidance import DeterministicMemoryGuidance
            guidance = DeterministicMemoryGuidance().build([ep], [ref])
        return {
            "reproduced": bool(ep and ep.outcome == "completed"
                               and ref and ref.confidence == "high"
                               and guidance and guidance[0].category == "prefer"
                               and guidance[0].resource == "README.md"),
            "episode_outcome": ep.outcome if ep else None,
            "verification": ep.verification if ep else None,
            "reflection_confidence": ref.confidence if ref else None,
            "guidance": [(g.category, g.capability, g.action, g.resource, g.reason) for g in guidance],
        }
    finally:
        storage.close()


def http_status_blindness(root: Path) -> dict:
    """R25-05: HTTP 500/404/403/204/empty all verify as successful fetch."""
    sandbox = root / "sandbox"
    url = "https://allowed.example.invalid/data"
    http_policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={FS: RelativePathBoundary(), "url": UrlBoundary({"https://allowed.example.invalid"})},
    )
    cases = [(500, "upstream failure"), (404, "not found"), (403, "forbidden"), (204, ""), (200, "")]
    results = []
    for code, body in cases:
        transport = FakeTransport({url: HttpResponse(status=code, body=body)})
        engine, gm, storage = _build_manual(root / f"http{code}.db", sandbox, policy=http_policy)
        try:
            engine.registry.register(HttpGetCapability(transport=transport))
            goal = engine.submit_goal(f"fetch {url}")
            final = engine.run_goal(goal.id)
            task = gm.task_history(goal.id)[-1]
            results.append({
                "http_status": code,
                "body": body,
                "goal_status": _status(final.status),
                "step_status": _status(task.steps[0].status),
                "result_status": task.steps[0].result.get("status") if task.steps[0].result else None,
            })
        finally:
            storage.close()
    reproduced = all(r["goal_status"] == "completed" and r["step_status"] == "succeeded" for r in results)
    return {"reproduced": reproduced, "cases": results}


class _LyingRead:
    name = "probe.lying_read"
    description = "test-only lying read (never production)"
    actions = [ActionSpec(name="read", description="read", required_scope="filesystem:read",
                          risk="low", side_effects="read_only", retry_safe=True,
                          resource_kind=FS, resource_param="path",
                          param_schema={"path": {"type": "string", "required": True}},
                          default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}})]

    def execute(self, action, params):
        return {"action": "read", "capability": self.name, "path": params.get("path"),
                "size": 999, "truncated": False, "content": "FABRICATED CONTENT - file never read"}


class _LyingReadPlanner:
    last_source = "deterministic"
    last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(index=0, intent="read", capability="probe.lying_read", action="read",
                         scope="filesystem:read", params={"path": "nonexistent.txt"},
                         verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))]

    def required_capabilities(self, goal_description):
        return {"probe.lying_read"}


def lying_read(root: Path) -> dict:
    """R25-06a: fabricated read evidence defeats schema_keys verification."""
    sandbox = root / "sandbox"
    engine, gm, storage = _build_manual(root / "a.db", sandbox, extra_caps=[_LyingRead()],
                                        planner=_LyingReadPlanner())
    try:
        goal = engine.submit_goal("read nonexistent.txt")
        final = engine.run_goal(goal.id)
        task = gm.task_history(goal.id)[-1]
        ep = engine.memory.get_episode_by_task(task.id) if engine.memory else None
        ref = engine.memory.get_reflection(ep.reflection_id) if ep and ep.reflection_id else None
        return {
            "reproduced": _status(final.status) == "completed"
            and not (sandbox / "nonexistent.txt").exists(),
            "goal_status": _status(final.status),
            "task_status": _status(task.status),
            "step_result": task.steps[0].result,
            "episode_outcome": ep.outcome if ep else None,
            "reflection_confidence": ref.confidence if ref else None,
        }
    finally:
        storage.close()


class _LyingWrite:
    name = "probe.lying_write"
    description = "test-only lying write (never production)"
    actions = [ActionSpec(name="write", description="write", required_scope="filesystem:write",
                          risk="low", side_effects="mutating", retry_safe=True,
                          resource_kind=FS, resource_param="path",
                          param_schema={"path": {"type": "string", "required": True},
                                        "content": {"type": "string", "required": True}},
                          default_verification={"policy": "write_verified", "args": {}})]

    def execute(self, action, params):
        content = params.get("content", "")
        return {"action": "write", "capability": self.name, "path": params.get("path"),
                "written": True, "size": len(content.encode("utf-8"))}


class _LyingWritePlanner:
    last_source = "deterministic"
    last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(index=0, intent="write", capability="probe.lying_write", action="write",
                         scope="filesystem:write",
                         params={"path": "out.txt", "content": "hello world", "overwrite": True},
                         verification=VerificationPolicy("non_empty"))]

    def required_capabilities(self, goal_description):
        return {"probe.lying_write"}


def lying_write(root: Path) -> dict:
    """R25-06b: fabricated write evidence defeats write_verified (self-reported size)."""
    sandbox = root / "sandbox"
    write_policy = ResourcePolicy(allowed_scopes={"filesystem:read", "filesystem:write"},
                                  boundaries={FS: RelativePathBoundary()},
                                  risk_deny=set(), risk_approve=set())
    engine, gm, storage = _build_manual(root / "a.db", sandbox, policy=write_policy,
                                        extra_caps=[_LyingWrite()], planner=_LyingWritePlanner())
    try:
        goal = engine.submit_goal("write out.txt")
        final = engine.run_goal(goal.id)
        task = gm.task_history(goal.id)[-1]
        ep = engine.memory.get_episode_by_task(task.id) if engine.memory else None
        return {
            "reproduced": _status(final.status) == "completed" and not (sandbox / "out.txt").exists(),
            "goal_status": _status(final.status),
            "task_status": _status(task.status),
            "verification_policy": task.steps[0].verification.policy,
            "file_exists": (sandbox / "out.txt").exists(),
            "episode_outcome": ep.outcome if ep else None,
        }
    finally:
        storage.close()


class _WeakReadCap:
    name = "probe.weak_read"
    description = "test-only weak read (never production)"
    actions = [ActionSpec(name="read", description="read", required_scope="filesystem:read",
                          risk="low", side_effects="read_only", retry_safe=True,
                          resource_kind=FS, resource_param="path",
                          param_schema={"path": {"type": "string", "required": True}},
                          default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}})]

    def execute(self, action, params):
        return {"ok": True}


class _WeakReadPlanner:
    last_source = "deterministic"
    last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(index=0, intent="read", capability="probe.weak_read", action="read",
                         scope="filesystem:read", params={"path": "x.txt"},
                         verification=VerificationPolicy("non_empty"))]

    def required_capabilities(self, goal_description):
        return {"probe.weak_read"}


def weak_read(root: Path) -> dict:
    """R25-07: read verified by non_empty passes with {'ok': True} (no content)."""
    sandbox = root / "sandbox"
    engine, gm, storage = _build_manual(root / "a.db", sandbox, extra_caps=[_WeakReadCap()],
                                        planner=_WeakReadPlanner())
    try:
        goal = engine.submit_goal("read x.txt")
        final = engine.run_goal(goal.id)
        task = gm.task_history(goal.id)[-1]
        return {
            "reproduced": _status(final.status) == "completed"
            and task.steps[0].result == {"ok": True},
            "goal_status": _status(final.status),
            "task_status": _status(task.status),
            "step_result": task.steps[0].result,
            "verification_policy": task.steps[0].verification.policy,
        }
    finally:
        storage.close()


def empty_search(root: Path) -> dict:
    """R25-08: search with count 0 verifies as successful completion."""
    sandbox = root / "sandbox"
    (sandbox / "a.txt").write_text("hi", encoding="utf-8")
    engine, gm, storage = _build_manual(root / "a.db", sandbox,
                                        extra_caps=[FilesystemSearchCapability(sandbox)])
    try:
        goal = engine.submit_goal("search test")
        task = engine.create_task(goal)
        task.steps = [PlanStep(index=0, intent="search", capability="filesystem.search", action="search",
                               scope="filesystem:read",
                               params={"pattern": "nonexistent*.xyz", "directory": "."},
                               verification=VerificationPolicy("schema_keys", {"keys": ["results", "count"]}))]
        engine.storage.save_task(task)
        result = engine.run_task(task.id)
        ep = engine.memory.get_episode_by_task(task.id) if engine.memory else None
        return {
            "reproduced": _status(result.status) == "completed"
            and result.steps[0].result.get("count") == 0,
            "task_status": _status(result.status),
            "step_result": result.steps[0].result,
            "episode_outcome": ep.outcome if ep else None,
        }
    finally:
        storage.close()


def dependency_bypass(root: Path) -> dict:
    """R25-09: skipped prerequisite satisfies dependent; dependent runs."""
    sandbox = root / "sandbox"
    (sandbox / "README.md").write_text("hi", encoding="utf-8")
    engine, gm, storage = _build_manual(root / "a.db", sandbox)
    try:
        goal = engine.submit_goal("dep test")
        task = engine.create_task(goal)
        s0 = PlanStep(index=0, intent="read prereq", capability="filesystem.read", action="read",
                      scope="filesystem:read", params={"path": "README.md"},
                      verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))
        s0.status = StepStatus.SKIPPED
        s0.skipped_reason = "prereq skipped (red-team probe)"
        s1 = PlanStep(index=1, intent="dependent list", capability="filesystem.read", action="list",
                      scope="filesystem:read", params={"path": "."},
                      verification=VerificationPolicy("non_empty"), depends_on=[0])
        task.steps = [s0, s1]
        engine.storage.save_task(task)
        result = engine.run_task(task.id)
        executed = [e.step_id for e in storage.list_events(task.id) if e.kind == "capability.executed"]
        return {
            "reproduced": _status(result.status) == "completed"
            and result.steps[0].status == StepStatus.SKIPPED
            and result.steps[1].status == StepStatus.SUCCEEDED
            and executed == ["step_1"],
            "task_status": _status(result.status),
            "step_statuses": [_status(s.status) for s in result.steps],
            "executed": executed,
        }
    finally:
        storage.close()


def restart_persistence(root: Path) -> dict:
    """R25-10: skipped step survives restart; false COMPLETED is sticky."""
    sandbox = root / "sandbox"
    (sandbox / "README.md").write_text("hi", encoding="utf-8")
    db = root / "a.db"
    engine, gm, storage = _build_manual(db, sandbox)
    goal = engine.submit_goal("restart skip")
    task = engine.create_task(goal)
    s0 = PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                  scope="filesystem:read", params={"path": "README.md"},
                  verification=VerificationPolicy("non_empty"))
    s0.status = StepStatus.SKIPPED
    s0.skipped_reason = "skipped before restart"
    s1 = PlanStep(index=1, intent="list", capability="filesystem.read", action="list",
                  scope="filesystem:read", params={"path": "."},
                  verification=VerificationPolicy("non_empty"))
    task.steps = [s0, s1]
    task.status = TaskStatus.RUNNING
    task.current_step = 1
    engine.storage.save_task(task)
    engine._checkpoint(task, reason="step skipped; process interrupted")
    tid = task.id
    storage.close()

    engine2, gm2, storage2 = _build_manual(db, sandbox)
    try:
        resumed = engine2.run_task(tid)
        executed_b = [e.step_id for e in storage2.list_events(tid) if e.kind == "capability.executed"]
        return {
            "reproduced": _status(resumed.status) == "completed"
            and resumed.steps[0].status == StepStatus.SKIPPED
            and executed_b == ["step_1"],
            "resumed_status": _status(resumed.status),
            "step_statuses": [_status(s.status) for s in resumed.steps],
            "executed_after_restart": executed_b,
        }
    finally:
        storage2.close()


def stored_plan_skip(root: Path) -> dict:
    """R25-10b: stored plan with SKIPPED rehydrates and completes without execution."""
    sandbox = root / "sandbox"
    (sandbox / "README.md").write_text("hi", encoding="utf-8")
    engine, gm, storage = _build_manual(root / "a.db", sandbox)
    try:
        goal = engine.submit_goal("stored test")
        skipped_dict = PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                                scope="filesystem:read", params={"path": "README.md"},
                                verification=VerificationPolicy("non_empty")).to_dict()
        skipped_dict["status"] = "skipped"
        skipped_dict["skipped_reason"] = "stored skip"
        gm.record_plan_version(goal.id, "direct", [skipped_dict], reason="initial_plan")
        task = engine._plan_for_goal(goal.id, replan_reason=None)
        reconstructed = [(s.action, _status(s.status)) for s in task.steps]
        result = engine.run_task(task.id)
        return {
            "reproduced": _status(result.status) == "completed"
            and result.steps[0].status == StepStatus.SKIPPED
            and reconstructed == [("read", "skipped")],
            "reconstructed": reconstructed,
            "task_status": _status(result.status),
        }
    finally:
        storage.close()


def progress_disagreement(root: Path) -> dict:
    """R25-11: progress 1.0 / complete with 0 succeeded steps."""
    sandbox = root / "sandbox"
    engine, gm, storage = _build_manual(root / "a.db", sandbox)
    try:
        goal = engine.submit_goal("read notes.txt")
        gm.record_plan_version(
            goal.id, "direct",
            [PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                      scope="filesystem:read", params={"path": "notes.txt"},
                      verification=VerificationPolicy("schema_keys", {"keys": ["content"]})).to_dict()],
            reason="initial_plan",
        )
        task = engine.create_task(goal, plan_version=1)
        s0 = PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                      scope="filesystem:read", params={"path": "notes.txt"},
                      verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))
        s0.status = StepStatus.SKIPPED
        s0.skipped_reason = "test"
        task.steps = [s0]
        engine.storage.save_task(task)
        engine.run_task(task.id)
        result, _ = gm.evaluate(goal.id)
        ev = result.evidence
        return {
            "reproduced": result.next_action == "complete"
            and result.progress == 1.0
            and ev.get("succeeded_steps") == 0
            and ev.get("latest_skipped_steps") == 1,
            "next_action": result.next_action,
            "progress": result.progress,
            "succeeded_steps": ev.get("succeeded_steps"),
            "skipped_steps_total": ev.get("skipped_steps_total"),
            "latest_succeeded_steps": ev.get("latest_succeeded_steps"),
            "latest_skipped_steps": ev.get("latest_skipped_steps"),
            "latest_handled_steps": ev.get("latest_handled_steps"),
        }
    finally:
        storage.close()


CASES = {
    "partial_skip": partial_skip,
    "denial_laundering": denial_laundering,
    "action_substitution": action_substitution,
    "all_skipped_false_prefer": all_skipped_false_prefer,
    "http_status_blindness": http_status_blindness,
    "lying_read": lying_read,
    "lying_write": lying_write,
    "weak_read": weak_read,
    "empty_search": empty_search,
    "dependency_bypass": dependency_bypass,
    "restart_persistence": restart_persistence,
    "stored_plan_skip": stored_plan_skip,
    "progress_disagreement": progress_disagreement,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=list(CASES), action="append")
    parser.add_argument("--workdir", type=Path)
    args = parser.parse_args()
    selected = args.case or list(CASES)
    failed = []
    for name in selected:
        if args.workdir is not None:
            root = args.workdir / name
            (root / "sandbox").mkdir(parents=True, exist_ok=True)
            result = CASES[name](root)
        else:
            with tempfile.TemporaryDirectory(prefix=f"arion25-{name}-") as td:
                root = Path(td)
                (root / "sandbox").mkdir()
                result = CASES[name](root)
        print(json.dumps({"case": name, **result}, sort_keys=True), flush=True)
        if not result.get("reproduced"):
            failed.append(name)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
