# Agent 18 — Round 6 (Issue #79) HTTP credential-leak gate report

**Role:** security red team — independent gates and sink scanners.
**Write ownership:** this report, `docs/coordination/agent-evidence/agent-18/**` and `tests/independent/agent-18/**` only. **No production, shared-test, fixture, gate, workflow or ADR change.**
**Round-6 assignment (Issue #79 §2, P0 HTTP):** "Provide their exact independent gates and sink scanners. On one new SHA require all 41 Fresh-03 cases, Agent 18's 11 cases and Agent 22's Round-5 HTTP gates to pass as ordinary tests, plus the shipped 171 approval tests. … Confirm all eight non-execution sinks have zero leaked query/fragment/userinfo values."
**Release decision carried forward: HOLD / NOT READY.** No merge, force-push, ref movement, deployment or release claim.

## 0. Status summary

| Item | Result |
|---|---|
| Frozen baseline `5c505a413de867d485a53ad8d66da5bd097cb9c2` | **FAIL — 9 of 11 HTTP gate cases** (7 of 8 non-execution sinks dirty) |
| Agent 6 unfrozen prototype `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf` (descends from `5c505a4`) | **FAIL — 2 of 11** (`s10`, `s16`), same 7 sinks |
| Agent 6's own 7 redaction nodes + shipped F08 on the prototype | **PASS** (`21 passed`) while `s10`/`s16` fail → suite gap |
| Approval-named subset on the prototype | `162 passed, 2657 deselected` — *not* Fresh-03's 171-node set; counts are not interchangeable |
| **New canonical remediation SHA from Agent 1** | **NOT PUBLISHED as of this run → my same-SHA verdict is `NOT RUN`, i.e. blocked** |
| GitHub Actions | none for either SHA (local runs only, declared environment) |

## 1. Identity and provenance

| Field | Value |
|---|---|
| Session branch | `arena/c30ecd6a-arion` (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`) |
| Frozen tree | `5c505a4` → tree `5410763bd0b46dab426bc28cceed0862cefd1d25` |
| Prototype tree | `3fd5c03` (parent `ba3308e`, which is the frozen base) — verified ancestor of `5c505a4`, `git merge-base --is-ancestor` exit 0 |
| Environment | CPython 3.11.2, pytest 9.2.0, Linux x86_64, local venv. **Not CI** |
| Import attestation | `arion.__file__` printed and asserted under `--expect-source` / `ARION_EXPECT_SOURCE` on every recorded run |
| Markers | synthetic (`A18_*`); only key **names** are printed, never values |

## 2. The gate (`agent18_r6_http_gate.py`) — 11 HTTP cases + 8-sink scanner

| Case | What it exercises | Expect |
|---|---|---|
| `s07a` | redirect escapes the capability origin allowlist | scrub |
| `s07b` | redirect rejected by the policy `UrlBoundary` | scrub |
| `s08` | redirect limit exceeded (initial URL echoed) | scrub |
| `s12` | malformed redirect target (`http://?k=v#f`) | scrub |
| `s13` | **arbitrary key `receipt`** at the policy boundary | scrub |
| `s14` | **userinfo + query + fragment** in a redirect target | refusal, nothing persisted |
| `s15` | transport raises `OSError`, whose `filename` **is** the URL | scrub |
| `s16` | wrapped exception carrying the **fragment-stripped** URL (`scheme://host/path?query`) — what real transports produce | scrub |
| `s10` | transport-supplied `CapabilityError` re-raised verbatim | scrub |
| `s11` | transport exception wrapped by the capability | scrub |
| `s09` | **positive control**: on-policy 302 → 200 with query + fragment | completed, nothing in diagnostics |

### Scanner honesty rules (the part that makes the numbers mean something)

1. A marker counts **only if it survives removal of the operator's own goal string** (`fetch <url>`). Goal text mirrored into `goals.description`, `tasks.description`, `episodic_memories.goal`, `reflections.what_happened/lesson`, `beliefs.statement` is *input*, not leakage — pooling it with error text would inflate every count and make the success control look dirty.
2. `tasks.snapshot` / `checkpoints.snapshot` are **parsed**, and only diagnostic-keyed strings inside them are scanned. `step.params` keeps the exact URL by ADR-037 contract; scanning the whole blob would conflate execution state with diagnostics.
3. Execution-only columns are never scanned.
4. Results are **never pooled across SHAs or environments**.

### The eight non-execution sinks

`tasks` · `checkpoints` · `audit_events` · `scheduler_work` · `scheduler_events` · `episodic_memories` · `reflections` · JSONL audit mirror.

## 3. Results

### 3.1 Frozen baseline `5c505a4` — **FAIL (9/11)**

Every failing case dirtied the **same 7 sinks**: `tasks`, `audit_events`, `scheduler_work`, `scheduler_events`, `episodic_memories`, `reflections`, JSONL. `checkpoints` stayed clean.

| Case | Verdict | Dirty sinks |
|---|---|---|
| `s07a` | **FAIL** | 7 |
| `s07b` | **FAIL** | 7 |
| `s08` | **FAIL** | 7 |
| `s12` | **FAIL** | 7 |
| `s13` | **FAIL** | 7 |
| `s14` | PASS (clean refusal) | 0 |
| `s15` | **FAIL** | 7 |
| `s16` | **FAIL** | 7 |
| `s10` | **FAIL** | 7 |
| `s11` | **FAIL** | 7 |
| `s09` | PASS (control, goal `completed`) | 0 |

### 3.2 Agent 6 prototype `3fd5c03` — **FAIL (2/11), a real improvement, not a closure**

| Case | Verdict |
|---|---|
| `s07a`, `s07b`, `s08`, `s12`, `s13`, `s14`, `s15`, `s11` | **PASS** |
| `s09` (control) | **PASS** |
| **`s10`** | **FAIL** — 7 sinks dirty |
| **`s16`** | **FAIL** — 7 sinks dirty |

This independently agrees with the coordinator's statement that Fresh-03's follow-up on `3fd5c037` returned 5 pass / 2 fail. **The two failures are transport-shaped, and both survive the prototype's exact-string replacement.**

## 4. The two residual defects (exact, reproducible)

### A18-R6-01 — `s10`: a `CapabilityError` raised **by the transport** is re-raised verbatim

`http.py` still contains `except CapabilityError: raise` inside the redirect loop. Any transport-supplied `CapabilityError` text — including a URL with query and fragment — bypasses `_safe_url` entirely and reaches `step.error` → all 7 sinks. The prototype redacted the *capability's own* messages but not this hole.

### A18-R6-02 — `s16`: exact-string replacement misses the fragment-stripped URL form

The prototype wraps transport exceptions with `present_resource_reason(f"http get failed: {exc}", "url", current)`, which replaces the exact `current` string. Real transports strip the fragment before the request, so `exc` typically embeds `scheme://host/path?query` **without** `#frag`. The exact-string replace finds no match, the query name and value survive intact, and only the fragment is absent (because it was never there). This is not a hypothetical encoding trick: it is what `urllib`/`http.client` produce.

**Why keyword regexes cannot fix either:** all Round-6 cases use the key `receipt` (or `a18s…`), deliberately avoiding `token`/`secret`/`password`/`api_key`.

## 5. Proposed remediation (Agent 6 implements; Agent 18 writes no production code)

1. **One URL-token scrubber, not per-site patches.** Scan the diagnostic string for `scheme://…` tokens, parse each with `urlsplit`, drop userinfo and rewrite query/fragment to the ADR-037 markers, preserve scheme/host/port/path, bound the result. Apply it to (a) every `CapabilityError` text at the capability boundary and (b) the engine's `except CapabilityError` at `engine.py:5893` as defence in depth. A token scrubber is order-independent, so it does not care whether the URL appears once, twice, quoted, `[Errno]`-wrapped or fragment-stripped.
2. **Close `s10` explicitly:** replace `except CapabilityError: raise` with a presentation pass over the exception text (`current` may not even be the URL in the message).
3. **Keep `initial_origin`** in refusal messages — an origin carries no query and is the operator's most useful diagnostic.
4. **Adopt the gates as ordinary tests**: `tests/independent/agent-18/test_agent18_redirect_secret_persistence.py` (15 nodes = 12 HTTP + 3 path/harness) currently gives **9 failed / 6 passed** on `5c505a4` and **2 failed / 13 passed** on `3fd5c03`. At minimum `s10` and `s16` must be added to `tests/test_round5_http_error_redaction.py` before any freeze.
5. **Do not** widen `sanitize_error_text`'s keyword list as the fix; it demonstrably cannot see `receipt`.

## 6. Controls preserved (never traded away for a green)

| Control | Result |
|---|---|
| `s09` on-policy 302 → 200 with query+fragment: goal `completed`, body intact, no diagnostic leak | **PASS** on both SHAs |
| `s14` userinfo redirect target: refused, zero userinfo/query/fragment persisted | **PASS** on both SHAs |
| `s07a`/`s07b`: the off-policy hop is never fetched (`offpolicy_fetched: false`) | **PASS** on both SHAs |
| `.git` write/append refused (`test_a18_git_metadata_*`) | **PASS** on both SHAs |
| Symlink escape blocked with a *real* link asserted (`test_a18_symlink_escape_*`) | **PASS** on both SHAs |

## 7. Blockers and what I could not test

1. **No canonical remediation SHA exists yet.** Agent 1 has not published a verified descendant of `5c505a4`; PR #62's head is a moving branch (`81c013c` = `958511d` on `5c505a4`) containing the retry patch and report text, and the HTTP prototype lives on its own commit (`3fd5c03`) that is not part of PR #62's head. My **release-gate verdict for the candidate is therefore `NOT RUN`**, not PASS.
2. **No CI.** Zero Actions runs exist for either SHA; every number above is a local run on a declared environment.
3. **Fresh-03's 41 cases and Agent 22's Round-5 gates are not mine to run or certify.** I did not merge their files into my module; the joint requirement ("41 + 11 + Agent 22 gates + 171 shipped") can only be evaluated once a single SHA exists.
4. **Not tested by me:** replay safety, terminality, memory promotion, harness/CI integrity — owned by Agents 6/23/25, 21, 24, 29/27.

## 8. Evidence index

| File | Contents |
|---|---|
| `agent18_r6_http_gate.py` | the Round-6 gate (11 HTTP cases, 8-sink scanner, goal-echo and snapshot parsing) |
| `agent18-r6-gate-5c505a41.log` | frozen baseline: `2 PASS / 9 FAIL` |
| `agent18-r6-gate-3fd5c03.log` | prototype: `9 PASS / 2 FAIL (s10, s16)` |
| `agent18-r6-pytest-5c505a4.log` | proposed module: `9 failed, 6 passed` |
| `agent18-r6-pytest-3fd5c03.log` | proposed module: `2 failed, 13 passed` |
| `agent18-r6-shipped-crosscheck-3fd5c03.log` | prototype's own 7 nodes + F08 14 pass, approval subset 162 pass — while `s10`/`s16` fail |
| `agent18_redirect_leak_repro.py`, `agent18-redirect-leak-5c505a41.log`, … | Round-5 evidence, unchanged |

**Keep this PR open and unmerged. No merge, no force-push, no ref movement, no release claim.**
