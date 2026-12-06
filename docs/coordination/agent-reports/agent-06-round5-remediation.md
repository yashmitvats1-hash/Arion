# Agent 6 — Round 5 remediation, increment 1 (Issue #78 Phase B)

**Status: INCREMENT PUBLISHED — HOLD / NOT READY.** Not CI. No merge, release,
deployment or ref movement. The frozen validation ref is untouched.

## 0. Where this work lives (coordination blocker, stated plainly)

Issue #78 asks for a remediation branch based on the frozen SHA, or an
equivalent session branch coordinated with Agent 1. This session may only push
`arena/37d122c8-arion`, so the equivalent was done there:

| item | value |
| --- | --- |
| frozen ref | `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2` (fetched read-only) |
| frozen tree | `5410763bd0b46dab426bc28cceed0862cefd1d25` |
| base installed as | `ba3308e` on `arena/37d122c8-arion` — `git read-tree -u --reset origin/frozen-cand` + this branch's `docs/coordination/**` carried forward |
| this increment | `3fd5c03` |
| main | `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged) |

`git ls-remote` confirms the frozen ref exists and is not moved by this work.
No PR is merged; the report is published as a comment on PR #62 because issue
comments return **403** for this token (recorded in
`agent-evidence/agent-06/issue32-comment-attempt.txt`).

Environment: `/usr/bin/python3` 3.11, `pytest 9.2.0` (installed with
`--break-system-packages`; no project venv, no `PYTHONPATH` tricks except where
stated), `arion.__file__` attested in every probe log. No GitHub Actions run
exists for any SHA in this report — nothing here is CI.

## 1. Baseline on the frozen SHA (before any edit)

Command: `python3 -m pytest` (plain; the repository's `addopts` adds `-q`).

```
2794 passed, 3 skipped in 251.03s
exit 0
```

Log: `agent-evidence/agent-06/r5-frozen-base-suite.txt`.

## 2. R5-A6-02 — repeated `run_goal` on refused work (Fresh-04, Agent 21 D5/D6)

**Verdict: NOT REPRODUCED on the frozen SHA.**

`scripts/probe_round5_goal_terminality.py` (5 calls, `allowed_scopes={}`,
so the required `filesystem.read` is refused):

```
call 0: active  1 task  [failed]      step [failed]      (permission.denied)
call 1: blocked 2 tasks [failed,failed] step [failed,skipped]
call 2-4: blocked, 2 tasks, unchanged
RESULT: tasks_created=2 terminal_goal=True unbounded_task_growth=False defect=False
```

The round-4 defect (a skipped REQUIRED step completing the task, then one new
failed task per call) does not exist on this lineage: `_task_completion()`
requires every REQUIRED step SUCCEEDED, and the evaluator blocks on
skipped-only required work. Log:
`agent-evidence/agent-06/r5-goal-terminality-frozen.txt` (probe exits 0).

**Related, confirmed but not changed here:** the goal ends with a
`work_skipped` blocker even though the root cause was a policy refusal
(`permission.denied` on step 0). That matches Agent 21's "goal-level
`authorization_denied` blocker is missing": the refusal is recorded at step
level but not carried into the goal blocker's type/detail. This is a
vocabulary/contract decision (Agent 3 / Agent 21), not something to invent
unilaterally, so it is reported, not implemented.

## 3. R5-A6-01 — HTTP refusal messages carry the exact URL (Fresh-03, HIGH)

**Verdict: PARTLY REPRODUCED — persistence no, source yes.** Fixed.

### Reproduction (frozen tree, attested `arion.__file__`)

```
EXC_TEXT: redirect escaped allowed origin:
  'https://evil.example.invalid/landing?token=SUPERSECRETTOKEN#frag'
  (initial 'https://allowed.example.invalid')
SECRET_IN_EXC: True
```

Command: `HttpGetCapability` with `FakeTransport`, initial URL
`https://allowed.example.invalid/start?token=…`, allowlisted origin redirecting
to `https://evil.example.invalid/landing?token=…`. Evidence:
`r5-redirect-redaction-before.txt`, `r5-redirect-requested-url-before.txt`
(probe exit 1).

