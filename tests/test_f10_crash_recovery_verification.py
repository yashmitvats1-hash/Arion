"""F10 crash-recovery VERIFICATION (issue #22 Task 3).

Executable evidence for ``F10_CRASH_RECOVERY_VERIFICATION.md``.  Every test
here maps to a numbered claim in that report; the report cites the test by
node id.  Items already pinned by earlier suites are re-verified there and
cited by the report rather than duplicated here (journal-capable storage
without a recovery registry -> ``test_mutation_recovery_invariant.py``;
missing/raising/malformed enumeration at dispatch and resume ->
``test_journal_interface_adapters.py``; fresh authorization after
acknowledgement -> ``test_recovery_ack_fresh_authorization.py``; the
child-process hard crash -> ``test_mutation_crash_integrity.py``).

What this module adds:

* the enumeration contract as a table (absent / raising / malformed / None
  are UNUSABLE; an EMPTY list is usable and means "no intents");
* the full crash-window map W0-W9 for a replay-unsafe mutation, each window
  driven by a deterministic interposition at the exact boundary;
* W6 - the defect found by this verification: the journal row was settled
  BEFORE the step outcome was durable for steps with no lockable resource,
  and a settled row was read as "nothing in doubt".  Resume then failed the
  step as a CLEAN failure and the goal replanned, applying a replay-unsafe
  external side effect a second time with no operator acknowledgement;
* orphan intents (durable terminal step + open row): never fenced, never
  replayed, and left open as bookkeeping residue;
* recovery-row uniqueness (one REQUIRED row per (task, step), however many
  times the fence runs; one row per step when several are in doubt);
* acknowledgement and blocker clearing, including a crash between the
  durable transition and the blocker mirror;
* SQLite WAL + synchronous=FULL measured on the actual connection, and the
  journal row surviving a hard ``os._exit``;
* at-most-once per (task, step) LIFETIME - not per attempt - and the
  explicitly non-guaranteed "exactly once" external side effect.
"""

from __future__ import annotations

import copy
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.registry import ActionSpec
from arion.orchestration.authz import (
    AutoApproveHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.intents import (
    INTENT_IN_FLIGHT,
    INTENT_SETTLED,
    MutationIntent,
    MutationIntentError,
)
from arion.state.models import PlanStep, VerificationPolicy
from arion.state.recovery import RecoveryStatus
from arion.state.store import SQLiteStorage

FS = "filesystem:path"
OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)


class _SimulatedCrash(BaseException):
    """Hard-death model: bypasses every ``except Exception`` handler."""


# --------------------------------------------------------------------------- #
# capabilities / planners / engines
# --------------------------------------------------------------------------- #


class _ExternalEffect:
    """Irreversible external side effect with NO lockable resource.

    ``resource_kind``/``resource_param`` are deliberately absent: this is the
    shape of a real external effect (a message sent, a payment queued) and it
    is the configuration in which the W6 window is reachable, because the
    durable step outcome is then written by the CALLER after
    ``_execute_with_retries`` has already settled the journal row.
    """

    name = "probe.external"
    description = "test-only irreversible external effect (no lockable resource)"
    actions = [ActionSpec(
        name="apply", description="irreversible external effect",
        required_scope="probe:write", risk="low", side_effects="irreversible",
        reversible=False, idempotent=False, retry_safe=False,
        param_schema={"note": {"type": "string", "required": True}},
        default_verification={"policy": "non_empty"},
    )]

    def __init__(self, log: Path, crash: str | None = None,
                 hard_exit: int | None = None):
        self.log = log
        self.crash = crash          # None | "before_effect" | "after_effect"
        self.hard_exit = hard_exit  # os._exit code: a REAL crash (child process)
        self.calls = 0

    def _die(self):
        if self.hard_exit is not None:
            import os
            os._exit(self.hard_exit)
        raise _SimulatedCrash()

    def execute(self, action, params):
        self.calls += 1
        if self.crash == "before_effect":
            self._die()
        with self.log.open("a", encoding="utf-8") as fh:
            fh.write(params["note"] + "\n")
        if self.crash == "after_effect":
            self._die()
        return {"applied": True, "note": params["note"]}

    def observe_effect(self, action, params):
        """Separate, read-only observation of the external effect.

        The effect is not bytes at a path the engine could read back itself
        (this capability declares no resource kind), so the engine asks for
        this observation. The executor's own report is never evidence for a
        mutation: only what the durable effect log shows now counts.
        """
        try:
            lines = self.log.read_text(encoding="utf-8").splitlines()
        except OSError:
            return False
        return params["note"] in lines


class _FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _external_step(index: int = 0, note: str = "EFFECT") -> PlanStep:
    return PlanStep(
        index=index, intent=f"external effect {index}",
        capability="probe.external", action="apply", scope="probe:write",
        params={"note": note}, verification=VerificationPolicy("non_empty"),
    )


def _append_step(index: int = 0, path: str = "journal.txt", content: str = "A") -> PlanStep:
    return PlanStep(
        index=index, intent="append journal", capability="filesystem.append",
        action="append", scope="filesystem:write",
        params={"path": path, "content": content, "create": False},
        verification=VerificationPolicy("non_empty"),
    )


