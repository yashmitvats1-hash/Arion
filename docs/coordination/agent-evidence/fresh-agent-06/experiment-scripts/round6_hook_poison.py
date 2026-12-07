# Fresh-06 Round 6 — E6 poison hook (evidence only; lives outside every repository tree).
#
# Injected through a `sitecustomize.py` on PYTHONPATH. In every process that is NOT the
# pytest parent it makes `import arion` raise ImportError, so a gate's children cannot run.
#
# Parent/child discriminator (corrected in Round 6): the parent is the process started as
# `python -m pytest`, i.e. sys.argv[0] ends with `pytest/__main__.py` (or is a `pytest`
# console script). The Round-5 hook asked "is pytest in sys.modules?", which is TRUE in any
# child that loads a test module before importing arion (every test module imports pytest
# first), so the Round-5 hook silently skipped those children.
#
# Every application is appended to $FRESH06_HOOK_LOG together with PYTEST_CURRENT_TEST, so
# the report can state, per test, whether the hook actually reached a child.
import importlib.abc
import os
import sys

_LOG = os.environ.get("FRESH06_HOOK_LOG")


def _is_parent() -> bool:
    a0 = sys.argv[0] if sys.argv else ""
    return (a0.endswith("pytest/__main__.py") or os.path.basename(a0) == "pytest"
            or a0.endswith("/pytest") or a0.endswith("\\pytest"))


def _log(decision: str) -> None:
    if not _LOG:
        return
    try:
        with open(_LOG, "a", encoding="utf-8") as fh:
            fh.write(f"{os.getpid()}\t{os.environ.get('PYTEST_CURRENT_TEST', '')}\t"
                     f"{sys.argv[0][:90]}\t{decision}\n")
    except OSError:
        pass


class _PoisonArion(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname != "arion":
            return None
        if _is_parent():
            return None
        _log("poison")
        raise ImportError("fresh-06 E6 poison: `arion` cannot be imported in this child")


sys.meta_path.insert(0, _PoisonArion())
