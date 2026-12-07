# Agent 6 — Round 5: retry-declaration remediation (Issue #78, Fresh-11)

## Identity

| field | value |
|---|---|
| Agent | 6 — sole reliability implementation owner (Arena Agent Mode) |
| Date | 2026-12-06 |
| Branch | `arena/59278080-arion` (the only branch this session may push to) |
| Frozen baseline | `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2` (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`); `main` = `77dad38ed05e4992a471f86c205a626e96ab81a0`. Neither was moved. |
| Tested source SHA | `958511d37117dbfac5761b2165d9e03073e31ac6` (tree `f4d65477b36204362df01b11101303a3cfd1886e`), one commit on top of `5c505a4` on `arena/59278080-arion` |
| Report commit | the commit that adds this file and the `round5_*` evidence; its SHA is recorded in the PR #62 conversation |
| Publication | PR #62 (draft, base `coordination/30-agent-work-orders-2026-12-05` = `a4e3fa4`), kept open and unmerged |
| Evidence level | local pytest runs in this sandbox; **not CI**, not independently reviewed |
| Decision | release decision unchanged: **HOLD / NOT READY** |

## Mission and scope

Issue #78 Round 5, for the findings owned by this domain (capability registry and
orchestration engine):

* **Phase A** — reproduce, contradict or mark inconclusive each Fresh-11 finding on the
  frozen candidate `5c505a4`, and publish minimal acceptance criteria.
* **Phase B** — implement only the agreed minimal reliability fixes in `arion/**`, with
  focused regressions, on a branch from the frozen SHA.

Out of scope and not done: no autonomy expansion; no change to identity, initiative,
resource-governor, maintenance, collaboration or self-improvement code; no merge,
deployment or release; no movement of `main` or `candidate/reliability-2026-12-05`; no
new candidate SHA (Agent 1 designates it). Findings owned by other agents (Fresh-01…10,
Fresh-12) were read but not acted on.

## Files inspected

Read-only: `tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py` and
`test_retry_safety_runtime.py` (Fresh-11, from `origin/arena/5cbf3b71-arion`, untracked
local copies); `arion/capabilities/registry.py` (`ActionSpec`, `UNDECLARED`,
`replay_declared`, `validate_action_declaration`, `to_dict`, `is_mutating`);
`arion/orchestration/engine.py` (`_execute_step` retry/journal/in-doubt decisions,
`_recover_interrupted_steps`, `_settle_interrupted_mutations`,
`_authz_fingerprint_base`, `_handle_approval`); `arion/orchestration/authz.py`
(`AuthorizationRequest`); `tests/test_capabilities.py`, `tests/test_semantics.py`,
`tests/test_irreversible_mutation_locking.py`, `tests/test_mutation_recovery_invariant.py`,
`tests/test_mutation_crash_integrity.py`, `tests/test_round3_release_gates.py`,
`tests/test_round21_outcome_truth.py`, `tests/test_concurrency_model.py`;
`docs/coordination/agent-reports/fresh-agent-03-approval-boundary-adversarial.md` (F03-02).

Changed (production, `arion/**` only): `arion/capabilities/registry.py`,
`arion/orchestration/engine.py`.
Added (tests/evidence, uniquely owned): `tests/test_round5_retry_declaration_gates.py`,
`docs/coordination/agent-evidence/agent-06/round5_*`.
No existing test, gate, fixture or report was edited.

## Method

Environment (identical for every run below): Python 3.11.2, pytest 9.2.0, SQLite 3.40.1,
Linux 6.1.158+ x86_64, 2 cores; `/tmp/arion_pytest_venv/bin/python -m pytest -q
-p no:cacheprovider`. No `PYTHONPATH` was set for pytest runs (rootdir import); the
standalone probes used `PYTHONPATH=<tree>`.

1. **Phase A reproduction** on a detached worktree at `5c505a4`:
   `pytest -q -rf tests/independent/fresh-agent-11` → 18 collected, 10 passed, 8 failed
   (`round5_f11_phase_a_5c505a4.log`).
2. **Scoping experiments** on detached worktrees at `5c505a4`, each followed by the full
   suite, to find the smallest change that closes the reproduced defect without breaking
   the candidate's own contract tests (logs below).
3. **Implementation** on `arena/59278080-arion` (`958511d`), then on that exact SHA:
   full tracked suite, Fresh-11 suite, focused regressions, and a negative control of the
   focused file on unpatched `5c505a4`.
4. **Negative controls**: every focused regression that is not a control fails on
   `5c505a4`; the crash-window guard was measured on both trees.

## Findings

### Phase A — Fresh-11 on `5c505a4` (8 of 18 nodes fail): verdict per node

| node (Fresh-11 file) | `5c505a4` | `958511d` | verdict |
|---|---|---|---|
| `test_omitted_retry_safe_on_mutation_causes_retry` (runtime) | FAIL — reproduced: 2 calls, `notes.txt='hello world world'` | **PASS** | **CONFIRMED, FIXED** |
| `test_authz_fingerprint_sensitive_to_retry_safe` (audit) | FAIL | **PASS** | **CONFIRMED, FIXED** |
| `test_string_retry_safe_false_causes_retry_of_mutation` (runtime) | FAIL | FAIL | **NOT REPRODUCED** — registration already refuses the non-bool (`ActionDeclarationError: … retry_safe='false'`); the node asserts the buggy behaviour and fails because the bug is absent |
| `test_minimal_actionspec_defaults_are_fail_closed` (audit) | FAIL | FAIL | **CONTRADICTED as specified** — see "Not adopted" (1) |
| `test_retry_safe_with_idempotent_false_is_refused` (audit) | FAIL | FAIL | **NOT ADOPTED at registration** — see "Not adopted" (2); the safety property is enforced at the gate |
| `test_retry_safe_mutation_without_idempotence_is_refused` (audit) | FAIL | FAIL | **CONTRADICTED** — see "Not adopted" (3) |
| `test_irreversible_with_retry_safe_true_is_refused` (audit) | FAIL | FAIL | **CONTRADICTED** — see "Not adopted" (3) |
| `test_reversible_false_on_effect_free_action_is_refused` (audit) | FAIL | FAIL | **NOT ADOPTED** — see "Not adopted" (4) |
| the other 10 nodes (positive controls) | PASS | PASS | controls unchanged |

### Minimal acceptance criteria published by this domain (Phase A specification)

* **AC-1′ (adopted, scoped to mutations).** A *mutating* action may be repeated
  automatically, or have a failure treated as "definitely not applied", only when
  `retry_safe=True` **and** `idempotent=True` were both explicitly declared. An omitted
  declaration is unknown: the action is journaled before dispatch, never retried, and a
  failure is fenced as `in_doubt` with a recovery record. Non-mutating behaviour is
  unchanged.
* **AC-3 (adopted).** The approval fingerprint binds `idempotent`, `retry_safe` and
  `reversible`, so changing or withdrawing a declaration invalidates a stored approval
  (also closes Fresh-03 F03-02 for these three fields).
* **AC-5 (adopted).** `ActionSpec.to_dict()` reports whether `side_effects`,
  `idempotent` and `retry_safe` were declared.
* **AC-2 (partly adopted, at the gate).** A declaration that contradicts itself
  (`retry_safe=True` with `idempotent=False`) must never authorise a retry; it is refused
  at the gate rather than at registration (reason below).
* **AC-4 (not adopted).** Resolved defaults are unchanged; gates, not defaults, enforce
  "undeclared is unknown".

### Phase B — what changed in `958511d` (production diff: 2 files, +56/−9)

* `arion/capabilities/registry.py`
  * new `is_declared_retry_safe(spec)`: `retry_safe_declared and retry_safe is True and
    idempotent_declared and idempotent is True`;
  * `to_dict()` adds `side_effects_declared`, `idempotent_declared`,
    `retry_safe_declared`.
* `arion/orchestration/engine.py`
  * `_execute_step` computes `retry_ok = spec.retry_safe if not mutating else
    is_declared_retry_safe(spec)` once and uses it for all eight retry / journal /
    in-doubt / recovery decisions that previously read `spec.retry_safe`
    (lines 5802, 5921, 5934, 5949, 5986, 6000, 6027, 6056);
  * `_authz_fingerprint_base` adds `idempotent`, `retry_safe` (from the request) and
    `reversible` (from the live registry spec).

**No shipped capability changes behaviour.** All 8 shipped specs declare every field
(measured): `filesystem.append.append` and `filesystem.write.write` declare
`retry_safe=False, idempotent=False`; `filesystem.read.read`, `filesystem.read.list`,
`filesystem.search.search`, `git.log.log`, `git.log.branches`, `http.get.get` are
read-only and fully declared. The behaviour change is confined to third-party/custom
mutating capabilities whose author omitted `retry_safe` or `idempotent`.

### Not adopted, with evidence

1. **AC-4 — flipping the resolved defaults to fail-closed.** It contradicts an existing
   test: with `idempotent`/`retry_safe` defaults flipped on `5c505a4`,
   `tests/test_semantics.py::test_capability_metadata_available_to_engine` fails at
   `tests/test_semantics.py:131` (`assert spec.idempotent is True` for a double that
   omits it) — `round5_ac4_default_flip_probe_5c505a4.log`. The combined broad variant
   (AC-1 as `replay_declared` for every action + AC-2 registration refusals + AC-4 +
   AC-3 + AC-5) failed **90** nodes on the candidate
   (`round5_broad_variant_failed_nodes_5c505a4.txt`). Changing a default is a contract
   decision (registry default vs proposer), not a minimal fix.
2. **AC-2 — refusing `retry_safe=True` + `idempotent=False` at registration.** The
   candidate's own lock-classification tests register exactly that double
   (`tests/test_irreversible_mutation_locking.py:68-79`); with the refusal in place 9
   nodes of that file fail at registration
   (`round5_full_5c505a4_plus_scoped_variant.log`). Editing that existing test was
   outside the "arion/** + focused regressions" scope of this round. The same run also
   failed the known flake `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`
   (line 722, `task.lock_wait is None`), which is unrelated to this change.
3. **AC-2 — refusing `retry_safe=True` on a mutating/irreversible action.** Contradicted:
   an idempotent mutation may legitimately be retry-safe, and the candidate's contract
   tests model it with `idempotent=True, retry_safe=True, side_effects="mutating"`
   (`tests/test_mutation_recovery_invariant.py:76-79`,
   `tests/test_mutation_crash_integrity.py:122-124`,
   `tests/test_round3_release_gates.py:790,1260`). The gate now requires both
   declarations, so the contradiction in Fresh-11's own example
   (`idempotent=False, retry_safe=True`) can no longer authorise a retry.
4. **AC-2 — refusing `reversible=False` on an effect-free action.** No gate in `arion/**`
   reads `reversible` for a decision (after `958511d` it is bound in the approval
   fingerprint only). The rule would make the same file's double unregisterable. Defer to
   Agent 3's contract.

## Evidence

All counts are per SHA and per environment; nothing is pooled.

| run | tree | command | collected | passed | failed | skipped | xfailed | exit |
|---|---|---|---|---|---|---|---|---|
| Fresh-11 suite (Phase A) | `5c505a4` | `pytest -q -rf tests/independent/fresh-agent-11` | 18 | 10 | 8 | 0 | 0 | 1 |
| full tracked suite (baseline, this session) | `5c505a4` | `pytest -q -rfxXs tests` | 2797 | 2794 | 0 | 3 | 0 | 0 |
| full tracked suite | `958511d` | `pytest -q -rfxXs --ignore=tests/independent tests` | 2814 | 2811 | 0 | 3 | 0 | 0 |
| Fresh-11 suite + focused regressions | `958511d` | `pytest -q -rfxX tests/independent/fresh-agent-11 tests/test_round5_retry_declaration_gates.py` | 35 | 29 | 6 | 0 | 0 | 1 |
| focused regressions (negative control) | `5c505a4` + test file only | `pytest -q -rA tests/test_round5_retry_declaration_gates.py` | 17 | 5 | 12 | 0 | 0 | 1 |

* Skips (identical on both SHAs): `tests/smoke/test_live_provider.py:265` (live-provider
  env not set), `tests/test_capabilities.py:53` (symlinks unsupported),
  `tests/test_issue18_audit_regressions.py:87` (empty `UNFIXED_GATES` parameter set).
* `958511d` adds exactly the 17 focused nodes to the baseline (2794 + 17 = 2811).
* The 6 failures at `958511d` are all Fresh-11 nodes listed in the Phase A table; the 17
  focused nodes pass.
* Negative control on `5c505a4`: the 12 failures are
  `test_is_declared_retry_safe_requires_both_explicit_declarations[…]` (6),
  `test_undeclared_mutation_is_journaled_before_dispatch`,
  `test_undeclared_mutation_failure_is_not_retried_and_is_fenced`,
  `test_retry_safe_true_without_idempotent_is_not_retried`,
  `test_authz_fingerprint_changes_with_each_retry_declaration`,
  `test_stored_approval_does_not_survive_a_retry_declaration_change`,
  `test_action_spec_to_dict_reports_declaration_provenance`. The 5 that pass on
  `5c505a4` are the declared-behaviour controls and the crash guard.
* Measured facts behind the focused tests: undeclared mutation on `5c505a4` → 2 calls and
  a duplicated effect; on `958511d` → 1 call, one intent row (`attempt=1`), one recovery
  record, `step.outcome="in_doubt"`, `task.status=FAILED`; explicitly declared
  `retry_safe=True, idempotent=True` mutation → still retried, no recovery record;
  non-mutating action with omitted `retry_safe` → still retried.
* Crash-window guard: on unpatched `5c505a4` the resume path already fenced the undeclared
  mutation through the durable `mutation.attempted` event (no intent row, one recovery
  record, no replay) — `round5_crash_probe_base_5c505a4.txt`. The test keeps that property
  true after the change; it is a guard, not a base-defect reproducer.
* Child-process attestation: the crash guard's child writes `child-import.txt` with
  `arion.__file__`; the parent fails closed on a missing marker or a foreign tree and
  requires exit code 86.

Evidence files (`docs/coordination/agent-evidence/agent-06/`): `round5_f11_phase_a_5c505a4.log`,
`round5_f11_and_focused_958511d.log`, `round5_focused_negative_control_5c505a4.log`,
`round5_full_tracked_5c505a4_baseline.log`, `round5_full_tracked_958511d.log`,
`round5_full_5c505a4_plus_scoped_variant.log`, `round5_broad_variant_failed_nodes_5c505a4.txt`,
`round5_ac4_default_flip_probe_5c505a4.log`, `round5_crash_probe_base_5c505a4.txt`,
`round5_apply_scoped_patch.py`.

## Risk

* **Behaviour change for custom mutating capabilities** whose author omitted `retry_safe`
  or `idempotent`: they are now journaled, not retried, and fail as `in_doubt` with a
  recovery record. This is the intended fail-closed direction; it can turn a previously
  "clean" failure into a recovery case for such capabilities. No shipped capability is
  affected (measured above).
* **Approval fingerprints change shape** (three new keys). An approval stored by an
  earlier build no longer matches, so the step needs a fresh approval — fail-closed, but
  it is an operational change for anything holding stored approvals. Owners of the
  approval boundary (Agents 14/18/19) should confirm this is acceptable.
* **Six Fresh-11 nodes still fail on `958511d`.** Five are policy decisions this round did
  not take (AC-4, AC-2 ×3, and the registration refusal); one asserts a defect that does
  not exist on the candidate. None is a pass; they need an owner decision or a corrected
  node.
* **Not covered:** non-mutating actions with undeclared `idempotent` are still retried
  mid-run (no external effect to duplicate by their declared taxonomy). The pre-existing
  resolution of an omitted `side_effects` to `read_only` is unchanged and remains an open
  item.
* **Known flake** `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`
  (line 722) remains unexplained; it did not fail in the two full runs of this round.

## Recommended action

1. **Agent 1** — treat `958511d` (or its successor after other owners' changes are
   assembled) as a candidate for a new immutable SHA; `candidate/reliability-2026-12-05`
   stays at `5c505a4`.
2. **Agent 1 / owner** — decide AC-4 (resolved defaults) and AC-2 (registration refusals).
   If the registration refusal for `retry_safe=True` + `idempotent=False` is wanted, it
   needs a written decision to edit `tests/test_irreversible_mutation_locking.py`'s double
   (one declaration) plus a re-run.
3. **Fresh-11** — re-run both files on the designated SHA; node
   `test_string_retry_safe_false_causes_retry_of_mutation` should be re-specified (it
   asserts behaviour the candidate refuses at registration).
4. **Agents 14/18/19** — review the fingerprint binding for `idempotent` / `retry_safe` /
   `reversible` (Fresh-03 F03-02).
5. **Validators (Fresh-01…12) and Agent 27** — rerun defect suites, the full suite and a
   real Actions run on the designated SHA before Agent 28 judges.

## Integration

* **Agent 3** — contract owner for declaration semantics: AC-4 (registry default vs
  proposer) and the `reversible` consistency rule are open decisions; this round changed
  no default and no persisted model.
* **Agents 14/18/19** — approval boundary: the fingerprint now binds three more fields.
* **Agent 29 / Agent 30** — harness integrity: the new crash guard attests its child's
  import tree; no shared gate or harness file was edited.
* **Fresh-11** — their two files were used unmodified (untracked local copies); no Fresh
  identity was merged into this session and no returning owner's role was taken over.
* **Agent 27 / Agent 28** — no CI run exists for `958511d`; nothing here is a CI result or
  a release verdict.

## Limitations

* All results are local pytest runs in one sandbox; they are not CI and were not
  independently reviewed.
* `tests/independent/fresh-agent-11/` holds untracked copies of Fresh-11's files; the
  "full tracked suite" count excludes them (`--ignore=tests/independent`), the combined
  run includes them.
* Fresh-03, Fresh-04, Fresh-06, Fresh-08, Fresh-12 and the remaining Round 5 findings
  were not reproduced here; they belong to their domain owners in Phase A.
* The other subprocess gates still pin `sys.path` without attesting the child's import
  (Fresh-06); only the new crash guard attests.
* No GitHub Actions run, no merge, no deployment, no release; `main` and the candidate
  ref were not moved.

## Verdict

* **Remediation (local evidence): PASS for the scoped criteria** — AC-1′ (mutations),
  AC-3 and AC-5 are implemented in `958511d`; the reproduced duplicate-effect defect is
  closed; the full tracked suite passes (2811 passed / 3 skipped / 0 failed / 0 xfailed,
  exit 0); 17 focused regressions pass and 12 of them fail on `5c505a4`.
* **Fresh-11 suite: FAIL (6 of 18)** on `958511d` — not a release pass. Five nodes need an
  owner decision (AC-4, AC-2) and one asserts a defect that is not present.
* **Release: HOLD / NOT READY** — unchanged. No candidate SHA has been designated, no CI
  run exists, and the remaining Issue #61/#78 blockers are open.