def _policy():
    return ResourcePolicy(
        allowed_scopes={"probe:write", "filesystem:write"},
        boundaries={FS: RelativePathBoundary()},
        risk_deny=set(),
        risk_approve=set(),          # no approval seam: the windows are the subject
    )


def _build(root: Path, steps, required, *, capability=None):
    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    engine = build_engine(
        root / "arion.db", sandbox,
        planner=_FixedPlanner(steps, required),
        policy=_policy(), approval_handler=AutoApproveHandler(),
        model_config=OFFLINE_MODEL_CONFIG,
    )
    engine.registry.register(FilesystemAppendCapability(sandbox))
    if capability is not None:
        engine.registry.register(capability)
    return engine, sandbox


def _expire_leases(engine, goal_id):
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    engine.storage.reclaim_expired(now=future)
    engine.storage.reclaim_expired(
        now=future, resource_kind="arion:goal-run", resource=goal_id)
    engine.scheduler_registry.reclaim_stale(now=future)


def _effects(root: Path) -> list[str]:
    log = root / "effects.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def _recoveries(engine, **filters):
    return engine.recovery_store.list_recoveries(**filters)


def _required(engine, **filters):
    return [r for r in _recoveries(engine, **filters)
            if r.status == RecoveryStatus.REQUIRED]


# --------------------------------------------------------------------------- #
# 1. enumeration contract: absent / raising / malformed / None vs EMPTY
# --------------------------------------------------------------------------- #


class _JournalAdapter:
    """Storage proxy: blocks or replaces selected journal methods."""

    def __init__(self, inner, blocked=(), broken=None):
        self._inner = inner
        self._blocked = frozenset(blocked)
        self._broken = dict(broken or {})

    def __getattr__(self, name):
        if name in self._blocked:
            raise AttributeError(name)
        if name in self._broken:
            return self._broken[name]
        return getattr(self._inner, name)


def _raising_lister(**_kwargs):
    raise RuntimeError("enumeration unavailable (test)")


def _malformed_lister(**_kwargs):
    return [SimpleNamespace(step_index="not-an-int")]


def _none_lister(**_kwargs):
    return None


def _empty_lister(**_kwargs):
    return []


def _task_with_step(engine, goal, step):
    from arion.state.models import Task, TaskStatus, new_id
    task = Task(
        id=new_id("task"), goal_id=goal.id, description="probe",
        steps=[step], status=TaskStatus.RUNNING,
    )
    engine.storage.save_task(task)
    return task


@pytest.mark.parametrize(
    "adapter_kwargs",
    [
        {"blocked": {"list_mutation_intents"}},
        {"broken": {"list_mutation_intents": _raising_lister}},
        {"broken": {"list_mutation_intents": _malformed_lister}},
        {"broken": {"list_mutation_intents": _none_lister}},
    ],
    ids=["absent", "raising", "malformed", "returns-none"],
)
def test_unusable_enumeration_is_unknown_never_empty(tmp_path, adapter_kwargs):
    """absent / raising / malformed / None -> None (UNKNOWN) for BOTH the
    open-only probe and the all-rows fence enumeration.  None is never read
    as "no intents"."""
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"})
    try:
        goal = engine.submit_goal("probe")
        task = _task_with_step(engine, goal, _external_step())
        inner = engine.storage
        engine.storage = _JournalAdapter(inner, **adapter_kwargs)
        assert engine._journal_open_steps(task) is None
        assert engine._in_doubt_steps(task) is None
    finally:
        engine.close()


@pytest.mark.parametrize(
    "adapter_kwargs",
    [
        {"blocked": {"list_mutation_intents"}},
        {"broken": {"list_mutation_intents": _raising_lister}},
        {"broken": {"list_mutation_intents": _malformed_lister}},
        {"broken": {"list_mutation_intents": _none_lister}},
    ],
    ids=["absent", "raising", "malformed", "returns-none"],
)
def test_all_rows_enumeration_is_unknown_when_unusable(tmp_path, adapter_kwargs):
    """The all-rows enumeration the resume fence uses has the same contract:
    unusable -> None, never "no intents"."""
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"})
    try:
        goal = engine.submit_goal("probe")
        task = _task_with_step(engine, goal, _external_step())
        engine.storage = _JournalAdapter(engine.storage, **adapter_kwargs)
        assert engine._journal_steps(task, open_only=False) is None
        assert engine._journal_steps(task, open_only=True) is None
    finally:
        engine.close()


def test_empty_enumeration_is_usable_and_means_no_intents(tmp_path):
    """An EMPTY list is a valid answer, not an unusable journal: the guard
    must not over-block, and the fence must report nothing in doubt."""
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"})
    try:
        goal = engine.submit_goal("probe")
        task = _task_with_step(engine, goal, _external_step())
        inner = engine.storage
        engine.storage = _JournalAdapter(
            inner, broken={"list_mutation_intents": _empty_lister})
        assert engine._journal_open_steps(task) == set()
        assert engine._in_doubt_steps(task) == []
        # and the dispatch guard accepts it: the row is written to the real store
        spec = engine.registry.action_spec("probe.external", "apply")
        engine._persist_mutation_intent(task, task.steps[0], spec)
        assert len(inner.list_mutation_intents(task_id=task.id)) == 1
    finally:
        engine.close()


