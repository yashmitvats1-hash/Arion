"""Agent 6 — Issue #92 Task 2: URL secret-carrier sink scanner.

Read-only probe. Builds a disposable engine, drives a real HTTP step whose
transport fails (or returns 200 for the positive control), then scans every
durable, non-execution sink for the synthetic carriers below.

Carriers are high-entropy and deliberately NOT keyword-shaped (no "token",
"secret", "key", "password"), to prove that keyword-based redaction is
insufficient.

Usage:  run_sink_scan.py [--main | --candidate] [--case CASE]
Output: one JSON object per line (JSONL) on stdout.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

# ---------------------------------------------------------------- constants

#: Printed as ``?<name>=<value>`` in the request URL.
QUERY_NAME = "receiptpb02"
QUERY_VALUE = "Vq7Zr4Lm9Xw2Nt6Bk1Hs5Cy8Jd3Gf0Pa"
USERINFO_USER = "svcacctpb02"
USERINFO_PASS = "Up3Kd8Wq1Nz5Rt9Ym2Lb6Xv4Hc7Jg0Fs"
FRAGMENT = "fragpb02Qw8Er5Ty1Ui4Op7As3Df6Gh2Jk9Lz"
PATH_MARKER = "allowed.example.invalid"

CARRIERS = {
    "query_value": QUERY_VALUE,
    "query_name": QUERY_NAME,
    "userinfo_user": USERINFO_USER,
    "userinfo_pass": USERINFO_PASS,
    "fragment": FRAGMENT,
}

# ---------------------------------------------------------------- fixtures

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)


def _build_cases():
    """Return {case_name: url_builder}."""
    q = f"?{QUERY_NAME}={QUERY_VALUE}"
    return {
        # static host/path + arbitrary query name + fragment
        "query_and_fragment": f"https://{PATH_MARKER}/item{q}#{FRAGMENT}",
        # userinfo (user:pass@host) + query
        "userinfo": f"https://{USERINFO_USER}:{USERINFO_PASS}@{PATH_MARKER}/item{q}",
        # malformed: unparseable netloc (space) + query + fragment. Uses raw
        # string; urllib.parse raises at request time, not at construction.
        "malformed_url": f"https://exa mple.invalid/item{q}#{FRAGMENT}",
        # fragment only (no query)
        "fragment_only": f"https://{PATH_MARKER}/item#{FRAGMENT}",
        # query with the secret in the NAME position (value benign)
        "secret_in_query_name": f"https://{PATH_MARKER}/item?{QUERY_NAME}=1{q}",
        # control: clean URL, no carriers at all
        "clean_control": f"https://{PATH_MARKER}/item",
    }


class RaisingTransport:
    """Transport that raises OSError echoing the full URL (wrapped-exception case)."""

    def __init__(self, wrap: str = "plain"):
        self.calls: list[str] = []
        self.wrap = wrap

    def get(self, url, timeout, max_bytes):
        self.calls.append(url)
        if self.wrap == "chained":
            try:
                raise ValueError(f"inner failure for {url}")
            except ValueError as inner:
                raise OSError(f"outer transport failure for {url}") from inner
        raise OSError(f"connection reset while fetching {url}")


class OKTransport:
    """Transport returning 200 with a marker body (positive control)."""

    def __init__(self):
        self.calls: list[str] = []

    def get(self, url, timeout, max_bytes):
        self.calls.append(url)
        from arion.capabilities.http import HttpResponse
        return HttpResponse(status=200, body="pb02-control-body")


# ---------------------------------------------------------------- scanning

def _all_text_from_sqlite(db_path: Path) -> dict[str, str]:
    """Read every TEXT/blob cell from every table, raw — no schema knowledge."""
    out: dict[str, str] = {}
    con = sqlite3.connect(str(db_path))
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for table in tables:
            try:
                rows = con.execute(f'SELECT * FROM "{table}"').fetchall()
            except sqlite3.Error:
                continue
            cur = con.execute(f'SELECT * FROM "{table}"')
            cols = [d[0] for d in cur.description]
            for i, row in enumerate(rows):
                for col, val in zip(cols, row):
                    if isinstance(val, (str, bytes)):
                        try:
                            s = val.decode("utf-8", "replace") if isinstance(val, bytes) else val
                        except Exception:
                            continue
                        out[f"sqlite:{table}.{col}[row{i}]"] = s
    finally:
        con.close()
    return out


def collect_sinks(root: Path, engine, task) -> dict[str, str]:
    """Collect the eight #79 non-execution sinks, plus extras, as raw text."""
    from arion.state.models import Task  # noqa: F401  (typing only)

    sinks: dict[str, str] = {}

    # 1. step error
    try:
        sinks["1_step_error"] = "\n".join(
            str(getattr(s, "error", "") or "") for s in (task.steps or []))
    except Exception as e:  # pragma: no cover
        sinks["1_step_error"] = f"<unavailable: {e}>"

    # 2. task error
    sinks["2_task_error"] = str(getattr(task, "error", "") or "")

    # 3. audit events (SQLite, incl. detail JSON)
    try:
        events = engine.storage.list_events(task.id)
        sinks["3_audit_events"] = json.dumps(
            [e.to_dict() for e in events], default=str, sort_keys=True)
    except Exception as e:
        sinks["3_audit_events"] = f"<unavailable: {e}>"

    # 4. JSONL event log
    jsonl = root / "events.jsonl"
    sinks["4_jsonl"] = jsonl.read_text(errors="replace") if jsonl.exists() else ""

    # 5. scheduler record (durable scheduler_work rows -> .error/.to_dict())
    try:
        rows = engine.storage.list_work() if hasattr(engine.storage, "list_work") else []
        sinks["5_scheduler_record"] = json.dumps(
            [r.to_dict() for r in rows], default=str, sort_keys=True)
    except Exception as e:
        sinks["5_scheduler_record"] = f"<unavailable: {e}>"

    # 6. episode
    try:
        ep = engine.memory.get_episode_by_task(task.id) if engine.memory else None
        sinks["6_episode"] = json.dumps(ep.to_dict(), default=str, sort_keys=True) if ep else ""
    except Exception as e:
        sinks["6_episode"] = f"<unavailable: {e}>"

    # 7. reflection
    try:
        ep = engine.memory.get_episode_by_task(task.id) if engine.memory else None
        ref = engine.memory.get_reflection(ep.reflection_id) if (
            ep and getattr(ep, "reflection_id", None)) else None
        sinks["7_reflection"] = json.dumps(ref.to_dict(), default=str, sort_keys=True) if ref else ""
    except Exception as e:
        sinks["7_reflection"] = f"<unavailable: {e}>"

    # 8. persisted task/plan rows (the durable non-event record of the step).
    #    Distinct from sink 1/2: those read the in-memory Task object; this
    #    reads what survives a restart.
    try:
        raw = _all_text_from_sqlite(root / "arion.db")
        sinks["8_task_row_persisted"] = "\n".join(
            v for k, v in raw.items()
            if k.startswith(("sqlite:tasks.", "sqlite:checkpoints.", "sqlite:goal_plans.")))
    except Exception as e:
        sinks["8_task_row_persisted"] = f"<unavailable: {e}>"

    # ---- extras (reported separately, not counted in the 8)
    try:
        raw = _all_text_from_sqlite(root / "arion.db")
        sinks["x_all_sqlite_raw"] = "\n".join(raw.values())
    except Exception as e:
        sinks["x_all_sqlite_raw"] = f"<unavailable: {e}>"
    try:
        sinks["x_goal_row"] = json.dumps(
            engine.storage.get_goal(task.goal_id).to_dict(), default=str) if task.goal_id else ""
    except Exception as e:
        sinks["x_goal_row"] = f"<unavailable: {e}>"
    try:
        sinks["x_cli_rendered"] = engine.describe_task(task.id) if hasattr(
            engine, "describe_task") else ""
    except Exception as e:
        sinks["x_cli_rendered"] = f"<unavailable: {e}>"

    return sinks


