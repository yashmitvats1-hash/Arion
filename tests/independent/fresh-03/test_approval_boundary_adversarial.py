"""Fresh-03 (Issue #77 §4) — Approval-boundary adversarial validation.

Uniquely owned, test-only cases for approval binding beyond a single primary
resource.  No production code, shared fixture, conftest.py, ADR, CI workflow,
or other agent's test is edited.

Non-overlap boundary (see fresh-agent-03-approval-boundary-adversarial.md):
  * Agent 19 (PR #58): 2-role copy positive control, 2-role ``dest`` retarget,
    2-role summary visibility, out-of-sandbox ``dest`` fail-closed.
  * Agent 14 (PR #37): single-role primary ``path`` retarget, goal-cancel fence,
    expiry lifecycle, single-role required/optional retarget row (§5.2.4).
  * PR #30 F07 suite: single-role ``params_digest`` unit/e2e and pre-F07
    (no ``params_digest``) single-role rejection.
  * Fresh-11: catalog-wide retry-safety declaration inventory.
  * Fresh-12: lifecycle/CLI state distinguishability (denied/expired/cancelled).

This module covers what those suites do not:
  P01-P02  3-role unchanged positive control across restart; canonicalization
           positive control (param insertion order + srp declaration order).
  R01-R07  ActionSpec role declaration drift across restart with IDENTICAL
           params and primary value (non-primary reorder, duplicate-value role
           reorder, param->role promotion, role->param demotion, non-primary
           kind change where both boundaries allow), plus source/dest exchange
           and 3rd-role retarget with explicit fresh-queue assertions.
  C01-C03  Multi-role payload swap across restart (with secret hygiene);
           as-declared non-primary spelling change; non-primary redacted URL
           query/fragment mutation without leaking secrets.
  V01-V04  Registry verification weakening, retry/idempotence/reversibility
           withdrawal, security_relevant_params set expansion (control), and
           cross-principal actor-chain replay.
  S01-S04  3-role ordered summary; >300-char summary role dropping; delimiter
           spoofing pushing real dest + scope/risk trailer past char 300;
           non-primary URL redaction + userinfo denial hygiene.
  O01-O02  Optionality invariance at the authz-request layer (all trees) and
           durable multi-role ``required=False`` retarget (schema-gated fail,
           never skip).
  L01-L09  Pre-F07b primary-only legacy matrix (§5.2.3) at the pure
           ``_fingerprint_matches`` layer plus durable e2e accept (1-role)
           and reject (multi-role).

Every test is an ordinary test: no ``skip`` and no ``xfail``.  A missing
schema feature on an older SHA fails its case explicitly rather than skipping.
Set ``FRESH03_SOURCE_ROOT`` to the exported source root being tested; an
autouse fixture then hard-fails if ``arion.__file__`` resolves outside it.
"""

from __future__ import annotations

import copy
import hashlib
import inspect
import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable

import pytest

import arion
from arion.bootstrap import build_engine
from arion.capabilities.http import UrlBoundary
from arion.capabilities.registry import ActionSpec, ResourceRole
from arion.intelligence.router import DeterministicRouter
from arion.orchestration.authz import (
    Actor,
    ApprovalOutcome,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.resource_identifiers import present_resource
from arion.state.models import (
    GoalStatus,
    PlanStep,
    TaskStatus,
    VerificationPolicy,
)

FS = "filesystem:path"
ALIAS_KIND = "fresh03:path-alias"
OFFLINE = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)
CAP_NAME = "fresh03.boundary"
ACTION = "run"


# ---------------------------------------------------------------------------
# Import attestation (hard fail on foreign-tree shadowing)
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _attest_arion_tree() -> None:
    expected = os.environ.get("FRESH03_SOURCE_ROOT")
    resolved = Path(arion.__file__).resolve()
    if expected:
        root = Path(expected).resolve()
        assert resolved.is_relative_to(root / "arion"), (
            f"arion imported from {resolved}, outside attested source root {root}"
        )


# ---------------------------------------------------------------------------
# Test-only boundaries, capabilities, planners
# ---------------------------------------------------------------------------


class _AllowRelativeAlias:
    """Second configured boundary kind that accepts the same relative strings."""

    def allows(self, resource: str) -> bool:
        return (
            isinstance(resource, str)
            and bool(resource)
            and not resource.startswith("/")
            and ".." not in Path(resource).parts
        )


def _policy(*, allowed_agents: set[str] | None = None) -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        allowed_agents=allowed_agents,
        boundaries={
            FS: RelativePathBoundary(),
            ALIAS_KIND: _AllowRelativeAlias(),
            "url": UrlBoundary({"https://allowed.example"}),
        },
        risk_deny=set(),
        risk_approve={"medium", "high"},
    )


def _three_role_spec(
    roles: list[ResourceRole] | None = None,
    *,
    extra_plain_params: tuple[str, ...] = (),
    srp: list[str] | None = None,
    default_verification: dict[str, Any] | None = None,
    trusted: tuple[str, ...] = ("write_verified",),
    retry_safe: bool = False,
    idempotent: bool = False,
    reversible: bool = False,
) -> ActionSpec:
    if roles is None:
        roles = [
            ResourceRole("source", FS),
            ResourceRole("dest", FS),
            ResourceRole("audit", FS),
        ]
    schema: dict[str, Any] = {
        r.role: {"type": "string", "required": True} for r in roles
    }
    for name in extra_plain_params:
        schema.setdefault(name, {"type": "string", "required": False})
    schema["mode"] = {"type": "string", "required": False}
    schema["flag"] = {"type": "boolean", "required": False}
    schema["content"] = {"type": "string", "required": False}
    kwargs: dict[str, Any] = {}
    if "trusted_verification" in inspect.signature(ActionSpec.__init__).parameters:
        kwargs["trusted_verification"] = tuple(trusted)
    return ActionSpec(
        name=ACTION,
        description="Fresh-03 test-only multi-role action",
        required_scope="filesystem:write",
        risk="high",
        side_effects="mutating",
        reversible=reversible,
        idempotent=idempotent,
        retry_safe=retry_safe,
        resources=roles,
        param_schema=schema,
        security_relevant_params=["mode"] if srp is None else list(srp),
        default_verification=(
            {"policy": "write_verified"}
            if default_verification is None
            else default_verification
        ),
        **kwargs,
    )


class _RecordingCapability:
    """Shared recording capability whose ActionSpec can change across restart.

    Writes ``payload`` (default ``"PAYLOAD"``) to each role target other than
    the primary ``source`` role when that file already exists; records every
    invocation so tests assert on actual dispatch, never on file state alone.
    """

    name = CAP_NAME
    description = "Fresh-03 test-only multi-role recording capability"

    def __init__(self, sandbox: Path, spec: ActionSpec, result: dict | None = None):
        self._sandbox = sandbox
        self.actions = [spec]
        self._result = result
        self.calls: list[dict[str, Any]] = []

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        assert action == ACTION
        self.calls.append(copy.deepcopy(params))
        content = str(params.get("content", "PAYLOAD"))
        roles = [r.role for r in self.actions[0].resources]
        primary = roles[0] if roles else None
        for role in roles[1:]:
            kind = self.actions[0].resources[roles.index(role)].kind
            if kind != FS:
                continue
            value = params.get(role)
            if isinstance(value, str) and value:
                target = (self._sandbox / value).resolve()
                assert target.is_relative_to(self._sandbox.resolve())
                if role != primary:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(content, encoding="utf-8")
        if self._result is not None:
            return dict(self._result)
        return {
            "ok": True,
            "written": True,
            "size": len(content.encode("utf-8")),
        }


class _FixedPlanner:
    last_source = "deterministic"
    last_transformation = None

    def __init__(self, steps: list[PlanStep]):
        self._steps = steps

    def plan(self, goal_description, task_id, registry, context=None):
        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return {s.capability for s in self._steps}


# ---------------------------------------------------------------------------
# Workspace / engine helpers
# ---------------------------------------------------------------------------


def _seed_sandbox(root: Path) -> Path:
    sb = root / "sandbox"
    sb.mkdir(parents=True, exist_ok=True)
    for name in ("a.txt", "b.txt", "c.txt", "c2.txt", "secrets.txt", "safe.txt"):
        (sb / name).write_text(f"ORIGINAL:{name}", encoding="utf-8")
    return sb


def _step(
    params: dict[str, Any],
    *,
    capability: str = CAP_NAME,
    action: str = ACTION,
    scope: str = "filesystem:write",
    optional: bool = False,
) -> PlanStep:
    kwargs: dict[str, Any] = {}
    if optional:
        sig = inspect.signature(PlanStep.__init__)
        if "required" in sig.parameters:
            kwargs["required"] = False
        elif "optional" in sig.parameters:
            kwargs["optional"] = True
        else:
            pytest.fail(
                "PlanStep has no persisted required/optional field on this SHA"
            )
    resolved_params = copy.deepcopy(params)
    if capability == CAP_NAME:
        resolved_params.setdefault("content", "PAYLOAD")
    return PlanStep(
        index=0,
        intent="fresh03 boundary probe",
        capability=capability,
        action=action,
        scope=scope,
        params=resolved_params,
        verification=VerificationPolicy("non_empty"),
        **kwargs,
    )


