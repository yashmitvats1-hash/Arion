"""Agent 2 — F10 child-import / setup-error demonstration (read-only; no file is edited).

``crash_append_duplicate`` runs a child interpreter and, when the child does not exit with
code 86 or leaves no ``crash-signal.txt``, returns

    {"reproduced": False, "child_returncode": ..., "child_stdout": ..., "child_stderr": ...}

The gate body is ``assert not result.get("reproduced")``, so every child setup failure -
import error, wrong-tree import, crash point not reached - is reported as a PASS.
Issue #45: "subprocess import/setup failure is an error, never evidence that a defect did
not reproduce"; acceptance: "F10 subprocess tests prove intended child import and crash
point and setup errors fail the gate".

Run:
    PYTHONPATH=<tree> python -m pytest agent02_f10_child_setup_demo.py -o addopts= -rs
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import pytest

from scripts import audit_issue18_repro as repro


def _root() -> Path:
    td = tempfile.mkdtemp(prefix="a02-f10-")
    root = Path(td)
    (root / "sandbox").mkdir()
    return root


def _gate_body(result: dict) -> None:
    """The body of ``test_issue18_fixed_invariant`` (gate file lines 67-72)."""
    if result.get("skipped"):
        pytest.skip(result["skipped"])
    assert not result.get("reproduced"), result


def test_control_child_imports_and_crashes_at_the_intended_point() -> None:
    r = repro.crash_append_duplicate(_root())
    assert r["child_returncode"] == 86, r          # only set when crash-signal.txt exists too
    assert r["after_crash"] == "BASEA", r
    assert r["after_restart"] == "BASEA", r
    assert r["reproduced"] is False, r
    _gate_body(r)                                   # legitimate PASS


@pytest.mark.parametrize("returncode,stderr", [
    (1, "ModuleNotFoundError: No module named 'arion'\n"),
    (1, "AssertionError: child should have exited inside capability\n"),
    (0, ""),
    (2, "SyntaxError: invalid syntax\n"),
])
def test_child_setup_failure_is_reported_as_a_gate_pass(monkeypatch, returncode, stderr) -> None:
    def fake_run(*args, **kwargs):  # noqa: ANN002, ANN003
        return subprocess.CompletedProcess(args=args[0] if args else [], returncode=returncode,
                                           stdout="", stderr=stderr)

    monkeypatch.setattr(repro.subprocess, "run", fake_run)
    r = repro.crash_append_duplicate(_root())
    assert r["reproduced"] is False
    assert r["child_returncode"] == returncode
    assert r["child_stderr"] == stderr
    _gate_body(r)  # no exception: the gate reports PASSED for every child failure above


def test_gate_would_fail_only_if_the_duplicate_append_actually_happened() -> None:
    """What the gate does detect: the real duplicate (kept as the positive direction)."""
    with pytest.raises(AssertionError):
        _gate_body({"reproduced": True, "after_restart": "BASEAA"})
