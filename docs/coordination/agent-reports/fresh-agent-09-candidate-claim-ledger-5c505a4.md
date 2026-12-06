# Fresh-09 — documentation-to-code claim ledger at the canonical pin

**Author:** Fresh-09 (documentation claim auditing)
**Date:** 2026-12-06
**Canonical pin audited:** `candidate/reliability-2026-12-05` @ `5c505a413de867d485a53ad8d66da5bd097cb9c2`
**Branch of this report:** `arena/f8e60dac-arion` (docs only; nothing outside `docs/coordination/**` touched)
**Status of the evidence:** LOCAL. No GitHub Actions run exists for `5c505a4` (see §2.3), so nothing here is CI, a gate verdict, or a release verdict.
**Supersedes:** nothing. It is the candidate-SHA counterpart of `fresh-agent-09-followon-claim-ledger.md`, which stays valid for `main@77dad38` only. The two are never pooled.

---

## 0. What this document is, and what it is not

It is an audit of what the documentation in **one tree** — the pinned candidate — claims about the code in **that same tree**, with every case reproducible from the evidence files listed in §2.4.

It is not:

- a reliability verdict. A clean suite is not reliability, and this suite is not unconditionally clean (§3).
- a GitHub Actions result. There is no workflow at this SHA and no check run (§2.3).
- a claim that the 143 unpinned numbers in the corpus are wrong. They were inventoried, not re-executed (§7).
- a request to change anything. No product, test, gate, ADR, `.github`, or `pyproject.toml` byte was edited by me. Findings are filed; fixes belong to the owning agents (§8).

---

## 1. The pin, and the lineage I verified myself

I did not take the pin on trust. Re-fetched 2026-12-06:

