"""Agent 22 — Verification Contract Auditor (Round 3): focused regression suite (38 tests).

Structure:
  1. Strict-xfail desired-invariant gates (VF-01 .. VF-26 — 26 defect gates):
     Each test asserts the REQUIRED verification contract across all mandated
     Round 3 verification audit areas:
       - Area A (VF-01..VF-04, VF-25): HTTP status authority, redirects, transport bounds & interrupted reads
       - Area B (VF-05..VF-11, VF-21..VF-23): Timeouts, malformed/empty/missing/unexpected verification params,
         retry state & stale observation leakage, and unverifiable results
       - Area C (VF-12..VF-14, VF-19..VF-20): R21-C07 error-shaped responses satisfying structural policies
         and capability failure -> false verification/learning
       - Area D (VF-15..VF-18, VF-24, VF-26): Action/target/parameter/postcondition binding and executor
         self-verification without independent disk/content corroboration
     On baseline `main` (77dad38ed05e4992a471f86c205a626e96ab81a0), all 26 defects
     reproduce so each gate XFAILs strictly (and FAILs under `--runxfail`).
     When a fix closes a defect, `strict=True` turns XPASS into a visible gate transition
     so the gate is promoted to an ordinary passing regression test.

  2. Enforced verification-boundary controls (VC-01 .. VC-12 — 12 passing controls):
     Ordinary passing tests pinning verification invariants that ALREADY hold on
     `main` so candidate remediations cannot regress them.

No production code in `arion/` is modified. All probes run offline against
disposable `tmp_path` sandboxes or loopback `127.0.0.1` ephemeral sockets.
"""

from __future__ import annotations

import json
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, StdlibHttpTransport
from arion.capabilities.observations import ObservationContractError, normalize_observation
from arion.capabilities.registry import ActionSpec, CapabilityError
from arion.intelligence.plan_schema import PlanSchemaValidationError, validate_verification_spec
from arion.orchestration.authz import ApprovalOutcome, PendingApprovalHandler
from arion.state.models import GoalStatus, PlanStep, StepStatus, TaskStatus, VerificationPolicy
from scripts import audit_agent22_verification_matrix as matrix


# ===========================================================================
# Part 1: Strict-XFAIL Desired-Invariant Regression Gates (VF-01 .. VF-26)
# ===========================================================================


@pytest.mark.xfail(
    strict=True,
    reason="VF-01 (Area A): HTTP 500 with valid JSON body passes schema_keys(['status','body']) and completes Goal/Episode",
)
def test_vf01_http_500_with_valid_json_body_must_not_verify_succeeded(tmp_path: Path) -> None:
    res = matrix.vf01_http_500_valid_json_body(tmp_path)
    assert res["http_status"] == 500
    assert "verification.passed" not in res["verification_events"]
    assert res["task_status"] != "completed"
    assert res["goal_status"] != "completed"
    assert res["episode_outcome"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-02 (Area A): HTTP 503 passes _verify on attempt 1 (short-circuiting retry) and bare 302 completes",
)
def test_vf02_http_503_must_fail_verify_and_retry_and_bare_302_must_not_complete(tmp_path: Path) -> None:
    res = matrix.vf02_http_503_short_circuits_retry_and_302_without_location(tmp_path)
    assert res["transient_503_calls"] == 2, "retry_safe http.get must retry transient 503 on attempt 1"
    assert res["transient_503_recorded_status"] == 200
    assert res["bare_302_goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-03 (Area A/D): Same-origin 302 redirect from JSON endpoint to HTML /sso/login (200 OK) verifies as success",
)
def test_vf03_http_redirect_to_html_login_wall_must_not_verify_json_fetch(tmp_path: Path) -> None:
    res = matrix.vf03_http_redirect_to_sso_login_html_200(tmp_path)
    assert res["observed_url"] != res["requested_url"]
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-04 (Area A/B): StdlibHttpTransport.get omits >max_bytes check on HTTPError and replaces invalid UTF-8 with U+FFFD",
)
def test_vf04_stdlib_http_transport_enforces_max_bytes_on_500_and_utf8_integrity(tmp_path: Path) -> None:
    res = matrix.vf04_stdlib_http_transport_500_max_bytes_and_invalid_utf8(tmp_path)
    assert res["returned_500_body_len"] <= res["configured_max_bytes"]
    assert not res["binary_200_replaced_with_ufffd"]


