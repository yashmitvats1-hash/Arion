#!/usr/bin/env python3
"""Run Arion's focused security, containment, recovery, and outcome-truth suites.

Unlike PR #27's hardcoded 23-file list (where 16 files do not exist on `main`
77dad38e and abort pytest with exit code 4), this runner separates:
  * CORE_REQUIRED: baseline safety/recovery/verification/audit suites that MUST
    exist on every branch. Missing any file here fails closed (exit 2).
  * CANDIDATE_SUITES: remediation and Round 2.1/2.2/3 suites introduced on
    the canonical reliability base (PR #25 / PR #30) plus the CI contract test.
    Every file present in the current checkout is executed automatically;
    absent files are reported explicitly. Pass `--require-candidate-suites` to
    fail closed if any candidate suite is missing.
  * OPTIONAL_PORT_SUITES: selective test suites from sibling candidates (e.g.
    PR #31 interrupted-step/revalidation and Agent 3 contract suites) that run
    automatically whenever present without blocking `--require-candidate-suites`
    if renamed during Agent 6's canonical port.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

CORE_REQUIRED: tuple[str, ...] = (
    # Authorization, approvals, boundaries
    "tests/test_authz.py",
    "tests/test_authz_resource_set.py",
    "tests/test_api_authz_unification.py",
    "tests/test_boundary_every_resource.py",
    "tests/test_url_boundary.py",
    "tests/test_approval.py",
    "tests/test_approval_compatibility_fencing.py",
    "tests/test_atomic_approval.py",
    "tests/test_fingerprint_hardening.py",
    # Capability containment & declarations
    "tests/test_capabilities.py",
    "tests/test_capability_boundary_transit.py",
    "tests/test_capability_declaration_contract.py",
    "tests/test_gitlog_capability.py",
    "tests/test_write_authorization.py",
    "tests/test_write_capability.py",
    "tests/test_write_execution.py",
    "tests/test_append_authorization.py",
    "tests/test_append_capability.py",
    "tests/test_append_execution.py",
    "tests/test_irreversible_mutation_locking.py",
    # Recovery, crash consistency, fencing, scheduling, skipping
    "tests/test_recovery_fencing.py",
    "tests/test_atomic_recovery_acknowledgement.py",
    "tests/test_persistence_crash_consistency.py",
    "tests/test_checkpoint_retention.py",
    "tests/test_scheduler_restart.py",
    "tests/test_cross_goal_concurrency.py",
    "tests/test_step_skipped.py",
    "tests/test_replanning.py",
    "tests/test_task_lifecycle_fencing.py",
    "tests/test_plan_version_completion_fencing.py",
    "tests/test_plan_version_failure_fencing.py",
    # Verification, memory security, poisoning, Issue #18 gates
    "tests/test_verification_authority.py",
    "tests/test_verification_engine_authority.py",
    "tests/test_memory_security.py",
    "tests/test_poisoning.py",
    "tests/test_sensitive_error_boundary.py",
    "tests/test_issue18_audit_regressions.py",
)

CANDIDATE_SUITES: tuple[str, ...] = (
    # PR #25 / F05 / F06 / F10 containment & crash integrity
    "tests/test_cleanup_isolation.py",
    "tests/test_git_metadata_aliases.py",
    "tests/test_git_metadata_containment.py",
    "tests/test_git_metadata_read_substitution.py",
    "tests/test_git_worktree_indirection.py",
    "tests/test_generic_git_metadata_boundary.py",
    "tests/test_git_meta_robustness.py",
    "tests/test_path_component_substitution.py",
    "tests/test_read_list_descriptor_containment.py",
    "tests/test_root_anchoring.py",
    "tests/test_write_tempfile_safety.py",
    "tests/test_staging_publish_interposition.py",
    "tests/test_write_result_semantics.py",
    "tests/test_mutation_crash_integrity.py",
    "tests/test_mutation_intent_interface.py",
    "tests/test_mutation_recovery_invariant.py",
    "tests/test_journal_interface_adapters.py",
    "tests/test_recovery_ack_fresh_authorization.py",
    "tests/test_sqlite_durability_contract.py",
    # PR #30 / Issue #22 / Round 2.1 / Round 2.2 / Round 3 suites
    "tests/test_f01_unsupported_intents.py",
    "tests/test_f02_goal_plan_coverage.py",
    "tests/test_f03_skipped_work.py",
    "tests/test_f04_http_status_verification.py",
    "tests/test_f07_approval_payload_binding.py",
    "tests/test_f08_redirect_policy_boundary.py",
    "tests/test_f09_provider_bounded_read.py",
    "tests/test_f10_crash_recovery_verification.py",
    "tests/test_f11_closed_declaration_taxonomy.py",
    "tests/test_f12_finite_observation_contract.py",
    "tests/test_false_success_memory_invariant.py",
    "tests/test_round21_outcome_truth.py",
    "tests/test_round22_false_success_loop.py",
    "tests/test_round3_coordination_gates.py",
    # CI lane contract suite (Agent 27)
    "tests/test_ci_reproducibility_contract.py",
)

OPTIONAL_PORT_SUITES: tuple[str, ...] = (
    # PR #62 canonical candidate suites (Agent 6 Round 4 port)
    "tests/test_canonical_outcome_contract.py",
    "tests/test_false_success_end_to_end.py",
    "tests/test_round3_release_gates.py",
    # Selective requirements from PR #31 (baa315b8 / 4346f1fa / 9ad860fa) and Agent 3 (f10fda73)
    "tests/test_r22_c08_interrupted_steps.py",
    "tests/test_memory_legacy_revalidation.py",
    "tests/test_r3_g03_denial_provenance.py",
    "tests/test_r3_g04_goal_terminal_on_refused_work.py",
    "tests/test_round2_outcome_truth.py",
    "tests/test_round2_retrieval_provenance.py",
    "tests/test_round2_strategy_outcome_achievement.py",
    "tests/test_round3_learning_path_gates.py",
    # Independent validator suites (Agent 19 #58, Agent 22 #57, Agent 29 #59) — auto-run when ported
    "docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py",
    "tests/test_agent22_http_verification_authority.py",
    "tests/independent/agent-22/test_issue45_http_verification_validator.py",
    "tests/harness/test_subprocess_gate_integrity.py",
    "tests/harness/test_harness_integrity.py",
)


def resolve_suites(
    repo_root: pathlib.Path,
    *,
    require_candidate_suites: bool = False,
) -> tuple[list[str], list[str], list[str], list[str]]:
    """Return (selected, missing_required, present_candidate, absent_candidate)."""
    missing_core = [p for p in CORE_REQUIRED if not (repo_root / p).is_file()]
    present_core = [p for p in CORE_REQUIRED if (repo_root / p).is_file()]
    present_candidate = [p for p in CANDIDATE_SUITES if (repo_root / p).is_file()]
    absent_candidate = [p for p in CANDIDATE_SUITES if not (repo_root / p).is_file()]
    present_optional = [p for p in OPTIONAL_PORT_SUITES if (repo_root / p).is_file()]
    selected = present_core + present_candidate + present_optional
    if require_candidate_suites and absent_candidate:
        missing_core = missing_core + absent_candidate
    return selected, missing_core, present_candidate, absent_candidate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run focused Arion security/recovery pytest suites.")
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
    )
    parser.add_argument("--junitxml", default=None, help="Write JUnit XML report to path")
    parser.add_argument(
        "--require-candidate-suites",
        action="store_true",
        help="Fail closed if any candidate remediation suite is absent",
    )
    parser.add_argument("--list-only", action="store_true", help="Print resolved manifest JSON and exit")
    args = parser.parse_args(argv)

    selected, missing, present_cand, absent_cand = resolve_suites(
        args.repo_root,
        require_candidate_suites=args.require_candidate_suites,
    )
    present_opt = [p for p in OPTIONAL_PORT_SUITES if (args.repo_root / p).is_file()]
    absent_opt = [p for p in OPTIONAL_PORT_SUITES if not (args.repo_root / p).is_file()]
    summary = {
        "core_count": len(CORE_REQUIRED),
        "selected_count": len(selected),
        "present_candidate_count": len(present_cand),
        "absent_candidate_count": len(absent_cand),
        "present_optional_port_count": len(present_opt),
        "absent_optional_port_count": len(absent_opt),
        "missing_required": missing,
        "selected": selected,
        "absent_candidate": absent_cand,
        "present_optional_port": present_opt,
        "absent_optional_port": absent_opt,
    }
    if args.list_only:
        print(json.dumps(summary, indent=2))
        return 2 if missing else 0

    if missing:
        print("FAIL: missing required focused test suites:", file=sys.stderr)
        for p in missing:
            print(f"  - {p}", file=sys.stderr)
        return 2

    print(
        f"Running {len(selected)} focused suites "
        f"(core={len(CORE_REQUIRED)}, candidate_present={len(present_cand)}, "
        f"candidate_absent={len(absent_cand)}, optional_port_present={len(present_opt)})."
    )
    cmd = [sys.executable, "-m", "pytest", "-ra", "-p", "no:cacheprovider"]
    if args.junitxml:
        cmd.append(f"--junitxml={args.junitxml}")
    cmd.extend(selected)
    proc = subprocess.run(cmd, cwd=str(args.repo_root), check=False)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
