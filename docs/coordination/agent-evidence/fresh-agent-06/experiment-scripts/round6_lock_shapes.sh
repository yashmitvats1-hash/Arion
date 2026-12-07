#!/usr/bin/env bash
# Fresh-06 Round 6 / E3 — bounded-read shapes for the lock-fairness gate, on the pin
# (P) and on the pin + Agent 29 round-6 patch (R).
#
# usage: round6_lock_shapes.sh [WORKDIR] [BOUND] [REPEATS]
#   WORKDIR  directory built by round6_setup.sh        (default /tmp/fresh06-round6)
#   BOUND    outer wall-clock bound per shape, seconds (default 20)
#   REPEATS  repeat runs of the unmodified gate file   (default 15)
#   PARTS    which parts to run, any of A B C D        (default ABCD)
#   LONG     bound for Part D, seconds                 (default 120)
#
# Part A  the four child shapes, through the real gate (the test file is never edited;
#         only scripts/_lock_demo_worker.py changes, with count-asserted anchors):
#           S1  dies before printing its QUEUED marker
#           S2  dies after the marker, before the final JSON
#           S3  stays alive and never prints a marker
#           S4  stays alive, prints the marker, never the JSON
# Part B  direct probes of _read_json (the function the round-6 patch bounds):
#           dead_before / dead_after / live_silent      (timeout=2, as Agent 29 probes)
#           burst_alive  marker+JSON in ONE write, child stays alive
#           burst_exit   marker+JSON in ONE write, child exits
#           split_alive  marker and JSON in two writes 0.3 s apart, child stays alive
#         The burst shapes consume the marker line first, exactly as the gate's marker
#         loop does, and then call _read_json.
# Part C  REPEATS runs of the unmodified gate file on P and R (stability control).
# Part D  S4 on R with a long bound: the patched reader's own budget is 90 s, so this
#         shows it terminates (RED) where the pin never does.
#
# Declared runner mode M-CLEAN. `timeout -s ABRT` + PYTHONFAULTHANDLER makes a hang
# observable (exit 124 + the Python stack). Nothing is written to the repository.
set -u
W="${1:-/tmp/fresh06-round6}"
BOUND="${2:-20}"
REPEATS="${3:-15}"
PARTS="${PARTS:-ABCD}"
LONG="${LONG:-120}"
PY="$W/venv/bin/python"
L="$W/logs"
S="$W/scratch/lock"
NODE=tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order
OLD='    if args.mode == "wait-write":\n'
OLD2='                print("QUEUED " + json.dumps(info), flush=True)\n'
case "$PARTS" in *A*) rm -rf "$S" ;; esac
mkdir -p "$S" "$L"

make() { # tree shape
  local tree="$1" shape="$2" dir="$S/$1-$2"
  cp -a "$W/$tree" "$dir"
  OLD="$OLD" OLD2="$OLD2" python3 - "$dir/scripts/_lock_demo_worker.py" "$shape" <<'PY' || { echo "PATCH FAILED $tree $shape"; return 1; }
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
    s = s.replace(old2, old2 + '                time.sleep(600)  # fresh-06 S4: marker printed, no final JSON\n')
else:
    raise SystemExit("unknown mode " + mode)
open(p, "w", encoding="utf-8").write(s)
PY
}

shape_row() { # tree shape bound logfile
  local tree="$1" shape="$2" bound="$3" log="$4"
  local dir="$S/$tree-$shape" start end secs rc verdict final msg stack
  start=$(date +%s.%N)
  ( cd "$dir" && env -u PYTHONPATH PYTHONFAULTHANDLER=1 timeout -s ABRT "$bound" \
      "$PY" -m pytest -p no:cacheprovider -rA --tb=short "$NODE" ) > "$log" 2>&1
  rc=$?
  end=$(date +%s.%N); secs=$(python3 -c "print(f'{$end-$start:.2f}')")
  pkill -9 -f "lock_demo_worker[.]py" 2>/dev/null
  case "$rc" in 0) verdict=GREEN ;; 1) verdict=RED ;; 124) verdict=HANG ;; *) verdict="EXIT$rc" ;; esac
  final=$(grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed)|=+ .*(passed|failed|error).* =+$" "$log" | tail -n 1 | sed -E 's/=+//g; s/^ +//; s/ +$//' | cut -c1-90)
  [ -n "$final" ] || final="(no pytest result line; still running at the ${bound}s bound)"
  msg=$(grep -E "^E   " "$log" | head -n 1 | sed -E 's/^E   //' | tr '\t' ' ' | cut -c1-150)
  [ -n "$msg" ] || msg="-"
  stack=$(grep -E 'File ".*test_lock_fairness_subprocess\.py", line [0-9]+ in ' "$log" | tail -n 1 | sed -E 's/.*line ([0-9]+) in ([A-Za-z_]+).*/line \1 in \2/' | cut -c1-60)
  [ -n "$stack" ] || stack="-"
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$tree" "$shape" "$rc" "$verdict" "$secs" "$final" "$msg" "$stack"
}

