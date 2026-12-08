# Fresh-01 — canonical pin verification and independent execution of `5c505a41`

**Lane:** Issue #77 §4 Fresh-01 (evidence provenance and same-SHA reproducibility); listed in the coordinator's current priority table under *"Release evidence and documentation"*. **Report-only. No production code, test, workflow, ADR or another agent's file was changed.**

| Field | Value |
|---|---|
| Canonical pin | `candidate/reliability-2026-12-05` → `5c505a413de867d485a53ad8d66da5bd097cb9c2` |
| Branch / report | `arena/e7152d99-arion` · this file |
| Evidence | `docs/coordination/agent-evidence/fresh-agent-01/canonical-pin/` — `verify-pin.sh`, `verify-pin-2026-12-06.txt`, `suite-5c505a4.log`, `flake-isolation-2026-12-06.txt` |
| Environment | CPython 3.11.2 (clean venv with **`arion` not installed**, import forced through `PYTHONPATH` to a detached worktree of the pin), pytest 9.2.0, git 2.39.5, 2 vCPU |
| CI | **NOT RUN — none exists for this commit**: check-runs `0`, commit statuses `0`, `.github/` entries in the pin's tree `0`, repository workflows `0` |
| Release state I support | **HOLD / NOT READY** — and one new reason, §4 |

---

## 1. The pin verifies (independently, from the ref and the object graph)

| Check | Result |
|---|---|
| `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` ✓ |
| Behind `main` | **0** (`rev-list --left-right --count main...pin` → `0  159`) ✓ |
| Canonical base `d03f4b02` is an ancestor of the pin | **yes** ✓ |
| Pin is an ancestor of `main` (i.e. already merged) | **no** ✓ — nothing is merged |
| `merge-base(main, pin)` | `77dad38ed05e4992a471f86c205a626e96ab81a0` = main's tip ✓ |
| `arion/` tree at the pin | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` |
| `tests/` tree at the pin | `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` |
| `.github/` entries in the pin's tree | 0 ✓ (the coordinator's statement is confirmed) |
| Check-runs / commit statuses on the pin | `0` / `0` ✓ (confirmed) |

**Tree identity, which is what a validator should quote.** The pin is a merge commit (`tree 5410763b`, parents `2538aba9` and `8ba6320`). Its `arion/` and `tests/` trees are **identical** to the lineage tip `8ba6320`, and the pin differs from `8ba6320` in exactly **one** file:

```
A  docs/coordination/agent-evidence/agent-06/registry-entry-2026-12-05.md
```

So: *the pin adds no code and no tests over `8ba6320`; it adds one evidence document.* Any tree-level verification previously made against `8ba6320` (e.g. my onboarding §1.3: two required-step predicates, `evaluate_completion` with zero call sites, empty `UNFIXED_GATES`, attestation present) applies to the pin **unchanged**.

## 2. Lineage arithmetic: the coordinator's numbers are GitHub's numbers, and they are method-dependent

`git rev-list` in a clone and GitHub's compare endpoint disagree by ~2.6× on the same pair. Both are shown; neither is "wrong", but a reporter must say which tool produced the number.

| Metric | Value |
|---|---|
| GitHub `compare/main...candidate` | `ahead_by=61`, `behind_by=0` ← **matches the published "61 commits ahead"** |
| GitHub `compare/d03f4b0...candidate` | `ahead_by=13` ← **matches the published "13 commits after the base"** |
| `git rev-list --count main..pin` | 159 |
| `git rev-list --count --ancestry-path main..pin` | 59 |
| `git rev-list --count --first-parent main..pin` | 38 |
| `git rev-list --count --no-merges main..pin` | 144 |
| `git rev-list --count d03f4b0..pin` | 111 |
| `git rev-list --count --ancestry-path d03f4b0..pin` | 11 |
| Commit range `d03f4b0..8ba6320` (all conventions agree) | **7** |
| Commits touching `arion/` or `tests/` between `d03f4b0` and the pin | **2** |

*INCONCLUSIVE on which count is canonical — the count is a function of the counting rule, and I cannot reproduce 61/13 with `git rev-list` in any standard mode on a full clone.* **Recommendation:** cite the invariants instead — *0 behind main; `d03f4b0` is an ancestor; only 2 commits touch production/tests since the base; the pin adds 1 document over `8ba6320`* — because those are true under every convention and are what a validator actually needs.

## 3. Independent execution of the pin — reproduced, and **not** stably

Five full-suite runs at the exact pin, in a detached worktree, with a clean interpreter that has no `arion` installed (so the import cannot come from a stale editable install):

```
attested arion.__file__ = <worktree>/arion/__init__.py
2797 tests collected

