#!/usr/bin/env bash
# Agent 2 (Issue #78, Phase A) - independent reproduction of Fresh-07's environment-dependence finding
# on the frozen SHA 5c505a413de867d485a53ad8d66da5bd097cb9c2.
#
# Same tree, same interpreter, same cwd, same pytest invocation; only the install mode differs.
#   mode A "clean":      pytest only in the venv, arion NOT installed
#   mode B "installed":  `pip install --no-deps -e <export>` in the same venv
# PYTHONPATH is removed in both modes (`env -u PYTHONPATH`).
#
# Usage: agent02_issue78_f07_install_mode.sh <export-dir> <venv-dir> <out.txt>
# The export must be a plain directory copy of the frozen tree (e.g. `git archive`), not a worktree.
set -u
EXPORT="${1:?export dir}"
VENV="${2:?venv dir}"
OUT="${3:?output file}"
TARGET="tests/test_f10_child_import_attestation.py"
PY="${VENV}/bin/python"

{
  echo "# Agent 2 evidence - Fresh-07 environment dependence, reproduced on the frozen SHA (Issue #78 Phase A)"
  echo "# export=${EXPORT} venv=${VENV} python=$(${PY} -V 2>&1) pytest=$(${PY} -m pytest --version 2>&1 | head -1)"
  echo "# target=${TARGET}"
  echo "# command in both modes: (cd ${EXPORT} && env -u PYTHONPATH ${PY} -m pytest -q -o addopts= -p no:cacheprovider -rA ${TARGET})"
  echo
  echo "## mode A - clean (arion not installed)"
  ( cd "${EXPORT}" && env -u PYTHONPATH "${PY}" -c 'import arion; print("parent arion.__file__ =", arion.__file__)' )
  ( cd "${EXPORT}" && env -u PYTHONPATH "${PY}" -m pytest -q -o addopts= -p no:cacheprovider -rA "${TARGET}" )
  echo "exit_code_A=$?"
  echo
  echo "## install step"
  "${VENV}/bin/pip" install --no-deps -q -e "${EXPORT}" 2>&1 | tail -3
  echo "pip_exit=$?"
  echo
  echo "## mode B - editable install of the same export"
  ( cd "${EXPORT}" && env -u PYTHONPATH "${PY}" -c 'import arion; print("parent arion.__file__ =", arion.__file__)' )
  ( cd /tmp && env -u PYTHONPATH "${PY}" -c 'import arion; print("child  arion.__file__ =", arion.__file__)' )
  ( cd "${EXPORT}" && env -u PYTHONPATH "${PY}" -m pytest -q -o addopts= -p no:cacheprovider -rA "${TARGET}" )
  echo "exit_code_B=$?"
} > "${OUT}" 2>&1
