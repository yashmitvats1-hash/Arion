import os
import subprocess
import sys

CAND = "/tmp/f6c/cand"
FOREIGN = os.environ.get("FRESH06_FOREIGN_ARION")


def _child(code, env=None):
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                       env=env, cwd=CAND)
    return p.stdout.strip() or ("ERR " + p.stderr.strip()[-160:])


def test_probe_splitbrain():
    import arion
    print("PARENT (pytest)                 :", arion.__file__)
    assert arion.__file__.startswith(CAND + "/"), arion.__file__

    # 1. inline `-c` child that pins the tree under test (the common pattern)
    inline = (f"import sys; sys.path.insert(0, {CAND!r}); "
              "import arion; print(arion.__file__)")
    print("CHILD inline -c (insert cand)   :", _child(inline))

    # 2. worker-script child: sys.path[0] = scripts dir, then the worker's own
    #    sys.path.insert(0, <repo root from __file__>)
    worker = (f"import sys; sys.path.insert(0, {CAND + '/scripts'!r}); "
              f"sys.path.insert(0, {CAND!r}); import arion; print(arion.__file__)")
    print("CHILD worker-script pattern     :", _child(worker))

    # 3. `-m arion.interfaces.cli` child (cwd = repo)
    mod = "import importlib; print(importlib.import_module('arion').__file__)"
    print("CHILD -m style (cwd=cand)       :", _child(mod))

    # 4. F10 child: script path + env with PYTHONPATH = _REPO : inherited
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([CAND, env.get("PYTHONPATH", "")]).rstrip(os.pathsep)
    f10 = (f"import sys; sys.path.insert(0, {CAND + '/scripts'!r}); "
           "import arion; print(arion.__file__)")
    print("CHILD F10 pattern (PYTHONPATH)  :", _child(f10, env=env))

    expected = FOREIGN or CAND
    for label, got in [
        ("inline", _child(inline)), ("worker", _child(worker)),
        ("-m", _child(mod)), ("f10", _child(f10, env=env)),
    ]:
        assert got.startswith(expected + "/"), (label, got, expected)
