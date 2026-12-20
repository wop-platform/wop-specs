#!/bin/bash
# conformance/php run：跑 conformance/runners/php/probe.php，写 <out_dir>/php.tsv。
#   PHP   php 可执行文件（缺省 PATH 上的 php）
# 探针清单从 conformance/probes/ 读（相对本脚本位置），不依赖本机绝对路径。
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: $0 <sdk_tree> <out_dir>" >&2; exit 2; }
tree=$1
out_dir=$2
PHP=${PHP:-php}
here=$(cd "$(dirname "$0")" && pwd)
probes=$(cd "$here/../../probes" && pwd)

mkdir -p "$out_dir"
"$PHP" "$here/probe.php" "$tree" "$out_dir/php.tsv" "$probes"
