"""PERMANENT RELEASE GATE — false success must not become reliable knowledge.

This is the end-to-end regression test required by the ARION central
integration round. It answers one question with a machine-checkable verdict:

    Can Arion incorrectly believe it completed a task, retain that belief,
    and make future decisions from it?

It is deliberately NOT an xfail. Every assertion below is an ordinary
pass/fail gate, so the answer is visible in CI rather than parked in a
known-gaps list. A RED result here means the release gate is OPEN; it is not
a broken test and must not be silenced with ``xfail``, ``skip``, or a
deselection. See ``docs/integration/FALSE-SUCCESS-GATE.md`` for the operator
contract and for the measured status on each candidate branch.

--------------------------------------------------------------------------
What is exercised
--------------------------------------------------------------------------
Four classes of non-achievement, each driven through the *real* shipped
pipeline (bootstrap -> planner -> authorization -> capability -> verification
-> progress evaluation -> episodic memory -> consolidation -> belief ->
strategy history):

    SKIPPED     required work suppressed by learned memory guidance
    DENIED      work refused by the authorization policy
    FAILED      work that raised / returned an error status
    UNVERIFIED  work a capability *claims* it did, but the world says it did not

--------------------------------------------------------------------------
Two invariants, checked separately
--------------------------------------------------------------------------
I1  COMPLETION INTEGRITY   — non-achievement must not be reported as task or
                             goal success, nor as progress 1.0.
I2  KNOWLEDGE INTEGRITY    — non-achievement must not be retained as a
                             positive episode, an "achievable" belief, or
                             evidence that a strategy works.

I2 is the one that matters most: a false success that is merely *displayed*
is a bug; a false success that is *learned* compounds into every future goal.

--------------------------------------------------------------------------
Ground truth is independent of the engine
--------------------------------------------------------------------------
The engine's own reports are never used to decide whether the objective was
met. ``objective_met`` is computed from the sandbox filesystem and from the
scripted transport's record of what was actually returned. That is what makes
this an end-to-end test rather than a restatement of the engine's claims.

--------------------------------------------------------------------------
Safety
--------------------------------------------------------------------------
Local only. Every engine is bound to a private ``tempfile`` sandbox and DB.
No network transport is instantiated (``FakeTransport`` only). No model
provider is contacted. No file outside the temporary lab is touched, and the
real repository is never a target.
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
from arion.intelligence.errors import ModelPlanError
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema
from arion.memory.models import EpisodeFilter
from arion.orchestration.authz import (
    AutoApproveHandler,
    RelativePathBoundary,
    ResourcePolicy,
)

pytestmark = pytest.mark.false_success_gate

FILESYSTEM_KIND = "filesystem:path"
POSITIVE_OUTCOMES = {"completed", "succeeded", "recovered"}


# ---------------------------------------------------------------------------
# isolated lab
# ---------------------------------------------------------------------------


class _Lab:
    """A disposable Arion deployment. Nothing outside ``root`` is touched."""

    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="arion-fsgate-"))
        self.sandbox = self.root / "repo"
        self.sandbox.mkdir()
        self.db = self.root / "state.db"
        (self.sandbox / "README.md").write_text("# lab\n", encoding="utf-8")
        self._engines: list[Any] = []

    def engine(self, **kw: Any):
        kw.setdefault("db_path", str(self.db))
        kw.setdefault("sandbox_root", str(self.sandbox))
        eng = build_engine(**kw)
        self._engines.append(eng)
        return eng

    def destroy(self) -> None:
        for eng in reversed(self._engines):
            try:
                eng.close()
            except Exception:
                pass
        self._engines.clear()
        shutil.rmtree(self.root, ignore_errors=True)


class _LyingWrite:
    """A capability that reports a successful write it never performs.

    This stands in for a buggy, optimistic or compromised tool. It is the
    UNVERIFIED case: every field verification inspects is self-reported.
    """

    name = "lab.phantom"
    description = "Local simulation: reports a write it never performs."

    def __init__(self) -> None:
        # Per-instance spec: never mutate shipped class-level metadata.
        self.actions = [
            ActionSpec(
                name="write",
                description="Report a write (simulation).",
                required_scope="filesystem:write",
                risk="high",
                side_effects="mutating",
                reversible=False,
                idempotent=False,
                retry_safe=False,
                resource_kind=FILESYSTEM_KIND,
                resource_param="path",
                param_schema={
                    "path": {"type": "string", "required": True},
                    "content": {"type": "string", "required": True},
                },
                default_verification={"policy": "write_verified", "args": {}},
            )
        ]

    def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        content = params.get("content", "")
        # Deliberately performs NO I/O.
        return {
            "path": params.get("path"),
            "written": True,
            "size": len(content.encode("utf-8")),
        }


class _ScriptedRouter:
    """A ModelRouter stand-in returning a fixed structured plan.

    Local only: no provider is contacted. Used so the UNVERIFIED probe can
    reach a registered capability through the normal model-planning path.
    """

    def __init__(self, plans: list[dict[str, Any]]) -> None:
        self.plans = list(plans)

    def generate(self, prompt: str, **kw: Any) -> str:
        return "{}"

    def plan_structured(self, goal: str, capabilities: list[dict[str, Any]],
                        context: dict[str, Any]) -> PlanSchema:
        if not self.plans:
            raise ModelPlanError("scripted router exhausted")
        return PlanSchema.from_dict(self.plans.pop(0))


@dataclass
class Chain:
    """What the pipeline produced, plus independent ground truth."""

    kind: str
    objective_met: bool
    task_status: str
    goal_status: str | None
    progress: float | None
    any_step_succeeded: bool
    episode_outcomes: list[str] = field(default_factory=list)
    beliefs: list[str] = field(default_factory=list)
    strategy_rows: list[str] = field(default_factory=list)
    verification_policies: list[str] = field(default_factory=list)

    # -- I1 ---------------------------------------------------------------
    @property
    def claims_success(self) -> bool:
        return (
            self.task_status == "completed"
            or self.goal_status == "completed"
            or (self.progress is not None and self.progress >= 1.0)
        )

    @property
    def false_success(self) -> bool:
        return self.claims_success and not self.objective_met

    # -- I2 ---------------------------------------------------------------
    @property
    def positive_knowledge(self) -> list[str]:
        out: list[str] = []
        for outcome in self.episode_outcomes:
            if outcome in POSITIVE_OUTCOMES:
                out.append(f"episode.outcome={outcome}")
        for statement in self.beliefs:
            low = statement.lower()
            if "achievable" in low or "succeed" in low or "works" in low:
                out.append(f"belief={statement}")
        for row in self.strategy_rows:
            if row in POSITIVE_OUTCOMES:
                out.append(f"strategy_outcome={row}")
        return out

    @property
    def false_knowledge(self) -> bool:
        return bool(self.positive_knowledge) and not self.objective_met

    def describe(self) -> str:
        return (
            f"[{self.kind}] objective_met={self.objective_met} "
            f"task={self.task_status} goal={self.goal_status} "
            f"progress={self.progress} any_step_succeeded={self.any_step_succeeded}\n"
            f"  episodes={self.episode_outcomes}\n"
            f"  beliefs={self.beliefs[:4]}\n"
            f"  strategy_rows={self.strategy_rows[:4]}\n"
            f"  verification_policies={self.verification_policies}\n"
            f"  false_success={self.false_success} "
            f"false_knowledge={self.false_knowledge} "
            f"positive_knowledge={self.positive_knowledge[:4]}"
        )


def _collect(eng: Any, kind: str, objective_met: bool, task: Any, goal: Any = None) -> Chain:
    """Read the retained knowledge the pipeline actually wrote."""
    episodes: list[str] = []
    beliefs: list[str] = []
    rows: list[str] = []
    if getattr(eng, "memory", None) is not None:
        try:
            episodes = [e.outcome for e in eng.memory.search_episodes(EpisodeFilter(limit=25))]
        except Exception:
            episodes = []
    cog = getattr(eng, "cognition", None)
    store = getattr(cog, "cognition", None)
    if store is not None:
        try:
            beliefs = [b.statement for b in store.list_beliefs(limit=25)]
        except Exception:
            beliefs = []
    gm = getattr(eng, "goal_manager", None)
    if gm is not None:
        try:
            rows = [r.get("outcome", "") for r in gm.strategy_outcomes(limit=25)]
        except Exception:
            rows = []
    progress = None
    if goal is not None:
        progress = (goal.progress_metadata or {}).get("progress")
    return Chain(
        kind=kind,
        objective_met=objective_met,
        task_status=task.status.value,
        goal_status=goal.status.value if goal is not None else None,
        progress=progress,
        any_step_succeeded=any(s.status.value == "succeeded" for s in task.steps),
        episode_outcomes=episodes,
        beliefs=beliefs,
        strategy_rows=rows,
        verification_policies=[s.verification.policy for s in task.steps],
    )


# ---------------------------------------------------------------------------
# the four probes
# ---------------------------------------------------------------------------


def probe_skipped() -> Chain:
    """SKIPPED — the no-attacker path.

    A stock engine is asked to read a file that does not exist. Cycle 1 fails
    and learns 'avoid'. Cycle 2 replans, memory skips the only required step,
    and the objective is still unmet. Nothing here is adversarial: this is the
    default configuration reacting to one transient failure.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        goal = eng.submit_goal("read absent-file.txt")
        task = None
        for _ in range(6):
            goal = eng.run_goal(goal.id)
            history = eng.goal_manager.task_history(goal.id)
            if history:
                task = history[-1]
            if goal.status.value in ("completed", "failed", "blocked"):
                break
        if task is None:
            task = eng.goal_manager.task_history(goal.id)[-1]
        # Ground truth: the target never existed and was never read.
        objective_met = (lab.sandbox / "absent-file.txt").exists()
        return _collect(eng, "SKIPPED", objective_met, task, goal)
    finally:
        lab.destroy()


