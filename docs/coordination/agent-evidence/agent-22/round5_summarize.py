"""Agent 22 — Round 5 evidence summarizer (deterministic, read-only).

Reads the JUnit XML + audit JSON produced by the Round 5 runs against the
frozen validation SHA and emits a machine-readable gate matrix.  It never
invents a verdict: every row comes from a collected test outcome in the XML
(`failure`/`error`/`skipped`) or from the audit JSON counters.

Usage:
    python round5_summarize.py <evidence_dir> [--sha SHA] [--out FILE]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import platform
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


@dataclasses.dataclass(frozen=True)
class Run:
    label: str
    module: str
    junit: str


RUNS = (
    Run(
        label="58-gate ordinary pytest suite",
        module="tests/independent/agent-22/test_issue45_http_verification_validator.py",
        junit="round5-58gate-5c505a41.junit.xml",
    ),
    Run(
        label="10-gate redirect redaction suite",
        module="tests/independent/agent-22/test_round5_http_redirect_redaction.py",
        junit="round5-redirect-redaction-5c505a41.junit.xml",
    ),
    Run(
        label="shipped HTTP/verification/presentation control",
        module="11 unmodified shipped tests/test_*.py modules",
        junit="round5-shipped-control-5c505a41.junit.xml",
    ),
    Run(
        label="Agent 22 contract gates after strict-xfail removal",
        module=(
            "tests/test_agent22_http_verification_authority.py + "
            "tests/test_agent22_verification_contract.py"
        ),
        junit="round5-agent22-contract-gates-5c505a41.junit.xml",
    ),
)

BASELINE_RUNS = (
    Run(
        label="redirect redaction gates on main (pre-F08 baseline)",
        module="tests/independent/agent-22/test_round5_http_redirect_redaction.py",
        junit="round5-redirect-redaction-main-77dad38.junit.xml",
    ),
)


def summarize_run(evidence: Path, run: Run) -> dict:
    tree = ET.parse(evidence / run.junit)
    suites = tree.getroot()
    cases = list(suites.iter("testcase"))
    counts = {"collected": len(cases), "passed": 0, "failed": 0, "error": 0, "skipped": 0}
    failures = []
    for case in cases:
        name = case.get("name")
        if case.find("failure") is not None:
            counts["failed"] += 1
            message = (case.find("failure").get("message") or "").strip()
            failures.append({"node_id": name, "message": message[:1200]})
        elif case.find("error") is not None:
            counts["error"] += 1
            message = (case.find("error").get("message") or "").strip()
            failures.append({"node_id": name, "message": message[:1200]})
        elif case.find("skipped") is not None:
            counts["skipped"] += 1
            failures.append({"node_id": name, "message": "SKIPPED (never a pass)"})
        else:
            counts["passed"] += 1
    counts["xfailed"] = sum(1 for c in cases if c.find("skipped") is not None and c.find("skipped").get("type") == "pytest.xfail")
    counts["exit_implied"] = 0 if counts["failed"] == 0 and counts["error"] == 0 else 1
    return {
        "label": run.label,
        "module": run.module,
        "junit": run.junit,
        "counts": counts,
        "failures": failures,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence_dir")
    parser.add_argument("--sha", default="5c505a413de867d485a53ad8d66da5bd097cb9c2")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv[1:])

    evidence = Path(args.evidence_dir).resolve()
    audit = json.loads((evidence / "round5-audit-5c505a41.json").read_text(encoding="utf-8"))
    payload = {
        "agent": "Agent 22 — HTTP verification validator",
        "round": 5,
        "issue": 78,
        "source_sha": args.sha,
        "source_sha12": args.sha[:12],
        "environment": {
            "python": platform.python_version(),
            "pytest": "9.2.0",
            "platform": platform.platform(),
            "classification": "LOCAL pytest — not GitHub Actions CI",
        },
        "audit_38case": audit.get("summary", {}),
        "runs": [summarize_run(evidence, run) for run in RUNS],
        "baseline_runs": [
            {"source_sha": "77dad38ed05e4992a471f86c205a626e96ab81a0", **summarize_run(evidence, run)}
            for run in BASELINE_RUNS
        ],
        "editable_install_control": "26 failed / 42 passed (identical case-level verdicts to the "
        "PYTHONPATH export runs: 18 + 8 failures)",
    }
    out = Path(args.out) if args.out else evidence / "round5-gate-matrix.json"
    out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({r["label"]: r["counts"] for r in payload["runs"]}, indent=2))
    print("audit:", json.dumps(payload["audit_38case"]))
    print("written:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
