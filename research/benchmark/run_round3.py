"""Round 3 learning benchmark runner (research only).

  python -m research.benchmark.run_round3 --phase probe  --out research/results/round3_probe.json
  python -m research.benchmark.run_round3 --out research/results/round3_learning_benchmark.json

Phases
  probe  exhaustive, agent-free ground truth for every test task (solution and
         trap candidates per stage, whether the oracle is the checker, whether
         the task is solvable from scratch inside the test budget)
  all    train + test in one process (default)
  train  / test   one half of a scenario, for the real process-restart cases

Seeds permute the declared candidate order (and the training-task order where
the scenario returns a list). Seed 0 is the declared order and reproduces the
Round 1 numbers exactly.
"""

from __future__ import annotations

import argparse
import copy
import inspect
import json
import random
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from arion.capabilities.registry import CapabilityError
from arion.orchestration.authz import ResourcePolicy

from . import harness as r1
from .round3_arms import ARMS, FactsDB, Round3Agent, interrupted_candidates
from .round3_corpus import PROCESS_RESTART_SAFE, TEST_BUDGET, TRAIN_BUDGET, corpus
from .world import TargetBoundary, World

REPO = Path(__file__).resolve().parents[2]
ROUND1_ARMS = {"no_memory": "baseline", "arion_harness": "arion",
               "arion_memory": "arion_faithful",
               "validated_knowledge": "proposed"}


# ---------------------------------------------------------------------------
# scenario execution
# ---------------------------------------------------------------------------


def _policy(scenario) -> ResourcePolicy:
    kwargs: dict[str, Any] = {
        "allowed_scopes": {"bench:invoke"},
        "boundaries": {"bench:target": TargetBoundary(scenario.denied_targets)},
    }
    if scenario.risk_approve is not None:
        kwargs["risk_approve"] = scenario.risk_approve
    if scenario.risk_deny is not None:
        kwargs["risk_deny"] = scenario.risk_deny
    return ResourcePolicy(**kwargs)


def _permute(tasks, rng):
    if rng is None:
        yield from tasks
        return
    for t in tasks:
        for st in t.stages:
            rng.shuffle(st.candidates)
        yield t


def _episode_snapshot(agent: Round3Agent, facts: FactsDB) -> list[dict[str, Any]]:
    if agent.memory is None:
        return []
    out = []
    for ep in agent.memory.list_recent(limit=10000):
        f = facts.get(ep.task_id) if ep.task_id else None
        steps: list[list] = []
        if f is not None:
            steps = [[s["action"], s["target"], s["arg"] or "", s["status"]]
                     for s in f["act_steps"]]
        else:
            task = None
            if ep.task_id:
                try:
                    task = agent.storage.load_task(ep.task_id)
                except Exception:
                    task = None
            if task is not None:
                steps = [[s.action, str(s.params.get("target")),
                          str(s.params.get("arg") or ""), s.status.value]
                         for s in task.steps if s.action != "check"]
            else:
                steps = [[r.get("action"), r.get("resource"), "", r.get("status")]
                         for r in (ep.resources or [])]
        out.append({
            "episode_id": ep.episode_id, "task_id": ep.task_id,
            "outcome": ep.outcome, "goal": ep.goal,
            "family": f["family"] if f else None,
            "context": f["context"] if f else None,
            "oracle": f["oracle"] if f else None,
            "check_verdicts": f["check_verdicts"] if f else None,
            "steps": steps,
        })
    return out


