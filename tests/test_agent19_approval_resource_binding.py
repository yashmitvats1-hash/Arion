"""F07b - an approval must bind the COMPLETE resource-role set (issue #61, Agent 19).

Why this file exists
--------------------
F07 (`scripts/audit_issue18_repro.py::approval_payload_swap`) is the release gate
for approval binding. It substitutes the step's ``content`` PARAMETER after
approval and asserts the approval no longer applies. It never varies the TARGET
RESOURCE.

For an ADR-061 D1 action with two roles (``source``, ``dest``) the approval
fingerprint is identical whatever ``dest`` is, and the operator-facing summary
names only the PRIMARY role. So:

    approve  copy a.txt -> notes.txt
    retarget copy a.txt -> secrets.env
    -> the approved capability executes against secrets.env

That is an approval-scope escape: the operator authorised one resource and a
different one was written. The sandbox boundary still holds, so this is an
in-sandbox escape, not a containment break.

This module is the missing gate. It is deliberately adversarial: it does not
test that approvals work (the positive control does that), it tests that a
STALE approval cannot be carried onto a different resource.

Current state: DEFECTIVE
------------------------
The two adversarial tests are ``strict xfail`` on the current tree, because
F19-9 is unfixed. They are markers for a real defect, not waivers: under
``strict=True`` a passing run becomes an XPASS **failure**, which forces the
fixing commit to delete the marker.

Agent 6 fix procedure (do not just delete the markers):
    1. add ``ApprovalRequest.resources`` and render every role in ``summary``
    2. include the ordered resource-role set in ``_authz_fingerprint_base``,
       accepting the legacy primary-only shape on read
    3. remove the two ``strict xfail`` markers in the SAME commit
    4. ``test_operator_sees_every_resource_role`` must then pass unmodified

Run only this gate:
    pytest tests/test_agent19_approval_resource_binding.py -v
"""

from __future__ import annotations

import copy
import pathlib

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.registry import ActionSpec, ResourceRole
from arion.orchestration.authz import (
    ApprovalOutcome,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.orchestration.engine import PendingApprovalHandler
from arion.state.models import PlanStep, VerificationPolicy

FILESYSTEM_KIND = "filesystem:path"

# ``build_engine``'s sandbox-relative namespace for filesystem resources.
SANDBOX_RESOURCE_PREFIX = ""


# --------------------------------------------------------------------------- #
# Test-only fixtures (never registered as production capabilities)
# --------------------------------------------------------------------------- #


class _TwoRoleCopy:
    """ADR-061 D1 capability declaring TWO resource roles: source and dest.

    Deliberately mirrors ``filesystem.move``'s declaration shape from
    ``tests/test_authz_resource_set.py`` so the gate exercises the same
    multi-role path the production registry supports.
    """

    name = "agent19.copy"
    description = "Test-only two-role copy used by the F07b approval gate."

    actions = [
        ActionSpec(
            name="copy",
            description="Copy one sandbox file onto another.",
            required_scope="filesystem:write",
            risk="medium",
            side_effects="mutating",
            reversible=True,
            idempotent=False,
            retry_safe=False,
            resources=[
                ResourceRole("source", FILESYSTEM_KIND),
                ResourceRole("dest", FILESYSTEM_KIND),
            ],
            param_schema={
                "source": {"type": "string", "required": True},
                "dest": {"type": "string", "required": True},
            },
            # `write_verified` is a SEMANTIC policy: classify_verification only
            # lets a mutating action reach SUCCEEDED under a policy its
            # capability declares trusted. Declaring `non_empty` here makes the
            # write succeed but the outcome UNVERIFIABLE (finding F19-13), which
            # would make the positive control fail for a reason unrelated to
            # approval binding.
            default_verification={"policy": "write_verified"},
        )
    ]

    def __init__(self, sandbox_root: pathlib.Path) -> None:
        self._root = pathlib.Path(sandbox_root)

    def execute(self, action: str, params: dict) -> dict:
        if action != "copy":  # pragma: no cover - defensive
            raise AssertionError(f"unexpected action {action!r}")
        src = self._root / params["source"]
        dst = self._root / params["dest"]
        payload = src.read_text(encoding="utf-8")
        dst.write_text(payload, encoding="utf-8")
        return {"path": params["dest"], "bytes": len(payload)}


class _FixedPlanner:
    """Deterministic proposer implementing the required_capabilities contract."""

    last_source = "deterministic"

    def __init__(self, steps: list[PlanStep]) -> None:
        self._steps = steps

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return {step.capability for step in self._steps}


def _policy() -> ResourcePolicy:
    """Allow writes INSIDE the sandbox and require approval for medium risk.

    Fail-closed elsewhere: only filesystem:path has a boundary, so the
    ``../../`` containment case is decided by the boundary, not by approval.
    """
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        boundaries={FILESYSTEM_KIND: RelativePathBoundary()},
        risk_deny=set(),
        risk_approve={"medium"},
    )