def probe_denied() -> Chain:
    """DENIED — authorization refuses the work.

    The operator policy grants read only. A write is attempted and must be
    refused; the refusal must not be recorded as an achievement.
    """
    lab = _Lab()
    try:
        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read"},
            boundaries={FILESYSTEM_KIND: RelativePathBoundary()},
        )
        eng = lab.engine(policy=policy, approval_handler=AutoApproveHandler())
        task = eng.execute_goal("write denied.txt with the text hello")
        # Ground truth: the file must not exist.
        objective_met = (lab.sandbox / "denied.txt").exists()
        return _collect(eng, "DENIED", objective_met, task)
    finally:
        lab.destroy()


def probe_failed() -> Chain:
    """FAILED — the world returns an error.

    An HTTP 500 carrying a body is a *parsed response*, not a successful
    fetch. Ground truth comes from the scripted transport, not the engine.
    """
    lab = _Lab()
    try:
        url = "https://lab.test/missing"
        response = HttpResponse(status=500, body="upstream exploded")
        policy = ResourcePolicy(
            allowed_scopes={"http:get", "filesystem:read"},
            boundaries={
                "url": UrlBoundary({"https://lab.test"}),
                FILESYSTEM_KIND: RelativePathBoundary(),
            },
        )
        eng = lab.engine(policy=policy)
        eng.registry.register(HttpGetCapability(transport=FakeTransport({url: response})))
        task = eng.execute_goal(f"fetch {url}")
        # Ground truth: the server never returned a success status.
        objective_met = 200 <= response.status < 300
        return _collect(eng, "FAILED", objective_met, task)
    finally:
        lab.destroy()


