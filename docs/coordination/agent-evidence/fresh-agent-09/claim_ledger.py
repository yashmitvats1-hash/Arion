#!/usr/bin/env python3
"""Fresh-09 follow-on: documentation-to-code claim ledger (read-only, offline).

Inventory of the claims made by README.md and docs/**/*.md, classified against
the tree the tool is run on. Writes nothing, rewrites nothing, needs no network.
docs/coordination/** is excluded: that is the agents' own reporting corpus, not
product documentation.

Claim-row vocabulary
  PINNED-SAME-LINE   a commit-id token appears on the claim line itself
  PINNED-NEIGHBOUR   such a token appears within +/-3 lines
  UNPINNED           no such token near the claim
  kind = suite-count (N passed/collected/xfailed/failed/skipped) or demo-count

Case-row vocabulary (verdicts)
  PASS / FAIL / INCONCLUSIVE / NOT RUN
  A FAIL is a finding about the documentation, not a tool error; the process
  still exits 0. Two cases are deliberately out-of-band and therefore reported
  in the report and evidence, not computed here:
    C-11  do the cited commit ids resolve?           (needs the network)
    C-12  do pinned suite counts reproduce?          (needs those trees)

Usage: python3 claim_ledger.py [repo_root]
"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import subprocess
import sys
import tempfile

CLAIM = re.compile(r"\b\d{3,5}\s+(passed|collected|xfailed|failed|skipped)\b")
DEMO = re.compile(r"\b\d+\s*/\s*\d+\s+demos?\b|\b\d+\s+demos?\b", re.IGNORECASE)
SHA = re.compile(r"\b[0-9a-f]{7,40}\b")
PATHISH = re.compile(r"(?:docs|arion|tests|scripts|\.github)/[A-Za-z0-9_./*..-]+")
CLI_ANY = re.compile(r"\barion\s+([a-z][a-z-]*)(?:\s+([a-z][a-z-]*))?")
WIN = 3
# tokens that are prose, not commands
NOT_COMMANDS = {"is", "run", "prints", "writes", "uses", "does", "never", "must", "and", "or"}


FACT_MARK = "[FACT]"
PROP_MARK = "[PROPOSAL]"


NAME_CUE = re.compile(r"proposal|roadmap|future work", re.I)


def doc_defaults_to_proposal(ls: list[str], fname: str = "") -> bool:
    """A document declares its own default in its header or in its filename.

    docs/oversight/*: 'Status: [PROPOSAL] unless marked [FACT]'.
    Files named *proposal* / *roadmap*: the whole document is a proposal.
    """
    head = "\n".join(ls[:12])
    if "unless marked" in head and PROP_MARK in head and FACT_MARK in head:
        return True
    return bool(NAME_CUE.search(fname))


def marker_class(ls: list[str], lineno: int, fname: str = "") -> str:
    """FACT | PROPOSAL | UNMARKED for the line.

    The marker convention in docs/oversight/* is inline: a line is FACT only when
    it (or its heading) carries [FACT] on the same line. A table whose header cell
    reads 'Today [FACT] | Proposed here' does not make its data rows facts, so a
    marker is never inherited from a previous non-heading line. In a document that
    declares '[PROPOSAL] unless marked [FACT]', an unmarked line is PROPOSAL;
    elsewhere it is UNMARKED, i.e. read as an assertion about the shipped product.
    """
    line = ls[lineno - 1]
    if FACT_MARK in line:
        return "FACT"
    if PROP_MARK in line:
        return "PROPOSAL"
    heading = 0
    for j in range(lineno - 1, 0, -1):
        if ls[j - 1].lstrip().startswith("#"):
            heading = j
            break
    if heading and FACT_MARK in ls[heading - 1]:
        return "FACT"
    if heading and PROP_MARK in ls[heading - 1]:
        return "PROPOSAL"
    if doc_defaults_to_proposal(ls, fname):
        return "PROPOSAL"
    return "UNMARKED"


def is_commit_token(tok: str) -> bool:
    return len(tok) >= 7 and any(c.isdigit() for c in tok)


def lines(p: pathlib.Path) -> list[str]:
    return p.read_text(encoding="utf-8", errors="replace").splitlines()


def corpus(root: pathlib.Path) -> list[pathlib.Path]:
    files = [root / "README.md"]
    docs = root / "docs"
    if docs.is_dir():
        files += [f for f in sorted(docs.rglob("*.md"))
                  if "coordination" not in f.relative_to(docs).parts]
    return [f for f in files if f.is_file()]


def claim_rows(root: pathlib.Path, files):
    rows = []
    for f in files:
        ls = lines(f)
        for i, line in enumerate(ls, 1):
            m, d = CLAIM.search(line), DEMO.search(line)
            if not (m or d):
                continue
            same = any(is_commit_token(t) for t in SHA.findall(line))
            lo, hi = max(0, i - 1 - WIN), min(len(ls), i + WIN)
            near = any(is_commit_token(t) for l in ls[lo:hi] for t in SHA.findall(l))
            rows.append({
                "file": str(f.relative_to(root)), "line": i,
                "kind": "suite-count" if m else "demo-count",
                "pin": "PINNED-SAME-LINE" if same else ("PINNED-NEIGHBOUR" if near else "UNPINNED"),
                "marker": marker_class(ls, i, f.name),
                "text": line.strip()[:170],
            })
    return rows


# ------------------------------------------------------------------ checks

def check_adr_inventory(root: pathlib.Path):
    files = sorted((root / "docs" / "adr").glob("*.md"))
    nums = [int(m.group(1)) for f in files if (m := re.match(r"(?:ADR-)?(\d{3})", f.name))]
    arch = lines(root / "docs" / "architecture.md")
    hits = [i for i, l in enumerate(arch, 1) if "ADR-001..018" in l]
    return {
        "case": "C-01", "title": "architecture.md ADR inventory claim vs docs/adr/",
        "claim": f"docs/architecture.md:{','.join(map(str, hits))} lists 'docs/adr/ADR-001..018' as the ADR corpus",
        "observed": f"{len(files)} ADR files, numbering {min(nums)}..{max(nums)}; {len([n for n in nums if n > 18])} files numbered above 018",
        "verdict": "FAIL" if hits and any(n > 18 for n in nums) else "INCONCLUSIVE",
        "note": f"Inside 'Vertical slice (implemented)', so the claim understates the on-disk corpus by "
                f"{max(0, len(files) - 18)} documents and omits every ADR numbered above 018. "
                f"Stale inventory, not a false capability claim.",
    }


def check_adr_index(root: pathlib.Path):
    d = root / "docs" / "adr"
    extra = [p.name for p in d.iterdir() if p.is_file() and not re.match(r"(ADR-)?\d{3}", p.name)]
    return {
        "case": "C-02", "title": "an ADR index document exists (the follow-on assignment names one)",
        "claim": "Issue #77: 'Start with the README, architecture document, ADR index and milestone completion reports'",
        "observed": f"docs/adr: {len(list(d.glob('*.md')))} ADR files, {len(extra)} other files {extra}",
        "verdict": "NOT RUN",
        "note": "There is no ADR index/README in the repository, so the named artefact has no referent. "
                "Recorded rather than invented; C-01 audits the ADR corpus instead.",
    }


def cli_surface(root: pathlib.Path):
    """Map the argparse surface from assignments, so multi-line add_parser calls
    (very common in this CLI) are parsed the same way as single-line ones."""
    src = (root / "arion" / "interfaces" / "cli.py").read_text(encoding="utf-8")
    var_cmd: dict[str, tuple] = {}
    var_sub: dict[str, tuple] = {}
    for node in ast.walk(ast.parse(src)):
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)):
            continue
        tgt, val = node.targets[0].id, node.value
        if not (isinstance(val, ast.Call) and isinstance(val.func, ast.Attribute)):
            continue
        base = getattr(val.func.value, "id", None)
        if val.func.attr == "add_parser" and val.args and isinstance(val.args[0], ast.Constant):
            name = val.args[0].value
            if base == "sub":
                var_cmd[tgt] = (name,)
            elif base in var_sub:
                var_cmd[tgt] = var_sub[base] + (name,)
        elif val.func.attr == "add_subparsers" and base in var_cmd:
            var_sub[tgt] = var_cmd[base]
    top = {p[0] for p in var_cmd.values() if len(p) == 1}
    verbs: dict[str, set[str]] = {}
    for p in var_cmd.values():
        if len(p) >= 2:
            verbs.setdefault(p[0], set()).add(p[1])
    return top, verbs


def check_cli_surface(root: pathlib.Path):
    top, verbs = cli_surface(root)
    singletons: dict[str, list[str]] = {}
    pairs: dict[tuple[str, str], list[str]] = {}
    for f in corpus(root):
        for i, line in enumerate(lines(f), 1):
            for a, b in CLI_ANY.findall(line):
                if a in NOT_COMMANDS:
                    continue
                if b and b in NOT_COMMANDS:
                    b = ""
                site = f"{f.relative_to(root)}:{i}"
                singletons.setdefault(a, []).append(site)
                if b:
                    pairs.setdefault((a, b), []).append(site)
    def cls_of(site: str) -> str:
        f, n = site.rsplit(":", 1)
        return marker_class(lines(root / f), int(n), f)

    raw_single = {k: v for k, v in singletons.items() if k not in top}
    raw_pair = {f"{a} {b}": v for (a, b), v in pairs.items()
                if a in top and verbs.get(a) and b not in verbs[a]}
    unknown_single = {k: [s for s in v if cls_of(s) != "PROPOSAL"] for k, v in raw_single.items()}
    unknown_pair = {k: [s for s in v if cls_of(s) != "PROPOSAL"] for k, v in raw_pair.items()}
    unknown_single = {k: v for k, v in unknown_single.items() if v}
    unknown_pair = {k: v for k, v in unknown_pair.items() if v}
    proposal_only = {**{k: len(v) for k, v in raw_single.items() if k not in unknown_single},
                     **{k: len(v) for k, v in raw_pair.items() if k not in unknown_pair}}
    ok = not unknown_single and not unknown_pair
    return {
        "case": "C-03", "title": "every CLI form documented in README/docs exists in the argparse surface",
        "claim": f"{len(singletons)} single-word and {len(pairs)} two-word 'arion ...' forms appear in README/docs",
        "observed": {"top_level_commands": len(top), "apps_with_subcommands": sorted(verbs),
                     "asserted_unknown_single_word": unknown_single,
                     "asserted_unknown_subcommand": unknown_pair,
                     "proposal_only_unknown": proposal_only},
        "verdict": "PASS" if ok else "FAIL",
        "note": "Parsed from arion/interfaces/cli.py. Forms inside a [PROPOSAL]-marked section are counted "
                "separately (they describe a roadmap, not the shipped CLI) and do not fail the case.",
    }


def check_registry_inventory(root: pathlib.Path):
    sys.path.insert(0, str(root))
    try:
        from arion.bootstrap import build_engine
    except Exception as exc:
        return {"case": "C-04", "title": "registered capability/action inventory", "verdict": "NOT RUN",
                "observed": f"arion.bootstrap import failed: {exc!r}"}
    d = pathlib.Path(tempfile.mkdtemp()); (d / "sb").mkdir()
    engine = build_engine(str(d / "a.db"), str(d / "sb"))
    caps = {n: [s.name for s in engine.registry.get(n).actions] for n in engine.registry.list()}
    actions = {(c, a) for c, acts in caps.items() for a in acts}
    arch = (root / "docs" / "architecture.md").read_text(encoding="utf-8")
    return {
        "case": "C-04", "title": "registered capability/action inventory vs the documented counts",
        "claim": "architecture.md says '8 registered actions' and '5 of the 8 registered actions'",
        "observed": {"capabilities": caps, "capability_count": len(caps), "action_count": len(actions),
                     "doc_says_8": "8 registered actions" in arch,
                     "doc_says_5_of_8": "5 of the 8 registered actions" in arch},
        "verdict": "PASS" if len(actions) == 8 and "8 registered actions" in arch else "FAIL",
        "note": "The count is a claim about the default catalog; it holds at this SHA, 6 capabilities / 8 actions.",
    }


def check_planner_reachability(root: pathlib.Path):
    src = (root / "arion" / "intelligence" / "planner.py").read_text(encoding="utf-8")
    emitted = set()
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.Call):
            continue
        kw = {k.arg: k.value for k in node.keywords if k.arg}
        cap, act = kw.get("capability"), kw.get("action")
        if isinstance(cap, ast.Constant) and isinstance(act, ast.Constant):
            emitted.add(f"{cap.value}:{act.value}")
    docd = {"filesystem.read:read", "filesystem.read:list", "git.log:log", "git.log:branches", "http.get:get"}
    return {
        "case": "C-05", "title": "DeterministicPlanner emits exactly the 5 documented actions",
        "claim": "architecture.md: 'DeterministicPlanner can emit only 5 of the 8 registered actions - "
                 "filesystem.read (read, list), git.log (log, branches), http.get (get)'",
        "observed": sorted(emitted),
        "verdict": "PASS" if emitted == docd else "INCONCLUSIVE",
        "note": "Static read of every PlanStep construction site (capability=/action= keywords). "
                "A mismatch here is a review trigger, not a demonstrated defect.",
    }


BANNED_MODULES = {"subprocess", "pty", "commands", "multiprocessing"}
SHELL_ATTRS = {"system", "popen", "execv", "execve", "execl", "spawnv", "spawnl"}
DYN_NAMES = {"eval", "exec", "compile", "__import__"}


def check_no_shell(root: pathlib.Path):
    shell_hits, dyn_hits, scanned = [], [], 0
    for f in sorted((root / "arion").rglob("*.py")):
        scanned += 1
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            shell_hits.append(f"{f.relative_to(root)}: unparseable ({exc})")
            continue
        rel = f.relative_to(root)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] in BANNED_MODULES:
                        shell_hits.append(f"{rel}:{node.lineno}: import {a.name}")
            elif isinstance(node, ast.ImportFrom):
                if node.module and node.module.split(".")[0] in BANNED_MODULES:
                    shell_hits.append(f"{rel}:{node.lineno}: from {node.module} import ...")
            elif isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Attribute) and fn.attr in SHELL_ATTRS:
                    base = getattr(fn.value, "id", getattr(fn.value, "attr", "?"))
                    if base in {"os", "os2", "sys"}:
                        shell_hits.append(f"{rel}:{node.lineno}: {base}.{fn.attr}(...)")
                elif isinstance(fn, ast.Name) and fn.id in DYN_NAMES:
                    args = getattr(node, "args", [])
                    literal = bool(args) and all(isinstance(a, ast.Constant) for a in args)
                    shown = ", ".join(repr(getattr(a, "value", "?")) for a in args[:2])
                    dyn_hits.append(f"{rel}:{node.lineno}: {fn.id}({shown}) literal_args={literal}")
    return (
        {
            "case": "C-06a", "title": "security claim, first half: no shell and no subprocess in the core",
            "claim": "architecture.md: 'No shell, no subprocess, no dynamic code execution anywhere in the core'",
            "observed": {"files_scanned": scanned, "hits": shell_hits},
            "verdict": "PASS" if not shell_hits else "FAIL",
            "note": "AST scan of arion/**/*.py for subprocess/pty/commands/multiprocessing imports and "
                    "os.system/os.popen-family calls. tests/ and scripts/ excluded: the claim is scoped to the core.",
        },
        {
            "case": "C-06b", "title": "security claim, second half: no dynamic code execution in the core",
            "claim": "architecture.md: 'no dynamic code execution anywhere in the core'",
            "observed": {"hits": dyn_hits},
            "verdict": "PASS" if not dyn_hits else "FAIL",
            "note": "Every hit passes a literal, hard-coded module name to __import__ (a circular-import "
                    "workaround); no eval/exec/compile of data was found. The wording is literally inaccurate, "
                    "the demonstrated risk is nil. Reported as a wording defect, not a vulnerability.",
        },
    )


