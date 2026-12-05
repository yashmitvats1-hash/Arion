"""Agent 22 Independent Release-Candidate Validator Suite (Issue #45 / Decision D-14).

Isolated under `tests/independent/agent-22/` per Agent 1 Decision D-14 so Agent 6
and Agent 28 can run it directly against `candidate/reliability-2026-12-05`:

    ARION_CANDIDATE_GATE=1 pytest -q tests/independent/agent-22/test_issue45_http_verification_validator.py
    # or:
    pytest -q --runxfail tests/independent/agent-22/test_issue45_http_verification_validator.py

On `main@77dad38`, unresolved baseline defects are marked `xfail(strict=True)`
(reported as unresolved defects per Issue #45 Rule 5, never as passes) unless
`ARION_CANDIDATE_GATE=1` is set, in which case all 38 checks execute as strict
ordinary assertions with zero xfails.
"""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from typing import Any

import pytest

_CANDIDATE_MODE = os.environ.get("ARION_CANDIDATE_GATE") == "1"


def _load_issue45_audit_module():
    probe_path = (
        Path(__file__).resolve().parents[3]
        / "docs"
        / "coordination"
        / "agent-evidence"
        / "agent-22"
        / "run_issue45_http_verification_audit.py"
    )
    spec = importlib.util.spec_from_file_location("agent22_issue45_audit", probe_path)
    assert spec is not None and spec.loader is not None, f"Missing probe: {probe_path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

# Cases that already pass on main@77dad38 (positive controls & existing guards):
_PASSES_ON_MAIN = frozenset({
    "D1_03_http204_empty_body_2xx",
    "D3_missing_status",
    "D5_missing_required_key_control",
})

ALL_CASE_IDS = (
    "D1_01_http200_declared_http_status_ok",
    "D1_02_http200_http_get_default",
    "D1_03_http204_empty_body_2xx",
    "D1_04_http204_rejected_when_bounds_200_only",
    "D2_http_100_valid_json_body",
    "D2_http_302_valid_json_body",
    "D2_http_400_valid_json_body",
    "D2_http_403_valid_json_body",
    "D2_http_404_valid_json_body",
    "D2_http_429_valid_json_body",
    "D2_http_500_valid_json_body",
    "D2_http_503_valid_json_body",
    "D3_missing_status",
    "D3_null_status",
    "D3_str_status_200",
    "D3_bool_status_true",
    "D3_float_status_200",
    "D3_null_body_with_200",
    "D3_truncated_tcp_content_length_200",
    "D3_redirect_json_to_html_login_wall",
    "D4_r21_c07_error_and_404",
    "D4_error_only_no_status_no_ok",
    "D4_error_with_string_status",
    "D4_ok_false_with_status_200",
    "D4_ok_int_zero",
    "D4_ok_str_false",
    "D4_success_false_envelope",
    "D5_missing_keys_arg_r21_c07b",
    "D5_empty_keys_list",
    "D5_blank_key_string",
    "D5_string_keys_iterated_chars",
    "D5_missing_required_key_control",
    "D5_int_keys_no_uncaught_typeerror",
    "D6_01_plan_validator_cannot_weaken_http_get",
    "D6_02_direct_step_non_empty_override_http500",
    "D6_03_rehydrated_sqlite_non_empty_override_http500",
    "D6_04_proposer_widens_http_status_bounds_599",
    "D6_05_proposer_bool_min_false_on_status_0",
)


@pytest.fixture(scope="module")
def audit_results() -> dict[str, dict[str, Any]]:
    import arion
    repo_root = Path(arion.__file__).resolve().parents[1]
    mod = _load_issue45_audit_module()
    report = mod._run_suite(repo_root)
    by_id = {c["id"]: c for c in report["cases"]}
    assert tuple(by_id.keys()) == ALL_CASE_IDS
    return by_id


def _param_cases():
    params = []
    for cid in ALL_CASE_IDS:
        marks = ()
        if not _CANDIDATE_MODE and cid not in _PASSES_ON_MAIN:
            marks = (
                pytest.mark.xfail(
                    strict=True,
                    reason=f"Agent-22 Issue #45 unresolved on main@77dad38: {cid}",
                ),
            )
        params.append(pytest.param(cid, id=cid, marks=marks))
    return params


@pytest.mark.parametrize("case_id", _param_cases())
def test_agent22_issue45_http_verification_gate(
    case_id: str, audit_results: dict[str, dict[str, Any]]
) -> None:
    row = audit_results[case_id]
    assert row["executed"] is True, f"Target code path did not execute: {row}"
    assert row["verdict"] == "PASS", f"{case_id} failed ({row['verdict']}): {row}"
