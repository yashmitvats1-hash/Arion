#!/usr/bin/env bash
# Fresh-08 — Reproducible Ordered Memory-Integrity Validation Runner (Issue #79)
# Usage:
#   bash docs/coordination/agent-evidence/fresh-agent-08/run_fresh08_validation.sh --list
#   bash docs/coordination/agent-evidence/fresh-agent-08/run_fresh08_validation.sh <target_commit_sha_or_ref>
#   bash docs/coordination/agent-evidence/fresh-agent-08/run_fresh08_validation.sh --v1-19 <target_commit_sha_or_ref>
#
# Exports an isolated copy of <target_commit_sha_or_ref> via `git archive` (no `.git`
# coupling to the host repo), copies ONLY Fresh-08's test modules into a separate
# external runner directory so `cwd` never shadows `PYTHONPATH`, attests
# `arion.__file__` in both parent and spawned child processes via `ARION_EXPECT_ROOT`,
# and executes every test as an ordinary pytest function (zero xfail, zero skip)
# in exact Cluster A -> F remediation order from `fresh08-ordered-memory-matrix.json`.
# Local validation output only — never GitHub Actions CI.

set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
EVIDENCE_DIR="$REPO_ROOT/docs/coordination/agent-evidence/fresh-agent-08"
MATRIX_JSON="$EVIDENCE_DIR/fresh08-ordered-memory-matrix.json"
SUITE_V1="$EVIDENCE_DIR/test_fresh08_memory_integrity_validation.py"
SUITE_R6="$EVIDENCE_DIR/test_fresh08_round6_mem8_ordered_matrix.py"

if [ $# -lt 1 ]; then
  echo "Usage: $0 [--list | [--v1-19] <target_commit_sha_or_ref>]" >&2
  exit 2
fi

if [ "$1" = "--list" ]; then
  python3 -c '
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
for row in data["rows"]:
    print("{:02d}\t{}\t{}\t{}\t{}".format(
        row["order"], row["case_id"], row["mem8_clause"], row["kind"], row["node_id"]
    ))
' "$MATRIX_JSON"
  exit 0
fi

MODE="matrix32"
if [ "$1" = "--v1-19" ]; then
  MODE="v1_19"
  shift
fi

TARGET_REF="$1"
RESOLVED_SHA="$(git -C "$REPO_ROOT" rev-parse "$TARGET_REF")"

TMP_BASE="$(mktemp -d /tmp/fresh08-val-XXXXXX)"
EXPORT_DIR="$TMP_BASE/export"
RUNNER="$TMP_BASE/runner"
VENV="$TMP_BASE/venv"

cleanup() {
  rm -rf "$TMP_BASE"
}
trap cleanup EXIT

mkdir -p "$EXPORT_DIR" "$RUNNER"
git -C "$REPO_ROOT" archive "$RESOLVED_SHA" | tar -x -C "$EXPORT_DIR"
cp "$SUITE_V1" "$RUNNER/test_fresh08_memory_integrity_validation.py"
cp "$SUITE_R6" "$RUNNER/test_fresh08_round6_mem8_ordered_matrix.py"

python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q pytest==9.2.0

IS_SHALLOW="$(git -C "$REPO_ROOT" rev-parse --is-shallow-repository)"
echo "mode: $MODE"
echo "target_ref: $TARGET_REF"
echo "source_sha: $RESOLVED_SHA"
echo "parent_shas: $(git -C "$REPO_ROOT" rev-list --parents -n 1 "$RESOLVED_SHA" | cut -d' ' -f2-)"
echo "is_shallow_clone: $IS_SHALLOW"
echo "root_tree_sha: $(git -C "$REPO_ROOT" rev-parse "${RESOLVED_SHA}^{tree}")"
echo "arion_tree_sha: $(git -C "$REPO_ROOT" rev-parse "${RESOLVED_SHA}:arion")"
echo "tests_tree_sha: $(git -C "$REPO_ROOT" rev-parse "${RESOLVED_SHA}:tests")"
echo "python_version: $("$VENV/bin/python" --version)"
echo "pytest_version: $("$VENV/bin/python" -m pytest --version | head -n 1)"
echo "parent_attested_arion_file: $(cd "$RUNNER" && env -i PATH="$PATH" PYTHONPATH="$EXPORT_DIR" "$VENV/bin/python" -c 'import arion; print(arion.__file__)')"
echo "child_attested_arion_file: $(cd "$RUNNER" && env -i PATH="$PATH" PYTHONPATH="$EXPORT_DIR" "$VENV/bin/python" -c 'import subprocess, sys; out = subprocess.check_output([sys.executable, "-c", "import arion; print(arion.__file__)"], text=True); print(out.strip())')"
echo "---"

if [ "$MODE" = "v1_19" ]; then
  mapfile -t NODES < <(python3 -c '
import ast, sys
mod = ast.parse(open(sys.argv[1], encoding="utf-8").read())
for n in mod.body:
    if isinstance(n, ast.FunctionDef) and n.name.startswith(("test_f08_ctrl", "test_f08_mem")):
        num = n.name.split("_")[2]
        if num.startswith("ctrl") or (num.startswith("mem") and int(num[3:]) <= 14):
            print(f"test_fresh08_memory_integrity_validation.py::{n.name}")
' "$SUITE_V1")
else
  mapfile -t NODES < <(python3 -c '
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
for row in data["rows"]:
    print(row["node_id"])
' "$MATRIX_JSON")
fi

cd "$RUNNER"
set +e
env -i PATH="$PATH" HOME="${HOME:-/tmp}" PYTHONPATH="$EXPORT_DIR" ARION_EXPECT_ROOT="$EXPORT_DIR" \
  "$VENV/bin/python" -m pytest -p no:cacheprovider -v -rA --tb=short "${NODES[@]}"
PYTEST_EC=$?
set -e
echo "exit_code: $PYTEST_EC"
exit "$PYTEST_EC"
