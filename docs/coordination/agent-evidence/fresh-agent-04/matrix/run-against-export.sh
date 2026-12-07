#!/usr/bin/env bash
# Fresh-04 — run the consistency matrix against an ISOLATED EXPORT of the
# canonical validation SHA (Issue #77 coordinator instruction 2026-12-06):
#   - isolated export of 5c505a413de867d485a53ad8d66da5bd097cb9c2
#   - overlay ONLY the uniquely owned fresh04 test module
#   - attest imported arion.__file__ in parent AND child processes
#   - never pool results with any other tree
#
# Usage: ./run-against-export.sh <export-dir> <results.json> <ref-label>
set -u
EXPORT="${1:?usage: run-against-export.sh <export-dir> <results.json> <ref-label>}"
RESULTS="${2:?results path required}"
LABEL="${3:?ref label required}"
PIN="5c505a413de867d485a53ad8d66da5bd097cb9c2"
MATRIX_SRC="$(cd "$(dirname "$0")" && pwd)/fresh04_consistency_matrix.py"
PY="${F04_PYTHON:-/tmp/f04venv/bin/python}"

echo "=== Fresh-04 candidate matrix run ==="
echo "date_utc:     $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "ref_label:    ${LABEL}"
echo "pinned_sha:   ${PIN}"
echo "export_dir:   ${EXPORT}"
echo "matrix_src:   ${MATRIX_SRC} (sha256 $(sha256sum "${MATRIX_SRC}" | cut -d' ' -f1))"
echo "python:       $(${PY} -c 'import sys; print(sys.version)')"
echo "pytest:       $(${PY} -m pytest --version 2>&1 | head -1)"
echo "exported tree hash check:"
echo "  export arion/: $(cd "${EXPORT}" && git -C /home/user/Arion rev-parse ${PIN}:arion 2>/dev/null || echo n/a)"

# overlay ONLY our test module onto the isolated export
cp "${MATRIX_SRC}" "${EXPORT}/fresh04_consistency_matrix.py"

echo "--- parent attestation:"
( cd "${EXPORT}" && ${PY} -c 'import arion; print("  parent arion.__file__ =", arion.__file__)' )
echo "--- child attestation (separate process):"
( cd "${EXPORT}" && ${PY} -c 'import arion; print("  child  arion.__file__ =", arion.__file__)' )

echo "--- command: (cd ${EXPORT} && ${PY} -m pytest fresh04_consistency_matrix.py -v)"
echo "--- (local evidence — NOT GitHub Actions CI) ---"

( cd "${EXPORT}" && \
  F04_EXPECTED_ROOT="${EXPORT}" \
  F04_REF_LABEL="${LABEL}" \
  F04_MATRIX_OUT="${RESULTS}" \
    ${PY} -m pytest fresh04_consistency_matrix.py -v )
rc=$?
echo "exit_code: ${rc}"
echo "results:   ${RESULTS}"
exit ${rc}
