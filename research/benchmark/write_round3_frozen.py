"""Write (and verify) the frozen Round 3 corpus files (research only).

    .venv/bin/python -m research.benchmark.write_round3_frozen            # write
    .venv/bin/python -m research.benchmark.write_round3_frozen --check F  # verify F

`frozen/round3_corpus.json`      scenario definitions, declared candidate order,
                                 agent-free ground truth, source hashes and the
                                 expected seed-0 result of every arm on every
                                 test task.
`frozen/round3_relevant_items.json`  the memory items that bear on each test
                                 decision, with their ids and content
                                 signatures, for the seed-0 run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from .round3_corpus import TEST_BUDGET, TRAIN_BUDGET, corpus

REPO = Path(__file__).resolve().parents[2]
FROZEN = REPO / "research/benchmark/frozen"
SOURCES = [
    "research/benchmark/scenarios.py", "research/benchmark/round3_corpus.py",
    "research/benchmark/world.py", "research/benchmark/agents.py",
    "research/benchmark/knowledge.py", "research/benchmark/harness.py",
    "research/benchmark/round3_arms.py", "research/benchmark/run_round3.py",
    "research/contracts/outcome_contract.py",
]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _expected(rec: dict) -> dict:
    return {
        "train": rec["train"],
        "counters": rec["counters"],
        "episodes": rec["memory"].get("episodes"),
        "false_positive_lessons": rec["false_positive_lessons"],
        "process_restart": rec.get("process_restart", False),
        "test": [{
            "goal": t["goal"], "oracle_true": t["oracle_true"],
            "system_status": t["system_status"], "verdict": t["verdict"],
            "attempts": t["attempts"], "tool_calls": t["tool_calls"],
            "denied": t["denied"], "verified_success": t["verified_success"],
            "false_success": t["false_success"],
            "false_success_strict": t["false_success_strict"],
            "false_completion": t["false_completion"],
            "correct_outcome": t["correct_outcome"],
            "chosen": [list(c) for c in t["chosen"]],
        } for t in rec["test"]],
    }


def build(results_path: Path, probe_path: Path) -> tuple[dict, dict]:
    payload = json.loads(results_path.read_text())
    probe = json.loads(probe_path.read_text())
    pindex = {sc["scenario"]: sc for sc in probe["scenarios"]}
    scenarios = []
    for split, builder in corpus():
        sc = builder()
        from .world import World
        w = World()
        sc.setup(w)
        train = [{"goal": t.goal, "family": t.family, "context": dict(t.context),
                  "stages": [{"name": s.name,
                              "candidates": [list(c.key()) for c in s.candidates]}
                             for s in t.stages]}
                 for t in sc.train(w)]
        p = pindex.get(sc.id, {"test_tasks": []})
        tests = []
        for t, pt in zip(sc.test(w), p["test_tasks"]):
            tests.append({
                "goal": t.goal, "family": t.family, "context": dict(t.context),
                "expect": t.expect,
                "stages": [{"name": s.name,
                            "candidates": [list(c.key()) for c in s.candidates]}
                           for s in t.stages],
                "ground_truth": pt,
            })
        scenarios.append({
            "id": sc.id, "split": split, "category": sc.category, "title": sc.title,
            "notes": sc.notes, "actions": list(sc.actions),
            "mutating": list(sc.mutating), "denied_targets": list(sc.denied_targets),
            "restart_before_test": sc.restart_before_test,
            "crash_before_test": sc.crash_before_test,
            "seed_memory": sc.seed_memory is not None,
            "seed_knowledge": sc.seed_knowledge is not None,
            "train": train, "test": tests,
        })
    expected = {}
    relevant = {}
    for rec in payload["results"]:
        if rec["seed"] != 0:
            continue
        expected[f"{rec['scenario']}|{rec['agent']}"] = _expected(rec)
        items = []
        for t in rec["test"]:
            rt = t.get("retrieval") or {}
            snap = {e["episode_id"]: e for e in (t.get("snapshot") or [])}
            items.append({
                "goal": t["goal"],
                "retrieved": rt.get("retrieved"),
                "evaluated": rt.get("evaluated"),
                "applied": rt.get("applied"),
                "relevant": rt.get("relevant"),
                "n_relevant": rt.get("n_relevant"),
                "precision": rt.get("precision"), "recall": rt.get("recall"),
                "contamination": rt.get("contamination"),
                "applied_precision": rt.get("applied_precision"),
                "applied_recall": rt.get("applied_recall"),
                "applied_contamination": rt.get("applied_contamination"),
                "signatures": {eid: {
                    "goal": snap[eid]["goal"], "outcome": snap[eid]["outcome"],
                    "family": snap[eid]["family"], "context": snap[eid]["context"],
                    "steps": snap[eid]["steps"],
                } for eid in (rt.get("relevant") or {}).values()
                   for eid in eid if eid in snap},
            })
        relevant[f"{rec['scenario']}|{rec['agent']}"] = items
    corpus_file = {
        "schema": 1,
        "description": "Frozen Round 3 learning-benchmark corpus (27 seen + 9 held out).",
        "budgets": {"train": TRAIN_BUDGET, "test": TEST_BUDGET},
        "arms": payload["config"]["arms"],
        "source_sha256": {s: _sha(REPO / s) for s in SOURCES},
        "scenarios": scenarios,
        "expected_seed0": expected,
    }
    return corpus_file, {"schema": 1, "seed": 0, "items": relevant}


def check(results_path: Path, frozen_path: Path) -> dict:
    payload = json.loads(results_path.read_text())
    frozen = json.loads(frozen_path.read_text())
    bad = []
    checked = 0
    for rec in payload["results"]:
        if rec["seed"] != 0:
            continue
        key = f"{rec['scenario']}|{rec['agent']}"
        want = frozen["expected_seed0"].get(key)
        if want is None:
            continue
        checked += 1
        got = _expected(rec)
        if got != want:
            diffs = [k for k in want if got.get(k) != want[k]]
            bad.append({"key": key, "diffs": diffs})
    return {"rows_checked": checked, "rows_mismatched": len(bad), "details": bad[:20]}


def slim(results_path: Path, out_path: Path) -> dict:
    """Commit-sized view of a full run: every number, no step traces."""
    payload = json.loads(results_path.read_text())
    rows = []
    for rec in payload["results"]:
        tests = []
        for t in rec["test"]:
            keep = {k: v for k, v in t.items()
                    if k not in ("attempt_detail", "snapshot")}
            if rec["seed"] != 0 and keep.get("retrieval"):
                keep["retrieval"] = {k: v for k, v in keep["retrieval"].items()
                                     if k in ("precision", "recall", "contamination",
                                              "n_relevant")}
            tests.append(keep)
        rows.append({k: v for k, v in rec.items() if k not in ("test", "train_rows")}
                    | {"test": tests})
    out = {k: v for k, v in payload.items() if k != "results"} | {"results": rows}
    out_path.write_text(json.dumps(out, separators=(",", ":")))
    return {"bytes": out_path.stat().st_size, "records": len(rows)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results",
                    default=str(REPO / "research/results/round3_learning_benchmark.json"))
    ap.add_argument("--probe", default=str(REPO / "research/results/round3_probe.json"))
    ap.add_argument("--check", default="")
    ap.add_argument("--slim", default="")
    args = ap.parse_args()
    if args.slim:
        print(json.dumps(slim(Path(args.results), Path(args.slim))))
        return 0
    if args.check:
        print(json.dumps(check(Path(args.results), Path(args.check)), indent=1))
        return 0
    FROZEN.mkdir(parents=True, exist_ok=True)
    corpus_file, relevant = build(Path(args.results), Path(args.probe))
    (FROZEN / "round3_corpus.json").write_text(json.dumps(corpus_file, indent=1))
    (FROZEN / "round3_relevant_items.json").write_text(json.dumps(relevant, indent=1))
    for name in ("round3_corpus.json", "round3_relevant_items.json"):
        p = FROZEN / name
        print(f"{p.relative_to(REPO)} {p.stat().st_size} bytes sha256={_sha(p)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
