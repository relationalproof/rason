#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
./build.sh build //bench:rason_bench
cargo build --release --locked --manifest-path bench/rust/Cargo.toml --target-dir build/serde
