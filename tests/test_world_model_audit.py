"""Agent-17 audit probe: the measurements behind docs/m10-world-model-audit.md.

Each test pins one MEASURED property of the shipping runtime. They are gap
tests, not aspirations: when a world-model phase changes the behaviour, the
corresponding assertion must be updated deliberately (ADR-014's "obsolete seam
test" convention), never deleted to make a run green.

The probe writes only inside a temporary directory and needs no model provider.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.audit_world_model_baseline import run  # noqa: E402


@pytest.fixture(scope="module")
def report() -> dict:
    return run()


def test_every_probe_produced_a_measurement(report):
    assert len(report) == 8
    for name, payload in report.items():
        assert "error" not in payload, f"{name}: {payload.get('error')}"


def test_p1_no_prediction_vocabulary_in_the_runtime(report):
    p1 = report["P1_vocabulary"]
    hits = p1["prediction_vocabulary_hits"]
    assert not any(k.startswith(("predict", "counterfactual", "calibrat", "causal")) for k in hits)
    assert p1["prediction_event_kinds"] == []
    # The only 'simulate' vocabulary is scheduler capacity dry-running.
    assert all(k.startswith("simulat") for k in hits)


def test_p2_a_real_run_observes_one_fact_and_no_resources(report):
    p2 = report["P2_world_coverage"]
    assert p2["task_status"] == "completed"
    assert p2["steps_executed"] >= 2
    assert p2["environment_fact_keys"] == ["registered_capabilities"]
    assert p2["resources_touched"]
    assert p2["resources_with_a_world_state_fact"] == []
    assert p2["ex_ante_expectation_events"] == []


def test_p3_confidence_cannot_decrease(report):
    p3 = report["P3_disconfirmation"]
    assert p3["contradicting_observations"] == 10
    assert p3["new_revisions_written"] == 0
    assert p3["active_confidence_after"] == 0.9
    assert p3["confidence_can_decrease"] is False


def test_p4_execution_failure_becomes_a_policy_belief(report):
    p4 = report["P4_attribution"]
    assert p4["episode_outcome"] == "failed"
    assert p4["authorization_denials"] == []
    assert p4["failure_category"] == "execution"
    assert p4["attributes_execution_failure_to_policy"] is True


def test_p5_contradictory_beliefs_coexist(report):
    p5 = report["P5_contradiction"]
    assert p5["both_active_simultaneously"] is True
    assert p5["store_exposes_contradiction_check"] is False


def test_p6_transitions_are_not_reconstructable(report):
    p6 = report["P6_change_history"]
    assert p6["true_transitions"] == 2
    assert p6["stored_fact_rows_for_key"] == 1
    assert p6["stored_version"] == 3
    assert p6["reconstructable_transitions"] == 0


def test_p7_stale_state_misleads_strategy_selection(report):
    p7 = report["P7_staleness"]
    assert p7["current_state_carries_staleness_marker"] is False
    assert p7["stale_facts_detected_by_diagnostics"] == ["registered_capabilities"]
    assert p7["strategy_using_stale_state"] == "direct"
    assert p7["strategy_using_true_state"] == "blocked_missing_capability"
    assert p7["stale_state_misleads_planning"] is True


def test_p8_one_failure_generalizes_to_unrelated_goals(report):
    p8 = report["P8_generalization"]
    assert p8["evidence_episodes"] == 1
    assert p8["strategy_different_resource"] == "avoid_known_failures"
    assert p8["strategy_unrelated_capability_goal"] == "avoid_known_failures"
    assert p8["generalizes_from_n1_without_scope_check"] is True
