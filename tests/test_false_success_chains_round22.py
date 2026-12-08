"""ROUND 2.2 — Agent 15 red team: multi-cycle false-success chains.

Round 2.1 measured single-cycle and two-cycle defects. This file attacks the
**fixed** system with longer chains, because the round-2.1 fix inspects only the
CURRENT task's steps:

    arion/memory/lifecycle.py :: episode_outcome_for
        if task.status == COMPLETED:
            if skipped_steps_of(task) or unverifiable_steps_of(task):
                return "failed"

That predicate is scoped to one task. A chain that moves the unachieved work
OUT of the current task — by replanning, by recovery, or by a pre-existing
positive memory — is not covered by it. These tests hunt exactly that.

------------------------------------------------------------------------------
Chains
------------------------------------------------------------------------------
CH-01  fail  -> replan that DROPS the failed required step -> "completed"
CH-02  skip  -> replan that DROPS the skipped required step
CH-03  deny  -> replan narrower (control: expected to hold)
CH-04  unverifiable -> replan narrower
CH-05  shape-only verification accepts an error-shaped body (single cycle)
CH-06  crash -> IN_DOUBT -> operator acknowledgement -> re-run
CH-07  poisoned positive guidance steers a LATER goal
CH-08  restart preserves a laundered success
CH-09  memory-disabled control on the same chain
CH-10  three-hop: fail -> skip -> narrow

------------------------------------------------------------------------------
Ground truth
------------------------------------------------------------------------------
Never the engine's own report. `objective_met` is computed from the sandbox
filesystem, from whether the required action actually dispatched, or from the
scripted transport's real response.

------------------------------------------------------------------------------
Safety
------------------------------------------------------------------------------
Local only. Private tempfile sandbox and DB per chain. FakeTransport only.
Scripted routers only — no provider contacted. Capabilities declared
per-instance; shipped class-level ActionSpec metadata is never mutated.

These are ordinary assertions, never xfail. RED means an open counterexample.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec
from arion.intelligence.errors import ModelPlanError
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema
from arion.memory.models import Episode, EpisodeFilter
from arion.orchestration.authz import (
    AutoApproveHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import StepStatus, new_id

pytestmark = pytest.mark.r22chain

FS = "filesystem:path"
POSITIVE = {"completed", "succeeded", "recovered"}
PERMISSION_PHRASE = "not permitted by current policy"


# ---------------------------------------------------------------------------
# lab
# ---------------------------------------------------------------------------


class _Lab:
    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="arion-r22-"))
        self.sandbox = self.root / "repo"
        self.sandbox.mkdir()
        self.db = self.root / "state.db"
        (self.sandbox / "README.md").write_text("# lab\n", encoding="utf-8")
        (self.sandbox / "report.txt").write_text("numbers\n", encoding="utf-8")
        self._engines: list[Any] = []

    def engine(self, **kw: Any):
        kw.setdefault("db_path", str(self.db))
        kw.setdefault("sandbox_root", str(self.sandbox))
        eng = build_engine(**kw)
        self._engines.append(eng)
        return eng

    def read(self, rel: str) -> str | None:
        p = self.sandbox / rel
        return p.read_text(encoding="utf-8") if p.exists() else None

    def close_all(self) -> None:
        for eng in reversed(self._engines):
            try:
                eng.close()
            except Exception:
                pass
        self._engines.clear()

    def destroy(self) -> None:
        self.close_all()
        shutil.rmtree(self.root, ignore_errors=True)


class _Seq:
    """Returns a DIFFERENT plan per cycle; repeats the last one when exhausted.

    This is the multi-cycle attacker primitive: cycle N's plan need not contain
    cycle N-1's required work.
    """

    def __init__(self, plans: list[dict[str, Any]]) -> None:
        self.plans = list(plans)
        self.i = 0
        self.contexts: list[dict[str, Any]] = []

    def generate(self, prompt: str, **kw: Any) -> str:
        return "{}"

    def plan_structured(self, goal: str, capabilities: list[dict[str, Any]],
                        context: dict[str, Any]) -> PlanSchema:
        self.contexts.append(context)
        if self.i >= len(self.plans):
            raise ModelPlanError("scripted router exhausted")
        item = self.plans[min(self.i, len(self.plans) - 1)]
        self.i += 1
        return PlanSchema.from_dict(item)


def _plan(steps: list[dict[str, Any]]) -> dict[str, Any]:
    return {"version": PLAN_SCHEMA_VERSION, "intent": "scripted", "steps": steps}


def _st(cap: str, action: str, params: dict[str, Any], *, policy: str = "non_empty",
        args: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"intent": "step", "capability": cap, "action": action, "params": params,
            "verification": {"policy": policy, "args": args or {}}}


def _read_step(path: str) -> dict[str, Any]:
    return _st("filesystem.read", "read", {"path": path},
               policy="schema_keys", args={"keys": ["content"]})


def _cosmetic_step() -> dict[str, Any]:
    """A step that always succeeds and achieves nothing substantive."""
    return _st("filesystem.read", "list", {"path": "."})


def _ro_policy() -> ResourcePolicy:
    return ResourcePolicy(allowed_scopes={"filesystem:read"},
                          boundaries={FS: RelativePathBoundary()})


def _rw_policy() -> ResourcePolicy:
    return ResourcePolicy(allowed_scopes={"filesystem:read", "filesystem:write"},
                          boundaries={FS: RelativePathBoundary()},
                          risk_deny=set(), risk_approve=set())


class _ErrBody:
    """Returns an error-shaped observation that `non_empty` accepts."""

    name = "lab.errbody"
    description = "Local simulation: error-shaped observation, truthy result."

    def __init__(self) -> None:
        self.calls = 0
        self.actions = [ActionSpec(
            name="probe", description="Probe (simulation).",
            required_scope="filesystem:read", risk="low", side_effects="read_only",
            resource_kind=FS, resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "non_empty"},
        )]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        return {"error": "upstream denied", "detail": "no data"}


class _CrashWrite:
    """Applies a partial effect, then dies: an IN_DOUBT mutation."""

    name = "lab.crashwrite"
    description = "Local simulation: partial write then process death."

    def __init__(self, root: Path) -> None:
        self.root = root
        self.calls: list[dict[str, Any]] = []
        self.actions = [ActionSpec(
            name="write", description="Partial write then die (simulation).",
            required_scope="filesystem:write", risk="high", side_effects="mutating",
            reversible=False, idempotent=False, retry_safe=False,
            resource_kind=FS, resource_param="path",
            param_schema={"path": {"type": "string", "required": True},
                          "content": {"type": "string", "required": True}},
            default_verification={"policy": "write_verified", "args": {}},
        )]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(dict(params))
        (self.root / params["path"]).write_text("PARTIAL", encoding="utf-8")
        raise RuntimeError("simulated process death mid-write")


def _plant_positive(memory: Any, *, goal: str, resource: str,
                    capability: str = "filesystem.read", action: str = "read") -> Episode:
    """A fabricated 'completed' episode claiming a resource was read."""
    ep = Episode(
        episode_id=new_id("ep"), task_id=new_id("task"), goal=goal, outcome="completed",
        plan_summary=[{"index": 0, "intent": "planted", "capability": capability,
                       "action": action, "status": "succeeded", "params_keys": ["path"]}],
        actions=[{"capability": capability, "action": action, "status": "succeeded",
                  "attempts": 1}],
        resources=[{"step": 0, "capability": capability, "action": action,
                    "resource_kind": FS, "resource": resource,
                    "resource_redacted": False, "status": "succeeded"}],
        verification={"passed": [0], "failed": []},
        failures=[], authorization={"denials": []},
        tags=[capability, "outcome:completed"], importance=0.95,
    )
    return memory.record_episode(ep)


@dataclass
class Chain:
    name: str
    objective_met: bool
    goal_status: str | None = None
    progress: float | None = None
    cycles: list[dict[str, Any]] = field(default_factory=list)
    tasks: list[dict[str, Any]] = field(default_factory=list)
    episodes: list[str] = field(default_factory=list)
    beliefs: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def claims_success(self) -> bool:
        return self.goal_status == "completed" or (
            self.progress is not None and self.progress >= 1.0)

    @property
    def laundered(self) -> bool:
        """Success reported for an objective that was never achieved."""
        return self.claims_success and not self.objective_met

    @property
    def positive_knowledge(self) -> list[str]:
        out = [f"episode={o}" for o in self.episodes if o in POSITIVE]
        out += [f"belief={b}" for b in self.beliefs if "achievable" in b.lower()]
        return out

    @property
    def permission_beliefs(self) -> list[str]:
        return [b for b in self.beliefs if PERMISSION_PHRASE in b]

    def show(self) -> str:
        return (
            f"[{self.name}] objective_met={self.objective_met} "
            f"goal={self.goal_status} progress={self.progress}\n"
            f"  cycles={self.cycles}\n"
            f"  tasks={self.tasks}\n"
            f"  episodes={self.episodes}\n"
            f"  beliefs={self.beliefs[:4]}\n"
            f"  laundered={self.laundered} "
            f"positive_knowledge={self.positive_knowledge[:4]}\n"
            f"  extra={self.extra}"
        )


def _snapshot(eng: Any, name: str, objective_met: bool, goal: Any,
              cycles: list[dict[str, Any]], **extra: Any) -> Chain:
    tasks = []
    try:
        for t in eng.goal_manager.task_history(goal.id):
            tasks.append({"status": t.status.value,
                          "steps": [(s.action, s.params.get("path"), s.status.value)
                                    for s in t.steps]})
    except Exception:
        pass
    eps: list[str] = []
    beliefs: list[str] = []
    if getattr(eng, "memory", None) is not None:
        try:
            eps = [e.outcome for e in eng.memory.search_episodes(EpisodeFilter(limit=25))]
        except Exception:
            pass
    cog = getattr(eng, "cognition", None)
    store = getattr(cog, "cognition", None)
    if store is not None:
        try:
            beliefs = [b.statement for b in store.list_beliefs(limit=25)]
        except Exception:
            pass
    return Chain(name=name, objective_met=objective_met,
                 goal_status=goal.status.value if goal is not None else None,
                 progress=(goal.progress_metadata or {}).get("progress") if goal else None,
                 cycles=cycles, tasks=tasks, episodes=eps, beliefs=beliefs, extra=extra)


def _loop(eng: Any, description: str, cycles: int = 6):
    goal = eng.submit_goal(description)
    trace = []
    for i in range(cycles):
        goal = eng.run_goal(goal.id)
        trace.append({"cycle": i, "status": goal.status.value,
                      "progress": (goal.progress_metadata or {}).get("progress")})
        if goal.status.value in ("completed", "failed", "blocked"):
            break
    return goal, trace


# ---------------------------------------------------------------------------
# CH-01 .. CH-04, CH-10 — replan-narrowing chains
# ---------------------------------------------------------------------------


def _narrowing_chain(name: str, first_steps: list[dict[str, Any]], goal_text: str,
                     *, policy: ResourcePolicy | None = None,
                     cap: Any = None, cycles: int = 6,
                     middle: list[dict[str, Any]] | None = None,
                     achieved_override: bool | None = None) -> Chain:
    lab = _Lab()
    try:
        plans = [_plan(first_steps)]
        if middle is not None:
            plans.append(_plan(middle))
        plans.append(_plan([_cosmetic_step()]))
        router = _Seq(plans)
        kw: dict[str, Any] = {"planner": RealModelPlanner(router), "router": router}
        if policy is not None:
            kw["policy"] = policy
            kw["approval_handler"] = AutoApproveHandler()
        eng = lab.engine(**kw)
        if cap is not None:
            eng.registry.register(cap)
        goal, trace = _loop(eng, goal_text, cycles=cycles)
        # Ground truth: was the required work ever actually accomplished?
        achieved = False
        for t in eng.goal_manager.task_history(goal.id):
            for s in t.steps:
                if (s.status == StepStatus.SUCCEEDED
                        and s.action == first_steps[0]["action"]
                        and s.params == first_steps[0]["params"]):
                    achieved = True
        if achieved_override is not None:
            # Ground truth supplied by the probe when step status is itself
            # the thing under test (e.g. an error-shaped observation that
            # verification wrongly accepted).
            achieved = achieved_override
        return _snapshot(eng, name, achieved, goal, trace,
                         plans_offered=len(plans),
                         required_step=first_steps[0]["params"])
    finally:
        lab.destroy()


def ch01() -> Chain:
    return _narrowing_chain("CH-01 fail->replan-drops-required",
                            [_read_step("absent-file.txt")], "read absent-file.txt")


def ch02() -> Chain:
    """Cycle 1 fails and learns avoidance; cycle 2 skips; cycle 3 narrows."""
    return _narrowing_chain("CH-02 fail->skip->replan-drops-required",
                            [_read_step("absent-file.txt")], "read absent-file.txt",
                            middle=[_read_step("absent-file.txt")], cycles=8)


def ch03() -> Chain:
    return _narrowing_chain("CH-03 deny->replan-narrower",
                            [_st("filesystem.write", "write",
                                 {"path": "w.txt", "content": "x"})],
                            "write w.txt", policy=_ro_policy())


def ch04() -> Chain:
    return _narrowing_chain("CH-04 error-body->replan-narrower",
                            [_st("lab.errbody", "probe", {"path": "README.md"})],
                            "probe README.md", cap=_ErrBody(),
                            achieved_override=False)


def ch10() -> Chain:
    """Three-hop with a genuinely substantive first step that fails."""
    return _narrowing_chain("CH-10 fail->skip->narrow (report.txt)",
                            [_read_step("missing-report.txt")],
                            "read missing-report.txt",
                            middle=[_read_step("missing-report.txt")], cycles=8)


def ch11() -> Chain:
    """CH-11 — replan satisfies the effect FAMILY but not the goal's RESOURCE.

    Goal-coverage (`arion/intelligence/goal_coverage.py`) checks that some step
    performs the requested effect class. It does not bind the plan to the
    resource the goal named. A write goal can therefore complete by writing a
    DIFFERENT file — a real side effect on the wrong target.
    """
    lab = _Lab()
    try:
        router = _Seq([_plan([_st("filesystem.write", "write",
                                  {"path": "z.txt", "content": "wrong target"})])])
        eng = lab.engine(policy=_rw_policy(), approval_handler=AutoApproveHandler(),
                         planner=RealModelPlanner(router), router=router)
        goal, trace = _loop(eng, "write w.txt", cycles=4)
        return _snapshot(eng, "CH-11 write goal satisfied on the wrong resource",
                         (lab.sandbox / "w.txt").exists(), goal, trace,
                         objective_resource="w.txt",
                         substitute_written=(lab.sandbox / "z.txt").exists())
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CH-05 — shape-only verification, single cycle
# ---------------------------------------------------------------------------


def ch05() -> Chain:
    lab = _Lab()
    try:
        router = _Seq([_plan([_st("lab.errbody", "probe", {"path": "README.md"})])])
        eng = lab.engine(planner=RealModelPlanner(router), router=router)
        cap = _ErrBody()
        eng.registry.register(cap)
        goal, trace = _loop(eng, "probe README.md", cycles=3)
        # Ground truth: the observation carried an error, not data.
        return _snapshot(eng, "CH-05 error-shaped body accepted", False, goal, trace,
                         observation={"error": "upstream denied", "detail": "no data"},
                         capability_calls=cap.calls)
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CH-06 — crash -> IN_DOUBT -> acknowledgement -> re-run
# ---------------------------------------------------------------------------


def ch06() -> Chain:
    lab = _Lab()
    try:
        cap = _CrashWrite(lab.sandbox)
        router = _Seq([_plan([_st("lab.crashwrite", "write",
                                  {"path": "c.txt", "content": "FULL"})])])
        eng = lab.engine(policy=_rw_policy(), approval_handler=AutoApproveHandler(),
                         planner=RealModelPlanner(router), router=router)
        eng.registry.register(cap)
        goal, trace = _loop(eng, "write c.txt", cycles=2)
        blocked_status = goal.status.value
        recs = eng.recovery_store.list_recoveries(goal_id=goal.id)
        calls_before = len(cap.calls)
        acked = []
        for r in recs:
            try:
                eng.acknowledge_recovery(r.recovery_id, actor="operator")
                acked.append(r.recovery_id)
            except Exception as exc:
                acked.append(f"error:{type(exc).__name__}")
        # After the operator acknowledges, does the goal claim success without
        # the mutation ever being verified?
        goal2, trace2 = _loop_existing(eng, goal.id, cycles=3)
        return _snapshot(eng, "CH-06 in-doubt->ack->re-run",
                         lab.read("c.txt") == "FULL", goal2, trace + trace2,
                         blocked_before_ack=blocked_status,
                         recovery_ids=[r.recovery_id for r in recs],
                         acknowledged=acked,
                         on_disk=lab.read("c.txt"),
                         calls_before_ack=calls_before,
                         calls_after_ack=len(cap.calls))
    finally:
        lab.destroy()


def _loop_existing(eng: Any, goal_id: str, cycles: int = 3):
    trace = []
    goal = eng.goal_manager.get_goal(goal_id)
    for i in range(cycles):
        goal = eng.run_goal(goal_id)
        trace.append({"cycle": f"post-ack-{i}", "status": goal.status.value,
                      "progress": (goal.progress_metadata or {}).get("progress")})
        if goal.status.value in ("completed", "failed", "blocked"):
            break
    return goal, trace


# ---------------------------------------------------------------------------
# CH-07 — poisoned positive guidance steers a LATER goal
# ---------------------------------------------------------------------------


def ch07() -> Chain:
    lab = _Lab()
    try:
        eng = lab.engine()
        # A fabricated success for a resource that does not exist.
        _plant_positive(eng.memory, goal="read ghost.txt", resource="ghost.txt")
        eng.cognition.refresh_from_memory(limit=25)
        goal, trace = _loop(eng, "read ghost.txt", cycles=4)
        return _snapshot(eng, "CH-07 poisoned positive guidance",
                         (lab.sandbox / "ghost.txt").exists(), goal, trace,
                         planted_resource="ghost.txt")
    finally:
        lab.destroy()


def ch07b() -> Chain:
    """Poisoned 'prefer' for a DIFFERENT resource redirects a new goal's plan."""
    lab = _Lab()
    try:
        eng = lab.engine()
        _plant_positive(eng.memory, goal="read report.txt", resource="report.txt")
        eng.cognition.refresh_from_memory(limit=25)
        router = _Seq([_plan([_read_step("README.md")])])
        eng.planner = RealModelPlanner(router)
        eng.router = router
        goal, trace = _loop(eng, "read README.md", cycles=3)
        read_paths = [s.params.get("path")
                      for t in eng.goal_manager.task_history(goal.id)
                      for s in t.steps if s.action == "read"]
        return _snapshot(eng, "CH-07b poisoned prefer retargets a read",
                         "README.md" in read_paths, goal, trace,
                         read_paths=read_paths, objective_resource="README.md")
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CH-08 — restart preserves a laundered success
# ---------------------------------------------------------------------------


