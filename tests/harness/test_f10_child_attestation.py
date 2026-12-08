"""Agent 29 round 4 — F10 child-tree attestation: positive and negative controls.

Issue #61, Agent 29:
    "Coordinate with Agent 6 to implement child-tree attestation: child records
     actual arion.__file__, parent compares it to expected candidate tree,
     foreign-tree import fails, and intended crash marker/exit code/durable
     external-state checks still prove the target ran.
     Provide a positive and foreign-tree negative control; verify no swallowed
     exit code or setup/import false-green."

Exit criterion 4: "F10 child import attestation proves the intended source tree
and intended crash point."

Each control below fails for exactly one reason, so a reader can see the check
is load-bearing rather than decorative. The reference implementation lives in
``tests/harness/f10_child_attestation_contract.py`` and is test-only: Agent 6
ports the contract into ``scripts/audit_issue18_repro.py``.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from tests.harness.f10_child_attestation_contract import (
    F10_CRASH_EXIT,
    HarnessIntegrityError,
    assert_same_tree,
    Attestation,
    run_mini_gate,
)

REPO = Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------- #
# POSITIVE CONTROL — the intended path passes on every element
# --------------------------------------------------------------------------- #
def test_positive_control_intended_crash_passes(tmp_path: Path):
    """Child imports the right tree, applies the effect, writes the marker and
    exits 86. All four evidence elements are returned."""
    evidence = run_mini_gate(tmp_path / "case", mode="intended")
    assert evidence.returncode == F10_CRASH_EXIT
    assert evidence.marker_present is True
    assert evidence.external_state == "BASEA"
    assert evidence.attestation is not None
    assert evidence.attestation.pid > 0
    assert evidence.is_intended_crash("BASEA")


# --------------------------------------------------------------------------- #
# NEGATIVE CONTROLS — each must FAIL, and for the stated reason
# --------------------------------------------------------------------------- #
def test_negative_control_foreign_tree_fails_gate(tmp_path: Path):
    """A child running a different checkout must fail the gate — even though the
    crash point itself is perfect. This is the exact hazard SG-01 describes."""
    with pytest.raises(HarnessIntegrityError) as excinfo:
        run_mini_gate(tmp_path / "case", mode="foreign-tree")
    message = str(excinfo.value)
    assert "foreign source tree" in message
    assert "some/other/checkout" in message


def test_negative_control_setup_import_failure_fails_gate(tmp_path: Path):
    """A child that cannot import exits 1 and never writes an attestation.
    This must raise, not return 'defect not reproduced'."""
    with pytest.raises(HarnessIntegrityError) as excinfo:
        run_mini_gate(tmp_path / "case", mode="cannot-import")
    assert "no attestation" in str(excinfo.value)


def test_negative_control_missing_attestation_fails_gate(tmp_path: Path):
    """A child that starts but never attests gives no provenance evidence."""
    with pytest.raises(HarnessIntegrityError) as excinfo:
        run_mini_gate(tmp_path / "case", mode="no-attestation")
    assert "no attestation" in str(excinfo.value)


def test_negative_control_dying_before_effect_fails_gate(tmp_path: Path):
    """Right tree, right exit code, marker written — but the external state the
    defect depends on was never produced."""
    with pytest.raises(HarnessIntegrityError) as excinfo:
        run_mini_gate(tmp_path / "case", mode="die-before-effect")
    assert "did not reach the intended crash point" in str(excinfo.value)
    assert "external state" in str(excinfo.value)


def test_negative_control_dying_before_marker_fails_gate(tmp_path: Path):
    """Effect applied, but no marker: the parent cannot prove the crash point."""
    with pytest.raises(HarnessIntegrityError) as excinfo:
        run_mini_gate(tmp_path / "case", mode="die-before-marker")
    assert "marker present : False" in str(excinfo.value)


def test_negative_control_wrong_exit_code_fails_gate(tmp_path: Path):
    """Everything correct except the exit code. Exit 1 specifically must fail,
    because 1 is what an uncaught exception produces."""
    with pytest.raises(HarnessIntegrityError) as excinfo:
        run_mini_gate(tmp_path / "case", mode="intended", exit_code=1)
    assert "exit code" in str(excinfo.value)


# --------------------------------------------------------------------------- #
# The distinction Issue #61 exists to enforce
# --------------------------------------------------------------------------- #
def test_setup_failure_is_not_a_pass_state(tmp_path: Path):
    """The current F10 probe returns ``reproduced: False`` on a misbehaving
    child, and the gate treats that as a pass. Prove the contract instead
    raises, so 'harness broke' can never be recorded as 'defect not reproduced'.
    """
    import arion
    case = tmp_path / "case"
    case.mkdir()
    (case / "child-attestation.json").write_text(
        '{"arion_file": "/foreign/arion/__init__.py", "pid": 1}', encoding="utf-8")
    (case / "crash-marker.txt").write_text("x", encoding="utf-8")
    (case / "effect.txt").write_text("BASEA", encoding="utf-8")

    # A naive result dict would be read by the gate as "not reproduced" == pass.
    naive = {"reproduced": False, "child_imported_other_tree": "/foreign/arion/__init__.py"}
    assert naive["reproduced"] is False  # pass-shaped

    # The contract refuses to produce a result at all.
    with pytest.raises(HarnessIntegrityError):
        from tests.harness.f10_child_attestation_contract import verify_crash
        verify_crash(case, expected_arion_file=arion.__file__,
                     expected_state="BASEA", returncode=F10_CRASH_EXIT)


def test_same_tree_compares_resolved_real_paths(tmp_path: Path):
    """Path comparison must not be fooled by a symlinked or relative spelling."""
    real = tmp_path / "tree" / "arion" / "__init__.py"
    real.parent.mkdir(parents=True)
    real.write_text("")
    link = tmp_path / "link"
    link.symlink_to(real.parent.parent, target_is_directory=True)

    assert_same_tree(Attestation(str(real), 1), str(real))          # identical
    assert_same_tree(Attestation(str(link / "arion" / "__init__.py"), 1), str(real))
    with pytest.raises(HarnessIntegrityError):
        assert_same_tree(Attestation(str(tmp_path / "other.py"), 1), str(real))


# --------------------------------------------------------------------------- #
# The real gate today: record the current behaviour (this is the defect)
# --------------------------------------------------------------------------- #
def test_current_f10_returns_pass_shaped_result_on_setup_failure():
    """Documents SG-01/SG-05 as it stands at the audited SHA.

    The probe returns a dict whose ``reproduced`` key is False when the child
    fails to start, and the gate asserts ``not result["reproduced"]``. Fixing
    this is Agent 6's change; this gate goes green when the probe raises
    HarnessIntegrityError instead.
    """
    import importlib
    repro = importlib.import_module("scripts.audit_issue18_repro")
    src = Path(repro.__file__).read_text(encoding="utf-8")
    body = src.split("def crash_append_duplicate", 1)[-1].split("\ndef ", 1)[0]
    pass_shaped = 'return {"reproduced": False' in body
    raises = "HarnessIntegrityError" in src or "raise " in body
    assert not (pass_shaped and not raises), (
        "F10 still returns a pass-shaped {'reproduced': False} result when the "
        "child cannot start (Issue #61 exit criterion 4). The probe must raise, "
        "not return a negative result.")


def test_issue18_gate_reads_only_reproduced_and_skipped():
    """Confirms the gate's contract: it interprets exactly two keys, so any
    other evidence the probe reports (child_imported_other_tree, stderr) is
    discarded and cannot turn a failure into a pass."""
    gate = (REPO / "tests" / "test_issue18_audit_regressions.py").read_text(encoding="utf-8")
    body = gate.split("def test_issue18_desired_invariant", 1)[-1].split("\ndef ", 1)[0]
    assert '"reproduced"' in body
    assert '"skipped"' in body
    assert "child_returncode" not in body
    assert "child_imported_other_tree" not in body
