#!/usr/bin/env python3
"""Agent 1 (2026-12-05): branch DAG + conflict matrix generator.

Read-only: uses git rev-list / diff / merge-tree only. Writes two text files.
Usage: python3 gen_dag.py <repo> <out_dir>
"""
import json
import subprocess
import sys
from pathlib import Path

repo = Path(sys.argv[1])
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)


def g(*args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True).stdout.strip()


REFS = [
    ("main", "77dad38", "origin/main", "repository main (PR #21 merge)"),
    ("PR30", "3309d2c", "origin/arena/851b650e-arion", "Agent 1 session branch; canonical base candidate"),
    ("PR31", "baa315b", "origin/arena/37d122c8-arion", "Agent 6 round 3 (draft PR #31)"),
    ("a3", "f10fda7", "origin/arena/b359d664-arion", "Agent 3 contract branch"),
    ("a10", "1b1f691", "origin/arena/b976ac2b-arion", "Agent 10"),
    ("PR29", "39ade73", "origin/arena/9ec54f5d-arion", "Agent 11 resource governor"),
    ("PR28", "0ffa517", "origin/arena/39a8d010-arion", "Agent 9 self-improvement design"),
    ("a27", "5d0067f", "origin/arena/d5a28be7-arion", "Agent 27 CI lane"),
    ("a8", "cbd98b0", "origin/arena/0078b87a-arion", "Agent 8 maintenance"),
    ("a12", "0a4c9b4", "origin/arena/6e25153b-arion", "Agent 12 collaboration"),
    ("a4", "127f475", "origin/arena/774aeba4-arion", "Agent 4 memory design"),
    ("a22", "5a2714b", "origin/arena/c1c7c4b5-arion", "Agent 22 verification audit"),
    ("a24", "82b6673", "origin/arena/ab1896cc-arion", "Agent 24"),
    ("a19", "fcaae32", "origin/arena/10181e62-arion", "Agent 19 (moved from 3b7fb57)"),
    ("coord", "621d3e6", "origin/coordination/30-agent-work-orders-2026-12-05", "30-agent work orders"),
    ("PR25", "7c3bce9", "origin/arena/8f47cc1a-arion", "F05/F06/F10 (contained in PR #30)"),
    ("PR27", "563f7f4", "origin/arena/54b03334-arion", "stale CI stack"),
    ("PR16", "9909988", "origin/project/2026-10-31-charter-roadmap", "project charter (draft)"),
]

MAIN = "77dad38"
PR30 = "3309d2c"

rows = []
for name, sha, ref, note in REFS:
    full = g("rev-parse", ref)
    if not full.startswith(sha):
        print(f"WARNING {name}: {ref} is {full[:7]}, expected {sha}", file=sys.stderr)
    subject = g("log", "-1", "--format=%s", full)
    date = g("log", "-1", "--format=%cd", "--date=short", full)
    mb_main = g("merge-base", MAIN, full) or "-"
    ab_main = g("rev-list", "--left-right", "--count", f"{MAIN}...{full}")
    mb_30 = g("merge-base", PR30, full) or "-"
    ab_30 = g("rev-list", "--left-right", "--count", f"{PR30}...{full}")
    base = mb_main if mb_main != "-" else MAIN
    changed = [x for x in g("diff", "--name-only", f"{base}..{full}").splitlines() if x]
    prod = [x for x in changed if x.startswith("arion/")]
    tests = [x for x in changed if x.startswith("tests/")]
    docs = [x for x in changed if x.startswith("docs/")]
    other = [x for x in changed if not (x.startswith("arion/") or x.startswith("tests/") or x.startswith("docs/"))]
    rows.append(dict(name=name, sha=full, ref=ref, note=note, subject=subject, date=date, mb_main=mb_main,
                     ab_main=ab_main, mb_30=mb_30, ab_30=ab_30, n_changed=len(changed), n_prod=len(prod),
                     n_tests=len(tests), n_docs=len(docs), n_other=len(other), prod=prod, changed=changed))

lines = []
lines.append("ARION branch / commit DAG  (Agent 1, generated 2026-12-05; read-only git inspection)")
lines.append("main=%s  PR30=%s" % (g("rev-parse", MAIN), g("rev-parse", PR30)))
lines.append("")
lines.append("name   head      date        mb(main)  main<->head  mb(PR30)  PR30<->head  files  arion tests docs other  branch")
for r in rows:
    a, b = r["ab_main"].split()
    a2, b2 = r["ab_30"].split()
    lines.append("%-5s  %-8s  %-10s  %-8s  %4s/%-4s    %-8s  %4s/%-4s    %4d   %4d  %4d  %4d  %4d   %s" % (
        r["name"], r["sha"][:8], r["date"], r["mb_main"][:8], b, a, r["mb_30"][:8], b2, a2,
        r["n_changed"], r["n_prod"], r["n_tests"], r["n_docs"], r["n_other"], r["ref"]))