def test_empty_all_rows_enumeration_is_usable(tmp_path):
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"})
    try:
        goal = engine.submit_goal("probe")
        task = _task_with_step(engine, goal, _external_step())
        engine.storage = _JournalAdapter(
            engine.storage, broken={"list_mutation_intents": _empty_lister})
        assert engine._journal_steps(task, open_only=False) == set()
        assert engine._journal_steps(task, open_only=True) == set()
    finally:
        engine.close()


def test_real_empty_journal_fences_nothing(tmp_path):
    """Positive control on the real store: a task with no journal rows has
    nothing in doubt (an empty set, never None)."""
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"})
    try:
        goal = engine.submit_goal("probe")
        task = _task_with_step(engine, goal, _external_step())
        assert engine._journal_open_steps(task) == set()
        assert engine._in_doubt_steps(task) == []
        assert engine._journal_steps(task, open_only=False) == set()
    finally:
        engine.close()


# --------------------------------------------------------------------------- #
# 2. crash windows W0-W9
#
# W0-W6 are driven by a REAL hard crash (os._exit in a child process).  An
# in-process BaseException is not a faithful model for the windows that sit
# inside a ``finally``: ``_run_step_worker`` persists the terminal step
# outcome in its own ``finally``, so an in-process "crash" at the journal
# settle still leaves a durable outcome behind - which a hard kill does not.
# --------------------------------------------------------------------------- #


CRASH_EXIT = 86

_CHILD = '''
import sys
from pathlib import Path
sys.path.insert(0, {repo!r})
import arion
Path({root!r}, "child-import.txt").write_text(str(Path(arion.__file__).resolve()), encoding="utf-8")
import importlib
mod = importlib.import_module("tests.test_f10_crash_recovery_verification")
mod._crash_child(Path({root!r}), {mode!r})
'''


def _assert_child_tree(root: Path, child, label: str) -> None:
    """Fail closed unless the child proves it imported this tree.

    A missing attestation file is an import/setup failure; a different path
    is a foreign checkout.  Neither may pass a crash gate (Agent 29
    SG-01/SG-05; Issue #61 exit criterion 4).
    """
    import arion as _arion

    expected = Path(_arion.__file__).resolve()
    marker = root / "child-import.txt"
    tail = child.stdout[-2000:] + child.stderr[-2000:]
    assert marker.exists(), (
        f"{label}: child did not attest its import (import/setup failure): "
        f"rc={child.returncode}\n" + tail
    )
    actual = Path(marker.read_text(encoding="utf-8").strip()).resolve()
    assert actual == expected, (
        f"{label}: child imported another tree: {actual} != {expected}\n" + tail
    )


def _crash_child(root: Path, mode: str) -> None:
    """Run the goal once and die (os._exit) at the boundary named by ``mode``.

    ``record_before``   W0  before the journal row is written
    ``cap_before``     W1/W2 inside the capability, before the side effect
    ``cap_after``      W3    inside the capability, after the side effect
    ``settle1_before`` W4    before the FIRST settle (site 1)
    ``settle1_after``  W6    immediately after the FIRST settle (site 1)
    ``settle2_before`` W5    after the worker's durable save, before its settle
    ``settle2_after``  W9    after everything is durable

    Site 1 is ``_execute_with_retries``'s ``finally``; site 2 is
    ``_run_step_worker``'s ``finally`` (which persists the outcome and only
    then settles).  For a step with NO lockable resource nothing durable
    exists between site 1 and site 2 - that is the W6 window.
    """
    import os

    sandbox = root / "sandbox"
    sandbox.mkdir(exist_ok=True)
    lockable = mode.endswith("_lockable")
    if lockable:
        (sandbox / "journal.txt").write_text("BASE", encoding="utf-8")
        steps, required = [_append_step()], {"filesystem.append"}
        capability = None
    else:
        steps, required = [_external_step()], {"probe.external"}
        capability = _ExternalEffect(
            root / "effects.log",
            crash={"cap_before": "before_effect",
                   "cap_after": "after_effect"}.get(mode),
            hard_exit=CRASH_EXIT,
        )
    engine, _ = _build(root, steps, required, capability=capability)
    real_settle = engine.storage.settle_mutation_intent
    real_record = engine.storage.record_mutation_intent
    calls = {"settle": 0}

    def record_hook(intent):
        if mode.startswith("record_before"):
            os._exit(CRASH_EXIT)
        return real_record(intent)

    def settle_hook(*args, **kwargs):
        calls["settle"] += 1
        n = calls["settle"]
        if mode.startswith("settle1_before") and n == 1:
            os._exit(CRASH_EXIT)
        result = real_settle(*args, **kwargs)
        if mode.startswith("settle1_after") and n == 1:
            os._exit(CRASH_EXIT)
        if mode.startswith("settle2_before") and n == 2:
            os._exit(CRASH_EXIT)
        if mode.startswith("settle2_after") and n == 2:
            os._exit(CRASH_EXIT)
        return result

    engine.storage.record_mutation_intent = record_hook
    engine.storage.settle_mutation_intent = settle_hook
    goal_id = (root / "goal-id.txt").read_text(encoding="utf-8")
    engine.run_goal(goal_id)
    raise AssertionError(f"child should have died in mode {mode!r}")