### What did NOT reproduce

The engine redacts before anything durable is written. In the full engine path
the stored `step.error` already read
`redirect escaped allowed origin: 'https://evil.example.invalid/landing?token=<redacted> (initial …)'`;
`durable_events`, `task.error` and the observation were clean. The only stored
copy of the secret was the **operator's own goal description**, which is
recorded verbatim by design and is input rather than a redirect-derived value
(the probe reports those kinds separately: `goal.created`, `goal.submitted`).

So the Fresh-03 claim as written — values *persist* in durable state — is not
what I can reproduce on `5c505a4`. The exposure is real but narrower: any
consumer that sees the `CapabilityError` before the presentation pass (operator
traceback, diagnostic sink, supervisor log) receives the secret.

### Fix (`arion/capabilities/http.py`, `3fd5c03`)

All refusal messages now redact at the source through `present_resource`
(ADR-037), keeping origin and path so the operator can still act:

| message | before | after |
| --- | --- | --- |
| redirect escaped origin | `{target!r}` | `https://evil.example.invalid/landing?[query omitted]#[fragment omitted]` |
| policy boundary rejection | `{target!r}` | same display form |
| too many redirects | `{url!r}` | display form |
| malformed URL | `{url!r}` | display form |
| transport failure | `{exc}` raw | `present_resource_reason(...)` against the current URL |

After: `SECRET_IN_EXC: False`, probe exit 0
(`r5-redirect-redaction-after.txt`, `r5-redirect-requested-url.txt`).

### Tests — `tests/test_round5_http_error_redaction.py` (7, all pass)

```
tests/test_round5_http_error_redaction.py::test_redirect_escape_message_carries_no_query_or_fragment
tests/test_round5_http_error_redaction.py::test_policy_boundary_rejection_message_carries_no_query
tests/test_round5_http_error_redaction.py::test_too_many_redirects_message_carries_no_query
tests/test_round5_http_error_redaction.py::test_malformed_url_message_carries_no_query
tests/test_round5_http_error_redaction.py::test_transport_failure_message_carries_no_query
tests/test_round5_http_error_redaction.py::test_successful_fetch_still_reports_the_display_url
tests/test_round5_http_error_redaction.py::test_url_boundary_still_denies_a_foreign_origin
```

Controls: the last two are positive controls (a successful fetch still reports
its display URL + `url_redacted`, and `UrlBoundary` still denies a foreign
origin), and each refusal test also asserts the *diagnosis survives* (host,
path, `query omitted`) — redaction must not turn a refusal into an opaque one.

## 4. Suite after the increment

```
2801 passed, 3 skipped in 247.16s
exit 0
```

Log: `agent-evidence/agent-06/r5-full-suite.txt`. Delta vs baseline: +7
(collected), 0 failures, 0 new skips, 0 xfail. **Local run, not CI.**

## 5. Not done in this increment (reported, not silently dropped)

- **Goal-level `authorization_denied` blocker** (§2) — needs Agent 3/21 to agree
  the vocabulary; the evidence is that a refusal is currently rendered as
  `work_skipped`.
- **Fresh-11 retry duplication** (`arion/orchestration/engine.py` still reads
  bare `spec.retry_safe` at several sites) — not reproduced yet; a probe is the
  next step, not a fix.
- **Fresh-08 memory clusters (13 gates)** — Agent 24's list is larger than one
  increment and touches retrieval policy; no change made.
- **Fresh-06/07 harness and environment** — only sampled here (attested trees
  in every probe); the 86-child inventory is Agent 29's lane.

## 6. Verdict for this increment

**PASS (local, scoped):** R5-A6-01 source redaction, 7 tests, suite green.
**INCONCLUSIVE on the frozen SHA:** Fresh-03's durable-persistence claim.
**NOT REPRODUCED:** Fresh-04/Agent 21 repeated-task terminality.
**HOLD** overall — no new candidate SHA is proposed from this branch until
Agent 1 designates one and the remaining lanes report.
