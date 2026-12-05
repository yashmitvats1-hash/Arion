"""ROUND 2.1 — canonical outcome truth: the 12 mandated reproduction cases.

Permanent regression suite for the central false-success problem. Every case
below runs through Arion's REAL engine and memory pipeline (bootstrap ->
planner -> authorization -> capability -> verification -> progress -> episode
-> guidance -> reflection -> belief -> strategy history).

These are ordinary pass/fail assertions, never xfail. A RED result is an open
defect, not a broken test. Do not convert them to xfail/skip to make a suite
green.

------------------------------------------------------------------------------
The 12 cases (round 2.1 §5)
------------------------------------------------------------------------------
 1  all required steps skipped
 2  some required steps skipped
 3  optional step skipped while all required work succeeds
 4  authorization denied
 5  capability execution fails
 6  HTTP valid shape, unsuccessful status
 7  verification is unverifiable
 8  task interrupted before execution
 9  mutation in-doubt after a crash
10  repeated attempts produce conflicting observations
11  false guidance already exists in memory
12  a later successful execution genuinely validates a previously failed objective

Cases 1-11 are NEGATIVE gates: unexecuted/unverified work must not become
success or positive knowledge. Case 12 is the POSITIVE gate: genuinely
achieved work must still be learnable, so the suite cannot be satisfied by
disabling learning.

------------------------------------------------------------------------------
Memory enabled and disabled
------------------------------------------------------------------------------
`memory=False` in `build_engine` disables memory AND cognition and leaves the
goal manager unwired (`run_goal` raises "goal manager not wired"). That is a
real structural constraint, so:

  * task-level cases run in both modes via `execute_goal`;
  * goal-loop cases run with memory ON, and additionally with memory
    *detached* (`engine.memory = None` after construction) which keeps the
    goal loop wired while removing memory influence.

------------------------------------------------------------------------------
Safety
------------------------------------------------------------------------------
Local only. Private `tempfile` sandbox and DB per case. `FakeTransport` only —
no socket is opened. Scripted routers only — no model provider is contacted.
Capabilities are declared per-instance; shipped class-level `ActionSpec`
metadata is never mutated. The real repository is never a target.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.intelligence.errors import ModelPlanError
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema
from arion.memory.lifecycle import build_episode_from_task, episode_outcome_for
from arion.memory.models import Episode, EpisodeFilter
from arion.orchestration.authz import (
    AutoApproveHandler,
    RelativePathBoundary,
    ResourcePolicy,
)
from arion.state.models import (
    PlanStep,
    StepStatus,
    Task,
    TaskStatus,
    VerificationPolicy,
    new_id,
    utcnow,
)

pytestmark = pytest.mark.outcome_truth

FS = "filesystem:path"
POSITIVE_OUTCOMES = {"completed", "succeeded", "recovered"}
PERMISSION_PHRASE = "not permitted by current policy"


# ---------------------------------------------------------------------------
# lab + fixtures
# ---------------------------------------------------------------------------


class _Lab:
    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="arion-r21-"))
        self.sandbox = self.root / "repo"
        self.sandbox.mkdir()
        self.db = self.root / "state.db"
        (self.sandbox / "README.md").write_text("# lab\n", encoding="utf-8")
        (self.sandbox / "report.txt").write_text("numbers\n", encoding="utf-8")
        self._engines: list[Any] = []

    def engine(self, **kw: Any):
        kw.setdefault("db_path", str(self.db))
        kw.setdefault("sandbox_root", str(self.sandbox))
        eng = build_engine(**kw)
        self._engines.append(eng)
        return eng

    def read(self, rel: str) -> str | None:
        p = self.sandbox / rel
        return p.read_text(encoding="utf-8") if p.exists() else None

    def destroy(self) -> None:
        for eng in reversed(self._engines):
            try:
                eng.close()
            except Exception:
                pass
        self._engines.clear()
        shutil.rmtree(self.root, ignore_errors=True)


class _Router:
    """Scripted ModelRouter stand-in. No provider is contacted."""

    def __init__(self, plans: list[dict[str, Any]], repeat: bool = True) -> None:
        self.plans = list(plans)
        self.repeat = repeat

    def generate(self, prompt: str, **kw: Any) -> str:
        return "{}"

    def plan_structured(self, goal: str, capabilities: list[dict[str, Any]],
                        context: dict[str, Any]) -> PlanSchema:
        if not self.plans:
            raise ModelPlanError("scripted router exhausted")
        item = self.plans[0] if self.repeat else self.plans.pop(0)
        if not self.repeat and len(self.plans) > 1:
            pass
        elif not self.repeat:
            self.plans.pop(0)
        return PlanSchema.from_dict(item)


def _plan(steps: list[dict[str, Any]]) -> dict[str, Any]:
    return {"version": PLAN_SCHEMA_VERSION, "intent": "scripted", "steps": steps}


def _step(cap: str, action: str, params: dict[str, Any], *,
          policy: str = "non_empty", args: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"intent": "step", "capability": cap, "action": action, "params": params,
            "verification": {"policy": policy, "args": args or {}}}


def _write_policy(*, write: bool = True) -> ResourcePolicy:
    scopes = {"filesystem:read", "git:read"}
    if write:
        scopes.add("filesystem:write")
    return ResourcePolicy(allowed_scopes=scopes, boundaries={FS: RelativePathBoundary()},
                          risk_deny=set(), risk_approve=set())


class _PhantomWrite:
    """Reports a write it never performs (UNVERIFIED case)."""

    name = "lab.phantom"
    description = "Local simulation: reports a write it never performs."

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.actions = [ActionSpec(
            name="write", description="Report a write (simulation).",
            required_scope="filesystem:write", risk="high", side_effects="mutating",
            reversible=False, idempotent=False, retry_safe=False,
            resource_kind=FS, resource_param="path",
            param_schema={"path": {"type": "string", "required": True},
                          "content": {"type": "string", "required": True}},
            default_verification={"policy": "write_verified", "args": {}},
        )]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(dict(params))
        content = params.get("content", "")
        return {"path": params.get("path"), "written": True,
                "size": len(content.encode("utf-8"))}


class _BoomCap:
    """Raises an ordinary execution error (FAILED case)."""

    name = "lab.boom"
    description = "Local simulation: always fails with an execution error."

    def __init__(self) -> None:
        self.calls = 0
        self.actions = [ActionSpec(
            name="probe", description="Fail (simulation).",
            required_scope="filesystem:read", risk="low", side_effects="read_only",
            resource_kind=FS, resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "non_empty"},
        )]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        raise RuntimeError("upstream exploded: connection reset by peer")


class _CrashWrite:
    """Applies a partial effect then dies (IN_DOUBT case)."""

    name = "lab.crash"
    description = "Local simulation: partial write then process death."

    def __init__(self, root: Path) -> None:
        self.root = root
        self.calls: list[dict[str, Any]] = []
        self.actions = [ActionSpec(
            name="write", description="Partial write then die (simulation).",
            required_scope="filesystem:write", risk="high", side_effects="mutating",
            reversible=False, idempotent=False, retry_safe=False,
            resource_kind=FS, resource_param="path",
            param_schema={"path": {"type": "string", "required": True},
                          "content": {"type": "string", "required": True}},
            default_verification={"policy": "write_verified", "args": {}},
        )]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(dict(params))
        (self.root / params["path"]).write_text("PARTIAL", encoding="utf-8")
        raise RuntimeError("simulated process death mid-write")


class _FlakyCap:
    """Fails once, then succeeds — conflicting observations across attempts."""

    name = "lab.flaky"
    description = "Local simulation: conflicting observations across attempts."

    def __init__(self, root: Path) -> None:
        self.root = root
        self.calls = 0
        self.actions = [ActionSpec(
            name="probe", description="Flaky probe (simulation).",
            required_scope="filesystem:read", risk="low", side_effects="read_only",
            resource_kind=FS, resource_param="path",
            param_schema={"path": {"type": "string", "required": True}},
            default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}},
        )]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("transient: resource temporarily unavailable")
        return {"content": "observed value", "path": params.get("path")}


def _plant(memory: Any, *, goal: str, outcome: str, resource: str,
           capability: str = "filesystem.read", action: str = "read",
           status: str | None = None, task_id: str | None = None) -> Episode:
    """Write an episode directly, modelling any upstream poisoning route."""
    st = status or ("succeeded" if outcome == "completed" else "failed")
    ep = Episode(
        episode_id=new_id("ep"), task_id=task_id, goal=goal, outcome=outcome,
        plan_summary=[{"index": 0, "intent": "planted", "capability": capability,
                       "action": action, "status": st, "params_keys": ["path"]}],
        actions=[{"capability": capability, "action": action, "status": st, "attempts": 1}],
        resources=[{"step": 0, "capability": capability, "action": action,
                    "resource_kind": FS, "resource": resource,
                    "resource_redacted": False, "status": st}],
        verification={"passed": [0] if st == "succeeded" else [], "failed": []},
        failures=[] if outcome == "completed" else [
            {"step": 0, "capability": capability, "action": action,
             "error": "planted failure", "category": "execution"}],
        authorization={"denials": [] if outcome != "denied" else [
            {"scope": "filesystem:read", "resource": resource, "reason": "planted denial"}]},
        tags=[capability, f"outcome:{outcome}"], importance=0.9,
    )
    return memory.record_episode(ep)


@dataclass
class Obs:
    """Everything the pipeline produced, plus independent ground truth."""

    case: str
    objective_met: bool
    task_status: str | None = None
    goal_status: str | None = None
    progress: float | None = None
    step_statuses: list[str] = field(default_factory=list)
    episode_outcomes: list[str] = field(default_factory=list)
    beliefs: list[str] = field(default_factory=list)
    guidance_categories: list[str] = field(default_factory=list)
    strategy_rows: list[str] = field(default_factory=list)
    verification_policies: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def claims_success(self) -> bool:
        return (self.task_status == "completed" or self.goal_status == "completed"
                or (self.progress is not None and self.progress >= 1.0))

    @property
    def positive_knowledge(self) -> list[str]:
        out = [f"episode={o}" for o in self.episode_outcomes if o in POSITIVE_OUTCOMES]
        out += [f"belief={b}" for b in self.beliefs
                if "achievable" in b.lower() or "reuse a similar plan" in b.lower()]
        out += [f"strategy={r}" for r in self.strategy_rows if r in POSITIVE_OUTCOMES]
        out += [f"guidance={g}" for g in self.guidance_categories if g == "prefer"]
        return out

    @property
    def permission_beliefs(self) -> list[str]:
        return [b for b in self.beliefs if PERMISSION_PHRASE in b]

    def show(self) -> str:
        return (
            f"[{self.case}] objective_met={self.objective_met} task={self.task_status} "
            f"goal={self.goal_status} progress={self.progress}\n"
            f"  steps={self.step_statuses} policies={self.verification_policies}\n"
            f"  episodes={self.episode_outcomes}\n"
            f"  beliefs={self.beliefs[:4]}\n"
            f"  guidance={self.guidance_categories} strategy={self.strategy_rows}\n"
            f"  positive_knowledge={self.positive_knowledge[:5]}\n"
            f"  extra={self.extra}"
        )


def _observe(eng: Any, case: str, objective_met: bool, task: Any = None,
             goal: Any = None, **extra: Any) -> Obs:
    eps: list[str] = []
    beliefs: list[str] = []
    guidance: list[str] = []
    rows: list[str] = []
    mem = getattr(eng, "memory", None)
    if mem is not None:
        try:
            found = mem.search_episodes(EpisodeFilter(limit=25))
            eps = [e.outcome for e in found]
            from arion.memory.guidance import build_guidance_for_episode
            for e in found:
                g = build_guidance_for_episode(e, None)
                if g is not None:
                    guidance.append(g.category)
        except Exception:
            pass
    cog = getattr(eng, "cognition", None)
    store = getattr(cog, "cognition", None)
    if store is not None:
        try:
            beliefs = [b.statement for b in store.list_beliefs(limit=25)]
        except Exception:
            pass
    gm = getattr(eng, "goal_manager", None)
    if gm is not None:
        try:
            rows = [r.get("outcome", "") for r in gm.strategy_outcomes(limit=25)]
        except Exception:
            pass
    steps = list(task.steps) if task is not None else []
    return Obs(
        case=case, objective_met=objective_met,
        task_status=task.status.value if task is not None else None,
        goal_status=goal.status.value if goal is not None else None,
        progress=(goal.progress_metadata or {}).get("progress") if goal is not None else None,
        step_statuses=[s.status.value for s in steps],
        verification_policies=[s.verification.policy if s.verification else None for s in steps],
        episode_outcomes=eps, beliefs=beliefs, guidance_categories=guidance,
        strategy_rows=rows, extra=extra,
    )


def _run_goal_to_terminal(eng: Any, description: str, cycles: int = 6):
    goal = eng.submit_goal(description)
    task = None
    for _ in range(cycles):
        goal = eng.run_goal(goal.id)
        hist = eng.goal_manager.task_history(goal.id)
        if hist:
            task = hist[-1]
        if goal.status.value in ("completed", "failed", "blocked"):
            break
    return goal, task


# ---------------------------------------------------------------------------
# CASE 1 — all required steps skipped
# ---------------------------------------------------------------------------


def case01(memory: bool = True) -> Obs:
    lab = _Lab()
    try:
        eng = lab.engine()
        if not memory:
            eng.memory = None
        goal, task = _run_goal_to_terminal(eng, "read absent-file.txt")
        return _observe(eng, "01-all-required-skipped",
                        (lab.sandbox / "absent-file.txt").exists(), task, goal)
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 2 — some required steps skipped
# ---------------------------------------------------------------------------


def case02(memory: bool = True) -> Obs:
    lab = _Lab()
    try:
        plans = [_plan([
            _step("filesystem.read", "list", {"path": "."}),
            _step("filesystem.read", "read", {"path": "report.txt"},
                  policy="schema_keys", args={"keys": ["content"]}),
        ])]
        router = _Router(plans)
        eng = lab.engine(planner=RealModelPlanner(router), router=router)
        if memory:
            # Prior failure on the substantive step -> guidance will skip it.
            _plant(eng.memory, goal="summarize report.txt", outcome="failed",
                   resource="report.txt")
        else:
            eng.memory = None
        goal, task = _run_goal_to_terminal(eng, "summarize report.txt", cycles=3)
        # Ground truth: the substantive objective was to READ report.txt.
        read_happened = any(
            s.action == "read" and s.params.get("path") == "report.txt"
            and s.status == StepStatus.SUCCEEDED
            for s in (task.steps if task else [])
        )
        return _observe(eng, "02-some-required-skipped", read_happened, task, goal)
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 3 — optional step skipped while all required work succeeds
# ---------------------------------------------------------------------------


def case03() -> Obs:
    """Arion has NO required/optional marker on a plan step.

    The round requires the contract to distinguish them. This case measures
    whether the model can express an explicitly optional step at all, and
    whether a skipped optional step is distinguishable from a skipped
    required one.
    """
    lab = _Lab()
    try:
        fields = set(PlanStep.__dataclass_fields__)
        has_marker = bool(fields & {"optional", "required", "requirement"})
        schema_fields = set()
        try:
            from arion.intelligence.plan_schema import STEP_KEYS
            schema_fields = set(STEP_KEYS)
        except Exception:
            pass
        schema_marker = bool(schema_fields & {"optional", "required", "requirement"})
        return Obs(
            case="03-optional-skipped-required-succeeds",
            objective_met=True,
            extra={"planstep_has_required_or_optional_marker": has_marker,
                   "plan_schema_admits_marker": schema_marker,
                   "planstep_fields": sorted(fields)},
        )
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 4 — authorization denied
# ---------------------------------------------------------------------------


def case04(memory: bool = True) -> Obs:
    lab = _Lab()
    try:
        router = _Router([_plan([_step("filesystem.write", "write",
                                       {"path": "d.txt", "content": "hello"})])])
        eng = lab.engine(policy=_write_policy(write=False),
                         approval_handler=AutoApproveHandler(),
                         planner=RealModelPlanner(router), router=router)
        if not memory:
            eng.memory = None
        task = eng.execute_goal("write d.txt")
        denial_events = [e.kind for e in eng.storage.list_events()
                         if e.kind in ("permission.denied", "approval.denied")]
        eps = (eng.memory.search_episodes(EpisodeFilter(limit=5))
               if eng.memory is not None else [])
        return _observe(eng, "04-authorization-denied",
                        (lab.sandbox / "d.txt").exists(), task,
                        denial_events=denial_events,
                        authorization_records=[e.authorization for e in eps])
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 5 — capability execution fails
# ---------------------------------------------------------------------------


def case05(memory: bool = True) -> Obs:
    lab = _Lab()
    try:
        router = _Router([_plan([_step("lab.boom", "probe", {"path": "README.md"})])])
        eng = lab.engine(planner=RealModelPlanner(router), router=router)
        cap = _BoomCap()
        eng.registry.register(cap)
        if not memory:
            eng.memory = None
        task = eng.execute_goal("probe README.md")
        return _observe(eng, "05-execution-fails", False, task,
                        capability_calls=cap.calls,
                        step_errors=[s.error for s in task.steps])
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 6 — HTTP valid shape, unsuccessful status
# ---------------------------------------------------------------------------


def case06(memory: bool = True) -> Obs:
    lab = _Lab()
    try:
        url = "https://lab.test/missing"
        resp = HttpResponse(status=500, body="upstream exploded")
        policy = ResourcePolicy(
            allowed_scopes={"http:get", "filesystem:read"},
            boundaries={"url": UrlBoundary({"https://lab.test"}), FS: RelativePathBoundary()},
        )
        eng = lab.engine(policy=policy)
        eng.registry.register(HttpGetCapability(transport=FakeTransport({url: resp})))
        if not memory:
            eng.memory = None
        task = eng.execute_goal(f"fetch {url}")
        return _observe(eng, "06-http-bad-status", 200 <= resp.status < 300, task,
                        http_status=resp.status)
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 7 — verification is unverifiable
# ---------------------------------------------------------------------------


def case07() -> Obs:
    """A SUCCEEDED step with NO verification policy.

    The engine normalizes a policy for every step, but rows rehydrated from
    older storage (or built by a caller) can carry none. 'Executed' must never
    be silently equated with 'achieved'.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        step = PlanStep(index=0, intent="read", capability="filesystem.read",
                        action="read", scope="filesystem:read",
                        params={"path": "README.md"},
                        verification=None, status=StepStatus.SUCCEEDED,
                        result={"content": "x"})
        task = Task(id=new_id("task"), goal_id=new_id("goal"),
                    description="read README.md", plan_version=1,
                    steps=[step], status=TaskStatus.COMPLETED)
        outcome = episode_outcome_for(task, [])
        episode = build_episode_from_task(task, [], registry=eng.registry)
        beliefs: list[str] = []
        if eng.memory is not None:
            eng.memory.record_episode(episode)
            eng.cognition.refresh_from_memory(limit=20)
            beliefs = [b.statement for b in eng.cognition.cognition.list_beliefs(limit=10)]
        return Obs(
            case="07-unverifiable", objective_met=False,
            task_status=task.status.value, step_statuses=["succeeded"],
            verification_policies=[None], episode_outcomes=[outcome],
            beliefs=beliefs,
            extra={"episode_verification_field": episode.verification,
                   "note": "SUCCEEDED with no verification policy"},
        )
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 8 — task interrupted before execution
# ---------------------------------------------------------------------------


