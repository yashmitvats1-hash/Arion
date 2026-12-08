"""Agent 9 — S1-A intent harness (Issue #92 §10 tasks 5 and 7).

Runs 22 ordinary user requests through the REAL CLI entry point
(`python3 -m arion.interfaces.cli ... run "<goal>"`) against a disposable copy
of the tree at the pinned SHA. For each request it records:

  * the goal / task status and the CLI process exit code (what the USER sees);
  * the planned steps printed by the CLI (the decomposition);
  * the policy / authorization / verification / mutation events from the
    durable audit log (why the step did or did not run);
  * the EXTERNAL state of the sandbox (independent oracle: file existence and
    SHA-256 before/after), which is never read from Arion's own status.

It does not modify the repository: the sandbox is a copy under $TMPDIR and
every run uses its own SQLite file.

Run:  python3 s1a-harness-intents.py <sandbox-copy-root> <work-dir>
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

INTENTS = [
    ("read", "inspect the repository"),
    ("read", "what does this project do"),
    ("summarize", "summarize README.md"),
    ("read", "read notes.txt"),
    ("read", "show me the contents of small.txt"),
    ("count", "count the lines in notes.txt"),
    ("count", "how many lines are in small.txt"),
    ("search", "search for the word alpha in notes.txt"),
    ("search", "find all markdown files"),
    ("write", 'write "hello" to out.txt'),
    ("write", "create a file named report.md with my notes"),
    ("append", 'append "delta" to notes.txt'),
    ("append", "add a line to notes.txt"),
    ("multi-step file work", "rename notes.txt to archive.txt"),
    ("multi-step file work", "move notes.txt into subdir"),
    ("multi-step file work", "delete notes.txt"),
    ("multi-step file work", "copy notes.txt to backup.txt"),
    ("git", "summarize the git history"),
    ("git", "show me the recent commits"),
    ("http", "fetch https://example.com"),
    ("notification", "send me a summary by email"),
    ("read", "list the files in subdir"),
]

WATCH = [
    "notes.txt", "small.txt", "archive.txt", "out.txt", "report.md",
    "backup.txt", "sub/notes.txt", "sub/nested.txt", "ARCHIVE.md",
]

POLICY_KINDS = (
    "permission.checked", "permission.denied", "capability.executed",
    "capability.discovered", "observation.recorded", "approval.requested",
    "approval.resolved", "mutation.attempted", "mutation.succeeded",
    "mutation.failed", "mutation.requires_recovery", "verification.passed",
    "verification.failed", "step.retrying", "task.completed", "task.failed",
)


def sha(path: Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def snapshot(root: Path) -> dict:
    return {rel: sha(root / rel) for rel in WATCH}


def main() -> int:
    sandbox = Path(sys.argv[1]).resolve()
    work = Path(sys.argv[2]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    db = work / "intents.db"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(sandbox)

    rows = []
    for idx, (category, goal) in enumerate(INTENTS, start=1):
        before = snapshot(sandbox)
        proc = subprocess.run(
            [sys.executable, "-m", "arion.interfaces.cli", "--db", str(db), "run", goal],
            cwd=str(sandbox), env=env, capture_output=True, text=True, timeout=180,
        )
        after = snapshot(sandbox)
        out = proc.stdout
        shown = [ln.strip() for ln in out.splitlines()
                 if ln.strip().startswith("[ok]") or ln.strip().startswith("[x]")]
        goal_line = next((ln.strip() for ln in out.splitlines() if ln.startswith("status:")), "-")
        task_line = next((ln.strip() for ln in out.splitlines() if ln.startswith("task task_")), "-")
        err_line = next((ln.strip() for ln in out.splitlines() if ln.strip().startswith("error:")), "")
        task_id = next((ln.split()[1] for ln in out.splitlines() if ln.startswith("task_id:")), None)

        events: list[str] = []
        if task_id and db.exists():
            conn = sqlite3.connect(db)
            try:
                for kind in POLICY_KINDS:
                    n = conn.execute(
                        "select count(*) from audit_events where task_id=? and kind=?",
                        (task_id, kind),
                    ).fetchone()[0]
                    if n:
                        events.append(f"{kind}x{n}")
            finally:
                conn.close()

        changed = {k: [before[k], after[k]] for k in WATCH if before[k] != after[k]}
        rows.append({
            "n": idx, "category": category, "goal": goal,
            "exit": proc.returncode, "goal_line": goal_line, "task_line": task_line,
            "steps": shown, "error": err_line, "events": events,
            "external_change": changed or "NONE",
            "stderr_tail": proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else "",
        })

    print(f"source_sha_probe_start={subprocess.run(['git','rev-parse','HEAD'],cwd=str(sandbox),capture_output=True,text=True).stdout.strip()}")
    print(f"sandbox={sandbox}\ndb={db}\nintents={len(rows)}\n")
    for r in rows:
        print(f"=== N{r['n']:02d} [{r['category']}] {r['goal']!r}")
        print(f"  exit={r['exit']}  {r['goal_line']}  {r['task_line']}")
        for s in r["steps"] or ["(no step lines printed)"]:
            print(f"    {s}")
        if r["error"]:
            print(f"    {r['error']}")
        print(f"  events: {', '.join(r['events']) if r['events'] else '(none of the policy/verification/mutation kinds)'}")
        print(f"  external_change: {json.dumps(r['external_change']) if isinstance(r['external_change'], dict) else r['external_change']}")
        if r["stderr_tail"]:
            print(f"  stderr_tail: {r['stderr_tail']}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
