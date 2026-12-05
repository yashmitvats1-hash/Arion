#!/usr/bin/env python3
"""Agent 1 (2026-12-05, issue #45): refreshed branch DAG + pairwise conflict matrix.

Read-only: git rev-parse / rev-list / diff / merge-base / merge-tree only.
Usage: python3 agent-01-generate-matrix-2026-12-05.py <repo> <out_dir>

Every head is recorded at the SHA it had when the generator ran; a WARNING line is
printed to stderr if a ref no longer matches the SHA this run was asked to pin.
"""
import subprocess
import sys
from pathlib import Path

repo = Path(sys.argv[1])
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)


def g(*args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True).stdout.strip()


# name, pinned short SHA, ref, note
REFS = [
    ("main", "77dad38", "origin/main", "repository main (PR #21 merge)"),
    ("PR30", "97d94d2", "origin/arena/851b650e-arion", "Agent 1 session branch; round-3 review candidate; canonical BASE"),
    ("PR31", "4346f1f", "4346f1fa5223dbbed5c26e135fb01a17b38148c4", "PR #31 at the SHA issue #61 pins (selective-port reference)"),
    ("PR31head", "0464924", "origin/arena/37d122c8-arion", "PR #31 / PR #51 head after 10:06Z: Agent 6 commit 'candidate base: PR #30 rebased onto main' - tree == PR #30 + 12 docs, parent 9ad860f, main NOT an ancestor (see addendum E-0)"),
    ("a3", "85ac43a", "origin/arena/b359d664-arion", "Agent 3 normative contract (PR #60); arion/ identical to f10fda7"),
    ("a10", "8863b4e", "origin/arena/b976ac2b-arion", "Agent 10 contract challenger (PR #48)"),
    ("PR29", "80894f3", "origin/arena/9ec54f5d-arion", "Agent 11 resource governor (PR #29/#56)"),
    ("PR28", "13f61a2", "origin/arena/39a8d010-arion", "Agent 9 self-improvement design (PR #28/#47)"),
    ("a27", "d635a51", "origin/arena/d5a28be7-arion", "Agent 27 CI lane (PR #38)"),
    ("a8", "77e3a63", "origin/arena/0078b87a-arion", "Agent 8 maintenance (PR #43)"),
    ("a12", "f6ead9e", "origin/arena/6e25153b-arion", "Agent 12 collaboration (PR #42)"),
    ("a4", "2dd515c", "origin/arena/774aeba4-arion", "Agent 4 memory/persistence (PR #34/#53)"),
    ("a22", "7fdb1b9", "origin/arena/c1c7c4b5-arion", "Agent 22 HTTP verification (PR #57)"),
    ("a24", "2d8278b", "origin/arena/ab1896cc-arion", "Agent 24 poisoned memory (PR #40)"),
    ("a19", "cdfd498", "origin/arena/10181e62-arion", "Agent 19 safety/oversight (PR #58)"),
    ("coord", "a4e3fa4", "origin/coordination/30-agent-work-orders-2026-12-05", "coordination branch / PR #33"),
    ("PR54", "95bc87f", "origin/arena/493ae8e6-arion", "Agent 6 port candidate (one squashed commit on 8e490ef) - source only"),
    ("PR35", "6d90200", "origin/arena/ef6bf8d5-arion", "Agent 23 crash/restart (PR #35)"),
    ("PR36", "517c138", "origin/arena/8f8b0796-arion", "Agent 28 release judge (PR #36/#55)"),
    ("PR37", "901b483", "origin/arena/4954427b-arion", "Agent 14 authorization (PR #37)"),
    ("PR39", "4741729", "origin/arena/f7f9c14c-arion", "Agent 26 conflict/ADR (PR #39)"),
    ("PR41", "11440a4", "origin/arena/dcdd596d-arion", "Agent 15 required/optional (PR #41)"),
    ("PR44", "3cdc828", "origin/arena/b8381118-arion", "Agent 21 terminal state (PR #44)"),
    ("PR46", "6295643", "origin/arena/c30ecd6a-arion", "Agent 18 red team (PR #46)"),
    ("PR49", "da18e49", "origin/arena/640c8b53-arion", "Agent 17 architecture (PR #49)"),
    ("PR50", "9b4224c", "origin/arena/cfefba98-arion", "Agent 25 composition red team (PR #50)"),
    ("PR52", "caf85af", "origin/arena/6f0ef84a-arion", "Agent 30 goal evaluator (PR #52)"),
    ("PR59", "85f2eda", "origin/arena/b5b8fb28-arion", "Agent 29 harness integrity (PR #59)"),
    ("b02", "451534d", "origin/arena/01f52669-arion", "Agent 2 traceability"),
]

