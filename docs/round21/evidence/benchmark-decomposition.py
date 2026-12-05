import sys
from collections import Counter
sys.path.insert(0,'/tmp/r21-9ec'); sys.path.insert(0,'/tmp/r21-9ec/scripts')
import benchmark_agent11_resources as m
W=m.WORKLOADS
tot_u=tot_g=0.0; rows=[]
for name,spec in W.items():
    cc,cn=spec["budget"]
    u=m.run_workload_unguarded(dict(spec)); g=m.run_workload_governed(dict(spec),cc,cn)
    us,gs=u.summarize(),g.summarize()
    tiers=Counter(o.tier for o in g.outcomes)
    refused=gs['by_status'].get('refused',0)
    tot_u+=us['cost_usd']; tot_g+=gs['cost_usd']
    rows.append((name,us['cost_usd'],gs['cost_usd'],dict(tiers),refused,gs['tasks']))
print(f"{'workload':32s} {'ung$':>8s} {'gov$':>7s} {'saved$':>8s} {'refused':>8s}  tiers")
for r in rows:
    print(f"{r[0]:32s} {r[1]:8.3f} {r[2]:7.3f} {r[1]-r[2]:8.3f} {r[4]:5d}/{r[5]:<3d}  {r[3]}")
saving=tot_u-tot_g
w1w4=(rows[0][1]-rows[0][2])+(rows[3][1]-rows[3][2])
print()
print(f"TOTAL unguarded ${tot_u:.3f}  governed ${tot_g:.3f}  headline reduction {100*(1-tot_g/tot_u):.1f}%")
print(f"W1 (free local tier) + W4 (refusal) contribute ${w1w4:.3f} of ${saving:.3f} = {100*w1w4/saving:.1f}% of the headline saving")
