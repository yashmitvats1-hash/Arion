"""Write the strict-xfail registry for the promotion gate.

    .venv/bin/python research/integration/write_promotion_baseline.py            # fresh audit
    .venv/bin/python research/integration/write_promotion_baseline.py --from-result research/results/promotion_audit_baseline_run.json

`tests/test_memory_promotion_contract.py` reads
`research/results/promotion_audit_baseline.json`: every (scope, clause) pair
listed there is a STRICT xfail.  A production fix that makes such a pair pass
turns the suite red (XPASS(strict)) until this file is regenerated - which is
the point: a fixed defect can never sit unnoticed behind an xfail.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "research" / "contracts"))

import promotion_audit as pa  # noqa: E402
import promotion_cases as pc  # noqa: E402


def _summarize(violations: list[dict]) -> dict:
    kinds = sorted({v["kind"] for v in violations})
    reasons = sorted({v.get("reason") for v in violations if v.get("reason")})
    first = violations[0]
    where = f"{first.get('arm')}/phase{first.get('phase')}/cycle{first.get('cycle_index')}"
    return {"kinds": kinds, "reasons": reasons, "count": len(violations),
            "first": {"where": where, "kind": first["kind"],
                      "task_id": first.get("task_id"), "goal": first.get("goal")}}


def build(result: dict, label: str, commit: str) -> dict:
    audit = result["audit"]
    violated: dict[str, dict[str, dict]] = {}
    for cid, case in audit["cases"].items():
        for clause in pa.CASE_CLAUSES:
            rows = [v for v in case["violations"] if v["clause"] == clause]
            if rows:
                violated.setdefault(cid, {})[clause] = _summarize(rows)
    for probe in audit["probes"]["probes"]:
        pid = probe["name"].split()[0]
        for clause in pa.PROBE_CLAUSES + ["K10"]:
            rows = [v for v in audit["probes"]["violations"]
                    if v["clause"] == clause and (v.get("probe") or "").split(" ")[0] == pid]
            if rows:
                violated.setdefault(f"PROBE:{pid}", {})[clause] = _summarize(rows)
    for clause in pa.TREE_CLAUSES:
        rows = [v for v in audit["tree"] if v["clause"] == clause]
        if rows:
            violated.setdefault("TREE", {})[clause] = _summarize(rows)
    controls = [["R03", "C2"], ["R03", "C3"], ["R03", "K1"], ["R08", "C2"], ["R08", "C3"],
                ["R08", "K1"], ["PROBE:P6", "K2"], ["PROBE:P8", "K1"], ["PROBE:P8", "K2"]]
    return {
        "schema": "arion.promotion_audit_baseline/1",
        "tree": {"label": label, "commit": commit},
        "contract_version": audit["clauses"] and "2.2.0",
        "note": "Every (scope, clause) listed here is a strict xfail in "
                "tests/test_memory_promotion_contract.py. Regenerate ONLY after a production "
                "change; an XPASS(strict) failure is the reminder to do so.",
        "violated": violated,
        "clean_controls": [c for c in controls
                           if c[0] not in violated or c[1] not in violated.get(c[0], {})],
        "summary": audit["summary"],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-result", default=None)
    ap.add_argument("--label", default="baseline-8e490ef")
    ap.add_argument("--commit", default=None)
    ap.add_argument("--out", default=str(ROOT / "research" / "results" / "promotion_audit_baseline.json"))
    args = ap.parse_args()
    if args.from_result:
        result = json.loads(Path(args.from_result).read_text())
    else:
        import run_promotion_audit as runner
        import tempfile
        work = Path(tempfile.mkdtemp(prefix="arion-promo-baseline-"))
        result = runner.run_tree(ROOT, [c["id"] for c in pc.CASES],
                                 ["memory_on", "memory_off"], work)
    commit = args.commit or subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                           capture_output=True, text=True).stdout.strip()
    baseline = build(result, args.label, commit)
    Path(args.out).write_text(json.dumps(baseline, indent=1, sort_keys=True))
    pairs = sum(len(v) for v in baseline["violated"].values())
    print(f"wrote {args.out}: {pairs} strict-xfail pairs over "
          f"{len(baseline['violated'])} scopes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
