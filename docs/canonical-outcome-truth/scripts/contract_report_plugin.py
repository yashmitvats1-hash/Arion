"""pytest plugin: one JSON record per test, written to ``$CONTRACT_REPORT``.

Used by ``contract_probe.py`` to capture, for every tree it runs the canonical
outcome contract against, the per-test outcome in both modes:

  gate mode    ``--runxfail``  - every clause is asserted
  normal mode  (default)       - baseline defects are strict xfail

It reads nothing and changes no test behaviour; it only records.
"""

from __future__ import annotations

import json
import os

_RECORDS: dict[str, dict] = {}
_ORDER: list[str] = []


def _error_block(report) -> str:
    """The exception message as pytest printed it (every ``E`` line)."""
    lines: list[str] = []
    for line in (report.longreprtext or "").splitlines():
        stripped = line.strip()
        if stripped.startswith("E "):
            lines.append(stripped[2:].strip())
        elif lines:
            break
    if not lines:
        for line in (report.longreprtext or "").splitlines():
            if line.strip():
                lines.append(line.strip())
                break
    return "\n".join(lines)[:8000]


def pytest_runtest_logreport(report) -> None:
    if report.nodeid not in _RECORDS:
        _RECORDS[report.nodeid] = {"nodeid": report.nodeid, "phases": {}, "duration_s": 0.0}
        _ORDER.append(report.nodeid)
    record = _RECORDS[report.nodeid]
    record["phases"][report.when] = report.outcome
    record["duration_s"] = round(record["duration_s"] + (getattr(report, "duration", 0.0) or 0.0), 4)
    if hasattr(report, "wasxfail"):
        record["wasxfail"] = report.wasxfail
    if report.outcome in ("failed", "error") or (
            report.when == "call" and report.outcome == "skipped"):
        record["message"] = _error_block(report)
    if report.outcome == "failed":
        record["longrepr"] = (report.longreprtext or "")[:2000]


def _violation_lines(message: str) -> list[str]:
    """The ``- ...`` lines of a contract report (one per violated clause)."""
    return [line[2:].strip() for line in message.splitlines() if line.startswith("- ")]


def _classify(record: dict) -> str:
    phases = record["phases"]
    call = phases.get("call")
    if record.get("wasxfail"):
        if call == "skipped":
            return "xfailed"
        if call == "failed":
            return "xpassed_strict"
    if call == "failed" and "[XPASS(strict)]" in (record.get("message") or "")[:300]:
        # pytest 9 reports a strict xfail that passed as a failure whose
        # message starts with [XPASS(strict)] and does not set wasxfail.
        return "xpassed_strict"
    if phases.get("setup") == "skipped" or call == "skipped":
        return "skipped"
    if phases.get("setup") == "failed":
        return "error"
    if call == "failed" or phases.get("teardown") == "failed":
        return "failed"
    if call == "passed":
        return "passed"
    return "unknown"


def pytest_sessionfinish(session, exitstatus) -> None:
    target = os.environ.get("CONTRACT_REPORT")
    if not target:
        return
    tests = []
    counts: dict[str, int] = {}
    for nodeid in _ORDER:
        record = _RECORDS[nodeid]
        status = _classify(record)
        counts[status] = counts.get(status, 0) + 1
        tests.append({
            "nodeid": nodeid,
            "test": nodeid.split("::", 1)[-1],
            "status": status,
            "duration_s": record["duration_s"],
            "message": record.get("message", ""),
            "violations": _violation_lines(record.get("message", "")),
            "wasxfail": record.get("wasxfail"),
        })
    payload = {
        "exit_code": int(exitstatus),
        "counts": counts,
        "tests": tests,
    }
    with open(target, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
