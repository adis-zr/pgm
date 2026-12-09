#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"/../../..
src=pgm/research/difficulty41/truth.cpp
out=evidence/setup/truth41.so
exec >evidence/setup/truth-build.log 2>&1
set -x
date -u +%FT%T.%NZ
g++ --version
time g++ -O3 -std=c++17 -fPIC -shared "$src" -lgmp -Wl,-z,defs -o "$out"
ldd "$out"
sha256sum "$src" "$out" "$(which g++)" $(ldd "$out" | awk '$3 ~ /^\// {print $3}')
pkg-config --modversion gmp
date -u +%FT%T.%NZ
