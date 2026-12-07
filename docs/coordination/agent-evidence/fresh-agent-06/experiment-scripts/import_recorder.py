"""Fresh-06 import recorder (measurement only; never changes what a process imports).

Installed into a disposable virtualenv's site-packages through a one-line ``.pth`` file
(``import zz_fresh06_import_recorder``) so that it is active in EVERY process started by that
interpreter, including children that delete or replace ``PYTHONPATH``.

It wraps ``builtins.__import__`` and ``importlib.import_module`` and, after the first successful
import of the top-level package ``arion`` in a process, appends one line to
``$FRESH06_IMPORT_LOG``: pid, argv0, whether pytest is loaded, and ``sys.modules["arion"].__file__``
— the path the process actually ended up with. Resolution is never influenced: the wrappers call
the real functions and record afterwards.

Two earlier designs were rejected and are kept here as a note, because both under-report:
* a finder appended to ``sys.meta_path`` is never consulted for names ``PathFinder`` resolves;
* a finder inserted at the front is blind to other finders inserted in front of it (for example a
  ``sitecustomize`` hook), and asking ``PathFinder`` alone misses later meta-path finders such as a
  setuptools editable install.
The ``__import__`` wrapper observes the outcome regardless of which finder resolved the name.

Evidence-only: it lives under docs/, is not a test, and is not one of the proposed probes.
"""
import builtins
import importlib
import os
import sys

_LOG = os.environ.get("FRESH06_IMPORT_LOG")


def _record(origin):
    if not _LOG:
        return
    try:
        with open(_LOG, "a", encoding="utf-8") as fh:
            fh.write("%d\t%s\t%s\t%s\n" % (
                os.getpid(),
                (sys.argv[0] if sys.argv else ""),
                "pytest" if "pytest" in sys.modules else "-",
                origin or "<no __file__>",
            ))
    except OSError:
        pass


def _note():
    mod = sys.modules.get("arion")
    if mod is None or getattr(mod, "_fresh06_recorded", False):
        return
    try:
        mod._fresh06_recorded = True
    except Exception:
        return
    _record(getattr(mod, "__file__", None))


def _is_arion(name):
    return name == "arion" or name.startswith("arion.")


_real_import = builtins.__import__


def _failed(exc):
    _record("<IMPORT FAILED: %s: %s>" % (type(exc).__name__, str(exc)[:120]))


def _import(name, globals=None, locals=None, fromlist=(), level=0):
    try:
        module = _real_import(name, globals, locals, fromlist, level)
    except BaseException as exc:
        if _is_arion(name):
            _failed(exc)
        raise
    if _is_arion(name):
        _note()
    return module


builtins.__import__ = _import

_real_import_module = importlib.import_module


def _import_module(name, package=None):
    try:
        module = _real_import_module(name, package)
    except BaseException as exc:
        if _is_arion(name):
            _failed(exc)
        raise
    if _is_arion(name):
        _note()
    return module


importlib.import_module = _import_module
