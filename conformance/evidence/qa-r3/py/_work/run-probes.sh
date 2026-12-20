#!/bin/bash
# usage: run-probes.sh <tag>   在对应树上跑一遍探针
tag="$1"
PY=/tmp/qa-r3/py/_work/venv/bin/python
B=/Users/dreambt/orca/workspaces/wop-python-sdk/qa-r3-py
case "$tag" in
  P) tree="$TMPDIR/qa-r3-py-before" ;;
  A) tree="$TMPDIR/qa-r3-py-main" ;;
  B) tree="$B" ;;
esac
cd /tmp/qa-r3/py/_work || exit 9
rm -f "progress-$tag.log"
echo "[$tag] start $(date -u +%H:%M:%S) tree=$tree" >> probe-runs.log
PROGRESS="/tmp/qa-r3/py/_work/progress-$tag.log" "$PY" harness.py "$tree/src" "$B/tests/fixtures" "/tmp/qa-r3/py/probe-$tag.tsv" "/tmp/qa-r3/py/_work/probe-$tag.full.tsv" >> probe-runs.log 2>&1
echo "[$tag] rc=$? end $(date -u +%H:%M:%S)" >> probe-runs.log
