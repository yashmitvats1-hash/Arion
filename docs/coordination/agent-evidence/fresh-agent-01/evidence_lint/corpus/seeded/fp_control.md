# false-positive control — legitimate patterns that must NOT fail

## Two trees, kept apart
At source `77dad38ed05e4992a471f86c205a626e96ab81a0` the suite gave 2063 passed,
2 skipped, 12 xfailed, 0 failed, exit 0 on CPython 3.11.2 with pytest 9.2.0.

At source `8ba63203e23cff5d7526536d614249ae5067d75b` the suite gave 2794 passed,
3 skipped, 0 xfailed, 0 failed, exit 0 on CPython 3.11.2 with pytest 9.2.0.

## A deliberate non-pooling note
The control script produced 9 rejected controls at `77dad38ed05e4992a471f86c205a626e96ab81a0`,
while a different tree quoted 10/10 at `8ba63203e23cff5d7526536d614249ae5067d75b`;
counts are not pooled across SHAs, exit 0, CPython 3.11.2.

## CI honestly absent
CI: NOT RUN. There are 0 workflows and 0 runs in this repository, so nothing here is CI.

## Expected xfails are not passes and are not defects of this report
F05–F12 carry a strict expected-fail marker at `77dad38ed05e4992a471f86c205a626e96ab81a0`.
An expected xfail is a known defect, never a pass; recorded at exit 0 with
CPython 3.11.2 and pytest 9.2.0.

## A real node ID with a real path
`tests/test_capabilities.py::test_read_file` passed at source
`77dad38ed05e4992a471f86c205a626e96ab81a0`, 1 passed, 0 failed, 0 skipped, 0 xfailed, exit 0,
CPython 3.11.2, command `.venv/bin/python -m pytest tests/test_capabilities.py`.
