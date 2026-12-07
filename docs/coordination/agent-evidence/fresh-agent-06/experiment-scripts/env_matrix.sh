#!/bin/bash
# Fresh-06 — Round 5 environment matrix for the subprocess lane (evidence-only).
#
# usage: env_matrix.sh [REPO] [SHA] [WORKDIR]
#   REPO     git repository that contains SHA            (default /home/user/Arion)
#   SHA      candidate commit to validate                (default the frozen pin 5c505a41…)
#   WORKDIR  disposable directory                        (default /tmp/fresh06-envmatrix)
#
# What it measures, on an isolated export of SHA, with one disposable virtualenv:
#   for each install mode (none / editable-tree / editable-foreign / editable-foreign-strict /
#   wheel-foreign) and each working directory (inside / outside the checkout):
#     * what the pytest parent and every child process resolve `arion` to (import recorder),
#     * the result of the F10 node, the F10 attestation file, and the spawning suites.
#
# It never writes to the repository, never edits a test, and installs nothing outside WORKDIR.
# It is not a test module and not one of the proposed probes.
set -u
REPO="${1:-/home/user/Arion}"
SHA="${2:-5c505a413de867d485a53ad8d66da5bd097cb9c2}"
MAIN="${FRESH06_MAIN_SHA:-77dad38ed05e4992a471f86c205a626e96ab81a0}"
W="${3:-/tmp/fresh06-envmatrix}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CAND="$W/cand"; MAIN_COPY="$W/main_copy"; OUT="$W/outside"; VENV="$W/venv"; PY="$VENV/bin/python"
SP="$VENV/lib/python3.11/site-packages"

echo "repo=$REPO sha=$SHA main=$MAIN workdir=$W"
cd "$REPO" || { echo "FATAL: cannot cd $REPO"; exit 99; }
[ "$(git cat-file -t "$SHA" 2>/dev/null)" = commit ] || { echo "FATAL: $SHA not a commit"; exit 98; }
[ "$(git cat-file -t "$MAIN" 2>/dev/null)" = commit ] || { echo "FATAL: $MAIN not a commit"; exit 98; }
echo "candidate tree: $(git rev-parse "$SHA^{tree}")"

mkdir -p "$W/logs" "$OUT" "$W/plugins" "$W/site"
for d in cand main_copy cand_foreign venv; do rm -rf "$W/$d"; done
mkdir -p "$CAND" "$MAIN_COPY"
git archive "$SHA" | tar -x -C "$CAND" || exit 97
git archive "$MAIN" | tar -x -C "$MAIN_COPY" || exit 97
cp -a "$CAND" "$W/cand_foreign"
cp "$HERE/sitecustomize_children_only.py" "$W/site/sitecustomize.py"
printf 'import arion\nprint(arion.__file__)\n' > "$W/nopin_child.py"
cat > "$W/plugins/fresh06_early_import_plugin.py" <<'EOF'
# Fresh-06 mechanism control: a pytest plugin that imports the package at plugin-import time,
# i.e. before tests/conftest.py inserts the checkout. Models a third-party plugin (or a root
# conftest) that imports `arion` early. Evidence-only.
import arion  # noqa: F401
EOF

# ---- one disposable venv ----------------------------------------------------------------------
python3 -m venv "$VENV" || { echo "FATAL: venv"; exit 96; }
"$PY" -m pip install -q "pytest==9.2.0" || { echo "FATAL: pip pytest"; exit 95; }
cp "$HERE/import_recorder.py" "$SP/zz_fresh06_import_recorder.py"
printf 'import zz_fresh06_import_recorder\n' > "$SP/zz_fresh06_import_recorder.pth"
"$PY" -c "import pytest, pluggy, sys; print('venv python', sys.version.split()[0], 'pytest', pytest.__version__, 'pluggy', pluggy.__version__)"

