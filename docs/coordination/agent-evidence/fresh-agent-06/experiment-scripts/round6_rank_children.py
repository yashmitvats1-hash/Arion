"""Fresh-06 Round 6 — risk-rank the child-spawning tests of a tree (read-only AST analysis).

usage: round6_rank_children.py <TREE> <OUT_TSV> <OUT_MD> [<GATE_MANIFEST_JSON>]

The inventory predicate is the one used since Round 5 (`scan_candidate.py`): a test counts
when a `subprocess.<run|Popen|check_call|check_output|call>` call is reachable from a
`test_*` function through at most six levels of same-module helper calls.

For every spawn site this resolves, as far as static analysis allows:
  * what the child runs (script / inline body / `-m` module) and whether that child can
    import `arion`;
  * whether the tree the child imported is proved (by the parent, or by the child itself);
  * whether the parent proves the child started / how it exited / what it produced;
  * whether the parent bounds its reads;
  * whether the gate asserts an ABSENCE (the shape a never-started child satisfies).

The risk rank is a triage order derived from those columns by the explicit rule printed in
the summary; it is not a proof.  Evidence-only; not a test; writes nothing into the tree.
"""
import ast
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT_MD = Path(sys.argv[3])
MANIFEST = Path(sys.argv[4]) if len(sys.argv) > 4 else None
SPAWN = {"run", "Popen", "check_call", "check_output", "call"}
GUARDS = ("_assert_child_tree", "_attest_child_tree")
ARION_IMPORT = re.compile(r"^\s*(import arion\b|from arion[\s.])", re.M)
TESTS_IMPORT = re.compile(r"(import_module\(\s*['\"]tests\.|spec_from_file_location\([^)]*tests[/\\])")
SELF_ATTEST = re.compile(r"(_attest_child_tree\(|child-import\.txt|attest)")


