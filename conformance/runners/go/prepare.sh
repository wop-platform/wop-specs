#!/bin/sh
# usage: prepare.sh <sdk_tree>
# 把 harness 拷到 $TMPDIR 下的构建目录，replace 指向被测树后构建；二进制落同一目录，run.sh 按同一规则定位
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
tree="$(cd "$1" && pwd)"
build_dir="${WOP_CONF_GO_DIR:-${TMPDIR:-/tmp}/wop-conformance-go}"
rm -rf "$build_dir"
mkdir -p "$build_dir"
cp "$here/harness/go.mod" "$here/harness/go.sum" "$here/harness/main.go" "$build_dir/"
go mod edit -replace "github.com/wop-platform/wop-go-sdk=$tree" "$build_dir/go.mod"
# -mod=readonly：replace 目标变了，go.sum 不动；缺条目直接报错而不是悄悄改写
(cd "$build_dir" && GOFLAGS=-mod=readonly go build -o harness .)
