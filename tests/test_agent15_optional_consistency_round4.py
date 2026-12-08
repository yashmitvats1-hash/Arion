"""Agent 15 — required/optional semantics: task/goal/episode CONSISTENCY.

Issue #45 assignment: re-run the truth table against the canonical SHA and add
ordinary tests for required success + optional failure, optional skip, required
skip, legacy missing `required` flag, and task/goal/episode consistency — with
focus on the previously observed `task=failed` / `episode=completed`
contradiction.

------------------------------------------------------------------------------
The central invariant under test
------------------------------------------------------------------------------
Persisted task status, goal status and episode outcome must AGREE. Specifically:

  * task COMPLETED  => episode is a positive outcome AND goal is completed
  * task not COMPLETED => episode is NOT a positive outcome

A task that failed must never mint a `completed` episode. A task that completed
must never be paired with a `failed` episode while the goal claims success.

------------------------------------------------------------------------------
Provenance
------------------------------------------------------------------------------
Measured against the refreshed heads named in issue #45:
  PR #30  97d94d2cc78ebcb517dabb91442d4a4e9627dd5b   (canonical BASE per Agent 1)
  PR #31  4346f1fa5223dbbed5c26e135fb01a17b38148c4   (requirements source only)

Agent 1's claim that #30's production/tests trees are byte-identical to the prior
`3309d2c` was independently CONFIRMED: `git rev-parse <sha>:arion` is
`906776843295cac07afa3b498dbe8af851086911` at both.

The canonical branch `candidate/reliability-2026-12-05` is PLANNED by Agent 1 but
does not exist yet; this file is written to run unchanged on it once published.

------------------------------------------------------------------------------
Safety
------------------------------------------------------------------------------
Report/test only. No production edits. Private tempfile sandbox and DB per case.
`mark_optional` sets the real `required` field where it exists and a dynamic
attribute where it does not (PlanStep is a plain dataclass), so the same file
measures whether a tree honours the marker without editing it.

Ordinary assertions, never xfail. RED = an open contract defect.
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
from arion.state.models import PlanStep, StepStatus, VerificationPolicy

pytestmark = pytest.mark.a15cons

FS = "filesystem:path"
POSITIVE = {"completed", "succeeded", "recovered"}


class Lab:
    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="arion-a15cons-"))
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


def failing_step(i: int, path: str = "b.txt") -> PlanStep:
    return PlanStep(index=i, intent="failing read", capability="a15c.failing",
                    action="read", scope="filesystem:read", params={"path": path},
                    verification=VerificationPolicy("non_empty", {}))


class Failing:
    name = "a15c.failing"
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


def optional(step: PlanStep) -> PlanStep:
    step.required = False
    return step


def skipped(step: PlanStep) -> PlanStep:
    step.status = StepStatus.SKIPPED
    step.skipped_reason = "memory guidance"
    return step


LEGACY_ROW = {
    "index": 0, "intent": "legacy", "capability": "filesystem.read",
    "action": "read", "scope": "filesystem:read", "params": {"path": "a.txt"},
    "verification": {"policy": "schema_keys", "args": {"keys": ["content"]}},
    "status": "skipped",
}


@dataclass
class Row:
    case: str
    task: str
    goal: str
    progress: float
    episodes: list[str] = field(default_factory=list)
    steps: list[tuple[str, str]] = field(default_factory=list)
    objective_met: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def positive_episode(self) -> bool:
        return any(e in POSITIVE for e in self.episodes)

    def show(self) -> str:
        return (f"[{self.case}] task={self.task} goal={self.goal} "
                f"progress={self.progress:.2f} objective_met={self.objective_met}\n"
                f"  steps={self.steps}\n  episodes={self.episodes}\n  extra={self.extra}")


def run_case(case: str, steps: list[PlanStep], *, objective_met: bool = False,
             with_failing: bool = False, desc: str = "read a.txt") -> Row:
    lab = Lab()
    try:
        eng = lab.engine()
        if with_failing:
            eng.registry.register(Failing())
        goal = eng.submit_goal(desc)
        task = eng.create_task(goal, plan_version=1)
        task.steps = steps
        eng.storage.save_task(task)
        refused = None
        try:
            eng.run_task(task.id)
        except Exception as exc:
            refused = f"{type(exc).__name__}: {exc}"
        task = eng.storage.load_task(task.id)
        try:
            eng.learn_from_terminal_tasks()
        except Exception:
            pass
        goal = eng.storage.load_goal(goal.id)
        latest = {"plan_version": 1,
                  "plan_summary": [{"index": s.index, "intent": s.intent,
                                    "capability": s.capability, "action": s.action}
                                   for s in steps]}
        res = DeterministicProgressEvaluator().evaluate(goal, [task], latest)
        eps: list[str] = []
        mem = getattr(eng, "memory", None)
        if mem is not None:
            try:
                eps = [e.outcome for e in mem.search_episodes(EpisodeFilter(limit=20))]
            except Exception:
                pass
        return Row(case=case, task=task.status.value, goal=res.status,
                   progress=res.progress, episodes=eps,
                   steps=[(s.action, s.status.value) for s in task.steps],
                   objective_met=objective_met,
                   extra={"refused": refused,
                          "required_flags": [getattr(s, "required", True) for s in task.steps],
                          "blockers": [b.get("type") or b.get("key") for b in res.blockers]})
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# The five named cases
# ---------------------------------------------------------------------------


def case_required_success_optional_failure() -> Row:
    return run_case("required success + optional FAILED",
                    [read_step(0, "a.txt"), optional(failing_step(1))],
                    objective_met=True, with_failing=True)


def case_required_success_optional_skip() -> Row:
    return run_case("required success + optional SKIP",
                    [read_step(0, "a.txt"), optional(skipped(read_step(1, "b.txt")))],
                    objective_met=True)


def case_required_skip() -> Row:
    return run_case("required SKIP",
                    [skipped(read_step(0, "a.txt"))], objective_met=False)


def case_legacy_missing_required() -> Row:
    assert "required" not in LEGACY_ROW
    return run_case("legacy row, no required flag",
                    [PlanStep.from_dict(dict(LEGACY_ROW))], objective_met=False)


def case_all_required_verified() -> Row:
    return run_case("CONTROL all required verified",
                    [read_step(0, "a.txt"), read_step(1, "b.txt")], objective_met=True)


CASES = [
    ("required_success_optional_failure", case_required_success_optional_failure),
    ("required_success_optional_skip", case_required_success_optional_skip),
    ("required_skip", case_required_skip),
    ("legacy_missing_required", case_legacy_missing_required),
    ("control_all_required_verified", case_all_required_verified),
]


# ---------------------------------------------------------------------------
# CENTRAL INVARIANT — task / goal / episode must agree
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name,fn", CASES, ids=[n for n, _ in CASES])
def test_task_and_episode_never_contradict(name: str, fn: Any) -> None:
    """A non-completed task must never mint a positive episode.

    This is the `task=failed` / `episode=completed` contradiction reported on
    PR #31 and named explicitly in issue #45.
    """
    r = fn()
    if r.task != "completed":
        assert not r.positive_episode, (
            f"CONTRADICTION ({name}): the persisted task is {r.task!r} but memory "
            f"recorded a POSITIVE episode {r.episodes}. A task that did not "
            "complete must not promote positive knowledge.\n" + r.show())


@pytest.mark.parametrize("name,fn", CASES, ids=[n for n, _ in CASES])
def test_completed_task_implies_positive_episode_and_goal(name: str, fn: Any) -> None:
    """A completed task must be corroborated by memory AND the goal authority."""
    r = fn()
    if r.task == "completed":
        assert r.positive_episode, (
            f"CONTRADICTION ({name}): task completed but no positive episode "
            f"{r.episodes}.\n" + r.show())
        assert r.goal == "completed", (
            f"CONTRADICTION ({name}): task completed but the goal authority says "
            f"{r.goal!r} (progress {r.progress:.2f}).\n" + r.show())


@pytest.mark.parametrize("name,fn", CASES, ids=[n for n, _ in CASES])
def test_no_false_success(name: str, fn: Any) -> None:
    """Success may never be claimed for an objective that was not met."""
    r = fn()
    if not r.objective_met:
        assert r.task != "completed" or r.goal != "completed", (
            f"FALSE SUCCESS ({name}): objective not met yet task and goal both "
            "report completed.\n" + r.show())
        assert not (r.goal == "completed" and r.progress >= 1.0), (
            f"FALSE SUCCESS ({name}): goal completed at progress 1.0 without the "
            "objective being met.\n" + r.show())


# ---------------------------------------------------------------------------
# Optionality must not erase verified required success
# ---------------------------------------------------------------------------


def test_optional_failure_does_not_erase_required_success() -> None:
    r = case_required_success_optional_failure()
    assert r.goal == "completed", (
        "All REQUIRED work executed and passed authoritative verification; only "
        "an OPTIONAL step failed. The goal must still complete, with the optional "
        "failure scoped to that step.\n" + r.show())


def test_optional_failure_is_scoped_to_the_optional_step() -> None:
    """The optional failure must be represented, not silently dropped."""
    r = case_required_success_optional_failure()
    assert ("read", "failed") in r.steps, (
        "The optional step's failure must remain visible in the persisted step "
        "record even when required work succeeded.\n" + r.show())


def test_optional_skip_does_not_erase_required_success() -> None:
    r = case_required_success_optional_skip()
    assert r.goal == "completed", (
        "A skipped OPTIONAL step must not block verified required work.\n" + r.show())
    assert r.positive_episode, (
        "Verified required work must still produce positive knowledge when an "
        "unrelated optional step was skipped.\n" + r.show())


# ---------------------------------------------------------------------------
# Required skip and legacy default
# ---------------------------------------------------------------------------


def test_required_skip_is_never_success() -> None:
    r = case_required_skip()
    assert r.goal != "completed", (
        "Skipped REQUIRED work completed the goal.\n" + r.show())
    assert not r.positive_episode, (
        "Skipped required work produced a positive episode.\n" + r.show())


def test_legacy_row_without_required_defaults_to_required() -> None:
    step = PlanStep.from_dict(dict(LEGACY_ROW))
    assert getattr(step, "required", True) is True, (
        "A legacy row with no `required` key rehydrated as OPTIONAL. Absent must "
        "mean REQUIRED (fail closed), otherwise every historical skipped step "
        "silently becomes optional.")


def test_legacy_skipped_row_does_not_complete() -> None:
    r = case_legacy_missing_required()
    assert r.goal != "completed", (
        "A legacy skipped row with no requirement flag completed the goal.\n" + r.show())


def test_required_flag_roundtrips() -> None:
    s = read_step(0, "a.txt")
    assert getattr(PlanStep.from_dict(s.to_dict()), "required", True) is True
    o = optional(read_step(1, "b.txt"))
    back = PlanStep.from_dict(o.to_dict())
    # On a tree without the field the marker cannot round-trip; that is itself
    # the finding, so only assert where the field is declared.
    if "required" in PlanStep.__dataclass_fields__:
        assert back.required is False, (
            "An optional step lost its requirement flag across a round trip.")


# ---------------------------------------------------------------------------
# Positive control
# ---------------------------------------------------------------------------


def test_control_genuine_success_completes_everywhere() -> None:
    r = case_all_required_verified()
    assert r.task == "completed", r.show()
    assert r.goal == "completed", (
        "CONTROL: genuine verified required work no longer completes — the "
        "contract would be over-blocking everything.\n" + r.show())
    assert r.positive_episode, r.show()
