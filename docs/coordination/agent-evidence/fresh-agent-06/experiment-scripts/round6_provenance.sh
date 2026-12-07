#!/usr/bin/env bash
# Fresh-06 Round 6 — provenance record for the trees, patches and environments under test.
# usage: round6_provenance.sh [WORKDIR] > r6-provenance.txt
set -u
W="${1:-/tmp/fresh06-round6}"
PIN=5c505a413de867d485a53ad8d66da5bd097cb9c2
cd /home/user/Arion || exit 9
count_files() { find "$1" -type f -not -path '*/__pycache__/*' -not -path '*/.pytest_cache/*' | wc -l; }

echo "# Fresh-06 Round 6 provenance (generated $(date -u +%Y-%m-%dT%H:%M:%SZ))"
echo
echo "## repository"
echo "branch: $(git rev-parse --abbrev-ref HEAD)"
echo "HEAD: $(git rev-parse HEAD)"
echo "HEAD tree: $(git rev-parse HEAD^{tree})"
echo "shallow: $(git rev-parse --is-shallow-repository)"
echo "commits reachable from HEAD: $(git rev-list --count HEAD)"
echo "branch base (first parent chain to main): $(git merge-base HEAD origin/main)"
echo "pin: $PIN"
echo "pin tree: $(git rev-parse $PIN^{tree})"
echo "pin blob tests/test_cli_scheduler_watch.py: $(git rev-parse $PIN:tests/test_cli_scheduler_watch.py)"
echo "pin blob tests/test_lock_fairness_subprocess.py: $(git rev-parse $PIN:tests/test_lock_fairness_subprocess.py)"
echo "pin blob tests/test_capabilities.py: $(git rev-parse $PIN:tests/test_capabilities.py)"
echo "pin blob tests/test_issue18_audit_regressions.py: $(git rev-parse $PIN:tests/test_issue18_audit_regressions.py)"
echo "pin blob tests/test_f10_child_import_attestation.py: $(git rev-parse $PIN:tests/test_f10_child_import_attestation.py)"
echo "main: $(git rev-parse origin/main)"
echo "merge-base(pin, main): $(git merge-base $PIN origin/main)"
echo "commits in pin not in main: $(git rev-list --count origin/main..$PIN)"
echo "commits in main not in pin: $(git rev-list --count $PIN..origin/main)"
echo "main is ancestor of pin: $(git merge-base --is-ancestor origin/main $PIN && echo yes || echo no)"
echo "pin is ancestor of main: $(git merge-base --is-ancestor $PIN origin/main && echo yes || echo no)"
echo "pin is ancestor of HEAD: $(git merge-base --is-ancestor $PIN HEAD && echo yes || echo no)"
echo
echo "## exports under test (git archive; no .git; file counts exclude __pycache__ and .pytest_cache)"
echo "P  = pin export: $(count_files "$W/P") files"
echo "M  = main export: $(count_files "$W/M") files"
echo "R  = P + Agent 29 round-5 and round-6 patches (NOT a commit, NOT a candidate)"
echo "Pd/Rd = P/R + tests/harness/test_pin_harness_integrity.py (Agent 29 round-6 detector)"
echo
echo "## R: files that differ from P (bytecode caches excluded)"
( cd "$W" && for f in $(diff -rq --exclude=__pycache__ --exclude=.pytest_cache P R | sed -E 's/^Files P\/(.*) and R\/.* differ$/\1/' | sort); do
    echo "$(sha256sum "P/$f" | cut -c1-64)  P/$f"
    echo "$(sha256sum "R/$f" | cut -c1-64)  R/$f"
  done )
echo "differing files: $( cd "$W" && diff -rq --exclude=__pycache__ --exclude=.pytest_cache P R | wc -l )"
echo
echo "## patches applied to make R"
sha256sum /tmp/f79/a29r6/*.patch 2>/dev/null | sed 's#/tmp/f79/a29r6/##'
echo
echo "## detector module"
echo "sha256 Pd: $(sha256sum "$W/Pd/tests/harness/test_pin_harness_integrity.py" | cut -c1-64)"
echo "sha256 Rd: $(sha256sum "$W/Rd/tests/harness/test_pin_harness_integrity.py" | cut -c1-64)"
echo
echo "## environment"
echo "python: $($W/venv/bin/python -V 2>&1)"
echo "pytest (venv): $($W/venv/bin/python -m pytest --version 2>&1 | head -n 1)"
echo "pytest (venv_diag): $($W/venv_diag/bin/python -m pytest --version 2>&1 | head -n 1)"
echo "pytest-timeout: $($W/venv_diag/bin/python -c 'import importlib.metadata as m; print(m.version("pytest-timeout"))')"
echo "uname: $(uname -srm)"
echo "sqlite: $($W/venv/bin/python -c 'import sqlite3; print(sqlite3.sqlite_version)')"
echo "nproc: $(nproc)"
echo "## where each interpreter resolves arion (measured from /tmp, i.e. NOT from a checkout)"
for v in venv venv_ci venv_ci_r venv_f venv_diag; do
  [ -x "$W/$v/bin/python" ] || continue
  printf '%s: ' "$v"
  ( cd /tmp && "$W/$v/bin/python" -c 'import importlib.util as u; s = u.find_spec("arion"); print("NOT importable" if s is None else s.origin)' 2>&1 | tail -n 1 )
done
echo "## packages installed in the declared-mode venv"
( cd /tmp && "$W/venv/bin/python" -m pip list --format=freeze 2>/dev/null | tr '\n' ' ' )
echo
echo "## packages installed in venv_diag (diagnostic mode M-DIAG)"
( cd /tmp && "$W/venv_diag/bin/python" -m pip list --format=freeze 2>/dev/null | tr '\n' ' ' )
echo
