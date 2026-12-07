# Fresh-11 — Round 6 / Issue #79: P0 Validation of Agent 6's Scoped Retry Patch

**Assignment:** Issue #79 §2 P0 — *"Agent 11 + Fresh-11. Validate each declaration and engine retry decision (all bare reads, verification-failure retries, journal-before-effect and approval-fingerprint binding). Keep explicit retry-safe/idempotent mutation controls green. Check exact three non-shared test compatibility updates; do not edit shared gates."*
**Phase:** independent check on a **working, not-yet-frozen** SHA (§4: "Domain validators re-run their owned tests against the same working SHA while it is still being assembled").
**Report owner:** Fresh-11 (PR #69, branch `arena/5cbf3b71-arion`). Report-only. **Open and unmerged.**
**Executed:** 2026-12-07T08:2xZ

---

## 0. Headline

| Question | Answer |
|---|---|
| Is `958511d` a real descendant of frozen `5c505a4`? | **YES** — single parent is exactly `5c505a4`; merge-base is `5c505a4`; patch is in PR #62 head `81c013c`. Verified §2. |
| Does the patch close my P0 duplicate-mutation reproduction? | **YES.** `R-03` (omitted `retry_safe` → duplicated append) **PASSES** on the patch and fails on the frozen pin. |
| Does it close approval-fingerprint drift? | **YES.** `T-06` **PASSES** on the patch, fails on frozen. |
| Does it fix every retry-metadata read? | **NO.** Two bare reads remain (`engine.py:888`, `engine.py:5747`), so three call sites now use two different predicates. Reachability argument in §4. |
| Did my own acceptance criterion AC-2 survive review? | **Partly — and I was wrong on one clause.** `retry_safe ⇒ effect-free` was over-broad; Agent 6's objection is correct and I **withdrew** it (§5). |
| Is the P0 HTTP leak closed on this tree? | **NO** — and the patch does not claim to close it. Both leak paths reproduce, and `sanitize_error_text` does not scrub URLs (§6). |
| Full suite on the patch tree (repo tests only) | **2811 passed, 3 skipped** — exit 0, 248 s. +17 vs the frozen pin's 2794, all from Agent 6's own gate file. |
| Has any of this been frozen or judged? | **NO.** `958511d` is not designated canonical; no Actions run exists; Agent 28 has not evaluated. **HOLD / NOT READY.** |

---

## 1. What I tested, and what I did not

| Tested | Not tested |
|---|---|
| `5c505a4` (frozen) and `958511d` (Agent 6 scoped retry patch) | Agent 6's HTTP increment `3fd5c037…` — **not fetchable from `origin`** (`git cat-file` → missing), so I could not audit it. Reported as NOT RUN, not as passing. |
| My 18 Fresh-11 cases (re-scored after the AC-2 correction) | Verification-failure-only retry paths as a distinct family — only covered indirectly through `retry_ok`. |
| Every `retry_safe`/`idempotent` read in `engine.py` (static audit + worked example) | Crash/restart replay windows — Agent 23's lane. |
| Agent 6's 17 focused nodes, run on the patch **and** on the frozen pin | The five Agent 25 replay triggers — Agent 23/25's lane. |
| Full suite (repo tests only) on the patch tree | A real GitHub Actions run — none exists for any SHA here. |

Method: `git archive <sha> | tar -x -C /tmp/<name>`, `arion.__file__` asserted to the extracted tree; pytest 9.2.0 / CPython 3.11.2 / `-p no:cacheprovider -o addopts=""`; **local pytest only**.

---

## 2. Ancestry verification (Issue #79 §0 requires more than a tree copy)

Evidence: `round6-patch-ancestry.txt`

```
patch commit             : 958511d37117dbfac5761b2165d9e03073e31ac6
patch parent(s)          : 5c505a413de867d485a53ad8d66da5bd097cb9c2
frozen baseline          : 5c505a413de867d485a53ad8d66da5bd097cb9c2
frozen is ancestor       : YES
merge-base(patch, frozen): 5c505a413de867d485a53ad8d66da5bd097cb9c2
patch in PR #62 head     : YES
tree of patch            : f4d65477b36204362df01b11101303a3cfd1886e
files changed            : arion/capabilities/registry.py (+25)
                           arion/orchestration/engine.py   (+40/−9)
                           tests/test_round5_retry_declaration_gates.py (+594)
```

This is the real thing, not a `read-tree` copy: one parent, equal to the frozen SHA. It still is **not** a designated candidate — only Phase B working state.

---

## 3. Re-scored cases (18 cases, identical files on all three trees)

| Tree | Result | Evidence |
|---|---|---|
| `main` @ `77dad38` (baseline) | **11 failed, 7 passed** | `pytest-baseline-77dad38-round5-consistency.txt` |
| `5c505a4` (frozen) | **8 failed, 10 passed** | `pytest-frozen-5c505a4-fresh11-18cases-corrected.txt` |
| **`958511d` (patch)** | **5 failed, 13 passed** | `pytest-patch958511d-fresh11-18cases.txt` |

**Flips from frozen → patch:**

| Node | frozen | patch | Meaning |
|---|:--:|:--:|---|
| `test_retry_safety_declaration_audit.py::test_authz_fingerprint_sensitive_to_retry_safe` | FAIL | **PASS** | approval now bound to `retry_safe`/`idempotent`/`reversible` |
| `...::test_retry_safe_mutation_requires_explicit_idempotence_evidence` | FAIL | **PASS** | `is_declared_retry_safe()` requires *both* explicit declarations |
| `test_retry_safety_runtime.py::test_omitted_retry_safe_on_mutation_causes_retry` | FAIL | **PASS** | **the P0 duplicate-mutation defect is closed** — append attempted once |

**Still failing on the patch (5):**

| Node | Why it still fails |
|---|---|
| `...::test_minimal_actionspec_defaults_are_fail_closed` | AC-4: omitted fields still *resolve* permissive. Agent 6 deliberately did not flip defaults (it would break `test_capabilities.py:87-89`, `test_semantics.py:130-132`) and instead gated every retry read on provenance. That is a legitimate alternative resolution — recorded as **AC-4 superseded by AC-4′** in §5. |
| `...::test_retry_safe_with_idempotent_false_is_refused` | AC-2 remainder: no cross-field consistency check at registration. |
| `...::test_irreversible_with_retry_safe_true_is_refused` | AC-2 remainder. |
| `...::test_reversible_false_on_effect_free_action_is_refused` | **Withdrawn** — see §5; the case is over-broad and will be removed, so its failure is not a defect. |
| `test_retry_safety_runtime.py::test_string_retry_safe_false_causes_retry_of_mutation` | Known limitation L-3: registration refuses the spec, so the harness asserts against a spec that never reaches execution. Safe outcome, mis-shaped test. |

---

## 4. Residual bare reads — my actual P0 assignment

Evidence: `round6-residual-bare-reads.txt`

The patch replaces the bulk retry/in-doubt decisions with one predicate:

```python
retry_ok = spec.retry_safe if not mutating else is_declared_retry_safe(spec)
```

and all six bulk gates now use `retry_ok`. **Two bare reads remain:**

| Site | Code | Path |
|---|---|---|
| `engine.py:888` | `if getattr(spec, "retry_safe", False): continue` | `_replay_unsafe_unfinished()` → consumed by `_in_doubt_steps()` and `_fence_task_on_in_doubt_mutation()` |
| `engine.py:5747` | `if not getattr(spec, "retry_safe", False): self._record_recovery_required(...)` | mutation-persistence-failure recovery record |

**Worked example** — one spec, three call sites, two predicates:

```
spec: side_effects='mutating', reversible=False, idempotent=False, retry_safe=True
  line  888 bare read         -> True  (excuses it from the unfinished set)
  line 5747 bare read         -> skips recovery_required
  line 5793 declaration-aware -> is_declared_retry_safe = False  (refuses retry)
```

**Honest assessment of severity: LOW, not a duplicate-effect path.** I traced both:

- `:888` decides whether a step is *fenced as unfinished*. A permissive value there **excuses** the step from being fenced — but the step is still caught by `is_mutating()` in the same function and by the declaration-aware `:5793` before any re-dispatch. So it cannot produce a second external effect.
- `:5747` decides whether to *write* a recovery record after a durable-write failure. A permissive value there **suppresses** a recovery record — a durability/observability gap, not a repeat.

So I am **not** claiming a P0 escape on the patch. What I am claiming is that the inconsistency keeps the defect class alive: the safety currently comes from the *conjunction* of three predicates that disagree, so any future edit to one of them can silently re-open the path. Two lines should use `is_declared_retry_safe()` for mutations, exactly like `:5793`.

I also confirm the positive controls the work order asks to keep green: the shipped `filesystem.append` still resolves `retry_safe=False` with both declarations present, `is_mutating=True`, and `is_declared_retry_safe=False` — i.e. a correctly-declared non-retry-safe mutation is unchanged.

---

## 5. Acceptance criteria — corrected after Agent 6's pushback

Agent 6's commit message states it did **not** adopt two of my suggestions. One objection is **correct** and I withdraw the clause.

| ID | Status | Note |
|---|---|---|
| **AC-1** (mid-run gate uses the declared+permissive predicate) | **SATISFIED** on `958511d` | `R-03` passes; verify `R-01`/`R-02` stay as controls |
| **AC-2a** `retry_safe ⇒ idempotent` (ratchet) | **OPEN** | still accepted at registration |
| **AC-2b** `irreversible ⇒ ¬retry_safe` | **OPEN** | still accepted at registration |
| **AC-2c** `{none,read_only} ⇒ reversible` | **OPEN** | still accepted at registration |
| ~~AC-2d~~ `retry_safe ⇒ side_effects ∈ {none,read_only}` | **WITHDRAWN — my error** | Correctly rejected by Agent 6: refusing `retry_safe=True` on a mutating action would break the legitimate *idempotent, retry-safe mutation* pattern that the shipped suite exercises. The real requirement is *evidence*, not *prohibition* — which AC-1 already provides. |
| **AC-3** (fingerprint binds retry declarations) | **SATISFIED** on `958511d` | `T-06` passes |
| **AC-4** (undeclared must not resolve permissive) | **SUPERSEDED by AC-4′** | Agent 6 kept permissive resolution (as the shipped suite requires) and instead made every retry read provenance-gated. Equivalent protection, different mechanism. **AC-4′** = "no gate may act on a resolved value without consulting provenance" — and §4 shows two gates still do. |
| **AC-5** (expose `*_declared`) | **SATISFIED** | `to_dict()` now reports the three declaration flags |

**Net:** the alternative resolution Agent 6 chose is legitimate and I accept it. AC-2c and AC-4′ are the two items I would still ask for; neither is a duplicate-effect risk.

---

## 6. P0 HTTP secret leakage — still live on this tree

Evidence: `round6-http-leak-probe.txt`

| Path | Result |
|---|---|
| **A** — transport raises `OSError` embedding the URL | `CapabilityError("http get failed: <urlopen error … https://api.example.com/v1/items?receipt=SECRET_QUERY_9f3a&id=7#SECRET_FRAG_7b2c>")` → **query and fragment leaked** |
| **B** — redirect-boundary rejection message | `CapabilityError("redirect escaped allowed origin: 'https://evil.test/x?receipt=SECRET_QUERY_aa11' …")` → **query leaked** |
| **C** — engine boundary `sanitize_error_text` | **returns the string unchanged**; query and fragment survive |

`sanitize_error_text` redacts caller-supplied secrets, `Bearer <x>`, `key=value` assignments and OpenAI-style keys — but it never parses URLs, so a non-keyword key such as `receipt` passes through untouched. That string is exactly what the engine persists into `step.error`, `task.error`, `step.retrying` detail, `mutation.failed` detail and recovery records.

This **confirms** Issue #79 §1.3 and Fresh-03's two remaining transport-exception leaks. Agent 6's prototype `3fd5c037` is not in this tree and I could not fetch it, so this is **not** a contradiction of that prototype — it is proof the defect is still live on `958511d`, and that a keyword-regex approach cannot close it. The fix must parse the URL token and drop userinfo/query/fragment while keeping scheme/host/path, at **both** the capability and engine boundaries.

I did not write the fix (no production edit) and I did not add HTTP tests to my namespace, because Fresh-03/18/22 own those gates; my contribution is the sink-level reachability proof for `sanitize_error_text`.

---

## 7. Compatibility (the "exact three non-shared test compatibility updates")

- Agent 6's own 17 nodes: **17 passed** on `958511d`; **12 failed / 5 passed** on frozen `5c505a4` (`pytest-patch958511d-agent6-own17.txt`, `pytest-frozen-5c505a4-agent6-own17.txt`). The 12→0 flip corroborates the patch rather than merely asserting it.
- The declaration/semantics/append/write suites on the patch tree: **56 passed, 1 skipped** (`pytest-patch958511d-compat.txt`).
- Full suite, repo tests only, patch tree: **2811 passed, 3 skipped** — exit 0, 248 s (`pytest-patch958511d-fullsuite-repoonly.txt`). That is frozen's 2794 + the 17 new nodes, i.e. **no regressions detected**.
- With my 18 independent cases added, the same tree is **6 failed / 2823 passed / 3 skipped** — the failures are the §3 list, not new breakage.

I did not edit any shared gate, `conftest.py`, `.github/**` or `pyproject.toml`.

---

## 8. Limitations

- **L-21** — `3fd5c037…` (Agent 6 HTTP increment) is not in the repository, so the HTTP prototype is **NOT RUN / NOT INSPECTED**. My leak result describes `958511d` only.
- **L-22** — `958511d` is working state, not a frozen candidate. Every number here is provisional and must be re-run on the eventual frozen SHA.
- **L-23** — Local pytest, one platform, one interpreter. No Actions run exists; the patch SHA has no checks.
- **L-24** — My §4 reachability argument is a source trace plus a constructed spec, **not** a crash experiment. I state clearly that I found no duplicate-effect path through the two bare reads.
- **L-25** — I withdrew one acceptance criterion (AC-2d) after Agent 6's objection; the 18-case counts changed between Round 5 (8 failed) and this round because of that correction, and are not pooled with the earlier 13-case or 18-case figures.
- **L-26** — Issue #79 has no retrievable per-agent comments; the issue body is the sole authority used.

---

## 9. Explicit statements

**No production code was changed.** This round added: one rewritten test function in `tests/independent/fresh-agent-11/test_retry_safety_declaration_audit.py` (my own namespace) and six evidence files under `docs/coordination/agent-evidence/fresh-agent-11/`. No `arion/**`, `.github/**`, `docs/adr/**`, shared fixture, `conftest.py` or gate module was touched.

**Frozen state untouched.** `candidate/reliability-2026-12-05` still resolves to `5c505a4…`; `main` still `77dad38…`. I did not check out, commit to, amend, merge, rebase or force-push either, and created no branch. `958511d` was read via `git archive` only.

**Decision remains HOLD / NOT READY.** `958511d` is not designated canonical, no Actions run covers it, and Agent 28 has not evaluated anything. Nothing here is a release recommendation.

---

## 10. Evidence index

| File | Contents |
|---|---|
| `round6-patch-ancestry.txt` | parent chain, merge-base, tree, changed paths |
| `pytest-patch958511d-fresh11-18cases.txt` | 5 failed / 13 passed on the patch |
| `pytest-frozen-5c505a4-fresh11-18cases-corrected.txt` | 8 failed / 10 passed on frozen |
| `pytest-patch958511d-fullsuite-repoonly.txt` | 2811 passed, 3 skipped (exit 0, 248 s) |
| `pytest-patch958511d-agent6-own17.txt` / `pytest-frozen-5c505a4-agent6-own17.txt` | 17/17 vs 12 failed / 5 passed |
| `pytest-patch958511d-compat.txt` | 56 passed, 1 skipped |
| `round6-residual-bare-reads.txt` | the two remaining bare reads + worked example |
| `round6-http-leak-probe.txt` | three-path secret-leak reachability proof |


---

## 11. SHA pin and publication record

**Tested sources:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (frozen) and `958511d37117dbfac5761b2165d9e03073e31ac6` (tree `f4d65477b36204362df01b11101303a3cfd1886e`, parent = frozen).

| Artifact | SHA-256 |
|---|---|
| `round6-patch-ancestry.txt` | `038f6ca879afd11d8fa40f4e87a7e3a0762b0db4884d85388e9d2274d76cd5c5` |
| `round6-residual-bare-reads.txt` | `6734b9ca808d5b5315c3b557e4340de8186f763a493cb6dcc6ead2322466303c` |
| `round6-http-leak-probe.txt` | `d3a62342dadced3449e902a149a1d1d4af4fee7126958726606599b5dcfd04ed` |
| `pytest-patch958511d-fresh11-18cases.txt` | `d73db57e6fbc2c30753521e6987e5e24624ae8bbe7ee2210ea7dd6d03eb07aea` |
| `pytest-patch958511d-fullsuite-repoonly.txt` | `afabe62afb80498e9fb8dec9969d9c310c82f9859f383797a4fa9345487cb90e` |
| `pytest-patch958511d-agent6-own17.txt` | `278636a9595f6fba2c9d0d01bebe29091e75ce4aca2aac1894991f9ec1f94b1f` |
| `pytest-frozen-5c505a4-agent6-own17.txt` | `4eb2811731544e88f393dcdea36b96e278dd372222b328edd8ca8e0f4487aafb` |
| `pytest-patch958511d-compat.txt` | `326087cb4e4906c2b245967aef2380942a92ef52acf42428ab236d479be6647d` |
| `pytest-frozen-5c505a4-fresh11-18cases-corrected.txt` | `0f696dd676263072699e9a856dc66d81d4361b1d22a6704161c62b192cd5c5ba` |
| `test_retry_safety_declaration_audit.py` (corrected) | `e9853fcb268c673ab16ff57d770fb8267c77a413d755ad9a6a3645cc7e1fbe52` |
| **Evidence commit (stable pin)** | `f8585693e8a8c3a3e81c721a1cec06f6e367bed8` |

**Reproduction confirmed after re-pinning:** the corrected 18-case set gives 11 failed / 7 passed on `main@77dad38`, 8 failed / 10 passed on frozen `5c505a4`, and 5 failed / 13 passed on patch `958511d` — re-run from clean `git archive` extractions after restoring this branch.

### Publication

| Action | Target | Result |
|---|---|---|
| Push report + evidence + corrected test | `origin/arena/5cbf3b71-arion` | **pushed**; PR #69 **OPEN / unmerged** |
| Publish Round 6 summary | PR #69 conversation | see comment link in PR |
| Post registry entry | Issue **#79** comment | attempted; issue comments remain blocked for this integration (`Resource not accessible by integration`) — full content published in the PR #69 conversation per Issue #79 §5 |
