"""Round 5 / Agent 6 probe: does a redirect REFUSAL persist the URL's query or
fragment (Fresh-03 HIGH finding; Agent 18/22 to reproduce independently)?

The capability redacts the successful-fetch URL through `present_resource`,
but the refusal messages interpolate the raw target/initial URL, and those
messages land in step.error / task.error / durable events.

    PYTHONPATH=. python3 scripts/probe_round5_redirect_redaction.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from arion.bootstrap import build_engine
from arion.capabilities.http import FakeTransport, HttpGetCapability, HttpResponse, UrlBoundary
from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)
SECRET = "SUPERSECRETTOKEN"
INITIAL = f"https://allowed.example.invalid/start?token={SECRET}#frag"
ESCAPE = f"https://evil.example.invalid/landing?token={SECRET}#frag"


def _policy() -> ResourcePolicy:
    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "git:read", "http:get"},
        boundaries={
            "filesystem:path": RelativePathBoundary(),
            "url": UrlBoundary({"https://allowed.example.invalid"}),
        },
    )


def _transport() -> FakeTransport:
    # the allowlisted origin redirects straight out of its own origin
    return FakeTransport(routes={
        INITIAL: HttpResponse(status=302, headers={"location": ESCAPE}, body=""),
    })


def _engine(tmp_path: Path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    engine = build_engine(
        tmp_path / "r5.db", sandbox, policy=_policy(), model_config=OFFLINE,
    )
    engine.registry.register(HttpGetCapability(transport=_transport()))
    return engine


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="r5-redact-"))
    engine = _engine(tmp)

    goal = engine.submit_goal(f"fetch {INITIAL}")
    task = engine.create_task(goal)
    from arion.state.models import PlanStep, VerificationPolicy

    task.steps = [PlanStep(
        index=0, intent="fetch", capability="http.get", action="get",
        scope="http:get", params={"url": INITIAL},
        verification=VerificationPolicy("http_status_ok"),
    )]
    engine.storage.save_task(task)
    result = engine.run_task(task.id)

    leaks = {}
    step = result.steps[0]
    leaks["step.error"] = SECRET in (step.error or "")
    leaks["task.error"] = SECRET in (result.error or "")
    rows = [{"kind": e.kind, "detail": e.detail} for e in engine.storage.list_events()]
    # `goal.created` / `goal.submitted` record the operator's own words
    # verbatim (the description above literally contains the URL); that is
    # input, not a redirect-derived value, so it is reported separately.
    operator_input_kinds = {"goal.created", "goal.submitted"}
    leaking_kinds = sorted({
        row["kind"] for row in rows
        if SECRET in json.dumps(row, default=str)
        and row["kind"] not in operator_input_kinds
    })
    operator_input_leaks = sorted({
        row["kind"] for row in rows
        if SECRET in json.dumps(row, default=str)
        and row["kind"] in operator_input_kinds
    })
    leaks["durable_events"] = bool(leaking_kinds)
    # the refusal text itself, before any engine redaction pass
    from arion.capabilities.registry import CapabilityError

    try:
        engine.registry.execute_step  # noqa: B018 - presence probe only
    except AttributeError:
        pass
    capability_error = ""
    try:
        engine.registry.get("http.get").execute("get", {"url": INITIAL})
    except CapabilityError as exc:
        capability_error = str(exc)
    except Exception as exc:  # noqa: BLE001 - probe: any failure is fine
        capability_error = str(exc)
    leaks["capability_error_text"] = SECRET in capability_error
    leaks["observation"] = SECRET in json.dumps(step.result or {}, default=str)

    print(json.dumps({
        "probe": "R5-redirect-redaction",
        "step_status": step.status.value,
        "step_error": step.error,
        "leaks": leaks,
        "leaking_event_kinds": leaking_kinds,
        "operator_input_event_kinds": operator_input_leaks,
        "capability_error_text_sample": capability_error,
    }, indent=2, default=str))

    defect = any(leaks.values())
    print(f"\nRESULT: secret_persisted={defect} leaks={[k for k, v in leaks.items() if v]}",
          file=sys.stderr)
    engine.shutdown()
    return 1 if defect else 0


if __name__ == "__main__":
    raise SystemExit(main())
