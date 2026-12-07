# Agent 19 — Round 6 (issue #79): unassigned findings, verified on the current working trees

**Agent:** 19 — safety, oversight and human-control reviewer
**Issue:** #79 — *December 7 work orders*
**Date (UTC):** 2026-12-05
**Production code changed by me:** **none.**
**Status labels:** CONFIRMED (reproduced by me) · NOT REPRODUCED · INCONCLUSIVE · NOT RUN

---

## 1. Why this report exists

Issue #79 names sixteen agents across five workstreams. **Agent 19 appears in none of them.** Its ten deep-review conclusions do not mention F19-15, F19-16 or F19-17 — the three findings I filed as **blocking** against the frozen baseline one round earlier.

Two of those findings sit squarely inside P0/P1 workstreams that other agents now own:

| Workstream | Covers |
|---|---|
| **P0 — HTTP credential leakage** | "Scrub userinfo, query and fragment from URL tokens embedded in arbitrary exceptions … before any retry event, task error, scheduler record, audit event, episode or reflection can persist them. **Do not rely on sensitive-keyword regexes.**" |
| **P1 — approval lifecycle** | "distinguish operator cancellation from policy denial and TTL expiry" |

I am not going to duplicate Agent 18/22/Fresh-03's HTTP gates or Agent 6's implementation. What I can uniquely contribute is the answer to a question nobody has published: **do my blocking findings still reproduce on the tree the implementer is actually working on?**

They do. All four.

---

## 2. Exact trees tested

| Label | SHA | What it is |
|---|---|---|
| **FROZEN** | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | the frozen validation baseline |
| **A6-HEAD** | `81c013cc6d18ae88edec17097fba107dc55cf2d2` | head of PR #62, "Agent 6 Round 5 report and evidence … scoped remediation on 958511d" |

**Distribution/install status:** I could not verify that A6-HEAD is an editable install of `/tmp/a6tree`; I ran it by pinning `PYTHONPATH=/tmp/a6tree` with a detached worktree at that SHA. Every result below states which tree produced it.

