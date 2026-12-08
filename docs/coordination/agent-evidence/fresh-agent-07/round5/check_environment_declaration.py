#!/usr/bin/env python3
"""Check declared pytest run manifests against the runner-environment contract.

Owner: Fresh-07 (Round 5, Issue #78). Test-only tooling; no production code,
no shared fixture or gate is imported or modified.

Contract: docs/coordination/agent-evidence/fresh-agent-07/round5/RUNNER-ENVIRONMENT-CONTRACT.md

    check_environment_declaration.py MANIFEST.json [MANIFEST.json ...]

Checks (each is PASS / FAIL; any FAIL => exit 1):
  D1 declaration-complete   every axis of the environment is stated
  D2 counts-reconcile       collected == passed+failed+skipped+xfailed+xpassed+errors
  D3 single-tree            one SHA only; the imported `arion` is the declared tree
  D4 exit-consistency       exit 0 <=> no failures, no errors, no xpasses
  D5 invocation-hygiene     canonical invocation only (release mode)
  D6 skips-xfails-accounted every skip/xfail has a node ID and is allowlisted
  D7 attestation            parent and child import of `arion` attested
  D8 env-invariance         all manifests agree on the verdict, node for node

The checker never "excuses" a disagreement: environment-dependent verdicts are a
FAIL by contract (RC-4), with the differing node IDs reported for triage.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import shlex
import sys
from pathlib import Path

REQUIRED = (
    "label",
    "evidence_class",
    "mode",
    "source_sha",
    "report_sha",
    "invocation",
    "arion_file",
    "child_attestation",
    "counts",
    "exit_code",
    "failed_nodes",
)
ENV_REQUIRED = ("install", "pythonpath", "cwd", "sys_path0", "python_version", "pytest_version")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
# Flags that change *what is counted* rather than *how it is reported*. Matched
# only among the arguments that follow the `pytest` token: `python -m pytest` is
# itself a module invocation and its own `-m` must not be mistaken for `-m <expr>`.
FORBIDDEN_EXACT = {
    "-qq",
    "--exitfirst",
    "-x",
    "--lf",
    "--last-failed",
    "--collect-only",
    "--co",
    "--stepwise",
    "--sw",
    "-W",
}
FORBIDDEN_WITH_VALUE = {"-k", "-m", "--deselect", "--maxfail", "--ignore", "-p"}
FORBIDDEN_ALLOWED_VALUES = {"-p": {"no:cacheprovider"}}
REQUIRED_FLAG_GROUPS = (
    ("-o", "addopts=", "must neutralise project addopts so the invocation is explicit"),
    ("-p", "no:cacheprovider", "must not depend on .pytest_cache state"),
    ("-rA", None, "must emit the full short summary (counts line included)"),
    ("--junitxml", None, "must emit node-ID-grade skip/xfail identities"),
)


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check_declaration(m: dict) -> list[str]:
    problems = []
    for key in REQUIRED:
        if key not in m:
            problems.append(f"missing key `{key}`")
        elif m[key] in (None, "", {}, []) and key not in ("failed_nodes",):
            problems.append(f"empty value for `{key}`")
    env = m.get("environment") or {}
    for key in ENV_REQUIRED:
        if key not in env:
            problems.append(f"missing environment axis `{key}`")
        elif env[key] in (None, ""):
            problems.append(f"empty environment axis `{key}`")
    for sha_key in ("source_sha", "report_sha"):
        value = m.get(sha_key) or ""
        if not SHA_RE.match(value):
            problems.append(f"`{sha_key}` is not a 40-hex SHA: {value!r}")
    if m.get("evidence_class") not in ("local", "ci"):
        problems.append("`evidence_class` must be `local` or `ci`")
    if m.get("mode") not in ("release", "focused"):
        problems.append("`mode` must be `release` or `focused`")
    if env.get("install") not in ("none", "editable", "wheel"):
        problems.append("`install` must be `none`, `editable` or `wheel`")
    counts = m.get("counts") or {}
    for key in ("collected", "passed", "failed", "skipped", "xfailed", "xpassed", "errors"):
        if key not in counts:
            problems.append(f"counts missing `{key}`")
    if isinstance(m.get("child_attestation"), str):
        problems.append("`child_attestation` must be a boolean, not a string")
    return problems


def check_counts(m: dict) -> list[str]:
    """D2 — the counts line, the JUnit totals and `collected` must agree."""
    c = m.get("counts") or {}
    problems = []
    parts = sum(int(c.get(k, 0)) for k in ("passed", "failed", "skipped", "xfailed", "xpassed", "errors"))
    collected = c.get("collected")
    if collected is None:
        return ["`collected` is unknown (no `collected N items` line and no JUnit totals)"]
    if parts != int(collected):
        problems.append(f"counts do not reconcile: collected={collected} != sum(passed..errors)={parts}")
    for conflict in m.get("counts_conflicts") or []:
        problems.append(f"log summary and JUnit disagree: {conflict}")
    totals = m.get("junit_totals") or {}
    if totals:
        if int(totals.get("tests", -1)) != int(collected):
            problems.append(f"junit tests={totals.get('tests')} != collected={collected}")
        for key, junit_key in (("failed", "failures"), ("errors", "errors"), ("skipped", "skipped")):
            if int(totals.get(junit_key, -1)) != int(c.get(key, 0)):
                problems.append(f"junit {junit_key}={totals.get(junit_key)} != counts {key}={c.get(key)}")
    if m.get("mode") == "release" and m.get("counts_source") != "junit-totals":
        problems.append("release manifest must reconcile against JUnit totals, not the log summary alone")
    return problems


def check_tree(m: dict) -> list[str]:
    problems = []
    env = m.get("environment") or {}
    arion_file = m.get("arion_file") or ""
    cwd = env.get("cwd") or ""
    install = env.get("install")
    in_tree = bool(cwd) and arion_file.startswith(cwd.rstrip("/") + "/")
    if install == "none" and not in_tree:
        problems.append(f"install=none but imported arion is not in the declared tree: {arion_file}")
    if "site-packages" in arion_file and install == "none":
        problems.append(f"install=none but arion resolved from site-packages: {arion_file}")
    if install == "editable" and not (in_tree or arion_file):
        problems.append("install=editable but no imported arion path declared")
    return problems


def check_exit(m: dict) -> list[str]:
    c = m.get("counts") or {}
    code = m.get("exit_code")
    bad = int(c.get("failed", 0)) + int(c.get("errors", 0)) + int(c.get("xpassed", 0))
    if code == 0 and bad:
        return [f"exit 0 but failed+errors+xpassed={bad}"]
    if code not in (0,) and bad == 0 and code not in (1,):
        return [f"exit {code} with no failures — collection/usage error, not a test verdict"]
    if code == 0 and int(c.get("passed", 0)) == 0:
        return ["exit 0 with zero passed tests (empty selection is not a pass)"]
    return []


def check_invocation(m: dict) -> list[str]:
    if m.get("mode") != "release":
        return []
    try:
        tokens = shlex.split(m.get("invocation") or "")
    except ValueError as exc:  # unbalanced quotes
        return [f"invocation is not parseable: {exc}"]
    lowered = [t.lower() for t in tokens]
    pytest_at = next((i for i, t in enumerate(lowered) if t.endswith("pytest")), None)
    if pytest_at is None:
        return ["invocation does not run pytest"]
    args = tokens[pytest_at + 1 :]
    problems = []
    i = 0
    while i < len(args):
        tok = args[i]
        base = tok.split("=", 1)[0]
        if base in FORBIDDEN_EXACT:
            problems.append(f"forbidden flag in pytest args: {tok!r}")
        if base in FORBIDDEN_WITH_VALUE:
            value = tok.split("=", 1)[1] if "=" in tok else (args[i + 1] if i + 1 < len(args) else "")
            allowed = FORBIDDEN_ALLOWED_VALUES.get(base, set())
            if value not in allowed:
                problems.append(f"forbidden flag in pytest args: {base} {value}".rstrip())
        i += 1
    for flag, value, why in REQUIRED_FLAG_GROUPS:
        found = any(t.split("=", 1)[0] == flag for t in args)
        if found and value is not None:
            found = any(
                (t.split("=", 1)[0] == flag and t.split("=", 1)[-1] == value)
                or (t == flag and j + 1 < len(args) and args[j + 1] == value)
                for j, t in enumerate(args)
            )
        if not found:
            label = f"{flag} {value}" if value else flag
            problems.append(f"invocation missing {label!r}: {why}")
    return problems


def _allowed(node: str, patterns) -> bool:
    """Exact match first: pytest node IDs contain `[param]`, which fnmatch reads as a bracket class."""
    for pat in patterns:
        if node == pat:
            return True
        if any(ch in pat for ch in "*?") and fnmatch.fnmatchcase(node, pat):
            return True
    return False


def check_accounting(m: dict, allowed_skips, allowed_xfails) -> list[str]:
    problems = []
    c = m.get("counts") or {}
    skips = m.get("skipped_nodes") or []
    xfails = m.get("xfailed_nodes") or []
    if int(c.get("skipped", 0)) != len(skips):
        problems.append(
            f"skipped count {c.get('skipped')} != {len(skips)} enumerated node IDs "
            f"(node_id_source={m.get('node_id_source')})"
        )
    if int(c.get("xfailed", 0)) != len(xfails):
        problems.append(f"xfailed count {c.get('xfailed')} != {len(xfails)} enumerated node IDs")
    if m.get("mode") != "release":
        return problems
    for node in skips:
        if not _allowed(node, allowed_skips):
            problems.append(f"skip not allowlisted: {node}")
    for node in xfails:
        if not _allowed(node, allowed_xfails):
            problems.append(f"xfail not allowlisted: {node}")
    return problems


def check_attestation(m: dict) -> list[str]:
    problems = []
    if m.get("child_attestation") is not True:
        problems.append("child import of `arion` is not attested in this run")
    if not m.get("arion_file"):
        problems.append("parent import of `arion` is not recorded")
    return problems


def check_invariance(runs: list[dict]) -> list[str]:
    if len(runs) < 2:
        return ["env-invariance needs at least 2 manifests (one per declared environment)"]
    problems = []
    shas = {m.get("source_sha") for m in runs}
    if len(shas) != 1:
        problems.append(f"manifests span {len(shas)} SHAs {sorted(shas)} — counts must never be pooled")
        return problems
    labels = [m.get("label") for m in runs]
    base = runs[0]
    for other in runs[1:]:
        if other.get("exit_code") != base.get("exit_code"):
            problems.append(
                f"environment-dependent verdict: {base.get('label')} exit {base.get('exit_code')} "
                f"vs {other.get('label')} exit {other.get('exit_code')}"
            )
        bf, of = set(base.get("failed_nodes") or []), set(other.get("failed_nodes") or [])
        if bf != of:
            diff = sorted(bf ^ of)
            problems.append(
                f"environment-dependent failures between {base.get('label')} and {other.get('label')}: "
                + ", ".join(diff)
            )
    if problems and len(labels) == len(set(labels)):
        problems.append("labels are distinct; disagreement is not a labelling artefact")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check run manifests against the Fresh-07 contract")
    ap.add_argument("manifests", nargs="+")
    ap.add_argument("--allow-skip", action="append", default=[])
    ap.add_argument("--allow-xfail", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--min-runs", type=int, default=2)
    args = ap.parse_args(argv)

    runs = [load(Path(p)) for p in args.manifests]
    results: list[tuple[str, str, list[str]]] = []

    def record(check_id: str, problems: list[str], skipped: bool = False) -> None:
        status = "SKIP" if skipped else ("PASS" if not problems else "FAIL")
        results.append((check_id, status, problems))

    for m in runs:
        tag = f"{m.get('label')}"
        record(f"D1 declaration-complete [{tag}]", check_declaration(m))
        record(f"D2 counts-reconcile [{tag}]", check_counts(m))
        record(f"D3 single-tree [{tag}]", check_tree(m))
        record(f"D4 exit-consistency [{tag}]", check_exit(m))
        record(f"D5 invocation-hygiene [{tag}]", check_invocation(m), skipped=m.get("mode") != "release")
        record(f"D6 skips-xfails-accounted [{tag}]", check_accounting(m, args.allow_skip, args.allow_xfail))
        record(f"D7 attestation [{tag}]", check_attestation(m))
    if len(runs) >= args.min_runs:
        record("D8 env-invariance", check_invariance(runs))
    else:
        record("D8 env-invariance", [f"only {len(runs)} manifest(s) supplied"], skipped=True)

    failed = [r for r in results if r[1] == "FAIL"]
    if args.json:
        print(json.dumps({"verdict": "FAIL" if failed else "PASS",
                          "checks": [{"id": i, "status": s, "problems": p} for i, s, p in results]}, indent=2))
    else:
        for check_id, status, problems in results:
            print(f"{status:4}  {check_id}")
            for problem in problems:
                print(f"        - {problem}")
        print(f"\nverdict: {'FAIL' if failed else 'PASS'} ({len(results) - len(failed)}/{len(results)} checks passed)")
        for m in runs:
            c = m.get("counts") or {}
            env = m.get("environment") or {}
            print(
                f"  {m.get('label')}: install={env.get('install')} pythonpath={env.get('pythonpath')} "
                f"cwd={env.get('cwd')} -> passed={c.get('passed')} failed={c.get('failed')} "
                f"skipped={c.get('skipped')} xfailed={c.get('xfailed')} exit={m.get('exit_code')}"
            )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
