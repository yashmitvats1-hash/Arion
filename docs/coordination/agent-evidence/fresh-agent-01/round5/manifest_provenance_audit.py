#!/usr/bin/env python3
"""Fresh-01 / Round 5 — read-only provenance audit of the release-gate manifest.

Answers one question per row: *can this row's claim be audited at the frozen SHA,
and if not, why not?* It does not decide whether a gate passes; it decides whether
a gate result would be **evidence** or an unbacked assertion.

Usage:
    manifest_provenance_audit.py MANIFEST.json \
        [--expect-pin SHA] [--canonical-head KEY] \
        [--collected COLLECT_ONLY.txt] [--skips SKIPPED_NODE_IDS.txt] \
        [--csv-out FILE] [--json-out FILE]

Exit status: 0 when the audit completes (verdicts are in the output), 2 on usage
error. Read-only: the manifest and every input are opened for reading only.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import subprocess
import sys

NODE_RE = re.compile(r"^[^:]+\.py::[A-Za-z0-9_]+(\[.*\])?$")

# Fields that would let a row carry its own execution evidence (Issue #78 §5).
EXEC_FIELDS = (
    "command", "cmd", "exit_code", "returncode", "environment", "runtime",
    "counts", "accounting", "run_id", "workflow_run", "executed_at",
    "evidence", "log", "artifact", "last_result",
)


def junit_form(node_id: str) -> str:
    """pytest node id -> the manifest's junit convention (dotted path, keep `::`)."""
    if node_id is None:
        return ""
    path, _, rest = node_id.partition("::")
    if path.endswith(".py"):
        path = path[:-3]
    return path.replace("/", ".") + ("::" + rest if rest else "")


def dot_form(node_id: str) -> str:
    """pytest node id -> fully dotted form used by allow/forbid lists."""
    return junit_form(node_id).replace("::", ".")


def load_collected(path: str) -> set[str]:
    out = set()
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if "::" in line and not line.startswith(("=", "E ", "FAILED", "ERROR")):
                out.add(line.split(" ")[0])
    return out


def load_skips(path: str) -> list[str]:
    out = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#"):
                out.append(line)
    return out


