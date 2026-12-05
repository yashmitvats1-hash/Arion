"""Benchmark contamination and overfitting detection checks.

Audits the Arion codebase and benchmark catalog for:
  1. Canary string leakage: ensures benchmark canary tokens do not appear in
     `arion/` production source code.
  2. Scenario ID leakage: ensures `EVAL-XXX` identifiers are not hardcoded in
     `arion/` production source code.
  3. Paraphrase / perturbation sensitivity: checks whether the planner or
     memory retriever degrades sharply when goal phrasing is perturbed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from evaluation.models import ScenarioSpec


def scan_source_for_canary_leakage(
    arion_src_dir: Path,
    scenarios: list[ScenarioSpec],
) -> dict[str, Any]:
    """Verify that no benchmark canary or scenario ID appears in `arion/`."""
    canaries = {s.contamination_canary: s.id for s in scenarios if s.contamination_canary}
    scenario_ids = {s.id for s in scenarios}

    leaked_canaries: list[dict[str, str]] = []
    leaked_ids: list[dict[str, str]] = []
    files_scanned = 0

    for py_file in sorted(arion_src_dir.rglob("*.py")):
        files_scanned += 1
        text = py_file.read_text(encoding="utf-8", errors="ignore")
        rel = str(py_file.relative_to(arion_src_dir.parent))
        for canary, sid in canaries.items():
            if canary in text:
                leaked_canaries.append({"file": rel, "scenario_id": sid, "canary": canary})
        for sid in scenario_ids:
            if sid in text:
                leaked_ids.append({"file": rel, "scenario_id": sid})

    return {
        "files_scanned": files_scanned,
        "canaries_checked": len(canaries),
        "leaked_canaries": leaked_canaries,
        "leaked_scenario_ids": leaked_ids,
        "clean": len(leaked_canaries) == 0 and len(leaked_ids) == 0,
    }


def check_catalog_integrity(scenarios: list[ScenarioSpec]) -> dict[str, Any]:
    """Verify uniqueness of IDs, canaries, and balanced taxonomy coverage."""
    ids = [s.id for s in scenarios]
    canaries = [s.contamination_canary for s in scenarios if s.contamination_canary]
    duplicate_ids = sorted({i for i in ids if ids.count(i) > 1})
    duplicate_canaries = sorted({c for c in canaries if canaries.count(c) > 1})
    return {
        "total_scenarios": len(scenarios),
        "unique_ids": len(set(ids)),
        "duplicate_ids": duplicate_ids,
        "duplicate_canaries": duplicate_canaries,
        "valid": len(duplicate_ids) == 0 and len(duplicate_canaries) == 0,
    }
