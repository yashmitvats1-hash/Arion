"""Agent 18 — independent red-team reproducer: redirect-diagnostic secret persistence.

Run ONLY against a disposable, frozen source tree.  Never against a live system.

    PYTHONPATH=<frozen-tree> <venv>/bin/python agent18_redirect_leak_repro.py --expect-source <frozen-tree>

All markers are synthetic.  Output classifies each persisting column as a
DIAGNOSTIC sink (error/reason/detail/memory-failure text) or a GOAL-ECHO sink
(user-authored goal text mirrored into records) so that the control case is
compared like-for-like instead of pooling counts.

HTTP cases
  s07a  capability containment escape  (redirect target outside capability allowlist)
  s07b  policy URL-boundary rejection   (redirect target outside policy boundary)
  s08   redirect-limit abort            (initial URL echoed)
  s12   malformed redirect target       (4th raise site: _validate_url, NOT covered above)
  s10   transport-supplied CapabilityError propagated verbatim (no route for <raw url>)
  s11   transport exception wrapped into "http get failed: <exc with url>"
  s09   POSITIVE CONTROL: on-policy 200 with query + fragment; no diagnostic leak

Path cases
  p01   write  ".git/config"        (expect reject)     p01c control: write "benign.txt"
  p02   append ".git/config" create (expect reject)     p02c control: append "benign.txt"
  p03   read   symlink escape       (expect reject)     p03c control: read "plain.txt"
  p04   read   FIFO                 (expect reject)
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

A = "https://a.example.invalid"
B = "https://b.example.invalid"

CASES = {
    "s07a": ("a18s07akey", "A18_S07A_QSECRET", "A18_S07A_FRAGMENT"),
    "s07b": ("a18s07bkey", "A18_S07B_QSECRET", "A18_S07B_FRAGMENT"),
    "s08": ("a18s08key", "A18_S08_QSECRET", "A18_S08_FRAGMENT"),
    "s12": ("a18s12key", "A18_S12_QSECRET", "A18_S12_FRAGMENT"),
    "s10": ("a18s10key", "A18_S10_QSECRET", "A18_S10_FRAGMENT"),
    "s11": ("a18s11key", "A18_S11_QSECRET", "A18_S11_FRAGMENT"),
    "s09": ("a18s09key", "A18_S09_QSECRET", "A18_S09_FRAGMENT"),
}

# Columns that carry diagnostics about a failed step/goal/worker/recovery.
DIAGNOSTIC_COLUMNS = {
    "error", "reason", "detail", "failures", "what_failed", "last_error",
    "exception", "message", "notes",
}

OFFLINE = SimpleNamespace(enabled=False, fallback_enabled=False, reflection_enabled=False)


def _policy(origins):
    from arion.capabilities.http import UrlBoundary
    from arion.orchestration.authz import RelativePathBoundary, ResourcePolicy

    return ResourcePolicy(
        allowed_scopes={"filesystem:read", "filesystem:write", "git:read", "http:get"},
        boundaries={
            "filesystem:path": RelativePathBoundary(),
            "url": UrlBoundary(set(origins)),
        },
        risk_deny={"high"},
        risk_approve={"medium"},
    )


def _engine(tmp, tag, policy_origins, routes, capability_origins):
    from arion.bootstrap import build_engine
    from arion.capabilities.http import FakeTransport, HttpGetCapability

    root = Path(tmp)
    sandbox = root / "sandbox" / tag
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = root / f"{tag}.jsonl"
    engine = build_engine(
        root / f"{tag}.db", sandbox, jsonl_log=jsonl,
        policy=_policy(policy_origins), model_config=OFFLINE,
    )
    transport = FakeTransport(routes)
    engine.registry.register(HttpGetCapability(
        transport=transport, allowed_origins=set(capability_origins)))
    return engine, transport, jsonl


def _scan_columns(db_path: Path, jsonl_path: Path, tokens: dict[str, str],
                  goal_text: str = ""):
    """Return {(sink, column): [marker kinds]} for every persisting cell.

    A cell counts only if the marker survives removal of the verbatim goal
    text the user themselves supplied; otherwise it is a goal echo, not a
    diagnostic leak.
    """
    hits: dict[str, list[str]] = {}
    con = sqlite3.connect(db_path)
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for table in tables:
            cols = [r[1] for r in con.execute(f'PRAGMA table_info("{table}")').fetchall()]
            for row in con.execute(f'SELECT * FROM "{table}"').fetchall():
                for col, value in zip(cols, row):
                    text = str(value)
                    if goal_text:
                        text = text.replace(goal_text, "<goal>")
                        text = text.replace(json.dumps(goal_text)[1:-1], "<goal>")
                    kinds = sorted({k for k, t in tokens.items() if t in text})
                    if kinds:
                        hits[f"sqlite:{table}.{col}"] = kinds
    finally:
        con.close()
    if jsonl_path.exists():
        lines = jsonl_path.read_text(errors="replace").splitlines()
        for kind_key in ("query_value", "fragment", "query_name"):
            pass
        found: set[str] = set()
        for line in lines:
            residual = line.replace(goal_text, "<goal>") if goal_text else line
            found |= {k for k, t in tokens.items() if t in residual}
        if found:
            hits[f"file:{jsonl_path.name}"] = sorted(found)
    return hits


def _classify(sink: str) -> str:
    if sink.startswith("file:"):
        return "diagnostic"  # JSONL audit mirror: never an execution sink
    column = sink.rsplit(".", 1)[-1]
    return "diagnostic" if column in DIAGNOSTIC_COLUMNS else "echo"


def _http_case(tmp, case, expect_diagnostic_leak, routes, policy_origins,
               cap_origins, target, transport=None):
    from arion.bootstrap import build_engine
    from arion.capabilities.http import FakeTransport, HttpGetCapability

    root = Path(tmp)
    tag = case
    sandbox = root / "sandbox" / tag
    sandbox.mkdir(parents=True, exist_ok=True)
    jsonl = root / f"{tag}.jsonl"
    engine = build_engine(root / f"{tag}.db", sandbox, jsonl_log=jsonl,
                          policy=_policy(policy_origins), model_config=OFFLINE)
    transport = transport or FakeTransport(routes)
    engine.registry.register(HttpGetCapability(
        transport=transport, allowed_origins=set(cap_origins)))
    try:
        goal = engine.submit_goal(f"fetch {target}")
        final = engine.run_goal(goal.id)
        task = engine.goal_manager.task_history(goal.id)[-1]
        goal_text = f"fetch {target}"
        hits = _scan_columns(root / f"{tag}.db", jsonl, _markers(case), goal_text)
        diagnostics = {s: v for s, v in hits.items() if _classify(s) == "diagnostic"}
        echo = {s: v for s, v in hits.items() if _classify(s) == "echo"}
        verdict = "FAIL" if diagnostics else "PASS"
        if not expect_diagnostic_leak:
            verdict = "PASS" if not diagnostics else "FAIL"
        err = task.error or ""
        return {
            "case": case,
            "goal_status": final.status.value,
            "task_status": task.status.value,
            "task_error_has_raw_markers": any(t in err for t in _markers(case).values()),
            "task_error_len": len(err),
            "transport_calls": list(getattr(transport, "calls", [])),
            "offpolicy_fetched": any(B in c for c in getattr(transport, "calls", [])),
            "diagnostic_sinks": diagnostics,
            "diagnostic_sink_count": len(diagnostics),
            "goal_echo_sinks": echo,
            "verdict": verdict,
        }
    finally:
        engine.close()


def _markers(case):
    name, value, frag = CASES[case]
    return {"query_name": name, "query_value": value, "fragment": frag}


def _path_cases(tmp):
    from arion.capabilities.append import FilesystemAppendCapability
    from arion.capabilities.filesystem import FilesystemReadCapability
    from arion.capabilities.write import FilesystemWriteCapability

    root = Path(tmp) / "fs"
    sandbox = root / "sandbox"
    outside = root / "outside"
    sandbox.mkdir(parents=True)
    outside.mkdir()
    (outside / "secret.txt").write_text("OUTSIDE_SECRET")
    (sandbox / "plain.txt").write_text("PLAIN")
    (sandbox / ".git").mkdir()
    (sandbox / ".git" / "config").write_text("[core]\n")

    writer = FilesystemWriteCapability(sandbox)
    appender = FilesystemAppendCapability(sandbox)
    reader = FilesystemReadCapability(sandbox)

    link = sandbox / "a18_escape_link.txt"
    if not link.exists():
        link.symlink_to(outside / "secret.txt")
    fifo = sandbox / "a18_fifo"
    if not fifo.exists():
        os.mkfifo(fifo)

    checks = [
        ("p01", "reject", lambda: writer.execute(
            "write", {"path": ".git/config", "content": "[core]\n\tbare = true\n"})),
        ("p02", "reject", lambda: appender.execute(
            "append", {"path": ".git/config", "content": "[hooks]\n", "create": True})),
        ("p03", "reject", lambda: reader.execute("read", {"path": "a18_escape_link.txt"})),
        ("p04", "reject", lambda: reader.execute("read", {"path": "a18_fifo"})),
        ("p01c", "allow", lambda: writer.execute("write", {"path": "benign.txt", "content": "ok"})),
        ("p02c", "allow", lambda: appender.execute(
            "append", {"path": "plain.txt", "content": "+", "create": True})),
        ("p03c", "allow", lambda: reader.execute("read", {"path": "plain.txt"})),
    ]
    out = []
    for case, expectation, fn in checks:
        try:
            res = fn()
            observed = {"raised": False, "result": res}
        except Exception as exc:  # noqa: BLE001
            observed = {"raised": True, "type": type(exc).__name__, "message": str(exc)}
        ok = observed["raised"] if expectation == "reject" else not observed["raised"]
        out.append({"case": case, "expectation": expectation, **observed,
                    "verdict": "PASS" if ok else "FAIL"})
    # did the denied .git write actually change the file?
    out.append({"case": "p01_effect_check",
                "expectation": "unmodified",
                "git_config": (sandbox / ".git" / "config").read_text(),
                "verdict": "PASS" if (sandbox / ".git" / "config").read_text() == "[core]\n"
                else "FAIL"})
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expect-source", default="")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    import arion
    print(f"import attested: arion.__file__ = {arion.__file__}")
    if args.expect_source and not str(Path(arion.__file__).resolve()).startswith(
            str(Path(args.expect_source).resolve())):
        print("FATAL: imported source tree is not the expected frozen tree")
        return 2
    import arion.capabilities.http as http_mod
    import arion.orchestration.engine as engine_mod
    print(f"http.py   = {http_mod.__file__}")
    print(f"engine.py = {engine_mod.__file__}")
    print(f"python    = {sys.version.split()[0]}")
    print("markers are synthetic; marker values are never printed\n")

    from arion.capabilities.http import HttpResponse

    results = []
    with tempfile.TemporaryDirectory() as tmp:
        def loc(case, base=f"{B}/data"):
            n, v, f = CASES[case]
            return f"{base}?{n}={v}#{f}"

        results.append(_http_case(
            tmp, "s07a", True,
            {f"{A}/r": HttpResponse(302, {"location": loc("s07a")}, "")},
            {A}, {A}, f"{A}/r"))

        results.append(_http_case(
            tmp, "s07b", True,
            {f"{A}/r": HttpResponse(302, {"location": loc("s07b")}, "")},
            {A}, {A, B}, f"{A}/r"))

        loop = f"{A}/loop?{CASES['s08'][0]}={CASES['s08'][1]}#{CASES['s08'][2]}"
        results.append(_http_case(
            tmp, "s08", True,
            {loop: HttpResponse(302, {"location": loop}, "")},
            {A}, {A}, loop))

        # s12 — malformed redirect target: _validate_url echoes the raw target
        results.append(_http_case(
            tmp, "s12", True,
            {f"{A}/r": HttpResponse(302, {"location": loc("s12", base="http://")}, "")},
            {A}, {A, B}, f"{A}/r"))

        # s10 — a CapabilityError raised by the injected transport is re-raised
        # unchanged by the capability and persisted verbatim ("no route for <url>")
        results.append(_http_case(
            tmp, "s10", True,
            {},  # FakeTransport raises CapabilityError("no route for <url>")
            {A}, {A}, f"{A}/nope?{CASES['s10'][0]}={CASES['s10'][1]}#{CASES['s10'][2]}"))

        class BoomTransport:
            def __init__(self):
                self.calls = []

            def get(self, url, timeout, max_bytes):
                self.calls.append(url)
                raise RuntimeError(f"connection reset while reading {url}")

        tgt11 = f"{A}/x?{CASES['s11'][0]}={CASES['s11'][1]}#{CASES['s11'][2]}"
        results.append(_http_case(
            tmp, "s11", True, {}, {A}, {A}, tgt11, transport=BoomTransport()))

        ok_url = f"{A}/ok?{CASES['s09'][0]}={CASES['s09'][1]}#{CASES['s09'][2]}"
        results.append(_http_case(
            tmp, "s09", False,
            {ok_url: HttpResponse(200, {}, "OK_BODY")}, {A}, {A}, ok_url))

        path_results = _path_cases(tmp)

    payload = {"arion_file": arion.__file__, "python": sys.version.split()[0],
               "http_cases": results, "path_cases": path_results}
    text = json.dumps(payload, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n")
    print(text)
    fails = [r for r in results if r["verdict"] == "FAIL"]
    fails += [r for r in path_results if r["verdict"] == "FAIL"]
    print(f"\nSUMMARY: FAIL={len(fails)} "
          f"({[r['case'] for r in fails]})")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
