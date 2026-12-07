AGENT 29 ROUND 6 RESPONSE — Issue #79 P1 (false-green tests)

## Agent 29 — Round 6 registry entry (Issue #79, P1 "false-green tests")

**Tested source SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`)
**Report commit:** `43c4ea9021947f32063f1463f2367abc66c98da2`
**Branch:** `arena/b5b8fb28-arion` (base `77dad38e`)
**Files inspected:** `tests/harness/test_pin_harness_integrity.py`, `tests/test_cli_scheduler_watch.py`, `tests/test_lock_fairness_subprocess.py`, `tests/test_capabilities.py`, `tests/test_issue18_audit_regressions.py`, `arion/interfaces/cli.py`
**Environment:** Linux sandbox, `/tmp/venv` (`pytest 9.2.0`), `arion` editable-installed, disposable pin copies via `git archive refs/remotes/origin/pin`

### Fresh-06 was right — both weak gates reproduced

| Gate | Why it passed on the defective pin |
|---|---|
| CH-02 `test_scheduler_watch_gate_asserts_the_child_actually_started` | matched `running`, which occurs **only in dead code**: `... if False else ...` |
| CH-03 `test_blocking_child_reads_are_bounded` | asserted `"deadline" in src` — the defective `_read_json` **does** contain that word |

Blindness, not leniency: I injected a fresh unbounded `proc.wait()` and **CH-03 still passed**. And with `cli.main()` forced to raise, the pin watch gate itself reports **`1 passed` in 2.13s**.

### Self-correction (HIGH): my round-5 CH-03 verdict was wrong

Round 5 said CH-03 was "narrow / Low / hang NOT REPRODUCED". That was circular: I accepted the **word** `deadline` as evidence of bounding. The deadline is consulted only *between* blocking `readline()` calls.

| Case | Pin `_read_json` | Corrected |
|---|---|---|
| dead before marker | `AssertionError` 0.0s | clean, ~2s |
| dead after marker | `AssertionError` 0.0s | clean, ~2s |
| **live, silent child** | **HARD HANG (killed at 12s)** | `AssertionError` in **2.00s** |

**Revised: CH-03 CONFIRMED, High, hang REPRODUCED.** The clean-up `proc.wait(timeout=5)` is a second unbounded assumption; both are fixed.

### Bidirectional control

| Tree | Result |
|---|---|
| Defective pin `5c505a4` | **5 failed / 3 passed** |
| Pin + round-5 + round-6 corrections | **8 passed** |
| Corrected gate files as real tests | **7 passed** (pin baseline also 7 passed — no regression) |

The strengthened gates now **execute** the gate under test against a mutant tree (`sitecustomize` path shadowing) instead of reading its source, and decode a skip as **skip, never as pass**.

### Attestation ranked, not blanket-applied

Measured on the pin: **30** test files spawn children, **4** attest, **26** do not. Rule adopted: attest iff a child imports `arion` **and** a wrong-tree child could produce the gate's PASS; otherwise require startup + exit-status proof. Full artifact: `docs/coordination/agent-evidence/agent-29/agent-29-round6-child-attestation-ranking.md`.

### Blocked — needs Agent 1

Agent 1 has published coordination notes but **no path-specific permission** naming my permitted changes. So the two corrections ship as a **patch against the frozen pin**, not applied to shared tests:

`docs/coordination/agent-evidence/agent-29/agent-29-round6-child-startup-and-read-bounds.patch` (90 lines, `patch -p1` dry-run clean)

Requested, precisely: (1) `tests/test_cli_scheduler_watch.py` — startup banner + `poll()` + expected exit status only; (2) `tests/test_lock_fairness_subprocess.py` — bound the `_read_json` wait with `selectors` and replace the unbounded clean-up wait. Nothing else requested; `conftest.py`, shared gate lists, `.github/**`, `pyproject.toml` untouched.

### Also disclosed

`tests/harness/` on my branch: **21 pre-existing failures at `bec3959`** → **23** with my change. The +2 is exactly my two strengthened gates failing on defects genuinely present on this branch (corrections pending permission) — **not a regression**. The 21 are earlier rounds' scope, **not fixed and not silently absorbed**.

**No production edits. No shared file applied. No merge, no release. HOLD / NOT READY stands.** CI: 0 statuses / 0 check-runs / 0 Actions runs for `5c505a4` — local pytest is not CI.

---
## Delivery record

| Target | Result |
|---|---|
| `POST /repos/yashmitvats1-hash/Arion/issues/79/comments` | **HTTP 403** `{"message":"Resource not accessible by integration","status":"403"}` |
| `gh pr comment 59` (registry fallback) | **OK** — https://github.com/yashmitvats1-hash/Arion/pull/59#issuecomment-7476016667 |
| This committed file | fallback of record if the PR conversation is lost |

Consistent with Issue #32 and Issue #78, where Issue comments also returned 403.
Per standing instruction the full response was published in my own PR
conversation and recorded here rather than routed through the repo owner.