MAIN = "origin/main"
PR30 = "origin/arena/851b650e-arion"

rows = []
for name, sha, ref, note in REFS:
    full = g("rev-parse", ref)
    if not full:
        print(f"WARNING {name}: {ref} is missing", file=sys.stderr)
        continue
    if not full.startswith(sha):
        print(f"WARNING {name}: {ref} is {full[:7]}, expected {sha}", file=sys.stderr)
    subject = g("log", "-1", "--format=%s", full)
    date = g("log", "-1", "--format=%cd", "--date=iso-strict", full)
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
lines.append("ARION branch / commit DAG  (Agent 1, issue #45, generated 2026-12-05 10:20Z (issue #61 addendum, live heads); read-only git inspection)")
lines.append("main=%s  PR30=%s" % (g("rev-parse", MAIN), g("rev-parse", PR30)))
lines.append("")
lines.append("name   head      mb(main)  main<->head  mb(PR30)  PR30<->head  files  arion tests docs other  branch")
for r in rows:
    a, b = r["ab_main"].split()
    a2, b2 = r["ab_30"].split()
    lines.append("%-5s  %-8s  %-8s  %4s/%-4s    %-8s  %4s/%-4s    %4d   %4d  %4d  %4d  %4d   %s" % (
        r["name"], r["sha"][:8], r["mb_main"][:8], b, a, r["mb_30"][:8], b2, a2,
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
(out / "agent-01-branch-dag-2026-12-05-1020z.txt").write_text("\n".join(lines) + "\n")

# ---------------- conflict matrix ----------------
names = [r["name"] for r in rows]
shas = {r["name"]: r["sha"] for r in rows}
clines = []
dlines = []
clines.append("ARION pairwise conflict matrix (Agent 1, issue #45, generated 2026-12-05 10:20Z (issue #61 addendum, live heads))")
clines.append("Method: git merge-tree --write-tree --name-only <A> <B> (git %s); 'shared' = paths changed on both" % g("--version").replace("git version ", ""))
clines.append("sides relative to merge-base(A,B); 'auto-merged shared' = shared paths that merge-tree did not report as conflicts")
clines.append("(candidates for SEMANTIC conflict - they must be reviewed by hand).")
clines.append("Details are printed only for pairs with a conflict or with a shared arion/ or tests/ path.")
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
        if p.returncode != 0:
            for ln in p.stdout.splitlines()[1:]:
                if not ln.strip():
                    break
                conflicts.append(ln.strip())
        auto = [x for x in shared if x not in conflicts]
        pair_rows.append((a, b, mb[:8], "%d" % len(conflicts), "%d" % len(shared), "%d" % len(auto)))
        interesting = conflicts or any(x.startswith("arion/") or x.startswith("tests/") for x in shared)
        if interesting:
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
clines += summary + ["--- details (pairs with a conflict or a shared arion/ or tests/ path) --", ""] + dlines
(out / "agent-01-conflict-matrix-2026-12-05-1020z.txt").write_text("\n".join(clines) + "\n")
print("wrote", out / "agent-01-branch-dag-2026-12-05-1020z.txt")
print("wrote", out / "agent-01-conflict-matrix-2026-12-05-1020z.txt")
