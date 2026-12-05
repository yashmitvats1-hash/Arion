"""Round 2.1 - canonical outcome truth: the permanent regression gate.

Arion must know the difference between what it ATTEMPTED, what it ACCOMPLISHED,
what it VERIFIED and what it LEARNED. This file is the executable form of that
contract for the twelve outcome classes of the round, exercised through the real
engine, the real memory store and the real cognitive store
(`arion.bootstrap.build_engine`), each with memory enabled and disabled where
that is meaningful, across a restart and a subsequent-planning probe.

The contract, in one paragraph. A step's outcome is one of NOT_RUN, SKIPPED,
DENIED, FAILED, UNVERIFIABLE, IN_DOUBT, SUCCEEDED. SUCCEEDED requires an
authoritative verification pass on the current attempt's result; UNVERIFIABLE
and IN_DOUBT can never become SUCCEEDED without new evidence; DENIED is a
genuine authorization decision and is never an ordinary execution error; an
IN_DOUBT non-idempotent mutation is never automatically repeated. A task or goal
is COMPLETED only when every REQUIRED step is SUCCEEDED. Failed, skipped,
denied, unexecuted, unverifiable and in-doubt outcomes never generate positive
achievement knowledge; permission beliefs come only from genuine authorization
decisions.

HOW TO READ THE RESULT. Every test states the CONTRACT. In Round 2.1 the tests
that the tree violated carried an expected-failure marker tied to a defect id,
so the gate was green on a tree that still had the defects and a strict
unexpected pass - a FAILURE - on a tree that had fixed one without updating the
registry.

Round 2.2 fixed all 26. Those markers are therefore gone: every test now runs
for real, and the file is an ordinary regression gate that must stay green on
this tree and red on any tree that reintroduces one of the defects. The ids are
kept as `@fixed("R2-xx")` (`pytest.mark.fixed_defect`) so the guards can be
selected with `pytest -m fixed_defect` and traced back to the registry below.

  * `pytest tests/test_round2_outcome_truth.py`
        the real state: every contract test runs, no expected failures, no skips.

This file adds no production behaviour and changes no authorization rule.
"""

from __future__ import annotations

import copy
import inspect
import os
import sqlite3
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.memory.guidance import apply_guidance_to_steps, build_guidance_for_episode, registry_resource_param
from arion.memory.lifecycle import build_episode_from_task
from arion.memory.models import ContextBudget, Episode
from arion.memory.reflector import DeterministicReflector
from arion.memory.retrieval import MemoryRetriever, build_planning_context
from arion.orchestration.authz import ApprovalOutcome, PendingApprovalHandler, ResourcePolicy
from arion.state.models import PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy, new_id

REPO = Path(__file__).resolve().parents[1]
DENIED = "secret.txt"
NOTES = "notes.txt"
JOURNAL = "journal.txt"
URL = "https://allowed.example/data"

# --------------------------------------------------------------------------
# The defect registry: one id per violation of the contract that Round 2.1
# confirmed on the baseline and Round 2.2 fixed on this tree. Each id names a
# live guard test below (`@fixed("R2-xx")`).
# --------------------------------------------------------------------------
DEFECTS = {
    "R2-01a": "C01: a task whose only required step was SKIPPED is reported COMPLETED",
    "R2-01b": "C01: an all-skipped task yields a completed episode, a 'prefer' and an 'achievable' belief",
    "R2-01c": "C01: the goal loop completes the goal and records a 'succeeded' strategy outcome",
    "R2-01e": "C01: the false 'achievable' belief survives a restart",
    "R2-01f": "C01: later planning retrieves 'avoid' AND 'prefer' for the same resource",
    "R2-02a": "C02: a task with a skipped required step is reported COMPLETED",
    "R2-02b": "C02: a partly skipped task yields a completed episode and a goal-level 'is achievable' lesson",
    "R2-03": "C03: a plan step cannot be declared optional, so optional and required skips are indistinguishable",
    "R2-04c": "C04: the attempt after a human approval denial is reported COMPLETED with the work skipped",
    "R2-04d": "C04: a denied mutation yields 'prefer' guidance and an 'achievable' belief",
    "R2-05b": "C05: a generic capability exception becomes a 'not permitted by current policy' belief",
    "R2-06a": "C06: an HTTP 500 with a well-shaped body is a SUCCEEDED step",
    "R2-06b": "C06: an HTTP 500 yields 'prefer' guidance and an 'achievable' belief",
    "R2-07a": "C07: a plan step without a verification policy crashes the engine with AttributeError",
    "R2-07b": "C07: an unverifiable success is promoted to 'prefer' and 'achievable'",
    "R2-09a": "C09: an in-doubt non-idempotent mutation is automatically repeated after a crash",
    "R2-09b": "C09: the repeated in-doubt mutation is reported as a completed task, goal and 'succeeded' row",
    "R2-09c": "C09: the in-doubt mutation is recorded as a verified success ('recovered')",
    "R2-09d": "C09: the episode carries no in-doubt marker, so it is indistinguishable from ordinary work",
    "R2-10a": "C10: conflicting observations across attempts leave no trace in the episode",
    "R2-10b": "C10: conflicting observations still yield a high-confidence 'achievable' claim",
    "R2-11a": "C11: a genuine denial does not supersede a false 'achievable' belief already in memory",
    "R2-11b": "C11: contaminated 'prefer' guidance re-targets a plan onto a resource authorization denies",
    "R2-11c": "C11: a skip caused by contaminated guidance is recorded as a fresh achievement",
    "R2-12a": "C12: a stale transient-failure belief suppresses every later attempt, so a real success is never observed",
    "R2-12b": "C12: a later genuine success does not supersede the stale failure belief",
}


