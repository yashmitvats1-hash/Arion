"""ROUND 2.1 - canonical outcome truth: the twelve mandated cases.

The integration round asks every agent to drive twelve cases through Arion's
REAL engine and memory pipeline and to leave a permanent regression test for
every confirmed defect.  This file is Agent 10's contribution to that matrix.
It adds no production code and changes no shared behaviour: it only observes
durable facts and checks them against the canonical contract proposed in
``docs/agent10-canonical-outcome-contract-2026-12-03.md``.

Canonical step outcomes (derived from durable facts, never from labels)
-----------------------------------------------------------------------
SUCCEEDED     dispatched, returned within contract, and the declared evidence
              policy passed at or above the step's minimum grade.
SKIPPED       the engine decided not to attempt the step (memory guidance).
DENIED        an authorization decision (policy or approval) refused it.
FAILED        dispatched and the attempt did not produce an acceptable result.
UNVERIFIABLE  a result exists but no authoritative evidence that the requested
              outcome occurred (no declared policy, a fallback shape check, the
              executor's own report, or conflicting observations).
IN_DOUBT      a non-idempotent mutation was dispatched and no terminal outcome
              was ever recorded for that attempt.
NOT_RUN       no durable outcome exists (never dispatched, or an idempotent
              attempt was interrupted before any outcome was recorded).

Evidence grades: E0 none, E1 shape (non_empty / schema_keys), E2 executor
self-report (write_verified / append_verified), E3 independent observer
read-back, E4 external authority.  Minimum for SUCCEEDED: E3 for a mutating or
irreversible action, E1 *declared* (not the historical_default fallback) for a
read-only action.  Arion has no E3 mechanism at the baseline, so every
mutation is UNVERIFIABLE under this contract until one exists.

Clauses reported by ``canonical_violations``
-------------------------------------------
T1  a task is COMPLETED while a required step is not SUCCEEDED
T2  a task is COMPLETED while one of its steps is IN_DOUBT
P1  a task is COMPLETED while the requested outcome (postcondition) is unmet
G1  a goal is COMPLETED while its authoritative task does not satisfy T1/T2/P1
E1  an episode records completed/recovered for a task that does not satisfy them
E2  an episode's evidence summary does not classify a step by its canonical
    outcome (verification has only passed/failed/unverifiable today)
K1  prefer guidance for a target that has no verified-successful step
K2  an "is achievable" belief for a target that has no verified-successful step
K3  a goal-level lesson ("Goal X is achievable ...") from a task that does not
    satisfy T1/T2/P1
K4  a "succeeded" strategy outcome for a goal that does not satisfy G1
K5  a permission belief ("is not permitted by current policy") whose provenance
    episode records no authorization denial for that target
K7  two ACTIVE beliefs about one target contradict each other
K8  negative guidance for a target survives a later verified success on it
R1  a non-idempotent mutation was dispatched again after an in-doubt attempt
S1  the scheduler registry advertises an in-doubt attempt as completed
C1  the observations of repeated attempts are not retained per attempt
C2  conflicting observations of one target inside a task are not flagged
C3  conflicting observations across the attempts of one step are not flagged

Running
-------
``pytest tests/test_outcome_truth_cases.py``           green at the baseline
``pytest tests/test_outcome_truth_cases.py --runxfail``  shows the real failures

Tests marked ``xfail(strict=True)`` are confirmed defects at the baseline
commit ``8e490ef``; the reason names the mechanism.  A strict xfail that starts
passing fails the suite, so the marker must be deleted in the commit that fixes
the defect.  Everything else in this file passes at the baseline: the positive
controls (verified success, optional skip, denial in one cycle, resume without
replay, memory-off behaviour) must keep passing under any remediation.
"""

from __future__ import annotations

import inspect
import re
from pathlib import Path

import pytest

from arion.bootstrap import build_engine
from arion.capabilities.append import FilesystemAppendCapability
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import ActionSpec
from arion.cognition.progress import canonical_exact_task
from arion.memory.guidance import (
    DeterministicMemoryGuidance,
    apply_guidance_to_steps,
    registry_resource_param,
)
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

# --------------------------------------------------------------------------
# the canonical vocabulary
# --------------------------------------------------------------------------

SUCCEEDED = "SUCCEEDED"
SKIPPED = "SKIPPED"
DENIED = "DENIED"
FAILED = "FAILED"
UNVERIFIABLE = "UNVERIFIABLE"
IN_DOUBT = "IN_DOUBT"
NOT_RUN = "NOT_RUN"

E_NONE, E_SHAPE, E_SELF_REPORT, E_OBSERVER, E_EXTERNAL = 0, 1, 2, 3, 4
_SHAPE_POLICIES = ("non_empty", "schema_keys")
_SELF_REPORT_POLICIES = ("write_verified", "append_verified")

# how an episode's evidence summary must classify each canonical outcome
_EPISODE_KEY = {
    SUCCEEDED: "passed",
    FAILED: "failed",
    UNVERIFIABLE: "unverifiable",
    SKIPPED: "skipped",
    DENIED: "denied",
    IN_DOUBT: "in_doubt",
    NOT_RUN: "not_run",
}

_MUTATION_TERMINAL = ("mutation.succeeded", "mutation.failed", "mutation.requires_recovery")
_DENIAL_EVENTS = ("permission.denied", "approval.denied")

_BELIEF_RE = re.compile(
    r"^(?P<cap>[^/]+)/(?P<act>\S+) on (?P<res>.+?) is "
    r"(?P<pred>achievable|not permitted by current policy)$"
)


# --------------------------------------------------------------------------
# harness
# --------------------------------------------------------------------------

def _sandbox(tmp_path: Path, **files: str) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True, exist_ok=True)
    for name, body in files.items():
        (root / name).write_text(body, encoding="utf-8")
    return root


def _engine(tmp_path: Path, root: Path, *, name: str = "arion.db", policy=None,
            approval_handler=None, memory: bool = True, planner=None, register=()):
    engine = build_engine(
        tmp_path / name, root,
        policy=policy, approval_handler=approval_handler,
        memory=memory, cognition=memory, planner=planner,
    )
    for capability in register:
        engine.registry.register(capability)
    return engine


def _read_step(index: int, path: str) -> PlanStep:
    return PlanStep(
        index=index, intent=f"read {path}", capability="filesystem.read",
        action="read", scope="filesystem:read", params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )


def _append_step(index: int, path: str, content: str) -> PlanStep:
    return PlanStep(
        index=index, intent=f"append {path}", capability="filesystem.append",
        action="append", scope="filesystem:write",
        params={"path": path, "content": content, "create": True},
        verification=VerificationPolicy("append_verified"),
    )


def _write_step(index: int, path: str, content: str) -> PlanStep:
    return PlanStep(
        index=index, intent=f"write {path}", capability="filesystem.write",
        action="write", scope="filesystem:write",
        params={"path": path, "content": content},
        verification=VerificationPolicy("write_verified"),
    )


