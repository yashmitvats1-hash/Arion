"""Task 6: taxonomy enforcement at REGISTRATION (the path production uses)."""
import json
from arion.capabilities.registry import ActionSpec, CapabilityRegistry
import arion
print("TREE:", arion.__file__)
BASE = dict(name="x", description="d", required_scope="filesystem:write")
CASES = [
    ("side_effects='sneaky'",  dict(side_effects="sneaky")),
    ("side_effects=OMITTED",   dict()),
    ("side_effects='mutating'",dict(side_effects="mutating")),
    ("risk='catastrophic'",    dict(risk="catastrophic")),
    ("risk=OMITTED",           dict()),
    ("retry_safe=None",        dict(side_effects="mutating", retry_safe=None)),
    ("retry_safe='false'",     dict(side_effects="mutating", retry_safe="false")),
    ("retry_safe=0",           dict(side_effects="mutating", retry_safe=0)),
    ("retry_safe=False",       dict(side_effects="mutating", retry_safe=False, idempotent=False)),
    ("retry_safe=OMITTED(mut)",dict(side_effects="mutating")),
    ("reversible=None",        dict(side_effects="mutating", reversible=None)),
    ("idempotent='yes'",       dict(side_effects="mutating", idempotent="yes")),
]
print(f"{'CASE':30}{'AT REGISTRATION':18}{'RESOLVED retry_safe':22}{'RESOLVED idempotent'}")
print("-"*100)
out={}
for label, over in CASES:
    kw=dict(BASE); kw.update(over)
    try:
        spec=ActionSpec(**kw)
    except Exception as e:
        print(f"{label:30}{'REJECT at construct':18}{type(e).__name__}"); continue
    class Cap:
        name="probe.cap"; description="d"; actions=[spec]
        def execute(self,a,p): return {}
    reg=CapabilityRegistry()
    try:
        reg.register(Cap())
        verdict="ACCEPT"
    except Exception as e:
        verdict=f"REJECT({type(e).__name__})"
    print(f"{label:30}{verdict:18}{str(spec.retry_safe):22}{spec.idempotent}")
    out[label]=verdict
