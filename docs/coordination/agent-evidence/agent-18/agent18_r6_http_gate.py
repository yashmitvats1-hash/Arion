"""Agent 18 — Round 6 (Issue #79) HTTP secret-persistence gate + sink scanner.

Round-5 module (`agent18_redirect_leak_repro.py`) is kept immutable as history.
This v2 gate adds the Round-6 required coverage:

  arbitrary query key names (incl. `receipt`, never a keyword like token/secret)
  fragments
  userinfo in a redirect target
  malformed redirect target
  redirect boundary (capability containment AND policy boundary)
  transport failure, wrapped OSError, propagated CapabilityError
  a valid HTTP 200 positive control with a redirect

and asserts the **eight non-execution sinks** carry zero query-name / query-value
/ fragment / userinfo material:

  1 tasks.snapshot     2 checkpoints.error      3 audit_events.detail
  4 scheduler_work     5 scheduler_events       6 episodic_memories
  7 reflections        8 JSONL audit mirror

Comparison rules that make the result honest:
  * the operator's own goal string is removed from every cell before matching
    (`fetch <url>` echoed into goals/tasks/reflections is input, not leakage);
  * execution-only columns are never scanned for URLs (step.params keeps the
    exact identifier by ADR-037 contract);
  * counts are never pooled across source SHAs.

Run only against a disposable, attested source tree:

    PYTHONPATH=<tree> python agent18_r6_http_gate.py --expect-source <tree> [--out FILE]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

A = "https://a18r6.example.invalid"
B = "https://a18r6b.example.invalid"
OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)

# case -> (query key, query value, fragment [, userinfo])
CASES = {
    "s07a": ("a18s07akey", "A18_S07A_QSECRET", "A18_S07A_FRAGMENT"),
    "s07b": ("a18s07bkey", "A18_S07B_QSECRET", "A18_S07B_FRAGMENT"),
    "s08": ("a18s08key", "A18_S08_QSECRET", "A18_S08_FRAGMENT"),
    "s12": ("a18s12key", "A18_S12_QSECRET", "A18_S12_FRAGMENT"),
    "s13": ("receipt", "A18_S13_RECEIPT_SECRET", "A18_S13_FRAGMENT"),
    "s14": ("a18s14key", "A18_S14_QSECRET", "A18_S14_FRAGMENT"),
    "s15": ("receipt", "A18_S15_RECEIPT_SECRET", "A18_S15_FRAGMENT"),
    "s10": ("receipt", "A18_S10_RECEIPT_SECRET", "A18_S10_FRAGMENT"),
    "s11": ("a18s11key", "A18_S11_QSECRET", "A18_S11_FRAGMENT"),
    "s16": ("receipt", "A18_S16_RECEIPT_SECRET", "A18_S16_FRAGMENT"),
    "s09": ("receipt", "A18_S09_RECEIPT_SECRET", "A18_S09_FRAGMENT"),
}
USERINFO = "a18user:A18_USERINFO_SECRET@"

DIAGNOSTIC_COLUMNS = {
    "error", "reason", "detail", "failures", "what_failed", "last_error",
    "exception", "message", "notes", "authorization",
}

# the eight non-execution sinks required by Issue #79 §2 (P0 HTTP)
SINK_GROUPS = (
    "tasks", "checkpoints", "audit_events", "scheduler_work",
    "scheduler_events", "episodic_memories", "reflections", "jsonl",
)


def _policy(origins):
    from arion.capabilities.http import UrlBoundary
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "http:get"},
        boundaries={"filesystem:path": RelativePathBoundary(),
                    "url": UrlBoundary(set(origins))},
        risk_deny={"high"},
        risk_approve={"medium"},
    )


def _markers(case):
    name, value, frag = CASES[case]
    return {"query_name": name, "query_value": value, "fragment": frag}


def _goal_url(case, base=f"{B}/data"):
    return f"{base}?{CASES[case][0]}={CASES[case][1]}#{CASES[case][2]}"


def _diagnostic_text(value) -> str:
    """Collect only diagnostic-keyed strings from a persisted JSON snapshot.

    `tasks.snapshot` / `checkpoints.snapshot` embed both execution parameters
    (which keep the exact URL by ADR-037 contract) and error text (which must be
    presented). Scanning the whole blob would conflate the two.
    """
    found: list[str] = []

    def walk(node):
        if isinstance(node, dict):
            for key, item in node.items():
                if key in DIAGNOSTIC_COLUMNS and isinstance(item, str):
                    found.append(item)
                else:
                    walk(item)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    if isinstance(value, str):
        try:
            walk(json.loads(value))
        except (ValueError, TypeError):
            return ""
    else:
        walk(value)
    return "\n".join(found)


def _scan(root: Path, db: Path, jsonl: Path, tokens: dict[str, str], goal_text: str):
    """Cells that still carry a marker once the operator's goal text is removed."""
    hits: dict[str, list[str]] = {}
    con = sqlite3.connect(db)
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for table in tables:
            cols = [r[1] for r in con.execute(f'PRAGMA table_info("{table}")').fetchall()]
            for row in con.execute(f'SELECT * FROM "{table}"').fetchall():
                for col, value in zip(cols, row):
                    if col in ("snapshot",) and table in ("tasks", "checkpoints"):
                        text = _diagnostic_text(value)
                    elif col in DIAGNOSTIC_COLUMNS:
                        text = str(value)
                    else:
                        continue  # execution-only columns are contractual
                    if not text:
                        continue
                    if goal_text:
                        text = text.replace(goal_text, "<goal>")
                        text = text.replace(json.dumps(goal_text)[1:-1], "<goal>")
                    kinds = sorted({k for k, t in tokens.items() if t in text})
                    if kinds:
                        hits[f"sqlite:{table}.{col}"] = kinds
    finally:
        con.close()
    if jsonl.exists():
        found: set[str] = set()
        for line in jsonl.read_text(errors="replace").splitlines():
            residual = line.replace(goal_text, "<goal>") if goal_text else line
            found |= {k for k, t in tokens.items() if t in residual}
        if found:
            hits[f"file:{jsonl.name}"] = sorted(found)
    return hits


