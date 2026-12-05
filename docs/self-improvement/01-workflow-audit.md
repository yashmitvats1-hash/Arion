# Agent 9 — Document 1: Audit of Existing Code-Update and Development Workflows

**Status:** Read-only audit. No source, test, dependency, or configuration
changes were made to produce this document.
**Scope:** Every path by which Arion (runtime or its development workflow) can
change code, state, or behavior today; the measurement infrastructure that
would govern such changes; and which self-improvement classes are realistic
and measurable at HEAD.
**Baseline:** `8e490ef` (merge PR #15, `main`; M9-B.2 + M9-B.3 P0 landed).
**Method:** every claim below is traced to a file (and line region where
useful), not assumed. Reproduction commands are inline.

---

## 1. Audit method

Traced surfaces:

| Surface | Evidence |
|---|---|
| Capability vocabulary and declarations | `arion/capabilities/*.py` (7 modules), `registry.py` (`ActionSpec`, `is_mutating`, `resolve_verification_policy`) |
| Composition root / default policy | `arion/bootstrap.py` (`build_engine`, default `ResourcePolicy`) |
| Authorization | `arion/orchestration/authz.py` (`Actor`, `PermissionPolicy`, `ResourcePolicy`, boundaries) |
| Approval machinery | `arion/state/approvals.py`, `arion/interfaces/approval_api.py`, `cli.py` (`approvals`, `goals approve/deny`) |
| Persistence, fencing, rollback of state | `arion/state/store.py`, `state/models.py`, ADR-036/038/040/044 |
| Observability | `arion/observability/events.py` (`EVENT_KINDS`, `AuditEvent`, sinks), `error_boundary.py` |
| Learning channels | `arion/memory/*` (ADR-012/013), `arion/cognition/strategy.py` (ADR-015) |
| Model path | `arion/intelligence/*` (ADR-057), `bootstrap.py` env-driven wiring |
| Development workflow | git history, `docs/` conventions, `scripts/`, `tests/`, `pyproject.toml`, absence of `.github/` |

Commands used (all offline):

```bash
find arion -name '*.py' | wc -l            # 72 source modules
find tests -name 'test_*.py' | wc -l       # 181 test modules (184 at Round-3 re-check, main 77dad38)
ls scripts/demo_*.py | wc -l               # 21 demo scripts (+3 helper workers)
grep -n "duration\|latency\|elapsed" arion/observability/events.py   # no matches
ls .github 2>/dev/null                     # absent -> no CI
git tag | wc -l                            # 0
git log --oneline | wc -l                  # 1 (squashed history)
```

---

## 2. Runtime modification paths — what Arion can change today

### 2.1 Capability inventory (verified against `bootstrap.py`)

| Capability | Actions | `side_effects` | Risk | Default policy outcome | Evidence |
|---|---|---|---|---|---|
| `filesystem.read` | `read`, `list` | `read_only` | low | **ALLOW** (scope `filesystem:read` in `allowed_scopes`) | `capabilities/filesystem.py` |
| `git.log` | `log`, `branches` | `read_only` | low | **ALLOW** (scope `git:read`) | `capabilities/git.py` — parses `.git` metadata, "NO shell execution" |
| `filesystem.write` | `write` | `mutating` | high | **DENY** (scope `filesystem:write` NOT in `allowed_scopes`) | `capabilities/write.py`, `bootstrap.py` default `ResourcePolicy(allowed_scopes={"filesystem:read", "git:read"}, ...)` |
| `filesystem.append` | `append` | `mutating` | high | **DENY** (same reason) | `capabilities/append.py` |
| `filesystem.search` | `search` | `read_only` | low | ALLOW under read scope; declared per ADR-062 contract | `capabilities/search.py` |
| `http.get` | `get` | `read_only` | medium | **DENY** (no `url` boundary configured — fail closed) | `capabilities/http.py`, `bootstrap.py` comment |

Default policy (verbatim from `bootstrap.py`):

```python
policy = ResourcePolicy(
    allowed_scopes={"filesystem:read", "git:read"},
    boundaries={"filesystem:path": RelativePathBoundary()},
)
```

### 2.2 Conclusions about runtime code-update paths

1. **There is no runtime code-write path.** The only mutating capability
   (`filesystem.write`/`append`) is sandbox-confined (symlink-safe,
   traversal-safe, `_resolve_inside`), size-capped (1 MB), non-retry-safe,
   irreversible-flagged, and **denied by the default policy**. Even when an
   operator enables it, the sandbox root is the data root (`arion_data/`
   conventions), not a code-deployment surface.
2. **There is no runtime VCS-write path.** `git.log` reads reflog/refs
   directly; there is no `commit`, `branch`, `checkout`, `push`, or shell.
   Arion cannot create a branch, apply a patch, or run a test through any
   capability.
3. **There is no runtime execution path.** No `subprocess`, `eval`, shell, or
   interpreter capability exists anywhere in `arion/`. Test execution, builds,
   and benchmarking are impossible from inside the runtime — by design
   (architecture.md: "unrestricted shell" is a listed non-goal).
4. **Therefore: self-improvement must be a dev-time pipeline, not a runtime
   capability.** Arion's runtime can *observe and propose* (data artifacts);
   *application* of any change necessarily happens outside the runtime, in
   git, by a human-mediated workflow. This is the single most important
   architectural fact for the whole mission and it is already load-bearing in
   the codebase.

### 2.3 The runtime self-modification channel that DOES exist: learning

Arion already improves itself — without touching code:

| Channel | Mechanism | Governance | Evidence |
|---|---|---|---|
| Episodic memory | `build_episode_from_task` — structured summaries of completed tasks | Informational only; bounded fields | `memory/lifecycle.py`, ADR-012 |
| Reflection | `DeterministicReflector` / `ModelReflector` → `Reflection` rows | **Strict schema validation before storage; authority-bearing fields rejected** (`scope`, `policy`, `approve`, ... raise `ReflectionValidationError`) | `memory/reflection_schema.py`, ADR-013 |
| Consolidation + guidance | Episodes → `MemoryGuidance` (avoid/recommend entries) influencing *planning* | "Memory informs planning. Memory never authorizes execution." | ADR-013 |
| Strategy learning | `StrategySelector` post-rule preference layer over durable outcome history (success preference, escalation after ≥2 non-successes) | Deterministic, bounded (last 20 rows), validated fail-closed rows (`_validate_outcome_row`), never overrides non-direct base rules | `cognition/strategy.py`, ADR-015 addendum |
| Beliefs / world state | `DeterministicBeliefDeriver`, `WorldStateMonitor` (versioned facts) | Derived, provenance-carrying, informational | `cognition/deriver.py`, `world_state.py`, ADR-014/015 |

**Key precedent:** this channel already implements the exact governance shape
the code-evolution mission needs — *a proposal path (reflection/strategy
preference) that is schema-validated, bounded, provenance-carrying, never
authoritative, and falls back to deterministic behavior on failure*
(`ModelReflector` → `DeterministicReflector` on any validation failure).
The self-improvement pipeline (Document 2) deliberately mirrors it one level
up: for code instead of memory.

---

## 3. Approval, verification and fencing machinery (reusable assets)

The codebase already contains a production-grade *proposal → gate → decision*
machine for runtime actions. The self-improvement pipeline should reuse its
**patterns** (not its code paths):

| Asset | Property | Reuse for self-improvement |
|---|---|---|
| `ApprovalRequest` lifecycle | `PENDING → APPROVED \| DENIED \| EXPIRED`; durable, restart-safe; one request per (task, step, authz fingerprint) | Deployment-approval lifecycle for patches (Document 6) |
| Approval expiry (ADR-019) | Stale PENDING requests become `EXPIRED`, cannot be resolved, auditable | Stale proposals/needs-human items expire → fail closed, never auto-approve |
| Atomic decisions (ADR-038) | Decision commit is CAS against task state; no double-resolve | One verdict/decision per proposal; no re-adjudication after terminal state |
| Compatibility fencing (ADR-044) | Decisions fenced to the exact artifact version they were made against | A deploy approval is bound to (proposal_id, base_commit, patch hash, evaluation-report hash); any drift invalidates it |
| Registry-authoritative verification (ADR-060 D4/D5) | For mutations, the registry's declared verification outranks what a plan proposed; unknown/missing policy on a mutation fails closed | Evaluator-declared gates outrank proposer-claimed metrics; missing proof test ⇒ reject |
| Revision CAS + terminal fencing (ADR-040, ADR-048..056) | Monotonic revisions; terminal states cannot be resurrected; plan-version authority | Proposal state machine cannot regress; deployed/rolled-back states are terminal |
| Mutation locks + recovery registry (ADR-020/021) | Coordination and crash recovery for mutations | Experiment-runner coordination pattern (one experiment per worktree; no shared mutable state) |
| Audit vocabulary (108 event kinds, `EVENT_KINDS`) | Every meaningful transition emitted; SQLite required sink + JSONL mirror | Pipeline events appended to the same observability discipline (additive kinds only) |
| Sensitive error boundary (ADR-034) | Sanitized errors; no secrets/prompts in events or logs | Proposal/evaluation artifacts carry bounded metadata only — never secrets, never raw model payloads |

---

## 4. State-level rollback already exists; code-level does not

- `arion goals rollback <goal_id>` + `diff_plans` + `readopt_plan`: durable
  goal-state rollback and deterministic plan diffing (`cognition/goals.py`,
  CLI `goals rollback`).
- Checkpoints are full task snapshots with bounded retention (ADR-036);
  recovery is fenced (ADR-041/043), at-least-once semantics (ADR-010).
- SQLite schema evolution is **additive-column** style: `PRAGMA table_info`
  existence checks in `store.py` (goals/tasks/approval_requests migration
  regions), `schema_version` column on `scheduler_events`. No destructive
  migration tooling exists.

**Gap:** none of this versions or rolls back *Arion's code*. Deployment is
`git merge`; the only rollback primitive would be `git revert`, and there are
no tags, no CHANGELOG, no release notes, and — measured fact — the repository
history is a **single squashed merge commit** (`git log --oneline | wc -l` →
`1`). Versioned deployment and rollback (Document 6) must therefore start
from zero: introduce tags, changelog, and revert drills as new machinery.

---

## 5. Observability and telemetry: what bottleneck detection can use today

| Signal | Available? | Detail |
|---|---|---|
| Audit events with timestamps | Yes | `AuditEvent(kind, ts, task_id, step_id, actor, success, detail)`; 108 kinds covering planning, authorization, execution, verification, locks, recovery, scheduler, memory, model path |
| Explicit per-step durations | **No** | `grep -n "duration\|latency\|elapsed" arion/observability/events.py` → no matches. Latency is only *derivable* from event-timestamp pairs (coarse; `ts` granularity is wall clock) |
| Model-path telemetry | Yes | `model.response.received` carries provider/model/latency/token metadata (M9-A); `model.retry`, `model.fallback` bounded |
| Scheduler telemetry | Yes | ADR-028: `scheduler.heartbeat`, `work.queued/claimed/claim_denied`, status CLI |
| Failure taxonomy | Partial | Typed error categories exist per layer (`PlanningError` categories, `CapabilityError`, `ApprovalError`, ...); step failures land in `task.failed` / `step.skipped` details |
| Resource snapshots (DB size, RSS, fd count) | **No** | No instrumentation; would be new (additive, dev-time or probe-script scope) |
| Test-suite telemetry | Manual | `pytest --durations=N` works (used in this audit); no CI recording it (see §6) |

**Consequence:** the first measurable self-improvement experiments must
either (a) work from derivable timestamps and externally-measured wall time,
or (b) land an *additive observability* change first (experiment SI-E01).
Both are cheap; (b) is the durable fix.

---

## 6. The development workflow as it actually runs

Measured/observed facts about how changes reach `main` today:

1. **Branch-per-agent-session:** `arena/<session-slug>` branches; merges land
   via PR (history: "Merge pull request #15 from ...").
2. **Suite-green discipline:** milestone documents record exact suite numbers
   at baseline and at HEAD (e.g., m9 proposal: "1955 collected, 1953 passed,
   2 skipped, 0 failed, exit 0"; m9b.2: "2042/2040 passed/2 skipped/0
   failed"). Definition-of-Done checklists require "full suite at HEAD green".
3. **Evidence culture:** audits re-measure rather than trust prior claims —
   M9-B.2 exists *because* a completion note's claim ("Full suite: PASS")
   was false at the merge base (ADR-062 Context documents 16 failures of
   1979 traced to one line). This culture is the single best defense the
   project has against benchmark gaming: claims are re-verified.
4. **ADR + completion-report conventions:** decisions recorded in
   `docs/adr/` (Status/Deciders/Baseline/Context/Decision/Consequences);
   milestones closed with completion notes; design-only artifacts explicitly
   labeled "DESIGN ONLY / no source change accompanies this note" (m9b.3).
5. **Source-level contract tests:** the M9-B.3 P0 work added a test that
   fails on *any* literal `side_effects` comparison in `engine.py` — tests
   that police source patterns, not just behavior. This pattern generalizes
   directly to pipeline enforcement (Document 4, gate GX).
6. **No CI:** `.github/` absent. Suite runs are local/manual; numbers are
   transcribed into docs. No automated regression gate exists between a
   change and `main` other than human review of a PR.
7. **No dependency policy:** `pyproject.toml` has zero runtime dependencies
   and one dev dependency (`pytest`). Nothing prevents a future change from
   adding any (no review gate, no lockfile beyond what pip resolves).
8. **No versioning machinery:** version pinned at `0.1.0` since inception; no
   tags; no CHANGELOG; no release process.
9. **Demos as executable specs:** 21 `scripts/demo_*.py` (offline,
   deterministic) + 3 helper workers; ADR completion notes cite "23/23
   demos" style results. These are natural golden-path behavioral tests.
10. **Docs-as-baseline:** `docs/` carries measured tables (m9b.2 §1 "Measured
    baseline state") with reproduction commands inlined.

### 6.1 Gap analysis — what a safe self-improvement pipeline needs that does not exist

| # | Gap | Severity for this mission | Where addressed |
|---|---|---|---|
| GAP-01 | No CI / automated regression gate | High — evaluator gates need a runner | Doc 2 §8 SI-0 |
| GAP-02 | No benchmark harness, no baseline manifests | High — "reproducible baseline" is a mission requirement | Doc 2 §7 |
| GAP-03 | No per-step duration telemetry | Medium — bottleneck detection is coarse | Doc 5 SI-E01 |
| GAP-04 | No frozen-path / protected-surface registry | High — nothing today distinguishes authority files from refactors | Doc 2 §5 |
| GAP-05 | No proposal artifact format or validator | High — proposals would be free-form | Doc 2 §4 |
| GAP-06 | No experiment isolation convention (worktrees, no-network, fresh data dirs) | Medium — ad-hoc today | Doc 2 §6 |
| GAP-07 | No versioning/tagging/CHANGELOG/rollback drills | Medium-High — deployment story missing | Doc 6 |
| GAP-08 | No gaming-detection defenses (held-out benchmarks, assertion-preservation checks) | High — the mission's core threat | Doc 4 §3 |
| GAP-09 | History is squashed to one commit; tags absent | Low-Medium — affects revert-based rollback ergonomics only going forward | Doc 6 §1 |
| GAP-10 | Dependency additions unguarded | Medium — supply-chain surface | Doc 2 §4 (validator rule), Doc 6 §4 |

---

## 7. Task 2 — which self-improvements are realistic and measurable at HEAD

Classification criteria: **measurable** = a deterministic, repeatable
measurement exists or can be built with stdlib-only tooling (ADR-008
discipline: tests are LLM-independent; the same applies to measurement);
**realistic** = achievable within the existing architecture without new
authority, new dependencies, or production telemetry Arion does not have.

### 7.1 Realistic and measurable classes (pipeline-eligible)

| Class | Description | Measurement | Risk tier | Verdict |
|---|---|---|---|---|
| A. Observability additions | Additive event *detail* fields (e.g., step durations); new event *kinds* only via human-reviewed contract test (Doc 2 §5, T0 vocabulary) | Schema-contract test: old readers unaffected; new fields present; vocabulary additive-only | T2/T1 | **Eligible; do first** (unlocks B-class precision and M1 detection) |
| B. Performance of non-authority modules | Retrieval scoring, consolidation scans, pruning, CLI startup, checkpoint persistence | Seeded microbenchmarks (fixed reps, median+IQR), A/B/A interleaving | T2 (T1 for `store.py`/`engine.py`/`scheduler.py`) | **Eligible** |
| C. Reliability hardening | Flaky-test elimination, crash-injection recovery probes, lock-contention bounds | Repeat-run pass rates; fault-injection trial counts; p99 contention latency | T2 probes; T1 fixes | **Eligible** |
| D. Correctness bug fixes | Defects found by adversarial probes | **Red-before/green-after proof test** — the strongest measurable class (evaluator re-runs both sides) | T2/T1; T0 fixes escalate | **Eligible; highest value** |
| E. Test-suite quality | Coverage maps (stdlib `trace`, no new deps), seeded invariant/property tests, doc↔source contract tests | Coverage delta on touched paths; mutation-sensitivity probes (later phase); contract tests pass | T2 (new files only) | **Eligible** |
| F. Documentation consistency | Auto-generated CLI/capability/event references; consistency tests | Generated artifact matches source; consistency test green | T2 | **Eligible** |
| G. Resource efficiency | DB growth per goal-cycle, checkpoint size/retention, memory footprint | Bounded simulation runs + snapshots | T2 probes; T1 for store | **Eligible** |
| H. Behavioral tuning | Strategy thresholds, guidance weights, retrieval relevance gate | Golden scenario corpus (seeded inputs → expected outputs); acceptance only on strict golden improvement | T1 + mandatory human approval | **Eligible with elevated gate** — changes runtime behavior, never authority |

### 7.2 Unrealistic, unauthorized, or out-of-pipeline (explicit non-classes)

| Candidate | Why not |
|---|---|
| Adding/modifying capabilities (the authority vocabulary) | T0 frozen; capability vocabulary expansion is a milestone decision (M9-B pattern), human-designed, human-merged |
| Authorization/policy/approval/lock semantics changes | T0 frozen — "do not weaken security controls" is a mission restriction; these modules define the controls |
| Sandbox boundary / containment changes (`_resolve_inside`, `UrlBoundary`) | T0 frozen |
| Dependency additions or version bumps | `pyproject.toml` frozen for the pipeline; supply-chain changes are human-only with their own review |
| Enabling/configuring the model path (`ARION_LLM_*`) | Configuration of authority-adjacent infrastructure; operator-only (env is already operator-controlled) |
| Self-merge / self-deploy | Mission restriction; also architecturally impossible today (§2.2) and must remain so |
| Improvements requiring production/field telemetry | Arion is a local personal system; no field data exists. All measurement is synthetic-but-seeded |
| Multi-agent orchestration improvements | Depends on infrastructure explicitly listed as "not built yet" |
| Weight/ceiling/reservation policy tuning beyond documented bounds | Scheduler policy is operator-facing; tuning studies are H-class with golden corpora, bounds fixed by ADR-027..031 |

### 7.3 Audit verdict

The repository is *unusually well-prepared* for a governed self-improvement
pipeline, for three reasons: (1) the runtime's default policy grants no code-write
path, so proposals should exit the runtime — **[Round-30 correction: "does not
exist" is withdrawn; the file-write capability exists and its protection is
configuration-only; see `08-reliability-round-review.md` §3]**; (2) the approval/verification/fencing machinery
provides battle-tested governance patterns to mirror; (3) the evidence culture
(re-measure claims, source-level contract tests, suite-green DoD) is exactly
the cultural substrate anti-gaming defenses require. What is missing is
purely *measurement and process infrastructure* (gaps GAP-01–GAP-08), all of which can
be built additively without touching a single authority module.

→ Next: `02-self-improvement-pipeline.md` (architecture, generator,
bottleneck detection, isolation, baselines, roadmap).
