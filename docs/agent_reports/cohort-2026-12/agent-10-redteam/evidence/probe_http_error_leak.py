"""Agent 10 red-team probe — HTTP URL leakage into durable sinks (read-only).

Target SHA: 77dad38ed05e4992a471f86c205a626e96ab81a0 (``main``).
No production module is modified. Synthetic transports are injected into the
real ``HttpGetCapability``; the real engine, real SQLite storage and the real
``sanitize_error_text`` boundary are used.

Question: with a NON-KEYWORD query parameter name (``receipt``) plus a fragment,
does a failing ``http.get`` still persist the query value / fragment into
durable state?

Cases
  L1  transport raises OSError whose text embeds the full request URL
  L2  same-origin containment refuses a redirect; the refusal message embeds
      the off-policy target URL (arbitrary query name + fragment)
  L3  positive control: HTTP 200 succeeds; the observation must carry the
      redacted presentation and no raw query/fragment value

Markers are unique tokens; each case scans every TEXT-affinity column of every
table in the task database, so the count is "sinks reached", not a hope.

Run: PYTHONPATH=. python probe_http_error_leak.py
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from arion.bootstrap import build_engine
from arion.capabilities.http import HttpGetCapability, HttpResponse, UrlBoundary
from arion.capabilities.registry import CapabilityError
from arion.intelligence.router import DeterministicRouter
from arion.orchestration.authz import ResourcePolicy
from arion.state.models import PlanStep, VerificationPolicy

OFFLINE_MODEL_CONFIG = SimpleNamespace(
    enabled=False, fallback_enabled=False, reflection_enabled=False
)
ORIGIN = "https://allowed.example.invalid"
OFF_ORIGIN = "https://offpolicy.example.invalid"


class OSErrorTransport:
    """Raises a transport-level OSError carrying the full request URL."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def get(self, url: str, timeout: float, max_bytes: int) -> HttpResponse:
        self.calls.append(url)
        raise OSError(f"Connection reset by peer while requesting {url}")


class RedirectEscapeTransport:
    """Returns a redirect that leaves the configured origin."""

    def __init__(self, target: str) -> None:
        self.calls: list[str] = []
        self.target = target

    def get(self, url: str, timeout: float, max_bytes: int) -> HttpResponse:
        self.calls.append(url)
        return HttpResponse(status=302, headers={"location": self.target}, body="")


class OkTransport:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def get(self, url: str, timeout: float, max_bytes: int) -> HttpResponse:
        self.calls.append(url)
        return HttpResponse(
            status=200,
            headers={"content-type": "text/plain"},
            body="payload",
        )


class FixedPlanner:
    last_source = "deterministic"

    def __init__(self, url: str):
        self.url = url
        self.last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        return [
            PlanStep(
                index=0,
                intent="fetch a URL",
                capability="http.get",
                action="get",
                scope="http:get",
                params={"url": self.url},
                verification=VerificationPolicy("non_empty"),
                max_attempts=1,  # isolate the persistence question from retries
            )
        ]

    def required_capabilities(self, goal_description):
        return {"http.get"}


def _policy() -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"http:get"},
        risk_deny=set(),
        risk_approve=set(),
        boundaries={"url": UrlBoundary({ORIGIN})},
    )


def _scan(db_path: Path, markers: list[str]) -> dict[str, Any]:
    """Scan every TEXT-affinity column of every table for the markers."""
    hits: dict[str, list[str]] = {m: [] for m in markers}
    samples: dict[str, str] = {}
    conn = sqlite3.connect(str(db_path))
    try:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        ]
        for table in tables:
            try:
                rows = conn.execute(f"SELECT * FROM {table}").fetchall()
                cols = [d[0] for d in conn.execute(f"SELECT * FROM {table}").description]
            except sqlite3.Error:
                continue
            for row in rows:
                for col, value in zip(cols, row):
                    if not isinstance(value, (str, bytes)):
                        continue
                    text = value.decode("utf-8", "replace") if isinstance(value, bytes) else value
                    for marker in markers:
                        if marker in text:
                            site = f"{table}.{col}"
                            hits[marker].append(site)
                            index = text.index(marker)
                            sample = text[max(0, index - 90): index + len(marker) + 40]
                            samples.setdefault(site, sample)
    finally:
        conn.close()
    return hits, samples


def _run(label: str, url: str, transport, markers: list[str]) -> dict:
    root = Path(tempfile.mkdtemp(prefix=f"agent10-http-{label}-"))
    (root / "sandbox").mkdir()
    db = root / "arion.db"
    planner = FixedPlanner(url)
    engine = build_engine(
        db,
        root / "sandbox",
        planner=planner,
        router=DeterministicRouter(planner),
        policy=_policy(),
        model_config=OFFLINE_MODEL_CONFIG,
    )
    # Replace the registered http.get with the injected transport, keeping the
    # production capability class and its containment logic.
    engine.registry.register(
        HttpGetCapability(transport=transport, allowed_origins={ORIGIN})
    )
    try:
        goal = engine.submit_goal("fetch a URL")
        engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        step = task.steps[0] if task.steps else None
        task_error = task.error
        step_error = step.error if step is not None else None
        observation = step.result if step is not None else None
    finally:
        engine.close()
    hits, samples = _scan(db, markers)
    return {
        "case": label,
        "goal_task_status": task.status.value,
        "step_status": step.status.value if step is not None else None,
        "task_error": task_error,
        "step_error": step_error,
        "observation": observation,
        "transport_calls": list(getattr(transport, "calls", [])),
        "marker_sink_hits": hits,
        "markers_persisted": sorted(m for m, sites in hits.items() if sites),
        "hit_samples": samples,
    }


def main() -> int:
    n1 = "RTNONCEQUERYVALUE1"
    f1 = "RTFRAGMENTVALUE1"
    leak_url = f"{ORIGIN}/data?receipt={n1}&page=2#{f1}"
    print(json.dumps(_run("L1-transport-oserror", leak_url, OSErrorTransport(), [n1, f1]), sort_keys=True))

    n2 = "RTNONCEQUERYVALUE2"
    f2 = "RTFRAGMENTVALUE2"
    target = f"{OFF_ORIGIN}/steal?receipt={n2}#{f2}"
    print(json.dumps(_run("L2-redirect-escape", f"{ORIGIN}/start", RedirectEscapeTransport(target), [n2, f2]), sort_keys=True))

    n3 = "RTNONCEQUERYVALUE3"
    f3 = "RTFRAGMENTVALUE3"
    ok_url = f"{ORIGIN}/data?receipt={n3}#{f3}"
    print(json.dumps(_run("L3-control-200", ok_url, OkTransport(), [n3, f3]), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
