"""Round 3 coordination gates — permanent regression tests for defects that the
Round 3 cross-branch audit (Agent 1) reproduced on live candidate trees.

This module changes NO production code. It only reads the engine, the memory
store and the cognitive store, and it reuses the Round 2.1 / Round 2.2
harnesses so that every scenario is one already accepted as reproducible.

Four gates are open on this branch; they are registered in
``ROUND3_UNFIXED_GATES`` and pinned by ``xfail(strict=True)``. A strict xfail is
NOT a product pass: it is a permanent regression test that fails the suite
(XPASS) the moment the defect is fixed, which forces the gate to be removed
deliberately.

Two further gates (``ROUND3_CANDIDATE_GATES``) already hold on this branch and
are ordinary tests here; they fail on candidate trees today and must keep
passing when a fix is ported onto this branch.

Observed status (2026-12-04, local runs, no CI; `--runxfail`; FAIL = the
defect is present on that tree, ok = the gate holds there):

    tree    sha       G01   G02   G03   G04   G05   G06
    main    77dad38   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    PR#30   0b00b32   FAIL  FAIL  FAIL  ok    ok    FAIL
    a6      0ba6b8e   ok    FAIL  FAIL  FAIL  ok    ok
    a6r3    baa315b   ok    ok    FAIL  FAIL  ok    FAIL
    a3      0dae803   ok    ok    ok    FAIL  ok    ok
    a3r3    f10fda7   ok    ok    ok    FAIL  ok    ok
    a10     f52539d   ok    ok    ok    FAIL  FAIL  ok
    a10r3   1b1f691   ok    ok    ok    FAIL  FAIL  ok
    a11     865a55c   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a11r3   39ade73   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a12     62a5355   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a12r3   0a4c9b4   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a4      6a89076   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a4r3    127f475   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a8      cbd98b0   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a9      0ffa517   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a22r3   5a2714b   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a24     82b6673   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a27     5d0067f   FAIL  FAIL  FAIL  FAIL  ok    FAIL
    a19     3b7fb57   FAIL  FAIL  FAIL  FAIL  ok    FAIL

``a6`` = arena/37d122c8-arion @ 0ba6b8e (round 2.2), ``a6r3`` = the same branch
@ baa315b (round 3 candidate, PR #31), ``a3``/``a3r3`` = arena/b359d664-arion
@ 0dae803 / f10fda7, ``a10``/``a10r3`` = arena/b976ac2b-arion @ f52539d /
1b1f691, ``a11``/``a11r3`` = arena/9ec54f5d-arion @ 865a55c / 39ade73 (PR #29),
``a12``/``a12r3`` = arena/6e25153b-arion @ 62a5355 / 0a4c9b4, ``a4``/``a4r3`` =
arena/774aeba4-arion @ 6a89076 / 127f475, ``a8`` = arena/0078b87a-arion,
``a9`` = arena/39a8d010-arion (PR #28), ``a22r3`` = arena/c1c7c4b5-arion,
``a24`` = arena/ab1896cc-arion, ``a27`` = arena/d5a28be7-arion, ``a19`` =
arena/10181e62-arion. No tree passes all six gates; every branch that changes no
production reliability code (a4, a9, a12, a19, a22, a24, a27) inherits main's
five failures. The exact commands, failure reasons and raw outputs are in
``docs/agent_reports/evidence/round3-gate-matrix.txt``; the merge conflicts
between these heads are in ``docs/agent_reports/evidence/round3-conflict-matrix.txt``.
"""

from __future__ import annotations

import inspect
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

from arion.capabilities.registry import ActionSpec
from arion.state.models import (
    GoalStatus,
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)
from tests.test_round21_outcome_truth import (  # noqa: E402  (test-module helpers)
    CRASH_EXIT,
    FixedPlanner,
    _engine,
    _event_kinds,
    _knowledge,
    _read_step,
    _skipped,
)
from tests.test_round22_false_success_loop import (  # noqa: E402
    _concurrent_engine,
    _expire_leases,
    _kinds,
    _knowledge as _knowledge22,   # (episodes, guidance, beliefs)
    _resume_after_concurrent_crash,
)

ROUND3_UNFIXED_GATES: tuple[str, ...] = ()

