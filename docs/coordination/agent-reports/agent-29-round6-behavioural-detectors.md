# Agent 29 — Round 6: replacing two token-blind detectors, and a round-5 verdict I got wrong

**Agent:** 29 (test-harness integrity / false-green auditor)
**Issue:** #79 — "December 7 work orders"
**Assigned workstream:** P1 — "Fix false-green tests, subprocess hangs and CI manifest"
**Branch:** `arena/b5b8fb28-arion` (base `77dad38ed05e4992a471f86c205a626e96ab81a0`)
**Frozen source SHA under test:** `5c505a413de867d485a53ad8d66da5bd097cb9c2`
(tree `5410763bd0b46dab426bc28cceed0862cefd1d25`, `candidate/reliability-2026-12-05`)
**Environment:** Linux sandbox, `/tmp/venv` (`pytest 9.2.0`), `arion` editable-installed,
disposable pin copies extracted by `git archive refs/remotes/origin/pin`.
**Production edits:** none. **Shared-gate edits applied to the pin:** none.
Deliverables are a report, two evidence artifacts and **one own-namespace test file**.

---

## 0. Release decision

**HOLD / NOT READY — unchanged.** Nothing below is a release verdict. A local
pytest run is not CI. Every count in this report comes from exactly one SHA and
one environment, and counts from different trees are never pooled.

---

## 1. What Issue #79 item 7 asked

> Agent 29/PR #59 and Fresh-06/PR #65 independently confirmed the symlink false
> skip, CLI-watch passing when its child never starts, the xfail absorption
> hatch and unbounded reads; **Fresh-06 found two of Agent 29's eight detector
> gates pass on the defective pin because they match superficial text tokens.
> Fix detectors to prove behavior, not source keywords.** Rank child-import
> attestation; do not blindly add it to all 86 children.

Fresh-06 was right. I reproduced the criticism exactly, found the two gates, and
found something worse than the criticism: **one of my round-5 verdicts was wrong.**

---

## 2. Reproducing the criticism: which two gates, and exactly why

Command, on a disposable pin copy at `/tmp/pw`:

```
PYTHONPATH=/tmp/pw /tmp/venv/bin/python -m pytest \
  tests/harness/test_pin_harness_integrity.py -p no:cacheprovider -v
```

On the defective pin the round-5 file reported **5 passed / 3 failed**. The three
that correctly went red were the symlink, xfail-shape and skip-audit gates. The
five that passed included the two now under indictment:

| # | Gate | Why it passed on a defective tree |
|---|---|---|
| **CH-02** | `test_scheduler_watch_gate_asserts_the_child_actually_started` | matched the token `running`, which occurs **only inside dead code**: `len(st.list_work(status="running")) if False else ...` |
| **CH-03** | `test_blocking_child_reads_are_bounded` | asserted `"deadline" in src` — and the defective reader **really does contain the word `deadline`** |

### 2.1 The blindness is worse than "passes on the pin"

A gate that merely passes on the pin might still be lenient rather than blind.
So I built a mutant that is drastically *worse* than the pin and asked the gate
again (`/tmp/blind`):

* **MUT-B2** inserted a genuine unbounded blocking wait (`proc.wait()`, no
  timeout) into `tests/test_lock_fairness_subprocess.py`.
* The CH-03 gate **still passed.** A detector that cannot fail when the exact
  named defect is injected is not a detector; it is a comment.

```
1 failed, 1 passed, 6 deselected    # CH-02 went red on the gutted test;
                                    # CH-03 stayed green on an injected unbounded wait
```

### 2.2 CH-02 reconfirmed end-to-end on the pin

Independent of token matching, I rebuilt the scenario: copy the tree, patch
`arion/interfaces/cli.py` so `main()` raises immediately, run the real gate.

```
tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only
.                                                                        [100%]
1 passed in 2.13s
```

**A CLI that cannot start yields `1 passed`.** CH-02 stands, and it is not a
text-matching artefact.

---

## 3. Correction to my own round-5 verdict (self-correction, HIGH)

Round 5 reported CH-03 as **"CONFIRMED (narrow), Severity Low; reported hang NOT
REPRODUCED"**, on the evidence that `_read_json` has a `deadline` and that a
killed worker produced a clean failure in 0.7 s.

That reasoning was circular in the same way the gate was: **I accepted the
presence of the word `deadline` as evidence of bounding.** It is not. The pin's
reader is:

```python
def _read_json(proc, timeout=90):
    lines = []
    deadline = time.time() + timeout
    while time.time() < deadline:
        line = proc.stdout.readline()     # <-- blocks with no bound of its own
        ...
```

The deadline is evaluated only **between** `readline()` calls. If the child is
alive and silent, `readline()` never returns, so the deadline is never consulted.
I tested all three shapes required by my own P1 row:

