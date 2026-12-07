#!/bin/bash
# Agent 2 (Issue #79) - one full-suite run on one exact tree in one declared mode.
# usage: run_full.sh <tree> <tag> <python>
set -u
TREE=$1; TAG=$2; PY=$3
OUT=/tmp/f79
mkdir -p "$OUT"
{
  echo "# Agent 2 evidence (Issue #79) - full suite, local, not CI"
  echo "# tree=$TREE"
  echo "# tree_sha=$(git -C "$TREE" rev-parse HEAD)"
  echo "# tree_status_entries=$(git -C "$TREE" status --short | wc -l)"
  echo "# python=$PY"
  echo "# started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "# uname=$(uname -srm)"
  echo "# nproc=$(nproc)"
  echo "# env: PYTHONPATH=${PYTHONPATH:-<unset>} VIRTUAL_ENV=${VIRTUAL_ENV:-<unset>}"
  echo "## parent import attestation (cwd=$TREE)"
  (cd "$TREE" && "$PY" -c "import sys, arion, pytest; print('python', sys.version.split()[0]); print('pytest', pytest.__version__); print('arion', arion.__file__)")
  echo "## child import attestation (cwd=/tmp, environment as inherited)"
  (cd /tmp && "$PY" -c "import arion; print('arion', arion.__file__)" 2>&1 | tail -1)
  echo "## command: cd $TREE && $PY -m pytest -p no:cacheprovider --junitxml=$OUT/junit-$TAG.xml"
} > "$OUT/full-$TAG.log" 2>&1
cd "$TREE" || exit 2
export NO_COLOR=1 PY_COLORS=0
"$PY" -m pytest -p no:cacheprovider --junitxml="$OUT/junit-$TAG.xml" >> "$OUT/full-$TAG.log" 2>&1
rc=$?
{
  echo "# pytest_exit_code=$rc"
  echo "# finished_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "# tree_status_entries_after=$(git -C "$TREE" status --short | wc -l)"
} >> "$OUT/full-$TAG.log"
tail -6 "$OUT/full-$TAG.log"
exit $rc
