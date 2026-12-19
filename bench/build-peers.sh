#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bench/build.sh
pkg-config --atleast-version=5.2 simdjson || { echo "Need simdjson >= 5.2 and pkg-config" >&2; exit 1; }
${CXX:-g++} -std=c++20 -O3 -DNDEBUG -march=native -flto -Wall -Wextra \
    bench/simdjson.cpp $(pkg-config --cflags --libs simdjson) -o build/simdjson-bench
RUSTFLAGS="-C target-cpu=native" cargo build --release --locked --features peers \
    --manifest-path bench/rust/Cargo.toml --target-dir build/peers