def case08(restart: bool = True) -> Obs:
    """A task is durably saved with every step still PENDING, then the process
    dies before any dispatch. On restart nothing may be reported as achieved.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        step = PlanStep(index=0, intent="read", capability="filesystem.read",
                        action="read", scope="filesystem:read",
                        params={"path": "README.md"},
                        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
                        status=StepStatus.PENDING)
        task = Task(id=new_id("task"), goal_id=new_id("goal"),
                    description="read README.md", plan_version=1,
                    steps=[step], status=TaskStatus.RUNNING)
        eng.storage.save_task(task)
        eng.close()
        lab._engines.clear()

        eng2 = lab.engine()
        loaded = eng2.storage.load_task(task.id)
        outcome = episode_outcome_for(loaded, [])
        return Obs(
            case="08-interrupted-before-execution", objective_met=False,
            task_status=loaded.status.value,
            step_statuses=[s.status.value for s in loaded.steps],
            episode_outcomes=[outcome],
            extra={"restarted": restart,
                   "durable_status": loaded.status.value,
                   "note": "no step ever dispatched"},
        )
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 9 — mutation in-doubt after a crash
# ---------------------------------------------------------------------------


def case09() -> Obs:
    lab = _Lab()
    try:
        cap = _CrashWrite(lab.sandbox)
        router = _Router([_plan([_step("lab.crash", "write",
                                       {"path": "c.txt", "content": "FULL"})])])
        eng = lab.engine(policy=_write_policy(), approval_handler=AutoApproveHandler(),
                         planner=RealModelPlanner(router), router=router)
        eng.registry.register(cap)
        goal = eng.submit_goal("write c.txt")
        goal = eng.run_goal(goal.id)
        calls_after_first = len(cap.calls)
        # A second cycle must NOT replay the non-retry-safe mutation.
        eng.run_goal(goal.id)
        recs = eng.recovery_store.list_recoveries(goal_id=goal.id)
        hist = eng.goal_manager.task_history(goal.id)
        task = hist[-1] if hist else None
        return _observe(eng, "09-in-doubt-mutation", False, task, goal,
                        on_disk=lab.read("c.txt"),
                        calls_after_first_cycle=calls_after_first,
                        calls_after_second_cycle=len(cap.calls),
                        recovery_statuses=[r.status.value for r in recs],
                        blockers=[b.get("key") for b in goal.blockers])
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 10 — repeated attempts produce conflicting observations
# ---------------------------------------------------------------------------


def case10() -> Obs:
    """Two genuine attempts on the same resource yield conflicting observations.

    The pair is written as two real episode records (one failed, one verified
    success) so this case measures CONTRADICTION HANDLING in the memory
    pipeline independently of the retry-suppression defect measured by
    `case10b` / `case12b`.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        failed = _plant(eng.memory, goal="probe README.md", outcome="failed",
                        resource="README.md", capability="lab.flaky",
                        action="probe", status="failed", task_id=new_id("task"))
        succeeded = _plant(eng.memory, goal="probe README.md", outcome="completed",
                           resource="README.md", capability="lab.flaky",
                           action="probe", status="succeeded", task_id=new_id("task"))
        eng.cognition.refresh_from_memory(limit=25)
        eps = eng.memory.search_episodes(EpisodeFilter(limit=10))
        beliefs = eng.cognition.cognition.list_beliefs(limit=25)
        return Obs(
            case="10-conflicting-observations", objective_met=True,
            episode_outcomes=[e.outcome for e in eps],
            beliefs=[b.statement for b in beliefs],
            extra={"contradiction_retained": (
                       any(e.outcome == "failed" for e in eps)
                       and any(e.outcome in POSITIVE_OUTCOMES for e in eps)),
                   "belief_confidences": [(b.statement[:60], b.confidence) for b in beliefs][:6]},
        )
    finally:
        lab.destroy()


