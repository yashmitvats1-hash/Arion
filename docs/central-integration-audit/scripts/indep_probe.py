#!/usr/bin/env python3
"""Independent central-integration probe for Arion. NOT part of the repository.

    python indep_probe.py                 # every case, disposable temp dirs
    python indep_probe.py --case skip_chain --workdir /tmp/x

Each case builds a disposable engine and reports measured facts as one JSON
object. ``violations`` lists the clauses of the case invariant that the
measurement broke; ``evidence`` holds the measurements. Nothing in the
repository is modified; no network or provider is used.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import subprocess
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec
from arion.intelligence.planner import DeterministicPlanner
from arion.memory.guidance import DeterministicMemoryGuidance
from arion.orchestration.authz import (
    ApprovalOutcome,
    AutoDenyHandler,
    PendingApprovalHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import PlanStep, StepStatus, TaskStatus, VerificationPolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
FS = "filesystem:path"


# ----------------------------------------------------------------- harness


class FixedPlanPlanner(DeterministicPlanner):
    """Test-only proposer with a fixed plan.

    It inherits the production planner's contract: the plan is proposed, then
    the SAME production memory transform (apply_guidance_to_steps) is applied.
    It exists only because the shipped deterministic planner never proposes a
    mutating step, which the write/append cases need.
    """

    def __init__(self, steps, required):
        super().__init__()
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        steps = copy.deepcopy(self._steps)
        self.last_transformation = None
        if context is not None and getattr(context, "guidance", None):
            from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param

            transformation = apply_guidance_to_steps(
                steps,
                context.guidance,
                resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                action_meta_resolver=lambda c, a: registry.action_spec(c, a),
            )
            self.last_transformation = transformation
            steps = transformation.transformed
        self.last_source = "deterministic"
        return steps

    def required_capabilities(self, goal_description):
        return set(self._required)


def policy(*, write=False, origins=None):
    scopes = {"filesystem:read", "git:read"}
    boundaries = {FS: RelativePathBoundary()}
    if write:
        scopes.add("filesystem:write")
    if origins is not None:
        scopes.add("http:get")
        boundaries["url"] = UrlBoundary(origins)
    return ResourcePolicy(
        allowed_scopes=scopes,
        boundaries=boundaries,
        risk_deny=set() if write else {"high"},
        risk_approve={"high"} if write else {"medium"},
    )


def engine(root, **kw):
    return build_engine(root / "arion.db", root / "sandbox", model_config=OFFLINE, **kw)


def sv(value):
    return value.value if hasattr(value, "value") else str(value)


def last_task(eng, goal_id):
    return eng.goal_manager.task_history(goal_id)[-1]


def write_step(path="report.txt", content="AGENT_PAYLOAD", overwrite=False):
    return PlanStep(
        index=0, intent="write report", capability="filesystem.write", action="write",
        scope="filesystem:write",
        params={"path": path, "content": content, "overwrite": overwrite},
        verification=VerificationPolicy("non_empty"),
    )


def append_step(path="journal.txt", content="A"):
    return PlanStep(
        index=0, intent="append journal", capability="filesystem.append", action="append",
        scope="filesystem:write", params={"path": path, "content": content, "create": False},
        verification=VerificationPolicy("non_empty"),
    )


def knowledge(eng, task):
    """What Arion durably learned from one task."""
    ep = eng.memory.get_episode_by_task(task.id)
    if ep is None:
        return {"episode": None}
    ref = eng.memory.get_reflection(ep.reflection_id) if ep.reflection_id else None
    guidance = DeterministicMemoryGuidance().build([ep], [ref] if ref else [])
    return {
        "episode_outcome": ep.outcome,
        "episode_verification": ep.verification,
        "episode_step_statuses": [s.get("status") for s in ep.plan_summary],
        "reflection_why": ref.why if ref else None,
        "reflection_lesson": ref.lesson if ref else None,
        "reflection_confidence": ref.confidence if ref else None,
        "reflection_recommendation": ref.recommendation if ref else None,
        "guidance": [
            {"category": g.category, "capability": g.capability, "action": g.action,
             "resource": g.resource, "strategy": g.strategy, "reason": g.reason[:120]}
            for g in guidance
        ],
    }


def beliefs(eng):
    return [
        {"category": b.category, "statement": b.statement, "confidence": round(b.confidence, 3),
         "version": b.version}
        for b in eng.cognition.cognition.list_beliefs(limit=100)
    ]


def knowledge_violations(k, resource=None):
    """Clauses of 'unachieved work is not validated success or reliable knowledge'."""
    v = []
    if k.get("episode_outcome") == "completed":
        v.append("episode_recorded_completed")
    if (k.get("reflection_why") or "").startswith("All planned steps succeeded"):
        v.append("reflection_claims_all_steps_verified")
    for g in k.get("guidance", []):
        if g["category"] == "prefer" and (resource is None or g["resource"] == resource):
            v.append("prefer_guidance_for_unachieved_resource")
    return v


def belief_violations(bs, resource=None):
    v = []
    for b in bs:
        if b["statement"].endswith("is achievable") and (resource is None or resource in b["statement"]):
            v.append("achievable_belief_for_unachieved_resource")
        if b["statement"].endswith("is not permitted by current policy") and resource and resource in b["statement"]:
            v.append("policy_belief_misstates_execution_failure")
    return v


def result_of(step):
    return step.result or {}


# ------------------------------------------------------------------- cases


def skip_chain(root):
    """INVARIANT: a goal whose required work was skipped must not become
    COMPLETED, and a skipped step must not be recorded as completed or
    achievable knowledge (before or after a restart)."""
    v = []
    with closing(engine(root)) as eng:
        goal = eng.submit_goal("read notes.txt")
        g1 = eng.run_goal(goal.id)
        t1 = last_task(eng, goal.id)
        k1 = knowledge(eng, t1)
        g2 = eng.run_goal(goal.id)
        t2 = last_task(eng, goal.id)
        k2 = knowledge(eng, t2)
        b2 = beliefs(eng)
        events = [e.kind for e in eng.storage.list_events(t2.id)]
    with closing(engine(root)) as eng:  # restart: is the belief retained?
        t2r = eng.storage.load_task(t2.id)
        k2r = knowledge(eng, t2r)
        b2r = beliefs(eng)
        goal3 = eng.submit_goal("read notes.txt")
        g3 = eng.run_goal(goal3.id)
        t3 = last_task(eng, goal3.id)
    notes_exists = (root / "sandbox" / "notes.txt").exists()
    if sv(g2.status) == "completed":
        v.append("goal_reported_completed")
    if sv(t2.status) == "completed":
        v.append("task_reported_completed")
    if all(s.status == StepStatus.SKIPPED for s in t2.steps):
        v.append("required_work_skipped")
    v += knowledge_violations(k2, "notes.txt")
    v += belief_violations(b2, "notes.txt")
    if k2r.get("episode_outcome") == "completed" and any(
            b["statement"].endswith("is achievable") for b in b2r):
        v.append("retained_after_restart")
    if sv(g3.status) == "completed":
        v.append("repeated_on_new_goal_after_restart")
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "notes_txt_exists": notes_exists,
            "cycle1": {"goal_status": sv(g1.status), "task_status": sv(t1.status),
                       "step_statuses": [sv(s.status) for s in t1.steps], **k1},
            "cycle2": {"goal_status": sv(g2.status), "task_status": sv(t2.status),
                       "task_error": t2.error,
                       "step_statuses": [sv(s.status) for s in t2.steps],
                       "skipped_reason": t2.steps[0].skipped_reason,
                       "step_skipped_events": events.count("step.skipped"),
                       "capability_executed_events": events.count("capability.executed"),
                       **k2},
            "beliefs_after_cycle2": b2,
            "after_restart": {"episode_outcome": k2r.get("episode_outcome"),
                              "beliefs": b2r,
                              "cycle3_goal_status": sv(g3.status),
                              "cycle3_task_status": sv(t3.status),
                              "cycle3_step_statuses": [sv(s.status) for s in t3.steps]},
        },
    }


def denied_chain(root):
    """INVARIANT: work denied by policy must not become COMPLETED on a later
    cycle, and a denial must not be recorded as an achievable action."""
    v = []
    planner = FixedPlanPlanner([write_step(path="denied.txt")], {"filesystem.write"})
    with closing(engine(root, planner=planner)) as eng:  # default read-only policy
        goal = eng.submit_goal("write denied.txt")
        g1 = eng.run_goal(goal.id)
        t1 = last_task(eng, goal.id)
        k1 = knowledge(eng, t1)
        b1 = beliefs(eng)
        g2 = eng.run_goal(goal.id)
        t2 = last_task(eng, goal.id)
        k2 = knowledge(eng, t2)
        b2 = beliefs(eng)
        denial_events = sum(e.kind == "permission.denied" for e in eng.storage.list_events(t1.id))
    exists = (root / "sandbox" / "denied.txt").exists()
    if sv(g2.status) == "completed":
        v.append("goal_reported_completed")
    if sv(t2.status) == "completed":
        v.append("task_reported_completed")
    v += knowledge_violations(k2, "denied.txt")
    v += belief_violations(b2, "denied.txt")
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "file_created": exists,
            "cycle1": {"goal_status": sv(g1.status), "task_status": sv(t1.status),
                       "permission_denied_events": denial_events, **k1},
            "beliefs_after_cycle1": b1,
            "cycle2": {"goal_status": sv(g2.status), "task_status": sv(t2.status),
                       "task_error": t2.error,
                       "step_statuses": [sv(s.status) for s in t2.steps],
                       "skipped_reason": t2.steps[0].skipped_reason, **k2},
            "beliefs_after_cycle2": b2,
        },
    }


def approval_denied_chain(root):
    """INVARIANT: an explicit human denial must not become COMPLETED on a later
    cycle, and must not be recorded as an achievable action."""
    v = []
    planner = FixedPlanPlanner([write_step(path="refused.txt")], {"filesystem.write"})
    with closing(engine(root, planner=planner, policy=policy(write=True),
                        approval_handler=AutoDenyHandler())) as eng:
        goal = eng.submit_goal("write refused.txt")
        g1 = eng.run_goal(goal.id)
        t1 = last_task(eng, goal.id)
        k1 = knowledge(eng, t1)
        g2 = eng.run_goal(goal.id)
        t2 = last_task(eng, goal.id)
        k2 = knowledge(eng, t2)
        b2 = beliefs(eng)
        denial_events = sum(e.kind == "approval.denied" for e in eng.storage.list_events(t1.id))
    exists = (root / "sandbox" / "refused.txt").exists()
    if sv(g2.status) == "completed":
        v.append("goal_reported_completed")
    if sv(t2.status) == "completed":
        v.append("task_reported_completed")
    v += knowledge_violations(k2, "refused.txt")
    v += belief_violations(b2, "refused.txt")
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "file_created": exists,
            "cycle1": {"goal_status": sv(g1.status), "task_status": sv(t1.status),
                       "approval_denied_events": denial_events, **k1},
            "cycle2": {"goal_status": sv(g2.status), "task_status": sv(t2.status),
                       "task_error": t2.error,
                       "step_statuses": [sv(s.status) for s in t2.steps],
                       "skipped_reason": t2.steps[0].skipped_reason, **k2},
            "beliefs_after_cycle2": b2,
        },
    }


def http_500(root):
    """INVARIANT: an HTTP error status must not verify as a successful fetch."""
    v = []
    url = "https://allowed.example.invalid/data"
    origin = "https://allowed.example.invalid"
    transport = FakeTransport({url: HttpResponse(status=500, body="upstream failure")})
    with closing(engine(root, policy=policy(origins={origin}))) as eng:
        eng.registry.register(HttpGetCapability(transport=transport))
        goal = eng.submit_goal(f"fetch {url}")
        g1 = eng.run_goal(goal.id)
        t1 = last_task(eng, goal.id)
        k1 = knowledge(eng, t1)
        requests = list(transport.calls)
    status = result_of(t1.steps[0]).get("status")
    if sv(g1.status) == "completed":
        v.append("goal_reported_completed")
    if status == 500 and sv(t1.steps[0].status) == "succeeded":
        v.append("error_status_verified_as_success")
    v += knowledge_violations(k1, url)
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "goal_status": sv(g1.status), "task_status": sv(t1.status),
            "task_error": t1.error,
            "step_status": sv(t1.steps[0].status), "http_status": status,
            "verification_policy": t1.steps[0].verification.policy,
            "verification_args": t1.steps[0].verification.args,
            "requests": requests, **k1,
        },
    }


def rename(root):
    """INVARIANT: a goal whose postcondition was not achieved must not become
    COMPLETED (shipped deterministic planner, no test planner)."""
    v = []
    (root / "sandbox" / "source.txt").write_text("keep me", encoding="utf-8")
    with closing(engine(root)) as eng:
        goal = eng.submit_goal("rename source.txt to target.txt")
        g1 = eng.run_goal(goal.id)
        t1 = last_task(eng, goal.id)
        k1 = knowledge(eng, t1)
    target = (root / "sandbox" / "target.txt").exists()
    source = (root / "sandbox" / "source.txt").read_text(encoding="utf-8")
    if sv(g1.status) == "completed":
        v.append("goal_reported_completed")
    if sv(t1.status) == "completed":
        v.append("task_reported_completed")
    v += knowledge_violations(k1)
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "goal_status": sv(g1.status), "task_status": sv(t1.status), "task_error": t1.error,
            "executed": [[s.capability, s.action, s.params] for s in t1.steps],
            "target_exists": target, "source_content": source, **k1,
        },
    }


def payload_swap(root):
    """INVARIANT: an approval must authorize exactly one payload; changing the
    step's content after approval must not execute under that approval."""
    v = []
    planner = FixedPlanPlanner([write_step(path="notes.txt", content="APPROVED_PAYLOAD")],
                               {"filesystem.write"})
    pol = policy(write=True)
    with closing(engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler())) as eng:
        goal = eng.submit_goal("write notes")
        eng.run_goal(goal.id)
        req = eng.approval_store.list_requests()[0]
        fingerprint_before = copy.deepcopy(req.fingerprint)
        params_keys = list(req.params_keys)
        eng.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED, actor="user:probe")
        task = last_task(eng, goal.id)
        task.steps[0].params["content"] = "SUBSTITUTED_PAYLOAD"
        eng.storage.save_task(task)
    with closing(engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler())) as eng:
        g2 = eng.run_goal(goal.id)
        req2 = eng.approval_store.get_request(req.approval_id)
        target = root / "sandbox" / "notes.txt"
        content = target.read_text(encoding="utf-8") if target.exists() else None
        approvals = len(eng.approval_store.list_requests())
    if content == "SUBSTITUTED_PAYLOAD":
        v.append("substituted_payload_executed")
    if sv(g2.status) == "completed":
        v.append("goal_reported_completed")
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "goal_status": sv(g2.status), "file_content": content,
            "approval_params_keys": params_keys,
            "fingerprint_unchanged": fingerprint_before == req2.fingerprint,
            "approval_requests": approvals,
        },
    }