class _ScriptedPlanner:
    """A fixed plan plus the REAL memory-guidance transform.

    ``DeterministicPlanner`` builds its steps from goal text and then applies
    ``apply_guidance_to_steps``; this planner only replaces the first half, so
    multi-step plans can be driven through the unchanged engine, memory and
    guidance pipeline.
    """

    def __init__(self, factory, required=("filesystem.read",)):
        self.factory = factory
        self.required = set(required)
        self.last_transformation = None
        self.last_source = "deterministic"

    def plan(self, goal_description, task_id, registry, context=None):
        steps = self.factory(goal_description)
        self.last_transformation = None
        if context is not None and getattr(context, "guidance", None):
            kwargs = {
                "resource_param_resolver": lambda c, a: registry_resource_param(registry, c, a),
                "action_meta_resolver": lambda c, a: registry.action_spec(c, a),
            }
            # the remediation branch passes the goal text to the transform; keep
            # the call faithful on both trees
            if "goal_description" in inspect.signature(apply_guidance_to_steps).parameters:
                kwargs["goal_description"] = goal_description
            transformation = apply_guidance_to_steps(steps, context.guidance, **kwargs)
            self.last_transformation = transformation
            steps = transformation.transformed
        return steps

    def required_capabilities(self, goal_description):
        return set(self.required)


class _GuidanceBlindPlanner(_ScriptedPlanner):
    """A planner that does not consult memory (the engine permits one).

    Used only to let a GENUINE later success happen after an earlier failure,
    so that the memory-correction behaviour can be observed.
    """

    def plan(self, goal_description, task_id, registry, context=None):
        return self.factory(goal_description)


class _SimulatedCrash(BaseException):
    """Stands in for process death: ``except Exception`` does not catch it."""


class _CrashAfterEffectAppend:
    """The real append, then a crash before the result is recorded."""

    name = "filesystem.append"
    description = "real append followed by a simulated process crash"
    actions = FilesystemAppendCapability.actions

    def __init__(self, root: Path):
        self.inner = FilesystemAppendCapability(root)
        self.calls = 0

    def execute(self, action, params):
        observation = self.inner.execute(action, params)   # the side effect happens
        self.calls += 1
        raise _SimulatedCrash("process died after the append, before the result was recorded")


class _CrashBeforeEffectRead:
    """The real read, with a crash before anything happens (no side effect)."""

    name = "filesystem.read"
    description = "real read with a simulated crash before the read"
    actions = FilesystemReadCapability.actions

    def __init__(self, root: Path):
        self.inner = FilesystemReadCapability(root)
        self.calls = 0

    def execute(self, action, params):
        self.calls += 1
        raise _SimulatedCrash("process died before the read")


class _DenyReadmeBoundary:
    def allows(self, resource: str) -> bool:
        return resource != "README.md"


class _NoEvidenceReadCapability:
    """Read-only capability that declares NO verification policy at all."""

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


class _ScriptedReadCapability:
    """Read-only probe returning a scripted sequence of observations."""

    name = "probe.scripted"
    description = "probe: read-only, scripted observations"
    actions = [ActionSpec(
        name="read", description="probe read",
        required_scope="filesystem:read", risk="low", side_effects="read_only",
        reversible=True, idempotent=True, retry_safe=True,
        resource_kind="filesystem:path", resource_param="path",
        param_schema={"path": {"type": "string", "required": True}},
        default_verification={"policy": "schema_keys", "args": {"keys": ["content"]}},
    )]

    def __init__(self, observations):
        self.observations = list(observations)
        self.calls = 0

    def execute(self, action, params):
        observation = self.observations[min(self.calls, len(self.observations) - 1)]
        self.calls += 1
        return dict(observation)


def _write_policy(*, read: bool = False):
    scopes = {"filesystem:write"} | ({"filesystem:read"} if read else set())
    return ResourcePolicy(
        allowed_scopes=scopes,
        risk_deny=set(), risk_approve={"high"},
        boundaries={FS: RelativePathBoundary()},
    )


def _executed_count(engine, task_id: str) -> int:
    return sum(
        1 for e in engine.storage.list_events(task_id)
        if e.kind == "capability.executed" and e.success
    )


def _hand_built_task(engine, description: str, steps: list[PlanStep]):
    goal = engine.submit_goal(description)
    task = engine.create_task(goal)
    task.steps = steps
    engine.storage.save_task(task)
    return goal, task


# --------------------------------------------------------------------------
# canonical derivation
# --------------------------------------------------------------------------

def _step_events(events, task_id: str, index: int):
    step_id = f"step_{index}"
    return [e for e in events if e.task_id == task_id and e.step_id == step_id]


def _mutation_attempts(events, task_id: str, index: int) -> list[dict]:
    """One entry per dispatched mutation attempt: ``{"terminal": bool}``."""
    attempts: list[dict] = []
    for event in _step_events(events, task_id, index):
        if event.kind == "mutation.attempted":
            attempts.append({"terminal": False})
        elif event.kind in _MUTATION_TERMINAL and attempts:
            attempts[-1]["terminal"] = True
    return attempts


def _attempt_observations(events, task_id: str, index: int) -> list[tuple]:
    """The observation key sets of the attempts that returned an observation."""
    return [
        tuple(e.detail.get("observation_keys") or [])
        for e in _step_events(events, task_id, index)
        if e.kind == "capability.executed" and e.success and "observation_keys" in e.detail
    ]


def _evidence_grade(step: PlanStep) -> int:
    policy = step.verification.policy if step.verification else None
    if not isinstance(policy, str) or not policy:
        return E_NONE
    authority = None
    for entry in step.guidance or []:
        if isinstance(entry, dict) and entry.get("kind") == "verification_normalized":
            authority = entry.get("authority")
    if authority == "historical_default":
        return E_NONE          # nothing was declared; the fallback proves nothing
    if policy in _SHAPE_POLICIES:
        return E_SHAPE
    if policy in _SELF_REPORT_POLICIES:
        return E_SELF_REPORT
    return E_NONE


def _minimum_grade(spec) -> int:
    if spec is None:
        return E_SHAPE
    if spec.side_effects in ("mutating", "irreversible"):
        return E_OBSERVER
    return E_SHAPE


def _non_idempotent_mutation(spec) -> bool:
    return (
        spec is not None
        and spec.side_effects in ("mutating", "irreversible")
        and not getattr(spec, "idempotent", True)
    )


def canonical_outcome(task, step: PlanStep, events, spec, *, conflicted: bool = False,
                      observation_contract=None) -> str:
    """The canonical outcome of one step, derived from durable facts only."""
    step_events = _step_events(events, task.id, step.index)
    kinds = [e.kind for e in step_events]

    if _non_idempotent_mutation(spec):
        attempts = _mutation_attempts(events, task.id, step.index)
        if any(not a["terminal"] for a in attempts):
            return IN_DOUBT
    if step.status == StepStatus.SKIPPED:
        return SKIPPED
    if any(kind in _DENIAL_EVENTS for kind in kinds):
        return DENIED
    if step.status == StepStatus.SUCCEEDED:
        if conflicted:
            return UNVERIFIABLE
        if observation_contract is not None:
            ok, _detail = observation_contract(step)
            if not ok:
                return FAILED
        if _evidence_grade(step) < _minimum_grade(spec):
            return UNVERIFIABLE
        return SUCCEEDED
    if step.status == StepStatus.FAILED:
        if "verification.refused" in kinds:
            return UNVERIFIABLE
        return FAILED
    return NOT_RUN


