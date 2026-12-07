"""Fresh-06 — condense an env_matrix.sh run into a markdown evidence file.

usage: python3 condense_env_matrix.py <WORKDIR> <OUT.md> <REPO> <SHA> <MAIN_SHA>

Reads WORKDIR/matrix.tsv, WORKDIR/logs/install-*.txt, WORKDIR/logs/*-probe.txt and the
per-case import logs, and writes one markdown file. Evidence-only; not a test.
"""
import collections
import sys
from pathlib import Path

W = Path(sys.argv[1])
OUT = Path(sys.argv[2])
REPO, SHA, MAIN = sys.argv[3], sys.argv[4], sys.argv[5]
C, M, V = str(W / "cand"), str(W / "main_copy"), str(W / "venv")


def cls(o):
    if o.startswith(C + "/"):
        return "tree"
    if o.startswith(M + "/"):
        return "foreign-main"
    if o.startswith(V + "/"):
        return "venv-site-packages"
    if o.startswith("<IMPORT FAILED"):
        return "import-failed"
    if o == "<no __file__>":
        return "no-__file__"
    return "other"


def is_parent(argv0):
    return "pytest/__main__.py" in argv0 or argv0.endswith("/pytest")


rows = [l.split("\t") for l in (W / "matrix.tsv").read_text().splitlines() if l.strip()]
out = []
w = out.append
w("# Fresh-06 — Round 5 environment matrix for the subprocess lane (condensed run record)")
w("")
w(f"**Tested source SHA:** `{SHA}` (tree under test exported to `{C}`).  ")
w(f"**Foreign tree:** export of `main` `{MAIN}` at `{M}`.  ")
w(f"**Runner:** one disposable virtualenv at `{V}` (CPython 3.11.2, pytest 9.2.0, pluggy 1.7.0); the only thing installed")
w("besides pytest is the import recorder (`zz_fresh06_import_recorder.py` + a one-line `.pth`), which records what each process")
w("resolved `arion` to and never changes resolution.  ")
w("**Not CI:** no GitHub Actions workflow exists on this SHA.")
w("")
w("Produced by `experiment-scripts/env_matrix.sh`; condensed by `experiment-scripts/condense_env_matrix.py`.")
w("")
w("## 1. Matrix")
w("")
w("| Case | Install mode | cwd | Exit | Seconds | pytest final line | Parent imports | Child imports (process counts) |")
w("|---|---|---|---:|---:|---|---|---|")
for r in rows:
    id_, mode, cwd, rc, secs, final, par, chi = r
    w(f"| `{id_}` | `{mode}` | `{cwd}` | {rc} | {secs} | `{final}` | {par} | {chi} |")
w("")
w("Parent = the process whose `argv0` is pytest's `__main__`. Child = every other process that imported `arion`.")
w("`other` = the F10 attestation suite's own foreign-checkout control, which copies `arion` into a pytest `tmp_path` on purpose.")
w("")
w("## 2. Install evidence")
w("")
for p in sorted((W / "logs").glob("install-*.txt")):
    w(f"### `{p.name}`")
    w("")
    w("```text")
    w(p.read_text(errors="replace").rstrip())
    w("```")
    w("")
w("## 3. Probe output per case (what each child shape resolves `arion` to)")
w("")
w("Shapes: 1 inline `-c` with `sys.path.insert(0, tree)`; 2 worker-script pattern; 3 `-m` style, cwd = tree; 4 F10 `PYTHONPATH=tree`;")
w("5 a script child that does **not** pin the tree; 6 parent model, cwd = tree; 7 parent model, cwd = outside the checkout.")
w("")
for p in sorted((W / "logs").glob("*-probe.txt")):
    w(f"### `{p.name}`")
    w("")
    w("```text")
    w(p.read_text(errors="replace").rstrip())
    w("```")
    w("")
w("## 4. Every import record that is not the tree under test")
w("")
for r in rows:
    id_ = r[0]
    imp = W / "logs" / f"imports-{id_}.tsv"
    if not imp.exists():
        continue
    lines = [l.split("\t") for l in imp.read_text(errors="replace").splitlines() if l.strip()]
    odd = [p for p in lines if len(p) == 4 and cls(p[3]) != "tree"]
    w(f"### `{id_}` — {len(lines)} records, {len(odd)} not the tree under test")
    w("")
    if odd:
        w("```text")
        for p in odd[:40]:
            w(f"{'parent' if is_parent(p[1]) else 'child '}  {Path(p[1]).name or p[1]:40} {cls(p[3]):20} {p[3][:110]}")
        if len(odd) > 40:
            w(f"... {len(odd) - 40} more")
        w("```")
    else:
        w("None: every recorded process imported the tree under test.")
    w("")
m6 = W / "logs" / "imports-M6.tsv"
if m6.exists():
    par = collections.Counter()
    chi = collections.Counter()
    for line in m6.read_text(errors="replace").splitlines():
        p = line.split("\t")
        if len(p) != 4:
            continue
        o = "tree" if p[3].startswith(C + "/") else ("foreign-copy" if p[3].startswith(str(W / "cand_foreign") + "/") else cls(p[3]))
        (par if is_parent(p[1]) else chi)[o] += 1
    w("## 5. Recorder validation (M6)")
    w("")
    w("Children-only finder (the phase-2 split-brain control) with the recorder active: the recorder must show the parent on the")
    w("tree and every child on the foreign copy. This is the positive control for the recorder itself.")
    w("")
    w(f"- parent: `{dict(par)}`")
    w(f"- children: `{dict(chi)}`")
    log = W / "logs" / "M6_recorder_validation.log"
    if log.exists():
        tail = [l for l in log.read_text(errors="replace").splitlines() if l.strip()][-1:]
        w(f"- pytest final line: `{tail[0] if tail else '(none)'}`")
    w("")
OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
print("written", OUT, len(out), "lines")