def glob_match(pattern: str, value: str) -> bool:
    rx = "^" + re.escape(pattern).replace(r"\*", ".*") + "$"
    return re.match(rx, value) is not None


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--expect-pin", default=None)
    ap.add_argument("--canonical-head", default="pr62_canonical_candidate_measured")
    ap.add_argument("--collected", default=None)
    ap.add_argument("--testpaths", default="tests",
                    help="comma-separated prefixes that pytest's testpaths covers")
    ap.add_argument("--skips", default=None)
    ap.add_argument("--tree-sha", default=None,
                    help="also check, statically, that each node id's file exists in this tree "
                         "and defines the named test function (git show; no import, no execution)")
    ap.add_argument("--csv-out", default=None)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    try:
        with open(args.manifest, encoding="utf-8") as fh:
            m = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"USAGE-ERROR: cannot read manifest: {exc}", file=sys.stderr)
        return 2

    gates = m.get("gates") or []
    collected = load_collected(args.collected) if args.collected else None
    testpaths = [t if t.endswith("/") else t + "/" for t in args.testpaths.split(",")]
    observed_skips = load_skips(args.skips) if args.skips else []

    rows_out = []
    counts: dict[str, int] = {}

    for g in gates:
        nid = g.get("pytest_node_id")
        verdicts: list[str] = []
        node_state = "NA"
        if not nid:
            verdicts.append("NODE_MISSING")
            node_state = "missing"
        elif not NODE_RE.match(nid):
            verdicts.append("NODE_MALFORMED")
        elif not nid.startswith(tuple(testpaths)):
            # A real node id, but outside pytest's configured testpaths: the default
            # `pytest` invocation never collects it.
            verdicts.append("NODE_OUTSIDE_TESTPATHS")
        if nid and g.get("junit_id") not in (None, junit_form(nid)):
            verdicts.append("JUNIT_INCONSISTENT")
        status = str(g.get("status", ""))
        if status.startswith("pending"):
            verdicts.append("PENDING")
        if collected is not None and nid:
            if nid in collected:
                node_state = "collected"
            else:
                node_state = "absent"
                verdicts.append("ABSENT_AT_PIN")
        for v in verdicts:
            counts[v] = counts.get(v, 0) + 1
        rows_out.append({
            "gate_id": g.get("gate_id"),
            "group": g.get("group"),
            "status": status,
            "required_for_release": bool(g.get("required_for_release")),
            "pytest_node_id": nid,
            "node_state": node_state,
            "verdict": ";".join(verdicts) or "OK",
        })

    static: dict[str, str] = {}
    if args.tree_sha:
        tree = subprocess.run(["git", "-C", str(__file__).rsplit("/docs/", 1)[0],
                               "ls-tree", "-r", args.tree_sha, "--name-only"],
                              capture_output=True, text=True)
        if tree.returncode != 0:
            print(f"USAGE-ERROR: cannot list tree {args.tree_sha}: {tree.stderr.strip()}", file=sys.stderr)
            return 2
        fileset = set(tree.stdout.split())
        body: dict[str, str] = {}
        for r in rows_out:
            nid = r["pytest_node_id"]
            if not nid:
                static[str(r["gate_id"])] = "NO-NODE"
                r["static_state"] = "NO-NODE"
                continue
            path, _, rest = nid.partition("::")
            if path not in fileset:
                state = "FILE-ABSENT"
            else:
                if path not in body:
                    body[path] = subprocess.run(
                        ["git", "-C", str(__file__).rsplit("/docs/", 1)[0], "show", f"{args.tree_sha}:{path}"],
                        capture_output=True, text=True).stdout
                fn = rest.split("[")[0]
                state = ("DEF-PRESENT"
                         if re.search(r"^\s*def " + re.escape(fn) + r"\s*\(", body[path], re.M)
                         else "DEF-ABSENT")
            static[str(r["gate_id"])] = state
            r["static_state"] = state
            if state in ("FILE-ABSENT", "DEF-ABSENT") and not str(r["status"]).startswith("pending"):
                verdicts2 = r["verdict"]
                r["verdict"] = (verdicts2 + ";CLAIMED_PRESENT_BUT_ABSENT").strip(";")
                counts["CLAIMED_PRESENT_BUT_ABSENT"] = counts.get("CLAIMED_PRESENT_BUT_ABSENT", 0) + 1
            elif state == "FILE-ABSENT":
                r["verdict"] = (r["verdict"] + ";ABSENT_AS_DECLARED_PENDING").strip(";")

    # ---- manifest-level checks -------------------------------------------------
    refs = m.get("reference_heads") or {}
    manifest_findings: list[str] = []

    if args.expect_pin:
        actual = refs.get(args.canonical_head)
        if actual is None:
            manifest_findings.append(f"NO_CANONICAL_HEAD: '{args.canonical_head}' absent from reference_heads")
        elif actual != args.expect_pin:
            manifest_findings.append(
                f"CANONICAL_HEAD_STALE: {args.canonical_head}={actual} != frozen pin {args.expect_pin}"
            )
        else:
            manifest_findings.append("CANONICAL_HEAD_OK")

    abbreviated = [f"{k}={v}" for k, v in refs.items() if isinstance(v, str) and len(v) != 40]
    if abbreviated:
        manifest_findings.append(f"REF_ABBREVIATED ({len(abbreviated)}): " + ", ".join(abbreviated))

    keys = set(m)
    for g in gates:
        keys |= set(g)
    if not (keys & set(EXEC_FIELDS)):
        manifest_findings.append(
            "NO_EXECUTION_FIELDS: no row or manifest field can hold command / exit code / "
            "environment / accounting / run id, so no row can carry its own evidence"
        )

    if "generated_from_sha" not in m and "source_sha" not in m:
        manifest_findings.append(
            "NO_GENERATED_FROM_SHA: the manifest does not state the tree it was generated against"
        )

    if observed_skips:
        allowed = m.get("sole_release_allowed_skip")
        forbidden = m.get("forbidden_release_patterns") or []
        for s in observed_skips:
            dotted = dot_form(s)
            hit_forbid = [p for p in forbidden if glob_match(p, dotted) or glob_match(p, junit_form(s))]
            hit_allow = bool(allowed) and (
                glob_match(allowed, dotted) or glob_match(allowed, junit_form(s)))
            if hit_forbid:
                manifest_findings.append(f"FORBIDDEN_SKIP_OBSERVED: {s} matches {hit_forbid}")
            elif not hit_allow:
                manifest_findings.append(f"UNAPPROVED_SKIP_OBSERVED: {s} is neither allowed nor forbidden")

    # ---- output ---------------------------------------------------------------
    w = sys.stdout.write
    w("manifest provenance audit (read-only)\n")
    w(f"manifest        : {args.manifest}\n")
    w(f"rows            : {len(gates)}\n")
    w(f"expect-pin      : {args.expect_pin or '(not supplied)'}\n")
    w(f"collected input : {args.collected or '(not supplied)'}\n")
    w(f"skips input     : {args.skips or '(not supplied)'}\n\n")

    w("verdict counts (a row may carry several):\n")
    for k in sorted(counts):
        w(f"  {k:<22} {counts[k]}\n")
    ok = sum(1 for r in rows_out if r["verdict"] == "OK")
    w(f"  {'OK (no finding)':<22} {ok}\n\n")

    w("manifest-level findings:\n")
    for f in manifest_findings:
        w(f"  - {f}\n")
    if args.tree_sha:
        w(f"\nstatic presence at {args.tree_sha} (status x tree state):\n")
        tab = collections.Counter((r["status"], r.get("static_state", "NA")) for r in rows_out)
        for (st, tree_state), n in sorted(tab.items()):
            w(f"  {st:<34} {tree_state:<12} {n}\n")
        for r in rows_out:
            if r.get("static_state") in ("FILE-ABSENT", "DEF-ABSENT"):
                flag = "CLAIMED-PRESENT-BUT-ABSENT" if not r["status"].startswith("pending") else "declared pending"
                w(f"  ! {r['gate_id']:<28} {r['status']:<32} {r['static_state']:<12} {flag}\n")

    w("\nrows:\n")
    w(f"  {'gate_id':<28} {'status':<32} {'node':<10} verdict\n")
    for r in rows_out:
        w(f"  {str(r['gate_id']):<28} {r['status']:<32} {r['node_state']:<10} {r['verdict']}\n")

    if args.csv_out:
        with open(args.csv_out, "w", encoding="utf-8", newline="") as fh:
            fh.write("gate_id,group,status,required_for_release,node_state,verdict,pytest_node_id\n")
            for r in rows_out:
                fh.write(",".join([
                    str(r["gate_id"]), str(r["group"]), r["status"],
                    str(r["required_for_release"]).lower(), r["node_state"], r["verdict"],
                    '"' + str(r["pytest_node_id"]).replace('"', "'") + '"',
                ]) + "\n")

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"manifest": args.manifest, "expect_pin": args.expect_pin,
                       "counts": counts, "manifest_findings": manifest_findings,
                       "rows": rows_out}, fh, indent=2)
            fh.write("\n")

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
