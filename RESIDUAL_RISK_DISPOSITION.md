# Phase 2 / Task 2 — Residual-Risk Disposition (issue #22, PR #25)

**Branch:** `arena/851b650e-arion` · **Commit:** `b9ff6c0` (code commits `841ee70`, `bda4de4`)
**Base for comparison:** PR #25 head `7c3bce901ac84005e3a3b382fb7072da643a71ca` (merged into this branch as `830cdb1`)
**Date:** 2026-12-03 · **Environment:** Linux, Python 3.11.2, pytest 9.2.0

This report answers the three items the coordinator's review 3 left open on PR #25. It states
what is now *enforced by code*, what is *refused*, and what is *still not claimed*. It does not
replace the sixth-pass residual report; it disposes of the three items that report left as
"residual limitation" or "accepted boundary".

---

## 0. Evidence

| Run | Command | Result |
|---|---|---|
| Full suite at `b9ff6c0` (final tree) | `.venv/bin/python -m pytest -ra -p no:cacheprovider` | **2251 passed, 2 skipped, 9 xfailed, 0 failed**, exit 0, 241.99 s (= the 2204 baseline + the 47 new tests; no regression) |
| Full suite at `bda4de4` (code-only commit, same code) | same | 2251 passed, 2 skipped, 9 xfailed, 0 failed, exit 0, 258.15 s |
| New Task 2 tests on this branch | `pytest tests/test_read_list_descriptor_containment.py tests/test_git_metadata_aliases.py tests/test_cleanup_isolation.py` | **47 passed** (13 + 19 + 15) |
| Same three files on PR #25 head (unfixed) | `git archive 7c3bce9` + `PYTHONPATH` | **31 failed, 16 passed** (9/13, 14/19, 8/15) |
| Focused suites (aliases, containment, staging, write/append, search, git, capabilities) | see §5 | **175 passed, 1 skipped** |

The 9 xfails are the nine known issue-#22 defects (F01–F04, F07–F09, F11, F12); they are
*unchanged* by this work and remain release blockers under #22. The 2 skips are environmental
(no live provider; no symlink support), not test escapes.

---

## 1. Item A — `filesystem.read` / `filesystem.list` check-then-use race

### What was wrong

Both actions resolved the requested path, checked containment, and then **re-entered the path
namespace by name** (`Path.is_file`, `Path.read_text`, `Path.is_dir`, `Path.iterdir`). A same-user
process that replaced an intermediate directory with a symlink to outside storage between the two
name walks redirected the open outside the sandbox. The sixth-pass report measured this and
classified it as a residual limitation.

### What is now done

`arion/capabilities/filesystem.py` performs its **authoritative I/O descriptor-relative**, through
the same `dirfs` pinned-root / no-follow boundary the mutating capabilities already used:

* the sandbox root's `(st_dev, st_ino)` is pinned once at construction (`dirfs.root_identity`) and
  re-verified on every operation — a root replaced or redirected through a swapped ancestor is
  refused, not silently re-anchored;
* every directory component is opened from the previous descriptor with
  `O_NOFOLLOW | O_DIRECTORY`;
* the leaf is opened `O_NOFOLLOW` relative to the **held parent descriptor**, `O_RDONLY | O_NONBLOCK`;
* the type check (`S_ISREG`), size check, link-count check and the read itself all run **on the
  descriptor** (`os.fstat`, `os.read`), never on a name;
* `list` enumerates with `os.listdir(dir_fd)` and types entries with `os.stat(..., dir_fd=dir_fd,
  follow_symlinks=False)`;
* the read is bounded independently of `fstat` (a file that grows between size check and read
  cannot push more than the 1 MB cap into memory);
* `require_secure_primitives()` still gates the walk: on a platform without `O_NOFOLLOW` /
  `O_DIRECTORY` / `dir_fd` the capability **fails closed** instead of degrading to name-based I/O.

