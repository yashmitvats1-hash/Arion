# Agent 27 — Round 3 CI, Test Reproducibility, and Environment Audit

- **Round:** Round 3 (28-Agent High-Intensity Work Orders)
- **Role:** Agent 27 — CI, Test Reproducibility and Environment Auditor
- **Date:** 2026-12-04 (UTC)
- **Repository:** `https://github.com/yashmitvats1-hash/Arion`
- **Working branch:** `arena/d5a28be7-arion` (isolated CI branch, re-based cleanly on current `main`)
- **Live `main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (Merge PR #21, `2026-12-04T04:53:37Z`)
- **Latest Agent 6 candidate inspected (PR #30, `arena/851b650e-arion`):** `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6` (updated `2026-12-04T05:58:55Z`; previously inspected `113b788ff6edb4a64d45cff3b113311a730c575a` in Round 2.3)
- **Production changes:** **None** (`arion/` untouched). Zero pre-existing tests overwritten. Zero branches merged.
- **Companion report (Round 2.3 baseline audit):** `docs/agent_reports/AGENT_27_TEST_REPRODUCIBILITY_AUDIT.md`

---

## 1. Required Work Status Matrix (All 14 Items)

| # | Required Work Item | Status | Evidence / Artifact |
|---:|---|---|---|
| 1 | Audit current PR #27 and its stale base | **Confirmed & reproduced** | §2 (7 concrete defects found; stale base `8e490eff`, `behind=3`, `CONFLICTING` on 7 PR #21 files, 16/23 focused files missing on `main`) |
| 2 | Inspect `.github/workflows` on live repository | **Confirmed & reproduced** | `.github/` does not exist on `main` (`77dad38e`) or in any open PR tree |
| 3 | Determine whether any Actions workflow exists | **Confirmed & reproduced** | `gh api .../actions/workflows` → `total_count=0`; `gh run list` → empty; `check-runs=0` on all PR heads |
| 4 | Design a Linux/Python 3.11 CI lane | **Implemented & locally verified** | `docs/ci/ci.yml` (sha256 `41e863f308518fecbdb5fff2d0130b9fec7f832ae5031dbd99baacfed514c132`), least-privilege, fork-safe, SHA-pinned actions |
| 5 | Include focused security and recovery suites | **Implemented & locally verified** | `scripts/ci_run_focused_suites.py` (31 `CORE_REQUIRED` + 30 `CANDIDATE_SUITES`; works on both `main` and PR #30; fails closed on missing core suites) |
| 6 | Include the full test suite | **Implemented & locally verified** | `pytest -ra -p no:cacheprovider --junitxml=pytest-full.xml` executed locally (`2,096` collected: `2,082p / 2s / 12x`) |
| 7 | Make strict xfails visible as unresolved defects | **Implemented & locally verified** | `scripts/ci_check_junit_gates.py` separates `pytest.xfail` from `pytest.skip`, emits GitHub annotations + `$GITHUB_STEP_SUMMARY` `NOT RELEASE-READY`, exits `2` under `--fail-on-xfail` |
| 8 | Deterministic dependencies & pinned test requirements | **Implemented & locally verified** | `requirements-dev.lock` (7 pure-Python wheel hashes verified with `--require-hashes --only-binary :all: --no-deps`) |
| 9 | Ensure concurrency tests do not depend only on fragile wall-clock thresholds | **Audited + isolated barrier test added; shared-test diffs proposed** | Existing `test_concurrency_model.py` & `test_cross_goal_concurrency.py` audited in §6 (PR #30 already modifies `test_cross_goal_concurrency.py`); new zero-wallclock barrier test in `tests/test_ci_reproducibility_contract.py` |
| 10 | Ensure tests do not pass due to missing environment dependencies | **Implemented & locally verified** | `scripts/ci_platform_guard.py` (Linux + 3.11 + `/proc/self/fd` + `O_NOFOLLOW`/`O_DIRECTORY`/`dir_fd` + real symlink probe + SQLite WAL/synchronous + exact lockfile version match) + `ci_check_junit_gates.py` unexpected-skip blocker |
| 11 | Update the CI branch from real current `main` without overwriting other work | **Implemented & pushed** | Isolated branch `arena/d5a28be7-arion` branched directly from `main` `77dad38e`; zero file overlap with `arion/` or PR #30 |
| 12 | Run the workflow on the updated candidate | **BLOCKED (GitHub App permission)** | GitHub rejected pushing `.github/workflows/ci.yml` (`refusing to allow a GitHub App to create or update workflow without workflows permission`, verbatim log in §3). No workflow can run until a maintainer activates `.github/workflows/ci.yml`. |
| 13 | Record actual GitHub Actions run URL, commit SHA, job results and logs | **BLOCKED (same root cause as #12)** | **No GitHub Actions run exists.** Zero local runs are misreported as CI runs. Full local runner logs recorded in §5. |
| 14 | Test CI against Agent 6's candidate | **Verified locally (latest PR #30 `0b00b323`)** | Focused CI lane ran all 60 suites (`916` tests: `904p / 2s / 10x`, exit `0`; `--fail-on-xfail` exit `2`); reproduced `R22-C08` (`2` failures under `--runxfail`). |

---

## 2. Line-by-Line Audit of PR #27 (`arena/54b03334-arion` @ `563f7f4d`)

PR #27 cannot be merged or used as-is on `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0`) for **7 concrete, verified reasons**:

1. **Stale base & merge conflict:** Branched from PR #25 (`7c3bce90`, merge-base `8e490eff`), **3 commits behind `main` (`77dad38e`)** and `CONFLICTING` on all 7 files merged by PR #21.
2. **No workflow file in git tree:** `git diff` vs `7c3bce90` is only `.gitignore` (+1/-0) and `requirements-dev.lock` (+44/-0). `.github/workflows/ci.yml` appears only in a PR conversation comment (`2026-11-13T12:24:24Z`).
3. **Unisolated PR diff:** Although PR #27's description says only 2 files changed, the PR targets `main` while descending from PR #25 — causing GitHub's PR diff to include **41 files** (all 39 production/test files of PR #25 plus 2 CI files).
4. **16 of 23 hardcoded focused test files do not exist on `main`:** Running PR #27's focused pytest step on `main` (`77dad38e`) aborts with pytest exit code **4 (`file or directory not found`)** before running the full suite:
   - *Present on `main` (7):* `test_gitlog_capability.py`, `test_write_authorization.py`, `test_write_capability.py`, `test_write_execution.py`, `test_recovery_fencing.py`, `test_atomic_recovery_acknowledgement.py`, `test_persistence_crash_consistency.py`.
   - *Missing on `main` (16):* `test_git_metadata_containment.py`, `test_git_metadata_read_substitution.py`, `test_git_worktree_indirection.py`, `test_generic_git_metadata_boundary.py`, `test_git_meta_robustness.py`, `test_path_component_substitution.py`, `test_root_anchoring.py`, `test_write_tempfile_safety.py`, `test_staging_publish_interposition.py`, `test_write_result_semantics.py`, `test_mutation_crash_integrity.py`, `test_mutation_intent_interface.py`, `test_mutation_recovery_invariant.py`, `test_journal_interface_adapters.py`, `test_recovery_ack_fresh_authorization.py`, `test_sqlite_durability_contract.py`.
5. **No unresolved strict-xfail defect gate:** PR #27 exits `0` when confirmed strict-xfail defects remain (`12` on `main`, `10` on PR #30 `0b00b323`). Because pytest's JUnit XML collapses `pytest.xfail` into `<testsuite skipped="N">` with `failures="0"`, raw JUnit consumers mistake confirmed defects for skipped tests.
6. **No unexpected-skip guard:** PR #27 silently accepts `tests/test_capabilities.py:53::test_escape_via_symlink_blocked` skipping on Linux (`FileExistsError` caught as `OSError`).
7. **Lockfile install omits `--only-binary :all:` / `--no-deps` and comment mismatches contents:** PR #27's `requirements-dev.lock` header states "recompute its hash for BOTH wheel and sdist artifacts", yet pins **only wheel hashes** (1 hash per distribution). Pairing with `--only-binary :all: --no-deps --require-hashes` is both accurate and safer (blocks arbitrary sdist `setup.py` execution).

**Verified good elements retained from PR #27:**
- All 3 pinned GitHub Action SHAs were verified live against the GitHub API on `2026-12-04`:
  - `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (`2026-07-17`, `v7.0.1`)
  - `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (`2026-10-22`, tag `v7.1.0` confirmed exact match)
  - `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9` (`2026-10-07`, `v7.0.2`)
- All 7 wheel sha256 hashes in `requirements-dev.lock` passed `pip download --require-hashes --no-deps` and `pip install --require-hashes --only-binary :all: --no-deps` on `2026-12-04`.
- Least-privilege (`permissions: contents: read`), fork-safety (`pull_request`, never `pull_request_target`), `persist-credentials: false`, `cache: ""`, zero secrets, zero `continue-on-error` / `|| true`.

---

## 3. Live GitHub CI Status & Exact Push Blocker

### 3.1 Live Repository State (`2026-12-04`)

- `ls -la .github` on `main` (`77dad38e`): `No such file or directory`.
- `gh api repos/yashmitvats1-hash/Arion/actions/workflows --jq '.total_count'`: **`0`**.
- `gh run list --limit 10`: **(empty — 0 runs)**.
- Commit `check-runs` = **`0`**, commit `status` = **`pending (0)`** across `main` and all open PR heads.

### 3.2 Exact Blocker Reproduced When Pushing `.github/workflows/ci.yml`

Attempted to push local commit `63f458d8cb953ba783731440c0ccb275e6a2c139` containing `.github/workflows/ci.yml` (`sha256: 41e863f308518fecbdb5fff2d0130b9fec7f832ae5031dbd99baacfed514c132`) directly to `origin/arena/d5a28be7-arion`:

```text
$ git push -u origin arena/d5a28be7-arion
To https://github.com/yashmitvats1-hash/Arion.git
 ! [remote rejected] arena/d5a28be7-arion -> arena/d5a28be7-arion (refusing to allow a GitHub App to create or update workflow `.github/workflows/ci.yml` without `workflows` permission)
