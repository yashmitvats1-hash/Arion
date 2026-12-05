# Agent 27 — Test and Environment Reproducibility Audit

- **Round:** Round 2.3 (Agents 21–28)
- **Role:** Agent 27 — Test and Environment Reproducibility Auditor
- **Date:** 2026-12-04 (UTC)
- **Repository:** `yashmitvats1-hash/Arion`
- **Working branch:** `arena/d5a28be7-arion`
- **Base commit (`main`):** `77dad38ed05e4992a471f86c205a626e96ab81a0` (Merge PR #21 from `arena/82c68d7f-arion`, merged `2026-12-04T04:53:37Z`)
- **Scope:** Read-only audit + this report. **Zero production files, zero test files, zero scripts, and zero workflow/config files were modified.** No branches were merged. No autonomy features were added.

---

## 1. Executive Verdict

1. **Both `main` (`77dad38e`) and PR #30 (`113b788f`) reproduce their headline local pytest counts on Linux / Python 3.11.2**, *within exact branch boundaries*:
   - `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0`): **2,077 collected — 2,063 passed, 2 skipped, 12 xfailed (strict), 0 failed, 0 errors** in `203.17s` (exit `0`).
   - PR #30 (`arena/851b650e-arion` @ `113b788ff6edb4a64d45cff3b113311a730c575a`, isolated temp clone using PR #27's hash-locked `requirements-dev.lock`): **2,637 collected — 2,626 passed, 3 skipped, 8 xfailed (strict), 0 failed, 0 errors** in `236.30s` (exit `0`).
