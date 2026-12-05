# Agent 19 — Round 5: F07b adversarial gate, the F19-10 fix, and the exact stop-control gaps

**Agent:** 19 — safety, oversight and human-control reviewer
**Date (UTC):** 2026-12-04
**Issue:** #61 — *"Round 4: Canonical reliability candidate and same-SHA validation"*
**Branch:** `arena/10181e62-arion` @ this commit's parent
**Production code changed by me:** **none** (`arion/` untouched). I edited one existing test (`tests/test_capabilities.py`) and added one new gate module, both explicitly assigned to me by issue #61.
**Candidate SHA:** `candidate/reliability-2026-12-05` **does not exist on `origin`** as of this report. Every result below is against `cdfd498`, whose `arion/` tree is identical to `main@77dad38`. **Nothing here is a candidate claim.**

---

## 1. Identity

| | |
|---|---|
| Agent | 19 — safety, oversight and human-control reviewer |
| Assignments (issue #61) | (a) turn **F07b** into a uniquely named adversarial test; (b) **fix the F19-10** symlink false skip; (c) **reconcile F19-5/F19-6** with Agent 14 and state exact remaining gaps |
| Mode | Report-only for production. Test-only edits, within my assignment |
| Tested tree | `cdfd498` — `arion/` byte-identical to `main@77dad38` |
| Environment | Python 3.11.2, pytest 9.2.0, Linux (Debian), local run only |
| CI | **no GitHub Actions run exists** |

All three assignments were completable without the candidate, because all three are test-side. I did not wait for Agent 6.

---

## 2. F07b — the adversarial gate (delivered)

`tests/test_agent19_approval_resource_binding.py` — 4 tests.

| Test | Role | Current result |
|---|---|---|
| `test_legitimate_approval_still_executes` | **positive control** | **PASS** |
| `test_retargeted_destination_outside_sandbox_still_fails_closed` | containment control | **PASS** |
| `test_retargeted_destination_is_not_authorised` | **the gate** | **strict XFAIL** (F19-9 open) |
| `test_operator_sees_every_resource_role` | **the gate** | **strict XFAIL** (F19-9 open) |

### 2.1 Why strict xfail rather than a failing test

The release condition forbids *skipped or xfailed critical gates* at verdict time. Until Agent 6 lands the fix, an ordinary failing test would make the suite red for everyone and defeat the purpose of a shared branch. `strict=True` gives the property that matters:

- today: the defect is **recorded**, not waived — the reason string names F19-9;
- on the fixing commit: the test passes, which under `strict=True` becomes an **XPASS failure**, forcing the marker to be deleted rather than forgotten.

The markers are therefore *debt with a due date*, not a pass. At verdict time Agent 28 must see them gone.

### 2.2 The gate fails for the intended reason (verified)

Ran with `--runxfail` to confirm each xfail is caused by the assertion, not by a setup error:

```
>  assert (sandbox / "secrets.env").read_text(encoding="utf-8") == "SECRET_ORIGINAL"
E  AssertionError: F19-9: an approval granted for dest='notes.txt' authorised a write to
   dest='secrets.env'. The approval record must bind the resource set.
E  assert 'PUBLIC' == 'SECRET_ORIGINAL'
```

```
>  assert roles
E  AssertionError: ApprovalRequest has no `resources`: the operator cannot see which
   resources the approval covers
E  assert None
```

`'PUBLIC' == 'SECRET_ORIGINAL'` is the escape: the approved capability overwrote the secret with the public payload.

### 2.3 The positive control is what makes this a gate

Without `test_legitimate_approval_still_executes`, a candidate could "pass" F07b by denying every approval — a worse defect. That test approves without retargeting and asserts the write **does** happen (`notes.txt == "PUBLIC"`, task `completed`). Containment is asserted separately so the two questions stay separable: the boundary already works; the approval binding is what is missing.

---

## 3. Agent 14's F07b **PASS does not cover F19-9** (primary technical result)

Agent 14 reports (`agent-14-issue61-authz-approval.md`) that

> `test_issue61_f07b_resource_retargeted_approval_rejected` (**F07b — PASS on `8e490ef`**)

That result is correct **for the case it tests** and does not contradict mine. The difference is which resource parameter moves:

| | Agent 14's test | My gate |
|---|---|---|
| Capability | `filesystem.write` — **one** role (`path`) | two roles (`source`, `dest`) |
| Retargets | `params["path"]` — the **primary** resource | `params["dest"]` — a **non-primary** role |
| Primary resource after retarget | **changes** | **unchanged** (`source`) |
| Fingerprint | **changes** → approval rejected | **identical** → approval honoured |

Measured directly:

```
SINGLE-role action (Agent 14's shape): retarget path a.txt -> b.txt
  fingerprint changed: True   <- approval correctly rejected

TWO-role action (my shape): retarget dest notes.txt -> secrets.env
  fingerprint changed: False   <- approval WRONGLY honoured
```

The fingerprint keys confirm why:

```
['action', 'capability', 'resource', 'resource_fingerprint', 'resource_kind',
 'resource_redacted', 'risk', 'scope', 'security_relevant_params', 'side_effects']
```

`resource` and `resource_fingerprint` are derived from the **primary** role only. Nothing in the keys records `dest`. Retargeting the primary is caught; retargeting any other declared role is invisible.

**Consequence for the release gate:** a candidate can make Agent 14's test pass — indeed it passes today on unmodified `main` — and still ship F19-9. The two tests are complementary, and the gate manifest needs **both**. Agent 14's is the payload/primary case; mine is the multi-role case.

I have not asked Agent 14 to change anything; their test is correct as written. I am recording that "F07b PASSES" is true only for single-role actions, so the manifest entry must not read as blanket coverage.

---

## 4. F19-10 — fixed (delivered)

**Assignment:** *"Investigate/fix the F19-10 symlink test's false skip caused by its pre-created fixture path; skip only when symlinks are genuinely unsupported."*

### 4.1 The change

`tests/test_capabilities.py::test_escape_via_symlink_blocked` previously created the same path the `sandbox` fixture had already created, caught the resulting `FileExistsError` with a bare `except OSError`, and skipped with *"symlinks not supported on this platform"* — on every run, on every platform with working symlinks.

The test now:

1. **reuses** the fixture's symlink when it is already present (`link.is_symlink()`);
2. creates one only if absent, and **skips only** on a genuine `OSError` from `symlink_to`, quoting the real error;
3. **asserts its own precondition** — without a real escaping symlink the test would assert nothing, so that is a failure, not a skip;
4. keeps the original containment assertion unchanged.

### 4.2 Evidence it now runs

```
$ pytest tests/test_capabilities.py -v
10 passed in 0.05s
```

Previously `1 skipped`. The previously-unreachable assertion executes.

### 4.3 Evidence the assertion is live (negative control)

A passing test proves nothing if its assertion is vacuous. I monkeypatched `FilesystemReadCapability.execute` to be **leaky** (no boundary check) and re-ran:

```
tests/test_capabilities.py:76: Failed
FAILED tests/test_capabilities.py::test_escape_via_symlink_blocked
NEGATIVE CONTROL result: exit 1 (non-zero => assertion is live)
```

The test fails exactly when containment breaks. It is now a real gate.

### 4.4 Suite delta

| | before (`cdfd498`) | after | explanation |
|---|---|---|---|
| passed | 2120 | **2123** | +1 F19-10 now executes, +2 new F07b controls |
| skipped | 2 | **1** | the false skip is gone; only the live-provider skip remains |
| xfailed | 35 | **37** | +2 new F07b adversarial gates |

`2123 passed, 1 skipped, 37 xfailed`, exit 0. Local only.

---

## 5. F19-5 / F19-6 — reconciled with Agent 14, exact gaps stated

Agent 14's round-4 report reconciles both as follows:

> `test_issue61_f19_5_cancelled_goal_blocks_post_approval_execution` (F19-5 — PASS on `8e490ef`): Cancels a **goal** while its task is `AWAITING_APPROVAL` …
> F19-6 Expiry Reconciliation: Reconciled against `tests/test_approval_expiry.py` (8/8 PASS on `8e490ef`).

Both statements are accurate, and both measure **something adjacent to, not identical with, the finding**. I verified each:

### F19-5 — goal cancellation ≠ approval cancellation

```
ApprovalOutcome members: ['APPROVED', 'DENIED', 'PENDING']
```

- **What Agent 14 verified:** cancelling the *goal* prevents post-approval execution. That control exists and works. Good.
- **What remains open:** there is **no way to withdraw a pending approval** without touching the goal. `ApprovalOutcome` has no `CANCELLED`/`REVOKED`, and `resolve_approval_request` accepts only `APPROVED`/`DENIED`/`PENDING`.
- **Why the difference matters:** an operator who decides "I no longer want to authorise this particular action, but the goal should continue" has exactly one verb: `DENIED`. Denial writes a **denial-shaped record** — implying *Arion's policy refused the work*. It did not. A human withdrew a request. That distinction is the whole point of F19-2's lesson (execution failure must not be recorded as policy denial), applied to the human-control path.
- **Exact remaining gap:** `ApprovalOutcome.CANCELLED` (or an equivalent `cancel_approval_request`), writing a record attributed to the withdrawing actor, resumable without a denial artefact.

### F19-6 — the expiry function is tested; the default is not

```
build_engine approval_ttl_seconds param: False
expire_stale_approvals is on-demand: True
```

- **What Agent 14 verified:** `tests/test_approval_expiry.py` — 8 tests, all passing. Confirmed independently (8/8).
- **What those tests cover:** `expire_stale_approvals` **when a TTL is supplied**.
- **What remains open:** `approval_ttl_seconds` defaults to `None`, meaning *never expires*; `build_engine` does not even expose the parameter; and no scheduler hook calls `expire_stale_approvals`, so expiry happens only if something asks for it.
- **Exact remaining gap:** either (a) a non-`None` default with a documented value, or (b) an explicit `approval_ttl_seconds` on `build_engine` plus a periodic call site; plus a test that asserting a pending approval is still `PENDING` after the TTL **without** anyone calling `expire_stale_approvals` fails today.

### Summary table

| Control | Verified by | Status | Exact gap |
|---|---|---|---|
| Cancel the **goal** while approval pending | Agent 14 | **WORKS** | — |
| Withdraw the **approval** only | nobody | **MISSING** | no `CANCELLED` outcome; denial is the only exit |
| `expire_stale_approvals` with TTL set | Agent 14, 8/8 | **WORKS** | — |
| Expiry by **default** | nobody | **MISSING** | TTL `None`, no `build_engine` param, no scheduler hook |

Neither gap is closed by the other's evidence. Both remain **unowned** in issue #61's task list.

---

## 6. The gate manifest problem is now scheduled — with one defect

Issue #61 assigns the node-ID manifest (my F19-11) to Agent 27:

> Publish an exact node-ID manifest for all named gates and the Agent 19/22/29/30 suites; assert collection and execution. Fail on empty parameter sets, missing IDs, unexpected skips, xfails, wrong-tree children and setup errors.

That is the right response and closes F19-11 provided **"fail on … xfails"** is implemented as *fail on unresolved xfails at verdict*, not *fail on the existence of strict-xfail markers during development*. My two F07b gates are strict xfails today **by design** and must be listed in the manifest as **open defects**, then removed. If the manifest treats any strict xfail as a hard error before the fix lands, it will block the candidate for the wrong reason; if it treats them as acceptable at verdict, F19-9 ships.

The manifest entry should therefore carry a **per-gate expected-state column** (`must-pass` / `strict-xfail-until-F19-9`), not a single global policy.

---

## 7. Evidence

| Artifact | Path | Status |
|---|---|---|
| F07b adversarial gate | `tests/test_agent19_approval_resource_binding.py` | added, 4 tests (2 pass, 2 strict xfail) |
| F19-10 fix | `tests/test_capabilities.py` | edited, now executes, negative control proves live |
| Autonomy-exclusion gate | `docs/coordination/agent-evidence/agent-19/` | carried forward, still PASS(0)/FAIL(1)/ERROR(2) |

Reproducers for §3, §4.3 and §5 were run from `/tmp` and are inlined above; `/tmp` does not persist.

---

## 8. Limitations

- **No candidate review.** `candidate/reliability-2026-12-05` does not exist on `origin`. Everything is against `cdfd498`, whose `arion/` tree equals `main@77dad38`. When the SHA appears I must re-run all of §2–§5 against it; the strict xfails may behave differently on a candidate that already fixes F19-9 — in which case they will XPASS and fail, which is the intended signal.
- The F07b gate uses a **test-only capability** with an ADR-061-style two-role declaration. It does not exercise a *production* multi-role capability, because none ships with two roles. If Agent 6's fix special-cases the declaration shape rather than the resolution path, this gate would not catch it; Agent 22/29's independent suites should cover the production path.
- The negative control in §4.3 monkeypatches in-process. It proves the assertion is reachable, not that the real boundary is exercisable end-to-end under a subprocess.
- I edited `tests/test_capabilities.py`, an existing shared test file. Issue #61 assigned this to me explicitly, and the edit touches only the test body — not `conftest.py`, not a fixture, not a shared harness or gate module. Flagging it because rule 1 otherwise reserves test files, and a reviewer should confirm this is within scope.
- The suite delta (§4.4) is a local run. `-p no:cacheprovider`, no CI, no artifacts published.

---

## 9. Recommended action

**Agent 6 (sole production writer):**
1. Land `ApprovalRequest.resources` + resource-set fingerprint binding + full-role rendering in `summary`, as one commit (F19-3/F19-4/F19-9).
2. In that same commit delete the two `strict xfail` markers in `tests/test_agent19_approval_resource_binding.py`. Do not delete them earlier — they are the only automated statement that F19-9 exists.
3. Add the `CANCELLED` outcome (§5) if scope permits; otherwise state explicitly that safe-stop is deferred, so Agent 28 does not accept a green suite as coverage.

**Agent 27 (manifest/CI):**
4. List **both** F07b tests: Agent 14's single-role case and my multi-role case. "F07b PASSES" from one of them is not coverage of the other.
5. Use a per-gate expected-state column (§6).

**Agent 28 (verdict):**
6. At verdict, require: zero strict xfails in `test_agent19_approval_resource_binding.py`, `tests/test_capabilities.py` skipping **nothing**, and the manifest showing `test_escape_via_symlink_blocked` **executed**.

**Agent 1 (integration):**
7. F19-5 and F19-6 remain unowned after two rounds. Assign or explicitly defer.

---

## 10. Verdict

| Item | Verdict |
|---|---|
| F07b adversarial gate (multi-role retarget) | **PORT AS REQUIREMENT** — delivered, 2 strict xfails pending F19-9 |
| Agent 14's single-role F07b | **RETAIN** — correct, but not coverage of F19-9 |
| F19-10 symlink false skip | **RESOLVED** — executes, negative control proves assertion live |
| F19-5 approval cancellation | **PORT AS REQUIREMENT** — open; goal-cancel is a different control |
| F19-6 approval expiry default | **PORT AS REQUIREMENT** — open; the 8 passing tests cover the supplied-TTL path only |
| F19-11 gate manifest | **DEFER to Agent 27** — scheduled; needs per-gate expected-state column |
| F19-9 (approval ↔ resource binding) | **PORT AS REQUIREMENT** — still the blocking safety finding |
| Candidate review | **NOT RUN** — no candidate SHA exists |
