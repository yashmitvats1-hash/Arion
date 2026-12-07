# Fresh-06 Round 6 — E6 foreign hook (evidence only; lives outside every repository tree).
#
# Injected through a `sitecustomize.py` on PYTHONPATH. In every process that is NOT the
# pytest parent it resolves the top-level `arion` package to the tree named by
# $FRESH06_FOREIGN_ARION, i.e. a MetaPathFinder ahead of PathFinder: the model of a strict
# editable install / stale-install finder that wins the import race.
#
# Parent/child discriminator: see round6_hook_poison.py (argv-based; corrected in Round 6).
# Every application is appended to $FRESH06_HOOK_LOG together with PYTEST_CURRENT_TEST.
import importlib.abc
import importlib.util
import os
import sys

_FOREIGN = os.environ.get("FRESH06_FOREIGN_ARION")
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


class _ForeignArion(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname != "arion" or not _FOREIGN:
            return None
        if _is_parent():
            return None
        _log("foreign")
        pkg = os.path.join(_FOREIGN, "arion")
        return importlib.util.spec_from_file_location(
            fullname, os.path.join(pkg, "__init__.py"), submodule_search_locations=[pkg])


sys.meta_path.insert(0, _ForeignArion())
