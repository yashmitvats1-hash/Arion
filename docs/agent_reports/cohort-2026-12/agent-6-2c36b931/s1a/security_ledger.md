# Agent 6 — S1-A: Security-boundary and adversarial-control ledger

**Issue:** [#92](https://github.com/yashmitvats1-hash/Arion/issues/92) §7 — ten fixed tasks
**Role:** Agent 6 — Capabilities, authorization & security specialist
**Session:** `arena/2c36b931-arion` · **PR:** [#91](https://github.com/yashmitvats1-hash/Arion/pull/91) (open, unmerged)
**Phase:** S1-A · **Release:** **HOLD / NOT READY**
**Authority:** auditor only. **No production-write authority.** No authority was inherited from the previous 30-agent Agent 6.

## 0. Evidence provenance

All evidence is **LOCAL** execution in one isolated environment. None of it is CI. `main` and candidate results are reported **separately and never pooled**.

| | Inspected source | `arion/` tree | `tests/` tree | Tree state |
|---|---|---|---|---|
| `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | `86d8375181a48b37d31b2167cd1058ca0ef905b8` | `7b1603ffe91514204f8b2a3c15d95dc562fc8416` | clean (`git status` empty) |
| candidate | `5c505a413de867d485a53ad8d66da5bd097cb9c2` | `ad5e617d0d3b5fc1e2b21d57a96d52a850f80709` | `bba9a3b9de9310f3cd79cc826ae6cd0d73ce9335` | clean (`git status` empty) |

- **Environment:** CPython `3.11.2`, pytest `9.2.0`, `Linux-6.1.158+-x86_64-with-glibc2.36`, SQLite `3.40.1`, venv `/tmp/agent6-venv` (outside the repository).
- **Isolation:** each SHA was checked out into a **separate clean git worktree** (`/tmp/arion-main`, `/tmp/arion-cand`) so `arion.__file__` attestation and `git status` are meaningful. Every probe prints its own source attestation (`arion_file`, `git_head`, `arion_tree`, `tests_tree`, `git_status`).
- **Reproduction:** `s1a/run_all.sh <tree> <label>` regenerates every number below in one command.
- **Raw logs:** `s1a/full_run_main_77dad38.log`, `s1a/full_run_candidate_5c505a4.log`, `s1a/sink_matrix_main_77dad38.jsonl`, `s1a/sink_matrix_candidate_5c505a4.jsonl`, `s1a/role_matrix_main_77dad38.json`, `s1a/role_matrix_candidate_5c505a4.json`.
- **Probe sources:** `s1a/*.py` (committed so results are reviewable, not just asserted).

### Carriers used

High-entropy values deliberately **not** shaped like credentials (no `token`, `secret`, `key`, `password`), to prove keyword redaction is insufficient:

| Carrier | Value |
|---|---|
| query name | `receiptpb02` |
| query value | `Vq7Zr4Lm9Xw2Nt6Bk1Hs5Cy8Jd3Gf0Pa` |
| userinfo user | `svcacctpb02` |
| userinfo password | `Up3Kd8Wq1Nz5Rt9Ym2Lb6Xv4Hc7Jg0Fs` |
| fragment | `fragpb02Qw8Er5Ty1Ui4Op7As3Df6Gh2Jk9Lz` |

---

## Task 1 — Re-verify the nine published probe cases in one isolated environment

**VERDICT: 12/12 published cases REPRODUCE on `main@77dad38`; 9/9 negative controls reject.**

Command: `PYTHONPATH=/tmp/arion-main /tmp/agent6-venv/bin/python /tmp/arion-main/scripts/audit_issue18_repro.py`
Result: exit `0`, runtime ~1.7 s, all cases `"reproduced": true`.

| Case | Reproduced | Key observed value |
|---|---|---|
| `deterministic_rename` | yes | goal `completed`, `target_exists: false` |
| `model_rename` | yes | goal `completed`, `target_exists: false`, `plan_source: model` |
| `memory_skip` | yes | goal `completed`, `capability_executions: 0`, task statuses `["failed","completed"]` |
| `http_500` | yes | goal `completed` on HTTP 500 |
| `git_dotgit_symlink` | yes | `outside_content_observed: true` |
| `write_temp_symlink` | yes | `outside_after: AGENT_PAYLOAD` |
| `approval_payload_swap` | yes | `file_content: SUBSTITUTED_PAYLOAD`, `fingerprint_unchanged: true` |
| `redirect_allowlist_mismatch` | yes | `direct_b_allowed_by_policy: false`, body `OFF_POLICY_BODY` |
| `provider_unbounded_read` | yes | `read_arguments: [null]` (unbounded) |
| `crash_append_duplicate` | yes | `BASEAA` (duplicate append), `recovery_records: 0` |
| `declaration_taxonomy_fail_open` | yes | unknown risk **and** unknown side-effect both completed |
| `observation_non_finite` | yes | `persisted_nan: true`, `persisted_inf: true` |

**External controls:** `scripts/audit_issue18_controls.py` → 9/9 `rejected: true` (`model_forbidden_authority_field`, `model_extra_param`, `model_omitted_resource`, `model_oversized_param`, `model_deep_nesting`, `tool_output_non_mapping`, `tool_output_non_string_key`, `tool_output_cyclic`, `tool_output_oversize`).

### Finding T1-A — the evidence script's exit code cannot fail

`scripts/audit_issue18_repro.py` returned **exit `0`** while reporting 12 reproduced defects. A defect-detection script whose exit code is always 0 cannot gate anything; any harness that trusts its exit status will read a fully defective tree as success. Recorded for Agent 7 / Agent 10; **not** edited (out of scope).

> Note: the task says "nine published probe cases"; the script actually exposes **twelve**. All twelve were run and reported rather than dropping three.

---

## Task 2 — Trace URL userinfo / query / fragment / malformed / wrapped exceptions into all eight sinks

**VERDICT: all eight #79 non-execution sinks leak on `main@77dad38`. Identical on `candidate@5c505a4` — the frozen candidate does not fix this.**

The eight sinks, and where they are written from:

| # | Sink | Durable record | Writer path |
|---|---|---|---|
| 1 | step error | `PlanStep.error` | `engine.py` step-failure path |
| 2 | task error | `Task.error` | `_finalize`/task-failure path |
| 3 | audit events | `audit_events.detail` | `EventLogger` → `SQLiteStorage` |
| 4 | JSONL log | `events.jsonl` | `JsonlEventSink` |
| 5 | scheduler record | `scheduler_work.error` (500-char truncation) | scheduler work recorder |
| 6 | episode | `episodic_memories.failures` | `MemoryStore.record_episode` |
| 7 | reflection | `reflections.what_failed` | reflector |
| 8 | persisted task/plan rows | `tasks.snapshot`, `checkpoints.snapshot`, `goal_plans.plan_summary` | task/plan persistence |

### Sink matrix — `main@77dad38` (clean tree, attested)

| Case | Transport | Task | Leaking sinks (of 8) |
|---|---|---|---|
| `query_and_fragment` | raising/plain | failed | **8** — step_error, task_error, audit_events, jsonl, scheduler_record, episode, reflection, task_row_persisted |
| `query_and_fragment` | raising/**chained** | failed | **8** (same set) |
| `secret_in_query_name` | raising/plain | failed | **8** (same set) |
| `fragment_only` | raising/plain | failed | 7 — all but reflection |
| `userinfo` | raising/plain | failed | 1 — task_row_persisted |
| `malformed_url` | raising/plain | failed | 1 — task_row_persisted |
| `clean_control` | raising/plain | failed | 0 ✅ |
| `query_and_fragment` | **200 OK** | completed | 1 — task_row_persisted (error sinks clean ✅) |
| `clean_control` | **200 OK** | completed | 0 ✅ |

### Sink matrix — `candidate@5c505a4` (clean tree, attested)

**Byte-for-byte identical** to the `main` matrix above, including the success-path row. The candidate's added `redirects.py`/`http_status_ok` do not touch error-text construction.

### Positive / negative controls

- **Positive (leak):** `query_and_fragment` + raising transport → 8/8 sinks carry `query_value`, `query_name` and `fragment`.
- **Positive (leak, wrapper):** **chained** exception (`raise OSError(...) from ValueError(...)`) → still 8/8. A single-level `except` that unwraps one cause is therefore insufficient.
- **Negative (no false positive):** `clean_control` under both transports → 0 sinks. The scanner does not match on its own fixtures.
- **Negative (redaction not merely keyword-based):** the leaking query key is `receiptpb02`, which no sensitive-keyword list would contain.

### Finding T2-A — the success path is not clean either

With a **200 OK** response, all seven *error* sinks are clean (correct), but `tasks.snapshot`, `checkpoints.snapshot` and `goal_plans.plan_summary` still contain the raw URL.

Cause: `StepPlan.to_dict()` (`arion/state/models.py:121-135`) emits `"params": self.params` **verbatim**, and `engine.py:4017-4021` stores `[step.to_dict() for step in steps]` as the immutable `plan_summary` via `record_plan_version` → `claim_goal_plan` → `goal_plans`. The URL enters through the plan, not through any error message.

**Why this is a distinct defect and not a duplicate of T2-B:** the two have different writers (`PlanStep.to_dict` vs error-text construction), different sinks (plan/task snapshots vs seven error sinks), different triggers (any accepted plan vs only failures), and the candidate fixes neither. `present_resource` redacts the *display* of the same value in events and CLI, so the architecture already treats this value as sensitive — the persisted plan row is an unredacted copy of the same secret.

**Confidence: HIGH** (reproduced on both SHAs, positive and negative controls).

### Finding T2-B — userinfo reaches durable plan lineage

A URL with `user:pass@host` is **refused** by policy (`outside boundary … for role 'url'`), and the seven error sinks are clean — the refusal message contains no userinfo. But the raw userinfo URL survives in `tasks.snapshot`, `checkpoints.snapshot` and `goal_plans.plan_summary` (Task 2 `userinfo` row, sink 8).

This matters because ADR-063 and the #79 work orders describe the userinfo case as an *error-message* problem. The evidence shows a second path: **refused requests still have their full params persisted as plan lineage.** `UrlBoundary` strips userinfo when it evaluates the URL, but nothing strips it before the plan row is written.

**Confidence: HIGH** for the persistence; **INCONCLUSIVE** on whether any shipped capability can be induced to *emit* a userinfo URL in an error, since `http.get` refuses it at the boundary before dispatch (`transport_calls: 0`).

---

## Task 3 — Redirect target changes vs policy/resource boundary and verification

**VERDICT: `main@77dad38` completes goals on off-policy redirect targets. `candidate@5c505a4` blocks all five. This is a genuine candidate improvement.**

| Case | `main` goal | final URL allowed by policy? | body | `candidate` goal |
|---|---|---|---|---|
| in-policy redirect `A→A/data` | completed | True | `OK` | completed |
| **off-policy `A→B`, cap allows both** | **completed** | **False** | **`OFF_POLICY_BODY`** | **active (blocked)** |
| off-policy `A→B`, cap restricts to A | active | — | None | active |
| redirect to `file:///etc/passwd` | active | — | None | active |
| cross-origin `A→B/x→B/y` | **completed** | **False** | **`BODY`** | **active (blocked)** |
| | | | | |

- **Positive control:** in-policy redirect completes with the expected body on both SHAs (the mechanism works when the target is allowed).
- **Negative control:** capability restricted to `A` refuses `B` on both SHAs.
- **Finding:** on `main`, the *policy* boundary did not allow the final URL (`policy_allows_final: False`) yet the goal **completed** and returned the off-policy body. Verification used `schema_keys`, which cannot distinguish "200 from the allowed origin" from "200 from an arbitrary redirect target".
- No live network, no credentials; `FakeTransport` only.

**Confidence: HIGH** for `main`; **HIGH** for the candidate contrast (both trees run, attested, separate logs).

---

## Task 4 — Resource roles through PlanValidator → policy → fingerprint → lock identity

**VERDICT: the chain is correct at three of four consumers and **broken at the approval fingerprint on `main`**. The candidate fixes the fingerprint via `params_digest`. All multi-role defects are **latent**, not live — see the exposure note.**

Fifteen cases were run through every consumer. `A=` `safe.txt`, `B=` `benign.txt`, `C=` `critical_config.txt`, `E=` `../escape.txt`.

| Case | PlanValidator (`main`) | Policy (`main`) | Lock identity (`main`) |
|---|---|---|---|
| baseline 2 roles clean | ACCEPT | require_approval | `['filesystem:path','safe.txt']` |
| role **add** 3 roles clean | ACCEPT | require_approval | `['filesystem:path','safe.txt']` |
| role **add**, 3rd role escapes | **ACCEPT** | **deny** (`outside boundary … role 'log'`) | primary only |
| role **remove**: param absent | REJECT ✅ | deny ✅ (`missing resource … role 'dst'`) | primary only |
| role **remove**: `dst=""` | **ACCEPT** ❌ | deny ✅ | primary only |
| role **remove**: `dst=None` | REJECT ✅ | deny ✅ | primary only |
| primary empty `src=""` | **REJECT** ✅ | deny ✅ | `['filesystem:path', None]` |
| role values **swapped** `src↔dst` | ACCEPT | require_approval | `['…','benign.txt']` |
| **`dst` → critical target** | ACCEPT | require_approval | **unchanged** `['…','safe.txt']` |
| `dst` escapes (`../escape.txt`) | **ACCEPT** ❌ | **deny** ✅ | primary only |
| `dst` absolute (`/etc/shadow`) | **ACCEPT** ❌ | **deny** ✅ | primary only |
| role **reorder** in declaration | ACCEPT | require_approval | `['…','benign.txt']` (now primary) |
| duplicate roles → same value | REJECT ✅ | deny ✅ | primary only |
| `dst` non-string (`12345`) | REJECT ✅ | deny ✅ | primary only |
| `dst` internal `..` (`sub/../safe2.txt`) | ACCEPT | require_approval | `['…','safe.txt']` |

`candidate@5c505a4` produced **0 structural differences** across every column above.

### Finding T4-A — approval fingerprint is primary-role-only on `main`

Measured `_authz_fingerprint`, base params `{src: safe.txt, dst: benign.txt}`:

| Mutation | `main`: fingerprint identical to baseline? | changed keys | `candidate`: identical? | changed keys |
|---|---|---|---|---|
| `dst → critical_config.txt` | **True** ❌ | none | False ✅ | `params_digest` |
| `dst → zzz_other.txt` | **True** ❌ | none | False ✅ | `params_digest` |
| `dst → ../escape.txt` | **True** ❌ | none | False ✅ | `params_digest` |
| `src → critical_config.txt` | False ✅ | `resource`, `resource_fingerprint` | False ✅ | `params_digest`, `resource`, `resource_fingerprint` |

The string `benign.txt` (the secondary role) appears **nowhere** in the `main` fingerprint blob. So on `main`, one approval for `copy safe.txt → benign.txt` authorizes `copy safe.txt → critical_config.txt`: identical fingerprint, different real-world effect.

On the candidate the fingerprint **does** change — but only through a whole-`params` `params_digest` key, not through a role-aware resource projection. The primary `resource`/`resource_fingerprint` keys remain primary-only on both SHAs.

### Finding T4-B — `PlanValidator` validates only the primary role

`PlanValidator._validate_resource` (`arion/intelligence/plan_validator.py:211-228`) inspects only `spec.resource_param`. Consequences visible above: `dst=""`, `dst="../escape.txt"` and `dst="/etc/shadow"` are **ACCEPTED into the plan** on both SHAs.

This is **contained by defence in depth**, not by the validator: `ResourcePolicy.decide` iterates the full `request.resources` set (ADR-061 C4) and denies every escaping case with the failing role named. No escape reached execution in any probe.

### Finding T4-C — mutation-lock identity is primary-role-only (unchanged on candidate)

`_lock_canonical` returned the primary pair in every case, including when `dst` changed to a critical target. Two concurrent tasks mutating **different** secondary destinations therefore take **no** lock contention against each other. On `main` this is compounded by T4-A: they also share one approval fingerprint.

The frozen candidate does **not** change lock identity (0 structural differences). ADR-063 documents this as unimplemented.

### ⚠ Exposure correction — these multi-role defects are LATENT, not live

Instance enumeration of the bootstrapped registry on `main@77dad38`:

```
REGISTERED CAPABILITIES: 6
filesystem.append.append  roles=['path']        mutating   retry_safe=False idempotent=False
filesystem.read.read      roles=['path']        read_only
filesystem.read.list      roles=['path']        read_only
filesystem.search.search  roles=['directory']   read_only
filesystem.write.write    roles=['path']        mutating   retry_safe=False idempotent=False
git.log.log               roles=['repo']        read_only
git.log.branches          roles=['repo']        read_only
http.get.get              roles=['url']         read_only

ACTIONS WITH >1 RESOURCE ROLE: 0 of 8
```

ADR-063's premise ("no action in the shipped catalog declares more than one role") is **confirmed on both SHAs**. Therefore T4-A, T4-C and the T4-B secondary-role holes are **not reachable through any shipped action today**.

This is a **correction to my onboarding report**, which listed the multi-role binding gaps as an active top-3 risk. They are real defects in code that ships, and they are exactly what blocks ADR-063 / a future `filesystem.move`, but they are **latent** and must be labelled as such in S1-B. Severity stays high for the **next** multi-role capability; it is **not** a present user-facing vulnerability.

---

## Task 5 — `canonical_identities` / `unresolved_roles` call-site audit

**VERDICT: `canonical_identities` and `unresolved_roles` have ZERO production callers and ZERO production consumers on both SHAs. They are neither dead code nor live controls — they are an unwired extension seam.**

Exhaustive `grep` over `arion/` on `main@77dad38`:

| Symbol | Production references | Kind |
|---|---|---|
| `canonical_identities` | **none** | defined only (`resource_set.py:88`) |
| `unresolved_roles` | `authz.py:121` — a **comment** referencing the name | no call |
| `primary_resource` | `engine.py:4709,4715` (`_extract_resource`) | **the only wired helper** |

**Absent consumers vs deliberate seam:** this is a deliberate seam, not accidental dead code. `resource_set.py`'s own module docstring states C2 is "a DERIVATION layer only … Those consumers are rewired in C3–C7", and ADR-061's status line records implementation only through **C4**. The C5–C7 consumers (canonical fingerprinting, lock ordering across roles) were never built. `canonical_identities` is the artefact those consumers were meant to use.

**The decision-relevant consequence:** an implementer who sees "`canonical_identities` is unused" and proposes removing it would delete the exact primitive ADR-063 says approval identity must **not** be built from (ADR-063: the canonical view is sorted and deduplicated, hence direction-blind, hence cannot express `a→b` vs `b→a`). Removing it is safe-looking and wrong-direction. **`DEFER`, not `REMOVE`.**

---

## Task 6 — Retry / idempotency / side-effect / reversibility declarations; every retry check, both SHAs separately

**VERDICT: `main` enforces nothing. The candidate validates *malformed* values at registration but still resolves *omitted* values permissively — and an omitted `retry_safe` on a mutating action retries 3× with 3 duplicate external effects on BOTH SHAs.**

### 6a — Taxonomy at registration (the path production uses)

| Declaration | `main` | `candidate` |
|---|---|---|
| `side_effects='sneaky'` | **ACCEPT** ❌ | REJECT ✅ `ActionDeclarationError` |
| `side_effects` omitted | ACCEPT → `read_only` | ACCEPT → `read_only` (still fail-open) |
| `risk='catastrophic'` | **ACCEPT** ❌ | REJECT ✅ |
| `risk` omitted | ACCEPT → `low` | ACCEPT → `low` |
| `retry_safe=None` | **ACCEPT** ❌ | REJECT ✅ |
| `retry_safe='false'` (string) | **ACCEPT** ❌ | REJECT ✅ |
| `retry_safe=0` | **ACCEPT** ❌ | REJECT ✅ |
| `retry_safe=False` | ACCEPT | ACCEPT |
| `retry_safe` omitted (mutating) | ACCEPT → **`True`** ❌ | ACCEPT → **`True`** ❌ |
| `reversible=None` | **ACCEPT** ❌ | REJECT ✅ |
| `idempotent='yes'` | **ACCEPT** ❌ | REJECT ✅ |

Also confirmed on `main`: `ActionSpec(**kw)` **construction alone** raises on nothing — all 15 malformed declarations construct successfully; only the candidate's registry-time `validate_action_declaration` rejects them.

### 6b — Does an omitted declaration actually cause duplicate effects?

Mutating capability, `CapabilityError` raised **after** the external effect; effect counter is the external oracle.

| Declaration | `main` attempts | **`main` external effects** | `candidate` attempts | **`candidate` external effects** |
|---|---|---|---|---|
| **`retry_safe` omitted** | 3 | **3** ❌ | 3 | **3** ❌ |
| `retry_safe=False` (control) | 1 | 1 ✅ | 1 | 1 ✅ |
| `retry_safe=True` (declared safe) | 3 | 3 (expected) | 3 | 3 (expected) |

Identical second series with **verification failure** instead of an exception: omitted → 3 effects on both SHAs; explicit `False` → 1.

**Therefore the #79 P0 replay family is NOT closed by the frozen candidate.** The candidate adds `retry_safe_declared` / `idempotent_declared` / `side_effects_declared` flags (`registry.py:208-210`, `177-187`) — and a `grep` over `arion/` shows **no reader of any `*_declared` attribute outside `registry.py`**. The flags are recorded and never consulted; every retry gate still reads `spec.retry_safe`, which for an omitted declaration is `True`.

### Retry decision sites (for Agent 3 / Agent 7 handoff)

`engine.py` reads `spec.retry_safe` at **8 sites** on `main` (`4816, 4901, 4923, 4948, 4960, 4989`) and at the same sites on the candidate (`5782, 5899, 5912, 5927, 5964, 5978, 6005, 6034`). All of them consume the resolved boolean; none distinguish *declared* from *defaulted*.

**Confidence: HIGH** — external effect counter, both SHAs, explicit controls.

---

## Task 7 — Path traversal, symlink write, `.git` symlink, sandbox containment

**VERDICT: containment holds. One dead guard and one deliberate normalisation collapse found; neither is exploitable today.**

### 7a — `RelativePathBoundary` (15 cases, `main@77dad38`)

14/15 match expectation. The one mismatch is not a hole:

- `allows("")` returns **`True`**, because `os.path.normpath("") == "."`, never `""`. The guard `if norm == "": return False` (`authz.py:184-185`) is therefore **unreachable for the empty string**.
- **It is not exploitable:** the policy layer refuses an empty resource *before* the boundary is consulted — `decide(resource="")` → `deny "resource-sensitive action c/a missing resource"`, and `resource=None` likewise. Defence in depth holds; the guard is simply dead code that reads as if it protects something.

Correctly refused: `../outside.txt`, `docs/../../outside.txt`, `/etc/passwd`, `//etc/passwd`, `..`, `../․․/x` (unicode). Correctly allowed: relative, `sub/../notes.txt`, `a/../notes.txt`, `.`, `sub/dir`.

### 7b — `canonical_resource` collapses normalisation variants (intentional)

| As declared | canonical | collides with |
|---|---|---|
| `a/../notes.txt` | `notes.txt` | `notes.txt` |
| `./notes.txt` | `notes.txt` | `notes.txt` |
| `docs//design.md` | `docs/design.md` | `docs/design.md` |
| `sub/../notes.txt` | `notes.txt` | `notes.txt` |

This is correct for **lock** identity (two spellings of one file must contend) and is exactly why the canonical view cannot serve as **approval** identity (ADR-063). Not a defect; a constraint on any future fix.

### 7c — Symlink containment (retained from onboarding)

Replaying the `tests/conftest.py:68` fixture state reproduces `FileExistsError` → the spurious skip at `tests/test_capabilities.py:53`. The intended boundary itself **holds**: `FilesystemReadCapability.execute("read", {"path":"escape.txt"})` raises `CapabilityError: path escapes sandbox`. Symlink **write** escape is a different matter and is covered by `write_temp_symlink` (Task 1, reproduces: `outside_after: AGENT_PAYLOAD`) and `.git` symlink by `git_dotgit_symlink` (Task 1, `outside_content_observed: true`). Both remain open on `main`.

---

## Task 8 — Approval payload swap across content / overwrite / path / verification / resource

**VERDICT: `main@77dad38` honours a **content** payload swap against an unchanged, already-approved fingerprint. `candidate@5c505a4` blocks it. `verification` is unbound on both.**

Pattern: approve a durable request, mutate one field of the persisted step, then re-run in a **fresh engine** (so the approval is durable, not an in-memory accident).

| Swapped field | Original → substituted | `main` goal | fp unchanged | executed | swap honoured? | `candidate` goal | swap honoured? |
|---|---|---|---|---|---|---|---|
| **`content`** | `APPROVED_PAYLOAD` → `SUBSTITUTED_PAYLOAD` | **completed** | True | **`SUBSTITUTED_PAYLOAD`** | **YES ❌** | **blocked** | **NO ✅** |
| `overwrite` | `False` → `True` | blocked | True | None | no ✅ | blocked | no ✅ |
| `path` | `notes.txt` → `other.txt` | blocked | True | None | no ✅ | blocked | no ✅ |
| `path` (escape) | `notes.txt` → `../escape.txt` | active | True | None | no ✅ | active | no ✅ |
| **`verification`** | `non_empty` → `non_empty{min_chars:1}` | **completed** | True | `APPROVED_PAYLOAD` | **YES ❌** | **completed** | **YES ❌** |

**Positive control:** the un-swapped run completes and writes `APPROVED_PAYLOAD` — the approval mechanism works.
**Negative control:** `path` and `path`-escape swaps are refused on both SHAs, so the blocking in those rows is real blocking, not a dead approval.

- **T8-A (`content`, `main` only):** `content` is not in `security_relevant_params`, so it never reaches `_authz_fingerprint`. An operator who approved "write `APPROVED_PAYLOAD`" gets `SUBSTITUTED_PAYLOAD` written. The candidate's `params_digest` closes this **by accident** (it hashes all params), not by designating `content` security-relevant.
- **T8-B (`verification`, BOTH SHAs):** verification policy is part of neither fingerprint on either SHA. A weakened or changed verification policy survives an approved request. The candidate does not fix this.
- **T8-C:** the fingerprint is *unchanged* in all five rows on both SHAs (`fp unchanged: True` throughout) — including the rows that were correctly blocked. Blocking there comes from the boundary/path check, **not** from fingerprint binding. Fingerprint binding alone would not have caught them.

**Confidence: HIGH** for `content` on `main` and `verification` on both.

---

## Task 9 — Provider / HTTP response limits: before or after allocation

**VERDICT: the HTTP capability bounds **before** read; the provider reads **unbounded** on `main` and is fixed on `candidate`. A pre-filled buffer cannot distinguish "bounded request" from "buffered response" — the size argument is the only trustworthy signal.**

| Layer | `main@77dad38` | `candidate@5c505a4` |
|---|---|---|
| `StdlibHttpTransport.get` | calls `resp.read(max_bytes + 1)` = **`[65]`** ✅ bounded | same ✅ |
| `HttpGetCapability` verify | `schema_keys` — accepts HTTP 500 (Task 1 `http_500`) | `http_status_ok` (200–299) ✅ |
| Provider read | `resp.read()` — **no size argument** ❌ unbounded | `resp.read(max_bytes + 1)` ✅ |
| Provider limit timing | **after** full read/allocation | **before** ✅ |

`read(size) args = [65]` proves the request is bounded. Note `bytes pulled off the stream: 5000 of 5000` — the counter is identical because my fixture pre-fills the buffer in memory; **the argument, not the counter, is the discriminating evidence.** I state this rather than overclaim the counter as a second confirmation.

Provider on `main`: `return resp.status, resp.read().decode("utf-8")` — no size argument at all, so the entire body is buffered before any limit can be checked. Candidate source comment: *"F09: the size bound used to be applied only after `resp.read()` had… At most `max_bytes + 1` bytes"* — consistent with the code.

---

## Task 10 — KEEP / CONSOLIDATE / DEFER / REMOVE / UNRESOLVED classification

No production change. No authority transfer. Each verdict names the invariant at risk.

### V1 — HTTP error-text construction → **CONSOLIDATE**
- **Scope:** the several sites that build `CapabilityError` text from raw `url`/`target` — `StdlibHttpTransport` wrapper, `HttpGetCapability` redirect and URL errors, and any `except` that re-raises with interpolation.
- **Evidence (T2):** 8/8 sinks leak on both SHAs; `clean_control` 0 leaks; 200 OK leaves error sinks clean.
- **Invariant at risk:** ADR-034 — durable diagnostics must not contain credential material.
- **Why CONSOLIDATE not REMOVE:** the messages are useful. The fix is one redaction boundary at the point text is *constructed*, not deletion of diagnostics.
- **Blocker:** three independent gate sets (#79: Fresh-03 41, Agent 18 11, Agent 22 Round-5) must pass together with a 200 OK positive control before this can be called closed.

### V2 — `plan_summary` / task snapshot persist raw `params` → **UNRESOLVED**
- **Scope:** `PlanStep.to_dict()` → `record_plan_version` → `goal_plans.plan_summary`; mirrored into `tasks.snapshot` and `checkpoints.snapshot`.
- **Evidence (T2-A):** the URL persists on the **success** path too, where every error sink is clean.
- **Why UNRESOLVED:** the two obvious answers are both unsafe and I will not pick one at S1-A. Persisting raw params is likely load-bearing for plan replay/recovery fidelity, so redacting them may break rehydration; leaving them keeps secrets in immutable lineage. **This needs Agent 3 (replay/recovery semantics) and Agent 4 (migration and row authority) before any decision.** Deleting the `params` key without that evidence would be exactly the "safe-looking, wrong-direction" removal this ledger exists to prevent.

### V3 — Multi-role approval fingerprint, lock identity and `PlanValidator` secondary roles → **DEFER**
- **Evidence (T4):** fingerprint identical across `dst` swaps on `main`, fixed only by whole-params digest on candidate; lock identity primary-only on **both**; validator accepts escaping secondary roles on both (contained by policy C4).
- **Latent, not live:** 0 of 8 shipped actions declare >1 role.
- **Invariant at risk:** ADR-061 D1 / ADR-063 — "approval must be direction- and destination-sensitive".
- **Why DEFER:** there is no live exploit to fix and no consumer to fix it for. The decision belongs to the first multi-role capability (`filesystem.move`), and ADR-063 must be accepted first. **Do not build the projection speculatively.**

### V4 — `canonical_identities` / `unresolved_roles` → **DEFER (explicitly not REMOVE)**
- **Evidence (T5):** zero production callers; deliberate seam per module docstring and ADR-061 C2 status.
- **Invariant at risk if removed:** ADR-063's prohibition on building approval identity from an unordered/deduplicated view. `canonical_identities` is the primitive that *demonstrates* why the canonical view is wrong for approvals.
- **Verdict:** keep in place, unchanged, until ADR-063 is resolved.

### V5 — `ApprovalAPIHandler.tokens` legacy bridge → **CONSOLIDATE**
- **Evidence:** `approval_api.py:90-108` translates `Handler.tokens` into a `TokenRegistry`; `cli.py:1759` sets both `Handler.tokens` and `Handler.registry`; `WebhookAPI` already uses `TokenRegistry` exclusively without `.tokens`.
- **Invariant at risk:** exactly one authentication authority.
- **Why low-risk:** the bridge is *already* a translation layer, not a second implementation — all decisions route through `api_authz`.
- **Blocker:** `tests/test_approval_api.py:72,79` and `tests/test_api_authz_unification.py:210-220` configure the legacy path; ADR-059 D15 reportedly requires `test_approval_api.py` to remain unmodified. **Confirm that constraint with Agent 8 before touching it.**

### V6 — Dual approval state (`ApprovalRequest` table vs `task.approvals` + `_legacy_authz_fingerprint`) → **DEFER**
- **Evidence:** both stores are live and cross-checked in `_approved_record_for` (`engine.py:4632-4646`); `_fingerprint_matches` accepts either new or legacy shape (`4673-4680`).
- **Invariant at risk:** one authoritative approval record.
- **Why DEFER:** T8-C shows the blocking in four of five swap cases comes from boundary checks, not fingerprint binding. Removing the legacy shape before fingerprint binding is strengthened would reduce compatibility with no security gain.

### V7 — Declaration taxonomy and the `*_declared` flags → **CONSOLIDATE**
- **Evidence (T6):** `main` rejects nothing; candidate rejects 8 malformed variants but still defaults omitted values permissively; `retry_safe_declared` / `idempotent_declared` / `side_effects_declared` have **no readers outside `registry.py`**, and omitted `retry_safe` produces 3 duplicate external effects on **both** SHAs.
- **Invariant at risk:** #79 P0 — a mutation must not be retried on the strength of a default.
- **Why CONSOLIDATE:** the candidate's flags are the right *data*; they need exactly one consumer (the retry gate). This is a small, high-value wiring change, not a redesign.

### V8 — `audit_issue18_repro.py` exit code → **DEFER to Agent 7 / Agent 10**
- **Evidence (T1-A):** exit `0` on a tree with 12 reproduced defects.
- **Why not mine:** test/CI provenance is Agent 7's domain and gate-integrity falsification is Agent 10's. Recorded, not acted on.

---

## Cross-role handoffs

| To | What they need from this ledger |
|---|---|
| **Agent 3** (runtime) | V2 needs replay/recovery semantics: is `plan_summary.params` load-bearing for rehydration? T6: the 8 `spec.retry_safe` decision sites are yours to map to attempt/attempt-correlation. |
| **Agent 4** (persistence) | V2 needs row authority and migration impact for `goal_plans.plan_summary`; T2-B userinfo in `tasks.snapshot`/`checkpoints.snapshot`. |
| **Agent 7** (tests/CI) | T1-A exit-code defect; the `tests/test_capabilities.py:53` false skip with a *proven* holding boundary (a false-skip gate still needs fixing, but not because containment is broken). |
| **Agent 8** (ADRs) | ADR-063 still `Proposed` and its premise is confirmed (0 of 8 multi-role actions). ADR-061 shipped only through C4; C5–C7 absent. ADR-059 D15 constrains V5. |
| **Agent 10** (red team) | Challenge T4's "latent not live" exposure claim hardest — it is the finding most likely to be over- or under-stated. Also T2-A (success-path persistence) and T8-B (`verification` unbound on both SHAs). |
| **Agent 2** (structure) | V4: `canonical_identities` is a deliberate seam, not orphaned code — do not list it as dead. |

---

## Summary table

| # | Task | `main@77dad38` | `candidate@5c505a4` |
|---|---|---|---|
| 1 | Nine published probes, one environment | 12/12 reproduce; 9/9 controls reject; **exit 0 despite defects** | not run (probes are main-targeted) |
| 2 | Eight sink trace | **8/8 leak**; success path still persists raw URL | **identical — not fixed** |
| 3 | Redirect boundary | off-policy target completes with off-policy body | **blocked ✅** |
| 4 | Resource roles end-to-end | fingerprint primary-only; lock primary-only; validator primary-only (**latent**) | fingerprint fixed via `params_digest`; lock/validator unchanged |
| 5 | `canonical_identities` / `unresolved_roles` | zero callers; deliberate seam | unchanged |
| 6 | Retry declarations | nothing rejected; omitted → 3 duplicate effects | malformed rejected ✅; **omitted → still 3 duplicate effects** |
| 7 | Containment | holds; dead `norm == ""` guard; canonical collapse intended | unchanged |
| 8 | Approval payload swap | **`content` swap honoured**; `verification` unbound | `content` blocked ✅; **`verification` still unbound** |
| 9 | Read bounds | HTTP bounded ✅; **provider unbounded** | both bounded ✅ |
| 10 | Classification | V1–V8 above | |

## Self-check

- **No** edits to `arion/**`, `tests/**`, `.github/**`, `pyproject.toml`, `docs/adr/**`, shared architecture documentation, schemas or frozen refs.
- `main` and candidate trees were checked out **read-only** into separate worktrees; `git status` was empty for both before and after every run, and is recorded in each probe's own attestation.
- No results pooled across SHAs or environments. No skip or xfail counted as a pass.
- Every claim carries SHA + path + symbol + probe. Where evidence did not settle a question, the item is marked **INCONCLUSIVE** (T2-B emission path) or **UNRESOLVED** (V2).
- One correction to my own onboarding (Agent 6, PR #91) is recorded in T4: the multi-role gaps are **latent**, not live.
- **No production-write authority is claimed or exercised.** No authority transferred from the previous 30-agent Agent 6. Release remains **HOLD / NOT READY**.