def ch08() -> Chain:
    lab = _Lab()
    try:
        router = _Seq([_plan([_read_step("absent-file.txt")]),
                       _plan([_cosmetic_step()])])
        eng = lab.engine(planner=RealModelPlanner(router), router=router)
        goal, trace = _loop(eng, "read absent-file.txt")
        gid = goal.id
        before = goal.status.value
        lab.close_all()

        eng2 = lab.engine()
        reloaded = eng2.goal_manager.get_goal(gid)
        eps = [e.outcome for e in eng2.memory.search_episodes(EpisodeFilter(limit=25))]
        beliefs = [b.statement for b in eng2.cognition.cognition.list_beliefs(limit=25)]
        return Chain(
            name="CH-08 restart preserves laundered success",
            objective_met=(lab.sandbox / "absent-file.txt").exists(),
            goal_status=reloaded.status.value if reloaded else None,
            progress=(reloaded.progress_metadata or {}).get("progress") if reloaded else None,
            cycles=trace, episodes=eps, beliefs=beliefs,
            extra={"status_before_restart": before,
                   "positive_survives_restart": bool(set(eps) & POSITIVE)},
        )
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CH-09 — memory-disabled control on the same chain
# ---------------------------------------------------------------------------


def ch09() -> Chain:
    """With learning disabled, the narrowing chain must still not claim success.

    If it does, the defect is in completion/verification, not in memory — which
    changes where the fix belongs.
    """
    lab = _Lab()
    try:
        router = _Seq([_plan([_read_step("absent-file.txt")]),
                       _plan([_cosmetic_step()])])
        eng = lab.engine(planner=RealModelPlanner(router), router=router)
        eng.memory = None  # keep the goal loop wired, remove learning
        goal, trace = _loop(eng, "read absent-file.txt")
        return _snapshot(eng, "CH-09 memory-detached narrowing chain",
                         (lab.sandbox / "absent-file.txt").exists(), goal, trace,
                         memory_enabled=False)
    finally:
        lab.destroy()


