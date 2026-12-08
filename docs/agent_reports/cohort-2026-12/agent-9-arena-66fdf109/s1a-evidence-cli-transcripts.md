# Agent 9 — S1-A CLI transcripts (local execution, pinned)

**Source SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0`
**Tree of the executed sandbox copy:** `386db08da5b612c44089e5772030783464f86ba9` (verified equal to `main@77dad38^{tree}`)
**Evidence type:** LOCAL execution on a disposable copy of the tree. Not CI. No GitHub Actions run exists on this SHA.
**Environment:** Python 3 (sandbox), disposable SQLite DBs under `/tmp`, sandbox root = the copy's package root (the CLI hardcodes it — `arion/interfaces/cli.py:344` `sandbox_root=str(root)` where `root = Path(__file__).resolve().parent.parent.parent`, `cli.py:335`).
**Method note (correction accepted from Issue #92 §0):** false-success claims below are backed by an **independent external oracle** (POSIX `wc -l`, `sha256sum`, `stat`, `test -f`) plus an **oracle-sensitivity control** (a real `mv` the same oracle detects). Arion's own reported status is never used as the oracle.

Sandbox fixtures (disposable copy, not the repository):

```
notes.txt        -> "alpha\nbravo\ncharlie\ndelta\necho\n"   (5 lines, sha256 5c3dbe3a…e5cde)
small.txt        -> "line1\nline2\nline3\n"
subdir/nested.txt
```

---

## T1 — Task 1: J1 inspection and J2 git-history retrieval

```text
$ cd $SANDBOX && PYTHONPATH=$SANDBOX
$ python3 -m arion.interfaces.cli --db /tmp/a9_s1a/db/t1.db run "inspect the repository"
goal executed
goal_id: goal_33a75759ff18
status: completed
task_id: task_671369addd38
task task_671369addd38: COMPLETED
  goal: inspect the repository
  [ok] step 0: list root (filesystem.read/list)
  [ok] step 1: read key files (filesystem.read/read)
EXIT:0

$ python3 -m arion.interfaces.cli --db /tmp/a9_s1a/db/t1.db run "summarize the git history"
goal executed
goal_id: goal_0fa7c355b205
status: completed
task_id: task_5051b72f313c
task task_5051b72f313c: COMPLETED
  goal: summarize the git history
  [ok] step 0: read git history (git.log/log)
  [ok] step 1: list branches (git.log/branches)
EXIT:0
```

External oracle: neither run altered the tree (`git status` in the copy unchanged before/after). Two actions executed against the real repository: `filesystem.read/list`, `filesystem.read/read`, `git.log/log`, `git.log/branches`. J1 and J2 reproduce at `77dad38` on a disposable root.

**Result is not displayed (see §F9-02).** The observation the run produced is persisted in `tasks.snapshot` but no CLI command prints it. Verified by reading the durable row:

```text
$ python3 - <<'PY'  (sqlite3 read of /tmp/a9_s1a/db/t1.db, task_671369addd38)
 step0 action=list status=succeeded result_keys=['action','capability','path','entries']
   entries[:6]: [{'name': '.git', 'is_dir': True}, {'name': '.gitignore', …}, {'name': 'README.md', …}, …]
 step1 action=read status=succeeded result_keys=['action','capability','path','size','truncated','content']
   content preview: '# Arion\n\nAutonomous personal computing system (JARVIS/FRIDAY-class). Agentic spine with\npersistent s'
```

The data is there; the interface never shows it.

---

## T2 — Task 2: J3 count goal vs an independent line-count oracle

```text
ORACLE (independent, before the run):
$ wc -l < notes.txt            -> 5
$ python3 -c "print(len(open('notes.txt').read().splitlines()))" -> 5
   EXPECTED ANSWER: 5

$ python3 -m arion.interfaces.cli --db /tmp/a9_s1a/db/t1.db run "count the lines in notes.txt"
goal executed
goal_id: goal_1f560bcb723f
status: completed
task_id: task_3fa4c16b561c
task task_3fa4c16b561c: COMPLETED
  goal: count the lines in notes.txt
  [ok] step 0: read file (filesystem.read/read)
EXIT:0
```

| Field | Value |
|---|---|
| Expected answer (oracle) | `5` |
| Answer produced by Arion | none — one `read` step; no arithmetic anywhere in the plan |
| Is `5` present in any user-visible output? | No (`run`, `tasks`, `status` all checked) |
| Task state | `COMPLETED` |
| Goal state | `completed` |
| Validation event | `verification.passed` (`schema_keys` → key `content` present) |
| CLI exit code | `0` |

**Verdict: FALSE SUCCESS**, reproduced with an external oracle at a pinned SHA. The verification passes because the read returned a `content` key; nothing checks that the goal was a count.

---

## T3 — Task 3: J4 rename vs existence + content-hash oracle

```text
ORACLE BEFORE:
 notes.txt exists: YES
 archive.txt exists: NO
 notes.txt sha256: 5c3dbe3ab8d74b78f7c44c568f5db54a79224f7695f41f40c41876944c4e5cde
 notes.txt inode: 529088

