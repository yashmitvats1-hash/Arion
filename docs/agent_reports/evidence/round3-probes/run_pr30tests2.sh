#!/bin/bash
# Per-test outcomes (-rA) of this branch's F01-F12 / false-success / audit tests on four trees.
run() { # name dir
  ( cd "$2" && PYTHONPATH="$2" /tmp/r3venv/bin/python -m pytest -rA -p no:cacheprovider --continue-on-collection-errors \
      tests/test_f01_unsupported_intents.py tests/test_f02_goal_plan_coverage.py \
      tests/test_f03_skipped_work.py tests/test_f04_http_status_verification.py \
      tests/test_f07_approval_payload_binding.py tests/test_f08_redirect_policy_boundary.py \
      tests/test_f09_provider_bounded_read.py tests/test_f10_crash_recovery_verification.py \
      tests/test_f11_closed_declaration_taxonomy.py tests/test_f12_finite_observation_contract.py \
      tests/test_false_success_memory_invariant.py tests/test_issue18_audit_regressions.py \
      tests/test_verification_engine_authority.py \
      > /tmp/r3/pr30rA-$1.txt 2>&1; echo "$1 exit=$? $(grep -E 'passed|failed|error' /tmp/r3/pr30rA-$1.txt | tail -1)" )
}
run mine /tmp/r3/wt/mine
run a3r3 /tmp/r3/wt5/a3r3
run a10  /tmp/r3/wt5/a10
run a6r3 /tmp/r3/wt4/a6r3
echo "rA done"
