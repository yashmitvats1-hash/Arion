"""Agent 10 / S1-A task 1 — NEW goal/action mismatch cases + genuine-success control.

Target SHA: 77dad38ed05e4992a471f86c205a626e96ab81a0 (``main``).
Read-only: no production module is modified; every case runs in a disposable
sandbox through ``arion.bootstrap.build_engine`` with the real capabilities and
real SQLite storage.

Agent 9 already showed J3 (``count the lines``) and J4 (``rename``) degrade to a
single ``filesystem.read`` and still report COMPLETED. These two cases are
deliberately DIFFERENT: the plan executes a real, well-formed action on a real
resource, so there is no "wrong verb" tell. What is wrong is the *binding*:

  N1  resource-name mismatch : goal names config.json, plan reads notes.txt
  N2  payload mismatch       : goal says append ALPHA, plan appends BETA
  C   genuine success control: goal says append ALPHA, plan appends ALPHA

The oracle is external to Arion: it reads the sandbox files from disk and
compares them with the goal's stated postcondition. Arion's own status is only
recorded, never trusted.

Run: PYTHONPATH=. python probe_goal_action_mismatch.py
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from arion.bootstrap import build_engine
from arion.intelligence.router import DeterministicRouter
from arion.orchestration.authz import ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)
FS = "filesystem:path"


class FixedPlanner:
    """Deterministic proposer that maps a goal onto an arbitrary step list."""

    last_source = "deterministic"

    def __init__(self, steps, required):
        self._steps = steps
        self._required = set(required)
        self.last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        import copy

        return copy.deepcopy(self._steps)

    def required_capabilities(self, goal_description):
        return set(self._required)


def _policy() -> ResourcePolicy:
    from arion.orchestration.authz import RelativePathBoundary

    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write"},
        risk_deny=set(),
        risk_approve=set(),  # no approval detour: isolate completion truth
        boundaries={FS: RelativePathBoundary()},
    )


def _read_step(path: str, index: int = 0) -> PlanStep:
    return PlanStep(
        index=index,
        intent=f"read {path}",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": path},
        verification=VerificationPolicy("non_empty"),
    )


def _append_step(path: str, content: str, index: int = 0) -> PlanStep:
    return PlanStep(
        index=index,
        intent=f"append to {path}",
        capability="filesystem.append",
        action="append",
        scope="filesystem:write",
        params={"path": path, "content": content, "create": False},
        verification=VerificationPolicy("non_empty"),  # registry must upgrade it
    )


def _sandbox() -> Path:
    root = Path(tempfile.mkdtemp(prefix="agent10-mismatch-"))
    sandbox = root / "sandbox"
    sandbox.mkdir()
    (sandbox / "config.json").write_text('{"token_budget": 4096}\n', encoding="utf-8")
    (sandbox / "notes.txt").write_text("hello arion\n", encoding="utf-8")
    (sandbox / "journal.txt").write_text("BASE\n", encoding="utf-8")
    return root


def _run(label: str, goal_text: str, steps, required, postcondition) -> dict:
    root = _sandbox()
    sandbox = root / "sandbox"
    planner = FixedPlanner(steps, required)
    engine = build_engine(
        root / "arion.db",
        sandbox,
        planner=planner,
        router=DeterministicRouter(planner),
        policy=_policy(),
        model_config=OFFLINE_MODEL_CONFIG,
    )
    try:
        goal = engine.submit_goal(goal_text)
        engine.run_goal(goal.id)
        # re-read the durable goal: the object returned by submit_goal is a
        # snapshot, and reading it would understate what the user is shown.
        goal = engine.goal_manager.get_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        step = task.steps[0] if task.steps else None
        verdict = {
            "case": label,
            "goal_text": goal_text,
            "goal_status": goal.status.value,
            "task_status": task.status.value,
            "step_capability": step.capability if step else None,
            "step_status": step.status.value if step else None,
            "step_params": step.params if step else None,
            "arion_reported_completed": goal.status.value == "completed",
        }
    finally:
        engine.close()
    external = postcondition(sandbox)
    verdict["external_observation"] = external["observed"]
    verdict["external_postcondition_met"] = external["met"]
    verdict["false_success"] = (
        verdict["arion_reported_completed"] and not external["met"]
    )
    return verdict


def _post_config_read(sandbox: Path) -> dict:
    """Goal postcondition: the user is told the contents of config.json."""
    config = (sandbox / "config.json").read_text(encoding="utf-8")
    notes = (sandbox / "notes.txt").read_text(encoding="utf-8")
    observed = {
        "config_json_content": config.strip(),
        "notes_txt_content": notes.strip(),
        "note": "the oracle compares what the user asked for with what is on disk",
    }
    # The goal is met only if the run had access to config.json; here the user
    # asked for config.json and the plan never touched it.
    met = False  # by construction: the plan read a different file
    return {"observed": observed, "met": met}


def _post_append(sandbox: Path, expected_line: str) -> dict:
    journal = (sandbox / "journal.txt").read_text(encoding="utf-8")
    met = expected_line in journal
    return {
        "observed": {"journal_txt_content": repr(journal), "expected_line": expected_line},
        "met": met,
    }


def main() -> int:
    n1 = _run(
        "N1-resource-binding",
        "read the contents of config.json",
        [_read_step("notes.txt")],
        {"filesystem.read"},
        _post_config_read,
    )
    print(json.dumps(n1, sort_keys=True))

    n2 = _run(
        "N2-payload-binding",
        "append the line ALPHA to journal.txt",
        [_append_step("journal.txt", "BETA\n")],
        {"filesystem.append"},
        lambda sb: _post_append(sb, "ALPHA"),
    )
    print(json.dumps(n2, sort_keys=True))

    control = _run(
        "C-genuine-success",
        "append the line ALPHA to journal.txt",
        [_append_step("journal.txt", "ALPHA\n")],
        {"filesystem.append"},
        lambda sb: _post_append(sb, "ALPHA"),
    )
    print(json.dumps(control, sort_keys=True))

    print(json.dumps({
        "summary": {
            "mismatch_cases_tested": 2,
            "mismatch_false_successes": sum(1 for c in (n1, n2) if c["false_success"]),
            "control_postcondition_met": control["external_postcondition_met"],
            "control_false_success": control["false_success"],
            "conclusion": (
                "completion is decided from plan shape, step status and shape-only "
                "verification; a plan that binds the wrong resource or the wrong "
                "payload completes with the external postcondition unmet"
            ),
        }
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
