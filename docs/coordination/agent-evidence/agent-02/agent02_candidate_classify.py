import re, sys
from pathlib import Path
src = Path(sys.argv[1]).read_text().splitlines()
out = []
cur = None
for line in src:
    if line.startswith("agent-"):
        cur = {"head": line, "failed": [], "xpass": [], "more": 0}
        out.append(cur)
    elif cur is not None:
        m = re.match(r"    FAILED (\S+)", line)
        if m:
            cur["failed"].append(m.group(1))
        m = re.match(r"    strictxpass (\S+)", line)
        if m:
            cur["xpass"].append(m.group(1))
        m = re.match(r"    \.\.\. (\d+) more strict XPASS nodes", line)
        if m:
            cur["more"] = int(m.group(1))
tot_f = tot_x = tot_real = 0
print("# classification of every FAILED node: REAL (assertion/exception) vs STRICT-XPASS (requirement met, still booked xfail)")
for c in out:
    x = set(c["xpass"])
    real = [n for n in c["failed"] if n not in x]
    xp = [n for n in c["failed"] if n in x]
    unknown = [n for n in c["xpass"] if n not in c["failed"]]
    tot_f += len(c["failed"]); tot_x += len(x) + c["more"]; tot_real += len(real)
    if not c["failed"] and not x:
        continue
    print(f"{c['head'].split(' ')[0]} {c['head'].split(' ')[2]} failed={len(c['failed'])} strict_xpass={len(x) + c['more']} real_failures={len(real)}")
    for n in real:
        print("    REAL " + n)
    for n in unknown:
        print("    XPASS-not-in-failed " + n)
print(f"# totals: FAILED nodes={tot_f}; strict XPASS={tot_x}; real failures={tot_real}")
