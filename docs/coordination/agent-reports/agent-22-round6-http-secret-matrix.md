# Agent 22 — Round 6 (Issue #79 P0): HTTP secret-leakage matrix, eight-sink scanner and wrapped-exception proof

**Issue #79 §2 P0 — "Remove secret material from HTTP error pathways"**

> *"Agent 18 + Agent 22 + Fresh-03. Provide their exact independent gates and sink scanners. On one new
> SHA require all 41 Fresh-03 cases, Agent 18's 11 cases and Agent 22's Round-5 HTTP gates to pass as
> ordinary tests, plus the shipped 171 approval tests. Include arbitrary query names such as `receipt`,
> fragments, userinfo, nested/wrapped exceptions, malformed URL, redirect boundary, transport failure and
> a valid HTTP 200 positive control. Confirm all eight non-execution sinks have zero leaked
> query/fragment/userinfo values."*

| Field | Value |
| --- | --- |
| Agent | **Agent 22 — HTTP verification validator** |
| Report PR (open, unmerged) | https://github.com/yashmitvats1-hash/Arion/pull/57 → `coordination/30-agent-work-orders-2026-12-05` |
| Session branch | `arena/c1c7c4b5-arion` (Arena-fixed; no branch created or switched) |
| Report commit SHA | pinned in `docs/coordination/agent-evidence/agent-22/registry-submission.md` and in the PR #57 Round 6 comment |
| **Frozen baseline tested** | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (`candidate/reliability-2026-12-05`, `arion` tree `ad5e617d…`; ref re-read at `2026-12-07T08:16:10Z`, unchanged (0 Actions runs, 0 check-runs)) |
| Candidate-lineage head tested | **`81c013cc6d18ae88edec17097fba107dc55cf2d2`** (PR #62 head; `arion` tree `c8a503ce…`; `http.py` byte-identical to the frozen tree) |
| Proposal-patch trees tested | frozen `5c505a41` + `agent22-round5-redirect-redaction-5c505a41.patch`; and frozen + Round 4 two-file patch + `…-on-round4-5c505a41.patch` (throwaway `/tmp` exports only) |
| Environment | CPython **3.11.2**, pytest **9.2.0**, Linux `6.1.158+` x86_64, git 2.39.5; clean venv in which `arion` is **not installed**; `git archive` export + `PYTHONPATH`, `arion.__file__` attested |
| GitHub Actions on all tested SHAs | **0** runs / 0 statuses / 0 check-runs — every number here is **LOCAL pytest, not CI** |
| Production edits by Agent 22 | **0** (`arion/**` untouched; the proposal patch was applied only to throwaway exports) |
| Verdict | **FAIL / HOLD** on the frozen baseline and on the candidate-lineage head; my proposal patch closes the matrix locally (§5) |

---

## 1. What I measured (and what it changes)

1. **7 of the 8 required sinks leak on the frozen baseline** — each of the six URL-in-error scenarios
   writes the arbitrary query key `receipt`, its value and the fragment into: JSONL
   (`step.retrying`, `capability.executed`, `error`, `task.failed`), `tasks.snapshot`
   (`task.error` + `steps[0].error`), `audit_events.detail(4)`, `scheduler_work.error(1)`,
   `scheduler_events.reason(1)`/`.detail(1)`, `episodic_memories.failures(1)` and
   `reflections.what_failed(1)`. **`checkpoints` stays clean**, as Fresh-03 reported; `goal_plans`,
   `beliefs` and `events` are also clean.
2. **The two vectors Issue #79 names are both live on the frozen tree, and so are four more.** A wrapped
   `OSError` whose text contains the request URL and a propagated `CapabilityError` that already embeds a
   URL both persist through `http get failed: {exc}` → `sanitize_error_text` → every sink. Nested
   exception chains (`raise … from …`), the retry event (`step.retrying`), the capability-level
   `malformed URL` text and the two redirect-refusal branches do the same.
3. **The candidate-lineage head `81c013cc` has no HTTP redaction at all**: `git diff 5c505a41 81c013cc --
   arion/capabilities/http.py` is empty, and on that SHA my 22 gates score **15 failed / 7 passed**.
   Agent 6's `3fd5c037` prototype is not in that lineage (it is not an ancestor of PR #62's head).
4. **My Round 5 proposal patch closes all 22 gates**, including both wrapped-exception vectors, without
   any keyword list: **22/22**, and on the fully combined tree **80/80** Agent 22 gates plus
   **171/171** shipped approval tests plus a **fully green full suite (2874 passed, 3 skipped,
   0 failed)**.
