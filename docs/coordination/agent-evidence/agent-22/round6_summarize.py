"""Agent 22 — Round 6 (Issue #79 P0) evidence summarizer.

Reads the JUnit XML recorded for the HTTP secret-leakage matrix and emits one
machine-readable gate matrix: per-case verdict, per-sink leak dict, totals and
the exact SHA/classification of each run.  It never infers a verdict — a case is
PASS only if the XML has no <failure>/<error>/<skipped> element.

Usage:
    python round6_summarize.py <evidence_dir> [--out FILE]
"""

from __future__ import annotations

import argparse
import ast
import json
import platform
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RUNS = (
    {
        "label": "frozen validation SHA — 12-gate HTTP secret matrix",
        "sha": "5c505a413de867d485a53ad8d66da5bd097cb9c2",
        "classification": "LOCAL pytest on the frozen baseline (no fix present)",
        "junit": "round6-secret-matrix-5c505a41.junit.xml",
    },
    {
        "label": "frozen SHA + Agent 22 proposal patch — 12 + 10 gates",
        "sha": "5c505a413de867d485a53ad8d66da5bd097cb9c2 + agent22-round5-redirect-redaction-5c505a41.patch",
        "classification": "LOCAL satisfiability proof on a throwaway export (not a candidate)",
        "junit": "round6-secret-matrix-proposal-patch-5c505a41.junit.xml",
    },
    {
        "label": "frozen SHA + Round 4 + Round 5 patches — 58 + 10 + 12 gates",
        "sha": "5c505a413de867d485a53ad8d66da5bd097cb9c2 + agent22-minimal-twofile-candidate-e0905fd.patch + agent22-round5-redirect-redaction-on-round4-5c505a41.patch",
        "classification": "LOCAL satisfiability proof on a throwaway export (not a candidate, not CI)",
        "junit": "round6-combined-agent22-gates-5c505a41.junit.xml",
    },
    {
        "label": "same combined tree — shipped approval suite (Fresh-03's 14 modules)",
        "sha": "5c505a41 + both Agent 22 proposal patches",
        "classification": "LOCAL compatibility control (not CI)",
        "junit": "round6-combined-approval-171-5c505a41.junit.xml",
    },
    {
        "label": "PR #62 head — 12 + 10 gates",
        "sha": "81c013cc6d18ae88edec17097fba107dc55cf2d2",
        "classification": "LOCAL pytest on the current candidate-lineage head (no HTTP fix present)",
        "junit": "round6-secret-matrix-pr62-81c013c.junit.xml",
    },
)


def _leaks_from_message(message: str) -> dict | None:
    """Extract the first balanced {...} literal from an assertion message."""
    start = message.find("{")
    while start != -1:
        depth = 0
        for index in range(start, len(message)):
            char = message[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    candidate = message[start : index + 1]
                    try:
                        parsed = ast.literal_eval(candidate)
                    except (ValueError, SyntaxError):
                        break
                    if isinstance(parsed, dict):
                        return parsed
                    break
        start = message.find("{", start + 1)
    return None


def summarize(run: dict, evidence: Path) -> dict:
    root = ET.parse(evidence / run["junit"]).getroot()
    cases = []
    counts = {"collected": 0, "passed": 0, "failed": 0, "error": 0, "skipped": 0, "xfailed": 0}
    for case in root.iter("testcase"):
        counts["collected"] += 1
        node = case.get("name")
        failure = case.find("failure")
        error = case.find("error")
        skipped = case.find("skipped")
        if failure is not None or error is not None:
            element = failure if failure is not None else error
            # pytest truncates the XML `message` attribute; the full assertion
            # text lives in the element body, so parse the concatenation.
            message = ((element.get("message") or "") + "\n" + (element.text or "")).strip()
            verdict = "FAIL"
            counts["failed" if failure is not None else "error"] += 1
        elif skipped is not None:
            message = "SKIPPED — never a pass"
            verdict = "SKIP"
            counts["skipped"] += 1
        else:
            message = ""
            verdict = "PASS"
            counts["passed"] += 1
        cases.append(
            {
                "node_id": node,
                "verdict": verdict,
                "leak_sinks": _leaks_from_message(message) if verdict != "PASS" else None,
                "message": message[:600],
            }
        )
    counts["exit_implied"] = 0 if counts["failed"] == 0 and counts["error"] == 0 else 1
    return {**run, "counts": counts, "cases": cases}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence_dir")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv[1:])
    evidence = Path(args.evidence_dir).resolve()

    payload = {
        "agent": "Agent 22 — HTTP verification validator",
        "issue": 79,
        "round": 6,
        "requirement": "P0 Remove secret material from HTTP error pathways",
        "environment": {
            "python": platform.python_version(),
            "pytest": "9.2.0",
            "platform": platform.platform(),
        },
        "sinks_required": [
            "jsonl",
            "tasks_snapshot",
            "audit_events",
            "scheduler_work",
            "scheduler_events",
            "episodic_memories",
            "reflections",
            "checkpoints",
        ],
        "sinks_extra_watched": ["goal_plans", "beliefs", "events"],
        "runs": [summarize(run, evidence) for run in RUNS],
    }
    out = Path(args.out) if args.out else evidence / "round6-gate-matrix.json"
    out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for run in payload["runs"]:
        print(f"{run['counts']}  {run['label']}")
    print("written:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