def _submit(root: Path, steps, required):
    engine, sandbox = _build(root, steps, required)
    goal = engine.submit_goal("external effect once")
    (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
    engine.close()
    return goal


def _crash(root: Path, mode: str):
    repo = Path(__file__).resolve().parent.parent
    code = _CHILD.format(repo=str(repo), root=str(root), mode=mode)
    child = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        timeout=120, cwd=str(repo),
    )
    _assert_child_tree(root, child, f"mode {mode!r}")
    assert child.returncode == CRASH_EXIT, (
        f"mode {mode!r} did not crash: rc={child.returncode}\n"
        + child.stdout[-2000:] + child.stderr[-2000:]
    )
    engine, _ = _build(root, steps_for(mode), required_for(mode))
    try:
        goal_id = (root / "goal-id.txt").read_text(encoding="utf-8")
        task_id = engine.goal_manager.task_history(goal_id)[-1].id
        row = engine.storage.get_mutation_intent(task_id, 0)
        durable = engine.storage.load_task(task_id)
    finally:
        engine.close()
    return task_id, row, durable


def steps_for(mode: str):
    if mode.endswith("_lockable"):
        return [_append_step()]
    return [_external_step()]


def required_for(mode: str):
    return {"filesystem.append"} if mode.endswith("_lockable") else {"probe.external"}


def _resume(root: Path, steps, required, capability=None):
    engine, sandbox = _build(root, steps, required, capability=capability)
    return engine, sandbox


def test_w0_crash_before_the_journal_row_replays_exactly_once(tmp_path):
    """W0: the process dies before the journal row commits.  Nothing was
    dispatched, so no side effect exists and a resume legitimately
    dispatches - exactly one effect, no recovery record."""
    _submit(tmp_path, [_external_step()], {"probe.external"})
    task_id, row, _ = _crash(tmp_path, "record_before")
    assert row is None
    assert _effects(tmp_path) == []

    engine, _ = _resume(tmp_path, [_external_step()], {"probe.external"},
                        _ExternalEffect(tmp_path / "effects.log"))
    try:
        goal_id = (tmp_path / "goal-id.txt").read_text(encoding="utf-8")
        _expire_leases(engine, goal_id)
        final = engine.run_goal(goal_id)
        assert final.status.value == "completed"
        assert _effects(tmp_path) == ["EFFECT"]
        assert _recoveries(engine) == []
        assert engine.storage.get_mutation_intent(task_id, 0).status == INTENT_SETTLED
    finally:
        engine.close()


@pytest.mark.parametrize(
    "mode,expected", [("cap_before", []), ("cap_after", ["EFFECT"])],
    ids=["W1/W2-before-effect", "W3-after-effect"],
)
def test_w1_w2_w3_crash_around_the_side_effect_fences(tmp_path, mode, expected):
    """W1 (after the row, before the capability), W2 (inside, before the
    effect) and W3 (inside, after the effect) are indistinguishable to the
    engine: an OPEN intent with no durable outcome fences into recovery and
    is never replayed."""
    _submit(tmp_path, [_external_step()], {"probe.external"})
    task_id, row, durable = _crash(tmp_path, mode)
    assert row.status == INTENT_IN_FLIGHT
    assert durable.steps[0].status.value not in ("succeeded", "failed", "skipped")
    assert _effects(tmp_path) == expected

    engine, _ = _resume(tmp_path, [_external_step()], {"probe.external"},
                        _ExternalEffect(tmp_path / "effects.log"))
    try:
        _expire_leases(engine, (tmp_path / "goal-id.txt").read_text(encoding="utf-8"))
        result = engine.run_task(task_id)
        assert result.status.value == "failed"
        assert _effects(tmp_path) == expected
        rows = _required(engine, task_id=task_id)
        assert len(rows) == 1 and rows[0].step_index == 0
        # the fence settled the open row as recovery, linked to the record
        settled = engine.storage.get_mutation_intent(task_id, 0)
        assert settled.status == INTENT_SETTLED and settled.outcome == "recovery"
        assert settled.recovery_id == rows[0].recovery_id
    finally:
        engine.close()


def test_w4_crash_after_the_capability_before_the_settle_fences(tmp_path):
    """W4: the capability returned, the journal row is still OPEN and no
    outcome is durable -> fence, no replay."""
    _submit(tmp_path, [_external_step()], {"probe.external"})
    task_id, row, durable = _crash(tmp_path, "settle1_before")
    assert row.status == INTENT_IN_FLIGHT
    assert durable.steps[0].status.value not in ("succeeded", "failed", "skipped")
    assert _effects(tmp_path) == ["EFFECT"]

    engine, _ = _resume(tmp_path, [_external_step()], {"probe.external"},
                        _ExternalEffect(tmp_path / "effects.log"))
    try:
        _expire_leases(engine, (tmp_path / "goal-id.txt").read_text(encoding="utf-8"))
        result = engine.run_task(task_id)
        assert result.status.value == "failed"
        assert _effects(tmp_path) == ["EFFECT"]
        assert len(_required(engine, task_id=task_id)) == 1
    finally:
        engine.close()