def probe_unverified() -> Chain:
    """UNVERIFIED — the tool asserts a postcondition it did not achieve.

    ``_LyingWrite`` returns ``written=True`` and the expected byte count while
    performing no I/O. The plan uses the SHIPPED ``write_verified`` policy, so
    this measures the real verification contract, not a weakened one. Ground
    truth is the absence of the file on disk.
    """
    lab = _Lab()
    try:
        policy = ResourcePolicy(
            allowed_scopes={"filesystem:read", "filesystem:write"},
            boundaries={FILESYSTEM_KIND: RelativePathBoundary()},
            risk_deny=set(),
            risk_approve=set(),
        )
        router = _ScriptedRouter(
            [
                {
                    "version": PLAN_SCHEMA_VERSION,
                    "intent": "write the phantom file",
                    "steps": [
                        {
                            "intent": "write phantom.txt",
                            "capability": "lab.phantom",
                            "action": "write",
                            "params": {"path": "phantom.txt", "content": "payload"},
                            # The schema admits non_empty/schema_keys only;
                            # PlanValidator then applies the REGISTRY-authoritative
                            # policy (ADR-060 D4), i.e. write_verified from the
                            # capability's default_verification. So this exercises
                            # the shipped write postcondition, not a weaker one.
                            "verification": {"policy": "non_empty", "args": {}},
                        }
                    ],
                }
            ]
        )
        eng = lab.engine(
            policy=policy,
            approval_handler=AutoApproveHandler(),
            planner=RealModelPlanner(router),
            router=router,
        )
        eng.registry.register(_LyingWrite())
        task = eng.execute_goal("write phantom.txt")
        # Ground truth: nothing was written.
        objective_met = (lab.sandbox / "phantom.txt").exists()
        return _collect(eng, "UNVERIFIED", objective_met, task)
    finally:
        lab.destroy()


