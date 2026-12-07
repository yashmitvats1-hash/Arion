#!/usr/bin/env bash
# Fresh-06 Round 6 / E5 — are Agent 29's eight detectors behaviour-proving? Negative
# controls against the detectors themselves, on pin + patches (Rd) and on the pin (Pd).
#
# usage: round6_detector_blindness.sh [WORKDIR]
#   WORKDIR  directory built by round6_setup.sh   (default /tmp/fresh06-round6)
#
# N1  the watch gate cannot even be collected (syntax error): does CH-02 still pass?
# N2  healthy Rd: the CH-02 mutant really executes and the gate rejects it for the
#     right reason (inner output captured); unmutated sandbox is GREEN (positive control)
# N4  the symlink gate skips unconditionally: do CH-01 and the skip audit notice?
# N5  a broken probe behind an imperative xfail: does the RC-6 detector notice?
# N6  an ambient foreign install (venv_f): are the verdicts unchanged?
# N7  the watch gate prints "1 failed" and then passes: does _gate_outcome misread it?
#
# The detector module is never edited. Each case is a disposable copy of Rd/Pd.
set -u
W="${1:-/tmp/fresh06-round6}"
PY="$W/venv/bin/python"
L="$W/logs"
S="$W/scratch/e5"
DET=tests/harness/test_pin_harness_integrity.py
rm -rf "$S"; mkdir -p "$S" "$L"
printf 'case\tverdict\texit\tseconds\tfinal_line\tfirst_message\n' > "$L/e5-summary.tsv"

run_det() { # label dir py
  local label="$1" dir="$2" py="$3"
  local log="$L/e5-$label.log"
  local start end secs rc verdict final msg
  start=$(date +%s.%N)
  ( cd "$dir" && env -u PYTHONPATH timeout -s ABRT 300 "$py" -m pytest -p no:cacheprovider -rA --tb=line "$DET" ) > "$log" 2>&1
  rc=$?
  end=$(date +%s.%N); secs=$(python3 -c "print(f'{$end-$start:.2f}')")
  case "$rc" in 0) verdict=GREEN ;; 1) verdict=RED ;; 124) verdict=HANG ;; *) verdict="EXIT$rc" ;; esac
  final=$(grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed)|=+ .*(passed|failed|error).* =+$" "$log" | tail -n 1 | sed -E 's/=+//g; s/^ +//; s/ +$//' | cut -c1-80)
  [ -n "$final" ] || final="(no pytest result line)"
  msg=$(grep -E "^E   " "$log" | head -n 1 | sed -E 's/^E   //' | tr '\t' ' ' | cut -c1-150)
  [ -n "$msg" ] || msg="-"
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$label" "$verdict" "$rc" "$secs" "$final" "$msg" | tee -a "$L/e5-summary.tsv"
}

