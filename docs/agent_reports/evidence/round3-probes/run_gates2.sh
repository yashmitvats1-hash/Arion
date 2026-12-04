#!/usr/bin/env bash
# Round 3 Agent 1 audit, second pass: Round 3 heads (2026-12-04 ~11:16Z).
# Read-only: trees are extracted with `git archive`; no branch is modified.
set -u
REPO=/home/user/Arion
OUT=/tmp/r3
mkdir -p "$OUT/wt3"

gates() {
  local name="$1"
  local sha="$2"
  local d="$OUT/wt3/$name"
  rm -rf "$d"; mkdir -p "$d"
  git -C "$REPO" archive "$sha" | tar -x -C "$d" || { echo "ARCHIVE FAILED $name"; return 1; }
  cp "$REPO/tests/test_round21_outcome_truth.py" "$REPO/tests/test_round22_false_success_loop.py" \
     "$REPO/tests/test_round3_coordination_gates.py" "$d/tests/"
  {
    echo "tree=$name sha=$sha date=$(date -u +%FT%TZ)"
    (cd "$d" && PYTHONPATH="$d" /tmp/r3venv/bin/python -c "import arion; print('arion=' + arion.__file__)")
    echo "### round21+round22 gates (--runxfail)"
    (cd "$d" && PYTHONPATH="$d" /tmp/r3venv/bin/python -m pytest \
        tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py \
        -ra --runxfail -p no:cacheprovider)
    echo "pytest_exit=$?"
    echo "### round3 gates (--runxfail)"
    (cd "$d" && PYTHONPATH="$d" /tmp/r3venv/bin/python -m pytest \
        tests/test_round3_coordination_gates.py -ra --runxfail -p no:cacheprovider)
    echo "pytest_exit=$?"
  } > "$OUT/g3-$name.txt" 2>&1
  echo "gates done $name"
}

native() {
  local name="$1"
  local d="$OUT/wt3/$name"
  rm -f "$d/tests/test_round21_outcome_truth.py" "$d/tests/test_round22_false_success_loop.py" \
        "$d/tests/test_round3_coordination_gates.py"
  {
    echo "tree=$name date=$(date -u +%FT%TZ)"
    (cd "$d" && PYTHONPATH="$d" /tmp/r3venv/bin/python -m pytest -ra -p no:cacheprovider)
    echo "pytest_exit=$?"
  } > "$OUT/native3-$name.txt" 2>&1
  echo "native done $name $(tail -1 "$OUT/native3-$name.txt")"
}

gates a6r3_baa315b baa315b
gates a3r3_f10fda7 f10fda7
gates a11r3_39ade73 39ade73
gates a8_cbd98b0 cbd98b0
gates a27_5d0067f 5d0067f
gates a10_f52539d f52539d
native a6r3_baa315b
native a3r3_f10fda7
native a11r3_39ade73
echo ALL_DONE
