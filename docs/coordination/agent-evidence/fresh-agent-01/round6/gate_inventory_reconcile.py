#!/usr/bin/env python3
"""Fresh-01 / Issue #79 — reconcile a release-gate manifest to exact nodes and source files.

Read-only. For a fixed tree SHA it answers, per node and per manifest row:
  * does the node collect at that tree,
  * which file and line defines it,
  * does any manifest row name it (and how many rows name the same node),
  * which gate-file nodes are collected but unreferenced.

Usage:
    gate_inventory_reconcile.py --manifest MANIFEST.json --collected NODES.txt \
        --tree-sha SHA [--gate-files a.py,b.py,...] \
        [--csv-out F] [--json-out F]

Exit 0 on completion, 2 on usage error.
"""
from __future__ import annotations

import argparse
import ast
import collections
import json
import os
import subprocess
import sys

DEFAULT_GATE_FILES = (
    "tests/test_issue18_audit_regressions.py",
    "tests/test_round3_coordination_gates.py",
    "tests/test_round21_outcome_truth.py",
    "tests/test_round22_false_success_loop.py",
)


def repo_root() -> str:
    p = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(__file__)),
                        "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return p.stdout.strip() or os.getcwd()


def show(sha: str, path: str) -> str | None:
    p = subprocess.run(["git", "-C", repo_root(), "show", f"{sha}:{path}"],
                       capture_output=True, text=True)
    return p.stdout if p.returncode == 0 else None


def function_lines(src: str) -> dict[str, int]:
    """name -> first def line, for module-level test functions."""
    out: dict[str, int] = {}
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return out
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = node.lineno
    return out


def split_node(nid: str) -> tuple[str, str]:
    path, _, rest = nid.partition("::")
    return path, rest.split("[")[0]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--collected", required=True)
    ap.add_argument("--tree-sha", required=True)
    ap.add_argument("--gate-files", default=",".join(DEFAULT_GATE_FILES))
    ap.add_argument("--csv-out")
    ap.add_argument("--json-out")
    a = ap.parse_args(argv)

    gate_files = [g.strip() for g in a.gate_files.split(",") if g.strip()]
    try:
        with open(a.manifest, encoding="utf-8") as fh:
            manifest = json.load(fh)
        with open(a.collected, encoding="utf-8") as fh:
            collected = [ln.strip() for ln in fh if "::" in ln]
    except (OSError, json.JSONDecodeError) as exc:
        print(f"USAGE-ERROR: {exc}", file=sys.stderr)
        return 2

    rows = manifest.get("gates") or []
    node_to_gates: dict[str, list[str]] = collections.defaultdict(list)
    for g in rows:
        if g.get("pytest_node_id"):
            node_to_gates[g["pytest_node_id"]].append(str(g.get("gate_id")))
    gate_status = {str(g.get("gate_id")): g.get("status") for g in rows}

    # source map for every file that any node references
    files = sorted({split_node(n)[0] for n in collected} | {split_node(n)[0] for n in node_to_gates})
    flines: dict[str, dict[str, int]] = {}
    missing_files: list[str] = []
    for f in files:
        src = show(a.tree_sha, f)
        if src is None:
            missing_files.append(f)
            continue
        flines[f] = function_lines(src)

    def locate(nid: str) -> tuple[str, str]:
        path, fn = split_node(nid)
        if path not in flines:
            return "FILE-ABSENT", ""
        return "OK", str(flines[path].get(fn, ""))

    gate_set = set(gate_files)
    gate_nodes = [n for n in collected if split_node(n)[0] in gate_set]
    collected_set = set(collected)

    per_node = []
    for nid in gate_nodes:
        st, line = locate(nid)
        per_node.append({
            "node_id": nid,
            "file": split_node(nid)[0],
            "def_line": line,
            "state": st,
            "named_by": node_to_gates.get(nid, []),
        })

    per_row = []
    for g in rows:
        nid = g.get("pytest_node_id")
        if not nid:
            per_row.append({"gate_id": g.get("gate_id"), "node_id": None,
                            "collected_at_sha": False, "file": None, "def_line": "",
                            "state": "NO-NODE", "status": g.get("status")})
            continue
        st, line = locate(nid)
        per_row.append({
            "gate_id": g.get("gate_id"),
            "node_id": nid,
            "collected_at_sha": nid in collected_set,
            "file": split_node(nid)[0],
            "def_line": line,
            "state": st,
            "status": g.get("status"),
        })

    unnamed = [r for r in per_node if not r["named_by"]]
    shared = {n: gs for n, gs in node_to_gates.items() if len(gs) > 1}
    rows_outside = [r for r in per_row if r["node_id"] and r["file"] not in gate_set]
    collected_not_in_gates = [n for n in collected if split_node(n)[0] not in gate_set]

    w = sys.stdout.write
    w("gate inventory reconciliation (read-only)\n")
    w(f"tree                     : {a.tree_sha}\n")
    w(f"collected nodes at tree  : {len(collected)}\n")
    w(f"gate files               : {len(gate_files)}\n")
    for f in gate_files:
        w(f"  {sum(1 for n in gate_nodes if split_node(n)[0] == f):>3}  {f}\n")
    w(f"gate-file nodes          : {len(gate_nodes)}\n")
    w(f"  named by a manifest row: {len(gate_nodes) - len(unnamed)}\n")
    w(f"  unreferenced           : {len(unnamed)}\n")
    w(f"manifest rows            : {len(rows)}\n")
    w(f"  naming a gate-file node: {sum(1 for r in per_row if r['node_id'] and r['file'] in gate_set)}\n")
    w(f"  naming another file    : {len(rows_outside)}\n")
    w(f"  with no node id        : {sum(1 for r in per_row if not r['node_id'])}\n")
    w(f"nodes named by >1 row    : {len(shared)}{' ' + str(shared) if shared else ''}\n")
    w(f"files referenced but absent at tree: {missing_files or 'none'}\n")
    w(f"collected nodes outside the gate files (not audited here): {len(collected_not_in_gates)}\n")

    w("\nunreferenced gate-file nodes (collected at the tree, named by no row):\n")
    for r in unnamed:
        w(f"  {r['file']}:{r['def_line']:<5} {r['node_id'].split('::',1)[1]}\n")

    w("\nmanifest rows that point outside the gate files:\n")
    for r in rows_outside:
        w(f"  {r['gate_id']:<28} {r['status']:<22} collected={str(r['collected_at_sha']):<5} {r['node_id']}\n")

    if a.csv_out:
        with open(a.csv_out, "w", encoding="utf-8", newline="") as fh:
            fh.write("gate_id,status,node_id,collected_at_sha,file,def_line,state\n")
            for r in per_row:
                fh.write(",".join([
                    str(r["gate_id"]), str(r["status"]), '"' + str(r["node_id"]) + '"',
                    str(r["collected_at_sha"]).lower(), str(r["file"]), str(r["def_line"]), r["state"],
                ]) + "\n")

    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as fh:
            json.dump({"tree_sha": a.tree_sha, "collected": len(collected),
                       "gate_files": gate_files, "rows": per_row, "nodes": per_node,
                       "unnamed": [r["node_id"] for r in unnamed],
                       "shared_nodes": shared, "files_absent": missing_files}, fh, indent=2)
            fh.write("\n")

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
