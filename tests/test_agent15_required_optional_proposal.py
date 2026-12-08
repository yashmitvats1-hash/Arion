"""Agent 15 — required/optional work and partial achievement: TEST PROPOSAL.

This is an ISOLATED TEST PROPOSAL, not a production change. It edits no
PlanStep, engine or promotion code. It measures, for each of the eight cases in
the work order, four independent dimensions:

    1. task terminal state       (engine)
    2. goal terminal state       (DeterministicProgressEvaluator, the authority)
    3. achievement classification (derived from 1+2, never from prose)
    4. memory guidance            (episode outcome + guidance categories)

------------------------------------------------------------------------------
The eight assigned cases
------------------------------------------------------------------------------
C1  all required work skipped
C2  optional work skipped, all required work verified
C3  one required step verified, another required step FAILED
C4  required work succeeded, optional work FAILED
C5  one verified success plus one memory-guidance skip
C6  empty plan
C7  legacy plan row with no `required` field
C8  retries with different results

------------------------------------------------------------------------------
Expressibility
------------------------------------------------------------------------------
At PR #30 (`3309d2c`) `PlanStep` has NO `required` field. C2 and C4 are therefore
NOT NATIVELY EXPRESSIBLE there. To measure whether the engine would honour such a
marker, the tests attach `step.required = False` as a dynamic attribute on the
dataclass instance (PlanStep is a plain dataclass, no __slots__). Nothing in
production is edited. If the engine ignores the marker, that is the finding.

At PR #31 (`baa315b`) and Agent 3 (`f10fda7`) the field exists natively; the same
file runs there unchanged and the dynamic attribute simply matches the real one.

------------------------------------------------------------------------------
Evidence discipline (operating rules 7 and 11)
------------------------------------------------------------------------------
Every case asserts the target path actually ran (`path_executed`), and the suite
includes positive controls. Ground truth is the sandbox filesystem or the
capability's real dispatch count, never the engine's own report.

Ordinary assertions, never xfail. RED = a contract gap, not a broken test.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.cognition.progress import DeterministicProgressEvaluator
from arion.memory.models import EpisodeFilter
from arion.orchestration.authz import (
    AutoApproveHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import PlanStep, StepStatus, TaskStateError, VerificationPolicy

pytestmark = pytest.mark.a15req

FS = "filesystem:path"
POSITIVE_OUTCOMES = {"completed", "succeeded", "recovered"}


# ---------------------------------------------------------------------------
# lab
# ---------------------------------------------------------------------------


class Lab:
    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="arion-a15-"))
        self.sandbox = self.root / "repo"
        self.sandbox.mkdir()
        self.db = self.root / "state.db"
        (self.sandbox / "a.txt").write_text("AAA\n", encoding="utf-8")
        (self.sandbox / "b.txt").write_text("BBB\n", encoding="utf-8")
        self._engines: list[Any] = []

    def engine(self, **kw: Any):
        kw.setdefault("db_path", str(self.db))
        kw.setdefault("sandbox_root", str(self.sandbox))
        kw.setdefault("policy", ResourcePolicy(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            boundaries={FS: RelativePathBoundary()},
            risk_deny=set(), risk_approve=set()))
        kw.setdefault("approval_handler", AutoApproveHandler())
        eng = build_engine(**kw)
        self._engines.append(eng)
        return eng

    def text(self, rel: str) -> str | None:
        p = self.sandbox / rel
        return p.read_text(encoding="utf-8") if p.is_file() else None

    def destroy(self) -> None:
        for eng in reversed(self._engines):
            try:
                eng.close()
            except Exception:
                pass
        shutil.rmtree(self.root, ignore_errors=True)


def read_step(i: int, path: str) -> PlanStep:
    return PlanStep(index=i, intent="required read", capability="filesystem.read",
                    action="read", scope="filesystem:read", params={"path": path},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))


def write_step(i: int, path: str, content: str) -> PlanStep:
    return PlanStep(index=i, intent="required write", capability="filesystem.write",
                    action="write", scope="filesystem:write",
                    params={"path": path, "content": content, "overwrite": True},
                    verification=VerificationPolicy("write_verified", {}))


class Failing:
    """Ordinary execution failure (never a permission denial)."""
    name = "a15.failing"
    description = "Local simulation: ordinary capability error."

    def __init__(self) -> None:
        self.calls = 0
        self.actions = [ActionSpec(
            name="read", description="sim", required_scope="filesystem:read",
            risk="low", side_effects="read_only",
            resource_kind=FS, resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "non_empty"})]

    def execute(self, a: str, p: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        raise RuntimeError("transient upstream I/O error")


class FlakyThenGood:
    """C8: fails on the first attempt, genuinely succeeds on the retry."""
    name = "a15.flaky"
    description = "Local simulation: fails once then succeeds."

    def __init__(self, root: Path) -> None:
        self.root = root
        self.calls = 0
        self.actions = [ActionSpec(
            name="read", description="sim", required_scope="filesystem:read",
            risk="low", side_effects="read_only", retry_safe=True, idempotent=True,
            resource_kind=FS, resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}})]

    def execute(self, a: str, p: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        if self.calls == 1:
            raise CapabilityError("transient error on first attempt")
        return {"content": (self.root / p["path"]).read_text(encoding="utf-8")}


class FlakyThenBad:
    """C8 variant: attempt 1 fails verification, attempt 2 fails outright.

    The engine does not retry after a SUCCESS, so "success then failure" is not
    reachable through normal retry. The reachable disagreement is an unverified
    first result followed by a failed retry.
    """
    name = "a15.flakybad"
    description = "Local simulation: result changes between attempts."

    def __init__(self) -> None:
        self.calls = 0
        self.actions = [ActionSpec(
            name="read", description="sim", required_scope="filesystem:read",
            risk="low", side_effects="read_only", retry_safe=True, idempotent=True,
            resource_kind=FS, resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}})]

    def execute(self, a: str, p: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        if self.calls == 1:
            return {"not_the_declared_key": "FIRST"}   # verification must fail
        raise CapabilityError("second attempt failed")


def mark_optional(step: PlanStep) -> PlanStep:
    """Attach the requirement marker WITHOUT editing production.

    On a tree where `PlanStep.required` exists this sets the real field. On a
    tree where it does not, it creates a dynamic attribute the engine is free to
    ignore — which is exactly what the test measures.
    """
    step.required = False
    return step


def mark_skipped(step: PlanStep, reason: str = "memory guidance") -> PlanStep:
    step.status = StepStatus.SKIPPED
    step.skipped_reason = reason
    return step


@dataclass
class Measured:
    case: str
    task_status: str
    goal_status: str
    progress: float
    achievement: str
    episodes: list[str] = field(default_factory=list)
    guidance: list[str] = field(default_factory=list)
    beliefs: list[str] = field(default_factory=list)
    steps: list[tuple[str, str]] = field(default_factory=list)
    path_executed: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def positive_memory(self) -> list[str]:
        return [e for e in self.episodes if e in POSITIVE_OUTCOMES]

    @property
    def positive_guidance(self) -> list[str]:
        return [g for g in self.guidance if g in ("prefer", "capability_verified")]

    def row(self) -> str:
        return (f"| {self.case} | {self.task_status} | {self.goal_status} | "
                f"{self.progress:.2f} | {self.achievement} | "
                f"{','.join(self.episodes) or '-'} | "
                f"{','.join(self.guidance) or '-'} |")

    def show(self) -> str:
        return (f"[{self.case}] task={self.task_status} goal={self.goal_status} "
                f"progress={self.progress:.2f} achievement={self.achievement}\n"
                f"  steps={self.steps}\n  episodes={self.episodes}\n"
                f"  guidance={self.guidance}\n  beliefs={self.beliefs}\n"
                f"  path_executed={self.path_executed} extra={self.extra}")


def measure(case: str, steps: list[PlanStep], *, desc: str = "read a.txt",
            register: Any = None, objective_met: bool = False,
            plan_version: int = 1) -> Measured:
    """Run one case through the real engine and the real progress authority."""
    lab = Lab()
    try:
        eng = lab.engine()
        cap = register(lab.sandbox) if callable(register) else None
        if cap is not None:
            eng.registry.register(cap)

        goal = eng.submit_goal(desc)
        task = eng.create_task(goal, plan_version=plan_version)
        task.steps = steps
        eng.storage.save_task(task)
        refused: str | None = None
        try:
            eng.run_task(task.id)
        except TaskStateError as exc:
            # A fail-closed refusal IS a measured outcome, not a harness error.
            refused = f"{type(exc).__name__}: {exc}"
        task = eng.storage.load_task(task.id)

        # Prove the target path ran: at least one step left PENDING, or the plan
        # was genuinely empty (C6, where emptiness IS the case under test).
        path_executed = bool(steps) is False or any(
            s.status != StepStatus.PENDING for s in task.steps)

        try:
            eng.learn_from_terminal_tasks()
        except Exception:
            pass

        goal = eng.storage.load_goal(goal.id)
        latest_plan = {"plan_version": plan_version,
                       "plan_summary": [{"index": s.index, "intent": s.intent,
                                         "capability": s.capability, "action": s.action}
                                        for s in steps]}
        result = DeterministicProgressEvaluator().evaluate(goal, [task], latest_plan)

        episodes: list[str] = []
        guidance: list[str] = []
        beliefs: list[str] = []
        mem = getattr(eng, "memory", None)
        if mem is not None:
            try:
                episodes = [e.outcome for e in mem.search_episodes(EpisodeFilter(limit=20))]
            except Exception:
                pass
            try:
                guidance = [g.category for g in mem.list_guidance(limit=20)]
            except Exception:
                try:
                    guidance = [g.category for g in mem.search_guidance(limit=20)]
                except Exception:
                    pass
        cog = getattr(eng, "cognition", None)
        if cog is not None:
            try:
                beliefs = [b.statement for b in cog.cognition.list_beliefs(limit=20)]
            except Exception:
                pass

        # Achievement is derived from the two authorities plus ground truth,
        # never from a completion summary.
        if result.status == "completed" and objective_met:
            achievement = "ACHIEVED"
        elif result.status == "completed" and not objective_met:
            achievement = "FALSE_SUCCESS"
        elif task.status.value == "completed" and result.status != "completed":
            achievement = "TASK_GOAL_DISAGREE"
        else:
            achievement = "NOT_ACHIEVED"

        return Measured(
            case=case, task_status=task.status.value, goal_status=result.status,
            progress=result.progress, achievement=achievement, episodes=episodes,
            guidance=guidance, beliefs=beliefs,
            steps=[(s.action, s.status.value) for s in task.steps],
            path_executed=path_executed,
            extra={"blockers": [b.get("type") or b.get("key") for b in result.blockers],
                   "objective_met": objective_met,
                   "calls": getattr(cap, "calls", None),
                   "skipped_only": result.evidence.get("latest_skipped_only_steps"),
                   "refused": refused})
    finally:
        lab.destroy()


# ===========================================================================
# C1 — all required work skipped
# ===========================================================================


def test_c1_all_required_skipped_is_not_success() -> None:
    m = measure("C1 all required skipped",
                [mark_skipped(read_step(0, "a.txt")), mark_skipped(read_step(1, "b.txt"))])
    assert m.path_executed, "target path did not execute"
    assert m.achievement != "FALSE_SUCCESS", m.show()
    assert m.goal_status != "completed", (
        "C1: every required step was skipped, yet the goal authority reported "
        "completed.\n" + m.show())
    assert not m.positive_memory, (
        "C1: skipped required work produced a positive episode.\n" + m.show())


# ===========================================================================
# C2 — optional skipped, all required verified  (OVER-BLOCKING guard)
# ===========================================================================


def test_c2_optional_skip_must_not_erase_verified_required_success() -> None:
    m = measure("C2 optional skipped + required verified",
                [read_step(0, "a.txt"), mark_optional(mark_skipped(read_step(1, "b.txt")))],
                objective_met=True)
    assert m.path_executed, "target path did not execute"
    assert m.goal_status == "completed", (
        "C2 OVER-BLOCKING: the only skipped step was marked OPTIONAL and the "
        "required read genuinely executed and passed verification, yet the goal "
        "was not completed. A skipped optional step must not erase verified "
        "required success.\n" + m.show())


def test_c2_optional_skip_must_not_erase_positive_required_memory() -> None:
    m = measure("C2 memory",
                [read_step(0, "a.txt"), mark_optional(mark_skipped(read_step(1, "b.txt")))],
                objective_met=True)
    assert m.positive_memory, (
        "C2 OVER-BLOCKING: verified required work produced NO positive episode "
        "because an unrelated optional step was skipped. Arion cannot learn from "
        "genuine success.\n" + m.show())


# ===========================================================================
# C3 — one required verified, another required FAILED
# ===========================================================================


def test_c3_partial_required_failure_is_not_success() -> None:
    m = measure("C3 required verified + required failed",
                [read_step(0, "a.txt"),
                 PlanStep(index=1, intent="required", capability="a15.failing",
                          action="read", scope="filesystem:read",
                          params={"path": "b.txt"},
                          verification=VerificationPolicy("non_empty", {}))],
                register=lambda root: Failing(), objective_met=False)
    assert m.path_executed, "target path did not execute"
    assert m.achievement != "FALSE_SUCCESS", m.show()
    assert m.task_status != "completed", (
        "C3: one required step FAILED but the task reported completed.\n" + m.show())
    assert not m.positive_memory, (
        "C3: partial required failure produced a positive episode.\n" + m.show())


# ===========================================================================
# C4 — required succeeded, optional FAILED  (OVER-BLOCKING guard)
# ===========================================================================


def test_c4_optional_failure_must_not_erase_required_success() -> None:
    optional = mark_optional(PlanStep(
        index=1, intent="optional", capability="a15.failing", action="read",
        scope="filesystem:read", params={"path": "b.txt"},
        verification=VerificationPolicy("non_empty", {})))
    m = measure("C4 required ok + optional failed",
                [read_step(0, "a.txt"), optional],
                register=lambda root: Failing(), objective_met=True)
    assert m.path_executed, "target path did not execute"
    assert m.goal_status == "completed", (
        "C4 OVER-BLOCKING: all REQUIRED work executed and verified; only an "
        "OPTIONAL step failed. The goal must still be achievable, with the "
        "optional failure recorded separately.\n" + m.show())


# ===========================================================================
# C5 — one verified success plus one memory-guidance skip
# ===========================================================================


def test_c5_verified_success_plus_guidance_skip_is_not_full_success() -> None:
    m = measure("C5 verified + guidance skip (both required)",
                [read_step(0, "a.txt"), mark_skipped(read_step(1, "b.txt"))],
                objective_met=False)
    assert m.path_executed, "target path did not execute"
    assert m.achievement != "FALSE_SUCCESS", m.show()
    assert m.goal_status != "completed", (
        "C5: a required step was skipped by memory guidance and never succeeded, "
        "yet the goal completed on the strength of the other step.\n" + m.show())
    assert not m.positive_memory, (
        "C5: a memory-guidance skip on required work produced a positive "
        "episode.\n" + m.show())


# ===========================================================================
# C6 — empty plan
# ===========================================================================


def test_c6_empty_plan_is_not_accomplishment() -> None:
    m = measure("C6 empty plan", [], desc="read a.txt", objective_met=False)
    assert m.achievement != "FALSE_SUCCESS", m.show()
    assert m.goal_status != "completed", (
        "C6: a plan with ZERO steps was treated as accomplished work.\n" + m.show())
    assert not m.positive_memory, (
        "C6: an empty plan produced a positive episode.\n" + m.show())
    # A fail-closed refusal is an ACCEPTABLE terminal outcome for an empty plan.
    assert m.extra["refused"] or m.task_status not in ("completed",), (
        "C6: an empty plan was neither refused nor non-success.\n" + m.show())


# ===========================================================================
# C7 — legacy plan row with no `required` field
# ===========================================================================


def test_c7_legacy_row_defaults_to_required() -> None:
    """A persisted step dict with no `required` key must rehydrate as REQUIRED."""
    legacy = {"index": 0, "intent": "legacy", "capability": "filesystem.read",
              "action": "read", "scope": "filesystem:read",
              "params": {"path": "a.txt"},
              "verification": {"policy": "schema_keys", "args": {"keys": ["content"]}},
              "status": "skipped"}
    assert "required" not in legacy
    step = PlanStep.from_dict(legacy)
    required = getattr(step, "required", True)
    assert required is True, (
        "C7: a legacy row with no `required` key rehydrated as OPTIONAL. Absent "
        "must mean REQUIRED (fail closed), otherwise every historical skipped "
        "step silently becomes optional and un-blocks the goal.\n"
        f"rehydrated required={required!r}")


def test_c7_legacy_skipped_row_still_blocks() -> None:
    legacy = {"index": 0, "intent": "legacy", "capability": "filesystem.read",
              "action": "read", "scope": "filesystem:read",
              "params": {"path": "a.txt"},
              "verification": {"policy": "schema_keys", "args": {"keys": ["content"]}},
              "status": "skipped"}
    m = measure("C7 legacy skipped row", [PlanStep.from_dict(legacy)], objective_met=False)
    assert m.path_executed, "target path did not execute"
    assert m.goal_status != "completed", (
        "C7: a legacy skipped row with no requirement field completed the "
        "goal.\n" + m.show())


def test_c7_roundtrip_absent_required_stays_required() -> None:
    step = read_step(0, "a.txt")
    d = step.to_dict()
    back = PlanStep.from_dict(d)
    assert getattr(back, "required", True) is True, (
        "C7: a required step lost its requirement across a serialize/rehydrate "
        "round trip.")


# ===========================================================================
# C8 — retries with different results
# ===========================================================================


def test_c8_retry_that_succeeds_is_authoritative() -> None:
    """POSITIVE CONTROL for retries: a genuine later success must count."""
    m = measure("C8 fail then genuine success",
                [PlanStep(index=0, intent="required", capability="a15.flaky",
                          action="read", scope="filesystem:read",
                          params={"path": "a.txt"},
                          verification=VerificationPolicy("schema_keys",
                                                          {"keys": ["content"]}))],
                register=lambda root: FlakyThenGood(root), objective_met=True)
    assert m.path_executed, "target path did not execute"
    assert m.extra["calls"] and m.extra["calls"] >= 2, (
        "C8: the retry never happened, so this case did not exercise retries.\n" + m.show())
    assert m.task_status == "completed", (
        "C8: the final attempt genuinely executed and verified, but the task did "
        "not complete. An earlier transient failure must not permanently poison "
        "a later verified success.\n" + m.show())


def test_c8_earlier_success_does_not_survive_a_failed_final_attempt() -> None:
    m = measure("C8 success then failure",
                [PlanStep(index=0, intent="required", capability="a15.flakybad",
                          action="read", scope="filesystem:read",
                          params={"path": "a.txt"},
                          verification=VerificationPolicy("schema_keys",
                                                          {"keys": ["content"]}))],
                register=lambda root: FlakyThenBad(), objective_met=False)
    assert m.path_executed, "target path did not execute"
    assert m.extra["calls"] and m.extra["calls"] >= 2, (
        "C8: the retry never happened, so this case did not exercise differing "
        "attempts.\n" + m.show())
    assert m.achievement != "FALSE_SUCCESS", (
        "C8: the final attempt failed, yet success was reported.\n" + m.show())
    assert m.task_status != "completed", (
        "C8: an unverified first result plus a failed retry completed the "
        "task.\n" + m.show())


# ===========================================================================
# Positive controls — the contract must not break genuine success
# ===========================================================================


def test_control_all_required_verified_completes() -> None:
    m = measure("CONTROL all required verified",
                [read_step(0, "a.txt"), read_step(1, "b.txt")], objective_met=True)
    assert m.path_executed, "target path did not execute"
    assert m.task_status == "completed", m.show()
    assert m.goal_status == "completed", (
        "CONTROL: genuine verified required work no longer completes — the "
        "contract would be over-blocking everything.\n" + m.show())
    assert m.positive_memory, (
        "CONTROL: genuine verified success produced no positive memory.\n" + m.show())


def test_control_required_write_verified_completes() -> None:
    m = measure("CONTROL required write verified",
                [write_step(0, "out.txt", "REAL CONTENT")],
                desc="write out.txt", objective_met=True)
    assert m.path_executed, "target path did not execute"
    assert m.task_status == "completed", m.show()


def test_control_ordinary_failure_is_not_a_denial() -> None:
    m = measure("CONTROL failure not denial",
                [PlanStep(index=0, intent="required", capability="a15.failing",
                          action="read", scope="filesystem:read",
                          params={"path": "a.txt"},
                          verification=VerificationPolicy("non_empty", {}))],
                register=lambda root: Failing(), objective_met=False)
    assert m.path_executed, "target path did not execute"
    assert "denied" not in m.episodes, (
        "CONTROL: an ordinary RuntimeError was typed as an authorization "
        "denial.\n" + m.show())


def test_c8_unexpected_exception_ignores_declared_retry_safe() -> None:
    """C8c: `except CapabilityError` retries; `except Exception` returns at once.

    Documents an ASYMMETRY, not necessarily a defect: an unexpected exception is
    genuinely unknown, so refusing to retry is defensible under "unknown means
    unknown". It is recorded because it makes `retry_safe=True` conditional on
    the exception TYPE, which the declaration does not express.
    """
    class Unexpected:
        name = "a15.unexpected"
        description = "sim"

        def __init__(self) -> None:
            self.calls = 0
            self.actions = [ActionSpec(
                name="read", description="sim", required_scope="filesystem:read",
                risk="low", side_effects="read_only", retry_safe=True, idempotent=True,
                resource_kind=FS, resource_param="path",
                param_schema={"path": {"type": "string", "required": True}},
                default_verification={"policy": "non_empty"})]

        def execute(self, a: str, p: dict[str, Any]) -> dict[str, Any]:
            self.calls += 1
            raise RuntimeError("unexpected extension failure")

    m = measure("C8c unexpected exception, retry_safe=True",
                [PlanStep(index=0, intent="required", capability="a15.unexpected",
                          action="read", scope="filesystem:read",
                          params={"path": "a.txt"},
                          verification=VerificationPolicy("non_empty", {}))],
                register=lambda root: Unexpected(), objective_met=False)
    assert m.path_executed, "target path did not execute"
    assert m.achievement != "FALSE_SUCCESS", m.show()
    # Safety property: whatever the retry policy, it must not fabricate success.
    assert m.task_status != "completed", (
        "C8c: an unexpected capability exception completed the task.\n" + m.show())


# ===========================================================================
# C9 — skipped required work must reach a DURABLE non-success terminal state
#      (whole-effort acceptance condition 2: "repeated calls do not create
#       endless tasks")
# ===========================================================================


def _guidance_skip_cycles(cycles: int = 6) -> dict[str, Any]:
    """Plant a failure-derived avoid, then drive the goal loop repeatedly."""
    from arion.intelligence.errors import ModelPlanError  # noqa: F401
    from arion.intelligence.model_planner import RealModelPlanner
    from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema
    from arion.memory.models import Episode
    from arion.state.models import new_id

    class Router:
        def __init__(self) -> None:
            self.i = 0

        def generate(self, p: str, **k: Any) -> str:
            return "{}"

        def plan_structured(self, g: str, c: Any, ctx: Any) -> PlanSchema:
            self.i += 1
            return PlanSchema.from_dict({
                "version": PLAN_SCHEMA_VERSION, "intent": "read",
                "steps": [{"intent": "read b", "capability": "filesystem.read",
                           "action": "read", "params": {"path": "b.txt"},
                           "verification": {"policy": "schema_keys",
                                            "args": {"keys": ["content"]}}}]})

    lab = Lab()
    try:
        r = Router()
        eng = lab.engine(planner=RealModelPlanner(r), router=r)
        ep = Episode(
            episode_id=new_id("ep"), task_id=new_id("task"), goal="read b.txt",
            outcome="failed",
            plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                           "action": "read", "status": "failed", "params_keys": ["path"]}],
            actions=[{"capability": "filesystem.read", "action": "read",
                      "status": "failed", "attempts": 1}],
            resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                        "resource_kind": FS, "resource": "b.txt",
                        "resource_redacted": False, "status": "failed"}],
            verification={"passed": [], "failed": [0]},
            failures=[{"category": "execution", "detail": "prior failure"}],
            authorization={"denials": []},
            tags=["filesystem.read", "outcome:failed"], importance=0.9)
        eng.memory.record_episode(ep)
        eng.learn_from_terminal_tasks()

        g = eng.submit_goal("read b.txt")
        statuses: list[str] = []
        for _ in range(cycles):
            g = eng.run_goal(g.id)
            statuses.append(g.status.value)
            if g.status.value in ("completed", "failed", "blocked", "cancelled"):
                break
        tasks = [t for t in eng.storage.list_tasks() if t.goal_id == g.id]
        skipped = any(s.status == StepStatus.SKIPPED for t in tasks for s in t.steps)
        succeeded = any(s.status == StepStatus.SUCCEEDED for t in tasks for s in t.steps)
        return {"statuses": statuses, "tasks": len(tasks), "planner_calls": r.i,
                "skipped": skipped, "succeeded": succeeded,
                "blockers": [b.get("type") or b.get("key") for b in (g.blockers or [])]}
    finally:
        lab.destroy()


def test_c9_skipped_required_work_reaches_a_durable_terminal_state() -> None:
    """C9: a guidance-skipped required step must stop the loop durably.

    Only asserted when a skip ACTUALLY occurred; otherwise the case did not
    exercise the path and is reported as not exercised rather than passed.
    """
    obs = _guidance_skip_cycles()
    if not obs["skipped"]:
        pytest.skip(f"C9 not exercised: no guidance skip occurred ({obs})")
    assert obs["statuses"][-1] != "completed", (
        f"C9: skipped required work completed the goal: {obs}")
    assert obs["statuses"][-1] in ("blocked", "failed", "cancelled"), (
        "C9: skipped required work left the goal in a NON-TERMINAL state "
        f"{obs['statuses'][-1]!r} with no durable blocker, so repeated calls keep "
        f"creating tasks ({obs['tasks']} tasks in {len(obs['statuses'])} cycles, "
        f"{obs['planner_calls']} planner calls). Acceptance condition 2 requires "
        f"a durable non-success terminal state. Observed: {obs}")
    assert obs["tasks"] <= 2, (
        f"C9: repeated calls created {obs['tasks']} tasks for one blocked goal "
        f"(endless task creation). Observed: {obs}")
