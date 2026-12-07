#!/bin/bash
# Agent 21 round-6 truth-table runner. Usage: run-r6.sh <full-sha> <tree-dir> <inventory-md5> <label> [extra pytest args]
set -u
SHA="$1"; DIR="$2"; MD5V="$3"; LABEL="$4"; shift 4
export PYTHONPATH="$DIR"
export AGENT21_EXPECT_ARION="$DIR/arion/"
export AGENT21_R6_SHA="$SHA"
export AGENT21_R6_INVENTORY_MD5="$MD5V"
export AGENT21_R6_FILE_COUNT=78
export AGENT21_PROBE=/tmp/agent21-probe/terminal-state-probe-64.py
export AGENT21_R4=/tmp/agent21-probe/r4-candidate-checks-36.py
export AGENT21_R5=/tmp/agent21-probe/r5-candidate-checks.py
cd /tmp/agent21-probe || exit 9
/home/user/Arion/.venv/bin/python -m pytest r6-outcome-truth-table.py \
  -o addopts='' -p no:cacheprovider "$@"
