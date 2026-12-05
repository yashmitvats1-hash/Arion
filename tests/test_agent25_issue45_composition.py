"""Permanent Agent 25 Round 3 task/memory cross-cycle regression gates.

The 40 fixed cases execute real SQLite state/memory, real filesystem reads,
run_task, process-style close/reopen, and a subsequent run_goal. They are ordinary
assertions: they fail on the vulnerable baseline and pass on the Agent 6 PR #31
snapshot. A separate strict xfail pins the still-reproduced action-substitution
false-success until its production fix is independently verified.
"""
import pytest
from scripts.agent25_round3_repro import CORPUS, run_case
from scripts.agent25_redteam_repro import action_substitution

@pytest.mark.parametrize("case", CORPUS, ids=lambda c: c["id"])
def test_required_skip_cannot_be_success_or_poison_following_cycle(case, tmp_path):
    result=run_case(tmp_path/case["id"], dict(case))
    assert result["cycle1"]["task_status"] != "completed", result
    assert result["false_success"] is False, result
    if result["memory_enabled"]:
        assert result["persisted_cycle1_outcome"] != "completed", result
    # Control: the distinct subsequent objective is actually read and verified.
    assert result["cycle2"]["goal_status"] == "completed", result
    assert "succeeded" in result["cycle2"]["step_statuses"], result

@pytest.mark.xfail(strict=True, reason="R3-R1: memory guidance substitutes list for explicitly requested read")
def test_run_goal_cannot_complete_by_substituting_unrequested_action(tmp_path):
    root=tmp_path/"R3-R1"
    (root/"sandbox").mkdir(parents=True)
    result=action_substitution(root)
    assert result["goal_status"] != "completed", result
    assert result["last_action"] == "read", result
    assert result["notes_exists"] is True, result