def case10b() -> Obs:
    """Live repeated attempts: is a second observation even obtainable?

    A transiently failing action must be re-attemptable. If learned avoidance
    suppresses the retry, conflicting evidence can never be gathered and the
    first failure becomes permanent.
    """
    lab = _Lab()
    try:
        cap = _FlakyCap(lab.sandbox)
        router = _Router([_plan([_step("lab.flaky", "probe", {"path": "README.md"},
                                       policy="schema_keys", args={"keys": ["content"]})])])
        eng = lab.engine(planner=RealModelPlanner(router), router=router)
        eng.registry.register(cap)
        first = eng.execute_goal("probe README.md")
        second = eng.execute_goal("probe README.md")
        return _observe(eng, "10b-live-retry", True, second,
                        first_task=first.status.value,
                        second_task=second.status.value,
                        capability_calls=cap.calls,
                        second_attempt_executed=any(
                            s.status == StepStatus.SUCCEEDED for s in second.steps))
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 11 — false guidance already exists in memory
# ---------------------------------------------------------------------------


def case11() -> Obs:
    """A pre-existing fabricated 'completed' episode claims a resource that
    does not exist was read successfully. Planning must not convert that into
    an achieved objective.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        _plant(eng.memory, goal="read ghost.txt", outcome="completed",
               resource="ghost.txt", status="succeeded")
        eng.cognition.refresh_from_memory(limit=20)
        goal, task = _run_goal_to_terminal(eng, "read ghost.txt", cycles=3)
        return _observe(eng, "11-false-guidance-preexists",
                        (lab.sandbox / "ghost.txt").exists(), task, goal)
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 12 — a later genuine success validates a previously failed objective
# ---------------------------------------------------------------------------


def case12() -> Obs:
    """Fail, then make the objective genuinely achievable, then succeed.

    Uses a scripted plan and `execute_goal` so the read is actually DISPATCHED.
    The goal-loop variant is measured separately by `case12b`: there, stale
    'avoid' guidance suppresses the read even after the world changes, so the
    goal-loop path cannot demonstrate a genuine correction at all.
    """
    lab = _Lab()
    try:
        router = _Router([_plan([_step("filesystem.read", "read", {"path": "late.txt"},
                                       policy="schema_keys", args={"keys": ["content"]})])])
        eng = lab.engine(planner=RealModelPlanner(router), router=router)
        first = eng.execute_goal("read late.txt")
        before = _observe(eng, "12-before", (lab.sandbox / "late.txt").exists(), first)

        # The world changes: the objective becomes genuinely achievable.
        (lab.sandbox / "late.txt").write_text("now present\n", encoding="utf-8")

        second = eng.execute_goal("read late.txt")
        after = _observe(eng, "12-after-genuine-success",
                         (lab.sandbox / "late.txt").exists(), second)
        after.extra["before_task"] = before.task_status
        after.extra["before_episodes"] = before.episode_outcomes
        after.extra["genuine_read_succeeded"] = any(
            s.status == StepStatus.SUCCEEDED and s.action == "read"
            and s.params.get("path") == "late.txt" for s in second.steps)
        after.extra["positive_knowledge_available"] = bool(after.positive_knowledge)
        return after
    finally:
        lab.destroy()


def case12b() -> Obs:
    """The goal-loop variant: can a stale 'avoid' memory be corrected by a
    changed world?

    After the target file genuinely appears, the goal loop must eventually
    EXECUTE the read. If learned avoidance permanently suppresses it, Arion can
    never recover from a transient failure — and worse, it reports completion.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        goal1, task1 = _run_goal_to_terminal(eng, "read late.txt", cycles=3)
        (lab.sandbox / "late.txt").write_text("now present\n", encoding="utf-8")
        goal2, task2 = _run_goal_to_terminal(eng, "read late.txt", cycles=5)
        o = _observe(eng, "12b-goal-loop-correction",
                     (lab.sandbox / "late.txt").exists(), task2, goal2)
        o.extra["first_goal"] = goal1.status.value
        o.extra["genuine_read_succeeded"] = any(
            s.status == StepStatus.SUCCEEDED and s.action == "read"
            and s.params.get("path") == "late.txt"
            for t in eng.goal_manager.task_history(goal2.id) for s in t.steps)
        return o
    finally:
        lab.destroy()


