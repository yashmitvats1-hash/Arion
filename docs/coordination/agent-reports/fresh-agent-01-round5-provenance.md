# Fresh-01 — Round 5, Phase A: provenance confirmation, manifest row audit and acceptance criteria

**Assignment (Issue #78 §3):** *Fresh-01/02 — evidence-provenance checker and row-by-row release-manifest audit with Agents 2/27.* Phase A = "record whether each issue is reproduced, contradicted or inconclusive on the frozen SHA, and publish minimal acceptance criteria."

| Field | Value |
|---|---|
| Frozen validation SHA | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`, unchanged at audit time) |
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` (unchanged) |
| Artifact audited | `docs/ci/gate-manifest.json` at `d635a517c8ec38233027859b257fa7b59c26a0f7` = live head of `arena/d5a28be7-arion` (Agent 27), 59 gate rows |
| Report SHA | recorded in the PR #73 comment that announces this commit — a document cannot contain its own SHA (see §7) |
| Environment | CPython 3.11.2, pytest 9.2.0, git 2.39.5, 2 vCPU; clean venv with `arion` **not** installed, import forced through a detached worktree of the frozen SHA |
| Production / test / manifest / CI edits | **none**. Read-only audit; no file outside my own namespace created or changed |
| Verdict of this lane | **CONDITIONAL BLOCK** on the manifest as release evidence; **HOLD** carries (no CI, no new candidate) |

**Headline:** the frozen code and the frozen suite reproduce; **the manifest that is supposed to certify them does not survive its own rules.** Two required gates are claimed present and their test file does not exist at the frozen SHA; the manifest's "canonical candidate measured" is a stale head; the manifest has no field able to hold a result at all; and the manifest's own `forbidden_release_patterns` match two skips that actually occur at the pin. None of these are new product defects — all four are provenance defects, which is this lane.

---

## 1. Phase A — confirmation of Fresh-01's own Round 4 claims on the frozen SHA

| # | Claim (Round 4) | Verdict at `5c505a41` | Evidence |
|---|---|---|---|
| 1 | `candidate/reliability-2026-12-05` resolves to `5c505a41…`, 0 behind `main`, base `d03f4b0` an ancestor, unmerged | **REPRODUCED** (re-checked today: `ls-remote` = `5c505a41…`, `main` = `77dad38…`) | §2 |
| 2 | `arion`/`tests` trees at the pin are identical to `8ba6320`; only one document differs | **REPRODUCED** | `arion=ad5e617d`, `tests=bba9a3b9`, diff vs `8ba6320` = 1 added doc |
| 3 | Full suite at the pin: `2797 collected → 2794 passed, 3 skipped, exit 0` | **REPRODUCED, sample-dependent** — 5 clean runs in Round 4; new samples in §5 | §5 |
| 4 | One unexplained failure in six runs (`task.lock_wait` while `RUNNING`), best-match node `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`, not reproducible in 25 isolated runs | **INCONCLUSIVE — unchanged.** Round 5 status: my own log of that run was truncated, so neither identification nor exclusion is possible; **it must not be filed as a confirmed defect and must not be discharged as a flake** | `canonical-pin/flake-isolation-2026-12-06.txt`, §5 |
| 5 | `test_escape_via_symlink_blocked` false-skips at the pin (fixture pre-creates `escape.txt`) | **REPRODUCED** (and the skip is *forbidden* by the manifest itself — finding M7) | §4 M7 |
| 6 | No CI exists for the pin: check-runs `0`, statuses `0`, `.github/` in tree `0` | **REPRODUCED** (re-checked today: `check-runs total_count=0`, `status total_count=0`) | §2 |
| 7 | The published `61 ahead / 0 behind` and `13` are GitHub-compare numbers, not `git rev-list` numbers | **REPRODUCED** (Round 4 table retained; no local convention reproduces them) | `canonical-pin/verify-pin-2026-12-06.txt` |
| 8 | `2787` (at `e0905fd`) and `2794` (at the pin) differ by a `tests`-only delta of 1 commit | **REPRODUCED** (same `arion` tree `ad5e617d`; `tests` `0beec2e5 → bba9a3b9`) | `canonical-pin/` |

**Claims I explicitly do not certify:** the defect counts reported by Fresh-03/04/06/07/08/11/12 (approval boundary, memory provenance, retry duplication, task/goal truth, operator state, subprocess integrity, environment dependence). Those are **NOT RUN** by me — outside this lane. What I can and do assert is the *form* their evidence must satisfy (§6), and that their numbers may not be pooled with the ones above unless tree and environment match.

## 2. Frozen refs re-verified at audit time

| Ref | Expected | Observed |
|---|---|---|
| `refs/heads/main` | `77dad38…` | `77dad38ed05e4992a471f86c205a626e96ab81a0` ✔ |
| `refs/heads/candidate/reliability-2026-12-05` | `5c505a41…` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` ✔ (not moved) |
| `refs/pull/62/head` | = pin | `5c505a41…` ✔ |
| `refs/heads/arena/d5a28be7-arion` (Agent 27) | — | `d635a517c8ec38233027859b257fa7b59c26a0f7` ⇒ the manifest I audited is the **live** head, not a stale copy |
| check-runs / statuses on the pin | `0` / `0` | `0` / `0` ✔ |

## 3. Method

```
python3 docs/coordination/agent-evidence/fresh-agent-01/round5/manifest_provenance_audit.py \
    round5/gate-manifest-snapshot-d635a517.json \
    --expect-pin 5c505a413de867d485a53ad8d66da5bd097cb9c2 \
    --skips  round5/skips-5c505a4.txt \
    --tree-sha 5c505a413de867d485a53ad8d66da5bd097cb9c2 \
    --csv-out round5/audit-5c505a4.csv --json-out round5/audit-5c505a4.json
```

The tool is read-only and does three things: (a) per-row structural checks on the node id, the junit id derivation, and the declared status; (b) manifest-level provenance checks (reference heads, presence of any field able to hold execution evidence, the manifest's own allow/forbid skip rules applied to the skips actually observed at the pin); (c) a **static** tree check via `git show` at the frozen SHA — does the node id's file exist in that tree, and does it define the named function. It never imports or executes `arion` or any test module, so it cannot be confused by a stale editable install.

## 4. Row-by-row result — 59 rows

| Verdict | Rows | Meaning |
|---|---|---|
| `OK` | 40 | node id well-formed, junit id consistent, file+function present at the pin; status `present_on_pr62` |
| `NODE_MISSING` | 3 | `A19-F07B-RESOURCE-APPROVAL`, `A30-GOAL-ACCEPTANCE`, `A30-ISSUE45-PROBES` — **independently reproduces Fresh-02's count of 3** |
| `PENDING` | 17 | status declares `pending_port_from_pr5x` / `pending_authoring` — a plan, not a result |
| `NODE_OUTSIDE_TESTPATHS` | 4 | `A19-AUTONOMY-*` point at `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py`; `testpaths=["tests"]` means a default `pytest` run never collects them. The manifest already says `pending_port_from_pr58` with the note "Port to tests/ … and update node ID if moved" — **my check confirms the note is accurate; not a new defect** |
| `ABSENT_AT_PIN` | 16 | node id does not collect at the frozen SHA: 14 are rows whose own status says `pending_*`, plus the 2 of M1 |
| `CLAIMED_PRESENT_BUT_ABSENT` | **2** | **new finding M1** — a subset of the 16, and the only two that claim presence |

Status × tree state, exhaustively:

```
pending_authoring_by_agent19       NO-NODE      1
pending_port_from_pr57             FILE-ABSENT  6
pending_port_from_pr58             FILE-ABSENT  4
pending_port_from_pr59             FILE-ABSENT  4
pending_pytest_wrapper_from_pr52   NO-NODE      2
present_on_pr38                    FILE-ABSENT  2      <-- M1
present_on_pr62                    DEF-PRESENT  40
```

Every declared-pending row is genuinely absent from the pin, i.e. the manifest is **internally honest about what it has not done**. The two exceptions are the ones that matter.

### M1 — two required gates are claimed *present* and do not exist at the frozen SHA

| Gate | Status | Node id | Tree at `5c505a41` |
|---|---|---|---|
| `A27-AUTONOMY-EXCL` | `present_on_pr38` (required) | `tests/test_ci_reproducibility_contract.py::test_autonomy_excluded_subsystems_absent_from_arion` | **file absent from the tree** |
| `A27-SYMLINK-ACTIVE` | `present_on_pr38` (required) | `tests/test_ci_reproducibility_contract.py::test_filesystem_read_symlink_escape_actively_blocked` | **file absent from the tree** |

`tests/test_ci_reproducibility_contract.py` exists nowhere at the pin. So the manifest asserts presence for two release-required gates whose evidence cannot be collected — the sibling of *local-as-CI*: *a check that cannot be run, reported as a check that is there*. Note carefully what this does and does not mean: the pin is **not** without containment coverage. `git grep -i symlink -- tests/` at the pin finds active, running tests in `test_git_metadata_containment.py` (`.git`, `HEAD`, `logs/`, `refs/`, `packed-refs` symlink cases), `test_git_metadata_aliases.py`, `test_git_metadata_read_substitution.py`, `test_root_anchoring.py`, `test_read_list_descriptor_containment.py`, plus `test_write_capability.py::test_write_symlink_escape_rejected`, `test_append_capability.py::test_append_symlink_escape_rejected` and `test_write_tempfile_safety.py`. All of them ran and passed in the samples of §5. What is missing is **one specific case** — a sandbox-planted symlink read through the read capability — which is the case that false-skips (M6), and the `A27-SYMLINK-ACTIVE` gate intended to close it exists only as a row.

### M2 — the manifest's "canonical candidate measured" is a stale head

`reference_heads.pr62_canonical_candidate_measured = 8959ba233e3599e70ecf3f85a27967a2dc8a36ce`, which is an **ancestor** of the frozen pin, not the pin: `8959ba2..5c505a41` = **5 commits**, with

```
tests/          0beec2e5  ->  bba9a3b9      (changed)
pyproject.toml  +--strict-markers --strict-config   (changed)
+ tests/test_f10_child_import_attestation.py  (added, 167 lines)
  tests/test_issue18_audit_regressions.py     (+17/-? : _run_probe added)
  tests/test_f10_crash_recovery_verification.py (+32/-?)
arion/          unchanged
```

Consequences, stated exactly: **node identity survives** (all 40 `present_on_pr62` rows resolve statically at the pin's tree, 0 stale node ids among them), but **gate semantics do not**: `tests/test_issue18_audit_regressions.py` changed at the pin so that a probe which raises now **fails** the gate instead of being absorbed by xfail (`_run_probe`). A row labelled `present_on_pr62` therefore cannot tell a reader whether the gate was measured before or after that change. The label names a branch, not a tree.

### M3 — the manifest has no field that can hold a result

Across all 59 rows and the top level, the key space is `gate_id, group, status, required_for_release, pytest_node_id, junit_id, source_pr, source_sha, note, script_path, pytest_collectable` plus `schema_version, generated_date, owner, reference_heads, sole_release_allowed_skip, forbidden_release_patterns`. There is **no** `command`, `exit_code`, `environment`, `counts`/`accounting`, `run_id`, `executed_at` or `evidence` field — no row can carry the seven things Issue #78 §5 requires of a claim. The manifest is a **plan**; it can never be a gate result, and quoting a row as a pass is a category error by construction.

### M4 — no `generated_from_sha`

`generated_date: 2026-12-05` is the only freshness signal. There is no statement of *which tree* the manifest was generated against, which is why M2 was possible.

### M5 — four reference heads are abbreviated

`pr58_agent19=cdfd4985`, `pr57_agent22=7fdb1b95`, `pr59_agent29=85f2eda4`, `pr52_agent30=caf85af9`. All four resolve **uniquely** through the GitHub API (`cdfd4985cb623743391db431599612355d5e8e79`, `7fdb1b95e0a15a7bd3532f150da47b234268ddb1`, `85f2eda42afc0b487872603c1863691a6eafbfd7`, `caf85af93ee80cbe0da43a60686f4f275319c17e`), so this is a **format** defect, not a broken pin: 8 hex characters is not an immutable reference — it is a reference that happens to be unique today. (Contrast Fresh-09's two genuinely unresolvable pins in shipped docs, `6d8e477` and `7f3fd7f`.)

### M6 — the manifest's own rules reject the frozen pin

Applied literally to the skip set observed at the pin:

| Observed skip at `5c505a41` | Manifest rule | Result |
|---|---|---|
| `tests/test_capabilities.py::test_escape_via_symlink_blocked` | `forbidden_release_patterns` | **FORBIDDEN_SKIP_OBSERVED** — the gate file would fail the candidate |
| `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]` | `forbidden_release_patterns: *[NOTSET]*` | **FORBIDDEN_SKIP_OBSERVED** |
| `tests/smoke/test_live_provider.py::test_live_provider_full_path` | `sole_release_allowed_skip` | allowed ✔ |

So the project's own gate definition, run against the frozen candidate, yields a **FAIL**, not a pass. To be precise about the residual risk, since I checked before writing this: the false skip removes **one** read-path case (a sandbox-planted symlink read through `FilesystemReadCapability`), not the containment corpus. A gate that fails closed on the *uncovered* case exists only as row `A27-SYMLINK-ACTIVE`, whose file is absent (M1). Measured, not estimated: of 2797 collected nodes, **162 live in the 14 test files that construct symlinks** (`round5/symlink-coverage-5c505a4.txt`), and **exactly one of those 162 skips** — `tests/test_capabilities.py::test_escape_via_symlink_blocked`. So the honest statement is: containment coverage at the pin is broad (161 symlink-constructing tests execute and pass), it has a single documented hole on the read path, and the pin's own gate file red-flags exactly that hole while the gate intended to close it is absent (M1). That is a consistency result about the gate file, not about the product: the manifest was written expecting the symlink test to be fixed (or ported) before the candidate froze, and it was not. Anyone who runs Agent 27's checker at the pin should expect a red result and should not "fix" it by editing the pattern list.

## 5. Reproducibility — new samples, and a defect in my own method

New full-suite runs at the pin, clean venv, `arion` not installed:

| Run | Command | Result | Wall |
|---|---|---|---|
| R5-1 | `pytest -o addopts="" -q -rxX -p no:cacheprovider` | `2794 passed, 3 skipped`, exit 0 | 247.17 s |
| R5-2 | same | `2794 passed, 3 skipped`, exit 0 | 240.93 s |
| R5-3 | same | `2794 passed, 3 skipped`, exit 0 | 237.68 s |
| R5-4 | `pytest -rsxX -p no:cacheprovider` (**pin's own addopts, incl. `--strict-markers --strict-config`**) | `2794 passed, 3 skipped`, exit 0 | 233.77 s |

Collected: **2797** (`--collect-only -q`, 0.69 s at the pin). Skip set in all four runs is identical, and R5-4 reports it by node id: `tests/smoke/test_live_provider.py:265` (no credentials — legitimate), `tests/test_capabilities.py:53` (the false collided-target skip), `tests/test_issue18_audit_regressions.py:87` (empty parameter set — harness artefact). Transcript: `round5/suite-runs-5c505a4.txt`.

**Disclosure of my own defect (Round 4 numbers are affected):** `pyproject.toml` at the pin sets `addopts = "-q --strict-markers --strict-config"`. My Round 4 convention `-o addopts=""` **suppressed all three**, so those five runs were not executed under the pin's configured options. I checked whether this could matter: the pin's `tests/` use only `parametrize` (109), `skipif` (3) and `xfail` (1) markers, with `smoke` the only registered custom marker, so `--strict-markers` and `--strict-config` **cannot** change the outcome on this tree — the disclosure costs nothing here. The rule it yields is not optional, though: *a reporter must state which configured options their invocation suppressed*, because the same shortcut on a later tree that adds an unregistered marker would silently drop a config error. R5-4 is run with the manifest's own options to close the gap empirically.

**Cumulative at this SHA: 10 executions, 9 clean, 1 unexplained failure.** The one failure remains **INCONCLUSIVE** (my log of it was truncated; the node attribution is a hypothesis; 25 isolated and 17 whole-file runs did not reproduce it). Neither "green" nor "flake" is an honest label for it yet.

**Protocol proposed for Round C (revalidation):** n ≥ 10 full-suite runs at the new frozen SHA, every log retained in full (never `tail`), any failure → NOT-READY until identified. Round 4 stands at 5 passes and 1 unexplained failure in 6; that is not a stability proof, and I will not present additional clean runs as one.

## 6. Acceptance criteria — the minimal, machine-checkable provenance contract

These are what I will apply to the new candidate, and they are written so Agent 2 and Agent 27 can adopt them without new tooling. Each is falsifiable by a command.

| # | Rule | Check |
|---|---|---|
| AC-1 | Every claim names **one** fully qualified 40-hex commit SHA (`git cat-file -t` = `commit`) | regex + `git cat-file` |
| AC-2 | Every claim names the **tree** it measured (`arion` and `tests` subtree hashes), not only a commit | `git rev-parse <sha>:arion` |
| AC-3 | No claim aggregates counts across SHAs, environments, or pytest invocations | grep for pooled totals; each tally attributed to one (SHA, tree, command) triple |
| AC-4 | Every claim carries the exact command **including pytest options**, and states any configured option suppressed via `-o` | `pyproject.toml` `addopts` vs command line |
| AC-5 | Every claim carries the environment (`python -V`, pytest version, whether `arion` is installed, `arion.__file__`, OS, CPU count) | import-attestation block in the log |
| AC-6 | Every claim carries an **exit code** and `collected/passed/failed/skipped/xfailed` counts | log tail with tally line |
| AC-7 | Every failure, skip and xfail is enumerated **by exact node id with its reason**, never only as a count | `-rxX` output |
| AC-8 | A local run is labelled **local**, never CI; CI requires a real `run_id` + `conclusion` on that exact SHA | `check-runs`/`status` on the SHA |
| AC-9 | A skip is allowed only if the manifest allows that **node**, not that count; the one permitted skip is `test_live_provider_full_path` and it must be declared | manifest `sole_release_allowed_skip` |
| AC-10 | A node id counts only if it is **collectable at the claimed tree** (`--collect-only`) *and* lies inside `testpaths` | `pytest --collect-only -q` at the SHA |
| AC-11 | A gate file must state `generated_from_sha`; a stale `reference_heads` entry is a FAIL, not a warning | manifest field |
| AC-12 | The report's own SHA is recorded in the announcing PR comment; a document never asserts its own SHA | manual |

Applied to today's artifact: AC-1 fails for 4 reference heads (M5), AC-10 fails for 4 rows + 2 absent files (M1, M6), AC-11 fails (M2, M4), AC-3/AC-4/AC-5/AC-6/AC-7 fail structurally for all 59 rows (M3). That is the honest reading of "the manifest cannot yet be quoted as gate evidence".

## 7. A defect in the Round 5 publication format itself

Issue #78 §5 requires that **every claim include the report SHA**. Taken literally this is unsatisfiable: a document cannot contain the hash of the commit that contains it. Teams resolve this in one of three ways, and only one is safe:

1. **Amend/rebase after computing the SHA** — rewrites history; forbidden here (§1: no force-push, no amend) and invalidates every other SHA-pinned artefact.
2. **Record the SHA in the announcing PR comment** — what I do: the report states `report_sha: recorded in PR #73 comment`, and the comment carries the actual value. Auditable, immutable, no rewrite.
3. **Two-commit pattern** — content commit, then a one-line commit recording the first SHA. Also acceptable, and what I used in earlier rounds (`d71d42f` → `6f50041`).

