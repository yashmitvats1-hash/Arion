import json, os, glob, xml.etree.ElementTree as ET
from collections import Counter

AUDIT="/tmp/arion-audit"
OUT="/home/user/Arion/docs/coordination/agent-evidence/fresh-agent-02/release-gate-manifest-audit"
manifest=json.load(open("/tmp/gate-manifest.json"))

def parse_junit(path):
    out={}
    if not os.path.exists(path): return out
    try: t=ET.parse(path)
    except Exception: return out
    for tc in t.iter('testcase'):
        cid=tc.get('classname',''); name=tc.get('name','')
        st="passed"
        for ch in tc:
            if ch.tag=='failure': st="failed"
            elif ch.tag=='error': st="error"
            elif ch.tag=='skipped':
                msg=((ch.get('message','') or '')+' '+(ch.get('type','') or '')).lower()
                st='xfail' if 'xfail' in msg else 'skipped'
        out[f"{cid}::{name}"]=st
    return out

J={
 "present_on_pr62": parse_junit(f"{AUDIT}/junit-pr62-live-gates.xml"),
 "present_on_pr38": parse_junit(f"{AUDIT}/junit-pr38-gates.xml"),
 "pending_port_from_pr57": parse_junit(f"{AUDIT}/junit-pr57-gates.xml"),
 "pending_port_from_pr59": parse_junit(f"{AUDIT}/junit-pr59-3.xml"),
 "pending_port_from_pr58": parse_junit(f"{AUDIT}/junit-pr58-a19.xml"),
}

STATUS_REF={
 "present_on_pr62":("pr62-live","5c505a413de867d485a53ad8d66da5bd097cb9c2","manifest ref 8959ba233e3599e70ecf3f85a27967a2dc8a36ce"),
 "present_on_pr38":("pr38","d635a517c8ec38233027859b257fa7b59c26a0f7","-"),
 "pending_port_from_pr58":("pr58","fbf115d370623fc09ac2c46aca1e717d31836528","manifest source_sha cdfd4985"),
 "pending_port_from_pr57":("pr57","df20a7a469ed34bc3439b8470cd8d8a77a689f14","manifest source_sha 7fdb1b95"),
 "pending_port_from_pr59":("pr59","16a0095597e82d124e0eb44505342269396c5737","manifest source_sha 85f2eda4"),
 "pending_pytest_wrapper_from_pr52":("pr52","b9d75ad1e551e74bdbb12b0cc0c15d74fc717022","manifest source_sha caf85af9"),
 "pending_authoring_by_agent19":(None,None,"-"),
}

REQ={
 "issue18_fixed":"Issue #18 fixed-invariant gates; Issue #45 preserve F05-F12; Issue #61 F05-F12",
 "round3_coordination":"Round-3 coordination gates; Issue #45 G01/G04, G03/G06",
 "round21_outcome_truth":"Agent 21 terminal-state/outcome-truth; Issue #45 C03/C07/C08/C09, C11-poisoned",
 "round22_false_success":"Agent 22 false-success loop; Issue #45 C08/C09/C11/C14",
 "agent27_ci_contract":"Agent 27 CI contract: autonomy exclusion + active symlink gate",
 "agent19_safety":"Agent 19 safety/oversight: autonomy-exclusion + F07b resource-set approval",
 "agent22_http_verification":"Agent 22 HTTP verification authority (38-case matrix subset)",
 "agent29_harness_integrity":"Agent 29 subprocess/harness integrity; Issue #61 F10 child-import attestation",
 "agent30_external_state":"Agent 30 independent external-state goal probes",
}

def nodeids(ref):
    f=os.path.join(AUDIT,f"{ref}-nodeids.txt")
    return {l.strip() for l in open(f) if "::" in l.strip()} if os.path.exists(f) else set()

rows=[]
for g in manifest["gates"]:
    gid=g["gate_id"]; grp=g.get("group"); status=g.get("status")
    nid=g.get("pytest_node_id"); jid=g.get("junit_id")
    ref,refsha,refnote=STATUS_REF.get(status,(None,None,"-"))
    collected=None; outcome="NOT RUN"; executed=False; note=""
    if nid is None:
        outcome="NOT RUN (null node ID)"; note="pending authoring/wrapper"
    else:
        path=nid.split("::")[0]
        refdir=os.path.join(AUDIT,ref) if ref else None
        file_exists=os.path.exists(os.path.join(refdir,path)) if refdir else None
        collected = nid in nodeids(ref) if ref else None
        if jid and jid in J.get(status,{}):
            outcome=J[status][jid]; executed=True
        elif collected:
            outcome="COLLECTED BUT NOT EXECUTED"
        else:
            outcome="MISSING"
        if status=="pending_port_from_pr58":
            note="outside testpaths=['tests']; focused runner targets it, full-suite JUnit does not"
        if status=="pending_port_from_pr59" and nid and "test_issue18_gate_reports_probe_errors_explicitly" in nid:
            note="stale node ID: existed at manifest source_sha 85f2eda4; renamed to test_issue18_gate_does_not_absorb_probe_errors_via_decorator at live head 16a00955"
    rows.append(dict(gate=gid,group=grp,requirement=REQ.get(grp,""),status=status,node_id=nid,junit_id=jid,
                     source_ref=ref,source_sha=refsha,source_ref_note=refnote,file_exists=file_exists,
                     collected_default=collected,executed=executed,outcome=outcome,note=note))

json.dump(rows,open(f"{OUT}/audit-matrix.json","w"),indent=1)

# markdown table
cols=["#","gate","group","requirement","node_id","source","collected","executed","outcome","note"]
lines=["| "+" | ".join(cols)+" |","|"+"|".join(["---"]*len(cols))+"|"]
for i,r in enumerate(rows,1):
    nid=(r["node_id"] or "-").replace("|","\\|")
    note=(r["note"] or "").replace("|","\\|")
    req=r["requirement"].replace("|","\\|")
    src=f'{r["source_ref"]}@{str(r["source_sha"])[:10]}' if r["source_ref"] else "-"
    lines.append("| "+" | ".join([str(i),r["gate"],r["group"],req,nid,src,
        str(r["collected_default"]),str(r["executed"]),r["outcome"],note])+" |")
open(f"{OUT}/audit-matrix.md","w").write("\n".join(lines)+"\n")

print("rows:",len(rows))
print("outcomes:",Counter(r["outcome"] for r in rows))
print("null node ids:",[r["gate"] for r in rows if r["node_id"] is None])
print("missing:",[(r["gate"],r["node_id"]) for r in rows if r["outcome"]=="MISSING"])
print("not passed:",[(r["gate"],r["outcome"]) for r in rows if r["outcome"] not in ("passed",)])
