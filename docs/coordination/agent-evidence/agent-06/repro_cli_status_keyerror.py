"""Reproducer: `arion status` crashes on a canonical step status.

The CLI status printer was written for four labels (pending/running/succeeded/
failed).  The engine's canonical vocabulary has nine.  Any task whose step is
skipped / denied / not_run / unverifiable / in_doubt made `_print_task` raise
KeyError.

Run from the ROOT of the checkout to test (the tree under test is the cwd,
not the directory this file lives in):
    cd <checkout> && python <path-to-this-file>
Exit 0 = the printer handles every status (fixed); exit 1 = it crashed (defect).
"""
import os
import sys

sys.path.insert(0, os.getcwd())

from arion.interfaces.cli import _print_task  # noqa: E402
from arion.state.models import (  # noqa: E402
    PlanStep, StepStatus, Task, TaskStatus, VerificationPolicy,
)


class _Storage:
    def __init__(self, task):
        self._task = task

    def load_task(self, task_id):
        return self._task if task_id == self._task.id else None


class _Engine:
    def __init__(self, task):
        self.storage = _Storage(task)


def main() -> int:
    steps = [
        PlanStep(index=i, intent=f"step {i}", capability="filesystem.read",
                 action="read", scope="filesystem:read", params={"path": "x"},
                 verification=VerificationPolicy("non_empty"), status=status)
        for i, status in enumerate(StepStatus)
    ]
    task = Task(id="task_all_statuses", goal_id=None, description="every status",
                steps=steps, status=TaskStatus.FAILED)
    try:
        _print_task(_Engine(task), task.id)
    except KeyError as exc:
        print(f"DEFECT: status printer raised KeyError({exc!r})")
        return 1
    print("OK: every canonical step status printed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
