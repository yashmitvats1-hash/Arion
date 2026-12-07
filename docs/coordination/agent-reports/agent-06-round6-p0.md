# Agent 6 — Round 6 (Issue #79) P0 increment

**Status: INCREMENT PUBLISHED — HOLD / NOT READY.** Local runs only; no CI.

## 0. Branch and ancestry

The work orders are explicit that a `git read-tree` copy is **not** proof of
ancestry and that a session which cannot create a valid descendant must publish
a patch/proposal rather than disguise one as canonical. This session cannot
create branches (push is restricted to `arena/37d122c8-arion`), so the honest
label for this work is:

- **tree-equivalent to the frozen baseline, not an ancestry descendant.**
- base commit `ba3308e`: production/test tree = `5410763` = frozen
  `candidate/reliability-2026-12-05@5c505a4`, plus this branch's
  `docs/coordination/**`.
- P0 increment `eebcb07` (report commit follows).
- The frozen ref was fetched read-only; it is not moved, amended or
  force-pushed. **Agent 1 must decide** whether to adopt `eebcb07` as a patch
  onto a true descendant branch or to re-apply the two commits there.

Environment: `/usr/bin/python3` 3.11, `pytest 9.2.0`, no venv; every probe
prints `arion.__file__` and every before/after pair was captured in a separate
worktree (`/tmp/wt-frozen2` at `5c505a4`) so no result is pooled across trees.

## 1. P0-A — completed external effects replayed (Agent 25 family)

### Reproduced on the frozen baseline

`scripts/probe_r6_effect_replay.py`: a plan of [append `ledger.txt`, read a
missing file]; the read fails every cycle, the goal replans, and the append is
dispatched again.

```
frozen 5c505a4 : external_effects=[1, 2, 3, 4]  replayed=True   exit 1
this tree      : external_effects=[1, 1, 1, 1]  replayed=False  exit 0
```

Evidence `r6-effect-replay-before.txt` / `-after.txt`.

### Fix (`arion/orchestration/engine.py`, `arion/observability/events.py`)

- `_effect_key(step, spec)` = sha256 over **exactly** (capability, action,
  scope, params). Step index, intent text and plan version are excluded — a
  replanned step is a different object asking for the same effect; free text is
  not part of identity. Read-only actions return no key, so reads are never
  reused.
- `_reuse_completed_effect(task, step, spec)` requires a prior **same-goal**
  step with the same key that is `SUCCEEDED` **and** has durable
  `verification.passed` evidence (`_step_verified`). On a match the step is
  satisfied from the receipt: status SUCCEEDED, the prior result copied, a
  `reused_prior_effect` provenance block, and a `step.effect_reused` event.
  Nothing is dispatched and no approval is consumed for a no-op.
- The receipt, not the declaration, is the authority: `retry_safe`/`idempotent`
  say what MAY be repeated, never that it already happened. A step that
  succeeded without verification evidence is not a receipt.

Coverage of Agent 25's triggers (each with the ledger count asserted at 1):

| trigger | test |
| --- | --- |
| later execution failure | `test_verified_append_is_not_repeated_when_the_goal_replans` |
| verification failure | `test_no_replay_when_the_replan_is_triggered_by_a_verification_failure` |
| policy denial | `test_no_replay_when_the_replan_is_triggered_by_a_policy_denial` |
| restart window | `test_verified_append_survives_a_restart_without_replay` |

Positive controls (a different effect must still run):
`test_different_content_still_executes`, `test_different_target_file_still_executes`,
`test_read_only_steps_are_never_reused`, `test_an_unverified_append_is_not_a_receipt`.

**Not covered:** approval-denial and approval-expiry triggers are not tested
here — they need the approval seam and are Agent 21/23/Fresh-11's run. The
mechanism is trigger-agnostic (it fires at dispatch, before authorization), but
that is a claim to verify, not evidence.

## 2. P0-B — credential leakage through wrapped exceptions (Fresh-03 follow-up)

### Reproduced on the frozen baseline

`scripts/probe_r6_http_sink_leaks.py`: a capability raising a nested
`OSError` inside a re-raised `CapabilityError`, both carrying
`https://user:hunter2@api.example.invalid/v1/items?receipt=ARBITRARYVALUE42#frag`
— userinfo, an arbitrary query key that no keyword rule covers, and a fragment.

```
frozen 5c505a4 : sinks_leaked = [episodes, events, reflections, scheduler,
                                 step.error, task.error]      (6 of 8)
this tree      : sinks_leaked = []                            (0 of 8)
```

Evidence `r6-http-sinks-before.txt` / `-after.txt`. The eight scanned sinks are
step.error, task.error, events, episodes, reflections, approvals, recovery and
scheduler.

### Fix (`arion/resource_identifiers.py`, `arion/observability/error_boundary.py`, `arion/capabilities/http.py`)

`scrub_urls(text)` finds every `http(s)://` token in arbitrary text and
replaces it with its `present_resource` form: userinfo dropped, query and
fragment replaced by `?[query omitted]` / `#[fragment omitted]`, scheme, host
and path kept, trailing punctuation preserved. Non-http schemes are left alone.
It is applied:

1. at the capability boundary, to transport failures (`http get failed: …`) —
   the wrapped `OSError` may name a different host than the call;
2. at the engine's error boundary, inside `sanitize_error_text`, so any wrapped
   or re-raised exception that becomes a step/task error, event, episode or
   scheduler row is scrubbed structurally rather than by keyword.

Positive control: `test_the_diagnosis_survives` asserts the operator still sees
`api.example.invalid`, `/v1/items` and `query omitted`.

This closes the two leaks Fresh-03 found in `3fd5c037` (wrapped `OSError`,
propagated `CapabilityError`). I have not run their 41 cases or Agent 18's 11;
that is their independent gate.

## 3. Suite

```
frozen base (before)  : 2801 passed, 3 skipped   exit 0   247s   (round-5 tree)
this tree (after)     : 2815 passed, 3 skipped   exit 0   249s
```

Delta +14: 9 effect-receipt tests, 5 sink tests. Baseline `5c505a4` alone was
2794 passed / 3 skipped. **Local run — not CI, no Actions run for this SHA.**

## 4. Not done (P1 remains open)

- First-call durable terminal goal blocker for denial/skip/unverifiable/in-doubt
  and the `authorization_denied` blocker type (Agent 21) — unchanged.
- Approval lifecycle: TTL, cancellation vs denial vs expiry (Agent 21/16).
- Progress snapshots concordant with persisted rows.
- Retry-declaration integration (`958511d` is not in this tree; the bare
  `spec.retry_safe` reads remain).
- Memory provenance cluster (Agent 24/Fresh-08) — awaiting Agent 3's contract.

## 5. Verdict

**PASS (local, scoped): P0-A and P0-B on this tree.**
**HOLD overall.** No candidate SHA is proposed from this branch; Agent 1 owns
the descendant decision and Agent 28 judges only a frozen SHA.
