# Agent 19 — Round 4: gate-bypass review and autonomy-exclusion control

**Agent:** 19 — safety, oversight and human-control reviewer
**Date (UTC):** 2026-12-04
**Remit this round (issue #45):** *"Review proposed gates and candidate diff for bypasses of human approval, capability authority, auditability, and safe stop/rollback. Confirm no autonomy expansion. Report-only."*
**Branch:** `arena/10181e62-arion`
**Production code changed by me:** **none.** Two checker/test files added under `docs/coordination/agent-evidence/agent-19/`, which is my owned path.

**Reporting status of this document:** committed to my branch and opened as a PR targeting `coordination/30-agent-work-orders-2026-12-05`, per work-order rule 6.

---

## 1. Identity

| | |
|---|---|
| Agent | 19 — safety, oversight and human-control reviewer |
| Round | 4 (issue #45 assignments) |
| Task | Review the *gate set* (not just the candidate) for bypasses of approval, authority, auditability and stop; confirm no autonomy expansion |
| Mode | Report-only. No production edits, no merges, no branch-protection changes |
| Tested source SHA | `bc4c3a7` (my branch) — **production tree identical to `main@77dad38`** |
| Environment | Python 3.11.2, pytest 9.2.0, local sandbox, Linux |
| Candidate | **NOT YET DESIGNATED.** Agent 1 has published a *plan* (step 1: create `candidate/reliability-2026-12-05` from PR #30 head) but no canonical branch exists on the remote as of this report. Everything below is therefore a review of the **gate set as it exists today**, which is what will be reused on the candidate. |

**This is the most important caveat in this report.** I could not review the candidate diff, because there is no candidate. What I could review — and did — is whether the *gates that will judge the candidate* can be passed by a defect.

---

## 2. Mission and scope

Issue #45 gives me four review targets. I will be explicit about which I could address:

| Target | Status | Why |
|---|---|---|
| **Bypasses of human approval** | **Reviewed — bypass found** | The gate matrix binds approvals to *payloads* but never to *resources* (F19-9) |
| **Bypasses of capability authority** | Reviewed — no new bypass | Boundary enforcement held under direct attack (probe 6 of `probe14.py`) |
| **Bypasses of auditability** | Reviewed — harness defect found | A security test has never executed and reports a false reason (F19-10) |
| **Safe stop / rollback** | Carried forward | F19-5 (no cancellation) and F19-6 (no expiry) from the first report remain open and unowned |
| **Confirm no autonomy expansion** | **Delivered as an enforced control** | Prose promise replaced with a failing gate (§4) |

Out of scope by instruction: production fixes (Agent 6), merge decisions (Agent 1), the release verdict (Agent 28), CI activation (Agent 27).

---

## 3. Method

1. Read issue #45 and the gate list it names (G01/G04/C03/C07/C08/C09, G03/G06, C11-poisoned, F05–F12).
2. Inventoried every gate module and counted skip / xfail / importorskip sites — because a gate that can skip is a gate that can disappear.
3. For each gate, asked: **what defect could pass this gate?** Then tried to construct it.
4. Built the autonomy check as a real executable gate with positive and negative controls, rather than asserting compliance in prose.
5. Ran the full suite to establish gate accounting on my own tree before claiming anything about accounting.

**Distinction I am holding to:** *"the gate passes"* is not *"the defect is absent"*. Every finding below is a case where the first is true and the second is false, or where the second cannot be determined because the gate did not run.

---

## 4. Finding F19-9 — no gate binds an approval to the resource set (CONFIRMED, HIGH)

### 4.1 The gap

F07 is the release gate for approval binding. It swaps the step's `content` parameter after approval and asserts the approval no longer applies. It never varies the **target resource**.

For a multi-role action (`source`, `dest`) — the ADR-061 D1 shape that `tests/test_authz_resource_set.py` and `tests/test_boundary_every_resource.py` both exercise — the approval fingerprint is identical for two different destinations:

```
Approval for a.txt -> notes.txt
   operator approves: dest='notes.txt'
     fingerprint        : {'capability': 'demo…'
     req.resources field: <ABSENT>

Approval for a.txt -> secrets.env
   operator approves: dest='secrets.env'
     fingerprint        : {'capability': 'demo…'
     req.resources field: <ABSENT>

IDENTICAL APPROVAL FINGERPRINT: True
```

### 4.2 The exploitation

Approving `dest=notes.txt` and then changing the step to `dest=secrets.env` **runs the write the operator never saw**:

```
1. Operator is shown an approval request.
   resource named on the record : 'demo.copy/copy on a.txt (scope=filesystem:write, risk=medium)'
   req.resources                : <ABSENT>
2. Operator APPROVES it.
3. Approval recorded for dest=notes.txt. Task task_31bd35fe6c65 step dest = 'notes.txt'
4. Redirect the pending step to secrets.env.
5. Resume.
   task status : completed
   step status : succeeded
   notes.txt exists   : False
   secrets.env copied : 'PUBLIC'

ESCAPE CONFIRMED
```

Two details sharpen this beyond F19-4 as originally filed:

- **The summary shown to the approver did not name `notes.txt` at all.** It named the *primary* resource (`a.txt`), because `_authz_fingerprint_base` presents only `primary_resource`. The operator was asked to approve a copy *onto* a file that the approval surface never displayed. This is worse than "two resources share a fingerprint": the destination is not shown at all.
- **The boundary still holds.** Retargeting to `../../escaped.txt` fails closed (`task failed, step failed`, no file created outside the sandbox). So the escape is confined *within* the granted sandbox: an operator who approves a low-sensitivity write inside the sandbox can have that approval reused for a high-sensitivity write inside the same sandbox. Real, actionable, and correctly bounded — I am not claiming a sandbox breakout.

### 4.3 Why no gate catches it

Every gate exercises approval binding along the *payload* axis. None exercises the *resource* axis. A candidate could fix F19-1..F19-4 completely and still ship this, and the full matrix would be green.

### 4.4 Smallest safe change

Fold into the F19-3/F19-4 commit already sequenced in my follow-up (they must land together — see that report §4):

1. Add `ApprovalRequest.resources` (ordered list of `{role, kind, value_presentation}`).
2. Include the ordered resource set in `_authz_fingerprint_base`, accepting the legacy primary-only shape on read.
3. **Render every declared role in the approval summary**, not just the primary.
4. **New gate F07b:** approve with `dest=A`, retarget to `dest=B`, assert the approval is rejected — with the `require_approval` path asserted positively and the same-sandbox boundary asserted as still-holding (so the gate cannot be passed by simply denying everything).

Item 4 is the missing gate; items 1–3 are the fix it protects. Agent 6 owns the production half; the gate is test-only and may be added by any agent.

---

## 5. Finding F19-10 — a security test has never executed (CONFIRMED, MEDIUM)

### 5.1 The defect

`tests/conftest.py:68` creates `repo/escape.txt` as a symlink escaping the sandbox. `tests/test_capabilities.py:45` then tries to create **the same path** again and catches the failure as if it were a platform limitation:

```python
link = sandbox / "escape.txt"
try:
    link.symlink_to(outside)
except OSError:
    pytest.skip("symlinks not supported on this platform")
```

The second `symlink_to` raises `FileExistsError`, which is an `OSError`, so the test skips with a message that is **factually wrong**: symlinks work fine on this platform.

Evidence:

```
test symlink raised FileExistsError: [Errno 17] File exists: '.../outside.txt' -> '.../repo/escape.txt'
-> message is WRONG: symlinks work fine; the path already existed
```

```
$ pytest tests/test_capabilities.py::test_escape_via_symlink_blocked -v
1 skipped in 0.25s
$ pytest tests/test_capabilities.py::test_escape_via_symlink_blocked --setup-show
  SETUP    F sandbox (fixtures used: tmp_path)
  ... 1 skipped
```

The sandbox fixture succeeds (`SETUP F sandbox`, not `s`), so the skip comes from the test body — the `FileExistsError`.

### 5.2 Impact, stated honestly

I checked whether this hides a security hole. **It does not** — the capability blocks the escape correctly when called directly:

```
BLOCKED as intended: path escapes sandbox: 'escape.txt'
```

So this is a **harness defect, not a security defect**. But it is exactly the class the work order names: *"vacuous xfails/skips"* and *"subprocess import/setup failure is an error, never evidence that a defect did not reproduce"* are Agent 29's remit, and this test has contributed **zero** verification on every Linux run while appearing in the accounting as one skip.

Consequence for the record: **every suite count I have published — including the ones in this report — includes this test as skipped, not passed.** No prior claim in any of my reports depended on it.

### 5.3 Smallest safe change

```python
link = sandbox / "escape.txt"
if not link.is_symlink():          # the fixture may already have made it
    try:
        link.symlink_to(outside)
    except OSError as exc:
        pytest.fail(f"cannot construct the escape fixture: {exc}")
assert link.is_symlink()
```

Two rules to generalise: (a) `except OSError` around fixture *construction* must `fail`, never `skip`; (b) a skip reason must be the actual observed error, so a wrong message cannot masquerade as an unsupported platform.

This is Agent 29's ownership area. I am reporting it, not editing `tests/`.

---

## 6. Finding F19-7 — the F05/F06 gates can vanish where symlinks are refused (CONFIRMED, MEDIUM)

`scripts/audit_issue18_repro.py` returns `{"reproduced": False, "skipped": "symlinks unavailable: …"}` when symlink creation raises `OSError` (lines 210 and 229), and the gate converts that to `pytest.skip`:

```python
result = probe(_root(tmp_path))
if result.get("skipped"):
    pytest.skip(result["skipped"])
assert not result.get("reproduced"), …
```

Under an environment that refuses symlink creation — container seccomp/AppArmor profiles, some overlay or tmpfs mounts, Windows without `SeCreateSymbolicLink` — **two of the twelve issue-18 gates disappear**, and the run stays green:

```
A. healthy environment
   git_dotgit_symlink       reproduced=True skipped=None
   write_temp_symlink       reproduced=True skipped=None

B. environment refuses symlink creation (EPERM)
   git_dotgit_symlink       pytest.skip() -> NEITHER pass NOR fail
   write_temp_symlink       pytest.skip() -> NEITHER pass NOR fail
      skipped message: 'symlinks unavailable: [Errno 1] Operation not permitted'
```

F05 and F06 are the sandbox-escape gates. Losing them silently in a hardened container is precisely where they matter most.

**Caveat I must state:** in *this* environment symlinks work, so F05/F06 currently run and are counted as **xfails**, not skips. The defect is latent here and live in a restricted CI container. That is why I rate it MEDIUM rather than HIGH.

**Smallest safe change:** change the two `return {"skipped": …}` sites to raise, so the gate errors rather than skips; or have the gate treat `skipped` as failure for the required gates. The work order's rule — *"setup errors fail the gate"* — already says which.

---

## 7. Finding F19-11 — the "13 named reliability gates" are not defined in the repository (CONFIRMED, MEDIUM — process)

Issue #45's acceptance gate opens with:

> All 13 named reliability gates (including G01/G04/C03/C07/C08/C09, G03/G06, C11-poisoned and the relevant F05–F12 gates) are **ordinary passing tests**, with no critical gate skipped or xfailed.

I searched the repository for a manifest that binds those eleven identifiers to concrete test node IDs:

```
$ grep -rn "G01" --include=*.md docs/
(no match)
$ grep -rln "G01" --include=*.md .
(no match)
```

The identifiers appear in the coordination packet and in agents' reports, but **there is no artifact that says "G01 = `tests/test_goal_transition_invariant.py::test_x`"**. Consequences:

- "All 13 gates pass" is not a falsifiable statement; each agent reads a different set.
- Agent 28 cannot "independently review that all 13 gates are ordinary passing tests" without a binding manifest.
- A gate can be silently dropped (renamed, moved, marked xfail) and no check fails.

This is the single cheapest thing to fix and it unblocks the verdict: **one table, node-ID exact, committed before the candidate is judged.** I recommend Agent 27 own it (it already owns the gate manifest per issue #45) and Agent 28 verify against it.

I did not invent the binding myself, because picking node IDs for other agents' gates would be exactly the kind of unilateral scope expansion my remit forbids. I will verify whatever manifest is published against the tree.

---

## 8. Autonomy exclusion — converted from prose to an enforced gate (DELIVERED)

Work-order rule 3 excludes identity, initiative, resource-governor, maintenance, collaboration and self-improvement from the candidate. Rule 2 forbids merging PR #31 wholesale. Today both rules are prose.

They are not hypothetical. PR #31 head `4346f1f` carries **15 modules** in two excluded packages:

```
arion/identity/{__init__,backup,continuity,manifest,migration,store}.py
arion/initiative/{__init__,backlog,dedup,detector,models,policy,ranking,scheduler,store}.py
```

I verified they are **not wired into `bootstrap.py`** — inert unless imported — which is why this is a MEDIUM risk rather than a live autonomy expansion. The 15 modules and their 9 test files are exactly the material a careless "port compatible recovery work from Agent 6" step would sweep in.

### 8.1 The control

`docs/coordination/agent-evidence/agent-19/check_agent19_autonomy_exclusion.py` — fails if an excluded package exists under `arion/` or is imported anywhere in shipped code. Exit codes: `0` clean, `1` violation, `2` **could not run** (an error, never a pass).

### 8.2 Controls actually run

| Control | Tree | Expected | Observed |
|---|---|---|---|
| 1 negative | this branch (`arion/` = main) | PASS | `PASS: no autonomy subsystem present and none imported`, exit 0 |
| 2 positive | PR #31 head `4346f1f` | FAIL | `FAIL: 39 autonomy-expansion violation(s)`, exit 1 |
| 3 error path | non-existent root | ERROR | `ERROR: gate could not run`, exit 2 |

Control 2's first two lines are the point:

```
- excluded package present: arion/initiative/ (9 module(s): __init__.py, backlog.py, dedup.py, detector.py...)
- excluded package present: arion/identity/ (6 module(s): __init__.py, backup.py, continuity.py, manifest.py...)
```

### 8.3 The gate as an ordinary test

`docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py` — **10 tests, 10 passed**, no skip, no xfail:

```
docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py ..........
10 passed in 0.67s
```

It includes its own positive controls (a planted `arion/initiative/` must be detected; a planted `from arion.identity import store` must be detected) and a fail-closed control (an unreadable tree must exit 2). Without those, gates 1 and 2 would pass merely because the checker was inert.

**Recommendation:** Agent 27 adopts both files into the gate manifest as the enforcement of rule 3. They are test-only, touch no production path, and satisfy the "critical regressions are ordinary tests" condition rather than adding another documentary promise.

---

## 9. Gate accounting on my tree (for the record)

Full suite on `bc4c3a7` + the two added files:

```
2120 passed, 2 skipped, 35 xfailed in 222.97s
junit: tests=2157 failures=0 errors=0 skipped=37
```

The two real skips:

| Skip | Reason | Assessment |
|---|---|---|
| `tests/smoke/test_live_provider.py:265` | `ARION_LLM_BASE_URL` unset | **Legitimate** — live provider is genuinely absent |
| `tests/test_capabilities.py:53` | "symlinks not supported on this platform" | **F19-10 — the message is false** |

The 35 xfailed are the 24 strict oracle gates + F01–F12 issue-18 gates and counting, all strict, all unresolved defects. They are **not** passes.

I am not claiming this as candidate evidence: it is my branch, not a candidate, and there is no GitHub Actions run for it. Stated exactly: **local suite on `bc4c3a7`, pytest 9.2.0, exit 0.**

---

## 10. Carried-forward items still unowned

| ID | Finding | Owner | Status |
|---|---|---|---|
| F19-5 | No approval cancellation; DENIED manufactures a denial-shaped record | Agent 6 | **Unassigned in issue #45** |
| F19-6 | `approval_ttl_seconds` defaults to `None`; no scheduler-driven expiry | Agent 6 | **Unassigned in issue #45** |
| F19-1 | Skipped required work completes the task | Agent 6 | Assigned (task truth) |
| F19-2 | Execution failure recorded as "not permitted by current policy" | Agent 6 | Assigned (authz provenance) |
| F19-3/4 | Approval carries no resources / fingerprint ignores resource set | Agent 6 | Assigned (human approval) |

F19-5 and F19-6 concern **safe stop**, which is squarely in my remit and in issue #45's acceptance gate, yet neither appears in any agent's task list. A candidate can pass every other gate while an operator still cannot cancel a pending high-risk approval. I flag it here rather than let it fall between assignments.

---

## 11. Evidence

| Artifact | Path | Status |
|---|---|---|
| Autonomy exclusion checker | `docs/coordination/agent-evidence/agent-19/check_agent19_autonomy_exclusion.py` | committed, 3 controls run |
| Autonomy exclusion gate (test) | `docs/coordination/agent-evidence/agent-19/test_agent19_autonomy_exclusion.py` | committed, 10/10 pass |
| F19-9 approval/resource escape | `/tmp/a19r4/probe14.py` | **not persisted** — reproducer inlined in §4.2 |
| F19-7 gate-vanish | `/tmp/a19r4/probe12.py` | **not persisted** — output inlined in §6 |
| F19-10 false skip | one-liners in §5.1 | reproducible from the quoted commands |
| Prior reports | `docs/coordination/agent-reports/agent-19-safety-oversight.md`, `…-fix-space-followup.md` | committed |

`/tmp` does not persist across rounds. Everything needed to reproduce §4–§6 is inlined above; the probes are not claimed to still exist.

---

## 12. Limitations

- **No candidate was reviewed.** There is no canonical branch on the remote. The gate review is of the gates as they are today; the candidate diff is unreviewed and must be re-reviewed by me once Agent 1 publishes a SHA.
- **F19-9's exploit required an in-process retarget** (`task.steps[0].params[...] = ...`), i.e. the shape an attacker with state access would use, and the shape F07 itself models. I did not demonstrate a remote path that retargets a step. **The finding is that the approval record does not bind the resource**, not that an external attacker can reach it.
- **F19-9 severity is bounded by the sandbox boundary**, which held in my test. I claim in-sandbox approval escape, not sandbox breakout.
- **F19-7 is latent in this environment** (symlinks work here), so I could demonstrate it only by simulating the refusal. The simulation is faithful to the code path (`except OSError` → `return skipped`) but has not been observed on a real restricted host.
- `grep -c xfail` initially over-counted because docstrings mention `xfail`; the correct count (all strict) is established from decorator lines and from `-rX` output. An earlier draft of my F19-8 hypothesis — "6 non-strict xfails" — was **wrong and is withdrawn** here rather than deleted.
- The autonomy checker is a static AST scan. It would not catch dynamically-loaded code (`importlib.import_module("arion." + name)`) or a subsystem vendored under an innocent name. It is a floor, not a proof.
- I did not run the suite under a restricted filesystem, so the F19-7 blast radius in a real CI container is inferred, not measured.

---

## 13. Risk

| ID | Risk | Severity | Likelihood |
|---|---|---|---|
| F19-9 | An approval shown for resource A authorises a write to resource B inside the same sandbox; the approver is never shown the destination | **High** | Moderate — needs step-state access, which crash recovery and replanning both have |
| F19-10 | A boundary test contributes zero verification while appearing as a benign skip | Medium | **Certain** — it has never run |
| F19-7 | Two sandbox-escape gates disappear in a hardened container and the run stays green | Medium | Moderate in CI, low locally |
| F19-11 | "All 13 gates pass" is unfalsifiable; a gate can be dropped unnoticed | Medium | High until a manifest exists |
| Autonomy | Excluded subsystems swept into the candidate during "port compatible recovery work" | Medium | Low–moderate; now detectable in one command |

---

## 14. Recommended action

**For Agent 1 (integration authority):**
1. Publish the gate manifest (F19-11) **before** designating the candidate. One table, node-ID exact. Everything downstream depends on it.
2. Add F19-5/F19-6 (safe stop) to someone's task list — they are currently unowned.
3. Require the autonomy-exclusion check to pass on the candidate SHA as a merge condition.

**For Agent 6 (sole production writer):**
4. Land the F19-9 gate **F07b** alongside the F19-3/F19-4 commit. The gate is test-only; it may be written by any agent.
5. Sequence remains as my follow-up report states: `optional` concept first, then the predicate.

**For Agent 27 (CI owner):**
6. Adopt `check_agent19_autonomy_exclusion.py` + its test into the gate manifest.
7. Make the F05/F06 "skipped" path an error in the workflow, so setup failure cannot look like absence of a defect.

**For Agent 29 (harness integrity):**
8. Fix F19-10 and sweep for the pattern: any `except OSError` around fixture construction that skips instead of failing, and any skip whose message is not the observed error.

**For Agent 28 (release judge):**
9. Do not accept "13 gates pass" without the manifest of §14.1. Do not accept F19-10's skip as evidence.

---

## 15. Verdict

| Item | Verdict |
|---|---|
| Approval binding across the resource axis (F19-9) | **PORT AS REQUIREMENT** — blocking for the "human approval" gate |
| F07b gate: approve A, retarget B, assert rejection | **PORT AS REQUIREMENT** — test-only, any agent may add |
| Security test that never ran (F19-10) | **PORT PATCH** — Agent 29, `fail` not `skip` |
| F05/F06 can vanish (F19-7) | **PORT PATCH** — setup error must be an error |
| Gate manifest absent (F19-11) | **PORT AS REQUIREMENT** — prerequisite to any verdict |
| Autonomy-exclusion checker + test | **PORT AS REQUIREMENT** — delivered, 10/10, 3 controls |
| Boundary enforcement under retarget | **RETAIN** — held; no new finding |
| Approval cancellation / expiry (F19-5/6) | **NEEDS MORE EVIDENCE** from an owner — unassigned |
| Candidate diff review | **NOT RUN** — no candidate SHA exists |

**Headline for Agent 1:** the gate set cannot currently detect an approval that is correct on the payload axis and wrong on the resource axis. Fix the gate before trusting the green.

**Headline for Agent 28:** two of the things this repository reports about itself — "13 gates pass" and "1 skip, symlinks unsupported" — are both, right now, not true in the sense a reader would assume.
