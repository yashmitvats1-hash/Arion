# Agent 19 — Round 5: the approval / operator safety contract

**Agent:** 19 — safety, oversight and human-control reviewer
**Issue:** #78 — *Round 5: Reactivate original agents and Fresh validators*
**Assignment:** *"Define the approval/operator safety contract and residual human-control risks; coordinate with Agent 14 and Fresh-03."*
**Date (UTC):** 2026-12-05
**Tested source SHA:** **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** (frozen `candidate/reliability-2026-12-05`)
**My report branch:** `arena/10181e62-arion`
**Environment:** Debian 12 Linux, Python 3.11.2, pytest 9.2.0, editable install, local run only
**CI:** **no GitHub Actions run exists for the frozen SHA.** Nothing here is a CI claim.
**Production code changed by me:** **none.**

**Status labels used throughout:** CONFIRMED (reproduced by me on the frozen SHA) · CONTRADICTED · INCONCLUSIVE · NOT RUN.

---

## 1. Method and scope discipline

Phase A of issue #78 requires each owner to *"record whether each issue is reproduced, contradicted or inconclusive on the frozen SHA"*. I therefore did not reason from my previous branch. I:

1. fetched `candidate/reliability-2026-12-05` and confirmed its SHA is `5c505a41…`;
2. created a **detached worktree at that exact SHA** and ran every probe there with `PYTHONPATH` pointing at the worktree;
3. carried my own F07b gate into the worktree **unmodified** and observed how it behaves against the new tree;
4. read Fresh-03's report (PR #74) and tested its claims independently rather than accepting them.

Every number below is from `5c505a41…` only. I have not pooled counts from other SHAs.

---

## 2. What the candidate changed, and what it did not

`git diff --stat 77dad38 5c505a41 -- arion/` → **31 files, +6325 / −318**. It is a substantial reliability change: `arion/state/outcomes.py` (new, 445 lines), `intents.py` (new), large additions to `models.py` and `store.py`, and a rewritten verification-authority path.

### 2.1 It fixes F19-9 — confirmed

My adversarial gate, unmodified, **XPASSes strict** on the frozen SHA:

```
[XPASS(strict)] F19-9: the approval fingerprint does not bind the ordered resource set,
so an approval granted for dest=A is honoured for dest=B.
```

That is the intended signal: an approval granted for `dest=notes.txt` no longer authorises `dest=secrets.env`. **F19-9: FIXED on the frozen SHA.**

### 2.2 It did not build the operator-facing half of the contract

This is the central result of this report. The fingerprint became resource-aware, but the **approval surface an operator actually reads did not change at all**:

```python
# arion/orchestration/engine.py:3178-3205 on 5c505a41
summary = (
    f"{request.capability}/{request.action} "
    f"{('on ' + str(presentation.display)) if presentation.display else ''} "
    f"(scope={request.scope}, risk={request.risk})"
).strip()
return ApprovalRequest(..., summary=summary[:300], ...)
```

and `ApprovalRequest` on the frozen SHA **still has no `resources` field**:

```python
approval_id, task_id, step_index, goal_id, capability, action, scope, risk,
side_effects, resource_kind, resource, summary, status, requester_actor,
actor_chain, params_keys, fingerprint, decision_actor, decided_at,
expired_at, created_at, updated_at
```

So the engine now *knows* the ordered role set (it hashes it) and the operator is *still shown only the primary role*, rendered by unquoted string concatenation, truncated at 300 characters with no marker.

**F19-3 (approval carries no resources) and the display half of F19-9 are NOT fixed.** The security property improved; the human-control property did not.

---

## 3. Findings on the frozen SHA

All CONFIRMED findings below were reproduced by me at `5c505a41` with standalone probes.

