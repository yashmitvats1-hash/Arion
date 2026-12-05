#!/usr/bin/env bash
# Round 3 Agent 1 audit: native full test suite of each production candidate
# (their own tree, their own tests; my copied gate files are removed first so
# the result is the candidate's own claim, not my gates).
set -u
OUT=/tmp/r3
for name in a6_37d122c8 a3_b359d664 a10_b976ac2b; do
  d="$OUT/wt/$name"
  rm -f "$d/tests/test_round21_outcome_truth.py" "$d/tests/test_round22_false_success_loop.py"
  {
    echo "tree=$name sha=$(git -C /home/user/Arion rev-parse "$(git -C /home/user/Arion rev-parse --verify "origin/arena/${name#*_}-arion" 2>/dev/null || echo HEAD)") date=$(date -u +%FT%TZ)"
    (cd "$d" && PYTHONPATH="$d" /tmp/r3venv/bin/python -m pytest -ra -p no:cacheprovider)
    echo "pytest_exit=$?"
  } > "$OUT/full-$name.txt" 2>&1
  echo "done $name $(tail -1 "$OUT/full-$name.txt")"
done
echo ALL_DONE
