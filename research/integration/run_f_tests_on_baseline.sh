#!/usr/bin/env bash
# Are the F-fix test files of `851b650e` RED on the baseline? (read-only)
# The files are copied from the remediation branch into an extraction of the
# baseline commit; nothing is checked out or merged.
set -u
REPO=/home/user/Arion
PY=$REPO/.venv/bin/python
OUT=$REPO/research/results/f_fix_tests_on_baseline.txt
: > "$OUT"
dir=$(mktemp -d /tmp/arion-baseline-XXXXXX)
git -C "$REPO" archive --format=tar 8e490ef | tar -x -C "$dir"
files=$(git -C "$REPO" ls-tree -r --name-only origin/arena/851b650e-arion -- tests | grep -E "tests/test_f[0-9]+")
for f in $files; do
  cp "$REPO/.git/../$f" "$dir/$f" 2>/dev/null || git -C "$REPO" show "origin/arena/851b650e-arion:$f" > "$dir/$f"
  printf "=== %s\n" "$f" >> "$OUT"
  ( cd "$dir" && PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest "$f" -q --runxfail -p no:cacheprovider -rA > /tmp/f-out.txt 2>&1 )
  code=$?
  grep -E "^(FAILED|ERROR|PASSED|XPASS|XFAIL)" /tmp/f-out.txt | sed 's/ - .*//' | awk '{print $1}' | sort | uniq -c >> "$OUT"
  tail -n 2 /tmp/f-out.txt | cut -c1-200 >> "$OUT"
  echo "--- exit=$code" >> "$OUT"
done
rm -rf "$dir"
echo done >> "$OUT"
