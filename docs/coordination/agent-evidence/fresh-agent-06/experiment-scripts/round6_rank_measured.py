"""Fresh-06 Round 6 — merge the static child inventory with the measured import-hook runs.

usage: round6_rank_measured.py <WORKDIR> <OUT_TSV> <OUT_MD>

Inputs (all produced by the Round-6 scripts):
  <WORKDIR>/rank-pin.tsv                          static columns from round6_rank_children.py
  <WORKDIR>/logs/e6-<tree>-<hook>-outcomes.tsv    per-node outcomes of the hook runs
  <WORKDIR>/logs/e6-<tree>-<hook>-hookreach.tsv   how many child imports reached the hook
Outputs: one row per spawning test, with the measured tier and the reason.

Tier rule (measured on the frozen pin P):
  H   a hook run wedged the gate (pytest-timeout fired): an unbounded read or wait
  A1  the gate PASSES with a child that cannot import `arion` (poison): its PASS does not
      need a working child
  A2  the gate PASSES with a child that imported the `main` tree (foreign): its PASS does
      not depend on the tree under test
  B   the gate FAILS under both hooks, and a child reached the hook
  U   no child of the test imported `arion` in any hook run (the child replaces PYTHONPATH,
      or never imports arion): the hook verdicts carry no information
  X   the hook cannot apply by design (the test builds its own foreign tree and expects
      the failure, or deliberately removes the import)
"""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

W = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT_MD = Path(sys.argv[3])
X_BY_DESIGN = {
    "tests/test_f10_child_import_attestation.py::test_f10_foreign_tree_child_fails_the_probe":
        "builds its own foreign tree and expects the failure",
    "tests/test_f10_child_import_attestation.py::test_f10_foreign_tree_child_fails_the_issue18_gate":
        "builds its own foreign tree and expects the failure",
    "tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly":
        "deliberately removes the import; expected to pass",
}


def load_outcomes(path):
    out = {}
    if not path.is_file():
        return out
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            node = row["node"].split("[", 1)[0]
            prev = out.get(node)
            cur = (row["outcome"], row["detail"])
            if prev is None:
                out[node] = cur
            elif prev[0] == "PASSED" and cur[0] != "PASSED":
                out[node] = cur
    return out


def load_reach(path):
    out = {}
    if not path.is_file():
        return out
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            out[row["node"].split("[", 1)[0]] = int(row["children_reached_by_hook"])
    return out


def classify(outcome, detail):
    if outcome is None:
        return "NOTRUN"
    if outcome == "PASSED":
        return "PASS"
    if outcome in ("FAILED", "ERROR"):
        return "TIMEOUT" if "Timeout" in (detail or "") else "RED"
    return outcome


runs, reach = {}, {}
for tree in ("P", "R"):
    for hook in ("poison", "foreign"):
        runs[(tree, hook)] = load_outcomes(W / "logs" / f"e6-{tree}-{hook}-outcomes.tsv")
        reach[(tree, hook)] = load_reach(W / "logs" / f"e6-{tree}-{hook}-hookreach.tsv")

static = {}
with (W / "rank-pin.tsv").open(encoding="utf-8") as fh:
    for row in csv.DictReader(fh, delimiter="\t"):
        static.setdefault(row["node_id"], []).append(row)

rows = []
for node_id, sites in sorted(static.items()):
    first = sites[0]
    children = sorted({s["child"] for s in sites})
    imports = "yes" if any(s["child_imports_arion"] == "yes" for s in sites) else first["child_imports_arion"]
    proofs = [s["tree_proof"] for s in sites if s["tree_proof"] != "none"]
    proof = proofs[0] if proofs else "none"
    measured = {k: classify(*v.get(node_id, (None, ""))) for k, v in runs.items()}
    reached = {k: v.get(node_id, 0) for k, v in reach.items()}
    p_poison, p_foreign = measured[("P", "poison")], measured[("P", "foreign")]
    r_poison, r_foreign = measured[("R", "poison")], measured[("R", "foreign")]
    p_reach = reached[("P", "poison")] + reached[("P", "foreign")]
    r_reach = reached[("R", "poison")] + reached[("R", "foreign")]
    if node_id in X_BY_DESIGN:
        tier, why = "X", X_BY_DESIGN[node_id]
    elif p_reach == 0:
        tier, why = "U", ("no child imported arion in any hook run, so the hook verdicts carry no "
                          f"information (static: child imports arion = {imports})")
    elif "TIMEOUT" in (p_poison, p_foreign):
        tier, why = "H", "a hook run wedged the gate (unbounded read or wait)"
    elif p_poison == "PASS":
        tier, why = "A1", "passes although every child failed to import arion"
    elif p_foreign == "PASS":
        tier, why = "A2", "passes although the child imported the main tree"
    elif p_poison == "RED" and p_foreign == "RED":
        tier, why = "B", "fails under both hooks and a child reached the hook"
    else:
        tier, why = "?", f"unclassified (poison={p_poison}, foreign={p_foreign})"
    rows.append({
        "tier": tier, "why": why, "node_id": node_id, "file": first["file"],
        "sites": len(sites), "children": ",".join(children), "child_imports_arion": imports,
        "tree_proof": proof,
        "exit_asserted": first["exit_asserted"], "output_asserted": first["output_asserted"],
        "unbounded_read": first["unbounded_read"], "absence_assert": first["absence_assert"],
        "static_rank": first["rank"], "in_manifest": first["in_manifest"],
        "P_poison": p_poison, "P_foreign": p_foreign, "R_poison": r_poison, "R_foreign": r_foreign,
        "P_hook_reached": p_reach, "R_hook_reached": r_reach,
        "poison_detail": runs[("P", "poison")].get(node_id, ("", ""))[1][:120],
        "foreign_detail": runs[("P", "foreign")].get(node_id, ("", ""))[1][:120],
    })

