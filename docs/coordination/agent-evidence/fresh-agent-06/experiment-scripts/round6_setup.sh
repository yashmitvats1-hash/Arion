#!/usr/bin/env bash
# Fresh-06 Round 6 — build the disposable trees and the declared runner environment.
#
# usage: round6_setup.sh [REPO] [WORKDIR]
#   REPO     repository that holds the refs                 (default /home/user/Arion)
#   WORKDIR  disposable directory                          (default /tmp/fresh06-round6)
#
# Trees (all exported with `git archive`, never a moving branch checkout):
#   P    frozen pin 5c505a413de867d485a53ad8d66da5bd097cb9c2, unmodified
#   R    P + Agent 29's two test-side patches (round-5 pin corrections, round-6
#        child-startup/read-bounds).  NOT a candidate, NOT designated: a local
#        composition used only to test the proposed corrections.
#   M    main 77dad38ed05e4992a471f86c205a626e96ab81a0 (foreign tree for diagnostics)
#   Pd/Rd  P/R plus Agent 29's detector module at tests/harness/ (detector runs only)
#
# Environments:
#   venv     declared mode M-CLEAN: pytest only, `arion` NOT installed
#   venv_ci  M-CI: same, plus an editable install of the tree under test (Agent 27's mode)
#   venv_f   diagnostic only: a .pth that makes a FOREIGN tree (M) importable
set -u
REPO="${1:-/home/user/Arion}"
W="${2:-/tmp/fresh06-round6}"
PIN=5c505a413de867d485a53ad8d66da5bd097cb9c2
MAIN=77dad38ed05e4992a471f86c205a626e96ab81a0
A29=origin/arena/b5b8fb28-arion
A29_SHA=$(git -C "$REPO" rev-parse "$A29" 2>/dev/null || echo "")
R5PATCH=docs/coordination/agent-evidence/agent-29/agent-29-round5-pin-corrections.patch
R6PATCH=docs/coordination/agent-evidence/agent-29/agent-29-round6-child-startup-and-read-bounds.patch
DETECTOR=tests/harness/test_pin_harness_integrity.py

[ -n "$A29_SHA" ] || { echo "FATAL: $A29 not fetched"; exit 9; }
git -C "$REPO" cat-file -t "$PIN" >/dev/null 2>&1 || { echo "FATAL: pin $PIN missing (fetch candidate/reliability-2026-12-05)"; exit 9; }
command -v patch >/dev/null || { echo "FATAL: patch(1) missing"; exit 9; }
command -v timeout >/dev/null || { echo "FATAL: timeout(1) missing"; exit 9; }

rm -rf "$W"; mkdir -p "$W/logs" "$W/patches" "$W/scratch"
echo "pin   $PIN  tree $(git -C "$REPO" rev-parse "$PIN^{tree}")"
echo "main  $MAIN  tree $(git -C "$REPO" rev-parse "$MAIN^{tree}")"
echo "a29   $A29_SHA (detector + patches source)"

for pair in "P:$PIN" "M:$MAIN"; do
  name="${pair%%:*}"; sha="${pair#*:}"
  mkdir -p "$W/$name"
  git -C "$REPO" archive "$sha" | tar -x -C "$W/$name" || exit 8
  echo "$name files: $(find "$W/$name" -type f | wc -l)"
done
[ "$(find "$W/P" -type f | wc -l)" = "586" ] || { echo "FATAL: pin export is not 586 files"; exit 8; }

# ---- R = P + the two Agent 29 patches -------------------------------------------------
cp -a "$W/P" "$W/R"
git -C "$REPO" show "$A29:$R5PATCH" > "$W/patches/round5.patch"
git -C "$REPO" show "$A29:$R6PATCH" > "$W/patches/round6.patch"
git -C "$REPO" show "$A29:$DETECTOR" > "$W/patches/test_pin_harness_integrity.py"
wc -l "$W/patches/round5.patch" "$W/patches/round6.patch" "$W/patches/test_pin_harness_integrity.py"
( cd "$W/R" && patch -p1 --dry-run < "$W/patches/round5.patch" ) > "$W/logs/patch-dryrun-round5.log" 2>&1
echo "round5 dry-run exit=$?"
( cd "$W/R" && patch -p1 --dry-run < "$W/patches/round6.patch" ) > "$W/logs/patch-dryrun-round6.log" 2>&1
echo "round6 dry-run exit=$?"
( cd "$W/R" && patch -p1 < "$W/patches/round5.patch" ) > "$W/logs/patch-apply-round5.log" 2>&1 || { echo "FATAL: round5 patch failed"; cat "$W/logs/patch-apply-round5.log"; exit 7; }
( cd "$W/R" && patch -p1 < "$W/patches/round6.patch" ) > "$W/logs/patch-apply-round6.log" 2>&1 || { echo "FATAL: round6 patch failed"; cat "$W/logs/patch-apply-round6.log"; exit 7; }
# what the composition changed, and nothing else
( cd "$W" && diff -rq P R ) > "$W/logs/P-vs-R-files.txt" 2>&1
echo "P vs R differing files: $(grep -c '^Files ' "$W/logs/P-vs-R-files.txt")"
grep '^Files ' "$W/logs/P-vs-R-files.txt" | sed 's/^Files //' | cut -c1-150

