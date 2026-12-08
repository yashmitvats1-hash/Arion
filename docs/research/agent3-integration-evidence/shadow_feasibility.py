#!/usr/bin/env python3
"""Agent 3 - feasibility check for the PROPOSED shadow-execution isolation.

Never executed before this round: the design document assumed that
`build_engine` can compose a second, fully isolated engine. This verifies it by
construction and by a byte-identity check on the production database + sandbox.

ARION_REPO selects the checkout (default /home/user/Arion).
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

REPO = os.environ.get("ARION_REPO", "/home/user/Arion")
sys.path.insert(0, REPO)

from arion.bootstrap import build_engine                                   # noqa: E402
from arion.orchestration.authz import (PendingApprovalHandler,            # noqa: E402
                                       RelativePathBoundary, ResourcePolicy)
from arion.state.models import (PlanStep, Task, TaskStatus,                # noqa: E402
                                VerificationPolicy)


def file_hash(p: Path) -> str:
    if not p.exists():
        return "absent"
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        h.update(str(p.relative_to(root)).encode())
        h.update(b"\0")
        if p.is_file():
            h.update(hashlib.sha256(p.read_bytes()).digest())
        h.update(b"\1")
    return h.hexdigest()


def row_counts(db: Path) -> dict[str, int]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        return {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables}
    finally:
        con.close()


def fingerprint(db: Path, sandbox: Path) -> dict:
    return {
        "db_sha256": file_hash(db),
        "wal_sha256": file_hash(Path(str(db) + "-wal")),
        "shm_sha256": file_hash(Path(str(db) + "-shm")),
        "rows": row_counts(db),
        "sandbox_tree": tree_hash(sandbox),
    }


def main():
    tmp = Path(tempfile.mkdtemp(prefix="arion-shadow-"))
    prod_db, prod_sb = tmp / "prod.db", tmp / "prod_sb"
    prod_sb.mkdir()
    (prod_sb / "notes.txt").write_text("production notes", encoding="utf-8")
    (prod_sb / "keep.txt").write_text("must not change", encoding="utf-8")

    prod = build_engine(db_path=prod_db, sandbox_root=prod_sb,
                        jsonl_log=tmp / "prod.jsonl")
    t = prod.execute_goal("read notes.txt", source="prod")
    print("production task:", t.status.value, [(s.action, s.status.value) for s in t.steps])
    before = fingerprint(prod_db, prod_sb)
    print("production rows before:", {k: v for k, v in before["rows"].items() if v})

    # ---- the shadow engine: disjoint DB + sandbox, narrower policy, no JSONL ----
    sh_db, sh_sb = tmp / "shadow.db", tmp / "shadow_sb"
    sh_sb.mkdir()
    (sh_sb / "notes.txt").write_text("FIXTURE content, not production data", encoding="utf-8")
    shadow = build_engine(
        db_path=sh_db, sandbox_root=sh_sb, jsonl_log=None,
        policy=ResourcePolicy(allowed_scopes={"filesystem:read"},
                              boundaries={"filesystem:path": RelativePathBoundary()}),
        approval_handler=PendingApprovalHandler(),
    )
    st = shadow.execute_goal("read notes.txt", source="learning-shadow")
    print("shadow task     :", st.status.value, [(s.action, s.status.value) for s in st.steps])
    print("shadow read     :", (st.steps[0].result or {}).get("content", "")[:40])

    # a shadow attempt to mutate: denied by the narrowed policy (no write scope)
    wt = Task(id="t_w", goal_id="g_w", description="write", status=TaskStatus.PLANNED,
              steps=[PlanStep(index=0, intent="write", capability="filesystem.write",
                              action="write", scope="filesystem:write",
                              params={"path": "new.txt", "content": "x"},
                              verification=VerificationPolicy("write_verified"))])
    shadow.storage.save_task(wt)
    wout = shadow.run_task(wt.id)
    print("shadow write    :", wout.status.value, "| error:", (wout.error or "")[:60])

    # an approval-gated step under PendingApprovalHandler
    shadow2 = build_engine(
        db_path=tmp / "shadow2.db", sandbox_root=sh_sb, jsonl_log=None,
        policy=ResourcePolicy(allowed_scopes={"filesystem:read", "filesystem:write"},
                              risk_deny=set(), risk_approve={"high"},
                              boundaries={"filesystem:path": RelativePathBoundary()}),
        approval_handler=PendingApprovalHandler(),
    )
    at = Task(id="t_a", goal_id="g_a", description="write", status=TaskStatus.PLANNED,
              steps=[PlanStep(index=0, intent="write", capability="filesystem.write",
                              action="write", scope="filesystem:write",
                              params={"path": "approved.txt", "content": "x"},
                              verification=VerificationPolicy("write_verified"))])
    shadow2.storage.save_task(at)
    aout = shadow2.run_task(at.id)
    print("shadow approval :", aout.status.value, "| error:", (aout.error or "")[:60])

    after = fingerprint(prod_db, prod_sb)
    same = before == after
    print("\nproduction DB sha256 unchanged :", before["db_sha256"] == after["db_sha256"])
    print("production WAL sha256 unchanged:", before["wal_sha256"] == after["wal_sha256"])
    print("production row counts unchanged:", before["rows"] == after["rows"])
    print("production sandbox unchanged   :", before["sandbox_tree"] == after["sandbox_tree"])
    print("ALL PRODUCTION STATE IDENTICAL :", same)
    if not same:
        for k in before:
            if before[k] != after[k]:
                print("  differs:", k, "\n    before:", before[k], "\n    after :", after[k])
    print("shadow files created outside production:",
          sorted(p.name for p in tmp.iterdir()))
    print("production JSONL lines:", sum(1 for _ in open(tmp / "prod.jsonl", encoding="utf-8")))

    prod.shutdown(); shadow.shutdown(); shadow2.shutdown()


if __name__ == "__main__":
    main()