order = {"H": 0, "A1": 1, "A2": 2, "?": 3, "B": 4, "U": 5, "X": 6}
cols = ["tier", "node_id", "file", "sites", "children", "child_imports_arion", "tree_proof",
        "exit_asserted", "output_asserted", "unbounded_read", "absence_assert", "static_rank",
        "in_manifest", "P_poison", "P_foreign", "R_poison", "R_foreign", "P_hook_reached",
        "R_hook_reached", "why", "poison_detail", "foreign_detail"]
with OUT.open("w", encoding="utf-8") as fh:
    fh.write("\t".join(cols) + "\n")
    for r in sorted(rows, key=lambda r: (order[r["tier"]], r["file"], r["node_id"])):
        fh.write("\t".join(str(r[c]) for c in cols) + "\n")

tiers = Counter(r["tier"] for r in rows)
by_file = defaultdict(Counter)
for r in rows:
    by_file[r["file"]][r["tier"]] += 1
manifest_by_tier = Counter(r["tier"] for r in rows if r["in_manifest"] == "yes")
changed = [r for r in rows if (r["P_poison"], r["P_foreign"]) != (r["R_poison"], r["R_foreign"])]

meaning = {
    "H": "a hook run wedged the gate (unbounded read or wait)",
    "A1": "passes although every child failed to import `arion`",
    "A2": "passes although the child imported the `main` tree",
    "B": "fails under both hooks and a child reached the hook",
    "U": "no child imported `arion` in any hook run: the hook verdicts carry no information",
    "X": "the hook cannot apply by design",
    "?": "unclassified",
}
lines = []
lines.append("| tier | tests | meaning | named in the 214-row manifest |")
lines.append("|---|---:|---|---:|")
for t in ("H", "A1", "A2", "B", "U", "X", "?"):
    if tiers[t]:
        lines.append(f"| {t} | {tiers[t]} | {meaning[t]} | {manifest_by_tier[t]} |")
lines.append(f"| total | {len(rows)} | | {sum(manifest_by_tier.values())} |")
lines.append("")
for t in ("H", "A1", "A2"):
    if tiers[t]:
        lines.append(f"Tier {t} node IDs:")
        lines.append("")
        for r in sorted(rows, key=lambda r: (r["file"], r["node_id"])):
            if r["tier"] == t:
                lines.append(f"- `{r['node_id']}` (P poison={r['P_poison']}, P foreign={r['P_foreign']}, "
                             f"reached={r['P_hook_reached']}; R poison={r['R_poison']}, R foreign={r['R_foreign']}, "
                             f"reached={r['R_hook_reached']})")
        lines.append("")
lines.append("Per file:")
lines.append("")
lines.append("| file | H | A1 | A2 | B | U | X | ? |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
for f in sorted(by_file):
    c = by_file[f]
    lines.append(f"| `{f}` | {c['H']} | {c['A1']} | {c['A2']} | {c['B']} | {c['U']} | {c['X']} | {c['?']} |")
lines.append("")
lines.append(f"Tests whose hook outcome changes between the pin and pin + Agent 29's patches: {len(changed)}")
for r in changed:
    lines.append(f"- `{r['node_id']}`: P poison={r['P_poison']} foreign={r['P_foreign']} -> "
                 f"R poison={r['R_poison']} foreign={r['R_foreign']}")
OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("tiers:", dict(tiers))
print("manifest-named by tier:", dict(manifest_by_tier))
print("changed P->R:", len(changed))
for r in changed:
    print("  ", r["node_id"], r["P_poison"], r["P_foreign"], "->", r["R_poison"], r["R_foreign"])
