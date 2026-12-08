"""Issue #92 Task 6: retry declaration matrix (explicit/omitted/None/malformed/conflicting)."""
import json, sys
from arion.capabilities.registry import ActionSpec
import arion
print("TREE:", arion.__file__)

BASE = dict(name="x", description="d", required_scope="filesystem:write",
            side_effects="mutating")

CASES = [
    ("explicit retry_safe=False,idempotent=False", dict(retry_safe=False, idempotent=False)),
    ("explicit retry_safe=True,idempotent=True",   dict(retry_safe=True,  idempotent=True)),
    ("OMITTED both (mutation)",                    dict()),
    ("retry_safe=True, idempotent=False (conflict)", dict(retry_safe=True, idempotent=False)),
    ("retry_safe=False, idempotent=True",          dict(retry_safe=False, idempotent=True)),
    ("retry_safe=None",                            dict(retry_safe=None)),
    ("retry_safe='false' (string)",                dict(retry_safe="false")),
    ("retry_safe=0",                               dict(retry_safe=0)),
    ("retry_safe=1",                               dict(retry_safe=1)),
    ("idempotent=None",                            dict(idempotent=None)),
    ("side_effects=UNKNOWN string",                dict(side_effects="sneaky")),
    ("side_effects omitted",                       dict(side_effects=None)),
    ("side_effects=None",                          dict(side_effects=None)),
    ("risk unknown string",                        dict(risk="catastrophic")),
    ("reversible=None",                            dict(reversible=None)),
]

print(f"{'CASE':46}{'RESULT':10}{'retry_safe':12}{'idempotent':12}{'side_effects':14}{'reversible'}")
print("-"*118)
for label, over in CASES.items() if False else CASES:
    kw = dict(BASE); kw.update(over)
    # drop None side_effects sentinel meaning 'omit'
    if kw.get("side_effects") is None:
        kw.pop("side_effects")
    try:
        s = ActionSpec(**kw)
        verdict = "ACCEPT"
        vals = (str(s.retry_safe), str(s.idempotent), str(s.side_effects), str(s.reversible))
    except Exception as e:
        verdict = "REJECT"
        vals = (f"<{type(e).__name__}>", "", "", "")
        vals = (str(e)[:40], "", "", "")
    print(f"{label:46}{verdict:10}{vals[0][:11]:12}{vals[1][:11]:12}{vals[2][:13]:14}{vals[3]}")
