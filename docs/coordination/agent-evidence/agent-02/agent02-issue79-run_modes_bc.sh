#!/bin/bash
# Agent 2 (Issue #79) - full suite on the working SHA 81c013c in two more declared modes.
#   mode B "installed":  venv with `pip install --no-deps -e <export of 81c013c>`; run from the export
#   mode C "foreign children": venv with `pip install --no-deps -e <export of main 77dad38>`;
#                        run from the 81c013c worktree, so the parent imports the working tree
#                        (tests/conftest.py inserts it at sys.path[0]) and every child that neither
#                        sets PYTHONPATH nor runs with cwd=<tree> imports main's arion.
# Local, not CI. Nothing in the repository is modified.
set -u
OUT=/tmp/f79
W=/tmp/wt-r6
SHA=81c013cc6d18ae88edec17097fba107dc55cf2d2
MAIN=77dad38ed05e4992a471f86c205a626e96ab81a0
PY=/home/user/Arion/.venv/bin/python

run_suite() {  # <cwd> <python> <tag>
  local cwd=$1 py=$2 tag=$3
  {
    echo "# Agent 2 evidence (Issue #79) - full suite, local, not CI"
    echo "# mode_tag=$tag cwd=$cwd python=$py"
    echo "# started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ) nproc=$(nproc) uname=$(uname -srm)"
    echo "# env: PYTHONPATH=${PYTHONPATH:-<unset>}"
    echo "## parent import attestation (cwd=$cwd)"
    (cd "$cwd" && "$py" -c "import sys, arion, pytest; print('python', sys.version.split()[0]); print('pytest', pytest.__version__); print('arion', arion.__file__)")
    echo "## child import attestation (cwd=/tmp, environment as inherited)"
    (cd /tmp && "$py" -c "import arion; print('arion', arion.__file__)" 2>&1 | tail -1)
    echo "## command: cd $cwd && $py -m pytest -p no:cacheprovider --junitxml=$OUT/junit-$tag.xml"
  } > "$OUT/full-$tag.log" 2>&1
  (cd "$cwd" && NO_COLOR=1 PY_COLORS=0 "$py" -m pytest -p no:cacheprovider --junitxml="$OUT/junit-$tag.xml" >> "$OUT/full-$tag.log" 2>&1)
  local rc=$?
  {
    echo "# pytest_exit_code=$rc"
    echo "# finished_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  } >> "$OUT/full-$tag.log"
  echo "== $tag exit=$rc :: $(tail -3 "$OUT/full-$tag.log" | tr '\n' ' ')"
}

# ---------- mode B ----------
rm -rf "$OUT/r6-export" "$OUT/venv-edit"
mkdir -p "$OUT/r6-export"
git -C /home/user/Arion archive "$SHA" | tar -x -C "$OUT/r6-export"
{
  echo "# export of $SHA (git archive | tar -x); tree=$(git -C /home/user/Arion rev-parse ${SHA}^{tree})"
  echo "# file count: $(find "$OUT/r6-export" -type f | wc -l)"
} > "$OUT/modeB-setup.log"
python3 -m venv "$OUT/venv-edit" >> "$OUT/modeB-setup.log" 2>&1
"$OUT/venv-edit/bin/python" -m pip install -q --disable-pip-version-check 'pytest==9.2.0' 'coverage==7.18.0' >> "$OUT/modeB-setup.log" 2>&1
"$OUT/venv-edit/bin/python" -m pip install -q --disable-pip-version-check --no-deps -e "$OUT/r6-export" >> "$OUT/modeB-setup.log" 2>&1
echo "pip_exit=$?" >> "$OUT/modeB-setup.log"
run_suite "$OUT/r6-export" "$OUT/venv-edit/bin/python" r6-modeB

# ---------- mode C ----------
rm -rf "$OUT/main-export" "$OUT/venv-foreign"
mkdir -p "$OUT/main-export"
git -C /home/user/Arion archive "$MAIN" | tar -x -C "$OUT/main-export"
{
  echo "# export of main $MAIN (git archive | tar -x); tree=$(git -C /home/user/Arion rev-parse ${MAIN}^{tree})"
  echo "# file count: $(find "$OUT/main-export" -type f | wc -l)"
} > "$OUT/modeC-setup.log"
python3 -m venv "$OUT/venv-foreign" >> "$OUT/modeC-setup.log" 2>&1
"$OUT/venv-foreign/bin/python" -m pip install -q --disable-pip-version-check 'pytest==9.2.0' 'coverage==7.18.0' >> "$OUT/modeC-setup.log" 2>&1
"$OUT/venv-foreign/bin/python" -m pip install -q --disable-pip-version-check --no-deps -e "$OUT/main-export" >> "$OUT/modeC-setup.log" 2>&1
echo "pip_exit=$?" >> "$OUT/modeC-setup.log"
run_suite "$W" "$OUT/venv-foreign/bin/python" r6-modeC
echo "ALL DONE"
