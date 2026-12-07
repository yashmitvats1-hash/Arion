#!/usr/bin/env bash
# Fresh-06 Round 6 / E2 — watch-child shapes against the pin gate and the round-6 patch.
#
# usage: round6_watch_mutants.sh [WORKDIR] [BOUND]
#   WORKDIR  directory built by round6_setup.sh      (default /tmp/fresh06-round6)
#   BOUND    outer wall-clock bound per run, seconds (default 60)
#
# The gate under test is never edited. Each shape changes only what the CLI child
# does, with count-asserted anchors in a disposable copy of arion/interfaces/cli.py:
#   W0  healthy child (control)
#   W1  main() raises at startup                      (cannot start)
#   W2  never prints its startup banner, keeps polling (live; still prints event lines)
#   W2b never prints anything at all                    (live, fully silent child)
#   W3  prints the banner, then exits 0 at once        (started, exited early, rc 0)
#   W4  prints the banner, exits 1 after 0.5 s         (started, exited early, rc 1)
#   W5  prints the banner, ignores SIGTERM, sleeps     (started, refuses to stop)
#   W6  prints the banner, sleeps without polling      (started, never does the work)
#   W7  prints the banner, then mutates the store      (the property the gate exists for)
#
# Declared runner mode M-CLEAN (round6_setup.sh). `timeout -s ABRT` + PYTHONFAULTHANDLER
# makes a hang observable (exit 124 + the Python stack). Nothing is written to the repository.
set -u
W="${1:-/tmp/fresh06-round6}"
BOUND="${2:-60}"
PY="$W/venv/bin/python"
L="$W/logs"
S="$W/scratch/watch"
NODE=tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only
MAIN_ANCHOR='def main(argv: list[str] | None = None) -> int:'
BANNER_ANCHOR='    print("watching scheduler events (Ctrl-C to stop)...", flush=True)'
EVENT_ANCHOR='                if last_id is None or e.id != last_id:'
rm -rf "$S"; mkdir -p "$S" "$L"

make() { # tree shape
  local tree="$1" shape="$2" dir="$S/$1-$2"
  cp -a "$W/$tree" "$dir"
  SHAPE="$shape" MAIN_ANCHOR="$MAIN_ANCHOR" BANNER_ANCHOR="$BANNER_ANCHOR" EVENT_ANCHOR="$EVENT_ANCHOR" \
    python3 - "$dir/arion/interfaces/cli.py" <<'PY' || { echo "PATCH FAILED $tree $shape"; return 1; }
import os, sys
p, shape = sys.argv[1], os.environ["SHAPE"]
main_anchor, banner = os.environ["MAIN_ANCHOR"], os.environ["BANNER_ANCHOR"]
event_anchor = os.environ["EVENT_ANCHOR"]
s = open(p, encoding="utf-8").read()
assert s.count(event_anchor) == 1, ("event anchor", s.count(event_anchor))
assert s.count(main_anchor) == 1, ("main anchor", s.count(main_anchor))
assert s.count(banner) == 1, ("banner anchor", s.count(banner))
if shape == "W0_healthy":
    pass
elif shape == "W1_cannot_start":
    s = s.replace(main_anchor, main_anchor + "\n    raise RuntimeError('fresh-06 W1: CLI cannot start')")
elif shape == "W2_no_banner_live":
    s = s.replace(banner, "    pass  # fresh-06 W2: startup banner suppressed; the child keeps polling")
elif shape == "W2b_fully_silent_live":
    s = s.replace(banner, "    pass  # fresh-06 W2b: startup banner suppressed")
    s = s.replace(event_anchor, "                if False:  # fresh-06 W2b: event lines suppressed")
elif shape == "W3_banner_then_exit0":
    s = s.replace(banner, banner + "\n    import sys as _s; _s.exit(0)  # fresh-06 W3")
elif shape == "W4_banner_then_exit1":
    s = s.replace(banner, banner + "\n    import sys as _s, time as _t; _t.sleep(0.5); _s.exit(1)  # fresh-06 W4")
elif shape == "W5_banner_then_ignore_sigterm":
    s = s.replace(banner, banner + "\n    import signal as _g, time as _t; _g.signal(_g.SIGTERM, _g.SIG_IGN); _t.sleep(600)  # fresh-06 W5")
elif shape == "W6_banner_then_idle":
    s = s.replace(banner, banner + "\n    import time as _t; _t.sleep(600)  # fresh-06 W6: started, never polls")
elif shape == "W7_banner_then_mutates":
    s = s.replace(banner, banner + (
        "\n    from arion.observability.events import AuditEvent as _AE  # fresh-06 W7"
        "\n    store.append_scheduler_event(_AE(kind='work.claimed', ts='2026-01-01T00:00:00+00:00',"
        " detail={'scheduler_id': 'fresh-06-mutant'}))"))
else:
    raise SystemExit("unknown shape " + shape)
open(p, "w", encoding="utf-8").write(s)
PY
}

