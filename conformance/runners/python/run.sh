#!/bin/sh
# usage: run.sh <sdk_tree> <out_dir>
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
tree="$(cd "$1" && pwd)"
out="$(cd "$2" && pwd)"
venv="${WOP_CONF_VENV:-${TMPDIR:-/tmp}/wop-conformance-python-venv}"
full="$(mktemp "${TMPDIR:-/tmp}/py-probe.XXXXXX.full.tsv")"
trap 'rm -f "$full"' EXIT
cd "$here"
PROGRESS="$full.progress" "$venv/bin/python" harness.py "$tree/src" "$tree/tests/fixtures" "$out/python.tsv" "$full"
rm -f "$full.progress"
