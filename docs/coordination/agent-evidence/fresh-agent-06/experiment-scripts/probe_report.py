"""Fresh-06 import probe for the environment matrix (prints; asserts nothing).

usage: python probe_report.py <TREE_UNDER_TEST> <OUTSIDE_DIR> <NOPIN_SCRIPT>

Prints what each child shape used on the pin resolves ``arion`` to under the CURRENT
interpreter/install state. Shapes 1-4 are the spawn patterns the pin's tests use;
shape 5 is a child that does not pin the tree at all; shapes 6-7 model the pytest parent
started inside / outside the checkout. Evidence-only; not a test.
"""
import os
import subprocess
import sys

CAND = os.path.abspath(sys.argv[1])
OUTSIDE = os.path.abspath(sys.argv[2])
NOPIN = os.path.abspath(sys.argv[3])


def child(args, env=None, cwd=None):
    p = subprocess.run([sys.executable, *args], capture_output=True, text=True, env=env, cwd=cwd or CAND)
    out = p.stdout.strip()
    if out:
        return out
    err = p.stderr.strip().splitlines()
    return "ERR " + (err[-1] if err else "(no output)")


def show(label, value):
    print(f"{label:44} {value}")


inline = f"import sys; sys.path.insert(0, {CAND!r}); import arion; print(arion.__file__)"
worker = (f"import sys; sys.path.insert(0, {CAND + '/scripts'!r}); "
          f"sys.path.insert(0, {CAND!r}); import arion; print(arion.__file__)")
mod = "import importlib; print(importlib.import_module('arion').__file__)"
f10 = f"import sys; sys.path.insert(0, {CAND + '/scripts'!r}); import arion; print(arion.__file__)"
env_pp = dict(os.environ)
env_pp["PYTHONPATH"] = os.pathsep.join([CAND, env_pp.get("PYTHONPATH", "")]).rstrip(os.pathsep)

show("1 child inline -c, insert(tree), cwd=tree", child(["-c", inline]))
show("2 child worker pattern, insert(tree)", child(["-c", worker]))
show("3 child -m style, cwd=tree, no insert", child(["-c", mod]))
show("4 child F10 pattern, PYTHONPATH=tree", child(["-c", f10], env=env_pp))
show("5 child script, NO pin, cwd=tree", child([NOPIN]))
show("6 parent model: python -c, cwd=tree", child(["-c", "import arion; print(arion.__file__)"]))
show("7 parent model: python -c, cwd=outside", child(["-c", "import arion; print(arion.__file__)"], cwd=OUTSIDE))
