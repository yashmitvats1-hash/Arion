"""Agent 10 (round 4) - independent tests for Agent 3's normative contract.

These tests execute Agent 3's contract model (revision 2, report commit
`e8aefe4`) against the states Issue #61 requires. They are ordinary tests: no
skips, no missing node ids, no setup that can silently pass.

Two kinds of row:

* conforming rows - the contract meets the requirement; the test passes.
* gap rows - the contract's fact set cannot express the requirement; the test
  is a *strict* xfail, so it fails (unexpectedly passes) the moment the
  contract is fixed. `xfail` here is a recorded defect, never a pass.

Run (from the repository root):

    git archive e8aefe4 docs/coordination/agent-evidence/agent-03 \
        | tar -x -C /tmp/a3r4
    AGENT3_MODEL_DIR=/tmp/a3r4/docs/coordination/agent-evidence/agent-03 \
        python -m pytest docs/coordination/agent-evidence/agent-10/round4/\
test_agent10_round4_contract.py -q -o addopts=""
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def _load_builder():
    spec = importlib.util.spec_from_file_location(
        "agent10_r4_table", HERE / "build_round4_table.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["agent10_r4_table"] = module
    spec.loader.exec_module(module)
    return module


t = _load_builder()

ROUND2_IDS = [f"R{i:02d}" for i in range(1, 28)]


def _cases():
    cases = []
    for spec in t.ROWS:
        marks = []
        if spec["gap"]:
            marks.append(pytest.mark.xfail(
                strict=True,
                reason=f"{spec['id']} unresolved: {spec['requirement']}"))
        cases.append(pytest.param(
            spec, id=f"test_agent10_r4_{spec['id']}_{spec['focus'].replace(' ', '_')}",
            marks=marks))
    return cases


@pytest.mark.parametrize("spec", _cases())
def test_agent10_r4_row(spec):
    """Each row asserts the release-blocker state, not the model's own table."""
    actual = spec["fn"]()
    assert spec["check"](actual), (
        f"{spec['id']} ({spec['timeline']}): expected {spec['expected']}, "
        f"contract decided {actual}")


def test_agent10_r4_round2_rows_are_all_resolved():
    rows = [r for r in t.ROWS if r["id"] in ROUND2_IDS]
    assert len(rows) == 27
    failures = [r["id"] for r in rows if not r["check"](r["fn"]())]
    assert failures == [], f"round-2 rows still failing: {failures}"


def test_agent10_r4_model_is_the_published_revision():
    assert t.MODEL_SHA256 == (
        "55acc7295a4949cc7047df42876843d90ac9d862217217eb04a892ad7b2b853a"), (
        "contract model changed under this suite; re-run the table and update "
        "the recorded sha256")


def test_agent10_r4_model_imports_nothing_from_arion():
    assert "arion" not in sys.modules, (
        "the contract model must be implementation-independent")


def test_agent10_r4_characterization_probes_collapse():
    """Characterisation only: proves the fact set cannot tell the pairs apart.

    This passing test is *not* evidence that the contract is correct. It is
    the opposite: each probe is a pair of different timelines that the model
    decides identically, which is why the gap rows above are unresolved.
    """
    collapses = []
    for spec in t.PAIRS:
        a = t.downstream(t.decide(spec["facts_a"]))
        b = t.downstream(t.decide(spec["facts_b"]))
        collapses.append((spec["id"], a == b))
    assert all(same for _, same in collapses), collapses
    assert len(collapses) == 6
