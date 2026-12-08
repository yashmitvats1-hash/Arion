#!/usr/bin/env bash
# Fresh-01 — canonical pin verification (Issue #61/#77). READ ONLY.
#
# Verifies, at the designated pin candidate/reliability-2026-12-05 =
# 5c505a413de867d485a53ad8d66da5bd097cb9c2:
#   1. the remote ref really points at that commit
#   2. ancestry invariants that do not depend on a counting convention
#   3. tree identity between the pin, the lineage tip, and the earlier measured SHA
#   4. that no CI exists for it
#   5. that the headline suite count can be reproduced by a non-owner
#
# Run from the repository root:  bash verify-pin.sh
# The suite run takes ~4 min on 2 vCPU and needs a pytest interpreter:
#   CAND_PY=/tmp/venv_cand/bin/python bash verify-pin.sh
set -uo pipefail

PIN=5c505a413de867d485a53ad8d66da5bd097cb9c2
BASE=d03f4b02d8dc68efe589f5f86d23d4f84091a235
TIP=8ba63203e23cff5d7526536d614249ae5067d75b
MEASURED=e0905fdc2b150a281cc38bd8b23dd1671e330061
CAND_PY="${CAND_PY:-}"

hr() { printf '\n========== %s ==========\n' "$1"; }

hr "0. context"
date -u +"utc=%Y-%m-%dT%H:%M:%SZ"
echo "repo_head=$(git rev-parse HEAD) branch=$(git rev-parse --abbrev-ref HEAD)"
echo "git=$(git --version)"

hr "1. the ref"
git ls-remote origin 'refs/heads/candidate/reliability-2026-12-05'
echo "expected pin: $PIN"

hr "2. ancestry invariants (counting-convention independent)"
echo "merge-base(main, pin)        = $(git merge-base refs/remotes/origin/main "$PIN")"
echo "main tip                     = $(git rev-parse refs/remotes/origin/main)"
echo -n "is canonical base an ancestor of the pin? "
git merge-base --is-ancestor "$BASE" "$PIN" && echo yes || echo no
echo -n "is the pin an ancestor of main (i.e. already merged)? "
git merge-base --is-ancestor "$PIN" refs/remotes/origin/main && echo yes || echo no

hr "3. commit counts: every convention, side by side"
printf '%-46s %s\n' "git rev-list --count --left-right main...pin" "$(git rev-list --left-right --count refs/remotes/origin/main..."$PIN")"
for mode in "--first-parent" "--ancestry-path" "--no-merges" "--first-parent --no-merges"; do
  printf '%-46s %s\n' "rev-list $mode main..pin" "$(git rev-list --count $mode refs/remotes/origin/main.."$PIN")"
done
for mode in "--first-parent" "--ancestry-path" "--no-merges"; do
  printf '%-46s %s\n' "rev-list $mode base..pin" "$(git rev-list --count $mode "$BASE".."$PIN")"
done
echo -n "commits touching arion/ or tests/ between base and pin = "
git rev-list --count "$BASE".."$PIN" -- arion tests
echo -n "commits between base and lineage tip (all modes agree)   = "
git rev-list --count "$BASE".."$TIP"

hr "4. what GitHub's compare endpoint reports for the same pairs"
for pair in "main...candidate/reliability-2026-12-05" "$BASE...candidate/reliability-2026-12-05" "main...$TIP"; do
  printf '%-64s ' "compare $pair"
  gh api "repos/yashmitvats1-hash/Arion/compare/$pair" --jq '"ahead_by=\(.ahead_by) behind_by=\(.behind_by)"' 2>&1 | tail -1
done

hr "5. tree identity"
for p in arion tests docs/coordination; do
  printf '%-18s pin=%s tip=%s measured=%s\n' "$p" \
    "$(git rev-parse "$PIN:$p")" "$(git rev-parse "$TIP:$p")" "$(git rev-parse "$MEASURED:$p" 2>/dev/null || echo '<not fetched>')"
done
echo -n "diff pin vs lineage tip (name-status): "; git diff --name-status "$TIP" "$PIN" | sed 's/^/    /'
echo -n "files differing pin vs lineage tip: "; git diff --name-only "$TIP" "$PIN" | wc -l

hr "6. CI status for the pin (API)"
echo -n "check-runs total_count = "; gh api "repos/yashmitvats1-hash/Arion/commits/$PIN/check-runs" --jq '.total_count'
echo -n "commit statuses total_count = "; gh api "repos/yashmitvats1-hash/Arion/commits/$PIN/status" --jq '.total_count'
# `grep -c` exits 1 when the count is 0, and `set -o pipefail` would turn a
# correct "zero workflows" result into a script failure. Every probe below is
# exit-code-neutral so that the script's own exit status means what it says.
echo -n ".github/ entries in the pin's tree = "; { git ls-tree -r --name-only "$PIN" | grep -c '^\.github/' || true; }
echo -n "workflows in the repo = "; { gh api repos/yashmitvats1-hash/Arion/actions/workflows --jq '.total_count' || true; }

hr "7. harness state inside the pin (read from the tree, not run)"
echo -n "F10 child-import attestation file present: "; { git ls-tree -r --name-only "$PIN" | grep -c "tests/test_f10_child_import_attestation.py" || true; }
git show "$PIN:tests/test_issue18_audit_regressions.py" | grep -n "UNFIXED_GATES = \[" -A1 | head -3

hr "8. independent execution of the pin (optional; needs CAND_PY)"
if [[ -z "$CAND_PY" ]]; then
  echo "skipped: set CAND_PY to a pytest interpreter with arion NOT installed"
else
  echo "interpreter=$CAND_PY ($($CAND_PY -V 2>&1))"
  # NB: this check must run from a neutral cwd. Running it inside the repo makes
  # `import arion` succeed via sys.path[0]='' and the answer becomes meaningless.
  echo -n "arion installed in that interpreter (checked from /tmp)? "
  ( cd /tmp && $CAND_PY -c "import arion" 2>/dev/null ) && echo "YES (attestation would be ambiguous)" || echo "no (import must come from PYTHONPATH)"
  WT=$(mktemp -d)
  git worktree add --detach "$WT" "$PIN" >/dev/null 2>&1
  ( cd "$WT" && env -u PYTHONPATH PYTHONPATH="$WT" $CAND_PY -c "import arion; print('attested arion.__file__ =', arion.__file__)" )
  echo "--- collect-only ---"
  ( cd "$WT" && env -u PYTHONPATH PYTHONPATH="$WT" $CAND_PY -m pytest -p no:cacheprovider -o addopts="" -q --collect-only tests 2>&1 | tail -2 )
  echo "--- full suite (complete log kept beside this transcript) ---"
  # absolute path: the suite runs in a subshell that `cd`s into the worktree
  LOG="${SUITE_LOG:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/suite-$(git rev-parse --short "$PIN").log}"
  ( cd "$WT" && env -u PYTHONPATH PYTHONPATH="$WT" $CAND_PY -m pytest -p no:cacheprovider \
      -o addopts="" -q -rs tests > "$LOG" 2>&1 )
  echo "exit=$?  log=$LOG"
  tail -14 "$LOG"
  git worktree remove --force "$WT" >/dev/null 2>&1
fi

hr "9. repository state after the probes"
echo -n "tracked changes outside docs/coordination: "
{ git status --porcelain | grep -v '^?? docs/coordination' | grep -v '^ M docs/coordination' || true; } | wc -l
