"""Agent 10 (round 6) - tests for the prior-effect preservation challenge.

These are ordinary tests over `replay_challenge.py`: a facts->decision model,
not a production implementation and not a competing model of Arion.

Every case asserts the decision a correct rule must produce. The shortcut tests
assert that each tempting simplification really does mislead on the case named
in the table, so the requirement cannot be met by path/text/index matching.

Run:
    python -m pytest test_agent10_replay_challenge.py -q -o addopts=""
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location("agent10_r6", HERE / "replay_challenge.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["agent10_r6"] = module
    spec.loader.exec_module(module)
    return module


rc = _load()
RESULT = rc.evaluate()
BY_ID = {r["id"]: r for r in RESULT["cases"]}


@pytest.mark.parametrize("case_id", sorted(BY_ID))
def test_agent10_r6_case_decision(case_id):
    row = BY_ID[case_id]
    assert row["proposed"] == row["expected"], (
        f"{case_id} ({row['name']}): required {row['expected']}, "
        f"rule decided {row['proposed']}")


@pytest.mark.parametrize("shortcut", rc.NAIVE_RULES)
def test_agent10_r6_shortcut_is_rejected(shortcut):
    """Every shortcut must be demonstrably wrong on at least one timeline."""
    wrong = [cid for cid, row in BY_ID.items() if shortcut in row["misleading"]]
    assert wrong, f"shortcut {shortcut!r} is never demonstrably wrong"


def test_agent10_r6_every_case_is_discriminating():
    """Each case names at least one shortcut it kills, or is a core control."""
    controls = {"C06", "C07", "C07b", "C12", "C13"}
    for cid, row in BY_ID.items():
        if cid in controls:
            continue
        assert row["misleading"], f"{cid} does not discriminate any shortcut"


def test_agent10_r6_completion_counts_preserved_once():
    control = RESULT["completion_control"]
    assert control["achieved"] is True and control["duplicates"] == 0


def test_agent10_r6_model_is_implementation_independent():
    assert "arion" not in sys.modules