def func_map(tree):
    return {n.name: n for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def closure(fn, fmap, seen=None, depth=0):
    seen = seen if seen is not None else set()
    if fn.name in seen or depth > 6:
        return seen
    seen.add(fn.name)
    for node in ast.walk(fn):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
            if name and name in fmap and name != fn.name:
                closure(fmap[name], fmap, seen, depth + 1)
    return seen


def module_consts(tree):
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            out[n.targets[0].id] = n.value
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.value is not None:
            out[n.target.id] = n.value
    return out


def strip_wrappers(node, consts, depth=0):
    """Unwrap textwrap.dedent(x) / x.format(...) / x % y / a module constant."""
    if depth > 8 or node is None:
        return node
    if isinstance(node, ast.Call):
        f = node.func
        if isinstance(f, ast.Attribute) and f.attr == "format":
            return strip_wrappers(f.value, consts, depth + 1)
        if isinstance(f, ast.Attribute) and f.attr == "dedent" and node.args:
            return strip_wrappers(node.args[0], consts, depth + 1)
        if isinstance(f, ast.Name) and f.id in ("dedent", "textwrap", "str") and node.args:
            return strip_wrappers(node.args[0], consts, depth + 1)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return strip_wrappers(node.left, consts, depth + 1)
    if isinstance(node, ast.Name) and node.id in consts:
        return strip_wrappers(consts[node.id], consts, depth + 1)
    return node


def text_of(node, consts, depth=0):
    """Source text of an inline child body, with `{…}` for interpolated parts."""
    if depth > 8 or node is None:
        return None
    node = strip_wrappers(node, consts)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        parts = []
        for v in node.values:
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                parts.append(v.value)
            else:
                parts.append("{…}")
        return "".join(parts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = text_of(node.left, consts, depth + 1), text_of(node.right, consts, depth + 1)
        if a is not None and b is not None:
            return a + b
    return None


def script_path(node, consts, depth=0):
    if depth > 6 or node is None:
        return None
    node = strip_wrappers(node, consts)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value if node.value.endswith(".py") else None
    if isinstance(node, ast.BinOp):
        try:
            s = ast.unparse(node)
        except Exception:
            return None
        parts = [a or b for a, b in re.findall(r"'([^']*)'|\"([^\"]*)\"", s)]
        if not parts or not parts[-1].endswith(".py"):
            return None
        if "parent.parent" in s:
            return "/".join(parts)
        if ".parent" in s:
            return "<testdir>/" + "/".join(parts)
        return "/".join(parts)
    return None


def local_assignments(fn):
    out = defaultdict(list)
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    out[t.id].append(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            out[node.target.id].append(node.value)
    return out


def param_names(fn):
    a = fn.args
    return [x.arg for x in (a.posonlyargs + a.args + a.kwonlyargs)]


def calls_to(fn_name, fns):
    out = []
    for f in fns:
        for node in ast.walk(f):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == fn_name:
                out.append((f, node))
    return out


def resolve_name(name, owner, consts, fmap, fns, depth=0):
    """Resolve a Name used as the inline child body (constant, local, or helper parameter)."""
    if depth > 4:
        return None
    if name in consts:
        return text_of(consts[name], consts, depth + 1)
    owner_fn = fmap.get(owner)
    if owner_fn is not None:
        for value in local_assignments(owner_fn).get(name, []):
            t = text_of(value, consts, depth + 1)
            if t is not None:
                return t
        params = param_names(owner_fn)
        if name in params:
            idx = params.index(name)
            for caller, call in calls_to(owner, fns):
                arg = None
                if idx < len(call.args):
                    arg = call.args[idx]
                else:
                    for kw in call.keywords:
                        if kw.arg == name:
                            arg = kw.value
                if arg is None:
                    continue
                if isinstance(arg, ast.Name):
                    t = resolve_name(arg.id, caller.name, consts, fmap, fns, depth + 1)
                else:
                    t = text_of(arg, consts, depth + 1)
                if t is not None:
                    return t
    return None


def elem_list(node, consts):
    if isinstance(node, (ast.List, ast.Tuple)):
        return list(node.elts)
    if isinstance(node, ast.Name) and isinstance(consts.get(node.id), (ast.List, ast.Tuple)):
        return list(consts[node.id].elts)
    return []


def classify_spawn(call, owner, consts, fmap, fns):
    cmd = call.args[0] if call.args else None
    if cmd is None:
        for kw in call.keywords:
            if kw.arg in ("args", "cmd"):
                cmd = kw.value
    elts = elem_list(cmd, consts)
    info = {"kind": "unknown", "script": "", "module": "", "text": "", "resolved": False}
    for i, e in enumerate(elts):
        if isinstance(e, ast.Constant) and e.value == "-c" and i + 1 < len(elts):
            info["kind"] = "inline"
            nxt = elts[i + 1]
            t = text_of(nxt, consts)
            if t is None and isinstance(nxt, ast.Name):
                t = resolve_name(nxt.id, owner, consts, fmap, fns)
            if t is not None:
                info["text"], info["resolved"] = t, True
        if isinstance(e, ast.Constant) and e.value == "-m" and i + 1 < len(elts):
            info["kind"] = "module"
            m = elts[i + 1]
            info["module"] = m.value if isinstance(m, ast.Constant) else ast.unparse(m)
    if info["kind"] == "unknown":
        sp = script_path(cmd, consts)
        if sp is None:
            # commands built as [sys.executable, WORKER, *argv]: look at every element
            for e in elts:
                sp = script_path(e, consts)
                if sp:
                    break
        if sp:
            info["kind"], info["script"] = "script", sp
    return info


def child_imports_arion(info):
    """(imports_arion | None, child source text)"""
    if info["kind"] == "module":
        return info["module"].startswith("arion"), ""
    if info["kind"] == "script":
        target = ROOT / info["script"]
        if target.is_file():
            s = target.read_text(encoding="utf-8")
            return bool(ARION_IMPORT.search(s)), s
        return False, ""
    if info["kind"] == "inline" and info["text"]:
        t = info["text"]
        if ARION_IMPORT.search(t) or TESTS_IMPORT.search(t):
            return True, t
        if re.search(r"(spec_from_file_location\(|import_module\(|runpy\.)", t):
            # the child loads a module by path (often the test module itself); whether
            # that module imports arion is not decidable from the child text alone
            return "transitive", t
        return False, t
    return None, ""


def unparse(node):
    try:
        return ast.unparse(node)
    except Exception:
        return ""


def is_absence(node):
    """Structural: does this assertion say something did NOT happen / is empty / is unchanged?"""
    for n in ast.walk(node):
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            return True
        if isinstance(n, ast.Compare):
            for op, cmp in zip(n.ops, n.comparators):
                if isinstance(op, ast.Eq):
                    if isinstance(cmp, ast.Constant) and cmp.value in (0, None, "", b""):
                        return True
                    if isinstance(cmp, (ast.List, ast.Dict, ast.Set)) and not getattr(cmp, "elts", None) \
                            and not getattr(cmp, "keys", None):
                        return True
                    if isinstance(cmp, ast.Name) and cmp.id in ("before", "BEFORE", "baseline"):
                        return True
                    if isinstance(cmp, ast.Call) and isinstance(cmp.func, ast.Name) and cmp.func.id in ("set", "list", "tuple") \
                            and not cmp.args:
                        return True
                if isinstance(op, ast.NotIn):
                    return True
    return False


rows = []
any_spawn_files = set()
for path in sorted((ROOT / "tests").rglob("*.py")):
    rel = path.relative_to(ROOT).as_posix()
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    fmap = func_map(tree)
    consts = module_consts(tree)
    if re.search(r"subprocess\.(run|Popen|check_call|check_output|call)\(", src):
        any_spawn_files.add(rel)
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name.startswith("test_")]:
        names = closure(fn, fmap)
        fns = [fmap[n] for n in names if n in fmap]
        sites = []
        for name in sorted(names):
            owner = fmap.get(name)
            if owner is None:
                continue
            for node in ast.walk(owner):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                        and node.func.attr in SPAWN and isinstance(node.func.value, ast.Name) \
                        and node.func.value.id == "subprocess":
                    sites.append((name if name != fn.name else "", node))
        if not sites:
            continue
        closure_src = "\n".join(unparse(f) for f in fns)
        guards = sorted({g for g in GUARDS if re.search(rf"\b{g}\(", closure_src)})
        parent_reads_tree = "arion.__file__" in closure_src
        parent_reads_marker = bool(re.search(r"(child-import\.txt|attest)", closure_src))
        exit_asserted = bool(re.search(
            r"(returncode\s*(==|!=|in\b|is\b)|\.poll\(\)\s*(is|==|!=)|check\s*=\s*True)", closure_src))
        output_asserted = bool(re.search(
            r"(\.stdout\b|\.stderr\b|json\.loads\(|_read_json\(|\b_out\[|\bout\[|\brow\[|\brows\[)", closure_src))
        readline_sites = len(re.findall(r"\.readline\(\)|\.stdout\.read\(", closure_src))
        unbounded_read = readline_sites > 0 and not re.search(r"(selectors|select\.select)", closure_src)
        absence_hits = [unparse(a.test)[:110] for a in ast.walk(fn)
                        if isinstance(a, ast.Assert) and is_absence(a.test)]
        absence = bool(absence_hits)
        for helper, node in sites:
            info = classify_spawn(node, helper or fn.name, consts, fmap, fns)
            imports, child_text = child_imports_arion(info)
            writes_proof = bool(re.search(r"(__file__|attest)", child_text)) and imports is True
            self_attests = bool(SELF_ATTEST.search(child_text)) and imports is True and info["kind"] == "script"
            if guards:
                proof = "guarded"
            elif writes_proof and parent_reads_tree and parent_reads_marker:
                proof = "attested"
            elif self_attests:
                proof = "child_self_attests"
            else:
                proof = "none"
            timeout_kw = any(kw.arg == "timeout" for kw in node.keywords)
            child_proved = exit_asserted or output_asserted
            if imports is False:
                rank, why = "LOW", "child never imports arion"
            elif imports == "transitive":
                rank, why = "MEDIUM", "child loads a module by path; its arion import is transitive"
            elif proof != "none":
                if unbounded_read:
                    rank, why = "MEDIUM", "tree proof present; unbounded child read"
                elif not child_proved:
                    rank, why = "MEDIUM", "tree proof present; child start/exit/output not asserted"
                else:
                    rank, why = "LOW", "tree proof + child start/exit/output asserted"
            else:
                if absence or not child_proved:
                    rank = "HIGH"
                    why = ("no tree proof and an absence assertion a dead or wrong-tree child satisfies"
                           if absence else "no tree proof and the child's start/exit/output is never asserted")
                else:
                    rank, why = "MEDIUM", "no tree proof; child start/exit/output asserted, no absence assertion"
            if unbounded_read and rank == "LOW":
                rank, why = "MEDIUM", "unbounded child read"
            rows.append({
                "rank": rank, "why": why, "file": rel, "node_id": f"{rel}::{fn.name}",
                "line": node.lineno, "helper": helper, "site": "subprocess." + node.func.attr,
                "child": (info["script"] or info["module"] or ("inline" if info["kind"] == "inline" else "?"))
                         + ("" if info["resolved"] or info["kind"] != "inline" else " (unresolved)"),
                "child_imports_arion": ("yes" if imports is True else "no" if imports is False
                                        else "transitive" if imports == "transitive" else "unknown"),
                "tree_proof": proof, "exit_asserted": exit_asserted, "output_asserted": output_asserted,
                "spawn_timeout_kw": timeout_kw, "readline_sites": readline_sites,
                "unbounded_read": unbounded_read, "absence_assert": absence,
                "absence_examples": " | ".join(absence_hits[:2]),
                "in_manifest": "",
            })

manifest_named = set()
if MANIFEST and MANIFEST.is_file():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for g in data.get("gates", []):
        nid = g.get("pytest_node_id")
        if nid:
            manifest_named.add(nid.split("[", 1)[0])
for r in rows:
    r["in_manifest"] = "yes" if r["node_id"] in manifest_named else "no"

cols = ["rank", "file", "node_id", "line", "helper", "site", "child", "child_imports_arion",
        "tree_proof", "exit_asserted", "output_asserted", "spawn_timeout_kw", "readline_sites",
        "unbounded_read", "absence_assert", "in_manifest", "why", "absence_examples"]
order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
with OUT.open("w", encoding="utf-8") as fh:
    fh.write("\t".join(cols) + "\n")
    for r in sorted(rows, key=lambda r: (order[r["rank"]], r["file"], r["line"], r["node_id"])):
        fh.write("\t".join(str(r[c]) for c in cols) + "\n")

tests = {r["node_id"] for r in rows}
by_rank = defaultdict(set)
for r in rows:
    by_rank[r["rank"]].add(r["node_id"])
files = {r["file"] for r in rows}
proof_tests = {r["node_id"] for r in rows if r["tree_proof"] != "none"}
proof_files = {r["file"] for r in rows if r["tree_proof"] != "none"}
proof_by_class = defaultdict(set)
for r in rows:
    proof_by_class[r["tree_proof"]].add(r["node_id"])
imports_yes = {r["node_id"] for r in rows if r["child_imports_arion"] == "yes"}
imports_no = {r["node_id"] for r in rows if r["child_imports_arion"] == "no"}
imports_transitive = {r["node_id"] for r in rows if r["child_imports_arion"] == "transitive"}
imports_unknown = {r["node_id"] for r in rows if r["child_imports_arion"] == "unknown"}
unresolved_sites = sum(1 for r in rows if r["child"].endswith("(unresolved)"))
named = {r["node_id"] for r in rows if r["in_manifest"] == "yes"}
named_files = {r["file"] for r in rows if r["in_manifest"] == "yes"}

lines = []
lines.append("| measure | value |")
lines.append("|---|---:|")
lines.append(f"| spawn sites | {len(rows)} |")
lines.append(f"| spawning tests | {len(tests)} |")
lines.append(f"| files with a spawning test (Round-5 predicate) | {len(files)} |")
lines.append(f"| files containing any subprocess spawn call (any function or fixture) | {len(any_spawn_files)} |")
lines.append(f"| tests whose child can import `arion` | {len(imports_yes)} |")
lines.append(f"| tests whose child cannot import `arion` (static) | {len(imports_no)} |")
lines.append(f"| tests whose child loads a module by path (arion import transitive) | {len(imports_transitive)} |")
lines.append(f"| tests whose child body could not be resolved statically | {len(imports_unknown)} |")
lines.append(f"| unresolved spawn sites | {unresolved_sites} |")
for cls in ("guarded", "attested", "child_self_attests", "none"):
    lines.append(f"| tests with tree proof `{cls}` | {len(proof_by_class[cls])} |")
lines.append(f"| tests with any tree proof | {len(proof_tests)} |")
lines.append(f"| files with any tree proof | {len(proof_files)} |")
lines.append(f"| tests asserting an absence (structural) | {len({r['node_id'] for r in rows if r['absence_assert']})} |")
lines.append(f"| tests with an unbounded child read (heuristic) | {len({r['node_id'] for r in rows if r['unbounded_read']})} |")
lines.append(f"| tests that never assert the child's exit status or output | {len({r['node_id'] for r in rows if not (r['exit_asserted'] or r['output_asserted'])})} |")
lines.append(f"| tests named in the gate manifest | {len(named)} |")
lines.append(f"| files named in the gate manifest | {len(named_files)} |")
for rank in ("HIGH", "MEDIUM", "LOW"):
    lines.append(f"| tests ranked {rank} | {len(by_rank[rank])} |")
lines.append("")
lines.append("Rank rule (static only): child cannot import `arion` -> LOW; child loads a module by path -> "
             "MEDIUM. Tree proof present -> LOW (MEDIUM if the read is "
             "unbounded or the child's exit/output is never asserted). No tree proof -> HIGH if the gate asserts "
             "an absence or never asserts the child's exit status/output, otherwise MEDIUM. Any unbounded child "
             "read lifts LOW to MEDIUM.")
lines.append("")
lines.append("| file | tests | sites | tree proof | unbounded read | in manifest |")
lines.append("|---|---:|---:|---|---|---|")
per_file = defaultdict(list)
for r in rows:
    per_file[r["file"]].append(r)
for f in sorted(per_file):
    rs = per_file[f]
    lines.append(f"| `{f}` | {len({r['node_id'] for r in rs})} | {len(rs)} | "
                 f"{'yes' if any(r['tree_proof'] != 'none' for r in rs) else 'no'} | "
                 f"{'yes' if any(r['unbounded_read'] for r in rs) else 'no'} | "
                 f"{'yes' if any(r['in_manifest'] == 'yes' for r in rs) else 'no'} |")
OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

print(f"sites={len(rows)} tests={len(tests)} files={len(files)} any_spawn_files={len(any_spawn_files)}")
print(f"imports_arion yes={len(imports_yes)} no={len(imports_no)} transitive={len(imports_transitive)} "
      f"unknown={len(imports_unknown)} unresolved_sites={unresolved_sites}")
print("tree proof by class: " + ", ".join(f"{k}={len(v)}" for k, v in sorted(proof_by_class.items())))
print(f"manifest-named tests={len(named)} files={len(named_files)}")
for rank in ("HIGH", "MEDIUM", "LOW"):
    print(f"{rank}: {len(by_rank[rank])} tests")
