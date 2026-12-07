#!/bin/bash
# usage: run.sh <tree> <label> <node-or-file>...
tree="$1"; label="$2"; shift 2
cd "$tree" || exit 99
log="/tmp/f6c/logs/${label}.log"; mkdir -p /tmp/f6c/logs
start=$(date +%s.%N)
PYTHONPATH="${F6_PYTHONPATH:-/tmp/f6c/pylib}" python3 -m pytest -p no:cacheprovider -rs "$@" > "$log" 2>&1
rc=$?
end=$(date +%s.%N)
echo "=== $label ==="
echo "tree=$tree  cmd: python3 -m pytest -p no:cacheprovider -rs $*"
echo "exit=$rc elapsed=$(python3 -c "print(round($end-$start,2))")s"
tail -n 6 "$log"
echo
