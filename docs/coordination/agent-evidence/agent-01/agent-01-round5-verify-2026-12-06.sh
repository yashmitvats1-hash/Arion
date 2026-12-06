#!/usr/bin/env bash
# Agent 1 (Issue #78, Round 5) - verification of the frozen validation ref
# candidate/reliability-2026-12-05 and of the canonical base d03f4b0.
#
# Read-only: no ref is created or moved, no merge, no rebase, no production
# edit, no working-tree change. Requires a FULL clone (git fetch --unshallow);
# on a shallow clone every reachability count below is wrong.
#
# Usage: bash agent-01-round5-verify-2026-12-06.sh /home/user/Arion <outfile>
set -u
REPO=$1
OUT=$2
cd "$REPO" || exit 1

P=5c505a413de867d485a53ad8d66da5bd097cb9c2   # frozen validation pin
B=d03f4b02d8dc68efe589f5f86d23d4f84091a235   # canonical base (Appendix E step 1)
M=77dad38ed05e4992a471f86c205a626e96ab81a0   # main
T=8ba63203e23cff5d7526536d614249ae5067d75b   # candidate tip (pin's second parent)
R30=97d94d2cc78ebcb517dabb91442d4a4e9627dd5b # PR #30 pinned
R31=4346f1fa5223dbbed5c26e135fb01a17b38148c4 # PR #31 pinned
R31H=55c9f768afa31696134d4c76a9c83fdce5cc943a # PR #31 live head
R54=95bc87f5306503b8d23c8308b84f242378b72202 # PR #54 pinned
R54H=3f4c711377d9baafd85168ccdae8bb055b924346 # PR #54 live head
PR60=8f1879fba37b85b909993ef9e2c86afc38d10ffd # Agent 3 normative contract (PR #60)
SIX="arion/state/models.py arion/capabilities/write.py arion/capabilities/append.py arion/capabilities/http.py arion/memory/reflector.py arion/observability/events.py"
TMP=$(mktemp -d)

