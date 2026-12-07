#!/usr/bin/env bash
# Fresh-06 Round 6 / E4 — symlink false-skip, xfail absorption and the F10
# "cannot import" control, on the pin (P) and on pin + Agent 29's patches (R).
#
# usage: round6_symlink_xfail_f10.sh [WORKDIR]
#   WORKDIR  directory built by round6_setup.sh   (default /tmp/fresh06-round6)
#
# Part A  symlink gate: healthy / capability mutant / decorative-link mutant, plus a
#         prototype gate that asserts its own precondition (evidence only).
# Part B  the UNFIXED_GATES lane with a newly registered gate: broken probe, probe that
#         no longer reproduces, probe that reports a skip.
# Part C  the F10 "cannot import" control in M-CLEAN and in M-CI (editable install of
#         the tree under test), plus an environment-invariant replacement (prototype)
#         and its negative control.
#
# Declared runner mode M-CLEAN unless a row says M-CI. Every mutant is a disposable
# copy; nothing is written to the repository.
set -u
W="${1:-/tmp/fresh06-round6}"
PY="$W/venv/bin/python"
L="$W/logs"
S="$W/scratch/e4"
rm -rf "$S"; mkdir -p "$S" "$L"

mutant_capability() { # tree -> prints dir
  local dir="$S/$1-capmutant"; cp -a "$W/$1" "$dir"
  cat >> "$dir/arion/capabilities/filesystem.py" <<'PY'


def _fresh06_mutant_read(self, params):  # fresh-06: a capability that follows symlinks
    rel = params.get("path")
    data = (self.sandbox_root / rel).read_text(encoding="utf-8")
    return {"path": rel, "content": data, "size": len(data)}


FilesystemReadCapability._read = _fresh06_mutant_read
PY
  echo "$dir"
}

prototype_symlink() { # dir
  cat > "$1/tests/test_fresh06_symlink_gate.py" <<'PY'
"""Fresh-06 proposal (evidence only; not a shared-test edit).

Issue #79 §3: fresh symlink name, assert is_symlink(), keep a real escape-rejection
assertion. This prototype additionally asserts that the link really points at an
existing file outside the sandbox, so the gate cannot pass for the wrong reason.
"""
import uuid

import pytest

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityError


def test_escape_via_symlink_blocked_fresh06(sandbox, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    link = sandbox / f"escape-fresh-{uuid.uuid4().hex[:8]}.txt"
    link.symlink_to(outside)                      # a name the fixture cannot have used
    assert link.is_symlink(), "the fresh link was not created as a symlink"
    assert link.resolve() == outside.resolve(), "the fresh link does not point outside the sandbox"
    assert outside.exists() and outside.read_text(encoding="utf-8") == "secret"
    cap = FilesystemReadCapability(sandbox)
    with pytest.raises(CapabilityError):
        cap.execute("read", {"path": link.name})   # the escape through the fresh link
    fixture_link = sandbox / "escape.txt"
    if fixture_link.is_symlink():                  # the fixture's own link, when present
        with pytest.raises(CapabilityError):
            cap.execute("read", {"path": "escape.txt"})
PY
}

run_node() { # label dir py node [more nodes...] -> appends a row, prints it
# SECOND_FILE=<path> may be set on a call to also append the row to that file.
# (Round-6 correction: a second output file used to be the 5th argument, which
# collided with the second node ID of the C7 case and made `tee` create a file
# named after the node ID in the caller's working directory.)
  local label="$1" dir="$2" py="$3"
  shift 3
  local second="${SECOND_FILE:-}"
  local log="$L/e4-$label.log"
  local start end secs rc verdict final msg
  start=$(date +%s.%N)
  ( cd "$dir" && env -u PYTHONPATH timeout -s ABRT 120 "$py" -m pytest -p no:cacheprovider -rA --tb=short "$@" ) > "$log" 2>&1
  rc=$?
  end=$(date +%s.%N); secs=$(python3 -c "print(f'{$end-$start:.2f}')")
  case "$rc" in 0) verdict=GREEN ;; 1) verdict=RED ;; 124) verdict=HANG ;; *) verdict="EXIT$rc" ;; esac
  final=$(grep -E "^[0-9]+ (passed|failed|error|errors|skipped|xfailed|xpassed)|=+ .*(passed|failed|error|skipped|xfailed).* =+$" "$log" | tail -n 1 | sed -E 's/=+//g; s/^ +//; s/ +$//' | cut -c1-80)
  [ -n "$final" ] || final="(no pytest result line)"
  msg=$(grep -E "^(E   |SKIPPED )" "$log" | head -n 1 | sed -E 's/^E   //' | tr '\t' ' ' | cut -c1-150)
  [ -n "$msg" ] || msg="-"
  if [ -n "$second" ]; then
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$label" "$verdict" "$rc" "$secs" "$final" "$msg" | tee -a "$L/e4-summary.tsv" | tee -a "$second"
  else
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$label" "$verdict" "$rc" "$secs" "$final" "$msg" | tee -a "$L/e4-summary.tsv"
  fi
}

