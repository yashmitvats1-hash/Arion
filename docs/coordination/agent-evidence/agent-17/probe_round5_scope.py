#!/usr/bin/env python3
"""Read-only source inventory for Agent 17's Round 5 scope check.

Run from the repository root:
    python3 docs/coordination/agent-evidence/agent-17/probe_round5_scope.py

Reads Git blobs only; does not import or execute Arion code and is not a test.
"""
from __future__ import annotations

import ast
import json
import subprocess

MAIN = "77dad38ed05e4992a471f86c205a626e96ab81a0"
CANDIDATE = "5c505a413de867d485a53ad8d66da5bd097cb9c2"


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def blob(sha: str, path: str) -> str:
    return subprocess.check_output(["git", "show", f"{sha}:{path}"], text=True)


def capability_inventory(sha: str) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    paths = git("ls-tree", "-r", "--name-only", sha, "arion/capabilities").splitlines()
    for path in paths:
        if not path.endswith(".py"):
            continue
        module = ast.parse(blob(sha, path), filename=path)
        for node in module.body:
            if not isinstance(node, ast.ClassDef):
                continue
            capability = None
            actions: list[str] = []
            for item in node.body:
                if not isinstance(item, (ast.Assign, ast.AnnAssign)):
                    continue
                targets = item.targets if isinstance(item, ast.Assign) else [item.target]
                value = item.value
                if any(isinstance(t, ast.Name) and t.id == "name" for t in targets):
                    if isinstance(value, ast.Constant) and isinstance(value.value, str):
                        capability = value.value
                if (any(isinstance(t, ast.Name) and t.id == "actions" for t in targets)
                        and isinstance(value, ast.List)):
                    for entry in value.elts:
                        if not isinstance(entry, ast.Call):
                            continue
                        if not isinstance(entry.func, ast.Name) or entry.func.id != "ActionSpec":
                            continue
                        for kw in entry.keywords:
                            if kw.arg == "name" and isinstance(kw.value, ast.Constant):
                                if isinstance(kw.value.value, str):
                                    actions.append(kw.value.value)
            if capability:
                result[capability] = sorted(actions)
    return result


def forbidden_direct_constructs(sha: str) -> tuple[int, list[dict[str, object]]]:
    paths = git("ls-tree", "-r", "--name-only", sha, "arion").splitlines()
    py_paths = [p for p in paths if p.endswith(".py")]
    found: list[dict[str, object]] = []
    parse_errors: list[dict[str, object]] = []
    for path in py_paths:
        try:
            tree = ast.parse(blob(sha, path), filename=path)
        except SyntaxError as exc:
            parse_errors.append({"path": path, "line": exc.lineno, "error": str(exc)})
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] == "subprocess":
                        found.append({"path": path, "line": node.lineno, "construct": "import subprocess"})
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] == "subprocess":
                    found.append({"path": path, "line": node.lineno, "construct": "from subprocess import"})
            elif isinstance(node, ast.Call):
                fn = node.func
                name = (fn.id if isinstance(fn, ast.Name) else
                        f"{fn.value.id}.{fn.attr}" if isinstance(fn, ast.Attribute)
                        and isinstance(fn.value, ast.Name) else "")
                if name in {
                    "os.system", "os.popen", "subprocess.run", "subprocess.Popen",
                    "subprocess.call", "subprocess.check_call",
                    "subprocess.check_output", "eval", "exec", "Popen",
                }:
                    found.append({"path": path, "line": node.lineno, "construct": f"call {name}"})
                for kw in node.keywords:
                    if (kw.arg == "shell" and isinstance(kw.value, ast.Constant)
                            and kw.value.value is True):
                        found.append({"path": path, "line": node.lineno, "construct": "shell=True"})
    return len(py_paths), {"syntax_errors": parse_errors, "constructs": found}


def main() -> None:
    main_tree = git("rev-parse", f"{MAIN}^{{tree}}")
    candidate_tree = git("rev-parse", f"{CANDIDATE}^{{tree}}")
    changes = git("diff", "--name-status", MAIN, CANDIDATE, "--", "arion").splitlines()
    new_modules = [line.split("\t", 1)[1] for line in changes
                   if line.startswith("A\t") and line.endswith(".py")]
    numstat = git("diff", "--numstat", MAIN, CANDIDATE, "--", "arion").splitlines()
    additions = deletions = 0
    for line in numstat:
        fields = line.split("\t")
        if len(fields) >= 2 and fields[0].isdigit() and fields[1].isdigit():
            additions += int(fields[0]); deletions += int(fields[1])
    py_count, scan = forbidden_direct_constructs(CANDIDATE)
    main_caps = capability_inventory(MAIN)
    candidate_caps = capability_inventory(CANDIDATE)
    result = {
        "main_sha": MAIN,
        "candidate_sha": CANDIDATE,
        "main_tree": main_tree,
        "candidate_tree": candidate_tree,
        "arion_changed_paths": len(changes),
        "arion_additions": additions,
        "arion_deletions": deletions,
        "arion_changes": changes,
        "new_python_modules": new_modules,
        "capabilities_main": main_caps,
        "capabilities_candidate": candidate_caps,
        "capability_inventories_identical": main_caps == candidate_caps,
        "capability_count": len(candidate_caps),
        "action_count": sum(len(actions) for actions in candidate_caps.values()),
        "candidate_python_files_scanned": py_count,
        "syntax_errors": scan["syntax_errors"],
        "direct_execution_constructs_in_scanner_set": scan["constructs"],
        "note": "Static Git-blob inventory only. Does not import/run Arion, execute tests, or rule out aliased/dynamic behavior.",
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
