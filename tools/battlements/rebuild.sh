#!/usr/bin/env bash
# Build in a private temporary directory. Only the final atlases and manifest
# are written into the project. Import them in Godot after rebuilding.
set -euo pipefail
kit="$(cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
mkdir raw
node "$kit/unpack.cjs"
node "$kit/plan.cjs"
node "$kit/jobs.cjs"
g++ -O3 -std=c++17 "$kit/bake.cpp" -o raw/paint
(
 cd raw
 xargs -P 4 -n 36 bash -c 'printf "%s %s %s %s %s %s\n" "$@" | ./paint' _ <jobs
)
node "$kit/pack.cjs"
node "$kit/check.cjs"
