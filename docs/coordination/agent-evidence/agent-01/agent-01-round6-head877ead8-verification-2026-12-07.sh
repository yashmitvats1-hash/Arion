#!/usr/bin/env bash
# Agent 1 (Issue #79, Round 6) - re-verification of the remediation descendant after
# the branch advanced from 81c013c to 877ead8 (Agent 6's Round 6 HTTP increment
# 547bdac plus his report commit).
#
# Read-only with respect to every ref.  It creates ONE detached scratch worktree at
# the head, measures it, then creates a SECOND detached scratch worktree only to
# test whether the two non-canonical increments still apply.  Both are removed.
# Nothing is committed, no branch is created or moved, nothing is pushed.
#
# Usage: bash agent-01-round6-head877ead8-verification-2026-12-07.sh /home/user/Arion <outfile> [pytest-python]
set -u
REPO=$1
OUT=$2
PY=${3:-python3}
cd "$REPO" || exit 1

P=5c505a413de867d485a53ad8d66da5bd097cb9c2
H=877ead85928b5052dd1e68ac9b9118391da6dbcb
T=547bdaccbf8d4c6a764a92ee7208f4165a99ce92
OLD=81c013cc6d18ae88edec17097fba107dc55cf2d2
X=3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf
E=eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c
BASE=$(mktemp -d)
WT=$BASE/wt-head
WT2=$BASE/wt-apply
cleanup() {
  git worktree remove --force "$WT"  >/dev/null 2>&1
  git worktree remove --force "$WT2" >/dev/null 2>&1
  git worktree prune >/dev/null 2>&1
  rm -rf "$BASE"
}
trap cleanup EXIT

