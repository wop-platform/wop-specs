#!/bin/bash
# conformance/dotnet run：跑探针 dll，写 <out_dir>/dotnet.tsv（extra、t5、notes 落 $TMPDIR，不保留）。
#   DOTNET   dotnet 可执行文件（缺省 $HOME/.dotnet/dotnet）
# 探针清单从 conformance/probes/ 读（相对本脚本位置），不依赖本机绝对路径。
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: $0 <sdk_tree> <out_dir>" >&2; exit 2; }
tree=$1
out_dir=$2
DOTNET=${DOTNET:-$HOME/.dotnet/dotnet}
here=$(cd "$(dirname "$0")" && pwd)
probes=$(cd "$here/../../probes" && pwd)
work=${TMPDIR:-/tmp}/wop-conformance-dotnet
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1

out="$work/out"
rm -rf "$out"
mkdir -p "$out" "$out_dir"
"$DOTNET" "$work/bin/QaProbeR3.dll" conformance "$out" "$tree/tests/Wop.Sdk.Tests/fixtures/crypto-vectors.json" "$probes"
mv "$out/probe.tsv" "$out_dir/dotnet.tsv"