# ---- file lists from the AST scan -------------------------------------------------------------
python3 "$HERE/scan_candidate.py" "$CAND" "$W/inventory.tsv" > "$W/scan.log" 2>&1 || { cat "$W/scan.log"; exit 94; }
python3 - "$W" <<'PY' || exit 93
import sys
from pathlib import Path
W = Path(sys.argv[1]); C = W / "cand"
rows = [l.split("\t") for l in (W / "inventory.tsv").read_text().splitlines()[1:]]
files = sorted(dict.fromkeys(r[0] for r in rows))
legacy = [f for f in files if (W / "main_copy" / f).exists()]
(W / "abs_all.txt").write_text("\n".join(str(C / f) for f in files) + "\n")
(W / "abs_legacy.txt").write_text("\n".join(str(C / f) for f in legacy) + "\n")
print(f"spawning tests={len({r[1] for r in rows})} files={len(files)} legacy={len(legacy)}")
PY
ALL="$(tr '\n' ' ' < "$W/abs_all.txt")"
LEGACY="$(tr '\n' ' ' < "$W/abs_legacy.txt")"
ISSUE18="$CAND/tests/test_issue18_audit_regressions.py"
F10NODE="$ISSUE18::test_issue18_fixed_invariant[F10-crash-append]"
ATTEST="$CAND/tests/test_f10_child_import_attestation.py"
CTRLNODE="$ATTEST::test_f10_standalone_script_that_cannot_import_fails_loudly"
SUBSET="$CAND/tests/test_scheduler_restart.py $CAND/tests/test_lock_fairness_subprocess.py $CAND/tests/test_reservation_observability.py"

# ---- install modes ----------------------------------------------------------------------------
mode() {  # mode label
  local m="$1"
  "$PY" -m pip uninstall -y -q arion >/dev/null 2>&1
  case "$m" in
    none) ;;
    editable-tree)   "$PY" -m pip install -q --no-deps -e "$CAND" || return 1 ;;
    editable-foreign) "$PY" -m pip install -q --no-deps -e "$MAIN_COPY" || return 1 ;;
    editable-foreign-strict) "$PY" -m pip install -q --no-deps --config-settings editable_mode=strict -e "$MAIN_COPY" || return 1 ;;
    wheel-foreign)   "$PY" -m pip install -q --no-deps "$MAIN_COPY" || return 1 ;;
    *) echo "unknown mode $m"; return 1 ;;
  esac
  {
    echo "### mode $m"
    echo "\$ pip show arion"; "$PY" -m pip show arion 2>&1 | sed -n '1,8p'
    echo "\$ ls site-packages | grep -i -E 'arion|editable|\.pth'"; ls "$SP" | grep -i -E 'arion|editable|\.pth' || echo "(none)"
    echo "\$ python -c 'import arion; print(arion.__file__)' (cwd=$OUT)"; ( cd "$OUT" && "$PY" -c "import arion; print(arion.__file__)" 2>&1 | tail -n 1 )
  } > "$W/logs/install-$m.txt" 2>&1
  return 0
}

# ---- one case ---------------------------------------------------------------------------------
: > "$W/matrix.tsv"
runcase() {  # id mode cwd probe(0/1) "EXTRA_ENV" -- pytest args...
  local id="$1" m="$2" cwd="$3" probe="$4" extra="$5"; shift 5
  local log="$W/logs/$id.log" imp="$W/logs/imports-$id.tsv" rc final
  rm -f "$imp"
  if [ "$probe" = 1 ]; then
    ( cd "$cwd" && FRESH06_IMPORT_LOG="$W/logs/imports-$id-probe.tsv" "$PY" "$HERE/probe_report.py" "$CAND" "$OUT" "$W/nopin_child.py" ) \
      > "$W/logs/$id-probe.txt" 2>&1
  fi
  local start; start=$(date +%s.%N)
  ( cd "$cwd" && env $extra FRESH06_IMPORT_LOG="$imp" "$PY" -m pytest -p no:cacheprovider -rs "$@" ) > "$log" 2>&1; rc=$?
  local end; end=$(date +%s.%N)
  final=$(grep -E "passed|failed|error|xfail|no tests ran" "$log" | tail -n 1)
  [ -n "$final" ] || final="(no pytest result line)"
  python3 - "$id" "$m" "$cwd" "$rc" "$(python3 -c "print(round($end-$start,2))")" "$final" "$imp" "$W" <<'PY' | tee -a "$W/matrix.tsv"
import collections, sys
from pathlib import Path
id_, mode, cwd, rc, secs, final, imp, W = sys.argv[1:9]
C, M, V = str(Path(W) / "cand"), str(Path(W) / "main_copy"), str(Path(W) / "venv")
def cls(o):
    if o.startswith(C + "/"): return "tree"
    if o.startswith(M + "/"): return "foreign-main"
    if o.startswith(V + "/"): return "venv-site-packages"
    if o == "<NOT FOUND>": return "not-found"
    return "other:" + o[:40]
par = collections.Counter(); chi = collections.Counter()
p = Path(imp)
if p.exists():
    for line in p.read_text(errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) != 4: continue
        # the parent is the process whose argv0 is pytest's __main__ (python -m pytest);
        # "pytest in sys.modules" is not a reliable parent marker because some children
        # import a test module (and therefore pytest) before they import arion.
        is_parent = "pytest/__main__.py" in parts[1] or parts[1].endswith("/pytest")
        (par if is_parent else chi)[cls(parts[3])] += 1
fmt = lambda c: ",".join(f"{k}={v}" for k, v in sorted(c.items())) or "-"
print("\t".join([id_, mode, cwd.replace(W, "$W"), rc, secs, final, fmt(par), fmt(chi)]))
PY
}

