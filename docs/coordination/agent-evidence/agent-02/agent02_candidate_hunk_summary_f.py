import re, sys
from collections import defaultdict
from pathlib import Path
txt = Path(sys.argv[1]).read_text().splitlines()
lethal = defaultdict(set); n_l = 0
green_unnoticed = []; green_noticed = 0; inconc = []
for line in txt:
    m = re.match(r"^LETHAL (\S+):(\d+-\d+) \((\d+) lines, (\d+) executed, ([\d.]+)s\) kills (\d+): (.*)$", line)
    if m:
        n_l += 1
        ref = f"{m.group(1)}:{m.group(2)}"
        for node in m.group(7).split("; "):
            lethal[node].add(ref)
        continue
    m = re.match(r"^GREEN (\S+):(\d+-\d+) \((\d+) lines, (\d+) executed, ([\d.]+)s\) named gates still pass; wide set exit=(\d+) non-pass=(\d+): (.*)$", line)
    if m:
        if int(m.group(7)) == 0:
            green_unnoticed.append(f"{m.group(1)}:{m.group(2)} ({m.group(3)} lines, {m.group(4)} executed)")
        else:
            green_noticed += 1
        continue
    m = re.match(r"^INCONCLUSIVE (\S+):(\d+-\d+) ", line)
    if m:
        inconc.append(f"{m.group(1)}:{m.group(2)}")
print(f"# LETHAL hunk mutations: {n_l}")
for node in sorted(lethal):
    refs = sorted(lethal[node])
    print(f"  {node.split('::')[-1]}: {len(refs)} lethal hunks -> " + ", ".join(refs))
print(f"# GREEN hunks noticed by the wide set: {green_noticed}")
print(f"# GREEN hunks noticed by nothing in the 7-file gate set ({len(green_unnoticed)}):")
for g in green_unnoticed:
    print("  " + g)
print(f"# INCONCLUSIVE ({len(inconc)}): " + ", ".join(inconc))
print("# " + txt[-1])
