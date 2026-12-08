# Agent 21 evidence — environment, pinned SHAs and reproduction commands

Captured: 2026-12-05 (UTC), Arena sandbox, **local testing only**.
There are **no GitHub Actions runs** for any SHA referenced here
(`gh api .../commits/<sha>/check-runs` → `total_count: 0` for both candidate
heads; combined commit status `pending` with zero statuses). Nothing in this
directory is CI evidence.

## Toolchain and host

| item | value |
|---|---|
| OS | Debian GNU/Linux 12 (bookworm), kernel 6.1.158+, x86_64 |
| CPU / RAM | 2 cores / 3939 MB |
| Python | 3.11.2 (`.venv`, created this session: `python3 -m venv .venv && .venv/bin/python -m pip install -e '.[dev]' -q`, exit 0) |
| pytest | 9.2.0 (pluggy 1.7.0, iniconfig 2.3.1, packaging 26.4) |
| sqlite3 | 3.40.1 |
| arion | 0.1.0, editable install pointing at `/home/user/Arion` |
| git / gh | git 2.39.5 / gh 2.23.0 |

## Pinned SHAs inspected (refreshed 2026-12-05, all unchanged from the work-order snapshot)

| ref | SHA | notes |
|---|---|---|
| working branch `arena/b8381118-arion` (before this evidence commit) | `236896ec2eec448e0bbbd3aef83868f5e18f3beb` | report + probes + diagnostics |
| branch base / `main` | `77dad38ed05e4992a471f86c205a626e96ab81a0` | baseline column of every matrix |
| coordination branch `coordination/30-agent-work-orders-2026-12-05` | `a4e3fa4b8a6de86d5f56903e54281d2ca54950eb` | head of PR #33; adds only `docs/coordination/30-agent-work-orders-2026-12-05.md` |
| coordination SHA quoted in the work order | `621d3e6eb074811f612563b715a684a7233fbea5` | tree contains the work-order doc + `docs/adr/ADR-053-latest-plan-coordination-authority.md` |
| PR #30 head | `3309d2cc4eb3da5e045891b411a125542179762c` | base `8e490eff8faf3c84ca8730174a8a3c7f5a9e91a7`, open, updated 2026-12-04T12:16:47Z |
| PR #31 head | `baa315b885c34e282ea4e8e450498d5459d59db6` | base `77dad38ed05e4992a471f86c205a626e96ab81a0`, open, updated 2026-12-04T12:16:53Z |

Registry / protocol source: issue **#32** “ARION: 30-Agent Report Registry and
Direct-Publication Protocol” (created 2026-12-05T02:38:38Z).

## How the candidate trees were obtained (read-only, no branch checkout)

```
curl -sL https://codeload.github.com/yashmitvats1-hash/Arion/tar.gz/3309d2cc4eb3da5e045891b411a125542179762c | tar xz  # -> /tmp/agent21-pr30
curl -sL https://codeload.github.com/yashmitvats1-hash/Arion/tar.gz/baa315b885c34e282ea4e8e450498d5459d59db6 | tar xz  # -> /tmp/agent21-pr31
cp -a /tmp/agent21-pr31 /tmp/agent21-pr31-gates   # + the three PR #30 gate modules transplanted into tests/
cp -a /home/user/Arion/arion /tmp/agent21-main-gates/arion   # main baseline + same gate modules
```

`/tmp` is ephemeral; rebuild from the SHAs above. The working tree
`/home/user/Arion` was never checked out to another ref and
`git diff HEAD -- arion/` is empty before and after every run.

## The import trap (why every run is fingerprinted)

`tests/conftest.py:15` in **every** tree does
`sys.path.insert(0, str(Path(__file__).resolve().parent.parent))`. pytest loads
the conftest of the tree the *test file* lives in, so a probe stored in the
working checkout imports `main`'s `arion` even when `PYTHONPATH` points at a
candidate archive. Detected here because `PlanStep.required` exists only on
PR #31. Three mitigations are used for every number in this directory:

1. the probe module asserts `arion.__file__.startswith($AGENT21_EXPECT_ARION)`;
2. probes run from `/tmp/agent21-probe` (no conftest) with a neutral `cwd`;
3. `cross-tree-gate-runner.py` pins `sys.path`, purges pre-imported `arion`
   modules, prints `arion_file`/`engine_file`/`models_file` and refuses to report
   unless `arion_matches_pin` is true. C08's crash child derives its tree from
   `Path(__file__).parent.parent` of the **gate module**, hence the transplanted
   trees for PR #31 and main.

## Files in this directory

| file | what it is |
|---|---|
| `command-manifest.txt` | every command run, its cwd, exit code and output size |
| `gate-matrix-pr30.json`, `gate-matrix-pr31.json`, `gate-matrix-main.json` | G01/G04/C03 verdicts per tree, with the imported module paths and the failing assertion |
| `gate-matrix-pr30-crash.json`, `gate-matrix-pr31-crash.json`, `gate-matrix-main-crash.json` | C08 precondition + C08 both entries + C09 memory on/off |
| `pytest-gates-pr30-runxfail.log` | the same three gates through pytest `-o addopts='' --runxfail` inside the PR #30 tree (exit 1, `2 failed, 1 passed`) |
| `probe-pytest-pr30.log`, `probe-pytest-pr31.log`, `probe-pytest-main.log` | the 37-test Agent 21 probe suite pinned to each tree |
| `probe-pytest-unpinned.log` | same file unpinned inside the working tree → `37 skipped` (shared suite stays green) |
| `series-pr30.json`, `series-pr31.json` | 9 restart-separated `run_goal` invocations for skip/failure/denial/unverifiable |
| `repeat-pr30.json`, `repeat-pr31.json` | 4 restart-separated `run_goal` invocations after a required skip, default flow |
| `default-flow-pr30.json`, `default-flow-pr31.json` | default `DeterministicPlanner` + memory enabled: persisted task rows, events, episode verification dicts |
| `suite-pr30.log`, `suite-pr31.log` | each candidate's own full suite, ordinary run (no `--runxfail`) |
| `terminal-state-probe.py` | copy of `tests/test_agent21_30_terminal_state_proposal.py` |
| `cross-tree-gate-runner.py`, `required-skip-repeat.py`, `terminal-state-series.py`, `default-flow-detail.py` | copies of the `scripts/agent21_*` diagnostics |

## Verdict classification used

`PASS` = the gate/probe returned without error. `CONTRACT-FAIL` = an
`AssertionError` raised **inside the gate body** (a reproduced contract
violation). `SETUP-ERROR` = any other exception (harness/tree could not express
the case — explicitly *not* a reproduced defect). No gate produced a SETUP-ERROR
this round; C03's failure is an AssertionError raised deliberately by
`_declare_optional` (`test_round21_outcome_truth.py:358`), which is the contract
gap, not a harness TypeError.