echo "=== cases ==="
mode none                         && runcase M0_none_tree            none                      "$CAND" 1 "" -- "$F10NODE" "$ATTEST"
mode editable-tree                && runcase M1_editable_tree        editable-tree             "$CAND" 1 "" -- "$F10NODE" "$ATTEST" $ALL "$ISSUE18"
mode editable-foreign             && runcase M2_editable_foreign     editable-foreign          "$CAND" 1 "" -- "$F10NODE" "$ATTEST" $ALL "$ISSUE18"
mode editable-foreign-strict      && runcase M3_editable_foreign_strict editable-foreign-strict "$CAND" 1 "" -- "$F10NODE" "$ATTEST"
mode wheel-foreign                && runcase M4_wheel_foreign_tree   wheel-foreign             "$CAND" 1 "" -- "$F10NODE" "$ATTEST"
mode wheel-foreign                && runcase M5_wheel_foreign_outside wheel-foreign            "$OUT"  1 "" -- "$F10NODE" $LEGACY
mode wheel-foreign                && runcase M5b_wheel_foreign_outside_earlyimport wheel-foreign "$OUT" 0 "PYTHONPATH=$W/plugins" -- -p fresh06_early_import_plugin "$F10NODE" $LEGACY
# recorder validation: children-only finder must show children -> foreign copy, parent -> tree
"$PY" -m pip uninstall -y -q arion >/dev/null 2>&1
( cd "$CAND" && FRESH06_IMPORT_LOG="$W/logs/imports-M6.tsv" PYTHONPATH="$W/site" FRESH06_FOREIGN_ARION="$W/cand_foreign" \
    "$PY" -m pytest -p no:cacheprovider -rs $SUBSET ) > "$W/logs/M6_recorder_validation.log" 2>&1
echo "M6 recorder validation: $(grep -E 'passed|failed' "$W/logs/M6_recorder_validation.log" | tail -n 1)"
python3 - "$W/logs/imports-M6.tsv" "$W" <<'PY'
import collections, sys
from pathlib import Path
W = Path(sys.argv[2]); C, F = str(W / "cand"), str(W / "cand_foreign")
par = collections.Counter(); chi = collections.Counter()
for line in Path(sys.argv[1]).read_text(errors="replace").splitlines():
    p = line.split("\t")
    if len(p) != 4: continue
    o = "tree" if p[3].startswith(C + "/") else ("foreign-copy" if p[3].startswith(F + "/") else "other:" + p[3][:40])
    is_parent = "pytest/__main__.py" in p[1] or p[1].endswith("/pytest")
    (par if is_parent else chi)[o] += 1
print("M6 parent:", dict(par), "children:", dict(chi))
PY

echo
echo "=== matrix (id, mode, cwd, exit, seconds, final line, parent imports, child imports) ==="
column -t -s $'\t' "$W/matrix.tsv" 2>/dev/null || cat "$W/matrix.tsv"
echo
echo "logs: $W/logs/   matrix: $W/matrix.tsv"
