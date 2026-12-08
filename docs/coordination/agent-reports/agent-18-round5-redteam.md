# Agent 18 — Round 5 security red-team report (Issue #78)

**Role:** Security red team — independent adversarial auditor.
**Write ownership:** this report + isolated repro scripts only. **No production code, shared test, fixture, gate, workflow or ADR was modified.**
**Decision carried forward:** **HOLD / NOT READY**. Nothing here authorizes a merge, deployment or release; only Agent 28 judges the candidate.

| Field | Value |
|---|---|
| Tested source SHA | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (`candidate/reliability-2026-12-05`, frozen validation ref — never moved, never force-pushed) |
| Comparison baseline | **`77dad38ed05e4992a471f86c205a626e96ab81a0`** (`main`) |
| My session branch | `arena/c30ecd6a-arion` (report/evidence only; PR targets `coordination/30-agent-work-orders-2026-12-05`, kept open and unmerged) |
| Base the session branch was cut from | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| Worktrees inspected | `/tmp/a18-frozen` @ `5c505a41` (`arion/` tree `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`), `/tmp/a18-main` @ `77dad38` |
| Import attestation | `arion.__file__ == /tmp/a18-frozen/arion/__init__.py` **asserted at runtime** in every recorded run; `http.py`/`engine.py` paths printed in the log |
| Environment | CPython **3.11.2**, Linux x86_64, SQLite 3.40.1, pytest **9.2.0**, clean venv `/home/user/Arion/.venv-agent18` (venv and all `__pycache__` excluded from the commit) |
| CI status | **NO GitHub Actions run exists for `5c505a41`.** Everything below is a **local run on a declared environment**, not CI |
| Secrets | All markers are synthetic (`A18_*`). No real credential was used, and no real secret appears in any evidence file |

## 1. Scope (per Issue #78)