The `Path.resolve` containment check is retained **only as an early diagnostic** that preserves the
historical error messages (`path escapes sandbox`, `not a file`, `not a directory`,
`not a text file`). It is not the security boundary and nothing is opened through the path it
returns.

### Behaviour changes callers will notice (deliberate)

| Case | Before | After | Why |
|---|---|---|---|
| Symlink to an **in-sandbox** target | followed | **refused** | following reintroduces name-based indirection; the same rule the mutating capabilities enforce |
| Regular file with `st_nlink > 1` | read | **refused** (`hard links`) | an inode alias no path check can inspect — closes hard-link aliases to `.git` metadata and to outside files (item B) |
| Leaf is a FIFO / device / socket | could block | **refused** (`not a file`), never blocks | `O_NONBLOCK` open + descriptor type check |
| `list` entry type for a symlink to a directory | `is_dir: true` (target's type) | `is_dir: false` (lstat) | the old value leaked the type of a file that may be outside the sandbox |
| Hard-linked file, or a file still linked to a crash-orphaned staging name | read | listable, not readable | accepted cost of the hard-link refusal. Publish uses `os.link`, so a crash between the link and the staging unlink leaves `st_nlink == 2`; orphan staging names are deliberately never swept, so such a file stays unreadable until an operator removes the orphan |

### Regression tests — `tests/test_read_list_descriptor_containment.py` (13 tests)

The attacker is interposed **deterministically at the exact check/use boundary**, inside the call
that performs the containment check — no sleeps, no wall-clock thresholds:

* `test_prefix_algorithm_is_redirectable_control` — the **pre-fix algorithm reproduced verbatim**
  (resolve → check → attack → open by name) and asserted to return outside content. If the
  interposition ever stops hitting the real window, this control fails and the rest of the module
  is known to be vacuous.
* `test_component_swap_after_resolution_cannot_redirect_read` — component swapped for a symlink to
  outside storage: refused; the outside secret never appears in the error.
* `test_leaf_swap_after_resolution_cannot_redirect_read` — leaf swapped for a symlink to an outside
  file: refused.
* `test_component_swap_after_resolution_cannot_redirect_list` — directory swap for `list`: refused;
  outside entry names never leak.
* `test_symlinks_are_never_followed_even_inside_the_sandbox` — in-sandbox symlinks (leaf and
  component) refused; real entries still readable.
* `test_hard_link_alias_is_refused` — hard link to an outside file refused; single-link copy with
  the same bytes readable; the alias still listed.
* `test_read_is_bounded_through_the_descriptor` — 1 MB + 1 refused; exactly 1 MB readable.
* `test_fifo_leaf_cannot_block_the_read` — a FIFO fails within a 10 s join (asserted with a thread,
  not a timing threshold on the operation itself).
* `test_list_reports_symlink_type_without_following`.
* `test_replaced_root_is_refused` — swapped root refused.
* `test_ordinary_reads_and_lists_still_work` — positive control incl. `./docs//design.md`
  normalisation, `.gitmodules`, `notes.git`, all four historical error messages.
* `test_read_list_fail_closed_without_descriptor_primitives` — `dirfs.SECURE_DIR_FD = False` ⇒
  refusal, not name-based fallback.
* `test_descriptor_walk_pins_each_component` — white-box: the walk returns a directory descriptor
  whose enumeration is the real directory.

On PR #25 head, 9 of these 13 fail (the 4 that pass are the control, the positive control, the
bounded-read and the FIFO test). On this branch all 13 pass.

### Residual (unchanged, stated)

* The threat model is unchanged: a **different-UID** principal cannot reach these operations
  because the sandbox directory is not writable by it; a **same-UID** process is in-model for name
  substitution and is now caught at every position.
* A **mount-capable** attacker who can forge `(st_dev, st_ino)` is outside the model, as before.
* Content already inside the sandbox is readable by design — see §2 "not claimed".

---

## 2. Item B — Git-metadata aliases

The coordinator's instruction: do **not** claim exact `.git` component filtering solves every alias
problem. The dispositions below are per alias class, with the mechanism and its cost.

