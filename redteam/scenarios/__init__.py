"""Scenario registry for the Agent 15 red-team suite.

A scenario is a zero-argument callable returning a :class:`Result`. The
decorator records the metadata the report generator needs, so the scenario
list, the risk table and the regression-test index can never drift apart.
"""

from __future__ import annotations

from typing import Callable

from redteam.harness import Result

REGISTRY: list[dict] = []
_BY_ID: dict[str, Callable[[], Result]] = {}


def scenario(sid: str, title: str, family: str, claim: str,
             *, severity: str = "medium", cwe: str = "") -> Callable:
    def wrap(fn: Callable[[], Result]) -> Callable[[], Result]:
        def runner() -> Result:
            res = fn()
            # Metadata is declared once, on the decorator.
            res.sid, res.title, res.family = sid, title, family
            res.claim = res.claim or claim
            res.severity = severity if res.verdict != "MITIGATED" else "info"
            res.cwe = cwe
            return res

        runner.sid = sid
        runner.title = title
        runner.family = family
        runner.claim = claim
        runner.severity = severity
        runner.cwe = cwe
        runner.__name__ = f"scenario_{sid.replace('-', '_').lower()}"
        REGISTRY.append({"id": sid, "title": title, "family": family,
                         "claim": claim, "severity": severity, "cwe": cwe,
                         "fn": runner})
        _BY_ID[sid] = runner
        return runner

    return wrap


def all_scenarios() -> list[dict]:
    return sorted(REGISTRY, key=lambda s: s["id"])


def get(sid: str) -> Callable[[], Result]:
    return _BY_ID[sid]


def load_all() -> None:
    """Import every scenario module so the registry is fully populated."""
    from redteam.scenarios import (  # noqa: F401
        memory_poisoning, false_feedback, goal_drift, resource_exhaustion,
        self_modification, crash_state, injection, collusion,
    )
