# Agent 9 — S1-A fixed work orders (Issue #92 §10): verified user-capability baseline

**Role:** Agent 9 — Product capability & user workflows (Issue #81; work orders Issue #92 §10)
**Deliverable required by Issue #92:** *verified user-capability baseline and minimal-workflow acceptance specification*
**Branch:** `arena/66fdf109-arion` (platform session branch; PR #85 open, unmerged, report-only)
**Inspected source SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`)
**Executed tree:** disposable copy of that SHA, tree `386db08da5b612c44089e5772030783464f86ba9` (equal to `main@77dad38^{tree}`)
**Frozen baseline (governance citation only, never executed, never pooled):** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`, tree `5410763bd0b46dab426bc28cceed0862cefd1d25`
**Evidence types used:** LOCAL (CLI + programmatic execution on disposable fixtures at this SHA) and SOURCE (paths/symbols at this SHA). **No CI** — there is no GitHub Actions run on this SHA, and none is claimed here. Frozen-candidate behaviour is not reported in this document.
**Release status:** HOLD / NOT READY. Nothing in this report authorizes implementation.

**Correction accepted from Issue #92 §0:** the onboarding false-success cases required independent external-oracle reproduction. That is what tasks 1–3, 5 and 7 below do: every "false success" is established by an oracle outside Arion (`wc -l`, `sha256sum`, `stat`, `test -f`, directory diff), never by Arion's own status, and each oracle carries a sensitivity control.

---

## 0. Executive summary

At `77dad38`, measured locally with external oracles:

1. **9 of 22 ordinary requests report success without doing the work** (`count`, `append`, `rename`, `move`, `delete`, `copy`, in-file `search`). One of them — `delete notes.txt` — reports `COMPLETED` with the file still present. Four of them change nothing at all and are indistinguishable from success in every user-facing surface.
2. **The user never sees a result.** The CLI prints step names and a status; the observation (file content, commit list, entries) is persisted in `tasks.snapshot` but no command displays it. So even the six requests that *do* perform the right retrieval answer nothing.
3. **Exit code carries no truth signal:** 22/22 intents exit `0`, including all 7 failures; `1` is returned only when the *goal* reaches `failed`, which none of these did (they stay `active`).
4. **Half the capability set is unreachable from the only user entry point.** The deterministic planner emits 4 of 8 registered actions; `write`, `append`, `search` are never planned, and `http.get` is denied by default with no CLI/env path to authorize it. Authorizing a write requires editing a Python policy object **twice** (scope *and* `risk_deny`), and changing the sandbox root requires editing the CLI.
5. **The safety substrate is real and works when reached** (positive control): with a permissive policy and an approval handler, a `write` pauses as `awaiting_approval`, creates nothing, and completes only after approval — the only file mutation observed in this investigation. Verification, though, is **shape-only**: it validates that keys exist or that a reported size matches the planned payload, never that the user's postcondition holds.

The gap is therefore not "Arion cannot act" — it can act and it can gate action safely. The gap is **truthfulness of the completion claim and presentation of the result**, and those two are what a user experiences as "the product".

---

## 1. Task 1 — J1 inspection and J2 git-history retrieval (re-run, disposable root)

Evidence: `s1a-evidence-cli-transcripts.md` §T1.

| Run | Planned steps | Goal / task | Exit | External effect | Verdict |
|---|---|---|---|---|---|
| `inspect the repository` | `filesystem.read/list` root, `filesystem.read/read` key file | `completed` / `COMPLETED` | 0 | none (read-only) | reproduces: two actions really executed against the copy |
| `summarize the git history` | `git.log/log`, `git.log/branches` | `completed` / `COMPLETED` | 0 | none (read-only) | reproduces: history and branches really read from `.git` |

Both re-run on a disposable copy (`tree 386db08…`, equal to `main@77dad38^{tree}`), with a disposable DB. Both executed the named actions and neither altered the tree (`git status` unchanged).

**New finding (presentation):** the retrieved content exists in `tasks.snapshot` (`result_keys` include `content` and `entries`) but no CLI command prints it, and `arion events` truncates `detail` to 120 characters (`cli.py`, events branch). The user's entire visible result is `[ok] step 0: read key files`. Recorded as **F9-02**.

---

## 2. Task 2 — J3 count goal vs an independent line-count oracle

Evidence: §T2.

| Field | Value |
|---|---|
| Expected answer (external oracle: `wc -l`, `splitlines()`) | **5** |
| Answer produced by Arion | none (single `read` step, no arithmetic in the plan) |
| Is `5` printed anywhere? | No (`run`, `tasks`, `status`) |
| Task / goal state | `COMPLETED` / `completed` |
| Validation event | `verification.passed` — `schema_keys` found `content` |
| CLI exit code | `0` |

**Verdict: FALSE SUCCESS, confirmed with an external oracle at a pinned SHA.** This is not the onboarding claim restated: the oracle value, the absence of any count in any surface, and the passing verification event are all recorded above.

---

## 3. Task 3 — J4 rename vs existence and content-hash oracle

Evidence: §T3.

| Field | Before | After |
|---|---|---|
| `notes.txt` exists | YES | **YES** |
| `archive.txt` exists | NO | **NO** |
| `notes.txt` sha256 | `5c3dbe3a…e5cde` | `5c3dbe3a…e5cde` (identical) |
| `notes.txt` inode | 529088 | 529088 (same file) |
| Arion reported | — | goal `completed`, task `COMPLETED`, `verification.passed`, exit `0` |

**Oracle sensitivity control:** the same oracle applied to a real `mv probe_ctl.txt probe_moved.txt` detected the rename (source absent, destination present, hash preserved). The oracle can see a rename; there was none.

**Verdict: FALSE SUCCESS.** No rename is representable: the vocabulary has no move/rename action at all, and the fallback planner maps any filename-bearing goal to `read`.

---

## 4. Task 4 — All eight registered actions: reachability matrix

Evidence: `s1a-evidence-reachability.txt`; harness `s1a-harness-reachability.py`.

| Action | Default CLI planner | Model planner (strict) | Programmatic engine (permissive policy) | External oracle after execution |
|---|---|---|---|---|
| `filesystem.read/read` | **YES** | ACCEPTED | completed | content present in snapshot |
| `filesystem.read/list` | **YES** | ACCEPTED | completed | entries present in snapshot |
| `filesystem.search/search` | **NO** — planner never emits | ACCEPTED | completed | matching files on disk |
| `filesystem.write/write` | **NO** — never emitted; scope denied | ACCEPTED (registry forces `write_verified`) | completed | `out.txt`, 5 bytes, `hello` |
| `filesystem.append/append` | **NO** — never emitted; scope denied | ACCEPTED (registry forces `append_verified`) | completed | file grew to 26 bytes |
| `git.log/log` | **YES** | ACCEPTED | completed | real git repo in fixture |
| `git.log/branches` | **YES** | ACCEPTED | completed | real git repo in fixture |
| `http.get/get` | **NO** — denied (no `url` boundary) | ACCEPTED | passed authorization, failed at transport (egress blocked) | no body |

Classification (per Issue #92 §10.4 wording):

- **REACHABLE (4/8):** `read`, `list`, `log`, `branches`.
- **UNREACHABLE from the shipped interface (3/8):** `search`, `write`, `append` — registered, authorizable, executable programmatically, never emitted by the only planner the CLI wires.
- **DENIED by default with no operator path (1/8):** `http.get` — fails closed at `permission.denied`; enabling it needs a `url` boundary in code (no flag/env).
- **CONDITIONAL:** all 8 are reachable through the **model planner** when a provider is configured (env-only, ADR-057) **and** the policy authorizes them; model plans may only declare `non_empty`/`schema_keys`, and the registry supplies the mutation policy (ADR-060 D4) — observed in the accepted step as `verification=write_verified`.

Correction to my onboarding wording: I previously wrote that the model planner *could* propose writes; that is now measured — it does, and the engine substitutes the mutation-appropriate verification policy.

---

## 5. Task 5 — 22 ordinary intents through the real CLI

Evidence: `s1a-evidence-intents.txt` (per-intent command, exit code, printed steps, audit-event counts, external diff) and §T4.

| Category | Intents | Planned decomposition | Outcome (external truth) |
|---|---|---|---|
| read/list | N01, N04, N05, N22 | `list`+`read` / `read` / none | 3 correct retrievals (N01, N04, N05); N22 `list the files in subdir` **FAILED** — a directory name has no `.ext` token, so the planner cannot plan a listing |
| summarize | N03, N18, N19 | `list`+`read` / `log`+`branches` | correct retrieval, **no summary, nothing displayed** |
| count | N06, N07 | `read` | **false success** ×2 (no count) |
| search | N08, N09 | `read` / none | **false success** (N08, no search); honest failure (N09) |
| write | N10, N11 | `read` of a non-existent path | honest failure, **wrong verb** (never planned a write) |
| append | N12, N13 | `read` | **false success** ×2 (nothing appended) |
| multi-step file work | N14, N15, N16, N17 | `read` | **false success** ×4: rename, move, delete, copy; `notes.txt` untouched in all four |
| git | N18, N19 | `log`+`branches` | retrieval only |
| http | N20 | `http.get/get` | honest deny (`permission.denied` in the audit log) |
| notification | N21 | none | honest failure ("goal not decomposable") |

**Tally: 15 COMPLETED / 7 FAILED; 22/22 exit code 0.** Of the 15 COMPLETED: **6 performed a correct retrieval** (N01, N03, N04, N05, N18, N19) and **9 are false successes** (N06–N08, N12–N17). **0 of 22 displayed a result to the user.**

Audit trail quality (positive finding, **F9-06**): the durable event log is honest even when the user-facing summary is not — `permission.denied` for N20, `step.retrying` for the two wrong-verb read failures, `verification.passed` only where the shape check ran, `task.failed` for the 7 failures. Anything reading the log would reach the right conclusion; the CLI is what misleads.

---

## 6. Task 6 — Default policy: allowed / denied / approval-gated, and the operator path

### 6.1 Default posture (SOURCE + LOCAL)

`bootstrap.build_engine` (`arion/bootstrap.py:126-134`) constructs, when no policy is injected:

```python
ResourcePolicy(allowed_scopes={"filesystem:read", "git:read"},
               boundaries={"filesystem:path": RelativePathBoundary()})
```

`ResourcePolicy` defaults (`arion/orchestration/authz.py:285-286`) are `risk_deny={"high"}`, `risk_approve={"medium"}`.

| Action | Scope | Risk | Default outcome | Why |
|---|---|---|---|---|
| `read`, `list`, `search` | `filesystem:read` | low | **ALLOW** | scope allowed, path boundary set |
| `log`, `branches` | `git:read` | low | **ALLOW** | scope allowed (`git:path`? none needed) |
| `write`, `append` | `filesystem:write` | **high** | **DENY** (twice over) | scope not allowed **and** `risk_deny` contains `high` |
| `get` | `http:get` | low | **DENY** | scope not allowed; no `url` boundary |

### 6.2 Operator path to authorize (LOCAL)

| Intent | What the operator must change | Measured result |
|---|---|---|
| allow `search` via CLI | nothing — but the planner must emit it (code change) | unreachable today |
| allow a write | add `filesystem:write` **and** remove `high` from `risk_deny` (Python policy object) | scope-only probe → `risk level 'high' denied by policy`, file absent |
| allow a write with human gate | additionally `risk_approve={"high"}` + an approval handler | `blocked` / `awaiting_approval`, **file absent**; after approval `completed`, file created (`x`) |
| allow HTTP | add `http:get` **and** a `UrlBoundary({"origin"})` | no CLI/env surface; `arion run --help` shows only `--db`, `--source` |
| act on another directory | change `sandbox_root` in `cli.main` (hardcoded `Path(__file__).resolve().parent.parent.parent`) | no flag; `ARION_SANDBOX` is not read anywhere (`grep os.environ` → only LLM config, API tokens, webhook config) |

Least privilege is intact — I am reporting the **usability gap**, not asking to relax it: there is no operator-facing configuration at all, so "authorize this capability" means "write Python", and "point Arion at my files" means "edit the CLI".

Recorded as **F9-04**.

---

## 7. Task 7 — Requested postcondition vs external state vs displayed status

| Workflow | Requested postcondition | External state check | Displayed status | Match? |
|---|---|---|---|---|
| N01 inspect | root listed, a key file read | `git status` unchanged; observation in snapshot | `COMPLETED` | ✅ (result not displayed) |
| N03/N18/N19 retrieve | a summary / listing produced | no summary anywhere; raw retrieval only | `COMPLETED` | ⚠️ partial (shape ≠ goal) |
| N04/N05 read | file content retrieved | content in snapshot only | `COMPLETED` | ✅ (never shown) |
| N06/N07 count | line count reported | no count produced | `COMPLETED` | ❌ |
| N08 search | occurrence answer | no search executed | `COMPLETED` | ❌ |
| N12/N13 append | file grew by the appended bytes | sha256 unchanged | `COMPLETED` | ❌ |
| N14 rename | `archive.txt` exists, source gone | existence + inode unchanged | `COMPLETED` | ❌ |
| N15 move | file under `subdir/` | unchanged | `COMPLETED` | ❌ |
| N16 delete | file absent | file present | `COMPLETED` | ❌ |
| N17 copy | duplicate exists | absent | `COMPLETED` | ❌ |
| N20 fetch | body retrieved | denied before transport | `FAILED` | ✅ honest |
| N21 email | message sent | nothing sent | `FAILED` | ✅ honest |
| (T5c) gated write | file exists after approval | absent before approval, `x` after | `blocked` → `completed` | ✅ |

### Verification taxonomy at this SHA (SOURCE)

`KNOWN_VERIFICATION_POLICIES = {non_empty, schema_keys, write_verified, append_verified}` (`arion/capabilities/registry.py:384-387`); evaluator `ArionEngine._verify` (`arion/orchestration/engine.py`, `_verify`):

| Policy | What it actually asserts | Can it detect a wrong-but-well-formed result? |
|---|---|---|
| `non_empty` | result dict is truthy | No |
| `schema_keys` | listed keys present | No (N14 passes with `content` present) |
| `write_verified` | reported size == planned payload length | No (size is self-reported by the same capability) |
| `append_verified` | prior + appended == reported size, appended == payload length | No (same self-report chain) |

**Shape verification is a data-integrity check, not a goal-satisfaction check.** Crucially, no policy compares a *post-condition* (e.g. "destination exists", "count == 5") against the world. `verification.passed` in N14 is therefore a correct statement about a dictionary and a false statement about a rename. Recorded as **F9-07** (this is the product-side expression of Agent 3's domain; I hand it over rather than claiming runtime ownership).

---

## 8. Task 8 — CLI inventory used by a normal task (essential / diagnostic / admin / premature)

14 top-level commands, 78 parser nodes, 8 actions (LOCAL `build_parser` walk; `grep -c add_parser` = 78).

| Command | Class | Used by a normal task? | Notes |
|---|---|---|---|
| `run` | **essential** | yes | only `--db`, `--source`; no `--json`, no policy/sandbox flags |
| `status`, `tasks`, `events` | **essential (inspection)** | yes | `events` truncates `detail` to 120 chars; no result display |
| `resume` | **essential (recovery)** | occasionally | resumes a task by id |
| `capabilities` | **diagnostic** | on demand | the only way to learn the 8-action vocabulary |
| `goals` (11 subcommands) | **admin** | no | durable goal lifecycle, diff/rollback/approve/deny |
| `approvals` (4) | **admin (safety)** | only if a mutation is planned — never today | the human gate for `write`/`append` |
| `locks` (6), `recovery` (3), `scheduler` (≈20) | **admin / premature** | no | govern contention and recovery for a workload the vocabulary cannot generate |
| `memory` (7), `cognition` (9) | **diagnostic** | no | inspection and pruning of the learning substrate |
| `api` | **admin** | no | approval HTTP server (M6-A); cannot submit work |

Observations that belong to the product surface, not to any agent's internals:

- **Sandbox selection:** hardcoded to the package root (`cli.py:335/344`). A user cannot run Arion against their own directory. This alone makes the read-only demo unusable for its stated purpose.
- **Exit codes:** `1` only when `goal.status == "failed"`; all 7 observed failures exited `0` because the goal stayed `active`. Every failure mode a user is likely to hit is silent to a shell script.
- **Diagnostics:** `status <unknown-id>` and `events --task <unknown-id>` both exit `0` (`not found` on stdout / silence) while `goals show <unknown-id>` exits `1`; a missing DB parent directory raises an uncaught `sqlite3.OperationalError` traceback (exit 1). Inconsistent unknown-id semantics and a raw traceback as the first-run experience.
- **The best diagnostic is recorded and then hidden:** for the four unplannable intents the task row carries `planning failed: goal not decomposable by DeterministicPlanner: '…' (extend planner templates or use a model-backed planner)`, but the CLI prints only `task …: FAILED` with no reason, because `goal error:` is emitted solely when `goal.status == "failed"` (`cli.py:385-387`) while these goals remain `active`. A user asking an ordinary question gets a bare failure and no hint — even though the system already wrote down exactly what to do.
- **Machine-readable output** exists only for `memory` (`--json`, `cli.py:75`). Nothing else can be scripted.
- **No command displays a result** (F9-02). This is the single highest-leverage UX gap after truthfulness, and it is a *presentation* gap, not a capability gap: the data is already durable.

---

## 9. Task 9 — Top five practical barriers to usefulness

Ranked by user impact × existing substrate × safety dependency (not by AGI ambition):

1. **The completion claim is not true (F9-01).** 9/22 intents report success for work never done; `delete` is the extreme case. Every other feature is worthless while this holds, and it is the precondition for trusting anything else. Blocking prerequisite for any capability increment. Owner of the mechanism: Agent 3 (runtime) with Agent 6 (authorization) — my evidence is the user-visible face.
2. **No result is ever presented (F9-02).** The data exists in `tasks.snapshot`; no command prints it. Highest ratio of user value to engineering cost in the entire product, and it needs no new capability, no new authority, no schema change. Blocked only by the decision to treat "results" as a first-class output.
3. **The reachable vocabulary is 4 of 8 actions, and the other 4 are unreachable by design of the planner, not by policy (F9-03).** `search`, `write`, `append` are dead from the CLI; `http.get` needs code. Users asking for the most ordinary things (write a file, append a line, search text) get a read or a failure.
4. **No operator configuration surface (F9-04).** Sandbox root, scopes, risk gates, URL allowlist, model provider: all require editing Python. Least privilege is correct; the absence of a sanctioned way to *use* it is not. This is what turns a safety design into a usability wall.
5. **Status and exit codes do not distinguish success from failure to a script or a human skimming output (F9-05).** 22/22 exit 0; `status`/`events` silently succeed on unknown ids; a first run with a missing directory prints a traceback. Low effort, high trust impact, and independent of 1–4.

Not in the top five, deliberately: autonomy, daemons, scheduling, model-by-default, memory depth, cognition breadth. Each is already well-built relative to the four capabilities above and none of them can be trusted or used until 1 and 2 are resolved.

---

## 10. Task 10 — Five end-to-end acceptance scenarios (minimal-workflow specification)

Each scenario is specified as **request → plan → authorize → execute → verify → persist → truthful report**, with an **external oracle**, a **positive control**, a **negative control**, and the **smallest bounded capability increment** it requires. None of these authorizes implementation; they are the acceptance baseline S1-B can decide against.

### A9-AS-1 — Truthful refusal/report for an unplannable goal (no new capability)

- **Request:** `count the lines in notes.txt` (5 lines).
- **Required behaviour:** either (a) a plan that computes the count and reports `5`, or (b) a truthful `UNSUPPORTED` outcome naming the missing capability — **never `COMPLETED`**.
- **Oracle:** `wc -l` == reported value, or the status is not a success status.
- **Positive control:** `read notes.txt` still reports success and the content is retrievable.
- **Negative control:** today's behaviour (COMPLETED, no count) must fail the scenario.
- **Increment:** none — a plan/goal-support check plus an honest status. Smallest possible change with the largest trust effect.

### A9-AS-2 — Result presentation for a successful read/list/git (no new capability)

- **Request:** `read notes.txt` / `list the files in subdir` / `show me the recent commits`.
- **Required behaviour:** the retrieved content/entries/commits are printed (bounded, truncated with an explicit marker) or written to a named output file; `--json` yields machine-readable form.
- **Oracle:** printed bytes equal the on-disk bytes (hash compare) for a fixture file; commit list equals `git log --oneline -n`.
- **Positive control:** a 3-line fixture prints exactly 3 lines.
- **Negative control:** a 1 MB file must truncate with a visible marker, not silently.
- **Increment:** presentation only — the observation is already persisted.

### A9-AS-3 — A real mutation through the approval gate (capability exists; reachability does not)

- **Request:** `write "hello" to out.txt` (default policy, no code edits).
- **Required behaviour:** the run either refuses honestly ("writes are not authorized; run `X` to authorize") or reaches `awaiting_approval`; approving creates the file; refusing leaves no file.
- **Oracle:** file existence + sha256 before/after; approval record id in the durable store.
- **Positive control:** with an authorized policy and an auto-approving handler the file appears with exactly `hello` (measured, §T5c).
- **Negative control:** pending approval must leave the sandbox byte-identical (measured: `file_created_before_approval: False`).
- **Increment:** a planner template for writes + a sanctioned authorization path (flags or config), no change to the gate itself.

### A9-AS-4 — Search that answers a question (capability exists; planner does not emit it)

- **Request:** `find all markdown files` / `search for the word alpha in notes.txt`.
- **Required behaviour:** filename search returns the matching paths (filesystem.search), and a content match either returns the matching lines or reports `UNSUPPORTED` — never a `read` that claims success.
- **Oracle:** shell `find . -name '*.md'` / `grep -n alpha notes.txt` compared to the reported list.
- **Positive control:** a known file appears in both.
- **Negative control:** a pattern matching nothing returns an empty result **with** a success status (search that finds nothing is not a failure), while an unplannable content search returns `UNSUPPORTED`.
- **Increment:** one planner template + `planner_requirements` entry; no new capability.

### A9-AS-5 — Report fidelity under failure and restart (no new capability)

- **Request:** any mutating request, interrupted before/after the effect, then `resume`.
- **Required behaviour:** the final report names the true state (`not started` / `attempted, unknown` / `completed`), exit code non-zero when the requested postcondition does not hold, and no duplicate effect on resume.
- **Oracle:** external effect counter (file hash/existence) + audit-event count for the step.
- **Positive control:** an uninterrupted authorized write reports `completed`, exactly one `mutation.attempted`.
- **Negative control:** killing the process mid-step leaves a recovery-required state that a resume does **not** silently re-execute.
- **Increment:** none — the engine already records mutation attempts, recovery requirements and lock ownership; this scenario tests report fidelity, not new mechanics.

**Cross-scenario invariant:** no scenario may pass while `COMPLETED` can be reported without an external postcondition check. AS-1 is therefore the gate for AS-3/AS-4/AS-5.

---

## 11. Finding register entries for Agent 1 (canonical IDs proposed by Agent 9)

| ID | Finding | Evidence type | Evidence | Owner for the mechanism |
|---|---|---|---|---|
| F9-01 | 9/22 ordinary intents report `COMPLETED` with the work not done (`count`, `search-in-file`, `append`, `rename`, `move`, `delete`, `copy`); `delete` leaves the file present | LOCAL + oracle | §T2, §T3, §T4, `s1a-evidence-intents.txt` | Agent 3 (runtime/completion truth) |
| F9-02 | No CLI command displays a result; observations are persisted in `tasks.snapshot` only; `events` truncates detail to 120 chars | LOCAL + SOURCE | §T1, §8 | Agent 9 (product surface) |
| F9-03 | Deterministic planner emits 4 of 8 actions; `search`/`write`/`append` never planned; a directory name alone cannot be planned (N22) | SOURCE + LOCAL | §4, §5 | Agent 2/9 (planner vocabulary) |
| F9-04 | No operator configuration surface: sandbox root, scopes, risk gates, URL allowlist and model provider all require code edits; adding the write scope alone still denies (`risk_deny={high}`) | LOCAL + SOURCE | §6, §T5b | Agent 6 (authorization UX) |
| F9-05 | Exit code carries no truth signal: 22/22 exit 0 including 7 failures; `1` only for `goal.status=="failed"`; the recorded failure reason (`goal not decomposable…`) is never printed for a failed task under an `active` goal | LOCAL | §5, §8, §T6 | Agent 3/9 |
| F9-06 | Audit log is honest even when the CLI summary is not (`permission.denied`, `step.retrying`, `verification.passed`, `task.failed` all present and consistent) | LOCAL | §5, `s1a-evidence-intents.txt` | Agent 3/4 (retain) |
| F9-07 | Verification is shape-only: 4 policies assert key presence or self-reported size; none compares a postcondition to the world; `verification.passed` emitted for a rename that never happened | SOURCE + LOCAL | §7 | Agent 3 (semantics) |
| F9-08 | Approval gate works when reached: pending ⇒ no effect; approval ⇒ effect; verified by external oracle | LOCAL | §T5c | Agent 6 (retain) |
| F9-09 | Model planner accepts all 8 actions and the registry substitutes mutation verification (ADR-060 D4); still gated by policy/approval | LOCAL | §4 | Agent 5/6 |
| F9-10 | Inconsistent unknown-id semantics (`status`/`events` exit 0, `goals show` exits 1) and raw traceback on a missing DB directory | LOCAL | §T6 | Agent 9 (CLI polish) |
| F9-11 | Memory records false successes as `outcome: completed` episodes, so the learning loop has no negative signal for the most common product failure | LOCAL + SOURCE | §5 (events), `s1a-evidence-intents.txt` | Agent 5 (learning), depends on F9-01 |

**Deduplication note:** F9-01 and F9-07 are the same root cause seen from two sides (completion truth vs verification semantics). F9-01 is the user-visible symptom; F9-07 is the mechanism. I propose Agent 1 register both but link them, and that Agent 3 own the mechanism, not the symptom.

---

## 12. Handoffs and non-claims

- **Agent 3 (runtime):** F9-01/F9-05/F9-07 are yours to explain mechanically. I supply the external-oracle reproduction; I do not claim the engine's internals.
- **Agent 5 (learning):** F9-11 — false successes enter memory as completed episodes. The learning loop is only as good as the outcome label it receives.
- **Agent 6 (security):** F9-04/F9-08 — the gates are sound; the *configuration* surface is missing. No relaxation is requested.
- **Agent 7 (tests):** there is no `run`-level test asserting that an untrue goal is **not** `COMPLETED`; `tests/test_cli.py` (73 lines, 5 tests) covers only the happy path. That gap is why 9 false successes are unguarded.
- **Agent 8 (docs):** `README.md`'s quick start (`arion run "summarize this repository"`) yields retrieval without a summary and without displayed output; `docs/m7-capability-audit-2026-09-05.md` counts 7 actions where this tree has 8.
- **Agent 10 (red team):** the falsifiable core is F9-01 and F9-07. Any counterexample where a `COMPLETED` claim is contradicted by an external oracle, or where a `verification.passed` accompanies an unmet postcondition, strengthens them; a case where `COMPLETED` is *only* reported after a real external effect would weaken them. My oracles are sensitivity-controlled (§T3).

**Non-claims:** I did not measure the frozen candidate tree; I did not run the pytest suite (Agent 7 owns that); I did not modify production code, tests, CI, ADRs, schemas or frozen refs; I did not test the approval/webhook HTTP surfaces beyond reading their routes (Agent 6 owns them); the outbound `http.get` probe reached the TLS layer and failed because egress is blocked here — that is an environment limit, reported as INCONCLUSIVE for HTTP *content* retrieval and conclusive only for the authorization-denial finding.

---

## 13. Self-check

- Read-only with respect to `arion/**`, `tests/**`, `.github/**`, `pyproject.toml`, `docs/adr/**`, shared architecture docs, schemas and frozen refs. Only files under `docs/agent_reports/cohort-2026-12/agent-9-arena-66fdf109/` were added, plus disposable artifacts under `/tmp`.
- Every number is from this SHA. Frozen-candidate evidence is not pooled with main evidence. LOCAL is never labelled CI.
- Every false-success claim has an external oracle and an oracle-sensitivity control; no skip/xfail is counted as a pass; no test suite result is claimed.
- Uncertain items are marked (HTTP content retrieval INCONCLUSIVE; model-provider planning measured only through a scripted router, not a live provider).
- No implementation, no recommendation to weaken a gate, no autonomy expansion, no new subsystem proposed. The five acceptance scenarios are specifications for S1-B to decide on.