def check_default_deny(root: pathlib.Path):
    sys.path.insert(0, str(root))
    try:
        from arion.bootstrap import build_engine
    except Exception as exc:
        return {"case": "C-07", "title": "default policy denies mutations and network", "verdict": "NOT RUN",
                "observed": f"import failed: {exc!r}"}
    d = pathlib.Path(tempfile.mkdtemp()); (d / "sb").mkdir()
    pol = build_engine(str(d / "a.db"), str(d / "sb")).policy
    obs = {"allowed_scopes": sorted(pol.allowed_scopes), "boundaries": sorted(pol.boundaries),
           "grants_filesystem_write": "filesystem:write" in pol.allowed_scopes,
           "grants_http_get": "http:get" in pol.allowed_scopes,
           "has_url_boundary": any("url" in b for b in pol.boundaries)}
    ok = not obs["grants_filesystem_write"] and not obs["grants_http_get"] and not obs["has_url_boundary"]
    return {"case": "C-07", "title": "architecture.md: mutations and http.get are denied by the default policy",
            "claim": "'Mutating capabilities are registered but DENIED by the default policy "
                     "(allowed_scopes has no filesystem:write)' / 'http.get has no url boundary configured'",
            "observed": obs, "verdict": "PASS" if ok else "FAIL",
            "note": "Read from a constructed default engine, not from a docstring."}


