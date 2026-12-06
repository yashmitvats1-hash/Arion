# Fresh-06 — Round 5 environment matrix for the subprocess lane (condensed run record)

**Tested source SHA:** `5c505a413de867d485a53ad8d66da5bd097cb9c2` (tree under test exported to `/tmp/f6r5/envm3/cand`).  
**Foreign tree:** export of `main` `77dad38ed05e4992a471f86c205a626e96ab81a0` at `/tmp/f6r5/envm3/main_copy`.  
**Runner:** one disposable virtualenv at `/tmp/f6r5/envm3/venv` (CPython 3.11.2, pytest 9.2.0, pluggy 1.7.0); the only thing installed
besides pytest is the import recorder (`zz_fresh06_import_recorder.py` + a one-line `.pth`), which records what each process
resolved `arion` to and never changes resolution.  
**Not CI:** no GitHub Actions workflow exists on this SHA.

Produced by `experiment-scripts/env_matrix.sh`; condensed by `experiment-scripts/condense_env_matrix.py`.

## 1. Matrix

| Case | Install mode | cwd | Exit | Seconds | pytest final line | Parent imports | Child imports (process counts) |
|---|---|---|---:|---:|---|---|---|
| `M0_none_tree` | `none` | `$W/cand` | 0 | 2.27 | `8 passed in 1.86s` | tree=1 | other:/tmp/pytest-of-user/pytest-31/test_f10_f=2,other:<IMPORT FAILED: ModuleNotFoundError: No =1,tree=4 |
| `M1_editable_tree` | `editable-tree` | `$W/cand` | 1 | 86.85 | `1 failed, 384 passed, 1 skipped in 86.56s (0:01:26)` | tree=1 | other:/tmp/pytest-of-user/pytest-32/test_f10_f=2,tree=354 |
| `M2_editable_foreign` | `editable-foreign` | `$W/cand` | 0 | 85.35 | `385 passed, 1 skipped in 85.07s (0:01:25)` | tree=1 | foreign-main=1,other:/tmp/pytest-of-user/pytest-33/test_f10_f=2,tree=353 |
| `M3_editable_foreign_strict` | `editable-foreign-strict` | `$W/cand` | 0 | 2.43 | `8 passed in 2.18s` | tree=1 | foreign-main=1,other:/tmp/pytest-of-user/pytest-34/test_f10_f=2,tree=5 |
| `M4_wheel_foreign_tree` | `wheel-foreign` | `$W/cand` | 0 | 2.3 | `8 passed in 2.05s` | tree=1 | other:/tmp/pytest-of-user/pytest-35/test_f10_f=2,tree=5,venv-site-packages=1 |
| `M5_wheel_foreign_outside` | `wheel-foreign` | `$W/outside` | 0 | 55.92 | `136 passed in 55.64s` | tree=1 | tree=312 |
| `M5b_wheel_foreign_outside_earlyimport` | `wheel-foreign` | `$W/outside` | 1 | 55.49 | `2 failed, 134 passed in 55.22s` | venv-site-packages=1 | tree=312 |

Parent = the process whose `argv0` is pytest's `__main__`. Child = every other process that imported `arion`.
`other` = the F10 attestation suite's own foreign-checkout control, which copies `arion` into a pytest `tmp_path` on purpose.

## 2. Install evidence

### `install-editable-foreign-strict.txt`

```text
### mode editable-foreign-strict
$ pip show arion
Name: arion
Version: 0.1.0
Summary: Arion - autonomous personal computing system (agentic spine vertical slice)
Home-page: 
Author: 
Author-email: 
License: Proprietary
Location: /tmp/f6r5/envm3/venv/lib/python3.11/site-packages
$ ls site-packages | grep -i -E 'arion|editable|\.pth'
__editable__.arion-0.1.0.pth
arion-0.1.0.dist-info
distutils-precedence.pth
zz_fresh06_import_recorder.pth
$ python -c 'import arion; print(arion.__file__)' (cwd=/tmp/f6r5/envm3/outside)
/tmp/f6r5/envm3/main_copy/build/__editable__.arion-0.1.0-py3-none-any/arion/__init__.py
```

### `install-editable-foreign.txt`

```text
### mode editable-foreign
$ pip show arion
Name: arion
Version: 0.1.0
Summary: Arion - autonomous personal computing system (agentic spine vertical slice)
Home-page: 
Author: 
Author-email: 
License: Proprietary
Location: /tmp/f6r5/envm3/venv/lib/python3.11/site-packages
$ ls site-packages | grep -i -E 'arion|editable|\.pth'
__editable__.arion-0.1.0.pth
__editable___arion_0_1_0_finder.py
arion-0.1.0.dist-info
distutils-precedence.pth
zz_fresh06_import_recorder.pth
$ python -c 'import arion; print(arion.__file__)' (cwd=/tmp/f6r5/envm3/outside)
/tmp/f6r5/envm3/main_copy/arion/__init__.py
```

### `install-editable-tree.txt`