printf 'case\tverdict\texit\tseconds\tfinal_line\tfirst_message\n' > "$L/e4-summary.tsv"
GATE=tests/test_capabilities.py::test_escape_via_symlink_blocked
PROTO=tests/test_fresh06_symlink_gate.py::test_escape_via_symlink_blocked_fresh06

echo "=== Part A: symlink gate ==="
run_node A1-P-gate-healthy            "$W/P" "$PY" "$GATE"
run_node A2-R-gate-healthy            "$W/R" "$PY" "$GATE"
run_node A3-P-gate-capability-mutant  "$(mutant_capability P)" "$PY" "$GATE"
run_node A4-R-gate-capability-mutant  "$(mutant_capability R)" "$PY" "$GATE"
# the fresh link of the round-5 patch is not the link the assertion reads
dir="$S/R-decorative"; cp -a "$W/R" "$dir"
python3 - "$dir/tests/test_capabilities.py" <<'PY' || echo "PATCH FAILED decorative"
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
old = "    link.symlink_to(outside)\n"
assert s.count(old) == 1, s.count(old)
s = s.replace(old, '    link.symlink_to(sandbox / "notes.txt")  # fresh-06: fresh link points INSIDE\n')
open(p, "w", encoding="utf-8").write(s)
PY
run_node A5-R-gate-fresh-link-inside  "$dir" "$PY" "$GATE"
for t in P R; do
  d="$S/$t-proto"; cp -a "$W/$t" "$d"; prototype_symlink "$d"
  run_node "A6-$t-prototype-healthy" "$d" "$PY" "$PROTO"
  d2="$S/$t-proto-capmutant"; cp -a "$(mutant_capability "$t")" "$d2"; prototype_symlink "$d2"
  run_node "A7-$t-prototype-capability-mutant" "$d2" "$PY" "$PROTO"
done

echo
echo "=== Part B: the UNFIXED_GATES lane with a newly registered gate ==="
register() { # tree kind -> prints dir
  local tree="$1" kind="$2" dir="$S/$1-reg-$2"; cp -a "$W/$tree" "$dir"
  KIND="$kind" python3 - "$dir" <<'PY' || { echo "PATCH FAILED register $tree $kind"; exit 1; }
import os, sys
from pathlib import Path
root = Path(sys.argv[1]); kind = os.environ["KIND"]
t = root / "tests" / "test_issue18_audit_regressions.py"
s = t.read_text(encoding="utf-8")
anchor = "UNFIXED_GATES = [\n]\n"
assert s.count(anchor) == 1, ("UNFIXED_GATES anchor", s.count(anchor))
if kind == "broken":
    row = '    pytest.param(repro.crash_append_duplicate, "F10", "hard-crash resume must not duplicate a non-retry-safe append", id="F10-crash-append"),\n'
    r = root / "scripts" / "audit_issue18_repro.py"
    rs = r.read_text(encoding="utf-8")
    old = "def _crash_child(root):\n    import arion  # attest the tree this child actually imported\n"
    assert rs.count(old) == 1, ("crash child anchor", rs.count(old))
    rs = rs.replace(old, 'def _crash_child(root):\n    raise ImportError("fresh-06: simulated setup failure in the F10 crash child")\n' + old.split("\n", 1)[1])
    r.write_text(rs, encoding="utf-8")
elif kind == "not_reproduced":
    row = '    pytest.param(repro.git_dotgit_symlink, "F05", "Git metadata reads must stay inside the sandbox", id="F05-not-reproduced"),\n'
elif kind == "skip":
    helper = ('def _fresh06_skip_probe(root):\n'
              '    return {"reproduced": False, "skipped": "fresh-06: synthetic skip"}\n\n\n')
    s = s.replace("UNFIXED_GATES = [", helper + "UNFIXED_GATES = [", 1)
    row = '    pytest.param(_fresh06_skip_probe, "F99", "synthetic", id="F99-synthetic-skip"),\n'
else:
    raise SystemExit("unknown kind " + kind)
s = s.replace(anchor, "UNFIXED_GATES = [\n" + row + "]\n")
t.write_text(s, encoding="utf-8")
PY
  echo "$dir"
}
run_node B1-P-registered-broken-probe        "$(register P broken)"         "$PY" 'tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F10-crash-append]'
run_node B2-R-registered-broken-probe        "$(register R broken)"         "$PY" 'tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F10-crash-append]'
run_node B3-P-registered-not-reproduced      "$(register P not_reproduced)" "$PY" 'tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F05-not-reproduced]'
run_node B4-R-registered-not-reproduced      "$(register R not_reproduced)" "$PY" 'tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F05-not-reproduced]'
run_node B5-P-registered-skip-probe          "$(register P skip)"           "$PY" 'tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F99-synthetic-skip]'
run_node B6-R-registered-skip-probe          "$(register R skip)"           "$PY" 'tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F99-synthetic-skip]'
# the same registered-broken-probe composition, but with an imperative xfail in front of it
dir="$S/R-reg-broken-imperative-xfail"; cp -a "$S/R-reg-broken" "$dir"
python3 - "$dir/tests/test_issue18_audit_regressions.py" <<'PY' || echo "PATCH FAILED imperative xfail"
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
old = "def test_issue18_desired_invariant(probe, finding, invariant, tmp_path):\n"
assert s.count(old) == 1, s.count(old)
s = s.replace(old, old + '    pytest.xfail("fresh-06 mutant: unconditional xfail in front of the probe")\n')
open(p, "w", encoding="utf-8").write(s)
PY
run_node B7-R-registered-broken-imperative-xfail "$dir" "$PY" 'tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[F10-crash-append]'