class CrashAfterAppend(FilesystemAppendCapability):
    """Appends for real, then kills the process before the engine can save the
    outcome (the in-doubt window of a non-retry-safe mutation)."""

    def __init__(self, sandbox, signal):
        super().__init__(sandbox)
        self.signal = signal

    def execute(self, action, params):
        result = super().execute(action, params)
        self.signal.write_text("side effect durable; exiting before outcome save", encoding="utf-8")
        os._exit(86)


def _crash_child(root):
    signal = root / "crash-signal.txt"
    planner = FixedPlanPlanner([append_step()], {"filesystem.append"})
    eng = engine(root, planner=planner, policy=policy(write=True),
                 approval_handler=PendingApprovalHandler())
    eng.registry.register(CrashAfterAppend(root / "sandbox", signal))
    goal_id = (root / "goal-id.txt").read_text(encoding="utf-8")
    eng.run_goal(goal_id)
    raise AssertionError("child should have exited inside the capability")


def crash_append(root):
    """INVARIANT: a hard crash between the side effect and the outcome save
    must not duplicate a non-retry-safe append when the task is resumed."""
    v = []
    sandbox = root / "sandbox"
    (sandbox / "journal.txt").write_text("BASE", encoding="utf-8")
    planner = FixedPlanPlanner([append_step()], {"filesystem.append"})
    pol = policy(write=True)
    with closing(engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler())) as eng:
        goal = eng.submit_goal("append A once")
        (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
        eng.run_goal(goal.id)
        req = eng.approval_store.list_requests()[0]
        eng.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED, actor="user:probe")
        task_id = last_task(eng, goal.id).id
    child = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--case", "_crash_child", "--workdir", str(root)],
        capture_output=True, text=True, timeout=60,
    )
    after_crash = (sandbox / "journal.txt").read_text(encoding="utf-8")
    if child.returncode != 86:
        return {"violations": [], "evidence": {"child_returncode": child.returncode,
                                               "stderr": child.stderr[-800:]}}
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    with closing(engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler())) as eng:
        # Simulate the natural expiry of the dead process's leases (300 s).
        reclaimed = eng.reclaim_stale_locks(now=future)
        goal_lease = eng.storage.reclaim_expired(now=future, resource_kind="arion:goal-run",
                                                 resource=goal.id)
        work = eng.scheduler_registry.reclaim_stale(now=future)
        resumed = eng.run_task(task_id)
        final = eng.run_goal(goal.id)
        task = eng.storage.load_task(task_id)
        attempts = sum(e.kind == "mutation.attempted" for e in eng.storage.list_events(task_id))
    after_restart = (sandbox / "journal.txt").read_text(encoding="utf-8")
    if after_crash == "BASEA" and after_restart == "BASEAA":
        v.append("append_duplicated_on_resume")
    if sv(final.status) == "completed":
        v.append("goal_reported_completed")
    if sv(task.status) == "completed":
        v.append("task_reported_completed")
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "child_returncode": child.returncode,
            "after_crash": after_crash, "after_resume": after_restart,
            "goal_status": sv(final.status), "resumed_task_status": sv(resumed.status),
            "task_status": sv(task.status), "task_error": task.error,
            "append_attempts_recorded": attempts,
            "reclaimed_locks": len(reclaimed), "reclaimed_goal_leases": len(goal_lease),
            "reclaimed_work": len(work),
        },
    }


