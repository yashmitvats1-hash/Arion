# Fresh-06 whole-run wrong-tree control (evidence-only). Redirects `arion` to a
# FOREIGN checkout in EVERY process, parent included. Models an editable install
# that points at another checkout while the tests are run from the tree under test.
import importlib.abc
import importlib.util
import os
import sys

_FOREIGN = os.environ.get("FRESH06_FOREIGN_ARION")


class _ForeignArionFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname != "arion" or not _FOREIGN:
            return None
        pkg = os.path.join(_FOREIGN, "arion")
        return importlib.util.spec_from_file_location(
            fullname, os.path.join(pkg, "__init__.py"),
            submodule_search_locations=[pkg])


sys.meta_path.insert(0, _ForeignArionFinder())
