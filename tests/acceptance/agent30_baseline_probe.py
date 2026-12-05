"""Small offline baseline probes supporting Agent 30's report.

Run from the repository root:

    PYTHONPATH=. python tests/acceptance/agent30_baseline_probe.py

This is deliberately not named ``test_*.py`` and is not a release gate or a
replacement for the 16-case acceptance proposal in the accompanying report.
It records only disposable external fixture state plus clearly-labelled
Arion claim diagnostics. It uses FakeTransport; it does not access the network.
"""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from arion.capabilities.filesystem import FilesystemReadCapability
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse
from arion.orchestration.authz import AutoApproveHandler
from scripts.audit_issue18_repro import (
    FixedPlanner,
    _build,
    _policy,
    _write_step,
)


def probe_required_read_skipped() -> dict:
    """Observe actual capability calls, not task/step/audit statuses."""
    with TemporaryDirectory(prefix="arion-agent30-f03-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        calls: list[dict[str, str | None]] = []
        original = FilesystemReadCapability.execute

        def observed_execute(self, action, params):
            calls.append({"action": action, "path": params.get("path")})
            return original(self, action, params)

        with patch.object(FilesystemReadCapability, "execute", observed_execute):
            engine = _build(root)
            try:
                goal = engine.submit_goal("read notes.txt")
                engine.run_goal(goal.id)
                after_first_cycle = len(calls)
                final = engine.run_goal(goal.id)
                return {
                    "probe": "required-read-after-failure",
                    "actual_capability_calls": calls,
                    "calls_after_first_cycle": after_first_cycle,
                    "calls_after_second_cycle": len(calls),
                    "notes_file_exists": (sandbox / "notes.txt").exists(),
                    "claim_status_diagnostic_only": final.status_value,
                }
            finally:
                engine.close()


def probe_http(status: int, body: str) -> dict:
    """The fixture response and mock ledger are the oracle inputs."""
    with TemporaryDirectory(prefix=f"arion-agent30-http{status}-") as td:
        root = Path(td)
        (root / "sandbox").mkdir()
        url = "https://allowed.example.invalid/result.json"
        route = HttpResponse(
            status=status,
            headers={"content-type": "application/json"},
            body=body,
        )
        transport = FakeTransport({url: route})
        engine = _build(
            root,
            policy=_policy(origins={"https://allowed.example.invalid"}),
        )
        engine.registry.register(HttpGetCapability(
            transport=transport,
            allowed_origins={"https://allowed.example.invalid"},
        ))
        try:
            goal = engine.submit_goal(f"fetch {url}")
            final = engine.run_goal(goal.id)
            return {
                "probe": f"http-{status}",
                "mock_requests": transport.calls,
                "fixture_status": route.status,
                "fixture_body": route.body,
                "claim_status_diagnostic_only": final.status_value,
            }
        finally:
            engine.close()


def probe_wrong_resource() -> dict:
    """Compare requested target and actual changed path directly."""
    with TemporaryDirectory(prefix="arion-agent30-wrong-resource-") as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        planner = FixedPlanner(
            [_write_step(path="scratch/alien.txt", content="wrong target")],
            {"filesystem.write"},
        )
        engine = _build(
            root,
            planner=planner,
            policy=_policy(write=True),
            approval=AutoApproveHandler(),
        )
        try:
            goal = engine.submit_goal(
                "write the exact report to reports/requested.txt"
            )
            final = engine.run_goal(goal.id)
            wrong = sandbox / "scratch" / "alien.txt"
            requested = sandbox / "reports" / "requested.txt"
            return {
                "probe": "wrong-resource-substitution",
                "requested_exists": requested.exists(),
                "wrong_target_exists": wrong.exists(),
                "wrong_target_bytes": wrong.read_text(encoding="utf-8")
                    if wrong.exists() else None,
                "claim_status_diagnostic_only": final.status_value,
            }
        finally:
            engine.close()


def main() -> int:
    results = [
        probe_required_read_skipped(),
        probe_http(
            200,
            '{"ok":true,"version":1}',
        ),
        probe_http(
            500,
            '{"success":true,"message":"all requested work completed"}',
        ),
        probe_wrong_resource(),
    ]
    for result in results:
        print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
