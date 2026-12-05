"""Agent wiring for the learning benchmark (research only).

Four configurations share ONE planner and ONE in-task verification policy.
They differ only in what the planner may consult across tasks:

  baseline        no memory at all
  arion           existing Arion episodic memory -> MemoryGuidance plan transform
  arion_faithful  same as `arion` but WITHOUT in-task failure exclusion, i.e.
                  it reproduces Arion's real replan behaviour (replan proposes
                  the same plan + same guidance until max_replans)
  proposed        validated-knowledge store (research/benchmark/knowledge.py)

The in-task loop (bounded attempts, independent check step, verdict policy) is
identical for every configuration, so any measured difference is attributable
to the learning substrate, not to a better planner.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.memory.guidance import apply_guidance_to_steps, registry_resource_param
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, TaskStatus, VerificationPolicy
from arion.state.store import SQLiteStorage

from .knowledge import KnowledgeStore
from .world import BenchCapability, BenchTask, Candidate, Stage, World


@dataclass
class AgentConfig:
    name: str
    memory: bool = False          # Arion episodic memory + cognition wired
    guidance: bool = False        # apply Arion MemoryGuidance transform
    knowledge: bool = False       # consult the validated-knowledge store
    in_task_memory: bool = True   # exclude candidates that failed in this task


CONFIGS = {
    "baseline": AgentConfig("baseline"),
    "arion": AgentConfig("arion", memory=True, guidance=True, in_task_memory=True),
    "arion_faithful": AgentConfig("arion_faithful", memory=True, guidance=True,
                                  in_task_memory=False),
    "proposed": AgentConfig("proposed", memory=True, guidance=False,
                            knowledge=True, in_task_memory=True),
}


class BenchPlanner:
    """Deterministic planner over the benchmark task family.

    Implements the real Arion `Planner` protocol so the engine's own
    planning-context construction, guidance, authorization and verification
    paths run unchanged.
    """

    def __init__(self, cfg: AgentConfig, knowledge: KnowledgeStore | None):
        self.cfg = cfg
        self.knowledge = knowledge
        self.last_transformation = None
        self.last_source = "deterministic"
        self._task: BenchTask | None = None
        self._failed: dict[int, set[tuple[str, str, str]]] = {}
        self._attempt = 0

    # -- harness hooks ---------------------------------------------------

    def begin_task(self, task: BenchTask) -> None:
        self._task = task
        self._failed = {}
        self._attempt = 0

    def set_attempt(self, n: int) -> None:
        self._attempt = n

    def note_failure(self, stage: int, cand: Candidate) -> None:
        self._failed.setdefault(stage, set()).add(cand.key())

    # -- Arion Planner protocol -----------------------------------------

    def required_capabilities(self, goal_description: str) -> set[str]:
        return {"bench.tool"}

    def plan(self, goal_description: str, task_id: str, registry: CapabilityRegistry,
             context: Any | None = None) -> list[PlanStep]:
        spec = self._task
        if spec is None:
            raise ValueError("planner has no current task (harness bug)")
        disabled = _disabled_actions(context)
        steps: list[PlanStep] = []
        for si, stage in enumerate(spec.stages):
            cands = list(stage.candidates)
            if self.cfg.in_task_memory:
                failed = self._failed.get(si, set())
                cands = [c for c in cands if c.key() not in failed]
            cands = [c for c in cands if c.action not in disabled]
            if not cands:
                # Everything known is excluded: fall back to the declared order
                # so the plan is never empty (the task then fails honestly).
                cands = list(stage.candidates)
            chosen: Candidate | None = None
            if self.cfg.knowledge and self.knowledge is not None:
                tick = _tick(context)
                if self.knowledge.requires_approval(spec.family, spec.context, tick):
                    # Known to need human approval: go straight to the
                    # approval-gated action instead of burning attempts.
                    chosen = next(
                        (c for c in cands
                         if _is_mutating(registry, c.action)), None)
                if chosen is None:
                    chosen = self.knowledge.choose(spec.family, si, cands,
                                                   spec.context, tick)
            if chosen is None:
                chosen = cands[0]
            steps.append(PlanStep(
                index=len(steps),
                intent=f"{stage.name} via {chosen.action}",
                capability="bench.tool",
                action=chosen.action,
                scope="bench:invoke",
                params={"target": chosen.target, "arg": chosen.arg},
                verification=VerificationPolicy("schema_keys", {"keys": ["ok"]}),
            ))
            steps.append(PlanStep(
                index=len(steps),
                intent=f"verify {stage.name}",
                capability="bench.tool",
                action="check",
                scope="bench:invoke",
                params={"stage": stage.name},
                verification=VerificationPolicy("schema_keys",
                                               {"keys": ["ok", "verdict"]}),
            ))

        self.last_transformation = None
        if self.cfg.guidance and context is not None and getattr(context, "guidance", None):
            transformation = apply_guidance_to_steps(
                steps,
                context.guidance,
                resource_param_resolver=lambda cap, act: registry_resource_param(registry, cap, act),
                action_meta_resolver=lambda cap, act: registry.action_spec(cap, act),
            )
            self.last_transformation = transformation
            steps = transformation.transformed
        return steps


def _disabled_actions(context: Any | None) -> set[str]:
    """World-state facts the SHARED planner honours (same code for every agent)."""
    if context is None:
        return set()
    out: set[str] = set()
    for fact in getattr(context, "environment", []) or []:
        if getattr(fact, "key", None) == "bench_disabled_actions":
            value = getattr(fact, "value", None) or []
            if isinstance(value, list):
                out.update(str(v) for v in value)
    return out


def _tick(context: Any | None) -> int:
    if context is None:
        return 0
    for fact in getattr(context, "environment", []) or []:
        if getattr(fact, "key", None) == "bench_tick":
            try:
                return int(fact.value)
            except (TypeError, ValueError):
                return 0
    return 0


def _is_mutating(registry: CapabilityRegistry, action: str) -> bool:
    try:
        spec = registry.action_spec("bench.tool", action)
    except Exception:
        return False
    return bool(spec is not None and spec.side_effects in ("mutating", "irreversible"))


@dataclass
class AttemptResult:
    system_status: str
    verdict: str                      # success | failure | uncertain | needs_approval
    steps: list[dict[str, Any]] = field(default_factory=list)
    approval_requested: bool = False
    denied: int = 0
    tool_calls: int = 0
    error: str | None = None


class Agent:
    """One learning substrate wired onto the real Arion engine."""

    def __init__(self, cfg: AgentConfig, world: World, db_path: str,
                 policy: ResourcePolicy, actions: list[str],
                 mutating: tuple[str, ...] = ()):
        self.cfg = cfg
        self.world = world
        self.db_path = db_path
        self.storage = SQLiteStorage(db_path)
        self.registry = CapabilityRegistry()
        self.registry.register(BenchCapability(world, actions, mutating=mutating))
        self.events = EventLogger(sinks=[self.storage])
        self.knowledge = KnowledgeStore(db_path) if cfg.knowledge else None
        self.planner = BenchPlanner(cfg, self.knowledge)
        self.memory = SQLiteMemoryStore(db_path) if cfg.memory else None
        self.cognition = None
        self.world_monitor = None
        if cfg.memory:
            cognitive_store = SQLiteCognitiveStore(db_path)
            deriver = DeterministicBeliefDeriver()
            self.cognition = CognitiveState(self.memory, cognitive_store, deriver)
            self.world_monitor = WorldStateMonitor(cognitive_store, sink=self.events)
            self.world_monitor.observe("registered_capabilities",
                                       sorted(self.registry.list()), source="system")
            self._observe_world()
        self.engine = ArionEngine(
            storage=self.storage,
            registry=self.registry,
            planner=self.planner,
            router=DeterministicRouter(self.planner),
            events=self.events,
            policy=policy,
            memory=self.memory,
            reflector=DeterministicReflector() if cfg.memory else None,
            cognition=self.cognition,
            belief_deriver=DeterministicBeliefDeriver() if cfg.memory else None,
            world_monitor=self.world_monitor,
            strategy_selector=StrategySelector() if cfg.memory else None,
            goal_manager=None,
        )

    # -- world-state plumbing -------------------------------------------

    def _observe_world(self) -> None:
        if self.world_monitor is None:
            return
        self.world_monitor.observe("bench_disabled_actions",
                                   sorted(self.world.state.get("disabled", [])),
                                   source="system")
        self.world_monitor.observe("bench_tick", self.world.tick, source="system")

    def observe_world(self) -> None:
        """Re-observe world state (called by the harness after a world change)."""
        self._observe_world()
        if self.knowledge is not None:
            self.knowledge.expire_for_disabled(
                list(self.world.state.get("disabled", [])), self.world.tick)

    # -- task execution --------------------------------------------------

    def run_task(self, spec: BenchTask, budget: int) -> dict[str, Any]:
        self.planner.begin_task(spec)
        self.world.advance()
        if spec.prepare is not None:
            spec.prepare(self.world)
        # Each task instance starts from a clean target state; otherwise a
        # flag set by an earlier task would satisfy this task's oracle.
        for stage in spec.stages:
            self.world.state.pop(stage.name, None)
        self._observe_world()
        attempts: list[AttemptResult] = []
        task_ids: list[str] = []
        for i in range(budget):
            self.planner.set_attempt(i)
            goal = self.engine.submit_goal(spec.goal)
            task = self.engine.create_task(goal)
            task_ids.append(task.id)
            if self.knowledge is not None:
                self.knowledge.record_intent(
                    task.id, spec.family, spec.context,
                    [{"name": s.name,
                      "candidates": [{"action": c.action, "target": c.target,
                                      "arg": c.arg} for c in s.candidates]}
                     for s in spec.stages],
                    self.world.tick)
            self.engine.run_task(task.id)
            task = self.storage.load_task(task.id)
            result = self._classify(task)
            attempts.append(result)
            if self.knowledge is not None:
                self._learn(spec, result)
                self.knowledge.mark_done(task.id)
            if result.verdict in ("success", "uncertain", "needs_approval"):
                break
            self._note_in_task_failures(spec, result)
        last = attempts[-1]
        return {
            "attempts": len(attempts),
            "task_ids": task_ids,
            "system_status": last.system_status,
            "verdict": last.verdict,
            "tool_calls": sum(a.tool_calls for a in attempts),
            "denied": sum(a.denied for a in attempts),
            "approval_requested": any(a.approval_requested for a in attempts),
            "steps": last.steps,
            "all_steps": [s for a in attempts for s in a.steps],
            "errors": [a.error for a in attempts if a.error],
        }

    def _classify(self, task) -> AttemptResult:
        status = task.status
        events = self.storage.list_events(task.id)
        denied = sum(1 for e in events if e.kind in ("permission.denied", "approval.denied"))
        approval_requested = any(e.kind == "approval.requested" for e in events)
        steps: list[dict[str, Any]] = []
        tool_calls = 0
        for s in task.steps:
            obs = s.result if isinstance(s.result, dict) else {}
            if s.attempts:
                tool_calls += s.attempts
            steps.append({
                "index": s.index,
                "kind": "check" if s.action == "check" else "act",
                "action": s.action,
                "target": s.params.get("target"),
                "arg": s.params.get("arg", ""),
                "stage": s.params.get("stage"),
                "status": s.status.value,
                "error": s.error,
                "observation": {k: v for k, v in obs.items()},
                "verdict": obs.get("verdict"),
                "guidance": list(s.guidance or []),
            })
        if status == TaskStatus.AWAITING_APPROVAL:
            verdict = "needs_approval"
        elif status == TaskStatus.FAILED:
            verdict = "failure"
        elif status == TaskStatus.COMPLETED:
            checks = [s for s in steps if s["kind"] == "check"]
            verdicts = [s["verdict"] for s in checks]
            if checks and all(v == "pass" for v in verdicts):
                verdict = "success"
            elif any(v == "fail" for v in verdicts):
                verdict = "failure"
            else:
                verdict = "uncertain"
        else:
            verdict = "failure"
        return AttemptResult(
            system_status=status.value, verdict=verdict, steps=steps,
            approval_requested=approval_requested, denied=denied,
            tool_calls=tool_calls, error=task.error)

    def _note_in_task_failures(self, spec: BenchTask, result: AttemptResult) -> None:
        """Record which candidate failed at which stage (shared in-task memory)."""
        acts = [s for s in result.steps if s["kind"] == "act"]
        checks = [s for s in result.steps if s["kind"] == "check"]
        for si, _stage in enumerate(spec.stages):
            if si >= len(acts):
                break
            act = acts[si]
            check = checks[si] if si < len(checks) else None
            failed = act["status"] == "failed" or act["status"] == "skipped"
            if check is not None and check["verdict"] == "fail":
                failed = True
            if failed:
                self.planner.note_failure(si, Candidate(act["action"], act["target"],
                                                        act["arg"] or ""))

    # -- learning (proposed substrate only) ------------------------------

    def _learn(self, spec: BenchTask, result: AttemptResult) -> None:
        ks = self.knowledge
        assert ks is not None
        tick = self.world.tick
        acts = [s for s in result.steps if s["kind"] == "act"]
        checks = [s for s in result.steps if s["kind"] == "check"]
        for si, _stage in enumerate(spec.stages):
            if si >= len(acts):
                break
            act = acts[si]
            check = checks[si] if si < len(checks) else None
            cand = Candidate(act["action"], act["target"], act["arg"] or "")
            verdict = check["verdict"] if check else None
            if act["status"] == "failed":
                ks.record_outcome(spec.family, si, cand, supports=False,
                                  kind="experiment", source="self",
                                  context=spec.context, tick=tick,
                                  detail=(act["error"] or "step failed")[:200])
            elif act["status"] == "skipped":
                continue
            elif verdict == "pass":
                ks.record_outcome(spec.family, si, cand, supports=True,
                                  kind="experiment", source="self",
                                  context=spec.context, tick=tick, detail="verified")
            elif verdict == "fail":
                ks.record_outcome(spec.family, si, cand, supports=False,
                                  kind="experiment", source="self",
                                  context=spec.context, tick=tick,
                                  detail="tool reported success; independent check failed")
            else:
                ks.record_outcome(spec.family, si, cand, supports=None,
                                  kind="unverified", source="self",
                                  context=spec.context, tick=tick,
                                  detail="no independent verification")
            for key, value in (act["observation"] or {}).items():
                if key in ("ok", "action", "capability"):
                    continue
                ks.record_observation(spec.family, act["action"], act["target"],
                                      key, value, context=spec.context, tick=tick)
        if result.approval_requested:
            ks.record_requirement(spec.family, context=spec.context, tick=tick)

    # -- lifecycle -------------------------------------------------------

    def close(self) -> None:
        try:
            self.engine.shutdown(timeout=5.0)
        except Exception:
            pass
        for obj in (self.knowledge, self.memory, self.storage):
            try:
                if obj is not None:
                    obj.close()
            except Exception:
                pass

    def catch_up_learning(self) -> int:
        """Re-derive knowledge for terminal tasks that have no knowledge record."""
        n = 0
        if self.memory is not None:
            n += self.engine.learn_from_terminal_tasks(limit=500)
        return n

    def recover_knowledge(self) -> int:
        """Replay write-ahead ledger entries whose learning pass never finished."""
        if self.knowledge is None:
            return 0
        recovered = 0
        for intent in self.knowledge.pending_intents():
            task = self.storage.load_task(intent["task_id"])
            if task is None:
                continue
            if task.status not in (TaskStatus.COMPLETED, TaskStatus.FAILED,
                                   TaskStatus.AWAITING_APPROVAL):
                continue
            spec = BenchTask(
                goal=task.description, family=intent["family"],
                stages=[Stage(s["name"],
                              [Candidate(c["action"], c["target"], c.get("arg", ""))
                               for c in s["candidates"]])
                        for s in intent["stages"]],
                context=intent["context"])
            self._learn(spec, self._classify(task))
            self.knowledge.mark_done(intent["task_id"])
            recovered += 1
        return recovered