Recommendation: amend §5 to say *"the report SHA is recorded in the PR comment that announces the report, or in a follow-up commit; a report must not claim to contain its own SHA."* Without that, every agent in this round is being asked for something false.

## 8. Statement, blockers, publication

**No production code, test, workflow, ADR, manifest or other agent's file was changed.** Everything here is read-only analysis in my own namespace; all suite runs happened in detached worktrees of the frozen SHA under `/tmp`, which is not part of the repository.

**Blockers I am recording, not fixing (ownership):**
- M1 (2 absent-but-claimed gates) — **Agent 27** (manifest owner) with **Agent 2** (traceability).
- M2/M4/M5 (stale head, no `generated_from_sha`, abbreviated refs) — **Agent 27**; mechanics by **Agent 1** at the next freeze.
- M6 (gate file rejects the pin) — **Agent 29** (test-only correction for the symlink test, per Issue #78) + **Agent 27** (pattern list), with **Agent 1**'s ownership decision required.
- M3 (no execution fields) — **Agent 27**; my AC-6/AC-7 is the minimum shape of the companion evidence file.
- The unexplained concurrency failure (§1 row 4) — **Agent 29 / Agent 23** reproduce; I will not file it as a defect on 1/6.

**Publication.** This report and its evidence are committed to PR #73 (draft, open, base `coordination/30-agent-work-orders-2026-12-05` as §5 requires) and announced in the PR #73 conversation; Issue comments remain `403 Resource not accessible by integration` for this integration, recorded exactly. Round 5 verdict from this lane: **CONDITIONAL BLOCK (manifest) / HOLD (release)** — not a recommendation to relax any gate.
