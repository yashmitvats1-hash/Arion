"""Issue #79: process-boundary replay checks with independent effect counters."""
from __future__ import annotations

import os
from pathlib import Path

import arion
import pytest

from scripts.agent25_issue79_process_restart import (
    _run_control,
    _run_failure,
    _run_same_resource_control,
)


def test_parent_import_matches_explicit_source_export():
    expected_root = Path(os.environ["ARION_EXPECT_ROOT"]).resolve()
    imported = Path(arion.__file__).resolve()
    assert imported.is_relative_to(expected_root), {
        "expected_root": str(expected_root), "arion_file": str(imported),
        "expected_sha": os.environ.get("ARION_EXPECT_SHA"),
    }
    assert os.environ.get("ARION_EXPECT_SHA"), "source SHA must be explicit"


@pytest.mark.parametrize("mode", ["execution", "verify", "deny", "approval_denied", "approval_expired"])
def test_completed_append_is_not_replayed_after_process_restart(mode, tmp_path):
    result = _run_failure(tmp_path / mode, mode)
    first_lines = result["first"]["marker_lines"]
    final_lines = result["restart"]["marker_lines"]
    assert first_lines == 1, result
    assert final_lines == 1, result
    assert result["all_children_attested"] is True, result


def test_new_same_resource_different_payload_action_is_not_conflated_with_prior_effect(tmp_path):
    result = _run_failure(tmp_path / "same-resource-new-effect", "same_resource_new_effect")
    assert result["first"]["marker_lines"] == 1, result
    assert result["actual_lines"] == ["marker-A", "marker-B"], result
    assert result["all_children_attested"] is True, result


@pytest.mark.parametrize("mode", ["execution", "verify", "deny", "approval_denied", "approval_expired"])
def test_process_restart_positive_control_preserves_exactly_one_effect(mode, tmp_path):
    result = _run_control(tmp_path / mode, mode)
    assert result["restart"]["marker_lines"] == 1, result
    if mode == "approval_expired":
        assert result["expiry_check"]["decision"]["expired_ids"] == [], result
    assert result["all_children_attested"] is True, result


def test_same_resource_distinct_payload_positive_control_executes_new_effect_once(tmp_path):
    result = _run_same_resource_control(tmp_path / "same-resource-control")
    assert result["actual_lines"] == ["marker-A", "marker-B"], result
    assert result["all_children_attested"] is True, result
