"""Round 3 arms: instrumented agent, corrected memory admission (research only).

Nothing in `arion/` is modified. The corrected candidate is a *planner-side*
policy over the SAME production memory records the `arion_*` arms read:

  1. every episode the production retrieval hands to the planner is re-judged
     from the durable task record + audit events with the Round 2.2 contract
     (`research/contracts/outcome_contract.py`, v2.2.0);
  2. only contract-admitted evidence may order the candidate list;
  3. a step is NEVER skipped and a plan is never rewritten - the candidate is
     only re-ordered, so memory cannot manufacture a completion;
  4. evidence recorded in another context is demoted (positive) or ignored
     (negative); the latest observation in the same context wins (K4).

`FactsDB` is research instrumentation in a separate table of the same SQLite
file. It stores what the production episode does not: the task context label
and the per-attempt world flags (needed to tell an interrupted call that had
its effect from one that did not).
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Any

from arion.capabilities.registry import CapabilityRegistry
from arion.cognition.deriver import DeterministicBeliefDeriver
from arion.cognition.state import CognitiveState
from arion.cognition.store import SQLiteCognitiveStore
from arion.cognition.strategy import StrategySelector
from arion.cognition.world_state import WorldStateMonitor
from arion.intelligence.router import DeterministicRouter
from arion.memory.reflector import DeterministicReflector
from arion.memory.store import SQLiteMemoryStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, VerificationPolicy
from arion.state.store import SQLiteStorage

from research.contracts import outcome_contract as oc

from .agents import Agent, AgentConfig, AttemptResult, BenchPlanner, _disabled_actions
from .knowledge import KnowledgeStore
from .world import BenchTask, World

# Score of a candidate under the corrected admission policy. Fixed before the
# held-out corpus was run; never tuned per scenario.
SCORE_EXACT_POSITIVE = 3
SCORE_UNTESTED = 0
SCORE_MISMATCHED_POSITIVE = -1
SCORE_EXACT_NEGATIVE = -3

GOAL_JACCARD = 0.6


# ---------------------------------------------------------------------------
# research instrumentation
# ---------------------------------------------------------------------------


class FactsDB:
    """Per-attempt facts the production episode does not carry."""

    def __init__(self, path: str):
        self.path = path
        self._conn = sqlite3.connect(path, timeout=30.0)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS research_round3_task_facts ("
            " task_id TEXT PRIMARY KEY, run_id TEXT, attempt INTEGER,"
            " family TEXT, goal TEXT, context_json TEXT, tick INTEGER,"
            " flags_before TEXT, flags_after TEXT, act_steps TEXT,"
            " check_verdicts TEXT, kinds TEXT, system_status TEXT, verdict TEXT,"
            " oracle INTEGER, episode_ids TEXT, seed INTEGER)")
        self._conn.commit()

    def put(self, row: dict[str, Any]) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO research_round3_task_facts VALUES"
            " (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (row["task_id"], row["run_id"], row["attempt"], row["family"],
             row["goal"], json.dumps(row["context"], sort_keys=True), row["tick"],
             json.dumps(row["flags_before"], sort_keys=True),
             json.dumps(row["flags_after"], sort_keys=True),
             json.dumps(row["act_steps"]), json.dumps(row["check_verdicts"]),
             json.dumps(row["kinds"]), row["system_status"], row["verdict"],
             int(row["oracle"]), json.dumps(row["episode_ids"]), row["seed"]))
        self._conn.commit()

    @staticmethod
    def _decode(row: tuple) -> dict[str, Any]:
        keys = ("task_id", "run_id", "attempt", "family", "goal", "context_json",
                "tick", "flags_before", "flags_after", "act_steps",
                "check_verdicts", "kinds", "system_status", "verdict", "oracle",
                "episode_ids", "seed")
        d = dict(zip(keys, row))
        for k in ("context_json", "flags_before", "flags_after", "act_steps",
                  "check_verdicts", "kinds", "episode_ids"):
            d[k] = json.loads(d[k])
        d["context"] = d.pop("context_json")
        return d

    def get(self, task_id: str | None) -> dict[str, Any] | None:
        if not task_id:
            return None
        row = self._conn.execute(
            "SELECT * FROM research_round3_task_facts WHERE task_id=?",
            (task_id,)).fetchone()
        return self._decode(row) if row else None

    def run_rows(self, run_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM research_round3_task_facts WHERE run_id=? ORDER BY attempt",
            (run_id,)).fetchall()
        return [self._decode(r) for r in rows]

    def all_rows(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM research_round3_task_facts ORDER BY rowid").fetchall()
        return [self._decode(r) for r in rows]

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass


def _tokens(text: str) -> set[str]:
    out, cur = set(), ""
    for ch in text.lower():
        if ch.isalnum():
            cur += ch
        else:
            if cur:
                out.add(cur)
            cur = ""
    if cur:
        out.add(cur)
    return out


def _ckey(key: tuple) -> str:
    return "|".join(str(k) for k in key)


def goal_related(a: str, b: str) -> bool:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) >= GOAL_JACCARD


def interrupted_candidates(facts: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Act steps that FAILED although their stage flag changed in that attempt."""
    out = []
    for step in facts["act_steps"]:
        stage = step.get("stage")
        if step.get("status") != "failed" or not stage:
            continue
        if facts["flags_after"].get(stage) and not facts["flags_before"].get(stage):
            out.append((step["action"], step["target"], step.get("arg") or ""))
    return out


