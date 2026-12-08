"""Agent 10 (round 6) - render the replay-preservation challenge table.

    python3 build_challenge_table.py OUT_DIR
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import replay_challenge as rc

HERE = Path(__file__).resolve().parent


def main(argv: list[str]) -> int:
    out_dir = Path(argv[1]).resolve() if len(argv) > 1 else HERE
    out_dir.mkdir(parents=True, exist_ok=True)
    result = rc.evaluate()
    (out_dir / "replay-challenge.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    (out_dir / "replay-challenge.md").write_text(rc.render_markdown(result))
    c = result["counts"]
    print(f"cases={c['cases']} proposed_correct={c['proposed_correct']} "
          f"shortcuts={c['naive_shortcuts']} misleading={c['misleading_observations']} "
          f"accidental_agreements={c['shortcuts_that_hold']}")
    return 0 if c["proposed_correct"] == c["cases"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
