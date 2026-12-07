#!/bin/bash
# Agent 2 (Issue #79) - like-for-like control: the SAME children-only finder, SAME .pth delivery and
# SAME foreign tree as full-r6-finder.log, run on the frozen baseline 5c505a4. Local, not CI.
set -u
OUT=/tmp/f79
W=/tmp/wt-pin
{
  echo "# Agent 2 evidence (Issue #79) - forced foreign children on the FROZEN BASELINE (control for full-r6-finder.log)"
  echo "# finder: Fresh-06 experiment-scripts/sitecustomize_children_only.py @ b599802e4cf564964b0bb7c6adc8efd226307be8, delivered by .pth import line in $OUT/venv-finder"
  echo "# foreign tree: $OUT/main-export (git archive of main 77dad38ed05e4992a471f86c205a626e96ab81a0)"
  echo "# tree under test: $W at $(git -C "$W" rev-parse HEAD)"
  echo "# started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ) nproc=$(nproc)"
  echo "## child attestation (cwd=/tmp, not pytest):"
  (cd /tmp && FRESH06_FOREIGN_ARION="$OUT/main-export" "$OUT/venv-finder/bin/python" -c "import arion; print('arion', arion.__file__)" 2>&1 | tail -1)
  echo "## parent attestation (cwd=$W, pytest imported first):"
  (cd "$W" && FRESH06_FOREIGN_ARION="$OUT/main-export" "$OUT/venv-finder/bin/python" -c "import pytest, arion; print('pytest', pytest.__version__); print('arion', arion.__file__)" 2>&1 | tail -2)
  echo "## command: cd $W && FRESH06_FOREIGN_ARION=$OUT/main-export $OUT/venv-finder/bin/python -m pytest -p no:cacheprovider --junitxml=$OUT/junit-pin-finder.xml"
} > "$OUT/full-pin-finder.log" 2>&1
(cd "$W" && FRESH06_FOREIGN_ARION="$OUT/main-export" NO_COLOR=1 PY_COLORS=0 "$OUT/venv-finder/bin/python" -m pytest -p no:cacheprovider --junitxml="$OUT/junit-pin-finder.xml" >> "$OUT/full-pin-finder.log" 2>&1)
rc=$?
{
  echo "# pytest_exit_code=$rc"
  echo "# finished_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "# tree_status_entries_after=$(git -C "$W" status --short | wc -l)"
} >> "$OUT/full-pin-finder.log"
echo "== pin finder run exit=$rc :: $(tail -4 "$OUT/full-pin-finder.log" | tr '\n' ' ')"
echo "ALL DONE"
