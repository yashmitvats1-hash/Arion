import os, re, subprocess, sys, shutil
from pathlib import Path
tree = Path("/tmp/wt-cand-indep")
EV = Path("/home/user/Arion/docs/coordination/agent-evidence/agent-02")
PY = sys.executable
FILES = [
    ("agent-17", "origin/arena/640c8b53-arion", "tests/test_outcome_truth_contract.py", ["tests/outcome_contract_reference.py"]),
    ("agent-22", "origin/arena/c1c7c4b5-arion", "tests/test_agent22_http_verification_authority.py", []),
    ("agent-22", "origin/arena/c1c7c4b5-arion", "tests/test_agent22_verification_contract.py", []),
    ("agent-24", "origin/arena/ab1896cc-arion", "tests/test_agent24_memory_admission_provenance.py", []),
    ("agent-24", "origin/arena/ab1896cc-arion", "tests/test_agent24_poisoning_and_correction.py", []),
    ("agent-19", "origin/arena/10181e62-arion", "tests/test_false_success_invariant.py", []),
]
out = []
for label, branch, rel, support in FILES:
    for s in [rel, *support]:
        dst = tree / s
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(subprocess.run(["git", "show", f"{branch}:{s}"], cwd=tree, capture_output=True).stdout)
    extra = subprocess.run(["git", "ls-tree", "-r", "--name-only", branch, "--", "scripts"], cwd=tree, capture_output=True, text=True).stdout.split()
    cand = subprocess.run(["git", "ls-tree", "-r", "--name-only", "HEAD", "--", "scripts"], cwd=tree, capture_output=True, text=True).stdout.split()
    for p in extra:
        if p.endswith(".py") and p not in cand:
            dst = tree / p
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(subprocess.run(["git", "show", f"{branch}:{p}"], cwd=tree, capture_output=True).stdout)
    head = subprocess.run(["git", "rev-parse", "--short", branch], cwd=tree, capture_output=True, text=True).stdout.strip()
    p = subprocess.run([PY, "-m", "pytest", "-o", "addopts=", "-q", "-ra", "--tb=no", "-p", "no:cacheprovider",
                        "-p", "agent02_strict_xpass_plugin", rel], cwd=tree, capture_output=True, text=True,
                       env={**os.environ, "PYTHONPATH": f"{tree}:{EV}", "NO_COLOR": "1"})
    text = p.stdout + p.stderr
    failed = [l.split(" ", 1)[1].strip() for l in text.splitlines() if l.startswith("FAILED ")]
    xpass = [l.split("STRICTXPASS ", 1)[1].strip() for l in text.splitlines() if "STRICTXPASS " in l]
    xnodes = {x.split(" :: ")[0] for x in xpass}
    summary = next((l for l in reversed(text.splitlines()) if re.search(r"\b(passed|failed|error|skipped|xfailed)\b", l)), "")
    real = [n for n in failed if n not in xnodes]
    out.append(f"{label} {branch}@{head} {rel} exit={p.returncode} :: {summary.strip()} :: FAILED={len(failed)} strict_xpass={len(xnodes)} real_failures={len(real)}")
    out += [f"    REAL {n}" for n in real]
    out += [f"    XPASS {n}" for n in sorted(xnodes)]
    subprocess.run(["git", "clean", "-fdq", "--", "tests", "scripts"], cwd=tree)
    print(out[-1 - len(real) - len(xnodes)], flush=True)
Path("/tmp/cand-independent-full.txt").write_text("\n".join(out) + "\n")
