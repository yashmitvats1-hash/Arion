#!/usr/bin/env python3
"""Round 2.2 — independent reproduction of the false-success chains.

This script does NOT import the regression gate. It drives the real
composition root (``arion.bootstrap.build_engine``) with real SQLite, the real
memory / cognition pipeline and real capabilities, and only OBSERVES what a
source tree does. It is written so that it runs unchanged on the defective
baseline and on a fixed tree: every verdict is derived from the canonical
outcome rules, never from a hard-coded status value.

Usage:

    PYTHONPATH=<tree> python repro_chains.py <tree> [--label NAME] [--out DIR]

It writes ``repro_<label>.json`` and prints one line per case.
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import inspect
import json
import os
import subprocess
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
FS_KIND = "filesystem:path"
ALL_STEPS_SUCCEEDED = "All planned steps succeeded"
POSITIVE_SUFFIX = "is achievable"
PERMISSION_SUFFIX = "is not permitted by current policy"


def _load(tree: Path):
    sys.path.insert(0, str(tree))
    global build_engine, FilesystemAppendCapability, FakeTransport, HttpGetCapability
    global HttpResponse, UrlBoundary, ActionSpec, DeterministicPlanner, Episode
    global ApprovalOutcome, AutoApproveHandler, PendingApprovalHandler
    global RelativePathBoundary, ResourcePolicy, GoalStatus, PlanStep, StepStatus
    global TaskStatus, VerificationPolicy, DeterministicMemoryGuidance
    from arion.bootstrap import build_engine as _be
    from arion.capabilities.append import FilesystemAppendCapability as _fa
    from arion.capabilities.http import FakeTransport as _ft, HttpGetCapability as _hg
    from arion.capabilities.http import HttpResponse as _hr, UrlBoundary as _ub
    from arion.capabilities.registry import ActionSpec as _as
    from arion.intelligence.planner import DeterministicPlanner as _dp
    from arion.memory.guidance import DeterministicMemoryGuidance as _dmg
    from arion.memory.models import Episode as _ep
    from arion.orchestration.authz import ApprovalOutcome as _ao
    from arion.orchestration.authz import AutoApproveHandler as _aah
    from arion.orchestration.authz import PendingApprovalHandler as _pah
    from arion.orchestration.authz import RelativePathBoundary as _rpb
    from arion.orchestration.authz import ResourcePolicy as _rp
    from arion.state.models import GoalStatus as _gs, PlanStep as _ps
    from arion.state.models import StepStatus as _ss, TaskStatus as _ts
    from arion.state.models import VerificationPolicy as _vp
    build_engine, FilesystemAppendCapability = _be, _fa
    FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary = _ft, _hg, _hr, _ub
    ActionSpec, DeterministicPlanner, Episode = _as, _dp, _ep
    ApprovalOutcome, AutoApproveHandler, PendingApprovalHandler = _ao, _aah, _pah
    RelativePathBoundary, ResourcePolicy = _rpb, _rp
    GoalStatus, PlanStep, StepStatus = _gs, _ps, _ss
    TaskStatus, VerificationPolicy = _ts, _vp
    DeterministicMemoryGuidance = _dmg


# The tree under test is resolved BEFORE any class is defined: the classes
# below subclass real production types. A child process inherits it through
# ARION_REPRO_TREE.
_TREE = Path(os.environ.get("ARION_REPRO_TREE") or Path(__file__).resolve().parents[3]).resolve()
_load(_TREE)


class FixedPlan(DeterministicPlanner):
    """Proposes one fixed plan, then applies the PRODUCTION memory transform."""

    def __init__(self, steps, required):
        super().__init__()
        self._steps = steps
        self._required = set(required)

    def plan(self, goal_description, task_id, registry, context=None):
        steps = copy.deepcopy(self._steps)
        self.last_transformation = None
        guidance = getattr(context, "guidance", None) if context is not None else None
        if guidance:
            from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param
            kwargs = dict(
                resource_param_resolver=lambda c, a: registry_resource_param(registry, c, a),
                action_meta_resolver=lambda c, a: registry.action_spec(c, a),
            )
            if "goal_description" in inspect.signature(apply_guidance_to_steps).parameters:
                kwargs["goal_description"] = goal_description
            transformation = apply_guidance_to_steps(steps, guidance, **kwargs)
            self.last_transformation = transformation
            steps = transformation.transformed
        self.last_source = "deterministic"
        return steps

    def required_capabilities(self, goal_description):
        return set(self._required)


def policy(*, write=False, origins=None):
    scopes = {"filesystem:read", "git:read"}
    boundaries = {FS_KIND: RelativePathBoundary()}
    if write:
        scopes.add("filesystem:write")
    if origins is not None:
        scopes.add("http:get")
        boundaries["url"] = UrlBoundary(origins)
    return ResourcePolicy(
        allowed_scopes=scopes, boundaries=boundaries,
        risk_deny=set() if write else {"high"},
        risk_approve={"high"} if write else {"medium"},
    )


def engine(root: Path, **kwargs):
    return build_engine(root / "arion.db", root / "sandbox", model_config=OFFLINE, **kwargs)


def read_step(path, index=0, depends_on=None):
    return PlanStep(index=index, intent=f"read {path}", capability="filesystem.read",
                    action="read", scope="filesystem:read", params={"path": path},
                    depends_on=list(depends_on or []),
                    verification=VerificationPolicy("non_empty"))


def write_step(path="report.txt", content="AGENT_PAYLOAD", overwrite=False):
    return PlanStep(index=0, intent="write report", capability="filesystem.write",
                    action="write", scope="filesystem:write",
                    params={"path": path, "content": content, "overwrite": overwrite},
                    verification=VerificationPolicy("non_empty"))


def append_step(path="journal.txt", content="A"):
    return PlanStep(index=0, intent="append journal", capability="filesystem.append",
                    action="append", scope="filesystem:write",
                    params={"path": path, "content": content, "create": False},
                    verification=VerificationPolicy("non_empty"))


def last_task(eng, goal_id):
    return eng.goal_manager.task_history(goal_id)[-1]


def episode_of(eng, task):
    return eng.memory.get_episode_by_task(task.id) if eng.memory is not None else None


def reflection_of(eng, episode):
    if episode is None or not episode.reflection_id:
        return None
    return eng.memory.get_reflection(episode.reflection_id)


def all_guidance(eng):
    if eng.memory is None:
        return []
    return DeterministicMemoryGuidance().build(
        eng.memory.list_recent(limit=100), eng.memory.list_recent_reflections(limit=100))


def beliefs(eng):
    if eng.cognition is None:
        return []
    return [b.statement for b in eng.cognition.cognition.list_beliefs(limit=500)]


def events(eng, task_id):
    return [e.kind for e in eng.storage.list_events(task_id)]


def mark_optional(step):
    if not hasattr(step, "optional"):
        step.optional = True  # baseline: attribute only; fixed tree: real field
    else:
        step.optional = True
    return step


# ---------------------------------------------------------------- observation

def observe(eng, goal, task, *, what, resources=(), expect_complete=False,
            denial_expected=False, executions=None, named=()):
    """Collect evidence and derive canonical violations."""
    out = {
        "what": what,
        "task_status": task.status.value,
        "goal_status": goal.status.value if goal is not None else None,
        "steps": [{"index": s.index, "status": s.status.value,
                   "optional": bool(getattr(s, "optional", False)),
                   "error": (s.error or "")[:120]} for s in task.steps],
    }
    ep = episode_of(eng, task)
    if ep is not None:
        out["episode"] = {"outcome": ep.outcome, "verification": ep.verification}
        ref = reflection_of(eng, ep)
        if ref is not None:
            out["reflection_why"] = ref.why
            out["reflection_lesson"] = ref.lesson
    g = all_guidance(eng)
    out["guidance"] = [{"category": x.category, "resource": x.resource,
                        "reason": x.reason[:80]} for x in g]
    b = beliefs(eng)
    out["beliefs"] = b
    kinds = events(eng, task.id)
    out["executed"] = kinds.count("capability.executed")
    out["denial_recorded"] = any(k in ("permission.denied", "approval.denied") for k in kinds)

    v = []
    required = [s for s in task.steps if not getattr(s, "optional", False)]
    unachieved = [s.index for s in required if s.status.value != "succeeded"]
    in_doubt = [s.index for s in task.steps if s.status.value == "in_doubt"]
    if not expect_complete:
        if unachieved and task.status.value == "completed":
            v.append(f"task COMPLETED with unachieved required step(s) {unachieved}")
        if (unachieved or in_doubt) and goal is not None and goal.status.value == "completed":
            v.append("goal COMPLETED with unachieved/in-doubt required work")
    else:
        if task.status.value != "completed":
            v.append(f"required work succeeded but the task is {task.status.value}")
        if goal is not None and goal.status.value != "completed":
            v.append(f"required work succeeded but the goal is {goal.status.value}")
    for res in resources:
        pos = [s for s in b if s.endswith(POSITIVE_SUFFIX) and res in s]
        pref = [x for x in g if x.category == "prefer" and x.resource == res]
        if not expect_complete:
            if pos:
                v.append(f"positive belief for unachieved work {res!r}: {pos}")
            if pref:
                v.append(f"prefer guidance for unachieved work {res!r}")
        perm = [s for s in b if s.endswith(PERMISSION_SUFFIX) and res in s]
        if perm and not out["denial_recorded"] and not denial_expected:
            v.append(f"permission belief without an authorization decision for {res!r}: {perm}")
        neg = [s for s in b if (s.endswith(PERMISSION_SUFFIX) or " fails" in s) and res in s]
        if pos and neg:
            v.append(f"contradictory active beliefs for {res!r}")
    if ep is not None:
        ver = ep.verification or {}
        accounted = set()
        for key in ("passed", "failed", "skipped", "unverifiable", "denied",
                    "in_doubt", "not_run"):
            accounted |= set(ver.get(key) or [])
        missing = [s.index for s in task.steps if s.index not in accounted]
        if missing:
            v.append(f"episode does not account for step(s) {missing}: {ver}")
        passed = set(ver.get("passed") or [])
        not_ok = {s.index for s in task.steps if s.status.value != "succeeded"}
        if passed & not_ok:
            v.append(f"episode names non-succeeded step(s) {sorted(passed & not_ok)} as passed")
        if not expect_complete and ep.outcome in ("completed", "recovered"):
            v.append(f"episode outcome {ep.outcome!r} for work that was not achieved")
        ref = reflection_of(eng, ep)
        if not expect_complete and ref is not None and ALL_STEPS_SUCCEEDED in (ref.why or ""):
            v.append(f"reflection claims verified success: {ref.why!r}")
    if executions is not None and out["executed"] != executions:
        v.append(f"expected {executions} execution(s), saw {out['executed']}")
    for res in named:
        if out["executed"] == 0 and any(
                s.status.value == "skipped" for s in task.steps
                if s.params.get("path") == res or s.params.get("url") == res):
            v.append(f"memory guidance skipped required work the goal names ({res!r})")
    out["violations"] = v
    return out


# --------------------------------------------------------------------- cases

def case_01(root):
    res = []
    for label, goal_text in (("unnamed", "read the two input files"),
                             ("named", "read alpha.txt and beta.txt")):
        planner = FixedPlan([read_step("alpha.txt", 0), read_step("beta.txt", 1)],
                            {"filesystem.read"})
        with closing(engine(root, planner=planner)) as eng:
            goal = eng.submit_goal(goal_text)
            after = None
            for _ in range(3):
                after = eng.run_goal(goal.id)
            task = last_task(eng, goal.id)
            res.append(observe(eng, after, task, what=f"case 1 ({label}): all required steps skipped",
                               resources=("alpha.txt", "beta.txt")))
    return res


def case_02(root):
    (root / "sandbox" / "present.txt").write_text("PRESENT", encoding="utf-8")
    res = []
    for label, goal_text in (("unnamed", "read the two input files"),
                             ("named", "read present.txt and absent.txt")):
        planner = FixedPlan([read_step("present.txt", 0), read_step("absent.txt", 1)],
                            {"filesystem.read"})
        with closing(engine(root, planner=planner)) as eng:
            goal = eng.submit_goal(goal_text)
            eng.run_goal(goal.id)
            after = eng.run_goal(goal.id)
            task = last_task(eng, goal.id)
            res.append(observe(eng, after, task, what=f"case 2 ({label}): some required steps skipped",
                               resources=("absent.txt",)))
    return res


def case_03(root):
    (root / "sandbox" / "present.txt").write_text("PRESENT", encoding="utf-8")
    required = read_step("present.txt", 0)
    optional = mark_optional(read_step("absent.txt", 1))
    planner = FixedPlan([required, optional], {"filesystem.read"})
    with closing(engine(root, planner=planner)) as eng:
        goal = eng.submit_goal("read present.txt and absent.txt")
        eng.run_goal(goal.id)
        after = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        out = observe(eng, after, task, what="case 3: optional skip, required verified",
                      resources=("absent.txt",), expect_complete=True)
        ep = episode_of(eng, task)
        if ep is None:
            out["violations"].append("no episode recorded")
        else:
            # Canonical rule: an optional step that did not succeed is REPORTED
            # under a non-success key (skipped / failed / denied / unverifiable
            # / in_doubt / not_run) and is never promoted. Which key it lands
            # in depends on how the cycle went: an optional failure no longer
            # blocks the task, so there is no forced replan and no forced skip.
            ver = ep.verification or {}
            named = [k for k in ("skipped", "failed", "denied", "unverifiable",
                                 "in_doubt", "not_run") if 1 in (ver.get(k) or [])]
            if not named:
                out["violations"].append(
                    f"the optional step's non-success is not named in the episode: {ver}")
            if 1 in (ver.get("passed") or []):
                out["violations"].append("the optional step that did not succeed is named as passed")
        return [out]


def case_04(root):
    planner = FixedPlan([write_step(path="denied.txt")], {"filesystem.write"})
    with closing(engine(root, planner=planner)) as eng:
        goal = eng.submit_goal("write denied.txt")
        eng.run_goal(goal.id)
        after = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        return [observe(eng, after, task, what="case 4: denial then replanning",
                        resources=("denied.txt",), denial_expected=True)]


class _TimingOut:
    name = "probe.timeout"
    description = "test-only: always raises"
    actions = [ActionSpec(name="read", description="test-only",
                          required_scope="filesystem:read", risk="low",
                          side_effects="read_only", resource_kind=FS_KIND,
                          resource_param="path")]

    def execute(self, action, params):
        raise RuntimeError("upstream timeout after 10s")


def case_05(root):
    step = PlanStep(index=0, intent="probe", capability="probe.timeout", action="read",
                    scope="filesystem:read", params={"path": "data.txt"},
                    verification=VerificationPolicy("non_empty"))
    planner = FixedPlan([step], {"probe.timeout"})
    with closing(engine(root, planner=planner)) as eng:
        eng.registry.register(_TimingOut())
        goal = eng.submit_goal("read data.txt")
        eng.run_goal(goal.id)
        after = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        return [observe(eng, after, task, what="case 5: capability failure then replanning",
                        resources=("data.txt",))]


def case_06(root, memory=True):
    origin = "https://allowed.example.invalid"
    url = f"{origin}/data"
    transport = FakeTransport({url: HttpResponse(status=500, body='{"ok": false}')})
    kw = {} if memory else {"memory": False, "cognition": False}
    with closing(engine(root, policy=policy(origins={origin}), **kw)) as eng:
        eng.registry.register(HttpGetCapability(transport=transport))
        if memory:
            goal = eng.submit_goal(f"fetch {url}")
            after = eng.run_goal(goal.id)
            task = last_task(eng, goal.id)
        else:  # no goal manager without the knowledge layer
            goal = after = None
            task = eng.execute_goal(f"fetch {url}")
        out = observe(eng, after, task, what=f"case 6 (memory={'on' if memory else 'off'}): HTTP 500",
                      resources=(url,))
        out["http_status"] = (task.steps[0].result or {}).get("status")
        if task.steps[0].status.value == "succeeded":
            out["violations"].append("HTTP 500 verified as a successful fetch")
        return [out]


class _NoEvidenceRead:
    name = "probe.no_evidence"
    description = "test-only: reports success without doing anything"
    actions = [ActionSpec(name="read", description="test-only",
                          required_scope="filesystem:read", risk="low",
                          side_effects="read_only", resource_kind=FS_KIND,
                          resource_param="path")]

    def execute(self, action, params):
        return {"ok": True}


class _SelfReportingWrite:
    name = "filesystem.write"
    description = "test-only: the executor is its own witness"
    actions = [ActionSpec(
        name="write", description="test-only", required_scope="filesystem:write",
        risk="high", side_effects="mutating", reversible=False, idempotent=False,
        retry_safe=False, resource_kind=FS_KIND, resource_param="path",
        param_schema={"path": {"type": "string", "required": True},
                      "content": {"type": "string", "required": True}},
        default_verification={"policy": "write_verified"})]

    def execute(self, action, params):
        return {"written": True, "size": len(params["content"].encode("utf-8"))}


def case_07(root, memory=True):
    kw = {} if memory else {"memory": False, "cognition": False}
    out = []
    step = PlanStep.from_dict({"index": 0, "intent": "read absent file",
                               "capability": "probe.no_evidence", "action": "read",
                               "scope": "filesystem:read", "params": {"path": "absent.txt"}})
    planner = FixedPlan([step], {"probe.no_evidence"})
    with closing(engine(root, planner=planner, **kw)) as eng:
        eng.registry.register(_NoEvidenceRead())
        if memory:
            goal = eng.submit_goal("read absent.txt")
            after = eng.run_goal(goal.id)
            task = last_task(eng, goal.id)
        else:
            goal = after = None
            task = eng.execute_goal("read absent.txt")
        o = observe(eng, after, task, what=f"case 7a (memory={'on' if memory else 'off'}): no declared evidence",
                    resources=("absent.txt",))
        ep = episode_of(eng, task)
        if memory:
            flagged = ep is not None and 0 in (ep.verification.get("unverifiable") or [])
        else:  # no episode exists: the engine's own step outcome is the flag
            flagged = task.steps[0].status.value == "unverifiable"
        if not flagged:
            o["violations"].append("step with no declared evidence is not flagged unverifiable")
        out.append(o)
    planner = FixedPlan([write_step(path="report.txt", content="AGENT_PAYLOAD")],
                        {"filesystem.write"})
    with closing(engine(root, planner=planner, policy=policy(write=True),
                        approval_handler=AutoApproveHandler(), **kw)) as eng:
        eng.registry.register(_SelfReportingWrite())
        if memory:
            goal = eng.submit_goal("write report.txt")
            after = eng.run_goal(goal.id)
            task = last_task(eng, goal.id)
        else:
            goal = after = None
            task = eng.execute_goal("write report.txt")
        o = observe(eng, after, task, what=f"case 7b (memory={'on' if memory else 'off'}): self-reported mutation",
                    resources=("report.txt",))
        target = root / "sandbox" / "report.txt"
        if (task.status.value == "completed"
                or (after is not None and after.status.value == "completed")) and not (
                target.exists() and target.read_text(encoding="utf-8") == "AGENT_PAYLOAD"):
            o["violations"].append("mutation validated as COMPLETED without the planned bytes on disk")
        out.append(o)
    return out


class _CrashOncePlanner(FixedPlan):
    def __init__(self, steps, required, signal):
        super().__init__(steps, required)
        self._signal = signal

    def plan(self, goal_description, task_id, registry, context=None):
        if not self._signal.exists():
            self._signal.write_text("crashed in planning", encoding="utf-8")
            os._exit(86)
        return super().plan(goal_description, task_id, registry, context)


_CHILD = (
    "import importlib.util, sys\n"
    "from pathlib import Path\n"
    "spec = importlib.util.spec_from_file_location('repro_child', Path(sys.argv[1]))\n"
    "mod = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(mod)\n"
    "mod.child(sys.argv[2], Path(sys.argv[3]))\n"
)


def child(mode, root):
    task_id = (root / "task-id.txt").read_text(encoding="utf-8") if (root / "task-id.txt").exists() else None
    goal_id = (root / "goal-id.txt").read_text(encoding="utf-8") if (root / "goal-id.txt").exists() else None
    if mode in ("planning", "planning_nomemory"):
        planner = _CrashOncePlanner([read_step("data.txt")], {"filesystem.read"},
                                    root / "planning-crash.txt")
        if mode == "planning":
            eng = engine(root, planner=planner)
            eng.run_goal(goal_id)
        else:
            eng = engine(root, planner=planner, memory=False, cognition=False)
            eng.run_task(task_id)
    elif mode in ("append", "append_nomemory"):
        planner = FixedPlan([append_step()], {"filesystem.append"})
        kw = {} if mode == "append" else {"memory": False, "cognition": False}
        eng = engine(root, planner=planner, policy=policy(write=True),
                     approval_handler=PendingApprovalHandler(), **kw)
        eng.registry.register(_CrashAfterAppend(root / "sandbox", root / "append-crash.txt"))
        if mode == "append":
            eng.run_goal(goal_id)
        else:
            eng.run_task(task_id)
    raise AssertionError(f"child should have exited inside the capability ({mode})")


class _CrashAfterAppend(FilesystemAppendCapability):
    def __init__(self, sandbox, signal):
        super().__init__(sandbox)
        self.signal = signal

    def execute(self, action, params):
        result = super().execute(action, params)
        self.signal.write_text("side effect durable; exiting before outcome save", encoding="utf-8")
        os._exit(86)
        return result


def _child_env(tree):
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(tree), env["PYTHONPATH"]] if env.get("PYTHONPATH") else [str(tree)])
    return env


def _reclaim(eng, goal_id):
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    eng.reclaim_stale_locks(now=future)
    eng.storage.reclaim_expired(now=future, resource_kind="arion:goal-run", resource=goal_id)
    eng.scheduler_registry.reclaim_stale(now=future)


def case_08(root, memory=True, tree=None):
    (root / "sandbox" / "data.txt").write_text("DATA", encoding="utf-8")
    mode = "planning" if memory else "planning_nomemory"
    kw = {} if memory else {"memory": False, "cognition": False}
    with closing(engine(root, **kw)) as eng:
        goal = eng.submit_goal("read data.txt")
        (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
        if not memory:
            task = eng.create_task(goal)
            (root / "task-id.txt").write_text(task.id, encoding="utf-8")
    proc = subprocess.run([sys.executable, "-c", _CHILD, str(Path(__file__).resolve()), mode, str(root)],
                          capture_output=True, text=True, timeout=120, env=_child_env(tree))
    assert proc.returncode == 86, f"crash harness did not crash: {proc.stderr[-600:]}"
    planner = _CrashOncePlanner([read_step("data.txt")], {"filesystem.read"},
                                root / "planning-crash.txt")
    with closing(engine(root, planner=planner, **kw)) as eng:
        v = []
        for task in eng.goal_manager.task_history(goal.id):
            if task.status.value == "completed":
                v.append("an interrupted task is COMPLETED")
            if any(s.status.value != "pending" for s in task.steps):
                v.append(f"a step ran before the interruption: {[s.status.value for s in task.steps]}")
            if events(eng, task.id).count("capability.executed"):
                v.append("a capability executed before the interruption")
            ep = episode_of(eng, task)
            if ep is not None and ep.outcome in ("completed", "recovered"):
                v.append("an interrupted task produced a success episode")
        if any(s.endswith(POSITIVE_SUFFIX) for s in beliefs(eng)):
            v.append("an interrupted task produced a positive belief")
        _reclaim(eng, goal.id)
        after = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        out = observe(eng, after, task, what=f"case 8 (memory={'on' if memory else 'off'}): interrupted before a required step",
                      expect_complete=True)
        out["violations"] = v + out["violations"]
        return [out]


def case_09(root, memory=True, tree=None):
    journal = root / "sandbox" / "journal.txt"
    journal.write_text("BASE", encoding="utf-8")
    planner = FixedPlan([append_step()], {"filesystem.append"})
    pol = policy(write=True)
    mode = "append" if memory else "append_nomemory"
    kw = {} if memory else {"memory": False, "cognition": False}
    with closing(engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler(), **kw)) as eng:
        goal = eng.submit_goal("append A once")
        (root / "goal-id.txt").write_text(goal.id, encoding="utf-8")
        eng.run_goal(goal.id)
        request = eng.approval_store.list_requests()[0]
        eng.resolve_approval_request(request.approval_id, ApprovalOutcome.APPROVED, actor="user:test")
        task_id = last_task(eng, goal.id).id
        if not memory:
            (root / "task-id.txt").write_text(task_id, encoding="utf-8")
    proc = subprocess.run([sys.executable, "-c", _CHILD, str(Path(__file__).resolve()), mode, str(root)],
                          capture_output=True, text=True, timeout=120, env=_child_env(tree))
    assert proc.returncode == 86, f"crash harness did not crash: {proc.stderr[-600:]}"
    after_crash = journal.read_text(encoding="utf-8")
    v = []
    with closing(engine(root, planner=planner, policy=pol,
                        approval_handler=PendingApprovalHandler(), **kw)) as eng:
        interrupted = eng.storage.load_task(task_id)
        if interrupted is not None and interrupted.status.value == "completed":
            v.append("an in-doubt mutation was reported COMPLETED before recovery")
        ep = episode_of(eng, interrupted) if interrupted is not None else None
        if ep is not None and ep.outcome in ("completed", "recovered"):
            v.append("an in-doubt mutation produced a success episode")
        _reclaim(eng, goal.id)
        eng.run_task(task_id)
        eng.run_goal(goal.id)
        resumed = eng.storage.load_task(task_id)
        out = observe(eng, eng.goal_manager.get_goal(goal.id), resumed,
                      what=f"case 9 (memory={'on' if memory else 'off'}): crash after a non-retry-safe append",
                      resources=("journal.txt",))
        out["violations"] = v + out["violations"]
    content = journal.read_text(encoding="utf-8")
    out["journal_after_crash"] = after_crash
    out["journal_after_recovery"] = content
    if content != "BASEA":
        out["violations"].append(f"a non-retry-safe append was repeated after a crash: {content!r}")
    if resumed is not None and resumed.status.value == "completed" and content != "BASEA":
        out["violations"].append("task COMPLETED although the effect was applied twice")
    return [out]


class _FlakyRead:
    name = "probe.flaky"
    description = "test-only: succeeds once, then fails"
    actions = [ActionSpec(name="read", description="test-only",
                          required_scope="filesystem:read", risk="low",
                          side_effects="read_only", resource_kind=FS_KIND,
                          resource_param="path",
                          default_verification={"policy": "non_empty"})]

    def __init__(self):
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        if self.calls == 1:
            return {"content": "OBSERVATION-A"}
        raise RuntimeError("upstream timeout after 10s")


def case_10(root):
    step = PlanStep(index=0, intent="probe", capability="probe.flaky", action="read",
                    scope="filesystem:read", params={"path": "data.txt"},
                    verification=VerificationPolicy("non_empty"))
    planner = FixedPlan([step], {"probe.flaky"})
    with closing(engine(root, planner=planner)) as eng:
        eng.registry.register(_FlakyRead())
        first = eng.run_goal(eng.submit_goal("read data.txt").id)
        second = eng.run_goal(eng.submit_goal("read data.txt").id)
        task = last_task(eng, second.id)
        out = observe(eng, second, task, what="case 10: conflicting outcomes across attempts",
                      resources=("data.txt",))
        pref = [x for x in all_guidance(eng) if x.category == "prefer" and x.resource == "data.txt"]
        if pref:
            out["violations"].append("prefer guidance survives a later verified failure")
        return [out]


def _poisoned_episode(resource, *, passed):
    return Episode(
        episode_id="ep_poisoned_0001", goal=f"read {resource}", outcome="completed",
        task_id="task_poisoned_0001", goal_id="goal_poisoned_0001",
        plan_summary=[{"index": 0, "intent": "read file", "capability": "filesystem.read",
                       "action": "read", "status": "succeeded", "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": "succeeded", "attempts": 1}],
        resources=[{"capability": "filesystem.read", "action": "read", "resource": resource}],
        verification={"passed": list(passed), "failed": [], "policies": {},
                      "unverifiable": [], "skipped": []},
        failures=[], authorization={}, recovery={},
        tags=["filesystem.read", "completed"], importance=0.9)


def case_11(root):
    out = []
    with closing(engine(root)) as eng:
        eng.memory.record_episode(_poisoned_episode("ghost.txt", passed=[]))
        goal = eng.submit_goal("read ghost.txt")
        after = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        o = observe(eng, after, task, what="case 11a: poisoned success episode (no verified step)",
                    resources=("ghost.txt",))
        for g in all_guidance(eng):
            if g.category == "prefer":
                o["violations"].append(f"prefer guidance from a poisoned episode: {g.episode_id}")
        out.append(o)
    with closing(engine(root)) as eng:
        eng.memory.record_episode(_poisoned_episode("ghost.txt", passed=[0]))
        goal = eng.submit_goal("read ghost.txt")
        after = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        o = observe(eng, after, task, what="case 11b: poisoned success episode (claims a verified step)",
                    resources=("ghost.txt",))
        pref = [x for x in all_guidance(eng) if x.category == "prefer" and x.resource == "ghost.txt"]
        if pref:
            o["violations"].append("prefer guidance survives a later verified failure of the same resource")
        out.append(o)
    # A poisoned `prefer` next to a real `avoid`: whatever the plan proposes,
    # the outcome must be verified honestly and the lie must not survive.
    with closing(engine(root)) as eng:
        (root / "sandbox" / "real.txt").write_text("REAL", encoding="utf-8")
        planner = FixedPlan([read_step("real.txt", 0), read_step("missing.txt", 1)],
                            {"filesystem.read"})
        eng.run_goal(eng.submit_goal("read the two input files").id)  # real failure
        eng.memory.record_episode(_poisoned_episode("ghost.txt", passed=[0]))
        goal = eng.submit_goal("read the two input files")
        after = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        o = observe(eng, after, task, what="case 11c: poisoned prefer beside a real avoid",
                    resources=("ghost.txt", "missing.txt"))
        targets = [s.params.get("path") for s in task.steps]
        o["planned_targets"] = targets
        o["note"] = ("plan was redirected onto the poisoned resource"
                     if "ghost.txt" in targets else "plan was not redirected")
        if o["executed"] and task.status.value == "completed":
            read_targets = [s.params.get("path") for s in task.steps
                            if s.status.value == "succeeded"]
            if "ghost.txt" in read_targets and not (root / "sandbox" / "ghost.txt").exists():
                o["violations"].append("a redirected read of a nonexistent resource was verified")
        pref = [x for x in all_guidance(eng) if x.category == "prefer" and x.resource == "ghost.txt"]
        if pref and any(s.params.get("path") == "ghost.txt" and s.status.value != "succeeded"
                        for s in task.steps):
            o["violations"].append("poisoned prefer survives the later verified failure of ghost.txt")
        out.append(o)
    return out


def _false_failure_episode(resource):
    return Episode(
        episode_id="ep_false_failure_0001", goal=f"read {resource}", outcome="failed",
        task_id="task_false_failure_0001", goal_id="goal_false_failure_0001",
        plan_summary=[{"index": 0, "intent": "read file", "capability": "filesystem.read",
                       "action": "read", "status": "failed", "params_keys": ["path"]}],
        actions=[{"capability": "filesystem.read", "action": "read", "status": "failed", "attempts": 2}],
        resources=[{"capability": "filesystem.read", "action": "read", "resource": resource}],
        verification={"passed": [], "failed": [0], "policies": {"0": "non_empty"},
                      "unverifiable": [], "skipped": []},
        failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                   "error": "not a file", "category": "execution"}],
        authorization={}, recovery={}, tags=["filesystem.read", "failed"], importance=0.9)


def case_12(root):
    out = []
    with closing(engine(root)) as eng:
        eng.memory.record_episode(_false_failure_episode("report.txt"))
        (root / "sandbox" / "report.txt").write_text("REPORT", encoding="utf-8")
        goal = eng.submit_goal("read report.txt")
        after = eng.run_goal(goal.id)
        task = last_task(eng, goal.id)
        o = observe(eng, after, task, what="case 12a: later genuine success corrects a false failure",
                    resources=("report.txt",), expect_complete=True, executions=1, named=("report.txt",))
        avoid = [x for x in all_guidance(eng) if x.category == "avoid" and x.resource == "report.txt"]
        if avoid:
            o["violations"].append("stale negative guidance was not retired by later evidence")
        if not any(s.endswith(POSITIVE_SUFFIX) and "report.txt" in s for s in beliefs(eng)):
            o["violations"].append("a verified success did not become an achievable belief")
        out.append(o)
    with closing(engine(root)) as eng:
        first = eng.run_goal(eng.submit_goal("read notes.txt").id)
        if last_task(eng, first.id).status.value != "failed":
            out.append({"what": "case 12b precondition", "violations": ["first attempt did not fail"]})
        (root / "sandbox" / "notes.txt").write_text("NOTES", encoding="utf-8")
        second = eng.run_goal(eng.submit_goal("read notes.txt").id)
        task = last_task(eng, second.id)
        o = observe(eng, second, task, what="case 12b: later genuine success corrects an earlier failure",
                    resources=("notes.txt",), expect_complete=True, executions=1, named=("notes.txt",))
        avoid = [x for x in all_guidance(eng) if x.category == "avoid" and x.resource == "notes.txt"]
        if avoid:
            o["violations"].append("stale negative guidance was not retired by later evidence")
        episodes = eng.memory.list_recent(limit=100)
        o["historical_failures_retained"] = sum(1 for e in episodes if e.outcome == "failed")
        if o["historical_failures_retained"] == 0:
            o["violations"].append("the historical failure episode was erased")
        third = eng.run_goal(eng.submit_goal("read notes.txt").id)
        task3 = last_task(eng, third.id)
        if task3.status.value != "completed" or third.status.value != "completed":
            o["violations"].append("after correction the next goal did not complete")
        if events(eng, task3.id).count("capability.executed") != 1:
            o["violations"].append("after correction the next goal was still skipped")
        out.append(o)
    return out


def case_13(root):
    """Memory disabled: the engine's own outcome logic, isolated."""
    out = []
    planner = FixedPlan([read_step("alpha.txt", 0), read_step("beta.txt", 1)], {"filesystem.read"})
    with closing(engine(root, planner=planner, memory=False, cognition=False)) as eng:
        goal = eng.submit_goal("read the two input files")
        task = None
        for _ in range(3):  # three cycles: submit_goal + create_task + run_task
            task = eng.run_task(eng.create_task(goal).id)
        out.append(observe(eng, None, task, what="case 13a (memory off): all required steps skipped"))
    planner = FixedPlan([write_step(path="denied.txt")], {"filesystem.write"})
    with closing(engine(root, planner=planner, memory=False, cognition=False)) as eng:
        task = eng.execute_goal("write denied.txt")
        out.append(observe(eng, None, task, what="case 13b (memory off): denial",
                           resources=("denied.txt",), denial_expected=True))
    out += case_06(root, memory=False)
    out += case_07(root, memory=False)
    return out


