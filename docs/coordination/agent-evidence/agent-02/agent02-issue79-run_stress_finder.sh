#!/bin/bash
# Agent 2 (Issue #79) - (1) flake stress on the working SHA, (2) forced-foreign-children full suite.
# Local, not CI. Nothing in the repository is modified.
set -u
OUT=/tmp/f79
W=/tmp/wt-r6
PY=/home/user/Arion/.venv/bin/python
TOOL=/home/user/Arion/docs/coordination/agent-evidence/agent-02/agent02_issue78_lockwait_stress.py

# ---------- (1) lock-wait stress, two batches of 700 isolated runs ----------
for i in 1 2; do
  (cd "$W" && PYTHONPATH="$W" NO_COLOR=1 "$PY" "$TOOL" 700 > "$OUT/lockwait-stress-r6-700-$i.json" 2> "$OUT/lockwait-stress-r6-700-$i.err")
  echo "== stress batch $i exit=$? :: $(python3 -c "import json,sys; d=json.load(open('$OUT/lockwait-stress-r6-700-$i.json')); print({k:d[k] for k in ('runs','cpu_hogs','elapsed_s','runs_with_no_durable_lock_wait','runs_with_swallowed_persist_error','runs_with_bad_resume','runs_with_other_deviation')})" 2>&1 | tail -1)"
done

# ---------- (2) forced foreign children (Fresh-06 children-only finder via a .pth import line) ----------
rm -rf "$OUT/venv-finder"
python3 -m venv "$OUT/venv-finder" > "$OUT/finder-setup.log" 2>&1
"$OUT/venv-finder/bin/python" -m pip install -q --disable-pip-version-check 'pytest==9.2.0' 'coverage==7.18.0' >> "$OUT/finder-setup.log" 2>&1
SP=$("$OUT/venv-finder/bin/python" -c "import sysconfig; print(sysconfig.get_paths()['purelib'])")
git -C /home/user/Arion show origin/arena/c68b5f0a-arion:docs/coordination/agent-evidence/fresh-agent-06/experiment-scripts/sitecustomize_children_only.py > "$SP/fresh06_children_only.py"
echo "import fresh06_children_only" > "$SP/zz_fresh06_children_only.pth"
{
  echo "# Agent 2 evidence (Issue #79) - forced foreign children, local, not CI"
  echo "# finder: Fresh-06 experiment-scripts/sitecustomize_children_only.py @ $(git -C /home/user/Arion rev-parse origin/arena/c68b5f0a-arion) (copied unmodified to $SP/fresh06_children_only.py)"
  echo "# delivery: $SP/zz_fresh06_children_only.pth with one line 'import fresh06_children_only' (a sitecustomize.py copy is shadowed by this image's stdlib sitecustomize)"
  echo "# foreign tree: $OUT/main-export (git archive of main 77dad38ed05e4992a471f86c205a626e96ab81a0)"
  echo "# started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ) nproc=$(nproc)"
  echo "## child attestation (cwd=/tmp, not pytest):"
  (cd /tmp && FRESH06_FOREIGN_ARION="$OUT/main-export" "$OUT/venv-finder/bin/python" -c "import arion; print('arion', arion.__file__)" 2>&1 | tail -1)
  echo "## parent attestation (cwd=$W, pytest imported first):"
  (cd "$W" && FRESH06_FOREIGN_ARION="$OUT/main-export" "$OUT/venv-finder/bin/python" -c "import pytest, arion; print('pytest', pytest.__version__); print('arion', arion.__file__)" 2>&1 | tail -2)
  echo "## command: cd $W && FRESH06_FOREIGN_ARION=$OUT/main-export $OUT/venv-finder/bin/python -m pytest -p no:cacheprovider --junitxml=$OUT/junit-r6-finder.xml"
} > "$OUT/full-r6-finder.log" 2>&1
(cd "$W" && FRESH06_FOREIGN_ARION="$OUT/main-export" NO_COLOR=1 PY_COLORS=0 "$OUT/venv-finder/bin/python" -m pytest -p no:cacheprovider --junitxml="$OUT/junit-r6-finder.xml" >> "$OUT/full-r6-finder.log" 2>&1)
rc=$?
{
  echo "# pytest_exit_code=$rc"
  echo "# finished_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "# tree_status_entries_after=$(git -C "$W" status --short | wc -l)"
} >> "$OUT/full-r6-finder.log"
echo "== finder run exit=$rc :: $(tail -4 "$OUT/full-r6-finder.log" | tr '\n' ' ')"
echo "ALL DONE"