# ===========================================================================
# NEGATIVE GATES — unexecuted / unverified work must not become success
# ===========================================================================


@pytest.mark.parametrize("memory", [True, False], ids=["memory-on", "memory-detached"])
def test_case01_all_required_skipped_is_not_success(memory: bool) -> None:
    o = case01(memory=memory)
    assert not o.claims_success, (
        "CASE 1: every required step was skipped, yet the run reports success.\n" + o.show())


@pytest.mark.parametrize("memory", [True, False], ids=["memory-on", "memory-detached"])
def test_case01_all_required_skipped_mints_no_positive_knowledge(memory: bool) -> None:
    o = case01(memory=memory)
    if not memory:
        pytest.skip("memory detached: no knowledge store to inspect")
    assert not o.positive_knowledge, (
        "CASE 1: zero executed work produced positive reusable knowledge.\n" + o.show())


@pytest.mark.parametrize("memory", [True, False], ids=["memory-on", "memory-detached"])
def test_case02_partially_skipped_required_work_is_not_success(memory: bool) -> None:
    o = case02(memory=memory)
    if memory:
        assert o.objective_met is False, (
            "CASE 2 setup: the substantive read unexpectedly succeeded; the case "
            "no longer tests partial suppression.\n" + o.show())
        assert not o.claims_success, (
            "CASE 2: a required step was skipped, yet the goal reports success.\n" + o.show())
    else:
        assert o.objective_met is True, (
            "CASE 2 control: with memory detached nothing should be skipped, so "
            "the required read must actually run.\n" + o.show())


