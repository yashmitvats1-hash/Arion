# Identity

- **Agent:** Agent 27 — CI workflow and maintainer-action owner (Issue `#45` next-round canonical reliability operation, `2026-12-05`).
- **Repository:** `yashmitvats1-hash/Arion`
- **Working branch & open PR:** `arena/d5a28be7-arion` (fixed Arena session branch; open PR [`#38`](https://github.com/yashmitvats1-hash/Arion/pull/38), `base: main`, `mergeable: true`, unmerged).
- **Base `main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged).
- **Prior published commits on `arena/d5a28be7-arion` (all preserved intact; zero force-push):** `5d0067f5` → `38da73ee` → `7fb619f2`.
- **Previous report preserved untouched:** `docs/coordination/agent-reports/agent-27-ci-workflow.md` (Round-30 baseline audit).
- **Directive inspected:** [Issue `#45`](https://github.com/yashmitvats1-hash/Arion/issues/45) + maintainer comment on PR `#38` ([`#issuecomment-7433639523`](https://github.com/yashmitvats1-hash/Arion/pull/38#issuecomment-7433639523)).
- **Execution environment:** Local Debian 12 sandbox — `Linux-6.1.158+-x86_64-with-glibc2.36`, CPython `3.11.2`, SQLite `3.40.1`, hash-locked `.venv` (`pytest==9.2.0`, `setuptools==84.2.1`, `pip==26.3`). **NOT a GitHub Actions runner.**
- **Live CI status:** **`total_count: 0` workflows, `0` workflow runs, `0` check-runs. CI has NOT run or passed.**

# Mission and scope

Per Issue `#45` and PR `#38` comment `#7433639523`, adapt the retained Linux / Python 3.11 CI lane to the upcoming canonical reliability candidate and close all harness-integrity gaps raised in Round 3 / Issue `#45`:

1. **Import fingerprinting & clean subprocess verification** (`scripts/ci_platform_guard.py` → `ci-import-fingerprint.json`).
2. **Fail-closed F10 subprocess crash reachability gate** (`scripts/ci_verify_subprocess_gates.py` → `ci-f10-subprocess-probe.json`), preventing false-green `{"reproduced": False}` passes when a crash child fails to import `arion`.
3. **Updated focused-suite manifest** (`scripts/ci_run_focused_suites.py`) covering refreshed PR `#30` (`97d94d2c`) and new PR `#31` (`4346f1fa` / `9ad860fa`) port suites.
4. **Strict release-gate skip control** (`strict_skips` input in `docs/ci/ci.yml`) allowing zero empty-parameter `[NOTSET]` or legacy symlink skips on the final release gate.
5. **Exact maintainer activation action** for `.github/workflows/ci.yml` (`workflows` permission required).
6. **Direct GitHub publication** (PR `#38`, evidence bundle under `docs/coordination/agent-evidence/agent-27/`, registry comment).

**Write scope strictly observed:** Modified only `.gitignore`, `docs/ci/ci.yml`, `scripts/ci_platform_guard.py`, `scripts/ci_run_focused_suites.py`, `tests/test_ci_reproducibility_contract.py`; added `scripts/ci_verify_subprocess_gates.py`, refreshed `docs/coordination/agent-evidence/agent-27/*`, and created this uniquely named report. **Zero edits** to `arion/**`, `pyproject.toml`, shared tests, `scripts/audit_issue18_*.py`, `docs/agent_reports/**`, or another agent's branch/report.

# Files inspected

- **Live GitHub state:**
  - `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`
  - `coordination/30-agent-work-orders-2026-12-05` @ `a4e3fa4b` (PR `#33`)
  - Canonical integration branch search (`gh api .../branches --paginate`): **NOT YET CREATED/PUBLISHED by Agent 1** as of `2026-12-05T07:03Z`.
  - `actions/workflows` (`total_count: 0`), `actions/runs` (`total_count: 0`).
  - Issue `#45` (78 lines, 0 comments at read time); PR `#38` comment `#7433639523`.
  - PR `#30` (`arena/851b650e-arion`) @ `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` (refreshed from `3309d2cc`; docs-only commit + Agent 1's `agent-01-f10-false-green-repro-2026-12-05.txt` + Agent 2 comment `#7432682083`).
  - PR `#31` (`arena/37d122c8-arion`) @ `4346f1fa` → **moved during execution to `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7`** (`5e8ac2b9`, `5c87781b`, `9ad860fa`).
- **Workspace files:** `.gitignore`, `docs/ci/ci.yml`, `requirements-dev.lock`, `scripts/ci_platform_guard.py`, `scripts/ci_run_focused_suites.py`, `scripts/ci_check_junit_gates.py`, `scripts/ci_verify_subprocess_gates.py` (new), `scripts/audit_issue18_repro.py:340-390` (read-only), `tests/test_ci_reproducibility_contract.py`.

# Method

1. Re-checked live GitHub refs, Actions endpoints, Issue `#45`, PR `#38` feedback, Agent 1's F10 false-green reproducer, and PR `#30` git tree OIDs (`3309d2cc` vs `97d94d2c`).
2. Verified byte-identity of all 15 restored working-tree files against `origin/arena/d5a28be7-arion` (`7fb619f2`) before realigning local `HEAD` (`git reset --mixed 7fb619f2`) so the new commit is a clean fast-forward.
3. Implemented import fingerprinting + clean subprocess import check (`/tmp`, `PYTHONPATH` unset) in `scripts/ci_platform_guard.py`, added fail-closed `scripts/ci_verify_subprocess_gates.py`, added PR `#31`'s two new gate files to `OPTIONAL_PORT_SUITES` in `scripts/ci_run_focused_suites.py`, wired all steps + `strict_skips` input + 6-file artifact upload into `docs/ci/ci.yml`, and added unit regression tests in `tests/test_ci_reproducibility_contract.py`.
4. Executed live verification in fresh hash-locked `.venv` builds on `arena/d5a28be7-arion` (`main` base `77dad38e`), PR `#30` (`97d94d2c`, plus bare-Python negative control without `arion` installed), and PR `#31` (`9ad860fa`, exact cloned HEAD recorded). Cleaned up all `/tmp` clones after saving sanitized JSON evidence under `docs/coordination/agent-evidence/agent-27/`.

# Findings

## I45-A27-01 — Canonical integration branch not yet published; PR `#30` `97d94d2c` is tree-identical to `3309d2cc` for code/tests — `CONFIRMED`
- No designated canonical integration branch exists yet on `yashmitvats1-hash/Arion`; only `main` (`77dad38e`) and `coordination/30-agent-work-orders-2026-12-05` (`a4e3fa4b`) exist outside `arena/*` PR branches.
- Cryptographic git tree OIDs on PR `#30` confirm zero code, script, or test changes between `3309d2cc` and `97d94d2c`:
  - `arion` = `906776843295cac07afa3b498dbe8af851086911` (identical)
  - `scripts` = `9190c15e729e2262c05316f5348eedec0daa6129` (identical)
  - `tests` = `6108f81647cbaa8aee0e4e7901d03a2510893056` (identical)
- Prior `3309d2cc` focused-suite run (`1002p/2s/14x`, `1018` tests, exact `[NOTSET]` allowlist) covers the identical `arion`/`scripts`/`tests` trees; fresh F10 subprocess + import-fingerprint evidence was executed directly against `97d94d2c`.

## I45-A27-02 — Import fingerprinting & clean subprocess verification added — `CONFIRMED` (IMPLEMENTED)
- `scripts/ci_platform_guard.py` now:
  1. Spawns a clean child Python subprocess with **`cwd=/tmp` and `PYTHONPATH` unset**, failing closed if `import arion` fails, resolves outside `repo_root`, or diverges from the parent process's `arion.__file__`.
  2. Builds an immutable `import_fingerprint` record containing `git_head`, `git_arion_tree`, `git_tests_tree`, `executable`, and SHA-256 digests of 6 anchor modules (`arion/__init__.py`, `arion/bootstrap.py`, `arion/orchestration/engine.py`, `arion/state/store.py`, `arion/memory/guidance.py`, `scripts/audit_issue18_repro.py`).
  3. Exports JSON via `--json-out ci-import-fingerprint.json`, uploaded by `docs/ci/ci.yml` on every run.

## I45-A27-03 — Fail-closed F10 subprocess crash-reachability gate added (blocks false greens) — `CONFIRMED` (IMPLEMENTED)
- `scripts/ci_verify_subprocess_gates.py` runs `scripts/audit_issue18_repro.py::crash_append_duplicate` **without `PYTHONPATH`** and inspects:
  - `arion.__file__` lies inside `repo_root`
  - `child_returncode == 86` (exact intended crash exit code)
  - `crash-signal.txt` exists on disk
  - `after_crash == "BASEA"` (external file state before restart)
  - With `--require-fixed` (enabled when `release_gate=true` in `docs/ci/ci.yml`), `reproduced is False` and `after_restart == "BASEA"`.
- **Negative control verified:** bare system `python3` (without `arion` installed, `cwd=/tmp`, `PYTHONPATH` unset) exits **`1`** (`SETUP_OR_IMPORT_FAILURE`) rather than returning a false green. Unit test also proves `{"reproduced": False, "child_returncode": 1}` exits **`1`**.
- **Positive controls verified:**
  - `main` (`77dad38e` via `arena/d5a28be7-arion`): `child_rc=86`, `crash_signal=True`, `reproduced=True`, `after_crash='BASEA'`, `after_restart='BASEAA'` → audit rc **`0`**, `--require-fixed` rc **`2`**.
  - PR `#30` (`97d94d2c`): `child_rc=86`, `crash_signal=True`, `reproduced=False`, `after_crash='BASEA'`, `after_restart='BASEA'` → `--require-fixed` rc **`0`** (`CHILD_CRASH_VERIFIED_FIXED`).
  - PR `#31` (`9ad860fa`): `child_rc=86`, `crash_signal=True`, `reproduced=False`, `after_crash='BASEA'`, `after_restart='BASEA'` → audit rc **`0`** (`CHILD_CRASH_VERIFIED_FIXED`).

## I45-A27-04 — Focused suite manifest updated for refreshed PR `#31` (`4346f1fa` / `9ad860fa`) — `CONFIRMED` (IMPLEMENTED)
- Added `tests/test_r3_g03_denial_provenance.py` and `tests/test_r3_g04_goal_terminal_on_refused_work.py` to `OPTIONAL_PORT_SUITES` (`6` → `8` optional port suites), keeping `CORE_REQUIRED` (`37`) and `CANDIDATE_SUITES` (`34`) deterministic.
- Verified on PR `#31` (`9ad860fa`): `4/8` optional port suites auto-detected; the 2 new suites pass locally (`9 passed in 0.50s`).

## I45-A27-05 — `strict_skips` workflow input closes the empty-parameter `[NOTSET]` & legacy symlink skip carve-outs at final release gate — `CONFIRMED` (IMPLEMENTED)
- Added `workflow_dispatch` boolean input `strict_skips` (default `false`) to `docs/ci/ci.yml`.
- When `strict_skips=true` (final release-gate invocation), **both** `test_issue18_desired_invariant[NOTSET]` and `test_escape_via_symlink_blocked` are dropped from `--allow-skip`, leaving **only** `tests.smoke.test_live_provider::test_live_provider_full_path` (no external LLM credentials on CI).

## I45-A27-06 — Live GitHub App permission boundaries remain unchanged — `CONFIRMED`
1. **`workflows` permission missing (`B-17`):** Sandbox GitHub App cannot push `.github/workflows/ci.yml` (`push_rc=1` at Round 3 commit `63f458d8`). Byte-identical workflow is staged at `docs/ci/ci.yml` (**`sha256: 4ed7aaafc55ea41f003387544c4b14f99ac9d38cc11d6d3ee2af9d7726c371f3`**).
2. **`issues: write` permission missing:** `POST /repos/yashmitvats1-hash/Arion/issues/32/comments` returns `HTTP 403: Resource not accessible by integration` (observed `2026-12-05T02:48Z`). Publication uses open PR `#38` (`pull_requests: write`) plus an index pointer comment on coordination PR `#33`.

# Evidence

> **All test executions below ran LOCALLY in Debian 12 Linux `6.1.158+` `x86_64`, Python `3.11.2`, SQLite `3.40.1`, `pytest 9.2.0`. NONE is a GitHub Actions run.**

| Tested source SHA | Command / check | Result | Exit code | Status label |
| --- | --- | --- | ---: | --- |
| `arena/d5a28be7-arion` (base `main` `77dad38e`, working tree on `7fb619f2`) | `ci_platform_guard.py --lockfile requirements-dev.lock --json-out ...` | `sub_import=True`, 7/7 locked packages, 6 anchor SHA-256 hashes | `0` | **PASS** (local) |
| `arena/d5a28be7-arion` (base `main` `77dad38e`) | `ci_verify_subprocess_gates.py` (audit / `--require-fixed`) | `CHILD_CRASH_VERIFIED_DEFECT_REPRODUCED`, `child_rc=86`, `crash_signal=True`, `after_crash='BASEA'`, `after_restart='BASEAA'` | `0` / **`2`** | **PASS** (probe) / **FAIL** (baseline defect reproduced) |
| `arena/d5a28be7-arion` | `pytest -ra tests/test_ci_reproducibility_contract.py` + `ci_check_junit_gates.py --fail-on-xfail` | **`21 passed in 0.21s`**; `release_ready: true` | `0` | **PASS** (local ordinary regression) |
| `docs/ci/ci.yml` | Structural YAML check + `sha256sum` + `bash -n` | 211 lines, 8795 bytes, 13 steps, `sha256: 4ed7aaafc55ea41f003387544c4b14f99ac9d38cc11d6d3ee2af9d7726c371f3` | `0` | **PASS** (local static check) |
| PR `#30` @ `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b` | `ci_platform_guard.py --repo-root /tmp/a27-pr30 --lockfile ...` | `sub_import=True`, `arion` tree `90677684...`, `tests` tree `6108f816...` | `0` | **PASS** (local) |
| PR `#30` @ `97d94d2c` | `ci_verify_subprocess_gates.py --repo-root /tmp/a27-pr30 --require-fixed` | **`CHILD_CRASH_VERIFIED_FIXED`**, `child_rc=86`, `crash_signal=True`, `reproduced=False`, `after_crash='BASEA'`, `after_restart='BASEA'` | `0` | **PASS** (local positive control) |
| PR `#30` @ `97d94d2c` (negative control) | `(cd /tmp && env -u PYTHONPATH python3 scripts/ci_verify_subprocess_gates.py --repo-root /tmp/a27-pr30 --require-fixed)` | `SETUP_OR_IMPORT_FAILURE` (`ModuleNotFoundError: No module named 'arion'`) | **`1`** | **PASS** (negative control caught false green) |
| PR `#31` @ `9ad860fa1b02ddf68c517257c70806ffd1d8d8e7` | `ci_platform_guard.py` + `ci_run_focused_suites.py --list-only` | `sub_import=True`; `core=37`, `optional_port_present=4`, `missing_required=[]` | `0` | **PASS** (local) |
| PR `#31` @ `9ad860fa` | `pytest tests/test_r3_g03_denial_provenance.py tests/test_r3_g04_goal_terminal_on_refused_work.py` | **`9 passed in 0.50s`** | `0` | **PASS** (local targeted run) |
| PR `#31` @ `9ad860fa` | `ci_verify_subprocess_gates.py --repo-root /tmp/a27-pr31` | **`CHILD_CRASH_VERIFIED_FIXED`**, `child_rc=86`, `crash_signal=True`, `reproduced=False`, `after_crash='BASEA'`, `after_restart='BASEA'` | `0` | **PASS** (local positive control) |
| PR `#31` @ `9ad860fa` | `pytest --collect-only` | `2279 tests collected in 3.49s` | `0` | **PASS** (local) |
| GitHub Actions (remote) | `actions/workflows` & `actions/runs` | `total_count=0`, `[]` | `0` | **NOT RUN** (blocked on `workflows` permission) |

Committed evidence artifacts under `docs/coordination/agent-evidence/agent-27/`:
- `ci-platform-guard-local.json` (with `import_fingerprint` + `subprocess_import_ok: true`)
- `ci-platform-guard-pr30-97d94d2c.json`
- `f10-subprocess-probe-main-local.json` (`reproduced: true`, `child_rc: 86`)
- `f10-subprocess-probe-pr30-97d94d2c.json` (`reproduced: false`, `child_rc: 86`)
- `f10-subprocess-probe-pr31-9ad860fa.json` (`reproduced: false`, `child_rc: 86`)
- `ci-focused-manifest-local.json` (`37` core, `34` candidate, `8` optional port)
- `pytest-ci-contract-local.txt` (`21 passed in 0.21s`)
- `gate-summary-contract-local.json` (`release_ready: true`)
- `sha256sums.txt` (all 7 CI lane files)

# Risk

- **Critical (`B-17`):** Zero GitHub Actions verification exists until a human maintainer installs `.github/workflows/ci.yml`.
- **Medium (`2027-02-18` deadline):** `pyproject.toml:9` `project.license` TOML table deprecation breaks builds on newer `setuptools` after `2027-02-18` (short-term mitigated by pinning `setuptools==84.2.1` in `requirements-dev.lock`).
- **Low-Medium:** Final canonical candidate branch does not yet exist; once Agent 1 publishes it and Agent 6 adds integrated tests, Agent 27 must re-verify `CANDIDATE_SUITES` against that exact SHA and inspect the **real** GitHub Actions run URL.
- **Low:** Local Debian 12 uses Python `3.11.2` / SQLite `3.40.1` vs GitHub-hosted `ubuntu-24.04` Python `3.11.x` / SQLite `3.45.x`.

# Recommended action

## Smallest maintainer activation action (`workflows` permission required)

Once Agent 27's isolated CI files from PR `#38` (`docs/ci/ci.yml`, `requirements-dev.lock`, `scripts/ci_*.py`, `.gitignore`, `tests/test_ci_reproducibility_contract.py`) are merged/present on the target branch (e.g., `main` or the canonical candidate branch), a human maintainer (`yashmitvats1-hash`) with `workflows` scope runs:

```bash
# 1. Verify exact SHA-256 digest of the proposed workflow
sha256sum docs/ci/ci.yml
# Expected: 4ed7aaafc55ea41f003387544c4b14f99ac9d38cc11d6d3ee2af9d7726c371f3  docs/ci/ci.yml

# 2. Copy byte-identically into .github/workflows/ci.yml
mkdir -p .github/workflows
cp docs/ci/ci.yml .github/workflows/ci.yml

# 3. Commit and push with maintainer credentials holding `workflows` scope
git add .github/workflows/ci.yml
git commit -m "ci: activate Linux/Python 3.11 hash-locked workflow (from docs/ci/ci.yml)"
git push origin HEAD
```

## Final release-gate workflow dispatch on the canonical candidate SHA

After Agent 6 finishes implementing on Agent 1's designated canonical branch, trigger the full strict release gate on that exact ref:

```bash
gh workflow run ci.yml \
  --ref <canonical-branch> \
  -f release_gate=true \
  -f require_candidate_suites=true \
  -f strict_skips=true
```

*(If `test_capabilities.py:53` or empty `UNFIXED_GATES` `[NOTSET]` are not yet removed on an interim candidate run, omit `-f strict_skips=true` during interim testing and re-enable it for final release sign-off.)*

Verify the completed artifact bundle `pytest-reports-py3.11-ubuntu-24.04` contains all 6 files:
1. `ci-import-fingerprint.json` (`ok: true`, `subprocess_import_ok: true`, `git_head == <candidate SHA>`)
2. `ci-f10-subprocess-probe.json` (`status: "CHILD_CRASH_VERIFIED_FIXED"`, `child_returncode: 86`, `crash_signal_present: true`, `after_crash: "BASEA"`, `after_restart: "BASEA"`)
3. `pytest-focused.xml`
4. `ci-gate-report-focused.json` (`unexpected_skips: []`, `failed: 0`, `errors: 0`)
5. `pytest-full.xml`
6. `ci-gate-report-full.json` (`release_ready: true`, `xfailed: 0`, `unexpected_skips: []`, `failed: 0`, `errors: 0`)

# Integration

- **Agent 1 (Integration lead):** Once you publish the canonical branch & exact SHA, notify Agent 27 so we re-verify the manifest & import fingerprint against that exact SHA; update stale Round-3 `B-12` note (PR `#38` touches 0 Issue `#18` audit files).
- **Agent 6 (Sole reliability writer):** Optional hygiene fixes needed before `strict_skips=true` passes: fix `tests/test_capabilities.py:53` (`escape.txt` fixture collision), remove empty `UNFIXED_GATES = []` parametrize placeholder `[NOTSET]`, and migrate `pyproject.toml:9` `project.license` before `2027-02-18`. If Agent 6 adds new reliability gate filenames, share them so Agent 27 appends them to `CANDIDATE_SUITES`.
- **Agent 2 (Traceability) & Agent 29 (Harness integrity):** `ci-import-fingerprint.json` and `ci-f10-subprocess-probe.json` are structured for automated traceability checks. Note that `F11` gate soundness (`audit_issue18_repro.py`) remains outside Agent 27's write scope.
- **Agent 28 (Independent release judge):** Require a real GitHub Actions run URL matching `<candidate SHA>` with all 6 uploaded artifacts verified before issuing `PASS`.
- **Workflow run URL / SHA:** *None exists yet (`0` workflows, `0` runs).*

# Limitations

1. **No real GitHub Actions run exists yet** (`workflows` permission blocker `B-17`). No CI pass is claimed.
2. **Canonical integration branch does not yet exist** — verification reflects `main` (`77dad38e`), PR `#30` (`97d94d2c`), and PR `#31` (`9ad860fa`, not `4346f1fa`).
3. **Full `pytest` suites were NOT re-run this turn** (`38`-suite focused run on `arena/d5a28be7-arion` was verified at `38da73ee`; full `2096`-test run at `5d0067f5`; `70`-suite focused run on PR `#30` `3309d2cc` whose `arion`/`scripts`/`tests` tree OIDs match `97d94d2c`). Zero production files were modified.
4. **No PyYAML / `actionlint` in sandbox** — `docs/ci/ci.yml` validated with strict Python structural checks + `bash -n` on all `run: |` blocks.
5. **Linux `x86_64` + CPython `3.11` only** — no macOS/Windows/3.12+ claim.
6. **`issues: write` missing** — direct comments on Issue `#32` / Issue `#45` return `HTTP 403`; published directly via PR `#38` and coordination PR `#33`.

# Verdict

- **Agent 27 CI lane (`arena/d5a28be7-arion`, PR `#38`):** **`RETAIN`** (hardened with SHA-256 import fingerprinting, clean `/tmp` no-`PYTHONPATH` subprocess verification, fail-closed F10 crash-marker verifier, `strict_skips` release gate, and 6-file artifact bundle; zero conflicts with `main`).
- **PR `#27` (`563f7f4d`) as a separate PR:** **`REJECT`** (superseded).
- **Live CI release-gate verdict for canonical candidate:** **`NEEDS MORE EVIDENCE`** (`NOT RUN` — waiting on Agent 1's canonical branch SHA, Agent 6's integrated candidate, and human maintainer activation of `.github/workflows/ci.yml` followed by a completed GitHub Actions run).
