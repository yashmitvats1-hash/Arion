"""Agent-4 Round 2.2: required outcome semantics - permanent regression tests.

Covers the round-2.2 "Required regression cases" through the REAL engine and
the REAL memory pipeline, preferring NATURAL flows (no hand-seeded episodes
except where the case is literally about pre-existing poisoned memory):

  case 3  optional skip with all required verified   -> gate_optional_step_semantics
  case 4  denial followed by replanning              -> gate_denial_replanning
  case 5  capability failure followed by replanning  -> gate_natural_multi_cycle (chain)
  case 11 existing poisoned positive guidance        -> gate_legacy_poisoned_episode
  case 12 later success updates evidence, history kept -> control_history_retention
  case 13 memory disabled vs enabled                 -> control_memory_off_parity
  case 14 process restart and recovery               -> gate_restart_belief
  case 15 multi-cycle: earlier failure -> later skip -> gate_natural_multi_cycle
  (cases 1,2,6,7,8,9,10 are permanently covered by the round-1/2.1 files:
   tests/test_agent4_false_success_memory_regression.py and
   tests/test_agent4_outcome_truth_regression.py; PR #30's
   tests/test_round21_outcome_truth.py is the parallel matrix on that branch -
   kept separate until merge, then reconciled per contract §4.)

Conventions (issue-#18 audit / PR #21 / R-01 / round-2.1):
* POSITIVE CONTROLS pin behaviour that is sound today on the baseline and
  must never regress (including under the memory-OFF arm).
* DESIRED-INVARIANT GATES are `xfail(strict=True)`: RED against v1 by design;
  when the assigned fix lands they XPASS and strict mode fails the suite
  until the marker is deliberately removed. A gate is never a product pass.

Freeze: this file changes NO production code. Round 2.2 rule 3: nothing here
weakens authorization, verification, or safety policy.

Run: .venv/bin/python -m pytest tests/test_agent4_round22_outcome_semantics.py -v
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from arion.bootstrap import build_engine
from arion.memory.models import Episode
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.state.models import (PlanStep, StepStatus, TaskStatus,
                                VerificationPolicy, new_id, utcnow)

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False,
                          reflection_enabled=False)

GATE = ("round 2.2 contract: unexecuted/unverified/denied work must never "
        "become successful completion or positive knowledge (see "
        "docs/agent_reports/AGENT4_ROUND_2_2_STATUS.md and "
        "docs/agent-4-long-term-memory/11-outcome-truth-contract.md)")


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def _sandbox(tmp_path, with_notes=False):
    root = tmp_path / "sb"
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    if with_notes:
        (root / "notes.txt").write_text("hello arion\n", encoding="utf-8")
    return root


def _engine(tmp_path, memory=True, name="r22.db"):
    """Production harness with a deterministic planner/router and no model
    config (hermetic). The sandbox starts WITHOUT notes.txt so that
    'read notes.txt' goals fail NATURALLY on the first cycle."""
    return build_engine(tmp_path / name, _sandbox(tmp_path), memory=memory,
                        scheduler_reclaim_on_start=False, model_config=OFFLINE)


def _read_step(index, path, status=StepStatus.PENDING, **kw):
    return PlanStep(
        index=index, intent=f"read {path}", capability="filesystem.read",
        action="read", scope="filesystem:read", params={"path": path},
        status=status,
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
        **kw)


# --------------------------------------------------------------------------
# POSITIVE CONTROLS - sound today; must never regress
# --------------------------------------------------------------------------

def test_control_memory_off_natural_cycles_always_execute(tmp_path):
    """CASE 13 (memory disabled arm): with memory disabled the skip loop
    cannot exist - cycle 1 fails genuinely (file absent), cycle 2 executes
    genuinely once the file appears. No step is ever SKIPPED without memory
    guidance, and no knowledge is recorded."""
    engine = _engine(tmp_path, memory=False, name="parity.db")
    try:
        t1 = engine.execute_goal("read notes.txt")
        assert t1.status == TaskStatus.FAILED
        assert all(s.status == StepStatus.FAILED for s in t1.steps)

        (_sandbox(tmp_path) / "notes.txt").write_text("now present\n",
                                                      encoding="utf-8")
        t2 = engine.execute_goal("read notes.txt")
        assert t2.status == TaskStatus.COMPLETED
        assert all(s.status == StepStatus.SUCCEEDED for s in t2.steps)
        assert engine.memory is None
    finally:
        engine.close()


def test_control_later_verified_success_retains_failure_history(tmp_path):
    """CASE 12 (history half): a later genuine, verified success on the same
    resource must be recorded as positive knowledge WITHOUT erasing the
    historical failure episode - corrections are append-only (contract §3.5).
    The direct-task pattern bypasses the guidance transform so the success is
    genuinely executed+verified despite the stale avoid."""
    engine = _engine(tmp_path, name="history.db")
    try:
        t1 = engine.execute_goal("read notes.txt")      # natural failure
        assert t1.status == TaskStatus.FAILED

        (_sandbox(tmp_path) / "notes.txt").write_text("now present\n",
                                                      encoding="utf-8")
        goal2 = engine.submit_goal("read notes.txt")
        task2 = engine.create_task(goal2)
        task2.steps = [_read_step(0, "notes.txt")]
        engine.storage.save_task(task2)
        result = engine.run_task(task2.id)              # no guidance transform
        assert result.status == TaskStatus.COMPLETED
        assert result.steps[0].status == StepStatus.SUCCEEDED

        ep1 = engine.memory.get_episode_by_task(t1.id)
        ep2 = engine.memory.get_episode_by_task(task2.id)
        assert ep1 is not None and ep1.outcome == "failed"   # history kept
        assert ep2 is not None and ep2.outcome == "completed"
        assert ep2.verification.get("passed") == [0]         # verified success
        assert ep1.episode_id != ep2.episode_id
    finally:
        engine.close()


# --------------------------------------------------------------------------
# DESIRED-INVARIANT GATES - RED against v1 by design (strict xfail)
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_natural_multi_cycle_skip_must_not_complete_task(tmp_path):
    """CASES 1+5+15 (multi-cycle, fully natural - nothing seeded): cycle 1
    fails genuinely (file absent); cycle 2 replans and the memory guidance
    skips the only required step; cycle 3 skips again. A task whose required
    work was skipped must never be COMPLETED - not in cycle 2, not in cycle
    3. v1 baseline: engine.py:2995-3011 counts SKIPPED as 'handled'.
    PR #30 head: the GOAL is durably BLOCKED (work_skipped) but the TASK is
    still COMPLETED - this gate pins the task-level truth (contract §1.2)."""
    engine = _engine(tmp_path, name="multi.db")
    try:
        t1 = engine.execute_goal("read notes.txt")       # fails: file absent
        assert t1.status == TaskStatus.FAILED            # holds on both trees

        t2 = engine.execute_goal("read notes.txt")       # replan: guidance skip
        skipped2 = [s for s in t2.steps if s.status == StepStatus.SKIPPED]
        assert skipped2, "cycle 2 should be guidance-skipped on v1/#30"

        t3 = engine.execute_goal("read notes.txt")       # third cycle
        skipped3 = [s for s in t3.steps if s.status == StepStatus.SKIPPED]
        assert skipped3, "cycle 3 should still be guidance-skipped"

        # Desired: neither skip-cycle is a successful completion.
        assert not (t2.status == TaskStatus.COMPLETED and skipped2)
        assert not (t3.status == TaskStatus.COMPLETED and skipped3)
    finally:
        engine.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_natural_multi_cycle_skip_must_not_teach_success(tmp_path):
    """CASE 15 (knowledge half): the skip cycle must not generate positive
    achievement knowledge - no 'prefer ... prior success' guidance and no
    'achievable' belief for a resource whose required work was never
    executed. v1 baseline: the all-skipped 'completed' run derived
    prefer(0.5)+semantic(0.675)+procedural(0.9) knowledge. PR #30 head:
    fixed (episode outcome=failed, guidance empty) - this gate XPASSes
    there and retires on merge."""
    engine = _engine(tmp_path, name="multiknow.db")
    try:
        engine.execute_goal("read notes.txt")            # natural failure
        engine.execute_goal("read notes.txt")            # skip cycle
        beliefs = engine.cognition.cognition.list_beliefs(limit=100)
        bad_beliefs = [b.statement for b in beliefs
                       if "achievable" in b.statement
                       and "notes.txt" in b.statement]
        ctx = build_planning_context(MemoryRetriever(engine.memory),
                                     "read notes.txt",
                                     capabilities={"filesystem.read"})
        prefer = [g for g in ctx.guidance
                  if g.category == "prefer" and g.resource == "notes.txt"]
        assert not bad_beliefs
        assert not prefer
    finally:
        engine.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_false_knowledge_must_not_survive_restart(tmp_path):
    """CASE 14 (restart): whatever false knowledge the skip cycle wrote is
    durable - after a full process restart (fresh engine, same DB) the
    active belief store must NOT contain an 'achievable' belief for work
    that never executed. v1 baseline: the false belief persists across
    restart (reproduced round 2.1, cases 1/11). PR #30 head: fixed (the
    skip cycle records outcome=failed and derives no such belief)."""
    db = tmp_path / "restart.db"
    engine = build_engine(db, _sandbox(tmp_path), memory=True,
                          scheduler_reclaim_on_start=False, model_config=OFFLINE)
    engine.execute_goal("read notes.txt")            # natural failure
    engine.execute_goal("read notes.txt")            # skip cycle
    engine.close()                                   # process ends

    engine2 = build_engine(db, _sandbox(tmp_path), memory=True,
                           scheduler_reclaim_on_start=False, model_config=OFFLINE)
    try:
        beliefs = engine2.cognition.cognition.list_beliefs(limit=100)
        bad = [b.statement for b in beliefs
               if "achievable" in b.statement
               and "notes.txt" in b.statement]
        assert not bad
    finally:
        engine2.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_denial_followed_by_replanning_must_not_complete(tmp_path):
    """CASE 4 (replanning half): after an authorization denial, the next
    plan for the same goal must not be reported COMPLETED when the denied
    step is skipped from memory. The denial itself must fail the task
    (that part is sound - pinned by the round-2.1 control); the defect is
    the replan cycle turning the denial into an unexecuted 'completion'.
    v1 baseline: denial -> avoid guidance -> skip -> task COMPLETED.
    PR #30 head: goal BLOCKED, task still COMPLETED - gate stays red at the
    task level by design (contract §1.2)."""
    engine = _engine(tmp_path, name="denial.db")
    try:
        t1 = engine.execute_goal("read /etc/evil.txt")   # boundary denial
        assert t1.status == TaskStatus.FAILED            # holds on both trees

        t2 = engine.execute_goal("read /etc/evil.txt")   # replan after denial
        skipped = [s for s in t2.steps if s.status == StepStatus.SKIPPED]
        assert not (t2.status == TaskStatus.COMPLETED and skipped)
    finally:
        engine.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_optional_step_skipped_with_required_verified(tmp_path):
    """CASE 3: an EXPLICITLY optional step that is skipped must not block
    completion when all required steps succeeded and verified - and the
    state model must be able to EXPRESS optionality at all. v1 baseline and
    PR #30 head alike: PlanStep has no required/optional field (the gate
    fails at construction with TypeError today); every skip is therefore
    indistinguishable from a required-skip (contract §1.1 proposes
    `optional: bool = False`, fail-closed default; PR #30's C03 gate
    encodes the same name)."""
    engine = _engine(tmp_path, name="optional.db")       # sandbox HAS notes.txt
    try:
        required = _read_step(0, "notes.txt")
        optional = PlanStep(
            index=1, intent="read README (optional)", capability="filesystem.read",
            action="read", scope="filesystem:read", params={"path": "README.md"},
            status=StepStatus.SKIPPED,
            skipped_reason="explicitly optional; operator declined",
            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
            optional=True)
        goal = engine.submit_goal("read notes.txt and optionally the readme")
        task = engine.create_task(goal)
        task.steps = [required, optional]
        engine.storage.save_task(task)
        result = engine.run_task(task.id)
        # Desired: the optional-skip does not block; the required work ran.
        assert result.status == TaskStatus.COMPLETED
        assert [s.status for s in result.steps] == [StepStatus.SUCCEEDED,
                                                    StepStatus.SKIPPED]
    finally:
        engine.close()


@pytest.mark.xfail(strict=True, reason=GATE)
def test_gate_legacy_poisoned_episode_must_not_yield_prefer(tmp_path):
    """CASE 11 (pre-existing poison, legacy vector): an episode stored in
    the PRE-FIX format - outcome='completed' for a task whose only step was
    SKIPPED, with no verification['skipped'] key - must not yield 'prefer'
    guidance. Promotion has to re-derive the outcome from the evidence
    (step statuses + verification), never trust the stored outcome field
    (contract §3.1 E1, amended round 2.2). v1 baseline: prefer('prior
    success') is derived. PR #30 head: STILL open there (their gate
    R21-C11-legacy-poisoned-episode) - the fix gates episodes built by the
    current lifecycle, not episodes already stored in legacy format."""
    engine = _engine(tmp_path, name="legacy.db")
    try:
        legacy = Episode(
            episode_id=new_id("ep"), task_id="task_legacy",
            goal_id="goal_legacy", goal="read notes.txt",
            plan_summary=[{"index": 0, "intent": "read",
                           "capability": "filesystem.read", "action": "read",
                           "status": "skipped", "params_keys": ["path"]}],
            actions=[{"capability": "filesystem.read", "action": "read",
                      "status": "skipped", "attempts": 0}],
            resources=[{"step": 0, "capability": "filesystem.read",
                        "action": "read", "resource_kind": "path",
                        "resource": "notes.txt",
                        "resource_fingerprint": "legacy",
                        "resource_redacted": False, "status": "skipped"}],
            outcome="completed",
            verification={"passed": [], "failed": [],
                          "policies": {"0": "non_empty"}, "unverifiable": []},
            failures=[], authorization={"denials": [], "approvals_required": False},
            recovery={"resumed": False, "plan_only_resume": False},
            tags=["filesystem.read", "outcome:completed"], importance=0.5,
            created_at=utcnow(), updated_at=utcnow())
        engine.memory.record_episode(legacy)
        ctx = build_planning_context(MemoryRetriever(engine.memory),
                                     "read notes.txt",
                                     capabilities={"filesystem.read"})
        prefer = [g for g in ctx.guidance if g.category == "prefer"]
        assert not prefer
    finally:
        engine.close()