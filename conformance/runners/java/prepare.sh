#!/bin/bash
# conformance/java prepare：编译被测树 wop-sdk-core，再 javac 探针 ProbeR3。产物在 $TMPDIR/wop-conformance-java/ 下，不写 <sdk_tree> 以外的仓库文件。幂等。
#   JAVA_HOME  JDK（缺省 /opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home）
#   MVN        mvn 可执行文件（缺省 /opt/homebrew/bin/mvn）
#   BCP_JAR    bcprov-jdk18on-1.85 jar（缺省 ~/.m2 里的那份）
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: $0 <sdk_tree>" >&2; exit 2; }
tree=$1
JAVA_HOME=${JAVA_HOME:-/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home}
MVN=${MVN:-/opt/homebrew/bin/mvn}
BCP_JAR=${BCP_JAR:-$HOME/.m2/repository/org/bouncycastle/bcprov-jdk18on/1.85/bcprov-jdk18on-1.85.jar}
here=$(cd "$(dirname "$0")" && pwd)
work=${TMPDIR:-/tmp}/wop-conformance-java

# mvnd 与 mvn 冲突：PATH 去掉 /opt/homebrew/bin，再把 JDK 的 bin 放最前
CLEAN=$(echo "$PATH" | tr ':' '\n' | grep -v -x '/opt/homebrew/bin' | paste -sd: -)
export PATH="$JAVA_HOME/bin:$CLEAN" JAVA_HOME

( cd "$tree" && "$MVN" -o -B -ntp -pl wop-sdk-core compile )

rm -rf "$work/probe-classes"
mkdir -p "$work/probe-classes"
"$JAVA_HOME/bin/javac" -encoding UTF-8 -cp "$tree/wop-sdk-core/target/classes:$BCP_JAR" \
  -d "$work/probe-classes" "$here/probe-src/com/wanlianyida/wop/config/ProbeR3.java"
echo "probe classes: $work/probe-classes"