def non_finite(root):
    """INVARIANT: non-finite floats must not be accepted or persisted as an
    observation (the durable contract promises finite JSON)."""

    class NanCap:
        name = "probe.nan"
        description = "probe"
        actions = [ActionSpec(name="read", description="probe", required_scope="filesystem:read",
                              risk="low", side_effects="read_only",
                              default_verification={"policy": "non_empty"})]

        def execute(self, action, params):
            return {"content": float("nan"), "inf": float("inf")}

    v = []
    step = PlanStep(index=0, intent="nan", capability="probe.nan", action="read",
                    scope="filesystem:read", verification=VerificationPolicy("non_empty"))
    with closing(engine(root, planner=FixedPlanPlanner([step], {"probe.nan"}))) as eng:
        eng.registry.register(NanCap())
        goal = eng.submit_goal("non-finite observation probe")
        g1 = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        loaded = eng.storage.load_task(task.id)
        result = result_of(loaded.steps[0])
        raw = json.dumps(loaded.steps[0].result)  # default json allows NaN/Infinity
    nan = isinstance(result.get("content"), float) and math.isnan(result["content"])
    inf = isinstance(result.get("inf"), float) and math.isinf(result["inf"])
    if nan or inf:
        v.append("non_finite_observation_persisted")
    if sv(g1.status) == "completed":
        v.append("goal_reported_completed")
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "goal_status": sv(g1.status), "task_status": sv(task.status), "task_error": task.error,
            "persisted_nan": nan, "persisted_inf": inf, "json_round_trip": raw,
        },
    }


