#!/bin/bash
# Fresh-06 — one-command reproducer for the phase-2 subprocess cases (evidence-only).
#
# usage: reproduce.sh [REPO] [SHA] [WORKDIR]
#   REPO     git repository that contains SHA            (default /home/user/Arion)
#   SHA      candidate commit to validate                (default the frozen pin 5c505a41…)
#   WORKDIR  disposable directory, created if missing    (default /tmp/fresh06-repro)
#
# What it does, and nothing else:
#   1. exports SHA and main into WORKDIR (git archive; the repository is never written),
#   2. makes disposable copies and applies the five sabotage patches with count assertions,
#   3. installs pytest into WORKDIR/pylib (never into the repo or system site-packages),
#   4. runs the cases and writes one log per case plus WORKDIR/summary.tsv.
#
# It is NOT a test module: it lives under docs/, is not under tests/, and is not collected by
# testpaths = ["tests"]. It is not one of the proposed probes. Nothing under arion/** is modified.
set -u
REPO="${1:-/home/user/Arion}"
SHA="${2:-5c505a413de867d485a53ad8d66da5bd097cb9c2}"
MAIN="${FRESH06_MAIN_SHA:-77dad38ed05e4992a471f86c205a626e96ab81a0}"
W="${3:-/tmp/fresh06-repro}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "repo=$REPO sha=$SHA main=$MAIN workdir=$W"
cd "$REPO" || { echo "FATAL: cannot cd $REPO"; exit 99; }
[ "$(git cat-file -t "$SHA" 2>/dev/null)" = commit ] || { echo "FATAL: $SHA is not a commit in $REPO (git fetch it first)"; exit 98; }
[ "$(git cat-file -t "$MAIN" 2>/dev/null)" = commit ] || { echo "FATAL: $MAIN is not a commit in $REPO"; exit 98; }
echo "candidate tree: $(git rev-parse "$SHA^{tree}")"

mkdir -p "$W/logs"
for d in cand main_copy cand_foreign cand_sab cand_sab2 cand_f10sab cand_mutsab cand_rc1 site site_all; do rm -rf "$W/$d"; done
mkdir -p "$W/cand" "$W/main_copy" "$W/site" "$W/site_all"
git archive "$SHA" | tar -x -C "$W/cand" || exit 97
git archive "$MAIN" | tar -x -C "$W/main_copy" || exit 97
for d in cand_foreign cand_sab cand_sab2 cand_f10sab cand_mutsab cand_rc1; do cp -a "$W/cand" "$W/$d"; done

# ---- sabotage patches (exact, count-asserted) -------------------------------------------------
python3 - "$W" <<'PY' || exit 96
import sys
from pathlib import Path
W = Path(sys.argv[1])

def patch(tree, rel, old, new):
    p = W / tree / rel
    s = p.read_text(encoding="utf-8")
    n = s.count(old)
    assert n == 1, f"{tree}/{rel}: expected exactly 1 occurrence, found {n}"
    p.write_text(s.replace(old, new), encoding="utf-8")
    print(f"patched {tree}/{rel}")

CLI_OLD = 'if __name__ == "__main__":\n    sys.exit(main())'
CLI_NEW = ('if __name__ == "__main__":\n'
           '    raise ImportError("fresh-06 sabotage: simulated child setup/import failure")')
patch("cand_sab", "arion/interfaces/cli.py", CLI_OLD, CLI_NEW)

LOCK_OLD = '    if args.mode == "wait-write":\n'
LOCK_NEW = ('    if args.mode == "wait-write":\n'
            '        raise ImportError("fresh-06 sabotage: simulated setup failure in wait-write child")\n')
patch("cand_sab2", "scripts/_lock_demo_worker.py", LOCK_OLD, LOCK_NEW)

F10_OLD = 'def _crash_child(root):\n    import arion  # attest the tree this child actually imported\n'
F10_NEW = ('def _crash_child(root):\n'
           '    raise ImportError("fresh-06 sabotage: simulated setup failure in the F10 crash child")\n'
           '    import arion  # attest the tree this child actually imported\n')
patch("cand_f10sab", "scripts/audit_issue18_repro.py", F10_OLD, F10_NEW)
patch("cand_rc1", "scripts/audit_issue18_repro.py", F10_OLD, F10_NEW)

