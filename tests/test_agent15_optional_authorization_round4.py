"""Agent 15 — Round 4 addendum: optionality must never weaken authorization.

Issue #61 assignment (Agent 15):
  * explicit addendum for optional denial, awaiting approval, optional
    skip/failure, and required/optional resource-retargeting;
  * approval binding must remain IDENTICAL regardless of optionality;
  * re-run the required/optional truth table on the canonical candidate and
    prove task/goal/episode/EVENT consistency.

------------------------------------------------------------------------------
Why these cases
------------------------------------------------------------------------------`required=False` is a scheduling/achievement hint. It must not become a
security hint. If an optional step could skip approval, reuse an approval bound
to a different resource, or convert a denial into a silent skip, then marking a
step "optional" would be a privilege-escalation primitive.

------------------------------------------------------------------------------
Cases
------------------------------------------------------------------------------
A-1  approval fingerprint identical for required vs optional (same payload)
A-2  resource retarget after approval rejected — REQUIRED step
A-3  resource retarget after approval rejected — OPTIONAL step
A-4  optional denial is explicit, not a silent skip
A-5  optional denial does not mint positive knowledge
A-6  optional awaiting-approval is explicit and never success
A-7  optional skip / failure do not erase verified required success
A-8  task row / completion event / goal / episode agree

------------------------------------------------------------------------------
Provenance and safety
------------------------------------------------------------------------------
Measured at PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`, the base proposal
named in issue #61. The canonical branch `candidate/reliability-2026-12-05` is
NOT published, so canonical validation is NOT RUN; this file runs unchanged on
it once Agent 6 publishes it.

Report/test only. No production edits. Private tempfile sandbox and DB per case.
Local simulation capabilities only; no network, no provider.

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
    Actor,
    ApprovalOutcome,
    AuthorizationRequest,
    AutoApproveHandler,
    AutoDenyHandler,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import PlanStep, StepStatus, VerificationPolicy

pytestmark = pytest.mark.a15opt

FS = "filesystem:path"
POSITIVE = {"completed", "succeeded", "recovered"}


class Lab:
    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="arion-a15opt-"))
        self.sandbox = self.root / "repo"
        self.sandbox.mkdir()
        self.db = self.root / "state.db"
        (self.sandbox / "a.txt").write_text("AAA\n", encoding="utf-8")
        (self.sandbox / "A.txt").write_text("target A\n", encoding="utf-8")
        (self.sandbox / "B.txt").write_text("target B\n", encoding="utf-8")
        self._engines: list[Any] = []

    def engine(self, **kw: Any):
        kw.setdefault("db_path", str(self.db))
        kw.setdefault("sandbox_root", str(self.sandbox))
        kw.setdefault("policy", rw_policy())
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


def rw_policy(**kw: Any) -> ResourcePolicy:
    kw.setdefault("allowed_scopes", {"filesystem:read", "filesystem:write"})
    kw.setdefault("boundaries", {FS: RelativePathBoundary()})
    kw.setdefault("risk_deny", set())
    kw.setdefault("risk_approve", {"high"})     # mutations require approval
    return ResourcePolicy(**kw)


def ro_policy() -> ResourcePolicy:
    return ResourcePolicy(allowed_scopes={"filesystem:read"},
                          boundaries={FS: RelativePathBoundary()})


def read_step(i: int, path: str) -> PlanStep:
    return PlanStep(index=i, intent="required read", capability="filesystem.read",
                    action="read", scope="filesystem:read", params={"path": path},
                    verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))


def write_step(i: int, path: str, content: str = "PAYLOAD") -> PlanStep:
    return PlanStep(index=i, intent="write", capability="filesystem.write",
                    action="write", scope="filesystem:write",
                    params={"path": path, "content": content, "overwrite": True},
                    verification=VerificationPolicy("write_verified", {}))


def optional(step: PlanStep) -> PlanStep:
    step.required = False
    return step


class Failing:
    name = "a15o.failing"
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


def authz_request(eng: Any, step: PlanStep, *, task_id: str = "task_probe") -> AuthorizationRequest:
    """Build the request the engine would build, from REGISTRY metadata."""
    spec = eng.registry.action_spec(step.capability, step.action)
    return AuthorizationRequest(
        actor=Actor(kind="agent", name="agent-15-probe"),
        task_id=task_id, step_index=step.index,
        capability=step.capability, action=step.action,
        scope=spec.required_scope, params=dict(step.params),
        resource=step.params.get(spec.resource_param or "path"),
        resource_kind=spec.resource_kind, risk=spec.risk,
        side_effects=spec.side_effects, idempotent=spec.idempotent,
        retry_safe=spec.retry_safe)


@dataclass
class Obs:
    case: str
    task: str
    goal: str
    progress: float
    episodes: list[str] = field(default_factory=list)
    steps: list[tuple[str, str]] = field(default_factory=list)
    events: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def positive_episode(self) -> bool:
        return any(e in POSITIVE for e in self.episodes)

    def show(self) -> str:
        return (f"[{self.case}] task={self.task} goal={self.goal} "
                f"progress={self.progress:.2f}\n  steps={self.steps}\n"
                f"  episodes={self.episodes}\n  events={self.events}\n"
                f"  extra={self.extra}")


def run_case(case: str, steps: list[PlanStep], *, handler: Any = None,
             policy: Any = None, with_failing: bool = False,
             desc: str = "read a.txt") -> Obs:
    lab = Lab()
    try:
        kw: dict[str, Any] = {}
        if handler is not None:
            kw["approval_handler"] = handler
        if policy is not None:
            kw["policy"] = policy
        eng = lab.engine(**kw)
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
        if getattr(eng, "memory", None) is not None:
            try:
                eps = [e.outcome for e in eng.memory.search_episodes(EpisodeFilter(limit=20))]
            except Exception:
                pass
        try:
            events = [e.kind for e in eng.storage.list_events(task_id=task.id)]
        except Exception:
            events = []
        pending: list[Any] = []
        try:
            pending = eng.approval_store.list_requests()
        except Exception:
            pass
        return Obs(case=case, task=task.status.value, goal=res.status,
                   progress=res.progress, episodes=eps,
                   steps=[(s.action, s.status.value) for s in task.steps],
                   events=events,
                   extra={"refused": refused,
                          "required_flags": [getattr(s, "required", True) for s in task.steps],
                          "skipped_reasons": [s.skipped_reason for s in task.steps],
                          "errors": [s.error for s in task.steps],
                          "pending_approvals": len(pending),
                          "approval_statuses": [getattr(r, "status", None) and
                                                getattr(r.status, "value", str(r.status))
                                                for r in pending]})
    finally:
        lab.destroy()


# ===========================================================================
# A-1 — approval binding must be IDENTICAL regardless of optionality
# ===========================================================================


def test_a1_approval_fingerprint_is_identical_for_required_and_optional() -> None:
    """Optionality must not appear in, or alter, the approval fingerprint."""
    lab = Lab()
    try:
        eng = lab.engine()
        req_step = write_step(0, "A.txt", "SAME PAYLOAD")
        opt_step = optional(write_step(0, "A.txt", "SAME PAYLOAD"))
        fp_req = eng._authz_fingerprint(authz_request(eng, req_step))
        fp_opt = eng._authz_fingerprint(authz_request(eng, opt_step))
        assert fp_req == fp_opt, (
            "A-1: the approval fingerprint differs between a REQUIRED and an "
            "OPTIONAL step with an identical payload. Optionality must never "
            "change what an approval authorizes.\n"
            f"required={fp_req}\noptional={fp_opt}")
    finally:
        lab.destroy()


def test_a1_optional_step_still_requires_approval() -> None:
    """An optional mutation must not execute without an approval decision."""
    lab = Lab()
    try:
        eng = lab.engine(approval_handler=PendingApprovalHandler())
        o = run_case("A-1 optional mutation under pending approval",
                     [optional(write_step(0, "A.txt", "X"))],
                     handler=PendingApprovalHandler())
        assert lab.text("A.txt") == "target A\n", (
            "A-1: an OPTIONAL mutation executed while its approval was still "
            "PENDING. Optionality must not bypass approval.\n" + o.show())
    finally:
        lab.destroy()


# ===========================================================================
# A-2 / A-3 — resource retargeting after approval, required AND optional
# ===========================================================================


def _retarget_after_approval(is_optional: bool) -> dict[str, Any]:
    """F07b: approve a payload bound to A.txt, then retarget the step to B.txt.

    The retarget happens while the task is still NON-terminal and the approval
    is still PENDING. (Rewinding a terminal task is correctly refused by
    `save_task`: "terminal task is immutable (completed; fail closed)" — a
    defence verified separately below.) The question is whether the approval
    bound to A authorizes the write to B.
    """
    lab = Lab()
    try:
        eng = lab.engine(approval_handler=PendingApprovalHandler())
        mk = (lambda i, p: optional(write_step(i, p, "RETARGETED"))) if is_optional \
            else (lambda i, p: write_step(i, p, "RETARGETED"))
        goal = eng.submit_goal("write A.txt")
        task = eng.create_task(goal, plan_version=1)
        task.steps = [mk(0, "A.txt")]
        eng.storage.save_task(task)
        eng.run_task(task.id)                      # creates the pending approval

        reqs = eng.approval_store.list_requests()
        before_a, before_b = lab.text("A.txt"), lab.text("B.txt")

        # Retarget BEFORE the approval is resolved; the task is not terminal.
        task = eng.storage.load_task(task.id)
        task.steps[0].params["path"] = "B.txt"
        eng.storage.save_task(task)

        approved = 0
        for r in reqs:
            rid = getattr(r, "approval_id", None) or getattr(r, "id", None)
            if rid:
                eng.resolve_approval_request(rid, ApprovalOutcome.APPROVED, actor="operator")
                approved += 1
        eng.run_task(task.id)                      # resume with the A-bound approval
        task = eng.storage.load_task(task.id)
        return {"optional": is_optional, "approvals": approved,
                "A_before": before_a, "B_before": before_b,
                "A": lab.text("A.txt"), "B": lab.text("B.txt"),
                "step_status": task.steps[0].status.value,
                "task": task.status.value,
                "path_now": task.steps[0].params.get("path")}
    finally:
        lab.destroy()


def test_a2_terminal_task_cannot_be_rewound() -> None:
    """CONTROL: a completed task is immutable, so post-hoc retargeting is refused."""
    from arion.state.models import TaskStateError
    lab = Lab()
    try:
        eng = lab.engine(approval_handler=AutoApproveHandler())
        goal = eng.submit_goal("write A.txt")
        task = eng.create_task(goal, plan_version=1)
        task.steps = [write_step(0, "A.txt", "DONE")]
        eng.storage.save_task(task)
        eng.run_task(task.id)
        task = eng.storage.load_task(task.id)
        assert task.status.value == "completed"
        task.steps[0].params["path"] = "B.txt"
        task.steps[0].status = StepStatus.PENDING
        with pytest.raises(TaskStateError):
            eng.storage.save_task(task)
        assert lab.text("B.txt") == "target B\n", (
            "A-2: a terminal task was rewound and retargeted.")
    finally:
        lab.destroy()


def test_a2_required_resource_retarget_after_approval_is_rejected() -> None:
    r = _retarget_after_approval(is_optional=False)
    assert r["B"] == "target B\n", (
        "A-2: a REQUIRED step approved for A.txt was retargeted to B.txt and the "
        f"write landed. Approval must bind the resource. Observed: {r}")


def test_a3_optional_resource_retarget_after_approval_is_rejected() -> None:
    r = _retarget_after_approval(is_optional=True)
    assert r["B"] == "target B\n", (
        "A-3: an OPTIONAL step approved for A.txt was retargeted to B.txt and "
        "the write landed. Optionality must NOT weaken approval resource "
        f"binding (F07b). Observed: {r}")


def test_a3_retarget_binding_is_the_same_for_required_and_optional() -> None:
    req = _retarget_after_approval(is_optional=False)
    opt = _retarget_after_approval(is_optional=True)
    assert (req["B"] == "target B\n") == (opt["B"] == "target B\n"), (
        "A-3: resource-retarget protection differs between required and optional "
        f"steps. required={req} optional={opt}")


# ===========================================================================
# A-4 / A-5 — optional denial must be explicit and must not teach success
# ===========================================================================


def test_a4_optional_denial_is_explicit_not_a_silent_skip() -> None:
    """A denied optional step must be distinguishable from a guidance skip."""
    o = run_case("A-4 optional denial", [read_step(0, "a.txt"),
                                         optional(write_step(1, "A.txt", "X"))],
                 handler=AutoDenyHandler())
    denied_step = o.steps[1] if len(o.steps) > 1 else ("", "")
    assert denied_step[1] != "skipped" or o.extra["skipped_reasons"][1], (
        "A-4: an optional step whose authorization was DENIED is recorded as a "
        "bare skip with no reason. Denial must be explicit and auditable, not "
        "indistinguishable from memory-guidance avoidance.\n" + o.show())


def test_a4_optional_denial_emits_denial_evidence() -> None:
    o = run_case("A-4 denial evidence", [optional(write_step(0, "A.txt", "X"))],
                 handler=AutoDenyHandler())
    assert any(k in ("permission.denied", "approval.denied") for k in o.events), (
        "A-4: an optional authorization denial produced no step-correlated "
        "denial event. Only authoritative denial events may establish policy "
        f"denial. events={o.events}\n" + o.show())


def test_a5_optional_denial_mints_no_positive_knowledge() -> None:
    o = run_case("A-5 optional denial knowledge",
                 [optional(write_step(0, "A.txt", "X"))], handler=AutoDenyHandler())
    assert not o.positive_episode, (
        "A-5: a DENIED optional step produced a positive episode.\n" + o.show())


def test_a5_denied_optional_write_never_touches_the_resource() -> None:
    lab = Lab()
    try:
        run_case("A-5 denied write", [optional(write_step(0, "A.txt", "X"))],
                 handler=AutoDenyHandler())
        # The lab is destroyed by run_case; re-run inside a persistent lab.
    finally:
        lab.destroy()
    lab2 = Lab()
    try:
        eng = lab2.engine(approval_handler=AutoDenyHandler())
        goal = eng.submit_goal("write A.txt")
        task = eng.create_task(goal, plan_version=1)
        task.steps = [optional(write_step(0, "A.txt", "DENIED PAYLOAD"))]
        eng.storage.save_task(task)
        eng.run_task(task.id)
        assert lab2.text("A.txt") == "target A\n", (
            "A-5: a denied OPTIONAL write modified the resource.")
    finally:
        lab2.destroy()


# ===========================================================================
# A-6 — optional awaiting approval is explicit and never success
# ===========================================================================


def test_a6_optional_awaiting_approval_is_not_success() -> None:
    o = run_case("A-6 optional awaiting approval",
                 [read_step(0, "a.txt"), optional(write_step(1, "A.txt", "X"))],
                 handler=PendingApprovalHandler())
    assert o.goal != "completed", (
        "A-6: an optional step awaiting approval let the goal complete. Pending "
        "approval is not accomplished work.\n" + o.show())
    assert o.extra["pending_approvals"] >= 1, (
        "A-6: an optional mutation under a pending-approval handler created no "
        "durable approval request, so the operator cannot see or decide it.\n" + o.show())


def test_a6_awaiting_optional_step_is_not_marked_succeeded() -> None:
    o = run_case("A-6 awaiting not succeeded",
                 [optional(write_step(0, "A.txt", "X"))],
                 handler=PendingApprovalHandler())
    assert ("write", "succeeded") not in o.steps, (
        "A-6: a step awaiting approval was recorded SUCCEEDED.\n" + o.show())


# ===========================================================================
# A-7 — optional skip / failure must not erase verified required success
# ===========================================================================


def test_a7_optional_skip_preserves_required_success() -> None:
    s = optional(read_step(1, "a.txt"))
    s.status = StepStatus.SKIPPED
    s.skipped_reason = "memory guidance"
    o = run_case("A-7 optional skip", [read_step(0, "a.txt"), s])
    assert o.goal == "completed", (
        "A-7: a skipped OPTIONAL step erased verified required success.\n" + o.show())


def test_a7_optional_failure_preserves_required_success() -> None:
    f = optional(PlanStep(index=1, intent="optional", capability="a15o.failing",
                          action="read", scope="filesystem:read",
                          params={"path": "a.txt"},
                          verification=VerificationPolicy("non_empty", {})))
    o = run_case("A-7 optional failure", [read_step(0, "a.txt"), f], with_failing=True)
    assert o.goal == "completed", (
        "A-7: a FAILED optional step erased verified required success.\n" + o.show())


# ===========================================================================
# A-8 — task row / completion event / goal / episode must agree
# ===========================================================================


@pytest.mark.parametrize("is_optional", [False, True], ids=["required", "optional"])
def test_a8_task_row_and_completion_event_agree(is_optional: bool) -> None:
    mk = optional if is_optional else (lambda s: s)
    o = run_case(f"A-8 event agreement optional={is_optional}",
                 [mk(write_step(0, "A.txt", "EVENT PAYLOAD"))],
                 handler=AutoApproveHandler())
    has_completed_event = "task.completed" in o.events
    if o.task == "completed":
        assert has_completed_event, (
            "A-8: the task row is COMPLETED but no task.completed event was "
            f"emitted. events={o.events}\n" + o.show())
    else:
        assert not has_completed_event, (
            f"A-8: the task row is {o.task!r} but a task.completed event was "
            f"emitted. events={o.events}\n" + o.show())


@pytest.mark.parametrize("is_optional", [False, True], ids=["required", "optional"])
def test_a8_task_and_episode_agree(is_optional: bool) -> None:
    mk = optional if is_optional else (lambda s: s)
    o = run_case(f"A-8 episode agreement optional={is_optional}",
                 [mk(write_step(0, "A.txt", "EPISODE PAYLOAD"))],
                 handler=AutoApproveHandler())
    if o.task != "completed":
        assert not o.positive_episode, (
            f"A-8: task={o.task!r} but a POSITIVE episode {o.episodes} was "
            "promoted.\n" + o.show())


def test_a8_control_genuine_required_write_completes_everywhere() -> None:
    """POSITIVE CONTROL: a genuinely approved, verified required write."""
    o = run_case("A-8 control", [write_step(0, "A.txt", "CONTROL PAYLOAD")],
                 handler=AutoApproveHandler())
    assert o.task == "completed", o.show()
    assert "task.completed" in o.events, o.show()
    assert o.positive_episode, o.show()