lines.append("")
lines.append("Columns: 'main<->head' = commits head is ahead of main / commits head is behind main.")
lines.append("         'PR30<->head' = commits head is ahead of PR #30 / behind PR #30.")
lines.append("         files = paths changed between merge-base(main, head) and head.")
lines.append("")
for r in rows:
    lines.append("== %s %s  %s" % (r["name"], r["sha"], r["ref"]))
    lines.append("   note    : %s" % r["note"])
    lines.append("   tip     : %s (%s)" % (r["subject"], r["date"]))
    lines.append("   vs main : merge-base %s, ahead %s, behind %s" % (r["mb_main"], r["ab_main"].split()[1], r["ab_main"].split()[0]))
    lines.append("   vs PR30 : merge-base %s, ahead %s, behind %s" % (r["mb_30"], r["ab_30"].split()[1], r["ab_30"].split()[0]))
    lines.append("   arion/  : %s" % (", ".join(r["prod"]) if r["prod"] else "(none)"))
    lines.append("")
(out / "agent-01-branch-dag-2026-12-05.txt").write_text("\n".join(lines) + "\n")

# ---------------- conflict matrix ----------------
names = [r["name"] for r in rows if r["name"] not in ("coord",)]
shas = {r["name"]: r["sha"] for r in rows}
changed_vs_mb = {}
clines = []
dlines = []
clines.append("ARION pairwise conflict matrix (Agent 1, generated 2026-12-05)")
clines.append("Method: git merge-tree --write-tree --name-only <A> <B> (git %s); 'shared' = paths changed on both" % g("--version").replace("git version ", ""))
clines.append("sides relative to merge-base(A,B); 'auto-merged shared' = shared paths that merge-tree did not report as conflicts")
clines.append("(candidates for SEMANTIC conflict - they must be reviewed by hand).")
clines.append("")
pair_rows = []
for i, a in enumerate(names):
    for b in names[i + 1:]:
        mb = g("merge-base", shas[a], shas[b])
        if not mb:
            pair_rows.append((a, b, "NO-MERGE-BASE", "", "", ""))
            continue
        fa = set(x for x in g("diff", "--name-only", f"{mb}..{shas[a]}").splitlines() if x)
        fb = set(x for x in g("diff", "--name-only", f"{mb}..{shas[b]}").splitlines() if x)
        shared = sorted(fa & fb)
        p = subprocess.run(["git", "-C", str(repo), "merge-tree", "--write-tree", "--name-only", shas[a], shas[b]],
                           capture_output=True, text=True)
        conflicts = []
        if p.returncode == 0:
            tree = p.stdout.splitlines()[0].strip() if p.stdout.splitlines() else ""
        else:
            tree = ""
            for ln in p.stdout.splitlines()[1:]:
                if not ln.strip():
                    break
                conflicts.append(ln.strip())
        auto = [x for x in shared if x not in conflicts]
        pair_rows.append((a, b, mb[:8], "%d" % len(conflicts), "%d" % len(shared), "%d" % len(auto)))
        if conflicts or shared:
            dlines.append("%-5s x %-5s  mb=%s  conflicts=%d  shared=%d  auto-merged-shared=%d" % (
                a, b, mb[:8], len(conflicts), len(shared), len(auto)))
            if conflicts:
                dlines.append("      CONFLICT: " + ", ".join(conflicts))
            if auto:
                dlines.append("      AUTO    : " + ", ".join(auto))
            dlines.append("")
summary = ["pair            merge-base  conflicts  shared  auto-merged-shared"]
for a, b, mb, c, s_, am in sorted(pair_rows, key=lambda r: (-int(r[3] or 0), -int(r[4] or 0), r[0], r[1])):
    summary.append("%-5s x %-5s   %-10s  %-9s  %-6s  %s" % (a, b, mb, c, s_, am))
summary.append("")
clines += summary + ["--- details (pairs with conflicts or shared paths) ---", ""] + dlines
(out / "agent-01-conflict-matrix-2026-12-05.txt").write_text("\n".join(clines) + "\n")
print("wrote", out / "agent-01-branch-dag-2026-12-05.txt")
print("wrote", out / "agent-01-conflict-matrix-2026-12-05.txt")