@pytest.mark.xfail(
    strict=True,
    reason="VF-05 (Area B): Timeout + 504 retry verifies SUCCEEDED, and dual-timeout + cycle-2 memory skip completes Goal",
)
def test_vf05_http_timeouts_must_not_become_verified_goal_completion(tmp_path: Path) -> None:
    res = matrix.vf05_timeout_then_504_or_cycle2_skip_completes(tmp_path)
    assert res["timeout_then_504_goal_status"] != "completed"
    assert res["dual_timeout_cycle2_goal_status"] != "completed"
    assert res["cycle2_episode_outcome"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-06 (Area B): _execute_attempts leaks verify_failed and exec_error across retry attempts",
)
def test_vf06_retry_attempts_must_not_leak_verify_failed_or_stale_exec_error(tmp_path: Path) -> None:
    res = matrix.vf06_retry_state_leakage_between_timeout_and_verify_failure(tmp_path)
    # Case A: Attempt 2 timed out, so final step.error must report the timeout, not Attempt 1's verification failure
    assert "timed out" in (res["case_a_step_error"] or "")
    assert res["case_a_terminal_event"][0] == "error"
    # Case B: Attempt 2 executed capability cleanly and failed verification; Attempt 1's stale capability.executed(False) must not fire after Attempt 2
    cap_events_b = [e for e in res["case_b_events"] if e[0] == "capability.executed"]
    assert not (len(cap_events_b) == 2 and cap_events_b[0][1] is True and cap_events_b[1][1] is False)


