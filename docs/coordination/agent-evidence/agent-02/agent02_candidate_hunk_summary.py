import re, sys
from collections import defaultdict
from pathlib import Path
txt = Path(sys.argv[1]).read_text().splitlines()
lethal = defaultdict(list)   # gate -> [(file:range, kills)]
green, inconc, nodes = [], [], []
for line in txt:
    m = re.match(r"^LETHAL (\S+):(\d+-\d+) \((\d+) lines, (\d+) executed, ([\d.]+)s\) kills (\d+): (.*)$", line)
    if m:
        ref = f"{m.group(1)}:{m.group(2)}"
        for node in m.group(7).split("; "):
            gate = node.split("::")[-1].split("[")[0]
            lethal[gate].append(ref)
        continue
    m = re.match(r"^GREEN (\S+):(\d+-\d+) \((\d+) lines, (\d+) executed, ([\d.]+)s\) named gates still pass; wide set exit=(\d+) non-pass=(\d+): (.*)$", line)
    if m:
        green.append((f"{m.group(1)}:{m.group(2)}", int(m.group(3)), int(m.group(4)), int(m.group(7)), m.group(8)[:230]))
        continue
    m = re.match(r"^INCONCLUSIVE (\S+):(\d+-\d+) ", line)
    if m:
        inconc.append(f"{m.group(1)}:{m.group(2)}")
        continue
    if line.startswith("  tests/"):
        nodes.append(line.strip())
print(f"# nodes in this run: {len(nodes)}")
print("# per-gate LETHAL hunks (removing the hunk's added lines makes the gate node fail/error)")
for gate in sorted(lethal):
    refs = sorted(set(lethal[gate]))
    print(f"  {gate}: {len(refs)} -> " + ", ".join(refs))
print(f"# GREEN hunks ({len(green)}): named gates still pass; 'wide non-pass' = other tests in the 7-file gate set that fail")
for ref, n, ex, wn, sample in green:
    print(f"  {ref} ({n} lines, {ex} executed) wide_non_pass={wn} :: {sample}")
print(f"# INCONCLUSIVE ({len(inconc)}): " + ", ".join(inconc))
print("# tail: " + txt[-1])
