#!/bin/bash
# conformance/dotnet prepare：构建被测树 src/Wop.Sdk（-warnaserror），落 crypto-vectors.json，再把探针工程按 net8.0 引用构建产物编译。
# 探针产物在 $TMPDIR/wop-conformance-dotnet/ 下，不写 <sdk_tree> 以外的仓库文件。幂等。
#   DOTNET   dotnet 可执行文件（缺省 $HOME/.dotnet/dotnet）
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: $0 <sdk_tree>" >&2; exit 2; }
tree=$1
DOTNET=${DOTNET:-$HOME/.dotnet/dotnet}
here=$(cd "$(dirname "$0")" && pwd)
work=${TMPDIR:-/tmp}/wop-conformance-dotnet
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
sha256() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"; else shasum -a 256 "$1"; fi; }

"$DOTNET" restore "$tree/src/Wop.Sdk/Wop.Sdk.csproj"
"$DOTNET" build "$tree/src/Wop.Sdk/Wop.Sdk.csproj" --no-restore -warnaserror
"$DOTNET" build "$here/probe/QaProbeR3.csproj" -f net8.0 \
  "-p:WopSdkBin=$tree/src/Wop.Sdk/bin/Debug/net8.0" \
  "-p:BaseIntermediateOutputPath=$work/obj/" "-p:BaseOutputPath=$work/rawbin/" -o "$work/bin"
echo "probe bin: $work/bin"

# crypto-vectors.json 是 gitignore 生成物，仓内只在跑 dotnet test 时由 SpecsPinnedFetch 落盘；
# 这里按它的钉版（Ref + sha256）从 wop-specs 真源拉同一份，sha256 不符即失败。
pin=tests/Wop.Sdk.Tests/SpecsPinnedFetch.cs
ref=$(sed -n 's/.*const string Ref = "\([0-9a-f]\{40\}\)".*/\1/p' "$tree/$pin")
sha=$(sed -n 's/.*("crypto\/crypto-vectors.json", "\([0-9a-f]\{64\}\)").*/\1/p' "$tree/$pin")
[ -n "$ref" ] && [ -n "$sha" ] || { echo "cannot read pins from $tree/$pin" >&2; exit 1; }
dst=$tree/tests/Wop.Sdk.Tests/fixtures/crypto-vectors.json
mkdir -p "$(dirname "$dst")"
if [ ! -f "$dst" ] || [ "$(sha256 "$dst" | cut -d' ' -f1)" != "$sha" ]; then
  curl -fsSL "https://raw.githubusercontent.com/wop-platform/wop-specs/$ref/crypto/crypto-vectors.json" -o "$dst.tmp"
  [ "$(sha256 "$dst.tmp" | cut -d' ' -f1)" = "$sha" ] || { rm -f "$dst.tmp"; echo "crypto-vectors.json sha256 mismatch" >&2; exit 1; }
  mv "$dst.tmp" "$dst"
fi