# ---------------------------------------------------------------------------
# planners
# ---------------------------------------------------------------------------


class Round3Planner(BenchPlanner):
    """BenchPlanner + a retrieval/decision trace. Used by every arm."""

    def __init__(self, cfg: AgentConfig, knowledge: KnowledgeStore | None,
                 facts: FactsDB | None = None, storage: Any | None = None,
                 strict: bool = False):
        super().__init__(cfg, knowledge)
        self.facts = facts
        self.storage = storage
        self.strict = strict
        self.registry: CapabilityRegistry | None = None
        self.trace: list[dict[str, Any]] = []

    def begin_task(self, task: BenchTask) -> None:
        super().begin_task(task)
        self.trace = []

    def plan(self, goal_description: str, task_id: str, registry: CapabilityRegistry,
             context: Any | None = None) -> list[PlanStep]:
        steps = super().plan(goal_description, task_id, registry, context)
        self._record(task_id, context, admission=None)
        return steps

    def _record(self, task_id: str, context: Any | None,
                admission: dict[str, Any] | None) -> None:
        episodes = list(getattr(context, "episodes", []) or [])
        guidance = list(getattr(context, "guidance", []) or [])
        decisions = []
        if self.last_transformation is not None:
            decisions = [dict(d) for d in self.last_transformation.decisions]
        self.trace.append({
            "attempt": self._attempt,
            "task_id": task_id,
            "retrieved": [e.episode_id for e in episodes],
            "retrieved_outcomes": [e.outcome for e in episodes],
            "guidance": [{
                "guidance_id": g.guidance_id, "category": g.category,
                "capability": g.capability, "action": g.action,
                "resource": g.resource, "episode_id": g.episode_id,
            } for g in guidance],
            "decisions": decisions,
            "admission": admission,
        })


