"""F10 child-import attestation: positive and negative controls.

Issue #61 exit criterion 4 and Agent 29 SG-01/SG-05: the F10 crash child must
prove that it imported the intended source tree and that it reached the
intended crash point.  A child that imported a foreign checkout, or that never
got as far as importing ``arion`` at all, must fail the gate - never pass it.

The defect these controls pin (measured on the canonical base ``d03f4b0`` and
on the Agent 6 port tip ``c850715`` before this file existed): under a plain
``pytest`` run with ``PYTHONPATH`` unset, the crash child could not import
``arion`` at all, exited 1, and the probe returned ``reproduced: false`` - which
the ordinary F10 gate read as a pass.  The gate was green without ever
executing the candidate's crash path.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import arion
from scripts import audit_issue18_repro as repro
from tests import test_issue18_audit_regressions as issue18

REPO = Path(__file__).resolve().parent.parent


def _work(tmp_path: Path) -> Path:
    root = tmp_path / "work"
    (root / "sandbox").mkdir(parents=True)
    return root


def test_f10_child_attests_the_intended_tree_and_reaches_the_crash_point(tmp_path, monkeypatch):
    """Positive control, with PYTHONPATH unset (Appendix E step 2 acceptance)."""
    monkeypatch.delenv("PYTHONPATH", raising=False)
    root = _work(tmp_path)

    result = repro.crash_append_duplicate(root)

    attested = Path((root / "child-import.txt").read_text(encoding="utf-8").strip()).resolve()
    assert attested == Path(arion.__file__).resolve()
    assert result["child_returncode"] == 86
    assert (root / "crash-signal.txt").exists()
    # the product result: the hard crash is fenced, nothing is appended twice
    assert result["after_crash"] == "BASEA"
    assert result["after_restart"] == "BASEA"
    assert result["reproduced"] is False


def test_f10_standalone_script_run_reaches_the_crash_point(tmp_path):
    """The same probe, run as a script from another directory (documented usage).

    ``PYTHONPATH`` names the checkout, as the script's own docstring requires;
    the crash child must still report the intended crash point.
    """
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONPATH"] = str(REPO)
    out = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "audit_issue18_repro.py"),
         "--case", "crash_append_duplicate"],
        capture_output=True, text=True, timeout=180, cwd=str(tmp_path), env=env,
    )
    row = json.loads([ln for ln in out.stdout.splitlines() if ln.startswith("{")][-1])
    assert row["case"] == "crash_append_duplicate"
    assert row["child_returncode"] == 86
    assert row["after_crash"] == "BASEA"
    assert row["after_restart"] == "BASEA"
    assert row["reproduced"] is False
    # the script's own convention: exit 1 when a case no longer reproduces the
    # baseline defect (see scripts/audit_issue18_repro.py::main)
    assert out.returncode == 1, out.stdout[-2000:] + out.stderr[-2000:]


def test_f10_standalone_script_that_cannot_import_fails_loudly(tmp_path):
    """A standalone run that cannot import the candidate must not print a verdict."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    out = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "audit_issue18_repro.py"),
         "--case", "crash_append_duplicate"],
        capture_output=True, text=True, timeout=180, cwd=str(tmp_path), env=env,
    )
    assert out.returncode != 0
    assert "reproduced" not in out.stdout


def _foreign_checkout(tmp_path: Path) -> Path:
    """A second copy of the package that a child can be tricked into importing."""
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    shutil.copytree(REPO / "arion", foreign / "arion")
    # ``site`` imports this before the script runs; it forces the foreign tree
    # to win the import race, which is what an editable install or a stale
    # PYTHONPATH entry does in practice.
    (foreign / "sitecustomize.py").write_text(
        "import sys, pathlib\n"
        "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))\n"
        "import arion\n",
        encoding="utf-8",
    )
    return foreign


def test_f10_foreign_tree_child_fails_the_probe(tmp_path, monkeypatch):
    """Negative control: a child that imported another checkout fails the gate."""
    foreign = _foreign_checkout(tmp_path)
    monkeypatch.setenv("PYTHONPATH", str(foreign))
    root = _work(tmp_path)

    with pytest.raises(RuntimeError) as exc:
        repro.crash_append_duplicate(root)

    message = str(exc.value)
    assert "imported another tree" in message
    assert str(foreign) in message
    # the foreign child really ran: it left its own attestation behind
    attested = Path((root / "child-import.txt").read_text(encoding="utf-8").strip()).resolve()
    assert str(attested).startswith(str(foreign))


def test_f10_foreign_tree_child_fails_the_issue18_gate(tmp_path, monkeypatch):
    """The ordinary Issue #18 gate test fails (not passes, not xfails) on it."""
    foreign = _foreign_checkout(tmp_path)
    monkeypatch.setenv("PYTHONPATH", str(foreign))
    root = _work(tmp_path)

    with pytest.raises(BaseException) as exc:  # pytest.fail raises Failed (BaseException)
        issue18._run_probe(repro.crash_append_duplicate, "F10", root)
    assert type(exc.value).__name__ == "Failed"
    assert "probe did not execute to completion" in str(exc.value)


def test_f10_import_failure_fails_the_probe(tmp_path, monkeypatch):
    """A child that never imported ``arion`` (setup failure) fails the gate."""
    root = _work(tmp_path)

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args, returncode=1, stdout="",
            stderr="ModuleNotFoundError: No module named 'arion'\n",
        )

    monkeypatch.setattr(repro.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError) as exc:
        repro.crash_append_duplicate(root)
    assert "did not attest its import" in str(exc.value)


def test_f10_child_that_misses_the_crash_point_fails_the_probe(tmp_path, monkeypatch):
    """A child that imported the right tree but did not die at the crash point fails."""
    root = _work(tmp_path)

    def fake_run(*args, **kwargs):
        (root / "child-import.txt").write_text(
            str(Path(arion.__file__).resolve()), encoding="utf-8"
        )
        return subprocess.CompletedProcess(args=args, returncode=1, stdout="", stderr="boom\n")

    monkeypatch.setattr(repro.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError) as exc:
        repro.crash_append_duplicate(root)
    assert "did not reach the intended crash point" in str(exc.value)
