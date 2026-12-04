#!/usr/bin/env bash
# Round 3 Agent 1 audit: run the Round 2.1/2.2 outcome-truth gate tests
# (tests only, no production change) against every production candidate tree.
# Read-only with respect to every branch: trees are extracted with git archive.
set -u
REPO=/home/user/Arion
OUT=/tmp/r3
mkdir -p "$OUT/wt"
if [ ! -x /tmp/r3venv/bin/python ]; then
  python3 -m venv /tmp/r3venv
  /tmp/r3venv/bin/python -m pip install -q "pytest>=8.0"
fi
/tmp/r3venv/bin/python -m pytest --version

run_tree() {
  local name="$1"
  local sha="$2"
  local d="$OUT/wt/$name"
  rm -rf "$d"; mkdir -p "$d"
  git -C "$REPO" archive "$sha" | tar -x -C "$d" || { echo "ARCHIVE FAILED $name"; return 1; }
  cp "$REPO/tests/test_round21_outcome_truth.py" "$REPO/tests/test_round22_false_success_loop.py" "$d/tests/"
  {
    echo "tree=$name sha=$sha date=$(date -u +%FT%TZ)"
    (cd "$d" && PYTHONPATH="$d" /tmp/r3venv/bin/python -c "import arion, sys; print('arion=' + arion.__file__); print('python=' + sys.version.split()[0])")
    (cd "$d" && PYTHONPATH="$d" /tmp/r3venv/bin/python -m pytest \
        tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py \
        -ra --runxfail -p no:cacheprovider)
    echo "pytest_exit=$?"
  } > "$OUT/gate-$name.txt" 2>&1
  echo "done $name $(tail -1 "$OUT/gate-$name.txt")"
}

run_tree main        77dad38
run_tree mine        0b00b32
run_tree a6_37d122c8 0ba6b8e
run_tree a3_b359d664 0dae803
run_tree a10_b976ac2b f52539d
run_tree a11_9ec54f5d 865a55c
run_tree a12_6e25153b 62a5355
run_tree a4_774aeba4 6a89076
echo ALL_DONE
