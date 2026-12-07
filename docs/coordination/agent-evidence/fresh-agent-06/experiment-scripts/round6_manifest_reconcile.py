"""Fresh-06 Round 6 — reconcile Agent 27's gate manifest to the node IDs a declared-mode
run of the frozen pin actually collects and reports.

usage: round6_manifest_reconcile.py <MANIFEST_JSON> <JUNIT_XML> <TREE> <OUT_TSV> <OUT_MD>

The manifest is read-only input (it lives on Agent 27's branch, not on the pin). The
JUnit XML is produced by round6_fullsuite.sh in the declared mode (M-CLEAN / Fresh-07's
RSM-1: venv with pytest only, project not installed, pytest started from the checkout root,
PYTHONPATH removed). Nothing here is CI: the XML is a local run.
"""
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

MANIFEST, JUNIT, TREE = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
OUT, OUT_MD = Path(sys.argv[4]), Path(sys.argv[5])

data = json.loads(MANIFEST.read_text(encoding="utf-8"))
gates = data["gates"]

root = ET.parse(JUNIT).getroot()
cases = list(root.iter("testcase"))


def path_of(classname: str) -> str:
    return classname.replace(".", "/") + ".py"


collected = {}          # node id -> (classname, outcome)
by_file = defaultdict(list)
for tc in cases:
    cls, name = tc.get("classname") or "", tc.get("name") or ""
    outcome = "passed"
    if tc.find("failure") is not None:
        outcome = "failed"
    elif tc.find("error") is not None:
        outcome = "error"
    elif tc.find("skipped") is not None:
        outcome = "skipped"
    node = f"{path_of(cls)}::{name}"
    collected[node] = (cls, outcome)
    by_file[path_of(cls)].append(node)

rows = []
named_nodes = set()
for g in gates:
    nid = g.get("pytest_node_id")
    jid = g.get("junit_id")
    status = g.get("status")
    if nid is None:
        verdict = "null_node_id"
    elif nid in collected:
        verdict = "collects"
        named_nodes.add(nid)
    else:
        verdict = "does_not_collect"
    # junit_id must be the module-qualified form of the same node
    if nid is not None and jid is not None:
        cls = nid.split("::", 1)[0].removesuffix(".py").replace("/", ".")
        expected = f"{cls}::{nid.split('::', 1)[1]}"
        junit_ok = "ok" if expected == jid else "mismatch"
    elif nid is None and jid is None:
        junit_ok = "both_null"
    else:
        junit_ok = "one_null"
    file_exists = (TREE / nid.split("::", 1)[0]).is_file() if nid else None
    rows.append({
        "gate_id": g.get("gate_id"), "group": g.get("group"), "status": status,
        "required_for_release": g.get("required_for_release"), "pytest_node_id": nid or "",
        "junit_id": jid or "", "junit_id_check": junit_ok, "file_present_on_pin": file_exists,
        "verdict": verdict, "outcome_in_run": collected.get(nid, ("", ""))[1] if nid else "",
    })

cols = ["gate_id", "group", "status", "required_for_release", "verdict", "outcome_in_run",
        "file_present_on_pin", "junit_id_check", "pytest_node_id", "junit_id"]
with OUT.open("w", encoding="utf-8") as fh:
    fh.write("\t".join(cols) + "\n")
    for r in rows:
        fh.write("\t".join("" if r[c] is None else str(r[c]) for c in cols) + "\n")

verdicts = Counter(r["verdict"] for r in rows)
status_by_verdict = Counter((r["status"], r["verdict"]) for r in rows)
junit_checks = Counter(r["junit_id_check"] for r in rows)
outcomes = Counter(r["outcome_in_run"] for r in rows if r["verdict"] == "collects")

# files the manifest names (through a non-null node id) and what else they collect
manifest_files = sorted({r["pytest_node_id"].split("::", 1)[0] for r in rows if r["pytest_node_id"]})
present_files = [f for f in manifest_files if f in by_file]
absent_files = [f for f in manifest_files if f not in by_file]
unreferenced = {}
for f in present_files:
    extra = sorted(n for n in by_file[f] if n not in named_nodes)
    if extra:
        unreferenced[f] = extra