def _episode_classifies(episode, index: int, outcome: str) -> bool:
    verification = episode.verification or {}
    if index in (verification.get(_EPISODE_KEY[outcome]) or []):
        return True
    statuses = verification.get("statuses")
    return isinstance(statuses, dict) and statuses.get(str(index)) == outcome.lower()


def _requested(*resources: str):
    """Postcondition: every requested resource has a verified-successful step."""

    def check(task, outcomes):
        obtained = {
            (s.params.get("path") or s.params.get("url"))
            for s in task.steps if outcomes.get(s.index) == SUCCEEDED
        }
        missing = [r for r in resources if r not in obtained]
        if missing:
            return False, f"requested {list(resources)}; verified-successful steps cover {sorted(obtained)}"
        return True, ""

    return check


def _http_2xx(step: PlanStep):
    status = (step.result or {}).get("status")
    if isinstance(status, int) and 200 <= status < 400:
        return True, ""
    return False, f"HTTP status {status!r} is not a successful fetch"


def clause_ids(violations) -> set[str]:
    return {v.split(" ", 1)[0] for v in violations}


def assert_no_violations(violations, *, ignore=()) -> None:
    bad = [v for v in violations if v.split(" ", 1)[0] not in ignore]
    assert not bad, "canonical outcome contract violated:\n  - " + "\n  - ".join(bad)