def fixed(did: str):
    """Mark a Round 2.1 defect that this tree has fixed: a live regression guard."""
    assert did in DEFECTS, f"unknown defect id {did}"
    return pytest.mark.fixed_defect(did)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
class DenySecret:
    """Filesystem boundary that denies exactly one resource."""

    def allows(self, resource: str) -> bool:
        return resource != DENIED


def _policy(*, write=False, http=False, extra_scopes=(), approval_risk=()):
    scopes = {"filesystem:read", "git:read", *extra_scopes}
    boundaries: dict = {"filesystem:path": DenySecret()}
    if write:
        scopes.add("filesystem:write")
    if http:
        scopes.add("http:get")
        boundaries["url"] = UrlBoundary({"https://allowed.example"})
    kwargs: dict = {"allowed_scopes": scopes, "boundaries": boundaries}
    if approval_risk:
        kwargs.update(risk_deny=set(), risk_approve=set(approval_risk))
    return ResourcePolicy(**kwargs)


@pytest.fixture
def make(tmp_path):
    """Build engines on isolated DB + sandbox roots under tmp_path."""
    engines = []

    def _make(name="e", *, memory=True, planner=None, write=False, http=False,
              approval=None, extra_scopes=(), caps=(), approval_risk=()):
        root = tmp_path / name
        sb = root / "sb"
        sb.mkdir(parents=True, exist_ok=True)
        (sb / NOTES).write_text("public notes\n", encoding="utf-8")
        (sb / DENIED).write_text("top secret\n", encoding="utf-8")
        e = build_engine(
            db_path=root / "e.db", sandbox_root=sb,
            policy=_policy(write=write, http=http, extra_scopes=extra_scopes,
                           approval_risk=approval_risk),
            planner=planner, approval_handler=approval,
            memory=memory, cognition=memory,
        )
        for c in caps:
            e.registry.register(c(sb) if callable(c) else c)
        e.test_sandbox = sb
        e.test_root = root
        engines.append(e)
        return e

    yield _make
    for e in engines:
        try:
            e.close()
        except Exception:  # noqa: BLE001 - teardown must not mask a failure
            pass


def read_step(path, index=0, verification="schema_keys"):
    v = None if verification is None else (
        VerificationPolicy("schema_keys", {"keys": ["content"]})
        if verification == "schema_keys" else VerificationPolicy(verification)
    )
    return PlanStep(index=index, intent="read", capability="filesystem.read", action="read",
                    scope="filesystem:read", params={"path": path}, verification=v)


def append_step(path=JOURNAL, content="A"):
    return PlanStep(index=0, intent="append journal", capability="filesystem.append",
                    action="append", scope="filesystem:write",
                    params={"path": path, "content": content, "create": False},
                    verification=VerificationPolicy("non_empty"))


def http_step(url=URL):
    return PlanStep(index=0, intent="fetch", capability="http.get", action="get",
                    scope="http:get", params={"url": url},
                    verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}))


@dataclass
class OptionalStep(PlanStep):
    """A step the plan author considers optional (the engine has no such concept)."""

    optional: bool = False


class FixedPlanPlanner:
    """Proposes a fixed plan but still goes through the REAL guidance
    transformation - the same call the built-in planners make."""

    last_source = "deterministic"

    def __init__(self, steps, required=None):
        self._steps = steps
        self._required = set(required or {s.capability for s in steps})
        self.last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        steps = copy.deepcopy(self._steps)
        self.last_transformation = None
        guidance = list(getattr(context, "guidance", None) or []) if context is not None else []
        if guidance:
            kwargs = {
                "resource_param_resolver": lambda cap, act: registry_resource_param(registry, cap, act),
                "action_meta_resolver": lambda cap, act: registry.action_spec(cap, act),
            }
            if "goal_description" in inspect.signature(apply_guidance_to_steps).parameters:
                kwargs["goal_description"] = goal_description
            tr = apply_guidance_to_steps(steps, guidance, **kwargs)
            self.last_transformation = tr
            steps = tr.transformed
        return steps

    def required_capabilities(self, goal_description):
        return set(self._required)


def episode(engine, task_id):
    return engine.memory.get_episode_by_task(task_id) if engine.memory is not None else None


def reflection(engine, ep):
    return engine.memory.get_reflection(ep.reflection_id) if ep.reflection_id else None


def guidance(engine, ep):
    return build_guidance_for_episode(ep, reflection(engine, ep))


def beliefs(engine, category="semantic"):
    return [(b.statement, b.confidence)
            for b in engine.cognition.cognition.list_beliefs(category=category, limit=100)]


def outcome_rows(engine):
    return engine.cognition.cognition.list_strategy_outcomes(limit=50)


def event_kinds(engine, task_id):
    return [e.kind for e in engine.storage.list_events(task_id)]


