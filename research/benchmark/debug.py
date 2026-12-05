"""Verbose single-scenario runner used to audit the benchmark itself.

    .venv/bin/python -m research.benchmark.debug S08 proposed
"""

from __future__ import annotations

import sys
from pathlib import Path

from .agents import CONFIGS, Agent
from .harness import _policy
from .scenarios import ALL_SCENARIOS, TEST_BUDGET, TRAIN_BUDGET
from .world import World


def main() -> int:
    sid = sys.argv[1]
    name = sys.argv[2]
    cfg = CONFIGS[name]
    sc = next(b() for b in ALL_SCENARIOS if b().id == sid)
    world = World()
    sc.setup(world)
    workdir = Path("research/results/debug")
    workdir.mkdir(parents=True, exist_ok=True)
    db = workdir / f"{sid}_{name}.db"
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db) + suffix)
        if p.exists():
            p.unlink()
    agent = Agent(cfg, world, str(db), _policy(sc), sc.actions, mutating=sc.mutating)
    if cfg.memory and sc.seed_memory:
        sc.seed_memory(agent.memory)
    if cfg.knowledge and sc.seed_knowledge:
        sc.seed_knowledge(agent.knowledge)

    def show(tag, t, res):
        print(f"  [{tag}] goal={t.goal!r} ctx={t.context} attempts={res['attempts']} "
              f"status={res['system_status']} verdict={res['verdict']}")
        for s in res["all_steps"]:
            g = [x.get("category") for x in (s.get("guidance") or [])]
            print(f"      {s['kind']:<5} {s['action']:<8} {str(s['target']):<12} "
                  f"arg={s['arg']!r:<10} status={s['status']:<9} verdict={s['verdict']} "
                  f"err={(s['error'] or '')[:40]!r} guidance={g}")

    print(f"=== {sid} {name} : {sc.title}")
    for t in sc.train(world):
        res = agent.run_task(t, TRAIN_BUDGET)
        show("train", t, res)
    if sc.before_test:
        sc.before_test(world)
        agent.observe_world()
    if agent.knowledge is not None:
        print("  -- knowledge after training")
        for c in sorted(agent.knowledge.all_claims(), key=lambda c: c.key):
            print(f"      {c.key:<52} status={c.status.value:<18} conf={c.confidence:.2f} "
                  f"cond={c.condition} ctx={c.context} ev={len(c.evidence)} retests={c.retests}")
    for t in sc.test(world):
        res = agent.run_task(t, TEST_BUDGET)
        show("test", t, res)
        print("      oracle:", bool(t.postcondition(world)))
    if agent.knowledge is not None:
        print("  -- knowledge after test")
        for c in sorted(agent.knowledge.all_claims(), key=lambda c: c.key):
            print(f"      {c.key:<52} status={c.status.value:<18} conf={c.confidence:.2f} "
                  f"cond={c.condition} ctx={c.context} ev={len(c.evidence)} retests={c.retests}")
    agent.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