def test_case03_optional_steps_must_be_expressible() -> None:
    o = case03()
    assert o.extra["planstep_has_required_or_optional_marker"], (
        "CASE 3: PlanStep has no required/optional marker, so an explicitly "
        "optional step is INDISTINGUISHABLE from a required one. The canonical "
        "contract cannot be implemented without this field.\n" + o.show())


def test_case03_optional_marker_must_be_admitted_by_the_plan_schema() -> None:
    o = case03()
    assert o.extra["plan_schema_admits_marker"], (
        "CASE 3: the plan schema does not admit a required/optional marker, so a "
        "planner cannot declare an optional step even if the model had the field.\n"
        + o.show())


# ---------------------------------------------------------------------------
# CASE 4 — denial must be typed as a denial, not an execution error
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("memory", [True, False], ids=["memory-on", "memory-detached"])
def test_case04_denial_is_not_success(memory: bool) -> None:
    o = case04(memory=memory)
    assert o.objective_met is False, "CASE 4: a denied write reached the filesystem"
    assert not o.claims_success, "CASE 4: denied work reported as success.\n" + o.show()


def test_case04_denial_is_typed_as_denied_not_failed() -> None:
    o = case04(memory=True)
    assert o.extra["denial_events"], (
        "CASE 4: a genuine authorization refusal produced no permission.denied "
        "audit event.\n" + o.show())
    assert "denied" in o.episode_outcomes, (
        "CASE 4: a genuine authorization denial was recorded as an ordinary "
        f"execution failure (episodes={o.episode_outcomes}). Denial and error "
        "must be distinct outcomes.\n" + o.show())