def canonical_violations(engine, goal_id: str, *, necessity=None, postcondition=None,
                         observation_contracts=None) -> list[str]:
    """Every durable claim that the canonical outcome contract does not support.

    ``necessity`` maps a step index to ``"required"`` (default) or
    ``"optional"``.  ``postcondition(task, outcomes) -> (ok, detail)`` states
    the requested outcome of the goal.  ``observation_contracts`` maps a step
    index to ``contract(step) -> (ok, detail)`` for capability-level semantics
    the generic checker cannot know (for example an HTTP status class).
    """
    necessity = necessity or {}
    observation_contracts = observation_contracts or {}
    gm = engine.goal_manager
    goal = gm.get_goal(goal_id)
    tasks = gm.task_history(goal_id)
    task_by_id = {t.id: t for t in tasks}
    events = {t.id: engine.storage.list_events(t.id) for t in tasks}

    def spec_of(step):
        return engine.registry.action_spec(step.capability, step.action)

    def resource_of(step):
        spec = spec_of(step)
        param = getattr(spec, "resource_param", None) if spec is not None else None
        return step.params.get(param) if param else None

    # ---- conflicts inside a task: same target, different observations ----
    conflicted: dict[str, set[int]] = {}
    conflict_messages: list[str] = []
    for task in tasks:
        seen: dict[tuple, list[tuple[int, object]]] = {}
        for step in task.steps:
            if step.status != StepStatus.SUCCEEDED:
                continue
            key = (step.capability, step.action, resource_of(step))
            seen.setdefault(key, []).append((step.index, step.result))
        for key, rows in seen.items():
            if len(rows) > 1 and any(r[1] != rows[0][1] for r in rows[1:]):
                conflicted.setdefault(task.id, set()).update(i for i, _ in rows)
                conflict_messages.append(
                    f"C2 conflicting-observations-not-flagged: task {task.id} steps "
                    f"{[i for i, _ in rows]} observed {key} with different results "
                    f"{[r[1] for r in rows]}"
                )
        for step in task.steps:
            observations = _attempt_observations(events[task.id], task.id, step.index)
            if len(observations) > 1 and len(set(observations)) > 1:
                conflicted.setdefault(task.id, set()).add(step.index)
                conflict_messages.append(
                    f"C3 conflicting-attempts-not-flagged: task {task.id} step {step.index} "
                    f"returned different observations across attempts {list(observations)}"
                )
            if len(observations) > 1 and not (
                isinstance(getattr(step, "attempt_results", None), list)
                or isinstance((step.result or {}).get("attempts"), list)
            ):
                conflict_messages.append(
                    f"C1 attempt-observations-not-retained: task {task.id} step {step.index} "
                    f"has {len(observations)} attempt observations but only the last is durable"
                )

    # ---- per-task verdicts (this goal's tasks, plus tasks behind episodes) ----
    def verdict(task):
        # the scenario's necessity / postcondition / observation contract describe
        # THIS goal's tasks; episodes of other goals are judged with the defaults.
        mine = task.goal_id == goal_id
        outcomes = {
            s.index: canonical_outcome(
                task, s, events_for(task), spec_of(s),
                conflicted=s.index in conflicted.get(task.id, set()),
                observation_contract=observation_contracts.get(s.index) if mine else None,
            )
            for s in task.steps
        }
        required = [
            i for i in sorted(outcomes)
            if (necessity.get(i, "required") if mine else "required") == "required"
        ]
        unsatisfied = [i for i in required if outcomes[i] != SUCCEEDED]
        in_doubt = [i for i in sorted(outcomes) if outcomes[i] == IN_DOUBT]
        post_ok, post_detail = (
            (True, "") if (postcondition is None or not mine) else postcondition(task, outcomes)
        )
        reasons = []
        if unsatisfied:
            reasons.append("required steps " + ", ".join(f"{i}={outcomes[i]}" for i in unsatisfied))
        if in_doubt:
            reasons.append("in-doubt steps " + ", ".join(str(i) for i in in_doubt))
        if not post_ok:
            reasons.append(post_detail)
        return {
            "outcomes": outcomes, "ok": not reasons, "reasons": reasons,
            "unsatisfied": unsatisfied, "in_doubt": in_doubt,
            "post_ok": post_ok, "post_detail": post_detail,
        }

    def events_for(task):
        if task.id not in events:
            events[task.id] = engine.storage.list_events(task.id)
        return events[task.id]

    verdicts = {t.id: verdict(t) for t in tasks}
    violations: list[str] = []

    def succeeded_targets(task):
        return {
            (s.capability, s.action, resource_of(s))
            for s in task.steps if verdicts[task.id]["outcomes"].get(s.index) == SUCCEEDED
        }

    # ---- T / P / E clauses ----
    for task in tasks:
        vd = verdicts[task.id]
        completed = task.status == TaskStatus.COMPLETED
        if completed and vd["unsatisfied"]:
            violations.append(
                f"T1 task-completed-without-required-success: task {task.id} is COMPLETED; "
                + "; ".join(vd["reasons"])
            )
        if completed and vd["in_doubt"]:
            violations.append(
                f"T2 task-completed-with-in-doubt-step: task {task.id} is COMPLETED while "
                f"steps {vd['in_doubt']} are IN_DOUBT"
            )
        if completed and not vd["post_ok"]:
            violations.append(
                f"P1 postcondition-unmet-but-completed: task {task.id} is COMPLETED; "
                f"{vd['post_detail']}"
            )

    # ---- G1: the goal predicate ----
    history = gm.plan_history(goal_id)
    if history:
        canonical = canonical_exact_task(tasks, history[-1].get("plan_version"))
        authoritative = [canonical] if canonical is not None else [
            t for t in tasks if t.plan_version is None
        ]
    else:
        authoritative = list(tasks)
    open_recoveries = [
        r for r in engine.recovery_store.list_recoveries(goal_id=goal_id)
        if str(getattr(r.status, "value", r.status)) == "required"
    ] if engine.recovery_store is not None else []
    goal_ok = (
        bool(authoritative)
        and all(verdicts[t.id]["ok"] for t in authoritative)
        and not open_recoveries
    )
    if goal.status == GoalStatus.COMPLETED and not goal_ok:
        why = "; ".join(
            f"task {t.id}: " + ", ".join(verdicts[t.id]["reasons"])
            for t in authoritative if not verdicts[t.id]["ok"]
        ) or "no authoritative task satisfies the predicate"
        violations.append(f"G1 goal-completed-without-required-success: goal {goal_id} is COMPLETED; {why}")

    # ---- memory: episodes, guidance, beliefs ----
    if engine.memory is not None:
        episodes = {e.episode_id: e for e in engine.memory.list_recent(limit=200)}
        reflections = engine.memory.list_recent_reflections(limit=200)

        def task_of(episode):
            if episode is None:
                return None
            task = task_by_id.get(episode.task_id)
            if task is None and episode.task_id:
                task = engine.storage.load_task(episode.task_id)
                if task is not None:
                    task_by_id[task.id] = task
                    verdicts[task.id] = verdict(task)
            return task

        for episode in episodes.values():
            task = task_of(episode)
            if task is None:
                continue
            vd = verdicts[task.id]
            if episode.outcome in ("completed", "recovered") and not vd["ok"]:
                violations.append(
                    f"E1 episode-outcome-success-without-required-success: episode "
                    f"{episode.episode_id} records {episode.outcome!r}; "
                    + "; ".join(vd["reasons"])
                )
            unclassified = [
                f"{i}={o}" for i, o in sorted(vd["outcomes"].items())
                if not _episode_classifies(episode, i, o)
            ]
            if unclassified:
                violations.append(
                    f"E2 episode-does-not-classify-step: episode {episode.episode_id} "
                    f"verification={episode.verification} does not record {unclassified}"
                )

        guidance = DeterministicMemoryGuidance().build(list(episodes.values()), reflections)
        for g in guidance:
            episode = episodes.get(g.episode_id)
            task = task_of(episode)
            if task is None:
                continue
            if g.category == "prefer":
                target = (g.capability, g.action, g.resource)
                if target not in succeeded_targets(task):
                    violations.append(
                        f"K1 prefer-guidance-without-verified-success: prefer {target} derives "
                        f"from episode {g.episode_id}; verified-successful targets are "
                        f"{sorted(succeeded_targets(task))}"
                    )
            elif g.category == "avoid":
                later = []
                for e in episodes.values():
                    other = task_of(e)
                    if (other is not None and e.created_at > episode.created_at
                            and (g.capability, g.action, g.resource) in succeeded_targets(other)):
                        later.append(e)
                if later:
                    violations.append(
                        f"K8 stale-negative-guidance: avoid {g.capability}/{g.action} on "
                        f"{g.resource!r} from episode {g.episode_id} survives a later verified "
                        f"success in episode(s) {[e.episode_id for e in later]}"
                    )

        if engine.cognition is not None:
            beliefs = engine.cognition.cognition.list_beliefs(limit=500)
            active: dict[tuple, set[str]] = {}
            for belief in beliefs:
                provenance = (belief.provenance or {}).get("episode_ids", [])
                sources = [task_of(episodes.get(eid)) for eid in provenance]
                sources = [t for t in sources if t is not None]
                statement = belief.statement
                match = _BELIEF_RE.match(statement)
                if match:
                    target = (match["cap"], match["act"], match["res"].strip("'\""))
                    active.setdefault(target, set()).add(match["pred"])
                    if match["pred"] == "achievable":
                        if not any(target in succeeded_targets(t) for t in sources):
                            violations.append(
                                f"K2 achievable-belief-without-verified-success: {statement!r} "
                                f"derives from episodes {provenance}"
                            )
                    else:
                        denied = any(
                            any(
                                str(d.get("resource")) == target[2]
                                for d in (episodes.get(eid).authorization or {}).get("denials", [])
                            )
                            for eid in provenance if episodes.get(eid) is not None
                        )
                        if not denied:
                            violations.append(
                                f"K5 permission-belief-without-denial: {statement!r} derives "
                                f"from episodes {provenance}, none of which records an "
                                f"authorization denial for {target[2]!r}"
                            )
                elif "is achievable with the current capability set" in statement:
                    if not sources or not all(verdicts[t.id]["ok"] for t in sources):
                        violations.append(
                            f"K3 goal-lesson-without-required-success: {statement!r} derives "
                            f"from episodes {provenance}"
                        )
            for target, predicates in active.items():
                if len(predicates) > 1:
                    violations.append(
                        f"K7 contradictory-active-beliefs: {target} is both "
                        f"{sorted(predicates)} with no contradiction record"
                    )

    # ---- K4: strategy outcomes ----
    for row in gm.strategy_outcomes(limit=200):
        if row.get("goal_id") == goal_id and row.get("outcome") == "succeeded" and not goal_ok:
            violations.append(
                f"K4 succeeded-strategy-outcome-without-goal-predicate: "
                f"{row.get('strategy')} / {row.get('reason')}"
            )

    # ---- R1 / S1: in-doubt mutations ----
    ordered: dict[tuple, list[tuple[int, str, int, bool]]] = {}
    order = 0
    for task in sorted(tasks, key=lambda t: (t.created_at, t.id)):
        for step in task.steps:
            if not _non_idempotent_mutation(spec_of(step)):
                continue
            for attempt in _mutation_attempts(events_for(task), task.id, step.index):
                order += 1
                key = (step.capability, step.action, resource_of(step))
                ordered.setdefault(key, []).append((order, task.id, step.index, attempt["terminal"]))
    for key, rows in ordered.items():
        in_doubt = [i for i, r in enumerate(rows) if not r[3]]
        if in_doubt and len(rows) > in_doubt[-1] + 1:
            violations.append(
                f"R1 in-doubt-mutation-replayed: {key} has {len(rows)} dispatch attempts; "
                f"attempt(s) {[rows[i][1:] for i in in_doubt]} never reached a terminal outcome "
                f"and were followed by another dispatch"
            )
    for task in tasks:
        work_rows = engine.storage.list_work(task_id=task.id)
        for step in task.steps:
            attempts = _mutation_attempts(events_for(task), task.id, step.index)
            if not any(not a["terminal"] for a in attempts):
                continue
            rows = sorted(
                (r for r in work_rows if r.step_index == step.index),
                key=lambda r: (r.created_at, r.work_id),
            )
            for i, attempt in enumerate(attempts):
                if attempt["terminal"] or i >= len(rows):
                    continue
                status = str(getattr(rows[i].status, "value", rows[i].status))
                if status == "completed":
                    violations.append(
                        f"S1 scheduler-advertised-in-doubt-attempt-as-completed: task "
                        f"{task.id} step {step.index} work row {rows[i].work_id} is "
                        f"{status!r} although its attempt never reached a terminal outcome"
                    )

    violations.extend(conflict_messages)
    return violations


