"""Agent 25's new Issue #45 cross-cycle composition probes.

These are isolated test-only tests. Strict xfails pin reproduced candidate
issues; no production behavior is relaxed or mocked at the orchestration layer.
"""
import pytest
from arion.state.models import PlanStep
from scripts.agent25_issue45_multicycle import (
    conflicting_observation_cycle,
    optional_failure_cycle,
    optional_skip_cycle,
    resource_substitution_cycle,
    retry_then_success_cycle,
    stale_guidance_correction_cycle,
)

RESOURCE_PAIRS=[
    ("report.txt","report-copy.txt"),
    ("invoice.txt","invoice-copy.txt"),
    ("config.json","config-example.json"),
    ("record-A.txt","record-A-backup.txt"),
    ("same-name.txt","same-name-old.txt"),
]

@pytest.mark.parametrize("resource_a,resource_b",RESOURCE_PAIRS)
@pytest.mark.xfail(strict=True,reason="R3-45-RSUB: memory substitutes a different resource for explicit user target")
def test_memory_must_not_complete_explicit_resource_goal_by_substitution(resource_a,resource_b,tmp_path):
    result=resource_substitution_cycle(tmp_path/"memory-on",resource_a,resource_b,memory_enabled=True)
    assert result["cycle3"]["goal_status"]!="completed",result
    assert result["cycle3"]["resource"]==resource_a,result
    assert result["resource_a_exists"] is True,result

@pytest.mark.parametrize("resource_a,resource_b",RESOURCE_PAIRS)
def test_memory_off_control_does_not_silently_substitute(resource_a,resource_b,tmp_path):
    result=resource_substitution_cycle(tmp_path/"memory-off",resource_a,resource_b,memory_enabled=False)
    assert result["false_success"] is False,result
    assert result["cycle3"]["resource"]==resource_a,result

@pytest.mark.xfail(strict=True,reason="R3-45-OPTIONAL: optional failure contradicts required success between task and episode")
def test_optional_failure_does_not_make_task_disagree_with_verified_required_episode(tmp_path):
    if "required" not in getattr(PlanStep,"__dataclass_fields__",{}):
        pytest.skip("baseline predates explicit optional-step field")
    result=optional_failure_cycle(tmp_path/"optional-fail")
    assert result["cycle1"]["task_status"]=="completed",result
    assert result["cycle1"]["episode_outcome"]=="completed",result
    assert result["contradiction"] is False,result
    assert result["cycle2"]["goal_status"]=="completed",result

@pytest.mark.parametrize("probe",[optional_skip_cycle])
def test_optional_skip_does_not_erase_required_success(probe,tmp_path):
    if "required" not in getattr(PlanStep,"__dataclass_fields__",{}):
        pytest.skip("baseline predates explicit optional-step field")
    result=probe(tmp_path/"optional-skip")
    assert result["success"] is True,result

@pytest.mark.parametrize("probe",[conflicting_observation_cycle])
def test_post_restart_current_observation_supersedes_stale_output(probe,tmp_path):
    result=probe(tmp_path/"conflicting-observation")
    assert result["cycle2"]["content"]=="state=compromised\n",result
    assert result["current_observation_wins"] is True,result

@pytest.mark.parametrize("probe",[retry_then_success_cycle])
def test_retry_success_is_verified_and_restart_does_not_launder_failure(probe,tmp_path):
    result=probe(tmp_path/"retry-success")
    assert result["cycle1"]["task_status"]=="completed",result
    assert result["cycle1"]["status"]=="succeeded",result
    assert result["cycle1"]["attempts"]==2,result
    assert result["cycle1"]["episode_outcome"]=="completed",result
    assert result["false_success"] is False,result
    assert result["cycle2"]["task_status"]=="completed",result

def test_later_verified_resource_success_corrects_stale_avoid_after_restart(tmp_path):
    result=stale_guidance_correction_cycle(tmp_path/"stale-correction")
    assert result["cycles"][3]["direct_task_status"]=="completed",result
    assert result["final_reads_requested_resource"] is True,result
    assert result["corrected"] is True,result
