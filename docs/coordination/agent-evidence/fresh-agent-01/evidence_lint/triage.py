#!/usr/bin/env python3
"""triage.py — classify the lint's remaining flags on the real corpus.

A lint that reports flags is only useful if someone states, per flag, whether it
is a genuine evidence defect or a heuristic false positive. This script applies
two *mechanical, reproducible* classifications to the flags the linter raised,
so the report's precision figures can be recomputed instead of trusted:

  E007 (gate outcome without exact node id)
    - "mitigated" : an exact `path::test` node id for the same gate token exists
                    elsewhere in the same document, so the document is traceable
                    even though the claim block is not
    - "genuine"   : outcome claim, no node id in the block, no traceable node id
                    for that gate in the document
    - "heuristic-fp": the gate token appears in narrative about the gate's design
                    or history, or the success verb belongs to another subject
                    (classified by requiring an outcome verb within 40 chars of
                     the token AND the block not being a description-only line)

  E009 (skip described as pass)
    - "column-fp" : a table row that reports PASSED and NOT RUN in separate
                    columns (the truthful pattern the rule punishes)
    - "description-fp": "skipped/skip" is part of a test's *name* inside a table
                    cell while the outcome column says PASS
    - "genuine"   : otherwise

Output: CSV on stdout, one row per flag.
"""
from __future__ import annotations

import csv
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evidence_lint as el  # noqa: E402

OUTCOME_NEAR = 40


def doc_text(commit: str, path: str) -> str:
    return el.read_at(commit, path) or ""


def gate_tokens(text: str) -> set[str]:
    return set(el.GATE_ID.findall(text))


def main() -> int:
    manifest = json.loads((HERE / "corpus" / "real-corpus.json").read_text())
    cache: dict[str, str] = {}
    rows = []
    for entry in manifest["documents"]:
        text = doc_text(entry["commit"], entry["path"])
        if not text:
            continue
        cache[entry["path"]] = text
        for claim in el.build_claims(entry["path"], entry["commit"], text):
            for code in claim.codes:
                if code not in ("E007", "E009"):
                    continue
                cls, why = classify(code, claim, cache[entry["path"]])
                rows.append({
                    "doc": entry["path"].split("/")[-1],
                    "line": claim.line_start,
                    "code": code,
                    "verdict": claim.verdict,
                    "class": cls,
                    "reason": why,
                    "snippet": " ".join(claim._text.split())[:180],
                })

    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

    for code in ("E007", "E009"):
        sel = [r for r in rows if r["code"] == code]
        counts: dict[str, int] = {}
        for r in sel:
            counts[r["class"]] = counts.get(r["class"], 0) + 1
        print(f"# {code}: {len(sel)} flags {counts}", file=sys.stderr)
    return 0


def classify(code: str, claim, doc: str) -> tuple[str, str]:
    text = claim._text
    if code == "E009":
        if text.lstrip().startswith("|") and re.search(r"\bPASS", text) and re.search(r"NOT RUN", text):
            return "column-fp", "row reports PASSED and NOT RUN in separate columns"
        if text.lstrip().startswith("|") and re.search(r"\|\s*[^|]*\bskip", text, re.I) \
                and re.search(r"\bPASS", text):
            return "description-fp", "skip word sits in the test-description cell, outcome cell says PASS"
        return "genuine", "skip and pass attributed to the same subject"
    # E007
    toks = gate_tokens(text)
    if toks and all(
            not re.search(r"[\s(]" + re.escape(tok) + r"[\s)]?[^.\n]{0,%d}\b(?:pass|fail|green|skip)" % OUTCOME_NEAR,
                          text, re.I) for tok in toks):
        return "heuristic-fp", "gate token appears without an adjacent outcome assertion"
    for tok in toks:
        if re.search(re.escape(tok) + r"[^\n]{0,120}::[A-Za-z_]|::[A-Za-z_][\w]*[^\n]{0,120}" + re.escape(tok), doc):
            return "mitigated", f"exact node id for {tok} exists elsewhere in the document"
    return "genuine", "outcome assertion for a named gate with no exact node id in the document"


if __name__ == "__main__":
    sys.exit(main())