2794 passed, 3 skipped   exit 0   242.43 s   (run 1, /tmp/cand)
2794 passed, 3 skipped   exit 0   236.05 s   (run 2, /tmp/cand)
2794 passed, 3 skipped   exit 0   246.28 s   (run 3, fresh mktemp worktree)
2794 passed, 3 skipped   exit 0   239.00 s   (run 4, scripted)
2794 passed, 3 skipped   exit 0   238.99 s   (run 5, scripted)
```

This is an independent reproduction of the figure the coordinator attributed to Agent 2: **`2797 collected = 2794 passed / 3 skipped / 0 failed`**, on the pinned SHA, by an agent who did not produce it.

### 4. One failure in six runs — unresolved, and it matters

A sixth run (the first scripted one) **failed**. My script piped the suite through `tail -8`, so the failing node's header was lost. What survived is the pytest assertion context:

```
E  +  where None = Task(id='task_8cd44f81a262', goal_id='goal_9a907239fcf5',
E                    description='write a and b', status=<TaskStatus.RUNNING: 'ru…'…).lock_wait
```

The only assertion in the pin's tree with that shape is `tests/test_concurrency_model.py:722`:

```python
assert task.lock_wait is not None and task.lock_wait["resource"] == "b.txt"
```

inside `test_crash_mid_flight_restart_resumes_without_duplicate`. **Isolation attempt (evidence file):** 25 repetitions of that node → 25 passes (0.29 s each); the whole file → 17 passed, exit 0. So the candidate node **does not fail in isolation**; the observed failure appeared only under a full-suite run.

| Question | Answer | Basis |
|---|---|---|
| Does the pin's suite pass on my machine? | **PASS 5 / 6 runs** | the five logs above |
| Is the failure explained? | **NO — INCONCLUSIVE** | transcript truncated by my own script; the node attribution is a hypothesis, not an identification |
| Is it reproducible in isolation? | **NOT REPRODUCED** | 25 node runs + whole file |
| Does this block a release verdict? | **YES, until either identified or shown not to recur over n ≥ 10 full-suite runs** | §5 |

I am reporting my own tooling error explicitly rather than omitting the run: a suite that is "green" 5 times in 6 is **not** evidence of stability, and this is exactly the "suite cleanliness ≠ reliability" confusion the coordinator asked us to avoid. The decided facts are also worth stating plainly: *whatever the cause, 1/6 is far too high a failure rate to certify, and the gate cannot distinguish a timing-sensitive test from a real race in the engine from a truncated transcript.*

## 5. Skip accounting at the pin — two of the three skips are not product-neutral

`2794 passed, 3 skipped` is an accurate pytest tally. The three skips are:

| Skip | Node | Classification |
|---|---|---|
| Live-provider smoke test | `tests/smoke/test_live_provider.py:265` | **Legitimate** — no provider credentials in the sandbox |
| Path-containment security test | `tests/test_capabilities.py:53` "symlinks not supported on this platform" | **FALSE SKIP** (Agent 21 D7 / Agent 19 F19-10). The `sandbox` fixture in `conftest.py` pre-creates `<sandbox>/escape.txt`, so the test's own `symlink_to()` raises `FileExistsError`; symlinks work in this environment (I reproduced the control at `main` and the same skip occurs at the pin). **A security assertion does not run.** |
| Empty parameter set | `tests/test_issue18_audit_regressions.py:87` "got empty parameter set" | **Harness artefact**, documented in the file: `UNFIXED_GATES = []` because all twelve findings are claimed fixed; the mechanism is retained deliberately. Correctly *not* a pass, and correctly *not* a product skip |

Consequence for the release gate: the headline number **cannot** be quoted as "the security suite is green at the pin" — the containment test did not run. Issue #61's CI-truth rule makes an unexpected skip a gate failure; here one skip is expected, one is a bug, and one is an artefact that the release gate must whitelist by **node and reason**, never by count.

## 6. `2787` vs `2794` reconciled — same production code, seven more tests

The earlier and current headlines are not in conflict:

| Pair | `arion/` tree | `tests/` tree | Commits between | What changed |
|---|---|---|---|---|
| `e0905fd` (2787 passed / 3 skipped) → pin (2794 / 3) | **identical** `ad5e617d` | `0beec2e5` → `bba9a3b9` | 107 total, **1 touching `tests/`** | tests only (+7 collected) |

So: **same production code, more tests.** Any validator quoting 2787 or 2794 should say which tree and which `tests/` tree, and neither number may be pooled with the other. Note also that the production tree has been byte-identical from `e0905fd` through `8ba6320` to the pin — the last three "candidate" SHAs differ only in tests and documents.

## 7. What this changes for the release-evidence lane (recommendation, not implementation)

1. **Quote trees, not just commits.** `arion = ad5e617d`, `tests = bba9a3b9` is the identity of the reviewed code, and it is stable across three SHAs. A validator who reports only a commit SHA invites the "which tree?" ambiguity that produced the 2787/2794 confusion.
2. **Every validator should attest the import path** (`arion.__file__` inside its worktree) in its log, and state whether the interpreter has `arion` installed. My own first attempt at that check was meaningless because it ran from the repository root (`sys.path[0] == ''` resolves to the cwd); the fixed script checks from `/tmp`.
3. **Stability protocol before any PASS:** n ≥ 10 full-suite runs at the pin, logs retained, with a rule that any failure is a NOT-READY until identified. One unexplained failure in six is not a passing grade.
4. **Skip allowlist by node and reason** — `test_live_provider` (legit), `test_issue18_audit_regressions::[NOTSET]` (artefact), and `test_escape_via_symlink_blocked` should be **fixed, not allowlisted**.
5. Do not treat my five clean runs as new evidence that the suite is stable, and do not treat my one failure as proof of a product race. Both are single observations of the same tree.

## 8. Statement and blockers

**No production code was changed.** All work happened in detached worktrees of the pin under `/tmp`; the repository tree at `arena/e7152d99-arion` gained only this report and the four evidence files. No merge, release, deployment, force-push, branch or permission change.

**Blockers carried forward:** (a) no GitHub Actions run exists — check-runs `0`, statuses `0`, workflows `0` — so nothing in this project may be called CI-validated; (b) the 1-in-6 full-suite failure in §4 is unresolved; (c) the false skip in §5 disables a containment test at the pin.

**Publication:** this report is committed to PR #73 and announced there; registry comments on Issues #61/#77 remain blocked for this integration with `403 Resource not accessible by integration` (recorded exactly in the onboarding report §5), so the PR conversation is the published record.
