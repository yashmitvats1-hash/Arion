"""Task 3: redirect target changes vs policy/resource boundary and verification status."""
import tempfile
from pathlib import Path
from contextlib import closing
import arion
from scripts.audit_issue18_repro import (
    _build, _policy, _task, _status, FakeTransport, HttpResponse, HttpGetCapability)
print("TREE:", arion.__file__)

A="https://a.example.invalid"; B="https://b.example.invalid"

def run(transport_map, goal_url, origins, cap_origins):
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); (root/"sandbox").mkdir()
        tr=FakeTransport(transport_map)
        with closing(_build(root, policy=_policy(origins=origins))) as e:
            e.registry.register(HttpGetCapability(transport=tr, allowed_origins=cap_origins))
            g=e.submit_goal(f"fetch {goal_url}")
            f=e.run_goal(g.id)
            t=_task(e,g.id)
            return {"goal":_status(f.status),"requests":tr.calls,
                    "body":t.steps[0].result.get("body") if t.steps[0].result else None,
                    "policy_allows_final": e.policy.boundaries["url"].allows(tr.calls[-1]) if tr.calls else None}

CASES=[
 ("in-policy redirect A->A2", {f"{A}/start":HttpResponse(302,{"location":f"{A}/data"}), f"{A}/data":HttpResponse(200,body="OK")}, f"{A}/start", {A}, {A}),
 ("OFF-policy redirect A->B (cap allows both)", {f"{A}/start":HttpResponse(302,{"location":f"{B}/data"}), f"{B}/data":HttpResponse(200,body="OFF_POLICY_BODY")}, f"{A}/start", {A}, {A,B}),
 ("OFF-policy redirect, cap restricts to A", {f"{A}/start":HttpResponse(302,{"location":f"{B}/data"}), f"{B}/data":HttpResponse(200,body="SHOULD_NOT_REACH")}, f"{A}/start", {A}, {A}),
 ("redirect to disallowed scheme", {f"{A}/start":HttpResponse(302,{"location":"file:///etc/passwd"}), }, f"{A}/start", {A}, {A}),
 ("cross-origin redirect then 200", {f"{A}/start":HttpResponse(302,{"location":f"{B}/x"}), f"{B}/x":HttpResponse(302,{"location":f"{B}/y"}), f"{B}/y":HttpResponse(200,body="BODY")}, f"{A}/start", {A}, {A,B}),
]
print(f"{'CASE':44}{'GOAL':12}{'POLICY ALLOWS FINAL':22}{'BODY'}")
print("-"*104)
for name,tmap,gurl,origins,capo in CASES:
    try:
        r=run(tmap,gurl,origins,capo)
        print(f"{name:44}{r['goal']:12}{str(r['policy_allows_final']):22}{str(r['body'])[:26]}")
    except Exception as e:
        print(f"{name:44}HARNESS ERROR {type(e).__name__}: {str(e)[:40]}")
