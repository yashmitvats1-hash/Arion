#!/usr/bin/env bash
# Fresh-06 Round 6 / E7 — whole-suite runs in the declared mode and in the CI proposal's mode.
#
# usage: round6_fullsuite.sh [WORKDIR] [RUNS]
#   WORKDIR  directory built by round6_setup.sh     (default /tmp/fresh06-round6)
#   RUNS     space-separated subset of P-clean R-clean P-ci R-ci   (default: all four)
#
# M-CLEAN (declared): venv with pytest only, `arion` NOT installed, cwd = tree root, no
#   PYTHONPATH, tree configuration in force:
#     python -m pytest -p no:cacheprovider -rA --junitxml=<run>.xml
# M-CI (Agent 27's proposal): the same, plus an editable install of the tree under test.
# Counts from the two modes are reported separately and never pooled.
set -u
W="${1:-/tmp/fresh06-round6}"
RUNS="${2:-P-clean R-clean P-ci R-ci}"
L="$W/logs"
mkdir -p "$L"

run_one() { # label tree py
  local label="$1" tree="$2" py="$3"
  local log="$L/e7-$label.log" xml="$L/e7-$label.xml"
  local start end secs rc final
  start=$(date +%s.%N)
  ( cd "$W/$tree" && env -u PYTHONPATH "$py" -m pytest -p no:cacheprovider -rA --junitxml="$xml" ) > "$log" 2>&1
  rc=$?
  end=$(date +%s.%N); secs=$(python3 -c "print(f'{$end-$start:.2f}')")
  final=$(grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed|xpassed)|=+ .*(passed|failed|error|skipped|xfailed).* =+$" "$log" | tail -n 1 | sed -E 's/=+//g; s/^ +//; s/ +$//' | cut -c1-110)
  [ -n "$final" ] || final="(no pytest result line)"
  printf '%s\ttree=%s\tpy=%s\texit=%s\t%s s\t%s\n' "$label" "$tree" "$py" "$rc" "$secs" "$final" | tee -a "$L/e7-summary.tsv"
  # every non-passing node, with its reason
  {
    echo "### $label"
    grep -E "^(FAILED|ERROR|SKIPPED|XFAIL|XPASS) " "$log" | cut -c1-230
    echo
  } >> "$L/e7-nonpassing.txt"
  # JUnit totals as an independent cross-check of the count line
  python3 - "$xml" "$label" <<'PY' | tee -a "$L/e7-junit.tsv"
import sys, xml.etree.ElementTree as ET
tree = ET.parse(sys.argv[1]).getroot()
suites = [tree] if tree.tag == "testsuite" else list(tree.iter("testsuite"))
tests = failures = errors = skipped = 0
for s in suites:
    tests += int(s.get("tests", 0)); failures += int(s.get("failures", 0))
    errors += int(s.get("errors", 0)); skipped += int(s.get("skipped", 0))
print(f"{sys.argv[2]}\ttests={tests}\tfailures={failures}\terrors={errors}\tskipped={skipped}")
PY
}

printf 'run\ttree\tinterpreter\texit\tseconds\tfinal_line\n' > "$L/e7-summary.tsv"
printf 'run\tjunit_tests\tjunit_failures\tjunit_errors\tjunit_skipped\n' > "$L/e7-junit.tsv"
: > "$L/e7-nonpassing.txt"
for r in $RUNS; do
  case "$r" in
    P-clean) run_one P-clean P "$W/venv/bin/python" ;;
    R-clean) run_one R-clean R "$W/venv/bin/python" ;;
    P-ci)    run_one P-ci    P "$W/venv_ci/bin/python" ;;
    R-ci)    run_one R-ci    R "$W/venv_ci_r/bin/python" ;;
    *) echo "unknown run $r" ;;
  esac
done
echo
echo "=== non-passing nodes ==="
cat "$L/e7-nonpassing.txt"
echo "E7_DONE"
