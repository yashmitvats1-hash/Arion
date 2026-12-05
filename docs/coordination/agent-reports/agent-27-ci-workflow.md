# Identity

- **Agent:** Agent 27 — CI workflow and maintainer-action owner (ARION 30-Agent Reliability Operation, `2026-12-05`).
- **Repository:** `yashmitvats1-hash/Arion`
- **Working branch:** `arena/d5a28be7-arion` (active isolated CI branch, branched from `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`).
- **Prior published commit on `origin/arena/d5a28be7-arion`:** `5d0067f5b0ab54bf058082c918a5c8a0c95f5e5f` (Round 3 CI lane, preserved intact — no history rewrite / no force-push).
- **Coordination packet inspected:** `coordination/30-agent-work-orders-2026-12-05` @ `621d3e6eb074811f612563b715a684a7233fbea5` (`docs/coordination/30-agent-work-orders-2026-12-05.md`, 378 lines).
- **Date:** `2026-12-05` (local sandbox UTC clock `2026-12-04`; repo timestamps verified via GitHub API).
- **Execution environment:** Local Debian 12 sandbox — `Linux-6.1.158+-x86_64-with-glibc2.36`, CPython `3.11.2`, SQLite `3.40.1`, hash-locked `.venv` (`pytest==9.2.0`, `setuptools==84.2.1`, `pip==26.3`). **NOT a GitHub Actions runner.**
- **Live CI status:** **ZERO live workflows, ZERO workflow runs, ZERO check-runs** across `main`, PR `#30`, PR `#31`, and `arena/d5a28be7-arion`. **CI has NOT passed.**

# Mission and scope

Inspect, verify, and harden Agent 27's isolated Linux / Python 3.11 CI lane (`docs/ci/ci.yml`, `requirements-dev.lock`, `scripts/ci_platform_guard.py`, `scripts/ci_run_focused_suites.py`, `scripts/ci_check_junit_gates.py`, `.gitignore`, and Agent 27's isolated `tests/test_ci_reproducibility_contract.py`) against the live heads shaping the canonical reliability candidate:

- `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged since Round 3)
- PR `#30` (`arena/851b650e-arion`) @ `3309d2cc4eb3da5e045891b411a125542179762c` (`[CONFLICTING]`, **MOVED** from `0b00b323` since Round 3; canonical base candidate)
- PR `#31` (`arena/37d122c8-arion`) @ `baa315b885c34e282ea4e8e450498d5459d59db6` (`[CONFLICTING]`, **NEW** since Round 3; selective requirements source for interrupted-step recovery & legacy memory revalidation)
- Agent 3 contract branch (`arena/b359d664-arion`) @ `f10fda73` (reference test paths only)