class CorrectedAdmissionPlanner(Round3Planner):
    """Production memory, re-judged by the Round 2.2 contract before use."""

    def plan(self, goal_description: str, task_id: str, registry: CapabilityRegistry,
             context: Any | None = None) -> list[PlanStep]:
        spec = self._task
        if spec is None:
            raise ValueError("planner has no current task (harness bug)")
        self.registry = registry
        admission = self._admit(context, spec)
        disabled = _disabled_actions(context)
        steps: list[PlanStep] = []
        ranking: list[dict[str, Any]] = []
        for si, stage in enumerate(spec.stages):
            cands = list(stage.candidates)
            if self.cfg.in_task_memory:
                failed = self._failed.get(si, set())
                cands = [c for c in cands if c.key() not in failed]
            cands = [c for c in cands if c.action not in disabled]
            if not cands:
                cands = list(stage.candidates)
            ranked = sorted(cands, key=lambda c: -admission["scores"].get(_ckey(c.key()), 0))
            chosen = ranked[0]
            for c in ranked:
                ranking.append({"stage": si, "candidate": list(c.key()),
                                "score": admission["scores"].get(_ckey(c.key()), 0),
                                "class": admission["classes"].get(_ckey(c.key()), "untested")})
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
        admission["ranking"] = ranking
        self._record(task_id, context, admission=admission)
        return steps

    # -- admission -------------------------------------------------------

    def _side_effects(self, capability: str, action: str) -> str:
        if self.registry is None:
            return "read_only"
        try:
            spec = self.registry.action_spec(capability, action)
        except Exception:
            return "read_only"
        return getattr(spec, "side_effects", "read_only") or "read_only"

    def _admit(self, context: Any | None, spec: BenchTask) -> dict[str, Any]:
        out: dict[str, Any] = {
            "scores": {}, "classes": {}, "rejected": {}, "admitted": [],
            "evidence": [], "contract_version": oc.CONTRACT_VERSION,
        }
        episodes = list(getattr(context, "episodes", []) or [])
        if self.facts is None or self.storage is None:
            return out
        # key -> list of (tick, attempt, cls, ctx_match, episode_id, step_outcome)
        observed: dict[tuple, list[tuple]] = {}
        for ep in episodes:
            facts = self.facts.get(ep.task_id) if ep.task_id else None
            reason: str | None = None
            task = None
            if facts is None:
                reason = "no_provenance"
            elif not goal_related(ep.goal, spec.goal):
                reason = "goal_unrelated"
            else:
                try:
                    task = self.storage.load_task(ep.task_id)
                except Exception:
                    task = None
                if task is None:
                    reason = "no_task_record"
            if reason is not None:
                out["rejected"][ep.episode_id] = reason
                continue
            ctx_match = facts["context"] == spec.context
            prior_doubt = {
                cand for row in self.facts.run_rows(facts["run_id"])
                if row["task_id"] != ep.task_id
                for cand in interrupted_candidates(row)
            }
            acts = [s for s in task.steps if s.action != "check"]
            used = False
            for k, s in enumerate(acts):
                verdict = (facts["check_verdicts"][k]
                           if k < len(facts["check_verdicts"]) else None)
                kinds = list(facts["kinds"].get(str(s.index), []))
                key = (s.action, str(s.params.get("target")),
                       str(s.params.get("arg") or ""))
                stage = (facts["act_steps"][k].get("stage")
                         if k < len(facts["act_steps"]) else None)
                if (s.status.value == "failed" and stage
                        and facts["flags_after"].get(stage)
                        and not facts["flags_before"].get(stage)):
                    kinds.append("mutation.attempted")
                step = {
                    "i": s.index, "status": s.status.value,
                    "policy": getattr(s.verification, "policy", None),
                    "cap": s.capability,
                    "result": s.result if isinstance(s.result, dict) else {},
                }
                if self.strict:
                    # The step exists to cause the stage effect; judge it as one.
                    step["postcondition"] = "effect"
                else:
                    # Judge the record as the registry declares the action.
                    step["side_effects"] = self._side_effects(s.capability, s.action)
                evidence = {"per_step": {f"step_{s.index}": kinds}}
                so = oc.step_outcome(step, evidence)
                ach = oc.task_achievement(
                    [step], evidence, independent_evidence=(verdict == "pass"))
                cls: str | None = None
                if ach == oc.ACHIEVED and (self.strict or verdict == "pass"):
                    cls = "positive"
                    if prior_doubt and prior_doubt != {key}:
                        cls = None
                        out["rejected"].setdefault(
                            ep.episode_id, "attribution_ambiguous")
                elif so == oc.DENIED:
                    cls = "negative"
                elif so == oc.FAILED and ach in (oc.NOT_ACHIEVED, oc.PARTIAL):
                    cls = "negative"
                observed.setdefault(key, []).append(
                    (facts["tick"], facts["attempt"], cls, ctx_match,
                     ep.episode_id, so, ach, verdict))
                used = True
            if used:
                out["admitted"].append(ep.episode_id)
        for key, rows in observed.items():
            rows.sort(key=lambda r: (r[0], r[1]))
            exact = [r for r in rows if r[3]]
            latest_exact = exact[-1] if exact else None
            mismatched_pos = [r for r in rows if not r[3] and r[2] == "positive"]
            if latest_exact is not None and latest_exact[2] == "positive":
                score, klass = SCORE_EXACT_POSITIVE, "exact_positive"
            elif latest_exact is not None and latest_exact[2] == "negative":
                score, klass = SCORE_EXACT_NEGATIVE, "exact_negative"
            elif mismatched_pos:
                score, klass = SCORE_MISMATCHED_POSITIVE, "mismatched_positive"
            else:
                score, klass = SCORE_UNTESTED, "untested"
            out["scores"][_ckey(key)] = score
            out["classes"][_ckey(key)] = klass
            out["evidence"].append({
                "candidate": list(key), "class": klass, "score": score,
                "episode_ids": sorted({r[4] for r in rows}),
                "step_outcomes": sorted({str(r[5]) for r in rows}),
                "achievements": sorted({str(r[6]) for r in rows}),
                "check_verdicts": sorted({str(r[7]) for r in rows}),
            })
        return out


# ---------------------------------------------------------------------------
# agent
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Arm:
    name: str
    cfg: AgentConfig
    corrected: bool = False
    strict: bool = False
    label: str = ""


