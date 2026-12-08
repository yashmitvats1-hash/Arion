# Fresh-01 — Arion onboarding report

**Onboarding issue:** [#64](https://github.com/yashmitvats1-hash/Arion/issues/64) · **Report type:** report-only, read-only onboarding. No production code, shared test, workflow, ADR or other agent's file was modified.

**Fresh-Agent ID:** `Fresh-01` — derived, not assigned. Issue #64 says identifiers are `Fresh-01`…`Fresh-12` but publishes no mapping from a session to an ID. I was addressed as "Agent 1" in the assignment, `Fresh-01` was unclaimed at a full collision scan of every remote branch (§1.4), and I claim only an unclaimed ID. If the coordinator intended a different number, rename the two paths; the content does not depend on the number. See §7.1 for the collision risk with the *existing* `Agent 1` (integration lead) role.

**Comprehension-question index** (Issue #64 §6): Q1→§2 · Q2→§3.1 · Q3→§3.2 · Q4→§4.1 · Q5→§4.2 · Q6→§4.3 · Q7→§4.4 · Q8→§5 · Q9→§6.1 · Q10→§6.2.

---

## 1. Source snapshot

| Field | Value |
|---|---|
| `main` SHA | `77dad38ed05e4992a471f86c205a626e96ab81a0` — verified live (`git ls-remote origin main`) and local HEAD |
| Coordination branch | `coordination/30-agent-work-orders-2026-12-05` = `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` (two docs-only commits ahead of `main`) |
| PR #62 (Agent 6 candidate publication) | head `5c505a413de867d485a53ad8d66da5bd097cb9c2`, draft, base `coordination/…@a4e3fa4`, 289 changed files |
| Candidate *tip* named inside PR #62 | `8ba63203e23cff5d7526536d614249ae5067d75b` (its second parent), `arion/` tree `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709`, `tests/` tree `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` |
| Canonical base | `d03f4b02d8dc68efe589f5f86d23d4f84091a235` (Appendix E step 1; `arion/` tree identical to PR #30 `97d94d2c`) |
| PR #63 (Agent 1 addendum) | head `15a3dd0f2ea6c25288635bbdee08b47f3f089f09`, draft |
| PRs #57 / #58 / #59 / #38 | `df20a7a4` / `fbf115d3` / `16a0095597e82d124e0eb44505342269396c5737` / `d635a517c8ec38233027859b257fa7b59c26a0f7` |
| `candidate/reliability-2026-12-05` | **does not exist** on `origin` (`git ls-remote` for `candidat*`/`canonical*`/`reliability*` → empty) |
| GitHub Actions | **0 workflows, 0 runs, 0 `.github/` entries in `main`** (API `actions/runs` and `actions/workflows` → `total_count: 0`) |
| Report branch | `arena/e7152d99-arion` (session branch, based on `main@77dad38`; the platform fixes the name, per Issue #64 §5) |
| Report commit | **`d71d42fe21d194f7b37c87608c4a3cf81bddc4d8`** — the commit that first contained this report. Because a file cannot embed the SHA of the commit that contains it, the branch tip is exactly one commit later and differs from `d71d42f` **only in this line**; no published commit was rewritten and no force-push occurred. The exact tip SHA is stated in the PR body and in the Issue #64 / #32 registry comments |
| Environment | CPython 3.11.2, pytest 9.2.0, git 2.39.5, 2 vCPU, Debian container; `pip install -e ".[dev]"` (editable `arion 0.1.0`) |
| CI for this report | **none.** Every number below is a local sandbox measurement. |

### 1.1 Files and links actually read

Repository (`main@77dad38`): `README.md`, `docs/architecture.md` (1770 lines, read in full across four passes), `pyproject.toml`, `.gitignore`, all of `arion/**` by module (targeted reads: `orchestration/engine.py`, `state/models.py`, `state/store.py`, `capabilities/registry.py`, `intelligence/*`, `memory/*`, `cognition/*`, `interfaces/cli.py`), `tests/test_issue18_audit_regressions.py`, `tests/conftest.py`, `tests/test_capabilities.py`, `scripts/audit_issue18_repro.py`, `scripts/audit_issue18_controls.py`, `docs/adr/ADR-001…ADR-063` (titles + the ADRs cited in §3: 001, 004, 005, 006, 009, 010, 040/041, 045–056, 060, 061, 062), `docs/m9b.3-l1-a1-design-note.md`, `docs/agent_reports/ARENA_ISSUE_18_AUDIT.md`.

Coordination branch `a4e3fa4b`: `docs/coordination/30-agent-work-orders-2026-12-05.md` (396 lines, read in full).

Issues: **#64** (onboarding), **#32** (report registry / direct-publication protocol), **#45** (next-round assignments and gates), **#61** (Round 4 candidate and same-SHA validation, read in full), **#44** (Agent 21 terminal-state round 4 — this is where Agent 21's matrix lives; see §7.3).

PRs and their comment threads: **#62** (Agent 6 + Agent 24 + Agent 2 round-5 entries), **#57** (Agent 22), **#58** (Agent 19), **#59** (Agent 29), **#38** (Agent 27), **#63** (Agent 1), plus the open-PR index and the full open-issue list.

Candidate tree `8ba6320` (read-only, local ref only, nothing pushed): `arion/state/models.py`, `arion/state/outcomes.py`, `arion/memory/lifecycle.py`, `arion/orchestration/engine.py` (import/usage sites), `tests/test_issue18_audit_regressions.py`, `tests/test_f10_child_import_attestation.py` (presence), file inventory.

### 1.2 What I ran (pin, command, result)

All commands from `/home/user/Arion` at `77dad38`, working tree clean apart from my two new untracked report/evidence directories.

| # | Command | Result |
|---|---|---|
| 1 | `.venv/bin/python -m pytest -p no:cacheprovider -o addopts="" -q -rxX tests` | **2063 passed, 2 skipped, 12 xfailed, 0 failed, exit 0** (193.37 s) |
| 2 | `.venv/bin/python -m pytest -o addopts="" -q tests/test_issue18_audit_regressions.py` | 10 passed, 12 xfailed, exit 0 |
| 3 | `env -u PYTHONPATH .venv/bin/python scripts/audit_issue18_repro.py` | 12/12 cases `"reproduced": true`, exit 0; F10 crash child `child_returncode=86`, `after_crash="BASEA"`, `after_restart="BASEAA"` |
| 4 | `.venv/bin/python scripts/audit_issue18_controls.py` | 9 controls, 9 × `"rejected": true`, exit 0 |
| 5 | `grep -rn 'attest\|child_import\|child_tree\|arion\.__file__' scripts/ tests/` | **0 hits** at `main` |
| 6 | foreign-tree control: `PYTHONPATH=<fake> python -c "import arion; …"` | `child_imported=/tmp/…/arion/__init__.py`, `marker=foreign-tree` — a foreign package silently shadows the real one |
| 7 | `pytest -q -rs tests/test_capabilities.py::test_escape_via_symlink_blocked` | **1 skipped**: "symlinks not supported on this platform" although symlinks work here (control: `FileExistsError`) |
| 8 | `grep -n 'def is_mutating' -A4 arion/capabilities/registry.py`; `grep -n 'side_effects ==' arion/orchestration/engine.py` | `is_mutating` counts `"mutating"` **and** `"irreversible"`; **0** literal `side_effects ==` comparisons in `engine.py` |
| 9 | `grep -rn optional arion/ --include=*.py`; `ls arion/state/` | no required/optional *step predicate* in `main` (only unrelated prose); **no `arion/state/outcomes.py`** |
| 10 | `gh api …/actions/runs`, `…/actions/workflows`; `git ls-tree main \| grep .github` | 0 / 0 / 0 — no CI exists |

Reproducer: `docs/coordination/agent-evidence/fresh-agent-01/probes.sh` (read-only; run with `--full` to repeat the suite). Logs: `probes-77dad38-2026-12-06.txt`, `full-suite-77dad38-2026-12-06.txt`, `live-state-2026-12-06.txt`.

### 1.3 Independent checks of *other agents'* claims (candidate tree `8ba6320`, read-only)

Labelled honestly: these are **verifications of reported findings**, not new findings of my own.

| Claim (reporter) | My check | Verdict |
|---|---|---|
| D5: two competing "is this step REQUIRED?" predicates (Agent 21) | `models.py:173-175 task_required_steps` reads **only** `optional`; `outcomes.py:82-93 step_is_required` honours `required` **and** `optional` with an `isinstance` guard; `engine.py:3576`, `models.py:180/212` and `memory/lifecycle.py` (`"required": [s.index … if not getattr(s,"optional",False)]`) all use the first only | **CONFIRMED** for a step declared `required=False`: engine/memory say *required*, `outcomes` says *optional* |
| D6: asymmetric type handling of the twin flags (Agent 21) | `models.py:333` `optional=bool(d.get("optional", False))` vs `:336` `required=(… if isinstance(…, bool) else True)` | **CONFIRMED** — `{"optional": "yes"}` becomes `optional=True` (work leaves the required set, fail-open) while a junk `required` fails closed |
| `outcomes.evaluate_completion` documented as "the authoritative predicate" but unused (Agent 21) | `git grep evaluate_completion` over the whole candidate tree: definition + `__all__` only, **zero** call sites, zero tests | **CONFIRMED** |
| F10 child-import attestation added in `83f42ce` (Agent 6/29) | `tests/test_f10_child_import_attestation.py` present; 9 attestation references in it, 7 in `scripts/audit_issue18_repro.py` | **CONFIRMED present** in the lineage — so PR #62's *body* §3 ("attestation absent") is stale relative to PR #62's *comments* (§7.5) |
| Agent 22 HTTP hardening and Agent 19 F07b are **not** in the candidate (Agent 22: 40/58; Agent 6 §3) | no `test_agent19*` / `test_agent22*` / resource-binding test files in the candidate tree | **CONFIRMED by file inventory** (not by re-running their suites) |
| Empty `UNFIXED_GATES` shows up as a *skip* (Agent 2/6/27) | candidate `tests/test_issue18_audit_regressions.py:75` `UNFIXED_GATES = []` while `test_issue18_desired_invariant` is parametrized over it | **CONFIRMED by reading** — an empty required parameter set is reported as a skip, not a failure |

Not verified by me: the candidate's full-suite count (2787/3/0), Agent 21's 64-probe matrix, Agent 24's 13 open memory gates, Agent 22's 58-gate suite, Agent 30's oracle. I did not run the candidate tree; I only read it. Those remain **third-party local evidence** from my point of view.

### 1.4 Fresh-Agent ID collision scan

`GET /repos/…/contents/docs/coordination/agent-reports?ref=<branch>` for all 49 remote branches: `fresh-agent-02`, `-04`, `-05`, `-06`, `-08`, `-10`, `-11`, `-12` are already claimed on other branches; `-01`, `-03`, `-07`, `-09` are free. Output: `live-state-2026-12-06.txt`.

---

## 2. My understanding of Arion — intent vs implementation (Q1)

**What Arion is trying to become.** A personal agent *runtime*, not a chat product: a system that owns durable goals, plans, asks for permission, executes through typed capabilities, observes and *verifies* external outcomes, remembers structured experience, plans again, and recovers from crashes — with the model as a replaceable advisor rather than the locus of control (`docs/architecture.md`; ADR-001, ADR-004, ADR-005, ADR-011). The stated aim is a dependable agent, i.e. one whose *claims* are checkable, not one that is impressive when it works.

**What is actually implemented (v0.1 vertical slice), measured at `77dad38`:**

- **Loop + state:** `arion/orchestration/engine.py` (5600 lines) implements authorization → execution → verification → checkpoint → recovery over goals/tasks persisted in SQLite (`arion/state/store.py`, 5297 lines; `cognition/store.py`; `memory/store.py`), all in one WAL database file.
- **Capabilities (6 actions in 5 capabilities):** `filesystem.read` (+ list), `filesystem.write`, `filesystem.append`, `filesystem.search`, `git.log` (+ branches), `http.get`. Pure `Path`/socket I/O; **no shell, no subprocess, no dynamic code execution** in the core.
- **Intelligence:** deterministic `Planner`/`Router` (the system runs and is tested with no model), an opt-in `RealModelPlanner` behind `ModelRouter`, strict `PlanSchema` + `PlanValidator`, an OpenAI-compatible provider adapter with injectable transport.
- **Coordinates, not just state:** scheduler/worker registry, weighted fair shares, reservations, per-goal concurrency ceilings, advisory mutation locks with bounded waiting, per-goal run leases, mutation-recovery registry — i.e. a great deal of *coordination* machinery for a single-process product.
- **Memory/cognition:** episodes, reflections, consolidation, retrieval with a relevance gate, beliefs/preferences/environment facts with provenance and supersession, strategy selection — all explicitly **informational**.
- **Interface:** CLI only.
- **Tests:** 2063 passing, 2 skipped, 12 xfailed at `main`; deterministic and offline (fake transports, fake clocks, fake sleepers).

**What is explicitly not there** (and must not be described as implemented): voice, vision, GUI, API surface, vector DB/RAG, browser automation, unrestricted shell, large tool catalogues, multi-agent infrastructure, provider-specific code (`architecture.md` "Not built yet (by decision)"). Also not there *yet* on `main`, and worth stating because other reports discuss them as if they were mainline: any required/optional step semantics, `arion/state/outcomes.py`, a dispatch journal, child-import attestation, and any CI.

**Honest framing.** Arion today is a well-instrumented single-machine agent runtime with a narrow, fail-closed capability set and a large coordination surface. Its distinguishing feature is not autonomy; it is the amount of *verify-before-you-claim* machinery around each step — and, per §4, the places where that machinery still leaks.

---

## 3. Architecture and safety boundaries

### 3.1 The five layers and the loop (Q2)

```
INTERFACES      arion/interfaces/cli.py  (voice/vision/GUI/API: future)
ORCHESTRATION   arion/orchestration/{engine,authz,scheduler,resource_set}.py
INTELLIGENCE    arion/intelligence/{planner,router,plan_schema,plan_validator,
                                    model_planner}.py + providers/
CAPABILITIES    arion/capabilities/{registry,filesystem,write,append,search,git,http}.py
STATE           arion/state/*, arion/cognition/*, arion/memory/*  → SQLite (WAL)
```

`Goal → Task → Plan → Authorization → Capability → Observation → Verification → Checkpoint → Complete / Recover` (ADR-004). Every step resolves the `ActionSpec`, gets a policy decision, executes under that decision, records an observation, verifies it, checkpoints, and only then counts. Task rows are revision-CAS with terminal rows un-resurrectable (ADR-040); checkpoints cannot mint progress (ADR-041/036); plan versions are immutable and monotonically claimed (ADR-050/051); completion and failure are fenced by the plan version the evaluation actually assessed, read inside the same `BEGIN IMMEDIATE` transaction as the goal CAS (ADR-054/055/056). Long-horizon operation adds goal-run leases (ADR-045/052), pause boundaries (ADR-047), and latest-plan coordination authority (ADR-053).

Two things a reader must not flatten: (a) the *loop* is the product; everything else is scaffolding around it; (b) "durable" here means **process-crash durable in SQLite**, not power-loss durable for arbitrary filesystem effects — a distinction Agent 5 has been asked to state explicitly (coordinator comment on PR #62, 10:31Z).

### 3.2 Why the LLM does not own the loop, why authorization is separate, why memory can never grant authority (Q3)

**The model is an advisor with a bounded contract.** `Planner` and `ModelRouter` are protocols; the default implementations are deterministic and the entire suite runs without a model. A model-produced plan must survive `PlanSchema` (versioned, strict) and `PlanValidator`, which rejects unregistered capabilities and malformed steps *before* execution. Reflection output is validated against a schema that forbids authority-bearing keys (`scope`, `permissions`, `actor`, `grant`, `approve`, `authorization`, `capability_registration`, `resource_boundary`). A model that "decides" something therefore produces a *proposal* that the orchestration layer must independently authorize; the loop's transitions (checkpoint, retry, terminality) are owned by code, not by prose. The reason is testability and error containment: if the model owned the loop, every reliability property would be an unbounded statistical claim instead of an invariant.

**Authorization is a separate, single authority.** One `PermissionPolicy` decides `Capability → Action → Resource → Parameters → ALLOW/DENY/REQUIRE_APPROVAL` over `ALLOW/DENY/REQUIRE_APPROVAL`. Scope, risk and side effects come from the capability's declared `ActionSpec`, never from what a plan *claims* (so a plan cannot self-escalate). Resource-sensitive actions fail closed unless a boundary exists for that resource kind, and **every** declared resource role is checked, not just the primary (ADR-061). Approvals bind a fingerprint (capability, action, scope, risk, side effects, resource kind, resource, security-relevant params) and are re-authorized live at resume, so a stale approval is never an authorization. Mutations additionally require the durable mutation lock and, when configured, approval — and the ordering is fixed by construction (authorize → approve → re-authorize → lock → mutate → verify → release). This separation is what makes "the model approved it" or "a previous run allowed it" structurally impossible.

**Memory is data, never authority.** Episodes, reflections, beliefs, retrieved documents and tool outputs flow into *planning context* only. `Memory ≠ Authority` is an explicit, tested invariant: poisoned episodes/reflections/guidance cannot alter a permission decision, create/release/transfer a mutation lock, satisfy an approval, or clear a recovery gate. I find this the single most important design commitment in the codebase, because it is the one that keeps a corruptible substrate (learning) from becoming a privilege channel.

---

## 4. Current status and unresolved blockers

### 4.1 Current engineering priority and why expansion is deferred (Q4)

The priority is exactly one thing: **produce one canonical reliability candidate, validated on one immutable SHA**, and refuse to ship until required work cannot be reported as success, unknown operations cannot be replayed, denials cannot be laundered into permission beliefs, memory cannot manufacture positive guidance, and the gates provably execute (Issues #45, #61, #64 §3). Autonomy expansion — new capabilities, learning loops, self-improvement, M9-B.3's irreversible `filesystem.move`, identity, resource governor, maintenance, collaboration — is deferred because every one of those additions *widens the set of things that can be wrong* while the current set is already unverified. Expanding before the substrate is trustworthy would multiply unverifiable claims; the project's value proposition is verified outcomes, so more surface area now is negative value. This is a sound sequencing decision, and it is the one I would defend independently.

Current release state as published by every lane that has looked at it: **HOLD / NOT READY**.

### 4.2 The unresolved reliability dimensions (Q5)

Status below is what the *published* evidence says; my own independent checks are marked **[verified by me]**.

| Dimension | State | Evidence |
|---|---|---|
| **Truthful completion** | `main` still completes goals whose required read was *skipped*, and lets an unsupported rename complete as a read — F01/F02/F03 are strict-xfail gates at `main` **[verified by me: 12 xfails are exactly F01–F12]** | `tests/test_issue18_audit_regressions.py::…desired_invariant`; Agent 21 |
| **Required / optional semantics** | Doesn't exist at `main` **[verified: no predicate, no `outcomes.py`]**; introduced by the candidate and **currently broken**: two competing predicates + asymmetric `bool()` coercion (D5/D6) **[verified at `8ba6320` by reading `models.py:173-175,333,336`, `outcomes.py:82-93`, `engine.py:3576`, `memory/lifecycle.py`]** | Agent 21 D5/D6, Agent 15, Agent 10 |
| **Goal terminality** | Required failure/denial/unverifiable does **not** reach a durable non-success state on the first call; `task_count` grows 2→6 and the `max_replans` backstop does terminality work that Issue #61 explicitly forbids it to do alone; the `authorization_denied` goal blocker is missing | Agent 21 D1/D2 |
| **Approval binding (F07b)** | Approve destination A, retarget non-primary role B → still honoured (F19-9). Agent 14's F07b pass varies only the *primary* resource of a single-role action, so it cannot see this | Agent 19 |
| **HTTP verification** | HTTP 500 verifies as a successful fetch at `main` (F04 strict xfail) **[verified]**; candidate has not ported the hardening (40/58 ordinary gates per Agent 22) | Agent 22 |
| **Memory integrity** | 13 open gates on the candidate tree `ad5e617d`: retrieval budget evicts the newer verified success and resurrects a stale `avoid`; claims with no supporting provenance are admitted; `_revalidate` returns the unfiltered list on a store error; `superseded_at` is ignored by strategy rules 2 and 4; a failed-episode model reflection becomes a durable "is achievable" procedural belief | Agent 24 |
| **Crash / recovery** | F10 (crash-resume duplicates a non-retry-safe append) is a strict xfail at `main` **[verified: 12/12 repro cases reproduce, child rc 86]**; the harness never attested which tree the child imported **[verified: 0 attestation hits at `main`; a foreign package on `PYTHONPATH` silently shadows the real one]**; the candidate's attestation increment exists but only for F10 + the W0–W9 children | Agents 6, 23, 29 |
| **Harness / false green** | Empty `UNFIXED_GATES` reports as a skip **[verified by reading the candidate]**; one of `main`'s two skips is a **false skip that disables a path-containment security test** (see below); strict xfail absorbs `pytest.fail`, so Agent 29's own first fix would have stayed green | Agents 29, 2, 19 |
| **Security** | F05–F08 (git `.git` symlink containment, write temp-symlink, approval payload, redirect boundary) are strict xfails at `main` **[verified: they are in the xfail list]**; F19-9 is an in-sandbox authorization escape, *not* an escape from the filesystem sandbox | Agents 18, 19 |
| **CI** | **0 workflows, 0 runs, 0 `.github/` entries** **[verified via API and tree]**; the App token also lacks `workflows` write, so a human maintainer action is required. "Local pytest passed" is not CI and I have not called it CI anywhere. | Agent 27 |

**One finding I reproduced myself and want on record** (`main@77dad38`, `scripts/audit_issue18_repro.py:test_escape_via_symlink_blocked`): the `sandbox` fixture in `tests/conftest.py:63-70` *already* creates `<sandbox>/escape.txt` as a symlink, so the test's own `link.symlink_to(outside)` raises `FileExistsError` and is reported as **"symlinks not supported on this platform."** Symlinks work in this environment (control: creating one succeeds; a second on the same path raises `FileExistsError` for a different reason). Consequence: a security regression test has been silently not running. This matches Agent 21's D7 / Agent 19's F19-10, and it is the cleanest example in the repository of why "the suite is green" is not evidence.

**Why the F-gate semantics must flip *with* attestation, not before.** At `main` the gates are *desired-invariant* strict xfails: if a probe silently stops reproducing, the gate XPASSes and pytest reports red — annoying but honest. The candidate flips them to *fixed-invariant* ordinary tests: now a child that fails to import yields `reproduced: false` and the ordinary gate **passes**. So the very act of converting a gate to an ordinary pass creates the false-green path, unless the harness attests the child's tree. That is the technical reason Issue #61 makes Agent 29's SG-01/SG-05 a hard prerequisite rather than a nice-to-have — and it is the kind of ordering constraint I would want enforced mechanically, not by memory.

### 4.3 What HOLD / NOT READY means, and what evidence would lift it (Q6)

HOLD / NOT READY is not "there are some bugs". It is a statement about *evidence state*: no single immutable SHA has yet demonstrated, under independent review and real CI, that the reliability contract holds. It means: don't merge, don't release, don't quote partial results as a verdict, and don't start expanding.

Evidence I would require before any release recommendation (my own list, tighter in places than the published one):

1. **One SHA, and only one.** Published ref `candidate/reliability-2026-12-05` exists and resolves to the reviewed commit; every quoted number names that SHA; no count is pooled across trees (§7.2).
2. **Gate accounting that cannot lie:** every named gate collected *and executed* as an ordinary test with an exact node ID; release mode fails on empty parameter sets, unexpected skips, strict xfails, and `[NOTSET]` IDs; the true skip count explained node by node — including the symlink false skip, fixed rather than tolerated.
3. **Proof of execution** for every subprocess gate: child attests `arion.__file__`, parent compares it to the expected tree, foreign tree fails, intended crash point + exit code + durable external state asserted, positive *and* negative control.
4. **Semantics closed, not just tests green:** one authoritative required-step predicate used by engine, evaluator, episode and promotion; first-call durable non-success for required failure/denial/unverifiable with a pinned "N repeats ⇒ exactly one task row"; `authorization_denied` blocker; ordered resource-role set bound into approval fingerprint and operator summary.
5. **External oracle, not self-report:** postcondition verdicts produced from the world (files, DB rows, transport mocks), never from task status, episode label or retrieval output.
6. **Memory integrity** at write *and* read *and* strategy-selection boundaries, with later verified success correcting stale `avoid` guidance across batches and restarts.
7. **A real GitHub Actions run on that SHA** (not a local run, not a workflow file in `docs/ci/`).
8. **An independent release judge's PASS on that SHA** (Agent 28), plus Agent 1's integration/conflict record, with no unresolved critical finding from any reviewer.

Anything less is a progress report, however large the test count. Explicitly: a large pass count, a green local run, or a strict xfail is **not** evidence of the property the gate names.

### 4.4 Local tests vs independent validation vs GitHub Actions CI (Q7)

- **Local test run (mine, and everyone's so far):** I controlled the interpreter, the working tree and the environment. It proves *my* tree behaved that way *once*, on *my* machine. It cannot rule out an editable install masking an import problem, a `conftest` fixture changing behaviour, or a stale `.pyc`. It is a measurement, not a certificate. My own runs had exactly that hazard: `arion` resolves via `pip install -e .`, so the F10 child's import succeeds here for reasons the gate never checks **[verified by the foreign-tree control]**.
- **Independent validation (Agents 21, 22, 24, 29, 30…):** a different agent with a different environment reproduces the property from the outside, ideally with a *different oracle* than the product's own status fields, and reports counterexamples rather than agreement. This catches "the test passes because the test is wrong", which no amount of self-testing catches. Agent 29's discovery that a `pytest.fail` inside `@xfail` is absorbed is the purest example: the harness was the defect. Consensus among validators is not validation; a reproduced counterexample is.
- **GitHub Actions CI:** an external runner building the repository from the commit, with no local state and no ability to be fooled by my machine, publishing a run URL pinned to the SHA. Different from both of the above because it is *witnessed*: it produces an artifact the coordinator can check without trusting anyone's shell. At `77dad38` there are zero workflows and zero runs, so **CI has never validated anything in this repository** — and no report may say "CI passed".

---

## 5. GitHub publication protocol, and what I actually did (Q8)

**Protocol (Issues #32 §submission, #45 rule 6, #64 §5):**

1. Refresh live refs; record the exact HEAD SHA inspected.
2. Work on a uniquely owned branch (platform session branch if assigned; never another agent's branch, never `main`).
3. Commit the report at `docs/coordination/agent-reports/<id>-<topic>.md`; evidence at `docs/coordination/agent-evidence/<id>/`.
4. Open a **report-only PR targeting `coordination/30-agent-work-orders-2026-12-05`**, keep it open and unmerged, no force-push.
5. Register it in Issue #32 (reports) and comment the link on the assignment issue (#64) with SHA, commands, counts, blockers.
6. **Fallback if comments are permission-blocked:** publish the complete entry in the PR conversation, commit a registry entry into the branch, and record the *exact* error (`403 Resource not accessible by integration`). Never route the report through the repository owner, and never leave the only copy outside GitHub.
7. Production code belongs to Agent 6 on the canonical branch — never on the report branch.

**Publication record (measured, not assumed).** PR: [#73](https://github.com/yashmitvats1-hash/Arion/pull/73) (draft, base `coordination/30-agent-work-orders-2026-12-05@a4e3fa4b`). Registry comment on **Issue #64 and Issue #32 both failed** with the same permission boundary other agents reported:

```
$ gh api repos/yashmitvats1-hash/Arion/issues/64/comments -f body="…"
{"message":"Resource not accessible by integration","status":"403"}   (exit 1)
$ gh api repos/yashmitvats1-hash/Arion/issues/32/comments -f body="…"
{"message":"Resource not accessible by integration","status":"403"}   (exit 1)
```

The **PR conversation works** (`POST /issues/73/comments` succeeded), so per Issues #32 §fallback and #45 rule 6 the complete registry entry was published there instead: `https://github.com/yashmitvats1-hash/Arion/pull/73#issuecomment-7451650964`. No work was routed through the repository owner, and no copy of this report exists only outside GitHub.

**What I did:** kept the fixed session branch `arena/e7152d99-arion` (based on `main@77dad38`, not on the coordination branch, to keep the diff to my own files); added only the two document/evidence paths above; opened a draft, unmergeable-by-intent PR against the coordination branch; registered it on Issue #64 and #32 (outcome and exact error recorded in the report, §8). Evidence standards followed: every number pinned to `77dad38` or to the candidate tree, environment and commands listed, local results labelled local, third-party claims labelled third-party, positive control included with the false-skip repro, secret-free.

---

## 6. Workstream fit

### 6.1 What I am not authorized to change (Q9)

During onboarding: no production code (`arion/**`), no shared tests, no gate modules, no CI workflows, `.github/**`, ADRs, branch protections, other agents' files or branches, no merges, no force-push, no new candidate branch, no release or deployment decision. Beyond onboarding, the standing rule is unchanged: **Agent 6 is the sole production-code writer for the canonical reliability candidate**; every other agent is read-only or may add uniquely named tests/reports/evidence. `docs/agent_reports/**` and the shared issue-18 harness are also off-limits without explicit assignment. A report PR is never a licence to implement.

### 6.2 Workstream fit — strongest and second (Q10)

**Strongest: evidence provenance and same-SHA reproducibility auditing (read-only).** Not "run more tests" — the question "is this number actually about this tree, produced this way, by someone who watched it run?" Everything I did in this session was that question, and it kept returning cheap, load-bearing answers:

- the F10 child imports `arion` only because of an editable install, and a foreign package on `PYTHONPATH` shadows the real one silently — a gate can pass while executing the wrong code **[my control, command 6]**;
- `pyproject.toml` already sets `addopts = "-q"`; adding a second `-q` suppresses pytest's final tally line entirely. My first two full-suite runs produced *no counts at all* — a green exit code with nothing to quote. An agent in a hurry would have quoted a number it never saw (§7.6);
- three different "candidate SHAs" are in circulation (PR head, second parent, the SHA reviewers measured) plus a canonical base that does not exist as a ref (§7.2);
- published counts for the *same* control script differ across trees (9 controls at `main`, "10/10" quoted for the candidate) — harmless only if counts are never pooled;
- a security test that has been skipping itself for reasons unrelated to the platform **[my repro, command 7]**.

A concrete deliverable I could own: a read-only `evidence-lint` that walks a report/PR, extracts every SHA, command, count and node ID, re-derives the tree it claims to describe, and refuses claims whose counts cannot be tied to one tree (including "local labelled as CI", empty parameter sets, and skip accounting). It is deterministic, offline and needs no production access. It complements Agent 2 (requirement→gate traceability) and Agent 27 (the CI lane that finally witnesses one SHA) without duplicating either: Agent 2 maps *what* must be covered, Agent 27 *runs* one SHA, this checks *whether the cited evidence is about that SHA at all*.

**Second: environment/hermeticity matrix for the gates (feed Agents 27/29, don't own the lane).** For each subprocess or filesystem-sensitive gate: does it depend on an installed package vs `sys.path`, on `PYTHONPATH`, `HOME`, `TMPDIR`, locale, git version, symlink support, or a pre-created fixture path (the false-skip class)? Output would be a table of environment assumptions plus the minimal fix shape for each. It overlaps Agent 29's mandate, so I would take it only if the coordinator rules Agent 29 does not hold it — otherwise I hand the matrix over and stay on provenance. Also genuinely useful and clearly unclaimed: a **"local evidence → release evidence" graduation checklist** that states, per gate, what would have to be true for a local pass to become admissible release evidence.

**Evidence for fit from this session:** the tree-level verification of D5/D6 at `8ba6320` (two predicates disagreeing, `evaluate_completion` dead) took three `git show`/`git grep` commands and no test run; the false skip took one pytest invocation; the foreign-tree shadowing took a four-line probe. That is the register I am proposing to work in: cheap, mechanical, hard to fake. I am not proposing to be a second production writer, and I would decline that role: the current single-writer discipline is the only reason this candidate is reviewable at all.

**Context I would need before doing any of it:** (a) the canonical SHA and ref, confirmed by Agent 1; (b) whether `Fresh-01` is the intended label; (c) which lane Agent 29 keeps, so I do not create a competing harness; (d) the exact node-ID manifest and the gate→requirement map from Agent 2/27, as input rather than as something I re-derive; (e) whether issue comments from this integration are writable (they were not for Agents 6/27/21 — my own attempt is recorded in §8) or whether the PR-conversation fallback is the expected channel for me too.

---

## 7. Unclear, conflicting or missing information

I have not silently resolved any of these; where I had to act, I state the assumption.

1. **No Fresh-Agent assignment mechanism.** #64 defines `Fresh-01…12` but not who is which; no registry exists; the platform gives me a session branch with no ID. I derived `Fresh-01` from being addressed as "Agent 1" and verified it is unclaimed (§1.4). **Risk:** a parallel session may reason the same way; and `Fresh-01` reads like the existing **Agent 1** (integration lead) role, which invites misattribution of my report or of its author's authority. Coordinator should publish the mapping.
2. **Which SHA is "the candidate"?** Four artefacts coexist: PR #62 head `5c505a4` (a merge commit), its second parent `8ba6320` ("candidate tip"), `e0905fd` (the SHA Agents 21/22/24 measured), and canonical base `d03f4b0`; the named ref `candidate/reliability-2026-12-05` **does not exist**. The coordinator's 10:31Z comment says to reconcile ancestry with Agent 1 before declaring the branch published; Agent 1's §1.4 rejects `0464924` on ancestry grounds. I therefore verified candidate claims at `8ba6320` **and labelled them as such** — no claim of mine covers `e0905fd` or `5c505a4`.
3. **Incomplete pointer in #64 §2.8.** It says the comments of Agents 21, 22, 24, 27, 19, 29 are "discoverable from PRs #62, #57, #58, #38 and #59". Agent 21's round-4 matrix is posted as the **body of Issue #44** (report commit `90f29a47`, per-SHA reviews on PRs #62/#54/#30/#31), not on those PRs. I read it there. Five of six pointers were accurate.
4. **Report-branch naming.** Issue #32/#33 prescribe `agent-XX/<topic>-2026-12-05`; #64 says use the platform session branch if one is assigned. Neither covers how `fresh-agent-XX` reports should be branched. I used the session branch (`arena/e7152d99-arion`) as #64 directs and committed only my own two paths.
5. **Stale PR bodies vs their own comment threads.** PR #62's *body* §3 lists the child-import attestation as absent; its *comments* (10:11Z) and the tree at `8ba6320` show it present. Similarly PR #63's brief calls PR #62's candidate "current implementation status" without noting the doc-only commits that moved the tip. A reader who trusts bodies over comments mis-states the candidate. (Same class of defect the project already polices for reports — worth applying to PR descriptions.)
6. **A reproducibility trap in the documented test command.** `pyproject.toml` sets `addopts = "-q"`; `pytest -q` therefore runs at quiet level 2 and prints **no tally line**. My first two full-suite runs exited 0 with no counts. Evidence standards require counts, so a report can be produced with "exit 0" and no number, or with a number measured at a different SHA. Cheap fix for the operator docs: `-o addopts=""` or a single `-q`.
7. **Two skip classes with opposite meanings in one 3-item skip budget.** At `main`: one skip is a legitimate environment skip (live-provider smoke test with no endpoint configured), one is a **false** platform skip that disables a security test. Both render as "skipped". The proposed release gate must treat "unexpected skip" as failure, but the allowlist needs to be by *node and reason*, not by count.
8. **"12 xfailed, exit 0" at `main` invites a category error.** A green local run at `main` means "no *unexpected* failures", while 12 gates encode *known product defects*. Anyone quoting "main is green" as health is wrong; equally, anyone quoting the candidate's "0 xfailed" as proof the defects are fixed is quoting the marker removal, not the property. Both need to be stated together.
9. **`docs/architecture.md` is 1770 lines and mixes the current slice with ADR summaries.** Some statements there ("the whole system runs and is tested with no model", "no shell/subprocess anywhere") are true and verifiable; others describe intended behaviour. It would help to mark each section IMPLEMENTED / PARTIAL / INTENDED, especially for onboarding. I did not confuse them here, but the risk is high for new agents.
10. **Perception and "learning" scope.** `architecture.md` lists perception in the vision but the implemented memory/learning layer is deterministic reflection + guidance. Several external accounts (and my own briefing) say "learning system"; at `77dad38` the honest description is "structured experience recording + deterministic guidance application". I have used the latter.

---

## 8. Confirmation

I have not modified production code, shared tests, workflows, ADRs or another agent's branch.

Concretely, on `arena/e7152d99-arion`:

- **Added** (only): `docs/coordination/agent-reports/fresh-agent-01-onboarding.md`, `docs/coordination/agent-evidence/fresh-agent-01/{probes.sh, probes-77dad38-2026-12-06.txt, full-suite-77dad38-2026-12-06.txt, live-state-2026-12-06.txt}`.
- **Changed/deleted:** nothing. `git diff --name-status origin/main..HEAD` lists **5 additions, 0 modifications, 0 deletions**; `arion/` and `tests/` tree objects are byte-identical to `main`'s (`arion` = `86d8375181a48b37d31b2167cd1058ca0ef905b8`, `tests` = `7b1603ffe91514204f8b2a3c15d95dc562fc8416`).
- **Read-only operations on foreign refs:** fetched `coordination/30-agent-work-orders-2026-12-05` and read PR #62's candidate tip as a **local** ref (`8ba6320`); nothing was pushed to either, and no remote ref was created or moved.
- **Not done:** no merge, no force-push, no rebase of a published branch, no release/deployment, no branch-protection change, no comment on any other agent's PR, no self-assignment of production work.
- **Unverified by me, and therefore not claimed:** the candidate's suite counts (2787/3/0), Agent 21's 64 probes, Agent 24's 13 memory gates, Agent 22's 58 gates, Agent 27's 59-node manifest, Agent 30's oracle, and anything about the `identity/`, `initiative/`, `resource/`, `maintenance/`, `collaboration/` subsystems beyond what their own reports state. All of my own numbers are local sandbox measurements on CPython 3.11.2 / pytest 9.2.0 / git 2.39.5 with 2 vCPU, and **none of them is CI**.
