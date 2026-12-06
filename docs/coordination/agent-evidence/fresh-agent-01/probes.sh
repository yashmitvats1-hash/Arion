#!/usr/bin/env bash
# Fresh-01 onboarding probes (READ ONLY on the repository).
#
# Purpose: pin the environment, the source snapshot, the local-suite counts and
# three narrow, independently reproducible observations used in
# docs/coordination/agent-reports/fresh-agent-01-onboarding.md.
#
# Nothing here modifies tracked files. The only writes are to /tmp and to the
# gitignored .venv/ and .pytest_cache/; the false-skip reproduction fixture is
# created under a fresh `mktemp -d` directory.
#
# Usage:
#   bash docs/coordination/agent-evidence/fresh-agent-01/probes.sh [--full]
#
#   --full  also runs the complete pytest suite (~3.5 min on 2 vCPU)
#
# Requires an installed dev environment, e.g.:
#   python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
cd "$REPO_ROOT"
PY=".venv/bin/python"
RUN_FULL=0
[[ "${1:-}" == "--full" ]] && RUN_FULL=1

hr() { printf '\n===== %s =====\n' "$1"; }

hr "1. SOURCE SNAPSHOT"
date -u +"utc=%Y-%m-%dT%H:%M:%SZ"
echo "branch=$(git rev-parse --abbrev-ref HEAD)"
echo "head=$(git rev-parse HEAD)"
echo "head_short=$(git rev-parse --short HEAD)"
echo "head_subject=$(git log -1 --pretty=%s)"
echo "tracked_dirty_entries=$(git status --porcelain | wc -l)"
echo "origin_main=$(git rev-parse origin/main)"
echo "workflows_in_tree=$(git ls-tree -r --name-only HEAD | grep -c '^\.github/')"

hr "2. ENVIRONMENT"
echo "python=$($PY -V 2>&1)"
echo "pytest=$($PY -m pytest --version 2>&1 | head -1)"
echo "git=$(git --version)"
echo "cpus=$(nproc)"
echo "arion_import=$($PY -c 'import arion; print(arion.__file__)' 2>&1)"
echo "arion_editable_install=$($PY -c 'import importlib.metadata as m; print(m.version("arion"))' 2>&1)"
echo "PYTHONPATH=${PYTHONPATH:-<unset>}"

hr "3. LOCAL COMMANDS THE REPORT REFERENCES (not CI)"
echo "note: pyproject already sets addopts='-q'; addopts is cleared below so the"
echo "      final pytest tally line is actually printed (-q -q hides it)."
echo "cmd: $PY -m pytest -p no:cacheprovider -o addopts='' -q -rxX tests"

hr "4. PROBE A - audit repro script (issue #18 defect reproduction harness)"
if [[ $RUN_FULL -eq 1 || -x "$PY" ]]; then
  env -u PYTHONPATH "$PY" scripts/audit_issue18_repro.py > /tmp/fresh01_repro.jsonl 2>&1
  echo "exit=$?"
  echo "cases_total=$(grep -c '"' /tmp/fresh01_repro.jsonl)"
  echo "reproduced_true=$(grep -c '"reproduced": true' /tmp/fresh01_repro.jsonl)"
  echo "reproduced_false=$(grep -c '"reproduced": false' /tmp/fresh01_repro.jsonl)"
  echo "F10_line:"; grep -o '{"after_crash".*}' /tmp/fresh01_repro.jsonl | head -1
fi

hr "5. PROBE B - control script"
"$PY" scripts/audit_issue18_controls.py > /tmp/fresh01_controls.ndjson 2>&1
echo "exit=$?"
echo "control_lines=$(grep -c '' /tmp/fresh01_controls.ndjson)"
grep -o '"rejected": [a-z]*' /tmp/fresh01_controls.ndjson | sort | uniq -c

hr "6. PROBE C - child-import attestation is absent, and a foreign tree shadows the real one"
echo "attestation_hits_in_scripts_and_tests=$(grep -rn 'attest\|child_import\|child_tree\|arion\.__file__' scripts/ tests/ | wc -l)"
FAKE="$(mktemp -d)"
mkdir -p "$FAKE/arion"
printf 'MARKER = "foreign-tree"\n' > "$FAKE/arion/__init__.py"
( cd /tmp && env -u PYTHONPATH PYTHONPATH="$FAKE" "$REPO_ROOT/$PY" \
    -c 'import arion; print("child_imported=" + arion.__file__); print("marker=" + getattr(arion, "MARKER", "<none>"))' )
echo "note: the real arion resolves only because of the editable install; nothing"
echo "      in the audit harness records or compares the imported tree."
rm -rf "$FAKE"

hr "7. PROBE D - false skip of the symlink containment security test"
echo "cmd: $PY -m pytest -o addopts='' -q -rs tests/test_capabilities.py::test_escape_via_symlink_blocked"
"$PY" -m pytest -p no:cacheprovider -o addopts="" -q -rs \
  tests/test_capabilities.py::test_escape_via_symlink_blocked 2>&1 | tail -4
echo "control: symlinks are supported in this environment ->"
D="$(mktemp -d)"
"$PY" - "$D" <<'PY'
import sys, pathlib
d = pathlib.Path(sys.argv[1])
target = d / "outside.txt"; target.write_text("secret", encoding="utf-8")
link = d / "escape.txt"
link.symlink_to(target)
print(f"symlink_created={link.is_symlink()} points_to={link.resolve()}")
try:
    link.symlink_to(target)
except OSError as exc:
    print(f"second_symlink_same_path={type(exc).__name__}: {exc}")
PY
rm -rf "$D"
echo "conclusion: tests/conftest.py 'sandbox' fixture already creates <sandbox>/escape.txt;"
echo "            the test's own symlink_to() raises FileExistsError and is reported as"
echo "            'symlinks not supported on this platform'. The security assertion never runs."

hr "8. OPTIONAL - full local suite"
if [[ $RUN_FULL -eq 1 ]]; then
  "$PY" -m pytest -p no:cacheprovider -o addopts="" -q -rxX tests 2>&1 | tail -20
  echo "exit=${PIPESTATUS[0]}"
else
  echo "skipped (pass --full to run; ~3.5 min)"
fi

hr "9. REPOSITORY STATE AFTER PROBES"
echo "tracked_dirty_entries=$(git status --porcelain | grep -v '^?? docs/coordination' | wc -l)"
