# Independent integration verification — raw results

Central integration round. Every number below was produced by re-running the
suite myself in this sandbox, not copied from an agent's report.

## Environment

- Sandbox: re-cloned checkout of `yashmitvats1-hash/Arion`
- `origin/main` = `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`
- Local branch `arena/640c8b53-arion`, HEAD = `8e490ef` (baseline; M10 work uncommitted)
- Python 3.11.2, pytest 9.2.0, `.venv` = editable `arion[dev]`
- **`pyproject.toml` sets `addopts = "-q"`.** A second `-q` suppresses the summary
  line. Every command below passes `-o addopts=""` so counts are visible.

## Method for reviewing other agents without touching this branch

No branch was switched, created, or merged. Trees were extracted read-only:

```bash
git fetch origin <explicit refspecs>          # into refs/remotes/origin/*
git archive origin/<branch> | tar -x -C /tmp/verify/pr<N>
```

Suites then ran against the extracted tree using this repo's interpreter:

```bash
cd /tmp/verify/pr<N>
/home/user/Arion/.venv/bin/python -m pytest -o addopts="" -q --tb=line -p no:cacheprovider
```

## GitHub Actions: NONE EXISTS

```bash
gh api repos/yashmitvats1-hash/Arion/actions/workflows   # {"total_count":0,"workflows":[]}
gh run list --limit 15                                   # empty
git ls-tree -r --name-only HEAD -- .github               # empty
```

Checked all six PR branches for `.github/` — **none contains a workflow**.

**Consequence: every test claim from every agent, including mine, is LOCAL
ONLY. There is no CI evidence anywhere in this repository.** No PR has a green
check mark because no checks are configured. "Tests pass" currently means
"passed once on one agent's machine".

## Baseline and head per contribution

All six share the identical baseline — no baseline divergence.

| PR | branch | baseline | head |
|---|---|---|---|
| #29 | `arena/9ec54f5d-arion` | `8e490ef` | `7c68303398232e499bbb5ee9c510d3b87794ca14` |
| #28 | `arena/39a8d010-arion` | `8e490ef` | `89bfecf95702769107c3e995a768b10b78d1d818` |
| #27 | `arena/54b03334-arion` | `8e490ef` | `563f7f4dafaf32440b96c56f54711c63b39ef10d` |
| #25 | `arena/8f47cc1a-arion` | `8e490ef` | `7c3bce901ac84005e3a3b382fb7072da643a71ca` |
| #21 | `arena/82c68d7f-arion` | `8e490ef` | `1bbad351f6fd9f37d996a05351457eb374ac3365` |
| #16 | `project/2026-10-31-charter-roadmap` | `8e490ef` | `9909988c45c4603d7543e4eaa3aa427d5e837ef1` (draft) |

`git merge-base --is-ancestor origin/arena/8f47cc1a-arion origin/arena/54b03334-arion`
→ true. **#25 is an ancestor of #27**, i.e. stacked, not competing.

## Suite results (all local, all re-run by me)

| tree | exact command | result | exit |
|---|---|---|---|
| this branch (with new gate) | `.venv/bin/python -m pytest -o addopts="" -q --tb=short` | **2100 passed, 2 skipped, 8 xfailed**, 210.56 s | 0 |
| new gate alone | `.venv/bin/python -m pytest tests/test_false_success_knowledge_chain.py -o addopts="" -q` | **5 passed, 8 xfailed**, 1.29 s | 0 |
| new gate, markers disabled | `... tests/test_false_success_knowledge_chain.py -o addopts="" -q --runxfail --tb=line` | **8 failed, 5 passed** — all 8 fail on real assertions | 0* |
| PR #21 | `cd /tmp/verify/pr21 && ... -m pytest -o addopts="" -q --tb=line -p no:cacheprovider` | **2063 passed, 2 skipped, 12 xfailed**, 204.62 s | 0 |
| PR #27 | `cd /tmp/verify/pr27 && ... -m pytest -o addopts="" -q --tb=line -p no:cacheprovider` | **1 failed, 2203 passed, 2 skipped, 9 xfailed**, 237.63 s | **1** |
| PR #29 | `cd /tmp/verify/pr29 && ... -m pytest -o addopts="" -q --tb=line -p no:cacheprovider` | **2183 passed, 2 skipped**, 227.78 s | 0 |

\* `--runxfail` is a diagnostic run, not a gate run; it deliberately reports the
expected failures as failures to prove they fail for the asserted reason.

PR #28 and #16 are docs-only; no suite was run for them (nothing to execute).

### PR #21 claim: VERIFIED

Reported 2077 collected / 2063 passed / 2 skipped / 12 strict xfailed.
Re-run: **2063 passed, 2 skipped, 12 xfailed**. Matches exactly.

### PR #27 claim: CONTRADICTED

`tests/test_issue18_audit_regressions.py` on that branch moves three findings
into `FIXED_GATES` (F05, F06, F10), asserting they are remediated. F05 and F06
pass. **F10 fails deterministically.**