2. **GitHub CI DOES NOT EXIST on this repository.** Zero workflows, zero workflow runs, zero check-runs, and zero commit statuses exist on `main` or any open PR. Every test count cited anywhere in this repo or its PRs is a **local run**, never CI evidence.
3. **Critical silent-skip bug (present since M0, unfixed on both `main` and PR #30):** `tests/test_capabilities.py:46-56::test_escape_via_symlink_blocked` **never executes its security assertion on any platform**. On Linux, the `sandbox` fixture (`tests/conftest.py:68`) already creates `sandbox/escape.txt`, so line 51 raises `FileExistsError` (a subclass of `OSError`), which line 52 catches and misreports as `"symlinks not supported on this platform"`. Prior reports (M0–M9, Issue #18 audit, and PR #30's clean-env summary) misattributed this skip as benign/environmental.
4. **Branch/baseline staleness invalidates raw count comparisons:** PR #21 merged into `main` at `2026-12-04T04:53:37Z` (moving `main` from `8e490eff` / 2,055 tests to `77dad38e` / 2,077 tests). **9 of 10 active feature/review branches remain branched from `8e490eff` (`behind=3`)**, and PRs `#25`, `#27`, and `#30` are currently `CONFLICTING` with `main` on all 7 files merged in PR #21.
5. **All default tests are offline and mocked/simulated at the model and HTTP egress layers.** Zero live LLM provider tests and zero live external HTTP calls run by default. Passing local tests proves deterministic spine behavior under fakes/loopback servers, **not** live external operational reliability.
6. **Dependency and packaging reproducibility gaps on `main`:** `pyproject.toml` lacks a lockfile (observed live drift: `packaging` resolved to `26.4` vs `26.3` in Issue #18 / PR #27), offline `--no-build-isolation` fails on a stock Debian 12 venv, and `setuptools 84.2.1` warns that `license = { text = "Proprietary" }` in `pyproject.toml` will stop building after **2027-02-18** (~11 weeks from today).

---

## 2. Classification Ledger (Rule 4)

| Status | ID | Summary | Where verified |
|---|---|---|---|
| **Reproduced defect (test)** | R-01 | `test_escape_via_symlink_blocked` silently skips via `FileExistsError` caught as `OSError` on Linux; assertion never runs on any platform. (Direct probe shows `FilesystemReadCapability` currently rejects the escape with `CapabilityError`.) | `main` `77dad38e` & PR #30 `113b788f` (`tests/conftest.py:68`, `tests/test_capabilities.py:51-53`) |
| **Reproduced defect (test)** | R-02 | `test_live_provider_full_path` crashes with `KeyError: 'ARION_LLM_BASE_URL'` when only `ARION_LLM_API_KEY` is set, contradicting its guard (`or`) and `pyproject.toml:26`. | `main` `77dad38e` (`tests/smoke/test_live_provider.py:263-272`) |
| **Reproduced defect (packaging)** | R-03 | `pip install --no-build-isolation --no-deps -e .` fails on stock Debian 12 venv (`setuptools 66.1.1 < 68`, no `wheel` package) with `error: invalid command 'bdist_wheel'` (exit 1). | `main` `77dad38e` (`pyproject.toml:2`) |
| **Reproduced defect (packaging drift)** | R-04 | Unpinned `pyproject.toml` drifted `packaging` from `26.3` (Issue #18 / PR #27 lock) to `26.4` during fresh `pip install -e ".[dev]"`. | `main` `77dad38e` (`pyproject.toml:13`) |
| **Reproduced defect (reporting)** | R-05 | JUnit XML collapses strict `pytest.xfail` gates into `<testsuite skipped="...">` (`main`: `skipped="14"` = 2 skip + 12 xfail; PR #30: `skipped="11"` = 3 skip + 8 xfail) with `failures="0"`. | `main` `77dad38e` & PR #30 `113b788f` (`pytest 9.2.0`) |
| **Reproduced defect (platform/authz)** | R-06 | `RelativePathBoundary.allows` & `PathPrefixBoundary.allows` hardcode POSIX `"/"` and `"../"` after `os.path.normpath` (failing open under `ntpath.normpath` Windows semantics), and `if norm == "":` is dead code (`RelativePathBoundary().allows("") == True` on Linux). | `main` `77dad38e` (`arion/orchestration/authz.py:182-206`) |
| **Reproduced defect (branch/PR)** | R-07 | Zero GitHub Actions workflows/runs exist; 9/10 active branches sit on stale `8e490eff` (`behind=3`); PRs `#25`, `#27`, `#30` are `CONFLICTING` with `main`. | GitHub API (`2026-12-04`) |
| **Reproduced defect (product, baseline)** | R-08 | All 12 Issue #18 defects (`F01`–`F12`) still reproduce on `main` (`77dad38e`): `12/12` in `audit_issue18_repro.py` (exit `0`), `12` strict xfails (`12` failures with `--runxfail`). | `main` `77dad38e` |
| **Confirmed defect (test weakness)** | R-09 | `test_search_symlink_escape_fail_closed` checks `not str(p).startswith(str(tmp_path / "secret"))` on **relative** `res["path"]` strings (vacuous assertion) and uses a dangling symlink. | `main` `77dad38e` (`tests/test_search.py:64-78`) |
| **Confirmed defect (test weakness)** | R-10 | `scripts/audit_issue18_repro.py` F11 (`declaration_taxonomy_fail_open`) joins `unknown_risk` and `unknown_side_effect` with `and` instead of `or` — a half-fix would flip `reproduced` to `False`. | `main` `77dad38e` & PR #30 `113b788f` |
| **Confirmed deprecation risk** | R-11 | `setuptools 84.2.1` emits `BuildBackendWarning`: `project.license` TOML table deprecated; builds stop being supported **2027-02-18**. | Observed on PR #30 install (`pyproject.toml:9`, identical on `main`) |
| **Fixed on PR #30 only (NOT `main`)** | F-PR30 | On PR #30 (`113b788f`), Issue #18 `audit_issue18_repro.py` reports `0/12` reproduced (exit `1`), `audit_issue18_controls.py` rejects `10/10` (exit `0`), and `test_issue18_audit_regressions.py` passes all 12 `FIXED_GATES`. **8 Round 2.1 strict xfails (`R21-C03/C05/C07/C11/C12`) remain unfixed on PR #30.** | PR #30 `113b788f` (local clean clone) |
| **Suspected / unverified platform issue** | S-01 | 3 unguarded `symlink_to` tests (`test_append_capability.py:125`, `test_write_capability.py:120`, `test_search.py:69`) will error on unprivileged Windows (`WinError 1314`). | Code inspection (no Windows runner available) |
| **Suspected / unverified flakiness** | S-02 | 12 hard wall-clock `assert elapsed ...` checks on `main` (11 on PR #30) can flake under host CPU load (as observed in Issue #18 audit on `test_two_goals_execute_concurrently`: `0.528s > 0.45s`). | Code inspection (passed in both runs today) |
| **Suspected / unverified skip risk** | S-03 | PR #30 adds `pytest.skip` on filesystem inode non-reuse (`tests/test_cleanup_isolation.py:259`) and broad `except OSError` symlink skips in 3 files (`test_git_metadata_containment.py:44`, `test_path_component_substitution.py:36`, `test_write_tempfile_safety.py:47`). | Code inspection (did not trigger on Linux ext4/overlay in today's run) |
| **Untested assumptions** | U-01 | Python 3.12 / 3.13 / 3.14 runtime behavior; macOS and Windows runtime behavior; live external LLM providers; live external HTTP/TLS endpoints; actual GitHub Actions runner execution; non-PR branches' local test suites. | Not available / not executed in this sandbox |

---

## 3. Environment & Python Version Audit

### 3.1 Measured Sandbox Environment

| Component | Value |
|---|---|
| OS / Kernel | Debian GNU/Linux 12 (bookworm), `Linux e2b.local 6.1.158+ #1 SMP PREEMPT_DYNAMIC x86_64` |
| Python | `CPython 3.11.2` (`/usr/bin/python3.11` — **only** Python version installed in sandbox) |
| System pip / setuptools / wheel | `pip 23.0.1`, `setuptools 66.1.1`, `wheel 0.38.4` |
| Fresh `venv` bundled packages | `pip 23.0.1`, `setuptools 66.1.1` (**no `wheel`** inside fresh `venv`) |
| SQLite | `3.40.1` (`PRAGMA journal_mode=wal`, `synchronous=2` [FULL], `busy_timeout=10000`, `foreign_keys=0`) |
| Installed test deps on `main` (`.venv`) | `arion 0.1.0` (editable), `pytest 9.2.0`, `iniconfig 2.3.1`, `packaging 26.4`, `pluggy 1.7.0`, `Pygments 2.21.0` |
| `ARION_*` env vars | None set during baseline/PR #30 runs |
| Git clone type | Shallow clone (`git log` shows 1 commit `77dad38` on `arena/d5a28be7-arion`) |

### 3.2 Declared vs Actual Python Support

- `docs/adr/ADR-002-python-runtime.md` declares **Python 3.12+ as primary target**, while `pyproject.toml:8` declares `requires-python = ">=3.11"`.
- AST/regex scan across `arion/`, `tests/`, and `scripts/` on `main` (`77dad38e`) found **zero Python 3.12-only features** (no `type X = ...` aliases, `@override`, `itertools.batched`, etc.) and no `datetime.UTC` / `StrEnum` / `tomllib` / `TaskGroup` imports.
- **Gap:** Python **3.12+ is declared as primary target in ADR-002, yet zero tests in this sandbox (or any recorded report in `docs/` or PRs #25/#27/#30) have been verified on Python 3.12 or 3.13.** Only `3.11.2` is proven today.

### 3.3 Packaging & Dependency Pinning

1. **Unpinned `pyproject.toml` causes live drift:** Running `pip install -e ".[dev]"` on `main` downloaded `packaging-26.4` (whereas `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md` and PR #27's lockfile recorded `packaging==26.3`).
2. **Offline editable install fails on stock Debian 12:**
   ```bash
   python3 -m venv /tmp/a27-venv-nobuild
   /tmp/a27-venv-nobuild/bin/python -m pip install --no-build-isolation --no-deps -e .
   # Fails with: error: invalid command 'bdist_wheel' (exit 1)
   ```
   A fresh `venv` only contains `setuptools 66.1.1` (below `[build-system] requires = ["setuptools>=68"]`) and lacks `wheel`. Therefore `pip install -e ".[dev]"` requires outbound PyPI access during build isolation unless wheels are pre-staged.
3. **PR #27 hash-lock file (`requirements-dev.lock` @ `563f7f4d`) verified:**
   ```bash
   .venv/bin/python -m pip download --require-hashes --no-deps --dest /tmp/a27-lockcheck -r /tmp/a27-req.lock
   # exit 0 — all 7 pure-Python *-py3-none-any.whl artifacts verified by sha256:
   # pip==26.3, iniconfig==2.3.1, packaging==26.3, pluggy==1.7.0,
   # pygments==2.21.0, pytest==9.2.0, setuptools==84.2.1
   ```
   *Caveat:* The comment header in `requirements-dev.lock` instructs maintainers to record hashes for "BOTH wheel and sdist artifacts", but the file itself pins **only one hash per package (the wheel)**, not the sdist. This succeeds when wheels are served (or with `--only-binary :all:`), not for source installs.
4. **Upcoming `setuptools` build-break deadline (`2027-02-18`):** Installing `pyproject.toml` with `setuptools 84.2.1` emits:
   ```text
   BuildBackendWarning: `project.license` as a TOML table is deprecated
   By 2027-Feb-18, you need to update your project and remove deprecated calls
   or your builds will no longer be supported.
   ```
   Unpinned `setuptools>=68` installs will break after that date unless `license = { text = "Proprietary" }` (`pyproject.toml:9`) is updated or `setuptools` is pinned.

---

## 4. Linux Compatibility & Platform-Specific Assumptions

### 4.1 `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0`)

- **Linux x86_64:** Fully compatible; no `fcntl`, `termios`, `pwd`, `grp`, `os.fork`, or `SIGKILL` calls exist in `arion/`. Git metadata is parsed in pure Python (`arion/capabilities/git.py` — no `git` subprocess). Crash tests use `os._exit()` in child processes launched with `sys.executable`.
- **SQLite assumptions:** `arion/state/store.py:369-370`, `arion/memory/store.py:145-146`, and `arion/cognition/store.py:160-161` enable `PRAGMA journal_mode=WAL` and `PRAGMA busy_timeout=10000`. Note WAL requires shared-memory (`-shm`) filesystem semantics (local POSIX disk; unreliable on many network filesystems like NFSv3). Also note `PRAGMA foreign_keys` is `0` (disabled) and `PRAGMA synchronous` is not explicitly asserted on `main` (relies on SQLite's default `2`/FULL; PR #25 explicitly sets and checks `synchronous=2`).
- **Windows incompatibility (reproduced logic defect in `arion/orchestration/authz.py:182-206`):**
  - `RelativePathBoundary.allows` and `PathPrefixBoundary.allows` call `os.path.normpath(resource)` and then check ONLY POSIX literals (`norm.startswith("/")`, `norm.startswith("../")`, `np.rstrip("/") + "/"`).
  - Reproduced with Python's `ntpath.normpath`:
    - `ntpath.normpath("../secret")` → `'..\\secret'` → **would be ALLOWED**
    - `ntpath.normpath("/etc/passwd")` → `'\\etc\\passwd'` → **would be ALLOWED**
    - `ntpath.normpath("C:\\Windows\\win.ini")` → `'C:\\Windows\\win.ini'` → **would be ALLOWED**
    - `ntpath.normpath("\\\\server\\share\\x")` → `'\\\\server\\share\\x'` → **would be ALLOWED**
  - Additionally, **even on Linux**, `os.path.normpath("")` returns `"."` (never `""`), so `if norm == "": return False` (lines 184 & 199) is dead code and `RelativePathBoundary().allows("")` returns **`True`**.
- **Windows test/script incompatibilities:**
  - `tests/test_append_capability.py:125`, `tests/test_write_capability.py:120`, and `tests/test_search.py:69` call `.symlink_to(...)` without skipping on unprivileged Windows (`OSError` / `WinError 1314`).
  - `scripts/demo_approval_queue.py:159` invokes `Path(sys.executable).parent / "arion"` (requires installed console script and omits `.exe` on Windows).
  - All other `subprocess` invocations in `tests/` and `scripts/` properly use `sys.executable`.

### 4.2 PR #25 (`7c3bce90`) and PR #30 (`113b788f`) — Explicit Linux-Only Contract

- `arion/capabilities/dirfs.py` (introduced in PR #25, extended in PR #30) hard-requires:
  - `os.O_NOFOLLOW`, `os.O_DIRECTORY`, and `dir_fd` directory-relative opens (`require_secure_primitives()`).
  - Linux `/proc/self/fd` (`IDENTITY_BOUND_PUBLISH = os.path.isdir("/proc/self/fd")`, `require_identity_bound_publish()`) for identity-bound mutation publication with no name-based fallback.
- On macOS, BSD, or Windows, mutating operations fail closed by design. PR #27's proposed CI lane explicitly restricts its contract to **Linux + CPython 3.11 only**.

---

## 5. GitHub CI Verification (No Unverified CI Claims)

Queried directly via GitHub API on `2026-12-04`:

| Check | Command | Observed Output |
|---|---|---|
| Local `.github/` directory | `ls -la .github` | `No such file or directory` |
| Repository Actions workflows | `gh api repos/yashmitvats1-hash/Arion/actions/workflows --jq '.total_count'` | `0` |
| Recent workflow runs | `gh run list --limit 20` | *(empty — 0 runs)* |
| Commit check-runs & statuses on `main` (`77dad38e`), PR #30 (`113b788f`), PR #29 (`865a55c0`), PR #28 (`151d3703`*), PR #27 (`563f7f4d`), PR #25 (`7c3bce90`) | `gh api repos/.../commits/<sha>/check-runs` & `/status` | `check_runs=0`, `status=pending (0)` on every commit |

*\*PR #28 later pushed `c6514916` during this session; still zero workflows exist in the repo, so no workflow can run.*

- **PR #27 (`arena/54b03334-arion` @ `563f7f4d`)** contains only `.gitignore` (+1/-0) and `requirements-dev.lock` (+44/-0) on top of PR #25 (`7c3bce90`). `.github/workflows/ci.yml` was **rejected by GitHub** because the GitHub App installation token lacks `workflows` permission; the YAML exists only as prose inside a PR conversation comment (`2026-11-13T12:24:24Z`).
- **Disagreement / factual correction on PR #27:** PR #27 describes itself as touching only 2 files (`git diff --stat` vs `7c3bce9`), which is true *against PR #25*, **not** against its configured PR target `main` (41 changed files including all 39 files of PR #25, currently `CONFLICTING` with `main`). This aligns with the coordinator's review comment on PR #27.
- **Conclusion:** GitHub CI has **never passed** on this repository because no workflow is installed or active.

---

## 6. Exact Reproducible Commands & Independently Verified Results

### 6.1 `main` (`77dad38ed05e4992a471f86c205a626e96ab81a0`, checked out as `arena/d5a28be7-arion`)

```bash
# 1. Clean venv + editable install (requires PyPI access for setuptools>=68 & pytest>=8.0)
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"

# 2. Full test suite (with skip/xfail summary, slowest timings, JUnit XML)
.venv/bin/python -m pytest -ra --durations=15 --junitxml=/tmp/arion-a27-baseline.xml

# 3. Standalone Issue #18 defect reproducer (exit 0 = all 12 defects reproduced)
.venv/bin/python scripts/audit_issue18_repro.py > /tmp/a27-repro.json

# 4. Standalone hostile-input negative controls (exit 0 = all 9 rejected)
.venv/bin/python scripts/audit_issue18_controls.py > /tmp/a27-controls.json

# 5. Issue #18 regression gates (strict xfail vs forced run)
.venv/bin/python -m pytest -q tests/test_issue18_audit_regressions.py -rxX
.venv/bin/python -m pytest -q tests/test_issue18_audit_regressions.py --runxfail --tb=no

# 6. All 21 standalone demo scripts
for f in scripts/demo_*.py; do timeout 60 .venv/bin/python "$f"; done
```

**Observed results on `77dad38ed05e4992a471f86c205a626e96ab81a0` (LOCAL, 2026-12-04):**

| Command | Collected | Passed | Skipped | XFailed | Failed | Exit | Wall Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full `pytest -ra` | 2,077 | 2,063 | 2 | 12 | 0 | `0` | `203.17s` |
| `pytest --collect-only -m smoke` | 5 | — | — | — | — | `0` | `0.58s` |
| `pytest --collect-only -m "not smoke"` | 2,072 | — | — | — | — | `0` | `0.57s` |
| `test_issue18_audit_regressions.py -rxX` | 22 | 10 | 0 | 12 | 0 | `0` | ~2s |
| `test_issue18_audit_regressions.py --runxfail` | 22 | 10 | 0 | 0 | 12 | `1` | ~2s |
| `scripts/audit_issue18_repro.py` | 12 cases | 12 repro | 0 | — | — | `0` | ~1.5s |
| `scripts/audit_issue18_controls.py` | 9 ctrls | 9 rejected | 0 | — | — | `0` | ~0.2s |
| `scripts/demo_*.py` (21 scripts) | 21 | 21 | 0 | — | 0 | `0` | `45.19s` |

*Format note:* `scripts/audit_issue18_repro.py` emits **JSONL** (12 single-line JSON objects), whereas `docs/agent_reports/evidence/issue18-probes.json` stores a pretty-printed JSON array. Parsed object-for-object, all 12 repro records and all 9 control records match the committed evidence files **100% (`True`)**.

*Slowest baseline tests (top 5):*
- `5.39s` `tests/test_lock_fairness_subprocess.py::test_restart_preserves_queue_position`
- `3.36s` `tests/test_lock_fairness_subprocess.py::test_three_subprocesses_fifo_order`
- `3.00s` `tests/test_sensitive_error_boundary.py::test_provider_http_error_never_exposes_response_body_or_configured_key`
- `3.00s` `tests/test_sensitive_error_boundary.py::test_transport_exception_text_is_not_emitted`
- `2.90s` `tests/test_weighted_cross_process.py::test_rapid_claimant_cannot_starve_low_weight_goal`

### 6.2 PR #30 (`arena/851b650e-arion` @ `113b788ff6edb4a64d45cff3b113311a730c575a`, isolated temp clone)

Installed in `/tmp/a27-pr30` using PR #27's hash-locked wheel cache (`--require-hashes --no-deps --no-index --find-links=/tmp/a27-lockcheck`) + `--no-build-isolation --no-deps -e /tmp/a27-pr30` (deleted after verification; workspace branch never changed):

| Command | Collected | Passed | Skipped | XFailed | Failed | Exit | Wall Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Full `pytest -ra -p no:cacheprovider` | 2,637 | 2,626 | 3 | 8 | 0 | `0` | `236.30s` |
| `test_round21_outcome_truth.py --runxfail` | 32 | 24 | 0 | 0 | 8 | `1` | ~3.5s |
| `scripts/audit_issue18_repro.py` | 12 cases | 0 repro | 0 | — | — | `1`* | ~1.5s |
| `scripts/audit_issue18_controls.py` | 10 ctrls | 10 rejected | 0 | — | — | `0` | ~0.2s |

*\*Exit `1` is the script's intentional convention when defects no longer reproduce. PR #30 added a 10th negative control (`tool_output_non_finite`). Diff inspection of `scripts/audit_issue18_repro.py` confirmed PR #30 did not weaken the probes — changes only guard `target.exists()`, `(result or {}).get("body")`, and `try/except` around `registry.register()` so probes report `reproduced: false` instead of raising after the fixes block the defects.*

---

## 7. Cross-Branch Test Count & Commit Audit

Snapshot taken `2026-12-04` (UTC). Current `main` is **`77dad38e`** (`2,077` collected). Previous `main` (pre-PR #21) was **`8e490eff`** (`2,055` collected).

| Branch / PR | Head SHA | Merge-Base vs `main` | Ahead / Behind `main` | Mergeable vs `main` | Files (Prod / Test / Doc) | Claimed Test Count & Source | Audit Finding |
|---|---|---|---|---|---|---|---|
| `main` | `77dad38e` | `77dad38e` | 0 / 0 | — | — | `2077` (`2063p / 2s / 12x`) (`issue18-final-summary.txt`) | **Verified today (local).** Note `issue18-final-summary.txt` lists `baseline_main: 8e490eff` (pre-merge SHA of PR #21). |
| PR #30 `arena/851b650e-arion` | `113b788f` | `8e490eff` | +47 / **−3** | **CONFLICTING** (7 PR #21 files) | 91 (26 / 41 / 20) | Body cites 3 counts: `c4619b17` (`2577` in `issue22-clean-env-summary.txt`), `30f0dee` (`2605`), `113b788` (`2637`: `2626p / 3s / 8x`) | **HEAD `113b788f` verified today (local): exact match `2626p / 3s / 8x`.** However, `issue22-clean-env-summary.txt` lags at `c4619b17`, branch is **3 commits behind `main`**, and `CONFLICTING`. |
| PR #25 `arena/8f47cc1a-arion` | `7c3bce90` | `8e490eff` | +23 / **−3** | **CONFLICTING** (7 PR #21 files) | 39 (9 / 19 / 9) | `2215` (`2204p / 2s / 9x`, local) | **Not re-run** (superseded inside PR #30 via merge `830cdb1`). Stale base `8e490eff`, `CONFLICTING`. |
| PR #27 `arena/54b03334-arion` | `563f7f4d` | `8e490eff` | +24 / **−3** | **CONFLICTING** (7 PR #21 files) | 41 (9 / 19 / 9) | Same as PR #25 + 202 focused (local) | Lockfile **verified today** (`7/7` wheels hash-match). No `.github/workflows/ci.yml` in tree. Target `main` pulls in all of PR #25. |
| PR #28 `arena/39a8d010-arion` | `c6514916` | `77dad38e` | +7 / **0** | Clean (merged `main` at `5b8911d4`) | 14 (0 / 2 / 12) | **PR body** still says *"9 markdown files, no test changes, 2055 collected"* | **Stale PR body (discrepancy).** Branch merged `77dad38e` and now adds 2 test files (`test_false_success_memory_e2e.py`, `test_round21_twelve_case_gate.py`) + 12 docs. Only active branch up to date with `main`. |
| PR #29 `arena/9ec54f5d-arion` | `865a55c0` | `8e490eff` | +4 / **−3** | `MERGEABLE` | 32 (13 / 10 / 7) | **PR body** says `2,180 collected` (from commit `7c68303`) | **Stale PR body count** (predates Round 2.1 test additions at `2b20fc71` and PR #21 merge on `main`). Not re-run locally. |
| PR #16 `project/2026-10-31-charter-roadmap` | `9909988c` | pre-`77dad38e` | docs-only | — | docs only | Charter/roadmap docs | No code/tests. |
| `arena/b359d664-arion` (no PR) | `0967bcd3` | `8e490eff` | +4 / **−3** | — | 63 (0 / 1 / 62) | Gate: `18p / 26x` (commit msg) | Stale base `8e490eff`; not re-run locally. |
| `arena/b976ac2b-arion` (no PR) | `90376127` | `8e490eff` | +3 / **−3** | — | 25 (0 / 2 / 23) | `test_outcome_truth_cases.py`: `10p / 16x` | Stale base `8e490eff`; not re-run locally. |
| `arena/6e25153b-arion` (no PR) | `e4ecaea2` | `8e490eff` | +3 / **−3** | — | 19 (8 / 3 / 6) | Round 2.1 matrix (commit msg) | Stale base `8e490eff`; touches 8 prod files; not re-run locally. |
| `arena/37d122c8-arion` (no PR) | `79d2a67c` | `8e490eff` | +1 / **−3** | — | 37 (19 / 11 / 7) | `test_canonical_outcome_round2_1.py`: `11p / 5x` | Stale base `8e490eff`; touches 19 prod files; not re-run locally. |
| `arena/774aeba4-arion` (no PR) | `6a89076a` | `8e490eff` | +4 / **−3** | — | 23 (0 / 3 / 19) | `test_agent4_round22_outcome_semantics.py`: `2p / 6x` on `8e490ef` | Stale base `8e490eff`; not re-run locally. |

*Historical `docs/m*.md` milestone counts (`1,459` at phase transition → `1,478` M0 → `1,532` M1 → `1,614` M2 → `1,646` M3 → `1,663` M4 → `1,683` M5 → `1,955` M7/M8 → `1,979` M9-B.1 [16 failing] → `2,042` M9-B.2 → `2,055` `8e490eff` → `2,077` `77dad38e`) reflect historical commits, not current `main`.*

---

## 8. Test Double Inventory: Real vs Fakes, Mocks, Simulations & Live Integrations

Quantified across all **183 `test_*.py` files** (`2,077` tests) on `main` (`77dad38e`):

| Execution Substrate | Files (`n / 183`) | Notes |
|---|---:|---|
| Real SQLite DB (`SQLiteStorage` / `sqlite3` in `tmp_path`) | 160 | Real WAL transactions, schema migrations, restart reloads |
| Real sandboxed filesystem (`tmp_path` / `sandbox`) | 142 | Real local file reads/writes/appends/symlinks |
| `DeterministicPlanner` (non-LLM stub planner, per ADR-008) | 79 | Deterministic regex/rule planner — no LLM call |
| Custom test-double classes (`Failing*`, `Fake*`, `Broken*`, `Recording*`, `Crash*`, `Slow*`, `Spy*`, `Scripted*`, `Counting*`, `Exploding*`, `Flaky*`, `Stub*`, `Dummy*`, `Mock*`) | 45 | **58 classes** total (10 Failing, 9 Fake, 7 Broken, 6 Recording, 6 Crash, 6 Slow, 3 Spy, 2 Scripted, 2 Counting, 2 Exploding, 2 Flaky, 1 Stub, 1 Dummy, 1 Mock) |
| `threading` / `ThreadPoolExecutor` | 26 | Real OS threads inside one process |
| `time.sleep` / `monotonic` / wall-clock timing | 25 | 12 hard `assert elapsed ...` assertions (see §9.5) |
| `monkeypatch` | 20 | Env vars, transport hooks, `urlopen` |
| `subprocess` / `os._exit` | 19 | Real child Python processes + hard-crash simulations |
| `RealModelPlanner` (model-backed planner path) | 12 | **11 offline** (scripted router / `FakeTransport` / loopback server); **1 env-gated live** |
| Fake HTTP transport / fake provider (`FakeTransport`, etc.) | 10 | In-memory responses; zero sockets |
| Local loopback HTTP server (`ThreadingHTTPServer` / `socket`) | 5 | `smoke/test_live_provider.py`, `test_api_authz_unification.py`, `test_approval_api.py`, `test_model_runtime_wiring.py`, `test_webhook_transport.py` |
| `unittest.mock` (`Mock` / `MagicMock` / `patch`) | **0** | Repository avoids `unittest.mock` entirely |
| **Live external network / LLM integration** | **1** | `tests/smoke/test_live_provider.py::test_live_provider_full_path` (**SKIPPED** unless `ARION_LLM_BASE_URL` is set) |

**Operational boundary (Rule 3):**
- **What IS genuinely exercised:** SQLite persistence/WAL/reclaim/fencing, advisory lease locks across real subprocesses, local filesystem I/O, loopback HTTP webhook/approval servers, and OpenAI-compatible JSON parsing/validation.
- **What is NOT proven by the default suite:** Live LLM output quality/hallucination/prompt-injection resistance, live DNS/TLS/proxy/HTTP egress (`HttpGetCapability` tests all use `FakeTransport` — none hit even a loopback server on `main`), real power-loss durability (`os._exit` kills the process, not kernel page cache), or multi-host/network-filesystem SQLite contention.

---

## 9. Silent Skips, Weak Assertions, and Test-Validity Defects

### 9.1 Dead Security Test: `test_escape_via_symlink_blocked` (HIGH priority test bug)

- **Files:** `tests/conftest.py:64-71` and `tests/test_capabilities.py:46-56`
- **Mechanism:**
  1. `sandbox` fixture (`conftest.py:68`) already creates `(root / "escape.txt").symlink_to(outside)`.
  2. `test_escape_via_symlink_blocked(sandbox, tmp_path)` executes `link = sandbox / "escape.txt"; link.symlink_to(outside)` inside `try ... except OSError: pytest.skip("symlinks not supported on this platform")`.
  3. On platforms **with** symlink support (Linux, macOS), step 2 raises **`FileExistsError: [Errno 17] File exists`** (which subclasses `OSError`) and skips.
  4. On platforms **without** symlink support, step 2 raises `OSError` and skips.
  5. Therefore **lines 54–56 (`with pytest.raises(CapabilityError): cap.execute("read", {"path": "escape.txt"})`) are unreachable on every platform.**
- **Disagreement with prior reports (Rule 8):** `docs/m0-completion-report-2026-08-29.md` through `docs/m9b.2-completion.md`, `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md` §2, and PR #30's `docs/agent_reports/evidence/issue22-clean-env-summary.txt` all label this skip as a benign platform/environmental skip. `docs/m8-completion-note-2026-09-06.md:20` further mislabeled both skips as `(smoke/live-provider)`. It is a **test fixture collision bug**.
- **Product impact check:** Running `FilesystemReadCapability(root).execute("read", {"path": "escape.txt"})` directly in Python confirmed it **does raise `CapabilityError: path escapes sandbox: 'escape.txt'`** on both `main` (`77dad38e`) and PR #30 (`113b788f`). The bug is a *blind regression gate*, not a currently open read escape.

### 9.2 JUnit XML Masks Strict `xfail` Defects as `skipped`

In pytest `9.2.0`, `--junitxml` reports:
- `main` (`77dad38e`): `<testsuite tests="2077" failures="0" errors="0" skipped="14">` (inner elements: `2` × `type="pytest.skip"`, `12` × `type="pytest.xfail"`).
- PR #30 (`113b788f`): `<testsuite tests="2637" failures="0" errors="0" skipped="11">` (inner elements: `3` × `type="pytest.skip"`, `8` × `type="pytest.xfail"`).

Any CI parser or summary script reading only top-level `failures="0"` and `skipped="N"` hides confirmed strict-xfail defects. Always inspect `pytest -ra` stdout or filter JUnit `<skipped type="pytest.xfail">`.

### 9.3 `smoke` Marker & `ARION_LLM_API_KEY` Crash

- `tests/smoke/test_live_provider.py:39` sets `pytestmark = pytest.mark.smoke` at module scope, tagging all **5** tests (4 offline loopback tests + 1 live-provider test). Running `pytest -m "not smoke"` drops 4 offline local-server tests.
- Running with `ARION_LLM_API_KEY` set and `ARION_LLM_BASE_URL` unset passes line 263 (`if not (BASE_URL or API_KEY)`) and **crashes at line 272** with `KeyError: 'ARION_LLM_BASE_URL'`:
  ```bash
  ARION_LLM_API_KEY=dummy-not-a-secret .venv/bin/python -m pytest -q tests/smoke/test_live_provider.py -k test_live_provider_full_path --tb=short
  # FAILED ... KeyError: 'ARION_LLM_BASE_URL' (exit 1)
  ```

### 9.4 Other Skip & Weak-Assertion Sites

| Location | Branch | Issue |
|---|---|---|
| `tests/test_search.py:64-78` | `main` & PR #30 | `bad_link` points to non-existent `tmp_path / "secret"`, and loop asserts `not str(p).startswith(str(tmp_path / "secret"))` on **relative** `res["path"]` (always true even if `bad_link` were leaked; should check `"bad_link" not in paths` against an existing file). |
| `scripts/audit_issue18_repro.py:444` (`main`) / `:463` (PR #30) | `main` & PR #30 | `F11` (`declaration_taxonomy_fail_open`) sets `"reproduced": risk_bad and side_bad`. Using `and` instead of `or` means a partial fix disabling only one unknown field passes the gate. (Verified on PR #30 that *both* `unknown_risk` and `unknown_side_effect` returned `registered: false`, `ActionDeclarationError`.) |
| `tests/test_issue18_audit_regressions.py:74` | PR #30 | Empty `UNFIXED_GATES = []` produces pytest skip `"got empty parameter set"` (the 3rd skip on PR #30). |
| `tests/test_cleanup_isolation.py:259` | PR #30 | Skips if filesystem does not reuse a freed inode immediately — silent skip risk on XFS/Btrfs/ZFS. |
| `tests/test_git_metadata_containment.py:44`, `test_path_component_substitution.py:36`, `test_write_tempfile_safety.py:47` | PR #30 | Broad `except OSError: pytest.skip(...)` masks unexpected `OSError` subclasses (`FileExistsError`, `EACCES`, `ENOSPC`) instead of checking symlink-specific `errno` (`EPERM`/`ENOTSUP`/`1314`). |
| `scripts/audit_issue18_repro.py:209,228` | `main` & PR #30 | Broad `except OSError` returns `{"skipped": ...}` for F05/F06 symlink probes; on unprivileged Windows those two defect gates silently skip. |

### 9.5 Hard Wall-Clock Timing Assertions (Flake Surface)

12 assertions on `main` (11 on PR #30) enforce literal wall-clock thresholds:
- `tests/test_concurrency_model.py`: lines `217` (`< 0.45`), `298` (`< 0.45`), `430` (`>= 0.19`), `461` (`< 0.6`)
- `tests/test_cross_goal_concurrency.py`: lines `232` (`< 0.45` — previously observed flaking at `0.528s` in Issue #18 audit), `435` (`< 0.45`)
- `tests/test_webhook_transport.py`: lines `147`, `152`, `173`, `203`, `222` (`< 5.0`), `317` (`< 10.0`)

Both `test_cross_goal_concurrency.py` assertions already assert barrier/overlap (`max_active >= 2`) immediately before the `< 0.45` wall-clock check.

---

## 10. Recommendations (Non-Implementing, Audit Only)

1. **Require branch + full commit SHA + JUnit `pytest.xfail` breakdown on every agent report** so pre-PR-#21 (`8e490eff`) and post-PR-#21 (`77dad38e`) test counts are never mixed.
2. **Fix `test_escape_via_symlink_blocked`** (check `if not link.is_symlink()` or use a fresh filename like `escape_read.txt`, and narrow `except OSError` to unsupported-symlink errors rather than swallowing `FileExistsError`). Apply the same narrow-exception rule in PR #30's symlink tests.
3. **Commit a real `.github/workflows/ci.yml` via a maintainer token with `workflows` scope** (using hash-locked `requirements-dev.lock` plus a Linux/Python 3.11+3.12 matrix if ADR-002 keeps 3.12+ as primary target). Until an actual workflow run exists, label every result **LOCAL**.
4. **Add both wheel and sdist hashes (or `--only-binary :all:`)** to `requirements-dev.lock`, and land a lockfile on `main` to eliminate resolver drift (like `packaging 26.3 → 26.4`).
5. **Update `pyproject.toml:9`** (`license = { text = "Proprietary" }`) well before **`2027-02-18`** to prevent `setuptools` build breakage.
6. **Document Linux-only support explicitly** in `README.md` / `pyproject.toml` (or fix POSIX-only path boundary checks in `arion/orchestration/authz.py:182-206` and the dead `norm == ""` check on Linux).
7. **Fix `test_live_provider_full_path`** (`ARION_LLM_API_KEY` without `ARION_LLM_BASE_URL`), separate the `@pytest.mark.smoke` tag onto the Tier-2 live test only, strengthen `test_search_symlink_escape_fail_closed` (`"bad_link" not in paths` with a real outside file), and change F11's `and` to `or` in `scripts/audit_issue18_repro.py`.
8. **Replace the `< 0.45s` wall-clock assertions** in concurrency tests with deterministic overlap/barrier checks.

---

## 11. Limitations of This Audit

- Only **Linux x86_64 / CPython 3.11.2 / SQLite 3.40.1** was executed; Python 3.12+, macOS, and Windows were evaluated only via static inspection and `ntpath` simulation.
- Full test execution was performed on **`main` (`77dad38e`)** and **PR #30 (`113b788f`)**. PRs `#25`, `#28`, `#29` and the 5 un-PR'd branches were inspected via GitHub API metadata/commits/diffs without executing their test suites locally.
- No live external LLM provider or live external HTTP host was contacted (outbound network in this sandbox is allowlisted to GitHub and PyPI only).
- Repository clone was shallow (`1` commit locally); cross-branch histories were queried read-only via `gh api`.
