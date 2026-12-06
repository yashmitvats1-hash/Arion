# Fresh-04 — candidate validation: goal/task/episode/event consistency at `5c505a4`

- **Fresh-Agent ID:** Fresh-04 (Issue #77 registry → PR #70)
- **Assignment:** Issue #77 §4 Fresh-04 + coordinator instruction 2026-12-06 (priority run: "Fresh-04 goal/task/episode consistency" against the canonical validation pin)
- **Canonical validation SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (`candidate/reliability-2026-12-05`) — the ONLY source tree used for candidate-specific results below
- **Report branch / commit:** `arena/45eee1b0-arion` / published in the PR #70 description and conversation (self-referential SHAs cannot be embedded in the commit they name)
- **Production code changed:** **none.** Only my uniquely owned matrix module (test-only) and report/evidence files.

## 1. Verification of the pin (measured, 2026-12-06)

| Check | Command | Result |
|---|---|---|
| Ref exists at pin | `git ls-remote --heads origin candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` ✓ |
| Fetched object matches pin | `git fetch origin refs/heads/candidate/reliability-2026-12-05; git rev-parse FETCH_HEAD` | `5c505a4…` ✓ |
| main is ancestor, 0 behind | `git rev-list --count 5c505a4..origin/main` | **0** ✓ (`merge-base` = `77dad38…`) |
| `d03f4b02` is ancestor | `git merge-base --is-ancestor d03f4b02 5c505a4` | true ✓ |
| No production delta after `e0905fd` | `git diff --stat e0905fd..5c505a4 -- arion/` | **empty** ✓ (independently confirms the coordinator's claim) |
| `arion/` tree at pin | `git rev-parse 5c505a4:arion` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` (identical to `e0905fd`'s tree, per Agent 22's records) |
| `tests/` tree at pin | `git rev-parse 5c505a4:tests` | `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` |

**Lineage-count discrepancy — flagged for Agent 1 (P1–P5 owner), not silently resolved.** The stated "61 ahead of main, 13 after `d03f4b02`" does not match my measurements under any counting method I tried: full `rev-list --count origin/main..5c505a4` = **159**; `--first-parent` = **38**; merge commits in range = **15**; `--ancestry-path d03f4b02..5c505a4` = **11**; `--first-parent origin/main..d03f4b02` = **48**. Structure: the pin's first-parent chain runs through session-branch commits (e.g. `64c259c` "Record the canonical candidate lineage", `5c505a4` "Merge candidate lineage: F10 child-import attestation") and reaches `main` via the lineage merge; `d03f4b02` is an ancestor but not on the first-parent path. Counts depend on method; I recommend Agent 1 state the exact counting command used in the integration record.

## 2. Method (per coordinator instruction 2026-12-06)

- **Isolated export:** `git archive 5c505a4… | tar -x -C /tmp/f04cand` (exact tree objects of the pin).
- **Overlay:** only my own test module (`fresh04_consistency_matrix.py`, sha256 `39df6167…` in run-2 log) copied into the export. No shared files touched.
- **Attestation:** parent **and** child processes report `arion.__file__ = /tmp/f04cand/arion/__init__.py` (recorded in the run log; matrix case `test_f04_00_source_attestation` enforces `F04_EXPECTED_ROOT` fail-closed; my matrix spawns no other child processes).
- **Environment:** Linux x86_64, CPython 3.11.2, pytest 9.2.0, fresh venv at `/tmp/f04venv` installed with `pip install -e "/tmp/f04cand[dev]"`.
- **Command:** `cd /tmp/f04cand && python -m pytest fresh04_consistency_matrix.py -v` (via `matrix/run-against-export.sh`; 32 nodes, `matrix/node-ids.txt`).
- **No pooling:** candidate results (`candidate-5c505a4*-results.json`) are reported separately from the earlier `baseline-main-77dad38` run; they are never summed.
- **NOT CI:** `gh api actions/workflows`/`runs` remain 0/0; everything below is local sandbox evidence.

## 3. Run disclosure (two runs, both on the pin)

- **Run 1** (`candidate-5c505a4-run1-log.txt`, matrix sha256 `d1592431…`): 11 failed / 21 passed. Exposed **three bugs in my own matrix** (not candidate behavior): D1–D4 expected-values were inverted (the candidate's `step_is_required` semantics are correct — verified against Agent 3's contract), C13 raised `IndexError` on a step-count anomaly instead of observing it, D7–D10 lacked per-boundary evidence depth.
- **Run 2** (`candidate-5c505a4-log.txt`, matrix sha256 `39df6167…` — reported result): test-side fixes only, in my uniquely owned module; no candidate or shared code touched. The baseline `main` run needs no rerun: every case affected by the fixes is surface-absent there (NOT RUN either way).

## 4. Per-case verdicts at `5c505a4` (run 2: 25 pytest-passed incl. 1 INCONCLUSIVE-recorded, 7 failed, 0 skipped)

Node-ID prefix: `fresh04_consistency_matrix.py::` (collected in the export; full IDs in `matrix/node-ids.txt`).

| Case | Verdict | Detail |
|---|---|---|
| `test_f04_00_source_attestation` | PASS | arion at `/tmp/f04cand/arion/__init__.py` — expected root enforced |
| `…decl_surface[D1-required-true]` | PASS | `required=True` → required ✓ |
| `…decl_surface[D2-required-false]` | PASS | `required=False` → optional at predicate level ✓ |
| `…decl_surface[D3-optional-true]` | PASS | `optional=True` → optional ✓ |
| `…decl_surface[D4-both-agree-optional]` | PASS | agreeing spellings equivalent at predicate level ✓ |
| `…decl_surface[D5-conflict]` | **INCONCLUSIVE** | `required=True, optional=True` silently resolves to **optional** at constructor + `from_dict` + predicate. Recorded for Agent 3: silent precedence vs strict rejection is a contract decision. |
| `…decl_surface[D7-required-str]` | **FAIL (F04-C1)** | `required="true"` silently coerced → required (`True` fallback) |
| `…decl_surface[D8-required-int]` | **FAIL (F04-C1)** | `required=1` silently coerced → required |
| `…decl_surface[D9-optional-str]` | **FAIL (F04-C1)** | `optional="false"` (string!) silently coerced → **optional** — semantic inversion: an author writing "false" gets optional work |
| `…decl_surface[D10-optional-int]` | **FAIL (F04-C1)** | `optional=1` silently coerced → optional |
| `…decl_legacy_absent_is_required` (D6) | PASS | legacy-absent defaults to required (behavioral) ✓ |
| `…decl_roundtrip` (D11) | PASS | optional semantics survive `to_dict`/`from_dict`; absent stays required ✓ |
| `…outcome_case[C01-required-success]` | PASS | positive control |
| `…outcome_case[C02-required-execfail]` | PASS | stores agree; no promotion of failed work |
| `…outcome_case[C03-required-verifyfail]` | PASS | `verification.failed` preserved; stores agree |
| `…outcome_case[C04-required-denial]` | PASS | denial correlated to `step_1`; `out.txt` absent (negative control) |
| `…outcome_case[C05-required-approval-pending]` | PASS | awaiting_approval; no episode for non-terminal |
| `…outcome_case[C06-required-skip]` | **PASS (was FAIL at baseline)** | required skip now yields task=failed — **E1 fixed at the pin** (improvement vs `main`) |
| `…outcome_case[C07-optional-success]` | PASS | optional succeeded; task completed |
| `…outcome_case[C08-optional-execfail]` | PASS | optional failure does NOT erase required success (E2 ✓ via `optional=True`) |
| `…outcome_case[C09-optional-verifyfail]` | PASS | E2 ✓ |
| `…outcome_case[C10-optional-skip]` | PASS | E2 ✓ |
| `…outcome_case[C11-optional-denial]` | PASS | denial explicit; required success preserved; no effect written |
| `…outcome_case[C12-optional-approval]` | PASS | approval-pending explicit (`approval.requested`); step not executed |
| `…outcome_case[C13-all-optional]` | **FAIL (F04-C3)** | plan with 2 all-optional steps → task row has **0 steps** (planned steps dropped) with status=failed. Fail-closed verdict is right (E-no-required-fail-closed ok), but I4b planned-steps-preserved violated: the task row cannot represent what was planned; episode/consistency story breaks (Agent 3 D-table + Agent 6). |
| `…outcome_case[C14-alt-spelling-required-false]` | **FAIL (F04-C2)** | `required=False` spelling is honored by the predicate (D2) but **not** by the engine completion path: optional step's exec-failure still fails the task (task=failed, required_not_succeeded=[]). E3 equivalence directive ("`required=False` ≡ `optional=True`") NOT met end-to-end at the pin — C08 (same scenario, `optional=True`) completes. |
| `…outcome_case[C15-conflict-failure]` | PASS | consistency holds under the conflict's silent resolution (verdict deferred to Agent 3 via D5) |
| `…M2_run_goal_bounded_repetition` | **FAIL (F04-C4)** | 3× `run_goal` after required failure → failed tasks **[1, 2, 3]**, goal `active`×3, no blocker — terminality defect open at the pin (coordinator directive item 2) |
| `…M3_run_goal_success_repeat_idempotent` | PASS | positive control: repeat after success is idempotent |
| `…M4_terminal_task_no_resurrection` | PASS | ADR-040 immutability holds |
| `…M5_restart_separated_awaiting` | PASS | awaiting survives restart; no duplicate `approval.requested`; resume honest |
| `…M6_run_task_run_goal_agreement` | PASS | both entry points agree on non-success |

## 5. Findings at the pin (all local evidence, none fixed by me)

- **F04-C1 — E4 malformed-declaration coercion (D7–D10).** Non-boolean values are silently coerced at `PlanStep` constructor and `PlanStep.from_dict` (`optional=bool(d.get("optional", False))` — `bool()` coercion; `required` non-bool → `True` fallback), and `step_is_required` reads `optional="false"` / `optional=1` as **optional** (truthy). This is a semantic inversion hazard: a persisted or hand-built plan can silently demote required work to optional, enabling false completion. The strict boundary that exists is `PlanSchema` (optionality is stripped from model output by design — good). Directive "strictly reject non-boolean values" is unmet at the in-process/persistence boundaries. Owner: Agent 6 (implementation), Agent 3 (contract wording); observed by Fresh-04.
- **F04-C2 — E3 declaration-spelling equivalence (C14).** `required=False` and `optional=True` are equivalent at `step_is_required` but NOT at engine completion: the `required=False` spelling over-blocks (optional failure fails the task). Directly matches the coordinator's ordered fix item 1 and Agent 2's "optional-work over-blocking" reports. Owner: Agent 6; validated here on the exact pin.
- **F04-C3 — planned steps dropped for all-optional plans (C13).** Task row carries 0 of 2 planned steps. Whatever the terminal verdict policy, the durable task row must represent the plan (cross-store truth). Owner: Agent 6 + Agent 3 (D-table), Agent 21 (cross-store probe overlap noted in my boundary).
- **F04-C4 — goal terminality (M2).** Repeated `run_goal` after required failure keeps minting failed tasks with the goal stuck `active` and no blocker. Independent same-SHA reproduction of the known defect; owner Agent 6 per coordinator directive item 2.

## 6. Controls and consistency invariants

Positive controls (C01, C07, M3, M5) and negative controls (C04 denial → no `out.txt`; M4 no-resurrection) all hold at the pin. I1–I5 + I4b cross-store consistency holds in **every** case except where F04-C3 drops steps. The historical `task=failed` / `episode=completed` contradiction remains **NOT REPRODUCED** (episode agrees with task row in all 32 cases).

## 7. Known limitations and blockers

1. Local sandbox evidence only — **not CI**; independent reproduction by another agent still required; Agent 28's verdict unchanged (**HOLD / NOT READY**).
2. D5-conflict precedence and C11/C12/C13 task-level verdicts are Agent 3 contract decisions (recorded, not adjudicated here).
3. External-world goal postconditions are Agent 30's oracle (my boundary is cross-store consistency).
4. Lineage-count discrepancy (§1) is open for Agent 1.
5. My matrix lives under my evidence namespace (not `tests/`); not collected by the shared suite.

## 8. Confirmation

No production code, shared tests/fixtures, shared gates, CI workflows, ADRs, or another agent's branch/files were modified. All candidate-specific claims are pinned to `5c505a413de867d485a53ad8d66da5bd097cb9c2` with parent+child import attestation; results are not pooled across trees; skips/xfails are not counted as passes (none occurred in run 2); nothing is called CI.
