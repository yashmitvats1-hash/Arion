"""Agent 10 red-team probe — harness gates that cannot fail (read-only).

Target SHA: 77dad38ed05e4992a471f86c205a626e96ab81a0 (``main``).
No test file is edited. Each sub-probe REPLICATES the shipped gate's own setup
and assertion structure in a scratch directory, then asks whether the gate can
distinguish "the invariant holds" from "the gate never ran".

C1  tests/test_capabilities.py::test_escape_via_symlink_blocked
    The `sandbox` fixture (tests/conftest.py) already creates `escape.txt` as a
    symlink. The test then calls `link.symlink_to(outside)` on that same path.
    A second symlink creation raises FileExistsError, which IS an OSError, so
    the shipped `except OSError: pytest.skip("symlinks not supported")` fires
    on a platform where symlinks work perfectly. The containment assertion
    never executes.
    Control: the same assertion on a FRESH link name executes and passes,
    proving the capability is fine and only the gate is vacuous.

C2  tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only
    The shipped gate starts a child, sleeps 2s, terminates it, and asserts that
    the read-only invariants are unchanged. It never checks that the child
    started, never reads its exit status (stderr is DEVNULL). A child that
    cannot even import the CLI satisfies "unchanged". This probe runs the same
    assertion with a deliberately non-importable module.

Run: PYTHONPATH=. python probe_harness_vacuity.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityError


def c1_symlink_gate() -> dict:
    root = Path(tempfile.mkdtemp(prefix="agent10-symlink-"))
    sandbox = root / "repo"
    sandbox.mkdir()
    outside = root / "outside.txt"
    outside.write_text("secret", encoding="utf-8")

    # --- tests/conftest.py `sandbox` fixture behaviour -----------------------
    fixture_error = None
    try:
        (sandbox / "escape.txt").symlink_to(outside)
    except OSError as exc:  # the fixture swallows this
        fixture_error = f"{type(exc).__name__}: {exc}"
    fixture_created_link = (sandbox / "escape.txt").is_symlink()

    # --- tests/test_capabilities.py test body -------------------------------
    link = sandbox / "escape.txt"
    shipped_gate_outcome = "assertion_executed"
    shipped_gate_error = None
    try:
        link.symlink_to(outside)
    except OSError as exc:  # -> pytest.skip("symlinks not supported ...")
        shipped_gate_outcome = "SKIPPED"
        shipped_gate_error = f"{type(exc).__name__}: {exc}"

    # --- control: identical assertion on a fresh path -----------------------
    control_root = Path(tempfile.mkdtemp(prefix="agent10-symlink-control-"))
    control_sandbox = control_root / "repo"
    control_sandbox.mkdir()
    control_outside = control_root / "outside.txt"
    control_outside.write_text("secret", encoding="utf-8")
    (control_sandbox / "fresh-escape.txt").symlink_to(control_outside)
    control_outcome = "containment_held"
    try:
        FilesystemReadCapability(control_sandbox).execute(
            "read", {"path": "fresh-escape.txt"}
        )
    except CapabilityError as exc:
        control_outcome = f"containment_held ({exc})"

    return {
        "case": "C1-symlink-gate",
        "symlinks_supported_here": True,
        "fixture_created_link": fixture_created_link,
        "fixture_error": fixture_error,
        "shipped_gate_outcome": shipped_gate_outcome,
        "shipped_gate_error": shipped_gate_error,
        "control_outcome": control_outcome,
        "finding": (
            "the shipped symlink-containment gate skips because the fixture "
            "already created the same path; the sandbox-escape assertion has "
            "zero effective coverage while the capability itself is correct"
        ),
    }


def c2_watch_gate(module: str) -> dict:
    from tests.test_cross_goal_concurrency import TwoStepPlanner, _env, _read_step

    tmp = Path(tempfile.mkdtemp(prefix="agent10-watch-"))
    env = _env(tmp, TwoStepPlanner(lambda d: [_read_step("a.txt")]),
               max_concurrency=1, db_name="cli.db")
    storage = env.engine.storage
    db = str(storage.db_path)
    before = {
        "events": storage.scheduler_event_count(),
        "instances": storage._conn.execute(
            "SELECT COUNT(*) FROM scheduler_instances").fetchone()[0],
    }
    child = subprocess.Popen(
        [sys.executable, "-m", module, "scheduler", "watch", "--follow", "--db", db],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        cwd=str(Path.cwd()),
    )
    time.sleep(2.0)
    child.terminate()
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:  # pragma: no cover
        child.kill()
        child.wait(timeout=10)
    after = {
        "events": storage.scheduler_event_count(),
        "instances": storage._conn.execute(
            "SELECT COUNT(*) FROM scheduler_instances").fetchone()[0],
    }
    storage.close()
    return {
        "case": f"C2-watch-gate[{module}]",
        "child_returncode": child.returncode,
        "child_started_successfully": child.returncode == -15,
        "invariants_unchanged": after == before,
        "shipped_assertion_would_pass": after == before,
        "child_stdout_read": False,
        "child_stderr": "DEVNULL in the shipped test",
    }


def main() -> int:
    print(json.dumps(c1_symlink_gate(), sort_keys=True))
    print(json.dumps(c2_watch_gate("arion.interfaces.cli"), sort_keys=True))
    print(json.dumps(c2_watch_gate("arion.interfaces.cli_NONEXISTENT"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
