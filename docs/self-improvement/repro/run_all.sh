#!/usr/bin/env bash
# Agent 9 (Round 30) reproduction matrix for docs/self-improvement/08-reliability-round-review.md.
# Extracts each reference with `git archive` into a disposable directory and runs the probes
# against it.  Never touches the live checkout or any worktree.  Stdlib Python only.
set -u
REPO="${REPO:-/home/user/Arion}"
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$(mktemp -d /tmp/a9-matrix-XXXX)"
trap 'rm -rf "$WORK"' EXIT
PY="${PYTHON:-python3}"
REFS="main=origin/main pr30=origin/arena/851b650e-arion pr31=origin/arena/37d122c8-arion pr29=origin/arena/9ec54f5d-arion agent3=origin/arena/b359d664-arion agent27=origin/arena/d5a28be7-arion pr54=origin/arena/493ae8e6-arion"
# Optional: append the canonical candidate under test, e.g. A9_CANDIDATE_REF=origin/candidate/reliability-2026-12-05
[ -n "${A9_CANDIDATE_REF:-}" ] && REFS="$REFS candidate=$A9_CANDIDATE_REF"
for pair in $REFS; do
  name="${pair%%=*}"; ref="${pair#*=}"
  dir="$WORK/$name"; mkdir -p "$dir"
  git -C "$REPO" archive "$ref" | tar -x -C "$dir" || { echo "ARCHIVE_FAILED $name $ref"; continue; }
  sha="$(git -C "$REPO" rev-parse "$ref")"
  echo "================ $name  ($ref @ $sha)"
  echo "-- C05 / FS-02 (execution failure -> permission belief; real-denial control)"
  PYTHONPATH="$dir" $PY "$HERE/probe_c05.py" "$dir" 2>&1 | grep -E "BUG_PRESENT|CONTROL_|Traceback|Error|REFUSED"
  echo "-- in-flight mutation window (Agent-3 step_outcome)"
  if [ -f "$dir/arion/state/outcomes.py" ]; then
    PYTHONPATH="$dir" $PY "$HERE/probe_inflight.py" "$dir" 2>&1 | grep -E "DEFECT|MATCH|Traceback|Error" | sed 's/^/   /'
  else
    echo "   N/A: arion/state/outcomes.py absent on this ref - module not imported; NOT a reproduction (order rule 7)"
  fi
  echo "-- capability path acceptance (FilesystemWriteCapability, direct)"
  PYTHONPATH="$dir" $PY "$HERE/probe_capability_paths.py" "$dir" 2>&1 | grep -E "^PATH|Traceback|Error" | sed 's/^/   /'
  for scen in D_default G_granted_default_risk X_granted_risk_deny_cleared P_granted_high_requires_approval; do
    echo "-- self-modification scenario $scen -> target arion/_a9_probe_selfmod.py"
    PYTHONPATH="$dir" $PY "$HERE/probe_selfmod.py" "$dir" "$scen" 2>&1 | grep -E "GOAL_STATUS|APPROVAL_REQUESTS|TARGET_WRITTEN|PERMISSION_EVENTS|MUTATION_EVENTS|Traceback|Error" | sed 's/^/   /'
  done
  echo "-- repeated run_goal on denied goal (R3-G04 family, denial branch)"
  A9_REPEAT=3 PYTHONPATH="$dir" $PY "$HERE/probe_selfmod.py" "$dir" G_granted_default_risk 2>&1 | grep -E "REPEAT_CALLS|TASK_STATUSES|Traceback|Error" | sed 's/^/   /'
  echo "-- repeated run_goal, 10 repeats (plateau check: bounded by replan budget?)"
  A9_REPEAT=10 PYTHONPATH="$dir" $PY "$HERE/probe_selfmod.py" "$dir" G_granted_default_risk 2>&1 | grep -E "REPEAT_CALLS|TASK_STATUSES|Traceback|Error" | sed 's/^/   /'
  echo "-- single call, denied goal: goal status after FIRST call (first-call terminality)"
  PYTHONPATH="$dir" $PY "$HERE/probe_selfmod.py" "$dir" G_granted_default_risk 2>&1 | grep -E "^GOAL_STATUS=|Traceback|Error" | sed 's/^/   /'
  for tgt in ".git/hooks/post-checkout" ".github/workflows/a9_probe.yml" "arion/orchestration/authz.py"; do
    echo "-- scenario X_granted_risk_deny_cleared -> target $tgt (overwrite=1)"
    A9_TARGET="$tgt" A9_OVERWRITE=1 PYTHONPATH="$dir" $PY "$HERE/probe_selfmod.py" "$dir" X_granted_risk_deny_cleared 2>&1 | grep -E "GOAL_STATUS|APPROVAL_REQUESTS|CONTENT_CHANGED|PERMISSION_EVENTS|MUTATION_EVENTS|Traceback|Error" | sed 's/^/   /'
  done
done