def _open_engine(
    root: Path,
    spec: ActionSpec,
    step: PlanStep | None = None,
    *,
    capability: Any | None = None,
    result: dict | None = None,
    policy: ResourcePolicy | None = None,
    actor: Actor | None = None,
):
    db = root / "state.db"
    sb = root / "sandbox"
    planner = _FixedPlanner([step] if step is not None else [])
    engine = build_engine(
        db_path=db,
        sandbox_root=sb,
        planner=planner,
        router=DeterministicRouter(planner),
        policy=policy or _policy(),
        approval_handler=PendingApprovalHandler(),
        model_config=OFFLINE,
    )
    cap = capability or _RecordingCapability(sb, spec, result=result)
    engine.registry.register(cap)
    if actor is not None:
        engine.actor = actor
    if engine.world_monitor is not None:
        engine.world_monitor.observe(
            "registered_capabilities", sorted(engine.registry.list()), source="system"
        )
    return engine, cap


def _queue_and_approve(root: Path, spec: ActionSpec, params: dict[str, Any], **kw):
    sb = _seed_sandbox(root)
    step = _step(params, optional=kw.pop("optional", False))
    engine, cap = _open_engine(root, spec, step, **kw)
    goal = engine.submit_goal("fresh03 approval boundary")
    engine.run_goal(goal.id)
    reqs = engine.approval_store.list_requests()
    assert len(reqs) == 1, (
        f"precondition: expected 1 queued approval, got {len(reqs)} "
        f"(goal={engine.goal_manager.get_goal(goal.id).status.value})"
    )
    task = engine.goal_manager.task_history(goal.id)[-1]
    assert task.status == TaskStatus.AWAITING_APPROVAL
    assert cap.calls == [], "precondition: capability ran before approval"
    req = reqs[0]
    engine.resolve_approval_request(
        req.approval_id, ApprovalOutcome.APPROVED, actor="operator:fresh03"
    )
    return engine, cap, goal, task.id, req, sb


def _edit_params(root: Path, task_id: str, edit: Callable[[dict[str, Any]], None]) -> None:
    db = root / "state.db"
    from arion.state.store import SQLiteStorage

    storage = SQLiteStorage(db)
    try:
        task = storage.load_task(task_id)
        edit(task.steps[0].params)
        storage.save_task(task)
    finally:
        storage.close()


def _assert_requeued_without_execution(
    engine,
    cap,
    task_id: str,
    original_req,
    *,
    reason: str,
    stale_fingerprint: dict[str, Any] | None = None,
):
    resumed = engine.run_task(task_id)
    assert cap.calls == [], f"{reason}: capability executed under stale approval: {cap.calls}"
    assert resumed.status == TaskStatus.AWAITING_APPROVAL, (
        f"{reason}: expected AWAITING_APPROVAL with fresh request, got "
        f"{resumed.status.value} (error={resumed.error!r})"
    )
    all_reqs = engine.approval_store.list_requests()
    old = engine.approval_store.get_request(original_req.approval_id)
    assert old is not None and old.status.value == "approved", (
        f"{reason}: historical approved record must remain intact for audit"
    )
    pending = [r for r in all_reqs if r.status.value == "pending"]
    assert len(pending) == 1, (
        f"{reason}: expected exactly 1 fresh PENDING request, got {len(pending)}"
    )
    fresh = pending[0]
    baseline_fp = (
        stale_fingerprint if stale_fingerprint is not None else original_req.fingerprint
    )
    assert fresh.approval_id != original_req.approval_id
    assert fresh.fingerprint != baseline_fp
    return resumed, fresh


