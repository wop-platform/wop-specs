#!/bin/bash
# conformance/php prepare：在 <sdk_tree> 里装 composer 依赖，并按 SDK 自身的钉版拉取器落 crypto-vectors.json（gitignore 生成物，探针直接读）。幂等。
#   COMPOSER   composer 可执行文件（缺省 ~/bin/composer.phar）
#   PHP        php 可执行文件（缺省 PATH 上的 php）
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: $0 <sdk_tree>" >&2; exit 2; }
tree=$1
COMPOSER=${COMPOSER:-$HOME/bin/composer.phar}
PHP=${PHP:-php}

cd "$tree"
"$PHP" "$COMPOSER" install --no-interaction --no-progress
"$PHP" tests/specs_fetch.php
