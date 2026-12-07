#!/usr/bin/env bash
# Fresh-06 Round 6 / E6 — what does each child-spawning gate do when its child cannot
# import `arion` at all, or imports a FOREIGN tree?
#
# usage: round6_child_import_experiments.sh [WORKDIR] [RUNS]
#   WORKDIR  directory built by round6_setup.sh          (default /tmp/fresh06-round6)
#   RUNS     space-separated subset of:
#              P-poison P-foreign R-poison R-foreign     (default: all four)
#
# The 86 spawning tests are the node IDs of the Round-5 inventory predicate (rank-pin.tsv).
# Two import hooks are injected through a `sitecustomize.py` on PYTHONPATH; both leave the
# pytest parent on the tree under test and only redirect children:
#   poison   `import arion` raises ImportError in every child
#   foreign  `import arion` resolves to the `main` export (M) in every child
# Diagnostic mode M-DIAG = M-CLEAN plus pytest-timeout, so a wedged gate is a recorded
# outcome (FAILED ... Timeout) instead of a hung run.  M-DIAG is NOT the declared runner
# mode and its counts are never pooled with M-CLEAN counts.
#
# Known limits (stated in the report): a child that scrubs or replaces PYTHONPATH does not
# load the hook; such tests are annotated in the merge step.
set -u
W="${1:-/tmp/fresh06-round6}"
RUNS="${2:-P-poison P-foreign R-poison R-foreign}"
PY="$W/venv/bin/python"
L="$W/logs"
H="$W/hooks"
mkdir -p "$L" "$H/poison" "$H/foreign"

[ -f "$W/rank-pin.tsv" ] || { echo "FATAL: $W/rank-pin.tsv missing (run round6_rank_children.py first)"; exit 9; }
awk -F'\t' 'NR>1 {print $3}' "$W/rank-pin.tsv" | sort -u > "$W/spawning-nodeids.txt"
echo "node ids: $(wc -l < "$W/spawning-nodeids.txt")"

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cp "$HERE/round6_hook_poison.py" "$H/poison/sitecustomize.py"
cp "$HERE/round6_hook_foreign.py" "$H/foreign/sitecustomize.py"

if [ ! -x "$W/venv_diag/bin/python" ]; then
  python3 -m venv "$W/venv_diag" || exit 6
  "$W/venv_diag/bin/python" -m pip install --quiet --disable-pip-version-check "pytest==9.2.0" "pytest-timeout" || exit 6
fi
"$W/venv_diag/bin/python" -c "import pytest, importlib.metadata as m; print('M-DIAG pytest', pytest.__version__, 'pytest-timeout', m.version('pytest-timeout'))"

run_one() { # tree hook timeout
  local tree="$1" hook="$2" tmo="$3"
  local name="$tree-$hook"
  local log="$L/e6-$name.log" xml="$L/e6-$name.xml"
  local start end secs rc
  start=$(date +%s.%N)
  : > "$L/e6-$name-hooklog.tsv"
  ( cd "$W/$tree" && PYTHONPATH="$H/$hook" FRESH06_FOREIGN_ARION="$W/M" PYTHONDONTWRITEBYTECODE=1 \
      FRESH06_HOOK_LOG="$L/e6-$name-hooklog.tsv" \
      timeout -s ABRT 2400 "$W/venv_diag/bin/python" -m pytest -p no:cacheprovider -rA --tb=line \
      --timeout="$tmo" --timeout-method=signal --junitxml="$xml" $(cat "$W/spawning-nodeids.txt") ) > "$log" 2>&1
  rc=$?
  end=$(date +%s.%N); secs=$(python3 -c "print(f'{$end-$start:.2f}')")
  pkill -9 -f "lock_demo_worker[.]py" 2>/dev/null
  pkill -9 -f "_scheduler_.*_worker[.]py" 2>/dev/null
  pkill -9 -f "arion[.]interfaces[.]cli" 2>/dev/null
  printf '%s\t%s\t%s\t%s\n' "$tree" "$hook" "$rc" "$secs" > "$L/e6-$name-meta.tsv"
  echo "== $name exit=$rc seconds=$secs"
  grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed|xpassed)|=+ .*(passed|failed|error|skipped|xfailed).* =+$" "$log" | tail -n 1 | cut -c1-120
  # per-node outcomes, with the first error line of each failure
  python3 - "$log" "$L/e6-$name-outcomes.tsv" <<'PY'
