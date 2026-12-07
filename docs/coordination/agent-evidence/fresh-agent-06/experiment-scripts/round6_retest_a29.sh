#!/usr/bin/env bash
# Fresh-06 Round 6 / E1 — independent re-test of Agent 29's eight detector gates.
#
# usage: round6_retest_a29.sh [WORKDIR]
#   WORKDIR  the directory built by round6_setup.sh   (default /tmp/fresh06-round6)
#
# Declared runner mode M-CLEAN: disposable venv with pytest only, `arion` NOT
# installed, cwd = exported tree root, no PYTHONPATH, tree configuration in force
# (`python -m pytest -p no:cacheprovider -rA --tb=short --junitxml=<run>.xml <paths>`).
# Nothing is written to the repository; every tree is a `git archive` export.
set -u
W="${1:-/tmp/fresh06-round6}"
PY="$W/venv/bin/python"
L="$W/logs"
mkdir -p "$L"
DET=tests/harness/test_pin_harness_integrity.py

run_case() { # label tree envpy paths...
  local label="$1" tree="$2" py="$3"; shift 3
  local log="$L/e1-$label.log" xml="$L/e1-$label.xml"
  local start end secs rc final
  start=$(date +%s.%N)
  ( cd "$W/$tree" && env -u PYTHONPATH "$py" -m pytest -p no:cacheprovider -rA --tb=short \
      --junitxml="$xml" "$@" ) > "$log" 2>&1
  rc=$?
  end=$(date +%s.%N); secs=$(python3 -c "print(f'{$end-$start:.2f}')")
  final=$(grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed|xpassed)|passed|failed" "$log" | tail -n 1 | cut -c1-110)
  [ -n "$final" ] || final="(no pytest result line)"
  printf '%s\t%s\t%s\texit=%s\t%ss\t%s\n' "$label" "$tree" "$(basename "$(dirname "$py")")" "$rc" "$secs" "$final"
  {
    echo "### $label  tree=$tree  py=$py  paths: $*"
    echo "exit=$rc seconds=$secs"
    echo "--- per-node outcomes"
    grep -E "^(PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS) " "$log" | cut -c1-200
    echo "--- assertion / error lines"
    grep -E "^E   " "$log" | cut -c1-400 | head -n 40
    echo
  } >> "$L/e1-detail.txt"
}

: > "$L/e1-detail.txt"
printf 'case\ttree\tenv\texit\tseconds\tfinal_line\n' > "$L/e1-summary.tsv"
{
  # the eight detectors, on the defective pin and on the corrected composition
  run_case detectors-on-P Pd "$PY" "$DET"
  run_case detectors-on-R Rd "$PY" "$DET"
  # the same file under Fresh-07's canonical form (-o addopts="") as a control
  run_case detectors-on-P-addopts-empty Pd "$PY" -o addopts="" "$DET"
  # the two gate files the round-6 patch repairs, as ordinary tests
  run_case watch+lock-on-P P "$PY" tests/test_cli_scheduler_watch.py tests/test_lock_fairness_subprocess.py
  run_case watch+lock-on-R R "$PY" tests/test_cli_scheduler_watch.py tests/test_lock_fairness_subprocess.py
  # the round-5 patch's two files
  run_case capabilities-on-P P "$PY" tests/test_capabilities.py
  run_case capabilities-on-R R "$PY" tests/test_capabilities.py
  run_case issue18-on-P P "$PY" tests/test_issue18_audit_regressions.py
  run_case issue18-on-R R "$PY" tests/test_issue18_audit_regressions.py
} | tee -a "$L/e1-summary.tsv"

echo
echo "=== per-node outcomes and messages ==="
cat "$L/e1-detail.txt"
echo "E1_DONE"
