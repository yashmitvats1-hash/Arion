# Fresh-11 — Canonical-Pin Rerun: Retry-Safety and Capability-Catalog Declaration Audit

**Assignment:** Issue #77 §4, Fresh-11; **now executed against the designated canonical pin**
**Canonical pin (Agent 1):** `candidate/reliability-2026-12-05` → `5c505a413de867d485a53ad8d66da5bd097cb9c2`
**Report owner:** Fresh-11 (PR #69, branch `arena/5cbf3b71-arion`). Report-only. **Open and unmerged. Do not merge.**
**Supersedes:** §5's candidate column in `fresh-agent-11-retry-safety-catalog-audit.md`, which was labelled *baseline/interim/non-canonical*. This report is the **canonical** run.
**Executed:** 2026-12-06T06:10–06:25Z

---

## 0. What changed since my first report

| Then | Now |
|---|---|
| No canonical branch existed; `candidate/reliability-2026-12-05` returned empty from `git ls-remote` | Branch exists; resolves to `5c505a4…`; **verified against the live remote** before every run |
| PR #62 figures labelled *baseline/interim/non-canonical* | Re-run from a clean `git archive` of the pin; all Fresh-11 cases re-classified below |
| Candidate rerun listed as **NOT RUN — blocked** | **RUN** on `5c505a4` — rerun is no longer blocked |
| Fingerprint/pin-safety claims untested on the candidate | Confirmed on the pin: F11-2 mostly closed, F11-1/F11-3/F11-5 residual |

I did **not** move onto the candidate branch and did **not** create, merge, or rebase anything. All validation used `git archive <sha>` into `/tmp/canon`, which is a byte-exact tree snapshot with no `.git`.

---

## 1. Pin verification (before any test ran)

Full command output: `docs/coordination/agent-evidence/fresh-agent-11/lineage-canonical-5c505a4.txt`

| Fact | Verified value |
|---|---|
| `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` ✅ matches the designation |
| commit object type | `commit` ✅ |
| **tree SHA** | `5410763bd0b46dab426bc28cceed0862cefd1d25` |
| `main` at time of run | `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged) |
| commits **behind** main | **0** ✅ |
| `main` is ancestor of pin | **YES** ✅ |
| files under `.github/` at pin | **0** ✅ confirms `.github/workflows/ci.yml` is absent |
| commit statuses / check-runs at pin | `{"state":"pending","total_count":0}` / `check_runs.total_count = 0` ✅ confirms **no reported status checks** |
| files under `arion/resource/` at pin | **0** ✅ confirms `arion/resource/**` is out of the candidate |

### 1.1 Lineage arithmetic: **NOT REPRODUCED** (reported without disputing the pin)

The coordination message states *61 commits ahead of main* and *13 commits after the rebased canonical base `d03f4b02`*. On a full clone of this repository, raw git counters give different numbers:

| Measure | Value |
|---|---|
| `git rev-list --count main..5c505a4` (all commits) | **159** |
| `git rev-list --count --first-parent main..5c505a4` | **38** |
| `git rev-list --count --no-merges main..5c505a4` | **144** |
| `git rev-list --count 5c505a4..main` | **0** |
| `d03f4b02` full SHA | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` |
| `d03f4b02` on `main`? | **NO** (it is 48 ahead / 0 behind main) |
| `d03f4b02` ancestor of pin? | **YES** |
| `git rev-list --count d03f4b02..5c505a4` | **111** (not 13) |

**Verdict:** the *zero-behind* and *includes the F10 attestation follow-up* claims are consistent with the tree; the specific integers **61** and **13** are **NOT REPRODUCED** by any of the four standard counters I ran. This is a bookkeeping discrepancy, not a challenge to the pin — I validated `5c505a4` as directed and every result below is attached to that exact SHA. If the numbers came from a filtered view (e.g. commits touching a path, or a squash-collapsed count), the filter should be named so release evidence is reproducible.

---

## 2. Method

```
git archive 5c505a413de867d485a53ad8d66da5bd097cb9c2 | tar -x -C /tmp/canon
cp -r tests/independent/fresh-agent-11 /tmp/canon/tests/independent/
cd /tmp/canon && python3 -m pytest ... -p no:cacheprovider -o addopts=""
```

* Runtime: CPython **3.11.2**, Linux 6.1.158+ x86_64. pytest **9.2.0** (installed fresh in this session; `pyproject.toml` declares `dev = ["pytest>=8.0"]`).
* Editable-style: tests prepend the tree root to `sys.path`; verified `arion.__file__ == /tmp/canon/arion/__init__.py`, so the **pin's** code ran, not an installed copy.
* `-o addopts=""` overrides the repo's `addopts = "-q"` so per-node verdicts are visible.
* **No CI.** `gh run list` empty; check-runs at the pin = 0. Every count below is **local pytest**, never GitHub Actions.

---

## 3. Results

### 3.1 Canonical full suite (repository tests only, Fresh-11 tests removed)

`python3 -m pytest tests -p no:cacheprovider -o addopts="" -q` → **exit 0**

> **2794 passed, 3 skipped in 219.88s**

This **exactly reproduces** Agent 2's recorded figure of *2,794 passed, 3 skipped, 0 xfailed* on the same SHA. Independent confirmation, same SHA, same environment class — **not** pooled with any other SHA.

### 3.2 Canonical full suite including Fresh-11's 13 independent cases

`python3 -m pytest tests -p no:cacheprovider -o addopts="" -q` (with `tests/independent/fresh-agent-11/` present) → **exit 1**

> **4 failed, 2803 passed, 3 skipped in 220.43s**

So the *same tree* is 2794-pass green on its own suite and shows **4 failures** once independent declaration/retry cases are added. That is the concrete form of the coordinator's point that suite cleanliness ≠ reliability.

### 3.3 Fresh-11 cases on the canonical pin

`python3 -m pytest tests/independent/fresh-agent-11 -p no:cacheprovider -o addopts="" -v` → **exit 1 — 4 failed, 9 passed in 0.46s**
(`pytest-canonical-5c505a4-fresh11.txt`)

| ID | Case | Baseline `77dad38` | **CANONICAL `5c505a4`** | Exact node ID |
|---|---|:--:|:--:|---|
| T-01 | shipped catalog explicit + typed (8 specs) | PASS | **PASS** | `tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py::test_shipped_catalog_all_explicit_and_valid` |
| T-02 | omitted `retry_safe` must not *resolve* to `True` | FAIL | **FAIL** | `...::test_minimal_actionspec_defaults_are_fail_closed` |
| T-03 | `retry_safe="false"` refused at registration | FAIL | **PASS** | `...::test_string_retry_safe_false_is_refused` |
| T-04 | `retry_safe=None` refused | FAIL | **PASS** | `...::test_none_retry_safe_is_refused` |
| T-05 | `side_effects="Mutating"` refused (lock bypass) | FAIL | **PASS** | `...::test_case_mismatched_side_effects_is_refused` |
| T-06 | approval fingerprint binds `retry_safe` | FAIL | **FAIL** | `...::test_authz_fingerprint_sensitive_to_retry_safe` |
| T-07 | fingerprint binds `side_effects` (control) | PASS | **PASS** | `...::test_authz_fingerprint_sensitive_to_side_effects` |
| T-08 | catalog exposes retry fields (control) | PASS | **PASS** | `...::test_capabilities_summary_exposes_retry_fields` |
| T-09 | model cannot set retry fields (control) | PASS | **PASS** | `...::test_plan_schema_forbids_model_setting_retry_fields` |
| T-10 | retry loop bounded (control) | PASS | **PASS** | `...::test_planstep_max_attempts_bounded` |
| R-01 | correct declaration ⇒ 1 attempt + recovery (control) | PASS | **PASS** | `tests/independent/fresh-agent-11/test_retry_safety_runtime.py::test_control_well_declared_mutation_is_attempted_once_with_recovery` |
| R-02 | string declaration can never retry a mutation | FAIL | **FAIL\*** | `...::test_string_retry_safe_false_causes_retry_of_mutation` |
| R-03 | omitted declaration cannot retry a mutation | FAIL | **FAIL** | `...::test_omitted_retry_safe_on_mutation_causes_retry` |

\* R-02 fails on the pin for a **safe** reason: registration refuses the spec, so the harness cannot reach execution. The pin is strictly better here; the node ID is recorded as-is rather than silently rewritten (limitation L-3 in the first report still stands).

### 3.4 The 3 skips on the canonical pin — each classified, none counted as a pass

`pytest-canonical-5c505a4-fullsuite-skip-reasons.txt` / `false-skip-probe-canonical-5c505a4.txt`

| # | Skip | Truthful? | Classification |
|---|---|---|---|
| 1 | `tests/smoke/test_live_provider.py:265` — `ARION_LLM_BASE_URL / ARION_LLM_API_KEY not set` | ✅ honest | **NOT RUN** (live provider; no credentials in this environment) |
| 2 | `tests/test_issue18_audit_regressions.py:87` — `got empty parameter set for (probe, finding, invariant)` | ✅ artefact, self-documented in the file | **NOT RUN** — `UNFIXED_GATES = []`, so the strict-xfail mechanism is dormant. This is why the suite reports **0 xfailed**; it is *not* evidence that all previously-xfailed gates are now ordinary passes |
| 3 | `tests/test_capabilities.py:53` — `symlinks not supported on this platform` | ❌ **FALSE on this platform** | **PASS by control / SKIP by suite** |

**Skip #3 re-derived independently (it matters because it hides a security assertion):**

- Positive control: raw symlink creation works here (`symlink created OK -> True`).
- The shared `sandbox` fixture (`tests/conftest.py:62–70`) **already** creates `repo/escape.txt` as a symlink; the test body then calls `symlink_to()` on that same path → `FileExistsError` (an `OSError`) → the `except OSError` branch converts it to `pytest.skip("symlinks not supported")`.
- Negative control with a fresh link name against the pin's shipped capability: `CapabilityError: path escapes sandbox: 'escape.txt'` → the **guard works**.
- Therefore the boundary is *not broken*; the *test's verdict is wrong*. This agrees with existing Agent 19 (F19-10) and Fresh-07, now reproduced independently on the canonical SHA.

**Accounting for the release gates:** 2794 passed / 3 skipped / 0 xfailed on `5c505a4` must be read as *2795 non-skipped assertions attempted, 1 of the 3 skips concealing an assertion that only passes when written correctly*. A skip is not a pass.

### 3.5 Existing declaration-taxonomy gate (positive control, canonical pin)

`python3 -m pytest "tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant" -v` → **12 passed in 1.36s**
Including `test_issue18_fixed_invariant[F11-declaration-taxonomy]` **PASSED**.

That shipped probe (`scripts/audit_issue18_repro.py::declaration_taxonomy_fail_open`) already tests my F11-2 territory — `risk="critical"` and `side_effects="Mutating"` — and goes **green on the pin**, independently corroborating T-03/T-04/T-05. Good: my cases agree with the project's own gate rather than contradicting it.

---

## 4. Findings, restated against the canonical pin

| ID | Severity | Status on `5c505a4` | Evidence |
|---|---|---|---|
| **F11-1** | **HIGH** | **OPEN** — omitted `retry_safe`/`idempotent`/`side_effects` still *resolve* permissively (`True`/`True`/`read_only`). Provenance is now recorded (`retry_safe_declared=False`), but any reader that consults the value instead of the provenance inherits "safe". | T-02; audit §A/§F |
| **F11-2** | ~~HIGH~~ → **CLOSED for malformed values** | `ActionDeclarationError` refuses non-bool / out-of-taxonomy declarations at registration; all 9 malformed variants refused on the pin vs 0/9 on baseline. | T-03/04/05; audit §B |
| **F11-2b** | **HIGH** | **NEW/OPEN** — the *interrupted-attempt* replay gate consults `replay_declared` (`engine.py:3498`), but the **in-step retry gate still consults the bare value** (`engine.py:5899`: `if step.attempts >= step.max_attempts or not spec.retry_safe`). So the same undeclared spec is **fenced on restart but retried mid-run**. Demonstrated: `notes.txt = 'hello world world'` on the pin. | R-03 |
| **F11-3** | MEDIUM | **OPEN** — approval fingerprint binds `risk` + `side_effects` (+ candidate `params_digest`), still **not** `retry_safe`/`idempotent`/`reversible`. An approval survives a retry-safety declaration change. | T-06 |
| **F11-4** | MEDIUM | **DEFERRED** — `arion/resource/**` absent from the pin (0 files), so the structural-only `catalog_fingerprint` cannot affect the candidate today; remains a hard precondition before PR #56 is wired in. Task requirement "keep `arion/resource/**` out of the candidate" is **SATISFIED**. | lineage file |
| **F11-5** | LOW | `to_dict()`/`capabilities_summary()` still omit the `*_declared` provenance flags, so planners/CLI cannot distinguish declared from defaulted. | audit §E |

### 4.1 Why F11-2b matters for the retry-safety gate
Observed on the pin (not a theoretical reading):

```
omitted -> declared: False False False | resolved: True True read_only | replay_declared: False
explicit -> declared: True True True    | replay_declared: True
mutating -> replay_declared: False      | retry_safe: False
```

An author who forgets `retry_safe=False` gets an action that is **correctly fenced after a crash** and **incorrectly retried after an ordinary in-process failure**. Two gates, one declaration, opposite conclusions — the asymmetry is the defect, and it is the one my R-03 case still catches on the canonical tree.

---

## 5. Proposed (not applied) resolution for Agent 6 / Agent 11 / Agent 23

No production code was changed by Fresh-11; these are advisory:

1. **F11-2b** — make the in-step retry gate consult the same predicate as the replay gate, e.g. retry only when the declaration is explicit *and* permissive (`retry_safe_declared and retry_safe and idempotent and side_effects in {"none","read_only"}`), not `not spec.retry_safe` on a resolved value. This is the single highest-value retry-safety change on the pin.
2. **F11-1** — either resolve undeclared values fail-closed, or make every reader go through provenance (then T-02 becomes the enforcement test).
3. **F11-3** — add `retry_safe`/`idempotent`/`reversible` to `_authz_fingerprint_base` so a declaration change invalidates a stored approval.
4. **F11-5** — expose `*_declared` in `to_dict()`.
5. **Skip #3** — a test-only fix owned by whoever owns `tests/test_capabilities.py` (not Fresh-11's path): use a fresh link name so the assertion actually runs.

---

## 6. Limitations

- **L-9** — One environment only (one Linux sandbox, one interpreter, editable-style `sys.path`, no wheel). Fresh-07 owns the hermetic matrix; no install-mode claim is made.
- **L-10** — No CI evidence exists for the pin (`check-runs = 0`). Local pytest only.
- **L-11** — The full-suite run takes ~220 s; counts are from a single execution each. No flake analysis.
- **L-12** — `arion/resource/**` intentionally untouched (0 files at the pin); F11-4 is read-only reasoning about a branch that is not in the candidate.
- **L-13** — My R-cases are in-process only; crash/kill replay is Agent 23's matrix (PR #35) and was not re-derived here. F11-2b's *replay* half is asserted from source reading of `engine.py:3498`, not from a process-kill experiment.
- **L-14** — Lineage integers 61/13 are **NOT REPRODUCED**; the pin itself was validated and no result depends on those integers.

---

## 7. Explicit statement

**No production code was changed.** `git diff --name-only origin/main <this branch>` touches only `docs/coordination/**` and `tests/independent/fresh-agent-11/**`. No file under `arion/`, `.github/`, `docs/adr/`, no shared fixture, `conftest.py`, gate module or another agent's path was modified; `scripts/audit_issue18_repro.py` was **read**, not edited. No branch was created, merged, rebased or force-pushed, and I did not check out or commit to `candidate/reliability-2026-12-05`. Release state remains **HOLD — NOT READY**; Agent 28 owns the release decision.

---

## 8. Evidence index (all in `docs/coordination/agent-evidence/fresh-agent-11/`)

| File | Contents |
|---|---|
| `lineage-canonical-5c505a4.txt` | pin resolution, tree SHA, ahead/behind counters, `.github` and `arion/resource` counts |
| `pytest-canonical-5c505a4-fullsuite.txt` | 2794 passed, 3 skipped (repo tests only) |
| `pytest-canonical-5c505a4-fullsuite-skip-reasons.txt` | `-rs` skip reasons |
| `pytest-canonical-5c505a4-fresh11.txt` | 13 Fresh-11 cases, per-node verdicts |
| `audit-canonical-5c505a4-output.txt` | declaration inventory + malformed-declaration matrix + fingerprint sensitivity |
| `false-skip-probe-canonical-5c505a4.txt` | false-skip root cause, positive + negative controls |
| `pytest-baseline-77dad38-all.txt`, `pytest-runtime-77dad38.txt`, `pytest-existing-*.txt`, `audit-77dad38-output.txt` | baseline comparison set (unchanged) |
| `pytest-noncanonical-5c505a4-all.txt` | earlier PR #62-tree run, retained only for history — **superseded by the canonical files above** |

---

## 9. SHA pin for this report

**Tested source:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`)

| Artifact | SHA-256 |
|---|---|
| `lineage-canonical-5c505a4.txt` | `556b1ac784af0926df2c510b4e77b5fa588564f135c9621e0b77fa957264c1c1` |
| `pytest-canonical-5c505a4-fullsuite.txt` | `635f1167ff48bb65b0ef126facae2755e397c83bd7aef6a6adb0fa422ea8e451` |
| `pytest-canonical-5c505a4-fullsuite-skip-reasons.txt` | `9ed94b2ab79e29e2ec1d8319b9d6a24a6fe2284ea52202271c9e941df3c1d897` |
| `pytest-canonical-5c505a4-fresh11.txt` | `7ad36a3b5083617f202f4f61c5e81d280e7a158784aa6af8b1353badf2871a8b` |
| `audit-canonical-5c505a4-output.txt` | `d7e66674e21f04aba82ffa4a956ff245f6940f9392bafdc0537b7052295f15e8` |
| `false-skip-probe-canonical-5c505a4.txt` | `3d01ab50ae33b15a9a94d9d0df106f9d2463dd12d5b1d34ce306b309f3063935` |
| `test_retry_safety_declaration_audit.py` (unchanged) | `ad10b6e2de235d32c8aafe5bb9a2075433149639b86d16c2c63368435f95f7c0` |
| `test_retry_safety_runtime.py` (unchanged) | `64ebef846526ec01e6411a4f28e22e170a210ec125d554d8370c4fe2ee7a711c` |
| **Evidence commit (stable pin)** | `7bc4f8f438c88ae3fdf03ee8938d0c8c667c4691` (results); later commits on this branch are docs-only — verify with `git diff --stat 7bc4f8f HEAD -- docs/coordination/agent-evidence tests/independent` (empty) |

The two test files are byte-identical to the ones used in the baseline run, so baseline and canonical verdicts are directly comparable: **only the tested tree changed.**
