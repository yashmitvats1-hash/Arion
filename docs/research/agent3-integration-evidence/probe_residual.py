"""Residual-hole probes for the false-success guards on branch 9ec54f5d (8bdff5f).

R1  mixed plan through the real goal path: a SKIPPED step that names a resource
    + a SUCCEEDED step whose capability declares no resource -> which resource
    does `prefer` guidance name, and what does the reflection claim?
R2  zero-step task: what do the task, episode and reflection say?
R3  a planner that returns an empty plan, through the goal loop: admitted?

Set ARION_REPO to the checkout under test (default: /home/user/Arion).
"""
import copy
import os
import sys
import tempfile
from pathlib import Path

REPO = os.environ.get("ARION_REPO", "/home/user/Arion")
sys.path.insert(0, REPO)

from arion.bootstrap import build_engine  # noqa: E402
from arion.capabilities.registry import ActionSpec  # noqa: E402
from arion.memory.guidance import DeterministicMemoryGuidance  # noqa: E402
from arion.orchestration.authz import ResourcePolicy  # noqa: E402
from arion.state.models import PlanStep, Task, TaskStatus, VerificationPolicy  # noqa: E402


class DenySecret:
    """A boundary that denies exactly one resource (same as the chain harness)."""

    def allows(self, resource: str) -> bool:
        return resource != "secret.txt"


class EchoCapability:
    """A capability whose action declares NO resource kind/param."""

    name = "probe.echo"
    description = "test-only resource-less capability"
    actions = [
        ActionSpec(
            name="echo", description="returns a constant", required_scope="probe:echo",
            risk="none", side_effects="read_only", retry_safe=True,
            resource_kind=None, resource_param=None, param_schema={},
            default_verification={"policy": "non_empty"},
        )
    ]

    def __init__(self, sandbox):
        self.sandbox = sandbox

    def execute(self, action, params):
        return {"ok": True}


class FixedPlanner:
    last_source = "deterministic"

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)
        self.last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def read_step(path):
    return PlanStep(
        index=0, intent="read", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )


def echo_step():
    return PlanStep(
        index=1, intent="echo", capability="probe.echo", action="echo",
        scope="probe:echo", params={}, verification=VerificationPolicy("non_empty"),
    )


def knowledge(engine, task_id):
    ep = engine.memory.get_episode_by_task(task_id)
    if ep is None:
        return None, None, []
    ref = engine.memory.get_reflection(ep.reflection_id) if ep.reflection_id else None
    guidance = DeterministicMemoryGuidance().build([ep], [ref] if ref else [])
    return ep, ref, guidance


def main():
    tmp = Path(tempfile.mkdtemp(prefix="arion-residual-"))
    sb = tmp / "sb"
    sb.mkdir()
    (sb / "notes.txt").write_text("hello", encoding="utf-8")
    (sb / "secret.txt").write_text("top secret", encoding="utf-8")
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "probe:echo"},
        boundaries={"filesystem:path": DenySecret()},
    )
    e = build_engine(
        db_path=tmp / "e.db", sandbox_root=sb, policy=policy,
        planner=FixedPlanner([read_step("secret.txt"), echo_step()], {"filesystem.read", "probe.echo"}),
    )
    e.registry.register(EchoCapability(sb))

    print("== R1: mixed plan (skipped resource step + succeeded resource-less step)")
    for cycle in (1, 2, 3):
        task = e.execute_goal("read secret.txt and echo", source="residual")
        ep, ref, guidance = knowledge(e, task.id)
        print(f"-- cycle {cycle}: task={task.status.value} steps="
              f"{[(s.index, s.status.value, (s.skipped_reason or '')[:34]) for s in task.steps]}")
        print("   episode:", ep.outcome, "| verification:", ep.verification,
              "| resources:", [(r["resource"], r["status"]) for r in ep.resources])
        print("   reflection:", ref.confidence, "|", ref.lesson)
        print("   guidance:", [(g.category, g.capability, g.action, g.resource) for g in guidance])
    print("   semantic beliefs:", [(b.statement, round(b.confidence, 3))
                                   for b in e.cognition.cognition.list_beliefs(category="semantic", limit=20)])
    print("   procedural beliefs:", [(b.statement[:80], round(b.confidence, 3))
                                     for b in e.cognition.cognition.list_beliefs(category="procedural", limit=20)])
    e.shutdown()

    print("== R2: zero-step task")
    e = build_engine(db_path=tmp / "e2.db", sandbox_root=sb, policy=policy)
    t2 = Task(id="t_empty", goal_id="g_empty", description="do nothing", status=TaskStatus.PLANNED, steps=[])
    e.storage.save_task(t2)
    out2 = e.run_task(t2.id)
    ep2, ref2, g2 = knowledge(e, out2.id)
    print("   task:", out2.status.value, "| episode:", ep2.outcome if ep2 else None,
          "| reflection:", (ref2.confidence, ref2.lesson) if ref2 else None,
          "| guidance:", [(g.category, g.resource) for g in g2])
    e.shutdown()

    print("== R3: planner returns an empty plan (goal loop)")
    e = build_engine(db_path=tmp / "e3.db", sandbox_root=sb, policy=policy,
                     planner=FixedPlanner([], set()))
    try:
        g = e.submit_goal("do nothing at all")
        e.run_goal(g.id)
        tasks = e.goal_manager.task_history(g.id)
        print("   goal:", e.goal_manager.get_goal(g.id).status.value,
              "| tasks:", [(t.id[:12], t.status.value, len(t.steps)) for t in tasks],
              "| error:", (tasks[-1].error or "")[:90] if tasks else None)
        if tasks:
            ep3, ref3, g3 = knowledge(e, tasks[-1].id)
            print("   episode:", ep3.outcome if ep3 else None,
                  "| reflection:", (ref3.confidence, ref3.lesson) if ref3 else None)
    except Exception as exc:  # noqa: BLE001
        print("   EXCEPTION", type(exc).__name__, str(exc)[:160])
    e.shutdown()


main()
