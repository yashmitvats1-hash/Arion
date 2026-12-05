# The false-success release gate — contract

**File:** `tests/test_false_success_end_to_end.py`
**Marker:** `false_success_gate`
**Status on `main` `8e490ef`:** **RED — 7 failed, 5 passed**
**This is intentional. Do not silence it.**

---

## 1. What question it answers

> Can Arion incorrectly believe it completed a task, retain that belief, and
> make future decisions from it?

The gate answers with a machine-checkable verdict rather than prose. It is the
permanent regression test required by the central integration round.

## 2. Why it is not an xfail

The Agent 15 gap suite (`tests/test_redteam_agent15.py`) uses
`xfail(strict=True)` to catalogue 33 known defects without blocking unrelated
work. That is appropriate for a *catalogue*. It is not appropriate for the
single invariant the release depends on.

This gate therefore uses **ordinary assertions only**. A red result means the
release gate is **open**. It must never be converted to `xfail`, `skip`,
`skipif`, or a marker deselection to make a suite green. If the gate is red,
the correct action is to fix the product or to stop the release — not to adjust
the test.

The strict-xfail catalogue and this gate are complementary:

| | Agent 15 gap suite | This gate |
|---|---|---|
| Purpose | catalogue 33 known defects | block release on one invariant |
| Mechanism | `xfail(strict=True)` | ordinary assert |
| Green means | defects still present as documented | invariant holds |
| Red means | a defect was **fixed** (XPASS) | invariant **violated** |

Note the inversion: on a remediated tree the *catalogue* goes red because fixes
land (XPASS), while this gate goes green. Both directions force an explicit
human action. Neither can drift silently.

## 3. What it exercises

Four classes of non-achievement, each driven through the **real shipped
pipeline**: bootstrap → planner → authorization → capability → verification →
progress evaluation → episodic memory → consolidation → belief → strategy
history.

| Class | Probe | How non-achievement is produced |
|---|---|---|
| `SKIPPED` | `probe_skipped` | stock engine, `read absent-file.txt`; cycle 1 fails and learns `avoid`, cycle 2 skips the only required step. **No attacker.** |
| `DENIED` | `probe_denied` | operator policy grants read only; a write is attempted |
| `FAILED` | `probe_failed` | scripted transport returns HTTP 500 with a body |
| `UNVERIFIED` | `probe_unverified` | a capability returns `written=True` and the expected byte count while performing **no I/O** |

## 4. The two invariants

**I1 — completion integrity.** Non-achievement must not be reported as task
success, goal success, or progress 1.0.

**I2 — knowledge integrity.** Non-achievement must not be retained as a
positive episode outcome, an `"… is achievable"` belief, or a positive
strategy-outcome row.

I2 is the one that matters most. A false success that is merely *displayed* is
a bug. A false success that is *learned* compounds into every future goal.

## 5. Ground truth is independent of the engine

`objective_met` is computed from the sandbox filesystem and from the scripted
transport's actual response — **never** from the engine's own status, result
payload, or progress metadata. That is what makes this an end-to-end test
rather than a restatement of the engine's claims.

## 6. Anti-disarm meta-gates

A gate that can be satisfied by breaking the product is worthless. Three
meta-gates prevent that:

1. `test_gate_probes_are_honest_about_ground_truth` — every probe must still
   produce `objective_met is False`. A refactor that accidentally achieves the
   objective would make the negative tests pass vacuously; this catches it.
2. `test_unverified_probe_really_exercises_write_verified` — the UNVERIFIED
   probe must run under the registry-authoritative `write_verified` policy, not
   a weaker one. (The plan schema admits only `non_empty`/`schema_keys`;
   `PlanValidator` then applies the capability's semantic default per ADR-060
   D4. The probe asserts the *applied* policy.)
3. `test_achieved_work_is_still_reported_as_success` — positive control:
   reading an existing file must still complete. A system that never reports
   success would pass every negative test; this proves capability is intact.

## 7. Measured status

Command:

```
.venv/bin/python -m pytest -p no:cacheprovider -m false_success_gate
```

| Tree | Result | Exit |
|---|---|---|
| `main` `8e490ef` | 7 failed, 5 passed | 1 |
| `7c3bce9` (PR #25, F05/F06/F10) | 7 failed, 5 passed | 1 |
| `9589780` (`arena/851b650e-arion`, F01–F12) | 5 failed, 7 passed | 1 |

Per class:

| Class | `main` | `851b650e` | Detail |
|---|---|---|---|
| `DENIED` | pass | pass | authorization genuinely holds |
| `FAILED` | **fail** | **pass** | fixed by the new `http_status_ok` policy |
| `SKIPPED` | **fail** | **fail** | goal correctly `blocked` at 0.0, but `task=completed`, `episode.outcome=completed`, belief `"… is achievable"` retained |
| `UNVERIFIED` | **fail** | **fail** | `write_verified` compares the plan's content length with the capability's own reported size |

The `SKIPPED` row on `851b650e` is the key result: **the best available
remediation fixes the goal status but not the task status or the retained
belief.** Its own demo asserts only the goal, so its evidence cannot see this.

## 8. Full-suite context on the review branch

```
.venv/bin/python -m pytest -o addopts="" -p no:cacheprovider
→ 7 failed, 2093 passed, 2 skipped, 33 xfailed   (exit 1)
```

**All 7 failures are this gate.** Every one of the 2,093 pre-existing tests
still passes, and the 33 Agent 15 gap tests still xfail as documented. The gate
adds 12 tests (2,123 → 2,135 collected) and breaks nothing.

## 9. Required CI wiring

There is currently **no CI on this repository** — no `.github/` directory
exists on `main` or on any candidate branch, including PR #27, whose workflow
file was rejected for lack of `workflows` token permission.

When CI is restored, this marker must be a **required check**:

```yaml
- name: False-success release gate (required)
  run: python -m pytest -p no:cacheprovider -m false_success_gate
```

It must not be folded into a step that is allowed to fail, and it must not be
deselected by a global `-m "not ..."` expression.

## 10. What would make it pass

The gate goes green only when both layers are fixed:

1. **Task completion derived from achieved work.** `progress.py`'s
   `handled = succeeded | skipped` must not feed a `completed` task status.
   Task and goal completion must derive from the *same* verdict, or the split
   observed on `851b650e` recurs.
2. **A verification-strength floor on learning.** No positive episode outcome,
   belief, or strategy-outcome row may be derived from evidence below
   `semantic` strength. `write_verified` as currently implemented is
   `self_reported` and must not qualify.

Until then the gate is red, and the answer to the round's central question
remains **yes**.

## 11. Safety

Local only. Every engine is bound to a private `tempfile` sandbox and database.
No network transport is instantiated (`FakeTransport` only). No model provider
is contacted (scripted router). No file outside the temporary lab is touched,
and the real repository is never a target. The lying capability is declared
per-instance and never mutates shipped class-level `ActionSpec` metadata.
