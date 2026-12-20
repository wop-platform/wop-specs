#!/bin/bash
# usage: probe-run.sh —— 在槽位内：探针按 {M,P}×{net8.0,net9.0} 各跑一遍，输出落 probe-out/<side>-<tfm>/。同一档 M、P 并行。
set -u
export PATH="$HOME/.dotnet:$PATH" DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
D=/tmp/qa-r3/dn
W=/Users/dreambt/orca/workspaces/wop-dotnet-sdk/qa-r3-dn
FIX=$W/tests/Wop.Sdk.Tests/fixtures/crypto-vectors.json
L=$D/logs
one() {
  local side="$1" t="$2" o="$D/probe-out/$1-$2"
  rm -rf "$o"; mkdir -p "$o"
  { echo "pre-run probe-run-$side-$t $(date -u) | $(uptime)"; } >> "$D/env.log"
  dotnet "$D/probe-out/bin-$side-$t/QaProbeR3.dll" "$side-$t" "$o" "$FIX" > "$L/probe-run-$side-$t.out" 2>&1
  local c=$?
  echo "probe-run $side $t exit=$c $(tail -n 1 "$L/probe-run-$side-$t.out" | cut -c1-200)"
}
rc=0
for t in net8.0 net9.0; do
  one M "$t" & p1=$!
  one P "$t" & p2=$!
  wait $p1 || rc=1
  wait $p2 || rc=1
done
exit $rc