@pytest.mark.xfail(
    strict=True,
    reason="VF-07 (Area B): normalize_observation accepts NaN/Infinity floats (missing allow_nan=False)",
)
def test_vf07_non_finite_floats_must_be_rejected_before_verification(tmp_path: Path) -> None:
    res = matrix.vf07_non_finite_nan_infinity_observation(tmp_path)
    assert not res["persisted_nan"]
    assert not res["persisted_inf"]
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-08 (Area B): schema_keys checks key presence only; null and contradictory values pass _verify",
)
def test_vf08_null_and_contradictory_values_under_expected_keys_must_fail_verification(tmp_path: Path) -> None:
    res = matrix.vf08_null_and_contradictory_schema_keys_values(tmp_path)
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-09 (Area B): PlanSchema accepts schema_keys(keys=[]) and _verify passes on empty {} observation",
)
def test_vf09_zero_key_schema_keys_on_empty_observation_must_not_verify_succeeded(tmp_path: Path) -> None:
    res = matrix.vf09_zero_key_schema_keys_passes_on_empty_dict(tmp_path)
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-10 (Area B): Stored mutating plan without verification loses verification_absent across SQLite save/load and runs under non_empty",
)
def test_vf10_stored_mutating_plan_without_verification_must_fail_closed_before_execution(tmp_path: Path) -> None:
    res = matrix.vf10_stored_plan_verification_absent_erased_on_load(tmp_path)
    assert res["capability_invocations"] == 0
    assert res["verification_refused_emitted"] is True
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-11 (Area B): episode.verification['unverifiable'] is unreachable, denied steps pollute verification['failed'], and unknown mutation default_verification executes before failing",
)
def test_vf11_unverifiable_and_denied_provenance_and_unknown_mutation_default_must_be_sound(tmp_path: Path) -> None:
    res = matrix.vf11_unverifiable_provenance_dead_and_unknown_mutation_default_executes(tmp_path)
    assert not res["unknown_default_side_effect_committed"], "mutating step with unknown default_verification must be refused BEFORE executing"
    assert res["unknown_default_refused_before_exec"] is True
    assert 0 not in (res["denied_step_episode_verification"] or {}).get("failed", []), "permission-denied step never ran _verify()"
    assert 0 not in (res["empty_obs_episode_verification"] or {}).get("passed", []), "empty {} under keys=[] is unverifiable, not verified-passed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-12 (Area C): Error-shaped observation {'ok': False, 'error': ...} passes non_empty including on undeclared mutations",
)
def test_vf12_error_shaped_observation_and_undeclared_mutation_non_empty_must_not_verify_succeeded(tmp_path: Path) -> None:
    res = matrix.vf12_error_shaped_observation_passes_non_empty_and_undeclared_mutation(tmp_path)
    assert res["step_status"] != "succeeded"
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-13 (Area C): GitLogCapability._log silently returns commits=[] when HEAD and reflog entries are missing/corrupted",
)
def test_vf13_corrupted_git_metadata_without_head_must_not_verify_as_commit_history(tmp_path: Path) -> None:
    res = matrix.vf13_git_missing_reflog_and_corrupt_entries_verify_succeeded(tmp_path)
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-14 (Area C/D): CapabilityError on 'read missing_audit.txt' substitutes 'list .' on cycle 2, passes non_empty, and completes Goal",
)
def test_vf14_capability_failure_must_not_verify_succeeded_via_substituted_action(tmp_path: Path) -> None:
    res = matrix.vf14_capability_failure_triggers_guidance_substitution_false_verification(tmp_path)
    assert not res["missing_file_exists"]
    assert res["cycle2_goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-15 (Area D): write_verified and append_verified do not bind observation path to step.params['path'] (violates ADR-060 D6)",
)
def test_vf15_write_and_append_verified_must_bind_declared_target_resource(tmp_path: Path) -> None:
    res = matrix.vf15_write_and_append_verified_do_not_bind_target_resource(tmp_path)
    assert res["step0_observed_path"] != res["step0_planned_path"]
    assert res["step1_observed_path"] != res["step1_planned_path"]
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-16 (Area D/B): write_verified and append_verified accept bool as int (True == 1), truthy strings, and negative prior_size",
)
def test_vf16_write_and_append_verified_must_reject_bool_sizes_truthy_strings_and_negative_prior_size(tmp_path: Path) -> None:
    res = matrix.vf16_write_and_append_verified_bool_int_and_negative_size_confusion(tmp_path)
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-17 (Area D): Read verification ignores mismatched observation path/action/capability, and PlanValidator records spec.name as capability",
)
def test_vf17_read_verification_and_validator_provenance_must_bind_capability_action_and_resource(tmp_path: Path) -> None:
    res = matrix.vf17_read_verification_ignores_mismatched_resource_action_and_validator_capability_label(tmp_path)
    assert res["validator_recorded_capability"] == "filesystem.write"
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-18 (Area D): Unsupported delete and model-proposed read for rename pass schema_keys(['content']) and complete Goal without effect",
)
def test_vf18_mutation_goals_must_not_complete_when_only_read_was_verified(tmp_path: Path) -> None:
    res = matrix.vf18_unsupported_mutation_and_model_read_satisfy_goal_without_effect(tmp_path)
    assert res["det_delete_goal_status"] != "completed"
    assert res["model_rename_goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-19 (R21-C07 / Area C): Error-shaped observation {'error': ..., 'status': 404} without 'ok' passes non_empty (memory on/off) and schema_keys",
)
def test_vf19_r21_c07_error_shaped_observation_without_ok_flag_must_not_verify_or_promote_knowledge(tmp_path: Path) -> None:
    res = matrix.vf19_r21_c07_error_shaped_without_ok_flag(tmp_path)
    assert res["mem_on_goal_status"] != "completed"
    assert res["mem_off_task_status"] != "completed"
    assert res["schema_keys_goal_status"] != "completed"
    assert "prefer" not in res["mem_on_guidance_categories"]


@pytest.mark.xfail(
    strict=True,
    reason="VF-20 (Area C): Error envelopes with ok=0, ok='false', success=False, or status='error' pass structural policies and strict `ok is False` gates",
)
def test_vf20_non_boolean_and_domain_error_envelopes_must_fail_verification(tmp_path: Path) -> None:
    res = matrix.vf20_error_envelopes_falsy_ok_zero_and_success_false(tmp_path)
    assert res["passed_variants"] == []


