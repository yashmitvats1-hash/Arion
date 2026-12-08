# Agent 9 — Evidence (local execution at `77dad38`)

**Source SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
**Evidence type:** local execution (this sandbox) + source inspection. Not CI. No GitHub Actions run exists on this SHA for this report.
**Environment:** Python 3 (sandbox), disposable SQLite DBs under `/tmp`, sandbox root = repo root (hardcoded by `cli.main`, `arion/interfaces/cli.py:344`).
**Date:** 8 December 2026.

---

## E1. Capability listing (LE)

Command:

```bash
python3 -m arion.interfaces.cli --db /tmp/arion_a9/t.db capabilities
```

Exit code: `0`. Output (verbatim):

```text
filesystem.append: Sandboxed plain-text append capability (ADR-020).
  - append (scope: filesystem:write)
filesystem.read: Read-only, sandboxed filesystem access (read + list) for Arion tasks.
  - read (scope: filesystem:read)
  - list (scope: filesystem:read)
filesystem.search: Bounded structured filesystem search within authorized directory (path/filename only, read-only).
  - search (scope: filesystem:read)
filesystem.write: Sandboxed text-file write capability (ADR-019).
  - write (scope: filesystem:write)
git.log: Read-only git repository history inspection (parses .git metadata; no shell).
  - log (scope: git:read)
  - branches (scope: git:read)
http.get: Read-only HTTP(S) GET with allowlist containment and bounded responses.
  - get (scope: http:get)
```

Programmatic cross-check (LE):

```bash
python3 -c "from arion.bootstrap import build_engine; …"
# caps: ['filesystem.append', 'filesystem.read', 'filesystem.search', 'filesystem.write', 'git.log', 'http.get']
# planner: DeterministicPlanner router: DeterministicRouter
```

## E2. CLI surface count (LE)

Command:

```bash
python3 -m arion.interfaces.cli --help
```

Exit code: `0`. Top-level commands (14): `run, api, resume, status, tasks, events, capabilities, memory, cognition, goals, approvals, recovery, locks, scheduler`.

Walking `build_parser()` subparsers (LE) yields **78 total parser nodes** (groups + leaves), matching the M7 audit's 78. `grep -c "add_parser" arion/interfaces/cli.py` → `78`.

## E3. Workflow traces J1–J8 (LE)

All commands: `python3 -m arion.interfaces.cli --db <disposable>/t.db run "<goal>"`.

### J1 — `inspect the repository` → works

```text
goal executed
goal_id: goal_bbfe14529909
status: completed
task_id: task_a46a72ebb379
task task_a46a72ebb379: COMPLETED
  goal: inspect the repository
  [ok] step 0: list root (filesystem.read/list)
  [ok] step 1: read key files (filesystem.read/read)
EXIT:0
```

### J2 — `summarize the git history` → works as retrieval

```text
goal executed
goal_id: goal_a632240fcdcd
status: completed
task_id: task_5caa46b51851
task task_5caa46b51851: COMPLETED
  goal: summarize the git history
  [ok] step 0: read git history (git.log/log)
  [ok] step 1: list branches (git.log/branches)
EXIT:0
```

### J3 — `count the lines in README.md` → FALSE SUCCESS

```text
goal executed
goal_id: goal_ca5a5206359b
status: completed
task_id: task_9440f2218d9d
task task_9440f2218d9d: COMPLETED
  goal: count the lines in README.md
  [ok] step 0: read file (filesystem.read/read)
EXIT:0
```

Independent oracle: no count was produced; the only step is a `read`. Verdict: `COMPLETED` without doing the task.

### J4 — `rename README.md to ARCHIVE.md` → FALSE SUCCESS

```text
goal executed
goal_id: goal_b05172d0104f
status: completed
task_id: task_af8dfb6e8a81
task task_af8dfb6e8a81: COMPLETED
  goal: rename README.md to ARCHIVE.md
  [ok] step 0: read file (filesystem.read/read)
EXIT:0
```

