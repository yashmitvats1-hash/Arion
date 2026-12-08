import sys, json, tempfile
from pathlib import Path
from contextlib import closing
from types import SimpleNamespace
sys.path.insert(0,'/tmp')
from role_matrix import make_cap, TWO_ROLE, _req, _policy, CAP_NAME
from arion.bootstrap import build_engine
OFFLINE=SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
cap=make_cap(TWO_ROLE)
import arion
print("TREE:", arion.__file__)
with tempfile.TemporaryDirectory() as td:
    root=Path(td); (root/"sandbox").mkdir()
    with closing(build_engine(root/"a.db", root/"sandbox", policy=_policy(), model_config=OFFLINE)) as e:
        def fp(p): return e._authz_fingerprint(_req(cap,p,_policy()))
        base = fp({"src":"safe.txt","dst":"benign.txt"})
        cases = {
          "dst->critical": {"src":"safe.txt","dst":"critical_config.txt"},
          "dst->other":    {"src":"safe.txt","dst":"zzz_other.txt"},
          "src->critical": {"src":"critical_config.txt","dst":"benign.txt"},
          "dst escape":    {"src":"safe.txt","dst":"../escape.txt"},
        }
        print(f"{'mutation':16}{'fp identical to baseline?':28}{'changed keys'}")
        print("-"*90)
        for name,p in cases.items():
            f=fp(p)
            same = f==base
            changed = sorted(k for k in set(f)|set(base) if f.get(k)!=base.get(k))
            print(f"{name:16}{str(same):28}{changed}")
        print()
        print("params_digest present:", "params_digest" in base)
        if "params_digest" in base:
            print("baseline params_digest:", base["params_digest"][:24], "...")
