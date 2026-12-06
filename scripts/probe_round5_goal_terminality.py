"""Round 5 / Agent 6 probe: repeated run_goal on a goal whose required work is
refused, plus the goal-level denial blocker question (Fresh-04, Agent 21 D5/D6).

Run from the repository root:

    PYTHONPATH=. python3 scripts/probe_round5_goal_terminality.py [--calls 5]
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from arion.bootstrap import build_engine
from arion.orchestration.authz import ResourcePolicy


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--calls", type=int, default=5)
    args = parser.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="r5-term-"))
    sandbox = tmp / "repo"
    sandbox.mkdir()
    (sandbox / "README.md").write_text("hello\n", encoding="utf-8")
    db = tmp / "arion.db"

    engine = build_engine(
        db_path=str(db),
        sandbox_root=str(sandbox),
        # deny every filesystem scope: the required read can never be granted
        policy=ResourcePolicy(allowed_scopes=set(), boundaries={}),
    )
    goal = engine.submit_goal("read README.md")

    rows = []
    for index in range(args.calls):
        result = engine.run_goal(goal.id)
        history = engine.goal_manager.task_history(goal.id)
        rows.append({
            "call": index,
            "returned_status": result.status.value,
            "durable_status": engine.goal_manager.get_goal(goal.id).status.value,
            "blockers": [b.get("type") or b.get("key") for b in (result.blockers or [])],
            "tasks_created": len(history),
            "task_statuses": [t.status.value for t in history],
            "step_statuses": [[s.status.value for s in t.steps] for t in history],
        })

    event_kinds = sorted({e.kind for e in engine.storage.list_events()})
    print(json.dumps({
        "probe": "R5-goal-terminality",
        "policy": "allowed_scopes = {} (everything denied)",
        "goal": goal.id,
        "calls": rows,
        "denial_events": [k for k in event_kinds
                          if "denied" in k or "approval" in k],
    }, indent=2, default=str))

    durable = rows[-1]["durable_status"]
    growth = [r["tasks_created"] for r in rows]
    unbounded = growth[-1] != growth[-2] or growth[-1] > 2
    active_at_end = durable == "active"
    defect = unbounded or active_at_end
    print(
        "\nRESULT: tasks_created=%d terminal_goal=%s unbounded_task_growth=%s "
        "goal_active_at_end=%s defect=%s"
        % (growth[-1], not active_at_end, unbounded, active_at_end, defect),
        file=sys.stderr,
    )
    engine.shutdown()
    return 1 if defect else 0


if __name__ == "__main__":
    raise SystemExit(main())