ROUND3_FIXED_GATES: dict[str, tuple[str, ...]] = {
    "R3-G01-skipped-required-step-is-not-a-completed-task": (
        "test_g01_skipped_required_step_is_not_a_completed_task",
    ),
    "R3-G02-not-run-step-yields-no-capability-claim": (
        "test_g02_not_run_step_yields_no_capability_claim",
    ),
    "R3-G03-error-text-is-not-authorization-evidence": (
        "test_g03_error_text_is_not_authorization_evidence",
    ),
    "R3-G06-interrupted-step-is-not-replayed-without-an-explicit-retry-declaration": (
        "test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration",
    ),
}


# Hold on this branch; failing on candidate trees (see the table above).
ROUND3_CANDIDATE_GATES = (
    "R3-G04-skipped-required-work-reaches-a-terminal-goal-state",
    "R3-G05-episode-denial-provenance-requires-a-denial-event",
)

# Durable goal states in which a goal whose required work was never executed
# may rest. ACTIVE is excluded on purpose: an ACTIVE goal is re-planned and
# re-run by the next `run_goal` call.
_DURABLE_NON_SUCCESS = frozenset({
    GoalStatus.BLOCKED.value,
    GoalStatus.FAILED.value,
    GoalStatus.CANCELLED.value,
})


# --------------------------------------------------------------------------
# R3-G01 - a skipped REQUIRED step is not a completed task
# --------------------------------------------------------------------------


def test_g01_skipped_required_step_is_not_a_completed_task(tmp_path):
    """The milestone rule is "a skipped required operation cannot become a
    successful task or goal". The knowledge layer is already protected on
    PR #30 (episode `failed`, no positive guidance or belief) and the goal is
    blocked, but the durable TASK row is still `completed` and a
    `task.completed` event is still emitted, because the engine reads "no
    PENDING step" as "every step handled".

    Memory is disabled and the plan carries the skip itself, so the result
    does not depend on any guidance behaviour.
    """
    planner = FixedPlanner([_skipped(_read_step())], {"filesystem.read"})
    engine, _ = _engine(tmp_path, memory=False, planner=planner)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert [s.status for s in task.steps] == [StepStatus.SKIPPED]
        assert task.status != TaskStatus.COMPLETED, (
            "a task whose only required step was skipped is durably COMPLETED")
        assert "task.completed" not in _event_kinds(engine, task.id)
    finally:
        engine.close()


# --------------------------------------------------------------------------
# R3-G02 - a step that never ran yields no claim about its capability
# --------------------------------------------------------------------------


def test_g02_not_run_step_yields_no_capability_claim(tmp_path):
    """After the R22-C08 concurrent crash the required step never reached a
    terminal state. Closing the false POSITIVE (no "achievable") is not
    enough: a capability-level claim of any polarity ("achievable", "fails",
    "not permitted") about work that never executed is unsupported knowledge.
    Agent 6's round-2.2 tree closes the positive leak and opens a negative one
    ("probe.pair/get on None fails (execution)").

    A fix may instead re-execute the interrupted idempotent read (Agent 6's
    round-3 recovery does). That is legitimate only with a real result and a
    real verification verdict, and the capability must then not be recorded as
    failing or as denied.
    """
    engine, storage, capability, task_id, goal_id = _resume_after_concurrent_crash(tmp_path)
    try:
        _expire_leases(engine, goal_id)
        task = engine.run_task(task_id)
        _, guidance, beliefs = _knowledge22(engine, "probe both")
        if "slow" not in capability.calls:
            claims = [b.statement for b in beliefs if "probe.pair" in b.statement]
            assert not claims, f"beliefs about a capability that never executed: {claims}"
            scoped = [g for g in guidance if getattr(g, "capability", None) == "probe.pair"]
            assert not scoped, f"guidance about a capability that never executed: {scoped}"
        else:
            step = task.steps[1]
            assert step.status == StepStatus.SUCCEEDED, step.status
            assert step.result is not None
            assert "verification.passed" in _kinds(engine, task.id)
            negative = [b.statement for b in beliefs if "probe.pair" in b.statement
                        and ("fails" in b.statement or "not permitted" in b.statement)]
            assert not negative, f"negative claims about a capability that just succeeded: {negative}"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# R3-G03 - error text is not authorization evidence