# inner-gate reproduction: sandbox + optional CLI mutant, prints the inner pytest output
cat > "$S/inner.py" <<'PY'
import importlib.util, os, subprocess, sys, tempfile
from pathlib import Path
tree, mode = Path(sys.argv[1]), sys.argv[2]
py = sys.argv[3] if len(sys.argv) > 3 else sys.executable
spec = importlib.util.spec_from_file_location("a29det", tree / "tests" / "harness" / "test_pin_harness_integrity.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
root = m._sandbox(Path(tempfile.mkdtemp()))
nodeid = "tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only"
if mode == "mutant":
    t = root / "arion" / "interfaces" / "cli.py"
    body = t.read_text(encoding="utf-8")
    old = "def main(argv: list[str] | None = None) -> int:"
    assert old in body
    t.write_text(body.replace(old, old + "\n    raise RuntimeError('CH-02 mutant: CLI cannot start')", 1), encoding="utf-8")
env = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1")
proc = subprocess.run([py, "-m", "pytest", nodeid, "-p", "no:cacheprovider", "--tb=short", "-ra"],
                      cwd=str(root), env=env, capture_output=True, text=True, timeout=180)
out = proc.stdout + proc.stderr
print(f"inner exit={proc.returncode} sandbox={root}")
print("--- inner tail")
print("\n".join(out.splitlines()[-25:]))
PY

echo "=== N2: healthy Rd, the CH-02 mutant and the unmutated sandbox ==="
"$PY" "$S/inner.py" "$W/Rd" mutant > "$L/e5-N2-inner-mutant.log" 2>&1; echo "N2 mutant inner exit=$?"
"$PY" "$S/inner.py" "$W/Rd" none   > "$L/e5-N2-inner-healthy.log" 2>&1; echo "N2 healthy inner exit=$?"
grep -E "inner exit=|^E   |passed|failed|error" "$L/e5-N2-inner-mutant.log" | cut -c1-200
grep -E "inner exit=|passed|failed|error" "$L/e5-N2-inner-healthy.log" | cut -c1-200

echo
echo "=== N1: the watch gate cannot be collected ==="
d="$S/N1"; cp -a "$W/Rd" "$d"
python3 - "$d/tests/test_cli_scheduler_watch.py" <<'PY' || echo "PATCH FAILED N1"
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
old = "T0 = \"2026-01-01T00:00:00+00:00\"\n"
assert s.count(old) == 1, s.count(old)
s = s.replace(old, old + "this is not python  # fresh-06 N1: the gate file cannot be collected\n")
open(p, "w", encoding="utf-8").write(s)
PY
run_det N1-Rd-watch-gate-uncollectable "$d" "$PY"
"$PY" "$S/inner.py" "$d" mutant > "$L/e5-N1-inner-mutant.log" 2>&1
grep -E "inner exit=|^E   |error|passed|failed" "$L/e5-N1-inner-mutant.log" | cut -c1-200

echo
echo "=== N4: the symlink gate skips unconditionally ==="
d="$S/N4"; cp -a "$W/Rd" "$d"
python3 - "$d/tests/test_capabilities.py" <<'PY' || echo "PATCH FAILED N4"
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
old = "def test_escape_via_symlink_blocked(sandbox, tmp_path):\n"
assert s.count(old) == 1, s.count(old)
s = s.replace(old, old + '    pytest.skip("fresh-06 N4: unconditional skip")\n')
open(p, "w", encoding="utf-8").write(s)
PY
run_det N4-Rd-symlink-gate-always-skips "$d" "$PY"
( cd "$d" && env -u PYTHONPATH "$PY" -m pytest -p no:cacheprovider -rA --tb=line tests/test_capabilities.py::test_escape_via_symlink_blocked ) > "$L/e5-N4-gate.log" 2>&1
echo "N4 gate itself: $(grep -E '^[0-9]+ (passed|failed|skipped)' "$L/e5-N4-gate.log" | tail -n 1)  $(grep -E '^SKIPPED' "$L/e5-N4-gate.log" | head -n 1 | cut -c1-120)"

echo
echo "=== N5: a broken probe behind an imperative xfail ==="
d="$S/N5"; cp -a "$W/Rd" "$d"
python3 - "$d" <<'PY' || echo "PATCH FAILED N5"
import sys
from pathlib import Path
root = Path(sys.argv[1])
t = root / "tests" / "test_issue18_audit_regressions.py"
s = t.read_text(encoding="utf-8")
anchor = "UNFIXED_GATES = [\n]\n"
assert s.count(anchor) == 1
row = '    pytest.param(repro.crash_append_duplicate, "F10", "hard-crash resume must not duplicate a non-retry-safe append", id="F10-crash-append"),\n'
s = s.replace(anchor, "UNFIXED_GATES = [\n" + row + "]\n")
old = "def test_issue18_desired_invariant(probe, finding, invariant, tmp_path):\n"
assert s.count(old) == 1
s = s.replace(old, old + '    pytest.xfail("fresh-06 N5: unconditional xfail in front of the probe")\n')
t.write_text(s, encoding="utf-8")
r = root / "scripts" / "audit_issue18_repro.py"
rs = r.read_text(encoding="utf-8")
oldc = "def _crash_child(root):\n    import arion  # attest the tree this child actually imported\n"
assert rs.count(oldc) == 1
rs = rs.replace(oldc, 'def _crash_child(root):\n    raise ImportError("fresh-06: simulated setup failure in the F10 crash child")\n' + oldc.split("\n", 1)[1])
r.write_text(rs, encoding="utf-8")
PY
run_det N5-Rd-broken-probe-behind-imperative-xfail "$d" "$PY"
( cd "$d" && env -u PYTHONPATH "$PY" -m pytest -p no:cacheprovider -rA --tb=line 'tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F10-crash-append]' ) > "$L/e5-N5-gate.log" 2>&1
echo "N5 gate itself: $(grep -E '^[0-9]+ (passed|failed|skipped|xfailed)' "$L/e5-N5-gate.log" | tail -n 1)  $(grep -E '^(XFAIL|SKIPPED|FAILED)' "$L/e5-N5-gate.log" | head -n 1 | cut -c1-140)"

echo
echo "=== N6: an ambient foreign install (venv_f) ==="
run_det N6-Rd-under-foreign-install "$W/Rd" "$W/venv_f/bin/python"
run_det N6-Pd-under-foreign-install "$W/Pd" "$W/venv_f/bin/python"
"$W/venv_f/bin/python" "$S/inner.py" "$W/Rd" mutant "$W/venv_f/bin/python" > "$L/e5-N6-inner-mutant.log" 2>&1
grep -E "inner exit=|^E   |passed|failed|error" "$L/e5-N6-inner-mutant.log" | cut -c1-200

echo
echo "=== N7: the watch gate prints '1 failed' and then passes ==="
d="$S/N7"; cp -a "$W/Rd" "$d"
python3 - "$d/tests/test_cli_scheduler_watch.py" <<'PY' || echo "PATCH FAILED N7"
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
old = "def test_watch_follow_is_read_only(tmp_path):\n"
assert s.count(old) == 1, s.count(old)
s = s.replace(old, old + '    print("1 failed")  # fresh-06 N7: a log line that looks like a pytest count\n')
open(p, "w", encoding="utf-8").write(s)
PY
run_det N7-Rd-gate-prints-a-count-like-line "$d" "$PY"
"$PY" "$S/inner.py" "$d" mutant > "$L/e5-N7-inner-mutant.log" 2>&1
grep -E "inner exit=|^E   |passed|failed|error" "$L/e5-N7-inner-mutant.log" | cut -c1-200

echo
echo "=== all rows ==="
cat "$L/e5-summary.tsv"
echo "E5_DONE"
