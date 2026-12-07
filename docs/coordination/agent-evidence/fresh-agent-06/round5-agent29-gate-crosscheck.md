# Fresh-06 — Round 5: cross-check of Agent 29's round-5 harness gates on the frozen pin

**What was run.** Agent 29's `tests/harness/test_pin_harness_integrity.py` (PR #59 at `bec39592`, **not** on the pin) and
Agent 29's 43-line patch `docs/coordination/agent-evidence/agent-29/agent-29-round5-pin-corrections.patch`, both unmodified, on
disposable `git archive` exports of `5c505a413de867d485a53ad8d66da5bd097cb9c2` under `/tmp`. Nothing was written to the repository
and nothing of Agent 29's was edited.
**Environment.** CPython 3.11.2, pytest 9.2.0 from `WORKDIR/pylib` (`PYTHONPATH=<pylib>`), `arion` imported from the tree through the
working directory. **Not CI.** The pin's `addopts` already contains `-q`, so `-vv` was used to see per-test lines.

```bash
git -C /home/user/Arion archive 5c505a413de867d485a53ad8d66da5bd097cb9c2 | tar -x -C /tmp/a29check --one-top-level=base
mkdir -p /tmp/a29check/base/tests/harness
gh api repos/yashmitvats1-hash/Arion/contents/tests/harness/test_pin_harness_integrity.py?ref=bec39592 \
  -q .content | base64 -d > /tmp/a29check/base/tests/harness/test_pin_harness_integrity.py
cd /tmp/a29check/base && PYTHONPATH=<pylib> python3 -m pytest -p no:cacheprovider -vv tests/harness/test_pin_harness_integrity.py
cp -a /tmp/a29check/base /tmp/a29check/patched && cd /tmp/a29check/patched \
  && patch -p1 < agent-29-round5-pin-corrections.patch \
  && PYTHONPATH=<pylib> python3 -m pytest -p no:cacheprovider -vv tests/harness/test_pin_harness_integrity.py
```

## 1. Per-test outcome

| Gate (Agent 29's name) | Pin as shipped | Pin + Agent 29's patch |
|---|---|---|
| `test_symlink_containment_gate_is_not_pre_empted_by_the_fixture` (CH-01) | **FAILED** | PASSED |
| `test_symlink_containment_holds_with_a_fresh_target_name` (positive control) | PASSED | PASSED |
| `test_scheduler_watch_gate_asserts_the_child_actually_started` (CH-02) | **PASSED** | PASSED |
| `test_startup_failure_control_detects_a_dead_child` (positive control) | PASSED | PASSED |
| `test_blocking_child_reads_are_bounded` (CH-03) | **PASSED** | PASSED |
| `test_no_gate_list_uses_the_absorbing_xfail_shape` (RC-6) | **FAILED** | PASSED |
| `test_probe_errors_reach_the_gate_for_every_gate_list` | PASSED | PASSED |
| `test_no_release_gate_skips_on_a_fixture_artefact` (cross-cutting) | **FAILED** | PASSED |
| **Totals** | `3 failed, 5 passed in 0.09s`, exit 1 | `8 passed in 0.06s`, exit 0 |

This reproduces Agent 29's published bidirectional control ("pin as shipped: 5 passed, 3 failed — CH-01, RC-6, false-skip";
"pin + round-5 correction patch: 8 passed").

## 2. The two gates that pass on the defective pin

| Gate | Detector (as written) | Why it passes on the pin | The defect it is meant to guard |
|---|---|---|---|
| `test_scheduler_watch_gate_asserts_the_child_actually_started` | `any(tok in body for tok in ("returncode", "poll()", "attestation", "started", "running"))` over the body of `test_watch_follow_is_read_only` | `running` occurs 4 times in that body, e.g. `len(st.list_work(status="running"))`; the other four tokens occur 0 times | The watch gate never proves the child started: on the pin, with the child dying at startup, the gate reports `1 passed` (my D1; Agent 29's CH-02) |
| `test_blocking_child_reads_are_bounded` | `"deadline" in src or "timeout" in src`, then `"timeout" in src`, over `tests/test_lock_fairness_subprocess.py` | `deadline` occurs 2 times and `timeout` 8 times in the file | A child that dies before its marker leaves the gate in a busy loop (my S1); a live silent child blocks it in `readline()` (S3, S4) — `round5-lock-fairness-read-shapes.md` |

Both gates are therefore constant-true across the defective and the corrected shape: they cannot fail when the defect is present,
so they cannot guard the fix. The same class of defect is catalogued in my phase-1 evidence
(`name-vs-mechanism-mismatches-*.tsv`). The gates are Agent 29's; this file records a measurement, not a change.

## 3. Effect of Agent 29's patch on the two files it touches (same exports)

| Target | Pin as shipped | Pin + patch |
|---|---|---|
| `tests/test_capabilities.py` | `9 passed, 1 skipped` — `SKIPPED [1] tests/test_capabilities.py:53: symlinks not supported on this platform` | `10 passed` — the containment gate executes |
| `tests/test_issue18_audit_regressions.py` | `23 passed, 1 skipped` | `23 passed, 1 skipped` — the empty-parameter-set skip remains, because `UNFIXED_GATES` is still empty |

The patch applies cleanly with `patch -p1` (dry run checked first). I evaluated nothing beyond the runs in this file; whether the
patch is ported is Agent 1's ownership decision (Agent 1's Round-5 record §6.3) and Agent 29's proposal.