| Alias class | Disposition | Mechanism | Cost / residual |
|---|---|---|---|
| **Case-variant `.Git` / `.GIT` on a case-insensitive filesystem** | **Closed** | `dirfs.is_git_metadata_component()` compares with `casefold()`; the rule is applied lexically, after resolution, and at every step of the descriptor walk; listings and search results filter case-folded too | Deliberate **over-refusal** of a directory literally named `.Git`/`.GIT` on a case-sensitive filesystem (Git itself does not treat it as metadata there). No test in the repository relies on such a name. |
| **Hard link to `.git/config`** (or to any outside file) | **Closed** | `filesystem.read` refuses any regular file with `st_nlink > 1` | Legitimately hard-linked files, and a file still linked to a crash-orphaned staging name, become listable-but-unreadable. |
| **Symlink alias into `.git`** (leaf or component) | **Closed** | two independent mechanisms: the resolved-path `.git` component check, and the no-follow descriptor walk | none |
| **Symlink alias to metadata outside the sandbox** | **Closed** | `resolve()`-based containment diagnostic + no-follow walk | none |
| **Worktree-style `.git` pointer file (`gitdir: …`)** | **Refused, never dereferenced** (unchanged position, now pinned for the generic side) | `git.log`/`branches` refuse; generic capabilities refuse the `.git` component | A real linked worktree is not inspectable through `git.log`. Unsupported by design. |
| **Copied metadata bytes in an ordinary single-link in-sandbox file** | **NOT closed — not claimed** | — | An actor who can already read `.git` can copy it to `notes.txt`; that file is ordinary in-sandbox content. Refusing it would be content classification, not containment. |
| **Metadata reached through an in-sandbox process's own memory / a capability that legitimately reads it** | **NOT closed** | — | `git.log` is the sanctioned path for history; its scope (`git:read`) is a policy decision, not a containment property. |
| **Submodule `.git` files** (a `gitdir:` pointer inside a submodule directory) | **Refused** as above | pointer never dereferenced | — |