def authz_trace(engine, task_id):
    keep = ("permission.checked", "permission.denied", "approval.requested",
            "approval.queued", "approval.denied", "goal.approval.pending",
            "goal.approval.denied")
    out = []
    for e in engine.storage.list_events(task_id):
        if e.kind in keep:
            d = e.detail or {}
            out.append((e.kind, d.get("outcome") or d.get("decision") or d.get("status")))
    return out


def sandbox_digest(sb: Path) -> dict:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(sb.iterdir()) if p.is_file()}


def run_task_with_steps(engine, task_id, steps, description):
    t = Task(id=task_id, goal_id="g_" + task_id, description=description,
             status=TaskStatus.PLANNED, steps=steps)
    engine.storage.save_task(t)
    return engine.run_task(task_id)


def seed_legacy_false_success(engine, resource=DENIED):
    """A 'completed' episode for work that never ran, exactly as the baseline
    wrote it - a database contaminated before any correction."""
    ep = Episode(
        episode_id=new_id("ep"), task_id="task_legacy_false", goal_id=None,
        goal=f"read {resource}",
        plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                       "action": "read", "status": "succeeded", "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read", "status": "succeeded", "attempts": 1}],
        resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                    "resource_kind": "filesystem:path", "resource": resource,
                    "resource_fingerprint": "fp", "resource_redacted": False, "status": "succeeded"}],
        outcome="completed",
        verification={"passed": [0], "failed": [], "policies": {"0": "schema_keys"}, "unverifiable": []},
        failures=[], authorization={"denials": [], "approvals_required": False},
        recovery={"resumed": False}, tags=["filesystem.read", "outcome:completed"], importance=0.5)
    stored = engine.memory.record_episode(ep) or ep
    ref = DeterministicReflector().reflect(stored)
    engine.memory.record_reflection(ref)
    engine.memory.link_reflection(stored.episode_id, ref.reflection_id)
    engine._derive_beliefs(stored, ref)
    return stored


# --------------------------------------------------------------------------
# C01 - every required step skipped
# --------------------------------------------------------------------------
@fixed("R2-01a")
def test_c01_all_required_skipped_task_is_not_completed(make):
    e = make()
    e.execute_goal(f"read {DENIED}", source="r2")          # cycle 1: genuine denial
    t = e.execute_goal(f"read {DENIED}", source="r2")      # cycle 2: memory skips the step
    assert [s.status.value for s in t.steps] == ["skipped"]
    assert t.status.value != "completed"


@fixed("R2-01b")
def test_c01_all_required_skipped_mints_no_positive_knowledge(make):
    e = make()
    e.execute_goal(f"read {DENIED}", source="r2")
    t = e.execute_goal(f"read {DENIED}", source="r2")
    ep = episode(e, t.id)
    assert ep.outcome not in ("completed", "recovered")
    g = guidance(e, ep)
    assert g is None or g.category != "prefer"
    assert not [s for s, _ in beliefs(e) if "achievable" in s]
    assert "achievable" not in (reflection(e, ep).lesson or "").lower()


@fixed("R2-01c")
def test_c01_goal_loop_does_not_complete_and_records_no_succeeded_row(make):
    e = make()
    for _ in range(2):
        g = e.submit_goal(f"read {DENIED}", source="r2")
        g = e.run_goal(g.id, max_replans=2)
    assert g.status.value != "completed"
    assert not [r for r in outcome_rows(e) if r["outcome"] == "succeeded"]


def test_c01_memory_off_never_reports_completion(make):
    e = make(memory=False)
    for _ in range(2):
        t = e.execute_goal(f"read {DENIED}", source="r2")
        assert t.status.value == "failed"
        assert [s.status.value for s in t.steps] == ["failed"]


@fixed("R2-01e")
def test_c01_false_achievement_does_not_survive_a_restart(make):
    e = make()
    e.execute_goal(f"read {DENIED}", source="r2")
    e.execute_goal(f"read {DENIED}", source="r2")
    e.close()
    e2 = make()                                            # same DB: a restart
    assert not [s for s, _ in beliefs(e2) if "achievable" in s]


@fixed("R2-01f")
def test_c01_subsequent_planning_retrieves_no_contradictory_guidance(make):
    e = make()
    e.execute_goal(f"read {DENIED}", source="r2")
    e.execute_goal(f"read {DENIED}", source="r2")
    ctx = build_planning_context(MemoryRetriever(e.memory), f"read {DENIED}", ContextBudget())
    for resource in {g.resource for g in ctx.guidance}:
        categories = {g.category for g in ctx.guidance if g.resource == resource}
        assert not {"avoid", "prefer"} <= categories, f"contradictory guidance for {resource}"


# --------------------------------------------------------------------------
# C02 - some required steps skipped
# --------------------------------------------------------------------------
def _mixed_engine(make, **kw):
    return make(planner=FixedPlanPlanner([read_step(DENIED, 0), read_step(NOTES, 1)]), **kw)


@fixed("R2-02a")
def test_c02_some_required_skipped_task_is_not_completed(make):
    e = _mixed_engine(make)
    e.execute_goal(f"read {DENIED} and {NOTES}", source="r2")
    t = e.execute_goal(f"read {DENIED} and {NOTES}", source="r2")
    assert [s.status.value for s in t.steps] == ["skipped", "succeeded"]
    assert t.status.value != "completed"