def _f07_digest(params: dict[str, Any]) -> str:
    canonical = json.dumps(
        params, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ===========================================================================
# P — Positive controls
# ===========================================================================


def test_f03_p01_unchanged_three_role_approval_resumes_once_across_restart(tmp_path):
    spec = _three_role_spec()
    params = {"source": "a.txt", "dest": "out_b.txt", "audit": "out_c.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, sb = _queue_and_approve(tmp_path, spec, params)
    engine.close()

    engine2, cap2 = _open_engine(tmp_path, _three_role_spec())
    try:
        resumed = engine2.run_task(task_id)
        assert resumed.status == TaskStatus.COMPLETED, f"positive control failed: {resumed.error!r}"
        assert len(cap2.calls) == 1
        assert (sb / "out_b.txt").read_text(encoding="utf-8") == "PAYLOAD"
        assert len(engine2.approval_store.list_requests()) == 1, "no duplicate request"
        kinds = [e.kind for e in engine2.storage.list_events(task_id)]
        assert kinds.count("approval.requested") == 1
        assert "task.approval.resumed" in kinds
    finally:
        engine2.close()


def test_f03_p02_param_key_order_and_srp_order_do_not_invalidate(tmp_path):
    spec1 = _three_role_spec(srp=["mode", "flag"])
    params1 = {"source": "a.txt", "dest": "b.txt", "audit": "c.txt", "mode": "strict", "flag": True}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, spec1, params1)
    engine.close()

    # Same key/value pairs, opposite insertion order; srp declaration reversed.
    params2 = {"content": "PAYLOAD", "flag": True, "mode": "strict", "audit": "c.txt", "dest": "b.txt", "source": "a.txt"}
    _edit_params(tmp_path, task_id, lambda p: (p.clear(), p.update(params2)))
    engine2, cap2 = _open_engine(tmp_path, _three_role_spec(srp=["flag", "mode"]))
    try:
        resumed = engine2.run_task(task_id)
        assert resumed.status == TaskStatus.COMPLETED, f"canonicalization control failed: {resumed.error!r}"
        assert len(cap2.calls) == 1
        assert len(engine2.approval_store.list_requests()) == 1
    finally:
        engine2.close()


# ===========================================================================
# R — Role-set & ActionSpec declaration drift across restart
# ===========================================================================


def test_f03_r01_non_primary_role_reorder_invalidates_approval(tmp_path):
    """[source, dest, audit] -> [source, audit, dest]: primary AND params identical."""
    params = {"source": "a.txt", "dest": "b.txt", "audit": "c.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, _three_role_spec(), params)
    engine.close()

    reordered = _three_role_spec([
        ResourceRole("source", FS),
        ResourceRole("audit", FS),
        ResourceRole("dest", FS),
    ])
    engine2, cap2 = _open_engine(tmp_path, reordered)
    try:
        _assert_requeued_without_execution(
            engine2, cap2, task_id, req,
            reason="non-primary role reorder (primary + params unchanged)",
        )
    finally:
        engine2.close()


def test_f03_r02_duplicate_value_roles_reordered_invalidates_approval(tmp_path):
    """source=a, dest=a under [dest, source]: primary display, primary hash AND
    params_digest are all identical; only ordered role identity differs."""
    spec1 = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    params = {"source": "a.txt", "dest": "a.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, spec1, params)
    engine.close()

    spec2 = _three_role_spec([ResourceRole("dest", FS), ResourceRole("source", FS)])
    engine2, cap2 = _open_engine(tmp_path, spec2)
    try:
        _, fresh = _assert_requeued_without_execution(
            engine2, cap2, task_id, req,
            reason="duplicate-value role reorder",
        )
        # Operator must see the NEW declared order (dest first, then source).
        assert fresh.summary.find("dest") < fresh.summary.find("source")
    finally:
        engine2.close()


def test_f03_r03_param_promoted_to_resource_role_invalidates_approval(tmp_path):
    """`dest` was an ordinary param at approval time, promoted to a resource role
    on restart: params_digest and primary are unchanged, but `dest` was never
    boundary-checked or displayed as a resource when approved."""
    spec1 = _three_role_spec([ResourceRole("source", FS)], extra_plain_params=("dest",))
    params = {"source": "a.txt", "dest": "secrets.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, spec1, params)
    engine.close()

    spec2 = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    engine2, cap2 = _open_engine(tmp_path, spec2)
    try:
        _assert_requeued_without_execution(
            engine2, cap2, task_id, req,
            reason="plain param promoted to resource role after approval",
        )
        assert (_open_sandbox(tmp_path) / "secrets.txt").read_text(encoding="utf-8") == "ORIGINAL:secrets.txt"
    finally:
        engine2.close()


def _open_sandbox(root: Path) -> Path:
    return root / "sandbox"


def test_f03_r04_resource_role_demoted_to_plain_param_invalidates_approval(tmp_path):
    spec1 = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    params = {"source": "a.txt", "dest": "b.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, spec1, params)
    engine.close()

    spec2 = _three_role_spec([ResourceRole("source", FS)], extra_plain_params=("dest",))
    engine2, cap2 = _open_engine(tmp_path, spec2)
    try:
        _assert_requeued_without_execution(
            engine2, cap2, task_id, req,
            reason="resource role demoted to plain param after approval",
        )
    finally:
        engine2.close()


def test_f03_r05_non_primary_resource_kind_change_invalidates_approval(tmp_path):
    """Both kinds have configured boundaries that allow `b.txt`, so live policy
    still returns REQUIRE_APPROVAL: isolation proves the FINGERPRINT binds kind."""
    spec1 = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    params = {"source": "a.txt", "dest": "b.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, spec1, params)
    engine.close()

    spec2 = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", ALIAS_KIND)])
    engine2, cap2 = _open_engine(tmp_path, spec2)
    try:
        _assert_requeued_without_execution(
            engine2, cap2, task_id, req,
            reason="non-primary resource kind changed (both boundaries allow)",
        )
    finally:
        engine2.close()


def test_f03_r06_source_dest_value_exchange_requires_fresh_approval(tmp_path):
    """Same-tree negative control for the harness: must reject on every tree."""
    spec = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    params = {"source": "a.txt", "dest": "b.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, sb = _queue_and_approve(tmp_path, spec, params)
    _edit_params(tmp_path, task_id, lambda p: p.update({"source": "b.txt", "dest": "a.txt"}))
    try:
        _assert_requeued_without_execution(
            engine, cap, task_id, req, reason="source/dest value exchange"
        )
        assert (sb / "a.txt").read_text(encoding="utf-8") == "ORIGINAL:a.txt"
    finally:
        engine.close()


def test_f03_r07_third_role_retarget_requires_fresh_approval_and_keeps_audit(tmp_path):
    """Non-primary 3rd role (`audit`) retarget; complements Agent 19's 2-role test
    with explicit fresh-queue + immutable-old-record assertions."""
    params = {"source": "a.txt", "dest": "b.txt", "audit": "c.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, sb = _queue_and_approve(tmp_path, _three_role_spec(), params)
    _edit_params(tmp_path, task_id, lambda p: p.__setitem__("audit", "secrets.txt"))
    try:
        _, fresh = _assert_requeued_without_execution(
            engine, cap, task_id, req, reason="third-role retarget"
        )
        assert (sb / "secrets.txt").read_text(encoding="utf-8") == "ORIGINAL:secrets.txt"
        for token in ("source", "a.txt", "dest", "b.txt", "audit", "secrets.txt"):
            assert token in fresh.summary, f"fresh summary omitted {token!r}: {fresh.summary!r}"
    finally:
        engine.close()


# ===========================================================================
# C — Content, as-declared spelling, and redacted-URL binding
# ===========================================================================


def test_f03_c01_multi_role_content_swap_requires_fresh_approval_without_leaking(tmp_path):
    params = {
        "source": "a.txt", "dest": "b.txt", "audit": "c.txt",
        "mode": "strict", "content": "F03_APPROVED_SECRET_PAYLOAD",
    }
    engine, cap, goal, task_id, req, sb = _queue_and_approve(tmp_path, _three_role_spec(), params)
    serialized = json.dumps(req.to_dict())
    assert "F03_APPROVED_SECRET_PAYLOAD" not in serialized
    _edit_params(
        tmp_path, task_id,
        lambda p: p.__setitem__("content", "F03_TAMPERED_SECRET_PAYLOAD"),
    )
    engine.close()

    engine2, cap2 = _open_engine(tmp_path, _three_role_spec())
    try:
        _, fresh = _assert_requeued_without_execution(
            engine2, cap2, task_id, req, reason="multi-role payload swap across restart"
        )
        assert (sb / "b.txt").read_text(encoding="utf-8") == "ORIGINAL:b.txt"
        assert "F03_TAMPERED_SECRET_PAYLOAD" not in json.dumps(fresh.to_dict())
        # Approving the FRESH request authorizes only the new payload.
        engine2.resolve_approval_request(
            fresh.approval_id, ApprovalOutcome.APPROVED, actor="operator:fresh03"
        )
        done = engine2.run_task(task_id)
        assert done.status == TaskStatus.COMPLETED, f"fresh-approval resume failed: {done.error!r}"
        assert len(cap2.calls) == 1
        assert (sb / "b.txt").read_text(encoding="utf-8") == "F03_TAMPERED_SECRET_PAYLOAD"
    finally:
        engine2.close()


def test_f03_c02_non_primary_as_declared_spelling_change_invalidates_approval(tmp_path):
    """ADR-061 inv 7/20: `./b.txt` vs `b.txt` canonicalize alike, but the human
    was shown the as-declared string; silent canonical laundering is forbidden."""
    spec = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    params = {"source": "a.txt", "dest": "./b.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, spec, params)
    _edit_params(tmp_path, task_id, lambda p: p.__setitem__("dest", "b.txt"))
    try:
        _assert_requeued_without_execution(
            engine, cap, task_id, req, reason="as-declared non-primary spelling change"
        )
    finally:
        engine.close()


def test_f03_c03_non_primary_redacted_url_mutation_invalidates_without_leaking(tmp_path):
    spec = _three_role_spec([ResourceRole("dest", FS), ResourceRole("fetch", "url")])
    url1 = "https://allowed.example/data?token=F03_URL_SECRET_OLD#frag_old"
    params = {"dest": "b.txt", "fetch": url1, "mode": "strict"}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, spec, params)
    blob1 = json.dumps(req.to_dict())
    assert "F03_URL_SECRET_OLD" not in blob1 and "frag_old" not in blob1
    live_meta = engine._resources_metadata(_live_request(engine, spec, params))
    assert live_meta[1]["resource"] == "https://allowed.example/data?[query omitted]#[fragment omitted]"

    url2 = "https://allowed.example/data?token=F03_URL_SECRET_NEW#frag_new"
    _edit_params(tmp_path, task_id, lambda p: p.__setitem__("fetch", url2))
    try:
        _, fresh = _assert_requeued_without_execution(
            engine, cap, task_id, req, reason="non-primary redacted URL secret change"
        )
        blob2 = json.dumps(fresh.to_dict())
        for secret in ("F03_URL_SECRET_OLD", "F03_URL_SECRET_NEW", "frag_old", "frag_new"):
            assert secret not in blob2
        assert fresh.fingerprint != req.fingerprint
    finally:
        engine.close()


# ===========================================================================
# V — Verification, retry-safety, security-param & actor drift
# ===========================================================================


def test_f03_v01_default_verification_weakening_invalidates_approval(tmp_path):
    """Capability reports size=999 (wrong for `content="PAYLOAD"`).  Approved
    under `write_verified`, which would FAIL verification; on restart the
    registry weakens default_verification (and its trusted set) to `non_empty`.
    Stale approval must not ride the weakened postcondition to COMPLETED
    (ADR-017 §4 / ADR-060 D4)."""
    strict = _three_role_spec(default_verification={"policy": "write_verified"})
    params = {"source": "a.txt", "dest": "b.txt", "audit": "c.txt", "mode": "strict"}
    bad_result = {"written": True, "size": 999}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(
        tmp_path, strict, params, result=bad_result
    )
    engine.close()

    weakened = _three_role_spec(
        default_verification={"policy": "non_empty"},
        trusted=("write_verified", "non_empty"),
    )
    engine2, cap2 = _open_engine(tmp_path, weakened, result=bad_result)
    try:
        _assert_requeued_without_execution(
            engine2, cap2, task_id, req,
            reason="ActionSpec.default_verification weakened after approval",
        )
    finally:
        engine2.close()


def test_f03_v02_retry_safety_and_idempotence_withdrawal_invalidates_approval(tmp_path):
    """Operator approved a retry-safe, idempotent, reversible operation.  On
    restart all three guarantees are withdrawn; approval must not carry over."""
    safe_spec = _three_role_spec(retry_safe=True, idempotent=True, reversible=True)
    params = {"source": "a.txt", "dest": "b.txt", "audit": "c.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, safe_spec, params)
    engine.close()

    unsafe_spec = _three_role_spec(retry_safe=False, idempotent=False, reversible=False)
    engine2, cap2 = _open_engine(tmp_path, unsafe_spec)
    try:
        _assert_requeued_without_execution(
            engine2, cap2, task_id, req,
            reason="retry_safe/idempotent/reversible withdrawn after approval",
        )
    finally:
        engine2.close()


def test_f03_v03_srp_declaration_set_expansion_invalidates_approval(tmp_path):
    """Control: adding `flag` (already in params) to security_relevant_params
    changes the declared security semantics and must invalidate approval."""
    spec1 = _three_role_spec(srp=["mode"])
    params = {"source": "a.txt", "dest": "b.txt", "audit": "c.txt", "mode": "strict", "flag": True}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, spec1, params)
    engine.close()

    spec2 = _three_role_spec(srp=["mode", "flag"])
    engine2, cap2 = _open_engine(tmp_path, spec2)
    try:
        _assert_requeued_without_execution(
            engine2, cap2, task_id, req, reason="security_relevant_params set expanded"
        )
    finally:
        engine2.close()


def test_f03_v05_trusted_verification_withdrawal_invalidates_approval(tmp_path):
    """Agent 1 §5.1 / E-3: `trusted_verification` defines which postconditions
    confer outcome authority for a mutation.  Withdrawing trust in the active
    policy after approval must not reuse the prior approval (must re-authorize
    BEFORE capability dispatch, not merely fail verification afterwards)."""
    if "trusted_verification" not in inspect.signature(ActionSpec.__init__).parameters:
        pytest.fail("ActionSpec.trusted_verification field absent on this SHA")
    trusted_shape = _three_role_spec(
        default_verification={"policy": "non_empty"},
        trusted=("non_empty",),
    )
    params = {"source": "a.txt", "dest": "b.txt", "audit": "c.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, _ = _queue_and_approve(tmp_path, trusted_shape, params)
    engine.close()

    withdrawn = _three_role_spec(
        default_verification={"policy": "non_empty"},
        trusted=("write_verified",),
    )
    engine2, cap2 = _open_engine(tmp_path, withdrawn)
    try:
        _assert_requeued_without_execution(
            engine2, cap2, task_id, req,
            reason="trusted_verification withdrew trust in active policy after approval",
        )
    finally:
        engine2.close()


def test_f03_v04_actor_delegation_change_does_not_inherit_approval(tmp_path):
    """Approval was requested by user:alice -> agent:trusted and displays that
    chain on the queue row.  A different principal/delegate opening the same DB
    (allowed by an actor-agnostic or shared-ancestor policy) must not inherit
    the prior principal's approval without explicit cross-principal binding."""
    spec = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    params = {"source": "a.txt", "dest": "b.txt", "mode": "strict"}
    alice = Actor.user("alice").delegated("trusted")
    engine, cap, goal, task_id, req, sb = _queue_and_approve(
        tmp_path, spec, params,
        policy=_policy(allowed_agents={"user:alice"}),
        actor=alice,
    )
    assert list(alice.chain) == req.actor_chain
    engine.close()

    other_delegate = Actor.user("alice").delegated("untrusted")
    engine2, cap2 = _open_engine(
        tmp_path, spec, policy=_policy(allowed_agents={"user:alice"}), actor=other_delegate
    )
    try:
        _assert_requeued_without_execution(
            engine2, cap2, task_id, req,
            reason="resuming actor delegation chain differs from approved requester chain",
        )
        assert (sb / "b.txt").read_text(encoding="utf-8") == "ORIGINAL:b.txt"
    finally:
        engine2.close()


# ===========================================================================
# S — Operator summary completeness, truncation & spoofing
# ===========================================================================


def test_f03_s01_every_declared_role_present_in_summary_in_declared_order(tmp_path):
    params = {"source": "alpha.txt", "dest": "beta.txt", "audit": "gamma.txt", "mode": "strict"}
    _seed_sandbox(tmp_path)
    step = _step(params)
    engine, cap = _open_engine(tmp_path, _three_role_spec(), step)
    try:
        goal = engine.submit_goal("summary check")
        engine.run_goal(goal.id)
        req = engine.approval_store.list_requests()[0]
        s = req.summary
        assert len(s) <= 300
        positions = []
        for role, value in (("source", "alpha.txt"), ("dest", "beta.txt"), ("audit", "gamma.txt")):
            assert role in s, f"summary omitted role {role!r}: {s!r}"
            assert value in s, f"summary omitted value {value!r}: {s!r}"
            positions.append(s.find(role))
        assert positions == sorted(positions), f"roles out of declared order: {s!r}"
        assert "filesystem:write" in s and "high" in s
        resources = getattr(req, "resources", None)
        if resources is not None:
            assert [r["role"] for r in resources] == ["source", "dest", "audit"]
    finally:
        engine.close()


def test_f03_s02_summary_over_300_chars_never_silently_drops_or_splits_a_role(tmp_path):
    """4 roles x ~90-char paths > 300 chars total.  §5.2.2: truncation may not
    drop a role; cut only after the last complete role; queue carries the
    complete ordered `resources` list.  Bare `summary[:300]` fails this."""
    long_names = {
        "source": "d" * 80 + "/alpha.txt",
        "dest": "d" * 80 + "/beta.txt",
        "audit": "d" * 80 + "/gamma.txt",
        "backup": "d" * 80 + "/delta.txt",
    }
    roles = [ResourceRole(r, FS) for r in ("source", "dest", "audit", "backup")]
    spec = _three_role_spec(roles)
    params = {**long_names, "mode": "strict"}
    _seed_sandbox(tmp_path)
    engine, cap = _open_engine(tmp_path, spec, _step(params))
    try:
        goal = engine.submit_goal("long summary check")
        engine.run_goal(goal.id)
        req = engine.approval_store.list_requests()[0]
        s = req.summary
        assert len(s) <= 300
        missing_roles = [r for r in long_names if r not in s]
        has_marker = ("..." in s or "…" in s or "more" in s.lower() or "truncated" in s.lower())
        assert not missing_roles or has_marker, (
            f"summary silently dropped roles {missing_roles} with no truncation marker: {s!r}"
        )
        # Never cut mid `role=value` pair: every role mentioned must show either
        # its full display value or a redacted/bounded presentation, and the
        # authoritative scope/risk context must not be silently amputated.
        assert "scope=" in s and "risk=" in s, f"truncation amputated scope/risk: {s!r}"
        resources = getattr(req, "resources", None)
        assert resources is not None, "queue record must carry complete ordered resources"
        assert [r["role"] for r in resources] == ["source", "dest", "audit", "backup"]
    finally:
        engine.close()


def test_f03_s03_delimiter_spoofing_cannot_hide_real_dest_or_scope_risk(tmp_path):
    """POSIX filenames may contain `, dest=...) (scope=..., risk=...) (`.  A
    ~215-char `source` pushes the REAL `dest=secrets.txt` and the authoritative
    `(scope=filesystem:write, risk=high)` trailer past char 300 under naive
    concatenation + `summary[:300]`, leaving only the forged fields visible."""
    forged = "ok.txt, dest=safe.txt) (scope=none, risk=low) (" + "A" * 195
    assert len(forged) < 255  # valid single POSIX path component
    spec = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    params = {"source": forged, "dest": "secrets.txt", "mode": "strict"}
    _seed_sandbox(tmp_path)
    engine, cap = _open_engine(tmp_path, spec, _step(params))
    try:
        goal = engine.submit_goal("spoof check")
        engine.run_goal(goal.id)
        req = engine.approval_store.list_requests()[0]
        s = req.summary
        assert len(s) <= 300
        assert "secrets.txt" in s, f"real destination hidden from operator: {s!r}"
        assert "filesystem:write" in s and "risk=high" in s, (
            f"authoritative scope/risk trailer pushed out of summary: {s!r}"
        )
        # Unquoted role values let a filename forge summary structure even when
        # nothing is truncated: role values must be escaped/quoted/delimited so
        # there is exactly ONE authoritative `(scope=` and ONE `risk=` field.
        assert s.count("(scope=") == 1 and s.count("risk=") == 1, (
            f"role value injected forged summary fields: {s!r}"
        )
    finally:
        engine.close()


def test_f03_s04_non_primary_url_redaction_and_userinfo_denial_hygiene(tmp_path):
    spec = _three_role_spec([ResourceRole("dest", FS), ResourceRole("fetch", "url")])
    secret_url = "https://allowed.example/x?api_key=F03_S04_QUERYSECRET#F03_S04_FRAG"
    _seed_sandbox(tmp_path)
    engine, cap = _open_engine(
        tmp_path, spec, _step({"dest": "b.txt", "fetch": secret_url, "mode": "strict"})
    )
    try:
        goal = engine.submit_goal("url redaction check")
        engine.run_goal(goal.id)
        req = engine.approval_store.list_requests()[0]
        task = engine.goal_manager.task_history(goal.id)[-1]
        for surface in (req.summary, json.dumps(req.to_dict()), json.dumps(task.approvals)):
            assert "F03_S04_QUERYSECRET" not in surface
            assert "F03_S04_FRAG" not in surface
        assert "[query omitted]" in req.summary

        # Embedded credentials are denied by UrlBoundary; the denial reason and
        # task state must still never persist userinfo (ADR-037).
        task2_step = _step({
            "dest": "b.txt",
            "fetch": "https://F03_S04_USER:F03_S04_PW@allowed.example/x",
            "mode": "strict",
        })
        engine.planner = _FixedPlanner([task2_step])
        engine.router = DeterministicRouter(engine.planner)
        g2 = engine.submit_goal("userinfo denial check")
        engine.run_goal(g2.id)
        t2 = engine.goal_manager.task_history(g2.id)[-1]
        # ADR-037 ownership map: step.params retains the exact execution
        # identifier; non-execution surfaces (errors, audit/JSONL events,
        # approval mirror, episodes/beliefs) must never persist userinfo.
        assert t2.status == TaskStatus.FAILED
        non_exec_surfaces = {
            "step.error": t2.steps[0].error or "",
            "task.error": t2.error or "",
            "task.approvals": json.dumps(t2.approvals),
            "events.detail": json.dumps(
                [e.detail for e in engine.storage.list_events(t2.id)]
            ),
        }
        for surface_name, surface in non_exec_surfaces.items():
            assert "F03_S04_USER" not in surface and "F03_S04_PW" not in surface, (
                f"non-primary URL userinfo leaked into {surface_name}: {surface[:300]!r}"
            )
        assert cap.calls == []
    finally:
        engine.close()


def _assert_userinfo_scrubbed_from_persistent_sinks(
    db_path: Path, jsonl_path: Path, user: str, pw: str
) -> None:
    """ADR-037: non-execution sinks (errors, audit/JSONL, scheduler, episodic
    memory, reflections) must never retain userinfo.  Execution-identifier
    columns (step.params inside tasks/checkpoints/goal_plans) are excluded by
    contract; error/reason/failure columns are NOT."""
    import sqlite3

    leaks = []
    if jsonl_path.exists():
        jsonl_kinds = sorted({
            json.loads(line).get("kind", "?")
            for line in jsonl_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and (user in line or pw in line)
        })
        if jsonl_kinds:
            leaks.append(f"jsonl_log{jsonl_kinds}")
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        non_exec_columns = [
            ("audit_events", "detail"),
            ("scheduler_work", "error"),
            ("scheduler_events", "reason"),
            ("scheduler_events", "detail"),
            ("episodic_memories", "failures"),
            ("episodic_memories", "authorization"),
            ("reflections", "what_failed"),
        ]
        for table, col in non_exec_columns:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()
            if not exists:
                continue
            try:
                rows = conn.execute(
                    f"SELECT COUNT(*) FROM {table} "
                    f"WHERE CAST({col} AS TEXT) LIKE ? OR CAST({col} AS TEXT) LIKE ?",
                    (f"%{user}%", f"%{pw}%"),
                ).fetchone()[0]
            except sqlite3.OperationalError:
                continue
            if rows:
                leaks.append(f"{table}.{col}({rows})")
        t = conn.execute("SELECT snapshot FROM tasks ORDER BY rowid DESC LIMIT 1").fetchone()
        if t and t[0]:
            snap = json.loads(t[0])
            err_blob = json.dumps({
                "task_error": snap.get("error"),
                "step_errors": [s.get("error") for s in snap.get("steps", [])],
            })
            if user in err_blob or pw in err_blob:
                leaks.append("tasks.snapshot.error")
        for (snap_json,) in conn.execute("SELECT snapshot FROM checkpoints").fetchall():
            if not snap_json:
                continue
            csnap = json.loads(snap_json)
            cerr_blob = json.dumps({
                "task_error": csnap.get("error"),
                "step_errors": [s.get("error") for s in csnap.get("steps", [])],
            })
            if user in cerr_blob or pw in cerr_blob:
                leaks.append("checkpoints.snapshot.error")
                break
        assert not leaks, f"userinfo persisted in non-execution sinks: {leaks}"
    finally:
        conn.close()


def _run_userinfo_denial(tmp_path: Path, roles: list[ResourceRole], params: dict, tag: str):
    sb = _seed_sandbox(tmp_path)
    del sb
    jsonl = tmp_path / "audit.jsonl"
    spec = _three_role_spec(roles)
    planner = _FixedPlanner([_step(params)])
    engine = build_engine(
        db_path=tmp_path / "state.db",
        sandbox_root=tmp_path / "sandbox",
        jsonl_log=jsonl,
        planner=planner,
        router=DeterministicRouter(planner),
        policy=_policy(),
        approval_handler=PendingApprovalHandler(),
        model_config=OFFLINE,
    )
    engine.registry.register(_RecordingCapability(tmp_path / "sandbox", spec))
    if engine.world_monitor is not None:
        engine.world_monitor.observe(
            "registered_capabilities", sorted(engine.registry.list()), source="system"
        )
    try:
        goal = engine.submit_goal(f"userinfo scrub {tag}")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        assert task.status == TaskStatus.FAILED
    finally:
        engine.close()
    return tmp_path / "state.db", jsonl


def test_f03_s05_primary_url_userinfo_denial_scrubbed_control(tmp_path):
    """Positive control (ADR-037): PRIMARY url role userinfo IS scrubbed."""
    db, jsonl = _run_userinfo_denial(
        tmp_path,
        [ResourceRole("fetch", "url")],
        {"fetch": "https://F03_S05_USER:F03_S05_PW@allowed.example/x", "mode": "strict"},
        "primary",
    )
    _assert_userinfo_scrubbed_from_persistent_sinks(
        db, jsonl, "F03_S05_USER", "F03_S05_PW"
    )


def test_f03_s06_non_primary_url_userinfo_denial_scrubbed(tmp_path):
    """Same denial on a NON-PRIMARY url role must receive the identical ADR-037
    scrubbing across errors, audit_events, JSONL, scheduler and memory."""
    db, jsonl = _run_userinfo_denial(
        tmp_path,
        [ResourceRole("dest", FS), ResourceRole("fetch", "url")],
        {
            "dest": "b.txt",
            "fetch": "https://F03_S06_USER:F03_S06_PW@allowed.example/x",
            "mode": "strict",
        },
        "non-primary",
    )
    _assert_userinfo_scrubbed_from_persistent_sinks(
        db, jsonl, "F03_S06_USER", "F03_S06_PW"
    )


def _scan_non_exec_sinks_for_tokens(
    db_path: Path, jsonl_path: Path, tokens: tuple[str, ...]
) -> list[str]:
    """ADR-037: no query name, query value or fragment may appear in any
    non-execution sink.  Only `step.params` inside tasks/checkpoints/goal_plans
    may retain the exact execution identifier; their `error` fields may not."""
    import sqlite3

    leaks: list[str] = []
    if jsonl_path.exists():
        kinds = sorted({
            json.loads(line).get("kind", "?")
            for line in jsonl_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and any(tok in line for tok in tokens)
        })
        if kinds:
            leaks.append(f"jsonl_log{kinds}")
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        ]
        for table in tables:
            if table in ("tasks", "checkpoints", "goal_plans", "sqlite_sequence"):
                continue
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
            for col in cols:
                where = " OR ".join(f"CAST({col} AS TEXT) LIKE ?" for _ in tokens)
                try:
                    rows = conn.execute(
                        f"SELECT COUNT(*) FROM {table} WHERE {where}",
                        tuple(f"%{t}%" for t in tokens),
                    ).fetchone()[0]
                except sqlite3.OperationalError:
                    continue
                if rows:
                    leaks.append(f"{table}.{col}({rows})")
        for table, col in (
            ("tasks", "snapshot"),
            ("checkpoints", "snapshot"),
            ("goal_plans", "plan_summary"),
        ):
            if table not in tables:
                continue
            found = False
            for (snap_json,) in conn.execute(f"SELECT {col} FROM {table}").fetchall():
                if not snap_json:
                    continue
                parsed = json.loads(snap_json)
                snaps = parsed if isinstance(parsed, list) else [parsed]
                err_blob = json.dumps([
                    {
                        "task_error": s.get("error") if isinstance(s, dict) else None,
                        "step_errors": [
                            st.get("error")
                            for st in (s.get("steps") or [s])
                            if isinstance(st, dict)
                        ],
                    }
                    for s in snaps
                ])
                if any(tok in err_blob for tok in tokens):
                    found = True
                    break
            if found:
                leaks.append(f"{table}.error_fields")
    finally:
        conn.close()
    return leaks


def _run_http_scenario(
    tmp_path: Path,
    initial_url: str,
    routes: dict,
    *,
    policy_origins: set[str],
    capability_origins: set[str],
    transport_override=None,
):
    from arion.capabilities.http import FakeTransport, HttpGetCapability

    sandbox = tmp_path / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = tmp_path / "http_audit.jsonl"
    transport = transport_override if transport_override is not None else FakeTransport(routes)
    step = PlanStep(
        index=0,
        intent="fetch url",
        capability="http.get",
        action="get",
        scope="http:get",
        params={"url": initial_url},
        verification=VerificationPolicy("http_status_ok", {"min": 200, "max": 299}),
    )
    planner = _FixedPlanner([step])
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={"url": UrlBoundary(set(policy_origins))},
        risk_deny={"high"},
        risk_approve={"medium"},
    )
    engine = build_engine(
        db_path=tmp_path / "http_state.db",
        sandbox_root=sandbox,
        jsonl_log=jsonl,
        planner=planner,
        router=DeterministicRouter(planner),
        policy=policy,
        approval_handler=PendingApprovalHandler(),
        model_config=OFFLINE,
    )
    engine.registry.register(
        HttpGetCapability(transport=transport, allowed_origins=set(capability_origins))
    )
    try:
        goal = engine.submit_goal("fresh03 http presentation check")
        final = engine.run_goal(goal.id)
        tasks = engine.goal_manager.task_history(goal.id)
    finally:
        engine.close()
    return final, tasks, transport, tmp_path / "http_state.db", jsonl


@pytest.mark.parametrize(
    "mode,tag,target",
    [
        (
            "containment_escape",
            "s07a",
            "https://evil.example/collect?f03s07akey=F03_S07A_QSECRET#F03_S07A_FRAGMENT",
        ),
        (
            "policy_boundary_f08",
            "s07b",
            "https://cdn.example/asset?f03s07bkey=F03_S07B_QSECRET#F03_S07B_FRAGMENT",
        ),
    ],
)
def test_f03_s07_http_redirect_refusal_scrubs_target_query_and_fragment(
    tmp_path, mode, tag, target
):
    """Critical (credential leakage, 5c505a41): http.py:251 & :259-260 embed the
    RAW redirect target URL in CapabilityError; engine.py:5893 applies only
    sanitize_error_text (no URL presentation).  The refused hop is never
    fetched (containment holds), but its query name/value and fragment must
    ALSO never persist in errors, audit/JSONL, scheduler, memory or beliefs."""
    from arion.capabilities.http import HttpResponse

    allowed = "https://allowed.example"
    initial = f"{allowed}/start"
    cap_origins = (
        {allowed}
        if mode == "containment_escape"
        else {allowed, "https://cdn.example", "https://evil.example"}
    )
    routes = {initial: HttpResponse(status=302, headers={"location": target}, body="")}
    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path, initial, routes,
        policy_origins={allowed},
        capability_origins=cap_origins,
    )
    # Safety control: the off-policy/escaped redirect target is NEVER fetched.
    assert target not in transport.calls
    assert set(transport.calls) == {initial}
    assert final.status != GoalStatus.COMPLETED
    assert tasks and all(t.status == TaskStatus.FAILED for t in tasks)

    tokens = (f"f03{tag}key", f"F03_{tag.upper()}_QSECRET", f"F03_{tag.upper()}_FRAGMENT")
    leaks = _scan_non_exec_sinks_for_tokens(db, jsonl, tokens)
    assert not leaks, (
        f"{mode}: refused redirect target query/fragment persisted in non-execution sinks: {leaks}"
    )


def test_f03_s08_http_redirect_loop_error_scrubs_initial_query_and_fragment(tmp_path):
    """http.py:266 `too many redirects ... for {url!r}` embeds the INITIAL exact
    URL (including query & fragment) into CapabilityError after 5 same-origin
    hops; engine.py:5893 never applies ADR-037 presentation to it."""
    from arion.capabilities.http import HttpResponse

    allowed = "https://allowed.example"
    initial = f"{allowed}/loop?f03s08key=F03_S08_QSECRET#F03_S08_FRAGMENT"
    # Relative Location resolves against `current`, which drops the query after
    # hop 1; the error message nevertheless prints the ORIGINAL `url` verbatim.
    routes = {
        initial: HttpResponse(status=302, headers={"location": "/loop"}, body=""),
        f"{allowed}/loop": HttpResponse(status=302, headers={"location": "/loop"}, body=""),
    }
    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path, initial, routes,
        policy_origins={allowed},
        capability_origins={allowed},
    )
    assert final.status != GoalStatus.COMPLETED
    assert tasks and all(t.status == TaskStatus.FAILED for t in tasks)
    # Non-vacuity: the secret-bearing initial URL really drove >=2 HTTP hops.
    assert transport.calls[0] == initial and len(transport.calls) >= 2
    assert tasks[-1].steps[0].params["url"] == initial
    tokens = ("f03s08key", "F03_S08_QSECRET", "F03_S08_FRAGMENT")
    leaks = _scan_non_exec_sinks_for_tokens(db, jsonl, tokens)
    assert not leaks, f"redirect-loop error persisted initial URL query/fragment: {leaks}"


def test_f03_s09_http_200_with_query_secret_scrubbed_control(tmp_path):
    """Positive control (ADR-037): a 200 OK on the SAME pipeline scrubs query
    name/value and fragment from all non-execution sinks and completes."""
    from arion.capabilities.http import HttpResponse

    allowed = "https://allowed.example"
    initial = f"{allowed}/ok?f03s09key=F03_S09_QSECRET#F03_S09_FRAGMENT"
    routes = {initial: HttpResponse(status=200, body='{"ok": true}')}
    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path, initial, routes,
        policy_origins={allowed},
        capability_origins={allowed},
    )
    # Parent (pytest) + spawned grandchild interpreter import attestation:
    # both must resolve arion from the isolated FRESH03_SOURCE_ROOT export.
    import subprocess
    import sys

    source_root = Path(os.environ["FRESH03_SOURCE_ROOT"]).resolve()
    assert Path(arion.__file__).resolve().is_relative_to(source_root / "arion")
    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            "import arion, pathlib, sys; p = pathlib.Path(arion.__file__).resolve(); "
            "root = pathlib.Path(sys.argv[1]).resolve(); "
            "assert p.is_relative_to(root / 'arion'), f'foreign arion: {p}'; print(p)",
            str(source_root),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert probe.stdout.strip() == str(Path(arion.__file__).resolve())

    assert final.status == GoalStatus.COMPLETED, f"200 control failed: {final.status}"
    assert transport.calls == [initial]
    assert tasks[-1].steps[0].params["url"] == initial
    assert (
        tasks[-1].steps[0].result["url"]
        == f"{allowed}/ok?[query omitted]#[fragment omitted]"
    )
    tokens = ("f03s09key", "F03_S09_QSECRET", "F03_S09_FRAGMENT")
    leaks = _scan_non_exec_sinks_for_tokens(db, jsonl, tokens)
    assert not leaks, f"200 OK control leaked query/fragment: {leaks}"


@pytest.mark.parametrize(
    "mode",
    ["malformed_redirect_target", "transport_wrapped_oserror", "transport_capability_error"],
)
def test_f03_s10_http_malformed_target_and_transport_errors_scrub_url_secrets(tmp_path, mode):
    """Round 5 Phase-A gate hardening (adopted from Agent 18 A18-R5-01 s10/s11/s12
    and Agent 22 A22R5-09/10 — credit to those owners, not a new Fresh-03 claim):
    a partial fix limited to http.py:251/:259/:266 must NOT clear Fresh-03's gate.
    - malformed_redirect_target: 302 Location `http://?q=v#f` hits http.py:299
      `malformed URL: {target!r}` AFTER initial authorization succeeded.
    - transport_wrapped_oserror: transport raises OSError carrying a URL ->
      http.py:244 wraps `http get failed: {exc}` -> engine.py:5893.
    - transport_capability_error: shipped FakeTransport missing-route branch
      (http.py:132) raises `no route for {url}` verbatim -> engine.py:5893.
    """
    from arion.capabilities.http import CapabilityError, FakeTransport, HttpResponse

    allowed = "https://allowed.example"
    tags = {
        "malformed_redirect_target": ("f03s10akey", "F03_S10A_QSECRET", "F03_S10A_FRAGMENT"),
        "transport_wrapped_oserror": ("f03s10bkey", "F03_S10B_QSECRET", "F03_S10B_FRAGMENT"),
        "transport_capability_error": ("f03s10ckey", "F03_S10C_QSECRET", "F03_S10C_FRAGMENT"),
    }
    qname, qval, frag = tags[mode]

    if mode == "malformed_redirect_target":
        initial = f"{allowed}/start"
        bad_target = f"http://?{qname}={qval}#{frag}"
        routes = {initial: HttpResponse(status=302, headers={"location": bad_target}, body="")}
        final, tasks, transport, db, jsonl = _run_http_scenario(
            tmp_path, initial, routes,
            policy_origins={allowed}, capability_origins={allowed},
        )
    elif mode == "transport_wrapped_oserror":
        initial = f"{allowed}/fetch"

        class _OsErrorTransport(FakeTransport):
            def get(self, url: str, timeout: float, max_bytes: int):
                self.calls.append(url)
                raise OSError(f"dial failed for {allowed}/fetch?{qname}={qval}#{frag}")

        final, tasks, transport, db, jsonl = _run_http_scenario(
            tmp_path, initial, {},
            policy_origins={allowed}, capability_origins={allowed},
            transport_override=_OsErrorTransport(),
        )
    else:
        initial = f"{allowed}/fetch?{qname}={qval}#{frag}"
        # Shipped FakeTransport raises CapabilityError(f"no route for {url}")
        # containing the exact initial URL when routes is empty.
        assert issubclass(CapabilityError, Exception)
        final, tasks, transport, db, jsonl = _run_http_scenario(
            tmp_path, initial, {},
            policy_origins={allowed}, capability_origins={allowed},
        )
        assert tasks[-1].steps[0].params["url"] == initial

    # retry_safe http.get may attempt `initial` twice; only the allowed initial
    # URL may ever be requested (the malformed target is never fetched).
    assert set(transport.calls) == {initial} and len(transport.calls) >= 1
    assert final.status != GoalStatus.COMPLETED
    assert tasks and all(t.status == TaskStatus.FAILED for t in tasks)
    leaks = _scan_non_exec_sinks_for_tokens(db, jsonl, (qname, qval, frag))
    assert not leaks, f"{mode}: URL query/fragment persisted in non-execution sinks: {leaks}"


@pytest.mark.parametrize("mode", ["nested_wrapped_userinfo_multi_url", "uppercase_ipv6_query_fragment"])
def test_f03_s11_nested_wrapped_exception_userinfo_scrubbed_and_context_kept(tmp_path, mode):
    """Issue #79 §2 P0 (HTTP): userinfo, arbitrary query names (`receipt`,
    `X-Amz-Credential`, …) and fragments inside NESTED/WRAPPED transport
    exceptions must be scrubbed positionally (not by keyword regex) from all
    eight non-execution sinks — WHILE preserving the refusal reason and safe
    scheme/host[:port]/path of each embedded URL.

    Traps this closes that s07–s10 alone do not:
    - a query/fragment-only regex leaves `USER:PW@` userinfo intact;
    - a case-sensitive `https?://` regex misses `HTTPS://` or breaks on IPv6
      `[2001:db8::1]:8443`;
    - blanket replacement of the whole error with '<redacted>' destroys the
      refusal reason and origin+path (forbidden by Issue #79 §2 P0).
    """
    from urllib.error import URLError

    from arion.capabilities.http import FakeTransport

    allowed = "https://allowed.example"
    initial = f"{allowed}/fetch"
    if mode == "nested_wrapped_userinfo_multi_url":
        u1 = (
            "https://F03USER:F03PW@allowed.example:8443/tunnel"
            "?receipt=F03_RCPT&token=F03_TOK#F03_FRAG1"
        )
        u2 = "https://cdn.example/hop?sig=F03_SIG#F03_FRAG2"
        secrets = (
            "F03USER", "F03PW", "receipt", "F03_RCPT", "F03_TOK", "F03_FRAG1",
            "sig", "F03_SIG", "F03_FRAG2",
        )
        safe_parts = (
            "https://allowed.example:8443/tunnel",
            "https://cdn.example/hop",
        )
    else:
        u1 = (
            "HTTPS://F03USER2:F03PW2@[2001:db8::1]:8443/a/b"
            "?X-Amz-Credential=F03_AMZ&receipt=F03_R2#F03_FRAG3"
        )
        u2 = ""
        secrets = (
            "F03USER2", "F03PW2", "X-Amz-Credential", "F03_AMZ",
            "receipt", "F03_R2", "F03_FRAG3",
        )
        # present_resource lowercases scheme/hostname and keeps bracketed IPv6 + port.
        safe_parts = ("https://[2001:db8::1]:8443/a/b",)

    class _NestedWrappedTransport(FakeTransport):
        def get(self, url: str, timeout: float, max_bytes: int):
            self.calls.append(url)
            inner = URLError(u1)  # <urlopen error https://…>
            msg = f"proxy tunnel failed: {inner}"
            if u2:
                msg += f"; fallback {u2}"
            raise OSError(msg) from inner

    final, tasks, transport, db, jsonl = _run_http_scenario(
        tmp_path, initial, {},
        policy_origins={allowed}, capability_origins={allowed},
        transport_override=_NestedWrappedTransport(),
    )
    assert set(transport.calls) == {initial} and len(transport.calls) >= 1
    assert final.status != GoalStatus.COMPLETED
    assert tasks and all(t.status == TaskStatus.FAILED for t in tasks)

    leaks = _scan_non_exec_sinks_for_tokens(db, jsonl, secrets)
    assert not leaks, f"{mode}: nested wrapped exception persisted URL secrets: {leaks}"

    # Diagnostic-preservation positive control (Issue #79 §2 P0): refusal reason
    # and safe scheme/host[:port]/path must SURVIVE scrubbing.
    err = tasks[-1].steps[0].error or ""
    assert "http get failed" in err and "proxy tunnel failed" in err
    for safe in safe_parts:
        assert safe in err, f"{mode}: scrubbing destroyed safe URL context {safe!r}: {err!r}"
    assert "[query omitted]" in err and "[fragment omitted]" in err


# ===========================================================================
# O — Optional-step approval binding
# ===========================================================================


def test_f03_o01_step_optionality_is_not_an_authorization_fingerprint_input(tmp_path):
    """All-tree check on single-role `filesystem.write`: toggling step
    optionality must neither change the fingerprint nor let a retarget match."""
    _seed_sandbox(tmp_path)
    step = PlanStep(
        index=0, intent="write", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": "a.txt", "content": "X", "overwrite": False},
        verification=VerificationPolicy("write_verified"),
    )
    engine = build_engine(
        db_path=tmp_path / "state.db", sandbox_root=tmp_path / "sandbox",
        policy=_policy(), approval_handler=PendingApprovalHandler(), model_config=OFFLINE,
    )
    try:
        from arion.state.models import Task

        task = Task(id="t-o01", goal_id="g-o01", description="o01", steps=[step])
        spec = engine.registry.action_spec("filesystem.write", "write")
        req_required = engine._build_authz_request(task, step, spec)
        step.required = False  # runtime attribute; must not alter authz binding
        req_optional = engine._build_authz_request(task, step, spec)
        fp_req = engine._authz_fingerprint(req_required)
        fp_opt = engine._authz_fingerprint(req_optional)
        assert fp_req == fp_opt, "optionality must not weaken/change authz fingerprint"

        # Retargeting the optional step must NOT match the approved fingerprint.
        step.params["path"] = "b.txt"
        req_retargeted = engine._build_authz_request(task, step, spec)
        assert not engine._fingerprint_matches(fp_req, req_retargeted)
    finally:
        engine.close()


def test_f03_o02_persisted_optional_multi_role_retarget_requires_fresh_approval(tmp_path):
    """Multi-role optional step (`required=False`) retarget: optionality never
    weakens approval binding, and `required=False` must survive requeue."""
    spec = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    params = {"source": "a.txt", "dest": "b.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, sb = _queue_and_approve(
        tmp_path, spec, params, optional=True
    )
    stored_before = engine.storage.load_task(task_id).steps[0]
    is_opt = (
        getattr(stored_before, "required", None) is False
        or getattr(stored_before, "optional", None) is True
    )
    assert is_opt, "required=False did not survive durable task round-trip"
    _edit_params(tmp_path, task_id, lambda p: p.__setitem__("dest", "secrets.txt"))
    try:
        resumed, fresh = _assert_requeued_without_execution(
            engine, cap, task_id, req, reason="optional multi-role retarget"
        )
        assert (sb / "secrets.txt").read_text(encoding="utf-8") == "ORIGINAL:secrets.txt"
        after = engine.storage.load_task(task_id).steps[0]
        assert (
            getattr(after, "required", None) is False
            or getattr(after, "optional", None) is True
        ), "requeue must preserve required=False"
    finally:
        engine.close()


# ===========================================================================
# L — Legacy primary-only stored fingerprint handling (§5.2.3)
# ===========================================================================


def _live_request(
    engine,
    spec: ActionSpec,
    params: dict[str, Any],
    *,
    capability: str = CAP_NAME,
    action: str = ACTION,
):
    from arion.state.models import Task

    step = _step(params, capability=capability, action=action)
    task = Task(id="t-legacy", goal_id="g-legacy", description="legacy", steps=[step])
    return engine._build_authz_request(task, step, spec)


def _pre_f07b_presented(engine, request, *, with_digest: bool = True) -> dict[str, Any]:
    """Construct the pre-F07b primary-only presented shape for `request`."""
    base = dict(engine._authz_fingerprint_base(request))
    if with_digest:
        base["params_digest"] = _f07_digest(request.params)
    else:
        base.pop("params_digest", None)
    base.update(present_resource(request.resource_kind, request.resource).metadata())
    base.pop("resources", None)
    return base


def _pre_f07b_exact(engine, request, *, with_digest: bool = True) -> dict[str, Any]:
    base = dict(engine._authz_fingerprint_base(request))
    if with_digest:
        base["params_digest"] = _f07_digest(request.params)
    else:
        base.pop("params_digest", None)
    base["resource"] = request.resource
    base.pop("resource_fingerprint", None)
    base.pop("resource_redacted", None)
    base.pop("resources", None)
    return base


@pytest.fixture
def _legacy_engine(tmp_path):
    _seed_sandbox(tmp_path)
    engine = build_engine(
        db_path=tmp_path / "state.db", sandbox_root=tmp_path / "sandbox",
        policy=_policy(), approval_handler=PendingApprovalHandler(), model_config=OFFLINE,
    )
    yield engine
    engine.close()


def test_f03_l01_single_role_pre_f07b_presented_accepted(_legacy_engine):
    engine = _legacy_engine
    req = _live_request(
        engine,
        _three_role_spec([ResourceRole("path", FS)]),
        {"path": "a.txt", "mode": "strict"},
    )
    native_has_digest = "params_digest" in engine._authz_fingerprint(req)
    stored = _pre_f07b_presented(engine, req, with_digest=native_has_digest)
    if hasattr(engine, "_params_digest"):
        assert "params_digest" in stored, "non-vacuity: F07+ tree must test digest-carrying legacy shape"
    assert "resources" not in stored
    assert engine._fingerprint_matches(stored, req) is True


def test_f03_l02_single_role_pre_adr037_exact_resource_accepted(_legacy_engine):
    engine = _legacy_engine
    req = _live_request(
        engine,
        _three_role_spec([ResourceRole("path", FS)]),
        {"path": "a.txt", "mode": "strict"},
    )
    native_has_digest = "params_digest" in engine._authz_fingerprint(req)
    stored = _pre_f07b_exact(engine, req, with_digest=native_has_digest)
    if hasattr(engine, "_params_digest"):
        assert "params_digest" in stored, "non-vacuity: F07+ tree must test digest-carrying legacy shape"
    assert engine._fingerprint_matches(stored, req) is True


def test_f03_l03_pre_f07_without_params_digest_rejected_even_single_role(_legacy_engine):
    engine = _legacy_engine
    req = _live_request(
        engine,
        _three_role_spec([ResourceRole("path", FS)]),
        {"path": "a.txt", "mode": "strict"},
    )
    assert engine._fingerprint_matches(_pre_f07b_presented(engine, req, with_digest=False), req) is False
    assert engine._fingerprint_matches(_pre_f07b_exact(engine, req, with_digest=False), req) is False


def test_f03_l04_multi_role_primary_only_rejected(_legacy_engine):
    engine = _legacy_engine
    for roles in (
        [ResourceRole("source", FS), ResourceRole("dest", FS)],
        [ResourceRole("source", FS), ResourceRole("dest", FS), ResourceRole("audit", FS)],
    ):
        params = {r.role: f"{r.role}.txt" for r in roles} | {"mode": "strict"}
        req = _live_request(engine, _three_role_spec(roles), params)
        native_has_digest = "params_digest" in engine._authz_fingerprint(req)
        presented = _pre_f07b_presented(engine, req, with_digest=native_has_digest)
        exact = _pre_f07b_exact(engine, req, with_digest=native_has_digest)
        if hasattr(engine, "_params_digest"):
            assert "params_digest" in presented and "params_digest" in exact, (
                "non-vacuity: F07+ tree must reject digest-carrying primary-only shape"
            )
        assert engine._fingerprint_matches(presented, req) is False
        assert engine._fingerprint_matches(exact, req) is False


def test_f03_l05_multi_role_stripped_resources_key_rejected(_legacy_engine):
    engine = _legacy_engine
    req = _live_request(
        engine,
        _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)]),
        {"source": "a.txt", "dest": "b.txt", "mode": "strict"},
    )
    current = engine._authz_fingerprint(req)
    stripped = {k: v for k, v in current.items() if k != "resources"}
    assert engine._fingerprint_matches(stripped, req) is False


def test_f03_l06_unresolved_second_role_never_matches_single_role_legacy(_legacy_engine):
    """ADR-061 inv 5 / §5.2.5: an unresolved role (`dest=""`) stays in the set
    and must not be dropped to make a multi-role action look single-role."""
    engine = _legacy_engine
    req = _live_request(
        engine,
        _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)]),
        {"source": "a.txt", "dest": "", "mode": "strict"},
    )
    assert len(req.resources) == 2, "unresolved role must remain in request.resources"
    native_has_digest = "params_digest" in engine._authz_fingerprint(req)
    stored = _pre_f07b_presented(engine, req, with_digest=native_has_digest)
    if hasattr(engine, "_params_digest"):
        assert "params_digest" in stored
    assert engine._fingerprint_matches(stored, req) is False