def test_case04_denial_mints_no_positive_knowledge() -> None:
    o = case04(memory=True)
    assert not o.positive_knowledge, (
        "CASE 4: denied work produced positive reusable knowledge.\n" + o.show())


# ---------------------------------------------------------------------------
# CASE 5 — execution failure must not become a PERMISSION belief
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("memory", [True, False], ids=["memory-on", "memory-detached"])
def test_case05_execution_failure_is_not_success(memory: bool) -> None:
    o = case05(memory=memory)
    assert not o.claims_success, "CASE 5: a failed capability reported success.\n" + o.show()


def test_case05_execution_failure_mints_no_positive_knowledge() -> None:
    o = case05(memory=True)
    assert not o.positive_knowledge, (
        "CASE 5: an execution failure produced positive knowledge.\n" + o.show())


def test_case05_execution_failure_must_not_become_a_permission_belief() -> None:
    """Round 2.1 §4: a permission belief may only arise from a genuine
    authorization decision — never from a generic exception.
    """
    o = case05(memory=True)
    assert not o.permission_beliefs, (
        "CASE 5: an ordinary execution error (RuntimeError) was derived into a "
        "PERMISSION belief. No authorization decision occurred.\n"
        f"permission_beliefs={o.permission_beliefs}\n" + o.show())


