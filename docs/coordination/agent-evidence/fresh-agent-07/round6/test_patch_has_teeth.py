"""Fresh-07 negative control for the proposed F10 patch (scratch, not in the repo).

The patched assertion is `"No module named 'arion'" in out.stderr`. These two cases
show it is not a tautology: a child that fails for a different reason must NOT pass.
"""
import subprocess
import sys


def _run(script):
    return subprocess.run([sys.executable, "-I", "-S", script], capture_output=True, text=True, timeout=60)


def test_child_failing_for_another_reason_does_not_pass():
    open("/tmp/teeth/other_failure.py", "w").write("raise SystemExit('some other breakage')\n")
    out = _run("/tmp/teeth/other_failure.py")
    assert out.returncode != 0
    assert "reproduced" not in out.stdout
    assert "No module named 'arion'" in out.stderr   # <-- must FAIL: wrong reason


def test_child_that_cannot_import_passes():
    open("/tmp/teeth/cannot_import.py", "w").write(
        "from arion.bootstrap import build_engine\nprint('unreachable')\n")
    out = _run("/tmp/teeth/cannot_import.py")
    assert out.returncode != 0
    assert "reproduced" not in out.stdout
    assert "No module named 'arion'" in out.stderr