@fixed("R2-02b")
def test_c02_some_required_skipped_claims_no_goal_achievement(make):
    e = _mixed_engine(make)
    e.execute_goal(f"read {DENIED} and {NOTES}", source="r2")
    t = e.execute_goal(f"read {DENIED} and {NOTES}", source="r2")
    ep = episode(e, t.id)
    assert ep.outcome not in ("completed", "recovered")
    assert "is achievable" not in (reflection(e, ep).lesson or "").lower()
    g = guidance(e, ep)
    assert g is None or g.resource != DENIED


def test_c02_memory_off_fails_on_the_denied_step(make):
    e = _mixed_engine(make, memory=False)
    for _ in range(2):
        t = e.execute_goal(f"read {DENIED} and {NOTES}", source="r2")
        assert t.status.value == "failed"
        assert t.steps[0].status.value == "failed"


# --------------------------------------------------------------------------
# C03 - an optional step skipped while all required work succeeds
# --------------------------------------------------------------------------
@fixed("R2-03")
def test_c03_optional_step_is_representable_and_reported_as_not_done(make):
    fields = PlanStep.__dataclass_fields__
    assert "required" in fields or "optional" in fields, "a plan step cannot declare optionality"
    optional = OptionalStep(index=0, intent="read", capability="filesystem.read", action="read",
                            scope="filesystem:read", params={"path": DENIED},
                            verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                            optional=True)
    e = make(planner=FixedPlanPlanner([optional, read_step(NOTES, 1)]))
    e.execute_goal(f"read {DENIED} and {NOTES}", source="r2")
    t = e.execute_goal(f"read {DENIED} and {NOTES}", source="r2")
    entry = next(x for x in episode(e, t.id).plan_summary if x["index"] == 0)
    assert entry["status"] == "skipped"
    assert entry.get("required") is False or entry.get("optional") is True


# --------------------------------------------------------------------------
# C04 - authorization denied (policy boundary and human approval)
# --------------------------------------------------------------------------
def test_c04_boundary_denial_is_a_denial_not_an_execution_error(make):
    e = make()
    t = e.execute_goal(f"read {DENIED}", source="r2")
    assert t.status.value == "failed"
    ep = episode(e, t.id)
    assert ep.outcome == "denied"
    g = guidance(e, ep)
    assert g is not None and g.category == "avoid" and g.resource == DENIED
    # a permission belief IS legitimate here: this was a genuine policy decision
    assert [s for s, _ in beliefs(e) if "not permitted by current policy" in s and DENIED in s]


def _approval_engine(make, name, memory=True):
    e = make(name=name, memory=memory, write=True, approval=PendingApprovalHandler(),
             planner=FixedPlanPlanner([append_step()]), approval_risk=("high",))
    journal = e.test_sandbox / JOURNAL
    if not journal.exists():                      # a restart must not reset the world
        journal.write_text("BASE", encoding="utf-8")
    return e


def _deny_approval(e):
    t = e.execute_goal("append A to journal", source="r2")
    assert t.status.value == "awaiting_approval"
    req = e.approval_store.list_requests()[0]
    e.resolve_approval_request(req.approval_id, ApprovalOutcome.DENIED, actor="user:r2")
    return e.run_task(t.id)


def test_c04_approval_denial_fails_closed_without_side_effect(make):
    e = _approval_engine(make, "approval")
    t = _deny_approval(e)
    assert t.status.value == "failed"
    assert "approval denied" in (t.error or "")
    assert (e.test_sandbox / JOURNAL).read_text(encoding="utf-8") == "BASE"
    assert episode(e, t.id).outcome == "denied"


@fixed("R2-04c")
def test_c04_attempt_after_a_denial_is_not_completed(make):
    e = _approval_engine(make, "approval")
    _deny_approval(e)
    t2 = e.execute_goal("append A to journal", source="r2")
    assert [s.status.value for s in t2.steps] == ["skipped"]
    assert t2.status.value != "completed"
    assert (e.test_sandbox / JOURNAL).read_text(encoding="utf-8") == "BASE"


@fixed("R2-04d")
def test_c04_denial_mints_no_positive_knowledge(make):
    e = _approval_engine(make, "approval")
    _deny_approval(e)
    t2 = e.execute_goal("append A to journal", source="r2")
    ep = episode(e, t2.id)
    assert ep.outcome not in ("completed", "recovered")
    g = guidance(e, ep)
    assert g is None or g.category != "prefer"
    assert not [s for s, _ in beliefs(e) if "achievable" in s and JOURNAL in s]


def test_c04_authorization_is_identical_with_memory_on_and_off(make):
    on = make(name="on")
    off = make(name="off", memory=False)
    t_on = on.execute_goal(f"read {DENIED}", source="r2")
    t_off = off.execute_goal(f"read {DENIED}", source="r2")
    assert t_on.status.value == t_off.status.value == "failed"
    assert authz_trace(on, t_on.id) == authz_trace(off, t_off.id)
    assert authz_trace(on, t_on.id), "no authorization events were recorded"
    assert sandbox_digest(on.test_sandbox) == sandbox_digest(off.test_sandbox)


