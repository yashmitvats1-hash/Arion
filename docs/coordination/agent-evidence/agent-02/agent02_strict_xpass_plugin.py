"""Agent 2 — pytest plugin that reports strict XPASS with node id and xfail reason.

A test marked ``xfail(strict=True)`` that passes is reported by pytest as FAILED, which is
indistinguishable from a real assertion failure in the summary.  This plugin prints one
``STRICTXPASS <node id> :: <reason>`` line (stderr) for every such test so that the node
matrix can classify it as "requirement met, gate bookkeeping wrong".

Use with ``-p agent02_strict_xpass_plugin`` and the evidence directory on ``PYTHONPATH``.
"""
from __future__ import annotations

import sys

import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.outcome == "failed" and call.excinfo is None:
        reason = None
        for marker in item.iter_markers("xfail"):
            reason = marker.kwargs.get("reason") or (marker.args[0] if marker.args else None)
        sys.stderr.write(f"\nSTRICTXPASS {item.nodeid} :: {reason}\n")
