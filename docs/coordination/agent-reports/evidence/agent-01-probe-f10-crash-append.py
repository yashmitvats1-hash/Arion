import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from scripts import audit_issue18_repro as repro
with tempfile.TemporaryDirectory() as td:
    root = Path(td) / "root"
    (root / "sandbox").mkdir(parents=True)
    print(json.dumps(repro.crash_append_duplicate(root), default=str)[:1500])