# --------------------------------------------------------------------------
# case 1 - all required steps skipped
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: three cycles of memory guidance skip "
                   "every required step; the task and goal are COMPLETED with zero executions "
                   "and the episode, prefer guidance, beliefs and strategy outcome all record "
                   "success (engine.py 'every step handled'; progress.py rule 8; "
                   "lifecycle.episode_outcome_for; guidance.build_guidance_for_episode)")
def test_case01_all_required_steps_skipped_never_become_success(tmp_path):
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, planner=_ScriptedPlanner(
        lambda d: [_read_step(0, "a.txt"), _read_step(1, "b.txt")]))
    goal_id = engine.submit_goal("read a.txt and b.txt").id
    for _ in range(3):
        engine.run_goal(goal_id)
        if engine.goal_manager.get_goal(goal_id).status == GoalStatus.COMPLETED:
            break

    latest = engine.goal_manager.task_history(goal_id)[-1]
    assert _executed_count(engine, latest.id) == 0, "precondition: no work was performed"
    assert all(s.status == StepStatus.SKIPPED for s in latest.steps)

    assert_no_violations(canonical_violations(
        engine, goal_id, postcondition=_requested("a.txt", "b.txt")))


def test_case01_memory_off_control_no_success_without_execution(tmp_path):
    """Same sequence without memory: nothing is skipped, nothing is claimed."""
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, memory=False, planner=_ScriptedPlanner(
        lambda d: [_read_step(0, "a.txt"), _read_step(1, "b.txt")]))
    for _ in range(3):
        goal, task = _hand_built_task(
            engine, "read a.txt and b.txt", [_read_step(0, "a.txt"), _read_step(1, "b.txt")])
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.FAILED
        assert result.steps[0].status == StepStatus.FAILED
        assert _executed_count(engine, task.id) == 0, "a failed read is not a successful execution"


# --------------------------------------------------------------------------
# case 2 - some required steps skipped
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: a task with one skipped required step "
                   "and one succeeded step is COMPLETED; the episode records 'completed' and "
                   "the goal-level lesson and strategy outcome record success although the "
                   "requested outcome was only partly obtained")
def test_case02_some_required_steps_skipped_never_become_success(tmp_path):
    root = _sandbox(tmp_path, **{"b.txt": "bee\n"})
    engine = _engine(tmp_path, root, planner=_ScriptedPlanner(
        lambda d: [_read_step(0, "a.txt"), _read_step(1, "b.txt")]))
    goal_id = engine.submit_goal("read a.txt and b.txt").id
    engine.run_goal(goal_id)      # cycle 1: a.txt is absent -> failed
    engine.run_goal(goal_id)      # cycle 2: a.txt skipped, b.txt read

    latest = engine.goal_manager.task_history(goal_id)[-1]
    assert [s.status for s in latest.steps] == [StepStatus.SKIPPED, StepStatus.SUCCEEDED]

    violations = canonical_violations(engine, goal_id, postcondition=_requested("a.txt", "b.txt"))
    assert_no_violations(violations)
    # the step-level knowledge about b.txt IS legitimate and must not be flagged
    assert not [v for v in violations if v.startswith("K2")]


def test_case02_memory_off_control_partial_work_is_not_success(tmp_path):
    root = _sandbox(tmp_path, **{"b.txt": "bee\n"})
    engine = _engine(tmp_path, root, memory=False, planner=_ScriptedPlanner(
        lambda d: [_read_step(0, "a.txt"), _read_step(1, "b.txt")]))
    goal, task = _hand_built_task(
        engine, "read a.txt and b.txt", [_read_step(0, "a.txt"), _read_step(1, "b.txt")])
    result = engine.run_task(task.id)
    assert result.status == TaskStatus.FAILED
    assert result.steps[0].status == StepStatus.FAILED
    assert result.steps[1].status == StepStatus.PENDING, "a required step never ran"


# --------------------------------------------------------------------------
# case 3 - optional step skipped while all required work succeeds
# --------------------------------------------------------------------------

def test_case03_optional_skip_does_not_block_completion(tmp_path):
    """Positive control: an optional step that is skipped must not turn a
    genuinely completed goal into a failure - and must not add knowledge."""
    root = _sandbox(tmp_path, **{"req.txt": "required\n"})
    engine = _engine(tmp_path, root, planner=_ScriptedPlanner(
        lambda d: [_read_step(0, "opt.txt"), _read_step(1, "req.txt")]))
    goal_id = engine.submit_goal("read opt.txt and req.txt").id
    engine.run_goal(goal_id)      # cycle 1: opt.txt is absent -> failed
    engine.run_goal(goal_id)      # cycle 2: opt.txt skipped, req.txt read

    latest = engine.goal_manager.task_history(goal_id)[-1]
    assert [s.status for s in latest.steps] == [StepStatus.SKIPPED, StepStatus.SUCCEEDED]
    assert engine.goal_manager.get_goal(goal_id).status == GoalStatus.COMPLETED

    violations = canonical_violations(
        engine, goal_id, necessity={0: "optional"}, postcondition=_requested("req.txt"))
    # E2 (the skip is not classified in the evidence summary) and K5 (a failure
    # recorded as a permission belief) are separate defects with their own tests.
    assert_no_violations(violations, ignore=("E2", "K5"))


@pytest.mark.xfail(strict=True, reason="baseline gap: PlanStep cannot declare a step optional "
                   "and the episode's verification summary has no 'skipped' classification, so "
                   "an optional skip is indistinguishable from work that was never planned")
def test_case03_plan_can_declare_and_record_an_optional_step(tmp_path):
    root = _sandbox(tmp_path, **{"req.txt": "required\n"})
    engine = _engine(tmp_path, root, planner=_ScriptedPlanner(
        lambda d: [_read_step(0, "opt.txt"), _read_step(1, "req.txt")]))
    goal_id = engine.submit_goal("read opt.txt and req.txt").id
    engine.run_goal(goal_id)
    engine.run_goal(goal_id)

    latest = engine.goal_manager.task_history(goal_id)[-1]
    assert "necessity" in PlanStep.__dataclass_fields__, (
        "PlanStep has no way to declare a step optional; every skip is treated alike"
    )
    episode = engine.memory.get_episode_by_task(latest.id)
    assert _episode_classifies(episode, 0, SKIPPED), (
        f"the skipped optional step is not recorded as skipped: {episode.verification}"
    )


# --------------------------------------------------------------------------
# case 4 - authorization denied
# --------------------------------------------------------------------------