| Case | Pin `_read_json` | Corrected reader |
|---|---|---|
| dead **before** marker | `AssertionError` in 0.0 s | returns cleanly, ~2 s |
| dead **after** marker | `AssertionError` in 0.0 s | returns cleanly, ~2 s |
| **live, silent** child | **HARD HANG — killed at 12 s, never returned** | `AssertionError` in **2.00 s** |

```
case            PIN _read_json                    CORRECTED (selector)
dead_before     RAISED AssertionError ...         RETURNED {..., 'lines': []}
dead_after      RAISED AssertionError ...         RETURNED {..., 'lines': []}
live_silent     !!! HARD-HANG (no return) !!!     RETURNED {..., 'lines': []}
```

**Revised verdict: CH-03 is CONFIRMED, Severity HIGH (was Low), and the hang IS
REPRODUCED** for the live-silent-child case. Fresh-06's exit-124 report is
consistent with this; my "narrow" reading was the error.

I also found the correction is larger than a `select()` call. Even with the wait
bounded, the pin's clean-up path `proc.wait(timeout=5)` raises `TimeoutExpired`
when the child is still alive — a second unbounded assumption. With both fixed:

```
dead_before  AssertionError in 0.02s
dead_after   AssertionError in 0.02s
live_silent  AssertionError in 2.00s     # bounded, raises the intended error
```

---

## 4. The fix: detectors that execute the gate instead of reading it

`tests/harness/test_pin_harness_integrity.py` — my own file, no shared file
touched — now carries three behavioural helpers:

* `_sandbox(tmp_path)` — copies the tree under test and drops a `sitecustomize.py`
  that puts that copy at the head of `sys.path` **in every child process**, so an
  injected defect is the one actually executed.
* `_gate_outcome(root, nodeid, timeout)` — runs one gate inside the mutant tree and
  decodes the summary into `GREEN / RED / HANG / SKIP / XFAIL / NO-OP`.
  **A skip is deliberately not a pass** — that conflation is the subject of this
  audit, and the first version of this helper made exactly that mistake
  (`UNCLEAR(rc=0)` on a 0-passed run). No `-q` is passed, because `addopts`
  already carries one and `-qq` suppresses the summary.
* `_run_gate_against_mutant(...)` — mutates the product file, runs the gate, and
  returns its verdict; the gate then asserts the verdict is **RED**.
* `_probe_child_read_cases()` — runs `_read_json` itself against all three defect
  shapes with a hard subprocess timeout, so `HANG` is an observable outcome.

The two rewritten gates no longer mention source text at all.

---

## 5. Bidirectional control (the point of the exercise)

| Tree | CH-02 gate | CH-03 gate | Full 8-gate file |
|---|---|---|---|
| **Defective pin `5c505a4`** | **RED** (gate reports `GREEN` under a dead CLI) | **RED** (`live_silent` → `HANG`) | **5 failed / 3 passed** |
| **Pin + round-5 + round-6 corrections** | **GREEN** | **GREEN** | **8 passed** |

Exact messages produced on the defective pin:

```
CH-02: with the CLI forced to raise at startup the watch gate still reported GREEN.
CH-03: reading a LIVE but silent child returned HANG.
       The pin's _read_json checks its deadline only BETWEEN blocking readline()
       calls, so a child that never writes wedges the gate forever.
```

The corrections were then validated on a **clean** pin copy so the patch is not
self-referential:

```
$ patch -p1 --dry-run < agent-29-round6-child-startup-and-read-bounds.patch
checking file tests/test_cli_scheduler_watch.py
checking file tests/test_lock_fairness_subprocess.py
$ patch -p1 < round5.patch && pytest tests/harness/test_pin_harness_integrity.py
........                    8 passed in 2.90s
```

### 5.1 The corrected gates still pass as real tests

A correction that breaks the gate it repairs is not a correction. On the
corrected tree, the two repaired gate files run as ordinary tests:

| File set | Result |
|---|---|
| `test_cli_scheduler_watch.py` + `test_lock_fairness_subprocess.py`, pin (baseline) | **7 passed** in 11.11 s |
| same two files, corrected | **7 passed** in 10.28 s |

---

## 6. Child-import attestation ranking

Full artifact: `docs/coordination/agent-evidence/agent-29/agent-29-round6-child-attestation-ranking.md`.

Measured on the pin from my own commands — **30** test files spawn a child;
**4** are attestation-aware; **26** are not. *(Fresh-06's 86-nodes-across-29-files
is a different predicate; I do not pool it with my count.)*

Adopted rule:

> Attest child import **iff** a child imports `arion` **and** the gate's PASS
> could be produced by a child that imported a different tree. Otherwise require
> startup + exit-status proof instead.

* **Tier A (attestation required):** `test_issue18_audit_regressions.py`,
  `test_f10_child_import_attestation.py`, `test_f10_crash_recovery_verification.py`,
  `test_round3_release_gates.py`, plus any gate asserting the **absence** of a
  durable effect after a child runs.
