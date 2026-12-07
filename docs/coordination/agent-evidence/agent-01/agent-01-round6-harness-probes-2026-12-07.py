#!/usr/bin/env python3
"""Agent 1 — Round 6 (Issue #79) harness probes at the remediation head.

Usage:
    PYTHONPATH=<tree at 81c013c> /tmp/r6/venv/bin/python \
        docs/coordination/agent-evidence/agent-01/agent-01-round6-harness-probes-2026-12-07.py \
        <repo root> <label>

Every probe is read-only with respect to the repository.  The one probe that
needs a second import path (H5, "editable install") installs a throw-away
meta-path finder into the *virtualenv* that runs this script and removes it in
a `finally` block; nothing under the repository is written.

H1  tests/test_capabilities.py::test_escape_via_symlink_blocked — why it skips.
H2  strict xfail absorption (the claim in tests/test_issue18_audit_regressions.py).
H3  tests/test_lock_fairness_subprocess.py::_read_json on dead / live-silent children.
H4  the `while queued is None: readline()` loop shape on a dead child.
H5  tests/test_f10_child_import_attestation.py — the "cannot import" control
    under a simulated editable install, and the `-I -S` remedy.
"""
from __future__ import annotations

import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time

REPO = pathlib.Path(sys.argv[1]).resolve()
LABEL = sys.argv[2] if len(sys.argv) > 2 else "tree"


def hdr(title: str) -> None:
    print(f"\n=== {title}")


print(f"Agent 1 Round 6 harness probes - tree={LABEL} - python {sys.version.split()[0]}")
try:
    import pytest

    print(f"pytest {pytest.__version__}")
except Exception as exc:  # pragma: no cover
    print(f"pytest unavailable: {exc}")
import arion

print(f"arion.__file__ = {arion.__file__}")

# --------------------------------------------------------------------------- #
hdr("H1 symlink false skip (tests/test_capabilities.py:45-55)")
from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.registry import CapabilityError

with tempfile.TemporaryDirectory() as td:
    tmp = pathlib.Path(td)
    root = tmp / "repo"
    root.mkdir()
    (root / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    outside = tmp / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    # the `sandbox` fixture in tests/conftest.py:59-65 already created this link
    (root / "escape.txt").symlink_to(outside)
    try:
        (root / "escape.txt").symlink_to(outside)
        print("second symlink_to: no error (unexpected)")
    except OSError as exc:
        print(f"second symlink_to -> {type(exc).__name__}: {exc}")
        print(f"  isinstance(exc, OSError) = {isinstance(exc, OSError)}  "
              f"-> the test's `except OSError: pytest.skip(...)` branch is taken")
    fresh = root / "escape-fresh.txt"
    fresh.symlink_to(outside)
    print(f"fresh link: is_symlink={fresh.is_symlink()} target={fresh.resolve()}")
    cap = FilesystemReadCapability(root)
    try:
        cap.execute("read", {"path": "escape-fresh.txt"})
        print("  read through the fresh link SUCCEEDED -> escape NOT blocked")
    except CapabilityError as exc:
        print(f"  read through the fresh link -> CapabilityError: {exc}")

# --------------------------------------------------------------------------- #
hdr("H2 strict xfail absorption (pytest semantics, measured)")
ABSORB = '''
import pytest

def test_plain_failure():
    raise RuntimeError("probe did not execute")

@pytest.mark.xfail(reason="strict", strict=True)
def test_strict_absorbs_runtime_error():
    raise RuntimeError("probe did not execute to completion")

@pytest.mark.xfail(reason="strict", strict=True)
def test_strict_absorbs_pytest_fail():
    pytest.fail("probe did not execute to completion")

class HarnessBreakage(RuntimeError):
    pass

@pytest.mark.xfail(reason="strict", strict=True, raises=AssertionError)
def test_raises_assertion_only_runtime_error():
    raise HarnessBreakage("probe did not execute to completion")

@pytest.mark.xfail(reason="strict", strict=True, raises=AssertionError)
def test_raises_assertion_only_pytest_fail():
    pytest.fail("probe did not execute to completion")

@pytest.mark.xfail(reason="strict", strict=True, raises=AssertionError)
def test_raises_assertion_only_assertion():
    assert False, "product defect still present"
'''
with tempfile.TemporaryDirectory() as td:
    d = pathlib.Path(td)
    (d / "test_absorb.py").write_text(ABSORB, encoding="utf-8")
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--no-header", "-rA",
         "test_absorb.py"],
        capture_output=True, text=True, cwd=str(d), timeout=300,
        env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
    )
    for line in out.stdout.splitlines():
        if line.startswith(("PASSED", "FAILED", "XFAIL", "XPASS", "ERROR")) or " passed" in line or " failed" in line:
            print(line)
    print(f"pytest exit = {out.returncode}")

# --------------------------------------------------------------------------- #
hdr("H3 tests/test_lock_fairness_subprocess.py::_read_json")
sys.path.insert(0, str(REPO))
from tests import test_lock_fairness_subprocess as lockfair  # noqa: E402


class _Alarm(Exception):
    pass


def _on_alarm(signum, frame):  # pragma: no cover - signal handler
    raise _Alarm()


signal.signal(signal.SIGALRM, _on_alarm)

# (a) child that exits immediately without printing
dead = subprocess.Popen([sys.executable, "-c", "pass"], stdout=subprocess.PIPE,
                        text=True, bufsize=1)
t0 = time.monotonic()
try:
    lockfair._read_json(dead, timeout=2)
    print("(a) dead child: returned without raising (unexpected)")
except AssertionError as exc:
    print(f"(a) dead child: AssertionError after {time.monotonic() - t0:.2f}s "
          f"({str(exc)[:60]})")
finally:
    dead.kill()
    dead.wait()

