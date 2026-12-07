#!/usr/bin/env bash
# Agent 1 (Issue #79, Round 6) - verification of the remediation descendant of
# the frozen validation ref candidate/reliability-2026-12-05, and of the
# non-canonical "tree-equivalent" line on arena/37d122c8-arion.
#
# Read-only with respect to every ref and to the working tree: the transplant
# applicability check (section 6) uses a THROWAWAY index file and never touches
# the real index, a branch or a worktree. Requires a FULL clone
# (git fetch --unshallow); on a shallow clone merge-base is wrong.
#
# Usage: bash agent-01-round6-verify-2026-12-07.sh /home/user/Arion <outfile>
set -u
REPO=$1
OUT=$2
cd "$REPO" || exit 1

P=5c505a413de867d485a53ad8d66da5bd097cb9c2    # frozen validation pin (never moved)
M=77dad38ed05e4992a471f86c205a626e96ab81a0    # main
A=958511d37117dbfac5761b2165d9e03073e31ac6    # Agent 6 scoped retry patch (Issue #79 section 0)
H=81c013cc6d18ae88edec17097fba107dc55cf2d2    # PR #62 head = remediation descendant
BA=ba3308ec8330b32e11da87ba2dfa44f3bbd49424   # "tree-equivalent" base (NOT a descendant)
X=3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf    # R5 HTTP refusal redaction (on BA)
D=d0fc3f33c847a955b28c5fd8caf4c2af70b52d3d    # R5 report commit (docs only)
E=eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c    # R6 P0 increment (on D)
F=411f5ba950f9ed941fdc28652a149a2a82aa142d    # PR #31 / #51 head (R6 P0 report)
COMBINED=3af65300d725df9306e53f2e2a94155fe843a033  # index tree measured in a scratch worktree
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

