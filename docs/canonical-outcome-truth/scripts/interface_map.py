#!/usr/bin/env python
"""Agent-20 interface dependency map — machine-readable extraction.

For every candidate ref this script records, without checking anything out:

  * files changed / added / removed against ``main`` (production code, tests,
    scripts, docs, other),
  * for every changed or added Python file: the ``arion.*`` modules it imports
    and the names it imports from them (the interface it depends on),
  * for every changed production file: the top-level functions / classes /
    constants whose definition hunk changed,
  * the overlap matrix (which production files more than one candidate
    changes) and the event-kind / schema deltas that need a shared decision.

Output: ``results/interface_dependencies.json``. Read-only: it uses
``git diff`` / ``git show`` on the local object store.

    python docs/canonical-outcome-truth/scripts/interface_map.py
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parents[2]
RESULTS = SCRIPTS.parent / "results"
BASE = "main"

REFS = {
    "pr21": ("origin/arena/82c68d7f-arion", "PR #21 hostile-input harness"),
    "pr25": ("origin/arena/8f47cc1a-arion", "PR #25 F05 + crash-safety"),
    "pr27": ("origin/arena/54b03334-arion", "PR #27 CI dependency lock"),
    "pr28": ("origin/arena/39a8d010-arion", "PR #28 integration report + e2e gate"),
    "pr29": ("origin/arena/9ec54f5d-arion", "PR #29 resource layer + memory guards"),
    "pr30": ("origin/arena/851b650e-arion", "PR #30 851b650e: issue-18 fixes + memory layer"),
    "agent3": ("origin/arena/b359d664-arion", "Agent 3 review (docs/evidence)"),
    "agent4": ("origin/arena/774aeba4-arion", "Agent 4 review + R-01 gates"),
    "agent10": ("origin/arena/b976ac2b-arion", "Agent 10 invariant gate + review"),
    "agent12": ("origin/arena/6e25153b-arion", "Agent 12 bounded collaboration"),
    "9589780": ("9589780", "851b650e before PR #30 (Round 1 tip)"),
}

HUNK = re.compile(r"^@@ .*? @@ ?(.*)$")


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout


def classify(path: str) -> str:
    if path.startswith("arion/"):
        return "production"
    if path.startswith("tests/"):
        return "tests"
    if path.startswith("scripts/"):
        return "scripts"
    if path.startswith("docs/") or path.endswith(".md"):
        return "docs"
    return "other"


def arion_imports(source: str) -> dict[str, list[str]]:
    """``{module: [names]}`` for every ``arion.*`` import in a module."""
    imports: dict[str, set[str]] = {}
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("arion"):
            names = {a.name for a in node.names}
            imports.setdefault(node.module, set()).update(names)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("arion"):
                    imports.setdefault(alias.name, set()).add("*module*")
    return {module: sorted(names) for module, names in sorted(imports.items())}


def changed_defs(ref: str, path: str) -> list[str]:
    diff = git("diff", "-U0", BASE, ref, "--", path)
    found: list[str] = []
    for line in diff.splitlines():
        match = HUNK.match(line)
        if match and match.group(1).strip():
            found.append(match.group(1).strip())
    return sorted(set(found))


def main() -> None:
    base_events = set(re.findall(r'"([a-z][a-z0-9_.]+)"',
                                 git("show", f"{BASE}:arion/observability/events.py")))
    report: dict[str, dict] = {"base": BASE, "base_commit": git("rev-parse", "--short", BASE),
                               "candidates": {}}
    owners: dict[str, list[str]] = {}
    for label, (ref, title) in REFS.items():
        commit = git("rev-parse", "--short", ref)
        status = git("diff", "--name-status", BASE, ref).splitlines()
        files: dict[str, list[dict]] = {}
        for line in status:
            parts = line.split("\t")
            code, path = parts[0], parts[-1]
            files.setdefault(classify(path), []).append({"path": path, "status": code})
        entry: dict = {"ref": ref, "commit": commit, "title": title,
                       "merge_base_is_main": git("merge-base", BASE, ref).startswith(
                           git("rev-parse", BASE)),
                       "files": files}
        # production: changed definitions + imports of the new version
        prod: list[dict] = []
        for item in files.get("production", []):
            path, code = item["path"], item["status"]
            record = {"path": path, "status": code}
            if code != "D" and path.endswith(".py"):
                source = git("show", f"{ref}:{path}")
                record["imports"] = arion_imports(source)
            if code == "M":
                record["changed_defs"] = changed_defs(ref, path)
                owners.setdefault(path, []).append(label)
            elif code == "A":
                owners.setdefault(path, []).append(label)
            prod.append(record)
        entry["production"] = prod
        # tests: which production interfaces the new/changed tests import
        tests: list[dict] = []
        for item in files.get("tests", []):
            path, code = item["path"], item["status"]
            if code == "D" or not path.endswith(".py"):
                continue
            tests.append({"path": path, "status": code,
                          "imports": arion_imports(git("show", f"{ref}:{path}"))})
        entry["tests"] = tests
        # event kinds and schema statements
        try:
            events = set(re.findall(r'"([a-z][a-z0-9_.]+)"',
                                    git("show", f"{ref}:arion/observability/events.py")))
            entry["event_kinds_added"] = sorted(events - base_events)
            entry["event_kinds_removed"] = sorted(base_events - events)
        except SystemExit:
            entry["event_kinds_added"] = []
        schema = []
        for item in files.get("production", []):
            if item["status"] == "D" or not item["path"].endswith(".py"):
                continue
            diff = git("diff", "-U0", BASE, ref, "--", item["path"])
            for line in diff.splitlines():
                if line.startswith("+") and re.search(
                        r"CREATE TABLE|ALTER TABLE|ADD COLUMN|CREATE INDEX", line, re.I):
                    schema.append({"path": item["path"], "sql": line[1:].strip()[:200]})
        entry["schema_changes"] = schema
        shortstat = git("diff", "--shortstat", BASE, ref).strip()
        entry["shortstat"] = shortstat
        report["candidates"][label] = entry
    report["production_overlap"] = {path: sorted(labels) for path, labels in sorted(owners.items())
                                    if len(labels) > 1}
    report["production_single_owner"] = {path: labels[0] for path, labels in sorted(owners.items())
                                         if len(labels) == 1}
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / "interface_dependencies.json"
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    for label, entry in report["candidates"].items():
        counts = {k: len(v) for k, v in entry["files"].items()}
        print(f"{label:8s} {entry['commit']:8s} {entry['shortstat'] or '(no change)'}  {counts}"
              f"  events+{len(entry.get('event_kinds_added', []))} schema+{len(entry['schema_changes'])}")
    print("overlap:", json.dumps(report["production_overlap"], indent=1))


if __name__ == "__main__":
    sys.exit(main())