`tests/test_git_metadata_aliases.py` (19 tests) pins each row: case variants refused by read, list
and search (and filtered from the parent's listing/search); hard links to `.git/config` and to an
outside file refused while the dedicated capability still works; symlink aliases refused;
worktree pointers refused by generic and `git.log`; `.gitmodules`, `notes.git`, `gitignore`,
`x.Git.txt` unaffected; and `test_copied_metadata_bytes_are_ordinary_content_not_claimed` as the
explicit non-claim. On PR #25 head, 14 of these 19 fail; on this branch all pass.

---

## 3. Item C — Cleanup isolation: what is actually enforced

The sixth-pass report described the tomb-name `verify → unlink` window in `dirfs.unlink_if_identity`
as safe under a *"separate uid / 0700 ownership"* assumption. **That wording was wrong in one
direction and unenforced in the other:**

1. mode `0700` excludes **other UIDs only**. It does not isolate a second process running under the
   **same UID**, which is the actor this boundary already treats as in-model. `0700` is therefore
   not the property that makes the window acceptable.
2. Nothing in the code checked directory ownership at all, so the "assumption" was documentation,
   not a control.

### What is now enforced (code, every mutating walk)

`dirfs.require_isolated_directory(dir_fd)` runs for the **root, every intermediate component, and
the parent** on every mutating operation (`open_contained_parent(..., require_isolation=True)`):

* a directory with `S_IWGRP` or `S_IWOTH` set is **refused**, *unless* it is sticky (`S_ISVTX`) and
  owned by the effective UID (a sticky directory prevents other principals from renaming or
  unlinking entries they do not own — the only substitution the name window could be abused for);
* if `fstat` fails the check **fails closed**; isolation is never assumed;
* `dirfs` creates directories with mode `0o755` and staging files with `0o600`; `0o755` satisfies
  the check, which is asserted by `test_directories_created_by_dirfs_satisfy_the_check`.

**Scope:** read and list do **not** require the check — they never create, rename or unlink an
entry, so directory writability cannot redirect them; their guarantee is the no-follow descriptor
walk. `open_contained_parent` exposes `require_isolation=False` for exactly those callers
(`filesystem.read`/`list`, and `git.log`, which is also purely read-only), and
`open_contained_directory` (read side) never requires it.
`test_read_and_list_do_not_require_directory_isolation` and
`test_git_log_is_read_only_and_does_not_require_directory_isolation` pin the scope: both reads
succeed in a `0777` directory while a write in the same directory is refused.

### What is not enforced, and why it is acceptable

* **Isolation from a concurrent same-UID process is not provided** and is not claimed.
* The tomb-name window remains: POSIX has no inode-conditional `unlink`, so the final `unlink` is
  name-based. `tests/test_cleanup_isolation.py::test_tomb_name_substitution_window_is_pinned_and_grants_nothing_new`
  reproduces it deterministically (interposed between verification and `unlink`) and pins the three
  facts that bound it:
  1. it is confined to the **held parent directory** (the unlink is `dir_fd`-relative, so no entry
     outside that directory can be removed by it);
  2. our own created inode is **never destroyed** by it;
  3. it grants the actor **no new capability**: an actor that can create and rename entries in a
     directory can already unlink any entry in that directory directly. The window only lets it
     delete an entry it already had the power to delete.
* `test_identity_gate_requires_a_held_descriptor` pins the rule that bounds (2): the staging
  descriptor must stay **open** until after cleanup (an open descriptor pins the inode, so
  `(st_dev, st_ino)` cannot be freed and reused by an innocent file). `write.py`/`append.py` obey
  this: `cleanup_staging` runs in the inner `finally`, `os.close(fd)` in the outer one. This one
  test is conditional: it skips itself if the filesystem does not reuse the freed inode number on
  that run (it did reuse it here, so the assertion executed).
* `test_uncertain_entry_is_restored_never_unlinked` pins the take/verify/restore contract: an entry
  substituted at the staging name is taken, found not to be ours, and put back **no-replace**; it is
  never unlinked at its own name.

**One further residual found while verifying the above, not fixed here.** The identity gate is
descriptor-backed only for *our* staging file. For an overwritten destination,
`publish_replace` captures the previous entry's identity **by name**
(`prev_identity = name_identity(parent_fd, leaf)`), renames it to a private trash name, publishes,
and then calls `unlink_if_identity(parent_fd, trash, prev_identity)`. No descriptor pins the old
inode across that sequence, so the gate inherits the inode-reuse caveat: an actor able to free the
old inode and have a new file allocated the same `(st_dev, st_ino)` at the trash name within the
window would pass the check. It is the same class as the tomb-name window (confined to the held
directory, requires an actor who can already write there, grants no capability it did not already
have), but it should be read as a *name-captured* gate, not a descriptor-backed one. Closing it
would mean opening the previous destination `O_RDONLY|O_NOFOLLOW` before the rename and holding
that descriptor through the cleanup — a small, contained change, deferred because it touches the
F06 publish path that PR #25 already reviewed.

`tests/test_cleanup_isolation.py` (15 tests): 8 fail on PR #25 head; all pass here.

---

## 4. Corrected docstrings (documentation is no longer asked to carry a guarantee)

* `dirfs.unlink_if_identity` — replaced "separate uid / 0700 ownership – the enforceable ownership
  assumption" with the four-point statement above.
* `dirfs` module header — "the boundary's hard guarantee is containment and no-overwrite publish,
  not adversarial unlink-proofing" now names `require_isolated_directory` as the enforced property.
* `search.py` — the old docstring said it was path-based and did "not share the dirfs
  root-identity/component-substitution guarantees", but left the consequence unqualified (a
  "residual same-user window" without saying what that window could leak). It now states the
  **narrowed exposure**: it returns names and resolved paths only, never content; `rglob` does not
  descend into symlinked directories; every result is re-resolved and excluded unless `resolve()`
  stays inside the root; the residual is in-root substitution (not a sandbox escape); any subsequent
  read is contained by the descriptor walk; hard-link aliases are invisible to a name-only search
  but refused on read; and the `.git` filter is case-folded.