| ref | SHA |
|---|---|
| `refs/heads/candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| `refs/heads/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` |

Independently measured on a fresh single-branch clone (`/tmp/cand`, 162 commits):

- `5c505a4` is **61 ahead / 0 behind** `77dad38` — a fast-forward descendant, so no history was rewritten.
- **13 commits** after `d03f4b02` (the rebased base named in Issue #61).
- `git diff --stat d03f4b02..5c505a4 -- arion/` → **20 files, +3084 / −377** (new: `arion/memory/promotion.py`, `arion/state/outcomes.py`).
- `git diff --stat e0905fd..5c505a4 -- arion/` → **empty**. The coordinator's claim that no production code changed in the last nine commits holds.
- `.github/` **absent** at `5c505a4`; `pyproject.toml` adds `--strict-markers --strict-config` to `addopts`.

The pin is a validation baseline. It is not a PASS, and nothing in this report promotes it to one.

---

## 2. Method, environment, reproduction

### 2.1 The scanner

`docs/coordination/agent-evidence/fresh-agent-09/claim_ledger.py` — stdlib only, one path argument, reads files; imports `arion` only to build the default engine for C-04/C-07. Exit 0 whether or not cases fail; the exit code is not a verdict. Two consecutive runs at the same tree are **byte-identical** (`cmp` clean), so every table below is reproducible.

Corpus: `README.md` + `docs/**/*.md`, excluding `docs/coordination/**` (coordination artefacts are not product documentation; this report and its evidence are excluded by construction). At `5c505a4`: **109 documents scanned, 210 claim-bearing lines in 65 of them**.

### 2.2 Commands

```
# claim ledger (tree path is the only argument)
FRESH09_MEASURED="<the counts from §3 for this tree>" \
  /tmp/candvenv/bin/python docs/coordination/agent-evidence/fresh-agent-09/claim_ledger.py /tmp/cand

# suite, run A (editable install)
/tmp/candvenv/bin/pip install -e /tmp/cand
/tmp/candvenv/bin/python -m pytest tests -o addopts="-q --strict-markers --strict-config"

# suite, run B (no install)
/tmp/candvenv/bin/pip uninstall -y arion
env -u PYTHONPATH /tmp/candvenv/bin/python -m pytest tests -o addopts="-q --strict-markers --strict-config"
```

`-o addopts="..."` replaces the project's own `addopts`, so `--strict-markers --strict-config` are re-specified explicitly — the candidate's `pyproject.toml` settings are in force in both runs. Python 3.11.2, pytest 9.2.0, `pytest-cov` not configured, no plugins beyond pytest's defaults. The pytest cache provider was left at its default.

### 2.3 There is no CI at this SHA

```
gh api repos/.../commits/5c505a4/check-runs   -> total_count: 0
gh api repos/.../commits/5c505a4/status       -> state: pending, total_count: 0
```

`.github/` does not exist at `5c505a4`, so there is nothing that could run. **Every result below is a local run.** Issue #77 says local results stay local evidence until Actions runs on the same SHA; that is the status of this document.

### 2.4 Evidence files (all under `docs/coordination/agent-evidence/fresh-agent-09/`)

| file | what it is |
|---|---|
| `candidate-claim-ledger-5c505a4.txt` | full ledger output at the pin (46 KB, all case rows + all 210 claim rows) |
| `candidate-suite-runA-5c505a4-editable-install.log` | run A: `1 failed, 2793 passed, 3 skipped` |
| `candidate-suite-runB-5c505a4-no-install.log` | run B: `2794 passed, 3 skipped` |
| `candidate-suite-runX-5c505a4-first-failure.log` | `-x` rerun that isolated the single failure |
| `candidate-f10-file-installed.log`, `candidate-f10-node-installed.log`, `candidate-f10-file-no-install.log` | the F10 attestation file and the one failing node, in both install states |
| `candidate-capabilities-skip.log` | the symlink skip, in isolation |
| `candidate-symlink-skip-mechanism.txt` | why that skip happens, reproduced without pytest |
| `candidate-cli-help.txt`, `candidate-cli-control-status.log` | live CLI surface at the pin (C-03 behavioural control) |
| `candidate-environment.txt` | interpreter, pytest version, install states |
| `nc/negctl-1..4.txt` | the four negative-control ledger runs (§5.2) |

---

## 3. Suite at `5c505a4` — two environments, two different results

2797 tests collected at the pin. The same SHA, the same command, two install states:

| run | install state | exit | collected | passed | failed | skipped | xfailed | wall |
|---|---|---|---|---|---|---|---|---|
| **A** | `pip install -e .` | **1** | 2797 | 2793 | **1** | 3 | 0 | 238.45 s |
| **B** | `arion` not installed, `PYTHONPATH` unset | **0** | 2797 | **2794** | 0 | 3 | 0 | 238.51 s |

The difference is one node:

```
tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly
```

It fails in run A only. The reason is in the test's own premise, not in the product:

- the test strips `PYTHONPATH` and runs `scripts/audit_issue18_repro.py` as a standalone script, asserting the child **cannot import `arion`** (`assert "reproduced" not in out.stdout`, line 89);
- under `pip install -e .`, `arion` *is* importable from `site-packages`, so the child reaches the crash path and prints a normal verdict row — `"reproduced": false` appears in the output and the assertion trips;
- with the package uninstalled the child cannot import, exits non-zero, and the test passes.

So **the file only holds in an environment where `arion` is not installed**. It is a test-harness environment coupling, not a product defect, and it is not mine to fix (Agent 29's file). Its practical consequence is the one that matters here: *"the suite is green at `5c505a4`" is true only with that install state stated.* Run B matches the 2,794 that Agent 2 and Agent 6 report — but their number is recorded at `83f42ce`, not at this pin, and no document states 2,794 for `5c505a4`. I am not pooling the two.

### 3.1 The three skips — and one of them is not what it says

| skip site | node | recorded reason |
|---|---|---|
| `tests/smoke/test_live_provider.py:265` | `::test_live_provider_full_path` | no `ARION_LLM_BASE_URL` / `ARION_LLM_API_KEY` — honest, environment-conditional |
| `tests/test_capabilities.py:53` | `::test_escape_via_symlink_blocked` | "symlinks not supported on this platform" — **false in this environment** |
| `tests/test_issue18_audit_regressions.py:87` | `::test_issue18_desired_invariant[NOTSET]` | empty parameter set — the T05-class bucket, not a pass |

The symlink skip is a real finding (evidence: `candidate-symlink-skip-mechanism.txt`):

1. `tests/conftest.py::sandbox` already creates `<sandbox>/escape.txt` as a symlink to `<tmp>/outside.txt` — "a symlink escaping the sandbox, to prove the boundary holds".
2. `test_escape_via_symlink_blocked` then calls `link.symlink_to(outside)` **on that same path**, gets `FileExistsError` (an `OSError`), and the `except OSError` branch calls `pytest.skip("symlinks not supported on this platform")`.
3. Symlinks demonstrably work here (`ln -s /tmp /tmp/sl_test` → `lrwxrwxrwx`), and calling the fixture function directly reproduces `FileExistsError | errno 17 = EEXIST`.

Consequence: **the symlink containment check has not executed at this pin in either run**, and the recorded reason misdescribes why. Any total that quotes "3 skipped" as benign inherits that.

Also note on `0 xfailed`: it is literally true and structurally uninformative. The xfail gate is skipped as an *empty parametrize set* (`UNFIXED_GATES = []`), and the 12 issue-18 F01–F12 nodes appear as ordinary passing tests (`test_issue18_fixed_invariant[...]`). "0 xfailed" is not evidence that those 12 defects are closed.

---

## 4. Case rows at `5c505a4`

Verdict vocabulary: PASS / FAIL / NOT REPRODUCED / INCONCLUSIVE / NOT RUN. Each case names its claim site so a reviewer can disagree with the exact line.

| case | verdict | one-line basis |
|---|---|---|
| C-01 ADR inventory | **FAIL** | 64 ADR files (`ADR-001..064`); `docs/architecture.md:145` still says `docs/adr/ADR-001..018` |
| C-02 ADR index | **NOT RUN** | no ADR index document exists at this tree; the named artefact has no referent |
| C-03 documented CLI forms | **FAIL** | 2 asserted wrong forms; 67 proposal-only sites (details below) |
| C-04 capability/action counts | **PASS** | 6 capabilities / 8 actions; doc's "8" and "5 of 8" both hold |
| C-05 planner action set | **PASS** | exactly the 5 documented `(capability, action)` pairs |
| C-06a no shell / no subprocess | **PASS** | 78 core files, 0 hits |
| C-06b no dynamic code | **FAIL** | 2 literal-arg `__import__` sites (§4.2) — wording defect, no demonstrated risk |
| C-07 default-deny posture | **PASS** | default policy allows `filesystem:read`, `git:read` only; no write, no `http.get`, no URL boundary |
| C-08 referenced paths | **FAIL** | 592 references, 46 dangling after triage (§4.3) |
| C-09 architecture.md suite count | **FAIL** | `2042 collected / 2040 passed / 2 skipped` with no commit id; repeated in `ADR-062:286,438` |
| C-10 demo counts | **NOT RUN** | 24 demo-count claim lines, none with a command; demos not executed |
| C-13 proposal marking | **PASS** (scoped) | 10 documents declare `[PROPOSAL] unless marked [FACT]`; zero asserted contradictions inside them (§4.5) |

### 4.1 C-03 — the marker split changes the answer, so here is the split

There are 19 single-word and 58 two-word `arion …` forms in the corpus. The oversized set (67 occurrence sites) sits in `docs/oversight/*`, which declares "**Status: [PROPOSAL] unless marked [FACT]**" — those documents describe a control plane that does not exist yet, and reading them as shipped capability would be wrong. After classifying by marker:

**Asserted wrong forms (2 sites) — these fail the case:**

| site | text | live check |
|---|---|---|
| `docs/adr/ADR-053-latest-plan-coordination-authority.md:27` | "(the documented `arion goal rollback` funnel, ADR-016)" | no `goal` command; the real one is `arion goals rollback` (`cli.py:201`, and `ADR-016:444,590` uses it) |
| `docs/adr/058-m6a-authenticated-approval-api.md:8` | "a local CLI (`arion approvals resolve`)" | `arion approvals resolve abc` → exit 2, `invalid choice: 'resolve' (choose from 'list', 'show', 'approve', 'deny')` |

Both are one-word/one-verb slips in ADR prose, not capability claims. The second one names the command a reader would try in order to resolve an approval.

**Proposal-only forms (not defects):** `policy` (17 sites), `audit` (20), `control` (19), `attention` (6), `grants` (3), `approvals revoke` (2). Behavioural control at the pin: `arion control status` → exit 2 with the 14-command list printed, and `arion --help` → exit 0 listing exactly `run, api, resume, status, tasks, events, capabilities, memory, cognition, goals, approvals, recovery, locks, scheduler`. The proposal documents are describing a future surface that the CLI does not have — which is what `[PROPOSAL]` means, and why this is no longer reported as a documentation defect.

### 4.2 C-06b — two literal-argument `__import__` calls

```
arion/memory/model_reflector.py:109  __import__('arion.observability.events')  literal_args=True
arion/orchestration/scheduler.py:110 __import__('time')                        literal_args=True
```

Both pass a hard-coded module name (a circular-import workaround). No `eval`/`exec`/`compile` of data anywhere in the core. `architecture.md`'s "no dynamic code execution anywhere in the core" is literally inaccurate; the demonstrated risk is nil. Reported as wording, not as a vulnerability — the same verdict as at `main@77dad38`.

### 4.3 C-08 — 46 dangling references, triaged

592 concrete path references after removing ranges/ellipses; 46 do not resolve at this SHA. They are not one defect:

| count | category |
|---|---|
| 23 | historical round reports under `docs/agent_reports/` naming files that were planned or later moved |
| 8 | scanner artefacts — backtick fragments truncated at a hyphen (`tests/test_resource_`, `scripts/audit_issue18_`, `docs/oversight/05`, …) |
| 7 | `scripts/` files that do not exist at this SHA (removed scripts referenced by past audits) |
| 4 | `docs/` files that do not exist (`docs/design.md`, `docs/ROADMAP.md`, `docs/PROJECT_CHARTER.md`, `docs/AGENT_WORKSTREAMS.md`) |
| 2 | `.github/workflows/ci.yml` and `docs/ci/ci.yml` — no CI exists at this pin |
| 1 | `tests/test_false_success_regression.py` (absent at this SHA) |
| 1 | `arion/capabilities/move.py` (`ADR-060:427`) — a capability that was never ported |

Three further references (`docs/ADR-0xx-*.md` in `docs/m9-architecture-sequencing-proposal.md`) are a wrong directory prefix and are proposal text; they are excluded from the count. So the *product* documents at this pin contain roughly a dozen genuinely stale references (chiefly `docs/design.md` and the `.github` ones) plus the historical-report bulk that no reader would follow as instructions. The case fails because the claim "these paths exist" is made in documents that do not say "this was true in September".

### 4.4 C-09 — the number that cannot be checked

`docs/architecture.md:1704` (repeated at `ADR-062:286` and `:438`): *"2042 collected, 2040 passed, 2 skipped, 0 failed, exit 0"*. At the pin, the measured suite is 2797 collected (2794 passed / 3 skipped in run B). The claim has **no commit id**, so no reader can re-execute it. Since two properly pinned claims in the corpus reproduce exactly at their own trees (§5.1), the defect is the missing pin, not the arithmetic of an older tree.

### 4.5 C-13 — proposal marking, scoped

Ten documents declare the `[PROPOSAL] unless marked [FACT]` default. Inside those ten, the ledger finds **zero** `[FACT]`-marked lines contradicted by the code — the CLI and path checks agree with the marker convention. That is the PASS, and it is deliberately narrow: corpus-wide, 206 of 210 claim lines carry no marker at all, which is fine for ADR entries that record a number at their own commit and wrong for current-tense claims like `architecture.md:1704` (already C-09). The finding is the scope, not a green light.

---

## 5. Controls

### 5.1 Positive — do the checks pass when they should?

- **Pinned claims reproduce:** `2036fc3` → 2053 passed / 2 skipped and `64a7332` → 1953 passed / 2 skipped reproduced exactly at their own trees in the follow-on work. They were **not re-run at this pin** — that would need two more full suites and two more historical trees, and the claim text is identical. Status carried from the follow-on report, `main` tree, and labelled as such; not pooled into any number here.
- **C-04/C-05/C-07 read the constructed engine**, not docstrings, so a passing verdict means the catalog, the planner sites and the default policy were actually inspected (counts in the ledger output).
- **C-03 has a behavioural control**, not only a static parse: `arion --help`, `arion control status`, `arion approvals resolve` were executed against an editable install of this tree (`candidate-cli-help.txt`, `candidate-cli-control-status.log`).

### 5.2 Negative — do the checks fail when they should?

Four throwaway copies of the pin (`/tmp/ctl/nc*`), each with one defect injected, each committed so the ledger reports a tree SHA. Nothing was injected into the repository.

| control | injection | expected | observed |
|---|---|---|---|
| NC-1 | three extra ADR files (065–067) | C-01 worsens | `67 ADR files … 49 above 018`, FAIL |
| NC-2 | `8 registered actions` → `9` in `architecture.md` | C-04 fails | `doc_says_8: false`, FAIL |
| NC-3 | one dangling path appended to `docs/false-success-fix.md` | C-08 +1 | `593` references, `51` dangling, the injected path named |
| NC-4 | a `[FACT]`-marked `arion policy list` line in `docs/oversight/03…`, and `arion goals rollback` → `arion goal rollback` in `ADR-016` | C-03 asserted set grows, C-13 fails | C-03 asserted gains `policy` and 3 `goal` sites; C-13 → FAIL naming `docs/oversight/03-autonomy-policy-configuration.md:242` |

Every control moved the intended case and left the others alone. The scanner is therefore sensitive to the defects it is supposed to catch, and the marker classifier is not silently absorbing asserted text.

---

## 6. Where this differs from the `main@77dad38` report — and why that is not a contradiction

| case | `main@77dad38` | `5c505a4` | cause |
|---|---|---|---|
| corpus | 82 docs scanned, 161 claim lines in 53 docs | **109 docs scanned, 210 claim lines in 65 docs** | the reliability branches add `docs/oversight/` (12 docs) and new ADRs; `docs/coordination/` excluded in both |
| C-01 | FAIL, 46 ADRs | FAIL, 64 ADRs (46 above 018) | 18 new ADRs on the branch |
| C-03 | FAIL, 12+34 forms, same 2 asserted | FAIL, 19+58 forms, same 2 asserted, 67 proposal-only | oversight docs arrive with the branch; the marker split keeps them out of the failure |
| C-06b | FAIL, 2 hits | FAIL, 2 hits (`model_reflector.py:109`, `scheduler.py:110`) | unchanged |
| C-08 | FAIL, fewer refs | FAIL, 592 refs / 46 dangling | new documents bring new references |
| C-13 | **NOT RUN** (no doc declares a default) | **PASS** (10 declare it) | `docs/oversight/` does not exist on `main` |

The verdict set is stable: C-01, C-03, C-06b, C-08, C-09 fail at both trees; C-04/05/06a/07 pass at both; C-02 and C-10 are not run at both. The candidate adds no new defect class and removes none.

---

## 7. What is not claimed

- **Not CI.** Zero check runs at this SHA. Everything is local, dated, and reproducible from the listed commands.
- **Not a reliability statement.** 2,794 passing tests means the suite does not contradict itself in one particular install state. It does not measure goal completion, memory integrity, retry safety, or approval integrity — those are other agents' cases.
- **Not exhaustive.** 143 of 210 claim lines are unpinned; they were inventoried, not executed. Only the aggregate suite claim (C-09) was re-measured. Demo claims (24 lines) were not executed; C-10 is NOT RUN, not PASS.
- **Environment-qualified.** The 2,794 figure holds with `arion` uninstalled; with `pip install -e .` the same SHA gives 1 failed / 2793 passed / exit 1. Both are in the table because both are true.
- **Heuristic boundaries, disclosed.** The marker classifier treats a line as FACT only when the marker is on that line or its heading (a table column header marking `Today [FACT]` does not mark its rows), and treats a document whose filename says *proposal*/*roadmap* as proposal text. Both rules are in the tool's docstring, and every residual site is listed by `file:line` so a reviewer can overrule the classification without re-running anything.
- **Scanner is mine.** It is not an authority; the `--strict` case rows are the evidence, and the 8 scanner-truncation artefacts in C-08 are labelled as such rather than reported as defects.