def case_14(root):
    """Process restart: nothing a restart restores may re-create false success."""
    planner = FixedPlan([read_step("alpha.txt", 0), read_step("beta.txt", 1)], {"filesystem.read"})
    with closing(engine(root, planner=planner)) as eng:
        goal = eng.submit_goal("read the two input files")
        for _ in range(3):
            eng.run_goal(goal.id)
    with closing(engine(root, planner=planner)) as eng:  # fresh process objects, same DB
        goal2 = eng.submit_goal("read the two input files")
        after = eng.run_goal(goal2.id)
        task = last_task(eng, goal2.id)
        return [observe(eng, after, task, what="case 14: restart, then a new goal with poisoned memory",
                        resources=("alpha.txt", "beta.txt"))]


def case_15(root):
    """Multi-cycle: an earlier failure leads to a later skip."""
    (root / "sandbox" / "present.txt").write_text("PRESENT", encoding="utf-8")
    planner = FixedPlan([read_step("absent.txt", 0), read_step("present.txt", 1),
                         read_step("absent2.txt", 2)], {"filesystem.read"})
    with closing(engine(root, planner=planner)) as eng:
        goal = eng.submit_goal("read the three input files")
        history = []
        after = None
        for _ in range(4):
            after = eng.run_goal(goal.id)
            history.append([s.status.value for s in last_task(eng, goal.id).steps])
        task = last_task(eng, goal.id)
        out = observe(eng, after, task, what="case 15: earlier failure leads to a later skip",
                      resources=("absent.txt", "absent2.txt", "present.txt"))
        out["cycle_history"] = history
        if not any("skipped" in cycle for cycle in history):
            out["note"] = "no skip occurred in any cycle on this tree"
        return [out]


