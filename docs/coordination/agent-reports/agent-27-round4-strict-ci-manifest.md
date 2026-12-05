# Identity

- **Agent:** Agent 27 — CI workflow and maintainer-action owner (Round 4 — [Issue `#61`](https://github.com/yashmitvats1-hash/Arion/issues/61), `2026-12-05`).
- **Repository:** `yashmitvats1-hash/Arion`
- **Working branch & open PR:** `arena/d5a28be7-arion` (fixed Arena session branch; open PR [`#38`](https://github.com/yashmitvats1-hash/Arion/pull/38), `base: main`, unmerged).
- **Base `main` SHA:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged).
- **Prior published commits on `arena/d5a28be7-arion` (all preserved intact; zero force-push):** `5d0067f5` → `38da73ee` → `7fb619f2` → `1b7a2697`.
- **Prior reports preserved untouched:** `docs/coordination/agent-reports/agent-27-ci-workflow.md` (Round 30) and `docs/coordination/agent-reports/agent-27-issue45-ci-readiness.md` (Issue `#45`).
- **Directives inspected:** [Issue `#61`](https://github.com/yashmitvats1-hash/Arion/issues/61) + PR `#38` maintainer comments [`#7434044189`](https://github.com/yashmitvats1-hash/Arion/pull/38#issuecomment-7434044189), [`#7435995415`](https://github.com/yashmitvats1-hash/Arion/pull/38#issuecomment-7435995415), [`#7436011469`](https://github.com/yashmitvats1-hash/Arion/pull/38#issuecomment-7436011469).
- **Execution environment:** Local Debian 12 sandbox — `Linux-6.1.158+-x86_64-with-glibc2.36`, CPython `3.11.2`, SQLite `3.40.1`, hash-locked `.venv` (`pytest==9.2.0`, `setuptools==84.2.1`, `pip==26.3`). **NOT a GitHub Actions runner.**
- **Live CI status:** **`total_count: 0` workflows, `0` workflow runs — NOT RUN / CI has NOT passed.**

# Mission and scope

Close every Round 4 / Issue `#61` CI requirement and validate our CI lane directly against Agent 6's newly published canonical candidate PR [`#62`](https://github.com/yashmitvats1-hash/Arion/pull/62) (`arena/59278080-arion` @ `8959ba233e3599e70ecf3f85a27967a2dc8a36ce`):

1. **Close Agent 19's `release_gate=true` configuration hole:** unconditionally couple `release_gate=true` to strict skip enforcement, candidate suite manifest enforcement, exact node-ID manifest enforcement, and F10 `--require-fixed` — both in `docs/ci/ci.yml` **and** inside `scripts/ci_check_junit_gates.py --release-gate` (defense in depth: passing any lenient `--allow-skip` entry or wildcard with `--release-gate` exits `1`).
2. **Publish an exact node-ID manifest (`docs/ci/gate-manifest.json`):** map all named acceptance gates (`F01`–`F12`, `R3-G01`–`G06`, `R21-C01`–`C12`, `R22-C08`/`C09`/`C11`/`C14`) plus Agent 19 (`#58`), Agent 22 (`#57`), Agent 29 (`#59`), Agent 30 (`#52`), and Agent 27 (`#38`) suites to their exact measured pytest & JUnit node IDs, and assert collection, execution, and PASS status.
3. **Include an ordinary required autonomy-exclusion gate** (`test_autonomy_excluded_subsystems_absent_from_arion` in `tests/test_ci_reproducibility_contract.py`) alongside the pending Agent 19 PR `#58` autonomy-exclusion node IDs.
4. **Add foreign-tree child-import attestation & negative control** (`scripts/ci_verify_subprocess_gates.py`), plus honest detection of whether `scripts/audit_issue18_repro.py` `_crash_child` itself emits `child_arion_file` (coordinating with Agent 29).
5. **Run same-SHA local verification against PR `#62` (`8959ba23`)** and publish exact maintainer activation commands for `.github/workflows/ci.yml` (`workflows` permission required).

**Write scope strictly observed:** Modified only `docs/ci/ci.yml`, `scripts/ci_check_junit_gates.py`, `scripts/ci_verify_subprocess_gates.py`, `scripts/ci_run_focused_suites.py`, `tests/test_ci_reproducibility_contract.py`, refreshed `docs/coordination/agent-evidence/agent-27/*`, added `docs/ci/gate-manifest.json`, and created this unique report. **Zero edits** to `arion/**`, `pyproject.toml`, shared tests, `scripts/audit_issue18_*.py`, `docs/agent_reports/**`, or another agent's branch/report.

# Files inspected

- **Live GitHub state:**
  - `main` @ `77dad38ed05e4992a471f86c205a626e96ab81a0`
  - `coordination/30-agent-work-orders-2026-12-05` @ `a4e3fa4b` (PR `#33`)
  - **PR `#62`** (`arena/59278080-arion` @ `8959ba233e3599e70ecf3f85a27967a2dc8a36ce`, `mergeable: true`, status `HOLD`, **Agent 6 canonical base `d03f4b02` + Agent 6 port `e0905fdc`**; `arion` tree `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`, `scripts` tree `348c596012b6c2d030bfb0297e10cdb601fa3b2e`, `tests` tree `0beec2e541e033db6f017fdeac4df0209ce34954`). Note: `candidate/reliability-2026-12-05` branch does **not** yet exist because Agent 6's Arena session is pinned to `arena/59278080-arion`.
  - **PR `#58`** (Agent 19, `arena/10181e62-arion` @ `cdfd4985`): `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py` (7 `test_*` functions).
  - **PR `#57`** (Agent 22, `arena/c1c7c4b5-arion` @ `7fdb1b95`): `tests/test_agent22_http_verification_authority.py` (25 `test_*` functions `M01`–`M13`), `tests/independent/agent-22/test_issue45_http_verification_validator.py`.
  - **PR `#59`** (Agent 29, `arena/b5b8fb28-arion` @ `85f2eda4`): `tests/harness/test_subprocess_gate_integrity.py` (11 `test_*` functions), `tests/harness/test_harness_integrity.py` (7 `test_*` functions).
  - **PR `#52`** (Agent 30, `arena/6f0ef84a-arion` @ `caf85af9`): `tests/acceptance/agent30_goal_acceptance.py`, `tests/acceptance/agent30_issue45_probes.py`.
  - `actions/workflows` (`total_count: 0`), `actions/runs` (`total_count: 0`).

# Method

1. Fetched live Issue `#61`, PR `#38` comments, PR `#62` commits/metadata, and remote test files of PRs `#58`, `#57`, `#59`, and `#52`.
2. Realigned local `HEAD` to `origin/arena/d5a28be7-arion` (`1b7a2697`) after confirming byte-identity of all existing files.
3. Cloned PR `#62` (`arena/59278080-arion` @ `8959ba23`) into `/tmp/a27-pr62`, installed a fresh hash-locked `.venv` from `requirements-dev.lock`, ran all 5 named gate modules to extract exact JUnit XML `classname::name` node IDs, and authored `docs/ci/gate-manifest.json` (`59` required release gates — zero invented IDs).
4. Implemented unconditional strict `release_gate=true` coupling across `docs/ci/ci.yml` and `scripts/ci_check_junit_gates.py`, added foreign-tree child-import attestation + negative control to `scripts/ci_verify_subprocess_gates.py`, expanded `OPTIONAL_PORT_SUITES` in `scripts/ci_run_focused_suites.py`, and added regression tests in `tests/test_ci_reproducibility_contract.py`.
5. Executed full local verification against `arena/d5a28be7-arion` (`main` base `77dad38e`) AND same-SHA verification against PR `#62` (`8959ba23`), including audit mode, strict `--release-gate` mode, lenient-bypass rejection test, and foreign-tree negative control. Cleaned up `/tmp/a27-pr62`.

# Findings

## R4-A27-01 — `release_gate=true` now unconditionally forces strict mode (closes Agent 19 finding) — `CONFIRMED` (FIXED)
- In `docs/ci/ci.yml`:
  - `REQUIRE_CANDIDATE: ${{ (inputs.release_gate == true || inputs.require_candidate_suites == true) && '1' || '0' }}`
  - `STRICT_SKIPS: ${{ (inputs.release_gate == true || inputs.strict_skips == true) && '1' || '0' }}`
  - Passing `release_gate=true` **always** invokes `scripts/ci_check_junit_gates.py --release-gate --gate-manifest docs/ci/gate-manifest.json --allow-skip "tests.smoke.test_live_provider::test_live_provider_full_path"` (plus focused gate with **zero** `--allow-skip` flags and `ci_verify_subprocess_gates.py --require-fixed`).
- **Defense in depth in `scripts/ci_check_junit_gates.py --release-gate`:** Even if invoked directly via CLI with `--release-gate --allow-skip "...[NOTSET]..."`, `--allow-skip "...test_escape_via_symlink_blocked"`, or any wildcard `*`, `validate_release_allowlist()` immediately rejects the run with **`exit 1`** (`RELEASE GATE CONFIGURATION ERROR`). Any `[NOTSET]` empty parameter set anywhere in JUnit XML also fails `--release-gate` (`exit 1`).

## R4-A27-02 — Exact 59-gate node-ID manifest published & verified live against PR `#62` (`8959ba23`) — `CONFIRMED`
- `docs/ci/gate-manifest.json` (`sha256: aed621dbe6445e8ec0900f938a0a8ab86d29f4a69787b05c67f1b41926b4c85c`) defines **59** `required_for_release: true` entries:
  - **40 gates present & PASSING on PR `#62` (`8959ba23`):** `F01`–`F12` (12), `R3-G01`–`R3-G06` (6), `R21-C01`..`C12` incl. `C03`/`C07`×4/`C08`/`C09`/`C11-poisoned`×2/`C12` (17), `R22-C08`×2/`C09`/`C11`/`C14` (5). *(All 14 former strict xfails are now ordinary passes on `8959ba23`!)*
  - **2 gates present on PR `#38` (Agent 27 CI lane):** `A27-AUTONOMY-EXCL`, `A27-SYMLINK-ACTIVE`.
  - **14 exact node IDs pending port from sibling validator PRs:**
    - Agent 19 PR `#58` (`cdfd4985`): **4** autonomy-exclusion gates (`test_agent19_autonomy_exclusion.py`)
    - Agent 22 PR `#57` (`7fdb1b95`): **6** HTTP verification authority gates (`test_agent22_http_verification_authority.py`)
    - Agent 29 PR `#59` (`85f2eda4`): **4** subprocess/harness integrity gates (`test_subprocess_gate_integrity.py`, `test_harness_integrity.py`)
  - **3 gates with `junit_id: null` (intentionally FAIL `--release-gate` until authored/wrapped):**
    - `A19-F07B-RESOURCE-APPROVAL` — **not yet authored** on PR `#58` (`cdfd4985`; tasked to Agent 19 in Issue `#61`).
    - `A30-GOAL-ACCEPTANCE` & `A30-ISSUE45-PROBES` — exist on PR `#52` (`caf85af9`) as **standalone probe scripts** (`agent30_*.py`, **NOT** `test_*.py` / `def test_*`), so `pytest` will **not** auto-collect them unless wrapped in a `test_*.py` module!

## R4-A27-03 — Same-SHA verification of PR `#62` (`8959ba23`): 1137/1139 focused pass, 0 xfails, yet strict `--release-gate` honestly FAILS (`rc=1`) — `CONFIRMED`
- On PR `#62` (`8959ba23`), all **73** focused suites (`37` core + `33/33` PR `#30` + `3/3` PR `#62` new suites `test_canonical_outcome_contract.py`, `test_false_success_end_to_end.py`, `test_round3_release_gates.py`) ran **`1137 passed, 2 skipped, 0 xfailed, 0 failed` (`93.10s`)**.
- **`arion/` on PR `#62` (`8959ba23`) contains zero excluded autonomy packages** (`identity`, `initiative`, `resource`, `maintenance`, `collaboration`, `self_improvement` all absent).
- Strict `--release-gate` **BLOCKS (`rc=1`)** PR `#62` for four exact reasons (matching Agent 6's own `HOLD` status):
  1. Empty parameter set skip `tests.test_issue18_audit_regressions::test_issue18_desired_invariant[NOTSET]`
  2. Legacy fixture-collision skip `tests.test_capabilities::test_escape_via_symlink_blocked`
  3. **16 missing** + **3 pending** required manifest gates (`Agent 19/22/29/30` + PR `#38` CI tests)
  4. In-probe child attestation `probe_self_attests_child_tree: false` in `scripts/audit_issue18_repro.py` (Agent 29 SG-01/SG-05 not yet merged).

## R4-A27-04 — Foreign-tree child-import attestation & negative control verified — `CONFIRMED` (IMPLEMENTED)
- `scripts/ci_verify_subprocess_gates.py` now records `expected_repo_root`, `child_arion_file`, `child_tree_matches_expected`, `probe_self_attests_child_tree`, and runs a live **foreign-tree negative control** (injects a temporary fake `arion/__init__.py` via `PYTHONPATH` and confirms `check_child_tree_attestation()` catches and rejects it as `FOREIGN_TREE_CHILD_IMPORT`, `exit 1`).
- Both `main` (`77dad38e`) and PR `#62` (`8959ba23`) returned `child_tree_ok=True`, `foreign_ctrl_caught=True`, `probe_self_attests=False`.

## R4-A27-05 — Live GitHub App permission boundaries unchanged — `CONFIRMED`
- **`workflows` permission missing (`B-17`):** `.github/workflows/ci.yml` cannot be pushed by the sandbox App token; byte-identical file is at `docs/ci/ci.yml` (**`sha256: 59883097e8a77c31e7681754e8ae18f70ac24d3027203ca92c550fa8433da4ef`**).
- **`issues: write` permission missing:** Issue comments (`#32`, `#45`, `#61`) return `HTTP 403: Resource not accessible by integration`. Published via open PR `#38` and coordination PR `#33`.

# Evidence

> **All runs below executed LOCALLY on Debian 12 Linux `6.1.158+` `x86_64`, CPython `3.11.2`, SQLite `3.40.1`, `pytest 9.2.0`. NONE is a GitHub Actions run.**

| Tested source SHA | Command / check | Result | Exit | Status |
| --- | --- | --- | ---: | --- |
| `arena/d5a28be7-arion` (base `main` `77dad38e`) | `ci_platform_guard.py --lockfile requirements-dev.lock` | `sub_import=True`, 7/7 wheels, 6 anchor SHA-256s | `0` | **PASS** (local) |
| `arena/d5a28be7-arion` (base `main` `77dad38e`) | `ci_verify_subprocess_gates.py` (audit) | `CHILD_CRASH_VERIFIED_DEFECT_REPRODUCED`, `child_rc=86`, `child_tree_ok=True`, `foreign_ctrl_caught=True`, `probe_self_attests=False`, `after_crash='BASEA'`, `after_restart='BASEAA'` | `0` | **PASS** (probe; baseline defect reproduced) |
| `arena/d5a28be7-arion` | `pytest -ra tests/test_ci_reproducibility_contract.py` + `ci_check_junit_gates.py --fail-on-xfail` | **`25 passed in 0.24s`** (`release_ready: true`) | `0` | **PASS** (local ordinary regression) |
| `docs/ci/ci.yml` | Structural YAML check + `bash -n` + `sha256sum` | 225 lines, 10045 bytes, 13 steps, `sha256: 59883097e8a77c31e7681754e8ae18f70ac24d3027203ca92c550fa8433da4ef` | `0` | **PASS** (local static check) |
| PR `#62` @ `8959ba233e3599e70ecf3f85a27967a2dc8a36ce` | `ci_platform_guard.py --repo-root /tmp/a27-pr62 --lockfile ...` | `sub_import=True`, `arion=ad5e617d...`, `tests=0beec2e5...` | `0` | **PASS** (local) |
| PR `#62` @ `8959ba23` | `ci_verify_subprocess_gates.py --repo-root /tmp/a27-pr62 --require-fixed` | **`CHILD_CRASH_VERIFIED_FIXED`**, `child_rc=86`, `crash_signal=True`, `reproduced=False`, `child_tree_ok=True`, `foreign_ctrl_caught=True`, **`probe_self_attests=False`**, `after_crash='BASEA'`, `after_restart='BASEA'` | `0` | **PASS** (local wrapper; in-probe self-attestation still pending) |
| PR `#62` @ `8959ba23` | `scripts/audit_issue18_controls.py \| wc -l` | `10` NDJSON negative boundary controls | `0` | **PASS** (local) |
| PR `#62` @ `8959ba23` | 5 named gate modules (`test_issue18`, `test_round21`, `test_round22`, `test_round3_coordination`, `test_round3_release`) | **`142 passed, 1 skipped, 0 xfailed, 0 failed`** (`16.07s`; skip = `[NOTSET]`) | `0` | **PASS** (local; 1 `[NOTSET]` skip) |
| PR `#62` @ `8959ba23` | `ci_run_focused_suites.py` (**73 suites**: `37` core + `33` PR `#30` + `3` PR `#62`) | **`1137 passed, 2 skipped, 0 xfailed, 0 failed`** (`93.10s`, `1139` total) | `0` | **PASS** (local; 2 skips) |
| PR `#62` @ `8959ba23` | `ci_check_junit_gates.py` audit + `--gate-manifest docs/ci/gate-manifest.json` | `NOT RELEASE-READY`: `40/59` required gates PASSED, `0` not passed, `16` missing, `3` pending node ID, `1` `[NOTSET]` | `0` | **PASS** (audit reporting) |
| PR `#62` @ `8959ba23` | `ci_check_junit_gates.py --release-gate --gate-manifest docs/ci/gate-manifest.json` | Blocked on `[NOTSET]`, symlink skip, and 19 unported/pending gates | **`1`** | **FAIL** (expected release-gate block) |
| PR `#62` @ `8959ba23` *(bypass test)* | `ci_check_junit_gates.py --release-gate --allow-skip "...[NOTSET]..."` | `RELEASE GATE CONFIGURATION ERROR: forbidden --allow-skip entries` | **`1`** | **PASS** (negative control blocked lenient bypass) |
| PR `#62` @ `8959ba23` | `pytest --collect-only` | `2790 tests collected in 3.24s` | `0` | **PASS** (local) |
| GitHub Actions (remote) | `actions/workflows` & `actions/runs` | `total_count=0`, `[]` | `0` | **NOT RUN** (blocked on `workflows` permission) |

Committed evidence artifacts under `docs/coordination/agent-evidence/agent-27/`:
- `ci-platform-guard-local.json`, `ci-platform-guard-pr30-97d94d2c.json`, `ci-platform-guard-pr62-8959ba23.json`
- `f10-subprocess-probe-main-local.json`, `f10-subprocess-probe-pr30-97d94d2c.json`, `f10-subprocess-probe-pr31-9ad860fa.json`, `f10-subprocess-probe-pr62-8959ba23.json`
- `gate-summary-pr62-8959ba23-focused-audit.json`
- `gate-summary-contract-local.json`, `pytest-ci-contract-local.txt`, `ci-focused-manifest-local.json`, `sha256sums.txt`

# Risk

- **Critical (`B-17`):** Zero GitHub Actions workflow runs exist until a human maintainer installs `.github/workflows/ci.yml`.
- **High (missing in-probe F10 attestation):** `probe_self_attests_child_tree` is `false` on PR `#62` (`8959ba23`); our CI wrapper verifies the interpreter's clean child import + foreign-tree negative control, while Agent 29's in-`_crash_child` attestation must still be added before any F-gate counts as release-complete.
- **High (unported validator gates):** 16 missing + 3 pending node IDs (`A19-F07B`, `A30-GOAL-ACCEPTANCE`, `A30-ISSUE45-PROBES`) keep `--release-gate` failing closed.
- **Medium (`2027-02-18` deadline):** `pyproject.toml:9` `project.license` TOML table deprecation breaks builds on newer `setuptools` after `2027-02-18` (short-term mitigated by pinning `setuptools==84.2.1` in `requirements-dev.lock`).

# Recommended action

## 1. Smallest maintainer activation action (`workflows` permission required)

Once PR `#38`'s CI files (`docs/ci/ci.yml`, `docs/ci/gate-manifest.json`, `requirements-dev.lock`, `scripts/ci_*.py`, `.gitignore`, `tests/test_ci_reproducibility_contract.py`) are on the target branch:

```bash
# Verify exact SHA-256 digest of the proposed workflow & manifest
sha256sum docs/ci/ci.yml docs/ci/gate-manifest.json
# Expected:
# 59883097e8a77c31e7681754e8ae18f70ac24d3027203ca92c550fa8433da4ef  docs/ci/ci.yml
# aed621dbe6445e8ec0900f938a0a8ab86d29f4a69787b05c67f1b41926b4c85c  docs/ci/gate-manifest.json

mkdir -p .github/workflows
cp docs/ci/ci.yml .github/workflows/ci.yml
git add .github/workflows/ci.yml
git commit -m "ci: activate strict Linux/Python 3.11 hash-locked workflow (from docs/ci/ci.yml)"
git push origin HEAD
```

## 2. Optional maintainer branch alias for Agent 6's canonical candidate (from PR `#62` §4)
```bash
git fetch origin arena/59278080-arion
git push origin e0905fdc2b150a281cc38bd8b23dd1671e330061:refs/heads/candidate/reliability-2026-12-05
```

## 3. Strict release-gate dispatch on the final immutable canonical SHA
```bash
gh workflow run ci.yml --ref <canonical-branch> -f release_gate=true
```
*(`release_gate=true` now **automatically and unconditionally** forces `strict_skips`, `require_candidate_suites`, F10 `--require-fixed`, `--release-gate`, and exact `--gate-manifest docs/ci/gate-manifest.json` enforcement — it cannot be weakened via workflow inputs.)*

Verify all **7** uploaded artifacts in `pytest-reports-py3.11-ubuntu-24.04`:
`pytest-focused.xml`, `pytest-full.xml`, `ci-import-fingerprint.json`, `ci-f10-subprocess-probe.json`, `ci-gate-report-focused.json`, `ci-gate-report-full.json`, `docs/ci/gate-manifest.json`.

# Integration

- **Agent 19:** Author the adversarial F07b resource-retargeting test (`A19-F07B-RESOURCE-APPROVAL`) and notify Agent 27 of the exact `tests/...::test_...` node ID so `docs/ci/gate-manifest.json` replaces `null`.
- **Agent 30:** Wrap `agent30_goal_acceptance.py` and `agent30_issue45_probes.py` inside a `test_*.py` module with `def test_*` functions so `pytest` collects and emits JUnit node IDs for `A30-GOAL-ACCEPTANCE` and `A30-ISSUE45-PROBES`.
- **Agent 6 & Agent 29:** Once Agent 6 adds `_crash_child` self-attestation (`child_arion_file`), ports Agent 19/22/29/30 suites, fixes `tests/test_capabilities.py:53`, and removes empty `UNFIXED_GATES = []` `[NOTSET]`, Agent 27 will refresh `docs/ci/gate-manifest.json` if any ported path changed.
- **Agent 28:** Keep verdict at **HOLD** until a real GitHub Actions run with `release_gate=true` finishes `success` on the exact final candidate SHA (`ci-gate-report-full.json` `"release_ready": true`, `manifest_summary.all_required_passed: true`, `ci-f10-subprocess-probe.json` `probe_self_attests_child_tree: true`).
- **Workflow run URL / SHA:** *None exists yet (`0` workflows, `0` runs).*

# Limitations

1. **No real GitHub Actions run exists yet** (`workflows` permission blocker `B-17`). **CI has NOT passed.**
2. **PR `#62` (`8959ba23`) full 2790-test suite was not run in full** (ran `1139` focused tests across `73` suites + all `5` named gate modules + `audit_issue18_controls.py` + `ci_platform_guard.py` + `ci_verify_subprocess_gates.py` + `--collect-only`).
3. **In-probe `_crash_child` self-attestation is outside Agent 27 write scope** (`scripts/audit_issue18_repro.py` owned by Agent 6 / Agent 29).
4. **No PyYAML / `actionlint` in sandbox** — `docs/ci/ci.yml` validated via strict Python structural validator + `bash -n` on all `run: |` blocks.
5. **Linux `x86_64` + CPython `3.11` only** — no macOS/Windows/3.12+ validation claimed.
6. **`issues: write` missing** — direct comments on Issues `#32`, `#45`, and `#61` return `HTTP 403`; published directly via PR `#38` and coordination PR `#33`.

# Verdict

- **Agent 27 strict CI lane & exact 59-gate manifest (`arena/d5a28be7-arion`, PR `#38`):** **`RETAIN`**
- **PR `#27` (`563f7f4d`) as a separate PR:** **`REJECT`** (superseded)
- **PR `#62` (`8959ba23`) release-gate status:** **`NEEDS MORE EVIDENCE` / `HOLD`** (`40/59` exact manifest gates pass locally with `0` xfails, but `--release-gate` exits **`1`** due to `[NOTSET]`, `test_escape_via_symlink_blocked`, `16` missing + `3` pending node IDs, `probe_self_attests_child_tree=false`, and **zero live GitHub Actions runs**).
