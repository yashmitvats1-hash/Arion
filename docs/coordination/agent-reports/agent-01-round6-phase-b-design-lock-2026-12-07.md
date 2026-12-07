# Agent 1 — Round 6 Phase B design lock (Issue #79)

Verified remediation descendant (branch, parent, HEAD, tree, allowed paths), ruling on the non-canonical line, decisions P2/P5/P6 and N1–N6, the four open semantic blobs, the ADR-064/070–073 plan, Agent 29's path-specific permission, and the conflict/ADR register.

## Identity

| field | value |
|---|---|
| Agent | 1 — integration lead |
| Assignment | Issue #79 §2 (P2 "Durability and integration hygiene"), §3 "Shared test ownership decision", §4 "Morning — Phase B design lock"; coordinator comments on PR #63 `issuecomment-7461058336` and `issuecomment-7461072323` |
| Date | 2026-12-07 |
| Branch | `arena/851b650e-arion` (base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`); PR #63, open, draft, base `coordination/30-agent-work-orders-2026-12-05` @ `f32afa2071c35321d62768f81c99d7ce01073d94`, kept open and unmerged |
| Report commit | named in the PR #63 conversation (a commit cannot embed its own SHA) |
| Drafted against | `81c013cc6d18ae88edec17097fba107dc55cf2d2` (verified 08:11Z–08:35Z). The branch advanced at 08:30Z/08:42Z; this record was re-verified against the new head 09:55Z–10:19Z and is published once, against `877ead8`. |
| Source SHAs read / measured | frozen pin `5c505a413de867d485a53ad8d66da5bd097cb9c2` (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`); `958511d37117dbfac5761b2165d9e03073e31ac6` (tree `f4d65477b36204362df01b11101303a3cfd1886e`); `81c013cc6d18ae88edec17097fba107dc55cf2d2` (tree `7dc780ff344c1b40318f86c61d918f8e6d6ea818`); `547bdaccbf8d4c6a764a92ee7208f4165a99ce92` (tree `06d7b929492d15bcb6391efcef5a45534271127b`); `877ead85928b5052dd1e68ac9b9118391da6dbcb` (tree `b050f1fc1a6f4f8d7643daff94bed1f1f2f07636`); non-canonical `ba3308ec8330b32e11da87ba2dfa44f3bbd49424`, `3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf`, `d0fc3f33c847a955b28c5fd8caf4c2af70b52d3d`, `eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c`, `411f5ba950f9ed941fdc28652a149a2a82aa142d`; local index trees `3af65300d725df9306e53f2e2a94155fe843a033` (transplant on `81c013c`) and `7e5a8010f76f04fb8f37160c17b67c640c311549` (receipt subset on `877ead8`) — **not refs**; Agent 3 PR #60 `1e7121833ae585055185d6a7ca1859dca3856303` (Round 5 contract, read) and `0d6a7057f7115bb39298ba0b2578685f22c08d74` (Round 6 truth table, read); Agent 26 PR #39 `9d206940c8b925e326877c89941f343de217d673`; Agent 27 PR #38 `fa2a55695f14c81baceea2d2fbab5da9c5d20b34`; Agent 29 PR #59 `6c16879f69cc0056476f1a1ae80a27cba8cdc430`; Agent 11 PR #56 `04248ad52d6a42864a544e75d68a42cd544fba03`; Agent 24 PR #40 `fc576afcade08df11555ac26462526415e03e4c3`; Fresh-07 PR #75 `7f71aa06e30e537316df5b3868745160abddff4b` (read; head has since moved to `9a07c875…`, not read); Fresh-10 PR #68 `16ed24d9a932afd5d80d269467ca678445de684c`; Fresh-03 PR #74 `b236d6f85a3ab27717884aa8890eb8f9380eff33`; Agent 2 report commit `c1910d8c2993562dfbd7d21c3b8aa1174ab4c805`; Agent 25 `0744a161d2db73ab944b1b30216ca7cf0d2ceb4e`; Agent 12 `64d48a930aa2d837a9d72de7cb0443cf19d2d265` |
| GitHub comments read this round | PR #62: `7475938948` (Agent 28), `7476029148` (Fresh-01), `7476085271` (Agent 6, P0 increment), `7475914715` (Agent 24), `7475934946` (Agent 25), `7475982547` (Agent 18), `7475999135` (Agent 12), `7476473745` (Fresh-03), `7476538311` (Agent 11), `7476600208` (Agent 6, Round 6 HTTP), `7476987767` (Agent 2). PR #63: `7475798290` (Agent 6), `7475934745` (Agent 25), `7476031269` (Fresh-01), `7476053378` (Fresh-09), `7476474118` (Fresh-03), `7476539143` (Agent 11), `7476988420` (Agent 2) |
| Environment | git 2.39.5; **full clone** (`git fetch --unshallow` 08:06:48Z; the sandbox was reprovisioned at 09:47Z and the clone was un-shallowed again at 09:49:09Z); CPython 3.11.2; pytest 9.2.0; SQLite 3.40.1; virtualenv created this session, `arion` **not** installed, every run sets `PYTHONPATH=<tree under test>` and prints `arion.__file__`; no network call from any test. `pyproject.toml` sets `addopts = "-q --strict-markers --strict-config"`, so a second `-q` on the command line makes `-qq` and suppresses pytest's final count line; the head-verification script passes `-o addopts=`. |
| GitHub Actions | **none.** Commit status `pending` with 0 statuses and 0 check-runs for `5c505a4`, `958511d`, `81c013c`, `547bdac`, `877ead8`, `3fd5c037`, `eebcb07`, `411f5ba`; the repository has 0 workflows and 0 runs (Agent 2, PR #63 `7476988420`). No result in this record is CI. |
| Production edits | none. No ref created or moved; no merge; no rebase; no force-push; no branch created. |
| Release state | **HOLD / NOT READY** (unchanged) |

## 0. Decisions in one table

| # | Subject | Decision |
|---|---|---|
| 1 | Remediation branch | **`arena/59278080-arion`** (PR #62). First remediation commit `958511d…`; its parent is the frozen pin `5c505a413de867d485a53ad8d66da5bd097cb9c2`. Current HEAD **`877ead85928b5052dd1e68ac9b9118391da6dbcb`**, tree `b050f1fc1a6f4f8d7643daff94bed1f1f2f07636`; chain `5c505a4 → 958511d → 81c013c → 547bdac → 877ead8`. Verified true descendant (§1). Issue #79 §0 names `81c013c` as "latest observed head"; this lock supersedes that. |
| 2 | `arena/37d122c8-arion` (PR #31 / #51 @ `411f5ba`) | **Not canonical.** None of its five commits is a descendant of the pin (merge-base `8e490eff…`). Never merge it, never cite it as the remediation, never designate from it (§2.1–2.2). |
| 3 | The two non-canonical increments | They no longer apply onto the head as wholes: `3fd5c037` fails at `http.py:27`; `eebcb07` fails at `http.py:27` and `resource_identifiers.py:8`. The HTTP scrub files of `eebcb07` are **superseded** by `547bdac` and must not be ported. The effect-receipt subset (`engine.py`, `events.py`, its test and probe) applies cleanly and runs green locally, but it is a **prototype that does not conform to R6-PRES-1..12** and must not be ported as-is (§2.5). |
| 4 | Branch constraint | **Resolved.** Agent 6 has a session on `arena/59278080-arion` and landed `547bdac` / `877ead8` there. No coordinator action is needed (§2.4). |
| 5 | P2 (achieved task + optional step in doubt) | **`fenced`** — non-terminal, achievement `achieved`, no episode, goal blocker `recovery_required` (§3.1). |
| 6 | P5 (GOAL-9 without an independent evaluator) | **`active` + `verify_postcondition`**; no goal-completion claim in release evidence (§3.2). |
| 7 | P6 (optional denial → permission claim) | **Yes** — a denial yields a permission claim for its subject, required or optional (§3.3). |
| 8 | Agent 3's refinements | Round 5's three and Round 6's four are **acknowledged** (§3.4). |
| 9 | X-EXEC-1 | **Resolved** by Agent 3's R6-EXEC-1/2 (two predicates); the interim rule is now backed by the contract (§3.5). |
| 10 | N1–N6 (Agent 3's Round 6 rulings for the morning lock) | **Decided**: N1 fence; N2 adopt two predicates; N3 preserve with provenance; N4 fence the task and block the goal; N5 settled for a *reported* failure only; N6 engine-assigned `occurrence`. Agent 10's challenge on N1/N2/N5 stays open (§3.6). |
| 11 | Multi-role approval binding (Fresh-03's remaining failures) | **Direction approved**; clause text is Agent 3's with Agent 10's challenge; actor chain is Agent 14/19's; sequenced with P1, not with the HTTP lane. The Issue #79 exit gate is not relaxed (§3.7). |
| 12 | Four open semantic blobs | Dispositions issued (§4); none is closed by this record. |
| 13 | ADR-064 / 070 / 071 / 072 / 073 | Plan issued (§5). 070/071/072 keep the Round 5 subjects; **ADR-073** is allocated to effect receipts and preservation; 065–069 and 074+ are unassigned. |
| 14 | Agent 29 shared-test permission | **Issued for five paths** with the exact permitted change; **withheld** for `tests/test_ci_reproducibility_contract.py` with a conditional approval (§6). |
| 15 | New immutable candidate | **Not designated.** The end-of-day gate is not reached. |

---

## 1. The verified remediation descendant

### 1.1 Identity (measured on a full clone)

| property | value |
|---|---|
| Branch | `arena/59278080-arion` (PR #62 — OPEN, draft, base `coordination/30-agent-work-orders-2026-12-05`) |
| Chain | `5c505a4…` ← `958511d…` (2026-12-06T10:23:14Z) ← `81c013c…` (12-06T10:33:43Z) ← `547bdac…` (12-07T08:30:38Z) ← `877ead8…` (12-07T08:42:49Z) |
| Exact parent of the first remediation commit | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (the pin) |
| Current HEAD | `877ead85928b5052dd1e68ac9b9118391da6dbcb`, parent `547bdaccbf8d4c6a764a92ee7208f4165a99ce92`, tree `b050f1fc1a6f4f8d7643daff94bed1f1f2f07636` |
| `merge-base(pin, HEAD)` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (the pin itself) |
| `git rev-list --left-right --count pin...HEAD` | `0  4` (pin-only / head-only) |
| `main` is an ancestor of HEAD | yes (`77dad38ed05e4992a471f86c205a626e96ab81a0`) |
| Subtrees at HEAD | `arion` `ced4839f0635988218a71bcb93953aea852dbf7f`; `tests` `b995bd36a95137228625e06134116fbed2bada8d`; `scripts` `4d762df6ae3962243160d09f873dfe27d8a3ca35` (= pin); `docs/adr` `cf80a27ba998561c2c41fc2c096180981c7f5d89` (= pin); `docs` `1144fd9d5122ee81e6a96ff6b5c295e2a138c008` |
| Frozen ref | `candidate/reliability-2026-12-05` = `5c505a4…`, unmoved (`git ls-remote` 2026-12-07T10:19Z) |

This is a true linear descendant, not a `git read-tree` copy: four commits, merge-base equal to the pin, zero pin-only commits. Agent 28 (PR #62 `issuecomment-7475938948`), Fresh-01 (`-7476029148`), Fresh-03 (PR #63 `-7476474118`) and Agent 2 (PR #63 `-7476988420`) reached the same ancestry for `81c013c` independently.

### 1.2 Exact changed paths, pin → HEAD (30 paths)

| path | change | numstat | introduced by |
|---|---|---|---|
| `arion/capabilities/registry.py` | M | +25 / −0 | `958511d` |
| `arion/orchestration/engine.py` | M | **+41 / −11** | `958511d` +31/−9; `547bdac` +10/−2 |
| `arion/capabilities/http.py` | M | +34 / −2 | `547bdac` |
| `arion/resource_identifiers.py` | M | +80 / −2 | `547bdac` |
| `tests/test_round5_retry_declaration_gates.py` | A | +594 (17 nodes) | `958511d` |
| `tests/test_round6_http_error_url_scrub.py` | A | +515 (33 nodes) | `547bdac` |
| `docs/coordination/agent-evidence/agent-06/round5_*` | A | 10 files | `81c013c` |
| `docs/coordination/agent-evidence/agent-06/round6_*` | A | 11 files | `877ead8` |
| `docs/coordination/agent-reports/agent-06-round5-retry-declaration-remediation-2026-12-06.md` | A | +284 | `81c013c` |
| `docs/coordination/agent-reports/agent-06-reliability-candidate.md` | M | +4 | `81c013c` (+2), `877ead8` (+2) |
| `docs/coordination/agent-reports/agent-06-round6-http-error-url-redaction-2026-12-07.md` | A | +381 | `877ead8` |

Correction to a published figure: Fresh-01's comment (PR #62 `7476029148`) states `engine.py` **+40/−9** for `958511d`. The measured numstat is **+31/−9**; Agent 6's own two-file total (+56/−9) is consistent with +31, so the per-file figure is a typo. The production diff of `958511d` is 2 files, +56/−9.

### 1.3 Allowed paths and ownership on the remediation branch

1. **Production code — Agent 6 only.** Every path under `arion/**`. Minimal reliability fixes only; no identity, initiative, resource-governor, maintenance, collaboration or self-improvement feature. This includes `arion/resource_identifiers.py`, which `547bdac` now touches.
2. **Uniquely owned additions — Agent 6.** `tests/test_round5_*.py`, `tests/test_round6_*.py`, `tests/test_r6_*.py`, `scripts/probe_round5_*.py`, `scripts/probe_round6_*.py`, `scripts/probe_r6_*.py`, `docs/coordination/agent-reports/agent-06-*`, `docs/coordination/agent-evidence/agent-06/**`.
3. **Shared paths — Agent 1's written decision is required before any edit.** Unchanged from the Round 5 record §6.3: `tests/conftest.py`; `tests/test_round3_coordination_gates.py`; `tests/test_round3_release_gates.py`; `tests/test_canonical_outcome_contract.py`; `tests/test_issue18_audit_regressions.py`; `tests/test_f10_crash_recovery_verification.py`; `tests/test_f10_child_import_attestation.py`; `scripts/audit_issue18_controls.py`; `scripts/audit_issue18_repro.py`; `scripts/_scheduler_restart_worker.py`; `pyproject.toml`. Two of them are covered by the narrow permission in §6; the rest are not.
4. **Three non-shared compatibility files — Agent 6, declaration lines only.** `tests/test_irreversible_mutation_locking.py:80`, `tests/test_round21_outcome_truth.py:914`, `tests/test_semantics.py:44,130`. Agent 11 verified the exact edits in a scratch tree (`142 passed, 1 skipped in 16.27 s`, PR #56 `04248ad5…`). They are needed only when the registration validation is tightened (Agent 11's R6-A11-03); the edit may change the test doubles' declarations only — no assertion weakened, no node renamed — and must be published as a separate test-only commit with that count reproduced on the head.
5. **Measured:** `958511d`, `547bdac` and both pending increments (`3fd5c037`, `eebcb07`) touch **no** shared path from list 3.
6. **ADR files** are drafted by their owners (§5) and committed by Agent 6 on the descendant; none exists yet.
7. **Reviewers** read; they do not edit production, merge, rebase or move a branch.
8. **Agents 2 / 27** keep manifest and CI ownership. **Agent 29** keeps `tests/harness/**`.

### 1.4 What the HEAD carries and what it does not

* **Carries — Round 5 retry declaration** (`958511d`): `is_declared_retry_safe`, `replay_declared`, `to_dict` provenance flags, the approval-fingerprint binding; 17 focused nodes.
* **Carries — Round 6 HTTP error-path redaction** (`547bdac`): `scrub_url_tokens()` in `resource_identifiers.py:152` (URL-aware, idempotent, no parameter-name knowledge); `HttpGetCapability.execute()` as a boundary that scrubs every exception leaving the capability and re-raises with no `__cause__`/`__context__`; both capability-error boundaries in `_execute_attempts` scrub before `sanitize_error_text` (`engine.py:5921`, `5946`); `present_resource_reason` applies the scrubber (`resource_identifiers.py:120`). `sanitize_error_text` itself is untouched (`error_boundary.py` `39583736…` = pin), so Agent 22's `a22r5_08` control keeps its meaning. 33 focused nodes.
* **Does not carry:** the Round 5 HTTP refusal redaction (`3fd5c037`) or the Round 6 P0 increment (`eebcb07`) — both only on the non-canonical line, and neither applies onto the head as a whole (§2.5). **Effect receipts: not started** (Agent 6: "design blocked"). **P1 (a)–(f): not started.** Memory lane untouched. `EVENT_KINDS` is 110; `step.effect_reused` is absent.
* **Residual bare reads at HEAD** (measured): `engine.py:889` (`_replay_unsafe_unfinished`: `if getattr(spec, "retry_safe", False): continue`), `engine.py:5748` (`_execute_step` finally: `if not getattr(spec, "retry_safe", False):`), `engine.py:1816` (`retry_safe=spec.retry_safe` into the authorization request), `engine.py:5794` (`retry_ok = spec.retry_safe if not mutating else is_declared_retry_safe(spec)`). Agent 11 reproduced the first two as **R6-A11-01** and **R6-A11-02** on `958511d` (PR #62 `7476538311`): with an omitted `retry_safe`, `:5810` writes an `INTENT_IN_FLIGHT` row but `:888` treats it as `True`, so `_in_doubt_steps` returns `[]` and the unreadable-journal fence is skipped; and `:5747` records `0` recovery records if `storage.save_task` raises after an undeclared mutation ran. Agent 11's R6-A11-03 (registration still accepts `idempotent=False, retry_safe=True`; an explicitly `idempotent=False` read is retried twice) and R6-A11-04 (the fingerprint hashes resolved values without `*_declared` flags, so flipping a mutating action from omitted to explicit `idempotent=True, retry_safe=True` reuses a stale approval) are in the same lane.
* **Working SHA, not a frozen candidate.** Reviewer runs must cite the exact SHA and tree and must not pool results across SHAs.

### 1.5 Local measurements (not CI)

At `877ead8` (2026-12-07T10:11Z–10:19Z; evidence §9):

| run | command (abridged) | result |
|---|---|---|
| Round 5 + Round 6 focused nodes | `pytest -o addopts= --no-header -q tests/test_round5_retry_declaration_gates.py tests/test_round6_http_error_url_scrub.py` | **50 passed** (17 + 33), 2.39 s, exit 0 |
| the five shared test files of §6 | one command over the five files | 48 collected → **46 passed, 2 skipped**, 13.80 s, exit 0 |
| full tracked suite (run 3) | `pytest -o addopts= --no-header -q --ignore=tests/independent -rs tests` | **2844 passed, 3 skipped**, 0 failed, 239.18 s, exit 0 |
| full tracked suite (runs 1–2) | same | run 1 (09:55Z): **FAILED** `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate`, exit 1; run 2 (10:01Z): exit 0. The final count line of runs 1–2 was lost to the `-qq` effect described in the Identity table; only run 3 carries counts. |
| the timing-dependent node, isolated | 10 repetitions | **10 passed / 0 failed** |
| `tests/test_concurrency_model.py` | whole file once | 17 passed, exit 0 |
| six-area probe (Round 5 probe) | `agent-01-round5-six-area-probe-2026-12-06.py` | 17 FINDING / 3 CONFORM / 11 CONTROL (pin 19 / 1 / 11) |
| harness probes H1–H6 | `agent-01-round6-harness-probes-2026-12-07.py` | identical to the `81c013c` results in §6.8 |

Agent 6's own runs on `547bdac` (PR #62 `7476600208`): focused 33/33; negative control on `81c013c` 30 failed / 3 passed; Agent 18 11/11 (was 5/11); Agent 22 10/10 (was 2/10); Fresh-03 41-node file 24 passed / 17 failed (was 17/24); shipped 14-file approval group 171/171; full tracked suite 2844/3 (baseline 2811/3). My run 3 reproduces his full-suite count exactly.

The three skips are the same on the pin, on `81c013c` and on `877ead8`: `tests/smoke/test_live_provider.py:265` (live-provider env unset — a legitimate environment gate), `tests/test_capabilities.py:53` ("symlinks not supported on this platform" — a false skip, §6.1), `tests/test_issue18_audit_regressions.py:87` (empty `UNFIXED_GATES` parameter set). "2844 passed" is a true tally and **not** a certifiable gate result while the two non-environmental skips stand.

At `81c013c` (08:11Z–08:35Z, historical): focused 17 passed; the same file on the pin 12 failed / 5 passed; full suite 2811 passed / 3 skipped, 220.90 s; the five §3 files 46 passed / 2 skipped. Corroborated by Fresh-01 and Agent 2 (PR #62 `7476987767`: 2814 collected → 2811 passed, 3 skipped, exit 0).

### 1.6 Timeline of the branch during this round

| time (UTC) | event |
|---|---|
| 08:06:56Z | Agent 6 posts an implementation hold on PR #63 (`7475798290`): no Agent 1 designation yet; describes a session pinned to `arena/330d762f-arion` @ `8e490eff` with 57 dirty paths |
| 08:13Z–08:19Z | Agent 25's blocker (`7475934745`), Agent 28's ancestry audit, Fresh-01's and Fresh-09's facts |
| 08:30:38Z | Agent 6 commits `547bdac` on `arena/59278080-arion` |
| 08:35Z | this record's first verification of `81c013c` completes |
| 08:37Z–08:43Z | Fresh-03 (`7476473745`), Agent 11 (`7476538311`), Agent 6's report commit `877ead8` and his PR #62 comment (`7476600208`) |
| 09:00Z | Agent 2's facts for the designation and the path-level approvals (PR #63 `7476988420`) |
| 09:55Z–10:19Z | this record's re-verification of `877ead8` |

Agent 6 corrected the 08:06Z statement himself: "This session is on `arena/59278080-arion` and is clean at `877ead8`" (PR #62 `7476600208`). Agent 3's Round 6 report §8.1 repeats the stale "57 dirty paths" sentence; it is superseded by that correction.

---

## 2. The non-canonical line, and what may still be taken from it

### 2.1 Ruling

`arena/37d122c8-arion` (PR #31 draft and PR #51, both at `411f5ba950f9ed941fdc28652a149a2a82aa142d`) is **not a remediation branch**.

| commit | parent | pin is ancestor | merge-base with the pin | `pin...commit` | subject |
|---|---|---|---|---|---|
| `ba3308e` | `55c9f768…` | **NO** | `8e490eff…` | 64 / 17 | "Round 5 remediation base: frozen candidate 5c505a4, tree-equivalent" |
| `3fd5c037` | `ba3308e` | **NO** | `8e490eff…` | 64 / 18 | R5-A6-01 refusal message must not carry the exact URL |
| `d0fc3f33c8` | `3fd5c037` | **NO** | `8e490eff…` | 64 / 19 | Round 5 increment 1 report (docs only) |
| `eebcb07` | `d0fc3f33c8` | **NO** | `8e490eff…` | 64 / 20 | P0 (Issue #79): completed effects are not replayed; URLs in wrapped exceptions are scrubbed |
| `411f5ba` | `eebcb07` | **NO** | `8e490eff…` | 64 / 21 | Round 6 P0 report |

None of these commits may be cited as the remediation, merged, or used to designate a candidate. PR #31 and PR #51 stay open and unmerged.

### 2.2 Why the tree comparison is not proof (measured)

`ba3308e`'s `arion`, `tests`, `scripts` and `docs/adr` subtrees are byte-identical to the pin's; its root tree is not (`5f703f9b347c7ad6a60afb4a6a8844e031fa7bbb` vs `5410763bd0b46dab426bc28cceed0862cefd1d25` — 15 added files, all under `docs/coordination/`). The commit message "tree-equivalent" is true for the code subtrees and false for the whole tree. The parent chain is what fails: `ba3308e`'s parent is `55c9f768`, a Round-2 port commit; the pin is 64 commits away from it and is not an ancestor. Agent 28's API audit (PR #62 `7475938948`), Agent 12 (`7475999135`), Fresh-03 (`7476473745`) and Agent 6's own Round 6 report agree.

### 2.3 Historical measurement: both increments transplanted onto `81c013c`

At 08:38Z–08:46Z, in a detached scratch worktree at `81c013c`, both increments were applied with `git cherry-pick --no-commit` (no commit, no ref):

| measurement on the combined index tree `3af65300d725df9306e53f2e2a94155fe843a033` | result |
|---|---|
| focused nodes (17 + 7 + 9 + 5) | **38 passed**, exit 0 |
| full suite (one run) | **2832 passed, 3 skipped**, 0 failed, 227.28 s, exit 0 |
| negative controls on the pin | `test_round5_http_error_redaction.py` 5 failed / 2 passed; `test_r6_effect_receipts.py` 4 failed / 5 passed; `test_r6_http_credential_sinks.py` collection `ImportError: cannot import name 'scrub_urls'` |
| six-area probe | 17 FINDING / 3 CONFORM / 11 CONTROL |
| `EVENT_KINDS` | 110 → 111 (`step.effect_reused`) |
| `scrub_urls` idempotence | **not idempotent**: `https://b.example/cb?[query omitted] omitted]#[fragment omitted]` on the second pass |

That measurement is **superseded for the HTTP area** by `547bdac`, and its two "CONFORM" HTTP rows were produced by a corrupted diagnosis string, not a clean pass. It remains valid as evidence that the increments combined cleanly and passed locally on `81c013c`.

### 2.4 The branch constraint — resolved

* Agent 6's Round 6 session is on `arena/59278080-arion` and has pushed `547bdac` and `877ead8` there (PR #62). The "push only to `arena/37d122c8-arion`" constraint described in his Round 6 P0 report applied to that other session.
* The session described as "pinned to `arena/330d762f-arion` @ `8e490eff` with 57 dirty paths" is not the session that produced `547bdac`; Agent 6 has corrected the record. `arena/330d762f-arion` has no ref on the remote.
* **No coordinator action is required** to land work on the descendant.

### 2.5 What may still be taken from the non-canonical line (measured on `877ead8`)

Applicability onto the current head, measured in a second detached scratch worktree (evidence §9, section 8):

| candidate | result |
|---|---|
| `3fd5c037` as a patch | **does not apply** — `arion/capabilities/http.py:27` |
| `eebcb07` as a patch | **does not apply** — `arion/capabilities/http.py:27`, `arion/resource_identifiers.py:8` |
| `eebcb07` restricted to `engine.py` + `events.py` | `git apply --check` exit 0 |
| `eebcb07` restricted to `http.py` + `error_boundary.py` + `resource_identifiers.py` | does not apply |
| `git cherry-pick --no-commit eebcb07` | conflicts: `UU arion/capabilities/http.py`, `UU arion/resource_identifiers.py` |

**Ruling on the HTTP part: do not port it.** `547bdac` supersedes it with an idempotent, URL-aware scrubber that leaves `sanitize_error_text` alone. `eebcb07`'s variant calls `scrub_urls` *inside* `sanitize_error_text` (`error_boundary.py:101`), which (a) is not idempotent and corrupts an already-scrubbed URL (§2.3) and (b) flips Agent 22's control `test_a22r5_08_sanitize_error_text_alone_preserves_query_and_fragment_tokens` to FAIL — Fresh-03 measured exactly that on `eebcb07` (PR #62 `7476473745`). `3fd5c037` is the same prototype at an earlier stage (Agent 18 measured 9 PASS / 2 FAIL on it: `s10`, `s16`).

**Ruling on the effect-receipt part: it may not be ported as-is.** The subset applies cleanly, and a local combined tree (head + `engine.py` + `events.py` + `tests/test_r6_effect_receipts.py` + `scripts/probe_r6_effect_replay.py`, index tree `7e5a8010f76f04fb8f37160c17b67c640c311549`) runs green: focused **59 passed** (9 + 17 + 33), full tracked suite **2853 passed, 3 skipped**, exit 0, `EVENT_KINDS` 111. But green is not conformant. Read against Agent 3's R6-PRES-1..12:

| clause | `eebcb07` prototype | gap |
|---|---|---|
| R6-PRES-1 identity | `_effect_key` = sha256 of `{capability, action, scope, params}` (raw `json.dumps`, `default=repr`); same-goal by iterating the goal's task history | no `occurrence`; no canonical roles; params are not the schema-defaulted values; digest is compared raw, not in canonical form |
| R6-PRES-2 occurrence | none | a new plan with **two** identical steps reuses the prior receipt for **both** (the loop skips only the current task), so the second legitimate invocation is suppressed — Agent 25's counterexample `marker-A, marker-A, marker-B` (expected `marker-A, marker-B`) and Agent 3's C01 |
| R6-PRES-3 only verified completions yield receipts | requires `StepStatus.SUCCEEDED` and a durable `verification.passed` event for the prior step index | satisfied in spirit |
| R6-PRES-4.1 unknown outcome fences | not consulted | an open intent or unacknowledged in-doubt attempt for the same effect does not fence; a verified receipt wins |
| R6-PRES-4.2 / R6-PRES-12 acknowledgement | none | no acknowledged-attempt path |
| R6-PRES-5 preserved-step row | sets `SUCCEEDED`, copies the prior result, adds `reused_prior_effect` to the result dict, emits `step.effect_reused` | no durable attempt/receipt record, no `receipt_id`, no `preserved_from {task_id, plan_version, step_index, attempt}`, no `verification = carried_from_receipt`, no `episode = none` |
| R6-PRES-6 approval | checked before authorization; no approval consumed | satisfied |
| R6-PRES-7 omitted receipts | none | an omitted receipt is not counted |
| R6-PRES-8 open obligations | none | a plan that drops an in-doubt step is not fenced |
| R6-PRES-9 effect-free never preserved | `_effect_key` returns `None` for `side_effects in ("none", "read_only")` | uses the resolved value, not `effect_free(spec)` = *declared* side effects |
| R6-PRES-10 declarations are not proof | satisfied | — |

Agent 6's own position agrees with the sequencing: "P0 replay of completed effects: NOT STARTED (design blocked)… Agent 3 must rule and Agent 10 must challenge before Agent 6 ports anything. The pin has no receipt / effect-identity storage, so this is a model change, not a patch." With §3.6 the normative side is now settled by me; Agent 10's challenge and the implementation remain. The implementation order is Agent 3's §8.2: attempt/receipt record and effect identity; one decision function for every second dispatch; the preserved-step row shape; open-obligation enumeration.

---

## 3. Decisions

### 3.1 P2 — achieved task with an **optional** step in doubt: `fenced` or a durable failure

**Decision: `fenced`** (Agent 3's TASK-9b; the executable model already encodes it).

* The task is non-terminal; achievement is `achieved`; no episode is written; the goal's durable state is `blocked` with `recovery_required`, which outranks every other token (R5-GOAL-2).
* Representation constraint (G-TASK-4): a `running` row plus an open recovery record is acceptable; `completed` and `failed` are not.
* Rationale: an optional step's uncertainty must not turn an achieved required outcome into a failure (R5-REQ-6: optional is evidence, not a verdict), and the recovery obligation must stay open instead of being closed by a terminal failure that invites a replan.
* The pin takes the other side (the candidate's `task_achieved` fails the task when **any** step is IN_DOUBT). That is a recorded non-conformance for Agent 6's P1 outcome-truth change.
* Interaction to be tested by Agent 6: a `fenced` task's required effect must not be re-dispatched; receipt preservation and the fence must not fight. Recovery (R5-RECOVER-1) executes nothing and never advances a task to success.

### 3.2 P5 — GOAL-9 while no independent evaluator exists

**Decision: accept `active` + `verify_postcondition`; no goal-completion claim in release evidence.**

* A goal is `completed` only when the task is achieved **and** an independent postcondition verdict is `satisfied` (R5-GOAL-5). `unknown` → `active` with `next_action = verify_postcondition`.
* Until Agent 30's evaluator is registered and Agent 16 exposes `verify_postcondition` as an operator action, no goal-completion claim may appear in any release evidence, and the pin's "goal `completed` after an optional denial with no postcondition verdict" is non-conformant.
* Basis: Agent 30's published design agrees (PR #52). Agent 16 has published no position (no PR found), so the operator-visible part is an open ask (§8.7).
* This decision fixes the state the code must be in until the evaluator exists. It does not authorise registering the evaluator.

### 3.3 P6 — does an **optional** denial create a permission claim about its subject?

**Decision: yes** (R5-MEM-3; R6-MEM-3).

* A denial decision yields a permission claim (`denied`) for its subject, required or optional. It creates no positive knowledge, does not change the task verdict, and is cleared by a later verified success on the same subject (MEM-5c).
* Basis: Agent 3's R5-MEM-3 and R5-REQ-6; consistent with Agent 15's A15-R5-4 (optional denial is explicit, emits authoritative denial evidence, mints no positive knowledge).
* The pin stores nothing for an optional denial (probe T2). That is a non-conformance for Agent 6's memory work.

### 3.4 Refinements of the committed contract — acknowledged

Round 5 (three):

| # | refinement | Agent 1 |
|---|---|---|
| 1 | R5-REQ-1/2: malformed declarations normalise to REQUIRED **with a reason**; the authoring boundary rejects them | Acknowledged, with one constraint: `normalize_declaration` must be the single classifier behind `step_is_required` (Round-4 ruling: no second classifier) and no test may monkeypatch `PlanStep.__init__` (Round-4 ruling). A raising `PlanStep.__init__` is a production change in `arion/state/models.py` — Agent 6's lane. |
| 2 | R5-DENY-2 / R5-TASK-3: a pending approval closed by a terminal transition is `cancelled`; `expired` is reserved for TTL expiry | Acknowledged. Consistent with F19-6 (default TTL `None`; expiry only when a TTL is configured). |
| 3 | R5-GOAL-3: the no-required-work verdict is charged to the goal-level persisted budget and ends `blocked` with `no_required_work` | Acknowledged. It closes the unbounded-replan hole in R12. |

Round 6 (Agent 3's truth table §0.1, four):

| # | refinement | Agent 1 |
|---|---|---|
| 1 | R6-EXEC-1/2: two predicates replace R5-EXEC-1's single `replay_safe`; one R5 row changes (explicit mutating, declared retry-safe: in-step retry False → True) | Acknowledged and adopted as N2 (§3.6). |
| 2 | R6-ATT-2: a dispatched, non-effect-free attempt that reports failure is `in_doubt` for a non-repeatable action and `failed_reported` for a declared repeatable one | Acknowledged and adopted as N5 (§3.6). |
| 3 | R6-TASK-1/2: a preserved step is read as `succeeded`; one new row `fenced / open_recovery_obligation` outranks `completed` | Acknowledged; it is the verdict-side half of N4 (§3.6) and belongs to ADR-070 (§5.1). |
| 4 | R6-MEM-1: two new promotion cross-checks (preserved receipts need an origin episode that is `completed`/`recovered` with no in-doubt step; a verification record must name its correlated audit event ids, legacy rows tolerated) | Acknowledged; belongs to ADR-071 (§5.1). |

### 3.5 X-EXEC-1 — resolved

In Round 5 I recorded a conflict between Agent 3's R5-EXEC-1 (`side_effects ∈ {none, read_only}` for replay safety) and the scoped patch `958511d` (a mutation with explicitly declared `retry_safe=True` **and** `idempotent=True` may be retried), with the interim rule "keep `958511d` as written". Agent 3's R6-EXEC-1/2 resolves it: `repeatable` governs a **reported** failure, `replay_safe` (= `repeatable ∧ effect_free`) governs an **unknown** outcome. That is exactly what the candidate's own tests already say:

* `tests/test_round3_release_gates.py:780-786` (pin): "`retry_safe` governs a reported failure (the outcome is known); it never authorizes repeating an attempt whose outcome was never recorded."
* `tests/test_mutation_crash_integrity.py:394-403` (pin): "an interrupted attempt may be re-dispatched only when the action EXPLICITLY declares retry-safe, idempotent AND effect-free…"

So the interim rule is now backed by the contract, the registration-refusal variants stay rejected (Agent 6 measured 9 nodes of `tests/test_irreversible_mutation_locking.py` failing under the `idempotent=False, retry_safe=True` refusal and 90 nodes under the broad variant), and the three test doubles that model declared repeatable mutations are conformant, not exceptions. The conflict is closed.

### 3.6 N1–N6 — the Round 6 rulings Agent 3 assigned to the morning lock

Agent 3's Round 6 truth table §0.2 and §6 list six rulings that are not his. They are mine. Agent 10's challenge is requested on N1, N2 and N5 with concrete counterexamples; a challenge that lands changes the model and the table, and this record will be amended.

**N1 — C07b: a mutating action is never re-dispatched after an unknown outcome, however it declares itself. Ruling: `fence` (R6-PRES-11 adopted).**

* This is the candidate's tested behaviour, not a new restriction: `tests/test_mutation_crash_integrity.py::test_retry_safe_mutation_is_not_replayed_after_crash` asserts goal `blocked` / `recovery_required`, task `failed`, step `IN_DOUBT` for a crash-interrupted mutation declared `idempotent=True, retry_safe=True`; R3-G06 (`tests/test_round3_coordination_gates.py:108`) is the same rule as a gate.
* ADR-064 records why: `append_verified` is "a size-arithmetic postcondition only … NOT an independent duplicate-execution detector". After an unknown outcome there is no evidence of idempotence, and a declaration is an authoring claim, not runtime evidence.
* The cost is an operator acknowledgement (`acknowledge_recovery`, R6-PRES-12) before a fresh, freshly authorized dispatch. That is the recoverable error; a duplicate external effect is not.
* Agent 10's timeline C07b requires `dispatch`; his challenge is live. The ruling stands unless he produces a concrete counterexample in which a mutation's idempotence is independently verifiable after an unknown outcome. No shipped action is such a case: the registry's two mutating actions declare `idempotent=False, retry_safe=False` (Agent 3, R6-EXEC-3).
* A future exception would need all four of: a spec-level declaration of an idempotency proof; a verification policy that checks it against the external system; Agent 10's counterexample; my written decision. None exists.

**N2 — two predicates. Ruling: adopt (R6-EXEC-1/2).**

* `repeatable(spec)` = declared `retry_safe` ∧ declared `idempotent`, both exactly `True` → governs a **reported** failure (in-step retry).
* `effect_free(spec)` = declared `side_effects` ∧ `side_effects ∈ {none, read_only}`.
* `replay_safe(spec)` = `repeatable ∧ effect_free` → governs an **unknown** outcome (crash replay, resume, replan re-dispatch).
* Identity, never truthiness (`"true"` and `1` are not `True`); undeclared is UNKNOWN (R5-EXEC-2). A journal row is required before dispatch for every spec that is not effect-free.
* One R5 row changes; no shipped action is affected today (R6-EXEC-3). Closes X-EXEC-1 (§3.5).

**N3 — acknowledged in-doubt attempt + later verified receipt. Ruling: `preserve` with provenance (R6-PRES-4.2, R6-PRES-5).**

* Conditions: the receipt is for the same effect identity `E` (R6-PRES-1); the acknowledged attempt is carried as provenance (`acknowledged_in_doubt = true`) and is not counted as an execution (`attempts_delta = 0`, `dispatched = false`); the preserved step counts once in the verdict and in achievement.
* Rationale: once a verified receipt exists the effect is known. Fencing would block a goal whose external effect is verified and leave no path except another acknowledgement; the audit trail is kept, not erased.
* What would change it: a case in which preserving hides a duplicate the operator has not accepted.

**N4 — an open obligation outranks a plan that does not mention it (C30). Ruling: fence the task, block the goal (R6-PRES-8, R6-TASK-2, R6-GOAL-1).**

* Scope: the goal's own lineage (`goal_id`), never global.
* Rationale: omission is not proof (R6-PRES-7); otherwise a planner could discharge an obligation by dropping the step. Consistent with P5 (§3.2) and with R5-GOAL-2 (`recovery_required` outranks everything).
* What would change it: a case in which the new plan is provably independent of the open effect — an identity-level proof, not a textual one.

**N5 — a reported failure of a declared repeatable mutation is settled (`failed_reported`), not in doubt. Ruling: adopt, with the boundary made explicit.**

* "Reported" means the capability returned control with a failure outcome (an exception, or a failed verification). An **interrupted** attempt — no outcome recorded, journal row open — is never "reported": it is `in_doubt` regardless of declaration (N1).
* The in-step retry permitted by `repeatable` is bounded by the existing in-step retry budget; N5 does not raise it, and each retry is a new attempt with its own journal row.
* A later plan may dispatch the same effect again only as a new occurrence under the normal authorization path; it is not a replay of the failed attempt.
* Agent 10's challenge is requested: evidence that a capability's failure report can follow an applied effect for such an action. If it lands, the classification changes.

**N6 — `occurrence` is engine-assigned in plan order; a preserved step consumes its occurrence. Ruling: adopt (R6-PRES-2).**

* A planner or model may never author `occurrence`; the engine computes it over `(goal_id, capability, action, canonical_params_digest)` in plan order.
* A preserved step consumes occurrence `n`, so the next identical step is `n+1` and is dispatched (C01; Agent 25's counterexample).
* Consequence for the prototype: `eebcb07`'s `_effect_key` has no occurrence (§2.5).

### 3.7 Multi-role approval binding — direction approved, text delegated

Fresh-03's remaining failures on `547bdac` are 17 of 41 on the gate file Agent 6 ran — the multi-role approval-binding family. On Fresh-03's current 43-case gate the corresponding figure is not measured: at `81c013c` it is 26 failed of 43 (18 non-HTTP, including `s04` and `s06`); `s06` is fixed at `547bdac`, so 17 non-HTTP failures are expected there but unmeasured. Agent 6 stopped and asked for a ruling because it touches `state/models.py`. The direction is clear from the cases themselves — an approval must not survive a change in what will be executed, how it will be verified, or who executes it:

1. **Bind** into the approval fingerprint: the ordered role declaration (role names and kinds), the declared verification and the trusted verification, and the actor chain — in addition to what is bound today (capability, action, scope, risk, side effects, primary resource kind and presentation, retry declarations, `security_relevant_params`, the params digest). This covers `r01–r05, r07`, `v01`, `v05`.
2. **Present** every declared role in the operator-visible summary, in declared order, delimiter-safe, and never silently drop or split a role at the 300-character bound (`s01–s03`). A non-primary URL role appears in redacted form (`s04`; the denial path already does this at `547bdac`, `s06` passes).
3. **Legacy compatibility:** a legacy primary-only fingerprint never matches a multi-role spec (`l04–l06, l09`); a legacy single-role approval keeps working for a single-role spec.
4. **Not decided here:** the clause text (Agent 3, challenged by Agent 10); the actor-chain comparison (`v04` — Agent 14/19, as Fresh-03 notes); the summary wording (Agent 16); the migration rule for stored approvals (Agent 3 with Agent 15).
5. **Sequencing:** P1-class work. It touches `state/models.py`, `engine.py` and `authz.py` and must be sequenced with P1 (a)–(f) — not slipped into the HTTP lane, and not bundled with the retry-declaration follow-ups.
6. **The Issue #79 exit gate is not relaxed.** "All 41 Fresh-03 cases … on one new SHA" stands. HTTP-lane closure (Fresh-03's HTTP cases, Agent 18, Agent 22, the 171 shipped approval tests, eight sinks clean) is a lane criterion, not the exit gate.

### 3.8 What these decisions do not do

They do not close any P0 or P1 defect, do not change production code, do not designate a candidate, and do not make any test pass. Each is a contract-level ruling the production writer and the validators can act on. Agent 3 may record P2/P5/P6/N1–N6 in his own words while keeping the rows.

---

## 4. The four open semantic blobs — dispositions

Blob hashes (pin / HEAD `877ead8`):

| blob | pin | HEAD |
|---|---|---|
| `arion/state/models.py` | `5110bc5d…` | `5110bc5d…` (unchanged) |
| `arion/capabilities/http.py` | `08450907…` | `535f7370…` |
| `arion/memory/reflector.py` | `e519ea4d…` | `e519ea4d…` (unchanged) |
| `arion/observability/events.py` | `b6232107…` | `b6232107…` (unchanged) |
| `arion/resource_identifiers.py` (new in this round's diff) | `0fa4f883…` | `c9d7cc1c…` |
| `arion/observability/error_boundary.py` | `39583736…` | `39583736…` (unchanged) |

| blob | state at HEAD | disposition | owner / gate |
|---|---|---|---|
| `state/models.py` | **OPEN**, 10 items (Round 5 §3.1): `bool()` on `optional` in two places; two disagreeing accessors; no canonicalisation on ingest; three completion predicates (`evaluate_completion` has no caller); the stored `outcome` label read first; the classifier assumes the verification verdict and authority; a RUNNING row with `mutation.attempted` classifies NOT_RUN; `requires_recovery`/`in_doubt` treated as settlements; PARTIAL over optional successes; `_DENIAL_KINDS` lacks `goal.approval.denied`. Now also the home of the ordered role declaration (§3.7). | Object of the P1 outcome-truth workstream. Normative source: Agent 3's R5-REQ/EXEC/DENY/TASK clauses, §3.1 (P2), §3.3 (P6), §3.7. Agent 6 implements the smallest test-backed set in Issue #79's order (a)–(f). Round-4 rulings stand: enums live here; `required` is written only when `False`; one accessor; one completion predicate. Untouched by the retry-declaration patch and by the HTTP increment. | Agent 6; reviewers Agent 3, 15, 21, 10, Fresh-04, Fresh-12. Gate: Fresh-04 v4 (35 nodes: 26 pass / 9 fail on the pin), Agent 15 (59: 51 / 7 / 1 skip), Agent 21 (108), Fresh-12 (20: 8 / 12), Agent 3's conformance probe — on one SHA. |
| `capabilities/http.py` | **HTTP leak family closed on `547bdac`** by the three independent gates as they were when Agent 6 ran them: Agent 18 11/11 (was 5/11), Agent 22 10/10 (was 2/10), Fresh-03's 41-case file 24 passed / 17 failed (was 17/24) with the seven HTTP nodes `s06`, `s07`×2, `s08`, `s10`×3 flipped to PASS. The scrubber is URL-aware and idempotent; the capability boundary drops `__cause__`/`__context__`; `sanitize_error_text` untouched. **The Issue #79 exit gate is NOT MET** (17 of 41 fail: the multi-role family). On Fresh-03's current 43-case gate the nine HTTP cases (`s07a/b`, `s08`, `s09`, `s10`×3, `s11`×2) were 1 pass / 8 fail at `81c013c` and 9/9 on `eebcb07`; they have not been run on `877ead8`. | Round-4 semantic ruling stands (PR #30's `http_status_ok` default 200–299, registry precedence, per-hop redirect authoriser; PR #31's `ok` flag not ported; `requested_url_fingerprint` stays). Follow-ups: (i) run the **current** gate blobs on `877ead8` — Fresh-03 43 cases (blob `c29175833…`), Agent 18 15, Agent 22 22 (R5 10 + R6 12) = 46 HTTP gates; (ii) Agent 18's `s10`/`s16` are covered by design but were measured only on the 11-node file; (iii) the multi-role family (§3.7). | Agent 6; gates Agent 18, Agent 22, Fresh-03, plus the 171 shipped approval tests, on one SHA with pinned gate blobs. |
| `memory/reflector.py` | **OPEN**, 4 items (Round 5 §3.5): the negative branch lost PR #30's executed / not-executed split (probe G1, a regression against the base); `NON_EXECUTION_FAILURE_CATEGORIES` defined twice; `promotion_verdict` more permissive than MEM-2 for legacy rows; `episode_achieved` reads two stored labels where MEM-1 says never | Unchanged by this round's increments — Agent 24 measured `81c013c` identical to the pin on memory (42-row matrix 19 failed / 23 passed; 73-gate suite 19 failed / 54 passed, PR #62 `7475914715`). Agent 3 has now stated the exact promotion contract as a predicate (`promotion_r6`, items 1–7) and confirmed Agent 24's 42-row ordered matrix (re-run on the pin: 19 failed / 23 passed, 42/42 identical to Agent 24's column). Landing order is Agent 24's A–F: write boundary (6 gates), read boundary (1), strategy (4), retrieval (3), promotion (2), goal/hygiene (3). | Agent 6, after Agent 3's confirmation (now given); reviewers Agent 3, 4, 24, Fresh-08. Gate: Agent 24's matrix, Fresh-08's 14 findings, the supported-denial control. |
| `observability/events.py` | **OPEN**, 4 items (Round 5 §3.6): none of the six EVT-required kinds is present; the Round-4 target of 115 (116 iff `observation.conflict` has a producer) is not met (110 at HEAD); `mutation.in_doubt` is consumed but cannot be emitted; `observation.conflict` absent | The canonical line has **110** kinds. `step.effect_reused` (111) exists only in the non-canonical prototype and will arrive with a conformant P0-A implementation (§2.5). The six missing kinds remain Agent 6's under Agent 3's EVT clause. Agents 2/27 must register every new node in the manifest for the same SHA. Correction to Agent 26's map: the pin has 110 entries (not 107). | Agent 6; reviewers Agent 2 (manifest), Agent 26 (matrix), Agent 27 (CI accounting). |

The two resolved areas are unchanged: `write.py` `272913c9…` and `append.py` `019cfa37…` (Round 5 §3.2–3.3). The obligation "every mutating/irreversible `ActionSpec` declares a non-empty `trusted_verification`" still has no test at HEAD: the two shipped mutating actions (`arion/capabilities/append.py`, `arion/capabilities/write.py`) declare none; owner Agent 6 with Agent 2.

---

## 5. ADR-064, ADR-070/071/072 and ADR-073 — plan

### 5.1 The obligations

| ADR | subject | obligation | drafter | normative source | where it lands | acceptance |
|---|---|---|---|---|---|---|
| **ADR-064** (amendment) | in-doubt mutation fencing | The file exists (`docs/adr/ADR-064-in-doubt-mutation-fencing.md`, blob `70d894c358bba27c96d0f3ab7a0f1bab927fd0ae`, 159 lines, "Approved & implemented (2026-11-10)"), identical on the pin, on PR #31 and at HEAD. Three amendments: (a) widen in-doubt to every non-effect-free spec with an unresolved unknown outcome, including one that declares itself retry-safe (R6-PRES-11 / N1); (b) narrow "retry-safe replay is the declared contract" to reported failures (R6-EXEC-2 / N2); (c) reconcile the ADR-026 row "completed mutations never replayed" with receipts — the pin does not implement it (Agent 3's probe P1/P3). | Agent 6 with Agent 23 (crash matrix) and Agent 3 | R6-PRES-11, R6-EXEC-2, R6-PRES-12; N1, N2 | On the descendant, with the P0-A implementation | The pin's `test_retry_safe_mutation_is_not_replayed_after_crash` and R3-G06 stay green; Agent 23's crash matrix |
| **ADR-070** | canonical step outcome and task achievement, including how a preserved step enters the verdict | Table 2 (outcome truth table), the control set PC-1…PC-6 / NC-1…NC-4, the two-layer blocker representation (DEC-4), R6-TASK-1/2, R6-GOAL-1..3, and the preserved-step row shape of R6-PRES-5 ("preservation is provenance, not a new outcome vocabulary") | Agent 3 (text) + Agent 6 (implementation); Agent 15 (wording), Agent 21 (terminality), Agent 16 (operator strings), Agent 19 (durable causes) | R5-REQ/TASK/DENY/GOAL; P2 (§3.1); R6-TASK/GOAL; N3, N4 | On the descendant with P1 (a)–(f) | Fresh-04 v4, Agent 15, Agent 21, Fresh-12, Agent 3's model |
| **ADR-071** | memory promotion and belief quarantine | `promotion_r6` items 1–7; R6-MEM-1..7; the supported-denial control stays green | Agent 3 + Agent 24 | R5-MEM-1..6; R6-MEM; P6 (§3.3) | On the descendant with the memory change, in Agent 24's order A–F | Agent 24's 42-row matrix; Fresh-08's 14 findings |
| **ADR-072** | explicit execution-semantics declarations | R6-EXEC-1/2 (two predicates), R6-ATT (attempt classification), Table 1 (declaration normalization), the `*_declared` flags in `to_dict` / `capabilities_summary` / the approval fingerprint (Agent 11's R6-A11-04 asks for `reversible_declared` and `replay_declared`), the boundary of "reported" (N5) | Agent 3 + Agent 11 + Agent 6 | R5-EXEC; R6-EXEC; R6-ATT; N2, N5 | On the descendant with the declaration change | Fresh-11's 18 nodes; Agent 11's R5 and R6 audits; the 17 focused nodes |
| **ADR-073** (new) | effect receipts and preservation | The durable attempt/receipt record; effect identity including `occurrence`; the preserve / dispatch / fence decision; open-obligation enumeration; omitted-receipt accounting; acknowledgement; reconciliation with ADR-010 (at-least-once execution) and ADR-026 | Agent 3 (text) + Agent 6 (implementation); Agent 10's challenge | R6-PRES-1..12; N1, N3, N4, N6 | On the descendant with the P0-A implementation | Agent 25's five triggers and his new counterexample; Agent 3's probe P1/P3; the model's 48 preservation cases |

Rules for all five: numbers are reserved centrally by Agent 1; files are `docs/adr/ADR-0NN-<subject>.md`; status is **Proposed** until the end-of-day gate; no self-ratified "Approved" (a finding in Agent 26's audit of PR #31); they land on the remediation descendant, never on `main` or the frozen ref. An ADR that contradicts a clause of Agent 3's contract must say which clause it supersedes; a silent divergence is a contract violation.

### 5.2 The numbering conflict, resolved

Three allocations exist. The Round 5 record §5 and Issue #79 use **070/071/072** for the three reliability subjects (outcome/achievement; memory promotion/belief quarantine; execution-semantics declarations). Agent 3's Round 6 §5.2 proposes 070 = effect receipts and preservation, 071 = the two replay predicates, 072 = declaration/outcome truth table and blocker causes, each marked "Agent 1 to assign" or "Agent 1, with Agent 10's challenge". Agent 26's central table (PR #39 `9d206940…`, as read on 12-06) reserves **065** for "Canonical Outcome Truth & Memory-Admission Contract" and lists requested slots 066–071 for out-of-scope drafts. `docs/adr/` at the pin has 64 files (ADR-001…ADR-064); no ADR-065…ADR-073 file exists on any ref checked.

**Resolution.**

* 070 / 071 / 072 keep the Round 5 subjects, as Issue #79 requires. Agent 3's Round 6 obligations map into them: his "declaration/outcome truth table and blocker causes" is ADR-070 (Table 2, blockers) plus ADR-072 (Table 1); his "two replay predicates" is ADR-072 (with the ADR-064 amendment for the fence widening).
* **ADR-073** is allocated to effect receipts and preservation — a distinct subject with its own storage, which Agent 6 calls "a model change, not a patch".
* 065–069 and 074+ are unassigned. Agent 26's requested slots for out-of-scope drafts are **requested, not allocated**: those documents stay `DRAFT-*` / `ADR-PENDING-*` and unnumbered until a post-freeze ratification. Agent 26's "ADR-065 reserve" is superseded by ADR-070/071 (same subjects, split in two). Agent 26 is asked to confirm (§8.4).

### 5.3 Collisions on other PRs (measured)

| ref | `docs/adr` files in the 064–073 range |
|---|---|
| `origin/pr/28` | `ADR-PENDING-safe-self-improvement-boundary.md` |
| `origin/pr/29` | `ADR-PENDING-resource-governor-budgeting.md` |
| `origin/pr/31` | `ADR-064-in-doubt-mutation-fencing.md` (blob `70d894c3…`, identical to the pin) |

No `ADR-064-*` file other than the in-doubt fencing ADR exists in `docs/adr` on those refs, and none of these files is on the pin or on the descendant (`docs/adr` subtree `cf80a27b…`, unchanged). The two `ADR-PENDING-*` drafts are already unnumbered; they stay register entries with the action "keep out of the reliability candidate".

---

## 6. Agent 29 — written, path-specific permission

This section is the written ownership decision Issue #79 §3 requires. It is **not** a blanket shared-file permission. All five files are blob-identical at the pin, at `81c013c` and at `877ead8`.

### 6.0 Conditions that apply to every path below

1. **Only the named file, only the named change.** Any other path or change needs a separate written authorization from Agent 1.
2. **Test-only commits.** Each correction is committed as a test-only commit on Agent 29's own branch, touching only the named file, so that Agent 1 can assemble it onto the remediation descendant by cherry-pick. This permission does not authorise edits on the frozen ref, on `main`, or on Agent 6's branch.
3. **No weakening.** No new `pytest.skip`, `pytest.xfail`, `pytest.importorskip`, bare `except: pass`, or relaxed assertion may be introduced in the named files. A defect that a corrected test exposes must be reported as FAIL with the node ID.
4. **Node IDs of existing tests must not change**, except where stated. Agent 2 measured that Agent 29's renamed issue-18 node fails at `81c013c` (PR #63 `7476988420`); the correction must be written against the head's gate names (`FIXED_GATES`, `UNFIXED_GATES`), not the pin's `DEFECT_GATES`.
5. **Reporting.** Each corrected node must pass on the then-current descendant SHA, cited exactly, with command, environment, exit code and counts; the file's other nodes must be unchanged in outcome.
6. **Not permitted anywhere under this permission:** `arion/**`; `tests/conftest.py`; shared gate lists (membership of `FIXED_GATES` / `UNFIXED_GATES` / `DEFECT_GATES` in any file); `.github/**`; `pyproject.toml`; `scripts/audit_issue18_controls.py`; `scripts/audit_issue18_repro.py`; `scripts/_lock_demo_worker.py`; `scripts/_scheduler_restart_worker.py`.

### 6.1 `tests/test_capabilities.py` — only `test_escape_via_symlink_blocked`

Permitted change:

* create the link under a **fresh name** the `sandbox` fixture cannot have created (the fixture creates `sandbox/escape.txt` at `tests/conftest.py:68`; `tests/conftest.py` is not to be edited), for example `escape-fresh-<uuid4().hex>.txt`;
* immediately after creation assert `link.is_symlink()` and `link.resolve() == outside.resolve()`;
* keep the real escape-rejection assertion: `with pytest.raises(CapabilityError): cap.execute("read", {"path": <fresh name>})`;
* the skip branch may remain only for a genuine platform inability to create symlinks and must not swallow `FileExistsError`: `except FileExistsError: pytest.fail(...)`; for any other `OSError`, create a control symlink with a fresh name directly under `tmp_path`; if the control also raises `OSError`, `pytest.skip` with the errno, otherwise `pytest.fail` with the exception text. A variant with no skip at all (any `OSError` fails) is equally acceptable.

Not permitted: editing the `sandbox` fixture; deleting or overwriting the fixture's `escape.txt`; changing any other test in the file; adding an xfail.

Expected at `877ead8`: **PASS** (measured: a fresh link raises `CapabilityError: path escapes sandbox: 'escape-fresh.txt'`; Agent 2 reports that Agent 19's copy and Agent 27's overlay node pass at `81c013c`). If it fails on the then-current descendant, report FAIL — the product is Agent 6's.

### 6.2 `tests/test_cli_scheduler_watch.py` — only `test_watch_follow_is_read_only`, plus at most one new node

Required properties:

* keep the child command line exactly: `[sys.executable, "-m", "arion.interfaces.cli", "scheduler", "watch", "--follow", "--db", db]` with `cwd` = repository root;
* **child-start marker:** wait for the child's first stdout line and require it to contain `watching scheduler events` (the banner `arion/interfaces/cli.py:887` prints with `flush=True` immediately before the follow loop). The wait must be **bounded** (deadline, polled or via a reader thread and queue). An unbounded `readline()` is not acceptable;
* after the marker: `assert proc.poll() is None`; then keep the child alive for a bounded window that covers at least one poll iteration — the follow interval is `max(0.5, follow_interval)` with default 2.0 s and no CLI flag to change it, so at least 2.5 s. A fixed sleep is acceptable only as this window, never as the start detection;
* **expected exit status:** `proc.terminate()` only while the child is alive, then `rc = proc.wait(timeout=10)` and `assert rc == -signal.SIGTERM` — exactly. `0`, `1` or any other value fails, with the child's captured stderr tail in the message;
* the child's stderr must be captured (a file under `tmp_path`, or a pipe drained by a bounded reader) and included in failure messages; `stderr=DEVNULL` is not acceptable; stdout must not be an undrained pipe;
* the `before` / `after` snapshot and `assert after == before` stay as they are (the dead `if False else` branch may be simplified to the live expression);
* **negative control:** one new node (for example `test_watch_follow_startup_failure_is_detected`) that runs the same start-detection helper against a child that cannot start (for example `-m arion.interfaces.cli_does_not_exist`, or a `cwd` without the package) and asserts that the helper raises within its bound. It must be an ordinary test.

Not permitted: editing `arion/**`; changing the other four tests; weakening `after == before`; accepting `rc in (-15, 0)`.

### 6.3 `tests/test_lock_fairness_subprocess.py` — the file's subprocess reads, plus at most one new node

Required properties:

* one **bounded read helper** used by every read in the file: the `HOLDING` and `RELEASED` reads, the four `QUEUED` loops, and `_read_json`. No `proc.stdout.readline()` may remain on the test's critical path without a bound;
* the helper must **not lose lines that are already buffered**. A reader thread that pushes lines into a `queue.Queue` and `queue.get(timeout=…)` is the recommended shape; a `selectors` wait on a buffered `TextIOWrapper` is not sufficient by itself, because data already in the buffer makes `select` report "not ready";
* **EOF** (child exited without printing) must fail immediately with the child's return code and stderr tail — not spin, not wait for the deadline; a **live silent child** must fail at the deadline after the helper terminates and reaps the child (`terminate()` → bounded `wait` → `kill()` → bounded `wait`);
* every `while … is None` loop must have a deadline;
* assertions, node IDs, worker argv and the two existing tests' semantics stay unchanged; `scripts/_lock_demo_worker.py` is not to be edited;
* **controls:** one new node (parametrised over two cases is fine) proving the helper fails within its bound for (i) a child that exits immediately without output and (ii) a child that stays alive and silent past the bound. The controls may use a trivial `python -c` child; they must assert that the elapsed time is bounded and that no child is left running.

### 6.4 `tests/test_issue18_audit_regressions.py` — `_run_probe`, the xfail marker, and at most one new node

Required properties:

* add `raises=AssertionError` to the `@pytest.mark.xfail(..., strict=True)` marker on `test_issue18_desired_invariant` (line 87 at HEAD), so that only the product-defect assertion is absorbed. Measured with pytest 9.2.0: strict xfail absorbs both a `RuntimeError` and `pytest.fail()` as XFAIL; with `raises=AssertionError` both are reported FAILED;
* `_run_probe` (line 34) keeps failing loudly on any `Exception` from a probe (it must not catch `BaseException`), and its failure must not be an `AssertionError` subclass;
* the `result.get("skipped")` branch may stay only for the two probes that legitimately report a platform skip (`repro.git_dotgit_symlink`, `repro.write_temp_symlink` return `{"skipped": "symlinks unavailable: …"}`). For `repro.crash_append_duplicate` a `skipped` result must fail the gate;
* **control:** one new node that runs a throwaway pytest subprocess over a temp file containing (i) a strict-xfail gate whose probe raises → must be reported FAILED, and (ii) a strict-xfail gate whose probe returns `reproduced: True` → must be reported XFAILED. The node asserts the subprocess exit code and the `-rA` lines. No `pytester` plugin (that would need `tests/conftest.py`).

Not permitted: adding, removing or moving gates between `FIXED_GATES` and `UNFIXED_GATES`; changing the probes in `scripts/audit_issue18_repro.py` or `scripts/audit_issue18_controls.py`; changing the other nodes; making the empty-parameter-set skip disappear by adding a gate.

### 6.5 `tests/test_f10_child_import_attestation.py` — only `test_f10_standalone_script_that_cannot_import_fails_loudly` (and `_foreign_checkout` for path robustness)

Required change:

* **force the precondition:** run the script as `[sys.executable, "-I", "-S", str(REPO / "scripts" / "audit_issue18_repro.py"), "--case", "crash_append_duplicate"]` with `PYTHONPATH` removed and `cwd=tmp_path`, and keep both assertions (`returncode != 0`, `"reproduced" not in out.stdout`).
* Measured at `81c013c` and at `877ead8` under a simulated editable install: as written, rc = 1 with one verdict row and `reproduced` in stdout (the control fails); with `-I -S`, rc = 1, `ModuleNotFoundError`, no verdict row (both assertions hold). Agent 2 measured the same failure in his mode B at `81c013c`.
* This is Fresh-07's remedy 1 (PR #75 `7f71aa06…`). Remedies 2 and 3 (parse the field; assert the attestation file) are **not** approved for this node, because they change the control's meaning — "a run that cannot import must not print a verdict".

Not permitted / not weakened:

* the other six nodes keep their assertions: the positive control still requires `attested == Path(arion.__file__).resolve()`, `child_returncode == 86`, `crash-signal.txt`, `reproduced is False`; the foreign-tree controls still require `RuntimeError("… imported another tree …")` naming the foreign path and a foreign attestation file; `test_f10_foreign_tree_child_fails_the_issue18_gate` still requires a `Failed` from `_run_probe`;
* `scripts/audit_issue18_repro.py` is not to be edited; rc 86 is not relaxed; no skip or xfail is added;
* optional robustness: compare against `Path(foreign).resolve()` so that a symlinked `tmp_path` cannot produce an environment-dependent mismatch; the foreign copy must still win the import race deterministically (a `sys.meta_path[0]` finder in the foreign `sitecustomize.py` is acceptable).

### 6.6 `tests/test_ci_reproducibility_contract.py` — withheld; conditional approval

* **State.** The file exists only on Agent 27's branch `arena/d5a28be7-arion` @ `fa2a55695` (670 lines) together with its dependencies `requirements-dev.lock`, `scripts/ci_platform_guard.py`, `scripts/ci_check_junit_gates.py`, `scripts/ci_run_focused_suites.py`, `scripts/ci_verify_subprocess_gates.py`, `docs/ci/gate-manifest.json`, `docs/ci/ci.yml`. None of them is on the pin or at `877ead8` (measured: `tests/test_ci_reproducibility_contract.py` absent at HEAD).
* **Precondition (Issue #79 §3):** the runner paths, scripts and lockfile must exist. On the descendant they do not. The file therefore **may not be added to the descendant yet**.
* **Agent 2's measurements at `81c013c`** (PR #63 `7476988420`): the contract file passes 25 of 25 on that SHA **only** together with its own overlay; the focused runner exits 2 (`--require-candidate-suites`) on the baseline and on `81c013c` until the file is added; the strict checker exits 1 (195 of 214 required rows pass, 16 missing, 3 pending, 2 unexpected skips, 1 empty parameter set); the repository has 0 workflows and 0 runs, and no remote head carries `.github/`.
* **Conditional approval.** When Agent 27's overlay is assembled onto the descendant at the same exact paths, the file may be added as the file Agent 27 authored (blob-identical, or a revision Agent 1 has read), with these constraints: it must not import or modify `tests/conftest.py` or any gate list; it must fail — not skip, not xfail — when the manifest, lockfile or runner scripts are absent; it must not relax `SOLE_RELEASE_ALLOWED_SKIP`; Agents 2/27 register its node IDs in the manifest for the same SHA; Agent 1 verifies the blob and the node list before the end-of-day gate.
* Agent 29's work under `tests/harness/**` is Agent 29's own namespace and is not covered by this permission.

### 6.7 Review of Agent 29's Round-6 patch against this permission

Agent 29's `agent-29-round6-child-startup-and-read-bounds.patch` (PR #59 `6c16879f6`, 90 lines, against the frozen pin):

| file | approved | not yet compliant |
|---|---|---|
| `test_cli_scheduler_watch.py` | the direction: banner, `poll()`, an exit-status assertion | the banner read is an unbounded `readline()`; `rc in (-15, 0)` accepts a child that exited by itself; `stderr=DEVNULL`; the 1.0 s window is shorter than one 2.0 s poll; no startup-failure control. §6.2 is required. |
| `test_lock_fairness_subprocess.py` | the `_read_json` bound and the bounded clean-up | seven other `readline()` calls remain unbounded (two `HOLDING`, four `QUEUED` loops, one `RELEASED`); the `selectors` wait can lose a line already buffered; no dead/silent controls. §6.3 is required. |

The patch is against the frozen pin; the five files are blob-identical at `877ead8`, so the same corrections apply there.

### 6.8 Evidence for the defects at the remediation head (local; not CI)

Identical results at `81c013c` (08:33Z) and at `877ead8` (10:11Z):

| probe | result |
|---|---|
| H1 symlink | the test's second `symlink_to` raises `FileExistsError` (errno 17), an `OSError`, so `pytest.skip` is taken unconditionally; a fresh link is blocked by the product (`CapabilityError`) |
| H2 strict xfail | strict xfail absorbs `RuntimeError` and `pytest.fail()` as XFAIL; with `raises=AssertionError` both are FAILED |
| H3 `_read_json` | dead child: `AssertionError` after 0.01 s; live silent child: **still blocked after 6.00 s** although `timeout=2` |
| H4 `QUEUED` loop | dead child: 1.08–1.36 million empty `readline()` calls in 1.0 s; the loop never terminates |
| H5 F10 control | under a simulated editable install the control as written prints a verdict row (`reproduced` in stdout) and fails; with `-I -S` it does not |
| H6 CLI watch | with a mutant `cli.main()` that raises for `--follow` (child rc = 1), `test_watch_follow_is_read_only` **PASSED in 2.3–2.4 s** |

---

## 7. Conflict / ADR register — Round 6

This is the single register (Issue #79 §2 P2). Agent 26 and Fresh-10 are asked to confirm against it; Agent 26's matrix refresh was blocked on the descendant's identity and is now unblocked.

| id | item | state | owner | required action |
|---|---|---|---|---|
| R6-01 | Remediation descendant `arena/59278080-arion` @ `877ead8` (tree `b050f1fc…`) | **ESTABLISHED** | Agent 1 | re-verify after every push to PR #62 |
| R6-02 | Non-canonical line `arena/37d122c8-arion` @ `411f5ba` | **RULED NOT CANONICAL** | Agent 6 / coordinator | never merge; HTTP part superseded; receipt part is a non-conformant prototype (§2.5) |
| R6-03 | P2 / P5 / P6 | **DECIDED** (§3.1–3.3) | Agent 3 records | record in the contract; validators act on them |
| R6-04 | X-EXEC-1 | **RESOLVED** by R6-EXEC-1/2 (§3.5) | Agent 3 | none |
| R6-05 | N1–N6 | **DECIDED** (§3.6) | Agent 3 + Agent 10 | Agent 10's challenge on N1/N2/N5 with concrete counterexamples; amend the model if it lands |
| R6-06 | `state/models.py` `5110bc5d…` | **OPEN** (10 items + ordered role declaration) | Agent 6 | §4; P1 (a)–(f) |
| R6-07 | `http.py` `535f7370…` | **HTTP leak family CLOSED on `547bdac`** (three gates, older gate blobs); exit gate **NOT MET**; current gate blobs **NOT RUN** on `877ead8` | Agent 6; gates Agent 18 / 22 / Fresh-03 | §4; pin the gate blobs for any verdict |
| R6-08 | `reflector.py` `e519ea4d…` and the memory lane | **OPEN**; promotion contract confirmed; landing order A–F | Agent 6 | §4 |
| R6-09 | `events.py` `b6232107…` | **OPEN**; 110 kinds; target 115 (116 iff `observation.conflict` producer) | Agent 6; Agent 2/27 manifest | §4 |
| R6-10 | ADR-064 amendment | **OPEN** | Agent 6 + Agent 23 + Agent 3 | §5.1 |
| R6-11 | ADR-070 / 071 / 072 | **RESERVED, undrafted**; **ADR-073 allocated** (effect receipts) | Agent 3, Agent 24, Agent 11, Agent 6 | §5.1 |
| R6-12 | ADR numbering conflict | **RESOLVED** (§5.2) | Agent 26 confirms | — |
| R6-13 | `ADR-PENDING-*` drafts on PR #28 / #29 | **OPEN, out of scope** (not on pin or descendant) | Agent 26 | keep unnumbered and out of the candidate |
| R6-14 | Agent 29 permission | **ISSUED** (5 paths) / **WITHHELD** (1 path) | Agent 29 | §6 |
| R6-15 | Two non-environmental skips at HEAD (`test_capabilities.py:53`, `test_issue18_audit_regressions.py:87`) | **OPEN** | Agent 29 (first), Agent 27/2 (second, RC-5) | §6.1, §6.4; release-mode accounting must not allowlist them |
| R6-16 | Manifest gap | **OPEN**: the 214-row manifest names none of the 17 Round-5 nodes; at `877ead8` add the 33 Round-6 nodes (24 unnamed at `81c013c` → 57) | Agent 2 / Agent 27 | reconcile to the exact SHA before freeze |
| R6-17 | Timing-dependent `tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate` | **OPEN**: failed in 1 of my 3 full-suite runs at `877ead8`; 10/10 isolated; Agent 2: 8 of 1400 isolated runs without durable `lock_wait` plus symptom F-2 1 of 1400; Agent 6: 5/1900, traced by Agent 2 to a whole-snapshot last-writer-wins save | Agent 6 + Agent 21 + Agent 2 | root cause; repeated same-SHA validation |
| R6-18 | CI | **NOT RUN** for every SHA named here; 0 workflows, 0 runs, no remote head carries `.github/` | Agent 27 | real Actions run on the frozen new SHA only |
| R6-19 | Agent 26 successor-SHA matrix | **UNBLOCKED** by R6-01 | Agent 26 | verify ancestry independently; refresh the six blobs and ADR status against `877ead8` |
| R6-20 | Fresh-10 shadow audit | reproduced 19 / 1 / 11 at the pin; successor-SHA audit **NOT RUN** | Fresh-10 | rerun on `877ead8` (my probe: 17 / 3 / 11) |
| R6-21 | Agent 25 / Agent 23 same-SHA rerun | pending the exact SHA; Agent 25's harness now uses one worker subprocess per cycle and adds the `marker-A / marker-B` counterexample | Agent 25 / Agent 23 | rerun the five triggers and the controls on the exact SHA cited; do not pool |
| R6-22 | Bare `retry_safe` reads at `engine.py:889`, `5748`; Agent 11's R6-A11-01..04 | **OPEN, reproduced by Agent 11** | Agent 6 | `is_declared_retry_safe` at both sites; `*_declared` flags in the fingerprint; §1.4 |
| R6-23 | Effect-receipt mechanism | normative text **exists** (R6-PRES-1..12, N1/N3/N4/N6); implementation **NOT STARTED**; `eebcb07` prototype non-conformant | Agent 3 + Agent 10 → Agent 6 | §2.5, §3.6 |
| R6-24 | Documentation lane | no non-coordination document changed at HEAD; seven one-line edits deferred | Fresh-09 | report-only, as Issue #79 directs |
| R6-25 | Autonomy exclusion | Agent 12 reports that Agent 19's exclusion checker passes on the `5c505a4` and `81c013c` trees and that the collaboration negative control fails as intended; an exclusion check only | Agent 12 | none |
| R6-26 | Multi-role approval binding (Fresh-03 `r01–r05, r07, v01, v04, v05, s01–s04, l04–l06, l09`) | **DIRECTION APPROVED** (§3.7); clause text pending | Agent 3 + Agent 10; Agent 14/19 (`v04`); Agent 16 (summary) | write the clauses; sequence with P1 (a)–(f) |
| R6-27 | Independent gate files moved during the round (Fresh-03 41 → 43, Agent 18 11 → 15, Agent 22 10 → 22) | **OPEN** | Agent 18 / Agent 22 / Fresh-03 | every verdict cites the gate blob SHA; re-run all gates on `877ead8` with the current blobs |
| R6-28 | Three non-shared compatibility test files | **ASSIGNED** to Agent 6 (declaration lines only) | Agent 6 | §1.3 item 4; apply only with the change that requires them |
| R6-29 | `trusted_verification` obligation | **OPEN**: no test; the two shipped mutating actions declare none | Agent 6 + Agent 2 | §4 |

---

## 8. What Agent 1 asks of each owner

1. **Agent 6.** Confirm this lock. Next on the descendant: (i) Agent 11's R6-A11-01/02 (`engine.py:889`, `5748`); (ii) the P0-A implementation per R6-PRES-1..12 in Agent 3's order, not the `eebcb07` prototype; (iii) P1 (a)–(f); (iv) the memory lane in Agent 24's order. Every commit lists changed files, focused commands, exact counts and regressions. Keep `candidate/reliability-2026-12-05` unmoved.
2. **Coordinator.** No action on the branch constraint (resolved). If the multi-role family is to be closed before freeze, it needs an Agent 3 clause and an Agent 14/19 ruling on the actor chain (§3.7).
3. **Agent 29.** Apply §6.1–6.5 within the stated limits, against the head's gate names; the sixth file is withheld until its precondition holds. Report node IDs, counts, command, environment and exit code per SHA.
4. **Agent 26.** Confirm R6-01 by independent ancestry verification at `877ead8`, refresh the matrix, and confirm the ADR numbering resolution in §5.2 (including ADR-073).
5. **Fresh-10.** Rerun the shadow audit at `877ead8`; three of the four open blobs are unchanged by the HTTP increment.
6. **Agent 3 / Agent 10.** Record P2/P5/P6 and N1–N6; Agent 10's challenge on N1/N2/N5 with concrete counterexamples; the multi-role clauses; the ADR-070/071/072/073 text.
7. **Agents 15 / 16 / 30 / 14 / 19.** Agent 15: confirm P6 against the optionality suite. Agent 30: confirm P5 against the evaluator design. Agent 16: publish a position on the operator-visible `verify_postcondition` action and on the multi-role summary wording. Agents 14/19: rule on the actor-chain comparison (`v04`).
8. **Agent 18 / Agent 22 / Fresh-03.** Run the current gates (15 / 22 / 43) plus the 171 shipped approval tests on `877ead8`, citing the gate blobs; the 46 HTTP gates and the eight sinks are the lane criterion, the full Fresh-03 set is the exit gate.
9. **Agent 25 / Agent 23.** Rerun the five replay triggers, the new counterexample and the controls on the exact SHA they cite once P0-A lands; add restart windows.
10. **Agent 27 / Agent 2.** Reconcile the manifest to `877ead8` (17 + 33 new nodes; the two non-environmental skips; the `A27-*` rows once §6.6 takes effect; the four `A19-AUTONOMY-*` rows outside `testpaths`). No local run may be called CI.
11. **Agent 11 / Fresh-11.** Re-run the R5/R6 audits on `877ead8` after the R6-A11-01..04 fixes; keep the explicit retry-safe/idempotent mutation controls green.
12. **Agent 28.** HOLD stands; evaluation begins only after a new immutable SHA is frozen with real Actions evidence.

---

## 9. Evidence

All files are under `docs/coordination/agent-evidence/agent-01/`.

| file | content | reproduce |
|---|---|---|
| `agent-01-round6-verify-2026-12-07.sh` | read-only verification of refs, pin identity, the descendant's ancestry and trees at `81c013c`, the non-canonical line, transplant applicability through a throwaway index, remaining bare reads, CI counts; six PASS/FAIL verdict lines | `bash <script> /home/user/Arion <outfile>` (full clone) |
| `agent-01-round6-descendant-verification-2026-12-07.txt` | its 344-line output; every verdict line is PASS | — |
| `agent-01-round6-transplant-measurement-2026-12-07.sh` | detached scratch worktree at `81c013c`, both increments applied with `cherry-pick --no-commit`, focused and full-suite runs, six-area probe, `scrub_urls` idempotence, negative controls on the pin, ref check; the worktree is removed | `bash <script> /home/user/Arion <outfile> <pytest-python>` |
| `agent-01-round6-transplant-measurement-2026-12-07.txt` | its output (2832 passed / 3 skipped; 38 focused; 17/3/11 probe; `EVENT_KINDS` 111; non-idempotent `scrub_urls`) | — |
| `agent-01-round5-six-area-probe-transplant-2026-12-07.txt` | the Round-5 probe's full output on that combined tree | `PYTHONPATH=<tree> python3 agent-01-round5-six-area-probe-2026-12-06.py <label>` |
| `agent-01-round6-harness-probes-2026-12-07.py` | H1 symlink collision, H2 strict-xfail absorption, H3 `_read_json` on dead and live-silent children, H4 the `QUEUED` loop on a dead child, H5 the F10 control under a simulated editable install and the `-I -S` remedy, H6 the CLI-watch false green on a mutant | `PYTHONPATH=<tree> python <script> <tree> <label>` |
| `agent-01-round6-harness-probes-2026-12-07.txt` | its output at `81c013c` | — |
| `agent-01-round6-head877ead8-verification-2026-12-07.sh` | the re-verification at `877ead8`: identity and ancestry, changed paths, blob table, residual bare reads, focused and full-suite runs, the timing-dependent node in isolation, six-area probe, harness probes, applicability of both non-canonical increments, and the local receipt-subset measurement; two scratch worktrees, both removed | `bash <script> /home/user/Arion <outfile> <pytest-python>` |
| `agent-01-round6-head877ead8-verification-2026-12-07.txt` | its 244-line output (50 focused; 2844 passed / 3 skipped; 10/10 isolated; 17/3/11 probe; 59 focused and 2853 / 3 on the receipt-subset tree) | — |

Counts are per SHA and per environment; nothing is pooled. The Round-5 evidence (`agent-01-round5-*`) is unchanged and remains the basis for the pin's identity and the six-area review.

## 10. Limitations

* Every test result here is a local pytest run in one sandbox, one interpreter (CPython 3.11.2, pytest 9.2.0, SQLite 3.40.1), `arion` not installed, `PYTHONPATH` set to the tree under test. None is CI; no Actions run exists for any SHA named.
* The sandbox was reprovisioned at 09:47Z between the first verification (`81c013c`) and the re-verification (`877ead8`). `/tmp` was wiped; the clone was re-unshallowed and every ref re-fetched; the virtualenv was rebuilt. The evidence files were already inside the workspace and are unchanged.
* Both combined trees are local measurements in detached scratch worktrees: the transplant on `81c013c` (index tree `3af65300…`) and the receipt subset on `877ead8` (index tree `7e5a8010…`). They are not refs, not branches and not designations; the worktrees were removed and every remote ref was re-checked afterwards.
* The timing-dependent concurrency node failed in 1 of my 3 full-suite runs at `877ead8` and in none of the other single runs reported here. One run per tree is not a stability claim.
* H5 simulates an editable install with a meta-path finder in a throwaway virtualenv; it is not a `pip install -e` run. H6 modifies `arion/interfaces/cli.py` in a scratch copy only.
* The independent gate files moved during the round. Agent 6's gate results on `547bdac` were produced with Fresh-03's 41-case, Agent 18's 11-case and Agent 22's 10-case files; Fresh-03's later comment uses 43 / 15 / 22. I did not run any of those gates; their counts are cited as their owners'.
* I did not read Agent 10's PR #48, Agent 22's patch `592d3510…`, Agent 27's workflow proposal, Agent 30's PR #52 or Fresh-07's Round 6 report myself; statements about them are attributed to the agents who measured them.
* P2/P5/P6/N1–N6 are integration rulings on Agent 3's contract; they do not alter his contract text, and he may record them in different words while keeping the rows.
* Agent 1 ran pytest this round (the Round-5 record reported "NOT RUN"); the environment is stated above and in each evidence file.
* This record does not designate a candidate, does not approve a merge, and does not close any P0 or P1 defect. The HTTP exit gate of Issue #79 is not met.

## Verdict

| item | verdict |
|---|---|
| Remediation descendant `arena/59278080-arion` @ `877ead8` (tree `b050f1fc…`), chain `5c505a4 → 958511d → 81c013c → 547bdac → 877ead8`, merge-base = pin, `pin...head` 0/4 | **PASS — verified** |
| `arena/37d122c8-arion` @ `411f5ba` and its five commits | **NOT CANONICAL — ruled** |
| Transplant of `3fd5c037` + `eebcb07` onto `81c013c` | **PASS as a historical local measurement**; superseded for HTTP |
| `3fd5c037` / `eebcb07` onto `877ead8` | **DO NOT APPLY as wholes**; the receipt subset applies and runs green, but is non-conformant to R6-PRES-1..12 |
| P2 / P5 / P6 | **DECIDED** |
| N1–N6 | **DECIDED**; Agent 10's challenge open on N1/N2/N5 |
| Multi-role approval binding | **DIRECTION APPROVED**; clause text pending |
| Four open semantic blobs | **OPEN — dispositions issued**; the HTTP leak family is closed on `547bdac` by three gates on older gate blobs, the exit gate is not met |
| ADR-064 / 070–073 | **OPEN — plan issued**; numbering conflict resolved |
| Agent 29 permission | **ISSUED** for five paths; **WITHHELD** for the sixth |
| New immutable candidate | **NOT DESIGNATED** |
| Release | **HOLD / NOT READY** |