# ---- Pd / Rd: the same trees plus the detector module ---------------------------------
for name in P R; do
  cp -a "$W/$name" "$W/${name}d"
  mkdir -p "$W/${name}d/tests/harness"
  cp "$W/patches/test_pin_harness_integrity.py" "$W/${name}d/$DETECTOR"
done
echo "detector sha256: $(sha256sum "$W/patches/test_pin_harness_integrity.py" | cut -d' ' -f1)"

# ---- environments ---------------------------------------------------------------------
python3 -m venv "$W/venv" || exit 6
"$W/venv/bin/python" -m pip install --quiet --disable-pip-version-check "pytest==9.2.0" || exit 6
"$W/venv/bin/python" -c "import pytest, pluggy, sys; print('M-CLEAN pytest', pytest.__version__, 'pluggy', pluggy.__version__, 'python', sys.version.split()[0])"
( cd / && "$W/venv/bin/python" -c "import arion" ) >/dev/null 2>&1 && { echo "FATAL: arion importable in M-CLEAN"; exit 6; } || echo "M-CLEAN: arion not importable outside a tree (ok)"

python3 -m venv "$W/venv_ci" || exit 6
"$W/venv_ci/bin/python" -m pip install --quiet --disable-pip-version-check "pytest==9.2.0" "setuptools>=68" wheel || exit 6
( cd "$W/P" && "$W/venv_ci/bin/python" -m pip install --quiet --disable-pip-version-check --no-build-isolation --no-deps -e . ) > "$W/logs/venv_ci-install.log" 2>&1
rc=$?
echo "M-CI editable install exit=$rc"
if [ "$rc" != 0 ]; then
  tail -n 5 "$W/logs/venv_ci-install.log"
  site=$("$W/venv_ci/bin/python" -c "import site; print(site.getsitepackages()[0])")
  echo "$W/P" > "$site/fresh06_editable_equivalent.pth"
  echo "M-CI: fell back to a .pth editable equivalent -> $site/fresh06_editable_equivalent.pth"
fi
( cd / && "$W/venv_ci/bin/python" -c "import arion, sys; print('M-CI arion ->', arion.__file__)" ) || { echo "FATAL: M-CI cannot import arion"; exit 6; }

python3 -m venv "$W/venv_f" || exit 6
"$W/venv_f/bin/python" -m pip install --quiet --disable-pip-version-check "pytest==9.2.0" || exit 6
site=$("$W/venv_f/bin/python" -c "import site; print(site.getsitepackages()[0])")
echo "$W/M" > "$site/fresh06_foreign.pth"
( cd / && "$W/venv_f/bin/python" -c "import arion; print('venv_f foreign arion ->', arion.__file__)" ) || exit 6

{
  echo "pin=$PIN"
  echo "pin_tree=$(git -C "$REPO" rev-parse "$PIN^{tree}")"
  echo "main=$MAIN"
  echo "a29_detector_source=$A29_SHA"
  echo "detector_sha256=$(sha256sum "$W/patches/test_pin_harness_integrity.py" | cut -d' ' -f1)"
  echo "round5_patch_sha256=$(sha256sum "$W/patches/round5.patch" | cut -d' ' -f1)"
  echo "round6_patch_sha256=$(sha256sum "$W/patches/round6.patch" | cut -d' ' -f1)"
  for f in tests/test_capabilities.py tests/test_issue18_audit_regressions.py tests/test_cli_scheduler_watch.py tests/test_lock_fairness_subprocess.py; do
    echo "P/$f sha256=$(sha256sum "$W/P/$f" | cut -d' ' -f1)"
    echo "R/$f sha256=$(sha256sum "$W/R/$f" | cut -d' ' -f1)"
  done
  echo "python=$("$W/venv/bin/python" -V 2>&1)"
  echo "platform=$(uname -srm)"
} > "$W/logs/setup-provenance.txt"
cat "$W/logs/setup-provenance.txt"
echo "SETUP_DONE"
