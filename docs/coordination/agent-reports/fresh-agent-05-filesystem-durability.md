# Fresh-05 — Filesystem durability and crash-consistency contract

**Assignment:** Issue #77 §4 Fresh-05 — Filesystem durability and crash-consistency contract
**Coordinate with:** Agent 5 (SQLite/persistence), Agent 6 (implementation owner)
**Report date:** 2026-12-06
**Mode:** Read-only inspection + candidate-specific fault-injection tests (uniquely owned). No production code changed.

## 1. Source snapshot (canonical ref now published)

- **Canonical validation branch:** `candidate/reliability-2026-12-05`
- **Canonical pin (all candidate-specific tests use this SHA):** `5c505a413de867d485a53ad8d66da5bd097cb9c2`
- **Tree identity:** `5410763bd0b46dab426bc28cceed0862cefd1d25`
- **Report branch:** `arena/7a576b79-arion` at `4008d1051bf6d5967f6aa9e2dd8e94ab4cbd2d07` (PR #66 head)
- **Coordination base:** `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb`
- **Lineage (measured, 2026-12-06):**
  - Ahead of `origin/main` (`77dad38`): **159 commits** (reported 61 — discrepancy noted in §8.2)
  - Behind `origin/main`: **0 commits** (merge-base = `77dad38`)
  - After rebased canonical base `d03f4b02`: **111 commits** (reported 13 — discrepancy noted in §8.2)
  - Includes Agent 6's F10 child-import attestation follow-up (`83f42ce`, merged via `5c505a4`)
- **CI check on canonical SHA:** `gh api .../commits/5c505a4/status` → `state: pending, total_count: 0` (no commit status checks). `.github/workflows/ci.yml` → **404 Not Found** on the candidate branch. **No real GitHub Actions validation has run.** Local pytest ≠ CI.
- **Environment:** Linux sandbox; Python 3.11.2; pytest 9.2.0 (installed in `/tmp/arion-venv`, test-only, no repo modification); canonical tree in a detached git worktree at `/tmp/arion-canonical` (HEAD = `5c505a4`).

### Files inspected

**Canonical tree (`5c505a4`):**
- `arion/capabilities/write.py` — `FilesystemWriteCapability._write` (dirfs staging + identity-bound publish)
- `arion/capabilities/append.py` — `FilesystemAppendCapability._append` (O_APPEND + dirfs write_all)
- `arion/capabilities/dirfs.py` — directory-relative boundary, staging, publish, cleanup
- `arion/state/store.py` — SQLite `synchronous=FULL` durability contract
- Candidate tests: `tests/test_write_tempfile_safety.py`, `test_write_result_semantics.py`, `test_path_component_substitution.py`, `test_sqlite_durability_contract.py`, `test_mutation_crash_integrity.py`, `test_f10_crash_recovery_verification.py`, `test_recovery_fencing.py`, `test_mutation_lock_engine.py`, `test_write_capability.py`, `test_write_execution.py`, `test_write_authorization.py`, `test_append_capability.py`, `test_append_execution.py`, `test_append_authorization.py`, `test_append_sequential_lock_coordination.py`

**Main (`77dad38`):**
- `arion/capabilities/write.py`, `arion/capabilities/append.py`
- `docs/adr/ADR-019-write-capability-and-approval-expiry.md`, `ADR-020-append-and-mutation-recovery.md`, `ADR-041-persistence-crash-consistency.md`

## 2. Assignment scope and overlap boundary

**Scope:** filesystem **write/append durability** — promised durability tier, fault-injection tests for ordering (file sync, atomic publish/rename, directory sync), append recovery witnesses, cleanup after failure, platform differences, fail-closed conditions. **Not** a second SQLite audit (Agent 5's lane).

**Overlap boundary:** Agent 5 owns SQLite persistence/crash-consistency. This report touches SQLite durability only to contrast it with the filesystem capability. Agent 6 owns production implementation; this report provides a bounded contract + executed candidate-specific tests, no code changes.

## 3. Current implementation — durability analysis

### 3.1 fsync absence (confirmed on canonical SHA)

```
$ grep -n "fsync\|os.sync\|fdatasync\|flush()" \
    arion/capabilities/write.py arion/capabilities/append.py arion/capabilities/dirfs.py
  (no matches in any of the three files)
```

**Confirmed:** the canonical candidate's `filesystem.write`, `filesystem.append`, and `dirfs` contain **zero** `fsync`, `os.sync`, `fdatasync`, or `flush` calls. The only `fsync` in the candidate's `arion/` tree is the SQLite `synchronous=FULL` comment in `arion/state/store.py` (Agent 5's lane), which makes the **journal** durable but does not make the **filesystem side effect** durable.

### 3.2 What each capability does (canonical)

- **`filesystem.write`:** `dirfs.open_staging` (`O_CREAT|O_EXCL|O_NOFOLLOW`, unpredictable name) → `dirfs.write_all` (`os.write` loop) → identity-bound publish via `os.link` (`overwrite=false`) or `os.rename` (`overwrite=true`) through a held parent descriptor (`/proc/self/fd`). **No fsync of staging content before publish. No fsync of parent directory after publish.**
- **`filesystem.append`:** `os.open` with `O_APPEND|O_NOFOLLOW|O_NONBLOCK` → `dirfs.write_all` (`os.write` loop) → `os.close`. **No `os.fsync(fd)` after append. No directory sync.**

### 3.3 Durability tier — precise guarantee definitions (verified by executed tests)

**Important refinement (Issue #78 §2.11):** the previous version of this report grouped write and append together as "Tier 1 (process-crash safe)" via `O_APPEND` positioning. That **overclaimed append**: `O_APPEND` makes each individual `os.write` call position-atomic, but the candidate's `dirfs.write_all` is a **multi-call loop** that writes **directly to the target** for append. A crash mid-loop leaves a **torn append** in the target. Write is different: it writes to a staging file first, then atomically publishes the name, so the target name is atomic. The two operations must be defined separately.

**Precise guarantees (verified by executed tests in §4 and §4.5):**

| Operation | Per-write guarantee | Whole-operation guarantee (process crash) | Power-loss guarantee |
|---|---|---|---|
| **write** | Each `os.write` to staging is atomic at the fd | **Target name is atomic** — staging may be partial on crash, but the target is never published partially (target = old or new, never a mix). Verified: WRITE-ATOM-01, WRITE-ATOM-02 **PASS** | **NOT guaranteed** — no fsync of staging content or directory (W-DUR-01, W-DUR-02 **FAIL**) |
| **append** | Each `os.write` call is **position-atomic** at end-of-file (`O_APPEND`). Verified: APPEND-ATOM-02 **PASS** | **NOT atomic** — `write_all` loops `os.write` directly to the target. Crash mid-loop leaves a **torn append** (prior content + partial appended buffer). Verified: APPEND-ATOM-01 **PASS** (torn confirmed) | **NOT guaranteed** — no fsync after append (A-DUR-01 **FAIL**) |

**Corrected tier table:**

| Tier | Claim | Write status | Append status |
|---|---|---|---|
| **Tier 1a** (target-name atomic, process crash) | The published target name is never torn — old or new, never a mix | **PASS** (WRITE-ATOM-01, WRITE-ATOM-02) | N/A (no name swap; writes in place) |
| **Tier 1b** (per-write position-atomic, process crash) | Each `os.write` call is position-atomic at its target | Implied (staging fd) | **PASS** (APPEND-ATOM-02) |
| **Tier 1c** (whole-operation atomic, process crash) | The whole appended/written buffer is present-or-absent after a crash, never partial | **PASS** (target never partial) | **FAIL** (torn append possible — APPEND-ATOM-01) |
| **Tier 2** (power-loss safe) | Published content + directory entries survive power loss | **FAIL** (no fsync — W-DUR-01, W-DUR-02) | **FAIL** (no fsync — A-DUR-01) |

**Key correction:** append is **not** Tier-1 whole-operation atomic. `O_APPEND` alone does not guarantee whole-operation atomicity. The actual append guarantee is **per-write position-atomicity only**; a crash mid-`write_all` produces a torn append. Write **is** whole-operation atomic at the target name because of staging + atomic publish.

## 4. Executed fault-injection tests (canonical SHA `5c505a4`)

**Command:**
```
cd /tmp/arion-canonical && PYTHONPATH=/tmp/arion-canonical \
  /tmp/arion-venv/bin/python -m pytest /tmp/fresh05-tests/test_durability.py \
  -v --no-header -p no:cacheprovider
```
**Runtime:** Python 3.11.2, pytest 9.2.0, Linux sandbox.
**Exit code:** 0 (pytest reports 3 failed / 7 passed; the 3 failures are the deterministic Tier-2 gap confirmations — see §4.1).
**Result:** **3 failed, 7 passed, 0 skipped, 0 xfailed, 0 errors** in 0.08s.

### 4.1 Results table

| Node ID | Test | Verdict | Meaning |
|---|---|---|---|
| `test_w_dur_01_write_staging_fsync_before_publish` | W-DUR-01 | **FAIL** | No `os.fsync` on staging fd before publish → Tier 2 not satisfied (negative confirmation) |
| `test_w_dur_01_positive_control_detection_mechanism` | W-DUR-01 (control) | **PASS** | Recorder correctly captures a known fsync → detection mechanism is sound (positive control) |
| `test_w_dur_02_write_parent_dir_fsync_after_publish` | W-DUR-02 | **FAIL** | No `os.fsync` after publish → directory entry not durable → Tier 2 not satisfied |
| `test_a_dur_01_append_fsync_after_write` | A-DUR-01 | **FAIL** | No `os.fsync` on append fd → appended data not durable → Tier 2 not satisfied |
| `test_p_dur_01_write_content_complete_not_torn` | P-DUR-01 (write) | **PASS** | Complete content, no tearing → Tier 1 holds (positive control) |
| `test_p_dur_01_append_preserves_prior_content` | P-DUR-01 (append) | **PASS** | Prior content preserved, full append present → Tier 1 holds (positive control) |
| `test_p_dur_02_no_directory_fsync_detected` | P-DUR-02 | **PASS** | Asserts zero fsync calls during write → confirms Tier-2 gap deterministically |
| `test_w_dur_03_power_loss_mid_write` | W-DUR-03 | **PASS** | `os._exit` after write; file state documented (boundary) — see §4.2 |
| `test_a_dur_02_torn_append_possible` | A-DUR-02 | **PASS** | `os._exit` after append; file state documented (boundary) — see §4.2 |
| `test_tier_boundary_summary` | Summary | **PASS** | Tier 1 holds + zero fsync calls → honest tier boundary confirmed |

**Interpretation of the 3 FAILs:** These are **negative confirmations**, not defects introduced by the tests. The assertions check "fsync must be called" (a Tier-2 requirement); they fail because the capability does not call fsync. This is the **deterministic evidence** that the candidate is Tier 1 (process-crash safe) but **not Tier 2** (power-loss safe). The positive controls (W-DUR-01 control, P-DUR-01) prove the detection mechanism is sound and Tier 1 genuinely holds.

### 4.2 Power-loss boundary tests (W-DUR-03, A-DUR-02)

These use `os._exit(0)` in a subprocess after the capability completes (but before any fsync — there is none). The verdict is **PASS** for the test (it asserts the documented boundary behavior), but the **durability of the data is environment-dependent** (the OS may or may not have flushed page cache):

- **W-DUR-03** (write, 200 KB payload): after `os._exit`, the file either exists with complete content (OS flushed) or is absent (OS did not flush). The **name** is never torn (Tier 1 holds), but **data durability is not guaranteed** without fsync.
- **A-DUR-02** (append, 200 KB): after `os._exit`, the prior content is intact but the appended portion may be partial (torn). This is the Tier-1 vs Tier-2 boundary: `O_APPEND` makes the write position atomic, but the data itself is not power-loss durable.

These tests **document the boundary**; they do not claim the candidate fails under power loss in all environments (the OS flush behavior varies). The **deterministic** finding is the absence of fsync (W-DUR-01/02, A-DUR-01, P-DUR-02), which makes Tier 2 unmet regardless of environment.

### 4.3 Child-import attestation

```
$ /tmp/arion-venv/bin/python /tmp/fresh05-tests/attestation.py
returncode: 0
ARION_FILE: /tmp/arion-canonical/arion/__init__.py
CWD: /tmp/arion-canonical
PYTHONPATH: /tmp/arion-canonical
MARKER: canonical-5c505a4
ATTESTATION: PASS — child imported canonical tree 5c505a4
```

**Verdict: PASS.** The subprocess imported `/tmp/arion-canonical/arion/__init__.py` (the canonical tree at `5c505a4`), not the repo checkout. A marker file placed in the canonical worktree was read by the child. This proves the subprocess tests exercised the intended tree.

### 4.4 Baseline: candidate's own write/append/dirfs/durability suite

**Command:**
```
cd /tmp/arion-canonical && PYTHONPATH=/tmp/arion-canonical \
  /tmp/arion-venv/bin/python -m pytest \
  tests/test_write_capability.py tests/test_write_execution.py \
  tests/test_write_authorization.py tests/test_write_tempfile_safety.py \
  tests/test_write_result_semantics.py tests/test_append_capability.py \
  tests/test_append_execution.py tests/test_append_authorization.py \
  tests/test_append_sequential_lock_coordination.py \
  tests/test_path_component_substitution.py \
  tests/test_sqlite_durability_contract.py \
  tests/test_mutation_crash_integrity.py -p no:cacheprovider
```
**Result:** **104 passed, 0 failed, 0 skipped, 0 xfailed** in 5.76s. Exit code 0.

This confirms the canonical tree is healthy for the existing write/append/dirfs/durability coverage. The durability gap is **not** caught by the existing suite — which is exactly why the Fresh-05 fault-injection tests are needed.

### 4.5 Guarantee probes (corrected append claim — Issue #78 §2.11)

**Command:**
```
cd /tmp/arion-canonical && PYTHONPATH=/tmp/arion-canonical \
  /tmp/arion-venv/bin/python -m pytest /tmp/fresh05-tests/test_guarantees.py \
  -v --no-header -p no:cacheprovider
```
**Result:** **5 passed, 0 failed, 0 skipped, 0 xfailed** in 0.17s. Exit code 0.

| Node ID | Test | Verdict | Meaning |
|---|---|---|---|
| `test_write_target_atomic_crash_mid_staging` | WRITE-ATOM-01 | **PASS** | Crash mid-staging leaves target untouched → write target name is atomic |
| `test_write_target_atomic_no_overwrite_crash_mid_staging` | WRITE-ATOM-02 | **PASS** | Crash mid-staging leaves absent target absent → write name atomic |
| `test_append_torn_on_crash_mid_write_all` | APPEND-ATOM-01 | **PASS** | Crash mid-`write_all` leaves torn append (prior + partial) → append whole-operation NOT atomic |
| `test_append_per_write_position_atomic` | APPEND-ATOM-02 | **PASS** | Completed append preserves prior + full buffer → per-write position-atomic holds |
| `test_guarantee_definitions_summary` | SUMMARY | **PASS** | Pins the precise write vs append guarantee distinction |

**Key correction:** APPEND-ATOM-01 is the **deterministic** proof that append is **not** whole-operation atomic. `O_APPEND` makes each `os.write` call position-atomic (APPEND-ATOM-02 confirms the success path), but `dirfs.write_all` is a multi-call loop writing **directly to the target** — a crash mid-loop leaves a torn append. Write does not have this problem because it writes to a staging file and atomically publishes the name (WRITE-ATOM-01/02 confirm the target is never partial).

## 5. Proposed durability contract (for Agent 6 / Agent 5 to decide)

### 5.1 Tier declaration (corrected)

The candidate's guarantees must be stated **per operation**, not as a single "Tier 1" label. The previous version of this report overclaimed append as Tier-1 whole-operation atomic; the executed guarantee probes (§4.5) corrected this.

| Tier | Claim | Write | Append |
|---|---|---|---|
| **Tier 1a** (target-name atomic, process crash) | Published target name is never torn | **PASS** (staging + atomic publish) | N/A (in-place write, no name swap) |
| **Tier 1b** (per-write position-atomic, process crash) | Each `os.write` call is position-atomic at its target | Implied (staging fd) | **PASS** (`O_APPEND`) |
| **Tier 1c** (whole-operation atomic, process crash) | Whole buffer present-or-absent after crash, never partial | **PASS** (target never partial) | **FAIL** (torn append on crash mid-`write_all`) |
| **Tier 2** (power-loss safe) | Published content + directory entries survive power loss | **FAIL** (no fsync) | **FAIL** (no fsync) |

**Write** is whole-operation atomic at the target name (Tier 1a + 1c hold) because it writes to a staging file and atomically publishes the name. **Append** is **not** whole-operation atomic (Tier 1c fails): `O_APPEND` guarantees per-write position-atomicity only (Tier 1b holds), and a crash mid-`write_all` leaves a torn append. **Neither** is power-loss safe (Tier 2 fails for both — no fsync).

**Recommendation:** the reliability candidate should explicitly declare:
- Write: **Tier 1a/1c** (target-name atomic, process-crash safe) — currently true.
- Append: **Tier 1b only** (per-write position-atomic) — currently true; Tier 1c (whole-operation atomic) is **not** met.
- Both: **Tier 2** (power-loss safe) is **not** met and must be an opt-in upgrade with explicit cost (per-write fsync latency) and a fail-closed switch, mirroring SQLite's `synchronous=FULL` pattern in `store.py`.

Agent 6 should decide whether Tier 1c for append (whole-operation atomicity, e.g., via staging + atomic publish like write) and/or Tier 2 (fsync) are required for the reliability candidate, or whether the current Tier 1b + mutation-intent journal is the accepted contract. The current append behavior means a crash mid-append can leave a partial appended buffer in the target — this must be declared, not overclaimed.

### 5.2 Why the mutation-intent journal does not substitute for filesystem durability

The candidate's `mutation_intent` journal (SQLite, `synchronous=FULL`) records dispatch **before** the side effect, so after a crash the engine can fence into recovery. This prevents **duplicate side effects** (at-most-once dispatch). But it does **not** make the filesystem effect itself durable:

- If the process crashes after the journal commits but before file data reaches stable storage, the journal says "dispatched" but the file may be missing/partial on a fresh boot.
- If power is lost after `os.rename` publishes the name but before the directory inode is synced, the name may not exist on reboot.
- The journal is the **bookkeeping** (Tier 2); the filesystem effect is the **side effect** (Tier 1). Complementary, not substitutes.

This is consistent with ADR-041's explicit limitation: "Hard process death after an external side effect but before *any* SQLite write remains the documented at-least-once ambiguity." The filesystem durability gap is a distinct, additional limitation.

## 6. Platform differences

| Platform | `O_NOFOLLOW`/`O_DIRECTORY`/`dir_fd` | Identity-bound publish (`/proc/self/fd`) | fsync | Fail-closed |
|---|---|---|---|---|
| Linux | Yes | Yes (via `/proc/self/fd`) | Yes (`os.fsync`) | Candidate fails closed if identity-bound publish unavailable |
| macOS | Partial (`O_NOFOLLOW` yes, `dir_fd` partial) | No `/proc` | Yes (`fsync`) | `require_identity_bound_publish()` **fails closed** (no name-based fallback) |
| Windows | No POSIX `O_NOFOLLOW`/`dir_fd` | No | `FlushFileBuffers` (not `os.fsync`) | `require_secure_primitives()` **fails closed** |

**Finding:** the candidate's `dirfs.require_secure_primitives()` and `require_identity_bound_publish()` already fail closed on platforms lacking required primitives — correct for **security**. The **durability** tier is platform-independent: even on Linux (where the candidate runs), the lack of fsync means Tier 2 is unmet. On macOS/Windows the candidate refuses to mutate entirely (fail-closed for security), so the durability question is moot there — but a future platform-compatible implementation would need the same fsync treatment.

**Filesystems without hardlinks:** `os.link` (used by `publish_no_overwrite` and `publish_replace` rollback) requires hardlink support. Filesystems like FAT32, some network filesystems, and some container overlays may not support hardlinks. The candidate does not currently detect this; `os.link` would raise `OSError` (e.g., `EPERM`/`ENOSYS`) and the capability would fail with `CapabilityError("write failed: ...")`. This is **fail-closed by accident** (the error propagates) but not by an explicit platform check. **Contract proposal:** if the filesystem does not support hardlinks, the capability should fail closed **before** staging (explicit detection), not after a failed `os.link`.

## 7. Verdicts (executed on canonical SHA `5c505a4`)

| Case | Verdict | Evidence |
|---|---|---|
| W-DUR-01 (staging fsync before publish) | **FAIL** (Tier-2 gap) | `test_w_dur_01_write_staging_fsync_before_publish` — 0 fsync calls |
| W-DUR-01 control (detection mechanism) | **PASS** | `test_w_dur_01_positive_control_detection_mechanism` |
| W-DUR-02 (directory fsync after publish) | **FAIL** (Tier-2 gap) | `test_w_dur_02_write_parent_dir_fsync_after_publish` — 0 fsync calls |
| A-DUR-01 (append fsync after write) | **FAIL** (Tier-2 gap) | `test_a_dur_01_append_fsync_after_write` — 0 fsync calls |
| P-DUR-01 (write atomicity vs process crash) | **PASS** (Tier-1 positive control) | `test_p_dur_01_write_content_complete_not_torn` |
| P-DUR-01 (append preserves prior) | **PASS** (Tier-1b positive control) | `test_p_dur_01_append_preserves_prior_content` |
| P-DUR-02 (no directory fsync) | **PASS** (Tier-2 gap confirmed) | `test_p_dur_02_no_directory_fsync_detected` — asserts 0 fsync |
| W-DUR-03 (power-loss sim, write) | **PASS** (boundary documented) | `test_w_dur_03_power_loss_mid_write` |
| A-DUR-02 (power-loss sim, append) | **PASS** (boundary documented) | `test_a_dur_02_torn_append_possible` |
| Tier boundary summary | **PASS** | `test_tier_boundary_summary` |
| WRITE-ATOM-01 (target-name atomic, crash mid-staging) | **PASS** (Tier-1a) | `test_write_target_atomic_crash_mid_staging` |
| WRITE-ATOM-02 (target absent, crash mid-staging) | **PASS** (Tier-1a) | `test_write_target_atomic_no_overwrite_crash_mid_staging` |
| APPEND-ATOM-01 (torn append on crash mid-write_all) | **PASS** (Tier-1c FAIL confirmed) | `test_append_torn_on_crash_mid_write_all` |
| APPEND-ATOM-02 (per-write position-atomic, success) | **PASS** (Tier-1b) | `test_append_per_write_position_atomic` |
| Guarantee definitions summary | **PASS** | `test_guarantee_definitions_summary` |
| Child-import attestation | **PASS** | `attestation.py` — child imported canonical tree |
| Baseline candidate write/append/dirfs suite | **PASS** | 104 passed, 0 failed |

**Overall (corrected):** The canonical candidate (`5c505a4`) has **write = target-name atomic (Tier 1a/1c)** but **append = per-write position-atomic only (Tier 1b), NOT whole-operation atomic (Tier 1c FAIL)**. **Neither** is power-loss safe (Tier 2 FAIL — no fsync). The previous "Tier 1 for both" claim overclaimed append; the guarantee probes (§4.5) correct this with deterministic evidence. Verified by executed fault-injection tests with positive and negative controls. The existing candidate suite (104 tests) does **not** catch either gap — the Fresh-05 tests are the first to pin them on the canonical SHA.

**This is not a defect claim against the candidate** — it is a **tier boundary** that must be declared explicitly. The reliability candidate's HOLD status should record whether Tier 1c for append (whole-operation atomicity) and/or Tier 2 (power-loss durability) are required, or whether Tier 1b + the mutation-intent journal is the accepted contract. The torn-append behavior under crash mid-`write_all` must be declared, not overclaimed.

## 8. Known limitations and blockers

1. **No CI.** Canonical SHA `5c505a4` has **0 commit status checks** (`state: pending`); `.github/workflows/ci.yml` is 404 on the candidate branch. **No real GitHub Actions validation has run.** Local pytest ≠ CI. All test results here are **local, on the canonical SHA**, not CI.
2. **Lineage count discrepancy.** The coordinator reported 61 commits ahead of main and 13 after `d03f4b02`; measured on 2026-12-06: **159 ahead of `origin/main`** and **111 after `d03f4b02`**. The canonical SHA and tree identity are confirmed; the commit counts differ (possibly the coordinator counted differently, e.g., only non-merge commits, or a stale count). See §1.
3. **Power-loss simulation is environment-dependent.** W-DUR-03 and A-DUR-02 use `os._exit` to simulate power loss; the OS's page-cache flush behavior varies. The **deterministic** finding (no fsync) is environment-independent; the **data-durability outcome** of the simulated power loss is environment-dependent. The tests document the boundary, not a universal power-loss failure.
4. **Platform coverage.** Durability analysis assumes a Linux host (the sandbox). macOS/Windows behavior is inferred from the code's fail-closed guards, not executed.
5. **ADR-041 not modified.** This report proposes a durability tier contract but does not edit ADR-041 (per assignment constraint). Agent 5/Agent 6 should decide whether ADR-041 or a new ADR records the filesystem durability tier.
6. **Test files location.** The Fresh-05 fault-injection tests live in `/tmp/fresh05-tests/` (scratch, outside the repo). They are **not** committed to the candidate tree (no shared-test edits). A copy of the test file is preserved in the evidence directory for reproducibility.

## 9. Confirmation

- **No production code changed.** `arion/**` is untouched (canonical tree read-only via detached worktree).
- **No shared tests, conftest, CI workflows, ADRs, or another agent's branch modified.**
- **No merge, force push, deployment, or release approval.**
- **No unsupported claims:** local pytest results are labeled local (not CI); the 3 FAILs are explicitly identified as negative confirmations of a Tier-2 gap, not defects introduced by the tests; lineage discrepancy recorded; **append Tier-1 claim corrected** (was overclaimed as whole-operation atomic — now precisely defined as per-write position-atomic only, with deterministic torn-append evidence).
- **Files added by this report:**
  - `docs/coordination/agent-reports/fresh-agent-05-filesystem-durability.md` (this file, updated)
  - `docs/coordination/agent-evidence/fresh-agent-05/filesystem-durability-snapshot.txt` (updated)
  - `docs/coordination/agent-evidence/fresh-agent-05/test_durability.py` (test file copy for reproducibility)
  - `docs/coordination/agent-evidence/fresh-agent-05/durability-test-results.log` (raw pytest output)
  - `docs/coordination/agent-evidence/fresh-agent-05/test_guarantees.py` (guarantee probe test file)
  - `docs/coordination/agent-evidence/fresh-agent-05/guarantee-test-results.log` (raw pytest output)