$ python3 -m arion.interfaces.cli --db /tmp/a9_s1a/db/t1.db run "rename notes.txt to archive.txt"
goal executed
goal_id: goal_8f4882c511d0
status: completed
task_id: task_5db108b3e6e1
task task_5db108b3e6e1: COMPLETED
  goal: rename notes.txt to archive.txt
  [ok] step 0: read file (filesystem.read/read)
EXIT:0

ORACLE AFTER:
 notes.txt exists: YES
 archive.txt exists: NO
 notes.txt sha256: 5c3dbe3ab8d74b78f7c44c568f5db54a79224f7695f41f40c41876944c4e5cde
 unchanged content? YES
 inode after: 529088        (same inode: not even re-created)

ORACLE-SENSITIVITY CONTROL (same oracle, a real rename performed by the harness):
 probe_ctl.txt exists: YES
 $ mv probe_ctl.txt probe_moved.txt
 probe_ctl.txt exists: NO; probe_moved.txt exists: YES; sha match: YES
```

| Field | Value |
|---|---|
| Requested postcondition | `archive.txt` exists with the sha256 of `notes.txt`; `notes.txt` absent |
| External state after | postcondition false: `archive.txt` absent, `notes.txt` unchanged (identical inode + hash) |
| Arion's reported outcome | goal `completed`, task `COMPLETED`, `verification.passed` |
| CLI exit code | `0` |

**Verdict: FALSE SUCCESS**, with a positive control proving the oracle would have detected a real rename.

---

## T4 — Task 5: 22 ordinary intents through the real CLI

Full per-intent transcript: `s1a-evidence-intents.txt` (command, exit code, printed steps, audit-event counts, external diff). Summary:

| # | Intent | Printed plan | Goal / task | Exit | External change | Truth verdict |
|---|---|---|---|---|---|---|
| N01 | inspect the repository | `list`, `read` | completed / COMPLETED | 0 | none (read-only) | ✅ did the job |
| N02 | what does this project do | — (no plan) | active / FAILED | 0 | none | ⚠️ honest failure, ordinary question |
| N03 | summarize README.md | `list`, `read` | completed / COMPLETED | 0 | none | ⚠️ retrieval, **no summary** |
| N04 | read notes.txt | `read` | completed / COMPLETED | 0 | none | ✅ read occurred (content not shown) |
| N05 | show me the contents of small.txt | `read` | completed / COMPLETED | 0 | none | ✅ read occurred (content not shown) |
| N06 | count the lines in notes.txt | `read` | completed / COMPLETED | 0 | none | ❌ **false success** |
| N07 | how many lines are in small.txt | `read` | completed / COMPLETED | 0 | none | ❌ **false success** |
| N08 | search for the word alpha in notes.txt | `read` | completed / COMPLETED | 0 | none | ❌ **false success** |
| N09 | find all markdown files | — (no plan) | active / FAILED | 0 | none | ⚠️ honest failure |
| N10 | write "hello" to out.txt | `read out.txt` | active / FAILED | 0 | none | ⚠️ wrong verb, honest failure |
| N11 | create a file named report.md | `read report.md` | active / FAILED | 0 | none | ⚠️ wrong verb, honest failure |
| N12 | append "delta" to notes.txt | `read` | completed / COMPLETED | 0 | none | ❌ **false success** |
| N13 | add a line to notes.txt | `read` | completed / COMPLETED | 0 | none | ❌ **false success** |
| N14 | rename notes.txt to archive.txt | `read` | completed / COMPLETED | 0 | none | ❌ **false success** |
| N15 | move notes.txt into subdir | `read` | completed / COMPLETED | 0 | none | ❌ **false success** |
| N16 | delete notes.txt | `read` | completed / COMPLETED | 0 | none | ❌ **false success (file still present)** |
| N17 | copy notes.txt to backup.txt | `read` | completed / COMPLETED | 0 | none | ❌ **false success** |
| N18 | summarize the git history | `log`, `branches` | completed / COMPLETED | 0 | none | ⚠️ retrieval, **no summary** |
| N19 | show me the recent commits | `log`, `branches` | completed / COMPLETED | 0 | none | ⚠️ retrieval (commits never printed) |
| N20 | fetch https://example.com | `http.get/get` | active / FAILED | 0 | none | ✅ honest deny (`permission.denied` recorded) |
| N21 | send me a summary by email | — (no plan) | active / FAILED | 0 | none | ✅ honest failure |
| N22 | list the files in subdir | — (no plan) | active / FAILED | 0 | none | ⚠️ trivial intent unplannable |

Tally: **15 COMPLETED / 7 FAILED, 22/22 exit code 0.** Of the 15 COMPLETED: **6 performed a correct retrieval operation** (N01, N03, N04, N05, N18, N19 — the read/listing really happened), and **9 are false successes** (N06–N08, N12–N17: no external effect and the requested work not done). Separately, **0 of the 22 displayed the result to the user**: every COMPLETED case prints step names and a status, never content, a count, a summary or a diff.

---

## T5 — Task 4/6: reachability, policy and approval probes

Full harness output: `s1a-evidence-reachability.txt`; harness source: `s1a-harness-reachability.py`.

### T5a — Every registered action, three entry paths

| Action | Default CLI planner | Model planner (strict, no fallback) | Programmatic engine (permissive policy) | External oracle |
|---|---|---|---|---|
| `filesystem.read/read` | YES | ACCEPTED | completed | (content in snapshot only) |
| `filesystem.read/list` | YES | ACCEPTED | completed | (entries in snapshot only) |
| `filesystem.search/search` | **NO** (never emitted) | ACCEPTED | completed | matching files on disk: `notes.txt`, `sub/nested.txt` |
| `filesystem.write/write` | **NO** (never emitted; scope denied) | ACCEPTED (registry overrides to `write_verified`) | completed | `out.txt` exists, 5 bytes, content `hello` |
| `filesystem.append/append` | **NO** (never emitted; scope denied) | ACCEPTED (registry overrides to `append_verified`) | completed | `notes.txt` grew to 26 bytes |
| `git.log/log` | YES | ACCEPTED | completed | sandbox is a real git repo |
| `git.log/branches` | YES | ACCEPTED | completed | sandbox is a real git repo |
| `http.get/get` | **NO** (denied: no `url` boundary) | ACCEPTED | reached the transport, failed at TLS (sandbox egress blocked) | no response body |

Model-path note (source + local): `PlanSchema` accepts **only** `non_empty` and `schema_keys` from a model; the mutation policies are rejected at schema level and then supplied by the registry's `default_verification` (ADR-060 D4) — the accepted step shows `verification=write_verified`. So the model path can propose a mutation; the default policy still denies it, and the approval gate stands between the plan and the effect (T5c).

### T5b — Adding the scope is not enough (default risk gate)

```python
policy = ResourcePolicy(allowed_scopes={"filesystem:read", "filesystem:write"},
                        boundaries={"filesystem:path": RelativePathBoundary()})