def _sink_state(hits: dict[str, list[str]]) -> dict[str, str]:
    """Map persisting cells onto the eight required sinks."""
    state = {name: "CLEAN" for name in SINK_GROUPS}
    for cell in hits:
        if cell.startswith("file:"):
            state["jsonl"] = "DIRTY"
            continue
        table = cell.split(":", 1)[1].split(".", 1)[0]
        if table in state:
            state[table] = "DIRTY"
    return state


def _run_case(tmp, case, *, routes, policy_origins, cap_origins, target,
              expect_leak, transport=None):
    from arion.bootstrap import build_engine
    from arion.capabilities.http import FakeTransport, HttpGetCapability

    root = Path(tmp)
    tag = case
    sandbox = root / "sandbox" / tag
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = root / f"{tag}.jsonl"
    db = root / f"{tag}.db"
    engine = build_engine(db, sandbox, jsonl_log=jsonl,
                          policy=_policy(policy_origins), model_config=OFFLINE)
    transport = transport or FakeTransport(routes)
    engine.registry.register(HttpGetCapability(
        transport=transport, allowed_origins=set(cap_origins)))
    try:
        goal = engine.submit_goal(f"fetch {target}")
        final = engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
    finally:
        engine.close()

    tokens = dict(_markers(case))
    if case == "s14":
        tokens["userinfo"] = "A18_USERINFO_SECRET"
    hits = _scan(root, db, jsonl, tokens, goal_text=f"fetch {target}")
    sinks = _sink_state(hits)
    dirty = sorted(k for k, v in sinks.items() if v == "DIRTY")
    verdict = "FAIL" if dirty else "PASS"
    if not expect_leak:
        verdict = "PASS" if not dirty else "FAIL"
    err = task.error or ""
    return {
        "case": case,
        "goal_status": final.status.value,
        "task_status": task.status.value,
        "error_text_has_raw_markers": any(t in err for t in tokens.values()),
        "offpolicy_fetched": any(B in c for c in getattr(transport, "calls", [])),
        "transport_calls": len(getattr(transport, "calls", [])),
        "dirty_sinks": dirty,
        "sink_matrix": sinks,
        "dirty_cell_count": len(hits),
        "verdict": verdict,
    }


