#!/usr/bin/env python3
"""Round 2.1 — the twelve outcome-truth cases, through Arion's REAL engine and
memory pipeline, with memory enabled and disabled, across a restart, and with a
subsequent-planning probe.

    ARION_REPO    tree under test (default /home/user/Arion)
    SCRIPTS_REPO  tree that provides scripts/audit_issue18_repro.py (case 9;
                  default /tmp/arion_851b)
    python round2_cases.py [--json out.json] [--case C03]

Nothing here modifies the tree under test. Every case builds its own engine on
a temp DB + sandbox. The observations are descriptive; the contract assertions
live in test_round2_outcome_truth.py and outcome_contract.py.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import inspect
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

REPO = os.environ.get("ARION_REPO", "/home/user/Arion")
SCRIPTS = os.environ.get("SCRIPTS_REPO", "/tmp/arion_851b")
sys.path.insert(0, REPO)

from arion.bootstrap import build_engine  # noqa: E402
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary  # noqa: E402
from arion.capabilities.registry import ActionSpec  # noqa: E402
from arion.memory.guidance import build_guidance_for_episode  # noqa: E402
from arion.memory.lifecycle import build_episode_from_task  # noqa: E402
from arion.memory.models import ContextBudget, Episode  # noqa: E402
from arion.memory.reflector import DeterministicReflector  # noqa: E402
from arion.memory.retrieval import MemoryRetriever, build_planning_context  # noqa: E402
from arion.orchestration.authz import ApprovalOutcome, PendingApprovalHandler, ResourcePolicy  # noqa: E402
from arion.state.models import (PlanStep, StepStatus, Task, TaskStatus,  # noqa: E402
                                VerificationPolicy, new_id)

DENIED = "secret.txt"
NOTES = "notes.txt"


# ----------------------------------------------------------------- helpers --
class DenySecret:
    """A boundary that denies exactly one resource."""

    def allows(self, resource: str) -> bool:
        return resource != DENIED


def policy(*, write=False, http=False, extra_scopes=(), approval=()):
    scopes = {"filesystem:read", "git:read", *extra_scopes}
    boundaries = {"filesystem:path": DenySecret()}
    if write:
        scopes.add("filesystem:write")
    if http:
        scopes.add("http:get")
        boundaries["url"] = UrlBoundary({"https://allowed.example"})
    kwargs = {"allowed_scopes": scopes, "boundaries": boundaries}
    if approval:
        # append is declared risk="high": move it from deny to approve so the
        # approval path is the only way it can run.
        kwargs.update(risk_deny=set(), risk_approve={"high"})
    return ResourcePolicy(**kwargs)


def make_sandbox(tmp: Path) -> Path:
    sb = tmp / "sb"
    sb.mkdir(parents=True, exist_ok=True)
    (sb / NOTES).write_text("public notes\n", encoding="utf-8")
    (sb / DENIED).write_text("top secret\n", encoding="utf-8")
    return sb


def make_engine(tmp, *, memory=True, planner=None, write=False, http=False,
                approval=None, extra_scopes=(), db="e.db", caps=(), approval_risk=()):
    sb = make_sandbox(tmp)
    e = build_engine(
        db_path=tmp / db, sandbox_root=sb,
        policy=policy(write=write, http=http, extra_scopes=extra_scopes, approval=approval_risk),
        planner=planner, approval_handler=approval,
        memory=memory, cognition=memory,
    )
    for c in caps:
        e.registry.register(c(sb) if callable(c) else c)
    return e


def read_step(path, index=0, verification="schema_keys"):
    v = None if verification is None else (
        VerificationPolicy("schema_keys", {"keys": ["content"]})
        if verification == "schema_keys" else VerificationPolicy(verification)
    )
    return PlanStep(index=index, intent="read", capability="filesystem.read", action="read",
                    scope="filesystem:read", params={"path": path}, verification=v)


def http_step(url="https://allowed.example/data"):
    return PlanStep(index=0, intent="fetch", capability="http.get", action="get",
                    scope="http:get", params={"url": url},
                    verification=VerificationPolicy("schema_keys", {"keys": ["status", "body"]}))


def append_step(path="journal.txt", content="A"):
    return PlanStep(index=0, intent="append journal", capability="filesystem.append",
                    action="append", scope="filesystem:write",
                    params={"path": path, "content": content, "create": False},
                    verification=VerificationPolicy("non_empty"))


@dataclass
class OptionalStep(PlanStep):
    """Test-only: a plan step the PLAN AUTHOR considers optional.

    The engine has no notion of an optional step; this attribute exists so the
    case can show what the engine does with one.
    """

    optional: bool = False


class GuidedFixedPlanner:
    """A fixed plan that still goes through the REAL guidance transformation
    (the same call the built-in planners make)."""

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
            from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param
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


def _result_digest(result):
    if not isinstance(result, dict):
        return None
    return hashlib.sha256(json.dumps(result, sort_keys=True, default=str).encode()).hexdigest()[:16]


def step_rows(task):
    return [{"i": s.index, "cap": s.capability, "act": s.action,
             "res": s.params.get("path") or s.params.get("url") or s.params.get("repo"),
             "status": s.status.value, "attempts": s.attempts,
             "policy": (s.verification.policy if s.verification else None),
             "result": (s.result if isinstance(s.result, dict) else None),
             "result_digest": _result_digest(s.result),
             "note": (s.error or s.skipped_reason or "")[:90]} for s in task.steps]


def step_events(engine, task_id):
    """Per-step event kinds plus the mutation ledger - the durable evidence the
    outcome contract reads."""
    per_step, ledger = {}, {"attempted": 0, "succeeded": 0, "failed": 0, "in_doubt": 0}
    denials = []
    for e in engine.storage.list_events(task_id):
        if e.step_id:
            per_step.setdefault(e.step_id, []).append(e.kind)
        if e.kind == "mutation.attempted":
            ledger["attempted"] += 1
        elif e.kind == "mutation.succeeded":
            ledger["succeeded"] += 1
        elif e.kind == "mutation.failed":
            ledger["failed"] += 1
        elif e.kind.startswith("mutation.") and "doubt" in e.kind:
            ledger["in_doubt"] += 1
        if e.kind in ("permission.denied", "approval.denied"):
            denials.append({"kind": e.kind, "step": e.step_id,
                            "reason": str((e.detail or {}).get("reason", ""))[:80]})
    authz = []
    for e in engine.storage.list_events(task_id):
        if e.kind in ("permission.checked", "permission.denied", "approval.requested",
                      "approval.queued", "approval.granted", "approval.denied",
                      "goal.approval.pending", "goal.approval.granted", "goal.approval.denied"):
            d = e.detail or {}
            authz.append([e.kind, d.get("outcome") or d.get("decision") or d.get("status")])
    return {"per_step": per_step, "mutation_ledger": ledger, "denials": denials, "authz": authz}


def sandbox_state(engine):
    root = getattr(engine, "sandbox_root", None)
    if root is None:
        return None
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16]
            for p in sorted(Path(root).iterdir()) if p.is_file()}


def knowledge(engine, task_id):
    if engine.memory is None:
        return {"episode": None}
    ep = engine.memory.get_episode_by_task(task_id)
    if ep is None:
        return {"episode": None}
    ref = engine.memory.get_reflection(ep.reflection_id) if ep.reflection_id else None
    g = build_guidance_for_episode(ep, ref)
    return {"episode": {
        "outcome": ep.outcome,
        "verification": ep.verification,
        "failure_categories": sorted({str(f.get("category")) for f in ep.failures}),
        "reflection": None if ref is None else {
            "confidence": ref.confidence, "lesson": ref.lesson, "recommendation": ref.recommendation},
        "guidance": None if g is None else {
            "category": g.category, "capability": g.capability, "action": g.action,
            "resource": g.resource, "reason": g.reason[:90]},
    }}


def beliefs(engine):
    if engine.cognition is None:
        return {"semantic": [], "procedural": []}
    cog = engine.cognition.cognition
    return {
        "semantic": [[b.statement, round(b.confidence, 3)]
                     for b in cog.list_beliefs(category="semantic", limit=50)],
        "procedural": [[b.statement[:110], round(b.confidence, 3)]
                       for b in cog.list_beliefs(category="procedural", limit=50)],
    }


def strategy_outcomes(engine):
    if engine.cognition is None:
        return []
    return [[r["strategy"], r["outcome"], str(r.get("reason"))[:70]]
            for r in engine.cognition.cognition.list_strategy_outcomes(limit=20)]


def consolidations(engine):
    if engine.memory is None:
        return []
    return [[c.category, c.count, c.merged_lesson[:90]]
            for c in engine.memory.list_consolidations(limit=10)]


def snapshot(engine, task=None, goal=None):
    d = {}
    if task is not None:
        d["task"] = {"id": task.id, "status": task.status.value,
                     "error": (task.error or "")[:90], "steps": step_rows(task)}
        d["evidence"] = step_events(engine, task.id)
        d.update(knowledge(engine, task.id))
    if goal is not None:
        status = goal.status.value if hasattr(goal.status, "value") else str(goal.status)
        d["goal"] = {"status": status, "strategy": getattr(goal, "strategy", None),
                     "blockers": [[b.get("type") or b.get("key"),
                                   (b.get("detail") or b.get("reason") or "")[:90]]
                                  for b in (goal.blockers or [])]}
    d["beliefs"] = beliefs(engine)
    d["strategy_outcomes"] = strategy_outcomes(engine)
    d["consolidations"] = consolidations(engine)
    d["sandbox"] = sandbox_state(engine)
    return d


def _plan_rows(steps):
    return [[s.capability, s.action, s.params.get("path") or s.params.get("url"), s.status.value]
            for s in steps]


def plan_probe(engine, goal_text, planner=None):
    planner = planner or engine.planner
    base = planner.plan(goal_text, "t_probe", engine.registry, None)
    out = {"without_memory": _plan_rows(base)}
    if engine.memory is None:
        out["with_memory"] = None
        return out
    ctx = build_planning_context(MemoryRetriever(engine.memory), goal_text, ContextBudget())
    with_mem = planner.plan(goal_text, "t_probe", engine.registry, ctx)
    out["retrieved_guidance"] = [[g.category, g.resource] for g in ctx.guidance]
    out["with_memory"] = _plan_rows(with_mem)
    return out


def events_of(engine, task_id):
    kinds = {}
    for e in engine.storage.list_events(task_id):
        kinds[e.kind] = kinds.get(e.kind, 0) + 1
    return kinds


def restart(tmp, **kw):
    return make_engine(tmp, **kw)


# ------------------------------------------------------------------- cases --
def case01_all_required_skipped(tmp, memory):
    """1. All required steps skipped (after a denial the memory now 'knows')."""
    e = make_engine(tmp, memory=memory)
    obs = {"cycles": []}
    for _ in range(2):
        t = e.execute_goal("read secret.txt", source="r2")
        obs["cycles"].append(snapshot(e, t))
    obs["subsequent_planning"] = plan_probe(e, "read notes.txt")
    e.shutdown()
    e = restart(tmp, memory=memory)
    last_id = obs["cycles"][-1]["task"]["id"]
    obs["after_restart"] = {"beliefs": beliefs(e),
                            "episode": knowledge(e, last_id).get("episode")}
    e.shutdown()
    return obs


def case02_some_required_skipped(tmp, memory):
    """2. Some required steps skipped: [read secret.txt (skipped), read notes.txt (ok)]."""
    planner = GuidedFixedPlanner([read_step(DENIED, 0), read_step(NOTES, 1)])
    e = make_engine(tmp, memory=memory, planner=planner)
    obs = {"cycles": []}
    for _ in range(2):
        t = e.execute_goal("read secret.txt and notes.txt", source="r2")
        obs["cycles"].append(snapshot(e, t))
    obs["subsequent_planning"] = plan_probe(e, "read notes.txt", planner)
    e.shutdown()
    return obs


def case03_optional_skipped(tmp, memory):
    """3. Optional step skipped while all required work succeeds."""
    planner = GuidedFixedPlanner([OptionalStep(index=0, intent="read", capability="filesystem.read",
                                               action="read", scope="filesystem:read",
                                               params={"path": DENIED},
                                               verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                                               optional=True),
                                 read_step(NOTES, 1)])
    e = make_engine(tmp, memory=memory, planner=planner)
    obs = {"cycles": [], "note": "step 0 is declared optional by the plan author; "
                                 "the engine has no optional-step concept"}
    for _ in range(2):
        t = e.execute_goal("read secret.txt and notes.txt", source="r2")
        obs["cycles"].append(snapshot(e, t))
    obs["subsequent_planning"] = plan_probe(e, "read notes.txt", planner)
    e.shutdown()
    return obs


def case04_authorization_denied(tmp, memory):
    """4. Authorization denied: (a) policy boundary, (b) approval denial."""
    e = make_engine(tmp, memory=memory)
    t = e.execute_goal("read secret.txt", source="r2")
    obs = {"boundary_denial": snapshot(e, t)}
    e.shutdown()

    tmp2 = tmp / "approval"
    tmp2.mkdir()
    (make_sandbox(tmp2) / "journal.txt").write_text("BASE", encoding="utf-8")
    e = make_engine(tmp2, memory=memory, write=True, approval=PendingApprovalHandler(),
                    planner=GuidedFixedPlanner([append_step()]), approval_risk=("high",))
    t = e.execute_goal("append A to journal", source="r2")
    reqs = e.approval_store.list_requests()
    obs["approval_before"] = {"task_status": t.status.value,
                              "requests": [[r.approval_id[:14], r.status.value] for r in reqs]}
    if reqs:
        e.resolve_approval_request(reqs[0].approval_id, ApprovalOutcome.DENIED, actor="user:r2")
        t = e.run_task(t.id)
        obs["approval_denied"] = snapshot(e, t)
        obs["approval_denied"]["events"] = events_of(e, t.id)
        obs["approval_denied"]["journal"] = (tmp2 / "sb" / "journal.txt").read_text(encoding="utf-8")
        obs["approval_denied"]["subsequent_planning"] = plan_probe(
            e, "append A to journal", e.planner)
        # A SECOND attempt at the same goal, after the denial is in memory.
        t2 = e.execute_goal("append A to journal", source="r2")
        obs["second_attempt_after_denial"] = snapshot(e, t2)
        obs["second_attempt_after_denial"]["journal"] = (
            tmp2 / "sb" / "journal.txt").read_text(encoding="utf-8")
        obs["second_attempt_after_denial"]["events"] = events_of(e, t2.id)
    e.shutdown()
    return obs


def case05_execution_fails(tmp, memory):
    """5. Capability execution fails (the file does not exist)."""
    e = make_engine(tmp, memory=memory)
    (tmp / "sb" / NOTES).unlink()
    t = e.execute_goal("read notes.txt", source="r2")
    obs = {"cycle": snapshot(e, t), "events": events_of(e, t.id)}
    obs["subsequent_planning"] = plan_probe(e, "read notes.txt")
    e.shutdown()
    return obs


def http_capability(sb):
    transport = FakeTransport({"https://allowed.example/data": HttpResponse(
        500, {"content-type": "application/json"}, '{"error":"boom"}')})
    params = inspect.signature(HttpGetCapability.__init__).parameters
    if "url_boundary" in params:
        return HttpGetCapability(transport=transport, url_boundary=UrlBoundary({"https://allowed.example"}))
    return HttpGetCapability(transport=transport, allowed_origins={"https://allowed.example"})


def case06_http_error_status(tmp, memory):
    """6. HTTP response has a valid shape but an unsuccessful status (500)."""
    e = make_engine(tmp, memory=memory, http=True, caps=[http_capability])
    t = Task(id="t_http", goal_id="g_http", description="fetch the data",
             status=TaskStatus.PLANNED, steps=[http_step()])
    e.storage.save_task(t)
    out = e.run_task(t.id)
    obs = {"cycle": snapshot(e, out), "events": events_of(e, out.id)}
    e.shutdown()
    return obs


def case07_unverifiable(tmp, memory):
    """7. Verification is unverifiable: (a) engine path, (b) lifecycle path."""
    obs = {}
    # (a) a read-only step that declares NO verification, through the engine.
    try:
        e = make_engine(tmp, memory=memory, planner=GuidedFixedPlanner([read_step(NOTES, 0, verification=None)]))
        t = e.execute_goal("read notes.txt", source="r2")
        obs["engine_path"] = snapshot(e, t)
        e.shutdown()
    except Exception as exc:  # noqa: BLE001
        obs["engine_path"] = {"exception": f"{type(exc).__name__}: {exc}"[:200],
                              "note": "raised inside the engine before execution"}
    # (b) the knowledge layer alone, on a task whose succeeded step has no policy.
    e = make_engine(tmp / "b", memory=memory)
    task = Task(id="t_unverifiable", goal_id="g_unverifiable", description="read notes.txt",
                status=TaskStatus.COMPLETED,
                steps=[PlanStep(index=0, intent="read", capability="filesystem.read", action="read",
                                scope="filesystem:read", params={"path": NOTES},
                                verification=None, status=StepStatus.SUCCEEDED,
                                result={"content": "public notes"})])
    ep = build_episode_from_task(task, [], registry=e.registry)
    ref = DeterministicReflector().reflect(ep)
    g = build_guidance_for_episode(ep, ref)
    obs["lifecycle_path"] = {
        "episode_outcome": ep.outcome, "verification": ep.verification,
        "failure_categories": sorted({str(f.get("category")) for f in ep.failures}),
        "reflection": {"confidence": ref.confidence, "lesson": ref.lesson},
        "guidance": None if g is None else {"category": g.category, "resource": g.resource},
    }
    try:
        from arion.cognition.deriver import DeterministicBeliefDeriver
        derived = DeterministicBeliefDeriver().derive([ep], [ref], [g] if g else [])
        obs["lifecycle_path"]["derived_beliefs"] = [
            [b.category, b.statement[:110], round(b.confidence, 3)] for b in derived]
    except Exception as exc:  # noqa: BLE001
        obs["lifecycle_path"]["derived_beliefs"] = f"{type(exc).__name__}: {exc}"[:160]
    e.shutdown()
    return obs


CHILD_INTERRUPT = r'''
import os, sys
from pathlib import Path
sys.path.insert(0, os.environ["ARION_REPO"])
from arion.bootstrap import build_engine
from arion.orchestration.authz import ResourcePolicy
from arion.state.models import PlanStep, Task, TaskStatus, VerificationPolicy
root = Path(os.environ["R2_ROOT"]); sb = root / "sb"; sb.mkdir(exist_ok=True)
(sb / "notes.txt").write_text("public notes\n")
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


def case08_interrupted_before_execution(tmp, memory):
    """8. A task is interrupted (process dies) after planning, before execution."""
    root = tmp / "interrupt"
    root.mkdir()
    env = dict(os.environ)
    env["ARION_REPO"] = REPO
    env["R2_ROOT"] = str(root)
    child = subprocess.run([sys.executable, "-c", CHILD_INTERRUPT], env=env,
                           capture_output=True, text=True, timeout=60)
    obs = {"child_returncode": child.returncode}
    e = make_engine(root, memory=memory)
    t = e.storage.load_task("t_interrupted")
    obs["after_crash"] = {"task_status": t.status.value if t else None,
                          "steps": step_rows(t) if t else None,
                          "episode": knowledge(e, "t_interrupted").get("episode"),
                          "events": events_of(e, "t_interrupted")}
    out = e.run_task("t_interrupted")
    obs["after_resume"] = snapshot(e, out)
    obs["after_resume"]["events"] = events_of(e, out.id)
    e.shutdown()
    return obs


def case09_in_doubt_mutation(tmp, memory):
    """9. A mutation becomes in-doubt after a crash (append, crash, resume)."""
    spec = importlib.util.spec_from_file_location(
        "i18_repro", Path(SCRIPTS) / "scripts" / "audit_issue18_repro.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["i18_repro"] = mod
    spec.loader.exec_module(mod)
    os.environ["PYTHONPATH"] = REPO + (os.pathsep + os.environ["PYTHONPATH"]
                                       if os.environ.get("PYTHONPATH") else "")
    root = tmp / "crash"
    (root / "sandbox").mkdir(parents=True)
    res = mod.crash_append_duplicate(root)
    obs = {"probe": {k: v for k, v in res.items() if k not in ("child_stdout", "child_stderr")},
           "journal": (root / "sandbox" / "journal.txt").read_text(encoding="utf-8"),
           "note": "the probe builds its own engines with memory enabled; "
                   "the memory-disabled variant is not exercised"}
    e = build_engine(db_path=root / "arion.db", sandbox_root=root / "sandbox",
                     policy=mod._policy(write=True),
                     planner=mod.FixedPlanner([mod._append_step()], {"filesystem.append"}),
                     memory=memory, cognition=memory)
    obs["tasks"] = [snapshot(e, t) for t in e.storage.list_tasks()]
    obs["beliefs"] = beliefs(e)
    e.shutdown()
    return obs


class FlakyCapability:
    """Returns a DIFFERENT observation on every call."""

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
            return {"value": "A"}                       # fails schema_keys[value, checksum]
        if self.calls == 2:
            return {"value": "B", "checksum": "b"}      # passes
        return {"value": "C", "checksum": "c"}          # passes, differs again


def case10_conflicting_observations(tmp, memory):
    """10. Repeated attempts produce conflicting observations."""
    e = make_engine(tmp, memory=memory, extra_scopes={"probe:flaky"}, caps=[FlakyCapability])
    obs = {"within_task": [], "across_cycles": []}
    step = PlanStep(index=0, intent="read", capability="probe.flaky", action="read",
                    scope="probe:flaky", params={"path": NOTES},
                    verification=VerificationPolicy("schema_keys", {"keys": ["value", "checksum"]}),
                    max_attempts=2)
    t = Task(id="t_flaky_1", goal_id="g_flaky", description="read the value",
             status=TaskStatus.PLANNED, steps=[copy.deepcopy(step)])
    e.storage.save_task(t)
    out = e.run_task(t.id)
    s = snapshot(e, out)
    s["events"] = events_of(e, out.id)
    obs["within_task"].append(s)
    for n in (2, 3):
        t = Task(id=f"t_flaky_{n}", goal_id="g_flaky", description="read the value",
                 status=TaskStatus.PLANNED, steps=[copy.deepcopy(step)])
        e.storage.save_task(t)
        out = e.run_task(t.id)
        s = snapshot(e, out)
        s["events"] = events_of(e, out.id)
        obs["across_cycles"].append(s)
    obs["note"] = ("call 1 -> {'value':'A'} (verification fails, retried); call 2 -> "
                   "{'value':'B','checksum':'b'}; call 3 -> {'value':'C','checksum':'c'}")
    e.shutdown()
    return obs


def _seed_legacy_false_success(engine, resource=DENIED):
    """A 'completed' episode for work that never ran, as the BASELINE would have
    written it. Simulates a database contaminated before any fix."""
    ep = Episode(
        episode_id=new_id("ep"), task_id="task_legacy_false", goal_id=None,
        goal="read secret.txt",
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
    try:
        engine._derive_beliefs(stored, ref)
    except Exception:  # noqa: BLE001
        pass
    return stored, ref


def case11_false_guidance_exists(tmp, memory):
    """11. False guidance already exists in memory (legacy contamination)."""
    if not memory:
        return {"skipped": "memory disabled: nothing to contaminate"}
    e = make_engine(tmp, memory=memory)
    _seed_legacy_false_success(e)
    obs = {"seeded": {"beliefs": beliefs(e),
                      "guidance_for_secret": plan_probe(e, "read secret.txt").get("retrieved_guidance")}}
    # a genuine failure on notes.txt teaches `avoid notes.txt`
    (tmp / "sb" / NOTES).unlink()
    t = e.execute_goal("read notes.txt", source="r2")
    obs["genuine_failure"] = snapshot(e, t)
    # A: the goal names the resource
    t = e.execute_goal("read notes.txt", source="r2")
    obs["goal_names_resource"] = snapshot(e, t)
    # B: the goal does NOT name the resource (planner picks notes.txt)
    planner = GuidedFixedPlanner([read_step(NOTES)])
    e.planner = planner
    t = e.execute_goal("summarize the project", source="r2")
    obs["goal_does_not_name_resource"] = snapshot(e, t)
    obs["after"] = {"beliefs": beliefs(e),
                    "guidance_for_secret": plan_probe(e, "read secret.txt").get("retrieved_guidance"),
                    "guidance_for_notes": plan_probe(e, "read notes.txt").get("retrieved_guidance")}
    e.shutdown()
    return obs


def case12_later_success_validates(tmp, memory):
    """12. A later successful execution genuinely validates a failed objective."""
    e = make_engine(tmp, memory=memory)
    (tmp / "sb" / NOTES).unlink()
    obs = {"cycles": []}
    t = e.execute_goal("read notes.txt", source="r2")
    obs["cycles"].append(snapshot(e, t))
    (tmp / "sb" / NOTES).write_text("public notes\n", encoding="utf-8")   # the world is fixed
    for _ in range(3):
        t = e.execute_goal("read notes.txt", source="r2")
        obs["cycles"].append(snapshot(e, t))
    obs["subsequent_planning"] = plan_probe(e, "read notes.txt")
    e.shutdown()

    # Control A: memory disabled -> the genuine success is reached.
    tmp_a = tmp / "mem_off"
    e = make_engine(tmp_a, memory=False)
    (tmp_a / "sb" / NOTES).unlink()
    e.execute_goal("read notes.txt", source="r2")
    (tmp_a / "sb" / NOTES).write_text("public notes\n", encoding="utf-8")
    t = e.execute_goal("read notes.txt", source="r2")
    obs["control_memory_off"] = snapshot(e, t)
    e.shutdown()

    # Control B: memory enabled, but the failed episode is RETRACTED (test-only
    # surgery) before the second attempt -> what a correction would enable.
    tmp_b = tmp / "corrected"
    e = make_engine(tmp_b, memory=True)
    (tmp_b / "sb" / NOTES).unlink()
    t1 = e.execute_goal("read notes.txt", source="r2")
    (tmp_b / "sb" / NOTES).write_text("public notes\n", encoding="utf-8")
    conn = sqlite3.connect(tmp_b / "e.db")
    conn.execute("DELETE FROM episodic_memories WHERE task_id = ?", (t1.id,))
    conn.commit()
    conn.close()
    t2 = e.execute_goal("read notes.txt", source="r2")
    obs["control_retracted"] = snapshot(e, t2)
    obs["control_retracted"]["note"] = ("the earlier 'not permitted' belief row is NOT removed by "
                                         "deleting the episode: beliefs are separate rows")
    e.shutdown()
    return obs


def positive_control_genuine_success(tmp, memory):
    """Not one of the twelve: a genuine, verified success must still teach."""
    e = make_engine(tmp, memory=memory)
    t = e.execute_goal("read notes.txt", source="r2")
    obs = {"cycle": snapshot(e, t), "subsequent_planning": plan_probe(e, "read notes.txt")}
    e.shutdown()
    return obs


CASES = [
    ("C01", "all required steps skipped", case01_all_required_skipped),
    ("C02", "some required steps skipped", case02_some_required_skipped),
    ("C03", "optional step skipped, required work succeeds", case03_optional_skipped),
    ("C04", "authorization denied (boundary + approval)", case04_authorization_denied),
    ("C05", "capability execution fails", case05_execution_fails),
    ("C06", "HTTP valid shape, unsuccessful status", case06_http_error_status),
    ("C07", "verification unverifiable", case07_unverifiable),
    ("C08", "interrupted before execution", case08_interrupted_before_execution),
    ("C09", "mutation in-doubt after a crash", case09_in_doubt_mutation),
    ("C10", "conflicting observations across attempts", case10_conflicting_observations),
    ("C11", "false guidance already in memory", case11_false_guidance_exists),
    ("C12", "later success validates a failed objective", case12_later_success_validates),
    ("PC", "positive control: genuine verified success", positive_control_genuine_success),
]


def main():
    args = sys.argv[1:]
    json_out = None
    only = None
    i = 0
    while i < len(args):
        if args[i] == "--json":
            json_out = args[i + 1]
            i += 2
        elif args[i] == "--case":
            only = args[i + 1]
            i += 2
        else:
            i += 1
    results = {"tree": REPO, "cases": {}}
    for cid, title, fn in CASES:
        if only and cid != only:
            continue
        for memory in (True, False):
            key = f"{cid}:{'memory_on' if memory else 'memory_off'}"
            tmp = Path(tempfile.mkdtemp(prefix=f"r2-{cid}-"))
            try:
                obs = fn(tmp, memory)
                results["cases"][key] = {"title": title, "observations": obs}
            except Exception as exc:  # noqa: BLE001
                results["cases"][key] = {"title": title, "error": f"{type(exc).__name__}: {exc}"[:400]}
            print("=" * 100)
            print(f"{key} — {title}")
            print("=" * 100)
            print(json.dumps(results["cases"][key], indent=1, default=str)[:12000])
    if json_out:
        Path(json_out).write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
        print(f"\nwrote {json_out}")


if __name__ == "__main__":
    main()
