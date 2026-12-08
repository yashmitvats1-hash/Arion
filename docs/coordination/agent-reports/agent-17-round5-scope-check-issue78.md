# Agent 17 — Round 5 brief scope check (Issue #78)

**Date:** 2026-12-06 UTC  
**Assignment:** Brief scope check only: ensure this remains a reliability round and identify any accidental architecture/autonomy expansion. No broad refactor.  
**Agent:** 17 — report-only; no production/test implementation authority.

## Identity and snapshot

| item | value |
|---|---|
| Working branch | `arena/640c8b53-arion` |
| Branch HEAD before this report | `4058763ad89a5b4dfbe1d99fdb0e73745f10fe62` |
| Existing report PR | [#49](https://github.com/yashmitvats1-hash/Arion/pull/49), open/unmerged, targets `coordination/30-agent-work-orders-2026-12-05` |
| Frozen validation ref | `candidate/reliability-2026-12-05` |
| Frozen validation SHA | **`5c505a413de867d485a53ad8d66da5bd097cb9c2`** |
| Frozen candidate tree | `5410763bd0b46dab426bc28cceed0862cefd1d25` |
| Main comparison SHA/tree | `77dad38ed05e4992a471f86c205a626e96ab81a0` / `386db08da5b612c44089e5772030783464f86ba9` |
| Candidate ref check | `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` returned the frozen SHA; no candidate ref was changed |
| Production edits in this report | **none** |
| Behavioral tests | **NOT RUN** |

This review is against the pinned validation baseline and `main`, not a Round-5 remediation SHA. PR #62 is open/draft at the same candidate SHA. The candidate remains an evidence baseline, not a release approval.

## Mission and method

I performed a narrow, read-only comparison of the frozen candidate against `main`, focused on externally reachable capability/permission surfaces, direct process-execution primitives, and the purpose/callers of newly added production modules. I also checked the candidate's design-only curiosity document for a production implementation. I did **not** perform a complete semantic review of every production diff or run tests.

## Findings

### 1. Candidate production delta is large, but the additions inspected are reliability guards/contracts

**CONFIRMED — observed in code.** Against `main`, the frozen candidate changes **31 `arion/` paths** (**+6,325 / −318 lines**). Six production modules are new relative to `main`:

| module | observed integration | scope reading |
|---|---|---|
| `arion/capabilities/dirfs.py` | descriptor-relative containment helper used by existing filesystem read/write/append paths; not registered as a capability | path/symlink/metadata containment hardening |
| `arion/capabilities/redirects.py` | per-invocation redirect authorizer used by existing `http.get` and the engine | per-hop authorization hardening |
| `arion/intelligence/goal_coverage.py` | called by the existing model planner to reject plans that fail requested-effect/resource coverage | planning/goal-fidelity guard, not a new action |
| `arion/memory/promotion.py` | imported by existing deriver, guidance, lifecycle and reflector paths | evidence-based memory-promotion gate, not a new learner/worker |
| `arion/state/intents.py` | used by existing engine/storage mutation recovery paths | durable intent/recovery contract |
| `arion/state/outcomes.py` | used by existing engine/lifecycle outcome and completion checks | outcome-truth contract |

These are new internal modules and materially increase the candidate's code surface. On the call sites inspected, however, they support the reliability/security findings in Issue #78; I found no new user-facing capability, worker, or autonomous task-initiation path among them. Their correctness and necessity are **not** certified by this scope check.

### 2. No capability/action or default-permission expansion detected

**CONFIRMED — observed-in-code.** A source inventory of capability declarations on both `main` and the frozen candidate produced the identical set of **6 capabilities / 8 actions**:

```text
filesystem.append: append
filesystem.read: list, read
git.log: branches, log
http.get: get
filesystem.search: search
filesystem.write: write
```

`arion/bootstrap.py` and `arion/orchestration/authz.py` are unchanged from `main`; the approval API/authentication and notification wiring checked here are unchanged too. The composition root still configures only `filesystem:read` and `git:read` in the default allowed scopes, with no default URL boundary (so HTTP remains denied unless explicitly configured); write scope is not added. I found no new approval/API route or dynamic capability registration in the inspected surfaces.

### 3. Direct shell/process-execution expansion not reproduced by static scan

**NOT REPRODUCED — static source check only.** An AST scan of **78 production Python files** under `arion/` at the frozen candidate found **0** imports from `subprocess`, calls to `subprocess`/`os.system`/`os.popen`/`eval`/`exec`, or `shell=True` arguments. This is not a proof against indirect/dynamic execution, but no direct shell/process-execution facility was introduced in the scanned production package.

### 4. Scope-adjacent autonomy document is design-only, not a production expansion

**CONFIRMED — observed in documentation.** The candidate adds root-level `CONTINUOUS_LEARNING_DESIGN.md`, whose title mentions “Bounded Autonomous Curiosity” and which contains a future research/experiment track. Its own non-goals explicitly state that there is no operational curiosity behavior, no production autonomy, no new capabilities or widened reach, no self-modification, and no unattended external actions. The AST/source scan found no production curiosity worker or autonomous task-initiation module. Treat this document as **design-only and outside Round 5 remediation scope**; it does not authorize implementing the proposed track.

### 5. Whole-candidate architecture verdict remains limited

**INCONCLUSIVE.** This assignment is deliberately brief. The candidate has a large `arion/orchestration/engine.py` delta (1,813 changed lines in the `main`→candidate comparison); I did not trace every changed execution/retry branch or audit every changed function. The checks above support “no expansion detected in the reviewed surfaces,” not a guarantee that no indirect architectural/autonomy change exists anywhere in the candidate.

## Evidence and reproducibility

Evidence file: `docs/coordination/agent-evidence/agent-17/round5-scope-check-2026-12-06.txt`.

Environment: Linux `6.1.158+ x86_64`, Git `2.39.5`, CPython `3.11.2`. This was a source-control/static inspection; no Arion runtime was launched.

Commands/checks (all completed with exit code 0 unless stated):

- `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` → `5c505a413de867d485a53ad8d66da5bd097cb9c2`.
- `git diff --numstat 77dad38ed05e4992a471f86c205a626e96ab81a0 5c505a413de867d485a53ad8d66da5bd097cb9c2 -- arion` → 31 paths, +6,325/−318.
- `git diff --quiet <main> <candidate> --` the composition root, authorization policy, approval API/authentication, and notification configuration/outbox → unchanged (exit 0 for each checked path).
- `python3 docs/coordination/agent-evidence/agent-17/probe_round5_scope.py > docs/coordination/agent-evidence/agent-17/round5-scope-probe.json` → exit 0; read-only Python AST inventory over Git blobs at both SHAs; identical capability/action mapping above (6 capabilities / 8 actions), 78 candidate Python files, 0 syntax errors, 0 direct shell/process-execution constructs in the scanner's defined set.
- `git show <candidate>:CONTINUOUS_LEARNING_DESIGN.md` lines 77–109 → explicit design-only/non-production boundaries.

**Pytest/full suite:** NOT RUN. Collected / pass / fail / skip / xfail counts: N/A. Exact pytest node IDs: N/A. Positive/negative behavioral controls: NOT RUN; the main-vs-candidate capability inventory is a static comparison control only. This scope result is not CI evidence and is not a release gate verdict.

## Risk, recommendation, integration

- **Risk:** the source inventory shows six new internal modules and a large orchestration delta. Their apparent reliability purpose does not establish that the implementation is correct, minimal, or fully in scope.
- **Recommendation:** keep Round 5 to the listed reliability defects and the minimal agreed fixes owned by Agent 6. Do not implement the curiosity design, add capability/action surfaces, widen default permissions, introduce workers, or add unattended actions. Agent 1 should treat this report as a scope note only; it does not supersede the independent validation or integration review.
- **Integration:** report-only. No candidate/production changes, no branch switching, no test-gate changes, no merge, no deployment, and no release decision. Existing PR #49 remains open and unmerged.

## Limitations and verdict

**Scope verdict: INCONCLUSIVE overall; no production autonomy/capability expansion was detected in the surfaces checked.** The source-level findings above are **observed-in-code**, not reproduced runtime behavior. This is not an Agent 28 release judgment. Candidate CI and all behavioral gates remain **NOT RUN / not established by this assignment**; Issue #78's overall decision remains **HOLD / NOT READY**.