MUT_OLD = ('def _crash_append_child(root: Path):\n'
           '    """Runs the approved append and dies inside the capability (exit 86)."""\n')
MUT_NEW = MUT_OLD + ('    raise ImportError("fresh-06 sabotage: simulated setup failure in the mutation-crash child")\n')
patch("cand_mutsab", "tests/test_mutation_crash_integrity.py", MUT_OLD, MUT_NEW)

GATES_OLD = "UNFIXED_GATES = [\n]"
GATES_NEW = ('UNFIXED_GATES = [\n'
             '    pytest.param(repro.crash_append_duplicate, "F10", "constructed: harness breakage in a newly '
             'registered unfixed gate", id="F10-crash-append"),\n]')
patch("cand_rc1", "tests/test_issue18_audit_regressions.py", GATES_OLD, GATES_NEW)
PY

# ---- pytest into the workdir -----------------------------------------------------------------
if [ ! -d "$W/pylib/pytest" ]; then
  ( cd "$REPO" && python3 -m pip install --quiet --target "$W/pylib" "pytest==9.2.0" ) || { echo "FATAL: pip install failed"; exit 95; }
fi
PYTHONPATH="$W/pylib" python3 -c "import pytest, pluggy; print('pytest', pytest.__version__, 'pluggy', pluggy.__version__)"

# ---- controls --------------------------------------------------------------------------------
cp "$HERE/sitecustomize_children_only.py" "$W/site/sitecustomize.py"
cp "$HERE/sitecustomize_all_processes.py" "$W/site_all/sitecustomize.py"
sed "s#/tmp/f6c/cand#$W/cand#g" "$HERE/probe_splitbrain.py" > "$W/probe_splitbrain.py"
cp "$HERE/probe_wholerun.py" "$W/probe_wholerun.py"

# ---- file lists from the AST scan (no hard-coded lists) ---------------------------------------
python3 "$HERE/scan_candidate.py" "$W/cand" "$W/inventory.tsv" > "$W/scan.log" 2>&1 || { echo "FATAL: scan failed"; cat "$W/scan.log"; exit 94; }
python3 - "$W" <<'PY' || exit 93
import sys
from pathlib import Path
W = Path(sys.argv[1])
rows = [l.split("\t") for l in (W / "inventory.tsv").read_text().splitlines()[1:]]
files = sorted(dict.fromkeys(r[0] for r in rows))
legacy = [f for f in files if (W / "main_copy" / f).exists()]
new = [f for f in files if not (W / "main_copy" / f).exists()]
(W / "files_all.txt").write_text("\n".join(files) + "\n")
(W / "files_legacy.txt").write_text("\n".join(legacy) + "\n")
(W / "files_new.txt").write_text("\n".join(new) + "\n")
print(f"spawning tests={len({r[1] for r in rows})} files={len(files)} legacy={len(legacy)} candidate-only={len(new)}")
PY
ALL="$(tr '\n' ' ' < "$W/files_all.txt")"
LEGACY="$(tr '\n' ' ' < "$W/files_legacy.txt")"
NEW="$(tr '\n' ' ' < "$W/files_new.txt")"
ISSUE18="tests/test_issue18_audit_regressions.py"
F10NODE="$ISSUE18::test_issue18_fixed_invariant[F10-crash-append]"
WATCH="tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only"
SIB="tests/test_reservation_observability.py::test_cli_watch_shows_reservation_kinds"
MUT="tests/test_mutation_crash_integrity.py::test_crash_window_no_blind_replay_and_recovery_fences"
DES="$ISSUE18::test_issue18_desired_invariant"
FIX="$ISSUE18::test_issue18_fixed_invariant"
LOCK="tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order"
P=("PYTHONPATH=$W/pylib")
SB=("PYTHONPATH=$W/site:$W/pylib" "FRESH06_FOREIGN_ARION=$W/cand_foreign")
SBC=("PYTHONPATH=$W/site:$W/pylib")
WR=("PYTHONPATH=$W/site_all:$W/pylib" "FRESH06_FOREIGN_ARION=$W/main_copy")
AF=("PYTHONPATH=$W/cand_foreign:$W/pylib")
AL=("PYTHONPATH=$W/pylib:$W/cand_foreign")
ONLY="${FRESH06_ONLY:-}"   # optional space-separated label prefixes; empty = run everything

