# Fresh-06 — controls and experiments (subprocess / harness-integrity inventory)

**Tested source SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`)
**Label:** **baseline / interim / non-canonical.** No canonical candidate ref existed when this ran
(`candidate/reliability-2026-12-05` → GitHub API 404, re-checked 2026-12-06T05:12:45Z). Nothing here transfers to a candidate.
**Repository state:** the repository working tree was **not modified**. Every experiment ran on a disposable copy created with
`git archive 77dad38… | tar -x -C /tmp/fresh06/<name>`. `git status` in `/home/user/Arion` shows only this agent's own
`docs/coordination/**` files.
**CI:** none. No GitHub Actions workflow exists on any branch (`gh run list` empty). These are local results, **not CI**.

## Environment

| Item | Value |
|---|---|
| Interpreter | CPython 3.11.2 (main, Apr 8 2026) [GCC 12.2.0], Linux x86_64 |
| pytest | 9.2.0, installed with `pip install --quiet --target /tmp/fresh06/pylib "pytest==9.2.0"` (pluggy 1.7.0, iniconfig 2.3.1, packaging 26.4). Not installed into the repo, not into system site-packages. |
| arion install mode | **not pip-installed** in this sandbox (`pip show arion` → "Package(s) not found"); `import arion` resolves from the current working directory |
| Invocation | `PYTHONPATH=/tmp/fresh06/pylib python3 -m pytest -o addopts="" -q -p no:cacheprovider <node-id>` |
| Why `-o addopts=""` | `pyproject.toml` already sets `addopts = "-q"`. A second `-q` on the command line produces `-qq`, which hides the `N passed` summary line. Overriding `addopts` keeps one `-q` so counts are visible. (Cross-lane note for Fresh-07 / Agent 27: a documented release invocation must record counts, so it must not stack `-q` on the repo default.) |
| Disposable trees | `/tmp/fresh06/base` (pristine `main`), `/tmp/fresh06/sab` (child import sabotage), `/tmp/fresh06/sab2` (wait-write child sabotage), `/tmp/fresh06/mut` (read-only-contract mutation) |

## Sabotage / mutation definitions (all applied to disposable copies only)

| Tree | File | Change |
|---|---|---|
| `sab` | `arion/interfaces/cli.py` | final `if __name__ == "__main__": sys.exit(main())` replaced by `raise ImportError("fresh-06 sabotage: simulated child setup/import failure")`. The parent test still imports `arion.interfaces.cli` normally (module name is not `__main__`), so **only the `-m` child fails**. |
| `sab2` | `scripts/_lock_demo_worker.py` | first statement of the `wait-write` branch replaced by `raise ImportError("fresh-06 sabotage: simulated setup failure in wait-write child")`; the `hold-release` child is untouched. |
| `mut` | `arion/interfaces/cli.py` | one line added after `print("watching scheduler events (Ctrl-C to stop)...")`: `store.register_scheduler("fresh06-mutation", pid=_os.getpid(), lease_seconds=60.0)` — deliberately violates the `--follow` read-only contract. |

## Case table (every executed case)

| Case | Node ID / command | Tree | Result | Exit | Elapsed | Verdict |
|---|---|---|---|---:|---:|---|
| A | `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only` | `base` | `1 passed in 2.07s` | 0 | 2.32 s | **PASS** (baseline) |
| B | `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only` | `sab` | `1 passed in 2.12s` | 0 | 2.50 s | **PASS — false green (SHI-02): the child never ran** |
| C | `tests/test_reservation_observability.py::test_cli_watch_shows_reservation_kinds` | `sab` | `1 failed in 0.20s` (`assert proc.returncode == 0`, child stderr shows the sabotage `ImportError`) | 1 | 0.45 s | **FAIL** (negative control: the same sabotage *is* detected by a sibling gate) |
| D | `tests/test_reservation_observability.py::test_cli_watch_shows_reservation_kinds` | `base` | `1 passed in 0.34s` | 0 | 0.59 s | **PASS** (positive control for C) |
| E | `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only` | `mut` | `1 failed in 2.10s` (`tests/test_cli_scheduler_watch.py:140: AssertionError`) | 1 | 2.35 s | **FAIL** (positive control: the gate *is* sensitive when the child actually runs) |
| F | `python3 -m arion.interfaces.cli scheduler watch --follow --db /tmp/fresh06/x.db` | `sab` | `ImportError: fresh-06 sabotage: simulated child setup/import failure` | 1 | — | confirms the child in case B died before doing any work |
| G | same command | `base` | prints `watching scheduler events (Ctrl-C to stop)...` | 124 (2 s `timeout`) | — | confirms the child in case A runs |
| K | `tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order` | `base` | `1 passed in 3.34s` | 0 | 3.63 s | **PASS** (baseline) |
| L | `tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order` | `sab2` | no pytest result; process killed by an external `timeout 30` | 124 | 30.01 s | **HANG (SHI-03): a dead child does not fail the gate, it spins forever** |

Cases A/B/E form the 2×2 that matters for SHI-02:

| | child runs | child never runs (setup failure) |
|---|---|---|
| honest child | **PASS** (A) | **PASS** (B) ← indistinguishable from A |
| contract-violating child | **FAIL** (E) | PASS (implied) |

## Import-precedence experiment (mechanism for SHI-01; synthetic, not Arion code)

Purpose: test the claim "the child pins its tree with `sys.path.insert(0, REPO)`, therefore it imports the candidate".
Model: package `pkgx` exists in checkout `A` and checkout `B`; a `sitecustomize.py` on `PYTHONPATH` installs a
`MetaPathFinder` that resolves `pkgx` to `B` at interpreter start — the mechanism a **strict-mode editable install** uses.

| Case | Setup | Child code | Result |
|---|---|---|---|
| H | meta-path finder → `B` | `sys.path.insert(0, A); import pkgx` | imported **B** (`/tmp/fresh06/meta/B/pkgx/__init__.py`) |
| I | `PYTHONPATH=B` only | `sys.path.insert(0, A); import pkgx` | imported **A** |
| J | nothing | `sys.path.insert(0, A); import pkgx` | imported **A** |

Conclusion: `sys.path.insert(0, REPO)` wins against `PYTHONPATH`/`.pth` path entries (I) but **loses to a meta-path finder**
(H). Which one applies depends on how `arion` was installed, which no test records. Path pinning is therefore **not**
tree attestation. This is a property of CPython import resolution demonstrated on a 2-file synthetic package; it was not
reproduced against an installed `arion` because `arion` is not pip-installed in this sandbox.

## What was NOT run

- The full test suite: **NOT RUN** (out of scope for a read-only inventory; only the 5 node IDs above were executed).
- Any candidate / PR #62 / PR #54 tree: **NOT RUN — blocked**, no canonical ref exists.
- The F10 path (`scripts/audit_issue18_repro.py::crash_append_duplicate`): **NOT RUN** — boundary of this assignment; Agent 29 owns it.
- Windows / macOS: **NOT RUN**.
- A real editable install of `arion` (strict or lenient): **NOT RUN** — not installed here.