{
echo "Agent 1 - Round 6 (Issue #79) verification of the remediation descendant and of the non-canonical line"
echo "generated: $(date -u +%FT%TZ)   git $(git --version | awk '{print $3}')   repo=$REPO"
echo "shallow repository: $(git rev-parse --is-shallow-repository)"
echo "HEAD: $(git rev-parse HEAD)  branch: $(git rev-parse --abbrev-ref HEAD)"
echo "commits reachable from pin: $(git rev-list --count $P)   from main: $(git rev-list --count $M)"
echo

echo "== 1. remote refs (git ls-remote, read-only)"
git ls-remote origin \
  refs/heads/candidate/reliability-2026-12-05 \
  refs/heads/main \
  refs/heads/arena/59278080-arion \
  refs/heads/arena/37d122c8-arion \
  refs/heads/coordination/30-agent-work-orders-2026-12-05
echo "remote branch names matching candidate/*: $(git ls-remote --heads origin 'candidate/*' | wc -l)"
echo "remote branch arena/330d762f-arion (Agent 6's held session): $(git ls-remote --heads origin refs/heads/arena/330d762f-arion | wc -l) ref(s)"
echo

echo "== 2. frozen pin identity (unchanged)"
git show -s --format='commit   %H%ntree     %T%nparents  %P%nauthor   %an <%ae> %aI%nsubject  %s' $P
echo "merge-base(main, pin) = $(git merge-base $M $P)"
echo "rev-list --left-right --count main...pin = $(git rev-list --left-right --count $M...$P)  (main ahead / pin ahead)"
echo

echo "== 3. remediation descendant: 5c505a4 -> 958511d -> 81c013c"
for c in $A $H; do
  echo "-- $c"
  git show -s --format='commit   %H%nparent   %P%ntree     %T%nauthor   %an <%ae> %aI%nsubject  %s' $c
  echo "pin is ancestor            : $(git merge-base --is-ancestor $P $c && echo YES || echo NO)"
  echo "main is ancestor           : $(git merge-base --is-ancestor $M $c && echo YES || echo NO)"
  echo "merge-base(pin, commit)    : $(git merge-base $P $c)"
  echo "left-right pin...commit    : $(git rev-list --left-right --count $P...$c)  (pin-only / commit-only)"
  echo "commits in pin..commit     : $(git rev-list --count $P..$c)"
  printf '  tree=%s\n  arion=%s\n  tests=%s\n  scripts=%s\n  docs=%s\n  docs/adr=%s\n' \
    "$(git rev-parse $c^{tree})" "$(git rev-parse $c^{tree}:arion)" "$(git rev-parse $c^{tree}:tests)" \
    "$(git rev-parse $c^{tree}:scripts)" "$(git rev-parse $c^{tree}:docs)" "$(git rev-parse $c^{tree}:docs/adr)"
  echo "  -- changed paths pin -> $c"
  git diff --name-status $P $c | sed 's/^/     /'
  echo "  -- numstat"
  git diff --numstat $P $c | sed 's/^/     /'
done
echo "-- per-commit file lists"
git show --name-status --format='commit %H %s' $A | sed 's/^/   /'
git show --name-status --format='commit %H %s' $H | sed 's/^/   /'
echo "-- first-parent chain from the head to the pin"
git rev-list --first-parent --format='%H %P | %s' $H | grep -v '^commit' | head -5
echo

echo "== 4. non-canonical line on arena/37d122c8-arion (PR #31 / #51)"
for c in $BA $X $D $E $F; do
  echo "-- $c"
  git show -s --format='commit   %H%nparent   %P%ntree     %T%nauthor   %an <%ae> %aI%nsubject  %s' $c
  echo "pin is ancestor            : $(git merge-base --is-ancestor $P $c && echo YES || echo NO)"
  echo "main is ancestor           : $(git merge-base --is-ancestor $M $c && echo YES || echo NO)"
  echo "merge-base(pin, commit)    : $(git merge-base $P $c)"
  echo "left-right pin...commit    : $(git rev-list --left-right --count $P...$c)  (pin-only / commit-only)"
  for d in arion tests scripts docs/adr; do
    a=$(git rev-parse $c^{tree}:$d); b=$(git rev-parse $P^{tree}:$d)
    echo "  subtree $d: $([ "$a" = "$b" ] && echo EQUAL-to-pin || echo DIFFERENT-from-pin) ($a)"
  done
  echo "  files differing from the pin: $(git diff --name-only $P $c | wc -l)  (by status: $(git diff --name-status $P $c | awk '{print $1}' | sort | uniq -c | tr '\n' ' '))"
done
echo "-- the commits on that branch that are not in the pin"
git log --format='%H %p | %an | %aI | %s' $P..$F
echo "-- pin -> ba3308e: every differing path"
git diff --name-status $P $BA | sed 's/^/   /'
echo "-- ba3308e tree vs pin tree"
echo "   pin     $(git rev-parse $P^{tree})"
echo "   ba3308e $(git rev-parse $BA^{tree})"
echo "   equal? $([ "$(git rev-parse $P^{tree})" = "$(git rev-parse $BA^{tree})" ] && echo YES || echo NO)"
echo

echo "== 5. what the two non-canonical increments contain"
echo "-- 3fd5c037 (parent ba3308e)"
git show --name-status --format='' $X | sed 's/^/   /'
echo "-- eebcb07 (parent d0fc3f33c8)"
git show --name-status --format='' $E | sed 's/^/   /'
echo "-- production delta pin -> eebcb07 (arion/ only)"
git diff --numstat $P $E -- arion | sed 's/^/   /'
echo

echo "== 6. transplant applicability onto 81c013c (throwaway index; no ref, no worktree)"
export GIT_INDEX_FILE=$TMP/idx
git read-tree $H
echo "index seeded from $(git rev-parse $H)  tree=$(git write-tree)"
git diff $BA $X > "$TMP/r5.patch"
git diff $D  $E > "$TMP/r6.patch"
if git apply --cached --check "$TMP/r5.patch"; then echo "3fd5c037 applies to 81c013c: CLEAN"; else echo "3fd5c037 applies to 81c013c: CONFLICT"; fi
git apply --cached "$TMP/r5.patch" && echo "3fd5c037 applied to the throwaway index"
if git apply --cached --check "$TMP/r6.patch"; then echo "eebcb07 applies on top: CLEAN"; else echo "eebcb07 applies on top: CONFLICT"; fi
git apply --cached "$TMP/r6.patch" && echo "eebcb07 applied to the throwaway index"
T=$(git write-tree)
echo "combined tree = $T"
echo "equals the tree measured in the scratch worktree ($COMBINED): $([ "$T" = "$COMBINED" ] && echo YES || echo NO)"
echo "-- changed paths 81c013c -> combined tree"
git diff --name-status $H $T | sed 's/^/   /'
echo "-- four open semantic blobs at pin / head / combined tree"
for f in arion/state/models.py arion/capabilities/http.py arion/memory/reflector.py arion/observability/events.py; do
  printf '   %-34s pin=%s head=%s combined=%s\n' "$f" "$(git rev-parse $P:$f | cut -c1-9)" "$(git rev-parse $H:$f | cut -c1-9)" "$(git rev-parse $T:$f | cut -c1-9)"
done
unset GIT_INDEX_FILE
echo

echo "== 7. bare spec.retry_safe reads that remain at 81c013c (informational)"
git grep -n 'getattr(spec, "retry_safe"\|spec\.retry_safe' $H -- arion/orchestration/engine.py | sed 's/^/   /'
echo

echo "== 8. CI evidence for the SHAs named here (GitHub API; none of this is a local run)"
if command -v gh >/dev/null 2>&1; then
  for c in $P $A $H $X $E $F; do
    s=$(gh api repos/yashmitvats1-hash/Arion/commits/$c/status --jq '.state + " statuses=" + (.statuses|length|tostring)' 2>/dev/null || echo "unavailable")
    k=$(gh api repos/yashmitvats1-hash/Arion/commits/$c/check-runs --jq '"check-runs=" + (.total_count|tostring)' 2>/dev/null || echo "unavailable")
    echo "   ${c:0:9}  $s  $k"
  done
  echo "   actions runs (repository): $(gh api repos/yashmitvats1-hash/Arion/actions/runs --jq '.total_count' 2>/dev/null || echo unavailable)"
  echo "   workflows: $(gh api repos/yashmitvats1-hash/Arion/actions/workflows --jq '.total_count' 2>/dev/null || echo unavailable)"
else
  echo "   gh not available"
fi
echo

echo "== 9. verdict"
v_pin=$([ "$(git ls-remote origin refs/heads/candidate/reliability-2026-12-05 | cut -f1)" = "$P" ] && echo PASS || echo FAIL)
v_a=$([ "$(git merge-base --is-ancestor $P $A && echo y)" = "y" ] && echo PASS || echo FAIL)
v_h=$([ "$(git merge-base --is-ancestor $P $H && echo y)" = "y" ] && [ "$(git merge-base $P $H)" = "$P" ] && echo PASS || echo FAIL)
v_chain=$([ "$(git rev-parse $H^)" = "$A" ] && [ "$(git rev-parse $A^)" = "$P" ] && echo PASS || echo FAIL)
v_noncanon=$([ "$(git merge-base --is-ancestor $P $F && echo y || echo n)" = "n" ] && echo PASS || echo FAIL)
v_tree=$([ "$T" = "$COMBINED" ] && echo PASS || echo FAIL)
echo "   frozen ref unmoved                                   : $v_pin"
echo "   958511d is a descendant of the pin                   : $v_a"
echo "   81c013c is a descendant of the pin (merge-base=pin)  : $v_h"
echo "   parent chain 81c013c^=958511d, 958511d^=5c505a4     : $v_chain"
echo "   411f5ba (PR #31/#51) is NOT a descendant             : $v_noncanon"
echo "   transplant 3fd5c037+eebcb07 onto 81c013c is clean    : $v_tree"
echo "   (FAIL on any line means the record must not be published as verified)"
} > "$OUT" 2>&1
cat "$OUT"