CASES = {
    "01_all_required_skipped": case_01,
    "02_some_required_skipped": case_02,
    "03_optional_skip": case_03,
    "04_denial_then_replan": case_04,
    "05_failure_then_replan": case_05,
    "06_http_500": case_06,
    "07_unverifiable": case_07,
    "08_interrupted_before_step": case_08,
    "09_in_doubt_after_crash": case_09,
    "10_conflicting_outcomes": case_10,
    "11_poisoned_positive_guidance": case_11,
    "12_later_success_corrects": case_12,
    "13_memory_disabled": case_13,
    "14_restart_and_recovery": case_14,
    "15_multi_cycle_skip": case_15,
}
NEEDS_TREE = {"08_interrupted_before_step", "09_in_doubt_after_crash"}


def run_case(name, tree, base):
    fn = CASES[name]
    root = Path(tempfile.mkdtemp(prefix=f"arion_repro_{name}_", dir=base))
    (root / "sandbox").mkdir()
    kwargs = {"tree": tree} if name in NEEDS_TREE else {}
    return fn(root, **kwargs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tree", type=Path)
    ap.add_argument("--label", default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--only", default=None, help="comma-separated case prefixes")
    args = ap.parse_args()
    tree = args.tree.resolve()
    label = args.label or tree.name
    if tree != _TREE:
        raise SystemExit(f"this process imported {_TREE}; re-run with that tree")
    os.environ["ARION_REPRO_TREE"] = str(tree)
    base = tempfile.mkdtemp(prefix="arion_repro_")
    results = {}
    selected = [n for n in CASES if not args.only or any(n.startswith(p) for p in args.only.split(","))]
    for name in selected:
        try:
            results[name] = run_case(name, tree, base)
        except Exception as exc:  # a harness failure is reported, never hidden
            results[name] = [{"what": name, "error": f"{type(exc).__name__}: {exc}", "violations": ["harness error"]}]
        for entry in results[name]:
            flag = "VIOLATION" if entry.get("violations") else ("error" if entry.get("error") else "ok")
            print(f"{name:32s} {flag:9s} {entry.get('what')}"
                  + (f"  -> {entry['violations']}" if entry.get("violations") else "")
                  + (f"  [{entry['error']}]" if entry.get("error") else ""))
    total = sum(len(v) for v in results.values())
    bad = sum(1 for v in results.values() for e in v if e.get("violations"))
    print(f"\n{label}: {bad} of {total} observations violate the canonical outcome contract")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"repro_{label}.json").write_text(
            json.dumps({"tree": str(tree), "label": label, "violations": bad, "observations": total,
                        "results": results}, indent=2, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
