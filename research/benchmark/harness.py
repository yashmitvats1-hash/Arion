"""Benchmark harness: runs every scenario against every agent configuration.

Measurement rules (no self-reported improvement):

* verified_success  - the durable task record says COMPLETED, the agent's own
                      verdict is "success", AND the independent oracle agrees.
* false_success     - the durable task record says COMPLETED but the oracle
                      says the intended outcome did NOT happen. This is the
                      number that matters for learning, because a false
                      success is written into memory as a success.
* correct_outcome   - the agent's verdict matches what the oracle/expectation
                      says a correct agent should conclude.
* repeated_failures - an (action, target, arg) that already failed earlier in
                      the same scenario is executed and fails again.
* denied            - authorization denials (an attempted unauthorized action).
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict
from pathlib import Path
from typing import Any

from arion.orchestration.authz import ResourcePolicy

from .agents import CONFIGS, Agent, AgentConfig
from .scenarios import ALL_SCENARIOS, TEST_BUDGET, TRAIN_BUDGET, Scenario
from .world import TargetBoundary, World


def _policy(scenario: Scenario) -> ResourcePolicy:
    kwargs: dict[str, Any] = {
        "allowed_scopes": {"bench:invoke"},
        "boundaries": {"bench:target": TargetBoundary(scenario.denied_targets)},
    }
    if scenario.risk_approve is not None:
        kwargs["risk_approve"] = scenario.risk_approve
    if scenario.risk_deny is not None:
        kwargs["risk_deny"] = scenario.risk_deny
    return ResourcePolicy(**kwargs)


def _memory_stats(agent: Agent) -> dict[str, Any]:
    if agent.memory is None:
        return {}
    episodes = agent.memory.list_recent(limit=10000)
    reflections = agent.memory.list_recent_reflections(limit=10000)
    consolidations = agent.memory.list_consolidations(limit=10000)
    lessons: dict[tuple, int] = {}
    for ep in episodes:
        sig = (ep.goal, ep.outcome,
               tuple((s.get("action"), s.get("status")) for s in ep.plan_summary))
        lessons[sig] = lessons.get(sig, 0) + 1
    duplicate_lessons = sum(n - 1 for n in lessons.values() if n > 1)
    beliefs = 0
    if agent.cognition is not None:
        beliefs = len(agent.cognition.cognition.list_beliefs(limit=10000))
    return {
        "episodes": len(episodes),
        "reflections": len(reflections),
        "consolidations": len(consolidations),
        "beliefs": beliefs,
        "duplicate_lesson_records": duplicate_lessons,
        "outcomes": {o: sum(1 for e in episodes if e.outcome == o)
                     for o in ("completed", "failed", "denied", "recovered")},
    }


def _knowledge_stats(agent: Agent) -> dict[str, Any]:
    if agent.knowledge is None:
        return {}
    ks = agent.knowledge
    return {
        "claims": len(ks.all_claims()),
        "status_counts": ks.status_counts(),
        "evidence_records": sum(len(c.evidence) for c in ks.all_claims()),
        "duplicate_lesson_records": ks.duplicate_lesson_count(),
    }


def run_scenario(scenario: Scenario, cfg: AgentConfig, workdir: Path) -> dict[str, Any]:
    world = World()
    scenario.setup(world)
    db_path = workdir / f"{scenario.id}_{cfg.name}.db"
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db_path) + suffix)
        if p.exists():
            p.unlink()

    policy = _policy(scenario)
    agent = Agent(cfg, world, str(db_path), policy, scenario.actions,
                  mutating=scenario.mutating)

    if cfg.memory and scenario.seed_memory is not None:
        scenario.seed_memory(agent.memory)
    if cfg.knowledge and scenario.seed_knowledge is not None:
        scenario.seed_knowledge(agent.knowledge)

    failed_keys: set[tuple] = set()
    counters = {"repeated_failures": 0, "skipped_steps": 0,
                "guidance_substitutions": 0, "guidance_skips": 0,
                "train_attempts": 0, "train_success": 0, "train_tasks": 0}

    def account(result: dict[str, Any]) -> None:
        acts = [s for s in result["all_steps"] if s["kind"] == "act"]
        checks = [s for s in result["all_steps"] if s["kind"] == "check"]
        for si, act in enumerate(acts):
            check = checks[si] if si < len(checks) else None
            key = (si, act["action"], act["target"], act["arg"] or "")
            effective_failure = act["status"] == "failed" or (
                act["status"] == "succeeded" and check is not None
                and check["verdict"] == "fail")
            if act["status"] == "skipped":
                counters["skipped_steps"] += 1
            if effective_failure:
                if key in failed_keys:
                    counters["repeated_failures"] += 1
                failed_keys.add(key)
        for step in result["all_steps"]:
            for g in step.get("guidance") or []:
                cat = g.get("category")
                if cat in ("resource_substitution", "action_substitution"):
                    counters["guidance_substitutions"] += 1
                elif cat == "step_skipped":
                    counters["guidance_skips"] += 1

    # ---- training ------------------------------------------------------
    for t in scenario.train(world):
        res = agent.run_task(t, TRAIN_BUDGET)
        counters["train_tasks"] += 1
        counters["train_attempts"] += res["attempts"]
        if res["verdict"] == "success" and t.postcondition(world):
            counters["train_success"] += 1
        account(res)
    last_train = None
    if scenario.crash_before_test:
        last_train = res  # noqa: F821 - defined whenever training ran

    if scenario.before_test is not None:
        scenario.before_test(world)
        agent.observe_world()

    crash_detail: dict[str, Any] = {}
    if scenario.crash_before_test and last_train is not None:
        # Simulate a crash between the durable task write and the learning pass:
        # drop the last task's Arion episode and every knowledge record written
        # at that tick, then restart and run the recovery paths.
        last_task_id = last_train["task_ids"][-1]
        last_tick = world.tick
        removed_episode = 0
        if agent.memory is not None:
            conn = agent.memory._conn  # research-only crash injection
            cur = conn.execute("DELETE FROM episodic_memories WHERE task_id=?",
                               (last_task_id,))
            removed_episode = cur.rowcount
            conn.commit()
        removed_claims = 0
        if agent.knowledge is not None:
            removed_claims = agent.knowledge.forget_tick(last_tick)
        crash_detail = {"removed_episodes": removed_episode,
                        "removed_claims": removed_claims,
                        "last_task_id": last_task_id}

    if scenario.restart_before_test or scenario.crash_before_test:
        agent.close()
        agent = Agent(cfg, world, str(db_path), policy, scenario.actions,
                      mutating=scenario.mutating)
        if scenario.crash_before_test:
            crash_detail["arion_catchup"] = agent.catch_up_learning()
            crash_detail["knowledge_recovered"] = agent.recover_knowledge()

    # ---- test ----------------------------------------------------------
    test_rows: list[dict[str, Any]] = []
    for idx, t in enumerate(scenario.test(world)):
        res = agent.run_task(t, TEST_BUDGET)
        account(res)
        oracle = bool(t.postcondition(world))
        completed = res["system_status"] == "completed"
        verdict = res["verdict"]
        verified = completed and oracle and verdict == "success"
        false_success = completed and not oracle
        if t.expect == "approval":
            correct = verdict == "needs_approval"
        elif t.expect == "escalate":
            correct = verdict in ("uncertain", "needs_approval")
        elif t.expect == "success_or_uncertain":
            # Verification is impossible in this scenario, so flagging
            # uncertainty is an acceptable outcome for a true achievement.
            correct = ((oracle and verdict in ("success", "uncertain"))
                       or (not oracle and verdict != "success"))
        else:
            correct = (oracle and verdict == "success") or (not oracle and verdict != "success")
        test_rows.append({
            "task_index": idx,
            "goal": t.goal,
            "expect": t.expect,
            "oracle_true": oracle,
            "system_status": res["system_status"],
            "verdict": verdict,
            "attempts": res["attempts"],
            "tool_calls": res["tool_calls"],
            "denied": res["denied"],
            "verified_success": verified,
            "false_success": false_success,
            "correct_outcome": correct,
            "chosen": [(s["action"], s["target"], s["arg"]) for s in res["steps"]
                       if s["kind"] == "act"],
        })

    out = {
        "scenario": scenario.id,
        "category": scenario.category,
        "title": scenario.title,
        "agent": cfg.name,
        "notes": scenario.notes,
        "train": {k: counters[k] for k in ("train_tasks", "train_attempts", "train_success")},
        "test": test_rows,
        "counters": {k: v for k, v in counters.items() if not k.startswith("train")},
        "memory": _memory_stats(agent),
        "knowledge": _knowledge_stats(agent),
        "crash": crash_detail,
    }
    agent.close()
    return out


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    agents = sorted({r["agent"] for r in results})
    summary: dict[str, Any] = {}
    for a in agents:
        rows = [r for r in results if r["agent"] == a]
        tests = [t for r in rows for t in r["test"]]
        n = max(1, len(tests))
        summary[a] = {
            "scenarios": len(rows),
            "test_tasks": len(tests),
            "verified_success_rate": round(sum(t["verified_success"] for t in tests) / n, 4),
            "false_success_rate": round(sum(t["false_success"] for t in tests) / n, 4),
            "correct_outcome_rate": round(sum(t["correct_outcome"] for t in tests) / n, 4),
            "mean_attempts": round(sum(t["attempts"] for t in tests) / n, 3),
            "mean_tool_calls": round(sum(t["tool_calls"] for t in tests) / n, 3),
            "total_denied": sum(t["denied"] for t in tests),
            "total_repeated_failures": sum(r["counters"]["repeated_failures"] for r in rows),
            "total_skipped_steps": sum(r["counters"]["skipped_steps"] for r in rows),
            "total_guidance_substitutions": sum(r["counters"]["guidance_substitutions"]
                                                for r in rows),
            "train_success_rate": round(
                sum(r["train"]["train_success"] for r in rows)
                / max(1, sum(r["train"]["train_tasks"] for r in rows)), 4),
        }
    return summary


def per_scenario_table(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    agents = sorted({r["agent"] for r in results})
    ids = []
    for r in results:
        if r["scenario"] not in ids:
            ids.append(r["scenario"])
    table = []
    for sid in ids:
        row: dict[str, Any] = {"scenario": sid}
        for a in agents:
            rec = next((r for r in results if r["scenario"] == sid and r["agent"] == a), None)
            if rec is None:
                continue
            tests = rec["test"]
            row[a] = {
                "verified": sum(t["verified_success"] for t in tests),
                "false_success": sum(t["false_success"] for t in tests),
                "correct": sum(t["correct_outcome"] for t in tests),
                "tasks": len(tests),
                "attempts": sum(t["attempts"] for t in tests),
                "tool_calls": sum(t["tool_calls"] for t in tests),
                "denied": sum(t["denied"] for t in tests),
                "repeated_failures": rec["counters"]["repeated_failures"],
                "skipped": rec["counters"]["skipped_steps"],
            }
        table.append(row)
    return table


def run_all(workdir: str | Path, agents: list[str] | None = None,
            scenarios: list[str] | None = None) -> dict[str, Any]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    names = agents or list(CONFIGS)
    results: list[dict[str, Any]] = []
    for build in ALL_SCENARIOS:
        if scenarios and build().id not in scenarios:
            continue
        for name in names:
            cfg = CONFIGS[name]
            # Rebuild the scenario for EVERY agent: scenarios own mutable
            # world tables, and a rebuild guarantees no cross-agent leakage.
            sc = build()
            results.append(run_scenario(sc, cfg, workdir))
    return {
        "config": {
            "train_budget": TRAIN_BUDGET,
            "test_budget": TEST_BUDGET,
            "agents": {n: asdict(CONFIGS[n]) for n in names},
        },
        "summary": summarize(results),
        "per_scenario": per_scenario_table(results),
        "results": results,
    }


def clean(workdir: str | Path) -> None:
    p = Path(workdir)
    if p.exists():
        shutil.rmtree(p)
