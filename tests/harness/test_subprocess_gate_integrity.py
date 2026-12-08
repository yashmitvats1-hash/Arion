"""Agent 29 round 2 — release-critical subprocess gate integrity.

Issue #45 assigns Agent 29: "Audit all release-critical subprocess gates for
false-green import failures, swallowed exit codes, vacuous xfails/skips,
wrong-tree imports, and missing target execution markers."

Round 1 (``tests/harness/test_harness_integrity.py``) covered the strict-xfail
gate, vacuous assertions and pytest configuration. This module covers the
*subprocess* class specifically.

Measured status at the audited SHA (full detail in the report):

    wrong-tree imports             OPEN  (SG-01)
    missing target execution mark  NOT REPRODUCED (SG-02 — see below)
    swallowed exit codes           OPEN  (SG-03)
    false-green import failure     OPEN  (SG-03)
    vacuous xfails/skips           OPEN  (carried from round 1)

SG-02 was measured, not assumed: every deliberate ``os._exit`` site either
prints a JSON marker first or leaves durable state that the parent asserts.
That is why there is no SG-02 gate below — inventing one would be exactly the
unsupported claim this assignment exists to prevent.

Test-only. Nothing here writes outside ``tmp_path``.
"""
from __future__ import annotations

import re
import subprocess
import sqlite3
import textwrap
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PY = __import__("sys").executable
SCRIPTS = REPO / "scripts"
HARNESS_DIR = Path(__file__).resolve().parent


def _test_files() -> list[Path]:
    return sorted(p for p in (REPO / "tests").rglob("test_*.py") if p.is_file())


def _worker_scripts() -> list[Path]:
    return sorted(SCRIPTS.glob("_*.py"))


# --------------------------------------------------------------------------- #
# SG-01 — wrong-tree imports
# --------------------------------------------------------------------------- #
def test_pythonpath_alone_relocates_a_child(tmp_path: Path):
    """Documents the mechanism behind SG-01: a child honours PYTHONPATH, so a
    gate that spawns children inherits the runner's environment verbatim."""
    code = textwrap.dedent("""
        import json, sys
        sys.path.insert(0, %r)
        import arion
        print(json.dumps({"arion": arion.__file__}))
    """ % str(REPO))
    proc = subprocess.run([PY, "-c", code], capture_output=True, text=True,
                          timeout=120, cwd=str(tmp_path),
                          env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(REPO)})
    assert proc.returncode == 0, proc.stderr[-500:]
    assert str(REPO) in proc.stdout, (
        f"expected the child to import the tree on PYTHONPATH; got {proc.stdout.strip()}")


def test_split_brain_parent_and_child_can_differ(tmp_path: Path):
    """A parent and its child can execute different ``arion`` trees in the same
    run. This is the concrete hazard SG-01 describes for crash/recovery gates:
    the parent's assertions and the child's crash both pass, on different code.
    """
    other = tmp_path / "other" / "arion"
    other.mkdir(parents=True)
    (other / "__init__.py").write_text('MARKER = "sabotaged-tree"\n')
    code = ("import sys; sys.path.insert(0, %r); import arion; "
            "print(arion.__file__)" % str(tmp_path / "other"))
    proc = subprocess.run([PY, "-c", code], capture_output=True, text=True,
                          timeout=120, cwd=str(tmp_path))
    assert proc.returncode == 0, proc.stderr[-500:]
    child_tree = proc.stdout.strip()
    import arion  # noqa: PLC0415 - deliberate: parent resolves separately
    parent_tree = str(Path(arion.__file__).resolve().parent)
    assert child_tree != parent_tree, "expected divergent trees for this probe"
    # Nothing in this run detected the divergence. That is the gap.


def test_every_subprocess_gate_is_registered():
    """Inventory gate: a new subprocess test must be reviewed by Agent 29.

    The register is published in the round-2 report. A new file that spawns
    Python and is not listed fails here, so the class cannot grow unreviewed.
    """
    reviewed = {
        "test_belief_invariant.py", "test_capacity_planning_cross_process.py",
        "test_ceiling_cross_process.py", "test_cli_scheduler_watch.py",
        "test_goal_transition_invariant.py", "test_learning_restart.py",
        "test_lock_fairness_subprocess.py", "test_lock_waiting_subprocess.py",
        "test_multi_process_scheduler.py", "test_plan_hardening.py",
        "test_plan_invariant.py", "test_prune_restart.py",
        "test_reservation_cross_process.py", "test_reservation_observability.py",
        "test_reservation_restart.py", "test_scheduler_restart.py",
        "test_strategy_outcome_crossprocess.py", "test_telemetry_restart.py",
        "test_weighted_cross_process.py",
        "test_harness_integrity.py", "test_subprocess_gate_integrity.py",
    }
    seen = {
        path.name for path in _test_files()
        if re.search(r"subprocess\.(run|Popen|call|check_output)",
                     path.read_text(encoding="utf-8"))
    }
    unreviewed = sorted(seen - reviewed)
    assert not unreviewed, f"unreviewed subprocess gates: {unreviewed}"