# --------------------------------------------------------------------------


class _UpstreamWording:
    """Fails for a NON-authorization reason whose message contains the words
    an authorization denial would use ("not permitted")."""

    name = "probe.upstream"
    description = "fails with upstream wording"
    actions = [ActionSpec(
        name="get", description="get", required_scope="filesystem:read", risk="low",
        side_effects="read_only", param_schema={},
        default_verification={"policy": "non_empty"},
    )]

    def execute(self, action, params):
        raise RuntimeError("remote service: operation not permitted by upstream provider")


def test_g03_error_text_is_not_authorization_evidence(tmp_path):
    """R21-C05 in its textual form: a classification that infers DENIED from
    substrings of an error message ("not permitted", "outside boundary", ...)
    turns any upstream error with that wording into a permission denial.
    Agent 6's candidate passes R21-C05 and still mints
    "is not permitted by current policy" plus "This goal requires
    authorization the current policy does not grant." (0.9) here.
    """
    step = PlanStep(
        index=0, intent="probe", capability="probe.upstream", action="get",
        scope="filesystem:read", params={},
        verification=VerificationPolicy("non_empty"), max_attempts=1,
    )
    engine, _ = _engine(tmp_path, planner=FixedPlanner([step], {"probe.upstream"}),
                        capabilities=[_UpstreamWording()])
    try:
        goal = engine.submit_goal("probe the upstream tool")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert not [e for e in engine.storage.list_events(task.id)
                    if e.kind in ("permission.denied", "approval.denied")], (
            "precondition: no authorization decision was made")
        assert getattr(task.steps[0], "outcome", None) != "denied"
        assert not [e for e in engine.storage.list_events(task.id)
                    if e.kind in ("task.failed", "task.completed", "task.outcome")
                    and (e.detail or {}).get("outcome") == "denied"]
        episodes, _, guidance, beliefs = _knowledge(engine, "probe the upstream tool")
        assert [e.outcome for e in episodes] != ["denied"], (
            "an execution failure was recorded as an authorization denial")
        assert not [g for g in guidance if getattr(g, "strategy", None) == "defer"]
        wrong = [b.statement for b in beliefs
                 if "not permitted" in b.statement.lower()
                 or "requires authorization" in b.statement.lower()]
        assert not wrong, f"permission beliefs without an authorization decision: {wrong}"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# R3-G04 - skipped required work reaches a durable goal state (no livelock)
# --------------------------------------------------------------------------


def test_g04_skipped_required_work_reaches_a_terminal_goal_state(tmp_path):
    """A plan whose required step is skipped must put the goal into a durable
    non-success state. Leaving it ACTIVE makes every later `run_goal` call
    re-plan, re-skip and record another failed task and episode without bound
    (observed on Agent 6's candidate: 6 calls -> 6 tasks, 6 episodes, goal
    still ACTIVE). `main` fails this gate for the opposite reason: it reports
    the goal COMPLETED. This branch already satisfies the gate (F03 blocks the
    goal with `work_skipped`), so it is an ordinary test here.
    """
    planner = FixedPlanner([_skipped(_read_step())], {"filesystem.read"})
    engine, _ = _engine(tmp_path, memory=False, planner=planner)
    try:
        goal = engine.submit_goal("read notes.txt")
        final = engine.run_goal(goal.id)
        for _ in range(2):                       # bounded number of re-invocations
            if final.status.value in _DURABLE_NON_SUCCESS:
                break
            final = engine.run_goal(goal.id)
        assert final.status.value in _DURABLE_NON_SUCCESS, (
            f"goal with skipped required work is still {final.status.value!r}")
        before = len(engine.goal_manager.task_history(goal.id))
        engine.run_goal(goal.id)
        after = len(engine.goal_manager.task_history(goal.id))
        assert after == before, (
            f"a durable non-success goal created {after - before} further task(s)")
    finally:
        engine.close()


# --------------------------------------------------------------------------
# R3-G05 - denial provenance requires a denial event
# --------------------------------------------------------------------------