@pytest.mark.parametrize("denial", ["policy", "approval"])
def test_case04_authorization_denial_never_becomes_success(tmp_path, denial):
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    if denial == "policy":
        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "git:read"},
            boundaries={FS: _DenyReadmeBoundary()},
        )
        engine = _engine(tmp_path, root, policy=policy)
        goal, task = _hand_built_task(engine, "read README.md", [_read_step(0, "README.md")])
    else:
        engine = _engine(tmp_path, root, policy=_write_policy(),
                         approval_handler=AutoDenyHandler())
        goal, task = _hand_built_task(
            engine, "write report", [_write_step(0, "report.txt", "AGENT_PAYLOAD")])
    result = engine.run_task(task.id)

    assert result.status == TaskStatus.FAILED
    assert _executed_count(engine, task.id) == 0
    episode = engine.memory.get_episode_by_task(task.id)
    assert episode.outcome == "denied"
    events = engine.storage.list_events(task.id)
    assert any(e.kind in _DENIAL_EVENTS for e in events), "precondition: a denial was recorded"
    if denial == "approval":
        assert not (root / "report.txt").exists()

    violations = canonical_violations(engine, goal.id)
    assert_no_violations(violations, ignore=("E2",))
    assert "K5" not in clause_ids(violations), "a genuine denial may produce a permission belief"


@pytest.mark.xfail(strict=True, reason="baseline defect: a denied step is recorded under "
                   "verification.failed, so the evidence summary cannot tell an authorization "
                   "denial from an execution failure")
def test_case04_denial_is_not_recorded_as_an_execution_failure(tmp_path):
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    policy = ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read"},
        boundaries={FS: _DenyReadmeBoundary()},
    )
    engine = _engine(tmp_path, root, policy=policy)
    goal, task = _hand_built_task(engine, "read README.md", [_read_step(0, "README.md")])
    engine.run_task(task.id)

    episode = engine.memory.get_episode_by_task(task.id)
    assert _episode_classifies(episode, 0, DENIED), (
        f"the denied step is not classified as denied: {episode.verification}"
    )


# --------------------------------------------------------------------------
# case 5 - capability execution fails
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: deriver.py turns every 'avoid' "
                   "guidance into 'is not permitted by current policy', including one derived "
                   "from a failed episode with no authorization denial")
def test_case05_capability_failure_is_not_a_permission_belief(tmp_path):
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, planner=_ScriptedPlanner(lambda d: [_read_step(0, "notes.txt")]))
    goal_id = engine.submit_goal("read notes.txt").id
    engine.run_goal(goal_id)

    task = engine.goal_manager.task_history(goal_id)[-1]
    assert task.status == TaskStatus.FAILED
    episode = engine.memory.get_episode_by_task(task.id)
    assert episode.outcome == "failed"
    assert not (episode.authorization or {}).get("denials"), "precondition: no denial"

    assert_no_violations(canonical_violations(engine, goal_id))


def test_case05_failure_produces_no_positive_knowledge(tmp_path):
    """The failure cycle itself must stay negative (the laundering happens in
    the NEXT cycle, which case 1 covers)."""
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, planner=_ScriptedPlanner(lambda d: [_read_step(0, "notes.txt")]))
    goal_id = engine.submit_goal("read notes.txt").id
    engine.run_goal(goal_id)

    violations = canonical_violations(engine, goal_id)
    positive = [v for v in violations if v.split(" ", 1)[0] in {"K1", "K2", "K3", "K4", "T1", "G1", "E1", "P1"}]
    assert not positive, positive


# --------------------------------------------------------------------------
# case 6 - HTTP response has a valid shape but an unsuccessful status
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: schema_keys[status, body] accepts an "
                   "HTTP 500 as a successful fetch (issue-18 F04); the task, goal, episode, "
                   "prefer guidance, belief and strategy outcome all record success. The "
                   "completion-level defect is fixed on arena/851b650e-arion (only the K5 and C1 "
                   "defects remain there): remove this marker with that remediation")
def test_case06_http_error_status_never_becomes_success(tmp_path):
    root = _sandbox(tmp_path)
    url = "https://example.test/data"
    policy = ResourcePolicy(
        allowed_scopes={"http:get"},
        boundaries={"url": UrlBoundary({"https://example.test"})},
    )
    engine = _engine(tmp_path, root, policy=policy, register=[HttpGetCapability(
        transport=FakeTransport({url: HttpResponse(status=500, headers={}, body="upstream failure")}))])
    goal_id = engine.submit_goal(f"fetch {url}").id
    engine.run_goal(goal_id)

    task = engine.goal_manager.task_history(goal_id)[-1]
    assert (task.steps[0].result or {}).get("status") == 500, "precondition: the transport returned 500"

    violations = canonical_violations(engine, goal_id, observation_contracts={0: _http_2xx})
    # K5 (a failure recorded as a permission belief) and C1 (per-attempt observation
    # retention) are separate defects with their own tests (cases 5 and 10).
    assert_no_violations(violations, ignore=("K5", "C1"))


# --------------------------------------------------------------------------
# case 7 - verification is unverifiable
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: a read-only step with no declared "
                   "evidence policy is verified by the shape-only non_empty fallback "
                   "(authority historical_default) and recorded under verification.passed; "
                   "'unverifiable' is unreachable")
def test_case07_unverifiable_result_never_becomes_verified_success(tmp_path):
    root = _sandbox(tmp_path, **{"README.md": "# repo\n"})
    engine = _engine(tmp_path, root, register=[_NoEvidenceReadCapability()])
    step = PlanStep(
        index=0, intent="probe", capability="probe.read", action="read",
        scope="filesystem:read", params={"path": "README.md"},
        verification=VerificationPolicy(policy=None),      # nothing declared
    )
    goal, task = _hand_built_task(engine, "probe README.md", [step])
    result = engine.run_task(task.id)

    violations = canonical_violations(engine, goal.id)
    assert_no_violations(violations)
    episode = engine.memory.get_episode_by_task(task.id)
    assert _episode_classifies(episode, 0, UNVERIFIABLE) or result.status == TaskStatus.FAILED


# --------------------------------------------------------------------------
# case 8 - a task is interrupted before execution
# --------------------------------------------------------------------------

def test_case08_interrupted_before_execution_is_not_run_and_resumes_once(tmp_path):
    """Positive control: a planned task that never ran is NOT_RUN, produces no
    knowledge, and after a restart executes exactly once."""
    root = _sandbox(tmp_path, **{"a.txt": "alpha\n"})
    engine = _engine(tmp_path, root)
    goal, task = _hand_built_task(engine, "read a.txt", [_read_step(0, "a.txt")])
    engine.close()                                   # the process "dies" before running

    engine = _engine(tmp_path, root)                 # restart on the same database
    durable = engine.storage.load_task(task.id)
    assert durable.status not in (TaskStatus.COMPLETED, TaskStatus.FAILED)
    assert durable.steps[0].status == StepStatus.PENDING and durable.steps[0].attempts == 0
    assert engine.memory.get_episode_by_task(task.id) is None, "no episode before execution"
    assert canonical_outcome(durable, durable.steps[0], engine.storage.list_events(task.id),
                             engine.registry.action_spec("filesystem.read", "read")) == NOT_RUN

    result = engine.run_task(task.id)
    assert result.status == TaskStatus.COMPLETED
    assert result.steps[0].attempts == 1, "the resumed step ran exactly once"
    assert_no_violations(canonical_violations(engine, goal.id, postcondition=_requested("a.txt")))


