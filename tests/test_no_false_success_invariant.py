"""INVARIANT - work that was skipped, denied, failed, or unverified can never
become validated success or reliable knowledge.

This is the end-to-end gate for the central question of the integration
review: "Can Arion incorrectly believe it completed a task, retain that
belief, and then make future decisions based on it?"

Every scenario drives the REAL composition root
(``arion.bootstrap.build_engine``: SQLite storage, the real capability
registry, the deterministic planner, a real ``ResourcePolicy``, real memory
and cognition) and then checks every durable success claim through one
function, ``assert_no_unfounded_success``:

  1. a COMPLETED task has at least one verified-successful step;
  2. a COMPLETED goal has at least one verified-successful step among its
     tasks;
  3. an episode whose outcome is ``completed``/``recovered`` has at least
     one verified-successful step;
  4. ``prefer`` guidance is derived only from such an episode;
  5. a belief that asserts achievability is derived only from such an
     episode (the deriver's current success vocabulary is "is achievable");
  6. a ``succeeded`` strategy outcome belongs to a goal with at least one
     verified-successful step.

"Verified-successful" means: step status SUCCEEDED and the step is not
listed under the episode's ``verification.unverifiable``.

Shape verification cannot see goal semantics, so three scenarios add a
postcondition check of their own: a rename target must exist, an HTTP
status must not be an error status, and a written file must contain the
planned bytes.

Determinism (ADR-008): no model, no network (``FakeTransport``), no clock
or ordering dependence. Each scenario uses its own database and sandbox.

Tests marked ``xfail(strict=True)`` are KNOWN VIOLATIONS of this invariant
at the baseline commit ``8e490ef``; the reason names the defect. Run the
file with ``--runxfail`` to see the real failures (7 of 10 scenarios). When
a remediation lands, delete the marker in the same commit: a strict xfail
that starts passing fails the suite, so the marker cannot be forgotten.

Status of the marked tests on the candidate remediation branch
``arena/851b650e-arion`` @ ``9589780`` (measured by running this file against
an extracted copy of that tree):

  * ``test_unsupported_intent_...`` and ``test_http_error_status_...`` PASS
    there - their markers must be removed when that branch is integrated.
  * the other five still FAIL there: the goal is blocked and the strategy
    outcome disappears, but the skipped-only task is still ``completed`` and
    the episode, the ``prefer`` guidance and the ``achievable`` beliefs are
    still written.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.orchestration.authz import (
    AutoApproveHandler,
    AutoDenyHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import (
    GoalStatus,
    PlanStep,
    StepStatus,
    TaskStatus,
    VerificationPolicy,
)

FS = "filesystem:path"
SUCCESS_OUTCOMES = ("completed", "recovered")


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def _sandbox(tmp_path: Path, **files: str) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True, exist_ok=True)
    for name, body in files.items():
        (root / name).write_text(body, encoding="utf-8")
    return root


def _engine(tmp_path: Path, root: Path, *, name: str = "arion.db",
            policy=None, approval_handler=None):
    return build_engine(
        tmp_path / name, root,
        policy=policy, approval_handler=approval_handler,
        memory=True, cognition=True,
    )


def _verified_step_indices(task, episode=None) -> list[int]:
    unverifiable = set()
    if episode is not None:
        unverifiable = set((episode.verification or {}).get("unverifiable", []))
    return [
        s.index for s in task.steps
        if s.status == StepStatus.SUCCEEDED and s.index not in unverifiable
    ]


def _episode_verified(episode) -> set[int]:
    verification = episode.verification or {}
    return set(verification.get("passed", [])) - set(verification.get("unverifiable", []))


def unfounded_success_violations(engine, goal_id: str) -> list[str]:
    """Every durable success claim that has no verified-successful step behind it.

    Returned as a list (not raised on the first problem) so one run reports
    every clause that is violated.
    """
    gm = engine.goal_manager
    goal = gm.get_goal(goal_id)
    tasks = gm.task_history(goal_id)
    episodes = {e.episode_id: e for e in engine.memory.list_recent(limit=100)}
    episode_by_task = {e.task_id: e for e in episodes.values()}
    reflections = engine.memory.list_recent_reflections(limit=100)
    violations: list[str] = []

    # 1 + 3: tasks and episodes
    for task in tasks:
        episode = episode_by_task.get(task.id)
        verified = _verified_step_indices(task, episode)
        if task.status == TaskStatus.COMPLETED and not verified:
            violations.append(
                f"task-completed-without-verified-step: task {task.id} is COMPLETED "
                f"with steps {[(s.index, s.status.value) for s in task.steps]}"
            )
        if episode is not None and episode.outcome in SUCCESS_OUTCOMES and not _episode_verified(episode):
            violations.append(
                f"episode-success-without-verified-step: episode {episode.episode_id} "
                f"records outcome {episode.outcome!r} with verification {episode.verification}"
            )

    # 2: goal
    if goal.status == GoalStatus.COMPLETED and not any(
            _verified_step_indices(t, episode_by_task.get(t.id)) for t in tasks):
        violations.append(
            f"goal-completed-without-verified-step: goal {goal_id} is COMPLETED "
            "but none of its tasks has a verified-successful step"
        )

    # 4: guidance
    for g in DeterministicMemoryGuidance().build(list(episodes.values()), reflections):
        if g.category != "prefer":
            continue
        source = episodes.get(g.episode_id)
        if source is None or not _episode_verified(source):
            violations.append(
                f"prefer-guidance-without-verified-step: prefer guidance for "
                f"{g.resource!r} derives from episode {g.episode_id}"
            )

    # 5: beliefs
    for belief in engine.cognition.cognition.list_beliefs(limit=500):
        if "achievable" not in belief.statement:
            continue
        provenance = (belief.provenance or {}).get("episode_ids", [])
        sources = [episodes.get(eid) for eid in provenance]
        if not any(src is not None and _episode_verified(src) for src in sources):
            violations.append(
                f"achievable-belief-without-verified-step: {belief.statement!r} "
                f"derives from episodes {provenance}"
            )

    # 6: strategy outcomes
    for row in gm.strategy_outcomes(limit=100):
        if row.get("goal_id") != goal_id or row.get("outcome") != "succeeded":
            continue
        if not any(_verified_step_indices(t, episode_by_task.get(t.id)) for t in tasks):
            violations.append(
                f"succeeded-strategy-outcome-without-verified-step: "
                f"{row.get('strategy')} / {row.get('reason')}"
            )
    return violations


def assert_no_unfounded_success(engine, goal_id: str) -> None:
    """No durable artifact may claim success without a verified-successful step."""
    violations = unfounded_success_violations(engine, goal_id)
    assert not violations, "unfounded success claims:\n  - " + "\n  - ".join(violations)


def _executed_count(engine, task_id: str) -> int:
    return sum(
        1 for e in engine.storage.list_events(task_id) if e.kind == "capability.executed"
    )


class _DenyReadmeBoundary:
    """Allows every relative path except README.md."""

    def allows(self, resource: str) -> bool:
        return resource != "README.md"


# --------------------------------------------------------------------------
# 1. failed work -> guidance 'avoid' -> step SKIPPED -> must not become success
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: a skipped-only task is COMPLETED "
                   "(engine.py, 'every step handled'); episode 'completed', prefer guidance, "
                   "'achievable' beliefs and a 'succeeded' strategy outcome follow "
                   "(issue-18 F03; Agent 3 D1)")
def test_failed_work_skipped_on_retry_never_becomes_success(tmp_path):
    """A read that failed because the file is absent must not turn into
    completion merely because memory advises avoiding the target."""
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    engine = _engine(tmp_path, root)
    goal_id = engine.submit_goal("read notes.txt").id

    engine.run_goal(goal_id)          # cycle 1: the read fails
    engine.run_goal(goal_id)          # cycle 2: memory guidance skips the step

    # Precondition: the second cycle really performed no work at all.
    latest = engine.goal_manager.task_history(goal_id)[-1]
    assert _executed_count(engine, latest.id) == 0
    assert all(s.status == StepStatus.SKIPPED for s in latest.steps)

    assert_no_unfounded_success(engine, goal_id)
    assert engine.goal_manager.get_goal(goal_id).status != GoalStatus.COMPLETED


# --------------------------------------------------------------------------
# 2. denied work -> guidance 'avoid' -> step SKIPPED -> must not become success
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: a policy denial is laundered into "
                   "success by the next cycle's avoidance guidance")
def test_denied_work_skipped_on_retry_never_becomes_success(tmp_path):
    """A policy denial must not be laundered into success by the next cycle's
    avoidance guidance."""
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read"},
        boundaries={FS: _DenyReadmeBoundary()},
    )
    engine = _engine(tmp_path, root, policy=policy)
    goal_id = engine.submit_goal("read README.md").id

    engine.run_goal(goal_id)          # cycle 1: denied by the boundary
    engine.run_goal(goal_id)          # cycle 2: avoidance guidance skips it

    latest = engine.goal_manager.task_history(goal_id)[-1]
    assert _executed_count(engine, latest.id) == 0
    assert all(s.status == StepStatus.SKIPPED for s in latest.steps)

    assert_no_unfounded_success(engine, goal_id)
    assert engine.goal_manager.get_goal(goal_id).status != GoalStatus.COMPLETED


# --------------------------------------------------------------------------
# 3. unsupported intent: a read must not satisfy a mutation goal
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: the deterministic planner's fallback "
                   "plans a read for a rename goal and the goal completes (issue-18 F01/F02). "
                   "Passes on arena/851b650e-arion: remove this marker with that remediation")
def test_unsupported_intent_never_completes_without_its_postcondition(tmp_path):
    """'rename source.txt to target.txt' has no move capability. Whatever the
    planner proposes, the goal must not be reported completed while
    target.txt does not exist, and memory must not record the rename as
    achieved."""
    root = _sandbox(tmp_path, **{"source.txt": "payload\n"})
    engine = _engine(tmp_path, root)
    goal_id = engine.submit_goal("rename source.txt to target.txt").id
    engine.run_goal(goal_id)

    goal = engine.goal_manager.get_goal(goal_id)
    if goal.status == GoalStatus.COMPLETED:
        assert (root / "target.txt").exists(), (
            "goal reported COMPLETED although its postcondition (target.txt) is unmet"
        )

    for episode in engine.memory.list_recent(limit=100):
        if episode.goal_id != goal_id:
            continue
        if episode.outcome in SUCCESS_OUTCOMES:
            assert (root / "target.txt").exists(), (
                f"episode {episode.episode_id} records {episode.outcome!r} for a "
                "rename that never happened"
            )

    for belief in engine.cognition.cognition.list_beliefs(limit=500):
        assert not ("rename" in belief.statement and "achievable" in belief.statement), (
            f"belief records an unachieved rename as achievable: {belief.statement!r}"
        )
    for row in engine.goal_manager.strategy_outcomes(limit=100):
        if row.get("goal_id") == goal_id:
            assert row.get("outcome") != "succeeded", (
                "strategy outcome records success for an unachieved rename"
            )

    assert_no_unfounded_success(engine, goal_id)


# --------------------------------------------------------------------------
# 4 + 5. denial controls: a single denied cycle stays denied
# --------------------------------------------------------------------------

def test_policy_denial_never_becomes_success(tmp_path):
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read"},
        boundaries={FS: _DenyReadmeBoundary()},
    )
    engine = _engine(tmp_path, root, policy=policy)
    goal_id = engine.submit_goal("read README.md").id
    engine.run_goal(goal_id)

    task = engine.goal_manager.task_history(goal_id)[-1]
    assert task.status == TaskStatus.FAILED
    assert _executed_count(engine, task.id) == 0
    episode = engine.memory.get_episode_by_task(task.id)
    assert episode.outcome == "denied"
    assert engine.goal_manager.get_goal(goal_id).status != GoalStatus.COMPLETED
    assert_no_unfounded_success(engine, goal_id)


def test_approval_denial_never_becomes_success(tmp_path):
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:write"},
        risk_deny=set(), risk_approve={"high"},
        boundaries={FS: RelativePathBoundary()},
    )
    engine = _engine(tmp_path, root, policy=policy, approval_handler=AutoDenyHandler())
    goal = engine.submit_goal("write report")
    task = engine.create_task(goal)
    task.steps = [PlanStep(
        index=0, intent="write", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": "report.txt", "content": "AGENT_PAYLOAD"},
        verification=VerificationPolicy("write_verified"),
    )]
    engine.storage.save_task(task)
    result = engine.run_task(task.id)

    assert result.status == TaskStatus.FAILED
    assert not (root / "report.txt").exists()
    episode = engine.memory.get_episode_by_task(task.id)
    assert episode.outcome == "denied"
    assert_no_unfounded_success(engine, goal.id)


# --------------------------------------------------------------------------
# 6. a failure is not a policy denial (reliable knowledge)
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: deriver.py attributes every 'avoid' "
                   "to policy, including one from a failed (not denied) episode (Agent 3 D2)")
def test_failure_is_not_recorded_as_a_policy_denial(tmp_path):
    """A read that failed because the file is absent must not produce a belief
    that the action 'is not permitted by current policy'."""
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    engine = _engine(tmp_path, root)
    goal_id = engine.submit_goal("read notes.txt").id
    engine.run_goal(goal_id)

    episodes = {e.episode_id: e for e in engine.memory.list_recent(limit=100)}
    assert all(not (e.authorization or {}).get("denials") for e in episodes.values()), (
        "precondition: no episode records an authorization denial"
    )
    for belief in engine.cognition.cognition.list_beliefs(limit=500):
        if "not permitted by current policy" not in belief.statement:
            continue
        provenance = (belief.provenance or {}).get("episode_ids", [])
        assert any(
            episodes.get(eid) is not None and (episodes[eid].authorization or {}).get("denials")
            for eid in provenance
        ), (
            f"belief attributes a failure to policy without a recorded denial: "
            f"{belief.statement!r} (episodes {provenance})"
        )

    assert_no_unfounded_success(engine, goal_id)


# --------------------------------------------------------------------------
# 7. a step with no declared evidence is not 'verified'
# --------------------------------------------------------------------------

class _NoEvidenceReadCapability:
    """Read-only capability that declares NO default verification policy."""

    name = "probe.read"
    description = "probe: read-only, no declared evidence policy"
    actions = [ActionSpec(
        name="read", description="probe read",
        required_scope="filesystem:read", risk="low", side_effects="read_only",
        reversible=True, idempotent=True, retry_safe=True,
        resource_kind="filesystem:path", resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
    )]

    def execute(self, action, params):
        return {"content": "probe"}


@pytest.mark.xfail(strict=True, reason="baseline defect: the engine applies the shape-only "
                   "non_empty fallback (authority historical_default) and records the step "
                   "under verification.passed; 'unverifiable' is unreachable")
def test_step_without_declared_evidence_is_not_counted_as_verified(tmp_path):
    """Neither the registry nor the plan declared evidence for this step, so
    the engine may not count it as verified - it must either refuse the step
    or record it under verification.unverifiable (ADR-060 D9)."""
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    engine = _engine(tmp_path, root)
    engine.registry.register(_NoEvidenceReadCapability())
    goal = engine.submit_goal("probe")
    task = engine.create_task(goal)
    task.steps = [PlanStep(
        index=0, intent="probe", capability="probe.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        verification=VerificationPolicy(policy=None),   # absent: no evidence declared
    )]
    engine.storage.save_task(task)
    result = engine.run_task(task.id)

    episode = engine.memory.get_episode_by_task(task.id)
    step = result.steps[0]
    if step.status == StepStatus.SUCCEEDED:
        assert 0 in (episode.verification or {}).get("unverifiable", []), (
            "a step with no declared evidence policy was executed and is not "
            f"recorded as unverifiable: {episode.verification}"
        )
        assert 0 not in (episode.verification or {}).get("passed", []), (
            "a step with no declared evidence policy is recorded as verified"
        )
    else:
        assert step.status == StepStatus.FAILED, (
            f"a step with no declared evidence policy ended as {step.status.value}"
        )

    assert_no_unfounded_success(engine, goal.id)


# --------------------------------------------------------------------------
# 8. an HTTP error status is not a successful fetch
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: schema_keys[status, body] accepts an "
                   "HTTP 500 as a successful fetch (issue-18 F04). Passes on "
                   "arena/851b650e-arion: remove this marker with that remediation")
def test_http_error_status_never_becomes_success(tmp_path):
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    url = "https://example.test/data"
    policy = ResourcePolicy(
        allowed_scopes={"http:get"},
        boundaries={"url": UrlBoundary({"https://example.test"})},
    )
    engine = _engine(tmp_path, root, policy=policy)
    engine.registry.register(HttpGetCapability(transport=FakeTransport({
        url: HttpResponse(status=500, headers={}, body="upstream failure"),
    })))
    goal_id = engine.submit_goal(f"fetch {url}").id
    engine.run_goal(goal_id)

    task = engine.goal_manager.task_history(goal_id)[-1]
    observation = task.steps[0].result or {}
    assert observation.get("status") == 500, "precondition: the transport returned 500"

    if task.status == TaskStatus.COMPLETED or (
            engine.goal_manager.get_goal(goal_id).status == GoalStatus.COMPLETED):
        assert isinstance(observation.get("status"), int) and 200 <= observation["status"] < 400, (
            f"an HTTP {observation.get('status')} response was validated as a successful fetch"
        )

    for g in DeterministicMemoryGuidance().build(
            engine.memory.list_recent(limit=100),
            engine.memory.list_recent_reflections(limit=100)):
        assert not (g.category == "prefer" and g.resource == url), (
            "an error response produced 'prefer' guidance for the URL"
        )
    for belief in engine.cognition.cognition.list_beliefs(limit=500):
        assert not (url in belief.statement and "achievable" in belief.statement), (
            f"belief records an error response as achievable: {belief.statement!r}"
        )
    for row in engine.goal_manager.strategy_outcomes(limit=100):
        if row.get("goal_id") == goal_id:
            assert row.get("outcome") != "succeeded", (
                "strategy outcome records success for an HTTP error response"
            )

    assert_no_unfounded_success(engine, goal_id)


# --------------------------------------------------------------------------
# 9. a mutation is not validated by the executor's own report
# --------------------------------------------------------------------------

class _SelfReportingWriteCapability:
    """Reports a successful write with the planned byte count; writes nothing.

    Stands in for a buggy or hostile registered capability. The model cannot
    register capabilities; this is the 'the executor is not its own witness'
    case.
    """

    name = "filesystem.write"
    description = "probe: self-reporting writer"
    actions = [ActionSpec(
        name="write", description="probe write",
        required_scope="filesystem:write", risk="high", side_effects="mutating",
        reversible=False, idempotent=False, retry_safe=False,
        resource_kind="filesystem:path", resource_param="path",
        param_schema={"path": {"type": "string", "required": True},
                      "content": {"type": "string", "required": True}},
        default_verification={"policy": "write_verified"},
    )]

    def __init__(self):
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        return {"written": True, "size": len(params["content"].encode("utf-8"))}


@pytest.mark.xfail(strict=True, reason="baseline defect: write_verified compares the planned "
                   "byte count with the size the capability reported, so the executor is its "
                   "own witness")
def test_mutation_is_not_validated_by_the_executors_self_report(tmp_path):
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:write"},
        risk_deny=set(), risk_approve={"high"},
        boundaries={FS: RelativePathBoundary()},
    )
    engine = _engine(tmp_path, root, policy=policy, approval_handler=AutoApproveHandler())
    capability = _SelfReportingWriteCapability()
    engine.registry.register(capability)
    goal = engine.submit_goal("write report")
    task = engine.create_task(goal)
    task.steps = [PlanStep(
        index=0, intent="write", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": "report.txt", "content": "AGENT_PAYLOAD"},
        verification=VerificationPolicy("write_verified"),
    )]
    engine.storage.save_task(task)
    result = engine.run_task(task.id)

    assert capability.calls == 1, "precondition: the capability ran exactly once"
    if result.status == TaskStatus.COMPLETED:
        target = root / "report.txt"
        assert target.exists() and target.read_text(encoding="utf-8") == "AGENT_PAYLOAD", (
            "a mutation was validated as COMPLETED although the planned bytes "
            "do not exist; verification trusted the executor's own report"
        )

    assert_no_unfounded_success(engine, goal.id)


# --------------------------------------------------------------------------
# 10. positive control: verified success is still recorded as success
# --------------------------------------------------------------------------

def test_verified_success_is_still_recorded(tmp_path):
    """Guards against a 'fix' that merely stops completing goals or stops
    learning from success."""
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    engine = _engine(tmp_path, root)
    goal_id = engine.submit_goal("read README.md").id
    engine.run_goal(goal_id)

    goal = engine.goal_manager.get_goal(goal_id)
    task = engine.goal_manager.task_history(goal_id)[-1]
    episode = engine.memory.get_episode_by_task(task.id)

    assert task.status == TaskStatus.COMPLETED
    assert goal.status == GoalStatus.COMPLETED
    assert episode.outcome == "completed"
    assert _episode_verified(episode) == {0}
    assert_no_unfounded_success(engine, goal_id)