{
echo "Agent 1 - Round 6 (Issue #79) re-verification of the remediation descendant at 877ead8"
echo "generated: $(date -u +%FT%TZ)   git $(git --version | awk '{print $3}')   repo=$REPO   pytest-python=$PY"
echo "shallow repository: $(git rev-parse --is-shallow-repository)"
echo "pytest: $($PY -m pytest --version 2>&1 | head -1)"
echo

echo "== 1. identity of the current head of arena/59278080-arion"
echo "   remote head: $(git ls-remote origin refs/heads/arena/59278080-arion | cut -f1)"
echo "   HEAD        : $H"
echo "   parent      : $(git rev-parse $H^)"
echo "   tree        : $(git rev-parse $H^{tree})"
echo "   tested tree of the increment $T: $(git rev-parse $T^{tree})"
echo "   pin is ancestor of head : $(git merge-base --is-ancestor $P $H && echo yes || echo NO)"
echo "   $OLD is ancestor of head: $(git merge-base --is-ancestor $OLD $H && echo yes || echo NO)"
echo "   main is ancestor of head: $(git merge-base --is-ancestor 77dad38ed05e4992a471f86c205a626e96ab81a0 $H && echo yes || echo NO)"
echo "   merge-base(pin, head)   : $(git merge-base $P $H)"
echo "   pin...head (left/right) : $(git rev-list --left-right --count $P...$H)"
echo "   commits pin..head:"; git log --format='     %H %aI %an  %s' $P..$H | cat
for p in arion tests scripts docs/adr docs; do echo "   subtree $p = $(git rev-parse $H:$p)"; done
echo "   changed paths pin -> head (numstat):"; git diff --numstat $P $H | sed 's/^/     /'
echo "   changed paths $OLD -> head (numstat):"; git diff --numstat $OLD $H | sed 's/^/     /'
echo

echo "== 2. blobs that matter (pin / head)"
for p in arion/state/models.py arion/capabilities/http.py arion/memory/reflector.py \
         arion/observability/events.py arion/resource_identifiers.py arion/observability/error_boundary.py \
         tests/test_capabilities.py tests/test_cli_scheduler_watch.py tests/test_lock_fairness_subprocess.py \
         tests/test_issue18_audit_regressions.py tests/test_f10_child_import_attestation.py tests/conftest.py; do
  a=$(git rev-parse $P:$p 2>/dev/null || echo absent); b=$(git rev-parse $H:$p 2>/dev/null || echo absent)
  if [ "$a" = "$b" ]; then s=SAME; else s=CHANGED; fi
  echo "   $s  $p  pin=$a head=$b"
done
echo "   tests/test_ci_reproducibility_contract.py at head: $(git rev-parse --verify -q $H:tests/test_ci_reproducibility_contract.py || echo absent)"
echo

echo "== 3. residual bare reads at head"
git grep -n 'getattr(spec, "retry_safe"' $H -- arion | sed 's/^/   /'
git grep -n "spec\.retry_safe" $H -- arion/orchestration/engine.py | grep -v "is_declared_retry_safe" | sed 's/^/   /'
git grep -n "scrub_url_tokens\|scrub_urls" $H -- arion | sed 's/^/   /'
echo

echo "== 4. detached scratch worktree at the head; focused runs"
git worktree add --detach "$WT" $H >/dev/null 2>&1
cd "$WT" || exit 1
echo "   HEAD=$(git rev-parse HEAD) (detached; no branch); status entries=$(git status --porcelain | wc -l)"
echo "   attest: $(PYTHONPATH=$WT $PY -c 'import arion; print(arion.__file__)')"
$PY - <<'EOF'
import arion.observability.events as ev
print("   len(EVENT_KINDS) =", len(ev.EVENT_KINDS))
print("   step.effect_reused present:", "step.effect_reused" in ev.EVENT_KINDS)
EOF
echo "   -- Round 5 retry-declaration gates + Round 6 HTTP scrub regression"
$PY -m pytest -p no:cacheprovider -o addopts= --no-header -q \
  tests/test_round5_retry_declaration_gates.py tests/test_round6_http_error_url_scrub.py 2>&1 | tail -2 | sed 's/^/      /'
echo "      exit=${PIPESTATUS[0]}"
for f in tests/test_round5_retry_declaration_gates.py tests/test_round6_http_error_url_scrub.py; do
  echo "      $f -> $($PY -m pytest -p no:cacheprovider --collect-only -q $f 2>&1 | grep '^tests/')"
done
echo "   -- the five shared test files of the permission (Issue #79 section 3)"
$PY -m pytest -p no:cacheprovider -o addopts= --no-header -q \
  tests/test_capabilities.py tests/test_cli_scheduler_watch.py tests/test_lock_fairness_subprocess.py \
  tests/test_issue18_audit_regressions.py tests/test_f10_child_import_attestation.py 2>&1 | tail -2 | sed 's/^/      /'
echo "      exit=${PIPESTATUS[0]}"
echo

echo "== 5. full tracked suite at the head (one run; not a stability claim)"
date -u +%FT%TZ
$PY -m pytest -p no:cacheprovider -o addopts= --no-header -q --ignore=tests/independent -rs tests 2>&1 | tail -8 | sed 's/^/   /'
echo "   exit=${PIPESTATUS[0]}"
date -u +%FT%TZ
echo "   -- the known timing-dependent node, isolated, 10 repetitions (Agent 21's method)"
pass=0; fail=0
for i in 1 2 3 4 5 6 7 8 9 10; do
  if $PY -m pytest -p no:cacheprovider -o addopts= --no-header -q \
       tests/test_concurrency_model.py::test_crash_mid_flight_restart_resumes_without_duplicate >/dev/null 2>&1; then
    pass=$((pass+1))
  else
    fail=$((fail+1))
  fi
done
echo "      isolated: $pass passed / $fail failed of 10"
echo "   -- the whole file tests/test_concurrency_model.py once"
$PY -m pytest -p no:cacheprovider -o addopts= --no-header -q tests/test_concurrency_model.py 2>&1 | tail -3 | sed 's/^/      /'
echo "      exit=${PIPESTATUS[0]}"
echo

echo "== 6. six-area probe at the head (same probe as Round 5)"
PYTHONPATH=$WT $PY "$REPO/docs/coordination/agent-evidence/agent-01/agent-01-round5-six-area-probe-2026-12-06.py" \
  head-877ead8 2>&1 | tail -1 | sed 's/^/   /'
echo "   exit=${PIPESTATUS[0]}"
echo

echo "== 7. harness probes at the head (H1-H6)"
PYTHONPATH=$WT $PY "$REPO/docs/coordination/agent-evidence/agent-01/agent-01-round6-harness-probes-2026-12-07.py" \
  "$WT" "877ead8 (detached worktree)" 2>&1 | sed 's/^/   /'
echo "   exit=${PIPESTATUS[0]}"
cd "$REPO" || exit 1
echo

echo "== 8. do the two non-canonical increments still apply onto the head? (second scratch worktree)"
git worktree add --detach "$WT2" $H >/dev/null 2>&1
cd "$WT2" || exit 1
echo "   -- 3fd5c037 (R5 HTTP refusal redaction) as a patch:"
git diff $X^ $X > "$BASE/x.patch"; git apply --check "$BASE/x.patch" 2>&1 | sed 's/^/      /'; echo "      apply --check exit=${PIPESTATUS[0]}"
echo "   -- eebcb07 (R6 P0 increment) as a patch:"
git diff $E^ $E > "$BASE/e.patch"; git apply --check "$BASE/e.patch" 2>&1 | sed 's/^/      /'; echo "      apply --check exit=${PIPESTATUS[0]}"
echo "   -- eebcb07 restricted to the effect-receipt files (engine.py, events.py):"
git diff $E^ $E -- arion/orchestration/engine.py arion/observability/events.py > "$BASE/e2.patch"
git apply --check "$BASE/e2.patch" 2>&1 | sed 's/^/      /'; echo "      apply --check exit=${PIPESTATUS[0]}"
echo "   -- eebcb07 restricted to the HTTP scrub files (http.py, error_boundary.py, resource_identifiers.py):"
git diff $E^ $E -- arion/capabilities/http.py arion/observability/error_boundary.py arion/resource_identifiers.py > "$BASE/e3.patch"
git apply --check "$BASE/e3.patch" 2>&1 | sed 's/^/      /'; echo "      apply --check exit=${PIPESTATUS[0]}"
echo "   -- cherry-pick --no-commit eebcb07 (conflict set only; nothing committed):"
git cherry-pick --no-commit $E >/dev/null 2>&1; echo "      cherry-pick exit=$?"
git status --short | grep -E '^(UU|DU|UD|AA|DD|AU|UA)' | sed 's/^/      /'
git cherry-pick --quit >/dev/null 2>&1; git reset --hard $H >/dev/null 2>&1
echo
echo "== 8b. LOCAL MEASUREMENT ONLY: the effect-receipt subset of eebcb07 on the head"
echo "   (engine.py, events.py, tests/test_r6_effect_receipts.py, scripts/probe_r6_effect_replay.py;"
echo "    no commit, no ref, no branch; the HTTP scrub files of eebcb07 are NOT applied)"
git diff $E^ $E -- arion/orchestration/engine.py arion/observability/events.py \
  tests/test_r6_effect_receipts.py scripts/probe_r6_effect_replay.py > "$BASE/e4.patch"
git apply --index "$BASE/e4.patch" 2>&1 | sed 's/^/      /'; echo "      apply exit=${PIPESTATUS[0]}"
echo "      index tree = $(git write-tree)"
git status --short | sed 's/^/      /'
echo "   -- focused: receipts + retry-declaration gates + HTTP scrub regression"
$PY -m pytest -p no:cacheprovider -o addopts= --no-header -q \
  tests/test_r6_effect_receipts.py tests/test_round5_retry_declaration_gates.py \
  tests/test_round6_http_error_url_scrub.py 2>&1 | tail -4 | sed 's/^/      /'
echo "      exit=${PIPESTATUS[0]}"
echo "   -- full tracked suite on that combined tree (one run; not a stability claim)"
date -u +%FT%TZ
$PY -m pytest -p no:cacheprovider -o addopts= --no-header -q --ignore=tests/independent -rs tests 2>&1 | tail -8 | sed 's/^/      /'
echo "      exit=${PIPESTATUS[0]}"
date -u +%FT%TZ
$PY - <<'EOF'
import arion.observability.events as ev
print("      len(EVENT_KINDS) =", len(ev.EVENT_KINDS), "| step.effect_reused:", "step.effect_reused" in ev.EVENT_KINDS)
EOF
git reset --hard $H >/dev/null 2>&1
cd "$REPO" || exit 1
echo

echo "== 9. refs after the measurement (nothing moved)"
for r in candidate/reliability-2026-12-05 arena/59278080-arion arena/37d122c8-arion arena/851b650e-arion; do
  echo "   $r = $(git ls-remote origin refs/heads/$r | cut -f1)"
done
echo "   worktrees after cleanup:"
} > "$OUT" 2>&1
cleanup
git worktree list | sed 's/^/   /' >> "$OUT" 2>&1
cat "$OUT"