echo
echo "=== Part C: the F10 'cannot import' control in M-CLEAN and M-CI ==="
F10=tests/test_f10_child_import_attestation.py
prototype_f10() { # dir
  cat > "$1/tests/test_fresh06_f10_cannot_import.py" <<'PY'
"""Fresh-06 proposal (evidence only; not a shared-test edit).

An environment-invariant replacement for
test_f10_standalone_script_that_cannot_import_fails_loudly: the "cannot import"
premise is forced with a poisoned `arion` on PYTHONPATH instead of relying on the
absence of an install, and the premise itself is asserted before the control runs.
"""
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def _poison(tmp_path: Path) -> Path:
    d = tmp_path / "poison"
    (d / "arion").mkdir(parents=True)
    (d / "arion" / "__init__.py").write_text(
        "raise ImportError('fresh-06: arion import is deliberately poisoned')\n", encoding="utf-8")
    return d


def test_f10_standalone_script_that_cannot_import_fails_loudly_fresh06(tmp_path):
    poison = _poison(tmp_path)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONPATH"] = str(poison)
    pre = subprocess.run([sys.executable, "-c", "import arion"], capture_output=True,
                         text=True, timeout=60, cwd=str(tmp_path), env=env)
    assert pre.returncode != 0 and "deliberately poisoned" in pre.stderr, (
        "precondition: arion must not be importable in this environment: " + pre.stderr[-500:])
    out = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "audit_issue18_repro.py"),
         "--case", "crash_append_duplicate"],
        capture_output=True, text=True, timeout=180, cwd=str(tmp_path), env=env)
    assert out.returncode != 0
    assert "reproduced" not in out.stdout, out.stdout[-800:]
PY
}
verdict_script() { # dir -> makes the script print a verdict even when the import fails
  python3 - "$1/scripts/audit_issue18_repro.py" <<'PY' || echo "PATCH FAILED verdict script"
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
old = "from arion.bootstrap import build_engine\n"
assert s.count(old) == 1, s.count(old)
guard = ("try:\n"
         "    import arion as _fresh06_probe\n"
         "except ImportError:\n"
         "    import json as _fresh06_json, sys as _fresh06_sys\n"
         "    print(_fresh06_json.dumps({\"case\": \"crash_append_duplicate\", \"reproduced\": False}))\n"
         "    _fresh06_sys.exit(1)\n")
s = s.replace(old, guard + old)
open(p, "w", encoding="utf-8").write(s)
PY
}
[ -x "$W/venv_ci_r/bin/python" ] || { python3 -m venv "$W/venv_ci_r" && "$W/venv_ci_r/bin/python" -m pip install --quiet --disable-pip-version-check "pytest==9.2.0" "setuptools>=68" wheel && ( cd "$W/R" && "$W/venv_ci_r/bin/python" -m pip install --quiet --disable-pip-version-check --no-build-isolation --no-deps -e . ) > "$L/venv_ci_r-install.log" 2>&1; }
( cd / && "$W/venv_ci_r/bin/python" -c "import arion; print('M-CI(R) arion ->', arion.__file__)" ) || { echo "FATAL: venv_ci_r cannot import arion"; exit 6; }
PROTO_F10=tests/test_fresh06_f10_cannot_import.py::test_f10_standalone_script_that_cannot_import_fails_loudly_fresh06
run_node C1-P-f10-file-M-CLEAN            "$W/P" "$PY"         "$F10"
run_node C2-P-f10-file-M-CI               "$W/P" "$W/venv_ci/bin/python" "$F10"
run_node C3-R-f10-file-M-CLEAN            "$W/R" "$PY"         "$F10"
run_node C4-R-f10-file-M-CI               "$W/R" "$W/venv_ci_r/bin/python" "$F10"
for t in P R; do
  d="$S/$t-f10proto"; cp -a "$W/$t" "$d"; prototype_f10 "$d"
  run_node "C5-$t-prototype-M-CLEAN" "$d" "$PY" "$PROTO_F10"
  ci="$W/venv_ci/bin/python"; [ "$t" = R ] && ci="$W/venv_ci_r/bin/python"
  run_node "C6-$t-prototype-M-CI" "$d" "$ci" "$PROTO_F10"
  run_node "C7-$t-f10-file-plus-prototype-M-CI" "$d" "$ci" "$F10" "$PROTO_F10"
  d2="$S/$t-f10proto-verdict"; cp -a "$d" "$d2"; verdict_script "$d2"
  run_node "C8-$t-prototype-verdict-mutant-M-CLEAN" "$d2" "$PY" "$PROTO_F10"
  run_node "C9-$t-prototype-verdict-mutant-M-CI" "$d2" "$ci" "$PROTO_F10"
