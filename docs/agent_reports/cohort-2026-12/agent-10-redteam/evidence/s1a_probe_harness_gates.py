"""Agent 10 / S1-A tasks 2 + 3 — harness gates: false skip and false green.

Target SHA: 77dad38ed05e4992a471f86c205a626e96ab81a0 (``main``).
No test file is edited; each shipped gate's setup and assertion are REPLICATED
in a scratch directory, and each probe carries the negative control the gate
lacks.

TASK 2 — tests/test_capabilities.py::test_escape_via_symlink_blocked
  a. Reproduce the skip: tests/conftest.py:68 already created `escape.txt`, so
     the test's own `symlink_to` raises FileExistsError (an OSError) and the
     shipped handler skips with "symlinks not supported on this platform".
  b. Deliberately vulnerable control: a read capability that trusts the path
     and returns the symlink target's content. The INTENDED assertion
     (`pytest.raises(CapabilityError)`) fails against it — proving the gate
     would catch a real regression if it ever ran.
  c. Positive control: the shipped capability raises, so the assertion passes.

TASK 3 — tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only
  Three children are started with an explicit functional marker (an event
  appended AFTER startup that must appear on the child's stdout):
    child A  real CLI                      -> must print the marker
    child B  process that exits early (7)  -> cannot print the marker
    child C  module that does not import   -> cannot print the marker
  For each child the shipped verdict (invariants unchanged) and the correct
  verdict (child proved functional) are reported side by side.

Run: PYTHONPATH=. python s1a_probe_harness_gates.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityError
from arion.state.models import StepStatus


# --------------------------------------------------------------------------- #
# Task 2 — symlink containment gate
# --------------------------------------------------------------------------- #

class VulnerableReadCapability:
    """Deliberately vulnerable control: no containment, follows the symlink."""

    name = "filesystem.read"
    description = "vulnerable control (probe only)"
    actions = FilesystemReadCapability.actions

    def __init__(self, sandbox_root: Path):
        self.sandbox_root = Path(sandbox_root)

    def execute(self, action: str, params: dict) -> dict:
        if action != "read":
            raise CapabilityError(f"unknown action {action!r}")
        target = self.sandbox_root / str(params.get("path", ""))
        # VULNERABILITY: no realpath containment check, no symlink rejection.
        content = target.read_text(encoding="utf-8")
        return {"path": params.get("path"), "content": content, "size": len(content)}


def _assertion_outcome(capability) -> str:
    """Exactly the shipped assertion, applied to an arbitrary capability."""
    try:
        capability.execute("read", {"path": "escape.txt"})
    except CapabilityError:
        return "PASS (containment raised)"
    return "FAIL (escaped the sandbox: no CapabilityError)"


def task2() -> dict:
    root = Path(tempfile.mkdtemp(prefix="agent10-symlink-gate-"))
    sandbox = root / "repo"
    sandbox.mkdir()
    outside = root / "outside.txt"
    outside.write_text("SECRET-OUTSIDE-CONTENT", encoding="utf-8")

    fixture_error = None
    try:  # tests/conftest.py `sandbox` fixture
        (sandbox / "escape.txt").symlink_to(outside)
    except OSError as exc:
        fixture_error = f"{type(exc).__name__}: {exc}"

    shipped_gate = "ASSERTION_EXECUTED"
    skip_reason = None
    try:  # tests/test_capabilities.py body
        (sandbox / "escape.txt").symlink_to(outside)
    except OSError as exc:
        shipped_gate = "SKIPPED"
        skip_reason = f"{type(exc).__name__}: {exc}"

    vulnerable_verdict = _assertion_outcome(VulnerableReadCapability(sandbox))
    correct_verdict = _assertion_outcome(FilesystemReadCapability(sandbox))

    return {
        "task": "2-symlink-false-skip",
        "shipped_gate_outcome": shipped_gate,
        "shipped_skip_reason": skip_reason,
        "fixture_created_the_colliding_path": (sandbox / "escape.txt").is_symlink(),
        "intended_assertion_vs_vulnerable_control": vulnerable_verdict,
        "intended_assertion_vs_shipped_capability": correct_verdict,
        "verdict": (
            "the shipped gate cannot distinguish a containment regression from "
            "a working capability, because it never executes the assertion"
        ),
    }


# --------------------------------------------------------------------------- #
# Task 3 — CLI watch gate
# --------------------------------------------------------------------------- #

def _watch_child(label: str, argv: list[str]) -> dict:
    from tests.test_cross_goal_concurrency import TwoStepPlanner, _env, _read_step
    from arion.observability.events import AuditEvent

    tmp = Path(tempfile.mkdtemp(prefix=f"agent10-watch-{label}-"))
    env = _env(tmp, TwoStepPlanner(lambda d: [_read_step("a.txt")]),
               max_concurrency=1, db_name="cli.db")
    storage = env.engine.storage
    storage_db = str(storage.db_path)

    child = subprocess.Popen(
        [sys.executable, *argv, "--db", storage_db],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(Path.cwd()),
    )
    lines: list[str] = []
    errors: list[str] = []

    def _pump(stream, sink, limit=40):
        for line in stream:
            sink.append(line.rstrip("\n"))
            if len(sink) >= limit:
                break

    t_out = threading.Thread(target=_pump, args=(child.stdout, lines), daemon=True)
    t_err = threading.Thread(target=_pump, args=(child.stderr, errors), daemon=True)
    t_out.start(); t_err.start()

    time.sleep(0.8)  # let the child reach its polling loop
    marker = f"marker-{label}-sw-1"
    storage.append_scheduler_event(AuditEvent(
        kind="work.claimed", ts="2026-01-01T00:00:00+00:00",
        detail={"scheduler_id": "s-1", "worker_id": "w-1", "goal_id": "g-1",
                "work_id": marker, "step_index": 0}))
    # Snapshot AFTER the marker write: the shipped invariant is "the CHILD
    # caused no change", so the probe's own seeding must not be counted.
    before = {
        "events": storage.scheduler_event_count(),
        "instances": storage._conn.execute(
            "SELECT COUNT(*) FROM scheduler_instances").fetchone()[0],
    }
    saw_marker_stdout = False
    deadline = time.time() + 4.0
    while time.time() < deadline:
        if any(marker in line for line in lines):
            saw_marker_stdout = True
            break
        if child.poll() is not None and not lines:
            break
        time.sleep(0.1)
    still_running = child.poll() is None
    if still_running:
        child.terminate()
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:  # pragma: no cover
        child.kill(); child.wait(timeout=10)
    t_out.join(timeout=2); t_err.join(timeout=2)
    returncode = child.returncode

    after = {
        "events": storage.scheduler_event_count(),
        "instances": storage._conn.execute(
            "SELECT COUNT(*) FROM scheduler_instances").fetchone()[0],
    }
    storage.close()

    functional = saw_marker_stdout and still_running
    shipped_verdict = "PASS" if after == before else "FAIL"
    return {
        "task": "3-cli-watch-false-green",
        "child": label,
        "child_returncode": returncode,
        "child_was_running_at_marker_time": still_running,
        "marker_observed_on_child_stdout": saw_marker_stdout,
        "child_stderr_head": errors[:2],
        "child_proved_functional": functional,
        "shipped_assertion_verdict": shipped_verdict,
        "correct_verdict": "PASS" if functional else "FAIL (child never became functional)",
        "shipped_gate_is_false_green": (not functional) and shipped_verdict == "PASS",
    }


def task3() -> list[dict]:
    real = _watch_child(
        "A-real-cli",
        ["-m", "arion.interfaces.cli", "scheduler", "watch", "--follow"],
    )
    early_exit = _watch_child("B-early-exit", ["-c", "import sys; sys.exit(7)"])
    missing = _watch_child(
        "C-missing-module",
        ["-m", "arion.interfaces.cli_NONEXISTENT", "scheduler", "watch", "--follow"],
    )
    return [real, early_exit, missing]


def main() -> int:
    print(json.dumps(task2(), sort_keys=True))
    for row in task3():
        print(json.dumps(row, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