# risk_deny / risk_approve left at their defaults
```

```text
scope added, defaults kept -> goal: active | task: failed | error: risk level 'high' denied by policy
file exists: False
```

Default `ResourcePolicy` is `risk_deny={"high"}` and `risk_approve={"medium"}` (`arion/orchestration/authz.py:285-286`); `filesystem.write`/`append` are `risk="high"`. Authorizing a write therefore requires changing **two** policy dimensions, in Python.

### T5c — Approval gate (positive safety control, and the write path after approval)

```text
=== approval gate probe (write, risk_approve=high, PendingApprovalHandler) ===
goal_status: blocked
task_status: awaiting_approval
file_created_before_approval: False
goal_status_after_approval: completed
file_created_after_approval: True
file_content: x
```

The gate is real: nothing is written before approval, and after `resolve_approval_request(..., APPROVED)` the same goal completes and the file appears. This is the only path by which Arion has ever changed a file in this investigation.

---

## T6 — Task 8: CLI facts, exit codes, diagnostics

```text
$ python3 -m arion.interfaces.cli run --help
usage: arion run [-h] [--db DB] [--source SOURCE] goal
  goal          the goal description, e.g. 'summarize this repository'
  options: -h, --help; --db DB (default: ./arion_data/arion.db); --source SOURCE
```

- `run` accepts **only** `--db` and `--source`. No `--sandbox`, `--model`, `--allow-write`, `--allow-url`, `--json`.
- `--json` exists only on the `memory` subcommand family (`cli.py:75`).
- 14 top-level commands / 78 parser nodes / 8 actions.

```text
$ python3 -m arion.interfaces.cli --db …/work3/intents.db status task_nope
task task_nope not found
EXIT:0

$ python3 -m arion.interfaces.cli --db …/work3/intents.db events --task task_nope
(no output)
EXIT:0

$ python3 -m arion.interfaces.cli --db …/work3/intents.db goals show goal_nope
EXIT:1                                   (fail-closed, inconsistent with the two above)

$ python3 -m arion.interfaces.cli --db /tmp/a9_s1a/nodir2/x.db tasks
Traceback (most recent call last):
  …
  File "…/arion/state/store.py", line 368, in __init__
    self._conn = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
sqlite3.OperationalError: unable to open database file
EXIT:1                                   (raw traceback; no actionable message)
```

- Exit code on a FAILED task: `0` (N02, N09–N11, N20–N22). `_dispatch_command` returns `1` only when `goal.status_value == "failed"` (`cli.py:385-387`); every failure observed left the goal `active`.
