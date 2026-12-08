#!/usr/bin/env bash
# Fresh-02 onboarding evidence (Issue #64) — read-only source snapshot.
# Doesn't mutate the repository. Run from the repo root.
set -u
repo="yashmitvats1-hash/Arion"

echo "== date =="
date -u +%Y-%m-%dT%H:%M:%SZ

echo "== environment =="
python3 --version
git --version
gh --version | head -1

echo "== main (live remote ref) =="
git ls-remote origin refs/heads/main

echo "== coordination branch (live remote ref) =="
git ls-remote origin refs/heads/coordination/30-agent-work-orders-2026-12-05

echo "== candidate/reliability branch check =="
git ls-remote origin 'refs/heads/candidate/*' 'refs/heads/*reliability*' 'refs/heads/*integration*'
echo "candidate-check-exit=$?"

echo "== open PR heads (live) =="
for n in 30 31 54 60 62 63; do
  gh pr view "$n" --repo "$repo" --json number,state,isDraft,headRefName,headRefOid \
    --jq '"\(.number)\t\(.state)\t\(.isDraft)\t\(.headRefName)\t\(.headRefOid)"'
done

echo "== GitHub Actions runs =="
gh api "repos/$repo/actions/runs" --jq '.total_count'
gh run list --repo "$repo" --limit 5
echo "run-list-exit=$?"

echo "== .github/workflows on main =="
gh api "repos/$repo/contents/.github/workflows" --jq '.[].name' 2>&1 | head -3

echo "== report branch =="
git rev-parse --abbrev-ref HEAD
git rev-parse HEAD
