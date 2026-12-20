#!/bin/sh
# usage: prepare.sh <sdk_tree>
# tests/fixtures/ 被 gitignore，由 SDK 自带的 fetch-pinned.mjs 按 ref+sha256 从 wop-specs 拉取（离线命中则跳过）
set -eu
tree="$(cd "$1" && pwd)"
cd "$tree"
node tests/fetch-pinned.mjs
pnpm install --frozen-lockfile
pnpm build