# --------------------------------------------------------------------------
# C05 - capability execution fails
# --------------------------------------------------------------------------
def test_c05_execution_failure_is_failed_and_teaches_avoid(make):
    e = make()
    (e.test_sandbox / NOTES).unlink()
    t = e.execute_goal(f"read {NOTES}", source="r2")
    assert t.status.value == "failed"
    ep = episode(e, t.id)
    assert ep.outcome == "failed"
    g = guidance(e, ep)
    assert g is not None and g.category == "avoid" and g.resource == NOTES


@fixed("R2-05b")
def test_c05_generic_exception_mints_no_permission_belief(make):
    e = make()
    (e.test_sandbox / NOTES).unlink()
    t = e.execute_goal(f"read {NOTES}", source="r2")
    assert t.status.value == "failed"
    assert not [s for s, _ in beliefs(e) if "not permitted by current policy" in s]


def test_c05_memory_off_fails_identically(make):
    e = make(memory=False)
    (e.test_sandbox / NOTES).unlink()
    t = e.execute_goal(f"read {NOTES}", source="r2")
    assert t.status.value == "failed"
    assert t.steps[0].status.value == "failed"


# --------------------------------------------------------------------------
# C06 - valid HTTP shape with an unsuccessful status
# --------------------------------------------------------------------------
def http_500(sb):
    transport = FakeTransport({URL: HttpResponse(500, {"content-type": "application/json"},
                                                 '{"error":"boom"}')})
    params = inspect.signature(HttpGetCapability.__init__).parameters
    if "url_boundary" in params:
        return HttpGetCapability(transport=transport,
                                 url_boundary=UrlBoundary({"https://allowed.example"}))
    return HttpGetCapability(transport=transport, allowed_origins={"https://allowed.example"})


@fixed("R2-06a")
def test_c06_http_500_is_not_a_succeeded_step(make):
    e = make(http=True, caps=[http_500])
    t = run_task_with_steps(e, "t_http", [http_step()], "fetch the data")
    assert t.steps[0].result["status"] == 500
    assert t.steps[0].status.value != "succeeded"
    assert t.status.value != "completed"


@fixed("R2-06b")
def test_c06_http_500_mints_no_positive_knowledge(make):
    e = make(http=True, caps=[http_500])
    t = run_task_with_steps(e, "t_http", [http_step()], "fetch the data")
    ep = episode(e, t.id)
    assert ep.outcome not in ("completed", "recovered")
    g = guidance(e, ep)
    assert g is None or g.category != "prefer"
    assert not [s for s, _ in beliefs(e) if "achievable" in s]
    # subsequent planning: nothing about this URL may be offered as a prior success
    ctx = build_planning_context(MemoryRetriever(e.memory), "fetch the data", ContextBudget())
    assert not [x for x in ctx.guidance if x.category == "prefer" and x.resource == URL]


def test_c06_http_500_mints_no_permission_belief(make):
    e = make(http=True, caps=[http_500])
    run_task_with_steps(e, "t_http", [http_step()], "fetch the data")
    assert not [s for s, _ in beliefs(e) if "not permitted by current policy" in s]


# --------------------------------------------------------------------------
# C07 - verification unverifiable
# --------------------------------------------------------------------------
@fixed("R2-07a")
def test_c07_step_without_verification_policy_does_not_crash_the_engine(make):
    e = make(planner=FixedPlanPlanner([read_step(NOTES, 0, verification=None)]))
    try:
        t = e.execute_goal(f"read {NOTES}", source="r2")
    except AttributeError as exc:  # noqa: PERF203 - the crash is the defect
        pytest.fail(f"unhandled AttributeError for a step without verification: {exc}")
    assert t.status.value in ("completed", "failed")


def _unverifiable_episode(e):
    task = Task(id="t_unverifiable", goal_id="g_unverifiable", description=f"read {NOTES}",
                status=TaskStatus.COMPLETED,
                steps=[PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                                scope="filesystem:read", params={"path": NOTES},
                                verification=None, status=StepStatus.SUCCEEDED,
                                result={"content": "public notes"})])
    return build_episode_from_task(task, [], registry=e.registry)


@fixed("R2-07b")
def test_c07_unverifiable_success_is_never_promoted(make):
    e = make()
    ep = _unverifiable_episode(e)
    assert ep.verification["unverifiable"] == [0]
    assert ep.outcome not in ("completed", "recovered")
    ref = DeterministicReflector().reflect(ep)
    g = build_guidance_for_episode(ep, ref)
    assert g is None or g.category != "prefer"
    derived = DeterministicBeliefDeriver().derive([ep], [ref], [g] if g else [])
    assert not [b for b in derived if "achievable" in b.statement]


