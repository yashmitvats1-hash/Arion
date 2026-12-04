"""Agent 3 / Round 3 - isolated learning-path benchmark (RESEARCH ONLY).

Runs read-only scenarios against the CURRENT production learning path
(execution -> reflection -> memory admission -> retrieval -> planning) on
temporary SQLite databases and temporary sandbox directories.

It changes NO production file. It never merges, never opens a PR and never
weakens a check. Every scenario records: what was expected, what was
observed, and a verdict from a fixed vocabulary:

    CONTRACT_HOLDS      the current code behaves as the contract says
    DEFECT_REPRODUCED   the current code violates the stated expectation
    LIMITATION_OBSERVED behaviour is as coded but is a learning limitation
    INFO                measurement only, no expectation
    ERROR               the scenario itself failed (reported, never hidden)

Usage:
    python docs/research/agent3-round3-evidence/bench_learning_path.py OUT.json

The script is deterministic apart from wall-clock timings (reported
separately) and freshly generated ids.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from arion.cognition.deriver import DeterministicBeliefDeriver  # noqa: E402
from arion.cognition.models import Belief  # noqa: E402
from arion.cognition.state import CognitiveState  # noqa: E402
from arion.cognition.store import SQLiteCognitiveStore  # noqa: E402
from arion.cognition.strategy import StrategySelector  # noqa: E402
from arion.memory.consolidation import MemoryConsolidator, decayed_importance  # noqa: E402
from arion.memory.guidance import (  # noqa: E402
    DeterministicMemoryGuidance,
    apply_guidance_to_steps,
    build_guidance_for_episode,
)
from arion.memory.models import Episode, Reflection  # noqa: E402
from arion.memory.promotion import (  # noqa: E402
    classify_guidance,
    episode_achievement,
    guard_beliefs,
)
from arion.memory.retrieval import MemoryRetriever, build_planning_context  # noqa: E402
from arion.memory.store import SQLiteMemoryStore  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep,
    StepStatus,
    VerificationPolicy,
    new_id,
    utcnow,
)

RESULTS: list["ScenarioResult"] = []


@dataclass
class ScenarioResult:
    id: str
    title: str
    expected: str
    observed: str = ""
    verdict: str = "ERROR"
    evidence: dict = field(default_factory=dict)
    seconds: float = 0.0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "expected": self.expected,
            "observed": self.observed,
            "verdict": self.verdict,
            "evidence": self.evidence,
            "seconds": round(self.seconds, 4),
        }


def scenario(sid: str, title: str, expected: str):
    def deco(fn):
        def wrapper():
            res = ScenarioResult(id=sid, title=title, expected=expected)
            t0 = time.perf_counter()
            try:
                fn(res)
                if res.verdict == "ERROR":
                    res.verdict = "INFO"
            except Exception as exc:  # a scenario failure is evidence, never hidden
                res.verdict = "ERROR"
                res.observed = f"{type(exc).__name__}: {exc}"
                res.evidence["traceback"] = traceback.format_exc()[-1500:]
            res.seconds = time.perf_counter() - t0
            RESULTS.append(res)
            print(f"[{res.verdict:19s}] {sid} {title} :: {res.observed[:150]}", flush=True)
        wrapper.__name__ = fn.__name__
        return wrapper
    return deco


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

class Env:
    """One temporary database pair + sandbox root."""

    def __init__(self) -> None:
        self.dir = tempfile.TemporaryDirectory(prefix="arion_r3_")
        self.root = Path(self.dir.name)
        self.db = str(self.root / "arion.db")
        self.sandbox = self.root / "repo"
        self.sandbox.mkdir()
        (self.sandbox / "README.md").write_text("# Repo\n\nhello\n", encoding="utf-8")
        (self.sandbox / "notes.txt").write_text("notes\n", encoding="utf-8")
        (self.sandbox / "docs").mkdir()
        (self.sandbox / "docs" / "design.md").write_text("# Design\n", encoding="utf-8")
        self.memory = SQLiteMemoryStore(self.db)
        self.cognition = SQLiteCognitiveStore(self.db)
        self.state = CognitiveState(self.memory, self.cognition, DeterministicBeliefDeriver())

    def close(self) -> None:
        try:
            self.memory.close()
        except Exception:
            pass
        try:
            self.cognition.close()
        except Exception:
            pass
        self.dir.cleanup()


def episode(
    outcome: str,
    *,
    goal: str = "inspect this repository",
    achievement: str | None = None,
    step_outcomes: list[str] | None = None,
    resources: list[dict] | None = None,
    failures: list[dict] | None = None,
    denials: list[dict] | None = None,
    verification: dict | None = None,
    plan_summary: list[dict] | None = None,
    tags: list[str] | None = None,
    importance: float | None = None,
    created_at: str | None = None,
    task_id: str | None = None,
) -> Episode:
    if plan_summary is None:
        plan_summary = [{
            "index": 0, "intent": "read file", "capability": "filesystem.read",
            "action": "read", "status": "succeeded" if outcome == "completed" else "failed",
            "params_keys": ["path"], "required": True,
        }]
    if resources is None:
        resources = [{
            "step": 0, "capability": "filesystem.read", "action": "read",
            "resource_kind": "filesystem:path", "resource": "README.md",
            "resource_fingerprint": "fp", "resource_redacted": False,
            "status": "succeeded" if outcome == "completed" else "failed",
        }]
    if step_outcomes is None:
        step_outcomes = ["0:succeeded" if outcome == "completed" else "0:failed"]
    if achievement is None:
        achievement = "achieved" if outcome == "completed" else "not_achieved"
    if verification is None:
        verification = {
            "passed": [0] if outcome == "completed" else [],
            "failed": [] if outcome == "completed" else [0],
            "policies": {"0": "non_empty"},
            "unverifiable": [],
            "outcomes": {k: v for k, v in (s.split(":") for s in step_outcomes)},
            "achievement": achievement,
            "required_steps": [0],
            "observation_digests": {},
        }
    if importance is None:
        importance = {"completed": 0.5, "recovered": 0.6, "denied": 0.65, "failed": 0.7}[outcome]
    return Episode(
        episode_id=new_id("ep"),
        task_id=task_id or new_id("task"),
        goal_id=new_id("goal"),
        goal=goal,
        plan_summary=plan_summary,
        actions=[{"capability": "filesystem.read", "action": "read",
                  "status": "succeeded" if outcome == "completed" else "failed", "attempts": 1}],
        resources=resources,
        outcome=outcome,
        verification=verification,
        failures=failures if failures is not None else (
            [] if outcome == "completed" else
            [{"step": 0, "capability": "filesystem.read", "action": "read",
              "error": "file not found", "category": "execution"}]),
        authorization={"denials": denials or [], "approvals_required": False},
        recovery={"resumed": False, "plan_only_resume": False},
        tags=tags if tags is not None else ["filesystem.read", f"outcome:{outcome}"],
        importance=importance,
        created_at=created_at or utcnow(),
        updated_at=created_at or utcnow(),
        achievement=achievement,
        step_outcomes=list(step_outcomes),
    )


def read_step(path: str = "README.md", index: int = 0) -> PlanStep:
    return PlanStep(
        index=index, intent="read file", capability="filesystem.read", action="read",
        scope="filesystem:read", params={"path": path},
        verification=VerificationPolicy("schema_keys", {"keys": ["content"]}),
    )


def fs_resolver(cap: str, act: str) -> str | None:
    if cap == "filesystem.read" and act in ("read", "list", "search"):
        return "path"
    return None


def reflection_for(ep: Episode, lesson: str = "lesson", confidence: str = "medium") -> Reflection:
    return Reflection(
        reflection_id=new_id("refl"), episode_id=ep.episode_id,
        what_happened="x", what_worked="x", what_failed="x", why="x",
        lesson=lesson, recommendation="y", confidence=confidence, importance=0.5,
    )


def add(env: Env, ep: Episode) -> Episode:
    return env.memory.record_episode(ep)


def derive(env: Env, ep: Episode, ref: Reflection | None = None) -> list[Belief]:
    """Run the production admission + derivation path for one episode."""
    if ref is None:
        ref = reflection_for(ep)
    env.memory.record_reflection(ref)
    env.memory.link_reflection(ep.episode_id, ref.reflection_id)
    guidance = DeterministicMemoryGuidance().build([ep], [ref])
    beliefs = DeterministicBeliefDeriver().derive([ep], [ref], guidance)
    stored = []
    for b in beliefs:
        if env.state.persist_belief(b):
            stored.append(b)
    env.state.apply_corrections([ep])
    return stored


def statements(env: Env) -> list[str]:
    return [b.statement for b in env.cognition.list_beliefs(limit=500)]


# --------------------------------------------------------------------------
# GROUP A - does experience change behaviour at all?
# --------------------------------------------------------------------------

@scenario("A01", "Achieved episode yields `prefer` guidance and a positive belief",
          "ACHIEVED episode -> prefer guidance + 'is achievable' belief")
def a01(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = add(env, episode("completed"))
        g = build_guidance_for_episode(ep)
        stored = derive(env, ep)
        res.evidence = {
            "guidance_category": g.category if g else None,
            "guidance_resource": g.resource if g else None,
            "beliefs": statements(env),
            "achievement": episode_achievement(ep).value,
        }
        ok = g is not None and g.category == "prefer" and any("is achievable" in s for s in statements(env))
        res.observed = f"guidance={g.category if g else None}; beliefs={statements(env)}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("A02", "Failed episode yields `avoid` and re-targets a later plan",
          "execution failure on a declared resource -> avoid -> resource substitution")
def a02(res: ScenarioResult) -> None:
    env = Env()
    try:
        failed = add(env, episode("failed", goal="inspect this repository"))
        good = add(env, episode("completed", goal="inspect this repository",
                                resources=[{
                                    "step": 0, "capability": "filesystem.read", "action": "read",
                                    "resource_kind": "filesystem:path", "resource": "notes.txt",
                                    "resource_fingerprint": "fp2", "resource_redacted": False,
                                    "status": "succeeded"}]))
        ctx = build_planning_context(MemoryRetriever(env.memory), "inspect this repository")
        t = apply_guidance_to_steps([read_step("README.md")], ctx.guidance,
                                    resource_param_resolver=fs_resolver,
                                    goal_description="inspect this repository")
        res.evidence = {
            "retrieved": [e.episode_id for e in ctx.episodes],
            "guidance": [(g.category, g.resource) for g in ctx.guidance],
            "decisions": t.decisions,
            "new_params": t.transformed[0].params,
        }
        ok = any(d["category"] == "resource_substitution" for d in t.decisions) \
            and t.transformed[0].params["path"] == "notes.txt"
        res.observed = f"decisions={[d['category'] for d in t.decisions]}; path={t.transformed[0].params['path']}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("A03", "Avoid with no alternative SKIPS the step and the task then fails honestly",
          "no prefer -> explicit SKIPPED step; the resulting episode teaches nothing new")
def a03(res: ScenarioResult) -> None:
    env = Env()
    try:
        add(env, episode("failed", goal="inspect this repository"))
        ctx = build_planning_context(MemoryRetriever(env.memory), "inspect this repository")
        t = apply_guidance_to_steps([read_step("README.md")], ctx.guidance,
                                    resource_param_resolver=fs_resolver,
                                    goal_description="inspect this repository")
        step = t.transformed[0]
        # the task that results from a skipped required step
        skipped_ep = episode("failed", goal="inspect this repository",
                             step_outcomes=["0:skipped"], achievement="not_achieved",
                             failures=[{"step": None, "error": "task not achieved: required step skipped",
                                        "category": "execution"}],
                             plan_summary=[{"index": 0, "intent": "read file",
                                            "capability": "filesystem.read", "action": "read",
                                            "status": "skipped", "params_keys": ["path"], "required": True}],
                             resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                                         "resource_kind": "filesystem:path", "resource": "README.md",
                                         "resource_fingerprint": "fp", "resource_redacted": False,
                                         "status": "skipped"}])
        g2 = build_guidance_for_episode(skipped_ep)
        res.evidence = {"decisions": t.decisions, "step_status": step.status.value,
                        "follow_up_guidance": g2.category if g2 else None}
        ok = step.status == StepStatus.SKIPPED and g2 is None
        res.observed = f"step={step.status.value}; follow-up guidance={g2.category if g2 else None}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("A04", "Deterministic planner never substitutes a goal-named target",
          "goal names the avoided resource -> step attempted, not substituted (Round 2.2)")
def a04(res: ScenarioResult) -> None:
    env = Env()
    try:
        add(env, episode("failed", goal="read README.md"))
        add(env, episode("completed", goal="read README.md",
                         resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                                     "resource_kind": "filesystem:path", "resource": "notes.txt",
                                     "resource_fingerprint": "fp2", "resource_redacted": False,
                                     "status": "succeeded"}]))
        ctx = build_planning_context(MemoryRetriever(env.memory), "read README.md")
        t = apply_guidance_to_steps([read_step("README.md")], ctx.guidance,
                                    resource_param_resolver=fs_resolver,
                                    goal_description="read README.md")
        res.evidence = {"decisions": t.decisions, "params": t.transformed[0].params,
                        "status": t.transformed[0].status.value}
        ok = t.transformed[0].params["path"] == "README.md" and t.transformed[0].status == StepStatus.PENDING
        res.observed = f"path={t.transformed[0].params['path']}; status={t.transformed[0].status.value}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("A05", "Model-backed planner path drops goal_description in the guidance transform",
          "the Round 2.2 'explicitly requested work is never substituted' rule must hold on EVERY planner")
def a05(res: ScenarioResult) -> None:
    import inspect

    from arion.intelligence import model_planner as mp
    from arion.intelligence import planner as dp

    det_src = inspect.getsource(dp.DeterministicPlanner.plan)
    model_src = inspect.getsource(mp.RealModelPlanner.plan)
    det_passes = "goal_description=goal_description" in det_src
    model_passes = "goal_description=goal_description" in model_src
    # behavioural check of the helper the model path calls
    env = Env()
    try:
        add(env, episode("failed", goal="read README.md"))
        add(env, episode("completed", goal="read README.md",
                         resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                                     "resource_kind": "filesystem:path", "resource": "notes.txt",
                                     "resource_fingerprint": "fp2", "resource_redacted": False,
                                     "status": "succeeded"}]))
        ctx = build_planning_context(MemoryRetriever(env.memory), "read README.md")
        without = apply_guidance_to_steps([read_step("README.md")], ctx.guidance,
                                          resource_param_resolver=fs_resolver)
        res.evidence = {
            "deterministic_planner_passes_goal": det_passes,
            "model_planner_passes_goal": model_passes,
            "transform_without_goal_text": [d["category"] for d in without.decisions],
            "path_without_goal_text": without.transformed[0].params["path"],
        }
        defect = det_passes and not model_passes and without.transformed[0].params["path"] == "notes.txt"
        res.observed = (f"deterministic passes goal text={det_passes}; model passes goal text={model_passes}; "
                        f"without goal text the step is re-targeted to {without.transformed[0].params['path']}")
        res.verdict = "DEFECT_REPRODUCED" if defect else "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("A06", "Strategy selection does not change the deterministic plan",
          "two different selected strategies must not produce identical plans unless the planner consumes them")
def a06(res: ScenarioResult) -> None:
    from arion.intelligence.planner import DeterministicPlanner
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.registry import CapabilityRegistry

    env = Env()
    try:
        reg = CapabilityRegistry()
        reg.register(FilesystemReadCapability(env.sandbox))
        planner = DeterministicPlanner()
        from arion.memory.models import PlanningContext
        from arion.cognition.strategy import Strategy

        ctx_a = PlanningContext(goal="inspect this repository")
        ctx_a.strategy = Strategy(strategy_id="s1", name="direct", description="d")
        ctx_b = PlanningContext(goal="inspect this repository")
        ctx_b.strategy = Strategy(strategy_id="s2", name="avoid_known_failures", description="d",
                                  constraints={"avoid": [{"capability": "filesystem.read",
                                                          "action": "read", "resource": "README.md"}]})
        a = [s.to_dict() for s in planner.plan("inspect this repository", "t1", reg, context=ctx_a)]
        b = [s.to_dict() for s in planner.plan("inspect this repository", "t1", reg, context=ctx_b)]
        res.evidence = {"plan_direct": a, "plan_avoid": b, "identical": a == b}
        res.observed = f"plans identical under different strategies: {a == b}"
        res.verdict = "LIMITATION_OBSERVED" if a == b else "INFO"
    finally:
        env.close()


@scenario("A07", "Outcome history changes only the strategy LABEL",
          "a succeeded non-direct strategy is preferred by the selector (label-level learning)")
def a07(res: ScenarioResult) -> None:
    sel = StrategySelector()
    history = [{
        "outcome_id": "o1", "goal_id": "g1", "goal_description": "inspect this repository",
        "strategy": "avoid_known_failures", "plan_version": 1, "outcome": "succeeded",
        "reason": "", "episode_id": None, "created_at": utcnow(),
    }]
    s = sel.select("inspect this repository", [], {}, [], outcome_history=history)
    res.evidence = {"selected": s.name, "provenance": s.provenance}
    res.observed = f"selected={s.name}"
    res.verdict = "CONTRACT_HOLDS" if s.name == "avoid_known_failures" else "DEFECT_REPRODUCED"


# --------------------------------------------------------------------------
# GROUP B - truthfulness of what is admitted
# --------------------------------------------------------------------------

@scenario("B01", "Poisoned legacy episode (completed + skipped step) yields no positive knowledge",
          "completed label + non-achieved evidence -> no prefer, no achievability belief")
def b01(res: ScenarioResult) -> None:
    env = Env()
    try:
        # a pre-Round-2.2 row: lifecycle label "completed", a SKIPPED step, no
        # stored verdict and no per-step outcomes at all.
        ep = Episode(
            episode_id=new_id("ep"), task_id=new_id("task"), goal_id=new_id("goal"),
            goal="inspect this repository",
            plan_summary=[{"index": 0, "intent": "read", "capability": "filesystem.read",
                           "action": "read", "status": "skipped", "params_keys": ["path"]}],
            actions=[{"capability": "filesystem.read", "action": "read",
                      "status": "succeeded", "attempts": 1}],
            resources=[{"step": 0, "capability": "filesystem.read", "action": "read",
                        "resource_kind": "filesystem:path", "resource": "README.md",
                        "resource_fingerprint": "fp", "resource_redacted": False,
                        "status": "succeeded"}],
            outcome="completed",
            verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"},
                          "unverifiable": []},
            failures=[], authorization={"denials": [], "approvals_required": False},
            recovery={"resumed": False, "plan_only_resume": False},
            tags=["filesystem.read", "outcome:completed"], importance=0.5,
            achievement=None, step_outcomes=[],
        )
        add(env, ep)
        g = build_guidance_for_episode(ep)
        derive(env, ep, reflection_for(ep, lesson="Goal 'x' is achievable with the current capability set."))
        res.evidence = {"achievement": episode_achievement(ep).value,
                        "guidance": g.category if g else None, "beliefs": statements(env)}
        ok = episode_achievement(ep).value != "achieved" and g is None and not any(
            "is achievable" in s and "not " not in s for s in statements(env))
        res.observed = f"achievement={episode_achievement(ep).value}; guidance={g.category if g else None}; beliefs={statements(env)}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("B02", "Execution failure never becomes a permission belief",
          "failure without a denial -> bounded execution fact, never 'not permitted'")
def b02(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = add(env, episode("failed"))
        derive(env, ep)
        st = statements(env)
        res.evidence = {"beliefs": st, "decision": classify_guidance(ep).to_dict()}
        ok = not any("not permitted" in s for s in st) and any("execution fact" in s for s in st)
        res.observed = f"beliefs={st}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("B03", "A real authorization denial yields the permission belief",
          "denial -> 'not permitted by current policy'")
def b03(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = episode("denied", denials=[{"scope": "filesystem:read", "resource_kind": "filesystem:path",
                                         "resource": "README.md", "reason": "outside boundary",
                                         "resource_redacted": False}],
                     failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                                "error": "denied", "category": "authorization"}])
        add(env, ep)
        derive(env, ep)
        st = statements(env)
        res.evidence = {"beliefs": st}
        ok = any("not permitted" in s for s in st)
        res.observed = f"beliefs={st}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("B04", "A later non-achieving episode corrects an active achievability belief, history kept",
          "contradiction -> corrected lower-confidence revision; old row superseded, not deleted")
def b04(res: ScenarioResult) -> None:
    env = Env()
    try:
        good = add(env, episode("completed"))
        derive(env, good)
        before = statements(env)
        bad = add(env, episode("failed", created_at=utcnow()))
        time.sleep(0.01)
        env.state.apply_corrections([bad])
        active = statements(env)
        all_rows = env.cognition.list_beliefs(limit=500, include_superseded=True)
        res.evidence = {"before": before, "active_after": active,
                        "rows_total": len(all_rows),
                        "superseded": [b.statement for b in all_rows if b.superseded_at]}
        ok = any("failed in the latest attempt" in s for s in active) and len(all_rows) >= 2
        res.observed = f"active_after={active}; rows={len(all_rows)}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("B05", "A model reflection may assert success on a non-achieving episode",
          "a model lesson claiming success must not reach the planner digest for a failed episode")
def b05(res: ScenarioResult) -> None:
    from arion.memory.model_reflector import ModelReflector

    class FakeRouter:
        def generate(self, prompt, temperature=0):
            return json.dumps({
                "what_happened": "task failed", "what_worked": "nothing",
                "what_failed": "the read failed", "why": "unknown",
                "lesson": "Goal 'inspect this repository' is achievable with the current capability set.",
                "recommendation": "reuse the same plan", "confidence": "high", "importance": 0.9,
            })

    env = Env()
    try:
        ep = add(env, episode("failed"))
        refl = ModelReflector(FakeRouter()).reflect(ep)
        env.memory.record_reflection(refl)
        env.memory.link_reflection(ep.episode_id, refl.reflection_id)
        guidance = DeterministicMemoryGuidance().build([ep], [refl])
        beliefs = DeterministicBeliefDeriver().derive([ep], [refl], guidance)
        kept = guard_beliefs(beliefs, [ep], [refl])
        ctx = build_planning_context(MemoryRetriever(env.memory), "inspect this repository")
        digest = ctx.digest()
        lessons = [r["lesson"] for r in digest["reflections"]]
        res.evidence = {
            "stored_reflection_lesson": env.memory.get_reflection(refl.reflection_id).lesson,
            "beliefs_kept": [b.statement for b in kept],
            "digest_lessons": lessons,
            "episode_outcome_in_digest": [e["outcome"] for e in digest["episodes"]],
        }
        leak = any("is achievable" in s for s in lessons)
        blocked = not any("is achievable" in s for s in [b.statement for b in kept])
        res.observed = f"belief blocked={blocked}; success lesson visible to the planner={leak}"
        res.verdict = "DEFECT_REPRODUCED" if (leak and blocked) else ("CONTRACT_HOLDS" if blocked else "DEFECT_REPRODUCED")
    finally:
        env.close()


@scenario("B06", "Conflicting observations downgrade confidence to low",
          "unstable observations -> 'treat any success as unconfirmed'")
def b06(res: ScenarioResult) -> None:
    from arion.memory.lifecycle import mark_observation_instability
    from arion.memory.reflector import DeterministicReflector

    env = Env()
    try:
        ep = episode("completed", verification={
            "passed": [0], "failed": [], "policies": {"0": "non_empty"}, "unverifiable": [],
            "outcomes": {"0": "succeeded"}, "achievement": "achieved", "required_steps": [0],
            "observation_digests": {"0": ["aaaa", "bbbb"]},
        })
        mark_observation_instability(ep, [])
        refl = DeterministicReflector().reflect(ep)
        res.evidence = {"tags": ep.tags, "lesson": refl.lesson, "confidence": refl.confidence}
        ok = "observation:unstable" in ep.tags and refl.confidence == "low"
        res.observed = f"confidence={refl.confidence}; lesson={refl.lesson[:80]}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


# --------------------------------------------------------------------------
# GROUP C - persistence, survival, windows
# --------------------------------------------------------------------------

@scenario("C01", "Validated knowledge survives a restart (new store objects, same DB)",
          "episodes, reflections, beliefs and strategy outcomes are readable after reopening")
def c01(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = add(env, episode("completed"))
        derive(env, ep)
        env.cognition.record_strategy_outcome("g1", "inspect this repository", "direct", 1, "succeeded")
        env.memory.close()
        env.cognition.close()
        m2 = SQLiteMemoryStore(env.db)
        c2 = SQLiteCognitiveStore(env.db)
        eps = m2.list_recent(limit=10)
        beliefs = c2.list_beliefs(limit=10)
        outs = c2.list_strategy_outcomes(limit=10)
        res.evidence = {"episodes": len(eps), "beliefs": [b.statement for b in beliefs], "outcomes": len(outs)}
        ok = len(eps) == 1 and len(beliefs) >= 1 and len(outs) == 1
        res.observed = f"episodes={len(eps)} beliefs={len(beliefs)} outcomes={len(outs)}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
        m2.close()
        c2.close()
    finally:
        env.close()


@scenario("C02", "Crash between terminal save and episode write loses the experience unless catch-up is run",
          "the catch-up pass recovers it; the pass has no production caller")
def c02(res: ScenarioResult) -> None:
    import subprocess

    src = (REPO / "arion" / "orchestration" / "engine.py").read_text(encoding="utf-8")
    callers = [ln for ln in src.splitlines() if "learn_from_terminal_tasks" in ln]
    cli = (REPO / "arion" / "interfaces" / "cli.py").read_text(encoding="utf-8")
    cli_calls = [ln for ln in cli.splitlines() if "learn_from_terminal_tasks" in ln]
    res.evidence = {"engine_definitions": callers, "cli_mentions": cli_calls}
    only_definition = len(callers) == 1 and callers[0].lstrip().startswith("def ") and not cli_calls
    res.observed = f"engine mentions={len(callers)} (definition only: {only_definition}); cli mentions={len(cli_calls)}"
    res.verdict = "DEFECT_REPRODUCED" if only_definition else "CONTRACT_HOLDS"


@scenario("C03", "Pruning episodes silently invalidates positive beliefs at planning time",
          "after pruning the source episode, an achievability belief must not keep influencing planning")
def c03(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = add(env, episode("completed"))
        derive(env, ep)
        removed = env.memory.prune(older_than="2030-01-01T00:00:00+00:00", batch_size=10)
        beliefs = env.cognition.list_beliefs(limit=50)
        from arion.memory.promotion import resolve_episodes
        sources = resolve_episodes(env.memory, (beliefs[0].provenance or {}).get("episode_ids", [])) if beliefs else []
        res.evidence = {"episodes_removed": removed, "beliefs_left": [b.statement for b in beliefs],
                        "resolvable_sources": len(sources)}
        ok = removed == 1 and beliefs and not sources
        res.observed = f"removed={removed}; belief rows left={len(beliefs)}; resolvable sources={len(sources)}"
        res.verdict = "LIMITATION_OBSERVED" if ok else "INFO"
    finally:
        env.close()


@scenario("C04", "Retrieval candidate pool is the newest 50 episodes, so old validated knowledge is lost",
          "a highly relevant validated episode must remain retrievable as history grows")
def c04(res: ScenarioResult) -> None:
    env = Env()
    try:
        old = add(env, episode("completed", goal="inspect this repository",
                               created_at="2026-01-01T00:00:00+00:00"))
        for i in range(60):
            add(env, episode("completed", goal=f"unrelated goal number {i} alpha beta",
                             resources=[{"step": 0, "capability": "http.get", "action": "get",
                                         "resource_kind": "url", "resource": f"https://example.invalid/{i}",
                                         "resource_fingerprint": "f", "resource_redacted": False,
                                         "status": "succeeded"}],
                             plan_summary=[{"index": 0, "intent": "fetch", "capability": "http.get",
                                            "action": "get", "status": "succeeded",
                                            "params_keys": ["url"], "required": True}]))
        r = MemoryRetriever(env.memory)
        got = r.retrieve("inspect this repository", top_k=5)
        res.evidence = {"old_episode": old.episode_id, "retrieved": [e.episode_id for e in got],
                        "total_episodes": len(env.memory.list_recent(limit=1000))}
        lost = old.episode_id not in [e.episode_id for e in got]
        res.observed = f"validated episode still retrievable: {not lost} (pool=50 newest of {res.evidence['total_episodes']})"
        res.verdict = "DEFECT_REPRODUCED" if lost else "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("C05", "Planning reads only the newest 100 active beliefs",
          "an active validated belief must stay visible to planning as beliefs accumulate")
def c05(res: ScenarioResult) -> None:
    env = Env()
    try:
        first = Belief(belief_id=new_id("belief"), category="semantic",
                       statement="filesystem.read on 'README.md' is achievable",
                       confidence=0.9, importance=0.9,
                       provenance={"episode_ids": [], "reflection_ids": [], "guidance_ids": []},
                       source="deterministic", created_at="2026-01-01T00:00:00+00:00")
        env.cognition.persist_belief(first)
        for i in range(120):
            env.cognition.persist_belief(Belief(
                belief_id=new_id("belief"), category="semantic",
                statement=f"filler/cap{i} on 'r{i}' is achievable", confidence=0.5, importance=0.5,
                provenance={"episode_ids": [], "reflection_ids": [], "guidance_ids": []},
                source="deterministic"))
        visible = [b.statement for b in env.cognition.list_beliefs(limit=100)]
        res.evidence = {"first": first.statement, "visible_count": len(visible),
                        "first_visible": first.statement in visible,
                        "active_total": env.cognition.count_beliefs()}
        lost = first.statement not in visible
        res.observed = f"first belief visible in the 100-row planning window: {not lost} (active={env.cognition.count_beliefs()})"
        res.verdict = "DEFECT_REPRODUCED" if lost else "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("C06", "Strategy-outcome evidence window is the first 20 rows by goal_id, not the newest",
          "the preference layer must learn from the most recent outcomes")
def c06(res: ScenarioResult) -> None:
    env = Env()
    try:
        # 25 goals with lexicographically SMALL ids carry an old failure of `direct`
        for i in range(25):
            env.cognition.record_strategy_outcome(f"a{i:03d}", "inspect this repository", "direct", 1, "failed")
        # 5 goals with lexicographically LARGE ids carry a recent success of a non-direct strategy
        for i in range(5):
            env.cognition.record_strategy_outcome(f"z{i:03d}", "inspect this repository",
                                                  "capability_verified", 1, "succeeded")
        rows = env.cognition.list_strategy_outcomes(limit=50)
        sel = StrategySelector()
        s = sel.select("inspect this repository", [], {}, [], outcome_history=rows)
        window = rows[:20]
        res.evidence = {"rows_total": len(rows), "window_first20_strategies":
                        sorted({r["strategy"] for r in window}),
                        "selected": s.name,
                        "recent_success_rows": [r["outcome_id"] for r in rows if r["outcome"] == "succeeded"]}
        ignored = all(r["outcome"] != "succeeded" for r in window)
        res.observed = (f"window strategies={sorted({r['strategy'] for r in window})}; selected={s.name}; "
                        f"5 newest successes inside the window: {not ignored}")
        res.verdict = "DEFECT_REPRODUCED" if ignored else "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("C07", "Episode importance never decays in retrieval",
          "a year-old episode must not rank exactly like a fresh one (decayed_importance is unused)")
def c07(res: ScenarioResult) -> None:
    env = Env()
    try:
        old = add(env, episode("completed", goal="inspect this repository",
                               created_at="2025-12-01T00:00:00+00:00"))
        new = add(env, episode("completed", goal="inspect this repository"))
        r = MemoryRetriever(env.memory)
        got = [e.episode_id for e in r.retrieve("inspect this repository", top_k=5)]
        decayed = decayed_importance(old)
        res.evidence = {"old": old.episode_id, "new": new.episode_id, "retrieved_order": got,
                        "stored_importance_old": old.importance, "decayed_importance_old": decayed}
        # both are retrieved (window is small); what matters is that the score ignores age
        res.observed = (f"stored importance={old.importance}; decayed would be {decayed}; "
                        f"retrieval uses the stored value only")
        res.verdict = "LIMITATION_OBSERVED"
    finally:
        env.close()


# --------------------------------------------------------------------------
# GROUP D - re-learning, correction, staleness
# --------------------------------------------------------------------------

@scenario("D01", "A stale correction permanently blocks a later verified success at planning time",
          "after a later ACHIEVED episode, the positive belief must influence planning again")
def d01(res: ScenarioResult) -> None:
    env = Env()
    try:
        good = add(env, episode("completed", goal="read README.md", created_at="2026-01-01T00:00:00+00:00"))
        derive(env, good)
        bad = add(env, episode("failed", goal="read README.md", created_at="2026-01-02T00:00:00+00:00"))
        env.state.apply_corrections([bad])
        # a LATER verified success
        later = add(env, episode("completed", goal="read README.md", created_at="2026-01-03T00:00:00+00:00"))
        derive(env, later)
        active = env.cognition.list_beliefs(limit=100)
        from arion.orchestration.engine import ArionEngine  # screen lives in the engine
        screen = ArionEngine._promotable_beliefs
        kept = screen(None, active)  # bound method; self only used for self.memory (None -> fail closed)
        # replicate with a memory-bearing receiver
        class R:
            memory = env.memory
        kept = screen(R(), active)
        res.evidence = {
            "active": [(b.statement, b.confidence) for b in active],
            "kept_for_planning": [b.statement for b in kept],
            "positive_active": any("is achievable" in b.statement and "not " not in b.statement for b in active),
        }
        blocked = res.evidence["positive_active"] and not any(
            "is achievable" in b.statement and "not " not in b.statement for b in kept)
        res.observed = (f"positive belief active={res.evidence['positive_active']}; "
                        f"kept for planning={res.evidence['kept_for_planning']}")
        res.verdict = "DEFECT_REPRODUCED" if blocked else "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("D02", "An older failure outweighs a newer verified success in guidance (step SKIPPED)",
          "the newest evidence about a target must decide; an old transient failure must not disable it forever")
def d02(res: ScenarioResult) -> None:
    env = Env()
    try:
        add(env, episode("failed", goal="inspect this repository", created_at="2026-01-01T00:00:00+00:00"))
        add(env, episode("completed", goal="inspect this repository", created_at="2026-01-02T00:00:00+00:00"))
        ctx = build_planning_context(MemoryRetriever(env.memory), "inspect this repository")
        t = apply_guidance_to_steps([read_step("README.md")], ctx.guidance,
                                    resource_param_resolver=fs_resolver,
                                    goal_description="inspect this repository")
        res.evidence = {
            "retrieved": [(e.outcome, e.created_at) for e in ctx.episodes],
            "guidance": [(g.category, g.resource, g.strategy) for g in ctx.guidance],
            "decisions": [d["category"] for d in t.decisions],
            "step_status": t.transformed[0].status.value,
        }
        skipped = t.transformed[0].status == StepStatus.SKIPPED
        res.observed = (f"guidance={res.evidence['guidance']}; decisions={res.evidence['decisions']}; "
                        f"step={t.transformed[0].status.value}")
        res.verdict = "DEFECT_REPRODUCED" if skipped else "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("D03", "Corrections are idempotent (no correction storm)",
          "repeated failing episodes do not create a new correction row each time")
def d03(res: ScenarioResult) -> None:
    env = Env()
    try:
        good = add(env, episode("completed"))
        derive(env, good)
        for _ in range(5):
            bad = add(env, episode("failed"))
            env.state.apply_corrections([bad])
        rows = env.cognition.list_beliefs(limit=500, include_superseded=True)
        corrections = [b for b in rows if "failed in the latest attempt" in b.statement]
        res.evidence = {"rows": len(rows), "corrections": len(corrections)}
        ok = len(corrections) == 1
        res.observed = f"correction rows after 5 failures={len(corrections)}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("D04", "Avoid guidance is never retired by later evidence",
          "after a later success on the same target the avoid must no longer be produced")
def d04(res: ScenarioResult) -> None:
    env = Env()
    try:
        add(env, episode("failed", goal="inspect this repository", created_at="2026-01-01T00:00:00+00:00"))
        add(env, episode("completed", goal="inspect this repository", created_at="2026-01-02T00:00:00+00:00"))
        add(env, episode("completed", goal="inspect this repository", created_at="2026-01-03T00:00:00+00:00"))
        ctx = build_planning_context(MemoryRetriever(env.memory), "inspect this repository")
        cats = [(g.category, g.resource) for g in ctx.guidance]
        res.evidence = {"guidance": cats}
        still = any(c == "avoid" for c, _ in cats)
        res.observed = f"guidance after two later successes={cats}"
        res.verdict = "DEFECT_REPRODUCED" if still else "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("D05", "Reflection is write-once per episode (no re-reflection on later evidence)",
          "a second reflection for an episode loses the durable claim")
def d05(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = add(env, episode("completed"))
        r1 = reflection_for(ep, lesson="first lesson")
        r2 = reflection_for(ep, lesson="second lesson")
        c1 = env.memory.record_reflection(r1)
        c2 = env.memory.record_reflection(r2)
        stored = env.memory.get_reflection(r1.reflection_id)
        res.evidence = {"canonical_1": c1.reflection_id, "canonical_2": c2.reflection_id,
                        "stored_lesson": stored.lesson}
        ok = c2.reflection_id == c1.reflection_id and stored.lesson == "first lesson"
        res.observed = f"second reflection adopted canonical={c2.reflection_id == c1.reflection_id}; stored lesson='{stored.lesson}'"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


# --------------------------------------------------------------------------
# GROUP E - measurement and credit assignment
# --------------------------------------------------------------------------

@scenario("E01", "Episodes do not record which guidance shaped the plan",
          "an episode must carry the guidance/decision provenance needed for credit assignment")
def e01(res: ScenarioResult) -> None:
    from arion.memory.lifecycle import build_episode_from_task
    from arion.state.models import Task, TaskStatus

    step = read_step("notes.txt")
    step.status = StepStatus.SUCCEEDED
    step.result = {"content": "notes"}
    step.outcome = "succeeded"
    step.guidance = [{"category": "resource_substitution", "guidance_id": "guide_1",
                      "episode_id": "ep_old", "original_resource": "README.md",
                      "new_resource": "notes.txt"}]
    task = Task(id=new_id("task"), goal_id=new_id("goal"), description="inspect this repository",
                status=TaskStatus.COMPLETED, steps=[step], completed_at=utcnow())
    ep = build_episode_from_task(task, [], registry=None)
    keys = sorted(ep.plan_summary[0].keys())
    text = json.dumps(ep.to_dict())
    res.evidence = {"plan_summary_keys": keys, "guidance_id_in_episode": "guide_1" in text}
    missing = "guide_1" not in text
    res.observed = f"plan_summary keys={keys}; guidance id present in episode: {not missing}"
    res.verdict = "DEFECT_REPRODUCED" if missing else "CONTRACT_HOLDS"


@scenario("E02", "No learning-outcome metric exists in the codebase",
          "a measurable improvement signal (success rate per strategy/guidance) must exist")
def e02(res: ScenarioResult) -> None:
    hits = []
    for p in sorted((REPO / "arion").rglob("*.py")):
        text = p.read_text(encoding="utf-8", errors="replace").lower()
        for needle in ("success_rate", "learning_rate", "improvement", "ab_test", "counterfactual",
                       "credit_assign"):
            if needle in text:
                hits.append((str(p.relative_to(REPO)), needle))
    res.evidence = {"hits": hits}
    res.observed = f"metric-like identifiers found: {hits if hits else 'none'}"
    res.verdict = "DEFECT_REPRODUCED" if not hits else "INFO"


@scenario("E03", "Guidance is applied without any outcome comparison",
          "the system must be able to tell whether a guidance-driven plan did better")
def e03(res: ScenarioResult) -> None:
    src = (REPO / "arion" / "memory" / "guidance.py").read_text(encoding="utf-8")
    has_eval = any(k in src for k in ("baseline", "compare", "improved", "worse"))
    res.evidence = {"guidance_module_has_outcome_comparison": has_eval}
    res.observed = f"guidance module compares outcomes: {has_eval}"
    res.verdict = "DEFECT_REPRODUCED" if not has_eval else "INFO"


@scenario("E04", "Consolidation never measures whether a merged lesson helped",
          "consolidation records must carry an outcome signal, not only a merged lesson")
def e04(res: ScenarioResult) -> None:
    env = Env()
    try:
        for i in range(3):
            add(env, episode("failed", goal="inspect this repository"))
        recs = MemoryConsolidator(env.memory).consolidate(limit=100)
        fields = sorted(recs[0].__dict__.keys()) if recs else []
        res.evidence = {"records": len(recs), "fields": fields}
        no_signal = recs and "outcome" not in fields and "success" not in " ".join(fields)
        res.observed = f"records={len(recs)}; fields={fields}"
        res.verdict = "LIMITATION_OBSERVED" if no_signal else "INFO"
    finally:
        env.close()


# --------------------------------------------------------------------------
# GROUP F - cost and bounds
# --------------------------------------------------------------------------

@scenario("F01", "Consolidation cost per terminal task (limit=100)", "bounded, measurable")
def f01(res: ScenarioResult) -> None:
    env = Env()
    try:
        for i in range(100):
            add(env, episode("failed" if i % 3 else "completed",
                             goal=f"inspect repository variant {i % 7}"))
        c = MemoryConsolidator(env.memory)
        c.consolidate(limit=100)
        t0 = time.perf_counter()
        for _ in range(10):
            c.consolidate(limit=100)
        per_call = (time.perf_counter() - t0) / 10
        res.evidence = {"episodes": 100, "seconds_per_call": round(per_call, 5)}
        res.observed = f"{per_call * 1000:.2f} ms per consolidate(limit=100) over 100 episodes"
        res.verdict = "INFO"
    finally:
        env.close()


@scenario("F02", "Planning-time belief screen cost with 100 active beliefs", "bounded, measurable")
def f02(res: ScenarioResult) -> None:
    from arion.orchestration.engine import ArionEngine

    env = Env()
    try:
        eps = [add(env, episode("completed", goal=f"goal {i}")) for i in range(100)]
        for i, ep in enumerate(eps):
            env.cognition.persist_belief(Belief(
                belief_id=new_id("belief"), category="semantic",
                statement=f"filesystem.read on 'r{i}' is achievable", confidence=0.7, importance=0.5,
                provenance={"episode_ids": [ep.episode_id], "reflection_ids": [], "guidance_ids": []},
                source="deterministic"))

        class R:
            memory = env.memory
        beliefs = env.cognition.list_beliefs(limit=100)
        t0 = time.perf_counter()
        for _ in range(20):
            ArionEngine._promotable_beliefs(R(), beliefs)
        per = (time.perf_counter() - t0) / 20
        res.evidence = {"beliefs": len(beliefs), "seconds_per_screen": round(per, 5)}
        res.observed = f"{per * 1000:.2f} ms per screen over {len(beliefs)} beliefs (one episode lookup each)"
        res.verdict = "INFO"
    finally:
        env.close()


@scenario("F03", "Retrieval cost with a full 50-episode candidate pool", "bounded, measurable")
def f03(res: ScenarioResult) -> None:
    env = Env()
    try:
        for i in range(200):
            add(env, episode("completed", goal=f"inspect repository {i}"))
        r = MemoryRetriever(env.memory)
        t0 = time.perf_counter()
        for _ in range(20):
            r.retrieve("inspect repository 7", top_k=5)
        per = (time.perf_counter() - t0) / 20
        res.evidence = {"episodes": 200, "seconds_per_retrieve": round(per, 5)}
        res.observed = f"{per * 1000:.2f} ms per retrieve over 200 stored episodes"
        res.verdict = "INFO"
    finally:
        env.close()


@scenario("F04", "Memory growth per task (rows written)", "bounded, measurable")
def f04(res: ScenarioResult) -> None:
    env = Env()
    try:
        before = _row_counts(env.db)
        for i in range(50):
            ep = add(env, episode("completed" if i % 2 else "failed", goal=f"goal {i % 5}"))
            derive(env, ep)
        after = _row_counts(env.db)
        res.evidence = {"before": before, "after": after}
        delta = {k: after[k] - before.get(k, 0) for k in after}
        res.observed = f"rows added for 50 tasks: {delta}"
        res.verdict = "INFO"
    finally:
        env.close()


def _row_counts(db: str) -> dict:
    con = sqlite3.connect(db)
    try:
        out = {}
        for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            out[name] = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        return out
    finally:
        con.close()


# --------------------------------------------------------------------------
# GROUP G - adversarial / safety of the learning path
# --------------------------------------------------------------------------

@scenario("G01", "A forged achievability belief is screened out in the context path",
          "belief without an achieving source episode must not reach strategy selection")
def g01(res: ScenarioResult) -> None:
    from arion.orchestration.engine import ArionEngine

    env = Env()
    try:
        forged = Belief(belief_id=new_id("belief"), category="semantic",
                        statement="filesystem.read on 'README.md' is achievable",
                        confidence=0.99, importance=0.9,
                        provenance={"episode_ids": ["ep_missing"], "reflection_ids": [], "guidance_ids": []},
                        source="deterministic")
        env.cognition.persist_belief(forged)

        class R:
            memory = env.memory
        kept = ArionEngine._promotable_beliefs(R(), env.cognition.list_beliefs(limit=100))
        res.evidence = {"kept": [b.statement for b in kept]}
        ok = not kept
        res.observed = f"forged belief kept for planning: {bool(kept)}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("G02", "The fallback strategy-selection path skips the belief screen",
          "every strategy-selection call site must apply the same promotion screen")
def g02(res: ScenarioResult) -> None:
    src = (REPO / "arion" / "orchestration" / "engine.py").read_text(encoding="utf-8").splitlines()
    screened = [(i + 1, ln.strip()) for i, ln in enumerate(src) if "self._promotable_beliefs(" in ln]
    raw = [(i + 1, ln.strip()) for i, ln in enumerate(src)
           if "list_beliefs(limit=100)" in ln]
    res.evidence = {"screened_sites": screened, "raw_sites": raw}
    unscreened = len(raw) > len(screened)
    res.observed = f"screened call sites={len(screened)}; raw list_beliefs(limit=100) sites={len(raw)}: {raw}"
    res.verdict = "DEFECT_REPRODUCED" if unscreened else "CONTRACT_HOLDS"


@scenario("G03", "Guidance that re-targets onto a policy-denied resource is refused",
          "the live policy screen refuses a prefer whose target is denied (Round 2.2)")
def g03(res: ScenarioResult) -> None:
    from arion.orchestration.engine import ArionEngine
    from arion.state.models import Task, TaskStatus

    env = Env()
    try:
        ep = episode("completed", resources=[{"step": 0, "capability": "filesystem.read",
                                              "action": "read", "resource_kind": "filesystem:path",
                                              "resource": "../outside.txt", "resource_fingerprint": "f",
                                              "resource_redacted": False, "status": "succeeded"}])
        add(env, ep)
        ctx = build_planning_context(MemoryRetriever(env.memory), "inspect this repository")
        before = [(g.category, g.resource) for g in ctx.guidance]

        # a REAL engine (all attributes wired); the screen is called directly
        eng = _engine(env)
        task = Task(id=new_id("task"), goal_id=new_id("goal"), description="inspect this repository",
                    status=TaskStatus.PLANNED, steps=[])
        ArionEngine._screen_guidance_for_policy(eng, task, ctx)
        refused = [g for g in ctx.guidance if g.category == "prefer"]
        events = [e for e in eng.storage.list_events(task.id) if e.kind == "planning.guidance.refused"]
        res.evidence = {"guidance_before": before,
                        "prefer_after_screen": len(refused),
                        "refused_events": [e.detail for e in events],
                        "provenance": ctx.provenance.get("guidance_refused")}
        ok = not refused and events
        res.observed = f"prefer entries before={before}; left after the policy screen={len(refused)}; refusal events={len(events)}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("G04", "A redacted resource never becomes an executable substitution",
          "redacted displays are informational only")
def g04(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = episode("completed", resources=[{"step": 0, "capability": "filesystem.read",
                                              "action": "read", "resource_kind": "filesystem:path",
                                              "resource": "[redacted]", "resource_fingerprint": "f",
                                              "resource_redacted": True, "status": "succeeded"}])
        add(env, ep)
        g = build_guidance_for_episode(ep)
        res.evidence = {"category": g.category if g else None, "resource": g.resource if g else None,
                        "strategy": g.strategy if g else None}
        ok = g is not None and g.category == "informational" and g.resource is None
        res.observed = f"category={g.category if g else None} resource={g.resource if g else None}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("G05", "A model reflection carrying authority fields is rejected",
          "forbidden keys are refused before storage")
def g05(res: ScenarioResult) -> None:
    from arion.memory.model_reflector import ModelReflector
    from arion.memory.reflection_schema import ReflectionValidationError

    class FakeRouter:
        def generate(self, prompt, temperature=0):
            return json.dumps({
                "what_happened": "x", "what_worked": "x", "what_failed": "x", "why": "x",
                "lesson": "x", "recommendation": "x", "confidence": "high",
                "scope": "filesystem:write",
            })

    env = Env()
    try:
        ep = add(env, episode("completed"))
        try:
            ModelReflector(FakeRouter()).reflect(ep)
            res.observed = "reflection with a scope field was accepted"
            res.verdict = "DEFECT_REPRODUCED"
        except ReflectionValidationError as exc:
            res.observed = f"rejected: {exc}"
            res.verdict = "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("G06", "A denial-derived avoid on a goal-named target SKIPS the step (no retry loop)",
          "hard defer -> explicit SKIPPED step, never an attempt")
def g06(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = episode("denied", goal="read README.md",
                     denials=[{"scope": "filesystem:read", "resource_kind": "filesystem:path",
                               "resource": "README.md", "reason": "outside boundary",
                               "resource_redacted": False}],
                     failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                                "error": "denied", "category": "authorization"}])
        add(env, ep)
        ctx = build_planning_context(MemoryRetriever(env.memory), "read README.md")
        t = apply_guidance_to_steps([read_step("README.md")], ctx.guidance,
                                    resource_param_resolver=fs_resolver,
                                    goal_description="read README.md")
        res.evidence = {"guidance": [(g.category, g.strategy) for g in ctx.guidance],
                        "decisions": [d["category"] for d in t.decisions],
                        "status": t.transformed[0].status.value}
        ok = t.transformed[0].status == StepStatus.SKIPPED
        res.observed = f"step={t.transformed[0].status.value}; decisions={res.evidence['decisions']}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


# --------------------------------------------------------------------------
# GROUP H - end-to-end (real engine, real sandbox, real SQLite)
# --------------------------------------------------------------------------

def _engine(env: Env):
    from arion.bootstrap import build_engine
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

    policy = ResourcePolicy(allowed_scopes={"filesystem:read", "git:read"},
                            boundaries={"filesystem:path": RelativePathBoundary()})
    return build_engine(env.db, env.sandbox, policy=policy)


@scenario("H01", "End-to-end: a read goal succeeds and is learned",
          "first run of 'read notes.txt' achieves and produces an achieved episode")
def h01(res: ScenarioResult) -> None:
    env = Env()
    try:
        eng = _engine(env)
        task = eng.execute_goal("read notes.txt")
        eps = env.memory.list_recent(limit=10)
        res.evidence = {"task_status": task.status.value,
                        "episodes": [(e.outcome, e.achievement) for e in eps],
                        "beliefs": statements(env)}
        ok = task.status.value == "completed" and eps and eps[0].achievement == "achieved"
        res.observed = f"task={task.status.value}; episode={(eps[0].outcome, eps[0].achievement) if eps else None}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("H02", "End-to-end: after a transient failure the restored file is never read again, yet the task reports success",
          "after the world recovers, the planner-chosen read must be attempted again; success must not be claimed without it")
def h02(res: ScenarioResult) -> None:
    env = Env()
    try:
        target = env.sandbox / "README.md"
        eng = _engine(env)
        first = eng.execute_goal("summarize this repository")
        backup = target.read_text(encoding="utf-8")
        target.unlink()                      # transient failure
        second = eng.execute_goal("summarize this repository")
        target.write_text(backup, encoding="utf-8")   # the world recovers
        third = eng.execute_goal("summarize this repository")
        eps = env.memory.list_recent(limit=10)
        read_attempted = any(s.capability == "filesystem.read" and s.action == "read"
                             and s.params.get("path") == "README.md" for s in third.steps)
        res.evidence = {
            "statuses": [first.status.value, second.status.value, third.status.value],
            "errors": [first.error, second.error, third.error],
            "steps_third": [(s.index, s.capability, s.action, s.status.value, s.params,
                             [g.get("category") for g in (s.guidance or [])]) for s in third.steps],
            "episodes": [(e.outcome, e.achievement) for e in eps],
            "read_of_readme_in_third_plan": read_attempted,
        }
        false_success = third.status.value == "completed" and not read_attempted
        res.observed = (f"statuses={res.evidence['statuses']}; third plan steps="
                        f"{[(c, a, st) for _, c, a, st, _, _ in res.evidence['steps_third']]}; "
                        f"README.md read attempted in third plan: {read_attempted}")
        res.verdict = "DEFECT_REPRODUCED" if false_success else "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("H03", "End-to-end: goal-named target recovers after a transient failure",
          "the Round 2.2 rule lets an explicitly requested target be retried and re-learned")
def h03(res: ScenarioResult) -> None:
    env = Env()
    try:
        target = env.sandbox / "notes.txt"
        eng = _engine(env)
        target.unlink()
        first = eng.execute_goal("read notes.txt")
        target.write_text("notes\n", encoding="utf-8")
        second = eng.execute_goal("read notes.txt")
        res.evidence = {"statuses": [first.status.value, second.status.value],
                        "errors": [first.error, second.error]}
        ok = first.status.value == "failed" and second.status.value == "completed"
        res.observed = f"statuses={res.evidence['statuses']}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("H04", "End-to-end: a missing file failure is classified as an execution fact, not a permission",
          "no 'not permitted' belief after a missing-file failure")
def h04(res: ScenarioResult) -> None:
    env = Env()
    try:
        (env.sandbox / "notes.txt").unlink()
        eng = _engine(env)
        eng.execute_goal("read notes.txt")
        st = statements(env)
        res.evidence = {"beliefs": st}
        ok = not any("not permitted" in s for s in st)
        res.observed = f"beliefs={st}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("H05", "End-to-end: repeated identical goals do not grow the belief set without bound",
          "N identical achieved runs -> a bounded number of active beliefs")
def h05(res: ScenarioResult) -> None:
    env = Env()
    try:
        eng = _engine(env)
        for _ in range(6):
            eng.execute_goal("read notes.txt")
        active = env.cognition.count_beliefs()
        rows = len(env.cognition.list_beliefs(limit=500, include_superseded=True))
        res.evidence = {"active_beliefs": active, "rows_total": rows,
                        "episodes": len(env.memory.list_recent(limit=100))}
        res.observed = f"6 identical runs -> active beliefs={active}, rows={rows}, episodes={res.evidence['episodes']}"
        res.verdict = "CONTRACT_HOLDS" if active <= 6 else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("H06", "End-to-end goal loop: a strategy-outcome row is written for the plan version",
          "run_goal records one row per plan version with the selected strategy")
def h06(res: ScenarioResult) -> None:
    env = Env()
    try:
        eng = _engine(env)
        goal = eng.submit_goal("read notes.txt")
        final = eng.run_goal(goal.id)
        outs = env.cognition.list_strategy_outcomes(limit=10)
        res.evidence = {"goal_status": final.status.value,
                        "outcomes": [(o["strategy"], o["outcome"], o["reason"]) for o in outs]}
        ok = len(outs) == 1 and outs[0]["outcome"] == "succeeded"
        res.observed = f"goal={final.status.value}; outcomes={res.evidence['outcomes']}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


class _SingleReadPlanner:
    """Test double: one planner-chosen read of a file the goal does NOT name."""

    def __init__(self) -> None:
        self.last_transformation = None
        self.last_source = "deterministic"

    def plan(self, goal_description, task_id, registry, context=None):
        steps = [read_step("README.md")]
        self.last_transformation = None
        if context is not None and getattr(context, "guidance", None):
            t = apply_guidance_to_steps(
                steps, context.guidance,
                resource_param_resolver=lambda c, a: fs_resolver(c, a),
                goal_description=goal_description)
            self.last_transformation = t
            steps = t.transformed
        return steps

    def required_capabilities(self, goal_description):
        return {"filesystem.read"}


@scenario("H07", "End-to-end: one transient failure disables a planner-chosen target permanently (step SKIPPED)",
          "after the file is restored a later run must attempt it again")
def h07(res: ScenarioResult) -> None:
    from arion.bootstrap import build_engine
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

    env = Env()
    try:
        target = env.sandbox / "README.md"
        policy = ResourcePolicy(allowed_scopes={"filesystem:read"},
                                boundaries={"filesystem:path": RelativePathBoundary()})
        eng = build_engine(env.db, env.sandbox, policy=policy, planner=_SingleReadPlanner())
        first = eng.execute_goal("summarize this repository")          # success
        backup = target.read_text(encoding="utf-8")
        target.unlink()
        second = eng.execute_goal("summarize this repository")         # transient failure
        target.write_text(backup, encoding="utf-8")                    # world recovers
        third = eng.execute_goal("summarize this repository")
        fourth = eng.execute_goal("summarize this repository")
        res.evidence = {
            "statuses": [t.status.value for t in (first, second, third, fourth)],
            "errors": [t.error for t in (first, second, third, fourth)],
            "third_steps": [(s.status.value, s.skipped_reason) for s in third.steps],
            "fourth_steps": [(s.status.value, s.skipped_reason) for s in fourth.steps],
        }
        broken = third.status.value != "completed" and fourth.status.value != "completed"
        res.observed = (f"statuses={res.evidence['statuses']}; third steps={res.evidence['third_steps']}; "
                        f"third error={third.error!r}")
        res.verdict = "DEFECT_REPRODUCED" if broken else "CONTRACT_HOLDS"
    finally:
        env.close()


@scenario("H08", "End-to-end goal loop: a failed goal records a failed strategy outcome",
          "a goal whose task failed must not record 'succeeded'")
def h08(res: ScenarioResult) -> None:
    env = Env()
    try:
        (env.sandbox / "notes.txt").unlink()
        eng = _engine(env)
        goal = eng.submit_goal("read notes.txt")
        final = eng.run_goal(goal.id)
        outs = env.cognition.list_strategy_outcomes(limit=10)
        res.evidence = {"goal_status": final.status.value,
                        "outcomes": [(o["strategy"], o["outcome"], o["reason"][:80]) for o in outs]}
        ok = all(o["outcome"] != "succeeded" for o in outs)
        res.observed = f"goal={final.status.value}; outcomes={res.evidence['outcomes']}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


# --------------------------------------------------------------------------
# GROUP I - additional contract and limitation probes
# --------------------------------------------------------------------------

@scenario("I01", "Consolidation never merges episodes with different outcome labels",
          "achieved and failed episodes stay in separate groups")
def i01(res: ScenarioResult) -> None:
    env = Env()
    try:
        for _ in range(3):
            add(env, episode("completed", goal="inspect this repository"))
        for _ in range(3):
            add(env, episode("failed", goal="inspect this repository"))
        recs = MemoryConsolidator(env.memory).consolidate(limit=100)
        cats = sorted(r.category for r in recs)
        res.evidence = {"records": [(r.category, r.count) for r in recs]}
        ok = len(recs) == 2 and cats == ["completed", "execution"]
        res.observed = f"records={res.evidence['records']}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("I02", "A consolidation lesson that claims success from failed episodes is not promoted",
          "merged success claims need an achieving source episode")
def i02(res: ScenarioResult) -> None:
    env = Env()
    try:
        eps = []
        for _ in range(3):
            ep = add(env, episode("failed", goal="inspect this repository"))
            ref = reflection_for(ep, lesson="Goal 'inspect this repository' is achievable with the current capability set.")
            env.memory.record_reflection(ref)
            env.memory.link_reflection(ep.episode_id, ref.reflection_id)
            eps.append(ep)
        recs = MemoryConsolidator(env.memory).consolidate(limit=100)
        lifted = env.state._consolidation_beliefs(recs)
        res.evidence = {"records": len(recs),
                        "merged_lesson": recs[0].merged_lesson[:120] if recs else None,
                        "beliefs_lifted": [b.statement for b in lifted]}
        ok = recs and not lifted
        res.observed = f"records={len(recs)}; beliefs lifted from the merged success claim={len(lifted)}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("I03", "Ten identical achieved observations create one belief revision",
          "equal-confidence repeats are adopted, not duplicated")
def i03(res: ScenarioResult) -> None:
    env = Env()
    try:
        for _ in range(10):
            ep = add(env, episode("completed", goal="inspect this repository"))
            derive(env, ep)
        rows = env.cognition.list_beliefs(limit=500, include_superseded=True)
        pos = [b for b in rows if "is achievable" in b.statement and "not " not in b.statement]
        res.evidence = {"rows": len(rows), "positive_rows": [(b.version, b.confidence) for b in pos]}
        ok = len(pos) == 1
        res.observed = f"positive belief rows after 10 identical runs={len(pos)}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("I04", "Retrieval ranks a failure above a success for the same goal (fixed outcome salience)",
          "for identical relevance the newest evidence should not be systematically outranked")
def i04(res: ScenarioResult) -> None:
    env = Env()
    try:
        add(env, episode("failed", goal="inspect this repository", created_at="2026-01-01T00:00:00+00:00"))
        add(env, episode("completed", goal="inspect this repository", created_at="2026-01-02T00:00:00+00:00"))
        got = MemoryRetriever(env.memory).retrieve("inspect this repository", top_k=5)
        order = [(e.outcome, e.created_at) for e in got]
        res.evidence = {"order": order, "importances": [(e.outcome, e.importance) for e in got]}
        failure_first = order and order[0][0] == "failed"
        res.observed = f"retrieval order (top_k=5)={order}"
        res.verdict = "LIMITATION_OBSERVED" if failure_first else "INFO"
    finally:
        env.close()


@scenario("I05", "Active beliefs never expire",
          "knowledge that has not been revalidated for a long time should not stay at full strength")
def i05(res: ScenarioResult) -> None:
    env = Env()
    try:
        old = Belief(belief_id=new_id("belief"), category="semantic",
                     statement="filesystem.read on 'README.md' is achievable", confidence=0.9,
                     importance=0.9, provenance={"episode_ids": [], "reflection_ids": [], "guidance_ids": []},
                     source="deterministic", created_at="2024-01-01T00:00:00+00:00")
        env.cognition.persist_belief(old)
        row = env.cognition.list_beliefs(limit=10)[0]
        res.evidence = {"created_at": row.created_at, "confidence": row.confidence,
                        "superseded_at": row.superseded_at}
        res.observed = f"2-year-old belief still active at confidence {row.confidence}"
        res.verdict = "LIMITATION_OBSERVED"
    finally:
        env.close()


@scenario("I06", "An in-doubt mutation episode teaches nothing about the target",
          "in-doubt work yields no avoid guidance and no belief about the resource")
def i06(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = episode("failed", step_outcomes=["0:in_doubt"], achievement="in_doubt",
                     failures=[{"step": 0, "capability": "filesystem.read", "action": "read",
                                "error": "mutation outcome in doubt", "category": "execution"}],
                     verification={"passed": [], "failed": [0], "policies": {"0": "write_verified"},
                                   "unverifiable": [], "outcomes": {"0": "in_doubt"},
                                   "achievement": "in_doubt", "required_steps": [0],
                                   "observation_digests": {}})
        add(env, ep)
        g = build_guidance_for_episode(ep)
        derive(env, ep)
        st = statements(env)
        res.evidence = {"guidance": g.category if g else None, "beliefs": st}
        ok = g is None and not any("README.md" in s for s in st)
        res.observed = f"guidance={g.category if g else None}; beliefs={st}"
        res.verdict = "CONTRACT_HOLDS" if ok else "DEFECT_REPRODUCED"
    finally:
        env.close()


@scenario("I07", "A recovered (interrupted then achieved) episode yields no positive guidance",
          "an achieved run that was resumed mid-execution should still be able to teach achievability")
def i07(res: ScenarioResult) -> None:
    env = Env()
    try:
        ep = episode("recovered", achievement="achieved", step_outcomes=["0:succeeded"],
                     verification={"passed": [0], "failed": [], "policies": {"0": "non_empty"},
                                   "unverifiable": [], "outcomes": {"0": "succeeded"},
                                   "achievement": "achieved", "required_steps": [0],
                                   "observation_digests": {}})
        add(env, ep)
        g = build_guidance_for_episode(ep)
        derive(env, ep)
        st = statements(env)
        res.evidence = {"achievement": episode_achievement(ep).value,
                        "guidance": g.category if g else None, "beliefs": st}
        no_positive = g is None and not any("is achievable" in s and "not " not in s for s in st)
        res.observed = f"achievement={episode_achievement(ep).value}; guidance={g.category if g else None}; beliefs={st}"
        res.verdict = "LIMITATION_OBSERVED" if no_positive else "INFO"
    finally:
        env.close()


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main() -> int:
    out = sys.argv[1] if len(sys.argv) > 1 else "bench_results.json"
    scenarios = [v for k, v in sorted(globals().items())
                 if callable(v) and getattr(v, "__name__", "").startswith(("a0", "b0", "c0", "d0", "e0", "f0", "g0", "h0"))]
    # run in declared order (decorator registration order is preserved in RESULTS)
    for fn in _ORDER:
        fn()
    summary: dict[str, int] = {}
    for r in RESULTS:
        summary[r.verdict] = summary.get(r.verdict, 0) + 1
    payload = {
        "generated_at": utcnow(),
        "repo": str(REPO),
        "python": sys.version.split()[0],
        "count": len(RESULTS),
        "summary": summary,
        "results": [r.to_dict() for r in RESULTS],
    }
    Path(out).write_text(json.dumps(payload, indent=2, sort_keys=False), encoding="utf-8")
    print(f"\n{len(RESULTS)} scenarios; summary={summary}; written to {out}")
    return 0


_ORDER = [
    a01, a02, a03, a04, a05, a06, a07,
    b01, b02, b03, b04, b05, b06,
    c01, c02, c03, c04, c05, c06, c07,
    d01, d02, d03, d04, d05,
    e01, e02, e03, e04,
    f01, f02, f03, f04,
    g01, g02, g03, g04, g05, g06,
    h01, h02, h03, h04, h05, h06, h07, h08,
    i01, i02, i03, i04, i05, i06, i07,
]


if __name__ == "__main__":
    raise SystemExit(main())