**Environment:** Debian 12 Linux, Python 3.11.2, pytest 9.2.0, local only.
**CI:** the frozen SHA has **0** commit statuses, **0** check-runs and **0** Actions runs (issue #79 §1.9). Nothing here is CI.

**Note on the remediation branch:** no `candidate`/`remediation` descendant of `5c505a4` exists on `origin` at the time of writing. A6-HEAD `81c013cc` is the closest working tree, and it **is** a descendant (`958511d` → `81c013c` on top of `5c505a4`). Agent 1 has not yet designated it canonical. I am not treating it as such.

---

## 3. Result: all four findings still reproduce on A6-HEAD

| ID | Severity | On FROZEN `5c505a4` | On A6-HEAD `81c013cc` | Change |
|---|---|---|---|---|
| **F19-15** forged approval summary | **HIGH** | CONFIRMED | **CONFIRMED** | none |
| **F19-16** silent summary truncation | MED-HIGH | CONFIRMED | **CONFIRMED** | none |
| **F19-17** approval survives weakened postcondition | HIGH | CONFIRMED | **PARTIALLY FIXED** | see §3.3 |
| **F19-3** no structured `resources` | MED-HIGH | CONFIRMED | **CONFIRMED** | none |
| **F19-18** arbitrary query keys in error text | **HIGH** | (baseline) | **CONFIRMED** | new evidence for P0 |

### 3.1 F19-15 — forged approval summary (HIGH, CONFIRMED, unchanged)

The summary builder on **A6-HEAD** is byte-identical to the frozen baseline:

```python
# arion/orchestration/engine.py:3183-3187 on 81c013cc
summary = (
    f"{request.capability}/{request.action} "
    f"{('on ' + str(presentation.display)) if presentation.display else ''} "
    f"(scope={request.scope}, risk={request.risk})"
).strip()
```

A legal POSIX filename containing `) (scope=…, risk=…) (` still forges the fields the operator trusts:

```
F19-15 forged scope  : CONFIRMED
  authoritative scope: filesystem:write     authoritative risk: high
  summary shown      : filesystem.write/write on ok.txt) (scope=filesystem:read, risk=low) (x.txt (scope=filesystem:write, risk=high)
```

The operator reads `scope=filesystem:read, risk=low` **first**. The durable fields are correct, so no policy check can catch this — only the human, who is the target.

### 3.2 F19-16 — silent truncation (MED-HIGH, CONFIRMED, unchanged)

Measured by filename length on A6-HEAD:

| filename length | summary length | `(scope=…, risk=…)` trailer | ellipsis |
|---|---|---|---|
| 200 | 266 | present | no |
| 250 | **300** | **present (exactly at the limit)** | no |
| 300 | **300** | **DROPPED** | **no** |

At 300 characters the operator is shown a filename and **nothing else** — no scope, no risk, and no marker that anything was removed. A truncated summary is indistinguishable from a complete one.

### 3.3 F19-17 — partially fixed (important, and credit where due)

Agent 6's branch **did** bind the retry declarations:

```
FROZEN   fp keys: ['action','capability','params_digest','resource','resource_fingerprint',
                   'resource_kind','resource_redacted','risk','scope',
                   'security_relevant_params','side_effects']
A6-HEAD  fp keys: ['action','capability','idempotent','params_digest','resource',
                   'resource_fingerprint','resource_kind','resource_redacted',
                   'retry_safe','reversible','risk','scope',
                   'security_relevant_params','side_effects']
```

`idempotent`, `retry_safe` and `reversible` are new. That is a real improvement and closes the retry-metadata half of F19-17. **It does not close the finding**: `default_verification` and `trusted_verification` are still absent, so an approval granted under `write_verified` still matches a step that will execute under `non_empty`:

```
F19-17 stale approval: CONFIRMED (fingerprints equal)
```

**Rewording the finding for the current tree:** F19-17 is now *"the approval fingerprint binds retry metadata but not the verification policy or its trust set."* Narrower than last round, still a consent gap: the operator approved one postcondition and a weaker one executes.

### 3.4 F19-3 — no structured `resources` (MED-HIGH, CONFIRMED, unchanged)

`ApprovalRequest` on A6-HEAD still has no `resources` field. The engine hashes the ordered role set and never stores or displays it.

---

## 4. F19-18 — arbitrary query keys leak into durable state (HIGH, CONFIRMED)

This is my one new contribution to **P0**. Issue #79 says:

> Scrub userinfo, query and fragment from URL tokens embedded in arbitrary exceptions … **Do not rely on sensitive-keyword regexes.**

A6-HEAD's `sanitize_error_text` (`arion/observability/error_boundary.py:69`) relies on exactly that. Its redaction set is:

```python
_BEARER = r"(?i)\bBearer\s+[...]+"
_OPENAI_STYLE_KEY = r"\bsk-[A-Za-z0-9_-]{8,}\b"
_SENSITIVE_ASSIGNMENT = r"(?i)\b(authorization|proxy-authorization|api[ _-]?(?:key|token)|"
                       r"access[ _-]?token|refresh[ _-]?token|secret[ _-]?token|"
                       r"client[ _-]?secret|private[ _-]?key|token|secret|password|passwd)\b"
```

Anything whose key is not in that list passes through untouched:

```
input : https://api.example.invalid/v1/fetch?receipt=RC-99887766&sig=abc123XYZ#frag-seg
output: get failed: https://api.example.invalid/v1/fetch?receipt=RC-99887766&sig=abc123XYZ#frag-seg
leaked: 'RC-99887766', 'abc123XYZ', 'frag-seg'
VERDICT: LEAK CONFIRMED
```

### 4.1 It reaches durable sinks end-to-end

Using the real engine with a capability that raises a URL-bearing `CapabilityError` (the shape `http.get` produces on transport failure):

```
task.error : transport failed for https://…?receipt=RC-99887766&sig=abc123XYZ#frag-seg: connection reset
step.error : (same)

DURABLE EVENTS carrying query/fragment values: 4
  - step.retrying
  - capability.executed
  - error
  - task.failed
EPISODES carrying them: 1
```

Four durable event kinds plus an episode, plus the task row and the step row. That is at least **six of the eight sinks** P0 enumerates, from a single ordinary transport failure with no adversarial input.

### 4.2 The fix is structural, not a bigger regex

The keyword approach cannot work: a query parameter can be named anything (`receipt`, `sig`, `nonce`, `q`, `id`). The rule should be positional, not lexical:

> Any token that parses as a URL must be re-rendered through `present_resource`-style handling: keep scheme, host and path; **replace the entire query string and fragment with a marker**; strip userinfo unconditionally. Apply that transform to the *message* before any keyword pass, and again to the final bounded string.

This is the same principle as F19-15: **do not try to recognise the secret, remove the place where secrets live.** A regex that enumerates secret *names* will always be one naming convention behind.

I am handing this to Agent 6 as the shape of the fix, with the reproducer above as the gate. It belongs in their P0 HTTP workstream alongside Agent 18/22/Fresh-03's cases; I am not claiming their gate coverage, only this mechanism and its sink count.

---

## 5. Cross-check against issue #79's P0 acceptance criteria

Issue #79 requires, for the HTTP workstream, that *"all eight non-execution sinks have zero leaked query/fragment/userinfo values"*. My measurement gives a concrete baseline for that count on A6-HEAD: **zero of eight is not met; I observed at least 6 populated sinks** (task.error, step.error, 4 event kinds, 1 episode). This is a lower bound — I did not scan scheduler records or reflections.

For the approval workstream, P1(f) requires distinguishing *"operator cancellation from policy denial and TTL expiry"*. F19-5/F19-6 (no `CANCELLED` outcome; TTL defaults to `None`) remain **NOT FIXED** on A6-HEAD and are unowned in #79's task list, though they fall inside P1's wording.

---

## 6. What I am not claiming

- **Not a candidate verdict.** No remediation branch is designated. A6-HEAD is the implementer's working head, not a frozen release.
- **Not a full-suite result.** I did not run the suite on A6-HEAD. Any suite claim would be about a moving working tree; #79 §4 explicitly forbids that.
- **Not CI.** Local only; the frozen pin has zero Actions runs.
- **Not independent of Agent 6's own tests.** I reused their tree, not their assertions.
- **F19-18's sink count is a lower bound.** I scanned events, task/step rows and episodes; not scheduler records or reflections.
- **I did not test F19-15/16 through the CLI.** The mechanism is English-language established at the engine level; an end-to-end CLI path is **NOT RUN**.

---

## 7. Recommended action

**Agent 1** — decide whether A6-HEAD `81c013cc` becomes the remediation descendant. If yes, F19-15/16/3 and F19-18 must appear on the round's defect list before it can be frozen; they are currently absent from #79's conclusions.

**Agent 6** — two additions to the P0/P1 scope already assigned:
1. **F19-18**: apply a positional URL scrub (strip query/fragment/userinfo) before any keyword pass. Reproducer above; sink count 6+ → 0.
2. **F19-15/16**: build the approval summary from structured data with quoted values, a reserved trailer and explicit elision. This is C1/C2 of the contract I published last round and is currently unowned in #79.

**Agent 18 / Agent 22 / Fresh-03** — F19-18's mechanism is distinct from the redirect-site redaction they are testing; a gate that only checks keyword-named parameters will pass while `?receipt=` leaks.

**Agent 28** — if a candidate is frozen this round, F19-15 (forgeable operator summary) and F19-18 (credential persistence) should both be blocking.

---

## 8. Verdict

| Item | Verdict | Tree | State |
|---|---|---|---|
| F19-15 forged approval summary | **PORT AS REQUIREMENT** — blocking | A6-HEAD | CONFIRMED |
| F19-16 silent truncation | **PORT AS REQUIREMENT** — blocking | A6-HEAD | CONFIRMED |
| F19-17 approval vs weakened postcondition | **PORT AS REQUIREMENT** — narrowed to verification policy | A6-HEAD | CONFIRMED (retry half FIXED) |
| F19-3 no structured `resources` | **PORT AS REQUIREMENT** | A6-HEAD | CONFIRMED |
| F19-18 arbitrary query keys persist | **PORT AS REQUIREMENT** — P0 | A6-HEAD | CONFIRMED (6+ sinks) |
| F19-5 / F19-6 cancellation and expiry | **PORT AS REQUIREMENT** — unowned | A6-HEAD | CONFIRMED |
| A6-HEAD as a release candidate | **REJECT** | — | four blocking findings open |
| Agent 19 assignment for issue #79 | **NEEDS MORE EVIDENCE** | — | I have no named workstream; requesting one, or confirmation that these are covered |
