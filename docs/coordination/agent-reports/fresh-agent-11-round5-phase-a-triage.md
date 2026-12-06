# Fresh-11 — Round 5 Phase A: Retry-Safety Triage and Acceptance Criteria

**Assignment:** Issue #78 §3 (Fresh-11: "retry-safety and capability-declaration audit with Agents 11/23")
**Phase:** **A — confirm and specify.** No production change, no new candidate, frozen refs untouched.
**Frozen validation ref:** `candidate/reliability-2026-12-05` = `5c505a413de867d485a53ad8d66da5bd097cb9c2` (verified live, **unmoved**)
**Report owner:** Fresh-11 (PR #69, branch `arena/5cbf3b71-arion`). Report-only. **Open and unmerged.**
**Executed:** 2026-12-06T09:56Z

---

## 0. Scope decision taken this round

Issue #78 §3 tells Fresh-11 to audit *retry-safety and capability declarations* alongside Agent 11 (read-only retry/declaration metadata) and Agent 23 (crash/restart windows). §4 orders agents **not** to start candidate-specific reruns against a moving branch and to publish partial work rather than wait silently.

So this report does three things and nothing else:

1. **Triages** the retry-safety statements in Issue #78 §2.3 and the cross-cutting symlink note against the frozen SHA — reproduced / contradicted / inconclusive.
2. **Adds** the one class of case my earlier rounds did not cover: *internally inconsistent but fully explicit* declarations.
3. **Publishes minimal acceptance criteria** for Agent 6 to implement in Phase B, and the exact node IDs that will decide PASS/FAIL in Phase C.

I did not implement, did not create a branch, and did not touch the frozen ref.

---

## 1. Frozen state verified before any work

| Item | Value |
|---|---|
| `git ls-remote origin refs/heads/candidate/reliability-2026-12-05` | `5c505a413de867d485a53ad8d66da5bd097cb9c2` ✅ **unmoved** |
| `git ls-remote origin refs/heads/main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` ✅ **unmoved** |
| `gh api .../issues/78/comments` | `0` comments (assignments taken from the issue body only) |
| Commit statuses / check-runs at the pin | `total_count: 0` / `0` — **still no CI evidence**; consistent with Issue #78 §1 |

Method unchanged from my canonical run: `git archive 5c505a4 | tar -x -C /tmp/canon`, `arion.__file__` asserted to the pinned tree, pytest 9.2.0 / CPython 3.11.2, **local pytest only**.

---

## 2. Triage of Issue #78 §2.3 — one sentence at a time

Issue #78 §2.3 says: *"4/13 focused cases failed. A mid-run retry path reportedly reads bare `spec.retry_safe` while crash replay uses declaration-aware logic, permitting a duplicate mutation; omitted declarations and approval-fingerprint drift also need review."*

| Claim | Verdict | Evidence |
|---|---|---|
| "4/13 focused cases failed" | **CONFIRMED as of the canonical run** — but **now 8/18** after this round's additions (§3). The 13-case figure is superseded; the *4* failing nodes are exactly `T-02`, `T-06`, `R-02`, `R-03`. | `pytest-canonical-5c505a4-fresh11-round5-consistency.txt` |
| "mid-run retry reads bare `spec.retry_safe`" | **CONFIRMED by source** — `engine.py:5899`, `if step.attempts >= step.max_attempts or not spec.retry_safe:` | `round5-triage-canonical-5c505a4.txt` |
| "crash replay uses declaration-aware logic" | **CONFIRMED by source** — `engine.py:3498`, `if spec is not None and getattr(spec, "replay_declared", False):` | same |
| "permitting a duplicate mutation" | **CONFIRMED by runtime** — `R-03`: append called twice, `notes.txt = 'hello world world'` on the pin | `pytest-canonical-5c505a4-fresh11.txt` |
| "omitted declarations need review" | **CONFIRMED, and the review is done** — F11-1 (value resolves permissive) and F11-2b (both gates disagree) are specified as criteria AC-1/AC-2 below | §3, §4 |
| "approval-fingerprint drift" | **CONFIRMED** — F11-3: `retry_safe`/`idempotent`/`reversible` are absent from `_authz_fingerprint_base`; an approval survives a retry-safety declaration change | T-06 |
| Cross-cutting: "symlink test can false-skip because its target already exists" | **CONFIRMED** on the pin, root-caused independently (`FileExistsError` → `except OSError` → `pytest.skip`); negative control shows the guard works | `false-skip-probe-canonical-5c505a4.txt` |

**Nothing in §2.3 was contradicted.** One figure is now stale (4/13 → 8/18) because I deepened my own cases; that is my change, not a disagreement with the coordinator.

---

## 3. New this round: internal consistency is not validated

My earlier rounds covered *malformed* declarations (wrong type, wrong casing, `None`). They did not cover declarations that are **well-typed, in-taxonomy, and self-contradictory**. On the frozen pin those are all accepted:

Evidence: `round5-triage-canonical-5c505a4.txt`

| Declaration | Registration on `5c505a4` | `is_mutating` | `replay_declared` |
|---|---|:--:|:--:|
| `retry_safe=True` + `idempotent=False` | **ACCEPTED** | True | False |
| `retry_safe=True` + `side_effects="mutating"` | **ACCEPTED** | True | False |
| `side_effects="irreversible"` + `retry_safe=True` | **ACCEPTED** | True | False |
| `side_effects="read_only"` + `reversible=False` | **ACCEPTED** | False | True |

So on the frozen SHA:

- the **type/taxonomy** layer is closed (F11-2 ✅),
- the **provenance** layer exists (`*_declared`, `replay_declared`),
- but the **consistency** layer does not exist, and
- the **mid-run gate** ignores all of the above.

That ordering matters: `replay_declared` will *correctly* refuse to replay all four of these specs, while `engine.py:5899` will *happily* retry the first three mid-run. The declaration contract is strict at the door and lenient in the corridor.

### 3.1 Case counts, like-for-like

| Tree | Cases | Result |
|---|---|---|
| `main` @ `77dad38` | 18 | **11 failed, 7 passed** (`pytest-baseline-77dad38-round5-consistency.txt`) |
| **`5c505a4` (frozen)** | 18 | **8 failed, 10 passed** (`pytest-canonical-5c505a4-fresh11-round5-consistency.txt`) |

The 5 new nodes (3 consistency refusals + 1 irreversible refusal + 1 positive control) fail on **both** trees, so they represent genuinely unfixed work rather than a regression introduced by the candidate.

### 3.2 New node IDs (added to `tests/independent/fresh-agent-11/`)

| Node ID | Intent | `77dad38` | `5c505a4` |
|---|---|:--:|:--:|
| `.../test_retry_safety_declaration_audit.py::test_retry_safe_with_idempotent_false_is_refused` | reject `retry_safe=True` + `idempotent=False` | FAIL | **FAIL** |
| `...::test_retry_safe_mutation_without_idempotence_is_refused` | reject retry-safe `mutating` unless replay-provable | FAIL | **FAIL** |
| `...::test_irreversible_with_retry_safe_true_is_refused` | irreversible can never be retry-safe | FAIL | **FAIL** |
| `...::test_reversible_false_on_effect_free_action_is_refused` | `read_only` + `reversible=False` is inconsistent | FAIL | **FAIL** |
| `...::test_every_shipped_spec_is_internally_consistent` | **positive control**: all 8 shipped specs satisfy the rules | PASS | **PASS** |

The positive control passing on both trees is what makes the four failures meaningful: the rules are satisfiable by the shipped catalog, so refusing them cannot break any existing capability.

---

## 4. Acceptance criteria for Phase B (Agent 6), with Phase C decision nodes

Each criterion is minimal, testable, and scoped to reliability only. **None of these is implemented by Fresh-11.**

| ID | Criterion | Decision node (Phase C) | Current |
|---|---|---|---|
| **AC-1** | The **mid-run retry gate** must use the same predicate as the crash-replay gate — retry only when `retry_safe_declared and retry_safe and idempotent` and `side_effects in {"none","read_only"}` — never the bare resolved value. | `test_retry_safety_runtime.py::test_omitted_retry_safe_on_mutation_causes_retry` (must attempt exactly 1×, `notes.txt == "hello world"`) | FAIL |
| **AC-2** | Registration must **refuse internally inconsistent** declarations: `retry_safe⇒idempotent`, `retry_safe⇒side_effects∈{none,read_only}`, `irreversible⇒¬retry_safe`, `mutating/irreversible⇒¬reversible`, `{none,read_only}⇒reversible`. | the four `..._is_refused` nodes in §3.2 | FAIL |
| **AC-3** | The authorization/approval fingerprint must bind `retry_safe`, `idempotent`, `reversible`, so a declaration change invalidates a stored approval. | `...::test_authz_fingerprint_sensitive_to_retry_safe` | FAIL |
| **AC-4** | An **undeclared** field must never resolve to a permissive value that a gate acts on without consulting provenance — either fail-closed resolution or provenance-gated readers, consistently across *all* gates. | `...::test_minimal_actionspec_defaults_are_fail_closed` | FAIL |
| **AC-5** (optional, cosmetic) | `capabilities_summary()`/`to_dict()` expose `retry_safe_declared`/`idempotent_declared`/`side_effects_declared`. | new node to be added if accepted | not covered |

**Suggested minimal fix set:** AC-1 + AC-2 close the duplicate-mutation reproduction with two local changes (one predicate at `engine.py:5899`, one consistency check inside `validate_action_declaration`). AC-3 and AC-4 are independent and can be deferred to a later SHA without leaving a reachable duplicate-effect path — but they must not be silently dropped, because AC-3 is stale-approval drift and AC-4 is the ADR-010 "declared, not assumed" rule.

**Regression risk:** low. The shipped 8 specs already satisfy AC-1/AC-2 (positive controls pass on both trees), so a correct fix changes no existing capability's behaviour — it only refuses declarations nobody ships today.

---

## 5. Coordination status (honest, per §4 "publish blocked work")

| Party | Status |
|---|---|
| **Agent 11** (retry/declaration metadata owner) | No shared channel exists; coordination is by published report. My inventory and criteria are ready for their read-only audit to confirm, contradict, or extend. |
| **Agent 23** (crash/restart windows) | **Overlap boundary declared:** I claim only the *mid-run* retry gate. I make **no claim** about crash/restart replay correctness; that is Agent 23's matrix. AC-1 deliberately aligns the mid-run gate to Agent 23's replay predicate rather than inventing a third rule. |
| **Agent 6** (sole production writer) | Published **BLOCKED** on PR #62: session pinned to `arena/330d762f-arion`, not based on the frozen SHA, cannot create a remediation branch. So Phase B has no active implementer as of this writing. These criteria are ready for whoever gets the remediation branch. |
| **Agent 1** | No new candidate designated (§4 Phase C requires one after implementation). I will rerun AC-1…AC-4 against the new SHA when frozen. |

---

## 6. Limitations

- **L-15** — Local pytest only; the frozen SHA still has **no commit status checks** and no Actions run. Nothing here is CI.
- **L-16** — Single environment (one Linux sandbox, CPython 3.11.2, editable-style `sys.path`, no wheel), same as my earlier rounds.
- **L-17** — AC-1's runtime case is **in-process** (`CapabilityError` inside the capability), not a process kill. Its *replay* half is asserted from source reading of `engine.py:3498`, not from a crash experiment — that is Agent 23's lane.
- **L-18** — The consistency rules in AC-2 are my reading of ADR-010 / ADR-006 semantics. If Agent 11 or Agent 6 holds a different intended contract (e.g. permitting `retry_safe=True` on an idempotent mutating action), the rule set must be agreed before implementation; the positive control shows the shipped catalog does not require any relaxation.
- **L-19** — Issue #78 has 0 retrievable comments, so no per-agent comment assignments could be cross-checked; the issue body is the sole authority used.
- **L-20** — My 18-case total replaces the previously reported 13-case total. Counts from the earlier 13-case run are **not pooled** with these.

---

## 7. Explicit statements

**No production code was changed.** This round added only: five test functions in `tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py` (Fresh-11's own path) and three evidence files under `docs/coordination/agent-evidence/fresh-agent-11/`. No `arion/**`, `.github/**`, `docs/adr/**`, shared fixture, `conftest.py`, or gate module was touched.

**The frozen ref was not moved.** `candidate/reliability-2026-12-05` still resolves to `5c505a4…`; I did not check out, commit to, amend, force-push, merge or rebase it, and I did not create any branch. `main` still resolves to `77dad38…`.

**Decision remains HOLD / NOT READY.** Agent 28 owns the release verdict; no Round 5 candidate SHA, post-fix result, Actions run, or release recommendation is claimed here.

---

## 8. Evidence and pin

| Artifact | SHA-256 |
|---|---|
| `round5-triage-canonical-5c505a4.txt` | `9e6d7b0977c5d352f70bceadd77875b48ef3c5374752cf5a7baf32f117e6cfad` |
| `pytest-canonical-5c505a4-fresh11-round5-consistency.txt` | `77231cb7c135b901f1b7407f179867bbf56e2243f35881798bd3ccdace3faf14` |
| `pytest-baseline-77dad38-round5-consistency.txt` | `86ec08da5e6c709e9c6a8439279fa08b449cc092c30b5aadab90f5cc8cf5deb2` |
| `test_retry_safety_declaration_audit.py` (18-case version) | `b52ad081bccae239c0864c637fa3d9390ab86477124d9d0e5a44c189246d02e7` |
| **Tested source** | `5c505a413de867d485a53ad8d66da5bd097cb9c2` (tree `5410763bd0b46dab426bc28cceed0862cefd1d25`) |
| **Evidence commit (stable pin for all Phase A results)** | `26df9db369e6f14897f662ef304e3b5e6c62c668` — verify later commits are docs-only with `git diff --stat 26df9db HEAD -- docs/coordination/agent-evidence tests/independent` (empty) |



---

## 9. Publication record (Round 5)

| Action | Target | Result |
|---|---|---|
| Push Phase A report + evidence + 5 new cases | `origin/arena/5cbf3b71-arion` | **pushed**; PR #69 **OPEN / unmerged**, base `coordination/30-agent-work-orders-2026-12-05` |
| Publish Phase A summary | PR #69 conversation | **success** — https://github.com/yashmitvats1-hash/Arion/pull/69#issuecomment-7455484130 |
| Post Phase A registry entry | Issue **#78** comment | **BLOCKED** — `gh issue comment 78` returned `Message: Resource not accessible by integration, Locations: [{Line:1 Column:49}]` (2026-12-06T10:0xZ) |
| Post earlier entries | Issue #64, Issue #77 | **BLOCKED**, same error class (recorded in `fresh-agent-11-onboarding.md` §5 and this file) |

Per Issue #78 §5, the blocked issue-comment content is published in full in the PR #69 conversation instead. No other channel was used as a relay.

**Post-conditions verified after publishing:** `candidate/reliability-2026-12-05` still `5c505a4…`, `main` still `77dad38…`, working tree clean, only `docs/coordination/**` and `tests/independent/fresh-agent-11/**` differ from `main`.
