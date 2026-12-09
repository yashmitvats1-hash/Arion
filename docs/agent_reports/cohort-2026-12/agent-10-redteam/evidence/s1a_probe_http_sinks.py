"""Agent 10 / S1-A task 5 — arbitrary URL material through every durable sink.

Target SHA: 77dad38ed05e4992a471f86c205a626e96ab81a0 (``main``).
No production module is modified: synthetic transports are injected into the
real ``HttpGetCapability``; the real engine, real SQLite storage and the real
``sanitize_error_text`` boundary do the persisting.

Arms (all values are synthetic, non-secret markers):
  L1  transport OSError whose text embeds the full request URL
  L2  same-origin containment refusal embedding an off-policy target URL
  L3  HTTP 200 control (observation-level redaction is expected to hold)
  L4  URL with userinfo -> capability must refuse WITHOUT echoing credentials
  L5  malformed URL (port out of range) whose message echoes the whole URL
  L6  wrapped/nested CapabilityError raised by the transport (cause chain)

Every arm scans all TEXT-affinity columns of all tables in the task database.

Run: PYTHONPATH=. python s1a_probe_http_sinks.py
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


class RaisingTransport:
    def __init__(self, exc: BaseException) -> None:
        self.calls: list[str] = []
        self.exc = exc

    def get(self, url: str, timeout: float, max_bytes: int) -> HttpResponse:
        self.calls.append(url)
        raise self.exc


class RedirectEscapeTransport:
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
        return HttpResponse(status=200, headers={"content-type": "text/plain"}, body="payload")


class FixedPlanner:
    last_source = "deterministic"

    def __init__(self, url: str):
        self.url = url
        self.last_transformation = None

    def plan(self, goal_description, task_id, registry, context=None):
        return [PlanStep(
            index=0, intent="fetch a URL", capability="http.get", action="get",
            scope="http:get", params={"url": self.url},
            verification=VerificationPolicy("non_empty"), max_attempts=1,
        )]

    def required_capabilities(self, goal_description):
        return {"http.get"}


def _policy() -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"http:get"}, risk_deny=set(), risk_approve=set(),
        boundaries={"url": UrlBoundary({ORIGIN})},
    )


def _scan(db_path: Path, markers: list[str]) -> tuple[dict[str, list[str]], dict[str, str]]:
    hits: dict[str, list[str]] = {m: [] for m in markers}
    samples: dict[str, str] = {}
    conn = sqlite3.connect(str(db_path))
    try:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for table in tables:
            try:
                cursor = conn.execute(f"SELECT * FROM {table}")
                cols = [d[0] for d in cursor.description]
                rows = cursor.fetchall()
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
                            samples.setdefault(
                                site, text[max(0, index - 80): index + len(marker) + 30])
    finally:
        conn.close()
    return hits, samples


def _run(label: str, url: str, transport, markers: list[str]) -> dict:
    root = Path(tempfile.mkdtemp(prefix=f"agent10-http-{label}-"))
    (root / "sandbox").mkdir()
    db = root / "arion.db"
    planner = FixedPlanner(url)
    engine = build_engine(
        db, root / "sandbox", planner=planner,
        router=DeterministicRouter(planner), policy=_policy(),
        model_config=OFFLINE_MODEL_CONFIG,
    )
    engine.registry.register(
        HttpGetCapability(transport=transport, allowed_origins={ORIGIN}))
    raised = None
    try:
        goal = engine.submit_goal("fetch a URL")
        try:
            engine.run_goal(goal.id)
        except BaseException as exc:  # a crash is a result too, not a probe bug
            raised = f"{type(exc).__name__}: {exc}"
        tasks = engine.goal_manager.task_history(goal.id)
        task = tasks[-1] if tasks else None
        task_error = task.error if task is not None else None
        step = task.steps[0] if task is not None and task.steps else None
        step_error = step.error if step is not None else None
        observation = step.result if step is not None else None
        goal_status = engine.goal_manager.get_goal(goal.id).status.value
        task_status = task.status.value if task is not None else None
        task_count = len(tasks)
    finally:
        engine.close()
    hits, samples = _scan(db, markers)
    presentation_sinks = [
        site for marker, sites in hits.items() for site in sites
        if not site.split(".")[0] in {"tasks", "checkpoints", "goal_plans"}
    ]
    return {
        "case": label,
        "run_goal_raised": raised,
        "goal_status": goal_status,
        "task_count": task_count,
        "task_status": task_status,
        "task_error": task_error,
        "step_error": step_error,
        "observation_url_fields": (
            {k: observation.get(k) for k in ("url", "url_redacted")}
            if isinstance(observation, dict) else None
        ),
        "transport_calls": list(getattr(transport, "calls", [])),
        "marker_sink_hits": {m: sorted(set(s)) for m, s in hits.items()},
        "marker_persisted": sorted(m for m, s in hits.items() if s),
        "presentation_sink_hits": sorted(set(presentation_sinks)),
        "hit_samples": samples,
    }


def main() -> int:
    q1, f1 = "RTQUERY1", "RTFRAG1"
    urls_1 = f"{ORIGIN}/data?receipt={q1}&page=2#{f1}"
    print(json.dumps(_run(
        "L1-transport-oserror", urls_1,
        RaisingTransport(OSError(f"Connection reset by peer while requesting {urls_1}")),
        [q1, f1]), sort_keys=True))

    q2, f2 = "RTQUERY2", "RTFRAG2"
    target = f"{OFF_ORIGIN}/steal?receipt={q2}#{f2}"
    print(json.dumps(_run(
        "L2-redirect-refusal", f"{ORIGIN}/start",
        RedirectEscapeTransport(target), [q2, f2]), sort_keys=True))

    q3, f3 = "RTQUERY3", "RTFRAG3"
    ok_url = f"{ORIGIN}/data?receipt={q3}#{f3}"
    print(json.dumps(_run("L3-control-200", ok_url, OkTransport(), [q3, f3]), sort_keys=True))

    user, password = "RTUSER4", "RTPASSWORD4"
    cred_url = f"https://{user}:{password}@{ORIGIN.split('://')[1]}/data?receipt=RTQUERY4"
    print(json.dumps(_run(
        "L4-userinfo", cred_url,
        RaisingTransport(AssertionError("transport must never be reached for a credential URL")),
        [user, password, "RTQUERY4"]), sort_keys=True))

    q5, f5 = "RTQUERY5", "RTFRAG5"
    malformed = f"{ORIGIN}:99999/data?receipt={q5}#{f5}"
    print(json.dumps(_run(
        "L5-malformed-port", malformed,
        RaisingTransport(AssertionError("transport must never be reached for a malformed URL")),
        [q5, f5]), sort_keys=True))

    q6, f6 = "RTQUERY6", "RTFRAG6"
    inner = OSError(f"connect: network unreachable for {ORIGIN}/x?receipt={q6}#{f6}")
    wrapped = CapabilityError(f"transport wrapper refused {ORIGIN}/x?receipt={q6}#{f6}")
    wrapped.__cause__ = inner
    print(json.dumps(_run(
        "L6-wrapped-capability-error", f"{ORIGIN}/x?receipt={q6}#{f6}",
        RaisingTransport(wrapped), [q6, f6]), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