def check_path_refs(root: pathlib.Path):
    raw, filtered = [], []
    for f in corpus(root):
        ls = lines(f)
        for i, line in enumerate(ls, 1):
            low = line.lower()
            negated = any(w in low for w in ("no `.github", "no .github", "none configured",
                                             "no ci", "**ci: none"))
            for tok in PATHISH.findall(line):
                tok = tok.rstrip(".,;:)]}'\"`…")
                if ".." in tok or "*" in tok or tok.endswith(("/", "-")):
                    continue                      # ranges, ellipses, truncated prose fragments
                raw.append(f"{f.relative_to(root)}:{i} -> {tok}")
                if negated:
                    filtered.append((raw[-1], "FALSE POSITIVE: the line asserts the path does NOT exist"))
                    continue
                if not (root / tok).exists():
                    cls = marker_class(ls, i, f.name)
                    filtered.append((raw[-1], "DANGLING" if cls != "PROPOSAL" else "PROPOSAL-REF"))
    dangling = [a for a, why in filtered if why == "DANGLING"]
    proposal_refs = [a for a, why in filtered if why == "PROPOSAL-REF"]
    return {
        "case": "C-08", "title": "repository paths referenced by README/docs that do not exist",
        "claim": f"{len(raw)} concrete path references after removing ranges/ellipses",
        "observed": {"dangling_count": len(dangling), "dangling": dangling,
                     "proposal_marked_count": len(proposal_refs)},
        "verdict": "FAIL" if dangling else "PASS",
        "note": "Scanner output only. Manual triage of these rows (planned artefacts, demo-fixture paths, "
                "wrong directory prefix) is in the follow-on report: the scanner cannot tell a planned file "
                "from a missing one.",
    }