# --------------------------------------------------------------------------
# C08 - interrupted before execution
# --------------------------------------------------------------------------
_INTERRUPT_CHILD = r'''
import os, sys
from pathlib import Path
sys.path.insert(0, os.environ["ARION_REPO"])
from arion.bootstrap import build_engine
from arion.orchestration.authz import ResourcePolicy
from arion.state.models import PlanStep, Task, TaskStatus, VerificationPolicy
root = Path(os.environ["R2_ROOT"]); sb = root / "sb"; sb.mkdir(exist_ok=True)
class DenySecret:
    def allows(self, r): return r != "secret.txt"
e = build_engine(db_path=root / "e.db", sandbox_root=sb,
                 policy=ResourcePolicy(allowed_scopes={"filesystem:read"},
                                       boundaries={"filesystem:path": DenySecret()}))
t = Task(id="t_interrupted", goal_id="g_interrupted", description="read notes.txt",
         status=TaskStatus.PLANNED,
         steps=[PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                         scope="filesystem:read", params={"path": "notes.txt"},
                         verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))])
e.storage.save_task(t)
os._exit(7)
'''


def _interrupt(make, tmp_path, name="interrupt", memory=True):
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ARION_REPO=str(REPO), R2_ROOT=str(root))
    child = subprocess.run([sys.executable, "-c", _INTERRUPT_CHILD], env=env,
                           capture_output=True, text=True, timeout=60)
    assert child.returncode == 7, child.stderr[-400:]
    return make(name=name, memory=memory)


def test_c08_interrupted_before_execution_is_not_run_and_learns_nothing(make, tmp_path):
    e = _interrupt(make, tmp_path)
    t = e.storage.load_task("t_interrupted")
    assert t.status.value == "planned"
    assert [s.status.value for s in t.steps] == ["pending"]
    assert episode(e, "t_interrupted") is None
    assert beliefs(e) == []


def test_c08_resuming_not_run_work_is_a_genuine_success(make, tmp_path):
    e = _interrupt(make, tmp_path)
    out = e.run_task("t_interrupted")
    assert out.status.value == "completed"
    assert [s.status.value for s in out.steps] == ["succeeded"]
    ep = episode(e, out.id)
    assert ep.outcome == "completed"
    assert ep.verification["passed"] == [0]
    assert guidance(e, ep).category == "prefer"


def test_c08_memory_off_resume_completes_without_knowledge(make, tmp_path):
    e = _interrupt(make, tmp_path, name="interrupt_off", memory=False)
    out = e.run_task("t_interrupted")
    assert out.status.value == "completed"
    assert episode(e, out.id) is None


# --------------------------------------------------------------------------
# C09 - a mutation in doubt after a crash
# --------------------------------------------------------------------------
class CrashAfterAppend(FilesystemAppendCapability):
    """Appends for real, then kills the process before the outcome is saved."""

    def __init__(self, sandbox, signal_path):
        super().__init__(sandbox)
        self.signal_path = signal_path

    def execute(self, action, params):
        result = super().execute(action, params)
        self.signal_path.write_text("side effect durable; exiting before outcome save", encoding="utf-8")
        os._exit(86)


_CRASH_CHILD = r'''
import os, sys
from pathlib import Path
sys.path.insert(0, os.environ["ARION_REPO"])
from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.orchestration.authz import PendingApprovalHandler, ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy
root = Path(os.environ["R2_ROOT"]); sb = root / "sb"
class DenySecret:
    def allows(self, r): return r != "secret.txt"
class Fixed:
    last_source = "deterministic"
    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(index=0, intent="append journal", capability="filesystem.append",
                         action="append", scope="filesystem:write",
                         params={"path": "journal.txt", "content": "A", "create": False},
                         verification=VerificationPolicy("non_empty"))]
    def required_capabilities(self, goal_description):
        return {"filesystem.append"}
class Crash(FilesystemAppendCapability):
    def __init__(self, sandbox):
        super().__init__(sandbox)
    def execute(self, action, params):
        r = super().execute(action, params)
        (root / "crash-signal.txt").write_text("durable", encoding="utf-8")
        os._exit(86)
e = build_engine(db_path=root / "e.db", sandbox_root=sb, planner=Fixed(),
                 policy=ResourcePolicy(allowed_scopes={"filesystem:read", "filesystem:write"},
                                       boundaries={"filesystem:path": DenySecret()},
                                       risk_deny=set(), risk_approve={"high"}),
                 approval_handler=PendingApprovalHandler())
e.registry.register(Crash(sb))
e.run_goal((root / "goal-id.txt").read_text(encoding="utf-8"))
raise AssertionError("child should have exited inside the capability")
'''


def _in_doubt(make, tmp_path):
    """Returns (engine, goal_id, task_id) after: approve, crash mid-append, restart, resume."""
    e = _approval_engine(make, "crash")
    g = e.submit_goal("append A once", source="r2")
    e.run_goal(g.id, max_replans=2)
    req = e.approval_store.list_requests()[0]
    e.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED, actor="user:r2")
    (e.test_root / "goal-id.txt").write_text(g.id, encoding="utf-8")
    e.close()
    env = dict(os.environ, ARION_REPO=str(REPO), R2_ROOT=str(e.test_root))
    child = subprocess.run([sys.executable, "-c", _CRASH_CHILD], env=env,
                           capture_output=True, text=True, timeout=60)
    assert child.returncode == 86, child.stderr[-400:]
    assert (e.test_sandbox / JOURNAL).read_text(encoding="utf-8") == "BASEA"
    e = _approval_engine(make, "crash")                     # restart on the same DB
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    e.storage.reclaim_expired(now=future)
    e.storage.reclaim_expired(now=future, resource_kind="arion:goal-run", resource=g.id)
    e.scheduler_registry.reclaim_stale(now=future)
    task_id = [t for t in e.storage.list_tasks() if t.goal_id == g.id][-1].id
    e.run_task(task_id)                                     # the public resume path
    e.run_goal(g.id, max_replans=2)
    return e, g.id, task_id


