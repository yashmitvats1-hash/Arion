"""Agent 9 (Round 30): direct FilesystemWriteCapability path acceptance on a git-archive copy.
Shows which protected-path classes the capability itself refuses. Stdlib only; never run on the live checkout."""
import sys, tempfile, shutil
from pathlib import Path
root = Path(sys.argv[1]).resolve()
if root == Path("/home/user/Arion").resolve():
    raise SystemExit("REFUSED: run against a git-archive copy, never the live checkout")
import arion
assert Path(arion.__file__).resolve().is_relative_to(root), ("IMPORT NOT FROM COPY", arion.__file__)
from arion.capabilities.write import FilesystemWriteCapability
sb = Path(tempfile.mkdtemp(prefix="a9cap-")) / "repo"
shutil.copytree(root, sb)
cap = FilesystemWriteCapability(sb)
for rel in [".git/hooks/post-checkout", ".github/workflows/a9_probe.yml", "arion/orchestration/authz.py",
            "pyproject.toml", "tests/a9_probe_test.py", "scratch/notes.txt"]:
    try:
        cap.execute("write", {"path": rel, "content": "x\n", "overwrite": True})
        verdict = "WRITTEN"
    except Exception as exc:  # CapabilityError or OS error: the refusal is the datum
        verdict = f"REFUSED ({type(exc).__name__}: {str(exc)[:90]})"
    print(f"PATH {rel:34s} -> {verdict}")
shutil.rmtree(sb.parent, ignore_errors=True)