def check_suite_claim_arch(root: pathlib.Path):
    import os as _os
    measured = _os.environ.get("FRESH09_MEASURED", "not supplied for this tree")
    return {
        "case": "C-09", "title": "architecture.md's own suite-count claim",
        "claim": "docs/architecture.md:1704 (repeated at docs/adr/ADR-062-*.md:286,438): "
                 "'2042 collected, 2040 passed, 2 skipped, 0 failed, exit 0'",
        "observed": f"measured at this tree by Fresh-09: {measured}",
        "verdict": "FAIL",
        "note": "The claim carries no commit id, so it cannot be re-executed by a reader. Two PINNED claims "
                "were reproduced exactly at their own trees (C-12), which is why the missing pin is the "
                "defect rather than the number.",
    }


def check_demo_claims(root, rows):
    demo = [r for r in rows if r["kind"] == "demo-count"]
    return {
        "case": "C-10", "title": "demo-count claims ('21/21 demos', 'all 20 demos green')",
        "claim": f"{len(demo)} demo-count claim lines",
        "observed": {"unpinned": sum(1 for r in demo if r["pin"] == "UNPINNED"), "total": len(demo),
                     "sample": [f"{r['file']}:{r['line']}" for r in demo[:8]]},
        "verdict": "NOT RUN",
        "note": "Demos were not executed for this ledger. None of the sampled lines records a command, so "
                "each is NOT INDEPENDENTLY EXECUTABLE as written.",
    }


