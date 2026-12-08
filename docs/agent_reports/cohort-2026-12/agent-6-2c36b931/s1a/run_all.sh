#!/usr/bin/env bash
# Agent 6 — Issue #92 S1-A reproducible evidence runner.
# Usage:  ./run_all.sh <TREE_PATH> <LABEL>
#   TREE_PATH  a clean checkout of the tree to test (do NOT point at a dirty worktree)
#   LABEL      main77dad38 | candidate5c505a4
# Both SHAs are run SEPARATELY. Results are never pooled.
set -u
TREE="${1:?usage: run_all.sh <tree> <label>}"
LABEL="${2:?usage: run_all.sh <tree> <label>}"
PY="${PYTHON:-/tmp/agent6-venv/bin/python}"
HERE="$(cd "$(dirname "$0")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$TREE"

echo "=== SOURCE ATTESTATION ==="
"$PY" -c "import arion;print('arion:',arion.__file__)"
git -C "$TREE" rev-parse HEAD
git -C "$TREE" rev-parse HEAD:arion HEAD:tests
echo "status:"; git -C "$TREE" status --porcelain || true
echo "python: $("$PY" -c 'import sys;print(sys.version.split()[0])') | pytest: $("$PY" -c 'import pytest;print(pytest.__version__)')"

echo; echo "=== TASK 2: sink matrix ==="
for case in query_and_fragment userinfo malformed_url fragment_only secret_in_query_name clean_control; do
  "$PY" "$HERE/run_sink_scan.py" --case "$case" --transport raising 2>&1 | tail -1
done
"$PY" "$HERE/run_sink_scan.py" --case query_and_fragment --transport raising --wrap chained 2>&1 | tail -1
"$PY" "$HERE/run_sink_scan.py" --case query_and_fragment --transport ok 2>&1 | tail -1
"$PY" "$HERE/run_sink_scan.py" --case clean_control --transport ok 2>&1 | tail -1

echo; echo "=== TASKS 4+5: resource-role matrix ==="
"$PY" "$HERE/role_matrix.py" --json --tree "$TREE"

echo; echo "=== TASK 6a: declaration taxonomy at registration ==="
"$PY" "$HERE/retry_decl2.py"

echo; echo "=== TASK 6b: omitted retry_safe -> external effect count ==="
"$PY" "$HERE/omitted_retry2.py"

echo; echo "=== TASK 7: path traversal / canonicalisation ==="
"$PY" "$HERE/traversal.py"

echo; echo "=== TASK 8: approval payload swap ==="
"$PY" "$HERE/payload_swap2.py"

echo; echo "=== TASK 9: read bounds before/after read ==="
"$PY" "$HERE/readbound2.py"

echo; echo "=== TASK 3: redirect boundary ==="
"$PY" "$HERE/redirect.py"

echo; echo "=== TASK 1: published Issue #18 probe suite ==="
"$PY" "$TREE/scripts/audit_issue18_repro.py"
echo "repro exit: $?"
echo "--- negative controls ---"
"$PY" "$TREE/scripts/audit_issue18_controls.py"
echo "controls exit: $?"