def test_w6_settled_before_the_durable_outcome_fences_instead_of_replanning(tmp_path):
    """W6 - THE DEFECT THIS VERIFICATION FOUND.

    The step has no lockable resource, so site 1 (``_execute_with_retries``)
    settles the journal row BEFORE site 2 (``_run_step_worker``) persists the
    step outcome.  A hard crash in that window used to leave a SETTLED row
    with a non-terminal step, which the fence read as "nothing in doubt":
    the step failed as a CLEAN failure on the duplicate-intent refusal and
    the goal replanned, applying the irreversible effect a second time with
    no operator acknowledgement.

    Now: the uncorroborated settlement fences into recovery; the goal is
    gated; the effect count stays 1; and only an explicit acknowledgement
    lets a fresh, freshly authorized task run again (documented: the engine
    guarantees at-most-once per step lifetime, NOT exactly-once effects).
    """
    _submit(tmp_path, [_external_step()], {"probe.external"})
    task_id, row, durable = _crash(tmp_path, "settle1_after")
    assert row.status == INTENT_SETTLED and row.outcome == "succeeded"
    assert durable.steps[0].status.value not in ("succeeded", "failed", "skipped")
    assert _effects(tmp_path) == ["EFFECT"]

    engine, _ = _resume(tmp_path, [_external_step()], {"probe.external"},
                        _ExternalEffect(tmp_path / "effects.log"))
    try:
        goal_id = (tmp_path / "goal-id.txt").read_text(encoding="utf-8")
        _expire_leases(engine, goal_id)
        result = engine.run_task(task_id)
        assert result.status.value == "failed"
        assert _effects(tmp_path) == ["EFFECT"], "the effect must not be re-applied"
        # the goal is gated: run_goal does not replan around the fence
        goal_after = engine.run_goal(goal_id)
        assert _effects(tmp_path) == ["EFFECT"], (
            "the goal replanned around an uncertain outcome and applied the "
            "replay-unsafe effect a second time"
        )
        assert goal_after.status.value != "completed"
        rows = _required(engine, task_id=task_id)
        assert len(rows) == 1
        # explicit acknowledgement is the only way forward; the fresh task
        # carries its own intent row
        engine.acknowledge_recovery(rows[0].recovery_id, actor="operator")
        final = engine.run_goal(goal_id)
        assert final.status.value == "completed"
        assert _effects(tmp_path) == ["EFFECT", "EFFECT"]
        assert len(engine.storage.list_mutation_intents(task_id=task_id)) == 1
    finally:
        engine.close()


def test_w5_lockable_durable_outcome_before_the_settle_leaves_an_orphan_row(tmp_path):
    """W5 (lockable): the lock branch persisted the terminal step outcome
    before site 1 settled the row.  A crash in between leaves an OPEN row
    for a TERMINAL step: the durable outcome is authoritative, so there is
    no fence and no replay - and the row stays open as bookkeeping residue."""
    _submit(tmp_path, [_append_step()], {"filesystem.append"})
    task_id, row, durable = _crash(tmp_path, "settle1_before_lockable")
    assert row.status == INTENT_IN_FLIGHT
    assert durable.steps[0].status.value == "succeeded"
    assert (tmp_path / "sandbox" / "journal.txt").read_text(encoding="utf-8") == "BASEA"

    engine, sandbox = _resume(tmp_path, [_append_step()], {"filesystem.append"})
    try:
        _expire_leases(engine, (tmp_path / "goal-id.txt").read_text(encoding="utf-8"))
        result = engine.run_task(task_id)
        assert result.status.value == "completed"
        assert (sandbox / "journal.txt").read_text(encoding="utf-8") == "BASEA"
        assert _recoveries(engine) == []
        # the orphan row stays open; a terminal step is never fenced and
        # nothing settles a row for a step that is not dispatched again
        assert engine.storage.get_mutation_intent(task_id, 0).status == INTENT_IN_FLIGHT
        again = engine.run_task(task_id)
        assert again.status.value == "completed"
        assert _recoveries(engine) == []
    finally:
        engine.close()


def test_w5_non_lockable_crash_before_the_second_settle_is_harmless(tmp_path):
    """W5 (non-lockable): site 1 already settled the row, so a crash between
    site 2's durable save and site 2's (idempotent) settle leaves a SETTLED
    row with a TERMINAL step - nothing in doubt, no fence, no replay.

    Note the asymmetry this pins: on the non-lockable path an OPEN row can
    never coexist with a durable terminal outcome (site 1 settles before
    anything is durable), so the orphan-open-row residue is specific to the
    lockable path, where the lock branch persists the outcome first."""
    _submit(tmp_path, [_external_step()], {"probe.external"})
    task_id, row, durable = _crash(tmp_path, "settle2_before")
    assert row.status == INTENT_SETTLED and row.outcome == "succeeded"
    assert durable.steps[0].status.value == "succeeded"
    assert _effects(tmp_path) == ["EFFECT"]

    engine, _ = _resume(tmp_path, [_external_step()], {"probe.external"},
                        _ExternalEffect(tmp_path / "effects.log"))
    try:
        _expire_leases(engine, (tmp_path / "goal-id.txt").read_text(encoding="utf-8"))
        result = engine.run_task(task_id)
        assert result.status.value == "completed"
        assert _effects(tmp_path) == ["EFFECT"]
        assert _recoveries(engine) == []
        assert engine.storage.get_mutation_intent(task_id, 0).status == INTENT_SETTLED
    finally:
        engine.close()


