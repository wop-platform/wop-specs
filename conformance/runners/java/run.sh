#!/bin/bash
# conformance/java run：跑 ProbeR3，主表写 <out_dir>/java.tsv（detail、t5 落 $TMPDIR，不保留）。
#   JAVA_HOME  JDK（缺省同 prepare.sh）
#   BCP_JAR    bcprov-jdk18on-1.85 jar（缺省同 prepare.sh）
# 探针清单从 conformance/probes/ 读（相对本脚本位置），不依赖本机绝对路径。
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: $0 <sdk_tree> <out_dir>" >&2; exit 2; }
tree=$1
out_dir=$2
JAVA_HOME=${JAVA_HOME:-/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home}
BCP_JAR=${BCP_JAR:-$HOME/.m2/repository/org/bouncycastle/bcprov-jdk18on/1.85/bcprov-jdk18on-1.85.jar}
here=$(cd "$(dirname "$0")" && pwd)
probes=$(cd "$here/../../probes" && pwd)
work=${TMPDIR:-/tmp}/wop-conformance-java
export PATH="$JAVA_HOME/bin:$PATH"

mkdir -p "$out_dir"
"$JAVA_HOME/bin/java" -cp "$work/probe-classes:$tree/wop-sdk-core/target/classes:$BCP_JAR" \
  com.wanlianyida.wop.config.ProbeR3 \
  "$out_dir/java.tsv" "$work/java.detail.tsv" "$work/java.t5.tsv" \
  "$probes/official-A-B-C.jsonl" "$probes/D.tsv" "$probes/probes-X.tsv" "$probes/probes-Y.tsv" "$probes/probes-STUZ.tsv"