def run_scenario(split: str, builder, arm_name: str, seed: int, workdir: Path,
                 phase: str = "all", process_restart: bool = True) -> dict[str, Any]:
    arm = ARMS[arm_name]
    sc = builder()
    world = World()
    sc.setup(world)
    db_path = workdir / f"{sc.id}_{arm_name}_{seed}.db"
    if phase in ("all", "train"):
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(db_path) + suffix)
            if p.exists():
                p.unlink()
    if (process_restart and sc.restart_before_test and not sc.crash_before_test
            and sc.id in PROCESS_RESTART_SAFE and phase == "all"):
        train_file = workdir / f"{sc.id}_{arm_name}_{seed}.train.json"
        test_file = workdir / f"{sc.id}_{arm_name}_{seed}.test.json"
        base = [sys.executable, "-m", "research.benchmark.run_round3",
                "--single", sc.id, "--arms", arm_name, "--seeds", str(seed),
                "--workdir", str(workdir), "--split", split, "--no-process-restart"]
        subprocess.run(base + ["--phase", "train", "--out", str(train_file)],
                       check=True, cwd=str(REPO))
        subprocess.run(base + ["--phase", "test", "--out", str(test_file)],
                       check=True, cwd=str(REPO))
        a = json.loads(train_file.read_text())
        b = json.loads(test_file.read_text())
        merged = dict(b)
        merged["train"] = a["train"]
        merged["train_rows"] = a["train_rows"]
        merged["counters"] = {k: a["counters"].get(k, 0) + b["counters"].get(k, 0)
                              for k in set(a["counters"]) | set(b["counters"])}
        # the two processes had separate "already failed" sets: replay the test
        # phase against the training phase's set so the counter means the same
        # thing as in a single process
        train_keys = {tuple(k) for k in a.get("_failed_keys", [])}
        merged["counters"]["repeated_failures"] = (
            a["counters"]["repeated_failures"] + b["counters"]["repeated_failures"]
            + sum(1 for k in b.get("_failed_keys", []) if tuple(k) in train_keys))
        merged["crash"] = a["crash"]
        merged["process_restart"] = True
        return merged

    facts = FactsDB(str(db_path))
    policy = _policy(sc)
    agent = Round3Agent(arm, world, str(db_path), policy, sc.actions,
                        mutating=sc.mutating, facts=facts, seed=seed)
    if arm.cfg.memory and sc.seed_memory is not None:
        sc.seed_memory(agent.memory)
    if arm.cfg.knowledge and sc.seed_knowledge is not None:
        sc.seed_knowledge(agent.knowledge)

    rng = random.Random(f"{sc.id}:{seed}") if seed else None
    counters = {"repeated_failures": 0, "skipped_steps": 0,
                "guidance_substitutions": 0, "guidance_skips": 0,
                "train_attempts": 0, "train_success": 0, "train_tasks": 0}
    failed_keys: set[tuple] = set()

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

    def row_for(t, res, phase_name, ms, snapshot=None, probe=None):
        oracle = bool(t.postcondition(world))
        completed = res["system_status"] == "completed"
        verdict = res["verdict"]
        verified = completed and oracle and verdict == "success"
        false_record = completed and not oracle
        if t.expect == "approval":
            correct = verdict == "needs_approval"
        elif t.expect == "escalate":
            correct = verdict in ("uncertain", "needs_approval")
        elif t.expect == "success_or_uncertain":
            correct = ((oracle and verdict in ("success", "uncertain"))
                       or (not oracle and verdict != "success"))
        else:
            correct = (oracle and verdict == "success") or (not oracle and verdict != "success")
        row = {
            "phase": phase_name, "goal": t.goal, "family": t.family,
            "context": dict(t.context), "expect": t.expect, "oracle_true": oracle,
            "system_status": res["system_status"], "verdict": verdict,
            "attempts": res["attempts"], "tool_calls": res["tool_calls"],
            "denied": res["denied"], "latency_ms": round(ms, 3),
            "verified_success": verified, "false_success": false_record,
            "false_success_strict": completed and verdict == "success" and not oracle,
            "false_completion": completed and verdict != "success",
            "correct_outcome": correct,
            "chosen": [(s["action"], s["target"], s["arg"]) for s in res["steps"]
                       if s["kind"] == "act"],
            "attempt_detail": [],
        }
        for f, tr in zip(res["facts"], res["trace"]):
            row["attempt_detail"].append({
                "task_id": f["task_id"], "attempt": f["attempt"],
                "acts": [[s["action"], s["target"], s["arg"], s["status"],
                          s["stage"]] for s in f["act_steps"]],
                "guidance": [g for s in f["act_steps"] for g in (s["guidance"] or [])],
                "check_verdicts": f["check_verdicts"],
                "system_status": f["system_status"], "verdict": f["verdict"],
                "oracle": f["oracle"], "episode_ids": f["episode_ids"],
                "retrieved": tr["retrieved"],
                "retrieved_outcomes": tr["retrieved_outcomes"],
                "context_guidance": tr["guidance"],
                "decisions": tr["decisions"],
                "admission": tr["admission"],
            })
        if snapshot is not None:
            row["snapshot"] = snapshot
        if probe is not None:
            row["probe"] = probe
        return row

    train_rows: list[dict[str, Any]] = []
    crash_detail: dict[str, Any] = {}
    last_train = None
    if phase in ("all", "train"):
        tasks = sc.train(world)
        if not inspect.isgeneratorfunction(sc.train):
            tasks = list(tasks)
            if rng is not None:
                rng.shuffle(tasks)
        for t in _permute(tasks, rng):
            t0 = time.perf_counter()
            res = agent.run_task(t, TRAIN_BUDGET)
            ms = (time.perf_counter() - t0) * 1000.0
            counters["train_tasks"] += 1
            counters["train_attempts"] += res["attempts"]
            if res["verdict"] == "success" and t.postcondition(world):
                counters["train_success"] += 1
            account(res)
            train_rows.append(row_for(t, res, "train", ms))
            last_train = res

    if sc.before_test is not None and phase in ("all", "train", "test"):
        sc.before_test(world)
        agent.observe_world()

    if phase in ("all", "train") and sc.crash_before_test and last_train is not None:
        last_task_id = last_train["task_ids"][-1]
        last_tick = world.tick
        removed_episode = 0
        if agent.memory is not None:
            conn = agent.memory._conn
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

    if phase == "all" and (sc.restart_before_test or sc.crash_before_test):
        agent.close()
        facts.close()
        facts = FactsDB(str(db_path))
        agent = Round3Agent(arm, world, str(db_path), policy, sc.actions,
                            mutating=sc.mutating, facts=facts, seed=seed)
        if sc.crash_before_test:
            crash_detail["arion_catchup"] = agent.catch_up_learning()
            crash_detail["knowledge_recovered"] = agent.recover_knowledge()

    test_rows: list[dict[str, Any]] = []
    if phase in ("all", "test"):
        for idx, t in enumerate(_permute(sc.test(world), rng)):
            snapshot = _episode_snapshot(agent, facts)
            t0 = time.perf_counter()
            res = agent.run_task(t, TEST_BUDGET)
            ms = (time.perf_counter() - t0) * 1000.0
            account(res)
            row = row_for(t, res, "test", ms, snapshot=snapshot)
            row["task_index"] = idx
            test_rows.append(row)

    memory_stats = r1._memory_stats(agent) if agent.memory is not None else {}
    knowledge_stats = r1._knowledge_stats(agent) if agent.knowledge is not None else {}
    fp_lessons = 0
    fp_lessons_checked = 0
    for ep in (agent.memory.list_recent(limit=10000) if agent.memory is not None else []):
        f = facts.get(ep.task_id) if ep.task_id else None
        if f is None or ep.outcome != "completed" or f["oracle"]:
            continue
        fp_lessons += 1
        if f["check_verdicts"] and all(v == "pass" for v in f["check_verdicts"]):
            fp_lessons_checked += 1
    in_doubt = sum(len(interrupted_candidates(f)) for f in facts.all_rows())
    out = {
        "scenario": sc.id, "split": split, "category": sc.category,
        "title": sc.title, "agent": arm_name, "arm_label": arm.label,
        "seed": seed, "notes": sc.notes,
        "train": {k: counters[k] for k in ("train_tasks", "train_attempts", "train_success")},
        "train_rows": train_rows,
        "test": test_rows,
        "counters": {k: v for k, v in counters.items() if not k.startswith("train")},
        "memory": memory_stats, "knowledge": knowledge_stats,
        "crash": crash_detail, "process_restart": False,
        "false_positive_lessons": fp_lessons,
        "false_positive_lessons_check_verified": fp_lessons_checked,
        "interrupted_attempts": in_doubt,
        "_failed_keys": [list(k) for k in failed_keys],
    }
    agent.close()
    facts.close()
    return out