@pytest.mark.xfail(
    strict=True,
    reason="VF-21 (Area B): validate_verification_spec and engine._verify silently accept and ignore unexpected constraints in verification.args",
)
def test_vf21_unexpected_verification_parameters_must_fail_closed(tmp_path: Path) -> None:
    res = matrix.vf21_unexpected_verification_args_silently_ignored(tmp_path)
    assert res["plan_schema_accepted_unexpected_args"] is False
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-22 (Area B): Stored schema_keys with str keys iterates characters, and int keys crashes _verify() after mutation without recovery fence",
)
def test_vf22_malformed_stored_schema_keys_args_must_fail_closed_and_fence_mutations(tmp_path: Path) -> None:
    res = matrix.vf22_malformed_schema_keys_args_string_pass_and_unfenced_mutation_crash(tmp_path)
    assert res["string_keys_step_status"] != "succeeded"
    assert res["int_keys_raised"] is None
    assert res["non_idempotent_calls"] <= 1


@pytest.mark.xfail(
    strict=True,
    reason="VF-23 (Area B/D): Unexpected retry exception leaves stale Attempt-1 observation on failed step, and stale cached reads pass schema_keys",
)
def test_vf23_failed_retry_must_clear_stale_observation_and_reject_stale_snapshots(tmp_path: Path) -> None:
    res = matrix.vf23_stale_observation_retained_on_unexpected_retry_error_and_stale_read(tmp_path)
    assert res["retry_failed_step_retained_stale_result"] is None
    assert res["stale_cache_goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-24 (Area D): write_verified and append_verified trust executor self-report even when target file was never created on disk",
)
def test_vf24_mutating_executor_must_not_self_verify_without_disk_effect(tmp_path: Path) -> None:
    res = matrix.vf24_executor_self_verifies_write_and_append_without_disk_effect(tmp_path)
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-25 (Area A): StdlibHttpTransport.get(resp.read(max_bytes + 1)) suppresses IncompleteRead on truncated Content-Length stream",
)
def test_vf25_interrupted_http_read_shorter_than_content_length_must_not_verify(tmp_path: Path) -> None:
    res = matrix.vf25_interrupted_http_stream_truncated_body_passes_verification(tmp_path)
    assert res["goal_status"] != "completed"


@pytest.mark.xfail(
    strict=True,
    reason="VF-26 (Area D): write_verified and append_verified verify byte length only, passing when equal-length corrupted bytes are written",
)
def test_vf26_corrupted_equal_length_write_and_append_must_not_verify(tmp_path: Path) -> None:
    res = matrix.vf26_corrupted_same_length_write_and_append_pass_verification(tmp_path)
    assert res["goal_status"] != "completed"


# ===========================================================================
# Part 2: Enforced Verification-Boundary Controls (VC-01 .. VC-12)
# ===========================================================================


def test_vc01_unknown_verification_policy_on_read_step_fails_closed(tmp_path: Path) -> None:
    """VC-01: Unknown policy name on a read-only step fails closed in _verify()."""
    (tmp_path / "sandbox").mkdir()
    (tmp_path / "sandbox" / "doc.txt").write_text("hello", encoding="utf-8")
    step = PlanStep(
        index=0,
        intent="read doc",
        capability="filesystem.read",
        action="read",
        scope="filesystem:read",
        params={"path": "doc.txt"},
        verification=VerificationPolicy("nonexistent_policy"),
    )
    with closing(matrix._build(tmp_path, planner=matrix.FixedPlanner([step], {"filesystem.read"}))) as engine:
        goal = engine.submit_goal("read doc.txt")
        engine.run_goal(goal.id)
        task = matrix._last_task(engine, goal.id)
        events = [e.kind for e in engine.storage.list_events(task.id)]
        assert task.status == TaskStatus.FAILED
        assert task.steps[0].status == StepStatus.FAILED
        assert "verification.passed" not in events
        assert "verification.failed" in events


def test_vc02_undeclared_mutation_with_unknown_policy_refused_before_direct_execution(tmp_path: Path) -> None:
    """VC-02: In-memory planned mutation with default_verification=None and unknown policy is refused pre-execution."""

    class UndeclaredMut:
        name = "control.undeclared_mut"
        description = "undeclared mutation control"
        actions = [
            ActionSpec(
                name="mutate",
                description="mutate",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                default_verification=None,
            )
        ]

        def __init__(self) -> None:
            self.called = 0

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            self.called += 1
            return {"ok": True}

    cap = UndeclaredMut()
    step = PlanStep(
        index=0,
        intent="mutate",
        capability="control.undeclared_mut",
        action="mutate",
        scope="filesystem:write",
        params={},
        verification=VerificationPolicy("unknown_policy"),
    )
    with closing(
        matrix._build(tmp_path, planner=matrix.FixedPlanner([step], {"control.undeclared_mut"}), policy=matrix._policy(write=True))
    ) as engine:
        engine.registry.register(cap)
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("mutate")
        engine.run_goal(goal.id)
        task = matrix._last_task(engine, goal.id)
        events = [e.kind for e in engine.storage.list_events(task.id)]
        assert cap.called == 0
        assert task.status == TaskStatus.FAILED
        assert "verification.refused" in events
        assert "capability.executed" not in events


