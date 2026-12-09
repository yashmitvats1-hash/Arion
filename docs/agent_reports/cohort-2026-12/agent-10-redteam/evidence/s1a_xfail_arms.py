"""Agent 10 / S1-A task 4 — is the strict-xfail wrapper able to tell four
different situations apart?

Target SHA: 77dad38ed05e4992a471f86c205a626e96ab81a0 (``main``).
Evidence only: this file is NOT part of the shipped suite
(``testpaths = ["tests"]``); it is executed explicitly.

Four arms, each wrapped in the SAME marker the shipped Issue #18 gates use
(``@pytest.mark.xfail(..., strict=True)`` with a probe call in the body):

  A  genuine defect      : probe reports reproduced -> body asserts -> fails
  B  harness exception   : probe raises TypeError            (setup broke)
  C  skip                : probe/body skips                  (cannot run)
  D  genuine fix         : probe reports not reproduced -> body passes

Expected read-out: A and B are both XFAIL (indistinguishable), C is SKIPPED,
D is a strict XPASS -> FAILED. The wrapper therefore protects the "fixed" edge
and the "cannot run" edge, but not the "harness broke" edge.

Run:
  PYTHONPATH=. python -m pytest -q -rxX s1a_xfail_arms.py
"""

from __future__ import annotations

import json

import pytest

from scripts import audit_issue18_repro as repro


def _probe_defect_reproduced(tmp_path):
    result = repro.crash_append_duplicate(tmp_path)
    assert not result.get("reproduced"), result  # defect present -> assertion fails


def _probe_harness_broken(tmp_path):
    raise TypeError("harness bug: probe signature changed (NOT a product defect)")


def _probe_skipped(tmp_path):
    pytest.skip("probe could not run in this environment")


def _probe_defect_fixed(tmp_path):
    return {"reproduced": False}  # simulates a fix -> body would pass


@pytest.mark.xfail(reason="Issue #18 confirmed baseline defect", strict=True)
def test_arm_A_genuine_defect(tmp_path):
    _probe_defect_reproduced(tmp_path)


@pytest.mark.xfail(reason="Issue #18 confirmed baseline defect", strict=True)
def test_arm_B_harness_exception(tmp_path):
    _probe_harness_broken(tmp_path)


@pytest.mark.xfail(reason="Issue #18 confirmed baseline defect", strict=True)
def test_arm_C_skip(tmp_path):
    _probe_skipped(tmp_path)


@pytest.mark.xfail(reason="Issue #18 confirmed baseline defect", strict=True)
def test_arm_D_genuine_fix(tmp_path):
    result = _probe_defect_fixed(tmp_path)
    assert not result.get("reproduced"), result


if __name__ == "__main__":  # pragma: no cover - documentation aid
    print(json.dumps({"arms": ["A", "B", "C", "D"]}))
