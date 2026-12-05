"""Agent 21 diagnostic: mixed required/optional plans - what each store says.

Drives one required step plus one OPTIONAL step (failing, or arriving already
skipped) through the real engine on a pinned candidate tree, then restarts and
dumps what the four stores agree or disagree about: the durable task row, the
completion event, the goal row, and memory (episode outcome + verification dict,
`prefer` guidance, achievability beliefs).

This is the probe that exposed the `task=failed` / `episode=completed`
contradiction: the scenario builders are imported from the Agent 21 probe module
by file path, so no `tests/conftest.py` can re-point `sys.path` at another tree.

Read-only. Usage:
  .venv/bin/python scripts/agent21_optional_outcome_dump.py <candidate-tree>
"""
import importlib.util, json, os, sys, tempfile
from pathlib import Path

def pin(p):
    r = str(Path(p).resolve())
    sys.path[:] = [e for e in sys.path if str(Path(e or ".").resolve()) != "/home/user/Arion"]
    if r in sys.path: sys.path.remove(r)
    sys.path.insert(0, r)
    for m in [m for m in sys.modules if m == "arion" or m.startswith("arion.")]: del sys.modules[m]

tree = sys.argv[1]; pin(tree)
import arion
spec = importlib.util.spec_from_file_location(
    "probe", os.environ.get("AGENT21_PROBE",
    "/home/user/Arion/tests/test_agent21_30_terminal_state_proposal.py"))
probe = importlib.util.module_from_spec(spec); spec.loader.exec_module(probe)

out = {"tree": tree, "arion": arion.__file__}
for outcome in ("optional_failure", "optional_skip"):
    for entry in ("run_goal",):
        with tempfile.TemporaryDirectory(prefix="agent21-opt-") as tmp:
            db, sandbox, goal_id, task_id, steps = probe._scenario(Path(tmp), outcome)
            probe._drive(db, sandbox, goal_id, task_id, entry, steps)
            row = probe._durable(db, sandbox, goal_id, task_id, steps)
            out[f"{outcome}/{entry}"] = {
                k: row[k] for k in ("task_status", "step_statuses", "step_attempts",
                                    "step_required", "step_errors", "goal_status",
                                    "goal_blockers", "episode_outcomes",
                                    "episode_verification", "prefer_guidance",
                                    "achievability_beliefs")
            } | {"event_kinds": row["event_kinds"],
                 "positive_episodes": [e.outcome for e in row["episode_full"]
                                       if e.outcome in ("completed", "recovered")],
                 "episode_task_ids": [e.task_id for e in row["episode_full"]],
                 "task_id": task_id}
print(json.dumps(out, indent=1, default=str))
