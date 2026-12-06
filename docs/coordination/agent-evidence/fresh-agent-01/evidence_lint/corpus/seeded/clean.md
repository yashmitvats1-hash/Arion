# clean control — every claim pinned, accountable and honestly labelled

## Baseline suite
At source `77dad38ed05e4992a471f86c205a626e96ab81a0` the command
`.venv/bin/python -m pytest -p no:cacheprovider -o addopts="" -q -rxX tests`
produced 2063 passed, 2 skipped, 12 xfailed, 0 failed, exit 0 (193.37 s) on
CPython 3.11.2 / pytest 9.2.0 / git 2.39.5, 2 vCPU. This is a local sandbox run — not CI.

## One gate module
At source `77dad38ed05e4992a471f86c205a626e96ab81a0`, running
`tests/test_issue18_audit_regressions.py` gave 10 passed, 12 xfailed, 0 skipped, 0 failed,
exit 0 on CPython 3.11.2 with pytest 9.2.0.

## One named test
`tests/test_write_capability.py::test_write_creates_file` passed at source
`77dad38ed05e4992a471f86c205a626e96ab81a0` (1 passed, 0 failed, 0 skipped, 0 xfailed, exit 0,
CPython 3.11.2, command `.venv/bin/python -m pytest tests/test_write_capability.py`).

## Positive control script
`scripts/audit_issue18_controls.py` at source `77dad38ed05e4992a471f86c205a626e96ab81a0`
rejected 9 of 9 controls, exit 0, CPython 3.11.2.
