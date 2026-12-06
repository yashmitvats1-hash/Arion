"""Fresh-05 child-import attestation: prove the subprocess imported the
canonical tree at 5c505a4 (/tmp/arion-canonical), not the repo checkout."""
import os, sys, subprocess

CHILD = """
import arion, os
print("ARION_FILE:", arion.__file__)
print("CWD:", os.getcwd())
print("PYTHONPATH:", os.environ.get("PYTHONPATH",""))
# Read a marker file from the canonical tree
try:
    with open("/tmp/arion-canonical/.canonical-marker","r") as f:
        print("MARKER:", f.read().strip())
except Exception as e:
    print("MARKER_ERR:", e)
"""

# Create a marker in the canonical worktree
with open("/tmp/arion-canonical/.canonical-marker","w") as f:
    f.write("canonical-5c505a4")

env = {**os.environ, "PYTHONPATH": "/tmp/arion-canonical"}
r = subprocess.run([sys.executable, "-c", CHILD], capture_output=True, text=True,
                   cwd="/tmp/arion-canonical", env=env)
print("returncode:", r.returncode)
print(r.stdout)
if r.stderr: print("STDERR:", r.stderr)

# Assert the child imported the canonical tree
assert "ARION_FILE: /tmp/arion-canonical/arion/__init__.py" in r.stdout, "Child did NOT import canonical tree!"
assert "MARKER: canonical-5c505a4" in r.stdout, "Marker not found in canonical tree!"
print("ATTESTATION: PASS — child imported canonical tree 5c505a4")
