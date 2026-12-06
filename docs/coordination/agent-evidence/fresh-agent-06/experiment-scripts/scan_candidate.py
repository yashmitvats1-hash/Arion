"""Fresh-06 candidate census (read-only AST scan). Evidence-only; not a test."""
import ast, json, re, sys
from pathlib import Path

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
NAME_RE = re.compile(r"subprocess|cross_?process|processes|multi_process", re.I)
SPAWN = {"run", "Popen", "check_call", "check_output", "call"}


def func_map(tree):
    # every function/method in the file, by name (helpers may be nested or methods)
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


def spawn_sites(fn, fmap):
    out = []
    for name in closure(fn, fmap):
        if name not in fmap:
            continue
        for node in ast.walk(fmap[name]):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr in SPAWN and isinstance(node.func.value, ast.Name) \
                    and node.func.value.id == "subprocess":
                out.append((node.lineno, "subprocess." + node.func.attr, node))
    return sorted(out, key=lambda x: x[0])


def cmd_kind(call, fmap):
    """Classify the child command of a spawn call."""
    texts = []
    for node in ast.walk(call):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            texts.append(node.value)
        if isinstance(node, ast.Name) and node.id in fmap:
            pass
    joined = " ".join(texts)
    kinds = []
    for script in ("_scheduler_multi_worker.py", "_scheduler_restart_worker.py", "_lock_demo_worker.py"):
        if script in joined:
            kinds.append("scripts/" + script)
    if '"-c"' in joined or "'-c'" in joined:
        kinds.append("inline -c")
    if '"-m"' in joined or "'-m'" in joined:
        kinds.append("-m module")
    if not kinds:
        # the command is built in a helper/constant we cannot see literally
        kinds.append("unclassified:" + (texts[0][:40] if texts else "?"))
    return ",".join(sorted(set(kinds)))


rows, mismatches, kinds = [], [], {}
for path in sorted((ROOT / "tests").rglob("*.py")):
    rel = path.relative_to(ROOT).as_posix()
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    fmap = func_map(tree)
    imports_subprocess = "import subprocess" in src
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name.startswith("test_")]:
        node_id = f"{rel}::{fn.name}"
        sites = spawn_sites(fn, fmap)
        if sites:
            for line, site, call in sites:
                rows.append((rel, node_id, line, site, cmd_kind(call, fmap)))
            kinds[node_id] = sorted({k for _, _, c in sites for k in cmd_kind(c, fmap).split(",")})
        elif NAME_RE.search(fn.name):
            note = ("name suggests a child process; no child spawned" if imports_subprocess
                    else "no subprocess import in file")
            mismatches.append((rel, fn.name, fn.lineno, note))

with OUT.open("w", encoding="utf-8") as fh:
    fh.write("file\tnode_id\tline\tspawn_site\tchild_kind\n")
    for r in rows:
        fh.write("\t".join(str(x) for x in r) + "\n")

print("spawn rows:", len(rows), "distinct tests:", len({r[1] for r in rows}),
      "files:", len({r[0] for r in rows}))
print("mismatches:", len(mismatches))
for m in mismatches:
    print("   ", "\t".join(str(x) for x in m))
kc = {}
for nid, ks in kinds.items():
    for k in ks:
        kc[k] = kc.get(k, 0) + 1
print("child kinds (tests):")
for k, v in sorted(kc.items(), key=lambda x: -x[1]):
    print(f"   {v:4d}  {k}")
