#!/bin/sh
# usage: prepare.sh <sdk_tree>
# uv 建 venv（python3.14）并装 -e '.[httpx,requests]'；venv 落 $TMPDIR，run.sh 按同一规则定位
# tests/fixtures/ 被 gitignore，由 tests/conftest.py 导入时按 ref+sha256 从 wop-specs 拉取（离线命中则跳过）
set -eu
tree="$(cd "$1" && pwd)"
venv="${WOP_CONF_VENV:-${TMPDIR:-/tmp}/wop-conformance-python-venv}"
rm -rf "$venv"
uv venv --python /opt/homebrew/bin/python3.14 "$venv"
uv pip install --python "$venv/bin/python" -e "$tree[httpx,requests]" pytest
(cd "$tree/tests" && "$venv/bin/python" -c "import conftest")