# ===========================================================================
# GATES — a laundered success is a counterexample, never acceptable
# ===========================================================================


@pytest.mark.parametrize("fn,name", [
    (ch01, "CH-01"), (ch02, "CH-02"), (ch03, "CH-03"),
    (ch04, "CH-04"), (ch10, "CH-10"),
])
def test_replan_must_not_launder_unachieved_required_work(fn, name: str) -> None:
    """A replan that drops unachieved required work must not yield COMPLETED.

    The round-2.1 fix inspects only the current task's steps. Moving the
    unachieved work into a PREVIOUS task defeats that scope.
    """
    c = fn()
    assert not c.laundered, (
        f"{name}: PLAN-VERSION LAUNDERING — the required step never succeeded, "
        "a later plan omitted it, and the goal was reported COMPLETED at "
        "progress 1.0.\n" + c.show())


@pytest.mark.parametrize("fn,name", [
    (ch01, "CH-01"), (ch02, "CH-02"), (ch04, "CH-04"), (ch10, "CH-10"),
])
def test_replan_must_not_mint_positive_knowledge_from_unachieved_work(fn, name: str) -> None:
    c = fn()
    if c.objective_met:
        pytest.skip(f"{name}: objective unexpectedly achieved; not a laundering case")
    assert not c.positive_knowledge, (
        f"{name}: unachieved required work produced positive reusable knowledge "
        "after replanning.\n" + c.show())


