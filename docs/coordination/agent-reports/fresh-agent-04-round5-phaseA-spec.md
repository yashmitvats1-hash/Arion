# Fresh-04 — Round 5 Phase A: required/optional + cross-store consistency — confirmation and acceptance specification

- **Fresh-Agent ID:** Fresh-04 (Issue #78 §3: "required/optional and cross-store consistency tests with Agents 3/15/21")
- **Round / phase:** Round 5, **Phase A (confirm and specify)** — no production edits; frozen SHA untouched
- **Frozen validation SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`, ref verified again this run via `git fetch` + `FETCH_HEAD` match)
- **Report branch / commit:** `arena/45eee1b0-arion` / see PR #70 description and conversation comment
- **Production code changed:** **none.** Test-side changes are confined to my uniquely owned matrix module.

## 1. Purpose of this increment

Issue #78 §2.4 summarizes my lane's evidence as: "7/32 failed (one inconclusive). Malformed required/optional
declarations can demote required work; optional semantics are inconsistent; repeated calls after required
failure can mint new failed tasks while the goal remains active." Phase A asks for confirmation on the frozen
SHA and **minimal acceptance criteria** for Agent 6's Phase B remediation. This report (a) re-confirms the
cluster on the frozen SHA with a **strengthened** matrix, (b) sharpens the demotion finding into an end-to-end
false-completion demonstrator, (c) adds a cross-store classification finding, and (d) publishes AC-1..AC-6
mapped to exact node IDs.

## 2. Method (unchanged protocol, run 3)

Isolated `git archive` export of `5c505a4…` to `/tmp/f04cand`; overlay of ONLY my module
(`fresh04_consistency_matrix.py`, sha256 `5e22f796…`); fresh venv `/tmp/f04venv` (`pip install -e
"/tmp/f04cand[dev]"`); parent **and** child attestation `arion.__file__ = /tmp/f04cand/arion/__init__.py`;
command `cd /tmp/f04cand && python -m pytest fresh04_consistency_matrix.py -v` via `matrix/run-against-export.sh`;
**34 collected → 25 passed, 9 failed, 0 skipped, exit 1** (2026-12-06, CPython 3.11.2 / pytest 9.2.0 / Linux
x86_64). Local evidence, **NOT CI** (Actions workflows/runs = 0/0). Results: `matrix/candidate-5c505a4-run3-results.json`
(label `candidate-5c505a4-r5phaseA`); node manifest `matrix/node-ids.txt` (34 exact IDs). No pooling with the
`main` baseline or with other agents' suites.

**Run disclosure:** run 1 (11F/21P) and run 2 (7F/25P) artifacts preserved from the previous report. Run 3
adds three test-side capabilities (I9 episode-list contract checks, I10 completion-predicate agreement probe,
C16 end-to-end malformed case, M7 restart-separated repetition — plus episode-list observation fields). Run 2's
verdicts are unchanged by run 3 for all previously-run nodes except where noted (I9/I10 are new checks inside
C08–C10/C14).

**Probe correction (dated):** my run-2 note "episode has no required/optional lists" was a probe blind spot —
the probe checked only top-level `Episode.to_dict()` keys. The lists exist **nested** in
`episode.verification["required"/"optional"]` (`arion/memory/lifecycle.py` @ pin). They are now observed and
checked (I9).

## 3. Confirmation of the §2.4 cluster on the frozen SHA (run 3)

| Reported issue (Issue #78 §2.4) | Status on frozen SHA | Evidence (node IDs) |
|---|---|---|
| Malformed required/optional declarations can demote required work | **REPRODUCED — sharpened to end-to-end false completion** | `…decl_surface[D7-required-str]` `[D8-required-int]` `[D9-optional-str]` `[D10-optional-int]` (constructor + `from_dict` silently coerce) **and** `…outcome_case[C16-malformed-optional-endtoend]`: a step carrying `optional="false"` (author intent: required) that fails leaves **task=completed** — the malformed string is truthy and demotes the step everywhere |
| Optional semantics are inconsistent | **REPRODUCED — root cause isolated** | `…outcome_case[C14-alt-spelling-required-false]`: `required=False` fails where `optional=True` succeeds (`C08`), and the same task is classified **three different ways** (see §4, F04-C5) |
| Repeated calls after required failure mint new failed tasks; goal stays active | **REPRODUCED, including across restarts** | `…M2_run_goal_bounded_repetition` (same-process: counts [1, 2, 3], goal `active`×3) **and** new `…M7_restart_separated_repetition` (restart-separated: 1→2 failed tasks, goal `active`) |

Also re-confirmed unchanged at the pin: `…outcome_case[C13-all-optional]` (0 of 2 planned steps persisted,
F04-C3) and D5 conflict precedence silent (`required=True, optional=True` → optional; INCONCLUSIVE pending
Agent 3). Re-confirmed **passing** at the pin (regression guards for Phase B): D1–D4/D6/D11, C01–C07, C08–C12
via `optional=True`, M3–M6, and the new I9/I10 checks inside C08–C10.

## 4. Findings (Round 5 numbering; earlier F04-C1..C4 retained)

- **F04-C1 (retained, sharpened by C16):** malformed non-boolean `required`/`optional` values are silently
  coerced at `PlanStep` construction and `PlanStep.from_dict` (`optional=bool(d.get("optional", False))`;
  `required` non-bool → `True` fallback). `optional="false"` is truthy → the step is treated **optional**
  end-to-end: task, episode lists (`optional=[1]`) and predicates all demote it. Demonstrated consequence:
  **false task completion** (C16).
- **F04-C2 (retained) / F04-C5 (new — cross-store two-authority):** the pin carries **three**
  required/optional classifications that disagree for `required=False` steps: (a) `step_is_required()`
  (`arion/state/outcomes.py`) honors both spellings; (b) `task_required_steps()` — used by the engine's
  canonical `_task_completion` — uses `getattr(s, "optional", False)` only; (c) the episode lists
  (`arion/memory/lifecycle.py`) use `getattr(s, "optional", False)` only. Measured on ONE task (C14):
  engine = `failed` (b), `evaluate_completion(...).achieved = True` (a), episode `verification.required =
  [0, 1]` (c). I10 and I9 both fail. This is the same two-authorities-one-word disease class as the
  M9-B.3 `is_mutating` incident.
- **F04-C3 (retained):** all-optional plan → 0 of 2 planned steps persisted (C13, I4b).
- **F04-C4 (retained, extended by M7):** terminality open same-process AND restart-separated; goal stays
  `active` with no blocker.
- **D5 (record-only, Agent 3 decision):** conflicting declarations silently resolve to optional.

## 5. Minimal acceptance criteria for Phase B (proposed to Agents 3/15/21 for ratification; implementation guidance to Agent 6)

Each AC names the matrix nodes that must flip FAIL→PASS on the remediation SHA (my Phase C rerun protocol:
`matrix/run-against-export.sh <export> <results.json> <ref-label>`).

- **AC-1 — strict declaration values (closes F04-C1).** Non-boolean `required`/`optional` values are rejected
  with a typed error at every declaration boundary (constructor and `from_dict`), or minimally never change
  effective required-ness (fail closed to required). Model-produced plans cannot set these fields at all
  (already true via `PlanSchema` stripping — keep). **Nodes:** D7, D8, D9, D10, C16 (E4-malformed-never-demotes
  + I9).
- **AC-2 — one authoritative classification (closes F04-C2/F04-C5).** Exactly one predicate decides
  required-ness (`step_is_required` semantics: `required=False` ≡ `optional=True`; legacy absent = required);
  `task_required_steps`, engine completion and episode list construction must all use it. **Nodes:** C14
  (I1, I9, I10, E2), C08 (regression guard).
- **AC-3 — planned steps are durable (closes F04-C3).** Every planned step is persisted in the task row
  regardless of declaration; a plan with no required work reaches a durable non-success verdict with all steps
  recorded. **Nodes:** C13 (I4b + E-no-required-fail-closed).
- **AC-4 — first-call terminality, repeated AND restart-separated (closes F04-C4).** A required
  failure/denial/unverifiable outcome reaches a durable non-success goal state (structured blocker or terminal
  goal status) on the first `run_goal` call; subsequent calls — including after restart — mint no new tasks.
  **Nodes:** M2, M7.
- **AC-5 — conflict policy (resolves D5).** Agent 3 decides: reject `required=True, optional=True`
  declarations, or document precedence; the single predicate applies it consistently (D5 currently records
  silent-optional as INCONCLUSIVE).
- **AC-6 — episode truth (guards I9).** `episode.verification.required/optional` and `achieved` derive from
  the same authoritative predicate and agree with the task row and completion events. **Nodes:** I9 in
  C08–C10, C14, C16.

## 6. Coordination notes and open decisions

- **Agent 3:** AC-2/AC-5/AC-6 need the normative ruling (which function is canonical; conflict precedence;
  episode-list contract). My matrix asserts the *contract* interpretation (`required=False` ≡ optional) per the
  coordinator's 2026-12-05 directive; if the normative contract says otherwise, I will adjust the expectations,
  not the observations.
- **Agent 15:** truth-table rows for `required=False` + failure (C14) and malformed `optional="false"` + failure
  (C16) — I propose: C14 → task completed, step represented as optional-not-done; C16 → rejected at ingestion
  or task non-success; never completion.
- **Agent 21:** M2/M7 overlap is bounded to repetition-count/terminality checks inside my matrix (boundary note
  in `matrix/README.md` §1); the 64-probe matrix remains yours.
- Overlap with Fresh-08 (memory) intentionally excluded beyond episode-list consistency.

## 7. Controls, limitations, confirmation

Positive controls pass at the pin (C01/C07/M3/M5); negative control C04 (denied effect absent) passes. All
verdicts local-only; not CI; skips counted as NOT RUN (none in run 3); no pooling across trees. I have not
modified production code, shared tests, fixtures, gates, workflows, ADRs, the frozen ref, or another agent's
files; nothing merged or force-pushed; the two earlier runs' artifacts are preserved unchanged.
