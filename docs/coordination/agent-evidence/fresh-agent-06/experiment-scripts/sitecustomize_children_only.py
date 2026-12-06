# Fresh-06 split-brain control (evidence-only; lives outside every repository tree).
# Redirects the top-level `arion` import to a FOREIGN checkout in every process
# that is NOT the pytest parent, so the parent runs the tree under test while
# each spawned child resolves `arion` elsewhere. Models a strict-mode editable
# install / stale-install finder, i.e. a MetaPathFinder ahead of PathFinder.
import importlib.abc
import importlib.util
import os
import sys

_FOREIGN = os.environ.get("FRESH06_FOREIGN_ARION")


class _ForeignArionFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname != "arion" or not _FOREIGN:
            return None
        if "pytest" in sys.modules:        # the parent test process keeps the tree under test
            return None
        pkg = os.path.join(_FOREIGN, "arion")
        return importlib.util.spec_from_file_location(
            fullname, os.path.join(pkg, "__init__.py"),
            submodule_search_locations=[pkg])


sys.meta_path.insert(0, _ForeignArionFinder())
