#!/bin/sh
# usage: run.sh <sdk_tree> <out_dir>
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
out="$(cd "$2" && pwd)"
bin="${WOP_CONF_GO_DIR:-${TMPDIR:-/tmp}/wop-conformance-go}/harness"
probes="$here/../../probes"
tmp="$(mktemp -d "${TMPDIR:-/tmp}/go-probe.XXXXXX")"
trap 'rm -rf "$tmp"' EXIT
# SDK 每次请求往 stderr 打一行请求日志（QA 同样丢弃）；selfcheck 失败时 harness 以 3 退出，放行到终端
"$bin" -suite probes \
  -probes "$probes/official-A-B-C.jsonl,$probes/D.tsv,$probes/probes-X.tsv,$probes/probes-Y.tsv,$probes/probes-STUZ.tsv" \
  -out "$tmp/raw.jsonl" -dir "$tmp/scratch" 2> "$tmp/harness.err" || { cat "$tmp/harness.err" >&2; exit 1; }
tail -1 "$tmp/harness.err"
python3 "$here/analyze.py" "$tmp/raw.jsonl" "$out/go.tsv"
