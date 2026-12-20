#!/bin/bash
# QA R3 java：在槽位内顺序执行 探针准备（编译 M/P 的 core）、探针运行、CI 主链路复跑。
# 每步前把 date -u 与 uptime 追加到 env.log；命令原文、退出码写进各步日志。
set -u
E=/tmp/qa-r3/java
WS=/Users/dreambt/orca/workspaces/wop-java-sdk/qa-r3-java
PB=$E/repo-before
JH=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
MVN=/opt/homebrew/bin/mvn
ORIG_PATH="$PATH"
export JAVA_HOME="$JH"
CLEAN=$(echo "$PATH" | tr ':' '\n' | grep -v -x '/opt/homebrew/bin' | paste -sd: -)
export PATH="$JH/bin:$CLEAN"
BCP="$HOME/.m2/repository/org/bouncycastle/bcprov-jdk18on/1.85/bcprov-jdk18on-1.85.jar"
PROBES="/tmp/qa-ui/probes.jsonl /tmp/qa-ui/r2/probes-D.tsv /tmp/qa-r3/probes-X.tsv /tmp/qa-r3/probes-Y.tsv"

mark() {
  echo "=== $1 | $(date -u +%Y-%m-%dT%H:%M:%SZ) | $(uptime | sed 's/.*load averages: /load averages: /')" >> "$E/env.log"
}
jprocs() {
  for p in $(pgrep -x java); do
    [ "$p" = "14566" ] && continue
    echo "  non-mvnd java pid=$p etime=$(ps -o etime= -p "$p" | tr -d ' ') cwd=$(lsof -a -p "$p" -d cwd -Fn 2>/dev/null | grep '^n' | cut -c2-)" >> "$E/env.log"
  done
}

mark "env: JAVA_HOME=$JH; PATH 去掉 /opt/homebrew/bin（mvnd 所在目录）"
{
  echo "  command -v mvnd => $(command -v mvnd || echo '(none)')"
  echo "  command -v mvn  => $(command -v mvn || echo '(none)')（用绝对路径 ${MVN}）"
  echo "  command -v java => $(command -v java)"
  "$JH/bin/java" -version 2>&1 | sed 's/^/  /'
} >> "$E/env.log"

compile_side() {
  local side=$1 dir=$2
  mark "step2 编译 core（${side}）：cd $dir && $MVN -o -B -ntp -pl wop-sdk-core compile"
  jprocs
  ( cd "$dir" && "$MVN" -o -B -ntp -pl wop-sdk-core compile ) > "$E/probe-$side-compile.log" 2>&1
  local rc=$?
  echo "EXIT_CODE=$rc" >> "$E/probe-$side-compile.log"
  echo "  rc=$rc" >> "$E/env.log"
  if [ "$rc" -eq 0 ]; then
    rm -rf "$E/classes-$side"
    mkdir -p "$E/classes-$side"
    cp -R "$dir/wop-sdk-core/target/classes/." "$E/classes-$side/"
    echo "  classes 复制到 $E/classes-${side}（$(find "$E/classes-$side" -name '*.class' | wc -l | tr -d ' ') 个 class）" >> "$E/env.log"
  fi
  return $rc
}

compile_side m "$WS"
compile_side p "$PB"

for side in p m; do
  if [ "$side" = "p" ]; then tag=before; else tag=after; fi
  mark "step2 探针 ${side}（${tag}）：javac ProbeR3 + java ProbeR3"
  jprocs
  rm -rf "$E/probe-classes-$side"
  mkdir -p "$E/probe-classes-$side"
  "$JH/bin/javac" -encoding UTF-8 -cp "$E/classes-$side:$BCP" -d "$E/probe-classes-$side" \
    "$E/probe-src/com/wanlianyida/wop/config/ProbeR3.java" > "$E/probe-javac-$side.log" 2>&1
  rc=$?
  echo "EXIT_CODE=$rc" >> "$E/probe-javac-$side.log"
  echo "  javac $side rc=$rc" >> "$E/env.log"
  if [ "$rc" -eq 0 ]; then
    "$JH/bin/java" -cp "$E/probe-classes-$side:$E/classes-$side:$BCP" com.wanlianyida.wop.config.ProbeR3 \
      "$E/probe-$tag.tsv" "$E/probe-$tag.detail.tsv" "$E/t5-$tag.tsv" $PROBES \
      > "$E/probe-run-$side.log" 2>&1
    rc=$?
    echo "EXIT_CODE=$rc" >> "$E/probe-run-$side.log"
  fi
  echo "  java $side rc=$rc rows=$(wc -l < "$E/probe-$tag.tsv" 2>/dev/null | tr -d ' ')" >> "$E/env.log"
done
date -u +%Y-%m-%dT%H:%M:%SZ > "$E/PROBES-DONE"

mark "step1 CI 主链路（M，JDK 21，对应 ci.yml build 矩阵 java-21 档 mvn -B -ntp verify，去掉覆盖率门禁）：cd $WS && $MVN -o -B -ntp verify -Djacoco.skip=true"
jprocs
( cd "$WS" && "$MVN" -o -B -ntp verify -Djacoco.skip=true ) > "$E/ci-verify.log" 2>&1
rc=$?
echo "EXIT_CODE=$rc" >> "$E/ci-verify.log"
echo "  rc=$rc" >> "$E/env.log"

mark "step1 CI equivalent-anchors job（ci.yml：python3 scripts/check-equivalent-anchors.py，非 JVM，用原始 PATH）"
( cd "$WS" && PATH="$ORIG_PATH" python3 scripts/check-equivalent-anchors.py ) > "$E/ci-equivalent-anchors.log" 2>&1
rc=$?
echo "EXIT_CODE=$rc" >> "$E/ci-equivalent-anchors.log"
echo "  rc=$rc" >> "$E/env.log"
date -u +%Y-%m-%dT%H:%M:%SZ > "$E/CI-DONE"
mark "run-all 结束"