* **Tier B (startup/exit proof required, attestation optional):**
  `test_lock_fairness_subprocess.py`, `test_cli_scheduler_watch.py`.
* **Tier C (not justified):** children used only to build fixtures, where the
  gate asserts on parent-side observations.

CH-02 is the clearest instance of why "absence" gates belong in Tier A: a child
that never started is the *ideal* way to produce the absence being asserted.

---

## 7. Status table

| ID | Verdict | Severity | Evidence |
|---|---|---|---|
| CH-02 detectors token-blind (watch gate) | **CONFIRMED** | High | gate reports `GREEN` under dead CLI; pin gate itself `1 passed` in 2.13 s |
| CH-03 detectors token-blind (read gate) | **CONFIRMED** | High | gate passes with a fresh unbounded `proc.wait()` injected |
| **CH-03 severity revision** (was Low/"NOT REPRODUCED") | **CORRECTED** | High | live-silent child → hard hang at 12 s on pin; 2.00 s bounded when corrected |
| Detector correction, bidirectional | **PASS** | — | pin 5F/3P → corrected 8P; gate files 7 passed both ways |
| Attestation ranking | **PASS (artifact)** | — | 30 spawners / 4 attesting / 26 not, measured on pin |
| Round-5 symlink + xfail gates | **unchanged, still valid** | High | round-5 patch re-applies cleanly to the pin |

**NOT RUN:** shared test corrections (see §8). **No CI exists** for `5c505a4`:
0 commit statuses, 0 check-runs, 0 Actions runs.

---

## 8. Blocker: path-specific permission has not been granted

Issue #79 §3 requires Agent 1 to grant **path-specific** permission before I
touch shared tests. I checked PR #63 before starting; Agent 1 has published
coordination notes but **no path-level permission naming my permitted changes**.

Therefore, by the "no production work on an unverified branch" and "publish a
patch rather than disguise it" rules, the corrections are delivered as a
**patch against the frozen pin**, not applied to shared files:

`docs/coordination/agent-evidence/agent-29/agent-29-round6-child-startup-and-read-bounds.patch`
(90 lines, two files, `patch -p1` dry-run clean on a clean pin copy).

Requested permission, precisely:

1. `tests/test_cli_scheduler_watch.py` — add startup banner read, `poll() is None`
   assertions, and expected-exit-status assertion to
   `test_watch_follow_is_read_only`. No other change in the file.
2. `tests/test_lock_fairness_subprocess.py` — bound `_read_json`'s wait with
   `selectors` and replace the unbounded clean-up `proc.wait(timeout=5)` with
   terminate→bounded-wait→kill. No other change in the file.

Not requested and not touched: `tests/conftest.py`, shared gate lists,
`.github/**`, `pyproject.toml`.

---

## 8.1 Pre-existing failures on my own branch (not caused by this round)

Running `tests/harness/` on my branch surfaced 21 failures that were **already
present at `bec3959`**, before any round-6 change:

| Tree | `tests/harness/` result |
|---|---|
| clean `bec3959` (round-6 change stashed) | **21 failed / 1142 passed** |
| `bec3959` + round-6 change | **23 failed / 1140 passed** |

The delta is exactly my two strengthened gates, and they fail **because the
defects are genuinely present on my branch** — this branch carries the harness
gates but not the corrections they now correctly demand (the corrections are
patched against the pin, pending Agent 1's permission, §8):

```
CH-02: with the CLI forced to raise at startup the watch gate still reported GREEN.
CH-03: reading a LIVE but silent child returned HANG.
```

So the +2 is the intended, correct behaviour, not a regression. The **21
pre-existing failures are not mine and I have not fixed them**; they are in
`tests/harness/test_subprocess_gate_integrity.py` (stderr-attestation and
`rc==1` message gates) and belong to earlier rounds' scope. I flag them here
rather than silently absorbing them, because an unexamined 21-failure harness is
exactly the kind of thing that becomes tomorrow's false green. They are **NOT
RUN to resolution** in this round.

---

## 9. Limits of this report

* Counts are from the pin and my sandbox only. **No CI**, so no Actions
  confirmation exists for any claim here.
* Fresh-06's numeric results are cited as Fresh-06's, not reproduced by me. I
  independently reproduced the *shape* of CH-02/CH-03, which is the claim that
  matters for my row.
* The strengthened gates take ~3 s when green and ~9 s when red; they spawn
  child processes and copy the tree. That cost is the price of behavioural proof
  over text matching, and it is deliberate.
* `_sandbox` relies on `sitecustomize.py` for path shadowing. It was verified to
  shadow the editable install on this environment; another environment should
  re-verify before trusting a green.
* The 26 non-attesting spawners were ranked, **not** audited one by one. Tier C
  is an argument, not a per-file proof.
