#!/usr/bin/env bash
# Independent local runs of OTHER branches' own test suites (read-only).
# Each ref is extracted with `git archive` into a temporary directory outside
# the repository; nothing is checked out, merged or modified.
set -u
REPO=/home/user/Arion
PY=$REPO/.venv/bin/python
OUT=$REPO/research/results
LOG=$OUT/other_branch_test_runs.txt
: > "$LOG"

run_ref () {
  local ref="$1"; shift
  local dir
  dir=$(mktemp -d /tmp/arion-ref-XXXXXX)
  git -C "$REPO" archive --format=tar "$ref" | tar -x -C "$dir"
  {
    echo "=== ref $ref ($(git -C "$REPO" rev-parse --short "$ref")) $(git -C "$REPO" log -1 --format=%s "$ref")"
    echo "--- command: .venv/bin/python -m pytest -p no:cacheprovider -ra $*"
  } >> "$LOG"
  ( cd "$dir" && PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -p no:cacheprovider -ra "$@" > /tmp/arion-ref-out.txt 2>&1 )
  local code=$?
  tail -n 25 /tmp/arion-ref-out.txt >> "$LOG"
  echo "--- exit=$code" >> "$LOG"
  echo >> "$LOG"
  rm -rf "$dir"
}

run_ref origin/arena/851b650e-arion tests/test_f03_skipped_work.py
run_ref origin/arena/9ec54f5d-arion tests/test_resource_budget.py tests/test_resource_cache.py \
  tests/test_resource_degradation.py tests/test_resource_estimator.py tests/test_resource_governor.py \
  tests/test_resource_limits.py tests/test_resource_model_policy.py tests/test_resource_scheduling.py
run_ref origin/arena/851b650e-arion
run_ref origin/arena/9ec54f5d-arion
echo "done" >> "$LOG"
