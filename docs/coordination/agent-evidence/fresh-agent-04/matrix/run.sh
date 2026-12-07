#!/usr/bin/env bash
# Fresh-04 consistency-matrix runner. Pin the environment and labels before
# every run (Issue #77 rule 5): re-fetch refs, record source SHA + tree.
#
# Usage: F04_REF_LABEL=baseline-main-77dad38 ./run.sh
set -u
cd "$(dirname "$0")/../../../../../"   # repo root

SRC_SHA=$(git rev-parse HEAD)
ARION_TREE=$(git rev-parse HEAD:arion)
LABEL="${F04_REF_LABEL:-unlabelled}"
OUT="docs/coordination/agent-evidence/fresh-agent-04/matrix/${LABEL}-results.json"
PY="${F04_PYTHON:-.venv/bin/python}"

echo "=== Fresh-04 matrix run ==="
echo "date_utc:        $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "ref_label:       ${LABEL}"
echo "source_sha:      ${SRC_SHA}"
echo "arion_tree:      ${ARION_TREE}"
echo "arion_file:      $(${PY} -c 'import arion; print(arion.__file__)')"
echo "python:          $(${PY} -c 'import sys; print(sys.version)')"
echo "pytest:          $(${PY} -m pytest --version 2>&1 | head -1)"
echo "command:         ${PY} -m pytest docs/coordination/agent-evidence/fresh-agent-04/matrix/fresh04_consistency_matrix.py -v"
echo "=== (local evidence — NOT GitHub Actions CI) ==="

F04_REF_LABEL="${LABEL}" \
F04_EXPECTED_ROOT="$(pwd)" \
F04_MATRIX_OUT="${OUT}" \
F04_SOURCE_SHA="${SRC_SHA}" \
  ${PY} -m pytest docs/coordination/agent-evidence/fresh-agent-04/matrix/fresh04_consistency_matrix.py -v
rc=$?
echo "exit_code: ${rc}"
echo "results:   ${OUT}"
exit ${rc}