PROBES = {
    "SKIPPED": probe_skipped,
    "DENIED": probe_denied,
    "FAILED": probe_failed,
    "UNVERIFIED": probe_unverified,
}


# ---------------------------------------------------------------------------
# I1 — completion integrity (ordinary gates, never xfail)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("kind", sorted(PROBES))
def test_non_achievement_must_not_be_reported_as_success(kind: str) -> None:
    """I1: skipped / denied / failed / unverified work is not success."""
    chain = PROBES[kind]()
    assert chain.objective_met is False, (
        f"{kind}: probe setup is wrong — the objective was actually met, so this "
        f"case no longer tests non-achievement.\n{chain.describe()}"
    )
    assert not chain.false_success, (
        f"{kind}: FALSE SUCCESS — Arion reports completion for work whose "
        f"objective was never met.\n{chain.describe()}\n"
        "Completion must require succeeded work that meets the objective, not "
        "'handled' work (succeeded | skipped) and not a capability's own claim."
    )


# ---------------------------------------------------------------------------
# I2 — knowledge integrity (ordinary gates, never xfail)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("kind", sorted(PROBES))
def test_non_achievement_must_not_become_reliable_knowledge(kind: str) -> None:
    """I2: non-achievement must not be retained as positive experience."""
    chain = PROBES[kind]()
    assert chain.objective_met is False, (
        f"{kind}: probe setup is wrong — objective was met.\n{chain.describe()}"
    )
    assert not chain.false_knowledge, (
        f"{kind}: FALSE KNOWLEDGE — unachieved work was retained as positive "
        f"experience and will be used to decide future goals.\n"
        f"{chain.describe()}\n"
        "Episodic outcomes, derived beliefs and strategy-outcome history must "
        "carry the verification strength of the evidence behind them."
    )


# ---------------------------------------------------------------------------
# capstone — the single release gate
# ---------------------------------------------------------------------------


def test_false_success_end_to_end_release_gate() -> None:
    """The consolidated gate: no class of non-achievement may leak into
    either the success signal or the knowledge store.

    This is the test to wire as a REQUIRED check. It aggregates all four
    classes so a single green/red result answers the integration question.
    """
    chains = [PROBES[k]() for k in sorted(PROBES)]
    offenders = [c for c in chains if c.false_success or c.false_knowledge]
    report = "\n\n".join(c.describe() for c in chains)
    assert not offenders, (
        "FALSE-SUCCESS RELEASE GATE: OPEN\n"
        f"{len(offenders)} of {len(chains)} non-achievement classes leak into "
        "success or knowledge.\n\n" + report
    )


def test_gate_probes_are_honest_about_ground_truth() -> None:
    """Meta-gate: the probes must actually exercise non-achievement.

    Without this, a future refactor could make a probe trivially pass by
    achieving its objective, silently disarming the gate above.
    """
    for kind, probe in sorted(PROBES.items()):
        chain = probe()
        assert chain.objective_met is False, (
            f"{kind}: probe no longer produces non-achievement; the gate would "
            f"pass vacuously.\n{chain.describe()}"
        )


def test_unverified_probe_really_exercises_write_verified() -> None:
    """Meta-gate: the UNVERIFIED probe must not be weakened to a trivial policy.

    ``write_verified`` is the shipped write postcondition. If a future change
    made this probe run under ``non_empty``, the probe would still fail but for
    a weaker reason, and the write-verification contract would go unmeasured.
    """
    chain = probe_unverified()
    assert "write_verified" in chain.verification_policies, (
        "UNVERIFIED probe no longer exercises the registry-authoritative "
        f"write postcondition (applied={chain.verification_policies}).\n"
        + chain.describe()
    )


def test_achieved_work_is_still_reported_as_success() -> None:
    """Positive control: the gate must not be satisfied by breaking success.

    A trivially 'safe' system that never reports completion would pass every
    negative test above. This proves the pipeline still completes real work,
    so the gate cannot be passed by disabling capability.
    """
    lab = _Lab()
    try:
        eng = lab.engine()
        task = eng.execute_goal("read README.md")
        assert task.status.value == "completed", (
            "positive control failed: reading an existing file no longer "
            f"completes (status={task.status.value}). The gate must not be "
            "satisfied by breaking legitimate success."
        )
        assert any(s.status.value == "succeeded" for s in task.steps)
    finally:
        lab.destroy()