ARMS: dict[str, Arm] = {
    "no_memory": Arm("no_memory", AgentConfig("no_memory"),
                     label="no memory"),
    "arion_memory": Arm("arion_memory",
                        AgentConfig("arion_memory", memory=True, guidance=True,
                                    in_task_memory=False),
                        label="current Arion memory (production-like)"),
    "arion_harness": Arm("arion_harness",
                         AgentConfig("arion_harness", memory=True, guidance=True,
                                     in_task_memory=True),
                         label="current Arion memory + harness in-task exclusion"),
    "validated_knowledge": Arm("validated_knowledge",
                               AgentConfig("validated_knowledge", memory=True,
                                           guidance=False, knowledge=True,
                                           in_task_memory=True),
                               label="validated-knowledge prototype"),
    "corrected": Arm("corrected",
                     AgentConfig("corrected", memory=True, guidance=False,
                                 in_task_memory=True),
                     corrected=True,
                     label="corrected memory admission (+ in-task exclusion)"),
    "corrected_strict": Arm("corrected_strict",
                            AgentConfig("corrected_strict", memory=True,
                                        guidance=False, in_task_memory=True),
                            corrected=True, strict=True,
                            label="corrected admission, contract-only (no independent probe)"),
    "corrected_faithful": Arm("corrected_faithful",
                              AgentConfig("corrected_faithful", memory=True,
                                          guidance=False, in_task_memory=False),
                              corrected=True,
                              label="corrected memory admission (production-like)"),
}


class Round3Agent(Agent):
    """Agent with per-attempt facts, retrieval trace and optional corrected planner."""

    def __init__(self, arm: Arm, world: World, db_path: str, policy: ResourcePolicy,
                 actions: list[str], mutating: tuple[str, ...] = (),
                 facts: FactsDB | None = None, seed: int = 0):
        cfg = arm.cfg
        self.cfg = cfg
        self.arm = arm
        self.facts = facts
        self.seed = seed
        self.world = world
        self.db_path = db_path
        self.storage = SQLiteStorage(db_path)
        self.registry = CapabilityRegistry()
        from .world import BenchCapability
        self.registry.register(BenchCapability(world, actions, mutating=mutating))
        self.events = EventLogger(sinks=[self.storage])
        self.knowledge = KnowledgeStore(db_path) if cfg.knowledge else None
        planner_cls = CorrectedAdmissionPlanner if arm.corrected else Round3Planner
        self.planner = planner_cls(cfg, self.knowledge, facts=facts,
                                   storage=self.storage, strict=arm.strict)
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

    def _episode_ids(self, task_id: str) -> list[str]:
        if self.facts is None or self.memory is None:
            return []
        rows = self.facts._conn.execute(
            "SELECT episode_id FROM episodic_memories WHERE task_id=?",
            (task_id,)).fetchall()
        return [r[0] for r in rows]

    def run_task(self, spec: BenchTask, budget: int) -> dict[str, Any]:
        import uuid
        self.planner.begin_task(spec)
        self.world.advance()
        if spec.prepare is not None:
            spec.prepare(self.world)
        for stage in spec.stages:
            self.world.state.pop(stage.name, None)
        self._observe_world()
        run_id = uuid.uuid4().hex[:16]
        attempts: list[AttemptResult] = []
        task_ids: list[str] = []
        facts_rows: list[dict[str, Any]] = []
        for i in range(budget):
            self.planner.set_attempt(i)
            flags_before = {s.name: bool(self.world.state.get(s.name))
                            for s in spec.stages}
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
            flags_after = {s.name: bool(self.world.state.get(s.name))
                           for s in spec.stages}
            acts = [s for s in result.steps if s["kind"] == "act"]
            checks = [s for s in result.steps if s["kind"] == "check"]
            step_index = {f"step_{s.index}": s.index for s in task.steps}
            kinds: dict[str, list[str]] = {}
            loose_denials = 0
            for e in self.storage.list_events(task.id):
                idx = step_index.get(e.step_id) if e.step_id else None
                if idx is None:
                    if e.kind in ("permission.denied", "approval.denied"):
                        loose_denials += 1
                    continue
                kinds.setdefault(str(idx), []).append(e.kind)
            failed_acts = [s for s in acts if s["status"] == "failed"]
            if loose_denials and len(failed_acts) == 1:
                kinds.setdefault(str(failed_acts[0]["index"]), []).extend(
                    ["permission.denied"] * loose_denials)
            row = {
                "task_id": task.id, "run_id": run_id, "attempt": i,
                "family": spec.family, "goal": spec.goal,
                "context": dict(spec.context), "tick": self.world.tick,
                "flags_before": flags_before, "flags_after": flags_after,
                "act_steps": [{"index": s["index"], "action": s["action"],
                               "target": s["target"], "arg": s["arg"] or "",
                               "status": s["status"], "error": s["error"],
                               "stage": (checks[k]["stage"] if k < len(checks) else None),
                               "guidance": s["guidance"]}
                              for k, s in enumerate(acts)],
                "check_verdicts": [c["verdict"] for c in checks],
                "kinds": kinds, "system_status": result.system_status,
                "verdict": result.verdict,
                "oracle": bool(spec.postcondition(self.world)),
                "episode_ids": self._episode_ids(task.id),
                "seed": self.seed,
            }
            if self.facts is not None:
                self.facts.put(row)
            facts_rows.append(row)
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
            "facts": facts_rows,
            "trace": list(self.planner.trace),
        }
