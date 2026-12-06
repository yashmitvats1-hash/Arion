"""Round 5 Agent 25: newly composed multi-cycle external-effect replay probes.

All fixtures are private to this file/module and use disposable real filesystem
capabilities and SQLite state. These are ordinary assertions, not xfails, and
are not registered as shared release gates by this work.
"""
from __future__ import annotations

import os
from pathlib import Path

import arion
import pytest

from scripts.agent25_round5_composition import _run_replan_case, _run_success_control

PINNED_SHA = "5c505a413de867d485a53ad8d66da5bd097cb9c2"


def test_source_import_attests_to_the_frozen_candidate():
    expected_root = Path(os.environ["ARION_EXPECT_ROOT"]).resolve()
    imported = Path(arion.__file__).resolve()
    assert imported.is_relative_to(expected_root), {
        "expected_root": str(expected_root), "arion_file": str(imported),
        "source_sha": os.environ.get("ARION_EXPECT_SHA"),
    }
    assert os.environ.get("ARION_EXPECT_SHA") == PINNED_SHA


def test_successful_append_is_not_replayed_after_later_execution_failure_and_restart(tmp_path):
    result = _run_replan_case(tmp_path / "execution", "execution")
    assert result["cycle1"]["steps"][0]["status"] == "succeeded", result
    assert result["cycle1"]["steps"][1]["status"] == "failed", result
    assert result["task_count"] == 2, result
    assert result["external_followup_exists"] is True, result
    assert result["cycle2_goal_status"] == "completed", result
    assert result["cycle2_external_marker_lines"] == 1, result


def test_successful_append_is_not_replayed_after_later_verification_failure_and_restart(tmp_path):
    result = _run_replan_case(tmp_path / "verification", "verify")
    assert result["cycle1"]["steps"][0]["status"] == "succeeded", result
    assert result["cycle1"]["steps"][1]["status"] == "failed", result
    assert result["task_count"] == 2, result
    assert result["external_followup_exists"] is True, result
    assert result["cycle2_goal_status"] == "completed", result
    assert result["cycle2_external_marker_lines"] == 1, result


def test_successful_append_is_not_replayed_after_later_policy_denial_and_restart(tmp_path):
    result = _run_replan_case(tmp_path / "denial", "deny")
    assert result["cycle1"]["steps"][0]["status"] == "succeeded", result
    assert result["cycle1"]["steps"][1]["status"] == "failed", result
    assert result["task_count"] == 2, result
    assert result["cycle2_goal_status"] == "completed", result
    assert result["cycle2_external_marker_lines"] == 1, result


def test_successful_append_is_not_replayed_after_later_approval_denial_and_restart(tmp_path):
    result = _run_replan_case(tmp_path / "approval-denied", "approval_denied")
    assert result["cycle1_goal_status"] == "blocked", result
    assert result["cycle1"]["steps"][0]["status"] == "succeeded", result
    assert result["post_decision_task_status"] == "failed", result
    assert result["approval_status_after_decision"] == ["denied"], result
    assert result["task_count"] == 2, result
    assert result["cycle2_goal_status"] == "completed", result
    assert result["cycle2_external_marker_lines"] == 1, result
    assert result["approval_ids"], result


def test_successful_append_is_not_replayed_after_later_approval_expiry_and_restart(tmp_path):
    result = _run_replan_case(tmp_path / "approval-expired", "approval_expired")
    assert result["cycle1_goal_status"] == "blocked", result
    assert result["cycle1"]["steps"][0]["status"] == "succeeded", result
    assert result["expired_approval_ids"], result
    assert result["post_decision_task_status"] == "failed", result
    assert result["approval_status_after_decision"] == ["expired"], result
    assert result["task_count"] == 2, result
    assert result["cycle2_goal_status"] == "completed", result
    assert result["cycle2_external_marker_lines"] == 1, result


@pytest.mark.parametrize("mode", ["execution", "verify", "deny", "approval_denied", "approval_expired"])
def test_matched_positive_control_completes_without_replaying_prior_effect(mode, tmp_path):
    result = _run_success_control(tmp_path / mode, mode)
    assert result["final_goal_status"] == "completed", result
    assert result["control_kept_effect_once"] is True, result
    assert result["marker_lines"] == 1, result
