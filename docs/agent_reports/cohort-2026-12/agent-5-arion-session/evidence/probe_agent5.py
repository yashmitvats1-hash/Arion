"""Disposable, report-only Agent 5 probes for Issue #92.

Run from the repository root with:
  PYTHONPATH=. .venv/bin/python docs/agent_reports/cohort-2026-12/agent-5-arion-session/evidence/probe_agent5.py

Uses only synthetic fixture data and temporary SQLite databases. This file is
not part of the test suite and changes no product/test/schema files.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from arion.bootstrap import build_engine
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityRegistry
from arion.intelligence.model_planner import RealModelPlanner
from arion.intelligence.plan_schema import PLAN_SCHEMA_VERSION, PlanSchema
from arion.memory.consolidation import MemoryConsolidator
from arion.memory.models import Episode, Reflection
from arion.memory.model_reflector import ModelReflector
from arion.memory.store import ConsolidationRecord, SQLiteMemoryStore
from arion.cognition.models import Belief
from arion.cognition.store import SQLiteCognitiveStore
from arion.observability.events import EventLogger
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, Task, TaskStatus, VerificationPolicy, utcnow
from arion.state.store import SQLiteStorage


class RecordingRouter:
    def __init__(self):
        self.seen = []

    def generate(self, prompt, **kwargs):
        return "unused"

    def plan_structured(self, goal, capabilities, context):
        self.seen.append(context)
        return PlanSchema.from_dict({
            "version": PLAN_SCHEMA_VERSION,
            "intent": "inspect",
            "steps": [{
                "intent": "list root", "capability": "filesystem.read", "action": "list",
                "params": {"path": "."}, "verification": {"policy": "non_empty"},
            }],
        })


def _episode(episode_id, task_id, goal_id, goal, tags, *, reflection_id=None,
             created_at="2026-12-01T00:00:00+00:00", outcome="completed", importance=0.5):
    return Episode(
        episode_id=episode_id, task_id=task_id, goal_id=goal_id, goal=goal,
        plan_summary=[], actions=[], outcome=outcome, verification={}, failures=[],
        authorization={}, recovery={}, tags=tags, importance=importance,
        reflection_id=reflection_id, created_at=created_at, updated_at=created_at,
    )


def _reflection(reflection_id, episode_id, lesson, *, created_at="2026-12-01T00:00:00+00:00"):
    return Reflection(
        reflection_id=reflection_id, episode_id=episode_id,
        what_happened="synthetic event", what_worked="fixture", what_failed="none",
        why="fixture", lesson=lesson, recommendation=f"recommend {lesson}",
        confidence="high", importance=0.8, created_at=created_at,
    )


def probe_unrelated_reflection_reaches_planner(tmp: Path) -> dict:
    db = tmp / "context.db"
    sandbox = tmp / "sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("synthetic fixture\n", encoding="utf-8")
    storage = SQLiteStorage(db)
    memory = SQLiteMemoryStore(db)
    registry = CapabilityRegistry()
    registry.register(FilesystemReadCapability(sandbox))
    events = EventLogger(sinks=[storage])
    router = RecordingRouter()
    planner = RealModelPlanner(router, events=events)
    engine = ArionEngine(
        storage=storage, registry=registry, planner=planner, router=router, events=events,
        policy=ResourcePolicy(boundaries={"filesystem:path": RelativePathBoundary()}),
        memory=memory,
    )
    memory.record_episode(_episode(
        "ep-related", "task-related", "goal-related", "Inspect this repository",
        ["filesystem.read"], reflection_id="ref-related"))
    memory.record_episode(_episode(
        "ep-unrelated", "task-unrelated", "goal-other", "Order a pizza with pineapple",
        ["delivery"], reflection_id="ref-unrelated",
        created_at="2026-12-02T00:00:00+00:00"))
    memory.record_reflection(_reflection("ref-related", "ep-related", "related inspect lesson"))
    memory.record_reflection(_reflection(
        "ref-unrelated", "ep-unrelated", "UNRELATED_NEGATIVE_CONTROL_LESSON",
        created_at="2026-12-02T00:00:00+00:00"))

    task = Task(id="task-next", goal_id="goal-next", description="Inspect this repository")
    context = engine._build_planning_context(task)
    steps = planner.plan(task.description, task.id, registry, context=context)
    digest = router.seen[0]["memory"]
    result = {
        "selected_episode_ids": [e["episode_id"] for e in digest["episodes"]],
        "selected_reflection_ids": [r["reflection_id"] for r in digest["reflections"]],
        "unrelated_episode_excluded": not any(e["episode_id"] == "ep-unrelated" for e in digest["episodes"]),
        "unrelated_reflection_in_digest": any(r["lesson"] == "UNRELATED_NEGATIVE_CONTROL_LESSON" for r in digest["reflections"]),
        "unrelated_reflection_in_provenance": "ref-unrelated" in digest["provenance"]["reflection_ids"],
        "guidance_episode_ids": [g["episode_id"] for g in digest["guidance"]],
        "planner_step_count": len(steps),
    }
    assert result["selected_episode_ids"] == ["ep-related"]
    assert "ref-related" in result["selected_reflection_ids"]
    assert result["unrelated_episode_excluded"]
    assert result["unrelated_reflection_in_digest"]
    assert result["unrelated_reflection_in_provenance"]
    assert result["guidance_episode_ids"] == ["ep-related"]
    assert result["planner_step_count"] == 1
    engine.shutdown()
    return result


def probe_mismatched_reflection_episode_id(tmp: Path) -> dict:
    db = tmp / "reflection-link.db"
    memory = SQLiteMemoryStore(db)
    episode = _episode("ep-actual", "task-actual", "goal-actual", "expected task", ["filesystem.read"])
    memory.record_episode(episode)

    class WrongEpisodeRouter:
        def generate(self, prompt, **kwargs):
            return json.dumps({
                "episode_id": "ep-foreign",
                "reflection_id": "ref-mismatched",
                "what_happened": "synthetic", "what_worked": "synthetic",
                "what_failed": "none", "why": "synthetic",
                "lesson": "lesson bound to the wrong episode",
                "recommendation": "recommendation", "confidence": "high", "importance": 0.8,
            })

    reflection = ModelReflector(WrongEpisodeRouter()).reflect(episode)
    memory.record_reflection(reflection)
    memory.link_reflection(episode.episode_id, reflection.reflection_id)
    stored_reflection = memory.get_reflection(reflection.reflection_id)
    stored_episode = memory.get_episode(episode.episode_id)
    result = {
        "input_episode_id": episode.episode_id,
        "stored_reflection_episode_id": stored_reflection.episode_id,
        "episode_reflection_link": stored_episode.reflection_id,
        "association_mismatch": stored_reflection.episode_id != stored_episode.episode_id,
    }
    assert result["stored_reflection_episode_id"] == "ep-foreign"
    assert result["episode_reflection_link"] == "ref-mismatched"
    assert result["association_mismatch"]
    memory.close()
    return result


def probe_fabricated_belief_provenance(tmp: Path) -> dict:
    db = tmp / "belief.db"
    store = SQLiteCognitiveStore(db)
    memory = SQLiteMemoryStore(db)
    belief = Belief(
        belief_id="belief-probe", category="procedural", statement="synthetic lesson",
        confidence=0.7, importance=0.5,
        provenance={"episode_ids": ["ep-does-not-exist"],
                    "reflection_ids": ["ref-does-not-exist"],
                    "guidance_ids": ["guide-does-not-exist"]},
    )
    claim = store.persist_belief(belief)
    stored = store.get_belief(belief.belief_id)
    resolves = {
        "episode_ids": all(memory.get_episode(value) is not None for value in stored.provenance.get("episode_ids", [])),
        "reflection_ids": all(memory.get_reflection(value) is not None for value in stored.provenance.get("reflection_ids", [])),
        "guidance_ids": False,  # Guidance is ephemeral; there is no durable guidance table.
    }
    result = {
        "created": claim.created,
        "stored_provenance": stored.provenance,
        "source_rows_resolve": all(resolves.values()),
        "source_resolution": resolves,
    }
    assert claim.created and stored is not None
    assert stored.provenance == belief.provenance
    assert not result["source_rows_resolve"]
    store.close()
    memory.close()
    return result


def probe_pruning_retains_consolidation_provenance(tmp: Path) -> dict:
    store = SQLiteMemoryStore(tmp / "prune.db")
    old_time = "2020-01-01T00:00:00+00:00"
    episodes = [
        _episode("ep-prune-a", "task-a", "goal-a", "synthetic alpha", ["fixture"], created_at=old_time),
        _episode("ep-prune-b", "task-b", "goal-b", "synthetic beta", ["fixture"], created_at=old_time),
    ]
    for ep in episodes:
        store.record_episode(ep)
    record = ConsolidationRecord(
        "consol-probe", [ep.episode_id for ep in episodes], "completed",
        "permanent synthetic merged lesson", 2, 0.7, old_time)
    store.record_consolidation(record)
    removed = store.prune(older_than="2021-01-01T00:00:00+00:00")
    retained = store.list_consolidations(limit=10)[0]
    result = {
        "episodes_pruned": removed,
        "remaining_episode_ids": [store.get_episode(ep.episode_id) for ep in episodes],
        "consolidation_source_episode_ids": retained.source_episode_ids,
        "consolidation_survives": retained.consolidation_id == "consol-probe",
    }
    assert removed == 2
    assert result["remaining_episode_ids"] == [None, None]
    assert result["consolidation_survives"]
    assert retained.source_episode_ids == ["ep-prune-a", "ep-prune-b"]
    store.close()
    return result


def probe_reflection_write_failure_blocks_catchup(tmp: Path) -> dict:
    db = tmp / "reflection-write-failure.db"
    sandbox = tmp / "write-failure-sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("synthetic\\n", encoding="utf-8")
    engine = build_engine(db_path=db, sandbox_root=sandbox, scheduler_reclaim_on_start=False)
    task = Task(
        id="task-ref-write-failure", goal_id="goal-ref-write-failure",
        description="Inspect README.md", status=TaskStatus.COMPLETED,
        completed_at=utcnow())
    engine.storage.save_task(task)
    real_memory = engine.memory

    class FailReflectionWriteOnce:
        def __init__(self, wrapped):
            self.wrapped = wrapped
            self.fail = True
        def __getattr__(self, name):
            return getattr(self.wrapped, name)
        def record_reflection(self, reflection):
            if self.fail:
                self.fail = False
                raise OSError("synthetic disposable reflection-store failure")
            return self.wrapped.record_reflection(reflection)

    engine.memory = FailReflectionWriteOnce(real_memory)
    engine._record_memory(task)
    episode = real_memory.get_episode_by_task(task.id)
    linked_reflection = real_memory.get_reflection(episode.reflection_id) if episode and episode.reflection_id else None
    catchup = engine.learn_from_terminal_tasks(limit=10)
    result = {
        "episode_created": episode is not None,
        "episode_reflection_id": episode.reflection_id if episode else None,
        "linked_reflection_row_exists": linked_reflection is not None,
        "explicit_catchup_returned": catchup,
        "reflection_count": real_memory.count_reflections(),
    }
    assert episode is not None and episode.reflection_id
    assert linked_reflection is None
    assert catchup == 0
    assert real_memory.count_reflections() == 0
    engine.shutdown()
    return result


def probe_catchup_is_explicit_not_startup(tmp: Path) -> dict:
    db = tmp / "startup-catchup.db"
    sandbox = tmp / "startup-sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("synthetic\\n", encoding="utf-8")
    seed = SQLiteStorage(db)
    task = Task(
        id="task-startup-catchup", goal_id="goal-startup-catchup",
        description="Inspect README.md", status=TaskStatus.COMPLETED,
        completed_at=utcnow())
    seed.save_task(task)
    seed.close()
    engine = build_engine(db_path=db, sandbox_root=sandbox, scheduler_reclaim_on_start=False)
    before = engine.memory.get_episode_by_task(task.id)
    after_explicit_call = engine.learn_from_terminal_tasks(limit=10)
    after = engine.memory.get_episode_by_task(task.id)
    result = {
        "episode_exists_immediately_after_engine_start": before is not None,
        "explicit_catchup_returned": after_explicit_call,
        "episode_exists_after_explicit_catchup": after is not None,
        "reflection_link_after_catchup": after.reflection_id if after else None,
    }
    assert before is None
    assert after_explicit_call == 1
    assert after is not None and after.reflection_id
    engine.shutdown()
    return result


def probe_reflected_stage_catchup(tmp: Path) -> dict:
    db = tmp / "catchup.db"
    sandbox = tmp / "catchup-sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("synthetic\n", encoding="utf-8")
    engine = build_engine(db_path=db, sandbox_root=sandbox, scheduler_reclaim_on_start=False)
    task = Task(
        id="task-catchup", goal_id="goal-catchup", description="Inspect README.md",
        status=TaskStatus.COMPLETED, completed_at=utcnow())
    engine.storage.save_task(task)
    episode = _episode(
        "ep-catchup", task.id, task.goal_id, task.description, ["filesystem.read"],
        reflection_id="ref-catchup", created_at="2026-12-01T00:00:00+00:00")
    episode.lifecycle = "reflected"
    engine.memory.record_episode(episode)
    engine.memory.record_reflection(_reflection("ref-catchup", episode.episode_id, "synthetic lesson"))
    before = engine.memory.get_episode(episode.episode_id).lifecycle
    caught_up = engine.learn_from_terminal_tasks(limit=10)
    after = engine.memory.get_episode(episode.episode_id).lifecycle
    consolidations = engine.memory.list_consolidations(limit=10)
    beliefs = engine.cognition.cognition.list_beliefs(limit=100)
    result = {
        "episode_lifecycle_before": before,
        "catchup_returned": caught_up,
        "episode_lifecycle_after": after,
        "consolidations": len(consolidations),
        "beliefs": len(beliefs),
    }
    assert before == "reflected"
    assert caught_up == 0
    assert after == "reflected"
    assert len(consolidations) == 0
    assert len(beliefs) == 0
    engine.shutdown()
    return result


def probe_unrelated_memory_learning_control(tmp: Path) -> dict:
    db = tmp / "learning-control.db"
    sandbox = tmp / "learning-sandbox"
    sandbox.mkdir()
    (sandbox / "README.md").write_bytes(b"\x00\x01\x02\xffbinary fixture")
    (sandbox / "notes.txt").write_text("plain notes\n", encoding="utf-8")
    docs = sandbox / "docs"
    docs.mkdir()
    (docs / "design.md").write_text("synthetic design\n", encoding="utf-8")
    engine = build_engine(db_path=db, sandbox_root=sandbox, scheduler_reclaim_on_start=False)

    first = engine.execute_goal("inspect this repository")
    assert first.status == TaskStatus.FAILED
    goal = engine.submit_goal("list docs")
    task = engine.create_task(goal)
    task.steps = [PlanStep(
        index=0, intent="list docs", capability="filesystem.read", action="list",
        scope="filesystem:read", params={"path": "docs"},
        verification=VerificationPolicy("non_empty"))]
    engine.storage.save_task(task)
    assert engine.run_task(task.id).status == TaskStatus.COMPLETED

    unrelated = _episode(
        "ep-unrelated-control", "task-unrelated-control", "goal-unrelated-control",
        "order a pizza with pineapple", ["delivery"], reflection_id="ref-unrelated-control",
        created_at="2026-12-08T00:00:00+00:00")
    engine.memory.record_episode(unrelated)
    engine.memory.record_reflection(_reflection(
        "ref-unrelated-control", unrelated.episode_id, "unrelated delivery lesson",
        created_at="2026-12-08T00:00:00+00:00"))

    control_context = engine._build_planning_context(Task(
        id="task-control", goal_id="goal-control", description="inspect this repository"))
    planned = engine.planner.plan(
        "inspect this repository", "task-control", engine.registry, context=control_context)
    final = engine.execute_goal("inspect this repository")
    result = {
        "unrelated_episode_selected": any(e.episode_id == unrelated.episode_id for e in control_context.episodes),
        "unrelated_reflection_available_in_context": any(r.reflection_id == "ref-unrelated-control" for r in control_context.reflections),
        "unrelated_reflection_used_for_guidance": any(g.reflection_id == "ref-unrelated-control" for g in control_context.guidance),
        "planned_actions_after_learning": [s.action for s in planned],
        "final_goal_task_status": final.status.value,
        "executed_actions": [s.action for s in final.steps],
    }
    assert not result["unrelated_episode_selected"]
    assert result["unrelated_reflection_available_in_context"]  # known context-selection behavior
    assert not result["unrelated_reflection_used_for_guidance"]
    assert "read" not in result["executed_actions"]
    assert result["final_goal_task_status"] == TaskStatus.COMPLETED.value
    engine.shutdown()
    return result


def main():
    with tempfile.TemporaryDirectory(prefix="arion-agent5-probes-") as tmp:
        root = Path(tmp)
        for name in ("p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8"):
            (root / name).mkdir()
        results = {
            "unrelated_reflection_to_planner": probe_unrelated_reflection_reaches_planner(root / "p1"),
            "mismatched_reflection_episode": probe_mismatched_reflection_episode_id(root / "p2"),
            "fabricated_belief_provenance": probe_fabricated_belief_provenance(root / "p3"),
            "prune_preserves_consolidation_ids": probe_pruning_retains_consolidation_provenance(root / "p4"),
            "reflection_write_failure_blocks_catchup": probe_reflection_write_failure_blocks_catchup(root / "p7"),
            "catchup_is_explicit_not_startup": probe_catchup_is_explicit_not_startup(root / "p8"),
            "reflected_stage_catchup": probe_reflected_stage_catchup(root / "p5"),
            "unrelated_memory_learning_control": probe_unrelated_memory_learning_control(root / "p6"),
        }
        print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
