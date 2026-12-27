#!/usr/bin/env bash
# Build the Forge tiling extension with the local patch. It is not on extensions.gnome.org.
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
url=https://github.com/JiteshNayak2004/forge.git
commit=$(<"$repo/gnome/forge/commit")

build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT
git clone --quiet "$url" "$build"
git -C "$build" checkout --quiet "$commit"
git -C "$build" apply "$repo/gnome/forge/local.patch"
make -C "$build" build install