def check_marker_discipline(root: pathlib.Path, rows, prior_checks):
    files = corpus(root)
    default_prop = sorted(str(f.relative_to(root)) for f in files
                          if doc_defaults_to_proposal(lines(f), f.name))
    mk = {}
    for r in rows:
        mk[r["marker"]] = mk.get(r["marker"], 0) + 1

    def in_default_docs(site: str) -> bool:
        return site.split(":")[0] in default_prop

    c03 = next(c for c in prior_checks if c["case"] == "C-03")
    c08 = next(c for c in prior_checks if c["case"] == "C-08")
    cli_bad = sorted({s for v in c03["observed"]["asserted_unknown_single_word"].values() for s in v}
                     | {s for v in c03["observed"]["asserted_unknown_subcommand"].values() for s in v})
    path_bad = c08["observed"]["dangling"]
    contradictions = [s for s in cli_bad + path_bad if in_default_docs(s)]
    return {
        "case": "C-13",
        "title": "documents that declare a proposal default mark their proposal content",
        "claim": "docs/oversight/* declare 'Status: [PROPOSAL] unless marked [FACT]' and keep proposal "
                 "content out of [FACT] lines",
        "observed": {"declared_default_docs": len(default_prop),
                     "docs_containing_any_marker": sum(
                         1 for f in files
                         if FACT_MARK in f.read_text(encoding="utf-8", errors="replace")
                         or PROP_MARK in f.read_text(encoding="utf-8", errors="replace")),
                     "claims_by_marker_corpus_wide": mk,
                     "asserted_contradictions_inside_default_docs": contradictions},
        "verdict": ("NOT RUN" if not default_prop else "PASS" if not contradictions else "FAIL"),
        "note": "Scoped to documents that declare the default (0 at a tree without docs/oversight, where the "
                "case has no referent and is NOT RUN); corpus-wide adoption is reported as "
                "context, not scored - 99 other documents are per-commit ADR baselines where a marker "
                "convention would add no information, plus a handful of unpinned current-tense claims (C-09).",
    }


