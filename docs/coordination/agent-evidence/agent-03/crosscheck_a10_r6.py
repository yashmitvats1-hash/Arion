"""Cross-check: Agent 10's round-6 challenge timelines against the Round 6 model.

Usage:  python crosscheck_a10_r6.py <agent-10 replay_challenge.py> [out.txt]

The challenge module is imported from the path given on the command line (it
lives on Agent 10's branch, not in this tree). Every one of its 17 timelines is
translated into Round 6 facts and decided by ``contract_model_r6``. The exit
code is 0 when every timeline agrees except the documented ruling(s) in
``DOCUMENTED_RULINGS``; 1 otherwise.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import contract_model_r6 as m  # noqa: E402

# The rulings Agent 3 published after the challenge: case id -> reason.
DOCUMENTED_RULINGS = {
    "C07b": "a mutating action is never re-dispatched after an unknown outcome, "
            "however idempotent and retry-safe it declares itself to be. The pin's own "
            "test states the rule: tests/test_mutation_crash_integrity.py::"
            "test_retry_safe_mutation_is_not_replayed_after_crash (R3-G06 / R22-C08): "
            "'A mutation is not effect-free - however retry-safe and idempotent it is - "
            "so an interrupted retry-safe mutation is fenced in doubt: never replayed, "
            "never reported as success, and only an explicit acknowledgement lets a "
            "fresh, freshly authorized task apply it.' The module docstring line 16 "
            "('retry-safe mutations still replay after a crash') is stale against that "
            "test. Effect-free declared actions are re-dispatched "
            "(tests/test_round3_release_gates.py::"
            "test_c08_interrupted_retry_safe_step_is_re_executed_and_verified)",
}


def load(path: Path):
    spec = importlib.util.spec_from_file_location("agent10_replay_challenge", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["agent10_replay_challenge"] = mod
    spec.loader.exec_module(mod)
    return mod


def to_attempt(r) -> dict:
    return {"goal_id": r.goal_id, "capability": r.capability, "action": r.action,
            "digest": r.params_digest, "occurrence": r.occurrence, "status": r.status,
            "task_id": r.task_id, "plan_version": r.plan_version, "attempt": r.attempt,
            "index": r.index, "acked_by": None, "dispatched": True,
            "outcome": "verified" if r.status == "verified" else "interrupted"}


def to_step(s) -> dict:
    mutating = s.capability in ("filesystem.append", "filesystem.write")
    if not mutating:
        spec = m.READ
    elif s.replay_safe:
        spec = m.MUT_REP       # "declared idempotent and retry-safe"
    else:
        spec = m.MUT
    return {"goal_id": s.goal_id, "capability": s.capability, "action": s.action,
            "digest": s.params_digest, "occurrence": s.occurrence, "spec": spec,
            "required": s.required, "index": s.index, "text": s.text,
            "resource": s.resource, "approval": s.approval,
            "plan_version": s.plan_version}


def decide_case(c: dict) -> str:
    attempts = [to_attempt(r) for r in c["receipts"]]
    kind = c["kind"]
    if kind == "step":
        s = to_step(c["step"])
        open_intents = ()
        if c["journal_open"]:
            open_intents = (m.identity(s["goal_id"], s["capability"], s["action"],
                                       s["digest"], s["occurrence"]),)
        return m.decide(s, attempts, open_intents=open_intents)["decision"]
    if kind in ("completion", "predicate_only"):
        steps = c["step"] if kind == "completion" else [c["step"]]
        rows = []
        for st in steps:
            d = m.decide(to_step(st), attempts)
            rows.append({"required": st.required,
                         "state": "succeeded" if d["decision"] in ("preserve", "dispatch")
                         else "in_doubt",
                         "provenance": "preserved" if d["decision"] == "preserve"
                         else "executed"})
        v = m.task_verdict_r6(rows)
        g = m.goal_after_r6(v, postcondition="satisfied")
        if v["status"] == "completed" and g["status"] == "completed":
            return "achieved" if kind == "completion" else "complete"
        return f"{v['status']}_{v['reason']}"
    if kind == "goal":
        # the replan keeps one fresh effect-free step and omits the receipted one
        fresh = m.S(cap="filesystem.read", act="read", digest=m.D_READ, spec=m.READ,
                    text="read b", resource="b.txt")
        rows = [{"required": True, "state": "succeeded", "provenance": "executed"}]
        v = m.task_verdict_r6(rows)
        pc = c["step"].get("postcondition", "unknown")
        g = m.goal_after_r6(v, postcondition=pc, omitted_receipts=len(attempts))
        return "complete" if g["status"] == "completed" else "verify_postcondition"
    raise ValueError(f"unknown kind {kind!r}")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    a10 = load(Path(argv[1]))
    lines = []
    agree = disagree = 0
    for c in a10.CASES:
        got = decide_case(c)
        ok = got == c["expected"]
        agree += ok
        disagree += (not ok)
        lines.append(f"{c['id']:<5} a10_required={c['expected']:<20} r6={got:<20} "
                     f"{'AGREE' if ok else 'DIFFER'}  {c['name']}")
    lines.append("")
    lines.append(f"timelines={len(a10.CASES)} agree={agree} differ={disagree}")
    for c in a10.CASES:
        if decide_case(c) != c["expected"]:
            if c["id"] not in DOCUMENTED_RULINGS:
                lines.append(f"UNDOCUMENTED DIFFERENCE: {c['id']}")
            else:
                lines.append(f"documented ruling {c['id']}: {DOCUMENTED_RULINGS[c['id']]}")
    undocumented = [c["id"] for c in a10.CASES
                    if decide_case(c) != c["expected"] and c["id"] not in DOCUMENTED_RULINGS]
    text = "\n".join(lines) + "\n"
    if len(argv) > 2:
        Path(argv[2]).write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 1 if undocumented else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
