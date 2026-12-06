# Fresh-06 — Subprocess coverage and harness-integrity inventory (Issue #77 follow-on)

## 1. Identity, assignment and boundaries

| Field | Value |
|---|---|
| Fresh-Agent ID | **Fresh-06** (PR #65). A new Fresh identity: **not** Agent 6, no production-write authority (Issue #77 §2, §7). |
| Assignment | Issue #77 §4 "Fresh-06 — Subprocess coverage and harness-integrity inventory" + the individual assignment comment on PR #65 (2026-12-06T04:46:57Z). |
| Owners I coordinate with | **Agent 29** (test-harness integrity, PR #59) and **Agent 27** (CI, PR #38). |
| Overlap boundary | I read their published reports/manifests and wrote **nothing** of theirs. Not touched: Agent 29's `tests/harness/*` (exists only on PR #59), `tests/conftest.py`, shared fixtures, shared gate modules, `scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py`, `pyproject.toml`, `.github/**`, ADRs, any other agent's branch. **No probes were added to the repository**: the assignment allows uniquely owned probes "where approved", and no approval exists yet — §10 lists them for approval. |
| Coordination status | Asynchronous only. Direct issue comments are permission-blocked for this integration (exact error recorded in the PR #65 conversation), so coordination happens through this report and PR conversation. I do **not** claim Agent 29's or Agent 27's agreement with anything here. |
| Report type | Read-only inventory + evidence. **Not** a release judgement, **not** a candidate validation. |

## 2. Source snapshot

| Item | Value |
|---|---|
| **Tested source SHA** | `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`) — **baseline / interim / non-canonical** |
| Canonical candidate ref | `candidate/reliability-2026-12-05` → **404 Not Found** (re-fetched 2026-12-06T05:12:45Z; no branch matching `candidate`/`canonical`/`reliab` exists) |
| Coordination branch tip | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` |
| Agent 29 report source | PR #59 head `16a0095597e82d124e0eb44505342269396c5737` (read: `agent-29-test-harness-integrity.md`, `evidence/agent-29-harness-audit-matrix.md`, `agent-29/round2-subprocess-gate-register.md`, `agent-29-round4-f10-child-attestation.md`) |
| Agent 27 manifest source | PR #38 head `d635a517c8ec38233027859b257fa7b59c26a0f7` (read: `scripts/ci_run_focused_suites.py`) |
| Agent 6 candidate port (static read only) | PR #62 head `5c505a413de867d485a53ad8d66da5bd097cb9c2` — **not canonical, not executed** (§8) |
| Report branch | `arena/c68b5f0a-arion` (fixed session branch) |
| Report commit | recorded in the PR #65 description after push |
| Environment | CPython 3.11.2 (GCC 12.2.0), Linux x86_64; pytest 9.2.0 installed to `/tmp/fresh06/pylib` with `pip install --target` (not into the repo, not into system site-packages); `arion` **not** pip-installed here |
| CI | **none** — no workflow on any branch, `gh run list` empty. Nothing in this report is CI evidence. |

## 3. Interim blocker note (required by Issue #77 §5)

**Blocked:** candidate-specific validation. Agent 1 has not published a canonical remote branch or immutable SHA, and
`candidate/reliability-2026-12-05` does not exist. Therefore the following are **NOT RUN**: re-running this inventory's controls on
the candidate; verifying child-tree attestation on the candidate; confirming F10's attestation on the candidate; executing the
mutation-crash suites.

**Proceeding:** the read-only specification/inventory portion, on `main`, labelled baseline/interim/non-canonical. §8 adds a
*static, non-executed* reading of PR #62 head so the coordinator can see which findings are likely to persist.

## 4. Method

1. Static scan of `tests/**` and `scripts/**` on `main` for every child-process mechanism (commands and counts:
   `docs/coordination/agent-evidence/fresh-agent-06/static-scan-commands.md`).
2. Python `ast` scan to enumerate every test function that spawns a child directly or through a file-local helper
   (54 tests / 19 files → `inventory-spawning-tests-main-77dad38.tsv`).
3. Per-suite reading of each spawn helper, each spawning test, and all three worker scripts, classified on four axes:
   **tree pinning**, **attestation of `arion.__file__`**, **setup/import-failure outcome**, **crash/effect marker**.
4. Disposable-copy controls on `main` for the two defects that static reading could not settle
   (`controls-and-experiments.md`).
5. Blob-identity comparison of the 24 relevant files between `main` and PR #62 head (§8) — no execution.

## 5. Inventory — every subprocess-based test on `main` beyond the F10 path

Totals: **19 files, 54 tests** spawn ≥1 child. **0 of 54** report the child's `arion.__file__`; **0 of 54** compare the child's
tree with an expected tree (`grep -rn "arion\.__file__" . --include=*.py` → exit 1, no matches). Production `arion/` spawns
nothing (5 prose mentions only); there is no `os.fork`, `multiprocessing`, `os.system`, `os.popen` or asyncio subprocess anywhere.

| # | Suite (`tests/…`) | Tests | Child | Tree pinning (not attestation) | Attests `arion.__file__` | Child setup/import failure → | Crash / effect marker | rc assert / stderr | Verdict |
|---:|---|---:|---|---|---|---|---|---|---|
| 1 | `test_scheduler_restart.py` | 1 | `scripts/_scheduler_restart_worker.py` (`crash-running`) | worker inserts its own repo root | **NO** | **FAIL-HARD** via durable state (lock row + RUNNING row asserted; an import failure leaves neither) | **none printed**; durable lock + RUNNING row + `mutation.succeeded` count | `==1` **with** message (stdout tail) / captured | fail-hard, unattested, doc drift (SHI-05) |
| 2 | `test_multi_process_scheduler.py` | 5 | `_scheduler_multi_worker.py` | worker `__file__` | **NO** | **FAIL-HARD**: `_run` asserts rc 0 then parses JSON; the 2 `Popen` crash tests parse a JSON line *before* the rc assert | JSON line printed before `os._exit(1)`; durable rows | `==0` w/ msg; `==1` **no msg** ×2 / 2 `Popen` sites capture **no** stderr | fail-hard, weak diagnostics |
| 3 | `test_reservation_cross_process.py` | 7 | `_scheduler_multi_worker.py` | worker `__file__` | **NO** | **FAIL-HARD** (`_run`/`_run_parallel` rc 0 + JSON; crash test parses JSON) | JSON + durable rows | `==1` **no msg** (`:232`) / crash test pipes stderr then discards it | fail-hard, weak diagnostics |
| 4 | `test_reservation_restart.py` | 2 | `_scheduler_multi_worker.py` | worker `__file__` | **NO** | **FAIL-HARD** (JSON parse of last stdout line; empty stdout → `IndexError`) | JSON + durable lock | `==1` **no msg** ×2 / stderr piped then discarded ×2 | fail-hard, weak diagnostics |
| 5 | `test_reservation_observability.py` | 1 | `python -m arion.interfaces.cli … watch` | **none** — relies on `cwd=REPO` | **NO** | **FAIL-HARD** (rc 0 asserted, JSON parsed) | CLI JSON output | `==0` **no msg** ×2 / captured | fail-hard, import source = cwd or installed dist |
| 6 | `test_ceiling_cross_process.py` | 6 | `_scheduler_multi_worker.py` | worker `__file__` | **NO** | **FAIL-HARD** | JSON + durable rows | `==1` **no msg** (`:156`) / crash test discards stderr | fail-hard, weak diagnostics |
| 7 | `test_capacity_planning_cross_process.py` | 3 | `_scheduler_multi_worker.py` | worker `__file__` | **NO** | **FAIL-HARD** | JSON | `==0` w/ msg / shown | fail-hard |
| 8 | `test_weighted_cross_process.py` | 4 | `_scheduler_multi_worker.py` | worker `__file__` | **NO** | **FAIL-HARD** | JSON | `==0` w/ msg / shown | fail-hard |
| 9 | `test_telemetry_restart.py` | 1 | `_scheduler_multi_worker.py` | worker `__file__` | **NO** | **FAIL-HARD** (JSON parse of first stdout line) | JSON + durable `work.claimed` event | `==1` **no msg** / **no stderr capture** | fail-hard, stderr gap |
| 10 | `test_lock_fairness_subprocess.py` | 2 | `scripts/_lock_demo_worker.py` | worker `__file__` | **NO** | **HANG** for the `wait-write` children (4 unbounded `readline()` loops) | `HOLDING` / `QUEUED {json}` / `RELEASED` tokens; final JSON via bounded `_read_json` | holder rc **not asserted**; `_spawn` captures **no** stderr | **SHI-03** |
| 11 | `test_lock_waiting_subprocess.py` | 2 | `_lock_demo_worker.py` | worker `__file__` | **NO** | **FAIL-HARD** (`assert readline().strip() == "HOLDING"` fails at EOF) | `HOLDING` + final JSON | test 1: bare `a.returncode == 0`; test 2: holder terminated, rc unchecked / `_spawn` no stderr | fail-hard |
| 12 | `test_belief_invariant.py` | 1 | inline `python -c` | `sys.path.insert(0, REPO)` from test `__file__` | **NO** | **FAIL-HARD** (rc 0 with stderr as message + JSON) | JSON | `==0` w/ msg / shown | fail-hard |
| 13 | `test_goal_transition_invariant.py` | 1 | inline `python -c` | `sys.path.insert(0, REPO)` | **NO** | **FAIL-HARD** (rc 0 with stderr + durable blocker assertion) | child prints JSON but **parent never parses it**; evidence is durable goal state | `==0` w/ msg / shown | fail-hard |
| 14 | `test_plan_invariant.py` | 1 | inline `python -c` | `sys.path.insert(0, REPO)` | **NO** | **FAIL-HARD** | JSON parsed | `==0` w/ msg / shown | fail-hard |
| 15 | `test_plan_hardening.py` | 2 | inline `python -c` | `sys.path.insert(0, REPO)` | **NO** | **FAIL-HARD** | `{"rc": <cli rc>}`; `_run_rollback` parses it, async variant does not | helper `==0` w/ stderr tail; async bare `==0` (`:215`) | fail-hard |
| 16 | `test_learning_restart.py` | 5 | inline `python -c` | `sys.path.insert(0, REPO)` | **NO** | **FAIL-HARD** (`_run_helper` rc 0; `_run_helper_crash` rc 1 **then** JSON parse) | JSON printed before `os._exit(1)` | both **with** messages / shown | fail-hard |
| 17 | `test_prune_restart.py` | 6 | inline `python -c` | `sys.path.insert(0, REPO)` | **NO** | **FAIL-HARD** | JSON; `expect=` parameter (**exemplary**) | `== expect` w/ msg + stderr / shown | fail-hard (best-practice shape) |
| 18 | `test_strategy_outcome_crossprocess.py` | 3 | inline `python -c` | `sys.path.insert(0, REPO)` | **NO** | **FAIL-HARD** | JSON; `expect=` parameter | `_run` w/ msg; one bare `==0` (`:255`) / shown | fail-hard |
| 19 | `test_cli_scheduler_watch.py` | 1 | `python -m arion.interfaces.cli … watch --follow` | **none** — `cwd=REPO` | **NO** | **PASS-SHAPED** — rc never asserted, stdout never read, stderr `DEVNULL`; only `after == before` | **none read** | **no rc assert** / `DEVNULL` | **FAIL — false green (SHI-02)** |

Exact node IDs and line numbers for all 54 tests: `docs/coordination/agent-evidence/fresh-agent-06/inventory-spawning-tests-main-77dad38.tsv`.

**Boundary (not re-tested, Agent 29 owns it):** `scripts/audit_issue18_repro.py::crash_append_duplicate` (F10) — the only
subprocess in the Issue #18 probe set; child = the same script re-invoked by path, exit 86 + `crash-signal.txt` + `after_crash == "BASEA"`.

**Non-gate scripts that spawn children (8):** `scripts/demo_adr021_lock_two_process.py`, `demo_adr022_lock_wait.py`,
`demo_adr023_lock_fairness.py`, `demo_adr028_scheduler_observability.py`, `demo_adr029_reserved_capacity.py`,
`demo_adr030_capacity_planning.py`, `demo_adr031_goal_ceilings.py`, `demo_approval_queue.py`. Worker scripts (3):
`_scheduler_multi_worker.py`, `_scheduler_restart_worker.py`, `_lock_demo_worker.py`. `audit_issue18_controls.py` spawns nothing.

**In-process crash simulations (attestation N/A, setup failure = collection error):** e.g.
`test_persistence_crash_consistency.py`, `test_mutation_lock_engine.py::test_crashed_owner_reclaimable_after_expiry`,
`test_task_lifecycle_fencing.py` (3 crash tests), `test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`,
`test_scheduler_restart.py`'s six in-process "death/restart" tests. None spawns a child.

**Name-vs-mechanism mismatches (4 real):** `test_multi_process_scheduler.py::test_subprocess_dies_queued_registration_lapses_then_abandoned`
(in-process), `::test_fair_admission_across_processes_no_starvation` (threads), `test_weighted_cross_process.py::test_global_cap_exact_under_cross_process_weights`
(threads), `test_consolidation_invariant.py::test_cross_process_claim_single_row` (two connections, docstring is honest).
Also `test_capacity_planning_cross_process.py::test_planning_while_reservation_changes_and_stale_reclaim` spawns nothing.
Full list: `name-vs-mechanism-mismatches-main-77dad38.tsv`.

## 6. Findings

### SHI-01 — CONFIRMED (High): no child outside F10 attests the tree it imported
`grep -rn "arion\.__file__" . --include=*.py` on `main` returns nothing. All 54 children rely on *path pinning*
(`sys.path.insert(0, <repo from __file__>)`, or `cwd=REPO` for the two `-m` CLI children). Pinning is not attestation:
a synthetic control (`controls-and-experiments.md` §H/I/J) shows `sys.path.insert(0, A)` beats `PYTHONPATH`/`.pth` shadowing
but **loses to a meta-path finder**, which is exactly what a strict-mode editable install installs at interpreter start. The
F10 child is weaker still: run by script path, its `import arion` resolves through the installed distribution or `PYTHONPATH`,
with no pinning at all. **Verdict: PORT AS REQUIREMENT** — extends Agent 29 SG-01/RC-2 from F10 to the other 18 suites.
*Not claimed:* that any run actually imported a foreign tree. *Not run:* against an installed `arion`.

### SHI-02 — CONFIRMED (High): `test_cli_scheduler_watch.py::test_watch_follow_is_read_only` is pass-shaped on child setup failure
Lines 122–141: `Popen(..., stdout=PIPE, stderr=DEVNULL, cwd=REPO)`, `time.sleep(2.0)`, `terminate()`, `wait()`; the return code
is never asserted and stdout is never read. The only assertion is `after == before` (no mutation) — vacuously true when the
child never ran. Demonstrated on disposable copies of `main` (all in `controls-and-experiments.md`):

| | child runs | child never runs (import failure) |
|---|---|---|
| honest child | **PASS** (case A, `1 passed`, exit 0) | **PASS** (case B, `1 passed`, exit 0) |
| contract-violating child | **FAIL** (case E, exit 1) | PASS (implied) |

The same sabotage makes the sibling gate `test_reservation_observability.py::test_cli_watch_shows_reservation_kinds` fail
(case C), so the false green is specific to this gate. **Verdict: PORT AS REQUIREMENT** (assert the child's rc and read a
marker line; the fix belongs to the gate's owner, not to me).

### SHI-03 — CONFIRMED (Medium): `test_lock_fairness_subprocess.py` hangs instead of failing when a child dies before its marker
Four unbounded loops (`while b_queued is None: line = b.stdout.readline()…`, lines 77–78, 88–89, 131–132, 140–141) spin forever
at EOF. No pytest timeout is configured (`pyproject.toml` has no `timeout`; `pytest-timeout` is not a declared dev dependency).
Demonstrated: baseline `1 passed in 3.34s` (case K); with a `wait-write` child that raises before printing, the test produced
no result and was killed by an external 30 s cap, exit 124 (case L). `_read_json` (line 40) is correctly bounded; these four
loops are not. **Verdict: PORT PATCH** (bounded read helper) to the owner.

### SHI-04 — CONFIRMED (Medium): setup-failure diagnostics are weak where they matter most
Nine `returncode == 1` assertions; **7 carry no message** (`test_ceiling_cross_process.py:156`, `test_multi_process_scheduler.py:241,300`,
`test_reservation_cross_process.py:232`, `test_reservation_restart.py:154,195`, `test_telemetry_restart.py:59`). Five `Popen`
sites capture no stderr; one sends it to `DEVNULL`; four pipe it and discard it. Five `== 0` asserts carry no message. All of
these gates are nonetheless **fail-hard** because a marker or durable state is asserted first — this is a diagnosability
finding, not a false-green finding (concurs with Agent 29 SG-03/SG-04, with the quantifications above).

### SHI-05 — CONFIRMED (Low): documentation and dead-mode drift
`scripts/_scheduler_restart_worker.py` docstring (lines 14, 18) says both crash modes "Prints CRASHED on stderr"; no such
print exists (`grep -n CRASHED` → docstring only). Its `crash-queued` mode is used by no test.
`scripts/_lock_demo_worker.py::acquire-crash` simulates a crash with `os._exit(0)` (line 264) — used only by a demo; it would
be indistinguishable from success by exit code if ever promoted to a gate.

### SHI-06 — Informational: corrections to Agent 29's round-2 gate register
Recorded as discrepancies in the *register*, not in Agent 29's code: (a) the `test_cli_scheduler_watch.py` row says
"Target-execution marker: YES" — nothing in the test reads stdout (SHI-02); (b) the `test_multi_process_scheduler.py` row says
"stderr captured: YES" — its two `Popen` crash sites pipe stdout only; (c) the `test_goal_transition_invariant.py` row says
marker "YES" — the parent never parses the child's JSON. I **concur** with Agent 29's SG-02 (NOT REPRODUCED): every deliberate
`os._exit` prints a JSON marker first or leaves asserted durable state.

## 7. Controls (summary; full commands, outputs and exit codes in `controls-and-experiments.md`)

Executed on disposable copies of `main` only. Invocation `PYTHONPATH=/tmp/fresh06/pylib python3 -m pytest -o addopts="" -q -p no:cacheprovider <node-id>`.

| Case | Node ID | Tree | Result | Exit | Verdict |
|---|---|---|---|---:|---|
| A | `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only` | pristine | `1 passed in 2.07s` | 0 | PASS (baseline) |
| B | same | child import sabotaged | `1 passed in 2.12s` | 0 | **PASS = false green (SHI-02)** |
| C | `tests/test_reservation_observability.py::test_cli_watch_shows_reservation_kinds` | child import sabotaged | `1 failed in 0.20s` | 1 | FAIL (negative control: sabotage is detectable) |
| D | same as C | pristine | `1 passed in 0.34s` | 0 | PASS (positive control for C) |
| E | same as A | child mutates (registers a scheduler) | `1 failed in 2.10s` | 1 | FAIL (positive control: gate is sensitive when the child runs) |
| F | manual child command | sabotaged | `ImportError …` | 1 | child in B never ran |
| G | manual child command | pristine | prints `watching scheduler events…` | 124 (2 s cap) | child in A runs |
| K | `tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order` | pristine | `1 passed in 3.34s` | 0 | PASS (baseline) |
| L | same as K | `wait-write` child sabotaged | no pytest result; killed by 30 s cap | 124 | **HANG (SHI-03)** |
| H/I/J | synthetic import-precedence model | — | B / A / A | 0 | mechanism for SHI-01 confirmed |

The repository working tree was not modified by any of this; the only files added are under
`docs/coordination/agent-evidence/fresh-agent-06/` and this report.

## 8. Interim, non-canonical static reading of PR #62 head (NOT executed)

Blob-identity comparison (`contents` API `.sha`) of the 24 relevant files, `main` vs PR #62 head `5c505a41…`:

- **19 of 24 are byte-identical to `main`**, including both files that carry my demonstrated defects:
  `tests/test_cli_scheduler_watch.py` (`38e72831`) and `tests/test_lock_fairness_subprocess.py` (`dd190bd2`). SHI-02 and
  SHI-03 are therefore present, unchanged, in the candidate lineage as of that head.
- **5 differ:** `tests/test_multi_process_scheduler.py`, `tests/test_scheduler_restart.py`,
  `scripts/_scheduler_restart_worker.py`, `scripts/audit_issue18_repro.py`, `tests/test_issue18_audit_regressions.py`.
- **New at PR #62:** `tests/test_f10_child_import_attestation.py`, `tests/test_f10_crash_recovery_verification.py`,
  `tests/test_mutation_crash_integrity.py`, `tests/test_mutation_intent_interface.py`, `tests/test_mutation_recovery_invariant.py`.
  Agent 29's `tests/harness/` is **not** present there (404).

What the static reading shows (no test was run; nothing below is evidence about the candidate):

1. **F10 attestation is implemented in that lineage.** `scripts/audit_issue18_repro.py` gains `_attest_child_tree()`: the child
   writes `child-import.txt` with `str(Path(arion.__file__).resolve())` before `os._exit(86)`; the parent raises if the file is
   missing ("did not attest its import (import/setup failure)") or if the child's path differs from **either** the parent's
   `arion.__file__` **or** the harness tree `_REPO/arion/__init__.py`. `_require_intended_crash()` raises unless rc 86 and the
   crash marker exist. `_child_env()` prepends `_REPO` to `PYTHONPATH`. This is the fail-closed shape the other 18 suites lack.
2. **The mutation-crash suite does not attest.** `tests/test_mutation_crash_integrity.py` spawns two real children
   (`_run_worker`, `sys.path.insert(0, repo)`, `cwd=repo`) and asserts `returncode == 86` / `== 87` with stdout+stderr tails plus
   durable markers (`crash-signal.txt`, `journal.txt == "BASEA"`, `state.txt == "SET"`). It is fail-hard on setup failure, but
   `arion.__file__` appears nowhere in it — SHI-01 applies. `test_mutation_intent_interface.py` and
   `test_mutation_recovery_invariant.py` spawn no children.
3. **`test_scheduler_restart.py` grows to two real-subprocess tests** (`crash-before-attempt`, `crash-running`) behind
   `_crash_worker()`: rc 1 with a stdout-tail message plus durable lock/RUNNING assertions. Still no attestation. The worker
   docstring still claims "Prints CRASHED on stderr" (3 occurrences, no print); `crash-queued` is still unused.
4. **A latent RC-1 shape remains in the Issue #18 gate.** `test_issue18_desired_invariant` still carries
   `@pytest.mark.xfail(strict=True)` *and* calls `_run_probe()`, which converts probe breakage into `pytest.fail`. Per Agent 29's
   own 2×2 control, that combination is absorbed as XFAIL. Today `UNFIXED_GATES` is empty, so the test is reported as a
   **skip ("got empty parameter set")** — the file says so — and the absorbed shape only bites when a future defect is added
   there. The `FIXED_GATES` path (`test_issue18_fixed_invariant`, no decorator) is correctly fail-hard.
5. `test_multi_process_scheduler.py` differs by one line; its two `== 1` asserts still carry no message and its `Popen` sites
   still capture no stderr.

## 9. Cross-lane notes

**For Agent 27 (CI manifest, PR #38 `scripts/ci_run_focused_suites.py`):**
- `CORE_REQUIRED` contains `tests/test_scheduler_restart.py` and `tests/test_issue18_audit_regressions.py` but **none** of the
  other 18 subprocess suites in §5 — including `test_cli_scheduler_watch.py` and `test_lock_fairness_subprocess.py`. If the
  manifest is meant to be the release-critical set, the two SHI-02/SHI-03 gates are outside it; if it is deliberately narrow,
  that should be stated so nobody reads a green manifest as covering them.
- `CANDIDATE_SUITES` lists `tests/test_mutation_crash_integrity.py`, `test_mutation_intent_interface.py`,
  `test_mutation_recovery_invariant.py` and `tests/test_f10_crash_recovery_verification.py` (all present at PR #62 head) but
  **not** `tests/test_f10_child_import_attestation.py` (also present at PR #62 head) — the one new file there that is specifically
  the positive/negative control for child-tree attestation.
- `OPTIONAL_PORT_SUITES` lists Agent 29's `tests/harness/test_subprocess_gate_integrity.py` and `test_harness_integrity.py`
  but **not** `tests/harness/test_f10_child_attestation.py` (Agent 29's 12 controls for the F10 attestation contract).
- A release invocation must record counts: `pyproject.toml` already sets `addopts = "-q"`, and a second `-q` on the command line
  hides the `N passed` summary. I used `-o addopts="" -q`.
- A gate that never asserts a child return code (SHI-02) should not be counted as evidence by any manifest, whatever its result.

**For Agent 29:** the F10 attestation helper (`tests/harness/f10_child_attestation_contract.py::verify_crash`) is the natural
shared primitive for SHI-01; I did not read or edit it and propose no competing helper.

## 10. Proposed uniquely owned probes — NOT added, awaiting approval

1. `tests/fresh06/test_child_tree_attestation_contract.py` — a parametrized contract that, for one representative child per
   mechanism (worker script / inline `-c` / `-m` CLI), requires: child reports `realpath(arion.__file__)`; parent compares it
   with its own `arion.__file__` **and** the harness tree; foreign-tree negative control via a stub package behind a meta-path
   finder; setup-failure negative control. Reuses Agent 29's `verify_crash()` if its owner agrees.
2. `tests/fresh06/test_cli_watch_follow_requires_child_execution.py` — a regression probe for SHI-02 that fails while the gate
   can pass with a dead child, and passes once the owner adds an rc/marker assertion.
3. `tests/fresh06/test_lock_fairness_bounded_read.py` — a regression probe for SHI-03 that fails while a dead child can hang the
   parent, with a hard per-read deadline.

Each would live under a Fresh-06-only path, import nothing from other agents' files, and run as ordinary tests (no xfail).

## 11. Limitations and blockers

- **No canonical SHA.** Everything is `main`-scoped and labelled baseline/interim/non-canonical. No statement here transfers
  to a candidate, and I make no claim that any gate passes or fails on any candidate.
- Static analysis covers all 54 spawning tests; **execution covers 3 distinct node IDs** (cases A–E, K–L: 7 runs across
  pristine / sabotaged / mutated disposable copies). The other 51 spawning tests were read, not run.
- §8 is a static, non-executed reading of a moving PR head (`5c505a41…`); it is not evidence and may be stale by the time it
  is read.
- The import-precedence control is a 2-file synthetic model of a strict editable install, not an installed `arion`.
- Not run: full suite; F10 path; Windows/macOS; any real editable install; any candidate tree.
- I did not evaluate Agent 29's `tests/harness/*` modules (not on `main`).
- Issue comments are permission-blocked for this integration; the registry entry is published in the PR #65 conversation with
  the exact error.

## 12. Statement of no production change

No production code was changed. `arion/**`, `tests/**`, `scripts/**`, `.github/**`, `docs/adr/**`, `pyproject.toml`,
`tests/conftest.py`, shared fixtures and shared gate modules are untouched; no other agent's branch or file was modified; no
merge, force-push, candidate branch, release, deployment or permission grant was performed. This PR adds only:
this report and `docs/coordination/agent-evidence/fresh-agent-06/{README.md, controls-and-experiments.md,
static-scan-commands.md, inventory-spawning-tests-main-77dad38.tsv, name-vs-mechanism-mismatches-main-77dad38.tsv}`.

## 13. Files inspected (read-only)

`README.md`; `pyproject.toml`; `tests/conftest.py`; `tests/smoke/test_live_provider.py`;
`tests/test_issue18_audit_regressions.py`; `scripts/audit_issue18_repro.py`; `scripts/audit_issue18_controls.py`;
`scripts/_scheduler_multi_worker.py` (full); `scripts/_scheduler_restart_worker.py` (full); `scripts/_lock_demo_worker.py`
(docstring, imports, every `main` branch, all print/exit sites);
the 19 suites in §5 — **every spawn helper read in full**; **45 of the 54 spawning tests read end-to-end**; 2 read partially
(`test_reservation_cross_process.py:124,164`); 7 classified from the file's single spawn helper plus the assertion lines around
the spawn rather than read end-to-end (`test_plan_hardening.py:236`; `test_capacity_planning_cross_process.py:81,128`;
`test_weighted_cross_process.py:75,114,150,172`) — in each of those files all tests share one helper, which is what the §5
pinning/marker/rc columns describe;
`arion/interfaces/cli.py` (`_scheduler_watch_follow`, lines 857–889); Agent 29 reports and register (PR #59);
Agent 27 `scripts/ci_run_focused_suites.py` (PR #38); PR #62 versions of the 5 differing files and the 5 new files (§8).