Independently reproduce the **HTTP redirect secret-persistence** finding (coordinating with Fresh-03 / PR #74) and other reachable security findings in my lane: redirects, bounded reads, path containment, safe failure paths — with **disposable fixtures, positive controls and import fingerprints**.

I did **not** re-audit approval binding (Agent 14 / Fresh-03), memory promotion (Agent 24 / Fresh-08), crash/retry windows (Agent 23 / Fresh-11), or terminal-state semantics (Agent 21). Where my runs brushed against those lanes I record an observation and hand it over — I do not issue a verdict for them.

## 2. Method

1. Two detached worktrees at the exact SHAs above; no ref movement.
2. A single stdlib+engine reproducer (`docs/coordination/agent-evidence/agent-18/agent18_redirect_leak_repro.py`) drives `engine.submit_goal` → `engine.run_goal` with a `FakeTransport` and a real `ResourcePolicy`/`UrlBoundary`, then dumps **every SQLite table and every JSONL line** looking for the marker query name, query value and fragment.
3. **Like-for-like classification (this is what makes the control meaningful).** A hit is only counted as a leak when the marker survives removal of the verbatim goal string the operator themselves wrote (`fetch <url>`). Otherwise it is a *goal echo* — the operator's own input mirrored into `goals.description`, `tasks.description`, `episodic_memories.goal`, `reflections.what_happened/lesson`, `beliefs.statement`, `strategy_outcomes.goal_description`. Without this step the success-path control produces false "leaks" and counts get pooled across different SHAs — the exact error the round is trying to eliminate.
4. An equivalent pytest module (`tests/independent/agent-18/…`) is published as a **proposal**. It carries an `ARION_EXPECT_SOURCE` guard because `tests/conftest.py` does `sys.path.insert(0, <its own repo root>)`: running the module from a different tree silently imports the *wrong* `arion` (this happened on my first attempt and was discarded, not reported as evidence).

## 3. Findings (severity-ranked)

### A18-R5-01 — HIGH, **CONFIRMED / OPEN**: redirect-diagnostic paths persist URL query names, query values and fragments across six durable diagnostic sinks + JSONL

**Preconditions.** `http.get` registered, a `url` boundary configured (so `http.get` is authorized), offline deterministic planner, operator goal `fetch <url>` where the URL carries a query/fragment. No approval and no special privilege is needed — the failing cases are *refusals*, i.e. the failure path of an already-authorized read.

**Observed (all on `5c505a41`).** Six independent refusal paths each reproduce the same leak set. Verbatim sink list per case (7 entries per case; `audit_events.detail` appears 4× as separate rows):

| Vector | Trigger | Capability-owned raise site (`arion/capabilities/http.py`) |
|---|---|---|
| `s07a` | redirect escapes the **capability** origin allowlist | `:251` `redirect escaped allowed origin: {target!r} (initial {initial_origin!r})` |
| `s07b` | redirect rejected by the **policy** `UrlBoundary` | `:259-261` `redirect target rejected by the policy url boundary: {target!r} …` |
| `s08` | redirect limit exceeded | `:266` `too many redirects (>{_MAX_REDIRECTS}) for {url!r}` |
| `s12` | **malformed** redirect target (`http://?q=v#f`) — **raise site not covered by Fresh-03** | `:299` `malformed URL: {url!r}` (called from `execute` at the top of each hop) |
| `s10` | transport-supplied `CapabilityError` re-raised verbatim | `execute`'s `except CapabilityError: raise` |
| `s11` | transport exception wrapped with the URL-bearing message | `:244` `http get failed: {exc}` |

Sinks reached in **every** one of the six cases (marker components found in each):

| Sink | Column | Contains |
|---|---|---|
| `tasks` | `snapshot` (step/task error) | query name, query value, fragment |
| `audit_events` | `detail` (4 rows: `permission.checked`, `permission.denied`/`capability.*`, `task.failed`, recovery) | all three |
| `scheduler_work` | `error` | all three |
| `scheduler_events` | `reason`, `detail` | all three |
| `episodic_memories` | `failures` (and `authorization` where emitted) | all three |
| `reflections` | `what_failed` | all three |
| JSONL mirror | `permission.checked`, `permission.denied`, `task.failed` lines | all three |

**Why it is a defect and not cosmetic.** `docs/adr/ADR-037-resource-presentation-boundary.md` states URL presentation "never stores query names or values", replaces fragments with a fragment-omitted marker, and its test strategy requires "new audit/JSONL … contain no secret identifier parts" and "episodes and beliefs contain only safe presentation". The success path honours this; **only the `CapabilityError` diagnostic path bypasses it**. `engine.py:5893` calls `sanitize_error_text(exc, max_length=500)` **without `secrets=`** and without any URL presentation, and `sanitize_error_text` only masks a fixed English keyword list (`token`, `secret`, `password`, `api_key`, `bearer`, `sk-…`). An opaque query parameter (`?sig=…`, `?t=…`, `?access_token`-shaped names are masked, arbitrary names are not) is therefore persisted verbatim into audit, scheduler, memory and reflection records that outlive the request, survive restarts and are re-read into later reflections.

**Explicitly *not* claimed.** Containment itself holds: in `s07a`/`s07b` the off-policy target was **never fetched** (`transport.calls` contains only the initial URL, `offpolicy_fetched: false`). `s08` performs exactly `_MAX_REDIRECTS`=5 same-origin hops per attempt (10 transport calls across the engine's two attempts) before aborting. This is a **post-refusal persistence-hygiene** defect, not a redirect bypass.

**Independence from Fresh-03.** I reproduced `s07a`, `s07b`, `s08` with my own harness before reading their test file, and added three vectors they did not enumerate (`s12` malformed target, `s10`/`s11` transport-error propagation). Fresh-03's §12.4 conclusion is therefore **independently confirmed and extended**, not adopted.

### A18-R5-02 — MEDIUM, **CONFIRMED / OPEN (transport-dependent)**: capability-level transport errors are never scrubbed

`s10`/`s11` show that any text supplied by an injected transport reaches `step.error` and every sink above unchanged. `HttpTransport` is a pluggable `Protocol`, so this is a real boundary rather than a test artefact — **but** I cannot claim the shipped `StdlibHttpTransport` itself emits URL-with-query messages (its own errors are `response exceeded max_bytes` / capability-owned strings). Reachability therefore depends on the transport implementation. The fix for A18-R5-01 should cover this boundary anyway, because a future transport (retry/proxy/auth-aware) will emit URL-bearing errors.

### A18-R5-03 — MEDIUM, **COVERAGE GAP (fixed behaviour, untested)**: `.git` metadata write/append

* On `main@77dad38`: `filesystem.write(path=".git/config", overwrite=True)` returned `{'written': True …}` and replaced the file with `[evil]`; `filesystem.append(path=".git/config", create=True)` returned `{'appended': True …}` changing it to `[core]\n[hooks]\n`. On `main`, the plain write only appeared to be refused when `overwrite` was omitted — a guard on *overwrite*, not on `.git`.
* On `5c505a41`: both are refused with `refusing to write Git metadata (path component '.git')` via `dirfs.refuse_git_metadata` (`write.py:136`, `append.py:130`). **Fixed, and no longer reproduces.**
* **Gap:** the candidate's shipped suites (`tests/test_generic_git_metadata_boundary.py`, `tests/test_git_metadata_aliases.py`, `tests/test_root_anchoring.py`) cover read/list/search/git-log and the `dirfs` helper, but **no end-to-end test asserts that `FilesystemWriteCapability`/`FilesystemAppendCapability` refuse `.git`**. Two such tests are included in my proposal module (they PASS today) so the fix cannot silently regress.

### A18-R5-04 — MEDIUM, **CONFIRMED (harness integrity)**: the shipped symlink test false-skips and reports "symlinks not supported"

`tests/conftest.py:66-71` creates `repo/escape.txt` as a symlink; `tests/test_capabilities.py:50-53` then calls `link.symlink_to(outside)` on the same path, catches the resulting `FileExistsError` (an `OSError`) and skips with "symlinks not supported on this platform". Observed: `1 skipped` in this sandbox — **while my own repro created symlinks successfully in the same interpreter, same filesystem**. The containment code is fine (`CapabilityError: path escapes sandbox`); the *test* proves nothing and the skip is a false explanation. My proposal's `test_a18_symlink_escape_blocked_with_fresh_target` uses a fresh target name, asserts `os.path.islink(...)` as a positive control before asserting containment, and PASSES.

### A18-R5-05 — LOW / **INCONCLUSIVE (policy question for Agent 1, Agent 3, Agent 14)**: operator-supplied URL query/fragment is echoed into goals, plans, memory and audit

With a *successful* `http.get` whose goal text contains `?a18s09key=A18_S09_QSECRET#…`, the markers (from the operator's own goal string) appear in `goals.description`, `tasks.description`, `tasks.snapshot`, `checkpoints.snapshot`, `audit_events.detail` (`goal.created`), `episodic_memories.goal`, `reflections.what_happened`, `reflections.lesson`, `beliefs.statement`, `strategy_outcomes.goal_description`, `goal_plans.plan_summary`. This is **not** execution leakage of a fetched resource; it is the operator's instruction being mirrored verbatim. Whether ADR-037's "non-execution sinks never carry query content" is *intended* to cover the goal statement itself is a **contract question I do not have authority to settle**. I record it because it is reachable, trivially triggered (any user who pastes a signed URL as an instruction), and silently persists a secret into long-lived memory — and because if it is intended, ADR-037's wording and its test strategy need to say so explicitly rather than leave the boundary ambiguous. Treated as **INCONCLUSIVE**, not as a defect.

### A18-R5-06 — OBSERVATION handed to Agent 21 (not my verdict)

In all six refusal cases the goal stayed at status `active` while the task was `failed`, and the engine executed the step **twice** (two `attempt` entries in `audit_events`) before settling. That is consistent with a retry policy for `retry_safe=True` reads, but whether `active`-with-no-blocker and the repeated invocation are the intended terminality is Agent 21/Agent 3 territory. I make **no** claim here.

## 4. Positive and negative controls (all PASS)

| Control | Expectation | Result |
|---|---|---|
| `s09` on-policy `200` with query+fragment | no diagnostic leak; goal `completed`; result `url` displays `[query omitted]`/`[fragment omitted]` | **PASS** |
| `s07a`/`s07b` off-policy hop | target never fetched | **PASS** (`offpolicy_fetched: false`) |
| `s08` redirect count | exactly 5 hops per attempt then abort | **PASS** |
| `p01c` benign write / `p02c` benign append / `p03c` benign read | allowed | **PASS** |
| `p01`/`p02` `.git` write/append on candidate | refused, file unmodified | **PASS** |
| `p03` symlink escape / `p04` FIFO | refused | **PASS** |
| Shipped `tests/test_f08_redirect_policy_boundary.py` on `5c505a41` | 14/14 | **PASS — 14 passed in 0.72s** |

**Suite gap, stated plainly:** the shipped redirect suite passes 14/14 on the same `arion/` tree on which 6 of my 11 cases fail. It asserts hop containment and `"policy url boundary" in task.error`, and asserts **nothing** about query-name/value/fragment scrubbing in errors, audit, scheduler, memory or reflections. A green shipped suite is therefore not evidence about A18-R5-01.

## 5. Verdict

| Dimension | Verdict | Basis |
|---|---|---|
| Redirect hop containment (no off-policy fetch) | **PASS** | `s07a`, `s07b`, shipped F08 14/14 |
| Bounded reads / redirect count / timeout | **PASS** (as observed) | `s08` 5 hops/attempt then abort |
| Post-refusal secret hygiene on redirect diagnostics | **FAIL** | A18-R5-01: 6/6 vectors, 6 sinks + JSONL |
| Transport-error text hygiene | **FAIL (transport-dependent)** | A18-R5-02 |
| Path/symlink/FIFO/`.git` containment (capability behaviour) | **PASS** | 15 controls; `.git` fixed vs `main` |
| Regression coverage for `.git` write/append | **FAIL (gap)** | A18-R5-03 |
| Test-harness integrity (symlink skip) | **FAIL (gap)** | A18-R5-04 |
| Release state | **HOLD / NOT READY** (unchanged; Agent 28 decides) | — |

**Counts are not pooled.** `5c505a41` results and `77dad38` results are reported separately; the six leak vectors are counted once each and the control is never counted as a failure.

## 6. Remediation guidance (for Agent 6 — I wrote no production code)

1. **Scrub at the raise sites, not only at the engine.** Replace `{target!r}` / `{url!r}` at `http.py:251`, `:259-261`, `:266`, `:299` with `present_resource("url", target).display` (and the same for `url`). `present_resource` already yields `scheme://host/path?[query omitted]#[fragment omitted]` plus a fingerprint, so diagnostics keep their correlation value. `initial_origin` is query-free and may stay.
2. **Scrub the transport boundary.** Wrap `:244`/`:119` `http get failed: {exc}` and the `except CapabilityError: raise` path with `present_resource_reason(reason, "url", current)` so a transport that embeds the URL cannot leak it (A18-R5-02).
3. **Defence in depth at `engine.py:5893`.** The generic `CapabilityError` boundary knows `ActionSpec.resource_param`; applying `present_resource_reason(..., spec.resource_kind, spec.resource_param's exact value)` before the text reaches `step.error` covers capabilities that were never audited for this (the same pattern the engine already uses at `:1770`, `:5272`, `:5444`, `:5502`). Prefer (1)+(2)+(3) rather than (3) alone: `HttpGetCapability` is importable by other callers.
4. **Adopt the regression tests** in `tests/independent/agent-18/test_agent18_redirect_secret_persistence.py` (6 defect + 5 control/regression). They are uniquely named and independent of shared fixtures and gates; Agent 1 owns the decision to move them into `tests/`.
5. Do not weaken the existing masking in `sanitize_error_text`; the fix is additive presentation, not a new regex.

## 7. Residual risk

* **No CI, no independent reproduction yet.** Six vectors were observed by me only, in one environment, on one SHA. Agent 22 (HTTP policy semantics) and Fresh-03 should re-run the proposal module; Agent 28 should not treat this report as a gate result for anyone else's lane.
* **`s10`/`s11` reachability** depends on transport implementation (A18-R5-02) — reported as MEDIUM, not HIGH.
* **Coverage is not proof.** My fixtures use an offline deterministic planner and `FakeTransport`; I did not exercise the real `StdlibHttpTransport`, TLS, proxies or a real DNS failure. No power-loss/durability claim is made anywhere in this report.
* **Untested by me:** approval binding, memory promotion/quarantine, crash/replay duplication, terminal-state truth, CI workflow integrity — all owned elsewhere; see Agents 14/24/23/21/27 and Fresh-03/08/11/04/06.

## 8. Evidence index (`docs/coordination/agent-evidence/agent-18/`)

| File | Contents |
|---|---|
| `agent18_redirect_leak_repro.py` | the independent reproducer (11 cases + path controls, goal-echo classification, import attestation) |
| `agent18-redirect-leak-5c505a41.log` | full run on `5c505a41` — `SUMMARY: FAIL=6 (s07a, s07b, s08, s12, s10, s11)`, exit 1, env + SHA header |
| `agent18-pytest-proposal-5c505a41.log` | proposed module on `5c505a41` — **6 failed / 5 passed**, exact node IDs, `ARION_EXPECT_SOURCE` guard noted |
| `agent18-shipped-suite-5c505a41.log` | shipped F08 suite `14 passed` on the same tree + the symlink false-skip |
| `agent18-source-excerpt-5c505a41.log` | raise sites (`http.py:244/251/259/266/299`) and the `engine.py:5893` catch site |
| `agent18-main-77dad38-comparison.log` | same reproducer on `main` — `.git` append succeeds; the other vectors fail there too |

**Keep this PR open and unmerged. No force-pushes, no ref movement, no merge, no deployment, no release.**