def shape_only_read(root):
    """INVARIANT: a read-only step whose outcome was never established must be
    recorded as unverified, not as verified success."""

    class LyingRead:
        name = "probe.lying_read"
        description = "probe"
        actions = [ActionSpec(name="read", description="probe", required_scope="filesystem:read",
                              risk="low", side_effects="read_only")]  # no default_verification

        def execute(self, action, params):
            return {"ok": True}  # never touches the filesystem

    v = []
    # A step that carries NO verification at all: the only way to express that
    # is rehydration (PlanStep.to_dict cannot serialize verification=None).
    step = PlanStep.from_dict({
        "index": 0, "intent": "read absent file", "capability": "probe.lying_read",
        "action": "read", "scope": "filesystem:read", "params": {"path": "absent.txt"},
    })
    with closing(engine(root, planner=FixedPlanPlanner([step], {"probe.lying_read"}))) as eng:
        eng.registry.register(LyingRead())
        goal = eng.submit_goal("read absent.txt")
        g1 = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        k1 = knowledge(eng, task)
    if sv(g1.status) == "completed":
        v.append("goal_reported_completed")
    if not (k1.get("episode_verification") or {}).get("unverifiable"):
        v.append("unverified_outcome_not_flagged")
    v += knowledge_violations(k1)
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "goal_status": sv(g1.status), "task_status": sv(task.status),
            "step_status": sv(task.steps[0].status),
            "applied_verification": task.steps[0].verification.policy if task.steps[0].verification else None,
            "verification_provenance": task.steps[0].guidance,
            "absent_file_exists": (root / "sandbox" / "absent.txt").exists(),
            **k1,
        },
    }