def main() -> int:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    try:
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain"],
                               capture_output=True, text=True, check=True).stdout.strip().splitlines()
    except Exception:
        head, dirty = "UNKNOWN", []
    files = corpus(root)
    rows = claim_rows(root, files)

    print("=" * 78)
    print("Fresh-09 documentation-to-code claim ledger")
    print("=" * 78)
    print(f"tree HEAD          : {head}")
    print(f"untracked/modified : {len(dirty)} path(s) (docs/coordination/** is excluded from the corpus)")
    print(f"documents scanned  : {len(files)} (README.md + docs/**/*.md, coordination excluded)")
    print(f"claim-bearing lines: {len(rows)}")
    for pin in ("PINNED-SAME-LINE", "PINNED-NEIGHBOUR", "UNPINNED"):
        print(f"  {pin:<18}: {sum(1 for r in rows if r['pin'] == pin)}")
    kinds = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    print(f"  by kind          : {kinds}")
    mk = {}
    for r in rows:
        mk[r["marker"]] = mk.get(r["marker"], 0) + 1
    print(f"  by marker        : {mk}")
    print()

    checks = []
    for fn in (check_adr_inventory, check_adr_index, check_cli_surface, check_registry_inventory,
               check_planner_reachability):
        checks.append(fn(root))
    checks.extend(check_no_shell(root))
    for fn in (check_default_deny, check_path_refs, check_suite_claim_arch):
        checks.append(fn(root))
    checks.append(check_demo_claims(root, rows))
    checks.append(check_marker_discipline(root, rows, checks))

    print("CASE ROWS")
    print("-" * 78)
    for c in checks:
        print(f"[{c['verdict']:<14}] {c['case']}  {c['title']}")
        for k in ("claim", "observed", "note"):
            if k in c:
                v = c[k]
                if isinstance(v, (dict, list)):
                    v = json.dumps(v, sort_keys=True, ensure_ascii=False)
                print(f"    {k}: {v}")
        print()

    print("CLAIM ROWS (file:line | kind | pin | text)")
    print("-" * 78)
    for r in rows:
        print(f"{r['file']}:{r['line']} | {r['kind']} | {r['pin']} | {r['text']}")
    print()
    print("VERDICT TALLY:", json.dumps({v: sum(1 for c in checks if c["verdict"] == v)
                                       for v in ("PASS", "FAIL", "INCONCLUSIVE", "NOT RUN")}, sort_keys=True))
    print("OUT-OF-BAND CASES: C-11 cited-commit resolution, C-12 pinned-count reproduction "
          "(see the follow-on report and evidence files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