error: failed to push some refs to 'https://github.com/yashmitvats1-hash/Arion.git'
push_rc=1
```

- **Root cause:** The sandbox GitHub App installation token does not possess the `workflows` scope. No permissions were weakened and no credentials were requested.
- **Resolution in this branch:** The exact byte-identical, validated workflow YAML (`sha256: 41e863f308518fecbdb5fff2d0130b9fec7f832ae5031dbd99baacfed514c132`) is committed at **`docs/ci/ci.yml`** so the entire CI branch pushes cleanly and `tests/test_ci_reproducibility_contract.py` actively tests the workflow invariants and `bash -n` shell syntax.
- **Next action (Repository Maintainer — `yashmitvats1-hash`, account/token with `workflows` scope):**
  ```bash
  git fetch origin arena/d5a28be7-arion
  mkdir -p .github/workflows
  cp docs/ci/ci.yml .github/workflows/ci.yml
  sha256sum .github/workflows/ci.yml  # expect 41e863f308518fecbdb5fff2d0130b9fec7f832ae5031dbd99baacfed514c132
  git add .github/workflows/ci.yml
  git commit -m "ci: activate Linux/Python 3.11 verification workflow"
  git push
  ```
  Then trigger once on `main` (audit mode) and on Agent 6's candidate (both audit mode and `workflow_dispatch` with `release_gate=true` + `require_candidate_suites=true`).

---

## 4. Round 3 CI Lane Design & Files Created

| File | Purpose |
|---|---|
| `docs/ci/ci.yml` | Complete GitHub Actions workflow (ready to copy verbatim to `.github/workflows/ci.yml`). Triggers on `pull_request` (`main`), `push` (`main`), and `workflow_dispatch` (with boolean inputs `release_gate` and `require_candidate_suites`). |
| `requirements-dev.lock` | 7 pure-Python wheel pins with exact sha256 digests (`pip==26.3`, `iniconfig==2.3.1`, `packaging==26.3`, `pluggy==1.7.0`, `pygments==2.21.0`, `pytest==9.2.0`, `setuptools==84.2.1`) for Linux / CPython 3.11. Installed via `--require-hashes --only-binary :all: --no-deps`. |
| `scripts/ci_platform_guard.py` | Fail-closed pre-flight guard verifying `linux`, Python `3.11`, `/proc/self/fd`, `os.O_NOFOLLOW`, `os.O_DIRECTORY`, `os.open in os.supports_dir_fd`, real temp-dir symlink creation & resolution, SQLite `WAL` + `synchronous>=2`, `arion` imported from repo checkout, executable `arion` console script, and **exact installed version match** for every pin in `requirements-dev.lock`. |
| `scripts/ci_run_focused_suites.py` | Manifest-driven focused security/containment/recovery/verification/false-success runner: 31 `CORE_REQUIRED` suites (missing = hard exit `2`) + 30 `CANDIDATE_SUITES` (auto-run whenever present; optional `--require-candidate-suites` fails closed if any are absent). |
| `scripts/ci_check_junit_gates.py` | JUnit XML defect-gate reporter & enforcer. Separates `pytest.skip` from `pytest.xfail`, fails (`exit 1`) on any unexpected skip outside `--allow-skip`, emits GitHub Actions `::warning::` / `::error::` annotations + `$GITHUB_STEP_SUMMARY` markdown + JSON report marking `release_ready: false` whenever `xfailed > 0`, and hard-fails (`exit 2`) under `--fail-on-xfail`. |
| `tests/test_ci_reproducibility_contract.py` | 19 isolated CI-specific permanent regression tests covering lockfile hashes, platform guard pass/fail-closed cases, dependency-drift detection, JUnit XML `skip`-vs-`xfail` separation, silent-skip rejection (`test_escape_via_symlink_blocked`), `--fail-on-xfail` release-gate enforcement, focused-suite fail-closed check, workflow YAML security & `bash -n` syntax, active non-colliding symlink read-escape containment check, and barrier-only (zero wall-clock) concurrency overlap check. |
| `.gitignore` | Added `pytest-*.xml` and `ci-gate-report*.json` so local CI output files never dirty the working tree. |

---

## 5. Independently Verified Local CI Execution Evidence

> **All results below are LOCAL sandbox runs (Debian 12 / Linux `6.1.158+` x86_64 / CPython `3.11.2` / SQLite `3.40.1` / hash-locked `pytest 9.2.0`), NOT GitHub Actions runs.**

### 5.1 This CI Branch (`arena/d5a28be7-arion`, base `main` `77dad38ed05e4992a471f86c205a626e96ab81a0`)

| Step | Command | Result | Exit | Time |
|---|---|---|---:|---:|
| Hash-locked wheel install | `.venv/bin/python -m pip install --require-hashes --only-binary :all: --no-deps -r requirements-dev.lock` | 7/7 wheels verified & installed (`packaging==26.3`, `pytest==9.2.0`, `setuptools==84.2.1`, `pip==26.3`, `pluggy==1.7.0`, `iniconfig==2.3.1`, `pygments==2.21.0`) | `0` | ~`10s` |
| Editable project install | `.venv/bin/python -m pip install --editable . --no-deps --no-build-isolation` | Installed `arion 0.1.0` *(emits `setuptools 84.2.1` deprecation warning for `project.license` TOML table, deadline `2027-02-18`)* | `0` | ~`2s` |
| Platform & lock guard | `.venv/bin/python scripts/ci_platform_guard.py --lockfile requirements-dev.lock` | `PASS: platform and dependency contract satisfied` | `0` | `<1s` |
| CI contract suite | `.venv/bin/python -m pytest -vv -p no:cacheprovider tests/test_ci_reproducibility_contract.py` | **19 passed, 0 failed** (verified again after moving workflow to `docs/ci/ci.yml`: `19 passed in 0.42s`) | `0` | `0.42s` |
| Hostile negative controls | `.venv/bin/python scripts/audit_issue18_controls.py` | **9/9 controls rejected** | `0` | `<1s` |
| Focused security/recovery suites | `.venv/bin/python scripts/ci_run_focused_suites.py --junitxml=pytest-focused.xml` | 32 suites (`31` core + `1` candidate present, `29` absent): **398 total — 385 passed, 1 skipped, 12 xfailed, 0 failed** | `0` | `38.00s` |
| Gate check (focused, audit mode) | `scripts/ci_check_junit_gates.py pytest-focused.xml --allow-skip ...test_escape_via_symlink_blocked` | `NOT RELEASE-READY` (`12` strict xfails listed, `0` unexpected skips) | `0` | `<1s` |
| Gate check (focused, `--fail-on-xfail`) | same + `--fail-on-xfail` | **Blocked release gate** (`12` unresolved defects) | **`2`** | `<1s` |
| Gate check (focused, no skip allowlist) | `scripts/ci_check_junit_gates.py pytest-focused.xml` | **Caught silent skip** (`test_escape_via_symlink_blocked`) | **`1`** | `<1s` |
| Full test suite | `.venv/bin/python -m pytest -ra -p no:cacheprovider --junitxml=pytest-full.xml` | **2,096 total — 2,082 passed, 2 skipped, 12 xfailed, 0 failed** | `0` | `246.23s` |
| Gate check (full, audit / release mode) | `scripts/ci_check_junit_gates.py pytest-full.xml ...` | Audit mode: `NOT RELEASE-READY` (exit `0`); `--fail-on-xfail`: blocked (exit **`2`**) | `0` / **`2`** | `<1s` |

### 5.2 Agent 6 Candidate — PR #30 (`arena/851b650e-arion` @ `0b00b323a61fd9b60dd497566b11b2f56b3c4ca6`)

PR #30 moved from `113b788f` (audited in Round 2.3: full suite `2,637` collected, `2,626p / 3s / 8x` in `236.30s`) to **`0b00b323`** (`2026-12-04T05:58:29Z`, adding `tests/test_round22_false_success_loop.py` [+24 tests]). Evaluated in an isolated shallow clone `/tmp/a27-pr30-r3` with our hash-locked `requirements-dev.lock` and `scripts/ci_*.py`:

| Step | Result | Exit | Time |
|---|---|---:|---:|
| Hash-locked wheel install + editable install | 7/7 wheels verified + `arion 0.1.0` installed | `0` | ~`10s` |
| `ci_platform_guard.py --lockfile requirements-dev.lock` | `PASS` (`linux`, `3.11.2`, `sqlite=3.40.1`, `proc_fd=True`, `symlinks=True`) | `0` | `<1s` |
| `audit_issue18_controls.py` | **10/10 rejected** (includes `tool_output_non_finite`) | `0` | `<1s` |
| `ci_run_focused_suites.py` | **60 suites** (`31` core + `29` candidate present, `1` absent [`test_ci_reproducibility_contract.py`]): **916 total — 904 passed, 2 skipped, 10 xfailed, 0 failed** | `0` | `65.93s` |
| `ci_check_junit_gates.py` (audit / `--fail-on-xfail`) | `NOT RELEASE-READY` — **10 unresolved strict xfails** (8 Round 2.1: `R21-C03/C05/C07×3/C11×2/C12` + 2 Round 2.2: `R22-C08×2`); `--fail-on-xfail` exits **`2`** | `0` / **`2`** | `<1s` |
| Full suite `--collect-only` | **2,661 tests collected** (`2,637` at `113b788f` + `24` in `test_round22_false_success_loop.py`) | `0` | `3.41s` |
| `test_round22_false_success_loop.py --runxfail` | **22 passed, 2 FAILED** — independently reproduced **`R22-C08`** (`run_task` and `run_tasks`: concurrent crash leaves durable `running` step, restart marks task `COMPLETED`) | **`1`** | ~`3.5s` |

*Note:* The full 2,661-test run on `0b00b323` was **not** re-run (only the delta `test_round22_false_success_loop.py` + all 60 focused suites covering 916 tests were run on `0b00b323`, since `0b00b323` added docs/tests only with zero production changes over `113b788f`, whose full 2,637-test run passed locally earlier today).

---

## 6. Concurrency Wall-Clock Threshold Audit & Proposed Minimal Patches

Per Global Rule 3 (no overlapping edits on files touched by other agents), `tests/test_cross_goal_concurrency.py` (already modified by PR #30) and `tests/test_concurrency_model.py` were **not** edited on this CI branch. Instead, a deterministic zero-wallclock barrier test was added in `tests/test_ci_reproducibility_contract.py`, and the full inventory of fragile wall-clock assertions is listed below:

| File:Line | Assertion | Already has barrier / deterministic check? | Margin on CI runner | Status / Recommendation |
|---|---|---|---|---|
| `tests/test_cross_goal_concurrency.py:232` | `assert elapsed < 0.45` | **Yes** (`Barrier(2)` + `max_active >= 2`) | 250 ms *(flaked at 0.528s in Issue #18 audit)* | **Already removed on PR #30** (`0b00b323`); still present on `main` (`77dad38e`). |
| `tests/test_cross_goal_concurrency.py:435` | `assert elapsed < 0.45` | **No barrier** (`sleep=0.2` + `max_active >= 2` only) | 250 ms | Still present on **both** `main` and PR #30. Pass `barrier=threading.Barrier(2)` to `SlowWriteCapability` and drop `elapsed < 0.45`. |
| `tests/test_concurrency_model.py:217` | `assert elapsed < 0.45` | **Yes** (`Barrier(2)` + `max_active >= 2`) | 250 ms | Drop redundant `elapsed < 0.45`. |
| `tests/test_concurrency_model.py:298` | `assert elapsed < 0.45` | **Yes** (`Barrier(2)` + `max_active == 2`) | 250 ms | Drop redundant `elapsed < 0.45`. |
| `tests/test_concurrency_model.py:430` | `assert elapsed >= 0.19` | **Yes** (`max_active == 1`, `max_concurrency=1`) | Lower bound (safe under slow CPU; minor clock jitter) | Keep `max_active == 1`; lower bound rarely flakes on slow CI. |
| `tests/test_concurrency_model.py:461` | `assert elapsed < 0.6` | **Yes** (`Barrier(2)` with `sleep=0.4`) | **200 ms (tightest in repo!)** | Add `assert read_cap.max_active >= 2` and remove `elapsed < 0.6`. |
| `tests/test_webhook_transport.py:147,152,173,203,222,317` | Deadline-enforcement upper/lower bounds | Tests real socket slow-drip timeout enforcement | Uses `TIMEOUT_TOLERANCE_SECONDS` / `5.0s` / `10.0s` | Legitimate timeout tests; keep generous tolerance on shared CI runners. |

---

## 7. Open Environment & Test-Suite Defects (Tracked for Follow-Up)

1. **`tests/test_capabilities.py:46-56::test_escape_via_symlink_blocked` (silent skip since M0):** `conftest.py:68` already creates `sandbox/escape.txt`; line 51 raises `FileExistsError` (caught by `except OSError: pytest.skip("symlinks not supported on this platform")`). Present on both `main` and PR #30. Active coverage is now provided by `tests/test_ci_reproducibility_contract.py::test_filesystem_read_symlink_escape_actively_blocked`; once `test_capabilities.py` is fixed, remove the `--allow-skip "tests.test_capabilities::test_escape_via_symlink_blocked"` line from `docs/ci/ci.yml` / `.github/workflows/ci.yml`.
2. **`pyproject.toml:9` `setuptools` build deprecation (`2027-02-18` deadline):** `license = { text = "Proprietary" }` triggers `BuildBackendWarning` under `setuptools 84.2.1` and will break unpinned builds after `2027-02-18`. Update to SPDX string or `license-files` (or keep `setuptools` pinned via `requirements-dev.lock`).
3. **`arion/orchestration/authz.py:182-206` POSIX-only boundary + dead empty-path check:** `RelativePathBoundary` / `PathPrefixBoundary` fail open under Windows `ntpath.normpath` semantics, and `if norm == "":` is dead code on Linux (`os.path.normpath("") == "."`, so `RelativePathBoundary().allows("")` returns `True`).
4. **`tests/smoke/test_live_provider.py:263-272`:** Setting `ARION_LLM_API_KEY` without `ARION_LLM_BASE_URL` crashes with `KeyError: 'ARION_LLM_BASE_URL'`. Also module-level `pytestmark = pytest.mark.smoke` tags 4 offline loopback tests along with the 1 live test.
5. **`tests/test_search.py:64-78`:** Checks `not str(p).startswith(str(tmp_path / "secret"))` on relative `res["path"]` strings against a dangling symlink (vacuous check).
6. **`scripts/audit_issue18_repro.py:444` (PR #30 `:463`) F11:** Joins `unknown_risk` and `unknown_side_effect` with `and` instead of `or`.
7. **PR #30 (`0b00b323`) & PR #25 (`7c3bce90`) remain `CONFLICTING` vs `main` (`77dad38e`):** Both predate PR #21's merge on all 7 Issue #18 audit files. Also note active concurrent branches detected on `2026-12-04`: `arena/10181e62-arion` (`3b7fb57b`), `arena/ab1896cc-arion` (`44e5993a`, Agent 24), `arena/c1c7c4b5-arion` (`f62d4eb0`, Agent 22), `arena/37d122c8-arion` (`0ba6b8e5`), `arena/6e25153b-arion` (`62a53553`), `arena/b359d664-arion` (`0dae803f`), `arena/b976ac2b-arion` (`f52539d1`).
8. **Python 3.12+ untested:** ADR-002 names Python 3.12+ primary target (`requires-python = ">=3.11"`), yet only CPython `3.11.2` is installed/tested.

---

## 8. Limitations

- **No live GitHub Actions workflow run exists** due to the GitHub App `workflows` permission restriction documented in §3.2.
- Only **Linux x86_64 / CPython 3.11.2 / SQLite 3.40.1** was executed. Python 3.12+, macOS, and Windows were not executed.
- On PR #30 `0b00b323`, focused suites (`916` tests across `60` files) and `test_round22_false_success_loop.py --runxfail` were run; the full `2,661`-test suite was not re-run after running the full `2,637`-test suite on `113b788f` (whose production tree is identical to `0b00b323`).
- No live external LLM provider or live external HTTP host was contacted (sandbox egress allowlists GitHub and PyPI only).
- This branch does **not** re-run the other Round 2.2/2.3 non-PR branches (`0dae803f`, `0ba6b8e5`, `f52539d1`, `62a53553`, `44e5993a`, `f62d4eb0`, `3b7fb57b`).
