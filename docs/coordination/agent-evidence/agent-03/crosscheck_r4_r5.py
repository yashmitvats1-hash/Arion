"""Cross-check: Round 5 task/goal model against the committed Round 4 table.

Reads section 14.1 of the published Round 4 report at its own commit and
re-derives every row with ``contract_model_r5.task_verdict`` /
``goal_after``. The Round 4 table assumes the goal postcondition is
``satisfied`` and the replan budget is unspent; the model is called with
exactly those inputs. Any difference is printed and makes the exit code 1.

Usage:  python crosscheck_r4_r5.py <report.md> <output.txt>
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("contract_model_r5", HERE / "contract_model_r5.py")
m = importlib.util.module_from_spec(_spec)
sys.modules["contract_model_r5"] = m
_spec.loader.exec_module(m)

# The Round 4 vocabulary -> the Round 5 model's episode value.
EPISODE = {"-": None, "completed": "completed", "failed": "failed", "denied": "denied"}
GOAL_STATE = {"active": "active", "blocked": "blocked", "completed": "completed"}

# Section 3.5 of the Issue #61 addendum (commit 468c825), transcribed by hand.
# ``goal`` is (state, blocker) with the postcondition satisfied and the replan
# budget unspent; ``cancel`` is the addendum's ``expire_approvals`` marker.
# An awaiting step is written ``not_run`` in that table and ``awaiting`` here.
ADDENDUM_ROWS = [
    ("required succeeded + optional denied", [("r", "succeeded"), ("o", "denied")],
     "achieved", "completed", "completed", ("completed", None), []),
    ("required succeeded + optional awaiting", [("r", "succeeded"), ("o", "awaiting")],
     "unverified", "awaiting_approval", None, ("blocked", "approval_pending"), []),
    ("required succeeded + required awaiting", [("r", "succeeded"), ("r", "awaiting")],
     "unverified", "awaiting_approval", None, ("blocked", "approval_pending"), []),
    ("required denied", [("r", "denied")],
     "not_achieved", "failed", "denied", ("blocked", "authorization_denied"), []),
    ("required denied + optional awaiting", [("r", "denied"), ("o", "awaiting")],
     "not_achieved", "failed", "denied", ("blocked", "authorization_denied"), [1]),
    ("required denied + required in doubt", [("r", "denied"), ("r", "in_doubt")],
     "in_doubt", "failed", "failed", ("blocked", "recovery_required"), []),
    ("required succeeded + optional in doubt", [("r", "succeeded"), ("o", "in_doubt")],
     "achieved", "fenced", None, ("blocked", "recovery_required"), []),
    ("required failed + optional in doubt", [("r", "failed"), ("o", "in_doubt")],
     "not_achieved", "failed", "failed", ("blocked", "recovery_required"), []),
    ("required succeeded + optional conflict", [("r", "succeeded"), ("o", "unverifiable")],
     "achieved", "completed", "completed", ("completed", None), []),
    ("no required work + optional awaiting", [("o", "awaiting")],
     "not_achieved", "failed", "failed", ("active", None), [0]),
]


def parse_rows(text: str) -> list[dict]:
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("| required | optional | step outcomes |"))
    rows = []
    for line in lines[start + 2:]:
        if not line.startswith("| "):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 10:
            continue
        required, optional, outcomes, achievement, status, event, next_action, goal, blocker, episode = cells[:10]
        steps = []
        if outcomes != "-":
            for item in outcomes.split(", "):
                index, state = item.split(":")
                steps.append({"required": int(index) < 100, "state": state})
        rows.append({"required": required, "optional": optional, "outcomes": outcomes, "steps": steps,
                     "achievement": achievement, "status": status, "event": event,
                     "next_action": next_action, "goal": goal, "blocker": blocker, "episode": episode})
    return rows


def main(argv: list[str]) -> int:
    report = Path(argv[1])
    out = Path(argv[2]) if len(argv) > 2 else None
    rows = parse_rows(report.read_text(encoding="utf-8"))
    mismatches: list[str] = []
    checked = 0
    for r in rows:
        v = m.task_verdict(r["steps"])
        g = m.goal_after(v, call="first", budget_used=1, postcondition="satisfied")
        model = {"achievement": v["achievement"], "status": v["status"], "goal": g["status"],
                 "blocker": g["blocker"], "episode": v["episode"]}
        published = {"achievement": r["achievement"], "status": r["status"],
                     "goal": GOAL_STATE.get(r["goal"], r["goal"]),
                     "blocker": None if r["blocker"] == "-" else r["blocker"],
                     "episode": EPISODE.get(r["episode"], r["episode"])}
        checked += 1
        for key in model:
            if model[key] != published[key]:
                mismatches.append(f"{r['required']} | {r['optional']} | {r['outcomes']} | {key}: "
                                  f"report={published[key]!r} model={model[key]!r}")
    addendum_checked = 0
    for label, steps, achievement, status, episode, goal, cancel in ADDENDUM_ROWS:
        v = m.task_verdict([{"required": k == "r", "state": st} for k, st in steps])
        g = m.goal_after(v, call="first", budget_used=1, postcondition="satisfied")
        model = {"achievement": v["achievement"], "status": v["status"], "episode": v["episode"],
                 "goal": (g["status"], g["blocker"]), "cancel": v["cancel_approvals"]}
        published = {"achievement": achievement, "status": status, "episode": episode,
                     "goal": goal, "cancel": cancel}
        addendum_checked += 1
        for key in model:
            if model[key] != published[key]:
                mismatches.append(f"addendum 3.5 | {label} | {key}: "
                                  f"report={published[key]!r} model={model[key]!r}")
    lines = [f"rows parsed from {report.name} section 14.1: {len(rows)}",
             f"rows compared: {checked}",
             f"addendum 3.5 rows compared: {addendum_checked}",
             f"mismatches: {len(mismatches)}"]
    lines += ["  " + x for x in mismatches]
    text = "\n".join(lines) + "\n"
    print(text, end="")
    if out:
        out.write_text(text, encoding="utf-8")
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