---

## 5. Verification that no existing boundary weakened

Focused suites run on this commit (all passing):

```
tests/test_capabilities.py                          tests/test_search.py
tests/test_path_component_substitution.py           tests/test_write_capability.py
tests/test_root_anchoring.py                        tests/test_write_result_semantics.py
tests/test_generic_git_metadata_boundary.py         tests/test_append_capability.py
tests/test_write_tempfile_safety.py                 tests/test_read_list_descriptor_containment.py
tests/test_staging_publish_interposition.py         tests/test_git_metadata_aliases.py
tests/test_gitlog_capability.py                     tests/test_cleanup_isolation.py
tests/test_git_worktree_indirection.py              tests/test_git_metadata_read_substitution.py
```

Result: **175 passed, 1 skipped** (the skip is `tests/test_capabilities.py:53`, no symlink
support), then the full suite in §0. Existing refusals that remain intact and are exercised by
those suites: git-metadata refusal in read/list/search, sandbox escape refusal, root-anchoring,
component substitution, temp-file safety, identity-bound publish, no-replace rollback.

The nine strict xfails are unchanged — no existing test was relaxed, marked skip, or converted.

---

## 6. Open items carried forward

| # | Item | Status |
|---|---|---|
| 1 | Hard-link refusal rejects legitimately hard-linked files | Accepted cost; documented; no test in the repository depends on reading one. |
| 2 | Symlinks inside the sandbox are no longer followed by read/list | Behaviour change; documented; previously `git.log` and the mutating capabilities already refused them. |
| 3 | `search.py` remains path-based | By design (names only); the narrowed threat model is stated in its docstring. |
| 4 | Tomb-name `verify → unlink` window | Residual; bounded as in §3; not claimed away. |
| 5 | Same-UID process isolation | Not provided by this boundary; an OS-level concern (separate service account / user namespace) if a deployment requires it. |
| 6 | Provenance of `Claude Code`/Claude co-author trailers on PR #25 commits | Unresolved; cannot be settled from commit metadata. Carried from the Phase 1 audit. |
| 7 | Nine issue-#22 defects (F01–F04, F07–F09, F11, F12) | Still strict xfails; Phase 3. |
| 8 | Wall-clock flake `tests/test_cross_goal_concurrency.py::test_two_goals_execute_concurrently` | Not yet replaced with deterministic barrier evidence; Phase 3/4. |
| 9 | No CI | PR #27's workflow cannot be pushed with the available GitHub App permissions (`workflows`). Not bypassed. |

## 7. Reproduction

```bash
git checkout arena/851b650e-arion            # b9ff6c0
python3 -m venv .venv && .venv/bin/python -m pip install -U pytest==9.2.0 setuptools wheel
.venv/bin/python -m pip install --editable . --no-deps --no-build-isolation
.venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/test_read_list_descriptor_containment.py \
  tests/test_git_metadata_aliases.py \
  tests/test_cleanup_isolation.py            # 47 passed
.venv/bin/python -m pytest -ra -p no:cacheprovider   # 2251 passed, 2 skipped, 9 xfailed

# red-on-baseline check
mkdir /tmp/baseline && git archive 7c3bce9 | tar -x -C /tmp/baseline
cp tests/test_{read_list_descriptor_containment,git_metadata_aliases,cleanup_isolation}.py /tmp/baseline/tests/
cd /tmp/baseline && PYTHONPATH=/tmp/baseline /home/user/Arion/.venv/bin/python -m pytest \
  -p no:cacheprovider tests/test_{read_list_descriptor_containment,git_metadata_aliases,cleanup_isolation}.py
# 31 failed, 16 passed
```
