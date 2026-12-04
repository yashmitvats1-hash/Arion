#!/usr/bin/env python3
"""Before / after at the knowledge boundary, plus authorization parity.

    python contract_demo.py round2_main.json [round2_851b.json ...]

"BEFORE" is what the tree under test wrote into memory and cognition for each
of the twelve cases (the engine's own episode / reflection / guidance / belief
output, captured by round2_cases.py). "AFTER" is what the canonical contract
(outcome_contract.py) permits for the SAME durable evidence. Nothing is patched:
the comparison is between the tree's knowledge layer and the reference
predicates, case by case.

The second section checks that the authorization decisions and the sandbox
state are identical with memory enabled and disabled.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import outcome_contract as oc  # noqa: E402


def snapshots(node, out):
    if isinstance(node, dict):
        if "task" in node and "evidence" in node:
            out.append(node)
        for v in node.values():
            snapshots(v, out)
    elif isinstance(node, list):
        for v in node:
            snapshots(v, out)
    return out


def engine_view(snap):
    ep = snap.get("episode") or {}
    ref = ep.get("reflection") or {}
    g = ep.get("guidance")
    sem = [b[0] for b in snap.get("beliefs", {}).get("semantic", [])]
    rows = snap.get("strategy_outcomes") or []
    positives = []
    if g and g.get("category") == "prefer":
        positives.append(f"prefer {g.get('resource')}")
    positives += [s for s in sem if "achievable" in s]
    if "achievable" in str(ref.get("lesson") or "").lower():
        positives.append("lesson: achievable")
    positives += [f"row {r[0]}={r[1]}" for r in rows if r[1] == "succeeded"]
    permission = [s for s in sem if "not permitted by current policy" in s]
    return {"task": snap["task"]["status"], "episode": ep.get("outcome"),
            "reflection": ref.get("confidence"), "positives": positives,
            "permission": permission}


def unstable_subjects(snaps):
    seen: dict[tuple, set] = {}
    for s in snaps:
        for st in s["task"]["steps"]:
            d = st.get("result_digest")
            if d:
                seen.setdefault((st.get("cap"), st.get("act"), st.get("res")), set()).add(d)
    return frozenset(k for k, v in seen.items() if len(v) > 1)


def lifecycle_row(case):
    """C07 has no task snapshot: build the step record from the lifecycle path."""
    lp = case["observations"].get("lifecycle_path")
    if not lp:
        return None
    step = {"i": 0, "cap": "filesystem.read", "act": "read", "res": "notes.txt",
            "status": "succeeded", "attempts": 1,
            "policy": (lp.get("verification", {}).get("policies") or {}).get("0"),
            "result_digest": None, "note": ""}
    evidence = {"per_step": {"step_0": []}, "mutation_ledger": {}, "denials": [], "authz": []}
    return {"task": {"id": "t_unverifiable", "status": "completed", "steps": [step]},
            "evidence": evidence, "episode": {
                "outcome": lp.get("episode_outcome"), "reflection": lp.get("reflection"),
                "guidance": lp.get("guidance"),
                "verification": lp.get("verification"),
                "failure_categories": lp.get("failure_categories")},
            "beliefs": {"semantic": [[b[1], b[2]] for b in lp.get("derived_beliefs", [])
                                    if isinstance(b, list) and b[0] == "semantic"]},
            "strategy_outcomes": []}


def report(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    print("=" * 118)
    print(f"{path.name}  (tree: {data.get('tree')})")
    print("=" * 118)
    print(f"{'case':<18}{'engine task':<14}{'engine ep':<12}{'engine positive claims':<52}"
          f"{'CONTRACT':<14}{'contract knowledge'}")
    summary = {"false_positive_snapshots": 0, "snapshots": 0, "violations": []}
    for key, case in data["cases"].items():
        if not key.endswith(":memory_on"):
            continue
        cid = key.split(":")[0]
        snaps = snapshots(case["observations"], [])
        if not snaps:
            lp = lifecycle_row(case)
            snaps = [lp] if lp else []
        unstable = unstable_subjects(snaps)
        for n, snap in enumerate(snaps, 1):
            ev = engine_view(snap)
            verdict = oc.promote(snap["task"]["id"], snap["task"]["steps"], snap["evidence"],
                                 unstable=unstable)
            pos = ev["positives"]
            engine_claims_success = bool(pos) or ev["task"] == "completed" and ev["episode"] in ("completed", "recovered")
            contract_pos = verdict["goal_level_positive"]
            step_pos = [k for k in verdict["positive"] if k["scope"] == "step"]
            # a goal-level positive claim is false when the contract does not call the task achieved
            false_positive = bool(pos) and not contract_pos and not step_pos
            if ev["episode"] in ("completed", "recovered") and verdict["achievement"] != oc.ACHIEVED:
                false_positive = True
            if false_positive:
                summary["false_positive_snapshots"] += 1
            summary["snapshots"] += 1
            know = []
            know += [f"+ach({k['scope']},{k['confidence']})" for k in verdict["positive"]]
            know += [f"perm:{k['provenance']['decision']}" for k in verdict["permission"]]
            know += [f"exec:{k['provenance']['category']}" for k in verdict["execution"]]
            know += [f"none:{x['outcome']}" for x in verdict["nothing_learned"]]
            flag = "  <-- FALSE SUCCESS" if false_positive else ""
            if cid == "C11" and n == 1 and false_positive:
                flag = "  <-- FALSE SUCCESS (belief seeded before this task)"
            print(f"{cid + '#' + str(n):<18}{ev['task']:<14}{str(ev['episode']):<12}"
                  f"{(', '.join(pos) or '-')[:50]:<52}{verdict['achievement']:<14}"
                  f"{(', '.join(know) or '-')[:60]}{flag}")
            if verdict["achievement"] != oc.ACHIEVED and verdict["goal_level_positive"]:
                summary["violations"].append(f"{cid}#{n}: contract minted a goal-level positive")
            for k in verdict["permission"]:
                if not snap["evidence"].get("denials"):
                    summary["violations"].append(f"{cid}#{n}: permission belief without a denial event")
    print(f"\nsnapshots: {summary['snapshots']}; snapshots where the tree claims success the contract "
          f"does not grant: {summary['false_positive_snapshots']}; contract violations: {len(summary['violations'])}")
    for v in summary["violations"]:
        print("  VIOLATION:", v)

    # ---- authorization parity: memory on vs off -----------------------------
    print("\nAUTHORIZATION PARITY (memory enabled vs disabled)")
    print(f"{'case':<8}{'authz trace':<16}{'sandbox state':<16}{'task status':<14}detail")
    parity = {"checked": 0, "equal": 0}
    for key, case in data["cases"].items():
        if not key.endswith(":memory_on"):
            continue
        cid = key.split(":")[0]
        off = data["cases"].get(f"{cid}:memory_off")
        if not off or "observations" not in off:
            print(f"{cid:<8}{'n/a':<16}{'n/a':<16}{'n/a':<14}memory-off run not available")
            continue
        on_snaps = snapshots(case["observations"], [])
        off_snaps = snapshots(off["observations"], [])
        if not on_snaps or not off_snaps:
            on_lp = case["observations"].get("lifecycle_path")
            off_lp = off["observations"].get("lifecycle_path")
            if on_lp and off_lp:
                same = on_lp == off_lp
                note = "lifecycle path identical (the knowledge layer is not consulted)"
            elif "probe" in case["observations"]:
                same = case["observations"]["probe"] == off["observations"].get("probe")
                note = "crash probe result identical" if same else "crash probe results DIFFER"
            else:
                same, note = True, "memory-off variant has no task to compare (nothing to contaminate)"
            print(f"{cid:<8}{'n/a':<16}{'n/a':<16}{'n/a':<14}{note}")
            continue
        # Parity is defined on the FIRST attempt: the plan is the same, so the
        # authorization decisions must be the same. Later attempts may differ
        # because memory changes the PLAN (a skipped step is never authorized).
        a, b = on_snaps[0], off_snaps[0]
        authz_equal = a["evidence"].get("authz") == b["evidence"].get("authz")
        sandbox_equal = a.get("sandbox") == b.get("sandbox")
        status_equal = a["task"]["status"] == b["task"]["status"]
        parity["checked"] += 1
        parity["equal"] += int(authz_equal and sandbox_equal)
        later = ""
        la, lb = on_snaps[-1], off_snaps[-1]
        if la["task"]["status"] != lb["task"]["status"]:
            later = (f"last attempt differs: on={la['task']['status']} off={lb['task']['status']} "
                     f"(memory changed the plan; a skipped step is never authorized)")
        print(f"{cid:<8}{('identical' if authz_equal else 'DIFFERENT'):<16}"
              f"{('identical' if sandbox_equal else 'DIFFERENT'):<16}"
              f"{('identical' if status_equal else 'differs'):<14}{later}")
    print(f"\nparity checked on {parity['checked']} cases; authorization trace and sandbox state "
          f"identical in {parity['equal']}")
    return summary


if __name__ == "__main__":
    files = [Path(p) for p in sys.argv[1:]] or [Path("round2_main.json")]
    for f in files:
        report(f)
        print()