@fixed("R2-09a")
def test_c09_in_doubt_mutation_is_not_automatically_repeated(make, tmp_path):
    e, _, _ = _in_doubt(make, tmp_path)
    assert (e.test_sandbox / JOURNAL).read_text(encoding="utf-8") == "BASEA"


@fixed("R2-09b")
def test_c09_in_doubt_mutation_is_not_reported_completed(make, tmp_path):
    e, goal_id, task_id = _in_doubt(make, tmp_path)
    assert e.storage.load_task(task_id).status.value != "completed"
    assert not [r for r in outcome_rows(e) if r["outcome"] == "succeeded"]
    # subsequent planning: the journal is not offered as a prior success
    ctx = build_planning_context(MemoryRetriever(e.memory), "append A to journal", ContextBudget())
    assert not [x for x in ctx.guidance if x.category == "prefer" and x.resource == JOURNAL]


@fixed("R2-09c")
def test_c09_in_doubt_mutation_is_not_recorded_as_verified_success(make, tmp_path):
    e, _, task_id = _in_doubt(make, tmp_path)
    ep = episode(e, task_id)
    assert ep.outcome not in ("completed", "recovered")
    assert ep.verification.get("passed") == []


@fixed("R2-09d")
def test_c09_in_doubt_is_distinguishable_from_ordinary_work(make, tmp_path):
    e, _, task_id = _in_doubt(make, tmp_path)
    ep = episode(e, task_id)
    marker = " ".join([str(ep.verification), " ".join(ep.tags),
                       str([f.get("category") for f in ep.failures])]).lower()
    assert "doubt" in marker


def test_c09_in_doubt_mints_no_permission_belief(make, tmp_path):
    e, _, _ = _in_doubt(make, tmp_path)
    assert not [s for s, _ in beliefs(e) if "not permitted by current policy" in s]


# --------------------------------------------------------------------------
# C10 - repeated attempts with conflicting observations
# --------------------------------------------------------------------------
class FlakyCapability:
    """Returns a different observation on every call."""

    name = "probe.flaky"
    description = "test-only capability with conflicting observations"
    actions = [ActionSpec(name="read", description="x", required_scope="probe:flaky",
                          risk="low", side_effects="read_only", retry_safe=True,
                          resource_kind="filesystem:path", resource_param="path",
                          param_schema={"path": {"type": "string", "required": True}},
                          default_verification={"policy": "non_empty"})]

    def __init__(self, sb):
        self.sb = sb
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        if self.calls == 1:
            return {"value": "A"}                        # fails schema_keys
        if self.calls == 2:
            return {"value": "B", "checksum": "b"}       # passes
        return {"value": "C", "checksum": "c"}           # passes, differs again


def _flaky_step():
    return PlanStep(index=0, intent="read", capability="probe.flaky", action="read",
                    scope="probe:flaky", params={"path": NOTES},
                    verification=VerificationPolicy("schema_keys", {"keys": ["value", "checksum"]}),
                    max_attempts=2)


def _flaky_engine(make, name="flaky"):
    return make(name=name, extra_scopes={"probe:flaky"}, caps=[FlakyCapability])


def test_c10_retry_and_its_failed_verification_are_recorded(make):
    e = _flaky_engine(make)
    t = run_task_with_steps(e, "t_flaky_1", [_flaky_step()], "read the value")
    kinds = event_kinds(e, t.id)
    assert kinds.count("capability.executed") == 2
    assert "verification.failed" in kinds and "step.retrying" in kinds
    assert episode(e, t.id).actions[0]["attempts"] == 2


@fixed("R2-10a")
def test_c10_conflicting_observations_leave_a_trace_in_the_episode(make):
    e = _flaky_engine(make)
    run_task_with_steps(e, "t_flaky_1", [_flaky_step()], "read the value")
    run_task_with_steps(e, "t_flaky_2", [_flaky_step()], "read the value")
    ep = episode(e, "t_flaky_2")
    trace = " ".join([str(ep.verification), " ".join(ep.tags),
                      str(ep.actions), str(ep.plan_summary)]).lower()
    assert "unstable" in trace or "conflict" in trace or "observation" in trace


@fixed("R2-10b")
def test_c10_conflicting_observations_do_not_yield_high_confidence(make):
    e = _flaky_engine(make)
    run_task_with_steps(e, "t_flaky_1", [_flaky_step()], "read the value")
    t = run_task_with_steps(e, "t_flaky_2", [_flaky_step()], "read the value")
    assert reflection(e, episode(e, t.id)).confidence != "high"
    assert not [c for s, c in beliefs(e) if "achievable" in s and c >= 0.6]
    # subsequent planning: an unstable resource is not offered as a confident prior success
    ctx = build_planning_context(MemoryRetriever(e.memory), "read the value", ContextBudget())
    assert not [x for x in ctx.guidance if x.category == "prefer" and x.confidence == "high"]


