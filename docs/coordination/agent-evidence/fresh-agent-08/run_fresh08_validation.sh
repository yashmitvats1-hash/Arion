#!/usr/bin/env bash
# Fresh-08 — Reproducible Independent Memory-Integrity Validation Runner (Issue #77)
# Usage:
#   bash docs/coordination/agent-evidence/fresh-agent-08/run_fresh08_validation.sh <target_commit_sha_or_ref>
#
# Exports an isolated copy of <target_commit_sha_or_ref> via `git archive` (no `.git`
# coupling to the host repo), copies ONLY Fresh-08's test module into a separate
# external runner directory so `cwd` never shadows `PYTHONPATH`, attests
# `arion.__file__` in both parent and spawned child processes via `ARION_EXPECT_ROOT`,
# and executes every test as an ordinary pytest function (zero xfail, zero skip).
# Local validation output only — never GitHub Actions CI.

set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <target_commit_sha_or_ref>" >&2
  exit 2
fi

TARGET_REF="$1"
REPO_ROOT="$(git rev-parse --show-toplevel)"
SUITE_PATH="$REPO_ROOT/docs/coordination/agent-evidence/fresh-agent-08/test_fresh08_memory_integrity_validation.py"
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
cp "$SUITE_PATH" "$RUNNER/test_fresh08_memory_integrity_validation.py"

python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q pytest==9.2.0

echo "target_ref: $TARGET_REF"
echo "source_sha: $RESOLVED_SHA"
echo "root_tree_sha: $(git -C "$REPO_ROOT" rev-parse "${RESOLVED_SHA}^{tree}")"
echo "arion_tree_sha: $(git -C "$REPO_ROOT" rev-parse "${RESOLVED_SHA}:arion")"
echo "tests_tree_sha: $(git -C "$REPO_ROOT" rev-parse "${RESOLVED_SHA}:tests")"
echo "python_version: $("$VENV/bin/python" --version)"
echo "pytest_version: $("$VENV/bin/python" -m pytest --version | head -n 1)"
echo "parent_attested_arion_file: $(cd "$RUNNER" && env -i PATH="$PATH" PYTHONPATH="$EXPORT_DIR" "$VENV/bin/python" -c 'import arion; print(arion.__file__)')"
echo "child_attested_arion_file: $(cd "$RUNNER" && env -i PATH="$PATH" PYTHONPATH="$EXPORT_DIR" "$VENV/bin/python" -c 'import subprocess, sys; out = subprocess.check_output([sys.executable, "-c", "import arion; print(arion.__file__)"], text=True); print(out.strip())')"
echo "---"

cd "$RUNNER"
set +e
env -i PATH="$PATH" HOME="${HOME:-/tmp}" PYTHONPATH="$EXPORT_DIR" ARION_EXPECT_ROOT="$EXPORT_DIR" \
  "$VENV/bin/python" -m pytest -p no:cacheprovider -rA --tb=short test_fresh08_memory_integrity_validation.py
PYTEST_EC=$?
set -e
echo "exit_code: $PYTEST_EC"
exit "$PYTEST_EC"
