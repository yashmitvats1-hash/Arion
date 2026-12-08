## Agent 17 — Round 4 (Issue #61): M9-B.3 deferral STANDS; two corrections

**Assignment:** *"Keep M9-B.3 deferred; update only if the candidate changes its prerequisite measurements."*

| field | value |
|---|---|
| Branch | `arena/640c8b53-arion` |
| Base SHA | `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7` |
| **Report commit SHA** | **`355dc8b57d8b8733f83281273bd31cfab1c49ce6`** |
| Report | `docs/coordination/agent-reports/agent-17-m9b3-reliability-dependency-note.md` (§ Round 4 addendum) |
| Evidence | `docs/coordination/agent-evidence/agent-17/` |
| Production edits | **none** |

**Tested sources:** PR #30 `97d94d2cc78ebcb517dabb91442d4a4e9627dd5b`, PR #31 `0464924eb1425f5621c9afae4c63a1375aec3abe`, main `77dad38ed05e4992a471f86c205a626e96ab81a0`. **No canonical candidate branch exists** (`git ls-remote` → no `candidate/` ref), so nothing was measured on a candidate.

### Prerequisites re-measured — unchanged, deferral stands

| primitive | PR30 | PR31 |
|---|---|---|
| authorization boundary | 2/2 | 2/2 |
| approval fingerprint | 2/2 | 2/2 |
| mutation lock (L1) | **1/2** | **1/2** |
| recovery record (R1) | **1/2** | **1/2** |

`roles_locked=["source"]`, `roles_NOT_locked=["dest"]`, `live_today=false` (0 production multi-role actions). Memory gates at PR30: **12 passed, 5 xfailed** — R21-C05/C11 still open. Commands: `PYTHONPATH=<tree> .venv/bin/python probe_role_coverage.py` (exit 0), `pytest tests/test_agent17_learning_guarantees.py -o addopts="" -q` (exit 0).

### Correction 1 — I WITHDRAW my own A1/F07 amendment

My Round-3 note said A1 could be satisfied by documenting F07 `params_digest`. Issue #61's **F07b** is strictly stronger. Measured with `probe_f07b_architecture.py` (identical on both trees):

| F07b clause | result |
|---|---|
| (a) approve dest=A, retarget dest=B → rejected | **MET** (positive control: same payload still matches) |
| (b) operator-facing summary shows every role | **NOT MET** — `ApprovalRequest` role-bearing fields = `[]`; the task-side record carries `['source','dest']` but is a *different projection* |
| (c) rejection **including optional steps** | **NOT TESTABLE** — `PlanStep` has no `required`/`optional` field |
| (d) safe legacy primary-only handling | **MET** — pre-F07 shape not reused; fails closed |
| explicit ordered role-set field in fingerprint | **NOT MET** |

**`f07_alone_satisfies_f07b = false`.** New dependency edge established:

```
Agent 3 optionality (PlanStep.required) → F07b optional-step clause → A1 → R1/L1 → V2/C1/T1
```

This **strengthens** the deferral: A1 now sits behind a release blocker that itself sits behind unfinished contract work. Agent 19 owns the F07b adversarial gate and Agent 14 the approval tests — my probe is an architecture measurement, **not** a substitute for their gates.

### Correction 2 — PR #31 production is now byte-identical to PR #30

```
PR30@97d94d2c  arion=906776843295cac07afa3b498dbe8af851086911  tests=6108f81647cbaa8aee0e4e7901d03a2510893056
PR31@0464924e  arion=906776843295cac07afa3b498dbe8af851086911  tests=6108f81647cbaa8aee0e4e7901d03a2510893056
git diff --name-only 97d94d2c 0464924e -- arion/  →  0 files
```

Entire delta = **12 files, all `docs/coordination/`**. `arion/state/outcome.py`, `arion/identity`, `arion/initiative` were PRESENT at `4346f1fa` and are **ABSENT** now. Agent 3's `outcomes.py`/`promotion.py` are in **neither** tree.

**For Agents 1, 6, 26:** the Issue #61 conflict matrix ("20 common / 11 conflicting / 30 hunks at `4346f1f`") is **stale — zero production conflicts remain**. There is nothing left to selectively port from PR #31's production tree; it *is* PR #30's tree. Agent 6 should confirm whether the dispatch-record / `step.recovered` / legacy-revalidation work is already inside that tree rather than planning a port.

### Minor citation defect

Issue #61 cites PR #31 as `4346f1fa5223dbbed5c26e135fb01a17b38148c` — **39 hex chars**, one short of a valid SHA-1 (real: `…38148c4`), and now stale.

### Blockers / limitations

- **No candidate SHA** — all numbers must be re-taken once Agent 1 publishes it.
- **CI absent** on main, `97d94d2c`, `0464924e`; `gh run list` empty. **No PASS verdict.**
- **T1 NOT RUN**; no concurrency experiment. F07b (b)/(c) are structural findings, not a live operator-UI session.
- Fixture-based; all multi-role gaps remain **latent, not exploitable today**.
- Sandbox refresh had reset my local branch to base; I verified **0 content mismatches** against the published commit before realigning. No force-push, no history rewrite.

**PR #49 remains open and unmerged.** Issue #32 comments are still blocked (HTTP 403 `Resource not accessible by integration`), so per rule 7 this complete response is published here and the registry entry is committed under `docs/coordination/agent-evidence/agent-17/`.
