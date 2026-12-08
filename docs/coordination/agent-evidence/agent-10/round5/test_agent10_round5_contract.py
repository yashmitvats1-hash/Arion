"""Agent 10 (round 5) - independent tests for contract revision 3.

Subject: `contract_model_rev3.py` at `8f1879f` (imports revision 2 at `e8aefe4`).

Ordinary tests, no skips. Gap rows are strict xfails (a recorded unresolved
requirement, never a pass); V03 and V04 are ordinary tests that currently FAIL
because revision 3 contradicts the requirement. A red result here is the
finding, not an infrastructure problem.

Run (repository root):

    AGENT3_MODEL_DIR=/tmp/a3r5/docs/coordination/agent-evidence/agent-03 \
        python -m pytest docs/coordination/agent-evidence/agent-10/round5/\
test_agent10_round5_contract.py -q -o addopts=""
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def _load_builder():
    spec = importlib.util.spec_from_file_location(
        "agent10_r5_table", HERE / "build_round5_table.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["agent10_r5_table"] = module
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
            spec, marks=marks,
            id=f"test_agent10_r5_{spec['id']}_{spec['focus'].replace(' ', '_')}"))
    return cases


@pytest.mark.parametrize("spec", _cases())
def test_agent10_r5_row(spec):
    actual = spec["fn"]()
    assert spec["check"](actual), (
        f"{spec['id']} ({spec['timeline']}): expected {spec['expected']}, "
        f"revision 3 decided {actual}")


def test_agent10_r5_round2_rows_still_hold():
    rows = [r for r in t.ROWS if r["id"] in ROUND2_IDS]
    assert len(rows) == 27
    failures = [r["id"] for r in rows if not r["check"](r["fn"]())]
    assert failures == [], f"round-2 rows regressed: {failures}"


def test_agent10_r5_revision2_is_unchanged():
    assert t.REV2_SHA256 == (
        "55acc7295a4949cc7047df42876843d90ac9d862217217eb04a892ad7b2b853a")


def test_agent10_r5_revision3_is_the_published_delta():
    assert t.MODEL_SHA256 == (
        "8eb1a4045d2805dae834a58bbf280c4fba73eb0eba2a1e55331acef0334e4425"), (
        "revision 3 changed under this suite; re-run the table and repin")


def test_agent10_r5_contract_is_implementation_independent():
    assert "arion" not in sys.modules
