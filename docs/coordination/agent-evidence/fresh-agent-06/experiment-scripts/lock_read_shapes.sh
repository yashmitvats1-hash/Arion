#!/usr/bin/env bash
# Fresh-06 Round 5 — bounded-read shapes for the lock-fairness gate on the frozen pin.
#
# usage: lock_read_shapes.sh [REPO] [SHA] [WORKDIR] [PYLIB]
#   REPO     repository to export from                 (default /home/user/Arion)
#   SHA      commit to export                          (default the frozen pin)
#   WORKDIR  disposable directory                      (default /tmp/fresh06-lock-shapes)
#   PYLIB    directory that contains pytest            (default $WORKDIR/pylib; e.g. the
#            reproducer's WORKDIR/pylib, or `pip install --target <dir> "pytest==9.2.0"`
#            run from the repository root)
#
# The test file is never edited. Each shape changes only what the `wait-write` child of
# scripts/_lock_demo_worker.py does, with count-asserted anchors, in a disposable copy:
#   S1  dies before printing its QUEUED marker        (setup failure before the marker)
#   S2  dies after the marker, before the final JSON   (child killed mid-wait)
#   S3  stays alive and never prints a marker          (live silent child)
#   S4  stays alive, prints the marker, never the JSON (live silent child after the marker)
#
# Each run is bounded by `timeout -s ABRT $BOUND`; PYTHONFAULTHANDLER=1 makes the SIGABRT dump
# the Python stack, which shows which read the gate is stuck in. Exit 124 = still running at
# the bound. Nothing is written to the repository.
set -u
REPO="${1:-/home/user/Arion}"
SHA="${2:-5c505a413de867d485a53ad8d66da5bd097cb9c2}"
W="${3:-/tmp/fresh06-lock-shapes}"
PYLIB="${4:-$W/pylib}"
BOUND="${BOUND:-20}"
NODE=tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order

[ -d "$PYLIB/_pytest" ] || { echo "no pytest in $PYLIB (see usage)"; exit 2; }
rm -rf "$W"; mkdir -p "$W"
git -C "$REPO" archive "$SHA" | tar -x -C "$W" --one-top-level=base
BASE="$W/base"
files=$(find "$BASE" -type f | wc -l)
[ "$files" = "586" ] || { echo "unexpected export size: $files files (expected 586)"; exit 3; }

OLD='    if args.mode == "wait-write":\n'
OLD2='                print("QUEUED " + json.dumps(info), flush=True)\n'

make() { # name mode
  cp -a "$BASE" "$W/$1"
  OLD="$OLD" OLD2="$OLD2" python3 - "$W/$1/scripts/_lock_demo_worker.py" "$2" <<'PY'
import os, sys
p, mode = sys.argv[1], sys.argv[2]
s = open(p, encoding="utf-8").read()
old = os.environ["OLD"].encode().decode("unicode_escape")
old2 = os.environ["OLD2"].encode().decode("unicode_escape")
assert s.count(old) == 1, ("anchor wait-write", s.count(old))
assert s.count(old2) == 1, ("anchor QUEUED print", s.count(old2))
if mode == "S1_dead_before_marker":
    s = s.replace(old, old + '        raise ImportError("fresh-06 S1: simulated setup failure before any marker")\n')
elif mode == "S2_dead_after_marker":
    s = s.replace(old2, old2 + '                os._exit(1)  # fresh-06 S2: die after the marker, before the final JSON\n')
elif mode == "S3_live_silent_before_marker":
    s = s.replace(old, old + '        time.sleep(600)  # fresh-06 S3: live child, never prints a marker\n')
elif mode == "S4_live_silent_after_marker":
    s = s.replace(old2, old2 + '                time.sleep(600)  # fresh-06 S4: live child, marker printed, no final JSON\n')
else:
    raise SystemExit("unknown mode " + mode)
open(p, "w", encoding="utf-8").write(s)
PY
}

SHAPES="S1_dead_before_marker S2_dead_after_marker S3_live_silent_before_marker S4_live_silent_after_marker"
for m in $SHAPES; do make "$m" "$m"; done

printf 'shape\texit\tseconds\tpytest_final_line\tstack_at_bound\n' > "$W/shapes.tsv"
for m in $SHAPES; do
  T="$W/$m"
  start=$(date +%s.%N)
  # The pin's addopts already contains -q; a second -q would suppress the final count line.
  ( cd "$T" && PYTHONPATH="$PYLIB" PYTHONFAULTHANDLER=1 timeout -s ABRT "$BOUND" \
      python3 -m pytest -p no:cacheprovider -rs "$NODE" > "$W/$m.log" 2>&1 )
  rc=$?
  end=$(date +%s.%N)
  secs=$(python3 -c "print(f'{$end-$start:.2f}')")
  pkill -f "lock_demo_worker[.]py" 2>/dev/null   # bracket form: never matches this script
  final=$(grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed)" "$W/$m.log" | tail -n 1 | cut -c1-120)
  [ -n "$final" ] || final="(no pytest result line; still running at the ${BOUND}s bound)"
  stack=$(grep -E 'File ".*test_lock_fairness_subprocess\.py", line [0-9]+ in ' "$W/$m.log" \
          | tail -n 1 | sed -E 's/.*line ([0-9]+) in ([A-Za-z_]+).*/line \1 in \2/')
  [ -n "$stack" ] || stack="-"
  printf '%s\t%s\t%s\t%s\t%s\n' "$m" "$rc" "$secs" "$final" "$stack" | tee -a "$W/shapes.tsv"
done

for m in $SHAPES; do
  echo "--- $m"
  grep -A 3 "Current thread" "$W/$m.log" | cut -c1-160
  grep -E "^E  |AssertionError" "$W/$m.log" | head -n 2 | cut -c1-160
done
echo "logs: $W/*.log   table: $W/shapes.tsv"
echo "SHAPES_DONE"