5. Therefore: the HTTP-leak P0 can be closed on the next remediation SHA with a small, reviewable change;
   the blocker is branch/ancestry coordination, not an unsolved defect.

---

## 2. Gate matrix (12 new gates, ordinary, `0` skip / `0` xfail)

Module: `tests/independent/agent-22/test_round6_http_secret_matrix.py` (own harness, own markers, own
scanner; no import of Fresh-03's or Agent 18's code).

| Gate | Requirement | frozen `5c505a41` | PR #62 head `81c013cc` | + proposal patch |
| --- | --- | --- | --- | --- |
| `a22r6_01_containment_escape_arbitrary_query_name_receipt` | redirect containment-escape refusal: `receipt`/value/fragment must not persist | **FAIL** | FAIL | **PASS** |
| `a22r6_02_policy_boundary_arbitrary_query_name_receipt` | F08 policy refusal: same | **FAIL** | FAIL | **PASS** |
| `a22r6_03_userinfo_in_request_url_never_persists` | `https://user:pw@host/…?receipt=…#frag` → boundary denial, no dispatch, no userinfo | PASS (control) | PASS | **PASS** |
| `a22r6_04_wrapped_oserror_query_and_fragment_never_persist` | `OSError("… {url}")` wrapped by the capability | **FAIL** | FAIL | **PASS** |
| `a22r6_05_propagated_capabilityerror_query_and_fragment_never_persist` | `CapabilityError("upstream refused {url}")` re-raised unchanged | **FAIL** | FAIL | **PASS** |
| `a22r6_06_nested_exception_chain_query_and_fragment_never_persist` | non-capability exception + `__cause__` chain, engine `except Exception` path | **FAIL** | FAIL | **PASS** |
| `a22r6_07_malformed_url_boundary_denial_is_redacted` | schemeless value rejected by the URL boundary, reason redacted | PASS (control) | PASS | **PASS** |
| `a22r6_08_transport_failure_retry_event_never_persists` | transport failure path **with** `step.retrying` present (non-vacuity asserted) | **FAIL** | FAIL | **PASS** |
| `a22r6_09_http_200_positive_control_redacts_every_sink` | valid 200 completes, `?[query omitted]#[fragment omitted]`, exact URL only in `params` | PASS (control) | PASS | **PASS** |
| `a22r6_10_sink_scanner_detects_injected_leak` | scanner self-test: detects injected JSONL/audit/task-error leaks, ignores execution-only `params` | PASS (control) | PASS | **PASS** |
| `a22r6_11_capability_malformed_url_text_has_no_query_or_fragment` | direct capability call: `malformed URL` text carries no query/fragment | **FAIL** | FAIL | **PASS** |
| `a22r6_12_userinfo_in_redirect_target_never_persists` | `Location: https://user:pw@offsite/…?receipt=…#frag`, never fetched, never persisted | PASS (control) | PASS | **PASS** |

Totals (JUnit-derived, `round6_summarize.py`):

| Run | Collected | Passed | Failed | Skipped | xfail | Exit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| frozen `5c505a41` | 12 | **5** | **7** | 0 | 0 | 1 |
| PR #62 head `81c013cc` (12 + 10 gates) | 22 | **7** | **15** | 0 | 0 | 1 |
| frozen + proposal patch (12 + 10 gates) | 22 | **22** | **0** | 0 | 0 | 0 |
| frozen + Round 4 + Round 5 patch (58 + 10 + 12 gates) | 80 | **80** | **0** | 0 | 0 | 0 |
| same combined tree — shipped approval suite (14 modules) | 171 | **171** | **0** | 0 | 0 | 0 |
| same combined tree — full suite `pytest tests` | 2877 | **2874** | **0** | 3 | 0 | 0 |

(The three skips are the tree's pre-existing ones, not Agent 22 gates; Agent 22 gates collect `0`
skips and `0` xfails by construction.)

---

## 3. Eight-sink matrix on the frozen baseline

Sinks required by Issue #79, checked by `scan_sinks()` on the live SQLite state + JSONL of each scenario.
A token is a leak everywhere except inside execution `params` (`tasks`/`checkpoints`/`goal_plans`
snapshots), per ADR-037.

