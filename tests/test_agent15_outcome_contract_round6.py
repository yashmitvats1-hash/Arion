"""Agent 15 — Round 6 / Issue #79 P1: outcome & completion-predicate contract.

Issue #79, P1 workstream "Restore one consistent outcome and operator-state
contract" assigns to Agent 15 (with Agent 3, 21, Fresh-04, Fresh-12):

  * freeze the declaration and outcome truth table;
  * include POSITIVE CONTROLS for valid optional failure and verified
    required success;
  * rerun persisted-row / repeated-call / restart tests.

This file freezes the Agent 15 acceptance contract for the single completion
verdict. The frozen baseline is `candidate/reliability-2026-12-05`
@ `5c505a413de867d485a53ad8d66da5bd097cb9c2`.

------------------------------------------------------------------------------
Locating the defect precisely
------------------------------------------------------------------------------
The canonical `DeterministicProgressEvaluator` already treats an OPTIONAL step
that reached a settled non-success outcome (skipped/failed/denied/unverifiable/
not run) as "handled": it neither blocks nor promotes the GOAL verdict. The
defect is at the ENGINE TASK-FINALIZATION layer: `run_task` finalizes the TASK
as `failed` when an optional step fails/skips even though every REQUIRED step
succeeded. That failed task then drives the goal to `active` (replan) instead
of `completed`, and mints a failed episode — erasing verified required success.

So the acceptance contract is:

  C1  `required` is a canonical bool; malformed/non-boolean declarations
      fail closed as REQUIRED (True).
  C2  A task whose REQUIRED steps are all verified-succeeded is finalized
      `completed`, even when OPTIONAL steps failed or skipped.
  C3  Positive control: verified required success completes (task + goal).
  C4  The completion verdict is stable across engine restart on the same store.
  C5  The persisted task row status is stable across repeated loads.

These are ordinary assertions, never xfail. RED = an open contract defect on the
tested SHA. Report/test only; no production edits. Private tempfile sandbox and
DB per case. Local simulation capabilities only; no network, no provider.

Marker: reuses `a15opt` (Agent 15 optional-semantics lane) so no `pyproject.toml`
edit is required (issue #79 §3 shared-file constraint). Select this file alone
with `pytest tests/test_agent15_outcome_contract_round6.py`.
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
    Actor,
    AutoApproveHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import PlanStep, StepStatus, VerificationPolicy

pytestmark = pytest.mark.a15opt

FS = "filesystem:path"
POSITIVE = {"completed", "succeeded", "recovered"}


class Lab:
    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="arion-a15oct-"))
        self.sandbox = self.root / "repo"
        self.sandbox.mkdir()
        self.db = self.root / "state.db"
        (self.sandbox / "a.txt").write_text("AAA\n", encoding="utf-8")
        (self.sandbox / "b.txt").write_text("BBB\n", encoding="utf-8")
        self._engines: list[Any] = []

    def engine(self, **kw: Any):
        kw.setdefault("db_path", str(self.db))
        kw.setdefault("sandbox_root", str(self.sandbox))
        kw.setdefault("policy", rw_policy())
        kw.setdefault("approval_handler", AutoApproveHandler())
        eng = build_engine(**kw)
        self._engines.append(eng)
        return eng

    def destroy(self) -> None:
        for eng in reversed(self._engines):
            try:
                eng.close()
            except Exception:
                pass
        shutil.rmtree(self.root, ignore_errors=True)


def rw_policy(**kw: Any) -> ResourcePolicy:
    kw.setdefault("allowed_scopes", {"filesystem:read", "filesystem:write"})
    kw.setdefault("boundaries", {FS: RelativePathBoundary()})
    kw.setdefault("risk_deny", set())
    kw.setdefault("risk_approve", {"high"})
    return ResourcePolicy(**kw)


def read_step(i: int, path: str) -> PlanStep:
    return PlanStep(index=i, intent="required read", capability="filesystem.read",
                    action="read", scope="filesystem:read", params={"path": path},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))


def failing_step(i: int, path: str = "b.txt") -> PlanStep:
    return PlanStep(index=i, intent="failing read", capability="a15oct.failing",
                    action="read", scope="filesystem:read", params={"path": path},
                    verification=VerificationPolicy("non_empty", {}))


def optional(step: PlanStep) -> PlanStep:
    step.required = False
    return step


def skipped(step: PlanStep) -> PlanStep:
    step.status = StepStatus.SKIPPED
    step.skipped_reason = "memory guidance"
    return step


class Failing:
    name = "a15oct.failing"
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
        raise CapabilityError("transient upstream I/O error")


@dataclass
class Verdict:
    case: str
    task: str
    goal: str
    progress: float
    steps: list[tuple[str, str]] = field(default_factory=list)
    required_flags: list[bool] = field(default_factory=list)

    def show(self) -> str:
        return (f"[{self.case}] task={self.task} goal={self.goal} "
                f"progress={self.progress:.2f}\n  steps={self.steps}\n"
                f"  required_flags={self.required_flags}")


def run_case(case: str, steps: list[PlanStep], *, with_failing: bool = False) -> Verdict:
    lab = Lab()
    try:
        eng = lab.engine()
        if with_failing:
            eng.registry.register(Failing())
        goal = eng.submit_goal("read a.txt")
        task = eng.create_task(goal, plan_version=1)
        task.steps = steps
        eng.storage.save_task(task)
        try:
            eng.run_task(task.id)
        except Exception:
            pass
        task = eng.storage.load_task(task.id)
        goal = eng.storage.load_goal(goal.id)
        latest = {"plan_version": 1,
                  "plan_summary": [{"index": s.index, "intent": s.intent,
                                    "capability": s.capability, "action": s.action,
                                    "optional": (not getattr(s, "required", True))}
                                   for s in steps]}
        res = DeterministicProgressEvaluator().evaluate(goal, [task], latest)
        return Verdict(case=case, task=task.status.value, goal=res.status,
                       progress=res.progress,
                       steps=[(s.action, s.status.value) for s in task.steps],
                       required_flags=[bool(getattr(s, "required", True)) for s in task.steps])
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# C1 — declaration normalization: canonical boolean, malformed fails closed
# ---------------------------------------------------------------------------


def test_required_flag_is_canonical_boolean() -> None:
    """C1a: `required` is a canonical bool on a fresh PlanStep."""
    assert PlanStep(index=0, intent="x", capability="c", action="read",
                    scope="filesystem:read", params={"path": "a.txt"}).required is True
    step = PlanStep(index=0, intent="x", capability="c", action="read",
                    scope="filesystem:read", params={"path": "a.txt"}, required=False)
    assert step.required is False
    assert isinstance(step.required, bool)


def test_malformed_required_declaration_fails_closed_as_required() -> None:
    """C1b: malformed/non-boolean `required` values fail closed as REQUIRED.

    Absent, string, None and int (non-bool) must all normalise to True so a
    malformed declaration never silently demotes required work to optional.
    """
    base = {"index": 0, "intent": "x", "capability": "c", "action": "read",
            "scope": "filesystem:read", "params": {"path": "a.txt"}}
    assert PlanStep.from_dict(dict(base)).required is True            # absent
    for bad in ("maybe", None, 1, 0, "true", [], {}):
        step = PlanStep.from_dict({**base, "required": bad})
        assert step.required is True, f"required={bad!r} must fail closed as True"


def test_required_optional_roundtrip_preserves_flag() -> None:
    """C1c: the flag survives a to_dict/from_dict round trip exactly."""
    opt = PlanStep(index=0, intent="x", capability="c", action="read",
                   scope="filesystem:read", params={"path": "a.txt"}, required=False)
    assert PlanStep.from_dict(opt.to_dict()).required is False
    req = PlanStep(index=0, intent="x", capability="c", action="read",
                   scope="filesystem:read", params={"path": "a.txt"}, required=True)
    assert PlanStep.from_dict(req.to_dict()).required is True


# ---------------------------------------------------------------------------
# C3 — positive control: verified required success completes
# ---------------------------------------------------------------------------


def test_control_verified_required_success_completes() -> None:
    """C3 (POSITIVE CONTROL): all-required verified work -> task + goal complete."""
    v = run_case("CONTROL all required verified",
                 [read_step(0, "a.txt"), read_step(1, "b.txt")])
    assert v.task == "completed", "positive control: required success must complete task\n" + v.show()
    assert v.goal == "completed", "positive control: required success must complete goal\n" + v.show()


# ---------------------------------------------------------------------------
# C2 — valid optional failure / skip must not erase verified required success
# ---------------------------------------------------------------------------


def test_valid_optional_failure_does_not_erase_required_success() -> None:
    """C2a (DEFECT on frozen 5c505a4): a FAILED optional step must not fail the task.

    Every REQUIRED step succeeded and verified; the task must finalize
    `completed` and the goal must reach `completed`. On the frozen baseline the
    task is wrongly finalized `failed`.
    """
    v = run_case("required success + optional FAILED",
                 [read_step(0, "a.txt"), optional(failing_step(1))], with_failing=True)
    assert v.required_flags == [True, False], "optional step must carry required=False\n" + v.show()
    assert v.task == "completed", (
        "C2a: a FAILED optional step erased verified required success.\n" + v.show())
    assert v.goal == "completed", (
        "C2a: goal not completed despite verified required success.\n" + v.show())


def test_valid_optional_skip_does_not_erase_required_success() -> None:
    """C2b (DEFECT on frozen 5c505a4): a SKIPPED optional step must not fail the task."""
    v = run_case("required success + optional SKIP",
                 [read_step(0, "a.txt"), optional(skipped(read_step(1, "b.txt")))])
    assert v.required_flags == [True, False], "optional step must carry required=False\n" + v.show()
    assert v.task == "completed", (
        "C2b: a SKIPPED optional step erased verified required success.\n" + v.show())
    assert v.goal == "completed", (
        "C2b: goal not completed despite verified required success.\n" + v.show())


# ---------------------------------------------------------------------------
# C4 — completion verdict stable across engine restart on the same store
# ---------------------------------------------------------------------------


def test_completion_verdict_stable_across_restart() -> None:
    """C4 (POSITIVE CONTROL): a fresh engine on the same store reproduces the
    completion verdict for verified required success."""
    lab = Lab()
    try:
        eng = lab.engine()
        goal = eng.submit_goal("read a.txt")
        task = eng.create_task(goal, plan_version=1)
        task.steps = [read_step(0, "a.txt"), read_step(1, "b.txt")]
        eng.storage.save_task(task)
        eng.run_task(task.id)
        first = eng.storage.load_task(task.id)
        eng.close()

        eng2 = lab.engine()  # new engine, same db_path
        second = eng2.storage.load_task(task.id)
        goal2 = eng2.storage.load_goal(goal.id)
        latest = {"plan_version": 1,
                  "plan_summary": [{"index": s.index, "optional": False} for s in second.steps]}
        res = DeterministicProgressEvaluator().evaluate(goal2, [second], latest)
        assert first.status.value == "completed", "pre-restart task must be completed\n" + str(first.status)
        assert second.status.value == "completed", "restart must reproduce completed task\n" + str(second.status)
        assert res.status == "completed", "restart must reproduce completed goal\n" + res.status
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# C5 — persisted task row stable across repeated loads
# ---------------------------------------------------------------------------


def test_persisted_task_status_stable_on_repeated_load() -> None:
    """C5: repeated loads of a finalized task return the same persisted status."""
    lab = Lab()
    try:
        eng = lab.engine()
        goal = eng.submit_goal("read a.txt")
        task = eng.create_task(goal, plan_version=1)
        task.steps = [read_step(0, "a.txt")]
        eng.storage.save_task(task)
        eng.run_task(task.id)
        statuses = {eng.storage.load_task(task.id).status.value for _ in range(5)}
        assert statuses == {"completed"}, f"persisted status not stable across loads: {statuses}"
    finally:
        lab.destroy()
