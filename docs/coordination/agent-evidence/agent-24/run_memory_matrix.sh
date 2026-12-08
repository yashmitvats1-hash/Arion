#!/usr/bin/env bash
# Agent 24 — Issue #79 memory-integrity ordered matrix runner.
#
# Usage:
#   run_memory_matrix.sh <tree-to-measure> [python-executable]
#   run_memory_matrix.sh --list
#
# <tree-to-measure> is any directory that contains `arion/` (a clean export made
# with `git archive <sha> | tar -x -C <dir>`, or a checkout). The script never
# imports `arion` from the Agent 24 branch checkout: it copies the six test
# modules into a throwaway runner directory, runs pytest from there with
# PYTHONPATH=<tree>, and asserts ARION_EXPECT_ROOT inside every gate, so the
# measured code is always the tree you named — never the session checkout.
#
# Output: one PASSED/FAILED line per matrix gate in remediation order, the
# overall counts, and a non-zero exit when any gate fails. `--runxfail` is
# always used: a strict xfail is not a pass (Issue #79 §5).

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MATRIX="$HERE/memory-integrity-ordered-matrix.json"
REPO="$(cd "$HERE/../../../.." && pwd)"

if [ "${1:-}" = "--list" ]; then
  python3 - "$MATRIX" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
for r in m["rows"]:
    print(f'{r["order"]:>3}. {r["gate"]:<12} {r["node_id"]}')
PY
  exit 0
fi

if [ $# -lt 1 ]; then
  echo "usage: $0 <tree-to-measure> [python] | --list" >&2
  exit 2
fi

TREE="$(cd "$1" && pwd)"
PY="${2:-python3}"
if [ ! -d "$TREE/arion" ]; then
  echo "error: $TREE does not contain arion/ — pass an export of the SHA under test" >&2
  exit 2
fi

RUNNER="$(mktemp -d /tmp/a24-matrix-XXXXXX)"
trap 'rm -rf "$RUNNER"' EXIT
mkdir -p "$RUNNER/tests/independent/agent-24"
cp "$REPO/tests/test_agent24_poisoning_and_correction.py" \
   "$REPO/tests/test_agent24_memory_admission_provenance.py" "$RUNNER/tests/"
cp "$REPO/tests/independent/agent-24/"test_agent24_*.py "$RUNNER/tests/independent/agent-24/"

NODES="$(python3 - "$MATRIX" <<'PY'
import json, sys
print(" ".join(r["node_id"] for r in json.load(open(sys.argv[1]))["rows"]))
PY
)"

echo "tree under test : $TREE"
echo "imported arion  : $(cd "$RUNNER" && PYTHONPATH="$TREE" "$PY" -c 'import arion; print(arion.__file__)')"
echo "python          : $("$PY" -V 2>&1)"
echo "matrix          : $MATRIX"
echo "mode            : --runxfail (ordinary execution)"
echo

cd "$RUNNER" || exit 3
PYTHONPATH="$TREE" ARION_EXPECT_ROOT="$TREE" "$PY" -m pytest --runxfail \
  -p no:cacheprovider -q -rA --tb=line $NODES
rc=$?
echo
echo "exit=$rc  (0 = every matrix gate and control passed on $TREE)"
exit $rc