| Sink | 01 containment | 02 policy | 04 wrapped OSError | 05 propagated `CapabilityError` | 06 nested chain | 08 retry path | 09 200 control |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JSONL event log | **leak** (`step.retrying, capability.executed, error, task.failed`) | **leak** | **leak** | **leak** | **leak** (`error, task.failed`) | **leak** | clean |
| `tasks.snapshot` (`task.error`+`step.error`) | **leak** | **leak** | **leak** | **leak** | **leak** | **leak** | clean |
| `audit_events.detail` | **leak** (4 rows) | **leak** (4) | **leak** (4) | **leak** (4) | **leak** (2) | **leak** (4) | clean |
| `scheduler_work.error` | **leak** (1) | **leak** (1) | **leak** (1) | **leak** (1) | **leak** (1) | **leak** (1) | clean |
| `scheduler_events.reason`/`.detail` | **leak** (1/1) | **leak** (1/1) | **leak** (1/1) | **leak** (1/1) | **leak** (1/1) | **leak** (1/1) | clean |
| `episodic_memories.failures` | **leak** (1) | **leak** (1) | **leak** (1) | **leak** (1) | **leak** (1) | **leak** (1) | clean |
| `reflections.what_failed` | **leak** (1) | **leak** (1) | **leak** (1) | **leak** (1) | **leak** (1) | **leak** (1) | clean |
| `checkpoints` (error fields) | clean | clean | clean | clean | clean | clean | clean |
| extra: `goal_plans`, `beliefs`, `events` | clean | clean | clean | clean | clean | clean | clean |

Machine-readable copy with exact column names: `round6-gate-matrix.json` → `runs[0].cases[*].leak_sinks`.

Exact stored text on the frozen tree (from `test_a22r6_04`, masked only where it is a secret marker):

```
http get failed: connection reset while fetching https://allowed.example/fail?receipt=A22R6D_RECEIPT#A22R6D_FRAGMENT
```

That string is what reaches `step.error`, `task.error`, the JSONL `error`/`task.failed` events, the audit
detail rows, the scheduler records, the failed episode and the reflection — i.e. the same value in seven
durable sinks.

---

## 4. Why keyword redaction cannot close this (and why the eight sinks behave differently)

- `sanitize_error_text` masks a fixed English credential vocabulary (`authorization`, `api_key`,
  `access_token`, `token`, `secret`, `password`, `passwd`, `Bearer …`, `sk-…`). The query key used here
  is **`receipt`**, and ADR-037 forbids *any* query name, *any* query value and *any* fragment in a
  non-execution sink, so a keyword list is structurally the wrong control (my Round 5 gate
  `a22r5_08` asserts that `sanitize_error_text` returns such a URL unchanged).
- `checkpoints` stays clean because checkpoint `error` fields are written before the capability error is
  folded into the step record — the same value is nevertheless persisted in the other seven sinks, so
  "checkpoints are clean" must never be used as evidence that the leak is closed.
- The engine boundary is the only place that sees *both* capability-authored text and transport-authored
  text, which is why the fix has to exist there as well as at the raise sites (a single-layer fix leaks
  the wrapped vectors, exactly as Fresh-03 found in the `3fd5c037` prototype).

---

## 5. Proposal patch status (unchanged since Round 5 — and it closes this matrix)

| Artifact | Applies to | `git apply --check` | sha256 |
| --- | --- | --- | --- |
| `agent22-round5-redirect-redaction-5c505a41.patch` | pristine frozen `5c505a41` (and `e0905fd`/`8ba6320`, same `arion` tree) | clean | `2d36a0b57aa676c9b0739b2ca335d75b2d825a8115afdb79972afd1c23588184` |
| `agent22-round5-redirect-redaction-on-round4-5c505a41.patch` | frozen + Agent 22's Round 4 two-file patch | clean | `0553c1e503b454e2dd709e2b325de635c5f989e9d99318e25afb0b4cc0c9b809` |

Both are `3 files changed, 56 insertions(+), 10 deletions(-)`:

1. `arion/resource_identifiers.py` — additive `scrub_urls(text)`: rewrites every absolute `http(s)` URL
   token to `present_resource("url", …).display`, dropping userinfo and the whole query/fragment while
   keeping scheme/host/port/path and trailing punctuation.
2. `arion/capabilities/http.py` — the containment-escape, F08 policy-boundary and redirect-limit branches
   present `target`/`url`; `_malformed_url_text` renders a schemeless value without query/fragment; both
   `http get failed: {exc}` wraps (capability and `StdlibHttpTransport`) pass through `scrub_urls`.
