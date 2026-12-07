#!/bin/bash
for pair in "a8_cbd98b0 /tmp/r3/wt3/a8_cbd98b0" "a12r3_0a4c9b4 /tmp/r3/wt6/a12r3_0a4c9b4" "a22r3_5a2714b /tmp/r3/wt6/a22r3_5a2714b"; do
  set -- $pair; n=$1; d=$2
  # remove the gate modules copied in for the matrix so the native suite is the tree's own
  rm -f "$d/tests/test_round21_outcome_truth.py" "$d/tests/test_round22_false_success_loop.py" "$d/tests/test_round3_coordination_gates.py"
  ( cd "$d" && { echo "tree=$n date=$(date -u +%FT%TZ)"; PYTHONPATH="$d" /tmp/r3venv/bin/python -m pytest -ra -p no:cacheprovider; echo "pytest_exit=$?"; } > "/tmp/r3/native3-$n.txt" 2>&1 )
  echo "$n done: $(grep -E 'passed|failed|error' /tmp/r3/native3-$n.txt | tail -1)"
done
echo "native done"