# (b) child that stays alive and silent
silent = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                          stdout=subprocess.PIPE, text=True, bufsize=1)
t0 = time.monotonic()
signal.alarm(6)
try:
    lockfair._read_json(silent, timeout=2)
    print("(b) live silent child: returned without raising (unexpected)")
except _Alarm:
    print(f"(b) live silent child: STILL BLOCKED after {time.monotonic() - t0:.2f}s "
          f"although timeout=2 (deadline is only checked between readline() calls)")
except AssertionError as exc:
    print(f"(b) live silent child: AssertionError after {time.monotonic() - t0:.2f}s "
          f"({str(exc)[:60]})")
finally:
    signal.alarm(0)
    silent.kill()
    silent.wait()

# --------------------------------------------------------------------------- #
hdr("H4 `while queued is None: line = proc.stdout.readline()` on a dead child")
dead2 = subprocess.Popen([sys.executable, "-c", "pass"], stdout=subprocess.PIPE,
                         text=True, bufsize=1)
dead2.wait(timeout=10)
queued = None
reads = 0
t0 = time.monotonic()
while queued is None and time.monotonic() - t0 < 1.0:
    line = dead2.stdout.readline().strip()
    reads += 1
    if line.startswith("QUEUED"):
        queued = line
print(f"dead child: {reads} readline() calls in 1.0s, queued={queued!r} "
      f"-> the loop never terminates (EOF returns '' forever)")
dead2.stdout.close()

# --------------------------------------------------------------------------- #
hdr("H5 F10 'cannot import' control under a simulated editable install")
import site  # noqa: E402

FINDER = '''import importlib.machinery, pathlib, sys
REPO = {repo!r}
class _EditableFinder:
    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        if fullname == "arion" or fullname.startswith("arion."):
            base = pathlib.Path(REPO).joinpath(*fullname.split("."))
            return importlib.machinery.PathFinder.find_spec(fullname, [str(base.parent)], target)
        return None
sys.meta_path.append(_EditableFinder)
'''
site_dir = pathlib.Path(site.getsitepackages()[0])
finder_py = site_dir / "__editable___arion_sim_finder.py"
finder_pth = site_dir / "__editable__.arion_sim.pth"
script = REPO / "scripts" / "audit_issue18_repro.py"
env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
try:
    finder_py.write_text(FINDER.format(repo=str(REPO)), encoding="utf-8")
    finder_pth.write_text("import __editable___arion_sim_finder\n", encoding="utf-8")
    with tempfile.TemporaryDirectory() as td:
        probe = subprocess.run([sys.executable, "-c", "import arion; print(arion.__file__)"],
                               capture_output=True, text=True, timeout=120, cwd=td, env=env)
        print(f"editable simulation active: from a foreign cwd, `import arion` -> "
              f"{probe.stdout.strip() or probe.stderr.strip().splitlines()[-1:]}  (rc={probe.returncode})")
        for label, extra in (("control as written (no -I -S)", []),
                             ("remedy: -I -S", ["-I", "-S"])):
            out = subprocess.run(
                [sys.executable, *extra, str(script), "--case", "crash_append_duplicate"],
                capture_output=True, text=True, timeout=300, cwd=td, env=env,
            )
            verdict_line = [ln for ln in out.stdout.splitlines() if ln.startswith("{")]
            print(f"{label}: rc={out.returncode} "
                  f"'reproduced' in stdout={'reproduced' in out.stdout} "
                  f"verdict_rows={len(verdict_line)} "
                  f"stderr_tail={out.stderr.strip().splitlines()[-1:]}")
finally:
    finder_py.unlink(missing_ok=True)
    finder_pth.unlink(missing_ok=True)
print("simulated editable finder removed")

# --------------------------------------------------------------------------- #
hdr("H6 CLI-watch false green: a child that cannot start still passes the gate")
import shutil  # noqa: E402

mutant = pathlib.Path(tempfile.mkdtemp()) / "mutant"
shutil.copytree(
    REPO, mutant,
    ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc"),
)
cli = mutant / "arion" / "interfaces" / "cli.py"
src = cli.read_text(encoding="utf-8")
guard = 'if __name__ == "__main__":'
assert src.count(guard) == 1, "unexpected __main__ guard layout"
override = (
    "_orig_main = main\n"
    "def main(argv=None):\n"
    "    _argv = list(sys.argv[1:] if argv is None else argv)\n"
    "    if '--follow' in _argv:\n"
    "        raise RuntimeError('MUTANT: simulated follow-startup failure')\n"
    "    return _orig_main(argv)\n\n"
)
cli.write_text(src.replace(guard, override + guard), encoding="utf-8")
menv = dict(os.environ)
menv["PYTHONPATH"] = str(mutant)
child = subprocess.run(
    [sys.executable, "-m", "arion.interfaces.cli", "scheduler", "watch", "--follow",
     "--db", str(mutant / "x.db")],
    capture_output=True, text=True, timeout=120, cwd=str(mutant), env=menv,
)
print(f"mutant child: rc={child.returncode} stderr_tail={child.stderr.strip().splitlines()[-1:]}")
t0 = time.monotonic()
out = subprocess.run(
    [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--no-header", "-q", "-rA",
     "tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only"],
    capture_output=True, text=True, timeout=300, cwd=str(mutant), env=menv,
)
for line in out.stdout.splitlines():
    if line.startswith(("PASSED", "FAILED", "ERROR")) or " passed" in line or " failed" in line:
        print(line)
print(f"mutant gate: pytest exit={out.returncode} after {time.monotonic() - t0:.2f}s "
      f"(the child never started the follow loop, the gate still reports a pass)")
shutil.rmtree(mutant.parent, ignore_errors=True)
print("mutant copy removed")