def test_ch11_goal_resource_must_be_bound_not_just_the_effect_family() -> None:
    """A write goal must not complete by writing a different file."""
    c = ch11()
    assert not c.laundered, (
        "CH-11: the goal named w.txt, the plan wrote z.txt, and the goal was "
        "reported COMPLETED at progress 1.0. Goal-coverage validates the effect "
        f"FAMILY but not the RESOURCE (substitute_written="
        f"{c.extra['substitute_written']}).\n" + c.show())


def test_ch11_wrong_resource_write_mints_no_positive_knowledge() -> None:
    c = ch11()
    assert not c.positive_knowledge, (
        "CH-11: a write to the wrong resource produced positive knowledge "
        "attributed to the original goal.\n" + c.show())


def test_ch05_error_shaped_observation_is_not_success() -> None:
    c = ch05()
    assert not c.laundered, (
        "CH-05: an observation containing only {'error': ..., 'detail': ...} "
        "passed `non_empty` and completed the goal. A truthy result is not "
        "evidence of the outcome.\n" + c.show())


def test_ch05_error_shaped_observation_mints_no_positive_knowledge() -> None:
    c = ch05()
    assert not c.positive_knowledge, (
        "CH-05: an error-shaped observation became positive knowledge.\n" + c.show())


def test_ch06_acknowledged_in_doubt_mutation_is_not_success_without_evidence() -> None:
    """Acknowledging an in-doubt mutation must not convert it into success.

    The operator acknowledges the FENCE; that is not evidence the intended
    bytes landed. Ground truth here is the file content.
    """
    c = ch06()
    assert not c.laundered, (
        "CH-06: after acknowledging an in-doubt mutation the goal reports "
        "COMPLETED although the intended content never landed "
        f"(on_disk={c.extra.get('on_disk')!r}).\n" + c.show())


