"""Run the Arion learning benchmark and write machine-readable results.

Usage (from the repository root):

    .venv/bin/python -m research.benchmark.run_learning_benchmark \
        --workdir research/results/work --out research/results/learning_benchmark_results.json

Optional filters:

    --agents baseline arion proposed
    --scenarios S01 S07
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .harness import run_all


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", default="research/results/work")
    parser.add_argument("--out", default="research/results/learning_benchmark_results.json")
    parser.add_argument("--agents", nargs="*", default=None)
    parser.add_argument("--scenarios", nargs="*", default=None)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    data = run_all(args.workdir, agents=args.agents, scenarios=args.scenarios)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")

    if not args.quiet:
        print(f"wrote {out}")
        print()
        print("AGGREGATE (test phase only)")
        header = f"{'agent':<16}{'verified':>10}{'false_succ':>12}{'correct':>9}" \
                 f"{'attempts':>10}{'toolcalls':>11}{'denied':>8}{'repeat':>8}{'skipped':>9}"
        print(header)
        for name, s in data["summary"].items():
            print(f"{name:<16}{s['verified_success_rate']:>10.3f}"
                  f"{s['false_success_rate']:>12.3f}{s['correct_outcome_rate']:>9.3f}"
                  f"{s['mean_attempts']:>10.2f}{s['mean_tool_calls']:>11.2f}"
                  f"{s['total_denied']:>8}{s['total_repeated_failures']:>8}"
                  f"{s['total_skipped_steps']:>9}")
        print()
        print("PER SCENARIO (verified/false-success/correct of N test tasks)")
        for row in data["per_scenario"]:
            cells = []
            for agent, cell in row.items():
                if agent == "scenario":
                    continue
                cells.append(f"{agent}={cell['verified']}/{cell['false_success']}/"
                             f"{cell['correct']}/{cell['tasks']} a{cell['attempts']}")
            print(f"  {row['scenario']}: " + "  ".join(cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())