[ -n "$ONLY" ] || : > "$W/summary.tsv"
run() {  # label tree timeout env... -- pytest-args...
  local label="$1" tree="$2" tmo="$3"; shift 3
  if [ -n "$ONLY" ]; then
    local hit=0 pfx; for pfx in $ONLY; do case "$label" in "$pfx"*) hit=1;; esac; done
    [ "$hit" = 1 ] || return 0
  fi
  local envs=(); while [ "$1" != "--" ]; do envs+=("$1"); shift; done; shift
  local log="$W/logs/$label.log" start end rc final
  start=$(date +%s.%N)
  if [ "$tmo" = "0" ]; then
    ( cd "$tree" && env "${envs[@]}" python3 -m pytest -p no:cacheprovider -rs "$@" ) > "$log" 2>&1; rc=$?
  else
    ( cd "$tree" && timeout "$tmo" env "${envs[@]}" python3 -m pytest -p no:cacheprovider -rs "$@" ) > "$log" 2>&1; rc=$?
  fi
  end=$(date +%s.%N)
  final=$(grep -E "passed|failed|error|xfail|no tests ran" "$log" | tail -n 1)
  [ -n "$final" ] || final="(no pytest result line)"
  printf "%s\t%s\t%s\t%s\t%s\n" "$label" "$tree" "$rc" "$(python3 -c "print(round($end-$start,2))")" "$final" | tee -a "$W/summary.tsv"
}

echo "=== cases ==="
run C1_baseline_all            "$W/cand"        0  "${P[@]}"   -- $ALL $ISSUE18
run C2_splitbrain_children     "$W/cand"        0  "${SB[@]}"  -- $(echo $ALL | tr ' ' '\n' | grep -v '^tests/test_f10_child_import_attestation.py$' | tr '\n' ' ') $ISSUE18
run P1_probe_splitbrain_on     "$W/cand"        0  "${SB[@]}"  -- -s "$W/probe_splitbrain.py"
run P2_probe_splitbrain_ctrl   "$W/cand"        0  "${SBC[@]}" -- -s "$W/probe_splitbrain.py"
run D0_watch_pristine          "$W/cand"        0  "${P[@]}"  -- "$WATCH"
run D1_watch_dead_child        "$W/cand_sab"    0  "${P[@]}"  -- "$WATCH"
run D2_watch_sibling_negative  "$W/cand_sab"    0  "${P[@]}"  -- "$SIB"
run E0_f10_pristine            "$W/cand"        0  "${P[@]}"  -- "$F10NODE"
run E1_f10_setup_failure       "$W/cand_f10sab" 0  "${P[@]}"  -- "$F10NODE"
run F0_mutcrash_pristine       "$W/cand"        0  "${P[@]}"  -- "$MUT"
run F1_mutcrash_setup_failure  "$W/cand_mutsab" 0  "${P[@]}"  -- "$MUT"
run G1_rc1_desired_gate        "$W/cand_rc1"    0  "${P[@]}"  -- "$DES"
run G2_rc1_fixed_gate          "$W/cand_rc1"    0  "${P[@]}"  -- "$FIX"
run H0_lockfair_pristine       "$W/cand"        0  "${P[@]}"  -- "$LOCK"
run H1_lockfair_dead_worker    "$W/cand_sab2"  30  "${P[@]}"  -- "$LOCK"
run A1_oracle_foreign_first    "$W/cand"        0  "${AF[@]}"  -- "$F10NODE"
run A2_oracle_foreign_last     "$W/cand"        0  "${AL[@]}"  -- "$F10NODE"
run I1_wholerun_legacy         "$W/cand"        0  "${WR[@]}"  -- $LEGACY
run I2c_wholerun_new           "$W/cand"        0  "${WR[@]}"  -- $NEW --continue-on-collection-errors --tb=no -rf
run P3_probe_wholerun          "$W/cand"        0  "${WR[@]}"  -- -s "$W/probe_wholerun.py"

echo
echo "=== summary (label, tree, exit, elapsed_s, final line) ==="
column -t -s $'\t' "$W/summary.tsv" 2>/dev/null || cat "$W/summary.tsv"
echo
echo "logs: $W/logs/   summary: $W/summary.tsv"
