"""Confirm Agent 24's ordered memory-integrity matrix against the Round 6 contract.

Usage:  python crosscheck_a24_matrix.py <memory-integrity-ordered-matrix.json> [out.txt]

The matrix is Agent 24's (PR #40); this script does not re-run it. It checks
the properties Agent 3 must confirm before Agent 6 implements: the order, the
clause coverage, the required dimensions, the controls, and the exact
promotion contract that decides the promotion cluster.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Agent 24's clause token -> the Round 6 clause that decides the row.
CLAUSE_MAP = {
    "MEM-8a": "R6-MEM-2 (write boundary guards every polarity)",
    "MEM-8b": "R6-MEM-2 (fabricated or contradictory episode id is not admitted)",
    "MEM-8c": "R6-MEM-4 (read boundary fails closed)",
    "MEM-8d": "R6-MEM-5 (superseded belief filtered in strategy Rules 2 and 4)",
    "MEM-5e": "R6-MEM-5 (durable per-subject active view, never a retrieval window)",
    "MEM-5d": "R6-MEM-5 (newest evidence decides; a later verified success clears)",
    "MEM-6": "R6-MEM-1 (positive guidance requires an achieved, re-derived episode)",
    "EXEC-3": "R6-MEM-1 (episode verification keeps its correlated audit event ids)",
    "MEM-8": "R6-MEM-6 + R6-MEM-2 + R6-MEM-4 (a pruned episode id orphans no claim)",
    "control": "control (must stay green)",
}

REQUIRED_DIMENSIONS = {
    "positive claim polarity": ("polarity=positive",),
    "negative claim polarity (permission)": ("polarity=permission",),
    "negative claim polarity (failure)": ("polarity=failure",),
    "fabricated episode id": ("fabricated id",),
    "pruned episode id": ("pruned episode ids",),
    "read-time exception fail-closed": ("read-time exception",),
    "superseded filtering, Rule 2": ("Rule 2",),
    "superseded filtering, Rule 4": ("Rule 4",),
    "cross-goal separation": ("cross-goal separation",),
    "supported-denial control": ("provenance=real denial",),
}

FRESH08 = [f"F08-MEM-{i:02d}" for i in range(1, 15)]


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    data = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    rows = data["rows"]
    problems: list[str] = []
    lines: list[str] = []

    if len(rows) != 42:
        problems.append(f"row count {len(rows)} != 42")
    if [r["order"] for r in rows] != list(range(1, len(rows) + 1)):
        problems.append("order is not contiguous 1..N")
    clusters = [r["cluster"][0] for r in rows]
    if clusters != sorted(clusters):
        problems.append("clusters are not monotonic A..F")

    tokens = set()
    for r in rows:
        for t in r["agent3_clause"].split("/"):
            tokens.add(t)
            if t not in CLAUSE_MAP:
                problems.append(f"{r['gate']}: unknown clause token {t!r}")
    lines.append("clause tokens used: " + ", ".join(sorted(tokens)))
    lines.append("")

    cited = {c for r in rows for c in r["fresh08_cases"]}
    missing = [c for c in FRESH08 if c not in cited]
    if missing:
        problems.append(f"Fresh-08 findings absent from the matrix: {missing}")
    lines.append(f"Fresh-08 findings cited: {len([c for c in FRESH08 if c in cited])}/14 "
                 f"(controls cited: {sorted(c for c in cited if 'CTRL' in c)})")

    dims = " || ".join(r["dimension"] for r in rows)
    for name, needles in REQUIRED_DIMENSIONS.items():
        if not any(n in dims for n in needles):
            problems.append(f"dimension absent: {name}")
    lines.append("required dimensions: " + ", ".join(
        f"{name}={'yes' if any(n in dims for n in needles) else 'NO'}"
        for name, needles in REQUIRED_DIMENSIONS.items()))
    lines.append("")

    frozen_failed = [r for r in rows if r["frozen_5c505a4"] == "FAILED"]
    if len(frozen_failed) != 19:
        problems.append(f"frozen FAILED count {len(frozen_failed)} != 19")
    for r in frozen_failed:
        if r["kind"] == "control":
            problems.append(f"{r['gate']}: a control fails on the pin")
    for r in rows:
        if r["kind"] in ("control", "regression_guard") and r["frozen_5c505a4"] != "PASSED":
            problems.append(f"{r['gate']}: control/guard not green on the pin")
        if r["post_remediation_expected"] != "PASS":
            problems.append(f"{r['gate']}: post-remediation expectation is not PASS")
    lines.append(f"frozen 5c505a4: FAILED={len(frozen_failed)} "
                 f"PASSED={sum(1 for r in rows if r['frozen_5c505a4'] == 'PASSED')}; "
                 f"controls/guards={sum(1 for r in rows if r['kind'] in ('control', 'regression_guard'))} "
                 f"all green on the pin")
    lines.append("")

    promotion = [r for r in rows if r["cluster"].startswith("E.")]
    for r in promotion:
        if r["agent3_clause"] not in ("MEM-6", "control"):
            problems.append(f"{r['gate']}: promotion cluster row cites {r['agent3_clause']}")
    lines.append(f"promotion cluster E: {len(promotion)} rows; "
                 f"{sum(1 for r in promotion if r['agent3_clause'] == 'MEM-6')} decided by "
                 f"R6-MEM-1 ({', '.join(r['gate'] for r in promotion if r['agent3_clause'] == 'MEM-6')}), "
                 f"{sum(1 for r in promotion if r['agent3_clause'] == 'control')} control "
                 f"({', '.join(r['gate'] for r in promotion if r['agent3_clause'] == 'control')})")
    lines.append("")

    lines.append("| # | cluster | gate | kind | Agent 24 clause | Round 6 clause | frozen | expected |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in rows:
        mapped = " + ".join(CLAUSE_MAP.get(t, t) for t in r["agent3_clause"].split("/"))
        lines.append(f"| {r['order']} | {r['cluster'][0]} | `{r['gate']}` | {r['kind']} | "
                     f"{r['agent3_clause']} | {mapped} | {r['frozen_5c505a4']} | "
                     f"{r['post_remediation_expected']} |")
    lines.append("")
    lines.append(f"problems: {len(problems)}")
    for p in problems:
        lines.append("  " + p)
    text = "\n".join(lines) + "\n"
    if len(argv) > 2:
        Path(argv[2]).write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