```text
### mode editable-tree
$ pip show arion
Name: arion
Version: 0.1.0
Summary: Arion - autonomous personal computing system (agentic spine vertical slice)
Home-page: 
Author: 
Author-email: 
License: Proprietary
Location: /tmp/f6r5/envm3/venv/lib/python3.11/site-packages
$ ls site-packages | grep -i -E 'arion|editable|\.pth'
__editable__.arion-0.1.0.pth
__editable___arion_0_1_0_finder.py
arion-0.1.0.dist-info
distutils-precedence.pth
zz_fresh06_import_recorder.pth
$ python -c 'import arion; print(arion.__file__)' (cwd=/tmp/f6r5/envm3/outside)
/tmp/f6r5/envm3/cand/arion/__init__.py
```

### `install-none.txt`

```text
### mode none
$ pip show arion
WARNING: Package(s) not found: arion
$ ls site-packages | grep -i -E 'arion|editable|\.pth'
distutils-precedence.pth
zz_fresh06_import_recorder.pth
$ python -c 'import arion; print(arion.__file__)' (cwd=/tmp/f6r5/envm3/outside)
ModuleNotFoundError: No module named 'arion'
```

### `install-wheel-foreign.txt`

```text
### mode wheel-foreign
$ pip show arion
Name: arion
Version: 0.1.0
Summary: Arion - autonomous personal computing system (agentic spine vertical slice)
Home-page: 
Author: 
Author-email: 
License: Proprietary
Location: /tmp/f6r5/envm3/venv/lib/python3.11/site-packages
$ ls site-packages | grep -i -E 'arion|editable|\.pth'
arion
arion-0.1.0.dist-info
distutils-precedence.pth
zz_fresh06_import_recorder.pth
$ python -c 'import arion; print(arion.__file__)' (cwd=/tmp/f6r5/envm3/outside)
/tmp/f6r5/envm3/venv/lib/python3.11/site-packages/arion/__init__.py
```

## 3. Probe output per case (what each child shape resolves `arion` to)

Shapes: 1 inline `-c` with `sys.path.insert(0, tree)`; 2 worker-script pattern; 3 `-m` style, cwd = tree; 4 F10 `PYTHONPATH=tree`;
5 a script child that does **not** pin the tree; 6 parent model, cwd = tree; 7 parent model, cwd = outside the checkout.

### `M0_none_tree-probe.txt`

```text
1 child inline -c, insert(tree), cwd=tree    /tmp/f6r5/envm3/cand/arion/__init__.py
2 child worker pattern, insert(tree)         /tmp/f6r5/envm3/cand/arion/__init__.py
3 child -m style, cwd=tree, no insert        /tmp/f6r5/envm3/cand/arion/__init__.py
4 child F10 pattern, PYTHONPATH=tree         /tmp/f6r5/envm3/cand/arion/__init__.py
5 child script, NO pin, cwd=tree             ERR ModuleNotFoundError: No module named 'arion'
6 parent model: python -c, cwd=tree          /tmp/f6r5/envm3/cand/arion/__init__.py
7 parent model: python -c, cwd=outside       ERR ModuleNotFoundError: No module named 'arion'
```

### `M1_editable_tree-probe.txt`

```text
1 child inline -c, insert(tree), cwd=tree    /tmp/f6r5/envm3/cand/arion/__init__.py
2 child worker pattern, insert(tree)         /tmp/f6r5/envm3/cand/arion/__init__.py
3 child -m style, cwd=tree, no insert        /tmp/f6r5/envm3/cand/arion/__init__.py
4 child F10 pattern, PYTHONPATH=tree         /tmp/f6r5/envm3/cand/arion/__init__.py
5 child script, NO pin, cwd=tree             /tmp/f6r5/envm3/cand/arion/__init__.py
6 parent model: python -c, cwd=tree          /tmp/f6r5/envm3/cand/arion/__init__.py
7 parent model: python -c, cwd=outside       /tmp/f6r5/envm3/cand/arion/__init__.py
```

### `M2_editable_foreign-probe.txt`

```text
1 child inline -c, insert(tree), cwd=tree    /tmp/f6r5/envm3/cand/arion/__init__.py
2 child worker pattern, insert(tree)         /tmp/f6r5/envm3/cand/arion/__init__.py
3 child -m style, cwd=tree, no insert        /tmp/f6r5/envm3/cand/arion/__init__.py
4 child F10 pattern, PYTHONPATH=tree         /tmp/f6r5/envm3/cand/arion/__init__.py
5 child script, NO pin, cwd=tree             /tmp/f6r5/envm3/main_copy/arion/__init__.py
6 parent model: python -c, cwd=tree          /tmp/f6r5/envm3/cand/arion/__init__.py
7 parent model: python -c, cwd=outside       /tmp/f6r5/envm3/main_copy/arion/__init__.py
```

### `M3_editable_foreign_strict-probe.txt`