SHAPES="S1_dead_before_marker S2_dead_after_marker S3_live_silent_before_marker S4_live_silent_after_marker"
case "$PARTS" in *A*)
echo "=== Part A: the four child shapes through the real gate (bound ${BOUND}s) ==="
printf 'tree\tshape\texit\tverdict\tseconds\tfinal_line\tfirst_message\tstack_at_bound\n' > "$L/e3-lock-shapes.tsv"
for tree in P R; do
  for shape in $SHAPES; do
    make "$tree" "$shape" || continue
    shape_row "$tree" "$shape" "$BOUND" "$L/e3-$tree-$shape.log" | tee -a "$L/e3-lock-shapes.tsv"
  done
done
echo
;; esac

case "$PARTS" in *B*)
echo "=== Part B: direct _read_json probes (per-case bound 8s, reader timeout=2) ==="
cat > "$S/probe.py" <<'PY'
import json, subprocess, sys, time
tree, case = sys.argv[1], sys.argv[2]
sys.path.insert(0, tree)
from tests.test_lock_fairness_subprocess import _read_json
BURST = "import sys, time; sys.stdout.write('QUEUED {}\\n{\\\"ok\\\": 1}\\n'); sys.stdout.flush(); "
CODES = {
    "dead_before": "import sys; sys.exit(0)",
    "dead_after": "import sys; print('M', flush=True); sys.exit(0)",
    "live_silent": "import time; time.sleep(300)",
    "burst_alive": BURST + "time.sleep(300)",
    "burst_exit": BURST + "sys.exit(0)",
    # marker and JSON in SEPARATE writes 0.3 s apart, child stays alive: isolates
    # "the next line was already in the parent's buffer" from "the child is silent"
    "split_alive": ("import sys, time; print('QUEUED {}', flush=True); time.sleep(0.3); "
                    "print('{\\\"ok\\\": 1}', flush=True); time.sleep(300)"),
}
p = subprocess.Popen([sys.executable, "-c", CODES[case]], stdout=subprocess.PIPE, text=True)
t0 = time.time()
try:
    if case.startswith("burst") or case.startswith("split"):
        marker = p.stdout.readline()          # what the gate's marker loop does
        assert marker.startswith("QUEUED"), marker
    out, lines = _read_json(p, timeout=2)
    print(f"RETURNED json={json.dumps(out, sort_keys=True)} lines={lines}")
except BaseException as exc:
    print(f"RAISED {type(exc).__name__}: {str(exc)[:120]}")
finally:
    print(f"elapsed={time.time()-t0:.2f}s")
    p.kill()
PY
printf 'tree\tcase\toutcome\tseconds\n' > "$L/e3-readjson-probes.tsv"
for tree in P R; do
  for case in dead_before dead_after live_silent burst_alive burst_exit split_alive; do
    start=$(date +%s.%N)
    out=$( cd "$W/$tree" && env -u PYTHONPATH timeout -s ABRT 8 "$PY" "$S/probe.py" "$W/$tree" "$case" 2>&1 )
    rc=$?
    end=$(date +%s.%N); secs=$(python3 -c "print(f'{$end-$start:.2f}')")
    if [ "$rc" = 124 ]; then outcome="HANG"; else outcome=$(echo "$out" | tr '\n' ' ' | cut -c1-150); fi
    printf '%s\t%s\t%s\t%s\n' "$tree" "$case" "$outcome" "$secs" | tee -a "$L/e3-readjson-probes.tsv"
  done
done
echo
;; esac

case "$PARTS" in *C*)
echo "=== Part C: ${REPEATS} repeat runs of the unmodified gate file ==="
printf 'tree\trun\texit\tfinal_line\n' > "$L/e3-repeats.tsv"
for tree in P R; do
  pass=0; fail=0
  for i in $(seq 1 "$REPEATS"); do
    log="$L/e3-repeat-$tree-$i.log"
    ( cd "$W/$tree" && env -u PYTHONPATH "$PY" -m pytest -p no:cacheprovider -rA --tb=line \
        tests/test_lock_fairness_subprocess.py ) > "$log" 2>&1
    rc=$?
    final=$(grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed)" "$log" | tail -n 1 | cut -c1-70)
    [ -n "$final" ] || final="(no result line)"
    printf '%s\t%s\t%s\t%s\n' "$tree" "$i" "$rc" "$final" >> "$L/e3-repeats.tsv"
    if [ "$rc" = 0 ]; then pass=$((pass+1)); else fail=$((fail+1)); fi
  done
  echo "$tree: $pass/$REPEATS runs exit 0, $fail non-zero"
done
awk -F'\t' 'NR>1 {k=$1; if ($3==0) ok[k]++; else bad[k]++} END {for (k in ok) printf "%s ok=%d non-zero=%d\n", k, ok[k], bad[k]+0}' "$L/e3-repeats.tsv" | sort
echo
;; esac

case "$PARTS" in *D*)
echo "=== Part D: S4 with a ${LONG}s bound (the patched reader's own budget is 90s) ==="
printf 'tree\tshape\texit\tverdict\tseconds\tfinal_line\tfirst_message\tstack_at_bound\n' > "$L/e3-long-bound.tsv"
for tree in P R; do
  make "$tree" S4_live_silent_after_marker || continue
  shape_row "$tree" S4_live_silent_after_marker "$LONG" "$L/e3-long-$tree-S4.log" | tee -a "$L/e3-long-bound.tsv"
done
echo
;; esac
echo "E3_DONE"