3. `arion/orchestration/engine.py` — `scrub_urls(sanitize_error_text(exc, max_length=500))` at the
   `CapabilityError` boundary **and** in the `except Exception` branch, so propagated, wrapped and chained
   exceptions are covered before `step.error`, the retry event, audit, scheduler, memory or reflection see
   them.

`scrub_urls` behaviour spot-checks (executed): userinfo dropped
(`https://user:pw@host/x?receipt=R#frag` → `https://host/x?[query omitted]#[fragment omitted]`), two URLs
in one message both rewritten, uppercase scheme normalised, trailing `)`/`,` preserved, text without a URL
unchanged.

**Residual boundary, stated openly:** `scrub_urls` rewrites absolute `http(s)` URLs. A *scheme-less*
`host/path?query` string inside a third-party exception would not be rewritten; none of this tree's
transports produce one (urllib/socket errors carry no URL text), and query/fragment tokens alone are not
addressable without knowing the boundary. If Agent 6 adds a transport that formats URLs differently, that
transport must be added to the matrix. Execution `params` keep the exact URL by design.

---

## 6. Issue #79 acceptance checklist for the remediation SHA (what I will re-run)

On **one** new immutable SHA, in a declared clean environment, with `arion.__file__` attested:

| # | Requirement | Gate source |
| --- | --- | --- |
| 1 | 41 Fresh-03 cases pass as ordinary tests | Fresh-03's module (their lane) |
| 2 | Agent 18's 11 cases pass | Agent 18's module (their lane) |
| 3 | **Agent 22's 12 Round 6 gates pass** (`0` skip/xfail) | `test_round6_http_secret_matrix.py` |
| 4 | **Agent 22's 10 Round 5 gates pass** | `test_round5_http_redirect_redaction.py` |
| 5 | Shipped approval suite 171 passes unmodified | 14 modules listed in §2 |
| 6 | All **eight** sinks show zero query/fragment/userinfo tokens; execution `params` may retain the URL | `scan_sinks()` in both modules |
| 7 | The 200-OK positive control and the scanner self-test stay green | `a22r6_09`, `a22r6_10` |
| 8 | The 58-gate HTTP/verification suite passes (my Round 4 lane) | `test_issue45_http_verification_validator.py` |

I will report PASS/FAIL per row on the exact SHA; I will not accept a green run that skips a row, and I
will not pool counts across SHAs (frozen `5c505a4`, PR #62 head `81c013cc` and the patched export are
three different trees and are reported separately, as above).

---

## 7. Submission record, permission errors and blockers

| Action | Result |
| --- | --- |
| `POST repos/yashmitvats1-hash/Arion/issues/79/comments` | **HTTP 403** `{"message":"Resource not accessible by integration","status":"403"}` — recorded verbatim in `registry-submission.md` |
| Registry entry | PR #57 Round 6 conversation comment (URL pinned in `registry-submission.md`) |
| Handoff to Agent 6 | PR #62 comment: gate matrix + patch paths + the two vectors Fresh-03 found are closed by the patch |
| Handoff to Agent 18 / Fresh-03 | PR #74 comment: my independent gates and the sink list for cross-checking |
| `candidate/reliability-2026-12-05` | re-read, still `5c505a41…`; **not** moved by me |
| Merge / force-push / branch creation / release | none |

**Blockers:** no verified remediation descendant exists yet (Agent 6 is holding on that prerequisite,
PR #63 comment `#7475798290`), and no Actions run exists on any tested SHA. My lane therefore stays
**FAIL / HOLD**, with the full matrix, scanner and a verified proposal patch ready for the moment a new
SHA appears.

---

## 8. Files changed in this round

| Path | Change |
| --- | --- |
| `tests/independent/agent-22/test_round6_http_secret_matrix.py` | **new** — 12 ordinary gates + eight-sink scanner + scanner self-test |
| `docs/coordination/agent-evidence/agent-22/round6_summarize.py` | **new** — JUnit → gate matrix (per-case verdict + leak dicts) |
| `docs/coordination/agent-evidence/agent-22/round6-gate-matrix.json` | **new** — machine-readable results for all five runs |
| `docs/coordination/agent-evidence/agent-22/round6-*.{log,junit.xml}` | **new** — raw runs (frozen, PR #62 head, proposal patch, combined 80 gates, 171 approval, full suite) |
| `docs/coordination/agent-evidence/agent-22/README.md`, `registry-submission.md` | Round 6 entries |
| `docs/coordination/agent-reports/agent-22-round6-http-secret-matrix.md` | this report |

No production code, shared gate, CI workflow, ADR or other agent's file was touched.