import re, sys
log, out = sys.argv[1], sys.argv[2]
text = open(log, encoding="utf-8", errors="replace").read().splitlines()
rows, current = [], None
for line in text:
    m = re.match(r"^(PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS) (\S+)(?: - (.*))?$", line)
    if m:
        current = {"outcome": m.group(1), "node": m.group(2), "detail": (m.group(3) or "")[:160]}
        rows.append(current)
        continue
    m2 = re.match(r"^E   (.*)$", line)
    if m2 and current is not None and not current["detail"]:
        current["detail"] = m2.group(1)[:160]
with open(out, "w", encoding="utf-8") as fh:
    fh.write("node\toutcome\tdetail\n")
    for r in rows:
        fh.write(f"{r['node']}\t{r['outcome']}\t{r['detail']}\n")
print(f"rows={len(rows)}")
PY
  # which tests had at least one child that reached the hook
  python3 - "$L/e6-$name-hooklog.tsv" "$L/e6-$name-hookreach.tsv" <<'PY'
import collections, sys
src, out = sys.argv[1], sys.argv[2]
per = collections.Counter()
for line in open(src, encoding="utf-8", errors="replace"):
    parts = line.rstrip("\n").split("\t")
    if len(parts) < 4:
        continue
    node = parts[1].split(" (", 1)[0].split("[", 1)[0]
    if node:
        per[node] += 1
with open(out, "w", encoding="utf-8") as fh:
    fh.write("node\tchildren_reached_by_hook\n")
    for node, n in sorted(per.items()):
        fh.write(f"{node}\t{n}\n")
print(f"hook reached a child in {len(per)} tests ({sum(per.values())} child imports)")
PY
}

for r in $RUNS; do
  case "$r" in
    P-poison)  run_one P poison 90 ;;
    P-foreign) run_one P foreign 120 ;;
    R-poison)  run_one R poison 90 ;;
    R-foreign) run_one R foreign 120 ;;
    *) echo "unknown run $r" ;;
  esac
done

# one row per run, from the files the run left behind
printf 'tree\thook\texit\tseconds\tfinal_line\toutcome_rows\ttests_with_hook_reach\tchild_imports_reached\n' > "$L/e6-summary.tsv"
for r in $RUNS; do
  tree="${r%%-*}"; hook="${r#*-}"; name="$tree-$hook"
  [ -f "$L/e6-$name-meta.tsv" ] || continue
  meta=$(cut -f3,4 "$L/e6-$name-meta.tsv" | tr '\t' '\t')
  final=$(grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed|xpassed)|=+ .*(passed|failed|error|skipped|xfailed).* =+$" "$L/e6-$name.log" | tail -n 1 | sed -E 's/=+//g; s/^ +//; s/ +$//' | cut -c1-90)
  rows=$(( $(wc -l < "$L/e6-$name-outcomes.tsv") - 1 ))
  reach_tests=$(( $(wc -l < "$L/e6-$name-hookreach.tsv") - 1 ))
  reach_imports=$(awk -F'\t' 'NR>1 {s+=$2} END {print s+0}' "$L/e6-$name-hookreach.tsv")
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$tree" "$hook" "$meta" "$final" "$rows" "$reach_tests" "$reach_imports" >> "$L/e6-summary.tsv"
done
cat "$L/e6-summary.tsv"
echo "E6_DONE"