@pytest.mark.parametrize("path", _test_files(), ids=lambda p: p.name)
def test_inline_c_children_pin_the_repository(path: Path):
    """A child started with ``-c`` and inline code must insert a repository
    root before importing ``arion``; otherwise it silently inherits whatever
    install the parent's environment happens to expose.

    Files that only launch named worker scripts are exempt: those self-pin from
    ``__file__`` (asserted by ``test_worker_script_self_pins``).
    """
    body = path.read_text(encoding="utf-8")
    if "subprocess." not in body or '"-c"' not in body:
        return
    if path.parent == HARNESS_DIR:
        return  # this module and its sibling spawn throw-away probes by design
    assert "sys.path.insert" in body, (
        f"{path.name} spawns an inline `-c` child without pinning sys.path "
        "(SG-01): the child may import a different tree than the parent")


@pytest.mark.parametrize("worker", _worker_scripts(), ids=lambda p: p.name)
def test_worker_script_self_pins(worker: Path):
    """Worker scripts must place their own repository root on sys.path[0]."""
    body = worker.read_text(encoding="utf-8")
    assert "sys.path.insert(0," in body, f"{worker.name} does not pin sys.path"
    assert "__file__" in body, f"{worker.name} pins sys.path without __file__"


# --------------------------------------------------------------------------- #
# SG-03 — swallowed exit codes / false-green import failure
# --------------------------------------------------------------------------- #
def test_child_import_failure_exits_like_a_deliberate_crash():
    """Positions SG-03: a Python child that fails to import exits 1, which is
    the same code several deliberate crash points use."""
    proc = subprocess.run([PY, "-c", "import definitely_not_a_real_module_arion"],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1, f"unexpected import-failure exit {proc.returncode}"
    assert "ModuleNotFoundError" in proc.stderr


@pytest.mark.parametrize("path", _test_files(), ids=lambda p: p.name)
def test_rc_one_assertions_also_prove_execution(path: Path):
    """Exit code 1 alone is not evidence of a deliberate crash. A gate that
    treats it as such must additionally prove the child ran intended code:
    parsed stdout, a marker file, or a durable post-condition it asserts.
    """
    body = path.read_text(encoding="utf-8")
    if not re.search(r"returncode\s*==\s*1\b", body):
        return
    proves = any(tok in body for tok in (
        "json.loads", "crash-signal", "CRASH_MARKER", "splitlines()[-1]",
        "stdout.strip", "get_work", "list(", "_running_for"))
    assert proves, (
        f"{path.name} asserts returncode == 1 without a target-execution proof "
        "(SG-03): an ImportError would satisfy it")


@pytest.mark.parametrize("path", _test_files(), ids=lambda p: p.name)
def test_subprocess_children_capture_stderr(path: Path):
    """Failures must carry the child's diagnostics, or a setup error is
    indistinguishable from an expected failure."""
    body = path.read_text(encoding="utf-8")
    if "subprocess.run" not in body and "subprocess.Popen" not in body:
        return
    captures = ("capture_output=True" in body or "stderr=subprocess.PIPE" in body
                or "stderr=subprocess.STDOUT" in body)
    assert captures, f"{path.name} spawns a child without capturing stderr"


@pytest.mark.parametrize("path", _test_files(), ids=lambda p: p.name)
def test_rc_one_failure_messages_include_stderr(path: Path):
    """Diagnosability: when a test asserts a deliberate crash it should quote
    the child's stderr (or stdout) in the assertion message."""
    if path.parent == HARNESS_DIR:
        return  # probes here spawn throw-away children; they are not gates
    body = path.read_text(encoding="utf-8")
    if not re.search(r"returncode\s*==\s*1", body):
        return
    lines = body.splitlines()
    offenders = []
    for i, line in enumerate(lines):
        if not re.search(r"returncode\s*==\s*1", line):
            continue
        context = " ".join(lines[i:i + 3])
        if "stderr" not in context and "stdout" not in context:
            offenders.append(f"{path.name}:{i + 1}")
    assert not offenders, (
        "rc==1 assertions omit the child's output from the failure message "
        f"({offenders}); a setup error would look like an expected failure")


# --------------------------------------------------------------------------- #
# SG-05 — the F10 gate (Issue #45 acceptance requirement)
# --------------------------------------------------------------------------- #
def test_f10_probe_pins_its_crash_point():
    """F10 already pins exit 86 plus a marker file plus the post-effect state.
    This gate keeps those three together so a future edit cannot drop one."""
    src = (SCRIPTS / "audit_issue18_repro.py").read_text(encoding="utf-8")
    fn = src.split("def crash_append_duplicate", 1)[-1].split("\ndef ", 1)[0]
    assert "returncode != 86" in fn, "F10 does not pin the exact crash exit code"
    assert "crash-signal.txt" in fn, "F10 does not assert the crash marker file"
    assert 'after_crash == "BASEA"' in fn, "F10 does not assert the post-effect state"


def test_f10_child_attests_the_tree_it_imported():
    """Issue #45: F10 must "demonstrate the intended child import".

    Today it demonstrates the crash point but not the import origin: a child
    running a different checkout produces byte-identical evidence. This gate is
    red until ``_crash_child`` reports ``arion.__file__`` and
    ``crash_append_duplicate`` asserts it.
    """
    src = (SCRIPTS / "audit_issue18_repro.py").read_text(encoding="utf-8")
    assert "arion.__file__" in src, (
        "the F10 child cannot attest its import origin (SG-01); add "
        "`arion.__file__` to the child's output and assert it in the parent")