{
echo "Agent 1 - Round 5 (Issue #78) verification of candidate/reliability-2026-12-05"
echo "generated: $(date -u +%FT%TZ)   git $(git --version | awk '{print $3}')   repo=$REPO"
echo "shallow repository: $(git rev-parse --is-shallow-repository)"
echo "commits reachable from pin: $(git rev-list --count $P)   from main: $(git rev-list --count $M)"
echo

echo "== 1. remote ref resolution"
git ls-remote origin refs/heads/candidate/reliability-2026-12-05 refs/heads/main refs/heads/coordination/30-agent-work-orders-2026-12-05
echo "remote-tracking ref origin/candidate/reliability-2026-12-05 = $(git rev-parse origin/candidate/reliability-2026-12-05)"
echo "rev-parse <pin>^{commit} = $(git rev-parse $P^{commit})"
echo "all remote refs named candidate/*: $(git ls-remote --heads origin 'candidate/*' | wc -l)"
echo

echo "== 2. pin identity"
git show -s --format='commit   %H%ntree     %T%nparents  %P%nauthor   %an <%ae> %aI%ncommitter %cn <%ce> %cI%nsubject  %s' $P
echo

echo "== 3. ancestry (full clone)"
echo "merge-base(main, pin)              = $(git merge-base $M $P)"
echo "main is ancestor of pin            : $(git merge-base --is-ancestor $M $P && echo yes || echo no)"
echo "pin is ancestor of main            : $(git merge-base --is-ancestor $P $M && echo yes || echo no)"
echo "base d03f4b0 is ancestor of pin    : $(git merge-base --is-ancestor $B $P && echo yes || echo no)"
echo "tip 8ba6320 is ancestor of pin     : $(git merge-base --is-ancestor $T $P && echo yes || echo no)"
echo "rev-list --left-right --count main...pin     = $(git rev-list --left-right --count $M...$P)  (main ahead / pin ahead)"
echo "rev-list --left-right --count d03f4b0...pin  = $(git rev-list --left-right --count $B...$P)  (base ahead / pin ahead)"
for r in "$M..$P" "$B..$P" "$B..$T" "$M..$B"; do
  printf '%-12s total=%-4s first-parent=%-4s no-merges=%-4s ancestry-path=%-4s\n' "$r" \
    "$(git rev-list --count $r)" "$(git rev-list --first-parent --count $r)" \
    "$(git rev-list --no-merges --count $r)" "$(git rev-list --ancestry-path --count $r)"
done
echo

echo "== 4. the commits in d03f4b0..pin (13 by plain reachability)"
git log --format='%H %p | %an | %aI | %s' $B..$P
echo "-- merge commits in main..pin"
git rev-list --merges $M..$P | while read -r c; do git show -s --format='%H %p | %s' "$c"; done
echo

echo "== 5. subtree hashes"
for c in $M $R30 $B $T $P; do
  printf '%s\n  tree=%s\n  arion=%s\n  tests=%s\n  scripts=%s\n  docs=%s\n  docs/adr=%s\n' "$c" \
    "$(git rev-parse $c^{tree})" "$(git rev-parse $c^{tree}:arion)" "$(git rev-parse $c^{tree}:tests)" \
    "$(git rev-parse $c^{tree}:scripts)" "$(git rev-parse $c^{tree}:docs)" "$(git rev-parse $c^{tree}:docs/adr)"
done
echo

echo "== 6. canonical base d03f4b0 against P1-P5 (PR #63 section 1.2)"
echo "P1 merge-base(main, base) = $(git merge-base $M $B)  (expected $M); rev-list --count base..main = $(git rev-list --count $B..$M)"
echo "P2 arion   base=$(git rev-parse $B^{tree}:arion)   PR30=$(git rev-parse $R30^{tree}:arion)"
echo "P2 tests   base=$(git rev-parse $B^{tree}:tests)   PR30=$(git rev-parse $R30^{tree}:tests)"
echo "P2 scripts base=$(git rev-parse $B^{tree}:scripts) PR30=$(git rev-parse $R30^{tree}:scripts)"
echo "P2 docs/adr base=$(git rev-parse $B^{tree}:docs/adr) PR30=$(git rev-parse $R30^{tree}:docs/adr)"
for p in arion/identity arion/initiative arion/resource arion/maintenance arion/collaboration; do
  echo "P3 tree entries under $p/ : $(git ls-tree -r --name-only $B -- $p | wc -l)"
done
echo "P3 arion/state/outcome.py present           : $(git cat-file -e $B:arion/state/outcome.py 2>/dev/null && echo yes || echo no)"
echo "P3 tests/test_false_success_regression.py   : $(git cat-file -e $B:tests/test_false_success_regression.py 2>/dev/null && echo yes || echo no)"
echo "P3 docs/adr/ADR-064-autonomous-initiative.md: $(git cat-file -e $B:docs/adr/ADR-064-autonomous-initiative.md 2>/dev/null && echo yes || echo no)"
echo "P3 docs/adr/ADR-065-persistent-identity-continuity.md: $(git cat-file -e $B:docs/adr/ADR-065-persistent-identity-continuity.md 2>/dev/null && echo yes || echo no)"
echo "P3 arion/interfaces/cli.py base=$(git rev-parse $B:arion/interfaces/cli.py) main=$(git rev-parse $M:arion/interfaces/cli.py)"
echo "P4 rev-list --count main..base = $(git rev-list --count $M..$B)  (expected 48)"
MB31=$(git merge-base $M $R31)
git rev-list $R31 ^$MB31 | sort > "$TMP/pr31own"
git rev-list $B | sort > "$TMP/base"
echo "P4 PR #31 own commits (4346f1f ^ $MB31): $(wc -l < "$TMP/pr31own"); of those reachable from base: $(comm -12 "$TMP/pr31own" "$TMP/base" | wc -l)"
echo "P5 base tree = $(git rev-parse $B^{tree})  (expected 22121b00ed3ad173716c789ac7ab2dfbba47abb5)"
echo

echo "== 7. the same scope checks at the PIN (P3 paths and cli.py)"
for p in arion/identity arion/initiative arion/resource arion/maintenance arion/collaboration; do
  echo "pin tree entries under $p/ : $(git ls-tree -r --name-only $P -- $p | wc -l)"
done
echo "pin arion/state/outcome.py present            : $(git cat-file -e $P:arion/state/outcome.py 2>/dev/null && echo yes || echo no)"
echo "pin arion/state/outcomes.py present           : $(git cat-file -e $P:arion/state/outcomes.py 2>/dev/null && echo yes || echo no)"
echo "pin arion/memory/promotion.py present         : $(git cat-file -e $P:arion/memory/promotion.py 2>/dev/null && echo yes || echo no)"
echo "pin tests/test_false_success_regression.py    : $(git cat-file -e $P:tests/test_false_success_regression.py 2>/dev/null && echo yes || echo no)"
echo "pin docs/adr/ADR-064-autonomous-initiative.md : $(git cat-file -e $P:docs/adr/ADR-064-autonomous-initiative.md 2>/dev/null && echo yes || echo no)"
echo "pin docs/adr/ADR-065-persistent-identity-continuity.md: $(git cat-file -e $P:docs/adr/ADR-065-persistent-identity-continuity.md 2>/dev/null && echo yes || echo no)"
echo "pin arion/interfaces/cli.py=$(git rev-parse $P:arion/interfaces/cli.py) main=$(git rev-parse $M:arion/interfaces/cli.py) PR30=$(git rev-parse $R30:arion/interfaces/cli.py)"
echo "-- out-of-scope path changes main -> pin"
git diff --name-status $M $P -- arion/identity arion/initiative arion/resource arion/maintenance arion/collaboration arion/state/outcome.py tests/test_false_success_regression.py 'docs/adr/*autonomous*' 'docs/adr/*persistent-identity*'
echo "-- arion/state/outcomes.py and arion/memory/promotion.py: blob identity"
for f in arion/state/outcomes.py arion/memory/promotion.py; do
  echo "$f pin=$(git rev-parse --verify -q $P:$f || echo absent) PR60=$(git rev-parse --verify -q $PR60:$f || echo absent) main=$(git rev-parse --verify -q $M:$f || echo absent) PR30=$(git rev-parse --verify -q $R30:$f || echo absent)"
done
echo

echo "== 8. net change base d03f4b0 -> pin"
git diff --shortstat $B $P
echo "by status: $(git diff --name-status $B $P | awk '{print $1}' | sort | uniq -c | tr '\n' ' ')"
echo "-- arion / tests / scripts / docs/adr only"
git diff --name-status $B $P -- arion tests scripts docs/adr
echo

echo "== 9. pin versus candidate tip 8ba6320"
git diff --name-status $T $P
git diff --exit-code $T $P -- arion tests >/dev/null 2>&1 && echo "arion/ and tests/ identical to tip: yes" || echo "arion/ and tests/ identical to tip: NO"
echo

echo "== 10. six semantic-conflict areas: blob identity"
for f in $SIX; do
  echo "$f"
  for pair in "pin:$P" "tip:$T" "PR30:$R30" "PR31:$R31" "PR31head:$R31H" "PR54:$R54" "PR54head:$R54H" "main:$M"; do
    n=${pair%%:*}; c=${pair#*:}
    printf '  %-9s %s\n' "$n" "$(git rev-parse $c:$f)"
  done
done
echo "-- line counts pin vs PR30"
for f in $SIX; do
  printf '%-34s pin=%-5s PR30=%-5s PR31=%-5s main=%-5s\n' "$f" \
    "$(git show $P:$f | wc -l)" "$(git show $R30:$f | wc -l)" "$(git show $R31:$f | wc -l)" "$(git show $M:$f | wc -l)"
done
echo

echo "== 11. ADR inventory (docs/adr)"
echo "main: $(git ls-tree --name-only $M:docs/adr | wc -l) files; pin: $(git ls-tree --name-only $P:docs/adr | wc -l) files"
echo "-- main -> pin"
git diff --name-status $M $P -- docs/adr
echo "-- ADR numbers present at pin"
git ls-tree --name-only $P:docs/adr | sed -n 's/^ADR-\([0-9][0-9][0-9]\).*/\1/p' | sort | tr '\n' ' '; echo
echo

echo "== 12. CI / commit status at the pin (read-only API queries)"
if command -v gh >/dev/null 2>&1; then
  echo "combined status total_count: $(gh api repos/yashmitvats1-hash/Arion/commits/$P/status --jq '.total_count' 2>&1)"
  echo "check-runs total_count: $(gh api repos/yashmitvats1-hash/Arion/commits/$P/check-runs --jq '.total_count' 2>&1)"
  echo "workflow runs listed: $(gh run list --limit 5 --json databaseId 2>/dev/null | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))' 2>&1)"
  echo "repository workflows: $(gh api repos/yashmitvats1-hash/Arion/actions/workflows --jq '.total_count' 2>&1)"
fi
echo ".github entries in pin tree: $(git ls-tree -r --name-only $P -- .github | wc -l)"
echo

echo "== 13. GitHub compare API (for the 61/0 and 13/0 figures)"
if command -v gh >/dev/null 2>&1; then
  for base in main $B; do
    gh api "repos/yashmitvats1-hash/Arion/compare/$base...candidate/reliability-2026-12-05" \
      --jq '"base='"$base"' ahead_by=\(.ahead_by) behind_by=\(.behind_by) total_commits=\(.total_commits) merge_base=\(.merge_base_commit.sha) status=\(.status)"' 2>&1
  done
fi
echo
echo "== end"
} > "$OUT" 2>&1

rm -rf "$TMP"
echo "wrote $OUT ($(wc -l < "$OUT") lines)"
