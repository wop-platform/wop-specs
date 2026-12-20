#!/bin/sh
# usage: run.sh <sdk_tree> <out_dir>
# 跑 QA 的 probe.mjs（cwd = 被测树，tsx 从该树的 node_modules 解析），主表落 <out_dir>/ts.tsv
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
tree="$(cd "$1" && pwd)"
out="$(cd "$2" && pwd)"
probes="$here/../../probes"
tmp="$(mktemp -d "${TMPDIR:-/tmp}/ts-probe.XXXXXX")"
trap 'rm -rf "$tmp"' EXIT
cd "$tree"
node --import tsx "$here/probe.mjs" "$tree" main "$tmp" \
  "$probes/official-A-B-C.jsonl" "$probes/D.tsv" "$probes/probes-X.tsv" "$probes/probes-Y.tsv" "$probes/probes-STUZ.tsv"
mv "$tmp/probe-main.tsv" "$out/ts.tsv"