| ID | Severity | Status | One-line |
|---|---|---|---|
| **F19-15** | **HIGH** | **CONFIRMED** | A legal filename forges `(scope=…, risk=…)` in the approval summary |
| **F19-16** | **MED-HIGH** | **CONFIRMED** | `summary[:300]` drops roles and the scope/risk trailer with no ellipsis |
| **F19-17** | **HIGH** | **CONFIRMED** | Weakening `default_verification` / `retry_safe` after approval does not invalidate it |
| **F19-13** | MED-HIGH | **CONFIRMED** | A mutating capability may declare a verification policy that can never succeed |
| **F19-14** | MED | **CONFIRMED** | Resolution accepts two policies that classification rejects: an unresolvable, unbounded IN_DOUBT |
| F19-9 | — | **FIXED** | Resource-set binding landed |
| F19-3 | MED-HIGH | **NOT FIXED** | `ApprovalRequest.resources` still absent |
| F19-5 | MED-HIGH | **NOT FIXED** | No `CANCELLED` outcome; denial is the only exit |
| F19-6 | MED | **NOT FIXED** | TTL defaults to `None`; not exposed by `build_engine` |
| F19-12 | MED | **NOT ADDRESSED** | `strict_skips` default (Agent 27's lane, unchanged) |

### 3.1 F19-15 — the approval summary can be forged (HIGH, CONFIRMED)

Scope resolution and rendering are separate steps, and the renderer interpolates the filename without quoting. A POSIX filename is allowed to contain `) (scope=…, risk=…) (`. Result:

```
authoritative scope : filesystem:write
authoritative risk  : high
summary shown to operator:
    filesystem.write/write on ok.txt) (scope=filesystem:read, risk=low) (x.txt (scope=filesystem:write, risk=high)

SPOOF CONFIRMED: the summary displays a FORGED scope/risk that
contradicts the authoritative fields (scope=filesystem:write).
```

The operator reads `scope=filesystem:read, risk=low` **before** the authoritative trailer. A human approving a high-risk write sees a low-risk read scope first. This is a *display authority* defect: the durable fields are correct, so no policy check can catch it — only the human can, and the human is the target.

Fresh-03 reports the same class (`s03`). I reproduced it independently on the frozen SHA. It is **not fixed** and **not covered by any gate** — my own F07b tests the refusal path, not the display.

### 3.2 F19-16 — truncation is indistinguishable from completeness (MED-HIGH, CONFIRMED)

With a long path the display alone fills the 300-character budget:

```
display len: 300
summary len: 300
contains trailer '(scope=': False
has ellipsis: False
tail: 'dddddddddddddddddddddddddddddddddddddddddddddddddd'
```

The operator is shown a path and **nothing else** — no scope, no risk, no marker that anything was cut. With four roles, `backup` and the trailer vanish while the summary still looks authoritative.

An approval summary that can silently omit the risk level it is asking the operator to accept is not an approval surface.

### 3.3 F19-17 — approval survives a weakening of the safety declaration (HIGH, CONFIRMED)

`_authz_fingerprint` on the frozen SHA is:

```
['action', 'capability', 'params_digest', 'resource', 'resource_fingerprint',
 'resource_kind', 'resource_redacted', 'risk', 'scope',
 'security_relevant_params', 'side_effects']
```

`params_digest` is new and is a genuine improvement — it is the payload binding F07 asked for. But the fingerprint contains **no verification policy, no `trusted_verification`, no `retry_safe`, no `idempotent`, no `reversible`**. Measured:

```
write_verified == non_empty fingerprint : True
retry_safe=False == retry_safe=True    : {} vs {}
```

So the sequence *approve under a strong postcondition → weaken the declaration → the approval is still honoured* is possible. The operator approved one safety requirement and a weaker one executes. Fresh-03 reports this as F03-02 (`v01`, `v02`, `v05`); I confirm the mechanism on the frozen SHA.

**This is the mirror image of F19-9.** F19-9 was "the approval does not bind *which resource*". F19-17 is "the approval does not bind *under what safety conditions*". The first is fixed; the second is open.

### 3.4 F19-13 — a mutating capability can never succeed (MED-HIGH, CONFIRMED)

`classify_verification` demotes any mutating policy not in `trusted`:

```python
if mutating and policy not in tuple(trusted):
    return StepOutcome.UNVERIFIABLE
```

but `policy_is_usable` accepts `non_empty`, so resolution lets a custom mutating capability declare it and execution can never satisfy it. Measured across every known policy:

```
policy           known  semantic  usable -> can reach SUCCEEDED?
append_verified  yes    True      True   -> YES
http_status_ok   yes    True      True   -> YES
non_empty        yes    False     True   -> NO  <-- dead end
schema_keys      yes    False     False  -> NO  <-- dead end
write_verified   yes    True      True   -> YES
```

`non_empty` and `schema_keys` are **accepted at resolution and rejected at classification**. The action mutates the filesystem, is then reported `in_doubt`/`UNVERIFIABLE`, and the task fails with *"outcome unverifiable"*. The side effect happened; the system cannot say so.

**Why this matters for safety:** it converts a *permanent* capability defect into an *unbounded in-doubt* state. An ambiguous mutation is precisely what must not be replayed (rule: unknown means unknown), so every such step becomes permanently un-resumable.

**Mitigation to note in the candidate's favour:** all three production mutating capabilities declare semantic policies (`write_verified`, `append_verified`), and a production `filesystem.write` completes correctly on the frozen SHA:

```
PRODUCTION capability filesystem.write:
  task: completed | step: succeeded | file: HELLO
```

So F19-13 is **latent for the shipped registry and live for any custom capability** — which is the documented extension point. It is a contract defect, not a production outage.

### 3.5 F19-14 — unbounded IN_DOUBT (MED, CONFIRMED)

The same mismatch via the *plan's* explicit policy rather than the registry default:

```
resolve_verification_policy(mutating, explicit non_empty) -> ('non_empty', {}, 'registry')
classify_verification('non_empty', passed, mutating=True, authority='registry') -> UNVERIFIABLE
```

Resolution accepts; classification rejects. Nothing bounds how long a task may sit in this state or how many times it may be retried. Issue #78 asks for terminality; this is a hole in it.

---

## 4. The approval / operator safety contract (the deliverable)

This is the normative section. It is written so that Agent 6 can implement against it and Agent 28 can test it. Each rule states **what must be true**, **why**, and **how it is proven** — a rule with no proof method is a wish.

### C1 — Display authority

> Every field an operator relies on to decide must be rendered from the **authoritative** value, quoted/escaped, and structurally separable from operator-supplied text.

- **Why:** F19-15. Unquoted interpolation lets a filename forge `scope`/`risk`.
- **Proof:** a test constructs a path containing `) (scope=X, risk=Y) (` and asserts the rendered summary contains exactly one `(scope=…)` occurrence, and that its value equals `request.scope`. **Fails today.**

### C2 — Completeness over brevity

> A summary must never silently omit a declared role, nor the scope/risk trailer. If the budget is exceeded, the builder must reserve the trailer and every role *name* first, then elide only *values*, and the truncation must be explicit.

- **Why:** F19-16. Silent truncation is indistinguishable from a complete summary.
- **Proof:** with 4 roles × 102-char values, assert every role name appears, the trailer appears, and an explicit elision marker is present. **Fails today.**

### C3 — Structured approval record

> `ApprovalRequest` must carry the complete ordered resource-role set as data (role, kind, presentation metadata, redaction flag, unresolved roles preserved as `None`), so that no consumer has to parse a human string to learn what was approved.

- **Why:** F19-3. A truncated string cannot be the system of record; the display must be a *view* of structured data, not the only copy.
- **Proof:** assert `request.resources` exists, has one entry per declared role in declared order, and that `summary` is derivable from it. **Fails today.**

### C4 — Binding covers the safety condition, not just the payload

> The approval fingerprint must bind everything the operator's consent depended on: the ordered resource set, the resolved verification policy **and its authority**, `trusted_verification`, and the retry/idempotency/reversibility declarations. Changing any of them after approval must invalidate the approval.

- **Why:** F19-17. Consent given under one postcondition does not extend to a weaker one.
- **Proof:** approve under `write_verified`; mutate the spec to `non_empty`; assert the approval no longer matches. **Fails today.**

### C5 — Every declared policy is actionable

> For a mutating action, `resolve_verification_policy` must never accept a policy that `classify_verification` cannot satisfy. Either reject at resolution (fail closed with a precise diagnostic) or make it satisfiable. No accepted policy may map to an unconditional `UNVERIFIABLE`.

- **Why:** F19-13, F19-14. An accepted-but-impossible policy is an unbounded in-doubt mutation.
- **Proof:** table-driven over every `KNOWN_VERIFICATION_POLICIES` member × mutating; assert `usable ⇒ satisfiable`. **Fails today for `non_empty`.**

### C6 — Explicit stop with distinct attribution

> The operator must be able to withdraw a **pending approval** without denying it, and that action must record *who withdrew it* and that the reason was human, not policy. `DENIED` must not be overloaded for this.

- **Why:** F19-5. A human withdrawing consent must not produce an artefact that reads "Arion's policy refused this work" — that is the F19-2 lesson applied to the human-control path.
- **Proof:** assert a `CANCELLED` (or equivalent) outcome exists; cancel; assert the durable record attributes the withdrawal to the operator and is distinguishable from `DENIED`. **Fails today.**

### C7 — Consent expires

> A pending approval must expire without an external caller asking it to, and the TTL must be configurable at bootstrap with a non-`None` default.

- **Why:** F19-6. An approval that never expires is consent granted to a system that may by then be in a different state.
- **Proof:** set a short TTL; wait; assert status is `EXPIRED` **without** calling `expire_stale_approvals` directly. Assert `build_engine` accepts `approval_ttl_seconds`. **Fails today.**

### C8 — Ambiguity is terminal and visible

> A step that cannot be verified must reach a bounded, terminal state within a defined number of attempts, and the operator must be able to distinguish `failed` / `denied` / `expired` / `cancelled` / `in-doubt` in the CLI and in durable state.

- **Why:** F19-14; issue #78's terminality requirement; Fresh-12's operator-state findings.
- **Proof:** force an unverifiable mutation; assert a bound is reached and each terminal kind is distinguishable in `arion status`-equivalent output.

### C9 — Approval identity is the principal

> The approver and the requester must be distinguishable in durable state, and a decision must be attributable to a specific principal and delegation chain.

- **Why:** Fresh-03's `v04`. If `actor_chain` is not bound at resume, delegation can be laundered through the approval record.
- **Status:** **INCONCLUSIVE** — I did not test this on the frozen SHA. Fresh-03 reports it; I have not reproduced it. Stated as a contract rule with its evidence state labelled honestly.

### C10 — No approval without a display

> An approval request that cannot render its full role set and trailer must **fail closed** rather than present a partial summary.

- **Why:** the whole contract collapses if the fallback for "too long to display" is "display less". An operator cannot consent to what is not shown.
- **Proof:** construct an over-budget approval; assert either a complete (elided-but-labelled) rendering or a refusal — never a silent partial.

---

## 5. Residual human-control risks

Even with C1–C10 implemented, these remain and should not be presented as solved.

| Risk | Why it survives the contract |
|---|---|
| **Consent is point-in-time** | C4 invalidates on declaration change, but not on environmental change (the file the path refers to may be different later). Only re-approval-at-execution or `O_NOFOLLOW`-style identity checks close this. |
| **The operator must read** | C1–C2 make the summary *honest*; they cannot make it *read*. A 300-character summary of a 4-role action is still a lot to ask a human to verify. |
| **Approval is binary** | There is no "approve this resource but not that one" partial consent, so operators approve more than they intend and the system has no way to represent the narrower intent. |
| **Automated approvers** | `AutoApproveHandler` exists for tests. Any deployment using it has no human control at all, and C1–C10 do not detect that. |
| **Denial provenance vs human refusal** | C6 separates `CANCELLED` from `DENIED`, but memory/belief derivation must also stop treating either as evidence about the *world*. |
| **In-doubt mutation is un-resumable** | Correctly refusing to replay an ambiguous mutation means a human must intervene; there is no queue, no alert, no operator surface for "these 12 steps need a decision". |

**The honest summary:** the candidate made approval *bound* (which matters) but not *legible* (which is what the operator has). A tightly-bound approval that displays a forged or truncated scope is arguably worse than a loose one, because it invites trust it has not earned.

---

## 6. Reconciliation with Agent 14 and Fresh-03

| Source | Claim | My verdict on `5c505a41` |
|---|---|---|
| Fresh-03 | F07b shim passes 19 resource-set cases | **CONSISTENT** — my gate XPASSes; resource binding works |
| Fresh-03 | F03-03 role-topology drift reuses approval | **PARTIALLY CONTRADICTED** — my direct retarget is now rejected; their cases use 3–4 roles and subtle topology drift I did not reproduce, so **INCONCLUSIVE** rather than contradicted |
| Fresh-03 | F03-02 stale approval under weakened postcondition (`v01`,`v02`,`v05`) | **CONFIRMED** — F19-17 |
| Fresh-03 | F03-04 summary truncation & delimiter spoofing (`s02`,`s03`) | **CONFIRMED** — F19-15, F19-16 |
| Fresh-03 | Delegation chain not bound (`v04`) | **INCONCLUSIVE** — not tested by me |
| Agent 14 | F07b single-role retarget rejected | **CONFIRMED** (earlier round) and still true; does **not** cover multi-role, which is why Fresh-03 and I both still find defects |
| Agent 14 | F19-5 goal-cancel blocks post-approval execution | **CONFIRMED** — but that is goal cancellation, not approval withdrawal (C6) |

**On my own previous work:** my round-5 report said F07b "is the missing gate". Fresh-03's matrix is materially stronger than my 2-role version — 3–4 roles, duplicate values, role reordering, param↔role promotion, kind changes, spoofing. I am not claiming my gate is sufficient. It is a *floor*; Fresh-03's cases are the ceiling and should be the release gate.

### 6.1 A correction to my own round-5 gate

My positive control `test_legitimate_approval_still_executes` **FAILS on the frozen SHA**:

```
assert 'failed' == 'completed'
```

It is **not** a product regression. It fails because my test-only capability declares `default_verification={"policy": "non_empty"}` on a mutating action — the F19-13 dead end — so the write happens but is classified `in_doubt`. My control discovered F19-13 by breaking. I am recording the test as **needing correction** (it should declare `write_verified`), and the *finding* as the real result rather than filing the failure as a bug in the candidate.

---

## 7. Evidence

| Artifact | Location | Status |
|---|---|---|
| F19-15 spoof reproducer | `/tmp/a19r4/spoof.py` | **not persisted**; output inlined §3.1 |
| F19-16 truncation | `/tmp/a19r4/trunc.py` | **not persisted**; output inlined §3.2 |
| F19-17 stale approval | `/tmp/a19r4/stale.py` | **not persisted**; output inlined §3.3 |
| F19-13/14 policy table | `/tmp/a19r4/f19_13.py`, `f19_14.py` | **not persisted**; tables inlined §3.4–3.5 |
| Production control | `/tmp/a19r4/prodcheck.py` | **not persisted**; `task: completed` inlined §3.4 |
| F07b gate carried to frozen SHA | worktree `/tmp/candtree` | detached at `5c505a41`; XPASS(strict) + control failure inlined §2.1, §6.1 |

Commands used are quoted inline with each result. The frozen SHA's own suite was **not** run by me in full — only `tests/test_verification_authority.py` (**22 passed**), which is not a release claim.

---

## 8. Limitations

- **The frozen candidate's full suite was not run by me.** I ran the verification-authority module and my own gate. Any statement about the candidate's overall suite health is absent by design, not omitted by oversight.
- **No CI.** The frozen SHA has no commit status checks. Nothing here is a CI result.
- **F19-15/16 were reproduced with a synthetic capability** (`filesystem.write` with a forged filename), not with a real on-disk file named that way via the CLI. The path is a legal POSIX name, so the mechanism is real, but the end-to-end CLI path is **NOT RUN**.
- **F19-17 was measured at the fingerprint level**, not by completing a full approve→weaken→resume cycle through the engine. The fingerprint equality is necessary and sufficient for the reuse condition as implemented, but a full-cycle reproduction would be stronger. Classified CONFIRMED on mechanism, **NOT RUN** end-to-end.
- **C9 (delegation) is INCONCLUSIVE** — carried from Fresh-03 without independent reproduction.
- **F19-13 is latent for the shipped registry.** All production mutating capabilities declare semantic policies. I am not claiming a production capability is currently unachievable.
- My earlier round-5 gate has a **known defect** (§6.1) which I am reporting against myself.
- The probes live in `/tmp` and do not persist. Everything needed to reproduce is inlined; they are not claimed to still exist.

---

## 9. Recommended action

**Agent 6 (sole production writer)** — in priority order, each with its gate:

1. **C1 + C2** (display authority and completeness) — highest value, smallest change: build the summary from structured data, reserve the trailer, quote values, mark elision. Gate: F19-15 and F19-16 tests.
2. **C3** (`ApprovalRequest.resources`) — the structured record the display must be derived from. Gate: role-set assertions.
3. **C4** (bind verification policy + trust + retry metadata in the fingerprint) — closes F19-17. Gate: approve-then-weaken rejection.
4. **C5** (every accepted policy satisfiable) — closes F19-13/14. Reject `non_empty` for mutating at resolution.
5. **C6 + C7** (cancel and expiry) — closes F19-5/6.

**Agent 14** — take C4; it is the fingerprint half of our shared area and their single-role tests already cover the payload axis.

**Fresh-03** — their 3–4 role matrix should be the release gate, not my 2-role test; I recommend mine be retained as a floor and theirs as the criterion.

**Agent 16 / Fresh-12** — C6, C8, C9 are operator-state and lifecycle; they own the CLI surface I do not test.

**Agent 28** — do not accept "F07b passes" as approval-boundary coverage. On `5c505a41` the boundary binds resources but the operator surface still displays a forgeable, truncatable summary, and the approval survives a weakening of the postcondition it was granted for.

---

## 10. Verdict

| Item | Verdict | Evidence state |
|---|---|---|
| F19-9 resource-set binding | **FIXED** | CONFIRMED (XPASS strict) |
| F19-3 structured `resources` on the approval | **NOT FIXED** | CONFIRMED (field absent) |
| F19-15 summary spoofing | **PORT AS REQUIREMENT** — blocking | CONFIRMED |
| F19-16 silent truncation | **PORT AS REQUIREMENT** — blocking | CONFIRMED |
| F19-17 stale approval after weakening | **PORT AS REQUIREMENT** — blocking | CONFIRMED (mechanism) |
| F19-13 dead-end verification policy | **PORT AS REQUIREMENT** | CONFIRMED (latent for shipped registry) |
| F19-14 unbounded in-doubt | **PORT PATCH** | CONFIRMED |
| F19-5 approval withdrawal | **PORT AS REQUIREMENT** | CONFIRMED (absent) |
| F19-6 expiry default | **PORT AS REQUIREMENT** | CONFIRMED (absent) |
| C9 delegation binding | **NEEDS MORE EVIDENCE** | INCONCLUSIVE (Fresh-03 only) |
| Human-control risks §5 | **RESIDUAL** — do not present as solved | design position |
| Candidate as a release | **REJECT** | three blocking display/binding findings open |
