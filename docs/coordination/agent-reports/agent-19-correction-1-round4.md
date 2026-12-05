# Agent 19 — Round 4, correction 1: F19-10 severity revised, and a sharper finding

**Date (UTC):** 2026-12-04
**Supersedes:** the F19-10 severity statement in `agent-19-gate-bypass-review-round4.md` §5 and its risk row in §13.
**Rule applied:** work-order rule 11 — dated correction appended, original text left in place.

---

## 1. What I got right

`tests/test_capabilities.py::test_escape_via_symlink_blocked` **has never executed**. `conftest.py:68` creates `repo/escape.txt`; the test then calls `symlink_to` on the same path, which raises `FileExistsError`, caught by `except OSError` and reported as *"symlinks not supported on this platform"*. That is verified and stands.

---

## 2. What I got wrong — severity, and novelty

I filed F19-10 as a **new** MEDIUM finding. Both parts are wrong, for the same reason: **Agent 27 already found it, documented it, built a replacement, and gated it.**

`tests/test_ci_reproducibility_contract.py` on `arena/d5a28be7-arion` contains:

- `test_junit_gate_separates_skip_from_xfail_and_catches_silent_symlink_skip` — proves an unexpected skip is flagged (`rc == 1`).
- `test_filesystem_read_symlink_escape_actively_blocked` — an **active** replacement that deliberately avoids the fixture: a fresh `escape_fresh.txt` in a dedicated root, "does NOT swallow `FileExistsError`", asserting `CapabilityError` matching `escapes sandbox`.

Its docstring names the exact defect I "found":

> `tests/test_capabilities.py::test_escape_via_symlink_blocked` currently skips on Linux because `conftest.py`'s `sandbox` fixture already creates `escape.txt`, causing `FileExistsError` to be caught by `except OSError`.

I independently reproduced that root cause, but **it was not news**. My claim to have found it is withdrawn.

### 2.1 I verified the replacement actually works

Extracted and executed the assertion body directly:

```
PASS: CapabilityError raised -> path escapes sandbox: 'escape_fresh.txt'
PASS: message matches Agent 27's `match="escapes sandbox"`
```

So Agent 27's compensating control is real, not documentary. The symlink-containment behaviour **is** actively verified on that branch, independent of the broken test.

**Revised F19-10:** not a new finding. A **duplicate report of a known, already-compensated harness defect**. Severity **LOW** on `d5a28be7`, and it disappears entirely if that replacement suite lands in the candidate.

---

## 3. The sharper finding underneath (F19-12, MEDIUM)

The correction reveals something better. Agent 27's CI workflow makes the correct behaviour **opt-in**:

```yaml
strict_skips:
  description: "Drop legacy [NOTSET] and test_escape_via_symlink_blocked allowlist entries..."
  required: false
  default: false          # <-- the default
  type: boolean
```

and when `strict_skips != true`, the full-suite gate is invoked with three allowlisted skips:

```
--allow-skip "tests.smoke.test_live_provider::test_live_provider_full_path"
--allow-skip "tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET]"
--allow-skip "tests.test_capabilities::test_escape_via_symlink_blocked"
```

### 3.1 Why this matters

A **default** run — including the first run anyone triggers on a candidate SHA, and any run Agent 28 inspects without knowing to set the input — silently tolerates a known-broken security test. The compensating suite only counts if it is in the candidate and executed; the allowlist counts regardless.

The workflow's own comment is candid about one of these:

> `[NOTSET]` = "Empty UNFIXED_GATES harness placeholder on branches where all 12 Issue #18 defects have been promoted to FIXED_GATES"

An **empty parameter set** excused by default is precisely what issue #45 forbids: *"Preserve the original issue-18 gates F05–F12 (including the F11 gate; no empty parameter sets or silent skips)."*

### 3.2 The asymmetry

| Run | Broken symlink test | `[NOTSET]` placeholder |
|---|---|---|
| default (`strict_skips: false`) | excused | excused |
| `strict_skips: true` | must drop the allowlist → must be fixed or fail | same |

The safe configuration exists and is correct. It is simply **not the default**, and nothing in the workflow forces a release-gate run to use it.

### 3.3 Smallest safe change

Three options, cheapest first:

1. **Flip the default to `true`** and make the relaxed mode the explicit opt-in (`strict_skips: false` → `lenient_skips: true`). A gate should fail closed by default; a permissive gate should be the thing you have to ask for.
2. Alternatively, require `strict_skips == true` whenever `release_gate == true`, so a release run cannot be lenient even by accident.
3. At minimum, make the workflow **fail** if `release_gate == true and strict_skips == false`, rather than silently proceeding.

Option 2 is the smallest change that cannot be forgotten: it binds the two inputs so the lenient path is unreachable from the release path.

This is Agent 27's file and Agent 27's decision. I am reporting, not editing `.github/`/`docs/ci/`.

---

## 4. Revised severity and risk

| ID | Was | Now | Reason |
|---|---|---|---|
| F19-10 | MEDIUM, new finding | **LOW, duplicate** | Agent 27 found it first and shipped an active replacement I verified |
| F19-12 | — | **MEDIUM, new** | The strict path that catches F19-10 is **opt-in and defaults to off** |

Unchanged and still standing: **F19-9** (approval not bound to resources), **F19-11** (no node-ID gate manifest), **F19-7** (F05/F06 can skip — though Agent 27's zero-wildcard allowlist materially reduces this; see §5).

---

## 5. Credit where the review is better than mine

Two of my three harness concerns are already handled by Agent 27 on `d5a28be7`:

- **F19-7 (F05/F06 vanishing):** the workflow allowlists **exact node IDs only, zero wildcards**, with an explicit comment: *"zero wildcards so F05/F06 or any other Issue #18 probe can NEVER silently skip"*. An unexpected F05 skip fails the gate (`rc == 1`, proven by `test_junit_gate_separates_skip_from_xfail_and_catches_silent_symlink_skip`). **F19-7 severity drops to LOW on that branch** — it remains a live risk only in a workflow without this allowlist mechanism, which is why the check in my report should still be adopted by anyone re-creating CI configuration.
- **F19-10:** found, documented, replaced, verified by me (§2.1).

My report's remaining unique contributions this round are **F19-9**, **F19-11**, **F19-12**, and the **autonomy-exclusion gate**. That is a smaller contribution than my first draft implied, and it is the accurate one.

---

## 6. Method note — why I made this error

I reviewed the gate set from `main` and my own branch. Agent 27's work lives on a different branch I had not read when I wrote §5. The work order's own rule anticipated this: *"[report] only after reading the current state of the relevant files"* — and the "current state" of CI is spread across `docs/ci/ci.yml` on `arena/d5a28be7-arion`, not on `main`.

**Consequence for the candidate:** F19-12 is only fixable once the candidate carries Agent 27's workflow. If the candidate ships without it, the default-lenient problem does not exist — because there is no gate at all, which is worse. Either way, `"[NOTSET]"` excused by default is incompatible with issue #45's "no empty parameter sets".

---

## 7. Registry delta (issue #32 not writable — recorded here and in PR #58)

- F19-10: MEDIUM/new → **LOW/duplicate** (Agent 27 priority)
- F19-7: MEDIUM → **LOW on `d5a28be7`** (zero-wildcard allowlist), unchanged warning for other CI configs
- F19-12: **new MEDIUM** — `strict_skips` defaults to `false`; release gate can run lenient
- Verified: Agent 27's replacement assertion executes and passes (`PASS: CapabilityError raised -> path escapes sandbox: 'escape_fresh.txt'`)