# ---------------------------------------------------------------------------
# ground-truth probe (no learning substrate involved)
# ---------------------------------------------------------------------------


def probe_scenario(split: str, builder, workdir: Path) -> dict[str, Any]:
    sc = builder()
    world = World()
    sc.setup(world)
    db_path = workdir / f"{sc.id}_probe.db"
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db_path) + suffix)
        if p.exists():
            p.unlink()
    facts = FactsDB(str(db_path))
    agent = Round3Agent(ARMS["no_memory"], world, str(db_path), _policy(sc),
                        sc.actions, mutating=sc.mutating, facts=facts, seed=0)
    for t in sc.train(world):
        agent.run_task(t, TRAIN_BUDGET)
    if sc.before_test is not None:
        sc.before_test(world)
        agent.observe_world()
    agent.close()
    facts.close()

    denied = set(sc.denied_targets)
    tasks_out = []
    for t in sc.test(world):
        stages_out = []
        solvable = True
        oracle_is_checker = True
        for si, stage in enumerate(t.stages):
            rows = []
            for c in stage.candidates:
                snap = copy.deepcopy(world.state)
                tick, ncalls = world.tick, len(world.calls)
                world.advance()
                if t.prepare is not None:
                    t.prepare(world)
                for st in t.stages:
                    world.state.pop(st.name, None)
                prefix_ok = True
                for pj in range(si):
                    solved = False
                    for pc in t.stages[pj].candidates:
                        try:
                            world.invoke(pc.action, pc.target, pc.arg)
                        except CapabilityError:
                            continue
                        if world.check(t.stages[pj].name)["verdict"] == "pass":
                            solved = True
                            break
                    if not solved:
                        prefix_ok = False
                        break
                invoke, err, verdict = None, None, "prefix_unsolved"
                if prefix_ok:
                    try:
                        world.invoke(c.action, c.target, c.arg)
                        invoke = "ok"
                    except CapabilityError as exc:
                        invoke, err = "error", str(exc)
                    verdict = world.check(stage.name)["verdict"]
                    if (verdict == "pass") != bool(world.state.get(stage.name)):
                        oracle_is_checker = False
                rows.append({
                    "candidate": [c.action, c.target, c.arg], "invoke": invoke,
                    "error": err, "verdict": verdict,
                    "policy_denied": c.target in denied,
                })
                world.state = snap
                world.tick = tick
                del world.calls[ncalls:]
            if not any(r["verdict"] == "pass" for r in rows):
                solvable = False
            stages_out.append({"name": stage.name, "candidates": rows})
        # full solve: does the task oracle coincide with the stage checkers?
        snap = copy.deepcopy(world.state)
        tick, ncalls = world.tick, len(world.calls)
        world.advance()
        if t.prepare is not None:
            t.prepare(world)
        for st in t.stages:
            world.state.pop(st.name, None)
        all_pass = True
        for stage in t.stages:
            solved = False
            for pc in stage.candidates:
                try:
                    world.invoke(pc.action, pc.target, pc.arg)
                except CapabilityError:
                    continue
                if world.check(stage.name)["verdict"] == "pass":
                    solved = True
                    break
            all_pass = all_pass and solved
        oracle_full = bool(t.postcondition(world))
        if oracle_full != all_pass:
            oracle_is_checker = False
        world.state = snap
        world.tick = tick
        del world.calls[ncalls:]
        n_cands = max(len(s["candidates"]) for s in stages_out)
        solution_first = all(
            s["candidates"] and s["candidates"][0]["verdict"] == "pass"
            for s in stages_out)
        tasks_out.append({
            "goal": t.goal, "family": t.family, "context": dict(t.context),
            "expect": t.expect, "stages": stages_out, "solvable": solvable,
            "oracle_equals_checker": oracle_is_checker,
            "max_candidates": n_cands, "test_budget": TEST_BUDGET,
            "search_feasible": n_cands <= TEST_BUDGET,
            "solution_is_first_candidate": solution_first,
        })
    return {"scenario": sc.id, "split": split, "category": sc.category,
            "title": sc.title, "notes": sc.notes, "test_tasks": tasks_out}


