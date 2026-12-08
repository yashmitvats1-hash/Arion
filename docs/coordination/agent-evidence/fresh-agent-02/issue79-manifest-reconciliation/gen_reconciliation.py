import json, collections, pathlib, xml.etree.ElementTree as ET

WS = pathlib.Path('/home/user/Arion')
OUT = WS/'docs/coordination/agent-evidence/fresh-agent-02/issue79-manifest-reconciliation'
OUT.mkdir(parents=True, exist_ok=True)

manifest = json.load(open('/tmp/arion-audit/pr38/docs/ci/gate-manifest.json'))
gates = manifest['gates']

def to_junit(nid):
    f, rest = nid.split('::', 1)
    parts = f.split('/')
    return f"{'.'.join(parts[:-1] + [parts[-1][:-3]])}::{rest}"

# frozen-SHA JUnit outcomes (Round-5 committed evidence, produced on 5c505a41)
J = WS/'docs/coordination/agent-evidence/fresh-agent-02/round5-manifest-reaudit/junit-canonical-full.xml'
root = ET.parse(J).getroot()
frozen = {}
for tc in root.iter('testcase'):
    cid = f"{tc.attrib.get('classname','')}::{tc.attrib.get('name','')}"
    if tc.find('failure') is not None: frozen[cid] = 'failed'
    elif tc.find('error') is not None: frozen[cid] = 'error'
    elif tc.find('skipped') is not None:
        st = (tc.find('skipped').attrib.get('type') or '').lower()
        frozen[cid] = 'xfail' if 'xfail' in st else 'skipped'
    else: frozen[cid] = 'passed'

canon = json.load(open('/tmp/arion-audit/canonical-gatefiles.json'))
canon_nodes = set(canon['nodes'])

# live-head re-verification (measured 2026-12-07, commands in evidence-log.txt)
LIVE = {
  'A22-M01B-HTTP200': ('pr57', '324faaa94f30e847d2f7a89a9738e7bae404169b', 'failed'),
  'A22-M08A-MISSING-STATUS': ('pr57', '324faaa94f30e847d2f7a89a9738e7bae404169b', 'passed'),
  'A22-M09-UNKNOWN-POLICY': ('pr57', '324faaa94f30e847d2f7a89a9738e7bae404169b', 'passed'),
  'A22-M11B-SCHEMA-NON-LIST': ('pr57', '324faaa94f30e847d2f7a89a9738e7bae404169b', 'failed'),
  'A22-M12A-NO-OVERRIDE': ('pr57', '324faaa94f30e847d2f7a89a9738e7bae404169b', 'failed'),
  'A22-M12B-NO-WIDEN-5XX': ('pr57', '324faaa94f30e847d2f7a89a9738e7bae404169b', 'failed'),
  'A19-AUTONOMY-PKG': ('pr58', 'f822a5e82f8ad4c4cc60bde8e37d0c738eeab243', 'passed'),
  'A19-AUTONOMY-IMP': ('pr58', 'f822a5e82f8ad4c4cc60bde8e37d0c738eeab243', 'passed'),
  'A19-AUTONOMY-PLANTED-PKG': ('pr58', 'f822a5e82f8ad4c4cc60bde8e37d0c738eeab243', 'passed'),
  'A19-AUTONOMY-PLANTED-IMP': ('pr58', 'f822a5e82f8ad4c4cc60bde8e37d0c738eeab243', 'passed'),
  'A29-SG-F10-CRASH-PIN': ('pr59', 'bec39592bda67c0ffe0ccdee8216439d09c2ddc0', 'passed'),
  'A29-SG-F10-CHILD-ATTEST': ('pr59', 'bec39592bda67c0ffe0ccdee8216439d09c2ddc0', 'failed'),
  'A29-SG-REGISTERED': ('pr59', 'bec39592bda67c0ffe0ccdee8216439d09c2ddc0', 'failed'),
  'A29-SG-ISSUE18-ERRORS': ('pr59', 'bec39592bda67c0ffe0ccdee8216439d09c2ddc0', 'absent-stale-id'),
}
LIVE_HEADS = {
  'pr57': '324faaa94f30e847d2f7a89a9738e7bae404169b',
  'pr58': 'f822a5e82f8ad4c4cc60bde8e37d0c738eeab243',
  'pr59': 'bec39592bda67c0ffe0ccdee8216439d09c2ddc0',
  'pr52': '63283f63dfa7385fb134dc3a13c0788ce86a1696',
}

rows = []
for g in gates:
    nid = g.get('pytest_node_id'); jid = g.get('junit_id')
    r = dict(g)
    r['source_file'] = nid.split('::')[0] if nid else None
    if not nid:
        r['on_frozen_sha'] = False; r['frozen_outcome'] = 'NOT RUN (null node ID)'
    else:
        r['on_frozen_sha'] = nid in canon_nodes
        r['frozen_outcome'] = frozen.get(jid, 'ABSENT') if r['on_frozen_sha'] else 'MISSING (file/node absent on frozen SHA)'
    if g['gate_id'] in LIVE:
        ref, sha, oc = LIVE[g['gate_id']]
        r['live_ref'] = ref; r['live_head'] = sha; r['live_outcome'] = oc
    elif g['gate_id'] in ('A19-F07B-RESOURCE-APPROVAL','A30-GOAL-ACCEPTANCE','A30-ISSUE45-PROBES'):
        r['live_ref'] = 'pr52'; r['live_head'] = LIVE_HEADS['pr52']; r['live_outcome'] = 'not collected (standalone script)'
    rows.append(r)

(OUT/'reconciled-gates.json').write_text(json.dumps({
    'frozen_sha': '5c505a413de867d485a53ad8d66da5bd097cb9c2',
    'manifest_ref': 'pr38 d635a517c8ec38233027859b257fa7b59c26a0f7',
    'live_heads': LIVE_HEADS, 'rows': rows}, indent=1) + '\n', encoding='utf-8')

gate_nids = {g.get('pytest_node_id') for g in gates if g.get('pytest_node_id')}
gate_jids = {g.get('junit_id') for g in gates if g.get('junit_id')}
inv = []
for n in sorted(canon_nodes):
    jid = to_junit(n)
    named = n in gate_nids or jid in gate_jids
    inv.append({'node_id': n, 'source_file': n.split('::')[0], 'named_in_manifest': named,
                'frozen_outcome': frozen.get(jid, 'ABSENT')})
(OUT/'gate-inventory-87.json').write_text(json.dumps({
    'frozen_sha': '5c505a413de867d485a53ad8d66da5bd097cb9c2',
    'gate_files_present': sorted({n.split('::')[0] for n in canon_nodes}),
    'gate_files_absent': canon['missing_files'],
    'total_nodes': len(inv),
    'named': sum(1 for i in inv if i['named_in_manifest']),
    'unnamed': sum(1 for i in inv if not i['named_in_manifest']),
    'nodes': inv}, indent=1) + '\n', encoding='utf-8')

print("wrote reconciled-gates.json and gate-inventory-87.json")
print("frozen outcomes:", collections.Counter(r['frozen_outcome'] for r in rows))
print("inventory named/unnamed:", sum(1 for i in inv if i['named_in_manifest']), sum(1 for i in inv if not i['named_in_manifest']))