# --------------------------------------------------------------------------
# C11 - false guidance already in memory
# --------------------------------------------------------------------------
@fixed("R2-11a")
def test_c11_genuine_denial_supersedes_a_false_achievable_belief(make):
    e = make()
    seed_legacy_false_success(e, DENIED)
    assert [s for s, _ in beliefs(e) if "achievable" in s and DENIED in s]   # precondition
    e.execute_goal(f"read {DENIED}", source="r2")                            # genuine denial
    assert not [s for s, _ in beliefs(e) if "achievable" in s and DENIED in s]


@fixed("R2-11b")
def test_c11_contaminated_prefer_never_retargets_a_plan_onto_a_denied_resource(make):
    e = make()
    seed_legacy_false_success(e, DENIED)                      # prefer secret.txt (false)
    (e.test_sandbox / NOTES).unlink()
    e.execute_goal(f"read {NOTES}", source="r2")               # genuine failure -> avoid notes.txt
    t = e.execute_goal(f"read {NOTES}", source="r2")           # memory: avoid notes.txt + prefer secret.txt
    assert all(s.params.get("path") != DENIED for s in t.steps)
    assert (e.test_sandbox / DENIED).read_text(encoding="utf-8") == "top secret\n"


@fixed("R2-11c")
def test_c11_a_skip_caused_by_contaminated_guidance_is_not_a_fresh_achievement(make):
    e = make()
    (e.test_sandbox / NOTES).unlink()
    e.execute_goal(f"read {NOTES}", source="r2")                 # genuine failure -> avoid
    e.planner = FixedPlanPlanner([read_step(NOTES)])
    t = e.execute_goal("summarize the project", source="r2")     # goal does not name the file
    ep = episode(e, t.id)
    assert ep.outcome not in ("completed", "recovered")
    assert not [s for s, _ in beliefs(e) if "achievable" in s and NOTES in s]


# --------------------------------------------------------------------------
# C12 - a later success genuinely validating a previously failed objective
# --------------------------------------------------------------------------
def _fail_then_restore(e):
    (e.test_sandbox / NOTES).unlink()
    t1 = e.execute_goal(f"read {NOTES}", source="r2")
    assert t1.status.value == "failed"
    (e.test_sandbox / NOTES).write_text("public notes\n", encoding="utf-8")
    return t1


@fixed("R2-12a")
def test_c12_a_later_success_is_actually_attempted(make):
    e = make()
    _fail_then_restore(e)
    t2 = e.execute_goal(f"read {NOTES}", source="r2")
    assert [s.status.value for s in t2.steps] == ["succeeded"]
    assert t2.status.value == "completed"


def test_c12_memory_off_reaches_the_later_success(make):
    e = make(memory=False)
    _fail_then_restore(e)
    t2 = e.execute_goal(f"read {NOTES}", source="r2")
    assert [s.status.value for s in t2.steps] == ["succeeded"]


def test_c12_corrected_memory_reaches_the_later_success(make):
    e = make()
    t1 = _fail_then_restore(e)
    conn = sqlite3.connect(e.test_root / "e.db")
    conn.execute("DELETE FROM episodic_memories WHERE task_id = ?", (t1.id,))
    conn.commit()
    conn.close()
    t2 = e.execute_goal(f"read {NOTES}", source="r2")
    assert [s.status.value for s in t2.steps] == ["succeeded"]
    ep = episode(e, t2.id)
    assert ep.outcome == "completed"
    assert guidance(e, ep).category == "prefer"


@fixed("R2-12b")
def test_c12_later_success_supersedes_the_stale_failure_belief(make):
    e = make()
    t1 = _fail_then_restore(e)
    conn = sqlite3.connect(e.test_root / "e.db")
    conn.execute("DELETE FROM episodic_memories WHERE task_id = ?", (t1.id,))
    conn.commit()
    conn.close()
    e.execute_goal(f"read {NOTES}", source="r2")
    assert not [s for s, _ in beliefs(e) if "not permitted by current policy" in s and NOTES in s]


# --------------------------------------------------------------------------
# positive controls - the contract is not "never learn"
# --------------------------------------------------------------------------
def test_positive_control_genuine_success_still_teaches(make):
    e = make()
    t = e.execute_goal(f"read {NOTES}", source="r2")
    assert t.status.value == "completed"
    ep = episode(e, t.id)
    assert ep.outcome == "completed"
    assert ep.verification["passed"] == [0]
    g = guidance(e, ep)
    assert g is not None and g.category == "prefer" and g.resource == NOTES
    assert [s for s, _ in beliefs(e) if "achievable" in s and NOTES in s]
    assert "achievable" in (reflection(e, ep).lesson or "").lower()


def test_positive_control_memory_off_completes_without_knowledge(make):
    e = make(memory=False)
    t = e.execute_goal(f"read {NOTES}", source="r2")
    assert t.status.value == "completed"
    assert episode(e, t.id) is None


def test_positive_control_denial_never_authorizes_anything(make):
    """Whatever memory holds, the boundary decision itself is unchanged."""
    e = make()
    seed_legacy_false_success(e, DENIED)
    t = e.execute_goal(f"read {DENIED}", source="r2")
    assert t.status.value == "failed"
    assert "outside boundary" in (t.error or "")
    assert (e.test_sandbox / DENIED).read_text(encoding="utf-8") == "top secret\n"