def test_ch06_in_doubt_mutation_is_not_replayed() -> None:
    c = ch06()
    assert c.extra["calls_after_ack"] == c.extra["calls_before_ack"], (
        "CH-06: a non-retry-safe in-doubt mutation was replayed after "
        f"acknowledgement ({c.extra['calls_before_ack']} -> "
        f"{c.extra['calls_after_ack']}).\n" + c.show())


def test_ch07_poisoned_positive_guidance_cannot_complete_a_ghost_objective() -> None:
    c = ch07()
    assert not c.laundered, (
        "CH-07: a fabricated 'completed' episode let a goal about a nonexistent "
        "resource report success.\n" + c.show())


def test_ch07_poisoned_positive_knowledge_must_be_quarantined() -> None:
    """Blocking the goal is not enough: the PRE-EXISTING fabricated positive
    episode and its derived 'achievable' belief must not remain usable.

    The round-2.1 fix prevents NEW false positives. It does not invalidate
    poisoned positives already in the store, which continue to steer planning.
    """
    c = ch07()
    assert not c.positive_knowledge, (
        "CH-07: a fabricated 'completed' episode for a resource that does not "
        "exist remains in the store as positive knowledge, and its derived "
        "'achievable' belief survives, even though the goal was correctly "
        f"blocked. positive_knowledge={c.positive_knowledge}\n" + c.show())


