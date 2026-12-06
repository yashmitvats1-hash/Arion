#!/usr/bin/env bash
# Fresh-08 — Reproducible Independent Memory-Integrity Validation Runner (Issue #77)
# Usage:
#   bash docs/coordination/agent-evidence/fresh-agent-08/run_fresh08_validation.sh <target_commit_sha_or_ref>
#
# Runs the 19-test Fresh-08 suite from an isolated temporary directory outside any
# git checkout so cwd never shadows PYTHONPATH, attests `arion.__file__` via
# `ARION_EXPECT_ROOT`, and executes every test as an ordinary pytest function
# (zero xfail, zero skip). Local output only — never GitHub Actions CI.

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
WT="$TMP_BASE/worktree"
RUNNER="$TMP_BASE/runner"
VENV="$TMP_BASE/venv"

cleanup() {
  git -C "$REPO_ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
  rm -rf "$TMP_BASE"
}
trap cleanup EXIT

git -C "$REPO_ROOT" worktree add --detach "$WT" "$RESOLVED_SHA" >/dev/null
mkdir -p "$RUNNER"
cp "$SUITE_PATH" "$RUNNER/test_fresh08_memory_integrity_validation.py"

python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q pytest==9.2.0

echo "source_sha: $RESOLVED_SHA"
echo "arion_tree_sha: $(git -C "$WT" rev-parse HEAD:arion)"
echo "tests_tree_sha: $(git -C "$WT" rev-parse HEAD:tests)"
echo "python_version: $("$VENV/bin/python" --version)"
echo "pytest_version: $("$VENV/bin/python" -m pytest --version | head -n 1)"
echo "attested_arion_file: $(cd "$RUNNER" && PYTHONPATH="$WT" "$VENV/bin/python" -c 'import arion; print(arion.__file__)')"
echo "---"

cd "$RUNNER"
PYTHONPATH="$WT" ARION_EXPECT_ROOT="$WT" "$VENV/bin/python" -m pytest \
  -p no:cacheprovider -rA --tb=short test_fresh08_memory_integrity_validation.py
