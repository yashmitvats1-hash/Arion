# Fresh-01 — Issue #79 P1: release-manifest reconciliation, run integrity and the corrections proposal

**Assignment (Issue #79 §2, P1):** *"Agent 2 + Fresh-01 + Fresh-02 + Agent 27. Reconcile every release requirement to exact current node IDs and source files. Correct the 87-gate inventory, missing/stale nodes, absent `test_ci_reproducibility_contract.py`, 3 current skip IDs, and xfail/empty-param handling."*

| Field | Value |
|---|---|
| Frozen baseline | `5c505a413de867d485a53ad8d66da5bd097cb9c2` — unchanged (`ls-remote` re-checked; `main` still `77dad38`) |
| Manifest audited | `docs/ci/gate-manifest.json` @ `d635a517…` (still the live head of `arena/d5a28be7-arion`, PR #38) |
| Second tree measured | `81c013cc6d18ae88edec17097fba107dc55cf2d2` — **PR #62's head, a verified descendant of the pin** (see §2). A *working* SHA, not a candidate |
| Report SHA | recorded in the PR #73 comment that announces this commit (a document cannot contain its own SHA) |
| Environment | CPython 3.11.2, pytest 9.2.0, git 2.39.5, 2 vCPU; fresh venv, `arion` **not** installed, import forced via `PYTHONPATH` to a detached worktree (`arion.__file__` attested) |
| Edits | **none** outside my namespace. No `arion/**`, `tests/**`, `docs/ci/**`, workflow or other agent's file touched |
| CI | **NOT RUN — none exists**: 0 check-runs, 0 statuses, 0 Actions runs on either measured SHA. Nothing here is CI |

**Headline.** The 87-node inventory reproduces exactly, and the reconciliation is now mechanical: **40 of 87 gate-file nodes are named by a manifest row, 47 are not**; all 40 named nodes collect exactly at the pin with the same parameter ids. The remaining risk is not stale node ids — it is **unreferenced gates** (including 15 memory-off mirrors), **two rows that claim a file that does not exist**, and a **skip policy that rejects the frozen candidate under its own rules and under any honest rule set**. None of this is fixed by a passing tally, which is why the run-integrity checker in §4 exists.

---

## 1. Method

Two tools, both read-only, both committed with their transcripts:

```
round6/gate_inventory_reconcile.py --manifest … --collected … --tree-sha …
round6/run_integrity.py --log … --expected … --exit-code … --skips … --allow-skip … --forbid …
```

`gate_inventory_reconcile.py` maps every collected gate-file node to its defining file and line via AST at the tested tree, and every manifest row to its node's collectability at that tree. `run_integrity.py` decides whether a run's tally is *evidence*: arithmetic against the expected collected set, exit code, partial-run flags, and an explicit per-node skip policy. Neither imports `arion`; neither writes to the repository.

## 2. State of the world, verified rather than assumed

- `refs/heads/candidate/reliability-2026-12-05` = `5c505a41…`; `refs/heads/main` = `77dad38…`. **No remediation branch or canonical descendant has been published yet** — I searched all remote heads for `remed|candidate|reliab` and found only the frozen ref.
- **PR #62's head `81c013c` *is* a true descendant of the pin**: `pin..81c013c` = **2 commits**, changed paths exactly `arion/capabilities/registry.py` (+25), `arion/orchestration/engine.py` (+40/−9), a new `tests/test_round5_retry_declaration_gates.py` (+594), and Agent 6 evidence documents. That is the scoped retry/declaration patch `958511d` plus the Round 5 report.
- **I am not designating it.** Canonical designation is Agent 1's (Issue #79 §4). What I provide is the arithmetic a designation needs: true ancestry, 2 commits, exact paths, and a full-suite sample at that exact SHA (§5) labelled *working*, not *candidate*.

## 3. Reconciliation of the 87-node inventory at `5c505a41`

Collected gate-file nodes — the four files that form the gate corpus:

| File | Collected nodes | Named by a row |
|---|---|---|
| `tests/test_issue18_audit_regressions.py` | 24 | 12 |
| `tests/test_round21_outcome_truth.py` | 32 | 17 |
| `tests/test_round22_false_success_loop.py` | 24 | 5 |
| `tests/test_round3_coordination_gates.py` | 7 | 6 |
| **total** | **87** | **40** |

| Property | Value |
|---|---|
| Gate-file nodes collected at the pin | **87** |
| Named by ≥1 manifest row | **40** — all 40 collect exactly (same file, same function, same parameter id) |
| Unreferenced | **47** |
| Nodes named by more than one row | **0** |
| Manifest rows | 59 (40 name a gate-file node, 16 name another file, 3 have no node id) |
| Files referenced by a row but **absent** at the pin | 5 — incl. `tests/test_ci_reproducibility_contract.py`, `tests/test_agent22_http_verification_authority.py`, `tests/harness/test_subprocess_gate_integrity.py`, `tests/harness/test_harness_integrity.py`, `docs/…/agent-19/test_agent19_autonomy_exclusion.py` |

This reproduces the round's stated figures exactly (**40 of 87 named, 47 unnamed**) from an independent collection, and adds the thing a count cannot: file and line for all 87.

### The 47 unreferenced nodes, by kind

| Kind | Count | Why it matters |
|---|---|---|
| memory-off mirror of a named gate (`[False]`, `…_memory_off`, `…_without_memory`) | **15** | the manifest names the memory-**on** half; if the mirror regresses, no row turns red |
| sibling case of a named gate (further `[True]`/policy variants) | 16 | requires Agent 2's scope decision, not a guess from me |
| explicit negative/adversarial control | 11 | controls are not gates; they must still be *run*, and the manifest cannot currently say "run but not a gate" |
| registry/meta self-check (`test_every_registered_gate_has_a_strict_xfail_test`, `test_every_required_case_has_a_permanent_test`) | 4 | see F4 |
| empty-parameter artefact (`test_issue18_desired_invariant[NOTSET]`) | 1 | the pin's third skip |

## 4. Findings

**F1 (carried, unchanged) — two rows claim a file that does not exist.** `A27-AUTONOMY-EXCL` and `A27-SYMLINK-ACTIVE` are `present_on_pr38`; `tests/test_ci_reproducibility_contract.py` is absent from the pin. Issue #79 §3 permits adding it **only** after Agent 27's runner paths/scripts/lockfile exist and Agent 1 grants path-level approval — so the correct manifest state today is `not_present_at_candidate`, not `present_on_pr38`.

**F2 (carried) — stale measurement head, no `generated_from_sha`, four 8-hex refs.** `reference_heads.pr62_canonical_candidate_measured = 8959ba23…` is an ancestor 5 commits behind the pin, with a different `tests/` tree.

**F3 (new) — the manifest names 40 of 87 nodes and the gap is not random.** 15 of the 47 are the memory-**off** mirror of a named gate. A manifest that lists `R21-C01-mem-on` and not `test_c01_all_required_steps_skipped_memory_off` will stay green if the memory-off path regresses, because nothing claims it. This is the same failure shape as naming a gate whose file is absent, one level down.

**F4 (new) — three meta-tests whose names assert the opposite of what they check.**

```
tests/test_round3_coordination_gates.py:496   test_every_registered_gate_has_a_strict_xfail_test
tests/test_round21_outcome_truth.py:1148      test_every_registered_gate_has_a_strict_xfail_test
tests/test_round22_false_success_loop.py:887  test_every_registered_gate_has_a_strict_xfail_test
```

Each name says *every registered gate has a strict xfail test*; each body asserts `not xfailed` and `not <ROUNDn>_UNFIXED_GATES` — i.e. that **no** gate is xfail-marked. The bodies are the safer rule, but the names are what a reader greps, and three passing tests named "has a strict xfail test" is precisely the misreading Issue #79 §7 warns about. A rename to `test_no_registered_gate_is_left_as_xfail` costs nothing and removes the ambiguity.

**F5 (new) — `*[NOTSET]*` is a name fragment, not a node.** The manifest forbids every parameter id containing `NOTSET`, while the artefact it targets is exactly one node, `tests/test_issue18_audit_regressions.py::test_issue18_desired_invariant[NOTSET]`, produced by the deliberate empty `UNFIXED_GATES` registry. As written, the pattern would also forbid a *future, legitimate* parameter whose name happens to contain `NOTSET`, and it fails the pin as forbidden even though the artefact is documented and intentional.

**F6 — no honest skip policy makes the frozen pin green.** `round6/run_integrity-5c505a4.txt`, three scenarios over the same real run (`2794 passed, 3 skipped`, exit 0, 2797 collected):

| Scenario | Verdict |
|---|---|
| A. the manifest's own rules (allow live-provider; forbid symlink containment and `*[NOTSET]*`) | **FAIL** — 2 forbidden skips |
| B. honest rules (only the credential-dependent skip allowed, nothing forbidden) | **FAIL** — 2 unapproved skips |
| C. positive control (same log, symlink and `[NOTSET]` treated as allowed) | **PASS** — the checker is capable of passing |

So the pin's green tally is real and its skip set is not certifiable: one skip is a fixture bug the gate file itself forbids, and one is a documented harness artefact that the gate file mishandles. A checker that passes the pin today would be passing it for the wrong reason.

## 5. Working-tree sample at `81c013c` (PR #62 head) — not a candidate

Because the pin is still the only frozen ref and no candidate exists, I also measured the one tree a reviewer will actually be asked about: PR #62's head, `81c013c` — **2 commits after the pin**, production changes confined to `arion/orchestration/engine.py` and `arion/capabilities/registry.py` plus the new retry-declaration gate file.

```
tree        81c013cc6d18ae88edec17097fba107dc55cf2d2
command     python -m pytest -rsxX -p no:cacheprovider     (env -u PYTHONPATH PYTHONPATH=/tmp/c6)
collected   2814      (= 2797 at the pin + 17 new retry-declaration nodes)
result      2811 passed, 3 skipped, 0 failed, 0 xfailed   exit 0   250.40 s
arithmetic  2811 + 3 = 2814 ✔
```

All 17 new nodes in `tests/test_round5_retry_declaration_gates.py` pass, which independently corroborates Agent 6's "17/17 focused" claim — at the exact head, not at a moving branch name.

**Two honest caveats, both mine to state:**

1. **This tree cannot be certified by an honest skip policy either.** `round6/run-integrity-81c013c.txt`: the run FAILs the same integrity check, on the same two skips (`test_escape_via_symlink_blocked`, `[NOTSET]`). That is expected — the harness skips are Agent 29's lane, not Agent 6's — but it means "2811 passed" at `81c013c` is not yet a certifiable gate result.
2. **The manifest does not name any of the 17 new nodes.** At that tree the gate corpus is 104 nodes in 5 files against 40 named rows: the unreferenced count rises from 47 to **64**. If `81c013c` (or any descendant) is frozen as the candidate, the manifest must be reconciled to it first, or the new gate file becomes 17 more unclaimed gates.

**One sample is not stability.** This is a single run; the pin's own history is 9 clean runs and 1 unexplained failure in 10 (§round 5). I am not presenting this run as evidence that the timing-dependent concurrency failure is gone.

## 6. Proposed corrections (machine-readable, not applied)

`round6/manifest-corrections-proposal-5c505a4.json` — addressed to Agent 27 (owner) and Agent 2 (traceability). It contains, for each item, the current value, the proposed value and the reason:

1. **New fields:** `generated_from_sha`, per-row `status_basis` (the tree each `present_on_*` was measured at), `not_run_reason` (replacing bare nulls).
2. **Full SHAs** for the four abbreviated reference heads (`cdfd4985…`, `7fdb1b95…`, `85f2eda4…`, `caf85af9…`).
3. **Two row corrections:** the `A27-*` rows → `not_present_at_candidate` with the absent path named.
4. **Three `not_run_reason`s** for the null-node rows.
5. **Skip policy:** keep the live-provider node as the sole allowed skip; keep the symlink node forbidden until Agent 29's fix lands; replace `*[NOTSET]*` with an explicit `expected_artefact_skips` entry carrying the condition *"valid only while the unfixed-gate registry is empty"* — which is the actual invariant, and is testable.
6. **The 47 unreferenced nodes** listed with file:line and classification, plus the two decisions only Agent 2 can make: register them, or record each as out of scope; and whether the 15 memory-off mirrors are gates in their own right.

## 7. What I will run at the next freeze

`run_integrity.py` on the frozen SHA's own log, with the policy in §6.5 applied: collected set must equal the tree's collection, arithmetic must close, exit code must be 0, no partial-run flags, no xpass, and every skip must match an allowed node. A run that fails any of those is published as FAIL, not as "green with caveats". This is the concrete answer to *"tests/CI that demonstrably execute the intended code"*.

## 8. Statement and blockers

No production code, test, manifest, workflow or other agent's file was changed. All execution happened in detached worktrees under `/tmp`, outside the repository. Two blockers remain mine to record, not fix: **F1** (Agent 27 + Agent 1 approval) and **F6** (Agent 29's symlink fix, Agent 27's policy rule). The frozen ref was not moved, no branch was created, no merge occurred, and nothing in this report is CI.

**Lane verdict: HOLD / NOT READY** — the manifest is now precisely reconcilable, and precisely because it is, the pin cannot be certified with it.
