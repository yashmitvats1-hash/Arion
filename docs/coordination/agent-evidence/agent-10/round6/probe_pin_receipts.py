"""Agent 10 (round 6) - structural check: can the frozen pin represent a
completed-effect receipt at all?

Subject: `5c505a413de867d485a53ad8d66da5bd097cb9c2`.

This is a read-only structural probe, not a behavioural replay test (Agent 25
owns those). It answers one question the P0 rule depends on: is there any
durable type, column or table in `arion/` that can carry "this effect already
completed" across a new plan version?

Run from a clean export:
    PYTHONPATH=/tmp/cand5c python3 probe_pin_receipts.py out.json
"""
from __future__ import annotations

import dataclasses
import inspect
import json
import re
import sys
from pathlib import Path

import arion
from arion.orchestration.engine import ArionEngine
from arion.state.models import PlanStep, Task

TOKENS = ("receipt", "effect_id", "preserved_from", "already_completed",
          "completed_effect", "effect_digest")


def token_scan(root: Path) -> dict:
    hits = {t: [] for t in TOKENS}
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        for token in TOKENS:
            if token in text:
                for i, line in enumerate(text.splitlines(), 1):
                    if token in line:
                        hits[token].append(f"{path.relative_to(root.parent)}:{i}")
    return {k: {"count": len(v), "sites": v[:5]} for k, v in hits.items()}


def storage_tables(root: Path) -> list[str]:
    store = root / "state" / "store.py"
    text = store.read_text(encoding="utf-8", errors="replace")
    return re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", text)


def main(argv: list[str]) -> int:
    root = Path(arion.__file__).resolve().parent
    result = {
        "source_sha": "5c505a413de867d485a53ad8d66da5bd097cb9c2",
        "attestation": {"arion_file": str(arion.__file__),
                        "python": sys.version.split()[0]},
        "planstep_fields": [f.name for f in dataclasses.fields(PlanStep)],
        "task_fields": [f.name for f in dataclasses.fields(Task)],
        "create_task_signature": str(inspect.signature(ArionEngine.create_task)),
        "storage_tables": storage_tables(root),
        "tokens": token_scan(root),
    }
    receipt_fields = [f for f in result["planstep_fields"]
                      if any(t in f for t in TOKENS)]
    receipt_tables = [t for t in result["storage_tables"]
                      if any(k in t for k in ("receipt", "effect"))]
    result["representable"] = {
        "receipt_field_on_step": receipt_fields,
        "receipt_table": receipt_tables,
        "token_sites": sum(v["count"] for v in result["tokens"].values()),
        "verdict": ("no durable completed-effect identity exists"
                    if not receipt_fields and not receipt_tables
                    else "a durable identity may exist; review before porting"),
    }
    out = Path(argv[1]) if len(argv) > 1 else Path("probe_pin_receipts.json")
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: result[k] for k in ("attestation", "representable")},
                     indent=2))
    print("tables:", ", ".join(result["storage_tables"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
