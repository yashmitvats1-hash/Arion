# Fresh-05 — Filesystem durability and crash-consistency contract

**Assignment:** Issue #77 §4 Fresh-05 — Filesystem durability and crash-consistency contract
**Coordinate with:** Agent 5 (SQLite/persistence), Agent 6 (implementation owner)
**Report date:** 2026-12-06
**Mode:** Read-only inspection + bounded contract/test proposal. No production code changed.

## 1. Source snapshot (live refs re-fetched per Issue #77 rule 5)

- **Report branch:** `arena/7a576b79-arion` at `31a9ce84c9e344df73df331a51e7fcb5add1c09d` (PR #66 head)
- **Onboarding report commit (unchanged):** `8c487fa9e59b28b77d142106dd44d274aaada63e`
- **Coordination base:** `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` (`coordination/30-agent-work-orders-2026-12-05`)
- **Candidate lineage inspected (non-canonical, interim):** PR #62 head `5c505a413de867d485a53ad8d66da5bd097cb9c2` on `arena/59278080-arion`
  - canonical base: `d03f4b02d8dc68efe589f5f86d23d4f84091a235`
  - tested source: `c850715082d3618c7617669718ac785f4dec2401`
  - candidate tip (Agent 21): `e0905fdc2b150a281cc38bd8b23dd1671e330061`
- **Candidate branch check:** NO `candidate/reliability-2026-12-05`, `canonical*`, or `integration*` branch exists on the remote (verified `gh api .../branches` filtered). **Agent 1 has not yet published a canonical remote branch + immutable SHA.** Per Issue #77 §5, candidate-specific validation remains BLOCKED on the canonical ref; this report delivers the read-only specification portion now.
- **CI:** `gh run list` empty; `actions/runs total_count 0`; `.github/workflows` 404. No Actions evidence.
- **Environment:** Linux sandbox; read-only `git show`/`grep`/`sed` against the candidate tree; no pytest run by this report.

### Files inspected

**Main (`77dad38`):**
- `arion/capabilities/write.py` — `FilesystemWriteCapability._write` (temp-file + `tmp.replace`)
- `arion/capabilities/append.py` — `FilesystemAppendCapability._append` (open `"ab"` + `flush()`)
- `docs/adr/ADR-019-write-capability-and-approval-expiry.md`
- `docs/adr/ADR-020-append-and-mutation-recovery.md`
- `docs/adr/ADR-041-persistence-crash-consistency.md`

**Candidate lineage (`origin/arena/59278080-arion`, PR #62):**
- `arion/capabilities/write.py` (126 lines changed vs main)
- `arion/capabilities/append.py` (75 lines changed vs main)
- `arion/capabilities/dirfs.py` (new module — directory-relative boundary)
- `arion/state/store.py` (`synchronous=FULL` SQLite durability contract)
- Candidate tests: `tests/test_write_tempfile_safety.py`, `tests/test_write_result_semantics.py`, `tests/test_path_component_substitution.py`, `tests/test_sqlite_durability_contract.py`, `tests/test_mutation_crash_integrity.py`, `tests/test_f10_crash_recovery_verification.py`, `tests/test_recovery_fencing.py`, `tests/test_mutation_lock_engine.py`

## 2. Assignment scope and overlap boundary

**Scope (explicitly):** filesystem **write/append durability** — the promised durability tier, fault-injection tests for ordering, atomic publish/rename, directory sync, append recovery witnesses, cleanup after failure, platform differences, and fail-closed conditions. **Not** a second SQLite audit (that is Agent 5's lane).

**Overlap boundary:** Agent 5 owns SQLite persistence/crash-consistency (ADR-041 transaction map, mutation-intent journal, recovery registry). This report touches the SQLite durability contract only to draw the contrast between SQLite's power-loss durability (`synchronous=FULL`) and the filesystem capability's durability (which has none). Agent 6 owns production implementation; this report provides a bounded contract and test proposal only, no code changes.

## 3. Current implementation — write/append durability analysis

### 3.1 Main (`77dad38`) — durability tier: process-crash safe, NOT power-loss safe

**`filesystem.write` (main):** writes to a temp file `.<name>.arion-write-tmp`, then `tmp.replace(target)` (atomic rename). Returns `size` for verification. **No `fsync` of the temp file content before rename. No `fsync` of the parent directory after rename.** POSIX guarantees `rename` is atomic against *process crashes* (the name swap is one metadata operation), but after a **power loss** the renamed file's data may not be durable: the inode may exist with the name but its data blocks may not have reached stable storage. The file is process-crash safe (the name is correct), but **not power-loss safe**.

**`filesystem.append` (main):** opens with `"ab"`, writes, then `fh.flush()`. `flush()` flushes Python's user-space buffer to the OS — it is **not** `fsync`. No `os.fsync(fh.fileno())`. After a power loss, appended data may be lost or partially present (torn append). **Not power-loss safe.**

### 3.2 Candidate (`origin/arena/59278080-arion`) — hardened security, same durability tier

The candidate (PR #62 lineage) substantially rewrites both capabilities for **security** (F05/F06 issue #23 TOCTOU and staging-substitution hardening) but does **not** change the **durability** tier:

- **`filesystem.write` (candidate):** uses `dirfs.open_staging` (`O_CREAT|O_EXCL|O_NOFOLLOW` under an unpredictable name), `dirfs.write_all` (`os.write` loop), then identity-bound publish via `os.link` (`overwrite=false`) or `os.rename` (`overwrite=true`) through a held parent descriptor (`/proc/self/fd` identity-bound). **No `fsync` of the staging file content before publish. No `fsync` of the parent directory after publish.** `dirfs.write_all` is a pure `os.write` loop — no flush/sync.
- **`filesystem.append` (candidate):** `os.open` with `O_APPEND|O_NOFOLLOW|O_NONBLOCK`, `dirfs.write_all` (`os.write` loop). **No `os.fsync(fd)` after `write_all`.** No directory sync.
- **`dirfs.py`:** contains **no `fsync`, `os.sync`, `fdatasync`, or `flush`** calls anywhere. The module docstring describes atomic publish (`os.link`/`os.rename`) and identity-gated cleanup, but says nothing about data durability after power loss.

**Confirmed by grep:** `grep -n "fsync\|os.sync\|fdatasync\|flush" arion/capabilities/write.py arion/capabilities/append.py arion/capabilities/dirfs.py` (candidate tree) → **zero matches** in write.py and dirfs.py; the only match is `fh.flush()` in main's append.py (Python buffer flush, not fsync), which the candidate replaced with `os.write` (no flush at all).

**The only `fsync` in the candidate's `arion/` tree is in `arion/state/store.py`:** SQLite `synchronous=FULL` for the mutation-intent journal and recovery registry. That covers **SQLite power-loss durability** (Agent 5's lane), **not** the filesystem capability's own data.

### 3.3 Contrast: SQLite vs filesystem durability

| Dimension | SQLite (`store.py`) | `filesystem.write` (candidate) | `filesystem.append` (candidate) |
|---|---|---|---|
| Process-crash safe | Yes (WAL replay) | Yes (atomic `os.link`/`os.rename`) | Yes (O_APPEND positions at end; name intact) |
| Power-loss safe | **Yes** — `synchronous=FULL` fsyncs WAL tail per commit; fail-closed if not FULL | **No** — no fsync of content before publish; no fsync of directory after publish | **No** — no fsync of appended data |
| Torn-write protection | Yes (transaction atomicity) | Partial: atomic name swap, but data blocks may not be durable | Partial: append may be partially present after power loss |
| Directory-entry durability | N/A (DB file) | **Not synced** — `os.rename`/`os.link` updates the directory but the directory inode is not fsync'd | **Not synced** |
| Fail-closed on unavailable durability | **Yes** — raises `RuntimeError` if `synchronous != FULL` | **No** — no durability check at all | **No** — no durability check |

### 3.4 What the current tests actually cover

The candidate's existing test suite covers **security** (F05/F06 TOCTOU, staging substitution, symlink escapes, concurrent-creator races) and **crash recovery** (F10 mutation-intent journal, recovery fencing, exactly-once dispatch) — but **not filesystem power-loss durability**:

- `tests/test_write_tempfile_safety.py` — planted staging entries, symlinks, orphan debris (security).
- `tests/test_path_component_substitution.py` — dirfs boundary, O_NOFOLLOW component walks (security).
- `tests/test_write_result_semantics.py` — canonical_path reporting (security/reporting).
- `tests/test_mutation_crash_integrity.py` — mutation-intent journal ordering, hard-crash windows, recovery fencing (crash recovery, SQLite-backed).
- `tests/test_f10_crash_recovery_verification.py` — W0–W9 crash windows, journal enumeration, settlement (crash recovery).
- `tests/test_sqlite_durability_contract.py` — SQLite `synchronous=FULL` measured, fail-closed guard (Agent 5's lane).
- `tests/test_recovery_fencing.py`, `tests/test_mutation_lock_engine.py` — recovery/fencing with `fsync` injected as a *failure injection* ("fsync failed after write"), not as a durability guarantee test.

**No test** in the candidate tree injects a power-loss (e.g., `os._exit` mid-write, or a simulated disk that loses unsynced data) and asserts the filesystem capability's data is durable or not.

## 4. Promised durability tier — proposed contract

### 4.1 Tier definition

The current implementation honestly provides **process-crash safe** filesystem writes/appends:

- **Process-crash safe:** if the Arion process dies (SIGKILL, exception, OOM) at any point, after restart either the write/append did not happen or it happened completely (atomic name swap for write; O_APPEND atomic positioning for append). No torn state visible through the file API.
- **Not power-loss safe:** if the host loses power, the OS may lose unsynced data blocks and directory-entry updates. A file that appears (by name) may contain partial/stale data; an append may be partially present; a published name may point to an inode whose data was not flushed.

**Proposed contract (for Agent 6 / Agent 5 to decide):** declare the filesystem capability tier explicitly.

| Tier | Claim | How to achieve | Current status |
|---|---|---|---|
| **Tier 1 (process-crash safe)** | File name and content are consistent after process death | `os.link`/`os.rename` atomic publish; O_APPEND positioning | **Implemented** (candidate) |
| **Tier 2 (power-loss safe)** | Published file content and directory entries survive power loss | `fsync` staging file before publish; `fsync` parent directory after publish (write); `fsync` file after append | **Not implemented** — no fsync anywhere in write/append/dirfs |

**Recommendation:** the current candidate should be explicitly documented as **Tier 1** for filesystem writes/appends. Tier 2 should be a deliberate, opt-in upgrade with explicit cost (per-write fsync latency) and a fail-closed switch, mirroring SQLite's `synchronous=FULL` pattern. Agent 6 should decide whether Tier 2 is required for the reliability candidate or whether Tier 1 + the mutation-intent journal (which IS Tier 2 for dispatch bookkeeping) is sufficient.

### 4.2 Why the mutation-intent journal does not substitute for filesystem durability

The candidate's `mutation_intent` journal (in SQLite, `synchronous=FULL`) records dispatch **before** the side effect, so after a crash the engine can determine whether a mutation was in doubt and fence into recovery. This prevents **duplicate side effects** (at-most-once dispatch). But it does **not** make the filesystem effect itself durable:

- If the process crashes after the journal is committed but before the file write's data reaches stable storage, the journal says "dispatched" but the file may be missing or partial on a fresh boot.
- If power is lost after `os.rename` publishes the name but before the directory inode is synced, the name may not exist on reboot.
- The journal is the **bookkeeping**; the filesystem effect is the **side effect**. One is Tier 2 (SQLite), the other is Tier 1 (filesystem). They are complementary, not substitutes.

This is consistent with ADR-041's explicit limitation: "Hard process death after an external side effect but before *any* SQLite write remains the documented at-least-once ambiguity." The filesystem durability gap is a distinct, additional limitation: even after a complete SQLite write, the filesystem side effect may not be power-loss durable.

## 5. Fault-injection test proposal

All proposed tests are **specifications for Agent 6 / Agent 5 to implement or reject**. They are not implemented here (read-only lane). Each pins the exact SHA, command, and expected verdict.

### 5.1 Write ordering — fsync before publish (Tier 2 precondition)

**Case W-DUR-01 — staging content fsync before publish:**
- **Inject:** monkeypatch `os.write` (or `dirfs.write_all`) to record the fd; after `write_all` returns, assert the fd was `fsync`'d before `publish_replace`/`publish_no_overwrite` is called.
- **Expected (current candidate):** **FAIL** — `write_all` does not fsync; publish proceeds immediately. Verdict: `FAIL` (Tier 2 not satisfied).
- **Positive control:** a capability variant that adds `os.fsync(fd)` after `write_all` → test passes.
- **Negative control:** a capability variant that omits fsync → test fails.

**Case W-DUR-02 — parent directory fsync after publish:**
- **Inject:** after `publish_replace`/`publish_no_overwrite` returns, assert the parent directory fd (`parent_fd`) was `fsync`'d.
- **Expected (current candidate):** **FAIL** — no directory fsync. Verdict: `FAIL`.
- **Rationale:** even if the file data is fsync'd, the directory entry (the name→inode mapping) must be synced for the name to exist after power loss.

**Case W-DUR-03 — power-loss simulation via `os._exit` mid-write:**
- **Inject:** a subprocess child writes a large file (`filesystem.write`) and calls `os._exit(0)` immediately after `dirfs.write_all` but before publish (or after publish but before any fsync).
- **Expected:** on restart, the file either does not exist (name not published) or exists with complete content (if fsync were used). Currently: the name may exist with **partial/empty content** after a simulated power loss (because the OS may flush lazily). Verdict: `INCONCLUSIVE` without fsync; the test demonstrates the Tier 1 vs Tier 2 boundary.
- **Positive control:** with a fsync-enabled capability, the file is either absent or complete.

### 5.2 Append recovery witnesses

**Case A-DUR-01 — appended data fsync after write:**
- **Inject:** record the fd from `os.open` in append; after `dirfs.write_all`, assert `os.fsync(fd)` was called before `os.close(fd)`.
- **Expected (current candidate):** **FAIL** — no fsync. Verdict: `FAIL`.
- **Rationale:** O_APPEND makes the write position atomic, but the data itself is not durable without fsync.

**Case A-DUR-02 — torn-append detection after power loss:**
- **Inject:** a subprocess appends a multi-block buffer and `os._exit` mid-write; on restart, read the file and assert either the prior content is intact (append did not happen) or the full appended buffer is present (append completed). A partial buffer means the tier is not power-loss safe.
- **Expected (current candidate):** **INCONCLUSIVE/FAIL** — partial append possible. Demonstrates Tier 1 boundary.

### 5.3 Atomic publish/rename ordering

**Case P-DUR-01 — publish is atomic against process crash (Tier 1 guarantee):**
- **Inject:** a subprocess calls `publish_replace` and is killed (SIGKILL) at every possible boundary (before trash rename, after trash rename, after link, after trash unlink).
- **Expected:** on restart, the leaf name is either the **old** content (before publish) or the **new** content (after publish) — never a mix, never a dangling name. This is the existing Tier 1 guarantee; it should **PASS** on the candidate.
- **Note:** this tests process-crash atomicity, which the candidate already provides via `os.rename`/`os.link`. It is a **positive control** confirming Tier 1 holds.

**Case P-DUR-02 — directory-entry durability after power loss (Tier 2 gap):**
- **Inject:** after a successful `publish_replace`, simulate power loss before the directory is fsync'd (no fsync exists, so this is the default). On restart, the leaf name may be missing.
- **Expected (current candidate):** **FAIL** (Tier 2 not satisfied). Demonstrates that atomic publish is process-crash safe but not power-loss safe for the name.

### 5.4 Cleanup after failure

**Case C-DUR-01 — staging cleanup after publish failure:**
- **Inject:** make `publish_replace` fail (e.g., concurrent creator) after staging; assert `cleanup_staging` removes the staging file (identity-gated) and the leaf is untouched.
- **Expected:** **PASS** on candidate — `unlink_if_identity` handles this. Existing coverage in `test_write_tempfile_safety.py`.
- **Note:** this is a security/cleanup test, already covered; no new durability gap here.

**Case C-DUR-02 — crash-orphaned staging file:**
- **Inject:** kill the process after staging creation but before publish; restart and write again to the same target.
- **Expected:** **PASS** on candidate — unpredictable staging names mean the orphan never blocks a later write. Existing coverage in `test_write_tempfile_safety.py`.

### 5.5 Platform differences

| Platform | `O_NOFOLLOW`/`O_DIRECTORY`/`dir_fd` | Identity-bound publish (`/proc/self/fd`) | fsync available | Fail-closed |
|---|---|---|---|---|
| Linux | Yes | Yes (via `/proc/self/fd`) | Yes (`os.fsync`, `os.sync`) | Current candidate fails closed if identity-bound publish unavailable |
| macOS | Partial (`O_NOFOLLOW` yes, `dir_fd` partial) | No `/proc` | Yes (`fsync`) | Candidate `require_identity_bound_publish()` **fails closed** (no name-based fallback) |
| Windows | No POSIX `O_NOFOLLOW`/`dir_fd` | No | `FlushFileBuffers` (not `os.fsync`) | Candidate **fails closed** (`require_secure_primitives()`) |

**Finding:** the candidate's `dirfs.require_secure_primitives()` and `require_identity_bound_publish()` already fail closed on platforms lacking the required primitives — this is correct for **security**. But the **durability** tier is platform-independent: even on Linux (where the candidate runs), the lack of fsync means Tier 2 is unmet. On macOS/Windows the candidate refuses to mutate entirely (fail-closed for security), so the durability question is moot there — but if a future platform-compatible implementation is added, the same fsync gap would apply.

**Filesystems without hardlinks:** `os.link` (used by `publish_no_overwrite` and `publish_replace` rollback) requires hardlink support. Filesystems like FAT32, some network filesystems, and some container overlays may not support hardlinks. The candidate does not currently detect this; `os.link` would raise `OSError` (e.g., `EPERM`/`ENOSYS`) and the capability would fail with `CapabilityError("write failed: ...")`. This is **fail-closed by accident** (the error propagates) but not by an explicit platform check. A contract should specify: if the filesystem does not support hardlinks, the capability should fail closed **before** staging (explicit detection), not after a failed `os.link`.

## 6. Verdicts

| Case | Verdict | Notes |
|---|---|---|
| W-DUR-01 (staging fsync before publish) | **NOT RUN** (proposed) | Expected FAIL on current candidate |
| W-DUR-02 (directory fsync after publish) | **NOT RUN** (proposed) | Expected FAIL |
| W-DUR-03 (`os._exit` mid-write power-loss sim) | **NOT RUN** (proposed) | Expected INCONCLUSIVE/FAIL (Tier 1 boundary) |
| A-DUR-01 (append fsync after write) | **NOT RUN** (proposed) | Expected FAIL |
| A-DUR-02 (torn-append after power loss) | **NOT RUN** (proposed) | Expected INCONCLUSIVE/FAIL |
| P-DUR-01 (publish atomicity vs process crash) | **NOT RUN** (proposed) | Expected PASS (Tier 1 guarantee, positive control) |
| P-DUR-02 (directory durability after power loss) | **NOT RUN** (proposed) | Expected FAIL (Tier 2 gap) |
| C-DUR-01 (staging cleanup after failure) | **PASS** (existing coverage) | `test_write_tempfile_safety.py` |
| C-DUR-02 (crash-orphaned staging) | **PASS** (existing coverage) | `test_write_tempfile_safety.py` |

**Overall:** The filesystem write/append path is **process-crash safe (Tier 1)** but **not power-loss safe (Tier 2)**. The candidate hardened security (F05/F06) substantially but did not add filesystem durability. No fsync exists in `write.py`, `append.py`, or `dirfs.py`. The SQLite journal (Agent 5's lane) is power-loss safe (`synchronous=FULL`) but does not make the filesystem side effect durable.

**This is not a defect claim against the candidate** — it is a **tier boundary** that must be declared explicitly. The reliability candidate's HOLD status should record whether Tier 2 filesystem durability is required or whether Tier 1 + journal is the accepted contract.

## 7. Known limitations and blockers

1. **No canonical candidate ref.** Agent 1 has not published a canonical remote branch + immutable SHA (verified: no `candidate/*` branch). All candidate-specific validation is **blocked by missing canonical ref** per Issue #77 §5. This report delivers the read-only specification portion now; the fault-injection tests in §5 are proposals, not executed results.
2. **No CI.** `gh run list` empty; `.github/workflows` 404. No Actions run for any SHA. Nothing here is CI evidence.
3. **No pytest run by this report.** All analysis is from read-only `git show`/`grep`/`sed` against the candidate tree. The verdicts in §6 are **expected** (based on code inspection), not measured. The proposed tests must be executed by Agent 6/Agent 5 on the canonical candidate before any verdict is treated as measured.
4. **Platform coverage.** The durability analysis assumes a Linux host (the sandbox). macOS/Windows behavior is inferred from the code's fail-closed guards, not executed.
5. **ADR-041 not modified.** This report proposes a durability tier contract but does not edit ADR-041 (per assignment constraint). Agent 5/Agent 6 should decide whether ADR-041 or a new ADR should record the filesystem durability tier.

## 8. Confirmation

- **No production code changed.** `arion/**` is untouched.
- **No shared tests, conftest, CI workflows, ADRs, or another agent's branch modified.**
- **No merge, force push, deployment, or release approval.**
- **No unsupported claims:** expected verdicts are labeled as expected (code inspection), not measured; no CI claims; no candidate-specific validation claimed (canonical ref absent).
- **Files added by this report:**
  - `docs/coordination/agent-reports/fresh-agent-05-filesystem-durability.md` (this file)
  - `docs/coordination/agent-evidence/fresh-agent-05/filesystem-durability-snapshot.txt`
