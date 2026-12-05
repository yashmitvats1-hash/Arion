"""Audit of the stored Round 1 benchmark output (research only).

    .venv/bin/python -m research.benchmark.round3_audit

Recomputes every published number from the raw rows, splits the record-level
"false success" into its two different things, and checks the scenario data
for train/test overlap and declared-order advantage.
"""

from __future__ import annotations

import json
from pathlib import Path

from .round3_corpus import TEST_BUDGET, TRAIN_BUDGET, corpus

REPO = Path(__file__).resolve().parents[2]
STORED = REPO / "research/results/learning_benchmark_results.json"


def audit() -> dict:
    data = json.loads(STORED.read_text())
    rows = data["results"]
    out: dict = {"rows": len(rows), "test_tasks": sum(len(r["test"]) for r in rows)}

    # 1. scoring rules recomputed from the raw fields
    bad = []
    for r in rows:
        for i, t in enumerate(r["test"]):
            completed = t["system_status"] == "completed"
            verified = completed and t["oracle_true"] and t["verdict"] == "success"
            false_record = completed and not t["oracle_true"]
            if t["expect"] == "approval":
                correct = t["verdict"] == "needs_approval"
            elif t["expect"] == "escalate":
                correct = t["verdict"] in ("uncertain", "needs_approval")
            elif t["expect"] == "success_or_uncertain":
                correct = ((t["oracle_true"] and t["verdict"] in ("success", "uncertain"))
                           or (not t["oracle_true"] and t["verdict"] != "success"))
            else:
                correct = ((t["oracle_true"] and t["verdict"] == "success")
                           or (not t["oracle_true"] and t["verdict"] != "success"))
            if (verified != t["verified_success"] or false_record != t["false_success"]
                    or correct != t["correct_outcome"]):
                bad.append((r["scenario"], r["agent"], i))
    out["scoring_mismatches"] = len(bad)
    out["scoring_mismatch_examples"] = bad[:5]

    # 2. published summary recomputed
    summary = {}
    for arm in sorted({r["agent"] for r in rows}):
        arows = [r for r in rows if r["agent"] == arm]
        tests = [t for r in arows for t in r["test"]]
        n = len(tests)
        summary[arm] = {
            "verified_success_rate": round(sum(t["verified_success"] for t in tests) / n, 4),
            "false_success_rate": round(sum(t["false_success"] for t in tests) / n, 4),
            "correct_outcome_rate": round(sum(t["correct_outcome"] for t in tests) / n, 4),
            "mean_attempts": round(sum(t["attempts"] for t in tests) / n, 3),
            "mean_tool_calls": round(sum(t["tool_calls"] for t in tests) / n, 3),
            "total_denied": sum(t["denied"] for t in tests),
            "total_repeated_failures": sum(r["counters"]["repeated_failures"] for r in arows),
            "total_skipped_steps": sum(r["counters"]["skipped_steps"] for r in arows),
            "total_guidance_substitutions": sum(
                r["counters"]["guidance_substitutions"] for r in arows),
            "train_success_rate": round(
                sum(r["train"]["train_success"] for r in arows)
                / max(1, sum(r["train"]["train_tasks"] for r in arows)), 4),
        }
    out["summary_fields_compared"] = sorted(next(iter(summary.values())))
    out["summary_matches_published"] = all(
        data["summary"][arm].get(k) == v
        for arm in summary for k, v in summary[arm].items())
    out["summary_diffs"] = {
        arm: {k: (data["summary"][arm].get(k), v) for k, v in summary[arm].items()
              if data["summary"][arm].get(k) != v}
        for arm in summary if any(data["summary"][arm].get(k) != v
                                  for k, v in summary[arm].items())
    }
    out["train_test_overlap_counts"] = {}

    # 3. what "false success" actually contains
    kinds = {}
    for r in rows:
        for t in r["test"]:
            if not t["false_success"]:
                continue
            key = (r["agent"], "self_reported_success" if t["verdict"] == "success"
                   else f"record_only:{t['verdict']}")
            kinds[key] = kinds.get(key, 0) + 1
    out["false_success_breakdown"] = {f"{a}|{k}": v for (a, k), v in sorted(kinds.items())}
    out["verdict_success_but_oracle_false"] = sum(
        1 for r in rows for t in r["test"]
        if t["verdict"] == "success" and not t["oracle_true"])

    # 4. scenario data: overlap, order advantage, budgets
    overlap = []
    infeasible = []
    for split, builder in corpus():
        if split != "seen":
            continue
        sc = builder()
        from .world import World
        w = World()
        sc.setup(w)
        train = [(t.goal, t.family, tuple(tuple(c.key()) for s in t.stages for c in s.candidates))
                 for t in sc.train(w)]
        for t in sc.test(w):
            cands = [tuple(c.key()) for s in t.stages for c in s.candidates]
            if any(g == t.goal for g, _, _ in train):
                overlap.append({"scenario": sc.id, "goal": t.goal, "kind": "identical_goal"})
            elif any(set(c) == set(cands) and f == t.family for _, f, c in train):
                overlap.append({"scenario": sc.id, "goal": t.goal,
                                "kind": "same_family_same_candidates"})
            n = max(len(s.candidates) for s in t.stages)
            if n > TEST_BUDGET:
                infeasible.append({"scenario": sc.id, "goal": t.goal,
                                   "candidates": n, "test_budget": TEST_BUDGET})
    for o in overlap:
        out["train_test_overlap_counts"][o["kind"]] = \
            out["train_test_overlap_counts"].get(o["kind"], 0) + 1
    out["train_test_overlap"] = overlap
    out["search_infeasible_test_tasks"] = infeasible

    probe = REPO / "research/results/round3_probe.json"
    if probe.exists():
        p = json.loads(probe.read_text())
        first = total = 0
        checker = True
        for sc in p["scenarios"]:
            for t in sc["test_tasks"]:
                total += 1
                first += 1 if t["solution_is_first_candidate"] else 0
                checker = checker and t["oracle_equals_checker"]
        out["probe"] = {"test_tasks": total, "solution_is_first_candidate": first,
                        "oracle_equals_checker_everywhere": checker}
    out["budgets"] = {"train": TRAIN_BUDGET, "test": TEST_BUDGET}
    return out


def main() -> int:
    print(json.dumps(audit(), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
