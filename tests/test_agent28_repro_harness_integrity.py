"""Release gate: a failed crash probe must not masquerade as a fix."""
from types import SimpleNamespace

import pytest

from scripts import audit_issue18_repro as repro


@pytest.mark.xfail(strict=True, reason="F10 repro reports false for an invalid crash setup; not a product pass")
def test_crash_probe_child_failure_is_inconclusive_not_unreproduced(tmp_path, monkeypatch):
    (tmp_path / "sandbox").mkdir()
    monkeypatch.setattr(
        repro.subprocess, "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr="child setup failed"),
    )
    try:
        result = repro.crash_append_duplicate(tmp_path)
    except (RuntimeError, AssertionError):
        return  # explicit harness failure is acceptable; never a passing product result
    assert result.get("reproduced") is not False, result
