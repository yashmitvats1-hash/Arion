"""Agent 21 (issue #78, round 5): repeated `run_goal` with CORRECT invocation accounting.

WHY THIS SCRIPT EXISTS NEXT TO `agent21_terminal_state_series.py`
----------------------------------------------------------------
The round-4 series harness has two labelling defects, found while re-measuring
the frozen pin ``5c505a413de867d485a53ad8d66da5bd097cb9c2``:

1. ``probe._drive(...)`` performs ONE ``run_goal`` invocation, and the series loop
   then numbers its own invocations from ``call: 1``. Every round-4 series call
   number is therefore one higher than the true invocation count: what round 4
   published as "call 1" was the second ``run_goal``.
2. ``out[...]["after_drive"]`` is built AFTER the series loop completes, so the
   key labelled "after the drive" actually holds the state after ``calls``
   invocations.

The round-4 script is committed evidence and is deliberately left byte-identical;
this successor corrects the accounting instead of rewriting history. It numbers
invocations from 1 (the first ``run_goal``), snapshots the durable state after
EVERY invocation, and never reuses a label for two different states.

Each invocation builds a FRESH engine over the same SQLite database, so nothing is
carried in process memory: this measures durable convergence (or the lack of it)
and whether repeated invocations manufacture tasks and episodes. Every series is
BOUNDED (issue #78: repeated-call series must have a declared bound).

Read-only. Usage:
  .venv/bin/python scripts/agent21_r5_invocation_series.py <pinned-tree> [calls] [outcomes]
  # e.g. ... /tmp/agent21-frozen 9
  #      ... /tmp/agent21-frozen 5 optional_failure,optional_skip
Environment:
  AGENT21_PROBE  path of the 64-probe module to load by file path (default:
                 <repo>/tests/test_agent21_30_terminal_state_proposal.py)
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path


def pin(tree: str) -> None:
    """Import `arion` from TREE only - never from this checkout (the conftest trap)."""
    resolved = str(Path(tree).resolve())
    sys.path[:] = [e for e in sys.path
                   if str(Path(e or ".").resolve()) != "/home/user/Arion"]
    if resolved in sys.path:
        sys.path.remove(resolved)
    sys.path.insert(0, resolved)
    for name in [m for m in sys.modules if m == "arion" or m.startswith("arion.")]:
        del sys.modules[name]


DEFAULT_OUTCOMES = ("skip", "failure", "denial", "unverifiable")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    tree = argv[1]
    calls = int(argv[2]) if len(argv) > 2 else 4
    outcomes = tuple(argv[3].split(",")) if len(argv) > 3 else DEFAULT_OUTCOMES
    pin(tree)
    import arion  # noqa: E402  (imported AFTER the path pin)

    probe_path = os.environ.get(
        "AGENT21_PROBE",
        "/home/user/Arion/tests/test_agent21_30_terminal_state_proposal.py")
    spec = importlib.util.spec_from_file_location("probe", probe_path)
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)

    out = {
        "tree": tree,
        "arion": arion.__file__,
        "probe_module": probe_path,
        "calls": calls,
        "accounting": "invocation 1 is the FIRST run_goal; a durable snapshot is "
                      "taken after every invocation, before the next one",
        "scenarios": {},
    }
    for outcome in outcomes:
        with tempfile.TemporaryDirectory(prefix="agent21-r5-series-") as tmp:
            root = Path(tmp)
            db, sandbox, goal_id, task_id, steps = probe._scenario(root, outcome)
            invocations = []
            for index in range(1, calls + 1):
                with probe._reopen(db, sandbox, steps) as engine:
                    returned = engine.run_goal(goal_id).status.value
                    result, goal = engine.goal_manager.evaluate(goal_id)
                    tasks = engine.goal_manager.task_history(goal_id)
                    returned_view = {
                        "returned": returned,
                        "next_action": getattr(result, "next_action", None),
                        "reason": (getattr(result, "evidence", None) or {}).get("reason"),
                        "evaluate_goal_status": goal.status_value if goal is not None else None,
                        "evaluate_goal_blockers":
                            [b.get("key") or b.get("type") for b in (goal.blockers or [])]
                            if goal is not None else [],
                        "task_count": len(tasks),
                        "task_statuses": [t.status.value for t in tasks],
                    }
                # durable read AFTER this invocation and BEFORE the next one
                durable = probe._durable(db, sandbox, goal_id, task_id, steps)
                invocations.append({
                    "invocation": index,
                    "view": returned_view,
                    "durable": {k: durable[k] for k in (
                        "task_status", "step_statuses", "step_attempts",
                        "goal_status", "goal_blockers", "event_kinds",
                        "episode_outcomes")},
                })
            out["scenarios"][outcome] = {
                "after_first_call": invocations[0]["durable"],
                "invocations": invocations,
            }
    print(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