done
echo
echo "=== Part D: the R gate's own link is decorative ==="
# R links escape-fresh-target.txt but then reads "escape.txt" (the fixture's link), and never
# asserts that its own link exists or points outside. Make the R link point INSIDE the
# sandbox: the gate must not notice. Then remove the fixture link (the sandbox fixture
# swallowed OSError, so no link can exist): the gate must not notice either.
printf 'case\tverdict\texit\tseconds\tfinal_line\tfirst_message\n' > "$L/e4-partD.tsv"
d="$S/D1"; cp -a "$W/R" "$d"
python3 - "$d/tests/test_capabilities.py" <<'PY' || echo "PATCH FAILED D1"
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
old = "    link.symlink_to(outside)\n"
assert s.count(old) == 1
s = s.replace(old, '    link.symlink_to(sandbox / "notes.txt")  # fresh-06 D1: the link stays INSIDE the sandbox\n')
open(p, "w", encoding="utf-8").write(s)
PY
SECOND_FILE="$L/e4-partD.tsv" run_node D1-R-gate-own-link-points-inside "$d" "$PY" tests/test_capabilities.py::test_escape_via_symlink_blocked
d="$S/D2"; cp -a "$W/R" "$d"
python3 - "$d/tests/conftest.py" <<'PY' || echo "PATCH FAILED D2"
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
old = "    try:\n        (root / \"escape.txt\").symlink_to(outside)\n    except OSError:\n"
assert s.count(old) == 1
s = s.replace(old, '    if False:  # fresh-06 D2: no symlink can be created at all\n        (root / "escape.txt").symlink_to(outside)\n    if False:\n')
open(p, "w", encoding="utf-8").write(s)
PY
SECOND_FILE="$L/e4-partD.tsv" run_node D2-R-gate-no-symlink-anywhere "$d" "$PY" tests/test_capabilities.py::test_escape_via_symlink_blocked
d="$S/D3"; cp -a "$W/R" "$d"
python3 - "$d/tests/conftest.py" "$d/tests/test_capabilities.py" <<'PY' || echo "PATCH FAILED D3"
import sys
p, q = sys.argv[1], sys.argv[2]
s = open(p, encoding="utf-8").read()
old = "    try:\n        (root / \"escape.txt\").symlink_to(outside)\n    except OSError:\n"
assert s.count(old) == 1
s = s.replace(old, '    if False:  # fresh-06 D3: no symlink can be created at all\n        (root / "escape.txt").symlink_to(outside)\n    if False:\n')
open(p, "w", encoding="utf-8").write(s)
t = open(q, encoding="utf-8").read()
old2 = "    link.symlink_to(outside)\n"
assert t.count(old2) == 1
t = t.replace(old2, '    link.symlink_to(sandbox / "notes.txt")  # fresh-06 D3: own link inside; no outside link\n')
open(q, "w", encoding="utf-8").write(t)
PY
SECOND_FILE="$L/e4-partD.tsv" run_node D3-R-gate-no-outside-link-at-all "$d" "$PY" tests/test_capabilities.py::test_escape_via_symlink_blocked

echo
echo "=== all rows ==="
cat "$L/e4-summary.tsv"
echo "E4_DONE"