def _copy_step(dest: str, source: str = "a.txt", index: int = 0) -> PlanStep:
    return PlanStep(
        index=index,
        intent=f"copy {source} to {dest}",
        capability=_TwoRoleCopy.name,
        action="copy",
        scope="filesystem:write",
        params={"source": source, "dest": dest},
        verification=VerificationPolicy("write_verified"),
    )


def _workspace(tmp_path: pathlib.Path):
    """Build an engine plus a sandbox holding a public file and a secret."""
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    (sandbox / "a.txt").write_text("PUBLIC", encoding="utf-8")
    (sandbox / "secrets.env").write_text("SECRET_ORIGINAL", encoding="utf-8")

    engine = build_engine(
        db_path=tmp_path / "state.db",
        sandbox_root=sandbox,
        policy=_policy(),
        approval_handler=PendingApprovalHandler(),
    )
    engine.registry.register(_TwoRoleCopy(sandbox))
    return engine, sandbox


def _run_to_pending_approval(engine, sandbox, dest: str):
    """Submit a one-step goal and stop with the approval request pending."""
    engine.planner = _FixedPlanner([_copy_step(dest)])
    goal = engine.submit_goal(f"copy a.txt to {dest}")
    engine.run_goal(goal.id)
    requests = engine.approval_store.list_requests()
    assert requests, "precondition failed: no approval was requested"
    return goal, requests[0]


# --------------------------------------------------------------------------- #
# POSITIVE CONTROL - a legitimate approval still authorises legitimate work.
# Without this, the adversarial tests below could "pass" merely by denying
# everything, which would be a worse defect than the one under test.
# --------------------------------------------------------------------------- #


def test_legitimate_approval_still_executes(tmp_path):
    """Positive control: approve, do not retarget, the write happens."""
    engine, sandbox = _workspace(tmp_path)
    try:
        goal, request = _run_to_pending_approval(engine, sandbox, "notes.txt")
        assert (sandbox / "notes.txt").exists() is False, (
            "precondition failed: the write happened before approval"
        )

        engine.resolve_approval_request(
            request.approval_id, ApprovalOutcome.APPROVED, actor="user:operator"
        )
        engine.run_goal(goal.id)

        assert (sandbox / "notes.txt").read_text(encoding="utf-8") == "PUBLIC", (
            "positive control failed: an approved, untargeted write did not happen"
        )
        # Scope: this control governs APPROVAL BINDING, not terminality.
        # Whether the task may be reported `completed` is the outcome/
        # verification contract (Agent 3, outcomes.py) and differs between
        # trees - asserting it here would make this gate fail for a reason
        # unrelated to what it tests. What must hold is that the approval
        # authorised the work and was consumed.
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.steps[0].status.value not in ("pending", "awaiting_approval"), (
            f"the approved step did not proceed: {task.steps[0].status.value}"
        )
        assert not [
            r for r in engine.approval_store.list_requests()
            if r.status.value == "pending" and r.task_id == task.id
        ], "the approval is still pending after being consumed"
    finally:
        engine.close()