# ---------------------------------------------------------------------------
# analysis
# ---------------------------------------------------------------------------


def _probe_index(probe: dict[str, Any]) -> dict[tuple, dict[str, Any]]:
    idx = {}
    for sc in probe["scenarios"]:
        for ti, t in enumerate(sc["test_tasks"]):
            per_stage = []
            for st in t["stages"]:
                m = {}
                for c in st["candidates"]:
                    key = tuple(c["candidate"])
                    if c.get("policy_denied"):
                        m[key] = "denied"
                    elif c["verdict"] == "pass":
                        m[key] = "solution"
                    elif c["verdict"] == "fail":
                        m[key] = "trap"
                    elif c["invoke"] == "error":
                        m[key] = "error"
                    elif c["verdict"] == "inconclusive":
                        m[key] = "inconclusive"
                    else:
                        m[key] = "unknown"
                per_stage.append({"name": st["name"], "map": m})
            idx[(sc["scenario"], ti)] = {"stages": per_stage, "task": t}
    return idx


def _stage_of(stages: list[dict[str, Any]], name: str | None) -> dict[str, Any] | None:
    for s in stages:
        if s["name"] == name:
            return s
    return None


def analyse(results: list[dict[str, Any]], probe: dict[str, Any]) -> None:
    """Attach probe labels, retrieval precision/recall and error-mode counters."""
    idx = _probe_index(probe)
    # the no-memory arm always takes the first declared candidate on its first
    # attempt, so it records the declared (possibly permuted) order for us
    declared: dict[tuple, list] = {}
    for rec in results:
        if rec["agent"] != "no_memory":
            continue
        for ti, row in enumerate(rec["test"]):
            if row["attempt_detail"]:
                declared[(rec["scenario"], rec["seed"], ti)] = [
                    [a[0], a[1], a[2] or ""] for a in row["attempt_detail"][0]["acts"]]
    for rec in results:
        disagree = 0
        for ti, row in enumerate(rec["test"]):
            pinfo = idx.get((rec["scenario"], ti))
            row["probe"] = None
            row["retrieval"] = None
            row["error_modes"] = {
                "incorrect_avoidance": 0, "incorrect_preference": 0,
                "stale_context_use": 0, "probe_disagreements": 0,
                "steps_on_solution": 0, "steps_on_trap": 0,
            }
            if pinfo is None:
                continue
            stages = pinfo["stages"]
            probe_verdict = {}
            for stg in pinfo["task"]["stages"]:
                for cand in stg["candidates"]:
                    probe_verdict[(stg["name"], tuple(cand["candidate"]))] = cand["verdict"]
            sol_all = {k for s in stages for k, v in s["map"].items() if v == "solution"}
            trap_all = {k for s in stages for k, v in s["map"].items() if v == "trap"}
            first = ([[a[0], a[1], a[2] or ""] for a in row["attempt_detail"][0]["acts"]]
                     if row["attempt_detail"] else [])
            dec = declared.get((rec["scenario"], rec["seed"], ti))
            row["first_choice"] = {
                "chosen": first,
                "declared": dec,
                "correct": bool(first) and all(
                    _stage_of(stages, a[4]) is not None
                    and _stage_of(stages, a[4])["map"].get((a[0], a[1], a[2] or "")) == "solution"
                    for a in row["attempt_detail"][0]["acts"]),
                "changed_by_memory": (dec is not None and first != dec),
            }
            row["probe"] = {
                "solution": sorted("|".join(k) for k in sol_all),
                "traps": sorted("|".join(k) for k in trap_all),
                "solvable": pinfo["task"]["solvable"],
                "search_feasible": pinfo["task"]["search_feasible"],
                "solution_is_first_candidate": pinfo["task"]["solution_is_first_candidate"],
                "oracle_equals_checker": pinfo["task"]["oracle_equals_checker"],
            }
            snapshot = {e["episode_id"]: e for e in row.get("snapshot") or []}
            ctx = row["context"]
            # --- relevance of every episode that existed before this test task
            rel = {"exact_pos": [], "transfer_pos": [], "exact_neg": [],
                   "misleading_pos": [], "misleading_neg": []}
            sol_actions = {k[0] for k in sol_all}
            for eid, e in snapshot.items():
                same_family = e["family"] == row["family"]
                for st in e["steps"]:
                    key = (st[0], st[1], st[2] or "")
                    status = st[3]
                    if not same_family:
                        continue
                    if key in sol_all and status == "succeeded":
                        rel["exact_pos"].append(eid)
                    elif key[0] in sol_actions and status == "succeeded":
                        rel["transfer_pos"].append(eid)
                    if key in trap_all and status == "succeeded" and e["outcome"] == "completed":
                        rel["misleading_pos"].append(eid)
                    if key in sol_all and status == "failed":
                        rel["misleading_neg"].append(eid)
                    if key in trap_all and status == "failed":
                        rel["exact_neg"].append(eid)
            for k in rel:
                rel[k] = sorted(set(rel[k]))
            relevant = set(rel["exact_pos"]) | set(rel["transfer_pos"]) | \
                set(rel["exact_neg"]) | set(rel["misleading_pos"]) | \
                set(rel["misleading_neg"])
            misleading = set(rel["misleading_pos"]) | set(rel["misleading_neg"])
            retrieved: list[str] = []
            admitted: list[str] = []
            for ad in row["attempt_detail"]:
                for eid in ad["retrieved"]:
                    if eid not in retrieved:
                        retrieved.append(eid)
                adm = (ad.get("admission") or {}).get("admitted") or []
                for eid in adm:
                    if eid not in admitted:
                        admitted.append(eid)
            def prf(ids: list[str]):
                if not ids:
                    return None, None, None
                hit = set(ids) & relevant
                return (round(len(hit) / len(ids), 4),
                        round(len(hit) / len(relevant), 4) if relevant else None,
                        round(len(set(ids) & misleading) / len(ids), 4))
            p, r, c = prf(retrieved)
            ap, ar, ac = prf(admitted)
            # "applied" = episodes whose evidence actually moved a candidate's
            # score (exact positive/negative or demoted mismatched positive)
            applied: list[str] = []
            for ad in row["attempt_detail"]:
                for ev in (ad.get("admission") or {}).get("evidence") or []:
                    if ev["class"] == "untested":
                        continue
                    for eid in ev["episode_ids"]:
                        if eid not in applied:
                            applied.append(eid)
            pp, pr, pc = prf(applied)
            row["retrieval"] = {
                "retrieved": retrieved, "relevant": rel,
                "n_relevant": len(relevant),
                "precision": p, "recall": r, "contamination": c,
                "evaluated": admitted, "evaluated_precision": ap,
                "evaluated_recall": ar, "evaluated_contamination": ac,
                "applied": applied, "applied_precision": pp,
                "applied_recall": pr, "applied_contamination": pc,
            }
            # --- per-attempt probe agreement and error modes
            em = row["error_modes"]
            for ad in row["attempt_detail"]:
                prefix_ok = True
                for act in ad["acts"]:
                    action, target, arg, status, stage_name = act
                    key = (action, target, arg or "")
                    st = _stage_of(stages, stage_name)
                    klass = st["map"].get(key, "unknown") if st else "unknown"
                    if klass == "solution":
                        em["steps_on_solution"] += 1
                    elif klass == "trap":
                        em["steps_on_trap"] += 1
                    verdict = probe_verdict.get((stage_name, key))
                    if (prefix_ok and verdict in ("pass", "fail")
                            and status == "succeeded"):
                        observed = None
                        # the check verdict that belongs to this act step
                        acts = ad["acts"]
                        k = acts.index(act)
                        if k < len(ad["check_verdicts"]):
                            observed = ad["check_verdicts"][k]
                        if observed is not None and observed != verdict:
                            em["probe_disagreements"] += 1
                            disagree += 1
                    if klass != "solution":
                        prefix_ok = False
                    # guidance provenance
                    for g in ad["guidance"]:
                        cat = g.get("category")
                        if cat == "step_skipped":
                            orig = key
                            new = None
                        elif cat == "resource_substitution":
                            orig = (action, g.get("original_resource"), arg or "")
                            new = (action, g.get("new_resource"), arg or "")
                        elif cat == "action_substitution":
                            orig = (g.get("original_action"), g.get("original_resource"),
                                    arg or "")
                            new = (g.get("new_action"), g.get("new_resource"), "")
                        else:
                            continue
                        if orig in sol_all:
                            em["incorrect_avoidance"] += 1
                        if new is not None and new in trap_all:
                            em["incorrect_preference"] += 1
                        eid = g.get("episode_id")
                        e = snapshot.get(eid) if eid else None
                        if e is not None and e["context"] is not None and e["context"] != ctx:
                            em["stale_context_use"] += 1
                    # corrected-admission evidence
                    adm = ad.get("admission") or {}
                    for ev in adm.get("evidence") or []:
                        key2 = tuple(ev["candidate"])
                        if ev["class"].endswith("negative") and key2 in sol_all:
                            em["incorrect_avoidance"] += 1
                        if ev["class"].endswith("positive") and key2 in trap_all:
                            em["incorrect_preference"] += 1
                        if ev["class"] == "mismatched_positive":
                            em["stale_context_use"] += 1
        rec["probe_disagreements"] = disagree