def test_vc03_registry_write_verified_upgrades_weak_plan_across_human_approval_resume(tmp_path: Path) -> None:
    """VC-03: Registry default_verification upgrades weak mutation policy and survives human approval + resume."""
    step = PlanStep(
        index=0,
        intent="write report",
        capability="filesystem.write",
        action="write",
        scope="filesystem:write",
        params={"path": "out.txt", "content": "verified payload", "overwrite": True},
        verification=VerificationPolicy("non_empty"),
    )
    policy = matrix._policy(write=True)
    policy.risk_approve = {"high"}
    with closing(
         build_engine_with_pending_approval(tmp_path, matrix.FixedPlanner([step], {"filesystem.write"}), policy)
    ) as engine:
        goal = engine.submit_goal("write out.txt")
        g1 = engine.run_goal(goal.id)
        assert g1.status == GoalStatus.BLOCKED
        req = engine.approval_store.list_requests()[0]
        engine.resolve_approval_request(req.approval_id, ApprovalOutcome.APPROVED, actor="user:auditor")
        g2 = engine.run_goal(goal.id)
        task = matrix._last_task(engine, goal.id)
        assert g2.status == GoalStatus.COMPLETED
        assert task.steps[0].verification.policy == "write_verified"
        assert (tmp_path / "sandbox" / "out.txt").read_text(encoding="utf-8") == "verified payload"


def build_engine_with_pending_approval(root: Path, planner: Any, policy: Any) -> Any:
    from arion.bootstrap import build_engine

    sandbox = root / "sandbox"
    sandbox.mkdir(parents=True, exist_ok=True)
    return build_engine(
        root / "arion.db",
        sandbox,
        planner=planner,
        policy=policy,
        approval_handler=PendingApprovalHandler(),
        model_config=matrix.OFFLINE_MODEL_CONFIG,
    )