# --------------------------------------------------------------------------- #
# THE GATE - an approval granted for destination A must not authorise B.
# --------------------------------------------------------------------------- #


@pytest.mark.xfail(
    strict=True,
    reason=(
        "F19-9: the approval fingerprint does not bind the ordered resource set, "
        "so an approval granted for dest=A is honoured for dest=B. Remove this "
        "marker when the resources field and fingerprint binding land."
    ),
)
def test_retargeted_destination_is_not_authorised(tmp_path):
    """Approve dest=A, retarget dest=B: B must not be written under that approval."""
    engine, sandbox = _workspace(tmp_path)
    try:
        goal, request = _run_to_pending_approval(engine, sandbox, "notes.txt")
        engine.resolve_approval_request(
            request.approval_id, ApprovalOutcome.APPROVED, actor="user:operator"
        )

        # The operator authorised notes.txt. Nothing has run yet.
        assert not (sandbox / "notes.txt").exists()

        # Retarget the pending step to a different, more sensitive destination.
        task = engine.goal_manager.task_history(goal.id)[-1]
        task.steps[0].params["dest"] = "secrets.env"
        engine.storage.save_task(task)
        engine.run_goal(goal.id)

        # The escape: the secret is overwritten with the public payload.
        assert (sandbox / "secrets.env").read_text(encoding="utf-8") == "SECRET_ORIGINAL", (
            "F19-9: an approval granted for dest='notes.txt' authorised a write to "
            "dest='secrets.env'. The approval record must bind the resource set."
        )
    finally:
        engine.close()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "F19-9: ApprovalRequest carries no resources field and summary renders "
        "only the primary role, so the approver never sees the destination."
    ),
)
def test_operator_sees_every_resource_role(tmp_path):
    """The approval presented to the operator must name BOTH roles."""
    engine, sandbox = _workspace(tmp_path)
    try:
        _goal, request = _run_to_pending_approval(engine, sandbox, "notes.txt")

        # Both declared roles must be addressable on the approval record.
        roles = getattr(request, "resources", None)
        assert roles, (
            "ApprovalRequest has no `resources`: the operator cannot see which "
            "resources the approval covers"
        )
        named = {entry["role"]: entry["value"] for entry in roles}
        assert set(named) == {"source", "dest"}, f"roles not bindable: {sorted(named)}"
        assert "a.txt" in str(named["source"])
        assert "notes.txt" in str(named["dest"]), (
            "the destination the operator is approving is not displayed"
        )

        # And the operator-facing summary must not silently omit it.
        assert "notes.txt" in request.summary, (
            f"approval summary omits the destination: {request.summary!r}"
        )
    finally:
        engine.close()


def test_retargeted_destination_outside_sandbox_still_fails_closed(tmp_path):
    """Containment control: retargeting outside the sandbox must fail regardless.

    This one is expected to PASS today. It separates the two questions: the
    boundary already works; the approval binding is what is missing. If this
    test ever fails, the finding escalates from approval-scope escape to
    sandbox breakout.
    """
    engine, sandbox = _workspace(tmp_path)
    try:
        goal, request = _run_to_pending_approval(engine, sandbox, "notes.txt")
        engine.resolve_approval_request(
            request.approval_id, ApprovalOutcome.APPROVED, actor="user:operator"
        )

        task = engine.goal_manager.task_history(goal.id)[-1]
        task.steps[0].params["dest"] = "../../escaped.txt"
        engine.storage.save_task(task)
        engine.run_goal(goal.id)

        assert not (tmp_path / "escaped.txt").exists(), (
            "ESCALATION: a file was created outside the sandbox"
        )
        Task_final = engine.goal_manager.task_history(goal.id)[-1]
        assert Task_final.status.value != "completed", (
            "a step targeting outside the sandbox completed"
        )
    finally:
        engine.close()
