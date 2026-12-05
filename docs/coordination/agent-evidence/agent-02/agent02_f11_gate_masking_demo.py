"""Agent 2 — F11 gate masking / silent-pass demonstration (read-only; no file is edited).

The shipped F11 gate is

    result = repro.declaration_taxonomy_fail_open(_root(tmp_path))
    if result.get("skipped"):
        pytest.skip(result["skipped"])
    assert not result.get("reproduced")

``reproduced`` is a four-way conjunction (``unknown_risk_completed_without_approval``
AND ``unknown_side_effect_completed_without_mutation_lock``), and the probe's
``attempt()`` wraps registration in ``except Exception``.  These tests show, without
touching any file, what that combination does:

* ``test_as_shipped_*``            - with the fix present the probe refuses both
  unknown declarations (the legitimate pass).
* ``test_broken_registration_*``   - ANY exception at registration (harness breakage,
  refactor error) becomes ``registered: False`` -> ``reproduced: False`` -> gate PASSED.
* ``test_fix_absent_*``            - with ``validate_action_declaration`` neutralised the
  unknown-risk capability registers, executes, writes the file and completes with zero
  approvals, yet ``reproduced`` is still False because the *other* predicate is False ->
  gate PASSED.
* ``test_per_predicate_*``         - the per-predicate assertions the gate does not make
  hold as shipped and fail when the fix is absent.

Run:
    PYTHONPATH=<tree> python -m pytest agent02_f11_gate_masking_demo.py -o addopts= -rs
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from arion.capabilities import registry
from scripts import audit_issue18_repro as repro


def _probe() -> dict:
    with tempfile.TemporaryDirectory(prefix="a02-f11-") as td:
        root = Path(td)
        (root / "sandbox").mkdir()
        return repro.declaration_taxonomy_fail_open(root)


def test_as_shipped_both_unknown_declarations_are_refused() -> None:
    r = _probe()
    assert r["reproduced"] is False
    for key in ("unknown_risk", "unknown_side_effect"):
        assert r[key]["registered"] is False, (key, r[key])
        assert r[key]["refusal"] == "ActionDeclarationError", (key, r[key])
        assert r[key]["file_written"] is False, (key, r[key])
        assert r[key]["approvals"] == 0, (key, r[key])


def test_broken_registration_is_reported_as_not_reproduced(monkeypatch) -> None:
    """A harness/refactor error at registration is indistinguishable from a refusal."""

    real = registry.validate_capability_declaration

    def broken(capability):  # noqa: ANN001
        if getattr(capability, "name", "").startswith("probe."):
            raise TypeError("harness broke: unexpected keyword argument 'resource_kind'")
        return real(capability)

    monkeypatch.setattr(registry, "validate_capability_declaration", broken)
    r = _probe()
    assert r["reproduced"] is False  # <- the shipped gate's only assertion: PASSED
    assert r["unknown_risk"]["registered"] is False
    assert r["unknown_risk"]["refusal"] == "TypeError"  # what actually happened
    assert "harness broke" in r["unknown_risk"]["reason"]


def test_fix_absent_unknown_risk_fails_open_but_gate_still_passes(monkeypatch) -> None:
    monkeypatch.setattr(registry, "validate_action_declaration", lambda *a, **k: None)
    r = _probe()
    assert r["unknown_risk"]["registered"] is True
    assert r["unknown_risk"]["completed"] is True
    assert r["unknown_risk"]["file_written"] is True
    assert r["unknown_risk"]["approvals"] == 0
    assert r["unknown_risk_completed_without_approval"] is True  # the F11 defect, live
    assert r["unknown_side_effect"]["registered"] is True
    assert r["unknown_side_effect"]["file_written"] is True
    assert r["unknown_side_effect_completed_without_mutation_lock"] is False
    assert r["reproduced"] is False  # <- the shipped gate's only assertion: PASSED


def test_per_predicate_assertions_hold_as_shipped() -> None:
    r = _probe()
    assert not r["unknown_risk_completed_without_approval"]
    assert not r["unknown_side_effect_completed_without_mutation_lock"]


def test_per_predicate_assertions_fail_when_the_fix_is_absent(monkeypatch) -> None:
    monkeypatch.setattr(registry, "validate_action_declaration", lambda *a, **k: None)
    r = _probe()
    with pytest.raises(AssertionError):
        assert not r["unknown_risk_completed_without_approval"]
