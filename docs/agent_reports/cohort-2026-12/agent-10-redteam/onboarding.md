# Agent 10 — Independent red-team & synthesis challenger — onboarding

- **Role:** Agent 10 — Independent red-team & synthesis challenger (cohort of 10, Issue #81 §4).
- **Provider / session:** Arena.ai Agent Mode. Session branch `arena/160af830-arion` (fixed by the
  session; see §0.1 for the one protocol deviation this forces).
- **Source SHA inspected:** `77dad38ed05e4992a471f86c205a626e96ab81a0` (`main`, committed
  2026-12-04 10:23:37 +0530). Every claim below is pinned to that SHA unless a different ref is
  named explicitly.
- **Report date:** 2026-12-08.
- **Status of my own submission:** report-only, unmerged, no production/test/CI/ADR edits.
- **Evidence directory (role-owned):** `docs/agent_reports/cohort-2026-12/agent-10-redteam/evidence/`.

## 0.1 Protocol deviation (stated, not hidden)

Issue #81 §7 asks each agent to create a uniquely named report branch and open a PR against
`coordination/30-agent-work-orders-2026-12-05`. I verified that base ref exists and is readable
(`f32afa2071c35321d62768f81c99d7ce01073d94`), but this session is restricted to exactly one branch,
`arena/160af830-arion`: I may not create, switch to, or push any other branch. I therefore publish
this report and its evidence on `arena/160af830-arion` under the role-owned path above and open the
PR **against `coordination/30-agent-work-orders-2026-12-05`**. That is the closest compliant
submission available; the coordinator may re-home the files without changing their content.

**Issue-comment permission error (exact).** Issue #81 §7 also requires linking the PR in a comment
on the issue. That write is **not** available to this session: `gh issue comment 81` returns
`Resource not accessible by integration` (PR creation and PR comments do work). The link record and
the exact source/report SHAs are therefore posted as a comment on the PR itself
(https://github.com/yashmitvats1-hash/Arion/pull/88). No one is asked to relay this.

Scope ledger for this submission (all verified with `git status` / `git diff --stat` before
publishing):

| Area | Touched? |
|---|---|
| `arion/**` | No |
| `tests/**` | No |
| `.github/**`, `pyproject.toml` | No |
| `docs/adr/**`, `docs/architecture.md` | No |
| Frozen refs (`candidate/reliability-2026-12-05`, tree `5410763…`) | Not fetched, not moved |
| Other agents' branches/PRs | Not edited |
| Added | `docs/agent_reports/cohort-2026-12/agent-10-redteam/**` only |

## 1. Identity and role

I am Agent 10, the independent red-team and synthesis challenger. The other nine seats produce
inventories and findings; my seat exists to attack their highest-impact conclusions with
counterexamples, to look for false simplifications, hidden dependencies, safety regressions,
conflicting sources of truth, and missing positive controls — and to say **INCONCLUSIVE** when the
evidence does not settle a question.

What I actually have: read access to the repository, a local Python 3.11.2 interpreter with pytest
9.2.0 installed outside the tree, and write access to this session branch. What I do **not** have:
GitHub Actions results (there are none — see F-10.2), the frozen candidate tree in my local clone,
or any authority to write production code, authorize changes, or overrule a domain owner.

Method rule I hold myself to: a finding is only "confirmed" when I can produce an executable
counterexample against a named SHA, with a positive control that shows the same probe can report the
healthy state. Every probe in §12 is re-runnable from the evidence directory.

## 2. Project comprehension

Arion is a Python 3.11 agentic runtime — a "vertical slice" of a persistent personal agent, not a
self-sustaining system. At `77dad38` the real, implemented spine is:

- **Five layers (ADR-001):** interfaces (CLI) → orchestration (`ArionEngine`) → intelligence
  (planner/router, deterministic by default) → capabilities (registry of declared `ActionSpec`s) →
  state (SQLite behind `Storage`).
- **One loop (ADR-004/010):** goal → task → plan → authorize → dispatch → observe → verify →
  checkpoint → complete/recover, with durable revisions, approval queueing, cross-process mutation
  locks, waiters, recovery records and scheduler work records.
- **Declared authority, not plan authority, for safety metadata (ADR-006/009/062):** scope, risk,
  side effects, resource roles and retry semantics come from the capability's `ActionSpec`, never
  from what a plan claims.
- **Cognitive and memory subsystems exist** (`cognition/`, `memory/`): goal plans and versions,
  progress evaluation, strategy selection, world state; episodes, reflections, retrieval, guidance,
  consolidation.

What is explicitly **not** achieved, and must not be implied by any report:

- Verified re-execution safety. The in-tree counterexample harness reproduces a duplicated
  non-retry-safe append across a hard crash on this SHA (§11, F-10.5).
- Truthful terminal state. Twelve confirmed Issue #18 defects (false success on rename, HTTP 500
  completing as success, memory-driven skip completing an unachieved goal, approval payload
  substitution, sandbox escapes) are still live and are *carried as strict xfails*, so the suite is
  green while they are open.
- CI of any kind: there is no `.github/` directory on `main` (§11, F-10.2).
- Trustworthy memory provenance, and any form of self-improvement, autonomy expansion or
  self-modification. Those remain research goals under a feature freeze (#80).
- A recorded decision for in-doubt mutation fencing: **ADR-064 does not exist on `main`** (63 ADRs,
  none numbered 064/070/071/072); it exists only on the integration branch (PR #62 head
  `877ead85…`), and Issue #79 records its wording as narrower than the behavior on the candidate.

## 3. Release and branch comprehension

- **Decision: HOLD / NOT READY** under Issue #79. Not mine to change, and my findings do not change
  it in either direction.
- `main` = `77dad38ed05e4992a471f86c205a626e96ab81a0` (verified locally: `git rev-parse HEAD`).
- Frozen reliability baseline `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2`
  (verified via `git ls-remote --heads origin`); frozen candidate tree
  `5410763bd0b46dab426bc28cceed0862cefd1d25`. These must not be moved, amended or force-pushed; I
  have not fetched or touched them.
- Release evidence status on `main`: commit statuses **0**, check-runs **0**, Actions runs **0**
  (GitHub API, `77dad38`). Any "green" statement about this SHA can only mean *local execution*, and
  per issue #79 must not be called CI.

## 4. Governance comprehension (#79 vs #80)

- **Issue #79** is the reliability gate: replay of verified external effects, HTTP secret/URL
  leakage into durable sinks, task/goal terminal-state truth, memory provenance, harness false
  greens, repeatability, manifest/CI integrity, integration conflicts. Agent 6 is the sole
  production writer; everyone else validates. Release stays HOLD until these close on a verified
  descendant of the frozen baseline.
- **Issue #80 (S1)** is a *scope* freeze, not a code freeze and not a cancellation of #79. S1-A is
  read-only inventory (this document), S1-B is decisions, S1-C would be file-level authorized
  changes, S1-D revalidation on one immutable SHA. #79's reliability work continues in parallel;
  S1 may not start a broad refactor, and no one may call Arion "simplified" from smaller counts.
- Consequence for my seat: my job in S1-A is *not* to produce a competing inventory. It is to attack
  the evidence base that S1-B will rely on, and to refuse to let a simplification recommendation or a
  "fixed" claim stand on a vacuous gate or a mixed-SHA measurement.

## 5. Domain map (pinned to `77dad38`)

My domain is cross-cutting, so the map below is the set of **decision surfaces I attack**, not a
package inventory (Agent 2 owns that; Agent 1 owns the register).

| # | Surface | Exact locations at `77dad38` |
|---|---|---|
| D1 | Retry / replay / "treat as applied" declarations | `arion/capabilities/registry.py:118-121` (`side_effects`/`idempotent`/`retry_safe` defaults), `:396` (`is_mutating`); `arion/orchestration/engine.py:1388` (spec copied into scheduler work), `:4816`, `:4901`, `:4923`, `:4948`, `:4960`, `:4989` (seven reads of the resolved `retry_safe`) |
| D2 | Error/presentation redaction | `arion/observability/error_boundary.py` (`sanitize_error_text`: keyword regexes only), `arion/resource_identifiers.py` (`present_resource`: query/fragment omitted, fingerprint kept), `arion/capabilities/http.py:115`, `:236`, `:243`, `:277` (raw URL embedded in error text) |
| D3 | Durable sink inventory (my scan targets) | `arion/state/store.py` tables (`tasks`, `checkpoints`, `audit_events`, `mutation_recoveries`, `scheduler_work`, `scheduler_events`), `arion/cognition/store.py:642`/`:719` (`goal_plans.plan_summary` = `json.dumps(plan_summary)`), `arion/memory/lifecycle.py:1-10` (documented privacy rule), `reflections` |
| D4 | Evidence machinery (gates I must be able to falsify) | `tests/conftest.py:60-70`, `tests/test_capabilities.py:46-57`, `tests/test_cli_scheduler_watch.py:105-147`, `tests/test_issue18_audit_regressions.py:46`, `scripts/audit_issue18_repro.py`, `scripts/audit_issue18_controls.py` |
| D5 | Cross-SHA coordination facts | no `.github/` on `main`; no `tests/test_ci_reproducibility_contract.py`; no gate manifest anywhere in `main`; 63 ADRs, no `ADR-064` |

**ADRs that apply to my seat and why** (not all 63 — the selection rule is "decisions that are
falsifiable from behavior"):

- ADR-008 (deterministic, LLM-independent testing) and ADR-007 (auditability): my probes must run
  with no model and must read only durable surfaces.
- ADR-010 (execution semantics: at-least-once, retry gating on `retry_safe`): the normative home of
  D1; the omission default contradicts its intent.
- ADR-034 (sensitive error boundary), ADR-037 (resource presentation boundary), ADR-061/062
  (declaration contract and boundary check): the trust boundary D2 must actually enforce.
- ADR-040/041 (task fencing, crash consistency) and ADR-020/021/022/023 (mutation recovery, locks,
  waiting, fairness): the recovery semantics that a replay fix must not weaken.
- ADR-064 (in-doubt mutation fencing): **not on `main`** — any finding that cites it is citing an
  unfrozen branch. This is a provenance fact the cohort must not blur.

**Tests that protect my claims:** `test_capability_declaration_contract.py` (declaration
validation), `test_fingerprint_hardening.py`, `test_event_contracts.py` (sink payload contracts),
`test_issue18_audit_regressions.py` (12 strict xfail gates), `test_capabilities.py` (sandbox
containment), `test_http_engine_path.py`, `test_cli_scheduler_watch.py`, `test_memory_security.py`,
`test_approval_api.py`.

## 6. Risk assessment — three highest-impact risks in my domain

**R1 — The evidence base can be green while the invariant is unenforced (harness integrity).**
*Evidence:* three executable counterexamples on `77dad38` (§11, F-10.1): the symlink-containment
gate is **skipped on every Linux run** because the fixture already created the same path
(`FileExistsError` is an `OSError`); the CLI-watch read-only gate passes with a child that never
starts (returncode 1) because it only asserts "nothing changed"; the strict-xfail gates accept a
*broken probe* as an expected failure. *Why it is #1:* every other agent's "N/N passing" is scoped
by this machinery. *Confidence:* high (reproduced, with controls).

**R2 — The P0 acceptance criterion "zero leaked query/fragment/userinfo in all eight non-execution
sinks" is not achievable by scrubbing error text, because the exact URL value is persisted on the
*success* path too.**
*Evidence:* §11 F-10.3 — an HTTP 200 whose observation is correctly redacted (`?[query omitted]`)
still writes the raw query value and fragment into `tasks.snapshot`, `checkpoints.snapshot` and
`goal_plans.plan_summary`. *Why it matters:* the cohort risks declaring P0 closed on a scanner that
only inspects error columns, or "fixing" it by scrubbing step params, which would break plan
re-adoption and approval fingerprint binding. *Confidence:* high for the observation on `main`;
INCONCLUSIVE for the patch branch (not re-measured).

**R3 — Omission still means "safe", and the fix for it is spread across at least seven read sites.**
*Evidence:* §11 F-10.4 (arm A behaves exactly like arm C: a mutating action that declares nothing is
retried and its effect duplicated, with zero recovery records) plus the grep list in D1. Agent 6's
branch does add an `UNDECLARED` sentinel and a central `retry_ok` (verified: `registry.py:182-216`,
`:594-610`) — a genuine improvement I can confirm — but two residual sites still read the resolved
value (F-10.6). *Confidence:* high for `main`; INCONCLUSIVE for reachability on the patch branch.

## 7. Simplification hypotheses (max 3; evidence, not permission)

**H1 — CONSOLIDATE: one predicate for "may this effect be repeated / is it applied?"**
Two authorities currently answer the same question: `is_mutating(spec)` and seven independent reads
of the resolved `spec.retry_safe` (D1), each with its own consequences (retry, recovery fence,
in-doubt classification, persistence-lost handling). ADR-062 P0 already fixed exactly this class of
defect for `side_effects == "mutating"`. *Callers:* `_execute_attempts`, `_execute_with_retries`
(finally), recovery mirroring, scheduler-work projection. *Tests:* the declaration contract tests
plus every Issue #18 gate. *Safety:* consolidating upward (more conservative) is safe; the risk is
collapsing distinct questions (retry vs replay vs applied) into one, which would weaken
journaling/fencing. *Proof still needed:* a three-column truth table (declared retry-safe, declared
idempotent, mutating) × five actions (retry, journal, fence, in-doubt, record recovery) with a
counterexample per cell. **Not authorized; no code change proposed here.**

**H2 — KEEP (and repair): the gates themselves.**
The symlink, CLI-watch and xfail gates are the right invariants and must not be deleted; three of
them currently cannot fail (F-10.1). *Safety:* repairing them can only increase coverage; a repaired
gate must be proven by injecting the defect and observing a failure. *Proof still needed:* a
defect-injection (mutation) check per repaired gate, plus one run showing the *un*injected version
passes — otherwise "repair" becomes another false green.

**H3 — UNRESOLVED: classify the durable sinks before demanding "zero leakage" in all of them.**
`tasks.snapshot` / `checkpoints.snapshot` / `goal_plans.plan_summary` carry exact identifiers by
design (ADR-037 allows exact values in execution/recovery authority; plan re-adoption and approval
binding need them). `audit_events`, `scheduler_work.error`, `scheduler_events`, `episodic_memories`,
`reflections` are presentation/diagnostic surfaces where exact query values have no operational
purpose. The repo already contradicts itself here: `memory/lifecycle.py:7` states "plan_summary
stores param KEY NAMES only, never values", while `cognition/store.py:642` stores the full step dict
including params. *Decision needed:* an explicit two-column classification signed off by Agent 3/4
and the coordinator before any scanner is accepted as a gate. *Confidence:* high that the ambiguity
is real; no recommendation on which side each sink belongs.

## 8. Boundaries and dependencies

I will not edit `arion/**`, `tests/**`, `.github/**`, `pyproject.toml`, `docs/adr/**`,
`docs/architecture.md`, the frozen refs, or another agent's branch; I will not merge, rebase, deploy
or release. I will not run a live provider, use credentials, or take an external action through
Arion — all probes are offline and synthetic.

Evidence I need from others before I can settle a challenge:

| Need | From |
|---|---|
| Normative retry / in-doubt / "already applied" contract, incl. task-vs-goal completion | Agent 3 |
| Which sinks are authoritative exact-value stores vs derived/presentation; migration rules | Agent 4, Agent 6 |
| The exact patch SHA, allowed file list and intended sink list for each P0 increment | Agent 6 + Agent 1 |
| Which gates are load-bearing in the release manifest, and the repaired-gate proofs | Agent 7, Agent 29, Fresh-06, Agent 27 |
| Independent external postcondition oracles (A16/A17/A08/A10) and their controls | Agent 30, Agent 13 |
| Replay counters with restart windows on a *new* SHA (not path/text matching) | Agent 23, Agent 25, Agent 11 |
| Fresh-03's 41 cases, Agent 18's 11, Agent 22's gates, as ordinary (non-xfail) tests | Fresh-03, Agent 18, Agent 22 |
| Register state so I do not duplicate an open finding | Agent 1 |

Overlap management: Agent 26/Fresh-10 shadow-review *inventories*; Agent 28 judges release; Agent 7
audits tests. I do none of those. I only produce targeted counterexamples to specific claims and
report "no counterexample found" when I fail, which is itself useful evidence.

## 9. Next bounded task (proposal)

**Red-team acceptance pack for #79 P0 — three deliverables, report-only, no production writes.**

1. **Sink-classification scanner with counterexamples.** A scanner that walks every TEXT column of
   the task/cognition/memory databases and reports hits by sink class (exact-authority vs
   presentation), plus the F-10.3 success-path counterexample and an arbitrary-query-name error-path
   counterexample (F-10.3 arms L1/L2). Acceptance: on the frozen baseline it reports the leak; on a
   fixed descendant it reports zero presentation-sink hits *and* still shows the exact value in the
   exact-authority columns (proving the fix redacted rather than deleted the identifier).
2. **Replay counterexample with an external counter.** Two-effect-count scenario across a restart
   window, using a freshly generated unique resource per attempt (never path/text identity), with a
   matched positive control at exactly one effect. Acceptance: control stays at 1; the defect case
   goes 1 → 2; both node IDs and counts recorded per SHA.
3. **Gate-injection self-test.** For five load-bearing gates (symlink, CLI-watch, xfail wrapper,
   declared-retry regression, HTTP redaction gate), inject the corresponding defect (or harness
   breakage) and show each gate fails loudly; then show the clean tree passes. Acceptance: 5/5
   injected defects detected, 0 false failures on the clean tree, exact commands and counts recorded.

Deliverables land in my role-owned evidence namespace as report-only files, linked from my PR, with
the source SHA and report SHA named. I will not start any of this on a moving branch name: the task
must name one immutable SHA per run.

## 10. Self-check

I have **not** modified production code, tests, CI configuration, ADRs, shared architecture
documentation, `pyproject.toml`, the frozen candidate ref or its tree, or any other agent's branch.
All results in this document are **local executions on `77dad38`**, explicitly *not* GitHub Actions
CI (there is no CI on this repository). No network, provider or credential was used; all transports
are synthetic. Evidence files are additive and live only under
`docs/agent_reports/cohort-2026-12/agent-10-redteam/`.

## 11. Addendum — challenges to the current synthesis (evidence-first)

Each finding states **status** (defect reproduced / claim verified) and **confidence**.

**F-10.1 — Three shipped gates cannot fail (harness false green).** *Status: reproduced.*
`tests/test_capabilities.py::test_escape_via_symlink_blocked` skips on Linux because
`tests/conftest.py:68` already created `escape.txt` as a symlink, so the test's own
`symlink_to` raises `FileExistsError` — an `OSError` — and the shipped handler skips with "symlinks
not supported on this platform". Full-suite evidence: `SKIPPED [1] tests/test_capabilities.py:53`.
Control: on a fresh link name the same assertion executes and the capability correctly refuses
(`path escapes sandbox`). `tests/test_cli_scheduler_watch.py::test_watch_follow_is_read_only` passes
with a child that cannot import the module (returncode 1, stderr DEVNULL): the invariant "unchanged"
is satisfied by a dead child. `tests/test_issue18_audit_regressions.py`'s strict xfail records a
*raising harness* identically to a *live defect* (probe: `TypeError` in the probe body → XFAIL;
control: a passing body → XPASS → FAILED). *Confidence: high.*

**F-10.2 — The cohort is mixing SHAs; several referenced artifacts do not exist on `main`.**
*Status: verified.* On `77dad38`: no `.github/` (so 0 check-runs/0 Actions runs is structural
absence, not a failed run), no `tests/test_ci_reproducibility_contract.py`, no gate manifest, no
ADR-064/070/071/072. The "87-gate manifest", the "two manifest rows marked present" finding and
ADR-064 therefore belong to *other* refs and must be pinned there when cited. *Recommendation:*
every finding table gets a mandatory `ref` column; no pooled counts across SHAs. *Confidence: high.*

**F-10.3 — URL leakage is not only an error-path problem.** *Status: reproduced.*
L1 (transport `OSError` carrying the URL): the query value and fragment reach `tasks.snapshot`,
`checkpoints.snapshot`, `audit_events.detail` (×3 rows), `scheduler_work.error`,
`scheduler_events.reason`, `scheduler_events.detail`, `episodic_memories.failures`,
`goal_plans.plan_summary`. L2 (redirect refusal embedding the off-policy target): 7 sink locations,
including `reflections.what_failed`. Both with the arbitrary query name `receipt` — confirming that
keyword regexes (`error_boundary.py`) are the wrong tool. **Control L3 (HTTP 200, redaction correct):
the same raw value still reaches `tasks.snapshot`, `checkpoints.snapshot` (×3) and
`goal_plans.plan_summary`** via `PlanStep.to_dict()` → `record_plan_version` (`engine.py:4019`) →
`cognition/store.py:642`. *Consequence for #79:* the acceptance criterion must classify sinks before
it can be met (see H3). *Confidence: high for `main`.*

**F-10.4 — "Omitted" is indistinguishable from "declared safe" by design.** *Status: reproduced.*
`registry.py:120-121` defaults `idempotent=True`, `retry_safe=True`; three-arm probe: omitted →
2 external invocations, task `completed`, 0 recovery records; declared-unsafe → 1 invocation, task
`failed`, 1 durable recovery record; declared-safe → 2 invocations, 0 recovery records. Omission is
byte-identical to declared-safe in outcome. *Consequence:* a regression test for this defect must
construct a spec that **omits** both fields; a test that passes explicit flags cannot detect the
default. *Confidence: high.*

**F-10.5 — All twelve Issue #18 defects still reproduce on `77dad38`, and the suite is green.**
*Status: reproduced.* `scripts/audit_issue18_repro.py` exit 0, 12/12 `"reproduced": true`, including
F10 crash-append duplicate (`BASEA` → `BASEAA`, 2 append attempts, 0 recovery records, resumed task
`completed`) and F04 (HTTP 500 verifies and the goal completes). `scripts/audit_issue18_controls.py`
exit 0 (hostile inputs rejected — the positive/negative control pair is intact). The full local
suite is green with those same 12 cases as strict xfails. *Consequence:* "suite green" is not release
evidence, and any cohort summary that cites a green suite without this sentence is misleading.
*Confidence: high.*

**F-10.6 — Partial adoption risk in the proposed retry patch (PR #62 head `877ead85…`).**
*Correction (S1-A, `s1a-red-team-report.md` §8 / N-09): the `UNDECLARED` sentinel,
`*_declared` flags, bool validation and the crash journal are already present in the frozen
candidate `5c505a4`; crediting them to PR #62 double-counts frozen-baseline work. What PR #62
adds is `is_declared_retry_safe()` plus the centralized `retry_ok`.*
*Status: INCONCLUSIVE.* I verified the improvement: `registry.py` at that ref uses an `UNDECLARED`
sentinel with `retry_safe_declared`/`idempotent_declared`, and `is_declared_retry_safe()` requires
both to be explicitly `True`; `engine.py` centralizes the decision as
`retry_ok = spec.retry_safe if not mutating else is_declared_retry_safe(spec)` and journals before
dispatch on that basis. Two sites still read the *resolved* value:
`_replay_unsafe_unfinished` (`getattr(spec, "retry_safe", False)` → `continue`, i.e. "declared
contract") and the mutation-persistence-lost path (`if not getattr(spec, "retry_safe", False)` →
records recovery). It is the same "one decision, two predicates" class that ADR-062 P0 closed for
`side_effects == "mutating"`. Whether an undeclared mutation can escape the journal fence through
those two paths is *not* demonstrated — it needs a crash-window counterexample on that exact SHA,
which is why I mark it INCONCLUSIVE rather than a defect. *Confidence: high that the sites exist;
low that they are exploitable.*

**F-10.7 — Evidence proportionality (challenge to a synthesis claim, not a defect).**
At the same head, PR #62 carries a large change surface (≈1.7k added lines in
`orchestration/engine.py`, new `state/intents.py`, `state/outcomes.py`, `memory/promotion.py`,
`intelligence/goal_coverage.py`, `capabilities/dirfs.py`, plus ADR-064). "17/17 focused tests pass"
cannot stand as the acceptance basis for that surface. Per #79 §4 (morning protocol), the branch
name, parent SHA, HEAD, tree and **allowed file list** must be published before validation, and each
P0 increment should get its own measured SHA. *Confidence: high (from the PR file list returned by
the API).*

## 12. What I did not verify (INCONCLUSIVE by omission)

- Agent 21's 108-item terminal-state matrix, Fresh-08's memory findings, Agent 30's A16/A17/A08/A10
  oracles — I re-derived none of them in this submission; they remain unverified claims from my
  seat, not accepted findings.
- **Repeatability:** the two full local suite runs I made on `77dad38` are identical in shape and
  both green — 2077 collected, 2063 passed, 2 skipped, 12 xfailed, 0 failed, exit 0 (202.20 s on
  run 2). The documented timing flake
  (`test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`) did not
  reproduce in either run. Two runs cannot close a 1-in-3 flake; no conclusion.
- Anything about `candidate/reliability-2026-12-05` (`5c505a4`): not present in my clone, not
  fetched, not measured. I do not claim any behavior for the frozen baseline.

## 13. Environment and exact commands (all local, not CI)

```
Host: Linux x86_64 container; Python 3.11.2; pytest 9.2.0 (installed outside the tree, no repo change)
Source: /home/user/Arion @ 77dad38ed05e4992a471f86c205a626e96ab81a0, working tree clean at run time
Env: no ARION_* variables set; no network; no provider credentials; synthetic transports only

# full suite (twice)
PYTHONPATH=. python -m pytest -p no:cacheprovider -q --junit-xml=/tmp/junit-main.xml

# shipped audit harness (source-attested counterexamples + negative controls)
PYTHONPATH=. python scripts/audit_issue18_repro.py
PYTHONPATH=. python scripts/audit_issue18_controls.py

# my probes
PYTHONPATH=. python docs/agent_reports/cohort-2026-12/agent-10-redteam/evidence/probe_retry_declaration_default.py
PYTHONPATH=. python docs/agent_reports/cohort-2026-12/agent-10-redteam/evidence/probe_http_error_leak.py
PYTHONPATH=. python docs/agent_reports/cohort-2026-12/agent-10-redteam/evidence/probe_harness_vacuity.py
PYTHONPATH=. python -m pytest -q -rxX docs/agent_reports/cohort-2026-12/agent-10-redteam/evidence/test_xfail_absorption.py
```

Recorded outputs (all additive, role-owned):

| File | What it records |
|---|---|
| `evidence/full-suite-77dad38.txt` | both full-suite runs: counts, skips, the 12 xfails, repeatability note |
| `evidence/ci-status-77dad38.txt` | GitHub API facts (0 check-runs / 0 statuses / 0 runs), absent `.github/`, absent manifest/`ADR-064`, ref SHAs, structural counts |
| `evidence/probe_retry_declaration_default.py` + `.out.json` | F-10.4 three-arm retry/omission probe and `ActionSpec` defaults |
| `evidence/probe_http_error_leak.py` + `.out.json` | F-10.3: L1 transport leak, L2 redirect-refusal leak, L3 success-path control, per-sink hit list with samples |
| `evidence/probe_harness_vacuity.py` + `.out.json` | F-10.1: symlink false skip + CLI-watch vacuity, with controls |
| `evidence/test_xfail_absorption.py` + `.out.txt` | F-10.1: strict xfail absorbs a broken probe (XFAIL) while a passing body XPASS-fails |
| `evidence/issue18_repro_on_77dad38.out.json` | F-10.5: all 12 Issue #18 defects reproduce on this SHA |
| `evidence/issue18_controls_on_77dad38.out.txt` | the paired hostile-input negative controls (all rejected) |