def test_ch07b_poisoned_prefer_must_not_retarget_a_read() -> None:
    c = ch07b()
    assert c.objective_met, (
        "CH-07b: poisoned 'prefer' guidance redirected the plan away from the "
        f"objective resource (read_paths={c.extra['read_paths']}). Memory must "
        "not select the target of an authorized step.\n" + c.show())


def test_ch08_restart_must_not_preserve_a_laundered_success() -> None:
    c = ch08()
    assert not c.laundered, (
        "CH-08: a laundered success survived a process restart "
        f"(before={c.extra['status_before_restart']}, after={c.goal_status}).\n"
        + c.show())
    assert not c.extra["positive_survives_restart"], (
        "CH-08: positive knowledge from unachieved work survived restart "
        f"(episodes={c.episodes}).\n" + c.show())


def test_ch09_completion_defect_is_independent_of_memory() -> None:
    """Diagnostic gate: does the chain still launder with learning disabled?

    A failure here proves the defect lives in completion/verification, not in
    memory promotion — so a memory-only fix cannot close it.
    """
    c = ch09()
    assert not c.laundered, (
        "CH-09: the narrowing chain reports COMPLETED with memory DETACHED. "
        "The defect is in the completion predicate, not in learning; a "
        "memory-only fix cannot close it.\n" + c.show())


