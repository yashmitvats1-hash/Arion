#!/bin/bash
# Round 2 + Round 3 gate modules, --runxfail, on every active head.
SRC=/home/user/Arion
GATES="tests/test_round21_outcome_truth.py tests/test_round22_false_success_loop.py tests/test_round3_coordination_gates.py"
run() { # name dir
  for f in $GATES; do cp "$SRC/$f" "$2/$f"; done
  ( cd "$2" && PYTHONPATH="$2" /tmp/r3venv/bin/python -m pytest $GATES -ra --runxfail -p no:cacheprovider > "/tmp/r3/allgates-$1.txt" 2>&1 )
  echo "$1 done: $(grep -E 'passed|failed|error' /tmp/r3/allgates-$1.txt | tail -1)"
}
run main /tmp/r3/wt/main
run mine /tmp/r3/wt/mine
run a6 /tmp/r3/wt2/a6
run a6r3 /tmp/r3/wt4/a6r3
run a3 /tmp/r3/wt/a3_b359d664
run a3r3 /tmp/r3/wt5/a3r3
run a10 /tmp/r3/wt/a10_b976ac2b
run a10r3 /tmp/r3/wt6/a10r3_1b1f691
run a11 /tmp/r3/wt/a11_9ec54f5d
run a11r3 /tmp/r3/wt3/a11r3_39ade73
run a12 /tmp/r3/wt/a12_6e25153b
run a12r3 /tmp/r3/wt6/a12r3_0a4c9b4
run a4 /tmp/r3/wt/a4_774aeba4
run a4r3 /tmp/r3/wt6/a4_127f475
run a8 /tmp/r3/wt3/a8_cbd98b0
run a9 /tmp/r3/wt6/a9_0ffa517
run a22r3 /tmp/r3/wt6/a22r3_5a2714b
run a24 /tmp/r3/wt6/a24_82b6673
run a27 /tmp/r3/wt3/a27_5d0067f
run a19 /tmp/r3/wt6/a19_3b7fb57
echo "all gates done"