---

## 8. What I recommend — without doing any of it

1. **Agent 29 / tests owner:** `tests/test_f10_child_import_attestation.py::test_f10_standalone_script_that_cannot_import_fails_loudly` assumes `arion` is unimportable. Either the gate command pins that environment explicitly, or the child gets a hermetic `sys.path`. As written, the pin's suite result depends on the developer's install state.
2. **Tests owner:** `tests/conftest.py::sandbox` pre-creates `<sandbox>/escape.txt`; `test_escape_via_symlink_blocked` then re-creates the same path and mislabels `EEXIST` as platform unsupport. One of the two should stop creating that path so the containment check actually runs.
3. **Docs owner (not me):** `ADR-053:27` `goal` → `goals`; `ADR-058:8` `approvals resolve` → `approvals approve|deny`; `architecture.md:145` ADR inventory → 64; `architecture.md:1704` either pin the 2042 figure to its commit or delete the number.
4. **Agent 1:** the integration record should carry this pin's numbers with the install state attached, and should not import the 2,794 that Agent 6 measured at `83f42ce`.
5. **Agent 28:** nothing here changes the release posture. This report measures documents against code at one SHA; it does not certify the candidate.

---

## 9. Confirmation

- Pin audited: `5c505a413de867d485a53ad8d66da5bd097cb9c2`, verified 61 ahead / 0 behind `77dad38`, 13 commits after `d03f4b02`, no `arion/**` change after `e0905fd`.
- Corpus: 109 documents scanned; 210 claim lines in 65 of them (39 same-line pinned, 28 neighbour, 143 unpinned).
- Verdicts: C-01 FAIL · C-02 NOT RUN · C-03 FAIL · C-04 PASS · C-05 PASS · C-06a PASS · C-06b FAIL · C-07 PASS · C-08 FAIL · C-09 FAIL · C-10 NOT RUN · C-13 PASS (scoped).
- Suite at the pin, same command, two install states: **A** 1 failed / 2793 passed / 3 skipped / exit 1; **B** 2794 passed / 3 skipped / exit 0 (2797 collected, 238.5 s each).
- One failing node named; three skip sites named; one skip proven false.
- Four negative controls and one behavioural CLI control passed.
- No GitHub Actions run exists at this SHA. Local evidence only.
- No file outside `docs/coordination/agent-evidence/fresh-agent-09/` and this report was written. No production, test, gate, ADR, `.github` or `pyproject.toml` change.

— Fresh-09
