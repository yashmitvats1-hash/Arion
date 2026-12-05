"""Markdown tables for ROUND_3_LEARNING_BENCHMARK.md (research only).

    .venv/bin/python -m research.benchmark.round3_report_tables > /tmp/r3tables.md
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ARMS = ["no_memory", "arion_memory", "arion_harness", "validated_knowledge",
        "corrected", "corrected_strict", "corrected_faithful"]


def main() -> int:
    d = json.loads((REPO / "research/results/round3_learning_benchmark.json").read_text())
    res = d["results"]
    scen: dict = {}
    for r in res:
        scen.setdefault(r["scenario"], {"split": r["split"], "category": r["category"]})

    def agg(sid, arm, fn):
        vals = [fn(r) for r in res if r["scenario"] == sid and r["agent"] == arm]
        return sum(vals) / len(vals)

    def cell(sid, arm):
        v = agg(sid, arm, lambda r: sum(t["verified_success"] for t in r["test"]))
        f = agg(sid, arm, lambda r: sum(t["false_success"] for t in r["test"]))
        n = agg(sid, arm, lambda r: len(r["test"]))
        a = agg(sid, arm, lambda r: sum(t["attempts"] for t in r["test"]))
        return f"{v:.1f}/{f:.1f}/{n:.0f} ({a:.1f})"

    for split, tag in (("held_out", "T_HELD"), ("seen", "T_SEEN")):
        print(f"<!-- {tag} -->")
        print("| scenario | category | " + " | ".join(ARMS) + " |")
        print("|---|---|" + "---|" * len(ARMS))
        for sid, meta in scen.items():
            if meta["split"] != split:
                continue
            print(f"| {sid} | `{meta['category']}` | "
                  + " | ".join(cell(sid, a) for a in ARMS) + " |")
        print()

    print("<!-- T_ERR -->")
    print("| scenario | arion_memory | arion_harness | corrected | corrected_strict | corrected_faithful |")
    print("|---|---|---|---|---|---|")
    for sid in scen:
        row = []
        for a in ("arion_memory", "arion_harness", "corrected", "corrected_strict",
                  "corrected_faithful"):
            def s(key):
                return sum(t["error_modes"][key] for r in res
                           if r["scenario"] == sid and r["agent"] == a for t in r["test"])
            sk = sum(r["counters"]["skipped_steps"] for r in res
                     if r["scenario"] == sid and r["agent"] == a)
            row.append(f"{s('incorrect_avoidance')}/{s('incorrect_preference')}/"
                       f"{s('stale_context_use')}/{sk}")
        print(f"| {sid} | " + " | ".join(row) + " |")
    print()

    def am(split, arm, key):
        a = d["summary"][split][arm]["across_seeds"].get(key)
        return a["mean"] if a and a["mean"] is not None else None

    def fmt(v, nd=3):
        return "-" if v is None else f"{v:.{nd}f}"

    print("<!-- T_AGG -->")
    cols = [("verified_success_rate", "verified"), ("false_success_rate", "record false success"),
            ("false_success_strict_rate", "self-reported false success"),
            ("correct_outcome_rate", "correct outcome"), ("mean_attempts", "attempts"),
            ("mean_tool_calls", "tool calls"), ("first_choice_accuracy", "first choice correct"),
            ("mean_latency_ms", "latency ms")]
    for split in ("held_out", "seen", "all"):
        n_tasks = sum(len(r["test"]) for r in res
                      if (split == "all" or r["split"] == split)
                      and r["agent"] == "no_memory" and r["seed"] == 0)
        print(f"\n**{split}** ({n_tasks} test tasks per seed, mean of 5 seeds)\n")
        print("| arm | " + " | ".join(c[1] for c in cols) + " |")
        print("|---|" + "---|" * len(cols))
        for arm in ARMS:
            print(f"| `{arm}` | " + " | ".join(
                fmt(am(split, arm, k), 1 if k == "mean_latency_ms" else 3) for k, _ in cols) + " |")
    print()

    print("<!-- T_RET -->")
    cols = [("precision", "retrieved P"), ("recall", "retrieved R"),
            ("contamination", "retrieved C"), ("applied_precision", "applied P"),
            ("applied_recall", "applied R"), ("applied_contamination", "applied C"),
            ("false_positive_lessons", "false-positive lessons"),
            ("duplicate_lesson_records", "duplicate lessons"),
            ("skipped_steps", "skipped steps")]
    print("| split | arm | " + " | ".join(c[1] for c in cols) + " |")
    print("|---|---|" + "---|" * len(cols))
    for split in ("held_out", "seen"):
        for arm in ARMS:
            if arm == "no_memory":
                continue
            print(f"| {split} | `{arm}` | " + " | ".join(
                fmt(am(split, arm, k), 1 if k in ("false_positive_lessons",
                                                  "duplicate_lesson_records",
                                                  "skipped_steps") else 3)
                for k, _ in cols) + " |")
    print()

    print("<!-- T_SEED -->")
    print("| arm | seed 0 | seed 1 | seed 2 | seed 3 | seed 4 | mean | sd |")
    print("|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        ps = d["summary"]["all"][arm]["per_seed"]
        vals = [ps[str(s)]["verified_success_rate"] for s in range(5)]
        a = d["summary"]["all"][arm]["across_seeds"]["verified_success_rate"]
        print(f"| `{arm}` | " + " | ".join(f"{v:.3f}" for v in vals)
              + f" | {a['mean']:.3f} | {a['sd']:.3f} |")
    print()

    print("<!-- T_BOOT -->")
    print("| split | metric | A − B | mean diff per scenario | 95 % CI | better/worse/same |")
    print("|---|---|---|---|---|---|")
    for b in d["bootstrap"]:
        print(f"| {b['split']} | {b['metric']} | `{b['arm_a']}` − `{b['arm_b']}` | "
              f"{b['mean_diff']:+.3f} | [{b['ci95'][0]:+.3f}, {b['ci95'][1]:+.3f}] | "
              f"{b['better']}/{b['worse']}/{b['same']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
