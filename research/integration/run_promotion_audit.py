"""Round 2.2 promotion audit - cross-tree runner.

    .venv/bin/python research/integration/run_promotion_audit.py                # this tree
    .venv/bin/python research/integration/run_promotion_audit.py --tree /path/to/other/checkout

For every case x arm the runner starts TWO fresh interpreter processes (a
process restart separates them; a hard crash is an expected exit code), then
applies the shared contract (`research/contracts/outcome_contract.py`, which
imports nothing from Arion) to the captured evidence.  The tree under test is
only ever imported inside the child processes, so the oracle is identical for
every tree.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "research" / "contracts"))

import promotion_cases as pc  # noqa: E402

CRASH_CODES = (pc.CRASH_TASK, pc.CRASH_CAPABILITY)


def _child(args: list[str], tree: Path, timeout: float = 180.0) -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(tree)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    started = time.time()
    try:
        proc = subprocess.run([sys.executable, str(HERE / "promotion_cases.py"), *args],
                              cwd=str(tree), env=env, capture_output=True, text=True,
                              timeout=timeout)
        return {"exit_code": proc.returncode, "seconds": round(time.time() - started, 2),
                "stderr_tail": proc.stderr[-1500:]}
    except subprocess.TimeoutExpired as exc:
        return {"exit_code": -999, "seconds": round(time.time() - started, 2),
                "stderr_tail": f"timeout after {timeout}s: {exc}"}


def run_tree(tree: Path, cases: list[str], arms: list[str], work_root: Path,
             keep: bool = False) -> dict:
    import promotion_audit as pa

    facts = _child(["--facts", "--out", str(work_root / "tree_facts.json")], tree)
    facts_data = None
    fp = work_root / "tree_facts.json"
    if fp.exists():
        facts_data = json.loads(fp.read_text())
    runs: list[dict] = []
    for case_id in cases:
        for arm in arms:
            work = work_root / case_id / arm
            work.mkdir(parents=True, exist_ok=True)
            p1 = _child(["--case", case_id, "--arm", arm, "--phase", "1",
                         "--work", str(work), "--out", str(work / "p1.json")], tree)
            p2 = _child(["--case", case_id, "--arm", arm, "--phase", "2",
                         "--work", str(work), "--out", str(work / "p2.json")], tree)
            phases = []
            for phase, meta, name in ((1, p1, "p1.json"), (2, p2, "p2.json")):
                data = None
                path = work / name
                if path.exists():
                    try:
                        data = json.loads(path.read_text())
                    except Exception as exc:
                        meta = {**meta, "stderr_tail": meta["stderr_tail"] + f"\n[unreadable {name}: {exc!r}]"}
                ops = (pc.CASE_BY_ID[case_id]["phase1"] if phase == 1
                       else pc.CASE_BY_ID[case_id]["phase2"])
                # a crash is only reachable in the arms the case names (R14's
                # crash needs memory: without guidance the task never completes)
                expected_crash = any(op.get("crash") for op in ops) and arm in (
                    pc.CASE_BY_ID[case_id].get("crash_arms", ["memory_on", "memory_off"]))
                phases.append({"phase": phase, **meta, "expected_crash": expected_crash,
                               "crashed_as_designed": meta["exit_code"] in CRASH_CODES
                               if expected_crash else None,
                               "data": data})
            runs.append({"case": case_id, "arm": arm, "phases": phases})
    unit = _child(["--unit", "--out", str(work_root / "unit.json")], tree)
    unit_data = None
    if (work_root / "unit.json").exists():
        unit_data = json.loads((work_root / "unit.json").read_text())
    result = {"tree": str(tree), "tree_facts": facts_data, "tree_facts_run": facts,
              "unit_run": unit, "runs": runs, "unit_probes": unit_data}
    result["audit"] = pa.audit_tree(result)
    if not keep:
        shutil.rmtree(work_root, ignore_errors=True)
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", default=str(ROOT))
    ap.add_argument("--cases", default=",".join(c["id"] for c in pc.CASES))
    ap.add_argument("--arms", default="memory_on,memory_off")
    ap.add_argument("--out", default=str(ROOT / "research" / "results" / "promotion_audit.json"))
    ap.add_argument("--work", default=None)
    ap.add_argument("--keep-work", action="store_true")
    ap.add_argument("--label", default=None)
    args = ap.parse_args()

    tree = Path(args.tree).resolve()
    cases = [c for c in args.cases.split(",") if c]
    arms = [a for a in args.arms.split(",") if a]
    work_root = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="arion-promo-"))
    work_root.mkdir(parents=True, exist_ok=True)
    started = time.time()
    result = run_tree(tree, cases, arms, work_root, keep=args.keep_work)
    result["label"] = args.label or tree.name
    result["seconds"] = round(time.time() - started, 1)
    result["cases"] = cases
    result["arms"] = arms
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1, default=str))
    summary = result["audit"]["summary"]
    print(f"tree={result['label']} cases={len(cases)} arms={len(arms)} "
          f"seconds={result['seconds']}")
    print(f"violations={summary['violations_total']} "
          f"cases_with_violations={summary['cases_with_violations']}/{summary['cases_run']}")
    for clause, count in sorted(summary["by_clause"].items()):
        print(f"  {clause:<44} {count}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
