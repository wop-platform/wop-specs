#!/bin/bash
# 构建两棵树的 harness 并跑探针与专项（改造自 R2：harness 模块 replace → target 符号链接指向被测树；p=86628ed，m=e0cb6de）。
set -u
W=/tmp/qa-r3/go
PROBES=/tmp/qa-ui/probes.jsonl,/tmp/qa-ui/r2/probes-D.tsv,/tmp/qa-r3/probes-X.tsv,/tmp/qa-r3/probes-Y.tsv
cd "$W/harness" || exit 99
echo "start=$(date -u +%Y-%m-%dT%H:%M:%SZ) go=$(go version)"
for t in p m; do
  # go.mod 的 replace 指向 ../target（沿用 R2 的 go.mod），符号链接落在 /tmp/qa-r3/go/target
  rm -f "$W/target" && ln -s "tree-$t" "$W/target"
  go build -o "$W/bin/harness-$t" . || { echo "build $t failed"; rm -f "$W/target"; exit 1; }
  rm -f "$W/target"
  "$W/bin/harness-$t" -probes "$PROBES" -out "$W/raw-$t.jsonl" -dir "$W/scratch-$t/probes" 2> "$W/run-$t.probes.err"; echo "probes $t exit=$? $(cat "$W/run-$t.probes.err")"
  "$W/bin/harness-$t" -suite special -out "$W/special-$t.jsonl" -dir "$W/scratch-$t/special" 2> "$W/run-$t.special.err"; echo "special $t exit=$? $(cat "$W/run-$t.special.err")"
done
echo "end=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
