#!/usr/bin/env bash
# Read-only reproduction commands for Agent 26's conflict matrix
# Target repo: yashmitvats1-hash/Arion (never mutates refs or working tree)
set -euo pipefail

echo "=== Local environment ==="
git --version
python3 --version
command -v pytest || echo "pytest: not installed"

echo "=== Live GitHub counts ==="
gh api "repos/yashmitvats1-hash/Arion/branches?per_page=100" --jq 'length'
gh api "repos/yashmitvats1-hash/Arion/actions/runs?per_page=5" --jq '.total_count'
gh pr list --state open --json number,isDraft,headRefName,baseRefName,headRefOid,mergeStateStatus,updatedAt

echo "=== Exact ancestry & superset checks ==="
gh api "repos/yashmitvats1-hash/Arion/compare/7c3bce901ac8...3309d2cc4eb3" --jq '{pair:"PR25->PR30",status,ahead_by,behind_by}'
gh api "repos/yashmitvats1-hash/Arion/compare/7c3bce901ac8...563f7f4dafaf" --jq '{pair:"PR25->PR27",status,ahead_by,behind_by,files:[.files[].filename]}'
gh api "repos/yashmitvats1-hash/Arion/compare/3309d2cc4eb3...baa315b885c3" --jq '{pair:"PR30->PR31",status,ahead_by,behind_by,merge_base:.merge_base_commit.sha}'

echo "=== Confirm PR #31 does not edit registry.py and main lacks test_false_success_regression.py ==="
gh api "repos/yashmitvats1-hash/Arion/pulls/31/files?per_page=100" --jq '[.[].filename] | any(. == "arion/capabilities/registry.py")'
test -e tests/test_false_success_regression.py && echo "EXISTS on main" || echo "ABSENT on main"

echo "=== Confirm status checks on pinned PR #30 & PR #31 heads ==="
for sha in 3309d2cc4eb3da5e045891b411a125542179762c baa315b885c34e282ea4e8e450498d5459d59db6; do
  gh api "repos/yashmitvats1-hash/Arion/commits/${sha}/status" --jq "{sha:"${sha:0:12}",state,total_count}"
  gh api "repos/yashmitvats1-hash/Arion/commits/${sha}/check-runs" --jq "{sha:"${sha:0:12}",check_runs:.total_count}"
done