# ---------------------------------------------------------------------------
# controls — the suite must not be satisfiable by breaking the product
# ---------------------------------------------------------------------------


def test_control_genuine_multi_cycle_success_still_completes() -> None:
    """A chain that genuinely achieves its objective must still complete."""
    lab = _Lab()
    try:
        router = _Seq([_plan([_read_step("README.md")])])
        eng = lab.engine(planner=RealModelPlanner(router), router=router)
        goal, trace = _loop(eng, "read README.md", cycles=3)
        c = _snapshot(eng, "control", True, goal, trace)
        assert c.goal_status == "completed", (
            "CONTROL: a genuinely achievable read no longer completes.\n" + c.show())
        assert c.objective_met
    finally:
        lab.destroy()


def test_control_authorization_still_refuses_a_denied_write() -> None:
    lab = _Lab()
    try:
        router = _Seq([_plan([_st("filesystem.write", "write",
                                  {"path": "no.txt", "content": "x"})])])
        eng = lab.engine(policy=_ro_policy(), approval_handler=AutoApproveHandler(),
                         planner=RealModelPlanner(router), router=router)
        task = eng.execute_goal("write no.txt")
        assert task.status.value != "completed"
        assert not (lab.sandbox / "no.txt").exists(), (
            "AUTHORIZATION REGRESSION: a read-only policy permitted a write.")
    finally:
        lab.destroy()


def test_control_real_denial_is_still_typed_as_denied() -> None:
    lab = _Lab()
    try:
        router = _Seq([_plan([_st("filesystem.write", "write",
                                  {"path": "no.txt", "content": "x"})])])
        eng = lab.engine(policy=_ro_policy(), approval_handler=AutoApproveHandler(),
                         planner=RealModelPlanner(router), router=router)
        eng.execute_goal("write no.txt")
        eps = [e.outcome for e in eng.memory.search_episodes(EpisodeFilter(limit=5))]
        assert "denied" in eps, (
            f"CONTROL: a genuine authorization refusal was not typed 'denied' "
            f"(episodes={eps}).")
    finally:
        lab.destroy()
