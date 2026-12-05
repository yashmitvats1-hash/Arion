"""Agent 2 — F05/F06 gate skip-path demonstration (read-only; no file is edited).

``scripts/audit_issue18_repro.py`` turns ANY ``OSError`` raised while planting the
symlink into ``{"reproduced": False, "skipped": "symlinks unavailable: ..."}`` and
``tests/test_issue18_audit_regressions.py`` turns that into ``pytest.skip``.  A skip is
not a pass: issue #45 requires the F05–F12 gates to be ordinary passing tests with no
critical gate skipped.  These tests show the path is live and that it is not limited to
"symlinks unsupported".

Run:
    PYTHONPATH=<tree> python -m pytest agent02_symlink_gate_skip_demo.py -o addopts= -rs
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from scripts import audit_issue18_repro as repro


def _root() -> Path:
    td = tempfile.mkdtemp(prefix="a02-sym-")
    root = Path(td)
    (root / "sandbox").mkdir()
    return root


def _gate_body(result: dict) -> None:
    """The body of ``test_issue18_fixed_invariant`` (lines 67-72 of the gate file)."""
    if result.get("skipped"):
        pytest.skip(result["skipped"])
    assert not result.get("reproduced"), result


def test_control_symlinks_work_here_so_the_gate_runs() -> None:
    r = repro.git_dotgit_symlink(_root())
    assert "skipped" not in r, r
    assert r["reproduced"] is False


def test_f05_gate_skips_on_a_non_symlink_oserror(monkeypatch) -> None:
    def deny(self, target, target_is_directory=False):  # noqa: ANN001
        raise PermissionError(13, "Operation not permitted (simulated policy)")

    monkeypatch.setattr(Path, "symlink_to", deny)
    r = repro.git_dotgit_symlink(_root())
    assert r == {"reproduced": False, "skipped": r["skipped"]}
    assert r["skipped"].startswith("symlinks unavailable: ")
    with pytest.raises(pytest.skip.Exception):
        _gate_body(r)  # the gate reports SKIPPED, not PASSED and not FAILED


def test_f06_gate_skips_on_a_non_symlink_oserror(monkeypatch) -> None:
    def deny(self, target, target_is_directory=False):  # noqa: ANN001
        raise OSError(28, "No space left on device (simulated)")

    monkeypatch.setattr(Path, "symlink_to", deny)
    r = repro.write_temp_symlink(_root())
    assert r["reproduced"] is False and r["skipped"].startswith("symlinks unavailable: ")
    with pytest.raises(pytest.skip.Exception):
        _gate_body(r)
