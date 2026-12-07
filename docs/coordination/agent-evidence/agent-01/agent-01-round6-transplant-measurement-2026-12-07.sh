#!/usr/bin/env bash
# Agent 1 (Issue #79, Round 6) - local measurement of the transplant
#     81c013c (remediation descendant)  +  3fd5c037 (R5 HTTP refusal redaction)
#                                     +  eebcb07   (R6 P0 increment)
# Both increments currently live only on the non-canonical line
# arena/37d122c8-arion.  This script measures what the combined tree does.
#
# It creates a DETACHED scratch worktree, applies the two commits with
# `git cherry-pick --no-commit` (no commit is created, no branch and no ref is
# moved) and removes the worktree afterwards.  Nothing is pushed.
#
# Usage: bash agent-01-round6-transplant-measurement-2026-12-07.sh /home/user/Arion <outfile> [pytest-python]
set -u
REPO=$1
OUT=$2
PY=${3:-python3}
cd "$REPO" || exit 1

P=5c505a413de867d485a53ad8d66da5bd097cb9c2
H=81c013cc6d18ae88edec17097fba107dc55cf2d2
X=3fd5c037fd56fff493bf2ee8dfff0e26e98fadcf
E=eebcb07bcc24b9a4c4b9e2d4c7f2f6c9dc1ad31c
WT=$(mktemp -d)/wt
PIN=$(mktemp -d)/pin
cleanup() {
  git worktree remove --force "$WT" >/dev/null 2>&1
  git worktree prune >/dev/null 2>&1
  rm -rf "$(dirname "$WT")" "$(dirname "$PIN")"
}
trap cleanup EXIT

{
echo "Agent 1 - Round 6 (Issue #79) transplant measurement (local; not CI; not a designation)"
echo "generated: $(date -u +%FT%TZ)   git $(git --version | awk '{print $3}')   repo=$REPO   pytest-python=$PY"
echo "shallow repository: $(git rev-parse --is-shallow-repository)"
echo "pytest: $($PY -m pytest --version 2>&1 | head -1)"
echo

echo "== 1. scratch worktree at the remediation head, both increments applied without committing"
git worktree add --detach "$WT" $H >/dev/null 2>&1
cd "$WT" || exit 1
echo "HEAD=$(git rev-parse HEAD)  (detached; no branch)"
git cherry-pick --no-commit $X 2>&1 | sed 's/^/   /'
echo "   after 3fd5c037: unmerged=$(git diff --name-only --diff-filter=U | wc -l)"
git cherry-pick --no-commit $E 2>&1 | sed 's/^/   /'
echo "   after eebcb07 : unmerged=$(git diff --name-only --diff-filter=U | wc -l)"
echo "   combined index tree = $(git write-tree)"
echo "   status:"; git status --short | sed 's/^/     /'
echo "   attest: $(PYTHONPATH=$WT $PY -c 'import arion; print(arion.__file__)')"
echo

echo "== 2. focused nodes on the combined tree"
$PY -m pytest -p no:cacheprovider --no-header -q \
  tests/test_round5_retry_declaration_gates.py \
  tests/test_round5_http_error_redaction.py \
  tests/test_r6_effect_receipts.py \
  tests/test_r6_http_credential_sinks.py 2>&1 | tail -3
echo "   exit=${PIPESTATUS[0]}"
for f in tests/test_round5_retry_declaration_gates.py tests/test_round5_http_error_redaction.py \
         tests/test_r6_effect_receipts.py tests/test_r6_http_credential_sinks.py; do
  echo "   $f -> $($PY -m pytest -p no:cacheprovider --collect-only -q $f 2>&1 | grep '^tests/')"
done
echo

echo "== 3. full suite on the combined tree (one run; not a stability claim)"
date -u +%FT%TZ
$PY -m pytest -p no:cacheprovider 2>&1 | tail -3
echo "   exit=${PIPESTATUS[0]}"
date -u +%FT%TZ
echo

echo "== 4. six-area probe on the combined tree (same probe as Round 5)"
PYTHONPATH=$WT $PY "$REPO/docs/coordination/agent-evidence/agent-01/agent-01-round5-six-area-probe-2026-12-06.py" \
  transplant-81c013c-plus-3fd5c037-plus-eebcb07 2>&1 | tail -2
echo "   exit=${PIPESTATUS[0]}"
$PY - <<'EOF'
import arion.observability.events as ev
print("   len(EVENT_KINDS) =", len(ev.EVENT_KINDS))
print("   step.effect_reused present:", "step.effect_reused" in ev.EVENT_KINDS)
print("   still missing:", [k for k in ("task.outcome","step.recovered","verification.unverifiable",
      "mutation.in_doubt","planning.guidance.refused","belief.superseded") if k not in ev.EVENT_KINDS])
EOF
echo

echo "== 5. scrub_urls idempotence (the capability and the boundary both scrub)"
$PY - <<'EOF'
from arion.resource_identifiers import scrub_urls
from arion.observability.error_boundary import sanitize_error_text
u = "https://b.example/cb?q=SECRET-Q-9f3a#frag-SECRET-F-77c1"
msg = f"redirect escaped allowed origin: {u} (initial 'https://a.example')"
once = scrub_urls(msg)
twice = scrub_urls(once)
print("   once :", once)
print("   twice:", twice)
print("   idempotent:", once == twice)
print("   secret gone in both:", "SECRET-Q-9f3a" not in once and "SECRET-Q-9f3a" not in twice)
print("   sanitize_error_text(already-scrubbed):", sanitize_error_text(once))
EOF
echo

echo "== 6. negative controls: the three new test files on the frozen pin (no fixes)"
cd "$REPO" || exit 1
mkdir -p "$PIN"
git archive $P arion tests scripts pyproject.toml | tar -x -C "$PIN"
cp "$WT/tests/test_round5_http_error_redaction.py" "$WT/tests/test_r6_effect_receipts.py" \
   "$WT/tests/test_r6_http_credential_sinks.py" "$PIN/tests/"
cd "$PIN" || exit 1
echo "   attest: $(PYTHONPATH=$PIN $PY -c 'import arion; print(arion.__file__)')"
for f in tests/test_round5_http_error_redaction.py tests/test_r6_effect_receipts.py tests/test_r6_http_credential_sinks.py; do
  echo "   -- $f"
  $PY -m pytest -p no:cacheprovider --no-header -q "$f" 2>&1 | grep -E "^(FAILED|ERROR)|passed|failed|error|ImportError" | sed 's/^/      /' | head -12
  echo "      exit=${PIPESTATUS[0]}"
done
echo
echo "== 7. worktree removed; refs untouched"
cd "$REPO" || exit 1
echo "   candidate/reliability-2026-12-05 = $(git ls-remote origin refs/heads/candidate/reliability-2026-12-05 | cut -f1)"
echo "   arena/59278080-arion              = $(git ls-remote origin refs/heads/arena/59278080-arion | cut -f1)"
echo "   arena/37d122c8-arion              = $(git ls-remote origin refs/heads/arena/37d122c8-arion | cut -f1)"
echo "   arena/851b650e-arion              = $(git ls-remote origin refs/heads/arena/851b650e-arion | cut -f1)"
} > "$OUT" 2>&1
cat "$OUT"