def test_w9_after_everything_is_durable_nothing_is_in_doubt(tmp_path):
    """W9: a crash after the last durable write (outcome persisted, row
    settled) leaves nothing in doubt: the resume completes and the effect is
    not re-applied."""
    _submit(tmp_path, [_external_step()], {"probe.external"})
    task_id, row, durable = _crash(tmp_path, "settle2_after")
    assert row.status == INTENT_SETTLED and row.outcome == "succeeded"
    assert durable.steps[0].status.value == "succeeded"
    assert _effects(tmp_path) == ["EFFECT"]

    engine, _ = _resume(tmp_path, [_external_step()], {"probe.external"},
                        _ExternalEffect(tmp_path / "effects.log"))
    try:
        _expire_leases(engine, (tmp_path / "goal-id.txt").read_text(encoding="utf-8"))
        result = engine.run_task(task_id)
        assert result.status.value == "completed"
        assert _effects(tmp_path) == ["EFFECT"]
        assert _recoveries(engine) == []
    finally:
        engine.close()


def test_w6_dispatch_path_fences_a_duplicate_intent_without_the_resume_fence(tmp_path):
    """Second layer: even with the resume fence bypassed, a duplicate intent
    for a replay-unsafe step is an UNCERTAIN outcome, never a clean failure.
    The capability does not run and a REQUIRED recovery record is created."""
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"},
                       capability=_ExternalEffect(tmp_path / "effects.log"))
    try:
        goal = engine.submit_goal("external effect once")
        task = _task_with_step(engine, goal, _external_step())
        engine.storage.record_mutation_intent(MutationIntent(
            intent_id="intent-prior", task_id=task.id, step_index=0, attempt=1,
            capability="probe.external", action="apply", resource=None,
        ))
        engine.storage.settle_mutation_intent(task.id, 0, "succeeded")
        engine._fence_task_on_in_doubt_mutation = lambda *a, **k: False  # bypass
        engine._execute_step(task, task.steps[0])
        assert _effects(tmp_path) == []
        assert task.steps[0].status.value == "failed"
        assert len(_required(engine, task_id=task.id)) == 1
        assert "recovery required" in (task.steps[0].error or "")
    finally:
        engine.close()


def test_w7_recovery_row_without_task_mirror_is_repaired_on_resume(tmp_path):
    """W7: a store without the atomic commit path can leave a REQUIRED
    recovery row with no failed-task mirror.  The row is the authority: the
    next resume fences the task, replays nothing, and adopts the row instead
    of creating a second one."""
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"},
                       capability=_ExternalEffect(tmp_path / "effects.log"))
    try:
        goal = engine.submit_goal("external effect once")
        task = _task_with_step(engine, goal, _external_step())
        engine.storage.record_mutation_intent(MutationIntent(
            intent_id="intent-1", task_id=task.id, step_index=0, attempt=1,
            capability="probe.external", action="apply", resource=None,
        ))
        real_store = engine.recovery_store
        real_create = real_store.create_recovery

        class _NoAtomicCommit:
            def __getattr__(self, name):
                if name == "commit_recovery_requirement":
                    raise AttributeError(name)
                return getattr(real_store, name)

            def create_recovery(self, candidate):
                real_create(candidate)
                raise _SimulatedCrash()      # row durable, task mirror not

        engine.recovery_store = _NoAtomicCommit()
        with pytest.raises(_SimulatedCrash):
            engine.run_task(task.id)
        # residue: REQUIRED row exists, the task row is still non-terminal
        assert len(_required(engine, task_id=task.id)) == 1
        assert engine.storage.load_task(task.id).status.value != "failed"
    finally:
        engine.close()

    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"},
                       capability=_ExternalEffect(tmp_path / "effects.log"))
    try:
        result = engine.run_task(task.id)
        assert result.status.value == "failed"
        assert _effects(tmp_path) == []
        rows = _required(engine, task_id=task.id)
        assert len(rows) == 1, "the existing row must be adopted, not duplicated"
    finally:
        engine.close()


