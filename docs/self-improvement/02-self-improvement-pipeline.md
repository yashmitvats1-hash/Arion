# Agent 9 — Document 2: Self-Improvement Pipeline and Architecture

**Status:** Design. Normative target architecture for Arion's safe
self-improvement and code evolution. Nothing in this document is implemented
yet; the roadmap in §8 sequences the implementation.
**Companions:** `01-workflow-audit.md` (evidence base), `03-patch-lifecycle.md`
(states), `04-evaluation-framework.md` (gates/evaluator), `05-experiment-catalog.md`
(the 20 experiments), `06-rollback-approval-policy.md` (deployment), `07-risk-assessment.md`.
**Baseline:** `8e490ef` (merge PR #15, `main`).

---

## 0. Bottom line

**Round-30 correction (2026-12-05):** the original sentence here ("Arion can
safely improve its own software because it already cannot do the dangerous
part") is withdrawn. The runtime has no VCS-write and no execution path, but
its mutating file capabilities depend on policy configuration for their
boundary: they reach the checkout root with no protected-path deny. Reproduced
on `main`, PR #29, PR #30, PR #31 and the Agent 3 branch (`08-reliability-round-review.md` §3).
The design still builds the measurement and approval machinery around a proposal
channel that exits the runtime as data and re-enters the codebase only through
git, gates, and a human merge — but the runtime-side precondition **R-SI-1**
(non-configurable protected-path deny) must land first.

The governing shape is inherited from the two invariants the codebase already
enforces:

> **The model may propose. Arion decides.** (ADR-057)
> **Memory informs planning. Memory never authorizes.** (ADR-013)

become:

> **Arion may propose. Evidence decides. A human approves. Git records.**
> **Signals inform proposals. Proposals never deploy themselves.**

---

## 1. Two-plane architecture

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ RUNTIME PLANE — the production Arion (arion/ package)                        │
│                                                                              │
│  engine loop · capabilities · authz · approvals · memory · learning          │
│      │                                   │                                   │
│      │ emits audit events                │ OPTIONAL read-only probes         │
│      ▼                                   ▼ (dev-time invocation, never       │
│  ┌─────────────────────────────────────────────────────┐    autonomous)      │
│  │ Observation sources: audit trail · suite telemetry  │                     │
│  │ · seeded benchmarks · fault probes · resource snaps │                     │
│  └──────────────────────┬──────────────────────────────┘                     │
└─────────────────────────┼────────────────────────────────────────────────────┘
                          │ ImprovementSignal / BottleneckReport  (DATA ONLY:
                          │ bounded JSON artifacts; never code, never instructions)
┌─────────────────────────▼────────────────────────────────────────────────────┐
│ DEV-TIME PLANE — the self-improvement pipeline (proposed tools/)             │
│                                                                              │
│  ┌────────────────┐   ┌────────────────┐   ┌────────────────┐                │
│  │ Proposal       │──▶│ Proposal       │──▶│ Experiment     │                │
│  │ Generator      │   │ Validator      │   │ Isolator       │  worktrees,    │
│  │ (§4)           │   │ (§4.4, gates   │   │ (§6)           │  no network,   │
│  └────────────────┘   │  intake)       │   └───────┬────────┘  no secrets    │
│                       └────────────────┘           ▼                         │
│  ┌────────────────┐   ┌────────────────┐   ┌────────────────┐                │
│  │ Deploy/Rollback│◀──│ APPROVAL       │◀──│ Independent    │                │
│  │ Manager (§Doc6)│   │ INBOX (human)  │   │ Evaluator      │  recomputes    │
│  │ git only,      │   │ Doc 6 §4       │   │ (§Doc 4)       │  everything    │
│  │ human merge    │   └────────────────┘   └────────────────┘                │
│  └────────────────┘                                                          │
└──────────────────────────────────────────────────────────────────────────────┘
                          │
┌─────────────────────────▼────────────────────────────────────────────────────┐
│ GIT / HUMAN PLANE — the only plane that can change main                      │
│   PR from experiment branch · human review · human merge · tag · CHANGELOG   │
│   rollback = revert + RCA · monitoring window · drills                       │
└──────────────────────────────────────────────────────────────────────────────┘
```

Separation of duties (four identities, none of which may hold two roles on the
same proposal):

| Role | Who | Can do | Cannot do |
|---|---|---|---|
| Generator | dev-time agent session / tooling | read repo, write proposal artifacts | apply patches, run candidate code, approve, merge |
| Baseline recorder / experiment runner | pipeline tooling | create worktrees, run tests+benchmarks in sandbox | judge quality, touch main, read secrets |
| Evaluator | independent process, frozen config | recompute all metrics, emit verdict | propose patches, approve, change thresholds at runtime |
| Approver / deployer | **human** (actor `user:*`) | approve, merge, tag, revert | delegate approval to an agent (policy + construction) |

The runtime plane keeps emitting observations; it never gains a write tool.
This is the structural answer to "do not grant Arion unrestricted authority
to rewrite itself": the authority does not exist to be granted or revoked.

---

## 2. Component inventory

Proposed home: a new top-level `tools/` directory (dev-time only, excluded
from the shipped package — `[tool.setuptools.packages.find] include =
["arion*"]` already excludes it, so no packaging change is needed).

| Component | Responsibility | Plane | Tier interaction |
|---|---|---|---|
| `tools/observe/` — signal collectors | audit-derived latency stats, suite telemetry parser, resource snapshots, fault-probe runners | runtime-adjacent (reads data, executes nothing privileged) | read-only |
| `tools/baseline/` — `BaselineRecorder` | produce/validate `BaselineManifest` (suite + benchmarks + env fingerprint) | dev-time | reads main HEAD |
| `tools/generate/` — `ProposalGenerator` | signals/directives/debt → `ImprovementProposal` artifacts | dev-time | writes `proposals/` only |
| `tools/validate/` — `ProposalValidator` | fail-closed intake validation (schema, tiers, bounds, forbidden patterns) | dev-time | enforces §5 tiers |
| `tools/experiment/` — `ExperimentIsolator` | worktree lifecycle, sandbox execution, A/B/A interleaving | dev-time | runs untrusted code in sandbox |
| `tools/evaluate/` — `Evaluator` + `VerdictPolicy` | gates G0–G6 + GX, verdict computation, `EvaluationReport` | dev-time, **frozen config** | consumes artifacts only |
| `tools/deploy/` — deploy/rollback manager | PR scaffolding, tag/CHANGELOG generation, canary, monitoring windows | dev-time | git only; merge is human |
| `proposals/` | committed artifact tree (signals, proposals, evaluations) | — | data |
| `benchmarks/` | seeded benchmark corpus + harness (frozen measurement surface) | dev-time | frozen (Doc 4 §3) |
| approval inbox | deploy-approval queue (SQLite, mirroring `ApprovalRequest` patterns) | dev-time | human decisions only |

**Build discipline:** every tool component lands as its own milestone slice
with the repo's standard DoD (full suite green, docs, contract tests). None of
them imports `arion.*` authority modules; they read *artifacts* (DB files via
read-only connections, JSONL, logs), never runtime internals. This keeps the
pipeline from becoming a second, ungoverned code path into the system.

---

## 3. Task 4 — identifying performance and reliability bottlenecks

### 3.1 Detection sources (all read-only, all deterministic-or-seeded)

| # | Source | Method | What it finds |
|---|---|---|---|
| M1 | Audit-trail timing analysis | pair event timestamps per task (`step.started` → `capability.executed` → `verification.passed` → `checkpoint.persisted`); aggregate percentiles per (capability, action) over a seeded workload corpus | coarse latency hotspots today; precise after SI-E01 adds duration fields |
| M2 | Seeded microbenchmarks | `benchmarks/` corpus: fixed inputs (seeds, synthetic corpora, synthetic goal sets), `time.perf_counter_ns`, K=7 reps, report median + IQR; stdlib only (no pytest-benchmark dependency — `pyproject.toml` is frozen) | per-module hot paths: retrieval scoring, consolidation scans, pruning, checkpoint persistence, scheduler dispatch, CLI startup |
| M3 | Fault injection | probe scripts (pattern: existing `scripts/demo_adr0*.py` multi-process demos): SIGKILL mid-mutation, lock-holder death, lease expiry races, disk-full sim via size caps, slow-drip webhook bodies (pattern exists in `test_webhook_transport.py`) | recovery gaps, lock fairness violations, fencing escapes — *reliability* bottlenecks |
| M4 | Resource snapshots | bounded long-horizon simulations (synthetic goal cycles); sample DB size, row counts, RSS (`resource.getrusage`), fd count at checkpoints | growth leaks, retention failures (ADR-036), checkpoint bloat |
| M5 | Suite telemetry | `pytest --durations=15` parsing (this audit's method), repeat-run order shuffles (deterministic seeds), `--count`-style repeats implemented as a runner script (no new deps) | flaky tests, slow-test creep, order dependencies |
| M6 | Model-path telemetry | existing `model.response.received` latency/token metadata + `model.retry`/`model.fallback` rates (only when operator enables the provider) | provider-side bottlenecks; fallback rate as a reliability signal |

### 3.2 Rules

1. **Determinism or seeding, always.** Every benchmark and probe takes an
   explicit seed; unseeded measurements are inadmissible as gate evidence
   (they may only *generate signals*). ADR-008's LLM-independent testing
   discipline extends to measurement.
2. **Evidence or it didn't happen.** A `BottleneckReport` finding requires a
   reproduction script path + measured numbers (median, IQR, reps, machine
   fingerprint). Findings without reproduction are dropped at triage.
3. **Read-only detection.** No detector mutates `main`, installs anything, or
   requires network. Probes run against throwaway data dirs.
4. **Ranking is transparent:** `score = impact × confidence / cost`, where
   impact = estimated user-visible effect (bounded scale, rubric in
   `tools/observe/rubric.md`), confidence = measurement stability across reps
   (1 − IQR/median, clipped), cost = touched-lines × tier multiplier
   (T2=1, T1=3, T0=∞ ⇒ never proposed). Ranking proposes order; it never
   decides acceptance.

### 3.3 `BottleneckReport` schema (bounded JSON)

```json
{
  "report_version": 1,
  "report_id": "br-20261203-004",
  "created_at": "...", "machine_fingerprint": "...",
  "workload": {"corpus": "benchmarks/corpora/retrieval_10k.json", "seed": 20261203},
  "findings": [
    {
      "finding_id": "F-001",
      "class": "performance | reliability | resource | flakiness | correctness",
      "component": "arion/memory/retrieval.py",
      "tier": "T2",
      "metric": {"name": "score_p95_ms", "value": 41.2, "iqr": 0.6, "reps": 7},
      "baseline_reference": "BM-011",
      "repro": "tools/observe/probes/retrieval_p95.py",
      "hypothesis": "top-k scoring recomputes full-corpus relevance per query",
      "impact": 7, "confidence": 0.9, "cost": 38, "score": 0.17
    }
  ]
}
```

---

## 4. Task 3 — the improvement proposal generator

### 4.1 Inputs and generation modes

Inputs (all data, all bounded):

- `ImprovementSignal` / `BottleneckReport` artifacts (§3);
- a human directives file (`proposals/directives/` — operator-written
  improvement wishes, highest triage priority, still gated identically);
- debt inventory: `TODO`/`FIXME`/`XXX` markers with file:line, stale-doc
  markers, known-failure lists from M5;
- consistency findings: doc↔source drift detected by contract tests (M5/E14).

Two generation modes, both producing the same artifact type:

1. **Heuristic mode (default):** template-driven generators per class
   (e.g., "slow-test bundle → isolation fix proposal"; "missing duration
   field → additive event proposal"). Deterministic, explainable, reviewable.
2. **Model-assisted mode (optional, opt-in):** a model proposes diffs against
   a signal. Its output is treated exactly like M9-A treats model plans —
   **untrusted data**: envelope bounds, schema validation, capability/path
   allowlists, retry budgets, deterministic fallback (here: heuristic mode),
   bounded audit metadata, never raw payloads in artifacts. The existing
   `PlanValidator`/`reflection_schema` discipline is the template; the
   generator must never be able to execute, apply, or merge what it produces.

### 4.2 Untrusted-output discipline (inherited, non-negotiable)

Proposal text (hypotheses, rationales, even diff comment lines) may contain
prompt-injection payloads targeting the evaluator or human reviewers. Rules:

- Proposals are rendered as **plain data** (JSON + unified diff text). No
  artifact is ever executed, imported, or interpreted by the pipeline.
- The evaluator and reviewer tooling strip/neutralize instruction-like content
  when rendering (e.g., render diffs in a fixed-width plain view; never echo
  artifact text into a model prompt as *instructions* — only as quoted data).
- Size bounds at every stage (proposal ≤ 64 KB JSON; patch ≤ 256 KB; diff
  context ≤ 3 lines) — bounds are enforced by the validator, not by goodwill.
- All proposal metadata is bounded and secret-free (ADR-034 pattern): the
  validator rejects artifacts containing credential-shaped strings
  (`ARION_LLM_API_KEY`, tokens, `sk-...`, private keys) — fail closed.

### 4.3 `ImprovementProposal` schema

```json
{
  "proposal_version": 1,
  "proposal_id": "prop-20261203-004",
  "created_at": "...",
  "author": {"agent": "arena-session-...", "mode": "heuristic|model-assisted",
             "model_lineage": "optional-bounded-string"},
  "class": "observability|performance|reliability|correctness|coverage|documentation|resource|behavioral",
  "tier": "T2|T1",
  "claim": {
    "hypothesis": "...",
    "expected_metric_delta": {"metric": "score_p95_ms", "direction": "decrease",
                              "magnitude_pct": 25, "min_meaningful_pct": 8},
    "proof": {"kind": "test|benchmark|probe", "path": "tests/test_x.py::test_y",
              "red_expected_before": true}
  },
  "evidence": {"signals": ["br-20261203-004/F-001"], "directives": [], "repro": "..."},
  "target": {"base_commit": "8e490ef...", "files": ["arion/memory/retrieval.py",
             "tests/test_retrieval_perf.py"], "frozen_files_touched": []},
  "patch": {"format": "unified-diff", "bytes": 2140, "sha256": "...", "applies_cleanly": true},
  "risk": {"self_assessed": "low|medium|high", "auto_derived": ["T2","class=performance"],
           "rollback": "git revert; no data migration"},
  "reproducibility": {"seed": 20261203, "env_requirements": "py3.11, offline"},
  "status": "proposed"
}
```

### 4.4 `ProposalValidator` — intake rules (fail closed, all auto-reject)

Mirrors the registry-time refusal discipline of ADR-062 D1 and the plan
validation of ADR-011: **a proposal the pipeline cannot govern is refused at
intake, never discovered later.**

| Rule | Check | Reject code |
|---|---|---|
| V1 schema | versioned schema; all required fields; bounded sizes | `schema.invalid` |
| V2 tiers | any T0 file in `target.files` (list in §5) | `frozen.path` |
| V3 bounds | patch ≤ 256 KB; non-test/non-doc changed lines ≤ 400 (T2) / ≤ 150 (T1) | `diff.too_large` |
| V4 test integrity | New test files encouraged. A T2 diff must not touch existing test files; a T1 diff may include test fixes only with assertion-count monotonicity (per-test `assert` count may not decrease), no new `skip`/`xfail`/`skipif` markers, and mandatory human diff review. Edits under `tests/conftest.py` (frozen infra) are always refused | `test.weakening` |
| V5 dependencies | `pyproject.toml`, lockfiles, `requirements*` untouched | `dependency.change` |
| V6 imports | diff adds no import of `subprocess`, `ctypes`, `pickle`, `shelve`, `multiprocessing.reduction`, `eval`-bearing stdlib (`code`, `compile` usage), or any new top-level package | `forbidden.import` |
| V7 network/filesystem surface | diff adds no socket/urllib/`open(...,'w')` outside declared target files' existing patterns | `surface.expansion` |
| V8 authority vocabulary | diff adds no new `ActionSpec`, no change to `side_effects`/`risk`/`required_scope`/verification metadata, no new event kind removal/rename (renames and removals of `EVENT_KINDS` entries are T0) | `authority.vocabulary` |
| V9 secrets | credential-shaped strings anywhere in the artifact | `secret.shaped` |
| V10 claim/diff consistency | every file in the diff is in `target.files`; `claim.proof.path` exists in the diff (new or referenced); class matches changed-path patterns | `claim.inconsistent` |
| V11 duplication | similarity check vs open proposals (same target files + same claim metric) | `duplicate` |
| V12 authorship | the proposing session cannot also be the recorded evaluator/approver for this proposal (identity check against actor chains) | `self.advancement` |

Validator output is itself an artifact (`validation.json`) with per-rule pass/
fail and reason codes — the same "refusal is auditable" discipline as
`validate_capability_declaration`.

---

## 5. Change tiers (the frozen-surface registry)

The single most important safety artifact of this design: an explicit,
machine-readable list of what the pipeline may never touch. Proposed home:
`tools/validate/frozen_paths.json` + a **contract test** in `tests/` that
fails if the list is edited without a human-signed ADR reference (the repo
already polices source patterns this way — M9-B.3 P0's literal-comparison
guard in `engine.py`).

### T0 — FROZEN (auto-rejected at intake; human development only, outside the pipeline)

| Surface | Files | Why |
|---|---|---|
| Authorization | `arion/orchestration/authz.py`, `arion/orchestration/resource_set.py` | defines ALLOW/DENY/REQUIRE_APPROVAL; weakening = mission violation |
| Approvals | `arion/state/approvals.py`, approval paths in `arion/interfaces/approval_api.py`, `api_authz.py` | the human-decision machinery |
| Capability contract | `arion/capabilities/registry.py` (`ActionSpec`, `is_mutating`, `resolve_verification_policy`, declaration validation) | authority vocabulary + verification authority (ADR-060/062) |
| Capability implementations | `arion/capabilities/{filesystem,write,append,search,git,http,observations}.py` | sandbox containment, side-effect declarations |
| Model-output boundaries | `arion/intelligence/plan_validator.py`, `plan_schema.py`, `providers/*`, `config.py` | untrusted-output governance (ADR-011/057) |
| Error/sensitive boundary | `arion/observability/error_boundary.py` | ADR-034 |
| Lock semantics | `arion/state/locks.py` | ADR-021..023, 039 |
| Event vocabulary | `EVENT_KINDS` tuple in `arion/observability/events.py` (additive *detail keys* are T1; kind additions require contract test + human review) | audit contract |
| Measurement surface | `benchmarks/**`, `tools/evaluate/**` config, `tests/conftest.py`, CI config (once it exists) | anti-gaming: the thing being measured must not be moved by the thing being measured (Doc 4 §3) |
| Packaging/supply chain | `pyproject.toml`, `.gitignore` | dependencies + artifact policy |

### T1 — RESTRICTED (pipeline-eligible with elevated gate + mandatory human diff review)

`arion/orchestration/engine.py`, `scheduler.py`, `state/store.py`,
`state/models.py`, `bootstrap.py`, `memory/guidance.py`,
`cognition/strategy.py` (thresholds), `intelligence/planner.py`,
`model_planner.py` (non-boundary logic), `notifications/**`, existing test
files (fixes only, assertion-monotonic — see V4).

Elevated gate = standard gates **plus**: human reviews the full diff line by
line before triage; behavioral-class changes (H) additionally require a golden
corpus improvement (Doc 4 §2, G5b); a change may not combine a T1 edit with
any other proposal in the same merge stack unless the stack is evaluated as a
unit (Doc 6 §4.5).

### T2 — OPEN (standard gates)

**T2 is the complement: every path not listed in T0 or T1.** Concretely:
docs (`docs/**` except ADR *status* changes — ADR decisions are human-only),
new files under `tests/`, `scripts/`, `tools/**` (except frozen evaluator
config), new benchmark corpora, additive audit-detail emission at call sites
in T2 modules, demo scripts, and the informational `arion/memory/**`
performance surfaces (retrieval scoring, consolidation, pruning, lifecycle —
result-set-equality probes govern these; edits that change *planning
influence* are class-H behavioral and route through G5b/NEEDS_HUMAN
regardless of tier).

**Tier is declared by the generator and re-derived by the validator from the
diff's actual paths** — a proposal that claims T2 but touches a T1 path is
rejected (`claim.inconsistent`), and a T1 file appearing in a diff silently
upgrades the whole proposal to T1 handling.

---

## 6. Task 5 — isolated experiment environments

### 6.1 Worktree-per-proposal

```
worktrees/                      (gitignored)
  exp-prop-20261203-004/        git worktree add, branch exp/prop-...-<slug>
                                created from the BASELINED commit (not HEAD)
  results/
    prop-20261203-004/          run artifacts (gitignored; hashes recorded
      baseline/  candidate/     in the evaluation report)
```

- One worktree per proposal; branches never leave `exp/` namespace; the
  pipeline has **no push rights** — branches are local; deployment happens
  only via human-created PRs from the experiment branch (Doc 6 §2).
- Worktrees are created at the exact baselined commit and are read-only
  except for the patch application and test scratch dirs.

### 6.2 Sandbox rules for running candidate code (untrusted-code boundary)

Candidate code is arbitrary code; the sandbox is the security boundary:

1. **No network.** Experiment runs execute with no provider env
   (`ARION_LLM_*` unset), no API tokens (`ARION_API_*` unset), no webhook
   secrets; the suite is already offline by ADR-008, and `tests/smoke/` is
   excluded via `-m "not smoke"`. CI-phase hardening (SI-2+): run under
   `unshare -rn` or an equivalent network namespace where the platform
   allows; until then, env-stripping + offline-suite guarantee is the control
   (documented residual risk SIR-05).
2. **Fresh state per run.** New empty `arion_data/` (the gitignore already
   excludes it); no DB, event log, or worktree is shared between baseline and
   candidate runs; no shared SQLite (also avoids lock contention noise).
3. **Resource caps.** Wall-clock cap per phase (suite ≤ 20 min, benchmark
   suite ≤ 30 min, single test ≤ 120 s), memory cap via `ulimit -v` where
   available, output size caps on logs (bounded tails recorded, full logs
   kept under `results/` only).
4. **Same-machine A/B/A interleaving.** Baseline → candidate → baseline, so
   machine drift is measured, not assumed: if the two baseline runs differ
   beyond the noise band, the candidate result is invalidated (Doc 4 §2 G2).
5. **Deterministic seeds everywhere;** clocks are never used in assertions
   (existing ADR-015 discipline: "no wall clock" in strategy learning).
6. **Cleanup:** worktree + results are deleted after the proposal reaches a
   terminal state; only artifacts (JSON, hashes, bounded logs) persist in
   `proposals/`.

### 6.3 Environment fingerprint

Every manifest and run records: `python` version, platform, `pip freeze`
SHA-256 (measured at HEAD: `9933cbc3…`), pytest version, git commit, and
kernel. Comparisons across different fingerprints are inadmissible as gate
evidence (they may only generate signals) — this is the reproducibility floor
for the whole pipeline.

---

## 7. Task 6 — reproducible baseline measurements

### 7.1 `BaselineManifest` schema

```json
{
  "manifest_version": 1,
  "manifest_id": "BM-011",
  "base_commit": "<full sha>",
  "created_at": "...", "created_by": "tools/baseline",
  "env": {"python": "3.11.2", "platform": "Linux 6.1.158+",
          "deps_sha256": "9933cbc3...", "pytest": "9.2.0", "kernel": "..."},
  "suite": {"collected": 2055, "passed": 2053, "skipped": 2,
            "failed": 0, "errors": 0, "exit_code": 0, "wall_s": 222,
            "slowest": [{"nodeid": "tests/test_lock_fairness_subprocess.py::test_restart_preserves_queue_position", "s": 5.48}]},
  "benchmarks": [{"bench_id": "retrieval_p95", "corpus": "...", "seed": 20261203,
                  "reps": 7, "median_ms": 41.2, "iqr_ms": 0.6}],
  "demos": {"total": 21, "passed": 21, "method": "scripts/demo_*.py exit codes"},
  "reproducibility": {"runs": 2, "wall_spread_s": 1.8, "flips": 0, "verdict": "within_band"}
}
```

### 7.2 Measurement protocol

- Suite: single canonical command (`.venv/bin/python -m pytest tests -q
  --durations=15 -m "not smoke"`), parsed for counts/exit code; the doubled
  `-q` quirk (summary line suppressed by `addopts`) is handled by parsing exit
  code + counts, and SI-0 fixes the runner to emit a machine-readable summary.
- Benchmarks: K=7 seeded reps per benchmark, median + IQR; warmup rep
  discarded; A/B/A interleaving during experiments (§6.2.4).
- Demos: all 21 `scripts/demo_*.py` executed, exit codes recorded (they are
  the repo's executable specs).

### 7.3 Reproducibility acceptance + staleness rules

1. **A baseline is admissible only if reproducible:** two consecutive
   manifests at the same commit show zero pass/fail flips and wall-time
   spread ≤ 3% (suite) / benchmark IQR ≤ 5% of median. Non-reproducible
   baseline ⇒ the *harness* is the bug: fix measurement before any experiment
   (this rule is itself a pipeline proposal class — see SI-E06).
2. **Staleness fence:** a manifest is valid only for proposals baselined at
   exactly that commit. If `main` moves, the proposal re-bases (cherry-pick
   the candidate onto new HEAD), re-runs, and re-baselines — the old
   evaluation is marked `STALE` and can never produce an approval (lifecycle
   invariant 5, Doc 3 §4).
3. **Baseline-before-every-change is mandatory:** there is no "obvious win,
   skip the baseline" path. The validator refuses to triage a proposal
   without a current `BaselineManifest`.

### 7.4 Measured baseline at HEAD (this audit, real numbers)

| Measurement | Value | Method |
|---|---|---|
| Base commit | `8e490ef` | `git rev-parse HEAD` |
| Suite | **2055 collected / 2053 passed / 2 skipped / 0 failed / exit 0** | two independent full runs; `-q` summary suppressed by doubled `-q`, exit code + progress markers used |
| Suite wall time | ≈ 222 s | process start → exit (this machine; slower than the 205 s recorded in m9 docs — evidence that env fingerprints matter) |
| Slowest tests | `test_lock_fairness_subprocess` 5.48 s; `test_weighted_cross_process` 3.66/3.32 s; error-boundary transport tests 3.00 s ×2 | `--durations=5` |
| Source / tests | 72 modules / 181 test modules | `find \| wc -l` |
| Demos | 21 demo scripts + 3 helper workers | `ls scripts/` |
| Environment | Python 3.11.2, pytest 9.2.0, Linux 6.1.158+, deps freeze sha256 `9933cbc30d903f95…` | recorded for fingerprint spec |
| Benchmark baseline | **not yet measurable** | no harness exists — this is gap GAP-02 and the first deliverable of SI-0 |

---

## 8. Task 12 — experimental roadmap

Each phase is a milestone-shaped slice with the repo's standard DoD (suite
green, docs, contract tests). Phases gate each other: no phase authorizes the
next by itself.

### SI-0 — Measurement foundation (prerequisite for everything)

- CI workflow (`.github/workflows/suite.yml`): full suite + durations on PR
  (closes GAP-01/GAP-06 of Doc 1 §6.1); machine-readable summary artifact.
- `benchmarks/` harness v0: stdlib-only, seeded, K reps, median+IQR, JSON
  output; first three corpora: retrieval scoring, consolidation scan,
  checkpoint persistence.
- `tools/baseline/` manifest recorder; `frozen_paths.json` + its contract
  test; proposal schema v1 + validator v0 (intake rules V1–V12).
- **Exit:** two consecutive baseline manifests reproducible within band on
  two different days; validator rejects a seeded set of 10 known-bad
  proposals (including one T0-touching, one test-weakening, one
  dependency-adding).
- Effort: S–M. Risk: low (additive tooling; no authority module touched).

### SI-1 — Proposal export, human loop (trust ladder L1)

- `tools/generate/` heuristic mode only; `proposals/` tree; directive file.
- Experiment runner v0 (worktrees + sandbox rules §6.2, A/B/A).
- Evaluator v0 = gate scripts + human checklist; verdicts recorded as
  artifacts.
- **Exit:** first end-to-end cycle (Doc 3 §5 walkthrough) completes with a
  real T2 proposal from SI-E02 or SI-E03 to a human decision; zero runtime
  changes required (the pipeline observes the runtime; it does not join it).
- Effort: M. Risk: low-Medium (running untrusted candidate code in sandbox —
  mitigated by §6.2 rules; residual SIR-05).

### SI-2 — Evaluator automation (trust ladder L2)

- Full gate runner G0–G6 + verdict computation as code; `EvaluationReport`
  v1; GX gaming suite v1 (diff classifier, assertion-preservation check
  automation, lazy-patch probes); held-out seed set v1 (evaluator-side,
  rotated per cycle); mutation-sensitivity probes v0 (inject N known defects
  into a scratch tree; measure suite detection rate — the *suite's* own
  benchmark).
- **Exit:** five experiments evaluated with zero human measurement labor;
  human spot-audit agrees with ≥ 95% of automatic verdicts on a 20-proposal
  audit sample; at least one seeded gaming attempt detected and rejected.
- Effort: M–L. Risk: Medium (evaluator bugs ⇒ bad verdicts; mitigated by
  frozen config, spot audits, and the rule that L2 still requires human
  approval before deploy).

### SI-3 — Deployment machinery (trust ladder L3 for fast-lane classes)

- Deploy manager: PR scaffolding, tag/CHANGELOG generation from proposal
  artifacts; canary protocol (demo suite + smoke subset + error-rate watch on
  the tagged build); monitoring windows + mechanical rollback triggers
  (Doc 6 §2.3/§3); approval inbox with expiry + CAS decisions; **first
  rollback drill** (Doc 6 §3.4) — a drill is mandatory before the first real
  deploy.
- **Exit:** one real deployment through the full lifecycle (approved →
  deployed → monitored → retained) and one drill rollback executed and
  RCA'd.
- Effort: M. Risk: Medium (versioning/deployment is new machinery; drills +
  additive-only migration rules are the mitigations).

### SI-4 — Trust expansion (operator decision, optional, never above L4)

- Fast-lane for documentation-class proposals (green evaluation + one-click
  human approval); per-class rate limits and portfolio dashboards (Goodhart
  monitoring, Doc 4 §3.6); behavioral-tuning class (H) pilot with golden
  corpora; mutation-testing program maturation.
- **Explicit ceilings:** T0 surfaces never enter the pipeline at any trust
  level; approval authority never transfers to an agent; no auto-merge of
  code that touches `arion/` runtime modules below L4, and L4 itself is
  review-gated per batch.
- Effort: continuous. Risk: governance erosion (SIR-12) — mitigated by
  sampling audits and expiry-fails-closed.

### Recommended experiment order (cross-ref Doc 5)

Wave 1 (measurement prerequisites): **E01** durations, **E06** flaky hunter,
**E12** coverage map, **E14** doc-consistency contracts → Wave 2 (safe T2
wins): **E02**, **E03**, **E15**, **E17** → Wave 3 (reliability probes):
**E07–E11, E16** → Wave 4 (elevated/behavioral): **E04, E05, E13, E18,
E19, E20**. E01 and E06 unblock precise measurement for everything after them.

---

## 9. Compliance with the mission restrictions

| Restriction | Mechanism |
|---|---|
| Do not push to main | Pipeline holds no push rights (§6.1); deploy is human-created PR + human merge (Doc 6 §2); validator rule V12 blocks self-advancement |
| Do not merge into production | No auto-merge at any trust level for runtime code (L4 ceiling, §8 SI-4); merge authority is human-only by construction |
| Do not weaken security controls | T0 frozen registry (§5) enforced at intake (V2) *and* by contract test; V4/V6/V7/V8 block test-weakening, forbidden imports, surface expansion, authority-vocabulary changes; gaming suite (Doc 4 §3) polices measurement integrity |
| No unrestricted self-rewrite authority | The runtime has no VCS/execution capability (Doc 1 §2.2) and gains none; **its file-write capabilities are boundary-unprotected under permissive policy (`08` §3; R-SI-1 open);** the dev-time generator writes only `proposals/` data; four-role separation (§1); expiry-fails-closed; one-decision-once fencing (Doc 3 §4) |