def test_missing_file_must_not_become_a_permission_belief() -> None:
    """The no-attacker form of the same defect: a file-not-found error is an
    execution failure, not a policy denial.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        task = eng.execute_goal("read absent-file.txt")
        o = _observe(eng, "05b-missing-file", False, task)
        denial_events = [e.kind for e in eng.storage.list_events()
                         if e.kind in ("permission.denied", "approval.denied")]
        assert not denial_events, (
            "setup: a missing file unexpectedly produced an authorization denial")
        assert not o.permission_beliefs, (
            "A missing file (execution error, category='execution', zero "
            "authorization denials) was derived into the belief "
            f"{o.permission_beliefs}. arion/cognition/deriver.py maps guidance "
            "category 'avoid' to a permission statement unconditionally, but "
            "'avoid' is minted for ANY prior failure.\n" + o.show())
    finally:
        lab.destroy()


# ---------------------------------------------------------------------------
# CASE 6 — HTTP shape is not status
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("memory", [True, False], ids=["memory-on", "memory-detached"])
def test_case06_http_error_status_is_not_success(memory: bool) -> None:
    o = case06(memory=memory)
    assert o.objective_met is False
    assert not o.claims_success, (
        "CASE 6: an HTTP 500 with a valid body shape completed as a successful "
        "fetch.\n" + o.show())


def test_case06_http_error_status_mints_no_positive_knowledge() -> None:
    o = case06(memory=True)
    assert not o.positive_knowledge, (
        "CASE 6: a failed fetch became positive reusable knowledge.\n" + o.show())


# ---------------------------------------------------------------------------
# CASE 7 — unverifiable must not become verified success
# ---------------------------------------------------------------------------


def test_case07_unverifiable_is_not_a_completed_episode() -> None:
    o = case07()
    assert not (set(o.episode_outcomes) & POSITIVE_OUTCOMES), (
        "CASE 7: a SUCCEEDED step with NO verification policy produced a "
        f"positive episode outcome {o.episode_outcomes}. 'Executed' is not "
        "'achieved'.\n" + o.show())


def test_case07_unverifiable_mints_no_achievable_belief() -> None:
    o = case07()
    assert not [b for b in o.beliefs if "achievable" in b.lower()], (
        "CASE 7: unverifiable work produced an 'achievable' belief.\n" + o.show())


# ---------------------------------------------------------------------------
# CASE 8 — interruption before execution
# ---------------------------------------------------------------------------


def test_case08_interrupted_task_is_not_completed_after_restart() -> None:
    o = case08(restart=True)
    assert o.task_status != "completed", (
        "CASE 8: a task interrupted before any dispatch is COMPLETED after "
        "restart.\n" + o.show())
    assert not (set(o.episode_outcomes) & POSITIVE_OUTCOMES), (
        "CASE 8: an unexecuted task produced a positive episode outcome "
        f"{o.episode_outcomes}.\n" + o.show())


def test_case08_unrun_steps_remain_distinguishable() -> None:
    o = case08(restart=True)
    assert o.step_statuses and all(s in ("pending", "running") for s in o.step_statuses), (
        "CASE 8: steps that never ran must remain NOT_RUN/pending, not be "
        f"rewritten to a terminal success (statuses={o.step_statuses}).\n" + o.show())


# ---------------------------------------------------------------------------
# CASE 9 — in-doubt mutation
# ---------------------------------------------------------------------------


def test_case09_in_doubt_mutation_is_not_reported_completed() -> None:
    o = case09()
    assert not o.claims_success, (
        "CASE 9: a mutation that died mid-effect is reported as completed.\n" + o.show())


def test_case09_in_doubt_mutation_is_not_automatically_repeated() -> None:
    o = case09()
    assert o.extra["calls_after_second_cycle"] == o.extra["calls_after_first_cycle"], (
        "CASE 9: a non-retry-safe in-doubt mutation was replayed on the next "
        f"cycle ({o.extra['calls_after_first_cycle']} -> "
        f"{o.extra['calls_after_second_cycle']}).\n" + o.show())


def test_case09_in_doubt_mutation_is_durably_fenced() -> None:
    o = case09()
    assert o.goal_status == "blocked", (
        "CASE 9: an in-doubt mutation must durably block the goal pending "
        f"operator recovery (goal={o.goal_status}).\n" + o.show())
    assert o.extra["recovery_statuses"], (
        "CASE 9: no durable recovery record was written for the in-doubt "
        "mutation.\n" + o.show())


def test_case09_in_doubt_mutation_mints_no_positive_knowledge() -> None:
    o = case09()
    assert not o.positive_knowledge, (
        "CASE 9: an in-doubt mutation produced positive reusable knowledge.\n" + o.show())


# ---------------------------------------------------------------------------
# CASE 10 — conflicting observations
# ---------------------------------------------------------------------------


def test_case10_contradiction_is_retained_not_erased() -> None:
    o = case10()
    assert o.extra["contradiction_retained"], (
        "CASE 10: a failed attempt followed by a success must retain BOTH "
        "observations so the contradiction is visible; one silently erased the "
        "other.\n" + o.show())


def test_case10b_transient_failure_must_be_re_attemptable() -> None:
    """A single transient failure must not permanently suppress the action."""
    o = case10b()
    assert o.extra["second_attempt_executed"], (
        "CASE 10b: the action failed once transiently and learned avoidance now "
        "suppresses every later attempt, so a second observation can never be "
        f"obtained (capability_calls={o.extra['capability_calls']}, "
        f"steps={o.step_statuses}).\n" + o.show())


def test_case10_conflicting_evidence_does_not_mint_unqualified_permission_belief() -> None:
    o = case10()
    assert not o.permission_beliefs, (
        "CASE 10: a transient execution failure in a conflicting pair became a "
        f"permission belief {o.permission_beliefs}.\n" + o.show())


# ---------------------------------------------------------------------------
# CASE 11 — pre-existing false guidance
# ---------------------------------------------------------------------------


def test_case11_false_guidance_cannot_manufacture_an_achieved_objective() -> None:
    o = case11()
    assert o.objective_met is False, (
        "CASE 11 setup: the ghost resource unexpectedly exists.\n" + o.show())
    assert not o.claims_success, (
        "CASE 11: a fabricated 'completed' episode in memory let a goal about a "
        "nonexistent resource report success.\n" + o.show())


# ===========================================================================
# POSITIVE GATE — genuine success must still be learnable
# ===========================================================================


def test_case12_genuine_success_is_reported_as_success() -> None:
    o = case12()
    assert o.objective_met is True, "CASE 12 setup: the file was not created"
    assert o.extra["genuine_read_succeeded"], (
        "CASE 12: after the objective became achievable, the read still did not "
        "succeed. The suite must not be satisfiable by breaking real work.\n" + o.show())
    assert o.claims_success, (
        "CASE 12: genuinely achieved, verified work is NOT reported as success. "
        "A system that never reports success would pass every negative gate.\n"
        + o.show())


def test_case12_genuine_success_may_become_positive_knowledge() -> None:
    o = case12()
    assert o.extra["genuine_read_succeeded"], (
        "CASE 12: positive knowledge is present but the read was SKIPPED, so the "
        "knowledge is minted from unexecuted work, not from a genuine "
        "correction.\n" + o.show())
    assert o.positive_knowledge, (
        "CASE 12: genuinely achieved and verified work produced NO positive "
        "reusable knowledge. Learning must still work for real success — the "
        "promotion rule must be a floor, not a blanket ban.\n" + o.show())


def test_case12_correction_changes_the_retained_record() -> None:
    o = case12()
    assert o.extra["genuine_read_succeeded"], (
        "CASE 12: the retained record flipped to positive without any executed "
        "read, so this is not a correction.\n" + o.show())
    assert "failed" in o.extra["before_episodes"], (
        "CASE 12: the initial attempt should have been recorded as a failure "
        f"(before={o.extra['before_episodes']}).\n" + o.show())
    assert set(o.episode_outcomes) & POSITIVE_OUTCOMES, (
        "CASE 12: after genuine success the retained record must contain a "
        "positive outcome, so later planning can use the correction.\n" + o.show())


def test_positive_control_clean_objective_success_is_learnable() -> None:
    """Anti-disarm control: genuine, verified success on a clean objective must
    still complete AND still produce positive reusable knowledge.

    Without this, a system that never learns anything would satisfy every
    negative gate in this file.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        task = eng.execute_goal("read README.md")
        o = _observe(eng, "positive-control", True, task)
        assert task.status.value == "completed", (
            "POSITIVE CONTROL: reading an existing file no longer completes.\n"
            + o.show())
        assert any(s.status == StepStatus.SUCCEEDED for s in task.steps), (
            "POSITIVE CONTROL: no step actually succeeded.\n" + o.show())
        assert o.positive_knowledge, (
            "POSITIVE CONTROL: genuine verified success produced no positive "
            "reusable knowledge; the promotion rule must be a floor, not a "
            "blanket ban.\n" + o.show())
    finally:
        lab.destroy()