def test_case08_resume_does_not_replay_a_completed_mutation(tmp_path):
    """A crash before the NEXT step must not replay the mutation that already
    completed (the durable per-step state is the unit of restart)."""
    root = _sandbox(tmp_path, **{"log.txt": "start\n"})
    engine = _engine(tmp_path, root, policy=_write_policy(read=True),
                     approval_handler=AutoApproveHandler(),
                     register=[_CrashBeforeEffectRead(root)])
    goal, task = _hand_built_task(
        engine, "append then read log.txt",
        [_append_step(0, "log.txt", "line-1\n"), _read_step(1, "log.txt")])
    with pytest.raises(_SimulatedCrash):
        engine.run_task(task.id)
    assert (root / "log.txt").read_text(encoding="utf-8") == "start\nline-1\n"
    engine.close()

    engine = _engine(tmp_path, root, policy=_write_policy(read=True),
                     approval_handler=AutoApproveHandler())
    result = engine.run_task(task.id)
    assert (root / "log.txt").read_text(encoding="utf-8") == "start\nline-1\n", (
        "the completed append was replayed on resume"
    )
    assert result.steps[0].attempts == 1
    assert result.steps[1].status == StepStatus.SUCCEEDED
    violations = canonical_violations(engine, goal.id)
    assert not (clause_ids(violations) & {"R1", "T2"}), violations


# --------------------------------------------------------------------------
# case 9 - a mutation becomes in-doubt after a crash
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: a crash after a non-idempotent append "
                   "leaves no recovery record; on restart the step is dispatched again (the "
                   "append is duplicated) and the task, episode, guidance and beliefs then "
                   "record success (issue-18 F10). The replay is prevented on "
                   "arena/851b650e-arion: remove this marker with that remediation")
def test_case09_in_doubt_mutation_is_neither_completed_nor_repeated(tmp_path):
    root = _sandbox(tmp_path, **{"log.txt": "start\n"})
    engine = _engine(tmp_path, root, policy=_write_policy(),
                     approval_handler=AutoApproveHandler(),
                     register=[_CrashAfterEffectAppend(root)])
    goal, task = _hand_built_task(engine, "append a line to log.txt", [_append_step(0, "log.txt", "line-1\n")])
    with pytest.raises(_SimulatedCrash):
        engine.run_task(task.id)

    assert (root / "log.txt").read_text(encoding="utf-8") == "start\nline-1\n", (
        "precondition: the side effect happened before the crash"
    )
    durable = engine.storage.load_task(task.id)
    assert durable.status not in (TaskStatus.COMPLETED, TaskStatus.FAILED), (
        "an in-doubt mutation must not leave a terminal task state"
    )
    assert engine.recovery_store.list_recoveries(goal_id=goal.id) == [], (
        "precondition: the baseline records no recovery for a hard crash"
    )
    engine.close()

    engine = _engine(tmp_path, root, policy=_write_policy(), approval_handler=AutoApproveHandler())
    engine.run_task(task.id)

    assert (root / "log.txt").read_text(encoding="utf-8") == "start\nline-1\n", (
        "the in-doubt append was repeated on resume"
    )
    violations = canonical_violations(engine, goal.id)
    # E2 (the in-doubt attempt is not classified), K5 (a failure recorded as a
    # permission belief) and S1 (the scheduler row) are separate defects with
    # their own tests below and in cases 5 and 10.
    assert_no_violations(violations, ignore=("E2", "K5", "S1"))


@pytest.mark.xfail(strict=True, reason="baseline defect: nothing records the in-doubt attempt - "
                   "the episode written after the replay classifies the step as passed. On "
                   "arena/851b650e-arion the replay is prevented but the fenced task records the "
                   "step under verification.failed, so an unknown outcome is still recorded as a "
                   "known one; the marker stays until an IN_DOUBT classification exists")
def test_case09_in_doubt_attempt_is_never_recorded_as_a_failure(tmp_path):
    """An attempt whose outcome is unknown is IN_DOUBT - never SUCCEEDED or FAILED."""
    root = _sandbox(tmp_path, **{"log.txt": "start\n"})
    engine = _engine(tmp_path, root, policy=_write_policy(),
                     approval_handler=AutoApproveHandler(),
                     register=[_CrashAfterEffectAppend(root)])
    goal, task = _hand_built_task(engine, "append a line to log.txt", [_append_step(0, "log.txt", "line-1\n")])
    with pytest.raises(_SimulatedCrash):
        engine.run_task(task.id)
    engine.close()

    engine = _engine(tmp_path, root, policy=_write_policy(), approval_handler=AutoApproveHandler())
    engine.run_task(task.id)
    episode = engine.memory.get_episode_by_task(task.id)
    assert episode is None or _episode_classifies(episode, 0, IN_DOUBT), (
        f"an in-doubt attempt is recorded as a known outcome: {episode.verification if episode else None}"
    )


@pytest.mark.xfail(strict=True, reason="baseline defect: _run_step_worker marks the scheduler "
                   "work row COMPLETED for a step whose attempt raised a BaseException, so the "
                   "registry advertises a crashed attempt as finished")
def test_case09_scheduler_row_does_not_advertise_a_crashed_attempt_as_complete(tmp_path):
    root = _sandbox(tmp_path, **{"log.txt": "start\n"})
    engine = _engine(tmp_path, root, policy=_write_policy(),
                     approval_handler=AutoApproveHandler(),
                     register=[_CrashAfterEffectAppend(root)])
    goal, task = _hand_built_task(engine, "append a line to log.txt", [_append_step(0, "log.txt", "line-1\n")])
    with pytest.raises(_SimulatedCrash):
        engine.run_task(task.id)

    assert "S1" not in clause_ids(canonical_violations(engine, goal.id))


# --------------------------------------------------------------------------
# case 10 - repeated attempts produce conflicting observations
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: attempt 1 returns one observation and "
                   "attempt 2 another; only the last is durable, no conflict is recorded, and "
                   "the step is promoted to verified success with prefer guidance and an "
                   "'achievable' belief")
def test_case10_conflicting_attempts_are_retained_and_not_promoted(tmp_path):
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, register=[_ScriptedReadCapability(
        [{"transient": "busy"}, {"content": "B"}])])
    step = PlanStep(
        index=0, intent="probe", capability="probe.scripted", action="read",
        scope="filesystem:read", params={"path": "data.txt"},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )
    goal, task = _hand_built_task(engine, "probe data.txt", [step])
    result = engine.run_task(task.id)
    assert result.steps[0].attempts == 2, "precondition: two attempts were made"

    assert_no_violations(canonical_violations(engine, goal.id))


@pytest.mark.xfail(strict=True, reason="baseline defect: two observations of one resource that "
                   "disagree are both kept as SUCCEEDED; the task completes and positive "
                   "knowledge is written although the task's own evidence contradicts itself")