**Write scope strictly observed:**
- Modified only Agent 27's own CI artifacts on `arena/d5a28be7-arion`: `docs/ci/ci.yml`, `scripts/ci_check_junit_gates.py`, `scripts/ci_run_focused_suites.py`, and Agent 27's isolated `tests/test_ci_reproducibility_contract.py` (present only on `arena/d5a28be7-arion`).
- Created only this unique report: `docs/coordination/agent-reports/agent-27-ci-workflow.md`.
- **Zero edits** to `arion/**` (solely owned by Agent 6 for the canonical candidate), `pyproject.toml`, shared tests, shared audit harness (`scripts/audit_issue18_*.py`), `docs/agent_reports/**` (preserving Round 2.3's `AGENT_27_TEST_REPRODUCIBILITY_AUDIT.md` untouched), or any other agent's branch/report.
- **No** PR merges, branch switching, branch creation, force-pushes, or permission bypasses.

# Files inspected

## Live GitHub refs and metadata
- `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged from Round 3; 0 check-runs, status `pending (0)`).
- `coordination/30-agent-work-orders-2026-12-05` @ `621d3e6eb074811f612563b715a684a7233fbea5` (`docs/coordination/30-agent-work-orders-2026-12-05.md`).
- `origin/arena/d5a28be7-arion` @ `5d0067f5b0ab54bf058082c918a5c8a0c95f5e5f` (1 commit ahead of `main`, 0 behind, 9 files).
- Open PRs inspected:
  - PR `#30` (`arena/851b650e-arion` @ `3309d2cc4eb3da5e045891b411a125542179762c`, `[CONFLICTING]`, **123 changed files**, **43 test files** via paginated `/pulls/30/files`; **MOVED** from `0b00b323`).
  - PR `#31` (`arena/37d122c8-arion` @ `baa315b885c34e282ea4e8e450498d5459d59db6`, `[CONFLICTING]`, 69 changed files; **NEW**).
  - PR `#29` (`arena/9ec54f5d-arion` @ `39ade732`, `[MERGEABLE]`), PR `#28` (`arena/39a8d010-arion` @ `0ffa5179`, `[MERGEABLE]`), PR `#27` (`arena/54b03334-arion` @ `563f7f4d`, `[CONFLICTING]`, stale base `8e490eff`), PR `#25` (`arena/8f47cc1a-arion` @ `7c3bce90`, `[CONFLICTING]`), PR `#16` (`project/2026-10-31-charter-roadmap` @ `9909988c`, `[MERGEABLE]`).
- Sibling Round 3 branches inspected via metadata/compare: `arena/b359d664-arion` (`f10fda73`, Agent 3), `arena/0078b87a-arion` (`cbd98b0d`, Agent 8), `arena/10181e62-arion` (`fcaae323`), `arena/b976ac2b-arion` (`1b1f6913`, Agent 10), `arena/ab1896cc-arion` (`82b66737`, Agent 24), `arena/c1c7c4b5-arion` (`5a2714b6`, Agent 22).
- Repository Actions state: `actions/workflows` (`total_count: 0`), `gh run list` (empty), commit `check-runs` (`0` on `main`, PR `#30`, PR `#31`, `arena/d5a28be7-arion`).
- Upstream GitHub Action commits verified live via `gh api repos/<owner>/<repo>/commits/<sha>`:
  - `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (`v7.0.1`, `2026-07-17T18:45:11Z`)
  - `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (`v7.1.0`, `2026-10-22T02:33:06Z`)
  - `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9` (`v7.0.2`, `2026-10-07T10:00:52Z`)

## Workspace & remote repository files read
- `docs/ci/ci.yml` (inspected & updated: 159 -> 171 lines, `7059` bytes, `sha256: 494121ba6d9604fb1fd7a887312e8540843425ae5e0fc5f19cc14a741195a549`)
- `requirements-dev.lock` (45 lines; 7 pure-Python wheel sha256 pins — unchanged)
- `scripts/ci_platform_guard.py` (211 lines — unchanged)
- `scripts/ci_run_focused_suites.py` (inspected & updated: 166 -> 203 lines)
- `scripts/ci_check_junit_gates.py` (inspected & updated: 289 -> 263 lines)
- `tests/test_ci_reproducibility_contract.py` (inspected & updated: 463 -> 509 lines, 19 -> 20 tests)
- `.gitignore` (adds `pytest-*.xml` and `ci-gate-report*.json` — unchanged)
- `pyproject.toml` (diffed against PR `#30` `3309d2cc` and PR `#31` `baa315b8`: **0 diff**)
- Remote files on PR `#30` (`3309d2cc`): `docs/agent_reports/ARION_ROUND_3_SUBMISSION_VERDICTS.md`, `docs/agent_reports/ARION_ROUND_3_BLOCKERS.md`, `docs/agent_reports/evidence/round3-conflict-matrix.txt`, `tests/test_round3_coordination_gates.py`, `tests/test_capabilities.py` (lines 46–56).
- Remote files on PR `#31` (`baa315b8`): `tests/test_r22_c08_interrupted_steps.py`, `tests/test_memory_legacy_revalidation.py`.

# Method

1. **Live GitHub & branch-alignment check:** Verified `origin/arena/d5a28be7-arion` (`5d0067f5`), check-runs on 4 heads, Actions workflow count, PR `#30` delta (`0b00b323..3309d2cc`), paginated PR `#30` file list (`gh api --paginate .../pulls/30/files`), PR `#31` (`baa315b8`) test/CI files, `pyproject.toml` diffs across heads, and byte-identity of all 9 local files against `5d0067f5` before fast-forwarding local `HEAD` (`git reset --mixed 5d0067f5`) to preserve published history.
2. **Line-by-line security & correctness audit** of `docs/ci/ci.yml`, `requirements-dev.lock`, `scripts/ci_platform_guard.py`, `scripts/ci_run_focused_suites.py`, `scripts/ci_check_junit_gates.py`, and `tests/test_ci_reproducibility_contract.py` against all Agent 27 invariants (triggers, Linux/Python 3.11 contract, immutable action SHA pins, `contents: read`, fork safety, zero secrets, `persist-credentials: false`, hash-locked wheel installs, strict-xfail honesty, exact skip allowlist, artifact upload).
3. **Isolated `/tmp` shallow-clone verification** (cleaned up after runs; never switching the workspace branch) against PR `#30` (`3309d2cc`) and PR `#31` (`baa315b8`) using fresh hash-locked `.venv` installs built solely from `requirements-dev.lock` plus `--editable . --no-deps --no-build-isolation` verified from `/tmp`.
4. **Live JUnit XML node-ID measurement** on PR `#30` (`3309d2cc`) and PR `#31` (`baa315b8`) to eliminate wildcard skip allowlisting.
5. **Minimal surgical fixes** applied inside Agent 27's owned CI lane, followed by re-execution of the platform guard, CI contract test suite (20 tests), negative boundary controls, focused suites on both `arena/d5a28be7-arion` (38 suites) and PR `#30` `3309d2cc` (70 suites), release-gate (`--fail-on-xfail`) exit-code check, strict-skip exit-code check, YAML structural check, and `bash -n` syntax validation of every workflow `run: |` block.

# Findings

## F-A27-01 — No live GitHub Actions workflow exists; App token lacks `workflows` scope — `CONFIRMED`
- **Evidence level:** Reproduced (live GitHub API + Round 3 rejected push `63f458d8cb953ba783731440c0ccb275e6a2c139`).
- `actions/workflows` returns `total_count=0`; `gh run list` is empty; `check-runs` is `0` on `main` (`77dad38e`), PR `#30` (`3309d2cc`), PR `#31` (`baa315b8`), and `arena/d5a28be7-arion` (`5d0067f5`).
- In Round 3, pushing `.github/workflows/ci.yml` failed with `push_rc=1`:
  `refusing to allow a GitHub App to create or update workflow '.github/workflows/ci.yml' without 'workflows' permission`.
- **Note:** GitHub inspects every commit in a pushed range, so `.github/workflows/ci.yml` must remain absent from commits pushed by this sandbox token. The byte-identical workflow lives at `docs/ci/ci.yml` (`sha256: 494121ba6d9604fb1fd7a887312e8540843425ae5e0fc5f19cc14a741195a549`).

## F-A27-02 — Over-broad wildcard in `docs/ci/ci.yml` skip allowlist could hide `F05`/`F06` skips — `CONFIRMED` (FIXED in `docs/ci/ci.yml`)
- **Evidence level:** Reproduced on PR `#30` (`3309d2cc`) and PR `#31` (`baa315b8`) JUnit XML; regression test passes.
- Round 3's `docs/ci/ci.yml` passed `--allow-skip "tests.test_issue18_audit_regressions::test_issue18_desired_invariant*"`.
- On PR `#30` (`3309d2cc`), where `UNFIXED_GATES = []`, pytest emits the exact JUnit node ID:
  `tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET]`.
- On `main` (`77dad38e`, 12 unfixed gates) and PR `#31` (`baa315b8`, 9 unfixed gates), live Issue #18 defect probes (`[F05-git-dotgit-symlink]`, `[F06-write-temp-symlink]`, etc.) share the identical prefix `test_issue18_desired_invariant`. A trailing `*` would silently allow those probes to skip without failing the gate.
- **Fix applied:** Replaced the wildcard with the exact node ID `tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET]` in both focused and full-suite gate checks, and added a permanent assertion in `tests/test_ci_reproducibility_contract.py`.

## F-A27-03 — Direct-call wildcard bug in `scripts/ci_check_junit_gates.py::analyze_junit_xml()` — `CONFIRMED` (FIXED)
- **Evidence level:** Observed in code (`scripts/ci_check_junit_gates.py:128` at `5d0067f5`); regression test passes.
- `analyze_junit_xml()` previously checked `nid.startswith(p) for p in allow if p.endswith("*")` without stripping the trailing `*`, returning `False` for direct Python callers (masked only when invoked via `main()`, which had a redundant post-pass using `_matches_allow()`).
- **Fix applied:** `analyze_junit_xml()` now delegates directly to `_matches_allow(nid, allow)`, and the redundant 20-line post-pass in `main()` was removed.

## F-A27-04 — Round 3 focused-suite manifest missed 10 PR `#30` (`3309d2cc`) test files — `CONFIRMED` (FIXED)
- **Evidence level:** Reproduced via paginated `gh api --paginate repos/yashmitvats1-hash/Arion/pulls/30/files` (note: unpaginated `gh pr view 30 --json files` silently truncated at 100 of 123 files!).
- 4 new PR `#30` suites were absent from `CANDIDATE_SUITES`:
  - `tests/test_cleanup_isolation.py`
  - `tests/test_git_metadata_aliases.py`
  - `tests/test_read_list_descriptor_containment.py`
  - `tests/test_round3_coordination_gates.py` (added in `3309d2cc`: `R3-G01`..`R3-G06`, 7 tests, 4 strict xfails)
- 6 baseline `main` suites modified by PR `#30` were absent from `CORE_REQUIRED`:
  - `tests/test_fingerprint_hardening.py`, `tests/test_checkpoint_retention.py`, `tests/test_scheduler_restart.py`, `tests/test_cross_goal_concurrency.py`, `tests/test_step_skipped.py`, `tests/test_replanning.py`.
- **Fix applied:** Updated `scripts/ci_run_focused_suites.py` to:
  - `CORE_REQUIRED`: **37** suites (all verified present on `main` `77dad38e`, PR `#30` `3309d2cc`, and PR `#31` `baa315b8`).
  - `CANDIDATE_SUITES`: **34** suites (33 PR `#25`/`#30` security & Round 2.1/2.2/3 coordination suites + `tests/test_ci_reproducibility_contract.py`).
  - `OPTIONAL_PORT_SUITES`: **6** selective port suites (`test_r22_c08_interrupted_steps.py`, `test_memory_legacy_revalidation.py` from PR `#31`; `test_round2_outcome_truth.py`, `test_round2_retrieval_provenance.py`, `test_round2_strategy_outcome_achievement.py`, `test_round3_learning_path_gates.py` from Agent 3) that execute automatically whenever present without failing `--require-candidate-suites` if renamed during Agent 6's canonical port.

## F-A27-05 — Workflow hardening improvements in `docs/ci/ci.yml` — `CONFIRMED` (FIXED)
- **Evidence level:** Observed in code; `bash -n` and structural checks pass.
- **Subprocess import verification outside repo root:** Changed `python -c 'import arion; ...'` to `(cd /tmp && python -c 'import arion; print("arion:", arion.__file__)')` so editable installation is proven without relying on repo-root `cwd` in `sys.path`.
- **Focused-suite JUnit gate summary:** Added a dedicated `ci_check_junit_gates.py` step immediately after `pytest-focused.xml` producing `ci-gate-report-focused.json` (uploaded alongside `ci-gate-report-full.json` with `if: always()`), so focused-suite counts are preserved even if the full suite times out or fails.
- **Concurrency safety:** Changed `cancel-in-progress: true` to `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` so `push` to `main` and `workflow_dispatch` release-gate runs are never canceled mid-flight.

## F-A27-06 — PR `#30` (`3309d2cc`) has 14 unresolved strict-xfail defect gates; PR `#31` (`baa315b8`) has 9 unfixed Issue #18 defects — `CONFIRMED`
- **Evidence level:** Reproduced locally (`pytest` + `ci_check_junit_gates.py` + `--runxfail`).
- On PR `#30` (`3309d2cc`), focused execution (70 suites) runs `1018` tests: `1002 passed, 2 skipped, 14 xfailed` (`72.80s`). The 14 strict xfails are: 8 Round 2.1 (`R21-C03`, `C05`, `C07`×3, `C11`×2, `C12`), 2 Round 2.2 (`R22-C08` `run_task`/`run_tasks`), and 4 Round 3 coordination gates (`R3-G01`, `R3-G02`, `R3-G03`, `R3-G06` — verified `3 passed, 4 failed`, rc `1` under `--runxfail`).
- On PR `#31` (`baa315b8`), running `test_r22_c08_interrupted_steps.py` + `test_memory_legacy_revalidation.py` + `test_issue18_audit_regressions.py` yields `28 passed, 9 xfailed` (`F01`, `F02`, `F05`, `F06`, `F07`, `F08`, `F09`, `F11`, `F12` remain unfixed).
- Both PR `#30` and PR `#31` carry zero `pyproject.toml` changes relative to `main`, so `requirements-dev.lock` works identically on all three heads.

## F-A27-07 — PR `#27` (`563f7f4d`) remains unusable as a separate PR — `CONFIRMED`
- **Evidence level:** Observed in code & independently reproduced (Round 3 + corroborated in PR `#30` `ARION_ROUND_3_SUBMISSION_VERDICTS.md:33-40`).
- Stale base `8e490eff` (`[CONFLICTING]`, pulls 39 PR `#25` files), no workflow file in git tree, 16/23 hardcoded focused test files missing on `main` (pytest rc `4`), no strict-xfail release gate, no unexpected-skip guard, and `requirements-dev.lock` lacked `--only-binary :all:` / `--no-deps`.

## F-A27-08 — Factual correction to Agent 1's `ARION_ROUND_3_BLOCKERS.md` row `B-12` — `CONFIRMED` (NOT REPRODUCED against `a27`)
- **Evidence level:** Reproduced via live GitHub API compare (`main...arena/d5a28be7-arion`) and PR `#30`'s own `evidence/round3-conflict-matrix.txt:38`.
- `ARION_ROUND_3_BLOCKERS.md` (PR `#30` @ `3309d2cc`) row `B-12` claims: *"The three issue-18 audit assets are modified by six branches (PR #30, PR #31, a22r3, a27, a19, a24), so each conflicts with main and with the others."*
- **That claim is FALSE for `a27` (`arena/d5a28be7-arion` @ `5d0067f5`):** `gh api compare/main...arena/d5a28be7-arion` confirms `ahead=1, behind=0, merge_base=77dad38e, files=9` with **zero** modifications to any Issue #18 audit asset. PR `#30`'s own `round3-conflict-matrix.txt:38` agrees: `main (77dad38) x a27 (5d0067f): rc=0 conflicts=0 (prod 0, tests 0, other 0)`.

## F-A27-09 — Remaining baseline build/test defects outside Agent 27 write scope — `CONFIRMED`
- **Evidence level:** Reproduced locally.
- `tests/test_capabilities.py:46-56::test_escape_via_symlink_blocked` still collides with `conftest.py`'s `escape.txt` and silently skips on Linux (`FileExistsError` caught by `except OSError`) on both `main` (`77dad38e`) and PR `#30` (`3309d2cc`). Active symlink read containment is covered by `tests/test_ci_reproducibility_contract.py::test_filesystem_read_symlink_escape_actively_blocked`. Once Agent 6 (or test owner) fixes `test_capabilities.py:53`, remove that `--allow-skip` line from `.github/workflows/ci.yml`.
- `pyproject.toml:9` `project.license` TOML table triggers `setuptools==84.2.1` `BuildBackendWarning` stating builds **will break after `2027-02-18`** (~76 days remaining from `2026-12-04`).

## F-A27-10 — Security & reproducibility checklist audit of `docs/ci/ci.yml` — `CONFIRMED`

| Control | Status | Verification in `docs/ci/ci.yml` |
| --- | --- | --- |
| Triggers | PASS | `pull_request` (`[main]`), `push` (`[main]`), `workflow_dispatch` (`release_gate`, `require_candidate_suites`) |
| Runner / Python | PASS | `ubuntu-24.04` (GitHub-hosted only, never self-hosted), Python `"3.11"`, `timeout-minutes: 45` |
| Immutable action pins | PASS | All 3 `uses:` refs pinned to live-verified 40-char commit SHAs (`v7.0.1`, `v7.1.0`, `v7.0.2`) |
| Least privilege | PASS | Top-level `permissions: contents: read` only; zero write scopes |
| Fork safety | PASS | `pull_request` only; `pull_request_target` forbidden and unit-tested |
| Secrets | PASS | Zero `secrets.*` references |
| Checkout credentials | PASS | `persist-credentials: false` |
| Hash-locked deps | PASS | `--require-hashes --only-binary :all: --no-deps -r requirements-dev.lock` (7 pure-Python wheel sha256s) |
| Offline editable install | PASS | `--editable . --no-deps --no-build-isolation` + import verified from `/tmp` |
| No error masking | PASS | Zero `continue-on-error`, `\|\| true`, or `\|\| :`; every `run: \|` starts with `set -eu` |
| Strict-xfail honesty | PASS | `ci_check_junit_gates.py` separates `pytest.xfail` from `pytest.skip`; `--fail-on-xfail` exits `2` on `release_gate=true` |
| Exact skip allowlist | PASS | Zero wildcards; exact node IDs only (`test_live_provider_full_path`, `test_issue18_desired_invariant[NOTSET]`, temporary `test_escape_via_symlink_blocked`) |
| Artifact upload | PASS | `if: always()`, `retention-days: 14`, uploads `pytest-focused.xml`, `pytest-full.xml`, `ci-gate-report-focused.json`, `ci-gate-report-full.json` |
| Concurrency | PASS | `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` |

# Evidence

> **Evidence discipline:** All executions below ran **locally** in Debian 12 Linux `6.1.158+` `x86_64`, Python `3.11.2`, SQLite `3.40.1`, `pytest 9.2.0`. **NONE is a GitHub Actions run.**

| Target head (exact SHA) | Command | Result | Exit code | Evidence level |
| --- | --- | --- | ---: | --- |
| `arena/d5a28be7-arion` (on `5d0067f5` + this commit's CI edits; base `main` `77dad38e`) | `.venv/bin/python -m pip install --require-hashes --only-binary :all: --no-deps -r requirements-dev.lock` | 7/7 wheels verified | `0` | Reproduced |
| `arena/d5a28be7-arion` | `(cd /tmp && /home/user/Arion/.venv/bin/python -c 'import arion; print(arion.__file__)')` | `/home/user/Arion/arion/__init__.py` | `0` | Reproduced |
| `arena/d5a28be7-arion` | `.venv/bin/python scripts/ci_platform_guard.py --lockfile requirements-dev.lock` | PASS (`linux`, `3.11.2`, `sqlite=3.40.1`, `proc_fd=True`, `symlinks=True`) | `0` | Reproduced |
| `arena/d5a28be7-arion` | `.venv/bin/python -m pytest -ra -p no:cacheprovider tests/test_ci_reproducibility_contract.py` | **`20 passed in 0.19s`** | `0` | Ordinary regression test passes |
| `arena/d5a28be7-arion` | `.venv/bin/python scripts/audit_issue18_controls.py \| wc -l` | `9` NDJSON control records | `0` | Reproduced |
| `arena/d5a28be7-arion` | `.venv/bin/python scripts/ci_run_focused_suites.py --junitxml=pytest-focused.xml` | 38 suites (`37` core + `1` CI contract): **`434 passed, 1 skipped, 12 xfailed` (`447` total, `48.97s`)** | `0` | Ordinary regression test passes |
| `arena/d5a28be7-arion` | `scripts/ci_check_junit_gates.py pytest-focused.xml` (audit / `--fail-on-xfail` / strict-skip) | Audit: `NOT RELEASE-READY` (`12` xfail, `1` allowed skip, `0` unexpected) | `0` / **`2`** / **`1`** | Reproduced |
| `arena/d5a28be7-arion` | `.venv/bin/python -m pytest --collect-only -p no:cacheprovider` | **`2097 tests collected in 3.09s`** | `0` | Reproduced |
| `arena/d5a28be7-arion` @ `5d0067f5` *(prior commit; 0 prod changes since)* | `.venv/bin/python -m pytest -ra -p no:cacheprovider --junitxml=pytest-full.xml` | **`2082 passed, 2 skipped, 12 xfailed` (`2096` total, `246.23s`)** | `0` | Local full suite passes *(at `5d0067f5`)* |
| PR `#30` (`arena/851b650e-arion` @ `3309d2cc4eb3da5e045891b411a125542179762c`) | `ci_platform_guard.py` + `audit_issue18_controls.py` | Guard PASS; `10` NDJSON controls | `0` | Reproduced |
| PR `#30` @ `3309d2cc` | `ci_run_focused_suites.py --repo-root /tmp/a27-pr30 --require-candidate-suites --list-only` | `core=37`, `candidate_present=33`, `missing_required=["tests/test_ci_reproducibility_contract.py"]` | `2` *(before `jq` pipe)* | Reproduced |
| PR `#30` @ `3309d2cc` | `ci_run_focused_suites.py --repo-root /tmp/a27-pr30 --junitxml=/tmp/pr30-focused.xml` | 70 suites: **`1002 passed, 2 skipped, 14 xfailed` (`1018` total, `72.80s`)** | `0` | Ordinary regression test passes |
| PR `#30` @ `3309d2cc` | `ci_check_junit_gates.py /tmp/pr30-focused.xml` (exact `[NOTSET]` allowlist; audit / `--fail-on-xfail`) | `NOT RELEASE-READY`: `14` xfails, `2` allowed skips (`test_escape_via_symlink_blocked`, `test_issue18_desired_invariant[NOTSET]`), `0` unexpected skips | `0` / **`2`** | Reproduced |
| PR `#30` @ `3309d2cc` | `pytest tests/test_round3_coordination_gates.py` (normal / `--runxfail`) | Normal: `3 passed, 4 xfailed` (`1.10s`); `--runxfail`: **`3 passed, 4 failed`** (`G01`, `G02`, `G03`, `G06`) | `0` / **`1`** | Reproduced |
| PR `#30` @ `3309d2cc` | `pytest --collect-only -p no:cacheprovider` | **`2668 tests collected in 0.64s`** (`+7` vs `0b00b323`) | `0` | Reproduced |
| PR `#31` (`arena/37d122c8-arion` @ `baa315b885c34e282ea4e8e450498d5459d59db6`) | `ci_platform_guard.py` + `audit_issue18_controls.py` | Guard PASS; `9` NDJSON controls | `0` | Reproduced |
| PR `#31` @ `baa315b8` | `pytest tests/test_r22_c08_interrupted_steps.py tests/test_memory_legacy_revalidation.py tests/test_issue18_audit_regressions.py` | **`28 passed, 9 xfailed` (`2.32s`)** | `0` | Ordinary regression test passes |
| PR `#31` @ `baa315b8` | `ci_run_focused_suites.py --repo-root /tmp/a27-pr31 --list-only` | `core=37`, `candidate_present=0`, `optional_port_present=2` (`test_r22_c08_interrupted_steps.py`, `test_memory_legacy_revalidation.py`), `missing_required=[]` | `0` | Reproduced |
| PR `#31` @ `baa315b8` | `pytest --collect-only -p no:cacheprovider` | **`2270 tests collected in 0.58s`** | `0` | Reproduced |
| `docs/ci/ci.yml` | Structural YAML check + `sha256sum docs/ci/ci.yml` | 171 lines, 7059 bytes, 12 steps, balanced `${{ }}`, 0 tabs, `bash -n` PASS; sha256 `494121ba6d9604fb1fd7a887312e8540843425ae5e0fc5f19cc14a741195a549` | `0` | Reproduced |
| GitHub Actions (remote) | `gh api repos/yashmitvats1-hash/Arion/actions/workflows` & `gh run list` | `total_count=0`, `[]` | `0` | **NO CI RUN EXISTS** |

# Risk

- **Critical operational gap (B-17):** Until a human maintainer with `workflows` permission commits `.github/workflows/ci.yml`, every PR and branch in `yashmitvats1-hash/Arion` merges with **zero automated independent GitHub Actions verification**.
- **Upcoming build break (Medium, `2027-02-18`):** `pyproject.toml:9` `project.license` TOML table breaks on `setuptools` after `2027-02-18` (76 days from `2026-12-04`). Mitigated short-term by pinning `setuptools==84.2.1` in `requirements-dev.lock`, but should be converted to an SPDX string (`license = "MIT"` or appropriate license + `license-files`) before the next lockfile bump.
- **Residual temporary skip allowlist entry (Low):** `tests.test_capabilities::test_escape_via_symlink_blocked` remains in `--allow-skip` until `tests/test_capabilities.py:53` is fixed (mitigated by active non-colliding `tests/test_ci_reproducibility_contract.py::test_filesystem_read_symlink_escape_actively_blocked`).
- **Platform boundary (Low if enforced):** Arion's mutation publication contract is Linux + Python 3.11 only; `scripts/ci_platform_guard.py` fails closed on macOS/Windows or other Python minor versions rather than claiming support.
- **Unverified runner differences (Low-Medium):** Local Debian 12 uses Python `3.11.2` / SQLite `3.40.1` / Linux `6.1.158+`, whereas GitHub-hosted `ubuntu-24.04` runs newer Python `3.11.x` / SQLite `3.45.x` / kernel. Only a real GitHub Actions run can close that gap.

# Recommended action

## Proposed `.github/workflows/ci.yml`
The exact, byte-identical, validated 171-line workflow file is committed at **`docs/ci/ci.yml`** (`sha256: 494121ba6d9604fb1fd7a887312e8540843425ae5e0fc5f19cc14a741195a549`). Do **not** alter permissions, triggers, action SHAs, `--require-hashes --only-binary :all: --no-deps`, or the exact `[NOTSET]` skip allowlist when installing it.

## Smallest maintainer activation action (`workflows` permission required)
A human maintainer (`yashmitvats1-hash`, using a PAT / SSH key / GitHub Web UI account with `workflows` scope) performs **these exact commands** after bringing `arena/d5a28be7-arion`'s CI files (`docs/ci/ci.yml`, `requirements-dev.lock`, `scripts/ci_*.py`, `.gitignore`, `tests/test_ci_reproducibility_contract.py`) onto the target branch (or directly onto `main` / the canonical PR branch):

```bash
# 1. Verify exact workflow digest before copying
sha256sum docs/ci/ci.yml
# Expected: 494121ba6d9604fb1fd7a887312e8540843425ae5e0fc5f19cc14a741195a549  docs/ci/ci.yml

# 2. Copy byte-identically into .github/workflows/ci.yml
mkdir -p .github/workflows
cp docs/ci/ci.yml .github/workflows/ci.yml

# 3. Commit and push with maintainer credentials holding `workflows` scope
git add .github/workflows/ci.yml
git commit -m "ci: activate Linux/Python 3.11 hash-locked workflow (from docs/ci/ci.yml)"
git push origin HEAD
```

### Post-activation release-gate check on the canonical candidate SHA
Once Agent 6's canonical reliability candidate PR is open (and `.github/workflows/ci.yml` is present on `main`):
1. Confirm the automatic `pull_request` workflow run completes on the **exact** candidate head SHA (`gh run list --branch <canonical-branch>` and `gh api repos/yashmitvats1-hash/Arion/commits/<sha>/check-runs`).
2. Before declaring release readiness, trigger the strict release gate manually against the exact candidate ref:
   ```bash
   gh workflow run ci.yml \
     --ref <canonical-branch> \
     -f release_gate=true \
     -f require_candidate_suites=true
   ```
   This **fails closed (exit `2`)** if ANY strict-xfail defect gate remains or if ANY of the 34 `CANDIDATE_SUITES` is missing.
3. Wait for the run to conclude `success`, inspect uploaded `pytest-reports-py3.11-ubuntu-24.04` (`ci-gate-report-full.json` must show `"release_ready": true`), and record the real GitHub Actions run URL + exact head SHA.
4. Once `tests/test_capabilities.py:53` is fixed, remove the `--allow-skip "tests.test_capabilities::test_escape_via_symlink_blocked"` lines from `.github/workflows/ci.yml` (and `docs/ci/ci.yml`).
5. **Do not** grant `workflows` scope to automated sandbox agents unless explicitly intended; human-gated activation of `.github/workflows/` preserves least privilege.

# Integration

- **Agent 1 (Coordinator):**
  - Update `ARION_ROUND_3_BLOCKERS.md` row `B-12` to remove `a27` (`arena/d5a28be7-arion` touches 0 Issue #18 audit files and merges cleanly against `main` `77dad38e`).
  - Keep `B-17` OPEN until a human maintainer pushes `.github/workflows/ci.yml` and a real run finishes on the canonical candidate SHA.
  - Discard PR `#27` (`563f7f4d`) as a separate PR; source CI solely from `arena/d5a28be7-arion`.
- **Agent 6 (Sole production reliability owner):**
  - When rebasing PR `#30` onto `main` (`77dad38e`) and porting selective requirements from PR `#31` + Agent 3, any new focused gate suites added under `OPTIONAL_PORT_SUITES` run automatically. If new gate filenames are introduced, notify Agent 27 to append them to `CANDIDATE_SUITES`.
  - Optional hygiene follow-ups (outside Agent 27 scope): fix `tests/test_capabilities.py:53` `escape.txt` collision; migrate `pyproject.toml:9` `project.license` TOML table to SPDX string before `2027-02-18`.
- **Agent 26 (Rebase / conflict owner):**
  - `arena/d5a28be7-arion` has **zero file overlap** with `main`, PR `#30`, PR `#31`, PR `#28`, PR `#29`, or Agent 3's branch (only `.gitignore` `+2` lines plus brand-new `docs/ci/**`, `scripts/ci_*.py`, `requirements-dev.lock`, `tests/test_ci_reproducibility_contract.py`, and Agent 27 reports).
- **Agent 28 (Independent release judge):**
  - **Do NOT accept local pytest output as CI evidence.** Require a completed GitHub Actions run URL matching the exact canonical candidate SHA with `release_gate=true` and `require_candidate_suites=true` (`ci-gate-report-full.json` `"release_ready": true`, `0` failures, `0` errors, `0` unexpected skips, `0` strict xfails).
- **Human maintainer (`yashmitvats1-hash`):**
  - Only actor able to install `.github/workflows/ci.yml` from `docs/ci/ci.yml`.
- **Workflow run URL / SHA:** *None exists yet (`actions/workflows` `total_count=0`, `gh run list` empty).*

# Limitations

1. **No real GitHub Actions run exists yet.** Blocked by the GitHub App token lacking `workflows` permission. No workflow run URL can be reported, and **no CI pass is claimed**.
2. **Local full suite (`2097` tests) not re-run after adding 1 CI contract test.** Fresh execution on this commit verified `ci_platform_guard.py`, all `20` tests in `tests/test_ci_reproducibility_contract.py`, `audit_issue18_controls.py` (`9/9`), the expanded `38`-suite focused run (`434p/1s/12x`, `447` tests), `PR #30` `3309d2cc`'s expanded `70`-suite focused run (`1002p/2s/14x`, `1018` tests), and `PR #31` `baa315b8`'s port suites (`28p/9x`, `37` tests). Zero production or shared test files changed since the full `2082p/2s/12x` (`2096` total, `246.23s`) run at `5d0067f5`.
3. **PR `#30` (`3309d2cc`) and PR `#31` (`baa315b8`) full suites were not executed in full** this turn (only focused / targeted suites + `--collect-only` totals `2668` and `2270` respectively); neither is yet the final rebased canonical candidate.
4. **No PyYAML in stdlib / lockfile.** `docs/ci/ci.yml` was checked with a strict Python structural validator (top-level keys, unique step names, balanced `${{ }}`, zero tabs, zero trailing whitespace) plus `bash -n` on all `run: |` scripts, not `actionlint` or GitHub's server-side workflow schema parser.
5. **Linux `x86_64` + CPython `3.11` only.** No macOS, Windows, `arm64`, or Python `3.12+` verification was performed or claimed.
6. **External dependency / clock note:** Sandbox environment clock reports `2026-12-04`; outbound network is limited to allow-listed hosts (`github.com`, `pypi.org`, etc.).

# Verdict

- **Agent 27 CI lane (`arena/d5a28be7-arion` — `docs/ci/ci.yml`, `requirements-dev.lock`, `scripts/ci_platform_guard.py`, `scripts/ci_run_focused_suites.py`, `scripts/ci_check_junit_gates.py`, `.gitignore`, `tests/test_ci_reproducibility_contract.py`):** **`RETAIN`** (ready for clean integration and maintainer activation).
- **PR `#27` (`arena/54b03334-arion` @ `563f7f4d`):** **`REJECT`** as a separate PR (superseded by `arena/d5a28be7-arion`; stale base, missing workflow, broken hardcoded focused list).
- **Live CI release-gate status for canonical candidate:** **`NEEDS MORE EVIDENCE`** — blocked on human maintainer pushing `.github/workflows/ci.yml` and executing a real GitHub Actions run (`release_gate=true`, `require_candidate_suites=true`) on Agent 6's final rebased canonical commit SHA (plus closing the 14 strict-xfail defect gates on PR `#30` `3309d2cc`).