# the skip policy against the skips this run actually produced
skips = sorted(n for n, (_, o) in collected.items() if o == "skipped")
allowed = data.get("sole_release_allowed_skip")
forbidden = data.get("forbidden_release_patterns", [])


def matches(node, pattern):
    import fnmatch
    cls, name = collected[node][0], node.split("::", 1)[1]
    return fnmatch.fnmatch(f"{cls}::{name}", pattern) or fnmatch.fnmatch(node, pattern) \
        or fnmatch.fnmatch(name, pattern)


skip_rows = []
for n in skips:
    cls = collected[n][0]
    jid = f"{cls}::{n.split('::', 1)[1]}"
    if jid == allowed:
        policy = "sole_release_allowed_skip"
    elif any(matches(n, p) for p in forbidden):
        policy = "forbidden_release_pattern"
    else:
        policy = "NOT_COVERED_BY_MANIFEST"
    skip_rows.append((n, policy))

lines = []
lines.append("| check | result |")
lines.append("|---|---|")
lines.append(f"| manifest rows | {len(gates)} |")
lines.append(f"| rows whose node ID collects in the declared-mode pin run | {verdicts['collects']} |")
lines.append(f"| rows whose node ID does not collect | {verdicts['does_not_collect']} |")
lines.append(f"| rows with a null node ID | {verdicts['null_node_id']} |")
lines.append(f"| rows whose `junit_id` equals the module-qualified node ID | {junit_checks['ok']} |")
lines.append(f"| rows whose `junit_id` differs | {junit_checks['mismatch']} |")
lines.append(f"| rows with both IDs null | {junit_checks['both_null']} |")
lines.append(f"| collected nodes in the run | {len(collected)} |")
lines.append(f"| named nodes that passed / failed / errored / skipped | "
             f"{outcomes['passed']} / {outcomes['failed']} / {outcomes['error']} / {outcomes['skipped']} |")
lines.append(f"| files the manifest names | {len(manifest_files)} ({len(present_files)} present on the pin, {len(absent_files)} absent) |")
lines.append(f"| named files that collect nodes the manifest does not name | {len(unreferenced)} |")
lines.append("")
lines.append("Status x verdict:")
lines.append("")
lines.append("| manifest status | collects | does not collect | null node ID |")
lines.append("|---|---:|---:|---:|")
for st in sorted({r["status"] for r in rows}):
    c = Counter(r["verdict"] for r in rows if r["status"] == st)
    lines.append(f"| `{st}` | {c['collects']} | {c['does_not_collect']} | {c['null_node_id']} |")
lines.append("")
lines.append("Files named by the manifest but absent from the pin:")
lines.append("")
for f in absent_files:
    lines.append(f"- `{f}`")
lines.append("")
lines.append("Nodes collected in a manifest-named file that the manifest does not name:")
lines.append("")
if unreferenced:
    for f, extra in sorted(unreferenced.items()):
        lines.append(f"- `{f}`: {len(extra)}")
        for n in extra:
            lines.append(f"  - `{n}`")
else:
    lines.append("- none")
lines.append("")
lines.append("Skips in this run and the manifest's skip policy:")
lines.append("")
lines.append("| skipped node | policy |")
lines.append("|---|---|")
for n, policy in skip_rows:
    lines.append(f"| `{n}` | {policy} |")
lines.append("")
lines.append("Reference heads named by the manifest (existence checked in the tree under test only):")
lines.append("")
for k, v in sorted(data.get("reference_heads", {}).items()):
    lines.append(f"- `{k}`: `{v}`")
OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("rows:", len(gates), dict(verdicts))
print("junit_id checks:", dict(junit_checks))
print("named outcomes:", dict(outcomes))
print("named files:", len(manifest_files), "present:", len(present_files), "absent:", len(absent_files))
print("files with unnamed nodes:", {f: len(v) for f, v in sorted(unreferenced.items())})
print("skips:", skip_rows)