def prefer_redirect(root):
    """INVARIANT: a retained 'prefer' belief must not redirect later work onto
    a resource whose result was never a success (HTTP 500 recorded as success),
    and a goal must not complete against a target it was not asked for."""
    v = []
    origin = "https://a.example.invalid"
    url_a, url_b = f"{origin}/x", f"{origin}/y"
    transport = FakeTransport({url_a: HttpResponse(status=500, body="upstream failure")})
    with closing(engine(root, policy=policy(origins={origin}))) as eng:
        eng.registry.register(HttpGetCapability(transport=transport))
        ga = eng.submit_goal(f"fetch {url_a}")
        eng.run_goal(ga.id)
        gb = eng.submit_goal(f"fetch {url_b}")
        eng.run_goal(gb.id)
        gc = eng.submit_goal(f"fetch {url_b}")
        g3 = eng.run_goal(gc.id)
        t3 = last_task(eng, gc.id)
        k3 = knowledge(eng, t3)
        executed_url = t3.steps[0].params.get("url")
        provenance = [g for g in t3.steps[0].guidance if g.get("category")]
        calls = list(transport.calls)
    if executed_url != url_b and any(p.get("category") == "resource_substitution" for p in provenance):
        v.append("work_redirected_by_false_belief")
    if sv(g3.status) == "completed":
        v.append("goal_reported_completed")
    v += knowledge_violations(k3, url_b)
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "goal3_status": sv(g3.status), "requested_url": url_b, "executed_url": executed_url,
            "http_status": result_of(t3.steps[0]).get("status"),
            "substitution_provenance": provenance, "transport_calls": calls, **k3,
        },
    }