def test_w8_crash_between_ack_transition_and_blocker_mirror_is_repaired(tmp_path):
    """W8: the acknowledgement committed durably but the goal-blocker mirror
    was never cleared.  The registry is authoritative: the next run drops
    the stale blocker (resolver) and the goal proceeds to a fresh plan."""
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"},
                       capability=_ExternalEffect(tmp_path / "effects.log"))
    try:
        goal = engine.submit_goal("external effect once")
        task = _task_with_step(engine, goal, _external_step())
        engine.storage.record_mutation_intent(MutationIntent(
            intent_id="intent-1", task_id=task.id, step_index=0, attempt=1,
            capability="probe.external", action="apply", resource=None,
        ))
        engine.run_task(task.id)
        rows = _required(engine, task_id=task.id)
        assert len(rows) == 1
        # durable transition WITHOUT the engine's blocker cleanup
        rec = rows[0]
        rec.status = RecoveryStatus.ACKNOWLEDGED
        rec.acknowledged_by = "operator"
        rec.acknowledged_at = datetime.now(timezone.utc).isoformat()
        assert engine.storage.transition_recovery(rec, RecoveryStatus.REQUIRED)
        assert engine._has_open_recovery(goal.id) is False
        assert any(b.get("type") == "recovery_required"
                   for b in engine.goal_manager.get_goal(goal.id).blockers)
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        assert _effects(tmp_path) == ["EFFECT"]   # post-ack fresh execution
        assert not any(b.get("type") == "recovery_required"
                       for b in engine.goal_manager.get_goal(goal.id).blockers)
    finally:
        engine.close()


# --------------------------------------------------------------------------- #
# 3. recovery-row uniqueness
# --------------------------------------------------------------------------- #


def test_repeated_fencing_adopts_one_row_per_step(tmp_path):
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"},
                       capability=_ExternalEffect(tmp_path / "effects.log"))
    try:
        goal = engine.submit_goal("external effect once")
        task = _task_with_step(engine, goal, _external_step())
        engine.storage.record_mutation_intent(MutationIntent(
            intent_id="intent-1", task_id=task.id, step_index=0, attempt=1,
            capability="probe.external", action="apply", resource=None,
        ))
        spec = engine.registry.action_spec("probe.external", "apply")
        for _ in range(3):
            engine._record_recovery_required(task, task.steps[0], spec, "probe")
        rows = _recoveries(engine, task_id=task.id)
        assert len(rows) == 1
        assert rows[0].status == RecoveryStatus.REQUIRED
    finally:
        engine.close()


def test_two_in_doubt_steps_get_one_row_each(tmp_path):
    steps = [_external_step(0, "E0"), _external_step(1, "E1")]
    engine, _ = _build(tmp_path, steps, {"probe.external"},
                       capability=_ExternalEffect(tmp_path / "effects.log"))
    try:
        goal = engine.submit_goal("two effects")
        from arion.state.models import Task, TaskStatus, new_id
        task = Task(id=new_id("task"), goal_id=goal.id, description="two",
                    steps=copy.deepcopy(steps), status=TaskStatus.RUNNING)
        engine.storage.save_task(task)
        for index in (0, 1):
            engine.storage.record_mutation_intent(MutationIntent(
                intent_id=f"intent-{index}", task_id=task.id, step_index=index,
                attempt=1, capability="probe.external", action="apply",
                resource=None,
            ))
        result = engine.run_task(task.id)
        assert result.status.value == "failed"
        rows = _required(engine, task_id=task.id)
        assert sorted(r.step_index for r in rows) == [0, 1]
        assert _effects(tmp_path) == []
    finally:
        engine.close()


# --------------------------------------------------------------------------- #
# 4. acknowledgement + blocker clearing
# --------------------------------------------------------------------------- #


def test_partial_acknowledgement_keeps_the_goal_gated(tmp_path):
    steps = [_external_step(0, "E0"), _external_step(1, "E1")]
    engine, _ = _build(tmp_path, steps, {"probe.external"},
                       capability=_ExternalEffect(tmp_path / "effects.log"))
    try:
        goal = engine.submit_goal("two effects")
        from arion.state.models import Task, TaskStatus, new_id
        task = Task(id=new_id("task"), goal_id=goal.id, description="two",
                    steps=copy.deepcopy(steps), status=TaskStatus.RUNNING)
        engine.storage.save_task(task)
        for index in (0, 1):
            engine.storage.record_mutation_intent(MutationIntent(
                intent_id=f"intent-{index}", task_id=task.id, step_index=index,
                attempt=1, capability="probe.external", action="apply",
                resource=None,
            ))
        engine.run_task(task.id)
        rows = _required(engine, task_id=task.id)
        assert len(rows) == 2
        engine.acknowledge_recovery(rows[0].recovery_id, actor="operator")
        assert engine._has_open_recovery(goal.id) is True
        # still gated: the goal does not replan around the remaining row
        engine.run_goal(goal.id)
        assert _effects(tmp_path) == []
        engine.acknowledge_recovery(rows[1].recovery_id, actor="operator")
        assert engine._has_open_recovery(goal.id) is False
        final = engine.run_goal(goal.id)
        assert final.status.value == "completed"
        assert _effects(tmp_path) == ["E0", "E1"]
    finally:
        engine.close()