SHAPES="${SHAPES:-W0_healthy W1_cannot_start W2_no_banner_live W2b_fully_silent_live W3_banner_then_exit0 W4_banner_then_exit1 W5_banner_then_ignore_sigterm W6_banner_then_idle W7_banner_then_mutates}"
printf 'tree\tshape\texit\tverdict\tseconds\tfinal_line\tfirst_message\tstack_at_bound\n' > "$L/e2-watch-shapes.tsv"
for tree in P R; do
  for shape in $SHAPES; do
    make "$tree" "$shape" || continue
    dir="$S/$tree-$shape"; log="$L/e2-$tree-$shape${LOG_SUFFIX:-}.log"
    start=$(date +%s.%N)
    ( cd "$dir" && env -u PYTHONPATH PYTHONFAULTHANDLER=1 timeout -s ABRT "$BOUND" \
        "$PY" -m pytest -p no:cacheprovider -rA --tb=short "$NODE" ) > "$log" 2>&1
    rc=$?
    end=$(date +%s.%N); secs=$(python3 -c "print(f'{$end-$start:.2f}')")
    if [ -n "${LEAKCHECK:-}" ]; then
      # children of the gate that are still alive after pytest has exited
      sleep 1
      leaked=$(pgrep -f "arion[.]interfaces[.]cli" | wc -l)
      printf '%s\t%s\t%s\t%s\n' "$tree" "$shape" "$rc" "$leaked" | tee -a "$L/e2-leakcheck.tsv"
    fi
    pkill -9 -f "arion[.]interfaces[.]cli" 2>/dev/null
    case "$rc" in
      0) verdict=GREEN ;;
      1) verdict=RED ;;
      124) verdict=HANG ;;
      *) verdict="EXIT$rc" ;;
    esac
    final=$(grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed)|=+ .*(passed|failed|error).* =+$" "$log" | tail -n 1 | sed -E 's/=+//g; s/^ +//; s/ +$//' | cut -c1-90)
    [ -n "$final" ] || final="(no pytest result line; still running at the ${BOUND}s bound)"
    msg=$(grep -E "^E   " "$log" | head -n 1 | sed -E 's/^E   //' | tr '\t' ' ' | cut -c1-170)
    [ -n "$msg" ] || msg="-"
    stack=$(grep -E 'File ".*(test_cli_scheduler_watch|cli)\.py", line [0-9]+ in ' "$log" | tail -n 1 | sed -E 's/.*File "([^"]+)".*line ([0-9]+) in ([A-Za-z_]+).*/\1:\2 in \3/' | cut -c1-90)
    [ -n "$stack" ] || stack="-"
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$tree" "$shape" "$rc" "$verdict" "$secs" "$final" "$msg" "$stack" | tee -a "$L/e2-watch-shapes.tsv"
  done
done
echo
echo "=== full messages ==="
for tree in P R; do for shape in $SHAPES; do
  echo "--- $tree $shape"
  grep -E "^E   " "$L/e2-$tree-$shape.log" | head -n 3 | cut -c1-260
done; done
echo "E2_DONE"
