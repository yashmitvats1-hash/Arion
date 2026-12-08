import json, pathlib, collections
WS = pathlib.Path('/home/user/Arion')
OUT = WS/'docs/coordination/agent-evidence/fresh-agent-02/issue79-manifest-reconciliation'
inv = json.load(open(OUT/'gate-inventory-87.json'))
rec = json.load(open(OUT/'reconciled-gates.json'))

# --- markdown inventory ---
lines = ["# Frozen-SHA gate-file inventory — 87 nodes (Issue #79)", "",
         "**Frozen SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2`  ",
         "**Manifest ref:** PR #38 `d635a517c8ec38233027859b257fa7b59c26a0f7`  ",
         "**Gate files present:** " + ", ".join(f"`{f}`" for f in inv['gate_files_present']), "",
         "**Gate files absent:** " + ", ".join(f"`{f}`" for f in inv['gate_files_absent']), "",
         f"**Total nodes:** {inv['total_nodes']} · **named in manifest:** {inv['named']} · **unnamed:** {inv['unnamed']}", "",
         "| # | source file | node ID | manifest gate | frozen outcome |", "|---:|---|---|---|---|"]
for i, n in enumerate(inv['nodes'], 1):
    lines.append(f"| {i} | `{n['source_file']}` | `{n['node_id']}::` | {'yes' if n['named_in_manifest'] else '**no**'} | {n['frozen_outcome']} |")
(OUT/'gate-inventory-87.md').write_text("\n".join(lines) + "\n", encoding='utf-8')

# --- correction proposal ---
proposal = {
  "status": "PROPOSAL ONLY — Fresh-02 did not edit docs/ci/gate-manifest.json (Agent 27 owns it)",
  "frozen_sha": "5c505a413de867d485a53ad8d66da5bd097cb9c2",
  "manifest_audited": "pr38 d635a517c8ec38233027859b257fa7b59c26a0f7",
  "corrections": [
    {"id":"C1","target":"reference_heads","issue":"5 of 6 entries stale vs live PR heads",
     "detail":{
       "pr62_canonical_candidate_measured":"rename to canonical_validation_ref = 5c505a413de867d485a53ad8d66da5bd097cb9c2",
       "pr57_agent22":"7fdb1b95 -> 324faaa94f30e847d2f7a89a9738e7bae404169b",
       "pr58_agent19":"cdfd4985 -> f822a5e82f8ad4c4cc60bde8e37d0c738eeab243",
       "pr59_agent29":"85f2eda4 -> bec39592bda67c0ffe0ccdee8216439d09c2ddc0",
       "pr52_agent30":"caf85af9 -> 63283f63dfa7385fb134dc3a13c0788ce86a1696"}},
    {"id":"C2","target":"gate A29-SG-ISSUE18-ERRORS","issue":"stale pytest node ID",
     "detail":"tests/harness/test_harness_integrity.py::test_issue18_gate_reports_probe_errors_explicitly does not exist at live pr59 bec39592; renamed to tests/harness/test_harness_integrity.py::test_issue18_gate_does_not_absorb_probe_errors_via_decorator"},
    {"id":"C3","target":"gates A22-M01B/M08A/M09/M11B/M12A/M12B","issue":"strict-xfail accounting is stale",
     "detail":"Agent 22 removed the 16 xfail(strict=True) markers at Round 5 (commit 605995d/324faaa9). At live pr57 the 6 gates are ORDINARY tests: 2 pass (M08A, M09), 4 FAIL (M01B, M11B, M12A, M12B). They must be tracked as failures, not xfails."},
    {"id":"C4","target":"gates A27-AUTONOMY-EXCL, A27-SYMLINK-ACTIVE","issue":"source file absent from frozen tree",
     "detail":"tests/test_ci_reproducibility_contract.py is not in candidate 5c505a41. Both gates are MISSING. Port the file (or re-point the gates) before any release run."},
    {"id":"C5","target":"gates A19-AUTONOMY-PKG/IMP/PLANTED-PKG/PLANTED-IMP","issue":"outside testpaths",
     "detail":"docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py is not under testpaths=['tests']; default full-suite collection omits it. All 4 pass when the file is targeted at live pr58 f822a5e8, but full-suite manifest enforcement reports them missing."},
    {"id":"C6","target":"gate A29-SG-REGISTERED","issue":"new failure at live head",
     "detail":"test_every_subprocess_gate_is_registered FAILS at live pr59 bec39592: unreviewed subprocess gate test_pin_harness_integrity.py. Previously passed at 16a00955."},
    {"id":"C7","target":"gate inventory","issue":"47 of 87 gate-file nodes unnamed",
     "detail":"87 nodes collected from the 4 gate files present on the frozen SHA; only 40 are manifest gates. The other 47 (46 pass, 1 skip) are ungated. Either add them as gates or record them as explicitly non-gate coverage; do not leave them invisible."},
    {"id":"C8","target":"skip accounting","issue":"3 current skip IDs; policy not enforced",
     "detail":"Frozen-SHA skips: tests.smoke.test_live_provider::test_live_provider_full_path (allowed), tests.test_capabilities::test_escape_via_symlink_blocked (FALSE skip, unexpected), tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET] (empty param, unexpected). Manifest fields sole_release_allowed_skip / forbidden_release_patterns are NOT read by scripts/ci_check_junit_gates.py."},
    {"id":"C9","target":"gates A19-F07B-RESOURCE-APPROVAL, A30-GOAL-ACCEPTANCE, A30-ISSUE45-PROBES","issue":"null node IDs",
     "detail":"Still unauthored / standalone scripts (tests/acceptance/agent30_*.py collect 0). NOT RUN."},
    {"id":"C10","target":"gate A29-SG-F10-CHILD-ATTEST","issue":"fails at live head",
     "detail":"test_f10_child_attests_the_tree_it_imported FAILS at live pr59 bec39592 (as at 16a00955). Requires Agent 6 in-child arion.__file__ attestation."},
  ],
  "frozen_sha_summary": {"passed":40,"missing":16,"null_node_id":3},
  "live_head_summary": {
    "pr57": "6 A22 gates present: 2 passed, 4 failed (ordinary, xfail markers removed)",
    "pr58": "4 A19 gates present: 4 passed",
    "pr59": "4 A29 gates: 3 present (1 passed, 2 failed), 1 stale node ID absent",
    "pr52": "2 A30 gates: not collected (standalone scripts)"
  }
}
(OUT/'corrected-manifest-proposal.json').write_text(json.dumps(proposal, indent=1) + "\n", encoding='utf-8')
print("wrote gate-inventory-87.md and corrected-manifest-proposal.json")
