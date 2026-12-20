#!/bin/bash
# usage: probe-build.sh —— 在槽位内：对照副本（P）构建主库；探针按 {M,P}×{net8.0,net9.0} 各构建一次（只引用构建产物）。
set -u
export PATH="$HOME/.dotnet:$PATH" DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
D=/tmp/qa-r3/dn
REAL=/private/var/folders/zn/w06grcb53sl3spdn751tgsx80000gn/T
BEFORE=$REAL/qa-r3-dn-before
W=/Users/dreambt/orca/workspaces/wop-dotnet-sdk/qa-r3-dn
L=$D/logs
mkdir -p "$L" "$D/probe-out"
cd "$BEFORE"
{ echo "pre-run p-restore-lib $(date -u) | $(uptime)"; } >> "$D/env.log"
dotnet restore src/Wop.Sdk/Wop.Sdk.csproj > "$L/p-restore-lib.out" 2>&1; echo "p-restore-lib exit=$?"
{ echo "pre-run p-build-lib $(date -u) | $(uptime)"; } >> "$D/env.log"
dotnet build src/Wop.Sdk/Wop.Sdk.csproj --no-restore -warnaserror > "$L/p-build-lib.out" 2>&1; echo "p-build-lib exit=$?"
tail -n 6 "$L/p-build-lib.out"
cd "$D/probe"
for t in net8.0 net9.0; do
  for side in M P; do
    bin="$W/src/Wop.Sdk/bin/Debug/net8.0"
    [ "$side" = P ] && bin="$BEFORE/src/Wop.Sdk/bin/Debug/net8.0"
    { echo "pre-run probe-build-$side-$t $(date -u) | $(uptime)"; } >> "$D/env.log"
    dotnet build QaProbeR3.csproj -f "$t" "-p:WopSdkBin=$bin" -o "$D/probe-out/bin-$side-$t" > "$L/probe-build-$side-$t.out" 2>&1
    echo "probe-build $side $t exit=$? lib=$bin"
  done
done