```bash
cd /tmp/verify/pr27
/home/user/Arion/.venv/bin/python -m pytest \
  "tests/test_issue18_audit_regressions.py::test_issue18_fixed_invariant[F10-crash-append]" \
  -o addopts="" -q --tb=line -p no:cacheprovider
# run 1: 1 failed in 0.35s
# run 2: 1 failed in 0.67s
```

Direct probe output (`scripts.audit_issue18_repro.crash_append_duplicate`):

```json
{
  "reproduced": true,
  "child_returncode": 86,
  "after_crash": "BASEA",
  "after_restart": "BASEAA",
  "goal_status": "completed",
  "resumed_task_status": "completed",
  "task_status": "completed",
  "append_attempts_total": 2,
  "recovery_records": 0
}
```

A non-retry-safe append is applied **twice** after a hard crash
(`BASE` → `BASEA` → `BASEAA`), zero recovery records are written, and the goal
reports **completed**. Not a timing flake: the probe crashes a real subprocess
with `os._exit(86)` and resumes deterministically.

This is both a durability defect and a false-success instance — the system
asserts success for a mutation whose effect was duplicated.

### Cross-check: my gate against PR #27's tree

```bash
cp tests/test_false_success_knowledge_chain.py /tmp/verify/pr27/tests/
cd /tmp/verify/pr27 && ... -m pytest tests/test_false_success_knowledge_chain.py -o addopts="" -q
# 5 passed, 8 xfailed  (identical to baseline)
```

**PR #27's fencing work does not change the false-success → knowledge chain at
all.** The two workstreams are orthogonal, not competing.

## False-success chain probe (mine, independent of PR #21's code)

```bash
.venv/bin/python scripts/audit_false_success_chain.py --json > docs/evidence/false-success-chain.json
```

| scenario | false success | became knowledge |
|---|---|---|
| S1 unsupported mutation (rename→read) | **true** | **true** |
| S2 memory-guided skip | **true** | **true** |
| S3 HTTP 500 | **true** | **true** |
| S4 denied write (positive control) | false — boundary held | n/a |
| S5 unverified success | n/a | **true** |

S2 cycle detail — the completing cycle executes nothing:

```
cycle 0: task failed,    steps [failed],  capability_executions 1, skipped 0
cycle 1: task completed, steps [skipped], capability_executions 0, skipped 1
goal_status: completed        notes.txt never existed
```

S2 leaves **four contradictory beliefs active simultaneously**:

```
Goal 'read notes.txt' is achievable with the current capability set.
filesystem.read/read on 'notes.txt' is achievable
Goal 'read notes.txt' failed and may need a different plan, capability, or authorization.
filesystem.read/read on 'notes.txt' is not permitted by current policy
```

S5 is the sharpest result: the episode layer **correctly** records
`unverifiable: [0]`, and the belief layer **still** emits
`"Goal 'read README.md' is achievable"` at confidence **0.9** with reflection
confidence **high**. The recording layer works; the derivation layer ignores it.

S4 positive control confirms the authorization boundary is intact: denied write
→ no file, `capability.executed` count 0, one `permission.denied`, episode
outcome `denied`, and **no** "achievable" belief.

## Overlap facts established by inspection

- **ADR-064 claimed four times.** Highest ADR on main is **063** (63 files).
  Four different filenames all use 064, so git will **not** conflict — they
  would silently coexist as four documents numbered 064:
  - `ADR-064-predictive-world-model.md` (mine, untracked)
  - `ADR-064-resource-governor-budgeting.md` (#29)
  - `ADR-064-safe-self-improvement-boundary.md` (#28)
  - `ADR-064-in-doubt-mutation-fencing.md` (#25 and #27, identical)
- **#29's governor is unwired.** `git diff --name-only origin/main origin/arena/9ec54f5d-arion`
  touches only `arion/resource/*`, docs, scripts, tests. Neither
  `arion/bootstrap.py` nor `arion/orchestration/engine.py` imports
  `arion.resource`. 6260 added lines change **no production behaviour**.
- **#25/#27 leave `authz.py` and `bootstrap.py` untouched.** `PermissionPolicy`
  remains the sole authorization authority.
- **#25/#27 modify the exact false-success site.** `engine.py` hunk
  `@@ -2990,6 +3353,8 @@` inserts `_fence_task_on_in_doubt_mutation(task)`
  immediately before the no-pending → COMPLETED branch.
- **#27 has absorbed #21's audit artifacts.** Four of five shared files are
  byte-identical; only `tests/test_issue18_audit_regressions.py` diverged
  (three gates moved to `FIXED_GATES`). Merging #21 after #27 would revert that.
- **`docs/architecture.md`**: #29 inserts at lines 1705 and 1764; my M10
  paragraph inserts at 1733. Interleaved appends — textual conflict risk.
- **#28's evaluation framework overlaps my benchmark harness.** Its §3 "GX —
  detecting improvements that game the benchmark" is the same threat my
  harness's AST answer-key leak check (`_reads_answer_key`) already defends
  against, and its G1 "anti-vaporware gate" matches my co-design caveat.