def scan(sinks: dict[str, str]) -> dict[str, dict[str, bool]]:
    return {
        name: {carrier: (val in text) for carrier, val in CARRIERS.items()}
        for name, text in sinks.items()
    }


# ---------------------------------------------------------------- driver

def _source_attestation() -> dict[str, str]:
    """Prove which tree is being imported and which tree is on disk."""
    import subprocess
    import arion
    root = Path(arion.__file__).resolve().parent.parent
    info = {"arion_file": str(arion.__file__), "tree_root": str(root)}
    for key, args in (
        ("git_head", ["git", "-C", str(root), "rev-parse", "HEAD"]),
        ("git_describe", ["git", "-C", str(root), "log", "-1", "--format=%H %s"]),
        ("arion_tree", ["git", "-C", str(root), "rev-parse", "HEAD:arion"]),
        ("tests_tree", ["git", "-C", str(root), "rev-parse", "HEAD:tests"]),
        ("git_status", ["git", "-C", str(root), "status", "--porcelain"]),
    ):
        try:
            info[key] = subprocess.check_output(
                args, text=True, stderr=subprocess.DEVNULL).strip() or "<empty>"
        except Exception as e:
            info[key] = f"<unavailable: {e}>"
    return info


def run_case(case: str, *, transport_kind: str = "raising", wrap: str = "plain"):
    from arion.bootstrap import build_engine
    from arion.capabilities.http import FakeTransport, HttpGetCapability, UrlBoundary
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy
    from arion.state.models import PlanStep, VerificationPolicy
    from scripts.audit_issue18_repro import FixedPlanner

    url = _build_cases()[case]

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        sandbox = root / "sandbox"
        sandbox.mkdir()
        policy = ResourcePolicy(
            allowed_scopes={"http:get", "filesystem:read"},
            boundaries={
                "url": UrlBoundary({f"https://{PATH_MARKER}"}),
                "filesystem:path": RelativePathBoundary(),
            },
        )
        if transport_kind == "raising":
            transport = RaisingTransport(wrap=wrap)
        elif transport_kind == "ok":
            transport = OKTransport()
        else:
            transport = FakeTransport({})

        with closing(build_engine(
                root / "arion.db", sandbox,
                jsonl_log=root / "events.jsonl",
                policy=policy, model_config=OFFLINE)) as engine:
            engine.registry.register(HttpGetCapability(transport=transport))
            step = PlanStep(
                index=0, intent="fetch item", capability="http.get", action="get",
                scope="http:get", params={"url": url},
                verification=VerificationPolicy(
                    "schema_keys", {"keys": ["status", "body"]}),
            )
            # Neutral goal text: the URL must never enter via the description.
            engine.planner = FixedPlanner([step], {"http.get"})
            goal = engine.submit_goal("fetch the allowed item")
            final = engine.run_goal(goal.id)
            history = engine.goal_manager.task_history(goal.id)
            task = history[-1]
            try:
                engine.run_goal(goal.id)  # settle reflection / recovery
            except Exception:
                pass
            history = engine.goal_manager.task_history(goal.id)
            task = history[-1]

            sinks = collect_sinks(root, engine, task)
            verdict = scan(sinks)
            return {
                "source": _source_attestation(),
                "case": case,
                "transport": transport_kind if transport_kind != "raising" else f"raising/{wrap}",
                "url_template": url.replace(QUERY_VALUE, "<QV>").replace(
                    USERINFO_PASS, "<UP>").replace(FRAGMENT, "<FRAG>"),
                "goal_status": getattr(final, "status", None).value if hasattr(
                    getattr(final, "status", None), "value") else str(getattr(final, "status", None)),
                "task_status": getattr(task.status, "value", str(task.status)),
                "task_error_present": bool(getattr(task, "error", None)),
                "transport_calls": len(getattr(transport, "calls", [])),
                "verdict": verdict,
                "leaking_sinks": sorted(
                    s for s, carriers in verdict.items()
                    if any(carriers.values()) and not s.startswith("x_")),
                "extra_leaking_sinks": sorted(
                    s for s, carriers in verdict.items()
                    if any(carriers.values()) and s.startswith("x_")),
            }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default=None)
    ap.add_argument("--transport", default="raising", choices=["raising", "ok", "empty"])
    ap.add_argument("--wrap", default="plain", choices=["plain", "chained"])
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()

    cases = list(_build_cases().keys()) if (args.all or not args.case) else [args.case]
    for c in cases:
        try:
            print(json.dumps(run_case(c, transport_kind=args.transport, wrap=args.wrap),
                             sort_keys=True))
        except Exception as e:
            print(json.dumps({
                "case": c, "harness_error": f"{type(e).__name__}: {e}"}, sort_keys=True))


if __name__ == "__main__":
    main()
