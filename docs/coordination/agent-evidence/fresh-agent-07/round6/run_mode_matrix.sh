#!/usr/bin/env bash
# Fresh-07 / Issue #79 — F10 + subprocess controls across four declared runner modes.
# Owner: Fresh-07. Test-only: nothing in the repository's tests/** is edited by this script;
# PHASE=patched assumes the caller already applied the proposal patch to the SCRATCH export.
#
#   PHASE=unpatched ./run_mode_matrix.sh     # frozen 5c505a4, untouched test file
#   PHASE=patched   ./run_mode_matrix.sh     # same tree, proposal patch applied in /tmp/cand
#
# Modes: clean (nothing installed), foreign-pythonpath (adversarial shadowing),
#        editable (pip install -e), wheel (pip install <wheel> into a separate venv = CI shape).
set -u
TREE=/tmp/cand
V1=/tmp/cand-venv
V2=/tmp/wheel-venv
EV=/home/user/Arion/docs/coordination/agent-evidence/fresh-agent-07/round6
OUT=/tmp/onb
PHASE=${PHASE:-unpatched}
SHA=5c505a413de867d485a53ad8d66da5bd097cb9c2
RS=7b0d0f1537f6ad21d828269e169815cfdd5bba30
TARGETS="tests/test_f10_child_import_attestation.py tests/test_cli_scheduler_watch.py tests/test_lock_fairness_subprocess.py tests/test_capabilities.py::test_escape_via_symlink_blocked tests/test_issue18_audit_regressions.py"
mkdir -p "$OUT"

run_mode() {
  local mode=$1 py=$2 pp=$3
  local xml="$OUT/r6-$PHASE-$mode.xml" log="$OUT/r6-$PHASE-$mode.log" decl="$OUT/r6-$PHASE-$mode.decl.json"
  {
    echo "== Fresh-07 mode matrix / phase=$PHASE / mode=$mode =="
    echo "date=$(date -u +%FT%TZ) source_sha=$SHA tree=$TREE"
    echo "python=$py  pytest=$($py -m pytest --version 2>&1 | head -1)"
    echo "pip_arion=$($py -m pip list 2>/dev/null | grep -i '^arion' || echo none)"
    echo "pythonpath=$pp   targets=$TARGETS"
    echo "cmd=env [-u PYTHONPATH|PYTHONPATH=$pp] $py -m pytest -o addopts=\"\" -q -p no:cacheprovider -rA --junitxml=$xml \$TARGETS"
    echo "--- preflight ---"
  } > "$log"
  if [ "$mode" = "foreign-pythonpath" ]; then
    python3 "$EV/runner_preflight.py" --mode "$mode" --tree "$TREE" --python "$py" --pythonpath "$pp" --json "$decl" >> "$log" 2>&1
  else
    python3 "$EV/runner_preflight.py" --mode "$mode" --tree "$TREE" --python "$py" --json "$decl" >> "$log" 2>&1
  fi
  local pre=$?
  echo "preflight_exit=$pre" >> "$log"
  if [ $pre -ne 0 ]; then
    echo "REFUSED $PHASE/$mode — no test run performed" >> "$log"
    echo "preflight=REFUSED"
    return 2
  fi
  echo "--- pytest ---" >> "$log"
  if [ "$mode" = "foreign-pythonpath" ]; then
    ( cd "$TREE" && PYTHONPATH="$pp" timeout 900 "$py" -m pytest -o addopts="" -q -p no:cacheprovider -rA --junitxml="$xml" $TARGETS >> "$log" 2>&1 )
  else
    ( cd "$TREE" && env -u PYTHONPATH timeout 900 "$py" -m pytest -o addopts="" -q -p no:cacheprovider -rA --junitxml="$xml" $TARGETS >> "$log" 2>&1 )
  fi
  local rc=$?
  echo "EXIT=$rc" >> "$log"
  local install=none
  [ "$mode" = "editable" ] && install=editable
  [ "$mode" = "wheel" ] && install=wheel
  local parent=$(python3 -c "import json;print(json.load(open('$decl'))['parent_arion_file'])")
  local pypath="unset"
  [ "$mode" = "foreign-pythonpath" ] && pypath="$pp"
  python3 "$EV/../round5/log_to_manifest.py" --log "$log" --junit "$xml" \
    --out "$OUT/r6-$PHASE-$mode.manifest.json" --label "$PHASE-$mode" \
    --source-sha "$SHA" --report-sha "$RS" --install "$install" --pythonpath "$pypath" \
    --cwd "$TREE" --sys-path0 "$TREE" --mode focused --exit-code "$rc" \
    --python-version "$($py -c 'import platform;print(platform.python_version())')" \
    --pytest-version "$($py -m pytest --version 2>&1 | sed 's/^pytest //;s/ .*//')" \
    --arion-file "$parent" --child-attestation yes --evidence-class local \
    --invocation "env -u PYTHONPATH $py -m pytest -o addopts=\"\" -q -p no:cacheprovider -rA --junitxml=run.xml $TARGETS" > /dev/null
  echo "measured $PHASE/$mode rc=$rc"
  return 0
}

# --- mode setup, in the only order that keeps each mode's premises true -----------
"$V1/bin/pip" uninstall -y -q arion >/dev/null 2>&1
"$V2/bin/pip" uninstall -y -q arion >/dev/null 2>&1

want() { case ",${MODES:-clean,foreign-pythonpath,editable,wheel}," in *",$1,"*) return 0;; *) return 1;; esac; }

want clean && run_mode clean "$V1/bin/python" ""
want foreign-pythonpath && run_mode foreign-pythonpath "$V1/bin/python" /tmp/evil

# editable: the install must precede the run, and be removed before the wheel phase
"$V1/bin/pip" install -q --no-deps -e "$TREE" >/dev/null 2>&1 || echo "EDITABLE INSTALL FAILED"
want editable && run_mode editable "$V1/bin/python" ""
"$V1/bin/pip" uninstall -y -q arion >/dev/null 2>&1
"$V1/bin/pip" uninstall -y -q arion >/dev/null 2>&1

# wheel: a real site-packages copy in a separate venv = the shape a CI job produces
rm -rf /tmp/wheels && mkdir -p /tmp/wheels
"$V1/bin/pip" wheel -q --no-deps -w /tmp/wheels "$TREE" >/dev/null 2>&1 || echo "WHEEL BUILD FAILED"
"$V2/bin/pip" install -q --no-deps /tmp/wheels/arion-*.whl >/dev/null 2>&1 || echo "WHEEL INSTALL FAILED"
want wheel && run_mode wheel "$V2/bin/python" ""
"$V2/bin/pip" uninstall -y -q arion >/dev/null 2>&1

echo "matrix complete: phase=$PHASE"