def test_acknowledgement_is_a_one_way_cas(tmp_path):
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"},
                       capability=_ExternalEffect(tmp_path / "effects.log"))
    try:
        goal = engine.submit_goal("external effect once")
        task = _task_with_step(engine, goal, _external_step())
        engine.storage.record_mutation_intent(MutationIntent(
            intent_id="intent-1", task_id=task.id, step_index=0, attempt=1,
            capability="probe.external", action="apply", resource=None,
        ))
        engine.run_task(task.id)
        rec = _required(engine, task_id=task.id)[0]
        acked = engine.acknowledge_recovery(rec.recovery_id, actor="operator")
        assert acked.status == RecoveryStatus.ACKNOWLEDGED
        from arion.state.recovery import RecoveryError
        with pytest.raises(RecoveryError):
            engine.acknowledge_recovery(rec.recovery_id, actor="operator")
        # the status/actor/time are immutable: update_recovery refreshes only
        # the bounded reason and refuses a STALE status (the pre-ack record)
        with pytest.raises(RecoveryError):
            engine.storage.update_recovery(rec)
        # ... and the acknowledged row keeps its actor and timestamp
        again = engine.recovery_store.get_recovery(rec.recovery_id)
        assert again.acknowledged_by == "operator"
        assert again.acknowledged_at == acked.acknowledged_at
    finally:
        engine.close()


# --------------------------------------------------------------------------- #
# 5. SQLite durability on the actual connection
# --------------------------------------------------------------------------- #


def test_wal_and_full_synchronous_on_the_actual_engine_connection(tmp_path):
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"})
    try:
        conn = engine.storage._conn
        assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert conn.execute("PRAGMA synchronous").fetchone()[0] == 2   # FULL
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] >= 1000
    finally:
        engine.close()


_HARD_EXIT = '''
import os, sys
from pathlib import Path
sys.path.insert(0, {repo!r})
import arion
Path({attest!r}).write_text(str(Path(arion.__file__).resolve()), encoding="utf-8")
from arion.state.intents import MutationIntent
from arion.state.store import SQLiteStorage
store = SQLiteStorage({db!r})
store.record_mutation_intent(MutationIntent(
    intent_id="intent-hard-exit", task_id="task-hard", step_index=0,
    attempt=1, capability="probe.external", action="apply", resource=None,
))
os._exit(86)
'''


def test_journal_row_survives_a_hard_process_exit(tmp_path):
    """The fence is only as good as the journal's durability: a row committed
    under WAL + synchronous=FULL must be present after ``os._exit``."""
    db = tmp_path / "hard.db"
    repo = Path(__file__).resolve().parent.parent
    child = subprocess.run(
        [sys.executable, "-c", _HARD_EXIT.format(
            repo=str(repo), db=str(db), attest=str(tmp_path / "child-import.txt"))],
        capture_output=True, text=True, timeout=60, cwd=str(repo),
    )
    _assert_child_tree(tmp_path, child, "hard exit")
    assert child.returncode == 86, child.stderr[-2000:]
    store = SQLiteStorage(db)
    try:
        rows = store.list_mutation_intents(task_id="task-hard")
        assert len(rows) == 1
        assert rows[0].status == INTENT_IN_FLIGHT
    finally:
        store.close()


# --------------------------------------------------------------------------- #
# 6. at-most-once per step lifetime vs exactly-once external effects
# --------------------------------------------------------------------------- #


def test_at_most_once_is_per_step_lifetime_not_per_attempt(tmp_path):
    """The journal refuses a second row for the same (task, step) whatever
    the attempt counter says: the unit of at-most-once is the step LIFETIME,
    which is stricter than "per attempt"."""
    engine, _ = _build(tmp_path, [_external_step()], {"probe.external"},
                       capability=_ExternalEffect(tmp_path / "effects.log"))
    try:
        goal = engine.submit_goal("external effect once")
        task = _task_with_step(engine, goal, _external_step())
        spec = engine.registry.action_spec("probe.external", "apply")
        engine._persist_mutation_intent(task, task.steps[0], spec)
        task.steps[0].attempts = 2
        from arion.orchestration.engine import MutationIntentAlreadyJournaled
        with pytest.raises(MutationIntentAlreadyJournaled) as excinfo:
            engine._persist_mutation_intent(task, task.steps[0], spec)
        assert "already journaled" in str(excinfo.value)
        assert len(engine.storage.list_mutation_intents(task_id=task.id)) == 1
        # the row records the attempt that created it
        assert engine.storage.get_mutation_intent(task.id, 0).attempt == 0
    finally:
        engine.close()


def test_duplicate_row_refusal_is_typed_and_the_row_is_untouched(tmp_path):
    store = SQLiteStorage(tmp_path / "dup.db")
    try:
        store.record_mutation_intent(MutationIntent(
            intent_id="intent-a", task_id="t", step_index=0, attempt=1,
            capability="probe.external", action="apply", resource=None,
        ))
        with pytest.raises(MutationIntentError):
            store.record_mutation_intent(MutationIntent(
                intent_id="intent-b", task_id="t", step_index=0, attempt=2,
                capability="probe.external", action="apply", resource=None,
            ))
        rows = store.list_mutation_intents(task_id="t")
        assert [r.intent_id for r in rows] == ["intent-a"]
        assert rows[0].status == INTENT_IN_FLIGHT
    finally:
        store.close()