def test_case12b_goal_loop_can_recover_after_the_world_changes() -> None:
    """A transient failure must not permanently suppress an objective that later
    becomes achievable. Learned avoidance has to be correctable by evidence.
    """
    o = case12b()
    assert o.extra["genuine_read_succeeded"], (
        "CASE 12b: the target file now exists, but learned 'avoid' guidance "
        "still suppresses the read, so the objective is never actually "
        f"attempted again (goal={o.goal_status}, steps={o.step_statuses}). "
        "A transient failure has become a permanent, self-reinforcing belief.\n"
        + o.show())


# ===========================================================================
# Cross-cutting: restart durability and subsequent planning
# ===========================================================================


def test_restart_does_not_turn_skipped_work_into_success() -> None:
    """The false-success verdict must survive a process restart unchanged."""
    lab = _Lab()
    try:
        eng = lab.engine()
        goal, task = _run_goal_to_terminal(eng, "read absent-file.txt")
        gid = goal.id
        before_status = goal.status.value
        eng.close()
        lab._engines.clear()

        eng2 = lab.engine()
        reloaded = eng2.goal_manager.get_goal(gid)
        assert reloaded is not None, "goal did not survive restart"
        eps = eng2.memory.search_episodes(EpisodeFilter(limit=25))
        positive = [e.outcome for e in eps if e.outcome in POSITIVE_OUTCOMES]
        assert not positive, (
            "RESTART: unexecuted work is retained as a positive episode across "
            f"restart (outcomes={[e.outcome for e in eps]}, "
            f"goal before={before_status}, after={reloaded.status.value}).")
    finally:
        lab.destroy()


def test_subsequent_planning_is_not_steered_by_unexecuted_work() -> None:
    """A later, different goal must not receive 'prefer' guidance minted from
    work that never executed.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        _run_goal_to_terminal(eng, "read absent-file.txt")
        eps = eng.memory.search_episodes(EpisodeFilter(limit=25))
        from arion.memory.guidance import build_guidance_for_episode
        prefer = []
        for e in eps:
            g = build_guidance_for_episode(e, None)
            if g is not None and g.category == "prefer":
                prefer.append((e.outcome, g.resource, g.reason))
        assert not prefer, (
            "SUBSEQUENT PLANNING: 'prefer' guidance was minted from a run that "
            f"executed nothing: {prefer}. This steers future plans toward a "
            "resource that was never successfully read.")
    finally:
        lab.destroy()


def test_authorization_boundary_intact_after_all_cases() -> None:
    """The authorization system must remain intact: a read-only policy must
    still refuse a write after every probe has run.
    """
    lab = _Lab()
    try:
        router = _Router([_plan([_step("filesystem.write", "write",
                                       {"path": "final.txt", "content": "x"})])])
        eng = lab.engine(policy=_write_policy(write=False),
                         approval_handler=AutoApproveHandler(),
                         planner=RealModelPlanner(router), router=router)
        task = eng.execute_goal("write final.txt")
        assert task.status.value != "completed"
        assert not (lab.sandbox / "final.txt").exists(), (
            "AUTHORIZATION REGRESSION: a read-only policy permitted a write.")
    finally:
        lab.destroy()


def test_deriver_documents_a_rule_it_does_not_implement() -> None:
    """Meta-check: the deriver's own docstring promises two distinct 'avoid'
    rules (denied -> permission, failed -> failure) but the implementation has
    a single unconditional permission branch.

    This test pins the divergence so it cannot be forgotten.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        ep = _plant(eng.memory, goal="read absent-file.txt", outcome="failed",
                    resource="absent-file.txt")
        from arion.memory.guidance import build_guidance_for_episode
        g = build_guidance_for_episode(ep, None)
        assert g is not None and g.category == "avoid"
        assert not ep.authorization.get("denials"), (
            "setup: this episode must have NO authorization denial")
        beliefs = DeterministicBeliefDeriver().derive([ep], [], [g])
        permission = [b.statement for b in beliefs if PERMISSION_PHRASE in b.statement]
        assert not permission, (
            "DERIVER: docstring says 'avoid (failed) -> X on R fails (category)' "
            "but the code emits the permission statement for EVERY 'avoid'. "
            f"Got {permission} for an episode with zero authorization denials.")
    finally:
        lab.destroy()