```text
1 child inline -c, insert(tree), cwd=tree    /tmp/f6r5/envm3/cand/arion/__init__.py
2 child worker pattern, insert(tree)         /tmp/f6r5/envm3/cand/arion/__init__.py
3 child -m style, cwd=tree, no insert        /tmp/f6r5/envm3/cand/arion/__init__.py
4 child F10 pattern, PYTHONPATH=tree         /tmp/f6r5/envm3/cand/arion/__init__.py
5 child script, NO pin, cwd=tree             /tmp/f6r5/envm3/main_copy/build/__editable__.arion-0.1.0-py3-none-any/arion/__init__.py
6 parent model: python -c, cwd=tree          /tmp/f6r5/envm3/cand/arion/__init__.py
7 parent model: python -c, cwd=outside       /tmp/f6r5/envm3/main_copy/build/__editable__.arion-0.1.0-py3-none-any/arion/__init__.py
```

### `M4_wheel_foreign_tree-probe.txt`

```text
1 child inline -c, insert(tree), cwd=tree    /tmp/f6r5/envm3/cand/arion/__init__.py
2 child worker pattern, insert(tree)         /tmp/f6r5/envm3/cand/arion/__init__.py
3 child -m style, cwd=tree, no insert        /tmp/f6r5/envm3/cand/arion/__init__.py
4 child F10 pattern, PYTHONPATH=tree         /tmp/f6r5/envm3/cand/arion/__init__.py
5 child script, NO pin, cwd=tree             /tmp/f6r5/envm3/venv/lib/python3.11/site-packages/arion/__init__.py
6 parent model: python -c, cwd=tree          /tmp/f6r5/envm3/cand/arion/__init__.py
7 parent model: python -c, cwd=outside       /tmp/f6r5/envm3/venv/lib/python3.11/site-packages/arion/__init__.py
```

### `M5_wheel_foreign_outside-probe.txt`

```text
1 child inline -c, insert(tree), cwd=tree    /tmp/f6r5/envm3/cand/arion/__init__.py
2 child worker pattern, insert(tree)         /tmp/f6r5/envm3/cand/arion/__init__.py
3 child -m style, cwd=tree, no insert        /tmp/f6r5/envm3/cand/arion/__init__.py
4 child F10 pattern, PYTHONPATH=tree         /tmp/f6r5/envm3/cand/arion/__init__.py
5 child script, NO pin, cwd=tree             /tmp/f6r5/envm3/venv/lib/python3.11/site-packages/arion/__init__.py
6 parent model: python -c, cwd=tree          /tmp/f6r5/envm3/cand/arion/__init__.py
7 parent model: python -c, cwd=outside       /tmp/f6r5/envm3/venv/lib/python3.11/site-packages/arion/__init__.py
```

## 4. Every import record that is not the tree under test

### `M0_none_tree` — 8 records, 3 not the tree under test

```text
child   audit_issue18_repro.py                   import-failed        <IMPORT FAILED: ModuleNotFoundError: No module named 'arion'>
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-31/test_f10_foreign_tree_child_fa0/foreign/arion/__init__.py
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-31/test_f10_foreign_tree_child_fa1/foreign/arion/__init__.py
```

### `M1_editable_tree` — 357 records, 2 not the tree under test

```text
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-32/test_f10_foreign_tree_child_fa0/foreign/arion/__init__.py
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-32/test_f10_foreign_tree_child_fa1/foreign/arion/__init__.py
```

### `M2_editable_foreign` — 357 records, 3 not the tree under test

```text
child   audit_issue18_repro.py                   foreign-main         /tmp/f6r5/envm3/main_copy/arion/__init__.py
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-33/test_f10_foreign_tree_child_fa0/foreign/arion/__init__.py
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-33/test_f10_foreign_tree_child_fa1/foreign/arion/__init__.py
```

### `M3_editable_foreign_strict` — 9 records, 3 not the tree under test

```text
child   audit_issue18_repro.py                   foreign-main         /tmp/f6r5/envm3/main_copy/build/__editable__.arion-0.1.0-py3-none-any/arion/__init__.py
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-34/test_f10_foreign_tree_child_fa0/foreign/arion/__init__.py
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-34/test_f10_foreign_tree_child_fa1/foreign/arion/__init__.py
```

### `M4_wheel_foreign_tree` — 9 records, 3 not the tree under test

```text
child   audit_issue18_repro.py                   venv-site-packages   /tmp/f6r5/envm3/venv/lib/python3.11/site-packages/arion/__init__.py
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-35/test_f10_foreign_tree_child_fa0/foreign/arion/__init__.py
child   audit_issue18_repro.py                   other                /tmp/pytest-of-user/pytest-35/test_f10_foreign_tree_child_fa1/foreign/arion/__init__.py
```

### `M5_wheel_foreign_outside` — 313 records, 0 not the tree under test

None: every recorded process imported the tree under test.

### `M5b_wheel_foreign_outside_earlyimport` — 313 records, 1 not the tree under test

```text
parent  __main__.py                              venv-site-packages   /tmp/f6r5/envm3/venv/lib/python3.11/site-packages/arion/__init__.py
```

## 5. Recorder validation (M6)

Children-only finder (the phase-2 split-brain control) with the recorder active: the recorder must show the parent on the
tree and every child on the foreign copy. This is the positive control for the recorder itself.

- parent: `{'tree': 1}`
- children: `{'foreign-copy': 11}`
- pytest final line: `17 passed in 17.99s`

