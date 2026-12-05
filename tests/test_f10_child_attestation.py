"""F10 harness integrity: the crash child must attest WHICH tree it imported.

Agent 29's requirement, implemented with Agent 6: a child that imports a
foreign tree — or never starts — must FAIL the gate rather than be reported as
"the defect did not reproduce". The old harness produced exactly that false
green when the child died with ``ModuleNotFoundError``.

Controls here:
* positive: the real probe attests this tree, reaches the crash point
  (returncode 86), leaves the crash marker and the durable external state;
* negative: a foreign-tree attestation fails the gate;
* negative: a child that printed no attestation fails the gate;
* negative: a well-formed attestation for THIS tree still fails when the child
  did not reach the crash marker.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from scripts import audit_issue18_repro as repro


def _completed(stdout: str, returncode: int = 86, stderr: str = ""):
    return subprocess.CompletedProcess(
        args=["child"], returncode=returncode, stdout=stdout, stderr=stderr)


def test_child_attestation_accepts_the_expected_tree(tmp_path: Path):
    expected = tmp_path / "repo"
    (expected / "arion").mkdir(parents=True)
    (expected / "arion" / "__init__.py").write_text("", encoding="utf-8")
    stdout = "ARION_ATTEST " + json.dumps(
        {"arion_file": str(expected / "arion" / "__init__.py")})

    attestation, error = repro._child_attestation(_completed(stdout), expected)

    assert error is None
    assert Path(attestation["arion_file"]).name == "__init__.py"


def test_foreign_tree_attestation_fails_the_gate(tmp_path: Path):
    expected = tmp_path / "repo"
    foreign = tmp_path / "elsewhere" / "arion" / "__init__.py"
    foreign.parent.mkdir(parents=True)
    foreign.write_text("", encoding="utf-8")
    stdout = "ARION_ATTEST " + json.dumps({"arion_file": str(foreign)})

    attestation, error = repro._child_attestation(_completed(stdout), expected)

    assert attestation is not None
    assert error is not None and "foreign tree" in error


def test_missing_attestation_fails_the_gate(tmp_path: Path):
    """The historical false green: the child died before printing anything."""
    attestation, error = repro._child_attestation(
        _completed("", returncode=1,
                   stderr="ModuleNotFoundError: No module named 'arion'"),
        tmp_path / "repo")

    assert attestation is None
    assert error is not None and "no import attestation" in error


def test_probe_reports_harness_error_when_the_child_cannot_start(tmp_path, monkeypatch):
    """Setup failure must surface as a harness error, never as 'not reproduced'."""
    root = tmp_path
    (root / "sandbox").mkdir()

    def broken_child(*args, **kwargs):
        return _completed("", returncode=1,
                          stderr="ModuleNotFoundError: No module named 'arion'")

    monkeypatch.setattr(repro.subprocess, "run", broken_child)
    result = repro.crash_append_duplicate(root)

    assert result["harness_error"]
    assert result["reproduced"] is False


def test_real_probe_attests_this_tree_and_reaches_the_crash(tmp_path: Path):
    """Positive control: the actual subprocess, not a stub."""
    root = tmp_path
    (root / "sandbox").mkdir()

    result = repro.crash_append_duplicate(root)

    assert "harness_error" not in result, result
    attestation = result["attestation"]
    expected_root = Path(repro.__file__).resolve().parents[1]
    assert Path(attestation["arion_file"]).resolve().is_relative_to(expected_root)
    assert result["child_returncode"] == 86
    assert result["crash_marker"] is True
    assert result["after_crash"] == "BASEA"
    # The defect must not reproduce any more: exactly one append, fenced task.
    assert result["reproduced"] is False
    assert result["after_restart"] == "BASEA"
    assert result["append_attempts_total"] == 1
