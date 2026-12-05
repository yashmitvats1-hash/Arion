"""Independent reproduction of Agent 3's retrieval-recall measurement.

Agent 3's design document (``docs/research/agent3-continuous-learning-engine.md``
on ``arena/b359d664-arion``, Appendix A.2) contains a throwaway measurement
harness. This runner extracts that fenced code block VERBATIM from the document
at a given ref, points its ``sys.path`` at an extraction of the ref under test,
and runs it - so the measurement is agent 3's code, on any ref's ``arion``
package, with nothing copied into this repository.

Usage::

    .venv/bin/python -m research.integration.run_agent3_recall_repro \
        --out research/results/agent3_recall_reproduction.txt
"""

from __future__ import annotations

import argparse
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DOC = "docs/research/agent3-continuous-learning-engine.md"
DOC_REF = "origin/arena/b359d664-arion"
DEFAULT_REFS = ["8e490ef", "origin/arena/851b650e-arion"]
BLOCK_RE = re.compile(r"### A\.2 `bench_learning2\.py`.*?\n```python\n(.*?)\n```", re.S)


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, check=True,
                          capture_output=True, text=True).stdout


def _extract(ref: str, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(["git", "archive", "--format=tar", ref], cwd=REPO,
                          check=True, capture_output=True)
    with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as tar:
        if sys.version_info >= (3, 12):
            tar.extractall(dest, filter="data")
        else:
            tar.extractall(dest)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", nargs="*", default=DEFAULT_REFS)
    ap.add_argument("--out", default=str(REPO / "research/results/agent3_recall_reproduction.txt"))
    ap.add_argument("--python", default=str(REPO / ".venv/bin/python"))
    args = ap.parse_args()

    doc = _git("show", f"{DOC_REF}:{DOC}")
    m = BLOCK_RE.search(doc)
    if not m:
        print("could not locate the A.2 code block in", DOC)
        return 2
    source = m.group(1)

    lines: list[str] = []
    for ref in args.refs:
        with tempfile.TemporaryDirectory(prefix="arion-a3recall-") as tmp:
            ref_dir = Path(tmp) / "repo"
            _extract(ref, ref_dir)
            script = ref_dir / "bench_learning2.py"
            script.write_text(source.replace('sys.path.insert(0, "/home/user/Arion")',
                                             f'sys.path.insert(0, "{ref_dir}")'))
            proc = subprocess.run([args.python, str(script)], cwd=ref_dir,
                                  capture_output=True, text=True,
                                  env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            header = f"=== {ref}  {_git('rev-parse', '--short', ref).strip()}  " \
                     f"{_git('log', '-1', '--format=%s', ref).strip()}"
            lines.append(header)
            lines.append(proc.stdout.rstrip() or "(no stdout)")
            if proc.returncode != 0:
                lines.append("STDERR:\n" + proc.stderr[-1500:])
            lines.append("")
            print(header)
            print(proc.stdout.rstrip())
    Path(args.out).write_text("\n".join(lines) + "\n")
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