Independent oracle (`ls /tmp/arion_a9b/` after the run):

```text
README.md  data.txt  t.db
```

No `ARCHIVE.md` exists; `README.md` is untouched. Verdict: `COMPLETED` for a rename that never happened. **Most serious product finding.**

### J5 — `fetch https://example.com` → fails correctly (fail-closed)

```text
goal executed
goal_id: goal_89a216b0bd6e
status: active
task_id: task_9a066d9a7690
task task_9a066d9a7690: FAILED
  goal: fetch https://example.com
  [x] step 0: fetch url (http.get/get)
        error: scope 'http:get' not permitted by policy
EXIT:0
```

Note: CLI process exit code is `0` even though the task `FAILED` (only `goal.status == "failed"` returns 1; here the goal remains `active`).

### J6 — `write hello to notes.txt` → wrong verb (degrades to read)

```text
goal executed
goal_id: goal_9438317bcc1a
status: active
task_id: task_8329bb611dc6
task task_8329bb611dc6: FAILED
  goal: write hello to notes.txt
  [x] step 0: read file (filesystem.read/read)
        error: not a file: 'notes.txt'
EXIT:0
```

### J7 — `search for README in .` → search unreachable

```text
goal executed
goal_id: goal_7e5a4e6c6af4
status: active
task_id: task_c496d08d4a0f
task task_c496d08d4a0f: FAILED
  goal: search for README in .
EXIT:0
```

### J8 — `send me a summary by email` → fails honestly

```text
goal executed
goal_id: goal_d23fafd25ded
status: active
task_id: task_ee8c558fe8c6
task task_ee8c558fe8c6: FAILED
  goal: send me a summary by email
EXIT:0
```

## E4. Planner / policy inspection (SI)

- `arion/intelligence/planner.py`: `_ACTION_TEMPLATES` = `{read, list}` only. `plan()` branches: HTTP → `http.get/get`; git → `git.log/log`+`branches`; `summarize|explore|inspect` → `list`+`read`; else regex `(\S+\.\w+)` → single `read`; else `ValueError("goal not decomposable…")`. No branch emits `write`, `append` or `search`. `planner_requirements()` returns only `http.get` / `git.log` / `filesystem.read`.
- `arion/bootstrap.py:126-127`: default `ResourcePolicy(allowed_scopes={"filesystem:read", "git:read"}, boundaries={"filesystem:path": RelativePathBoundary()})`. No `filesystem:write` scope, no `url` boundary → write/append/HTTP DENIED by default.
- `arion/interfaces/cli.py:344`: `sandbox_root=str(root)` where `root` is the repo root. No `--sandbox` / `ARION_SANDBOX` flag.
- `arion/orchestration/engine.py:_verify`: four policies — `non_empty`, `schema_keys`, `write_verified`, `append_verified`. All shape/self-reported-size checks; none checks goal achievement.
- `arion/capabilities/registry.py:384-387`: `KNOWN_VERIFICATION_POLICIES = {"non_empty", "schema_keys", "write_verified", "append_verified"}`.
- `arion/interfaces/approval_api.py`: routes are `GET /api/v1/approvals`, `GET /api/v1/approvals/<id>`, `POST /api/v1/approvals/<id>/resolve` only. No goal/task submission route.

## E5. Ref verification (LE)

```bash
git rev-parse HEAD
# 77dad38ed05e4992a471f86c205a626e96ab81a0
git ls-remote origin refs/heads/main refs/heads/candidate/reliability-2026-12-05 refs/heads/coordination/30-agent-work-orders-2026-12-05
# 77dad38ed05e4992a471f86c205a626e96ab81a0  refs/heads/main
# 5c505a413de867d485a53ad8d66da5bd097cb9c2  refs/heads/candidate/reliability-2026-12-05
# f32afa2071c35321d62768f81c99d7ce01073d94  refs/heads/coordination/30-agent-work-orders-2026-12-05
```

All three refs verified readable. Frozen refs not moved.
