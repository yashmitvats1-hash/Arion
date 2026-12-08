#!/usr/bin/env python3
"""Fresh-02 release-gate manifest audit — row-by-row matrix generator.

Read-only. Audits Agent 27's docs/ci/gate-manifest.json against the real pytest
inventory and executed outcomes at the pinned refs.

Canonical validation ref (Issue #61 / #77 coordinator update, 2026-12-06):
  candidate/reliability-2026-12-05 @ 5c505a413de867d485a53ad8d66da5bd097cb9c2

Inputs (expected under /tmp/arion-audit, rebuilt by the audit run):
  <ref>-nodeids.txt   default-collection node IDs (pytest --collect-only)
  junit-*.xml         executed per-node JUnit outcomes
"""
import json, os, glob, xml.etree.ElementTree as ET
from collections import Counter

AUDIT = "/tmp/arion-audit"
HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "gate-manifest-snapshot.json")
CANONICAL = "5c505a413de867d485a53ad8d66da5bd097cb9c2"

manifest = json.load(open(MANIFEST))


def parse_junit(path):
    out = {}
    if not os.path.exists(path):
        return out
    try:
        t = ET.parse(path)
    except Exception:
        return out
    for tc in t.iter("testcase"):
        cid, name = tc.get("classname", ""), tc.get("name", "")
        st = "passed"
        for ch in tc:
            if ch.tag == "failure":
                st = "failed"
            elif ch.tag == "error":
                st = "error"
            elif ch.tag == "skipped":
                msg = ((ch.get("message", "") or "") + " " + (ch.get("type", "") or "")).lower()
                st = "xfail" if "xfail" in msg else "skipped"
        out[f"{cid}::{name}"] = st
    return out


def nodeids(ref):
    f = os.path.join(AUDIT, f"{ref}-nodeids.txt")
    return {l.strip() for l in open(f) if "::" in l.strip()} if os.path.exists(f) else set()


# manifest status -> (audit ref, ref sha, executed-junit key)
STATUS_REF = {
    "present_on_pr62": ("canonical", CANONICAL, "canonical"),
    "present_on_pr38": ("pr38", "d635a517c8ec38233027859b257fa7b59c26a0f7", "pr38"),
    "pending_port_from_pr58": ("pr58", "fbf115d370623fc09ac2c46aca1e717d31836528", "pr58"),
    "pending_port_from_pr57": ("pr57", "df20a7a469ed34bc3439b8470cd8d8a77a689f14", "pr57"),
    "pending_port_from_pr59": ("pr59", "16a0095597e82d124e0eb44505342269396c5737", "pr59"),
    "pending_pytest_wrapper_from_pr52": ("pr52", "b9d75ad1e551e74bdbb12b0cc0c15d74fc717022", None),
    "pending_authoring_by_agent19": (None, None, None),
}

J = {
    "canonical": parse_junit(f"{AUDIT}/junit-canonical-40.xml"),
    "pr38": parse_junit(f"{AUDIT}/junit-pr38.xml"),
    "pr57": parse_junit(f"{AUDIT}/junit-pr57-gates.xml"),
    "pr59": parse_junit(f"{AUDIT}/junit-pr59-3.xml"),
    "pr58": parse_junit(f"{AUDIT}/junit-pr58-a19.xml"),
}

REQ = {
    "issue18_fixed": "Issue #18 fixed-invariant gates; Issue #45 preserve F05-F12; Issue #61 F05-F12",
    "round3_coordination": "Round-3 coordination gates; Issue #45 G01/G04, G03/G06",
    "round21_outcome_truth": "Agent 21 terminal-state/outcome-truth; Issue #45 C03/C07/C08/C09, C11-poisoned",
    "round22_false_success": "Agent 22 false-success loop; Issue #45 C08/C09/C11/C14",
    "agent27_ci_contract": "Agent 27 CI contract: autonomy exclusion + active symlink gate",
    "agent19_safety": "Agent 19 safety/oversight: autonomy-exclusion + F07b resource-set approval",
    "agent22_http_verification": "Agent 22 HTTP verification authority (38-case matrix subset)",
    "agent29_harness_integrity": "Agent 29 subprocess/harness integrity; Issue #61 F10 child-import attestation",
    "agent30_external_state": "Agent 30 independent external-state goal probes",
}

rows = []
for g in manifest["gates"]:
    gid, grp, status = g["gate_id"], g.get("group"), g.get("status")
    nid, jid = g.get("pytest_node_id"), g.get("junit_id")
    ref, refsha, jkey = STATUS_REF.get(status, (None, None, None))
    collected = None
    outcome, executed, note = "NOT RUN", False, ""
    if nid is None:
        outcome, note = "NOT RUN (null node ID)", "pending authoring/wrapper"
    else:
        path = nid.split("::")[0]
        file_exists = os.path.exists(os.path.join(AUDIT, ref, path)) if ref else None
        collected = nid in nodeids(ref) if ref else None
        if jkey and jid and jid in J.get(jkey, {}):
            outcome, executed = J[jkey][jid], True
        elif collected:
            outcome = "COLLECTED BUT NOT EXECUTED"
        else:
            outcome = "MISSING"
        if status == "pending_port_from_pr58":
            note = "outside testpaths=['tests']; focused runner targets it, full-suite JUnit does not"
        if status == "pending_port_from_pr59" and nid and "test_issue18_gate_reports_probe_errors_explicitly" in nid:
            note = ("stale node ID: existed at manifest source_sha 85f2eda4; renamed to "
                    "test_issue18_gate_does_not_absorb_probe_errors_via_decorator at live head 16a00955")
    rows.append(dict(gate=gid, group=grp, requirement=REQ.get(grp, ""), status=status,
                     node_id=nid, junit_id=jid, source_ref=ref, source_sha=refsha,
                     file_exists=file_exists, collected_default=collected,
                     executed=executed, outcome=outcome, note=note))

json.dump(rows, open(os.path.join(HERE, "audit-matrix.json"), "w"), indent=1)

cols = ["#", "gate", "group", "requirement", "node_id", "source", "collected", "executed", "outcome", "note"]
lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
for i, r in enumerate(rows, 1):
    nid = (r["node_id"] or "-").replace("|", "\\|")
    note = (r["note"] or "").replace("|", "\\|")
    req = r["requirement"].replace("|", "\\|")
    src = f'{r["source_ref"]}@{str(r["source_sha"])[:10]}' if r["source_ref"] else "-"
    lines.append("| " + " | ".join([str(i), r["gate"], r["group"], req, nid, src,
                                   str(r["collected_default"]), str(r["executed"]), r["outcome"], note]) + " |")
open(os.path.join(HERE, "audit-matrix.md"), "w").write("\n".join(lines) + "\n")

print("rows:", len(rows))
print("outcomes:", Counter(r["outcome"] for r in rows))