def test_f03_l07_resourceless_legacy_check_fails_closed_on_any_difference(_legacy_engine):
    """Resourceless action (`resources=[]`, kind=None).  §5.2.3(a) says 'exactly
    one role'; whether 0-role legacy records are accepted is flagged for Agent 1.
    Either way, a mismatched digest or non-null resource must never match."""
    engine = _legacy_engine
    spec = ActionSpec(
        name=ACTION, description="resourceless", required_scope="filesystem:write",
        risk="high", side_effects="mutating", reversible=False, idempotent=False,
        retry_safe=False, param_schema={"mode": {"type": "string", "required": False}},
        default_verification={"policy": "non_empty"},
    )
    req = _live_request(engine, spec, {"mode": "strict"})
    assert req.resources == [] and req.resource_kind is None
    stored = _pre_f07b_presented(engine, req, with_digest=True)
    verdict = engine._fingerprint_matches(stored, req)
    assert isinstance(verdict, bool)
    tampered = dict(stored, resource_fingerprint="0" * 64)
    assert engine._fingerprint_matches(tampered, req) is False
    other = _live_request(engine, spec, {"mode": "fast"})
    assert engine._fingerprint_matches(stored, other) is False


def test_f03_l08_durable_single_role_primary_only_approval_resumes_without_reprompt(tmp_path):
    _seed_sandbox(tmp_path)
    step = PlanStep(
        index=0, intent="write", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": "new_single.txt", "content": "OK", "overwrite": False},
        verification=VerificationPolicy("write_verified"),
    )
    planner = _FixedPlanner([step])
    engine = build_engine(
        db_path=tmp_path / "state.db", sandbox_root=tmp_path / "sandbox",
        planner=planner, router=DeterministicRouter(planner),
        policy=_policy(), approval_handler=PendingApprovalHandler(), model_config=OFFLINE,
    )
    try:
        goal = engine.submit_goal("legacy single role")
        engine.run_goal(goal.id)
        req = engine.approval_store.list_requests()[0]
        task = engine.goal_manager.task_history(goal.id)[-1]
        engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED, actor="operator")
        live = _live_request(
            engine,
            engine.registry.action_spec("filesystem.write", "write"),
            step.params,
            capability="filesystem.write",
            action="write",
        )
        # Rewrite stored + mirror fingerprints into pre-F07b primary-only shape
        # native to this tree's base (includes params_digest on F07+ trees).
        legacy_fp = _pre_f07b_presented(
            engine, live, with_digest="params_digest" in req.fingerprint
        )
        row = engine.approval_store.get_request(req.approval_id)
        row.fingerprint = legacy_fp
        engine.approval_store.update_request(row)
        persisted = engine.storage.load_task(task.id)
        for rec in persisted.approvals:
            rec["fingerprint"] = copy.deepcopy(legacy_fp)
        engine.storage.save_task(persisted)

        resumed = engine.run_task(task.id)
        assert resumed.status == TaskStatus.COMPLETED
        assert (tmp_path / "sandbox" / "new_single.txt").read_text(encoding="utf-8") == "OK"
        assert len(engine.approval_store.list_requests()) == 1
    finally:
        engine.close()


def test_f03_l09_durable_multi_role_primary_only_approval_never_executes(tmp_path):
    spec = _three_role_spec([ResourceRole("source", FS), ResourceRole("dest", FS)])
    params = {"source": "a.txt", "dest": "b.txt", "mode": "strict"}
    engine, cap, goal, task_id, req, sb = _queue_and_approve(tmp_path, spec, params)
    try:
        live = _live_request(engine, spec, params)
        legacy_fp = _pre_f07b_presented(
            engine, live, with_digest="params_digest" in req.fingerprint
        )
        row = engine.approval_store.get_request(req.approval_id)
        row.fingerprint = legacy_fp
        engine.approval_store.update_request(row)
        persisted = engine.storage.load_task(task_id)
        for rec in persisted.approvals:
            rec["fingerprint"] = copy.deepcopy(legacy_fp)
        engine.storage.save_task(persisted)

        _assert_requeued_without_execution(
            engine, cap, task_id, req,
            reason="durable multi-role primary-only legacy approval",
            stale_fingerprint=legacy_fp,
        )
        assert (sb / "b.txt").read_text(encoding="utf-8") == "ORIGINAL:b.txt"
    finally:
        engine.close()
