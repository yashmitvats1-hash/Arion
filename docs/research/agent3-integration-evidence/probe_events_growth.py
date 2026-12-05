"""Measure durable SQLite growth per goal cycle (events-retention claim).

Sizes are taken with a separate connection after `PRAGMA wal_checkpoint(TRUNCATE)`,
so WAL frames are folded into the main DB file before measuring.
"""
import os, sqlite3, sys, tempfile
from pathlib import Path
REPO = os.environ.get("ARION_REPO", "/home/user/Arion"); sys.path.insert(0, REPO)
from arion.bootstrap import build_engine
from arion.orchestration.authz import ResourcePolicy, RelativePathBoundary
tmp = Path(tempfile.mkdtemp()); sb = tmp/"sb"; sb.mkdir(); (sb/"notes.txt").write_text("hello", encoding="utf-8")
db = tmp/"e.db"
e = build_engine(db_path=db, sandbox_root=sb,
                 policy=ResourcePolicy(allowed_scopes={"filesystem:read"},
                                       boundaries={"filesystem:path": RelativePathBoundary()}))
def durable_bytes():
    c = sqlite3.connect(db); c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    n = c.execute("PRAGMA page_count").fetchone()[0] * c.execute("PRAGMA page_size").fetchone()[0]
    ev = c.execute("SELECT count(*) FROM audit_events").fetchone()[0]; c.close(); return n, ev
for _ in range(3): e.execute_goal("read notes.txt", source="warm")
b0, e0 = durable_bytes()
N = 20
for _ in range(N): e.execute_goal("read notes.txt", source="growth")
b1, e1 = durable_bytes()
print(f"execute_goal x{N}: bytes {b0} -> {b1} ({(b1-b0)/N:.0f}/cycle); events {e0} -> {e1} ({(e1-e0)/N:.1f}/cycle)")
for _ in range(3):
    g = e.submit_goal("read notes.txt"); e.run_goal(g.id)
b2, e2 = durable_bytes()
for _ in range(N):
    g = e.submit_goal("read notes.txt"); e.run_goal(g.id)
b3, e3 = durable_bytes()
print(f"submit_goal+run_goal x{N}: bytes {b2} -> {b3} ({(b3-b2)/N:.0f}/cycle); events {e2} -> {e3} ({(e3-e2)/N:.1f}/cycle)")
e.shutdown()