def run_all(tmp) -> list[dict]:
    from arion.capabilities.http import HttpResponse

    out = []

    # s07a — capability containment escape, arbitrary key
    out.append(_run_case(
        tmp, "s07a", routes={f"{A}/r": HttpResponse(302, {"location": _goal_url("s07a")}, "")},
        policy_origins={A}, cap_origins={A}, target=f"{A}/r", expect_leak=True))

    # s07b — policy UrlBoundary rejection
    out.append(_run_case(
        tmp, "s07b", routes={f"{A}/r": HttpResponse(302, {"location": _goal_url("s07b")}, "")},
        policy_origins={A}, cap_origins={A, B}, target=f"{A}/r", expect_leak=True))

    # s08 — redirect limit; the echoed URL is the initial one
    loop = _goal_url("s08", base=f"{A}/loop")
    out.append(_run_case(
        tmp, "s08", routes={loop: HttpResponse(302, {"location": loop}, "")},
        policy_origins={A}, cap_origins={A}, target=loop, expect_leak=True))

    # s12 — malformed redirect target (raise site: _validate_url)
    out.append(_run_case(
        tmp, "s12", routes={f"{A}/r": HttpResponse(
            302, {"location": _goal_url("s12", base="http://")}, "")},
        policy_origins={A}, cap_origins={A, B}, target=f"{A}/r", expect_leak=True))

    # s13 — arbitrary query key `receipt` at the policy boundary (keyword regexes fail here)
    out.append(_run_case(
        tmp, "s13", routes={f"{A}/r": HttpResponse(302, {"location": _goal_url("s13")}, "")},
        policy_origins={A}, cap_origins={A, B}, target=f"{A}/r", expect_leak=True))

    # s14 — userinfo + query + fragment in a redirect target (expect a clean refusal)
    ui_target = (f"https://{USERINFO}b.example.invalid/data"
                 f"?{CASES['s14'][0]}={CASES['s14'][1]}#{CASES['s14'][2]}")
    out.append(_run_case(
        tmp, "s14", routes={f"{A}/r": HttpResponse(302, {"location": ui_target}, "")},
        policy_origins={A}, cap_origins={A, B}, target=f"{A}/r", expect_leak=False))

    # s15 — nested/wrapped OSError whose filename IS the URL
    class WrappedOSError:
        def __init__(self):
            self.calls = []

        def get(self, url, timeout, max_bytes):
            self.calls.append(url)
            raise OSError(2, "No such file or directory", url)

    tgt15 = _goal_url("s15", base=f"{A}/w")
    out.append(_run_case(
        tmp, "s15", routes={}, policy_origins={A}, cap_origins={A},
        target=tgt15, expect_leak=True, transport=WrappedOSError()))

    # s10 — a CapabilityError raised by the transport is re-raised verbatim
    out.append(_run_case(
        tmp, "s10", routes={}, policy_origins={A}, cap_origins={A},
        target=_goal_url("s10", base=f"{A}/nope"), expect_leak=True))

    # s11 — transport exception wrapped by the capability
    class Boom:
        def __init__(self):
            self.calls = []

        def get(self, url, timeout, max_bytes):
            self.calls.append(url)
            raise RuntimeError(f"connection reset while reading {url}")

    out.append(_run_case(
        tmp, "s11", routes={}, policy_origins={A}, cap_origins={A},
        target=_goal_url("s11", base=f"{A}/x"), expect_leak=True, transport=Boom()))

    # s16 — wrapped exception that carries the URL WITHOUT its fragment.
    # Real transports strip the fragment before the request (urllib/http.client),
    # so an exception often embeds `scheme://host/path?query` and never the `#frag`
    # form. Exact-string replacement of `current` (which still has the fragment)
    # misses it and leaves the query behind.
    class WrappedNoFragment:
        def __init__(self):
            self.calls = []

        def get(self, url, timeout, max_bytes):
            self.calls.append(url)
            raise RuntimeError(f"connection reset while reading {url.split('#')[0]}")

    out.append(_run_case(
        tmp, "s16", routes={}, policy_origins={A}, cap_origins={A},
        target=_goal_url("s16", base=f"{A}/y"), expect_leak=True,
        transport=WrappedNoFragment()))

    # s09 — POSITIVE CONTROL: on-policy redirect then 200, query + fragment present
    final = _goal_url("s09", base=f"{A}/final")
    start = _goal_url("s09", base=f"{A}/ok")   # routes are keyed by the EXACT url
    out.append(_run_case(
        tmp, "s09", routes={start: HttpResponse(302, {"location": final}, ""),
                            final: HttpResponse(200, {}, "OK_BODY")},
        policy_origins={A}, cap_origins={A}, target=start, expect_leak=False))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--expect-source", default="")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    import arion
    print(f"import attested: arion.__file__ = {arion.__file__}")
    if args.expect_source and not str(Path(arion.__file__).resolve()).startswith(
            str(Path(args.expect_source).resolve())):
        print("FATAL: imported tree is not the expected source tree")
        return 2
    import arion.capabilities.http as http_mod
    print(f"http.py = {http_mod.__file__}")
    print(f"python  = {sys.version.split()[0]}")
    print("markers are synthetic; only key NAMES are ever printed\n")

    with tempfile.TemporaryDirectory() as tmp:
        results = run_all(tmp)

    payload = {"arion_file": arion.__file__, "python": sys.version.split()[0],
               "cases": results}
    text = json.dumps(payload, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n")
    for r in results:
        print(f"{r['case']:5s} {r['verdict']:4s} goal={r['goal_status']:9s} "
              f"task={r['task_status']:9s} dirty_sinks={r['dirty_sinks']}")
    fails = [r["case"] for r in results if r["verdict"] == "FAIL"]
    print(f"\nSUMMARY: {len(results) - len(fails)} PASS / {len(fails)} FAIL {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
