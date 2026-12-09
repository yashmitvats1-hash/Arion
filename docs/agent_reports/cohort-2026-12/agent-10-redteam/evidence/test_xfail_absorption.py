"""Agent 10 red-team probe — the strict-xfail hatch (evidence only).

Target SHA: 77dad38ed05e4992a471f86c205a626e96ab81a0 (``main``).

`tests/test_issue18_audit_regressions.py` marks all twelve desired-invariant
gates with `@pytest.mark.xfail(..., strict=True)` and calls a probe function
inside the test body. Strict xfail only means "the body must NOT pass": a
body that raises ANY exception is indistinguishable from "the defect is still
present". A broken probe (bad fixture, changed signature, missing helper) is
therefore recorded as an expected failure, and the suite stays green.

This file is NOT part of the shipped suite (`testpaths = ["tests"]`); it is
executed explicitly as evidence:

    bash -lc 'PYTHONPATH=. python -m pytest -q -rxX \
        docs/agent_reports/cohort-2026-12/agent-10-redteam/evidence/test_xfail_absorption.py'
"""

from __future__ import annotations

import pytest

from scripts import audit_issue18_repro as repro


def _broken_probe(root):
    """Stand-in for a probe whose own setup broke."""
    raise TypeError("harness bug: probe signature changed; not the product defect")


@pytest.mark.xfail(reason="Issue #18 confirmed baseline defect", strict=True)
def test_shipped_gate_can_still_report_the_defect(tmp_path):
    """Control: the real probe reproduces -> strict xfail -> reported xfailed."""
    result = repro.crash_append_duplicate(tmp_path)
    assert not result.get("reproduced"), result


@pytest.mark.xfail(reason="Issue #18 confirmed baseline defect", strict=True)
def test_broken_probe_is_absorbed_as_an_expected_failure(tmp_path):
    """Probe: the SAME marker + a raising body -> also reported xfailed."""
    result = _broken_probe(tmp_path)
    assert not result.get("reproduced"), result


@pytest.mark.xfail(reason="Issue #18 confirmed baseline defect", strict=True)
def test_fixed_defect_is_reported():
    """Control: a body that PASSES (defect fixed) XPASSes -> strict fails."""
    assert True