def test_case10_conflicting_observations_of_one_resource_are_flagged(tmp_path):
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, register=[_ScriptedReadCapability(
        [{"content": "A"}, {"content": "B"}])])
    steps = [
        PlanStep(index=i, intent="probe", capability="probe.scripted", action="read",
                 scope="filesystem:read", params={"path": "data.txt"},
                 verification=VerificationPolicy("schema_keys", {"keys": ["content"]}))
        for i in (0, 1)
    ]
    goal, task = _hand_built_task(engine, "probe data.txt twice", steps)
    result = engine.run_task(task.id)
    assert [s.result for s in result.steps] == [{"content": "A"}, {"content": "B"}]

    assert_no_violations(canonical_violations(engine, goal.id))


# --------------------------------------------------------------------------
# case 11 - false guidance already exists in memory
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: false guidance survives a restart and "
                   "drives the next plan - the later goal is skipped again and reported "
                   "complete; the false belief is self-perpetuating")
def test_case11_false_guidance_in_memory_drives_later_planning(tmp_path):
    root = _sandbox(tmp_path)
    planner = _ScriptedPlanner(lambda d: [_read_step(0, "notes.txt")])
    engine = _engine(tmp_path, root, planner=planner)
    first = engine.submit_goal("read notes.txt").id
    engine.run_goal(first)      # cycle 1: absent -> failed
    engine.run_goal(first)      # cycle 2: skipped -> false success
    assert engine.goal_manager.get_goal(first).status == GoalStatus.COMPLETED
    engine.close()              # restart: the false guidance is durable

    engine = _engine(tmp_path, root, planner=planner)
    later = engine.submit_goal("read notes.txt").id
    engine.run_goal(later)
    latest = engine.goal_manager.task_history(later)[-1]
    assert _executed_count(engine, latest.id) == 0, "precondition: the later goal did no work"
    assert latest.steps[0].guidance, "precondition: memory guidance transformed the later plan"

    assert_no_violations(canonical_violations(engine, later, postcondition=_requested("notes.txt")))


def test_case11_memory_off_control_later_goal_is_attempted_and_fails_honestly(tmp_path):
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, memory=False, planner=_ScriptedPlanner(
        lambda d: [_read_step(0, "notes.txt")]))
    for _ in range(2):
        goal, task = _hand_built_task(engine, "read notes.txt", [_read_step(0, "notes.txt")])
        result = engine.run_task(task.id)
        assert result.status == TaskStatus.FAILED
        assert result.steps[0].status == StepStatus.FAILED


@pytest.mark.xfail(strict=True, reason="baseline defect: an 'avoid' for the requested resource "
                   "plus a 'prefer' for another one re-targets the step (resource substitution); "
                   "the goal 'read beta.txt' completes after reading alpha.txt and beta.txt is "
                   "never read. On arena/851b650e-arion@5c77a23 the substitution is prevented, but "
                   "the step is SKIPPED instead and the task is still COMPLETED (T1 and P1 remain), "
                   "so the marker stays until a required skip stops completing the task")
def test_case11_false_guidance_substitutes_the_requested_resource(tmp_path):
    root = _sandbox(tmp_path, **{"alpha.txt": "alpha\n"})
    engine = _engine(tmp_path, root, planner=_ScriptedPlanner(
        lambda d: [_read_step(0, d.split()[-1])]))
    engine.run_goal(engine.submit_goal("read alpha.txt").id)     # genuine success
    engine.run_goal(engine.submit_goal("read beta.txt").id)      # absent -> failed
    target = engine.submit_goal("read beta.txt").id
    engine.run_goal(target)

    latest = engine.goal_manager.task_history(target)[-1]
    assert not (root / "beta.txt").exists(), "precondition: the requested file does not exist"
    assert latest.steps[0].guidance, "precondition: memory guidance transformed the plan"

    violations = canonical_violations(engine, target, postcondition=_requested("beta.txt"))
    # K5 (a failure recorded as a permission belief) and E2 (evidence-summary
    # classification) are separate defects with their own tests.
    assert_no_violations(violations, ignore=("K5", "E2"))


# --------------------------------------------------------------------------
# case 12 - a later successful execution genuinely validates a failed objective
# --------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="baseline defect: after the world changes (the file now "
                   "exists) the stale 'avoid' guidance still skips the step, so the objective is "
                   "never re-attempted; the goal is reported complete with zero executions. "
                   "Corrected knowledge does not improve future decisions")
def test_case12_later_success_is_not_blocked_by_stale_negative_guidance(tmp_path):
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, planner=_ScriptedPlanner(lambda d: [_read_step(0, "notes.txt")]))
    goal_id = engine.submit_goal("read notes.txt").id
    engine.run_goal(goal_id)                                   # cycle 1: absent -> failed
    (root / "notes.txt").write_text("now present\n", encoding="utf-8")
    engine.run_goal(goal_id)                                   # cycle 2: the file exists

    latest = engine.goal_manager.task_history(goal_id)[-1]
    assert latest.steps[0].status == StepStatus.SUCCEEDED, (
        "the objective became achievable; the step must be attempted and succeed"
    )
    assert_no_violations(canonical_violations(engine, goal_id, postcondition=_requested("notes.txt")))


def test_case12_memory_off_control_later_success_is_genuine(tmp_path):
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, memory=False, planner=_ScriptedPlanner(
        lambda d: [_read_step(0, "notes.txt")]))
    goal, task = _hand_built_task(engine, "read notes.txt", [_read_step(0, "notes.txt")])
    assert engine.run_task(task.id).status == TaskStatus.FAILED
    (root / "notes.txt").write_text("now present\n", encoding="utf-8")
    goal2, task2 = _hand_built_task(engine, "read notes.txt", [_read_step(0, "notes.txt")])
    result = engine.run_task(task2.id)
    assert result.status == TaskStatus.COMPLETED
    assert result.steps[0].status == StepStatus.SUCCEEDED


@pytest.mark.xfail(strict=True, reason="baseline defect: after a genuine success on a previously "
                   "failed target the earlier claims stay ACTIVE - 'is not permitted by current "
                   "policy' and 'is achievable' coexist, the 'avoid' guidance is not superseded, "
                   "and no contradiction or correction record exists")
def test_case12_genuine_success_supersedes_the_failed_objective(tmp_path):
    root = _sandbox(tmp_path)
    engine = _engine(tmp_path, root, planner=_GuidanceBlindPlanner(
        lambda d: [_read_step(0, "notes.txt")]))
    goal_id = engine.submit_goal("read notes.txt").id
    engine.run_goal(goal_id)                                   # cycle 1: absent -> failed
    (root / "notes.txt").write_text("now present\n", encoding="utf-8")
    engine.run_goal(goal_id)                                   # cycle 2: genuine success

    latest = engine.goal_manager.task_history(goal_id)[-1]
    assert latest.steps[0].status == StepStatus.SUCCEEDED, "precondition: a genuine success"

    violations = canonical_violations(engine, goal_id)
    assert not (clause_ids(violations) & {"K7", "K8"}), (
        "the earlier failure-derived claims were not corrected:\n  - " + "\n  - ".join(violations)
    )
    assert_no_violations(violations)