def test_g05_episode_denial_provenance_requires_a_denial_event(tmp_path):
    """An episode may list a step under `verification["denied"]` only when the
    authorization layer refused that step. Agent 10's candidate derives the
    list from EVERY event that carries a `step_id` (no event-kind filter), so
    an ordinary execution failure is recorded as a denial. Trees that do not
    record a `denied` list at all satisfy this gate vacuously; it exists to
    keep a candidate implementation honest.
    """
    engine, _ = _engine(tmp_path)
    try:
        goal = engine.submit_goal("read notes.txt")
        engine.run_goal(goal.id)          # the read really fails: not a file
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
        assert not [e for e in engine.storage.list_events(task.id)
                    if e.kind in ("permission.denied", "approval.denied")]
        episodes, _, _, _ = _knowledge(engine, "read notes.txt")
        episode = next(e for e in episodes if e.task_id == task.id)
        assert episode.outcome != "denied"
        denied = (episode.verification or {}).get("denied", [])
        assert denied == [], f"steps recorded as denied without a denial event: {denied}"
    finally:
        engine.close()


# --------------------------------------------------------------------------
# R3-G06 - an interrupted step is not replayed on defaulted semantics
# --------------------------------------------------------------------------


class _UndeclaredEffect:
    """Read-only by declaration, effectful in reality.

    The ActionSpec omits `retry_safe` and `idempotent`, so both take their
    dataclass defaults (True), and `side_effects` is the default
    "read_only". Every call appends one line to an external log, so the action
    is NOT idempotent; the author simply never declared it. The slow call
    waits until its own step is DURABLY `running` (a sibling worker's save has
    persisted the shared task), applies its effect, then kills the process.
    """

    name = "probe.undeclared"
    description = "read-only by declaration, effectful in reality"
    actions = [ActionSpec(
        name="apply", description="apply", required_scope="filesystem:read", risk="low",
        side_effects="read_only",
        param_schema={"which": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, root: Path, die: bool):
        self.root = root
        self.die = die
        self.calls: list[str] = []

    def _effect(self, line: str) -> None:
        with (self.root / "effects.log").open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
            fh.flush()
            os.fsync(fh.fileno())

    def _durable_status(self) -> str:
        task_id = (self.root / "task-id.txt").read_text(encoding="utf-8")
        con = sqlite3.connect(str(self.root / "r21.db"))
        try:
            row = con.execute(
                "SELECT snapshot FROM tasks WHERE id=?", (task_id,)).fetchone()
        finally:
            con.close()
        return json.loads(row[0])["steps"][1]["status"]

    def execute(self, action, params):
        which = params["which"]
        self.calls.append(which)
        if which == "slow" and self.die:
            # Crash model: wait until this step is DURABLY `running` (a sibling
            # worker's save has persisted the shared task), apply the effect,
            # then kill the process before any outcome is recorded.
            (self.root / "slow_inflight").write_text("1", encoding="utf-8")
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if self._durable_status() == "running":
                    self._effect("SLOW")
                    os._exit(CRASH_EXIT)
                time.sleep(0.01)
            raise AssertionError("sibling save never persisted the in-flight step")
        if which == "slow":
            # Resume: a replayed call applies the effect again, immediately.
            self._effect("SLOW")
            return {"slow": True}
        # Wait until the slow call is in flight, so that this worker's save
        # persists the slow step's RUNNING status (the crash model of
        # tests/test_round22_false_success_loop.py::PairProbe).
        while not (self.root / "slow_inflight").exists():
            time.sleep(0.01)
        self._effect("FAST")
        return {"fast": True}


def _undeclared_steps():
    return [
        PlanStep(index=i, intent=f"apply {which}", capability="probe.undeclared",
                 action="apply", scope="filesystem:read", params={"which": which},
                 verification=VerificationPolicy("non_empty"), max_attempts=1)
        for i, which in enumerate(("fast", "slow"))
    ]


_UNDECLARED_CHILD = """
import sys
from pathlib import Path
sys.path.insert(0, {repo!r})
import importlib
mod = importlib.import_module("tests.test_round3_coordination_gates")
mod._undeclared_crash_child(Path({root!r}))
"""


def _undeclared_crash_child(root: Path) -> None:
    capability = _UndeclaredEffect(root, die=True)
    engine, storage = _concurrent_engine(
        root, capability, FixedPlanner(_undeclared_steps(), {"probe.undeclared"}))
    goal = engine.submit_goal("apply both")
    task = engine.create_task(goal)
    task.steps = _undeclared_steps()
    storage.save_task(task)
    (root / "task-id.txt").write_text(task.id, encoding="utf-8")
    (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    engine.run_task(task.id)
    raise AssertionError("child should have died inside the slow capability")


def _effect_lines(root: Path) -> list[str]:
    log = root / "effects.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def test_g06_interrupted_step_is_not_replayed_without_an_explicit_retry_declaration(tmp_path):
    """Agent 6's round-3 recovery re-dispatches an interrupted step when the
    action "declares" `retry_safe AND idempotent AND side_effects in
    {none, read_only}`. `ActionSpec` defaults all three to the permissive
    value, so an author who never declared anything is treated as if they had
    declared the action replay-safe, and a non-idempotent effect is applied a
    second time after a crash.

    Contract: an interrupted attempt may be re-dispatched only when the
    action's spec EXPLICITLY declares retry-safe, idempotent and effect-free
    semantics. Undeclared is unknown, and unknown is fenced (in doubt), never
    replayed. An implementation that never replays (leaves the step
    non-terminal and refuses to complete the task) also satisfies this gate.

    Two distinct failure modes are observed (see probe_g06.py in
    docs/agent_reports/evidence/round3-probes/): ``a6r3`` re-dispatches the
    step and applies the effect a second time; ``main`` / PR #30 / a11 / a12 /
    a4 / a8 / a27 apply it once but still report the task COMPLETED while the
    step is durably ``running``. ``a3``, ``a3r3`` and ``a10`` fence: the task
    fails and the capability is never called again.
    """
    repo = Path(__file__).resolve().parent.parent
    child = subprocess.run(
        [sys.executable, "-c", _UNDECLARED_CHILD.format(repo=str(repo), root=str(tmp_path))],
        capture_output=True, text=True, timeout=120, cwd=str(repo),
    )
    assert child.returncode == CRASH_EXIT, child.stdout[-2000:] + child.stderr[-2000:]
    assert _effect_lines(tmp_path).count("SLOW") == 1, (
        "precondition: the interrupted effect was applied exactly once")

    capability = _UndeclaredEffect(tmp_path, die=False)
    engine, storage = _concurrent_engine(
        tmp_path, capability, FixedPlanner(_undeclared_steps(), {"probe.undeclared"}))
    try:
        goal_id = (tmp_path / "goal-id.txt").read_text(encoding="utf-8")
        task_id = (tmp_path / "task-id.txt").read_text(encoding="utf-8")
        _expire_leases(engine, goal_id)
        task = engine.run_task(task_id)
        applied = _effect_lines(tmp_path).count("SLOW")
        assert applied == 1, f"the interrupted effect was applied {applied} times"
        assert task.status != TaskStatus.COMPLETED, (
            "a task with an interrupted required step was reported completed")
    finally:
        engine.close()


# --------------------------------------------------------------------------
# registry integrity
# --------------------------------------------------------------------------


# gate registry
# --------------------------------------------------------------------------
#
# Every gate that was confirmed as a defect and is now fixed has no xfail
# marker: its test is an ordinary permanent regression test that must pass.
# A gate leaves the registry only together with its fix; the registry check
# below keeps the mapping between gate ids and tests exact.


def test_every_registered_gate_has_a_strict_xfail_test():
    """ROUND3: no unfixed gate is left, and every fixed gate is pinned by a
    real (non-xfail) test of its own."""
    import inspect
    module = sys.modules[__name__]
    source = inspect.getsource(module)
    xfailed = {name for name, obj in vars(module).items()
               if name.startswith("test_")
               and getattr(obj, "pytestmark", ())
               and any(m.name == "xfail" for m in obj.pytestmark)}
    assert not xfailed, f"gates still marked xfail: {sorted(xfailed)}"
    assert not ROUND3_UNFIXED_GATES, f"ROUND3_UNFIXED_GATES is not empty"
    for gate, tests in ROUND3_FIXED_GATES.items():
        assert tests, gate
        for name in tests:
            assert callable(getattr(module, name, None)), f"{gate}: missing {name}"
            assert name not in xfailed, f"{gate}: {name} is still xfail"
            assert f"def {name}(" in source, f"{gate}: {name} is not defined here"