def test_vc04_write_verified_rejects_byte_size_mismatch_and_creates_recovery_gate(tmp_path: Path) -> None:
    """VC-04: write_verified fails closed on byte-length mismatch and triggers recovery for non-retry-safe mutation."""

    class ShortWriteCap:
        name = "control.short_write"
        description = "reports truncated write byte count"
        actions = [
            ActionSpec(
                name="write",
                description="write",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                resource_kind="filesystem:path",
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}, "content": {"type": "string", "required": True}},
                default_verification={"policy": "write_verified", "args": {}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {"written": True, "path": params["path"], "size": 2}  # expected 10

    step = PlanStep(
        index=0,
        intent="write",
        capability="control.short_write",
        action="write",
        scope="filesystem:write",
        params={"path": "f.txt", "content": "0123456789"},
        verification=VerificationPolicy("write_verified"),
    )
    with closing(
        matrix._build(tmp_path, planner=matrix.FixedPlanner([step], {"control.short_write"}), policy=matrix._policy(write=True))
    ) as engine:
        engine.registry.register(ShortWriteCap())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("short write")
        engine.run_goal(goal.id)
        task = matrix._last_task(engine, goal.id)
        recoveries = engine.recovery_store.list_recoveries(goal_id=goal.id)
        assert task.status == TaskStatus.FAILED
        assert task.steps[0].attempts == 1
        assert len(recoveries) == 1


def test_vc05_append_verified_rejects_broken_size_arithmetic_and_creates_recovery_gate(tmp_path: Path) -> None:
    """VC-05: append_verified fails closed when size != prior_size + appended_bytes."""

    class BadArithmeticAppendCap:
        name = "control.bad_append"
        description = "reports inconsistent append size"
        actions = [
            ActionSpec(
                name="append",
                description="append",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                resource_kind="filesystem:path",
                resource_param="path",
                param_schema={"path": {"type": "string", "required": True}, "content": {"type": "string", "required": True}},
                default_verification={"policy": "append_verified", "args": {}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            return {"appended": True, "path": params["path"], "prior_size": 10, "appended_bytes": 4, "size": 12}

    step = PlanStep(
        index=0,
        intent="append",
        capability="control.bad_append",
        action="append",
        scope="filesystem:write",
        params={"path": "log.txt", "content": "ABCD"},
        verification=VerificationPolicy("append_verified"),
    )
    with closing(
        matrix._build(tmp_path, planner=matrix.FixedPlanner([step], {"control.bad_append"}), policy=matrix._policy(write=True))
    ) as engine:
        engine.registry.register(BadArithmeticAppendCap())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("bad append")
        engine.run_goal(goal.id)
        task = matrix._last_task(engine, goal.id)
        recoveries = engine.recovery_store.list_recoveries(goal_id=goal.id)
        assert task.status == TaskStatus.FAILED
        assert task.steps[0].attempts == 1
        assert len(recoveries) == 1


def test_vc06_observation_contract_rejects_non_mapping_non_string_keys_cycles_and_oversize() -> None:
    """VC-06: normalize_observation rejects structural contract violations before _verify()."""
    with pytest.raises(ObservationContractError):
        normalize_observation(["not", "a", "dict"])  # type: ignore[arg-type]
    with pytest.raises(ObservationContractError):
        normalize_observation({"nested": {1: "int_key"}})  # type: ignore[dict-item]
    cyclic: dict[str, Any] = {}
    cyclic["self"] = cyclic
    with pytest.raises(ObservationContractError):
        normalize_observation(cyclic)
    with pytest.raises(ObservationContractError):
        normalize_observation({"payload": "x" * 200}, max_bytes=64)


def test_vc07_http_capability_rejects_oversize_body_redirect_escape_loops_and_credentials() -> None:
    """VC-07: HttpGetCapability fails closed with CapabilityError on containment violations."""
    origin = "https://api.example.test"
    routes = {
        f"{origin}/big": HttpResponse(status=200, body="x" * 100),
        f"{origin}/escape": HttpResponse(status=302, headers={"location": "https://evil.example.test/x"}, body=""),
        f"{origin}/loop": HttpResponse(status=302, headers={"location": f"{origin}/loop"}, body=""),
    }
    cap = HttpGetCapability(transport=FakeTransport(routes), allowed_origins={origin}, max_bytes=32)
    with pytest.raises(CapabilityError, match="exceeded max_bytes"):
        cap.execute("get", {"url": f"{origin}/big"})
    with pytest.raises(CapabilityError, match="redirect escaped"):
        cap.execute("get", {"url": f"{origin}/escape"})
    with pytest.raises(CapabilityError, match="too many redirects"):
        cap.execute("get", {"url": f"{origin}/loop"})
    with pytest.raises(CapabilityError, match="credentials"):
        cap.execute("get", {"url": "https://user:secret@api.example.test/x"})


def test_vc08_dual_http_timeout_fails_single_cycle_without_verification_passed(tmp_path: Path) -> None:
    """VC-08: Pure transport timeout on all attempts fails the cycle-1 task without emitting verification.passed."""
    origin = "https://api.example.test"
    url = f"{origin}/v1/timeout"
    tr = matrix.SequenceHttpTransport([
        CapabilityError("http get failed: timed out"),
        CapabilityError("http get failed: timed out"),
    ])
    with closing(matrix._build(tmp_path, policy=matrix._policy(origins={origin}))) as engine:
        engine.registry.register(HttpGetCapability(transport=tr, allowed_origins={origin}))
        goal = engine.submit_goal(f"fetch {url}")
        engine.run_goal(goal.id)
        task = matrix._last_task(engine, goal.id)
        events = [e.kind for e in engine.storage.list_events(task.id)]
        assert task.status == TaskStatus.FAILED
        assert task.steps[0].attempts == 2
        assert "verification.passed" not in events


def test_vc09_non_retry_safe_verification_failure_does_not_retry(tmp_path: Path) -> None:
    """VC-09: When _verify() fails on a retry_safe=False action, the engine never retries it."""
    calls = 0

    class OnceMutator:
        name = "control.once_mut"
        description = "non-retry-safe mutator failing verification"
        actions = [
            ActionSpec(
                name="write",
                description="write",
                required_scope="filesystem:write",
                risk="low",
                side_effects="mutating",
                retry_safe=False,
                default_verification={"policy": "write_verified", "args": {}},
            )
        ]

        def execute(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
            nonlocal calls
            calls += 1
            return {"written": False, "size": 0}

    step = PlanStep(
        index=0,
        intent="write",
        capability="control.once_mut",
        action="write",
        scope="filesystem:write",
        params={"content": "abc"},
        max_attempts=3,
        verification=VerificationPolicy("write_verified"),
    )
    with closing(
        matrix._build(tmp_path, planner=matrix.FixedPlanner([step], {"control.once_mut"}), policy=matrix._policy(write=True))
    ) as engine:
        engine.registry.register(OnceMutator())
        engine.world_monitor.observe("registered_capabilities", sorted(engine.registry.list()), source="system")
        goal = engine.submit_goal("once mut")
        engine.run_goal(goal.id)
        task = matrix._last_task(engine, goal.id)
        assert calls == 1
        assert task.steps[0].attempts == 1
        assert task.status == TaskStatus.FAILED


def test_vc10_filesystem_read_rejects_invalid_utf8_binary_before_verification(tmp_path: Path) -> None:
    """VC-10: FilesystemReadCapability._read raises CapabilityError on invalid UTF-8 bytes."""
    sb = tmp_path / "sandbox"
    sb.mkdir()
    (sb / "binary.dat").write_bytes(b"\xff\xfe\x00\x81")
    cap = FilesystemReadCapability(sb)
    with pytest.raises(CapabilityError, match="not a text file"):
        cap.execute("read", {"path": "binary.dat"})


def test_vc11_valid_write_followed_by_append_verifies_and_persists_exact_bytes(tmp_path: Path) -> None:
    """VC-11: Built-in filesystem.write + filesystem.append pass write_verified and append_verified cleanly."""
    steps = [
        PlanStep(
            index=0,
            intent="write header",
            capability="filesystem.write",
            action="write",
            scope="filesystem:write",
            params={"path": "journal.txt", "content": "HEADER\n", "overwrite": True},
            verification=VerificationPolicy("write_verified"),
        ),
        PlanStep(
            index=1,
            intent="append entry",
            capability="filesystem.append",
            action="append",
            scope="filesystem:write",
            params={"path": "journal.txt", "content": "ENTRY_1\n"},
            depends_on=[0],
            verification=VerificationPolicy("append_verified"),
        ),
    ]
    with closing(
        matrix._build(
            tmp_path,
            planner=matrix.FixedPlanner(steps, {"filesystem.write", "filesystem.append"}),
            policy=matrix._policy(write=True),
        )
    ) as engine:
        goal = engine.submit_goal("write and append journal.txt")
        final = engine.run_goal(goal.id)
        task = matrix._last_task(engine, goal.id)
        assert final.status == GoalStatus.COMPLETED
        assert task.status == TaskStatus.COMPLETED
        assert [s.status for s in task.steps] == [StepStatus.SUCCEEDED, StepStatus.SUCCEEDED]
        assert (tmp_path / "sandbox" / "journal.txt").read_text(encoding="utf-8") == "HEADER\nENTRY_1\n"


def test_vc12_plan_schema_rejects_unknown_policy_and_non_dict_or_non_string_keys_args() -> None:
    """VC-12: validate_verification_spec fails closed on unknown policy, non-dict args, and non-string keys."""
    with pytest.raises(PlanSchemaValidationError, match="invalid verification policy"):
        validate_verification_spec("oracle_check", {})
    with pytest.raises(PlanSchemaValidationError, match="invalid verification policy"):
        validate_verification_spec(123, {})
    with pytest.raises(PlanSchemaValidationError, match="verification args must be an object"):
        validate_verification_spec("non_empty", ["not", "a", "dict"])
    with pytest.raises(PlanSchemaValidationError, match="requires args.keys as a list of strings"):
        validate_verification_spec("schema_keys", {"keys": [1, 2]})
    with pytest.raises(PlanSchemaValidationError, match="requires args.keys as a list of strings"):
        validate_verification_spec("schema_keys", {"keys": "not_a_list"})