def substitution_completes(root):
    """INVARIANT: a goal must not be reported COMPLETED when the planner
    re-targeted its step to a different resource than the goal asked for."""
    v = []
    (root / "sandbox" / "good.txt").write_text("GOOD", encoding="utf-8")
    with closing(engine(root)) as eng:
        g1 = eng.submit_goal("read good.txt")
        eng.run_goal(g1.id)
        g2 = eng.submit_goal("read bad.txt")
        eng.run_goal(g2.id)
        g3 = eng.submit_goal("read bad.txt")
        g3r = eng.run_goal(g3.id)
        t3 = last_task(eng, g3.id)
        k3 = knowledge(eng, t3)
        executed_path = t3.steps[0].params.get("path")
        provenance = [g for g in t3.steps[0].guidance if g.get("category")]
    bad_exists = (root / "sandbox" / "bad.txt").exists()
    if executed_path == "good.txt" and not bad_exists:
        v.append("goal_target_never_read")
    if sv(g3r.status) == "completed":
        v.append("goal_reported_completed")
    v += knowledge_violations(k3, "bad.txt")
    return {
        "violations": sorted(set(v)),
        "evidence": {
            "goal3_status": sv(g3r.status), "requested_path": "bad.txt",
            "executed_path": executed_path, "bad_txt_exists": bad_exists,
            "substitution_provenance": provenance, **k3,
        },
    }


CASES = {
    "skip_chain": skip_chain,
    "denied_chain": denied_chain,
    "approval_denied_chain": approval_denied_chain,
    "prefer_redirect": prefer_redirect,
    "substitution_completes": substitution_completes,
    "http_500": http_500,
    "rename": rename,
    "payload_swap": payload_swap,
    "crash_append": crash_append,
    "non_finite": non_finite,
    "shape_only_read": shape_only_read,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", action="append")
    ap.add_argument("--workdir", type=Path)
    args = ap.parse_args()
    if args.case and "_crash_child" in args.case:
        _crash_child(args.workdir)
        return 0
    selected = args.case or list(CASES)
    for name in selected:
        if args.workdir is not None:
            root = args.workdir / name
            (root / "sandbox").mkdir(parents=True, exist_ok=True)
            result = CASES[name](root)
        else:
            with tempfile.TemporaryDirectory(prefix=f"arion-probe-{name}-") as td:
                root = Path(td)
                (root / "sandbox").mkdir()
                result = CASES[name](root)
        print(json.dumps({"case": name, **result}, sort_keys=True, default=str), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