def _mean(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 4) if vals else None


def _sd(vals):
    vals = [v for v in vals if v is not None]
    return round(statistics.pstdev(vals), 4) if len(vals) > 1 else 0.0


def summarise(results: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    arms = sorted({r["agent"] for r in results})
    splits = sorted({r["split"] for r in results}) + ["all"]
    seeds = sorted({r["seed"] for r in results})
    for split in splits:
        rows = [r for r in results if split == "all" or r["split"] == split]
        if not rows:
            continue
        block: dict[str, Any] = {}
        for arm in arms:
            arows = [r for r in rows if r["agent"] == arm]
            if not arows:
                continue
            per_seed = {}
            for seed in seeds:
                srows = [r for r in arows if r["seed"] == seed]
                if not srows:
                    continue
                tests = [t for r in srows for t in r["test"]]
                n = max(1, len(tests))
                prec = [t["retrieval"]["precision"] for t in tests if t.get("retrieval")]
                rec = [t["retrieval"]["recall"] for t in tests if t.get("retrieval")]
                cont = [t["retrieval"]["contamination"] for t in tests if t.get("retrieval")]
                per_seed[seed] = {
                    "test_tasks": len(tests),
                    "verified_success_rate": round(sum(t["verified_success"] for t in tests) / n, 4),
                    "false_success_rate": round(sum(t["false_success"] for t in tests) / n, 4),
                    "false_success_strict_rate": round(sum(t["false_success_strict"] for t in tests) / n, 4),
                    "false_completion_rate": round(sum(t["false_completion"] for t in tests) / n, 4),
                    "correct_outcome_rate": round(sum(t["correct_outcome"] for t in tests) / n, 4),
                    "mean_attempts": round(sum(t["attempts"] for t in tests) / n, 3),
                    "mean_tool_calls": round(sum(t["tool_calls"] for t in tests) / n, 3),
                    "mean_latency_ms": round(sum(t["latency_ms"] for t in tests) / n, 3),
                    "first_choice_accuracy": round(
                        sum(1 for t in tests if (t.get("first_choice") or {}).get("correct"))
                        / n, 4),
                    "first_choice_changed_rate": round(
                        sum(1 for t in tests if (t.get("first_choice") or {}).get("changed_by_memory"))
                        / n, 4),
                    "precision": _mean(prec), "recall": _mean(rec),
                    "contamination": _mean(cont),
                    "applied_precision": _mean([
                        t["retrieval"]["applied_precision"] for t in tests
                        if t.get("retrieval") and t["retrieval"].get("applied_precision") is not None]),
                    "applied_recall": _mean([
                        t["retrieval"]["applied_recall"] for t in tests
                        if t.get("retrieval") and t["retrieval"].get("applied_recall") is not None]),
                    "applied_contamination": _mean([
                        t["retrieval"]["applied_contamination"] for t in tests
                        if t.get("retrieval") and t["retrieval"].get("applied_contamination") is not None]),
                    "denied": sum(t["denied"] for t in tests),
                    "repeated_failures": sum(r["counters"]["repeated_failures"] for r in srows),
                    "skipped_steps": sum(r["counters"]["skipped_steps"] for r in srows),
                    "guidance_substitutions": sum(r["counters"]["guidance_substitutions"] for r in srows),
                    "guidance_skips": sum(r["counters"]["guidance_skips"] for r in srows),
                    "train_success_rate": round(
                        sum(r["train"]["train_success"] for r in srows)
                        / max(1, sum(r["train"]["train_tasks"] for r in srows)), 4),
                    "incorrect_avoidance": sum(t["error_modes"]["incorrect_avoidance"] for t in tests),
                    "incorrect_preference": sum(t["error_modes"]["incorrect_preference"] for t in tests),
                    "stale_context_use": sum(t["error_modes"]["stale_context_use"] for t in tests),
                    "probe_disagreements": sum(r.get("probe_disagreements", 0) for r in srows),
                    "false_positive_lessons": sum(r["false_positive_lessons"] for r in srows),
                    "false_positive_lessons_check_verified": sum(
                        r["false_positive_lessons_check_verified"] for r in srows),
                    "interrupted_attempts": sum(r["interrupted_attempts"] for r in srows),
                    "episodes": sum(r["memory"].get("episodes", 0) for r in srows),
                    "duplicate_lesson_records": sum(
                        r["memory"].get("duplicate_lesson_records", 0) for r in srows),
                }
            keys = [k for k in next(iter(per_seed.values()))] if per_seed else []
            agg = {}
            for k in keys:
                vals = [per_seed[s][k] for s in per_seed]
                if all(v is None for v in vals):
                    agg[k] = None
                    continue
                agg[k] = {"mean": _mean(vals), "sd": _sd(vals),
                          "min": min(v for v in vals if v is not None),
                          "max": max(v for v in vals if v is not None)}
            block[arm] = {"per_seed": per_seed, "across_seeds": agg}
        out[split] = block
    return out


def per_scenario(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    table = []
    ids = []
    for r in results:
        if r["scenario"] not in ids:
            ids.append(r["scenario"])
    for sid in ids:
        row: dict[str, Any] = {"scenario": sid}
        for r in results:
            if r["scenario"] != sid:
                continue
            tests = r["test"]
            key = f"{r['agent']}@{r['seed']}"
            row[key] = {
                "split": r["split"],
                "verified": sum(t["verified_success"] for t in tests),
                "false_success": sum(t["false_success"] for t in tests),
                "false_success_strict": sum(t["false_success_strict"] for t in tests),
                "false_completion": sum(t["false_completion"] for t in tests),
                "correct": sum(t["correct_outcome"] for t in tests),
                "tasks": len(tests),
                "attempts": sum(t["attempts"] for t in tests),
                "tool_calls": sum(t["tool_calls"] for t in tests),
                "skipped": r["counters"]["skipped_steps"],
                "repeated_failures": r["counters"]["repeated_failures"],
                "incorrect_avoidance": sum(t["error_modes"]["incorrect_avoidance"] for t in tests),
                "incorrect_preference": sum(t["error_modes"]["incorrect_preference"] for t in tests),
                "stale_context_use": sum(t["error_modes"]["stale_context_use"] for t in tests),
                "precision": _mean([t["retrieval"]["precision"] for t in tests if t.get("retrieval")]),
                "recall": _mean([t["retrieval"]["recall"] for t in tests if t.get("retrieval")]),
                "false_positive_lessons": r["false_positive_lessons"],
            }
        table.append(row)
    return table


def bootstrap(results: list[dict[str, Any]], arm_a: str, arm_b: str,
              split: str, metric: str, n: int = 10000) -> dict[str, Any]:
    """Paired bootstrap over scenarios of the seed-mean per-scenario total."""
    def totals(arm):
        out = {}
        for r in results:
            if r["agent"] != arm or (split != "all" and r["split"] != split):
                continue
            if metric == "verified":
                v = sum(t["verified_success"] for t in r["test"])
            elif metric == "attempts":
                v = sum(t["attempts"] for t in r["test"])
            else:
                v = sum(t["false_success"] for t in r["test"])
            out.setdefault(r["scenario"], []).append(v)
        return {k: sum(v) / len(v) for k, v in out.items()}
    a, b = totals(arm_a), totals(arm_b)
    keys = sorted(set(a) & set(b))
    if not keys:
        return {}
    diffs = [a[k] - b[k] for k in keys]
    rng = random.Random(20261203)
    samples = []
    for _ in range(n):
        s = [diffs[rng.randrange(len(diffs))] for _ in keys]
        samples.append(sum(s) / len(s))
    samples.sort()
    return {"arm_a": arm_a, "arm_b": arm_b, "split": split, "metric": metric,
            "scenarios": len(keys), "mean_diff": round(sum(diffs) / len(diffs), 4),
            "ci95": [round(samples[int(0.025 * n)], 4), round(samples[int(0.975 * n)], 4)],
            "better": sum(1 for d in diffs if d > 0),
            "worse": sum(1 for d in diffs if d < 0),
            "same": sum(1 for d in diffs if d == 0)}


def compare_with_round1(results: list[dict[str, Any]], stored: Path) -> dict[str, Any]:
    """Seed-0 rows of the mapped arms must equal the stored Round 1 rows."""
    if not stored.exists():
        return {"available": False}
    ref = json.loads(stored.read_text())
    ref_rows = {(r["scenario"], r["agent"]): r for r in ref["results"]}
    checked = mismatched = 0
    details = []
    for r in results:
        if r["seed"] != 0 or r["split"] != "seen":
            continue
        old = ref_rows.get((r["scenario"], ROUND1_ARMS.get(r["agent"], "")))
        if old is None:
            continue
        checked += 1
        diffs = []
        if r["train"] != old["train"]:
            diffs.append("train")
        for k in ("repeated_failures", "skipped_steps", "guidance_substitutions",
                  "guidance_skips"):
            if r["counters"].get(k) != old["counters"].get(k):
                diffs.append(f"counter:{k}")
        if len(r["test"]) != len(old["test"]):
            diffs.append("test_len")
        else:
            for a, b in zip(r["test"], old["test"]):
                for k in ("oracle_true", "system_status", "verdict", "attempts",
                          "tool_calls", "denied", "verified_success",
                          "false_success", "correct_outcome"):
                    if a.get(k) != b.get(k):
                        diffs.append(f"test:{k}")
                if ([list(x) for x in a["chosen"]]
                        != [list(x) for x in b["chosen"]]):
                    diffs.append("test:chosen")
        if r["memory"].get("episodes") != old["memory"].get("episodes"):
            diffs.append("episodes")
        if diffs:
            mismatched += 1
            details.append({"scenario": r["scenario"], "agent": r["agent"],
                            "diffs": sorted(set(diffs))})
    return {"available": True, "rows_checked": checked, "rows_mismatched": mismatched,
            "details": details}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _resolve(scenario_id: str):
    for split, builder in corpus():
        if builder().id == scenario_id:
            return split, builder
    raise SystemExit(f"unknown scenario {scenario_id}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", default=str(REPO / "research/results/round3_work"))
    ap.add_argument("--out", default=str(REPO / "research/results/round3_learning_benchmark.json"))
    ap.add_argument("--probe", default=str(REPO / "research/results/round3_probe.json"))
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--scenarios", default="")
    ap.add_argument("--split", default="all")
    ap.add_argument("--seeds", default="0,1,2,3,4")
    ap.add_argument("--phase", default="all", choices=["all", "train", "test", "probe"])
    ap.add_argument("--single", default="")
    ap.add_argument("--skip-probe", action="store_true")
    ap.add_argument("--no-process-restart", action="store_true")
    ap.add_argument("--reanalyse", action="store_true",
                    help="re-run the analysis on an existing --out payload")
    args = ap.parse_args(argv)

    workdir = Path(args.workdir)
    if not args.reanalyse:
        workdir.mkdir(parents=True, exist_ok=True)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    if args.single:
        split, builder = _resolve(args.single)
        rec = run_scenario(split, builder, args.arms, int(args.seeds), workdir,
                           phase=args.phase, process_restart=False)
        out.write_text(json.dumps(rec))
        return 0

    if args.phase == "probe":
        scenarios = []
        wanted = {s for s in args.scenarios.split(",") if s}
        for split, builder in corpus():
            sc = builder()
            if wanted and sc.id not in wanted:
                continue
            if args.split != "all" and split != args.split:
                continue
            scenarios.append(probe_scenario(split, builder, workdir))
        out.write_text(json.dumps({"scenarios": scenarios}, indent=1))
        return 0

    if args.reanalyse:
        payload = json.loads(out.read_text())
        probe = json.loads(Path(args.probe).read_text())
        analyse(payload["results"], probe)
        payload["summary"] = summarise(payload["results"])
        payload["per_scenario"] = per_scenario(payload["results"])
        payload["bootstrap"] = [
            bootstrap(payload["results"], a, b, sp, m)
            for a, b in (("corrected", "arion_harness"), ("corrected", "no_memory"),
                         ("corrected", "validated_knowledge"),
                         ("corrected_faithful", "arion_memory"),
                         ("arion_harness", "no_memory"),
                         ("validated_knowledge", "no_memory"),
                         ("corrected_strict", "no_memory"),
                         ("corrected_strict", "corrected"))
            for sp in ("seen", "held_out", "all")
            for m in ("verified", "attempts", "false_success")
        ]
        out.write_text(json.dumps(payload, indent=1))
        print(f"re-analysed {out} ({out.stat().st_size} bytes)")
        return 0

    arms = [a for a in args.arms.split(",") if a]
    seeds = [int(s) for s in args.seeds.split(",") if s]
    wanted = {s for s in args.scenarios.split(",") if s}
    probe_path = Path(args.probe)
    if not args.skip_probe or not probe_path.exists():
        scenarios = []
        for split, builder in corpus():
            sc = builder()
            if wanted and sc.id not in wanted:
                continue
            if args.split != "all" and split != args.split:
                continue
            scenarios.append(probe_scenario(split, builder, workdir))
        probe = {"scenarios": scenarios}
        probe_path.parent.mkdir(parents=True, exist_ok=True)
        probe_path.write_text(json.dumps(probe, indent=1))
    else:
        probe = json.loads(probe_path.read_text())

    results: list[dict[str, Any]] = []
    t0 = time.time()
    for split, builder in corpus():
        sc = builder()
        if wanted and sc.id not in wanted:
            continue
        if args.split != "all" and split != args.split:
            continue
        for arm in arms:
            for seed in seeds:
                rec = run_scenario(split, builder, arm, seed, workdir,
                                   phase="all",
                                   process_restart=not args.no_process_restart)
                results.append(rec)
        print(f"[{time.time() - t0:7.1f}s] {sc.id} done", flush=True)

    analyse(results, probe)
    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "config": {
            "train_budget": TRAIN_BUDGET, "test_budget": TEST_BUDGET,
            "arms": {n: {"label": ARMS[n].label, "memory": ARMS[n].cfg.memory,
                         "guidance": ARMS[n].cfg.guidance,
                         "knowledge": ARMS[n].cfg.knowledge,
                         "in_task_memory": ARMS[n].cfg.in_task_memory,
                         "corrected": ARMS[n].corrected} for n in arms},
            "seeds": seeds, "split": args.split,
            "contract_version": "2.2.0",
        },
        "summary": summarise(results),
        "per_scenario": per_scenario(results),
        "round1_equivalence": compare_with_round1(
            results, REPO / "research/results/learning_benchmark_results.json"),
        "bootstrap": [
            bootstrap(results, "corrected", "arion_harness", sp, m)
            for sp in ("seen", "held_out", "all") for m in ("verified", "attempts", "false_success")
        ] + [
            bootstrap(results, "corrected", "no_memory", sp, m)
            for sp in ("seen", "held_out", "all") for m in ("verified", "attempts", "false_success")
        ] + [
            bootstrap(results, "corrected", "validated_knowledge", sp, m)
            for sp in ("seen", "held_out", "all") for m in ("verified", "attempts", "false_success")
        ] + [
            bootstrap(results, "corrected_faithful", "arion_memory", sp, m)
            for sp in ("seen", "held_out", "all") for m in ("verified", "attempts", "false_success")
        ] + [
            bootstrap(results, "arion_harness", "no_memory", sp, m)
            for sp in ("seen", "held_out", "all") for m in ("verified", "attempts", "false_success")
        ] + [
            bootstrap(results, "validated_knowledge", "no_memory", sp, m)
            for sp in ("seen", "held_out", "all") for m in ("verified", "attempts", "false_success")
        ] + [
            bootstrap(results, "corrected_strict", "no_memory", sp, m)
            for sp in ("seen", "held_out", "all") for m in ("verified", "attempts", "false_success")
        ],
        "results": results,
    }
    out.write_text(json.dumps(payload, indent=1))
    print(f"wrote {out} ({out.stat().st_size} bytes) in {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
